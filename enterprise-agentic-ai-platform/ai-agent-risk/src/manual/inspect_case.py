"""Inspect a synthetic vendor case and verify its evidence files.

Run from the repository root, optionally providing a case ID:
    python3 -m inspect_case CASE-1001

This script displays the case metadata and document list, then checks that each
referenced file exists and matches its recorded SHA-256 digest. It does not
assess policy, determine risk, or perform workflow actions.
"""

import hashlib
import json
from pathlib import Path
import sys


def calculate_evidence_digest(documents):
    # Calculate the aggregate digest
    digest_entries = [
        (document["type"], document["sha256"])
        for document in sorted(documents, key=lambda item: item["type"])
    ]
    encoded_entries = json.dumps(
        digest_entries,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded_entries).hexdigest()


project_dir = Path(__file__).resolve().parents[2]
sample_data_dir = project_dir / "sample-data"

# Use CASE-1001 by default. The packet folder uses the corresponding VND ID.
case_id = sys.argv[1] if len(sys.argv) > 1 else "CASE-1001"
vendor_id = case_id.replace("CASE-", "VND-")
if "-V" in vendor_id:
    vendor_id = vendor_id.replace("-V", "-v")
case_path = sample_data_dir / "vendor-packets" / vendor_id / "case.json"

# Load the case contract, which identifies the vendor and its evidence files.
case = json.loads(case_path.read_text(encoding="utf-8"))

print("Case:", case["case_id"])
print("Vendor:", case["vendor"]["legal_name"])
print("State:", case["state"])
print("Documents:")

# Check 1 - Verify that all documents exist
# Check 2:  File hash check
for document in case["documents"]:
    document_path = sample_data_dir / document["path"]
    print(f"- {document['type']}")

    # File existence check
    if not document_path.is_file():
        raise FileNotFoundError(
            f"{document['type']} file not found: {document_path}"
        )

    actual_hash = hashlib.sha256(document_path.read_bytes()).hexdigest()
    expected_hash = document["sha256"]

    if actual_hash != expected_hash:
        raise ValueError(
            f"{document['type']} digest does not match. "
            f"Expected {expected_hash}, got {actual_hash}"
        )

    print(f"  File exists and digest matches")

# Check the aggregate digest recorded in the case contract.
actual_evidence_digest = calculate_evidence_digest(case["documents"])
expected_evidence_digest = case["evidence_digest"]

if actual_evidence_digest != expected_evidence_digest:
    raise ValueError(
        "Evidence digest does not match. "
        f"Expected {expected_evidence_digest}, got {actual_evidence_digest}"
    )

print("Aggregate evidence digest matches")
