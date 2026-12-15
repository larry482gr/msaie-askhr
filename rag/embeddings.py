"""Embedding models behind a small interface.

Production uses sentence-transformers/all-MiniLM-L6-v2 (SRS FR-4, SC-5), in one of two runtimes:
  - "huggingface": PyTorch through langchain-huggingface (the default; needs about 500 MB of memory on its own);
  - "onnx": the same model exported to ONNX and run by onnxruntime, with no PyTorch. This is what the 512 MB
    Render free tier needs. Vectors agree with the PyTorch ones to about 1e-5, so scores and thresholds carry over.
HashingEmbedder is a deterministic, dependency-free stand-in for unit tests and CI only: it needs
no model download and has no semantic understanding, so it must never be used for evaluation.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
from pathlib import Path
from typing import List, Optional, Protocol, Sequence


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


class OnnxEmbedder:
    """all-MiniLM-L6-v2 through onnxruntime, using the ONNX export that chromadb already ships and downloads.

    Same model, same 384 dimensions, same mean pooling and normalisation as the PyTorch path, but the process
    never imports torch, transformers or scikit-learn. `cache_dir` is where the exported model is stored; set it
    inside the project directory on Render so the build-time download is still there at runtime.
    """

    def __init__(self, model_name: str, cache_dir: Optional[str] = None):
        from .config import DEFAULT_EMBEDDING_MODEL

        if model_name != DEFAULT_EMBEDDING_MODEL:
            raise ValueError(f"EMBEDDER=onnx only supports {DEFAULT_EMBEDDING_MODEL} (got {model_name}); use EMBEDDER=huggingface")
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        if cache_dir and hasattr(ONNXMiniLM_L6_V2, "DOWNLOAD_PATH"):
            ONNXMiniLM_L6_V2.DOWNLOAD_PATH = Path(cache_dir) / "all-MiniLM-L6-v2"
        self.name = model_name
        self._fn = ONNXMiniLM_L6_V2()

    @staticmethod
    def _unit(vec) -> List[float]:
        v = [float(x) for x in vec]
        norm = math.sqrt(sum(x * x for x in v))
        return [x / norm for x in v] if norm else v

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        return [self._unit(v) for v in self._fn(list(texts))]

    def embed_query(self, text: str) -> List[float]:
        return self._unit(self._fn([text])[0])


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
    if settings.embedder == "onnx":
        return OnnxEmbedder(settings.embedding_model, os.environ.get("ONNX_CACHE_DIR") or None)
    return HuggingFaceEmbedder(settings.embedding_model)
