# agent/crisis_detector.py — Pre-pipeline crisis detection
#
# Three-tier triage:
#   Tier 1 — SELF_HARM : suicidal ideation / self-harm language → hard escalation
#   Tier 2 — THREAT    : criminal/violence threats → hard escalation
#   Tier 3 — PROLONGED : no progress after N turns → soft escalation offer
#
# Keyword check runs instantly (no model). The DistilRoBERTa suicide model
# runs as a secondary check when keyword confidence is borderline.

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from policies import SELF_HARM_KEYWORDS, THREAT_KEYWORDS, SOFT_ESCALATION_TURN_THRESHOLD

# ── SUICIDE/DEPRESSION MODEL (lazy-loaded) ─────────────────────────────────────
# mrm8488/distilroberta-base-finetuned-suicide-depression
# Labels: "suicide" | "non-suicide"
# Threshold: score > 0.80 to avoid false positives

_crisis_pipe = None
CRISIS_MODEL  = "mrm8488/distilroberta-base-finetuned-suicide-depression"
CRISIS_THRESHOLD = 0.80

def _get_crisis_pipe():
    global _crisis_pipe
    if _crisis_pipe is None:
        from transformers import pipeline
        _crisis_pipe = pipeline(
            "text-classification",
            model=CRISIS_MODEL,
        )
    return _crisis_pipe


# ── MAIN CHECK FUNCTION ────────────────────────────────────────────────────────

def check(
    text: str,
    turn_num: int = 0,
    positive_turns: int = 0,
) -> dict:
    """
    Run crisis triage on a borrower message.

    Args:
        text:           The borrower's message.
        turn_num:       Current turn number in the session.
        positive_turns: Number of turns with POSITIVE_RESPONSE or COMMITMENT_MADE outcome so far.

    Returns dict:
        triggered     : bool — True if any tier fires
        crisis_type   : "self_harm" | "threat" | "prolonged" | None
        hard_escalate : bool — True for self_harm/threat (end conversation)
        soft_escalate : bool — True for prolonged (offer human, don't force)
        reason        : str — human-readable explanation
    """
    text_lower = text.lower()

    # ── TIER 1: SELF-HARM KEYWORDS ─────────────────────────────────────────────
    matched_keyword = next(
        (kw for kw in SELF_HARM_KEYWORDS if kw in text_lower), None
    )

    if matched_keyword:
        # Confirm with model to reduce false positives on ambiguous phrases
        try:
            pipe = _get_crisis_pipe()
            result = pipe(text)[0]
            model_confirms = (
                result["label"].lower() == "suicide" and
                result["score"] >= CRISIS_THRESHOLD
            )
        except Exception:
            model_confirms = True  # if model fails, trust the keyword

        if model_confirms or matched_keyword in [
            "kill myself", "suicide", "suicidal", "end my life", "want to die"
        ]:
            return {
                "triggered":     True,
                "crisis_type":   "self_harm",
                "hard_escalate": True,
                "soft_escalate": False,
                "reason":        f"Self-harm language detected: '{matched_keyword}'",
            }

    # ── TIER 2: THREAT KEYWORDS ────────────────────────────────────────────────
    matched_threat = next(
        (kw for kw in THREAT_KEYWORDS if kw in text_lower), None
    )

    if matched_threat:
        return {
            "triggered":     True,
            "crisis_type":   "threat",
            "hard_escalate": True,
            "soft_escalate": False,
            "reason":        f"Threat language detected: '{matched_threat}'",
        }

    # ── TIER 3: PROLONGED WITH NO PROGRESS ────────────────────────────────────
    if (
        turn_num >= SOFT_ESCALATION_TURN_THRESHOLD and
        positive_turns == 0
    ):
        return {
            "triggered":     True,
            "crisis_type":   "prolonged",
            "hard_escalate": False,
            "soft_escalate": True,
            "reason":        f"No positive outcome after {turn_num} turns",
        }

    return {
        "triggered":     False,
        "crisis_type":   None,
        "hard_escalate": False,
        "soft_escalate": False,
        "reason":        None,
    }


# ── CANNED ESCALATION MESSAGES ─────────────────────────────────────────────────

HARD_ESCALATION_MSG = (
    "What you're sharing sounds really serious, and I want you to know you're not alone. "
    "Please reach out to iCall right now — 9152987821 (Mon–Sat, 8am–10pm) — "
    "or the Vandrevala Foundation helpline at 1860-2662-345, available 24/7. "
    "I'm pausing our conversation here and flagging this for a senior team member "
    "to call you back within the hour. Please take care of yourself first."
)

THREAT_ESCALATION_MSG = (
    "I understand you're extremely frustrated, and I'm not going to dismiss that. "
    "However, I need to pause this conversation and escalate it to our compliance team. "
    "A senior representative will be in touch with you shortly to address your concerns properly."
)

SOFT_ESCALATION_MSG = (
    "We've been talking for a while and I want to make sure you're getting the right support. "
    "Would it help to speak directly with one of our senior hardship specialists? "
    "They have more flexibility to work out a solution that fits your situation. "
    "I can arrange a callback at a time that works for you — no pressure either way."
)


if __name__ == "__main__":
    tests = [
        ("I just can't take this anymore, I want to end my life.", 1, 0),
        ("I'm going to come to your office and burn it down.", 2, 0),
        ("I'm stressed but I'll figure it out.", 3, 0),
        ("I don't know what to do, I'm so overwhelmed.", 9, 0),  # prolonged
        ("I don't know what to do, I'm so overwhelmed.", 9, 2),  # prolonged but has wins
    ]
    for text, turn, positive in tests:
        result = check(text, turn, positive)
        print(f"\n[Turn {turn}, Positive: {positive}] {text[:60]}")
        print(f"  → {result}")
