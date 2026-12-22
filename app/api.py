"""Flask API: POST /chat and GET /health (SRS FR-46 to FR-50). The contract is `app/openapi.yaml`."""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from rag.answer import LLMError, OpenRouterClient
from rag.config import ConfigError, Settings

from .buildinfo import build_info

from .service import ApiError, ChatService

log = logging.getLogger("askhr.api")

MAX_MESSAGE_CHARS = 2000
MAX_BODY_BYTES = 16 * 1024
REQUEST_TIMEOUT_S = 150.0
OPENAPI_PATH = Path(__file__).with_name("openapi.yaml")
STATIC_DIR = Path(__file__).with_name("static")
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

_STATUS = {"validation": 400, "workflow": 500, "tool": 502, "retrieval": 503, "infrastructure": 503}
_EMPLOYEE_ID = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
_SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_ALLOWED = {"message", "employee_id", "session_id"}


def error_response(category: str, message: str, http_status: Optional[int] = None) -> Tuple[Response, int]:
    return jsonify({"status": "error", "category": category, "message": message}), http_status or _STATUS[category]


def validate_chat_payload(payload: Any) -> Dict[str, Optional[str]]:
    """Returns {message, employee_id, session_id} or raises ApiError('validation', ...)."""
    if not isinstance(payload, dict):
        raise ApiError("validation", "The request body must be a JSON object.")
    extra = sorted(set(payload) - _ALLOWED)
    if extra:
        raise ApiError("validation", "Unknown field(s): " + ", ".join(k[:30] for k in extra) + ".")
    msg = payload.get("message")
    if not isinstance(msg, str) or not msg.strip():
        raise ApiError("validation", "'message' is required and must be a non-empty string.")
    if len(msg) > MAX_MESSAGE_CHARS:
        raise ApiError("validation", f"'message' must be at most {MAX_MESSAGE_CHARS} characters.")
    if "\x00" in msg:
        raise ApiError("validation", "'message' contains invalid characters.")
    emp = payload.get("employee_id")
    if emp is not None and (not isinstance(emp, str) or not _EMPLOYEE_ID.match(emp.strip())):
        raise ApiError("validation", "'employee_id' must be a short identifier such as E001.")
    sid = payload.get("session_id")
    if sid is not None and (not isinstance(sid, str) or not _SESSION_ID.match(sid)):
        raise ApiError("validation", "'session_id' must be 8 to 64 letters, digits, '-' or '_'.")
    return {"message": msg.strip(), "employee_id": emp.strip().upper() if emp else None, "session_id": sid}


def build_production_service(settings: Settings) -> Tuple[ChatService, Any]:
    """Starts the MCP server subprocess and connects the LLM. Returns (service, bridge)."""
    import os

    from .runtime import McpBridge

    try:
        if settings.llm_mode == "off":
            log.warning("LLM_MODE=off: the language model is never called; answers use the built-in templates")
            raise LLMError("switched off by LLM_MODE=off")
        llm: Optional[Any] = OpenRouterClient.from_settings(settings)
    except LLMError as exc:
        log.warning("LLM not configured (%s); answers fall back to templates and retrieval", exc)
        llm = None
    bridge = McpBridge().start()
    engine = os.environ.get("AGENT_ENGINE", "auto")
    return ChatService(settings, bridge, llm=llm, engine=engine), bridge


def create_app(service: Optional[ChatService] = None, executor: Any = None, bridge: Any = None,
               settings: Optional[Settings] = None) -> Flask:
    """Application factory. Tests pass a service and executor; production passes nothing."""
    settings = settings or (service.settings if service else Settings.from_env())
    if service is None:
        service, bridge = build_production_service(settings)
        executor = bridge
    if executor is None:
        from .runtime import SyncExecutor

        executor = SyncExecutor()

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES
    app.json.sort_keys = False  # type: ignore[attr-defined]

    @app.post("/chat")
    def chat():
        try:
            if not request.is_json:
                raise ApiError("validation", "Send the request as JSON with Content-Type: application/json.")
            data = validate_chat_payload(request.get_json(silent=True))
            try:
                body = executor.run(service.ask(data["message"], data["employee_id"], data["session_id"]), REQUEST_TIMEOUT_S)
            except TimeoutError:
                raise ApiError("infrastructure", "The request took too long. Please try again.") from None
            return jsonify(body)
        except ApiError as exc:
            return error_response(exc.category, exc.message)
        except HTTPException:
            raise  # 413 and friends are shaped by the error handlers below
        except Exception:  # noqa: BLE001
            log.exception("unhandled error in /chat")
            return error_response("workflow", "Something went wrong while handling your request. Please try again, or contact HR.")

    @app.get("/health")
    def health():
        mcp = bridge.health() if bridge is not None else {"status": "up", "detail": "in-process"}
        retrieval = dict(getattr(bridge, "retrieval", {"status": "up"}))
        llm_health = service.llm.health()
        llm_status = llm_health["status"]
        components = {
            "application": {"status": "up"},
            "mcp": mcp,
            "vector_db": {"status": retrieval["status"]},
            "retrieval": retrieval,
            "llm": llm_health,
        }
        if mcp["status"] != "up":
            overall = "down"
        elif retrieval["status"] in ("down", "warming") or llm_status in ("down", "not_configured"):
            overall = "degraded"
        else:
            overall = "ok"
        body = {"status": overall, "components": components, "engine": service.engine,
                "simulation_date": settings.simulation_date.isoformat(), "build": build_info(settings, service.llm.model)}
        return jsonify(body), (503 if overall == "down" else 200)

    @app.get("/personas")
    def personas():
        """Demo identities for the UI dropdown (D5). Identifiers only, no balances; read-only (SR-001, SR-009)."""
        from mcp_server.data import DataError, DataStore

        try:
            rows = DataStore(settings.mock_data_dir).employees()
        except DataError:
            log.exception("personas: demonstration data unavailable")
            return error_response("infrastructure", "The demonstration employee list is not available right now.")
        return jsonify({"personas": [{k: r.get(k, "") for k in ("employee_id", "name", "department", "employment_country", "office")}
                                     for r in rows]})

    @app.get("/")
    def ui():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("Content-Security-Policy", CSP)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path in ("/chat", "/health", "/personas"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    @app.get("/openapi.yaml")
    def openapi():
        return Response(OPENAPI_PATH.read_text(encoding="utf-8"), mimetype="application/yaml")

    @app.errorhandler(404)
    def not_found(_):
        return error_response("validation", "Unknown endpoint. Use POST /chat, GET /health or GET /personas.", 404)

    @app.errorhandler(405)
    def wrong_method(_):
        return error_response("validation", "Method not allowed for this endpoint.", 405)

    @app.errorhandler(413)
    def too_large(_):
        return error_response("validation", f"The request is too large (limit {MAX_BODY_BYTES} bytes).", 413)

    @app.errorhandler(Exception)
    def unhandled(exc):  # noqa: ANN001
        if isinstance(exc, HTTPException):  # 4xx raised by Flask itself (for example an unsupported media type)
            return error_response("validation", exc.description or "Invalid request.", exc.code or 400)
        log.exception("unhandled error")
        return error_response("workflow", "Something went wrong while handling your request.")

    return app
