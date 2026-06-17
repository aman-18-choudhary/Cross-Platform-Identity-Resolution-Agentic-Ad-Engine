"""
Task 2.3 - State Management.

Stores the unified Global UID profile as a flexible JSON document, the way
MongoDB would, but backed by SQLite so the demo needs zero external services.
Also tracks every individual platform session and which Global UID it has
been linked to, plus a deterministic email-hash -> Global UID index for
Task 2.1.

`register_change_listener` + `_fire_change` reproduce MongoDB Change Streams:
whenever a profile receives a "significant" event (cart add/abandon or
purchase), every registered listener is invoked synchronously with the fresh
profile -- this is the hook Module 3 (the AI agents) attaches to.

PRODUCTION: swap this class for a thin wrapper around `pymongo`
(`db.profiles.update_one(..., upsert=True)` + `db.profiles.watch()` for
change streams). The public method signatures below are written to map
1:1 onto that real implementation.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Callable

SIGNIFICANT_EVENT_TYPES = {"cart", "purchase"}

ChangeListener = Callable[[str, dict], None]


class ProfileStore:
    def __init__(self, db_path: str | Path = ":memory:"):
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._listeners: list[ChangeListener] = []
        self._init_schema()

    def _init_schema(self):
        with self._lock:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    platform TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    device_type TEXT,
                    ip_bucket TEXT,
                    hashed_email TEXT,
                    first_seen TEXT,
                    last_seen TEXT,
                    global_uid TEXT,
                    PRIMARY KEY (platform, session_id)
                );

                CREATE TABLE IF NOT EXISTS email_index (
                    hashed_email TEXT PRIMARY KEY,
                    global_uid TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS profiles (
                    global_uid TEXT PRIMARY KEY,
                    document TEXT NOT NULL,
                    updated_at TEXT
                );
                """
            )
            self._conn.commit()

    # ---------------------------------------------------------------- #
    # Session bookkeeping
    # ---------------------------------------------------------------- #
    def get_session(self, platform: str, session_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM sessions WHERE platform=? AND session_id=?",
                (platform, session_id),
            ).fetchone()
        return dict(row) if row else None

    def upsert_session(self, platform: str, session_id: str, device_type: str,
                        ip_bucket: str, hashed_email: str | None, event_time: str) -> dict:
        existing = self.get_session(platform, session_id)
        with self._lock:
            if existing:
                first_seen = existing["first_seen"]
                last_seen = max(existing["last_seen"], event_time)
            else:
                first_seen = last_seen = event_time
            self._conn.execute(
                """INSERT INTO sessions (platform, session_id, device_type, ip_bucket,
                       hashed_email, first_seen, last_seen, global_uid)
                   VALUES (?, ?, ?, ?, ?, ?, ?, COALESCE(
                        (SELECT global_uid FROM sessions WHERE platform=? AND session_id=?), NULL))
                   ON CONFLICT(platform, session_id) DO UPDATE SET
                        device_type=excluded.device_type,
                        ip_bucket=excluded.ip_bucket,
                        hashed_email=excluded.hashed_email,
                        first_seen=excluded.first_seen,
                        last_seen=excluded.last_seen
                """,
                (platform, session_id, device_type, ip_bucket, hashed_email or None,
                 first_seen, last_seen, platform, session_id),
            )
            self._conn.commit()
        return self.get_session(platform, session_id)

    def list_sessions(self, exclude_platform: str | None = None) -> list[dict]:
        with self._lock:
            if exclude_platform:
                rows = self._conn.execute(
                    "SELECT * FROM sessions WHERE platform != ?", (exclude_platform,)
                ).fetchall()
            else:
                rows = self._conn.execute("SELECT * FROM sessions").fetchall()
        return [dict(r) for r in rows]

    def link_session_to_uid(self, platform: str, session_id: str, global_uid: str):
        with self._lock:
            self._conn.execute(
                "UPDATE sessions SET global_uid=? WHERE platform=? AND session_id=?",
                (global_uid, platform, session_id),
            )
            self._conn.commit()

    # ---------------------------------------------------------------- #
    # Deterministic (Task 2.1) email index
    # ---------------------------------------------------------------- #
    def lookup_uid_by_email(self, hashed_email: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT global_uid FROM email_index WHERE hashed_email=?", (hashed_email,)
            ).fetchone()
        return row["global_uid"] if row else None

    def bind_email_to_uid(self, hashed_email: str, global_uid: str):
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO email_index (hashed_email, global_uid) VALUES (?, ?)",
                (hashed_email, global_uid),
            )
            self._conn.commit()

    # ---------------------------------------------------------------- #
    # Profile documents (flexible schema, MongoDB-style)
    # ---------------------------------------------------------------- #
    def get_profile(self, global_uid: str) -> dict:
        with self._lock:
            row = self._conn.execute(
                "SELECT document FROM profiles WHERE global_uid=?", (global_uid,)
            ).fetchone()
        if row:
            return json.loads(row["document"])
        return {
            "global_uid": global_uid,
            "platforms": [],
            "events": [],
            "intent_profile": None,
            "last_intent_update": None,
        }

    def append_event(self, global_uid: str, event: dict) -> dict:
        """Merges a new event into the unified profile document and fires
        change-stream listeners if it's a significant behavioral signal."""
        profile = self.get_profile(global_uid)
        if event["platform"] not in profile["platforms"]:
            profile["platforms"].append(event["platform"])
        profile["events"].append(
            {
                "event_type": event["event_type"],
                "product_id": event["product_id"],
                "category": event.get("category"),
                "price": float(event["price"]) if event.get("price") not in (None, "") else None,
                "platform": event["platform"],
                "event_time": event["event_time"],
            }
        )
        now = time.strftime("%Y-%m-%dT%H:%M:%S")
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO profiles (global_uid, document, updated_at) VALUES (?, ?, ?)",
                (global_uid, json.dumps(profile), now),
            )
            self._conn.commit()

        if event["event_type"] in SIGNIFICANT_EVENT_TYPES:
            self._fire_change(global_uid, profile)
        return profile

    def update_intent_profile(self, global_uid: str, intent_text: str):
        profile = self.get_profile(global_uid)
        profile["intent_profile"] = intent_text
        profile["last_intent_update"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        with self._lock:
            self._conn.execute(
                "UPDATE profiles SET document=? WHERE global_uid=?",
                (json.dumps(profile), global_uid),
            )
            self._conn.commit()

    def set_ad_creative(self, global_uid: str, ad_copy: str, products: list[dict]):
        """Stores the latest generated ad payload (Task 4.1 output) so the
        serving API (Task 4.2) can return it instantly without recomputing."""
        profile = self.get_profile(global_uid)
        profile["latest_ad"] = {
            "ad_copy": ad_copy,
            "products": products,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        with self._lock:
            self._conn.execute(
                "UPDATE profiles SET document=? WHERE global_uid=?",
                (json.dumps(profile), global_uid),
            )
            self._conn.commit()

    def all_profiles(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT document FROM profiles").fetchall()
        return [json.loads(r["document"]) for r in rows]

    # ---------------------------------------------------------------- #
    # Change streams (Mongo Change Streams equivalent)
    # ---------------------------------------------------------------- #
    def register_change_listener(self, callback: ChangeListener):
        self._listeners.append(callback)

    def _fire_change(self, global_uid: str, profile: dict):
        for cb in self._listeners:
            cb(global_uid, profile)
