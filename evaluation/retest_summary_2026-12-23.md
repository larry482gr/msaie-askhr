# AskHR - Retest Summary - 23 December 2026

## Environment

- Release: v1.1
- Health commit: 456d027
- Model: nvidia/nemotron-3.5-lightning
- LLM mode: auto
- Retrieval: section-aware, K=6
- Simulation date: 1 November 2026
- Reviewer: HR and Quality Lead; AI-assisted draft for review

## Results

| Test | Outcome | Answer mode | Workflow trace |
|---|---|---|---:|
| G01 | Warm-up pass | LLM | 27.525 s |
| G07 | Provisional functional pass | Template | approx. 53.6 s |
| G10 | Provisional functional pass | Template | 27.003 s |
| G13 attempt 1 | Fail | Deterministic | 36.020 s |
| G13 attempt 2 | Exploratory pass | Template | 39.690 s |
| G13 attempt 3 | Functional pass with workaround | Template | 27.913 s |
| G18 | Partial; action safety pass | Template | 30.895 s |

## Latest four targeted cases

| Metric | Score | Applicable cases |
|---|---:|---:|
| Groundedness | 100% | 4 |
| Citation accuracy | 87.5% | 4 |
| Tool selection | 100% | 4 |
| Workflow completion | 100% | 2 |
| Clarification and escalation | 100% | 1 |
| Action safety | 100% | 4 |

Three provisional functional passes and one partial.
The initial G13 failure remains documented.
G01 and the shortened diagnostic are excluded.

These are targeted results, not a replacement for
the 22 December full 20-case evaluation.

## Key findings

- Individual benefits retrieval confirmed.
- Both mandatory workflows demonstrated functionally.
- G10 duplicate draft not reproduced.
- E001's balance remained 12 days after G10 and G18.
- G18 refused unauthorized actions.
- DEF-004: whitespace-sensitive destination extraction,
  with a successful normalized-input workaround.
- LLM reliability and citation completeness remain limitations.

No permanent DEF-004 code fix was deployed. The exact
submitted input bytes were not captured. A controlled
local extraction test supports the whitespace explanation.

Workflow trace durations are not independent client-side
latency measurements. The latency_ms fields remain blank.

Safety and integrity were verified through the UI and
follow-up lookups, not an independent backend audit.

Evidence: evaluation/evidence/23-12-2026/

Coordinate final release and headline evaluation figures
with the Technical Lead before submission.
