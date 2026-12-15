"""ChromaStore behaviour, using the offline HashingEmbedder (no model download).

Skipped when chromadb is not installed. These tests are the first check that the Chroma API
calls in rag/store.py work with the installed chromadb version.
"""
import pytest

pytest.importorskip("chromadb")

from rag.chunking import chunk_document  # noqa: E402
from rag.retriever import Retriever  # noqa: E402
from rag.store import ChromaStore, InMemoryStore  # noqa: E402


@pytest.fixture
def chunks(sample_doc):
    return chunk_document(sample_doc, category="leave")


def _filled(path, embedder, chunks, name="t_collection"):
    store = ChromaStore(path, name)
    store.reset()
    store.add(chunks, embedder.embed_documents([c.embed_text for c in chunks]))
    return store


def test_add_count_and_query(tmp_path, embedder, chunks):
    store = _filled(tmp_path, embedder, chunks)
    assert store.count() == len(chunks)
    top = Retriever(embedder, store).search("How many vacation days do full-time staff get?")[0]
    assert top["section_id"] == "3.1" and top["rule_ids"] == ["BR-001"] and top["page"] == 1


def test_ranking_and_scores_match_the_in_memory_store(tmp_path, embedder, chunks):
    chroma = _filled(tmp_path, embedder, chunks)
    mem = InMemoryStore()
    mem.add(chunks, embedder.embed_documents([c.embed_text for c in chunks]))
    q = embedder.embed_query("carry over unused vacation days")
    a = [(h.chunk.chunk_id, round(h.score, 4)) for h in chroma.query(q, 4)]
    b = [(h.chunk.chunk_id, round(h.score, 4)) for h in mem.query(q, 4)]
    assert [sc for _, sc in a] == [sc for _, sc in b]                       # same scores in the same order
    assert [x for x in a if x[1] > 0] == [x for x in b if x[1] > 0]         # same chunks wherever the score is not a tie
    # Chunks with a score of 0 are all tied (the hashing embedder gives no overlap): which of them Chroma
    # returns to fill the top k is arbitrary, so only the positive hits are compared by ID.


def test_filters_single_and_combined(tmp_path, embedder, chunks):
    store = _filled(tmp_path, embedder, chunks)
    q = embedder.embed_query("leave")
    assert {h.chunk.document_id for h in store.query(q, 5, {"document_id": "POL-900"})} == {"POL-900"}
    assert store.query(q, 5, {"document_id": "POL-900", "category": "leave"})
    assert store.query(q, 5, {"document_id": "POL-900", "category": "benefits"}) == []


def test_index_survives_a_restart(tmp_path, embedder, chunks):
    _filled(tmp_path, embedder, chunks)
    reopened = ChromaStore(tmp_path, "t_collection")  # new client, same directory
    assert reopened.count() == len(chunks)
    assert reopened.query(embedder.embed_query("manager approval"), 1)[0].chunk.section_id == "4.1"


def test_reset_empties_the_collection(tmp_path, embedder, chunks):
    store = _filled(tmp_path, embedder, chunks)
    store.reset()
    assert store.count() == 0
    assert store.query(embedder.embed_query("leave"), 3) == []


def test_metadata_round_trips(tmp_path, embedder, chunks):
    store = _filled(tmp_path, embedder, chunks)
    hit = store.query(embedder.embed_query("carry over"), 1)[0].chunk
    original = next(c for c in chunks if c.chunk_id == hit.chunk_id)
    for field in ("document_id", "document_title", "section_id", "section_title", "page", "category",
                  "rule_ids", "version", "effective_date", "file_name", "strategy", "text"):
        assert getattr(hit, field) == getattr(original, field), field
