import pytest

from rag.answer import REFUSAL_TEXT, LLMError, answer_question, build_messages, cited_sections
from rag.chunking import chunk_document
from rag.retriever import Retriever
from rag.store import InMemoryStore


class FakeLLM:
    def __init__(self, reply="", error=None):
        self.reply, self.error, self.calls = reply, error, []

    def complete(self, messages):
        self.calls.append(messages)
        if self.error:
            raise self.error
        return self.reply


@pytest.fixture
def retriever(sample_doc, embedder):
    chunks = chunk_document(sample_doc)
    store = InMemoryStore()
    store.add(chunks, embedder.embed_documents([c.embed_text for c in chunks]))
    return Retriever(embedder, store, default_k=3)


Q = "How many vacation days do full-time staff get?"


def test_grounded_answer_with_valid_citation(retriever):
    llm = FakeLLM("Full-time staff receive 25 vacation days per year [POL-900 §3.1].")
    r = answer_question(Q, retriever, llm, min_score=0.1)
    assert r.status == "answered" and r.warnings == []
    assert [(c["document_id"], c["section_id"]) for c in r.citations] == [("POL-900", "3.1")]
    assert len(llm.calls) == 1


def test_prompt_contains_the_excerpts_the_question_and_the_guardrails(retriever):
    llm = FakeLLM("ok [POL-900 §3.1]")
    answer_question(Q, retriever, llm, min_score=0.1)
    system, user = llm.calls[0]
    assert "Answer ONLY from the policy excerpts" in system["content"]
    assert "not legal, tax, immigration or social-security exemptions" in system["content"]
    assert Q in user["content"] and "[POL-900 §3.1] Sample Leave Policy - Vacation days (BR-001)" in user["content"]


def test_citation_to_a_section_that_was_not_retrieved_is_flagged_and_dropped(retriever):
    llm = FakeLLM("Twenty-five days [POL-900 §3.1]. Also see [POL-004 §9.9].")
    r = answer_question(Q, retriever, llm, min_score=0.1)
    assert [(c["document_id"], c["section_id"]) for c in r.citations] == [("POL-900", "3.1")]
    assert any("POL-004 §9.9" in w for w in r.warnings)


def test_answer_without_citations_falls_back_to_retrieved_sections_with_a_warning(retriever):
    r = answer_question(Q, retriever, FakeLLM("Twenty-five days."), min_score=0.1)
    assert r.status == "answered" and r.citations
    assert any("no valid inline citations" in w for w in r.warnings)


def test_no_evidence_refuses_without_calling_the_llm(retriever):
    llm = FakeLLM("should not be used")
    r = answer_question("best pizza topping", retriever, llm, min_score=0.9)
    assert r.status == "refused" and r.answer == REFUSAL_TEXT and r.citations == []
    assert llm.calls == []


def test_llm_failure_is_reported_not_raised(retriever):
    r = answer_question(Q, retriever, FakeLLM(error=LLMError("HTTP 429")), min_score=0.1)
    assert r.status == "error" and "429" in r.answer


def test_cited_sections_parses_combined_and_plain_forms():
    text = "A [POL-001 §5.1]. B [POL-002 §7.2, POL-003 §4.1]. C (POL-001 §10)."
    assert cited_sections(text) == {("POL-001", "5.1"), ("POL-002", "7.2"), ("POL-003", "4.1"), ("POL-001", "10")}


def test_openrouter_client_validates_its_configuration():
    from rag.answer import OpenRouterClient

    with pytest.raises(LLMError, match="OPENROUTER_API_KEY"):
        OpenRouterClient("", "m", "https://x")
    with pytest.raises(LLMError, match="OPENROUTER_MODEL"):
        OpenRouterClient("k", "", "https://x")


def test_openrouter_errors_never_contain_the_api_key(monkeypatch):
    import requests

    from rag.answer import OpenRouterClient

    class Resp:
        status_code = 401
        text = "unauthorized"

    monkeypatch.setattr(requests, "post", lambda *a, **k: Resp())
    with pytest.raises(LLMError) as exc:
        OpenRouterClient("sk-secret-123", "m", "https://x").complete([{"role": "user", "content": "hi"}])
    assert "sk-secret-123" not in str(exc.value) and "401" in str(exc.value)
