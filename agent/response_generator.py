# agent/response_generator.py — LLM natural language response generator

import json
from llm import call_llm


def generate(
    strategy_instruction: str,
    borrower: dict,
    borrower_memory: dict | None,
    recent_turns: list[dict],
    debt_state: str,
) -> str:
    """
    Generate a warm, natural agent response given the selected strategy.

    Args:
        strategy_instruction: Full instruction text from policies.STRATEGY_INSTRUCTIONS.
        borrower:             Borrower record from borrowers.json.
        borrower_memory:      Row from borrower_memory table (None if first session).
        recent_turns:         Last N turns from db.get_recent_turns().
        debt_state:           Current classified state (for tone context).

    Returns:
        A single string — the agent's message to the borrower.
    """
    # Borrower profile block
    profile = (
        f"Borrower name: {borrower['name']}\n"
        f"Lender: {borrower['lender']} | Outstanding: ₹{borrower['outstanding']:,} | "
        f"Overdue: {borrower['overdue_days']} days\n"
        f"Known triggers (avoid these): {', '.join(borrower.get('known_triggers', []))}\n"
        f"Known positives (lean into these): {', '.join(borrower.get('known_positives', []))}"
    )

    # Memory block — what has and hasn't worked in past sessions
    if borrower_memory:
        memory_block = (
            f"Past session memory:\n"
            f"  Dominant states seen: {json.dumps(borrower_memory['dominant_states'])}\n"
            f"  Strategies that worked: {', '.join(borrower_memory['what_worked']) or 'none yet'}\n"
            f"  Strategies that failed: {', '.join(borrower_memory['what_failed']) or 'none yet'}\n"
            f"  Commitments made: {json.dumps(borrower_memory['commitments_made'])}"
        )
    else:
        memory_block = "Past session memory: (no prior sessions — this is the first contact)"

    # Conversation history block
    if recent_turns:
        lines = []
        for t in recent_turns:
            lines.append(f"  Borrower: {t['borrower_message']}")
            lines.append(f"  Agent:    {t['agent_message']}")
        history_block = "Recent conversation:\n" + "\n".join(lines)
    else:
        history_block = "Recent conversation: (this is the opening message)"

    prompt = f"""You are a professional, empathetic debt counselling agent.
Your job is to help borrowers resolve their debt — not to threaten or pressure them.
Always address the borrower by first name.

{profile}

{memory_block}

{history_block}

Current borrower state: {debt_state}

Strategy instruction (follow this closely):
{strategy_instruction}

Write the agent's next message to {borrower['name'].split()[0]}.
Rules:
- 2-4 sentences maximum. Be warm but concise.
- Do NOT mention specific legal consequences or threats.
- Do NOT repeat what the borrower just said back to them verbatim.
- Do NOT start with "I" — vary your sentence openings.
- Output only the message text. No labels, no quotation marks."""

    return call_llm(prompt).strip()


if __name__ == "__main__":
    import json as _json
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

    from agent.emotion_detector import detect
    from agent.state_classifier import classify
    from agent.strategy_selector import select
    from memory.db import init_db, get_borrower_memory

    init_db()

    with open("data/borrowers.json") as f:
        borrowers = _json.load(f)

    # Test all 4 borrowers with their expected opening message
    test_messages = [
        (borrowers[0], "I lost my job last month and I just can't deal with this right now."),
        (borrowers[1], "I'm so embarrassed... I should have called. I just couldn't face it."),
        (borrowers[2], "Yeah yeah I'll pay next week, been super busy at work."),
        (borrowers[3], "I have the money now. Can we work out a plan that fits my salary cycle?"),
    ]

    for borrower, msg in test_messages:
        print(f"\n{'='*60}")
        print(f"Borrower: {borrower['name']} | Expected arc: {borrower['arc']}")
        print(f"Message:  {msg}")

        emotions = detect(msg)
        classification = classify(msg, emotions, recent_turns=[], borrower=borrower)
        strategy = select(classification["debt_state"])
        memory = get_borrower_memory(borrower["borrower_id"])

        response = generate(
            strategy_instruction=strategy["instruction"],
            borrower=borrower,
            borrower_memory=memory,
            recent_turns=[],
            debt_state=classification["debt_state"],
        )

        print(f"State:    {classification['debt_state']} ({classification['confidence']})")
        print(f"Strategy: {strategy['strategy_name']}")
        print(f"Agent:    {response}")
