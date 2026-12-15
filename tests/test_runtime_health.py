"""The health check must never hang on, or condemn, a tool server that is busy loading the embedding model.

Regression for the first Render deploys: the first search ran on the server's event loop for over a minute (slow free
CPU), the 5-second health ping timed out, the bridge was marked broken, and /health answered 503 for ever because only
a tool call could restart it.
"""
import asyncio
import time

import pytest

import app.runtime as runtime
from app.runtime import McpBridge


class _Client:
    """Stands in for AskHRToolClient."""
    connect_delay = 0.0
    ping_delay = 0.0

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        await asyncio.sleep(_Client.connect_delay)
        return self

    async def __aexit__(self, *exc):
        return False

    async def list_tools(self):
        await asyncio.sleep(_Client.ping_delay)
        return ["t"] * 5


@pytest.fixture
def bridge(monkeypatch):
    monkeypatch.setattr(runtime, "AskHRToolClient", _Client)
    _Client.connect_delay = _Client.ping_delay = 0.0
    b = McpBridge(warm_up=False)
    yield b
    b.close()


def test_health_does_not_ping_while_the_first_search_is_loading_the_model(bridge):
    bridge.start(timeout=5)
    _Client.ping_delay = 30  # a server stuck in its first search would not answer; health must not even ask
    start = time.time()
    body = bridge.health(ping_timeout=0.2)
    assert body["status"] == "up" and body["detail"] == "starting" and time.time() - start < 0.5
    assert bridge.connected


def test_a_slow_ping_after_warm_up_reports_down_but_does_not_break_the_connection(bridge):
    bridge.start(timeout=5)
    bridge.retrieval = {"status": "up"}
    _Client.ping_delay = 0.5
    assert bridge.health(ping_timeout=0.2) == {"status": "down", "detail": "no response"}
    assert bridge.connected, "a slow answer must not mark the transport broken"
    _Client.ping_delay = 0
    time.sleep(0.6)  # let the slow ping finish
    assert bridge.health(ping_timeout=1)["status"] == "up"  # and it recovers by itself


def test_a_start_that_finishes_after_the_timeout_clears_the_start_error(bridge):
    _Client.connect_delay = 0.6
    bridge.start(timeout=0.1)
    assert bridge.start_error and not bridge.connected
    deadline = time.time() + 5
    while time.time() < deadline and not bridge.connected:
        time.sleep(0.05)
    assert bridge.connected and bridge.start_error is None
