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
"""
import os
import re
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from games import GAMES, filters_of  # noqa: E402
from make_weapon_crops import index_sprites, measure, read_dump  # noqa: E402
from state_jumps import Bail, Interp, Model, cvar_defaults, function_index  # noqa: E402
from weapon_states import Game  # noqa: E402

OUT = Path(HERE).parent / 'pda_weapon_walks.txt'
FACTS = Path(HERE).parent / 'pda_game_facts.txt'

# PDA_WeaponView's limits (weaponview.txt:13-15).
WALK_MAX = 400
FRAMES_MAX = 150
ONCE_MAX = 175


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


def walk(G, art, start, idle_base, jump=None, stop=None, visited=None):
    """PDA_WeaponView.Walk from state `start`: [(lump, tics)]. `jump(state)` gives the state a jump at `state`
    leads to, or None to go on; the walk also ends at a state of `stop`, and adds the states it passes to
    `visited`."""
    seen = set() if visited is None else visited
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
            break
        seen.add(key)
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


def jumper(G, fidx, cvars, runner, reload):
    """jump(state) -> the state a loaded gun's action at `state` leads to, or None."""
    model = Model(G, cvars, runner, reload)

    def functions(name):
        for a in G.ancestors(runner):
            f = fidx.get(a.name.lower(), {}).get(name)
            if f:
                return f
        return None

    interp = Interp(model, functions)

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
    """game|class|label|mode -> [(lump, tics)] of the walks file as it stands."""
    out = {}
    if not OUT.exists():
        return out
    for line in OUT.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        f = line.split(';')
        if len(f) != 5:
            continue
        nums = f[4].split()
        out['|'.join(f[:4]).lower()] = [(nums[i], int(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
    return out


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


def game_rows(game, log, before):
    """(rows, report) for one game: a row for each step a loaded gun plays differently."""
    G = Game(game)
    art = Art(game)
    dump = read_dump(log)
    fidx = function_index(G)
    cvars = cvar_defaults(game, G.arcs)
    holds = page_holds(game)
    rows, report = [], []
    for cls, steps in dump.items():
        k = G.get(cls)
        if not k:
            report.append('  %s: no class, left out' % cls)
            continue
        idle = G.find_label(k, idle_of(G, k))

        # The class ships only when every step the PDA dumped is reproduced: by the fall-through walk, or by
        # this tool's own row, which the PDA plays once installed.
        proven = True
        for key, lumps in steps.items():
            label = key.split('~')[0]
            start = G.find_label(k, label)
            mine = [uniq(before.get(('%s|%s|%s|%s' % (game, cls, label, m)).lower(), [])) for m in ('loop', 'once')]
            if not start or lumps not in (uniq(walk(G, art, start, idle)), uniq(walk(G, art, start, None)),
                                         mine[0], mine[1]):
                proven = False
                report.append('  %s %s: the dump differs from the parse; %s left out' % (cls, label, cls))
                break
        if not proven:
            continue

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
            start = G.find_label(k, label)
            reload = 'reload' in label.lower()
            jump = jumper(G, fidx, cvars, k, reload)
            stop = idle_loop if reload else idle_loop | reloads
            for mode, base in ((('loop', None),) if label.lower() in held else (('once', idle),)):
                plain = walk(G, art, start, base)
                loaded = walk(G, art, start, base, jump, stop=stop if mode == 'once' else None)
                if loaded != plain and loaded:
                    rows.append((game, cls, label, mode, loaded))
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
        got, report = game_rows(game, log, before)
        rows += got
        print('%s: %d steps replayed' % (game, len(got)))
        for r in report:
            print(r)
    written = {(r[0], r[1].lower(), r[2].lower(), r[3]) for r in rows}
    games = {g for g, _log in pairs}
    # Rows of games not run this time stay.
    keep = [line for key, line in _existing_lines() if key[0] not in games and key not in written]
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# GENERATED by tools/make_weapon_walks.py from each game\'s DECORATE and ZScript - DO NOT EDIT.\n')
        f.write('# GAME;CLASS;LABEL;MODE;LUMP TICS ... - the frames of an IN HAND step as a loaded gun plays it.\n')
        f.write('# MODE loop: a held step (no stop at the idle); once: a played-once step, which ends at the idle.\n')
        for line in keep:
            f.write(line + '\n')
        for game, cls, label, mode, frames in rows:
            f.write('%s;%s;%s;%s;%s\n' % (game, cls, label, mode, ' '.join('%s %d' % fr for fr in frames)))
    print('make_weapon_walks: %d rows' % (len(rows) + len(keep)))


def _existing_lines():
    if not OUT.exists():
        return []
    out = []
    for line in OUT.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        f = line.split(';')
        if len(f) == 5:
            out.append(((f[0], f[1].lower(), f[2].lower(), f[3]), line))
    return out


if __name__ == '__main__':
    main(sys.argv[1:])
