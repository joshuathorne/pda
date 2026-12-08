"""Generate the MAP tab's art in graphics/pdaui: map_base.png, the round base under a figure, and
map_glow.png, a point of light.

White; the map colours it (PDA_MapFigure).
Run: python tools/make_mapart.py (Pillow: pip install --target E:/tmp/pylibs pillow).
"""
import math
import os

from PIL import Image, ImageDraw

SIZE = 128              # final px, both
SS = 4                  # supersample factor
RIM = 12                # base rim weight, final px
DISC = 110              # base alpha inside the rim
FALL = 2.2              # glow falloff exponent

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaui")


def save(name, mask):
    art = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 0))
    art.putalpha(mask)

    path = os.path.normpath(os.path.join(OUT, name))
    art.save(path, optimize=True)
    print(path)


def base():
    edge = SIZE * SS - 1
    rim = RIM * SS

    mask = Image.new("L", (SIZE * SS, SIZE * SS), 0)
    pen = ImageDraw.Draw(mask)
    pen.ellipse((0, 0, edge, edge), fill=255)
    pen.ellipse((rim, rim, edge - rim, edge - rim), fill=DISC)

    return mask.resize((SIZE, SIZE), Image.LANCZOS)


def glow():
    mask = Image.new("L", (SIZE, SIZE), 0)
    mid = SIZE / 2

    for y in range(SIZE):
        for x in range(SIZE):
            far = math.hypot(x + 0.5 - mid, y + 0.5 - mid) / mid
            mask.putpixel((x, y), int(255 * max(0.0, 1.0 - far) ** FALL))

    return mask


save("map_base.png", base())
save("map_glow.png", glow())
