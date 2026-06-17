"""
End-to-end orchestrator wiring Modules 1-4 together exactly as the proposal's
data flow describes:

    event simulators -> broker -> autoscaling consumers -> UID engine
        -> profile store (change stream) -> intent profiling agent
        -> vector search -> ad creative agent -> stored ad payload
        (served later by src/serving/api.py)

This module is imported by both `run_demo.py` (batch CLI demo) and
`src/serving/api.py` (so the API serves whatever the pipeline already
resolved, and can also be told to resolve on-demand).
"""
from __future__ import annotations

from pathlib import Path

from src.ai_agents.ad_creative_agent import generate_ad_copy
from src.ai_agents.intent_profiler import generate_intent_profile
from src.ai_agents.product_catalog import CATALOG
from src.ai_agents.vector_search import VectorIndex
from src.broker.message_broker import broker
from src.identity_resolution.uid_engine import UIDEngine
from src.ingestion.consumer import AutoscalingConsumerPool
from src.ingestion.event_simulator import run_all as run_event_simulators
from src.storage.profile_store import ProfileStore

DB_PATH = Path(__file__).resolve().parent.parent / "cdp_profiles.db"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class Pipeline:
    def __init__(self, db_path: str | Path = DB_PATH):
        self.store = ProfileStore(db_path)
        self.uid_engine = UIDEngine(self.store)
        self.vector_index = VectorIndex(CATALOG)
        self.store.register_change_listener(self._on_significant_event)
        self._agent_runs = 0

    # ------------------------------------------------------------------ #
    # Module 3 + 4: triggered automatically by the profile store whenever
    # a "significant" event (cart/purchase) lands -- mirrors a MongoDB
    # Change Stream firing a downstream Lambda/worker in production.
    # ------------------------------------------------------------------ #
    def _on_significant_event(self, global_uid: str, profile: dict):
        intent_profile = generate_intent_profile(global_uid, profile)
        self.store.update_intent_profile(global_uid, intent_profile)

        recommended_products = self.vector_index.search(intent_profile, top_k=3)
        ad_copy = generate_ad_copy(intent_profile, recommended_products)
        self.store.set_ad_creative(global_uid, ad_copy, recommended_products)

        self._agent_runs += 1

    # ------------------------------------------------------------------ #
    # Module 1 + 2: ingest raw events and resolve identities
    # ------------------------------------------------------------------ #
    def ingest_and_resolve(self, data_dir: Path = DATA_DIR) -> int:
        run_event_simulators(data_dir)
        pool = AutoscalingConsumerPool(on_event=self._process_event)
        return pool.run_until_drained()

    def _process_event(self, event: dict):
        self.uid_engine.process_event(event)

    # ------------------------------------------------------------------ #
    # Convenience accessors for the demo script / API
    # ------------------------------------------------------------------ #
    def get_ad_for_uid(self, global_uid: str) -> dict | None:
        profile = self.store.get_profile(global_uid)
        return profile.get("latest_ad")

    def summary(self) -> dict:
        profiles = self.store.all_profiles()
        return {
            "global_uids_resolved": len(profiles),
            "uid_engine_stats": self.uid_engine.stats,
            "agent_runs": self._agent_runs,
            "profiles_with_ads": sum(1 for p in profiles if p.get("latest_ad")),
        }
