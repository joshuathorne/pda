"""Write pda_weapon_models.txt: the angle sheet PB ships for each weapon and upgrade pickup, for the PDA ARMORY.
Run: python tools/make_weapon_models.py [project_brutality*.pk3]  (default: newest under Mods/).
PB renders its MODELS/PBVP pickup models to GRAPHICS/voxel-sprite-renders/<class>.png (PR #1522).
"""
# ZScript has no model draw (engine ui/menu/playerdisplay.zs is 2D), so the ARMORY steps through sheet cells.
import glob
import os
import re
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT_TAB = os.path.join(ROOT, "pda_weapon_models.txt")

SHEETS = "graphics/voxel-sprite-renders/"

# PB's sheet layout: 24 angles at 15 degrees, 192 px cells, 6 columns.
FRAMES = 24
COLS = 6
CELL = 192


def pb_pk3(argv):
    if len(argv) > 1:
        return argv[1]

    pat = os.path.join(ROOT, "..", "..", "..", "Mods", "Project Brutality",
                       "project_brutality*.pk3")
    found = sorted(glob.glob(pat), key=os.path.getmtime)

    if not found:
        raise SystemExit("no project_brutality*.pk3 under Mods/ - pass one")

    return found[-1]


# PB's `Player.WeaponSlot` lines, the same list CSH_Armoury reads at run time.
def roster(z):
    out = []

    for n in z.namelist():
        if not n.lower().endswith(("zsplayer.zsc", "zsplayer.zs")):
            continue

        t = z.read(n).decode("latin-1")

        for m in re.finditer(r"Player\.WeaponSlot\s+(\d+)\s*,([^;]*);", t,
                             re.I):
            for name in re.findall(r'"([^"]+)"', m.group(2)):
                out.append((int(m.group(1)), name))

    return out


# PB_UpgradeItem class names; make_equipment.py joins each to its weapon.
UPGRADE = re.compile(
    r'(?im)^\s*(?:class|actor)\s+(\w+)\s*:\s*PB_UpgradeItem\b')


def upgrades(z):
    out = []

    for n in z.namelist():
        if not n.lower().endswith((".zs", ".zsc", ".zc", ".dec", ".txt")):
            continue

        try:
            t = z.read(n).decode("latin-1")
        except Exception:
            continue

        if "PB_UpgradeItem" in t:
            out += UPGRADE.findall(t)

    return out


# `Model <Class> { Path ... Model 0 <md3> SKIN 0 <png> ... }`.
BLOCK = re.compile(r"^[ \t]*Model[ \t]+([A-Za-z0-9_]+)[ \t]*\r?\n[ \t]*\{"
                   r"(.*?)^[ \t]*\}", re.M | re.S | re.I)


# Class -> (path, md3, skin). Two classes with the same triple theme the same and share a sheet.
def models(z):
    out = {}

    for n in z.namelist():
        if not os.path.basename(n).lower().startswith("modeldef"):
            continue

        # Skip the Chex filter's duplicate blocks.
        if "chex" in n.lower():
            continue

        t = z.read(n).decode("latin-1")

        for m in BLOCK.finditer(t):
            body = m.group(2)

            path = re.search(r'Path\s+"([^"]+)"', body, re.I)
            mdl = re.search(r'Model\s+\d+\s+"([^"]+)"', body, re.I)
            skin = re.search(r'Skin\s+\d+\s+"([^"]+)"', body, re.I)

            if not (path and mdl and skin):
                continue

            out[m.group(1)] = (path.group(1).replace("\\", "/").lower(),
                               mdl.group(1).lower(), skin.group(1).lower())

    return out


# Archive spelling of every shipped sheet, keyed by lower-case class name.
def sheets(z):
    out = {}

    for n in z.namelist():
        low = n.lower()

        if low.startswith(SHEETS) and low.endswith(".png"):
            out[low[len(SHEETS):-4]] = n

    return out


def png_size(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise SystemExit("not a PNG")

    return struct.unpack(">II", data[16:24])


def main(argv):
    pk3 = pb_pk3(argv)
    z = zipfile.ZipFile(pk3)

    have = models(z)
    shipped = sheets(z)
    want = roster(z)

    if not want:
        raise SystemExit("no Player.WeaponSlot lines in %s" % pk3)

    if not shipped:
        raise SystemExit("no %s*.png in %s" % (SHEETS, pk3))

    # Upgrades get slot 0; the slot is only printed.
    want += [(0, u) for u in upgrades(z) if u not in dict(
        (c, s) for s, c in want)]

    # A class with no sheet of its own borrows the sheet of a class with the same model.
    by_model = {}
    for cls, key in have.items():
        if cls.lower() in shipped:
            by_model.setdefault(key, shipped[cls.lower()])

    want_w = COLS * CELL
    want_h = -(-FRAMES // COLS) * CELL

    rows_out = []
    missing = []

    for slot, cls in want:
        own = shipped.get(cls.lower())
        sheet = own or (by_model.get(have[cls]) if cls in have else None)

        if not sheet:
            if cls in have:
                missing.append(cls + " (model, no sheet)")
            else:
                missing.append(cls)
            continue

        w, h = png_size(z.read(sheet))

        if (w, h) != (want_w, want_h):
            raise SystemExit("%s is %dx%d; the layout needs %dx%d"
                             % (sheet, w, h, want_w, want_h))

        rows_out.append("%s|%s|%d|%d|%d" % (cls, sheet, FRAMES, COLS, CELL))

        print("  %-22s slot %d  %s%s" % (cls, slot, sheet,
                                        "" if own else "  (same model)"))

    used = set(r.split("|")[1] for r in rows_out)
    unused = sorted(set(shipped.values()) - used)

    with open(OUT_TAB, "w", newline="\n") as f:
        f.write("// GENERATED by tools/make_weapon_models.py - DO NOT EDIT.\n")
        f.write("//\n")
        # `src|` names the archive read. Header lines use `//`, which
        # CSH_GenLump.Read skips.
        f.write("// src|%s\n" % os.path.basename(pk3))
        f.write("//\n")
        f.write("// One angle sheet per weapon that PB gives a pickup model,\n")
        f.write("// from PB's own GRAPHICS/voxel-sprite-renders. The ARMORY\n")
        f.write("// card draws one cell and steps it on the page clock; a\n")
        f.write("// weapon with no row, or a sheet the stack lacks, keeps its\n")
        f.write("// flat sprite.\n")
        f.write("//\n")
        f.write("// CLASS|SHEET|FRAMES|COLS|CELL\n")

        for r in rows_out:
            f.write(r + "\n")

    print()
    print("  %d rows from %d shipped sheets; %d of the roster with none: %s"
          % (len(rows_out), len(shipped), len(missing), ", ".join(missing)))

    if unused:
        print("  shipped sheets no roster class uses: %s" % ", ".join(unused))

    print("  wrote %s" % os.path.relpath(OUT_TAB, ROOT))

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
