"""Render human-readable policy files from the canonical rule catalog."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTICE = "SYNTHETIC DEMO DATA — NOT A REAL COMPANY, TAX FORM, AUDIT OR LEGAL DOCUMENT."
DOMAINS = {
    "procurement": "Procurement",
    "information_security": "Information Security",
    "vendor_risk": "Vendor Risk",
}


def render_rule(rule):
    lines = [
        f"## {rule['id']} — {rule['type'].replace('_', ' ').title()}",
        f"**Applies when:** {rule['applies_when']}",
    ]
    fields = [
        ("policy_intent", "Policy intent"),
        ("requirement", "Requirement"),
        ("evidence", "Evidence to inspect"),
        ("considerations", "Considerations"),
        ("decision_guidance", "Decision guidance"),
        ("if_missing_or_failed", "If missing or failed"),
        ("if_conflicting_or_unreadable", "If conflicting or unreadable"),
        ("if_missing_or_digest_invalid", "If missing or digest invalid"),
        ("group", "Required group"),
        ("required_action", "Required action"),
        ("boundary", "Boundary"),
        ("on_trigger_escalation_group", "Escalation group"),
        ("on_trigger_required_action", "Escalation action"),
        ("if_no_trigger", "If no trigger"),
    ]
    for key, label in fields:
        if key in rule:
            value = rule[key]
            rendered = ", ".join(value) if isinstance(value, list) else value
            lines.append(f"**{label}:** {rendered}")
    if "condition" in rule:
        condition = json.dumps(rule["condition"], sort_keys=True)
        lines.append(f"**Machine condition:** `{condition}`")
    return "\n".join(lines)


def render_policy_docs():
    catalog = json.loads((ROOT / "policies" / "rules.json").read_text(encoding="utf-8"))
    version = catalog["policy_version"]
    effective_date = catalog["effective_date"]
    header = f"{NOTICE}\n\nPolicy version: {version} | Effective: {effective_date}\n\n"
    for domain, title in DOMAINS.items():
        rules = [rule for rule in catalog["rules"] if rule["domain"] == domain]
        rendered = f"# {title} policy\n\n{header}"
        rendered += "\n\n".join(render_rule(rule) for rule in rules) + "\n"
        (ROOT / "policies" / f"{domain}_policy.md").write_text(rendered, encoding="utf-8")
    controls = [rule for rule in catalog["rules"] if rule["type"] == "workflow_control"]
    rendered = f"# Workflow controls\n\n{header}"
    rendered += "\n\n".join(render_rule(rule) for rule in controls) + "\n"
    (ROOT / "policies" / "workflow_controls.md").write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    render_policy_docs()
    print("Rendered policy documents from policies/rules.json")
