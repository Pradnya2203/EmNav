# memory/pattern_analyzer.py — post-session learning function
#
# Called once at the end of each session (via "End Session" button in the UI).
# Reads all turns from the session, updates borrower_memory and pattern_library.

import json
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from memory.db import (
    get_conn,
    get_borrower_memory,
    upsert_borrower_memory,
    upsert_pattern,
)

# Outcomes that count as a "success" when computing strategy success_rate
POSITIVE_OUTCOMES = {"POSITIVE_RESPONSE", "COMMITMENT_MADE"}


def analyze_session(borrower_id: str, session_id: str):
    """
    Post-session learning. Reads all turns for (borrower_id, session_id) and:
      1. Updates pattern_library with (debt_state, strategy, outcome) counts
      2. Updates borrower_memory with dominant states, what worked/failed,
         and any commitments made during the session.

    Returns a summary dict for optional display in the UI.
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT debt_state, strategy_used, outcome, borrower_message, agent_message
        FROM turns
        WHERE borrower_id = ? AND session_id = ?
        ORDER BY turn_num ASC
    """, (borrower_id, session_id)).fetchall()
    conn.close()

    if not rows:
        return {"error": f"No turns found for session {session_id}"}

    # ── 1. UPDATE PATTERN LIBRARY ──────────────────────────────────────────────
    for row in rows:
        if row["outcome"] == "PENDING":
            continue  # skip unresolved turns
        upsert_pattern(
            debt_state=row["debt_state"],
            strategy_used=row["strategy_used"],
            outcome=row["outcome"],
            success=row["outcome"] in POSITIVE_OUTCOMES,
        )

    # ── 2. UPDATE BORROWER MEMORY ──────────────────────────────────────────────
    existing = get_borrower_memory(borrower_id) or {
        "dominant_states":  {},
        "commitments_made": [],
        "what_worked":      [],
        "what_failed":      [],
    }

    # Tally state frequency
    state_counts = existing["dominant_states"].copy()
    for row in rows:
        state = row["debt_state"]
        state_counts[state] = state_counts.get(state, 0) + 1

    # Track which strategies worked vs failed this session
    worked = set(existing["what_worked"])
    failed = set(existing["what_failed"])

    for row in rows:
        if row["outcome"] in POSITIVE_OUTCOMES:
            worked.add(row["strategy_used"])
            failed.discard(row["strategy_used"])  # remove from failed if it now worked
        elif row["outcome"] in {"DEFLECTION", "ESCALATION", "ENDED_CALL"}:
            if row["strategy_used"] not in worked:
                failed.add(row["strategy_used"])

    # Carry forward any existing commitments, mark kept if session ended well
    commitments = existing["commitments_made"].copy()

    upsert_borrower_memory(
        borrower_id=borrower_id,
        dominant_states=state_counts,
        commitments_made=commitments,
        what_worked=list(worked),
        what_failed=list(failed),
    )

    # ── 3. BUILD SUMMARY ───────────────────────────────────────────────────────
    total_turns = len(rows)
    resolved = [r for r in rows if r["outcome"] != "PENDING"]
    successes = [r for r in resolved if r["outcome"] in POSITIVE_OUTCOMES]
    dominant_state = max(state_counts, key=state_counts.get)

    summary = {
        "session_id":      session_id,
        "borrower_id":     borrower_id,
        "total_turns":     total_turns,
        "resolved_turns":  len(resolved),
        "successful_turns": len(successes),
        "dominant_state":  dominant_state,
        "strategies_that_worked": list(worked),
        "strategies_that_failed": list(failed),
        "state_distribution": state_counts,
    }
    return summary


if __name__ == "__main__":
    from memory.db import init_db, log_turn

    init_db()

    # Seed a fake session for B001
    turns = [
        ("I can't pay, I lost my job.", {"sadness": 0.96}, "GENUINELY_DISTRESSED",
         0.95, ["job loss"], "HUMAN_ESCALATION",
         "That sounds really tough. Let's explore hardship options together.", "POSITIVE_RESPONSE"),
        ("Will there be any legal action?", {"fear": 0.81}, "SCARED_COMPLIANT",
         0.88, ["fear of consequences"], "GIVE_ASSURANCE",
         "No legal action at this stage — we want to find a solution that works for you.", "POSITIVE_RESPONSE"),
        ("Okay, what are my options?", {"neutral": 0.72}, "COOPERATIVE_ENGAGED",
         0.90, ["engagement"], "NEGOTIATE_PLAN",
         "We can defer your EMI by 60 days. Would that help?", "COMMITMENT_MADE"),
    ]

    for i, (msg, emo, state, conf, sigs, strat, agent_msg, outcome) in enumerate(turns, 1):
        log_turn("B001", "S_TEST", i, msg, emo, state, conf, sigs, strat, agent_msg, outcome)

    summary = analyze_session("B001", "S_TEST")
    print(json.dumps(summary, indent=2))
