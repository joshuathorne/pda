"""Generate the UAC Station nine-slice art (graphics/pdaui/pda_panel9.png, pda_plate9.png).

Run: python tools/make_ui_slices.py; paste the printed insets into CSH_ResultsPage.SkinFor. Exit 1 if an edge smears.
"""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaui")

SS = 4                      # supersample factor

# Colours from PDA_Skin.Station(); baked into the PNGs.
EDGE = (206, 226, 232)      # glassEdge
INNER = (60, 84, 92)        # inner shadow

# Baked alpha matching the procedural border's Screen.Dim at 0.40.
EDGE_A = 108
INNER_A = 150
PLATE_FACE = (40, 53, 60)   # chassis
PLATE_HI = (96, 122, 132)   # top edge
PLATE_LO = (10, 15, 18)     # bottom edge
PLATE_END = (150, 180, 190)  # diagonal end

# Panel. Sizes are final px; PDA_Layout's unit is 1.0 at 1920x1080.
PANEL = 96                  # square: one inset serves both axes
PANEL_INSET = 28
PANEL_CHAMFER = 15          # top-left and bottom-right corners
PANEL_RULE = 2              # bezel thickness
PANEL_TICK = 9              # corner tick length

# Plate
PLATE_W, PLATE_H = 160, 46
PLATE_SLANT = 26            # width of the diagonal right end
PLATE_LEFT = 6              # left inset

# Top and bottom insets each take half the height, so the right-hand corner
# cells hold the whole slant. Stretched cells must be constant along their stretch axis.
PLATE_SEAM_AT = 0.68        # seam position, fraction of height

# +4 px margin: LANCZOS bleed from the transparent wedge must stay out of the stretched cell.
PLATE_RIGHT = PLATE_SLANT + 4


def px(v):
    return int(round(v * SS))


def panel():
    """Return the chamfered bezel with a transparent centre (the skin draws the fill)."""
    n = px(PANEL)
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    rule = px(PANEL_RULE)
    cut = px(PANEL_CHAMFER)

    # Chamfer matches PDA_Chrome.Panel's procedural one.
    half = rule // 2
    lo, hi = half, n - half - 1

    pts = [
        (lo + cut, lo), (hi, lo),                 # top edge
        (hi, hi - cut), (hi - cut, hi),           # bottom-right chamfer
        (lo, hi), (lo, lo + cut),                 # left edge
        (lo + cut, lo),                           # top-left chamfer
    ]
    d.line(pts, fill=EDGE + (EDGE_A,), width=rule, joint="curve")

    # Inner shadow on the top and left edges.
    off = rule * 2
    d.line([(lo + cut + off, lo + off), (hi - off, lo + off)],
           fill=INNER + (INNER_A,), width=rule)
    d.line([(lo + off, lo + cut + off), (lo + off, hi - off)],
           fill=INNER + (INNER_A,), width=rule)

    # Ticks in the square corners; corner cells never stretch.
    t = px(PANEL_TICK)
    ins = px(10)
    d.line([(hi - ins - t, lo + ins), (hi - ins, lo + ins)],
           fill=EDGE + (EDGE_A,), width=rule)       # top-right
    d.line([(lo + ins, hi - ins), (lo + ins + t, hi - ins)],
           fill=EDGE + (EDGE_A,), width=rule)       # bottom-left

    return img.resize((PANEL, PANEL), Image.LANCZOS)


def plate():
    """Return the flat header bar: top and bottom edge lines and a diagonal right end."""
    w, h = px(PLATE_W), px(PLATE_H)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    slant = px(PLATE_SLANT)
    band = px(2)

    # Bottom edge is the long one; the cut runs top-left to bottom-right.
    d.polygon([(0, 0), (w - slant, 0), (w, h), (0, h)],
              fill=PLATE_FACE + (255,))

    d.polygon([(0, 0), (w - slant, 0), (w - slant, band), (0, band)],
              fill=PLATE_HI + (255,))
    d.rectangle([0, h - band, w, h], fill=PLATE_LO + (255,))

    d.line([(w - slant, 0), (w, h)], fill=PLATE_END + (255,), width=band)

    return img.resize((PLATE_W, PLATE_H), Image.LANCZOS)


def check(img, name, l, t, r, b):
    """Return True when every edge cell is constant along its stretch axis; warn otherwise."""
    w, h = img.size
    bad = []

    # Left and right cells stretch vertically: rows must match.
    for x0, x1, tag in ((0, l, "left"), (w - r, w, "right")):
        if x1 <= x0:
            continue
        rows = {img.crop((x0, y, x1, y + 1)).tobytes()
                for y in range(t + 1, h - b - 1)}
        if len(rows) > 1:
            bad.append("%s edge varies down its %d rows" % (tag, h - b - t - 2))

    # Top and bottom cells stretch horizontally: columns must match.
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

    # Top and bottom insets sum to PLATE_H.
    ph = PLATE_H // 2
    q = plate()
    q.save(os.path.join(OUT, "pda_plate9.png"))
    ok2 = check(q, "pda_plate9", PLATE_LEFT, ph, PLATE_RIGHT, PLATE_H - ph)
    print("pda_plate9.png  %dx%d  insets %d/%d/%d/%d  %s"
          % (q.width, q.height, PLATE_LEFT, ph, PLATE_RIGHT, PLATE_H - ph,
             "stretch-safe" if ok2 else "SMEARS"))

    # CSH_ResultsPage.SkinFor repeats these insets; paste this output there.
    print()
    print("  ZScript, for CSH_ResultsPage.SkinFor:")
    print('    s.SetPanelArt("Graphics/pdaui/pda_panel9.png", %d, %d, %d, %d);'
          % (PANEL_INSET, PANEL_INSET, PANEL_INSET, PANEL_INSET))
    print('    s.SetPlateArt("Graphics/pdaui/pda_plate9.png", %d, %d, %d, %d);'
          % (PLATE_LEFT, ph, PLATE_RIGHT, PLATE_H - ph))

    return 0 if (ok1 and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())
