#!/usr/bin/env python3
"""Write pda_weapon_crops.txt: one ARMORY framing box per weapon phase, from frame alpha bounds.
Input is the frame dump printed by E:/tmp/crop_dump.ps1 (run it first).
Usage: python tools/make_weapon_crops.py [crop_dump.log]
"""

# PB weapon frames are screen canvases (median 421x200) with the weapon filling 14-24%.
# One box per phase; per-frame boxes jitter, and a merged box fills 77.1% of the canvas.

import collections
import io
import os
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, 'E:/tmp/pylibs')

try:
    from PIL import Image
except ImportError:
    sys.exit('Pillow is needed to read pixels. It lives at E:/tmp/pylibs.')

ROOT = Path(__file__).resolve().parent.parent          # the mod
TREE = ROOT.parent.parent.parent                       # E:\M.Doom
OUT = ROOT / 'pda_weapon_crops.txt'

# Load order; the last archive holding a lump wins.
ARCHIVES = [
    'Mods/Project Brutality/project_brutality-PB_Staging-11-1-26.pk3',
    'Addons/MONSTERS/PB/Monster-Pack-LOAD-BEFORE-GK-06-Oct-26.pk3',
    'Addons/GAMEPLAY/PB/GK_PB_Staging-11-1-26.pk3',
    'Addons/MONSTERS/PB/Monster-Pack-GK-Patch-LOAD-AFTER-GK-06-Oct-26.pk3',
]

# Invisible placeholder frame; excluded from the missing count.
SKIP = {'TNT1A0'}


def grab_offset(data):
    """Sprite offset from the PNG grAb chunk; frames in one chain differ in offset."""
    p = 8
    while p + 8 <= len(data):
        ln = struct.unpack('>I', data[p:p + 4])[0]
        typ = data[p + 4:p + 8]
        if typ == b'grAb':
            return struct.unpack('>ii', data[p + 8:p + 16])
        if typ == b'IDAT':
            break
        p += 12 + ln
    return (0, 0)


def index_sprites():
    """basename (upper, no extension) -> (zipfile, entry), last archive wins."""
    idx = {}
    for rel in ARCHIVES:
        p = TREE / rel
        if not p.exists():
            print(f'  MISSING archive {rel}')
            continue
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if not n.lower().endswith('.png'):
                continue
            base = os.path.splitext(os.path.basename(n))[0].upper()
            idx[base] = (z, n)
    return idx


def read_dump(path):
    """class -> {phase: [lump, ...]} from `CROP <class> <PHASE> <lump> ...` lines."""
    out = {}
    for line in Path(path).read_text(encoding='utf-8',
                                     errors='replace').splitlines():
        if not line.startswith('CROP '):
            continue
        parts = line.split()
        if len(parts) < 3 or parts[1] in ('begin', 'done'):
            continue
        cls, phase = parts[1], parts[2]
        if phase == 'NOCHAINS':
            out.setdefault(cls, {})
            continue
        out.setdefault(cls, {})[phase] = parts[3:]
    return out


def main(argv):
    dump = argv[1] if len(argv) > 1 else 'E:/tmp/crop_dump.log'

    if not Path(dump).exists():
        sys.exit(f'no dump at {dump} - run E:/tmp/crop_dump.ps1 first')

    print('make_weapon_crops')
    print('=' * 62)

    idx = index_sprites()
    print(f'  sprite lumps indexed    {len(idx):6d}')

    weapons = read_dump(dump)
    print(f'  weapons in the dump     {len(weapons):6d}')

    rows = []
    missing = 0
    measured = 0
    canvases = {}
    skipped = {}

    for cls in sorted(weapons):
        for phase in sorted(weapons[cls]):
            lumps = weapons[cls][phase]
            if not lumps:
                continue

            frames = []
            for lump in lumps:
                if lump.upper() in SKIP:
                    continue
                hit = idx.get(lump.upper())
                if not hit:
                    missing += 1
                    continue
                z, entry = hit
                try:
                    raw = z.read(entry)
                    im = Image.open(io.BytesIO(raw)).convert('RGBA')
                except Exception:
                    missing += 1
                    continue
                measured += 1

                # Anchor space (bbox minus offset), matching PDA_Viewport.
                ox, oy = grab_offset(raw)
                bb = im.getbbox()

                if bb:
                    bb = (bb[0] - ox, bb[1] - oy, bb[2] - ox, bb[3] - oy)

                frames.append((im.size, bb, (ox, oy)))

            if not frames:
                continue

            sizes = collections.Counter(sz for sz, _, _ in frames)
            canvas = sizes.most_common(1)[0][0]
            cw, ch = canvas

            if len(sizes) > 1:
                skipped[f'{cls} {phase}'] = sum(
                    n for sz, n in sizes.items() if sz != canvas)

            # Union over every frame in anchor space; cw/ch (modal canvas) feed only the fill report.
            box = None
            for sz, bb, off in frames:
                if not bb:
                    continue
                box = list(bb) if box is None else [
                    min(box[0], bb[0]), min(box[1], bb[1]),
                    max(box[2], bb[2]), max(box[3], bb[3])]

            if box is None:
                continue        # chain has no visible pixels

            x, y = box[0], box[1]
            w, h = box[2] - box[0], box[3] - box[1]

            # TRAVEL: first-to-last frame centre distance, % of the box. High travel plays
            # ping-pong (PDA_SpriteView.SetPingPong). Measured over 84 chains: 30 at <=6%,
            # the rest 10-46%; pda_view_return sets the threshold.
            ends = [bb for _sz, bb, _off in frames if bb]
            travel = 0

            if len(ends) >= 2:
                a, b = ends[0], ends[-1]
                dx = ((b[0] + b[2]) - (a[0] + a[2])) / 2.0
                dy = ((b[1] + b[3]) - (a[1] + a[3])) / 2.0
                travel = int(round(100.0 * (dx * dx + dy * dy) ** 0.5
                                   / max(1, max(w, h))))

            # Boxes under 2% of the canvas are dropped; a missing row means the whole texture.
            if w * h < 0.02 * cw * ch:
                continue

            canvases[f'{cls} {phase}'] = (cw, ch, w, h)
            rows.append(f'{cls}|{phase}|{x}|{y}|{w}|{h}|{travel}|{len(frames)}')

    # Build the full text before writing; opening for write truncates the old output.
    body = [
        '// GENERATED by tools/make_weapon_crops.py - DO NOT EDIT.',
        '//',
        # `src|` names each archive measured. Use `//`: CSH_GenLump.Read skips
        # `//` lines.
    ] + ['// src|%s' % a.rsplit('/', 1)[-1] for a in ARCHIVES] + [
        '//',
        '// One framing box per weapon: the UNION of the alpha bounds of every',
        '// frame the ARMORY card animates, in the texture\'s own pixels.',
        '//',
        '// Union, never per-frame: a weapon\'s own frames bbox to wildly',
        '// different rectangles and a per-frame crop makes it leap about while',
        '// the chain plays.',
        '//',
        '// TRAVEL is how far the subject ends from where it started, as a',
        '// percentage of the box; FRAMES is how many it took. Short and',
        '// travelling is a toggle and swings back - see pda_view_return.',
        '//',
        '// CLASS|PHASE|x|y|w|h|TRAVEL|FRAMES',
    ]
    body += rows

    OUT.write_text('\n'.join(body) + '\n', encoding='utf-8')

    print(f'  frames measured         {measured:6d}')
    print(f'  frames not found        {missing:6d}')
    print(f'  rows written            {len(rows):6d}'
          f'  ({len(set(r.split(chr(124))[0] for r in rows))} weapons)')
    print(f'  -> {OUT.relative_to(TREE)}')

    # Fill before cropping, lowest first.
    if canvases:
        gains = []
        for cls, (cw, ch, w, h) in canvases.items():
            before = (w * h) / float(cw * ch)
            gains.append((before, cls, cw, ch, w, h))
        gains.sort()
        print('\n  fill BEFORE the crop (subject area / canvas area):')
        for before, cls, cw, ch, w, h in gains[:6]:
            print(f'    {cls:24s} {cw}x{ch} -> {w}x{h}   {100*before:5.1f}%')
        avg = sum(g[0] for g in gains) / len(gains)
        print(f'  mean fill before the crop: {100*avg:.1f}%'
              '  (the crop makes it 100%)')

    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
