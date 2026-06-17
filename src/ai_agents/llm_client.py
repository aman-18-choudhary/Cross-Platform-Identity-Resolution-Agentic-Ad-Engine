"""
Shared LLM client used by both agents in Module 3/4.

If `ANTHROPIC_API_KEY` is set and the `anthropic` package is installed, every
call goes to a real Claude model. Otherwise we fall back to a deterministic,
template-based mock so the full pipeline still runs end-to-end without
internet access or an API key -- useful for offline hackathon judging, CI,
and the unit tests in tests/.

PRODUCTION: this is already the production code path (real API call) once
ANTHROPIC_API_KEY is exported; nothing else needs to change.
"""
from __future__ import annotations

import os

MODEL = "claude-sonnet-4-6"


def _has_live_client() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def complete(system_prompt: str, user_prompt: str, max_tokens: int = 400) -> str:
    """Returns the model's text response for a single-turn completion."""
    if _has_live_client():
        try:
            import anthropic  # imported lazily so the package is optional in mock mode

            client = anthropic.Anthropic()
            response = client.messages.create(
                model=MODEL,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            return "".join(block.text for block in response.content if block.type == "text").strip()
        except Exception as exc:  # network/auth/SDK errors -> fall back gracefully
            print(f"[llm_client] live call failed ({exc}); falling back to offline mock")

    return _offline_mock(system_prompt, user_prompt)


def _offline_mock(system_prompt: str, user_prompt: str) -> str:
    """A small rule-based stand-in for Claude so the demo is fully offline-runnable.
    It does just enough templated reasoning over the prompt's embedded facts to
    produce a plausible, non-generic output for the pipeline to consume."""
    prompt_lower = system_prompt.lower()
    if "ad copy" in prompt_lower:
        return _mock_ad_copy(user_prompt)
    if "intent profile" in prompt_lower:
        return _mock_intent_profile(user_prompt)
    return "[offline-mock] no template matched for this prompt."


def _mock_intent_profile(user_prompt: str) -> str:
    import re

    categories = re.findall(r"category[\"']?:\s*[\"']([\w_]+)", user_prompt)
    prices = [float(p) for p in re.findall(r"price[\"']?:\s*[\"']?([\d.]+)", user_prompt)]
    top_category = max(set(categories), key=categories.count) if categories else "general merchandise"
    if prices:
        lo, hi = round(min(prices)), round(max(prices))
        price_range = f"${lo}-${hi}"
    else:
        price_range = "an unspecified range"
    has_cart = "cart" in user_prompt.lower()
    behavior = "actively comparing and showing purchase intent for" if has_cart else "browsing"
    return (
        f"User is {behavior} {top_category.replace('_', ' ')} items in the {price_range} range, "
        f"with activity spanning multiple platforms, suggesting cross-channel research before purchase."
    )


def _mock_ad_copy(user_prompt: str) -> str:
    import re

    names = re.findall(r"name[\"']?:\s*[\"']([^\"']+)", user_prompt)
    headline_item = names[0] if names else "this item"
    return (
        f"Still thinking about {headline_item}? Free shipping ends tonight -- "
        f"complete your order now and get it delivered this week."
    )
