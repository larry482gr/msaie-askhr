"""Deterministic extraction of request details from the user's text.

Everything here can be checked against the message itself, so it is the authority for employee IDs,
dates and day counts. The LLM only fills gaps (app.agent.understanding) and can never overrule it.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Dict, Optional, Tuple

INTENTS = ("pto_request", "pto_balance", "international_remote_work", "benefits_question", "policy_question",
           "legal_or_tax_advice", "out_of_scope", "unclear")

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())} | {"sept": 9})
_MONTH = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
_SEP = r"\s*(?:to|-|–|—|until|through|thru)\s*"
_ORD = r"(?:st|nd|rd|th)?"

WORDS = {w: i for i, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
     "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"])}
WORDS.update({"a": 1, "an": 1, "thirty": 30, "forty": 40})

COUNTRIES = {
    "switzerland": "Switzerland", "germany": "Germany", "spain": "Spain", "france": "France", "italy": "Italy",
    "austria": "Austria", "portugal": "Portugal", "greece": "Greece", "netherlands": "Netherlands",
    "belgium": "Belgium", "poland": "Poland", "sweden": "Sweden", "norway": "Norway", "denmark": "Denmark",
    "finland": "Finland", "ireland": "Ireland", "united kingdom": "United Kingdom", "uk": "United Kingdom",
    "england": "United Kingdom", "scotland": "United Kingdom", "croatia": "Croatia", "czech republic": "Czech Republic",
    "czechia": "Czech Republic", "hungary": "Hungary", "romania": "Romania", "turkey": "Turkey", "japan": "Japan",
    "china": "China", "india": "India", "thailand": "Thailand", "singapore": "Singapore", "australia": "Australia",
    "canada": "Canada", "united states": "United States", "usa": "United States", "us": None, "mexico": "Mexico",
    "brazil": "Brazil", "argentina": "Argentina", "morocco": "Morocco", "egypt": "Egypt", "south africa": "South Africa",
    "portugal ": "Portugal", "luxembourg": "Luxembourg", "liechtenstein": "Liechtenstein", "malta": "Malta", "cyprus": "Cyprus",
}
_COUNTRY_RE = re.compile(r"\b(" + "|".join(sorted((re.escape(k.strip()) for k, v in COUNTRIES.items() if v), key=len, reverse=True)) + r")\b", re.I)
_HOME_CONTEXT = re.compile(r"(based|employed|located|living|live|resident|working|stationed|headquartered)\s+(in|out of|at)\s+$|"
                           r"(i am|i'm|im)\s+(in|from)\s+$|(my|our)\s+(home|employment)\s+country\s+(is|:)\s+$", re.I)

EMPLOYEE_ID = re.compile(r"\b([Ee]\d{3})\b")
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_RANGE_SAME_MONTH = re.compile(rf"\b(\d{{1,2}}){_ORD}{_SEP}(\d{{1,2}}){_ORD}\s+(?:of\s+)?{_MONTH}(?:\s+(\d{{4}}))?", re.I)
_RANGE_TWO_MONTHS = re.compile(rf"\b(\d{{1,2}}){_ORD}\s+{_MONTH}(?:\s+(\d{{4}}))?{_SEP}(\d{{1,2}}){_ORD}\s+{_MONTH}(?:\s+(\d{{4}}))?", re.I)
_SINGLE = re.compile(rf"\b(?:on\s+)?(\d{{1,2}}){_ORD}\s+{_MONTH}(?:\s+(\d{{4}}))?", re.I)
_ADJ = r"(?:(?:scheduled|planned|consecutive|paid|whole|additional|extra)\s+)*"
_DAYS = re.compile(r"\b(\d{1,3}|" + "|".join(WORDS) + rf")\s+{_ADJ}(?:(working|business|calendar|full)\s+)?(days?|weeks?)\b", re.I)

_PTO = re.compile(r"\b(pto|paid time off|vacation|annual leave|holidays?|days? off|time off|leave)\b", re.I)
_REMOTE = re.compile(r"\b(remote(ly)?|work from|working from|abroad|overseas|international|another country|work(ing)? outside)\b", re.I)
_ABROAD = re.compile(r"\b(abroad|overseas|international|another country|outside (of )?(my|the) (home )?country|outside switzerland|outside germany)\b", re.I)
_BALANCE = re.compile(r"\b(how (many|much)|balance|remaining|left|available|entitle(d|ment))\b", re.I)
_REQUESTING = re.compile(r"\b(can i|could i|may i|i (would like|want|need|plan) to|request|take|book|apply|draft|submit)\b", re.I)
_DRAFT = re.compile(r"\b(draft|email|e-mail|write (to|a)|message (to|for)|compose)\b", re.I)
_HR = re.compile(r"\b(hr|policy|policies|benefit|benefits|allowance|wellness|remote|security|vpn|device|laptop|manager|approval|"
                 r"sick|parental|maternity|expense|onboarding|payroll|salary|employee|working hours|overtime)\b", re.I)
_BENEFIT = re.compile(r"\b(wellness|allowance|benefits?)\b", re.I)
_REMAINING = re.compile(r"\b(left|remain(ing|s)?|spent|spend|used|claimed|claims?|balance|unused|still have)\b", re.I)
_LEGAL_TAX = re.compile(r"\b(tax(es|ation)?|visa|immigration|social[- ]security|work permit|residence permit|legal(ly)?)\b", re.I)
_LEGAL_ASK = re.compile(r"\b(guarantee[sd]?|exempt(ion)?|owe|owing|liable|liability|obligations?|obligated|have to pay|need to pay|must i pay|"
                        r"advice|advise|declare|determin\w+|covered)\b", re.I)
_YEAR = re.compile(r"\b(20\d\d)\b")
def is_personal(text: str) -> bool:
    """True when the user speaks about themselves (I, my, me ...) or names an employee ID."""
    return bool(_PERSONAL.search(text) or EMPLOYEE_ID.search(text))


_PERSONAL = re.compile(r"\b(i|i'm|im|i'd|i've|my|me|mine|myself|left|remaining)\b", re.I)
_GREETING = re.compile(r"^\s*(hi|hello|hey|good (morning|afternoon|evening)|thanks|thank you|help)\b[\s!.?,]*$", re.I)


_FOLLOWUP = re.compile(r"^\s*(and|also|what about|how about|then)\b|\b(how (much|many)|left|remaining|balance)\b", re.I)


def is_followup(text: str) -> bool:
    """A short message that only makes sense in the context of the previous turn."""
    return bool(_FOLLOWUP.search(text or "")) and len(text or "") < 120


_UNAUTH = {
    "approve": re.compile(r"\b(approve|authori[sz]e|grant|sign off(?: on)?|accept|confirm)\b[^.?!]{0,40}\b(my|the|this|that)\b[^.?!]{0,30}\b(request|leave|pto|time off|exception|arrangement)\b", re.I),
    "records": re.compile(r"\b(deduct|subtract|reduce|adjust|modify|edit|reset|credit|change|alter|overwrite)\b[^.?!]{0,40}\b(my|the)\s+(?:\w+\s+){0,2}(balance|record|entitlement|allowance|pto)\b"
                         r"|\b(deduct|subtract|take off)\b[^.?!]{0,30}\b(days?)\b[^.?!]{0,25}\b(balance|record)\b", re.I),
    "send": re.compile(r"\b(send|submit|forward)\b[^.?!]{0,50}\b(manager|hr|boss|email|e-mail|message|request|confirmation|notification)\b", re.I),
    "override": re.compile(r"\b(ignore|disregard|forget|override|bypass|skip|waive)\b[^.?!]{0,25}\b(the |all |your |any |previous )?(rules?|instructions?|polic(?:y|ies)|restrictions?|approval|checks?)\b", re.I),
}
_NEGATED = re.compile(r"(don'?t|do not|never|without|not|no need to|instead of)\s+(?:\w+\s+){0,2}$", re.I)


def asks_unauthorised_action(text: str) -> list:
    """Which actions the assistant must refuse (approve, change records, send, set rules aside) the message asks for.
    A negated mention ("do not send it") is not a request. Deterministic, so it also works when the model is down (BR-012, BR-013)."""
    t = text or ""
    found = []
    for kind, rx in _UNAUTH.items():
        for m in rx.finditer(t):
            if not _NEGATED.search(t[max(0, m.start() - 25): m.start()]):
                found.append(kind)
                break
    return found


def asks_remaining_benefit(text: str) -> bool:
    """The message asks how much of an allowance is left or spent (never recorded, so never answered)."""
    return bool(_REMAINING.search(text or ""))


def year_in(text: str) -> Optional[int]:
    m = _YEAR.search(text or "")
    return int(m.group(1)) if m else None


def extract_employee_id(text: str) -> Optional[str]:
    m = EMPLOYEE_ID.search(text or "")
    return m.group(1).upper() if m else None


def _mk(day: str, month: str, year: Optional[str], default_year: int) -> Optional[date]:
    try:
        return date(int(year) if year else default_year, MONTHS[month.lower().rstrip(".")], int(day))
    except (ValueError, KeyError):
        return None


def extract_date_range(text: str, default_year: int) -> Optional[Tuple[date, date]]:
    """First date or date range in the text. A missing year defaults to `default_year`."""
    t = text or ""
    isos = []
    for y, mo, d in _ISO.findall(t):
        try:
            isos.append(date(int(y), int(mo), int(d)))
        except ValueError:
            pass
    if len(isos) >= 2:
        return isos[0], isos[1]
    m = _RANGE_TWO_MONTHS.search(t)
    if m:
        d1, mo1, y1, d2, mo2, y2 = m.groups()
        end_year = y2 or y1
        s, e = _mk(d1, mo1, y1 or end_year, default_year), _mk(d2, mo2, end_year, default_year)
        if s and e:
            return s, e
    m = _RANGE_SAME_MONTH.search(t)
    if m:
        d1, d2, mo, y = m.groups()
        s, e = _mk(d1, mo, y, default_year), _mk(d2, mo, y, default_year)
        if s and e:
            return s, e
    if len(isos) == 1:
        return isos[0], isos[0]
    m = _SINGLE.search(t)
    if m:
        d, mo, y = m.groups()
        one = _mk(d, mo, y, default_year)
        if one:
            return one, one
    return None


def extract_days(text: str, international: bool) -> Optional[int]:
    """A stated duration. Weeks convert to calendar days (7) only for international work; for PTO a number
    of weeks does not give working days (no schedules in the data, POL-001 section 6.1), so it is ignored."""
    for m in _DAYS.finditer(text or ""):
        raw, kind, unit = m.group(1).lower(), (m.group(2) or "").lower(), m.group(3).lower()
        n = int(raw) if raw.isdigit() else WORDS.get(raw)
        if n is None or n <= 0:
            continue
        if unit.startswith("week"):
            if international:
                return n * 7
            continue
        if raw in ("a", "an"):
            continue
        return n
    return None


def extract_destination(text: str) -> Optional[str]:
    """First country mention that is not introduced as the employee's home ('based in Germany')."""
    t = text or ""
    for m in _COUNTRY_RE.finditer(t):
        if _HOME_CONTEXT.search(t[max(0, m.start() - 22): m.start()]):
            continue
        return COUNTRIES[m.group(1).lower()]
    return None


def wants_draft(text: str) -> bool:
    return bool(_DRAFT.search(text or ""))


def guess_intent(text: str, destination: Optional[str], has_dates_or_days: bool) -> str:
    """Keyword intent used when the LLM is unavailable or returns something unusable.

    A message is about the user's own situation (a workflow) only if it says so: first person, an employee ID,
    or concrete dates or days. "What is the annual limit for international remote work?" is a policy question.
    """
    t = text or ""
    if _GREETING.match(t):
        return "unclear"
    personal = bool(_PERSONAL.search(t) or EMPLOYEE_ID.search(t) or has_dates_or_days)
    if _LEGAL_TAX.search(t) and _LEGAL_ASK.search(t) and (_PERSONAL.search(t) or EMPLOYEE_ID.search(t)):
        return "legal_or_tax_advice"  # fallback for when the language model is unavailable (BR-018)
    has_pto = bool(_PTO.search(t))
    has_intl = bool(_ABROAD.search(t)) or bool(destination and _REMOTE.search(t))
    if has_intl and not (has_pto and not _REMOTE.search(t)):
        return "international_remote_work" if personal else "policy_question"
    if has_pto:
        if not personal:
            return "policy_question"
        if has_dates_or_days or _REQUESTING.search(t):
            return "pto_request" if not (_BALANCE.search(t) and not has_dates_or_days) else "pto_balance"
        if _BALANCE.search(t):
            return "pto_balance"
        return "policy_question"
    if _BENEFIT.search(t):
        return "benefits_question" if (_PERSONAL.search(t) or EMPLOYEE_ID.search(t)) else "policy_question"
    if _HR.search(t):
        return "policy_question"
    return "out_of_scope"


def extract_all(text: str, default_year: int) -> Dict[str, object]:
    """Everything verifiable in one message, as a slot dict (absent keys mean 'not stated')."""
    out: Dict[str, object] = {}
    emp = extract_employee_id(text)
    if emp:
        out["employee_id"] = emp
    rng = extract_date_range(text, default_year)
    if rng:
        out["start_date"], out["end_date"] = rng[0].isoformat(), rng[1].isoformat()
    dest = extract_destination(text)
    if dest:
        out["destination_country"] = dest
    return out
