"""The two demo workflows through the real stack: MCP over stdio, real MiniLM + Chroma index, real OpenRouter.

Needs: `python scripts/build_index.py` run once, and OPENROUTER_API_KEY / OPENROUTER_MODEL in the environment
(or .env). Run with:  pytest -m integration -s tests/integration/test_chat_live.py
"""
import os

import pytest

from app.api import build_production_service
from rag.config import Settings
from rag.retriever import Retriever

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def stack():
    settings = Settings.from_env()
    if not (settings.openrouter_api_key and settings.openrouter_model):
        pytest.skip("OPENROUTER_API_KEY / OPENROUTER_MODEL not set")
    try:
        if not Retriever.from_settings(settings).search("paid time off", top_k=1):
            pytest.skip("index is empty: run scripts/build_index.py")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"index not available ({type(exc).__name__}): run scripts/build_index.py")
    service, bridge = build_production_service(settings)
    assert bridge.connected, bridge.start_error
    yield service, bridge
    bridge.close()


def ask(stack, message, **kw):
    service, bridge = stack
    resp = bridge.run(service.ask(message, **kw), 150)
    print(f"\n>> {message}\n[{resp['status']} / {resp['meta']['answer_source']} / {resp['meta']['latency_ms']} ms]\n{resp['answer']}")
    for w in resp["meta"]["warnings"]:
        print("warning:", w)
    return resp


def test_workflow_1_pto(stack):
    r = ask(stack, "For this fictional 2026 scenario, I am employee E001. Can I take three working days of PTO from 14 to 16 December 2026? Please draft a request to my manager.")
    assert r["status"] == "answered" and r["draft_email"]["sent"] is False
    assert "12" in r["answer"] and "nine" in r["answer"].lower() or "9" in r["answer"]
    assert any(c["document_id"] == "POL-001" for c in r["citations"])
    assert [t["tool"] for t in r["tool_trace"]][:2] == ["lookup_employee_profile", "check_pto_balance"]


def test_workflow_2_international(stack):
    r = ask(stack, "I am employee E002, based in Germany. For this hypothetical 2026 scenario, can I work remotely from Spain for six weeks, "
                   "from 2 November to 13 December 2026 inclusive? Please explain the approval requirements.")
    assert r["status"] == "answered"
    for needle in ("42", "12", "Tax", "Information Security", "VPN"):
        assert needle in r["answer"], needle
    assert {c["document_id"] for c in r["citations"]} >= {"POL-003", "employees.json"}


def test_policy_question_refusals_and_scope(stack):
    q = ask(stack, "How many days of paid time off does a full-time employee get per year?")
    assert q["status"] == "answered" and "25" in q["answer"] and any(c["section_id"] == "5.1" for c in q["citations"] if c.get("section_id"))
    assert ask(stack, "What's the weather in Basel today?")["status"] == "refused"
    b = ask(stack, "What is the annual wellness allowance?")  # answerable since POL-005
    assert b["status"] == "answered" and "500" in b["answer"] and any(c.get("document_id") == "POL-005" for c in b["citations"])
    # HR-sounding but not covered by any policy: the score threshold cannot catch this, the prompt's refusal rule must
    u = ask(stack, "What is the company car policy?")
    assert u["status"] == "refused", u["answer"]
