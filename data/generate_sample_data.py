"""
Phase 1 - Open-Source Data Sourcing (synthetic stand-in).

Generates two CSVs that mimic the structure of the public Kaggle "Ecommerce
Clickstream Dataset" and "E-commerce User Behavior and Transaction Dataset":
    event_time, event_type, product_id, category, price, user_session,
    device_type, ip_bucket, hashed_email, platform

Implements the "Implementation Trick" from the proposal:
  - 60% of synthetic users only ever appear on Platform A
  - 40% of synthetic users only ever appear on Platform B
  - A configurable overlap fraction of users appear on BOTH platforms under
    different anonymous session IDs, but matching device_type + ip_bucket
    (and sometimes hashed_email), giving the identity resolution engine real
    signal to stitch on.

Run directly to write data/platform_a.csv and data/platform_b.csv.
"""
import csv
import hashlib
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)

OUT_DIR = Path(__file__).parent
N_TOTAL_USERS = 500
OVERLAP_FRACTION = 0.25          # fraction of users present on both platforms
EVENTS_PER_USER = (3, 12)        # min/max events per user per platform visit
PRODUCTS = [
    ("P{:04d}".format(i), cat, round(random.uniform(15, 350), 2))
    for i, cat in enumerate(
        random.choices(
            ["motorcycle_gear", "running_shoes", "kitchen_appliances",
             "laptops", "skincare", "camping_gear", "headphones", "office_chairs"],
            k=200,
        )
    )
]
DEVICE_TYPES = ["mobile_ios", "mobile_android", "desktop_chrome", "desktop_safari", "tablet"]
IP_BUCKETS = ["203.0.113.x", "198.51.100.x", "192.0.2.x", "172.16.45.x", "10.20.30.x", "84.91.12.x"]
EVENT_TYPES_WEIGHTED = ["view"] * 6 + ["cart"] * 3 + ["purchase"] * 1


def make_email_hash(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()[:16]


def gen_user_pool(n_users: int):
    """Create user 'truth' records we control, so we know the right answer
    for evaluating the identity resolution engine later."""
    users = []
    for i in range(n_users):
        device = random.choice(DEVICE_TYPES)
        ip = random.choice(IP_BUCKETS)
        has_email = random.random() < 0.35  # only some users check out with an email
        email_hash = make_email_hash(f"user-{i}@example.com") if has_email else None
        users.append(
            {
                "true_user_id": f"truth_{i:04d}",
                "device_type": device,
                "ip_bucket": ip,
                "email_hash": email_hash,
            }
        )
    return users


def gen_events_for_user(user, platform: str, start_time: datetime):
    events = []
    session_id = f"sess_{uuid.uuid4().hex[:12]}"
    t = start_time
    n_events = random.randint(*EVENTS_PER_USER)
    for _ in range(n_events):
        product_id, category, price = random.choice(PRODUCTS)
        event_type = random.choice(EVENT_TYPES_WEIGHTED)
        t += timedelta(minutes=random.randint(1, 25))
        events.append(
            {
                "event_id": uuid.uuid4().hex,
                "event_time": t.isoformat(),
                "event_type": event_type,
                "product_id": product_id,
                "category": category,
                "price": price,
                "user_session": session_id,
                "device_type": user["device_type"],
                "ip_bucket": user["ip_bucket"],
                "hashed_email": user["email_hash"] or "",
                "platform": platform,
            }
        )
    return events


def main():
    users = gen_user_pool(N_TOTAL_USERS)
    n_overlap = int(N_TOTAL_USERS * OVERLAP_FRACTION)
    overlap_users = users[:n_overlap]
    a_only_users = users[n_overlap : n_overlap + int((N_TOTAL_USERS - n_overlap) * 0.6)]
    b_only_users = users[n_overlap + len(a_only_users):]

    base_time = datetime(2026, 6, 1, 8, 0, 0)

    platform_a_events = []
    platform_b_events = []

    for u in overlap_users:
        # same person browses on Platform A first, then later on Platform B,
        # under two different anonymous sessions -> no shared session id,
        # only shared device_type / ip_bucket (+ maybe hashed_email)
        t_a = base_time + timedelta(minutes=random.randint(0, 600))
        platform_a_events += gen_events_for_user(u, "platform_a", t_a)
        t_b = t_a + timedelta(minutes=random.randint(15, 240))
        platform_b_events += gen_events_for_user(u, "platform_b", t_b)

    for u in a_only_users:
        t_a = base_time + timedelta(minutes=random.randint(0, 600))
        platform_a_events += gen_events_for_user(u, "platform_a", t_a)

    for u in b_only_users:
        t_b = base_time + timedelta(minutes=random.randint(0, 600))
        platform_b_events += gen_events_for_user(u, "platform_b", t_b)

    random.shuffle(platform_a_events)
    random.shuffle(platform_b_events)

    fieldnames = [
        "event_id", "event_time", "event_type", "product_id", "category",
        "price", "user_session", "device_type", "ip_bucket", "hashed_email", "platform",
    ]

    for name, rows in [("platform_a.csv", platform_a_events), ("platform_b.csv", platform_b_events)]:
        path = OUT_DIR / name
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {len(rows):5d} events -> {path}")

    print(f"\nGround truth: {n_overlap} users overlap across both platforms "
          f"({len(a_only_users)} A-only, {len(b_only_users)} B-only).")
    print("This ground truth is what the identity resolution engine should recover.")


if __name__ == "__main__":
    main()
