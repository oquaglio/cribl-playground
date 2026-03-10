#!/usr/bin/env python3
"""
=============================================================================
DEMO 03 - Continuous load generator
=============================================================================

Sends a steady stream of mixed events to Cribl via HEC so you have live
data to watch in the UI while you explore pipelines and routing rules.

Run this in one terminal, keep the Cribl UI open in your browser, and
watch "Live Data" update in real time.

HOW TO RUN:
  python 03_load_generator.py [--eps 5] [--duration 60]

  --eps       events per second (default 2)
  --duration  seconds to run   (default: run forever until Ctrl-C)

  Or from Docker:
  docker compose exec demo python /demo/03_load_generator.py --eps 3
=============================================================================
"""

import argparse
import json
import random
import signal
import sys
import time
import requests
from datetime import datetime, timezone
from faker import Faker

from common import CRIBL_HEC_URL, CRIBL_HEC_TOKEN

fake = Faker()

HEC_ENDPOINT = f"{CRIBL_HEC_URL}/services/collector/event"
HEADERS = {
    "Authorization": f"Splunk {CRIBL_HEC_TOKEN}",
    "Content-Type":  "application/json",
}

# ---------------------------------------------------------------------------
# Event generators
# ---------------------------------------------------------------------------

def web_access_log() -> dict:
    return {
        "type":        "web_access",
        "timestamp":   datetime.now(timezone.utc).isoformat(),
        "method":      random.choice(["GET", "GET", "GET", "POST", "PUT", "DELETE"]),
        "path":        random.choice(["/", "/api/v1/users", "/api/v1/orders",
                                      "/health", "/login", "/logout", "/products"]),
        "status":      random.choices([200, 201, 301, 400, 401, 404, 500],
                                      weights=[50, 10, 5, 10, 5, 15, 5])[0],
        "response_bytes": random.randint(200, 100_000),
        "duration_ms": round(random.expovariate(1 / 150), 1),
        "client_ip":   fake.ipv4(),
        "user_agent":  fake.user_agent(),
        "user_id":     fake.uuid4() if random.random() > 0.3 else None,
    }


def app_log() -> dict:
    levels   = ["DEBUG", "INFO", "INFO", "INFO", "WARN", "ERROR"]
    level    = random.choice(levels)
    services = ["auth-service", "payment-service", "catalog-service",
                "notification-service", "gateway"]
    service  = random.choice(services)

    messages = {
        "DEBUG": f"Cache hit ratio: {random.uniform(0.7, 0.99):.2%}",
        "INFO":  f"Processed request for user={fake.uuid4()} in {random.randint(5, 200)}ms",
        "WARN":  f"High memory usage: {random.randint(75, 95)}%",
        "ERROR": random.choice([
            "NullPointerException in OrderProcessor.java:142",
            "Connection pool exhausted, timeout after 30s",
            "Failed to publish to message queue: broker unavailable",
            "Payment gateway returned HTTP 503",
        ]),
    }

    return {
        "type":      "app_log",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level":     level,
        "service":   service,
        "message":   messages[level],
        "trace_id":  f"trace-{fake.hexify(text='^^^^^^^^^^^^^^', upper=False)}",
        "span_id":   f"span-{fake.hexify(text='^^^^^^^^', upper=False)}",
        "host":      f"{service}-{random.randint(1, 5)}.prod",
    }


def security_event() -> dict:
    event_types = [
        ("login_success",  "INFO",  f"Successful login: user={fake.user_name()} ip={fake.ipv4()}"),
        ("login_failure",  "WARN",  f"Failed login attempt: user={fake.user_name()} ip={fake.ipv4()}"),
        ("permission_denied", "WARN", f"Permission denied: user={fake.user_name()} resource=/admin"),
        ("anomaly",        "ERROR", f"Anomalous traffic detected from {fake.ipv4()}: {random.randint(100,1000)} req/min"),
    ]
    ev_type, level, msg = random.choice(event_types)
    return {
        "type":      "security",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level":     level,
        "event":     ev_type,
        "message":   msg,
        "geo": {
            "country": fake.country_code(),
            "city":    fake.city(),
        },
    }


EVENT_GENERATORS = [
    (web_access_log, "web:access",  0.6),   # 60% web logs
    (app_log,        "app:log",     0.3),   # 30% app logs
    (security_event, "security:event", 0.1), # 10% security events
]


def next_event() -> tuple[dict, str]:
    """Pick a random event type (weighted) and generate an event."""
    generators, sourcetypes, weights = zip(*EVENT_GENERATORS)
    gen, st = random.choices(list(zip(generators, sourcetypes)), weights=weights)[0]
    return gen(), st


# ---------------------------------------------------------------------------
# HEC sender
# ---------------------------------------------------------------------------

BATCH_SIZE = 10   # collect N events before flushing


def flush_batch(batch: list[tuple[dict, str]]) -> bool:
    lines = []
    for ev, st in batch:
        lines.append(json.dumps({
            "time":       time.time(),
            "host":       "load-generator",
            "source":     "03_load_generator.py",
            "sourcetype": st,
            "event":      ev,
        }))
    try:
        resp = requests.post(
            HEC_ENDPOINT,
            data="\n".join(lines),
            headers=HEADERS,
            timeout=5,
        )
        resp.raise_for_status()
        return True
    except requests.RequestException as e:
        print(f"\n  [warn] HEC error: {e}")
        return False


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Cribl load generator")
    parser.add_argument("--eps",      type=float, default=2.0,
                        help="Events per second (default: 2)")
    parser.add_argument("--duration", type=float, default=0,
                        help="Seconds to run (0 = forever, default: 0)")
    args = parser.parse_args()

    eps      = args.eps
    duration = args.duration
    interval = 1.0 / eps

    print("=" * 60)
    print("DEMO 03 - Load Generator")
    print(f"  Target  : {HEC_ENDPOINT}")
    print(f"  Rate    : {eps} events/sec")
    print(f"  Duration: {'forever (Ctrl-C to stop)' if duration == 0 else f'{duration}s'}")
    print("=" * 60)
    print("Press Ctrl-C to stop.\n")

    # Graceful shutdown on Ctrl-C
    running = [True]
    def _stop(sig, frame):
        print("\nStopping...")
        running[0] = False
    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    sent  = 0
    start = time.time()
    batch: list[tuple[dict, str]] = []

    while running[0]:
        if duration > 0 and (time.time() - start) >= duration:
            break

        ev, st = next_event()
        batch.append((ev, st))

        if len(batch) >= BATCH_SIZE:
            if flush_batch(batch):
                sent += len(batch)
                elapsed = time.time() - start
                print(f"\r  Sent {sent:,} events in {elapsed:.1f}s  "
                      f"({sent/elapsed:.1f} eps)   ", end="", flush=True)
            batch.clear()

        time.sleep(interval * BATCH_SIZE)  # sleep per batch

    # Flush remainder
    if batch:
        flush_batch(batch)
        sent += len(batch)

    elapsed = time.time() - start
    print(f"\n\nFinished. Sent {sent:,} events in {elapsed:.1f}s  "
          f"avg {sent/elapsed:.1f} eps")


if __name__ == "__main__":
    main()
