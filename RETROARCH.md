# Using the tracker with RetroArch

The same relay works for BizHawk and RetroArch. With RetroArch, no Lua script is needed: the relay asks RetroArch for
the game's memory itself, over RetroArch's network commands, and reads the same addresses as `tracker.lua`. If
`tracker.lua` (BizHawk) is connected, the relay uses that instead.

```
RetroArch (UDP 55355) -> the relay -> your browser (http://127.0.0.1:8080/)
```

## 1. Set up RetroArch

- Use the **Genesis Plus GX** core.
- Turn on **Settings › Network › Network Commands** (port 55355).
  Or, with RetroArch closed, add these lines to `retroarch.cfg`:
  ```
  network_cmd_enable = "true"
  network_cmd_port = "55355"
  ```
  `retroarch.cfg` is in `~/.config/retroarch/` (Linux), `~/.var/app/org.libretro.RetroArch/config/retroarch/`
  (Flatpak), or RetroArch's own folder (Windows).

## 2. Start the relay

- **Windows:** run `PSIV-Auto-Tracker.exe`. Nothing else to install.
- **Linux:** run `./start_linux.sh`. The first run installs what it needs (Python 3).

Then open **http://127.0.0.1:8080/**. The relay can start before or after RetroArch. If RetroArch closes or goes back
to its menu, the relay waits and picks the game up again on its own.

## 3. First-time check

Start RetroArch, load the game and get past the title screen. Then, in the unzipped folder, run:

- Windows (in a Command Prompt): `PSIV-Auto-Tracker.exe --check`
- Linux: `./start_linux.sh --check`

It prints the items it sees in your inventory and the map pointer. If the items look wrong, the byte order guess is
off. On Linux, open `relay.py` and set `SWAP_BYTES = True` (or `False`) near the top, then check again. On Windows,
please open an issue: the setting is built into the .exe.

## Settings (top of `relay.py`, Linux or running from source)

| Setting | Default | Meaning |
|---|---|---|
| `RETROARCH_PORT` | 55355 | must match `network_cmd_port` |
| `POLL_INTERVAL` | 0.1 | seconds between reads |
| `READ_CHUNK` | 512 | bytes per request |
| `SWAP_BYTES` | None | None detects it; True/False forces it |
