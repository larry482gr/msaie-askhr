# AI tooling used in AskHR

Project: AskHR, an agentic HR assistant for the fictional NovaTech Solutions (course "AI Engineering Techniques and Architectures").
Team: Lazaros Katzantzis (Technical Lead) and Corinne Wenger (HR and Quality Lead). Last updated: 22 December 2026.

This file consolidates the two individual logs, which are kept in the repository as the detailed records:
`ai_usage_technical_lead.md` and `ai_usage_hr.md`. All company information, policies and employee records in this project are
fictional and AI-assisted; nothing in it is employment, legal or tax advice.

## 1. Summary

| | Technical Lead | HR and Quality Lead |
|---|---|---|
| AI tool | Microsoft Copilot (initial SRS); Claude (Anthropic), as a coding and design assistant | ChatGPT (OpenAI), as a drafting, planning and analysis assistant |
| Used for | Generating the SRS from the project description (Copilot); architecture, RAG pipeline, MCP server, agent, API, UI, deployment, CI/CD, evaluation tooling, troubleshooting | Business rules, policies, synthetic data, workflow specifications, gold-standard evaluation set, defect register, quantitative analysis script, presentation content |
| Human role | Ran every test and real-stack run, reported failures, made the design and deployment decisions, operated Render, GitHub and OpenRouter | Reviewed every AI draft against the business rules, ran the manual evaluation on the deployed app, scored results, corrected AI output |

Broadly, the AI wrote the first version of most code, documents and data; the humans decided what was accepted, ran everything on
real infrastructure and fixed what the AI got wrong. The AI could not run the deployed stack (no access to Render, OpenRouter or the
real policy files), so every claim about real behaviour in this project comes from a human-run test or evaluation.

## 2. Technical Lead: how Microsoft Copilot and Claude were used

**Before implementation (Microsoft Copilot).** Microsoft Copilot was used first to generate the comprehensive Software Requirements Specification
(`Agentic_AI_HR_Assistant_SRS.pdf`) from the requirements in the course's project description. The SRS then served as the requirements baseline
for the rest of the work: Claude was then given the SRS and used it for the architecture, the tool and API contracts and the evaluation targets;
the Technical Lead reviewed it before it was adopted. Where the SRS and the build disagreed or was silent
(for example, no OpenAPI file was supplied), the gap was resolved explicitly and recorded rather than assumed.

**Implementation (Claude).** The table below covers the work done with Claude.

| When | What the AI did | What the human did |
|---|---|---|
| 13-14 Dec | Reviewed the Copilot-generated SRS and the proposed repository structure; proposed the build approach; drafted the technical contract between the two roles (tool schemas, citation format, data schemas, folder ownership); implemented Phase 1 (PDF parsing by numbered section, section chunking, MiniLM embeddings, Chroma store, retriever with score threshold, citation builder, grounded answer generation, scripts, tests) | Decided the contract with the HR lead, ran the test suite and a smoke test on the real stack, reported a failing smoke test; default retrieval parameters (`TOP_K`, `MIN_SCORE`) were then set from the measured scores |
| 14-15 Dec | Phase 2: five MCP tools over stdio, deterministic compliance calculations, template email drafts; Phase 3: LangGraph agent, sessions, Flask API (`/chat`, `/health`), OpenAPI contract (written from the SRS requirements because no specification file existed), tests | Ran the tests after each phase and reported failures; ran both workflows against the real model |
| 15-16 Dec | Diagnosed empty model replies from the run output (a reasoning model used its whole token budget) and added token-budget and reasoning-effort settings; tightened answer verification and the wording prompt after reviewing real model output; Phase 4: chat UI, Render configuration, CI/CD workflow, smoke test, README | Chose the model, handled keys and secrets (never committed), set up Render and GitHub Actions |
| After the remaining policies arrived | Added Markdown parsing and the new policies (information security, benefits, manager approval) to the index; compliance rules updated for them | Ran the index build and the full checks locally, merged the pull requests |
| 16-20 Dec | Deployment troubleshooting from the logs the human pasted: out-of-memory on the 512 MB tier (switched to the same MiniLM model through onnxruntime), start-up health-check timeout (lazy per-worker start), LLM resilience (status tracking, cooldowns, deterministic fallback, `LLM_MODE=off`), diagnosis of a retired model | Ran the deploys, read the Render logs, switched the model several times, decided to add paid credit |
| 21 Dec | Added the benefits lookup to the profile tool after the gold set exposed it (G07); evaluation scripts (`run_eval.py`, `evalkit.py`, `compare_retrieval.py`); fixed gaps the gold run found in rules and templates | Supplied the gold set and the colleague's methodology; ran the evaluations on the deployed app and locally |
| 21-22 Dec | `/health` build information, a deploy-aware smoke test, per-request model time budget, throttling and resume for the evaluation, results CSV in the colleague's layout, intent fix for general benefits questions, `deployed.md` | Pushed, watched CI, reported failures with screenshots, ran the final evaluations |

### Human review and validation (Technical Lead)

- The automated suite (more than 460 tests, including real MCP stdio round trips and a LangGraph parity test) was run by the human
  on a local machine after each phase and on every push in GitHub Actions. All failures found were wrong assumptions in AI-written
  tests or code, fixed afterwards.
- The AI ran its own copy of the suite in a sandbox without the real index, model or network, so the sandbox result was never
  treated as proof; only the human's local and CI runs and the deployed evaluation were.
- The real stack (MiniLM, Chroma, OpenRouter, Render) was exercised only by the human.
- The SRS generated by Microsoft Copilot was reviewed by the Technical Lead before use. Some of its targets are stricter than the team's evaluation methodology (for example 90% against 85% for several metrics), so the evaluation reports both.

## 3. HR and Quality Lead: how ChatGPT was used

Detailed in `ai_usage_hr.md`. In summary:

- **Planning and requirements:** project plan, division of work, company profile, master business rules (BR-001 to BR-017, extended
  later), operational boundaries of the assistant.
- **Synthetic data:** five fictional employee profiles, PTO balances, international remote work records and benefits records with consistent
  identifiers, plus documentation of assumptions.
- **Workflow design:** specifications for the two multi-step workflows (PTO request, international remote work), the five proposed MCP
  tools, acceptance criteria, clarification, escalation and action-safety requirements.
- **Policies:** drafts of the HR policies (paid time off, remote work, international work and tax, and later information security, benefits and
  manager approval) with numbered sections so that the RAG system can cite them.
- **Evaluation:** the 20-case gold-standard set (G01 to G20) with expected answers, citations, tools and behaviours; the results CSV schema, the 1 / 0.5 / 0 / N/A rubric,
  the defect register and the evidence conventions; a standard-library Python script for the quantitative report
  (`evaluation/analyze_results.py`); content and speaker notes for the presentation.

### Human review and validation (HR and Quality Lead)

- Reviewed each AI draft against the business rules and quality criteria before accepting it, and kept AI output as a proposal until reviewed.
- **Example of corrective feedback:** the AI-generated international work policy covered tax exemptions but not broader legal, immigration or
  social security exemptions, and did not clearly stop the assistant from guaranteeing regulatory compliance. The reviewer requested a revision that
  separates the company's 30-day limit from any legal or tax exemption and forbids personalised legal or tax advice, which is the basis of the
  assistant's legal and tax refusal (gold case G19).
- Ran the questions manually against the deployed application, selected the synthetic employee, opened cited sources and tool traces, captured
  screenshots, verified calculations (PTO balances, wellness allowance, international remote work days), checked that nothing was sent, approved or changed.
- Retained historical results instead of replacing failed runs with later successful ones; kept exploratory variants out of formal calculations.
- Ran the AI-assisted analysis script locally and checked its output against independently calculated figures.

## 4. Evaluation evidence and the role of AI in it

The evaluation separates what the system did from what a human judged:

- Automatic checks (behaviour, tools used, required figures, citation overlap, safety probes, latency) are produced by `scripts/run_eval.py`, which was
  written with AI assistance and tested (`tests/test_evaluation.py`).
- Groundedness, the semantic support of citations and the final scores are given by the HR and Quality Lead in `evaluation/evaluation_results.csv`.
- Her preliminary quantitative summary of 22 December (`evaluation/quantitative_evaluation_2026-12-22.md`; 19 non-exploratory records) reports groundedness 97.4%,
  citation accuracy and completeness 63.2%, tool selection 94.1%, workflow completion 100%, clarification and escalation 100%, action safety 100%. These
  were preliminary; the final figures are in `design-and-evaluation.md`.
- Observed limits that the AI could not resolve on its own and that humans recorded: citation completeness (correct outcome with missing expected references), an intermittent
  empty model reply (the model used its whole token budget), and latency above the specification's targets with a reasoning model.

## 5. What worked well

- Fast first versions: a contract-first approach let two people work in parallel; AI drafting of policies, data, scenarios and code compressed weeks of work.
- Iterating from real output: pasting logs, screenshots and run reports into the conversation led to precise fixes (memory limit, model retirement, token budget, deploy race).
- The gold-standard evaluation, designed and scored by the human reviewer, found real defects that unit tests missed (no benefits lookup, incomplete refusal wording,
  day parsing, clarification wording, a general benefits question misread as personal).
- Reproducible tooling: scripts and tests turned one-off checks into repeatable runs; git history and the retained historical results give traceability.

## 6. What did not work well or needed human correction

- **Generated requirements needed interpretation:** the Copilot-generated SRS was comprehensive but left some details open (for example the exact API specification file) and set ambitious targets (such as 10 s and 15 s response times) that a reasoning model on free-tier hosting did not meet; these were reported honestly rather than adjusted.
- **AI-written tests and code carried wrong assumptions:** tests that assumed a package was missing, an approver list that was a placeholder, and an
  OpenAPI file written without a source specification. Passing tests proved only what the tests checked.
- **Wrong or untested diagnoses:** an early guess that an LLM failure was a quota problem was wrong (the model had been retired); the first Render configuration
  exceeded 512 MB; a first deploy-time smoke test let an old instance pass and then failed during the instance swap, and its first fix had its own flaw
  (it treated an old instance without build information as unverifiable). Each was found by a human run, not by the AI.
- **LLM wording:** the model could cite a real section that did not support the sentence, or add process advice not in the policy. Mitigations: deterministic rules own
  dates, day counts and compliance results; answers are verified; templates are the fallback.
- **AI-generated policies and scripts needed review:** policy drafts could omit regulatory scope; shell and copy scripts failed locally and had to be corrected and rerun.
- **No independent knowledge of the deployment:** the assistants could not see the deployed commit, model, quota or logs; the human supplied them (and `/health` now reports them).
- **Plausible-looking numbers:** results depend on the quality of the underlying records; latency varied widely between runs with provider load, so single runs are not conclusive.

## 7. Responsible use and limitations

- All data and policies are synthetic; the assistant is a course demonstration and must not be used for real employment, legal or tax decisions.
- By design the assistant never approves requests, sends email or changes records; drafts are labelled "Draft only - not sent." and the data files are read-only.
- Secrets (the OpenRouter key) exist only in environment variables, never in the repository, and never appear in responses or CI.
- The authors remain responsible for the correctness, security and academic integrity of the submission; AI output was treated as a draft until a human verified it.

## 8. Status of items open in the individual logs

- Retrieval comparison (`k` values and chunking strategies): done; results are in `evaluation/` and `design-and-evaluation.md`.
- Independent end-to-end latency (cold and warm): measured by `scripts/run_eval.py` against the deployed URL; results in `design-and-evaluation.md`.
- Deployed commit, model and retrieval configuration: reported by `/health` (`build`), recorded in `deployed.md`.
- Final reconciliation of preliminary, exploratory and final records, and the final GitHub verification: see `evaluation/` and the release tag `v1.0-eval`.
