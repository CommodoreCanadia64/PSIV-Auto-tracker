Auto-tracker for the Phantasy Star IV "Profound Distortion" randomizer, for BizHawk or RetroArch.

## New in v3.0.1

### Simpler download
- **The pictures and maps are now inside the tracker page**, so the Linux download has no `images` or `maps` folders.
  On Windows they're inside the `.exe` as before. Nothing looks or works differently.
- Updating on Linux leaves the old `images` and `maps` folders behind. They're unused and safe to delete.

## New in v3.0.0: live maps

### Maps that follow you
- **Every town, house and dungeon floor**, drawn from the game's own data. With **🛰 Auto Maps** on, the map follows
  you from room to room and your party leader's face marks where you're standing.
- **A dot for every chest**, on the spot where it sits: green until you open it, grey after.
- **You on the planets:** the same marker shows your position on Motavia, Dezolis and Rykros.
- **New planet and Space maps**, drawn from the game. The crater at The Edge opens once all 8 objectives are done.
- **Full place names** on All Planets.

### Seeds
- **No spoiler log needed:** the tracker reads the seed, objectives, bosses and shuffled entrances from the ROM.
  **📁 Folder** now points at where the randomizer saves its ROMs.
- **💾 Level fix** (in ⚙ Settings, on by default): Save and Continue show the party leader's level.
- Fixed the logic for swapped entrances.

### Party
- **Gear and stats** for each party member in the Party panel (📊 Stats, off by default: not allowed in races).
- **🎓 Training** (off by default): a warning as a boss fight starts if anyone is too low a level to survive its hardest hit.

### Run log
- **Each run is saved** to **Documents/PSIV Run Logs**. Open **Runs.html** there to see when each key item and place
  came, every boss fight, and time spent in battle.

## New in v2.7.0

### Maps
- **Every pin has a label**, on every seed: the full place name on a single planet, a 4-letter code on All Planets
  (AIED, KADA, PIAT...). Labels find a clear spot near their pin, with a short line back to it when they have to move.
  Pins never move: they stay on the real spots.
- **Retrance:** a door's grey label turns into the teal **→ destination** badge once you've been through it. Doors
  you haven't been through keep their own name and a **?**, so nothing is spoiled.
- **Towns are diamonds, dungeons are circles.** A town's chest count still shows inside its diamond.
- **Motavia's Zelan pin is labelled Machine Center/Zelan** (MACH/ZELA on All Planets).
- **Each map has its world's name** in the bottom-right corner, in the world's colour.
- **The maps grow to fill the panel**, with no empty bands above and below.

### Top bar
- **⚙ Settings** holds Auto Maps, Labels, Stats, MD+ and Background, which frees up the second row.
- **The logo is centred in the free space** of the top bar, and fits at smaller window sizes.
- **The connection indicator is just its light**; hover it to see Connected or Disconnected.
- **Outer Space is now Space** in the map strip.

## New in v2.6.1

### Look
- **The Phantasy Star IV logo** in the top bar, with *Profound Distortion* beside it in the IV's teal chrome.
- **🛰 Auto is now the last tab of the map strip**, right after Outer Space.
- **On/off buttons are grey when off and get a soft teal outline when on** (Auto, Ring Hunt, Wonder, Retrance, MD+,
  Stats), instead of bright red and purple fills.
- **The seed box is always shown and always the same width**, so the buttons beside it never move. The Timer is back
  at the right of the first row, and Stats sits after the seed box.

The *Profound Distortion* lettering uses the New Rocker font (SIL Open Font License, `images/NewRocker-OFL.txt`).

## New in v2.6.0

### Maps follow you
- **🛰 Auto Maps** (on by default): the map switches to the world you're on: Motavia, Dezolis, Rykros or space,
  read from the game's own map number (overworld, towns, dungeons, spaceports).
- **A new item that opens places shows all four maps for 30 seconds** (Hydrofoil, Icedigger, Plate Key, Sapphire,
  Alshline...; in Ring Hunt Mode the rings too), with a countdown on the button, then back to your world.
- Picking a map by hand turns Auto Maps off; the button turns it back on.

### Races
- **📊 Stats on/off:** the Party panel (HP/TP, ailments, run stats) is **hidden by default**, since it isn't allowed
  in races. Turn it on for casual runs and streams; the choice is remembered.
- **No boss names in pin tooltips.** They came from the spoiler log. The tracker still uses them to link objectives
  such as "Weapon Boss" to the right place.

### Seeds
- **Wonder seeds turn on Wonder Mode by themselves** (a flag string starting with `W`): objectives show
  `????????????` until they're done, then their name. Any other seed turns it off.

### Layout
- **The top bar is organised into labelled groups on two rows:** Map and Modes, then Seed, Timer, Background and
  RESET TRACKER. The map tabs sit together as one strip.

### Fixes
- **An objective you tick by hand stays ticked.** One linked to a boss was unticked again on the tracker's next
  update.

## New in v2.5.0

### Party panel
- **Status ailments on the party:** a poisoned member's name turns yellow, paralysed is blue with ⚡, asleep is light
  blue with *zzz*. A knocked-out member's name is red and struck through, the rest of the row dimmed.
- **The Party panel is always there**, blank until the tracker reads a running game (it used to appear only then).
- **Conveyor belts no longer grey out the party.** The game marks whoever a belt is carrying with the same bit as
  "dead", HP untouched; a member now counts as down only when their HP is 0 too.
- **PD3 Cancels:** the run stats count each time Profound Darkness's last form casts Canceling.
  **Reload `tracker.lua` in BizHawk** for this one (RetroArch needs nothing).

### Seeds
- **Ring hunt seeds turn on Ring Hunt Mode by themselves** (a spoiler log whose Objectives list is empty), and any
  other seed turns it off. It also stays on after RESET or reopening the tracker.
- **A new seed starts with no places visited.** The app remembered every place you'd been while it ran, so the last
  seed's visits showed through on the next one's shuffled entrances (a pin revealed before you'd been there).
  Loading a seed and RESET now clear them.

### Retrance (shuffled entrances)
- **A pin is green only if you can do the checks behind it.** Once you've been through a shuffled entrance, its pin
  needs that entrance's own items plus whatever the place behind it needs inside: Esper Mansion behind Tonoe's door
  stays red without the Frademantl, Plate System without the Plate Key, Birth Valley without the Alshline, Vahal
  Fort without the Vahal Key. The Eclipse Torch (Garuberk) and the Sapphire (Tonoe) are needed only at their own
  door. Entrances you haven't been through yet (**?**) still only say whether you can reach the door, so nothing is
  spoiled.

### Fixes
- Long item names (Amber-Eye, Eclipse Torch, Psycho Wand...) shrink to fit their tile instead of being cut off.

## Also new since v2.0.0 (from the v2.1.0 betas)

### Beta9 (for streams)
- **Party panel**, at the top of the right-hand column: each member's name, level, HP and TP bars, read from the
  game. HP under 30% turns orange; a knocked-out member is greyed out and struck through. It appears once the tracker
  reads a running game, never from the spoiler log; RESET hides it again.
- **Run stats** under the party: battles fought, wipes (the whole party down in a battle) and resets (back to the
  title screen). They start from zero when a new game starts the timer, and survive closing the app.
- **"You are here":** a pulsing white ring on the pin you're standing at, read from the game's map number. On a
  shuffled seed it rings the entrance you came in through; in Nurvus it rings the Zio's Fort pin.
- Item icons and objective text are a little smaller so the column fits the default window.
- **Update `tracker.lua` in BizHawk** again (reload it in the Lua Console): it now also sends the party and the game's
  mode. An older one still works, without these.

### Beta8
- **The Locations panel is gone; badges on the map instead.** In Retrance Mode a badge beside each pin says where
  that entrance really leads, once you've been there. Badges never cover each other or other pins: in crowded spots
  (west Motavia) they move out, with a short line back to their pin. Right-click a pin in Retrance Mode to type where
  it leads yourself (seeds without a spoiler log).
- **Bigger maps.** Items and Objectives moved to a column on the right; the maps fill the rest and grow with the
  window. Drag the column's left edge to resize it.
- **Zio's Fort and Nurvus are one pin**, split in two: Zio's Fort on one half, Nurvus (`N5`) on the other, each with
  its own chest count, colour (Nurvus needs the Psycho Wand) and click. On a shuffled seed it moves with Zio's Fort.
- **Shuffled entrances reveal the moment you step inside**, not when you open a chest: the tracker now reads the
  game's own map number, so every town, house and dungeon floor is known. http://127.0.0.1:8080/status shows the
  place you're in and every place you've visited.
- **The timer stops on the frame the final boss dies** (as its death animation starts, the official timing).
  `tracker.lua` now watches that fight every frame instead of every 6th, and RetroArch is checked about 60 times a
  second during it. Beta7 could miss the kill and keep running.
- **Update `tracker.lua` in BizHawk:** the app writes the new one next to itself; reload it in the Lua Console once.
  An older `tracker.lua` still works, without the new map and timer reading.

- **Timer starts and stops itself.** Starting a new game resets and starts the timer (loading a save doesn't); it
  stops the moment the final boss drops to 0 HP, overkill included.
- **Reshel and Weapon Plant are checked off when their boss dies**, not as soon as the fight starts. Works with
  randomized bosses.
- **Shuffled entrances (re-entrance seeds).** Load a seed whose spoiler log has Location Swaps and Retrance Mode turns
  on by itself. Each pin is an entrance on the world map: it shows **?** until you've been where it leads, then that
  place's chests, boss and visit. If the Meese entrance leads into Ryuon, walking into Ryuon greys Meese's pin, and a
  pin's tooltip and badge say where it leads once you know. A place counts as found when you stand in it (the 10 re-entrance
  towns) or its first chest, boss or event registers. Zema is the Birth Valley pin, Tyler the Tyler/Hangar pin.
- **Entrances that lead to themselves show ? too**, so a number doesn't give away that one isn't swapped.
- **Re-entrance pins centre their number** (the `?` sat to the left).
- **The tracker follows your save.** Load an older save and everything that save hasn't done unchecks again: chests,
  dungeons, bosses and the objectives they tick. Load the later save and it all comes back. Closing the emulator or
  sitting at the title screen keeps what was shown. Re-entrance towns are the exception: they're checked when you
  walk in and stay checked until RESET (re-entrance mode turns on every Ryuka point from the start, so the save
  can't say where you've been).
- **A save past Reshel or Weapon Plant counts their boss as beaten** as soon as it loads (beta4 could miss it, so
  Reshel showed unbeaten). Objectives ticked by older versions now untick when the save says so (beta4 kept a stale
  Weapon Plant tick). http://127.0.0.1:8080/bosses shows what the tracker reads for both bosses.
- **Weapon Plant pin has two parts.** Beating its boss checks off the objective and greys the inside of the pin,
  leaving a green ring; grabbing the key item chest greys the whole pin. The number counts the chests left either
  way (the key item chest is one of the 4; it used to count as the boss).
- **Re-entrance towns grey out again when you visit them** (beta1 and beta2 stopped seeing visits: the battle
  numbers they added kept the tracker from settling in towns).
- **RESET keeps the seed.** It clears your progress, and the seed's objectives come back, still tracked.
- **Seed Select works in the app window**: it opens the app's own file dialog, in your seed folder.
- **Reshel and Weapon Plant checkmarks** saved by v2.0.0 when their fight started are cleared once.
- **Betas show up as updates**, marked **⚠ Beta build** in the update bar. From v2.0.0, download this one by hand
  once; after that new versions are offered in the app.
- **Update `tracker.lua` in BizHawk** (the app puts the new one next to itself): it now also sends the battle's
  enemy. RetroArch needs nothing.

## New in v2.0.0

### A real app
- **One app, its own window.** `PSIV-Auto-Tracker.exe` (Windows) or `start_linux.sh` (Linux) opens the tracker in
  its own window, with the relay built in. No separate relay, no browser needed.
- **One app for both emulators.** Two downloads instead of four: one for Windows, one for Linux, each working with
  BizHawk and RetroArch.
- **Linux app menu.** The first run adds **PSIV Auto-Tracker** to your app menu, with its icon.
- **Remembers its window.** Size and position are kept between runs; your checkmarks, notes and settings too.
- **Version shown** in the bottom-right corner of the top menu.

### Updates itself
- When a new version is out, a bar at the top offers **Update now**: it downloads the new version, checks it
  against the release's checksums, installs it and restarts. Checkmarks, notes and settings are kept.

### Seeds
- **🎲 Roll** opens the randomizer from the tracker: its `.exe` on Windows; on Linux through Steam (Proton) if it's
  a non-Steam game there, otherwise Wine.
- **📁 Seed folder:** each new spoiler log the randomizer writes there loads by itself: seed, flags, objectives and
  bosses, just like Seed Select.
- **🎵 MD+:** each new seed's ROM is also patched for MD+ music, as a separate `(MD+)` copy, ready to play. The
  patch comes with the tracker; the randomizer's ROM isn't changed.

### BizHawk
- **Much lighter script.** `tracker.lua` writes only when something in the game changes (plus once a second),
  about 60 times less than before, through a small file in the system's temp folder. It no longer matters which
  folder the script is in, or whether the app or BizHawk starts first.
- **Works on BizHawk 2.11 for Linux**, which has no WebSocket support, and no BizHawk launch options are needed.

### RetroArch
- No Lua needed: the app reads the game's memory over RetroArch's Network Commands.
- **Memory check** at http://127.0.0.1:8080/check shows whether it reads your game right.

### Timer
- **Hotkeys from anywhere** (Stream Deck, pedals, macro keys): `curl -s http://127.0.0.1:8080/toggle` starts and
  stops the timer, `/reset` resets it. They work instantly, even when no game is running.
- On Windows, Stream Deck's **System › Website** action does the same, with no command line.

### Fixes
- Closing the tracker window no longer freezes it (Linux).
- The dashboard updates instantly everywhere: the app window, http://127.0.0.1:8080/ and the website.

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
