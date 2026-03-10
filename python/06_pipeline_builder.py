#!/usr/bin/env python3
"""
=============================================================================
DEMO 06 - Create a Cribl Pipeline via REST API
=============================================================================

This is the "advanced" demo.  It uses the Cribl REST API to:
  1. Create a new pipeline called "playground-pipeline"
  2. Add a series of pipeline functions (filter, eval, drop, etc.)
  3. Commit the config change so it takes effect

A Cribl pipeline is a sequence of functions applied to every event.
Common functions include:
  - Eval        — add/modify/remove fields using JavaScript expressions
  - Drop        — discard events matching a filter
  - Mask        — redact sensitive data (e.g. credit-card numbers)
  - Serialize   — convert event format (JSON ↔ key=value ↔ CSV)
  - Aggregate   — roll up stats at the edge

CRIBL PIPELINE FUNCTION REFERENCE:
  https://docs.cribl.io/stream/pipeline-functions/

HOW TO RUN:
  python 06_pipeline_builder.py

  Or from Docker:
  docker compose exec demo python /demo/06_pipeline_builder.py

NOTE: This WILL make changes to your Cribl config.  The pipeline it
creates is called "playground-pipeline" — you can delete it from the
UI under Pipelines if you want to clean up.
=============================================================================
"""

import sys
import json
import requests

from common import CRIBL_URL, CRIBL_USER, CRIBL_PASS


# ---------------------------------------------------------------------------
# Cribl API client (same as demo 04)
# ---------------------------------------------------------------------------

class CriblAPI:
    def __init__(self, base_url: str, username: str, password: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.session  = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        self._login(username, password)

    def _login(self, username: str, password: str) -> None:
        resp = self.session.post(
            f"{self.base_url}/api/v1/auth/login",
            json={"username": username, "password": password},
            timeout=10,
        )
        resp.raise_for_status()
        token = resp.json()["token"]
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

    def patch(self, path: str, body: dict) -> dict:
        resp = self.session.patch(f"{self.base_url}{path}", json=body, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def delete(self, path: str) -> None:
        resp = self.session.delete(f"{self.base_url}{path}", timeout=10)
        resp.raise_for_status()


# ---------------------------------------------------------------------------
# Pipeline definition
# ---------------------------------------------------------------------------

PIPELINE_ID = "playground-pipeline"

PIPELINE_CONFIG = {
    "id": PIPELINE_ID,
    "conf": {
        "description": "Auto-created by 06_pipeline_builder.py — feel free to edit in UI",
        "asyncFuncTimeout": 1000,
        "functions": [
            # ── Function 1: Add a processing timestamp ──────────────────────
            {
                "id":       "eval",
                "filter":   "true",      # apply to ALL events
                "disabled": False,
                "conf": {
                    "add": [
                        {
                            "name":  "_proc_time",
                            "value": "Date.now()"   # JavaScript expression
                        },
                        {
                            "name":  "_pipeline",
                            "value": "'playground-pipeline'"
                        }
                    ]
                },
                "description": "Stamp every event with processing time"
            },

            # ── Function 2: Parse JSON if event is a string ──────────────────
            {
                "id":       "auto_timestamp",
                "filter":   "true",
                "disabled": False,
                "conf": {
                    "srcField":  "_raw",
                    "dstField":  "timestamp",
                    "defaultTimezone": "UTC",
                    "timeExpression": "time.getTime()/1000",
                    "type": "auto"
                },
                "description": "Auto-detect timestamps"
            },

            # ── Function 3: Drop DEBUG events (reduce noise) ─────────────────
            {
                "id":       "drop",
                "filter":   "level == 'DEBUG'",   # JavaScript filter expression
                "disabled": False,
                "conf":     {},
                "description": "Drop DEBUG-level events to reduce volume"
            },

            # ── Function 4: Tag ERROR events ─────────────────────────────────
            {
                "id":       "eval",
                "filter":   "level == 'ERROR'",
                "disabled": False,
                "conf": {
                    "add": [
                        {"name": "_severity", "value": "'HIGH'"},
                        {"name": "_alert",    "value": "true"}
                    ]
                },
                "description": "Tag ERROR events for alerting"
            },

            # ── Function 5: Remove noisy/internal fields ─────────────────────
            {
                "id":       "eval",
                "filter":   "true",
                "disabled": False,
                "conf": {
                    "remove": ["user_agent", "span_id"]   # strip these fields
                },
                "description": "Remove high-cardinality fields to save storage"
            },
        ]
    }
}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("DEMO 06 - Pipeline Builder")
    print(f"  Cribl URL  : {CRIBL_URL}")
    print(f"  Pipeline   : {PIPELINE_ID}")
    print("=" * 60)

    api = CriblAPI(CRIBL_URL, CRIBL_USER, CRIBL_PASS)

    # 1. Check if the pipeline already exists
    print("\n[1] Checking for existing pipeline...")
    existing = api.get("/api/v1/m/default/pipelines")
    ids = [p["id"] for p in existing.get("items", [])]
    if PIPELINE_ID in ids:
        print(f"  Pipeline '{PIPELINE_ID}' already exists — deleting and recreating...")
        api.delete(f"/api/v1/m/default/pipelines/{PIPELINE_ID}")

    # 2. Create the pipeline
    print(f"\n[2] Creating pipeline '{PIPELINE_ID}'...")
    result = api.post("/api/v1/m/default/pipelines", PIPELINE_CONFIG)
    print(f"  Created: {result.get('id', '?')}")
    fns = result.get("conf", {}).get("functions", [])
    print(f"  Functions:")
    for fn in fns:
        print(f"    - [{fn.get('filter','*'):30s}]  {fn.get('id')}  "
              f"— {fn.get('description','')}")

    # 3. Commit the config change
    print("\n[3] Committing config changes...")
    try:
        commit_result = api.post(
            "/api/v1/m/default/version/commit",
            {"message": f"Added {PIPELINE_ID} via Python API demo"}
        )
        print(f"  Committed: {commit_result.get('commit','?')}")
    except requests.HTTPError as e:
        print(f"  Commit returned {e.response.status_code} — this may be fine.")
        print("  (Some Cribl versions auto-commit; check the UI.)")

    print(f"""
Done!

Next steps in the Cribl UI:
  1. Open http://localhost:9000
  2. Go to  Processing > Pipelines
  3. Find  '{PIPELINE_ID}'  and click to explore it
  4. Go to  Data > Routes  and attach this pipeline to a source
  5. Send events with demo 03_load_generator.py and watch them transform!
""")


if __name__ == "__main__":
    main()
