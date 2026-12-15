import pytest

from rag.chunking import chunk_document
from rag.retriever import Retriever
from rag.store import InMemoryStore


@pytest.fixture
def retriever(sample_doc, embedder):
    chunks = chunk_document(sample_doc, category="leave")
    store = InMemoryStore()
    store.add(chunks, embedder.embed_documents([c.embed_text for c in chunks]))
    return Retriever(embedder, store, default_k=3)


def test_most_relevant_section_ranks_first(retriever):
    top = retriever.search("How many vacation days do full-time staff get?")[0]
    assert (top["document_id"], top["section_id"]) == ("POL-900", "3.1")


def test_result_shape_matches_the_tool_contract(retriever):
    r = retriever.search("manager approval for leave")[0]
    assert set(r) >= {"document_id", "document_title", "section_id", "section_title", "chunk_id", "page", "text", "score"}
    assert r["section_id"] == "4.1" and r["page"] == 2 and r["rule_ids"] == ["BR-003"]


def test_scores_are_sorted_descending(retriever):
    scores = [r["score"] for r in retriever.search("vacation leave policy", top_k=6)]
    assert scores == sorted(scores, reverse=True)


def test_top_k_is_respected(retriever):
    assert len(retriever.search("leave", top_k=2)) == 2
    assert len(retriever.search("leave")) == 3          # default_k
    assert len(retriever.search("leave", top_k=20)) == 9  # fewer chunks than k


def test_filters(retriever):
    assert {r["document_id"] for r in retriever.search("leave", document_id="POL-900")} == {"POL-900"}
    assert retriever.search("leave", document_id="POL-001") == []
    assert retriever.search("leave", category="leave")
    assert retriever.search("leave", category="benefits") == []


@pytest.mark.parametrize("query", ["", "   ", None, "x" * 1001])
def test_bad_queries_are_rejected(retriever, query):
    with pytest.raises(ValueError):
        retriever.search(query)


@pytest.mark.parametrize("k", [0, -1, 21, 2.5, True])
def test_bad_top_k_is_rejected(retriever, k):
    with pytest.raises(ValueError):
        retriever.search("leave", top_k=k)


def test_unsupported_filter_key_is_rejected(embedder):
    store = InMemoryStore()
    with pytest.raises(ValueError):
        store.query(embedder.embed_query("x"), 1, {"section_id": "1"})
