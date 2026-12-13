# Phantasy Star IV Auto-Tracker

An auto-tracker for the **Phantasy Star IV "Profound Distortion" randomizer**, for **BizHawk** or **RetroArch**. It reads your game as you play and
lights up a dashboard for you, so you can focus on the run while it handles the bookkeeping.

**[⬇ Download the latest release](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker/releases/latest)** ·
**[Open the dashboard](https://commodorecanadia64.github.io/PSIV-Auto-tracker/)**

## How it works

| Part | What it does |
|---|---|
| The relay (`PSIV-Auto-Tracker.exe` on Windows, `relay.py` on Linux) | reads your game and streams your progress live to the dashboard. The same relay works for both emulators |
| `tracker.lua` | **BizHawk only:** runs in BizHawk and sends the game's memory to the relay over a WebSocket |
| The dashboard | your items, rings and dungeons, with an OLED-friendly high-contrast HUD: [on the web](https://commodorecanadia64.github.io/PSIV-Auto-tracker/), or served by the relay at http://127.0.0.1:8080/ |

With **RetroArch**, no Lua is needed: the relay asks RetroArch for the game's memory itself.

## Requirements

- **BizHawk 2.11** with the **Gens+** core, or **RetroArch** with the **Genesis Plus GX** core
- Windows, or Linux with Python 3 (the Windows download needs nothing else)

## Setup

1. From the [latest release](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker/releases/latest), download
   `PSIV-Auto-Tracker-Windows.zip` or `PSIV-Auto-Tracker-Linux.zip`, and unzip it.
2. Start the relay from that folder and leave it running while you play:
   - Windows: `PSIV-Auto-Tracker.exe`
   - Linux: `./start_linux.sh` (the first run installs what it needs)
3. Connect your emulator:
   - **BizHawk:** open the Lua Console and run `tracker.lua`. It connects to the relay on its own, and reconnects
     if the relay restarts.
   - **RetroArch:** use the Genesis Plus GX core and turn on **Settings › Network › Network Commands** (port 55355).
     Skip `tracker.lua`. More in [RETROARCH.md](RETROARCH.md), including a `--check` to test the connection.
4. Open the [dashboard](https://commodorecanadia64.github.io/PSIV-Auto-tracker/), or **http://127.0.0.1:8080/** (the
   relay's own copy, handy if your browser won't let the website reach your PC).

**Connected?** A green LED at the top left of the dashboard means the relay is reading your game.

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

## Building it yourself

Pushing a version tag builds the Windows app and publishes a release with both zips:

```
git tag v1.4.0
git push origin v1.4.0
```

To run the relay from source: `pip install -r requirements.txt`, then `python relay.py` (or `run_from_source.bat`
on Windows).

## Credits

Created by **CommodoreCanadia64**.
