# Handoff: ARMORY rework, and the conversions audit next

Read first: `pda/CLAUDE.md` (section ARMORY), then this file. `pack.py` skips this file; it does not ship.

## Next task

Find out whether ARMORY and EQUIPMENT show valid data on the total conversions, and fix what is wrong.

The user asked: "When we display their armories or equipment, are we showing valid data?" Nothing has been checked on a conversion since the ARMORY rework below. Answer with evidence from live photos, not from reading code.

1. Confirm the staged builds installed (Install state below).
2. Photograph ARMORY and EQUIPMENT in each conversion: `E:/tmp/pda_audit.ps1` (and `pda_audit2.ps1`). Profiles: `roms/Brutal Doom Platinum 4.0-alpha.zdl` (UZDoom 5); Ashes, Heretic, Hexen, Total Chaos and BlooM per memory `pb-over-conversions` and `arcade-hexen-bloom`. Leave Corruption Cards and mk-champions out of every test launch.
3. Check every figure on every card against that game's source: weapon name, pickup picture, AMMO, ALT AMMO, MAGAZINE, PER SHOT, KNOCKBACK, flags, the Action - Key pairs, and the IN HAND loop.
4. List each wrong or misleading figure per game. Sort each into a general rule (code in `CSH_Armory` / `CSH_Kit`) or a per-game fact (data). Show the user the list before building fixes.

## What a card shows on a conversion

PB weapons get three layers; every other game gets only the first.

| Layer | Source | On conversions |
|---|---|---|
| 1. Runtime facts | Weapon defaults and own states, read live (`CSH_Armory.SpecFor`, `ButtonsOf`, `OwnLabel`) | Yes |
| 2. PB's own names | `tools/make_equipment.py` over the PB pk3: wheel faces, Weapon Special toggle strings, akimbo, whole-wheel gates | No |
| 3. Hand facts | `tools/armory_hand.txt` (notes, keys, gates, pages, figures), locked to PB state hashes in `armory_hand.lock` | No |

Layer 1 figures that are inferences, and can mislead on a conversion:

| Figure | Rule | Failure seen |
|---|---|---|
| AMMO | `AmmoType1` tag, else class name; EQUIPMENT names untagged items from the pickup message (`PDA_Monsters.ItemNameOf`), ARMORY does not | Brutal Doom Platinum axe: AXECOUNTER, a counter |
| MAGAZINE | Untagged `AmmoType2` on a weapon with its own `Reload` | PB Unmaker soul meter read 600 before the `Reload` rule |
| PER SHOT | `AmmoUse1` | PB chainsaw: 3, though sawing spends none; hidden by a hand `figure` line |
| Alt-fire / Zoom / Modes pairs | The weapon declares `AltFire` / `Zoom` / `WeaponSpecial` itself | A state that does nothing shows a dead key (PB axe, MG42, Zorch rifle; hidden by hand). Alt-fire done by an overlay shows no key (PB grenade launcher) |
| Pickup picture | `AltHUDIcon`, else the Spawn frame (`PDA_SpriteFrame.Pickup`) | Brutal Doom Platinum fists: a medkit. PB fists: a kukri, which is PB's own icon (its weapon menu shows it) |
| IN HAND loop | `PDA_WeaponView` walks the weapon's own states; a step a loaded gun plays past a jump comes from `pda_weapon_walks.txt` (`make_weapon_walks.py`); framing boxes per game (`pda_weapon_crops.txt`), else the union of the step's frame rectangles | Overlays (akimbo, dual wield) never draw. Total Chaos weapons have no sprites (MD3). DEHACKED-edited states are outside the walk generator (Legacy of Rust's plasma rifle and BFG) |

EQUIPMENT, untouched in this session: with PB over Ashes it shows PB's kit only (`BuildKit` non-empty skips `BuildBase`); Brutal Doom Platinum's counters and magazines are unhandled (memory `brutal-doom-platinum-compat`).

Per-game data: `make_weapon_crops.py` reads every game in `tools/games.py`, and a crop row applies where its frame names and sizes match what the engine loaded. `tools/armory_games.txt` holds each conversion's hand facts (`make_game_facts.py`, locked like `armory_hand.txt`); `armory_hand.txt` stays PB's.

## Built this session

All in `Addons/CUSTOM/pda` unless noted. Details: `pda/CLAUDE.md` ARMORY, and memories `armory-alt-coverage`, `arcade-attacks-canceled`.

| Change | Where |
|---|---|
| Cards: pages PICKUP (only with a floor pickup), IN HAND, one per mode PB draws differently, UPGRADE | `screens/tabarmory.txt` |
| IN HAND loop: held, fired, alt-fired (+ `Zoomout`), reloaded; camera eases between per-step crops | `widgets/weaponview.txt` (`PDA_WeaponView`, replaces the old phase pager) |
| Facts: Action - Key pairs, modes by group (KEYS, FIRE, ALT, AKIMBO, PART, RELOAD, OTHER), notes; mode-specific lines under their mode row (`mode:` in WHEN) | `tabarmory.txt`, `integrations/arcade/weapons.txt` |
| Long cards widen the facts column, then scroll (wheel over it, PgUp/PgDn) | `tabarmory.txt` (`FactsFit`, `PDA_Scroll`) |
| Generator: comments stripped, braceless-gate bug fixed, toggles from printed strings, hand table with drift lock, name checks against keyconf/cvarinfo | `tools/make_equipment.py`, `tools/armory_hand.txt`, `.lock` |
| Crops keyed by loop step, first frame with its size, and last new frame; reads `sprites/` (brightmaps had been measured), WAD sprite markers, TEXTURES composites, `game_widescreen_gfx.pk3` and `filter/` folders | `tools/make_weapon_crops.py` |
| Thermal's scope and palette keys under the heavy DMR's Sniper Mode; a line while `thv_scope` is off | `armory_hand.txt`, `PDA_Presence.Thermal` |
| UPGRADE honors Unlock All; caption FITTED / NOT FITTED | `tabarmory.txt` |
| Results stat ATTACKS CANCELED (a count, summary field 28); damage denied and biggest save removed | `joshs_arcade_doom/csh_classes/score.txt`, `core.txt`; `shell/gridtab.txt`, `integrations/arcade/data.txt` |

Proofs on record: both mods compile clean; the PB profile compiles at its 9-error baseline; `engine_matrix.py` passes on all nine engines; every PDA and arcade audit passes; the drift lock and the name check fail when seeded; live photos of all 29 PB weapons (`E:/tmp/armory_alt/sheets/`).

## Install state

The player's game was open, so the last builds are staged:

| Staged | Target | Backup |
|---|---|---|
| `E:/tmp/staged/pda.pk3` | `Addons/GAMEPLAY/pda.pk3` | `E:/tmp/pda.pk3.before-attacks-canceled` |
| `E:/tmp/staged/joshs_arcade_doom.pk3` | `Addons/GAMEPLAY/joshs_arcade_doom.pk3` | `E:/tmp/joshs_arcade_doom.pk3.before-attacks-canceled` |

`pda.pk3` is installed (hash verified). `joshs_arcade_doom.pk3` is not: `File.Replace` failed twice with "being used by another process" after the game closed, with no engine naming it. A `python` process started 14:08 that this session did not launch was running; it may hold the archive. Once nothing holds it, rerun:

`powershell -File E:/tmp/install_on_exit.ps1 -Staged E:/tmp/staged/joshs_arcade_doom.pk3 -Target E:/M.Doom/Addons/GAMEPLAY/joshs_arcade_doom.pk3 -Backup E:/tmp/joshs_arcade_doom.pk3.before-attacks-canceled`

Then confirm the staged hash equals the target. Until then the pair is mismatched but safe: the new PDA reads field 28 only when present, so the results screen shows no cancel figure.

## Open items

| Item | State |
|---|---|
| ATTACKS CANCELED on screen | Unseen. The probe `E:/tmp/armory_alt/probe2` (runner `pb3.ps1`) ends MAP01 at 4 s; the intermission is skipped, then the engine exits by itself about a minute later, on the installed pk3s too, after printing `f 2`. Find the cause before trusting an early-exit probe |
| IN HAND camera pull-back | The user has not judged it. Levers: cap the pull-back, slow `EASE_TICS`, or one frame for hold, fire and alt-fire |
| Akimbo and the carbine's 3x scope | Not previewable: PB draws them on overlay layers |
| Upgrade finds | None are recorded; UPGRADE shows the art only while carried or with Unlock All |

## Tools

| Tool | Use |
|---|---|
| `E:/tmp/armory_alt/probe` + `pb.ps1 -Out NAME -Cfg FILE` | ARMORY photos on the PB stack. Cvars: `aa_list "i,j"` (shelf indices), `aa_views`, `aa_burst`, `aa_gap`, `aa_scroll` (PgDn presses). Set `pda_unlock_all 1` to see every entry |
| `E:/tmp/armory_alt/sheet.py DIR W OUT [VIEWS BURST]` | Contact sheet of one weapon's shots (Pillow at `E:/tmp/pylibs`) |
| `pda_dev 1` run that opens ARMORY | Prints `armory loop` lines per page and the `CROP` lines `make_weapon_crops.py LOG` reads |
| `E:/tmp/armory_alt/pbscan.py` | Static scan of PB weapons' inputs and printed mode strings |

## Rules learned the hard way

- PB's source files are CRLF; a regex `$` misses `\r`.
- In a ZScript code line, `Actor proj = ...` looks like a class header to a naive splitter.
- DECORATE reads states with escapes off: `"\"` and `"[\"` are frame strings, and an escape-aware comment stripper runs on past them.
- A mod's archive can hold dead script copies (Brutal Wolfenstein's `source/unused/texts/TRENCHGUN.txt`); read only what the root DECORATE and ZSCRIPT include, and an `#include` may name a root lump by its short name (Golden Souls' `#include DEC_ITEM`).
- Labels written back to back share one body.
- The Bash tool collapses backslashes inside heredocs: write Python patches with the Write tool.
- `PDA_Text.Snap` rounds small shrink steps back on pixel faces, so shrinking type to fit does nothing there.
- A file that uses `PDA_Scroll` must fill through `PDA_Clip.Fill`.
- Ask the user before acting on a reading of an ambiguous request. They chose a count over a renamed damage total when shown the difference.
