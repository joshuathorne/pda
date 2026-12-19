#!/usr/bin/env python3
"""Write pda_weapon_walks.txt: the frames of ARMORY IN HAND steps whose animation sits behind a jump.

PDA_WeaponView walks a weapon's states the way the engine links them, but ZScript shows no state's action, so at
a jump (A_JumpIfInventory and friends) the walk takes the fall-through. Behind an ammo check that is the empty-gun
branch: a `Goto Reload`, a dry click, an idle frame. This tool reads each game's DECORATE and ZScript, replays the
step as a loaded gun with spare ammo would run it (see `Model`), and writes the frames for each step where that
differs from the fall-through.

Usage: python tools/make_weapon_walks.py GAME=LOG [GAME=LOG ...]
LOG is the engine log of a `pda_dev 1` run that opened ARMORY (the same logs make_weapon_crops.py reads). A step is
written only when this tool's fall-through walk, or its own earlier output, reproduces the frames the PDA dumped
for it: that proves the parse matches the engine's states before any frame of it ships.

In a game of LAYERED, a weapon whose overlay layers paint is replayed by the psprite simulator (psprites.py): every
step when they paint in its idle, else each step where they paint (Painslayer's Painkiller AltFire, its Shotgun
Fire); each frame is the composite of the layers that paint, written as the row's sixth field. A class whose IN HAND
page holds another label takes its steps from the page and gets no simulated rows; a page that names or drops a
button's label leaves that button's step out. A game of UNMODELED gets no rows at all. Its
rows ship when every chain a painting layer ran from (the label it entered by name) walks in the PDA as it walks
here: the PDA prints `CHAIN <class> <label> <lump>...` for each `chain` row of this file, so a new weapon's first run
writes its chain rows and the next run's log proves them.
"""
import os
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from games import GAMES, filters_of  # noqa: E402
from make_weapon_crops import index_sprites, measure, picture, read_dump  # noqa: E402
from psprites import FRAMES_MAX, ONCE_MAX, WALK_MAX, constants, group, key_lump, merge, overlaid, replay  # noqa: E402
from state_jumps import Bail, Interp, Model, cvar_defaults, function_index  # noqa: E402
from weapon_states import Game  # noqa: E402

OUT = Path(HERE).parent / 'pda_weapon_walks.txt'
FACTS = Path(HERE).parent / 'pda_game_facts.txt'

# Games whose weapons' overlay layers IN HAND draws. Brutal Doom Platinum, Siren and Golden Souls start overlays too
# (A_Overlay in 36, 7 and 7 classes); their rows stay single-layer until their layered rows are reviewed.
LAYERED = {'ro', 'guncaster', 'trailblazer', 'painslayer'}

# Games whose loaded gun the model cannot play. A run for one writes none of its rows and drops those it had.
UNMODELED = {
    # Each gun keeps its loaded rounds in its weaponstatus[] array (Hideous Destructor zscript/weapon.zs:54), which
    # the model reads as empty: A_RoundReady hides the revolver's rounds and Lumberjack's reload walks to one frame.
    'hd': "its guns keep their rounds in weaponstatus[], which the model reads as empty",
}


class Art:
    """The sprite lumps a game loads: which sprite frames exist and which paint (PDA_SpriteFrame.Paints)."""

    def __init__(self, game):
        self.idx, self.pictures = index_sprites(GAMES[game], filters_of(game))
        self.frames = {}
        for name in self.idx:
            if len(name) >= 6:
                self.frames.setdefault(name[:4], set()).add(name[4])
                if len(name) >= 8:
                    self.frames[name[:4]].add(name[6])
        self.paints_cache = {}
        self.geo_cache = {}
        self.bounds_cache = {}

    def bounds(self, lump):
        """The painted pixels of a sprite lump in anchor space (x0, y0, x1, y1), or None."""
        if lump not in self.bounds_cache:
            got = None
            try:
                got = measure(self.idx[lump], self.pictures)[1] if lump in self.idx else None
            except Exception:
                got = None
            self.bounds_cache[lump] = got
        return self.bounds_cache[lump]

    def geometry(self, lump):
        """(w, h, offset x, offset y) of a sprite lump in scaled pixels, as PDA_Viewport places it; None unread."""
        if lump not in self.geo_cache:
            entry, got = self.idx.get(lump), None
            try:
                if callable(entry):
                    pic = picture(entry())
                    got = (pic[0][0], pic[0][1], pic[2][0], pic[2][1]) if pic else None
                elif entry:
                    w, h, ox, oy, sx, sy, _patches = entry
                    got = (w / sx, h / sy, ox / sx, oy / sy)
            except Exception:
                got = None
            self.geo_cache[lump] = got
        return self.geo_cache[lump]

    def has_frame(self, sprite, frame):
        return chr(65 + frame) in self.frames.get(sprite, ())

    def paints(self, lump):
        if lump == 'TNT1A0' or lump not in self.idx:
            return False
        if lump not in self.paints_cache:
            got = None
            try:
                got = measure(self.idx[lump], self.pictures)
            except Exception:
                got = None
            self.paints_cache[lump] = bool(got) and got[0][0] >= 2 and got[0][1] >= 2
        return self.paints_cache[lump]


def walk(G, art, start, idle_base, jump=None, stop=None, visited=None, cycle=False):
    """PDA_WeaponView.Walk from state `start`: [(lump, tics)]. `jump(state)` gives the state a jump at `state`
    leads to, or None to go on; the walk also ends at a state of `stop`, and adds the states it passes to
    `visited`. With `cycle`, a chain that loops back keeps only the frames from the state it returns to, as
    PDA_WeaponView.AddStep keeps a held step (Brutal Wolfenstein's Ready raises the gun before its idle loop)."""
    seen = set() if visited is None else visited
    at = {}
    base, frm = '', 0
    out, ran = [], 0
    s = start
    i = 0
    while s is not None and i < WALK_MAX:
        k, j = s
        if j < 0 or j >= len(k.states):
            break
        key = (k.name.lower(), j)
        if key in seen:
            if cycle and 0 < at.get(key, 0) < len(out):
                out = out[at[key]:]
            break
        seen.add(key)
        at[key] = len(out)
        if i > 0 and ((idle_base and G.in_sequence(s, idle_base)) or (stop and key in stop)):
            break
        st = k.states[j]
        if st.sprite != '----':
            if st.frame >= 0:
                frm = st.frame
            if st.sprite != '####':
                base = st.sprite if art.has_frame(st.sprite, max(st.frame, 0)) else ''

        to = jump(s) if jump else None
        if to is not None:
            # The engine sets the jump's target in the same tic; the jumping state's frame never shows
            # (DPSprite::SetState, p_pspr.cpp).
            s = to
            i += 1
            continue

        if st.tics != 0:
            nm = '%s%s0' % (base, chr(65 + frm)) if len(base) == 4 else ''
            if nm and art.paints(nm):
                t = st.tics if st.tics > 0 else ONCE_MAX
                out.append((nm, t))
                ran += t
            if st.tics < 0:
                break
        if len(out) >= FRAMES_MAX or ran >= ONCE_MAX:
            break
        s = G.next_of(k, j)
        i += 1
    return out


def uniq(frames):
    seen, out = set(), []
    for nm, _t in frames:
        if nm not in seen:
            seen.add(nm)
            out.append(nm)
    return out


def idle_of(G, k):
    return 'Ready3' if G.find_label(k, 'Ready3') else 'Ready'


DEFAULT_LABELS = ('Fire', 'AltFire', 'Reload', 'Zoomout')


def functions_of(G, fidx, runner):
    """name -> (params, body, return type) of the ZScript functions `runner` and its ancestors define."""
    def functions(name):
        for a in G.ancestors(runner):
            f = fidx.get(a.name.lower(), {}).get(name)
            if f:
                return f
        return None
    return functions


def jumper(G, fidx, cvars, runner, reload):
    """jump(state) -> the state a loaded gun's action at `state` leads to, or None."""
    model = Model(G, cvars, runner, reload)
    interp = Interp(model, functions_of(G, fidx, runner))

    def jump(s):
        k, j = s
        st = k.states[j]
        if not st.action and not st.block:
            return None
        try:
            t = interp.block(st.block) if st.block else interp.action(st.action, st.args)
        except (Bail, RecursionError, IndexError):
            return None
        if t is None:
            return None
        if t.offset:
            return (k, st.first + t.offset)
        if '::' in t.label:
            return G.resolve_goto(k, t.label)
        return G.find_label(runner, t.label)
    return jump


def existing_rows():
    """game|class|label|mode -> [(lump, tics)] of the walks file as it stands (the frames field: a layered row's
    key lumps)."""
    out = {}
    if not OUT.exists():
        return out
    for line in OUT.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        f = line.split(';')
        if len(f) not in (5, 6):
            continue
        nums = f[4].split()
        out['|'.join(f[:4]).lower()] = [(nums[i], int(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
    return out


def read_chains(log):
    """class -> {lower-case label: [lump, ...]} from the `CHAIN <class> <label> <lump>...` lines a pda_dev run prints
    for this file's chain rows (PDA_TabArmory.ReportLoops)."""
    out = {}
    for line in Path(log).read_text(encoding='utf-8', errors='replace').splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0] == 'CHAIN':
            out.setdefault(parts[1], {})[parts[2].lower()] = parts[3:]
    return out


def layered(G, art, fidx, cvars, consts, k, idle_label, skip=()):
    """(steps, chain labels, whole) of a weapon the psprite simulator replays: steps [(label, mode, [(composite,
    tics)])] where a layer other than the weapon layer paints, every step when one paints in the held idle (whole),
    less the button steps in `skip` (lower-case labels); chain labels, those the steps' painting layers entered by
    name. None when no step has such a layer, or the simulator cannot run the weapon."""
    try:
        got = replay(G, art, functions_of(G, fidx, k), consts, lambda reload: Model(G, cvars, k, reload), k)
    except (Bail, RecursionError):
        return None
    whole = bool(got) and overlaid(got[0][2])
    steps, painted = [], set()
    for label, mode, comps, labels in got:
        if label and label.lower() in skip:
            continue
        if whole or overlaid(comps):
            steps.append((label or idle_label, mode, merge(comps)))
            painted |= labels
    return (steps, painted, whole) if steps else None


def page_holds(game):
    """Lower-case class -> the HOLD labels of its pages in pda_game_facts.txt (GAME;WEAPON;CAPTION;GATE;HOLD;...)."""
    out = {}
    if not FACTS.exists():
        return out
    section = ''
    for line in FACTS.read_text(encoding='utf-8').splitlines():
        if line.startswith('@'):
            section = line[1:]
            continue
        f = line.split(';')
        if section == 'pages' and not line.startswith('#') and len(f) > 4 and f[0] == game and f[4]:
            out.setdefault(f[1].lower(), set()).add(f[4].lower())
    return out


def in_hand_pages(game):
    """Lower-case class -> the labels its page captioned IN HAND in pda_game_facts.txt (GAME;WEAPON;CAPTION;GATE;HOLD;
    FIRE;ALT;RELOAD;SUB) puts in the default loop's place: {'hold', 'fire', 'altfire', 'reload': label}, "" for the
    default, "-" for a dropped step."""
    out = {}
    if not FACTS.exists():
        return out
    section = ''
    for line in FACTS.read_text(encoding='utf-8').splitlines():
        if line.startswith('@'):
            section = line[1:]
            continue
        f = line.split(';')
        if section == 'pages' and not line.startswith('#') and len(f) > 7 and f[0] == game and f[2] == 'IN HAND':
            out[f[1].lower()] = dict(zip(('hold', 'fire', 'altfire', 'reload'), f[4:8]))
    return out


def game_rows(game, log, before):
    """(rows, report) for one game: a row for each step a loaded gun plays differently."""
    G = Game(game)
    art = Art(game)
    dump = read_dump(log)
    chains = read_chains(log)
    fidx = function_index(G)
    cvars = cvar_defaults(game, G.arcs)
    consts = constants(G) if game in LAYERED else {}
    holds = page_holds(game)
    pages = in_hand_pages(game)
    rows, report = [], []
    for cls, steps in dump.items():
        k = G.get(cls)
        if not k:
            report.append('  %s: no class, left out' % cls)
            continue
        idle = G.find_label(k, idle_of(G, k))

        # The class ships only when every step the PDA dumped is reproduced: by the fall-through walk, or by
        # this tool's own row, which the PDA plays once installed (a layered step can have no label of its own).
        proven = True
        for key, lumps in steps.items():
            label = key.split('~')[0]
            start = G.find_label(k, label)
            mine = [uniq(before.get(('%s|%s|%s|%s' % (game, cls, label, m)).lower(), [])) for m in ('loop', 'once')]
            if lumps not in (mine[0], mine[1]) and (not start or lumps not in (
                    uniq(walk(G, art, start, idle)), uniq(walk(G, art, start, None)),
                    uniq(walk(G, art, start, None, cycle=True)))):
                proven = False
                report.append('  %s %s: the dump differs from the parse; %s left out' % (cls, label, cls))
                break
        if not proven:
            continue

        simulated = set()
        # The simulator holds the idle and names each step by the button pressed; BuildLoop asks for the labels an
        # IN HAND page names instead (tabarmory.txt). A page that holds another label takes every step from the page
        # (Painslayer's PK_Chaingun); a page that names or drops a button's label takes that step alone (Russian
        # Overkill's mode-switch reloads, RELOAD=-).
        page = pages.get(cls.lower(), {})
        if game in LAYERED and not page.get('hold'):
            skip = {b for b in ('fire', 'altfire', 'reload') if page.get(b)}
            got = layered(G, art, fidx, cvars, consts, k, idle_of(G, k), skip)
            if got:
                parts, chain_labels, whole = got
                # Every chain a painting layer ran from must walk in the PDA as it walks here.
                dumped = chains.get(cls, {})
                plain = [lab for lab in sorted(chain_labels, key=str.lower) if '::' not in lab]
                bad = [lab for lab in plain
                       if dumped.get(lab.lower()) != uniq(walk(G, art, G.find_label(k, lab), None))]
                bad += [lab for lab in chain_labels if '::' in lab]
                seen = set()
                for lab in plain:
                    if lab.lower() not in seen:
                        seen.add(lab.lower())
                        rows.append((game, cls, lab, 'chain', walk(G, art, G.find_label(k, lab), None), None))
                if not bad:
                    for label, mode, frames in parts:
                        rows.append((game, cls, label, mode, [(key_lump(c), t) for c, t in frames],
                                     [group(c) for c, _t in frames]))
                        simulated.add(label.lower())
                        report.append('  %-22s %-14s %-4s layered %d frames, %d layers at most'
                                      % (cls, label, mode, len(frames), max(len(c) for c, _t in frames)))
                    if whole:
                        continue
                else:
                    report.append('  %s: %d chains unproven (%s); its layered rows wait for a run that prints them'
                                  % (cls, len(bad), ' '.join(bad[:6])))

        labels = []
        for key in list(steps) + [idle_of(G, k)] + list(DEFAULT_LABELS):
            label = key.split('~')[0]
            if label.lower() not in [x.lower() for x in labels] and G.find_label(k, label):
                labels.append(label)

        # BuildLoop holds the idle, or a page's HOLD label (no stop), and plays every other step once, up to the
        # idle. A loaded gun's idle can sit past a jump; a played-once step ends where it reaches that loop.
        held = {idle_of(G, k).lower()} | holds.get(cls.lower(), set())
        idle_loop = set()
        walk(G, art, idle, None, jumper(G, fidx, cvars, k, False), visited=idle_loop)
        # A shot that runs on into a reload label (Brutal Doom Platinum's auto-reload) ends there: the loop shows
        # the reload as its own step, and the model never empties the magazine, so past that point it would play
        # the full-magazine branch.
        reloads = set()
        for a in G.ancestors(k):
            for lab in a.labels:
                if 'reload' in lab:
                    got = G.find_label(k, lab)
                    if got:
                        reloads.add((got[0].name.lower(), got[1]))
        for label in labels:
            if label.lower() in simulated:
                continue
            start = G.find_label(k, label)
            reload = 'reload' in label.lower()
            jump = jumper(G, fidx, cvars, k, reload)
            stop = idle_loop if reload else idle_loop | reloads
            for mode, base in ((('loop', None),) if label.lower() in held else (('once', idle),)):
                plain = walk(G, art, start, base, cycle=mode == 'loop')
                loaded = walk(G, art, start, base, jump, stop=stop if mode == 'once' else None, cycle=mode == 'loop')
                if loaded != plain and loaded:
                    rows.append((game, cls, label, mode, loaded, None))
                    report.append('  %-22s %-14s %-4s %s\n  %-22s %-14s %-4s -> %s'
                                  % (cls, label, mode, ' '.join(uniq(plain)[:30]), '', '', '',
                                     ' '.join(uniq(loaded)[:30])))
    return rows, report


def main(argv):
    pairs = [a.split('=', 1) for a in argv if '=' in a]
    if not pairs:
        sys.exit(__doc__)
    before = existing_rows()
    rows = []
    for game, log in pairs:
        # PB's IN HAND pages are tools/armory_hand.txt's; PDA_Presence.Game names no word for PB alone.
        if game not in GAMES or game == 'pb':
            sys.exit('%s: no game PDA_Presence.Game names' % game)
        if game in UNMODELED:
            print('%s: no rows, %s' % (game, UNMODELED[game]))
            continue
        got, report = game_rows(game, log, before)
        # Russian Overkill runs once per player class: a weapon two classes carry comes from each run alike.
        have = {(r[0], r[1].lower(), r[2].lower(), r[3]) for r in rows}
        got = [r for r in got if (r[0], r[1].lower(), r[2].lower(), r[3]) not in have]
        rows += got
        print('%s: %d steps replayed' % (game, len(got)))
        for r in report:
            print(r)
    written = {(r[0], r[1].lower(), r[2].lower(), r[3]) for r in rows}
    # Rows of games not run this time stay, and rows of a class its game's run did not list: Russian Overkill draws
    # its player class at random, and each class carries its own weapons (Yuri's Matchstick, Alosha's Shooter).
    listed = {(g, c.lower()) for g, log in pairs for c in read_dump(log)}
    keep = [line for key, line in _existing_lines() if (key[0], key[1]) not in listed and key not in written]
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# GENERATED by tools/make_weapon_walks.py from each game\'s DECORATE and ZScript - DO NOT EDIT.\n')
        f.write('# GAME;CLASS;LABEL;MODE;LUMP TICS ... - the frames of an IN HAND step as a loaded gun plays it.\n')
        f.write('# MODE loop: a held step (no stop at the idle); once: a played-once step, which ends at the idle.\n')
        lines = keep + ['%s;%s;%s;%s;%s%s' % (game, cls, label, mode, ' '.join('%s %d' % fr for fr in frames) or '-',
                                              (';' + ' '.join(groups)) if groups else '')
                        for game, cls, label, mode, frames, groups in rows]
        if any(len(ln.split(';')) == 6 or ln.split(';')[3] == 'chain' for ln in lines):
            f.write(LAYERED_HEAD)
        for line in lines:
            f.write(line + '\n')
    print('make_weapon_walks: %d rows' % len(lines))


# The header's account of layered and chain rows, written while the file holds any.
LAYERED_HEAD = ('# A sixth field draws each frame from its layers: per frame LAYER:LUMP:DX:DY[:OPTS] joined by + in draw\n'
                '# order ("=" the weapon layer alone at rest), DX/DY the anchor from the resting weapon layer; OPTS m\n'
                '# mirror, f flip, a additive, tNN alpha %, sXX[/YY] scale % about the anchor. MODE chain: a label the\n'
                '# layers ran from, which the pda_dev readout walks (CHAIN lines); its frames are this tool\'s walk of it.\n')


def _existing_lines():
    if not OUT.exists():
        return []
    out = []
    for line in OUT.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        f = line.split(';')
        if len(f) in (5, 6):
            out.append(((f[0], f[1].lower(), f[2].lower(), f[3]), line))
    return out


if __name__ == '__main__':
    main(sys.argv[1:])
