"""The tools over the real MCP protocol (stdio subprocess), as the agent will use them (FR-003, FR-004)."""
import asyncio
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")

from mcp_server.client import AskHRToolClient  # noqa: E402
from mcp_server.tools import TOOL_NAMES  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "mock_data"


def _env(tmp_path):
    keep = {k: v for k, v in os.environ.items() if k in {"PATH", "HOME", "SYSTEMROOT", "PYTHONPATH", "VIRTUAL_ENV"}}
    keep.update(MOCK_DATA_DIR=str(FIXTURES), EMBEDDER="hashing", CHROMA_DIR=str(tmp_path / "chroma"),
                SIMULATION_DATE="2026-11-01", OPENROUTER_API_KEY="must-not-reach-the-server")
    return keep


def run(coro):
    return asyncio.run(asyncio.wait_for(coro, timeout=90))


def test_server_lists_exactly_the_five_tools(tmp_path):
    async def go():
        async with AskHRToolClient(env=_env(tmp_path)) as tools:
            return await tools.list_tools()

    assert sorted(run(go())) == sorted(TOOL_NAMES)


def test_workflow_2_over_the_protocol_with_a_trace(tmp_path):
    async def go():
        async with AskHRToolClient(env=_env(tmp_path)) as tools:
            profile = await tools.call("lookup_employee_profile", {"employee_id": "E002"})
            check = await tools.call("check_policy_compliance", {
                "employee_id": "E002", "request_type": "international_remote_work",
                "start_date": "2026-11-02", "end_date": "2026-12-13", "destination_country": "Spain"})
            missing = await tools.call("check_pto_balance", {"employee_id": "E404"})
            return profile, check, missing, tools.trace

    profile, check, missing, trace = run(go())
    assert profile["ok"] and profile["data"]["employment_country"] == "Germany"
    assert check["data"]["calculation"]["excess_days"] == 12 and check["data"]["escalations"] == ["HR", "Tax", "Information Security"]
    assert missing["ok"] is False and missing["error"]["code"] == "EMPLOYEE_NOT_FOUND"
    assert [t["tool"] for t in trace] == ["lookup_employee_profile", "check_policy_compliance", "check_pto_balance"]
    assert trace[1]["arguments"]["destination_country"] == "Spain" and trace[1]["result"]["ok"] and trace[2]["ok"] is False


def test_workflow_1_draft_over_the_protocol(tmp_path):
    async def go():
        async with AskHRToolClient(env=_env(tmp_path)) as tools:
            return await tools.call("draft_hr_email", {
                "employee_id": "E001", "request_type": "pto", "recipient": "manager",
                "details": {"start_date": "2026-12-14", "end_date": "2026-12-16", "requested_days": 3}})

    env = run(go())
    assert env["ok"] and env["data"]["subject"] == "PTO Request – 14 to 16 December 2026" and env["data"]["sent"] is False


def test_search_without_an_index_is_a_handled_failure_not_a_crash(tmp_path):
    async def go():
        async with AskHRToolClient(env=_env(tmp_path)) as tools:
            first = await tools.call("search_policy_documents", {"query": "how many PTO days"})
            second = await tools.call("lookup_employee_profile", {"employee_id": "E001"})  # server still alive
            return first, second

    first, second = run(go())
    assert first["ok"] is False and first["error"]["code"] == "INDEX_UNAVAILABLE"
    assert second["ok"] is True


def test_unknown_tool_and_bad_arguments_do_not_kill_the_session(tmp_path):
    async def go():
        async with AskHRToolClient(env=_env(tmp_path)) as tools:
            a = await tools.call("delete_employee", {"employee_id": "E001"})
            b = await tools.call("check_pto_balance", {"nonsense": 1})
            c = await tools.call("check_pto_balance", {"employee_id": "E001"})
            return a, b, c

    a, b, c = run(go())
    assert a["ok"] is False and b["ok"] is False and c["ok"] is True


def test_server_fails_fast_when_the_data_is_missing(tmp_path):
    import subprocess

    env = _env(tmp_path)
    env["MOCK_DATA_DIR"] = str(tmp_path / "nope")
    proc = subprocess.run([sys.executable, "-m", "mcp_server.server"], env=env, capture_output=True, text=True,
                          timeout=30, cwd=Path(__file__).resolve().parents[1], input="")
    assert proc.returncode == 1 and "not found" in proc.stderr and proc.stdout == ""
