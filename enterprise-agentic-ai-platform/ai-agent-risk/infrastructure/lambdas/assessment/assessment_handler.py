"""Run the existing policy-grounded assessment for an intake execution."""

import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import boto3
from boto3.dynamodb.types import TypeSerializer


BUCKET_NAME = os.environ["RISK_CASE_BUCKET"]
TABLE_NAME = os.environ["RISK_CASE_TABLE"]
SAMPLE_DATA_ROOT = Path("/tmp/risk-assessment")
RESOURCE_ROOT = Path("/var/task")
S3 = boto3.client("s3")
CASES = boto3.resource("dynamodb").Table(TABLE_NAME)
DYNAMODB = boto3.client("dynamodb")


def load_packet(event, sample_data):
    case_id = event["case_id"]
    if not re.fullmatch(r"CASE-[0-9]+(?:-V[0-9]+)?", case_id):
        raise ValueError("Invalid case ID in workflow input.")

    response = S3.get_object(Bucket=BUCKET_NAME, Key=event["case_json_key"])
    case = json.loads(response["Body"].read())
    if case.get("case_id") != case_id:
        raise ValueError("Stored case ID does not match workflow input.")
    if case.get("evidence_digest") != event["evidence_digest"]:
        raise ValueError("Stored evidence digest does not match workflow input.")

    vendor_id = case_id.replace("CASE-", "VND-")
    if "-V" in vendor_id:
        vendor_id = vendor_id.replace("-V", "-v")
    packet_dir = sample_data / "vendor-packets" / vendor_id
    packet_dir.mkdir(parents=True, exist_ok=True)
    refs = {item["document_type"]: item for item in event["documents"]}
    if set(refs) != {item["type"] for item in case.get("documents", [])}:
        raise ValueError("Workflow document references do not match the case manifest.")

    for document in case["documents"]:
        reference = refs[document["type"]]
        if reference["sha256"] != document["sha256"]:
            raise ValueError(f"Stored digest reference changed for {document['type']}.")
        content = S3.get_object(Bucket=BUCKET_NAME, Key=reference["s3_key"])["Body"].read()
        if hashlib.sha256(content).hexdigest() != document["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {document['type']}.")
        filename = PurePosixPath(reference["s3_key"]).name
        local_path = packet_dir / filename
        local_path.write_bytes(content)
        document["path"] = f"vendor-packets/{vendor_id}/{filename}"

    case_path = packet_dir / "case.json"
    case_path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
    return case


def update_case(case_id, submission_id, state, run_id, result_key, assessment):
    now = datetime.now(timezone.utc).isoformat()
    values = {
        ":state": state,
        ":status_key": f"STATUS#{state}",
        ":updated_at": now,
        ":run_id": run_id,
        ":result_key": result_key,
        ":submission_id": submission_id,
    }
    expression = (
        "SET #state = :state, GSI1PK = :status_key, updated_at = :updated_at, "
        "assessment_run_id = :run_id, assessment_result_key = :result_key"
    )
    if "decision" in assessment:
        values[":decision"] = assessment["decision"]
        values[":approvals"] = assessment.get("approval_requirements", [])
        expression += ", decision = :decision, approval_requirements = :approvals"
    CASES.update_item(
        Key={"PK": f"CASE#{case_id}", "SK": "SUMMARY"},
        UpdateExpression=expression,
        ConditionExpression="latest_submission_id = :submission_id",
        ExpressionAttributeNames={"#state": "state"},
        ExpressionAttributeValues=values,
    )


def register_human_task(approval, task_token, execution_arn):
    case_key = f"CASE#{approval['case_id']}"
    run_id = approval["run_id"]
    state = approval["state"]
    task_type = {"PENDING_APPROVAL": "APPROVAL", "NEEDS_ANALYST_REVIEW": "REVIEW"}[state]
    findings = approval.get("review_findings", [])
    groups = {"ProcurementUser"}
    if any(item["rule_id"].startswith("SEC-") for item in findings):
        groups.add("SecurityReviewer")
    if any(item["rule_id"] in {"PROC-002", "PROC-009", "PROC-011", "RISK-002"} for item in findings):
        groups.add("FinanceDirector")
    serialize = TypeSerializer().serialize
    DYNAMODB.transact_write_items(
        TransactItems=[
            {
                "ConditionCheck": {
                    "TableName": TABLE_NAME,
                    "Key": {"PK": serialize(case_key), "SK": serialize("SUMMARY")},
                    "ConditionExpression": (
                        "#state = :pending AND latest_submission_id = :submission "
                        "AND assessment_run_id = :run"
                    ),
                    "ExpressionAttributeNames": {"#state": "state"},
                    "ExpressionAttributeValues": {
                        ":pending": serialize(state),
                        ":submission": serialize(approval["submission_id"]),
                        ":run": serialize(run_id),
                    },
                },
            },
            {
                "Put": {
                    "TableName": TABLE_NAME,
                    "Item": {
                        "PK": serialize(case_key),
                        "SK": serialize(f"{task_type}_TASK#{run_id}"),
                        "submission_id": serialize(approval["submission_id"]),
                        "task_token": serialize(task_token),
                        "execution_arn": serialize(execution_arn),
                        "recommendation_version": serialize(approval["recommendation_version"]),
                        "review_groups": serialize(sorted(groups)),
                    },
                },
            },
        ],
    )


def handler(event, _context):
    if "task_token" in event:
        register_human_task(event["approval"], event["task_token"], event["execution_arn"])
        return

    case_id = event["case_id"]
    run_root = SAMPLE_DATA_ROOT / event["submission_id"]
    sample_data = run_root / "sample-data"
    output_dir = run_root / "output"
    sample_data.mkdir(parents=True, exist_ok=True)
    (sample_data / "policies").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(
        RESOURCE_ROOT / "policies" / "rules.json",
        sample_data / "policies" / "rules.json",
    )
    os.environ["RISK_SAMPLE_DATA_DIR"] = str(sample_data)
    os.environ["RISK_ASSESSMENT_OUTPUT_DIR"] = str(output_dir)

    try:
        case = load_packet(event, sample_data)
        if "/var/task" not in sys.path:
            sys.path.insert(0, "/var/task")
        import run_assessment

        run_assessment.SAMPLE_DATA_DIR = sample_data
        run_assessment.OUTPUT_DIR = output_dir
        result_path = run_assessment.main(case_id, print_result=False)
        if result_path is None or not result_path.is_file():
            raise ValueError("Assessment runner produced no result or review record.")

        assessment = json.loads(result_path.read_text(encoding="utf-8"))
        run_id = assessment["run_id"]
        if result_path.name == "assessment.json":
            state = assessment["decision"]["outcome"]
        else:
            state = assessment["status"]

        result_key = f"cases/{case_id}/assessments/{run_id}/{result_path.name}"
        S3.put_object(
            Bucket=BUCKET_NAME,
            Key=result_key,
            Body=result_path.read_bytes(),
            ContentType="application/json",
            Metadata={"case-id": case_id, "run-id": run_id},
        )
        update_case(case_id, event["submission_id"], state, run_id, result_key, assessment)
        return {
            "case_id": case_id,
            "submission_id": event["submission_id"],
            "state": state,
            "run_id": run_id,
            "result_key": result_key,
            "decision": assessment.get("decision"),
            "approval_requirements": assessment.get("approval_requirements", []),
            "recommendation_version": case["recommendation_version"],
            "review_findings": [
                {"rule_id": finding["rule_id"], "outcome": finding["outcome"]}
                for finding in assessment.get("findings", [])
                if finding.get("outcome") == "NEEDS_REVIEW"
            ],
        }
    except Exception as error:
        CASES.update_item(
            Key={"PK": f"CASE#{case_id}", "SK": "SUMMARY"},
            UpdateExpression="SET #state = :state, GSI1PK = :status_key, assessment_error_type = :error_type",
            ConditionExpression="latest_submission_id = :submission_id",
            ExpressionAttributeNames={"#state": "state"},
            ExpressionAttributeValues={
                ":state": "ASSESSMENT_FAILED",
                ":status_key": "STATUS#ASSESSMENT_FAILED",
                ":error_type": type(error).__name__,
                ":submission_id": event["submission_id"],
            },
        )
        raise
