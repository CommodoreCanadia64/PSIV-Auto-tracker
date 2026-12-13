Auto-tracker for the Phantasy Star IV "Profound Distortion" randomizer, for BizHawk or RetroArch.

## New in v1.2.0

- **One zip per emulator and system.** Pick the one you need below.
- **RetroArch on Windows is now an .exe:** no Python needed.

## Downloads

| | Windows | Linux |
|---|---|---|
| **BizHawk** (2.11, Gens+ core) | `PSIV-Auto-Tracker-BizHawk-Windows.zip` | `PSIV-Auto-Tracker-BizHawk-Linux.zip` |
| **RetroArch** (Genesis Plus GX core) | `PSIV-Auto-Tracker-RetroArch-Windows.zip` | `PSIV-Auto-Tracker-RetroArch-Linux.zip` |

**Dashboard (BizHawk):** https://commodorecanadia64.github.io/PSIV-Auto-tracker/
**Dashboard (RetroArch):** http://127.0.0.1:8080/ once the relay runs

## Getting started (BizHawk)

1. Unzip, then start the relay: `PSIV-Auto-Tracker.exe` (Windows) or `./start_linux.sh` (Linux).
2. In BizHawk, run `tracker.lua` from the same folder in the Lua Console.
3. Open the dashboard. A green LED at the top left means it's connected.

## Getting started (RetroArch)

1. Turn on Network Commands in RetroArch (Settings › Network, port 55355).
2. Unzip, then start the relay: `PSIV-Auto-Tracker-RetroArch.exe` (Windows) or `./start_linux.sh` (Linux).
3. Open http://127.0.0.1:8080/.

Full instructions are in the [README](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker#readme).
