# Phantasy Star IV Auto-Tracker

An auto-tracker for the **Phantasy Star IV "Profound Distortion" randomizer**, for **BizHawk** or **RetroArch**. It reads your game as you play and
lights up a dashboard for you, so you can focus on the run while it handles the bookkeeping.

**[⬇ Download the latest release](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker/releases/latest)** ·
**[Open the dashboard](https://commodorecanadia64.github.io/PSIV-Auto-tracker/)**

## How it works

It has three parts:

| Part | What it does |
|---|---|
| `tracker.lua` | runs inside BizHawk and reads the game's memory |
| The relay (`PSIV-Auto-Tracker.exe` on Windows, a Python script on Linux) | sits in the system tray and passes that data on |
| [The dashboard](https://commodorecanadia64.github.io/PSIV-Auto-tracker/) | a web page showing your items, rings and dungeons, with an OLED-friendly high-contrast HUD |

## Requirements

- **BizHawk 2.11** with the **Gens+** core, or **RetroArch** with the **Genesis Plus GX** core
- Windows, or Linux with Python 3

## Setup

### Windows
1. From the [latest release](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker/releases/latest), download
   `PSIV-Auto-Tracker.exe` and `tracker.lua`, and put them **in the same folder**.
2. Start `PSIV-Auto-Tracker.exe`. It runs in the system tray.
3. In BizHawk, open the Lua Console and run `tracker.lua`.
4. Open the [dashboard](https://commodorecanadia64.github.io/PSIV-Auto-tracker/).

### Linux
1. Download `PSIV-Auto-Tracker-Linux.zip` from the
   [latest release](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker/releases/latest) and unzip it.
2. Run `./start_linux.sh` in that folder. The first run installs what it needs.
3. In BizHawk, open the Lua Console and run `tracker.lua` from the same folder.
4. Open the [dashboard](https://commodorecanadia64.github.io/PSIV-Auto-tracker/).

### RetroArch
1. Download `PSIV-Auto-Tracker-RetroArch.zip` from the
   [latest release](https://github.com/CommodoreCanadia64/PSIV-Auto-tracker/releases/latest) and unzip it.
2. In RetroArch, turn on **Settings › Network › Network Commands** (port 55355) and use the Genesis Plus GX core.
3. Start the relay: `./start_linux.sh` on Linux, or `start_windows.bat` on Windows. No Lua script is needed.
4. Open **http://127.0.0.1:8080/**. The relay serves its own copy of the dashboard.

More in [retroarch/README.md](retroarch/README.md), including a `--check` to test the connection.

**Connected?** A green LED at the top left of the dashboard means it's talking to the relay.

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

Pushing a version tag builds the Windows app and publishes a release with the downloads:

```
git tag v1.1.0
git push origin v1.1.0
```

To run the relay from source: `pip install -r requirements.txt`, then `python relay_sniffer.py`.

## Credits

Created by **CommodoreCanadia64**.
