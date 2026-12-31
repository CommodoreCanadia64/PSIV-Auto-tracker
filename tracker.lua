memory.usememorydomain("M68K BUS")

local event_flags_start = 0xFFF100 
local chest_flags_start = 0xFFF120 
local world_index_addr   = 0xFFF400 
local inventory_start    = 0xFFF410
local map_pointer_addr   = 0xFFECFA
local map_index_addr     = 0xFFEC28   -- Field_Map_Index: the game's map number (which town, house or dungeon floor)
local event_index_addr   = 0xFFECA8   -- Event_Index: $8021 once the ending runs (stops the timer)
local game_mode_addr     = 0xFFEF00   -- Game_Mode_Index: $14 = in a battle (run stats)
local party_slots_addr   = 0xFFF40A   -- Current_Party_Slots: 5 character IDs, $FF = empty
local char_stats_addr    = 0xFFF500   -- Character_Stats: $80 bytes per character ID
local enemy_id_addr      = 0xFF41F7   -- battle: the first enemy's ID (the final boss is 0x87)
local enemy_hp_addr      = 0xFF420E   -- battle: the first enemy's HP, signed (goes below 0 on overkill)
local enemy_max_addr     = 0xFF4210   -- battle: the first enemy's max HP
local enemy1_move_addr   = 0xFF4565   -- battle: the move the first enemy is using (Fighter_Enemy_1 + ability, low byte)
local CANCELING          = 0x69       -- PD3's Canceling, the only enemy move with this ID


local character_equip_slots = {
    0xFFF54C, 0xFFF54D, 0xFFF54E, 0xFFF54F,  -- Chaz
    0xFFF5CC, 0xFFF5CD, 0xFFF5CE, 0xFFF5CF,  -- Alys
    0xFFF64C, 0xFFF64D, 0xFFF64E, 0xFFF64F,  -- Hahn
    0xFFF6CC, 0xFFF6CD, 0xFFF6CE, 0xFFF6CF,  -- Rune 
    0xFFF74C, 0xFFF74D, 0xFFF74E, 0xFFF74F,  -- Gryz
    0xFFF7CC, 0xFFF7CD, 0xFFF7CE, 0xFFF7CF,  -- Rika
    0xFFF84C, 0xFFF84D, 0xFFF84E, 0xFFF84F,  -- Demi
    0xFFF8CC, 0xFFF8CD, 0xFFF8CE, 0xFFF8CF,  -- Wren
    0xFFF94C, 0xFFF94D, 0xFFF94E, 0xFFF94F,  -- Raja
    0xFFF9CC, 0xFFF9CD, 0xFFF9CE, 0xFFF9CF,  -- Kyra
    0xFFFA4C, 0xFFFA4D, 0xFFFA4E, 0xFFFA4F   -- Seth
}

-- Hands the game state to the tracker app.
-- Default: a small file in the system's temp folder (/tmp on Linux, %TEMP% on Windows), written only when something
-- in the game changes, plus a "still here" write once a second. It works on any BizHawk with no extra setup.
--
-- Optional: BizHawk's socket connection instead of the file. It only works when BizHawk is STARTED with
--   --socket_ip=127.0.0.1 --socket_port=8766
-- (without those, BizHawk crashes the moment a script touches its socket functions). To use it, start BizHawk that
-- way and set USE_SOCKET to true.
local USE_SOCKET  = false
local SEND_EVERY  = 6      -- frames between reads of the game: 10 a second at 60 fps
local ALIVE_EVERY = 60     -- frames between "still here" writes when nothing changed: once a second

local temp = (os and os.getenv and (os.getenv("TEMP") or os.getenv("TMP") or os.getenv("TMPDIR"))) or "/tmp"
local sep = package and package.config and package.config:sub(1, 1) or "/"
local SAMPLE_FILE = temp .. sep .. "psiv_tracker.txt"

local last_out, last_write = nil, -1000

-- The final boss: watched every frame, so the frame its HP drops to 0 (the death animation, where the official timing
-- stops) is never missed between reads. Profound Darkness's forms are 0x85, 0x86 and 0x87; the last one counts.
local final_kills = 0          -- how many times it has fallen since the script started; the app stops on a change
local boss_was_alive = false
-- PD3's Canceling: counted each time its move becomes Canceling (it never picks the same move slot twice in a row)
local pd3_cancels = 0
local pd3_last_move = nil
local was_open = false

local function send(line)
    if USE_SOCKET then
        local ok = pcall(comm.socketServerSend, line .. "\n")
        if ok ~= was_open then
            was_open = ok
            print(ok and "PSIV tracker: connected to the tracker app (socket)" or "PSIV tracker: tracker app not reachable, retrying...")
        end
        return
    end
    local now = emu.framecount()
    if line == last_out and now - last_write < ALIVE_EVERY then return end
    local f = io.open(SAMPLE_FILE, "w")
    if f then
        f:write(line)
        f:close()
        last_out, last_write = line, now
    end
end

print("PSIV tracker: running" .. (USE_SOCKET and " (socket to 127.0.0.1:8766)" or (", sharing the game through " .. SAMPLE_FILE))
      .. ". Start the tracker app if it isn't running.")

local IDs = {
    amber = 0x8A, hydro = 0x98, digger = 0x97, sword = 0x77, 
    aero = 0x8F, alsh = 0x8D, torch = 0x8E, wand = 0x39,
    sapphire = 0x91, plate = 0x9A, vahal = 0x99, machine = 0x94, mantle = 0x3A,
    p_ring = 0x9B, m_ring = 0x9C, d_ring = 0x9D, r_ring = 0x9E, a_ring = 0x9F, mahlay = 0xA0
}

while true do
  local force = false
  local boss_id = memory.read_u8(enemy_id_addr)
  if boss_id == 0x87 then      -- the last form; armed only once it has HP of its own (a form change writes the ID first)
    local boss_hp = memory.read_s16_be(enemy_hp_addr)
    if boss_hp > 0 then
      boss_was_alive = true
    elseif boss_was_alive then
      final_kills = final_kills + 1
      boss_was_alive = false
      force = true             -- send this frame
      print("PSIV tracker: the final boss fell")
    end
  else
    boss_was_alive = false
  end
  if boss_id == 0x87 then
    local move = memory.read_u8(enemy1_move_addr)
    if pd3_last_move ~= nil and move ~= pd3_last_move and move == CANCELING then
      pd3_cancels = pd3_cancels + 1
      force = true
      print("PSIV tracker: PD3 cast Canceling (" .. pd3_cancels .. ")")
    end
    pd3_last_move = move
  else
    pd3_last_move = nil
  end
  if force or emu.framecount() % SEND_EVERY == 0 then
    local res = { amber=0, hydro=0, digger=0, sword=0, aero=0, alsh=0, torch=0, wand=0, 
                  sapphire=0, plate=0, vahal=0, machine=0, mantle=0, p_ring=0, m_ring=0, 
                  d_ring=0, r_ring=0, a_ring=0, mahlay=0 }
    
    -- 1. Check Standard Shared Inventory
    for i = inventory_start, inventory_start + 39 do
        local val = memory.read_u8(i)
        for name, id in pairs(IDs) do
            if val == id then
                if name == "amber" then res.amber = res.amber + 1 else res[name] = 1 end
            end
        end
    end

    -- 2. Scan Character Equipment Slots 
    for _, addr in ipairs(character_equip_slots) do
        local val = memory.read_u8(addr)
        for name, id in pairs(IDs) do
            if name ~= "amber" and val == id then
                res[name] = 1
            end
        end
    end

    local q_flags = {}
    for i = 0, 100 do q_flags[i+1] = memory.read_u8(event_flags_start + i) end

    local c_flags = {}
    for i = 0, 31 do c_flags[i+1] = memory.read_u8(chest_flags_start + i) end

    local world = memory.read_u8(world_index_addr)
    local map_pointer = memory.read_u16_be(map_pointer_addr)
    local map_index = memory.read_u16_be(map_index_addr)
    local event_index = memory.read_u16_be(event_index_addr)
    local game_mode = memory.read_u16_be(game_mode_addr)
    -- The party: "id.level.hp.maxhp.status.tp.maxtp" per member, "/" between them
    local party = {}
    for i = 0, 4 do
        local id = memory.read_u8(party_slots_addr + i)
        if id < 0x80 then
            local base = char_stats_addr + id * 0x80
            local member = {id, memory.read_u16_be(base + 0x08), memory.read_u16_be(base + 0x0E),
                memory.read_u16_be(base + 0x10), memory.read_u8(base + 0x16), memory.read_u16_be(base + 0x12),
                memory.read_u16_be(base + 0x14)}
            -- STR, MNT, AGI, DEX, attack, defence, magic defence: with equipment, then in battle; then the gear
            for _, o in ipairs({0x19, 0x1C, 0x1F, 0x22}) do member[#member + 1] = memory.read_u8(base + o) end
            for _, o in ipairs({0x24, 0x28, 0x2C}) do member[#member + 1] = memory.read_u16_be(base + o) end
            for _, o in ipairs({0x1A, 0x1D, 0x20, 0x23}) do member[#member + 1] = memory.read_u8(base + o) end
            for _, o in ipairs({0x26, 0x2A, 0x2E}) do member[#member + 1] = memory.read_u16_be(base + o) end
            for o = 0x4C, 0x4F do member[#member + 1] = memory.read_u8(base + o) end
            party[#party + 1] = table.concat(member, ".")
        end
    end

    local enemy_id = memory.read_u8(enemy_id_addr)
    local enemy_hp = memory.read_s16_be(enemy_hp_addr)
    local enemy_max = memory.read_u16_be(enemy_max_addr)

    local out = string.format("%d,%s,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%04X:%04X:%04X:%d:%02X:%s:%d:%d.%d",
        world,
        table.concat(q_flags, ","),
        table.concat(c_flags, ","),
        res.amber, res.hydro, res.digger, res.sword, res.aero, res.alsh, res.torch,
        res.wand, res.sapphire, res.plate, res.vahal, res.machine, res.mantle,
        res.p_ring, res.m_ring, res.d_ring, res.r_ring, res.a_ring, res.mahlay,
        enemy_id, enemy_hp, enemy_max,
        map_pointer, map_index, event_index, final_kills, game_mode, table.concat(party, "/"), pd3_cancels,
        memory.read_u16_be(0xFFC030), memory.read_u16_be(0xFFC034))   -- the lead character's X and Y (dungeon maps)
    send(out)
  end
    emu.frameadvance()
end
