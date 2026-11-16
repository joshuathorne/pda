"""
Build rangemon.txt - the monsters worth putting on the training range.

A monster makes the list when it ATTACKS: either it fires a projectile the
parry mod can track, or it has a Melee state and walks up and swings. Both
halves matter, because the room teaches both - gating on the projectile alone
is what the PARRY range did, and it left the counter drill with no partner
that could actually melee you.

What a monster throws cannot be worked out at runtime: ZScript cannot read a
state's action function, so nothing in game can see which projectile a monster
fires. It has to be resolved from the tables up front, which is the whole
reason this script exists.

The projectile column is therefore a FACT ABOUT the partner rather than the
price of admission, and it is empty for a melee-only one. It passes the parry
mod's own tracking filter:

    speed <= parry_maxspeed (56)   - above that it is a bullet or a tracer
    not +THRUACTORS                - gore passes through everything
    damage != 0, or a DamageFunction, or a Death state (zero-damage shots that
                                     hurt on impact are real attacks; the mod
                                     learns those at runtime, and ArachnoArty-
                                     PlasmaBall is exactly one)

Output is `CLASS|PROJECTILE|SPEED|SPRITE`, sorted, so the range can show you
what you are about to face. PROJECTILE and SPEED are empty and 0 for a
melee-only partner.

Usage:
    python make_rangelist.py <pk3-or-dir> [more...] [--ref <dir>] -o rangemon.txt

--ref adds a source for INHERITANCE ONLY: its classes resolve parents, speeds
and flags, but none of them can appear in the roster. The engine's own tree is
the one that matters - `ACTOR BasiliskMissile : Rocket` inherits Projectile and
Speed from gzdoom's Rocket, and without the engine parsed, projectile-ness and
speed both come back unknown and the attack is silently dropped. Pass:

    --ref "<gzdoom>/wadsrc/static/zscript"

Without it the ENGINE_PROJ fallback below still rescues projectile-ness, but
NOT an inherited Speed, so a projectile that declares no Speed of its own stays
invisible.
"""
import io
import os
import re
import sys
import zipfile

EXT = (".dec", ".txt", ".zc", ".zs", ".zsc")
CAP = 56.0

CLASS = re.compile(r"^\s*(?:actor|class)\s+([A-Za-z0-9_]+)"
                   r"\s*(?::\s*([A-Za-z0-9_]+))?", re.I)
# `ACTOR XGK : X replaces X`. A replaced class can never spawn, so it must not
# be offered on the range: at runtime the player only ever meets the
# replacement. Read from the declaration rather than inferred from the "GK"
# suffix, because the suffix is a convention and this is the actual mechanism.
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
# One-name launch forms. The last six are PB's own wrappers on PB_Monster
# (zscript/Monsters/PBMonster.zsc) and the engine's Doom-specific attacks; a
# scan that knows only the three engine names sees none of PB's real attacks.
FIRES = re.compile(r'(?:A_SpawnProjectile|A_CustomMissile|A_FireCustomMissile'
                   r'|A_DropProjectile|A_ThrowGrenade|A_SkullAttack'
                   r'|A_FatAttack1|A_FatAttack2|A_FatAttack3)'
                   r'\s*\(\s*"([A-Za-z0-9_]+)"', re.I)

# A_DropAdjust(missiletype, missiletype2, ...) and A_DropAdjust2 pick between
# their FIRST TWO class arguments at runtime by range and gravity
# (PBMonster.zsc:1297, :1766), so both are real attacks and both must count.
# This is how PB_Imp, PB_Mancubus and PB_Arachnotron actually fire.
DROPADJ = re.compile(r'A_DropAdjust2?\s*\(\s*"([A-Za-z0-9_]+)"\s*,'
                     r'\s*"([A-Za-z0-9_]+)"', re.I)

# A_SuppressiveFire reads a FIELD, not an argument:
#   class<Actor> missiletype = self.suppressiveMissile;   PBMonster.zsc:817
# assigned in BeginPlay and sometimes reassigned mid-state.
SUPPRESS = re.compile(r'suppressiveMissile\s*=\s*"([A-Za-z0-9_]+)"', re.I)

# Where a state chain can go. Reachability over these is what replaces the old
# label-name guess.
GOTO = re.compile(r'\bgoto\s+(?:super::)?([A-Za-z0-9_.]+)', re.I)
JUMPS = re.compile(r'(?:A_Jump|A_JumpIf[A-Za-z]*|A_CheckLOF[A-Za-z]*|'
                   r'A_MonsterRefire|ResolveState|SetStateLabel|FindState)'
                   r'([^\n]*)', re.I)
# EVERY quoted name in a jump's arguments, not just the first. PB routes with
# A_Jump(255, "Attack1", "Attack2"), and capturing one target lost the other:
# PB_DarkImpNether's InfernoBall is reachable ONLY through the second target
# (DarkImpNether.dec, Missile -> Attack2), so half its arsenal was invisible to
# the chain walk. Over-capture is harmless - A_JumpIfInventory's item name gets
# picked up too, and a label that does not exist is simply never walked.
# Safe to read to end of line because comments are stripped at line 130.
JUMPARG = re.compile(r'"([A-Za-z0-9_.]+)"')
TERMINATOR = re.compile(r'^\s*(stop|loop|wait|fail)\s*;?\s*$', re.I)

# Gore, casings and reload clutter. These pass the parry filter honestly - they
# are slow, have a Death state and do not set +THRUACTORS - and the old
# lowest-speed tiebreak therefore preferred them to the monster's actual
# attack. Measured: 32 of 154 shipped rows named one of these.
JUNK = re.compile(r'(blood|gore|chunk|shard|brass|casing|clip|mag\b|magazine|'
                  r'gib|meat|bone|brain|intest|skull(?!attack)|organ|ash|'
                  r'smoke|flametrail|spark|particle|shell|teeth|debris|'
                  r'splat|bullet(?:case|shell))', re.I)

# Chains that are not attacks. Pruning the walk here is what keeps reachability
# from dragging in every gore actor a monster can produce.
# `fatality` is an EXECUTION chain, not an attack: PB routes into one with
# A_JumpIfInventory("Fatality_Zombieman", 1, "FatalityZombieman"), and the
# chain spawns gore. It became reachable when JUMPS started reading a jump's
# second quoted argument, and put XDeathHalfZombiemanDown (speed 6) on the
# roster as the "projectile" of nine melee-only monsters - PB_Demon, Bloodfiend
# and PB_Spectre among them, none of which has a ranged attack at all.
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
                    # label -> what it launches / where it can go, plus the
                    # order labels appeared in, for fall-through edges.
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

            # Collected PER LABEL now, and filtered later by reachability
            # from Missile/Melee rather than by the label's name. PB's
            # `Missile:` is usually a dispatcher containing no launch at all.
            if label:
                hits = set(x.lower() for x in FIRES.findall(line))
                for a, b in DROPADJ.findall(line):
                    hits.add(a.lower())
                    hits.add(b.lower())
                for x in SUPPRESS.findall(line):
                    hits.add(x.lower())
                    # Assigned in BeginPlay, consumed in a state - so it
                    # belongs to the class, not to whatever label it sits in.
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

                # Whether a label falls through is decided by its LAST
                # state line, not by any line in it. A `Goto` in the MIDDLE is
                # routinely skipped by a numeric A_Jump offset - PB's grunt
                # grenade is exactly that shape:
                #     Grenade:
                #         TNT1 A 0 A_JumpIfCloser(500, 1);   // skip 1 state
                #         Goto Attack1;
                #         TNT1 A 0 A_JumpIfCloser(90, "Attack1");
                #     ThrowGrenade:                          // falls through
                # Treating the inner Goto as the end lost the grenade on ~22
                # grunts. Assigned every line so the final one wins.
                cur["lend"][label] = bool(TERMINATOR.match(line)
                                          or GOTO.search(line))


            # A drawable frame for the picker. Spawn and See first, because
            # those are the monster standing and walking - the views the score
            # screen draws, and the ones that read as the monster.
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
    """Is `want` a state label on this class or anything it inherits from?"""
    while key in classes and depth < 16:
        if want in classes[key]["lorder"]:
            return True
        key = classes[key]["parent"]
        depth += 1
    return False


# ----------------------------------------------------------- not a partner
#
# A sparring partner has to be something that FIGHTS you, and two kinds of
# class pass every test above without being one.
#
# 1. GORE PROPS. PB spawns a dying monster as a separate class inheriting the
#    live one - DyingHelmetShotgunguyHitInEye : PB_ShotgunGuyHelmet - so it
#    inherits +ISMONSTER, See, Missile and Melee and reads as a monster by
#    every structural test there is. Measured: 14 of 145 rows. `-COUNTKILL`
#    catches most of them - a prop not worth a point on the kill tally is not
#    worth a cell here.
#
# 2. The fatality actors, which carry no -COUNTKILL. PB's naming is the only
#    thing separating `Fatality6ZMan` from a monster, so this half is a name
#    convention and is written as one rather than dressed up as a mechanism.
#
# NOT a third test on a null sprite - see the note by the `replaced` filter,
# which measured it: only four of the six are genuinely undrawable and the
# rule deletes three real monsters whose art hangs off a state label this
# harvest never reads. The picker resolves art at load instead.
GORE_PROP = re.compile(r"(^dying|fatality|^dead|headshot|lostteeth|"
                       r"ofbloodloss|noarm|hitineye)", re.I)


# Projectile-ness can be inherited from a class this parser NEVER SEES: the
# engine's own bases. `ACTOR BasiliskMissile : Rocket`
# (Monster-Pack BehemothStuff.dec:66) declares no Projectile and no +MISSILE of
# its own - Rocket declares it, in the engine
# (gzdoom-rt wadsrc/static/zscript/actors/doom/weaponrlaunch.zs:54). A chain
# that leaves the parse is UNKNOWN, not "proven not a projectile", and treating
# it as the latter lost Behemoth entirely: BasiliskMissile is its only attack.
#
# Derived by scanning the engine tree for classes declaring `Projectile;`, then
# keeping the Doom-game and shared bases. Heretic/Hexen/Strife bases are
# excluded deliberately, as are Blood, Debris and CajunTrace - those declare
# Projectile too and are not attacks.
ENGINE_PROJ = {
    "arachnotronplasma", "baronball", "bfgball", "cacodemonball",
    "doomimpball", "fastprojectile", "fatshot", "grenade",
    "plasmaball", "revenanttracer", "rocket", "spawnshot",
}


def chain_root(classes, key, depth=0):
    """Last name in the parent chain: '' or a class the parse never saw."""
    while key in classes and depth < 16:
        key = classes[key]["parent"]
        depth += 1
    return key


def reachable_fires(classes, key):
    """Everything launched from a chain reachable out of Missile/Melee.

    PB's `Missile:` is nearly always a router - A_CheckLOF / A_Jump /
    ResolveState into a differently-named label - so the launch is rarely under
    a label whose NAME looks like an attack. Walking the edges finds it;
    guessing from the name does not. Pruned at death/reload/pain chains, which
    is what keeps a monster's gore out of its arsenal.
    """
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

        # Fall-through: a label that does not end in stop/loop/wait/goto runs
        # straight into the next one. StartPlasmaBallAttack -> PlasmaBallAttack
        # is the canonical case and carries the actual launch.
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
    """Does this projectile class pass the parry mod's tracking filter?"""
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
    # Zero damage with no death state is decoration; with one it may still hurt.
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

    # Reference classes fill in only what the real sources never defined, so a
    # mod that redeclares an engine class still wins.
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
            continue            # parsed for inheritance, never a candidate
        if not is_monster(classes, key):
            continue

        # Something the player killed, not something that fights. See GORE_PROP.
        if GORE_PROP.search(classes[key]["name"]):
            continue
        if "-COUNTKILL" in flags_of(classes, key):
            continue

        # Attacks are inherited too.
        fires, probe, depth = set(), key, 0
        while probe in classes and depth < 16:
            fires |= classes[probe]["fires"]
            probe = classes[probe]["parent"]
            depth += 1

        fires |= reachable_fires(classes, key)

        best = None
        for f in sorted(fires):
            # Ejected brass and gore chunks pass the parry filter honestly -
            # slow, a Death state, no +THRUACTORS - and the lowest-speed
            # tiebreak below preferred them to the real attack. 32 of 154
            # shipped rows named one. They are not attacks; drop them.
            if JUNK.search(classes[f]["name"]):
                continue
            sp = parryable(classes, f)
            if sp is not None and (best is None or sp < best[1]):
                best = (classes[f]["name"], sp)

        # A melee monster is still a partner. The projectile is a COLUMN, not
        # a gate: the cancel lesson wants exactly the monsters a parryable-shot
        # test throws away - PB_Demon, PB_Spectre and Bloodfiend have no ranged
        # attack at all. A monster still has to attack somehow, or it is
        # scenery.
        if not best and not has_label(classes, key, "melee"):
            continue

        # Art is inherited like everything else: most variants never redeclare
        # a Spawn state.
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

    # Drop every class something else REPLACES. PB's GK pack declares
    # `ACTOR AracnorbGK : Aracnorb replaces Aracnorb` for each of its monsters,
    # so at runtime the player only ever meets the GK one and the base can
    # never spawn - the range was offering two entries for the same fight and
    # the picker was a third longer than it needed to be.
    #
    # Keyed on the declaration, not on the "GK" suffix: the suffix is a naming
    # convention, `replaces` is the mechanism. That also settles the one pair a
    # suffix test gets wrong - the GK pack spells PB_IceVileGK against a base
    # PB_IceVile, and the roster carried PB_IcevileGK from a stale _Backup lump
    # in the same pk3, so a case-sensitive suffix test kept that pair.
    replaced = set()
    for c in classes.values():
        if c["replaces"]:
            replaced.add(c["replaces"])

    before = len(rows)
    rows = [r for r in rows if r[0].lower() not in replaced]
    print("replaced classes dropped: %d of %d" % (before - len(rows), before))

    # DO NOT filter rows here on a NULL or TNT1 sprite, which is the obvious
    # next idea and is wrong. Tried and measured 2026-11-10: the rule drops
    # SEVEN rows, and only FOUR of them (ObsidianMark01-04) are genuinely
    # undrawable. HellTowerOfFire, HellTowerOfMagick and ObsidianRavagerGK
    # carry a null sprite in this table and are perfectly visible in game -
    # their art lives on a state label this harvest never reads.
    #
    # The sprite column is a HINT. Only the engine knows what can be drawn, so
    # the picker resolves it at load (ParryRange_Picker.ArtFor walks Spawn,
    # See, Missile, Melee, Pain and Raise) and drops what truly cannot draw.
    # Doing it here would delete three real monsters from the roster, and from
    # the options list as well.

    rows.sort(key=lambda r: r[0].lower())

    with io.open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# class|projectile|speed|sprite - generated by make_rangelist.py\n")
        # Provenance. A thin roster and a wrong one look identical without
        # it, and the pack set this is generated from decides whether the
        # *GK classes the player actually fights are in the file at all.
        # csh_attacks.txt carries the same kind of line for the same reason.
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
