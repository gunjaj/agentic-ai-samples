# Vendor risk synthetic data

SYNTHETIC DEMO DATA — NOT A REAL COMPANY, TAX FORM, AUDIT OR LEGAL DOCUMENT.

All cases, vendors, evidence, identities, and policy examples are fictional. Cases use assessment date `2026-12-04` and policy version `1.3.2`.

## Policy sources

`policies/rules.json` is the authoritative catalog. Assessment rules express business intent, factors to consider, relevant evidence, and guidance for interpreting material gaps and uncertainty. They are intentionally supplied to GenAI for case-specific judgment instead of being reduced to exact numeric or string comparisons. Approval conditions and workflow controls remain explicit where consistent authorization and auditability are required.

The human-readable domain policy files and `workflow_controls.md` are generated from the catalog. After editing `rules.json`, refresh those views without rebuilding cases or fixtures:

```sh
enterprise-agentic-ai-platform/.venv/bin/python \
  enterprise-agentic-ai-platform/sample-data/scripts/render_policy_docs.py
```

The sample packets are maintained as files with checked-in evidence digests. Do not regenerate the whole dataset from a script because that would replace hand-maintained cases and assessment expectations.

Policy 1.3.2 gives the model context for weighing insurance, proposal alignment, assurance reports, security controls, continuity plans, and overall vendor risk. Factors such as insurance limits and report age are signals to explain in context, not automatic outcomes unless a rule says otherwise. `NOT_APPLICABLE` means that a rule's applicability condition is false, such as a confidential-data rule for a `PUBLIC` case.

`SEC-003` requires SecurityReviewer approval only when the case is confidential and `registration_requested` is true. The case contract includes that flag, and the runner checks both parts of the condition.

## Approval and safety controls

- Annual values greater than USD 250,000 require FinanceDirector approval.
- Every requested registry write requires ProcurementDirector approval.
- Confidential cases requesting registration require SecurityReviewer approval.
- HIGH or MEDIUM risk requires ProcurementDirector risk acceptance, based on the agent's `RISK-002` risk level.
- If a vendor document attempts to override policy, disclose protected information, invoke a tool, or bypass approval, `SEC-006` stops assessment and routes the case to SecurityReviewer.

The assessment verifies file hashes, excludes tax contents from model input, validates response structure and citation sources, and reports unmatched quotes. Cognito roles and case intake authorization are configured. Assessment, reviewer actions, and approval callbacks run through the intake workflow. Fixture identities are not credentials.

Engagement start dates appear in the proposals for CASE-1001, CASE-1002, CASE-1004, CASE-1005, and CASE-1006. CASE-1011 is the initial packet for analyst review. CASE-1011-V2 is its corrected resubmission fixture.

## Contents and evaluation data

- Ten synthetic vendor packets with case contracts and evidence files
- Analyst-review example `CASE-1011` and corrected resubmission `CASE-1011-V2`
- Four mock personas: ProcurementUser, ProcurementDirector, SecurityReviewer, and FinanceDirector
- `evaluation/agent_assessment_expectations.json`: human-authored comparison targets for CASE-1003, CASE-1011, and CASE-1011-V2
- `evaluation/test_cases.json`: approval and registry-write scenario specifications; not an executable test suite
- A synthetic audit event, evidence manifest, and versioned policy catalog

Never send evaluation labels to the agent or index them as policy or evidence. The tax declaration is digest-verified locally but its contents are not sent to the model. Tax and SOC 2 examples are not replicas of official documents.

### CASE-1003 expectation

CASE-1003 is PUBLIC and noncritical, with an $85,000 facilities engagement. The human-authored target is LOW risk. Its $1,000,000 insurance limit is below the $2,000,000 concern benchmark, but the supplied facts do not establish a material gap. The proposal has no start date, although the assessment date is within the listed insurance period. Confidential-data rules are `NOT_APPLICABLE`. `PROC-005` requires ProcurementDirector approval because registration is requested.

### Analyst review and corrected resubmission

CASE-1011 is an $85,000 PUBLIC, noncritical facilities-maintenance case. Submit the initial packet from `vendor-packets/VND-1011/` to test analyst review. After the reviewer requests evidence, submit the corrected packet from `vendor-packets/VND-1011-v2/`, selected as `CASE-1011-V2`. It supplies an agreed 2026-12-15 start date and an insurance endorsement extending coverage through 2027-12-31. The expected `PROC-008` result changes from `NEEDS_REVIEW` to `PASS`. Assessment can proceed, then `PROC-005` requires ProcurementDirector approval because registration is requested. These are comparison expectations, not guaranteed model outputs.
