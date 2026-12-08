"""Generate graphics/pdaui/turn_shade.png, the shadow a turning page casts (PDA_Turn): black, its alpha
falling from left to right.

Run: python tools/make_turnart.py
"""
import os
import sys

try:
    from PIL import Image
except ImportError:
    sys.path.insert(0, "E:/tmp/pylibs")
    from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graphics", "pdaui", "turn_shade.png")
W, H = 128, 8

im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
for x in range(W):
    for y in range(H):
        im.putpixel((x, y), (0, 0, 0, int(255 * (1 - x / (W - 1)) ** 1.8)))
im.save(OUT, optimize=True)
print(im.size)
