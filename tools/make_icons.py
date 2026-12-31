"""Render the PDA's outlined full-color icons from Font Awesome 6 Free Solid into graphics/, and beside each rail icon
a line drawing of it, NAME_o.png (skin role iconSuffix=_o: EMPLOYEE DATA DEVICE).

Run: python tools/make_icons.py
     python tools/make_icons.py NAME CODEPOINT OUTDIR   (a consumer's rail icon: NAME.png and NAME_r.png)
Needs Pillow and fontawesomefree in E:/tmp/pylibs (pip install --target E:/tmp/pylibs fontawesomefree).
Font Awesome Free is CC BY 4.0 / SIL OFL 1.1; credits.txt lists every icon.
element_frames also makes the arcade's cshicon set (joshs_arcade_doom/tools/make_icons.py).
"""
import os
import sys

sys.path.insert(0, "E:/tmp/pylibs")
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FA = ("E:/tmp/pylibs/fontawesomefree/static/fontawesomefree/otfs/"
      "Font Awesome 6 Free-Solid-900.otf")

SS = 6              # supersample
SIZE = 72           # final icon size, pixels
OUTLINE = 3         # outline thickness, final pixels
GLYPH = 0.76        # glyph height as a fraction of the icon, leaving outline room

# Rail icon fill, the chrome's pale blue.
FILL = (165, 205, 235)

# Carets draw at ~24px; OUTLINE is in final pixels, so they render larger.
CARET_SIZE = 96

HERE = os.path.dirname(os.path.abspath(__file__))
GRAPHICS = os.path.join(HERE, "..", "graphics")

# Element pips: (name, codepoint, fill). The arcade draws the same set.
ELEMENTS = [
    ("csh_el_fire",  0xF06D, (255, 118, 10)),   # fire
    ("csh_el_ice",   0xF2DC, (90, 215, 255)),   # snowflake
    ("csh_el_elec",  0xF0E7, (255, 232, 40)),   # bolt
    ("csh_el_acid",  0xF780, (140, 255, 40)),   # biohazard
    # Salmon matches the DamBrick damage-number color.
    ("csh_el_blast", 0xE4DC, (255, 120, 95)),   # burst
]

# (path under graphics/, codepoint), filled with FILL. Codepoints are private-use-area; each tab
# needs a distinct shape. Glyphs must be solid: the dilate outline swallows thin strokes and
# fragments detached parts. Rail icons draw at 30 design units and 18px on the retro grid
# (make_retro_icons.py); check new picks at both sizes. Pro-only codepoints (f507 gun,
# f5d4 backpack, e07b) render as tofu.
RAIL = [
    ("pdaicon/csh_tab_results",   0xF080),   # chart-bar
    ("pdaicon/csh_tab_bestiary",  0xF54C),   # skull
    ("pdaicon/csh_tab_progress",  0xF279),   # map
    ("pdaicon/csh_tab_save",      0xF0C7),   # floppy-disk
    ("pdaicon/csh_tab_load",      0xF07C),   # folder-open
    ("pdaicon/csh_tab_armory",    0xF66D),   # khanda
    ("pdaicon/csh_tab_skills",    0xF6DE),   # hand-fist
    ("pdaicon/csh_tab_equipment", 0xF552),   # toolbox
    ("pdaicon/csh_tab_settings",  0xF013),   # gear
    ("pdaicon/csh_tab_quit",      0xF011),   # power-off
    ("pda_tab_cards",             0xF24D),   # clone
    ("pdaicon/pda_tab_loadout",   0xF0AE),   # list-check
    ("pdaicon/pda_tab_map",       0xF14E),   # compass
    ("pdaicon/pda_tab_newgame",   0xF144),   # circle-play
    ("pdaicon/pda_tab_replaceui", 0xF362),   # arrow-right-arrow-left
    ("pdaicon/pda_tab_layout",    0xF5CB),   # vector-square
    ("pdaicon/pda_tab_modsettings", 0xF12E), # puzzle-piece
    ("pdaicon/pda_tab_help",      0xF05A),   # circle-info
]

# (path under graphics/, codepoint): white glyphs with no outline, which a page draws in a skin's ink (DTA_FillColor);
# an outline would fill the gaps between a glyph's strokes. The master volume's speaker by its level (PDA_Volume).
STENCILS = [
    ("pdaicon/pda_volume_high",   0xF028),   # volume-high
    ("pdaicon/pda_volume_low",    0xF027),   # volume-low
    ("pdaicon/pda_volume_off",    0xF6A9),   # volume-xmark
]

# The line drawings: the glyph's own edges, its holes' too, as a white stroke this many final pixels wide, drawn as a
# stencil in a skin's ink. Rail icons stand 30 design units, 30 to 40 screen pixels: a stroke stays two samples wide
# under nearest filtering.
LINE = 4.5

# Results-grid scroll carets, at CARET_SIZE.
CARETS = [
    ("pdaicon/csh_caretup", 0xF0D8, (210, 210, 220)),   # caret-up
    ("pdaicon/csh_caretdn", 0xF0D7, (210, 210, 220)),   # caret-down
]


def glyph_mask(cp, size=SIZE):
    """Render one Font Awesome glyph centered on the canvas as an alpha mask."""
    px = size * SS
    font = ImageFont.truetype(FA, int(px * GLYPH))

    m = Image.new("L", (px, px), 0)
    d = ImageDraw.Draw(m)
    d.text((px // 2, px // 2), chr(cp), font=font, fill=255, anchor="mm")

    # Re-center on inked pixels; some glyphs are off-center in their em box.
    bb = m.getbbox()
    if not bb:
        raise SystemExit("glyph U+%04X rendered empty" % cp)
    cx = (bb[0] + bb[2]) // 2
    cy = (bb[1] + bb[3]) // 2
    return m.transform(m.size, Image.AFFINE, (1, 0, cx - px // 2, 0, 1, cy - px // 2))


def finish(mask, fill, hot=False, size=SIZE):
    """Mask -> outlined, filled, downscaled RGBA icon; the outline is a mask dilate."""
    r = OUTLINE * SS
    grown = mask.filter(ImageFilter.MaxFilter(min(r * 2 + 1, 99)))

    img = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    img.paste((0, 0, 0, 255), (0, 0), grown)
    img.paste(Image.new("RGBA", mask.size, fill + (255,)), (0, 0), mask)

    if hot:
        core = mask.filter(ImageFilter.MinFilter(min(r * 2 + 1, 99)))
        pale = tuple(min(255, int(c + (255 - c) * 0.62)) for c in fill)
        img.paste(Image.new("RGBA", mask.size, pale + (255,)), (0, 0), core)

    return img.resize((size, size), Image.LANCZOS)


def stencil(mask, size=SIZE):
    """Mask -> white RGBA glyph, alpha from the mask, downscaled."""
    img = Image.new("RGBA", mask.size, (255, 255, 255, 0))
    img.putalpha(mask)
    return img.resize((size, size), Image.LANCZOS)


def lines(mask, size=SIZE):
    """Mask -> white RGBA line drawing of its edges: the mask less its core LINE final pixels in."""
    r = int(round(LINE * SS / 2)) * 2 + 1
    core = mask.filter(ImageFilter.MinFilter(r))
    edge = Image.fromarray(np.clip(np.asarray(mask, dtype=int) - np.asarray(core, dtype=int), 0, 255).astype("uint8"))
    img = Image.new("RGBA", mask.size, (255, 255, 255, 0))
    img.putalpha(edge)
    return img.resize((size, size), Image.LANCZOS)


def pair(name, cp, out):
    """Write out/NAME.png (full color) and out/NAME_r.png (the 1-bit rail icon set); return the lit retro cells."""
    import make_retro_icons

    finish(glyph_mask(cp), FILL).save(os.path.join(out, name + ".png"))
    return make_retro_icons.sheet(name, cp, out)


def element_frames(out, hot=True):
    """Write out/NAME.png for every element, and the highlighted out/NAMEH.png when `hot`."""
    for name, cp, fill in ELEMENTS:
        mask = glyph_mask(cp)
        finish(mask, fill).save(os.path.join(out, name + ".png"))
        if hot:
            finish(mask, fill, True).save(os.path.join(out, name + "H.png"))
        print("%-26s U+%04X%s" % (name, cp, "  +H" if hot else ""))


def main():
    if not os.path.isfile(FA):
        raise SystemExit("Font Awesome OTF not found at %s - "
                         "pip install --target E:/tmp/pylibs fontawesomefree" % FA)

    if len(sys.argv) == 4:
        name, cp, out = sys.argv[1], int(sys.argv[2], 16), sys.argv[3]
        if not os.path.isdir(out):
            raise SystemExit("no such folder: %s" % out)
        pair(name, cp, out)
        print("%-20s U+%04X  -> %s" % (name, cp, os.path.normpath(out)))
        return
    if len(sys.argv) != 1:
        raise SystemExit(__doc__)

    # Read by integrations/arcade/data.txt.
    element_frames(os.path.join(GRAPHICS, "pdaicon"), hot=False)

    for path, cp in RAIL:
        mask = glyph_mask(cp)
        finish(mask, FILL).save(os.path.join(GRAPHICS, path + ".png"))
        lines(mask).save(os.path.join(GRAPHICS, path + "_o.png"))
        print("%-26s U+%04X  +_o" % (path, cp))

    for path, cp in STENCILS:
        stencil(glyph_mask(cp)).save(os.path.join(GRAPHICS, path + ".png"))
        print("%-26s U+%04X  stencil" % (path, cp))

    for path, cp, fill in CARETS:
        finish(glyph_mask(cp, CARET_SIZE), fill, False, CARET_SIZE).save(
            os.path.join(GRAPHICS, path + ".png"))
        print("%-26s U+%04X  %dpx" % (path, cp, CARET_SIZE))


if __name__ == "__main__":
    main()
