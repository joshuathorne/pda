"""Generate pda_magazines.txt (WEAPON;MAGAZINE;RESERVE;SIZE): the weapons whose own code reloads one of their ammo
types from the other. NEW GAME fills such a magazine when it gives the weapon (PDA_NewGameGrants.LoadMagazines); a
plain give leaves it empty. ARMORY names RESERVE as the weapon's ammo and shows SIZE as its magazine (CSH_Armory).

A row is written when a weapon's code (its block or an ancestor's) both gives its MAGAZINE ammo and takes its
RESERVE ammo, A_GiveInventory("MAGAZINE") and A_TakeInventory("RESERVE"), as Ashes' reload loops do
(Actors/Weapons/Revolver.txt, ReloadLoop).

SIZE is where the reload stops (size(); Ashes' Revolver.txt: revolverLoaded 6). Variants share their magazine
class, whose MaxAmount is the largest variant's, so the class cannot give it. Empty when the code shows none.

A weapon in METERS is skipped: its second ammo holds a charge or a count its reload does not fill.

Run: python tools/make_magazines.py [archive ...]   (default: the conversions and the weapon mods under
E:/M.Doom/Mods, DEFAULT)
"""

import glob
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "pda_magazines.txt")
MODS = os.path.join(ROOT, "..", "..", "..", "Mods")

DEFAULT = ["Ashes/Ashes2063Enriched2_23.pk3", "Ashes/AshesAfterglow1_10.pk3",
           "Brutal Wolfenstein/Brutal Wolfenstein 7.0 - Final.pk3", "Doom 64 - Unseen Evil/D64UnseenEvil-v1.0.3.pk3",
           "Siren/Siren - Episode One.pk3", "Total Chaos/totalchaos.pk3",
           # The weapon mods over Doom, as tools/games.py names them.
           "Russian Overkill/russian-overkill-c984fe7d.pk3", "Guncaster/the-guncaster-5f44fc75.pk3",
           "Trailblazer/the-trailblazer-a7b7d68a.pk3", "Painslayer/painslayer-a6e338d4.pk3",
           "MetaDoom/metadoom-dev-638444f1.pk3", "Hideous Destructor/hideousdestructor-2e4e6867.pk3",
           "Beautiful Doom/beautiful-doom-96fcd0ce.pk3"]

# Weapons whose second ammo the code gives and takes like a magazine and which holds a charge or a count the
# weapon builds itself (Russian Overkill, zscript/Weapons/...): NEW GAME leaves it as the weapon's code sets it.
# ARMORY's MAGAZINE for them is the `MAGAZINE;-` line in tools/armory_games.txt.
METERS = {
    "mutilator": "Set 2/Mutilator/Weapon.zsc:51, :181-221: MutilatorCounter, a charge Alt builds and the blast clears",
    "powercube": "Set 3/Powercube/Weapon.zsc:57, :90-99: CubeAmmo refills by itself; Reload loads nothing into it",
    "pushka": "Set 1/Pushka/Weapon.zsc:41, :172: PushkaBurst, a burst count Reload sets with no shell taken",
    "stachanov": "Set 1/Stachanov/Weapon.zsc:52, :255-259: MinibeliskCharge, built 8 cells at a time while charging",
    "violator": "Set 3/Violator/Weapon.zsc:67, :213-225, :293-295: ViolatorCharge, built and spent by the firestorm",
}

SCAN_EXT = (".zs", ".zsc", ".zc", ".txt", ".dec")
DECORATE = re.compile(r"(?i)(^|/)(decorate|zscript)")

HEAD = re.compile(r"(?im)^[ \t]*(?:actor|class)\s+(\w+)\s*:\s*(\w+)")
AMMO1 = re.compile(r'(?i)Weapon\.AmmoType1?\s+"?(\w+)"?')
AMMO2 = re.compile(r'(?i)Weapon\.AmmoType2\s+"?(\w+)"?')
GIVE = re.compile(r'(?i)A_GiveInventory\s*\(\s*"(\w+)"')
TAKE = re.compile(r'(?i)A_TakeInventory\s*\(\s*"(\w+)"')
CHECK = re.compile(r'(?i)A_JumpIfInventory\s*\(\s*"(\w+)"\s*,\s*(\d+)\s*,\s*"(\w+)"')
RELOAD = re.compile(r"(?im)^[ \t]*Reload[ \t]*:")
COMMENTS = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)


def texts(path):
    """(name, text) of every script file in an archive, a directory or a loose lump."""
    if os.path.isdir(path):
        for base, _, files in os.walk(path):
            for f in files:
                p = os.path.join(base, f)
                if f.lower().endswith(SCAN_EXT) or DECORATE.search(f):
                    yield p, open(p, encoding="latin-1").read()
        return
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.lower().endswith(SCAN_EXT) or DECORATE.search(n):
                yield n, z.read(n).decode("latin-1")


def classes(paths):
    """{class lower: (name, parent lower, block text)}; a later archive's definition wins, as at load."""
    out = {}
    for path in paths:
        for _, text in texts(path):
            text = COMMENTS.sub("", text)
            heads = list(HEAD.finditer(text))
            for i, m in enumerate(heads):
                end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
                out[m.group(1).lower()] = (m.group(1), m.group(2).lower(), text[m.start():end])
    return out


def chain(cls, table):
    """The block texts of a class and its scanned ancestors, nearest first."""
    seen, blocks = set(), []
    while cls in table and cls not in seen:
        seen.add(cls)
        name, parent, block = table[cls]
        blocks.append(block)
        cls = parent
    return blocks


def first(pattern, blocks):
    for b in blocks:
        m = pattern.search(b)
        if m:
            return m.group(1)
    return None


def rows(table):
    found = {}
    for key, (name, _, _) in table.items():
        blocks = chain(key, table)
        a1, a2 = first(AMMO1, blocks), first(AMMO2, blocks)
        if not a1 or not a2 or a1.lower() == a2.lower():
            continue
        given = {g.lower() for b in blocks for g in GIVE.findall(b)}
        taken = {t.lower() for b in blocks for t in TAKE.findall(b)}
        ways = [(mag, res) for mag, res in ((a1, a2), (a2, a1)) if mag.lower() in given and res.lower() in taken]
        if ways and key in METERS:
            print("skipped %s: %s" % (name, METERS[key]))
        elif len(ways) == 1:
            mag, res = ways[0]
            found[name] = (mag, res, size(mag, blocks))
        elif ways:
            # Moving rounds both ways names no magazine.
            print("skipped %s: its code moves %s and %s both ways" % (name, a1, a2))
    return found


def size(mag, blocks):
    """Where the reload stops, as a string: the largest N of a MAGAZINE check that jumps to a ready state, from the
    Reload label on, in the nearest block that has one (Brutal Wolfenstein's MP40Akimbo: 64 to "RealReady"; its idle
    states check 1). N 0 means full, the class's MaxAmount, so it gives "": as does no such check."""
    for b in blocks:
        at = RELOAD.search(b)
        if not at:
            continue
        stops = [int(n) for cls, n, label in CHECK.findall(b[at.start():])
                 if cls.lower() == mag.lower() and int(n) > 0 and "ready" in label.lower()]
        if stops:
            return str(max(stops))
    return ""


def main(args):
    paths = args or [os.path.normpath(os.path.join(MODS, p)) for p in DEFAULT]
    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        sys.exit("missing: " + ", ".join(missing))

    found = rows(classes(paths))
    lines = ["# Generated by tools/make_magazines.py from " + ", ".join(os.path.basename(p) for p in paths),
             "# Do not edit - rerun the tool.",
             "# WEAPON;MAGAZINE;RESERVE;SIZE   the weapon's code reloads MAGAZINE from RESERVE, up to SIZE rounds"]
    lines += ["%s;%s;%s;%s" % (w, m, r, s) for w, (m, r, s) in sorted(found.items(), key=lambda kv: kv[0].lower())]

    with open(OUT, "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("%d weapons -> %s" % (len(found), OUT))


if __name__ == "__main__":
    main(sys.argv[1:])
