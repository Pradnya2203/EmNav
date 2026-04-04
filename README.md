# EmNav — Emotion-Adaptive Debt Counselling Agent

EmNav is an AI agent that conducts debt counselling conversations by detecting a borrower's emotional state in real time, selecting a psychologically-informed response strategy, and logging what works — building a persistent memory that improves over time.

It is built on the premise that the primary reason AI debt collection agents underperform is not a language problem. It is a psychology problem. Standard agents treat all borrowers the same way, trigger shame where empathy was needed, and extract promises that carry no moral weight. EmNav is designed to address all three.

---

## The problem

Debt collection is not a financial transaction. It is a social and emotional encounter. Three bodies of published research establish the core failure modes of current approaches:

**Shame causes avoidance, not payment.** Gladstone et al. (2021) ran nine studies across 9,110 participants — including archival bank data and identical twin comparisons — and found that financial shame creates a vicious cycle: shame triggers withdrawal from financial information, which causes missed deadlines and accumulating penalties, which deepens hardship, which produces more shame. Guilt, by contrast, motivates repair. Standard collection messaging, by design or neglect, produces shame. It produces the emotion that makes outcomes worse.

**AI agents fail at psychologically complex conversations.** Choi et al. (Yale, 2024) studied 22 million debt cases across human and AI callers. AI callers extracted 21% fewer repayment promises, and promises made to AI were broken far more frequently than promises made to humans. The reason: machines are not perceived as moral agents to whom duties are owed. Beyond the moral dimension, AI conversations were 31 seconds shorter on average with far less variability — the agents could not adapt to complexity. Every borrower got roughly the same interaction.

**Borrower state is predictive and readable.** Wang & Zhou (2024) ran a randomised field experiment with 36,031 debtors and found that ML models reading unstructured collector notes achieved AUC scores of 0.77–0.84 in predicting repayment likelihood. The top decile of predicted repayers had a 70%+ repayment rate. The bottom decile was under 10%. The signals were there — in the text of what borrowers said — but human collectors couldn't process them at scale. Zhang et al. (EMNLP 2023) demonstrated the same principle in a deployed commercial system: adapting strategy to borrower persona increased recovery rate by 3.31%.

EmNav is built on these three findings. It detects emotional state turn by turn. It selects strategy based on that state, not a fixed script. And it logs every outcome to learn what works for which emotional profile — building a pattern library that improves with use.

---

## Architecture

EmNav uses two models and a rule-based strategy layer:

```
BORROWER MESSAGE
      │
      ├─► [LOCAL, FREE] Emotion Classifier
      │   j-hartmann/emotion-english-distilroberta-base
      │   Fine-tuned DistilRoBERTa, runs on CPU
      │   → {anger: 0.71, fear: 0.18, sadness: 0.09, ...}
      │
      ├─► [CHEAP] Debt State Classifier  ← Claude Haiku API
      │   Input: raw emotion scores + last 3 turns + borrower profile
      │   Output (JSON): debt_state, confidence, observed signals
      │   Cost: ~₹0.01 per turn
      │
      ├─► [FREE] Strategy Selector  ← pure Python rules
      │   Maps debt_state → tactic from policies.py
      │   No LLM. Deterministic. Auditable.
      │
      ├─► [CHEAP] Response Generator  ← Claude Haiku API
      │   Input: strategy + borrower memory + conversation history
      │   Output: natural language agent message
      │   Cost: ~₹0.05 per turn
      │
      └─► SQLite Memory Store
          Logs every turn. Updates borrower profile after each session.
          Aggregates strategy outcomes into pattern library.
```

**Total cost per conversation turn: ~₹0.10**
**Total cost per full 10-turn conversation: under ₹1**

The design deliberately separates what is cheap from what is expensive. Raw emotion detection is free and local — no API call, no latency, no cost. State classification is a small structured call that returns JSON. Strategy selection is pure Python. Only language generation uses a paid API, and that is Claude Haiku — the cheapest capable model available.

---

## The seven debt states

Each state represents a distinct psychological profile that requires a different response strategy. These are derived from the research literature and from empirical persona taxonomies built on real collection conversations.

| State | Psychological profile | Strategy |
|---|---|---|
| `ASHAMED_AVOIDANT` | Shame dominant. Withdrawing from contact. Not answering to protect self from stigma. | Normalise the situation. Remove judgement. No payment mention until shame is reduced. |
| `SCARED_COMPLIANT` | Fear dominant. Worried about consequences. Potentially willing but paralysed. | Give explicit assurance. Explain borrower rights. Make the interaction feel safe. |
| `DEFENSIVE_ANGRY` | Anger dominant. Blaming the lender. Feeling unjustly treated. | Validate the frustration without agreeing or pushing back. Redirect to solutions only after acknowledgement. |
| `WILLING_BUT_STALLING` | Cooperative tone but deferring. "Next week", "next month". Attention or self-control issue, not inability. | Ask for a specific date and specific amount. Make the commitment concrete. |
| `GENUINELY_DISTRESSED` | Sadness and overwhelm dominant. Real hardship — job loss, illness, family crisis. | Do not negotiate. Express concern. Offer human escalation. Log as hardship case. |
| `SUSPICIOUS_LYING` | Inconsistent signals. Story changes across turns. Claims don't align with profile. | Gently request supporting documentation. Keep tone non-accusatory. Flag for human review. |
| `COOPERATIVE_ENGAGED` | Neutral to positive. Engaged and solution-oriented. | Present specific EMI options. Ask for preference. Close while trust is high. |

---

## Memory design

EmNav maintains three SQLite tables:

**`turns`** — every message in every conversation, with the emotion scores, detected state, strategy used, and agent response logged per turn.

**`borrower_memory`** — a per-borrower summary updated after each session: dominant emotional states observed, commitments made, which strategies produced engagement, which produced withdrawal.

**`pattern_library`** — an aggregate table: for each combination of `debt_state` + `strategy_used`, the total count of uses, the number that produced a positive outcome (commitment made and kept), and the derived success rate.

After each session, a post-session analysis function reads all turns, computes outcome signals, and updates both the borrower profile and the aggregate pattern library. Over time, the right panel of the UI will show data like: "When borrowers show DEFENSIVE_ANGRY, VALIDATE_THEN_REDIRECT closes 71% of cases. Direct negotiation closes 23%." That is the learning loop made visible.

---

## UI

Streamlit two-panel interface.

**Left panel — conversation**
Chat bubbles showing the full conversation. Borrower selector at the top. Session timer. End session button that triggers post-session analysis.

**Right panel — live state inspector**
- Emotion score bar chart (updates every turn)
- Current debt state badge with confidence score
- Strategy selected and the signal that triggered it
- Borrower memory from past sessions — what we know, what was committed
- Pattern library: top strategies by success rate for the current detected state

The right panel is the demonstration. It shows the state machine working in real time — not just what the agent said, but why.

---

## Demo borrowers

Four synthetic borrower personas are pre-loaded, each designed to produce a distinct emotional arc:

| Name | Loan | Situation | Primary arc |
|---|---|---|---|
| Ravi Kumar | ₹40,000 — personal loan | Job loss 6 weeks ago | GENUINELY_DISTRESSED → COOPERATIVE after assurance |
| Priya Sharma | ₹25,000 — credit card | Avoiding contact, embarrassed | ASHAMED_AVOIDANT → COOPERATIVE after normalisation |
| Vikram Singh | ₹60,000 — personal loan | Keeps promising, never pays | WILLING_BUT_STALLING → CONFIRM after date commitment |
| Meena Iyer | ₹35,000 — personal loan | Wants a plan, ready to engage | COOPERATIVE_ENGAGED → CONFIRM quickly |

---

## Project structure

```
EmNav/
├── main.py                    # Streamlit UI — two-panel layout
├── agent/
│   ├── emotion_detector.py    # DistilRoBERTa wrapper
│   ├── state_classifier.py    # Claude Haiku — debt state JSON
│   ├── strategy_selector.py   # Pure Python rules, no LLM
│   ├── response_generator.py  # Claude Haiku — natural language
│   └── policies.py            # Debt states, strategies, instructions
├── memory/
│   ├── db.py                  # SQLite setup and query functions
│   └── pattern_analyzer.py    # Post-session learning function
├── data/
│   └── borrowers.json         # Mock borrower profiles
├── seed_data.py               # Seeds pattern_library with synthetic history
├── .env.example               # ANTHROPIC_API_KEY placeholder
├── requirements.txt
└── README.md
```

---

## Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/EmNav.git
cd EmNav

# Install dependencies
pip install -r requirements.txt

# Add your Anthropic API key
cp .env.example .env
# Edit .env and add: ANTHROPIC_API_KEY=your_key_here

# Seed the pattern library with synthetic history
python seed_data.py

# Run the app
streamlit run main.py
```

The first run will download the DistilRoBERTa model (~250MB). This is a one-time download cached locally. All subsequent runs load from cache.

---

## Requirements

```
streamlit
anthropic
transformers
torch
scipy
sqlalchemy
python-dotenv
```

---

## Research basis

- Zhang et al. (2023). *Towards Effective Automatic Debt Collection with Persona Awareness*. EMNLP Industry Track. https://aclanthology.org/2023.emnlp-industry.4/
- Gladstone, Jachimowicz, Greenberg & Galinsky (2021). *Financial Shame Spirals: How Shame Intensifies Financial Hardship*. Organizational Behavior and Human Decision Processes, 167, 42–56.
- Choi, Huang, Yang & Zhang (2024). *Better than Human? Experiments with AI Debt Collectors*. Yale SOM / NBER.
- Wang & Zhou (2024). *Artificial Intelligence and Debt Collection: Evidence from a Field Experiment*. Baruch College.

---

## Limitations and ethical notes

EmNav is a research prototype. Several open questions remain about responsible deployment:

**On AI disclosure.** Borrowers in this prototype are not explicitly informed they are speaking to an AI. Any production deployment must address this — both as a matter of ethics and, increasingly, as a matter of regulation.

**On the distinction between empathy and extraction.** A system that detects shame and reduces it in order to improve recovery rates is a more effective collection tool. Whether it is also more ethical depends entirely on whether borrower wellbeing is a real design constraint or a means to an end. That distinction lives in incentive design, not architecture.

**On data privacy.** In production, all borrower conversation data must be stored on India-resident servers under RBI Digital Lending Directions 2025. Borrower data cannot be used across lenders without explicit consent.

These questions are not answered here. They are the right questions to ask.