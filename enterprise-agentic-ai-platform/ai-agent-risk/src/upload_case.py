"""Verify a sample vendor packet and prepare its evidence for intake."""

import hashlib
import json
import re
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
PLATFORM_DIR = PROJECT_DIR.parent
SAMPLE_DATA_DIR = PLATFORM_DIR / "sample-data"
CASE_ID_PATTERN = re.compile(r"CASE-[0-9]+(?:-V[0-9]+)?\Z")


def load_verified_packet(case_id):
    if not CASE_ID_PATTERN.fullmatch(case_id):
        raise ValueError("Expected a case ID such as CASE-1003")
    vendor_id = case_id.replace("CASE-", "VND-")
    if "-V" in vendor_id:
        vendor_id = vendor_id.replace("-V", "-v")
    packet_root = (SAMPLE_DATA_DIR / "vendor-packets" / vendor_id).resolve()
    case_path = packet_root / "case.json"
    if not case_path.is_file():
        raise FileNotFoundError(f"No sample packet found for {case_id}: {case_path}")

    case = json.loads(case_path.read_text(encoding="utf-8"))
    if case.get("case_id") != case_id:
        raise ValueError("case.json does not match the requested case ID")
    verified = []
    digests = []
    for document in case.get("documents", []):
        relative_path = Path(document["path"])
        source_path = (SAMPLE_DATA_DIR / relative_path).resolve()
        if packet_root not in source_path.parents or not source_path.is_file():
            raise ValueError(f"Document path is outside the case packet or missing: {relative_path}")
        content = source_path.read_bytes()
        actual_sha256 = hashlib.sha256(content).hexdigest()
        if actual_sha256 != document.get("sha256"):
            raise ValueError(f"SHA-256 mismatch for {relative_path}")
        digests.append((document["type"], actual_sha256))
        verified.append((relative_path.name, content, document["type"], actual_sha256))

    aggregate = hashlib.sha256(
        json.dumps(sorted(digests), separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if aggregate != case.get("evidence_digest"):
        raise ValueError("Aggregate evidence digest does not match case.json")
    return case, case_path.read_bytes(), verified


def list_sample_cases():
    """Return sample case IDs available in the shared synthetic dataset."""
    case_ids = []
    for case_path in sorted((SAMPLE_DATA_DIR / "vendor-packets").glob("VND-*/case.json")):
        case = json.loads(case_path.read_text(encoding="utf-8"))
        case_id = case.get("case_id")
        if isinstance(case_id, str) and CASE_ID_PATTERN.fullmatch(case_id):
            case_ids.append(case_id)
    return case_ids
