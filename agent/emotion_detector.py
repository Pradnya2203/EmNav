# agent/emotion_detector.py — DistilRoBERTa emotion detection wrapper

from transformers import pipeline

# Load once at import time — avoids reloading on every call
_pipe = pipeline(
    "text-classification",
    model="j-hartmann/emotion-english-distilroberta-base",
    return_all_scores=True,
)


def detect(text: str) -> dict:
    """
    Run emotion detection on text.
    Returns a dict of {emotion: score} sorted by score descending.
    Example: {"sadness": 0.9644, "fear": 0.0201, ...}
    """
    raw = _pipe(text)

    # transformers 5.x returns a flat list of dicts; older versions return [[...]]
    scores = raw if isinstance(raw[0], dict) else raw[0]

    return {
        item["label"]: round(item["score"], 4)
        for item in sorted(scores, key=lambda x: x["score"], reverse=True)
    }


if __name__ == "__main__":
    tests = [
        "I lost my job last month and I can't pay anything right now.",
        "I'm so angry — you've been harassing me for weeks!",
        "Okay I understand, when can we set up a payment plan?",
        "I'm embarrassed. I should have called sooner.",
    ]
    for msg in tests:
        result = detect(msg)
        top = list(result.items())[0]
        print(f"[{top[0]:10s} {top[1]:.2f}]  {msg}")
