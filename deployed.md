# Deployment record

Nothing below is a secret. Verified on 22 December 2026.

| Item | Value |
|---|---|
| Public URL | https://askhr-rxje.onrender.com |
| Health check | https://askhr-rxje.onrender.com/health |
| API contract | https://askhr-rxje.onrender.com/openapi.yaml |
| Platform | Render, free web service (one service: web UI, Flask API, LangGraph agent, MCP server over stdio, Chroma index, policies, mock data) |
| Deployed from | `main` branch, through GitHub Actions only (`autoDeploy: false`) |
| Deployed commit | The running commit is reported by `/health` under `build.commit`. Release tag: `v1.0` (final submission); `v1.0-eval` marks the commit of the evaluation runs. Check with `git rev-list -n1 v1.0` |
| Language model | `nvidia/nemotron-3.5-lightning` through OpenRouter (paid credit; see "Cost") |
| Last verified | 22 Dec 2026: CI green (validate 1 min, deploy 3 min incl. post-deploy smoke test). The gold evaluation ran against the public URL at commit `1f7d5e4`: 20 of 20 answered, 0 failed requests. The later commits up to the release (`071ff87` and after) changed documentation and evaluation scripts only (verify with `git diff 1f7d5e4 <release> --stat`) |

A healthy response looks like this (sample taken at the evaluation commit `1f7d5e4`; the `build` object is what the deployed version reports about itself; it never contains secrets):

```json
{"status":"ok","components":{"application":{"status":"up"},"mcp":{"status":"up","tools":5},"vector_db":{"status":"up"},"retrieval":{"status":"up"},"llm":{"status":"up"}},"engine":"langgraph","simulation_date":"2026-11-01","build":{"commit":"1f7d5e4","model":"nvidia/nemotron-3.5-lightning","llm_mode":"auto","retrieval":{"chunking":"section","chunk_size":800,"chunk_overlap":100,"top_k":6,"min_score":0.3,"embedder":"onnx","embedding_model":"sentence-transformers/all-MiniLM-L6-v2"}}}
```

`"status":"degraded"` with `"llm":{"status":"down", ...}` means the language model failed on its last call; the application keeps answering from its built-in templates (see "Operations").

## Cold start (free tier)

Render's free tier puts the service to sleep when idle. The first request after a sleep starts the container, the MCP subprocess and the embedding model, and then the first policy search loads the index.

| Measurement | Value |
|---|---|
| Cold start observed in the evaluation (21 Dec, first request after idle) | about 123 s |
| Cold start observed in the evaluation (22 Dec) | about 42 s |
| Warm-up request when the service had just been used | about 14 s |
| `/health` while starting | answers at once with `"status":"degraded"` and `retrieval: warming`, so a platform health check does not time out |

Open `/health` (and wait for `"status":"ok"`) a minute before a demo or grading session. Chat requests sent during start-up are answered with HTTP 503 "The service is starting. Please try again in a minute."

## Reproducing the two agentic demo tasks

In the web UI choose the persona in the drop-down (the employee ID is only a demonstration identifier, not a credential), then ask the question. The answer, the citations, the draft and a concise tool trace (tool names, arguments, results) are shown with every answer. The same calls work with the API:

```bash
curl -s -X POST https://askhr-rxje.onrender.com/chat -H 'Content-Type: application/json' -d '{"message": "<question>", "employee_id": "<id>"}'
```

| Task | Persona | Question | Expected MCP tool sequence |
|---|---|---|---|
| 1. PTO request guidance (gold G10) | E001 | For this fictional scenario, assume that today is 1 November 2026. I am employee E001. Can I take three working days of PTO from 14 to 16 December 2026? Please draft a request to my manager. | `lookup_employee_profile` → `check_pto_balance` → `search_policy_documents` → `check_policy_compliance` → `draft_hr_email` |
| 2. International remote work eligibility (gold G13) | E002 | For this fictional scenario, assume that today is 1 November 2026. I am employee E002, employed in Germany. Can I work remotely from Spain from 2 November to 13 December 2026 inclusive? | `lookup_employee_profile` → `search_policy_documents` → `check_policy_compliance` (then further policy searches) |

Expected outcomes: task 1 finds a balance of 12 days, says that 3 days are available (9 would remain), states that manager approval is required, and shows a draft that is labelled "Draft only – not sent." Task 2 counts 42 calendar days against the 30-day annual limit (12 over), says the request cannot proceed under the standard policy, points to the exception review by HR, Tax and Information Security, and gives no legal or tax advice. Nothing is approved, sent or changed in either task; the data files are read-only.

## One-time setup

1. Push the repository to GitHub.
2. Render: **New → Blueprint**, select the repository (reads `render.yaml`). In the service's environment set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` (the only secrets; they are never in the repository).
3. Render: service **Settings → Deploy Hook**, copy the URL.
4. GitHub: **Settings → Secrets and variables → Actions**: secret `RENDER_DEPLOY_HOOK_URL` (the hook), variable `RENDER_APP_URL` (the public URL).
5. Push to `main`. CI validates (install, syntax, tests including real MCP stdio round trips, start and smoke test of the app), then triggers the deploy, then smoke-tests the public URL and waits until `/health` reports the pushed commit.

## Environment variables on Render

| Variable | Source | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | dashboard (secret) | LLM access |
| `LLM_REASONING_EFFORT`, `LLM_MAX_TOKENS` | `render.yaml` | keeps a reasoning model from using the whole token budget |
| `LLM_TIMEOUT_S` (30), `LLM_BUDGET_S` (45) | `render.yaml` | one model call may take 30 s; one chat request may use 45 s of model time in total, then the templates finish the answer |
| `SIMULATION_DATE` | `render.yaml` | fixed reference date for the demonstration (2026-11-01); server configuration, never user input |
| `EMBEDDER`, `ONNX_CACHE_DIR` | `render.yaml` | `onnx` = same MiniLM model without PyTorch (fits 512 MB); its model is cached in the project directory |
| `HF_HOME` | `render.yaml` | model cache inside the project directory (used only if `EMBEDDER=huggingface`) |
| `PYTHON_VERSION`, `APP_ENV`, `LOG_LEVEL`, `TOKENIZERS_PARALLELISM` | `render.yaml` | runtime |
| `LLM_MODE=off` (optional) | dashboard | never call the model: reproducible, cost-free runs (status `disabled`) |

## Operations

- **Index missing or corrupted** (`/health` shows `vector_db: down`): redeploy. The build command rebuilds the index.
- **LLM down** (`/health` and the status panel show `Language model: down` with a reason): the app keeps answering from the built-in templates, so numbers, citations and compliance results are unaffected; only the wording is not model-written. The reason is one of `rate_limited`, `quota_exhausted`, `auth`, `model_unavailable`, `upstream`, `timeout`, `network`, `empty`. After a failure the model is paused for a short cooldown (30 s for a rate limit, 10 min for a used-up quota or a bad key), so answers stay fast and no calls are wasted.
- **`empty` reason:** the provider returned HTTP 200 without text. In the evaluation the Render log and the answer's `warnings` showed `finish_reason=length`: the reasoning model used its whole `LLM_MAX_TOKENS` budget on reasoning. The affected answers fell back to the templates (correct content, templated wording). Remedies: lower `LLM_REASONING_EFFORT`, raise `LLM_MAX_TOKENS` (and `LLM_TIMEOUT_S` with it), or use a model that does not reason.
- **Reproducible test runs without the model:** set `LLM_MODE=off` in the Render environment and redeploy; set it back to `auto` (or delete it) for the demonstration.
- **Rollback:** redeploy a previous commit from the Render dashboard.
- **Verify a deployment at any time:** `python scripts/smoke.py https://askhr-rxje.onrender.com --wait 240` (add `--expect-commit <sha>` to wait for a specific version).
- **Evaluation against the public URL:** `python scripts/run_eval.py --url https://askhr-rxje.onrender.com --label render-llm-on` (see `README.md` and `evaluation/`).

## Cost

Render and the policy index cost nothing (free web service, Chroma and the committed synthetic data files; no paid database). The language model is paid per token from a small OpenRouter credit: roughly 270 requests, including all evaluation runs, cost about USD 0.03 in total. The application also works with a free `:free` model (rate limits: about 20 requests per minute and 50 per day; failed calls count; the daily count resets at 00:00 UTC) and without any model (`LLM_MODE=off`).

## Known risks and issues

- **Memory:** the first deploy (PyTorch embedder) was killed by Render with "Out of memory (used over 512Mi)" right after the embedding model loaded. The service therefore sets `EMBEDDER=onnx`: the same all-MiniLM-L6-v2 model run by onnxruntime, with no PyTorch in the running service. Compare locally with `EMBEDDER=onnx python scripts/memcheck.py` and `EMBEDDER=huggingface python scripts/memcheck.py`. If 512 MB is still not enough, change the instance type in the dashboard.
- **Latency:** with the reasoning model, a chat answer takes about 15–40 s (p50 18 s, p95 37 s in the 22 Dec run; workflows p50 33 s), above the specification's targets (10 s for policy questions, 15 s for workflows). A policy search alone takes about 3.5 s on the free CPU. The per-request model budget keeps the worst case bounded (about 45 s plus retrieval).
- **Intermittent model failures:** see "`empty` reason" above.
- **Post-deploy smoke test:** the previous instance keeps answering while the new build starts, which once made the smoke test fail with 502/503. `/health` now reports the running commit and the test waits for the pushed one.
