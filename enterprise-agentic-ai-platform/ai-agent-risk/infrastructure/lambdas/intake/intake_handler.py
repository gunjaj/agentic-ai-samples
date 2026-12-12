"""Accept an authorized vendor case, store its evidence, and start its workflow."""

import base64
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import PurePosixPath
from uuid import uuid4

import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError


CASE_ID = re.compile(r"CASE-[0-9]+(?:-V[0-9]+)?\Z")
TABLE_NAME = os.environ["RISK_CASE_TABLE"]
BUCKET_NAME = os.environ["RISK_CASE_BUCKET"]
WORKFLOW_ARN = os.environ["RISK_CASE_WORKFLOW_ARN"]
PERMISSIONS = None
APPCONFIG = boto3.client("appconfigdata")
DYNAMODB = boto3.resource("dynamodb").Table(TABLE_NAME)
DYNAMODB_CLIENT = boto3.client("dynamodb")
S3 = boto3.client("s3")
STEP_FUNCTIONS = boto3.client("stepfunctions")
SERIALIZER = TypeSerializer()


def load_permissions():
    session = APPCONFIG.start_configuration_session(
        ApplicationIdentifier=os.environ["RISK_APPCONFIG_APPLICATION_ID"],
        EnvironmentIdentifier=os.environ["RISK_APPCONFIG_ENVIRONMENT_ID"],
        ConfigurationProfileIdentifier=os.environ["RISK_APPCONFIG_PROFILE_ID"],
        RequiredMinimumPollIntervalInSeconds=15,
    )
    response = APPCONFIG.get_latest_configuration(
        ConfigurationToken=session["InitialConfigurationToken"]
    )
    content = response["Configuration"].read()
    if not content:
        raise ValueError("AppConfig returned no workflow permissions.")
    return json.loads(content)["workflow_permissions"]


def respond(status, message, **details):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps({"message": message, **details}),
    }


def caller_groups(event):
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
    groups = claims.get("cognito:groups", [])
    if isinstance(groups, str):
        groups = groups.strip()
        try:
            groups = json.loads(groups)
        except json.JSONDecodeError:
            if groups.startswith("[") and groups.endswith("]"):
                groups = groups[1:-1].split()
            else:
                groups = [group.strip() for group in groups.split(",") if group.strip()]
    return claims, set(groups) if isinstance(groups, list) else set()


def to_dynamodb(value):
    if isinstance(value, float):
        from decimal import Decimal

        return Decimal(str(value))
    if isinstance(value, list):
        return [to_dynamodb(item) for item in value]
    if isinstance(value, dict):
        return {key: to_dynamodb(item) for key, item in value.items()}
    return value


def serialize_item(item):
    return {key: SERIALIZER.serialize(to_dynamodb(value)) for key, value in item.items()}


def read_submission(event):
    body = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    request = json.loads(body)
    case = request["case"]
    case_id = case.get("case_id")
    if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id):
        raise ValueError("Expected a case ID such as CASE-1003.")
    if not isinstance(case.get("vendor"), dict):
        raise ValueError("The case must include vendor details.")

    expected = {
        document["type"]: (PurePosixPath(document["path"]).name, document["sha256"])
        for document in case.get("documents", [])
    }
    uploaded = {}
    for document in request.get("documents", []):
        document_type = document.get("document_type")
        filename = document.get("filename")
        if document_type not in expected or document_type in uploaded:
            raise ValueError("Uploaded documents must match the case manifest exactly.")
        if not isinstance(filename, str) or filename != expected[document_type][0]:
            raise ValueError(f"Filename does not match the case manifest for {document_type}.")
        if "/" in filename or "\\" in filename or filename in ("", ".", ".."):
            raise ValueError("Document filenames must be plain filenames.")
        content = base64.b64decode(document["content_base64"], validate=True)
        digest = hashlib.sha256(content).hexdigest()
        if digest != expected[document_type][1] or digest != document.get("sha256"):
            raise ValueError(f"SHA-256 mismatch for {document_type}.")
        uploaded[document_type] = (filename, content, digest)

    if set(uploaded) != set(expected):
        raise ValueError("Uploaded documents must match the case manifest exactly.")
    evidence_digest = hashlib.sha256(
        json.dumps(
            sorted((document_type, item[2]) for document_type, item in uploaded.items()),
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    if evidence_digest != case.get("evidence_digest"):
        raise ValueError("Aggregate evidence digest does not match the case manifest.")
    return case, uploaded, evidence_digest


def handle_human_decision(event, case_id, review):
    claims, groups = caller_groups(event)
    method = event["requestContext"]["http"]["method"]
    try:
        request = {} if method == "GET" else json.loads(event.get("body") or "{}")
        action = request.get("action")
    except (AttributeError, ValueError):
        return respond(400, "Expected a decision object.")

    permissions = PERMISSIONS["actions"]
    actions = ("request_evidence",) if review else ("approve", "reject")
    if method == "POST" and action not in actions:
        return respond(400, "Invalid action for this review task.")
    grant = "add_review_note" if review else f"{action or 'approve'}_case"
    actor = claims.get("sub")
    if not actor or not groups.intersection(permissions[grant]["groups"]):
        return respond(403, "Your Cognito role cannot make this decision.")
    if not CASE_ID.fullmatch(case_id):
        return respond(400, "Expected a case ID such as CASE-1003.")

    summary_key = {"PK": f"CASE#{case_id}", "SK": "SUMMARY"}
    summary = DYNAMODB.get_item(Key=summary_key, ConsistentRead=True).get("Item", {})
    run_id = summary.get("assessment_run_id")
    if not run_id:
        return respond(404, "No assessment is available for this case.")
    task_type = "REVIEW" if review else "APPROVAL"
    pending_state = "NEEDS_ANALYST_REVIEW" if review else "PENDING_APPROVAL"
    task_key = {**summary_key, "SK": f"{task_type}_TASK#{run_id}"}
    task = DYNAMODB.get_item(Key=task_key, ConsistentRead=True).get("Item", {})
    if not task or task["submission_id"] != summary.get("latest_submission_id"):
        return respond(409, f"There is no current {task_type.lower()} task for this case.")
    if not review and actor == summary.get("submitted_by"):
        return respond(403, "The case submitter cannot make the approval decision.")

    assessment = json.loads(S3.get_object(
        Bucket=BUCKET_NAME, Key=summary["assessment_result_key"]
    )["Body"].read())
    required_groups = {item["group"] for item in assessment["approval_requirements"]}
    review_groups = set(task.get("review_groups", ["ProcurementUser"]))
    if review and not groups.intersection(review_groups):
        return respond(403, "This review requires the assigned analyst or specialist group.")
    if not review and not required_groups.intersection(groups):
        return respond(403, "This assessment requires a different approver group.")
    if (assessment["evidence_digest"] != summary["evidence_digest"]
            or assessment["policy_version"] != summary["policy_version"]):
        return respond(409, "The assessment no longer matches the current case.")

    decision = task.get("decision")
    eligible_groups = required_groups.intersection(permissions["approve_case"]["groups"])
    can_approve = bool(eligible_groups.intersection(groups))
    if method == "GET":
        if summary.get("state") != pending_state and not decision:
            return respond(409, f"This case is no longer waiting for {task_type.lower()}.")
        return respond(200, "Assessment loaded.", assessment=assessment, can_approve=can_approve,
                       eligible_approver_groups=sorted(eligible_groups),
                       recorded_action=decision["action"] if decision else None,
                       review_note=decision.get("note") if decision else None,
                       callback_pending=bool(decision and decision["actor"] == actor and "task_token" in task))

    if request.get("run_id") != run_id:
        return respond(409, "The assessment changed. Reload it before deciding.")
    if action == "approve" and not can_approve:
        return respond(409, "Additional approver groups are required for this assessment.")
    if decision and (decision["actor"], decision["action"]) != (actor, action):
        return respond(409, "A different decision is already recorded for this assessment.")
    if decision and "task_token" not in task:
        return respond(200, "Decision already recorded and sent to the workflow.", state=decision["state"])
    if not decision:
        state = {"approve": "APPROVED", "reject": "REJECTED", "request_evidence": "MORE_EVIDENCE_REQUIRED"}[action]
        decision = {
            "case_id": case_id,
            "run_id": run_id,
            "submission_id": task["submission_id"],
            "evidence_digest": assessment["evidence_digest"],
            "policy_version": assessment["policy_version"],
            "recommendation_version": int(task["recommendation_version"]),
            "actor": actor,
            "action": action,
            "state": state,
            "decided_at": datetime.now(timezone.utc).isoformat(),
        }
        if review:
            note = request.get("note")
            if not isinstance(note, str) or not 1 <= len(note.strip()) <= 2000:
                return respond(400, "Describe the evidence needed in 1–2,000 characters.")
            decision["note"] = note.strip()
        summary_condition = (
            "#state = :pending AND assessment_run_id = :run AND latest_submission_id = :submission "
            "AND evidence_digest = :digest AND policy_version = :policy"
        )
        summary_values = {
            ":state": state, ":status": f"STATUS#{state}", ":now": decision["decided_at"],
            ":pending": pending_state, ":run": run_id, ":submission": task["submission_id"],
            ":digest": decision["evidence_digest"], ":policy": decision["policy_version"],
        }
        if not review:
            summary_condition += " AND submitted_by <> :actor"
            summary_values[":actor"] = actor
        try:
            DYNAMODB_CLIENT.transact_write_items(TransactItems=[
                {"Update": {
                    "TableName": TABLE_NAME,
                    "Key": serialize_item(summary_key),
                    "UpdateExpression": "SET #state = :state, GSI1PK = :status, updated_at = :now",
                    "ConditionExpression": summary_condition,
                    "ExpressionAttributeNames": {"#state": "state"},
                    "ExpressionAttributeValues": serialize_item(summary_values),
                }},
                {"Update": {
                    "TableName": TABLE_NAME,
                    "Key": serialize_item(task_key),
                    "UpdateExpression": "SET #decision = :decision",
                    "ConditionExpression": "attribute_not_exists(#decision) AND task_token = :token",
                    "ExpressionAttributeNames": {"#decision": "decision"},
                    "ExpressionAttributeValues": serialize_item({":decision": decision, ":token": task["task_token"]}),
                }},
            ])
        except ClientError as error:
            if error.response["Error"]["Code"] == "TransactionCanceledException":
                return respond(409, "The case changed. Reload the assessment before deciding.")
            raise

    decision["recommendation_version"] = int(decision["recommendation_version"])
    try:
        STEP_FUNCTIONS.send_task_success(taskToken=task["task_token"], output=json.dumps(decision))
    except ClientError:
        execution = STEP_FUNCTIONS.describe_execution(executionArn=task["execution_arn"])
        result_key = "review_result" if review else "approval_result"
        if json.loads(execution.get("output", "{}")).get(result_key) != decision:
            return respond(502, "Decision saved, but the workflow did not confirm it. Reload to retry.")
    DYNAMODB.update_item(Key=task_key, UpdateExpression="REMOVE task_token")
    return respond(200, "Decision recorded and sent to the workflow.", state=decision["state"])


def handle_assessment_read(event, case_id):
    claims, groups = caller_groups(event)
    allowed = set(PERMISSIONS["actions"]["read_case"]["groups"])
    if not claims.get("sub") or not groups.intersection(allowed):
        return respond(403, "Your Cognito role cannot read this case.")
    if not CASE_ID.fullmatch(case_id):
        return respond(400, "Expected a case ID such as CASE-1003.")

    summary = DYNAMODB.get_item(
        Key={"PK": f"CASE#{case_id}", "SK": "SUMMARY"}, ConsistentRead=True
    ).get("Item", {})
    if not summary.get("assessment_result_key"):
        return respond(404, "No assessment is available for this case.")
    assessment = json.loads(S3.get_object(
        Bucket=BUCKET_NAME, Key=summary["assessment_result_key"]
    )["Body"].read())
    sources = {}
    for document in summary.get("documents", []):
        if document["document_type"] == "tax":
            continue
        key = document["s3_key"]
        content = S3.get_object(Bucket=BUCKET_NAME, Key=key)["Body"].read()
        if hashlib.sha256(content).hexdigest() != document["sha256"]:
            return respond(409, "Stored evidence digest check failed.")
        sources[document["document_type"]] = content.decode("utf-8", errors="replace")
    return respond(200, "Assessment loaded.", assessment=assessment, source_documents=sources)


def handler(event, _context):
    global PERMISSIONS
    PERMISSIONS = load_permissions()
    case_id = (event.get("pathParameters") or {}).get("case_id")
    if case_id:
        if event.get("routeKey", "").endswith("/assessment"):
            return handle_assessment_read(event, case_id)
        return handle_human_decision(event, case_id, review=event.get("routeKey", "").endswith("/review"))
    claims, groups = caller_groups(event)
    permitted_groups = set(PERMISSIONS["actions"]["upload"]["groups"])
    if not groups.intersection(permitted_groups):
        return respond(403, "Your Cognito role cannot upload vendor cases.")

    caller_sub = claims.get("sub")
    if not caller_sub:
        return respond(401, "The authenticated token has no subject claim.")

    try:
        case, documents, evidence_digest = read_submission(event)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        return respond(400, str(error))

    case_id = case["case_id"]
    partition_key = f"CASE#{case_id}"
    existing = DYNAMODB.get_item(
        Key={"PK": partition_key, "SK": "SUMMARY"},
        ProjectionExpression="owner_sub",
    ).get("Item")
    if existing and existing.get("owner_sub") != caller_sub:
        return respond(403, "This case is assigned to another Procurement Analyst.")

    submitted_at = datetime.now(timezone.utc).isoformat()
    submission_id = uuid4().hex
    prefix = f"cases/{case_id}/submissions/{submission_id}/"
    document_refs = []
    for document_type, (filename, content, digest) in documents.items():
        key = f"{prefix}documents/{filename}"
        S3.put_object(
            Bucket=BUCKET_NAME,
            Key=key,
            Body=content,
            ContentType="application/octet-stream",
            Metadata={"case-id": case_id, "document-type": document_type, "sha256": digest},
        )
        document_refs.append({"document_type": document_type, "s3_key": key, "sha256": digest})

    case["submitted_by"] = caller_sub
    case["documents"] = [
        {
            **document,
            "path": next(
                ref["s3_key"] for ref in document_refs
                if ref["document_type"] == document["type"]
            ),
        }
        for document in case["documents"]
    ]
    case_key = f"{prefix}case.json"
    case_bytes = json.dumps(case, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    S3.put_object(
        Bucket=BUCKET_NAME,
        Key=case_key,
        Body=case_bytes,
        ContentType="application/json",
        Metadata={
            "case-id": case_id,
            "submission-id": submission_id,
            "sha256": hashlib.sha256(case_bytes).hexdigest(),
        },
    )

    submission = {
        "PK": partition_key,
        "SK": f"SUBMISSION#{submitted_at}#{submission_id}",
        "record_type": "SUBMISSION",
        "case_id": case_id,
        "submission_id": submission_id,
        "submitted_at": submitted_at,
        "submitted_by": caller_sub,
        "submitted_by_email": claims.get("email", ""),
        "policy_version": case.get("policy_version", ""),
        "evidence_digest": evidence_digest,
        "s3_prefix": prefix,
        "case_json_key": case_key,
        "documents": document_refs,
    }
    summary_values = {
        ":case_id": case_id,
        ":owner_sub": caller_sub,
        ":vendor_id": case["vendor"].get("vendor_id", ""),
        ":vendor_name": case["vendor"].get("legal_name", ""),
        ":state": "SUBMITTED",
        ":status_key": "STATUS#SUBMITTED",
        ":status_sort": f"{submitted_at}#{case_id}",
        ":submitted_at": submitted_at,
        ":submitted_by": caller_sub,
        ":policy_version": case.get("policy_version", ""),
        ":evidence_digest": evidence_digest,
        ":s3_prefix": prefix,
        ":case_json_key": case_key,
        ":documents": document_refs,
        ":submission_id": submission_id,
    }
    try:
        DYNAMODB_CLIENT.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": TABLE_NAME,
                        "Key": serialize_item({"PK": partition_key, "SK": "SUMMARY"}),
                        "UpdateExpression": (
                            "SET case_id = :case_id, owner_sub = if_not_exists(owner_sub, :owner_sub), "
                            "vendor_id = :vendor_id, vendor_name = :vendor_name, #state = :state, "
                            "GSI1PK = :status_key, GSI1SK = :status_sort, submitted_at = :submitted_at, "
                            "submitted_by = :submitted_by, policy_version = :policy_version, "
                            "evidence_digest = :evidence_digest, s3_prefix = :s3_prefix, "
                            "case_json_key = :case_json_key, documents = :documents, "
                            "latest_submission_id = :submission_id"
                        ),
                        "ConditionExpression": "attribute_not_exists(owner_sub) OR owner_sub = :owner_sub",
                        "ExpressionAttributeNames": {"#state": "state"},
                        "ExpressionAttributeValues": serialize_item(summary_values),
                    }
                },
                {
                    "Put": {
                        "TableName": TABLE_NAME,
                        "Item": serialize_item(submission),
                        "ConditionExpression": "attribute_not_exists(PK) AND attribute_not_exists(SK)",
                    }
                },
            ]
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "TransactionCanceledException":
            return respond(409, "The case changed during submission. Reload it and try again.")
        raise

    workflow_input = {
        "case_id": case_id,
        "submission_id": submission_id,
        "submitted_by": caller_sub,
        "policy_version": case.get("policy_version"),
        "evidence_digest": evidence_digest,
        "s3_prefix": prefix,
        "case_json_key": case_key,
        "documents": document_refs,
    }
    execution_name = f"{case_id}-{submission_id}"
    try:
        execution = STEP_FUNCTIONS.start_execution(
            stateMachineArn=WORKFLOW_ARN,
            name=execution_name,
            input=json.dumps(workflow_input, separators=(",", ":")),
        )
    except ClientError:
        DYNAMODB.update_item(
            Key={"PK": partition_key, "SK": "SUMMARY"},
            UpdateExpression="SET #state = :state, GSI1PK = :status_key",
            ExpressionAttributeNames={"#state": "state"},
            ExpressionAttributeValues={":state": "WORKFLOW_START_FAILED", ":status_key": "STATUS#WORKFLOW_START_FAILED"},
        )
        return respond(
            502,
            "The case was saved, but its workflow did not start. Contact support with the case ID.",
            case_id=case_id,
            submission_id=submission_id,
        )

    return respond(
        202,
        "Case submitted and workflow started.",
        case_id=case_id,
        submission_id=submission_id,
        execution_arn=execution["executionArn"],
    )
