"""Generate the GHOST theme's images into graphics/pdaghost/ (pda_classes/shell/ghost.txt).

Run: python tools/make_artghost.py
Needs numpy and Pillow. One art pixel is BLOCK image pixels. The slanted, hatched bars and the notched
face frame are after Project Brutality's HUD; no image of its is read.
"""
import math
import os
import sys

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("make_artghost: needs numpy and Pillow")

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graphics", "pdaghost")
BLOCK = 3
FOOT_BAND = 124         # PDA_Layout.FOOT_BAND

BLUE = (0x1c, 0x84, 0xf0)
DEEP = (0x0c, 0x40, 0x78)
CYAN = (0x5c, 0xe0, 0xff)
PALE = (0xc8, 0xf4, 0xff)
NAVY = (0x03, 0x0a, 0x14)


def blank(h, w):
    return np.zeros((h, w, 4), np.uint8)


def save(a, name, block=BLOCK, size=None):
    im = Image.fromarray(np.repeat(np.repeat(a, block, 0), block, 1), "RGBA")
    if size:
        im = im.crop((0, 0) + size)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)
    print(name, im.size)


def panel():
    """A thin edge, two corners cut and lit."""
    n, cut, lit = 17, 4, 7
    a = blank(n, n)
    e = n - 1
    for k in range(n):
        for y, x in ((0, k), (e, k), (k, 0), (k, e)):
            a[y, x] = DEEP + (230,)
    for k in range(cut):
        for y, x in ((0, k), (k, 0), (e, e - k), (e - k, e)):
            a[y, x] = (0, 0, 0, 0)
    for k in range(cut + 1):
        a[k, cut - k] = CYAN + (255,)
        a[e - k, e - cut + k] = CYAN + (255,)
    for k in range(cut, lit):
        for y, x in ((0, k), (k, 0), (e, e - k), (e - k, e)):
            a[y, x] = CYAN + (255,)
    for k in range(2):
        for y, x in ((0, e - k), (k, e), (e, k), (e - k, 0)):
            a[y, x] = BLUE + (255,)
    save(a, "panel9")


def button(name, fill, edge, lip):
    """Leaning, as the HUD's bars do."""
    h, w, lean = 15, 24, 5
    a = blank(h, w)
    for y in range(h):
        s = round(y * lean / (h - 1))
        x0, x1 = s, w - 1 - lean + s
        a[y, x0:x1 + 1] = fill
        for x in (x0, x0 + 1, x1 - 1, x1):
            a[y, x] = edge + (255,)
        if y in (0, h - 1):
            a[y, x0:x1 + 1] = (lip if y == 0 else edge) + (255,)
    save(a, name)


def row():
    """The open name: lit at the left, hatched away to the right."""
    h, w = 17, 72
    a = blank(h, w)
    tail = w - 32
    for y in range(h):
        for x in range(w):
            if x < 2:
                a[y, x] = CYAN + (255,)
                continue
            k = max(0.0, (x - tail) / 32)
            v = 170 * (1 - k) ** 1.2
            if x >= tail + 6 and (x + y) % 4 > 1:
                v *= 0.25
            a[y, x] = (0x0b, 0x52, 0x9c, int(v))
        if y in (0, h - 1):
            for x in range(2, w):
                a[y, x] = BLUE + (int(255 * (1 - max(0.0, (x - tail) / 32))),)
    save(a, "row9")


def cursor():
    """A pointer, and the same dimmed."""
    for name, col, v in (("cursor0", CYAN, 255), ("cursor1", BLUE, 150)):
        a = blank(13, 12)
        for y in range(13):
            w = 7 - abs(y - 6)
            a[y, 2:2 + w] = col + (v,)
        save(a, name, 1)


def bar():
    h, w = FOOT_BAND // BLOCK + 1, 96
    a = blank(h, w)
    for y in range(h):
        k = y / (h - 1)
        a[y, :] = (int(6 - 4 * k), int(18 - 11 * k), int(34 - 20 * k), 255)
        for x in range(w):
            if x % 6 == 0 and y % 6 == 3:
                a[y, x] = (0x0e, 0x2c, 0x4c, 255)
    a[0] = CYAN + (255,)
    a[1] = BLUE + (255,)
    a[2] = (0x06, 0x2c, 0x56, 255)
    save(a, "footband", size=(w * BLOCK, FOOT_BAND))


def gauge(name, rail, dark, mid, pale):
    """A leaning, hatched bar between two rules."""
    h, w, lean = 15, 84, 5
    a = blank(h, w)
    for y in range(h):
        s = round(y * lean / (h - 1))
        x0, x1 = s, w - 1 - lean + s
        if y in (0, h - 1):
            a[y, x0:x1 + 1] = rail + (255,)
            continue
        for x in (x0, x0 + 1, x1 - 1, x1):
            a[y, x] = rail + (255,)
        if 2 <= y <= h - 3:
            for x in range(x0 + 3, x1 - 2):
                if y <= 6:
                    c = pale if (x + y) % 4 < 2 else mid
                elif y <= 9:
                    c = mid if (x + y) % 4 < 2 else dark
                else:
                    c = dark
                a[y, x] = c + (255,)
    save(a, name)


def face():
    """A notched frame, its ends ruled."""
    n = 39
    a = blank(n, n)

    def inset(y):
        k = min(y, n - 1 - y)
        return 0 if k < 10 else min(3, k - 9)

    for y in range(n):
        s = inset(y)
        a[y, s:n - s] = (0x04, 0x16, 0x2a, 235)
        for x in (s, s + 1, n - 2 - s, n - 1 - s):
            a[y, x] = (CYAN if inset(y) == 3 else BLUE) + (255,)
        k = min(y, n - 1 - y)
        if k in (0, 1):
            a[y, :] = (CYAN if k == 0 else BLUE) + (255,)
        elif k < 10 and k % 2 == 1:
            a[y, 2:5] = DEEP + (255,)
            a[y, n - 5:n - 2] = DEEP + (255,)
    for k in range(0, n):
        s = inset(k)
        if k % 2 and 2 <= k < n - 2:
            a[k, s + 5:n - s - 5, 3] = 205
    save(a, "face")


def reticle():
    """Rings, ticks and a spiral, drawn small and enlarged."""
    n, ss = 360, 4
    im = Image.new("L", (n * ss, n * ss), 0)
    d = ImageDraw.Draw(im)
    c = n * ss / 2

    def arc(r, a0, a1, w, v=255):
        r *= ss
        d.arc([c - r, c - r, c + r, c + r], a0, a1, fill=v, width=w * ss)

    def spoke(r0, r1, ang, w, v=255):
        t = math.radians(ang)
        d.line([c + math.cos(t) * r0 * ss, c + math.sin(t) * r0 * ss, c + math.cos(t) * r1 * ss,
                c + math.sin(t) * r1 * ss], fill=v, width=w * ss)

    arc(176, 0, 360, 1)
    for k in range(120):
        spoke(166 if k % 10 else 156, 173, k * 3, 1, 255 if k % 10 == 0 else 150)
    for a0 in (8, 128, 248):
        arc(146, a0, a0 + 74, 5, 200)
        arc(138, a0 + 30, a0 + 104, 1)
    arc(112, 0, 360, 1, 150)
    for k in range(4):
        spoke(60, 130, k * 90 + 45, 1, 200)

    # The spiral closes on the middle.
    last = None
    for k in range(0, 1260, 4):
        r = 100 - k * 0.07
        t = math.radians(k)
        p = (c + math.cos(t) * r * ss, c + math.sin(t) * r * ss)
        if last:
            d.line([last, p], fill=110, width=ss)
        last = p

    m = np.asarray(im.resize((n, n), Image.BOX))
    m = np.where(m > 60, m, 0)
    a = blank(n, n)
    a[..., :3] = CYAN
    a[..., 3] = m
    save(a, "reticle")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    panel()
    button("button9", (0x06, 0x1c, 0x36, 240), BLUE, CYAN)
    button("button9_on", (0x0c, 0x5c, 0xb4, 255), CYAN, PALE)
    row()
    cursor()
    bar()
    gauge("gauge", BLUE, (0x06, 0x50, 0xa0), (0x10, 0x90, 0xf4), (0xb4, 0xe6, 0xff))
    gauge("gauge2", (0x6c, 0xc8, 0x08), (0x2c, 0x70, 0x04), (0x58, 0xb4, 0x08), (0xc4, 0xff, 0x58))
    face()
    reticle()
