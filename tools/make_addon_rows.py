#!/usr/bin/env python3
"""Give the weapons of add-on archives their ARMORY walk and crop rows, whatever game they load over.

Usage: python tools/make_addon_rows.py BASE LOG ADDON [ADDON ...]

BASE is a key of tools/games.py GAMES or BASES, the stack the add-ons load over (pb for Project Brutality, pb_staging
for the newer PB that Project Brutality Extended needs); ADDON an archive path relative to E:/M.Doom, in the load order
after BASE's archives. LOG is the engine log of a `pda_dev 1`
run of that stack that opened ARMORY (the conversion audit's run.ps1, as make_weapon_crops.py and make_weapon_walks.py
read). The stack runs through both generators as the game `*`; only classes an ADDON declares get rows: walk rows under
`*` in pda_weapon_walks.txt, which CSH_GenLump.ForGame hands every game, and crop rows in pda_weapon_crops.txt, which
CSH_Armory.CropAt reads by class in any game. Every other row stays as it is, so BASE's own weapons never change.
Rerun with the same ADDONs after one of them updates; a class no ADDON declares any more keeps its rows until
removed by hand.
"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import games  # noqa: E402
import make_weapon_crops as crops  # noqa: E402
import make_weapon_walks as walks  # noqa: E402
from make_equipment import CLASSLINE  # noqa: E402

GAME = '*'
SCRIPT_EXT = ('.txt', '.zs', '.zsc', '.zc', '.dec', '.decorate', '.zscript', '')


def declared(path):
    """Lower-cased class names a pk3's scripts declare: every text lump's class header lines."""
    out = set()
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            base = n.rsplit('/', 1)[-1].lower()
            ext = os.path.splitext(base)[1]
            if n.endswith('/') or ext not in SCRIPT_EXT:
                continue
            if ext == '' and not (base.startswith('decorate') or base.startswith('zscript')):
                continue
            text = z.read(n).decode('latin-1')
            out.update(m.group(1).lower() for m in CLASSLINE.finditer(text))
    return out


def splice_walks(rows, classes):
    """The walks file with `*` rows of `classes` replaced by `rows`."""
    keep = [line for key, line in walks._existing_lines() if not (key[0] == GAME and key[1] in classes)]
    new = ['%s;%s;%s;%s;%s%s' % (GAME, cls, label, mode, ' '.join('%s %d' % fr for fr in frames) or '-',
                                 (';' + ' '.join(groups)) if groups else '')
           for _g, cls, label, mode, frames, groups in rows]
    lines = keep + new
    head = [line for line in walks.OUT.read_text(encoding='utf-8').splitlines() if line.startswith('#')][:3]
    with open(walks.OUT, 'w', encoding='utf-8', newline='\n') as f:
        for line in head:
            f.write(line + '\n')
        if any(len(ln.split(';')) == 6 or ln.split(';')[3] == 'chain' for ln in lines):
            f.write(walks.LAYERED_HEAD)
        for line in lines:
            f.write(line + '\n')
    return len(new)


def splice_crops(rows, classes, addons):
    """The crops file with the rows of `classes` replaced by `rows`, and a src line per ADDON; the src lines of add-ons
    an earlier run named stay."""
    text = crops.OUT.read_text(encoding='utf-8')
    lines = text.splitlines()
    src = ['// src|%s|%s' % (GAME, a.rsplit('/', 1)[-1]) for a in addons]
    lines = [ln for ln in lines if ln not in src
             and (ln.startswith('//') or ln.split('|')[0].lower() not in classes)]
    last_src = max((i for i, ln in enumerate(lines) if ln.startswith('// src|')), default=1)
    lines = lines[:last_src + 1] + src + lines[last_src + 1:] + rows
    with open(crops.OUT, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    return len(rows)


def main(argv):
    if len(argv) < 3 or argv[0] not in {**games.GAMES, **games.BASES} or not os.path.exists(argv[1]):
        sys.exit(__doc__)
    base, log, addons = argv[0], argv[1], [a.replace('\\', '/') for a in argv[2:]]
    for a in addons:
        if not (games.TREE / a).exists():
            sys.exit('%s: no such archive under %s' % (a, games.TREE))

    classes = set()
    for a in addons:
        got = declared(games.TREE / a)
        print('%s: %d classes' % (a, len(got)))
        classes |= got

    # The stack as one game the generators read; GAMES is the dict both imported.
    games.GAMES[GAME] = {**games.GAMES, **games.BASES}[base] + addons

    got, report = walks.game_rows(GAME, log, walks.existing_rows())
    mine = [r for r in got if r[1].lower() in classes]
    for line in report:
        if line.split()[0].lower() in classes:
            print(line)
    print('walk rows: %d' % splice_walks(mine, classes))

    rows, _fill = crops.game_rows(GAME, log)
    mine = [r for r in rows if r.split('|')[0].lower() in classes]
    print('crop rows: %d (%d weapons)' % (splice_crops(mine, classes, addons), len({r.split('|')[0] for r in mine})))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
