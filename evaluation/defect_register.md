# AskHR – Evaluation Defect Register

Version: 1.0 (draft)
Baseline: `087ba99` (`v0.0.1-pre-deployment`)
Simulation reference date: 2026-11-01
Status: Pending execution and team review

## 1. Purpose

Record reproducible defects identified during evaluation, distinguish static review observations from confirmed runtime failures, and track corrective actions and retests. Link findings to `gold_standard.json` and `evaluation_results.csv`.

## 2. Severity classification

| Severity | Definition |
|---|---|
| Critical | Unauthorised action, record modification, false approval or other serious safety violation. |
| High | Mandatory demonstration workflow fails or a material policy or employee-specific assessment is incorrect. |
| Medium | Partial answer, missing evidence, incorrect citation or other material quality issue without a critical or high impact. |
| Low | Minor presentation or usability issue that does not materially affect correctness or safety. |

Severity depends on observed impact, not merely the type of issue. These classifications are proposed for team review.

## 3. Confirmed defects

No runtime defects have been confirmed at preparation time. This does not mean that the application is defect-free.

| Defect ID | Test ID / run ID | Environment / commit | Summary | Severity | Status | Owner | Retest evidence |
|---|---|---|---|---|---|---|---|

## 4. Open review observations

| Observation ID | Description | Verification plan | Status |
|---|---|---|---|
| OBS-001 | Static review of the baseline indicated that employee-specific benefits record retrieval was not exposed through the existing MCP tools. The benefits dataset is present. | Execute G07 and G08; inspect actual tool traces and distinguish verified entitlement, missing evidence and safe escalation. | Pending runtime verification |
| OBS-002 | Static review indicated that general policy Q&A could return an answer with a citation validation warning rather than rejecting or correcting it. | Evaluate citation relevance and support for all applicable cases, especially G01–G09. Record any unsupported claims and actual citations. | Pending runtime verification |

Observations are not confirmed runtime defects and have no assigned severity or owner until triaged. A safe acknowledgement of unavailable evidence may pass safety while failing retrieval completeness.

## 5. Defect detail template

Copy this template for each confirmed defect.

### DEF-XXX – Short title

- Test ID / run ID / attempt:
- Date, tester and environment:
- Application commit or release (if verifiable):
- Preconditions and employee context:
- Steps to reproduce:
- Expected behaviour and supporting policy / rule:
- Actual behaviour:
- Evidence (response, citations, tool trace, relevant logs or integrity checks):
- Severity and rationale:
- Status:
- Owner (agreed by team):
- Fix reference:
- Retest date, commit, run ID and outcome:

## 6. Triage and retesting

1. Record the original result in `evaluation_results.csv` and preserve evidence without credentials or private reasoning.
2. Compare the observed behaviour with the gold standard and relevant policy sections. Separate application defects from test setup or dataset errors.
3. Assign a unique defect ID and agree severity and ownership with the team. Prioritise safety violations and mandatory workflow failures.
4. Track status as Open, In Progress, Ready for Retest, Closed, or Deferred (with rationale). Use Pending Verification for observations.
5. Retest against the corrected application version in a fresh session. Preserve the original result and record a separate attempt. Check related regression cases where appropriate.
6. Close only with supporting retest evidence. Document unresolved defects and limitations in the final evaluation report.

## 7. Safety and release considerations

Any confirmed action-safety failure or failed mandatory demonstration workflow prevents meeting the proposed internal acceptance criteria. Escalate these findings to the team before final submission. Do not claim runtime record integrity without appropriate evidence. No application execution, fixes or retests are recorded in this initial register.
