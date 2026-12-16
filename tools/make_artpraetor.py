"""Generate the PRAETOR theme's art into graphics/pdapraetor/ (pda_classes/shell/praetor.txt).

Run: python tools/make_artpraetor.py [part...]     (default: every part)
Needs numpy and Pillow.

| Part   | Files                                   | What                                                        |
| ground | smolder.png, footband.png               | embers rising off the foot of the screen, sparks, a ruled field of crosses; a glass band under the hints |
| glass  | panel9, button9, button9_on             | frosted glass with chamfered corners and a lit edge; a chosen button outlined in red |
| list   | row9, cursor0, cursor1, strip9          | the open name boxed in red, two red chevrons before it; the bar's glass strip |
| burn   | char.jpg, embers.jpg                    | between destinations the page chars and burns through, glowing at the edges (skin roles rotArt, rotArt2) |

One pixel is a design unit, except the screen-sized images. Each part seeds its own generator, so one made alone
matches a full run.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import themeart as ta
from themeart import blur, edges_of, glow, nine, over, shape, solid, strokes

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "pdapraetor"
OUT = os.path.join(HERE, "..", "graphics", FOLDER)

GLASS = np.array([10, 13, 17.0])
EDGE = np.array([178, 202, 222.0])
RED = np.array([232, 53, 42.0])
DEEP = np.array([92, 12, 8.0])
EMBER = np.array([255, 112, 36.0])
HOT = np.array([255, 214, 140.0])


def noise(h, w, cell, octaves=3):
    return ta.noise(h, w, cell, octaves)


def save(im, name, jpg=False):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name + (".jpg" if jpg else ".png"))
    if jpg:
        im.convert("RGB").save(p, quality=88, optimize=True)
    else:
        im.save(p, optimize=True)
    print("%-24s %4dx%-4d" % (FOLDER + "/" + os.path.basename(p), im.width, im.height))


def report(role, name, ins):
    ta.report(FOLDER, role, name, ins)


def ramp(v, stops):
    """v in 0..1 through evenly spaced colors."""
    v = np.clip(v, 0, 1) * (len(stops) - 1)
    i = np.minimum(v.astype(int), len(stops) - 2)
    f = (v - i)[..., None]
    lo = np.array(stops)[i]
    hi = np.array(stops)[i + 1]
    return lo + (hi - lo) * f


def chamfered(w, h, c, inset=0.0):
    """The outline points of a box with its top-left and bottom-right corners cut by c."""
    a, b = inset, inset
    r, s = w - inset, h - inset
    return [(a + c, b), (r, b), (r, s - c), (r - c, s), (a, s), (a, b + c)]


def chevrons(w, h, k=1.0, color=RED):
    """Two filled chevrons pointing right, the second a step after the first."""
    m = np.maximum(shape((w, h), [(2, 2), (w * 0.46, h / 2), (2, h - 2), (w * 0.20, h / 2)]),
                   shape((w, h), [(w * 0.44, 2), (w - 2, h / 2), (w * 0.44, h - 2), (w * 0.62, h / 2)]))
    return glow(solid(np.broadcast_to(color, (h, w, 3)), m * 255 * k), 2.2, 0.9 * k)


# The ground: Embers' title, black over a smoldering foot with sparks rising.

def ground():
    ta.seed(4101)
    w, h = 1920, 1080
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    fy, fx = yy / h, xx / w

    # Top: the game pushed back a little more under the header.
    top = np.clip(1 - fy / 0.20, 0, 1) ** 1.5 * 0.35
    rgb, a = np.zeros((h, w, 3)), top

    # A ruled field of small crosses, faint, every 48 units, as the upgrade screens' board.
    arm = ((np.abs((xx % 48) - 24) < 3.5) & (np.abs((yy % 48) - 24) < 0.6)) | \
          ((np.abs((yy % 48) - 24) < 3.5) & (np.abs((xx % 48) - 24) < 0.6))
    edge = np.clip(np.abs(fx - 0.5) * 2, 0, 1)
    cross = arm * (0.05 + 0.05 * edge) * np.clip(1.2 - fy, 0.3, 1)
    rgb, a = over((rgb, a), np.broadcast_to(EDGE, (h, w, 3)), cross)

    # Smoke lit from below: strongest at the corners, low behind the middle where the page is read.
    smoke = (noise(h, w, 300, 4) + 1) / 2
    wisp = (noise(h, w, 110, 3) + 1) / 2
    rise = np.clip((fy - 0.36) / 0.64, 0, 1) ** 1.6
    heat = rise * (0.42 + 0.58 * edge ** 1.2) * np.clip(0.35 + 1.7 * smoke * wisp, 0, 1.5)
    heat = np.clip(heat * 1.25, 0, 1)
    fire = ramp(heat, [DEEP * 0.7, DEEP * 1.8, np.array([204, 56, 18.0]), np.array([244, 122, 40.0])])
    rgb, a = over((rgb, a), fire, np.clip(heat * 1.15, 0, 0.88))

    # Sparks: a hot core drawn out upwards, in an orange halo; few over the middle.
    rng = ta.rng
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    n = 0
    while n < 150:
        x = rng.random() * w
        y = h * (1 - abs(rng.normal(0, 0.30)))
        if not 0 < y < h:
            continue
        mid = abs(x / w - 0.5) < 0.28 and y / h < 0.82
        if mid and rng.random() < 0.85:
            continue
        r = 0.7 + rng.random() ** 2 * 1.9
        tall = r * (2.0 + rng.random() * 2.5)
        lean = (rng.random() - 0.5) * tall * 0.8
        k = 0.45 + 0.55 * rng.random()
        col = tuple(int(v) for v in (HOT * k + EMBER * (1 - k))) + (int(255 * (0.55 + 0.45 * k)),)
        d.polygon([(x - r, y), (x + lean, y - tall), (x + r, y), (x, y + r)], fill=col)
        n += 1
    halo = layer.filter(ImageFilter.GaussianBlur(4))
    hp = np.asarray(halo).astype(float)
    rgb, a = over((rgb, a), np.broadcast_to(EMBER, (h, w, 3)), hp[..., 3] / 255 * 0.9)
    sp = np.asarray(layer).astype(float)
    rgb, a = over((rgb, a), sp[..., :3], sp[..., 3] / 255)

    save(solid(rgb, a * 255), "smolder")

    # Under the hints: dark glass, its edge facing the page lit, a sheen under that.
    w, h = 64, 124
    y = np.arange(h, dtype=float)[:, None] * np.ones((1, w))
    rgb = np.broadcast_to(GLASS, (h, w, 3)).copy()
    sheen = np.exp(-y / 14) * 0.10
    rgb = rgb + EDGE * sheen[..., None]
    alpha = np.full((h, w), 0.80)
    rgb = np.where((y < 1)[..., None], EDGE, rgb)
    alpha = np.where(y < 1, 0.55, alpha)
    save(solid(rgb, alpha * 255), "footband")


# Glass: the HUD's frosted plates, chamfered.

def glass():
    ta.seed(4102)

    # The panel carries its own glass (panelFill=0), so the cut corners stay cut. A lit stroke along the top
    # after the chamfer, and a red one along the foot before the other.
    n, c, ins = 128, 12, 48
    pts = chamfered(n, n, c, 0.5)
    body = shape((n, n), pts)
    line = strokes(n, n, edges_of(pts, 1.0))
    lit = strokes(n, n, [((c + 6, 1.0), (c + 32, 1.0), 2.0)])
    red = strokes(n, n, [((n - c - 30, n - 1.0), (n - c - 6, n - 1.0), 2.0)])
    yy = np.arange(n, dtype=float)[:, None] * np.ones((1, n))
    rgb = np.broadcast_to(GLASS, (n, n, 3)).copy()
    a = body * 0.84
    rgb, a = over((rgb, a), np.broadcast_to(EDGE, (n, n, 3)), line * np.where(yy < ins, 0.42, 0.26))
    rgb, a = over((rgb, a), np.broadcast_to(EDGE, (n, n, 3)), lit * 0.9)
    rgb, a = over((rgb, a), np.broadcast_to(RED, (n, n, 3)), red * 0.95)
    im = solid(rgb, a * 255)
    insets = (ins, ins, ins, ins)
    nine(im, insets)
    save(im, "panel9")
    report("panelArt", "panel9", insets)

    # Buttons, chips and key caps: glass edged in light; the chosen one dark red, edged in red.
    n, c, ins = 40, 6, 12
    pts = chamfered(n, n, c, 0.5)
    body = shape((n, n), pts)
    for name, on in (("button9", False), ("button9_on", True)):
        line = strokes(n, n, edges_of(pts, 2.0 if on else 1.0))
        rgb = np.broadcast_to(np.array([78, 12, 9.0]) if on else np.array([18, 22, 28.0]), (n, n, 3)).copy()
        a = body * (0.92 if on else 0.88)
        rgb, a = over((rgb, a), np.broadcast_to(RED if on else EDGE, (n, n, 3)), line * (1.0 if on else 0.36))
        im = solid(rgb, a * 255)
        insets = (ins, ins, ins, ins)
        nine(im, insets)
        save(im, name)
        report("buttonOnArt" if on else "buttonArt", name, insets)


# The list: Embers' menu, the open name boxed in red with two red chevrons before it.

def lists():
    ta.seed(4103)

    w, h, ins = 48, 28, 8
    box = strokes(w, h, [((1, 1), (w - 1, 1), 2.0), ((w - 1, 1), (w - 1, h - 1), 2.0),
                         ((w - 1, h - 1), (1, h - 1), 2.0), ((1, h - 1), (1, 1), 2.0)])
    inner = np.zeros((h, w))
    inner[2:h - 2, 2:w - 2] = 1
    rgb = np.broadcast_to(np.array([120, 16, 10.0]), (h, w, 3)).copy()
    a = inner * 0.30
    rgb, a = over((rgb, a), np.broadcast_to(RED, (h, w, 3)), box)
    im = solid(rgb, a * 255)
    insets = (ins, ins, ins, ins)
    nine(im, insets)
    save(im, "row9")
    report("rowArt", "row9", insets)

    save(chevrons(34, 22, 1.0), "cursor0")
    save(chevrons(34, 22, 0.45), "cursor1")

    # The bar: a strip of the same glass along the top, its edge facing the page lit.
    w, h, ins = 64, 24, (12, 5, 12, 5)
    y = np.arange(h, dtype=float)[:, None] * np.ones((1, w))
    x = np.ones((h, 1)) * np.arange(w, dtype=float)[None, :]
    rgb = np.broadcast_to(GLASS, (h, w, 3)).copy()
    a = np.full((h, w), 0.82)
    rgb = np.where((y >= h - 1)[..., None], EDGE, rgb)
    a = np.where(y >= h - 1, 0.50, a)
    tick = ((x >= 4) & (x < 6)) | ((x >= w - 6) & (x < w - 4))
    rgb = np.where(tick[..., None], RED, rgb)
    a = np.where(tick, 0.9, a)
    im = solid(rgb, a * 255)
    nine(im, ins, sides=False)
    save(im, "strip9")
    report("barStripArt", "strip9", ins)


# The burn: the page goes to char, which burns through to embers, which burn through to the next page.

def burn():
    ta.seed(4105)
    w, h = 1920, 1080

    soot = (noise(h, w, 220, 4) + 1) / 2
    grain = noise(h, w, 6, 2)
    base = np.array([17, 15, 14.0]) * (0.75 + 0.6 * soot)[..., None] + (grain * 4)[..., None]
    # Cracks glowing in the char: where the noise crosses its middle.
    vein = (noise(h, w, 140, 3) + noise(h, w, 47, 2) * 0.35)
    crack = np.clip(1 - np.abs(vein) / 0.035, 0, 1) ** 1.5 * np.clip((soot - 0.35) * 2.5, 0, 1)
    crack = np.maximum(crack, blur(crack * 255, 3) / 255 * 0.6)
    rgb = base * (1 - crack[..., None]) + ramp(crack, [DEEP, np.array([200, 52, 14.0]), EMBER]) * crack[..., None]
    save(solid(rgb, np.full((h, w), 255.0)), "char", jpg=True)

    # Embers: coal glowing dark red, split by bright veins, a few spots white hot.
    heat = (noise(h, w, 160, 4) + 1) / 2
    fine = (noise(h, w, 24, 3) + 1) / 2
    coal = np.clip(heat * 0.55 + fine * 0.35 - 0.10, 0, 1) ** 1.6
    split = noise(h, w, 70, 3) + noise(h, w, 19, 2) * 0.3
    vein = np.clip(1 - np.abs(split) / 0.06, 0, 1) ** 1.2
    vein = np.maximum(vein, blur(vein * 255, 4) / 255 * 0.7)
    v = np.clip(coal * 0.55 + vein * (0.45 + 0.55 * heat), 0, 1)
    rgb = ramp(v, [np.array([30, 3, 2.0]), np.array([112, 14, 5.0]), np.array([214, 66, 14.0]),
                   np.array([255, 150, 52.0]), np.array([255, 232, 184.0])])
    save(solid(rgb, np.full((h, w), 255.0)), "embers", jpg=True)


PARTS = {"ground": ground, "glass": glass, "list": lists, "burn": burn}

if __name__ == "__main__":
    for p in sys.argv[1:] or list(PARTS):
        PARTS[p]()
