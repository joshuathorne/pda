"""Generate the 1-bit rail icon set, <stem>_r, into graphics/: a theme asks for it with iconSuffix=_r.

Run: python tools/make_retro_icons.py (Pillow + fontawesomefree in E:/tmp/pylibs).
"""
import os
import sys

from make_icons import FA, GLYPH, GRAPHICS, SIZE
from PIL import Image, ImageDraw, ImageFilter, ImageFont

GRID = 18               # logical pixel grid
SCALE = SIZE // GRID    # final size matches the full-color icons
SS = 16                 # supersample per grid pixel

THRESH = 132            # grid pixel is on at or above this coverage (0-255)

INK = (222, 236, 240)

# (path under graphics/, codepoint). Seven glyphs differ from make_icons.py's, whose detail
# blurs at 18x18: map->table-cells, khanda->crosshairs, hand-fist->star, gear->sliders,
# compass->map, circle-play->play, volume-xmark->volume-off. Coverage reads best between 25% and 52%.
ICONS = [
    ("pdaicon/csh_tab_results",   0xF080),   # chart-bar
    ("pdaicon/csh_tab_bestiary",  0xF54C),   # skull
    ("pdaicon/csh_tab_progress",  0xF00A),   # table-cells
    ("pdaicon/csh_tab_save",      0xF0C7),   # floppy-disk
    ("pdaicon/csh_tab_load",      0xF07C),   # folder-open
    ("pdaicon/csh_tab_armory",    0xF05B),   # crosshairs
    ("pdaicon/csh_tab_skills",    0xF005),   # star
    ("pdaicon/csh_tab_equipment", 0xF552),   # toolbox
    ("pdaicon/csh_tab_settings",  0xF1DE),   # sliders
    # 22.2% with ring and gap intact.
    ("pdaicon/csh_tab_quit",      0xF011),   # power-off
    ("pda_tab_cards",             0xF24D),   # clone
    # 20.1% with every line intact.
    ("pdaicon/pda_tab_loadout",   0xF0AE),   # list-check
    ("pdaicon/pda_tab_map",       0xF279),   # map
    ("pdaicon/pda_tab_newgame",   0xF04B),   # play
    ("pdaicon/pda_tab_replaceui", 0xF362),   # arrow-right-arrow-left
    ("pdaicon/pda_tab_layout",    0xF5CB),   # vector-square
    ("pdaicon/pda_tab_modsettings", 0xF12E), # puzzle-piece
    ("pdaicon/pda_tab_help",      0xF05A),   # circle-info
    # The master volume's speaker by its level (PDA_Volume). Silent is the bare speaker: volume-xmark's x blurs
    # into a block at 18x18.
    ("pdaicon/pda_volume_high",   0xF028),   # volume-high
    ("pdaicon/pda_volume_low",    0xF027),   # volume-low
    ("pdaicon/pda_volume_off",    0xF026),   # volume-off
]


def grid_mask(cp):
    """Return the glyph as a hard-edged GRID x GRID mask."""
    px = GRID * SS
    font = ImageFont.truetype(FA, int(px * GLYPH))

    m = Image.new("L", (px, px), 0)
    d = ImageDraw.Draw(m)
    d.text((px // 2, px // 2), chr(cp), font=font, fill=255, anchor="mm")

    # Re-center on the ink; some Font Awesome glyphs sit off-center in the em box.
    bb = m.getbbox()
    if bb:
        cx = (bb[0] + bb[2]) // 2
        cy = (bb[1] + bb[3]) // 2
        m = m.transform(m.size, Image.AFFINE,
                        (1, 0, cx - px // 2, 0, 1, cy - px // 2))

    # Thicken to ~1 grid pixel so the threshold keeps fine strokes.
    r = max(1, int(SS * 0.15))
    m = m.filter(ImageFilter.MaxFilter(r * 2 + 1))

    # BOX filter: each grid pixel's value is its coverage.
    m = m.resize((GRID, GRID), Image.BOX)

    return m.point(lambda v: 255 if v >= THRESH else 0)


def sheet(name, cp, out):
    """Write out/<name>_r.png; return the lit grid cells."""
    m = grid_mask(cp)

    if not m.getbbox():
        print("make_retro_icons: %s vanished at %dpx" % (name, GRID),
              file=sys.stderr)
        return 0

    on = m.histogram()[255]

    # NEAREST keeps grid pixels square.
    m = m.resize((GRID * SCALE, GRID * SCALE), Image.NEAREST)

    img = Image.new("RGBA", m.size, INK + (0,))
    img.putalpha(m)
    img.save(os.path.join(out, name + "_r.png"))

    return on


def main():
    if not os.path.isfile(FA):
        print("make_retro_icons: Font Awesome not found at %s" % FA,
              file=sys.stderr)
        return 1

    for path, cp in ICONS:
        out = os.path.join(GRAPHICS, os.path.dirname(path))
        on = sheet(os.path.basename(path), cp, out)
        print("%-26s %3d/%d cells  %4.1f%%"
              % (path, on, GRID * GRID, 100.0 * on / (GRID * GRID)))

    return 0


if __name__ == "__main__":
    sys.exit(main())
