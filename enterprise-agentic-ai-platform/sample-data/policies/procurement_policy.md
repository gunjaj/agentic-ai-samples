# Procurement policy

SYNTHETIC DEMO DATA — NOT A REAL COMPANY, TAX FORM, AUDIT OR LEGAL DOCUMENT.

Policy version: 1.3.2 | Effective: 2026-12-04

## PROC-001 — Assessment
**Applies when:** Every vendor case.
**Requirement:** A vendor application should give reviewers a sufficiently complete and internally consistent picture of the vendor, proposed service, business owner, contract exposure, data use, and operating context. Assess whether omissions or inconsistencies prevent an informed onboarding decision.
**Evidence to inspect:** vendor application
**Considerations:** vendor identity and service description, business owner and contract exposure, data use, hosting, and consistency with the case
**Decision guidance:** Block when material gaps prevent basic due diligence. Use NEEDS_REVIEW for omissions or contradictions whose significance cannot be determined from the available evidence.

## PROC-002 — Assessment
**Applies when:** Every vendor case.
**Requirement:** Insurance should provide protection appropriate to the vendor’s services and the potential impact of a claim or disruption. Compare the per-occurrence limit with the USD 2,000,000 benchmark. If the limit is below the benchmark, explain whether the shortfall creates a material coverage gap for the proposed work. Consider plausible claims, the policy period, and relevant exclusions. If you conclude that below-benchmark coverage is adequate, explain what evidence supports that conclusion. Use NEEDS_REVIEW when the evidence is insufficient to determine whether the gap is material.
**Evidence to inspect:** insurance evidence, General liability per occurrence amount
**Considerations:** per-occurrence limit in relation to contract and service exposure, coverage dates and exclusions, whether the policy covers the work described in the application and proposal
**Decision guidance:** Block when the evidence shows a material coverage gap for the proposed engagement. Use NEEDS_REVIEW when policy wording, exclusions, or exposure are unclear.

## PROC-003 — Assessment
**Applies when:** Every vendor case.
**Requirement:** The commercial proposal should give reviewers a clear basis to understand the vendor’s scope, deliverables, price, term, and material assumptions before onboarding.
**Evidence to inspect:** commercial proposal
**Considerations:** proposal is attributable to this vendor and engagement, scope, deliverables, price, term, and assumptions are sufficiently clear
**Decision guidance:** Block when no usable proposal is supplied or material terms cannot be established. Use NEEDS_REVIEW when the document may be incomplete or inconsistent.

## PROC-004 — Approval Requirement
**Applies when:** The case annual contract value is greater than USD 250,000.
**Required group:** FinanceDirector
**Required action:** Review and approve the contract's financial exposure before registration.
**Boundary:** Exactly USD 250,000 does not trigger this requirement.
**Machine condition:** `{"field": "annual_contract_usd", "operator": "gt", "value": 250000}`

## PROC-005 — Approval Requirement
**Applies when:** Every registry write.
**Required group:** ProcurementDirector
**Required action:** Approve the registry write after all blocking findings are resolved.
**Machine condition:** `{"field": "registration_requested", "operator": "eq", "value": true}`

## PROC-008 — Assessment
**Applies when:** Every vendor case.
**Requirement:** Insurance should protect the engagement during the period in which the vendor performs the proposed work. Establish the expected engagement period from the proposal’s start date and term, or from other reliable case evidence. Compare that period with the insurance effective and expiration dates. If the engagement start date or end date cannot be established, use NEEDS_REVIEW and explain what timing information is missing. Block when the evidence establishes a material uninsured period.
**Evidence to inspect:** insurance coverage effective date, insurance expiration date, case assessment date
**Considerations:** effective and expiration dates, case assessment date and expected engagement timing, coverage gaps and any explanation or replacement coverage
**Decision guidance:** Block when the evidence establishes a material uninsured period. Use NEEDS_REVIEW when dates or engagement timing are unclear or conflicting.

## PROC-009 — Assessment
**Applies when:** Every vendor case.
**Requirement:** The proposal’s commercial value should be consistent with the annual exposure represented in the case. Explain material differences rather than treating every formatting, term, or billing difference as a mismatch.
**Evidence to inspect:** proposal annual recurring value, case annual contract value
**Considerations:** annualized recurring value and case annual contract value, contract term, one-time charges, discounts, and assumptions, whether any difference materially changes the exposure being reviewed
**Decision guidance:** Block when an unexplained difference materially changes the contract exposure. Use NEEDS_REVIEW when the amounts cannot be compared reliably.

## PROC-010 — Assessment
**Applies when:** Every vendor case.
**Requirement:** The services described in the proposal should be consistent with the service represented in the vendor application. Assess whether differences clarify the scope or indicate materially different work.
**Evidence to inspect:** application Service value, proposal Service value
**Considerations:** application service and business purpose, proposal scope, deliverables, and exclusions, whether differences are explanatory or materially change the work
**Decision guidance:** Block when the documents describe materially different services. Use NEEDS_REVIEW when the scope cannot be reconciled.
