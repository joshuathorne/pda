#!/usr/bin/env python3
"""Fail when the PDA's and the arcade's copies of shared code differ.

Both mods load without the other, so each carries its own copy of:

  mapname.txt       the block from "// Shared block:" to "// End of shared block."
  monsters.txt      the same, against the arcade's species.txt
  engine/caps.txt   the public functions both files declare in the same class
  filter/game-heretic/keyconf.slots, filter/game-hexen/keyconf.slots   the whole file, at each mod's root

The comparison maps the PDA_/CSH_ class prefixes to one name. It ignores the block's header
comment and the comments of caps.txt.

Run: python Addons/CUSTOM/pda/tools/audit_mapname_copies.py. Exit 1 on a difference.
"""
import difflib
import os
import re
import sys

import audit_enginetier as tier

_HERE = os.path.dirname(os.path.abspath(__file__))
_CUSTOM = os.path.dirname(os.path.dirname(_HERE))

PDA = os.path.join(_CUSTOM, "pda", "pda_classes")
ARCADE = os.path.join(_CUSTOM, "joshs_arcade_doom", "csh_classes")

MAPNAME = [os.path.join(PDA, "shell", "mapname.txt"), os.path.join(ARCADE, "mapname.txt")]
ENEMY = [os.path.join(PDA, "shell", "monsters.txt"), os.path.join(ARCADE, "species.txt")]
CAPS = [os.path.join(d, "engine", "caps.txt") for d in (PDA, ARCADE)]
SLOTS = [[os.path.join(_CUSTOM, mod, "filter", game, "keyconf.slots") for mod in ("pda", "joshs_arcade_doom")]
         for game in ("game-heretic", "game-hexen")]

START = "// Shared block:"
END = "// End of shared block."


def read(path):
    """Text of a file, prefixes normalised."""
    with open(path, encoding="utf-8") as f:
        return re.sub(r"\b(PDA|CSH)_", "X_", f.read())


def block(path):
    """Lines after the header comment up to the end marker."""
    lines = read(path).splitlines()

    starts = [i for i, l in enumerate(lines) if l.strip().startswith(START)]
    ends = [i for i, l in enumerate(lines) if l.strip() == END]

    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        sys.exit(f"{path}: expected one '{START}' header before one '{END}' marker")

    i = starts[0]
    while i < ends[0] and lines[i].strip().startswith("//"):
        i += 1

    return lines[i:ends[0]]


def public_functions():
    """Lines of the functions both caps.txt declare, one list per copy."""
    found = []
    for path in CAPS:
        name = path.replace(os.sep, "/")
        _, _, funcs, _ = tier.caps({name: read(path)})
        found.append({(k, n): f for k, fs in funcs.items() for n, f in fs.items() if not f[0]})

    both = sorted(set(found[0]) & set(found[1]))
    return [[l for k in both
             for l in [f"{k[0]}.{k[1]}: {c[k][1]} ({c[k][2]})",
                       *(l.rstrip() for l in c[k][3].splitlines() if l.strip())]]
            for c in found]


def main():
    bad = 0

    for what, paths, (a, b) in (
            ("mapname block", MAPNAME, [block(p) for p in MAPNAME]),
            ("enemy test block", ENEMY, [block(p) for p in ENEMY]),
            ("caps.txt functions", CAPS, public_functions()),
            *((os.path.basename(os.path.dirname(p[0])) + " slots", p, [read(f).splitlines() for f in p])
              for p in SLOTS)):
        if a == b:
            print(f"{what}: identical, {len(a)} lines")
            continue

        bad += 1
        sys.stdout.writelines(difflib.unified_diff(
            [l + "\n" for l in a], [l + "\n" for l in b], *paths))

    if bad:
        print("Make both copies textually identical apart from the class prefix.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
