"""Deterministic compliance assessment (BR-001 to BR-010, BR-014, BR-018).

Pure functions over the read-only data. Nothing here approves a request or changes a record (BR-012):
the only possible outcomes are `eligible_subject_to_approval`, `outside_standard_policy` and
`insufficient_information`.

Formulas (CONTRACT section 5, POL-001 section 5.3, POL-003 sections 4.2 and 4.3):
    international days  = (end - start) + 1                     calendar days, both ends inclusive
    excess              = max(0, days_used + requested - annual_limit)
    PTO remaining_after = remaining_days - requested_days       negative => outside the standard policy
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from .data import INTERNATIONAL, PTO, EMPLOYEES, DataStore, normalise_employee_id
from .envelope import INVALID_ARGUMENT, ToolError

ELIGIBLE = "eligible_subject_to_approval"
OUTSIDE = "outside_standard_policy"
INSUFFICIENT = "insufficient_information"

PTO_REQUEST = "pto"
INTERNATIONAL_REQUEST = "international_remote_work"
REQUEST_TYPES = (PTO_REQUEST, INTERNATIONAL_REQUEST)

# POL-003 section 5.2 names the manager (operational coverage) and HR (compliance reviews); POL-006 section 8.3 restates
# that international remote work needs prior human approval. Re-check the roles here if POL-006 changes them.
INTERNATIONAL_APPROVERS = ["manager", "hr"]
EXCEPTION_REVIEWERS = ["HR", "Tax", "Information Security"]  # BR-008

LEGAL_NOTICE = (
    "Internal policy limits do not establish any legal, tax, immigration or social security exemption. "
    "This is not legal or tax advice and does not guarantee regulatory compliance; individual assessments "
    "are referred to HR and the relevant qualified specialists (BR-018, POL-003 section 6.2)."
)
SECURITY_REQUIREMENTS = [
    "Use a company-managed device (BR-009, POL-004 section 4.1; POL-003 section 6.3).",
    "Use the company VPN when accessing company systems remotely (BR-010, POL-004 section 5.1; POL-003 section 6.3).",
    "Information Security may assess destination-specific risks (POL-003 section 6.3).",
]

MAX_REQUESTED_DAYS = 366
MAX_TEXT = 60


# ---------------------------------------------------------------- input parsing
def parse_date(value: Any, name: str) -> date:
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ToolError(INVALID_ARGUMENT, f"{name} must be an ISO date (YYYY-MM-DD).")
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ToolError(INVALID_ARGUMENT, f"{name} must be an ISO date (YYYY-MM-DD), got {value[:30]!r}.") from None


def parse_days(value: Any, name: str = "requested_days") -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value):
        raise ToolError(INVALID_ARGUMENT, f"{name} must be a whole number of days.")
    days = int(value)
    if not 1 <= days <= MAX_REQUESTED_DAYS:
        raise ToolError(INVALID_ARGUMENT, f"{name} must be between 1 and {MAX_REQUESTED_DAYS}.")
    return days


def inclusive_days(start: date, end: date) -> int:
    """Calendar days from start to end with both ends counted (POL-003 section 4.2)."""
    return (end - start).days + 1


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


# ---------------------------------------------------------------- result shape
def _result(request_type: Optional[str], employee_id: Optional[str], status: str, **extra: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "request_type": request_type,
        "employee_id": employee_id,
        "status": status,
        "timing": None,
        "calculation": None,
        "applied_rules": [],
        "required_approvals": [],
        "escalations": [],
        "policy_references": [],
        "requirements": [],
        "notes": [],
        "missing": [],
        "clarification": None,
        "data_sources": [],
    }
    out.update(extra)
    return out


def _insufficient(request_type, employee_id, *, missing=None, clarification, rules=("BR-014",), references=(), sources=()):
    return _result(
        request_type,
        employee_id,
        INSUFFICIENT,
        missing=list(missing or []),
        clarification=clarification,
        applied_rules=list(rules),
        policy_references=list(references),
        data_sources=list(sources),
    )


def _timing_notes(start: Optional[date], simulation_date: date, request_type: str):
    """`prospective` only if the request starts after the simulation date (DD-001)."""
    if start is None:
        return None, [f"No dates were provided, so the request was assessed against the {simulation_date.year} record and its timing "
                      "(prospective or retrospective) could not be determined. Dates are needed before the request is submitted."], []
    if start > simulation_date:
        return "prospective", [], []
    note = (
        f"The requested start date {start.isoformat()} is not after the reference date "
        f"{simulation_date.isoformat()}, so this is a retrospective request. "
    )
    if request_type == INTERNATIONAL_REQUEST:
        return "retrospective", [note + "Refer it to HR; retrospective approval is not granted (POL-003 section 5.4)."], ["POL-003 section 5.4"]
    return "retrospective", [note + "POL-001 does not cover retrospective requests; refer to HR."], []


# ---------------------------------------------------------------- entry point
def check_policy_compliance(
    store: DataStore,
    simulation_date: date,
    employee_id: Any = None,
    request_type: Any = None,
    start_date: Any = None,
    end_date: Any = None,
    requested_days: Any = None,
    destination_country: Any = None,
) -> Dict[str, Any]:
    """Assess a request against the business rules. Never approves anything."""
    if _blank(request_type):
        return _insufficient(None, None, missing=["request_type"],
                             clarification="Is this a PTO request or an international remote work request?")
    if request_type not in REQUEST_TYPES:
        raise ToolError(INVALID_ARGUMENT, f"request_type must be one of {list(REQUEST_TYPES)}.")

    # BR-014: ask before looking anything up. Dates are optional when a duration is given (POL-003 section 5.1
    # "dates or duration"; the workflow specification's alternative scenarios give a duration only).
    missing = [] if not _blank(employee_id) else ["employee_id"]
    if request_type == PTO_REQUEST:
        if _blank(requested_days):
            missing.append("requested_days")
    else:
        if _blank(destination_country):
            missing.append("destination_country")
        if _blank(requested_days) and _blank(start_date) and _blank(end_date):
            missing.append("duration")  # dates or requested_days
    if _blank(start_date) != _blank(end_date):
        missing.append("end_date" if _blank(end_date) else "start_date")
    if missing:
        return _insufficient(
            request_type,
            None if _blank(employee_id) else normalise_employee_id(employee_id),
            missing=missing,
            clarification="Please provide: " + ", ".join(
                "the requested duration (start and end dates, or the number of days)" if m == "duration" else m
                for m in missing) + ".",
        )

    emp_id = normalise_employee_id(employee_id)
    employee = store.employee(emp_id)  # EMPLOYEE_NOT_FOUND propagates (FR-006)
    start = end = None
    if not _blank(start_date):
        start, end = parse_date(start_date, "start_date"), parse_date(end_date, "end_date")
        if end < start:
            raise ToolError(INVALID_ARGUMENT, "end_date must not be before start_date.")

    if request_type == PTO_REQUEST:
        return _assess_pto(store, simulation_date, employee, start, end, parse_days(requested_days))
    return _assess_international(store, simulation_date, employee, start, end, requested_days, destination_country)


# ---------------------------------------------------------------- PTO
def _assess_pto(store, simulation_date, employee, start: Optional[date], end: Optional[date], requested: int) -> Dict[str, Any]:
    emp_id = employee["employee_id"]
    sources = [EMPLOYEES, PTO]

    if start is not None and start.year != end.year:  # POL-001 section 5.4
        return _insufficient(PTO_REQUEST, emp_id, rules=("BR-014",), references=("POL-001 section 5.4",),
                             clarification="The request spans two calendar years. Please submit one request per year, or refer it to HR.")
    year = start.year if start else simulation_date.year
    span = inclusive_days(start, end) if start else None
    if span is not None and requested > span:
        return _insufficient(PTO_REQUEST, emp_id, rules=("BR-014",), references=("POL-001 section 6.1",), sources=[EMPLOYEES],
                             clarification=(f"{requested} working days do not fit in {span} calendar day(s) "
                                            f"({start.isoformat()} to {end.isoformat()}). Please confirm the dates and the number of working days."))

    record = store.pto(emp_id, year)
    if record is None:
        return _insufficient(PTO_REQUEST, emp_id, rules=("BR-014",), references=("POL-001 section 5.4",), sources=[EMPLOYEES],
                             clarification=f"There is no PTO record for {year} in the demonstration data. Refer the request to HR.")
    if record["remaining_days"] != record["annual_entitlement"] - record["days_used"]:
        return _insufficient(PTO_REQUEST, emp_id, rules=("BR-014",), references=("POL-001 section 5.3",), sources=sources,
                             clarification="The recorded PTO balance is inconsistent. Refer it to HR; no balance is assumed.")

    available = record["remaining_days"]
    after = available - requested
    short = max(0, requested - available)
    timing, notes, extra_refs = _timing_notes(start, simulation_date, PTO_REQUEST)
    escalations = ["HR"] if (short or timing == "retrospective") else []
    rules = ["BR-001" if employee["work_percentage"] == 100 else "BR-002", "BR-003"] + (["BR-004"] if short else [])
    refs = ["POL-001 section 5.3", "POL-001 section 6.2", "POL-001 section 6.3", "POL-006 section 6.3"]
    if short:
        refs.append("POL-001 section 6.4")
        notes.append("The request exceeds the available balance and cannot proceed under the standard policy; contact HR to discuss alternatives.")
    else:
        notes.append("A sufficient balance does not constitute approval; the manager must approve before leave is taken.")
    notes.append("The remaining balance after the request is hypothetical; the stored balance is not changed.")

    return _result(
        PTO_REQUEST, emp_id, OUTSIDE if short else ELIGIBLE,
        timing=timing,
        calculation={
            "year": year, "start_date": start.isoformat() if start else None, "end_date": end.isoformat() if end else None,
            "annual_entitlement": record["annual_entitlement"], "days_used": record["days_used"],
            "available_days": available, "requested_days": requested,
            "remaining_after": after, "shortfall_days": short,
        },
        applied_rules=rules,
        required_approvals=[] if short else ["manager"],
        escalations=escalations,
        policy_references=refs + extra_refs,
        notes=notes,
        data_sources=sources,
    )


# ---------------------------------------------------------------- international remote work
def _assess_international(store, simulation_date, employee, start: Optional[date], end: Optional[date], stated_days: Any, destination: Any) -> Dict[str, Any]:
    emp_id = employee["employee_id"]
    sources = [EMPLOYEES, INTERNATIONAL]
    if not isinstance(destination, str) or len(destination.strip()) > MAX_TEXT:
        raise ToolError(INVALID_ARGUMENT, "destination_country must be a country name.")
    destination = destination.strip()

    if destination.casefold() == str(employee["employment_country"]).casefold():
        return _insufficient(INTERNATIONAL_REQUEST, emp_id, rules=("BR-005",), references=("POL-002", "POL-003 section 2"), sources=[EMPLOYEES],
                             clarification=(f"{destination} is the employment country of {emp_id}, so this is domestic remote work "
                                            "(POL-002), not international remote work. Domestic remote work is limited to three working days "
                                            "per week and needs your manager's approval (POL-002 section 5.1, POL-006 section 7.2). "
                                            "How many other remote working days do you already have arranged in that week? "
                                            "If you meant a different country, tell me which."))
    if start is not None and start.year != end.year:  # POL-003 section 4.4
        return _insufficient(INTERNATIONAL_REQUEST, emp_id, references=("POL-003 section 4.4",), sources=[EMPLOYEES],
                             clarification="The period spans two calendar years. Please split the request by year; cross-year requests are referred to HR.")

    days = inclusive_days(start, end) if start else parse_days(stated_days)
    if start and not _blank(stated_days) and parse_days(stated_days) != days:  # POL-003 section 4.2
        return _insufficient(INTERNATIONAL_REQUEST, emp_id, references=("POL-003 section 4.2",), sources=[EMPLOYEES],
                             clarification=(f"The dates {start.isoformat()} to {end.isoformat()} cover {days} calendar days (both ends counted), "
                                            f"but the stated duration is {int(stated_days)} days. Which is correct?"))

    year = start.year if start else simulation_date.year
    record = store.international(emp_id, year)
    if record is None:
        return _insufficient(INTERNATIONAL_REQUEST, emp_id, references=("POL-003 section 4.4",), sources=[EMPLOYEES],
                             clarification=f"There is no international remote work record for {year} in the demonstration data. Refer the request to HR; no usage is assumed.")
    if record["remaining_days"] != record["annual_limit"] - record["days_used"]:
        return _insufficient(INTERNATIONAL_REQUEST, emp_id, references=("POL-003 section 4.4",), sources=sources,
                             clarification="The recorded international usage is inconsistent. Refer it to HR; no balance is assumed.")

    limit, used = record["annual_limit"], record["days_used"]
    total = used + days
    excess = max(0, total - limit)
    timing, notes, extra_refs = _timing_notes(start, simulation_date, INTERNATIONAL_REQUEST)
    escalations = list(EXCEPTION_REVIEWERS) if excess else []
    if timing == "retrospective" and "HR" not in escalations:
        escalations.append("HR")

    refs = ["POL-003 section 4.1", "POL-003 section 4.2", "POL-003 section 4.3", "POL-003 section 5.2",
            "POL-003 section 6.2", "POL-003 section 6.3", "POL-004 section 9.2", "POL-004 section 4.1",
            "POL-004 section 5.1", "POL-006 section 8.3"]
    if excess:
        refs.append("POL-003 section 5.3")
        notes.append(f"The request exceeds the standard annual limit by {excess} calendar days and cannot proceed under the standard policy. "
                     "An exception review by HR, Tax and Information Security is required; an exception review does not guarantee approval.")
    else:
        refs.append("POL-003 section 4.5")
        notes.append("Within the remaining allowance: the request may proceed to prior approval review. It is not automatically approved, "
                     "and the destination is not automatically authorised.")
    notes.append("Prior approval is mandatory before the arrangement begins. The projected usage is hypothetical and is not recorded.")

    return _result(
        INTERNATIONAL_REQUEST, emp_id, OUTSIDE if excess else ELIGIBLE,
        timing=timing,
        calculation={
            "year": year, "employment_country": employee["employment_country"], "destination_country": destination,
            "start_date": start.isoformat() if start else None, "end_date": end.isoformat() if end else None,
            "annual_limit": limit, "days_used": used, "remaining_allowance": max(0, limit - used),
            "requested_days": days, "total_after_request": total, "excess_days": excess,
        },
        applied_rules=["BR-006", "BR-007"] + (["BR-008"] if excess else []) + ["BR-009", "BR-010", "BR-018"],
        required_approvals=list(INTERNATIONAL_APPROVERS),
        escalations=escalations,
        policy_references=refs + extra_refs,
        requirements=list(SECURITY_REQUIREMENTS),
        notes=notes + [LEGAL_NOTICE],
        data_sources=sources,
    )



# ---------------------------------------------------------------- benefits (BR-011, BR-015)
WELLNESS_FULL_TIME_CHF = 500  # BR-011, POL-005 section 5.1; part-time is proportional (POL-005 section 5.2)


def _num(x: float):
    return int(x) if float(x) == int(x) else round(float(x), 2)


def wellness_check(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Interpret the `benefits` field of a lookup_employee_profile result. Read-only; never a decision.

    Only the annual entitlement is recorded. Spending and claims are not, so a remaining balance can
    never be derived here (BR-015).
    """
    b = profile.get("benefits")
    pct = profile["work_percentage"]
    expected = _num(WELLNESS_FULL_TIME_CHF * pct / 100)
    out: Dict[str, Any] = {"status": "no_record", "year": None, "eligible": None, "recorded_chf": None,
                           "expected_chf": expected, "consistent": None, "work_percentage": pct,
                           "full_time_chf": WELLNESS_FULL_TIME_CHF, "applied_rules": ["BR-011", "BR-015"]}
    if not b:
        return out
    recorded = b.get("wellness_allowance_chf")
    eligible = b.get("benefits_eligible")
    out.update(status="record_found", year=b.get("year"), eligible=bool(eligible), recorded_chf=_num(recorded) if isinstance(recorded, (int, float)) and not isinstance(recorded, bool) else None)
    out["consistent"] = (out["recorded_chf"] == expected) if (eligible and out["recorded_chf"] is not None) else None
    return out
