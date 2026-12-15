# rag/ — policy retrieval (Phase 1)

```
hr_policies/*.pdf|md ──load──▶ parse (sections, pages, BR tags) ──chunk──▶ embed ──▶ Chroma
                                                                                       │
 question ──embed──▶ Retriever.search ◀────────────────────────────────────────────────┘
                         │
                         ├─▶ citations.py   (document, section, chunk, page, snippet)
                         └─▶ answer.py      (evidence check → LLM → citation verification)
```

| Module | Role |
|---|---|
| `config.py` | env-driven `Settings` (see `.env.example`) |
| `loaders.py` | PDF (pypdf) and Markdown only; anything else is rejected |
| `parsing.py` | the NovaTech layout: page markers, 3-line page headers, `N.` / `N.N` headings, `(BR-nnn)` tags |
| `chunking.py` | `section` (one chunk per section) or `plain` (RecursiveCharacterTextSplitter over the whole text) |
| `embeddings.py` | `HuggingFaceEmbeddings(all-MiniLM-L6-v2)`; `HashingEmbedder` for offline tests only |
| `store.py` | `ChromaStore` (persistent) and `InMemoryStore` (tests) |
| `ingest.py` | build the index; skipped files are reported and fail the build |
| `retriever.py` | `search(query, top_k, document_id, category)` → dicts in the MCP tool shape |
| `citations.py` | citation objects per CONTRACT.md section 6 |
| `answer.py` | RAG-only grounded Q&A with refusal when evidence is weak (also the evaluation baseline) |

## Commands

```bash
pip install -r requirements.txt
python scripts/build_index.py --dump         # parse the real PDFs; prints sections + warnings (no model)
pytest                                       # offline unit tests
python scripts/build_index.py                # build .chroma/ (downloads MiniLM on first run)
python scripts/search.py "How many international remote work days are allowed?"
pytest -m integration -s                     # real-model smoke test; prints scores to calibrate MIN_SCORE
python scripts/ask.py "What is the VPN requirement?"   # needs OPENROUTER_API_KEY + OPENROUTER_MODEL
```

Ablation (same code, separate collections):
`python scripts/build_index.py --strategy plain --chunk-size 500 --chunk-overlap 50`, then
`python scripts/search.py "..." --strategy plain --chunk-size 500 --chunk-overlap 50`.

Add to `.gitignore`: `.chroma/` and `.env` (the index is rebuilt at deploy time; the key must never be committed).

## Behaviour worth knowing

* **Skipped files fail the build** (exit 1) so a deploy never ships a partial index. `--allow-skip` overrides locally.
* Only files named `POL-nnn*` are indexed; a README in `hr_policies/` is ignored.
* `score` is cosine similarity computed from the stored vectors, independent of Chroma's distance setting.
* `MIN_SCORE` (default 0.30) is a starting point (smoke run: off-topic best <= 0.156, in-scope best >= 0.566; 3 + 6 samples, re-check on the evaluation set). `TOP_K` default is 6. The answer layer refuses below it without calling the LLM.
* `SIMULATION_DATE` is loaded and validated here but only used from Phase 2 (compliance tool).
