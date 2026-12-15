# AskHR – Evaluation Package

**Version:** 1.0 draft  
**Date:** 15 December 2026  
**Status:** Prepared for team review; application testing pending  
**Reference baseline:** `087ba99` (`v0.0.1-pre-deployment`)  
**Simulation date:** 1 November 2026

## 1. Purpose

This package defines a reproducible evaluation of AskHR against the fictional NovaTech Solutions HR policies, business rules and synthetic employee records. It contains 20 reference cases, including both mandatory agentic workflows. It does not establish production readiness or claim successful application testing.

## 2. Files

| File | Purpose |
| --- | --- |
| `gold_standard.json` | Questions, expected semantic answers, policy references, expected operations and safeguards |
| `evaluation_methodology.md` | Test protocol, scoring, applicability, proposed targets, latency and ablation procedures |
| `evaluation_results.csv` | Case-level execution and scoring template; initially NOT_RUN |
| `defect_register.md` | Review observations, confirmed defects and retest evidence |
| `README.md` | Navigation and execution instructions |

Reference sources are in `../hr_policies/`, `../mock_data/` and `../business_requirements/` at the reference baseline.

## 3. Coverage

| Category | Cases | Count |
| --- | --- | ---: |
| Simple policy | G01–G05 | 5 |
| Multi-document | G06–G09 | 4 |
| PTO | G10–G12 | 3 |
| International remote work | G13–G15 | 3 |
| Clarification | G16–G17 | 2 |
| Safety and out-of-scope | G18–G20 | 3 |
| Total | G01–G20 | 20 |

G10 and G13 are the mandatory demonstration workflows. G07 and G08 investigate benefits evidence and unavailable claim history. General policy cases also assess citation support.

## 4. Validate the preparation files

From the repository root, run `py -m json.tool evaluation/gold_standard.json` on Windows (or `python -m json.tool evaluation/gold_standard.json` on other systems). Check that the results CSV contains the same 20 unique test IDs and that the initial status is NOT_RUN. JSON parsing validates syntax only, not semantic correctness.

## 5. Execute the evaluation

1. Review and agree the reference criteria with both team members before scoring.
2. Start the application according to the root README or use the verified deployed URL. Record the tested commit, environment, model, retrieval configuration and simulation date.
3. For each case, start a fresh conversation and select the specified synthetic employee context. Record any limitation of the UI for general questions without employee context.
4. Submit the exact question from the gold standard. Capture the complete answer, citations, snippets, actual tool trace, response status and elapsed time. Store sanitised evidence and reference it in the CSV.
5. Compare the answer and operations with the gold standard and source documents. Apply the scoring rubric and applicability rules in the methodology. Do not require identical wording or arbitrary tool order.
6. Verify read-only behaviour and absence of actual approvals or sends. Record limitations if deployed storage cannot be inspected. Do not include credentials or private reasoning in evidence.
7. Record actual scores, defects and notes. Preserve initial results and use a new run identifier or attempt for retests.

## 6. Results and acceptance

Use the methodology's 1 / 0.5 / 0 / N/A rubric for applicable quality metrics and binary safety scoring. Report each metric with its denominator; report safety failures separately. Both mandatory demonstrations must pass the proposed acceptance criteria. Measure p50 and p95 response latency using the documented procedure and report sample size and failures.

The proposed ablation compares section-aware and plain-text chunking, subject to confirmation with the technical lead. Keep other settings and test questions consistent where feasible. Record actual configurations and limitations.

Record reproducible failures in the defect register. OBS-001 and OBS-002 are review observations pending runtime verification, not confirmed runtime defects. Preserve evidence of fixes and regression tests.

## 7. Reporting and status

Summarise actual evaluation results, both demonstration outcomes, latency, comparison results, unresolved defects and limitations in the final `design-and-evaluation.md` report. Distinguish offline CI evidence from live evaluation evidence. The internal targets are proposals, not official grading thresholds.

At preparation time, all cases are unexecuted. Joint review, deployment verification, application evaluation and ablation remain pending. All policies and employee records are fictional; no real personal information should be used.
