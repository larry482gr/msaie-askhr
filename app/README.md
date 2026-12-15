# app/ - agent and API (Phase 3)

```
POST /chat  --> app/api.py (validation, error shapes)
                 --> app/service.py  ChatService.ask()
                      --> app/agent/graph.py   understand -> one workflow -> compose   (LangGraph)
                           --> app/agent/workflows.py   calls the MCP tools through ToolRunner (records the trace)
                                --> app/runtime.py  one long-lived stdio MCP server (mcp_server/)
GET  /health, GET /openapi.yaml
```
The API contract is `app/openapi.yaml` (OpenAPI 3.1). `tests/test_api.py` validates real responses against it.

## Run

```bash
pip install -r requirements.txt
python scripts/build_index.py                              # once; builds .chroma/
python scripts/chat.py "I am employee E001. Can I take three working days of PTO from 14 to 16 December 2026? Please draft a request to my manager."
gunicorn --workers 1 --threads 4 --timeout 180 wsgi:app    # the web app (also: python -m flask --app wsgi run)
curl -s localhost:8000/health
curl -s localhost:8000/chat -H 'content-type: application/json' -d '{"message": "How much PTO do I have?", "employee_id": "E001"}'
```
One gunicorn worker only: the app owns one MCP server subprocess and one copy of the embedding model (Render, 512 MB).
Without `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` the app still works: workflow answers come from templates, policy
questions return the retrieved sections, and `/health` reports `degraded`.

## How a message is handled

1. **understand**: deterministic rules (`app/agent/rules.py`) extract the employee ID, dates, day counts and destination from the
   text. The LLM (if configured) classifies the intent and fills gaps; its output is validated and can never overrule the rules.
   An employee ID is only accepted if the user wrote it (or the persona dropdown sent it). PTO working days come only from the
   user's own words.
2. **route** to `pto_request`, `pto_balance`, `international`, `policy_qa`, or a fixed reply (`static` for out of scope and for
   legal or tax advice, `clarify` for greetings). Missing details produce a question, not a guess (BR-014).
3. **workflow**: MCP tools in the order of the workflow specification; every call is added to `tool_trace`.
4. **compose**: the answer text comes from a template built from the tool results. If an LLM is configured, its wording is used
   only if `answers.verify` accepts it: every key number present, approvers and reviewers named, the BR-018 notice present for
   international work, no claim of approval or sending, citations only to retrieved sections. Otherwise the template is used.
   `meta.answer_source` says which.

Session context (employee ID, a workflow waiting for details, recent turns) is kept in memory for 30 minutes, at most 500 sessions.

## Response extras beyond FR-48

`status`, `intent`, `session_id`, `draft_email` (the same draft that is appended to `answer`; `sent` is always false) and `meta`
(`answer_source`, `latency_ms`, `engine`, `warnings`).

## Limits worth knowing

* Retrieval quality depends on the category filter: workflows search with `category=pto` or `international_work_tax`.
* Domestic remote work (POL-002, BR-005) and benefits have no workflow yet; they are answered as policy questions.
* There is no authentication and no rate limiting; employee IDs are demonstration identifiers (SR-009).
* The LangGraph engine could not be exercised in the build sandbox; run `pytest` locally: `test_langgraph_engine_gives_the_same_answers`
  compares it with the built-in runner and is skipped only if langgraph is not installed.
