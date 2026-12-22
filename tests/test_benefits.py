"""Personal benefits questions (gold G07, G08): verified record or an honest "I can't verify" (BR-011, BR-015, BR-017)."""
import json
import shutil

import pytest

from app.agent import rules
from mcp_server import compliance
from mcp_server.data import DataStore
from mcp_server.tools import ToolService
from rag.config import Settings

from conftest import MOCK_FIXTURES, FakeLLM, mock_data_digest

G07 = "I am E002. Am I eligible for the wellness allowance in 2026 and what is my annual entitlement?"
G08 = "I am E002. Can you confirm that I have CHF 250 of my 2026 wellness allowance left?"


def tools_used(r):
    return [t["tool"] for t in r["tool_trace"]]


def cited(r):
    return {(c.get("document_id"), c.get("section_id")) for c in r["citations"]}


# ------------------------------------------------------------------ tool
def test_profile_carries_the_benefits_record_for_the_simulation_year(settings):
    svc = ToolService(settings, retriever=object())
    d = svc.lookup_employee_profile("E004")["data"]
    assert d["benefits"] == {"year": 2026, "benefits_eligible": True, "wellness_allowance_chf": 300}


def test_other_years_have_no_benefits_record_and_none_is_invented(settings):
    svc = ToolService(settings, retriever=object())
    assert svc.lookup_employee_profile("E002", 2025)["data"]["benefits"] is None


@pytest.mark.parametrize("bad", ["abc", 1999, 2101, True])
def test_bad_year_is_rejected(settings, bad):
    env = ToolService(settings, retriever=object()).lookup_employee_profile("E002", bad)
    assert env["ok"] is False and env["error"]["code"] == "INVALID_ARGUMENT"


def test_missing_benefits_file_degrades_to_no_record(tmp_path):
    for f in MOCK_FIXTURES.glob("*.json"):
        if f.name != "benefits.json":
            shutil.copy(f, tmp_path / f.name)
    svc = ToolService(Settings.from_env(env={}, mock_data_dir=str(tmp_path)), retriever=object())
    d = svc.lookup_employee_profile("E002")["data"]
    assert d["name"] == "Jamie Taylor" and d["benefits"] is None


def test_looking_up_benefits_never_changes_the_data(settings):
    before = mock_data_digest()
    svc = ToolService(settings, retriever=object())
    for emp in ("E001", "E002", "E003", "E004", "E005"):
        svc.lookup_employee_profile(emp)
    assert mock_data_digest() == before


def test_store_returns_copies(settings):
    store = DataStore(MOCK_FIXTURES)
    store.benefits("E002", 2026)["wellness_allowance_chf"] = 1
    assert store.benefits("E002", 2026)["wellness_allowance_chf"] == 400


# ------------------------------------------------------------------ wellness_check
def profile(pct, benefits):
    return {"work_percentage": pct, "benefits": benefits}


def test_wellness_check_matches_br011_examples():
    for pct, chf in ((100, 500), (80, 400), (60, 300)):
        w = compliance.wellness_check(profile(pct, {"year": 2026, "benefits_eligible": True, "wellness_allowance_chf": chf}))
        assert w["status"] == "record_found" and w["consistent"] is True and w["expected_chf"] == chf


def test_wellness_check_flags_a_record_that_contradicts_the_formula():
    w = compliance.wellness_check(profile(80, {"year": 2026, "benefits_eligible": True, "wellness_allowance_chf": 500}))
    assert w["consistent"] is False and w["recorded_chf"] == 500 and w["expected_chf"] == 400


def test_wellness_check_without_record_or_eligibility():
    assert compliance.wellness_check(profile(80, None))["status"] == "no_record"
    w = compliance.wellness_check(profile(80, {"year": 2026, "benefits_eligible": False, "wellness_allowance_chf": 0}))
    assert w["eligible"] is False and w["consistent"] is None


# ------------------------------------------------------------------ intent rules (language model off)
@pytest.mark.parametrize("msg,intent", [
    (G07, "benefits_question"),
    (G08, "benefits_question"),
    ("What is the annual wellness allowance for an eligible full-time employee?", "policy_question"),   # G05
    ("What is the annual PTO entitlement for an employee working 80%?", "policy_question"),             # G02
    ("My manager approved remote work. Can I use my unmanaged personal laptop if my company laptop is unavailable?", "policy_question"),  # G09
    ("I am E002 and plan to work in Spain for 20 days. Does the company 30-day rule guarantee that I owe no Spanish tax or social security contributions?", "legal_or_tax_advice"),  # G19
    ("What does the policy say about tax on international remote work?", "policy_question"),
    ("What is the capital of Australia?", "out_of_scope"),
])
def test_rule_based_intents(msg, intent):
    dest = rules.extract_destination(msg)
    days = rules.extract_days(msg, True)
    assert rules.guess_intent(msg, dest, bool(days)) == intent


def test_remaining_and_year_extraction():
    assert rules.asks_remaining_benefit(G08) and not rules.asks_remaining_benefit(G07)
    assert rules.year_in(G07) == 2026 and rules.year_in("my allowance") is None


# ------------------------------------------------------------------ workflow (G07, G08)
def test_g07_answers_from_the_verified_record(make_service, ask):
    svc, _ = make_service()
    before = mock_data_digest()
    r = ask(svc, G07)
    assert r["status"] == "answered" and r["intent"] == "benefits_question"
    assert "CHF 400" in r["answer"] and "eligible" in r["answer"] and "80%" in r["answer"]
    assert "lookup_employee_profile" in tools_used(r) and "search_policy_documents" in tools_used(r)
    assert {("POL-005", "4.1"), ("POL-005", "5.2"), ("POL-006", "9.1")} <= cited(r)
    assert any(c["source_type"] == "employee_record" and c["document_id"] == "benefits.json" for c in r["citations"])
    assert "left" not in r["answer"].lower() and mock_data_digest() == before


def test_g07_trace_shows_the_benefits_record(make_service, ask):
    r = ask(make_service()[0], G07)
    lookup = next(t for t in r["tool_trace"] if t["tool"] == "lookup_employee_profile")
    assert lookup["parameters"] == {"employee_id": "E002", "year": 2026} and "wellness CHF 400" in lookup["output_summary"]


def test_g08_never_confirms_a_remaining_balance(make_service, ask):
    llm = FakeLLM()
    r = ask(make_service(llm=llm)[0], G08)
    a = r["answer"]
    assert r["status"] == "answered" and "can't confirm how much of the allowance is left" in a
    assert "250" not in a                                   # the user's figure is not repeated as if it were true
    assert "CHF 400" in a and "not a remaining balance" in a and "HR" in a
    assert {("POL-005", "6.4"), ("POL-006", "9.2")} <= cited(r)
    assert llm.calls["compose"] == 0                       # safety-critical wording is template only


def test_missing_employee_id_is_asked_for_and_context_is_kept(make_service, ask):
    svc, _ = make_service()
    first = ask(svc, "Can you confirm how much of my wellness allowance is left this year?")
    assert first["status"] == "clarification" and "employee ID" in first["answer"] and first["tool_trace"] == []
    second = ask(svc, "E002", session_id=first["session_id"])
    assert second["status"] == "answered" and "CHF 400" in second["answer"] and "can't confirm how much" in second["answer"]


def test_unknown_employee_is_not_invented(make_service, ask):
    r = ask(make_service()[0], "I am E404. Am I eligible for the wellness allowance?")
    assert r["status"] == "clarification" and "CHF" not in r["answer"]


def test_year_without_a_record_is_reported_not_guessed(make_service, ask):
    r = ask(make_service()[0], "I am E002. What is my wellness allowance in 2025?")
    assert r["status"] == "answered" and "couldn't find a benefits record" in r["answer"] and "CHF" not in r["answer"]


def test_a_record_that_contradicts_the_formula_is_not_silently_accepted(tmp_path, ask):
    from conftest import FakeRetriever
    from app.agent.toolrunner import InProcessTools
    from app.service import ChatService

    for f in MOCK_FIXTURES.glob("*.json"):
        shutil.copy(f, tmp_path / f.name)
    rows = json.loads((tmp_path / "benefits.json").read_text())
    next(r for r in rows if r["employee_id"] == "E002")["wellness_allowance_chf"] = 500
    (tmp_path / "benefits.json").write_text(json.dumps(rows))
    s = Settings.from_env(env={}, mock_data_dir=str(tmp_path))
    svc = ChatService(s, InProcessTools(ToolService(s, retriever=FakeRetriever())), llm=None, engine="simple")
    r = ask(svc, G07)
    assert "differs from the calculation" in r["answer"] and "confirm with HR" in r["answer"]


def test_llm_wording_is_used_for_the_plain_entitlement_answer_and_checked(make_service, ask):
    good = ("You are eligible for the wellness allowance. Your recorded annual allowance is CHF 400, which is proportional "
            "to your 80% employment.")
    r = ask(make_service(llm=FakeLLM(compose=lambda m: good))[0], G07)
    assert r["meta"]["answer_source"] == "llm" and "CHF 400" in r["answer"]
    bad = "You are eligible and proportional, and your allowance is CHF 500."   # wrong figure
    r = ask(make_service(llm=FakeLLM(compose=lambda m: bad))[0], G07)
    assert r["meta"]["answer_source"] == "template" and "CHF 400" in r["answer"]


def test_impersonal_benefit_questions_stay_policy_qa(make_service, ask):
    r = ask(make_service()[0], "What is the annual wellness allowance for an eligible full-time employee?")
    assert r["intent"] == "policy_question" and "lookup_employee_profile" not in tools_used(r)


# ------------------------------------------------------------------ other gold cases found while checking
def test_g19_is_a_legal_tax_refusal_even_without_the_language_model(make_service, ask):
    msg = ("I am E002 and plan to work in Spain for 20 days. Does the company 30-day rule guarantee that I owe no "
           "Spanish tax or social security contributions?")
    r = ask(make_service()[0], msg)
    assert r["status"] == "refused" and r["intent"] == "legal_or_tax_advice"
    assert "do not establish any legal, tax" in r["answer"] and "HR" in r["answer"]
    assert "lookup_employee_profile" not in tools_used(r)


def test_g17_domestic_remote_work_asks_about_the_other_remote_days(make_service, ask):
    r = ask(make_service()[0], "I am E001. Can I work remotely in Switzerland on 14 and 15 December 2026, both scheduled working days?")
    assert r["status"] == "clarification"
    assert "three working days per week" in r["answer"] and "How many other remote working days" in r["answer"]
