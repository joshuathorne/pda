"""Drawing helpers of the art generators of FACET and PRAETOR (make_artfacet.py, make_artpraetor.py).

Fields are float arrays: color 0..255, coverage and alpha 0..1. `seed(n)` gives a part a generator of its own,
which `noise` draws from, so one part made alone matches a full run.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 4              # supersample of drawn lines and shapes

rng = np.random.default_rng(1994)


def seed(n):
    global rng
    rng = np.random.default_rng(n)


def solid(rgb, alpha):
    a = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 255)])
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def blur(a, r):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.float32), "F")
    # GaussianBlur has no F mode: two 8-bit planes keep 16 bits of depth.
    lo = np.asarray(im)
    hi = np.floor(lo)
    fr = (lo - hi) * 255
    g = ImageFilter.GaussianBlur(r)
    h = np.asarray(Image.fromarray(hi.astype(np.uint8)).filter(g)).astype(float)
    f = np.asarray(Image.fromarray(fr.astype(np.uint8)).filter(g)).astype(float)
    return h + f / 255


def noise(h, w, cell, octaves=4, gain=0.55):
    """Value noise in -1..1."""
    out = np.zeros((h, w))
    amp, tot = 1.0, 0.0
    for _ in range(octaves):
        gh, gw = max(2, int(h / cell) + 2), max(2, int(w / cell) + 2)
        g = Image.fromarray((rng.random((gh, gw)) * 255).astype(np.uint8))
        a = np.asarray(g.resize((w, h), Image.BICUBIC)).astype(float) / 127.5 - 1
        out += a * amp
        tot += amp
        amp *= gain
        cell = max(1.5, cell / 2)
    return out / tot


def shape(size, pts, ss=4):
    """A polygon's coverage, drawn at `ss` times and reduced."""
    w, h = size
    im = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(im).polygon([(x * ss, y * ss) for x, y in pts], fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255


def glow(im, r, k=1.0):
    """A soft halo of the image's own color under it."""
    halo = np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(float)
    out = solid(halo[..., :3], halo[..., 3] * k)
    out.alpha_composite(im)
    return out


def over(dst, rgb, a):
    """Lays (rgb, alpha 0..1) over a float RGBA (rgb, alpha 0..1) pair."""
    drgb, da = dst
    oa = a + da * (1 - a)
    orgb = (rgb * a[..., None] + drgb * (da * (1 - a))[..., None]) / np.maximum(oa, 1e-6)[..., None]
    return orgb, oa


def strokes(w, h, segs):
    """Lines as a coverage mask: each ((x0, y0), (x1, y1), width) drawn at SS times and reduced."""
    im = Image.new("L", (w * SS, h * SS), 0)
    d = ImageDraw.Draw(im)
    for (x0, y0), (x1, y1), t in segs:
        d.line([(x0 * SS, y0 * SS), (x1 * SS, y1 * SS)], fill=255, width=max(1, int(round(t * SS))))
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255


def edges_of(pts, t, diag=1.414):
    """The outline's segments at width t; a diagonal takes `diag` times it, so it reads as heavy as a rule."""
    segs = []
    for i in range(len(pts)):
        p, q = pts[i], pts[(i + 1) % len(pts)]
        slant = abs(p[0] - q[0]) > 0.5 and abs(p[1] - q[1]) > 0.5
        segs.append((p, q, t * (diag if slant else 1.0)))
    return segs


def nine(im, ins, along=True, sides=True):
    """Asserts a nine-slice's stretched cells are uniform: its bands along their length unless `along` is false,
    and its middle rows down, the ends' too unless `sides` is false, for a strip drawn at the bar's height."""
    l, t, r, b = ins
    px = np.asarray(im).astype(int)
    h, w = px.shape[:2]
    if along and w - l - r > 1:
        mid = px[:, l:w - r]
        assert abs(mid - mid[:, :1]).max() <= 2, "a band varies along it"
    if h - t - b > 1:
        mid = px[t:h - b] if sides else px[t:h - b, l:w - r]
        assert abs(mid - mid[:1]).max() <= 2, "a side varies down it"


def report(folder, role, name, ins):
    """The skin role that names a nine-slice, as the theme's file writes it."""
    print("   %s=graphics/%s/%s.png,%d,%d,%d,%d" % ((role, folder, name) + tuple(ins)))
