"""Generate 1-bit <stem>_r / <stem>H_r rail icons for the UAC Station skin (PDA_Skin iconSuffix "_r").

Run: python tools/make_retro_icons.py (Pillow + fontawesomefree in E:/tmp/pylibs).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FA = ("E:/tmp/pylibs/fontawesomefree/static/fontawesomefree/otfs/"
      "Font Awesome 6 Free-Solid-900.otf")

GRID = 18               # logical pixel grid
SCALE = 4               # GRID * SCALE is the final size, matching make_icons.py
SS = 16                 # supersample per grid pixel

GLYPH = 0.76            # glyph height as a fraction of the grid
THRESH = 132            # grid pixel is on at or above this coverage (0-255)

INK = (222, 236, 240)

# Hover variant (H_r).
INK_HOT = (255, 255, 255)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaicon")

# Six glyphs replace make_icons.py's (detail blurs at 18x18): dragon->skull, map->table-cells,
# compass->map, person-rifle->crosshairs, hand-fist->star, gear->sliders.
ICONS = [
    ("csh_tab_results",  0xF080),   # chart-bar
    ("csh_tab_bestiary", 0xF54C),   # skull
    ("csh_tab_progress", 0xF00A),   # table-cells
    ("csh_tab_save",     0xF0C7),   # floppy-disk
    ("csh_tab_load",     0xF07C),   # folder-open
    ("csh_tab_armory",   0xF05B),   # crosshairs
    ("csh_tab_skills",   0xF005),   # star
    ("csh_tab_equipment", 0xF552),  # toolbox
    ("csh_tab_settings", 0xF1DE),   # sliders

    # 22.2% coverage with ring and gap intact (circle-xmark: 43.8%, loses the X).
    ("csh_tab_quit",     0xF011),   # power-off
]

# Icons for other mods' tabs, written into those mods. Measured coverage:
# clone 41.7%, heart 36.4%, earth-americas 36.1%.
FOREIGN = [
    ("pda_tab_cards",     0xF24D, "../../pda/graphics"),
    # 20.1% coverage, below the usual 25-52%, with every line intact; a HEAVY entry fills it solid.
    ("pda_tab_loadout",   0xF0AE, "../../pda/graphics/pdaicon"),
    ("fm_tab_encounters", 0xF004, "../../FuckableMonsters/hand/graphics"),
    ("pdacat_tab_planet", 0xF57D, "../../pda_catalog/build/icons"),
]

# Per-glyph thicken multiplier for strokes that vanish under the standard pass.
HEAVY = {}


def grid_mask(cp, heavy=1.0):
    """Return the glyph as a hard-edged GRID x GRID mask."""
    px = GRID * SS
    font = ImageFont.truetype(FA, int(px * GLYPH))

    m = Image.new("L", (px, px), 0)
    d = ImageDraw.Draw(m)
    d.text((px // 2, px // 2), chr(cp), font=font, fill=255, anchor="mm")

    # Re-centre on the ink; some Font Awesome glyphs sit off-centre in the em box.
    bb = m.getbbox()
    if bb:
        cx = (bb[0] + bb[2]) // 2
        cy = (bb[1] + bb[3]) // 2
        m = m.transform(m.size, Image.AFFINE,
                        (1, 0, cx - px // 2, 0, 1, cy - px // 2))

    # Thicken to ~1 grid pixel so the threshold keeps fine strokes.
    r = max(1, int(SS * 0.15 * heavy))
    m = m.filter(ImageFilter.MaxFilter(min(r * 2 + 1, 99)))

    # BOX filter: each grid pixel's value is its coverage.
    m = m.resize((GRID, GRID), Image.BOX)

    return m.point(lambda v: 255 if v >= THRESH else 0)


def sheet(name, cp, ink, suffix, out=None):
    heavy = HEAVY.get(name, 1.0)
    m = grid_mask(cp, heavy)

    if not m.getbbox():
        print("make_retro_icons: %s vanished at %dpx" % (name, GRID),
              file=sys.stderr)
        return 0

    # NEAREST keeps grid pixels square.
    m = m.resize((GRID * SCALE, GRID * SCALE), Image.NEAREST)

    img = Image.new("RGBA", m.size, ink + (0,))
    img.putalpha(m)
    img.save(os.path.join(out or OUT, name + suffix + ".png"))

    return sum(1 for v in m.getdata() if v) // (SCALE * SCALE)


def main():
    if not os.path.isfile(FA):
        print("make_retro_icons: Font Awesome not found at %s" % FA,
              file=sys.stderr)
        return 1

    os.makedirs(OUT, exist_ok=True)

    for name, cp in ICONS:
        on = sheet(name, cp, INK, "_r")
        sheet(name, cp, INK_HOT, "H_r")

        # Under ~10% coverage reads as a speck; over ~50% as a blob.
        print("%-20s %3d/%d cells  %4.1f%%"
              % (name, on, GRID * GRID, 100.0 * on / (GRID * GRID)))

    print("wrote %d icons to %s" % (len(ICONS) * 2, os.path.normpath(OUT)))

    for name, cp, dest in FOREIGN:
        d = os.path.join(HERE, dest)
        if not os.path.isdir(d):
            raise SystemExit("no such mod folder: %s" % os.path.normpath(d))

        on = sheet(name, cp, INK, "_r", d)
        sheet(name, cp, INK_HOT, "H_r", d)

        print("%-20s %3d/%d cells  %4.1f%%  -> %s"
              % (name, on, GRID * GRID, 100.0 * on / (GRID * GRID),
                 os.path.normpath(d)))

    return 0


if __name__ == "__main__":
    sys.exit(main())
