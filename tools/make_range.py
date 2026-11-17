"""
Build maps/PARRYRNG.wad - the Parry Range.

A classroom, not a combat map. You are learning one thing: when to swing. So
the firing line is a straight lane with nothing in it but distance, and
everything that fires is spawned by ZSCRIPT on a cadence you control.

WHAT THIS ROOM IS NOW, AND WHAT IT WAS.

It was a corridor: one lane sliced by vertical lines, walled in STARTAN3 with
a 192 ceiling, which read as a brown wooden tunnel. The geometry was right and
the room was unpleasant to stand in.

It is a PLATE now - a lit deck floating under open sky, with the ground
dropping away past its edge:

    y
  +896  ....................... void .......................
  +384  +-----------------------------------------------+
        |        |          |#| |#| |#|                  |   north deck
        |  bay   |          |#| |#| |#|      pen >>>     |
        |  @-->  |          |#| |#| |#|                  |   (x>8, blocked)
  -384  +-----------------------------------------------+
  -896  ....................... void .......................
       -2112  -1600  -672 -456  -392 -264 -136   8      640   1152

The bands at 128 / 256 / 384 units downrange are the same three they always
were - the drill's default spawn distance is 384, so a shot is born on the far
band - but they are emissive strips set into the deck rather than sectors that
are merely brighter.

GEOMETRY IS A GRID OF CELLS, not a sliced corridor. Every x boundary crosses
every y boundary, each cell becomes a sector, and what a cell IS - deck, band,
bay, plinth, void - is decided by where it sits. That is more sectors than a
corridor needs and it is worth it: adding a feature is adding a boundary, and
the four kinds of edge (plate rim, bay wall, band, plinth riser) all fall out
of comparing two neighbouring cells instead of being special-cased.

THE PLINTH IS BUILT HERE. It used to be added afterwards by a second script,
tools/build_plinth.py, which patched the finished wad - and which pointed at
`Addons/CUSTOM/parry/maps/`, a directory that does not exist. It had been dead
for some time and nothing noticed, because the plinth it adds was already in
the committed wad. One builder now.

THE COORDINATE CONTRACT. zscript/range/range.zs hardcodes the player start, the
pen's 35 slots, the plinth and the pedestal hook, and this file builds the room
that has to contain them. Those are the same numbers written in two places,
which is a defect waiting for whoever changes one of them - so main() CHECKS
every one of them against the room it just built, and fails the build rather
than shipping a pen that spawns monsters inside a wall.

Run:  python tools/make_range.py
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "maps", "PARRYRNG.wad")

# ---------------------------------------------------------------- the lane
PLAYER_X = -512
BAND_AT = [128, 256, 384]       # units downrange
BAND_HALF = 8                   # each band is 16 units wide
PEN_EDGE = 8                    # the blockmonsters line

# A long pad behind the start, not decoration: Doom run speed is about 16
# units a tic, so backing away from a speed-12 shot outruns it, and with a
# short pad you are against the wall before the shot arrives - which both
# ruins the drill and silently invalidated a closure measurement.
PLATE_W0, PLATE_W1 = -1600, 640
PLATE_S, PLATE_N = -384, 384

# How far the void reaches past the plate. Far enough that the wall holding
# it in is below the horizon from the deck and the eye reads sky instead.
VOID = 512

# The equipment bay: the covered stretch behind the firing line, where the
# supplies stand. A ceiling over it, so the deck has one place that is indoors
# and the open sky elsewhere has something to be open against.
BAY_W, BAY_E = -672, -456
BAY_CEIL = 160

# The plinth that opens the sparring picker: a 56x56 block raised to 40.
PLINTH_X, PLINTH_Y, PLINTH_HALF = -384.0, 72.0, 28.0
PLINTH_TOP = 40

DECK_Z, SKY_Z = 0, 512
VOID_Z = -512

LIGHT_DECK, LIGHT_BAND, LIGHT_BAY, LIGHT_VOID = 192, 255, 144, 80

T_DECK, T_BAND, T_WALL = "PRGDECK", "PRGBAND", "PRGWALL"
T_TRIM, T_VOID, T_SWCH = "PRGTRIM", "PRGVOID", "PRGSWCH"
T_SKY = "F_SKY1"                # in every Doom IWAD; the one name we borrow

# A riser this tall or shorter gets the emissive trim; anything deeper is a
# wall. 512 units of glowing edge is not trim, it is a light fixture.
TRIM_MAX = 48

SUPPLIES = [
    (2012, PLAYER_X - 64, -96, "Medikit"),
    (2012, PLAYER_X - 64,  96, "Medikit"),
    (2023, PLAYER_X - 96,   0, "Berserk - for punch parries"),
]

# ---------------------------------------------------------------- the grid

def boundaries():
    """Every x and y boundary, in order. A feature is a pair of these."""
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


# ---------------------------------------------------------------- emitting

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

    # Vertices: every crossing, x-major, so vid() is arithmetic.
    for x in XS:
        for y in YS:
            out.append("vertex\n{\nx = %.1f;\ny = %.1f;\n}\n\n" % (x, y))

    def vid(i, j):
        return i * len(YS) + j

    def sid(i, j):
        return i * NY + j

    lines, sides = [], []

    def one_sided(v1, v2, sector, tex):
        """The map's outer edge, rendered AT THE HORIZON.

        Line_Horizon is special 9 - "[RH] draw one-sided wall at horizon"
        (actionspecials.h:10). The renderer extends that sector's own floor
        and ceiling to infinity instead of drawing a wall, so the void around
        the plate runs out to meet the sky and there is no box.

        Without it this edge is a 1024-tall slab of PRGWALL across the far
        end of the deck - which is what a capture showed: a dead dark band
        under the sky, in the one direction the player spends the whole drill
        looking.
        """
        lines.append("linedef\n{\nv1 = %d;\nv2 = %d;\nsidefront = %d;\n"
                     "blocking = true;\nspecial = 9;\n}\n\n"
                     % (v1, v2, len(sides)))
        sides.append('sidedef\n{\nsector = %d;\ntexturemiddle = "%s";\n}\n\n'
                     % (sector, tex))

    def two_sided(v1, v2, front, back, block, impassable, face=""):
        """An inner edge. The textures it needs depend on the step across it:
        a difference in floor wants a lower texture and a difference in
        ceiling an upper, and a cell pair that matches on both wants neither.
        """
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

        # A sky ceiling meeting a solid one needs no upper: the engine draws
        # the sky through it. A solid meeting a solid does.
        upper = ""
        if abs(fc - bc) >= 0.01 and SKY_Z not in (fc, bc):
            upper = T_WALL

        # A riser is seen from the LOWER side, so that is the sidedef its
        # bottom texture belongs on - and the only one `face` may override.
        for n, s in enumerate((front, back)):
            t = ""
            if low:
                lower = (ff < bf) if n == 0 else (bf < ff)
                t += ('texturebottom = "%s";\n'
                      % (face if (face and lower) else low))
            if upper:
                t += 'texturetop = "%s";\n' % upper

            sides.append("sidedef\n{\nsector = %d;\n%s}\n\n" % (sid(*s), t))

    # The outer boundary, wound so the interior is on each line's front.
    for j in range(NY):
        one_sided(vid(0, j), vid(0, j + 1), sid(0, j), T_WALL)
        one_sided(vid(NX, j + 1), vid(NX, j), sid(NX - 1, j), T_WALL)

    for i in range(NX):
        one_sided(vid(i + 1, 0), vid(i, 0), sid(i, 0), T_WALL)
        one_sided(vid(i, NY), vid(i + 1, NY), sid(i, NY - 1), T_WALL)

    # Vertical inner edges: north to south, so the WEST cell is the front.
    for i in range(1, NX):
        for j in range(NY):
            west, east = (i - 1, j), (i, j)

            # The pen's one barrier. Monsters stay east of it; shots and the
            # player cross freely.
            block = abs(XS[i] - PEN_EDGE) < 0.01 and on_plate(*east)

            # The plate's rim. You can see the drop and you cannot walk off
            # it - a training room that can drop you off the edge is a
            # training room with a way to waste your own time.
            rim = on_plate(*west) != on_plate(*east)

            # THE PLINTH'S WEST FACE CARRIES THE BUTTON, and only that one:
            # the hook the picker hangs on stands 24 units off this face
            # (range.zs PED_X = -436), so this is the side the player walks up
            # to. A switch on all four would read as a crate of buttons.
            face = T_SWCH if (is_plinth(*east) and not is_plinth(*west)) else ""

            two_sided(vid(i, j + 1), vid(i, j), west, east, block, rim, face)

    # Horizontal inner edges: west to east, so the SOUTH cell is the front.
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
    """PWAD: header, then lump data, then the directory."""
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


# ------------------------------------------------- the contract with range.zs
#
# Every one of these is hardcoded in zscript/range/range.zs and has to land on deck
# this file built. Kept here as a literal copy ON PURPOSE: the point is to
# catch the two drifting apart, and a copy that is derived from the same
# source as the thing it checks cannot.
ZS_PEN = dict(X0=96, Y0=-192, DX=96, DY=64, COLS=5, SLOTS=35)
ZS_PED = (-436.0, 72.0)
ZS_PLINTH = (-384.0, 72.0)


def walkable(x, y):
    """Is (x, y) on a cell you can stand on? Void is not, and neither is the
    raised plinth block - a monster placed on it is a monster on a 56-unit
    pillar."""
    for i in range(NX):
        if not (XS[i] <= x < XS[i + 1]):
            continue
        for j in range(NY):
            if not (YS[j] <= y < YS[j + 1]):
                continue
            return on_plate(i, j) and not is_plinth(i, j)

    return False


def check():
    bad = []

    def want(x, y, what):
        if not walkable(x, y):
            bad.append("%s at (%.0f, %.0f) is not on the deck" % (what, x, y))

    want(PLAYER_X, 0, "player start")

    for _, x, y, note in SUPPLIES:
        want(x, y, note)

    want(ZS_PED[0], ZS_PED[1], "pedestal hook")

    for s in range(ZS_PEN["SLOTS"]):
        x = ZS_PEN["X0"] + (s % ZS_PEN["COLS"]) * ZS_PEN["DX"]
        y = ZS_PEN["Y0"] + (s // ZS_PEN["COLS"]) * ZS_PEN["DY"]

        want(x, y, "pen slot %d" % s)

        if x <= PEN_EDGE:
            bad.append("pen slot %d at x=%d is west of the barrier" % (s, x))

    # The plinth has to BE a raised block, or the hook stands in front of
    # nothing and the switch face is painted on the floor.
    px, py = ZS_PLINTH
    if walkable(px, py):
        bad.append("the plinth at (%.0f, %.0f) is not raised" % (px, py))

    for d in BAND_AT:
        x = PLAYER_X + d
        if not any(abs(x - b) < 0.01 for b in BANDS):
            bad.append("band at %d units has no strip" % d)

    return bad


def main():
    textmap = build_textmap()
    write_wad(OUT, [("PARRYRNG", b""), ("TEXTMAP", textmap), ("ENDMAP", b"")])

    print("wrote %s (%d bytes)" % (OUT, os.path.getsize(OUT)))
    print("  %d x %d cells, plate %d x %d, void ring %d"
          % (NX, NY, PLATE_W1 - PLATE_W0, PLATE_N - PLATE_S, VOID))
    print("  start x=%d, bands at %s units downrange"
          % (PLAYER_X, ", ".join(str(d) for d in BAND_AT)))

    bad = check()

    if bad:
        print("  FAILED - the room does not hold what range.zs puts in it:")
        for b in bad:
            print("    %s" % b)
        return 1

    print("  contract ok: start, %d supplies, %d pen slots, plinth, %d bands"
          % (len(SUPPLIES), ZS_PEN["SLOTS"], len(BAND_AT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
