# main.py — EmNav Streamlit UI
# Run with: streamlit run main.py

import sys, os, json, uuid
from datetime import datetime

# ── PATH SETUP ─────────────────────────────────────────────────────────────────
# agent/ files use flat imports (from llm import ..., from policies import ...)
# so we add agent/ to sys.path. Root is added for memory.db etc.
ROOT = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(ROOT, "agent"))
sys.path.insert(0, ROOT)

import streamlit as st
import pandas as pd

from agent.emotion_detector import detect
from agent.state_classifier import classify
from agent.strategy_selector import select
from agent.response_generator import generate
from agent.llm import call_llm
from agent.crisis_detector import check as crisis_check, HARD_ESCALATION_MSG, THREAT_ESCALATION_MSG, SOFT_ESCALATION_MSG
from memory.db import (
    init_db,
    log_turn,
    get_borrower_memory,
    get_recent_turns,
    get_all_patterns,
)
from memory.pattern_analyzer import analyze_session

# ── INIT ───────────────────────────────────────────────────────────────────────

init_db()

with open(os.path.join(ROOT, "data", "borrowers.json")) as f:
    BORROWERS = json.load(f)
BORROWER_MAP = {b["name"]: b for b in BORROWERS}

# ── PAGE CONFIG ────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="EmNav — Debt Counselling Agent",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
  .state-badge {
    display: inline-block;
    padding: 4px 12px;
    border-radius: 12px;
    font-size: 0.8rem;
    font-weight: 600;
    margin-bottom: 8px;
  }
  .chat-bubble-agent {
    background: #1e2a4a;
    border-left: 3px solid #4a6cf7;
    padding: 10px 14px;
    border-radius: 8px;
    margin: 4px 0;
    color: #e8eaf6 !important;
  }
  .chat-bubble-agent b {
    color: #7c9cff !important;
  }
  .chat-bubble-borrower {
    background: #2a2a2a;
    border-left: 3px solid #888;
    padding: 10px 14px;
    border-radius: 8px;
    margin: 4px 0;
    color: #e0e0e0 !important;
  }
  .chat-bubble-borrower b {
    color: #bbb !important;
  }
</style>
""", unsafe_allow_html=True)

# ── SESSION STATE DEFAULTS ─────────────────────────────────────────────────────

def reset_session(borrower_name: str):
    b = BORROWER_MAP[borrower_name]
    st.session_state.borrower        = b
    st.session_state.session_id      = f"S_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    st.session_state.turn_num        = 0
    st.session_state.messages        = []          # [{role, content}]
    st.session_state.emotions        = {}
    st.session_state.debt_state      = None
    st.session_state.confidence      = None
    st.session_state.signals         = []
    st.session_state.strategy_name   = None
    st.session_state.strategy_inst   = None
    st.session_state.top_patterns    = []
    st.session_state.session_ended    = False
    st.session_state.session_summary  = None
    st.session_state.opening_generated = False
    st.session_state.positive_turns   = 0
    st.session_state.soft_escalation_offered = False

if "borrower" not in st.session_state:
    reset_session(BORROWERS[0]["name"])

# ── HEADER ─────────────────────────────────────────────────────────────────────

st.title("EmNav — Emotion-Adaptive Debt Counselling Agent")

col_sel, col_new = st.columns([3, 1])
with col_sel:
    selected_name = st.selectbox(
        "Select borrower",
        options=list(BORROWER_MAP.keys()),
        index=list(BORROWER_MAP.keys()).index(st.session_state.borrower["name"]),
        label_visibility="collapsed",
    )
    if selected_name != st.session_state.borrower["name"]:
        reset_session(selected_name)
        st.rerun()

with col_new:
    if st.button("New Session", use_container_width=True):
        reset_session(st.session_state.borrower["name"])
        st.rerun()

b = st.session_state.borrower
st.caption(
    f"**{b['name']}** · {b['age']}y · {b['city']} · "
    f"{b['lender']} · ₹{b['outstanding']:,} outstanding · "
    f"{b['overdue_days']} days overdue · Session `{st.session_state.session_id}`"
)

st.divider()

# ── TWO-COLUMN LAYOUT ──────────────────────────────────────────────────────────

left, right = st.columns([2, 1], gap="large")

# ══════════════════════════════════════════════════════════════════════════════
# LEFT — CHAT PANEL
# ══════════════════════════════════════════════════════════════════════════════

with left:
    st.subheader("Conversation")

    # Generate opening message once per session (agent initiates the call)
    if not st.session_state.opening_generated:
        with st.spinner("Agent is preparing opening message..."):
            memory = get_borrower_memory(b["borrower_id"])
            prior_note = (
                f"You have spoken with {b['name'].split()[0]} before. "
                f"Dominant states: {list(memory['dominant_states'].keys())}. "
                f"What worked: {memory['what_worked']}."
                if memory and memory.get("dominant_states")
                else f"This is the first time you are contacting {b['name'].split()[0]}."
            )
            opening_prompt = (
                f"You are a warm, professional debt counselling agent making an outbound call.\n"
                f"{prior_note}\n\n"
                f"Borrower: {b['name']}, {b['age']}y, {b['city']}\n"
                f"Lender: {b['lender']} | Outstanding: ₹{b['outstanding']:,} | "
                f"Overdue: {b['overdue_days']} days\n\n"
                f"Write a short, warm opening statement to {b['name'].split()[0]} (2-3 sentences). "
                f"Introduce yourself as a representative from {b['lender']}'s support team. "
                f"Mention the outstanding amount gently, not as a threat. "
                f"End with an open question that invites them to talk. "
                f"Do NOT start with 'I'. Output only the message text."
            )
            opening_msg = call_llm(opening_prompt).strip()
            st.session_state.messages.append({"role": "agent", "content": opening_msg})
            st.session_state.opening_generated = True
        st.rerun()

    chat_container = st.container(height=460)
    with chat_container:
        for msg in st.session_state.messages:
            if msg["role"] == "borrower":
                st.markdown(
                    f'<div class="chat-bubble-borrower">🧑 <b>{b["name"].split()[0]}:</b> {msg["content"]}</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f'<div class="chat-bubble-agent">🤖 <b>Agent:</b> {msg["content"]}</div>',
                    unsafe_allow_html=True,
                )

    # Input form
    if not st.session_state.session_ended:
        with st.form("chat_form", clear_on_submit=True):
            user_input = st.text_area(
                "Borrower message",
                placeholder=f"Type what {b['name'].split()[0]} says...",
                height=80,
                label_visibility="collapsed",
            )
            col_send, col_end = st.columns([3, 1])
            with col_send:
                submitted = st.form_submit_button("Send", use_container_width=True, type="primary")
            with col_end:
                end_session = st.form_submit_button("End Session", use_container_width=True)

        if submitted and user_input.strip():
            with st.spinner("Analysing..."):
                borrower_msg = user_input.strip()
                st.session_state.turn_num += 1
                turn = st.session_state.turn_num
                sid  = st.session_state.session_id
                bid  = b["borrower_id"]

                # ── CRISIS CHECK (pre-pipeline) ────────────────────────────────
                crisis = crisis_check(
                    text=borrower_msg,
                    turn_num=turn,
                    positive_turns=st.session_state.positive_turns,
                )

                if crisis["hard_escalate"]:
                    agent_msg = (
                        THREAT_ESCALATION_MSG
                        if crisis["crisis_type"] == "threat"
                        else HARD_ESCALATION_MSG
                    )
                    debt_state  = "GENUINELY_DISTRESSED"
                    confidence  = 1.0
                    signals     = [crisis["reason"]]
                    emotions    = {}
                    strategy    = {"strategy_name": "HUMAN_ESCALATION", "instruction": "", "top_patterns": []}

                    log_turn(
                        borrower_id=bid, session_id=sid, turn_num=turn,
                        borrower_message=borrower_msg, raw_emotions={},
                        debt_state=debt_state, confidence=confidence,
                        signals=signals, strategy_used="HUMAN_ESCALATION",
                        agent_message=agent_msg, outcome="ESCALATION",
                    )
                    st.session_state.messages.append({"role": "borrower", "content": borrower_msg})
                    st.session_state.messages.append({"role": "agent",    "content": agent_msg})
                    st.session_state.emotions      = emotions
                    st.session_state.debt_state    = debt_state
                    st.session_state.confidence    = confidence
                    st.session_state.signals       = signals
                    st.session_state.strategy_name = "HUMAN_ESCALATION"
                    st.session_state.strategy_inst = ""
                    st.session_state.top_patterns  = []
                    st.session_state.session_ended = True
                    st.rerun()

                # ── SOFT ESCALATION OFFER (prolonged, no progress) ─────────────
                if crisis["soft_escalate"] and not st.session_state.soft_escalation_offered:
                    agent_msg  = SOFT_ESCALATION_MSG
                    debt_state = st.session_state.debt_state or "GENUINELY_DISTRESSED"
                    confidence = st.session_state.confidence or 0.5
                    signals    = [crisis["reason"]]
                    emotions   = detect(borrower_msg)
                    strategy   = {"strategy_name": "HUMAN_ESCALATION", "instruction": "", "top_patterns": []}

                    log_turn(
                        borrower_id=bid, session_id=sid, turn_num=turn,
                        borrower_message=borrower_msg, raw_emotions=emotions,
                        debt_state=debt_state, confidence=confidence,
                        signals=signals, strategy_used="HUMAN_ESCALATION",
                        agent_message=agent_msg, outcome="PENDING",
                    )
                    st.session_state.messages.append({"role": "borrower", "content": borrower_msg})
                    st.session_state.messages.append({"role": "agent",    "content": agent_msg})
                    st.session_state.soft_escalation_offered = True
                    st.rerun()

                # ── NORMAL PIPELINE ────────────────────────────────────────────
                emotions = detect(borrower_msg)

                recent = get_recent_turns(bid, sid, n=3)
                classification = classify(borrower_msg, emotions, recent, b)

                debt_state   = classification.get("debt_state", "COOPERATIVE_ENGAGED")
                confidence   = classification.get("confidence", 0.5)
                signals      = classification.get("signals", [])

                strategy     = select(debt_state)
                memory       = get_borrower_memory(bid)

                agent_msg = generate(
                    strategy_instruction=strategy["instruction"],
                    borrower=b,
                    borrower_memory=memory,
                    recent_turns=recent,
                    debt_state=debt_state,
                )

                # ── SAVE ──────────────────────────────────────────────────────
                log_turn(
                    borrower_id=bid,
                    session_id=sid,
                    turn_num=turn,
                    borrower_message=borrower_msg,
                    raw_emotions=emotions,
                    debt_state=debt_state,
                    confidence=confidence,
                    signals=signals,
                    strategy_used=strategy["strategy_name"],
                    agent_message=agent_msg,
                    outcome="PENDING",
                )

                # ── UPDATE SESSION STATE ───────────────────────────────────────
                # Track positive turns for soft escalation threshold
                if debt_state in ("COOPERATIVE_ENGAGED", "WILLING_BUT_STALLING") or \
                   classification.get("confidence", 0) > 0.85:
                    st.session_state.positive_turns += 1

                st.session_state.messages.append({"role": "borrower", "content": borrower_msg})
                st.session_state.messages.append({"role": "agent",    "content": agent_msg})
                st.session_state.emotions      = emotions
                st.session_state.debt_state    = debt_state
                st.session_state.confidence    = confidence
                st.session_state.signals       = signals
                st.session_state.strategy_name = strategy["strategy_name"]
                st.session_state.strategy_inst = strategy["instruction"]
                st.session_state.top_patterns  = strategy["top_patterns"]

            st.rerun()

        if end_session:
            with st.spinner("Running post-session analysis..."):
                summary = analyze_session(b["borrower_id"], st.session_state.session_id)
                st.session_state.session_ended   = True
                st.session_state.session_summary = summary
            st.rerun()

    else:
        st.success("Session ended. Post-session analysis complete.")
        if st.session_state.session_summary:
            s = st.session_state.session_summary
            st.json({
                "Total turns":      s.get("total_turns"),
                "Resolved turns":   s.get("resolved_turns"),
                "Dominant state":   s.get("dominant_state"),
                "Worked":           s.get("strategies_that_worked"),
                "Failed":           s.get("strategies_that_failed"),
            })

# ══════════════════════════════════════════════════════════════════════════════
# RIGHT — STATE INSPECTOR PANEL
# ══════════════════════════════════════════════════════════════════════════════

with right:
    st.subheader("Live State Inspector")

    # ── EMOTION SCORES ─────────────────────────────────────────────────────────
    st.markdown("**Emotion Scores**")
    if st.session_state.emotions:
        emotion_df = pd.DataFrame(
            list(st.session_state.emotions.items()),
            columns=["Emotion", "Score"],
        ).set_index("Emotion")
        st.bar_chart(emotion_df, height=200)
    else:
        st.caption("Waiting for first message...")

    st.divider()

    # ── DEBT STATE ─────────────────────────────────────────────────────────────
    st.markdown("**Debt State**")
    if st.session_state.debt_state:
        st.metric(
            label=st.session_state.debt_state,
            value=f"{round((st.session_state.confidence or 0) * 100)}% confidence",
        )
        if st.session_state.signals:
            st.caption("Signals: " + " · ".join(st.session_state.signals))
    else:
        st.caption("Waiting for first message...")

    st.divider()

    # ── STRATEGY ───────────────────────────────────────────────────────────────
    st.markdown("**Strategy Selected**")
    if st.session_state.strategy_name:
        st.markdown(f"`{st.session_state.strategy_name}`")
        with st.expander("Instruction sent to LLM"):
            st.write(st.session_state.strategy_inst)
    else:
        st.caption("Waiting for first message...")

    st.divider()

    # ── BORROWER MEMORY ────────────────────────────────────────────────────────
    st.markdown("**Borrower Memory** *(past sessions)*")
    memory = get_borrower_memory(b["borrower_id"])
    if memory and any([memory["what_worked"], memory["what_failed"], memory["dominant_states"]]):
        if memory["dominant_states"]:
            top_state = max(memory["dominant_states"], key=memory["dominant_states"].get)
            st.caption(f"Dominant state: **{top_state}**")
        if memory["what_worked"]:
            st.caption("Worked: " + ", ".join(memory["what_worked"]))
        if memory["what_failed"]:
            st.caption("Failed: " + ", ".join(memory["what_failed"]))
        if memory["commitments_made"]:
            st.caption(f"Commitments: {len(memory['commitments_made'])} recorded")
    else:
        st.caption("No prior session data.")

    st.divider()

    # ── PATTERN LIBRARY ────────────────────────────────────────────────────────
    st.markdown("**Top Strategies from Pattern Library**")
    if st.session_state.debt_state and st.session_state.top_patterns:
        rows = [
            {
                "Strategy": p["strategy_used"],
                "Outcome":  p["outcome"],
                "Count":    p["count"],
                "Success%": f"{round(p['success_rate'] * 100)}%",
            }
            for p in st.session_state.top_patterns
        ]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    elif st.session_state.debt_state:
        st.caption("No pattern data yet for this state.")
    else:
        st.caption("Waiting for first message...")
