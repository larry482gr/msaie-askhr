"""The production entry point builds the application per process, after the fork (see wsgi.py for the incident).

Regression: on Render gunicorn loaded wsgi.py in the master, the app and its tool-server bridge were created there, and the
forked worker inherited a bridge whose event-loop thread did not exist in the child, so /health said "no response" for ever.
"""
import importlib.util
import json
import os
import threading
import time
import warnings
from pathlib import Path

import pytest
from flask import Flask

import app.runtime as runtime
import wsgi
from wsgi import ProcessApp, starting_response

ROOT = Path(__file__).resolve().parents[1]


def _call(wsgi_app, path="/health", method="GET"):
    out = {}

    def start_response(status, headers):
        out["status"], out["headers"] = status, dict(headers)

    body = b"".join(wsgi_app({"PATH_INFO": path, "REQUEST_METHOD": method}, start_response))
    out["body"] = json.loads(body) if body else None
    return out


def _ok_app(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"real"]


def _wait(pred, seconds=5.0):
    end = time.time() + seconds
    while time.time() < end and not pred():
        time.sleep(0.02)
    return pred()


def test_importing_the_module_builds_nothing():
    assert not wsgi.app.ready and wsgi.app._pid is None


def test_health_is_200_degraded_while_the_app_is_being_built():
    gate = threading.Event()
    pa = ProcessApp(lambda: (gate.wait(5), _ok_app)[1])
    r = _call(pa)
    assert r["status"].startswith("200") and r["body"]["status"] == "degraded"
    comps = r["body"]["components"]
    assert comps["application"]["status"] == "up" and comps["retrieval"]["status"] == "warming"
    assert set(r["body"]) >= {"status", "components", "engine", "simulation_date"}
    assert r["headers"]["Cache-Control"] == "no-store" and int(r["headers"]["Content-Length"]) > 0
    gate.set()


def test_other_paths_get_503_with_retry_after_while_building():
    gate = threading.Event()
    pa = ProcessApp(lambda: (gate.wait(5), _ok_app)[1])
    r = _call(pa, "/chat", "POST")
    assert r["status"].startswith("503") and r["headers"]["Retry-After"] == "30"
    assert r["body"]["status"] == "error" and r["body"]["category"] == "infrastructure"
    assert _call(pa, "/health", "HEAD")["body"] is None  # HEAD gets no body
    gate.set()


def test_once_built_requests_go_to_the_real_app():
    pa = ProcessApp(lambda: _ok_app)
    pa.start()
    assert _wait(lambda: pa.ready)
    out = {}
    body = b"".join(pa({"PATH_INFO": "/", "REQUEST_METHOD": "GET"}, lambda s, h: out.update(status=s)))
    assert body == b"real" and out["status"] == "200 OK"


def test_a_failed_build_reports_down_instead_of_hanging():
    def boom():
        raise RuntimeError("no index")

    pa = ProcessApp(boom)
    pa.start()
    assert _wait(lambda: pa._failed)
    r = _call(pa)
    assert r["status"].startswith("503") and r["body"]["status"] == "down"
    assert _call(pa, "/chat")["body"]["message"].startswith("The service could not start")


def test_start_is_idempotent_within_a_process():
    built = []
    pa = ProcessApp(lambda: built.append(1) or _ok_app)
    for _ in range(5):
        pa.start()
    assert _wait(lambda: pa.ready) and built == [1]


def test_a_forked_child_rebuilds_instead_of_reusing_the_parents_app():
    """The real thing: fork after the parent has built its app, as gunicorn did on Render."""
    pa = ProcessApp(lambda: _ok_app)
    pa.start()
    assert _wait(lambda: pa.ready)
    r, w = os.pipe()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        pid = os.fork()
    if pid == 0:  # child
        try:
            inherited_ready = pa.ready              # must be False: the parent's app is not ours
            pa.start()
            rebuilt = _wait(lambda: pa.ready)
            os.write(w, f"{inherited_ready}:{rebuilt}".encode())
        finally:
            os._exit(0)
    os.close(w)
    os.waitpid(pid, 0)
    assert os.read(r, 100).decode() == "False:True"
    assert pa.ready  # the parent is unaffected


def test_flask_cli_still_finds_the_factory(monkeypatch):
    from flask.cli import find_best_app

    monkeypatch.setattr(wsgi, "create_app", lambda: Flask("fake"))
    assert isinstance(find_best_app(wsgi), Flask)  # `python -m flask --app wsgi run` keeps working


def test_gunicorn_post_fork_hook_starts_the_build_in_the_worker(monkeypatch):
    spec = importlib.util.spec_from_file_location("gunicorn_conf", ROOT / "gunicorn.conf.py")
    conf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conf)
    calls = []
    monkeypatch.setattr(wsgi.app, "start", lambda: calls.append(os.getpid()))
    conf.post_fork(None, None)
    assert calls == [os.getpid()]


def test_the_bridge_refuses_to_work_in_a_process_that_did_not_create_it(monkeypatch):
    """Second line of defence: fail fast and say why, instead of waiting for a loop thread that does not exist."""
    import asyncio

    b = runtime.McpBridge(warm_up=False)
    monkeypatch.setattr(runtime.os, "getpid", lambda: b._pid + 1)
    assert b.health() == {"status": "down", "detail": "started in another process"}
    env = asyncio.run(b.call("lookup_employee_profile", {"employee_id": "E001"}))
    assert env["ok"] is False and env["error"]["code"] == "INTERNAL_ERROR"


def test_the_starting_page_follows_the_error_schema():
    r = starting_response({"PATH_INFO": "/chat", "REQUEST_METHOD": "POST"}, lambda s, h: None, failed=False)
    assert json.loads(r[0])["category"] == "infrastructure"
