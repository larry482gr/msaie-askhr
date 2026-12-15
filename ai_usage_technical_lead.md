# AI Usage Log – Technical Lead

> Draft prepared for the Technical Lead to review, correct and complete. It is meant to be consolidated with
> `ai_usage_hr.md` into the project-level `ai-tooling.md`. Items marked CONFIRM need the Technical Lead's own input.

## 1. Project information

Project: AskHR – AI-Powered HR Assistant. Course: AI Engineering Techniques and Architectures.
Role: Technical Lead (Person A). Fictional company: NovaTech Solutions. Submission deadline: 23 December 2026.
AI tool: Claude (Anthropic), used as a coding assistant. CONFIRM: model names and any other AI tools used.

## 2. Daily AI usage record

### 13–14 December 2026
- Reviewed the SRS and the proposed directory structure and proposed the build approach (RAG, MCP, agent, API, UI, deployment).
- Drafted the technical contract between the two roles (`CONTRACT.md`): tool schemas, citation format, data schemas, folder ownership.
- Implemented Phase 1 (RAG): PDF parsing by numbered section, section chunking, MiniLM embeddings, Chroma store, retriever with category filters and score threshold, citation builder, grounded answer generation, scripts and tests.
- Investigated a smoke-test failure with the Technical Lead's measured scores and set the default retrieval parameters (TOP_K, MIN_SCORE) from those measurements.

### 14–15 December 2026
- Implemented Phase 2: five MCP tools over stdio, deterministic compliance calculations, template-based email drafts, tests.
- Implemented Phase 3: LangGraph agent, session handling, Flask API (`/chat`, `/health`), OpenAPI contract written by the assistant from SRS FR-46 to FR-50 because no specification file was supplied, tests.
- Diagnosed live LLM problems from the Technical Lead's run output (empty responses caused by a reasoning model using the token budget) and added configuration for token budget and reasoning effort.
- Tightened the answer verification and the wording prompt after reviewing real model output (citations on tool-derived facts, internal status labels, invented process advice).
- Implemented Phase 4: chat UI, deployment configuration (Render), CI/CD workflow, smoke test, `.gitignore`, README and deployment record.

## 3. Human review and validation

- The Technical Lead ran the automated test suite on their own machine after each phase and reported failures; all failures found so far were incorrect assumptions in AI-written tests, corrected afterwards.
- The Technical Lead ran the real stack (MiniLM, Chroma, OpenRouter) for both workflows and the policy question and reported the output; the AI did not run these itself.
- CONFIRM: which generated code and documents the Technical Lead read line by line, and which parts were validated only by running tests.

## 4. Limitations and risks of AI-generated content

- Generated code can contain wrong assumptions; passing tests prove only what the tests check. Examples found here: tests that assumed a package was missing, and an approver list that is a placeholder until the manager approval policy exists.
- LLM-written answer wording can cite a real section that does not support the sentence. Mitigations: verification checks, template fallback, and evaluation of citation accuracy by the HR and Quality Lead.
- The RAG quality and the guardrails are not yet established by evaluation; see `evaluation/`.
- The assistant must not be used for real employment, legal or tax decisions. All data is synthetic.

## 5. Outstanding actions

- Deploy to Render and record the URL in `deployed.md`.
- Re-check retrieval thresholds on the evaluation dataset.
- Confirm the approver roles for in-limit international requests once POL-006 exists.
- Complete this log and hand it over for consolidation into `ai-tooling.md`.
