"""Semantic retrieval (SRS FR-6, FR-7, FR-9, FR-10).

search() returns plain dicts in the shape of the `search_policy_documents` MCP tool contract.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from .embeddings import Embedder
from .models import Hit
from .store import VectorStore

MAX_QUERY_CHARS = 1000
MAX_TOP_K = 20


class Retriever:
    def __init__(self, embedder: Embedder, store: VectorStore, default_k: int = 4):
        self._embedder = embedder
        self._store = store
        self._default_k = default_k

    @classmethod
    def from_settings(cls, settings) -> "Retriever":
        from .embeddings import get_embedder
        from .store import ChromaStore

        return cls(
            get_embedder(settings),
            ChromaStore(settings.chroma_dir, settings.collection),
            default_k=settings.top_k,
        )

    def search(
        self,
        query: str,
        top_k: Optional[int] = None,
        document_id: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[Dict]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if len(query) > MAX_QUERY_CHARS:
            raise ValueError(f"query is too long (max {MAX_QUERY_CHARS} characters)")
        k = self._default_k if top_k is None else top_k
        if not isinstance(k, int) or isinstance(k, bool) or not 1 <= k <= MAX_TOP_K:
            raise ValueError(f"top_k must be an integer between 1 and {MAX_TOP_K}")

        filters = {}
        if document_id:
            filters["document_id"] = document_id
        if category:
            filters["category"] = category

        hits = self._store.query(self._embedder.embed_query(query.strip()), k, filters)
        return [self._to_result(h) for h in hits]

    @staticmethod
    def _to_result(hit: Hit) -> Dict:
        c = hit.chunk
        return {
            "document_id": c.document_id,
            "document_title": c.document_title,
            "section_id": c.section_id,
            "section_title": c.section_title,
            "chunk_id": c.chunk_id,
            "page": c.page,
            "text": c.text,
            "score": round(float(hit.score), 4),
            "category": c.category,
            "rule_ids": list(c.rule_ids),
        }
