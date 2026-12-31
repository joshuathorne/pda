"""Generate pda_loadout_tree.txt (BASE;UPGRADE;KIND) from PB source for the LOADOUT tab.

Run: python tools/make_loadout_tree.py [path/to/pb.pk3 [ADDON ...]]
  (default: the newest staging pk3 under Mods/Project Brutality, then make_equipment.py's ADDON_GLOBS). An ADDON's
  weapons and upgrades join PB's (Project Brutality Extended); LOADOUT drops a row whose class does not resolve.
"""

import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from make_equipment import Stack, find_addons, strip_comments, token_upgrades  # noqa: E402
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "pda_loadout_tree.txt")

SCAN_EXT = (".zs", ".zsc", ".zc", ".txt", ".dec")

# Class/actor header; each block runs to the next header.
HEAD = re.compile(r"(?im)^[ \t]*(?:actor|class)\s+(\w+)\s*:\s*(\w+)")

# replaces: PB_TakeIfUpgrade zeroes the old weapon (BaseWeapon_Functions.zsc:445).
DOWNGRADE = re.compile(r'(?i)PB_WeaponBase\.(?:Downgrade|UnUpgraded)\s+"(\w+)"')
TAKEIF = re.compile(r'(?i)PB_TakeIfUpgrade\s*\(\s*"(\w+)"')
# dual: detected from code; MaxAmount misleads (the axe holds 4 to throw).
DUALSIG = re.compile(r"(?i)PB_CanDualWield|A_CheckAkimbo|akimboMode")
GRANTS = re.compile(r'(?i)A_(?:Give|Set)Inventory\s*\(\s*"(\w+)"')
SLOTS = re.compile(r"(?i)Player\.WeaponSlot\s+\d+\s*,([^;]*);")

def find_pk3():
    pool = glob.glob(os.path.join(ROOT, "..", "..", "..", "Mods",
                                  "Project Brutality", "*.pk3"))
    staging = [p for p in pool if "staging" in os.path.basename(p).lower()]
    pool = staging or pool
    return max(pool, key=os.path.getmtime) if pool else None

def sources(z):
    for n in z.namelist():
        if not n.lower().endswith(SCAN_EXT):
            continue
        try:
            yield n, z.read(n).decode("latin-1")
        except Exception:
            continue

def roster(z):
    """Return lowercased name -> PB spelling for every Player.WeaponSlot weapon (PB spells some two ways), PB's
    player and an add-on's player class (PBX_PlayerPawn), whose commented-out slot lines stay out."""
    out = {}
    for n, t in sources(z):
        mine = n.lower().endswith(("zsplayer.zsc", "zsplayer.zs"))
        if not (mine or z.addon(n)):
            continue
        if not mine:
            t = strip_comments(t)
        for m in SLOTS.finditer(t):
            for w in re.findall(r'"([^"]+)"', m.group(1)):
                out[w.lower()] = w
    return out

def blocks(t):
    heads = list(HEAD.finditer(t))
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(t)
        yield h.group(1), h.group(2), t[h.end():end]

def ammo(z):
    """Return the lowercased name of every class that descends from Ammo."""
    parent = {}
    for _n, t in sources(z):
        for cls, up, _body in blocks(t):
            parent.setdefault(cls.lower(), up.lower())

    out = set()
    for cls in parent:
        up, seen = cls, set()
        while up in parent and up not in seen:
            seen.add(up)
            up = parent[up]
        if up == "ammo":
            out.add(cls)
    return out

def links(z):
    slot = roster(z)
    plain = set(slot) | ammo(z)
    rows, skipped = set(), []

    for n, t in sources(z):
        for cls, parent, body in blocks(t):
            if cls.lower() in slot:
                for m in list(DOWNGRADE.finditer(body)) + list(TAKEIF.finditer(body)):
                    base = slot.get(m.group(1).lower())
                    if base and base.lower() != cls.lower():
                        rows.add((base, slot[cls.lower()], "replaces"))

            if cls.lower() in slot and DUALSIG.search(body):
                rows.add((slot[cls.lower()], "", "dual"))

            # pickup: a PB_UpgradeItem joined to the first slotted weapon it grants.
            # gun: one that grants only weapons and ammo.
            if parent.lower() == "pb_upgradeitem":
                given = [g.lower() for g in GRANTS.findall(body)]
                weapon = next((slot[g] for g in given if g in slot), "")
                if weapon:
                    rows.add((weapon, cls, "gun" if plain.issuperset(given) else "pickup"))
                else:
                    skipped.append((cls, "grants no slotted weapon"))

    # An add-on's upgrades below its own base class, which names the token in a property (PBX's CSSG shells).
    got, _why = token_upgrades(z, slot)
    rows.update((weapon, cls, "pickup") for weapon, cls, _tok, _tag, _spr in got)

    return sorted(rows), skipped

def main():
    args = sys.argv[1:]
    pk3 = args[0] if args else find_pk3()
    if not pk3 or not os.path.exists(pk3):
        sys.exit("no PB pk3 found - pass its path")
    addons = args[1:] if args else find_addons()
    for a in addons:
        if not os.path.exists(a):
            sys.exit("no add-on archive %s" % a)

    z = Stack(pk3, addons)
    rows, skipped = links(z)

    kinds = {k for _b, _c, k in rows}
    if kinds != {"replaces", "pickup", "gun", "dual"}:
        sys.exit("parsed kinds %s - expected all four; the source has moved" % sorted(kinds))

    with open(OUT, "w", newline="\n") as f:
        f.write("# Generated by tools/make_loadout_tree.py from %s\n" % z.label())
        f.write("# Do not edit - rerun the tool.\n")
        f.write("# BASE;UPGRADE;KIND   KIND is replaces, pickup, gun, or dual (no UPGRADE)\n")
        for r in rows:
            f.write(";".join(r) + "\n")

    print("wrote %s: %d links" % (OUT, len(rows)))
    for r in rows:
        print("  %-18s <- %-24s %s" % r)
    for cls, why in skipped:
        print("  skipped %s: %s" % (cls, why))

if __name__ == "__main__":
    main()
