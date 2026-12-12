# AI Agent Risk infrastructure

This CDK app owns the risk agent's Bedrock Guardrail, case storage, and first
authenticated intake path.

## Guardrail

- Blocks prompt attacks on input with high filtering strength.
- Blocks hate, insults, sexual, violence, and misconduct content at medium filtering strength on input and output.
- Anonymizes common personal information on input and output.

The Guardrail screens model requests and responses. The assessment runner validates the structured result locally and saves citation warnings for review.

## Case intake

`AiAgentRiskStorage` creates the risk project's AppConfig application and:

- A private S3 bucket without object versioning for submitted case manifests and evidence.
- An on-demand DynamoDB table for case state, with a status queue index.
- A Cognito-authorized HTTP API for ProcurementUser case submission.
- A Step Functions execution started after each successful intake.
- Retain policies for case data and the table.

Deploy `AiPlatformFoundation` and `AiAgentRiskGuardrail` first. Foundation
creates the Cognito user pool and groups from the configured personas. The
editable source for the `RiskSettings` profile is
`ai-agent-risk/config/risk_settings.json`; it contains both `model_id` and
workflow permissions in the same shape deployed to AppConfig. The intake API
validates the signed-in JWT and reads the `upload` grant from that profile. A
narrowly scoped intake Lambda writes case records and evidence; a separate assessment Lambda reads
the submitted evidence, runs the same Strands assessment and local validation
as the CLI, and saves the result. Step Functions invokes that worker after
intake. The portal does not use the Streamlit host's AWS credentials for AWS
writes.

```sh
source ../../.venv/bin/activate
python -m pip install -r requirements.txt
cdk bootstrap
cd ../../ai-platform-foundation/infrastructure
cdk deploy AiPlatformFoundation
cd ../../ai-agent-risk/infrastructure
cdk deploy AiAgentRiskGuardrail
export COGNITO_ISSUER_URL="<CognitoIssuerUrl output>"
export COGNITO_CLIENT_ID="<CognitoUserPoolClientId output>"
export BEDROCK_GUARDRAIL_ID="<BedrockGuardrailId output>"
export BEDROCK_GUARDRAIL_VERSION="<BedrockGuardrailVersion output>"
cdk deploy AiAgentRiskStorage \
  --parameters AiAgentRiskStorage:CognitoIssuerUrl="$COGNITO_ISSUER_URL" \
  --parameters AiAgentRiskStorage:CognitoUserPoolClientId="$COGNITO_CLIENT_ID" \
  --parameters AiAgentRiskStorage:BedrockGuardrailId="$BEDROCK_GUARDRAIL_ID" \
  --parameters AiAgentRiskStorage:BedrockGuardrailVersion="$BEDROCK_GUARDRAIL_VERSION"
```

`AiAgentRiskStorage` owns one AppConfig application and one `RiskSettings`
profile seeded from `config/risk_settings.json`. The JSON file is the source
maintained in this repository; AppConfig is the runtime copy. To change
settings, edit the JSON and redeploy the stack. Its IDs are outputs of
`AiAgentRiskStorage` for local runs and the portal.

Export the API output for the local portal:

```sh
export RISK_CASE_INTAKE_URL="<RiskCaseIntakeUrl output>"
```

The portal checks each sample file hash and aggregate evidence digest before
submission. The API checks them again, writes a separate S3 prefix and DynamoDB
submission record, then starts the state machine. The assessment worker verifies
the stored evidence again, calls the configured Bedrock model with the
assessment Guardrail, applies the existing response and citation checks, and
saves either the assessment or a review record. Analyst review and approval
wait for task-token callbacks in the same workflow.

The stacks use the account and Region selected by the active AWS credentials
and CDK environment. Export the Guardrail and AppConfig outputs for the local
runner as described in the [Risk project guide](../README.md). After changing
Guardrail configuration, redeploy `AiAgentRiskGuardrail` and use its new
version output. The AWS identity used to run assessments needs permission to
use the Guardrail and invoke the selected Bedrock model.

The assessment Lambda reads the model ID from the deployed AppConfig
`RiskSettings` profile. Its runtime role can read that profile only.
