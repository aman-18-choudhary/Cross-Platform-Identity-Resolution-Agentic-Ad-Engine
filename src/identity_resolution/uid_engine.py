"""
Module 2 core - the UID Engine.

`UIDEngine.process_event(event)` is the single entry point the consumer
(Task 1.2) calls for every clickstream event. It:

  1. Upserts the (platform, session_id) session record.
  2. Tries deterministic matching (Task 2.1) via hashed_email.
  3. Falls back to probabilistic matching (Task 2.2) against sessions on
     OTHER platforms using device/IP/time heuristics.
  4. Assigns a brand-new Global UID if no match is found.
  5. Appends the event to the resolved profile (Task 2.3), which may trigger
     downstream AI agents via the store's change-stream listeners.
"""
from __future__ import annotations

import uuid

from src.identity_resolution.deterministic import deterministic_key
from src.identity_resolution.probabilistic import is_match
from src.storage.profile_store import ProfileStore


def new_uid() -> str:
    return f"guid_{uuid.uuid4().hex[:16]}"


class UIDEngine:
    def __init__(self, store: ProfileStore):
        self.store = store
        self.stats = {"deterministic_merges": 0, "probabilistic_merges": 0, "new_uids": 0}

    def _resolve_global_uid(self, session_row: dict, event: dict) -> str:
        platform, session_id = session_row["platform"], session_row["session_id"]

        # Already resolved in a previous event for this session.
        if session_row.get("global_uid"):
            return session_row["global_uid"]

        # --- Task 2.1: deterministic matching -----------------------------
        det_key = deterministic_key(event)
        if det_key:
            hashed_email = det_key.split(":", 1)[1]
            existing_uid = self.store.lookup_uid_by_email(hashed_email)
            if existing_uid:
                self.stats["deterministic_merges"] += 1
                self.store.bind_email_to_uid(hashed_email, existing_uid)
                return existing_uid
            else:
                uid = new_uid()
                self.store.bind_email_to_uid(hashed_email, uid)
                return uid

        # --- Task 2.2: probabilistic matching ------------------------------
        candidate_sessions = self.store.list_sessions(exclude_platform=platform)
        best_uid, best_score = None, 0.0
        for candidate in candidate_sessions:
            if not candidate.get("global_uid"):
                continue
            matched, score = is_match(session_row, candidate)
            if matched and score > best_score:
                best_uid, best_score = candidate["global_uid"], score
        if best_uid:
            self.stats["probabilistic_merges"] += 1
            return best_uid

        # --- No match: brand new identity -----------------------------------
        self.stats["new_uids"] += 1
        return new_uid()

    def process_event(self, event: dict) -> str:
        session_row = self.store.upsert_session(
            platform=event["platform"],
            session_id=event["user_session"],
            device_type=event["device_type"],
            ip_bucket=event["ip_bucket"],
            hashed_email=event.get("hashed_email") or None,
            event_time=event["event_time"],
        )
        global_uid = self._resolve_global_uid(session_row, event)
        self.store.link_session_to_uid(event["platform"], event["user_session"], global_uid)
        self.store.append_event(global_uid, event)
        return global_uid
