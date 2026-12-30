"""Generate pda_game_options.txt: the options a game asks for before a new game, for NEW GAME's column of them
(PDA_GameOptions). Run: python tools/make_game_options.py

A recipe is one of two kinds.

Toggles name the game's base class, the properties its options declare, and the cvars the game reads. Every class
descending from the base becomes a row, in the order the engine compiles them; its icon is resolved to the full path
of the file that wins in the game's archives, so the PDA draws it by path. A run fails when a recipe's cvars are
missing from the game's CVARINFO or a class lacks its name.

Brutal Doom Platinum 4: BDP_ModifierMenu lists BDPModifier classes (ZScript/Menus/modifiers_menu.zsc,
InitElements), shows those in bdp_unlocked_modifiers or all of them with bdp_modifiers_allunlocked
(ZScript/Modifiers/modifier_events.zsc, UpdateModifierStatus), and writes the chosen class names to
bdp_active_modifiers joined by ", " (modifiers_menu.zsc, OnMenuThink), which BDPModifier_Events reads on every
WorldLoaded.

Valued rows each set an int cvar to one of their values, offered on the start maps the recipe names; a value's gate
is a cvar that must hold 1 or more. A run fails when a row's cvar or a gate is undeclared, or when a start map lacks
a script number or line id its driver uses (the driver's SCRIPT_ and LINE_ constants).

A menu recipe reads the game's own New Game OptionMenu (Doom 4: Titan) into valued rows; a held recipe names cvars
NEW GAME holds while open, checked against the game's source that sets them (Brutal Doom Black Edition); a loadouts
recipe lists the player classes that are loadout slots with their cvars and every item code with its tag (Hideous
Destructor); a skillgate recipe records the skill a game's menu hides unless a map matches a checksum (Doom 64:
Unseen Evil). Each run fails when the game's source no longer matches.

Doom III: its menu maps MAP51, MAP52 and MAP57 (Maps/Map51.wad SCRIPTS) run script 5100 on ENTER, which copies
doom3_reload into D3_Reload and sets the save points to 5; game modes unlock with GamesCompleted, PlusCompleted
and SpeedUnlocked (CVARINFO); PDA_Doom3Start steps the maps' scripts to the choices.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from games import archives, filters_of  # noqa: E402
from weapon_states import Game, archive_files  # noqa: E402

PDA = os.path.normpath(os.path.join(HERE, ".."))
OUT = os.path.join(PDA, "pda_game_options.txt")

RECIPES = {
    "bdp4": {
        "title": "MODIFIERS",
        "base": "BDPModifier",
        "name": "DisplayName",
        "note": "Description",
        "icon": "Icon",
        "on": "bdp_active_modifiers",
        "unlocked": "bdp_unlocked_modifiers",
        "every": "bdp_modifiers_allunlocked",
    },
    "doom3": {
        "title": "OPTIONS",
        "maps": ["MAP51", "MAP52", "MAP57"],
        "driver": "pda_classes/integrations/doom3.txt",
        # (cvar, name, note, [(value, label, gate, note), ...]); the first value has no gate.
        "valued": [
            ("pda_doom3_mode", "Game mode", "", [
                (1, "New Game", "", ""),
                (2, "New Game Plus", "GamesCompleted", "Monsters grow stronger."),
                (3, "New Game Plus II", "PlusCompleted", "Monsters grow stronger still."),
                (4, "Speed Run", "SpeedUnlocked", "One map of your choice, against the clock. Doom Guy only."),
            ]),
            ("pda_doom3_saves", "Save points", "Save points placed in each level.", [
                (5, "Maximum", "", ""),
                (4, "More", "", ""),
                (3, "Normal", "", ""),
                (2, "Fewer", "", ""),
                (1, "Few", "", ""),
                (0, "None", "", ""),
            ]),
            ("doom3_reload", "Weapons", "", [
                (0, "Classic", "", "No reloading."),
                (1, "Reloading", "", "Some weapons reload."),
            ]),
        ],
    },
    # Doom 4: Titan's New Game is an OptionMenu (menudef.txt, MainMenu's first item) with two int cvars.
    "titan": {
        "title": "OPTIONS",
        "menu": "NewGamemenu_Extraoptions",
    },
    # Brutal Doom Black Edition's skill menu (BESTARTGAME) sets bdplayerisalivebebe to 1 under Damnation; a death
    # leaves it 0 and the next spawn dies.
    "bdbe": {
        "held": [("bdplayerisalivebebe", 1, "bdbeonesoulmmodeen")],
        "held_source": ("bezscripts/menu.zsc",
                        r'FindCVar\("bdbeonesoulmmodeen"\)\.GetInt\(\)\s*==\s*1\s*\)\s*\{\s*'
                        r'CVar\.FindCvar\("bdplayerisalivebebe"\)\.SetInt\(1\)'),
    },
    # Hideous Destructor's player classes are loadout slots; each names its cvar (hdplayerpawn.loadout) and the
    # loadout lists items by their refid.
    "hd": {
        "loadouts": {"base": "HDPlayerPawn", "prop": "hdplayerpawn.loadout",
                     "refids": ("hdpickup.refid", "hdweapon.refid")},
    },
    # Doom 64: Unseen Evil's skill menu enables its last item only where E1M1 matches a checksum.
    "d64ue": {
        "skillgate": ("zscript/d64ue/menus/listmenu.zsc",
                      r'i\s*==\s*mDesc\.mItems\.Size\(\)\s*-\s*1\s*\)\s*\{\s*'
                      r'if\s*\(\s*LevelInfo\.MapChecksum\("(\w+)"\)\s*~==\s*"([0-9A-Fa-f]+)"'),
    },
}

CVARLINE = re.compile(r'(?im)^\s*((?:(?:server|user|nosave|noarchive|cheat|latch)\s+)*)(\w+)\s+(\w+)\s*=')


def declared_cvars(arcs):
    """name -> type of every cvar the archives' CVARINFO lumps declare."""
    names = {}
    for a in arcs:
        for path, reader in a.items():
            if path.startswith('#') or os.path.basename(path).split('.')[0] != 'cvarinfo':
                continue
            for m in CVARLINE.finditer(strip_line_comments(reader().decode('latin-1'))):
                names[m.group(3).lower()] = m.group(2).lower()
    return names


def strip_line_comments(src):
    return re.sub(r'//[^\n]*', '', src)


def pda_cvars():
    with open(os.path.join(PDA, "cvarinfo.txt"), encoding="utf-8") as f:
        src = strip_line_comments(f.read())
    return {m.group(3).lower(): m.group(2).lower() for m in CVARLINE.finditer(src)}


def prop(body, base, key):
    m = re.search(r'(?im)^\s*%s\.%s\s+"((?:[^"\\]|\\.)*)"' % (re.escape(base), re.escape(key)), body)
    return m.group(1).replace('\\"', '"') if m else ""


def icon_path(arcs, lump):
    """The full path of the file named `lump` that the engine finds last, or "" (the last archive wins)."""
    want = lump.lower()
    found = ""
    for a in arcs:
        for path in sorted(p for p in a if not p.startswith('#')):
            if os.path.splitext(os.path.basename(path))[0] == want:
                found = path
    return found


def plain(word, field, *values):
    for v in values:
        if any(c in str(v) for c in ';:|\n'):
            raise SystemExit("make_game_options: %s's %s holds a separator: %r" % (word, field, v))


def toggle_rows(word, r, arcs):
    g = Game(word)

    have = declared_cvars(arcs)
    for key in ("on", "unlocked", "every"):
        if r[key].lower() not in have:
            raise SystemExit("make_game_options: %s declares no cvar %s" % (word, r[key]))

    out = []
    for k in g.classes.values():
        if k.name.lower() == r["base"].lower() or not g.descends(k, r["base"]):
            continue
        name = prop(k.body, r["base"], r["name"])
        if not name:
            raise SystemExit("make_game_options: %s's %s has no %s" % (word, k.name, r["name"]))
        note = prop(k.body, r["base"], r["note"])
        icon = icon_path(arcs, prop(k.body, r["base"], r["icon"])) if prop(k.body, r["base"], r["icon"]) else ""
        for field in (name, note, icon):
            if ';' in field or '\n' in field:
                raise SystemExit("make_game_options: %s's %s holds a separator: %r" % (word, k.name, field))
        out.append("%s;%s;%s;%s" % (k.name, name, note, icon))
    header = "@%s;%s;%s;%s;%s" % (word, r["title"], r["on"], r["unlocked"], r["every"])
    return header, out


def wad_lumps(data):
    count, off = struct.unpack_from('<ii', data, 4)
    out = {}
    for i in range(count):
        pos, size, nm = struct.unpack_from('<ii8s', data, off + 16 * i)
        out[nm.rstrip(b'\0').decode('latin-1').upper()] = data[pos:pos + size]
    return out


def driver_numbers(path):
    """The driver's SCRIPT_ numbers and LINE_ ids, by constant name."""
    with open(os.path.join(PDA, path), encoding="utf-8") as f:
        src = f.read()
    scripts = {m.group(1): int(m.group(2)) for m in re.finditer(r'const\s+(SCRIPT_\w+)\s*=\s*(\d+)\s*;', src)}
    lines = {m.group(1): int(m.group(2)) for m in re.finditer(r'const\s+(LINE_\w+)\s*=\s*(\d+)\s*;', src)}
    if not scripts or not lines:
        raise SystemExit("make_game_options: %s declares no SCRIPT_ or LINE_ constants" % path)
    return scripts, lines


def check_map(word, lump, files, scripts, lines):
    """Fails unless the map's live scripts hold every SCRIPT_ number and its TEXTMAP every LINE_ id; the save
    points row is LINE_SAVES + 0..5."""
    reader = files.get("maps/%s.wad" % lump.lower())
    if not reader:
        raise SystemExit("make_game_options: %s has no maps/%s.wad" % (word, lump))
    lumps = wad_lumps(reader())
    src = re.sub(r'(?s)/\*.*?\*/', '', lumps.get('SCRIPTS', b'').decode('latin-1'))
    src = strip_line_comments(src)
    live = {int(n) for n in re.findall(r'(?im)^\s*script\s+(\d+)', src)}
    for name, n in scripts.items():
        if n not in live:
            raise SystemExit("make_game_options: %s %s runs no script %d (%s)" % (word, lump, n, name))
    ids = {int(n) for n in re.findall(r'(?m)^\s*id\s*=\s*(\d+)\s*;', lumps.get('TEXTMAP', b'').decode('latin-1'))}
    want = set(lines.values()) | {lines["LINE_SAVES"] + k for k in range(6)}
    missing = sorted(want - ids)
    if missing:
        raise SystemExit("make_game_options: %s %s has no line ids %s" % (word, lump, missing))
    if '"M_SKULL1"' not in src:
        raise SystemExit("make_game_options: %s %s never marks a row with M_SKULL1" % (word, lump))


def valued_rows(word, r, arcs):
    game = declared_cvars(arcs)
    mine = pda_cvars()
    files = {}
    for a in arcs:
        files.update({k: v for k, v in a.items() if not k.startswith('#')})

    out = []
    for cvar, name, note, values in r["valued"]:
        kind = game.get(cvar.lower()) or mine.get(cvar.lower())
        if kind != "int":
            raise SystemExit("make_game_options: %s declares no int cvar %s" % (word, cvar))
        if values[0][2]:
            raise SystemExit("make_game_options: %s's %s first value has a gate" % (word, cvar))
        plain(word, cvar, name, note)
        each = []
        for value, label, gate, vnote in values:
            if gate and gate.lower() not in game:
                raise SystemExit("make_game_options: %s declares no cvar %s" % (word, gate))
            plain(word, cvar, label, gate, vnote)
            each.append("%d:%s:%s:%s" % (value, label, gate, vnote))
        out.append("=%s;%s;%s;%s" % (cvar, name, note, "|".join(each)))

    scripts, lines = driver_numbers(r["driver"])
    for lump in r["maps"]:
        check_map(word, lump, files, scripts, lines)

    header = "@%s;%s;;;;%s" % (word, r["title"], ",".join(r["maps"]))
    return header, out


def flat_files(arcs):
    files = {}
    for a in arcs:
        files.update({k: v for k, v in a.items() if not k.startswith('#')})
    return files


def root_lumps(arcs, base):
    """Every root lump named `base` (menudef, mapinfo), in load order."""
    out = []
    for a in arcs:
        for _label, short, reader in a.get('#roots', []):
            if short.split('.')[0] == base:
                out.append(strip_line_comments(re.sub(r'(?s)/\*.*?\*/', '', reader().decode('latin-1'))))
    return out


def menu_rows(word, r, arcs):
    """Valued rows from the game's own New Game OptionMenu: each Option item over an int cvar, its values and labels
    from its OptionValue list; a label's parenthesis becomes the value's note."""
    game = declared_cvars(arcs)
    src = "\n".join(root_lumps(arcs, "menudef"))
    m = re.search(r'(?is)OptionMenu\s+"?%s"?\s*\{(.*?)\n\}' % re.escape(r["menu"]), src)
    if not m:
        raise SystemExit("make_game_options: %s has no OptionMenu %s" % (word, r["menu"]))
    out = []
    for o in re.finditer(r'(?im)^\s*Option\s+"([^"]*)"\s*,\s*"(\w+)"\s*,\s*"(\w+)"', m.group(1)):
        label, cvar, values = o.groups()
        if game.get(cvar.lower()) != "int":
            raise SystemExit("make_game_options: %s's %s is no int cvar" % (word, cvar))
        v = re.search(r'(?is)OptionValue\s+"?%s"?\s*\{(.*?)\}' % re.escape(values), src)
        if not v:
            raise SystemExit("make_game_options: %s has no OptionValue %s" % (word, values))
        each = []
        for n, text in re.findall(r'(?m)^\s*(-?\d+)\s*,\s*"([^"]*)"', v.group(1)):
            p = re.match(r'(.*?)\s*\((.*)\)\s*$', text)
            lab, note = (p.group(1), p.group(2)) if p else (text, "")
            plain(word, cvar, lab, note)
            each.append("%s:%s::%s" % (n, lab, note))
        name = label.rstrip(": ").strip()
        plain(word, cvar, name)
        out.append("=%s;%s;;%s" % (cvar, name, "|".join(each)))
    if not out:
        raise SystemExit("make_game_options: %s's %s holds no Option over an int cvar" % (word, r["menu"]))
    return out


def held_rows(word, r, arcs):
    """Cvars NEW GAME holds while open, each where its IF cvar holds 1 or more; the game's own source must still do
    the same (held_source)."""
    game = declared_cvars(arcs)
    path, pattern = r["held_source"]
    reader = flat_files(arcs).get(path.lower())
    if not reader or not re.search(pattern, reader().decode('latin-1')):
        raise SystemExit("make_game_options: %s's %s no longer sets what its held rows copy" % (word, path))
    out = []
    for cvar, value, gate in r["held"]:
        for c in (cvar, gate):
            if game.get(c.lower()) != "int":
                raise SystemExit("make_game_options: %s declares no int cvar %s" % (word, c))
        out.append("!%s;%d;%s" % (cvar, value, gate))
    return out


def loadout_rows(word, r, arcs):
    """A player class per loadout slot with the cvar it reads, and every item code with its tag."""
    lo = r["loadouts"]
    g = Game(word)
    game = declared_cvars(arcs)
    out = []
    prop_re = re.compile(r'(?im)^\s*%s\s+"([^"]+)"' % re.escape(lo["prop"]))
    for k in g.classes.values():
        if not g.descends(k, lo["base"]):
            continue
        m = prop_re.search(k.body)
        if not m:
            continue
        if m.group(1).lower() not in game:
            raise SystemExit("make_game_options: %s's %s reads undeclared cvar %s" % (word, k.name, m.group(1)))
        out.append("~%s;%s" % (k.name, m.group(1)))
    if not out:
        raise SystemExit("make_game_options: %s has no %s with %s" % (word, lo["base"], lo["prop"]))
    refid_re = re.compile(r'(?im)^\s*(?:%s)\s+"?([^";\s]+)"?' % "|".join(re.escape(p) for p in lo["refids"]))
    tag_re = re.compile(r'(?im)^\s*tag\s+"([^"]+)"')
    codes = {}
    for k in g.classes.values():
        m = refid_re.search(k.body)
        t = tag_re.search(k.body)
        if m and t and m.group(1).lower() not in codes:
            plain(word, k.name, m.group(1), t.group(1))
            codes[m.group(1).lower()] = "^%s;%s" % (m.group(1), t.group(1))
    out.extend(codes[c] for c in sorted(codes))
    return out


def skillgate_rows(word, r, arcs):
    """The skill a game's skill menu shows only where a map matches a checksum: its last menu item, the last skill
    without NoMenu after the last ClearSkills."""
    path, pattern = r["skillgate"]
    reader = flat_files(arcs).get(path.lower())
    m = re.search(pattern, reader().decode('latin-1')) if reader else None
    if not m:
        raise SystemExit("make_game_options: %s's %s no longer gates its last skill on a checksum" % (word, path))
    skills = []
    for src in root_lumps(arcs, "mapinfo") + root_lumps(arcs, "zmapinfo"):
        for t in re.finditer(r'(?is)\b(clearskills)\b|\bskill\s+(\w+)\s*\{(.*?)\}', src):
            if t.group(1):
                skills = []
            elif not re.search(r'(?i)\bnomenu\b', t.group(3)):
                skills.append(t.group(2))
    if not skills:
        raise SystemExit("make_game_options: %s declares no skills" % word)
    return ["%%%s;%s;%s" % (skills[-1], m.group(1), m.group(2).upper())]


def section(word, r, arcs):
    """The section header and rows a recipe makes; a recipe may combine kinds."""
    if "base" in r:
        return toggle_rows(word, r, arcs)
    if "valued" in r:
        return valued_rows(word, r, arcs)
    rows = []
    if "menu" in r:
        rows += menu_rows(word, r, arcs)
    if "held" in r:
        rows += held_rows(word, r, arcs)
    if "loadouts" in r:
        rows += loadout_rows(word, r, arcs)
    if "skillgate" in r:
        rows += skillgate_rows(word, r, arcs)
    return "@%s;%s;;;" % (word, r.get("title", "")), rows


def main():
    lines = [
        "# GENERATED by tools/make_game_options.py from each game's archives - DO NOT EDIT.",
        "# What a game asks for before a new game, for NEW GAME (PDA_GameOptions). A section heads each game:",
        "# @GAME;TITLE;ON CVAR;UNLOCKED CVAR;ALL UNLOCKED CVAR[;START MAPS], then its rows: a toggle CLASS;NAME;NOTE;ICON,",
        "# a valued row =CVAR;NAME;NOTE;VALUE:LABEL:GATE:NOTE|..., a held cvar !CVAR;VALUE;IF CVAR, a loadout slot",
        "# ~CLASS;CVAR, an item code ^CODE;TAG, or a gated skill %SKILL;MAP;CHECKSUM.",
    ]
    for word, r in RECIPES.items():
        arcs = [archive_files(p, filters_of(word)) for p in archives(word)]
        header, rows = section(word, r, arcs)
        lines.append(header)
        lines.extend(rows)
        print("%s: %d rows" % (word, len(rows)))
    with open(OUT, "w", newline="\n", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
