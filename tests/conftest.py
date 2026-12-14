from pathlib import Path

import pytest

from rag.embeddings import HashingEmbedder
from rag.ingest import parse_file
from rag.config import Settings
from rag.loaders import load_pages
from rag.parsing import parse_policy

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "POL-900_Sample_Leave.md"


class _Doc:
    def __init__(self, content, start):
        self.page_content = content
        self.metadata = {"start_index": start}


class FakeSplitter:
    """Fixed-window splitter with the two methods the chunker uses (no langchain needed)."""

    def __init__(self, size, overlap):
        self.size, self.overlap = size, overlap

    def _windows(self, text):
        step = max(self.size - self.overlap, 1)
        i, out = 0, []
        while True:
            out.append((i, text[i : i + self.size]))
            if i + self.size >= len(text):
                return out
            i += step

    def split_text(self, text):
        return [w for _, w in self._windows(text)]

    def create_documents(self, texts):
        return [_Doc(w, s) for s, w in self._windows(texts[0])]


@pytest.fixture
def fake_splitter_factory():
    return lambda size, overlap: FakeSplitter(size, overlap)


@pytest.fixture
def sample_path():
    return SAMPLE


@pytest.fixture
def sample_doc():
    return parse_policy(load_pages(SAMPLE), SAMPLE.name)


@pytest.fixture
def embedder():
    return HashingEmbedder()


@pytest.fixture
def make_settings(tmp_path):
    def _make(**overrides):
        env = {"POLICY_DIR": str(tmp_path / "policies"), "CHROMA_DIR": str(tmp_path / "chroma"), "EMBEDDER": "hashing"}
        return Settings.from_env(env=env, **overrides)

    return _make
