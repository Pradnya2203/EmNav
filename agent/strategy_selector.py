# agent/strategy_selector.py — pure Python strategy lookup (no LLM)

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from policies import STRATEGIES, STRATEGY_INSTRUCTIONS
from memory.db import get_top_patterns


def select(debt_state: str) -> dict:
    """
    Map a debt_state to its strategy name, instruction text, and historical
    success data from the pattern library.

    Returns:
        strategy_name  — e.g. "HUMAN_ESCALATION"
        instruction    — full text passed to the response generator
        top_patterns   — list of dicts from pattern_library (may be empty)
    """
    strategy_name = STRATEGIES[debt_state]
    instruction   = STRATEGY_INSTRUCTIONS[strategy_name]
    top_patterns  = get_top_patterns(debt_state, n=3)

    return {
        "strategy_name": strategy_name,
        "instruction":   instruction,
        "top_patterns":  top_patterns,
    }


if __name__ == "__main__":
    for state in ["GENUINELY_DISTRESSED", "ASHAMED_AVOIDANT", "COOPERATIVE_ENGAGED"]:
        result = select(state)
        print(f"\n{state}")
        print(f"  Strategy : {result['strategy_name']}")
        print(f"  Patterns : {result['top_patterns']}")
        print(f"  Instruction (first 80 chars): {result['instruction'][:80]}...")
