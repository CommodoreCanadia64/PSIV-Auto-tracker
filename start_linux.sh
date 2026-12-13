#!/bin/sh
# PSIV Auto-Tracker for Linux (BizHawk or RetroArch): sets itself up on the first run, then opens the tracker.
# The app window uses the system's WebKitGTK; without it the dashboard opens in your browser instead.
#   Arch / CachyOS:   sudo pacman -S python-gobject webkit2gtk-4.1
#   Debian / Ubuntu:  sudo apt install python3-gi gir1.2-webkit2-4.1
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
    echo "Setting up (first run only)..."
    python3 -m venv --system-site-packages .venv && .venv/bin/pip install -q -r requirements.txt || exit 1
fi
if ! .venv/bin/python -c "import gi; gi.require_version('WebKit2', '4.1')" 2>/dev/null; then
    echo "No app window support (WebKitGTK); the dashboard will open in your browser."
    echo "For the app window: sudo pacman -S python-gobject webkit2gtk-4.1  (Arch/CachyOS)"
fi
exec .venv/bin/python relay.py "$@"
