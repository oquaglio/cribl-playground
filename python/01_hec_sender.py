#!/usr/bin/env python3
"""
=============================================================================
DEMO 01 - Send events to Cribl via HTTP Event Collector (HEC)
=============================================================================

WHAT IS HEC?
  HTTP Event Collector is a Splunk-compatible REST API that Cribl supports
  out of the box.  You POST JSON to an endpoint and Cribl processes and
  routes the events.  It is the simplest way to get data into Cribl.

CRIBL UI STEPS (do these BEFORE running the script):
  1. Open http://localhost:9000  (admin / Admin1234!)
  2. Go to  Data > Sources  and click  HTTP
  3. Make sure the source is "Enabled"
  4. Note the token shown (default = "criblmaster")
  5. That token is already set in .env  ✓

HOW TO RUN:
  # From your laptop (if Cribl is exposed on localhost:8088):
  python 01_hec_sender.py

  # From inside Docker:
  docker compose exec demo python /demo/01_hec_sender.py

WHAT TO OBSERVE IN CRIBL UI:
  Data > Sources > HTTP > Live Data  — you should see events arriving.
=============================================================================
"""

import time
import json
import random
import requests
from datetime import datetime, timezone

from common import CRIBL_HEC_URL, CRIBL_HEC_TOKEN

# ---------------------------------------------------------------------------
HEC_ENDPOINT  = f"{CRIBL_HEC_URL}/services/collector/event"
HEADERS       = {
    "Authorization": f"Splunk {CRIBL_HEC_TOKEN}",
    "Content-Type":  "application/json",
}

# ---------------------------------------------------------------------------
# Sample data helpers
# ---------------------------------------------------------------------------

HTTP_METHODS  = ["GET", "POST", "PUT", "DELETE", "PATCH"]
HTTP_PATHS    = ["/api/users", "/api/orders", "/api/products", "/health", "/login"]
STATUS_CODES  = [200, 200, 200, 201, 400, 401, 403, 404, 500]
USER_AGENTS   = [
    "Mozilla/5.0 (Windows NT 10.0)",
    "python-requests/2.31",
    "curl/7.88",
    "Googlebot/2.1",
]


def make_web_log() -> dict:
    """Return a fake web-server access-log style event."""
    return {
        "timestamp":    datetime.now(timezone.utc).isoformat(),
        "method":       random.choice(HTTP_METHODS),
        "path":         random.choice(HTTP_PATHS),
        "status":       random.choice(STATUS_CODES),
        "bytes":        random.randint(100, 50_000),
        "duration_ms":  round(random.uniform(1, 2000), 2),
        "user_agent":   random.choice(USER_AGENTS),
        "client_ip":    f"10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}",
    }


def make_app_log(level: str = None) -> dict:
    """Return a fake application log event."""
    levels   = ["DEBUG", "INFO", "INFO", "INFO", "WARN", "ERROR"]
    messages = {
        "DEBUG": "Cache lookup: key=session_{id}",
        "INFO":  "User {id} logged in successfully",
        "WARN":  "Slow query detected ({ms}ms) on table=orders",
        "ERROR": "Unhandled exception in payment service: timeout",
    }
    lvl = level or random.choice(levels)
    msg = messages.get(lvl, "Generic log message")
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level":     lvl,
        "service":   random.choice(["auth", "payment", "catalog", "cart"]),
        "message":   msg.format(id=random.randint(1000, 9999),
                                ms=random.randint(500, 5000)),
        "trace_id":  f"trace-{random.randint(10**11, 10**12-1)}",
    }


# ---------------------------------------------------------------------------
# HEC send functions
# ---------------------------------------------------------------------------

def send_single_event(event: dict, sourcetype: str = "python:demo") -> None:
    """Wrap an event in the HEC envelope and POST it."""
    payload = {
        "time":       time.time(),
        "host":       "demo-host",
        "source":     "01_hec_sender.py",
        "sourcetype": sourcetype,
        "index":      "main",
        "event":      event,
    }
    resp = requests.post(HEC_ENDPOINT, json=payload, headers=HEADERS, timeout=5)
    resp.raise_for_status()
    print(f"  [sent]  status={resp.status_code}  event={json.dumps(event)[:80]}...")


def send_batch(events: list[dict], sourcetype: str = "python:demo") -> None:
    """
    HEC supports newline-delimited JSON for batching — much more efficient
    than one HTTP request per event.
    """
    lines = []
    for ev in events:
        envelope = {
            "time":       time.time(),
            "host":       "demo-host",
            "source":     "01_hec_sender.py",
            "sourcetype": sourcetype,
            "event":      ev,
        }
        lines.append(json.dumps(envelope))

    body = "\n".join(lines)
    resp = requests.post(HEC_ENDPOINT, data=body, headers=HEADERS, timeout=5)
    resp.raise_for_status()
    print(f"  [batch] status={resp.status_code}  sent {len(events)} events")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("DEMO 01 - HEC Sender")
    print(f"  Endpoint : {HEC_ENDPOINT}")
    print(f"  Token    : {CRIBL_HEC_TOKEN}")
    print("=" * 60)

    # 1. Send a single web-log event
    print("\n[1] Sending a single web-log event...")
    send_single_event(make_web_log(), sourcetype="web:access")

    time.sleep(0.5)

    # 2. Send a single app-log ERROR event
    print("\n[2] Sending a single ERROR app-log event...")
    send_single_event(make_app_log("ERROR"), sourcetype="app:log")

    time.sleep(0.5)

    # 3. Send a batch of 10 mixed events
    print("\n[3] Sending a batch of 10 mixed events...")
    batch = [make_web_log() for _ in range(5)] + [make_app_log() for _ in range(5)]
    random.shuffle(batch)
    send_batch(batch, sourcetype="python:batch")

    print("\nDone! Check Cribl UI > Data > Sources > HTTP > Live Data")


if __name__ == "__main__":
    main()
