"""
Task 1.2 - Autonomous Pull-Based Runners with KEDA-style autoscaling.

Real KEDA watches Kafka consumer-group lag and scales the number of consumer
pods up/down accordingly. We simulate that exact policy locally with a small
thread pool whose size is recalculated against the broker's queue depth, so
the demo genuinely exhibits "more workers spin up when the queue backs up"
behavior rather than just hard-coding a worker count.

Each consumed event is deduplicated by `event_id` (idempotent processing,
safe to replay the lake) and handed to the identity resolution engine.

PRODUCTION: replace `threading.Thread` workers with Kubernetes Deployment
replicas managed by a KEDA ScaledObject keyed on consumer-group lag; the
`process_event` callback is exactly what each pod's main loop would call.
"""
from __future__ import annotations

import threading
import time
from typing import Callable

from src.broker.message_broker import broker

TOPIC = "raw_clickstream_events"

MIN_WORKERS = 1
MAX_WORKERS = 8
SCALE_UP_QUEUE_DEPTH = 50  # spin up another worker per N queued messages


class AutoscalingConsumerPool:
    def __init__(self, on_event: Callable[[dict], None]):
        self.on_event = on_event
        self._seen_event_ids: set[str] = set()
        self._seen_lock = threading.Lock()
        self._stop = threading.Event()
        self._processed = 0
        self._counter_lock = threading.Lock()
        self._threads: list[threading.Thread] = []

    def _desired_worker_count(self) -> int:
        depth = broker.queue_depth(TOPIC)
        desired = MIN_WORKERS + depth // SCALE_UP_QUEUE_DEPTH
        return max(MIN_WORKERS, min(MAX_WORKERS, desired))

    def _worker_loop(self, worker_id: int):
        while not self._stop.is_set():
            msg = broker.consume(TOPIC, block=True, timeout=0.5)
            if msg is None:
                if self._stop.is_set():
                    return
                continue
            event_id = msg.get("event_id")
            with self._seen_lock:
                if event_id in self._seen_event_ids:
                    continue  # idempotency: skip duplicate replay
                self._seen_event_ids.add(event_id)
            self.on_event(msg)
            with self._counter_lock:
                self._processed += 1

    def run_until_drained(self, poll_interval: float = 0.2):
        """Scales worker threads up while the queue has backlog, then drains
        and exits -- a batch-style run suitable for the demo script."""
        current_target = 0
        while True:
            target = self._desired_worker_count()
            while len(self._threads) < target:
                t = threading.Thread(target=self._worker_loop, args=(len(self._threads),), daemon=True)
                t.start()
                self._threads.append(t)
                if target != current_target:
                    print(f"[consumer-pool] scaled to {target} worker(s) "
                          f"(queue_depth={broker.queue_depth(TOPIC)})")
                    current_target = target

            if broker.queue_depth(TOPIC) == 0:
                time.sleep(poll_interval * 2)  # let in-flight messages finish
                if broker.queue_depth(TOPIC) == 0:
                    break
            time.sleep(poll_interval)

        self._stop.set()
        for t in self._threads:
            t.join(timeout=2)
        print(f"[consumer-pool] drained queue, processed {self._processed} events "
              f"with {len(self._threads)} worker thread(s) total")
        return self._processed
