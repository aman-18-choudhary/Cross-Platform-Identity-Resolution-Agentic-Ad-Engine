"""
Task 4.2 - Serving API.

A high-throughput FastAPI app that a (simulated) external ad network calls
to fetch the latest personalized ad creative + recommended products for a
given Global UID. Reads from the same SQLite-backed profile store the
pipeline writes to, so it reflects whatever the ingestion/resolution/agent
pipeline has already produced.

Run with:  uvicorn src.serving.api:app --reload
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.pipeline import Pipeline

app = FastAPI(title="Agentic Ad Engine - Serving API")
pipeline = Pipeline()  # shares the on-disk SQLite store with run_demo.py


class AdResponse(BaseModel):
    global_uid: str
    intent_profile: str | None
    ad_copy: str
    products: list[dict]
    generated_at: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ad/{global_uid}", response_model=AdResponse)
def get_ad(global_uid: str):
    profile = pipeline.store.get_profile(global_uid)
    ad = profile.get("latest_ad")
    if not ad:
        raise HTTPException(
            status_code=404,
            detail=f"No ad creative yet for {global_uid} (no significant event resolved).",
        )
    return AdResponse(
        global_uid=global_uid,
        intent_profile=profile.get("intent_profile"),
        ad_copy=ad["ad_copy"],
        products=ad["products"],
        generated_at=ad["generated_at"],
    )


@app.get("/profile/{global_uid}")
def get_profile(global_uid: str):
    return pipeline.store.get_profile(global_uid)


@app.get("/stats")
def stats():
    return pipeline.summary()
