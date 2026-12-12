"""Typed response models used to request structured output from Strands."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EvidenceCitation(BaseModel):
    """A verifiable quote from a document submitted with the case."""

    model_config = ConfigDict(extra="forbid")

    document_type: str
    document_path: str
    quote: str


class AssessmentFinding(BaseModel):
    """One policy rule disposition and its supporting evidence."""

    model_config = ConfigDict(extra="forbid")

    rule_id: str
    outcome: Literal["PASS", "BLOCK", "NEEDS_REVIEW", "NOT_APPLICABLE"]
    evidence: list[EvidenceCitation]
    rationale: str = Field(max_length=1024)
    needs_analyst_review: bool


class AssessmentResultFinding(AssessmentFinding):
    """A finding with the requirement copied from the policy catalog."""

    requirement: str


class ApprovalRequirement(BaseModel):
    """A policy-required approval that must be collected by the workflow."""

    model_config = ConfigDict(extra="forbid")

    group: Literal["ProcurementDirector", "FinanceDirector", "SecurityReviewer"]
    rule_id: str
    required_action: str = Field(max_length=120)
    rationale: str = Field(max_length=120)


class AssessmentDecision(BaseModel):
    """Code-derived overall assessment state and outstanding human actions."""

    model_config = ConfigDict(extra="forbid")

    outcome: Literal[
        "HOLD",
        "NEEDS_ANALYST_REVIEW",
        "PENDING_APPROVAL",
        "CLEAR",
    ]
    review_required: bool
    analyst_review_required: bool
    approval_required: bool


class AssessmentOutput(BaseModel):
    """Structured findings and approval requirements returned by the agent."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    policy_version: str
    summary: str = Field(max_length=200)
    risk_level: Literal["LOW", "MEDIUM", "HIGH"]
    findings: list[AssessmentFinding]
    approval_requirements: list[ApprovalRequirement]


class AssessmentResult(AssessmentOutput):
    """Final assessment output including the decision derived by the runner."""

    run_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    started_at: datetime
    evidence_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    findings: list[AssessmentResultFinding]
    citation_warnings: list[str] = Field(default_factory=list)
    decision: AssessmentDecision
