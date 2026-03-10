#!/usr/bin/env python3
"""
=============================================================================
DEMO 02 - Send Syslog messages to Cribl (TCP)
=============================================================================

WHAT IS SYSLOG?
  Syslog is the classic Unix/Linux logging protocol.  Almost every network
  device, server, and appliance can emit syslog.  Cribl has a built-in
  Syslog source that accepts TCP and UDP.

  RFC-5424 syslog format:
    <PRI>VERSION TIMESTAMP HOSTNAME APP-NAME PROCID MSGID STRUCTURED-DATA MSG

  PRI = (facility * 8) + severity

CRIBL UI STEPS:
  1. Data > Sources > Syslog
  2. Enable the source  (TCP port 9514 should already be open)
  3. Save and commit changes if prompted

HOW TO RUN:
  python 02_syslog_sender.py

  Or from Docker:
  docker compose exec demo python /demo/02_syslog_sender.py
=============================================================================
"""

import socket
import time
import random
from datetime import datetime, timezone

from common import SYSLOG_HOST, SYSLOG_TCP_PORT

# ---------------------------------------------------------------------------
# Syslog constants
# ---------------------------------------------------------------------------

FACILITY = {
    "kern": 0, "user": 1, "mail": 2, "daemon": 3,
    "auth": 4, "syslog": 5, "lpr": 6, "news": 7,
    "local0": 16, "local1": 17, "local2": 18, "local3": 19,
    "local4": 20, "local5": 21, "local6": 22, "local7": 23,
}

SEVERITY = {
    "emerg": 0, "alert": 1, "crit": 2, "err": 3,
    "warning": 4, "notice": 5, "info": 6, "debug": 7,
}

SAMPLE_APPS = ["sshd", "nginx", "kernel", "cron", "sudo", "systemd"]
SAMPLE_MSGS = [
    "Accepted password for user otto from 192.168.1.10 port 54321 ssh2",
    "Failed password for invalid user admin from 45.33.32.156 port 12345 ssh2",
    "GET /index.html 200 1234 - Mozilla/5.0",
    "POST /api/login 401 89 - python-requests/2.31",
    "cron[1234]: (root) CMD (/usr/lib/cron/run-crons)",
    "sudo: otto : TTY=pts/0 ; PWD=/home/otto ; USER=root ; COMMAND=/bin/cat /etc/shadow",
    "kernel: oom-kill event(s) in system; kill process 4321 (java) score 812 or sacrifice child",
    "systemd[1]: Started OpenSSH server daemon.",
    "DHCPREQUEST for 192.168.1.55 from aa:bb:cc:dd:ee:ff",
]


def pri(facility: str, severity: str) -> int:
    """Calculate syslog PRI value."""
    return (FACILITY[facility] * 8) + SEVERITY[severity]


def rfc5424_message(
    facility:  str = "daemon",
    severity:  str = "info",
    hostname:  str = "demo-host",
    app_name:  str = "demo-app",
    proc_id:   str = "-",
    msg_id:    str = "-",
    message:   str = "test message",
) -> str:
    """Build a valid RFC-5424 syslog message string."""
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    pri_val   = pri(facility, severity)
    # VERSION=1, STRUCTURED-DATA="-"
    return f"<{pri_val}>1 {timestamp} {hostname} {app_name} {proc_id} {msg_id} - {message}\n"


def send_tcp_syslog(messages: list[str], host: str, port: int) -> None:
    """Open a TCP connection and send a list of syslog messages."""
    with socket.create_connection((host, port), timeout=5) as sock:
        for msg in messages:
            sock.sendall(msg.encode("utf-8"))
            print(f"  [tcp]  → {msg.strip()[:100]}")
            time.sleep(0.05)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("DEMO 02 - Syslog Sender (TCP)")
    print(f"  Target : {SYSLOG_HOST}:{SYSLOG_TCP_PORT}")
    print("=" * 60)

    severities = ["info", "notice", "warning", "err", "crit"]
    apps       = SAMPLE_APPS

    messages = []

    # 1. INFO messages
    print("\n[1] Building INFO syslog messages...")
    for _ in range(5):
        app = random.choice(apps)
        msg = random.choice(SAMPLE_MSGS)
        messages.append(rfc5424_message(
            facility="daemon", severity="info",
            hostname="demo-host", app_name=app,
            proc_id=str(random.randint(1000, 9999)),
            message=msg,
        ))

    # 2. WARNING and ERROR messages
    print("[2] Building WARNING / ERROR messages...")
    for sev in ["warning", "err", "crit"]:
        messages.append(rfc5424_message(
            facility="auth", severity=sev,
            hostname="demo-host", app_name="sshd",
            proc_id="2222",
            message=f"[{sev.upper()}] Suspicious activity detected from 1.2.3.4",
        ))

    # 3. Kernel message
    messages.append(rfc5424_message(
        facility="kern", severity="warning",
        hostname="demo-host", app_name="kernel",
        proc_id="-",
        message="Possible SYN flooding on port 80. Sending cookies.",
    ))

    print(f"\n[3] Sending {len(messages)} messages via TCP syslog...")
    try:
        send_tcp_syslog(messages, SYSLOG_HOST, SYSLOG_TCP_PORT)
    except ConnectionRefusedError:
        print(f"\n  ERROR: Could not connect to {SYSLOG_HOST}:{SYSLOG_TCP_PORT}")
        print("  Make sure Cribl is running and the Syslog source is enabled.")
        return

    print("\nDone! Check Cribl UI > Data > Sources > Syslog > Live Data")


if __name__ == "__main__":
    main()
