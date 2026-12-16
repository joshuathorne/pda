"""Generate the bars of the PDA's own themes (PDA_Bar's art roles) into their graphics folders.

Run: python tools/make_bars.py [theme...]     (default: every theme)
Needs numpy and Pillow.

| Theme  | Files                                   | The bar                                                        |
| uac    | graphics/pdaui/uac_strip9, uac_tab9*     | icons alone in slanted tabs on a slate strip, the open tab lit cyan |
| ghost  | graphics/pdaghost/strip9, bracket9       | names alone on a holo strip, the open one in glowing brackets  |
| doom93 | graphics/pda93/strip9                    | names alone on the theme's glass, the open one on the menu's red bar (row9) |

One pixel is a design unit. Art is drawn for the top edge; PDA_Bar mirrors it at the bottom. A strip's top and
bottom bands are the room the bar keeps along its long sides, so they stay thin; its middle row is uniform. A
cell's art is the bar's height with its top and bottom insets half of it, so only its middle column stretches.
"""
import math
import os
import sys

import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    sys.path.insert(0, "E:/tmp/pylibs")
    from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
GFX = os.path.join(HERE, "..", "graphics")

SLATE = np.array([16, 22, 26.0])
CYAN = np.array([96, 206, 214.0])
STEEL = np.array([150, 176, 183.0])
NAVY = np.array([6, 14, 28.0])
BLUE = np.array([24, 110, 210.0])
ICE = np.array([110, 214, 255.0])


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


def save(im, folder, name, ins=None):
    im.save(os.path.join(GFX, folder, name + ".png"), optimize=True)
    tail = "  %s=graphics/%s/%s.png,%d,%d,%d,%d" % ((name,) + (folder, name) + tuple(ins)) if ins else ""
    print("%-24s %4dx%-4d%s" % (folder + "/" + name, im.width, im.height, tail))


def nine(im, ins):
    """Asserts a nine-slice's stretched cells are uniform: its bands along their length, its middle row down."""
    l, t, r, b = ins
    px = np.asarray(im).astype(int)
    h, w = px.shape[:2]
    if w - l - r > 1:
        mid = px[:, l:w - r]
        assert abs(mid - mid[:, :1]).max() <= 2, "a band varies along it"
    if h - t - b > 1:
        mid = px[t:h - b]
        assert abs(mid - mid[:1]).max() <= 2, "a side varies down it"


def rows(h, w, spec):
    """An image whose every column is the same: `spec` lists (rows, rgb, alpha) from the top."""
    rgb, a, y = np.zeros((h, w, 3)), np.zeros((h, w)), 0
    for n, c, al in spec:
        rgb[y:y + n], a[y:y + n] = c, al
        y += n
    assert y == h, (y, h)
    return rgb, a


# UAC Station: icons alone, each in a slanted tab.

UAC_H = 44          # the bar: 7 + 30 + 7 (PDA_Bar.PAD, ICON)


def uac():
    # The strip: slate glass between a steel line at the screen's edge and a cyan one facing the page; a corner
    # bracket at each end.
    w, l, t, b = 96, 32, 4, 6
    rgb, a = rows(t + 1 + b, w, [(1, STEEL * 0.8, 200), (3, SLATE, 214), (1, SLATE, 214),
                                 (3, SLATE, 214), (1, CYAN * 0.55, 230), (2, CYAN, 255)])
    im = solid(rgb, a)
    tip = np.zeros((t + 1 + b, w))
    tip[:, 6:8] = 1
    tip[t + 1 + b - 4:, 6:20] = 1
    tip = np.maximum(tip, tip[:, ::-1])
    im.alpha_composite(solid(np.broadcast_to(STEEL, (t + 1 + b, w, 3)), tip * 230))
    ins = (l, t, l, b)
    nine(im, ins)
    save(im, "pdaui", "uac_strip9", ins)

    # Tabs: a parallelogram, slanted as the dial's seats lean, ruled in steel; the open one filled with cyan
    # light and edged brighter.
    w, h, s = 64, UAC_H, 12
    tab = shape((w, h), [(s + 2, 3), (w - 2, 3), (w - s - 2, h - 3), (2, h - 3)])
    edge = outline(tab, 1)
    for name, on in (("uac_tab9", False), ("uac_tab9_on", True)):
        fill = np.broadcast_to(CYAN * 0.32 if on else SLATE * 0.6, (h, w, 3))
        rgb = fill * (1 - edge[..., None]) + (CYAN * 1.15 if on else STEEL * 0.7) * edge[..., None]
        a = (edge * (255 if on else 140) + (tab - edge) * (170 if on else 60))
        im = solid(rgb, a)
        ins = (s + 4, h // 2, s + 4, h - h // 2)
        nine(im, ins)
        save(glow(im, 2, 0.7) if on else im, "pdaui", name, ins)


# GHOST: names alone on a holo strip.

GHOST_H = 40


def ghost():
    # The strip: translucent navy between a blue line at the screen's edge and an ice one facing the page.
    w, l, t, b = 64, 24, 3, 5
    rgb, a = rows(t + 1 + b, w, [(1, BLUE * 0.8, 200), (2, NAVY, 205), (1, NAVY, 205),
                                 (2, NAVY, 205), (1, BLUE, 230), (1, NAVY, 150), (1, ICE, 220)])
    im = solid(rgb, a)
    nine(im, (l, t, l, b))
    save(im, "pdaghost", "strip9", (l, t, l, b))

    # The open name: brackets at its four corners in ice, a blue haze between, and its edge facing the page
    # lit.
    w, h, k = 48, GHOST_H, 9
    yy, xx = np.mgrid[0:h, 0:w]
    corner = ((xx < 2) | (xx >= w - 2)) & ((yy < k) | (yy >= h - k)) | ((yy < 2) | (yy >= h - 2)) & ((xx < k) | (xx >= w - k))
    haze = BLUE * (0.35 + 0.45 * (yy / h))[..., None]
    rgb = np.where(corner[..., None], ICE, np.broadcast_to(haze, (h, w, 3)))
    a = np.where(corner, 255, 90 + 70 * (yy / h))
    a = np.where((yy >= h - 4) & (xx >= k) & (xx < w - k), 210, a)
    rgb = np.where(((yy >= h - 4) & (xx >= k) & (xx < w - k))[..., None], ICE * 0.8, rgb)
    im = solid(rgb, a)
    ins = (k + 2, h // 2, k + 2, h - h // 2)
    nine(im, ins)
    save(glow(im, 2, 0.6), "pdaghost", "bracket9", ins)


# DOOM 1993: names alone on the theme's glass; the open one on the menu's red bar, graphics/pda93/row9.png.

def doom93():
    w, l, t, b = 16, 4, 4, 4
    glass, rule = np.array([6, 6, 6.0]), np.array([59, 59, 59.0])
    rgb, a = rows(t + 1 + b, w, [(4, glass, 216), (1, glass, 216), (2, glass, 216), (2, rule, 255)])
    im = solid(rgb, a)
    nine(im, (l, t, l, b))
    save(im, "pda93", "strip9", (l, t, l, b))


THEMES = {"uac": uac, "ghost": ghost, "doom93": doom93}

if __name__ == "__main__":
    for t in sys.argv[1:] or list(THEMES):
        THEMES[t]()
