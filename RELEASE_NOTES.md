Auto-tracker for the Phantasy Star IV "Profound Distortion" randomizer, for BizHawk or RetroArch.

## New in v1.3.0

- **One relay for both emulators.** Start it, then either run `tracker.lua` in BizHawk or turn on Network Commands in
  RetroArch (no Lua needed). Two downloads instead of four: one for Windows, one for Linux.
- **BizHawk uses a WebSocket now.** `tracker.lua` sends the game straight to the relay, 10 times a second, instead
  of rewriting `data.txt` every frame. It reconnects on its own.
- **Live dashboard everywhere.** The website and the relay's own copy (http://127.0.0.1:8080/) update instantly
  over the WebSocket. Each download includes the dashboard, images and maps.

**Updating:** replace both `tracker.lua` and the relay; the old ones don't work with the new.

## Downloads

| File | For |
|---|---|
| `PSIV-Auto-Tracker-Windows.zip` | Windows: `PSIV-Auto-Tracker.exe` (nothing else to install), `tracker.lua`, the dashboard |
| `PSIV-Auto-Tracker-Linux.zip` | Linux: `relay.py` with `start_linux.sh` (needs Python 3), `tracker.lua`, the dashboard |

## Getting started

1. Unzip, then start the relay: `PSIV-Auto-Tracker.exe` (Windows) or `./start_linux.sh` (Linux).
2. **BizHawk** (2.11, Gens+ core): run `tracker.lua` in the Lua Console.
   **RetroArch** (Genesis Plus GX core): turn on Settings › Network › Network Commands (port 55355). No Lua needed.
3. Open https://commodorecanadia64.github.io/PSIV-Auto-tracker/ or http://127.0.0.1:8080/. A green LED means
   it's reading your game.

Full instructions are in the [README](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker#readme).
