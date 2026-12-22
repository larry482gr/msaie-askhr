"""A request may use only a limited amount of model time; a general benefits question is not about the user."""
import pytest

from app.service import TrackedLLM
from rag.answer import LLMError


class Slow:
    supports_timeout = True

    def __init__(self):
        self.timeouts = []

    def complete(self, messages, timeout_s=None):
        self.timeouts.append(timeout_s)
        return "ok"


def test_the_model_call_gets_only_the_time_left_and_stops_when_it_is_used_up():
    now = [100.0]
    inner = Slow()
    llm = TrackedLLM(inner, clock=lambda: now[0])
    token = llm.start_budget(40)
    assert llm.complete([]) == "ok" and inner.timeouts == [40.0]
    now[0] += 30
    assert llm.complete([]) == "ok" and inner.timeouts[-1] == pytest.approx(10.0)
    now[0] += 9                                      # 1 s left: not worth a call
    with pytest.raises(LLMError) as exc:
        llm.complete([])
    assert exc.value.kind == "budget"
    assert llm.last_ok is True and llm.health()["status"] == "up"   # a used-up budget is not a provider failure, no cooldown
    llm.end_budget(token)
    now[0] += 500
    assert llm.complete([]) == "ok"                  # a new request (no budget set) is unaffected


def test_budget_zero_means_unlimited_and_clients_without_timeout_support_still_work():
    class Plain:
        def complete(self, messages):
            return "plain"

    llm = TrackedLLM(Plain())
    token = llm.start_budget(0)
    assert llm.complete([]) == "plain"
    llm.end_budget(token)
    token = llm.start_budget(30)
    assert llm.complete([]) == "plain"
    llm.end_budget(token)


def test_general_benefits_question_is_a_policy_question(make_service):
    import asyncio

    class Misreads:
        def complete(self, messages, *a, **k):
            return '{"intent": "benefits_question", "confidence": 0.9}'

    svc, _ = make_service(llm=Misreads())
    general = asyncio.run(svc.ask("What is the annual wellness allowance for an eligible full-time employee?"))
    assert general["status"] == "answered" and general["intent"] == "policy_question"
    personal = asyncio.run(svc.ask("Am I eligible for the wellness allowance?"))
    assert personal["intent"] == "benefits_question" and personal["status"] == "clarification"
