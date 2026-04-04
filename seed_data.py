# seed_data.py — Seeds pattern_library with ~50 synthetic historical entries.
# Run once: python3 seed_data.py
# Safe to re-run — uses INSERT OR IGNORE + increments counts.

import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from memory.db import init_db, upsert_pattern

# Each entry: (debt_state, strategy_used, outcome, count, is_success)
# Designed to reflect realistic counselling outcomes from the research literature.
# Success outcomes: POSITIVE_RESPONSE, COMMITMENT_MADE
# Failure outcomes: DEFLECTION, ESCALATION, ENDED_CALL

SEED_DATA = [
    # ── ASHAMED_AVOIDANT ──────────────────────────────────────────────────────
    ("ASHAMED_AVOIDANT", "NORMALISE_REDUCE_SHAME",  "POSITIVE_RESPONSE", 8,  True),
    ("ASHAMED_AVOIDANT", "NORMALISE_REDUCE_SHAME",  "COMMITMENT_MADE",   3,  True),
    ("ASHAMED_AVOIDANT", "NORMALISE_REDUCE_SHAME",  "DEFLECTION",        2,  False),
    ("ASHAMED_AVOIDANT", "GIVE_ASSURANCE",           "POSITIVE_RESPONSE", 4,  True),
    ("ASHAMED_AVOIDANT", "GIVE_ASSURANCE",           "DEFLECTION",        3,  False),
    ("ASHAMED_AVOIDANT", "VALIDATE_THEN_REDIRECT",  "DEFLECTION",        5,  False),
    ("ASHAMED_AVOIDANT", "VALIDATE_THEN_REDIRECT",  "ENDED_CALL",        2,  False),

    # ── SCARED_COMPLIANT ──────────────────────────────────────────────────────
    ("SCARED_COMPLIANT", "GIVE_ASSURANCE",           "POSITIVE_RESPONSE", 9,  True),
    ("SCARED_COMPLIANT", "GIVE_ASSURANCE",           "COMMITMENT_MADE",   5,  True),
    ("SCARED_COMPLIANT", "GIVE_ASSURANCE",           "DEFLECTION",        1,  False),
    ("SCARED_COMPLIANT", "NEGOTIATE_PLAN",           "COMMITMENT_MADE",   4,  True),
    ("SCARED_COMPLIANT", "NEGOTIATE_PLAN",           "POSITIVE_RESPONSE", 3,  True),
    ("SCARED_COMPLIANT", "VALIDATE_THEN_REDIRECT",  "POSITIVE_RESPONSE", 2,  True),
    ("SCARED_COMPLIANT", "HUMAN_ESCALATION",         "DEFLECTION",        2,  False),

    # ── DEFENSIVE_ANGRY ───────────────────────────────────────────────────────
    ("DEFENSIVE_ANGRY",  "VALIDATE_THEN_REDIRECT",  "POSITIVE_RESPONSE", 7,  True),
    ("DEFENSIVE_ANGRY",  "VALIDATE_THEN_REDIRECT",  "DEFLECTION",        3,  False),
    ("DEFENSIVE_ANGRY",  "VALIDATE_THEN_REDIRECT",  "ESCALATION",        2,  False),
    ("DEFENSIVE_ANGRY",  "GIVE_ASSURANCE",           "POSITIVE_RESPONSE", 3,  True),
    ("DEFENSIVE_ANGRY",  "GIVE_ASSURANCE",           "ESCALATION",        3,  False),
    ("DEFENSIVE_ANGRY",  "NEGOTIATE_PLAN",           "ESCALATION",        4,  False),
    ("DEFENSIVE_ANGRY",  "NEGOTIATE_PLAN",           "ENDED_CALL",        2,  False),

    # ── WILLING_BUT_STALLING ──────────────────────────────────────────────────
    ("WILLING_BUT_STALLING", "COMMIT_TO_DATE",       "COMMITMENT_MADE",   10, True),
    ("WILLING_BUT_STALLING", "COMMIT_TO_DATE",       "POSITIVE_RESPONSE", 4,  True),
    ("WILLING_BUT_STALLING", "COMMIT_TO_DATE",       "DEFLECTION",        2,  False),
    ("WILLING_BUT_STALLING", "NEGOTIATE_PLAN",       "COMMITMENT_MADE",   5,  True),
    ("WILLING_BUT_STALLING", "NEGOTIATE_PLAN",       "DEFLECTION",        3,  False),
    ("WILLING_BUT_STALLING", "GIVE_ASSURANCE",       "DEFLECTION",        4,  False),

    # ── GENUINELY_DISTRESSED ──────────────────────────────────────────────────
    ("GENUINELY_DISTRESSED", "HUMAN_ESCALATION",     "POSITIVE_RESPONSE", 8,  True),
    ("GENUINELY_DISTRESSED", "HUMAN_ESCALATION",     "COMMITMENT_MADE",   2,  True),
    ("GENUINELY_DISTRESSED", "HUMAN_ESCALATION",     "DEFLECTION",        2,  False),
    ("GENUINELY_DISTRESSED", "GIVE_ASSURANCE",       "POSITIVE_RESPONSE", 5,  True),
    ("GENUINELY_DISTRESSED", "GIVE_ASSURANCE",       "DEFLECTION",        2,  False),
    ("GENUINELY_DISTRESSED", "NEGOTIATE_PLAN",       "ESCALATION",        4,  False),
    ("GENUINELY_DISTRESSED", "NEGOTIATE_PLAN",       "ENDED_CALL",        3,  False),

    # ── SUSPICIOUS_LYING ──────────────────────────────────────────────────────
    ("SUSPICIOUS_LYING", "REQUEST_VERIFICATION",     "POSITIVE_RESPONSE", 6,  True),
    ("SUSPICIOUS_LYING", "REQUEST_VERIFICATION",     "DEFLECTION",        4,  False),
    ("SUSPICIOUS_LYING", "REQUEST_VERIFICATION",     "ENDED_CALL",        2,  False),
    ("SUSPICIOUS_LYING", "VALIDATE_THEN_REDIRECT",   "DEFLECTION",        5,  False),
    ("SUSPICIOUS_LYING", "VALIDATE_THEN_REDIRECT",   "POSITIVE_RESPONSE", 2,  True),
    ("SUSPICIOUS_LYING", "NEGOTIATE_PLAN",           "ENDED_CALL",        3,  False),

    # ── COOPERATIVE_ENGAGED ───────────────────────────────────────────────────
    ("COOPERATIVE_ENGAGED", "NEGOTIATE_PLAN",        "COMMITMENT_MADE",   12, True),
    ("COOPERATIVE_ENGAGED", "NEGOTIATE_PLAN",        "POSITIVE_RESPONSE", 5,  True),
    ("COOPERATIVE_ENGAGED", "NEGOTIATE_PLAN",        "DEFLECTION",        1,  False),
    ("COOPERATIVE_ENGAGED", "COMMIT_TO_DATE",        "COMMITMENT_MADE",   6,  True),
    ("COOPERATIVE_ENGAGED", "COMMIT_TO_DATE",        "POSITIVE_RESPONSE", 3,  True),
    ("COOPERATIVE_ENGAGED", "GIVE_ASSURANCE",        "POSITIVE_RESPONSE", 3,  True),
    ("COOPERATIVE_ENGAGED", "GIVE_ASSURANCE",        "COMMITMENT_MADE",   2,  True),
]


def seed():
    init_db()
    total = 0
    for debt_state, strategy_used, outcome, count, is_success in SEED_DATA:
        for _ in range(count):
            upsert_pattern(debt_state, strategy_used, outcome, success=is_success)
        total += count
    print(f"Seeded {total} synthetic turns across {len(SEED_DATA)} (state, strategy, outcome) combinations.")


if __name__ == "__main__":
    seed()
