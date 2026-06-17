"""
Task 1.1 - Event Simulators.

Parses the (Kaggle-style) CSVs produced by data/generate_sample_data.py and
streams each row as a live JSON event onto the message broker, exactly as a
real production pipeline would replay clickstream logs through a Kafka
producer. Two simulators run independently (one per platform) to emulate
genuinely separate, siloed sources -- the whole point of the project is that
nothing here knows the two platforms share any users.
"""
from __future__ import annotations

import csv
import time
from pathlib import Path

from src.broker.message_broker import broker

TOPIC = "raw_clickstream_events"


def stream_csv(path: Path, platform_label: str, delay: float = 0.0) -> int:
    """Reads a CSV and publishes every row as a JSON event. `delay` simulates
    real-time arrival spacing; 0 for fast batch demo runs."""
    count = 0
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            broker.publish(TOPIC, dict(row))
            count += 1
            if delay:
                time.sleep(delay)
    print(f"[simulator:{platform_label}] published {count} events from {path.name}")
    return count


def run_all(data_dir: Path, delay: float = 0.0) -> int:
    total = 0
    total += stream_csv(data_dir / "platform_a.csv", "platform_a", delay)
    total += stream_csv(data_dir / "platform_b.csv", "platform_b", delay)
    return total


if __name__ == "__main__":
    data_dir = Path(__file__).resolve().parent.parent.parent / "data"
    run_all(data_dir)
