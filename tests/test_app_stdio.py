"""The whole stack once: Flask -> agent -> MCP bridge -> real stdio MCP server (offline embedder, no index)."""
import os
from pathlib import Path

import pytest

pytest.importorskip("mcp")

from app.api import create_app  # noqa: E402
from app.runtime import McpBridge  # noqa: E402
from app.service import ChatService  # noqa: E402
from rag.config import Settings  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "mock_data"


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    env = {k: v for k, v in os.environ.items() if k in {"PATH", "HOME", "SYSTEMROOT", "PYTHONPATH", "VIRTUAL_ENV"}}
    env.update(MOCK_DATA_DIR=str(FIXTURES), EMBEDDER="hashing", CHROMA_DIR=str(tmp_path_factory.mktemp("chroma")))
    bridge = McpBridge(env=env, warm_up=False).start(timeout=60)
    assert bridge.connected, bridge.start_error
    settings = Settings.from_env(env={}, mock_data_dir=str(FIXTURES))
    app = create_app(ChatService(settings, bridge, llm=None, engine="simple"), executor=bridge, bridge=bridge)
    yield app.test_client(), bridge
    bridge.close()


def test_health_sees_the_five_tools(stack):
    client, bridge = stack
    assert client.get("/health").get_json()["components"]["retrieval"]["status"] == "warming"  # until the first search
    bridge.run(bridge.call("search_policy_documents", {"query": "paid time off", "top_k": 1}), timeout=60)
    body = client.get("/health").get_json()
    assert body["components"]["mcp"] == {"status": "up", "tools": 5} and body["status"] == "degraded"  # no LLM key


def test_workflow_2_through_the_real_protocol(stack):
    client, _ = stack
    r = client.post("/chat", json={"message": "I am employee E002, based in Germany. Can I work remotely from Spain for six weeks, "
                                              "from 2 November to 13 December 2026 inclusive?"})
    body = r.get_json()
    assert r.status_code == 200 and body["status"] == "answered"
    assert "exceeds the limit by 12 calendar days" in body["answer"] and "HR, Tax and Information Security" in body["answer"]
    assert [t["tool"] for t in body["tool_trace"]][:3] == ["lookup_employee_profile", "search_policy_documents", "check_policy_compliance"]
    # No index is built in this test, so the policy search finds nothing (an empty or missing index, depending on
    # whether chromadb is installed). The assessment itself must not depend on it.
    assert body["tool_trace"][1]["tool"] == "search_policy_documents"
    assert {c["source_type"] for c in body["citations"]} == {"employee_record"}


def test_workflow_1_through_the_real_protocol(stack):
    client, _ = stack
    body = client.post("/chat", json={"message": "E001 here. Can I take three working days of PTO from 14 to 16 December 2026? Please draft a request to my manager."}).get_json()
    assert "nine working days" in body["answer"] and body["draft_email"]["subject"] == "PTO Request – 14 to 16 December 2026"


def test_retrieval_status_is_tracked_after_a_search(stack):
    client, bridge = stack
    # An unfiltered search of an unbuilt index is INDEX_UNAVAILABLE whether or not chromadb is installed.
    assert client.post("/chat", json={"message": "What is the annual wellness allowance?"}).status_code == 503
    assert client.get("/health").get_json()["components"]["retrieval"]["status"] == "down"


def test_policy_question_reports_a_retrieval_error_when_the_index_is_missing(stack):
    client, _ = stack
    r = client.post("/chat", json={"message": "What is the annual wellness allowance?"})
    assert r.status_code == 503 and r.get_json()["category"] == "retrieval"
