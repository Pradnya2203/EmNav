# agent/state_classifier.py — LLM-based debt state classifier

import json
from llm import call_llm_json
from policies import DEBT_STATES, EMOTION_STATE_HINTS


def classify(
    borrower_message: str,
    emotions: dict,
    recent_turns: list[dict],
    borrower: dict,
) -> dict:
    """
    Classify the borrower's current debt state.

    Args:
        borrower_message: The borrower's latest message.
        emotions:         Output of emotion_detector.detect().
        recent_turns:     Last N turns from db.get_recent_turns() (may be empty).
        borrower:         Borrower record from borrowers.json.

    Returns dict with keys:
        debt_state  — one of the 7 DEBT_STATES
        confidence  — float 0-1
        signals     — list of strings explaining the classification
        strategy    — one-line strategy description from the LLM
    """
    # Format recent conversation history for the prompt
    history_text = ""
    if recent_turns:
        lines = []
        for t in recent_turns:
            lines.append(f"  Borrower: {t['borrower_message']}")
            lines.append(f"  Agent:    {t['agent_message']}")
        history_text = "Recent conversation:\n" + "\n".join(lines)
    else:
        history_text = "Recent conversation: (this is the first turn)"

    # Borrower context
    borrower_context = (
        f"Borrower: {borrower['name']}, {borrower['age']}y, {borrower['city']}\n"
        f"Lender: {borrower['lender']} | Outstanding: ₹{borrower['outstanding']:,} | "
        f"Overdue: {borrower['overdue_days']} days\n"
        f"Known triggers: {', '.join(borrower.get('known_triggers', []))}\n"
        f"Known positives: {', '.join(borrower.get('known_positives', []))}"
    )

    # Emotion-to-state hint table
    hint_lines = [
        f"  {state}: typically triggered by {', '.join(emotions)}"
        for state, emotions in EMOTION_STATE_HINTS.items()
    ]
    hints_text = "\n".join(hint_lines)

    prompt = f"""You are a debt state classifier for an emotion-adaptive debt counselling system.

{borrower_context}

{history_text}

Latest borrower message: "{borrower_message}"

Detected emotions (sorted by score): {json.dumps(emotions)}

Emotion-to-state hints:
{hints_text}

Classify the borrower's current state. Return ONLY valid JSON with exactly these keys:
- debt_state: one of {json.dumps(DEBT_STATES)}
- confidence: float between 0 and 1
- signals: list of 2-4 strings explaining your classification
- strategy: one sentence describing the recommended approach

Return nothing else — no explanation, no markdown, just the JSON object."""

    return call_llm_json(prompt)


if __name__ == "__main__":
    import json as _json
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

    from agent.emotion_detector import detect

    # Load a borrower
    with open("data/borrowers.json") as f:
        borrowers = _json.load(f)
    borrower = borrowers[0]  # Ravi Kumar — GENUINELY_DISTRESSED

    msg = "I lost my job last month and I just can't deal with this right now."
    emotions = detect(msg)
    result = classify(msg, emotions, recent_turns=[], borrower=borrower)
    print(_json.dumps(result, indent=2))
