#!/bin/sh
# PSIV Auto-Tracker relay for Linux: installs what it needs (once) in a local venv, then starts it.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
    echo "[1/2] Setting up (first run only)..."
    python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt || exit 1
fi
echo "[2/2] Relay running on http://localhost:8080 - leave this open while playing."
exec .venv/bin/python relay_sniffer.py
