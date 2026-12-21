# mcp_server/ - the five AskHR tools (Phase 2)

All tools are read-only, return the envelope `{ok, data | error, meta}` and never raise to the caller.

| Tool | Purpose |
|---|---|
| `search_policy_documents` | RAG search over the policies (wraps `rag.Retriever`) |
| `lookup_employee_profile` | the `employees.json` record plus the `benefits.json` record for the year (`benefits`: eligibility and annual wellness allowance, or `null`); spending is not recorded, so no remaining balance exists |
| `check_pto_balance` | the `pto_balances.json` record for a year |
| `check_policy_compliance` | deterministic assessment against BR-001..010, BR-014, BR-018 |
| `draft_hr_email` | template-based draft, never sent |

The package is called `mcp_server` (not `mcp`) because a local `mcp/` package would shadow the official `mcp` SDK.

## Run and call

```bash
python -m mcp_server.server          # stdio server (the app starts this itself)
pytest                               # includes a real stdio round trip (tests/test_mcp_stdio.py)
```

```python
from mcp_server.client import AskHRToolClient
async with AskHRToolClient() as tools:
    env = await tools.call("check_policy_compliance", {
        "employee_id": "E002", "request_type": "international_remote_work",
        "start_date": "2026-11-02", "end_date": "2026-12-13", "destination_country": "Spain"})
    trace = tools.trace   # [{tool, arguments, result, ok, latency_ms}] for the UI (FR-004)
```

The client does not forward `OPENROUTER_API_KEY` to the server.

## Behaviour worth knowing

* `SIMULATION_DATE` (default 2026-11-01) is server configuration. It is not a tool argument. A request is
  `prospective` only if `start_date` is after it.
* `check_policy_compliance` returns `status` of `eligible_subject_to_approval`, `outside_standard_policy` or
  `insufficient_information`. No status says "approved". Missing inputs are listed in `missing` with a
  `clarification` text; nothing is looked up until they are given (BR-014).
* Dates are optional when a duration is given (POL-003 section 5.1; the workflow specification's alternative
  scenarios give only a duration). Without dates the assessment uses the simulation year and `timing` is `null`.
* Unknown employee: `EMPLOYEE_NOT_FOUND`. A year with no record: `UNSUPPORTED_YEAR` (balance tool) or
  `insufficient_information` (compliance tool). Cross-year requests, inconsistent records and a destination equal
  to the employment country are never assessed; they come back as `insufficient_information` with a question.
* `draft_hr_email` takes every figure from the records through the compliance check, never from `details`.
  A PTO shortfall produces a query to HR (POL-001 section 6.4), not a request to the manager. Drafts need dates.
* `required_approvals: ["manager", "hr"]` for international requests is a placeholder from POL-003 section 5.2 until POL-006 exists.
* `tests/test_mcp_contract.py` checks, when the partner's folders are in the repo, that every `BR-nnn` and every
  `POL-nnn section x` the code mentions really exists.
