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


# ---------------------------------------------------------------- Phase 3 helpers (agent and API tests)
import asyncio  # noqa: E402
import hashlib  # noqa: E402
import json as _json  # noqa: E402

MOCK_FIXTURES = FIXTURES / "mock_data"


def make_hit(doc, section, score=0.7, title="Section", category="x"):
    return {"document_id": doc, "document_title": f"{doc} policy", "section_id": section, "section_title": f"{title} {section}",
            "chunk_id": f"{doc}:{section}:1", "page": 1, "text": f"Policy text of {doc} section {section}.",
            "score": score, "category": category, "rule_ids": []}


class FakeRetriever:
    """Stands in for the Chroma-backed retriever behind the search tool."""

    PTO = ("5.1", "5.2", "5.3", "6.2", "6.3", "6.4")
    INTL = ("4.1", "4.2", "4.3", "4.5", "5.2", "5.3", "6.2", "6.3")
    SECURITY = ("9.2", "5.1", "4.1", "3.2")
    APPROVALS = ("6.3", "6.5", "8.3", "13.2", "9.1", "9.2", "8.5")
    BENEFITS = ("4.1", "5.1", "5.2", "6.4")

    def __init__(self, score=0.7, error=None, results=None):
        self.score, self.error, self.fixed, self.calls = score, error, results, []

    def search(self, query, top_k=None, document_id=None, category=None):
        self.calls.append({"query": query, "top_k": top_k, "category": category})
        if self.error:
            raise self.error
        if self.fixed is not None:
            return self.fixed
        if category == "pto":
            return [make_hit("POL-001", s, self.score) for s in self.PTO]
        if category == "international_work_tax":
            return [make_hit("POL-003", s, self.score) for s in self.INTL]
        if category == "information_security":
            return [make_hit("POL-004", s, self.score) for s in self.SECURITY]
        if category == "approvals":
            return [make_hit("POL-006", s, self.score) for s in self.APPROVALS]
        if category == "benefits":
            return [make_hit("POL-005", s, self.score) for s in self.BENEFITS]
        return [make_hit("POL-003", "4.1", self.score), make_hit("POL-002", "7.2", self.score - 0.05)]


class FakeLLM:
    """Scripted language model. `understand` and `compose` return text for the two workflow prompts."""

    def __init__(self, understand=None, compose=None, qa=None, fail=False):
        self.understand_fn, self.compose_fn, self.qa_fn, self.fail = understand, compose, qa, fail
        self.calls = {"understand": 0, "compose": 0, "qa": 0}

    def complete(self, messages):
        from app.agent import answers
        from app.agent import understanding
        from rag.answer import LLMError

        if self.fail:
            raise LLMError("offline")
        system = messages[0]["content"]
        kind = "understand" if system.startswith("You read one message") else "compose" if system == answers.COMPOSE_SYSTEM else "qa"
        self.calls[kind] += 1
        fn = {"understand": self.understand_fn, "compose": self.compose_fn, "qa": self.qa_fn}[kind]
        if fn is None:
            if kind == "understand":
                return "{}"
            raise LLMError(f"no scripted {kind} reply")
        return fn(messages)


@pytest.fixture
def settings():
    return Settings.from_env(env={}, mock_data_dir=str(MOCK_FIXTURES))


@pytest.fixture
def make_service(settings):
    from app.agent.toolrunner import InProcessTools
    from app.service import ChatService
    from mcp_server.tools import ToolService

    def _make(llm=None, retriever=None, engine="simple", settings_=None, tools=None):
        s = settings_ or settings
        retriever = retriever if retriever is not None else FakeRetriever()
        tool_service = ToolService(s, retriever=retriever)
        return ChatService(s, tools or InProcessTools(tool_service), llm=llm, engine=engine), tool_service

    return _make


@pytest.fixture
def ask():
    """ask(service, message, **kw) -> response dict (runs the coroutine)."""
    def _ask(service, message, **kw):
        return asyncio.run(service.ask(message, **kw))

    return _ask


def mock_data_digest():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(MOCK_FIXTURES.glob("*.json"))}
