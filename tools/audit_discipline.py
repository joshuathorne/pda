#!/usr/bin/env python3
"""Fail on colour literals, named fonts, canvas constants or raw clip calls outside their owning files.

Run: python tools/audit_discipline.py. Exit 1 on a violation, 0 otherwise.
"""
import os
import pathlib
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ZS = os.path.join(HERE, "..", "pda_classes")

# Colours with fixed meaning: controller buttons (keycap), the colour parser
# (skinservice), automap legend (tabmap), low-ammo thresholds (equipment).
COLOUR_OK = {"keycap.txt", "skinservice.txt", "tabmap.txt", "equipment.txt"}

# Files that resolve a face: skin, PageFont() (page, picker, resultspage),
# ReadFace() (guide), and headless overlays (mapoverlay, temporal).
FONT_OK = {"skin.txt", "page.txt", "picker.txt", "guide.txt", "resultspage.txt",
           "mapoverlay.txt", "temporal.zs"}

CANVAS_OK = {"layout.txt"}
CLIP_OK = {"layout.txt"}

FONTS = r"\b(smallfont|bigfont|newsmallfont|newconsolefont|confont|" \
        r"intermissionfont|alterbigfont|originalsmallfont)\b"


def strip(src):
    """Strip // comments and string bodies."""
    src = re.sub(r"//[^\n]*", "", src)
    src = re.sub(r'"(?:[^"\\]|\\.)*"', '""', src)
    return src


def files():
    """Yield (relative path, stripped source) for every .txt/.zs under pda_classes/, recursively."""
    root = pathlib.Path(ZS)

    for f in sorted(root.rglob("*")):
        if f.suffix in (".txt", ".zs") and f.is_file():
            rel = f.relative_to(root).as_posix()

            yield rel, strip(f.read_text(encoding="utf-8"))


def main(argv):
    fails = []

    for path, src in files():
        # Exemption sets are keyed by basename.
        name = os.path.basename(path)

        if name not in COLOUR_OK and name != "skin.txt":
            for m in re.finditer(r"Color\s*\(\s*\d+", src):
                fails.append((path, "COLOUR", m.group(0).strip(),
                              "a literal colour. Add a role to PDA_Skin and "
                              "take it from the skin."))
            for m in re.finditer(r"0x[0-9A-Fa-f]{6,8}\b", src):
                fails.append((path, "COLOUR", m.group(0),
                              "a packed colour literal. Same answer: name it "
                              "in PDA_Skin."))

        if name not in FONT_OK:
            for m in re.finditer(FONTS, src, re.I):
                fails.append((path, "FONT", m.group(0),
                              "a named face. Take the Font the page threaded "
                              "in; PDA_Page resolves it once."))

        if name not in CANVAS_OK:
            for m in re.finditer(r"const\s+DESIGN_[WH]\b", src):
                fails.append((path, "CANVAS", m.group(0),
                              "a second copy of the canvas. Call "
                              "PDA_Layout.Scale(W, H)."))

        if name not in CLIP_OK:
            for m in re.finditer(r"Screen\s*\.\s*(SetClipRect|ClearClipRect|"
                                 r"GetClipRect)\b", src):
                fails.append((path, "CLIP", m.group(0),
                              "a raw clip call. PDA_Clip.Push/Pop restores "
                              "what was there instead of clearing it."))

    if not fails:
        print("discipline: colour, font, canvas and clip all held across "
              "%d files" % len(list(files())))
        return 0

    print("\nFAIL: %d departure(s) from the framework's own rules.\n"
          % len(fails))

    for name, rule, what, why in fails:
        print("   %-18s %-7s %-22s %s" % (name, rule, what, why))

    print()
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
