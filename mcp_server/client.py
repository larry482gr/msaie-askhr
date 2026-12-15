"""Thin MCP client the agent uses to call the tools over stdio and record the operational trace (FR-003, FR-004).

    async with AskHRToolClient() as tools:
        envelope = await tools.call("check_pto_balance", {"employee_id": "E001"})
        trace = tools.trace
"""
from __future__ import annotations

import json
import os
import sys
import time
from contextlib import AsyncExitStack
from typing import Any, Dict, List, Optional

from mcp import ClientSession, StdioServerParameters, stdio_client

from rag.config import REPO_ROOT

# The tool server never needs the LLM key.
_WITHHELD = {"OPENROUTER_API_KEY"}


def _env() -> Dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in _WITHHELD}


def _envelope_from(result: Any, tool: str) -> Dict[str, Any]:
    if not getattr(result, "isError", getattr(result, "is_error", False)):
        for block in getattr(result, "content", None) or []:
            text = getattr(block, "text", None)
            if text:
                try:
                    parsed = json.loads(text)
                except json.JSONDecodeError:
                    break
                if isinstance(parsed, dict) and "ok" in parsed:
                    return parsed
    return {"ok": False, "error": {"code": "INTERNAL_ERROR", "message": "The tool returned an unreadable result."},
            "meta": {"tool": tool}}


class AskHRToolClient:
    def __init__(self, env: Optional[Dict[str, str]] = None, timeout_s: float = 60.0, keep_trace: bool = True):
        self._env = env if env is not None else _env()
        self._timeout = timeout_s
        self._keep_trace = keep_trace  # False for a long-lived app: the per-request trace lives in the agent
        self._stack = AsyncExitStack()
        self._session: Optional[ClientSession] = None
        self.trace: List[Dict[str, Any]] = []

    async def __aenter__(self) -> "AskHRToolClient":
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "mcp_server.server"], env=self._env, cwd=str(REPO_ROOT)
        )
        try:
            read, write = await self._stack.enter_async_context(stdio_client(params))
            self._session = await self._stack.enter_async_context(ClientSession(read, write))
            await self._session.initialize()
        except BaseException:
            await self._stack.aclose()
            raise
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self._stack.aclose()

    async def list_tools(self) -> List[str]:
        assert self._session is not None
        return [t.name for t in (await self._session.list_tools()).tools]

    async def call(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Call a tool and return its envelope. Transport failures become an INTERNAL_ERROR envelope."""
        assert self._session is not None, "use 'async with AskHRToolClient()'"
        args = dict(arguments or {})
        start = time.perf_counter()
        try:
            result = await self._session.call_tool(name, args)
            envelope = _envelope_from(result, name)
        except Exception as exc:  # noqa: BLE001 - FR-008: a tool failure must not crash the agent
            envelope = {"ok": False, "error": {"code": "INTERNAL_ERROR", "message": f"Tool call failed ({type(exc).__name__})."},
                        "meta": {"tool": name}}
        if self._keep_trace:
            self.trace.append({
                "tool": name, "arguments": args, "result": envelope,
                "ok": bool(envelope.get("ok")), "latency_ms": round((time.perf_counter() - start) * 1000),
            })
        return envelope
