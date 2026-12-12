# AI Platform Portal

The Streamlit app is at `src/app.py` and runs locally for development and
demos. It provides Cognito sign-in, Home, and Agent Catalog. Risk & Compliance
contains vendor case submission, Human Approvals, and Assessment Review.
Navigation for later platform capabilities still has placeholders.

## Run locally

From the monorepo root:

```sh
enterprise-agentic-ai-platform/.venv/bin/python -m pip install -r enterprise-agentic-ai-platform/ai-platform-portal/requirements.txt
enterprise-agentic-ai-platform/.venv/bin/python -m pip install -e enterprise-agentic-ai-platform/ai-agent-risk
enterprise-agentic-ai-platform/.venv/bin/python -m streamlit run enterprise-agentic-ai-platform/ai-platform-portal/src/app.py
```

Configure these values from the `AiPlatformFoundation` CloudFormation outputs:

- `COGNITO_HOSTED_UI_DOMAIN`: output `CognitoHostedUiDomain`
- `COGNITO_CLIENT_ID`: output `CognitoUserPoolClientId`
- `COGNITO_IDENTITY_POOL_ID`: output `CognitoIdentityPoolId`
- `COGNITO_CALLBACK_URL`: registered portal callback URL

For the current local deployment:

```sh
export COGNITO_HOSTED_UI_DOMAIN="https://enterprise-agentic-ai-platform-988807-us-east-1.auth.us-east-1.amazoncognito.com"
export COGNITO_ISSUER_URL="https://cognito-idp.us-east-1.amazonaws.com/us-east-1_vaIrhnd66"
export COGNITO_CLIENT_ID="1k4re1tlasmsu9ata0s87okp6q"
export COGNITO_USER_POOL_ID="us-east-1_vaIrhnd66"
export COGNITO_IDENTITY_POOL_ID="<CognitoIdentityPoolId output>"
export COGNITO_CALLBACK_URL="http://localhost:8501"
export RISK_CASE_INTAKE_URL="<RiskCaseIntakeUrl output>"
export RISK_APPCONFIG_APPLICATION_ID="<RiskAppConfigApplicationId output from AiAgentRiskStorage>"
export RISK_APPCONFIG_ENVIRONMENT_ID="<RiskAppConfigEnvironmentId output from AiAgentRiskStorage>"
export RISK_APPCONFIG_PROFILE_ID="<RiskAppConfigProfileId output from AiAgentRiskStorage>"
export PORTAL_APPCONFIG_APPLICATION_ID="<PortalAppConfigApplicationId output>"
export PORTAL_APPCONFIG_ENVIRONMENT_ID="<PortalAppConfigEnvironmentId output>"
export PORTAL_APPCONFIG_CATALOG_PROFILE_ID="<PortalAppConfigCatalogProfileId output>"
```

Risk case submission, workflow grants, analyst review, and approval are
documented in the [Risk project guide](../ai-agent-risk/README.md). Deployment
and AppConfig ownership are covered in the [Risk infrastructure guide](../ai-agent-risk/infrastructure/README.md).

Open the portal at exactly `http://localhost:8501`; Cognito requires the
callback URL to match an app-client callback. The deployed AppConfig
`PortalCatalog` profile is seeded from `config/portal_catalog.json`, the
repository source for role labels and catalog entries. Edit that file and
redeploy the catalog stack to publish changes. Catalog entries are
informational; they are not callable runtimes yet.

The portal catalog belongs to `AiPlatformPortalConfig`. Deploy it with:

```sh
cd enterprise-agentic-ai-platform/ai-platform-portal/infrastructure
source ../../.venv/bin/activate
python -m pip install -r requirements.txt
cdk deploy AiPlatformPortalConfig
```

The AWS identity used to run the portal must be allowed to call
`appconfig:StartConfigurationSession` and
`appconfig:GetLatestConfiguration` for both projects' profiles. The portal
caches settings for one minute.

Role labels and catalog filtering are UI behavior. Cognito groups are seeded
from `sample-data/personas/users.json`; case-level authorization is enforced
by the risk case API using the `RiskSettings` profile. Other agents and tools
need their own backend authorization before they are connected.
