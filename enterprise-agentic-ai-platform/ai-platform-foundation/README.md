# AI Platform Foundation

This CDK stack provisions shared Cognito resources. The
Bedrock Guardrail used by the risk assessment agent is owned by
`ai-agent-risk/infrastructure`.

## Cognito setup

The stack creates an email-based user pool with verified email addresses,
required given and family names, a public app client for browser sign-in, a
Cognito managed sign-in domain, and an identity pool for temporary AWS
credentials. Cognito group membership selects an IAM role. Self-service sign-up
is enabled. The four demo personas from `sample-data/personas/users.json` are seeded into their
corresponding groups. Their sign-in emails are `analyst.demo@example.invalid`,
`director.demo@example.invalid`, `security.demo@example.invalid`, and
`finance.demo@example.invalid`.
Set each demo user’s password after deployment with the AWS CLI or a
local setup script. Passwords are not stored in the template or repository.

The app client uses SRP authentication and has no client secret, which is
appropriate for a browser application. The pool accepts passwords of at least
six characters, with no required letter case, digit, or symbol classes. Cognito
requires a minimum length of six, so it cannot be set to zero. The user pool is retained if the stack
is deleted to avoid accidental account loss.

## Deploy

Prerequisites: Python, AWS CDK CLI 2.1149.0 or newer, AWS credentials, and an
AWS account and Region where Amazon Cognito is available.

From the `infrastructure/` directory, use the monorepo virtual environment and deploy:

```sh
source ../../.venv/bin/activate
python -m pip install -r requirements.txt
cdk bootstrap
cdk deploy
```

The stack uses the account and Region selected by the active AWS credentials
and CDK environment. It outputs the Cognito identifiers needed by the portal
and risk workflow. After
deployment, set the sample-user passwords and sign in to verify the accounts.
For example, set a permanent password with `aws cognito-idp
admin-set-user-password --user-pool-id <pool-id> --username
analyst.demo@example.invalid --password <chosen-password> --permanent`. The
`--permanent` option prevents a forced password change at first sign-in. The
password must satisfy Cognito’s six-character minimum.

Cognito groups are generated from the personas in
`sample-data/personas/users.json`. Cognito group roles do not grant direct
case-store access. The risk case service checks action grants on every read
and write before it accesses S3 or DynamoDB. The risk and portal projects each
own one AppConfig application and one settings profile in their own stacks.
