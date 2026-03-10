# Cribl Learning Playground

A Docker Compose environment for learning [Cribl Stream](https://cribl.io/stream/) from scratch — with Python demos that show real data flowing through the platform.

---

## What Is Cribl Stream?

Cribl Stream is a **data pipeline / observability pipeline** tool that sits between your data sources (apps, servers, network devices) and your storage/analytics backends. It lets you:

- **Route** data — send logs to different destinations based on content
- **Transform** data — parse, enrich, rename, or mask fields
- **Reduce** data — drop duplicate or low-value events before they hit storage
- **Replay** data — re-process historical data through updated pipelines

Think of it as a smart traffic controller for your observability data.

```
[Sources]         [Cribl Stream]          [Destinations]
  Apps    ──┐                          ┌── Elasticsearch
  Servers ──┼──► Ingest ► Pipelines ──┼── Splunk
  Network ──┘   (transform/reduce)    └── S3 / file
```

---

## Architecture of This Playground

```
┌─────────────────────────────────────────────────────────────────┐
│  Docker Network: playground                                      │
│                                                                  │
│  ┌─────────────┐    HEC/Syslog    ┌──────────────────────────┐  │
│  │  demo       │ ──────────────►  │  cribl-stream            │  │
│  │  (Python)   │                  │  port 9000 (UI)          │  │
│  └─────────────┘                  │  port 8088 (HEC input)   │  │
│                                   │  port 9514 (Syslog)      │  │
│                                   └──────────┬───────────────┘  │
│                                              │ (output)         │
│                                              ▼                  │
│                                   ┌──────────────────────────┐  │
│                                   │  elasticsearch           │  │
│                                   │  port 9200               │  │
│                                   └──────────┬───────────────┘  │
│                                              │                  │
│                                              ▼                  │
│                                   ┌──────────────────────────┐  │
│                                   │  kibana                  │  │
│                                   │  port 5601 (UI)          │  │
│                                   └──────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

| Service         | URL                          | Credentials       |
|-----------------|------------------------------|-------------------|
| Cribl Stream UI | http://localhost:9000        | admin / Admin1234! |
| Kibana          | http://localhost:5601        | (none required)   |
| Elasticsearch   | http://localhost:9200        | (none required)   |

---

## Quick Start

### 1. Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) or Docker Engine + Docker Compose v2
- Python 3.10+ (only needed to run scripts locally; not needed inside Docker)

### 2. Start the Stack

```bash
# Clone / enter the directory
cd cribl-playground

# Pull images and start everything
docker compose up -d --build

# Watch startup logs (takes ~60s for Cribl to be ready)
docker compose logs -f cribl
```

Wait until you see Cribl's startup complete, then open:
**http://localhost:9000** → log in with `admin` / `Admin1234!`

### 3. First-Time Cribl UI Setup

Cribl Stream needs a few sources and destinations configured before data can flow. Walk through these once:

#### Enable the HTTP (HEC) Source
1. Data → Sources → HTTP
2. Click the toggle to **Enable**
3. Note the default token: `criblmaster`
4. Click **Save** then **Commit** in the top-right

#### Enable the Syslog Source
1. Data → Sources → Syslog
2. **Enable** the TCP listener on port `9514`
3. **Save** and **Commit**

#### Add an Elasticsearch Destination
1. Data → Destinations → Elasticsearch
2. Click **Add Destination**
3. Set:
   - **Elasticsearch URL**: `http://elasticsearch:9200`
   - **Index**: `cribl-logs`
4. **Save** and **Commit**

#### Create a Route
1. Data → Routes
2. Click **Add Route** (or edit the default route)
3. Set the Output to your new Elasticsearch destination
4. **Save** and **Commit**

---

## Python Demo Scripts

All scripts live in [python/](python/). They read connection settings from
environment variables (pre-set in Docker; set them manually to run locally).

### Run from Docker (recommended)

```bash
# Drop into the demo container
docker compose exec demo bash

# Then run any script:
python /demo/01_hec_sender.py
python /demo/02_syslog_sender.py
python /demo/03_load_generator.py --eps 5
python /demo/04_cribl_api.py
python /demo/05_elasticsearch_reader.py
python /demo/06_pipeline_builder.py
```

### Run from your laptop

```bash
cd python
pip install -r requirements.txt

# Set env vars to point to localhost (Cribl ports are exposed)
export CRIBL_URL=http://localhost:9000
export CRIBL_HEC_URL=http://localhost:8088
export CRIBL_HEC_TOKEN=criblmaster
export CRIBL_USER=admin
export CRIBL_PASS=Admin1234!
export SYSLOG_HOST=localhost
export SYSLOG_TCP_PORT=9514
export ES_URL=http://localhost:9200

python 01_hec_sender.py
```

---

## Demo Walkthrough

### Demo 01 — HEC Sender (start here!)

Sends three batches of events to Cribl via the HTTP Event Collector API.

```bash
docker compose exec demo python /demo/01_hec_sender.py
```

**What to watch in Cribl UI:**
- Data → Sources → HTTP → click **Live Data** (top-right of source page)
- You'll see the raw JSON events arriving in real time

**Key concept:** HEC is a Splunk-compatible REST endpoint. Every event is
wrapped in an "envelope" with metadata (host, source, sourcetype, time).

---

### Demo 02 — Syslog Sender

Sends RFC-5424 formatted syslog messages over TCP to Cribl.

```bash
docker compose exec demo python /demo/02_syslog_sender.py
```

**What to watch:**
- Data → Sources → Syslog → **Live Data**

**Key concept:** Syslog is the native logging protocol of Linux/Unix.
Cribl parses the PRI field to extract facility and severity automatically.

---

### Demo 03 — Continuous Load Generator

Generates a steady stream of mixed events (web logs, app logs, security events)
so you have live data to watch while exploring the UI.

```bash
# Run at 5 events/sec for 2 minutes
docker compose exec demo python /demo/03_load_generator.py --eps 5 --duration 120

# Or run forever (Ctrl-C to stop)
docker compose exec demo python /demo/03_load_generator.py --eps 2
```

**What to explore while it runs:**
- Data → Sources → HTTP → **Live Data** — watch events arrive
- Processing → Pipelines → click a pipeline → **Preview** mode
- Monitoring → System — see ingestion throughput metrics

---

### Demo 04 — Cribl REST API Explorer (read-only)

Uses Cribl's REST API to inspect your configuration — sources, destinations,
pipelines, and routes. Nothing is modified.

```bash
docker compose exec demo python /demo/04_cribl_api.py
```

**Key concept:** Everything you can do in the Cribl UI can also be done via
REST API — useful for GitOps, automation, and CI/CD pipelines.

---

### Demo 05 — Elasticsearch Reader

Queries Elasticsearch to see events that Cribl has forwarded there.
Closes the loop: Python → Cribl → Elasticsearch → Python.

```bash
docker compose exec demo python /demo/05_elasticsearch_reader.py
```

**Requires:** Elasticsearch destination configured in Cribl (see Setup above).

---

### Demo 06 — Pipeline Builder (API)

Programmatically creates a Cribl pipeline with multiple functions:

| Function | Effect |
|----------|--------|
| Eval | Adds `_proc_time` and `_pipeline` fields to every event |
| Drop | Discards all `DEBUG` level events (volume reduction) |
| Eval | Tags `ERROR` events with `_severity=HIGH` for alerting |
| Eval | Removes noisy fields (`user_agent`, `span_id`) |

```bash
docker compose exec demo python /demo/06_pipeline_builder.py
```

Then in the UI: Processing → Pipelines → `playground-pipeline`

---

## Core Cribl Concepts Cheat Sheet

| Concept | What It Is |
|---------|------------|
| **Source (Input)** | Where data enters Cribl — HTTP/HEC, Syslog, Kafka, S3, etc. |
| **Destination (Output)** | Where data goes — Elasticsearch, Splunk, S3, Kafka, etc. |
| **Pipeline** | Ordered list of functions that transform/filter events |
| **Route** | Rule that decides which pipeline + destination to use per event |
| **Pack** | A shareable bundle of sources/destinations/pipelines (like a plugin) |
| **Worker Group** | A cluster of Cribl workers (for scale; we use single-node here) |
| **Commit** | Like `git commit` — saves your config changes and applies them |

### Pipeline Function Types

| Function | Purpose |
|----------|---------|
| `eval` | Add/modify/remove fields using JavaScript expressions |
| `drop` | Discard events matching a filter |
| `mask` | Redact/hash sensitive data (PCI, HIPAA, PII) |
| `serialize` | Convert format: JSON ↔ key=value ↔ CSV |
| `regex_extract` | Extract fields from raw text using regex |
| `lookup` | Enrich events from a CSV lookup table |
| `aggregation` | Roll up counts/stats at the edge before forwarding |
| `publish_metrics` | Convert logs to metrics |

---

## Common Troubleshooting

**Cribl not starting / can't reach :9000**
```bash
docker compose logs cribl
# Wait 60–90s for full startup; check for port conflicts
```

**HEC returning 401 Unauthorized**
```bash
# Check the token in Cribl UI: Data > Sources > HTTP > token
# Update CRIBL_HEC_TOKEN in .env then restart the demo container
docker compose restart demo
```

**Events not reaching Elasticsearch**
- Check Data → Routes — make sure a route exists pointing to your ES destination
- Check Data → Destinations → Elasticsearch → **Live Data**
- Check Elasticsearch is up: `curl http://localhost:9200/_cluster/health`

**Reset everything**
```bash
docker compose down -v   # -v removes volumes (wipes Cribl config + ES data)
docker compose up -d --build
```

---

## Next Steps

1. **Cribl Docs**: https://docs.cribl.io/stream/
2. **Free Training**: https://cribl.io/university/  (Cribl University — free courses)
3. **Community**: https://cribl.io/community/  (Slack workspace)
4. **Packs** (pre-built pipeline bundles): https://packs.cribl.io/

---

## Project Structure

```
cribl-playground/
├── docker-compose.yml          # Service definitions
├── .env                        # Credentials & config
├── README.md                   # This file
└── python/
    ├── Dockerfile              # Python runtime image
    ├── requirements.txt
    ├── common.py               # Shared env-var config
    ├── 01_hec_sender.py        # Send events via HTTP HEC
    ├── 02_syslog_sender.py     # Send syslog over TCP
    ├── 03_load_generator.py    # Continuous event stream
    ├── 04_cribl_api.py         # REST API explorer (read-only)
    ├── 05_elasticsearch_reader.py  # Query Cribl output
    └── 06_pipeline_builder.py  # Create pipeline via API
```
