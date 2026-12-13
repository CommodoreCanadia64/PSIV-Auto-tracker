Auto-tracker for the Phantasy Star IV "Profound Distortion" randomizer, for BizHawk or RetroArch.

## New in v1.1.0

- **RetroArch version:** no Lua script needed; the relay reads the game through RetroArch's network commands and
  serves its own dashboard at http://127.0.0.1:8080/.

## Downloads

| File | For |
|---|---|
| `PSIV-Auto-Tracker.exe` | Windows: the tray app (relay) |
| `PSIV-Auto-Tracker-Linux.zip` | Linux: the relay as a Python script, with `start_linux.sh` |
| `tracker.lua` | BizHawk 2.11 (Gens+ core): reads the game |
| `PSIV-Auto-Tracker-RetroArch.zip` | RetroArch (Genesis Plus GX core): the relay and its dashboard, for Windows or Linux |

**Dashboard:** https://commodorecanadia64.github.io/PSIV-Auto-tracker/

## Getting started (BizHawk)

1. Put `tracker.lua` in the same folder as the relay, and start the relay (the `.exe`, or `./start_linux.sh`).
2. In BizHawk, run `tracker.lua` from the Lua Console.
3. Open the dashboard. A green LED at the top left means it's connected.

## Getting started (RetroArch)

1. Turn on Network Commands in RetroArch (Settings › Network, port 55355).
2. Unzip `PSIV-Auto-Tracker-RetroArch.zip` and run `start_linux.sh` or `start_windows.bat`.
3. Open http://127.0.0.1:8080/.

Full instructions are in the [README](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker#readme).
