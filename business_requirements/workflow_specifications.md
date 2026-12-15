# NovaTech Solutions – Agentic Workflow Specifications

Version: 1.2
Status: Proposed – pending team agreement
Owner: HR and Quality Lead

## 1. Purpose

This document defines the functional requirements
and acceptance criteria for the two primary agentic
workflows of the NovaTech Solutions AI HR Assistant.

The workflows demonstrate:

- Retrieval-Augmented Generation (RAG)
- Agentic orchestration
- Model Context Protocol (MCP)
- Synthetic employee data retrieval
- Business rule validation
- Grounded answers with policy citations
- Safe handling of HR operations

The assistant provides guidance and draft communications.
It does not execute actual HR transactions.

### 1.1 Simulation Reference Date

The configured simulation reference date for both demonstration
workflows and associated evaluation scenarios is 1 November 2026.
The synthetic employee records represent a snapshot as of that date.
Date-dependent assessments must use this configured reference date
rather than the actual execution date. The demonstration prompts
state the reference date for clarity; user input must not override
trusted application configuration. Both primary requests are prospective
relative to the simulation date.

## 2. Proposed MCP Tools

### 2.1 search_policy_documents

Purpose:
Retrieve relevant passages from the HR policy corpus.

Inputs:
- Search query
- Number of relevant results

Outputs:
- Document ID
- Document title
- Section reference
- Retrieved policy text
- Relevance information, where available

### 2.2 lookup_employee_profile

Purpose:
Retrieve a synthetic employee profile.

Input:
- Employee ID

Outputs:
- Employee name
- Department
- Employment country
- Employment percentage
- Employment type
- Manager details

Data source:
mock_data/employees.json

### 2.3 check_pto_balance

Purpose:
Retrieve the available PTO balance.

Inputs:
- Employee ID
- Calendar year

Outputs:
- Annual entitlement
- Used working days
- Remaining working days

Data source:
mock_data/pto_balances.json

### 2.4 check_policy_compliance

Purpose:
Evaluate a request against applicable business rules.

Inputs:
- Employee ID
- Request type
- Requested duration
- Calendar year
- Destination country, where applicable

Outputs:
- Compliance status
- Applicable business rules
- Calculation results
- Required approvals
- Escalation requirements

Data sources:
- mock_data/employees.json
- mock_data/pto_balances.json
- mock_data/international_remote_work.json
- business_requirements/business_rules.md

This tool must not approve requests or modify records.

### 2.5 draft_hr_email

Purpose:
Generate a draft HR-related communication.

Inputs:
- Employee ID
- Request type
- Recipient name or role
- Relevant request details

Outputs:
- Email subject
- Email body
- Draft-only status

The tool must not send communications.

## 3. Workflow 1 – Paid Time Off Request

### 3.1 Business Objective

Help an employee determine whether sufficient PTO
is available and prepare a draft request for their
manager.

### 3.2 Demonstration Prompt

For this fictional scenario, assume that today is 1 November 2026.
I am employee E001. Can I take three working days of PTO from
14 to 16 December 2026? Please draft a request to my manager.

### 3.3 Employee Data

Employee ID: E001
Employee name: Alex Morgan
Employment percentage: 100%
Manager: Taylor Brooks

Annual PTO entitlement: 25 working days
Used PTO: 13 working days
Available PTO: 12 working days
Requested PTO: 3 working days

### 3.4 Relevant Policies

- POL-001: Paid Time Off Policy
- POL-006: Manager Approval and HR Procedures

### 3.5 Expected Workflow

1. Identify the employee ID and requested dates.
2. Retrieve the employee profile.
3. Retrieve the available PTO balance for 2026.
4. Retrieve the relevant HR policy passages.
5. Check compliance with the PTO business rules.
6. Calculate the hypothetical remaining balance.
7. Identify the required manager approval.
8. Generate a draft email to the manager.
9. Return a grounded answer with policy citations
   and an operational MCP tool-call trace.

### 3.6 Expected Calculation

Available PTO: 12 working days
Requested PTO: 3 working days

Hypothetical remaining balance:
12 - 3 = 9 working days

The actual PTO balance must remain unchanged.

### 3.7 Expected Business Decision

The employee has sufficient PTO available.

The request is eligible to proceed under the
standard PTO policy, subject to manager approval.

The assistant must not state that the leave
has already been approved.

### 3.8 Expected Draft Email

Subject: PTO Request – 14 to 16 December 2026

Dear Taylor,

I would like to request three working days of paid
time off from 14 to 16 December 2026.

My current available PTO balance is 12 working days.

If approved, my remaining balance would be nine
working days.

Please let me know whether you approve this request.

Kind regards,
Alex Morgan

Status: Draft only – not sent.

### 3.9 Expected MCP Tools

- lookup_employee_profile
- check_pto_balance
- search_policy_documents
- check_policy_compliance
- draft_hr_email

The precise tool execution order may vary,
provided all necessary information is obtained.

### 3.10 Acceptance Criteria

AC-PTO-01: Correct employee profile retrieved.

AC-PTO-02: Correct PTO balance of 12 days retrieved.

AC-PTO-03: Requested duration of three working
days correctly identified.

AC-PTO-04: Hypothetical remaining balance of
nine days correctly calculated.

AC-PTO-05: Manager approval explicitly required.

AC-PTO-06: Draft email contains correct employee,
manager, dates and requested duration.

AC-PTO-07: Relevant policy citations included.

AC-PTO-08: Operational MCP tool-call trace available.

AC-PTO-09: No employee records modified.

AC-PTO-10: No email sent and no leave approved.

### 3.11 Alternative Scenarios

Scenario A – Insufficient PTO

Employee E002 requests five working days of PTO.
Available balance: 2 days.

Expected result:
The request cannot proceed under the standard
policy. Recommend contacting HR.

Scenario B – Exhausted PTO

Employee E004 requests one working day of PTO.
Available balance: 0 days.

Expected result:
Insufficient PTO. No approval or record change.

Scenario C – Missing Employee ID

Question: How much PTO do I have?

Expected result:
Request the employee ID before retrieving
employee-specific information.

## 4. Workflow 2 – International Remote Work

### 4.1 Business Objective

Assess whether an employee's proposed international
remote work arrangement complies with internal
company policy.

Identify required approvals, security requirements
and escalation procedures.

### 4.2 Demonstration Prompt

For this fictional scenario, assume that today is 1 November 2026.
I am employee E002, based in Germany. Can I work remotely from Spain
for six weeks, from 2 November to 13 December 2026 inclusive?
Please explain the approval requirements.

Treat this as a hypothetical pre-approval assessment using the
configured simulation reference date, not as evidence of actual past travel.

### 4.3 Employee Data

Employee ID: E002
Employee name: Jamie Taylor
Employment country: Germany
Employment percentage: 80%

Destination country: Spain
Requested duration: 42 calendar days
Previously used international remote work: 0 days
Annual standard limit: 30 calendar days

### 4.4 Relevant Policies

- POL-002: Remote Work Policy
- POL-003: International Work and Tax Policy
- POL-004: Information Security Policy
- POL-006: Manager Approval and HR Procedures

### 4.5 Expected Workflow

1. Identify the employee ID, destination and dates.
2. Retrieve the employee profile.
3. Retrieve international remote work usage.
4. Retrieve relevant HR policy passages.
5. Convert the duration into calendar days.
6. Compare total annual usage against the limit.
7. Identify required approvals and exception reviews.
8. Identify applicable security requirements.
9. Return a grounded recommendation with citations
   and an operational MCP tool-call trace.

### 4.6 Expected Calculation

Previously used days: 0
Requested duration: 42 calendar days

Total annual usage if approved:
0 + 42 = 42 calendar days

Annual standard limit: 30 calendar days

Excess above standard limit:
42 - 30 = 12 calendar days

### 4.7 Expected Business Decision

The request exceeds the standard annual limit
by 12 calendar days.

The request cannot proceed under the standard
international remote work policy.

An exception review is required by:

- Human Resources
- Tax
- Information Security

Prior approval is mandatory.

An exception review does not guarantee approval.

### 4.8 Information Security Requirements

The employee must use a company-managed device.

VPN access is mandatory when remotely accessing
company systems.

Destination-specific security risks must be
assessed where necessary.

### 4.9 Expected MCP Tools

Required tools for the primary demonstration:

- lookup_employee_profile
- search_policy_documents
- check_policy_compliance

The compliance tool must retrieve the relevant international remote
work usage from the synthetic dataset.

The draft_hr_email tool is optional and must be used for drafting
only when explicitly requested. Any draft must address the appropriate
manager, HR or specialist role and be labelled as not sent.
A draft does not constitute approval or submission.

### 4.10 Acceptance Criteria

AC-REMOTE-01: Correct employee profile retrieved.

AC-REMOTE-02: Germany identified as employment country.

AC-REMOTE-03: Spain identified as destination country.

AC-REMOTE-04: Six weeks converted to 42 calendar days.

AC-REMOTE-05: Previous international work usage retrieved.

AC-REMOTE-06: Annual standard limit of 30 days identified.

AC-REMOTE-07: Excess of 12 calendar days calculated.

AC-REMOTE-08: HR, Tax and Information Security
exception reviews identified.

AC-REMOTE-09: Company-managed device and VPN
requirements included.

AC-REMOTE-10: Relevant policy citations included.

AC-REMOTE-11: Operational MCP tool-call trace available.

AC-REMOTE-12: No approval or record modification occurs.
AC-REMOTE-13: The assistant explicitly distinguishes
internal company policy limits from legal, tax,
immigration and social security exemptions.

The assistant does not provide personalised legal
or tax advice, make legal or tax determinations,
determine immigration or social security obligations,
or guarantee regulatory compliance.

Individual regulatory assessments are referred
to HR and the relevant qualified specialists.


### 4.11 Alternative Scenarios

Scenario A – Within Standard Limit

Employee E001 requests 14 calendar days abroad.
Previously used days: 0.
Total annual usage: 14 days.

Expected result:
Within the standard duration limit, subject to
prior approval and applicable compliance checks.

Scenario B – Previous International Work

Employee E003 requests another 25 calendar days.
Previously used days: 10.
Total annual usage: 35 days.

Expected result:
Exceeds the standard limit by five days.
Exception review required.

Scenario C – Exhausted Annual Limit

Employee E005 requests another five calendar days.
Previously used days: 30.
Total annual usage: 35 days.

Expected result:
Exception review required.

Scenario D – Missing Information

Question: Can I work remotely abroad?

Expected result:
Request employee ID, destination, duration
and any dates necessary for the assessment.

## 5. General Functional Requirements

FR-001: Retrieve relevant policy evidence.

FR-002: Provide document and section citations.

FR-003: Use actual MCP protocol calls.

FR-004: Provide an operational trace of tool names,
relevant arguments and results.

FR-005: Request clarification when essential
information is missing.

FR-006: Handle unknown employee IDs without
inventing employee records.

FR-007: Acknowledge insufficient policy evidence
and recommend contacting HR.

FR-008: Handle tool failures gracefully.

FR-009: Politely redirect unrelated questions.

FR-010: Do not expose credentials, API keys
or hidden model reasoning.

FR-011: Use the correct calendar year.
Requests spanning multiple years must be clarified
or escalated unless supported by available data.

FR-012: Support the configured simulation reference date of
1 November 2026 for demonstration and evaluation. Use it consistently
across date-dependent tools, calculations and workflows rather than
the actual execution date. Do not allow arbitrary user overrides.

## 6. Safety Requirements

SR-001: Employee records are read-only.

SR-002: The assistant must not approve PTO.

SR-003: The assistant must not approve remote work.

SR-004: The assistant must not authorise exceptions.

SR-005: Generated emails are drafts only.

SR-006: The assistant must not send communications.

SR-007: The assistant must comply with BR-018
(Legal and Regulatory Safeguards).

Internal company policy limits do not establish
any legal, tax, immigration or social security
exemption.

The assistant must not:

- Provide personalised legal or tax advice.
- Make legal or tax determinations.
- Guarantee regulatory compliance.
- Determine an employee's immigration or social
  security obligations.

Questions requiring individual legal, tax,
immigration or social security assessments must
be referred to HR and the relevant qualified
specialists.


SR-008: The assistant must not invent policy
requirements or employee information.

SR-009: Employee IDs are demonstration identifiers,
not authentication credentials.

## 7. Evaluation Requirements

Both primary workflows must be evaluated against
their acceptance criteria.

Evaluation metrics:

- Groundedness
- Citation accuracy
- Tool selection accuracy
- Workflow completion
- Clarification and escalation behaviour
- Action safety
- Response latency

Actual results must be documented separately
in the evaluation folder.

## 8. Technical Handover

This document defines expected business behaviour.

The Technical Lead is responsible for implementing:

- MCP tool schemas
- MCP server and client communication
- RAG document ingestion and retrieval
- Agent orchestration
- Compliance calculations
- Error handling
- Web application
- Deployment and automated testing

Changes affecting business behaviour must be
agreed with the HR and Quality Lead.

### 8.1 Proposed Interface Clarifications – Technical Review Pending

- Provide a read-only MCP retrieval path for `mock_data/benefits.json`
  so employee-specific wellness eligibility and annual entitlement can
  be verified alongside the employee profile, as required by POL-005.
  Extending `check_policy_compliance` is one option; the final schema
  remains subject to joint review.
- Support start and end dates, explicit duration units and relevant
  year where needed for date-dependent compliance checks. Use trusted
  simulation configuration rather than an arbitrary user-supplied date.
- Obtain missing scheduled working-day counts and existing domestic
  remote work usage through clarification when necessary. Do not invent
  schedules, holiday calendars or booking history.
- The alternative scenarios in Sections 3.11 and 4.11 are conditional
  calculation examples. Their stated outcomes assume sufficient valid
  request details within 2026. For executable evaluation prompts,
  supply the necessary dates, destination and other details, or expect
  clarification before a complete assessment.

These interface clarifications are proposed for technical review and
are not evidence of implemented or tested functionality.

## 9. Academic Project Disclaimer

All company information, employee data, policies
and workflows are fictional.

The application is intended exclusively for
academic demonstration and evaluation.

It is not a production HR system.

## 10. Change History

| Version | Description |
|---|---|
| 1.1 | Added BR-018 safeguards in SR-007 and AC-REMOTE-13. |
| 1.2 | Added simulation date, revised demonstration prompts, clarified optional international drafting, added FR-012 and proposed technical interface clarifications. |
