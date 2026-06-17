# Cross-Platform Identity Resolution & Agentic Ad Engine

A privacy-centric Customer Data Platform (CDP) that ingests cross-platform clickstream
events, resolves anonymous sessions into a single **Global UID**, and uses LLM-driven
agents to infer purchase intent and generate targeted ad creatives in real time.

This repository is a runnable reference implementation of the architecture described in
the project proposal. Heavy production infra (Kafka, Kubernetes, MongoDB, Pinecone/Milvus)
is abstracted behind small interfaces so the **entire pipeline runs locally** with zero
external services for demo/judging purposes, while staying swap-in-compatible with the
real infra described below.

## Architecture -> Code map

| Proposal module                          | Code location                                   | Demo-mode implementation                  | Production swap-in                |
|-------------------------------------------|--------------------------------------------------|--------------------------------------------|-------------------------------------|
| 1.1 Event Simulators                       | `src/ingestion/event_simulator.py`               | reads Kaggle-style CSV, publishes JSON      | Kafka producer (same interface)     |
| 1.2 Pull-based autoscaled consumers (KEDA) | `src/ingestion/consumer.py`                       | thread-pool pull workers, queue-depth scaling | KEDA-scaled K8s consumer pods     |
| 1.3 Data Lakehouse                         | `src/broker/message_broker.py` (`lake/` sink)     | append-only JSONL files                     | S3 bucket sink                      |
| 2.1 Deterministic Matching                 | `src/identity_resolution/deterministic.py`        | hashed-email / device-id exact match        | same logic, scaled                  |
| 2.2 Probabilistic Matching                 | `src/identity_resolution/probabilistic.py`        | weighted similarity score (IP, time, device)| same logic + ML scoring             |
| 2.3 State Management                       | `src/storage/profile_store.py`                    | SQLite w/ JSON column (document-like) + change callbacks | MongoDB + Change Streams |
| 3.1 User Profiling Agent                   | `src/ai_agents/intent_profiler.py`                | Claude API call (mock fallback offline)     | same, at scale                      |
| 3.2/3.3 Vector Search / Product Matching   | `src/ai_agents/vector_search.py`                  | TF-IDF cosine similarity index              | Milvus / Pinecone embeddings        |
| 4.1 Ad Creative Agent                      | `src/ai_agents/ad_creative_agent.py`              | Claude API call (mock fallback offline)     | same, at scale                      |
| 4.2 Serving API                            | `src/serving/api.py`                              | FastAPI app                                 | same, behind load balancer          |
| 4.3 Infra Automation                       | `infra/main.tf`                                   | Terraform skeleton                          | full EKS/MSK/Atlas/S3 stack         |

## Why "demo mode"?

Hackathon judging environments rarely have a live Kafka/MongoDB/Pinecone cluster or an
Anthropic API key configured. Every component therefore has a **local, dependency-light
default** (stdlib + SQLite + scikit-learn) so `python run_demo.py` works out of the box,
and a clearly marked seam where the real infra/API plugs in (see table above and inline
`# PRODUCTION:` comments in each file).

## Quick start

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 1. Generate synthetic cross-platform clickstream data (Phase 1 of proposal)
python data/generate_sample_data.py

# 2. Run the full pipeline end-to-end (ingestion -> UID resolution -> agent -> ad)
python run_demo.py

# 3. (optional) Launch the serving API
uvicorn src.serving.api:app --reload
# then: curl http://127.0.0.1:8000/ad/<global_uid>
```

To use real Claude-generated intent profiles and ad copy instead of the offline mock,
export an API key before running:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

## Repository layout

```
data/                     synthetic dataset generator + generated CSVs
src/broker/               lightweight pub-sub broker (Kafka-interface-compatible) + lake sink
src/ingestion/             event simulators (producers) + pull consumers (KEDA-style)
src/identity_resolution/   deterministic + probabilistic matching, UID engine
src/storage/                profile store (SQLite document store w/ change triggers)
src/ai_agents/             intent profiling agent, vector search, ad creative agent
src/serving/                FastAPI serving layer
infra/                       Terraform skeleton for cloud deployment
tests/                       unit tests for matching + pipeline
run_demo.py                  single command end-to-end run
```

## Design notes

- **No PII required for matching.** Probabilistic linking uses only behavioral
  heuristics (IP range bucket, device fingerprint, time-of-day window) as required by the
  proposal's privacy-centric goal. Deterministic linking is the only path that uses a
  hashed identifier, and the hash is one-way (SHA-256) so raw emails are never stored.
- **Idempotent, replayable ingestion.** Every event carries `event_id`; consumers
  dedupe so re-running the simulator (or replaying the lake) is safe.
- **Swappable interfaces.** `MessageBroker`, `ProfileStore`, and `VectorIndex` are small
  abstract classes; production backends implement the same methods, so nothing above
  them (resolution engine, agents, API) needs to change.

## Tests

```bash
python -m pytest tests/ -v
```
