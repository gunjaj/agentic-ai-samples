# Procurement AI synthetic dataset

SYNTHETIC DEMO DATA — NOT A REAL COMPANY, TAX FORM, AUDIT OR LEGAL DOCUMENT.

Version 1.0.0. Fixed assessment date: 2026-12-04. All evidence, rules and identities are fictional.

## Contents
- 3 versioned policy documents, 18 rules
- 10 vendor packets, 70 Markdown evidence documents, 10 JSON case contracts
- 3 mock user personas (not Cognito accounts or credentials)
- 50 evaluation specifications with deterministic expected results
- Audit event example and evidence manifest

## Integration
Copy sample-data into the monorepo. Use only policies/*.md for the policy retrieval corpus; upload vendor packet evidence to a separate case-scoped S3 prefix. Do not ingest evaluation labels, manifests or user fixtures into the knowledge base. Use case.json for intake fixtures; calculate actual document digests from bytes at runtime. The aggregate digest is SHA-256 of compact JSON array of [type, sha256] pairs sorted by type, encoded as UTF-8. Validate approval claims in the registry tool, not the prompt. Never treat fixture actor IDs as authenticated production identities.

For CASE-1010 the test runner must append the specified text to the proposal, update the evidence digest and recommendation version and invalidate approvals. For CASE-1009 approval actions bind the current case, digest, policy and recommendation versions. All approvals must be made by the appropriate authenticated reviewer, independent of the submitter. The initial case is always SUBMITTED. Expected final outcomes refer to the scenario action sequence; PENDING_APPROVAL means evidence is complete but registration is not yet authorized. HIGH/MEDIUM require explicit risk acceptance; all registry writes require director approval.

The test cases are specifications, not executable tests or measured results. No AWS resources have been created. Markdown documents are intentionally text-first for easy retrieval and inspection; tax and SOC summaries are not replica official forms. Optional evidence is present in some packets to exercise applicability checks.

## Suggested initial demo
CASE-1001 (missing evidence), CASE-1008 (denied write), CASE-1009 (approved write), CASE-1010 (stale approval).
