"""Create the Strands assessment agent with Bedrock Guardrails enabled."""

import os
import sys
from pathlib import Path

from appconfig import load_configuration
from strands import Agent
from strands.models import BedrockModel


RESOURCE_DIR = Path(__file__).resolve().parent
if not (RESOURCE_DIR / "prompts").is_dir():
    RESOURCE_DIR = Path(sys.prefix) / "share" / "enterprise-ai-agent-risk"


def create_assessment_agent():
    """Build an agent and require an explicitly configured Bedrock Guardrail."""
    model_config, _ = load_configuration("RISK_APPCONFIG_PROFILE_ID")
    model_id = model_config["model_id"]
    guardrail_id = os.environ.get("BEDROCK_GUARDRAIL_ID")
    guardrail_version = os.environ.get("BEDROCK_GUARDRAIL_VERSION")

    if not guardrail_id or not guardrail_version:
        raise ValueError(
            "Set BEDROCK_GUARDRAIL_ID and BEDROCK_GUARDRAIL_VERSION. "
            "Assessment calls require a configured Guardrail."
        )

    prompt_path = RESOURCE_DIR / "prompts" / "assessment_agent.md"
    system_prompt = prompt_path.read_text(encoding="utf-8")

    model = BedrockModel(
        model_id=model_id,
        max_tokens=10_000,
        temperature=0.0,
        guardrail_id=guardrail_id,
        guardrail_version=guardrail_version,
        guardrail_trace="enabled",
        guardrail_redact_input=True,
        guardrail_redact_output=True,
    )
    # Keep local demo failures visible instead of waiting through Strands' retry
    # backoff on throttled model calls. AWS SDK-level retries remain enabled.
    return Agent(
        model=model,
        system_prompt=system_prompt,
        callback_handler=None,
        retry_strategy=None,
    )
