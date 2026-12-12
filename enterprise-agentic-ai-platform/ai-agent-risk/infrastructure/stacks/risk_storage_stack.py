"""Risk workflow, runtime configuration, and case storage resources."""

import json
from pathlib import Path

from aws_cdk import BundlingOptions, CfnOutput, CfnParameter, Duration, Fn, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigwv2
from aws_cdk import aws_apigatewayv2_authorizers as apigwv2_authorizers
from aws_cdk import aws_apigatewayv2_integrations as apigwv2_integrations
from aws_cdk import aws_appconfig as appconfig
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_stepfunctions as sfn
from aws_cdk import aws_stepfunctions_tasks as sfn_tasks
from constructs import Construct


class RiskStorageStack(Stack):
    """Private S3 evidence bucket and queryable DynamoDB case index."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        bucket = s3.Bucket(
            self,
            "VendorCaseDocuments",
            bucket_name=None,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            versioned=False,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            removal_policy=RemovalPolicy.RETAIN,
        )

        cases = dynamodb.Table(
            self,
            "RiskCases",
            table_name="enterprise-agent-risk-cases",
            partition_key=dynamodb.Attribute(
                name="PK", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="SK", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=False,
            ),
            removal_policy=RemovalPolicy.RETAIN,
        )
        cases.add_global_secondary_index(
            index_name="CaseStatusIndex",
            partition_key=dynamodb.Attribute(
                name="GSI1PK", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="GSI1SK", type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        issuer_url = CfnParameter(
            self,
            "CognitoIssuerUrl",
            description="CognitoIssuerUrl output from AiPlatformFoundation",
            type="String",
        )
        client_id = CfnParameter(
            self,
            "CognitoUserPoolClientId",
            description="CognitoUserPoolClientId output from AiPlatformFoundation",
            type="String",
        )
        guardrail_id = CfnParameter(
            self,
            "BedrockGuardrailId",
            description="BedrockGuardrailId output from AiAgentRiskGuardrail",
            type="String",
        )
        guardrail_version = CfnParameter(
            self,
            "BedrockGuardrailVersion",
            description="BedrockGuardrailVersion output from AiAgentRiskGuardrail",
            type="String",
        )
        appconfig_application = appconfig.CfnApplication(
            self, "RiskAppConfig", name="AiAgentRisk"
        )
        appconfig_environment = appconfig.CfnEnvironment(
            self,
            "RiskDevelopment",
            application_id=appconfig_application.ref,
            name="Development",
        )
        settings_path = Path(__file__).resolve().parents[2] / "config" / "risk_settings.json"
        risk_settings = json.loads(settings_path.read_text(encoding="utf-8"))
        settings_profile = appconfig.CfnConfigurationProfile(
            self,
            "RiskSettingsProfile",
            application_id=appconfig_application.ref,
            location_uri="hosted",
            name="RiskSettings",
            type="AWS.Freeform",
        )
        settings_version = appconfig.CfnHostedConfigurationVersion(
            self,
            "RiskSettingsVersion",
            application_id=appconfig_application.ref,
            configuration_profile_id=settings_profile.ref,
            content=json.dumps(risk_settings, separators=(",", ":")),
            content_type="application/json",
        )
        deployment = appconfig.CfnDeployment(
            self,
            "RiskSettingsDeployment",
            application_id=appconfig_application.ref,
            configuration_profile_id=settings_profile.ref,
            configuration_version=settings_version.ref,
            deployment_strategy_id="AppConfig.AllAtOnce",
            environment_id=appconfig_environment.ref,
        )
        deployment.add_resource_dependency(settings_version)
        deployment.add_resource_dependency(appconfig_environment)

        def appconfig_resource(profile_id):
            return Fn.join("", [
                f"arn:{self.partition}:appconfig:{self.region}:{self.account}:application/",
                appconfig_application.ref,
                "/environment/",
                appconfig_environment.ref,
                "/configuration/",
                profile_id,
            ])

        settings_config_arn = appconfig_resource(settings_profile.ref)

        platform_dir = Path(__file__).resolve().parents[3]
        assessment = lambda_.Function(
            self,
            "RiskCaseAssessment",
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.X86_64,
            handler="assessment_handler.handler",
            code=lambda_.Code.from_asset(
                str(platform_dir),
                exclude=[
                    ".venv",
                    "ai-agent-risk/output",
                    "ai-agent-risk/infrastructure/cdk.out",
                    "ai-platform-foundation",
                    "ai-platform-portal",
                    "sample-data/vendor-packets",
                    "sample-data/evaluation",
                    "sample-data/contracts",
                    "sample-data/scripts",
                    "sample-data/personas",
                    "sample-data/manifest.json",
                    "sample-data/README.md",
                ],
                bundling=BundlingOptions(
                    image=lambda_.Runtime.PYTHON_3_12.bundling_image,
                    platform="linux/amd64",
                    command=[
                        "bash",
                        "-c",
                        "pip install --no-cache-dir -r /asset-input/ai-agent-risk/requirements.txt "
                        "--target /asset-output && "
                        "cp /asset-input/ai-agent-risk/infrastructure/lambdas/assessment/assessment_handler.py "
                        "/asset-output/ && "
                        "cp /asset-input/ai-agent-risk/src/*.py /asset-output/ && "
                        "cp -R /asset-input/ai-agent-risk/src/contracts "
                        "/asset-input/ai-agent-risk/src/prompts /asset-output/ && "
                        "mkdir -p /asset-output/policies && "
                        "cp /asset-input/sample-data/policies/rules.json /asset-output/policies/",
                    ],
                ),
            ),
            timeout=Duration.minutes(15),
            memory_size=1024,
            log_retention=logs.RetentionDays.ONE_MONTH,
            environment={
                "RISK_CASE_BUCKET": bucket.bucket_name,
                "RISK_CASE_TABLE": cases.table_name,
                "BEDROCK_GUARDRAIL_ID": guardrail_id.value_as_string,
                "BEDROCK_GUARDRAIL_VERSION": guardrail_version.value_as_string,
                "RISK_APPCONFIG_APPLICATION_ID": appconfig_application.ref,
                "RISK_APPCONFIG_ENVIRONMENT_ID": appconfig_environment.ref,
                "RISK_APPCONFIG_PROFILE_ID": settings_profile.ref,
            },
        )
        assessment.add_to_role_policy(iam.PolicyStatement(
            actions=["appconfig:StartConfigurationSession", "appconfig:GetLatestConfiguration"],
            resources=[settings_config_arn],
        ))
        assessment.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject", "s3:PutObject"],
                resources=[bucket.arn_for_objects("cases/*")],
            )
        )
        assessment.add_to_role_policy(
            iam.PolicyStatement(
                actions=["dynamodb:UpdateItem", "dynamodb:ConditionCheckItem", "dynamodb:PutItem"],
                resources=[cases.table_arn],
            )
        )
        assessment.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "bedrock:InvokeModel",
                    "bedrock:InvokeModelWithResponseStream",
                    "bedrock:ApplyGuardrail",
                ],
                resources=["*"],
            )
        )

        assess_case = sfn_tasks.LambdaInvoke(
            self,
            "RunRiskAssessment",
            lambda_function=assessment,
            payload_response_only=True,
        )
        def wait_for_decision(state_id, result_path):
            return sfn_tasks.LambdaInvoke(
                self,
                state_id,
                lambda_function=assessment,
                integration_pattern=sfn.IntegrationPattern.WAIT_FOR_TASK_TOKEN,
                payload=sfn.TaskInput.from_object({
                    "approval": sfn.JsonPath.object_at("$"),
                    "task_token": sfn.JsonPath.task_token,
                    "execution_arn": sfn.JsonPath.string_at("$$.Execution.Id"),
                }),
                result_path=result_path,
            )

        route_assessment = sfn.Choice(self, "ApprovalRequired")
        route_assessment.when(
            sfn.Condition.string_equals("$.state", "PENDING_APPROVAL"),
            wait_for_decision("WaitForRiskApproval", "$.approval_result"),
        ).when(
            sfn.Condition.string_equals("$.state", "NEEDS_ANALYST_REVIEW"),
            wait_for_decision("WaitForAnalystReview", "$.review_result"),
        ).otherwise(sfn.Succeed(self, "AssessmentComplete"))
        workflow = sfn.StateMachine(
            self,
            "RiskCaseWorkflow",
            definition_body=sfn.DefinitionBody.from_chainable(assess_case.next(route_assessment)),
            timeout=Duration.days(30),
        )
        intake = lambda_.Function(
            self,
            "RiskCaseIntake",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="intake_handler.handler",
            code=lambda_.Code.from_asset(
                str(Path(__file__).resolve().parents[1] / "lambdas" / "intake")
            ),
            timeout=Duration.seconds(30),
            environment={
                "RISK_CASE_BUCKET": bucket.bucket_name,
                "RISK_CASE_TABLE": cases.table_name,
                "RISK_CASE_WORKFLOW_ARN": workflow.state_machine_arn,
                "RISK_APPCONFIG_APPLICATION_ID": appconfig_application.ref,
                "RISK_APPCONFIG_ENVIRONMENT_ID": appconfig_environment.ref,
                "RISK_APPCONFIG_PROFILE_ID": settings_profile.ref,
            },
        )
        intake.add_to_role_policy(iam.PolicyStatement(
            actions=["appconfig:StartConfigurationSession", "appconfig:GetLatestConfiguration"],
            resources=[settings_config_arn],
        ))
        bucket.grant_put(intake, "cases/*")
        bucket.grant_read(intake, "cases/*/assessments/*/assessment.json")
        bucket.grant_read(intake, "cases/*/submissions/*/documents/*")
        intake.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "dynamodb:GetItem",
                    "dynamodb:PutItem",
                    "dynamodb:UpdateItem",
                ],
                resources=[cases.table_arn],
            )
        )
        workflow.grant_start_execution(intake)
        workflow.grant_execution(intake, "states:DescribeExecution")
        intake.add_to_role_policy(iam.PolicyStatement(actions=["states:SendTaskSuccess"], resources=["*"]))

        api = apigwv2.HttpApi(
            self,
            "RiskCaseIntakeApi",
            cors_preflight=apigwv2.CorsPreflightOptions(
                allow_origins=["http://localhost:8501"],
                allow_methods=[apigwv2.CorsHttpMethod.GET, apigwv2.CorsHttpMethod.POST],
                allow_headers=["authorization", "content-type"],
                max_age=Duration.hours(1),
            ),
        )
        authorizer = apigwv2_authorizers.HttpJwtAuthorizer(
            "CognitoAuthorizer",
            issuer_url.value_as_string,
            jwt_audience=[client_id.value_as_string],
        )
        api.add_routes(
            path="/cases",
            methods=[apigwv2.HttpMethod.POST],
            integration=apigwv2_integrations.HttpLambdaIntegration(
                "RiskCaseIntakeIntegration", intake
            ),
            authorizer=authorizer,
        )
        # CDK leaves {case_id} literal in route-scoped Lambda permissions.
        decision_integration = apigwv2_integrations.HttpLambdaIntegration(
            "RiskCaseApprovalIntegration", intake, scope_permission_to_route=False
        )
        for action in ("approval", "review", "assessment"):
            methods = [apigwv2.HttpMethod.GET]
            if action != "assessment":
                methods.append(apigwv2.HttpMethod.POST)
            api.add_routes(
                path=f"/cases/{{case_id}}/{action}",
                methods=methods,
                integration=decision_integration,
                authorizer=authorizer,
            )

        CfnOutput(self, "RiskCaseBucketName", value=bucket.bucket_name)
        CfnOutput(self, "RiskCaseTableName", value=cases.table_name)
        CfnOutput(self, "RiskCaseStatusIndexName", value="CaseStatusIndex")
        CfnOutput(self, "RiskCaseIntakeUrl", value=f"{api.api_endpoint}/cases")
        CfnOutput(self, "RiskCaseWorkflowArn", value=workflow.state_machine_arn)
        CfnOutput(self, "RiskAppConfigApplicationId", value=appconfig_application.ref)
        CfnOutput(self, "RiskAppConfigEnvironmentId", value=appconfig_environment.ref)
        CfnOutput(self, "RiskAppConfigProfileId", value=settings_profile.ref)
