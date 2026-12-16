#!/usr/bin/env python3
"""Fail on color literals, named fonts, canvas constants, raw clip calls or unclipped fills outside
their owning files, on an unqualified static in a non-Actor class or one with an unfiled engine base, and on
a ThinkerIterator without a statnum.

Run: python tools/audit_discipline.py [script dir]. Another mod's classes may extend this mod's. Exit 1 on a violation, 0 otherwise.
--selftest seeds each color and font form and fails if one goes undetected.
"""
import os
import pathlib
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PDA = os.path.join(HERE, "..", "pda_classes")
ZS = PDA

# Colors with fixed meaning: controller buttons (keycap), the color parser
# (skinservice), automap legend (tabmap), low-ammo thresholds (equipment).
COLOR_OK = {"keycap.txt", "skinservice.txt", "tabmap.txt", "tabequipment.txt"}

# Files that resolve a face: skin, PageFont() (page, resultspage),
# ReadFace() (guide), and headless overlays (mapoverlay, temporal).
FONT_OK = {"skinservice.txt", "skin.txt", "page.txt", "guide.txt", "resultspage.txt",
           "mapoverlay.txt", "statscreen.txt", "temporal.zs", "caps.txt"}

CANVAS_OK = {"layout.txt"}
CLIP_OK = {"layout.txt"}

# Draws inside a subclass's PDA_Scroll (PDA_GridTab.RosterUnbounded) without naming one.
SCROLLED = {"shell/gridtab.txt"}

FONTS = r"\b(smallfont|bigfont|newsmallfont|newconsolefont|confont|" \
        r"intermissionfont|alterbigfont|originalsmallfont)\b|\bFont\s*\.\s*(FindFont|GetFont)\s*\("

# A color given as numbers or as a string, whose body strip() has blanked.
COLORS = r'Color\s*\(\s*(?:\d|"")|\bColor\s+\w+\s*=\s*""|\b(?:Dim|Fill)\s*\(\s*""'

SEEDS = (("COLOR", "Color(255, 0, 0);"), ("COLOR", 'Color c = "FF0000";'),
         ("COLOR", 'Color c = Color("red");'), ("COLOR", 'Screen.Dim("red", 1, 0, 0, 9, 9);'),
         ("COLOR", "c = 0xFF0000;"), ("FONT", "let f = BigFont;"),
         ("FONT", 'let f = Font.FindFont("BIGFONT");'), ("FONT", 'let f = Font.GetFont("X");'))

# Engine bases a pda class may extend, by whether they descend from Actor (VkDoom
# wadsrc/static/zscript). A base in neither set fails as BASE until it is filed here.
ENGINE_ACTOR = {"Actor", "StateProvider", "Inventory", "CustomInventory", "Weapon",
                "Ammo", "Health", "Armor", "BasicArmor", "Key", "Powerup",
                "PowerupGiver", "PlayerPawn"}
ENGINE_OBJECT = {"Object", "Thinker", "SectorEffect", "EventHandler",
                 "StaticEventHandler", "Service", "Menu", "GenericMenu", "ListMenu",
                 "OptionMenu", "StatusScreen", "DoomStatusScreen",
                 "RavenStatusScreen", "BaseStatusBar", "LevelPostProcessor",
                 # A Thinker, no Actor (visualthinker.zs: Class VisualThinker : Thinker native).
                 "VisualThinker",
                 # Project Brutality's Gearbox wheel container, an Object (gearbox/pb/tokens.zs).
                 "WheelInfoContainer"}
ENGINE_OBJECT_PREFIX = ("OptionMenuItem", "ListMenuItem")

HEAD = re.compile(r"^[ \t]*(extend[ \t]+)?(?:class|struct)[ \t]+(\w+)"
                  r"[ \t]*(?::[ \t]*(\w+))?[^{;]*\{", re.M)
STATIC_FN = re.compile(r"^[ \t]*((?:\w+[ \t]+)*?)static[ \t]+(?!const\b)"
                       r"((?:\w+[ \t]+)*)[\w<>,. \t\[\]]*?\b(\w+)[ \t]*\(", re.M)
ITERATOR = re.compile(r"ThinkerIterator\s*\.\s*Create\s*\(")
SCOPE_WORD = re.compile(r"\b(ui|play|clearscope)\b")

def strip(src):
    """Blank comments and string bodies, keeping every newline."""
    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))

    src = re.sub(r"/\*.*?\*/", blank, src, flags=re.S)
    src = re.sub(r"//[^\n]*", "", src)
    src = re.sub(r'"(?:[^"\\]|\\.)*"', '""', src)
    return src

def close(src, at, pair="{}"):
    """Index of the bracket that closes the one at `at`."""
    depth = 0

    for i in range(at, len(src)):
        if src[i] == pair[0]:
            depth += 1
        elif src[i] == pair[1]:
            depth -= 1
            if depth == 0:
                return i

    return len(src)

def top_level_comma(text):
    """True when `text` holds a comma outside every nested bracket."""
    depth = 0

    for c in text:
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            return True

    return False

def scope_fails(sources, parents):
    """SCOPE and BASE failures across every class and struct body in `sources`; `parents` holds their bases."""
    bases, bodies, unplaced = {}, [], set()

    for _, src in parents:
        bases.update({m.group(2): m.group(3) for m in HEAD.finditer(src) if not m.group(1)})

    for path, src in sources:
        for m in HEAD.finditer(src):
            if not m.group(1):
                bases[m.group(2)] = m.group(3)
            bodies.append((path, src, m.end() - 1, close(src, m.end() - 1),
                           m.group(2)))

    fails = []

    def is_actor(name, where, seen=()):
        if name in bases and name not in seen:
            base = bases[name]
            return bool(base) and is_actor(base, where, seen + (name,))
        if name in ENGINE_ACTOR:
            return True
        if name not in ENGINE_OBJECT and not name.startswith(ENGINE_OBJECT_PREFIX) \
                and name not in unplaced:
            unplaced.add(name)
            fails.append((where, "BASE", name,
                          "an engine base the scope rule cannot place. File it "
                          "under ENGINE_ACTOR or ENGINE_OBJECT."))
        return False

    for path, src, start, end, cls in bodies:
        inner = [(s, e) for p, _, s, e, _ in bodies
                 if p == path and start < s < end]

        for m in STATIC_FN.finditer(src, start, end):
            if any(s < m.start() < e for s, e in inner):
                continue

            where = "%s:%d" % (path, src.count("\n", 0, m.start()) + 1)

            if not is_actor(cls, where) and \
                    not SCOPE_WORD.search(m.group(1) + " " + m.group(2)):
                fails.append((where, "SCOPE", cls + "." + m.group(3),
                              "an unqualified static. Write clearscope, or "
                              "ui/play when the body needs that side."))

    return fails

def files(top=None):
    """Yield (relative path, stripped source) for every .txt/.zs under `top` (default ZS), recursively."""
    root = pathlib.Path(top or ZS)

    for f in sorted(root.rglob("*")):
        if f.suffix in (".txt", ".zs") and f.is_file():
            rel = f.relative_to(root).as_posix()

            yield rel, strip(f.read_text(encoding="utf-8"))

def look_fails(path, src):
    """COLOR and FONT failures in one stripped source. Exemption sets are keyed by basename."""
    name, fails = os.path.basename(path), []

    if name not in COLOR_OK and name != "skin.txt":
        for m in re.finditer(COLORS, src):
            fails.append((path, "COLOR", m.group(0).strip(),
                          "a literal color. Add a role to PDA_Skin and "
                          "take it from the skin."))
        for m in re.finditer(r"0x[0-9A-Fa-f]{6,8}\b", src):
            fails.append((path, "COLOR", m.group(0),
                          "a packed color literal. Same answer: name it "
                          "in PDA_Skin."))

    if name not in FONT_OK:
        for m in re.finditer(FONTS, src, re.I):
            fails.append((path, "FONT", m.group(0),
                          "a named face. Take the Font the page threaded "
                          "in; PDA_Page resolves it once."))

    return fails

def selftest():
    missed = [s for rule, s in SEEDS
              if rule not in {f[1] for f in look_fails("seed.txt", strip(s))}]
    print("selftest: %s" % ("missed %s" % missed if missed else "%d seeds caught" % len(SEEDS)))
    return 1 if missed else 0

def main(argv):
    global ZS
    if "--selftest" in argv:
        return selftest()
    if len(argv) > 1:
        ZS = argv[1]

    fails = scope_fails(list(files()), files(PDA))

    for path, src in files():
        name = os.path.basename(path)
        fails += look_fails(path, src)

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

        if name not in CLIP_OK and (path.startswith("widgets/") or path in SCROLLED
                                    or re.search(r"\bPDA_Scroll\b", src)):
            for m in re.finditer(r"Screen\s*\.\s*Dim\b", src):
                fails.append((path, "FILL", m.group(0),
                              "a fill that ignores the clip's right and bottom "
                              "edges. Call PDA_Clip.Fill."))

        for m in ITERATOR.finditer(src):
            end = close(src, m.end() - 1, "()")
            if top_level_comma(src[m.end():end]):
                continue

            fails.append((path, "STATNUM", " ".join(src[m.start():end + 1].split()),
                          "an iterator over every thinker list. Pass the "
                          "statnum the walk needs, e.g. Thinker.STAT_DEFAULT."))

    if not fails:
        print("discipline: color, font, canvas, clip, fill, scope, bases and statnums "
              "all held across "
              "%d files" % len(list(files())))
        return 0

    print("\nFAIL: %d departure(s) from the framework's own rules.\n"
          % len(fails))

    for name, rule, what, why in fails:
        print("   %-18s %-10s %-22s %s" % (name, rule, what, why))

    print()
    return 1

if __name__ == "__main__":
    sys.exit(main(sys.argv))
