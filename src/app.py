import asyncio
import streamlit as st
from agent import generate_approved_patch, investigate_issue

st.set_page_config(
    page_title="PatchPilot MCP — Autonomous Issue Investigator",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- CUSTOM OBSIDIAN DEV-TOOL THEME (Linear / Vercel Inspired) ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

    /* Hide default Streamlit chrome */
    #MainMenu, footer, header {visibility: hidden;}
    [data-testid="stSidebar"], [data-testid="collapsedControl"] {display: none;}

    /* Base dark obsidian canvas */
    .stApp {
        background-color: #09090B;
        color: #FAFAFA;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    .block-container {
        max-width: 1120px;
        padding-top: 2.2rem;
        padding-bottom: 4rem;
    }

    /* Top Brand Bar */
    .nav-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding-bottom: 1.25rem;
        margin-bottom: 1.75rem;
        border-bottom: 1px solid #27272A;
    }
    .brand-title {
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: -0.025em;
        color: #FAFAFA;
        display: flex;
        align-items: center;
        gap: 0.6rem;
    }
    .brand-badge {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.72rem;
        font-weight: 500;
        padding: 0.2rem 0.55rem;
        border-radius: 999px;
        background: rgba(16, 185, 129, 0.12);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.3);
    }
    .nav-meta {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.78rem;
        color: #71717A;
    }

    /* Inputs & Buttons */
    div[data-testid="stTextInput"] input,
    div[data-testid="stNumberInput"] input {
        background-color: #121215 !important;
        border: 1px solid #27272A !important;
        border-radius: 8px !important;
        color: #FAFAFA !important;
        font-family: 'JetBrains Mono', monospace !important;
        font-size: 0.88rem !important;
        height: 42px !important;
    }
    div[data-testid="stTextInput"] input:focus,
    div[data-testid="stNumberInput"] input:focus {
        border-color: #10B981 !important;
        box-shadow: 0 0 0 1px #10B981 !important;
    }
    div[data-testid="stTextInput"] label,
    div[data-testid="stNumberInput"] label {
        font-size: 0.75rem !important;
        font-weight: 500 !important;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #A1A1AA !important;
    }

    /* Primary Button */
    div.stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #10B981 0%, #059669 100%) !important;
        color: #042F2E !important;
        font-weight: 600 !important;
        border: none !important;
        border-radius: 8px !important;
        height: 42px !important;
        font-size: 0.9rem !important;
        transition: all 0.15s ease;
    }
    div.stButton > button[kind="primary"]:hover {
        filter: brightness(1.08);
        transform: translateY(-1px);
    }

    /* Section Labels */
    .section-kicker {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #71717A;
        margin-top: 1.75rem;
        margin-bottom: 0.75rem;
    }

    /* Trace Step Card */
    .trace-card {
        background: #111114;
        border: 1px solid #27272A;
        border-left: 3px solid #10B981;
        border-radius: 8px;
        padding: 0.85rem 1.1rem;
        margin-bottom: 0.55rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .trace-left {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.84rem;
        color: #E4E4E7;
    }
    .trace-step {
        color: #34D399;
        font-weight: 600;
        margin-right: 0.6rem;
    }
    .trace-args {
        color: #A1A1AA;
    }
    .trace-latency {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        color: #71717A;
        background: #18181B;
        padding: 0.2rem 0.5rem;
        border-radius: 6px;
        border: 1px solid #27272A;
    }

    /* Bento Metric Cards */
    .bento-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 0.9rem;
        margin-bottom: 1rem;
    }
    .bento-card {
        background: #111114;
        border: 1px solid #27272A;
        border-radius: 10px;
        padding: 1rem 1.2rem;
    }
    .bento-label {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #71717A;
        margin-bottom: 0.35rem;
    }
    .bento-value {
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.02rem;
        font-weight: 600;
        color: #FAFAFA;
        word-break: break-word;
    }
    .conf-high { color: #34D399; }
    .conf-med { color: #FBBF24; }
    .conf-low { color: #F87171; }

    /* Report Detail Panel */
    .report-panel {
        background: #111114;
        border: 1px solid #27272A;
        border-radius: 10px;
        padding: 1.35rem 1.5rem;
        margin-bottom: 1.25rem;
    }
    .report-heading {
        font-size: 0.75rem;
        font-family: 'JetBrains Mono', monospace;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #34D399;
        margin-bottom: 0.35rem;
    }
    .report-body {
        font-size: 0.94rem;
        line-height: 1.6;
        color: #D4D4D8;
        margin-bottom: 1.1rem;
    }
    .report-body:last-child {
        margin-bottom: 0;
    }

    /* HITL Gate Banner */
    .hitl-box {
        background: linear-gradient(180deg, rgba(16, 185, 129, 0.06) 0%, rgba(17, 17, 20, 0.95) 100%);
        border: 1px solid rgba(16, 185, 129, 0.28);
        border-radius: 10px;
        padding: 1.2rem 1.4rem;
        margin-top: 1.25rem;
        margin-bottom: 0.9rem;
    }
    .hitl-title {
        font-weight: 600;
        font-size: 0.96rem;
        color: #FAFAFA;
        margin-bottom: 0.2rem;
    }
    .hitl-sub {
        font-size: 0.83rem;
        color: #A1A1AA;
    }

    /* Expander styling */
    div[data-testid="stExpander"] {
        background-color: #111114 !important;
        border: 1px solid #27272A !important;
        border-radius: 8px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- TOP HEADER BAR ---
st.markdown(
    """
    <div class="nav-header">
        <div class="brand-title">
            <span>⚡ PatchPilot</span>
            <span class="brand-badge">MCP AGENT v1.0</span>
        </div>
        <div class="nav-meta">gemini-3.5-flash-lite • stdio-mcp • pydantic</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- COMMAND BAR (Horizontal Target Selector) ---
c1, c2, c3, c4 = st.columns([2.2, 2.2, 1.4, 2.2], vertical_alignment="bottom")
with c1:
    owner = st.text_input("Owner", value="httpie", placeholder="e.g. fastapi")
with c2:
    repo = st.text_input("Repository", value="cli", placeholder="e.g. fastapi")
with c3:
    issue_number = st.number_input("Issue #", min_value=1, value=1553, step=1)
with c4:
    run_btn = st.button("Investigate Issue →", type="primary", use_container_width=True)

# Session state persistence
if "events" not in st.session_state:
    st.session_state.events = []
if "report" not in st.session_state:
    st.session_state.report = None
if "approved_patch" not in st.session_state:
    st.session_state.approved_patch = None


def render_trace_card(event: dict):
    args_str = ", ".join(f"{k}={repr(v)}" for k, v in event["args"].items())
    st.markdown(
        f"""
        <div class="trace-card">
            <div class="trace-left">
                <span class="trace-step">STEP {event['step']:02d}</span>
                <span>{event['tool']}</span><span class="trace-args">({args_str})</span>
            </div>
            <div class="trace-latency">{event['latency']:.2f}s</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander(f"Inspect raw MCP response ({event['tool']})", expanded=False):
        st.code(event["output"][:1800], language="text")


# --- EXECUTION STREAM ---
if run_btn:
    st.session_state.events = []
    st.session_state.report = None
    st.session_state.approved_patch = None

    st.markdown(
        f'<div class="section-kicker">Execution Trace • {owner}/{repo}#{issue_number}</div>',
        unsafe_allow_html=True,
    )
    trace_container = st.container()

    def handle_event(event: dict):
        st.session_state.events.append(event)
        with trace_container:
            if event["type"] == "tool_call":
                render_trace_card(event)

    with st.spinner("Agent reasoning over MCP tools..."):
        report = asyncio.run(
            investigate_issue(
                owner=owner.strip(),
                repo=repo.strip(),
                issue_number=int(issue_number),
                max_steps=8,
                on_event=handle_event,
            )
        )
        st.session_state.report = report

elif st.session_state.events:
    st.markdown(
        f'<div class="section-kicker">Execution Trace • {owner}/{repo}#{issue_number}</div>',
        unsafe_allow_html=True,
    )
    for event in st.session_state.events:
        if event["type"] == "tool_call":
            render_trace_card(event)

# --- STRUCTURED DIAGNOSIS REPORT ---
if st.session_state.report:
    report = st.session_state.report
    conf_lower = report.confidence.strip().lower()
    conf_cls = "conf-high" if "high" in conf_lower else ("conf-med" if "med" in conf_lower else "conf-low")

    st.markdown('<div class="section-kicker">Validated Root-Cause Diagnosis</div>', unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class="bento-grid">
            <div class="bento-card">
                <div class="bento-label">Suspect File</div>
                <div class="bento-value">{report.suspect_file}</div>
            </div>
            <div class="bento-card">
                <div class="bento-label">Target Lines</div>
                <div class="bento-value">{report.line_numbers}</div>
            </div>
            <div class="bento-card">
                <div class="bento-label">Evidence Confidence</div>
                <div class="bento-value {conf_cls}">{report.confidence.upper()}</div>
            </div>
        </div>

        <div class="report-panel">
            <div class="report-heading">01 // Issue Summary</div>
            <div class="report-body">{report.issue_summary}</div>
            <div class="report-heading">02 // Root Cause Analysis</div>
            <div class="report-body">{report.root_cause}</div>
            <div class="report-heading">03 // Proposed Engineering Plan</div>
            <div class="report-body">{report.proposed_fix_plan}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Raw Pydantic Schema Payload (JSON)"):
        st.json(report.model_dump())

    # --- HUMAN-IN-THE-LOOP APPROVAL GATE ---
    st.markdown(
        """
        <div class="hitl-box">
            <div class="hitl-title">🛡️ Human-in-the-Loop Approval Gate</div>
            <div class="hitl-sub">Write actions are locked until an engineer reviews the root-cause evidence above.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("Approve Diagnosis & Generate Patch Comment →", type="primary"):
        with st.spinner("Synthesizing markdown patch proposal..."):
            st.session_state.approved_patch = generate_approved_patch(
                owner=owner.strip(),
                repo=repo.strip(),
                issue_number=int(issue_number),
                report=report,
            )

    if st.session_state.approved_patch:
        st.markdown('<div class="section-kicker">Approved GitHub Comment & Patch</div>', unsafe_allow_html=True)
        st.markdown(st.session_state.approved_patch)
        with st.expander("Copy Raw Markdown"):
            st.code(st.session_state.approved_patch, language="markdown")