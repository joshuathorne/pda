"""Generate rangemon.txt (CLASS|PROJECTILE|SPEED|SPRITE): monsters that melee or fire a parryable shot.

Usage: python make_rangelist.py <pk3-or-dir> [more...] [--ref <gzdoom>/wadsrc/static/zscript] -o rangemon.txt (--ref: inheritance only).
"""
import io
import os
import re
import sys
import zipfile

EXT = (".dec", ".txt", ".zc", ".zs", ".zsc")
CAP = 56.0                      # parry_maxspeed default

CLASS = re.compile(r"^\s*(?:actor|class)\s+([A-Za-z0-9_]+)"
                   r"\s*(?::\s*([A-Za-z0-9_]+))?", re.I)
# `ACTOR XGK : X replaces X`; replaced classes never spawn and are dropped.
REPLACES = re.compile(r"^\s*(?:actor|class)\s+[A-Za-z0-9_]+\s*:\s*"
                      r"[A-Za-z0-9_]+[^\n{]*?\breplaces\s+([A-Za-z0-9_]+)",
                      re.I)
LABEL = re.compile(r"^\s*([A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)?)\s*:\s*(?://.*)?$")
SPEED = re.compile(r"^\s*speed\s+([0-9.]+)\s*;?", re.I)
FASTSPD = re.compile(r"^\s*fastspeed\s+([0-9.]+)\s*;?", re.I)
DMGVAL = re.compile(r"^\s*damage\s+([0-9]+)\s*;?", re.I)
DMGFUN = re.compile(r"^\s*damagefunction\b", re.I)
PROJ = re.compile(r"^\s*(projectile\s*;?|\+missile)\s*$", re.I)
FLAG = re.compile(r"^\s*([+-])([A-Za-z0-9_]+)\s*;?\s*$")
MONSTER = re.compile(r"^\s*(\+ISMONSTER|\+COUNTKILL|MONSTER\s*;?)\s*$", re.I)
# Launch calls whose first argument is the projectile class. Includes PB_Monster
# wrappers (zscript/Monsters/PBMonster.zsc) and Doom-specific engine attacks.
FIRES = re.compile(r'(?:A_SpawnProjectile|A_CustomMissile|A_FireCustomMissile'
                   r'|A_DropProjectile|A_ThrowGrenade|A_SkullAttack'
                   r'|A_FatAttack1|A_FatAttack2|A_FatAttack3)'
                   r'\s*\(\s*"([A-Za-z0-9_]+)"', re.I)

# A_DropAdjust/A_DropAdjust2 choose between their first two class arguments at
# runtime (PBMonster.zsc:1297, :1766); both count. Used by PB_Imp, PB_Mancubus, PB_Arachnotron.
DROPADJ = re.compile(r'A_DropAdjust2?\s*\(\s*"([A-Za-z0-9_]+)"\s*,'
                     r'\s*"([A-Za-z0-9_]+)"', re.I)

# A_SuppressiveFire fires the suppressiveMissile field (PBMonster.zsc:817),
# assigned in BeginPlay or mid-state.
SUPPRESS = re.compile(r'suppressiveMissile\s*=\s*"([A-Za-z0-9_]+)"', re.I)

# State-chain edges for the reachability walk.
GOTO = re.compile(r'\bgoto\s+(?:super::)?([A-Za-z0-9_.]+)', re.I)
JUMPS = re.compile(r'(?:A_Jump|A_JumpIf[A-Za-z]*|A_CheckLOF[A-Za-z]*|'
                   r'A_MonsterRefire|ResolveState|SetStateLabel|FindState)'
                   r'([^\n]*)', re.I)
# Every quoted name in a jump is a candidate target (A_Jump(255, "Attack1", "Attack2")).
# Non-label names are never walked. Comments are already stripped in parse().
JUMPARG = re.compile(r'"([A-Za-z0-9_.]+)"')
TERMINATOR = re.compile(r'^\s*(stop|loop|wait|fail)\s*;?\s*$', re.I)

# Gore, casings and reload clutter that pass the parry filter (32 of 154 rows when unfiltered).
JUNK = re.compile(r'(blood|gore|chunk|shard|brass|casing|clip|mag\b|magazine|'
                  r'gib|meat|bone|brain|intest|skull(?!attack)|organ|ash|'
                  r'smoke|flametrail|spark|particle|shell|teeth|debris|'
                  r'splat|bullet(?:case|shell))', re.I)

# Labels pruned from the reachability walk. `fatality` chains spawn gore
# (via A_JumpIfInventory("Fatality_Zombieman", 1, "FatalityZombieman")).
NOTATTACK = re.compile(r'^(death|xdeath|dead|gib|crash|raise|burn|ice|'
                       r'reload|pain|heal|spawn|see|idle|look|fatality)', re.I)
SPRFRAME = re.compile(r"^\s*([A-Z0-9_#]{4})\s+([A-Z\[\]#]+)\s+-?\d+", re.I)


def sources(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _, files in os.walk(p):
                for f in files:
                    if f.lower().endswith(EXT):
                        try:
                            yield io.open(os.path.join(root, f),
                                          encoding="utf-8",
                                          errors="replace").read()
                        except OSError:
                            pass
            continue
        try:
            z = zipfile.ZipFile(p)
        except Exception:
            continue
        for n in z.namelist():
            if n.lower().endswith(EXT):
                yield z.read(n).decode("utf-8", "replace")


def parse(paths):
    classes = {}
    for text in sources(paths):
        cur = None
        label = None
        for line in text.splitlines():
            line = line.split("//")[0].rstrip()
            if not line.strip():
                continue

            m = CLASS.match(line)
            if m:
                cur = classes.setdefault(m.group(1).lower(), {
                    "name": m.group(1), "parent": (m.group(2) or "").lower(),
                    "monster": False, "proj": False, "speed": None,
                    "dmg": None, "dmgfunc": False, "flags": set(),
                    "fires": set(), "hasdeath": False,
                    # Per label: launches, jump edges; lorder and lend give fall-through.
                    "lfires": {}, "ledges": {}, "lorder": [], "lend": {},
                    "frames": [], "replaces": None})
                rm = REPLACES.match(line)
                if rm:
                    cur["replaces"] = rm.group(1).lower()
                label = None
                continue
            if cur is None:
                continue

            if MONSTER.match(line):
                cur["monster"] = True
            if PROJ.match(line):
                cur["proj"] = True
            s = SPEED.match(line) or FASTSPD.match(line)
            if s and cur["speed"] is None:
                cur["speed"] = float(s.group(1))
            d = DMGVAL.match(line)
            if d and cur["dmg"] is None:
                cur["dmg"] = int(d.group(1))
            if DMGFUN.match(line):
                cur["dmgfunc"] = True
            f = FLAG.match(line)
            if f:
                cur["flags"].add((f.group(1) + f.group(2)).upper())

            m = LABEL.match(line)
            if m:
                label = m.group(1).lower()
                if label not in cur["lorder"]:
                    cur["lorder"].append(label)
                if label.startswith("death") or label.startswith("xdeath"):
                    cur["hasdeath"] = True
                continue

            # Collected per label; filtered later by reachability from Missile/Melee.
            if label:
                hits = set(x.lower() for x in FIRES.findall(line))
                for a, b in DROPADJ.findall(line):
                    hits.add(a.lower())
                    hits.add(b.lower())
                for x in SUPPRESS.findall(line):
                    hits.add(x.lower())
                    # Assigned outside states, so credited to the class.
                    cur["fires"].add(x.lower())

                if hits:
                    cur["lfires"].setdefault(label, set()).update(hits)

                edges = set()
                for t in GOTO.findall(line):
                    edges.add(t.lower().split(".")[0])
                for tail in JUMPS.findall(line):
                    for t in JUMPARG.findall(tail):
                        edges.add(t.lower().split(".")[0])
                if edges:
                    cur["ledges"].setdefault(label, set()).update(edges)

                # Fall-through is decided by the label's last line; a mid-label
                # Goto can be skipped by a numeric A_Jump offset (PB grunt Grenade).
                cur["lend"][label] = bool(TERMINATOR.match(line)
                                          or GOTO.search(line))


            # Picker art from Spawn and See frames.
            if label in ("spawn", "see"):
                fm = SPRFRAME.match(line)
                if fm and fm.group(1).upper() != "TNT1":
                    cur["frames"].append(
                        (fm.group(1).upper(), fm.group(2).upper()[0]))
    return classes


def inherited(classes, key, field, depth=0):
    c = classes.get(key)
    if not c or depth > 16:
        return None
    v = c[field]
    if v not in (None, False, set()):
        return v
    return inherited(classes, c["parent"], field, depth + 1)


def is_monster(classes, key, depth=0):
    c = classes.get(key)
    if not c or depth > 16:
        return False
    return c["monster"] or is_monster(classes, c["parent"], depth + 1)


def flags_of(classes, key):
    out, depth = set(), 0
    while key in classes and depth < 16:
        out |= classes[key]["flags"]
        key = classes[key]["parent"]
        depth += 1
    return out


def has_label(classes, key, want, depth=0):
    """Return True when `want` is a state label on the class or an ancestor."""
    while key in classes and depth < 16:
        if want in classes[key]["lorder"]:
            return True
        key = classes[key]["parent"]
        depth += 1
    return False


# Monster-flagged classes that are not partners: PB dying/gore props that inherit
# the live monster (14 of 145 rows; most also carry -COUNTKILL) and fatality actors.
GORE_PROP = re.compile(r"(^dying|fatality|^dead|headshot|lostteeth|"
                       r"ofbloodloss|noarm|hitineye)", re.I)


# Engine Doom projectile bases (classes declaring `Projectile;` in gzdoom
# wadsrc/static/zscript, minus non-attacks). Without --ref, a chain ending here
# still counts as a projectile, but an inherited Speed stays unknown.
ENGINE_PROJ = {
    "arachnotronplasma", "baronball", "bfgball", "cacodemonball",
    "doomimpball", "fastprojectile", "fatshot", "grenade",
    "plasmaball", "revenanttracer", "rocket", "spawnshot",
}


def chain_root(classes, key, depth=0):
    """Return the last parent name: '' or a class absent from the parse."""
    while key in classes and depth < 16:
        key = classes[key]["parent"]
        depth += 1
    return key


def reachable_fires(classes, key):
    """Return every class launched from labels reachable from Missile*/Melee*, pruned at NOTATTACK."""
    out, seen, stack = set(), set(), []

    probe, depth = key, 0
    while probe in classes and depth < 16:
        c = classes[probe]
        for lab in c["lorder"]:
            if re.match(r"^(missile|melee)", lab, re.I):
                stack.append((probe, lab))
        probe = c["parent"]
        depth += 1

    while stack:
        owner, lab = stack.pop()
        if (owner, lab) in seen or owner not in classes:
            continue
        seen.add((owner, lab))
        if NOTATTACK.match(lab):
            continue

        c = classes[owner]
        out |= c["lfires"].get(lab, set())

        nxt = set(c["ledges"].get(lab, set()))

        # A label without stop/loop/wait/fail/goto falls through to the next.
        if lab in c["lorder"] and not c["lend"].get(lab):
            i = c["lorder"].index(lab)
            if i + 1 < len(c["lorder"]):
                nxt.add(c["lorder"][i + 1])

        for t in nxt:
            if t in c["lfires"] or t in c["ledges"] or t in c["lorder"]:
                stack.append((owner, t))
            else:
                probe, depth = classes[owner]["parent"], 0
                while probe in classes and depth < 16:
                    if t in classes[probe]["lorder"]:
                        stack.append((probe, t))
                        break
                    probe = classes[probe]["parent"]
                    depth += 1

    return out


def parryable(classes, key):
    """Return the speed when the class passes the parry tracking filter, else None."""
    c = classes.get(key)
    if not c:
        return None
    if not (inherited(classes, key, "proj")
            or "+MISSILE" in flags_of(classes, key)
            or chain_root(classes, key) in ENGINE_PROJ):
        return None
    sp = inherited(classes, key, "speed")
    if sp is None or sp <= 0 or sp > CAP:
        return None
    if "+THRUACTORS" in flags_of(classes, key):
        return None
    # Zero-damage projectiles with a Death state can still hurt on impact.
    dmg = inherited(classes, key, "dmg")
    if not (dmg or inherited(classes, key, "dmgfunc")
            or inherited(classes, key, "hasdeath")):
        return None
    return sp


def main():
    args = list(sys.argv[1:])
    out = "rangemon.txt"
    if "-o" in args:
        i = args.index("-o")
        out = args[i + 1]
        del args[i:i + 2]
    if not args:
        print(__doc__)
        return 2

    refs = []
    while "--ref" in args:
        i = args.index("--ref")
        refs.append(args[i + 1])
        del args[i:i + 2]

    classes = parse(args)

    # Reference classes fill only names the sources leave undefined.
    ref_only = set()
    if refs:
        for k, v in parse(refs).items():
            if k not in classes:
                classes[k] = v
                ref_only.add(k)
        print("reference classes: %d" % len(ref_only))

    rows = []

    for key in classes:
        if key in ref_only:
            continue
        if not is_monster(classes, key):
            continue

        if GORE_PROP.search(classes[key]["name"]):
            continue
        if "-COUNTKILL" in flags_of(classes, key):
            continue

        fires, probe, depth = set(), key, 0
        while probe in classes and depth < 16:
            fires |= classes[probe]["fires"]
            probe = classes[probe]["parent"]
            depth += 1

        fires |= reachable_fires(classes, key)

        best = None
        for f in sorted(fires):
            if f not in classes or JUNK.search(classes[f]["name"]):
                continue
            sp = parryable(classes, f)
            if sp is not None and (best is None or sp < best[1]):
                best = (classes[f]["name"], sp)

        # Melee-only monsters are kept with an empty projectile column.
        if not best and not has_label(classes, key, "melee"):
            continue

        # Most variants inherit their Spawn state.
        frames, probe, depth = [], key, 0
        while probe in classes and depth < 16:
            frames = frames or classes[probe]["frames"]
            probe = classes[probe]["parent"]
            depth += 1

        art = "%s%s" % frames[0] if frames else ""

        rows.append((classes[key]["name"],
                     best[0] if best else "",
                     best[1] if best else 0.0,
                     art))

    # Drop classes another class replaces; keyed on `replaces`, which also
    # handles case mismatches such as PB_IceVileGK vs PB_IcevileGK.
    replaced = set()
    for c in classes.values():
        if c["replaces"]:
            replaced.add(c["replaces"])

    before = len(rows)
    rows = [r for r in rows if r[0].lower() not in replaced]
    print("replaced classes dropped: %d of %d" % (before - len(rows), before))

    # Rows with a null sprite are kept: filtering them drops 7, of which HellTowerOfFire,
    # HellTowerOfMagick and ObsidianRavagerGK draw from labels this scan skips.
    # ParryRange_Picker.ArtForRow resolves art at load and drops undrawable ones.

    rows.sort(key=lambda r: r[0].lower())

    with io.open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# class|projectile|speed|sprite - generated by make_rangelist.py\n")
        # Provenance: which packs were scanned decides whether *GK classes are present.
        f.write("# sources|%d|refs|%d|monsters|%d\n"
                % (len(args), len(ref_only), len(rows)))
        for src in args:
            f.write("# src|%s\n" % os.path.basename(src))
        for name, proj, sp, art in rows:
            f.write("%s|%s|%.0f|%s\n" % (name, proj, sp, art))

    melee = sum(1 for r in rows if not r[1])
    print("sparring partners: %d  (%d melee-only)" % (len(rows), melee))
    print("wrote %s" % out)
    withart = sum(1 for r in rows if r[3])
    print("  with a drawable sprite: %d of %d" % (withart, len(rows)))
    for name, proj, sp, art in rows[:8]:
        print("   %-26s %-24s speed %-4.0f %s" % (name, proj, sp, art or "-"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
