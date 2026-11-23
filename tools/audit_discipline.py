#!/usr/bin/env python3
"""The four rules this framework is built on, checked instead of remembered.

WHY THIS EXISTS
---------------
A 2026-11-16 review measured the framework as clean on all four and found the
exceptions all sat in one recently-moved file. Clean is not a state a tree
stays in on its own: every rule here was already written down in a header
comment somewhere, and a rule enforced by prose is a rule that drifts the first
time somebody writes the next screen.

Each check names what it is protecting, because a failure that only says
"forbidden" teaches nobody why.

   COLOUR    nothing outside skin.txt picks a colour. A skin names roles, and
             a literal somewhere else is a surface that cannot be reskinned.
   FONT      no file names a font. The page resolves ONE face and threads it;
             a draw that reaches for smallfont ignores the skin.
   CANVAS    the design canvas is declared once. It was in four places, one of
             which had drifted to a formula that disagreed at any aspect but
             16:9.
   CLIP      the clip rectangle is saved and RESTORED through PDA_Clip, never
             cleared. Clearing is "draw anywhere"; a zero rect is "draw
             nowhere", and getting that backwards loses the rest of the page.

WHAT IT DOES NOT DO
-------------------
A text scan, not a parser. It strips // comments and string literals first,
because every one of these words appears legitimately in prose - this file's
own docstring would fail three of the four checks.
"""
import os
import pathlib
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ZS = os.path.join(HERE, "..", "pda_classes")

# Two files, and neither of them CHOOSES a colour, which is what the rule is
# actually about:
#
#   keycap.txt       real controller buttons. A green A and a red B are facts
#                    about the hardware in the player's hands; a skin that
#                    recoloured them would be lying.
#   skinservice.txt  the parser that turns "a0d0f0" into a Color. It constructs
#                    them from a mod's data and picks none of its own.
#   tabmap.txt       a map's legend. Green is a secret you found and red is
#                    one you missed - the convention every automap uses - and
#                    the file says so where it picks them: "no palette should
#                    be able to swap them". A key is a meaning, not a style,
#                    and a skin that recoloured it would make the map lie.
#   equipment.txt    a LOW AMMO gauge. Red under a quarter and amber under a
#                    half is the same kind of fact tabmap's legend is - the
#                    file picks them where it says why ("the bottom quarter
#                    goes red without the player comparing two numbers"), and
#                    a skin that recoloured a warning would remove the
#                    warning. The accent above those thresholds IS the skin's.
COLOUR_OK = {"keycap.txt", "skinservice.txt", "tabmap.txt", "equipment.txt"}

# Naming a face is allowed only where the choice IS the decision, and each of
# these carries its reason in the source:
#
#   skin.txt      defines what "the page's font" means
#   page.txt      PageFont() - the default a page resolves, once
#   picker.txt    the same, for the modal screen
#   guide.txt     ReadFace() - body prose needs real lowercase, and Doom's
#                 SmallFont maps every lowercase glyph to its capital
#   mapoverlay.txt  headless. There is no page to thread a face from, so
#                 the engine's own is the only one it can name.
#
# tabsave.txt WAS on this list, for "a save title is whatever the player typed".
# It no longer names a face at all - it asks PDA_Page.ReadFace, which is the
# one place that decision lives. A dead exemption is a hole waiting for the
# next edit, so it comes off rather than being left as a courtesy.
#   resultspage.txt  PageFont() again, for a consumer's page: it resolves the
#                    arcade face and falls back to BigFont so a missing
#                    fontdef costs the look and not the screen. The same role
#                    page.txt is exempted for, one archive further out.
FONT_OK = {"skin.txt", "page.txt", "picker.txt", "guide.txt", "resultspage.txt",
           "mapoverlay.txt"}

# The canvas lives here and the clip helper lives here.
CANVAS_OK = {"layout.txt"}
CLIP_OK = {"layout.txt"}

FONTS = r"\b(smallfont|bigfont|newsmallfont|newconsolefont|confont|" \
        r"intermissionfont|alterbigfont|originalsmallfont)\b"


def strip(src):
    """Comments and string bodies out, so prose cannot trip a check."""
    src = re.sub(r"//[^\n]*", "", src)
    src = re.sub(r'"(?:[^"\\]|\\.)*"', '""', src)
    return src


def files():
    """Every source under pda_classes/, AT ANY DEPTH.

    A flat os.listdir here meant that the day pda_classes/integrations/ appeared,
    all four rules quietly stopped applying inside it - the audit still passed
    and still printed a file count, which is the failure mode this tree cares
    about most. The exemption sets below are basenames, so they are unaffected
    by the depth.
    """
    root = pathlib.Path(ZS)

    for f in sorted(root.rglob("*")):
        if f.suffix in (".txt", ".zs") and f.is_file():
            rel = f.relative_to(root).as_posix()

            yield rel, strip(f.read_text(encoding="utf-8"))


def main(argv):
    fails = []

    for path, src in files():
        # The rule lists are basenames: a file's exemption belongs to the
        # file, not to where it sits.
        name = os.path.basename(path)

        # ---------------------------------------------------------- COLOUR
        if name not in COLOUR_OK and name != "skin.txt":
            for m in re.finditer(r"Color\s*\(\s*\d+", src):
                fails.append((path, "COLOUR", m.group(0).strip(),
                              "a literal colour. Add a role to PDA_Skin and "
                              "take it from the skin."))
            for m in re.finditer(r"0x[0-9A-Fa-f]{6,8}\b", src):
                fails.append((path, "COLOUR", m.group(0),
                              "a packed colour literal. Same answer: name it "
                              "in PDA_Skin."))

        # ------------------------------------------------------------ FONT
        if name not in FONT_OK:
            for m in re.finditer(FONTS, src, re.I):
                fails.append((path, "FONT", m.group(0),
                              "a named face. Take the Font the page threaded "
                              "in; PDA_Page resolves it once."))

        # ---------------------------------------------------------- CANVAS
        if name not in CANVAS_OK:
            for m in re.finditer(r"const\s+DESIGN_[WH]\b", src):
                fails.append((path, "CANVAS", m.group(0),
                              "a second copy of the canvas. Call "
                              "PDA_Layout.Scale(W, H)."))

        # ------------------------------------------------------------ CLIP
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
