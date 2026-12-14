"""Embedding models behind a small interface.

Production uses HuggingFaceEmbeddings with sentence-transformers/all-MiniLM-L6-v2 (SRS FR-4, SC-5).
HashingEmbedder is a deterministic, dependency-free stand-in for unit tests and CI only: it needs
no model download and has no semantic understanding, so it must never be used for evaluation.
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import List, Protocol, Sequence


class Embedder(Protocol):
    name: str

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]: ...

    def embed_query(self, text: str) -> List[float]: ...


class HuggingFaceEmbedder:
    def __init__(self, model_name: str):
        from langchain_huggingface import HuggingFaceEmbeddings

        self.name = model_name
        # normalised vectors: cosine similarity == dot product
        self._model = HuggingFaceEmbeddings(
            model_name=model_name, encode_kwargs={"normalize_embeddings": True}
        )

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        return [[float(x) for x in v] for v in self._model.embed_documents(list(texts))]

    def embed_query(self, text: str) -> List[float]:
        return [float(x) for x in self._model.embed_query(text)]


_STOP = frozenset(
    "a an and are as at be by can do does for from how i if in is it of on or my our the to what when "
    "which who will with you your".split()
)


class HashingEmbedder:
    """Bag-of-words hashing embedder (tests/CI only)."""

    def __init__(self, dim: int = 512):
        self.name = f"hashing-{dim}"
        self.dim = dim

    def _vec(self, text: str) -> List[float]:
        v = [0.0] * self.dim
        for tok in re.findall(r"[a-z0-9]+", text.lower()):
            if tok in _STOP:
                continue
            if len(tok) > 3 and tok.endswith("s"):
                tok = tok[:-1]
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            v[h % self.dim] += 1.0
        norm = math.sqrt(sum(x * x for x in v))
        return [x / norm for x in v] if norm else v

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._vec(text)


def get_embedder(settings) -> Embedder:
    if settings.embedder == "hashing":
        return HashingEmbedder()
    return HuggingFaceEmbedder(settings.embedding_model)
