"""/health says what is running (commit, model, retrieval settings) and the smoke test can wait for a commit."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import smoke  # noqa: E402

from app import buildinfo  # noqa: E402
from app.api import create_app  # noqa: E402


def test_commit_comes_from_the_platform_and_is_validated(monkeypatch):
    for name in buildinfo._COMMIT_VARS:
        monkeypatch.delenv(name, raising=False)
    assert buildinfo.commit() == "unknown"
    monkeypatch.setenv("RENDER_GIT_COMMIT", "3F2A9C1D" + "0" * 32)
    assert buildinfo.commit() == "3f2a9c1"
    monkeypatch.setenv("RENDER_GIT_COMMIT", "not a commit; rm -rf")
    assert buildinfo.commit() == "unknown"


def test_health_reports_the_build_and_nothing_secret(make_service, monkeypatch):
    monkeypatch.setenv("RENDER_GIT_COMMIT", "abcdef1234567")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-supersecretvalue123456")
    svc, _ = make_service()
    body = create_app(service=svc).test_client().get("/health").get_json()
    b = body["build"]
    assert b["commit"] == "abcdef1" and b["llm_mode"] == "auto" and b["model"] is None
    assert b["retrieval"]["chunking"] == "section" and b["retrieval"]["top_k"] == 6 and "chunk_size" in b["retrieval"]
    assert "supersecret" not in json.dumps(body)


def test_health_names_the_model_when_one_is_configured(make_service):
    class Named:
        model = "vendor/some-model:free"

        def complete(self, messages):
            return "{}"

    svc, _ = make_service(llm=Named())
    assert create_app(service=svc).test_client().get("/health").get_json()["build"]["model"] == "vendor/some-model:free"


class _Health(BaseHTTPRequestHandler):
    commits = ["oldoldo"]          # served in order; the last one repeats
    seen = 0

    def do_GET(self):  # noqa: N802
        i = min(type(self).seen, len(self.commits) - 1)
        type(self).seen += 1
        body = json.dumps({"status": "ok", "components": {"retrieval": {"status": "up"}}, "build": {"commit": self.commits[i]}}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def health_server():
    srv = HTTPServer(("127.0.0.1", 0), _Health)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _Health.seen = 0
    yield srv, f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_smoke_waits_for_the_expected_commit(health_server, monkeypatch):
    _, url = health_server
    _Health.commits = ["oldoldo", "oldoldo", "newnewn"]
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    health = smoke.wait_until_ready(url, 30, "newnewn1234567890")
    assert health["build"]["commit"] == "newnewn" and _Health.seen == 3


def test_smoke_gives_up_if_the_commit_never_arrives(health_server, monkeypatch):
    _, url = health_server
    _Health.commits = ["oldoldo"]
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    clock = iter(range(0, 10_000, 40))
    monkeypatch.setattr(smoke.time, "time", lambda: next(clock))
    with pytest.raises(SystemExit) as exc:
        smoke.wait_until_ready(url, 100, "newnewn")
    assert "waiting for newnewn" in str(exc.value)


def test_smoke_continues_when_the_platform_reports_no_commit(health_server, monkeypatch, capsys):
    _, url = health_server
    _Health.commits = ["unknown"]
    assert smoke.wait_until_ready(url, 30, "abcdef1")["build"]["commit"] == "unknown"
    assert "cannot be verified" in capsys.readouterr().out


def test_chat_is_retried_on_gateway_errors_only(monkeypatch):
    replies = iter([(502, "<html>"), (503, "{}"), (200, '{"ok": true}')])
    monkeypatch.setattr(smoke, "call", lambda *a, **k: next(replies))
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    assert smoke.chat_with_retry("http://x", {"message": "m"}) == (200, '{"ok": true}')
    replies2 = iter([(400, "bad"), (200, "never reached")])
    monkeypatch.setattr(smoke, "call", lambda *a, **k: next(replies2))
    assert smoke.chat_with_retry("http://x", {}) == (400, "bad")
    replies3 = iter([(502, "a")] * 5)
    monkeypatch.setattr(smoke, "call", lambda *a, **k: next(replies3))
    assert smoke.chat_with_retry("http://x", {}, attempts=3)[0] == 502


def test_smoke_keeps_waiting_while_the_previous_version_without_build_info_still_answers(health_server, monkeypatch):
    """The deploy-time failure: the old instance has no `build` object. That must not count as 'cannot be verified'."""
    srv, url = health_server

    class Old(_Health):
        n = 0

        def do_GET(self):  # noqa: N802
            Old.n += 1
            build = {} if Old.n < 3 else {"build": {"commit": "newnewn"}}
            body = json.dumps({"status": "ok", "components": {"retrieval": {"status": "up"}}, **build}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv.RequestHandlerClass = Old
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    assert smoke.wait_until_ready(url, 30, "newnewn")["build"]["commit"] == "newnewn" and Old.n == 3
