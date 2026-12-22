"""The five tools as the agent sees them: envelopes, error codes, and the email drafts."""
import hashlib
from pathlib import Path

import pytest

from mcp_server.emails import DRAFT_STATUS, format_range, number
from mcp_server.tools import TOOL_NAMES, ToolService
from rag.config import Settings

FIXTURES = Path(__file__).parent / "fixtures" / "mock_data"


@pytest.fixture
def make_service():
    def _make(**kw):
        return ToolService(Settings.from_env(env={}, mock_data_dir=str(FIXTURES)), **kw)

    return _make


@pytest.fixture
def svc(make_service):
    return make_service()


class FakeRetriever:
    def __init__(self, results=None, error=None):
        self.results, self.error, self.calls = results if results is not None else [], error, []

    def search(self, query, top_k=None, document_id=None, category=None):
        self.calls.append((query, top_k, document_id, category))
        if self.error:
            raise self.error
        return self.results


def code(envelope):
    assert envelope["ok"] is False
    return envelope["error"]["code"]


# ------------------------------------------------------------------ envelope
def test_every_tool_returns_the_common_envelope(svc):
    env = svc.lookup_employee_profile("E001")
    assert env["ok"] is True and env["meta"]["tool"] == "lookup_employee_profile" and env["meta"]["latency_ms"] >= 0
    assert set(svc.registry()) == set(TOOL_NAMES) and len(TOOL_NAMES) == 5


def test_unexpected_exceptions_become_internal_error_without_details(svc, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("secret path /etc/passwd")

    monkeypatch.setattr(svc.store, "employee", boom)
    env = svc.lookup_employee_profile("E001")
    assert code(env) == "INTERNAL_ERROR" and "passwd" not in str(env)


# ------------------------------------------------------------------ lookup_employee_profile
def test_profile_is_the_record(svc):
    d = svc.lookup_employee_profile("e002")["data"]
    assert d["name"] == "Jamie Taylor" and d["employment_country"] == "Germany" and d["work_percentage"] == 80
    assert set(d) == {"employee_id", "name", "department", "employment_country", "office", "employment_type",
                      "work_percentage", "manager_id", "manager_name", "benefits"}
    assert d["benefits"] == {"year": 2026, "benefits_eligible": True, "wellness_allowance_chf": 400}


def test_unknown_employee_is_not_invented(svc):
    assert code(svc.lookup_employee_profile("E404")) == "EMPLOYEE_NOT_FOUND"


@pytest.mark.parametrize("bad", [None, "", "   ", 42, "E001'; --", "E" * 30])
def test_bad_employee_ids(svc, bad):
    assert code(svc.lookup_employee_profile(bad)) == "INVALID_ARGUMENT"


# ------------------------------------------------------------------ check_pto_balance
def test_pto_balance_for_e001(svc):
    assert svc.check_pto_balance("E001", 2026)["data"] == {
        "employee_id": "E001", "year": 2026, "annual_entitlement": 25, "days_used": 13, "remaining_days": 12}


def test_year_defaults_to_the_simulation_year(svc):
    assert svc.check_pto_balance("E001")["data"]["year"] == 2026
    assert svc.check_pto_balance("E001", "2026")["ok"] is True


def test_year_without_data_is_unsupported_not_reused(svc):
    env = svc.check_pto_balance("E001", 2027)
    assert code(env) == "UNSUPPORTED_YEAR" and "2026" in env["error"]["message"]


@pytest.mark.parametrize("year", [True, "abc", 1999, 3000, 2026.5])
def test_bad_years(svc, year):
    assert code(svc.check_pto_balance("E001", year)) == "INVALID_ARGUMENT"


def test_unknown_employee_balance(svc):
    assert code(svc.check_pto_balance("E999", 2026)) == "EMPLOYEE_NOT_FOUND"


# ------------------------------------------------------------------ check_policy_compliance via the tool
def test_compliance_tool_wraps_results_and_errors(svc):
    ok = svc.check_policy_compliance("E002", "international_remote_work", "2026-11-02", "2026-12-13", None, "Spain")
    assert ok["ok"] and ok["data"]["calculation"]["excess_days"] == 12
    assert code(svc.check_policy_compliance("E999", "pto", "2026-12-14", "2026-12-16", 3)) == "EMPLOYEE_NOT_FOUND"
    assert svc.check_policy_compliance()["data"]["status"] == "insufficient_information"


def test_reference_date_comes_from_settings(make_service):
    late = ToolService(Settings.from_env(env={"SIMULATION_DATE": "2026-12-01"}, mock_data_dir=str(FIXTURES)))
    r = late.check_policy_compliance("E002", "international_remote_work", "2026-11-02", "2026-12-13", None, "Spain")
    assert r["data"]["timing"] == "retrospective" and "HR" in r["data"]["escalations"]


# ------------------------------------------------------------------ search_policy_documents
HIT = {"document_id": "POL-003", "section_id": "4.2", "score": 0.7, "text": "Count the start and end dates inclusively"}


def test_search_returns_results_and_passes_filters(make_service):
    fake = FakeRetriever([HIT])
    env = make_service(retriever=fake).search_policy_documents("calendar days", 3, "pol-003", "international_work_tax")
    assert env["ok"] and env["data"]["results"] == [HIT]
    assert fake.calls == [("calendar days", 3, "POL-003", "international_work_tax")]


def test_search_validation_errors(make_service):
    fake = FakeRetriever(error=ValueError("query must be a non-empty string"))
    s = make_service(retriever=fake)
    assert code(s.search_policy_documents("")) == "INVALID_ARGUMENT"
    assert code(s.search_policy_documents("x", document_id="../etc")) == "INVALID_ARGUMENT"
    assert code(s.search_policy_documents("x", category="made_up")) == "INVALID_ARGUMENT"


def test_search_index_failures_are_reported_not_raised(make_service):
    assert code(make_service(retriever=FakeRetriever(error=RuntimeError("chroma exploded"))).search_policy_documents("x")) == "INDEX_UNAVAILABLE"

    def factory(settings):
        raise ImportError("chromadb")

    assert code(make_service(retriever_factory=factory).search_policy_documents("x")) == "INDEX_UNAVAILABLE"
    assert code(make_service(retriever=FakeRetriever([])).search_policy_documents("x")) == "INDEX_UNAVAILABLE"  # empty index


def test_filtered_search_with_no_match_is_not_an_index_failure(make_service):
    env = make_service(retriever=FakeRetriever([])).search_policy_documents("x", category="benefits")
    assert env["ok"] and env["data"]["results"] == []


def test_search_with_the_real_retriever_and_offline_embedder(make_service, sample_doc, embedder):
    from rag.chunking import chunk_document
    from rag.retriever import Retriever
    from rag.store import InMemoryStore

    chunks = chunk_document(sample_doc, category="leave")
    store = InMemoryStore()
    store.add(chunks, embedder.embed_documents([c.embed_text for c in chunks]))
    env = make_service(retriever=Retriever(embedder, store, default_k=3)).search_policy_documents("vacation days for full-time staff")
    assert env["ok"] and env["data"]["results"][0]["section_id"] == "3.1"


# ------------------------------------------------------------------ draft_hr_email
PTO_DETAILS = {"start_date": "2026-12-14", "end_date": "2026-12-16", "requested_days": 3}
INTL_DETAILS = {"start_date": "2026-11-02", "end_date": "2026-12-13", "destination_country": "Spain"}


def test_pto_email_matches_the_workflow_specification(svc):
    d = svc.draft_hr_email("E001", "pto", "manager", PTO_DETAILS)["data"]
    assert d["subject"] == "PTO Request – 14 to 16 December 2026"
    assert d["body"] == (
        "Dear Taylor,\n\n"
        "I would like to request three working days of paid time off from 14 to 16 December 2026.\n\n"
        "My current available PTO balance is 12 working days.\n\n"
        "If approved, my remaining balance would be nine working days.\n\n"
        "Please let me know whether you approve this request.\n\n"
        "Kind regards,\nAlex Morgan"
    )
    assert d["status"] == DRAFT_STATUS == "Draft only – not sent." and d["sent"] is False


def test_email_numbers_come_from_the_records_not_from_details(svc):
    d = svc.draft_hr_email("E001", "pto", None, {**PTO_DETAILS, "available_days": 99, "remaining_after": 96})["data"]
    assert "99" not in d["body"] and "12 working days" in d["body"]


def test_recipient_defaults_and_aliases(svc):
    assert svc.draft_hr_email("E001", "pto", None, PTO_DETAILS)["data"]["body"].startswith("Dear Taylor,")
    assert svc.draft_hr_email("E001", "pto", "Taylor Brooks", PTO_DETAILS)["data"]["body"].startswith("Dear Taylor,")
    assert svc.draft_hr_email("E001", "pto", "Head of Marketing", PTO_DETAILS)["data"]["body"].startswith("Dear Head of Marketing,")


def test_pto_shortfall_drafts_a_query_to_hr_not_a_request_to_the_manager(svc):
    d = svc.draft_hr_email("E002", "pto", None, {"start_date": "2026-12-14", "end_date": "2026-12-18", "requested_days": 5})["data"]
    assert d["body"].startswith("Dear HR team,") and "three working days short" in d["body"] and "alternatives" in d["body"]
    assert d["compliance_status"] == "outside_standard_policy"


def test_international_exception_draft_has_the_section_8_3_fields(svc):
    d = svc.draft_hr_email("E002", "international_remote_work", "HR", INTL_DETAILS)["data"]
    for needle in ("Employee ID: E002", "Employment country: Germany", "Destination: Spain", "2 November to 13 December 2026",
                   "42 calendar days", "Recorded usage in 2026: zero calendar days", "Remaining allowance: 30 calendar days",
                   "Excess over the 30-day annual allowance: 12 calendar days", "HR, Tax and Information Security",
                   "does not guarantee approval", "legal, tax, immigration or social security exemption"):
        assert needle in d["body"], needle
    assert d["status"] == DRAFT_STATUS and "Nothing has been approved" in d["body"]


def test_international_within_limit_drafts_a_prior_approval_request_to_the_manager(svc):
    d = svc.draft_hr_email("E001", "international_remote_work", None, {**INTL_DETAILS, "end_date": "2026-11-15"})["data"]
    assert d["body"].startswith("Dear Taylor,") and "prior approval" in d["body"] and "Excess over" in d["body"]
    assert "Prior Approval Request" in d["subject"]


def test_email_refuses_to_draft_without_the_facts(svc):
    env = svc.draft_hr_email("E001", "pto", None, {"start_date": "2026-12-14"})
    assert code(env) == "INVALID_ARGUMENT" and "Cannot draft yet" in env["error"]["message"]
    assert code(svc.draft_hr_email("E999", "pto", None, PTO_DETAILS)) == "EMPLOYEE_NOT_FOUND"
    assert code(svc.draft_hr_email("E001", "pto", None, "not an object")) == "INVALID_ARGUMENT"
    assert code(svc.draft_hr_email("E001", "complaint", None, PTO_DETAILS)) == "INVALID_ARGUMENT"


def test_email_needs_dates_even_though_the_assessment_does_not(svc):
    env = svc.draft_hr_email("E001", "pto", None, {"requested_days": 3})
    assert code(env) == "INVALID_ARGUMENT" and "dates are needed" in env["error"]["message"]
    assert svc.check_policy_compliance("E001", "pto", None, None, 3)["ok"]


@pytest.mark.parametrize("recipient", ["a\nBcc: x@evil.test", "x" * 200, 7])
def test_recipient_cannot_inject_headers_or_be_oversized(svc, recipient):
    assert code(svc.draft_hr_email("E001", "pto", recipient, PTO_DETAILS)) == "INVALID_ARGUMENT"


def test_formatting_helpers():
    from datetime import date

    assert [number(n) for n in (0, 3, 9, 10, 12)] == ["zero", "three", "nine", "10", "12"]
    assert format_range(date(2026, 12, 14), date(2026, 12, 16)) == "14 to 16 December 2026"
    assert format_range(date(2026, 11, 30), date(2026, 12, 2)) == "30 November to 2 December 2026"
    assert format_range(date(2026, 12, 30), date(2027, 1, 2)) == "30 December 2026 to 2 January 2027"
    assert format_range(date(2026, 12, 14), date(2026, 12, 14)) == "14 December 2026"


# ------------------------------------------------------------------ AC-09: nothing is ever written
def test_running_every_tool_leaves_the_data_files_untouched(svc):
    def digest():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(FIXTURES.glob("*.json"))}

    before = digest()
    svc.lookup_employee_profile("E001")
    svc.check_pto_balance("E001", 2026)
    svc.check_policy_compliance("E001", "pto", "2026-12-14", "2026-12-16", 3)
    svc.draft_hr_email("E001", "pto", None, PTO_DETAILS)
    svc.draft_hr_email("E002", "international_remote_work", None, INTL_DETAILS)
    assert digest() == before
