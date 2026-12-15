"""The games the PDA's generators read, each as the engine stacks its archives. Imported by make_weapon_crops.py
and make_game_facts.py; the GAMES keys other than pb are the words PDA_Presence.Game answers."""
import os
import zipfile
from pathlib import Path

TREE = Path(__file__).resolve().parent.parent.parent.parent.parent      # E:\M.Doom

ENGINE = 'Source Ports/UZDoom 5.0.3/uzdoom.pk3'

# Each game's archives in load order, as the engine adds them: the IWAD, then its widescreen weapon frames
# (game_widescreen_gfx.pk3, filter/heretic, filter/hexen, filter/doom.id.doom2), then the mods. The last archive
# holding a lump wins.
WIDE = 'Source Ports/UZDoom 5.0.3/game_widescreen_gfx.pk3'
GAMES = {
    'pb': [
        'Source Ports/DOOM2.WAD', WIDE,
        'Mods/Project Brutality/project_brutality-PB_Staging-11-1-26.pk3',
        'Addons/MONSTERS/PB/Monster-Pack-LOAD-BEFORE-GK-06-Oct-26.pk3',
        'Addons/GAMEPLAY/PB/GK_PB_Staging-11-1-26.pk3',
        'Addons/MONSTERS/PB/Monster-Pack-GK-Patch-LOAD-AFTER-GK-06-Oct-26.pk3',
    ],
    'heretic': ['Source Ports/HERETIC.WAD', WIDE],
    'hexen': ['Source Ports/HEXEN.WAD', WIDE],
    'bdp4': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Brutal Doom/Brutal Doom - Platinum 4/BrutalDoomPlatinum 4.0 - alpha.pk3'],
    'ashes1': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Ashes/freedoom2.wad', 'Mods/Ashes/Ashes2063Enriched2_23.pk3',
               'Mods/Ashes/Ashes2063EnrichedFDPatch.pk3'],
    'ashes2': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Ashes/freedoom2.wad', 'Mods/Ashes/AshesAfterglow1_10.pk3'],
    'bloom': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Bloom/Map/Bloom.pk3'],
    'chaos': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Total Chaos/totalchaos.pk3', 'Mods/Total Chaos/zd_extra.pk3'],
}

# A pk3's filter/<name>/ folders a game reads, least specific first; a later one overrides within its archive.
# The names are game-<Game> and the dotted prefixes of the IWAD's Autoname (game_support.pk3 iwadinfo.txt:
# doom2.wad doom.id.doom2.commercial, heretic.wad heretic.heretic, hexen.wad hexen.hexen).
DOOM2_FILTERS = ['game-doom', 'doom', 'doom.id', 'doom.id.doom2', 'doom.id.doom2.commercial']
FILTERS = {
    'heretic': ['game-heretic', 'heretic', 'heretic.heretic'],
    'hexen': ['game-hexen', 'hexen', 'hexen.hexen'],
}


def filters_of(game):
    return FILTERS.get(game, DOOM2_FILTERS)


def pk3_entries(z, filters):
    """(path, entry) for each file of an open pk3 the game reads, in override order: the archive's root first,
    then each filter/<name>/ folder of `filters` from least to most specific, its prefix stripped."""
    ranked = []
    for n in z.namelist():
        if n.endswith('/'):
            continue
        path, rank = n, 0
        if n.lower().startswith('filter/'):
            parts = n.split('/', 2)
            if len(parts) < 3 or parts[1].lower() not in filters:
                continue
            path, rank = parts[2], 1 + filters.index(parts[1].lower())
        ranked.append((rank, path, n))
    return [(path, n) for _rank, path, n in sorted(ranked, key=lambda r: r[0])]


def archives(game, engine=False):
    """Existing archive paths of a game in load order; with `engine`, the engine's own pk3 first (Heretic's and
    Hexen's classes live there)."""
    out = []
    for rel in ([ENGINE] if engine else []) + GAMES[game]:
        p = TREE / rel
        if p.exists():
            out.append(p)
        else:
            print(f'  MISSING archive {rel}')
    return out
