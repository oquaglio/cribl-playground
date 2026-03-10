#!/usr/bin/env python3
"""
=============================================================================
DEMO 05 - Read events that Cribl forwarded to Elasticsearch
=============================================================================

Once you configure Cribl to send data to Elasticsearch, this script lets
you query what arrived — closing the loop:

  Python  →  Cribl (process/transform)  →  Elasticsearch  →  this script

CRIBL UI STEPS (set up an Elasticsearch destination):
  1. Data > Destinations > Elasticsearch
  2. Click "Add Destination"
  3. Set:
       Elasticsearch URL : http://elasticsearch:9200
       Index             : cribl-logs
  4. Save & commit
  5. In Data > Routes, route your pipeline output to that destination

HOW TO RUN:
  python 05_elasticsearch_reader.py

  Or from Docker:
  docker compose exec demo python /demo/05_elasticsearch_reader.py

You can also open Kibana at http://localhost:5601 to explore the data
visually.
=============================================================================
"""

import json
import sys
import time
import requests

from common import ES_URL

ES_INDEX = "cribl-logs"   # change if you chose a different index name


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def es_get(path: str, body: dict | None = None) -> dict:
    url = f"{ES_URL}{path}"
    try:
        if body:
            resp = requests.post(url, json=body, timeout=10)
        else:
            resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except requests.ConnectionError:
        print(f"  ERROR: Cannot connect to Elasticsearch at {ES_URL}")
        print("  Is the 'elasticsearch' container running?")
        sys.exit(1)


def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print("="*60)


# ---------------------------------------------------------------------------
# Demo queries
# ---------------------------------------------------------------------------

def check_cluster_health() -> None:
    section("Elasticsearch Cluster Health")
    data = es_get("/_cluster/health")
    print(f"  Cluster : {data.get('cluster_name')}")
    print(f"  Status  : {data.get('status')}")
    print(f"  Indices : {data.get('number_of_data_nodes')} node(s)")


def list_indices() -> None:
    section("Available Indices")
    data = es_get("/_cat/indices?format=json&s=index")
    if not data:
        print("  No indices found yet.")
        return
    for idx in data:
        print(f"  {idx.get('index'):40s}  docs={idx.get('docs.count','0'):>8}  "
              f"size={idx.get('store.size','?')}")


def count_docs(index: str) -> int:
    try:
        data = es_get(f"/{index}/_count")
        return data.get("count", 0)
    except requests.HTTPError:
        return 0


def recent_events(index: str, n: int = 5) -> None:
    section(f"Most Recent {n} Events in  '{index}'")

    total = count_docs(index)
    print(f"  Total docs in index: {total:,}")

    if total == 0:
        print("\n  Index is empty — make sure:")
        print("  1. You ran 03_load_generator.py to send events to Cribl")
        print(f"  2. You added an Elasticsearch destination pointing to index '{index}'")
        print("  3. You have a route sending data to that destination")
        return

    query = {
        "size": n,
        "sort": [{"_score": "desc"}],
        "query": {"match_all": {}},
    }
    data = es_get(f"/{index}/_search", body=query)
    hits = data.get("hits", {}).get("hits", [])

    for i, hit in enumerate(hits, 1):
        src = hit.get("_source", {})
        print(f"\n  [{i}] id={hit.get('_id')}")
        # Print a nicely-trimmed view
        for key, val in list(src.items())[:8]:
            print(f"       {key:20s}: {str(val)[:60]}")


def agg_by_sourcetype(index: str) -> None:
    section(f"Event Counts by sourcetype in  '{index}'")

    if count_docs(index) == 0:
        print("  No data yet.")
        return

    query = {
        "size": 0,
        "aggs": {
            "by_sourcetype": {
                "terms": {"field": "sourcetype.keyword", "size": 20}
            }
        }
    }
    try:
        data = es_get(f"/{index}/_search", body=query)
    except requests.HTTPError as e:
        print(f"  Aggregation failed: {e}")
        return

    buckets = data.get("aggregations", {}).get("by_sourcetype", {}).get("buckets", [])
    if not buckets:
        print("  No aggregation results (field 'sourcetype' may not exist).")
        return

    for b in buckets:
        bar   = "#" * (b["doc_count"] // max(1, max(x["doc_count"] for x in buckets) // 20))
        print(f"  {b['key']:30s}  {b['doc_count']:>6,}  {bar}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("DEMO 05 - Elasticsearch Reader (Cribl output)")
    print(f"  ES URL : {ES_URL}")
    print(f"  Index  : {ES_INDEX}")
    print("=" * 60)

    check_cluster_health()
    list_indices()
    recent_events(ES_INDEX)
    agg_by_sourcetype(ES_INDEX)

    print("\n\nTip: Open Kibana at http://localhost:5601 for a visual dashboard!")


if __name__ == "__main__":
    main()
