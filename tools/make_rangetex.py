"""
Generate the Parry Range's own surfaces into graphics/.

WHY THIS MOD SHIPS TEXTURES AT ALL.

The range used to be built out of STARTAN3 / FLOOR4_8 / CEIL3_5, and that was
a deliberate choice with a good reason behind it: stock Doom names exist in
every IWAD, so the room could not fail to draw. The cost was the look - a
brown wooden tunnel for a screen whose whole job is to read as an instrument.

The alternative that costs nothing in dependencies is to bring our own. Six
tiles, generated here, declared in TEXTURES.txt, and resolved by name out of
this pk3 - so the room looks the same on any IWAD and needs neither Project
Brutality's texture set nor a resource wad.

The sky is the one thing NOT generated: `F_SKY1` is the sky flat in every Doom
IWAD, so an open ceiling is free and always correct.

EVERYTHING TILES. A floor flat repeats every 64 map units and a wall every
texture width, so any seam shows up as a grid of seams across the whole deck.
Each tile below is built so its right edge continues its left and its bottom
continues its top - which for the grid means the lines must land ON the tile
boundary, not inside it.

Deterministic: same bytes every run, so the pk3 does not churn.

Run:  python tools/make_rangetex.py
Needs Pillow:  pip install --target E:/tmp/pylibs pillow
"""
import os
import sys

sys.path.insert(0, "E:/tmp/pylibs")
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "graphics")

# The palette. Cool and dark, so the emissive marks are the only bright things
# and the eye goes to the lane rather than to the walls.
DECK_BASE = (26, 34, 48)
DECK_FINE = (36, 47, 64)        # the 32-unit grid
DECK_MAIN = (58, 76, 101)       # the 64-unit grid
WALL_BASE = (20, 26, 36)
WALL_SEAM = (35, 45, 60)
GLOW      = (95, 216, 255)      # the one accent colour
VOID_BASE = (5, 7, 11)
PANEL     = (30, 38, 52)


def tile(w, h, rgb):
    return Image.new("RGB", (w, h), rgb)


def hline(im, y, x0, x1, rgb):
    for x in range(x0, x1):
        im.putpixel((x % im.width, y % im.height), rgb)


def vline(im, x, y0, y1, rgb):
    for y in range(y0, y1):
        im.putpixel((x % im.width, y % im.height), rgb)


def deck():
    """The deck plate: a 64 grid with a finer 32 inside it.

    The lines sit at x = 0 and x = 32, NOT at 63 and 31. A line drawn on the
    last column of a tile meets the first column of the next and comes out two
    pixels wide every 64 units while every other line is one - which reads as
    a wobble in the grid rather than as a mistake, and is harder to spot.
    """
    im = tile(64, 64, DECK_BASE)

    for p in (32,):
        hline(im, p, 0, 64, DECK_FINE)
        vline(im, p, 0, 64, DECK_FINE)

    hline(im, 0, 0, 64, DECK_MAIN)
    vline(im, 0, 0, 64, DECK_MAIN)

    # A single brighter pixel where the main lines cross, so the grid has a
    # rhythm at a distance instead of flattening into a haze.
    im.putpixel((0, 0), GLOW)
    return im


def band():
    """A distance band: emissive, with a darker core so it reads as a strip
    of light set INTO the deck rather than as a painted stripe."""
    im = tile(64, 64, GLOW)

    for y in range(64):
        # Two darker rules across it, at the same 32 rhythm as the deck, so a
        # band crossing the grid does not fight it.
        if y % 32 == 0:
            hline(im, y, 0, 64, (60, 150, 190))

    return im


def wall():
    """The low surround. Matte panels, one horizontal seam, no grime."""
    im = tile(64, 64, WALL_BASE)

    hline(im, 0, 0, 64, WALL_SEAM)
    hline(im, 32, 0, 64, WALL_SEAM)

    # Vertical joins every 32, but only across the lower half, so the panels
    # read as courses rather than as a second grid.
    for x in (0, 32):
        vline(im, x, 32, 64, WALL_SEAM)

    return im


def trim():
    """Edge trim: a bright bar with the glow falling off above and below.

    64 tall and drawn across the whole height, because this goes on risers of
    several different heights and a bar positioned for one would sit wrong on
    the others.
    """
    im = tile(64, 64, WALL_BASE)

    for y in range(64):
        d = abs(y - 32)
        if d <= 2:
            rgb = GLOW
        elif d <= 6:
            k = (6 - d) / 4.0
            rgb = tuple(int(WALL_BASE[i] + (GLOW[i] - WALL_BASE[i]) * k * 0.55)
                        for i in range(3))
        else:
            continue

        hline(im, y, 0, 64, rgb)

    return im


def void():
    """What is under the plate. Near-black, with a sparse drift of dim points
    so the drop reads as depth rather than as a hole in the renderer."""
    im = tile(64, 64, VOID_BASE)

    # A fixed pattern, not random: the generator has to be deterministic, and
    # a hand-placed handful is also easier to keep sparse than a seeded noise.
    for x, y, v in ((7, 11, 30), (23, 40, 22), (41, 6, 34), (52, 29, 20),
                    (13, 55, 26), (60, 47, 18), (33, 21, 24)):
        im.putpixel((x, y), (v, v + 4, v + 10))

    return im


def switchface():
    """The plinth's face: a panel with a lit button on it."""
    im = tile(64, 64, PANEL)

    for y in (0, 63):
        hline(im, y, 0, 64, WALL_SEAM)
    for x in (0, 63):
        vline(im, x, 0, 64, WALL_SEAM)

    # The button, centred: a glowing block inside a dark bezel.
    for y in range(22, 42):
        for x in range(22, 42):
            edge = x in (22, 41) or y in (22, 41)
            im.putpixel((x, y), WALL_BASE if edge else GLOW)

    return im


def sky():
    """The sky, and why the mod brings one.

    `SKY1` is the IWAD's, which on Doom II is a brown rock horizon - against a
    cyan grid deck it reads as two rooms photographed separately. A sky is
    just a texture named by MAPINFO, so ours costs one more tile.

    256 x 256, which is the size GZDoom will render without tiling vertically
    on a normal field of view. It does NOT tile left-to-right by accident: a
    sky wraps the full circle, so the only seam that matters is the one at the
    wrap, and a horizontal gradient has none.
    """
    w, h = 256, 256
    im = tile(w, h, (0, 0, 0))

    # Deep above, lighter at the horizon, so the plate sits against something
    # that recedes. The horizon band is the deck's own accent, far down in
    # value, which is what ties the two together.
    top = (6, 9, 18)
    horizon = (22, 46, 66)

    for y in range(h):
        k = (y / (h - 1.0)) ** 1.6
        rgb = tuple(int(top[i] + (horizon[i] - top[i]) * k) for i in range(3))
        hline(im, y, 0, w, rgb)

    # A handful of fixed points, high up only - stars at the horizon read as
    # dirt on the screen.
    for x, y in ((17, 22), (63, 9), (104, 41), (152, 17), (198, 33),
                 (229, 12), (41, 57), (131, 66), (244, 52), (88, 76)):
        im.putpixel((x, y), (140, 160, 190))

    # One brighter band right at the horizon, so the far edge of the void has
    # an edge to meet rather than fading into the same value as itself.
    for y in range(h - 6, h):
        hline(im, y, 0, w, (34, 66, 90))

    return im


TILES = [
    ("PRGDECK", deck),
    ("PRGBAND", band),
    ("PRGWALL", wall),
    ("PRGTRIM", trim),
    ("PRGVOID", void),
    ("PRGSWCH", switchface),
    ("PRGSKY",  sky),
]


def main():
    os.makedirs(OUT, exist_ok=True)

    for name, fn in TILES:
        im = fn()
        im.save(os.path.join(OUT, name + ".png"))
        print("%-8s %dx%d" % (name, im.width, im.height))

    print("%d tiles written to %s" % (len(TILES), os.path.normpath(OUT)))
    print("")
    print("TEXTURES.txt needs one entry per tile - see the block already there.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
