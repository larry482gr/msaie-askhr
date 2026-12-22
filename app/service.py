"""Chat service: runs the agent for one message and shapes the API response (CONTRACT section 6, SRS FR-48)."""
from __future__ import annotations

import contextvars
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


REASONS = {
    "rate_limited": "The model provider's rate limit was reached; answers use the built-in templates until it clears.",
    "quota_exhausted": "The model provider's request quota or credit is used up; answers use the built-in templates.",
    "auth": "The model provider rejected the API key; answers use the built-in templates.",
    "model_unavailable": "The configured model is not available from the provider; answers use the built-in templates.",
    "upstream": "The model provider is having problems; answers use the built-in templates.",
    "timeout": "The model provider did not answer in time; answers use the built-in templates.",
    "network": "The model provider could not be reached; answers use the built-in templates.",
}
# After a failure the model is not called again for this long: answers come back at once from the templates, and calls
# that cannot succeed (a used-up daily quota, a bad key) do not eat into the provider's allowance. Then the next request tries again.
COOLDOWN_S = {"quota_exhausted": 600.0, "auth": 600.0, "model_unavailable": 300.0, "rate_limited": 30.0,
              "upstream": 20.0, "timeout": 20.0, "network": 20.0}


_DEADLINE: contextvars.ContextVar = contextvars.ContextVar("askhr_llm_deadline", default=None)


class TrackedLLM:
    """Wraps the LLM client: remembers how the last call went (for /health, which never calls the model) and pauses
    calls for a short cooldown after a failure."""

    def __init__(self, inner: Optional[LLMClient], disabled: bool = False, clock=time.monotonic):
        self._inner, self._disabled, self._clock = inner, disabled, clock
        self.last_ok: Optional[bool] = None
        self.last_error_kind: Optional[str] = None
        self._open_until = 0.0

    @property
    def configured(self) -> bool:
        return self._inner is not None

    @property
    def model(self) -> Optional[str]:
        """The model id (a public slug such as vendor/name:free), for /health and evaluation evidence."""
        return getattr(self._inner, "model", None)

    def start_budget(self, seconds: float):
        """Called once per chat request: the model may use at most this much time for the whole request. Returns the token."""
        return _DEADLINE.set(self._clock() + seconds if seconds and seconds > 0 else None)

    def end_budget(self, token) -> None:
        _DEADLINE.reset(token)

    def complete(self, messages):
        if self._inner is None:
            raise LLMError("LLM is not configured", kind="not_configured")
        deadline, remaining = _DEADLINE.get(), None
        if deadline is not None:
            remaining = deadline - self._clock()
            if remaining < 2.0:  # the request has used its model time: the templates finish it (not a provider failure)
                raise LLMError("the time budget of this request for the language model is used up", kind="budget")
        if self._clock() < self._open_until:
            raise LLMError(f"paused after a {self.last_error_kind} error, retrying in {round(self._open_until - self._clock())} s", kind="paused")
        try:
            out = (self._inner.complete(messages, timeout_s=remaining)
                   if remaining is not None and getattr(self._inner, "supports_timeout", False) else self._inner.complete(messages))
        except Exception as exc:
            kind = getattr(exc, "kind", "other")
            self.last_ok, self.last_error_kind = False, kind
            self._open_until = self._clock() + COOLDOWN_S.get(kind, 0.0)
            log.warning("LLM call failed: kind=%s %s", kind, str(exc)[:120])
            raise
        self.last_ok, self.last_error_kind, self._open_until = True, None, 0.0
        return out

    def health(self) -> Dict[str, Any]:
        """Component status for /health. Reasons are fixed texts: nothing from the provider's reply is passed on."""
        if self._disabled:
            return {"status": "disabled", "detail": "The language model is switched off (LLM_MODE=off); answers use the built-in templates."}
        if self._inner is None:
            return {"status": "not_configured"}
        if self.last_ok is None:
            return {"status": "untested"}
        if self.last_ok:
            return {"status": "up"}
        out: Dict[str, Any] = {"status": "down", "reason": self.last_error_kind or "other",
                               "detail": REASONS.get(self.last_error_kind or "", "The model returned no usable answer; answers use the built-in templates.")}
        wait = self._open_until - self._clock()
        if wait > 0:
            out["retry_in_s"] = int(wait) + 1
        return out


class ChatService:
    def __init__(self, settings: Settings, tools: ToolClient, llm: Optional[LLMClient] = None,
                 engine: str = "auto", sessions: Optional[SessionStore] = None):
        self.settings = settings
        self.tools = tools
        off = settings.llm_mode == "off"  # LLM_MODE=off holds here too: a client that is handed in is never used
        self.llm = llm if isinstance(llm, TrackedLLM) else TrackedLLM(None if off else llm, disabled=off)
        self.sessions = sessions or SessionStore()
        self._graph, self.engine = build_graph(make_nodes(Deps(settings, self.llm if self.llm.configured else None)), engine)

    async def ask(self, message: str, employee_id: Optional[str] = None, session_id: Optional[str] = None) -> Dict[str, Any]:
        start = time.perf_counter()
        session = self.sessions.get_or_create(session_id)
        runner = ToolRunner(self.tools)
        budget = self.llm.start_budget(self.settings.llm_budget_s)
        try:
            final = await self._graph.ainvoke({"message": message, "ctx": Ctx(session, runner, employee_id)})
        except Exception:  # noqa: BLE001 - never leak internals; the log has the stack
            log.exception("agent failed")
            raise ApiError("workflow", "Something went wrong while handling your request. Please try again, or contact HR.") from None
        finally:
            self.llm.end_budget(budget)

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
