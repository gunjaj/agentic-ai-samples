# Vendor Risk policy

SYNTHETIC DEMO DATA — NOT A REAL COMPANY, TAX FORM, AUDIT OR LEGAL DOCUMENT.

Policy version: 1.3.2 | Effective: 2026-12-04

## RISK-001 — Assessment
**Applies when:** The case critical_service value is true.
**Requirement:** A critical service should have a credible continuity approach that can sustain or restore the business capability when disruption occurs. Assess whether the plan fits the service’s dependencies and consequences of downtime.
**Evidence to inspect:** case critical_service value, business continuity plan
**Considerations:** recovery approach and dependencies, recovery objectives and evidence of testing, roles, communications, and unresolved plan gaps
**Decision guidance:** Block when there is no credible plan for a material disruption. Use NEEDS_REVIEW when the plan is too incomplete to assess.

## RISK-002 — Assessment
**Applies when:** Every vendor case with a known data classification, critical_service value, and annual contract value.
**Requirement:** Assign an overall vendor risk level that reflects the likely business impact if the vendor fails, is compromised, or cannot perform. Consider data sensitivity, service criticality, operational dependency, contract exposure, control gaps, and the strength of available evidence. Explain the factors that most influence the level.
**Evidence to inspect:** case data classification, case critical_service value, case annual contract value
**Considerations:** potential impact to confidentiality, operations, customers, and finances, criticality and availability of alternatives, contract exposure and duration, material control gaps and uncertainty
**Decision guidance:** Use HIGH for substantial potential harm or disruption; MEDIUM for meaningful but manageable exposure; LOW for limited exposure with adequate evidence. Do not assign a level from a single attribute alone.

## RISK-003 — Approval Requirement
**Applies when:** The assessed risk is HIGH or MEDIUM and registration is requested.
**Required group:** ProcurementDirector
**Required action:** Record explicit risk acceptance before registration. This must be recorded on the Procurement Director approval event.
**Machine condition:** `{"all": [{"field": "assessed_risk", "operator": "in", "value": ["HIGH", "MEDIUM"]}, {"field": "registration_requested", "operator": "eq", "value": true}]}`

## RISK-007 — Assessment
**Applies when:** The case critical_service value is true.
**Requirement:** Recovery objectives for a critical service should be appropriate to the business harm caused by downtime. Use 24 hours as a review benchmark and assess whether the stated recovery time is tolerable for this service and its dependencies.
**Evidence to inspect:** case critical_service value, business continuity plan recovery time objective
**Considerations:** stated recovery time objective and supporting plan, business impact of downtime at different durations, dependencies, alternatives, and tested recovery capability
**Decision guidance:** Block when the recovery time creates an unacceptable business interruption. A target over 24 hours is a significant concern, not an automatic result by itself. Use NEEDS_REVIEW when the impact or objective cannot be established.
