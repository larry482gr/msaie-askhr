# AskHR – agentic HR assistant for NovaTech Solutions

AskHR helps employees of the fictional NovaTech Solutions with HR policy questions and two HR workflows. It combines
retrieval-augmented generation over six HR policies, five MCP tools over synthetic employee data, a LangGraph agent and a
small web UI. Academic project (MSAIE, AI Engineering Techniques and Architectures). **All company data is fictional; this
is not an HR system and gives no legal or tax advice.**

**Deployed application:** https://askhr-rxje.onrender.com (health check: https://askhr-rxje.onrender.com/health).
Render's free tier sleeps when idle, so the first request after a pause can take about a minute; wait until `/health`
reports `status: ok`. The running commit is shown in `/health` under `build.commit`; see `deployed.md`.

## What it does

| Request | Workflow |
|---|---|
| "Can I take three days of PTO next week? Draft the request." | **Workflow 1:** employee lookup, PTO balance, policy retrieval, compliance check, draft email to the manager |
| "Can I work from Spain for six weeks?" | **Workflow 2:** employee lookup, policy retrieval, calendar-day calculation against the 30-day limit, exception route, security requirements |
| "How many PTO days does a full-time employee get?" | Policy Q&A with citations |
| Weather, legal or tax advice, unknown policy topics | Refused or redirected |

Safety rules built in: the assistant **never approves** anything, **never sends** email (drafts are labelled "Draft only – not
sent."), **never changes** records, and does not give personalised legal or tax advice. Employee IDs are demo identifiers,
not credentials. The simulation date (default 2026-11-01) is server configuration, never user input.

## Architecture

```
Browser UI  →  Flask (app/api.py)  →  LangGraph agent (app/agent/)
                                        ├─ RAG: rag/  (PDF parsing, section chunks, MiniLM embeddings, Chroma)
                                        ├─ MCP client → MCP server over stdio (mcp_server/): 5 tools, read-only data
                                        └─ OpenRouter LLM (wording only; checked, with a template fallback)
```

Deterministic code decides employee, dates, day counts and compliance. The LLM only classifies intent, fills gaps and
words the answer; its output is verified (numbers, no approval claims, citations must have been retrieved) and replaced by
a template if it fails. Details: `app/README.md`, `mcp_server/README.md`, `CONTRACT.md`, `app/openapi.yaml`.

| Directory | Contents | Owner |
|---|---|---|
| `hr_policies/`, `business_requirements/`, `mock_data/`, `evaluation/` | Policies (PDF), business rules and workflow specs, synthetic data, evaluation | HR and Quality Lead |
| `rag/`, `mcp_server/`, `app/`, `scripts/`, `tests/`, `.github/` | Code, tests, CI/CD | Technical Lead |

The MCP package is named `mcp_server/` (not `mcp/`) so it does not shadow the official `mcp` SDK it imports.

## Run it locally

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then set OPENROUTER_API_KEY and OPENROUTER_MODEL (never commit .env)
python scripts/build_index.py   # parses hr_policies/*.pdf and builds the Chroma index (downloads MiniLM once)
python -m flask --app wsgi run  # or: gunicorn --workers 1 --threads 4 --timeout 180 wsgi:app
```

Open http://127.0.0.1:5000. Without an LLM key the app still works: workflow answers come from templates and policy questions
return the top matching sections.

Command-line chat through the real stack: `python scripts/chat.py "I am employee E002, based in Germany. Can I work remotely from Spain for six weeks, from 2 November to 13 December 2026 inclusive?"`

## Test it

```bash
pytest                                              # offline unit, API, MCP stdio and graph tests
pytest -m integration -s                            # real MiniLM, Chroma and OpenRouter (needs network and a key)
python scripts/smoke.py http://127.0.0.1:5000       # health, personas, validation, workflow 2 end to end
```

## Evaluation (SRS section 15)

The gold standard lives in `evaluation/gold_standard.json` (partner-owned). The scripts only read it.

```bash
# the deployed application, language model on. With a paid model there is no throttling (about 20-40 s per case);
# with a ":free" model it is throttled automatically to ONE request per minute (about 20 minutes, up to about 40 of the 50 daily calls)
python scripts/run_eval.py --url https://askhr-rxje.onrender.com --label render-llm-on

# correctness without the model (deterministic, no provider quota, no waiting): LLM_MODE=off in Render, then set it back
python scripts/run_eval.py --url https://askhr-rxje.onrender.com --label render-llm-off
python scripts/run_eval.py --local --llm off --label local-llm-off      # also hashes mock_data before/after (integrity evidence)

# interrupted or rate-limited? continue where it stopped (answered cases are kept)
python scripts/run_eval.py --url https://askhr-rxje.onrender.com --resume evaluation/results/<run>

# retrieval ablation, no LLM: section-aware vs plain chunking, K = 3, 5, 6, 10
python scripts/compare_retrieval.py --build
```

`--throttle auto` (default) waits 60 s between request starts only when the model in `/health` is a ":free" (or unknown) model,
and does nothing for a paid model or with the model off; `--throttle 0` disables it, `--throttle N` sets another interval. When throttled, repeat timings, the concurrency
check and the warm-up are off unless requested. The plan (requests, ETA, estimated provider calls) is printed first.

Each run writes `evaluation/results/<time>_<label>/` with `results.json` (rewritten after every case), `report.md` and
`evaluation_results.csv` in the team's column layout (`evaluation/evaluation_methodology.md`): commit, model, retrieval
configuration, answer, citations, tools, latency and automatic checks are filled in; the six score columns (1 / 0.5 / 0 /
N/A) are left for the reviewer. Then `python scripts/run_eval.py --summarise <dir>` computes the methodology's metrics
(100 x sum of scores / applicable cases, with full/partial/failed counts and both target sets). Latency percentiles use
linear interpolation; cold-start requests are reported separately. The commit comes from `/health` (`build.commit`).
`pytest tests/test_evaluation.py` runs the same scoring against the gold file with a fake retriever.

## API

`POST /chat`, `GET /health`, `GET /personas`, `GET /openapi.yaml` (contract: `app/openapi.yaml`). `/health` reports
application, MCP, vector database, retrieval and LLM status plus a `build` object (commit, model, retrieval settings) and never exposes secrets.

## Configuration (environment variables)

See `.env.example`. Important ones: `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `LLM_REASONING_EFFORT` and `LLM_MAX_TOKENS`
(reasoning models need headroom), `TOP_K`, `MIN_SCORE`, `SIMULATION_DATE`, `MOCK_DATA_DIR`, `CHROMA_DIR`, `LOG_LEVEL`.

## Deployment and CI/CD

Single Render free web service (`render.yaml`): the build installs CPU-only torch and the requirements and builds the index (the running service embeds with onnxruntime, so PyTorch is not loaded at run time);
the app runs with one gunicorn worker. GitHub Actions (`.github/workflows/ci.yml`) installs, checks syntax, runs the tests,
starts the app and smoke-tests it on every commit, and triggers the Render deploy only on `main` after those pass. See `deployed.md`.

## Known limitations

- Retrieval is imperfect: some multi-document questions miss a relevant section (for example G06 does not retrieve the three-day limit); the evaluation reports this (`evaluation/`).
- Latency with the reasoning model is 15-40 s per answer, above the SRS targets (10 s / 15 s); a per-request model time budget (`LLM_BUDGET_S`) keeps it bounded.
- The first request after Render's free tier sleeps can take a minute (cold start, model load).
- LLM wording depends on the model (a reasoning model can run out of tokens and return nothing); every answer has a deterministic fallback.
- Evaluation results are documented separately in `evaluation/` and `design-and-evaluation.md`.
