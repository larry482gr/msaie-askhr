"""Long-lived MCP connection for the Flask app.

Flask handles requests on threads; the MCP client is async and must live in one task. This module runs a
background event loop whose main task opens the stdio client once (so the embedding model is loaded once,
not per request) and keeps it open. Requests submit coroutines with `run()`.
"""
from __future__ import annotations

import asyncio
import logging
import os
import threading
import time
from typing import Any, Coroutine, Dict, Optional

from mcp_server.client import AskHRToolClient

log = logging.getLogger("askhr.runtime")


class SyncExecutor:
    """Runs a coroutine to completion on the calling thread (tests, scripts)."""

    def run(self, coro: Coroutine, timeout: Optional[float] = None) -> Any:
        return asyncio.run(asyncio.wait_for(coro, timeout))


class McpBridge:
    def __init__(self, env: Optional[Dict[str, str]] = None, warm_up: bool = True):
        self._env, self._warm_up = env, warm_up
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, name="askhr-mcp-loop", daemon=True)
        self._client: Optional[AskHRToolClient] = None
        self._stop: Optional[asyncio.Event] = None
        self._ready = threading.Event()
        self._broken = False
        self._restart_lock = threading.Lock()
        self._pid = os.getpid()
        self.start_error: Optional[str] = None
        self.tools: list = []
        self.retrieval: Dict[str, Any] = {"status": "warming"}

    # ---- lifecycle
    def start(self, timeout: float = 60.0) -> "McpBridge":
        self._thread.start()
        self._launch(timeout)
        return self

    def _launch(self, timeout: float) -> None:
        self._ready.clear()
        self.start_error = None
        asyncio.run_coroutine_threadsafe(self._main(), self._loop)
        if not self._ready.wait(timeout):
            self.start_error = "timed out starting the MCP server"
        if self.start_error:
            log.error("MCP start failed: %s", self.start_error)

    async def _main(self) -> None:
        self._stop = asyncio.Event()
        try:
            async with AskHRToolClient(env=self._env, keep_trace=False) as client:
                self._client = client
                self.tools = await client.list_tools()
                self._broken = False
                self.start_error = None  # connected after a timeout in _launch(): the late start is still a start
                self._ready.set()
                if self._warm_up:
                    asyncio.create_task(self._warm())
                await self._stop.wait()
        except Exception as exc:  # noqa: BLE001
            self.start_error = f"{type(exc).__name__}"
            self._ready.set()
        finally:
            self._client = None

    async def _warm(self) -> None:
        """Loads the embedding model and opens the index once, so the first user is not the one who waits."""
        env = await self.call("search_policy_documents", {"query": "paid time off", "top_k": 1})
        log.info("warm-up search: %s", "ok" if env.get("ok") else (env.get("error") or {}).get("code"))

    def close(self) -> None:
        if self._stop is not None:
            self._loop.call_soon_threadsafe(self._stop.set)
        time.sleep(0.2)
        self._loop.call_soon_threadsafe(self._loop.stop)

    def _restart(self) -> None:
        with self._restart_lock:
            if not self._broken:
                return
            log.warning("restarting the MCP server")
            if self._stop is not None:
                self._loop.call_soon_threadsafe(self._stop.set)
                time.sleep(0.5)
            self.retrieval = {"status": "warming"}
            self._launch(60.0)

    # ---- use
    def _foreign(self) -> bool:
        """True in a forked child: the loop thread and the tool-server pipes belong to the parent process."""
        return os.getpid() != self._pid

    @property
    def connected(self) -> bool:
        return self._client is not None and not self._broken and not self.start_error

    async def call(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self._foreign():
            log.error("the tool-server bridge was created in pid %s but is used in pid %s (fork after start)", self._pid, os.getpid())
            return {"ok": False, "error": {"code": "INTERNAL_ERROR", "message": "The tool server is not running."}, "meta": {"tool": name}}
        if self._client is None or self._broken:
            await asyncio.get_running_loop().run_in_executor(None, self._restart)
        if self._client is None:
            return {"ok": False, "error": {"code": "INTERNAL_ERROR", "message": "The tool server is not running."}, "meta": {"tool": name}}
        env = await self._client.call(name, arguments)
        err = env.get("error") or {}
        if not env.get("ok") and str(err.get("message", "")).startswith("Tool call failed"):
            self._broken = True  # transport problem: restart before the next call
        if name == "search_policy_documents":
            self.retrieval = {"status": "up"} if env.get("ok") else {"status": "down", "code": err.get("code")}
        return env

    def run(self, coro: Coroutine, timeout: Optional[float] = None) -> Any:
        """Called from a request thread."""
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout)

    def health(self, ping_timeout: float = 5.0) -> Dict[str, Any]:
        if self._foreign():
            return {"status": "down", "detail": "started in another process"}
        if not self.connected:
            return {"status": "down", "detail": self.start_error or "not connected"}
        if self.retrieval.get("status") == "warming":
            return {"status": "up", "tools": len(self.tools), "detail": "starting"}  # the first search is loading the model
        try:
            tools = self.run(self._client.list_tools(), timeout=ping_timeout)  # type: ignore[union-attr]
            return {"status": "up", "tools": len(tools)}
        except Exception:  # noqa: BLE001
            log.warning("health: the tool server did not answer a ping within %.0fs (loop thread alive: %s)",
                        ping_timeout, self._thread.is_alive())
            # A slow answer is not a broken transport: only a failed tool call (see call()) triggers a restart.
            return {"status": "down", "detail": "no response"}
