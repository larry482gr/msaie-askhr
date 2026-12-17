"""How the app behaves when the language model is rate-limited, out of quota or unreachable.

Background: on the free OpenRouter tier the model allows about 20 requests a minute and 50 a day, failed calls included, so a
batch of test cases can use it up. The answers must still come out (templates), quickly, and /health must say why.
"""
import pytest

import rag.answer as answer
from app.api import create_app
from app.service import COOLDOWN_S, TrackedLLM
from rag.answer import LLMError, OpenRouterClient, classify_http_error
from rag.config import ConfigError, Settings
from tests.conftest import FakeLLM
from tests.test_api import PTO_MSG, assert_conforms, post


# ------------------------------------------------------------------ classification and retry
@pytest.mark.parametrize("status,text,kind", [
    (429, "Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day", "quota_exhausted"),
    (429, "Rate limit exceeded: requests per minute", "rate_limited"),
    (402, "insufficient credits", "quota_exhausted"),
    (401, "No auth credentials found", "auth"), (403, "forbidden", "auth"),
    (404, "No endpoints found for this model", "model_unavailable"),
    (502, "bad gateway", "upstream"), (503, "overloaded", "upstream"),
    (400, "bad request", "other"),
])
def test_http_errors_are_classified(status, text, kind):
    assert classify_http_error(status, text) == kind


class _Resp:
    def __init__(self, status, text="", payload=None, headers=None):
        self.status_code, self.text, self._payload, self.headers = status, text, payload, headers or {}

    def json(self):
        return self._payload


OK = _Resp(200, payload={"choices": [{"message": {"content": " hello "}}]})


@pytest.fixture
def client_with(monkeypatch):
    """OpenRouterClient whose HTTP replies are scripted; returns (client, calls, sleeps)."""
    def make(*replies):
        calls, sleeps = [], []
        queue = list(replies)

        def fake_post(*a, **k):
            calls.append(1)
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        import requests
        monkeypatch.setattr(requests, "post", fake_post)
        monkeypatch.setattr("time.sleep", lambda s: sleeps.append(s))
        return OpenRouterClient("k", "m", "http://x"), calls, sleeps
    return make


def test_a_short_rate_limit_is_retried_once_after_the_providers_hint(client_with):
    client, calls, sleeps = client_with(_Resp(429, "requests per minute", headers={"Retry-After": "3"}), OK)
    assert client.complete([{"role": "user", "content": "x"}]) == "hello" and len(calls) == 2 and sleeps == [3.0]


def test_a_wait_hint_is_capped(client_with):
    client, calls, sleeps = client_with(_Resp(429, "rpm", headers={"Retry-After": "120"}), OK)
    client.complete([])
    assert sleeps == [OpenRouterClient.MAX_RETRY_WAIT_S]


def test_a_provider_error_is_retried_once_but_not_twice(client_with):
    client, calls, _ = client_with(_Resp(503, "x"), _Resp(503, "x"), OK)
    with pytest.raises(LLMError) as exc:
        client.complete([])
    assert exc.value.kind == "upstream" and len(calls) == 2


@pytest.mark.parametrize("reply,kind", [
    (_Resp(429, "free-models-per-day exceeded"), "quota_exhausted"),
    (_Resp(401, "bad key"), "auth"),
    (_Resp(404, "no endpoints"), "model_unavailable"),
])
def test_a_daily_quota_a_bad_key_or_a_missing_model_are_not_retried(client_with, reply, kind):
    client, calls, sleeps = client_with(reply)
    with pytest.raises(LLMError) as exc:
        client.complete([])
    assert exc.value.kind == kind and len(calls) == 1 and sleeps == []


def test_timeouts_and_network_errors_are_classified_and_not_retried(client_with):
    import requests

    client, calls, _ = client_with(requests.Timeout())
    with pytest.raises(LLMError) as exc:
        client.complete([])
    assert exc.value.kind == "timeout" and len(calls) == 1
    client, calls, _ = client_with(requests.ConnectionError())
    with pytest.raises(LLMError) as exc:
        client.complete([])
    assert exc.value.kind == "network"


# ------------------------------------------------------------------ cooldown (circuit breaker)
class _Clock:
    t = 1000.0

    def __call__(self):
        return self.t


class _Inner:
    def __init__(self, *outcomes):
        self.outcomes, self.calls = list(outcomes), 0

    def complete(self, messages):
        self.calls += 1
        o = self.outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        return o


def test_after_a_quota_error_the_model_is_not_called_again_until_the_cooldown_ends():
    clock, inner = _Clock(), _Inner(LLMError("quota", kind="quota_exhausted"), "fine")
    llm = TrackedLLM(inner, clock=clock)
    with pytest.raises(LLMError):
        llm.complete([])
    for _ in range(3):                                   # a batch of requests: no calls reach the provider, none are slow
        with pytest.raises(LLMError) as exc:
            llm.complete([])
        assert exc.value.kind == "paused"
    assert inner.calls == 1
    clock.t += COOLDOWN_S["quota_exhausted"] + 1
    assert llm.complete([]) == "fine" and inner.calls == 2
    assert llm.health() == {"status": "up"} and llm.last_error_kind is None


def test_health_explains_the_failure_without_quoting_the_provider():
    clock = _Clock()
    llm = TrackedLLM(_Inner(LLMError("OpenRouter returned HTTP 429: secret-ish provider text", kind="rate_limited")), clock=clock)
    assert llm.health() == {"status": "untested"}
    with pytest.raises(LLMError):
        llm.complete([])
    h = llm.health()
    assert h["status"] == "down" and h["reason"] == "rate_limited" and 0 < h["retry_in_s"] <= 31
    assert "rate limit" in h["detail"] and "provider text" not in str(h)


def test_unclassified_failures_do_not_pause_calls():
    llm = TrackedLLM(_Inner(LLMError("odd"), "ok"), clock=_Clock())
    with pytest.raises(LLMError):
        llm.complete([])
    assert llm.complete([]) == "ok"


def test_not_configured_and_disabled_are_reported_as_such():
    assert TrackedLLM(None).health() == {"status": "not_configured"}
    h = TrackedLLM(None, disabled=True).health()
    assert h["status"] == "disabled" and "LLM_MODE=off" in h["detail"]


# ------------------------------------------------------------------ through the API
def test_health_shows_why_the_model_is_down_and_answers_still_come_out(make_service):
    inner = _Inner(*[LLMError("quota", kind="quota_exhausted")] * 5)
    service, _ = make_service(llm=inner)
    c = create_app(service, bridge=None).test_client()
    body = post(c, {"message": PTO_MSG}).get_json()
    assert body["status"] == "answered" and body["meta"]["answer_source"] == "template"
    health = c.get("/health").get_json()
    assert_conforms(health, "Health")
    assert health["status"] == "degraded" and health["components"]["llm"]["reason"] == "quota_exhausted"
    calls = inner.calls
    for _ in range(3):
        assert post(c, {"message": PTO_MSG}).get_json()["status"] == "answered"
    assert inner.calls == calls, "while the cooldown runs, no further calls reach the provider"


def test_llm_mode_off_never_calls_the_model_and_is_not_a_degradation(make_service, settings):
    from dataclasses import replace

    llm = FakeLLM()
    service, _ = make_service(llm=llm, settings_=replace(settings, llm_mode="off"))
    c = create_app(service, bridge=None).test_client()
    assert post(c, {"message": PTO_MSG}).get_json()["meta"]["answer_source"] == "template"
    health = c.get("/health").get_json()
    assert health["components"]["llm"]["status"] == "disabled" and health["status"] == "ok"
    assert sum(llm.calls.values()) == 0, "a client that is handed in must not be used either"


def test_production_wiring_skips_the_client_when_the_mode_is_off(monkeypatch):
    import app.api as api

    class Boom:
        @staticmethod
        def from_settings(s):
            raise AssertionError("the client must not even be created")

    monkeypatch.setattr(api, "OpenRouterClient", Boom)
    monkeypatch.setattr("app.runtime.McpBridge", lambda: type("B", (), {"start": lambda self: self})())
    service, _ = api.build_production_service(Settings.from_env(env={"LLM_MODE": "off", "OPENROUTER_API_KEY": "k", "OPENROUTER_MODEL": "m"}))
    assert service.llm.health()["status"] == "disabled"


def test_llm_mode_is_validated():
    assert Settings.from_env(env={}).llm_mode == "auto" and Settings.from_env(env={"LLM_MODE": " OFF "}).llm_mode == "off"
    with pytest.raises(ConfigError):
        Settings.from_env(env={"LLM_MODE": "sometimes"})
