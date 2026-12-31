"""Generate pda_equipment.txt: PB equipment cards, ammo art, weapon modes, ARMORY notes and pages, upgrades.
Run: python tools/make_equipment.py [--accept] [project_brutality*.pk3 [ADDON ...]]
  (default: the newest staging pk3 under Mods/, then the newest pk3 of each folder in ADDON_GLOBS).

An ADDON is an archive that loads after PB and declares its own equipment cards, wheels, upgrades and pickups
through PB's classes (Project Brutality Extended). Its rows join PB's; CSH_Kit and CSH_Armory drop every row whose
class does not resolve, so they show only while it loads.

Facts PB's files never state come from tools/armory_hand.txt. Each line names the PB state labels it was
written against; tools/armory_hand.lock holds their hashes, and a run fails when one changed. Re-check the
listed lines against PB, then rerun with --accept to record the new hashes.
"""
import glob
import hashlib
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "pda_equipment.txt")
HAND = os.path.join(HERE, "armory_hand.txt")
LOCK = os.path.join(HERE, "armory_hand.lock")

# Every script lump is scanned; cards have lived in EquipmentMenu.zs and gearbox/pb/tokens.zs.
SCAN_EXT = (".zs", ".zsc", ".zc", ".dec", ".txt")

# `tags.push("...")`, per class block.
PUSH = re.compile(r'(\w+)\s*\.\s*push\s*\(\s*"([^"]*)"\s*\)', re.I)

# `class X : equipmentCard` through the next class header or EOF.
BLOCK = re.compile(
    r'(?is)\bclass\s+(\w+)\s*:\s*equipmentCard\b(.*?)(?=\bclass\s+\w+\s*:|\Z)')

# InfoFiller parameter and field spellings, both mapped to one column.
COLUMN = {
    "tags": "TAG",
    "tag": "TAG",
    "tokens": "TOKEN",
    "token": "TOKEN",
    "ownedtokens": "OWNED",
    "ownedtoken": "OWNED",
    "ammotypes": "AMMO",
    "ammotype": "AMMO",
    "img": "ICON",
    "icon": "ICON",
}

HEADER = "CLASS;TAG;TOKEN;OWNED;AMMO;ICON"

# Ammo art: PB_SetAmmoSprite's `case 'lowcal': s = "MBLK";` joined to each
# pool's PB_Ammo.ammotype. The pools' Spawn states carry no sprite (0 of 30).
AMMO_SECTION = "@ammoart"
AMMO_HEADER = "CLASS;SPRITE"

# Modes: PB_WeaponBase.WheelInfo names a container whose GetSpecials() allocates
# one PB_SpecialWheel_Mode per mode; a weapon with no wheel cycles toggles on its
# Weapon Special key and prints "Label: Value" strings. GATE is an inventory class,
# or TOKEN>PICKUP naming the pickup that grants it. AXIS is the card group.
MODE_SECTION = "@weaponmodes"
MODE_HEADER = "WEAPON;ALIAS;ICON;GATE;AXIS;GROUP"

NOTE_SECTION = "@notes"
NOTE_HEADER = "WEAPON;AXIS;TEXT;WHEN"
KEY_SECTION = "@keys"
KEY_HEADER = "WEAPON;ACTION;COMMAND;WHEN"

# Mod words CSH_Armory.WhenHolds accepts after `mod:` (PDA_Presence.Named).
MOD_WORDS = ("brutality", "arcade", "cards", "thermal")
CUSTOM = os.path.join(ROOT, "..")
PAGE_SECTION = "@pages"
PAGE_HEADER = "WEAPON;CAPTION;GATE;HOLD;FIRE;ALT;RELOAD;SUB"
FIGURE_SECTION = "@figures"
FIGURE_HEADER = "WEAPON;FIGURE;VALUE"

AXES = ("KEYS", "FIRE", "ALT", "AKIMBO", "PART", "RELOAD", "OTHER")

# `PB_SetUsableWheel(CountInv("DMRUpgraded") > 0)`: the whole wheel needs the item.
USABLEWHEEL = re.compile(r'(?i)PB_SetUsableWheel\s*\(\s*CountInv\s*\(\s*"(\w+)"')

# A printed mode string, "Ammo Type: Micro Missile": title-case label, then the value.
MODESTR = re.compile(r"^([A-Z][a-z]+(?:[ -][A-Z][a-z]+)*):\s*(.+)$")
LANGREF = re.compile(r'\$([A-Z][A-Z0-9_]+)')

# Powerups: the inventory effect each PB_Inventory pickup grants, directly or
# through a PowerupGiver. The effect carries no tag or art; the pickup does.
POWER_SECTION = "@powerups"
POWER_HEADER = "POWER;PICKUP"

CLASSDEF = re.compile(r'(?im)^[ \t]*(?:actor|class)\s+(\w+)\s*:\s*(\w+)')
POWERTYPE = re.compile(r'(?i)Powerup\.Type\s+"(\w+)"')

# `PB_WeaponBase.WheelInfo PB_PumpShotgunWheel`, inside a weapon's Default.
WHEELINFO = re.compile(r'(?i)PB_WeaponBase\.WheelInfo\s+"?(\w+)"?')

# Upgrades: PB_UpgradeItem pickups (8), parsed from the pickup body.
#   WEAPON  first granted class that is in the player's WeaponSlot roster.
#   TOKEN   first guard-tested class it also grants singly (source order decides,
#           e.g. PB_SGMagazine); grants with amount > 1 are pools and skipped.
#   TAG     second argument of A_SetWeaponTag.
#   SPRITE  `//$Sprite`, else the first Spawn frame with nonzero tics.
UPGRADE_SECTION = "@upgrades"
UPGRADE_HEADER = "WEAPON;UPGRADE;TOKEN;TAG;SPRITE"

UPGRADE_BLOCK = re.compile(
    r'(?is)(?:^|\n)\s*(?:class|actor)\s+(\w+)\s*:\s*PB_UpgradeItem\b'
    r'(.*?)(?=(?:\n\s*(?:class|actor)\s+\w+\s*:)|\Z)')

GRANTS = re.compile(r'(?i)A_(?:Give|Set)Inventory\s*\(\s*"(\w+)"\s*(?:,\s*(\d+))?')
GUARDS = re.compile(r'(?i)(?:FindInventory|CountInv)\s*\(\s*"(\w+)"')
SETTAG = re.compile(r'(?i)A_SetWeaponTag\s*\(\s*"\w+"\s*,\s*"([^"]+)"')
EDSPRITE = re.compile(r'(?i)//\s*\$Sprite\s+(\w+)')

# `SPRT A 10 ...` state line.
FRAMELINE = re.compile(r'(?im)^\s*([A-Z0-9_]{4})\s+([A-Z])\s+(-?\d+)')

# Actor or class header at line start. Used to slice files into class bodies.
ACTORHEAD = re.compile(r'(?im)^[ \t]*(?:actor|class)\s+(\w+)')

# One wheel face per allocation; PB reuses the local name across toggle branches.
ALLOC = re.compile(r'(?i)new\s*\(\s*"PB_SpecialWheel_Mode"\s*\)')
ALIAS = re.compile(r'(?i)\.\s*Alias\s*=\s*"([^"]*)"')
IMG = re.compile(r'(?i)\.\s*img\s*=\s*"([^"]*)"')
TOKTOGIVE = re.compile(r'(?i)\.\s*tokentogive\s*=\s*"(\w*)"')

# Alias suffixes of faces that mean a capability is off. Dropped only when the
# toggle has another face. PB's source gives no structural signal for these.
# PBX: $PBX_DeagleEdit_Single, $PBX_LaserOff, $PBX_nvgOffWW, $PB_SAW_GATHEROFF.
ABSENCE = ("_WHEEL_SINGLE", "_SUPPRESSOFF", "EDIT_SINGLE", "RIFLE_SINGLE", "_LASEROFF", "_NVGOFFWW", "_GATHEROFF")

# `if(requester.FindInventory("DragonBreathUpgrade"))`, the unlock gate; PBX
# writes `if(PBX_CheckInv("LA_Upgraded"))` (PBX_WeaponWheel.zs PBX_CheckInv).
GATE = re.compile(r'(?i)(?:FindInventory|PBX_CheckInv)\s*\(\s*"(\w+)"')

# A face that stands in for a locked one by its token, which no code reads:
# PBX's LA_Select_No, CB_Select_NO, EX_Select_No, SelectCSG_No, Saw_No_SSG.
PLACEHOLDER = re.compile(r'(?i)_no(?:_|$)')

# A face that changes the wheel's page ($PBX_CSSG_PAGE2_WW).
PAGEFACE = re.compile(r'(?i)_PAGE\d')

# A container named for one page of several (CSSGWeaponWheelPage1): its pages
# are the containers of the same stem, in page order.
PAGED = re.compile(r'(?i)^(\w+?Page)(\d+)$')

# Archives that load after PB and use its card, wheel and upgrade classes, as
# globs under E:/M.Doom; the newest file of each is read.
ADDON_GLOBS = ("Mods/Project Brutality Extended/pbx-*.pk3",)

# `case 'lowcal': s = "MBLK";`
CASE = re.compile(r"""case\s*['"](\w+)['"]\s*:\s*s\s*=\s*"(\w{1,4})"
                   """, re.I | re.X)

# Class header. The body is sliced to the next header so a class lacking
# ammotype cannot take its neighbor's (AmmoExplosive.zsc).
CLSHEAD = re.compile(r"(?i)\bclass\s+(\w+)\s*:\s*(\w+)")

# `PB_Ammo.ammotype 'lowcal'`
AMMOTYPE = re.compile(r"(?i)PB_Ammo\.ammotype\s+['\"]?(\w+)['\"]?")


def find_pk3():
    pats = [
        os.path.join(ROOT, "..", "..", "..", "Mods", "Project Brutality",
                     "*.pk3"),
        os.path.join(ROOT, "..", "..", "..", "Mods", "**", "*.pk3"),
    ]
    found = []
    for p in pats:
        found += glob.glob(p, recursive=True)

    staging = [f for f in found if "staging" in os.path.basename(f).lower()]
    pool = staging or found
    if not pool:
        return None
    return max(pool, key=os.path.getmtime)


def find_addons():
    """The newest archive of each ADDON_GLOBS pattern that has one."""
    tree = os.path.join(ROOT, "..", "..", "..")
    out = []
    for pat in ADDON_GLOBS:
        found = glob.glob(os.path.join(tree, pat))
        if found:
            out.append(max(found, key=os.path.getmtime))
    return out


class Stack:
    """PB's archive and the add-ons after it, read as one ZipFile: namelist() and read(). Each name carries
    "@N/" for its archive's position, so two archives' same paths stay apart and basename and suffix tests still
    hold. An add-on lists only the scripts its root ZSCRIPT and DECORATE lumps include, besides its other lumps:
    Project Brutality Extended ships files nothing includes, and Spas12_Old.zs declares a second PBX_SPAS12."""

    def __init__(self, pb, addons=()):
        import weapon_states
        import games
        from pathlib import Path

        self.paths = [pb] + list(addons)
        self.zips = [zipfile.ZipFile(p) for p in self.paths]
        self.names = []
        for i, z in enumerate(self.zips):
            names = [n for n in z.namelist() if not n.endswith("/")]
            if i:
                kept = self._compiled(weapon_states, Path(self.paths[i]), games.DOOM2_FILTERS)
                names = [n for n in names if not n.lower().endswith(SCAN_EXT) or n.lower() in kept
                         or os.path.basename(n).lower().split(".")[0] in ("language", "keyconf", "cvarinfo")]
            self.names += ["@%d/%s" % (i, n) for n in names]

    @staticmethod
    def _compiled(ws, path, filters):
        """Lowercased names of the scripts an archive's root ZSCRIPT and DECORATE lumps reach by #include."""
        lumps = ws.archive_files(path, filters)
        files = {k: v for k, v in lumps.items() if not k.startswith("#")}
        roots = lumps.get("#roots", [])
        seen = set()

        def visit(key, rel):
            key = key.lower().replace("\\", "/")
            if key not in files and rel:
                key = os.path.normpath(os.path.join(rel, key)).replace("\\", "/").lower()
            if key in seen or key not in files:
                return
            seen.add(key)
            for m in ws.INCLUDE.finditer(strip_comments(files[key]().decode("latin-1"))):
                visit(m.group(1) or m.group(2), os.path.dirname(key))

        for label, short, reader in roots:
            if short in ("zscript", "decorate"):
                seen.add(label.split(":", 1)[1])
                for m in ws.INCLUDE.finditer(strip_comments(reader().decode("latin-1"))):
                    visit(m.group(1) or m.group(2), "")
        return seen

    def namelist(self):
        return self.names

    def read(self, name):
        i, n = name[1:].split("/", 1)
        return self.zips[int(i)].read(n)

    @staticmethod
    def addon(name):
        """True for a name an add-on holds."""
        return not name.startswith("@0/")

    def label(self):
        return " + ".join(os.path.basename(p) for p in self.paths)


def cards_from(z):
    """Every equipmentCard subclass in the archive, as column dicts."""
    out = []

    for name in z.namelist():
        if not name.lower().endswith(SCAN_EXT):
            continue
        try:
            src = z.read(name).decode("latin-1")
        except Exception:
            continue
        if "equipmentCard" not in src:
            continue

        for m in BLOCK.finditer(src):
            cls, body = m.group(1), m.group(2)

            if "InfoFiller" not in body:
                continue

            row = {"CLASS": cls}
            for arr, val in PUSH.findall(body):
                col = COLUMN.get(arr.lower())
                if col and col not in row:
                    row[col] = val

            if row.get("AMMO") and row.get("TAG"):
                row.setdefault("TOKEN", "")
                row.setdefault("OWNED", "")
                row.setdefault("ICON", "")
                out.append((name, row))

    return out


def ammo_art(z):
    """pool class -> sprite base, by joining the switch to the properties."""

    sprite_of = {}      # ammotype -> sprite base
    type_of = {}        # class -> ammotype

    for name in z.namelist():
        if not name.lower().endswith(SCAN_EXT):
            continue
        try:
            src = strip_comments(z.read(name).decode("latin-1"))
        except Exception:
            continue

        for at, spr in CASE.findall(src):
            sprite_of.setdefault(at.lower(), spr.upper())

        heads = list(CLSHEAD.finditer(src))

        for i, h in enumerate(heads):
            start = h.end()
            end = heads[i + 1].start() if i + 1 < len(heads) else len(src)

            at = AMMOTYPE.search(src, start, end)
            if at:
                type_of.setdefault(h.group(1), at.group(1).lower())

    rows = []

    for cls, at in sorted(type_of.items()):
        spr = sprite_of.get(at)
        if spr:
            rows.append((cls, spr))

    return rows, len(sprite_of), len(type_of)


# PBX's wheels call the helpers of its mixin PBX_GenericSpecialWheel (Zscript/Weapons/BaseWeapon/PBX_WeaponWheel.zs)
# where PB allocates faces itself. pbx_faces rewrites each call as the faces it pushes, one allocation each, so
# _mode_rows reads them as it reads PB's.
PBX_DIR = "graphics/WeaponWheel/"                                   # IMAGE_DIRECTORY
PBX_SCOPE = [("$PBX_GoScope", PBX_DIR + "ScopeMode.png", "PBX_Toggle_Scope")]
PBX_NVG = [("$PBX_nvgOnWW", "GRAPHICS/HiResPickups/Powerups/VISR1.png", "PBX_Toggle_NVG"),
           ("$PBX_nvgOffWW", "GRAPHICS/HiResPickups/Powerups/VISR1.png", "PBX_Toggle_NVG")]

# A call whose first argument is the face array: `PBX_AddWheel(spw, ...)`.
SPWCALL = re.compile(r"\b(\w+)\s*\(\s*spw\b")
LITERAL = re.compile(r'"([^"]*)"')


def pbx_laser(folder):
    """PBX_LaserWheel's two faces, by the laser's state: on offers off, off offers on."""
    return [("$PBX_LaserON", PBX_DIR + folder + "/LaserOn.png", "PBX_Toggle_Laser"),
            ("$PBX_LaserOff", PBX_DIR + folder + "/LaserOff.png", "PBX_Toggle_Laser")]


def call_args(body, open_paren):
    """(arguments split at top-level commas, index past the call's `;`) of the call opened at `open_paren`."""
    args, depth, cur, i = [], 0, [], open_paren + 1
    while i < len(body):
        c = body[i]
        if c == '"':
            j = body.find('"', i + 1)
            j = len(body) - 1 if j < 0 else j
            cur.append(body[i:j + 1])
            i = j + 1
            continue
        if c in "([":
            depth += 1
        elif c in ")]":
            if depth == 0:
                args.append("".join(cur).strip())
                end = body.find(";", i)
                return args, (len(body) if end < 0 else end + 1)
            depth -= 1
        elif c == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    return args, len(body)


def helper_faces(name, args):
    """The faces a PBX wheel helper pushes as (alias, img, token); None for a call that pushes none we read.
    A call naming img:, alias: and token: by literals is PBX_AddWheel's shape (CSSG's AddUpgradeSlot passes them
    through to it); PBX_AddWheel prefixes IMAGE_DIRECTORY and appends .png."""
    low = name.lower()
    lits = [LITERAL.search(a) for a in args[1:] if not re.match(r"\w+\s*:", a)]
    folder = next((m.group(1) for m in lits if m), "")
    if low == "pbx_laserwheel":
        return pbx_laser(folder)
    if low == "pbx_scopewheel":
        return list(PBX_SCOPE)
    if low == "pbx_nvgwheel":
        return list(PBX_NVG)
    if low == "pbx_genericwheel":
        return pbx_laser(folder) + PBX_SCOPE + PBX_NVG
    named = {}
    for a in args[1:]:
        m = re.match(r"(\w+)\s*:(.*)$", a, re.S)
        if m:
            lit = LITERAL.search(m.group(2))
            if lit:
                named[m.group(1).lower()] = lit.group(1)
    if {"img", "alias", "token"} <= set(named):
        alias = named["alias"]
        # NormalRifleWheel names "PB_WHEEL_FULL" without the $ that makes it a LANGUAGE key.
        if not alias.startswith("$") and alias.upper() in LANGTEXT:
            alias = "$" + alias
        return [(alias, PBX_DIR + named["img"] + ".png", named["token"])]
    return None


def pbx_faces(body):
    """`body` with every PBX wheel helper call rewritten as its faces' allocations, in braces, so a braceless
    `if(...)` or `else` above the call still holds all of them."""
    out, last = [], 0
    for m in SPWCALL.finditer(body):
        if m.start() < last:
            continue
        args, end = call_args(body, body.index("(", m.start()))
        faces = helper_faces(m.group(1), args)
        if faces is None:
            continue
        out.append(body[last:m.start()])
        out.append("{ " + " ".join('new("PB_SpecialWheel_Mode"); f.Alias = "%s"; f.img = "%s"; f.tokentogive = "%s";'
                                   % f for f in faces) + " }")
        last = end
    out.append(body[last:])
    return "".join(out)


def _mode_rows(body):
    """Modes of one container as (alias, icon, gate), split per allocation (53 faces)."""
    rows = []

    gates = {m.start(): m for m in GATE.finditer(body)}

    regions = []         # (start, end, gate, is_else)

    for _pos, g in sorted(gates.items()):
        # The gate's own block: the brace right after the condition. A braceless
        # `if(...) return 3;` gates nothing here (PB_MinigunWheel.GetSPCount).
        head = re.match(r"\s*\)*\s*\{", body[g.end():])
        if not head:
            continue
        open_brace = g.end() + head.end() - 1

        d, j = 0, open_brace
        while j < len(body):
            if body[j] == "{":
                d += 1
            elif body[j] == "}":
                d -= 1
                if d == 0:
                    break
            j += 1

        regions.append((open_brace, j, g.group(1), False))

        tail = body[j:j + 40]
        em = re.search(r'(?is)^\s*\}?\s*else\s*\{', tail)
        if em:
            eo = j + em.end() - 1
            d2, k = 0, eo
            while k < len(body):
                if body[k] == "{":
                    d2 += 1
                elif body[k] == "}":
                    d2 -= 1
                    if d2 == 0:
                        break
                k += 1
            regions.append((eo, k, g.group(1), True))

    def region_of(pos):
        for a, b, gate, is_else in regions:
            if a < pos < b:
                return gate, is_else
        return "", False

    # A gate is an unlock when its else-branch holds a placeholder: the NOTAVAILABLE alias, or PBX's
    # token that gives nothing.
    unlock = set()

    for a, b, gate, is_else in regions:
        if not is_else:
            continue
        chunk = body[a:b]
        if "NOTAVAILABLE" in chunk.upper() or any(PLACEHOLDER.search(k) for k in TOKTOGIVE.findall(chunk)):
            unlock.add(gate)

    starts = [m.start() for m in ALLOC.finditer(body)]

    for i, at in enumerate(starts):
        chunk = body[at:starts[i + 1] if i + 1 < len(starts) else len(body)]

        al = ALIAS.search(chunk)
        if not al:
            continue

        alias = al.group(1)

        # Locked-mode placeholder; the reader draws the real mode as locked. A page face is navigation.
        if "NOTAVAILABLE" in alias.upper() or PAGEFACE.search(alias):
            continue

        # Last img is the unsuppressed icon.
        imgs = IMG.findall(chunk)
        tk = TOKTOGIVE.search(chunk)

        if tk and PLACEHOLDER.search(tk.group(1)):
            continue

        gate, is_else = region_of(at)

        # Gate kept only on the unlocked branch of an unlock.
        if gate and (is_else or gate not in unlock):
            gate = ""

        rows.append((alias, imgs[-1] if imgs else "", gate,
                     tk.group(1) if tk else ""))

    # Faces sharing a tokentogive form one toggle; drop ABSENCE faces from
    # toggles that have another face.
    faces = {}

    for r in rows:
        faces.setdefault(r[3], []).append(r)

    kept = [r[:3] for r in rows
            if not (r[3] and len(faces[r[3]]) > 1
                    and r[0].upper().endswith(ABSENCE))]

    # One row per mode where both branches of an unlock offer it (PBX's ExcavatorWheel draws Drop and Drill
    # with other icons once upgraded): the first face's place, ungated if either branch is.
    out, at = [], {}
    for alias, icon, gate in kept:
        if alias in at:
            i = at[alias]
            if not gate:
                out[i] = (alias, out[i][1], "")
            continue
        at[alias] = len(out)
        out.append((alias, icon, gate))
    return out


def weapon_modes(z):
    """weapon class -> [(alias, icon, gate), ...] in wheel order."""

    wheel_of = {}
    modes_of = {}

    for name in z.namelist():
        if not name.lower().endswith(SCAN_EXT):
            continue
        try:
            src = strip_comments(z.read(name).decode("latin-1"))
        except Exception:
            continue

        heads = list(ACTORHEAD.finditer(src))

        for i, h in enumerate(heads):
            start = h.end()
            end = heads[i + 1].start() if i + 1 < len(heads) else len(src)
            body = src[start:end]

            w = WHEELINFO.search(body)
            if w:
                wheel_of[h.group(1)] = w.group(1)

            if "GetSpecials" not in body:
                continue

            rows = _mode_rows(pbx_faces(body))
            if rows:
                modes_of[h.group(1)] = rows

    out = []

    for weap in sorted(wheel_of):
        for alias, icon, gate in [r for c in pages_of(wheel_of[weap], modes_of) for r in modes_of[c]]:
            out.append((weap, alias, icon, gate))

    return out, len(wheel_of), len(modes_of)


def pages_of(container, modes_of):
    """The containers whose faces a weapon's wheel shows: its own, or every page of a paged one
    (PBX's CSSGWeaponWheelPage1 and its Page2 shells, reached by a page face), in page order."""
    m = PAGED.match(container)
    if not m:
        return [container] if container in modes_of else []
    stem = m.group(1).lower()
    pages = [(int(p.group(2)), c) for c in modes_of for p in [PAGED.match(c)] if p and p.group(1).lower() == stem]
    return [c for _n, c in sorted(pages)]


def strip_comments(src):
    """Source with // and /* */ comments blanked; string literals kept. PB comments out wheel faces
    (PB_RocketLauncherWheel's scope and multi-rocket entries)."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1])
            i = j + 1
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def language(z):
    """LANGUAGE key -> text with color escapes removed. PB's language.enu, then an add-on's LANGUAGE lumps
    (PBX: LANGUAGE, Language.Weapons, ...), their English sections only; PB's keys keep PB's text."""
    out = {}
    for n in z.namelist():
        base = os.path.basename(n).lower()
        if base != "language.enu" and not (z.addon(n) and base.split(".")[0] == "language"):
            continue
        english = True
        for line in z.read(n).decode("utf-8", "replace").splitlines():
            head = re.match(r"\s*\[([^\]]*)\]", line)
            if head and z.addon(n):
                english = bool(re.search(r"(?i)\b(enu|en|default)\b", head.group(1)))
                continue
            m = re.match(r'\s*([A-Za-z0-9_]+)\s*=\s*"(.*)";', line)
            if m and english:
                text = re.sub(r"\\c(\[[^\]]*\]|.)", "", m.group(2))
                if z.addon(n):
                    out.setdefault(m.group(1).upper(), text)
                else:
                    out[m.group(1).upper()] = text
    return out


def class_bodies(z):
    """Lowercased class name -> body text with comments stripped, first definition wins."""
    out = {}
    for name in z.namelist():
        if not name.lower().endswith(SCAN_EXT):
            continue
        try:
            src = strip_comments(z.read(name).decode("latin-1"))
        except Exception:
            continue
        heads = list(CLASSLINE.finditer(src))
        for i, h in enumerate(heads):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(src)
            out.setdefault(h.group(1).lower(), src[h.start():end])
    return out


# A whole header line, so ZScript's `Actor proj = Spawn(...)` starts no class.
CLASSLINE = re.compile(r"(?im)^[ \t]*(?:actor|class)[ \t]+(\w+)(?:[ \t]*:[ \t]*\w+)?"
                       r"(?:[ \t]+replaces[ \t]+\w+)?(?:[ \t]+\d+)?[ \t]*(?:native|abstract)?[ \t]*\{?[ \t]*\r?$")

STATELABEL = re.compile(r"(?im)^[ \t]*([A-Za-z_][\w.]*)[ \t]*:[ \t]*\r?$")


def label_block(body, label):
    """Source of one state label up to the next label that has a body, whitespace-normalized
    (`AltFire:` straight above `AltFireInferno:` shares its body); "" if absent."""
    heads = list(STATELABEL.finditer(body))
    for i, h in enumerate(heads):
        if h.group(1).lower() != label.lower():
            continue
        for j in range(i + 1, len(heads) + 1):
            end = heads[j].start() if j < len(heads) else len(body)
            text = " ".join(body[heads[j - 1].end():end].split())
            if text:
                return text
        return ""
    return ""


def fingerprint(body, label):
    block = label_block(body, label)
    return hashlib.sha1(block.encode("utf-8")).hexdigest()[:12] if block else ""


def axis_of(alias, lang):
    """Card group of a wheel face, from its LANGUAGE key and text."""
    key = alias[1:].upper() if alias.startswith("$") else ""
    text = lang.get(key, alias)
    if "_AKIMBO" in key:
        return "AKIMBO"
    # PBX's laser, scope and night-vision faces (PBX_WeaponWheel.zs) are attachments, like PB's suppressor.
    if "SUPPRESS" in key or re.search(r"_(LASERON|LASEROFF|GOSCOPE|NVGONWW|NVGOFFWW)$", key):
        return "PART"
    if text.lower().startswith("secondary"):
        return "ALT"
    return "FIRE"


def weapon_toggles(bodies, lang, roster, wheeled):
    """Modes of weapons with no wheel: the "Label: Value" strings their code prints, and akimbo
    where the class names a NOAKIMBO string. Rows are (weapon, alias, icon, gate, axis, group)."""
    rows = []
    keypos = {k: i for i, k in enumerate(lang)}
    for low, weap in sorted(roster.items()):
        body = bodies.get(low, "")
        if not body:
            continue

        refs = []
        for k in LANGREF.findall(body):
            if k not in refs:
                refs.append(k)

        if low not in wheeled:
            groups = {}
            order = []
            # LANGUAGE order lists a weapon's default value first (Rail before Laser).
            for k in sorted(refs, key=lambda k: keypos.get(k, len(keypos))):
                m = MODESTR.match(lang.get(k, ""))
                if not m:
                    continue
                label, value = m.group(1), m.group(2).strip()
                if label not in groups:
                    groups[label] = []
                    order.append(label)
                if value not in groups[label]:
                    groups[label].append(value)

            for label in order:
                values = groups[label]
                if set(v.lower() for v in values) <= {"enabled", "disabled"}:
                    axis = "PART" if label == "Suppressor" else "OTHER"
                    rows.append((weap, label, "", "", axis, ""))
                    continue
                axis = "ALT" if label.startswith("Secondary") else "FIRE"
                group = "" if label in ("Firemode", "Secondary Firemode") else label
                for v in values:
                    rows.append((weap, v, "", "", axis, group))

        if any(k.endswith("_NOAKIMBO") for k in refs):
            rows.append((weap, "Akimbo", "", "", "AKIMBO", ""))
    return rows


def read_hand(path):
    """Rows of tools/armory_hand.txt: (weapon, kind, key, value, [labels], when, line)."""
    rows = []
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        f = line.split(";")
        if len(f) not in (5, 6):
            raise SystemExit("%s:%d: %d fields, want 5 or 6" % (os.path.basename(path), n, len(f)))
        when = f[5].strip() if len(f) == 6 else ""
        rows.append((f[0].strip(), f[1].strip(), f[2].strip(), f[3].strip(), f[4].split(), when, n))
    return rows


def known_names(z):
    """Console commands and cvars a hand line may name: PB's KEYCONF and CVARINFO, and every
    keyconf and cvarinfo under Addons/CUSTOM, so a rename in another mod fails this run."""
    cmds, cvars = set(), set()

    def take(text):
        for m in re.finditer(r'(?im)^\s*(?:alias|addmenukey\s+"[^"]*")\s+"?([+\w]+)', text):
            cmds.add(m.group(1).lower())
        for m in re.finditer(r'(?im)^\s*(?:(?:server|user|nosave|noarchive|cheat|latch)\s+)*'
                             r'(?:bool|int|float|string|color)\s+(\w+)', text):
            cvars.add(m.group(1).lower())

    for n in z.namelist():
        if os.path.basename(n).lower().split(".")[0] in ("keyconf", "cvarinfo"):
            take(z.read(n).decode("latin-1"))
    for path in glob.glob(os.path.join(CUSTOM, "*", "*.txt")):
        if os.path.basename(path).lower().split(".")[0] in ("keyconf", "cvarinfo"):
            take(open(path, encoding="latin-1").read())
    return cmds, cvars


def check_when(when, cvars):
    """Problems with a WHEN list, as text; empty when it is well formed."""
    bad = []
    for term in filter(None, when.split(",")):
        kind, _, arg = term.partition(":")
        if kind == "mod" and arg not in MOD_WORDS:
            bad.append("mod word %s" % arg)
        elif kind in ("on", "off") and arg.lower() not in cvars:
            bad.append("no cvar %s" % arg)
        elif kind not in ("gate", "mod", "on", "off", "mode") or not arg:
            bad.append("term %s" % term)
    return bad


def weapon_roster(z):
    """Player WeaponSlot classes, lowercased name -> PB spelling."""
    out = {}

    for n in z.namelist():
        mine = n.lower().endswith(("zsplayer.zsc", "zsplayer.zs"))
        if not (mine or (z.addon(n) and n.lower().endswith(SCAN_EXT))):
            continue

        t = z.read(n).decode("latin-1")
        if not mine:
            t = strip_comments(t)

        for m in re.finditer(r"Player\.WeaponSlot\s+\d+\s*,([^;]*);", t, re.I):
            for w in re.findall(r'"([^"]+)"', m.group(1)):
                out[w.lower()] = w

    return out


def spawn_sprite(body):
    """First Spawn frame with nonzero tics, as SPRTA0; skips TNT1."""
    i = re.search(r"(?im)^\s*Spawn\s*:", body)
    if not i:
        return ""

    for m in FRAMELINE.finditer(body, i.end()):
        spr, frame, tics = m.group(1), m.group(2), int(m.group(3))

        if spr.upper() == "TNT1" or tics == 0:
            continue

        return "%s%s0" % (spr.upper(), frame.upper())

    return ""


def weapon_upgrades(z):
    """Return (rows, skipped) for every PB_UpgradeItem; skipped entries carry a reason."""
    roster = weapon_roster(z)
    rows, skipped = [], []

    for n in z.namelist():
        if not n.lower().endswith(SCAN_EXT):
            continue

        try:
            t = z.read(n).decode("latin-1")
        except Exception:
            continue

        if "PB_UpgradeItem" not in t:
            continue

        for m in UPGRADE_BLOCK.finditer(t):
            cls, body = m.group(1), m.group(2)

            granted = GRANTS.findall(body)

            # Case-folded: PB spells PB_AutoShotgun and PB_Autoshotgun.
            weapon = next((roster[g.lower()] for g, _n in granted
                           if g.lower() in roster), "")

            if not weapon:
                skipped.append((cls, "grants no weapon in the slot roster"))
                continue

            flags = {g.lower() for g, n in granted
                     if not (n and int(n) > 1)}

            token = ""

            for g in GUARDS.findall(body):
                if g.lower() not in flags: continue
                if g.lower() == weapon.lower(): continue
                if g.lower() in roster: continue

                token = g
                break

            # A pickup that grants the weapon and no token is the weapon's own pickup (PB_ChainsawPickup).
            if not token:
                skipped.append((cls, "grants %s itself" % weapon))
                continue

            tag = SETTAG.search(body)
            spr = EDSPRITE.search(body)

            rows.append((weapon, cls, token,
                         tag.group(1) if tag else "",
                         spr.group(1).upper() if spr else spawn_sprite(body)))

    got, why = token_upgrades(z, roster)
    rows += got
    skipped += why

    rows.sort()

    return rows, skipped


# PBX_UpgradeBase (PBX Zscript/Weapons/PBX_Weapons_Upgrades.zs): `PBX_UpgradeBase.upgradetoken 'ExplosiveUpgrade'`,
# set on pickup by CSSGUpgradeBase's Pickup state.
UPTOKEN = re.compile(r"(?i)PBX_UpgradeBase\.upgradetoken\s+['\"](\w+)['\"]")
ALTICON = re.compile(r'(?i)Inventory\.AltHUDIcon\s+"(\w+)"')


def token_upgrades(z, roster):
    """(rows, skipped) for the add-on upgrades that name their token in a property, below PB_UpgradeItem."""
    bodies = class_bodies(z)
    parent = {}
    for name in z.namelist():
        if z.addon(name) and name.lower().endswith(SCAN_EXT):
            for h in CLASSDEF.finditer(strip_comments(z.read(name).decode("latin-1"))):
                parent.setdefault(h.group(1).lower(), h.group(2).lower())

    rows, skipped = [], []
    for low, body in sorted(bodies.items()):
        tok = UPTOKEN.search(body)
        chain, p = [low], parent.get(low)
        while p and p not in chain:
            chain.append(p)
            p = parent.get(p)
        if not tok or "pb_upgradeitem" not in chain or re.search(r"(?i)\babstract\b", body.split("{", 1)[0]):
            continue
        head = CLASSLINE.match(body)
        cls = head.group(1) if head else low
        tests = [g for c in chain for g in GUARDS.findall(bodies.get(c, ""))
                 + [g for g, _n in GRANTS.findall(bodies.get(c, ""))]]
        weapon = next((roster[g.lower()] for g in tests if g.lower() in roster), "")
        if not weapon:
            skipped.append((cls, "names no weapon in the slot roster"))
            continue
        art = ALTICON.search(body)
        rows.append((weapon, cls, tok.group(1), "", art.group(1).upper() if art else spawn_sprite(body)))
    return rows, skipped


def powerups(z):
    """(effect class, pickup class) for every PB_Inventory pickup that grants an effect."""
    parent, body_of = {}, {}

    for name in z.namelist():
        if not name.lower().endswith(SCAN_EXT):
            continue

        src = z.read(name).decode("latin-1")
        heads = list(CLASSDEF.finditer(src))

        for i, h in enumerate(heads):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(src)
            parent[h.group(1)] = h.group(2)
            body_of[h.group(1)] = src[h.end():end]

    rows = []

    for cls in sorted(c for c, p in parent.items() if p == "PB_Inventory"):
        for granted, _n in GRANTS.findall(body_of[cls]):
            held = POWERTYPE.search(body_of.get(granted, ""))

            if held:
                rows.append((held.group(1), cls))
            elif parent.get(granted, "").startswith("Power"):
                rows.append((granted, cls))

    return rows


def hand_facts(z, modes, roster, accept):
    """Apply tools/armory_hand.txt to the mode rows; return (notes, pages, figures). Fails on drift."""
    bodies = class_bodies(z)
    lock = {}
    if os.path.exists(LOCK):
        for line in open(LOCK, encoding="utf-8"):
            f = line.strip().split(";")
            if len(f) == 2:
                lock[f[0]] = f[1]

    notes, pages, figures, keys = [], [], [], []
    cmds, cvars = known_names(z)
    seen = {}
    errors = []

    def name_of(alias):
        return LANGTEXT.get(alias[1:].upper(), alias) if alias.startswith("$") else alias

    for weap, kind, key, value, labels, when, n in read_hand(HAND):
        w = roster.get(weap.lower())
        body = bodies.get(weap.lower(), "")
        if not w or not body:
            errors.append("line %d: %s is not a slotted PB weapon" % (n, weap))
            continue

        need = list(labels)

        errors += ["line %d: %s" % (n, b) for b in check_when(when, cvars)]
        for term in filter(None, when.split(",")):
            if term.startswith("mode:") and not any(
                    r[0].lower() == w.lower() and name_of(r[1]).lower() == term[5:].lower() for r in modes):
                errors.append("line %d: %s has no mode %s to sit under" % (n, w, term[5:]))
        if when and kind not in ("note", "key"):
            errors.append("line %d: only note and key lines take a WHEN" % n)

        if kind == "note":
            if key not in AXES:
                errors.append("line %d: note axis %s" % (n, key))
            notes.append((w, key, value, when))
        elif kind == "key":
            if value.lower() not in cmds:
                errors.append("line %d: no console command %s in a keyconf" % (n, value))
            keys.append((w, key, value, when))
        elif kind in ("gate", "axis"):
            hit = [i for i, r in enumerate(modes)
                   if r[0].lower() == w.lower() and name_of(r[1]).lower() == key.lower()]
            if not hit:
                errors.append("line %d: %s has no mode %s" % (n, w, key))
            for i in hit:
                r = list(modes[i])
                if kind == "gate":
                    r[3] = value
                else:
                    r[4] = value
                modes[i] = tuple(r)
        elif kind == "page":
            spec = dict(kv.split("=", 1) for kv in value.split(",") if "=" in kv)
            row = [w, key, spec.get("GATE", "")]
            for step in ("HOLD", "FIRE", "ALT", "RELOAD"):
                lab = spec.get(step, "")
                row.append(lab)
                if lab and lab != "-":
                    need.append(lab)
            row.append(spec.get("SUB", ""))
            pages.append(tuple(row))
        elif kind == "first":
            hit = [i for i, r in enumerate(modes)
                   if r[0].lower() == w.lower() and name_of(r[1]).lower() == key.lower()]
            if not hit:
                errors.append("line %d: %s has no mode %s" % (n, w, key))
            else:
                row = modes[hit[0]]
                same = [i for i, r in enumerate(modes)
                        if r[0].lower() == w.lower() and r[4] == row[4] and r[5] == row[5]]
                del modes[hit[0]]
                modes.insert(same[0], row)
        elif kind == "figure":
            figures.append((w, key, value))
        else:
            errors.append("line %d: kind %s" % (n, kind))

        for lab in need:
            h = fingerprint(body, lab)
            if not h:
                errors.append("line %d: %s has no state %s" % (n, w, lab))
                continue
            seen["%s|%s" % (w, lab)] = h

    if errors:
        raise SystemExit("armory_hand.txt:\n  " + "\n  ".join(errors))

    drift = sorted(k for k, h in seen.items() if k in lock and lock[k] != h)

    if drift and not accept:
        raise SystemExit("PB changed the code these armory_hand.txt lines describe; re-check them, "
                         "then rerun with --accept:\n  " + "\n  ".join(drift))

    if accept or set(lock) != set(seen):
        with open(LOCK, "w", encoding="utf-8", newline="\n") as f:
            for k in sorted(seen):
                f.write("%s;%s\n" % (k, seen[k]))

    return notes, pages, figures, keys, len(seen), len(drift)


LANGTEXT = {}


def main():
    args = [a for a in sys.argv[1:] if a != "--accept"]
    accept = "--accept" in sys.argv[1:]
    pk3 = args[0] if args else find_pk3()

    if not pk3 or not os.path.exists(pk3):
        raise SystemExit("no Project Brutality pk3 found - pass one as argv[1]")

    addons = args[1:] if args else find_addons()
    for a in addons:
        if not os.path.exists(a):
            raise SystemExit("no add-on archive %s" % a)

    z = Stack(pk3, addons)
    found = cards_from(z)

    if not found:
        raise SystemExit(
            "found no equipmentCard subclasses in %s - the declaration shape "
            "changed, and a silently empty roster is worse than this error"
            % z.label())

    rows = []
    seen = set()

    for _src, row in found:
        if row["CLASS"] in seen:
            continue
        seen.add(row["CLASS"])
        rows.append(row)

    rows.sort(key=lambda r: r["CLASS"])

    LANGTEXT.update(language(z))

    art, ncases, ntypes = ammo_art(z)

    modes, nweap, nwheel = weapon_modes(z)

    roster = weapon_roster(z)
    bodies = class_bodies(z)

    wheeled = {w.lower() for w, _a, _i, _g in modes}
    whole = {}
    for w in wheeled:
        m = USABLEWHEEL.search(bodies.get(w, ""))
        if m:
            whole[w] = m.group(1)

    modes = [(w, a, i, g or whole.get(w.lower(), ""), axis_of(a, LANGTEXT), "")
             for w, a, i, g in modes]

    akimbo = {r[0].lower() for r in modes if r[4] == "AKIMBO"}
    toggles = [r for r in weapon_toggles(bodies, LANGTEXT, roster, wheeled)
               if not (r[4] == "AKIMBO" and r[0].lower() in akimbo)]
    modes += toggles

    notes, pages, figures, keys, nlocked, ndrift = hand_facts(z, modes, roster, accept)

    upgrades, upskipped = weapon_upgrades(z)

    if not upgrades:
        raise SystemExit(
            "parsed no upgrades - PB ships eight PB_UpgradeItem subclasses, "
            "so an empty table means the declaration shape changed")

    powers = powerups(z)

    if not powers:
        raise SystemExit(
            "parsed no powerups - PB_Inventory or its A_GiveInventory calls "
            "changed shape")

    if not modes:
        raise SystemExit(
            "parsed no weapon modes - PB_WeaponBase.WheelInfo or "
            "GetSpecials changed shape")

    if not art:
        raise SystemExit(
            "parsed no ammo art - PB_SetAmmoSprite's switch or the "
            "PB_Ammo.ammotype property changed shape")

    cols = HEADER.split(";")

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("# GENERATED by tools/make_equipment.py - DO NOT EDIT.\n")
        f.write("#\n")
        f.write("# PB's equipment roster, read out of its equipmentCard\n")
        f.write("# declarations. Every field is a NAME PB uses, not PB code,\n")
        f.write("# so CSH_Kit resolves each one at runtime and drops the row\n")
        f.write("# if it does not resolve - which is what makes PB optional.\n")
        f.write("#\n")
        f.write("# Source: %s\n" % z.label())
        f.write("#\n")
        f.write("# %s\n" % HEADER)

        for r in rows:
            f.write(";".join(r.get(c, "") for c in cols) + "\n")

        f.write("\n")
        f.write("# The ammo pools' own floor art, which PB assigns at RUNTIME\n")
        f.write("# from PB_SetAmmoSprite rather than in a Spawn state - so a\n")
        f.write("# walk of state chains finds nothing and this join is the\n")
        f.write("# only way to it. SPRITE is a four-character base; the frame\n")
        f.write("# a reader wants is <SPRITE>A0.\n")
        f.write("%s\n" % AMMO_SECTION)
        f.write("# %s\n" % AMMO_HEADER)

        for cls, spr in art:
            f.write("%s;%s\n" % (cls, spr))

        f.write("\n")
        f.write("# Modes per weapon: wheel faces in wheel order, then the toggles\n")
        f.write("# a wheelless weapon's Weapon Special key cycles. GATE is an\n")
        f.write("# inventory class the mode needs (TOKEN>PICKUP names the pickup\n")
        f.write("# that grants it); AXIS the card group; GROUP PB's name for a toggle.\n")
        f.write("%s\n" % MODE_SECTION)
        f.write("# %s\n" % MODE_HEADER)

        for row in modes:
            f.write(";".join(row) + "\n")

        f.write("\n")
        f.write("# Card lines from tools/armory_hand.txt, under the group AXIS,\n")
        f.write("# while WHEN holds (CSH_Armory.WhenHolds).\n")
        f.write("%s\n" % NOTE_SECTION)
        f.write("# %s\n" % NOTE_HEADER)

        for row in notes:
            f.write(";".join(row) + "\n")

        f.write("\n")
        f.write("# Extra controls from tools/armory_hand.txt: an action and the\n")
        f.write("# console command whose keys the card shows, while WHEN holds.\n")
        f.write("%s\n" % KEY_SECTION)
        f.write("# %s\n" % KEY_HEADER)

        for row in keys:
            f.write(";".join(row) + "\n")

        f.write("\n")
        f.write("# In-hand pages from tools/armory_hand.txt: the state labels\n")
        f.write("# each step plays and the sprite bases the weapon's code swaps\n")
        f.write("# (FROM>TO+...). Caption IN HAND overrides the default loop.\n")
        f.write("%s\n" % PAGE_SECTION)
        f.write("# %s\n" % PAGE_HEADER)

        for row in pages:
            f.write(";".join(row) + "\n")

        f.write("\n")
        f.write("# Spec figures the card hides (-) or replaces, from tools/armory_hand.txt.\n")
        f.write("%s\n" % FIGURE_SECTION)
        f.write("# %s\n" % FIGURE_HEADER)

        for row in figures:
            f.write(";".join(row) + "\n")

        f.write("\n")
        f.write("# The pickup that names and pictures each inventory effect.\n")
        f.write("%s\n" % POWER_SECTION)
        f.write("# %s\n" % POWER_HEADER)

        for power, pickup in powers:
            f.write("%s;%s\n" % (power, pickup))

        f.write("\n")
        f.write("# Upgrades: a floor pickup that turns a weapon you already\n")
        f.write("# hold into a different one. TOKEN is in the player's\n")
        f.write("# inventory once it has been taken, so the card can ask.\n")
        f.write("# TAG is the name PB renames the weapon to, SPRITE the\n")
        f.write("# pickup's own floor frame. Every field is parsed out of\n")
        f.write("# the Pickup state - see the header.\n")
        f.write("%s\n" % UPGRADE_SECTION)
        f.write("# %s\n" % UPGRADE_HEADER)

        for row in upgrades:
            f.write(";".join(row) + "\n")

    print("wrote %s" % OUT)
    print("  source:  %s" % z.label())
    print("  cards:   %d" % len(rows))
    for r in rows:
        print("    %-16s %-28s %s" % (r["CLASS"], r["TAG"], r["AMMO"]))

    print("  ammo art: %d rows (%d sprite cases, %d classes with an ammotype)"
          % (len(art), ncases, ntypes))
    print("  modes:    %d rows (%d weapons name a wheel, %d wheels parsed, %d toggle rows)"
          % (len(modes), nweap, nwheel, len(toggles)))
    for w, g in sorted(whole.items()):
        print("    whole wheel of %s needs %s" % (w, g))
    print("  hand:     %d notes, %d keys, %d pages, %d figures; %d labels locked, %d accepted changes"
          % (len(notes), len(keys), len(pages), len(figures), nlocked, ndrift))

    print("  powerups: %d" % len(powers))
    print("  upgrades: %d" % len(upgrades))
    for weap, cls, token, tag, spr in upgrades:
        print("    %-18s <- %-24s %-26s %-9s %s"
              % (weap, cls, token or "(grants the weapon)", spr or "-", tag))

    for cls, why in upskipped:
        print("    SKIPPED %-24s %s" % (cls, why))


if __name__ == "__main__":
    main()
