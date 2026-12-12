#!/usr/bin/env python3
"""CDK application for the risk assessment agent Guardrail."""

import os

import aws_cdk as cdk

from stacks.guardrail_stack import RiskGuardrailStack
from stacks.risk_storage_stack import RiskStorageStack


app = cdk.App()

RiskGuardrailStack(
    app,
    "AiAgentRiskGuardrail",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION"),
    ),
)

environment = cdk.Environment(
    account=os.getenv("CDK_DEFAULT_ACCOUNT"),
    region=os.getenv("CDK_DEFAULT_REGION"),
)

RiskStorageStack(
    app,
    "AiAgentRiskStorage",
    env=environment,
)

app.synth()
