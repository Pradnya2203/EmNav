# memory/db.py — SQLite setup and query helpers

import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "emnav.db")


# ── CONNECTION ─────────────────────────────────────────────────────────────────

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ── SCHEMA INIT ────────────────────────────────────────────────────────────────

def init_db():
    """Create all tables if they don't exist. Safe to call on every startup."""
    conn = get_conn()
    c = conn.cursor()

    # Per-turn log
    c.execute("""
        CREATE TABLE IF NOT EXISTS turns (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            borrower_id     TEXT NOT NULL,
            session_id      TEXT NOT NULL,
            turn_num        INTEGER NOT NULL,
            borrower_message TEXT NOT NULL,
            raw_emotions    TEXT NOT NULL,   -- JSON dict
            debt_state      TEXT NOT NULL,
            confidence      REAL NOT NULL,
            signals         TEXT NOT NULL,   -- JSON list
            strategy_used   TEXT NOT NULL,
            agent_message   TEXT NOT NULL,
            outcome         TEXT DEFAULT 'PENDING',
            created_at      TEXT DEFAULT (datetime('now'))
        )
    """)

    # Per-borrower memory summary (one row per borrower, updated each session)
    c.execute("""
        CREATE TABLE IF NOT EXISTS borrower_memory (
            borrower_id         TEXT PRIMARY KEY,
            dominant_states     TEXT DEFAULT '{}',   -- JSON: {state: count}
            commitments_made    TEXT DEFAULT '[]',   -- JSON list of {date, amount, kept}
            what_worked         TEXT DEFAULT '[]',   -- JSON list of strategy strings
            what_failed         TEXT DEFAULT '[]',   -- JSON list of strategy strings
            last_updated        TEXT DEFAULT (datetime('now'))
        )
    """)

    # Aggregate pattern library — one row per (debt_state, strategy) pair
    c.execute("""
        CREATE TABLE IF NOT EXISTS pattern_library (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            debt_state      TEXT NOT NULL,
            strategy_used   TEXT NOT NULL,
            outcome         TEXT NOT NULL,
            count           INTEGER DEFAULT 1,
            success_rate    REAL DEFAULT 0.0,
            last_updated    TEXT DEFAULT (datetime('now')),
            UNIQUE(debt_state, strategy_used, outcome)
        )
    """)

    conn.commit()
    conn.close()


# ── TURNS ──────────────────────────────────────────────────────────────────────

def log_turn(
    borrower_id: str,
    session_id: str,
    turn_num: int,
    borrower_message: str,
    raw_emotions: dict,
    debt_state: str,
    confidence: float,
    signals: list,
    strategy_used: str,
    agent_message: str,
    outcome: str = "PENDING",
):
    conn = get_conn()
    conn.execute("""
        INSERT INTO turns
            (borrower_id, session_id, turn_num, borrower_message,
             raw_emotions, debt_state, confidence, signals,
             strategy_used, agent_message, outcome)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        borrower_id, session_id, turn_num, borrower_message,
        json.dumps(raw_emotions), debt_state, confidence,
        json.dumps(signals), strategy_used, agent_message, outcome,
    ))
    conn.commit()
    conn.close()


def get_recent_turns(borrower_id: str, session_id: str, n: int = 3) -> list[dict]:
    """Return the last n turns for a borrower in a session."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT * FROM turns
        WHERE borrower_id = ? AND session_id = ?
        ORDER BY turn_num DESC
        LIMIT ?
    """, (borrower_id, session_id, n)).fetchall()
    conn.close()
    return [dict(r) for r in reversed(rows)]


def update_turn_outcome(borrower_id: str, session_id: str, turn_num: int, outcome: str):
    conn = get_conn()
    conn.execute("""
        UPDATE turns SET outcome = ?
        WHERE borrower_id = ? AND session_id = ? AND turn_num = ?
    """, (outcome, borrower_id, session_id, turn_num))
    conn.commit()
    conn.close()


# ── BORROWER MEMORY ────────────────────────────────────────────────────────────

def get_borrower_memory(borrower_id: str) -> dict | None:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM borrower_memory WHERE borrower_id = ?", (borrower_id,)
    ).fetchone()
    conn.close()
    if row is None:
        return None
    m = dict(row)
    m["dominant_states"]  = json.loads(m["dominant_states"])
    m["commitments_made"] = json.loads(m["commitments_made"])
    m["what_worked"]      = json.loads(m["what_worked"])
    m["what_failed"]      = json.loads(m["what_failed"])
    return m


def upsert_borrower_memory(
    borrower_id: str,
    dominant_states: dict,
    commitments_made: list,
    what_worked: list,
    what_failed: list,
):
    conn = get_conn()
    conn.execute("""
        INSERT INTO borrower_memory
            (borrower_id, dominant_states, commitments_made, what_worked, what_failed, last_updated)
        VALUES (?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(borrower_id) DO UPDATE SET
            dominant_states  = excluded.dominant_states,
            commitments_made = excluded.commitments_made,
            what_worked      = excluded.what_worked,
            what_failed      = excluded.what_failed,
            last_updated     = excluded.last_updated
    """, (
        borrower_id,
        json.dumps(dominant_states),
        json.dumps(commitments_made),
        json.dumps(what_worked),
        json.dumps(what_failed),
    ))
    conn.commit()
    conn.close()


# ── PATTERN LIBRARY ────────────────────────────────────────────────────────────

def upsert_pattern(debt_state: str, strategy_used: str, outcome: str, success: bool):
    """Increment count for a (state, strategy, outcome) tuple and recalculate success_rate."""
    conn = get_conn()

    conn.execute("""
        INSERT INTO pattern_library (debt_state, strategy_used, outcome, count, success_rate, last_updated)
        VALUES (?, ?, ?, 1, ?, datetime('now'))
        ON CONFLICT(debt_state, strategy_used, outcome) DO UPDATE SET
            count        = count + 1,
            last_updated = datetime('now')
    """, (debt_state, strategy_used, outcome, 1.0 if success else 0.0))

    # Recalculate success_rate across all outcomes for this (state, strategy) pair
    rows = conn.execute("""
        SELECT outcome, count FROM pattern_library
        WHERE debt_state = ? AND strategy_used = ?
    """, (debt_state, strategy_used)).fetchall()

    positive_outcomes = {"POSITIVE_RESPONSE", "COMMITMENT_MADE"}
    total = sum(r["count"] for r in rows)
    successes = sum(r["count"] for r in rows if r["outcome"] in positive_outcomes)
    rate = round(successes / total, 4) if total > 0 else 0.0

    conn.execute("""
        UPDATE pattern_library SET success_rate = ?
        WHERE debt_state = ? AND strategy_used = ?
    """, (rate, debt_state, strategy_used))

    conn.commit()
    conn.close()


def get_top_patterns(debt_state: str, n: int = 3) -> list[dict]:
    """Return top n strategies for a given debt_state by success_rate."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT strategy_used, outcome, count, success_rate
        FROM pattern_library
        WHERE debt_state = ?
        GROUP BY strategy_used
        ORDER BY success_rate DESC, count DESC
        LIMIT ?
    """, (debt_state, n)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_patterns() -> list[dict]:
    """Return full pattern_library for display in the Streamlit right panel."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT debt_state, strategy_used, outcome, count, success_rate
        FROM pattern_library
        ORDER BY debt_state, success_rate DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── QUICK TEST ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    print("DB initialised at:", os.path.abspath(DB_PATH))

    # Smoke-test a turn log
    log_turn(
        borrower_id="B001",
        session_id="S001",
        turn_num=1,
        borrower_message="I lost my job and I can't pay anything right now.",
        raw_emotions={"sadness": 0.9644},
        debt_state="GENUINELY_DISTRESSED",
        confidence=0.95,
        signals=["job loss", "financial hardship"],
        strategy_used="HUMAN_ESCALATION",
        agent_message="I hear you — that sounds incredibly difficult. Let's see how we can help.",
        outcome="POSITIVE_RESPONSE",
    )

    turns = get_recent_turns("B001", "S001")
    print(f"Turns logged: {len(turns)}")

    upsert_pattern("GENUINELY_DISTRESSED", "HUMAN_ESCALATION", "POSITIVE_RESPONSE", success=True)
    patterns = get_top_patterns("GENUINELY_DISTRESSED")
    print("Top patterns:", patterns)
