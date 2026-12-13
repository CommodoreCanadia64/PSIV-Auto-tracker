#!/bin/sh
# PSIV Auto-Tracker for RetroArch: sets up what it needs (first run only), then starts the relay.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
    echo "[1/2] Setting up (first run only)..."
    python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt || exit 1
fi
echo "[2/2] Relay running. Open http://127.0.0.1:8080/ and leave this open while playing."
exec .venv/bin/python relay_retroarch.py "$@"
