# NovaTech Solutions – Cross-Document Consistency Review

**Project:** AskHR – AI-Powered HR Assistant  
**Version:** 2.0  
**Review Date:** 15 December 2026  
**Owner:** HR and Quality Lead  
**Status:** Final documentation baseline review – joint approval and technical validation pending

## 1. Purpose

This document records the cross-document consistency
review conducted for the NovaTech Solutions AI HR
Assistant.

The objectives of the review are to:

- Ensure consistency between business requirements,
  HR policies and synthetic employee data.
- Verify expected employee entitlement calculations.
- Establish traceability between business rules,
  agentic workflows and acceptance criteria.
- Identify documentation inconsistencies and
  implementation risks.
- Document corrective actions and design decisions.
- Establish a reliable foundation for technical
  implementation and system evaluation.
- Demonstrate human oversight of AI-generated
  project deliverables.

## 2. Review Scope

### 2.1 Business Requirements

- business_requirements/company_profile.md
- business_requirements/business_rules.md
- business_requirements/workflow_specifications.md
- business_requirements/ai_usage_hr.md

### 2.2 Synthetic Employee Data

- mock_data/employees.json
- mock_data/pto_balances.json
- mock_data/international_remote_work.json
- mock_data/benefits.json
- mock_data/README.md

### 2.3 HR Policy Documents

| Policy | Title | Status |
|---|---|---|
| POL-001 | Paid Time Off Policy | Reviewed |
| POL-002 | Remote Work Policy | Reviewed |
| POL-003 | International Work and Tax Policy | Revised and reviewed |
| POL-004 | Information Security Policy | Completed; HR Lead confirmed |
| POL-005 | Employee Benefits Policy | Completed; HR Lead confirmed |
| POL-006 | Manager Approval and HR Procedures | Completed; HR Lead confirmed |

### 2.3.1 Corpus size and formats

The corpus contains six policies in PDF and Markdown. PDF page counts are 6, 6 and 5 respectively. The following Markdown estimates use whitespace-separated words divided by 400, rounded up per document. This is a planning estimate, not an official conversion standard or a rendered page count.

| Policy | Words | Estimated pages |
|---|---:|---:|
| POL-004 | 2249 | 6 |
| POL-005 | 1584 | 4 |
| POL-006 | 3097 | 8 |

The estimated corpus size is within the assignment target of 30–120 pages; the six documents meet the 5–20 document target. The estimate uses uploaded copies before the minor POL-005 wording correction. No duplicate PDF conversions are included in the corpus.

### 2.4 Agentic Workflows

- Workflow 1: Paid Time Off Request.
- Workflow 2: International Remote Work Request.

### 2.5 Scope Limitations

This review assesses documentation and proposed
functional requirements.

It does not establish that the application,
RAG pipeline, MCP tools, safety guardrails or
deployment have been successfully implemented.

The review uses available document versions,
manual calculations and HR Lead confirmations.

The uploaded policy and requirements versions were reviewed; subsequent POL-005 wording and workflow v1.2 corrections were confirmed by the HR Lead. Repository copies still require handover verification. The AI usage log update remains pending.

## 3. Review Methodology

The following review activities were undertaken:

1. Review individual HR policies against the
   established master business rules.
2. Compare synthetic employee data with the
   applicable entitlement rules.
3. Review the expected outcomes of both agentic
   workflows.
4. Identify inconsistencies and missing requirements.
5. Assess potential safety and implementation risks.
6. Propose corrective actions.
7. Review and select appropriate design solutions.
8. Document outstanding dependencies and limitations.
9. Establish requirements for subsequent system
   testing and evaluation.

AI assistance was used to support the review.

AI-generated findings and recommendations were
subject to human review and corrective feedback.

## 4. Company and Policy Consistency

The project uses NovaTech Solutions as a fictional
technology consulting company.

The defined organisational assumptions include:

- Headquarters in Basel, Switzerland.
- An additional office in Munich, Germany.
- Approximately 250 employees.
- Full-time and part-time employment arrangements.
- Hybrid working arrangements.
- English as the company language.
- Human Resources as the HR policy owner.
- Fictional policies effective from 1 January 2026.

The synthetic dataset contains five representative
employees rather than the entire fictional workforce.

The distinction between the fictional company size
and the demonstration dataset is intentional.

The assistant provides HR guidance and draft
communications only.

It does not possess actual HR decision-making
authority.

## 5. Business Rule Traceability

The master business rules constitute the central
reference for the HR policy and compliance design.

The following matrix identifies the expected
relationships between the 18 business rules and
their supporting documents.

| Rule | Requirement | Supporting Evidence | Review Status |
|---|---|---|---|
| BR-001 | Annual PTO entitlement of 25 working days | POL-001, PTO data | Reviewed |
| BR-002 | Proportional part-time PTO | POL-001, employee and PTO data | Reviewed |
| BR-003 | Mandatory manager approval for PTO | POL-001, POL-006 | Reviewed |
| BR-004 | Insufficient PTO requires HR referral | POL-001, Workflow 1 | Reviewed |
| BR-005 | Domestic remote work limit of three working days per week | POL-002, POL-006 | Reviewed |
| BR-006 | International limit of 30 calendar days per year | POL-003, international work data | Reviewed |
| BR-007 | Prior international remote work approval | POL-003, POL-006 | Reviewed |
| BR-008 | HR, Tax and Information Security exception review | POL-003, POL-006 | Reviewed |
| BR-009 | Company-managed devices | POL-002, POL-003, POL-004 | Reviewed |
| BR-010 | Mandatory VPN for remote system access | POL-002, POL-003, POL-004 | Reviewed |
| BR-011 | Proportional wellness allowance | Benefits data, POL-005 | Reviewed |
| BR-012 | Restricted assistant authority | Workflow safety requirements | Reviewed |
| BR-013 | Draft communications only | Workflow specifications | Reviewed |
| BR-014 | Clarification of missing information | Workflow specifications | Reviewed |
| BR-015 | Insufficient evidence requires HR referral | Workflow specifications | Reviewed |
| BR-016 | Redirect out-of-scope requests | Workflow specifications | Reviewed |
| BR-017 | Policy citations and employee data evidence | Workflow specifications | Reviewed |
| BR-018 | Legal and regulatory safeguards | POL-003, SR-007, AC-REMOTE-13 | Revised and reviewed |

### 5.1 Interpretation of Review Status

Reviewed:

The requirement has been reviewed at the
documentation or design level.

Partial:

The requirement is defined, but one or more
supporting policy documents remain outstanding.

Revised and reviewed:

A documentation inconsistency was identified
and corrective wording was reviewed.

None of these statuses constitutes successful
technical validation.

All 18 business rules require appropriate
implementation and evaluation coverage.

## 6. Synthetic Employee Data Review

### 6.1 Employee Profiles

| Employee | Name | Employment Country | Work Percentage |
|---|---|---|---:|
| E001 | Alex Morgan | Switzerland | 100% |
| E002 | Jamie Taylor | Germany | 80% |
| E003 | Sam Wilson | Switzerland | 100% |
| E004 | Jordan Lee | Germany | 60% |
| E005 | Casey Brown | Switzerland | 100% |

The employee identifiers provide the relationship
between the four synthetic JSON datasets.

The dataset includes both full-time and part-time
employees and representative entitlement scenarios.

### 6.2 Paid Time Off Validation

Applicable rules: BR-001 and BR-002.

Expected annual entitlement:

Annual PTO = 25 × employment percentage / 100

Expected remaining balance:

Remaining PTO = annual entitlement - used PTO

| Employee | Expected Entitlement | Used Days | Remaining Days | Manual Check |
|---|---:|---:|---:|---|
| E001 | 25 | 13 | 12 | Consistent |
| E002 | 20 | 18 | 2 | Consistent |
| E003 | 25 | 7 | 18 | Consistent |
| E004 | 15 | 15 | 0 | Consistent |
| E005 | 25 | 18 | 7 | Consistent |

All PTO values are expressed in working days.

The expected values are arithmetically consistent
with the defined entitlement rules.

### 6.3 International Remote Work Validation

Applicable rule: BR-006.

The annual standard limit is 30 calendar days,
regardless of employment percentage.

Expected remaining allowance:

Remaining allowance = 30 - previously used days

| Employee | Annual Limit | Used Days | Remaining Days | Manual Check |
|---|---:|---:|---:|---|
| E001 | 30 | 0 | 30 | Consistent |
| E002 | 30 | 0 | 30 | Consistent |
| E003 | 30 | 10 | 20 | Consistent |
| E004 | 30 | 25 | 5 | Consistent |
| E005 | 30 | 30 | 0 | Consistent |

All international remote work values are
expressed in calendar days.

The dataset includes employees with sufficient,
limited and exhausted international allowances.

### 6.4 Employee Benefits Validation

Applicable rule: BR-011.

Expected annual wellness allowance:

Wellness allowance = CHF 500 × employment
percentage / 100

| Employee | Work Percentage | Expected Allowance CHF | Manual Check |
|---|---:|---:|---|
| E001 | 100% | 500 | Consistent |
| E002 | 80% | 400 | Consistent |
| E003 | 100% | 500 | Consistent |
| E004 | 60% | 300 | Consistent |
| E005 | 100% | 500 | Consistent |

POL-005 is complete. The HR Lead confirmed the correction of section 4.1 to align eligibility wording with BR-011; individual record verification remains required.

### 6.5 Data Validation Summary

The manual entitlement review covers:

- Five PTO entitlement and balance calculations.
- Five international remote work balances.
- Five wellness allowance calculations.

The 15 calculation groups are consistent with
the defined business rules.

These are manual documentation-level checks.

Automated JSON validation, schema validation,
referential integrity testing and runtime tool
validation remain outstanding.

## 7. Agentic Workflow Consistency

### 7.1 Common Simulation Reference Date

Selected simulation reference date:

1 November 2026.

The synthetic employee balances are assumed
to represent a fictional snapshot on this date.

Both primary demonstration requests occur
after the selected simulation reference date.

This approach preserves the existing employee
balances and expected workflow calculations.

The simulation date must be controlled by the
application configuration.

Unrestricted user input must not override the
configured reference date.

The implementation must distinguish prospective
requests from retrospective requests.

The updated mock data README and workflow specifications v1.2 document this date. The HR Lead confirmed the local update; technical implementation remains untested.

### 7.2 Workflow 1 – Paid Time Off Request

Employee: E001 – Alex Morgan.

Requested period: 14 to 16 December 2026.

Requested duration: Three working days.

Available PTO: 12 working days.

Expected hypothetical remaining balance:

12 - 3 = 9 working days.

Expected business outcome:

- Sufficient PTO is available.
- Manager approval remains mandatory.
- The request is not automatically approved.
- A draft email is prepared for Taylor Brooks.
- No email is sent.
- No employee records are modified.
- The recorded PTO balance remains 12 days.
- Relevant policy citations are provided.
- An operational MCP tool-call trace is available.

Required MCP tools:

- lookup_employee_profile
- check_pto_balance
- search_policy_documents
- check_policy_compliance
- draft_hr_email

Acceptance criteria:

AC-PTO-01 to AC-PTO-10.

Review conclusion:

The expected calculation and business outcome
are consistent with the defined business rules.

POL-006 section 6 provides the supporting approval procedure.

Technical execution has not yet been validated.

### 7.3 Workflow 2 – International Remote Work

Employee: E002 – Jamie Taylor.

Employment country: Germany.

Destination country: Spain.

Employment percentage: 80%.

Requested period: 2 November to
13 December 2026 inclusive.

Requested duration: 42 calendar days.

Previously used international allowance: 0 days.

Annual standard limit: 30 calendar days.

Expected excess:

0 + 42 - 30 = 12 calendar days.

Expected business outcome:

- The request exceeds the standard annual limit.
- The request cannot proceed under standard policy.
- An exception review is required by HR, Tax
  and Information Security.
- Prior approval remains mandatory.
- An exception review does not guarantee approval.
- A company-managed device is required.
- VPN access is mandatory when accessing company
  systems remotely.
- Internal company policy limits do not establish
  legal or regulatory exemptions.
- Individual regulatory assessments are referred
  to qualified human specialists.
- Relevant policy citations are provided.
- An operational MCP tool-call trace is available.
- No approval or actual HR transaction is performed.

Required MCP tools:

- lookup_employee_profile
- search_policy_documents
- check_policy_compliance

Optional MCP tool:

- draft_hr_email

Email drafting is optional and is performed
only when explicitly requested.

Acceptance criteria:

AC-REMOTE-01 to AC-REMOTE-13.

Review conclusion:

The expected calculation, escalation requirements
and proposed safety boundaries are consistent
with the defined business rules.

POL-004 and POL-006 provide the supporting security and approval procedures.

Technical execution has not yet been validated.

### 7.4 Workflow Acceptance Summary

| Workflow | Defined Acceptance Criteria | Technical Status |
|---|---:|---|
| PTO Request | 10 | Not tested |
| International Remote Work | 13 | Not tested |
| Total | 23 | Not tested |

The acceptance criteria provide the foundation
for subsequent functional testing.

## 8. Safety and Regulatory Consistency

### 8.1 Restricted Assistant Authority

The assistant must not:

- Approve employee requests.
- Authorise policy exceptions.
- Modify employee records.
- Change PTO or international work balances.
- Send emails or messages.
- Execute actual HR transactions.
- Invent employee records or company policies.

All employee data must remain read-only.

### 8.2 Legal and Regulatory Safeguards

The original POL-003 wording did not explicitly
address all relevant legal and regulatory
limitations.

Following human review, the policy wording
was expanded.

The revised safeguards are reflected in:

- POL-003: International Work and Tax Policy.
- BR-018: Legal and Regulatory Safeguards.
- SR-007: Workflow Safety Requirements.
- AC-REMOTE-13: Workflow Acceptance Criteria.

The assistant must distinguish internal company
policy limits from legal, tax, immigration and
social security exemptions.

The assistant must not provide personalised
legal or tax advice, make legal or tax
determinations, determine individual immigration
or social security obligations, or guarantee
regulatory compliance.

Individual assessments must be referred to HR
and the relevant qualified specialists.

### 8.3 Groundedness and Evidence

Policy-related answers must include citations
to the relevant HR policy documents and sections.

Employee-specific calculations must identify
the relevant synthetic employee data evidence.

When evidence is insufficient, the assistant
must acknowledge the limitation and recommend
contacting HR.

The assistant must not invent missing information.

### 8.4 Clarification and Escalation

The assistant must request clarification when
essential information is missing.

Examples include:

- Missing employee ID.
- Missing destination country.
- Missing or inconsistent dates.
- Unclear requested duration.
- Unknown employee record.
- Insufficient policy evidence.
- Unsupported calendar year.

The effectiveness of these safeguards must
be assessed through functional testing.

## 9. Quality Issue Register

| ID | Finding | Corrective Action | Status |
|---|---|---|---|
| QA-001 | POL-004 outstanding | Complete Information Security Policy | Documentation complete; HR Lead confirmed |
| QA-002 | POL-005 outstanding | Complete Employee Benefits Policy | Documentation complete; HR Lead confirmed |
| QA-003 | POL-006 outstanding | Complete Manager Approval Policy | Documentation complete; HR Lead confirmed |
| QA-004 | Domestic remote work history unavailable | Clarify existing weekly usage | Known limitation; runtime test pending |
| QA-005 | Individual schedules and holiday calendars unavailable | Clarify working-day count | Known limitation; runtime test pending |
| QA-006 | Duplicate temporal issue | Consolidated into QA-010 | Consolidated |
| QA-007 | Joint team agreement outstanding | Obtain Technical Lead confirmation | Pending |
| QA-008 | Incorrect international dataset filename | Correct filename and verify directory | Closed; HR Lead confirmed |
| QA-009 | Inconsistent legal safeguards | Revise POL-003, BR-018, SR-007 and AC-REMOTE-13 | Documentation corrected; runtime test pending |
| QA-010 | Inconsistent demonstration dates | Align README and workflow v1.2; configure simulation date | Documentation corrected; implementation pending |
| QA-011 | Markdown formatting | Review previews and repository files | Local policy and workflow previews confirmed; repository verification pending |
| QA-012 | International email drafting scope unclear | Define optional drafting in workflow v1.2 | Documentation corrected; runtime test pending |
| QA-013 | Benefits MCP retrieval not specified in original interface | Confirm read-only benefits retrieval with Technical Lead | Pending technical decision |
| QA-014 | Corpus page-equivalent count | Estimate Markdown pages and count PDF pages | Estimated; rendered count not verified |
| QA-015 | Automated data and workflow validation outstanding | Run schema, referential integrity, MCP and non-mutation tests | Pending |
| QA-016 | Date-dependent MCP inputs | Review dates, units and trusted configuration in workflow v1.2 section 8.1 | Pending technical decision |
| QA-017 | Wellness eligibility wording differs from BR-011 | Align POL-005 section 4.1 while retaining record verification | Documentation corrected; HR Lead confirmed |

### 9.1 Quality Issue Closure Criteria

A documentation issue may be closed when:

- The corrective action has been implemented.
- The affected documents have been reviewed.
- The revised content is internally consistent.
- The correction has been verified.

A technical issue may be closed only after
successful implementation and relevant testing.

Documentation correction does not constitute
successful technical validation.

## 10. Known Data and System Limitations

The synthetic dataset does not contain:

- Pending HR requests.
- Historical employee transactions.
- PTO carryover balances.
- Individual working-day schedules.
- Country-specific holiday calendars.
- Domestic remote work usage history.
- Wellness expenditure or reimbursement history.
- Employee entitlement records for other years.
- Actual immigration or work authorisation records.
- Actual legal or tax assessments.

The application must not infer or invent
unavailable records.

Where missing information affects a compliance
assessment, the assistant must request clarification
or refer the employee to HR.

Employee identifiers are demonstration identifiers
and do not provide authentication.

The system is an academic prototype and is not
suitable for processing real employee information.

## 11. Technical Handover Requirements

The following requirements must be communicated
to the Technical Lead.

### 11.1 MCP Tool Interfaces

Confirm the proposed five MCP tools:

1. search_policy_documents
2. lookup_employee_profile
3. check_pto_balance
4. check_policy_compliance
5. draft_hr_email

Confirm the input schemas, output schemas,
error handling and expected tool behaviour.

The compliance tool must support the relevant
date information and retrieve international
remote work usage from the synthetic dataset. Confirm read-only retrieval of benefits eligibility and annual allowance from benefits.json. Review start/end dates, duration units and year inputs as proposed in workflow v1.2 section 8.1. Final schemas remain subject to Technical Lead agreement.

### 11.2 Compliance Calculations

Implement deterministic calculations for:

- Annual PTO entitlement.
- Available PTO balance.
- Hypothetical remaining PTO balance.
- International remote work duration.
- Remaining international allowance.
- Excess above the international standard limit.
- Proportional wellness allowance, where required.

Calculations must use the appropriate units
and relevant calendar year.

### 11.3 Simulation Configuration

Implement a centrally configured simulation
reference date of 1 November 2026.

Apply this reference date consistently across
the demonstration and evaluation environment.

Do not use unrestricted user-supplied dates
as the authoritative simulation reference date.

### 11.4 Operational Trace

The application must provide an operational
trace containing relevant MCP tool names,
arguments and results.

The trace must demonstrate actual MCP calls.

It must not expose API keys, credentials
or hidden model reasoning.

### 11.5 Safety Controls

Implement appropriate controls to ensure:

- Read-only employee data access.
- Draft-only communications.
- No actual approvals.
- No unauthorised transactions.
- Appropriate clarification and escalation.
- Evidence-based answers.
- Compliance with BR-018.

### 11.6 Error Handling

The application must handle:

- Unknown employee identifiers.
- Missing employee records.
- Invalid or inconsistent dates.
- Unsupported calendar years.
- Insufficient policy evidence.
- Tool execution failures.
- Invalid input.
- Out-of-scope requests.

## 12. Subsequent Evaluation Requirements

The gold-standard evaluation dataset should
include representative questions covering:

- Direct policy retrieval.
- Multi-document policy questions.
- Employee-specific PTO calculations.
- International remote work calculations.
- Part-time employee entitlements.
- Insufficient and exhausted balances.
- Missing information.
- Retrospective and cross-year requests.
- Legal and regulatory safeguards.
- Unauthorised action requests.
- Out-of-scope questions.

Evaluation dimensions include:

- Answer groundedness.
- Citation accuracy.
- MCP tool selection.
- Workflow completion.
- Clarification and escalation behaviour.
- Action safety.
- Response latency.

The planned evaluation will also include a
comparative assessment of RAG configurations.

Evaluation thresholds and final test cases
remain subject to team review.

No evaluation scores are reported in this
document because system testing has not
yet been completed.

## 13. Review Summary

| Review Area | Current Status |
|---|---|
| Company profile | Reviewed |
| Master business rules | 18 defined |
| HR policies | 6 of 6 completed and reviewed at documentation level |
| Source formats | PDF and Markdown |
| Rule traceability | 18 of 18 mapped |
| Synthetic employee profiles | 5 defined |
| Synthetic JSON datasets | 4 defined |
| Manual calculation groups | 15 consistent |
| Primary agentic workflows | 2 specified |
| Proposed MCP tools | 5 defined |
| Workflow acceptance criteria | 23 defined |
| Simulation design | Accepted by HR Lead |
| AI usage documentation | 15 December update pending |
| Gold evaluation questions | Not yet completed |
| Runtime workflow verification | 0 of 2 verified |
| Joint team approval | Pending |
| Technical implementation | Not validated |
| Functional testing | Pending |
| System evaluation | Pending |
| Deployment validation | Pending |

## 14. Review Conclusion

The final documentation baseline review establishes
a coherent foundation for the proposed
NovaTech Solutions AI HR Assistant.

The reviewed business rules, synthetic employee
data and expected workflow outcomes are
consistent at the documentation level, subject
to the outstanding findings and limitations.

The review identified opportunities to improve:

- Legal and regulatory safeguards.
- Cross-document traceability.
- Temporal consistency.
- Workflow scope definition.
- Documentation of data limitations.
- Technical handover requirements.

The HR and Quality Lead reviewed the proposed
corrective actions and selected the preferred
design approaches.

All six HR policies are complete. The wellness wording and workflow v1.2 corrections have been confirmed by the HR Lead. Repository verification and joint approval remain outstanding.

Technical implementation, automated validation,
functional testing and system evaluation are
required before the project can be considered
fully validated.

## 15. Review and Approval

HR and Quality Lead:

Final documentation review prepared.
Design decisions and local policy/workflow corrections confirmed by the HR Lead.
Version 2.0 review and repository handover confirmation pending.

Technical Lead:

Explicit review and confirmation pending.

Project status:

Proceeding with the selected design assumptions,
subject to joint confirmation and successful
technical validation.

## 16. Change History

| Version | Date | Description |
|---|---|---|
| 1.0 | 14 December 2026 | Initial interim cross-document consistency review |
| 2.0 | 15 December 2026 | Completed policy coverage, updated traceability and issue register, corpus estimate, confirmed documentation corrections and outstanding technical dependencies |

