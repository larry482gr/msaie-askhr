"""EMBEDDER=onnx: the PyTorch-free embedder used on Render's 512 MB tier.

The unit tests replace chromadb's ONNX function with a stub, so they run without chromadb, onnxruntime or a model
download. The integration test uses the real model and compares it with the PyTorch path.
"""
import math
import sys
import types
from pathlib import Path

import pytest

from rag.config import ConfigError, DEFAULT_EMBEDDING_MODEL, Settings
from rag.embeddings import OnnxEmbedder, get_embedder


@pytest.fixture
def fake_chroma(monkeypatch):
    """A stand-in for chromadb.utils.embedding_functions.ONNXMiniLM_L6_V2 that returns unnormalised vectors."""
    class Fn:
        DOWNLOAD_PATH = Path("/original/default")
        calls = []

        def __call__(self, texts):
            Fn.calls.append(list(texts))
            return [[3.0, 4.0, 0.0] if "pto" in t else [0.0, 0.0, 2.0] for t in texts]

    mod = types.ModuleType("chromadb.utils.embedding_functions")
    mod.ONNXMiniLM_L6_V2 = Fn
    for name in ("chromadb", "chromadb.utils"):
        monkeypatch.setitem(sys.modules, name, sys.modules.get(name) or types.ModuleType(name))
    monkeypatch.setitem(sys.modules, "chromadb.utils.embedding_functions", mod)
    Fn.calls = []
    return Fn


def test_vectors_are_returned_as_unit_length_float_lists(fake_chroma):
    emb = OnnxEmbedder(DEFAULT_EMBEDDING_MODEL)
    q = emb.embed_query("pto days")
    assert q == pytest.approx([0.6, 0.8, 0.0]) and isinstance(q[0], float)
    docs = emb.embed_documents(["pto", "other"])
    assert [round(math.sqrt(sum(x * x for x in d)), 6) for d in docs] == [1.0, 1.0]
    assert fake_chroma.calls[-1] == ["pto", "other"]


def test_cache_dir_redirects_the_model_download(fake_chroma, tmp_path):
    OnnxEmbedder(DEFAULT_EMBEDDING_MODEL, str(tmp_path / "cache"))
    assert fake_chroma.DOWNLOAD_PATH == tmp_path / "cache" / "all-MiniLM-L6-v2"


def test_only_the_srs_model_is_allowed(fake_chroma):
    with pytest.raises(ValueError, match="only supports"):
        OnnxEmbedder("some/other-model")


def test_get_embedder_picks_onnx_and_reads_the_cache_variable(fake_chroma, monkeypatch, tmp_path):
    monkeypatch.setenv("ONNX_CACHE_DIR", str(tmp_path / "c"))
    s = Settings.from_env(env={"EMBEDDER": "onnx"})
    assert s.embedder == "onnx"
    emb = get_embedder(s)
    assert isinstance(emb, OnnxEmbedder) and emb.name == DEFAULT_EMBEDDING_MODEL
    assert fake_chroma.DOWNLOAD_PATH == tmp_path / "c" / "all-MiniLM-L6-v2"


def test_unknown_embedder_is_still_rejected():
    with pytest.raises(ConfigError):
        Settings.from_env(env={"EMBEDDER": "magic"})


def test_the_onnx_path_never_imports_torch(fake_chroma):
    for name in [m for m in sys.modules if m.split(".")[0] in ("torch", "sentence_transformers", "transformers")]:
        sys.modules.pop(name)
    OnnxEmbedder(DEFAULT_EMBEDDING_MODEL).embed_query("pto")
    assert not [m for m in sys.modules if m.split(".")[0] in ("torch", "sentence_transformers", "transformers")]


@pytest.mark.integration
def test_real_onnx_model_agrees_with_the_pytorch_model():
    pytest.importorskip("chromadb")
    pytest.importorskip("sentence_transformers")
    from rag.embeddings import HuggingFaceEmbedder

    texts = ["How many days of paid time off do I get?", "International remote work is limited to 30 calendar days."]
    onnx, torch_ = OnnxEmbedder(DEFAULT_EMBEDDING_MODEL), HuggingFaceEmbedder(DEFAULT_EMBEDDING_MODEL)
    for t in texts:
        a, b = onnx.embed_query(t), torch_.embed_query(t)
        assert len(a) == len(b) == 384
        assert sum(x * y for x, y in zip(a, b)) > 0.999, "ONNX and PyTorch vectors should be nearly identical"
