# Synthetic HR Employee Dataset

## Purpose

This dataset supports the NovaTech Solutions AI HR
Assistant and its employee-specific MCP tools.

All records are entirely fictional and have been
created exclusively for this academic project.

## Dataset Files

### employees.json

Contains five synthetic employee profiles, including
employee ID, department, employment country, office,
employment type, work percentage and manager details.

### pto_balances.json

Contains annual PTO entitlements, used working days
and remaining working days for 2026.

### international_remote_work.json

Contains annual international remote work limits,
used calendar days and remaining calendar days
for 2026.

### benefits.json

Contains employee benefits eligibility and annual
wellness allowances in CHF.

## Primary Key

The employee_id field uniquely identifies each
employee and links the four JSON datasets.

## Business Rules

All records follow the rules defined in:

business_requirements/business_rules.md

## Test Coverage

The dataset intentionally includes:

- Full-time and part-time employees.
- Employees in Switzerland and Germany.
- Sufficient and insufficient PTO balances.
- Employees with exhausted PTO balances.
- Different international remote work balances.
- Employees with exhausted international allowances.
- Proportional wellness allowances.

## Data Assumptions

The records represent a fictional snapshot for
01 November 2026.

PTO balances are expressed in working days.

International remote work balances are expressed
in calendar days.

Wellness allowances are expressed in CHF.

The dataset does not contain pending requests,
carryover balances or historical transactions.

## Data Protection and Safety

No real employee data is included.

The application must treat all records as read-only.
The AI assistant must not modify employee records,
approve requests or execute actual HR transactions.

Employee IDs are demonstration identifiers and
must not be treated as authentication credentials.

## Limitations

This dataset is intended for demonstration and
evaluation purposes only.

It is not representative of a production HR system.