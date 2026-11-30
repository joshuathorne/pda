"""
Generates the UAC house mark the "UAC Station" PDA skin prints on its glass.

The skin itself lives in the FRAMEWORK (`pda/zscript/skin.txt`,
`PDA_Skin.Station()`) and deliberately names no file: the framework ships no
art, because shipping art would be shipping a consumer's look. This mod is the
consumer, so the mark is ours and this is where it is made - see
`CSH_ResultsPage.SkinFor`, which is the one line that hands it over.

WHY IT IS DRAWN WHITE. `PDA_Chrome.Emblem` draws it with DTA_Alpha and no
colour overlay, so the mark takes its colour from whatever it is composited
over. Flat white at ~5% is a pale grey on any of the four skins' grounds, all
of which are dark; a mark baked in the Station skin's own steel would be a
second place the palette lives, and the first one to drift.

WHY IT IS GEOMETRY AND NOT A TRACED LOGO. At the alpha this draws at, the
silhouette is the only thing that survives - the lettering is below the noise
floor until the mark is scaled large. So it is built from primitives whose
PROPORTIONS carry it: a rounded point-up triangle, a ring set into its upper
half, a bar across its lower one.

Every dimension is in FINAL pixels on the canvas below and is scaled by SS on
the way to the drawing calls, so the constants read at the size the mark is
designed at rather than at the size it is rasterised at.

The output is trimmed to its own ink - `PDA_Chrome.Emblem` sizes by
HEIGHT and keeps the aspect, so padding baked into the file would show up as
the mark drawing smaller than asked for.

Run:  python tools/make_emblem.py
Needs Pillow:  pip install --target E:/tmp/pylibs pillow
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

SS = 4                  # supersample
W, H = 1100, 1000       # final canvas, before the trim
CX = W // 2
PAD = 10                # final px of clear space kept round the trimmed ink

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaui", "pda_emblem.png")

# Bold grotesque, for the two lines of lettering. Any of these does; the mark
# is still correct without one, which is why a miss is a warning and not an
# error.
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

# text, cap height, centre y, tracking, max width. The three stacked elements
# inside the triangle - ring, bar, wordmark - are spaced so none of them
# touches: the ring ends at 464, the bar runs 500..552, and the wordmark's
# caps run 590..710 against a base stroke whose inner edge is 746.
CAPTION = ("U.A.C.", 120, 650, 26, 620)

# Outside the triangle, under its base, which is where the art sets it.
SUBCAP = ("UNION AEROSPACE", 46, 872, 28, 960)


def px(v):
    return int(round(v * SS))


def load_font(cap_height):
    """A font sized so its CAP height is `cap_height` final pixels."""
    for path in FONTS:
        if not os.path.isfile(path):
            continue

        # Point size and cap height are not the same thing, so measure one
        # capital and solve for the size rather than trusting the nominal.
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
    """Draw `text` centred with `track` final px between glyphs.

    Pillow has no letter-spacing, and the mark wants a lot of it - lettering
    on a plate like this is set wide, and run solid it reads as a word rather
    than as a legend.

    TRACKING GIVES WAY BEFORE THE TYPE DOES. The first cut of this ran
    "UNION AEROSPACE" 60px past the canvas and shipped it clipped to
    "NION AEROSPAC", because nothing here knew how wide the line came out.
    `maxw` closes the gaps up to hold the line, and the final-bbox assert in
    build() catches it if even zero tracking will not.
    """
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

    # The triangle, closed and drawn as one polyline so the corners join as
    # round caps. Stroking a polygon instead gives mitres, which at this
    # weight come out as spikes well outside the shape.
    pts = [(px(x), px(y)) for x, y in TRI]
    d.line(pts + [pts[0]], fill=255, width=stroke, joint="curve")

    # `joint="curve"` rounds the INTERIOR joins but leaves the closing seam
    # square, so the first vertex gets a cap of its own.
    r = stroke // 2
    for cx, cy in pts:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)

    # The ring, set into the upper half.
    cx, cy = px(RING_C[0]), px(RING_C[1])
    rr = px(RING_R)
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=255, width=stroke)

    # The bar across the lower half.
    d.rounded_rectangle([px(BAR[0]), px(BAR[1]), px(BAR[2]), px(BAR[3])],
                        radius=px(BAR_R), fill=255)

    for text, cap, cy, track, maxw in (CAPTION, SUBCAP):
        tracked(d, text, load_font(cap), cy, track, maxw)

    # Nothing may touch the canvas edge. A mark that ran off it would be
    # trimmed flush below and draw as a cropped logo with no sign anything
    # was lost - which is exactly how the first render shipped.
    bb = m.getbbox()
    assert bb, "the mark drew nothing"
    assert bb[0] > 0 and bb[1] > 0 and bb[2] < px(W) and bb[3] < px(H), (
        "the mark reaches the canvas edge: %r in %r" % (bb, (px(W), px(H))))

    m = m.resize((W, H), Image.LANCZOS)

    # Trim to the ink. The drawing side sizes by height and keeps the aspect,
    # so any padding left in the file is the mark silently drawing small.
    bb = m.getbbox()
    if bb:
        bb = (max(0, bb[0] - PAD), max(0, bb[1] - PAD),
              min(W, bb[2] + PAD), min(H, bb[3] + PAD))
        m = m.crop(bb)

    # White, with the shape carried entirely by the alpha channel.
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
