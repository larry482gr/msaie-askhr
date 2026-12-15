"""Common tool result envelope (CONTRACT section 5).

    {"ok": true,  "data": {...}, "meta": {"tool": "...", "latency_ms": 12}}
    {"ok": false, "error": {"code": "...", "message": "..."}, "meta": {...}}

Tools never raise to the caller: every failure becomes an `ok: false` envelope, so the agent can
handle it (FR-008) and the trace always has a result to show.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict

log = logging.getLogger("askhr.mcp")  # stderr only: stdout belongs to the MCP stdio protocol

EMPLOYEE_NOT_FOUND = "EMPLOYEE_NOT_FOUND"
UNSUPPORTED_YEAR = "UNSUPPORTED_YEAR"
INVALID_ARGUMENT = "INVALID_ARGUMENT"
INDEX_UNAVAILABLE = "INDEX_UNAVAILABLE"
INTERNAL_ERROR = "INTERNAL_ERROR"


class ToolError(Exception):
    """A failure the caller can act on. Messages must be safe to show to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def run_tool(name: str, fn: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    start = time.perf_counter()
    try:
        data = fn()
        envelope: Dict[str, Any] = {"ok": True, "data": data}
    except ToolError as exc:
        envelope = {"ok": False, "error": {"code": exc.code, "message": exc.message}}
    except Exception:  # noqa: BLE001 - last resort; details go to the log, never to the caller
        log.exception("tool %s failed", name)
        envelope = {
            "ok": False,
            "error": {"code": INTERNAL_ERROR, "message": "The tool failed unexpectedly. Refer the request to HR."},
        }
    envelope["meta"] = {"tool": name, "latency_ms": round((time.perf_counter() - start) * 1000)}
    return envelope
