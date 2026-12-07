"""Generate the Parry Range's PRG* textures into graphics/ (deterministic, seamless tiles).

Run: python tools/make_rangetex.py. Each TILES entry needs a TEXTURES.txt entry;
the SWITCH faces are written to range.zs ParryRange_Pedestal's SW_OFF and SW_ON full paths
and need none.
"""
import os
import sys

sys.path.insert(0, "E:/tmp/pylibs")
from PIL import Image

from make_range import ZS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "graphics")

DECK_BASE = (26, 34, 48)
DECK_FINE = (36, 47, 64)        # the 32-unit grid
DECK_MAIN = (58, 76, 101)       # the 64-unit grid
WALL_BASE = (20, 26, 36)
WALL_SEAM = (35, 45, 60)
GLOW      = (95, 216, 255)      # the one accent colour
VOID_BASE = (5, 7, 11)
PANEL     = (30, 38, 52)
BUTTON_REST = 0.35              # resting button, fraction of the way from PANEL to GLOW


def tile(w, h, rgb):
    return Image.new("RGB", (w, h), rgb)


def hline(im, y, x0, x1, rgb):
    for x in range(x0, x1):
        im.putpixel((x % im.width, y % im.height), rgb)


def vline(im, x, y0, y1, rgb):
    for y in range(y0, y1):
        im.putpixel((x % im.width, y % im.height), rgb)


def deck():
    """Deck plate: 64-unit grid, 32-unit subgrid; lines at 0 and 32 (column 63 would double with the next tile's 0)."""
    im = tile(64, 64, DECK_BASE)

    for p in (32,):
        hline(im, p, 0, 64, DECK_FINE)
        vline(im, p, 0, 64, DECK_FINE)

    hline(im, 0, 0, 64, DECK_MAIN)
    vline(im, 0, 0, 64, DECK_MAIN)

    im.putpixel((0, 0), GLOW)
    return im


def band():
    """Emissive distance band with darker rules on the deck's 32-unit rhythm."""
    im = tile(64, 64, GLOW)

    for y in range(64):
        if y % 32 == 0:
            hline(im, y, 0, 64, (60, 150, 190))

    return im


def wall():
    """Wall panels with seams at y 0 and 32."""
    im = tile(64, 64, WALL_BASE)

    hline(im, 0, 0, 64, WALL_SEAM)
    hline(im, 32, 0, 64, WALL_SEAM)

    # Vertical joins on the lower half only.
    for x in (0, 32):
        vline(im, x, 32, 64, WALL_SEAM)

    return im


def trim():
    """Edge trim: glow bar centred at y 32 with falloff; used on risers of several heights."""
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
    """Near-black void with sparse dim points."""
    im = tile(64, 64, VOID_BASE)

    # Fixed points keep output deterministic.
    for x, y, v in ((7, 11, 30), (23, 40, 22), (41, 6, 34), (52, 29, 20),
                    (13, 55, 26), (60, 47, 18), (33, 21, 24)):
        im.putpixel((x, y), (v, v + 4, v + 10))

    return im


def switchface(lit):
    """Plinth face: bordered panel with a button, dim at rest and lit while pressed."""
    im = tile(64, 64, PANEL)
    button = GLOW if lit else tuple(int(PANEL[i] + (GLOW[i] - PANEL[i]) * BUTTON_REST)
                                    for i in range(3))

    for y in (0, 63):
        hline(im, y, 0, 64, WALL_SEAM)
    for x in (0, 63):
        vline(im, x, 0, 64, WALL_SEAM)

    for y in range(22, 42):
        for x in range(22, 42):
            edge = x in (22, 41) or y in (22, 41)
            im.putpixel((x, y), WALL_BASE if edge else button)

    return im


def sky():
    """Sky: 256x256 vertical gradient (no vertical tiling at normal FOV; no wrap seam)."""
    w, h = 256, 256
    im = tile(w, h, (0, 0, 0))

    top = (6, 9, 18)
    horizon = (22, 46, 66)

    for y in range(h):
        k = (y / (h - 1.0)) ** 1.6
        rgb = tuple(int(top[i] + (horizon[i] - top[i]) * k) for i in range(3))
        hline(im, y, 0, w, rgb)

    # Stars in the upper rows only.
    for x, y in ((17, 22), (63, 9), (104, 41), (152, 17), (198, 33),
                 (229, 12), (41, 57), (131, 66), (244, 52), (88, 76)):
        im.putpixel((x, y), (140, 160, 190))

    # Horizon band.
    for y in range(h - 6, h):
        hline(im, y, 0, w, (34, 66, 90))

    return im


TILES = [
    ("PRGDECK", deck),
    ("PRGBAND", band),
    ("PRGWALL", wall),
    ("PRGTRIM", trim),
    ("PRGVOID", void),
    ("PRGSKY",  sky),
]

# Paths relative to the PDA root.
SWITCH = [
    (ZS["SW_OFF"], lambda: switchface(False)),
    (ZS["SW_ON"], lambda: switchface(True)),
]


def main():
    os.makedirs(OUT, exist_ok=True)

    jobs = [(os.path.join(OUT, name + ".png"), fn) for name, fn in TILES]
    jobs += [(os.path.join(ROOT, path), fn) for path, fn in SWITCH]

    for path, fn in jobs:
        im = fn()
        im.save(path)
        print("%-24s %dx%d" % (os.path.relpath(path, ROOT), im.width, im.height))

    print("%d tiles written under %s" % (len(jobs), os.path.normpath(ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
