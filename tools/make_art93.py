"""Generate the DOOM 1993 theme's images into graphics/pda93/ (pda_classes/shell/doom93.txt).

Run: python tools/make_art93.py
Needs numpy and Pillow. One art pixel is BLOCK image pixels, so it draws as large as the theme's text.

| Image | Role |
| bar.png | barArt: grey stone after the status bar, FOOT_BAND tall, which tiles across |
| melt.png | meltArt: the same stone, 320 by 200 |
| panel9.png | panelArt: a sunken edge |
| button9.png, button9_on.png | buttonArt, buttonOnArt: raised stone, and the same lit red |
"""
import os
import sys

try:
    import numpy as np
    from PIL import Image
except ImportError:
    sys.exit("make_art93: needs numpy and Pillow")

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graphics", "pda93")
BLOCK = 3
FOOT_BAND = 124         # PDA_Layout.FOOT_BAND

# PLAYPAL's greys, dark to light.
GREY = [0x13, 0x1b, 0x23, 0x27, 0x2f, 0x37, 0x3b, 0x43, 0x47, 0x4f, 0x57, 0x5b, 0x63, 0x6b, 0x6f, 0x77, 0x7f, 0x83,
        0x8b, 0x93]


def wave(h, w, ch, cw, r):
    """Smooth noise in cells ch by cw that tiles across, -1 to 1."""
    gh, gw = max(2, h // ch + 2), max(1, w // cw)
    g = r.random((gh, gw)) * 2 - 1
    ys, xs = np.arange(h) / ch, np.arange(w) / w * gw
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    y1, x1 = np.minimum(y0 + 1, gh - 1), (x0 + 1) % gw
    x0 %= gw
    top = g[y0][:, x0] * (1 - fx) + g[y0][:, x1] * fx
    bot = g[y1][:, x0] * (1 - fx) + g[y1][:, x1] * fx
    return top * (1 - fy) + bot * fy


def stone(h, w, seed):
    """Upright grain, stained and pitted, as a tone: 0 to 1."""
    r = np.random.default_rng(seed)
    t = 0.40 + wave(h, w, 40, 26, r) * 0.16 + wave(h, w, 22, 3, r) * 0.20 + wave(h, w, 9, 1, r) * 0.17
    t += (r.random((h, w)) - 0.5) * 0.10

    # Pits, each lit along its foot.
    for _ in range(h * w // 260):
        y, x = r.integers(1, h - 2), r.integers(0, w)
        for k in range(r.integers(1, 4)):
            t[min(h - 1, y + k), x] -= 0.28
        t[min(h - 1, y + k + 1), x] += 0.14
    return t


def rgb(tone):
    i = np.clip(tone * len(GREY), 0, len(GREY) - 1).astype(int)
    v = np.array(GREY)[i]
    return np.repeat(v[..., None], 3, 2).astype(float)


def save(a, name, block=BLOCK, size=None):
    a = np.clip(a, 0, 255).astype(np.uint8)
    im = Image.fromarray(np.repeat(np.repeat(a, block, 0), block, 1))
    if size:
        im = im.crop((0, 0) + size)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)
    print(name, im.size)


def bar():
    h, w = FOOT_BAND // BLOCK + 1, 160
    a = rgb(stone(h, w, 5))
    a[0] = a[0] * 0.4 + 0x8b * 0.6
    a[1] = a[1] * 0.8 + 0x5b * 0.2
    a[2] *= 0.6
    a[h - 2:] *= 0.45
    save(a, "bar", size=(w * BLOCK, FOOT_BAND))


def melt():
    # Courses of slabs, so that the sheet is seen to move.
    h, w = 200, 320
    t = stone(h, w, 11)
    for y in range(0, h, 50):
        t[y] -= 0.30
        t[y + 1] += 0.16
        off = 40 if (y // 50) % 2 else 0
        for x in range(off, w, 80):
            t[y:y + 50, x] -= 0.26
            t[y + 1:y + 50, (x + 1) % w] += 0.12
    a = rgb(t) * 0.55
    save(a, "melt", block=4)


def ring(n, rings, face):
    """A square of n pixels: each ring (top and left, bottom and right), outermost first, round `face`."""
    a = np.zeros((n, n, 4))
    a[:] = face
    for k, (tl, br) in enumerate(rings):
        a[k, k:n - k] = tl
        a[k:n - k, k] = tl
        a[n - 1 - k, k:n - k] = br
        a[k:n - k, n - 1 - k] = br
        a[n - 1 - k, k] = tl
    return a


def grey(v):
    return (v, v, v, 255)


def edges():
    save(ring(12, [(grey(0x2f), grey(0x77)), (grey(0x0b), grey(0x23))], (0, 0, 0, 0)), "panel9")
    save(ring(12, [(grey(0), grey(0)), (grey(0x83), grey(0x1b)), (grey(0x5b), grey(0x2b))], grey(0x3b)), "button9")
    save(ring(12, [(grey(0), grey(0)), ((0xff, 0x1f, 0x1f, 255), (0x43, 0, 0, 255)),
                   ((0xb3, 0, 0, 255), (0x5b, 0, 0, 255))], (0x7f, 0, 0, 255)), "button9_on")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    bar()
    melt()
    edges()
