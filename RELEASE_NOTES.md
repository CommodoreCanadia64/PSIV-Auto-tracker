Auto-tracker for the Phantasy Star IV "Profound Distortion" randomizer, for BizHawk or RetroArch.

## New in v1.3.0

- **A real app.** `PSIV-Auto-Tracker.exe` opens the tracker in its own window, with the relay built in. Just start
  it, then run `tracker.lua` in BizHawk, or turn on Network Commands in RetroArch (no Lua needed). On Linux,
  `start_linux.sh` does the same.
- **One app for both emulators.** Two downloads instead of four: one for Windows, one for Linux.
- **Much lighter BizHawk script.** `tracker.lua` now writes only when something in the game changes (plus once a
  second), instead of every frame: about 60 times less writing. It shares the game through the system's temp folder,
  so it no longer matters which folder the script is in.
- **Live dashboard everywhere.** The app window, http://127.0.0.1:8080/ and the website all update instantly over
  the WebSocket. Your checkmarks and notes are kept between runs.

- **Roll a seed from the tracker.** **🎲 Roll** opens the randomizer (an `.exe`, or a Steam shortcut on Linux), and
  with a **📁 Seed folder** set, each new spoiler log loads by itself: seed, flags, objectives and bosses.
- **MD+ patching.** With **🎵 MD+** on, each new seed is patched for MD+ by itself: a separate `(MD+)` copy of the
  ROM, ready to play.
- **Updates itself.** When a new version is out, the tracker shows a bar with **Update now**: it downloads the new
  version, checks it, installs it and restarts. Your checkmarks, notes and settings are kept.

**Updating from v1.2.0 or older:** download this version by hand one last time, and use its `tracker.lua`. From
now on the app offers updates by itself.

## Downloads

| File | For |
|---|---|
| `PSIV-Auto-Tracker-Windows.zip` | Windows 10/11: `PSIV-Auto-Tracker.exe` (nothing else to install) and `tracker.lua` |
| `PSIV-Auto-Tracker-Linux.zip` | Linux: `start_linux.sh` (needs Python 3; WebKitGTK for the app window), `tracker.lua` |

## Getting started

1. Unzip, then start the app: `PSIV-Auto-Tracker.exe` (Windows) or `./start_linux.sh` (Linux).
2. **BizHawk** (2.11, Gens+ core): run `tracker.lua` in the Lua Console.
   **RetroArch** (Genesis Plus GX core): turn on Settings › Network › Network Commands (port 55355). No Lua needed.
3. Play. A green LED at the top left of the tracker means it's reading your game.

Full instructions are in the [README](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker#readme).
