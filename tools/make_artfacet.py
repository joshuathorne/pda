"""Generate the FACET theme's art into graphics/pdafacet/ (pda_classes/shell/facet.txt).

Run: python tools/make_artfacet.py [part...]     (default: every part)
Needs numpy and Pillow.

| Part   | Files                         | What                                                                      |
| ground | field.png                     | a field of triangles on the page's navy: blue falling from the top right, copper rising from the foot, calmer along it where the hints are read |
| glass  | panel9, button9, button9_on   | navy glass cut at the top-right and bottom-left corners, edged in steel; a chosen button edged in blue |
| list   | row9, strip9, cell9_on        | the open name on a blue band, a bar down its left edge; the bar's glass strip and its open cell |
| scan   | facet, node                   | between destinations: a white triangle the PDA lays as a lattice lit behind the seeker lines (seekFacetArt), and the node where they cross (seekNodeArt) |

One pixel is a design unit, except the ground. Each part seeds its own generator, so one made alone matches a full
run.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

import themeart as ta
from themeart import edges_of, nine, over, shape, solid, strokes

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "pdafacet"
OUT = os.path.join(HERE, "..", "graphics", FOLDER)

GLASS = np.array([8, 17, 28.0])
STEEL = np.array([47, 85, 119.0])
BLUE = np.array([79, 179, 255.0])
COPPER = np.array([224, 135, 74.0])


def save(im, name):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name + ".png")
    im.save(p, optimize=True)
    print("%-24s %4dx%-4d" % (FOLDER + "/" + os.path.basename(p), im.width, im.height))


def report(role, name, ins):
    ta.report(FOLDER, role, name, ins)


def cut(w, h, c, inset=0.0):
    """The outline points of a box with its top-right and bottom-left corners cut by c."""
    a, b = inset, inset
    r, s = w - inset, h - inset
    return [(a, b), (r - c, b), (r, b + c), (r, s), (a + c, s), (a, s - c)]


# The ground: triangles in a staggered grid, each outlined and faintly filled. Blue ones fall from the top right
# and copper ones rise from the foot; the middle, where the page is read, stays clear.

def ground():
    ta.seed(5101)
    w, h, step = 1920, 1080, 44
    rise = step * 0.866
    rng = ta.rng
    fill = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(fill)
    for gy in range(-1, int(h / rise) + 2):
        for gx in range(-1, w // step + 2):
            x = gx * step + (step / 2 if gy % 2 else 0)
            y = gy * rise
            v = (y + rise / 2) / h
            # Blue in the top-right corner only; copper from two thirds down, brightest just above the foot and
            # faint along it, where the hints are read. The middle stays clear.
            blue = max(0.0, (x / w) + (1 - v) * 0.8 - 1.05) * 2.2
            copper = max(0.0, (v - 0.62) / 0.26) ** 1.3 if v < 0.88 else 0.3
            if rng.random() > 0.4:
                continue
            col, k, most = (COPPER, copper, 0.30) if copper > blue else (BLUE, blue, 0.20)
            if k <= 0:
                continue
            a = most * min(1.0, k) * rng.uniform(0.35, 1.0)
            up = rng.random() < 0.5
            tri = [(x, y + (rise if up else 0)), (x + step / 2, y + (0 if up else rise)), (x + step, y + (rise if up else 0))]
            tri = [(px * 2, py * 2) for px, py in tri]
            c = tuple(int(v) for v in col)
            d.polygon(tri, fill=c + (int(255 * a / 4),), outline=c + (int(255 * a),), width=2)
    save(fill.resize((w, h), Image.LANCZOS), "field")


# Glass: navy plates cut at two corners, edged in steel.

def glass():
    ta.seed(5102)

    # The panel carries its own glass (panelFill=0), so the cut corners stay cut.
    n, c, ins = 128, 16, 48
    pts = cut(n, n, c, 0.5)
    body = shape((n, n), pts)
    line = strokes(n, n, edges_of(pts, 1.0))
    rgb = np.broadcast_to(GLASS, (n, n, 3)).copy()
    a = body * 0.85
    rgb, a = over((rgb, a), np.broadcast_to(STEEL, (n, n, 3)), line * 0.95)
    im = solid(rgb, a * 255)
    insets = (ins, ins, ins, ins)
    nine(im, insets)
    save(im, "panel9")
    report("panelArt", "panel9", insets)

    # Buttons, chips and key caps: glass edged in steel; the chosen one blue-tinted, edged in blue.
    n, c, ins = 40, 6, 12
    pts = cut(n, n, c, 0.5)
    body = shape((n, n), pts)
    for name, on in (("button9", False), ("button9_on", True)):
        line = strokes(n, n, edges_of(pts, 2.0 if on else 1.0))
        rgb = np.broadcast_to(np.array([14, 46, 78.0]) if on else np.array([12, 22, 34.0]), (n, n, 3)).copy()
        a = body * (0.92 if on else 0.88)
        rgb, a = over((rgb, a), np.broadcast_to(BLUE if on else STEEL, (n, n, 3)), line * (1.0 if on else 0.9))
        im = solid(rgb, a * 255)
        insets = (ins, ins, ins, ins)
        nine(im, insets)
        save(im, name)
        report("buttonOnArt" if on else "buttonArt", name, insets)


# The list and the bar: the open name on a faint blue band with a solid bar down its left edge; along the top or
# bottom, a strip of the glass, the open cell underlined in blue.

def lists():
    ta.seed(5103)

    w, h, ins = 48, 28, (8, 6, 8, 6)
    x = np.ones((h, 1)) * np.arange(w, dtype=float)[None, :]
    rgb = np.broadcast_to(BLUE, (h, w, 3)).copy()
    a = np.full((h, w), 0.16)
    a = np.where(x < 4, 1.0, a)
    im = solid(rgb, a * 255)
    nine(im, ins)
    save(im, "row9")
    report("rowArt", "row9", ins)

    w, h, ins = 64, 24, (12, 5, 12, 5)
    y = np.arange(h, dtype=float)[:, None] * np.ones((1, w))
    rgb = np.broadcast_to(GLASS, (h, w, 3)).copy()
    a = np.full((h, w), 0.85)
    rgb = np.where((y >= h - 1)[..., None], STEEL, rgb)
    a = np.where(y >= h - 1, 0.95, a)
    im = solid(rgb, a * 255)
    nine(im, ins, sides=False)
    save(im, "strip9")
    report("barStripArt", "strip9", ins)

    w, h, ins = 32, 28, (6, 6, 6, 6)
    y = np.arange(h, dtype=float)[:, None] * np.ones((1, w))
    rgb = np.broadcast_to(BLUE, (h, w, 3)).copy()
    a = np.where(y >= h - 3, 1.0, 0.16)
    im = solid(rgb, a * 255)
    nine(im, ins)
    save(im, "cell9_on")
    report("barCellOnArt", "cell9_on", ins)


# The scan: a white upright triangle, its edge solid and its body faint, that the PDA tints in `seek` and lays as a
# lattice; and the node where the lines cross, a light triangle inside an outline.

def scan():
    ta.seed(5104)

    w, h, ins = 192, 166, 10
    pts = [(ins, h - ins * 0.6), (w / 2, ins * 0.6), (w - ins, h - ins * 0.6)]
    body = shape((w, h), pts)
    edge = strokes(w, h, edges_of(pts, 4.0, 1.0))
    a = np.maximum(body * 0.28, edge)
    save(solid(np.full((h, w, 3), 255.0), a * 255), "facet")

    w, h = 48, 40
    cx, cy = w / 2, 25.0
    inner = [(cx, cy - 11), (cx + 10.4, cy + 6.6), (cx - 10.4, cy + 6.6)]
    outer = [(cx, cy - 22), (cx + 20.9, cy + 13.2), (cx - 20.9, cy + 13.2)]
    rgb = np.broadcast_to(BLUE, (h, w, 3)).copy()
    a = strokes(w, h, edges_of(outer, 1.5, 1.0)) * 0.6
    rgb, a = over((rgb, a), np.broadcast_to(np.array([160, 215, 255.0]), (h, w, 3)), shape((w, h), inner) * 0.95)
    save(solid(rgb, a * 255), "node")


PARTS = {"ground": ground, "glass": glass, "list": lists, "scan": scan}

if __name__ == "__main__":
    for p in sys.argv[1:] or list(PARTS):
        PARTS[p]()
