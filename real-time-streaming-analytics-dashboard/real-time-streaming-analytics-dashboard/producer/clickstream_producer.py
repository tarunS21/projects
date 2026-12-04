"""E-commerce clickstream producer for the real-time analytics dashboard.

Generates live user events (page_view / add_to_cart / purchase) as JSON and
publishes them to the `clickstream` Kafka topic. Supports a scheduled traffic
burst so the anomaly detection in the Spark job and its Grafana panel can be
demonstrated without waiting for real traffic spikes.

Environment:
    KAFKA_BOOTSTRAP_SERVERS   default kafka:9092
    TOPIC                     default clickstream
    RATE                      events per second (default 50)
    BURST_AFTER_SECONDS       start the traffic burst after N seconds (default 90)
    BURST_DURATION_SECONDS    burst length (default 60)
    BURST_MULTIPLIER          traffic multiplier during the burst (default 6)

The burst ramp simulates a marketing campaign going live: event volume jumps
several-fold, which the streaming job flags as an anomaly in views/minute.
"""

import argparse
import datetime as dt
import json
import os
import random
import time

from kafka import KafkaProducer

TOPIC = os.getenv("TOPIC", "clickstream")
BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")

REGIONS = ["NA", "EU", "APAC", "LATAM"]
DEVICES = ["mobile", "desktop", "tablet"]

PRODUCTS = [
    ("SKU-1001", "Wireless Mouse", "electronics", 24.99),
    ("SKU-1002", "USB-C Hub", "electronics", 39.99),
    ("SKU-1003", "Mechanical Keyboard", "electronics", 89.00),
    ("SKU-1004", "Running Shoes", "sports", 64.50),
    ("SKU-1005", "Yoga Mat", "sports", 22.00),
    ("SKU-1006", "Cotton T-Shirt", "apparel", 14.90),
    ("SKU-1007", "Denim Jacket", "apparel", 58.00),
    ("SKU-1008", "Espresso Maker", "home", 129.00),
    ("SKU-1009", "Desk Lamp", "home", 34.00),
    ("SKU-1010", "Vitamin C Serum", "beauty", 27.50),
]

EVENT_MIX = [("page_view", 0.70), ("add_to_cart", 0.18), ("purchase", 0.12)]


def make_event(burst: bool = False) -> dict:
    roll = random.random()
    acc = 0.0
    event_type = EVENT_MIX[-1][0]
    for name, weight in EVENT_MIX:
        acc += weight
        if roll <= acc:
            event_type = name
            break

    sku, name, category, price = random.choice(PRODUCTS)
    # impulse buying during the burst: higher conversion, more cart adds
    if burst and event_type == "page_view" and random.random() < 0.15:
        event_type = "add_to_cart"

    return {
        "event_id": f"{dt.datetime.now(dt.timezone.utc).timestamp():.6f}-{random.randint(0, 10**9):09d}",
        "event_type": event_type,
        "event_time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds"),
        "user_id": f"U{random.randint(1, 5000):05d}",
        "session_id": f"S{random.randint(1, 30000):06d}",
        "region": random.choice(REGIONS),
        "device": random.choice(DEVICES),
        "product_id": sku,
        "product_name": name,
        "product_category": category,
        "price": price if event_type == "purchase" else None,
        "quantity": random.randint(1, 3) if event_type == "purchase" else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration-seconds", type=int, default=0,
                        help="stop after N seconds (0 = run forever)")
    args = parser.parse_args()

    rate = float(os.getenv("RATE", "50"))
    burst_after = float(os.getenv("BURST_AFTER_SECONDS", "90"))
    burst_len = float(os.getenv("BURST_DURATION_SECONDS", "60"))
    burst_mult = float(os.getenv("BURST_MULTIPLIER", "6"))

    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP.split(","),
        acks=1,
        retries=3,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8"),
    )

    start = time.monotonic()
    sent = 0
    print(f"producing to {TOPIC} @ {BOOTSTRAP} (rate={rate}/s, burst "
          f"{burst_mult}x after {burst_after}s for {burst_len}s)")

    try:
        while True:
            elapsed = time.monotonic() - start
            if args.duration_seconds and elapsed > args.duration_seconds:
                break
            in_burst = burst_after <= elapsed < burst_after + burst_len
            current_rate = rate * (burst_mult if in_burst else 1.0)

            batch = max(1, int(current_rate / 10))  # send in ~100 ms slices
            for _ in range(batch):
                event = make_event(burst=in_burst)
                producer.send(TOPIC, value=event, key=event["user_id"])
                sent += 1

            if int(elapsed) % 10 < 0.1:
                state = "BURST" if in_burst else "normal"
                print(f"t+{elapsed:6.0f}s  sent={sent:>8}  rate={current_rate:.0f}/s  [{state}]")
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        producer.flush()
        producer.close()
        print(f"stopped after {sent} events")


if __name__ == "__main__":
    main()
