"""Read the latest deployed application configuration from AWS AppConfig."""

import json
import os

import boto3


def load_configuration(
    profile_variable,
    application_variable="RISK_APPCONFIG_APPLICATION_ID",
    environment_variable="RISK_APPCONFIG_ENVIRONMENT_ID",
):
    client = boto3.client("appconfigdata")
    session = client.start_configuration_session(
        ApplicationIdentifier=os.environ[application_variable],
        EnvironmentIdentifier=os.environ[environment_variable],
        ConfigurationProfileIdentifier=os.environ[profile_variable],
        RequiredMinimumPollIntervalInSeconds=15,
    )
    response = client.get_latest_configuration(
        ConfigurationToken=session["InitialConfigurationToken"]
    )
    content = response["Configuration"].read()
    if not content:
        raise ValueError(f"AppConfig returned no content for {profile_variable}.")
    return json.loads(content), response.get("VersionLabel")
