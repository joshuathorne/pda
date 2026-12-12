"""Generate pda_equipment.txt: PB equipment cards, ammo art, fire modes and upgrades as name data.
Run: python tools/make_equipment.py [project_brutality*.pk3]  (default: newest staging pk3 under Mods/).
"""
import glob
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "pda_equipment.txt")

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

# Fire modes: PB_WeaponBase.WheelInfo names a container whose GetSpecials()
# allocates one PB_SpecialWheel_Mode per mode. GATE is a FindInventory class.
MODE_SECTION = "@weaponmodes"
MODE_HEADER = "WEAPON;ALIAS;ICON;GATE"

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
ABSENCE = ("_WHEEL_SINGLE", "_SUPPRESSOFF")

# `if(requester.FindInventory("DragonBreathUpgrade"))`, the unlock gate.
GATE = re.compile(r'(?i)FindInventory\s*\(\s*"(\w+)"')

# `case 'lowcal': s = "MBLK";`
CASE = re.compile(r"""case\s*['"](\w+)['"]\s*:\s*s\s*=\s*"(\w{1,4})"
                   """, re.I | re.X)

# Class header. The body is sliced to the next header so a class lacking
# ammotype cannot take its neighbour's (AmmoExplosive.zsc).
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


def cards_from(pk3):
    """Every equipmentCard subclass in the archive, as column dicts."""
    z = zipfile.ZipFile(pk3)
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


def ammo_art(pk3):
    """pool class -> sprite base, by joining the switch to the properties."""
    z = zipfile.ZipFile(pk3)

    sprite_of = {}      # ammotype -> sprite base
    type_of = {}        # class -> ammotype

    for name in z.namelist():
        if not name.lower().endswith(SCAN_EXT):
            continue
        try:
            src = z.read(name).decode("latin-1")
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


def _mode_rows(body):
    """Modes of one container as (alias, icon, gate), split per allocation (53 faces)."""
    rows = []

    gates = {m.start(): m for m in GATE.finditer(body)}

    regions = []         # (start, end, gate, is_else)

    for pos, g in sorted(gates.items()):
        open_brace = body.find("{", g.end())
        if open_brace < 0:
            continue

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

    # A gate is an unlock when its else-branch holds the NOTAVAILABLE placeholder.
    unlock = set()

    for a, b, gate, is_else in regions:
        if not is_else:
            continue
        chunk = body[a:b]
        if "NOTAVAILABLE" in chunk.upper():
            unlock.add(gate)

    starts = [m.start() for m in ALLOC.finditer(body)]

    for i, at in enumerate(starts):
        chunk = body[at:starts[i + 1] if i + 1 < len(starts) else len(body)]

        al = ALIAS.search(chunk)
        if not al:
            continue

        alias = al.group(1)

        # Locked-mode placeholder; the reader draws the real mode as locked.
        if "NOTAVAILABLE" in alias.upper():
            continue

        # Last img is the unsuppressed icon.
        imgs = IMG.findall(chunk)
        tk = TOKTOGIVE.search(chunk)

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

    return [r[:3] for r in rows
            if not (r[3] and len(faces[r[3]]) > 1
                    and r[0].upper().endswith(ABSENCE))]


def weapon_modes(pk3):
    """weapon class -> [(alias, icon, gate), ...] in wheel order."""
    z = zipfile.ZipFile(pk3)

    wheel_of = {}
    modes_of = {}

    for name in z.namelist():
        if not name.lower().endswith(SCAN_EXT):
            continue
        try:
            src = z.read(name).decode("latin-1")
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

            rows = _mode_rows(body)
            if rows:
                modes_of[h.group(1)] = rows

    out = []

    for weap in sorted(wheel_of):
        for alias, icon, gate in modes_of.get(wheel_of[weap], []):
            out.append((weap, alias, icon, gate))

    return out, len(wheel_of), len(modes_of)


def weapon_roster(z):
    """Player WeaponSlot classes, lowercased name -> PB spelling."""
    out = {}

    for n in z.namelist():
        if not n.lower().endswith(("zsplayer.zsc", "zsplayer.zs")):
            continue

        t = z.read(n).decode("latin-1")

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


def weapon_upgrades(pk3):
    """Return (rows, skipped) for every PB_UpgradeItem; skipped entries carry a reason."""
    z = zipfile.ZipFile(pk3)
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

            tag = SETTAG.search(body)
            spr = EDSPRITE.search(body)

            rows.append((weapon, cls, token,
                         tag.group(1) if tag else "",
                         spr.group(1).upper() if spr else spawn_sprite(body)))

    rows.sort()

    return rows, skipped


def powerups(pk3):
    """(effect class, pickup class) for every PB_Inventory pickup that grants an effect."""
    z = zipfile.ZipFile(pk3)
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


def main():
    pk3 = sys.argv[1] if len(sys.argv) > 1 else find_pk3()

    if not pk3 or not os.path.exists(pk3):
        raise SystemExit("no Project Brutality pk3 found - pass one as argv[1]")

    found = cards_from(pk3)

    if not found:
        raise SystemExit(
            "found no equipmentCard subclasses in %s - the declaration shape "
            "changed, and a silently empty roster is worse than this error"
            % os.path.basename(pk3))

    rows = []
    seen = set()

    for _src, row in found:
        if row["CLASS"] in seen:
            continue
        seen.add(row["CLASS"])
        rows.append(row)

    rows.sort(key=lambda r: r["CLASS"])

    art, ncases, ntypes = ammo_art(pk3)

    modes, nweap, nwheel = weapon_modes(pk3)

    upgrades, upskipped = weapon_upgrades(pk3)

    if not upgrades:
        raise SystemExit(
            "parsed no upgrades - PB ships eight PB_UpgradeItem subclasses, "
            "so an empty table means the declaration shape changed")

    powers = powerups(pk3)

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
        f.write("# Source: %s\n" % os.path.basename(pk3))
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
        f.write("# Fire modes, per weapon, in wheel order. GATE is an\n")
        f.write("# inventory class that must be held for the mode to be\n")
        f.write("# available - empty when the mode always is.\n")
        f.write("%s\n" % MODE_SECTION)
        f.write("# %s\n" % MODE_HEADER)

        for weap, alias, icon, gate in modes:
            f.write("%s;%s;%s;%s\n" % (weap, alias, icon, gate))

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
    print("  source:  %s" % os.path.basename(pk3))
    print("  cards:   %d" % len(rows))
    for r in rows:
        print("    %-16s %-28s %s" % (r["CLASS"], r["TAG"], r["AMMO"]))

    print("  ammo art: %d rows (%d sprite cases, %d classes with an ammotype)"
          % (len(art), ncases, ntypes))
    print("  modes:    %d rows (%d weapons name a wheel, %d wheels parsed)"
          % (len(modes), nweap, nwheel))

    print("  powerups: %d" % len(powers))
    print("  upgrades: %d" % len(upgrades))
    for weap, cls, token, tag, spr in upgrades:
        print("    %-18s <- %-24s %-26s %-9s %s"
              % (weap, cls, token or "(grants the weapon)", spr or "-", tag))

    for cls, why in upskipped:
        print("    SKIPPED %-24s %s" % (cls, why))


if __name__ == "__main__":
    main()
