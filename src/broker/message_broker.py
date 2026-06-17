"""
Module 1 - Ingestion & Streaming Layer (Task 1.1 / 1.3).

`MessageBroker` exposes the minimal producer/consumer interface a real Kafka
or RabbitMQ client would: `publish(topic, message)` and `consume(topic)`
(a generator). The demo backend is an in-process queue per topic, persisted
to disk for replay/audit -- this is also what plays the role of the
"Data Lakehouse" sink (Task 1.3): every published event is appended as a
JSON line under `lake/<topic>.jsonl`, mirroring how the proposal's raw event
data would land in S3 before being consumed downstream.

PRODUCTION: swap this class for a thin wrapper around `kafka-python` /
`confluent-kafka` (producer.send / consumer.poll) and point the lake sink at
an S3 bucket via boto3 -- nothing in `src/ingestion`, `src/identity_resolution`,
or the agents needs to change, since they only depend on this interface.
"""
from __future__ import annotations

import json
import queue
import threading
from pathlib import Path
from typing import Iterator

LAKE_DIR = Path(__file__).resolve().parent.parent.parent / "lake"
LAKE_DIR.mkdir(exist_ok=True)


class MessageBroker:
    def __init__(self):
        self._topics: dict[str, queue.Queue] = {}
        self._lock = threading.Lock()

    def _get_topic(self, topic: str) -> queue.Queue:
        with self._lock:
            if topic not in self._topics:
                self._topics[topic] = queue.Queue()
            return self._topics[topic]

    def publish(self, topic: str, message: dict) -> None:
        """Producer side (Task 1.1). Pushes to the live queue AND appends to
        the lake (Task 1.3) for durability/audit/replay."""
        self._get_topic(topic).put(message)
        with open(LAKE_DIR / f"{topic}.jsonl", "a") as f:
            f.write(json.dumps(message) + "\n")

    def queue_depth(self, topic: str) -> int:
        """Used by the consumer's KEDA-style autoscaling simulation (Task 1.2)."""
        return self._get_topic(topic).qsize()

    def consume(self, topic: str, block: bool = True, timeout: float | None = 1.0):
        """Pull a single message, or None if empty and non-blocking/timeout."""
        try:
            return self._get_topic(topic).get(block=block, timeout=timeout)
        except queue.Empty:
            return None

    def replay_from_lake(self, topic: str) -> Iterator[dict]:
        """Re-stream every event ever published to a topic, e.g. for backfills
        or rebuilding profile state from scratch -- mirrors replaying an S3
        data lake through the pipeline again."""
        path = LAKE_DIR / f"{topic}.jsonl"
        if not path.exists():
            return
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    yield json.loads(line)


# Module-level singleton so producers/consumers across the demo share state.
broker = MessageBroker()
