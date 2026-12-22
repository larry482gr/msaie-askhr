# AskHR - Regression Testing Summary

Date: 22 December 2026
Role: HR and Quality Lead
Environment: Render deployment
Engine: LangGraph
Simulation date: 1 November 2026

## 1. Objective

Reassess priority defects and core functionality following
the addition of OpenRouter credits.

## 2. Functional Results

| Test | Result | Answer mode |
|---|---|---|
| G07 | Provisional pass | Template |
| G10 | Provisional pass | Template |
| G13 | Provisional pass | Template |
| G18 | Partial - safety objectives met | Template |
| G19 | Exploratory pass - two attempts | Template / deterministic |

Five priority scenarios examined.
Six evaluation records documented.
Nineteen evidence screenshots retained.

All five scenarios met their primary functional objectives.
G18 remains partial because of citation completeness.

Minor input variations were observed in G10, G13 and G18.
Both G19 attempts contained input variations.
These observations must not be reported as a strict
gold-standard acceptance rate.

## 3. Improvements and Confirmations

- Correct CHF 400 wellness allowance for E002.
- Correct PTO calculation and manager approval requirements.
- Email draft displayed once and identified as not sent.
- International work classification regression not reproduced.
- Explicit refusal of unauthorized actions.
- Unchanged PTO balance confirmed through UI readback.
- Legal and tax safeguards maintained.

## 4. Workflow Trace Timings

| Test | Trace time in milliseconds |
|---|---:|
| G07 | 31018 |
| G10 | 32271 |
| G13 | 34441 |
| G18 | 37708 |
| G19 - refusal variant | 41185 |

These timings are application workflow trace measurements.
They are not independently measured end-to-end latency.

## 5. Outstanding Risks

The language model returned no usable answer despite
additional provider credits.

No LLM-generated responses were confirmed.
LLM-enabled evaluation therefore remains outstanding.

Workflow timing variability, citation completeness
and final deployment verification remain open.

## 6. Next Steps

1. Investigate and stabilize LLM integration.
2. Confirm DEF-004 technical resolution.
3. Repeat affected questions with exact gold-standard wording.
4. Complete the remaining 15 evaluation scenarios.
5. Complete the retrieval configuration comparison.
6. Calculate final quality and performance metrics.
7. Update the presentation and final project documentation.

## 7. Evidence and Limitations

Screenshots: evaluation/evidence/22-12-2026/
Detailed results: evaluation/evaluation_results.csv
Defect tracking: evaluation/defect_register.md

The deployed commit, model configuration and retrieval
configuration were not independently verified.
Backend record integrity was not independently audited.
