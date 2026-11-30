"""
Generates the 1-bit rail icons the "UAC Station" PDA skin asks for.

`PDA_Skin.Station()` sets `iconSuffix = "_r"`, and `PDA_Skin.ResolveIcon`
looks for `<stem>_r.png` before the declared path - so this script is what
turns that lookup from a miss into a second icon set. Deleting its output is
safe: the rail falls back to the art `make_icons.py` makes.

WHAT MAKES AN ICON READ AS 1997, measured by making the alternatives and
looking at them:

  it is RASTERISED SMALL, not scaled small. The glyph is rendered, thickened
  and reduced to an 18x18 grid, hard-thresholded so no pixel is partly on,
  and only then blown back up with NEAREST. A modern icon shrunk to 72px is
  a smooth icon; one drawn on an 18px grid has stair-stepped diagonals and
  strokes that snap to whole pixels, and that is the whole effect.
  it has NO OUTLINE. make_icons.py dilates each glyph's mask into a heavy
  black ring so the art survives over the intermission's own backdrop. These
  sit in a rail on an opaque slate ground with nothing to survive, and a
  ring at this size eats a third of the picture.
  it is ONE COLOUR. No core, no highlight, no gradient.

THICKENING IS NOT WHAT SAVES A GLYPH - CHOOSING ANOTHER ONE IS. The first
sheet thickened hard to hold the original set together and produced eleven
blobs at 60-80% coverage. The fix was the ICONS table below, not the filter:
with six glyphs re-chosen the thicken drops to a touch, coverage lands at
25-52%, and HEAVY is empty. A MaxFilter still runs, sized so the thinnest
stroke is about one grid pixel wide, because a hairline that falls under the
threshold is deleted rather than thinned.

Run:  python tools/make_retro_icons.py
Needs Pillow:  pip install --target E:/tmp/pylibs pillow
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FA = ("E:/tmp/pylibs/fontawesomefree/static/fontawesomefree/otfs/"
      "Font Awesome 6 Free-Solid-900.otf")

GRID = 18               # the logical pixel grid the icons are drawn on
SCALE = 4               # GRID * SCALE is the final size, matching make_icons
SS = 16                 # supersample per grid pixel while rasterising

GLYPH = 0.76            # glyph height as a fraction of the grid
THRESH = 132            # a grid pixel is on at or above this coverage

# The rail's own pale steel. One colour, no second tone - see the header.
INK = (222, 236, 240)

# The hover sheet, which the framework resolves through the same suffix when
# a consumer asks for an `H` path.
INK_HOT = (255, 255, 255)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaicon")

# THE SET IS NOT make_icons.py's SET, AND THAT IS THE POINT.
#
# Codepoints are copied here rather than imported because SIX OF THE ELEVEN
# ARE DIFFERENT GLYPHS. An 18x18 one-bit grid holds roughly a silhouette and
# nothing else, and six of the originals are drawings rather than
# silhouettes - rendered straight they came out as the blobs the first sheet
# was made of. Thinning the stroke does not save them: a dragon at 18px is
# not a thin dragon, it is a smudge.
#
# So each was re-chosen for a shape that survives, keeping the MEANING and
# the rule make_icons.py already states - two tabs that mean different things
# must not share a shape:
#
#   BESTIARY  dragon      -> skull        a dragon needs limbs to read; a
#                                         skull is two holes and an outline,
#                                         and is the more Doom reading anyway
#   PROGRESS  folded map  -> cell grid    which frees the map for MAP, and a
#                                         grid of cells is literally what
#                                         that destination draws
#   MAP       compass     -> folded map   a compass is a needle inside a ring
#                                         and at this size it is a ring
#   ARMORY    person-rifle-> crosshairs   the figure loses its rifle first,
#                                         which leaves a tab called ARMORY
#                                         showing a man
#   SKILLS    hand-fist   -> star         a fist reduces to a rounded square
#   SETTINGS  gear        -> sliders      teeth are the first thing the
#                                         reduction eats; sliders are three
#                                         rules and three knobs and cannot
#                                         break
#
# NEWGAME keeps a play mark but drops the ring round it, for the same reason
# the compass lost: at 18px a thin ring is the only thing that reads, so the
# triangle inside it disappears.
ICONS = [
    ("csh_tab_results",  0xF080),   # chart-bar
    ("csh_tab_bestiary", 0xF54C),   # skull
    ("csh_tab_progress", 0xF00A),   # table-cells
    ("csh_tab_save",     0xF0C7),   # floppy-disk
    ("csh_tab_load",     0xF07C),   # folder-open
    ("csh_tab_armory",   0xF05B),   # crosshairs
    ("csh_tab_skills",   0xF005),   # star
    ("csh_tab_equipment", 0xF552),  # toolbox - see make_icons.py
    ("csh_tab_settings", 0xF1DE),   # sliders

    # The same power-off the full-size set uses - see make_icons.py for the
    # seven candidates. Unusually it needs no re-choosing here: measured on
    # this grid it lands at 22.2% coverage with the ring and its gap both
    # intact, where circle-xmark comes to 43.8% and loses the X inside it.
    ("csh_tab_quit",     0xF011),   # power-off
]

# The same three contributed destinations make_icons.py draws, in the 1-bit
# treatment, written into the mods that own them. See make_icons.py for why
# these glyphs. Measured on this grid: clone 41.7%, heart 36.4%,
# earth-americas 36.1% - inside the 25-52% band the set already sits in, and
# none needs a HEAVY entry.
FOREIGN = [
    ("pda_tab_cards",     0xF24D, "../../pda/graphics"),
    # 20.1% on this grid, UNDER the 25-52% band above, and looked at rather
    # than propped up: the band was measured over silhouettes and this glyph
    # is linework - three rules and two ticks, all of them intact. A HEAVY
    # entry would thicken it into a solid block. Rendered beside all thirteen
    # existing rail glyphs before it was picked; see make_icons.py.
    ("pda_tab_loadout",   0xF0AE, "../../pda/graphics/pdaicon"),
    ("fm_tab_encounters", 0xF004, "../../FuckableMonsters/hand/graphics"),
    ("pdacat_tab_planet", 0xF57D, "../../pda_catalog/build/icons"),
]

# A per-glyph thicken multiplier, for strokes still too fine after the
# standard pass.
#
# EMPTY, and that is the finding: once the six drawings above were traded for
# six silhouettes, nothing needed propping up. It stays because the next glyph
# added will, and because an empty exception table is worth more than none -
# it says the standard pass was checked against every icon rather than tuned
# until the loudest one looked right.
HEAVY = {}


def grid_mask(cp, heavy=1.0):
    """One glyph, reduced to a hard-edged GRID x GRID mask."""
    px = GRID * SS
    font = ImageFont.truetype(FA, int(px * GLYPH))

    m = Image.new("L", (px, px), 0)
    d = ImageDraw.Draw(m)
    d.text((px // 2, px // 2), chr(cp), font=font, fill=255, anchor="mm")

    # Re-centre on the inked pixels; Font Awesome glyphs are not all centred
    # on their own em box. Same correction make_icons.py makes.
    bb = m.getbbox()
    if bb:
        cx = (bb[0] + bb[2]) // 2
        cy = (bb[1] + bb[3]) // 2
        m = m.transform(m.size, Image.AFFINE,
                        (1, 0, cx - px // 2, 0, 1, cy - px // 2))

    # Thicken so the thinnest stroke is about one grid pixel across. Without
    # this the reduction below turns fine geometry into scattered greys that
    # the threshold then deletes outright.
    r = max(1, int(SS * 0.15 * heavy))
    m = m.filter(ImageFilter.MaxFilter(min(r * 2 + 1, 99)))

    # Reduce to the grid with a BOX filter - every high-resolution pixel
    # weighs the same, so a grid pixel's value is literally its coverage.
    m = m.resize((GRID, GRID), Image.BOX)

    # Hard threshold. This is the step that makes it 1-bit: no pixel is
    # partly on, so no edge is smooth.
    return m.point(lambda v: 255 if v >= THRESH else 0)


def sheet(name, cp, ink, suffix, out=None):
    heavy = HEAVY.get(name, 1.0)
    m = grid_mask(cp, heavy)

    if not m.getbbox():
        print("make_retro_icons: %s vanished at %dpx" % (name, GRID),
              file=sys.stderr)
        return 0

    # NEAREST, so the grid pixels stay square. Any other filter here puts the
    # antialiasing back and undoes the whole point.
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

        # Coverage is the one number worth printing: an icon under about a
        # tenth of the grid has reduced to a speck, and one over about half
        # has thickened into a blob. Both are visible in the figure before
        # they are visible on the rail.
        print("%-20s %3d/%d cells  %4.1f%%"
              % (name, on, GRID * GRID, 100.0 * on / (GRID * GRID)))

    print("wrote %d icons to %s" % (len(ICONS) * 2, os.path.normpath(OUT)))

    # The contributed tabs' art, into the mods that contribute them.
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
