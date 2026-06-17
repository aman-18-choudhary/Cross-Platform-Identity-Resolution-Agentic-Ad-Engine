"""
Task 2.2 - Probabilistic Matching.

For anonymous sessions with no shared hard identifier, we compute a weighted
similarity score against existing sessions using only behavioral signals:
device fingerprint, IP range bucket, and browsing-time proximity. This
deliberately avoids relying on PII, per the project's privacy-centric goal.

The score is a simple weighted-sum heuristic, intentionally readable/auditable
for a hackathon demo. PRODUCTION: replace `score_pair` with a trained
logistic-regression / gradient-boosted classifier over the same feature set
(this is a natural drop-in: keep the same function signature, return a
probability instead of a hand-tuned score).
"""
from __future__ import annotations

from datetime import datetime

WEIGHTS = {
    "device_type": 0.45,
    "ip_bucket": 0.45,
    "time_window": 0.10,
}

# Score >= this threshold => merge sessions into the same Global UID.
MATCH_THRESHOLD = 0.85

# Sessions whose first events are more than this many minutes apart are never
# considered, regardless of other matches (bounds the candidate search space).
MAX_TIME_WINDOW_MINUTES = 24 * 60


def _time_proximity_score(t1: str, t2: str) -> float:
    try:
        dt1 = datetime.fromisoformat(t1)
        dt2 = datetime.fromisoformat(t2)
    except ValueError:
        return 0.0
    delta_minutes = abs((dt2 - dt1).total_seconds()) / 60
    if delta_minutes > MAX_TIME_WINDOW_MINUTES:
        return 0.0
    # Linear decay: identical time -> 1.0, MAX_TIME_WINDOW_MINUTES apart -> 0.0
    return max(0.0, 1.0 - (delta_minutes / MAX_TIME_WINDOW_MINUTES))


def score_pair(session_a: dict, session_b: dict) -> float:
    """`session_a`/`session_b` are aggregated session profiles (see
    uid_engine.SessionProfile.as_dict()), not raw events."""
    score = 0.0

    if session_a["device_type"] and session_a["device_type"] == session_b["device_type"]:
        score += WEIGHTS["device_type"]

    if session_a["ip_bucket"] and session_a["ip_bucket"] == session_b["ip_bucket"]:
        score += WEIGHTS["ip_bucket"]

    score += WEIGHTS["time_window"] * _time_proximity_score(
        session_a["first_seen"], session_b["first_seen"]
    )

    return round(score, 4)


def is_match(session_a: dict, session_b: dict) -> tuple[bool, float]:
    s = score_pair(session_a, session_b)
    return s >= MATCH_THRESHOLD, s
