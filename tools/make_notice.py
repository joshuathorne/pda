"""Draw the autosave notice's spinner, graphics/tt_spin0-7.png: a turning cube of riveted bronze plates, each
faced with Font Awesome's skull (U+F54C, credits.txt).

Run: python tools/make_notice.py (Pillow, numpy and scipy in E:/tmp/pylibs; fontawesomefree for the glyph).
Prints NOTE_FRAMES, NOTE_MS and NOTE_ASPECT for pda_classes/temporal/temporal.zs. FRAMES frames turn the cube a
quarter, which loops: every face is the same plate. Seeded, so a rerun writes the same pixels.
"""
import math
import os
import sys

sys.path.insert(0, "E:/tmp/pylibs")
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.normpath(os.path.join(HERE, "..", "graphics"))
FA = ("E:/tmp/pylibs/fontawesomefree/static/fontawesomefree/otfs/"
      "Font Awesome 6 Free-Solid-900.otf")
SKULL = 0xF54C

FRAMES = 8
MS = 55              # per frame: a quarter turn in 0.44 s
SIZE = 64            # frame, final pixels
SS = 4               # supersample
TEX = 256            # plate texture
EYE = 6.0            # camera distance in cube half-widths; the near edge reads larger
LIGHT = np.array([-0.55, 0.45, 0.70])
RNG = np.random.default_rng(0x5C011)

BRONZE_DARK = np.array([70, 46, 26], float) / 255
BRONZE_LITE = np.array([168, 116, 62], float) / 255
BONE = np.array([226, 204, 168], float) / 255
SOOT = np.array([34, 22, 14], float) / 255


def noise(n, cells):
    """Smooth value noise, n x n, from a cells x cells lattice."""
    lat = RNG.random((cells + 1, cells + 1))
    t = np.linspace(0, cells, n, endpoint=False)
    i = t.astype(int)
    f = t - i
    f = f * f * (3 - 2 * f)
    a = lat[i][:, i] * (1 - f)[None, :] + lat[i][:, i + 1] * f[None, :]
    b = lat[i + 1][:, i] * (1 - f)[None, :] + lat[i + 1][:, i + 1] * f[None, :]
    return a * (1 - f)[:, None] + b * f[:, None]


def skull_mask(px):
    m = Image.new("L", (TEX, TEX), 0)
    font = ImageFont.truetype(FA, px)
    ImageDraw.Draw(m).text((TEX // 2, TEX // 2 + 4), chr(SKULL), font=font, fill=255, anchor="mm")
    return np.asarray(m, float) / 255


def plate():
    """One face: brushed bronze in a bevelled frame, a rivet in each corner, the skull embossed in bone."""
    y, x = (np.mgrid[0:TEX, 0:TEX] + 0.5) / TEX
    grain = 0.55 * noise(TEX, 6) + 0.30 * noise(TEX, 24) + 0.15 * RNG.random((TEX, TEX))
    streak = noise(TEX, 3)[:, :1] * 0.25 + noise(TEX, 40)[:, :1] * 0.2
    v = np.clip(0.35 + 0.45 * grain + streak, 0, 1)
    rgb = BRONZE_DARK + (BRONZE_LITE - BRONZE_DARK) * v[..., None]

    # Frame: a raised band lit on its top-left lip, shadowed on its bottom-right one.
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    band = edge < 0.085
    lit = ((x < y) & (x + y < 1)) | ((x > y) & (x + y < 1))   # left and top lips face the light
    rgb = np.where(band[..., None], rgb * np.where(lit, 1.18, 0.72)[..., None], rgb)
    groove = (edge > 0.085) & (edge < 0.1)
    rgb = np.where(groove[..., None], rgb * 0.45, rgb)

    # Rivets: domes lit from the upper left.
    for cx, cy in ((0.14, 0.14), (0.86, 0.14), (0.14, 0.86), (0.86, 0.86)):
        d = np.hypot(x - cx, y - cy) / 0.045
        dome = d < 1
        h = np.sqrt(np.clip(1 - d * d, 0, 1))
        shade = 0.55 + 0.6 * np.clip(((cx - x) * 0.7 + (cy - y) * 0.7) / 0.045 + h * 0.5, 0, 1)
        rgb = np.where(dome[..., None], BRONZE_LITE * shade[..., None], rgb)
        rim = (d >= 1) & (d < 1.35)
        rgb = np.where(rim[..., None], rgb * 0.55, rgb)

    # Skull: bone with an embossed edge, dark sockets, a soot outline.
    m = skull_mask(int(TEX * 0.56))
    filled = ndimage.binary_fill_holes(m > 0.5).astype(float)
    holes = np.clip(filled - m, 0, 1)
    soft = ndimage.gaussian_filter(m, 3.0)
    gy, gx = np.gradient(soft)
    relief = np.clip(1.0 - 9.0 * (gx * 0.7 + gy * 0.7), 0.55, 1.35)
    bone = BONE * relief[..., None] * (0.92 + 0.08 * noise(TEX, 12))[..., None]
    outline = np.clip(ndimage.grey_dilation(m, size=(7, 7)) - m, 0, 1)
    rgb = rgb * (1 - outline[..., None] * 0.85) + SOOT * outline[..., None] * 0.85
    rgb = rgb * (1 - m[..., None]) + bone * m[..., None]
    rgb = rgb * (1 - holes[..., None]) + SOOT * holes[..., None]
    return np.clip(rgb, 0, 1)


def frame(tex, angle):
    """The cube turned by angle about the vertical axis, ray-cast in perspective; RGBA, SIZE square."""
    n = SIZE * SS
    v, u = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    u, v = u * 1.62, -v * 1.62                       # fits the widest silhouette, a 45 degree turn
    eye = np.array([0.0, 0.0, EYE])
    d = np.stack([u, v, np.full_like(u, -(EYE - 1.75))], -1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)

    c, s = math.cos(-angle), math.sin(-angle)       # world to cube: turn back by angle
    rot = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    o = rot @ eye
    dl = d @ rot.T

    with np.errstate(divide="ignore", invalid="ignore"):
        t1 = (-1 - o) / dl
        t2 = (1 - o) / dl
    tmin = np.minimum(t1, t2)
    tmax = np.maximum(t1, t2)
    tnear = tmin.max(-1)
    tfar = tmax.min(-1)
    hit = (tnear < tfar) & (tfar > 0)
    axis = tmin.argmax(-1)
    p = o + dl * tnear[..., None]

    # Face coordinates: across the face (as seen from outside) and up.
    sign = np.take_along_axis(np.sign(p), axis[..., None], -1)[..., 0]
    across = np.where(axis == 0, -p[..., 2] * sign, np.where(axis == 2, p[..., 0] * sign, p[..., 0]))
    up = np.where(axis == 1, -p[..., 2] * sign, p[..., 1])
    tx = np.clip(((across + 1) / 2 * TEX).astype(int), 0, TEX - 1)
    ty = np.clip(((1 - up) / 2 * TEX).astype(int), 0, TEX - 1)
    col = tex[ty, tx]

    normal = np.zeros(p.shape)
    np.put_along_axis(normal, axis[..., None], sign[..., None], -1)
    nw = normal @ rot                               # cube to world
    lamb = np.clip(nw @ (LIGHT / np.linalg.norm(LIGHT)), 0, 1)
    col = col * (0.42 + 0.68 * lamb)[..., None]

    rgba = np.zeros((n, n, 4))
    rgba[..., :3] = np.where(hit[..., None], col, 0)
    rgba[..., 3] = hit.astype(float)
    small = rgba.reshape(SIZE, SS, SIZE, SS, 4).mean(axis=(1, 3))
    a = small[..., 3:4]
    small[..., :3] = np.where(a > 0, small[..., :3] / np.maximum(a, 1e-6), 0)
    return Image.fromarray((np.clip(small, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def main():
    if not os.path.isfile(FA):
        raise SystemExit("Font Awesome OTF not found at %s - pip install --target E:/tmp/pylibs fontawesomefree" % FA)
    for f in os.listdir(OUTDIR):
        if f.startswith("tt_spin") and f.endswith(".png"):
            os.remove(os.path.join(OUTDIR, f))
    tex = plate()
    for i in range(FRAMES):
        frame(tex, i / FRAMES * math.pi / 2).save(os.path.join(OUTDIR, "tt_spin%d.png" % i), optimize=True)
    print("tt_spin0-%d -> %s" % (FRAMES - 1, OUTDIR))
    print("pda_classes/temporal/temporal.zs wants: NOTE_FRAMES %d, NOTE_MS %d, NOTE_ASPECT %.4f" % (FRAMES, MS, 1.0))


if __name__ == "__main__":
    main()
