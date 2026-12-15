# Deployment record

> Fill in the placeholders marked `TODO` after the first successful deploy. Nothing below is a secret.

| Item | Value |
|---|---|
| Public URL | `TODO https://<service-name>.onrender.com` |
| Health check | `TODO <public URL>/health` |
| API contract | `TODO <public URL>/openapi.yaml` |
| Platform | Render, free web service (single service: Flask, LangGraph, MCP server over stdio, Chroma, policies, mock data) |
| Deployed from | `main` branch, through GitHub Actions only (`autoDeploy: false`) |
| Last verified | `TODO date, commit, result of scripts/smoke.py` |

## One-time setup

1. Push the repository to GitHub.
2. Render: **New → Blueprint**, select the repository (reads `render.yaml`). In the service's environment set
   `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` (the only secrets; they are never in the repository).
3. Render: service **Settings → Deploy Hook**, copy the URL.
4. GitHub: **Settings → Secrets and variables → Actions**: secret `RENDER_DEPLOY_HOOK_URL` (the hook), variable `RENDER_APP_URL` (the public URL).
5. Push to `main`. CI validates, then triggers the deploy, then smoke-tests the public URL.

## Environment variables on Render

| Variable | Source | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | dashboard (secret) | LLM access |
| `LLM_REASONING_EFFORT`, `LLM_MAX_TOKENS` | `render.yaml` | keeps reasoning models from using the whole token budget |
| `SIMULATION_DATE` | `render.yaml` | fixed reference date for the demonstration (2026-11-01) |
| `HF_HOME` | `render.yaml` | model cache inside the project directory so build-time downloads exist at runtime |
| `PYTHON_VERSION`, `APP_ENV`, `LOG_LEVEL`, `TOKENIZERS_PARALLELISM` | `render.yaml` | runtime |

## Operations

- **Cold start:** the free tier sleeps when idle; the first request can take about a minute. Open `/health` before a demo.
- **Index missing or corrupted** (`/health` shows `vector_db: down`): redeploy. The build command rebuilds the index.
- **LLM down or key invalid:** the app keeps answering from templates; `/health` shows `llm: down`.
- **Rollback:** redeploy a previous commit from the Render dashboard.
- **Verify a deployment at any time:** `python scripts/smoke.py <public URL> --wait 240`

## Known risks

- Memory: torch (CPU), MiniLM, Chroma and Flask must fit in 512 MB. Check the Render metrics after the first deploy.
- The post-deploy smoke test in CI can pass against the previous instance while the new build is still starting.
