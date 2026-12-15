"""POST /chat and GET /health: validation, error shapes, and conformance of every response to app/openapi.yaml."""
import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from app.api import MAX_MESSAGE_CHARS, OPENAPI_PATH, create_app, validate_chat_payload
from app.service import ApiError
from conftest import FakeLLM, FakeRetriever

SPEC = yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8"))
PTO_MSG = "I am employee E001. Can I take three working days of PTO from 14 to 16 December 2026? Please draft a request to my manager."
INTL_MSG = ("I am employee E002, based in Germany. Can I work remotely from Spain for six weeks, "
            "from 2 November to 13 December 2026 inclusive? Please explain the approval requirements.")


def validator(name):
    return Draft202012Validator({"$ref": f"#/components/schemas/{name}", "components": SPEC["components"]})


def assert_conforms(body, name):
    errors = sorted(validator(name).iter_errors(body), key=lambda e: list(e.path))
    assert not errors, [f"{'/'.join(map(str, e.path))}: {e.message}" for e in errors]


@pytest.fixture
def client(make_service):
    service, _ = make_service()
    return create_app(service).test_client()


def post(client, body, **kw):
    return client.post("/chat", json=body, **kw)


# ------------------------------------------------------------------ OpenAPI document
def test_openapi_document_is_valid_and_matches_the_routes(make_service):
    Draft202012Validator.check_schema({"components": SPEC["components"]})
    assert SPEC["openapi"].startswith("3.1")
    app = create_app(make_service()[0])
    routes = {(r.rule, m) for r in app.url_map.iter_rules() for m in r.methods - {"HEAD", "OPTIONS"} if r.endpoint not in ("static", "ui")}
    documented = {(path, m.upper()) for path, item in SPEC["paths"].items() for m in item}
    assert routes == documented


def test_openapi_is_served(client):
    r = client.get("/openapi.yaml")
    assert r.status_code == 200 and yaml.safe_load(r.data)["info"]["title"] == "AskHR API"


# ------------------------------------------------------------------ /chat success
@pytest.mark.parametrize("message, status, intent", [
    (PTO_MSG, "answered", "pto_request"),
    (INTL_MSG, "answered", "international_remote_work"),
    ("How much PTO do I have?", "clarification", "pto_balance"),
    ("What's the weather in Basel?", "refused", "out_of_scope"),
    ("hello", "clarification", "unclear"),
    ("What is the annual limit for international remote work?", "answered", "policy_question"),
    ("E999 wants 3 days of PTO", "clarification", "pto_request"),
])
def test_chat_responses_conform_to_the_openapi_schema(client, message, status, intent):
    r = post(client, {"message": message})
    assert r.status_code == 200 and r.mimetype == "application/json"
    body = r.get_json()
    assert (body["status"], body["intent"]) == (status, intent)
    assert_conforms(body, "ChatResponse")
    assert set(body) >= {"answer", "citations", "tool_trace", "session_id"}   # SRS FR-48


def test_the_pto_demo_over_http(client):
    body = post(client, {"message": PTO_MSG}).get_json()
    assert "nine working days" in body["answer"] and body["draft_email"]["sent"] is False
    assert [t["tool"] for t in body["tool_trace"]][-1] == "draft_hr_email"


def test_session_and_persona_round_trip(client):
    first = post(client, {"message": "How much PTO do I have?", "employee_id": "e001"}).get_json()
    assert "Alex Morgan" in first["answer"]
    second = post(client, {"message": "and how much is left?", "session_id": first["session_id"]}).get_json()
    assert second["session_id"] == first["session_id"] and "Alex Morgan" in second["answer"]


def test_null_optional_fields_are_accepted(client):
    r = post(client, {"message": "hello", "employee_id": None, "session_id": None})
    assert r.status_code == 200


# ------------------------------------------------------------------ /chat validation (NS-2)
@pytest.mark.parametrize("body", [
    [], "text", 5, {}, {"message": ""}, {"message": "   "}, {"message": 7}, {"message": None},
    {"message": "x" * (MAX_MESSAGE_CHARS + 1)}, {"message": "hi\x00"},
    {"message": "hi", "extra": 1}, {"message": "hi", "employee_id": 5}, {"message": "hi", "employee_id": "E001; DROP"},
    {"message": "hi", "session_id": "short"}, {"message": "hi", "session_id": "bad id with spaces!"},
])
def test_invalid_payloads_are_rejected(client, body):
    r = post(client, body)
    assert r.status_code == 400
    assert_conforms(r.get_json(), "Error")
    assert r.get_json()["category"] == "validation"


def test_non_json_and_malformed_json_are_rejected(client):
    for kwargs in ({"data": "message=hi"}, {"data": "{broken", "content_type": "application/json"}):
        r = client.post("/chat", **kwargs)
        assert r.status_code == 400 and r.get_json()["category"] == "validation"


def test_oversized_body_and_unknown_routes(client):
    r = client.post("/chat", data=json.dumps({"message": "x" * 20000}), content_type="application/json")
    assert r.status_code == 413 and r.get_json()["category"] == "validation"
    assert client.get("/nope").status_code == 404 and client.get("/chat").status_code == 405
    assert_conforms(client.get("/nope").get_json(), "Error")


def test_validate_chat_payload_normalises():
    assert validate_chat_payload({"message": "  hi  ", "employee_id": " e001 "}) == {"message": "hi", "employee_id": "E001", "session_id": None}


# ------------------------------------------------------------------ error mapping (FR-49)
class _Raises:
    """Service stand-in whose ask() raises."""
    def __init__(self, base, exc):
        self._base, self._exc = base, exc
        self.settings, self.llm, self.engine = base.settings, base.llm, base.engine

    async def ask(self, *a, **k):
        raise self._exc


@pytest.mark.parametrize("category, http", [("tool", 502), ("retrieval", 503), ("infrastructure", 503), ("workflow", 500)])
def test_api_errors_map_to_http_status_and_the_standard_body(make_service, category, http):
    service, _ = make_service()
    c = create_app(_Raises(service, ApiError(category, "Friendly message."))).test_client()
    r = post(c, {"message": "hi"})
    assert r.status_code == http and r.get_json() == {"status": "error", "category": category, "message": "Friendly message."}
    assert_conforms(r.get_json(), "Error")


def test_unexpected_exceptions_do_not_leak(make_service):
    service, _ = make_service()
    c = create_app(_Raises(service, RuntimeError("secret stack detail /etc/shadow"))).test_client()
    r = post(c, {"message": "hi"})
    assert r.status_code == 500 and "secret" not in r.get_data(as_text=True) and r.get_json()["category"] == "workflow"


def test_timeouts_are_infrastructure_errors(make_service):
    service, _ = make_service()
    c = create_app(_Raises(service, TimeoutError())).test_client()
    r = post(c, {"message": "hi"})
    assert r.status_code == 503 and r.get_json()["category"] == "infrastructure"


def test_retrieval_outage_over_http(make_service):
    service, _ = make_service(retriever=FakeRetriever(error=RuntimeError("down")))
    r = post(create_app(service).test_client(), {"message": "What is the annual wellness allowance?"})
    assert r.status_code == 503 and r.get_json()["category"] == "retrieval"


# ------------------------------------------------------------------ /health
class FakeBridge:
    def __init__(self, mcp="up", retrieval="up"):
        self._mcp, self.retrieval = mcp, {"status": retrieval}

    def health(self):
        return {"status": self._mcp, "tools": 5} if self._mcp == "up" else {"status": "down", "detail": "not connected"}


def health(make_service, bridge=None, llm=None):
    service, _ = make_service(llm=llm)
    r = create_app(service, bridge=bridge).test_client().get("/health")
    body = r.get_json()
    assert_conforms(body, "Health")
    return r.status_code, body


def test_health_ok_when_everything_is_up(make_service):
    code, body = health(make_service, FakeBridge(), llm=FakeLLM())
    assert code == 200 and body["status"] == "ok"
    assert set(body["components"]) == {"application", "mcp", "vector_db", "retrieval", "llm"}
    assert body["components"]["llm"]["status"] == "untested" and body["simulation_date"] == "2026-11-01"


def test_health_degraded_without_an_llm_or_index(make_service):
    assert health(make_service, FakeBridge())[1]["status"] == "degraded"           # no LLM configured
    code, body = health(make_service, FakeBridge(retrieval="down"), llm=FakeLLM())
    assert code == 200 and body["status"] == "degraded" and body["components"]["vector_db"]["status"] == "down"


def test_health_down_when_mcp_is_unreachable(make_service):
    code, body = health(make_service, FakeBridge(mcp="down"), llm=FakeLLM())
    assert code == 503 and body["status"] == "down"


def test_health_reports_the_last_llm_outcome_without_calling_it(make_service):
    llm = FakeLLM(fail=True)
    service, _ = make_service(llm=llm)
    c = create_app(service, bridge=FakeBridge()).test_client()
    post(c, {"message": PTO_MSG})                       # the compose call fails and is remembered
    assert c.get("/health").get_json()["components"]["llm"]["status"] == "down"
    calls = dict(llm.calls)
    c.get("/health")
    assert llm.calls == calls                           # health never calls the model


def test_secrets_never_appear_in_responses(make_service, settings):
    from dataclasses import replace

    secret = "sk-or-very-secret-key"
    s = replace(settings, openrouter_api_key=secret)
    service, _ = make_service(settings_=s, llm=FakeLLM(fail=True))
    c = create_app(service, bridge=FakeBridge()).test_client()
    texts = [c.get("/health").get_data(as_text=True), post(c, {"message": PTO_MSG}).get_data(as_text=True),
             post(c, {"message": ""}).get_data(as_text=True), c.get("/openapi.yaml").get_data(as_text=True)]
    assert all(secret not in t for t in texts) and secret not in repr(s)


# ------------------------------------------------------------------ UI, personas, headers
def test_ui_page_is_served_with_a_strict_content_security_policy(client):
    r = client.get("/")
    assert r.status_code == 200 and r.mimetype == "text/html"
    html = r.get_data(as_text=True)
    assert "<title>AskHR" in html and 'lang="en"' in html
    csp = r.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "unsafe-inline" not in csp and "unsafe-eval" not in csp
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert client.get("/static/app.js").status_code == 200 and client.get("/static/style.css").status_code == 200


def test_ui_files_have_no_inline_script_and_no_unsafe_html_insertion():
    static = Path(__file__).resolve().parents[1] / "app" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    js = (static / "app.js").read_text(encoding="utf-8")
    import re

    assert not re.search(r"<script(?![^>]*\bsrc=)", html) and " onclick=" not in html and "style=" not in html
    assert "http://" not in html + js and "https://" not in html + js  # nothing loaded from, or sent to, another site
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert banned not in js


def test_personas_lists_demo_identities_only(client):
    r = client.get("/personas")
    assert r.status_code == 200
    body = r.get_json()
    assert_conforms(body, "Personas")
    ids = [p["employee_id"] for p in body["personas"]]
    assert ids == sorted(ids) and "E001" in ids and "E002" in ids
    text = json.dumps(body).lower()
    assert "balance" not in text and "remaining" not in text and "manager" not in text  # identifiers only
    assert r.headers["Cache-Control"] == "no-store"


def test_personas_reports_a_missing_data_directory_without_leaking_paths(make_service, tmp_path):
    from dataclasses import replace

    service, _ = make_service()
    service.settings = replace(service.settings, mock_data_dir=tmp_path / "nowhere")
    r = create_app(service).test_client().get("/personas")
    assert r.status_code == 503 and r.get_json()["category"] == "infrastructure"
    assert "nowhere" not in r.get_data(as_text=True)


def test_hidden_attribute_is_not_overridden_by_component_styles():
    css = (Path(__file__).resolve().parents[1] / "app" / "static" / "style.css").read_text(encoding="utf-8")
    assert "[hidden] { display: none !important; }" in css  # .busy uses display:flex and would otherwise stay visible
