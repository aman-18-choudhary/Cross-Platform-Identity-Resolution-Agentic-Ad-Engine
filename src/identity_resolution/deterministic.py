"""
Task 2.1 - Deterministic Matching.

If two sessions present the same hashed identifier (e.g. a hashed email
captured at checkout), they are merged with full confidence -- no scoring
needed. Note `hashed_email` is a one-way SHA-256 hash; raw PII is never
stored anywhere in this pipeline (see data/generate_sample_data.py).
"""
from __future__ import annotations


def deterministic_key(event: dict) -> str | None:
    """Returns a hard identifier to merge on, or None if the event carries
    no deterministic identifier (most anonymous browsing events)."""
    email_hash = event.get("hashed_email")
    if email_hash:
        return f"email:{email_hash}"
    return None
