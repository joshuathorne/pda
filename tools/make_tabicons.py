"""Generate rail icons (<name>, <name>H, <name>_r, <name>H_r) into graphics/pdaicon.

Glyphs: Font Awesome 6 Free Solid (pip install --target E:/tmp/pylibs fontawesomefree).
"""
import os
import sys

from PIL import Image, ImageFilter, ImageFont

FA = ("E:/tmp/pylibs/fontawesomefree/static/fontawesomefree/otfs/"
      "Font Awesome 6 Free-Solid-900.otf")

SS = 6
SIZE = 72
OUTLINE = 3
GLYPH = 0.76

# Measured off the shipped rail icons; check() compares a regenerated icon to the shipped one.
FILL = (165, 205, 235)
HOT = (220, 236, 247)
FLAT = (222, 236, 240)
FLAT_HOT = (255, 255, 255)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "graphics", "pdaicon")


def glyph_mask(cp):
    px = SIZE * SS
    font = ImageFont.truetype(FA, int(px * GLYPH))

    m = Image.new("L", (px, px), 0)
    from PIL import ImageDraw
    d = ImageDraw.Draw(m)

    ch = chr(cp)
    box = d.textbbox((0, 0), ch, font=font)
    d.text(((px - (box[2] - box[0])) / 2 - box[0],
            (px - (box[3] - box[1])) / 2 - box[1]), ch, font=font, fill=255)

    return m.resize((SIZE, SIZE), Image.LANCZOS)


def tinted(mask, rgb):
    out = Image.new("RGBA", mask.size, rgb + (0,))
    out.putalpha(mask)
    return out


def outlined(mask, rgb):
    # Dilate the alpha for the outline; a stroke erases thin glyph geometry.
    ring = mask.filter(ImageFilter.MaxFilter(OUTLINE * 2 + 1))

    out = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    out.paste(Image.new("RGBA", mask.size, (0, 0, 0, 255)), (0, 0), ring)
    out.paste(tinted(mask, rgb), (0, 0), mask)

    return out


def emit(name, cp, flat_cp=None):
    mask = glyph_mask(cp)
    flat = glyph_mask(flat_cp) if flat_cp else mask

    outlined(mask, FILL).save(os.path.join(OUT, name + ".png"))
    outlined(mask, HOT).save(os.path.join(OUT, name + "H.png"))
    tinted(flat, FLAT).save(os.path.join(OUT, name + "_r.png"))
    tinted(flat, FLAT_HOT).save(os.path.join(OUT, name + "H_r.png"))

    return mask


def check():
    """Regenerate pda_tab_map and print its opaque-pixel delta against the shipped file."""
    ref = Image.open(os.path.join(OUT, "pda_tab_map.png")).convert("RGBA")
    mine = outlined(glyph_mask(0xF14E), FILL)

    a = sum(1 for p in ref.getdata() if p[3] > 10)
    b = sum(1 for p in mine.getdata() if p[3] > 10)

    print("  shipped compass opaque %d, regenerated %d (%+d)" % (a, b, b - a))


if __name__ == "__main__":
    if not os.path.exists(FA):
        sys.exit("Font Awesome OTF not found at %s" % FA)

    check()

    # U+F5CB vector-square
    emit("pda_tab_hudmap", 0xF5CB)

    print("  wrote pda_tab_hudmap{,H,_r,H_r}.png")

    # U+F362 arrow-right-arrow-left
    emit("pda_tab_replaceui", 0xF362)

    print("  wrote pda_tab_replaceui{,H,_r,H_r}.png")

    # U+F1DA clock-rotate-left
    emit("pda_tab_autosave", 0xF1DA)

    print("  wrote pda_tab_autosave{,H,_r,H_r}.png")
