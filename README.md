# Phantasy Star IV Auto-Tracker

An auto-tracker for the **Phantasy Star IV "Profound Distortion" randomizer**, for **BizHawk** or **RetroArch**. It reads your game as you play and
lights up a dashboard for you, so you can focus on the run while it handles the bookkeeping.

**[⬇ Download the latest release](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker/releases/latest)** ·
**[Open the dashboard](https://commodorecanadia64.github.io/PSIV-Auto-tracker/)**

## How it works

| Part | What it does |
|---|---|
| The app (`PSIV-Auto-Tracker.exe` on Windows, `start_linux.sh` on Linux) | opens the tracker in its own window, with the relay built in: it reads your game and updates the dashboard live. The same app works for both emulators |
| `tracker.lua` | **BizHawk only:** runs in BizHawk and hands the game's memory to the app (through a small file in the temp folder, written only when the game changes) |
| The dashboard | your items, rings and dungeons, with an OLED-friendly high-contrast HUD: in the app's window, or in a browser at http://127.0.0.1:8080/ or [on the web](https://commodorecanadia64.github.io/PSIV-Auto-tracker/) |

With **RetroArch**, no Lua is needed: the app asks RetroArch for the game's memory itself.

## Requirements

- **BizHawk 2.11** with the **Gens+** core, or **RetroArch** with the **Genesis Plus GX** core
- Windows 10 or 11 (nothing else to install), or Linux with Python 3 (and WebKitGTK for the app window: on
  Arch/CachyOS `sudo pacman -S python-gobject webkit2gtk-4.1`; without it the dashboard opens in your browser)

## Setup

1. From the [latest release](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker/releases/latest), download
   `PSIV-Auto-Tracker-Windows.zip` or `PSIV-Auto-Tracker-Linux.zip`, and unzip it.
2. Start the app from that folder. The tracker opens in its own window:
   - Windows: `PSIV-Auto-Tracker.exe`. It puts `tracker.lua` next to itself.
   - Linux: `./start_linux.sh` (the first run sets itself up). It also adds **PSIV Auto-Tracker** to your app menu,
     so after that you can start it from there.
3. Connect your emulator:
   - **BizHawk:** open the Lua Console and run `tracker.lua`. The app picks it up on its own, whichever starts first.
   - **RetroArch:** use the Genesis Plus GX core and turn on **Settings › Network › Network Commands** (port 55355).
     No Lua needed. More in [RETROARCH.md](RETROARCH.md), including a check that it reads the game right.

Prefer a browser, or a second screen? While the app runs, the dashboard is also at **http://127.0.0.1:8080/**, and
the [website](https://commodorecanadia64.github.io/PSIV-Auto-tracker/) connects to it too.

**Connected?** A green LED at the top left of the dashboard means the app is reading your game.

**Updates:** when a new version is out, the app shows a bar at the top with **Update now**. It downloads and checks
the new version, installs it and restarts; your checkmarks, notes and settings stay.

## How to use it

- **Automatic updates:** items, rings and dungeon flags light up on their own as the game's memory changes.
- **Objectives panel:**
  - **Left-click** a box to type your own notes or goals.
  - **Right-click** it to mark it done: the box dims and the text is struck through.
- **Locations panel:** grouped by planet colour: orange for Motavia, blue for Dezolis, magenta for Rykros and white
  for space.
- **Entrance rando:** use the Locations panel's text fields to note where warps and entrances lead.
- **Maps:** the map buttons cycle through each map at a larger size, or keep them all grouped.
- **Pins:** show how many chests each location has. Hover over one for a quick tooltip.
- **Reset:** the RESET button clears all progress, on the dashboard and in the relay.
- **Rolling seeds:** **🎲 Roll** opens the randomizer. The first time, pick it: the randomizer's `.exe` on Windows; on
  Linux too: if you run it through Steam (Proton) as a non-Steam game, the tracker opens it through Steam; otherwise
  with Wine. **📁 Seed folder** is the folder it writes spoiler logs to: each new spoiler log loads by itself, just like
  Seed Select (seed, flags, objectives, bosses).
- **MD+:** turn on **🎵 MD+** and each new seed's ROM is also patched for MD+ music, as a separate copy named
  `<seed> (MD+).md` next to it (the randomizer's ROM isn't changed). The patch comes with the tracker.
- **Timer hotkeys (Stream Deck, pedals, macro keys):** have the button run a command, so it works even while the
  emulator has focus:
  - start/stop: `curl -s http://127.0.0.1:8080/toggle`
  - reset: `curl -s http://127.0.0.1:8080/reset`

  On Windows with Elgato's Stream Deck software: use **System › Website** with the URL
  `http://127.0.0.1:8080/toggle` (or `/reset`) and tick **GET request in background**. Windows 10 and 11 also have
  `curl` built in, for AutoHotkey or any tool that runs commands.

  With the tracker window focused, F24 or Space starts and stops the timer and F23 resets it. On Linux, F23 is
  usually taken by the system (touchpad off), so use the commands above there.

## Building it yourself

Pushing a version tag builds the Windows app and publishes a release with both zips:

```
git tag v1.4.0
git push origin v1.4.0
```

To run it from source: `pip install -r requirements.txt`, then `python relay.py` (or `run_from_source.bat` on
Windows). `--no-window` skips the app window; `--check` tests RetroArch; `--selftest` tests the relay with a fake game.

## Credits

Created by **CommodoreCanadia64**.
