"""Milestone 1 portal shell: Cognito role resolution, Home, and Agent Catalog."""

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlencode

import streamlit as st


PORTAL_DIR = Path(__file__).resolve().parents[1]
RISK_SOURCE_DIR = PORTAL_DIR.parent / "ai-agent-risk" / "src"
sys.path.insert(0, str(RISK_SOURCE_DIR))

from appconfig import load_configuration
from upload_case import list_sample_cases, load_verified_packet


@st.cache_data(ttl=60)
def load_portal_configuration(profile_variable, application_variable, environment_variable):
    return load_configuration(
        profile_variable, application_variable, environment_variable
    )[0]


PORTAL_CATALOG = load_portal_configuration(
    "PORTAL_APPCONFIG_CATALOG_PROFILE_ID",
    "PORTAL_APPCONFIG_APPLICATION_ID",
    "PORTAL_APPCONFIG_ENVIRONMENT_ID",
)
ROLE_BY_GROUP = {role["group"]: role for role in PORTAL_CATALOG["roles"]}
WORKFLOW_POLICY = load_portal_configuration(
    "RISK_APPCONFIG_PROFILE_ID",
    "RISK_APPCONFIG_APPLICATION_ID",
    "RISK_APPCONFIG_ENVIRONMENT_ID",
)["workflow_permissions"]


st.set_page_config(
    page_title="Enterprise AI Platform",
    page_icon="◇",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    [data-testid="stSidebar"] {
        background: #f5f7fa;
        border-right: 1px solid #e2e8f0;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: #536273;
    }
    .platform-title {
        color: #172b4d;
        font-size: 1.55rem;
        font-weight: 650;
        letter-spacing: -0.02em;
        padding-top: 0.35rem;
    }
    .section-title {
        color: #172b4d;
        font-size: 1.35rem;
        font-weight: 600;
    }
    .muted {
        color: #627184;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def session_user():
    return st.session_state.get("cognito_user")


def cognito_login_url():
    """Build the Cognito authorization URL when local settings are configured."""
    domain = os.getenv("COGNITO_HOSTED_UI_DOMAIN", "").rstrip("/")
    client_id = os.getenv("COGNITO_CLIENT_ID", "")
    callback_url = os.getenv("COGNITO_CALLBACK_URL", "")
    if not all((domain, client_id, callback_url)):
        return None
    query = urlencode(
        {
            "client_id": client_id,
            "response_type": "code",
            "scope": "openid email profile",
            "redirect_uri": callback_url,
            "state": "portal-local-demo",
            "prompt": "login",
        }
    )
    return f"{domain}/oauth2/authorize?{query}"


def cognito_logout_url():
    """Build the Cognito managed sign-out URL."""
    domain = os.getenv("COGNITO_HOSTED_UI_DOMAIN", "").rstrip("/")
    client_id = os.getenv("COGNITO_CLIENT_ID", "")
    callback_url = os.getenv("COGNITO_CALLBACK_URL", "").rstrip("/")
    if not all((domain, client_id, callback_url)):
        return None
    query = urlencode({"client_id": client_id, "logout_uri": callback_url})
    return f"{domain}/logout?{query}"


def exchange_code_for_user(code):
    """Exchange Cognito's authorization code and read display claims."""
    domain = os.environ["COGNITO_HOSTED_UI_DOMAIN"].rstrip("/")
    client_id = os.environ["COGNITO_CLIENT_ID"]
    callback_url = os.environ["COGNITO_CALLBACK_URL"]
    request = urllib.request.Request(
        f"{domain}/oauth2/token",
        data=urlencode(
            {
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code": code,
                "redirect_uri": callback_url,
            }
        ).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        tokens = json.load(response)
    claims = decode_id_token_claims(tokens["id_token"])
    return {
        "email": claims.get("email"),
        "username": claims.get("cognito:username"),
        "groups": claims.get("cognito:groups", []),
        "id_token": tokens["id_token"],
    }


def decode_id_token_claims(token):
    """Decode display claims; this is not signature validation or authorization."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Cognito returned an invalid ID token.")
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def process_callback():
    params = st.query_params
    if "error" in params:
        description = params.get("error_description")
        suffix = f": {description}" if description else ""
        st.error(f"Cognito sign-in failed: {params['error']}{suffix}")
        return
    if "code" not in params:
        return
    if params.get("state") != "portal-local-demo":
        st.error("Cognito returned an unexpected sign-in state. Restart sign-in from the portal.")
        return
    st.info("Cognito sign-in returned to the portal. Completing sign-in…")
    try:
        st.session_state["cognito_user"] = exchange_code_for_user(params["code"])
        st.query_params.clear()
        st.rerun()
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        st.error(f"Cognito token exchange failed ({error.code}): {details}")
    except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError) as error:
        st.error(f"Could not complete Cognito sign-in: {error}")


def resolve_roles(user):
    groups = user.get("groups") or []
    if isinstance(groups, str):
        groups = [groups]
    return [ROLE_BY_GROUP[group] for group in groups if group in ROLE_BY_GROUP]


def render_home(user, roles):
    st.markdown('<div class="section-title">Home</div>', unsafe_allow_html=True)
    if user:
        role_names = ", ".join(role["name"] for role in roles) or "No mapped portal role"
        st.markdown(f"Welcome, **{user.get('email') or user.get('username') or 'user'}**")
        st.caption(f"Portal role: {role_names}")
        if not roles:
            st.warning("Your Cognito groups do not map to a portal role yet. Contact the platform administrator.")
    else:
        st.info("Sign in to see your portal role and available agents.")

    st.markdown("### Platform status")
    metric_specs = [
        ("Registered agents", "Agent runtime inventory is not connected yet."),
        ("Task success", "Evaluation data is not connected yet."),
        ("Pending approvals", "Review cases in Risk & Compliance."),
        ("Cost per request", "Cost reporting is planned for Milestone 5."),
        ("Agent health", "Runtime monitoring is planned for Milestone 5."),
    ]
    columns = st.columns(len(metric_specs))
    for column, (label, detail) in zip(columns, metric_specs):
        with column:
            st.metric(label, "—")
            st.caption(detail)

    st.markdown("### Get started")
    st.write("Browse the Agent Catalog or open Risk & Compliance to work with vendor cases.")


def render_agent_catalog(user, roles):
    st.markdown('<div class="section-title">Agent Catalog</div>', unsafe_allow_html=True)
    if not user:
        st.info("Sign in to view agents available to your portal role.")
        return
    if not roles:
        st.warning("No configured catalog access is associated with your Cognito groups.")
        return

    user_groups = {role["group"] for role in roles}
    visible_agents = [
        agent
        for agent in PORTAL_CATALOG["agents"]
        if user_groups.intersection(agent["available_to"])
    ]
    st.caption("Catalog access is based on the Cognito groups associated with your signed-in account.")

    if not visible_agents:
        st.info("No agents are configured for your role yet.")
        return

    for agent in visible_agents:
        with st.container(border=True):
            title_col, status_col = st.columns([4, 1])
            with title_col:
                st.subheader(agent["name"])
            with status_col:
                st.markdown(f"**{agent['status']}**")
            st.write(agent["description"])
            st.caption(
                f"Project: `{agent['project']}` · "
                f"Delivery milestone: {agent['milestone']} · "
                f"Agent ID: `{agent['id']}`"
            )


def render_risk_compliance(user, roles):
    st.markdown('<div class="section-title">Risk & Compliance</div>', unsafe_allow_html=True)
    if not user:
        st.info("Sign in to access vendor case workflows.")
        return
    groups = {role["group"] for role in roles}
    actions = WORKFLOW_POLICY["actions"]
    views = []
    if groups.intersection(actions["upload"]["groups"]):
        views.append("Submit case")
    if groups.intersection(
        actions["approve_case"]["groups"] + actions["add_review_note"]["groups"]
    ):
        views.append("Human approvals")
    if groups.intersection(actions["read_case"]["groups"]):
        views.append("Assessment review")
    if not views:
        st.warning("No risk workflow permissions are associated with this account.")
        return

    selected = st.radio("Risk workflow", views, horizontal=True, key="risk_workflow_view")
    if selected == "Human approvals":
        render_human_approvals(user, roles)
    elif selected == "Assessment review":
        render_assessment_review(user, roles)
    else:
        render_case_intake(user)


def render_case_intake(user):
    api_url = os.getenv("RISK_CASE_INTAKE_URL")
    st.subheader("Submit a vendor case")
    if not api_url:
        st.warning("Set RISK_CASE_INTAKE_URL from the AiAgentRiskStorage stack output.")
        return

    case_ids = list_sample_cases()
    case_id = st.selectbox("Sample case", case_ids, key="risk_sample_case_id")
    try:
        case, _, documents = load_verified_packet(case_id)
        st.write(f"**{case['vendor']['legal_name']}** · {case['vendor']['service']}")
        st.caption(
            f"{len(documents)} verified documents · Policy {case['policy_version']} · "
            f"Evidence digest {case['evidence_digest'][:12]}…"
        )
        if st.button("Submit case", type="primary", key="submit_risk_case"):
            request_body = {
                "case": case,
                "documents": [
                    {
                        "filename": filename,
                        "document_type": document_type,
                        "sha256": digest,
                        "content_base64": base64.b64encode(content).decode("ascii"),
                    }
                    for filename, content, document_type, digest in documents
                ],
            }
            request = urllib.request.Request(
                api_url,
                data=json.dumps(request_body).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {user['id_token']}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.load(response)
            st.success(
                f"{result['case_id']} submitted. The assessment workflow has started; this can take a few minutes."
            )
            st.code(result["execution_arn"], language="text")
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        try:
            message = json.loads(details).get("message", details)
        except json.JSONDecodeError:
            message = details
        st.error(f"Case submission failed ({error.code}): {message}")
    except (OSError, ValueError, KeyError, urllib.error.URLError) as error:
        st.error(f"Case could not be submitted: {error}")


def render_human_approvals(user, roles):
    st.subheader("Human Approvals")
    groups = {role["group"] for role in roles}
    actions = WORKFLOW_POLICY["actions"]
    available = [label for label, grant in (
        ("Approval", "approve_case"), ("Analyst review", "add_review_note")
    ) if groups.intersection(actions[grant]["groups"])]
    if not user or not available:
        st.info("Sign in with a reviewer or approver role.")
        return
    review = st.radio("Case task", available, horizontal=True) == "Analyst review"
    task = "review" if review else "approval"
    intake_url = os.getenv("RISK_CASE_INTAKE_URL")
    if not intake_url:
        st.warning("Set RISK_CASE_INTAKE_URL from the AiAgentRiskStorage stack output.")
        return
    case_key = f"{task}_case_id"
    with st.form(f"load_{task}_case"):
        entered_case_id = st.text_input("Case ID", placeholder="CASE-1003").strip().upper()
        submitted = st.form_submit_button("Load assessment")
    if submitted:
        st.session_state[case_key] = entered_case_id
        if not entered_case_id:
            st.warning("Enter a case ID, such as CASE-1003.")
    case_id = st.session_state.get(case_key)
    if not case_id:
        return

    url = f"{intake_url.rstrip('/')}/{quote(case_id, safe='')}/{task}"
    headers = {"Authorization": f"Bearer {user['id_token']}"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15) as response:
            result = json.load(response)
        assessment = result["assessment"]
        run_id = assessment["run_id"]
        st.caption(f"{case_id} · Assessment {run_id}")
        if not review:
            st.write(assessment["approval_requirements"])
        with st.expander("Assessment findings", expanded=True):
            st.json(assessment["findings"], expanded=False)

        recorded = result["recorded_action"]
        note = None
        if recorded:
            labels = {"approve": "Approved", "reject": "Rejected", "request_evidence": "More evidence required"}
            st.write(f"Recorded decision: {labels[recorded]}")
            if result.get("review_note"):
                st.write(result["review_note"])
            action = recorded if result["callback_pending"] and st.button("Retry workflow delivery", key=f"retry_{run_id}") else None
        elif review:
            with st.form(f"review_{run_id}"):
                note = st.text_area("Evidence needed", max_chars=2000).strip()
                submitted = st.form_submit_button("Request more evidence")
            if submitted and not note:
                st.warning("Describe the evidence needed before submitting.")
            action = "request_evidence" if submitted and note else None
        else:
            if not result["can_approve"]:
                eligible = ", ".join(result.get("eligible_approver_groups", []))
                st.info(f"Approval is available to a member of: {eligible}.")
            else:
                eligible = ", ".join(result.get("eligible_approver_groups", []))
                st.caption(f"One approval from a member of {eligible} is sufficient.")
            approve, reject = st.columns(2)
            approved = approve.button("Approve", key=f"approve_{run_id}", disabled=not result["can_approve"])
            rejected = reject.button("Reject", key=f"reject_{run_id}")
            action = "approve" if approved else "reject" if rejected else None
        if action:
            request = urllib.request.Request(
                url,
                data=json.dumps({"run_id": run_id, "action": action, "note": note}).encode(),
                headers={**headers, "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                st.success(json.load(response)["message"])
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        try:
            details = json.loads(details).get("message", details)
        except json.JSONDecodeError:
            pass
        st.error(f"Case decision request failed ({error.code}): {details}")
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Case decision request failed: {error}")


def render_assessment_review(user, roles):
    st.subheader("Assessment Review")
    if not user or not any(role["group"] in WORKFLOW_POLICY["actions"]["read_case"]["groups"] for role in roles):
        st.info("Sign in with a case reader role to inspect assessment evidence.")
        return
    intake_url = os.getenv("RISK_CASE_INTAKE_URL")
    if not intake_url:
        st.warning("Set RISK_CASE_INTAKE_URL from the AiAgentRiskStorage stack output.")
        return
    with st.form("load_assessment_review"):
        entered_case_id = st.text_input("Case ID", placeholder="CASE-1011").strip().upper()
        submitted = st.form_submit_button("Load assessment")
    if submitted:
        st.session_state["assessment_review_case_id"] = entered_case_id
    case_id = st.session_state.get("assessment_review_case_id")
    if not case_id:
        return

    url = f"{intake_url.rstrip('/')}/{quote(case_id, safe='')}/assessment"
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {user['id_token']}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
        assessment = result["assessment"]
        st.caption(
            f"{case_id} · Run {assessment['run_id']} · Policy {assessment['policy_version']} · "
            f"Risk {assessment['risk_level']} · {assessment['decision']['outcome']}"
        )
        st.write(assessment["summary"])
        for finding in assessment["findings"]:
            title = f"{finding['rule_id']} · {finding['outcome']}"
            with st.expander(title):
                st.markdown("**Business requirement**")
                st.write(finding["requirement"])
                st.markdown("**Assessment rationale**")
                st.write(finding["rationale"])
                for index, citation in enumerate(finding["evidence"], start=1):
                    st.markdown(f"**Cited evidence {index} · {citation['document_type']}**")
                    st.code(citation["quote"], language="text")
                    source = result["source_documents"].get(citation["document_type"])
                    if source:
                        with st.expander(f"View source · {citation['document_type']}", expanded=False):
                            st.code(source, language="text")
        if assessment.get("citation_warnings"):
            st.warning("Some quoted text did not exactly match the source documents.")
            st.write(assessment["citation_warnings"])
        st.markdown("**Approval requirements**")
        st.write(assessment["approval_requirements"] or "None")
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        try:
            details = json.loads(details).get("message", details)
        except json.JSONDecodeError:
            pass
        st.error(f"Assessment could not be loaded ({error.code}): {details}")
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Assessment could not be loaded: {error}")


process_callback()

pages = [
    "Home",
    "AI Assistant",
    "Document Processing",
    "Risk & Compliance",
    "Agent Catalog",
    "AI Governance",
    "AI Operations",
]
if st.session_state.get("selected_page") not in pages:
    st.session_state["selected_page"] = "Home"

with st.sidebar:
    st.markdown("### Enterprise AI Platform")
    selected_page = st.radio("Portal", pages, label_visibility="collapsed", key="selected_page")

header_left, header_right = st.columns([8, 2])
with header_left:
    st.markdown('<div class="platform-title">Enterprise AI Platform</div>', unsafe_allow_html=True)
with header_right:
    user = session_user()
    roles = resolve_roles(user) if user else []
    login_url = cognito_login_url()
    if user:
        st.write(user.get("email") or user.get("username") or "Signed in")
        st.caption(", ".join(role["name"] for role in roles) or "No mapped portal role")
        logout_url = cognito_logout_url()
        if logout_url:
            st.link_button("Log out", logout_url, use_container_width=True)
    elif login_url:
        st.link_button("Log in", login_url, use_container_width=True)
    else:
        st.button("Log in", disabled=True, use_container_width=True)

st.divider()

if selected_page == "Home":
    render_home(user, roles)
elif selected_page == "Agent Catalog":
    render_agent_catalog(user, roles)
elif selected_page == "Risk & Compliance":
    render_risk_compliance(user, roles)
else:
    st.markdown(f'<div class="section-title">{selected_page}</div>', unsafe_allow_html=True)
    st.info("This section is planned for a later delivery milestone.")
