#!/usr/bin/env python3
"""Check temporal_ cvars against TT_Options, LANGUAGE, README defaults, presets and the SKILLS page.

Run: python tools/audit_temporal.py. Exit 1 on a problem, 0 otherwise.
"""
import io
import os
import re
import sys

PDA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TT = os.path.join("pda_classes", "temporal")

# Console-only diagnostic.
NOT_IN_MENU = {"temporal_dev"}

# Cvars the SKILLS page (temporal_guide.zs) does not read.
NOT_IN_GUIDE = {
    "temporal_dev",
    "temporal_latent_range",
    "temporal_threat_range",
    "temporal_notify",
    "temporal_notify_tics",
}

# Clamped reads the SKILLS page makes through Temporal_Handler (temporal.zs).
GUIDE_HELPERS = {
    "Temporal_Handler.Threshold()": "temporal_threshold",
    "Temporal_Handler.Cooldown()": "temporal_cooldown",
}

# README Autosave table label -> cvar.
ROWS = {
    "Progress per save": "temporal_threshold",
    "Time between saves": "temporal_cooldown",
    "Calm first": "temporal_dwell",
    "Lowest health": "temporal_health_floor",
    "Wait for sleeping monsters": "temporal_latent",
    "Wait after keys, switches": "temporal_lockout",
}

# Cvars preset Command rows must leave untouched.
NOT_IN_PRESET = {"temporal_enabled", "temporal_at_start", "temporal_notify",
                 "temporal_notify_tics"}

# Preset whose values must equal the cvarinfo.txt defaults.
DEFAULT_PRESET = "TT_P_NORMAL"


def read(*name):
    return io.open(os.path.join(PDA, *name), encoding="utf-8").read()


def section(text, start, stop):
    """Return text from `start` to the next `stop`."""
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(stop, i + len(start))
    return text[i:j if j >= 0 else len(text)]


def main():
    ci = read("cvarinfo.txt")
    md = read("MENUDEF.txt")
    lg = read("LANGUAGE.txt")
    rd = section(read("README.md"), "## Autosave", "\n## ")
    gs = re.sub(r"//[^\n]*", "", read(TT, "temporal_guide.zs"))
    zs = re.sub(r"//[^\n]*", "", read(TT, "temporal.zs"))
    menu = section(md, 'OptionMenu "TT_Options"', "\n}")

    bad = []

    decl = {}
    for m in re.finditer(
            r"^\s*(server|user|nosave)(?:\s+noarchive)?\s+\w+\s+(temporal_\w+)"
            r"\s*=\s*([^;]+);", ci, re.M):
        decl[m.group(2)] = m.group(3).strip()
        # Settings outlive savegames: a `server` cvar is written into each save and
        # restored on load (VkDoom g_game.cpp:1966-2009). Per-machine values stay
        # safe while Attempt refuses multiplayer (checked below).
        if m.group(1) != "nosave":
            bad.append("%s is `%s`; a save would revert it, so it must be `nosave`"
                       % (m.group(2), m.group(1)))

    attempt = section(zs, "void Attempt(", "\n\t}")
    if not re.search(r"if\s*\(\s*multiplayer\s*\)\s*\{[^}]*return", attempt):
        bad.append("Temporal_Handler.Attempt no longer refuses multiplayer; "
                   "the nosave settings differ per machine")

    if not menu:
        bad.append('MENUDEF.txt has no OptionMenu "TT_Options"')

    in_menu = set(re.findall(r"\b(temporal_\w+)\b", menu))
    in_guide = set(re.findall(r"\b(temporal_\w+)\b", gs))
    in_guide |= {cv for call, cv in GUIDE_HELPERS.items() if call in gs}
    in_code = set(re.findall(r"\b(temporal_\w+)\b", zs))

    for c in sorted(set(decl) - in_menu - NOT_IN_MENU):
        bad.append("%s is on no row of TT_Options" % c)
    for c in sorted(in_menu - set(decl)):
        bad.append("TT_Options names %s, which is not declared" % c)
    for c in sorted(in_guide - set(decl)):
        bad.append("the guide quotes %s, which is not declared" % c)
    for c in sorted(in_code - set(decl)):
        bad.append("the handler reads %s, which is not declared" % c)
    for c in sorted(set(decl) - in_guide - NOT_IN_GUIDE):
        bad.append("%s is a setting the SKILLS page never explains" % c)

    used = set(re.findall(r'"\$(TT_\w+)"', md))
    used |= set(re.findall(r'"\$(TT_\w+)"', zs + gs))
    defined = set(re.findall(r"^\s*(TT_\w+)\s*=", lg, re.M))

    for s in sorted(used - defined):
        bad.append("$%s is asked for and LANGUAGE does not define it" % s)
    for s in sorted(defined - used):
        bad.append("LANGUAGE defines %s, which nothing names" % s)

    seen = set()
    for label, val in re.findall(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|",
                                 rd, re.M):
        if label.startswith("---") or label == "Setting":
            continue
        if label not in ROWS:
            bad.append("README row %r is not checked against a cvar" % label)
            continue

        cv = ROWS[label]
        seen.add(label)
        got = val.strip()
        # Tic cvars are written in seconds for the player: 35 tics = 1 s.
        sec = re.fullmatch(r"(\d+(?:\.\d+)?) s", got)
        if sec:
            got = str(round(float(sec.group(1)) * 35))
        got = {"on": "true", "off": "false"}.get(got, got)

        if got != decl.get(cv, ""):
            bad.append("README says %s is %r; cvarinfo.txt says %r"
                       % (cv, got, decl.get(cv, "")))

    for label in sorted(set(ROWS) - seen):
        bad.append("README has no row for %s" % ROWS[label])

    # Each preset sets every gating cvar (PDA_TabAutosave parses the command to
    # show SET NOW); DEFAULT_PRESET matches cvarinfo.txt.
    want = (in_menu & set(decl)) - NOT_IN_MENU - NOT_IN_PRESET
    cmds = re.findall(r'^\s*Command\s+"\$(TT_P_\w+)",\s*"([^"]*)"', menu,
                      re.M)
    if not cmds:
        bad.append("TT_Options has no preset Command rows")
    if DEFAULT_PRESET not in [c for c, _ in cmds]:
        bad.append("TT_Options has no %s row" % DEFAULT_PRESET)

    for name, cmd in cmds:
        got = dict(re.findall(r"set\s+(temporal_\w+)\s+(-?\d+)", cmd))
        for c in sorted(want - set(got)):
            bad.append("preset %s leaves %s unset" % (name, c))
        for c in sorted(set(got) - want):
            bad.append("preset %s sets %s, which no preset should" % (name, c))
        if name != DEFAULT_PRESET:
            continue
        for c, v in sorted(got.items()):
            d = {"true": "1", "false": "0"}.get(decl.get(c, ""), decl.get(c))
            if v != d:
                bad.append("preset %s sets %s %s; cvarinfo.txt says %s"
                           % (name, c, v, decl.get(c)))

    print("audit_temporal - %d cvars, %d strings, %d README rows\n"
          % (len(decl), len(defined), len(seen)))

    if bad:
        for b in bad:
            print("  FAIL  %s" % b)
        print("\n%d problem(s)." % len(bad))
        return 1

    print("  OK - every dial is on the menu, every string resolves, every")
    print("       README default matches, and the guide explains them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
