"""Generate the BARE-ASS IN HELL theme's images into graphics/pda93/ (pda_classes/shell/doom93.txt).

Run: python tools/make_art93.py
Needs numpy and Pillow.

| Image | Role |
| footband.png | barArt: dark glass along the foot, FOOT_BAND tall, a hairline on top, deepening downward; tiles across |
| row9.png | rowArt: the open menu name's bar, dark red with a bright edge on the left (insets 8,4,4,4) |
| melt.png | meltArt: gray stone in courses of slabs, 320 by 200 |
"""
import os
import sys

try:
    import numpy as np
    from PIL import Image
except ImportError:
    sys.exit("make_art93: needs numpy and Pillow")

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graphics", "pda93")
FOOT_BAND = 124         # PDA_Layout.FOOT_BAND

# PLAYPAL's grays, dark to light.
GRAY = [0x13, 0x1b, 0x23, 0x27, 0x2f, 0x37, 0x3b, 0x43, 0x47, 0x4f, 0x57, 0x5b, 0x63, 0x6b, 0x6f, 0x77, 0x7f, 0x83,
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
    i = np.clip(tone * len(GRAY), 0, len(GRAY) - 1).astype(int)
    v = np.array(GRAY)[i]
    return np.repeat(v[..., None], 3, 2).astype(float)


def save(a, name, block=1):
    a = np.clip(a, 0, 255).astype(np.uint8)
    im = Image.fromarray(np.repeat(np.repeat(a, block, 0), block, 1))
    im.save(os.path.join(OUT, name + ".png"), optimize=True)
    print(name, im.size)


def bar():
    # The game shows through: alpha 196 under the hairline, 236 at the foot.
    h, w = FOOT_BAND, 64
    a = np.zeros((h, w, 4))
    a[:, :, :3] = 6
    a[:, :, 3] = np.linspace(196, 236, h)[:, None]
    a[0:2] = (0x46, 0x46, 0x46, 255)
    a[2] = (0x14, 0x14, 0x14, 255)
    save(a, "footband")


def row():
    a = np.zeros((16, 32, 4))
    a[:] = (0x6e, 0, 0, 215)
    a[:, :4] = (0xe8, 0, 0, 255)
    save(a, "row9")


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


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    bar()
    row()
    melt()
