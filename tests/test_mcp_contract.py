"""Consistency checks between the code and the partner's files (CONTRACT sections 3 and 4).

Each check runs against the real `mock_data/`, `business_requirements/` and `hr_policies/` when they exist
in the repo, and is skipped otherwise. The mock-data check also runs on the bundled fixture copy.
"""
import json
import re
from pathlib import Path

import pytest

from rag.config import REPO_ROOT

FIXTURES = Path(__file__).parent / "fixtures" / "mock_data"
MOCK = REPO_ROOT / "mock_data"
RULES = REPO_ROOT / "business_requirements" / "business_rules.md"
POLICIES = REPO_ROOT / "hr_policies"
SRC = REPO_ROOT / "mcp_server"


def _load(directory: Path, name: str):
    return {r["employee_id"]: r for r in json.loads((directory / name).read_text(encoding="utf-8"))}


@pytest.mark.parametrize("directory", [
    pytest.param(FIXTURES, id="fixtures"),
    pytest.param(MOCK, id="mock_data", marks=pytest.mark.skipif(not MOCK.is_dir(), reason="mock_data/ not present")),
])
def test_mock_data_invariants(directory):
    emps = _load(directory, "employees.json")
    pto = _load(directory, "pto_balances.json")
    intl = _load(directory, "international_remote_work.json")
    assert set(emps) == set(pto) == set(intl)
    if (directory / "benefits.json").exists():
        ben = _load(directory, "benefits.json")
        assert set(ben) == set(emps)
        for e, row in ben.items():
            assert row["wellness_allowance_chf"] == 500 * emps[e]["work_percentage"] / 100
    for e, emp in emps.items():
        pct = emp["work_percentage"]
        assert (emp["employment_type"] == "Full-time") == (pct == 100), e
        assert pto[e]["annual_entitlement"] == 25 * pct / 100, e
        assert pto[e]["remaining_days"] == pto[e]["annual_entitlement"] - pto[e]["days_used"], e
        assert intl[e]["annual_limit"] == 30, e
        assert intl[e]["remaining_days"] == intl[e]["annual_limit"] - intl[e]["days_used"], e


@pytest.mark.skipif(not RULES.is_file(), reason="business_requirements/business_rules.md not present")
def test_every_rule_id_used_in_code_exists_in_the_master_rules():
    master = set(re.findall(r"^### (BR-\d{3})\b", RULES.read_text(encoding="utf-8"), re.M))
    used = set()
    for f in SRC.glob("*.py"):
        used |= set(re.findall(r"BR-\d{3}", f.read_text(encoding="utf-8")))
    assert used, "no rule IDs found in mcp_server/"
    assert used <= master, f"rules referenced in code but not defined: {sorted(used - master)}"


@pytest.mark.skipif(not POLICIES.is_dir(), reason="hr_policies/ not present")
def test_every_section_cited_by_the_tools_exists_in_the_policies():
    from rag.ingest import discover, parse_file

    files, _ = discover(POLICIES)
    sections = {d.document_id: {s.section_id.rstrip(".") for s in d.sections}
                for d in (parse_file(f, POLICIES) for f in files)}
    cited = set()
    for f in SRC.glob("*.py"):
        cited |= set(re.findall(r"(POL-\d{3}) section (\d+(?:\.\d+)?)", f.read_text(encoding="utf-8")))
    assert cited
    missing = sorted((d, s) for d, s in cited if s not in sections.get(d, set()))
    assert not missing, f"sections cited by the tools but not found in the policies: {missing}"


def test_the_client_never_forwards_the_llm_key(monkeypatch):
    pytest.importorskip("mcp")
    from mcp_server.client import _env

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-secret")
    monkeypatch.setenv("SIMULATION_DATE", "2026-11-01")
    env = _env()
    assert "OPENROUTER_API_KEY" not in env and env["SIMULATION_DATE"] == "2026-11-01"
