"""Generate pda_game_facts.txt: ARMORY and EQUIPMENT facts per game, from tools/armory_games.txt.
Run: python tools/make_game_facts.py [--accept]

Each line names the states of its class it was written against; tools/armory_games.lock holds their hashes, and a
run fails when a game changed one. Re-check the listed lines against the game, then rerun with --accept.
The output keeps the game as the first field of every row; CSH_GenLump.GameFacts keeps the running game's rows
and drops that field, so each section reads as pda_equipment.txt's section of the same name.
"""
import hashlib
import os
import re
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from games import GAMES, archives, filters_of, pk3_entries  # noqa: E402
from make_equipment import AXES, CLASSLINE, label_block, strip_comments  # noqa: E402

OUT = os.path.join(HERE, "..", "pda_game_facts.txt")
HAND = os.path.join(HERE, "armory_games.txt")
LOCK = os.path.join(HERE, "armory_games.lock")

WORDS = [g for g in GAMES if g != "pb"]
SCRIPT_EXT = (".zs", ".zsc", ".zc", ".dec", ".txt", "")
SCRIPT_NAMES = ("decorate", "zscript")

FIGURES = ("NAME", "AMMO", "AMMOART", "ART", "PER SHOT", "MAGAZINE", "FLAGS", "SLOT", "CARD")
ITEM_KEYS = ("NAME", "CAT", "ART", "ROW")
CATS = ("EQUIPMENT", "AMMO", "ARMOR", "KEYS", "POWERUPS")
FLAG_WORDS = ("MELEE", "EXPLOSIVE")
STEPS = ("HOLD", "FIRE", "ALT", "RELOAD")


def read_hand(path):
    """Rows of armory_games.txt: (game, class, kind, key, value, [labels], sourced, line). `sourced` is true when
    a "# source:" comment sits directly above the line."""
    rows, sourced = [], False
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.rstrip("\n")
        if not line.strip():
            sourced = False
            continue
        if line.lstrip().startswith("#"):
            sourced = sourced or line.lstrip().lower().startswith("# source:")
            continue
        f = line.split(";")
        if len(f) != 6:
            raise SystemExit("%s:%d: %d fields, want 6" % (os.path.basename(path), n, len(f)))
        rows.append((f[0].strip(), f[1].strip(), f[2].strip(), f[3].strip(), f[4].strip(), f[5].split(),
                     sourced, n))
        sourced = False
    return rows


def script_lumps(game):
    """(name, text) of every script lump the game loads, engine's first, in load order."""
    out = []
    for p in archives(game, engine=True):
        if p.suffix.lower() == ".wad":
            continue
        z = zipfile.ZipFile(p)
        for path, n in pk3_entries(z, filters_of(game)):
            base, ext = os.path.splitext(os.path.basename(path).lower())
            if ext not in SCRIPT_EXT or (ext == "" and base not in SCRIPT_NAMES):
                continue
            if "/sprites/" in "/" + path.lower() or "/graphics/" in "/" + path.lower():
                continue
            try:
                out.append((path, strip_comments(z.read(n).decode("latin-1"))))
            except Exception:
                continue
    return out


def class_bodies(game):
    """Lowercased class name -> body text; a later archive's definition replaces an earlier one, and within one
    archive the first wins (make_equipment.class_bodies)."""
    out = {}
    for path, src in script_lumps(game):
        heads = list(CLASSLINE.finditer(src))
        for i, h in enumerate(heads):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(src)
            out[h.group(1).lower()] = src[h.start():end]
    return out


def art_names(game):
    """Upper-cased sprite lump names and lower-cased full paths the game loads."""
    names, paths = set(), set()
    for p in archives(game):
        if p.suffix.lower() == ".wad":
            data = p.read_bytes()
            count, off = struct.unpack_from("<ii", data, 4)
            for i in range(count):
                _pos, _size, nm = struct.unpack_from("<ii8s", data, off + 16 * i)
                names.add(nm.rstrip(b"\0").decode("latin-1").upper())
            continue
        z = zipfile.ZipFile(p)
        for path, n in pk3_entries(z, filters_of(game)):
            paths.add(path.lower())
            names.add(os.path.splitext(os.path.basename(path))[0].upper())
            if os.path.basename(path).lower().split(".")[0] == "textures":
                for m in re.finditer(r'(?im)^\s*(?:sprite|graphic|texture)\s+"?([^",\s]+)"?\s*,',
                                     z.read(n).decode("latin-1")):
                    names.add(m.group(1).upper())
    return names, paths


def fingerprint(body, label):
    block = label_block(body, label)
    return hashlib.sha1(block.encode("utf-8")).hexdigest()[:12] if block else ""


def check_value(kind, key, value):
    """Problems with a line's KEY and VALUE, as text."""
    if kind == "figure":
        if key not in FIGURES:
            return ["figure %s" % key]
        if key in ("PER SHOT", "MAGAZINE") and value != "-" and not value.isdigit():
            return ["%s wants a number or -" % key]
        if key in ("SLOT", "CARD") and value != "-":
            return ["%s takes only -" % key]
        if key == "FLAGS":
            bad = [w for w in value.split() if w[:1] not in "+-" or w[1:] not in FLAG_WORDS]
            return ["flag %s" % w for w in bad] or ([] if value else ["FLAGS is empty"])
    elif kind == "note":
        if key not in AXES:
            return ["note group %s" % key]
    elif kind == "page":
        spec = [kv.split("=", 1) for kv in value.split(",") if kv]
        if not spec or any(len(kv) != 2 or kv[0] not in STEPS for kv in spec):
            return ["page value %s" % value]
    elif kind == "item":
        if key not in ITEM_KEYS:
            return ["item %s" % key]
        if key == "CAT" and value not in CATS:
            return ["category %s" % value]
        if key == "ROW" and value != "-":
            return ["ROW takes only -"]
    else:
        return ["kind %s" % kind]
    if not value:
        return ["empty value"]
    return []


def main():
    accept = "--accept" in sys.argv[1:]

    lock = {}
    if os.path.exists(LOCK):
        for line in open(LOCK, encoding="utf-8"):
            f = line.strip().split(";")
            if len(f) == 2:
                lock[f[0]] = f[1]

    rows = read_hand(HAND)
    games = sorted({r[0] for r in rows})
    errors = [("line %d: game %s" % (r[7], r[0])) for r in rows if r[0] not in WORDS]
    if errors:
        raise SystemExit("armory_games.txt:\n  " + "\n  ".join(errors))

    bodies = {g: class_bodies(g) for g in games}
    art = {g: art_names(g) for g in games if any(r[0] == g and r[3] in ("ART", "AMMOART") for r in rows)}

    figures, notes, pages, items = [], [], [], []
    seen = {}

    for game, cls, kind, key, value, labels, sourced, n in rows:
        body = bodies[game].get(cls.lower(), "")
        if not body:
            errors.append("line %d: %s declares no class %s" % (n, game, cls))
            continue

        errors += ["line %d: %s" % (n, b) for b in check_value(kind, key, value)]
        if not labels and not sourced:
            errors.append("line %d: no LABELS and no '# source:' comment above it" % n)

        need = list(labels)

        if key in ("ART", "AMMOART") and kind in ("figure", "item"):
            names, paths = art[game]
            if ("/" in value and value.lower() not in paths) or ("/" not in value and value.upper() not in names):
                errors.append("line %d: %s loads no art %s" % (n, game, value))

        if kind == "figure":
            figures.append((game, cls, key, value))
        elif kind == "note":
            notes.append((game, cls, key, value, ""))
        elif kind == "page":
            spec = dict(kv.split("=", 1) for kv in value.split(",") if "=" in kv)
            pages.append((game, cls, key, "") + tuple(spec.get(s, "") for s in STEPS) + ("",))
            need += [v for v in spec.values() if v and v != "-"]
        elif kind == "item":
            items.append((game, cls, key, value))

        for lab in need:
            h = fingerprint(body, lab)
            if not h:
                errors.append("line %d: %s has no state %s" % (n, cls, lab))
                continue
            seen["%s|%s|%s" % (game, cls, lab)] = h

    if errors:
        raise SystemExit("armory_games.txt:\n  " + "\n  ".join(errors))

    drift = sorted(k for k, h in seen.items() if k in lock and lock[k] != h)
    if drift and not accept:
        raise SystemExit("A game changed the code these armory_games.txt lines describe; re-check them, "
                         "then rerun with --accept:\n  " + "\n  ".join(drift))

    if accept or set(lock) != set(seen):
        with open(LOCK, "w", encoding="utf-8", newline="\n") as f:
            for k in sorted(seen):
                f.write("%s;%s\n" % (k, seen[k]))

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("# GENERATED by tools/make_game_facts.py from tools/armory_games.txt - DO NOT EDIT.\n")
        f.write("# Every row starts with its game (PDA_Presence.Game); CSH_GenLump.GameFacts keeps the running\n")
        f.write("# game's rows without that field, so each section reads as pda_equipment.txt's.\n")
        for name, head, rs in (("figures", "WEAPON;FIGURE;VALUE", figures),
                               ("notes", "WEAPON;AXIS;TEXT;WHEN", notes),
                               ("pages", "WEAPON;CAPTION;GATE;HOLD;FIRE;ALT;RELOAD;SUB", pages),
                               ("items", "CLASS;KEY;VALUE", items)):
            f.write("\n@%s\n# GAME;%s\n" % (name, head))
            for r in rs:
                f.write(";".join(r) + "\n")

    print("make_game_facts: %d figures, %d notes, %d pages, %d items over %s; %d states locked, %d accepted"
          % (len(figures), len(notes), len(pages), len(items), ", ".join(games) or "no game", len(seen),
             len(drift)))


if __name__ == "__main__":
    main()
