"""
Task 3.1 - User Profiling Agent.

Reads a Global UID's full cross-platform event history and asks an LLM to
synthesize it into a single, rich, semantic intent profile -- the "AgentOps"
replacement for a traditional collaborative-filtering recommender mentioned
in the proposal's Core Objectives.
"""
from __future__ import annotations

import json

from src.ai_agents.llm_client import complete

SYSTEM_PROMPT = """\
You are an intent profile generation agent for an e-commerce customer data platform.
You receive a user's unified cross-platform browsing/cart/purchase history (as JSON)
and must summarize it into ONE concise sentence describing their current purchasing
intent profile: what they're interested in, the price range they're shopping in, and
any notable behavioral signal (e.g. cart abandonment, multi-platform comparison
shopping, urgency). Be specific and grounded only in the given events. Respond with
just the sentence, no preamble."""


def generate_intent_profile(global_uid: str, profile: dict) -> str:
    events = profile.get("events", [])
    history_payload = json.dumps(events[-50:], indent=2)  # cap context size
    user_prompt = (
        f"Global UID: {global_uid}\n"
        f"Platforms observed: {profile.get('platforms')}\n"
        f"Recent event history (most recent last):\n{history_payload}"
    )
    return complete(SYSTEM_PROMPT, user_prompt, max_tokens=200)
