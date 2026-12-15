"""Chat service: runs the agent for one message and shapes the API response (CONTRACT section 6, SRS FR-48)."""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

from rag.answer import LLMClient, LLMError
from rag.config import Settings

from .agent.graph import build_graph
from .agent.session import SessionStore
from .agent.toolrunner import ToolClient, ToolRunner
from .agent.workflows import Ctx, Deps, make_nodes

log = logging.getLogger("askhr.service")

CATEGORIES = ("validation", "workflow", "tool", "retrieval", "infrastructure")


class ApiError(Exception):
    """A failure to report in the standard error shape {status, category, message} (FR-49)."""

    def __init__(self, category: str, message: str):
        super().__init__(message)
        assert category in CATEGORIES
        self.category, self.message = category, message


class TrackedLLM:
    """Wraps the LLM client to remember whether the last call worked, for /health (no call is made by health)."""

    def __init__(self, inner: Optional[LLMClient]):
        self._inner = inner
        self.last_ok: Optional[bool] = None

    @property
    def configured(self) -> bool:
        return self._inner is not None

    def complete(self, messages):
        if self._inner is None:
            raise LLMError("LLM is not configured")
        try:
            out = self._inner.complete(messages)
        except Exception:
            self.last_ok = False
            raise
        self.last_ok = True
        return out


class ChatService:
    def __init__(self, settings: Settings, tools: ToolClient, llm: Optional[LLMClient] = None,
                 engine: str = "auto", sessions: Optional[SessionStore] = None):
        self.settings = settings
        self.tools = tools
        self.llm = llm if isinstance(llm, TrackedLLM) else TrackedLLM(llm)
        self.sessions = sessions or SessionStore()
        self._graph, self.engine = build_graph(make_nodes(Deps(settings, self.llm if self.llm.configured else None)), engine)

    async def ask(self, message: str, employee_id: Optional[str] = None, session_id: Optional[str] = None) -> Dict[str, Any]:
        start = time.perf_counter()
        session = self.sessions.get_or_create(session_id)
        runner = ToolRunner(self.tools)
        try:
            final = await self._graph.ainvoke({"message": message, "ctx": Ctx(session, runner, employee_id)})
        except Exception:  # noqa: BLE001 - never leak internals; the log has the stack
            log.exception("agent failed")
            raise ApiError("workflow", "Something went wrong while handling your request. Please try again, or contact HR.") from None

        if final.get("status") == "error":
            raise ApiError(final.get("error_category", "workflow"), final["answer"])

        if final.get("verified_employee_id"):
            session.employee_id = final["verified_employee_id"]
        pending = final.get("pending")
        session.pending_intent = pending["intent"] if pending else None
        session.pending_slots = dict(pending["slots"]) if pending else {}
        if final.get("intent") in ("pto_balance", "pto_request", "international_remote_work"):
            session.last_intent = final["intent"]
        session.remember(message, final["answer"])

        return {
            "status": final["status"],
            "intent": final.get("intent", "unclear"),
            "answer": final["answer"],
            "citations": final.get("citations", []),
            "tool_trace": runner.trace,
            "session_id": session.session_id,
            "draft_email": final.get("draft_email"),
            "meta": {
                "answer_source": final.get("answer_source", "deterministic"),
                "latency_ms": round((time.perf_counter() - start) * 1000),
                "engine": self.engine,
                "warnings": list(final.get("warnings") or []),
            },
        }
