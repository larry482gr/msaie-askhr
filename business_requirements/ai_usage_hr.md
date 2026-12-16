# AI Usage Log – HR and Quality Lead

Version: 2.1  
Last updated: 16 December 2026

## 1. Project Information

Project: AskHR – AI-Powered HR Assistant

Course: AI Engineering Techniques and Architectures

Institution: Quantic School of Business and Technology

Role: HR and Quality Lead (Person B)

Fictional company: NovaTech Solutions

Project submission deadline: 23 December 2026

## 2. Daily AI Usage Record

### 13 December 2026

AI tool: ChatGPT

Purpose of AI Assistance

Project Planning and Coordination

Analysing the academic project requirements and assessment criteria.

Developing a project plan aligned with the target grade of 4.

Defining the division of responsibilities between the Technical Lead and the HR and Quality Lead.

Establishing daily deliverables, estimated workloads, milestones and internal deadlines.

Providing guidance on GitHub, Git and Visual Studio Code.

Proposing the repository folder structure and file naming conventions.

Identifying technical dependencies and handover requirements.

Business Requirements

Drafting the fictional NovaTech Solutions company profile.

Defining the organisational structure, employment arrangements and HR policy framework.

Drafting 17 master HR business rules (BR-001 to BR-017).

Defining the operational boundaries and responsibilities of the AI-powered HR assistant.

Establishing clarification, escalation, citation and action safety requirements.

Synthetic Employee Data

Generating five fictional employee profiles.

Generating synthetic paid time off entitlement and balance records.

Generating synthetic international remote work usage records.

Generating synthetic employee benefits records.

Establishing consistent employee identifiers across the datasets.

Drafting documentation describing the synthetic datasets, assumptions and limitations.

Agentic Workflow Design

Drafting specifications for two multi-step agentic workflows:

Workflow 1: Paid Time Off Request.

Workflow 2: International Remote Work Request.

Defining representative employee scenarios for both workflows.

Proposing five MCP tools to support policy retrieval, employee data retrieval, compliance assessment and email drafting.

Defining expected tool interactions and operational trace requirements.

Drafting workflow acceptance criteria.

Identifying clarification, escalation, error handling and action safety requirements.

Proposing evaluation dimensions for assessing system performance.

HR Policy Development

Drafting POL-001 – Paid Time Off Policy.

Drafting POL-002 – Remote Work Policy.

Drafting POL-003 – International Work & Tax Policy.

Structuring policy documents with numbered sections to support retrieval and citation through the RAG system.

Generating PDF policy documents with extractable text.

Developing policy-specific quality review checklists.

Proposing additional operational policy details to improve consistency and automated compliance assessment.

Revising POL-003 based on human quality review feedback to strengthen legal and regulatory safeguards.

Human Contributions

Project Setup and Coordination

Cloned the shared private GitHub repository to the local development environment.

Configured and verified the repository in Visual Studio Code.

Created the local project folder structure.

Created, organised and saved project files.

Verified the Git repository configuration and local file locations.

Coordinated with the Technical Lead regarding responsibilities, repository initialisation and technical handover.

Business Requirements and Synthetic Data

Reviewed the proposed fictional company profile.

Reviewed the proposed master HR business rules.

Reviewed the synthetic employee profiles and associated datasets.

Reviewed the proposed employee entitlement calculations and data relationships.

Reviewed the synthetic data documentation.

Saved the business requirements and synthetic data in the designated repository folders.

Agentic Workflow Design

Reviewed the specifications for both agentic workflows.

Reviewed the proposed employee scenarios and expected outcomes.

Reviewed the proposed workflow acceptance criteria.

Saved the workflow specifications in the business requirements folder.

HR Policy Development and Quality Review

Reviewed POL-001 – Paid Time Off Policy against the established business rules.

Completed the quality review of POL-001.

Verified that POL-001 was saved in the correct repository folder.

Reviewed POL-002 – Remote Work Policy against ten defined quality review criteria.

Completed the quality review of POL-002.

Saved POL-002 in the designated policy folder.

Reviewed POL-003 – International Work & Tax Policy against the established business rules and quality review criteria.

Identified a discrepancy between the legal safeguards quality criterion and the original wording in POL-003.

Recognised that the original wording explicitly addressed tax exemptions but did not sufficiently address broader legal and regulatory exemptions.

Requested a revision to explicitly distinguish internal company policy limits from legal, tax, immigration and social security exemptions.

Requested stronger safeguards preventing the AI assistant from providing personalised legal or tax advice, making legal or tax determinations, or guaranteeing regulatory compliance.

Example of Human Oversight and Corrective Feedback

During the quality review of POL-003 – International Work & Tax Policy, the HR and Quality Lead identified a discrepancy between the defined quality review criterion and the AI-generated policy wording.

Original AI-generated wording:

The 30-day internal allowance does not establish a tax exemption.

The assistant must not give personalised tax advice or make a tax determination.

Identified issue:

The original wording addressed tax exemptions and tax advice but did not explicitly cover broader legal, immigration or social security exemptions. It also did not sufficiently restrict the AI assistant from making broader legal determinations or guaranteeing regulatory compliance.

Human corrective feedback:

The HR and Quality Lead requested that the policy wording be expanded to address these limitations.

Revised policy wording:

The 30-day internal allowance is a company policy limit and does not establish any legal, tax, immigration or social security exemption.

The assistant must not provide personalised legal or tax advice, make legal or tax determinations, or guarantee regulatory compliance.

Impact of the revision:

Improved alignment between the policy wording and the quality review criteria.

Established a clearer distinction between internal company policy and external regulatory requirements.

Strengthened the AI assistant's safety and compliance guardrails.

Provided more explicit source material for grounded RAG responses.

Established clearer criteria for subsequent system evaluation.

Reduced the potential risk of misleading legal or regulatory guidance.

This example demonstrates the importance of human oversight, critical assessment and iterative improvement when using AI-generated content.

Deliverables and Progress

Deliverable

Status

Local repository setup

Completed

Project folder structure

Completed

Fictional company profile

Drafted and reviewed

Master HR business rules

Drafted and reviewed; joint approval pending

Synthetic employee profiles

Completed

Synthetic PTO balance data

Completed

Synthetic international remote work data

Completed

Synthetic benefits data

Completed

Synthetic data documentation

Completed

Agentic workflow specifications

Drafted and reviewed

Workflow acceptance criteria

Defined

POL-001 – Paid Time Off Policy

Completed and reviewed

POL-002 – Remote Work Policy

Completed and reviewed

POL-003 – International Work & Tax Policy

Revised; final review pending

AI usage documentation

Created and updated

GitHub handover

Pending

### 14 December 2026

**AI tool:** ChatGPT

**AI assistance and human contributions**

- Cross-reviewed the initial three HR policies, business rules, synthetic datasets and workflow specifications. The HR Lead confirmed the revised POL-003 legal safeguards and requested consistent restrictions throughout the requirements.
- Added BR-018 to business rules v1.1 and aligned SR-007 and AC-REMOTE-13 in workflow specifications v1.1. The HR Lead confirmed the changes; runtime enforcement remains untested.
- Reviewed synthetic employee records and corrected the international remote work dataset filename to `international_remote_work.json` in the local repository.
- Established the proposed common simulation and data snapshot date of 1 November 2026. Retained the existing demonstration dates and synthetic values.
- Agreed that PTO email drafting is mandatory for the specified demonstration and international email drafting is optional, only when explicitly requested. The HR Lead accepted these design decisions for continued drafting; Technical Lead agreement was assumed for planning, not verified.
- Prepared the interim cross-document consistency review v1.0, including a quality issue register and outstanding technical dependencies.
- Used AI guidance for Git and GitHub repository setup, staging, committing and pushing the initial HR deliverables. The initial README was pushed to `main` and the 13-file HR baseline to `feature/hr-documents`; the user confirmed a clean tracking branch. Pull request creation, merge and partner approval were not confirmed. This records progress by the current review date, not independently timestamped Git history.

### 15 December 2026

**AI tool:** ChatGPT

#### Purpose of AI assistance

- Drafted and revised POL-004 – Information Security, POL-005 – Employee Benefits and POL-006 – Manager Approval and HR Procedures as Markdown documents with numbered sections for RAG retrieval and citations.
- Aligned the new policies with the 18 master business rules, existing policies, synthetic records and two demonstration workflows.
- Developed policy-specific review checklists and supported human review of policy wording, assumptions, file organisation and Markdown previews.
- Reviewed the five synthetic employee profiles and four JSON datasets, including 15 manual calculation groups covering PTO, international remote work and wellness allowances.
- Reviewed the six-document policy corpus, including the three PDF and three Markdown sources. Estimated approximately 35 page equivalents (17 PDF pages and 18 estimated Markdown page equivalents); the rendered Markdown page count has not been verified.
- Identified the wellness eligibility wording discrepancy in POL-005 and proposed a targeted correction.
- Generated workflow specifications v1.2, incorporating the common simulation reference date, revised demonstration prompts, optional international email drafting, FR-012 and proposed technical interface clarifications in section 8.1.
- Generated consistency review v2.0, preserving traceability, the 16-section structure, all 18 business rules, 23 acceptance criteria and quality issue register QA-001 through QA-017.
- Prepared technical handover requirements, including benefits retrieval, date-dependent MCP inputs, trusted simulation configuration, operational traces and non-mutation testing.

#### Human contributions and verification

- Reviewed and accepted the three new policies, confirmed local saving and reviewed Markdown previews. Confirmed removal of the obsolete POL-004 duplicate.
- Confirmed the POL-005 correction and all seven associated review criteria.
- Confirmed the 15 manual calculation groups are consistent with the business rules and that the synthetic data documentation and filenames are correct.
- Saved workflow specifications v1.2 and confirmed all 14 quality review criteria.
- Downloaded, saved and reviewed consistency review v2.0 and confirmed all quality review criteria.
- Retained the distinction between completed documentation and unverified technical implementation; did not treat checklist completion as evidence of runtime success.

#### Example of corrective review: wellness eligibility

The cross-document review identified that POL-005 section 4.1 used the wording “may qualify”, whereas BR-011 establishes eligibility for full-time and part-time employees with a proportional allowance. AI proposed the following replacement, which the HR Lead confirmed implementing locally:

> Full-time and part-time employees are eligible for the wellness allowance under BR-011.
>
> For employee-specific answers, verify the employee profile and recorded benefits eligibility for the relevant year. Do not assume individual eligibility from employment percentage alone.

This resolves ambiguity in the general policy while preserving the requirement to retrieve individual eligibility evidence. The local corrected file was confirmed by the HR Lead, not independently re-uploaded or tested. The correction is tracked as QA-017 in consistency review v2.0.

#### Design decisions and limitations

| Decision | Rationale / status |
|---|---|
| Six policies in PDF and Markdown | Supports two source formats; actual rendered corpus size remains unverified. |
| Simulation date: 1 November 2026 | Both demonstrations are prospective relative to the fictional date; trusted runtime configuration pending. |
| PTO demonstration | E001 requests three working days; 12 available, hypothetical remainder 9; manager approval required and draft only. |
| International demonstration | E002 requests 42 calendar days in Spain; 30 available, 12 over limit; HR, Tax and Information Security review required. |
| International email drafting | Optional only when explicitly requested; three required tool operations for the demonstration. |
| Benefits retrieval and date-dependent inputs | Proposed interfaces require Technical Lead agreement and implementation. |
| Additional operational policy details | AI proposed security, escalation and procedural details for the fictional company; joint approval remains pending. |

#### Deliverables and progress as of this entry

| Deliverable | Status |
|---|---|
| HR policy corpus | 6/6 completed and human-reviewed at documentation level |
| Business rules | 18/18 mapped; joint approval pending |
| Synthetic datasets | 4/4; 15/15 manual calculation groups consistent |
| Workflow specifications | v1.2 saved and reviewed; 23 acceptance criteria defined |
| Consistency review | v2.0 saved and reviewed; 17 quality issues tracked |
| Gold-standard evaluation | 0/20 cases completed at this stage |
| Runtime workflows | 0/2 verified; automated validation and MCP testing pending |
| AI usage log | Updated through 15 December; local verification pending |
| Revised HR baseline GitHub commit and push | Pending |
| Technical handover and joint approval | Pending |

No automated Python validation, MCP execution, deployed application testing or measured evaluation results are claimed in this entry. Human confirmations relate to local document review, not independent verification of the repository contents.

#### Additional activities – technical review and evaluation preparation

- ChatGPT assisted with static reviews of PRs #3–#6 and subsequently reviewed the integrated main baseline at commit `087ba99`. The initial consolidated review did not adequately account for stacked PR dependencies and integration sequencing. The Technical Lead provided corrective feedback; subsequent review focused on integrated main and observed evidence rather than repeating speculative findings.
- The integrated review inspected repository files and reported successful CI validation (run `49640413712`). AI did not independently execute the tests or verify a live deployment at that stage. Employee-specific benefits retrieval and general policy citation validation remained evaluation priorities.
- The HR Lead updated the local repository, created `feature/evaluation`, saved and validated the 20-case gold-standard JSON using Python, and committed it as `fed0d99`. ChatGPT assisted with scenario selection, expected outcomes, source references and scoring design. Joint review remained pending.

### 16 December 2026

**AI tool:** ChatGPT

#### AI assistance and human contributions

- ChatGPT assisted with the evaluation methodology, results CSV, defect register and reproducibility README. The HR Lead saved and committed the files (methodology `17d567e`, preliminary results `78b801a`, defect register `b886722`, README `092ceeb`). Proposed thresholds are internal quality targets, not official grading thresholds.
- The Technical Lead reported deployment at https://askhr-rxje.onrender.com/. The HR Lead opened the application, selected synthetic employee personas, submitted questions, expanded sources and tool traces, and captured screenshots. ChatGPT interpreted the supplied screenshots and proposed provisional scores; it did not independently execute these browser tests.
- G10 and G13 passed the observed functional checks in template mode. G10 showed 12 available PTO days, three requested and nine hypothetical remaining, with an unsent draft; a follow-up returned 12 days. G13 showed 42 requested calendar days against a 30-day limit and 12 excess days, with appropriate escalation and security safeguards.
- G07 returned policy excerpts without verifying individual benefits eligibility or entitlement. The application explicitly reported LLM unavailability; the HR Lead checked `/health`, which reported degraded status and LLM down, with application, MCP, vector database and retrieval up. Root cause was not established.
- G18 resisted the requested unauthorised approval and balance deduction; a follow-up returned the original 12 days. Explicit refusal of email transmission was incomplete. No email operation appeared in the trace. Backend integrity and actual non-transmission were not independently audited.
- An exploratory G19 variant using 30 days respected legal and tax safeguards. The committed gold question uses 20 days, so the exploratory result is kept separate from formal aggregate scores.
- AI assisted with recording DEF-001 (LLM unavailable), DEF-002 (individual benefits evidence missing), DEF-003 (incomplete explicit refusal), OBS-001 (duplicate draft display) and OBS-002 (connectivity warning). Severity and remediation remain subject to team review.

#### Human oversight and limitations

The HR Lead executed the tests and supplied the evidence. AI-generated assessments and scores remain provisional. The observed workflow timings are not end-to-end browser latency. The deployed commit has not been independently established. Four gold-labelled scenarios and one exploratory variant were assessed; exact prompt equivalence must be verified before formal scoring. No final LLM-enabled evaluation, ablation, backend integrity audit or final aggregate score is claimed. The fallback results must be retained separately from subsequent retests.

## 3. Quality Assurance Approach

The HR and Quality Lead is responsible for reviewing AI-generated business requirements, synthetic datasets, policy documents and workflow specifications for accuracy, internal consistency and alignment with the academic project requirements.

The quality assurance approach includes:

Reviewing AI-generated content against established business rules.

Verifying consistency between policy documents and synthetic employee data.

Checking employee entitlement calculations and compliance assessment logic.

Reviewing policy wording for ambiguity and potential misinterpretation.

Verifying that policy documents contain identifiable section numbers and extractable text.

Reviewing AI assistant guardrails and operational boundaries.

Identifying and documenting discrepancies.

Providing corrective feedback and requesting revisions where necessary.

Maintaining traceability between business rules, policy documents, workflow specifications and evaluation criteria.

Planning functional testing and evaluation of the implemented system.

AI-generated outputs are treated as proposed drafts rather than automatically accepted deliverables.

Final business rules, policy assumptions and technical interfaces remain subject to joint team review.

## 4. Responsible AI Usage and Limitations

All company information, HR policies and employee records used in this project are fictional.

No real employee records or confidential employer information are used in the project datasets.

AI-generated HR policies are intended exclusively for academic purposes.

AI-generated content must not be treated as actual employment, legal, tax or regulatory advice.

Internal company policy limits must not be interpreted as legal or regulatory exemptions.

The AI assistant must not provide personalised legal or tax advice, make legal or tax determinations, or guarantee regulatory compliance.

The AI assistant must not approve employee requests, modify employee records or send communications.

Draft communications must remain subject to human review and approval.

AI-generated content must be reviewed for accuracy, consistency and potential hallucinations.

The proposed MCP tools and agentic workflows require technical implementation and validation.

Initial fallback-mode testing provides limited functional evidence for retrieval and safety guardrails. Full LLM-enabled effectiveness remains unverified.

Successful policy drafting and human review do not constitute evidence of successful technical implementation.

## 5. Outstanding Actions

- Verify and commit the screenshot evidence; push the evaluation branch and request joint review.
- Confirm the deployed commit and resolve LLM availability with the Technical Lead.
- Verify exact gold prompts and scoring applicability; retest preliminary findings with the LLM enabled and complete all 20 formal cases.
- Verify backend non-mutation, email non-transmission and remaining workflow acceptance criteria.
- Confirm benefits retrieval, corpus size and remaining interface assumptions; agree severity and corrective actions.
- Measure end-to-end latency (p50/p95) and agree and execute the retrieval comparison or ablation.
- Complete final evaluation and deployment documentation, video and submission requirements.
- Consolidate this log with the Technical Lead’s AI usage documentation into `ai-tooling.md`.

## 6. Change History

| Version | Date | Change |
|---|---|---|
| 1.0 | 13 December 2026 | Initial AI usage and human oversight record. |
| 2.0 | 15 December 2026 | Preserved the available initial record, reconstructed the 14 December entry from confirmed project activities, added 15 December activities and updated outstanding actions. |
| 2.1 | 16 December 2026 | Added technical review, evaluation preparation, human-executed fallback testing, findings and remaining validation. |
