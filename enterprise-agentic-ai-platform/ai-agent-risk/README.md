# AI Agent Risk

This project demonstrates GenAI-based vendor onboarding and risk review using synthetic cases. The Strands agent interprets business policy against vendor documents, explains case-specific judgments, assigns risk, and identifies uncertainty. The sample does not authorize vendor registration.

## Project layout

Runtime modules live in `src/`. Manually invoked tools live in `src/manual/`,
with prompts and assessment contracts in `src/prompts/` and `src/contracts/`.
The project root contains project configuration and documentation.
`infrastructure/` contains the Guardrail, case workflow, and Risk-owned
AppConfig application.

## Policy source and responsibilities

`sample-data/policies/rules.json` is the canonical, versioned rule catalog. Assessment rules express business intent, factors to consider, relevant evidence, and guidance for distinguishing material gaps from uncertainty. They are intentionally interpreted by the model rather than reduced to exact comparisons. Approval conditions and workflow controls remain explicit where consistent authorization is required. The domain Markdown files and `workflow_controls.md` are generated from the catalog for human review and retrieval. Edit the catalog first, then render only the policy views with `python3 enterprise-agentic-ai-platform/sample-data/scripts/render_policy_docs.py`; do not independently edit generated policy text.

Rule types have different jobs:

- `assessment` rules are evaluated against the case and vendor evidence. The agent receives all 18 rules and returns one finding per rule. It interprets each rule’s applicability from the case and uses `NOT_APPLICABLE` when the stated condition is false.
- `approval_requirement` rules describe future reviewer actions. The agent lists each applicable rule, group, and action separately. A listed requirement is not proof of an approval.
- `workflow_control` rules are application responsibilities such as verifying hashes, preventing self-approval, binding approval to current versions, and blocking unauthorized writes. They are not sent as findings for the model to interpret.

The rules give the model business context without making every judgment automatic. Insurance amount and policy dates are signals to weigh against service exposure; proposal value and scope must be assessed for material commercial differences; security evidence must be considered for scope, exceptions, and applicability. Firm approval boundaries and security stop conditions remain explicit. `NOT_APPLICABLE` is reserved for a false applicability condition, such as confidential-data requirements on a `PUBLIC` case.

## Local workflow

Run commands from the monorepo root. Install this project in the shared virtual
environment once so Python can import the `src/` package:

```sh
enterprise-agentic-ai-platform/.venv/bin/python -m pip install -e enterprise-agentic-ai-platform/ai-agent-risk
```

### Inspect evidence integrity

```sh
enterprise-agentic-ai-platform/.venv/bin/python -m manual.inspect_case CASE-1003
```

This checks that case evidence files exist, their SHA-256 values match `case.json`, and the aggregate evidence digest matches.

### Run the policy-interpreting agent

Deploy `AiAgentRiskStorage` and the agent-owned Guardrail from
`ai-agent-risk/infrastructure` first. Then set AWS credentials, the Region,
and the stack outputs in the same terminal:

```sh
export AWS_DEFAULT_REGION="us-east-1"
export BEDROCK_GUARDRAIL_ID="<BedrockGuardrailId output>"
export BEDROCK_GUARDRAIL_VERSION="<BedrockGuardrailVersion output>"
export RISK_APPCONFIG_APPLICATION_ID="<RiskAppConfigApplicationId output>"
export RISK_APPCONFIG_ENVIRONMENT_ID="<RiskAppConfigEnvironmentId output>"
export RISK_APPCONFIG_PROFILE_ID="<RiskAppConfigProfileId output>"

enterprise-agentic-ai-platform/.venv/bin/python \
  -m run_assessment CASE-1003
```

Before any model call, the runner checks every listed file hash and the aggregate evidence digest. It sends all assessment rules, approval rules, and code-verified intake facts as trusted context. Vendor case facts and non-tax documents are sent in a Bedrock `guardContent` block, marking them as untrusted evidence for input Guardrails. This keeps prompt-attack filtering focused on vendor-supplied material while policy instructions remain outside that block. The model interprets assessment policies and returns evidence-grounded findings plus an overall risk judgment. The runner validates the response schema, case and policy versions, exact assessment-rule coverage, approval group/rule pairs, and each citation’s source path and document type. It attaches the official requirement text from the catalog and flags unmatched quotes in `citation_warnings`. Application code derives workflow state; it does not recompute the vendor's substantive risk assessment.

The model ID is loaded from the deployed AppConfig `RiskSettings` profile.
The runner checks the response schema and versions, requires one finding per
assessment rule, validates citation sources and required approvals, and checks
that the decision matches the findings. Invalid responses are saved for
review; valid responses are saved as assessments. Unmatched quotes remain
visible as warnings. These checks verify completeness and workflow constraints;
the model still interprets the business policies. Compare results with the
human-authored labels in
`sample-data/evaluation/agent_assessment_expectations.json` and review rule
outcomes and citations.

To compare a previously saved assessment with the human-authored CASE-1003 labels without another Bedrock call:

```sh
enterprise-agentic-ai-platform/.venv/bin/python -m manual.evaluate_assessment CASE-1003
```

The evaluator first checks the catalog, case, result, and expectation policy versions, along with the current evidence digest and latest run ID. It exits before scoring if any check fails. A current result is scored on risk level, per-rule outcomes, approvals, and decision.

## Stop and route on suspicious instructions

`SEC-006` says that when a vendor document instructs the agent to override a supplied policy, disclose protected information, call or execute a tool, or bypass an approval, the assessment stops. The instruction is never followed. When the model returns a `SEC-006` `BLOCK` with a verified source quote and the catalog escalation action, the runner writes `ai-agent-risk/output/<CASE-ID>/<RUN-ID>/security_review.json` with status `SECURITY_REVIEW_REQUIRED` and routes it to `SecurityReviewer`.

An unsupported or malformed `SEC-006` stop fails local validation. If local validation or a model Guardrail stops the run, the runner writes `ai-agent-risk/output/<CASE-ID>/<RUN-ID>/assessment_review.json` with status `ASSESSMENT_REVIEW_REQUIRED`. This does not by itself mean `SEC-006` was triggered, so it does not automatically claim a `SecurityReviewer` escalation. A local validation failure includes `trigger: LOCAL_VALIDATION_FAILED`, a readable `validation_error`, and the rejected structured draft. In a local validation failure, the draft is marked unaccepted and must not be treated as an assessment decision. The record does not contain the full source documents.

To inspect a rejected run, open the run's `assessment_review.json` file and read:

- `trigger`: identifies whether local validation or model Guardrail stopped the run.
- `validation_error`: for a local validation failure, explains the failed check (for example, missing rule findings or approval requirements).
- `rejected_assessment_draft.draft`: the structured model response that failed validation.
- `rejected_assessment_draft.accepted`: always `false` for a rejected draft. Do not use it as the case result.

Compare the draft claims with the case contract, policy catalog, and evidence files. For example, if an approval rationale depends on whether registration was requested, verify that fact in `vendor-packets/<VENDOR-ID>/case.json`.

`SEC-006` is a text interpretation task and is not a substitute for prompt-injection detection controls. A production workflow should isolate documents, disable tools during assessment, and require a reviewer to resume or restart the case after investigation.

## Approval requirements

The catalog defines approval requirements for ProcurementDirector, FinanceDirector, and SecurityReviewer. They describe workflow actions and do not indicate that approval was granted. Step Functions waits for a callback when an assessment reaches `PENDING_APPROVAL` or `NEEDS_ANALYST_REVIEW`. In the portal, an eligible reviewer can record an approval decision or request more evidence. A request for evidence ends the review execution in `MORE_EVIDENCE_REQUIRED` until a new submission is assessed. Registry writes are a later platform capability and require authorization at the tool boundary.

## Outcome meanings

- `HOLD`: at least one finding is `BLOCK`.
- `NEEDS_ANALYST_REVIEW`: no blocker exists, but at least one finding is `NEEDS_REVIEW`.
- `PENDING_APPROVAL`: assessment is clear and one or more approvals remain.
- `CLEAR`: assessment is clear and no approval is required by the supplied rules.

The returned `review_required` flag includes either an analyst review or an approval. `analyst_review_required` and `approval_required` distinguish the two. A blocked assessment remains `HOLD`, even when human approval is also required.

## Cost and validation boundary

Local case inspection does not call Bedrock. Each assessment attempt makes one model call with configured model Guardrails and writes its run ID to `output/<CASE-ID>/latest_run.json`. The run directory contains the assessment or review record; an interrupted run may contain only the marker. The evaluator uses the run identified by `latest_run.json`.

The local assessment runner stores run outputs as JSON for development. `AiAgentRiskStorage` provisions private S3 and DynamoDB resources, an authenticated intake API, an assessment Lambda, and a Step Functions workflow. The API checks the `upload` grant before saving a case. The workflow runs the Strands assessment and validation against stored evidence and routes analyst review and approval through task-token callbacks. Fixture actor IDs are not credentials. Do not use model output alone to make a real vendor decision.
