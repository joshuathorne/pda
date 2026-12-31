#!/usr/bin/env python3
"""Draws the hi-fi controller buttons of FACET, PRAETOR, EMPLOYEE DATA DEVICE and HELLBREACH (the padArt role),
standard library only.

graphics/<theme>/pad<size>.png is a row of square cells, one file per drawn height so a button shows
pixel for pixel under nearest filtering. The cell order is CELLS, mirrored by PDA_PadArt's constants
(pda_classes/widgets/padart.txt). Labels are not drawn: the game sets them in the theme's face.
"""
import math
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# PDA_PadArt.Rung lists the same ladder.
SIZES = (24, 28, 32, 40, 48, 56, 64, 80, 96)

THEMES = {
    "pdafacet": dict(top="1a3d62", bot="081320", edge="4a7fae", hi="9fd4ff", lit="4fb3ff", ink="e6f3ff",
                     cut=26, chamfer=False),
    "pdapraetor": dict(top="2b2226", bot="0b0b0e", edge="a8281f", hi="ff8a70", lit="e8352a", ink="e8ecf0",
                       cut=16, chamfer=True),
    "pdaedd": dict(top="4e6669", bot="1f2d30", edge="9fbcbf", hi="e4fbff", lit="6fdbe8", ink="eef8f9",
                   cut=8, chamfer=True),
    "pdahellbreach": dict(top="4f5557", bot="1e2022", edge="c8b4aa", hi="ffc4a0", lit="ff6a45", ink="f6f2ee",
                          cut=8, chamfer=True),
}

XBOX = (("4fbd5e", "24702f"), ("e4564d", "922420"), ("4c90e6", "22498f"), ("e9bd35", "9a7010"))
PLAYSTATION = ("7caae6", "e85e5e", "dc82cc", "4ac4a6")

CELLS = (["face"] + ["xb%d" % i for i in range(4)] + ["ps%d" % i for i in range(4)]
         + ["menu", "view", "plus", "minus", "dpad", "arm_u", "arm_d", "arm_l", "arm_r",
            "stick", "push", "way_u", "way_d", "way_l", "way_r",
            "plate", "bump_l", "bump_r", "trig_l", "trig_r"])


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# Shapes are signed distance functions in the 128-unit design space, negative inside.

def poly(pts):
    edges = [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]

    def d(x, y):
        best, inside = 1e9, False
        for (ax, ay), (bx, by) in edges:
            best = min(best, segment_distance(x, y, ax, ay, bx, by))
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                inside = not inside
        return -best if inside else best

    ys = [p[1] for p in pts]
    d.top, d.bottom = min(ys), max(ys)
    return d


def circle(cx, cy, r):
    def d(x, y):
        return math.hypot(x - cx, y - cy) - r

    d.top, d.bottom = cy - r, cy + r
    return d


def segment_distance(x, y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy) if dx or dy else 0.0
    t = max(0.0, min(1.0, t))
    return math.hypot(x - ax - t * dx, y - ay - t * dy)


def line(pts, closed=False):
    segs = list(zip(pts, pts[1:] + (pts[:1] if closed else [])))
    if not closed:
        segs = segs[:len(pts) - 1]

    def d(x, y):
        return min(segment_distance(x, y, a[0], a[1], b[0], b[1]) for a, b in segs)

    return d


def ring(cx, cy, r):
    return lambda x, y: abs(math.hypot(x - cx, y - cy) - r)


class Cell:
    def __init__(self, size):
        self.s = size
        self.k = size / 128.0
        self.px = [[0.0, 0.0, 0.0, 0.0] for _ in range(size * size)]

    def paint(self, cover):
        """cover(x, y) in design units returns (rgb, alpha) or None."""
        for j in range(self.s):
            y = (j + 0.5) / self.k
            for i in range(self.s):
                hit = cover((i + 0.5) / self.k, y)
                if not hit or hit[1] <= 0.0:
                    continue
                color, a = hit
                p = self.px[j * self.s + i]
                out = a + p[3] * (1 - a)
                for c in range(3):
                    p[c] = (color[c] * a + p[c] * p[3] * (1 - a)) / out
                p[3] = out

    def cov(self, dist):
        """Coverage of the output pixel for a signed distance in design units."""
        return max(0.0, min(1.0, 0.5 - dist * self.k))

    def fill(self, shape, color, alpha=1.0):
        self.paint(lambda x, y: (color, alpha * self.cov(shape(x, y))))

    def stroke(self, path, color, width, alpha=1.0):
        width = max(width, 1.4 / self.k)
        self.paint(lambda x, y: (color, alpha * self.cov(path(x, y) - width / 2)))

    def body(self, shape, t, fill=None, sheen=True):
        """Drop shadow, vertical gradient, sheen, inner glow, edge."""
        top, bot = (rgb(fill[0]), rgb(fill[1])) if fill else (rgb(t["top"]), rgb(t["bot"]))
        self.paint(lambda x, y: ((0, 0, 0), 0.47 * self.cov(shape(x, y - 4))))
        span = shape.bottom - shape.top
        hi, edge = rgb(t["hi"]), rgb(t["edge"])
        width = max(4.5, 1.2 / self.k)

        def face(x, y):
            d = shape(x, y)
            a = self.cov(d)
            if a <= 0:
                return None
            f = max(0.0, min(1.0, (y - shape.top) / span))
            c = [top[n] + (bot[n] - top[n]) * f for n in range(3)]
            if sheen and (x - 8) + (y - shape.top) < span * 0.75:
                c = [c[n] + (255 - c[n]) * 0.07 for n in range(3)]
            if d > -5.5:
                c = [c[n] + (hi[n] - c[n]) * 0.22 for n in range(3)]
            return c, a * 0.96

        self.paint(face)
        self.paint(lambda x, y: (edge, self.cov(abs(shape(x, y)) - width / 2)))


def plate(t, x, y, w, h, cut, mirror=False):
    """PRAETOR chamfers four corners; FACET cuts top right and bottom left, `mirror` the other pair."""
    r, s, c = x + w, y + h, cut
    if t["chamfer"]:
        return poly([(x + c, y), (r - c, y), (r, y + c), (r, s - c), (r - c, s), (x + c, s), (x, s - c), (x, y + c)])
    if mirror:
        return poly([(x + c, y), (r, y), (r, s - c), (r - c, s), (x, s), (x, y + c)])
    return poly([(x, y), (r - c, y), (r, y + c), (r, s), (x + c, s), (x, s - c)])


DPAD = [(45, 4), (83, 4), (83, 45), (124, 45), (124, 83), (83, 83), (83, 124), (45, 124), (45, 83),
        (4, 83), (4, 45), (45, 45)]


def turned(pts, quarter):
    """Points turned clockwise by quarter turns about the cell's middle."""
    for _ in range(quarter):
        pts = [(128 - y, x) for x, y in pts]
    return pts


def draw(name, size, t):
    cell = Cell(size)
    face = circle(64, 62, 58)
    cut = t["cut"]
    ink, lit = rgb(t["ink"]), rgb(t["lit"])
    # U, D, L, R as quarter turns from up.
    quarter = {"u": 0, "d": 2, "l": 3, "r": 1}

    if name == "face":
        cell.body(face, t)
    elif name.startswith("xb"):
        cell.body(face, t, fill=XBOX[int(name[2])])
    elif name.startswith("ps"):
        cell.body(face, t)
        color, i = rgb(PLAYSTATION[int(name[2])]), int(name[2])
        if i == 0:
            cell.stroke(line([(43, 41), (85, 83)]), color, 10)
            cell.stroke(line([(85, 41), (43, 83)]), color, 10)
        elif i == 1:
            cell.stroke(ring(64, 62, 25), color, 10)
        elif i == 2:
            cell.stroke(line([(42, 40), (86, 40), (86, 84), (42, 84)], True), color, 10)
        else:
            cell.stroke(line([(64, 33), (92, 81), (36, 81)], True), color, 10)
    elif name in ("menu", "view", "plus", "minus"):
        cell.body(plate(t, 10, 16, 108, 94, cut - 4), t)
        if name == "menu":
            for y in (43, 63, 83):
                cell.stroke(line([(38, y), (90, y)]), ink, 8)
        elif name == "view":
            cell.stroke(line([(35, 39), (73, 39), (73, 70), (35, 70)], True), ink, 7)
            cell.fill(poly([(54, 55), (94, 55), (94, 88), (54, 88)]), rgb(t["bot"]))
            cell.stroke(line([(54, 55), (94, 55), (94, 88), (54, 88)], True), ink, 7)
        else:
            cell.stroke(line([(41, 63), (87, 63)]), ink, 9)
            if name == "plus":
                cell.stroke(line([(64, 40), (64, 86)]), ink, 9)
    elif name == "dpad":
        cell.body(poly(DPAD), t, sheen=False)
    elif name.startswith("arm_"):
        cell.fill(poly(turned([(50, 9), (78, 9), (78, 44), (64, 60), (50, 44)], quarter[name[4]])), lit)
    elif name == "stick":
        cell.body(circle(64, 62, 58), t)
        cell.body(circle(64, 62, 40), t)
    elif name == "push":
        cell.body(circle(64, 64, 43), t)
        cell.body(circle(64, 64, 29), t)
    elif name.startswith("way_"):
        cell.fill(poly(turned([(64, 0), (92, 21), (36, 21)], quarter[name[4]])), lit)
    elif name == "plate":
        cell.body(plate(t, 4, 6, 120, 110, cut), t, sheen=False)
    elif name.startswith("bump_"):
        cell.body(plate(t, 4, 22, 120, 82, cut, name.endswith("l")), t, sheen=False)
    elif name == "trig_l":
        cell.body(poly([(4, 38), (42, 6), (124, 6), (124, 116), (4, 116)]), t, sheen=False)
    elif name == "trig_r":
        cell.body(poly([(4, 6), (86, 6), (124, 38), (124, 116), (4, 116)]), t, sheen=False)
    else:
        raise ValueError(name)
    return cell


def write_png(path, width, height, rows):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    raw = b"".join(b"\0" + bytes(r) for r in rows)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    for theme, t in THEMES.items():
        folder = os.path.join(ROOT, "graphics", theme)
        for size in SIZES:
            cells = [draw(name, size, t) for name in CELLS]
            rows = []
            for j in range(size):
                row = bytearray()
                for c in cells:
                    for p in c.px[j * size:(j + 1) * size]:
                        row += bytes((int(p[0] + 0.5), int(p[1] + 0.5), int(p[2] + 0.5), int(p[3] * 255 + 0.5)))
                rows.append(row)
            write_png(os.path.join(folder, "pad%d.png" % size), size * len(cells), size, rows)
        print(theme, len(SIZES), "files")


if __name__ == "__main__":
    main()
