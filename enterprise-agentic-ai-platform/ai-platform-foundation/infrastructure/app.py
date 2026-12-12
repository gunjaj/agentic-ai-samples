#!/usr/bin/env python3
"""CDK application for shared platform foundation resources."""

import os

import aws_cdk as cdk

from stacks.foundation_stack import FoundationStack


app = cdk.App()

FoundationStack(
    app,
    "AiPlatformFoundation",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION"),
    ),
)

app.synth()
