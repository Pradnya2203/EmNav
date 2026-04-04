# EmNav — Emotion-Adaptive Debt Counselling Agent

EmNav is an AI agent that conducts debt counselling conversations by detecting a borrower's emotional state in real time, selecting a psychologically-informed response strategy, and logging what works — building a persistent memory that improves over time.

It is built on the premise that the primary reason AI debt collection agents underperform is not a language problem. It is a psychology problem. Standard agents treat all borrowers the same way, trigger shame where empathy was needed, and extract promises that carry no moral weight. EmNav is designed to address all three.

---

## Screenshots

![alt text](https://file%2B.vscode-resource.vscode-cdn.net/Users/pradnya/Desktop/Screenshot%202026-04-04%20at%207.56.46%E2%80%AFPM.png?version%3D1775312820249)
---

## The problem

Debt collection is not a financial transaction. It is a social and emotional encounter. Three bodies of published research establish the core failure modes of current approaches:

**Shame causes avoidance, not payment.** Gladstone et al. (2021) ran nine studies across 9,110 participants — including archival bank data and identical twin comparisons — and found that financial shame creates a vicious cycle: shame triggers withdrawal from financial information, which causes missed deadlines and accumulating penalties, which deepens hardship, which produces more shame. Guilt, by contrast, motivates repair. Standard collection messaging, by design or neglect, produces shame — the emotion that makes outcomes worse.

**AI agents fail at psychologically complex conversations.** Choi et al. (Yale, 2024) studied 22 million debt cases across human and AI callers. AI callers extracted 21% fewer repayment promises, and promises made to AI were broken far more frequently than those made to humans. The reason: machines are not perceived as moral agents to whom duties are owed. Beyond the moral dimension, AI conversations were 31 seconds shorter on average with far less variability — the agents could not adapt to complexity. Every borrower got roughly the same interaction.

**Borrower state is predictive and readable.** Wang & Zhou (2024) ran a randomised field experiment with 36,031 debtors and found that ML models reading unstructured collector notes achieved AUC scores of 0.77–0.84 in predicting repayment likelihood. The signals were there — in the text of what borrowers said — but human collectors couldn't process them at scale. Zhang et al. (EMNLP 2023) demonstrated the same principle in a deployed commercial system: adapting strategy to borrower persona increased recovery rate by 3.31%.

EmNav is built on these three findings. It detects emotional state turn by turn. It selects strategy based on that state, not a fixed script. And it logs every outcome to learn what works for which emotional profile — building a pattern library that improves with use.

---

## Architecture

```
BORROWER MESSAGE
      │
      ├─► [LOCAL, FREE] Emotion Classifier
      │   j-hartmann/emotion-english-distilroberta-base
      │   Fine-tuned DistilRoBERTa on GoEmotions, runs on CPU
      │   → {sadness: 0.96, fear: 0.02, anger: 0.01, ...}
      │
      ├─► [PRE-PIPELINE] Crisis Detector
      │   Keyword check + mrm8488/distilroberta-base-finetuned-suicide-depression
      │   Three-tier triage: self-harm → threat → prolonged-no-progress
      │   Hard escalation bypasses pipeline entirely
      │
      ├─► [CHEAP LLM] Debt State Classifier
      │   Input: raw emotion scores + last 3 turns + borrower profile
      │   Output (JSON): debt_state, confidence, signals
      │
      ├─► [FREE] Strategy Selector — pure Python
      │   Maps debt_state → tactic from policies.py
      │   Pulls top-3 historical strategies from pattern_library
      │   No LLM. Deterministic. Auditable.
      │
      ├─► [CHEAP LLM] Response Generator
      │   Input: strategy instruction + borrower memory + conversation history
      │   Output: warm natural language agent message
      │
      └─► SQLite Memory Store
          turns table — full per-turn log
          borrower_memory — per-borrower profile, updated after each session
          pattern_library — (state, strategy, outcome) success rates
```

**Cost per turn:** ~₹0.10 · **Cost per full 10-turn conversation:** under ₹1

---

## The seven debt states

Each state represents a distinct psychological profile requiring a different response strategy, derived from the research literature and empirical persona taxonomies built on real collection conversations.

| State | Psychological profile | Strategy |
|---|---|---|
| `ASHAMED_AVOIDANT` | Shame dominant. Withdrawing from contact to avoid stigma. | Normalise the situation. Remove judgement. No payment mention until shame is reduced. |
| `SCARED_COMPLIANT` | Fear dominant. Worried about consequences. Potentially willing but paralysed. | Give explicit assurance. Explain borrower rights. Make the interaction feel safe. |
| `DEFENSIVE_ANGRY` | Anger dominant. Blaming the lender. Feeling unjustly treated. | Validate the frustration without pushing back. Redirect to solutions only after acknowledgement. |
| `WILLING_BUT_STALLING` | Cooperative tone but deferring. "Next week", "next month". | Ask for a specific date and amount. Make the commitment concrete. |
| `GENUINELY_DISTRESSED` | Sadness and overwhelm dominant. Real hardship — job loss, illness, family crisis. | Express deep empathy. Explore hardship options (deferral, restructuring). Do not ask for payment this turn. |
| `SUSPICIOUS_LYING` | Inconsistent signals across turns. Story doesn't align with profile. | Gently request clarifying information. Keep tone collaborative, not accusatory. |
| `COOPERATIVE_ENGAGED` | Neutral to positive. Solution-oriented. Ready to commit. | Present specific repayment options with numbers. Close while trust is high. |

**Note on escalation:** Genuine distress is the most common borrower state — it is handled entirely by the AI with empathy. Human escalation is reserved exclusively for acute crisis signals (suicidal language, self-harm ideation, or criminal threats), detected by a separate pre-pipeline crisis detector.

---

## Crisis detection

Before every pipeline call, the crisis detector runs a three-tier triage:

**Tier 1 — Self-harm:** Keyword match (e.g. "kill myself", "want to die") confirmed by a fine-tuned DistilRoBERTa suicide detection model at a 0.80 confidence threshold. Fires a hard escalation: stops all debt discussion, provides iCall (9152987821) and Vandrevala Foundation (1860-2662-345) helpline numbers, closes the session, flags for human callback.

**Tier 2 — Threat:** Criminal or violent threat language detected by keyword. Hard escalation to compliance team, session closed.

**Tier 3 — Prolonged, no progress:** After 8+ turns with no positive outcome, the agent offers (does not force) a handoff to a senior hardship specialist. Conversation continues normally if the borrower declines.

---

## Memory design

EmNav maintains three SQLite tables:

**`turns`** — every message in every conversation, with emotion scores, detected state, strategy used, agent response, and outcome logged per turn.

**`borrower_memory`** — a per-borrower summary updated after each session: dominant emotional states observed, commitments made, which strategies produced engagement, which produced withdrawal.

**`pattern_library`** — an aggregate table: for each `(debt_state, strategy_used, outcome)` combination, the total count of uses and derived success rate. Seeded with 50 synthetic entries at setup. Grows with every real session.

After each session, `pattern_analyzer.py` reads all turns and updates both tables. The right panel of the UI shows this data live: which strategies work best for the current detected state, drawn from accumulated history.

---

## Demo borrowers

Four synthetic borrower personas are pre-loaded, each producing a distinct emotional arc:

| Name | Lender | Outstanding | Situation | Arc |
|---|---|---|---|---|
| Ravi Kumar, 29, Bangalore | Freo | ₹40,000 | Job loss 6 weeks ago | GENUINELY_DISTRESSED → COOPERATIVE |
| Priya Sharma, 26, Mumbai | CRED | ₹18,500 | Avoiding contact, embarrassed | ASHAMED_AVOIDANT → COOPERATIVE |
| Vikram Singh, 34, Delhi | Nira Finance | ₹52,000 | Two broken commitments already | WILLING_BUT_STALLING → COMMIT |
| Meena Iyer, 31, Chennai | Propelld | ₹29,000 | Has money, wants a structured plan | COOPERATIVE_ENGAGED → CLOSE |

---

## Project structure

```
EmNav/
├── main.py                     # Streamlit UI — two-panel layout
├── agent/
│   ├── llm.py                  # Shared OpenRouter client
│   ├── emotion_detector.py     # DistilRoBERTa wrapper
│   ├── crisis_detector.py      # Pre-pipeline three-tier triage
│   ├── state_classifier.py     # LLM — debt state JSON
│   ├── strategy_selector.py    # Pure Python rules, no LLM
│   ├── response_generator.py   # LLM — natural language response
│   └── policies.py             # Debt states, strategies, crisis constants
├── memory/
│   ├── db.py                   # SQLite schema and query helpers
│   └── pattern_analyzer.py     # Post-session learning function
├── data/
│   └── borrowers.json          # Four mock borrower profiles
├── seed_data.py                # Seeds pattern_library with 50 synthetic entries
├── workspace.ipynb             # Development notebook — pipeline tested here first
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
pip3 install -r requirements.txt

# Create a .env file and add your OpenRouter API key
echo "API_KEY=your_openrouter_key_here" > .env

# Seed the pattern library with synthetic history
python3 seed_data.py

# Run the app
streamlit run main.py
```

The first run will download two HuggingFace models (~400MB total). This is a one-time download cached locally.

**Get a free OpenRouter key:** openrouter.ai — enable "Use third-party models" in Privacy settings.

---

## Requirements

```
openai
transformers
torch
streamlit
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

EmNav is a research prototype. Several open questions remain about responsible deployment.

**On AI disclosure.** Borrowers in this prototype are not explicitly informed they are speaking to an AI. Any production deployment must address this — both as a matter of ethics and, increasingly, as a matter of regulation.

**On the distinction between empathy and extraction.** A system that detects shame and reduces it in order to improve recovery rates is a more effective collection tool. Whether it is also more ethical depends entirely on whether borrower wellbeing is a real design constraint or a means to an end. That distinction lives in incentive design, not architecture.

**On data privacy.** In production, all borrower conversation data must be stored on India-resident servers under RBI Digital Lending Directions 2025. Borrower data cannot be used across lenders without explicit consent.
