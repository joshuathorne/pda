"""Generate the wheels of the PDA's own themes (PDA_Wheel's art slots) into their graphics folders.

Run: python tools/make_wheels.py [theme...]     (default: every theme)
Needs numpy and Pillow.

| Theme       | Folder               | The wheel                                                             |
| uac         | graphics/pdaui/uac_* | a tactical dial: slate field, cyan grid, a trough of seats, ticks that turn, hexagon seats |
| ghost       | graphics/pdaghost/holo* | a holo ring: translucent navy with scanlines, broken arcs that turn, slanted seats |
| doom93      | graphics/pda93/dial*  | the theme's menu bent round: dark glass, gray rules, the red bar at the pointer, a slider's slots that turn |

One pixel is a design unit. The radii are PDA_Wheel's, read from pda_classes/widgets/wheel.txt; the still art
starts at the screen's edge with the wheel's center CENTER off it, and turning art centers on that center.
Each theme draws from a generator of its own, so one made alone matches a full run.
"""
import math
import os
import re
import sys

import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    sys.path.insert(0, "E:/tmp/pylibs")
    from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
GFX = os.path.join(HERE, "..", "graphics")
SRC = os.path.join(HERE, "..", "pda_classes", "widgets", "wheel.txt")


def const(name):
    m = re.search(r"const %s\s*=\s*(-?[\d.]+)" % name, open(SRC, encoding="utf-8").read())
    if not m:
        sys.exit("wheel.txt has no const " + name)
    return float(m.group(1))


CENTER, RIM, SEAT, HUB, LABEL_OUT = (const(n) for n in ("CENTER", "RIM", "SEAT", "HUB", "LABEL_OUT"))

# The still art: to the rim's edge and a shadow past it, taller than a 16:9 screen.
W, H = int(CENTER + RIM) + 30, int(RIM * 2) + 48
TROUGH = (SEAT - 32, SEAT + 34)     # the band the icons sit in

rng = np.random.default_rng(0)


# Fields

def polar(w, h, cx, cy):
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    dx, dy = xx + 0.5 - cx, yy + 0.5 - cy
    return np.hypot(dx, dy), np.degrees(np.arctan2(dy, dx))


def band(r, a, b, soft=0.8):
    """1 inside radii a..b."""
    return np.clip((r - a) / soft + 0.5, 0, 1) * np.clip((b - r) / soft + 0.5, 0, 1)


def line(r, at, width):
    return band(r, at - width / 2, at + width / 2)


def spokes(th, r, step, width):
    """1 on lines every `step` degrees, `width` units wide at any radius."""
    d = np.abs((th + step / 2) % step - step / 2) * math.pi / 180 * r
    return np.clip(1 - d / width, 0, 1)


def noise(h, w, cell, octaves=3, gain=0.55):
    """Value noise in -1..1."""
    out, amp, tot = np.zeros((h, w)), 1.0, 0.0
    for _ in range(octaves):
        gh, gw = max(2, int(h / cell) + 2), max(2, int(w / cell) + 2)
        g = Image.fromarray((rng.random((gh, gw)) * 255).astype(np.uint8))
        out += (np.asarray(g.resize((w, h), Image.BICUBIC)).astype(float) / 127.5 - 1) * amp
        tot += amp
        amp *= gain
        cell = max(1.5, cell / 2)
    return out / tot


def light(height, depth=1.0, ambient=0.42):
    """Lambert shading of a height field lit from the upper left, and a specular term."""
    gy, gx = np.gradient(height * depth)
    n = np.sqrt(gx * gx + gy * gy + 1)
    nx, ny, nz = -gx / n, -gy / n, 1 / n
    lx, ly, lz = -0.48, -0.62, 0.62
    diff = np.clip(nx * lx + ny * ly + nz * lz, 0, 1)
    hx, hy, hz = lx, ly, lz + 1
    hl = math.sqrt(hx * hx + hy * hy + hz * hz)
    spec = np.clip((nx * hx + ny * hy + nz * hz) / hl, 0, 1) ** 24
    return ambient + (1 - ambient) * diff / lz, spec


def solid(rgb, alpha):
    a = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 255)])
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def glow(im, r, k=1.0):
    """A soft halo of the image's own color under it."""
    halo = im.filter(ImageFilter.GaussianBlur(r))
    a = np.asarray(halo).astype(float)
    a[..., 3] *= k
    out = solid(a[..., :3], a[..., 3])
    out.alpha_composite(im)
    return out


def still_alpha(r):
    """The wheel's edge, and the shadow it throws past it."""
    a = np.clip(RIM - r + 0.5, 0, 1) * 255
    cast = np.clip(1 - (r - RIM) / 22, 0, 1) ** 1.6 * 170
    return np.maximum(a, cast * (a < 255))


def ends(rgb, th):
    """The ends of the arc fall into shadow."""
    return rgb * np.clip(1.22 - (np.abs(th) / 70) ** 3, 0.25, 1)[..., None]


def shape(n, pts, ss=4):
    """A polygon as an L mask, n by n pixels (or (w, h)), drawn supersampled."""
    w, h = (n, n) if isinstance(n, int) else n
    im = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(im).polygon([(x * ss, y * ss) for x, y in pts], fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255


def outline(mask, t):
    """The inner edge of a mask, `t` pixels."""
    m = Image.fromarray((mask * 255).astype(np.uint8))
    inner = np.asarray(m.filter(ImageFilter.MinFilter(int(t) * 2 + 1))).astype(float) / 255
    return np.clip(mask - inner, 0, 1)


def save(im, folder, name):
    p = os.path.join(GFX, folder, name + ".png")
    im.save(p, optimize=True)
    print("%-28s %4dx%-4d" % (folder + "/" + name, im.width, im.height))


# UAC Station: a tactical dial.

SLATE = np.array([16, 22, 26.0])
CYAN = np.array([96, 206, 214.0])
STEEL = np.array([150, 176, 183.0])


def uac():
    global rng
    rng = np.random.default_rng(2101)
    r, th = polar(W, H, CENTER, H / 2)
    lit = np.clip(1 - np.abs(th) / 60, 0, 1) ** 1.5

    # The field: slate, a grid of rings and spokes in faint cyan, brighter towards the pointer.
    rgb = SLATE * (0.85 + 0.35 * lit + noise(H, W, 6, 2) * 0.04)[..., None]
    grid = sum(line(r, at, 1.0) for at in range(int(HUB) + 40, int(LABEL_OUT) + 1, 40)) * 0.10
    grid = grid + spokes(th, r, 7.5, 0.7) * band(r, HUB, LABEL_OUT + 12) * 0.06
    rgb = rgb + CYAN * (grid * (0.5 + 0.8 * lit))[..., None]

    # The trough the seats sit in, ruled in cyan, and a gunmetal rim.
    k = band(r, *TROUGH)[..., None]
    rgb = rgb * (1 - k) + np.array([8, 12, 14.0]) * k
    rgb = rgb + CYAN * ((line(r, TROUGH[0], 1.6) + line(r, TROUGH[1], 1.6)) * 0.6)[..., None]
    hgt = np.sin(np.clip((r - TROUGH[1]) / (RIM - TROUGH[1]), 0, 1) * math.pi) * 4
    li, sp = light(hgt, 1.0, 0.35)
    k = band(r, TROUGH[1] + 1, RIM)[..., None]
    rgb = rgb * (1 - k) + (np.array([66, 82, 88.0]) * li[..., None] + (sp * 60)[..., None]) * k

    save(solid(ends(rgb, th), still_alpha(r)), "pdaui", "uac_wheel")

    # What turns: ticks on the rim every 2.5 degrees, longer every 7.5, and a lamp in the trough every 30.
    n = int(RIM * 2)
    r, th = polar(n, n, n / 2, n / 2)
    a = np.maximum(spokes(th, r, 2.5, 0.8) * band(r, TROUGH[1] + 5, RIM - 2) * 0.55,
                   spokes(th, r, 7.5, 1.2) * band(r, TROUGH[1] + 1, RIM - 1) * 0.95)
    lamp = (np.abs((th + 15) % 30 - 15) < 1.6) * band(r, TROUGH[0] + 3, TROUGH[0] + 9, 1.0)
    a = np.maximum(a, lamp)
    save(glow(solid(np.broadcast_to(CYAN * 1.1, (n, n, 3)), a * 255), 2, 0.8), "pdaui", "uac_rim")

    # Seats: a hexagon of steel, and the open one filled with cyan light.
    s = 64
    hexa = shape(s, [(s / 2 + 27 * math.cos(math.radians(a)), s / 2 + 27 * math.sin(math.radians(a)))
                     for a in range(0, 360, 60)])
    edge = outline(hexa, 2)
    for name, on in (("uac_seat", False), ("uac_seat_on", True)):
        yy = np.linspace(0, 1, s)[:, None] * np.ones((1, s))
        fill = (CYAN * 0.35 + (CYAN - CYAN * 0.35) * (1 - yy)[..., None] * 0.6) if on else np.broadcast_to(np.array([10, 14, 16.0]), (s, s, 3))
        rgb = fill * (1 - edge[..., None]) + (CYAN * 1.15 if on else STEEL) * edge[..., None]
        im = solid(rgb, hexa * (255 if on else 230))
        save(glow(im, 3, 0.9) if on else im, "pdaui", name)

    # The pointer: a double chevron in cyan.
    w, h = 96, 48
    a = np.maximum(shape((w, h), [(18, 6), (42, 24), (18, 42), (28, 42), (52, 24), (28, 6)]),
                   shape((w, h), [(44, 6), (68, 24), (44, 42), (54, 42), (78, 24), (54, 6)]) * 0.6)
    save(glow(solid(np.broadcast_to(CYAN * 1.15, (h, w, 3)), a * 255), 3, 1.0), "pdaui", "uac_pointer")


# GHOST: a holo ring.

NAVY = np.array([6, 14, 28.0])
BLUE = np.array([24, 110, 210.0])
ICE = np.array([110, 214, 255.0])


def ghost():
    global rng
    rng = np.random.default_rng(2102)
    r, th = polar(W, H, CENTER, H / 2)
    lit = np.clip(1 - np.abs(th) / 55, 0, 1) ** 1.4

    # Translucent navy with a scanline every third row, a glow towards the pointer, and thin rings.
    scan = 0.78 + 0.22 * ((np.arange(H)[:, None] % 3) != 0)
    rgb = NAVY * (scan * (0.9 + 0.6 * lit))[..., None]
    rings = line(r, HUB + 2, 1.2) * 0.7 + line(r, LABEL_OUT + 12, 1.2) * 0.5 + line(r, TROUGH[0], 1.0) * 0.35
    rgb = rgb + BLUE * rings[..., None] + ICE * (line(r, RIM - 8, 1.4) * 0.9 + line(r, RIM - 2, 1.0) * 0.6)[..., None]
    alpha = still_alpha(r) * np.where(r < RIM - 10, 0.82, 1.0)
    save(solid(ends(rgb, th), alpha), "pdaghost", "holo")

    # What turns: broken arcs outside the rim, and slanted ticks inside it.
    n = int(RIM * 2) + 40
    r, th = polar(n, n, n / 2, n / 2)
    arcs = ((th % 15) < 10) * band(r, RIM + 5, RIM + 10, 1.0)
    d = (th - (r - (RIM - 26)) * 0.12) % 7.5
    ticks = (np.abs(d - 3.75) > 3.2) * band(r, RIM - 26, RIM - 16, 1.0) * 0.8
    a = np.maximum(arcs, ticks)
    save(glow(solid(np.broadcast_to(ICE, (n, n, 3)), a * 255), 3, 1.0), "pdaghost", "holo_rim")

    # Seats: a parallelogram slanted as its buttons are, and the open one filled.
    w, h = 72, 44
    slant = shape((w, h), [(14, 4), (66, 4), (58, 40), (6, 40)])
    edge = outline(slant, 2)
    for name, on in (("holo_seat", False), ("holo_seat_on", True)):
        fill = BLUE * (0.55 + 0.45 * np.linspace(1, 0, h))[:, None, None] if on else NAVY * 1.2
        rgb = np.broadcast_to(fill, (h, w, 3)) * (1 - edge[..., None]) + (ICE if on else BLUE) * edge[..., None]
        im = solid(rgb, slant * (255 if on else 215))
        save(glow(im, 3, 0.8) if on else im, "pdaghost", name)

    # The pointer: a slanted arrowhead trailing a sweep.
    w, h = 104, 44
    head = shape((w, h), [(52, 6), (96, 22), (52, 38), (62, 22)])
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    sweep = np.clip((xx - 6) / 50, 0, 1) * (np.abs(yy - 22 + (xx - 56) * 0.0) < 3) * (xx < 58)
    save(glow(solid(np.broadcast_to(ICE, (h, w, 3)), np.maximum(head, sweep * 0.7) * 255), 3, 1.0),
         "pdaghost", "holo_pointer")


# DOOM 1993: the theme's menu bent round. Its colors are the theme's PLAYPAL ones (shell/doom93.txt).

PX = 3      # design units to a pixel of this art
DOOM = dict(glass=(8, 8, 8), rule=(59, 59, 59), gray=(111, 111, 111), light=(171, 171, 171),
            red=(232, 0, 0), deep=(110, 0, 0))
BAR_HALF = 18           # the red bar's half height, design units
BAR_FROM = HUB + 12     # its ends, from the wheel's center
BAR_TO = SEAT + 36


def pixels(rgb, a, k=PX):
    """Low-resolution art at k design units a pixel."""
    im = solid(rgb, a)
    return im.resize((im.width * k, im.height * k), Image.NEAREST)


def doom93():
    c = {k: np.array(v, float) for k, v in DOOM.items()}
    w, h = W // PX + 1, H // PX
    r, th = polar(w, h, CENTER / PX, h / 2)
    r = r * PX
    dy = (np.mgrid[0:h, 0:w][0] + 0.5 - h / 2) * PX

    # Dark glass, as the theme's foot band, fading towards the ends of the arc; gray rules at the hub and
    # round the band the icons sit in, and the rim.
    rgb = np.broadcast_to(c["glass"], (h, w, 3)).copy()
    a = np.clip(RIM - r + PX * 0.5, 0, 1) * 216 * np.clip(1.25 - (np.abs(th) / 72) ** 2, 0.35, 1)
    rules = np.maximum.reduce([line(r, HUB, PX), line(r, TROUGH[0], PX), line(r, TROUGH[1], PX), line(r, RIM - PX, PX)])
    rgb = np.where((rules > 0.5)[..., None], c["rule"], rgb)
    a = np.where(rules > 0.5, 255, a)

    # The red bar under the open name, as the menu's (row9.png): a bright edge where it starts.
    bar = (np.abs(dy) < BAR_HALF) & (r > BAR_FROM) & (r < BAR_TO)
    edge = bar & (r < BAR_FROM + PX)
    rgb = np.where(bar[..., None], c["deep"], rgb)
    rgb = np.where(edge[..., None], c["red"], rgb)
    a = np.where(bar, 235, a)
    save(pixels(rgb, a), "pda93", "dial")

    # What turns: the options menu's slider bent into the rim, a slot every 7.5 degrees.
    n = int(RIM * 2) // PX
    r, th = polar(n, n, n / 2, n / 2)
    r = r * PX
    track = band(r, TROUGH[1] + PX * 2, RIM - PX * 2, 1.0) > 0.5
    slot = (spokes(th, r, 7.5, PX * 0.9) > 0.5) & track
    rgb = np.where(slot[..., None], c["rule"], np.broadcast_to(c["gray"] * 0.45, (n, n, 3)))
    save(pixels(rgb, track * np.where(slot, 255.0, 120.0)), "pda93", "dial_rim")

    # Seats: a flat square ruled in gray, and the open one's edge in the menu's red.
    s = 16
    yy, xx = np.mgrid[0:s, 0:s]
    box = (xx > 0) & (xx < s - 1) & (yy > 0) & (yy < s - 1)
    rim = box & ((xx == 1) | (yy == 1) | (xx == s - 2) | (yy == s - 2))
    for name, on in (("dial_seat", False), ("dial_seat_on", True)):
        rgb = np.where(rim[..., None], c["red"] if on else c["rule"], c["glass"] * np.ones((s, s, 3)))
        save(pixels(rgb, box * (255.0 if on else 230.0)), "pda93", name)

    # The pointer: a flat arrow in the menu's light gray, shadowed.
    aw, ah = 9, 11
    yy, xx = np.mgrid[0:ah, 0:aw]
    head = (xx <= 5 - np.abs(yy - 5) * 1.0 + 0.5) & (xx >= 1)
    shade = np.roll(np.roll(head, 1, 0), 1, 1) & ~head
    rgb = np.where(head[..., None], c["light"], np.broadcast_to(c["glass"], (ah, aw, 3)))
    save(pixels(rgb, (head | shade) * 255.0), "pda93", "dial_pointer")


THEMES = {"uac": uac, "ghost": ghost, "doom93": doom93}

if __name__ == "__main__":
    want = sys.argv[1:] or list(THEMES)
    for t in want:
        THEMES[t]()
