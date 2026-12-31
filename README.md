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

**Connected?** A green light at the top left of the dashboard means the app is reading your game (hover it to see
Connected or Disconnected).

4. Optional, to roll seeds from the tracker (see [Seeds](#seeds) below): click **🎲 Roll** and pick the
   randomizer, click **📁 Folder** and pick where it saves seed ROMs, and turn on **🎵 MD+** in **⚙ Settings** if you
   play with MD+.

## Updates

When a new version is out, the app shows a bar at the top: **Update now** downloads the new version, checks it
against the release's checksums, installs it and restarts. **Later** hides the bar until next time, and **what's
new** opens the release notes. Your checkmarks, notes and settings stay. The version you have is shown in the
bottom-right corner of the top menu.

Test versions (betas) are offered too: the bar says **⚠ Beta build** for those, and you can skip them with **Later**.

After an update, if you use BizHawk, reload `tracker.lua` in the Lua Console.

Coming from v2.0.0 or older? Download the latest release (or beta) by hand once; from then on the app offers
every new version, betas included.

## Seeds

The tracker can start the randomizer for you and load each new seed by itself.

- **🎲 Roll** opens the randomizer. The first time, it asks you to pick it:
  - **Windows:** the randomizer's `.exe`.
  - **Linux:** the randomizer's `.exe` too. If you run it through Steam (Proton) as a non-Steam game, the tracker
    opens it through Steam, the same as your library does; otherwise it uses Wine. A Steam desktop shortcut
    (`.desktop`) works as well.

  It's remembered from then on (if the file moves, Roll asks again). Roll starts the randomizer from its own
  folder, like double-clicking it, so it finds its files (its database and so on) as usual. The tracker never
  writes into the randomizer's folder.
- **📁 Folder:** pick the folder the randomizer saves its seed ROMs to. Each new ROM that appears there loads by
  itself: seed, objectives, bosses and shuffled entrances, read from the ROM. Click it again to change it.
- **💾 Level fix** (in **⚙ Settings**, on by default): each new seed's ROM is patched so Save and Continue show the
  party leader's level.
- **🎵 MD+** (in **⚙ Settings**): click to turn on or off. With it on, each new seed's ROM is also patched for MD+ music, as a separate
  copy next to it, named `<seed> (MD+).md`: play that one. The randomizer's own ROM isn't changed. The patch comes
  with the tracker. A ROM that already has MD+ is skipped, and one that isn't a Mega Drive ROM is left alone, with a
  note saying why.
- **📄 Select** loads a seed ROM by hand. No spoiler log is needed.

## How to use it

- **Automatic updates:** items, rings and dungeon flags light up on their own as the game's memory changes.
- **Objectives panel:**
  - **Left-click** a box to type your own notes or goals.
  - **Right-click** it to mark it done: the box dims and the text is struck through.
- **Layout:** the maps fill the window and grow with it; Items and Objectives sit in a column on the right. Drag the
  column's left edge to make it wider or narrower (it's remembered).
- **Maps:** the map buttons show one map at a larger size, or All Planets for all four. Each map has its world's
  name in its bottom-right corner.
- **⚙ Settings:** Auto Maps, Labels, Stats, MD+ and Background. Each on/off choice is remembered.
- **🛰 Auto Maps** (in ⚙ Settings, on by default): the map follows the world you're on (Motavia, Dezolis, Rykros or
  space). Getting an item that opens places (Hydrofoil, Plate Key, Sapphire...) shows all four maps for 30 seconds,
  counted down on the button. Picking a map by hand turns Auto Maps off; turn it back on in ⚙ Settings.
- **Modes:** Ring Hunt, Wonder (objectives hidden until done) and Retrance turn on by themselves for the seed you
  load; the buttons still toggle them.
- **Live maps** (with 🛰 Auto Maps on): inside a town, house or dungeon the floor you're on fills the map, with your
  party leader's face where you're standing and a dot on each chest (green, grey once opened). On the planets the same
  face marks your position.
- **Pins:** show how many chests each location has. **Towns are diamonds, dungeons are circles.** Hover over one
  for a quick tooltip. Pins sit on the real spots on the map and never move.
- **🏷 Labels** (in ⚙ Settings, on by default): every pin has its name beside it: the full name on a single planet,
  a 4-letter code on All Planets (AIED, KADA, PIAT...). Motavia's Zelan pin is the Machine Center (MACH/ZELA).
- **Party and run stats** (for streams): the top of the right-hand column shows your party from the game (name,
  level, HP and TP bars; greyed when knocked out) and the run's battles, wipes and resets. It appears once a game is
  running, not when a seed loads. **Off by default** (not allowed in races): turn it on with **📊 Stats** in ⚙ Settings.
- **"You are here":** a pulsing white ring marks the pin you're standing at (on a shuffled seed, the entrance you
  came in through).
- **Zio's Fort and Nurvus share one pin**, split in two: the left half is Zio's Fort, the right half (`N5`) is Nurvus,
  which you reach from inside Zio's Fort. Each half has its own chest count, its own colour (Nurvus stays red until you
  have the Psycho Wand) and its own click.
- **Retrance badges:** in Retrance Mode, once you've been through an entrance its grey label turns into a teal
  **→ destination** badge saying where it really leads. Until then it keeps its own name and a **?**. Labels and
  badges never cover each other or other pins: in crowded spots they move out, with a short line back to their pin. With no
  seed loaded, right-click a pin in Retrance Mode to type where it leads.
- **Reset:** the RESET button clears all progress, on the dashboard and in the relay. The loaded seed stays, and its
  objectives come back, still tracked.
- **Rolling seeds:** **🎲 Roll** opens the randomizer. The first time, pick it: the randomizer's `.exe` on Windows; on
  Linux too: if you run it through Steam (Proton) as a non-Steam game, the tracker opens it through Steam; otherwise
  with Wine. **📁 Folder** is the folder it writes seed ROMs to: each new one loads by itself, just like 📄 Select.
- **MD+:** turn on **🎵 MD+** in ⚙ Settings and each new seed's ROM is also patched for MD+ music, as a separate copy named
  `<seed> (MD+).md` next to it (the randomizer's ROM isn't changed). The patch comes with the tracker.
- **Timer starts and stops itself:** starting a new game resets and starts the timer (loading a save doesn't), and
  it stops the moment the final boss drops to 0 HP, as its death animation starts (the official timing). BizHawk's
  `tracker.lua` watches that fight every frame; with RetroArch the app checks it about 60 times a second. You can still
  start, stop and reset it by hand.
- **Bosses count when they die:** Reshel and Weapon Plant are checked off when their boss falls, not when the fight
  starts. Bosses are randomized, so it goes by the fight, not by which enemy shows up.
- **Follows your save:** the tracker shows what the loaded save has done. Load an older save and what it hasn't
  done unchecks; load a later one and it comes back (a save past Reshel or Weapon Plant counts their boss beaten
  as it loads). Disconnected or at the title screen, the last state stays. Pins and objectives you
  ticked by hand stay ticked. Re-entrance towns are checked when you walk in and stay checked until RESET.
- **Shuffled entrances:** with a re-entrance seed loaded (one with shuffled entrances), Retrance Mode turns on
  by itself and every pin stands for the entrance at that spot: **?** until you've been where it leads, then that
  place's progress and a badge with its name. A place counts as found the moment you step inside it (any of its
  maps: town, houses, dungeon floors), read from the game's own map number.
- **Weapon Plant's two-part pin:** its boss and its key item chest are tracked apart. Boss beaten: the inside of the
  pin goes grey with a green ring left around it. Key item chest grabbed: the whole pin goes grey. The number in the
  middle counts the chests left.
- **Timer hotkeys (Stream Deck, pedals, macro keys):** have the button run a command, so it works even while the
  emulator has focus:
  - start/stop: `curl -s http://127.0.0.1:8080/toggle`
  - reset: `curl -s http://127.0.0.1:8080/reset`

  On Windows with Elgato's Stream Deck software: use **System › Website** with the URL
  `http://127.0.0.1:8080/toggle` (or `/reset`) and tick **GET request in background**. Windows 10 and 11 also have
  `curl` built in, for AutoHotkey or any tool that runs commands.

  With the tracker window focused, F24 or Space starts and stops the timer and F23 resets it. On Linux, F23 is
  usually taken by the system (touchpad off), so use the commands above there.

## Where it keeps things

Settings (randomizer, seed folder, MD+), the window's size and position, the dashboard's saved data and a log
(`relay.log`, handy if something goes wrong) are in:

- Windows: `%APPDATA%\PSIV-Auto-Tracker`
- Linux: `~/.local/share/PSIV-Auto-Tracker`

## Troubleshooting

- **"Port 8080 is already in use":** the tracker is probably already running, maybe an older version. Close it and
  start again.
- **No green LED with RetroArch:** check that Network Commands is on (port 55355) and the core is Genesis Plus GX,
  then open http://127.0.0.1:8080/check while the game runs.
- **No green LED with BizHawk:** check that `tracker.lua` is running in the Lua Console. It prints
  "PSIV tracker: running".
- **The app window doesn't open on Linux:** install WebKitGTK (`sudo pacman -S python-gobject webkit2gtk-4.1` on
  Arch/CachyOS). Without it the dashboard opens in your browser.

## Uninstalling

Delete the folder you unzipped, and the folder under [Where it keeps things](#where-it-keeps-things). On Linux, also
delete `~/.local/share/applications/psiv-auto-tracker.desktop` to remove the app menu entry.

## Building it yourself

Pushing a version tag builds the Windows app and publishes a release with both zips and their checksums
(`SHA256SUMS.txt`, which the updater checks). A tag with a dash (`v2.1.0-beta1`) is published as a pre-release,
offered only to people already on a beta:

```
git tag v2.1.0
git push origin v2.1.0
```

To run it from source: `pip install -r requirements.txt`, then `python relay.py` (or `run_from_source.bat` on
Windows). `--no-window` skips the app window; `--check` tests RetroArch; `--selftest` tests the relay with a fake game.

## Credits

Created by **CommodoreCanadia64**.
