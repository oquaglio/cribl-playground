#!/usr/bin/env python3
"""
=============================================================================
DEMO 04 - Cribl REST API Explorer
=============================================================================

Cribl Stream has a full REST API that lets you:
  - Inspect sources, destinations, pipelines, and routes
  - Create/update pipeline configurations programmatically
  - Trigger commits (apply config changes)
  - Pull metrics and system health

This demo shows read-only API calls so you can safely explore without
accidentally changing anything important.

Docs: https://docs.cribl.io/stream/api-reference/

HOW TO RUN:
  python 04_cribl_api.py

  Or from Docker:
  docker compose exec demo python /demo/04_cribl_api.py
=============================================================================
"""

import json
import sys
import requests
from requests.auth import HTTPBasicAuth

from common import CRIBL_URL, CRIBL_USER, CRIBL_PASS


# ---------------------------------------------------------------------------
# API client helpers
# ---------------------------------------------------------------------------

class CriblAPI:
    """Thin wrapper around Cribl Stream REST API with token auth."""

    def __init__(self, base_url: str, username: str, password: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.session  = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        self._login(username, password)

    def _login(self, username: str, password: str) -> None:
        """Authenticate and store the bearer token."""
        resp = self.session.post(
            f"{self.base_url}/api/v1/auth/login",
            json={"username": username, "password": password},
            timeout=10,
        )
        if resp.status_code != 200:
            print(f"  ERROR: Login failed ({resp.status_code}): {resp.text}")
            sys.exit(1)
        token = resp.json().get("token")
        if not token:
            print(f"  ERROR: No token in response: {resp.json()}")
            sys.exit(1)
        self.session.headers["Authorization"] = f"Bearer {token}"
        print(f"  [auth] Logged in as '{username}'  ✓")

    def get(self, path: str) -> dict:
        resp = self.session.get(f"{self.base_url}{path}", timeout=10)
        resp.raise_for_status()
        return resp.json()

    def post(self, path: str, body: dict) -> dict:
        resp = self.session.post(f"{self.base_url}{path}", json=body, timeout=10)
        resp.raise_for_status()
        return resp.json()


# ---------------------------------------------------------------------------
# Demo sections
# ---------------------------------------------------------------------------

def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print("="*60)


def pretty(data) -> None:
    print(json.dumps(data, indent=2, default=str))


def demo_health(api: CriblAPI) -> None:
    section("1. System Health")
    data = api.get("/api/v1/health")
    print(f"  Status  : {data.get('status', 'unknown')}")
    print(f"  Version : {data.get('version', 'unknown')}")
    print(f"  Uptime  : {data.get('uptimeSecs', 0):.0f}s")


def demo_sources(api: CriblAPI) -> None:
    section("2. Configured Sources (Inputs)")
    data = api.get("/api/v1/m/default/inputs")
    items = data.get("items", [])
    if not items:
        print("  No sources found yet — configure them in the UI first.")
        return
    for src in items:
        status = "enabled " if src.get("disabled") is not True else "disabled"
        print(f"  [{status}]  {src.get('type','?'):15s}  id={src.get('id','?')}")


def demo_destinations(api: CriblAPI) -> None:
    section("3. Configured Destinations (Outputs)")
    data = api.get("/api/v1/m/default/outputs")
    items = data.get("items", [])
    if not items:
        print("  No destinations found yet — configure them in the UI first.")
        return
    for dst in items:
        status = "enabled " if dst.get("disabled") is not True else "disabled"
        print(f"  [{status}]  {dst.get('type','?'):15s}  id={dst.get('id','?')}")


def demo_pipelines(api: CriblAPI) -> None:
    section("4. Pipelines")
    data = api.get("/api/v1/m/default/pipelines")
    items = data.get("items", [])
    if not items:
        print("  No pipelines found.")
        return
    for pl in items:
        funcs = pl.get("conf", {}).get("functions", [])
        print(f"  Pipeline: {pl.get('id'):30s}  functions={len(funcs)}")
        for fn in funcs:
            print(f"            - {fn.get('filter','*'):30s}  →  {fn.get('id','?')}")


def demo_routes(api: CriblAPI) -> None:
    section("5. Routes (Data routing table)")
    data = api.get("/api/v1/m/default/routes")
    routes = data.get("routes", [])
    if not routes:
        print("  No routes configured.")
        return
    for r in routes:
        print(f"  Route   : {r.get('id','?')}")
        print(f"    Filter   : {r.get('filter','*')}")
        print(f"    Pipeline : {r.get('pipeline','(none)')}")
        print(f"    Output   : {r.get('output','(none)')}")
        print()


def demo_metrics(api: CriblAPI) -> None:
    section("6. System Metrics (last 60s)")
    try:
        data = api.get("/api/v1/system/metrics/queries/total")
        pretty(data)
    except requests.HTTPError as e:
        print(f"  Metrics endpoint returned {e.response.status_code}")
        print("  (This is normal if no data has flowed through yet.)")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("DEMO 04 - Cribl REST API Explorer")
    print(f"  URL  : {CRIBL_URL}")
    print(f"  User : {CRIBL_USER}")
    print("=" * 60)

    api = CriblAPI(CRIBL_URL, CRIBL_USER, CRIBL_PASS)

    demo_health(api)
    demo_sources(api)
    demo_destinations(api)
    demo_pipelines(api)
    demo_routes(api)
    demo_metrics(api)

    print("\n\nDone. All read-only — nothing was changed.\n")


if __name__ == "__main__":
    main()
