"""
Single-command end-to-end demo of the full proposal architecture, running
entirely locally (no Kafka/MongoDB/Pinecone/internet required):

    python run_demo.py

Generates synthetic cross-platform data if missing, streams it through the
ingestion + identity resolution pipeline, lets the AI agents fire on
cart/purchase events, then prints a sample of resolved Global UID profiles
together with the personalized ad creative each one received.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from src.pipeline import DATA_DIR, Pipeline

DB_PATH = Path(__file__).resolve().parent / "cdp_profiles.db"


def ensure_sample_data():
    if not (DATA_DIR / "platform_a.csv").exists() or not (DATA_DIR / "platform_b.csv").exists():
        print("No sample data found -- generating synthetic cross-platform clickstream data...")
        subprocess.run([sys.executable, str(DATA_DIR / "generate_sample_data.py")], check=True)
        print()


def main():
    ensure_sample_data()

    if DB_PATH.exists():
        DB_PATH.unlink()  # fresh run each time for a clean demo

    print("=" * 70)
    print("Cross-Platform Identity Resolution & Agentic Ad Engine -- DEMO RUN")
    print("=" * 70)

    pipeline = Pipeline(db_path=DB_PATH)

    print("\n[Module 1+2] Streaming events through ingestion + UID resolution...\n")
    pipeline.ingest_and_resolve()

    summary = pipeline.summary()
    print("\n" + "-" * 70)
    print("Pipeline summary:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print("-" * 70)

    print("\n[Module 3+4] Sample resolved profiles with AI-generated intent + ad copy:\n")
    profiles_with_ads = [p for p in pipeline.store.all_profiles() if p.get("latest_ad")]
    for profile in profiles_with_ads[:5]:
        print(f"Global UID: {profile['global_uid']}")
        print(f"  Platforms observed : {profile['platforms']}")
        print(f"  Event count        : {len(profile['events'])}")
        print(f"  Intent profile     : {profile['intent_profile']}")
        print(f"  Ad copy            : {profile['latest_ad']['ad_copy']}")
        top_product = profile["latest_ad"]["products"][0]
        print(f"  Top recommendation : {top_product['name']} (${top_product['price']}, "
              f"relevance={top_product['relevance_score']})")
        print()

    print(f"(Showing 5 of {len(profiles_with_ads)} profiles that received ad creatives. "
          f"Full DB at {DB_PATH})")
    print("\nTo serve ads via the API, run:")
    print("  uvicorn src.serving.api:app --reload")
    if profiles_with_ads:
        print(f"  curl http://127.0.0.1:8000/ad/{profiles_with_ads[0]['global_uid']}")


if __name__ == "__main__":
    main()
