"""
Generates the nine-slice UI art the "UAC Station" PDA skin stretches.

`PDA_NineSlice` cuts a PNG into nine regions with four insets: the corners
draw at a fixed size, the edges stretch along one axis, the centre stretches
on both. So these two files are correct borders at any panel size, and the
detail in their corners stays the same size whatever they are stretched to.

WHAT AUTHORING FOR A NINE-SLICE ACTUALLY CONSTRAINS - and it is the whole
reason this is a script rather than a drawing:

  AN EDGE MUST BE CONSTANT ALONG THE AXIS IT STRETCHES. The left and right
  edge cells stretch vertically, so their every row must be identical; the
  top and bottom cells stretch horizontally, so their every column must be.
  Any detail that varies along the stretch axis smears. Detail therefore
  lives in the CORNERS, which never stretch.
  THE CENTRE IS TRANSPARENT on the panel. PDA_Chrome.Panel lays its fill and
  its scanline ground first and draws this over them, so the art supplies a
  bezel and the skin keeps supplying the background. A baked-in centre would
  take the skin's `panelFill` and `panelScan` out of play.
  INSETS LAND ON WHOLE PIXELS WITH A PIXEL OF MARGIN. A stretched edge is
  sampled with filtering, so a slice boundary sitting exactly on a hard
  colour change bleeds its neighbour along the seam.

THE PLATE IS A SPECIAL CASE WORTH UNDERSTANDING. A header bar needs a
DIAGONAL right end, and a diagonal cannot come from a right-edge cell -
that cell stretches vertically, and a slant varies along exactly that axis.
It works anyway because the plate has no vertical middle: top and bottom
insets each take half the height, so the two right-hand CORNER cells meet
and between them hold the whole slant at a fixed width. That is why the
plate's top and bottom insets below sum to PLATE_H.

THE INSETS ARE REPEATED IN ZSCRIPT, in CSH_ResultsPage.SkinFor, because
nothing can read this file at run time. They are printed at the end of a run
as the exact call to paste, so the two cannot drift silently.

Authored at design scale: PDA_Layout's unit is 1.0 at 1920x1080, and
PDA_NineSlice scales corners by that unit, so a 46px plate here is 46 design
units on screen.

Run:  python tools/make_ui_slices.py
Needs Pillow:  pip install --target E:/tmp/pylibs pillow
"""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaui")

SS = 4                      # supersample, for the diagonals

# The UAC Station palette, taken off PDA_Skin.Station() so the art and the
# rectangles it replaces are the same colours. Baked in, which is the one
# real cost of art over procedure: a PNG cannot follow a skin's palette, so a
# second skin wanting this bezel in its own colours needs a second file.
EDGE = (206, 226, 232)      # glassEdge
INNER = (60, 84, 92)        # a shadow just inside the bezel

# OPACITY IS BAKED, and that is the one thing art costs that rectangles do
# not. The procedural border this replaces draws glassEdge through
# Screen.Dim at 0.40, so at full opacity the art came out as a bright band
# where the device had a hairline - measured on a capture, it was the
# loudest thing on the screen. These two carry that 0.40 in the file,
# because a PNG has nowhere else to put it.
EDGE_A = 108
INNER_A = 150
# DARK, matching PDA_Skin.Station()'s chassis. A pale bar was the first
# reading of the concept art and the wrong one: the brightest band on the
# screen sat across the top and pulled the eye off the content every time.
PLATE_FACE = (40, 53, 60)   # chassis
PLATE_HI = (96, 122, 132)   # the lit top edge
PLATE_LO = (10, 15, 18)     # the shadowed bottom edge
PLATE_END = (150, 180, 190)  # the cut, LIGHT against a dark face

# ---------------------------------------------------------------- the panel
PANEL = 96                  # square, so one set of insets serves both axes
PANEL_INSET = 28
PANEL_CHAMFER = 15          # on the top-left and bottom-right, the house cut
PANEL_RULE = 2              # bezel thickness, in final pixels
PANEL_TICK = 9              # the registration tick inside each corner

# ---------------------------------------------------------------- the plate
PLATE_W, PLATE_H = 160, 46
PLATE_SLANT = 26            # the diagonal right end, as GEOMETRY
PLATE_LEFT = 6              # just enough to hold the left edge

# WHERE THE DETAIL CAN GO, and it is the whole shape of this drawing.
#
# The plate has no vertical middle (top and bottom insets each take half the
# height), so there are only SIX cells: three across the top row, three
# across the bottom. The two caps are corner cells and never stretch, so
# anything with structure goes there. The middle two stretch horizontally, so
# everything in them must be constant along x - which allows a vertical roll
# and horizontal seams, and forbids rivets, panel joints or any repeat.
#
# That is why this reads as rolled metal rather than as a textured one: a
# tiling texture is exactly what a nine-slice middle cannot carry.
PLATE_SEAM_AT = 0.68        # where the seam crosses, as a fraction of height

# The right INSET is wider than the slant, for two separate reasons, and
# both were found by check() rather than by looking at the file.
#
# FOUR PIXELS of it are filter margin: the supersampled render is reduced
# with LANCZOS, whose kernel is several pixels wide, so the transparent wedge
# above the cut bleeds back over the face for two or three columns. An inset
# sitting exactly on the geometry puts that bleed in the STRETCHED cell,
# where it smears down the whole bar.
#
# THE OTHER TWENTY HOLD THE SCORE MARKS. They are vertical, so they vary
# along the axis the middle cell stretches, and the first cut drew them at
# x=119..127 against an inset at 130 - inside the stretch, where three ticks
# became three bands the width of the bar. Detail that repeats can only live
# in a cap, and the cap has to be wide enough to contain it.
PLATE_RIGHT = PLATE_SLANT + 4


def px(v):
    return int(round(v * SS))


def panel():
    """A bezel with a transparent centre, cut on the house diagonal."""
    n = px(PANEL)
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    rule = px(PANEL_RULE)
    cut = px(PANEL_CHAMFER)

    # The bezel, as one closed polyline with two corners cut. Top-left and
    # bottom-right only: a box cut on one diagonal reads as deliberate, cut
    # on all four it reads as a rounded rectangle that did not finish. Same
    # call PDA_Chrome.Panel's procedural chamfer makes.
    half = rule // 2
    lo, hi = half, n - half - 1

    pts = [
        (lo + cut, lo), (hi, lo),                 # top edge, after the cut
        (hi, hi - cut), (hi - cut, hi),           # the bottom-right cut
        (lo, hi), (lo, lo + cut),                 # left edge, up to the cut
        (lo + cut, lo),                           # the top-left cut closes it
    ]
    d.line(pts, fill=EDGE + (EDGE_A,), width=rule, joint="curve")

    # A shadow just inside it, on the two edges light would not reach. Two
    # lines rather than a full inner rectangle, because the other two sides
    # are where the bezel catches light and a shadow there reads as a double
    # border.
    off = rule * 2
    d.line([(lo + cut + off, lo + off), (hi - off, lo + off)],
           fill=INNER + (INNER_A,), width=rule)
    d.line([(lo + off, lo + cut + off), (lo + off, hi - off)],
           fill=INNER + (INNER_A,), width=rule)

    # Registration ticks, inside the two SQUARE corners. In the corners on
    # purpose: a corner cell never stretches, so detail put there is the only
    # detail that survives at every panel size.
    t = px(PANEL_TICK)
    ins = px(10)
    d.line([(hi - ins - t, lo + ins), (hi - ins, lo + ins)],
           fill=EDGE + (EDGE_A,), width=rule)       # top-right
    d.line([(lo + ins, hi - ins), (lo + ins + t, hi - ins)],
           fill=EDGE + (EDGE_A,), width=rule)       # bottom-left

    return img.resize((PANEL, PANEL), Image.LANCZOS)


def plate():
    """A FLAT dark bar, cut on the house diagonal.

    Flat on purpose, and it was not always. The first version rolled the face
    light-to-dark, seamed it across, channelled a sill below the seam and
    scored the end - all correct metal, and all wrong: the concept art's
    header is a plain pale band with small dark text on it, and every one of
    those details read as ornament the reference does not have. The art is
    still a PNG so it can be anything; what it should be is plain.

    What is left is the minimum that makes a band read as a surface rather
    than as a fill: one lit line along the top, one darker line along the
    bottom, and the diagonal end.
    """
    w, h = px(PLATE_W), px(PLATE_H)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    slant = px(PLATE_SLANT)
    band = px(2)

    # The face, as a quad cut on the right. The BOTTOM edge is the long one
    # and the cut runs top-left to bottom-right, so the bar leans LEFT -
    # which is the direction every diagonal on this device runs.
    d.polygon([(0, 0), (w - slant, 0), (w, h), (0, h)],
              fill=PLATE_FACE + (255,))

    # One line each way. NOT an emboss: an emboss has a lit face between its
    # two edges, and this face is flat.
    d.polygon([(0, 0), (w - slant, 0), (w - slant, band), (0, band)],
              fill=PLATE_HI + (255,))
    d.rectangle([0, h - band, w, h], fill=PLATE_LO + (255,))

    # The cut, LIGHT, because the face behind it is dark now - a dark cut on
    # a dark bar is the art simply stopping.
    d.line([(w - slant, 0), (w, h)], fill=PLATE_END + (255,), width=band)

    return img.resize((PLATE_W, PLATE_H), Image.LANCZOS)


def check(img, name, l, t, r, b):
    """Assert the edges really are constant along the axis they stretch.

    This is the authoring rule that cannot be seen by looking at the file -
    it only shows up as a smear once the art is stretched - so it is checked
    rather than trusted.
    """
    w, h = img.size
    bad = []

    # Left and right cells stretch vertically: every ROW must match.
    for x0, x1, tag in ((0, l, "left"), (w - r, w, "right")):
        if x1 <= x0:
            continue
        rows = {img.crop((x0, y, x1, y + 1)).tobytes()
                for y in range(t + 1, h - b - 1)}
        if len(rows) > 1:
            bad.append("%s edge varies down its %d rows" % (tag, h - b - t - 2))

    # Top and bottom cells stretch horizontally: every COLUMN must match.
    for y0, y1, tag in ((0, t, "top"), (h - b, h, "bottom")):
        if y1 <= y0:
            continue
        cols = {img.crop((x, y0, x + 1, y1)).tobytes()
                for x in range(l + 1, w - r - 1)}
        if len(cols) > 1:
            bad.append("%s edge varies across its %d columns"
                       % (tag, w - r - l - 2))

    for m in bad:
        print("  WARNING %s: %s" % (name, m), file=sys.stderr)

    return not bad


def main():
    os.makedirs(OUT, exist_ok=True)

    p = panel()
    p.save(os.path.join(OUT, "pda_panel9.png"))
    ok1 = check(p, "pda_panel9", PANEL_INSET, PANEL_INSET, PANEL_INSET,
                PANEL_INSET)
    print("pda_panel9.png  %dx%d  insets %d/%d/%d/%d  %s"
          % (p.width, p.height, PANEL_INSET, PANEL_INSET, PANEL_INSET,
             PANEL_INSET, "stretch-safe" if ok1 else "SMEARS"))

    # Top and bottom sum to the full height: no vertical middle, so the two
    # right-hand corner cells meet and hold the whole diagonal between them.
    ph = PLATE_H // 2
    q = plate()
    q.save(os.path.join(OUT, "pda_plate9.png"))
    ok2 = check(q, "pda_plate9", PLATE_LEFT, ph, PLATE_RIGHT, PLATE_H - ph)
    print("pda_plate9.png  %dx%d  insets %d/%d/%d/%d  %s"
          % (q.width, q.height, PLATE_LEFT, ph, PLATE_RIGHT, PLATE_H - ph,
             "stretch-safe" if ok2 else "SMEARS"))

    # The call to paste into CSH_ResultsPage.SkinFor. Printed rather than
    # left to be copied off the constants, because an inset written out by
    # hand is the one number here that nothing would catch if it were wrong:
    # the art would simply stretch its border at the wrong place.
    print()
    print("  ZScript, for CSH_ResultsPage.SkinFor:")
    print('    s.SetPanelArt("Graphics/pdaui/pda_panel9.png", %d, %d, %d, %d);'
          % (PANEL_INSET, PANEL_INSET, PANEL_INSET, PANEL_INSET))
    print('    s.SetPlateArt("Graphics/pdaui/pda_plate9.png", %d, %d, %d, %d);'
          % (PLATE_LEFT, ph, PLATE_RIGHT, PLATE_H - ph))

    return 0 if (ok1 and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())
