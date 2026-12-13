-- PSIV RAM snapshots: saves the game's work RAM (64 KB) at moments you pick, so tools/ramfind.py can find the
-- addresses for the timer's auto start and auto stop. Run it in BizHawk's Lua Console next to tracker.lua.
-- Files go to your temp folder: psiv_snap_<n>_<label>.bin, listed in psiv_snaps.txt.

local dir = os.getenv("TEMP") or os.getenv("TMP") or os.getenv("TMPDIR") or "/tmp"
local sep = package.config:sub(1, 1)
local count = 0
do  -- carry on numbering after snapshots already taken, so new ones don't overwrite them
    local idx = io.open(dir .. sep .. "psiv_snaps.txt", "r")
    if idx then for _ in idx:lines() do count = count + 1 end idx:close() end
end

local function read_ram()
    local ok, t = pcall(memory.read_bytes_as_array, 0, 0x10000, "68K RAM")
    if not ok or t == nil then t = memory.read_bytes_as_array(0xFF0000, 0x10000, "M68K BUS") end
    return t
end

local function snap(label)
    local t = read_ram()
    local first = (t[0] ~= nil) and 0 or 1
    count = count + 1
    local name = string.format("psiv_snap_%02d_%s.bin", count, label)
    local f = assert(io.open(dir .. sep .. name, "wb"))
    for i = first, first + 0xFFFF, 4096 do
        local chunk = {}
        for j = i, math.min(i + 4095, first + 0xFFFF) do chunk[#chunk + 1] = t[j] end
        f:write(string.char(table.unpack(chunk)))
    end
    f:close()
    local idx = assert(io.open(dir .. sep .. "psiv_snaps.txt", "a"))
    idx:write(string.format("%s\t%s\t%d\n", name, label, emu.framecount()))
    idx:close()
    print(string.format("Saved #%d %-8s frame %d -> %s", count, label, emu.framecount(), dir .. sep .. name))
end

local form = forms.newform(300, 470, "PSIV RAM snapshots")
local y = 10
local function btn(caption, label)
    forms.button(form, caption, function() snap(label) end, 10, y, 270, 30)
    y = y + 36
end
btn("Before start (title / menu)", "before")
btn("Just started (new game)", "started")
btn("Final boss alive", "alive")
btn("Final boss dying", "dying")
btn("Other battle", "other")
btn("Weapon Plant: before the boss", "wpbefore")
btn("Weapon Plant: in the fight", "wpfight")
btn("Weapon Plant: boss beaten", "wpafter")
btn("Reshel: before the boss", "rebefore")
btn("Reshel: in the fight", "refight")
btn("Reshel: boss beaten", "reafter")
print("PSIV RAM snapshots: ready. Files go to " .. dir)

while true do emu.frameadvance() end
