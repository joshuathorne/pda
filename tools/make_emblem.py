"""Generate graphics/pdaui/pda_emblem.png, the UAC mark for the UAC Station skin.

Run: python tools/make_emblem.py (Pillow: pip install --target E:/tmp/pylibs pillow).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

SS = 4                  # supersample factor
# Dimensions below are final px; px() scales them by SS.
W, H = 1100, 1000       # final canvas, before the trim
CX = W // 2
PAD = 10                # final px of clear space kept round the trimmed ink

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaui", "pda_emblem.png")

# First found is used; with none, the mark draws without lettering.
FONTS = (
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/tahomabd.ttf",
)

STROKE = 52             # the triangle's and the ring's line weight

TRI = ((CX, 120), (CX - 450, 772), (CX + 450, 772))

RING_C = (CX, 336)
RING_R = 128

BAR = (CX - 262, 500, CX + 262, 552)        # left, top, right, bottom
BAR_R = 26

# text, cap height, center y, tracking, max width. Clearances: ring ends at 464,
# bar 500..552, caps 590..710, base stroke inner edge 746.
CAPTION = ("U.A.C.", 120, 650, 26, 620)

# Below the triangle base.
SUBCAP = ("UNION AEROSPACE", 46, 872, 28, 960)


def px(v):
    return int(round(v * SS))


def load_font(cap_height):
    """Return the first available font sized to a cap height of `cap_height` final px."""
    for path in FONTS:
        if not os.path.isfile(path):
            continue

        # Solve point size from the measured height of "H".
        probe = ImageFont.truetype(path, 100)
        bb = probe.getbbox("H")
        got = bb[3] - bb[1]
        if got <= 0:
            continue

        return ImageFont.truetype(path, int(round(100 * px(cap_height) / got)))

    print("make_emblem: no bold font found; drawing the mark without "
          "lettering", file=sys.stderr)
    return None


def tracked(d, text, font, cy, track, maxw, fill=255):
    """Draw `text` centered with `track` px letter-spacing, shrinking the spacing to fit `maxw`."""
    if not font:
        return

    widths = [d.textlength(c, font=font) for c in text]
    glyphs = sum(widths)
    gaps = len(text) - 1

    gap = px(track)
    if gaps > 0 and glyphs + gap * gaps > px(maxw):
        gap = max(0.0, (px(maxw) - glyphs) / gaps)

    x = px(CX) - (glyphs + gap * gaps) * 0.5
    for c, w in zip(text, widths):
        d.text((x, px(cy)), c, font=font, fill=fill, anchor="lm")
        x += w + gap


def build():
    m = Image.new("L", (px(W), px(H)), 0)
    d = ImageDraw.Draw(m)

    stroke = px(STROKE)

    # One closed polyline with round joins; a stroked polygon mitres into spikes at this weight.
    pts = [(px(x), px(y)) for x, y in TRI]
    d.line(pts + [pts[0]], fill=255, width=stroke, joint="curve")

    # joint="curve" leaves the closing seam square; cap every vertex.
    r = stroke // 2
    for cx, cy in pts:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)

    cx, cy = px(RING_C[0]), px(RING_C[1])
    rr = px(RING_R)
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=255, width=stroke)

    d.rounded_rectangle([px(BAR[0]), px(BAR[1]), px(BAR[2]), px(BAR[3])],
                        radius=px(BAR_R), fill=255)

    for text, cap, cy, track, maxw in (CAPTION, SUBCAP):
        tracked(d, text, load_font(cap), cy, track, maxw)

    # Ink touching the canvas edge means the mark is clipped.
    bb = m.getbbox()
    assert bb, "the mark drew nothing"
    assert bb[0] > 0 and bb[1] > 0 and bb[2] < px(W) and bb[3] < px(H), (
        "the mark reaches the canvas edge: %r in %r" % (bb, (px(W), px(H))))

    m = m.resize((W, H), Image.LANCZOS)

    # Trim to the ink: PDA_Chrome.Emblem sizes by height, so padding shrinks the mark.
    bb = m.getbbox()
    if bb:
        bb = (max(0, bb[0] - PAD), max(0, bb[1] - PAD),
              min(W, bb[2] + PAD), min(H, bb[3] + PAD))
        m = m.crop(bb)

    # White; PDA_Chrome.Emblem draws with DTA_Alpha only, so the ground supplies the tint.
    img = Image.new("RGBA", m.size, (255, 255, 255, 0))
    img.putalpha(m)

    return img


def main():
    img = build()

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT)

    print("wrote %s  %dx%d" % (os.path.normpath(OUT), img.width, img.height))


if __name__ == "__main__":
    main()
