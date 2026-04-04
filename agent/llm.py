# agent/llm.py — shared OpenRouter client (single place to swap model/key)

import os
import re
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.getenv("API_KEY"),
    base_url="https://openrouter.ai/api/v1",
)

MODEL = "openai/gpt-oss-20b:free"


def call_llm(prompt: str) -> str:
    """Plain text LLM call. Returns raw string response."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content


def call_llm_json(prompt: str) -> dict:
    """LLM call expecting JSON back. Strips markdown fences and parses."""
    raw = call_llm(prompt)
    clean = re.sub(r"```(?:json)?\n?", "", raw).strip()
    return json.loads(clean)
