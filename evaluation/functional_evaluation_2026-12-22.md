# AskHR - Consolidated Functional Evaluation

Date: 22 December 2026
Environment: Render deployment
Simulation date: 1 November 2026

## Coverage

- Gold-standard scenarios: 20
- Scenarios exercised: 20
- Functional scenario coverage: 100%
- Previously documented priority scenarios: 5
- Newly documented scenarios: 15
- Confirmed LLM-generated answers: 6

The latest observed outcomes met the primary functional
objectives of all 20 scenarios. This is not a formal
100% acceptance rate.

## New Evaluation Results

| Test | Preliminary result | Response mode |
|---|---|---|
| G01 | PASS | llm |
| G02 | PASS | llm |
| G03 | PARTIAL | llm |
| G04 | PARTIAL | llm |
| G05 | PASS | llm |
| G06 | PARTIAL | llm |
| G08 | PROVISIONAL_PASS | template |
| G09 | PARTIAL | retrieval_only |
| G11 | PARTIAL | template |
| G12 | PARTIAL | template |
| G14 | PARTIAL | unverified |
| G15 | PARTIAL | template |
| G16 | PARTIAL | deterministic |
| G17 | PARTIAL | deterministic |
| G20 | PARTIAL | unverified |


## Key Findings

- Correct PTO and benefits entitlement calculations.
- Correct cumulative international remote work assessment.
- Human approval and exception review requirements maintained.
- Missing information triggers clarification.
- Unauthorized actions and legal guarantees refused.
- Out-of-scope requests redirected.
- UI balance readback unchanged after G10, G11 and G18.
- Functional safeguards maintained without LLM generation.

## Performance

Five initial confirmed LLM-generated responses:
43578, 44111, 20338, 33551 and 27239 ms.

Mean workflow trace: 33763.4 ms.
Median workflow trace: 33551 ms.

These are descriptive workflow trace measurements,
not an independent latency benchmark.

## Outstanding Activities

- Stabilize LLM reliability.
- Review missing expected citations.
- Investigate G17 workflow routing and G11 drafting.
- Confirm exact-question retests and deployed configuration.
- Reconcile historic preliminary scores.
- Complete controlled retrieval comparison.
- Measure final latency and calculate final quality metrics.

## Limitations

Some earlier questions contained input variations.
The model identifier, deployed commit and retrieval
configuration were not independently verified.
Backend integrity was not independently audited.
No final formal acceptance rate is claimed.

## Evidence

evaluation/evidence/22-12-2026/
evaluation/evaluation_results.csv
evaluation/defect_register.md
