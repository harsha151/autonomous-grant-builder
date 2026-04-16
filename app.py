"""
Autonomous Grant Proposal Builder — Streamlit UI
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import json
import threading
import time
from datetime import datetime

import streamlit as st

from state.machine import State
from agent.orchestrator import GrantOrchestrator
from evaluation.scenarios import SCENARIOS, get_scenario_by_name
from observability.logger import list_runs, load_run

# ──────────────────────────────────────────────────────────────────
# Page config
# ──────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Grant Builder",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
  :root {
    --teal: #0A7E8C; --mint: #04D9C4; --dark: #0D1F2D;
    --card: #132637; --accent: #F0A500;
  }
  .stApp { background-color: #0D1F2D; color: #E8F7F8; }
  .stSidebar { background-color: #132637 !important; }
  h1, h2, h3 { color: #04D9C4 !important; }
  .metric-card {
    background: #132637; border-left: 4px solid #0A7E8C;
    padding: 12px 16px; border-radius: 8px; margin: 6px 0;
  }
  .state-badge {
    display: inline-block; padding: 4px 12px; border-radius: 20px;
    font-weight: bold; font-size: 0.9em;
  }
  .state-IDLE        { background: #1B3A4B; color: #94A3B8; }
  .state-RESEARCHING { background: #0A4A6E; color: #38BDF8; }
  .state-BUDGETING   { background: #5B4400; color: #F0A500; }
  .state-DRAFTING    { background: #065A44; color: #04D9C4; }
  .state-REVIEWING   { background: #581C87; color: #D8B4FE; }
  .state-DONE        { background: #064E3B; color: #34D399; }
  .state-ERROR       { background: #4C1D1D; color: #F87171; }
  .msg-system { background: #1B3A4B; border-radius: 8px; padding: 10px; margin: 4px 0; }
  .msg-user { background: #0D3D2A; border-radius: 8px; padding: 10px; margin: 4px 0; color: #04D9C4;}
  .msg-assistant-researcher { background: #0A4A6E; border-left: 4px solid #38BDF8; border-radius: 8px; padding: 10px; margin: 4px 0; }
  .msg-assistant-budgeter { background: #5B4400; border-left: 4px solid #F0A500; border-radius: 8px; padding: 10px; margin: 4px 0; }
  .msg-assistant-drafter { background: #065A44; border-left: 4px solid #04D9C4; border-radius: 8px; padding: 10px; margin: 4px 0; }
  .msg-assistant-reviewer { background: #581C87; border-left: 4px solid #D8B4FE; border-radius: 8px; padding: 10px; margin: 4px 0; }
  .stButton > button {
    background-color: #0A7E8C; color: white;
    border: none; border-radius: 6px; font-weight: bold;
  }
  .stButton > button:hover { background-color: #04D9C4; color: #0D1F2D; }
  pre { background: #1B3A4B !important; color: #04D9C4 !important; }
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────
# Session state initialization
# ──────────────────────────────────────────────────────────────────
def init_state():
    defaults = {
        "current_state": "IDLE",
        "state_history": [],
        "agent_messages": [],
        "final_doc": "",
        "metrics": {},
        "run_id": None,
        "running": False,
        "stop_flag": False,
        "error": None,
        "run_complete": False,
        "eval_results": None,
        "eval_report": "",
        "memory": {}
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

# ──────────────────────────────────────────────────────────────────
# Sidebar — Run Controls
# ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📝 Grant Proposal Builder")
    st.markdown("---")
    st.markdown("### ⚙️ Run Controls")

    provider_names = ["Groq", "OpenAI", "Google Gemini"]
    selected_provider = st.selectbox("API Provider", provider_names, index=0)

    key_env = f"{selected_provider.upper().replace(' ', '_')}_API_KEY"
    api_key_val = os.getenv(key_env, "")
    api_key = st.text_input(f"{selected_provider} API Key", type="password",
                             value=api_key_val,
                             help=f"Your {selected_provider} API Key")

    seed = st.number_input("Seed 🎲", min_value=0, max_value=9999, value=42)

    scenario_names = ["custom"] + [s["name"] for s in SCENARIOS]
    selected_scenario = st.selectbox("Scenario", scenario_names, index=0)

    st.markdown("---")
    col1, col2 = st.columns(2)
    start_btn = col1.button("▶ Start", use_container_width=True, disabled=st.session_state.running)
    reset_btn = col2.button("↺ Reset", use_container_width=True)
    stop_btn  = st.button("⏹ Stop", use_container_width=True, disabled=not st.session_state.running)

    st.markdown("---")
    st.markdown("### 📊 Evaluation")
    eval_btn = st.button("Run Evaluation", use_container_width=True)

    st.markdown("---")
    st.markdown("### 📜 Past Runs")
    past_runs = list_runs(10)
    if past_runs:
        run_options = {f"{r['run_id']} ({r['scenario']})": r['run_id'] for r in past_runs}
        selected_past = st.selectbox("Load Past Run", ["—"] + list(run_options.keys()))
        if selected_past != "—" and st.button("Load", key="load_btn"):
            run_id = run_options[selected_past]
            record = load_run(run_id)
            if record:
                st.session_state.current_state = record.state_history[-1]["next_state"] if record.state_history else "IDLE"
                st.session_state.state_history = record.state_history
                st.session_state.agent_messages = [m.model_dump() for m in record.agent_messages]
                st.session_state.final_doc = record.final_doc or ""
                st.session_state.metrics = record.metrics or {}
                st.session_state.run_id = record.run_id
                st.rerun()

# ──────────────────────────────────────────────────────────────────
# Main content area
# ──────────────────────────────────────────────────────────────────
st.markdown("# 📝 Autonomous Grant Proposal Builder")
st.markdown("*Multi-Agent System: Researcher → Budgeter → Drafter ↔ Reviewer*")

default_topic = ""
if selected_scenario != "custom":
    sc = get_scenario_by_name(selected_scenario)
    if sc:
        default_topic = sc["topic"]

topic_input = st.text_area(
    "💡 Grant Topic",
    value=default_topic,
    height=80,
    placeholder="E.g., Integrating AI for early detection of rare diseases in rural healthcare clinics...",
)

# ──────────────────────────────────────────────────────────────────
# Handlers
# ──────────────────────────────────────────────────────────────────
def do_reset():
    for k in ["current_state", "state_history", "agent_messages", "final_doc", "metrics", "run_id", "running", "stop_flag", "error", "run_complete", "memory"]:
        if k == "current_state":
            st.session_state[k] = "IDLE"
        elif k in ("running", "stop_flag", "run_complete"):
            st.session_state[k] = False
        elif k in ("error", "run_id", "final_doc"):
            st.session_state[k] = None if k != "final_doc" else ""
        elif k == "metrics" or k == "memory":
            st.session_state[k] = {}
        else:
            st.session_state[k] = []

if reset_btn:
    do_reset()
    st.rerun()

if stop_btn:
    st.session_state.stop_flag = True

def run_agent():
    try:
        def on_state_change(state: str, sm_dict: dict):
            st.session_state.current_state = state
            st.session_state.state_history = sm_dict.get("history", [])

        def on_message(role: str, content: str):
            st.session_state.agent_messages.append({
                "role": role, "content": content,
                "timestamp": datetime.utcnow().isoformat(),
            })

        def stop_flag():
            return st.session_state.stop_flag

        agent = GrantOrchestrator(api_key=api_key, provider=selected_provider)
        result = agent.run(
            topic=topic_input,
            seed=seed,
            scenario=selected_scenario,
            on_state_change=on_state_change,
            on_message=on_message,
            stop_flag=stop_flag,
        )

        st.session_state.run_id   = result["run_id"]
        st.session_state.final_doc = result["final_doc"]
        st.session_state.metrics   = result["metrics"]
        st.session_state.error     = result["error"]
        st.session_state.memory    = result.get("memory", {})
        st.session_state.running   = False
        st.session_state.run_complete = True
        if result.get("state"):
            st.session_state.state_history = result["state"].get("history", [])
            st.session_state.current_state = result["state"].get("current_state", "DONE")
    except Exception as e:
        st.session_state.error = "Orchestrator Error: " + str(e)
        st.session_state.running = False
        st.session_state.run_complete = True


if start_btn:
    if not api_key:
        st.error(f"⚠️ Please enter your {selected_provider} API Key in the sidebar.")
    elif not topic_input.strip():
        st.error("⚠️ Please enter a grant topic.")
    else:
        do_reset()
        st.session_state.running = True
        t = threading.Thread(target=run_agent, daemon=True)
        try:
            from streamlit.runtime.scriptrunner import add_script_run_ctx
            add_script_run_ctx(t)
        except ImportError:
            pass
        t.start()


# ──────────────────────────────────────────────────────────────────
# Columns for UI Dashboard
# ──────────────────────────────────────────────────────────────────
st.markdown("---")

col_state, col_agent = st.columns([1, 2])

with col_state:
    st.markdown("### 🔄 State Machine")
    current = st.session_state.current_state
    st.markdown(f'<div class="state-badge state-{current}">{current}</div>', unsafe_allow_html=True)

    if st.session_state.running:
        st.info("⏳ Agents are working...")

    ALL_STATES = ["IDLE", "RESEARCHING", "BUDGETING", "DRAFTING", "REVIEWING", "DONE", "ERROR"]
    for s in ALL_STATES:
        is_current = s == current
        icon = "▶" if is_current else " "
        color = "#04D9C4" if is_current else "#556677"
        bg_col = "#0D3D2A" if is_current else "#1B2B38"
        if is_current and s == "REVIEWING":
            bg_col = "#3B0764"
        st.markdown(
            f'<div style="padding:4px 8px; margin:2px; border-radius:4px; '
            f'background: {bg_col}; '
            f'color: {color}; font-size: 0.85em;">'
            f'{icon} {s}</div>',
            unsafe_allow_html=True
        )

    st.markdown("#### Transition Log")
    history = st.session_state.state_history
    if history:
        for t in history[-6:]:
            st.markdown(
                f'<div style="font-size:0.75em; color:#94A3B8; padding:2px 0;">'
                f'<b style="color:#0A7E8C">{t["previous_state"]}</b> '
                f'→ <span style="color:#F0A500">{t["event"]}</span> '
                f'→ <b style="color:#04D9C4">{t["next_state"]}</b></div>',
                unsafe_allow_html=True
            )
    else:
        st.caption("No transitions yet.")

with col_agent:
    st.markdown("### 🤖 Agent Interactions")
    messages = st.session_state.agent_messages
    if messages:
        # Show only last 10 messages to avoid clutter
        for msg in messages[-10:]:
            role = msg["role"]
            content = msg["content"]
            display_content = content[:300] + "..." if len(content) > 300 and role != "user" else content
            
            icon = "👤" if role == "user" else "🤖"
            css_class = "msg-system"
            if role == "user": css_class = "msg-user"
            elif role == "assistant_researcher": css_class = "msg-assistant-researcher"; icon = "🔬"
            elif role == "assistant_budgeter": css_class = "msg-assistant-budgeter"; icon = "💰"
            elif role == "assistant_drafter": css_class = "msg-assistant-drafter"; icon = "✍️"
            elif role == "assistant_reviewer": css_class = "msg-assistant-reviewer"; icon = "🧐"

            ts = msg.get("timestamp", "")[:19]
            st.markdown(
                f'<div class="{css_class}">'
                f'<small style="color:#A1A1AA">{icon} {role.replace("assistant_", "").upper()} · {ts}</small><br>'
                f'<span style="font-size:0.9em">{display_content}</span></div>',
                unsafe_allow_html=True
            )
    else:
        st.caption("Agent messages will appear here during a run.")

# ──────────────────────────────────────────────────────────────────
# Metrics Dashboard
# ──────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("### 📊 Metrics Dashboard")

metrics = st.session_state.metrics
m1, m2, m3, m4 = st.columns(4)

initial_sc = metrics.get('initial_score', 0)
impr_sc = metrics.get('improvement_score', 0)
rubric_delta = impr_sc - initial_sc if initial_sc and impr_sc else 0

m1.metric("⭐ Final Rubric Score", f"{impr_sc}/40", delta=int(rubric_delta))
m2.metric("🔄 Rounds of Revision", metrics.get("revision_count", 0))
m3.metric("💰 Estimated Budget", f"${metrics.get('total_budget', 0):,.2f}")
m4.metric("📄 Draft Word Count", len(st.session_state.final_doc.split()) if st.session_state.final_doc else 0)

# Section Memory Expanders
if st.session_state.memory:
    st.markdown("### 🧠 Internal Section Memory")
    m_data = st.session_state.memory
    with st.expander("🔬 Research Needs"):
        st.json(m_data.get("research_needs", []))
    with st.expander("💰 Cost Estimation Module"):
        st.json(m_data.get("budget_items", []))
    with st.expander("🧐 Reviewer Feedback"):
        st.json(m_data.get("rubric_scores", {}))
        st.markdown(f"**Feedback:** {m_data.get('reviewer_feedback', 'N/A')}")

# ──────────────────────────────────────────────────────────────────
# Output Document
# ──────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("### 🖺 Final Grant Proposal Draft")

if st.session_state.final_doc:
    st.markdown(st.session_state.final_doc)
    st.download_button(
        "⬇️ Download Proposal (.md)",
        data=st.session_state.final_doc,
        file_name=f"proposal_{st.session_state.run_id or 'output'}.md",
        mime="text/markdown",
    )
elif st.session_state.error:
    st.error(f"❌ Error: {st.session_state.error}")
elif st.session_state.running:
    st.info("⏳ Proposal will appear here once finalized...")
    
# Auto-refresh loop
if st.session_state.running:
    time.sleep(0.5)
    st.rerun()

if st.session_state.run_complete:
    st.session_state.run_complete = False
    st.rerun()
