"""Prove this mod's colliding graphic names are safe, and stay safe.

48 files under graphics/ shorten to a name another file also shortens to:
csh_overkill.png and csh_overload.png both become the lump CSH_OVER, and the
element pips collide with their own highlight variants. The engine really does
truncate - FileSystem stores an 8-char shortName per entry
(filesystem.cpp:114-172) and FTextureManager names a texture from
GetFileShortName (texturemanager.cpp:456), so pk3tool.py reports seven real
shadowing errors on the shipped pk3.

None of them bite, for one reason: every reference to this mod's own art is a
PATH. CheckForTexture resolves any name containing a '/' through
CheckNumForFullName, bypassing the short name entirely -
"we intentionally only look for textures in subdirectories",
texturemanager.cpp:244-250. So "Graphics/cshicon/csh_el_fireH.png" finds the
right file and "csh_el_fireH" would find nothing at all.

That makes the invariant load-bearing and invisible: the day someone writes a
bare name for one of these, the art silently resolves to the wrong file or to
nothing, with no error anywhere. This asserts it instead.

Run:  python tools/audit_art_names.py
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.normpath(os.path.join(HERE, ".."))
ART = os.path.join(MOD, "graphics")

LINE_COMMENT = re.compile(r"//[^\n]*")
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
STRING_LIT = re.compile(r'"([^"\n]*)"')

# THE DEVICE SCREENS ARE IN THE PDA ARCHIVE and still draw this mod's art, so
# this walk has to reach across into it. That is 25 references, and they are
# the ones that most need the gate: all forty csh_tab_*.png share the lump
# CSH_TAB_. The art itself lives here, so only the SOURCE list is split.
PDA_ARC = os.path.normpath(os.path.join(MOD, "..", "pda",
                                        "pda_classes", "integrations", "arcade"))

SRC = []
for sub in (os.path.join(MOD, "csh_classes"), PDA_ARC):
    if not os.path.isdir(sub):
        continue
    for dp, dn, fn in os.walk(sub):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            if f.lower().endswith((".txt", ".zsc", ".zs")):
                SRC.append(os.path.join(dp, f))
for root in ("zscript.txt", "menudef.txt", "fontdefs.txt", "language.txt"):
    p = os.path.join(MOD, root)
    if os.path.isfile(p):
        SRC.append(p)

# MENUDEF and LANGUAGE count for PATH references but are not scanned for bare
# ones: a MENUDEF string is usually an identifier, not a lump. `Submenu
# "Style & Variety", "csh_Style"` names a menu that happens to collide with
# csh_style.png, which this reported as a violation on its first run.
# fontdefs.txt stays in, because its glyph names ARE bare lump references and
# a glyph over 8 characters is a genuine fault.
NO_BARE = {"menudef.txt", "language.txt"}


def short(stem):
    return stem[:8].upper()


# Every graphic, by the lump name the engine will actually give it.
art = {}            # relative path -> stem
for dp, dn, fn in os.walk(ART):
    for f in fn:
        if not f.lower().endswith((".png", ".lmp", ".jpg", ".imgz")):
            continue
        rel = os.path.relpath(os.path.join(dp, f), MOD).replace(os.sep, "/")
        art[rel] = os.path.splitext(f)[0]

groups = {}
for rel, stem in art.items():
    groups.setdefault(short(stem), []).append(rel)
colliding = {k: v for k, v in groups.items() if len(v) > 1}

# Every string literal in source, and whether it is a path.
lits = []
for p in SRC:
    raw = io.open(p, encoding="utf-8", errors="replace").read()
    text = LINE_COMMENT.sub("", BLOCK_COMMENT.sub("", raw))
    rel = os.path.relpath(p, MOD).replace(os.sep, "/")
    for m in STRING_LIT.finditer(text):
        lits.append((rel, text[:m.start()].count("\n") + 1, m.group(1)))

paths = set()
bare = {}           # lowercased bare literal -> [(file, line)]
for rel, line, s in lits:
    if not s:
        continue
    if "/" in s:
        paths.add(s.lower())
    elif os.path.basename(rel) not in NO_BARE:
        bare.setdefault(s.lower(), []).append((rel, line))

errors = []
unreferenced = []

for rel, stem in sorted(art.items()):
    refd = rel.lower() in paths
    # A bare reference by stem or by the truncated lump name is the defect.
    for form in (stem.lower(), short(stem).lower()):
        if form in bare:
            # Safe only when nothing else shortens to the same lump AND the
            # name is short enough to survive truncation intact.
            if len(stem) > 8 or short(stem) in colliding:
                for f, l in bare[form]:
                    errors.append((f, l, form, rel))
    if not refd:
        unreferenced.append(rel)

print("  graphics files            : %d" % len(art))
print("  colliding 8-char lumps    : %d groups, %d files"
      % (len(colliding), sum(len(v) for v in colliding.values())))
print("  path-form references      : %d" % len(paths))
print()

if errors:
    print("  BARE NAME ON A TRUNCATED OR COLLIDING GRAPHIC - resolves to the")
    print("  wrong file or to nothing, with no error at load:\n")
    for f, l, form, rel in errors:
        print('    %-34s :%-5d "%s"  ->  %s' % (f, l, form, rel))
    print("\n  %d violation(s). Reference it by path: \"%s\"." % (len(errors), rel))
    sys.exit(1)

print("  Every colliding graphic is referenced only by path, so the engine")
print("  resolves it through CheckNumForFullName and the collisions are inert.")

if unreferenced:
    print("\n  Not referenced from source (%d) - generated art drawn by a name"
          "\n  built at runtime, or dead files:" % len(unreferenced))
    for rel in unreferenced[:12]:
        print("    %s" % rel)
    if len(unreferenced) > 12:
        print("    ... and %d more" % (len(unreferenced) - 12))
