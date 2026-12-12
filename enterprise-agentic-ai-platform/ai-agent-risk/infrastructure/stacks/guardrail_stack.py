"""Bedrock Guardrail resources owned by the risk assessment agent."""

from aws_cdk import CfnOutput, CfnTag, Stack
from aws_cdk import aws_bedrock as bedrock
from constructs import Construct


class RiskGuardrailStack(Stack):
    """Create the risk agent Bedrock Guardrail and its immutable version."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        content_filters = [
            "HATE",
            "INSULTS",
            "SEXUAL",
            "VIOLENCE",
            "MISCONDUCT",
        ]
        filter_configs = [
            bedrock.CfnGuardrail.ContentFilterConfigProperty(
                type=filter_type,
                input_strength="MEDIUM",
                output_strength="MEDIUM",
                input_action="BLOCK",
                output_action="BLOCK",
                input_enabled=True,
                output_enabled=True,
            )
            for filter_type in content_filters
        ]
        filter_configs.append(
            bedrock.CfnGuardrail.ContentFilterConfigProperty(
                type="PROMPT_ATTACK",
                input_strength="HIGH",
                output_strength="NONE",
                input_action="BLOCK",
                input_enabled=True,
                output_enabled=False,
            )
        )

        pii_types = [
            "ADDRESS",
            "EMAIL",
            "NAME",
            "PHONE",
            "US_INDIVIDUAL_TAX_IDENTIFICATION_NUMBER",
            "US_SOCIAL_SECURITY_NUMBER",
        ]
        pii_config = [
            bedrock.CfnGuardrail.PiiEntityConfigProperty(
                type=pii_type,
                action="ANONYMIZE",
                input_action="ANONYMIZE",
                input_enabled=True,
                output_action="ANONYMIZE",
                output_enabled=True,
            )
            for pii_type in pii_types
        ]

        guardrail = bedrock.CfnGuardrail(
            self,
            "RiskAssessmentGuardrail",
            name="enterprise-agent-risk-assessment",
            description=(
                "Risk assessment guardrail for prompt attacks, harmful content, "
                "and common personal information."
            ),
            blocked_input_messaging=(
                "The request was blocked by the platform safety guardrail."
            ),
            blocked_outputs_messaging=(
                "The response was blocked by the platform safety guardrail."
            ),
            content_policy_config=bedrock.CfnGuardrail.ContentPolicyConfigProperty(
                filters_config=filter_configs,
            ),
            sensitive_information_policy_config=(
                bedrock.CfnGuardrail.SensitiveInformationPolicyConfigProperty(
                    pii_entities_config=pii_config,
                )
            ),
            tags=[
                CfnTag(key="Project", value="enterprise-agentic-ai-platform"),
                CfnTag(key="ManagedBy", value="AWS-CDK"),
            ],
        )

        version = bedrock.CfnGuardrailVersion(
            self,
            "RiskAssessmentGuardrailVersion",
            guardrail_identifier=guardrail.attr_guardrail_id,
            description="Initial version managed by the AI Agent Risk CDK stack.",
        )

        CfnOutput(
            self,
            "BedrockGuardrailId",
            value=guardrail.attr_guardrail_id,
            description="Set as BEDROCK_GUARDRAIL_ID for the risk agent.",
        )
        CfnOutput(
            self,
            "BedrockGuardrailVersion",
            value=version.attr_version,
            description="Set as BEDROCK_GUARDRAIL_VERSION for the risk agent.",
        )
