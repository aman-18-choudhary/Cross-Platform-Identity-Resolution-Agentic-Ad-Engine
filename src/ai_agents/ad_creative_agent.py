"""
Task 4.1 - Ad Creative Agent.

Takes the retrieved product recommendations (Task 3.3) plus the user's
semantic intent profile (Task 3.1) and asks an LLM to write personalized,
short ad copy tailored to that specific user's recent behavior.
"""
from __future__ import annotations

import json

from src.ai_agents.llm_client import complete

SYSTEM_PROMPT = """\
You are an ad copy generation agent for a personalized e-commerce ad engine.
You receive a user's intent profile and a short list of recommended products
(as JSON). Write ONE short, punchy ad copy line (under 30 words) personalized
to their intent profile, referencing the most relevant product by name. Avoid
generic phrasing. Respond with just the ad copy line, no preamble."""


def generate_ad_copy(intent_profile: str, products: list[dict]) -> str:
    user_prompt = (
        f"User intent profile: {intent_profile}\n\n"
        f"Recommended products (ranked by relevance):\n{json.dumps(products, indent=2)}"
    )
    return complete(SYSTEM_PROMPT, user_prompt, max_tokens=120)
