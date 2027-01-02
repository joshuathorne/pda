"""The games the PDA's generators read, each as the engine stacks its archives. Imported by make_weapon_crops.py
and make_game_facts.py; the GAMES keys other than pb are the words PDA_Presence.Game answers."""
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
    'bd21': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Brutal Doom/Brutal Doom 21.14.0/Brutal Doom v21.14.0.pk3'],
    'bdbe': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Brutal Doom/Brutal Doom Black 3.37/Brutal Doom Black Edition - v3.37.pk3'],
    'litdoom': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/LiTDoom/LiTDOOM 0.5 Beta.pk3'],
    'ashes1': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Ashes/freedoom2.wad', 'Mods/Ashes/Ashes2063Enriched2_23.pk3',
               'Mods/Ashes/Ashes2063EnrichedFDPatch.pk3'],
    'ashes2': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Ashes/freedoom2.wad', 'Mods/Ashes/AshesAfterglow1_10.pk3'],
    'bloom': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Bloom/Map/Bloom.pk3'],
    'chaos': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Total Chaos/totalchaos.pk3', 'Mods/Total Chaos/zd_extra.pk3'],
    'siren': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Siren/Siren - Episode One.pk3'],
    'bwolf': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Brutal Wolfenstein/Brutal Wolfenstein 7.0 - Final.pk3'],
    'd64ue': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Doom 64 - Unseen Evil/D64UnseenEvil-v1.0.3.pk3'],
    'd64rtr': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Doom 64 - Retribution/D64RTR[v1.5].WAD',
               'Mods/Doom 64 - Retribution/D64RTR_BRIGHTMAPS.PK3'],
    'gsouls': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/The Golden Souls/GoldenSouls_Remastered_V1.0_hotfix.pk3'],
    'doom3': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Doom III/D3.pk3'],
    'rust': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Doom - Legacy of Rust/legacy_of_rust.wad',
             'Mods/Doom - Legacy of Rust/legacy_of_rust_res.wad', 'Mods/Doom - Legacy of Rust/legacy_of_rust_weap.wad'],
    # The Doom 2016 family, as roms/D4*.zdl load them. D4D's last archive lets UZDoom 5 run it.
    'd4d': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/D4D - Doom For Doom/1-MC_Utility.pk3',
            'Mods/D4D - Doom For Doom/2-D4DResources.pk3', 'Mods/D4D - Doom For Doom/3-D4D.pk3',
            'Mods/D4D - Doom For Doom/d4d_uzdoom5.pk3'],
    'embers': ['Source Ports/DOOM2.WAD', WIDE] + ['Mods/D4E - Doom 4 - Embers of Armageddon Eternal/' + a for a in (
        'EOA Assets.pk3', 'EOA Code.pk3', 'ACES.pk3', 'nashgoreFix.pk3', 'STR_EOA_D4_Monsters_v1_6_eoa_1.9_fix.pk3')],
    'foretold': ['Source Ports/DOOM2.WAD', WIDE] + ['Mods/D4T - Doom 4 - Death Foretold 2.0/' + a for a in (
        'D4Tv2.5BFGEdition.pk3', 'D4T-DESlayerVoice.pk3', 'D4T-GloryKillD4DIndicator.pk3',
        'D4Tv21-Weapons-BrightmapsV2.pk3', 'D4TVanillaMonstersSkin.pk3')],
    'titan': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/D4T - Doom 4 - Titan/titan_base.pk3',
              'Mods/D4T - Doom 4 - Titan/titan_640p.pk3'],
    'argent': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/D4A - Doom 4 - Argent/Argent.pk3'],
    'zion': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/D4Z - Doom 4 - Zion/ZION_HD.pk3'],
    'd4v': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/D4V - Doom 4  - Vanilla/D4V2.wad',
            'Mods/D4V - Doom 4  - Vanilla/BTSX1D4V.wad', 'Mods/D4V - Doom 4  - Vanilla/BTSX2D4V.wad'],
    # Weapon mods over Doom II, as roms/Doom - <name>.zdl load them; each pk3 is cut from Repos/ by
    # zipping the repo's tree at the named commit, less .git and its build scripts.
    'ro': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Russian Overkill/russian-overkill-c984fe7d.pk3'],
    'guncaster': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Guncaster/the-guncaster-5f44fc75.pk3'],
    'trailblazer': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Trailblazer/the-trailblazer-a7b7d68a.pk3'],
    'painslayer': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Painslayer/painslayer-a6e338d4.pk3'],
    'metadoom': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/MetaDoom/metadoom-dev-638444f1.pk3'],
    'hd': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Hideous Destructor/hideousdestructor-2e4e6867.pk3'],
    'bdoom': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Beautiful Doom/beautiful-doom-96fcd0ce.pk3'],
    # Project MSX with its two Enemies-only packs and Project Malice, the user's own load order.
    'msx': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Project MSX + Project Malice/projectmsx_v0.2a.pk3', 'Mods/Project MSX + Project Malice/projectMSXEnemiesonly_edit_v2.pk3',
            'Mods/Project MSX + Project Malice/projectMSXEnemiesonly_extramonsterscompatibility_v1.pk3', 'Mods/Project MSX + Project Malice/Project-Malice-Update-5.pk3'],
    # Pandemonia with its Anarchy, Insurrection and Renovation add-ons, as roms/Doom - Pandemonia.zdl loads them (GZDoom 4.12.2).
    'pand': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Pandemonia/Pandemonia-v2.5.4.2.pk3', 'Mods/Pandemonia/Pand-Anarchy-Weapons-v1.3.3.pk3',
             'Mods/Pandemonia/Pand-Anarchy-Monsters-v1.3.3.pk3', 'Mods/Pandemonia/Pand-Insurrection-v1.4.0.3.pk3', 'Mods/Pandemonia/Pand-Renovation-v0.1.pk3'],
}

# Stacks an add-on loads over in place of a game's own, as make_addon_rows.py's BASE; none is a game word.
# pb_staging: Project Brutality Extended loads only on a PB that declares the add-on equipment slots (PB 958633162,
# 2026-12-23: equipmentCard.getdestSlot), newer than pb's; this pk3 holds PB_Staging 41f451ebc.
BASES = {
    'pb_staging': ['Source Ports/DOOM2.WAD', WIDE, 'Mods/Project Brutality/Project_Brutality-PB_Staging-12-31-2026.pk3'],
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
    then each filter/<name>/ folder of `filters` from least to most specific, its prefix stripped. Within each, the
    engine's order: paths sorted lower-cased (resourcefile.cpp:375-376), so of two files with one lump name the
    later path wins (Siren's SPISTOL/PISTA0.png over SPISTOL/EMPTY/PISTA0.png)."""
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
    return [(path, n) for _rank, path, n in sorted(ranked, key=lambda r: (r[0], r[1].lower()))]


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
