"""Find the timer's auto start / auto stop addresses from ramsnap.lua's snapshots.

    python ramfind.py [folder]        (default: your temp folder)

Reads psiv_snaps.txt there. Labels: before, started, alive, dying, other, wpbefore, wpfight, wpafter, rebefore, refight, reafter.
"""
import os, sys, tempfile

folder = sys.argv[1] if len(sys.argv) > 1 else tempfile.gettempdir()
snaps = {}
for line in open(os.path.join(folder, "psiv_snaps.txt"), encoding="utf-8"):
    name, label, frame = line.rstrip("\n").split("\t")
    path = os.path.join(folder, name)
    if os.path.exists(path):
        snaps.setdefault(label, []).append((int(frame), open(path, "rb").read()))
for v in snaps.values():
    v.sort()
print("snapshots:", {k: len(v) for k, v in snaps.items()})
A = lambda off: 0xFF0000 + off

def bytes_that_flip(before, after, others=()):
    """Bytes with one value in every 'before' snapshot and another in every 'after' one."""
    out = []
    for i in range(0x10000):
        b = {s[i] for _, s in before}
        a = {s[i] for _, s in after}
        if len(b) == 1 and len(a) == 1 and b != a:
            score = 2 if all(s[i] in b for _, s in others) else 1
            out.append((score, i, b.pop(), a.pop()))
    return sorted(out, key=lambda x: (-x[0], x[1]))

if snaps.get("alive") and snaps.get("dying"):
    alive, dying = snaps["alive"], snaps["dying"]
    print("\n== final boss HP: a word that goes down while it's alive and is 0 once it's dying")
    hits = []
    for i in range(0, 0x10000 - 1, 2):
        vals = [int.from_bytes(s[i:i + 2], "big") for _, s in alive]
        if all(v > 0 for v in vals) and all(x >= y for x, y in zip(vals, vals[1:])) and vals[0] > vals[-1] \
                and all(int.from_bytes(s[i:i + 2], "big") == 0 for _, s in dying):
            hits.append((A(i), vals))
    for addr, vals in hits[:20]:
        print(f"  {addr:#08x}  alive: {vals}  dying: 0")
    if not hits:
        print("  none (take 3+ 'alive' snapshots as its HP drops)")
    print("\n== bytes that change once it's dying (score 2 = unchanged in 'other' battles, so it's about this boss)")
    for score, i, b, a in bytes_that_flip(alive, dying, snaps.get("other", []))[:25]:
        print(f"  {A(i):#08x}  alive {b:#04x} -> dying {a:#04x}  score {score}")

if snaps.get("before") and snaps.get("started"):
    print("\n== bytes that change when a new game starts")
    for score, i, b, a in bytes_that_flip(snaps["before"], snaps["started"])[:25]:
        print(f"  {A(i):#08x}  before {b:#04x} -> started {a:#04x}")


def flag_bits(before, after, name, fight=()):
    """Flag bits (0xFFF100-0xFFF164, what the tracker reads) that are off before the boss and on after it.
    With 'fight' snapshots (taken during the battle), says which turn on when the fight starts and which at the kill."""
    print(f"\n== {name}: flag bits that switch on when the boss is beaten")
    found = False
    for off in range(0xF100, 0xF165):
        for bit in range(8):
            m = 1 << bit
            if all(not s[off] & m for _, s in before) and all(s[off] & m for _, s in after):
                found = True
                when = ""
                if fight:
                    on = [bool(s[off] & m) for _, s in fight]
                    when = "  <- fight starts" if all(on) else "  <- BOSS KILLED" if not any(on) else "  (mixed)"
                print(f"  {A(off):#08x} bit {bit} (mask {m:#04x})  tracker: parts[{off - 0xF100 + 1}] & {m:#04x}{when}")
    if not found:
        print("  none in the flag area; other bytes that changed:")
        for _, i, b, a in bytes_that_flip(before, after)[:15]:
            print(f"  {A(i):#08x}  {b:#04x} -> {a:#04x}")

for pre, mid, post, name in (("wpbefore", "wpfight", "wpafter", "Weapon Plant"),
                              ("rebefore", "refight", "reafter", "Reshel")):
    if snaps.get(pre) and snaps.get(post):
        flag_bits(snaps[pre], snaps[post], name, snaps.get(mid, []))
