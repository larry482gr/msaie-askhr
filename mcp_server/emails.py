"""Template-based draft emails (BR-013, SR-005, SR-006). No LLM, no sending: the output is text only.

Templates: PTO request to the manager (POL-001 section 9.2, workflow spec section 3.8), a PTO query to HR
when the balance is insufficient (POL-001 section 6.4), and the international remote work request or
escalation (POL-003 section 8.3).
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, Optional

from .compliance import (
    ELIGIBLE, INSUFFICIENT, INTERNATIONAL_REQUEST, PTO_REQUEST, REQUEST_TYPES,
    check_policy_compliance, parse_date,
)
from .data import DataStore
from .envelope import INVALID_ARGUMENT, ToolError

DRAFT_STATUS = "Draft only – not sent."  # en dash, as in the workflow specification
_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December"]
_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_MANAGER_ALIASES = {"manager", "my manager", "line manager"}
_HR_ALIASES = {"hr", "human resources", "hr team"}


def number(n: int) -> str:
    """'three', 'nine', '12' (the specification writes small numbers as words)."""
    return _WORDS[n] if 0 <= n < len(_WORDS) else str(n)


def days(n: int, unit: str = "working") -> str:
    return f"{number(n)} {unit} day{'' if n == 1 else 's'}"


def format_range(start: date, end: date) -> str:
    def d(x: date, with_month: bool = True, with_year: bool = True) -> str:
        return f"{x.day}" + (f" {_MONTHS[x.month - 1]}" if with_month else "") + (f" {x.year}" if with_year else "")

    if start == end:
        return d(start)
    if (start.year, start.month) == (end.year, end.month):
        return f"{d(start, False, False)} to {d(end)}"
    if start.year == end.year:
        return f"{d(start, True, False)} to {d(end)}"
    return f"{d(start)} to {d(end)}"


def _recipient(recipient: Any, default_role: str, manager_name: str) -> str:
    """Returns the greeting name. Roles map to the manager or HR; anything else is used as written."""
    if recipient is None or (isinstance(recipient, str) and not recipient.strip()):
        recipient = default_role
    if not isinstance(recipient, str) or len(recipient) > 80 or _CONTROL.search(recipient):
        raise ToolError(INVALID_ARGUMENT, "recipient must be a short name or role (for example 'manager' or 'HR').")
    r = recipient.strip()
    if r.casefold() in _MANAGER_ALIASES or r.casefold() == manager_name.casefold():
        return manager_name.split()[0]
    if r.casefold() in _HR_ALIASES:
        return "HR team"
    return r


def draft_hr_email(store: DataStore, simulation_date: date, employee_id: Any, request_type: Any,
                   recipient: Any = None, details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if request_type not in REQUEST_TYPES:
        raise ToolError(INVALID_ARGUMENT, f"request_type must be one of {list(REQUEST_TYPES)}.")
    if details is None:
        details = {}
    if not isinstance(details, dict):
        raise ToolError(INVALID_ARGUMENT, "details must be an object.")

    # The numbers in the draft come from the compliance check, never from free text (BR-017).
    check = check_policy_compliance(
        store, simulation_date, employee_id=employee_id, request_type=request_type,
        start_date=details.get("start_date"), end_date=details.get("end_date"),
        requested_days=details.get("requested_days"), destination_country=details.get("destination_country"),
    )
    if check["status"] == INSUFFICIENT:
        raise ToolError(INVALID_ARGUMENT, "Cannot draft yet: " + (check["clarification"] or "information is missing."))

    if check["calculation"]["start_date"] is None:
        raise ToolError(INVALID_ARGUMENT, "Cannot draft yet: the start and end dates are needed for the email.")
    employee = store.employee(check["employee_id"])
    if request_type == PTO_REQUEST:
        subject, body, to = _pto(check, employee, recipient)
    else:
        subject, body, to = _international(check, employee, recipient)
    return {
        "subject": subject, "body": body, "recipient": to, "status": DRAFT_STATUS, "sent": False,
        "request_type": request_type, "employee_id": employee["employee_id"],
        "compliance_status": check["status"], "based_on": check["data_sources"],
    }


def _sign(employee) -> str:
    return f"Kind regards,\n{employee['name']}"


def _pto(check, employee, recipient):
    c = check["calculation"]
    period = format_range(parse_date(c["start_date"], "start_date"), parse_date(c["end_date"], "end_date"))
    manager = employee["manager_name"]
    if check["status"] == ELIGIBLE:
        greeting = _recipient(recipient, "manager", manager)
        subject = f"PTO Request \u2013 {period}"
        body = (
            f"Dear {greeting},\n\n"
            f"I would like to request {days(c['requested_days'])} of paid time off from {period}.\n\n"
            f"My current available PTO balance is {days(c['available_days'])}.\n\n"
            f"If approved, my remaining balance would be {days(c['remaining_after'])}.\n\n"
            "Please let me know whether you approve this request.\n\n" + _sign(employee)
        )
        return subject, body, "manager" if greeting == manager.split()[0] else greeting
    # Insufficient balance: the request cannot go to the manager as a standard request (BR-004, POL-001 section 6.4).
    greeting = _recipient(recipient, "HR", manager)
    subject = f"PTO Request \u2013 Balance Query for {period}"
    body = (
        f"Dear {greeting},\n\n"
        f"I would like to take {days(c['requested_days'])} of paid time off from {period}, "
        f"but my current available PTO balance is {days(c['available_days'])}, "
        f"which is {days(c['shortfall_days'])} short of the request.\n\n"
        "Could we discuss the alternatives available to me?\n\n" + _sign(employee)
    )
    return subject, body, greeting


def _international(check, employee, recipient):
    c = check["calculation"]
    period = format_range(parse_date(c["start_date"], "start_date"), parse_date(c["end_date"], "end_date"))
    where, excess = c["destination_country"], c["excess_days"]
    manager = employee["manager_name"]
    if excess:
        greeting = _recipient(recipient, "HR", manager)
        subject = f"International Remote Work Exception Review \u2013 {where}, {period}"
        opening = (f"I would like to request an exception review for international remote work in {where}. "
                   "Nothing has been approved; this is a request for review.")
        review = "Exception review by HR, Tax and Information Security"
        closing = ("I understand that an exception review does not guarantee approval, and that the internal allowance "
                   "does not establish any legal, tax, immigration or social security exemption.")
    else:
        greeting = _recipient(recipient, "manager", manager)
        subject = f"International Remote Work Prior Approval Request \u2013 {where}, {period}"
        opening = (f"I would like to request prior approval to work remotely from {where}. "
                   "I understand that the arrangement may not begin before it has been approved.")
        review = "Prior approval (POL-003 section 5.2)"
        closing = ("I understand that an available allowance is not an approval, and that the internal allowance "
                   "does not establish any legal, tax, immigration or social security exemption.")
    body = (
        f"Dear {greeting},\n\n{opening}\n\n"
        f"Employee ID: {employee['employee_id']}\n"
        f"Employment country: {c['employment_country']}\n"
        f"Destination: {where}\n"
        f"Requested period: {period} ({days(c['requested_days'], 'calendar')})\n"
        f"Recorded usage in {c['year']}: {days(c['days_used'], 'calendar')}\n"
        f"Remaining allowance: {days(c['remaining_allowance'], 'calendar')}\n"
        f"Excess over the {c['annual_limit']}-day annual allowance: {days(excess, 'calendar')}\n"
        f"Requested review: {review}\n\n{closing}\n\n" + _sign(employee)
    )
    return subject, body, greeting
