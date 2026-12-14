"""Generate the navigation wheel's own art (PDA_Wheel), white and shaped by alpha, into graphics/pdaui/.

Run: python tools/make_wheelart.py

| Image       | Holds                                                                |
| wheel_field | what the names lie on: the wheel, darker between its hub and its rim |
| wheel_lines | its still rings                                                      |
| wheel_ticks | the rim's marks, which turn                                          |

One pixel is a design unit. The radii are PDA_Wheel's: read from pda_classes/widgets/wheel.txt.
"""
import math
import os
import re
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    sys.path.insert(0, "E:/tmp/pylibs")
    from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaui")
SRC = os.path.join(HERE, "..", "pda_classes", "widgets", "wheel.txt")

SS = 4


def const(name):
    m = re.search(r"const %s\s*=\s*(-?[\d.]+)" % name, open(SRC, encoding="utf-8").read())
    if not m:
        sys.exit("wheel.txt has no const " + name)
    return float(m.group(1))


CENTER, RIM, HUB, LABEL_OUT = (const(n) for n in ("CENTER", "RIM", "HUB", "LABEL_OUT"))
W, H = int(CENTER + RIM) + 4, int(RIM * 2) + 4


def circle(d, cx, cy, r, fill=None, outline=None, width=0):
    d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=fill, outline=outline,
              width=int(width * SS))


def save(mask, w, h, name):
    im = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    im.putalpha(mask.resize((w, h), Image.LANCZOS))
    im.save(os.path.join(OUT, name + ".png"), optimize=True)
    print(name, im.size)


def main():
    still = Image.new("L", (W * SS, H * SS), 0)
    d = ImageDraw.Draw(still)
    circle(d, CENTER, H / 2, RIM, fill=170)
    circle(d, CENTER, H / 2, LABEL_OUT + 12, fill=255)
    circle(d, CENTER, H / 2, HUB, fill=205)
    save(still, W, H, "wheel_field")

    lines = Image.new("L", (W * SS, H * SS), 0)
    d = ImageDraw.Draw(lines)
    for r, t in ((RIM, 2), (RIM - 14, 1), (LABEL_OUT + 12, 1), (HUB, 2)):
        circle(d, CENTER, H / 2, r, outline=255, width=t)
    save(lines, W, H, "wheel_lines")

    n = int(RIM * 2)
    s = 2
    ticks = Image.new("L", (n * s, n * s), 0)
    d = ImageDraw.Draw(ticks)
    for i in range(180):
        a = math.radians(i * 2)
        r0 = RIM - (14 if i % 15 == 0 else 8)
        d.line([(n / 2 + r * math.cos(a)) * s if k == 0 else (n / 2 + r * math.sin(a)) * s
                for r in (r0, RIM - 2) for k in (0, 1)], fill=255, width=3 * s // 2)
    save(ticks, n, n, "wheel_ticks")


if __name__ == "__main__":
    main()
