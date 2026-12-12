"""Shared identity and configuration resources for the AI platform."""

import json
from pathlib import Path

from aws_cdk import CfnJson, CfnOutput, RemovalPolicy, Stack
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_iam as iam
from constructs import Construct



class FoundationStack(Stack):
    """Foundation stack for shared identity and configuration resources."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        user_pool = cognito.UserPool(
            self,
            "PlatformUsers",
            user_pool_name="enterprise-agentic-ai-platform-users",
            self_sign_up_enabled=True,
            sign_in_aliases=cognito.SignInAliases(email=True),
            sign_in_case_sensitive=False,
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=True),
                given_name=cognito.StandardAttribute(required=True, mutable=True),
                family_name=cognito.StandardAttribute(required=True, mutable=True),
            ),
            password_policy=cognito.PasswordPolicy(
                min_length=6,
                require_lowercase=False,
                require_uppercase=False,
                require_digits=False,
                require_symbols=False,
            ),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            removal_policy=RemovalPolicy.RETAIN,
        )

        app_client = user_pool.add_client(
            "PortalAppClient",
            user_pool_client_name="enterprise-agentic-ai-platform-portal",
            generate_secret=False,
            o_auth=cognito.OAuthSettings(
                flows=cognito.OAuthFlows(authorization_code_grant=True),
                scopes=[cognito.OAuthScope.OPENID, cognito.OAuthScope.EMAIL, cognito.OAuthScope.PROFILE],
                callback_urls=["http://localhost:8501"],
                logout_urls=["http://localhost:8501"],
            ),
            auth_flows=cognito.AuthFlow(user_srp=True),
            prevent_user_existence_errors=True,
            enable_token_revocation=True,
        )

        domain_prefix = "enterprise-agentic-ai-platform"
        if self.account and self.region:
            domain_prefix = f"enterprise-agentic-ai-platform-{self.account[-6:]}-{self.region}"
        user_pool.add_domain(
            "PortalManagedDomain",
            cognito_domain=cognito.CognitoDomainOptions(domain_prefix=domain_prefix),
        )

        identity_pool = cognito.CfnIdentityPool(
            self,
            "PlatformIdentityPool",
            identity_pool_name="enterprise-agentic-ai-platform",
            allow_unauthenticated_identities=False,
            cognito_identity_providers=[
                cognito.CfnIdentityPool.CognitoIdentityProviderProperty(
                    client_id=app_client.user_pool_client_id,
                    provider_name=f"cognito-idp.{self.region}.amazonaws.com/{user_pool.user_pool_id}",
                    server_side_token_check=True,
                )
            ],
        )

        personas_path = Path(__file__).resolve().parents[3] / "sample-data" / "personas" / "users.json"
        sample_users = json.loads(personas_path.read_text(encoding="utf-8"))
        group_names = sorted({sample_user["group"] for sample_user in sample_users})
        group_roles = {}
        for group_name in group_names:
            role_name = f"EnterpriseAi{group_name}Role"
            role = iam.Role(
                self,
                f"{group_name}IdentityRole",
                role_name=role_name,
                assumed_by=iam.FederatedPrincipal(
                    "cognito-identity.amazonaws.com",
                    {
                        "StringEquals": {
                            "cognito-identity.amazonaws.com:aud": identity_pool.ref
                        },
                        "ForAnyValue:StringLike": {
                            "cognito-identity.amazonaws.com:amr": "authenticated"
                        },
                    },
                    "sts:AssumeRoleWithWebIdentity",
                ),
            )
            group_roles[group_name] = role

        default_role = iam.Role(
            self,
            "AuthenticatedDefaultRole",
            role_name="EnterpriseAiAuthenticatedDefaultRole",
            assumed_by=iam.FederatedPrincipal(
                "cognito-identity.amazonaws.com",
                {
                    "StringEquals": {
                        "cognito-identity.amazonaws.com:aud": identity_pool.ref
                    },
                    "ForAnyValue:StringLike": {
                        "cognito-identity.amazonaws.com:amr": "authenticated"
                    },
                },
                "sts:AssumeRoleWithWebIdentity",
            ),
        )

        approval_group_resources = {}
        for group_name, group_role in group_roles.items():
            approval_group_resources[group_name] = cognito.CfnUserPoolGroup(
                self,
                f"{group_name}Group",
                group_name=group_name,
                user_pool_id=user_pool.user_pool_id,
                description=f"Enterprise Agentic AI Platform {group_name} role",
                role_arn=group_role.role_arn,
            )

        provider_key = (
            f"cognito-idp.{self.region}.amazonaws.com/{user_pool.user_pool_id}:"
            f"{app_client.user_pool_client_id}"
        )
        role_mappings = CfnJson(
            self,
            "IdentityProviderRoleMappings",
            value={
                provider_key: {
                    "Type": "Token",
                    "AmbiguousRoleResolution": "Deny",
                }
            },
        )
        role_attachment = cognito.CfnIdentityPoolRoleAttachment(
            self,
            "IdentityPoolRoleMapping",
            identity_pool_id=identity_pool.ref,
            roles={"authenticated": default_role.role_arn},
            role_mappings=role_mappings.value,
        )
        for sample_user in sample_users:
            username = sample_user["username"]
            email = f"{username}@example.invalid"
            group_name = sample_user["group"]
            resource_id = sample_user["sub"].title().replace("-", "")
            user = cognito.CfnUserPoolUser(
                self,
                f"{resource_id}User",
                user_pool_id=user_pool.user_pool_id,
                username=email,
                message_action="SUPPRESS",
                user_attributes=[
                    cognito.CfnUserPoolUser.AttributeTypeProperty(name="email", value=email),
                    cognito.CfnUserPoolUser.AttributeTypeProperty(name="email_verified", value="true"),
                    cognito.CfnUserPoolUser.AttributeTypeProperty(name="given_name", value=username.split(".")[0]),
                    cognito.CfnUserPoolUser.AttributeTypeProperty(name="family_name", value=username.split(".")[-1]),
                ],
            )
            attachment = cognito.CfnUserPoolUserToGroupAttachment(
                self,
                f"{resource_id}GroupAssignment",
                user_pool_id=user_pool.user_pool_id,
                username=email,
                group_name=group_name,
            )
            attachment.add_resource_dependency(user)
            attachment.add_resource_dependency(approval_group_resources[group_name])


        CfnOutput(self, "CognitoUserPoolId", value=user_pool.user_pool_id)
        CfnOutput(self, "CognitoUserPoolClientId", value=app_client.user_pool_client_id)
        CfnOutput(self, "CognitoIdentityPoolId", value=identity_pool.ref)
        CfnOutput(
            self,
            "CognitoIssuerUrl",
            value=f"https://cognito-idp.{self.region}.amazonaws.com/{user_pool.user_pool_id}",
        )
        CfnOutput(
            self,
            "CognitoHostedUiDomain",
            value=f"https://{domain_prefix}.auth.{self.region}.amazoncognito.com",
        )
