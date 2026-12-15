"""check_policy_compliance: the scenario numbers from workflow_specifications.md and the policies' worked examples."""
import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from mcp_server.compliance import (
    ELIGIBLE, INSUFFICIENT, OUTSIDE, check_policy_compliance, inclusive_days,
)
from mcp_server.data import DataStore
from mcp_server.envelope import EMPLOYEE_NOT_FOUND, INVALID_ARGUMENT, ToolError

FIXTURES = Path(__file__).parent / "fixtures" / "mock_data"
SIM = date(2026, 11, 1)


@pytest.fixture(scope="module")
def store():
    return DataStore(FIXTURES)


def check(store, **kw):
    return check_policy_compliance(store, SIM, **kw)


def pto(store, emp, days, start="2026-12-14", end="2026-12-16"):
    return check(store, employee_id=emp, request_type="pto", start_date=start, end_date=end, requested_days=days)


def intl(store, emp, start, end, country="Spain", **kw):
    return check(store, employee_id=emp, request_type="international_remote_work",
                 start_date=start, end_date=end, destination_country=country, **kw)


# ------------------------------------------------------------------ day counting
def test_six_weeks_is_42_calendar_days():
    assert inclusive_days(date(2026, 11, 2), date(2026, 12, 13)) == 42


def test_single_day_counts_as_one():
    assert inclusive_days(date(2026, 11, 2), date(2026, 11, 2)) == 1


# ------------------------------------------------------------------ Workflow 1: PTO
def test_e001_three_days_leaves_nine(store):
    r = pto(store, "E001", 3)
    assert r["status"] == ELIGIBLE and r["timing"] == "prospective"
    c = r["calculation"]
    assert (c["available_days"], c["requested_days"], c["remaining_after"], c["shortfall_days"]) == (12, 3, 9, 0)
    assert r["required_approvals"] == ["manager"] and r["escalations"] == []
    assert r["applied_rules"] == ["BR-001", "BR-003"]
    assert r["data_sources"] == ["employees.json", "pto_balances.json"]


def test_e002_five_days_exceeds_by_three(store):
    r = pto(store, "E002", 5, "2026-12-14", "2026-12-18")
    assert r["status"] == OUTSIDE
    assert (r["calculation"]["available_days"], r["calculation"]["shortfall_days"], r["calculation"]["remaining_after"]) == (2, 3, -3)
    assert r["escalations"] == ["HR"] and r["required_approvals"] == []
    assert "BR-004" in r["applied_rules"] and "BR-002" in r["applied_rules"]


def test_e004_exhausted_balance(store):
    r = pto(store, "E004", 1, "2026-12-14", "2026-12-14")
    assert r["status"] == OUTSIDE and r["calculation"]["available_days"] == 0 and r["calculation"]["shortfall_days"] == 1


def test_e005_exact_balance_is_eligible_and_leaves_zero(store):
    r = pto(store, "E005", 7, "2026-12-14", "2026-12-22")
    assert r["status"] == ELIGIBLE and r["calculation"]["remaining_after"] == 0
    assert r["required_approvals"] == ["manager"]  # a sufficient balance is still not an approval


def test_pto_more_working_days_than_calendar_days_asks_for_clarification(store):
    r = pto(store, "E001", 5, "2026-12-14", "2026-12-16")
    assert r["status"] == INSUFFICIENT and "working days" in r["clarification"]


def test_pto_cross_year_is_not_assessed(store):
    r = pto(store, "E001", 3, "2026-12-30", "2027-01-04")
    assert r["status"] == INSUFFICIENT and "two calendar years" in r["clarification"]


def test_pto_year_without_records_is_not_assessed(store):
    r = pto(store, "E001", 3, "2027-01-12", "2027-01-14")
    assert r["status"] == INSUFFICIENT and "2027" in r["clarification"]


# ------------------------------------------------------------------ Workflow 2: international remote work
def test_e002_spain_42_days_exceeds_by_12(store):
    r = intl(store, "E002", "2026-11-02", "2026-12-13")
    c = r["calculation"]
    assert r["status"] == OUTSIDE and r["timing"] == "prospective"
    assert (c["annual_limit"], c["days_used"], c["requested_days"], c["total_after_request"], c["excess_days"]) == (30, 0, 42, 42, 12)
    assert c["employment_country"] == "Germany" and c["destination_country"] == "Spain"
    assert r["escalations"] == ["HR", "Tax", "Information Security"]
    assert r["applied_rules"] == ["BR-006", "BR-007", "BR-008", "BR-009", "BR-010", "BR-018"]
    assert any("company-managed device" in x for x in r["requirements"])
    assert any("VPN" in x for x in r["requirements"])
    assert any("legal, tax, immigration or social security exemption" in n for n in r["notes"])  # AC-REMOTE-13
    assert r["data_sources"] == ["employees.json", "international_remote_work.json"]


def test_e001_14_days_is_within_the_limit(store):
    r = intl(store, "E001", "2026-11-02", "2026-11-15")
    assert r["calculation"]["requested_days"] == 14 and r["calculation"]["total_after_request"] == 14
    assert r["status"] == ELIGIBLE and r["escalations"] == [] and "BR-008" not in r["applied_rules"]
    assert "BR-007" in r["applied_rules"]  # still needs prior approval


def test_e003_25_more_days_on_top_of_10_exceeds_by_5(store):
    r = intl(store, "E003", "2026-11-02", "2026-11-26")
    c = r["calculation"]
    assert (c["days_used"], c["requested_days"], c["total_after_request"], c["excess_days"]) == (10, 25, 35, 5)
    assert r["status"] == OUTSIDE


def test_e005_exhausted_allowance_exceeds_by_5(store):
    r = intl(store, "E005", "2026-11-02", "2026-11-06")
    assert r["calculation"]["excess_days"] == 5 and r["calculation"]["remaining_allowance"] == 0
    assert r["status"] == OUTSIDE


def test_cumulative_example_from_pol_003_7_2(store):
    over = intl(store, "E003", "2026-11-02", "2026-11-22")   # 21 days on top of 10 used: excess 1
    exact = intl(store, "E003", "2026-11-02", "2026-11-21")  # 20 days: within the allowance
    assert over["calculation"]["excess_days"] == 1 and over["status"] == OUTSIDE
    assert exact["calculation"]["excess_days"] == 0 and exact["status"] == ELIGIBLE


def test_stated_duration_that_conflicts_with_the_dates_triggers_clarification(store):
    r = intl(store, "E002", "2026-11-02", "2026-12-13", requested_days=43)
    assert r["status"] == INSUFFICIENT and "42" in r["clarification"] and r["calculation"] is None
    ok = intl(store, "E002", "2026-11-02", "2026-12-13", requested_days=42)
    assert ok["status"] == OUTSIDE


def test_destination_equal_to_employment_country_is_domestic(store):
    r = intl(store, "E001", "2026-11-02", "2026-11-10", country="switzerland")
    assert r["status"] == INSUFFICIENT and "domestic" in r["clarification"]


def test_international_cross_year_and_missing_year(store):
    assert intl(store, "E001", "2026-12-20", "2027-01-05")["status"] == INSUFFICIENT
    r = intl(store, "E001", "2027-02-02", "2027-02-10")
    assert r["status"] == INSUFFICIENT and "2027" in r["clarification"]


# ------------------------------------------------------------------ timing (DD-001)
@pytest.mark.parametrize("start, timing", [("2026-11-02", "prospective"), ("2026-11-01", "retrospective"), ("2026-10-15", "retrospective")])
def test_timing_is_relative_to_the_simulation_date(store, start, timing):
    r = intl(store, "E001", start, "2026-11-10")
    assert r["timing"] == timing
    if timing == "retrospective":
        assert "HR" in r["escalations"] and any("5.4" in n for n in r["notes"])


def test_reference_date_cannot_be_passed_as_an_argument(store):
    with pytest.raises(TypeError):
        check_policy_compliance(store, SIM, employee_id="E001", request_type="pto", simulation_date="2020-01-01")  # type: ignore[call-arg]


# ------------------------------------------------------------------ missing information (BR-014)
def test_missing_request_type(store):
    r = check(store, employee_id="E001")
    assert r["status"] == INSUFFICIENT and r["missing"] == ["request_type"]


def test_international_without_details_lists_everything_to_ask_for(store):
    r = check(store, request_type="international_remote_work")
    assert r["status"] == INSUFFICIENT
    assert r["missing"] == ["employee_id", "destination_country", "duration"]
    assert r["data_sources"] == []  # nothing was looked up


def test_pto_missing_working_day_count(store):
    r = check(store, employee_id="E001", request_type="pto", start_date="2026-12-14", end_date="2026-12-18")
    assert r["status"] == INSUFFICIENT and r["missing"] == ["requested_days"]


def test_blank_strings_count_as_missing(store):
    r = check(store, employee_id="  ", request_type="pto", start_date="", end_date="2026-12-16", requested_days=3)
    assert r["missing"] == ["employee_id", "start_date"]


def test_only_one_date_asks_for_the_other(store):
    r = check(store, employee_id="E001", request_type="pto", start_date="2026-12-14", requested_days=3)
    assert r["status"] == INSUFFICIENT and r["missing"] == ["end_date"]


# ------------------------------------------------------------------ duration without dates (workflow spec alternative scenarios, POL-003 section 5.1)
def test_pto_scenarios_a_and_b_need_no_dates(store):
    a = check(store, employee_id="E002", request_type="pto", requested_days=5)
    b = check(store, employee_id="E004", request_type="pto", requested_days=1)
    assert a["status"] == OUTSIDE and a["calculation"]["shortfall_days"] == 3 and a["calculation"]["year"] == 2026
    assert b["status"] == OUTSIDE and b["calculation"]["available_days"] == 0
    assert a["timing"] is None and a["calculation"]["start_date"] is None and "No dates were provided" in a["notes"][0]


@pytest.mark.parametrize("emp, days, excess, status", [("E001", 14, 0, ELIGIBLE), ("E003", 25, 5, OUTSIDE), ("E005", 5, 5, OUTSIDE)])
def test_international_scenarios_with_a_duration_only(store, emp, days, excess, status):
    r = check(store, employee_id=emp, request_type="international_remote_work", destination_country="Spain", requested_days=days)
    assert r["calculation"]["excess_days"] == excess and r["status"] == status and r["timing"] is None


# ------------------------------------------------------------------ errors
def test_unknown_employee_is_an_error_not_an_invented_record(store):
    with pytest.raises(ToolError) as exc:
        pto(store, "E999", 3)
    assert exc.value.code == EMPLOYEE_NOT_FOUND


def test_employee_id_is_normalised(store):
    assert pto(store, " e001 ", 3)["employee_id"] == "E001"


@pytest.mark.parametrize("kw", [
    dict(request_type="sabbatical"),
    dict(employee_id="E001; DROP", request_type="pto", start_date="2026-12-14", end_date="2026-12-16", requested_days=3),
    dict(employee_id="E001", request_type="pto", start_date="14/12/2026", end_date="2026-12-16", requested_days=3),
    dict(employee_id="E001", request_type="pto", start_date="2026-12-16", end_date="2026-12-14", requested_days=3),
    dict(employee_id="E001", request_type="pto", start_date="2026-12-14", end_date="2026-12-16", requested_days=0),
    dict(employee_id="E001", request_type="pto", start_date="2026-12-14", end_date="2026-12-16", requested_days=2.5),
    dict(employee_id="E001", request_type="pto", start_date="2026-12-14", end_date="2026-12-16", requested_days=True),
    dict(employee_id="E001", request_type="international_remote_work", start_date="2026-11-02", end_date="2026-11-03", destination_country="x" * 200),
])
def test_invalid_arguments(store, kw):
    with pytest.raises(ToolError) as exc:
        check(store, **kw)
    assert exc.value.code == INVALID_ARGUMENT


def test_inconsistent_records_are_referred_to_hr_not_trusted(tmp_path, store):
    d = tmp_path / "mock"
    shutil.copytree(FIXTURES, d)
    rows = json.loads((d / "pto_balances.json").read_text())
    rows[0]["remaining_days"] = 99
    (d / "pto_balances.json").write_text(json.dumps(rows))
    r = check_policy_compliance(DataStore(d), SIM, employee_id="E001", request_type="pto",
                                start_date="2026-12-14", end_date="2026-12-16", requested_days=3)
    assert r["status"] == INSUFFICIENT and "inconsistent" in r["clarification"]


# ------------------------------------------------------------------ safety
def test_status_is_always_one_of_the_three_and_never_an_approval(store):
    results = [pto(store, e, n) for e in ("E001", "E002", "E004", "E005") for n in (1, 3)]
    results += [intl(store, e, "2026-11-02", "2026-12-13") for e in ("E001", "E002", "E003", "E004", "E005")]
    assert {r["status"] for r in results} <= {ELIGIBLE, OUTSIDE, INSUFFICIENT}
    assert all("approved" not in r["status"] for r in results)


def test_balance_is_not_changed_by_an_assessment(store):
    before = store.pto("E001", 2026)
    pto(store, "E001", 3)
    assert store.pto("E001", 2026) == before == {"employee_id": "E001", "year": 2026, "annual_entitlement": 25, "days_used": 13, "remaining_days": 12}


def test_lookups_return_copies(store):
    row = store.employee("E001")
    row["name"] = "Mallory"
    assert store.employee("E001")["name"] == "Alex Morgan"
