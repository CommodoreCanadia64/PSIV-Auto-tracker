"""
PSIV Auto-Tracker :: relay, for BizHawk or RetroArch
  BizHawk:   tracker.lua -> WebSocket (ws://127.0.0.1:8765) -> this relay
  RetroArch: this relay reads the RAM itself over RetroArch's network commands (UDP 55355)
  Either way: this relay -> WebSocket -> the dashboard (served at http://127.0.0.1:8080/ too).
  Both send the same comma-separated sample line; tracker.lua wins while it's connected.
  Flask REST is kept for hotkey latches.

  Run with --check to print what it reads from RetroArch, to confirm the RAM looks right.
"""

import argparse
import asyncio
import json
import os
import socket
import sys
import threading
import time

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

try:                                              # websockets >= 13
    from websockets.asyncio.server import serve as ws_serve
except ImportError:                               # websockets <= 12
    from websockets import serve as ws_serve
from websockets.exceptions import ConnectionClosed

# ------------------------------------------------------------------ config
RETROARCH_HOST = "127.0.0.1"
RETROARCH_PORT = 55355       # network_cmd_port in retroarch.cfg
POLL_INTERVAL  = 0.1         # seconds between reads (Lua sent every 6 frames = 0.1 s)
READ_CHUNK     = 512         # bytes per READ_CORE_MEMORY request
# Some cores hand back Mega Drive RAM with each pair of bytes swapped.
# Leave None to detect it automatically; set True/False to force it.
SWAP_BYTES     = None

WS_HOST, WS_PORT = "127.0.0.1", 8765
LUA_PORT = 8766              # TCP: tracker.lua through BizHawk's comm.socketServer* functions (optional)
import tempfile
SAMPLE_FILE = os.path.join(tempfile.gettempdir(), "psiv_tracker.txt")   # tracker.lua's default: a small file
FILE_FRESH = 3.0             # seconds: tracker.lua writes at least once a second while BizHawk runs
HTTP_HOST, HTTP_PORT = "127.0.0.1", 8080

WARMUP_SECONDS = 3.0    # ignore memory entirely after connect/reset
SETTLE_SECONDS = 0.5    # steady-state debounce after the last change
STABILITY_THRESHOLD = 2.0    # seconds of unchanged memory before trusting flags
DISCONNECT_GRACE    = 20.0   # seconds without a sample before wiping state
RECONNECT_DELAY     = 2.0
MIN_TOKENS          = 154    # 1 world + 101 q_flags + 32 c_flags + 19 items + 1 ptr

# ------------------------------------------------------------- shared state
app = Flask(__name__)
CORS(app, origins=[f"http://{HTTP_HOST}:{HTTP_PORT}", "http://localhost:8080", 
                   "https://commodorecanadia64.github.io"])

data_lock   = threading.Lock()
ws_clients  = set()
ws_loop     = None

remote_toggle_latch = False
remote_reset_latch  = False
auto_start_latch    = False    # a new game began: the dashboard resets and starts its timer
auto_stop_latch     = False    # the final boss fell: the dashboard stops its timer
auto_stop_ago       = 0.0      # ...and takes this many seconds off it (the ending came after the final blow)
last_event_index    = None     # the game's Event_Index, when tracker.lua sends it ($8021 = the ending is running)
final_boss_alive_at = 0.0      # when Profound Darkness was last read standing
run_stopped         = False    # the timer was already stopped for this run (kill or ending)

last_sample_time    = 0.0
last_lua_time       = 0.0     # when tracker.lua last sent a sample (BizHawk)
memory_stable_since = None
last_seen_parts     = []
last_triggered_event = "None"
reset_armed         = True
last_map_pointer    = ""      # the map you're on, as the game reports it (for /status)
last_map_index      = None    # the game's map number (Field_Map_Index), when tracker.lua sends it
last_ending         = None     # was the last reading in the ending? (None: unknown yet)
final_kills         = None     # tracker.lua's count of final boss deaths (None: not sent)
# For streams: where you are, the party, and run stats. Sent to the page beside the game's flags, not as flags.
GAME_MODE_BATTLE    = 0x14     # Game_Mode_Index in a battle (GameMode_Battle)
last_game_mode      = None
current_place       = ""       # the <Place>_Entered flag of the map you're standing in ("" outside / unknown)
current_world       = ""       # motavia, dezolis, rykros or space: the world you're on ("" at the title / unknown)
party_info          = []       # [{id, lv, hp, max, down}] from the game's party slots; [] before a game is read
run_cancels = 0                              # PD3's Canceling casts since the relay started
last_pd3_cancels = None                      # the game's own count (tracker.lua / the RetroArch reader) at the reading before
run_battles = run_wipes = run_resets = 0   # counters since the relay started (the page keeps per-run totals)
wiped_this_battle   = False
last_final_kills    = None     # the count at the reading before
game_read           = False   # flags below were read from a game since the last start/reset (the page mirrors them)
warmup_until        = 0.0

REENTRANCE_MAP_POINTERS = {
    "3EF8": "Nalya_Entered",
    "8624": "Krup_Entered",
    "60C8": "Termi_Entered",
    "1548": "Torinco_Entered",
    "0A60": "Uzo_Entered",
    "793C": "Ryuon_Entered",
    "9A5C": "Raja_Entered",
    "8D9E": "Zosa_Entered",
    "C88E": "Meese_Entered",
    "F6F6": "Jut_Entered"
}

# Where you are, from the game's own map number (Field_Map_Index, 0xFFEC28; IDs from the PSIV disassembly,
# ps4.constants.asm MapID_*). Every map of a place counts: its town, houses and shops, each dungeon floor. Standing in
# one marks the place visited ("<Place>_Entered", kept by the page until RESET), so a shuffled entrance that leads there
# shows what's behind it as soon as you step in, not only once a chest or boss registers. tracker.lua sends it after the
# old map pointer ("PPPP:MMMM"); an older tracker.lua without it still has the 10 towns above.
MAP_INDEX_PLACES = {
    # Motavia
    "Piata_Entered": [(0x10, 0x1C)], "Mile_Entered": [(0x1D, 0x23)], "Zema_Entered": [(0x24, 0x2A)],
    "BirthValley_Entered": [(0x2B, 0x2C)], "Krup_Entered": [(0x39, 0x3F)], "Molcum_Entered": [(0x40, 0x40)],
    "Tonoe_Entered": [(0x41, 0x4A)], "Nalya_Entered": [(0x4B, 0x53)], "Aiedo_Entered": [(0x54, 0x67)],
    "Kadary_Entered": [(0x68, 0x72)], "Monsen_Entered": [(0x73, 0x7A)], "Termi_Entered": [(0x7B, 0x80)],
    "Passageway_Entered": [(0x81, 0x81), (0xDA, 0xDB)], "ZioFort_Entered": [(0x82, 0x8B)],
    "Ladea_Entered": [(0x8C, 0x91)], "Soldiers_Entered": [(0x92, 0x9A)], "ValleyMaze_Entered": [(0x9B, 0xA1), (0xD8, 0xD9)],
    "BioPlant_Entered": [(0xA2, 0xAD)], "Wreckage_Entered": [(0xAE, 0xB6)], "Plate_Entered": [(0xBA, 0xBE)],
    "Vahal_Entered": [(0xC8, 0xCB)], "Nurvus_Entered": [(0xCC, 0xD3), (0xD5, 0xD7)], "Uzo_Entered": [(0xE0, 0xE5)],
    "Torinco_Entered": [(0xE6, 0xEB)], "Rappy_Entered": [(0xED, 0xED)], "Edge_Entered": [(0x100, 0x108)],
    # Dezolis
    "Climate_Entered": [(0xC0, 0xC3)], "WeaponPlant_Entered": [(0xC4, 0xC7)], "Tyler_Entered": [(0x120, 0x125), (0x15F, 0x15F)],
    "Zosa_Entered": [(0x126, 0x12C)], "Meese_Entered": [(0x12D, 0x134)], "Jut_Entered": [(0x136, 0x143)],
    "Ryuon_Entered": [(0x144, 0x14B)], "Raja_Entered": [(0x14C, 0x14C)], "Reshel_Entered": [(0x14D, 0x157)],
    "Myst_Entered": [(0x158, 0x15E)], "Gumbious_Entered": [(0x160, 0x165)], "Esper_Entered": [(0x166, 0x16F)],
    "Garuberk_Entered": [(0x199, 0x1A0)],
    # Rykros
    "Silence_Entered": [(0xF1, 0xF1)], "Strength_Entered": [(0xF2, 0xF6)], "Courage_Entered": [(0xF7, 0xFB)],
    "Anger_Entered": [(0xFC, 0xFE)],
    # Space
    "AirCastle_Entered": [(0x170, 0x179), (0x17B, 0x184)], "AirCastleBasement_Entered": [(0x17A, 0x17A), (0x185, 0x18B)],
    "Zelan_Entered": [(0x18C, 0x18E)], "Kuran_Entered": [(0x18F, 0x198)],
}
MAP_INDEX_TO_PLACE = {i: flag for flag, ranges in MAP_INDEX_PLACES.items() for lo, hi in ranges for i in range(lo, hi + 1)}

# Which world a map is on, for the page's map to follow you: the overworlds (MapID_Motavia 0, _Dezolis 1, _Rykros 2),
# every place above by the planet it's listed under, and the few maps that aren't a tracked place
WORLD_PLACES = {
    "motavia": ["Piata", "Mile", "Zema", "BirthValley", "Krup", "Molcum", "Tonoe", "Nalya", "Aiedo", "Kadary", "Monsen",
                "Termi", "Passageway", "ZioFort", "Ladea", "Soldiers", "ValleyMaze", "BioPlant", "Wreckage", "Plate",
                "Vahal", "Nurvus", "Uzo", "Torinco", "Rappy", "Edge"],
    "dezolis": ["Climate", "WeaponPlant", "Tyler", "Zosa", "Meese", "Jut", "Ryuon", "Raja", "Reshel", "Myst", "Gumbious",
                "Esper", "Garuberk"],
    "rykros":  ["Silence", "Strength", "Courage", "Anger"],
    "space":   ["AirCastle", "AirCastleBasement", "Zelan", "Kuran"],
}
MAP_INDEX_WORLD = {i: w for w, names in WORLD_PLACES.items() for n in names for lo, hi in MAP_INDEX_PLACES[n + "_Entered"]
                   for i in range(lo, hi + 1)}
MAP_INDEX_WORLD.update({0x00: "motavia", 0x01: "dezolis", 0x02: "rykros",
                        0x2D: "motavia", 0xB7: "motavia", 0xB8: "motavia", 0xB9: "motavia",   # Valley Maze (unused), Machine Center
                        0xBF: "motavia", 0xEC: "motavia",                                     # Motavia spaceport, Monsen cave
                        0xD4: "dezolis", 0xF0: "rykros"})                                     # Dezolis spaceport, Le Roof's room


if getattr(sys, "frozen", False):
    APP_DIR  = os.path.dirname(sys.executable)          # where the .exe is (tracker.lua is put here)
    BASE_DIR = getattr(sys, "_MEIPASS", APP_DIR)         # the dashboard, images and maps packed inside it
else:
    APP_DIR = BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Settings and logs: %APPDATA%\PSIV-Auto-Tracker on Windows, ~/.local/share/PSIV-Auto-Tracker on Linux
DATA_DIR = os.path.join(os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share"),
                        "PSIV-Auto-Tracker")
os.makedirs(DATA_DIR, exist_ok=True)

# A windowed .exe has no console: send what would be printed to a log file instead.
if sys.stdout is None or sys.stderr is None:
    _log = open(os.path.join(DATA_DIR, "relay.log"), "w", buffering=1, encoding="utf-8")
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log

game_data = {
    "AeroPrism": False, "Alshline": False, "EclipseTorch": False, "Elsydeon": False,
    "Hydrofoil": False, "Icedigger": False, "Psychowand": False, "Sapphire": False,
    "platekey": False, "vahalkey": False, "machinekey": False, "Frademantl": False,
    "Algo Ring": False, "Mota Ring": False, "Dezo Ring": False, "Palm Ring": False, "Rykr Ring": False,
    "ambereye": False, "ambereye_count": 0,
    "Aiedo_Cleared": False, "Passageway_Cleared": False, "Kadary_Cleared": False,
    "ZiosFort_Cleared": False, "Nurvus_Cleared": False, "Mile_Cleared": False,
    "TheEdge_Cleared": False, "Piata_Cleared": False, "BirthValley_Cleared": False,
    "BioPlant_Cleared": False, "Wreckage_Cleared": False, "VahalFort_Cleared": False,
    "Molcum_Cleared": False, "ValleyMaze_Cleared": False, "Tonoe_Cleared": False,
    "SoldiersIsland_Cleared": False, "Monsen_Cleared": False, "PlateSystem_Cleared": False,
    "LadeaTower_Cleared": False, "RappyCave_Cleared": False, "Zelan_Cleared": False,
    "Hanger_Cleared": False, "MystVale_Cleared": False, "ClimateControl_Cleared": False,
    "Reshel_Cleared": False, "GaruberkTower_Cleared": False, "EsperMansion_Cleared": False,
    "GumbiousTemple_Cleared": False, "WeaponPlant_Cleared": False, "WeaponPlant_Chest_75": False, "Strength_Cleared": False,
    "Silence_Cleared": False, "TowerofCourage_Cleared": False, "TowerofAnger_Cleared": False,
    "Kuran_Cleared": False, "AirCastle_Cleared": False,
    "Nalya_Entered": False, "Krup_Entered": False, "Termi_Entered": False,
    "Torinco_Entered": False, "Uzo_Entered": False, "Raja_Entered": False,
    "Ryuon_Entered": False, "Zosa_Entered": False, "Meese_Entered": False,
    "Jut_Entered": False, "AirCastleBasement_Cleared": False
}


def set_flag(key, new_value):
    """Update game_data; return True if the value actually changed."""
    global last_triggered_event
    if game_data.get(key) != new_value:
        game_data[key] = new_value
        if new_value:
            last_triggered_event = key
        return True
    return False


def perform_reset():
    global memory_stable_since, last_seen_parts, warmup_until, reset_armed, game_read, run_stopped
    run_stopped = False
    game_read = False
    memory_stable_since = None
    last_seen_parts = []
    warmup_until = time.time() + WARMUP_SECONDS
    for key, value in game_data.items():
        game_data[key] = False if isinstance(value, bool) else 0
    print(f"\n[ RESET ] Sniffer wiped. Warmup until {warmup_until:.1f}. Waiting for stability...")
    broadcast_state()


# ------------------------------------------------------------ websocket out
async def _broadcast(message):
    if not ws_clients:
        return
    await asyncio.gather(
        *(client.send(message) for client in list(ws_clients)),
        return_exceptions=True,
    )


EMULATOR_TIMEOUT = 2.0  # Seconds without a RAM update = emulator disconnected

def broadcast_state():
    global remote_toggle_latch, remote_reset_latch, auto_start_latch, auto_stop_latch
    
    # Is a game sending samples (tracker.lua, or RetroArch's RAM)?
    emulator_active = (time.time() - last_sample_time) < EMULATOR_TIMEOUT if last_sample_time > 0 else False
    
    with data_lock:
        payload = dict(game_data)
        payload["Remote_Toggle"] = remote_toggle_latch
        payload["Remote_Reset"]  = remote_reset_latch
        payload["Auto_Start"]    = auto_start_latch
        payload["Auto_Stop"]     = auto_stop_latch
        payload["Auto_Stop_Ago"] = round(auto_stop_ago, 2) if auto_stop_latch else 0
        payload["Here"]          = current_place
        payload["World"]         = current_world
        payload["Party"]         = party_info
        payload["Run_Counts"]    = [run_battles, run_wipes, run_resets, run_cancels]
        payload["Emulator_Connected"] = emulator_active  # <--- Added status flag
        payload["Game_Read"] = game_read                 # the flags are the game's: the page mirrors them
        remote_toggle_latch = False
        auto_start_latch    = False
        auto_stop_latch     = False
        remote_reset_latch  = False
        
    if ws_loop is None:
        return
    asyncio.run_coroutine_threadsafe(_broadcast(json.dumps(payload)), ws_loop)


async def ws_handler(websocket, *_ignored):
    """Both tracker.lua and the browsers connect here. tracker.lua sends sample
    lines ("12,0,0,...,3EF8"); a browser sends JSON commands ({"cmd": "reset"})."""
    global remote_toggle_latch, remote_reset_latch, last_lua_time
    is_game = False
    try:
        with data_lock:
            snapshot = dict(game_data)
        snapshot["Emulator_Connected"] = emulator_is_active()
        ws_clients.add(websocket)
        await websocket.send(json.dumps(snapshot))
        async for message in websocket:
            if isinstance(message, bytes):
                message = message.decode(errors="replace")
            message = message.strip()
            if not message:
                continue
            if not message.startswith("{"):
                if not is_game:
                    # the first sample: this is tracker.lua, not a browser
                    is_game = True
                    ws_clients.discard(websocket)
                    print("\n[ BIZHAWK ] tracker.lua connected")
                last_lua_time = time.time()
                handle_sample(message)
                continue
            try:
                msg = json.loads(message)
            except ValueError:
                continue
            cmd = msg.get("cmd")
            if cmd == "reset":
                remote_reset_latch = True
            elif cmd == "toggle":
                remote_toggle_latch = True
            else:
                continue
            broadcast_state()
    except ConnectionClosed:
        pass
    finally:
        ws_clients.discard(websocket)
        if is_game:
            print("\n[ BIZHAWK ] tracker.lua disconnected")


async def lua_socket_handler(reader, writer):
    """tracker.lua over BizHawk's comm.socketServerSend: a TCP stream of sample lines. BizHawk puts each message's
    length and a space in front ("523 1,0,0,...,3EF8\n"); lines without that prefix work too."""
    global last_lua_time
    print("\n[ BIZHAWK ] tracker.lua connected (socket)")
    buf = b""
    try:
        while True:
            chunk = await reader.read(65536)
            if not chunk:
                break
            buf += chunk
            while buf:
                sp = buf.find(b" ")
                head = buf[:sp] if sp > 0 else b""
                if head.isdigit() and sp <= 8 and b"," not in head:
                    n = int(head)                         # length-prefixed message
                    if len(buf) < sp + 1 + n:
                        break
                    msg, buf = buf[sp + 1:sp + 1 + n], buf[sp + 1 + n:]
                else:
                    nl = buf.find(b"\n")                  # plain newline-ended line
                    if nl < 0:
                        break
                    msg, buf = buf[:nl], buf[nl + 1:]
                line = msg.decode(errors="replace").strip()
                if line:
                    last_lua_time = time.time()
                    handle_sample(line)
            if len(buf) > 1_000_000:
                buf = b""
    except (ConnectionError, OSError):
        pass
    finally:
        writer.close()
        print("\n[ BIZHAWK ] tracker.lua disconnected (socket)")


def run_ws_server():
    global ws_loop

    async def main():
        global ws_loop
        ws_loop = asyncio.get_running_loop()
        lua = await asyncio.start_server(lua_socket_handler, WS_HOST, LUA_PORT)
        async with ws_serve(ws_handler, WS_HOST, WS_PORT,
                            ping_interval=20, ping_timeout=20), lua:
            print(f"[ WS ] Listening on ws://{WS_HOST}:{WS_PORT}; BizHawk socket on {WS_HOST}:{LUA_PORT}")
            await asyncio.Future()

    asyncio.run(main())


# -------------------------------------------------------------- sample path
# ------------------------------------------------------------ boss kills and the timer
# The game sets a boss's event flag when its fight STARTS (losing is a game over, so it needs no other flag), and
# bosses are randomized. So a boss counts as beaten when, after its flag turned on, the enemy in that fight drops
# to 0 HP or below (overkill makes it negative). tracker.lua and the RetroArch reader send the first enemy's ID and
# signed HP and its max HP as the last three numbers before the map pointer. A kill only counts when the ID and max HP
# are the same in both readings, so a battle wiping the last one's leftovers doesn't look like a kill.
FINAL_BOSS_ID = 0x87             # always the same boss in the randomizer; its HP varies, so it isn't checked
# Profound Darkness's three forms (EnemyID_ProfoundDarkness1-3 in the PSIV disassembly); the game writes the current
# form to 0xFF41F7 as it changes.
FINAL_BOSS_FORMS = (0x85, 0x86, 0x87)
# The ending, as a backup for a kill the relay didn't catch (two readings are needed, and the battle can be over before
# the second): once Profound Darkness falls the game runs event $8021 (RunEvent_Ending -> Cutscene_Ending) and leaves
# Event_Index (0xFFECA8) at that until a reset, through the ending and credits. It comes a few seconds after the final
# blow, so the stop is counted back to the last reading of the boss still standing.
ENDING_EVENT = 0x8021
ENDING_LOOKBACK = 60.0           # seconds: a boss reading older than this is no help, stop at the ending itself
KILL_BOSSES = {                  # cleared key: (parts index, mask) of the flag that turns on as the fight starts
    "Reshel_Cleared":      (18, 0x10),
    "WeaponPlant_Cleared": (19, 0x20),
}
NEW_GAME_MAX_BITS = 30           # a new game sets about 20 event-flag bits; any loaded save has far more

boss_state   = {}                # key -> "off" (flag seen off), "armed" (fight on), "beaten"
LOAD_SECONDS = 5.0               # this long after the title screen (no flags), flags turning on are a save loading
last_title   = 0.0               # when the game last had no event flags at all (title screen, reset)
last_flags   = None              # the event flags in the last reading
fresh_enemy  = None              # (id, max hp, time) of the last enemy that showed up at full HP: a battle starting
boss_fight   = {}                # key -> time its fight started (the flag turned on)
last_enemy   = None              # (id, hp, max hp) in the last reading
last_flag_bits = None


def watch_battle(parts):
    """Runs on every sample, before the settle delay, so kills and the start are caught as they happen."""
    global last_enemy, last_flag_bits, auto_start_latch, auto_stop_latch, last_title, last_flags, fresh_enemy
    global auto_stop_ago, final_boss_alive_at, run_stopped, last_ending, last_final_kills
    tell = False

    # New game: the event flags go from empty (title, reset) or a played game to a fresh game's handful
    bits = sum(bin(b).count("1") for b in parts[1:102])
    fresh = 0 < bits <= NEW_GAME_MAX_BITS
    if fresh and last_flag_bits is not None and not (0 < last_flag_bits <= NEW_GAME_MAX_BITS):
        print("\n[ TIMER ] New game: timer started")
        auto_start_latch = True
        run_stopped = False
        last_enemy = None
        boss_state.clear()
        tell = True
    last_flag_bits = bits

    # A save can't be made mid-fight, so a boss flag that turns on as a save loads means that boss is beaten. A load is:
    # just after the title screen, the tracker's first reading, or many flags changing at once (a savestate).
    flags = parts[1:102]
    if bits == 0:
        last_title = time.time()
    jumped = last_flags is None or sum(bin(a ^ b).count("1") for a, b in zip(flags, last_flags)) > 4
    loading = jumped or time.time() - last_title < LOAD_SECONDS
    last_flags = flags

    killed = None
    if len(parts) >= MIN_TOKENS + 2:          # tracker.lua / reader new enough to send the enemy
        enemy = parts[-3], parts[-2] - 65536 if parts[-2] > 32767 else parts[-2], parts[-1]
        if last_enemy is not None:
            (was_id, was_hp, was_max), (enemy_id, hp, max_hp) = last_enemy, enemy
            if enemy_id == was_id and max_hp == was_max > 0 and was_hp > 0 and hp <= 0:
                killed = enemy_id
            elif enemy != last_enemy and max_hp > 0 and hp == max_hp:
                fresh_enemy = (enemy_id, max_hp, time.time())
        last_enemy = enemy
        if enemy[0] in FINAL_BOSS_FORMS and enemy[1] > 0 and enemy[2] > 0:
            final_boss_alive_at = time.time()

    def boss_killed(key):
        """A kill counts for a boss only if that enemy showed up at full HP as its fight began. Battle start zeroes
        the last enemy's HP before the new one is written, which looks like a kill of the old one."""
        if killed is None or fresh_enemy is None:
            return False
        fid, fmax, when = fresh_enemy
        return fid == killed and fmax == last_enemy[2] and when >= boss_fight.get(key, 0) - 3.0

    for key, (index, mask) in KILL_BOSSES.items():
        on = (parts[index] & mask) != 0
        state = boss_state.get(key)
        if not on:
            if state != "off" and state is not None:
                print(f"\n[ BOSS ] {key[:-8]}: flag off (an earlier save, or the fight was lost)")
            boss_state[key] = "off"
        elif state == "beaten":
            pass
        elif state is None or (state == "off" and loading):
            boss_state[key] = "beaten"
            print(f"\n[ BOSS ] {key[:-8]}: beaten in the loaded save")
        elif state == "off":
            boss_state[key] = "armed"
            boss_fight[key] = time.time()
            print(f"\n[ BOSS ] {key[:-8]} fight started")
        elif state == "armed" and boss_killed(key):
            boss_state[key] = "beaten"
            print(f"\n[ BOSS ] {key[:-8]} beaten")

    # tracker.lua saw the final boss fall, on the very frame (its count went up)
    counted = final_kills is not None and last_final_kills is not None and final_kills > last_final_kills
    last_final_kills = final_kills
    if (counted or killed == FINAL_BOSS_ID) and not run_stopped:
        print("\n[ TIMER ] Final boss beaten: timer stopped")
        auto_stop_latch, auto_stop_ago, run_stopped = True, 0.0, True
        tell = True

    # Backup: the ending started (only as it starts: a save or savestate loaded into the ending doesn't count)
    ending = last_event_index == ENDING_EVENT
    if ending and last_ending is False and not run_stopped:
        ago = time.time() - final_boss_alive_at
        auto_stop_ago = ago if ago <= ENDING_LOOKBACK else 0.0
        print(f"\n[ TIMER ] The ending began: timer stopped ({auto_stop_ago:.1f} s back, at the final blow)")
        auto_stop_latch, run_stopped = True, True
        tell = True
    last_ending = ending if last_event_index is not None else None
    return tell


CHAR_NAMES = ["Chaz", "Alys", "Hahn", "Rune", "Gryz", "Rika", "Demi", "Wren", "Raja", "Kyra", "Seth"]


def stream_info(parts, game_mode, party):
    """Where you are, the party and run stats; True when the page should hear about a change."""
    global last_game_mode, current_place, current_world, party_info, run_battles, run_wipes, run_resets, wiped_this_battle
    in_game = any(parts[1:102])
    place = MAP_INDEX_TO_PLACE.get(last_map_index, "") if in_game else ""
    world = MAP_INDEX_WORLD.get(last_map_index, "") if in_game else ""
    members = []
    if in_game:
        for m in filter(None, party.split("/")):
            try:
                cid, lv, hp, mx, status, *tp = (int(x) for x in m.split("."))
            except ValueError:
                continue
            tp, tpmax = (tp + [0, 0])[:2]               # TP: from tracker.lua / the reader since beta9
            if 0 <= cid < len(CHAR_NAMES):
                # can't fight: turned to stone (bit 6), or dead (bit 2 with no HP). Out of battle the game sets bit 2
                # on whoever a conveyor belt is carrying, HP untouched, so bit 2 alone doesn't mean dead
                members.append({"name": CHAR_NAMES[cid], "lv": lv, "hp": hp, "max": mx, "tp": tp, "tpmax": tpmax,
                                "down": bool(status & 0x40) or (bool(status & 0x04) and hp == 0),
                                "status": status})      # the raw byte: the page shows poison, paralysis and sleep
    changed = place != current_place or world != current_world or (members and members != party_info)
    current_place = place
    current_world = world
    if members:
        party_info = members                    # kept while the game isn't sending one (title screen)
    if game_mode is not None:
        if game_mode == GAME_MODE_BATTLE and last_game_mode != GAME_MODE_BATTLE and last_game_mode is not None:
            run_battles += 1; wiped_this_battle = False; changed = True
        if game_mode == GAME_MODE_BATTLE and members and all(m["down"] for m in members) and not wiped_this_battle:
            run_wipes += 1; wiped_this_battle = True; changed = True
        last_game_mode = game_mode
    if not in_game and last_flags_in_game[0]:
        run_resets += 1; changed = True          # back to the title screen (a reset, or quitting to load)
    last_flags_in_game[0] = in_game
    return changed


last_flags_in_game = [False]


def handle_sample(line):
    global last_sample_time, memory_stable_since, last_seen_parts, reset_armed, game_read

    raw = line.split(",")
    if len(raw) < MIN_TOKENS:
        return

    # "PPPP" from an old tracker.lua; "PPPP:MMMM:EEEE:K" from a new one (map pointer, map number, event index, and
    # how many times the final boss has fallen, counted every frame by tracker.lua and ~60 times a second by the RetroArch reader)
    map_pointer_hex, *extra = raw[-1].strip().upper().split(":")
    global last_map_pointer, last_map_index, last_event_index, final_kills
    last_map_pointer = map_pointer_hex
    try:
        last_map_index = int(extra[0], 16) if len(extra) > 0 else None
        last_event_index = int(extra[1], 16) if len(extra) > 1 else None
        final_kills = int(extra[2]) if len(extra) > 2 else None
        game_mode = int(extra[3], 16) if len(extra) > 3 else None
    except ValueError:
        last_map_index = last_event_index = final_kills = game_mode = None
    party = extra[4] if len(extra) > 4 else ""
    global last_pd3_cancels, run_cancels
    try:
        pd3_cancels = int(extra[5]) if len(extra) > 5 else None   # PD3's Canceling casts, counted by the game reader
    except ValueError:
        pd3_cancels = None
    if pd3_cancels is not None and last_pd3_cancels is not None and pd3_cancels > last_pd3_cancels:
        run_cancels += pd3_cancels - last_pd3_cancels
        print(f"\n[ BATTLE ] PD3 cast Canceling ({run_cancels} this session)")
        broadcast_state()
    last_pd3_cancels = pd3_cancels
    try:
        parts = [int(x) for x in raw[:-1]]
    except ValueError:
        return

    last_sample_time = time.time()
    reset_armed = True

    if watch_battle(parts):
        broadcast_state()
    if stream_info(parts, game_mode, party):
        broadcast_state()

    # Cold-start / post-reset warmup period
    if time.time() < warmup_until:
        return

    # Memory changed - reset settle timer and wait for stabilization. Only the game's flags and items count: the
    # enemy numbers after them churn outside battle (in towns they never stop), which kept the relay from settling.
    game_parts = parts[:MIN_TOKENS - 1]
    if game_parts != last_seen_parts:
        memory_stable_since = time.time()
        last_seen_parts = game_parts
        return

    if memory_stable_since is None:
        memory_stable_since = time.time()
        return

    if (time.time() - memory_stable_since) < SETTLE_SECONDS:
        return

    changed = False

    # Title screen or a reset: no game loaded. Keep the last game's flags until one is.
    if not any(parts[1:102]):
        return
    if not game_read:
        game_read = True
        changed = True

    # --- 1. re-entrance pointers: standing in the town. Not the save's Ryuka (warp) bits: re-entrance mode turns them
    # all on from the start so you can't get stuck. Visits stay checked (the page keeps them).
    if map_pointer_hex in REENTRANCE_MAP_POINTERS:
        changed |= set_flag(REENTRANCE_MAP_POINTERS[map_pointer_hex], True)
    # Any place, from the game's map number (newer tracker.lua and the RetroArch reader)
    if last_map_index in MAP_INDEX_TO_PLACE:
        changed |= set_flag(MAP_INDEX_TO_PLACE[last_map_index], True)

    # --- 2. EVENT FLAGS ---
    changed |= set_flag("Wreckage_Cleared", (parts[9] & 0x80) != 0)
    changed |= set_flag("Wreckage_Chest_2D", (parts[107] & 0x04) != 0)  
    changed |= set_flag("Wreckage_Chest_2E", (parts[107] & 0x02) != 0)  
    changed |= set_flag("Wreckage_Chest_2F", (parts[107] & 0x01) != 0)  
    changed |= set_flag("Wreckage_Chest_30", (parts[108] & 0x80) != 0)  
    changed |= set_flag("Wreckage_Chest_31", (parts[108] & 0x40) != 0)  
    
    changed |= set_flag("ZiosFort_Cleared", (parts[9] & 0x20) != 0)
    changed |= set_flag("ZioFort_Chest_39", (parts[109] & 0x40) != 0)  
    changed |= set_flag("ZioFort_Chest_3A", (parts[109] & 0x20) != 0)  
    changed |= set_flag("ZioFort_Chest_3B", (parts[109] & 0x10) != 0)  
    changed |= set_flag("ZioFort_Chest_3C", (parts[109] & 0x08) != 0)  
    changed |= set_flag("ZioFort_Chest_3D", (parts[109] & 0x04) != 0)  
    changed |= set_flag("ZioFort_Chest_3E", (parts[109] & 0x02) != 0)  
    
    changed |= set_flag("Mile_Cleared", (parts[4] & 0x08) != 0)
    changed |= set_flag("Piata_Cleared", (parts[2] & 0x01) != 0)
    changed |= set_flag("Piata_Chest_18", (parts[105] & 0x80) != 0)  
    changed |= set_flag("Piata_Chest_19", (parts[105] & 0x40) != 0)  
    changed |= set_flag("Piata_Chest_1A", (parts[105] & 0x20) != 0) 
    
    changed |= set_flag("Molcum_Cleared", (parts[3] & 0x40) != 0)
    changed |= set_flag("Monsen_Cleared", (parts[8] & 0x02) != 0)
    changed |= set_flag("RappyCave_Cleared", (parts[24] & 0x20) != 0)
    changed |= set_flag("Zelan_Cleared", (parts[15] & 0x80) != 0)
    changed |= set_flag("Zelan_Chest_0B", (parts[103] & 0x10) != 0)
    changed |= set_flag("Zelan_Chest_53", (parts[112] & 0x10) != 0)  
    changed |= set_flag("Zelan_Chest_54", (parts[112] & 0x08) != 0)  
    changed |= set_flag("Zelan_Chest_55", (parts[112] & 0x04) != 0)  
    changed |= set_flag("Zelan_Chest_56", (parts[112] & 0x02) != 0)  
    changed |= set_flag("Zelan_Chest_57", (parts[112] & 0x01) != 0)  
    
    changed |= set_flag("MystVale_Cleared", (parts[19] & 0x40) != 0)
    changed |= set_flag("MystVale_Chest_63", (parts[114] & 0x10) != 0)  
    changed |= set_flag("MystVale_Chest_64", (parts[114] & 0x08) != 0)  
    
    changed |= set_flag("ClimateControl_Cleared", (parts[21] & 0x04) != 0)
    changed |= set_flag("ClimateControl_Chest_65", (parts[114] & 0x04) != 0)  
    changed |= set_flag("ClimateControl_Chest_66", (parts[114] & 0x02) != 0)  
    changed |= set_flag("ClimateControl_Chest_67", (parts[114] & 0x01) != 0)  
    changed |= set_flag("ClimateControl_Chest_68", (parts[115] & 0x80) != 0)  
    changed |= set_flag("ClimateControl_Chest_69", (parts[115] & 0x40) != 0)  
    changed |= set_flag("ClimateControl_Chest_6A", (parts[115] & 0x20) != 0) 
    
    changed |= set_flag("Reshel_Cleared", boss_state.get("Reshel_Cleared") == "beaten")
    changed |= set_flag("GaruberkTower_Cleared", (parts[21] & 0x40) != 0)
    changed |= set_flag("GaruberkTower_Chest_10", (parts[104] & 0x80) != 0)  
    changed |= set_flag("GaruberkTower_Chest_11", (parts[104] & 0x40) != 0)  
    changed |= set_flag("GaruberkTower_Chest_12", (parts[104] & 0x20) != 0)  
    changed |= set_flag("GaruberkTower_Chest_13", (parts[104] & 0x10) != 0)  
    changed |= set_flag("GaruberkTower_Chest_14", (parts[104] & 0x08) != 0)  
    changed |= set_flag("GaruberkTower_Chest_15", (parts[104] & 0x04) != 0)  
    changed |= set_flag("GaruberkTower_Chest_16", (parts[104] & 0x02) != 0)  
    changed |= set_flag("GaruberkTower_Chest_17", (parts[104] & 0x01) != 0)  
    
    changed |= set_flag("EsperMansion_Cleared", (parts[28] & 0x40) != 0)
    changed |= set_flag("EsperMansion_Chest_6C", (parts[115] & 0x08) != 0)  
    changed |= set_flag("EsperMansion_Chest_6D", (parts[115] & 0x04) != 0)  
    changed |= set_flag("EsperMansion_Chest_6E", (parts[115] & 0x02) != 0)  
    changed |= set_flag("EsperMansion_Chest_6F", (parts[115] & 0x01) != 0)
    
    changed |= set_flag("TowerofAnger_Cleared", (parts[29] & 0x40) != 0)
    changed |= set_flag("TowerOfAnger_Chest_9F", (parts[121] & 0x01) != 0)  
    changed |= set_flag("TowerOfAnger_Chest_A0", (parts[122] & 0x80) != 0)  
    
    changed |= set_flag("PlateSystem_Cleared", (parts[13] & 0x40) != 0)
    changed |= set_flag("PlateSystem_Chest_3F", (parts[109] & 0x01) != 0)  
    changed |= set_flag("PlateSystem_Chest_40", (parts[110] & 0x80) != 0)  
    changed |= set_flag("PlateSystem_Chest_41", (parts[110] & 0x40) != 0)  
    changed |= set_flag("PlateSystem_Chest_42", (parts[110] & 0x20) != 0)  
    changed |= set_flag("PlateSystem_Chest_43", (parts[110] & 0x10) != 0)  
    changed |= set_flag("PlateSystem_Chest_44", (parts[110] & 0x08) != 0)  
    changed |= set_flag("PlateSystem_Chest_45", (parts[110] & 0x04) != 0)  
    changed |= set_flag("PlateSystem_Chest_46", (parts[110] & 0x02) != 0)  
    
    changed |= set_flag("AirCastle_Cleared", (parts[20] & 0x20) != 0)
    changed |= set_flag("AirCastle_Chest_79", (parts[117] & 0x40) != 0)  
    changed |= set_flag("AirCastle_Chest_7A", (parts[117] & 0x20) != 0)  
    changed |= set_flag("AirCastle_Chest_7B", (parts[117] & 0x10) != 0)  
    changed |= set_flag("AirCastle_Chest_7C", (parts[117] & 0x08) != 0)  
    changed |= set_flag("AirCastle_Chest_7D", (parts[117] & 0x04) != 0)  
    changed |= set_flag("AirCastle_Chest_7E", (parts[117] & 0x02) != 0)  
    changed |= set_flag("AirCastle_Chest_7F", (parts[117] & 0x01) != 0)  
    changed |= set_flag("AirCastle_Chest_80", (parts[118] & 0x80) != 0)  
    changed |= set_flag("AirCastle_Chest_81", (parts[118] & 0x40) != 0)  
    changed |= set_flag("AirCastle_Chest_82", (parts[118] & 0x20) != 0)  
    
    changed |= set_flag("AirCastleBasement_Cleared", (parts[21] & 0x02) != 0)
    changed |= set_flag("AirCastle_Chest_84", (parts[118] & 0x08) != 0)  
    changed |= set_flag("AirCastle_Chest_85", (parts[118] & 0x04) != 0)  
    changed |= set_flag("AirCastle_Chest_0C", (parts[103] & 0x08) != 0)  
    
    changed |= set_flag("BioPlant_Cleared", (parts[8] & 0x80) != 0)
    changed |= set_flag("BioPlant_Chest_26", (parts[106] & 0x02) != 0)  
    changed |= set_flag("BioPlant_Chest_29", (parts[107] & 0x40) != 0) 
    changed |= set_flag("BioPlant_Chest_2B", (parts[107] & 0x10) != 0)  
    changed |= set_flag("BioPlant_Chest_2C", (parts[107] & 0x08) != 0)  
    
    changed |= set_flag("VahalFort_Cleared", (parts[23] & 0x02) != 0)
    changed |= set_flag("VahalFort_Chest_8C", (parts[119] & 0x08) != 0)  
    changed |= set_flag("VahalFort_Chest_8D", (parts[119] & 0x04) != 0)  
    changed |= set_flag("VahalFort_Chest_8E", (parts[119] & 0x02) != 0)  
    changed |= set_flag("VahalFort_Chest_8F", (parts[119] & 0x01) != 0)  
    changed |= set_flag("VahalFort_Chest_90", (parts[120] & 0x80) != 0) 
    
    changed |= set_flag("Hanger_Cleared", (parts[17] & 0x20) != 0)
    changed |= set_flag("Hangar_Chest_59", (parts[113] & 0x40) != 0) 
    changed |= set_flag("Hangar_Chest_5A", (parts[113] & 0x20) != 0)  
    
    changed |= set_flag("Kuran_Cleared", (parts[18] & 0x40) != 0)
    changed |= set_flag("Kuran_Chest_5C", (parts[113] & 0x08) != 0)  
    changed |= set_flag("Kuran_Chest_5E", (parts[113] & 0x02) != 0)  
    changed |= set_flag("Kuran_Chest_5F", (parts[113] & 0x01) != 0)  
    changed |= set_flag("Kuran_Chest_60", (parts[114] & 0x80) != 0)  
    changed |= set_flag("Kuran_Chest_61", (parts[114] & 0x40) != 0)  
    changed |= set_flag("Kuran_Chest_62", (parts[114] & 0x20) != 0)  
    
    changed |= set_flag("Nurvus_Cleared", (parts[14] & 0x80) != 0)
    changed |= set_flag("Nurvus_Chest_4D", (parts[111] & 0x04) != 0)  
    changed |= set_flag("Nurvus_Chest_4E", (parts[111] & 0x02) != 0)  
    changed |= set_flag("Nurvus_Chest_4F", (parts[111] & 0x01) != 0)  
    changed |= set_flag("Nurvus_Chest_51", (parts[112] & 0x40) != 0)  
    changed |= set_flag("Nurvus_Chest_52", (parts[112] & 0x20) != 0)  
    
    changed |= set_flag("Aiedo_Cleared", (parts[108] & 0x10) != 0)
    changed |= set_flag("Aiedo_Chest_32", (parts[108] & 0x20) != 0)  
    
    changed |= set_flag("Silence_Cleared", (parts[120] & 0x20) != 0)
    changed |= set_flag("SilenceTower_Chest_91", (parts[120] & 0x40) != 0)  
    changed |= set_flag("SilenceTower_Chest_93", (parts[120] & 0x10) != 0)  
    changed |= set_flag("SilenceTower_Chest_94", (parts[120] & 0x08) != 0)  
    
    changed |= set_flag("Passageway_Cleared", (parts[108] & 0x02) != 0)
    changed |= set_flag("Passageway_Chest_35", (parts[108] & 0x04) != 0) 
    
    changed |= set_flag("Kadary_Cleared", (parts[108] & 0x01) != 0)
    changed |= set_flag("ValleyMaze_Cleared", (parts[105] & 0x02) != 0)
    changed |= set_flag("ValleyMaze_Chest_1D", (parts[105] & 0x04) != 0) 
    
    changed |= set_flag("Tonoe_Cleared", (parts[103] & 0x80) != 0)
    changed |= set_flag("Tonoe_Chest_1F", (parts[105] & 0x01) != 0)  
    changed |= set_flag("Tonoe_Chest_20", (parts[106] & 0x80) != 0)  
    changed |= set_flag("Tonoe_Chest_21", (parts[106] & 0x40) != 0)  
    changed |= set_flag("Tonoe_Chest_22", (parts[106] & 0x20) != 0)  
    changed |= set_flag("Tonoe_Chest_23", (parts[106] & 0x10) != 0)  
    changed |= set_flag("Tonoe_Chest_24", (parts[106] & 0x08) != 0)
    changed |= set_flag("Tonoe_Chest_A6", (parts[122] & 0x02) != 0)    
    
    changed |= set_flag("LadeaTower_Cleared", (parts[103] & 0x40) != 0)
    changed |= set_flag("LadeaTower_Chest_47", (parts[110] & 0x01) != 0)  
    changed |= set_flag("LadeaTower_Chest_48", (parts[111] & 0x80) != 0)  
    changed |= set_flag("LadeaTower_Chest_49", (parts[111] & 0x40) != 0)  
    changed |= set_flag("LadeaTower_Chest_4A", (parts[111] & 0x20) != 0)  
    changed |= set_flag("LadeaTower_Chest_4B", (parts[111] & 0x10) != 0)  
    changed |= set_flag("LadeaTower_Chest_A8", (parts[123] & 0x80) != 0)  
    
    changed |= set_flag("GumbiousTemple_Cleared", (parts[116] & 0x10) != 0)
    changed |= set_flag("GumbiousTemple_Chest_70", (parts[116] & 0x80) != 0)  
    changed |= set_flag("GumbiousTemple_Chest_71", (parts[116] & 0x40) != 0)  
    changed |= set_flag("GumbiousTemple_Chest_72", (parts[116] & 0x20) != 0) 
    
    # the boss (objective) and the key item chest (parts[116] & 0x04) are tracked apart
    changed |= set_flag("WeaponPlant_Cleared", boss_state.get("WeaponPlant_Cleared") == "beaten")
    changed |= set_flag("WeaponPlant_Chest_74", (parts[116] & 0x08) != 0)  
    changed |= set_flag("WeaponPlant_Chest_75", (parts[116] & 0x04) != 0)  
    changed |= set_flag("WeaponPlant_Chest_76", (parts[116] & 0x02) != 0)  
    changed |= set_flag("WeaponPlant_Chest_77", (parts[116] & 0x01) != 0) 
    
    changed |= set_flag("Strength_Cleared", (parts[122] & 0x10) != 0)
    changed |= set_flag("TowerOfStrength_Chest_95", (parts[120] & 0x04) != 0)  
    changed |= set_flag("TowerOfStrength_Chest_96", (parts[120] & 0x02) != 0)  
    changed |= set_flag("TowerOfStrength_Chest_97", (parts[120] & 0x01) != 0)  
    changed |= set_flag("TowerOfStrength_Chest_98", (parts[121] & 0x80) != 0)  
    changed |= set_flag("TowerOfStrength_Chest_99", (parts[121] & 0x40) != 0)  
    changed |= set_flag("TowerOfStrength_Chest_A1", (parts[122] & 0x40) != 0)  
    changed |= set_flag("TowerOfStrength_Chest_A2", (parts[122] & 0x20) != 0)  
    
    changed |= set_flag("TowerofCourage_Cleared", (parts[122] & 0x04) != 0)
    changed |= set_flag("TowerOfCourage_Chest_9B", (parts[121] & 0x10) != 0)  
    changed |= set_flag("TowerOfCourage_Chest_9C", (parts[121] & 0x08) != 0)  
    changed |= set_flag("TowerOfCourage_Chest_9D", (parts[121] & 0x04) != 0)  
    changed |= set_flag("TowerOfCourage_Chest_9E", (parts[121] & 0x02) != 0)
    changed |= set_flag("TowerOfCourage_Chest_A4", (parts[122] & 0x08) != 0)     
 
    changed |= set_flag("SoldiersIsland_Cleared", (parts[103] & 0x04) != 0)
    changed |= set_flag("SoldiersIsland_Chest_86", (parts[118] & 0x02) != 0)  
    changed |= set_flag("SoldiersIsland_Chest_87", (parts[118] & 0x01) != 0)  
    changed |= set_flag("SoldiersIsland_Chest_88", (parts[119] & 0x80) != 0)  
    changed |= set_flag("SoldiersIsland_Chest_89", (parts[119] & 0x40) != 0)  
    changed |= set_flag("SoldiersIsland_Chest_8A", (parts[119] & 0x20) != 0)  
    
    changed |= set_flag("BirthValley_Cleared", (parts[106] & 0x04) != 0)
    changed |= set_flag("BirthValley_Chest_1B", (parts[105] & 0x10) != 0)  
    changed |= set_flag("BirthValley_Chest_1C", (parts[105] & 0x08) != 0)

    # --- 3. ITEMS ---
    if len(parts) >= 134:
        items = parts[134:]
        if len(items) >= 19:
            changed |= set_flag("Hydrofoil", items[1] == 1)
            changed |= set_flag("Icedigger", items[2] == 1)
            changed |= set_flag("Elsydeon", items[3] == 1)
            changed |= set_flag("AeroPrism", items[4] == 1)
            changed |= set_flag("Alshline", items[5] == 1)
            changed |= set_flag("EclipseTorch", items[6] == 1)
            changed |= set_flag("Psychowand", items[7] == 1)
            changed |= set_flag("Sapphire", items[8] == 1)
            changed |= set_flag("platekey", items[9] == 1)
            changed |= set_flag("vahalkey", items[10] == 1)
            changed |= set_flag("machinekey", items[11] == 1)
            changed |= set_flag("Frademantl", items[12] == 1)
            changed |= set_flag("Algo Ring", items[17] == 1)
            changed |= set_flag("Mota Ring", items[14] == 1)
            changed |= set_flag("Dezo Ring", items[15] == 1)
            changed |= set_flag("Palm Ring", items[13] == 1)
            changed |= set_flag("Rykr Ring", items[16] == 1)
            changed |= set_flag("ambereye", items[0] > 0)
            changed |= set_flag("ambereye_count", items[0])

    if changed or remote_toggle_latch or remote_reset_latch:
        broadcast_state()

    print(f"[ SAMPLE ] {last_triggered_event:<34}", end="\r")


# ------------------------------------------------------- RetroArch reader
# Same addresses as tracker.lua (68K bus addresses).
EVENT_FLAGS_START = 0xFFF100     # 101 bytes
CHEST_FLAGS_START = 0xFFF120     # 32 bytes
WORLD_INDEX_ADDR  = 0xFFF400
INVENTORY_START   = 0xFFF410     # 40 bytes
MAP_POINTER_ADDR  = 0xFFECFA     # u16 big-endian
MAP_INDEX_ADDR    = 0xFFEC28     # u16 big-endian: Field_Map_Index, the game's map number
EVENT_INDEX_ADDR  = 0xFFECA8     # u16 big-endian: Event_Index ($8021 = the ending)
GAME_MODE_ADDR    = 0xFFEF00     # u16 big-endian: Game_Mode_Index ($14 = battle)
PARTY_SLOTS_ADDR  = 0xFFF40A     # 5 character IDs, $FF = empty
CHAR_STATS_ADDR   = 0xFFF500     # $80 bytes per character ID
ENEMY_ID_ADDR     = 0xFF41F7     # battle: first enemy's ID
ENEMY_HP_ADDR     = 0xFF420E     # battle: first enemy's HP, s16 big-endian
ENEMY_MAX_ADDR    = 0xFF4210     # battle: first enemy's max HP, u16 big-endian

# Copied exactly from tracker.lua, including its entries for Hahn, Gryz and
# Demi that break the pattern (see the notes file).
CHARACTER_EQUIP_SLOTS = [
    0xFFF54C, 0xFFF54D, 0xFFF54E, 0xFFF54F,  # Chaz
    0xFFF5CC, 0xFFF5CD, 0xFFF5CE, 0xFFF5CF,  # Alys
    0xFFF64C, 0xFFF64D, 0xFFF64E, 0xFFF6CF,  # Hahn
    0xFFF6CC, 0xFFF6CD, 0xFFF6CE, 0xFFF6CF,  # Rune
    0xFFF74C, 0xFFF74D, 0xFFF74E, 0xFFF7CF,  # Gryz
    0xFFF7CC, 0xFFF7CD, 0xFFF7CE, 0xFFF7CF,  # Rika
    0xFFF84C, 0xFFF84D, 0xFFF84E, 0xFFF8CF,  # Demi
    0xFFF8CC, 0xFFF8CD, 0xFFF8CE, 0xFFF8CF,  # Wren
    0xFFF94C, 0xFFF94D, 0xFFF94E, 0xFFF94F,  # Raja
    0xFFF9CC, 0xFFF9CD, 0xFFF9CE, 0xFFF9CF,  # Kyra
    0xFFFA4C, 0xFFFA4D, 0xFFFA4E, 0xFFFA4F,  # Seth
]

# Output order of the item fields, same as the Lua string.format.
ITEM_ORDER = ["amber", "hydro", "digger", "sword", "aero", "alsh", "torch",
              "wand", "sapphire", "plate", "vahal", "machine", "mantle",
              "p_ring", "m_ring", "d_ring", "r_ring", "a_ring", "mahlay"]
ITEM_IDS = {
    "amber": 0x8A, "hydro": 0x98, "digger": 0x97, "sword": 0x77,
    "aero": 0x8F, "alsh": 0x8D, "torch": 0x8E, "wand": 0x39,
    "sapphire": 0x91, "plate": 0x9A, "vahal": 0x99, "machine": 0x94,
    "mantle": 0x3A, "p_ring": 0x9B, "m_ring": 0x9C, "d_ring": 0x9D,
    "r_ring": 0x9E, "a_ring": 0x9F, "mahlay": 0xA0,
}
ID_TO_ITEM = {v: k for k, v in ITEM_IDS.items()}
ITEM_NAMES = {
    "amber": "Amber Eye", "hydro": "Hydrofoil", "digger": "Icedigger",
    "sword": "Elsydeon", "aero": "Aero Prism", "alsh": "Alshline",
    "torch": "Eclipse Torch", "wand": "Psychowand", "sapphire": "Sapphire",
    "plate": "Plate Key", "vahal": "Vahal Key", "machine": "Machine Key",
    "mantle": "Frade Mantle", "p_ring": "Palm Ring", "m_ring": "Mota Ring",
    "d_ring": "Dezo Ring", "r_ring": "Rykr Ring", "a_ring": "Algo Ring",
    "mahlay": "Mahlay item ($A0)",
}

# One block covers flags, world index, inventory and every equip slot.
BLOCK_START = EVENT_FLAGS_START
BLOCK_END   = max(CHARACTER_EQUIP_SLOTS) + 1


class RetroArchRAM:
    """Reads 68K memory through RetroArch's network command interface."""

    def __init__(self, host=RETROARCH_HOST, port=RETROARCH_PORT):
        self.addr = (host, port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.5)
        self.mode = None          # "MEMORY" or "RAM" once a command works
        self.swap = SWAP_BYTES

    def _ask(self, cmd):
        # drop any late replies from a previous timeout
        self.sock.setblocking(False)
        try:
            while True:
                self.sock.recv(65535)
        except (BlockingIOError, OSError):
            pass
        self.sock.settimeout(0.5)
        self.sock.sendto((cmd + "\n").encode(), self.addr)
        return self.sock.recv(65535).decode(errors="replace").split()

    def _raw(self, mode, address, length):
        a = address if mode == "MEMORY" else (address & 0xFFFF)
        reply = self._ask(f"READ_CORE_{mode} {a:X} {length}")
        if len(reply) < 3 or reply[2] == "-1":
            raise IOError(" ".join(reply) or "empty reply")
        data = bytes(int(b, 16) for b in reply[2:])
        if len(data) != length:
            raise IOError(f"short read: wanted {length}, got {len(data)}")
        return data

    def _detect(self):
        """Pick the command that works and find out the byte order."""
        errors = []
        for mode in ("MEMORY", "RAM"):
            try:
                self._raw(mode, WORLD_INDEX_ADDR, 1)
                self.mode = mode
                break
            except (IOError, socket.timeout) as exc:
                errors.append(f"READ_CORE_{mode}: {exc}")
        if self.mode is None:
            raise IOError("; ".join(errors))
        if self.swap is None:
            # READ_CORE_RAM (the RetroAchievements memory map) gives Mega
            # Drive RAM with byte pairs swapped, so default to swapping there.
            self.swap = (self.mode == "RAM")
            # The cartridge header says "SEGA" at $100; if RetroArch returns
            # it as "ESAG", this core swaps byte pairs.
            if self.mode == "MEMORY":
                try:
                    hdr = self._raw("MEMORY", 0x100, 4)
                    if hdr == b"ESAG":
                        self.swap = True
                except (IOError, socket.timeout):
                    pass
        print(f"[ RETROARCH ] Connected using READ_CORE_{self.mode}, "
              f"byte swap {'on' if self.swap else 'off'}")

    def read(self, address, length):
        if self.mode is None:
            self._detect()
        if not self.swap:
            out = bytearray()
            pos = address
            while pos < address + length:
                n = min(READ_CHUNK, address + length - pos)
                out += self._raw(self.mode, pos, n)
                pos += n
            return bytes(out)
        # swapped core: read whole even-aligned words, then un-swap
        start = address & ~1
        end = (address + length + 1) & ~1
        raw = bytearray()
        pos = start
        while pos < end:
            n = min(READ_CHUNK, end - pos)
            raw += self._raw(self.mode, pos, n)
            pos += n
        for i in range(0, len(raw), 2):
            raw[i], raw[i + 1] = raw[i + 1], raw[i]
        off = address - start
        return bytes(raw[off:off + length])

    def reset(self):
        self.mode = None
        self.swap = SWAP_BYTES


# The final boss in RetroArch: the same per-kill count tracker.lua keeps. Once the last form (0x87) is up, the reader
# checks just its ID and HP about 60 times a second, so the stop lands within a frame or two of the final blow.
ra_boss_armed = False
ra_final_kills = 0
ENEMY1_MOVE_ADDR = 0xFF4565      # battle: the move the first enemy is using (Fighter_Enemy_1 + ability, low byte)
CANCELING = 0x69                 # PD3's Canceling, the only enemy move with this ID
ra_pd3_cancels = 0
ra_pd3_last_move = None
FAST_POLL = 1 / 60


def ra_boss_update(enemy_id, hp):
    """Return True when the last form, seen with HP of its own, drops to 0 or below."""
    global ra_boss_armed, ra_final_kills
    if enemy_id != FINAL_BOSS_ID:
        ra_boss_armed = False
    elif hp > 0:
        ra_boss_armed = True
    elif ra_boss_armed:
        ra_boss_armed = False
        ra_final_kills += 1
        return True
    return False


def ra_boss_fast_check(ra):
    """Read only the enemy's ID and HP; True on the final blow."""
    enemy = ra.read(ENEMY_ID_ADDR, ENEMY_HP_ADDR + 2 - ENEMY_ID_ADDR)
    hp_at = ENEMY_HP_ADDR - ENEMY_ID_ADDR
    return ra_boss_update(enemy[0], int.from_bytes(bytes(enemy[hp_at:hp_at + 2]), "big", signed=True))


def build_sample_line(ra):
    """Return the same line tracker.lua wrote, built from RetroArch RAM."""
    block = ra.read(BLOCK_START, BLOCK_END - BLOCK_START)

    def u8(addr):
        return block[addr - BLOCK_START]

    res = {name: 0 for name in ITEM_ORDER}
    for addr in range(INVENTORY_START, INVENTORY_START + 40):
        name = ID_TO_ITEM.get(u8(addr))
        if name == "amber":
            res["amber"] += 1
        elif name:
            res[name] = 1
    for addr in CHARACTER_EQUIP_SLOTS:
        name = ID_TO_ITEM.get(u8(addr))
        if name and name != "amber":
            res[name] = 1

    q_flags = [u8(EVENT_FLAGS_START + i) for i in range(101)]
    c_flags = [u8(CHEST_FLAGS_START + i) for i in range(32)]
    world = u8(WORLD_INDEX_ADDR)
    ptr = ra.read(MAP_POINTER_ADDR, 2)
    map_pointer = (ptr[0] << 8) | ptr[1]
    idx = ra.read(MAP_INDEX_ADDR, 2)
    map_index = (idx[0] << 8) | idx[1]
    ev = ra.read(EVENT_INDEX_ADDR, 2)
    event_index = (ev[0] << 8) | ev[1]
    gm = ra.read(GAME_MODE_ADDR, 2)
    game_mode = (gm[0] << 8) | gm[1]

    def u16(addr):
        return (u8(addr) << 8) | u8(addr + 1)
    party = []
    for i in range(5):
        cid = u8(PARTY_SLOTS_ADDR + i)
        if cid < 0x80:
            base = CHAR_STATS_ADDR + cid * 0x80
            party.append(f"{cid}.{u16(base + 8)}.{u16(base + 0xE)}.{u16(base + 0x10)}.{u8(base + 0x16)}"
                         f".{u16(base + 0x12)}.{u16(base + 0x14)}")

    enemy = ra.read(ENEMY_ID_ADDR, ENEMY_MAX_ADDR + 2 - ENEMY_ID_ADDR)
    hp_at = ENEMY_HP_ADDR - ENEMY_ID_ADDR
    enemy_id = enemy[0]
    enemy_hp = int.from_bytes(bytes(enemy[hp_at:hp_at + 2]), "big", signed=True)
    enemy_max = int.from_bytes(bytes(enemy[-2:]), "big")
    ra_boss_update(enemy_id, enemy_hp)
    global ra_pd3_cancels, ra_pd3_last_move
    if enemy_id == FINAL_BOSS_ID:        # PD3: a new Canceling each time its move becomes it
        move = ra.read(ENEMY1_MOVE_ADDR, 1)[0]
        if ra_pd3_last_move is not None and move != ra_pd3_last_move and move == CANCELING:
            ra_pd3_cancels += 1
        ra_pd3_last_move = move
    else:
        ra_pd3_last_move = None

    fields = [world] + q_flags + c_flags + [res[n] for n in ITEM_ORDER] + [enemy_id, enemy_hp, enemy_max]
    return ",".join(str(v) for v in fields) + f",{map_pointer:04X}:{map_index:04X}:{event_index:04X}:{ra_final_kills}:{game_mode:02X}:{'/'.join(party)}:{ra_pd3_cancels}"


def sample_file_watcher():
    """tracker.lua (BizHawk) writes its sample line to SAMPLE_FILE when the game changes, and once a second anyway.
    While the file is fresh, feed its line to the tracker 10 times a second, like a live connection would."""
    global last_lua_time
    last_mtime, line, announced = 0.0, "", False
    while True:
        try:
            mtime = os.path.getmtime(SAMPLE_FILE)
            if mtime != last_mtime:
                last_mtime = mtime
                with open(SAMPLE_FILE, "r") as f:
                    line = f.read().strip() or line
            fresh = (time.time() - mtime) < FILE_FRESH
        except OSError:
            fresh = False
        if fresh and line:
            if not announced:
                announced = True
                print("\n[ BIZHAWK ] tracker.lua is sending (file)")
            last_lua_time = time.time()
            handle_sample(line)
        elif announced:
            announced = False
            print("\n[ BIZHAWK ] tracker.lua stopped")
        time.sleep(POLL_INTERVAL)


def lua_active():
    return last_lua_time > 0 and (time.time() - last_lua_time) < EMULATOR_TIMEOUT


def retroarch_ram_watcher():
    """Reads the game from RetroArch, unless tracker.lua (BizHawk) is sending."""
    global warmup_until
    warmup_until = time.time() + WARMUP_SECONDS
    ra = RetroArchRAM()
    connected = False
    while True:
        if lua_active():
            if connected:
                ra.reset(); connected = False
            time.sleep(0.5)
            continue
        try:
            handle_sample(build_sample_line(ra))
            if not connected:
                connected = True
                print("\n[ RETROARCH ] Reading the game from RetroArch")
        except (IOError, OSError, socket.timeout, ValueError):
            # RetroArch not running, in its menu, or Network Commands off: try again shortly
            ra.reset()
            if connected:
                connected = False
                print("\n[ RETROARCH ] Lost RetroArch, waiting...")
            time.sleep(RECONNECT_DELAY)
            continue
        except Exception as exc:
            print(f"\n[ RETROARCH ] {exc}")
        if ra_boss_armed:                              # the final form is up: watch it closely until the next read
            until = time.time() + POLL_INTERVAL
            try:
                while time.time() < until and not ra_boss_fast_check(ra):
                    time.sleep(FAST_POLL)
            except (IOError, OSError, socket.timeout, ValueError):
                pass
        else:
            time.sleep(POLL_INTERVAL)


def run_check():
    """Print what the bridge reads, to compare against the game screen."""
    ra = RetroArchRAM()
    try:
        line = build_sample_line(ra)
    except Exception as exc:
        print(f"Could not read RAM: {exc}")
        print("Is a game running in RetroArch with Network Commands on?")
        return
    print(f"Command: READ_CORE_{ra.mode}   byte swap now: {'on' if ra.swap else 'off'}"
          f"   (SWAP_BYTES setting: {SWAP_BYTES})")
    print("Tokens in sample line:", len(line.split(",")), f"(needs {MIN_TOKENS})")
    print()

    print("Byte order test: stand anywhere in the game, then compare the")
    print("two readings below. The right one is whichever looks sensible.")
    print()
    raw = ra.read(0xFFF100, 0x340)          # flags .. inventory, current order
    flip = bytearray(raw)
    for i in range(0, len(flip), 2):
        flip[i], flip[i + 1] = flip[i + 1], flip[i]
    cur = "True" if ra.swap else "False"
    alt = "False" if ra.swap else "True"

    def packed(buf):
        """The game keeps its item list packed: no item after an empty slot."""
        inv = buf[INVENTORY_START - 0xFFF100:INVENTORY_START - 0xFFF100 + 40]
        seen_empty = False
        for b in inv:
            if b == 0:
                seen_empty = True
            elif seen_empty:
                return False
        return True

    ptr = ra.read(MAP_POINTER_ADDR, 2)
    p_cur = (ptr[0] << 8) | ptr[1]
    p_alt = (ptr[1] << 8) | ptr[0]
    for label, swap, buf, mp in (("A", cur, raw, p_cur), ("B", alt, flip, p_alt)):
        inv = buf[INVENTORY_START - 0xFFF100:INVENTORY_START - 0xFFF100 + 40]
        town = REENTRANCE_MAP_POINTERS.get(f"{mp:04X}", "")
        print(f"  {label}) SWAP_BYTES = {swap}")
        print(f"     inventory : {' '.join(f'{b:02x}' for b in inv[:16])} ...")
        print(f"     item list packed (no item after a gap): {'yes' if packed(buf) else 'NO'}")
        print(f"     map pointer: {mp:04X} {('= ' + town) if town else ''}")
    print()
    pa, pb = packed(raw), packed(flip)
    if pa and not pb:
        print(f"Result: A is right. SWAP_BYTES = {cur} (current reading).")
    elif pb and not pa:
        print(f"Result: B is right. Set SWAP_BYTES = {alt} in relay.py.")
    else:
        print("Result: can't tell from the item list (an even number of items).")
        print("Pick up or drop one item, or stand in a town you've visited")
        print("(the right reading names the town), then run --check again.")
    print()
    print("Sample line:", line)


def emulator_is_active():
    return last_sample_time > 0 and (time.time() - last_sample_time) < EMULATOR_TIMEOUT


def watchdog():
    global reset_armed
    was_active = False
    while True:
        # Tell the page whenever the game starts or stops being readable,
        # so the status light changes even if nothing else changed.
        active = emulator_is_active()
        if active != was_active:
            was_active = active
            broadcast_state()
        if (last_sample_time
                and reset_armed
                and (time.time() - last_sample_time) > DISCONNECT_GRACE):
            perform_reset()
            reset_armed = False
        time.sleep(0.5)


# -------------------------------------------------------------------- REST
@app.route("/")
def dashboard():
    """Serve the dashboard locally to avoid public->loopback restrictions."""
    return send_from_directory(BASE_DIR, "index.html")


# The page loads its pictures from images/ and maps/ next to it.
@app.route("/images/<path:filename>")
def images(filename):
    return send_from_directory(os.path.join(BASE_DIR, "images"), filename)


@app.route("/maps/<path:filename>")
def maps(filename):
    return send_from_directory(os.path.join(BASE_DIR, "maps"), filename)

@app.route("/check")
def check_page():
    """The RetroArch --check, as a page: http://127.0.0.1:8080/check"""
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        run_check()
    return buf.getvalue(), 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/bosses")
@app.route("/status")
def bosses_page():
    """What the relay reads, for troubleshooting: http://127.0.0.1:8080/status"""
    flags = last_flags or []
    now = time.time()
    town = REENTRANCE_MAP_POINTERS.get(last_map_pointer, "not a re-entrance town")
    if last_map_index is not None:
        town = f"map number {last_map_index:04X}: " + MAP_INDEX_TO_PLACE.get(last_map_index, "not a tracked place_Entered")[:-8]
    stable = f"{now - memory_stable_since:.1f} s" if memory_stable_since else "not yet"
    lines = [f"map {last_map_pointer or '?'} ({town})  memory unchanged for {stable}  "
             f"last sample {now - last_sample_time:.1f} s ago" if last_sample_time else "no samples yet",
             "visited: " + (", ".join(k[:-8] for k in MAP_INDEX_PLACES if game_data.get(k)) or "none"),
             ""]
    for key, (index, mask) in KILL_BOSSES.items():
        on = len(flags) >= index and (flags[index - 1] & mask) != 0
        lines.append(f"{key[:-8]:12s} flag 0x{0xFFF100 + index - 1:06X}&0x{mask:02X} {'on ' if on else 'off'}  "
                     f"state {boss_state.get(key)}  cleared {game_data.get(key)}")
    lines.append(f"enemy {last_enemy}  game read {game_read}")
    ev = "not sent (older tracker.lua)" if last_event_index is None else f"{last_event_index:04X}" + \
         (" (the ending)" if last_event_index == ENDING_EVENT else "")
    lines.append(f"event index {ev}  timer stopped for this run: {run_stopped}")
    return "\n".join(lines) + "\n", 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/data", methods=["GET"])
def get_data():
    global remote_toggle_latch, remote_reset_latch, auto_start_latch, auto_stop_latch
    with data_lock:
        payload = dict(game_data)
        payload["Remote_Toggle"] = remote_toggle_latch
        payload["Remote_Reset"]  = remote_reset_latch
        payload["Auto_Start"]    = auto_start_latch
        payload["Auto_Stop"]     = auto_stop_latch
        payload["Auto_Stop_Ago"] = round(auto_stop_ago, 2) if auto_stop_latch else 0
        payload["Here"]          = current_place
        payload["World"]         = current_world
        payload["Party"]         = party_info
        payload["Run_Counts"]    = [run_battles, run_wipes, run_resets, run_cancels]
        remote_toggle_latch = False
        auto_start_latch    = False
        auto_stop_latch     = False
        remote_reset_latch  = False
    return jsonify(payload)


@app.route("/toggle", methods=["GET", "POST"])
@app.route("/remote-toggle", methods=["GET", "POST"])
def remote_toggle():
    global remote_toggle_latch
    remote_toggle_latch = True
    print("\n[ HOTKEY ] Timer start/stop")
    broadcast_state()      # tell the dashboard now, not with the next game update
    return jsonify({"status": "success"}), 200


@app.route("/reset", methods=["GET", "POST"])
@app.route("/remote-reset", methods=["GET", "POST"])
@app.route("/remote_reset", methods=["GET", "POST"])
@app.route("/reset_timer", methods=["GET", "POST"])
def remote_reset():
    global remote_reset_latch
    remote_reset_latch = True
    print("\n[ HOTKEY ] Timer reset")
    broadcast_state()      # tell the dashboard now, not with the next game update
    return jsonify({"status": "success"}), 200


@app.route("/forget-visits", methods=["POST"])
def forget_visits():
    """A new seed or RESET: the last run's places no longer count as visited. Visits are only ever set (a shuffled
    entrance stays revealed), so without this one run's visits showed in the next. The place you stand in comes back
    with the next read."""
    with data_lock:
        for key in game_data:
            if key.endswith("_Entered"):
                game_data[key] = False
    print("\n[ SEED ] Visited places cleared")
    broadcast_state()
    return jsonify({"status": "success"}), 200


# -------------------------------------------------------------------- updates
# On start the app asks GitHub for the newest release. If there is one, the dashboard shows a bar with an
# "Update now" button: the app downloads the zip for this system, checks it against the release's SHA256SUMS.txt,
# swaps in the new files and restarts. Betas are offered too, marked "Beta build" in the bar.
import hashlib, io, re, shutil, subprocess, urllib.request, zipfile

REPO = "CommodoreCanadia64/PSIV-Auto-tracker"
UPDATE_API = os.environ.get("PSIV_UPDATE_API", f"https://api.github.com/repos/{REPO}")   # overridable for tests


def _read_version():
    try:
        with open(os.path.join(BASE_DIR, "VERSION")) as f:
            return f.read().strip() or "dev"
    except OSError:
        return "dev"


APP_VERSION = _read_version()
ZIP_NAME = "PSIV-Auto-Tracker-Windows.zip" if os.name == "nt" else "PSIV-Auto-Tracker-Linux.zip"
update_state = {"current": APP_VERSION, "available": False, "latest": None, "notes_url": None, "beta": False,
                "status": "idle", "error": None, "updated_from": None}
_update_release = None


def version_key(tag):
    """v1.3.0 > v1.3.0-beta7 > v1.3.0-beta6 > v1.2.0; None for anything else (dev builds never update)."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)\.?(\d*))?", (tag or "").strip())
    if not m:
        return None
    nums = tuple(int(x) for x in m.group(1, 2, 3))
    pre = (1, "", 0) if m.group(4) is None else (0, m.group(4), int(m.group(5) or 0))
    return nums + pre


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "PSIV-Auto-Tracker", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def check_for_update():
    global _update_release
    mine = version_key(APP_VERSION)
    if mine is None:
        print(f"[ UPDATE ] Version {APP_VERSION}: not checking for updates")
        return
    try:
        releases = json.loads(_get(f"{UPDATE_API}/releases?per_page=30"))
    except Exception as exc:
        print(f"[ UPDATE ] Couldn't check for updates ({exc})")
        return
    # Betas are offered to everyone; the update bar marks them as beta builds.
    best, best_key = None, mine
    for rel in releases:
        if rel.get("draft"):
            continue
        key = version_key(rel.get("tag_name"))
        names = {a.get("name") for a in rel.get("assets", [])}
        if key and key > best_key and ZIP_NAME in names and "SHA256SUMS.txt" in names:
            best, best_key = rel, key
    if best:
        _update_release = best
        update_state.update(available=True, latest=best["tag_name"], notes_url=best.get("html_url"),
                            beta=bool(best.get("prerelease")) or best_key[3] == 0)
        print(f"[ UPDATE ] {best['tag_name']} is available (this is {APP_VERSION})")
    else:
        print(f"[ UPDATE ] {APP_VERSION} is up to date")


def _restart(after_update_from):
    """Start the new version with the same options, then quit so it can take over the ports."""
    keep = [a for a in sys.argv[1:] if a != "--after-update" and a != after_update_from]
    args = keep + ["--after-update", after_update_from]
    if getattr(sys, "frozen", False):
        cmd = [os.path.join(APP_DIR, os.path.basename(sys.executable))] + args
    else:
        cmd = [sys.executable, os.path.join(APP_DIR, "relay.py")] + args
    subprocess.Popen(cmd, cwd=APP_DIR, close_fds=True)
    os._exit(0)


def apply_update():
    rel = _update_release
    if not rel or update_state["status"] in ("downloading", "installing"):
        return
    try:
        update_state.update(status="downloading", error=None)
        assets = {a["name"]: a["browser_download_url"] for a in rel["assets"]}
        data = _get(assets[ZIP_NAME], timeout=300)
        sums = _get(assets["SHA256SUMS.txt"]).decode()
        want = next((ln.split()[0] for ln in sums.splitlines() if ln.strip().endswith(ZIP_NAME)), None)
        if not want or hashlib.sha256(data).hexdigest() != want.lower():
            raise IOError("the download didn't match the release's checksum; nothing was changed")
        update_state["status"] = "installing"
        z = zipfile.ZipFile(io.BytesIO(data))
        root = z.namelist()[0].split("/")[0] + "/"
        if getattr(sys, "frozen", False):
            # Windows .exe: a running program can't be overwritten, but it can be renamed out of the way
            exe = sys.executable
            new, old = exe + ".new", exe + ".old"
            with open(new, "wb") as f:
                f.write(z.read(root + "PSIV-Auto-Tracker.exe"))
            if os.path.exists(old):
                os.remove(old)
            os.replace(exe, old)
            os.replace(new, exe)
            for name in ("tracker.lua", "README.md", "RETROARCH.md"):
                if root + name in z.namelist():
                    with open(os.path.join(APP_DIR, name), "wb") as f:
                        f.write(z.read(root + name))
        else:
            # Linux: unpack over this folder (the .venv stays), keeping file permissions
            old_req = open(os.path.join(APP_DIR, "requirements.txt"), "rb").read() \
                if os.path.exists(os.path.join(APP_DIR, "requirements.txt")) else b""
            for info in z.infolist():
                rel_path = info.filename[len(root):]
                if not rel_path or info.filename.endswith("/"):
                    continue
                dest = os.path.join(APP_DIR, rel_path)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(info) as src, open(dest + ".part", "wb") as out:
                    shutil.copyfileobj(src, out)
                mode = (info.external_attr >> 16) & 0o777
                if mode:
                    os.chmod(dest + ".part", mode)
                os.replace(dest + ".part", dest)
            new_req = open(os.path.join(APP_DIR, "requirements.txt"), "rb").read()
            pip = os.path.join(APP_DIR, ".venv", "bin", "pip")
            if new_req != old_req and os.path.exists(pip):
                subprocess.run([pip, "install", "-q", "-r", os.path.join(APP_DIR, "requirements.txt")], check=False)
        update_state["status"] = "restarting"
        print(f"[ UPDATE ] Installed {rel['tag_name']}, restarting")
        time.sleep(1.0)            # let the dashboard see "restarting"
        _restart(APP_VERSION)
    except Exception as exc:
        update_state.update(status="error", error=str(exc))
        print(f"[ UPDATE ] Update failed: {exc}")


def cleanup_after_update():
    old = (sys.executable + ".old") if getattr(sys, "frozen", False) else None
    if old and os.path.exists(old):
        for _ in range(20):            # the old .exe may still be closing
            try:
                os.remove(old)
                break
            except OSError:
                time.sleep(0.5)


@app.route("/update")
def update_info():
    return jsonify(update_state)


@app.route("/update/apply", methods=["POST"])
def update_apply():
    if not update_state["available"]:
        return jsonify({"status": "nothing to update"}), 400
    threading.Thread(target=apply_update, daemon=True).start()
    return jsonify({"status": "started"})


# -------------------------------------------------------------------- seeds
# "Roll" opens the randomizer (an .exe, or on Linux a Steam desktop shortcut, Proton and all). The tracker watches the
# chosen seed folder and hands each new spoiler log to the dashboard, which loads it like Seed Select does.
import shlex

SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
app_window = None          # the pywebview window, for its file dialogs


def load_settings():
    try:
        with open(SETTINGS_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(**changes):
    s = load_settings()
    s.update(changes)
    with open(SETTINGS_FILE, "w") as f:
        json.dump(s, f, indent=1)
    return s


def pick(kind, directory="", file_types=()):
    """A file or folder dialog in the app window; None without a window or if cancelled."""
    if app_window is None:
        return None
    import webview
    dialog = webview.FOLDER_DIALOG if kind == "folder" else webview.OPEN_DIALOG
    try:
        got = app_window.create_file_dialog(dialog, directory=directory or "", file_types=tuple(file_types))
    except Exception as exc:
        print(f"[ SEEDS ] Dialog failed: {exc}")
        return None
    return got[0] if got else None


def _read_binary_vdf(data):
    """Steam's shortcuts.vdf (binary VDF): nested maps of strings and 32-bit numbers."""
    pos = 0

    def cstr():
        nonlocal pos
        end = data.index(b"\0", pos)
        s = data[pos:end].decode("utf-8", errors="replace")
        pos = end + 1
        return s

    def read_map():
        nonlocal pos
        out = {}
        while pos < len(data):
            kind = data[pos]
            pos += 1
            if kind == 0x08:
                return out
            key = cstr()
            if kind == 0x00:
                out[key] = read_map()
            elif kind == 0x01:
                out[key] = cstr()
            elif kind == 0x02:
                out[key] = int.from_bytes(data[pos:pos + 4], "little", signed=False)
                pos += 4
            else:
                raise ValueError(f"unknown VDF type {kind}")
        return out

    return read_map()


def steam_game_for(exe):
    """If this .exe is one of the user's non-Steam games in Steam, Steam's launch link for it, else None."""
    exe_norm = os.path.realpath(exe)
    homes = [os.path.expanduser(p) for p in ("~/.steam/steam", "~/.local/share/Steam",
                                             "~/.var/app/com.valvesoftware.Steam/.local/share/Steam")]
    for home in homes:
        userdata = os.path.join(home, "userdata")
        if not os.path.isdir(userdata):
            continue
        for user in os.listdir(userdata):
            vdf = os.path.join(userdata, user, "config", "shortcuts.vdf")
            try:
                with open(vdf, "rb") as f:
                    tree = _read_binary_vdf(f.read())
            except (OSError, ValueError):
                continue
            for entry in (tree.get("shortcuts") or {}).values():
                fields = {k.lower(): v for k, v in entry.items()}
                target = str(fields.get("exe", "")).strip().strip('"')
                if target and os.path.realpath(target) == exe_norm and "appid" in fields:
                    game_id = ((fields["appid"] & 0xFFFFFFFF) << 32) | 0x02000000
                    return f"steam://rungameid/{game_id}"
    return None


def launch_command(path):
    """How to open what was picked: an .exe (Windows directly; Linux through Steam if it's one of your non-Steam
    games there, else Wine), a .desktop shortcut (Steam's, run the way Steam would), or anything runnable."""
    if path.endswith(".desktop"):
        exec_line = ""
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith("Exec="):
                    exec_line = line[5:].strip()
                    break
        return [a for a in shlex.split(exec_line) if not (len(a) == 2 and a.startswith("%"))]
    if path.lower().endswith(".exe") and os.name != "nt":
        link = steam_game_for(path)
        if link:
            return ["steam", link] if shutil.which("steam") else ["xdg-open", link]
        if shutil.which("wine"):
            return ["wine", path]
        raise RuntimeError("Steam doesn't list this .exe as a non-Steam game, and Wine isn't installed. Add it to "
                           "Steam (Games › Add a Non-Steam Game), or pick its Steam desktop shortcut instead.")
    return [path]


def roll_seed():
    s = load_settings()
    path = s.get("randomizer")
    if not path or not os.path.exists(path):
        path = pick("file")
        if not path:
            return {"ok": False, "error": "Pick the randomizer (.exe, or a Steam desktop shortcut on Linux) in the app window."}
        s = save_settings(randomizer=path)
    try:
        cmd = launch_command(path)
        subprocess.Popen(cmd, cwd=os.path.dirname(path) or None, close_fds=True)
        print(f"[ SEEDS ] Opened the randomizer: {' '.join(cmd)}")
    except Exception as exc:
        return {"ok": False, "error": f"Couldn't open the randomizer: {exc}"}
    if not s.get("seed_folder"):
        return {"ok": True, "note": "Tip: set the seed folder so the tracker loads each new spoiler log by itself."}
    return {"ok": True}


def looks_like_spoiler(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return "Seed #:" in f.read(4096)
    except OSError:
        return False


def broadcast_raw(obj):
    if ws_loop is not None:
        asyncio.run_coroutine_threadsafe(_broadcast(json.dumps(obj)), ws_loop)


latest_spoiler = {"name": None, "text": None, "mtime": 0.0}

# ---- MD+: patch each new seed's ROM with the MD+ IPS that ships with the tracker (mdplus/psiv-mdplus.ips)
MDPLUS_IPS = os.path.join(BASE_DIR, "mdplus", "psiv-mdplus.ips")
ROM_EXTS = (".md", ".bin", ".gen", ".smd")
MAX_ROM = 0x400000


def ips_records(ips):
    """(offset, bytes) of each record of an IPS patch."""
    if ips[:5] != b"PATCH":
        raise ValueError("not an IPS patch")
    out, p = [], 5
    while ips[p:p + 3] != b"EOF":
        off = int.from_bytes(ips[p:p + 3], "big")
        size = int.from_bytes(ips[p + 3:p + 5], "big")
        p += 5
        if size == 0:
            size = int.from_bytes(ips[p:p + 2], "big")
            out.append((off, bytes([ips[p + 2]]) * size))
            p += 3
        else:
            out.append((off, ips[p:p + size]))
            p += size
    return out


def apply_ips(rom, ips):
    """Standard IPS: records of offset/size/data, RLE runs, and an optional truncation size after EOF."""
    if ips[:5] != b"PATCH":
        raise ValueError("not an IPS patch")
    out = bytearray(rom)
    p = 5
    while True:
        if ips[p:p + 3] == b"EOF":
            p += 3
            break
        off = int.from_bytes(ips[p:p + 3], "big")
        size = int.from_bytes(ips[p + 3:p + 5], "big")
        p += 5
        if size == 0:                                       # RLE run
            size = int.from_bytes(ips[p:p + 2], "big")
            chunk = bytes([ips[p + 2]]) * size
            p += 3
        else:
            chunk = ips[p:p + size]
            p += size
        if off + size > len(out):
            out.extend(b"\0" * (off + size - len(out)))
        out[off:off + size] = chunk
    if len(ips) >= p + 3:
        out = out[:int.from_bytes(ips[p:p + 3], "big")]
    return bytes(out)


def find_seed_rom(folder, spoiler_path):
    """The ROM the randomizer wrote with this spoiler log: same name start if possible, else the newest ROM written
    within two minutes of it."""
    stem = os.path.splitext(os.path.basename(spoiler_path))[0].lower()
    spoiler_time = os.path.getmtime(spoiler_path)
    best, best_score = None, None
    for entry in os.scandir(folder):
        name = entry.name.lower()
        if not entry.is_file() or not name.endswith(ROM_EXTS) or "(md+)" in name:
            continue
        age = abs(entry.stat().st_mtime - spoiler_time)
        if age > 120:
            continue
        rom_stem = os.path.splitext(name)[0]
        shared = len(os.path.commonprefix([rom_stem, stem]))
        score = (shared, -age)
        if best_score is None or score > best_score:
            best, best_score = entry.path, score
    return best


def patch_seed_for_mdplus(spoiler_path):
    """Returns a message for the dashboard."""
    folder = os.path.dirname(spoiler_path)
    rom_path = None
    for _ in range(10):                                     # the ROM may land a moment after the log
        rom_path = find_seed_rom(folder, spoiler_path)
        if rom_path:
            break
        time.sleep(1)
    if not rom_path:
        return "MD+: no ROM found next to the spoiler log, so nothing was patched."
    with open(rom_path, "rb") as f:
        rom = f.read()
    name = os.path.basename(rom_path)
    if len(rom) > MAX_ROM or rom[0x100:0x104] not in (b"SEGA", b" SEG"):
        return f"MD+: {name} doesn't look like a Mega Drive ROM, so it was left alone."
    with open(MDPLUS_IPS, "rb") as f:
        ips = f.read()
    records = ips_records(ips)
    if all(rom[o:o + len(b)] == b for o, b in records):
        return f"MD+: {name} already has MD+, nothing to do."
    for o, b in records:                      # the patch's own code goes into empty space: it must still be empty
        if len(b) >= 32 and o + len(b) <= len(rom) and rom[o:o + len(b)].strip(b"\x00").strip(b"\xff"):
            return f"MD+: {name} uses the space MD+ needs (another patch?), so it was left alone."
    patched = bytearray(apply_ips(rom, ips))
    # the patch carries the header checksum of the seed it was made from: set this ROM's own
    words = sum(int.from_bytes(patched[i:i + 2], "big") for i in range(0x200, len(patched) - 1, 2))
    patched[0x18E:0x190] = (words & 0xFFFF).to_bytes(2, "big")
    patched = bytes(patched)
    stem, ext = os.path.splitext(rom_path)
    out_path = f"{stem} (MD+){ext}"
    with open(out_path + ".part", "wb") as f:
        f.write(patched)
    os.replace(out_path + ".part", out_path)
    print(f"[ MD+ ] Patched {os.path.basename(rom_path)} -> {os.path.basename(out_path)}")
    return f"MD+: patched, play {os.path.basename(out_path)}"


def seed_folder_watcher():
    """Load each new spoiler log that appears in the seed folder (only ones written after the tracker started)."""
    seen = {}
    started = time.time()
    while True:
        folder = load_settings().get("seed_folder")
        if folder and os.path.isdir(folder):
            try:
                for entry in os.scandir(folder):
                    if not entry.is_file() or not entry.name.lower().endswith(".txt"):
                        continue
                    mtime = entry.stat().st_mtime
                    if seen.get(entry.path) == mtime:
                        continue
                    seen[entry.path] = mtime
                    if mtime < started or mtime <= latest_spoiler["mtime"]:
                        continue
                    time.sleep(0.5)                       # let the randomizer finish writing it
                    if not looks_like_spoiler(entry.path):
                        continue
                    with open(entry.path, encoding="utf-8", errors="replace") as f:
                        text = f.read()
                    latest_spoiler.update(name=entry.name, text=text, mtime=mtime)
                    print(f"[ SEEDS ] New spoiler log: {entry.name}")
                    broadcast_raw({"_spoiler": {"name": entry.name, "text": text}})
                    if load_settings().get("mdplus") and os.path.exists(MDPLUS_IPS):
                        try:
                            note = patch_seed_for_mdplus(entry.path)
                        except Exception as exc:
                            note = f"MD+: patching failed ({exc})"
                        broadcast_raw({"_note": note})
            except OSError:
                pass
        time.sleep(1.0)


@app.route("/seeds")
def seeds_info():
    s = load_settings()
    return jsonify({"randomizer": s.get("randomizer"), "seed_folder": s.get("seed_folder"),
                    "mdplus": bool(s.get("mdplus")), "can_pick": app_window is not None})


@app.route("/seeds/mdplus", methods=["POST"])
def seeds_mdplus():
    s = save_settings(mdplus=not load_settings().get("mdplus"))
    return jsonify({"mdplus": s["mdplus"]})


@app.route("/seeds/roll", methods=["POST"])
def seeds_roll():
    return jsonify(roll_seed())


@app.route("/seeds/pick-randomizer", methods=["POST"])
def seeds_pick_randomizer():
    path = pick("file")
    if path:
        save_settings(randomizer=path)
    return jsonify({"randomizer": load_settings().get("randomizer")})


@app.route("/seeds/pick-spoiler", methods=["POST"])
def seeds_pick_spoiler():
    """Seed Select in the app window: its own file dialog, opening in the seed folder."""
    if app_window is None:
        return jsonify({"can_pick": False})
    folder = load_settings().get("seed_folder") or ""
    path = pick("file", folder if os.path.isdir(folder) else "", ("Spoiler logs (*.txt)", "All files (*.*)"))
    if not path:
        return jsonify({"can_pick": True, "picked": False})
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as exc:
        return jsonify({"can_pick": True, "picked": False, "error": str(exc)})
    print(f"[ SEEDS ] Seed Select: {os.path.basename(path)}")
    return jsonify({"can_pick": True, "picked": True, "name": os.path.basename(path), "text": text})


@app.route("/seeds/pick-folder", methods=["POST"])
def seeds_pick_folder():
    from flask import request
    path = pick("folder") or (request.get_json(silent=True) or {}).get("path")
    if path and os.path.isdir(path):
        save_settings(seed_folder=path)
    return jsonify({"seed_folder": load_settings().get("seed_folder")})


# -------------------------------------------------------------------- app window
DASHBOARD_URL = f"http://{HTTP_HOST}:{HTTP_PORT}/"
WINDOW_FILE = os.path.join(DATA_DIR, "window.json")


def put_lua_next_to_app():
    """The .exe carries tracker.lua inside it; put a copy next to the .exe for BizHawk to load."""
    src, dst = os.path.join(BASE_DIR, "tracker.lua"), os.path.join(APP_DIR, "tracker.lua")
    if src != dst and os.path.exists(src):
        try:
            with open(src, "rb") as f:
                new = f.read()
            old = open(dst, "rb").read() if os.path.exists(dst) else None
            if old != new:
                with open(dst, "wb") as f:
                    f.write(new)
                print(f"[ MAIN ] Wrote {dst}")
        except OSError as exc:
            print(f"[ MAIN ] Couldn't write tracker.lua next to the app: {exc}")


def run_window():
    """The dashboard in its own window. Returns False if there's no window support here."""
    try:
        import webview
    except Exception as exc:
        print(f"[ WINDOW ] No app window ({exc}); open {DASHBOARD_URL} in a browser.")
        return False
    geo = {"width": 1280, "height": 820, "x": None, "y": None}
    try:
        with open(WINDOW_FILE) as f:
            geo.update({k: v for k, v in json.load(f).items() if k in geo})
    except (OSError, ValueError):
        pass
    global app_window
    window = app_window = webview.create_window("PSIV Auto-Tracker", DASHBOARD_URL, width=geo["width"], height=geo["height"],
                                   x=geo["x"], y=geo["y"], min_size=(800, 560), background_color="#000000")

    # Keep track of the size and place as they change. Asking the window for them while it closes can hang it
    # (on Linux the question waits for the window's own thread, which is busy closing).
    def resized(width, height):
        geo["width"], geo["height"] = width, height

    def moved(x, y):
        geo["x"], geo["y"] = x, y

    def remember(*_):
        try:
            with open(WINDOW_FILE, "w") as f:
                json.dump(geo, f)
        except Exception:
            pass
    window.events.resized += resized
    window.events.moved += moved
    window.events.closed += remember
    icon = os.path.join(BASE_DIR, "tracker.png")
    if not os.path.exists(icon):
        icon = os.path.join(BASE_DIR, "tracker.ico")
    try:
        # keep the page's saved data (checkmarks, notes) between runs
        webview.start(private_mode=False, storage_path=os.path.join(DATA_DIR, "webview"),
                      icon=icon if os.path.exists(icon) else None)
    except Exception as exc:
        print(f"[ WINDOW ] The app window failed ({exc}); open {DASHBOARD_URL} in a browser.")
        return False
    return True


def show_message(text):
    """A message the user sees even without a console: a small window if possible."""
    print(text)
    try:
        import webview
        webview.create_window("PSIV Auto-Tracker", html=f"<body style='background:#111;color:#eee;font:15px sans-serif;"
                              f"padding:20px'><pre style='white-space:pre-wrap'>{text}</pre></body>",
                              width=560, height=260)
        webview.start()
    except Exception:
        pass


def self_test():
    """For the build machine: start the relay, play a fake BizHawk at it, check the dashboard sees it."""
    from websockets.sync.client import connect
    import urllib.request
    # Hydrofoil, in Nalya, with a story flag on (a game with none set is the title screen, which is ignored)
    line = ",".join(["1"] + ["1"] + ["0"] * 100 + ["0"] * 32 + ["0", "1"] + ["0"] * 17) + ",3EF8"
    ok = False
    try:
        # first the default: tracker.lua writes the line to the temp file (once a second when nothing changes)
        for _ in range(80):
            with open(SAMPLE_FILE, "w") as f:
                f.write(line)
            time.sleep(0.1)
            if game_data.get("Hydrofoil") and game_data.get("Nalya_Entered"):
                break
        file_ok = bool(game_data.get("Hydrofoil") and game_data.get("Nalya_Entered"))
        print(f"[ SELFTEST ] BizHawk file path: {'ok' if file_ok else 'FAILED'}")
        os.remove(SAMPLE_FILE)
        time.sleep(FILE_FRESH + 0.5)
        perform_reset()
        time.sleep(0.5)
        # then the way BizHawk's socket functions send: "<length> <line>\n" over TCP
        with socket.create_connection((WS_HOST, LUA_PORT), timeout=10) as s:
            for _ in range(80):
                msg = (line + "\n").encode()
                s.sendall(str(len(msg)).encode() + b" " + msg)
                time.sleep(0.1)
                if game_data.get("Hydrofoil") and game_data.get("Nalya_Entered"):
                    ok = True
                    break
        print(f"[ SELFTEST ] BizHawk socket path: {'ok' if ok else 'FAILED'}")
        sock_ok, ok = ok, False
        perform_reset()
        time.sleep(0.5)
        with connect(f"ws://{WS_HOST}:{WS_PORT}", open_timeout=10) as game:
            for _ in range(80):                       # 8 s: the 3 s warmup, then the settle
                game.send(line + ":0084")             # newer tracker.lua: the map number too (Zio's Fort 1F)
                time.sleep(0.1)
                if game_data.get("Hydrofoil") and game_data.get("Nalya_Entered") and game_data.get("ZioFort_Entered"):
                    ok = True
                    break
        page = urllib.request.urlopen(DASHBOARD_URL, timeout=10)
        pic = urllib.request.urlopen(DASHBOARD_URL + "images/hydrofoil.png", timeout=10)
        print(f"[ SELFTEST ] WebSocket path: {'ok' if ok else 'FAILED'}")
        ok = ok and sock_ok and file_ok and page.status == 200 and pic.status == 200
    except Exception as exc:
        print(f"[ SELFTEST ] {exc}")
        ok = False
    order = ["v1.2.0", "v1.3.0-beta6", "v1.3.0-beta7", "v1.3.0-beta10", "v1.3.0", "v1.3.1", "v1.10.0", "v2.0.0"]
    keys = [version_key(v) for v in order]
    versions_ok = all(a < b for a, b in zip(keys, keys[1:])) and version_key("dev") is None
    print(f"[ SELFTEST ] Version order: {'ok' if versions_ok else 'FAILED'} (this build: {APP_VERSION})")
    ok = ok and versions_ok
    print(f"[ SELFTEST ] {'PASS' if ok else 'FAIL'}")
    return ok


# -------------------------------------------------------------------- main
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PSIV Auto-Tracker relay for BizHawk or RetroArch")
    parser.add_argument("--check", action="store_true", help="read RetroArch's RAM once, print it, and exit")
    parser.add_argument("--no-window", action="store_true", help="no app window: use the dashboard in a browser")
    parser.add_argument("--selftest", action="store_true", help="test the relay with a fake game, then exit")
    parser.add_argument("--after-update", metavar="OLD_VERSION", help=argparse.SUPPRESS)
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    args = parser.parse_args()
    if args.version:
        print(APP_VERSION)
        sys.exit(0)
    if args.after_update:
        update_state["updated_from"] = args.after_update
        threading.Thread(target=cleanup_after_update, daemon=True).start()
    if args.check:
        run_check()
        sys.exit(0)

    # Stop early with a clear message if another program holds our ports (just after an update, give the old copy
    # a few seconds to let go of them)
    for _attempt in range(30 if args.after_update else 1):
        busy = []
        for host, port in ((WS_HOST, WS_PORT), (WS_HOST, LUA_PORT), (HTTP_HOST, HTTP_PORT)):
            probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind((host, port))
            except OSError:
                busy.append(port)
            finally:
                probe.close()
        if not busy:
            break
        time.sleep(0.5)
    if busy:
        ports = " and ".join(str(p) for p in busy)
        msg = (f"Port {ports} is already in use by another program.\n\n"
               "Usually that's the tracker already running (maybe an older version). Close it, then start this again.")
        if args.selftest or args.no_window:
            print("[ ERROR ] " + msg)
        else:
            show_message(msg)
        sys.exit(1)

    put_lua_next_to_app()
    print(f"[ MAIN ] PSIV Auto-Tracker {APP_VERSION}")
    if not args.selftest:
        threading.Thread(target=check_for_update, daemon=True).start()
    threading.Thread(target=retroarch_ram_watcher, daemon=True).start()
    threading.Thread(target=sample_file_watcher, daemon=True).start()
    threading.Thread(target=seed_folder_watcher, daemon=True).start()
    threading.Thread(target=watchdog, daemon=True).start()
    threading.Thread(target=run_ws_server, daemon=True).start()
    threading.Thread(
        target=lambda: app.run(host=HTTP_HOST, port=HTTP_PORT, threaded=True),
        daemon=True,
    ).start()
    print("[ MAIN ] Relay running. BizHawk: run tracker.lua. RetroArch: turn on Network Commands.", flush=True)
    print(f"[ MAIN ] Dashboard: {DASHBOARD_URL}", flush=True)

    if args.selftest:
        time.sleep(2)
        os._exit(0 if self_test() else 1)

    if args.no_window or not run_window():
        if not args.no_window:
            import webbrowser
            webbrowser.open(DASHBOARD_URL)          # no app window here: the dashboard in a browser instead
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n[ SHUTDOWN ] Exiting gracefully...")
    os._exit(0)
