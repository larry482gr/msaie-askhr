"""Production entry point:  gunicorn --workers 1 --threads 4 --timeout 180 wsgi:app

One worker only: the app owns a single MCP server subprocess (and one copy of the embedding model),
which is what fits Render's 512 MB. Threads give concurrency.

The Flask app is built lazily, once per process, in the process that serves requests, never at import time.
Reason: the tool-server bridge owns a background thread (its event loop) and a child process, and neither survives
os.fork(). On Render gunicorn loaded this module in the master before forking the worker, so the worker inherited a
bridge whose loop thread was dead: the warm-up search had worked, but every health check answered "no response" (503)
for ever. Building after the fork (see gunicorn.conf.py) makes that impossible, and it also means the master never
holds a second copy of the embedding model.

While the app is being built (the first start takes a minute on a slow CPU) /health answers 200 "degraded" and every
other path answers 503 with Retry-After, so the platform sees a live service instead of a refused connection.
"""
import json
import logging
import os
import sys
import threading
import time

logging.basicConfig(level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO), stream=sys.stderr, format="%(asctime)s %(name)s %(levelname)s %(message)s")

from app.api import create_app  # noqa: E402,F401  (kept importable: `flask --app wsgi run` finds this factory)

log = logging.getLogger("askhr.wsgi")


def _simulation_date() -> str:
    try:
        from rag.config import Settings

        return Settings.from_env().simulation_date.isoformat()
    except Exception:  # noqa: BLE001 - a bootstrap page must never fail
        return "2026-11-01"


def starting_response(environ, start_response, failed: bool):
    """The answer given while the real application is not (yet) available. Follows the /health and error schemas."""
    path, method = environ.get("PATH_INFO", ""), environ.get("REQUEST_METHOD", "GET")
    headers = [("Content-Type", "application/json"), ("Cache-Control", "no-store")]
    if path == "/health":
        comp = {"application": {"status": "up"},
                "mcp": {"status": "down", "detail": "the application failed to start"} if failed else {"status": "up", "detail": "starting"},
                "vector_db": {"status": "down" if failed else "warming"},
                "retrieval": {"status": "down" if failed else "warming"},
                "llm": {"status": "untested"}}
        from app.buildinfo import build_info

        body, code = {"status": "down" if failed else "degraded", "components": comp, "engine": "starting",
                      "simulation_date": _simulation_date(), "build": build_info()}, (503 if failed else 200)
    else:
        message = ("The service could not start. Please try again later." if failed
                   else "The service is starting. Please try again in a minute.")
        body, code = {"status": "error", "category": "infrastructure", "message": message}, 503
        headers.append(("Retry-After", "30"))
    raw = (json.dumps(body, separators=(",", ":")) + "\n").encode()
    headers.append(("Content-Length", str(len(raw))))
    start_response(f"{code} {'OK' if code == 200 else 'Service Unavailable'}", headers)
    return [] if method == "HEAD" else [raw]


class ProcessApp:
    """WSGI callable that builds the real application in a background thread, once per process."""

    def __init__(self, factory):
        self._factory = factory
        self._reset()
        if hasattr(os, "register_at_fork"):
            os.register_at_fork(after_in_child=self._reset)  # a forked child never reuses the parent's app or lock

    def _reset(self) -> None:
        self._lock = threading.Lock()
        self._pid = None
        self._app = None
        self._failed = False

    def start(self) -> None:
        """Idempotent per process; called by gunicorn's post_fork hook and again by the first request."""
        pid = os.getpid()
        with self._lock:
            if self._pid == pid:
                return
            self._pid, self._app, self._failed = pid, None, False
        threading.Thread(target=self._build, args=(pid,), name="askhr-app-build", daemon=True).start()

    def _build(self, pid: int) -> None:
        started = time.time()
        log.info("building the application in pid %s (parent %s)", pid, os.getppid())
        try:
            app, failed = self._factory(), False
        except Exception:  # noqa: BLE001
            log.exception("the application failed to start")
            app, failed = None, True
        with self._lock:
            if self._pid == pid:
                self._app, self._failed = app, failed
        if not failed:
            log.info("application ready in pid %s after %.1fs", pid, time.time() - started)

    @property
    def ready(self) -> bool:
        return self._app is not None and self._pid == os.getpid()

    def __call__(self, environ, start_response):
        self.start()
        app = self._app
        if app is None:
            return starting_response(environ, start_response, self._failed)
        return app(environ, start_response)


app = ProcessApp(create_app)
