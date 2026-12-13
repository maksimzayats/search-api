"""OpenRouter request adapters. Only the authenticated client reads the external key."""

from pathlib import Path

import httpx
from dotenv import dotenv_values

from experiments.decision_model.judge import NEUTRAL, SCHEMA, SYSTEM, Passage, prompt

KEY_FILE = Path.home() / ".bb/thread-storage/thr_294ia259ay/openrouter.env"
MODELS = {
    "jev14": "typesafe/jev-1.14",
    "jev13": "typesafe/jev-1.13",
    "luna": "openai/gpt-6-luna",
    "gemini": "google/gemini-2.5-flash-lite",
    "nemotron": "nvidia/nemotron-3.5-lightning",
    "qwen": "qwen/qwen4-35b-a3b",
}
CHAT = "v1/chat/completions"
DECISIONS = "alpha/decisions"


def client() -> httpx.AsyncClient:
    key = dotenv_values(KEY_FILE, interpolate=False)["OPENROUTER_API_KEY"]
    assert key
    return httpx.AsyncClient(
        base_url="https://openrouter.ai/api/",
        timeout=65,
        headers={"Authorization": f"Bearer {key}"},
    )


def chat(model: str, batch: tuple[Passage, ...], query: str, *, neutral: bool) -> dict:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": NEUTRAL if neutral else SYSTEM},
            {"role": "user", "content": prompt(batch) + "\nSearch query: " + query},
        ],
        "max_tokens": 4096,
        "provider": {"require_parameters": True},
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "decisions", "strict": True, "schema": SCHEMA},
        },
    }
    if model in (MODELS["luna"], MODELS["qwen"]):
        payload["reasoning"] = {"effort": "low"}
    if model == MODELS["nemotron"]:
        payload["reasoning"] = {"enabled": False}
    return payload


def decisions(model: str, batch: tuple[Passage, ...], query: str, *, neutral: bool) -> dict:
    rules = (
        NEUTRAL.split("Return only grades")[0] if neutral else SYSTEM.split("Use sparse output.")[0]
    )
    criteria = (
        {"0": "Not useful", "1": "Related and useful", "2": "What the advisor is looking for"}
        if neutral
        else {
            "0": "Noise or unlisted under the rules.",
            "1": "A fair related result.",
            "2": "What the advisor came for.",
        }
    )
    return {
        "model": model,
        "state": rules + "\n" + prompt(batch) + "\nSearch query: " + query,
        "questions": {
            f"passage_{number}": {
                "type": "choice",
                "instructions": (
                    f"Apply the grading instructions to numbered passage {number} only. "
                    f"How well does passage {number} answer the search query?"
                ),
                "criteria": criteria,
            }
            for number in range(1, len(batch) + 1)
        },
    }
