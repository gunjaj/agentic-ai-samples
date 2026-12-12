# Enterprise Agentic AI Platform

A modular AWS portfolio project for building, governing, and operating enterprise AI agents. A Streamlit portal provides a shared entry point for knowledge assistance, document processing, risk assessments, human approvals, and operational monitoring.

**Status** — Milestones 1 and 2 are complete. The Risk assessment workflow, analyst review and approval flow, and portal assessment review have been verified. Risk and Portal own separate AppConfig applications. Streamlit runs locally for development and demos.

## Monorepo and project responsibilities

This monorepo contains seven projects that together deliver the Enterprise Agentic AI Platform. Each project owns a defined capability. Shared interfaces connect the Streamlit portal, agents, tools, and operational services. AWS CDK infrastructure is co-located under each owning project. Shared identity belongs to `ai-platform-foundation/infrastructure/`; risk model, workflow settings, Guardrail, and case workflow belong to `ai-agent-risk/infrastructure/`; portal catalog settings belong to `ai-platform-portal/infrastructure/`.

| Project | Responsibility | AWS services and tooling |
| --- | --- | --- |
| `ai-platform-foundation` | Shared identity | Amazon Cognito, AWS IAM |
| `ai-platform-portal` | Enterprise AI user experience and catalog configuration | Local Streamlit UI, AWS AppConfig |
| `ai-platform-knowledge` | Document ingestion and knowledge retrieval | Amazon S3, Amazon Bedrock Knowledge Bases, Amazon S3 Vectors |
| `ai-platform-gateway` | Shared tools, discovery, and authorization | AgentCore Gateway, AWS Lambda, MCP, AgentCore Policy |
| `ai-agent-knowledge` | Enterprise knowledge assistant | Strands Agents SDK, AgentCore Runtime, Amazon Bedrock |
| `ai-agent-risk` | Risk assessment, approval workflow, and runtime configuration | Strands Agents SDK, AgentCore Runtime, Amazon Bedrock Guardrails, AWS AppConfig, AWS Step Functions, Amazon DynamoDB |
| `ai-platform-operations` | Centralized evaluation, monitoring, and cost visibility | AgentCore Evaluations, Amazon CloudWatch |

## Delivery plan

| Milestone | Scope | Completion criteria | Status |
| --- | --- | --- | --- |
| 1. Foundation and portal | Deploy the Cognito user pool, configure dev settings, and build the local Streamlit shell. Implement Home and Agent Catalog first. Keep the UI local during development and demos to avoid hosting costs. | A user can sign in to the local dev portal, and the application resolves their role and shows the configured agent catalog. | Complete |
| 2. Risk assessment and approval state | Run the risk agent on vendor documents from S3; use Step Functions and DynamoDB for durable case state and human approvals. | The assessment records cited findings. A case with missing evidence pauses for analyst review, and a case requiring approval waits for the assigned human approver. | Complete |
| 3. Governed tools and registry writes | Connect the vendor registry tool through AgentCore Gateway and enforce approval policy at the tool boundary. | A registry write is denied before required approval, succeeds after approval, and returns the same record on retry. Permitted and denied calls are traceable to an agent and run. | Planned |
| 4. Knowledge assistant | Ingest a small, versioned policy corpus and connect the knowledge agent to retrieval. Use S3 for source documents and S3 Vectors for embeddings. | The assistant answers a policy question with a verifiable document version and section. Document Processing shows ingestion status. | Planned |
| 5. Operations and evaluation | Surface traces, agent health, evaluation results, and cost in AI Operations. | An operator can follow a run from request to outcome and inspect citation accuracy, escalation behavior, latency, and cost per completed request. | Planned |

## Portal and demo

The local portal navigation includes Home, AI Assistant, Document Processing, Risk & Compliance, Agent Catalog, Human Approvals, AI Governance, and AI Operations. The Home view shows registered agents, task success, pending approvals, cost per request, and agent health as those data sources come online. Use empty states until runtime or evaluation data is available.

The end-to-end showcase follows a vendor case from document intake through policy retrieval, risk review, and human approval. It demonstrates the evidence behind the recommendation, the policy decision at the tool boundary, and the trace of the approved action. Use synthetic cases to evaluate missing evidence, unsupported claims, and unauthorized tool calls. Document the pilot owner, success criteria, and cost per completed case as part of the rollout blueprint.
