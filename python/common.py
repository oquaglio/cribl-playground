"""
common.py - Shared helpers for all demo scripts.

Reads connection settings from environment variables so the same
scripts work both inside Docker (env set by docker-compose) and
locally on your laptop (set the env vars manually or via .env).
"""

import os

# --- Cribl Stream connection -------------------------------------------------
CRIBL_URL       = os.getenv("CRIBL_URL",       "http://localhost:9000")
CRIBL_HEC_URL   = os.getenv("CRIBL_HEC_URL",   "http://localhost:8088")
CRIBL_HEC_TOKEN = os.getenv("CRIBL_HEC_TOKEN", "criblmaster")
CRIBL_USER      = os.getenv("CRIBL_USER",      "admin")
CRIBL_PASS      = os.getenv("CRIBL_PASS",      "Admin1234!")

# --- Syslog -----------------------------------------------------------------
SYSLOG_HOST     = os.getenv("SYSLOG_HOST",     "localhost")
SYSLOG_TCP_PORT = int(os.getenv("SYSLOG_TCP_PORT", "9514"))

# --- Elasticsearch ----------------------------------------------------------
ES_URL          = os.getenv("ES_URL",          "http://localhost:9200")
