import hashlib
import json
from pathlib import Path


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


project_dir = Path(__file__).resolve().parents[1]
sample_data_dir = project_dir / "sample-data"
case_path = sample_data_dir / "vendor-packets" / "VND-1001" / "case.json"

case = json.loads(case_path.read_text(encoding="utf-8"))

print("Checking case documents and digests...")
print("Case:", case["case_id"])
print("Vendor:", case["vendor"]["legal_name"])
print("State:", case["state"])

for document in case["documents"]:
    document_path = sample_data_dir / document["path"]

    # File existence check
    if not document_path.is_file():
        raise FileNotFoundError(
            f"{document['type']} file not found: {document_path}"
        )

    actual_hash = hashlib.sha256(document_path.read_bytes()).hexdigest()
    expected_hash = document["sha256"]

#   File hash check
    if actual_hash != expected_hash:
        raise ValueError(
            f"{document['type']} digest does not match. "
            f"Expected {expected_hash}, got {actual_hash}"
        )

    print(f"OK: {document['type']} digest matches")

actual_evidence_digest = calculate_evidence_digest(case["documents"])
expected_evidence_digest = case["evidence_digest"]

if actual_evidence_digest != expected_evidence_digest:
    raise ValueError(
        "Evidence digest does not match. "
        f"Expected {expected_evidence_digest}, got {actual_evidence_digest}"
    )

print("OK: aggregate evidence digest matches")
