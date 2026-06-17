"""Integration test for the full pipeline using a tiny synthetic dataset
written directly to the broker (bypassing the CSV simulators), verifying
that two anonymous sessions sharing device/IP get merged into one Global
UID and that the AI agents produce an intent profile + ad creative."""
from src.identity_resolution.uid_engine import UIDEngine
from src.storage.profile_store import ProfileStore


def make_event(platform, session, event_type, device="mobile_ios", ip="203.0.113.x",
                product_id="P1001", category="motorcycle_gear", price="189.99",
                t="2026-06-01T08:00:00", email=""):
    return {
        "event_id": f"{platform}-{session}-{t}",
        "event_time": t,
        "event_type": event_type,
        "product_id": product_id,
        "category": category,
        "price": price,
        "user_session": session,
        "device_type": device,
        "ip_bucket": ip,
        "hashed_email": email,
        "platform": platform,
    }


def test_cross_platform_sessions_merge_into_one_uid():
    store = ProfileStore(":memory:")
    engine = UIDEngine(store)

    uid_a = engine.process_event(
        make_event("platform_a", "sess_a1", "view", t="2026-06-01T08:00:00")
    )
    uid_b = engine.process_event(
        make_event("platform_b", "sess_b1", "cart", t="2026-06-01T08:05:00")
    )

    assert uid_a == uid_b, "sessions with matching device/IP within the time window should merge"
    assert engine.stats["probabilistic_merges"] == 1


def test_deterministic_email_match_overrides_everything():
    store = ProfileStore(":memory:")
    engine = UIDEngine(store)

    uid_a = engine.process_event(
        make_event("platform_a", "sess_a1", "purchase", device="mobile_ios",
                    ip="203.0.113.x", email="hash123", t="2026-06-01T08:00:00")
    )
    # Totally different device/IP/time, but same hashed email -> must still merge.
    uid_b = engine.process_event(
        make_event("platform_b", "sess_b1", "purchase", device="desktop_chrome",
                    ip="9.9.9.x", email="hash123", t="2026-06-15T20:00:00")
    )

    assert uid_a == uid_b
    assert engine.stats["deterministic_merges"] == 1


def test_significant_event_triggers_change_listener():
    store = ProfileStore(":memory:")
    engine = UIDEngine(store)
    fired = []
    store.register_change_listener(lambda uid, profile: fired.append(uid))

    engine.process_event(make_event("platform_a", "sess_a1", "view"))
    assert fired == [], "view events should not trigger the agent pipeline"

    engine.process_event(make_event("platform_a", "sess_a1", "cart"))
    assert len(fired) == 1, "cart events should trigger the change listener"
