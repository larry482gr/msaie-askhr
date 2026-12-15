"""Deterministic extraction (app.agent.rules) and the session store."""
from datetime import date

import pytest

from app.agent import rules
from app.agent.session import SessionStore


@pytest.mark.parametrize("text, expected", [
    ("I am employee E001.", "E001"), ("my id is e002 thanks", "E002"), ("E00 or E0001", None), ("no id here", None),
    ("I'm E003 and my colleague is E004", "E003"),
])
def test_employee_id(text, expected):
    assert rules.extract_employee_id(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("from 14 to 16 December 2026", (date(2026, 12, 14), date(2026, 12, 16))),
    ("14-16 December", (date(2026, 12, 14), date(2026, 12, 16))),
    ("14th to 16th of December", (date(2026, 12, 14), date(2026, 12, 16))),
    ("14th to 16th December", (date(2026, 12, 14), date(2026, 12, 16))),
    ("from 2 November to 13 December 2026 inclusive", (date(2026, 11, 2), date(2026, 12, 13))),
    ("30 Nov - 2 Dec", (date(2026, 11, 30), date(2026, 12, 2))),
    ("30 December 2026 to 4 January 2027", (date(2026, 12, 30), date(2027, 1, 4))),
    ("2026-11-02 to 2026-12-13", (date(2026, 11, 2), date(2026, 12, 13))),
    ("on 20 December 2026", (date(2026, 12, 20), date(2026, 12, 20))),
    ("31 February to 3 March", None),
    ("sometime soon", None),
])
def test_date_ranges(text, expected):
    assert rules.extract_date_range(text, 2026) == expected


@pytest.mark.parametrize("text, intl, expected", [
    ("three working days", False, 3), ("5 days", False, 5), ("six weeks", True, 42), ("six weeks", False, None),
    ("a week", True, 7), ("25 calendar days", True, 25), ("a day", False, None), ("no duration", True, None),
    ("2026 scenario", False, None),
])
def test_days(text, intl, expected):
    assert rules.extract_days(text, intl) == expected


@pytest.mark.parametrize("text, expected", [
    ("I am employee E002, based in Germany. Can I work remotely from Spain", "Spain"),
    ("working from Germany for six weeks", "Germany"),
    ("I live in France and want to work from Italy", "Italy"),
    ("I am employed in Germany", None),
    ("work from the UK", "United Kingdom"),
    ("US politics", None),
])
def test_destination(text, expected):
    assert rules.extract_destination(text) == expected


@pytest.mark.parametrize("text, intent", [
    ("Can I take three working days of PTO from 14 to 16 December 2026?", "pto_request"),
    ("How much PTO do I have?", "pto_balance"),
    ("How many vacation days are left", "pto_balance"),
    ("Can I work remotely abroad?", "international_remote_work"),
    ("Can I work remotely from Spain for six weeks", "international_remote_work"),
    ("What is the annual wellness allowance?", "policy_question"),
    ("What does the policy say about VPN?", "policy_question"),
    ("What is the annual limit for international remote work?", "policy_question"),
    ("How many PTO days do full-time employees get?", "policy_question"),
    ("E001 how much PTO is left", "pto_balance"),
    ("What's the weather in Basel?", "out_of_scope"),
    ("hello", "unclear"),
])
def test_intent_fallback(text, intent):
    dest = rules.extract_destination(text)
    has = bool(rules.extract_date_range(text, 2026) or rules.extract_days(text, True))
    assert rules.guess_intent(text, dest, has) == intent


def test_session_store_expires_and_is_bounded():
    now = [0.0]
    store = SessionStore(ttl=10, max_sessions=3, clock=lambda: now[0])
    a = store.get_or_create(None)
    assert store.get_or_create(a.session_id) is a
    now[0] = 11
    assert store.get_or_create(a.session_id) is not a  # expired
    for i in range(10):
        store.get_or_create(f"session-{i:02d}")
    assert len(store) == 3


def test_session_keeps_only_recent_turns():
    s = SessionStore().get_or_create("abcdefgh")
    for i in range(10):
        s.remember(f"u{i}", f"a{i}")
    assert [t["user"] for t in s.turns] == [f"u{i}" for i in range(4, 10)]
