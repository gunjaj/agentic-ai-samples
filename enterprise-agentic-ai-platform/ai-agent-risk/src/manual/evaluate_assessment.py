"""Compare a saved agent result with the human-authored expectation fixture."""

import json
import re
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_DATA_DIR = PROJECT_DIR.parent / "sample-data"
CASE_ID = sys.argv[1] if len(sys.argv) > 1 else "CASE-1003"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_current_result(case_id, expected_version):
    case_output = PROJECT_DIR / "output" / case_id
    marker_path = case_output / "latest_run.json"
    try:
        latest = read_json(marker_path)
        run_id = latest.get("run_id")
        if not isinstance(run_id, str) or not re.fullmatch(r"[0-9a-f]{32}", run_id):
            raise ValueError("The latest-run marker has an invalid run ID.")
        output = read_json(case_output / run_id / "assessment.json")
    except FileNotFoundError as error:
        raise ValueError(
            "The latest run has no accepted assessment. Legacy output cannot be scored."
        ) from error

    vendor_id = case_id.replace("CASE-", "VND-")
    if "-V" in vendor_id:
        vendor_id = vendor_id.replace("-V", "-v")
    case_path = SAMPLE_DATA_DIR / "vendor-packets" / vendor_id / "case.json"
    case = read_json(case_path)
    catalog_version = read_json(SAMPLE_DATA_DIR / "policies" / "rules.json")["policy_version"]
    versions = {
        "catalog": catalog_version,
        "case": case.get("policy_version"),
        "result": output.get("policy_version"),
        "expectation": expected_version,
    }
    if any(version != catalog_version for version in versions.values()):
        raise ValueError(f"Policy version mismatch: {versions}")
    if any(record.get("case_id") != case_id for record in (latest, output, case)):
        raise ValueError("The latest-run marker, case, or assessment has a mismatched case ID.")
    if (
        output.get("run_id") != run_id
        or not latest.get("started_at")
        or output.get("started_at") != latest["started_at"]
        or latest != read_json(marker_path)
    ):
        raise ValueError("The saved assessment does not match the latest run.")
    if not case.get("evidence_digest") or output.get("evidence_digest") != case["evidence_digest"]:
        raise ValueError("The saved assessment does not match the case evidence digest.")
    return output


def main():
    labels = json.loads(
        (SAMPLE_DATA_DIR / "evaluation" / "agent_assessment_expectations.json")
        .read_text(encoding="utf-8")
    )
    expected = next((item for item in labels if item["case_id"] == CASE_ID), None)
    if expected is None:
        raise ValueError(f"No human-authored assessment expectation exists for {CASE_ID}")

    try:
        output = load_current_result(CASE_ID, expected["policy_version"])
    except ValueError as error:
        raise SystemExit(f"Assessment freshness check failed for {CASE_ID}: {error}") from None

    differences = []
    if output.get("risk_level") != expected["expected_risk_level"]:
        differences.append(
            f"risk_level: expected {expected['expected_risk_level']}, got {output.get('risk_level')}"
        )
    actual_findings = {item["rule_id"]: item["outcome"] for item in output.get("findings", [])}
    expected_findings = expected["expected_findings"]
    for rule_id in sorted(set(actual_findings) | set(expected_findings)):
        actual = actual_findings.get(rule_id, "<missing>")
        target = expected_findings.get(rule_id, "<unexpected>")
        if actual != target:
            differences.append(f"finding {rule_id}: expected {target}, got {actual}")

    actual_approvals = {
        (item["group"], item["rule_id"])
        for item in output.get("approval_requirements", [])
    }
    expected_approvals = {
        (item["group"], item["rule_id"])
        for item in expected["expected_approval_requirements"]
    }
    for group, rule_id in sorted(expected_approvals - actual_approvals):
        differences.append(f"missing approval: {group} required by {rule_id}")
    for group, rule_id in sorted(actual_approvals - expected_approvals):
        differences.append(f"unexpected approval: {group} required by {rule_id}")

    actual_decision = output.get("decision", {})
    for key, target in expected["expected_decision"].items():
        if actual_decision.get(key) != target:
            differences.append(
                f"decision {key}: expected {target}, got {actual_decision.get(key)}"
            )

    if differences:
        print(f"Assessment comparison found {len(differences)} difference(s):")
        for difference in differences:
            print(f"- {difference}")
        raise SystemExit(1)
    print(f"{CASE_ID}: saved assessment matches the human-authored expectation.")


if __name__ == "__main__":
    main()
