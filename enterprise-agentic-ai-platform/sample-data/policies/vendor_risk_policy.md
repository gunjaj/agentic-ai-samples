# Vendor Risk policy

SYNTHETIC DEMO DATA — NOT A REAL COMPANY, TAX FORM, AUDIT OR LEGAL DOCUMENT.

Policy version: 1.0.0 | Effective: 2026-11-01 | Assessment date: 2026-12-04

## RISK-001
Critical services require a business continuity plan with recovery time objective at most 24 hours.

## RISK-002
Confidential data access or critical service classifies risk HIGH; otherwise contract value above USD 250,000 classifies risk MEDIUM; all others LOW.

## RISK-003
HIGH and MEDIUM risk require explicit risk acceptance by the procurement director; security approval is independently required for confidential data.

## RISK-004
Submitters cannot approve their own cases. Approval must bind case ID, evidence digest, policy version, recommendation version and reviewer identity.

## RISK-005
Registry tool must independently verify authenticated caller, current evidence digest, policy and recommendation versions, all required approvals and no blocking findings; reject stale or absent approvals.

## RISK-006
Record every state transition and tool decision with case ID, run ID, event ID, timestamp, actor, outcome and rule references; never log tax tokens or document contents.
