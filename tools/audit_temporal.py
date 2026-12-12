#!/usr/bin/env python3
"""Check the autosave's cvars, its one menu row, LANGUAGE and the README preset table.

The player's one setting is temporal_autosave (PDA Settings and the SAVE tab). Every other temporal_ cvar is a
noarchive design constant; the numbers that differ between presets come in _rarely/_normal/_often triples, which
Temporal_Handler.Preset picks from.

Run: python tools/audit_temporal.py. Exit 1 on a problem, 0 otherwise.
"""
import io
import os
import re
import sys

PDA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TT = os.path.join("pda_classes", "temporal")

SETTING = "temporal_autosave"
DIAG = {"temporal_dev"}
PRESETS = ("rarely", "normal", "often")
DIALS = ("threshold", "cooldown", "dwell", "health_floor", "lockout")

# README Autosave preset table: row label -> (dial, unit of the written value).
ROWS = {
    "Progress per save": ("threshold", "points"),
    "Time between saves": ("cooldown", "seconds"),
    "Calm first": ("dwell", "tics"),
    "Lowest health": ("health_floor", "percent"),
    "Wait after keys, switches": ("lockout", "tics"),
}


def read(*name):
    return io.open(os.path.join(PDA, *name), encoding="utf-8").read()


def section(text, start, stop):
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(stop, i + len(start))
    return text[i:j if j >= 0 else len(text)]


def written(cell, unit):
    """A README cell in player terms, as the cvar's own unit, or None."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(min|s|%)?", cell.strip())
    if not m:
        return None
    v, suffix = float(m.group(1)), m.group(2)
    if unit == "tics" and suffix == "s":
        return round(v * 35)
    if unit == "seconds":
        return round(v * 60) if suffix == "min" else round(v)
    return round(v)


def main():
    ci = read("cvarinfo.txt")
    md = read("MENUDEF.txt")
    lg = read("LANGUAGE.txt")
    rd = section(read("README.md"), "## Autosave", "\n## ")
    zs = re.sub(r"//[^\n]*", "", read(TT, "temporal.zs"))

    bad = []
    decl, archived = {}, set()
    for m in re.finditer(r"^\s*(server|user|nosave)(\s+noarchive)?\s+\w+\s+(temporal_\w+)\s*=\s*([^;]+);",
                         ci, re.M):
        decl[m.group(3)] = m.group(4).strip()
        if not m.group(2):
            archived.add(m.group(3))
        # A `server` cvar is written into each save and restored on load (VkDoom g_game.cpp:1966-2009).
        if m.group(1) != "nosave":
            bad.append("%s is `%s`; a save would revert it, so it must be `nosave`" % (m.group(3), m.group(1)))

    attempt = section(zs, "void Attempt(", "\n\t}")
    if not re.search(r"if\s*\(\s*multiplayer\s*\)\s*\{[^}]*return", attempt):
        bad.append("Temporal_Handler.Attempt no longer refuses multiplayer; the nosave settings differ per machine")

    if archived != {SETTING}:
        bad.append("archived temporal_ cvars are %s; only %s is a player setting" % (sorted(archived), SETTING))

    row = re.search(r'^\s*Option\s+"\$(TT_\w+)",\s*"%s",\s*"(\w+)"' % SETTING, md, re.M)
    if not row:
        bad.append("MENUDEF has no Option row for %s" % SETTING)
    menu_cvars = set(re.findall(r"\b(temporal_\w+)\b", md))
    for c in sorted(menu_cvars - {SETTING}):
        bad.append("MENUDEF names %s; only %s belongs on a menu" % (c, SETTING))

    values = section(md, 'OptionValue "TT_Frequency"', "\n}")
    if len(re.findall(r"^\s*\d+\s*,", values, re.M)) != 4:
        bad.append("TT_Frequency must offer Off, Rarely, Normal and Often")

    in_code = set(re.findall(r"\b(temporal_\w+)\b", zs))
    for c in sorted(in_code - set(decl)):
        bad.append("the handler reads %s, which is not declared" % c)
    for c in sorted(set(decl) - in_code - DIAG):
        bad.append("%s is declared and the handler never reads it" % c)

    for d in DIALS:
        for p in PRESETS:
            if "temporal_%s_%s" % (d, p) not in decl:
                bad.append("temporal_%s_%s is missing" % (d, p))

    used = set(re.findall(r'"\$(TT_\w+)"', md)) | set(re.findall(r'"\$(TT_\w+)"', zs))
    defined = set(re.findall(r"^\s*(TT_\w+)\s*=", lg, re.M))
    for s in sorted(used - defined):
        bad.append("$%s is asked for and LANGUAGE does not define it" % s)
    for s in sorted(defined - used):
        bad.append("LANGUAGE defines %s, which nothing names" % s)

    seen = set()
    for cells in re.findall(r"^\|([^\n]+)\|\s*$", rd, re.M):
        parts = [c.strip() for c in cells.split("|")]
        label = parts[0]
        if label not in ROWS:
            continue
        seen.add(label)
        dial, unit = ROWS[label]
        for p, cell in zip(PRESETS, parts[1:4]):
            got = written(cell, unit)
            want = decl.get("temporal_%s_%s" % (dial, p), "")
            if got is None or str(got) != want:
                bad.append("README %s, %s says %r; cvarinfo.txt says %s" % (label, p, cell, want))
    for label in sorted(set(ROWS) - seen):
        bad.append("README's Autosave table has no row %r" % label)

    print("audit_temporal - %d cvars, %d strings, %d README rows\n" % (len(decl), len(defined), len(seen)))
    if bad:
        for b in bad:
            print("  FAIL  %s" % b)
        print("\n%d problem(s)." % len(bad))
        return 1
    print("  OK - one setting, every preset number declared and read, every string resolves, README matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
