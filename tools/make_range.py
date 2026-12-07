"""Build maps/PARRYRNG.wad (the Parry Range) and verify it against pda_classes/range/range.zs.

Run: python tools/make_range.py. The plinth, pens, partner spots and switch texture come from
range.zs; exit 1 when one of them breaks the room, or LANGUAGE.txt RANGE_FLOOR_BANDS disagrees
with BAND_AT.
"""
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "maps", "PARRYRNG.wad")
RANGE_ZS = os.path.join(ROOT, "pda_classes", "range", "range.zs")
LANGUAGE = os.path.join(ROOT, "LANGUAGE.txt")


def read_zs_consts(path):
    """`const NAME = value;` declarations of range.zs by name: numbers as float, strings unquoted."""
    with open(path, encoding="utf-8") as f:
        text = f.read()

    pat = r'^\s*const\s+(\w+)\s*=\s*(-?\d+(?:\.\d+)?|"[^"]*")\s*;'
    return {m.group(1): m.group(2)[1:-1] if m.group(2).startswith('"') else float(m.group(2))
            for m in re.finditer(pat, text, re.M)}


ZS = read_zs_consts(RANGE_ZS)
ZS_NAMES = ("LANE_HALF", "PEN_X0", "PEN_DX", "PEN_DY", "PEN_COLS", "PEN_SLOTS",
            "MELEE_X0", "MELEE_DX", "MELEE_DY", "MELEE_ROWS", "MELEE_SLOTS",
            "NEAR_X", "FAR_X", "PLINTH_X", "PLINTH_Y", "PLINTH_TOP", "PED_X", "PED_Y",
            "PED_RADIUS", "SW_OFF", "SW_ON")
ZS_MISSING = [n for n in ZS_NAMES if n not in ZS]
if ZS_MISSING:
    sys.exit("range.zs lacks const %s" % ", ".join(ZS_MISSING))

# Lane
PLAYER_X = -512
BAND_AT = [128, 256, 384]       # units downrange
BAND_HALF = 8                   # each band is 16 units wide
PEN_EDGE = 8                    # blockmonsters line x

# The deck extends far behind the start: run speed (~16 units/tic) outruns a
# speed-12 shot, so a short pad puts the player at the wall before it arrives.
PLATE_W0, PLATE_W1 = -1600, 640
PLATE_S, PLATE_N = -384, 384

# Void margin past the plate.
VOID = 512

# Equipment bay: roofed strip behind the firing line.
BAY_W, BAY_E = -672, -456
BAY_CEIL = 160

# Plinth that opens the sparring picker: 56x56, centre and top from range.zs.
PLINTH_X, PLINTH_Y, PLINTH_TOP = ZS["PLINTH_X"], ZS["PLINTH_Y"], ZS["PLINTH_TOP"]
PLINTH_HALF = 28.0

DECK_Z, SKY_Z = 0, 512
VOID_Z = -512

LIGHT_DECK, LIGHT_BAND, LIGHT_BAY, LIGHT_VOID = 192, 255, 144, 80

T_DECK, T_BAND, T_WALL = "PRGDECK", "PRGBAND", "PRGWALL"
T_TRIM, T_VOID = "PRGTRIM", "PRGVOID"
T_SWCH = ZS["SW_OFF"]
T_SKY = "F_SKY1"                # Doom's; range.zs ParryRange_MapFit puts in the loaded game's

# Risers up to this height get T_TRIM; taller ones get T_WALL.
TRIM_MAX = 48

# Doom's editor numbers; ParryRange_MapFit drops them in other games.
SUPPLIES = [
    (2012, PLAYER_X - 64, -96, "Medikit"),
    (2012, PLAYER_X - 64,  96, "Medikit"),
    (2023, PLAYER_X - 96,   0, "Berserk - for punch parries"),
]

# Grid: every x boundary crosses every y boundary; each cell is a sector.

def boundaries():
    """Return sorted unique x and y boundaries."""
    xs = [PLATE_W0 - VOID, PLATE_W0, BAY_W, BAY_E,
          PLINTH_X - PLINTH_HALF]

    for d in BAND_AT:
        xs += [PLAYER_X + d - BAND_HALF, PLAYER_X + d + BAND_HALF]

    xs += [PLINTH_X + PLINTH_HALF, PEN_EDGE, PLATE_W1, PLATE_W1 + VOID]

    ys = [PLATE_S - VOID, PLATE_S,
          PLINTH_Y - PLINTH_HALF, PLINTH_Y + PLINTH_HALF,
          PLATE_N, PLATE_N + VOID]

    return sorted(set(xs)), sorted(set(ys))


XS, YS = boundaries()
NX, NY = len(XS) - 1, len(YS) - 1       # cells across and up

BANDS = {PLAYER_X + d for d in BAND_AT}

# Spawn clearance: two monsters this wide (Mancubus, radius 48) side by side do not overlap.
MONSTER_RADIUS = 48.0

# Start view half-angle at the default 90-degree FOV.
HALF_FOV = 45.0


def mid(lo, hi):
    return (lo + hi) / 2.0


def on_plate(i, j):
    cx, cy = mid(XS[i], XS[i + 1]), mid(YS[j], YS[j + 1])
    return PLATE_W0 < cx < PLATE_W1 and PLATE_S < cy < PLATE_N


def is_band(i, j):
    if not on_plate(i, j):
        return False

    cx = mid(XS[i], XS[i + 1])
    return any(abs(cx - b) < 0.01 for b in BANDS)


def is_plinth(i, j):
    cx, cy = mid(XS[i], XS[i + 1]), mid(YS[j], YS[j + 1])

    return (abs(cx - PLINTH_X) < PLINTH_HALF
            and abs(cy - PLINTH_Y) < PLINTH_HALF)


def is_bay(i, j):
    if not on_plate(i, j) or is_plinth(i, j):
        return False

    cx = mid(XS[i], XS[i + 1])
    return BAY_W < cx < BAY_E


def cell(i, j):
    """(floor, ceiling, floor tex, ceil tex, light) for one cell."""
    if not on_plate(i, j):
        return VOID_Z, SKY_Z, T_VOID, T_SKY, LIGHT_VOID

    if is_plinth(i, j):
        return PLINTH_TOP, SKY_Z, T_DECK, T_SKY, LIGHT_DECK

    if is_bay(i, j):
        return DECK_Z, BAY_CEIL, T_DECK, T_WALL, LIGHT_BAY

    if is_band(i, j):
        return DECK_Z, SKY_Z, T_BAND, T_SKY, LIGHT_BAND

    return DECK_Z, SKY_Z, T_DECK, T_SKY, LIGHT_DECK


# UDMF output

def thing(x, y, t, angle=0, note=""):
    return ("thing // %s\n{\nx = %.1f;\ny = %.1f;\nangle = %d;\ntype = %d;\n"
            "skill1 = true;\nskill2 = true;\nskill3 = true;\nskill4 = true;\n"
            "skill5 = true;\nsingle = true;\ncoop = true;\ndm = true;\n}\n\n"
            % (note, x, y, angle, t))


def build_textmap():
    out = ['namespace = "zdoom";\n\n']

    out.append(thing(PLAYER_X, 0, 1, 0, "player 1 start"))
    for t, x, y, note in SUPPLIES:
        out.append(thing(x, y, t, 0, note))

    # Vertices x-major, so vid() is arithmetic.
    for x in XS:
        for y in YS:
            out.append("vertex\n{\nx = %.1f;\ny = %.1f;\n}\n\n" % (x, y))

    def vid(i, j):
        return i * len(YS) + j

    def sid(i, j):
        return i * NY + j

    lines, sides = [], []

    def one_sided(v1, v2, sector, tex):
        """Outer edge as Line_Horizon (special 9, actionspecials.h:10): floor and ceiling extend to the horizon."""
        lines.append("linedef\n{\nv1 = %d;\nv2 = %d;\nsidefront = %d;\n"
                     "blocking = true;\nspecial = 9;\n}\n\n"
                     % (v1, v2, len(sides)))
        sides.append('sidedef\n{\nsector = %d;\ntexturemiddle = "%s";\n}\n\n'
                     % (sector, tex))

    def two_sided(v1, v2, front, back, block, impassable, face=""):
        """Inner edge; lower/upper textures are set only where floor/ceiling heights differ."""
        ff, fc = cell(*front)[0], cell(*front)[1]
        bf, bc = cell(*back)[0], cell(*back)[1]

        flags = ""
        if block:
            flags += "blockmonsters = true;\n"
        if impassable:
            flags += "blocking = true;\n"

        lines.append("linedef\n{\nv1 = %d;\nv2 = %d;\nsidefront = %d;\n"
                     "sideback = %d;\ntwosided = true;\n%s}\n\n"
                     % (v1, v2, len(sides), len(sides) + 1, flags))

        drop = abs(ff - bf)
        low = "" if drop < 0.01 else (T_TRIM if drop <= TRIM_MAX else T_WALL)

        # No upper texture where either side has a sky ceiling.
        upper = ""
        if abs(fc - bc) >= 0.01 and SKY_Z not in (fc, bc):
            upper = T_WALL

        # `face` overrides the bottom texture only on the lower side, which faces the riser.
        for n, s in enumerate((front, back)):
            t = ""
            if low:
                lower = (ff < bf) if n == 0 else (bf < ff)
                t += ('texturebottom = "%s";\n'
                      % (face if (face and lower) else low))
            if upper:
                t += 'texturetop = "%s";\n' % upper

            sides.append("sidedef\n{\nsector = %d;\n%s}\n\n" % (sid(*s), t))

    # Outer boundary, wound so the interior is on each line's front.
    for j in range(NY):
        one_sided(vid(0, j), vid(0, j + 1), sid(0, j), T_WALL)
        one_sided(vid(NX, j + 1), vid(NX, j), sid(NX - 1, j), T_WALL)

    for i in range(NX):
        one_sided(vid(i + 1, 0), vid(i, 0), sid(i, 0), T_WALL)
        one_sided(vid(i, NY), vid(i + 1, NY), sid(i, NY - 1), T_WALL)

    # Vertical inner edges run north to south; the west cell is the front.
    for i in range(1, NX):
        for j in range(NY):
            west, east = (i - 1, j), (i, j)

            # Pen barrier: blocks monsters only.
            block = abs(XS[i] - PEN_EDGE) < 0.01 and on_plate(*east)

            # Plate rim is impassable.
            rim = on_plate(*west) != on_plate(*east)

            # Switch texture on the plinth's west face only; the pedestal hook
            # (range.zs PED_X) stands west of it.
            face = T_SWCH if (is_plinth(*east) and not is_plinth(*west)) else ""

            two_sided(vid(i, j + 1), vid(i, j), west, east, block, rim, face)

    # Horizontal inner edges run west to east; the south cell is the front.
    for i in range(NX):
        for j in range(1, NY):
            south, north = (i, j - 1), (i, j)
            rim = on_plate(*south) != on_plate(*north)

            two_sided(vid(i, j), vid(i + 1, j), south, north, False, rim)

    out += lines
    out += sides

    for i in range(NX):
        for j in range(NY):
            fz, cz, ft, ct, light = cell(i, j)

            out.append('sector\n{\nheightfloor = %d;\nheightceiling = %d;\n'
                       'texturefloor = "%s";\ntextureceiling = "%s";\n'
                       'lightlevel = %d;\n}\n\n'
                       % (fz, cz, ft, ct, light))

    return "".join(out).encode("ascii")


def write_wad(path, lumps):
    """Write a PWAD: header, lump data, directory."""
    data = b""
    entries = []
    offset = 12
    for name, payload in lumps:
        entries.append((offset, len(payload), name))
        data += payload
        offset += len(payload)

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"PWAD")
        f.write(struct.pack("<ii", len(lumps), 12 + len(data)))
        f.write(data)
        for pos, size, name in entries:
            f.write(struct.pack("<ii", pos, size))
            f.write(name.encode("ascii").ljust(8, b"\0"))


def row_y(row, dy):
    """range.zs RowY: rows alternate south and north of the firing line."""
    off = ZS["LANE_HALF"] + (row // 2) * dy
    return -off if row % 2 == 0 else off


def pen_slots():
    """Ranged pen spawn points, as range.zs SpawnList lays them out."""
    cols = int(ZS["PEN_COLS"])
    return [(ZS["PEN_X0"] + (s % cols) * ZS["PEN_DX"], row_y(s // cols, ZS["PEN_DY"]))
            for s in range(int(ZS["PEN_SLOTS"]))]


def melee_slots():
    """Melee pen spawn points, as range.zs SpawnList lays them out."""
    rows = int(ZS["MELEE_ROWS"])
    return [(ZS["MELEE_X0"] + (s // rows) * ZS["MELEE_DX"], row_y(s % rows, ZS["MELEE_DY"]))
            for s in range(int(ZS["MELEE_SLOTS"]))]


def cell_at(x, y):
    """(i, j) of the grid cell holding (x, y), or None off the grid."""
    for i in range(NX):
        if XS[i] <= x < XS[i + 1]:
            for j in range(NY):
                if YS[j] <= y < YS[j + 1]:
                    return i, j
    return None


def language_bands():
    """The distances LANGUAGE.txt RANGE_FLOOR_BANDS tells the player, or None when it is absent."""
    with open(LANGUAGE, encoding="utf-8") as f:
        m = re.search(r'^\s*RANGE_FLOOR_BANDS\s*=\s*"([^"]*)"', f.read(), re.M)
    return [int(n) for n in re.findall(r"\d+", m.group(1))] if m else None


def walkable(x, y):
    """Return True when (x, y) is on the deck and off the plinth."""
    c = cell_at(x, y)
    return c is not None and on_plate(*c) and not is_plinth(*c)


def check():
    bad = []

    def want(x, y, what):
        if not walkable(x, y):
            bad.append("%s at (%.0f, %.0f) is not on the deck" % (what, x, y))

    want(PLAYER_X, 0, "player start")

    for _, x, y, note in SUPPLIES:
        want(x, y, note)

    ped_x, ped_y, ped_r = ZS["PED_X"], ZS["PED_Y"], ZS["PED_RADIUS"]
    want(ped_x, ped_y, "pedestal hook")

    # The plinth's lines stop the use trace, so the hook's box must reach and span the switch face.
    face = PLINTH_X - PLINTH_HALF
    if ped_x + ped_r < face or abs(ped_y - PLINTH_Y) + PLINTH_HALF > ped_r:
        bad.append("pedestal hook box (%.0f, %.0f) radius %.0f does not cover the switch face"
                   % (ped_x, ped_y, ped_r))

    if face - PLAYER_X <= 0 or math.degrees(math.atan2(abs(PLINTH_Y), face - PLAYER_X)) >= HALF_FOV:
        bad.append("the plinth at (%.0f, %.0f) is outside the start view" % (PLINTH_X, PLINTH_Y))
    if abs(PLINTH_Y) <= PLINTH_HALF:
        bad.append("the plinth at (%.0f, %.0f) sits on the firing line" % (PLINTH_X, PLINTH_Y))

    for s, (x, y) in enumerate(pen_slots()):
        want(x, y, "pen slot %d" % s)
        if x <= PEN_EDGE:
            bad.append("pen slot %d at x=%.0f is west of the barrier" % (s, x))

    for s, (x, y) in enumerate(melee_slots()):
        want(x, y, "melee slot %d" % s)
        if x >= PEN_EDGE:
            bad.append("melee slot %d at x=%.0f is east of the barrier" % (s, x))

    slots = pen_slots() + melee_slots()
    for n in ("NEAR_X", "FAR_X"):
        want(ZS[n], 0, "partner spot %s" % n)
        for x, y in slots:
            if math.hypot(ZS[n] - x, y) < 2 * MONSTER_RADIUS:
                bad.append("partner spot %s overlaps the pen slot at (%.0f, %.0f)" % (n, x, y))

    if walkable(PLINTH_X, PLINTH_Y):
        bad.append("the plinth at (%.0f, %.0f) is not raised" % (PLINTH_X, PLINTH_Y))

    for d in BAND_AT:
        c = cell_at(PLAYER_X + d, 0)
        if c is None or cell(*c)[2] != T_BAND:
            bad.append("no band strip on the firing line at %d units" % d)

    told = language_bands()
    if told != BAND_AT:
        bad.append("LANGUAGE.txt RANGE_FLOOR_BANDS says %s, BAND_AT is %s" % (told, BAND_AT))

    return bad


def main():
    bad = check()

    if bad:
        print("FAILED - the room does not hold what range.zs puts in it; %s left unwritten:" % OUT)
        for b in bad:
            print("    %s" % b)
        return 1

    textmap = build_textmap()
    write_wad(OUT, [("PARRYRNG", b""), ("TEXTMAP", textmap), ("ENDMAP", b"")])

    print("wrote %s (%d bytes)" % (OUT, os.path.getsize(OUT)))
    print("  %d x %d cells, plate %d x %d, void ring %d"
          % (NX, NY, PLATE_W1 - PLATE_W0, PLATE_N - PLATE_S, VOID))
    print("  start x=%d, bands at %s units downrange"
          % (PLAYER_X, ", ".join(str(d) for d in BAND_AT)))

    print("  contract ok: start, %d supplies, %d pen slots, %d melee slots, 2 partner spots "
          "clear of the pens, pedestal box, plinth view, %d band strips matching LANGUAGE.txt"
          % (len(SUPPLIES), len(pen_slots()), len(melee_slots()), len(BAND_AT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
