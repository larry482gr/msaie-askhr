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
| `EMBEDDER`, `ONNX_CACHE_DIR` | `render.yaml` | `onnx` = same MiniLM model without PyTorch (fits 512 MB); its model is cached in the project directory |
| `HF_HOME` | `render.yaml` | model cache inside the project directory (used only if `EMBEDDER=huggingface`) |
| `PYTHON_VERSION`, `APP_ENV`, `LOG_LEVEL`, `TOKENIZERS_PARALLELISM` | `render.yaml` | runtime |

## Operations

- **Cold start:** the free tier sleeps when idle; the first request can take about a minute. Open `/health` before a demo.
- **Index missing or corrupted** (`/health` shows `vector_db: down`): redeploy. The build command rebuilds the index.
- **LLM down or key invalid:** the app keeps answering from templates; `/health` shows `llm: down`.
- **Rollback:** redeploy a previous commit from the Render dashboard.
- **Verify a deployment at any time:** `python scripts/smoke.py <public URL> --wait 240`

## Known risks

- Memory: the first deploy (PyTorch embedder) was killed by Render with "Out of memory (used over 512Mi)" right after the
  embedding model loaded. The service therefore sets `EMBEDDER=onnx`: the same all-MiniLM-L6-v2 model run by onnxruntime
  (the export that chromadb ships), with no PyTorch in the running service. Compare locally with
  `EMBEDDER=onnx python scripts/memcheck.py` and `EMBEDDER=huggingface python scripts/memcheck.py`, then check the
  Render "Metrics" tab. If 512 MB is still not enough, change the instance type to Standard (2 GB) in the dashboard.
- The post-deploy smoke test in CI can pass against the previous instance while the new build is still starting.
