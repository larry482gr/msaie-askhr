"""Vector stores. Chroma is the real store (SRS SC-4); InMemoryStore backs offline tests.

Both stores rank by cosine similarity and return it as `score`, computed from the stored
vectors, so scores mean the same thing whatever distance function the backend uses.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Protocol, Sequence

from .models import Chunk, Hit

FILTER_KEYS = ("document_id", "category")


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


class VectorStore(Protocol):
    def reset(self) -> None: ...

    def add(self, chunks: Sequence[Chunk], embeddings: Sequence[Sequence[float]]) -> None: ...

    def query(
        self, embedding: Sequence[float], k: int, filters: Optional[Mapping[str, str]] = None
    ) -> List[Hit]: ...

    def count(self) -> int: ...


def _check_filters(filters: Optional[Mapping[str, str]]) -> Dict[str, str]:
    filters = dict(filters or {})
    bad = [k for k in filters if k not in FILTER_KEYS]
    if bad:
        raise ValueError(f"unsupported filter(s) {bad}; allowed: {list(FILTER_KEYS)}")
    return filters


class InMemoryStore:
    def __init__(self) -> None:
        self._items: List[tuple] = []

    def reset(self) -> None:
        self._items = []

    def add(self, chunks, embeddings) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings differ in length")
        self._items.extend((c, [float(x) for x in e]) for c, e in zip(chunks, embeddings))

    def query(self, embedding, k, filters=None) -> List[Hit]:
        filters = _check_filters(filters)
        hits = [
            Hit(chunk=c, score=cosine(embedding, e))
            for c, e in self._items
            if all(getattr(c, key) == val for key, val in filters.items())
        ]
        hits.sort(key=lambda h: (-h.score, h.chunk.chunk_id))
        return hits[:k]

    def count(self) -> int:
        return len(self._items)


class ChromaStore:
    """Persistent Chroma collection (survives restarts, SRS FR-5)."""

    def __init__(self, path: Path, collection: str):
        import chromadb

        self._client = chromadb.PersistentClient(path=str(path))
        self._name = collection
        self._col = self._client.get_or_create_collection(name=collection)

    def _existing_names(self) -> set:
        # chromadb < 0.6 returns Collection objects, >= 0.6 returns names
        return {c if isinstance(c, str) else c.name for c in self._client.list_collections()}

    def reset(self) -> None:
        if self._name in self._existing_names():
            self._client.delete_collection(self._name)
        self._col = self._client.create_collection(name=self._name)

    def add(self, chunks, embeddings) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings differ in length")
        if not chunks:
            return
        self._col.add(
            ids=[c.chunk_id for c in chunks],
            documents=[c.text for c in chunks],
            embeddings=[[float(x) for x in e] for e in embeddings],
            metadatas=[c.metadata() for c in chunks],
        )

    def query(self, embedding, k, filters=None) -> List[Hit]:
        filters = _check_filters(filters)
        total = self._col.count()
        if total == 0:
            return []
        kwargs: dict = dict(
            query_embeddings=[[float(x) for x in embedding]],
            n_results=min(k, total),
            include=["documents", "metadatas", "embeddings"],
        )
        if len(filters) == 1:
            kwargs["where"] = dict(filters)
        elif len(filters) > 1:
            kwargs["where"] = {"$and": [{key: val} for key, val in filters.items()]}
        res = self._col.query(**kwargs)

        hits: List[Hit] = []
        for i, cid in enumerate(res["ids"][0]):
            chunk = Chunk.from_stored(cid, res["documents"][0][i], res["metadatas"][0][i])
            vec = [float(x) for x in res["embeddings"][0][i]]
            hits.append(Hit(chunk=chunk, score=cosine(embedding, vec)))
        hits.sort(key=lambda h: (-h.score, h.chunk.chunk_id))
        return hits

    def count(self) -> int:
        return int(self._col.count())
