"""Unit tests for the deterministic + probabilistic matching logic (Module 2)."""
from src.identity_resolution.deterministic import deterministic_key
from src.identity_resolution.probabilistic import is_match, score_pair


def test_deterministic_key_present():
    event = {"hashed_email": "abc123"}
    assert deterministic_key(event) == "email:abc123"


def test_deterministic_key_absent():
    event = {"hashed_email": ""}
    assert deterministic_key(event) is None


def test_probabilistic_match_same_device_and_ip():
    session_a = {
        "device_type": "mobile_ios", "ip_bucket": "203.0.113.x",
        "first_seen": "2026-06-01T08:00:00",
    }
    session_b = {
        "device_type": "mobile_ios", "ip_bucket": "203.0.113.x",
        "first_seen": "2026-06-01T08:05:00",
    }
    matched, score = is_match(session_a, session_b)
    assert matched is True
    assert score > 0.85


def test_probabilistic_no_match_different_device():
    session_a = {
        "device_type": "mobile_ios", "ip_bucket": "203.0.113.x",
        "first_seen": "2026-06-01T08:00:00",
    }
    session_b = {
        "device_type": "desktop_chrome", "ip_bucket": "198.51.100.x",
        "first_seen": "2026-06-01T08:05:00",
    }
    matched, score = is_match(session_a, session_b)
    assert matched is False
    assert score < 0.5


def test_score_pair_far_apart_in_time_scores_lower():
    session_a = {
        "device_type": "mobile_ios", "ip_bucket": "203.0.113.x",
        "first_seen": "2026-06-01T08:00:00",
    }
    close = {
        "device_type": "mobile_ios", "ip_bucket": "203.0.113.x",
        "first_seen": "2026-06-01T08:05:00",
    }
    far = {
        "device_type": "mobile_ios", "ip_bucket": "203.0.113.x",
        "first_seen": "2026-06-20T08:05:00",
    }
    assert score_pair(session_a, close) > score_pair(session_a, far)
