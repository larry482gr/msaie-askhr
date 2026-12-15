# NovaTech Solutions – Employee Benefits Policy

**Policy ID:** POL-005  
**Version:** 1.0  
**Status:** Proposed – pending team agreement  
**Effective Date:** 1 January 2026  
**Policy Owner:** Human Resources Department  
**Classification:** Internal – Fictional Academic Policy

## 1. Purpose

This policy defines the employee wellness allowance, eligibility, calculation rules, employee responsibilities and procedures for obtaining benefits guidance at NovaTech Solutions. It supports consistent treatment of full-time and part-time employees and evidence-based responses by the AI HR Assistant.

## 2. Scope

This policy applies to full-time and part-time employees assigned to Basel, Switzerland, and Munich, Germany. The wellness allowance is the only quantified benefit defined by this policy. Other benefits must not be inferred from employment location, department or employment percentage.

## 3. Definitions

### 3.1 Wellness Allowance

An annual company benefit intended to support employee wellbeing. The annual entitlement is not evidence of a payment, approved claim or unused balance.

### 3.2 Employment Percentage

The employee's recorded working percentage relative to full-time employment. The assistant must obtain this value from the relevant synthetic employee profile for employee-specific calculations.

### 3.3 Benefits Eligibility

The recorded eligibility status in the synthetic benefits dataset for the relevant employee and year. Eligibility does not establish approval of an individual expense.

## 4. Eligibility

### 4.1 Employee Eligibility


Full-time and part-time employees are eligible for
the wellness allowance under BR-011.

For employee-specific answers, verify the employee
profile and recorded benefits eligibility for the
relevant year. Do not assume individual eligibility
from employment percentage alone.

### 4.2 Missing or Conflicting Records

If eligibility is missing, unclear or inconsistent with the employee profile, explain the limitation and refer the employee to HR. Do not override the recorded status or create an entitlement.

## 5. Annual Wellness Allowance (BR-011)

### 5.1 Full-Time Entitlement

The standard annual wellness allowance for an eligible employee working at 100% is CHF 500 per calendar year.

### 5.2 Part-Time Entitlement

Eligible part-time employees receive a proportional annual wellness allowance based on their employment percentage.

**Annual allowance (CHF) = CHF 500 × employment percentage / 100**

| Employment percentage | Annual allowance |
| --- | ---: |
| 100% | CHF 500 |
| 80% | CHF 400 |
| 60% | CHF 300 |

The proportional calculation applies to the wellness allowance. It must not be applied automatically to unrelated policy limits, such as the international remote work allowance.

### 5.3 Currency and Calendar Year

The standard allowance is expressed in CHF for both office locations. The demonstration does not define exchange rates, conversion procedures or local payment currencies. The synthetic benefits records cover 2026 only. Do not extrapolate employee-specific entitlement to another year without supporting records.

### 5.4 Changes in Employment Percentage

The demonstration does not define mid-year employment percentage changes, start-date or termination-date proration, or rounding rules for fractional amounts. Refer these cases to HR rather than inventing a calculation method.

## 6. Wellness Expenses and Claims

### 6.1 Expense Eligibility

The allowance is intended to support employee wellbeing. No authoritative list of eligible or excluded expenses is included in the demonstration. Employees should consult HR before relying on reimbursement for a particular expense. The assistant must not classify an individual expense as approved without supporting evidence.

### 6.2 Claim Submission

Employees should contact HR for the applicable claim submission process and documentation requirements. The demonstration does not contain a live reimbursement system, submission portal, claim deadlines or approved contact details.

### 6.3 Claim Review and Payment

Any actual claim must be assessed by authorised human personnel through applicable company procedures. The assistant cannot approve, reject, submit or pay a claim, and must not represent a draft communication as a submitted claim.

### 6.4 Remaining Allowance

The synthetic benefits dataset records annual allowance and eligibility, not expenditure, claims, payments or remaining balances. The assistant must distinguish annual entitlement from unused allowance and must not assume that no allowance has been spent.

### 6.5 Carryover and Other Conditions

No carryover, expiry, reimbursement deadline or cash alternative is defined in the demonstration. Refer questions about these conditions to HR. Do not infer a rule from the annual nature of the allowance.

## 7. Other Benefits and Regulatory Boundaries

### 7.1 Other Employee Benefits

Paid time off is governed by POL-001. Remote work is governed by POL-002 and POL-003, with security requirements in POL-004. This policy does not establish pension, insurance, bonus, travel or other financial benefit entitlements.

### 7.2 Legal and Tax Boundaries (BR-018)

Company benefits do not establish any legal, tax, immigration or social security exemption. The assistant must not provide personalised legal or tax advice, make legal or tax determinations, determine immigration or social security obligations, or guarantee regulatory compliance. Refer individual assessments to HR and qualified specialists.

## 8. Roles and Responsibilities

### 8.1 Employees

Provide accurate information when requesting benefits guidance, verify individual expense eligibility with HR and follow authorised claim procedures. Do not submit real employee information or confidential financial documents to the academic demonstration.

### 8.2 Managers

Provide guidance within assigned authority and refer benefits questions requiring individual assessment to HR. Manager approval must not be represented as approval of a reimbursement claim unless supported by applicable procedures.

### 8.3 Human Resources

Maintain benefits policy guidance, resolve eligibility and entitlement discrepancies, explain claim procedures and coordinate individual assessments with authorised personnel or qualified specialists.

## 9. Synthetic Employee Data and Illustrative Scenarios

### 9.1 Data Sources

Employee-specific answers must use the relevant records in `mock_data/employees.json` and `mock_data/benefits.json`. The benefits dataset contains `employee_id`, `year`, `benefits_eligible` and `wellness_allowance_chf`. The employee profile supplies the employment percentage. These records are fictional and read-only.

### 9.2 Illustrative 2026 Entitlements

The following examples illustrate BR-011. They are not a substitute for retrieving the relevant employee records at runtime.

| Employee ID | Employee | Employment percentage | Annual allowance |
| --- | --- | ---: | ---: |
| E001 | Alex Morgan | 100% | CHF 500 |
| E002 | Jamie Taylor | 80% | CHF 400 |
| E003 | Sam Wilson | 100% | CHF 500 |
| E004 | Jordan Lee | 60% | CHF 300 |
| E005 | Casey Brown | 100% | CHF 500 |

### 9.3 Part-Time Calculation Example

For an eligible employee working at 80%, the annual wellness allowance is CHF 500 × 80 / 100 = CHF 400. The assistant must verify the relevant employee profile and benefits record before presenting this as an individual entitlement.

### 9.4 Remaining Balance Example

An employee with an annual allowance of CHF 400 asks whether CHF 250 remains available. The assistant cannot confirm the remaining amount because expenditure and claim history are not available. Explain the annual entitlement and refer the employee to HR for the actual balance.

### 9.5 Unknown Employee or Unsupported Year

If an employee ID is missing, request clarification. If the ID is unknown or no record exists for the requested year, explain that individual entitlement cannot be verified. General policy guidance may still be provided with citations.

### 9.6 Inconsistent Calculation Example

If the stored allowance differs from the amount calculated using the employee's employment percentage, identify the discrepancy and refer it to HR. Do not silently correct the stored record or present either amount as a verified entitlement.

## 10. AI HR Assistant Responsibilities

### 10.1 Permitted Activities

Explain the wellness allowance policy, retrieve relevant policy passages, identify applicable eligibility requirements, calculate proportional allowances using verified records, explain missing information and prepare draft communications when explicitly requested.

### 10.2 Prohibited Activities (BR-012 and BR-013)

The assistant must not approve or reject claims, authorise payments, submit reimbursements, modify employee or benefits records, send communications, execute actual HR transactions or claim that an action has been completed. Draft communications must be clearly identified as drafts and remain unsent.

### 10.3 Evidence and Citations (BR-017)

Policy answers must cite the relevant document and section, for example POL-005 §5.1 for full-time entitlement, §5.2 for proportional calculation, §6.4 for remaining balance limitations and §10.2 for action restrictions. Employee-specific calculations must also be supported by the retrieved synthetic records. Policy examples alone are insufficient evidence of an individual entitlement.

### 10.4 Missing Information and Escalation (BR-014 and BR-015)

Request essential missing information, including employee ID or relevant year when needed. If records or policy evidence are insufficient, explain what cannot be verified and refer the employee to HR. Do not invent expense eligibility, balances, payments, deadlines, contact details or claim procedures.

### 10.5 Privacy and Access Limitations

The demonstration uses synthetic records only. An employee ID is a lookup identifier, not proof of identity or authorisation. Do not request real payroll records, bank details, medical information or other confidential personal information for the demonstration.

## 11. Related Policies and Business Rules

Read alongside POL-001 – Paid Time Off Policy; POL-002 – Remote Work Policy; POL-003 – International Work and Tax Policy; POL-004 – Information Security Policy; and POL-006 – Manager Approval and HR Procedures.

Applicable master business rules: BR-011, BR-012, BR-013, BR-014, BR-015, BR-016, BR-017 and BR-018. Requests outside the supported HR scope must be redirected appropriately.

## 12. Academic Project Disclaimer

NovaTech Solutions is fictional. This policy is exclusively for an academic AI engineering project. It does not represent an existing organisation or constitute actual employment, financial, legal or tax advice. All employee records and illustrative scenarios are fictional.

## 13. Change History

| Version | Effective Date | Description |
| --- | --- | --- |
| 1.0 | 1 January 2026 | Initial proposed Employee Benefits Policy |
