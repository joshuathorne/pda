#!/usr/bin/env python3
"""Write pda_weapon_crops.txt: one ARMORY framing box per step of each weapon's in-hand loop, per game.
Input is, per game, the engine log of a run with `pda_dev 1` that opens ARMORY: PDA_TabArmory.ReportLoops prints a
`CROP <class> <step> <lump>...` line for every step of every page (PDA_WeaponView.Dump), and a step drawn from overlay
layers adds `LAYERS <class> <step> <group>...`: each frame's layers, LAYER:LUMP:DX:DY[:OPTS] joined by "+"
(tools/make_weapon_walks.py), whose union frames the step.
Usage: python tools/make_weapon_crops.py GAME=LOG [GAME=LOG ...]   (games: the keys of GAMES; pb first)
A row is keyed by class, step, the step's first frame with its size, and its last new frame; two games' weapons of
one class name keep their own.
"""

# PB weapon frames are screen canvases (median 421x200) with the weapon filling 14-24%; Brutal Doom Platinum's
# are canvases too. One box per step; per-frame boxes jitter, and a merged box fills 77.1% of the canvas.
# Without a row the PDA frames a step by its frames' rectangles (PDA_WeaponView.FramesRect), which a canvas fills.

import collections
import io
import math
import os
import re
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, 'E:/tmp/pylibs')

try:
    from PIL import Image, ImageFile
except ImportError:
    sys.exit('Pillow is needed to read pixels. It lives at E:/tmp/pylibs.')

# The engine reads a grAb chunk whose CRC is wrong (58 of BlooM's weapon frames, Sprites/Weapons/Blood); Pillow
# skips an ancillary chunk's CRC only with this set.
ImageFile.LOAD_TRUNCATED_IMAGES = True

ROOT = Path(__file__).resolve().parent.parent          # the mod
OUT = ROOT / 'pda_weapon_crops.txt'

sys.path.insert(0, str(ROOT / 'tools'))
from games import GAMES, TREE, filters_of, pk3_entries  # noqa: E402
from psprites import SCREEN, painted_x  # noqa: E402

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


def picture(raw):
    """(size, alpha bounds in the picture's own pixels or None, offset) of a PNG or a Doom-format patch; None when
    unreadable."""
    if raw[:4] == b'\x89PNG':
        im = Image.open(io.BytesIO(raw)).convert('RGBA')
        return im.size, im.getbbox(), grab_offset(raw)

    # Doom patch: width, height, left and top offset, then one post list per column (Heretic's and Hexen's WADs).
    if len(raw) < 8:
        return None
    w, h, ox, oy = struct.unpack_from('<hhhh', raw, 0)
    if w <= 0 or h <= 0 or w > 4096 or h > 4096 or len(raw) < 8 + 4 * w:
        return None
    x0 = y0 = 1 << 30
    x1 = y1 = -1
    for x, q in enumerate(struct.unpack_from('<%dI' % w, raw, 8)):
        posts = 0
        while q + 1 < len(raw) and raw[q] != 255 and posts < 256:
            top, ln = raw[q], raw[q + 1]
            if ln:
                x0, x1 = min(x0, x), max(x1, x + 1)
                y0, y1 = min(y0, top), max(y1, top + ln)
            q += ln + 4
            posts += 1
    return (w, h), (x0, y0, x1, y1) if x1 > 0 else None, (ox, oy)


def measure(entry, pictures):
    """(size, alpha bounds in anchor space or None, offset) of a sprite: a picture, or a TEXTURES composite laid out
    from pictures (Ashes builds its weapon frames so: Sprite CROWA0 of Graphics/crowbar patches)."""
    if callable(entry):
        got = picture(entry())
        if not got:
            return None
        size, bb, (ox, oy) = got
        return size, (bb[0] - ox, bb[1] - oy, bb[2] - ox, bb[3] - oy) if bb else None, (ox, oy)

    w, h, ox, oy, sx, sy, patches = entry
    box = composite_box(patches, pictures, 0)
    # Scaled pixels, as TexMan.GetScaledSize and GetScaledOffset give them (PDA_Viewport).
    bb = ((box[0] - ox) / sx, (box[1] - oy) / sy, (box[2] - ox) / sx, (box[3] - oy) / sy) if box else None
    return (round(w / sx), round(h / sy)), bb, (ox / sx, oy / sy)


def composite_box(patches, pictures, depth):
    """The painted pixels of a TEXTURES composite in its own pixels: each patch's alpha bounds at its place, mirrored
    with FlipX. A patch is a picture or another composite (Russian Overkill's CBLGA0 is CBRGA0 flipped, itself a
    composite)."""
    box = None
    for name, px, py, flip in patches:
        got = patch_box(name, pictures, depth)
        if not got:
            continue
        (pw, _ph), b = got
        if flip:
            b = (pw - b[2], b[1], pw - b[0], b[3])
        b = (px + b[0], py + b[1], px + b[2], py + b[3])
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return box


def keep_shadowed(idx, pictures, composites):
    """A TEXTURES sprite named after a sprite lump replaces it as the frame, while its patch of that name is still the
    lump (the rescale idiom: Guncaster's `Sprite "JEFSA0" { Patch "JEFSA0" }`, Textures.Weapons.txt). Keep each
    shadowed lump's reader as the picture of its name."""
    for name in composites:
        if callable(idx.get(name)):
            pictures.setdefault(name, idx[name])


def patch_box(name, pictures, depth):
    """(size, alpha bounds) of a patch in its own pixels, or None."""
    read = pictures.get(name)
    if callable(read):
        got = picture(read())
        return (got[0], got[1]) if got and got[1] else None
    if read and depth < 8:
        w, h, _ox, _oy, _sx, _sy, patches = read
        box = composite_box(patches, pictures, depth + 1)
        return ((w, h), box) if box else None
    return None


def textures_sprites(text):
    """name -> (w, h, offset x, offset y, xscale, yscale, [(patch, x, y, flipx)]) for each `Sprite` block of a TEXTURES
    lump."""
    out = {}
    # Commented definitions are none (Unseen Evil disables its SSG frames in a /* */ block, TEXTURES.weapons).
    text = re.sub(r'(?s)/\*.*?\*/', '', text)
    text = re.sub(r'//[^\n]*', '', text)
    head = re.compile(r'(?i)\bSprite\s+"?([^",\s]+)"?\s*,\s*(\d+)\s*,\s*(\d+)\s*\{')
    for m in head.finditer(text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {'{': 1, '}': -1}.get(text[i], 0)
            i += 1
        inner = text[m.end():i - 1]
        body = re.sub(r'\{[^{}]*\}', '', inner)     # a patch's own block holds no placement
        off = re.search(r'(?i)\bOffset\s+(-?\d+)\s*,\s*(-?\d+)', body)
        xs = re.search(r'(?i)\bXScale\s+([\d.]+)', body)
        ys = re.search(r'(?i)\bYScale\s+([\d.]+)', body)
        patches = [(os.path.splitext(os.path.basename(p))[0].upper(), int(x), int(y),
                    bool(re.search(r'(?i)\bFlipX\b', blk)))
                   for p, x, y, blk in re.findall(r'(?i)\bPatch\s+"?([^",\s]+)"?\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*(\{[^{}]*\})?',
                                                  inner)]
        out[m.group(1).upper()] = (int(m.group(2)), int(m.group(3)),
                                   int(off.group(1)) if off else 0, int(off.group(2)) if off else 0,
                                   float(xs.group(1)) if xs else 1.0, float(ys.group(1)) if ys else 1.0, patches)
    return out


def wad_sprites(path):
    """(sprites, pictures, composites) of a WAD: name -> bytes reader for the lumps between its sprite markers, for
    every lump, and its TEXTURES lump's Sprite definitions (Doom 64 Retribution rescales its weapon frames there)."""
    data = path.read_bytes()
    n, off = struct.unpack_from('<ii', data, 4)
    out, pictures, composites, inside = {}, {}, {}, False
    for i in range(n):
        pos, size, name = struct.unpack_from('<ii8s', data, off + 16 * i)
        name = name.rstrip(b'\0').decode('latin-1').upper()
        read = (lambda p=pos, s=size: data[p:p + s])
        if name in ('S_START', 'SS_START'):
            inside = True
        elif name in ('S_END', 'SS_END'):
            inside = False
        elif size > 0:
            pictures[name] = read
            if inside:
                out[name] = read
            elif name == 'TEXTURES':
                composites.update(textures_sprites(read().decode('latin-1')))
    return out, pictures, composites


def index_sprites(archives, filters):
    """(sprites, pictures): sprite name -> a bytes reader or a TEXTURES composite, and picture name -> bytes reader
    for composites' patches; basenames upper-cased without extension, the last archive winning. A pk3's sprites sit
    under sprites/ at any depth (Brutal Doom Platinum wraps its archive in one folder); a filter/<name>/ folder
    counts only for the game's `filters`, over the archive's own lumps; brightmaps carry no offset and are left out."""
    idx, pictures = {}, {}
    for rel in archives:
        p = TREE / rel
        if not p.exists():
            print(f'  MISSING archive {rel}')
            continue
        if p.suffix.lower() == '.wad':
            sprites, lumps, composites = wad_sprites(p)
            idx.update(sprites)
            pictures.update(lumps)
            keep_shadowed(idx, pictures, composites)
            idx.update(composites)
            continue
        z = zipfile.ZipFile(p)
        composites = {}
        for path, n in pk3_entries(z, filters):
            low = '/' + path.lower()
            if '/brightmaps/' in low:
                continue
            base = os.path.splitext(os.path.basename(path))[0].upper()
            read = (lambda z=z, n=n: z.read(n))
            # A file's lump name is its name to the last dot, cut to eight characters (filesystem.cpp:168-172):
            # Guncaster's Textures.Weapons.txt is a TEXTURES lump.
            if base[:8] == 'TEXTURES' and low.count('/') <= 2:
                composites.update(textures_sprites(z.read(n).decode('latin-1')))
            elif '/sprites/' in low:
                idx[base] = read
            else:
                pictures[base] = read
        keep_shadowed(idx, pictures, composites)
        idx.update(composites)
    # A TEXTURES patch may name a sprite lump (Guncaster's SGRGA0 is CYGHE0 over STRGA0) or another composite; a
    # picture of that name outside sprites/ comes first.
    for name, read in idx.items():
        pictures.setdefault(name, read)
    return idx, pictures


def read_dump(path):
    """class -> {step: [lump, ...]} from `CROP <class> <step> <lump> ...` lines."""
    out = {}
    for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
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


def read_layers(path):
    """class -> {step: [group, ...]} from `LAYERS <class> <step> <group> ...` lines."""
    out = {}
    for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0] == 'LAYERS':
            out.setdefault(parts[1], {})[parts[2]] = parts[3:]
    return out




def layer_frames(groups, idx, pictures):
    """(size, alpha bounds, offset) per layer of a step's groups, its bounds placed as PDA_Viewport.LayerRect
    places the layer: at DX, DY, scaled about that anchor, mirrored about x 160 with m, cut to SCREEN; None for an
    unread lump."""
    out = []
    for grp in groups:
        for tok in grp.split('+'):
            p = tok.split(':')
            if len(p) < 4:
                continue
            entry = idx.get(p[1].upper())
            got = None
            if entry:
                try:
                    got = measure(entry, pictures)
                except Exception:
                    got = None
            if not got:
                out.append(None)
                continue
            size, bb, off = got
            opts = p[4] if len(p) > 4 else ''
            sx = sy = 1.0
            m = re.search(r's([\d.]+)(?:/([\d.]+))?', opts)
            if m:
                sx = float(m.group(1)) / 100
                sy = float(m.group(2)) / 100 if m.group(2) else sx
            dx, dy = float(p[2]), float(p[3])
            if bb:
                flags = re.sub(r'[ts][\d./]+', '', opts)
                x0, x1 = painted_x(bb, size[0], off[0], dx, sx, 'm' in flags, 'f' in flags)
                bb = (x0, dy + sy * bb[1], x1, dy + sy * bb[3])
                bb = (max(bb[0], SCREEN[0]), max(bb[1], SCREEN[1]), min(bb[2], SCREEN[2]), min(bb[3], SCREEN[3]))
                if bb[2] <= bb[0] or bb[3] <= bb[1]:
                    bb = None
            out.append((size, bb, off))
    return out


def game_rows(game, log):
    """Rows `CLASS|STEP|x|y|w|h` and the fill report for one game."""
    idx, pictures = index_sprites(GAMES[game], filters_of(game))
    weapons = read_dump(log)
    layered = read_layers(log)
    print(f'  {game}: sprite lumps {len(idx)}, weapons in the dump {len(weapons)}')

    rows, canvases = [], {}
    missing = measured = 0

    for cls in sorted(weapons):
        for phase in sorted(weapons[cls]):
            frames, first = [], None
            groups = layered.get(cls, {}).get(phase)
            for lump in weapons[cls][phase]:
                if lump.upper() in SKIP:
                    continue
                entry = idx.get(lump.upper())
                got = None
                if entry:
                    try:
                        got = measure(entry, pictures)
                    except Exception:
                        got = None
                if not got:
                    missing += 1
                    continue
                measured += 1
                if not groups:
                    frames.append(got)
                if first is None and lump.upper() == weapons[cls][phase][0].upper():
                    first = got[0]
            # A layered step is framed by its layers; its key lumps still key the row.
            if groups:
                for got in layer_frames(groups, idx, pictures):
                    if got:
                        measured += 1
                        frames.append(got)
                    else:
                        missing += 1

            if not frames:
                continue

            canvas = collections.Counter(sz for sz, _, _ in frames).most_common(1)[0][0]
            cw, ch = canvas

            # Union over every frame in anchor space; cw/ch (modal canvas) feed only the fill report.
            box = None
            for sz, bb, off in frames:
                if not bb:
                    continue
                box = list(bb) if box is None else [min(box[0], bb[0]), min(box[1], bb[1]),
                                                    max(box[2], bb[2]), max(box[3], bb[3])]
            if box is None:
                continue        # chain has no visible pixels

            # Whole pixels, rounded outward: a scaled composite gives fractions.
            x, y = math.floor(box[0]), math.floor(box[1])
            w, h = math.ceil(box[2]) - x, math.ceil(box[3]) - y

            # Boxes under 2% of the canvas are dropped; a missing row frames the step by its frames' rectangles.
            if w * h < 0.02 * cw * ch:
                continue

            # The step's first frame with its size, and its last new frame, tell apart two games' weapons of one
            # class name (Ashes' and BlooM's SawedOff) and a step that goes on to other frames (Ashes Afterglow's
            # pumpaction2 alt-fire).
            if first is None:
                continue
            lumps = weapons[cls][phase]
            canvases[f'{cls} {phase}'] = (cw, ch, w, h)
            rows.append(f'{cls}|{phase}|{x}|{y}|{w}|{h}|{lumps[0].upper()}|{first[0]}|{first[1]}|{lumps[-1].upper()}')

    print(f'    frames measured {measured}, not found {missing}, rows {len(rows)}')
    return rows, canvases


def main(argv):
    pairs = [a.split('=', 1) for a in argv[1:]]
    if not pairs or any(len(p) != 2 or p[0] not in GAMES or not Path(p[1]).exists() for p in pairs):
        sys.exit('pass GAME=LOG pairs; games: ' + ', '.join(GAMES))

    print('make_weapon_crops')
    print('=' * 62)

    # Two games' steps that match on every key field (Ashes 1's and Afterglow's Ingram3) share one row: the
    # union of their boxes, so neither weapon is cut.
    order, boxes, canvases = [], {}, {}
    for game, log in pairs:
        got, fill = game_rows(game, log)
        for r in got:
            f = r.split('|')
            key = '|'.join(f[:2] + f[6:]).upper()
            x, y, w, h = (int(v) for v in f[2:6])
            if key not in boxes:
                order.append(key)
                boxes[key] = (f, x, y, x + w, y + h)
                continue
            g, x0, y0, x1, y1 = boxes[key]
            drift = max(abs(x - x0), abs(y - y0), abs(x + w - x1), abs(y + h - y1))
            if drift > 2:
                print(f'    {game}: {key} shares a row with an earlier game, {drift} px apart')
            boxes[key] = (g, min(x0, x), min(y0, y), max(x1, x + w), max(y1, y + h))
        canvases.update(fill)

    rows = []
    for key in order:
        f, x0, y0, x1, y1 = boxes[key]
        rows.append('|'.join(f[:2] + [str(x0), str(y0), str(x1 - x0), str(y1 - y0)] + f[6:]))

    # Build the full text before writing; opening for write truncates the old output.
    body = ['// GENERATED by tools/make_weapon_crops.py - DO NOT EDIT.', '//']
    for game, _ in pairs:
        body += ['// src|%s|%s' % (game, a.rsplit('/', 1)[-1]) for a in GAMES[game]]
    body += [
        '//',
        '// One framing box per step of a weapon\'s in-hand loop: the union of the',
        '// alpha bounds of the step\'s frames, in anchor space (PDA_Viewport).',
        '// STEP is PDA_WeaponView.StepKey: the state label, and ~SUB when the',
        '// page swaps sprites. Per-frame boxes make the weapon leap about.',
        '// FIRST is the step\'s first frame and FW, FH its size; LAST is the frame that first shows',
        '// last (the end of its CROP line). A row applies only to a step that matches all four.',
        '//',
        '// CLASS|STEP|x|y|w|h|FIRST|FW|FH|LAST',
    ]
    body += rows

    OUT.write_text('\n'.join(body) + '\n', encoding='utf-8')

    print(f'  rows written            {len(rows):6d}  ({len(set(r.split(chr(124))[0] for r in rows))} weapons)')
    print(f'  -> {OUT.relative_to(TREE)}')

    # Fill before cropping, lowest first.
    if canvases:
        gains = sorted(((w * h) / float(cw * ch), cls, cw, ch, w, h) for cls, (cw, ch, w, h) in canvases.items())
        print('\n  fill BEFORE the crop (subject area / canvas area):')
        for before, cls, cw, ch, w, h in gains[:6]:
            print(f'    {cls:24s} {cw}x{ch} -> {w}x{h}   {100*before:5.1f}%')
        print(f'  mean fill before the crop: {100*sum(g[0] for g in gains)/len(gains):.1f}%  (the crop makes it 100%)')

    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
