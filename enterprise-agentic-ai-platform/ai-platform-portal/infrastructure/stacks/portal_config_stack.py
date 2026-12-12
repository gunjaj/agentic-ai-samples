"""AppConfig profile owned by the platform portal."""

import json
from pathlib import Path

from aws_cdk import CfnOutput, Stack, aws_appconfig as appconfig
from constructs import Construct


class PortalConfigStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        portal_dir = Path(__file__).resolve().parents[2]
        catalog = json.loads(
            (portal_dir / "config" / "portal_catalog.json").read_text(encoding="utf-8")
        )
        application = appconfig.CfnApplication(
            self, "Application", name="AiPlatformPortal"
        )
        environment = appconfig.CfnEnvironment(
            self,
            "Development",
            application_id=application.ref,
            name="Development",
        )
        profile = appconfig.CfnConfigurationProfile(
            self,
            "CatalogProfile",
            application_id=application.ref,
            location_uri="hosted",
            name="PortalCatalog",
            type="AWS.Freeform",
        )
        version = appconfig.CfnHostedConfigurationVersion(
            self,
            "CatalogVersion",
            application_id=application.ref,
            configuration_profile_id=profile.ref,
            content=json.dumps(catalog, separators=(",", ":")),
            content_type="application/json",
            version_label="initial-v1",
        )
        deployment = appconfig.CfnDeployment(
            self,
            "CatalogDeployment",
            application_id=application.ref,
            configuration_profile_id=profile.ref,
            configuration_version=version.ref,
            deployment_strategy_id="AppConfig.AllAtOnce",
            environment_id=environment.ref,
        )
        deployment.add_resource_dependency(version)
        deployment.add_resource_dependency(environment)

        CfnOutput(
            self,
            "PortalAppConfigApplicationId",
            key="PortalAppConfigApplicationId",
            value=application.ref,
        )
        CfnOutput(
            self,
            "PortalAppConfigEnvironmentId",
            key="PortalAppConfigEnvironmentId",
            value=environment.ref,
        )
        CfnOutput(
            self,
            "PortalAppConfigCatalogProfileId",
            key="PortalAppConfigCatalogProfileId",
            value=profile.ref,
        )
