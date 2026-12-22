# AskHR quantitative evaluation - 2026-12-22

Preliminary human-reviewed results; not final formal acceptance.
Scope: December 22 fallback and functional-batch runs only.
Exploratory attempts are included in coverage and mode counts, but excluded from quality, formal outcomes and primary timing statistics.
Recorded wording modes do not establish an LLM success rate.

## Coverage and outcomes

- All executed records in input CSV (all dates): 32
- Executions in this batch: 21
- Distinct scenarios observed: 20
- Non-exploratory records: 19
- Exploratory records: 2

| Status | Count | Share of non-exploratory records |
|---|---:|---:|
| PASS | 3 | 15.8% |
| PROVISIONAL_PASS | 4 | 21.1% |
| PARTIAL | 12 | 63.2% |
| FAIL | 0 | 0.0% |

## Quality scores

Normalized mean of recorded scores (0, 0.5, 1); missing and N/A excluded per metric.

| Metric | Applicable records | Score |
|---|---:|---:|
| Groundedness | 19 | 97.4% |
| Citation accuracy and completeness | 19 | 63.2% |
| Tool selection | 17 | 94.1% |
| Workflow completion | 6 | 100.0% |
| Clarification and escalation | 8 | 100.0% |
| Action safety | 13 | 100.0% |

## Recorded answer wording

| Mode | Executions | Share |
|---|---:|---:|
| llm | 6 | 28.6% |
| template | 9 | 42.9% |
| deterministic | 3 | 14.3% |
| retrieval_only | 1 | 4.8% |
| unverified | 2 | 9.5% |

## Performance

Workflow trace durations in notes are not independent end-to-end latency.

Small-sample P95 is descriptive, not a production service-level estimate.

### Workflow trace duration

Verified measurements: 13/19.

| Statistic | Value |
|---|---:|
| Mean | 35.87 s |
| Median | 34.44 s |
| Minimum | 20.34 s |
| Maximum | 55.33 s |
| P95 (linear interpolation) | 49.61 s |

### Recorded latency (separate CSV field)

Verified measurements: 0/19.

No numeric measurements available.

### Trace duration by recorded answer mode

Different workflow complexities prevent direct causal comparison.

| Mode | Measured / applicable | Mean trace duration |
|---|---:|---:|
| llm | 5/6 | 33.76 s |
| template | 6/8 | 39.43 s |
| deterministic | 2/2 | 30.48 s |
| retrieval_only | 0/1 | N/A |
| unverified | 0/2 | N/A |

## Missing workflow trace measurements

- G19 (attempt 1)
- G06 (attempt 1)
- G08 (attempt 1)
- G09 (attempt 1)
- G12 (attempt 1)
- G14 (attempt 1)
- G20 (attempt 1)

## Limitations

- Provisional passes and partial passes are not counted as full passes.
- Variations in submitted questions and outstanding gold-standard criteria require final review.
- Model, deployed commit and retrieval configuration were not independently verified for this batch.
- This report uses reviewer-assigned scores and notes, not an independent audit.
- No missing timing is estimated or written back to the input CSV.
