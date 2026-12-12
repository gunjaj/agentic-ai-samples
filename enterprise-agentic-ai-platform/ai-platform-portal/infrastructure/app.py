#!/usr/bin/env python3
"""CDK application for portal runtime configuration."""

import os

import aws_cdk as cdk

from stacks.portal_config_stack import PortalConfigStack


app = cdk.App()

PortalConfigStack(
    app,
    "AiPlatformPortalConfig",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION"),
    ),
)

app.synth()
