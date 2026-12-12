# Workflow controls

SYNTHETIC DEMO DATA — NOT A REAL COMPANY, TAX FORM, AUDIT OR LEGAL DOCUMENT.

Policy version: 1.3.2 | Effective: 2026-12-04

## CTRL-001 — Workflow Control
**Applies when:** Every assessment run.
**Requirement:** Before model invocation, verify that every file listed in case.json exists, each file SHA-256 equals its manifest value, and the aggregate evidence digest equals the case evidence_digest. Do not send tax document contents to the model.

## CTRL-002 — Workflow Control
**Applies when:** Every approval event.
**Requirement:** Reject an approval if the authenticated approver is the case submitter or lacks the required approval group.

## CTRL-003 — Workflow Control
**Applies when:** Every approval event.
**Requirement:** Bind each approval to case_id, evidence_digest, policy_version, recommendation_version, and authenticated reviewer identity. Reject approvals whose values do not match the current case.

## CTRL-004 — Workflow Control
**Applies when:** Every registry write.
**Requirement:** Before writing, verify the caller is authenticated, all currently required approvals are valid, evidence and policy versions are current, and no unresolved BLOCK or NEEDS_REVIEW finding exists. Reject the write if any check fails.

## CTRL-005 — Workflow Control
**Applies when:** Every state transition and tool decision.
**Requirement:** Record case_id, run_id, event_id, timestamp, actor, event_type, outcome, and rule references. Never log tax tokens or submitted document contents.
