# Enterprise Agentic AI Platform

A modular AWS portfolio project for building, governing, and operating enterprise AI agents. A Streamlit portal provides a shared entry point for knowledge assistance, document processing, risk assessments, human approvals, and operational monitoring.

**Status** — Architecture and delivery plan. The first milestone is the identity foundation and Streamlit portal.

## Monorepo and project responsibilities

This monorepo contains seven projects that together deliver the Enterprise Agentic AI Platform. Each project owns a defined capability. Shared interfaces connect the Streamlit portal, agents, tools, and operational services, while AWS CDK infrastructure lives under `infrastructure/`.

| Project | Responsibility | AWS services and tooling |
| --- | --- | --- |
| `ai-platform-foundation` | Identity, shared configuration, and security foundation | Amazon Cognito, AWS IAM, AWS Systems Manager Parameter Store |
| `ai-platform-portal` | Enterprise AI user experience | Streamlit, Amazon ECS on AWS Fargate, Application Load Balancer |
| `ai-platform-knowledge` | Document ingestion and knowledge retrieval | Amazon S3, Amazon Bedrock Knowledge Bases, Amazon S3 Vectors |
| `ai-platform-gateway` | Shared tools, discovery, and authorization | AgentCore Gateway, AWS Lambda, MCP, AgentCore Policy |
| `ai-agent-knowledge` | Enterprise knowledge assistant | Strands Agents SDK, AgentCore Runtime, Amazon Bedrock |
| `ai-agent-risk` | Multi-agent risk assessment and approval workflow | Strands Agents SDK, AgentCore Runtime, AWS Step Functions, Amazon DynamoDB |
| `ai-platform-operations` | Centralized evaluation, monitoring, and cost visibility | AgentCore Evaluations, Amazon CloudWatch |

## Delivery plan

| Milestone | Scope | Completion criteria |
| --- | --- | --- |
| 1. Foundation and portal | Set up the CDK entry point, dev configuration, identity stack, and Streamlit shell. Implement Home and Agent Catalog first. | A user can sign in to the dev portal, and the application resolves their role and shows the configured agent catalog. |
| 2. Knowledge assistant | Ingest a small, versioned policy corpus and connect the knowledge agent to retrieval. Use S3 for source documents and S3 Vectors for embeddings. | The assistant answers a policy question with a verifiable document version and section. Document Processing shows ingestion status. |
| 3. Governed tools | Connect the first business tool through AgentCore Gateway and capture policy decisions. | A permitted call succeeds, an unauthorized call is denied, and both decisions can be traced to an agent and a run. |
| 4. Risk and approvals | Use vendor onboarding as the reference workflow. Add risk assessment, durable case state, and human approval. | A case pauses when evidence is missing. The registry denies a write before approval, accepts the approved action, and returns the same record on retry. |
| 5. Operations and evaluation | Surface traces, agent health, evaluation results, and cost in AI Operations. | An operator can follow a run from request to outcome and inspect citation accuracy, escalation behavior, latency, and cost per completed request. |

## Portal and demo

The portal navigation includes Home, AI Assistant, Document Processing, Risk & Compliance, Agent Catalog, Human Approvals, AI Governance, and AI Operations. The Home view shows registered agents, task success, pending approvals, cost per request, and agent health as those data sources come online. Use empty states until runtime or evaluation data is available.

The end-to-end showcase follows a vendor case from document intake through policy retrieval, risk review, and human approval. It demonstrates the evidence behind the recommendation, the policy decision at the tool boundary, and the trace of the approved action. Use synthetic cases to evaluate missing evidence, unsupported claims, and unauthorized tool calls. Document the pilot owner, success criteria, and cost per completed case as part of the rollout blueprint.
