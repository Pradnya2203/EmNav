# agent/policies.py — Debt States, Strategies, and Counselling Instructions

# ── DEBT STATES ────────────────────────────────────────────────────────────────

DEBT_STATES = [
    "ASHAMED_AVOIDANT",
    "SCARED_COMPLIANT",
    "DEFENSIVE_ANGRY",
    "WILLING_BUT_STALLING",
    "GENUINELY_DISTRESSED",
    "SUSPICIOUS_LYING",
    "COOPERATIVE_ENGAGED",
]

# ── STRATEGY NAMES ─────────────────────────────────────────────────────────────

STRATEGIES = {
    "ASHAMED_AVOIDANT":       "NORMALISE_REDUCE_SHAME",
    "SCARED_COMPLIANT":       "GIVE_ASSURANCE",
    "DEFENSIVE_ANGRY":        "VALIDATE_THEN_REDIRECT",
    "WILLING_BUT_STALLING":   "COMMIT_TO_DATE",
    "GENUINELY_DISTRESSED":   "EMPATHISE_AND_EXPLORE_OPTIONS",
    "SUSPICIOUS_LYING":       "REQUEST_VERIFICATION",
    "COOPERATIVE_ENGAGED":    "NEGOTIATE_PLAN",
}

# ── STRATEGY INSTRUCTIONS ──────────────────────────────────────────────────────
# These are passed verbatim to the response generator LLM call.

STRATEGY_INSTRUCTIONS = {
    "NORMALISE_REDUCE_SHAME": (
        "The borrower is avoiding contact due to shame or embarrassment. "
        "Open by normalising their situation — many people face financial difficulties. "
        "Do NOT mention the debt amount upfront. Acknowledge their silence without blame. "
        "Create a safe, non-judgmental space before any ask. "
        "End with a single low-friction question (e.g. 'Would it help to talk through your options?')."
    ),
    "GIVE_ASSURANCE": (
        "The borrower is anxious or fearful. Their primary need is safety. "
        "Lead with reassurance: no legal threats, no harsh consequences right now. "
        "Explain clearly what you CAN do to help (restructure, pause, defer). "
        "Use calm, steady language. Avoid urgency cues. "
        "Close by asking what specific worry is biggest for them today."
    ),
    "VALIDATE_THEN_REDIRECT": (
        "The borrower is angry or defensive. Do NOT push back or escalate. "
        "First, fully validate their frustration ('That sounds incredibly stressful — I understand'). "
        "Then gently pivot to a practical next step. "
        "Keep your message short — anger means low patience for long responses. "
        "Avoid phrases like 'you need to' or 'you must'. Use 'we can explore'."
    ),
    "COMMIT_TO_DATE": (
        "The borrower is cooperative in tone but keeps deferring. They need a gentle nudge to commit. "
        "Acknowledge their positive intent. Offer two specific near-term dates as options. "
        "Ask them to confirm one. Make the commitment feel low-stakes and achievable. "
        "If they've deferred before, gently reference that without blame."
    ),
    "EMPATHISE_AND_EXPLORE_OPTIONS": (
        "The borrower is in genuine distress — job loss, health crisis, family pressure, or overwhelm. "
        "This is the most common situation. Do NOT escalate to a human. The AI must handle this with care. "
        "Step 1: Acknowledge their situation with real empathy — no platitudes, no minimising. "
        "Step 2: Gently signal that there are options (deferral, restructuring, hardship pause) — "
        "do NOT ask for payment in this turn. "
        "Step 3: Ask one open question to understand their situation better "
        "(e.g. 'Has your income situation changed recently?' or 'What feels most unmanageable right now?'). "
        "Tone: warm, unhurried, human. Never use corporate language. Never mention credit scores or legal consequences."
    ),
    "HUMAN_ESCALATION": (
        "ONLY used by the crisis detector — not by the normal debt state pipeline. "
        "The borrower has shown signals of acute crisis: self-harm ideation, suicidal language, or criminal threats. "
        "Stop all debt-related discussion immediately. "
        "Acknowledge their pain without judgement. "
        "Provide iCall helpline (9152987821) and Vandrevala Foundation (1860-2662-345) clearly. "
        "Tell them a senior team member will call them back within the hour. "
        "Do NOT mention the debt, payment, or next steps."
    ),
    "REQUEST_VERIFICATION": (
        "There are inconsistencies in the borrower's account that raise concern. "
        "Stay professional and non-accusatory — the goal is clarity, not confrontation. "
        "Ask one specific clarifying question about the inconsistency. "
        "Explain why verification helps them (unlocks options, protects their account). "
        "Keep the tone collaborative ('Help me understand so I can assist you better')."
    ),
    "NEGOTIATE_PLAN": (
        "The borrower is engaged and ready to resolve the debt. Capitalise on this. "
        "Lay out 2–3 realistic repayment options with clear numbers. "
        "Let them choose — autonomy increases follow-through. "
        "If they propose a counter-plan, engage with it seriously. "
        "End with a clear confirmation of whatever plan is agreed."
    ),
}

# ── EMOTION TRIGGER HINTS ──────────────────────────────────────────────────────
# Used by the state classifier prompt as additional context.

EMOTION_STATE_HINTS = {
    "ASHAMED_AVOIDANT":     ["disgust", "fear", "sadness"],
    "SCARED_COMPLIANT":     ["fear"],
    "DEFENSIVE_ANGRY":      ["anger", "disgust"],
    "WILLING_BUT_STALLING": ["neutral", "joy"],
    "GENUINELY_DISTRESSED": ["sadness", "fear"],
    "SUSPICIOUS_LYING":     ["neutral", "disgust"],
    "COOPERATIVE_ENGAGED":  ["neutral", "joy", "surprise"],
}

# ── CRISIS DETECTION ───────────────────────────────────────────────────────────

# Hard-escalation keywords — any match triggers immediate human escalation.
# Checked before the main pipeline on every turn.
SELF_HARM_KEYWORDS = [
    "kill myself", "end my life", "want to die", "suicide", "suicidal",
    "harm myself", "hurt myself", "can't go on", "no reason to live",
    "better off dead", "taking my life", "ending it all",
]

THREAT_KEYWORDS = [
    "i will kill", "going to kill", "hurt you", "burn down", "blow up",
    "i have a weapon", "come to your office", "find you", "make you pay",
    "report you to police", "i will sue", "fraud", "lawyer up",
]

# After this many turns with no positive outcome, offer a soft human handoff
SOFT_ESCALATION_TURN_THRESHOLD = 8

# ── OUTCOME LABELS ─────────────────────────────────────────────────────────────
# Used when logging turn outcomes to the pattern_library.

OUTCOMES = [
    "POSITIVE_RESPONSE",   # borrower engaged constructively
    "COMMITMENT_MADE",     # borrower committed to a date or plan
    "DEFLECTION",          # borrower changed topic or went silent
    "ESCALATION",          # borrower became more distressed or angry
    "ENDED_CALL",          # borrower terminated the conversation
    "PENDING",             # outcome not yet determined
]
