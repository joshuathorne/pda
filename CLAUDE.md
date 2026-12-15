# PDA maintainer instructions

Scope: editing the PDA itself (`Addons/CUSTOM/pda`, shipped as `Addons/GAMEPLAY/pda.pk3`).
Contributor protocols for other mods are in `../pda_themes/DEVELOPING.md` and `../pda_themes/docs/`; reference material is in `README.md`.

Sections Pre-implementation gate through Working principles are shared by the CLAUDE.md files of `joshs_arcade_doom`, `parry`, `pda`, `satans_recall` and `thermal`; change them in all five.

## Pre-implementation gate

Read the source before hooking any engine API, damage type, actor field, event, cvar, menu class or another mod's class. Cite it in the comment: engine sources by file:line, mod sources by file and symbol.

| Source | Location (under `E:/M.Doom`) |
|---|---|
| Engine ZScript and C++ | `Repos/VkDoom`, `Repos/gzdoom-rt` |
| Project Brutality | `Repos/Project_Brutality` |
| GloryKills | `Repos/glorykills` (damage-type table in its `AGENTS.md`) |
| The player's engine: shipped ZScript, MENUDEF and strings; option rows differ from the repos | `Source Ports/UZDoom 5.0.3/uzdoom.pk3` |
| Shipped builds, which can differ from the repos | `Addons/GAMEPLAY/*.pk3` |
| Other mods in this tree | `Addons/CUSTOM/<mod>` |

Both engine repos approximate UZDoom 5.0.3 and lack its own APIs, such as `AllEpisodes`/`AllSkills`.

Skip the gate only for edits confined to this mod's own logic that touch no engine or cross-mod surface.

Behavior the name does not predict:

- `WorldThingDied` sets only `Thing` and `Inflictor`; `e.DamageType` is always empty there (`events.cpp:1756-1767`).
- A bullet puff spawns at `trace.HitPos`, on the hitbox cylinder (VkDoom `p_map.cpp:4906-4927`).
- `A_Die` passes a null source and inflictor (VkDoom `actor.zs:1061-1064`).
- PB's acid damage type is `Disintegrate` (`Repos/Project_Brutality`).

## Post-implementation gate

A clean compile proves only that the archive loads. Ship every change with one of these proofs, stated to the user:

1. Citation: the source line that settles the behavior.
2. Measurement: numbers from a script or a live run, with a control.
3. Readout: a debug cvar that prints what the code sees. Add one whenever a feature depends on another mod's data.

With none of the three, report the feature as unverified.

Verify the edit landed:

- Assert each replacement anchor exists before replacing.
- After patching, grep for what you added and for what you removed.
- After a structural edit, check brace balance and the file head.
- Report success only from a script that can fail.

## Compile loop

Run from `E:/M.Doom`; relative paths resolve only there.

```bash
"Source Ports/UZDoom 5.0.3/uzdoom.exe" -iwad "Source Ports/DOOM2.WAD" \
  -file "Addons/CUSTOM/<mod>" -norun -nosound -config "E:/tmp/scratch.ini" -stdout
```

- Exit 1337 is clean (`d_main.cpp:3571`); the shell sees its low byte, 57. Exit 127 is script errors, with file and line.
- A mod directory loads directly; iterate without packing. Standalone baseline: 0 errors.
- Then compile a profile: `bash E:/tmp/zdl_compile.sh "roms/<profile>.zdl" E:/tmp/<name>.log [Addons/CUSTOM/<mod> ...]`. Each mod directory takes its pk3's place in the load order. It prints the exit code, the script errors outside the baseline, and the log's tail on an unclean exit.
- Stack baseline: 9 script errors and 5 warnings from other archives (8 in `droplets_1.3.1.pk3:decorate.txt`, 1 PB `"translation" line 1`). Treat any other error as caused by the edit.
- `-norun` never fires `WorldLoaded`. Anything that draws or self-tests needs a live run.

## Prohibitions

ZScript:

- Never use a reserved word as a variable or method name. Keywords match case-insensitively: `Case()`, `States`, `Class`, `Const`, `Replaces`, `until` and a local `stop` break the parse (measured).
- Never assign to a variable named after a type (`name`, `color`, `sound`, `state`, `vector2`, `class`). `name = x;` parses as a declaration and fails with `Unexpected '='`; declaring and reading it compile clean.
- Never give a method and a field, or a local and a `static const` array, names that differ only in case. The error points at the other declaration.
- Never read a `static const` array inside a `static` function; it fails with `Unknown identifier` or `Numeric type expected`. Use a `switch` that returns each element.
- Qualify every `static` in a non-Actor class: `clearscope static` for pure helpers, `play static` for anything that spawns or touches handlers. ui scope reads play state and never writes it.
- Never pass a runtime-chosen label to `FindState`; a `StateLabel` resolves at compile time. Use `FindStateByString` (`actor.zs:823-824`).
- Never push into another class's `Array<>` field. Add a static push helper to the owning class.
- Register every `EventHandler` in the mod's MAPINFO `AddEventHandlers`; an unregistered one compiles clean and never runs.
- Null-check `player.ReadyWeapon` and every other pointer before dereferencing.
- Bounds-check every array index derived from a cvar; the console can set any value and an out-of-range read aborts the VM.
- Return "missing" and "legitimately zero" as distinct values on any path a caller branches on.

Cross-mod:

- Never name another mod's class in ZScript, as a cast or as `FindInventory("Literal")`; a literal converts to `class<Inventory>` at compile time (`actor.zs:921`) and the mod then fails to load without it. Hold the name in a variable, resolve it at runtime, or go through a cvar or `ServiceIterator.Find` (`engine/service.zs:129-135`).
- Reference art and sounds by full path with extension. A bare name resolves through the 8-character lump name and can hit another file (`filesystem.cpp:114-172`); a name containing `/` bypasses truncation (`texturemanager.cpp:244-250`). A `Patch` line in `TEXTURES` takes a bare lump name.
- Never edit generated assets. Edit the generator in `tools/` and rerun it.

Cvars and config:

- Never modify `Game_Config/project_brutality.ini` without telling the user. It is the player's live config; the engine rewrites it on exit, so check `Get-Process uzdoom` first and keep a backup.
- Rename a cvar in one pass: grep `^oldname` in `Game_Config/project_brutality.ini` and migrate the key, then grep every archive in the tree, pk3s included, for `FindCVar('oldname')`. A cross-archive `FindCVar` is a string no compiler checks; the reader gets null (`csh_cancel_aim`, declared by parry, read by `joshs_arcade_doom/csh_classes/threat.txt`).

Environment:

- No git actions unless asked.
- Scratch goes to `E:/tmp`; never write to `C:`. Python tools live in `E:/tmp/pylibs`. Run Python from a cwd other than `E:/tmp`, where `inspect.py` shadows the stdlib.

## Working principles

- Keep no shims, aliases, dead re-exports or `// removed` markers. Delete every trace of a removed thing, and delete dead code when you touch it.
- Comments are short, present tense and instructive: state what the code is, and cite the source for a non-obvious reason.
- Fix every pre-existing bug you find.
- Finish whatever you touch; ship no temporary fix.
- Tune in cvars: every tunable number lives once in `cvarinfo.txt`. A hardcoded balance number or a literal fallback beside a cvar read is a defect.
- A player setting is whether a feature runs, where it sits on screen, how loud it is, and which reward the player picks; it gets a menu entry. Every other number is a design constant and stays out of the menu. `joshs_arcade_doom/tools/audit_dials.py` enforces the split both ways.
- Express player-facing values in player terms: seconds (35 tics = 1 s), percent, map units with a sense of scale.
- Treat presentation feedback ("unreadable", "too noisy") as a defect report; look for the cause in layout or effect caps before changing sizes or colors.
- Re-measure a cataloged number before relying on it.

## PDA compile

Proof readouts: `pda_dev 1` and `temporal_dev 1`.

Single archive: the Compile loop command.

Full player profile, with the PDA and Arcade source trees in place of their pk3s:

```bash
bash E:/tmp/zdl_compile.sh "roms/Project Brutality.zdl" E:/tmp/<name>.log Addons/CUSTOM/pda Addons/CUSTOM/joshs_arcade_doom
```

- A class failure prints no "Script error": read the log tail the script prints on an unclean exit, and grep the log for the error strings in `../pda_themes/DEVELOPING.md` Checks.

## Packing

The stack loads the pk3. A source edit has no effect in game until packed.

```bash
cd E:/M.Doom
python Addons/CUSTOM/pda/tools/pack.py Addons/CUSTOM/pda Addons/GAMEPLAY/pda.pk3.new
```

- Diff the `.new` against the live pk3, back up the live one, then rename over it.
- Never pack while the engine might launch.
- `pack.py` skips `.git`, `tools/`, `__pycache__`, `.ruff_cache`, `.gitignore`, `.gitattributes`, and every `.md` except `README.md`, `DEVELOPING.md` and those in `docs/` (`tools/pack.py`, `SKIP_DIRS`, `SKIP_FILES`, `KEEP_DOCS`). `credits.txt` ships; it carries the Font Awesome attribution.
- If a compile error appears in a file you did not edit, check its mtime: another session may be editing the tree. Then pack only your files: copy the installed pk3 and replace your files in the copy.

## Audits

Run from `Addons/CUSTOM/pda`. All must exit 0 before shipping.

| Command | Enforces |
|---|---|
| `python tools/audit_discipline.py [script dir]` | The house rules below: color, font, canvas, clip, fill. Also a scope qualifier on every static outside an Actor class, and a statnum on every `ThinkerIterator`. A new engine base class must be filed in `ENGINE_ACTOR` or `ENGINE_OBJECT`. `--selftest` seeds each color and font form. |
| `python tools/audit_docs.py` | Every `PDA_X.Member(` and bound-local `.Member(` in the ```` ```zscript ```` blocks of `../pda_themes/DEVELOPING.md` and `../pda_themes/docs/` exists and takes no extra arguments. Missing required arguments go undetected. Fails if a guide is missing. |
| `python tools/audit_case_collisions.py [roots...]` | No identifiers in one class that differ only in case (`Attempt to redefine`), and no local that shadows a parameter of its method. Default root `pda_classes/`; pass `../yourmod` to check a consumer. |
| `python tools/audit_enginechrome.py [script dir]` | The engine back button never draws over the device; bans `OpenTextEnter`/`StartMessage` and the engine menus and commands that open a message box (`PROMPT_MENUS`, `PROMPT_CMDS`); no PDA menu chains `Super.Drawer()` |
| `python tools/audit_art_names.py [mod dir]` | Every art reference is a full path, so 8-char lump-name collisions are inert |
| `python tools/audit_temporal.py` | `temporal_autosave` is the one archived `temporal_` cvar and its only menu row; every preset number exists as a `_rarely`/`_normal`/`_often` triple and the handler reads every constant; every `TT_` string resolves; the README Autosave preset table matches `cvarinfo.txt` |
| `python tools/audit_mapname_copies.py` | The code the arcade carries a copy of matches: the shared blocks of `mapname.txt` and `monsters.txt`, and the shared functions of `engine/caps.txt` |
| `python tools/audit_enginetier.py [mod dirs...]` | UZDoom 5 code stays inside its compile gate. `--selftest` seeds a violation of each rule and fails if one goes undetected. |
| `python tools/engine_matrix.py [mod dir]` | The mod loads on every engine from GZDoom 4.12.2 up, with the gate's positive and negative controls (Engine requirement). `--before`/`--after` add archives to the load: pass `--after ../hud_arranger ../pda_themes` whenever the tab, page, skin, chrome or input classes change. |

`audit_temporal.py` parses `README.md` from `## Autosave` to the next `## ` and matches the preset table's row labels Progress per save, Time between saves, Calm first, Lowest health, Wait after keys, switches (`tools/audit_temporal.py`, `ROWS`). Renaming that heading or those labels requires editing `ROWS`.

Cross-mod gates live in `joshs_arcade_doom/tools`; run them from `Addons/CUSTOM/pda`:

| Command | Enforces |
|---|---|
| `python ../joshs_arcade_doom/tools/audit_comments.py` | Essay-comment budget per mod (`BUDGET`) |
| `python ../joshs_arcade_doom/tools/audit_dials.py .` | The menu names exactly the player settings (`PDA`), and each is archived |
| `python ../joshs_arcade_doom/tools/audit_dependencies.py .` | No compile-time reference to a foreign class or an undeclared cvar in any file `zscript.txt` includes. It checks `is`, casts, `new`, inheritance, generics, declared types and static calls. Engine names come from `uzdoom.pk3`; a cast or static call to a foreign class whose name is also an engine word goes undetected. |

## House rules

| Rule | Exempt files (`tools/audit_discipline.py`, `COLOR_OK`, `FONT_OK`, `CANVAS_OK`, `CLIP_OK`) |
|---|---|
| Colors come only from `PDA_Skin` roles; no `Color(...)` or hex literal elsewhere | `skin.txt`, `keycap.txt` (pad buttons), `skinservice.txt` (parser), `tabmap.txt` (map legend), `tabequipment.txt` (low-ammo gauge) |
| No file names a font; the page resolves one face and threads it as `Font f` | `skin.txt`, `skinservice.txt` (the `face` roles), `page.txt`, `guide.txt`, `resultspage.txt`, `mapoverlay.txt`, `statscreen.txt`, `temporal.zs`, `caps.txt` |
| `DESIGN_W`/`DESIGN_H` are declared once | `widgets/layout.txt` |
| Clip only through `PDA_Clip.Push`/`Pop`; never finish with `Screen.ClearClipRect` | `widgets/layout.txt` |
| Fill only through `PDA_Clip.Fill` in `widgets/`, in a file that uses `PDA_Scroll`, and in `shell/gridtab.txt` | `widgets/layout.txt` |

Further rules:

- Rules shared with mod authors are in `../pda_themes`: class lookup through a variable and EventHandler registration (`DEVELOPING.md` Services), art paths, text sizing and `PText` (`docs/classes.md` Art paths, Sizes), clipping (`docs/widgets.md` Geometry and clipping), face height and luminosity, tint alpha (`docs/themes.md` Typeface, Value formats).
- Derive line advance from `f.GetHeight()*scl`.
- Draw structural marks (chevrons, toggles) as geometry. Fonts are for labels.
- Never hand the screen to an engine menu for text entry or yes/no. Use `PDA_Page.OpenEntry`/`Confirm`; `OpenTextEnter` and `StartMessage` are banned (`tools/audit_enginechrome.py`, `BANNED`).
- No file under `integrations/` names a class of the mod it reads. Read cvars by name, open menus by name, resolve classes through a variable, gate with `Listed()`.
- Class prefixes: `PDA_` for the framework, `CSH_` in `integrations/arcade/`, `Temporal_`/`TT_` in `temporal/`.

## Folder map

| Path | Contents |
|---|---|
| `zscript.txt` | Includes in dependency order. A file may move folders; its include position must stay ahead of its users. |
| `pda_classes/engine/` | Engine differences: `caps.txt` (compile gate, `PDA_EngineCaps`), `mapinfolists.txt` (MAPINFO reader), `skills.txt` (its skill list) |
| `pda_classes/widgets/` | ui-scope drawing and navigation primitives; take skin, font and rect as arguments |
| `pda_classes/shell/` | Page, tab base, skin, skin service, input, bridge, report, status screen, mod presence, monster list, what the player has found, loadout and new-game data, map identity, title quiet, option-row removal, map overlay, face ink |
| `pda_classes/screens/` | One destination or modal per file: save panel, settings, map, new game, loadout, replace UI, BESTIARY, ARMORY, EQUIPMENT, SKILLS, QUIT, guide, the PDA's SKILLS pages, module tab. No screen opens or names another destination. |
| `pda_classes/integrations/` | `ccbridge.txt`, `corruptioncards.txt`, `arcade/` (data readers, `tabs/`, results page, main-menu gate, `CSH_StatusScreen`). BESTIARY, ARMORY and EQUIPMENT there run without Arcade Doom; its data adds figures, and its records unlock too |
| `pda_classes/temporal/` | Autosave: `temporal.zs` (`Temporal_Handler`, `Preset`) |
| `mapinfo.txt` | Event handler registration, `statscreen_single` |
| `cvarinfo.txt` | All `pda_*`, `temporal_*` cvars |
| `MENUDEF.txt`, `LANGUAGE.txt`, `KEYCONF.txt` | Options menus, strings, map aliases |
| `TEXTCOLO.txt` | Text colors for themes (`whiteText` and its like) |
| `fontdefs.txt` | `PDAFACE` (display face, `tools/make_font.py`), and the themes' faces |
| `LOADACS.txt`, `acs_source/`, `acs/` | Corruption Cards bridge ACS; compile `acs/PDACCB.o` from `acs_source/pda_ccb.acs` with acc by hand. Keep it at 868 bytes: a save refuses to load when a module's size changes |
| `graphics/` | Rail icons, UI slices, fonts, `tt_spin0-3` |
| `filter/` | Lumps for one game: `keyconf.slots` in `game-heretic` and `game-hexen` slots those games' weapons for a foreign player class (PB's marine). The arcade carries identical copies; `tools/audit_mapname_copies.py` compares them |
| `pda_iwadnames.txt`, `pda_loadout_tree.txt`, `pda_loadout_forbidden.txt`, `pda_weapon_art.txt`, `pda_magazines.txt`, `pda_weapon_crops.txt`, `pda_weapon_models.txt`, `pda_equipment.txt`, `pda_faceink.txt`, `pda_game_items.txt`, `pda_game_facts.txt` | Data lumps |
| `tools/` | Pack, audits, generators |

## Framework

- Every navigable screen is a `GenericMenu`. A Menu takes `M_Responder`'s first branch (`menu.cpp:619`), receives absolute mouse coordinates (`menu.zs:226-259`), and opens in a level, at the title and over an intermission. A `StatusScreen` receives only `InputEvent`s, which carry no cursor (`screenjob.zs:49`).
- An open menu pauses the playsim (`p_tick.cpp:56-72`). `G_Ticker` ticks the screen job every tic (`g_game.cpp:1347-1353`; measured `menuOpen=1 paused=0`), and `Menu.Ticker` runs every tic (`menu.cpp:801-806`). Drive animation from `PDA_Page.pageTic`.
- ZScript has no mutable statics. State shared between ui objects lives in `ui` fields of a `StaticEventHandler`: `PDA_Input` (pointer and input counters) and `PDA_Bridge` (intermission figures and handshake).
- `PDA_Input` counters are running totals. `PDA_Page.DrainInput` subtracts the last value seen, every frame, and hands the active tab deltas through `Nav`, `Wheel` and `Hover`.
- Enter and a click both reach `PDA_Tab.Activate`. `PDA_Page.actByPointer` is true only while `PerformClick` runs; hover state stays live under a resting pointer. Every `Activate` picks its target with `ActTarget` and guards a pointer-only control with `ByPointer` (`shell/tab.txt`).
- `PDA_Page` translates keys itself: `TranslateKeyboardEvents` is false and `MenuKeyFor` copies `M_Responder`'s table, which drops Shift (`menu.cpp:657-672`). `Secondary` sends Shift+Enter and pad Y to `Toggled`.
- On UZDoom 5 a click is latched at the end of one frame and performed at the top of the next `Drawer`; console commands queue through `DeferCommand` for the same place. Other engines act inside the input event (Engine requirement).
- An open entry or prompt is modal. `Focus` aborts both.
- `PDA_Page.Drawer` draws the footer, transition and prompt after the tab body, because a body may return early.
- `PDA_Page.OnDestroy` calls `OnLeave` on every tab; release engine resources there. Take video frames from `PDA_ClipShelf` (`../pda_themes/docs/classes.md` Lifecycle and drawing).
- The menu rebuilds every tab on each open. Data that costs a lump walk lives on a static handler: map lists and titles in `PDA_MapData` (`shell/mapname.txt`), save records and the mod stamp in `PDA_SaveStampHandler` (`screens/savestamp.txt`).
- `PDA_Bridge.LevelIsRun` and `RunPawn` exclude the title map and demos, which raise every game event.
- Play code keyed on `consoleplayer` or a `nosave` cvar differs per machine, so it returns when `multiplayer`: the run kit and the autosave. NEW GAME and `map:` refuse a netgame with `PDA_Page.NetRefusal`.
- A map for which any Service answers `practice.map` keeps no finds and gets no autosave (`PDA_Bridge.Practice`; `../pda_themes/DEVELOPING.md` Practice maps). Arcade Doom asks `ParryRange_Service` the same for its records (`CSH_Records.Practice`); the training range (`Addons/CUSTOM/training_range`) answers for its map.
- `PDA_TitleQuiet` parks other mods' HUDs on the title map only and restores them from `WorldUnloaded`, from `OnUnregister`, when `pda_title_quiet` turns off, and on `ShowAll` (`shell/titlequiet.txt`).
- Arcade grid rows: `SPRITE;NAME;COUNT;HP;TOOK;RESISTS;CLASS` joined by `|`, shared by THIS MAP (`csh_last_tally`), BESTIARY (`csh_bestiary`) and PROGRESS. RESISTS holds each element's damage taken in percent, `LO/HI` where that element's weapons differ, `:`-joined (`PDA_GridTab.ResistRange`; the arcade's AGENTS.md, Species factors). BESTIARY's card draws it as five cells, THIS MAP's and PROGRESS's as one line. `PDA_GridTab.UsableRow` accepts 3 or more fields. A new grid source uses this format.

### Intermission bridge

`wbs` and `Plrs[]` are `StatusScreen` instance fields (`statscreen.zs:87-88`). `PDA_StatusScreen.initStats` copies them through `PDA_Bridge.Publish`; pages read them from `PDA_Bridge`.

| Flag | Direction | Meaning |
|---|---|---|
| `skip` | screen to owned page | finish the reveal now; `OpenPage` resets it |
| `revealDone` | owned page to screen | the count is finished; the next press leaves; `OpenPage` resets it |
| `pageOwned` | screen to page | true only for the Init of the page the screen opens; the page keeps it as `ownedByScreen` |
| `menuGone` | page to screen | the single exit signal: `PDA_Page.OnDestroy` sets it when an owned page is destroyed by any route (Leave, a load, `closemenu`); the screen then dismisses |
| `mainMenuTakeover` | `CSH_MainMenu` to page | true only for the Init of the main-menu stand-in; the page keeps it as `standIn` |

`AtIntermission()` is a heartbeat: `PDA_StatusScreen.Ticker` stamps `screenSeq` from `uiSeq`, which `PDA_Bridge.UiTick` advances. Cluster text and finales also run as `GS_CUTSCENE` (`g_game.cpp:1231-1233`), so `gamestate` alone cannot tell them apart. `runLive` (set in `PDA_Bridge.UiTick`) is true while a run's level is up and keeps its value through screen jobs, so `ResolveContext` gives CTX_LEVEL for cluster text in a run and CTX_TITLE for an episode intro started from the title.

### Save panel

`PDA_SavePanel` (`screens/savepanel.txt`) drives `SavegameManager` (`loadsavemenu.zs:34-61`). The engine's refusals print only a console line, so the panel tests the same conditions first.

| Member | Refuses |
|---|---|
| `SaveBlocker` | a save in progress, a demo, `gamestate != GS_LEVEL` (every intermission), a dead player (`g_game.cpp:2193-2217`) |
| `LoadBlocker` | a netgame, a load in progress |
| `SlotFault` | `bOldVersion`, `bMissingWads`, an unreadable file |
| `AimDelete` | the new-save row, `bNoDelete` |

- Pair every `InsertNewSaveNode` with `RemoveNewSaveNode` (`DropNewNode`) on tab switch and close; an unpaired node leaves a phantom new-save row in the load list.
- `DoSave` runs from `PDA_SavePanel.Tick`, driven by the owner's `Ticker`, as in the engine's SaveMenu; it closes every menu (`M_ClearMenus`, `savegamemanager.cpp`).
- `UnloadSaveData` frees the thumbnail; call it before the frame queues the preview, or with no menu open.
- A prompt holds its save by file name (`target`) and finds the row again when it acts: a save written meanwhile renumbers the list.
- A load closes the device: the engine calls `M_ClearMenus` (`savegamemanager.cpp:216`).
- `pda_savestamps` and `pda_save_notes` hold `FILE>TITLE>MADE>VALUE` records (`PDA_SaveRecords`). A record applies while the save's title matches, and `Check` drops it when the creation time differs. A stamp is the key of a list of the loaded mod files in `pda_modlists` (`PDA_ModList`, `shell/modlist.txt`), or `PDA_SaveStamp.Codes` where the engine cannot name its files (below UZDoom 5). `Forget` drops it on delete; `Prune` drops missing files in the current save folder.
- `PDA_SaveStampHandler` and `Temporal_Handler` count one `UiTick` pass per `gametic`: after a stall UZDoom 5 runs `UiTick` in a burst with no game tic between (`d_net.cpp:2340`), and the save is written on game tics.
- A save from the SAVE tab is recorded through `PDA_SaveStampHandler.Expect`, an autosave through `PDA_SaveStamp.Annotate`. `PDA_SaveStamp.Foreign` is false for an unrecorded save.
- `PDA_SaveStamp.ModsOf` is a save's mod list (`pda_modlists`), `ModsNow` the loaded one, `Summary` the line naming them. M, `Toggled` and a click on that line run `PDA_SavePanel.ToggleMods`; the mod list then replaces the save list and preview (`DrawMods`), and Up/Down still change the save.
- `SlotNote` ranks an autosave by `AutoAge`, counted back from `autosavenum`, among the listed autosaves. The list leaves out another game's saves in the same folder (VkDoom `menu/loadsavemenu.cpp:110-116`) while the rotation still writes over them. `NextAuto` is the slot tagged REPLACED NEXT.
- The name entry draws in the save list, so `ModsShown` is false while it is open.

## Generators

Pillow lives at `E:/tmp/pylibs`. Set `PYTHONPATH=E:/tmp/pylibs` and run from a cwd other than `E:/tmp`, where `inspect.py` shadows the stdlib.

| Script | Output |
|---|---|
| `make_icons.py` | Outlined full-color icons: rail, element, carets. `joshs_arcade_doom/tools/make_icons.py` draws the arcade's `cshicon` set from this file's `ELEMENTS` through `element_frames`. `make_icons.py NAME CODEPOINT OUTDIR` writes a consumer's `NAME.png` and `NAME_r.png` into its own tree (`pair`). |
| `make_retro_icons.py` | `_r` 1-bit rail icons for the Station skin |
| `make_font.py` | `PDAFACE`; its `render` also draws the arcade's `CSHARCADE` (`joshs_arcade_doom/tools/make_font.py`) |
| `make_ui_slices.py` | Nine-slice art; prints the `SetPanelArt`/`SetPlateArt` calls with insets |
| `make_clip.py VIDEO_OR_FOLDER...` | `.ivf` clips for SKILLS pages, from video files, into `clips/`. The PDA's pages (`screens/pdapages.txt`) play `pda_<page>.ivf`, filmed by `E:/tmp/d94/film.sh`; DEVELOPERS is a short cut of `pda_showcase` filmed with the probe `E:/tmp/blood/dp` |
| `make_emblem.py` | UAC emblem |
| `make_fontuac.py` | UAC Station's `UACTEXT` and `UACHEAD`, two widths of Saira. Needs numpy |
| `make_art93.py` | The DOOM 1993 theme's art, `graphics/pda93/`: the glass foot band, the menu's red bar, the melt; its type is the engine's own fonts. Needs numpy |
| `make_fontghost.py`, `make_artghost.py` | The GHOST theme: `GHOTEXT`, `GHOHEAD`, `graphics/pdaghost/`. The same |
| `make_mapart.py` | `graphics/pdaui/map_base.png`, `map_glow.png` (`PDA_MapFigure`) |
| `make_wheels.py [theme...]` | The wheels of UAC Station, GHOST and DOOM 1993 (`graphics/pdaui/uac_*`, `pdaghost/holo*`, `pda93/dial*`); reads `wheel.txt`'s radii |
| `make_bars.py [theme...]` | The bars of UAC Station, GHOST and DOOM 1993 (`graphics/pdaui/uac_strip9`, `uac_tab9*`, `pdaghost/strip9`, `bracket9`, `pda93/strip9`); DOOM 1993's open name uses its list's `row9.png` |
| `../pda_themes/tools/make_faceink.py MOD_DIR [--engine PK3]` | `pda_faceink.txt`: each FONTDEFS face's capitals in its line, and with `--engine "Source Ports/UZDoom 5.0.3/uzdoom.pk3"` NewSmallFont's and NewConsoleFont's. Rerun for the PDA with `--engine`, and for `pda_themes`, when a face changes |
| `make_turnart.py` | `graphics/pdaui/turn_shade.png` (`PDA_Turn`) |
| `make_wheelart.py` | `graphics/pdaui/wheel_*.png` (`PDA_Wheel`). Reads its radii; rerun after changing them. |
| `make_notice.py` | `graphics/tt_spin*.png` from `tools/art/` |
| `make_iwadnames.py` | `pda_iwadnames.txt` |
| `make_loadout_tree.py [pb.pk3]` | `pda_loadout_tree.txt` |
| `make_magazines.py [archive...]` | `pda_magazines.txt`: weapons whose own code reloads one ammo from the other, with the size the reload stops at; NEW GAME fills those magazines, ARMORY names the reserve as AMMO and the size as MAGAZINE. Rerun when a conversion updates |
| `make_game_items.py [uzdoom.pk3]` | `pda_game_items.txt`: every engine inventory class and the games whose DoomEdNums place it; EQUIPMENT drops another game's class that a mod's same-named sprite would picture. Rerun when the engine updates |
| `make_weapon_models.py [pb.pk3]` | `pda_weapon_models.txt`: the angle sheet PB ships for each weapon and upgrade pickup (`GRAPHICS/voxel-sprite-renders`), for ARMORY |
| `make_equipment.py [--accept] [pb.pk3]` | `pda_equipment.txt`: PB's equipment cards, ammo art, weapon modes, effect pickups and upgrades, by name, for ARMORY, EQUIPMENT and `PDA_PowerFinds`; plus ARMORY's notes, pages and figures from `tools/armory_hand.txt` (ARMORY) |
| `make_game_facts.py [--accept]` | `pda_game_facts.txt`: ARMORY and EQUIPMENT facts per game from `tools/armory_games.txt` (figure, note, page and item lines; ARMORY section), checked against each game's archives (`tools/games.py`). Each line names the states it describes; `tools/armory_games.lock` holds their hashes and a run fails when a game changes one: re-read those states, fix the lines, rerun with `--accept` |
| `make_weapon_crops.py GAME=LOG ...` | `pda_weapon_crops.txt`: one ARMORY framing box per loop step, from the alpha bounds of the frames a `pda_dev 1` run that opens ARMORY prints as `CROP <class> <step> <lump>...` lines (`PDA_TabArmory.ReportLoops`). One log per game in `GAMES` (pb, heretic, hexen once per class, bdp4, ashes1, ashes2, bloom; the harness's `run_<game>_rN.log`); it reads each game's archives as the engine stacks them, `game_widescreen_gfx.pk3` and `filter/` folders included. A row applies where the step's first frame, that frame's size and its last new frame match (`CSH_Armory.CropAt`); a step without one is framed by its frames' rectangles (`PDA_WeaponView.FramesRect`). Rerun after a change to `armory_hand.txt` pages or to a game's art |
| `build_catalog.py` | Map-collection catalogs inside their own pk3s (Map catalogs) |

New rail icons need a Font Awesome line in `credits.txt`.

## Quick reference

| Task | Use | Location |
|---|---|---|
| Add a built-in destination | Subclass `PDA_SharedTab`; set `Label`, `Order`, `Contexts`, `Listed` | `shell/tab.txt`, `screens/` |
| Add a destination | Subclass `PDA_GridTab`. Build its rows from engine classes and show Arcade Doom's data as extra figures; gate `Listed()` on `PDA_Presence.Arcade()` only when every row is arcade data (THIS MAP, PROGRESS) | `integrations/arcade/tabs/` |
| Give a framework tab an icon | `CSH_ResultsPage.IconFor` (SAVE, LOAD, exact `PDA_TabSettings`); the page's answer wins over the tab's | `integrations/arcade/resultspage.txt`, `shell/page.txt` |
| Read another mod's state | Cvars by name; `ServiceIterator.Find("<Service>")` | `integrations/` |
| Change a member that other mods' tabs call | `../pda_themes/docs/classes.md` Stable members; compile `hud_arranger` with the PDA in the same change | `shell/`, `widgets/chrome.txt` |
| Choose a color | A `PDA_Skin` role | `shell/skin.txt` |
| Add a skin role | A `PDA_Skin` field with its default in `Default()`, a line in `PDA_SkinService.Set` or `ArtSlot`, a row in `../pda_themes/docs/themes.md` Roles or Art roles | `shell/skin.txt`, `shell/skinservice.txt` |
| Change the navigation | `PDA_Tabs` (rail), `PDA_List`, `PDA_Bar`, `PDA_Wheel`; `PDA_Page.MakeRail` picks the skin's rail, bar or wheel by `pda_nav` (Auto, Rail, Bar, Wheel; `PDA_Page.Form`); the bar's edge is `pda_bar_edge`, the rail's and wheel's side `pda_nav_side`, each on Auto the skin's (`BarEdge`, `RailEdge`, `WheelEdge`); UI hosts the three rows beside the theme list (`PDA_TabReplaceUI`, values from MENUDEF's OptionValues); rails, lists and wheels mirror on the right; `PDA_Skin.RailForm`. Every theme has all three (user, 2026-12-14). Bar and rail cell art is nine-slice at the bar's or row's height; `PDA_NineSlice` clamps an inset to half the image, so a frame with a tall band needs a middle. Overflow: `PDA_List` and `PDA_Bar` scroll a window that keeps the open one in view (`Roll` wraps round), `PDA_Tabs` compresses its rows; measured with `E:/tmp/navmx/manytabs` (20 extra destinations, `navprobe_count`). TAB and Shift+TAB step destinations round (`PDA_Page.DrainInput`, `viewSeq`) | `widgets/tabs.txt`, `list.txt`, `bar.txt`, `wheel.txt`, `nineslice.txt` |
| Shape a theme's controls | Roles `controlForm` (`flat`, `cut`, `pixel`, `bevel`) and `chipArt`/`chipOnArt`; every switch, chip, handle, radio, segment and key cap draws through `PDA_Chrome.Body` or that art | `widgets/chrome.txt`, `widgets/keycap.txt`, `../pda_themes/docs/themes.md` |
| Change a theme of the PDA's | A `PDA_Skin` constructor, or a Service of roles: DOOM 1993, GHOST | `shell/skin.txt`, `shell/doom93.txt`, `shell/ghost.txt` |
| List or set the theme | `PDA_SkinService.Themes`, `Theme`, `SetTheme` | `shell/skinservice.txt` |
| List values OptionValues cannot hold | Subclass `PDA_ListRow` as `OptionMenuItem<X>` | `widgets/listrow.txt` |
| Choose a font | The threaded `Font f`; `PDA_Page.ReadFace(f)` for prose | `shell/page.txt`, `ReadFace` |
| Size text | `PDA_Text.Scale(f, px, u)` | `widgets/text.txt`, `PDA_Text.Scale` |
| Center a label in a box | `PDA_Text.MidTop(f, scl, top, h)`, `page.PMidTop` for PText: on the face's capitals (`PDA_FaceInk`, `pda_faceink.txt`); `pda_dev 1` prints each face's FACE INK row | `widgets/text.txt`, `shell/faceink.txt` |
| Lay out | `u = PDA_Layout.Scale(W,H)`; `PDA_Rect` splits | `widgets/layout.txt` |
| Clip | `PDA_Clip.Push` / `Pop` (intersects with the current clip) | `widgets/layout.txt`, `PDA_Clip.Narrow` |
| Scroll a region | `PDA_Scroll.Begin`/`End`; hit-test with `Inside` | `widgets/scroll.txt` |
| Nest a grid in a scroll | Grid draws every row; host calls `RevealScreen` and gates hits with `Inside` | `shell/gridtab.txt`, `PDA_GridTab.RosterUnbounded` |
| Ask for text or yes/no | `PDA_Page.OpenEntry` / `Confirm` → tab `TextEntered` / `Confirmed` | `shell/page.txt`, `OpenEntry`, `Confirm` |
| Act on Enter or a click | `ActTarget`, `ByPointer` | `shell/tab.txt` |
| Run a console command | `PDA_Page.DeferCommand` | `shell/page.txt`, `DeferCommand` |
| Resolve the skin without a page | `PDA_SkinService.Resolve`; rebuild when `Stamp` changes | `shell/skinservice.txt` |
| Resolve the face without a page | `PDA_Page.DeviceFace(skin)` | `shell/page.txt`, `DeviceFace` |
| Change how the map draws actors | `PDA_TabMap.EMapLook` (`pda_map_style`); a value a mod may set is a `PDA_MapTheme` role (`../pda_themes/docs/maps.md`, `shell/maptheme.txt`); `pda_dev 1` prints the cost of lines and figures | `screens/tabmap.txt`, `widgets/mapfigure.txt` |
| Name a map, list the stack's maps | `PDA_MapName`, `PDA_MapData.Get` | `shell/mapname.txt` |
| Draw a destination's keys | `page.DrawLegend(f, what, keys, left)`: Action - Key pairs on the hint line (`PDA_Legend`) | `shell/page.txt`, `widgets/legend.txt` |
| Name an item | `PDA_Monsters.ItemNameOf`: the Tag, else the noun of its pickup message (Brutal Doom Platinum tags no ammo), else for ammo the shortest name its pickup subclasses give (BlooM). ARMORY's AMMO and EQUIPMENT both use it | `shell/monsters.txt` |
| Show a slider's value as words | Subclass `PDA_WordSlider` as `OptionMenuItem<X>`; override `Words` | `widgets/wordslider.txt` |
| Host an engine option row | `PDA_TabSettings` (`BeginBind`, `RunCommand`, `BeginField`) | `screens/tabsettings.txt`, `screens/borrowedmenus.txt` |
| Add a settings-backed tab | Subclass `PDA_TabSettings`; override `RootMenu`, `Searchable`, `RowHelp` | `screens/tabsettings.txt` |
| Report a rejected contribution | `PDA_Report` (prints under `pda_dev 1`) | `shell/report.txt` |
| Annotate a save | `PDA_SaveStamp.Annotate` | `screens/savestamp.txt`, `Annotate` |
| Test whether another mod is loaded | `PDA_Presence`; add a method there for a new mod, over a class name or `PDA_Declared.Has` on a cvar it declares as int, bool, float or color | `shell/presence.txt` |
| Read an arcade cvar | `PDA_ArcData.Str`/`Int`/`Flag`, empty without the arcade | `integrations/arcade/data.txt` |
| List a game's script-given weapons | `PDA_LoadoutRoster.ScriptWeapons` reads the arcade's `csh_game_weapons` (`Class:slot:WORD|...`, Total Chaos); `SlotTable` uses it, ARMORY admits art-less entries under the word, and LOADOUT, EQUIPMENT, NEW GAME's LOADOUT column and ALL FOUND WEAPONS stand down | `shell/loadoutroster.txt` |
| List or set the arcade theme | `PDA_ArcData.ArcadeThemes` reads `CSH_Service`'s "themes" answer; `SetArcadeTheme` writes `csh_theme_choice` by name | `integrations/arcade/data.txt`, `screens/tabreplaceui.txt` |
| List the game's monsters, or test for an enemy | `PDA_Monsters.List`, `PDA_Monsters.Real`; `PDA_ArcFakes.Has` for a stored name | `shell/monsters.txt`, `integrations/arcade/roster.txt` |
| Hide an option row without its mod | `PDA_MenuRows`; another mod drops its own rows with `PDA_MenuRows.Drop` | `shell/menurows.txt` |
| Add a cvar | `cvarinfo.txt`, scope per Cvar scope below | `cvarinfo.txt` |
| Record a find, or test for one | `PDA_Finds.Add`, `Has`, `List`, `Forget`; `PDA_Finds.Counts` for a level where finds count; `PDA_WeaponFinds` for what a loadout may give | `shell/finds.txt` |
| Tell which species are killed | `PDA_Monsters.Found` | `shell/monsters.txt` |
| Tell a powerup pickup, or whether it is found | `PDA_Powerups.Kind`, `Listed`, `Found` | `shell/powerfinds.txt` |
| Request an autosave | `Autosave()` (special 15) | `temporal/temporal.zs`, `Temporal_Handler.Fire` |
| Add a handler | Class + `mapinfo.txt` `AddEventHandlers` | `mapinfo.txt` |

## Load order

The order and its rules are in README.md Load order; consumer load errors are in `../pda_themes/DEVELOPING.md` Load order.

- The end-of-level tally draws Doom's layout in Doom and Chex Quest and `RavenStatusScreen`'s in the other games (`DrawRaven`, in `PDA_StatusScreen` and the arcade's `CSH_ResultsScreen`).
- `statscreen_single`: last archive wins (`gi.cpp:477`; read at `wi_stuff.cpp:1168`). The PDA names `CSH_StatusScreen`; the arcade names its device-free `CSH_ResultsScreen`.
- Three archives set `statscreen_single`: `joshs_arcade_doom.pk3`, `pda.pk3`, The City of the Damned. ZScript cannot read the settled value; check it at a real intermission in a live run.
- `temporal_teleportation.pk3` and `pda.pk3` both declare `Temporal_Handler`.
- Player profile: `E:/M.Doom/roms/Project Brutality.zdl`.

## Engine requirement

`pda.pk3` loads on GZDoom 4.12.2-4.14.2, UZDoom 4.14.3, VKDoom and UZDoom 5.0.3. The calls that differ go through `PDA_EngineCaps` (`engine/caps.txt`):

| Class | Runs on |
|---|---|
| `PDA_CapsNative` | UZDoom 5: `AllEpisodes`, `AllSkills`, `Wads.GetLumpContainer`, `Wads.GetContainerName`, `Font.GetChar`, `MenuItemBase.Visible`, cvar defaults (`Differs`, `DefaultFloat`), display scales and units, `Weapon.bExplosive` |
| `PDA_CapsPortable` | Every other engine: the 4.12 API and the MAPINFO reader (`PDA_MapinfoLists`, `PDA_SkillLists`) |

Below UZDoom 5 and on VKDoom the page acts on clicks, travel and queued commands inside the input event (`PDA_Page.ActInEvent`); on UZDoom 5, in the Drawer. `PDA_EngineCaps.DrawerActs` selects.

Compile gate:

```
const GetPhysicsTimeStep = 0;

if((Function<void>)(GetPhysicsTimeStep) || true)
```

On UZDoom 5 the name is `Object.GetPhysicsTimeStep` and the body compiles. On an older engine it is the constant; the cast fails without a message and the compiler drops the whole function (VkDoom `codegen.cpp:12545-12549`, `FxIfStatement::Resolve`). File-scope constants are private to their archive (`zcc_parser.cpp:538`), so each mod declares its own; a second one in the same archive fails the load (measured).

Gate rules (`tools/audit_enginetier.py`):

1. Keep `|| true`; UZDoom 5 drops the body without it.
2. Open every function in `PDA_CapsNative` with the gate line. An older engine discards the function's `else` and everything after the `if`.
3. Put portable code in `PDA_CapsPortable`, under the same name and signature.
4. Keep UZDoom 5 types out of fields, parameters and base classes; only function bodies are gated.
5. Call `PDA_CapsNative` only as `HasLists() ? PDA_CapsNative.X() : ...`. `HasLists` tests the gate's own function, so it is true exactly where the bodies compiled.
6. Gate on a function that is neither virtual nor an action.

`PDA_MapinfoLists` follows the engine's MAPINFO grammar, braced and braceless, and UMAPINFO. A lump it cannot follow empties both lists; NEW GAME then shows START WITH alone, and LAUNCH opens the engine's `PlayerclassMenu`.

The gate relies on a compiler defect. Run before adopting a new engine, after adding it to `ENGINES` in `tools/engine_matrix.py`:

| Command | Checks |
|---|---|
| `python tools/engine_matrix.py` | The load, the gate's two controls and the run-time test, per engine |
| `python tools/engine_matrix.py --parity E:/M.Doom/Addons/MAPLIB` | UZDoom 5's native lists equal the portable ones, per mapset |

## Cvar scope

| Scope | Behavior | Use for |
|---|---|---|
| `nosave` | `CVAR_CONFIG_ONLY`: archived, excluded from savegames and network; a write applies before the call returns; each machine holds its own value | Every PDA cvar. Add `noarchive` for session state and console readouts |
| `server` | Serialized into savegames, `noarchive` included (`g_game.cpp:1980`), so a load reverts it; a write from a menu is queued until the next world tic (`c_cvars.cpp:291-293`) | Avoid. State that must ride in a save goes in a `STAT_STATIC` Thinker (`PDA_RunArm`) |
| `user` | `CVAR_USERINFO`; `FindCVar` returns the master copy, `GetCVar(name, player)` the player's; a write over 256 bytes is a fatal `I_Error` | Avoid |

- A non-mod cvar can be written only inside `OnUIEvent`, `OnInputEvent`, `MenuEvent` or, on UZDoom 5 and VKDoom, `Drawer` (`DMenu::InMenu`, `menu.cpp:286-324`). GZDoom through 4.14.2 and UZDoom 4.14.3 refuse the `Drawer` (measured), so write from a tab's input overrides (`Activate`, `Nav`, `Wheel`, `Drag`), never from `Draw`. A write from `Ticker` aborts with `Attempt to change CVAR ... outside of menu code`.
- A write rounds to the cvar's real type (`CVar.GetRealType`).
- Every unknown key in the ini's archive sections becomes a live String cvar (`gameconfigfile.cpp:782-788`), so `FindCVar` succeeds for a mod that is no longer loaded. Test presence with `PDA_Presence`.

## Engine facts

ZScript:

- Identifiers are case-insensitive across kinds: a field `entering` redefines `Entering()`.
- `out`, `in` are reserved; `map` is a type, so `map = x;` parses as a declaration.
- A ternary cannot mix `Name` and `String`.
- A cast `int(x)` inside a class with a method `Int` calls the method (`PDA_ArcData`); assign to an `int` instead.
- `LastIndexOf` is broken; use `RightIndexOf`.
- `UIEvent.Key_Tab` is 9; `InputEvent.Key_Tab` is 15.
- A ui method on a play class still has a play `self` and cannot write its plain fields.
- A backslash literal fails to lex: use `String.Format("%c", 92)`.

Menus:

- `GenericMenu.Init` is virtual (`menu.zs:381-386`).
- `MOUSE_Click` fires on button down (`menu.zs:230`). `MOUSE_Release` arrives only while `mMouseCapture` is set.
- Any engine menu without its own `OnUIEvent` sets `BackbuttonTime` on mouse move, making the top-left corner a live `MKEY_Back` target (`menu.zs:196-262`). `PDA_Page.Drawer` zeroes `BackbuttonTime`/`BackbuttonAlpha` (`shell/page.txt`, `Drawer`).
- Freeing an engine resource inside a `Drawer` crashes natively with no VM error; act on clicks from `Ticker`.
- `SavegameManager.RemoveSaveSlot` works only inside a menu event (UZDoom 5.0.3; `screens/savepanel.txt`, `ConfirmDelete`).
- `OptionMenuItemCommand` runs only when `OptionMenu(Menu.GetCurrentMenu()).GetItem(mAction)==self` (`uzdoom.pk3`, `optionmenuitems.zs`, `OptionMenuItemCommand.Activate`) and only inside menu code (`vmnatives.cpp:1138-1141`); `PDA_CmdRunner` satisfies both.
- The settings tab edits color cvars directly; the engine color picker runs only inside its own menu (`colorpickermenu.zs:54-62`).
- `KeyBindings.SetBind` outside menu code is a fatal error (VkDoom `vmnatives.cpp:1053-1063`). Menu code is `OnUIEvent`, `OnInputEvent`, `MenuEvent` and the `Drawer` (`menu.cpp:286-324, 409`); below UZDoom 5 the page acts on clicks inside the input event.
- A heading row is `!Selectable() && !IsGrayed()`.
- `M_SetMenu` keeps the PDA as parent (`menu.cpp:532`), so Esc from a menu opened by name returns to the device.

Drawing:

- `Color(r,g,b)` has alpha 0 (`base.zs:343`); `SetColorOverlay` ignores alpha-0 colors (`v_2ddrawer.cpp:400-411`).
- `Screen.DrawThickLine` ignores the clip rect (`v_2ddrawer.cpp:1047,1082`).
- `Screen.DrawShapeFill`, and `Screen.DrawShape` with `DTA_FillColor`, swap red and blue (measured, UZDoom 5.0.3; VkDoom `hw_draw2d.cpp:90` corrects only its own buffer); pass `Color(b, g, r)`.
- `DTA_SrcX/Y/Width/Height` is a real source rect (`v_draw.cpp:1120-1131`); `PDA_NineSlice` depends on it. Verify nine-slice art at two sizes.
- An explicit `STYLE_Stencil` discards `DTA_Alpha`; pass `DTA_FillColor` alone (`v_draw.cpp:1412-1426`, `v_2ddrawer.cpp:282`).
- Flat-white antialiased glyphs collapse `CR_` ramps (`font.cpp:1040-1065`).
- Font heights (`GetHeight()`): `PDAFACE` 65, `NewSmallFont` 18, `NewConsoleFont` 16, `BigFont` 16, `ConFont` 8. Generate skin faces at 65.
- A FONTDEFS face and the Unicode faces report the full cell from `GetGlyphHeight` with `GetDisplayTopOffset` 0 (measured: `PDAFACE` 65, `GHOTEXT` 40, `NewSmallFont` 18), so the engine cannot place their capitals; `BigFont` and `SmallFont` report the glyph. Centering on `GetHeight()` sets capitals 5-11% of the line high.
- A face has real lowercase iff its `a` glyph differs from `A`. `Font.CanPrint` upper-cases its input on any face without MixedCase (`font.cpp:908`).
- `StatusScreen.cwidth` is real pixels; coordinates are 320x200 clean space (`statscreen.zs:959-961`).

Services:

- `ServiceIterator` works from ui scope; `AllServices` is unreachable.
- Arcade roster: `ServiceIterator.Find("CSH_RosterService")` → `GetStringUI("roster")`, a `PDA_Table` with columns `SPRITE;NAME;CLASS;HAZARD;BAND` (`PDA_ArcRoster`, `integrations/arcade/roster.txt`). BESTIARY reads it; without an answer it lists `PDA_Monsters`.
- `ScriptCall` to an unloaded class is a fatal `I_Error` (`p_acs.cpp:5211-5215`); `PDA_CCBridge` checks for `CCards_Functions` by variable before running the ACS.

Saves and autosave:

- Static event handlers are `OF_Transient` (`events.cpp:335-338`) and are not saved. Save records persist in the `pda_savestamps` ini index.
- `ReadSaveStrings` reads the save list once per session (`loadsavemenu.cpp:63`); `SlotFault` catches files changed outside the game.
- A missing class on load is `I_Error` → `D_ErrorCleanup` (`p_saveg.cpp:955`), which wipes the session.
- Use `Autosave()`: it refuses a dead player, multiplayer, demos, `disableautosave>=2` and `autosavecount==0`. Never use `Level.MakeAutoSave()`: it saves a dead player and the engine reloads it on every death.
- A save request during a pending gameaction is dropped silently; `Temporal_Handler.Fire` tests for one and keeps its progress for the next tic.
- `Temporal_Handler` is saved with the level. Fields that describe the save in progress are `transient`; a load would replay them.
- The engine never autosaves a new game (`g_level.cpp:659`; signature at `:1338`). Detect one by `level.maptime == level.totaltime`, which holds only on a game's first map (`Temporal_Handler.Attempt`). `WorldLoaded` is skipped for a non-static handler on savegame load (`events.cpp:662`).
- Autosave files are `auto%02d` at `(autosavenum+1)%autosavecount` (`g_game.cpp:2254-2270`). Read `autosavenum` `PDA_SaveStampHandler.SETTLE_TICS` after a request.
- A pickup that enters the inventory is never destroyed, so `WorldThingDestroyed` misses it (a stacked pickup is destroyed via `HoldAndDestroy`, `inventory.zs:1089-1099`). Poll inventory and `level.found_secrets`.
- `pda_monsters_found`, `pda_weapons_found` and `pda_powerups_found` hold `CLASS` keys (`PDA_Finds`): one find per monster type, shared by every game of an ini section. The engine keeps one section per game family (Doom, Heretic, Hexen), so a Hexen find counts in Hexen with or without PB. A class that a loaded `DEHACKED` lump edits adds `@` and the lump's size (`PDA_Dehacked`), since every mapset's patch uses the same class names.
- `PDA_FindWatch` records a kill by the console player and the weapon in hand. The killer is the `DamageSource` of the lethal `WorldThingDamaged`; an `A_Die`, which has none, is credited to the monster's target. A kill unlocks the BESTIARY entry with the class's name.
- `pda_unlock_all` (PDA Settings, Unlock All Entries) opens every BESTIARY, ARMORY and EQUIPMENT entry for viewing through `PDA_Finds.AllUnlocked`; kill counts stay real.
- Arcade Doom's `csh_bestiary` unlocks BESTIARY entries as well: by name with the arcade loaded, by class without it (`PDA_TabBestiary.FindKnown`). ARMORY reads only kills from `csh_weapons`; `pda_weapons_found` alone decides a weapon (`CSH_Armory.RefreshGate`).
- A weapon is a find only when earned. `PDA_FindWatch.Track` judges each weapon class new to the pawn: earned when a pickup within `pda_find_reach` of the player left the world (gone, owned or hidden) within `pda_find_grace` tics, or when it is a start item at a new game; anything else (`give`, which runs `PlayerPawn.CheatGive` before the tic's `WorldTick`, a loadout, a grant, a script) goes into `PDA_Unearned`, a `STAT_STATIC` Thinker that a save keeps and `G_InitNew` destroys. A drawn weapon of an unearned class is never recorded. Measured on Doom II, Brutal Doom Platinum 4 and PB (`E:/tmp/findprobe_run.ps1`).
- `event pda_forget_monsters`, `pda_forget_weapons`, `pda_forget_powerups` (`PDA_FindWatch.ConsoleProcess`, `PDA_Finds.Forget`) empty a store and Arcade Doom's matching table, with or without a game (`events.cpp:1318-1333`). The SETTINGS rows Reset Bestiary, Armory and Equipment are SafeCommands that run them. `PDA_FindWatch.WorldTick` sees a store shrink and forgets its level memory, so the weapon in hand and this level's kills record again.
- `PDA_PowerFinds` watches each powerup in the level and judges it taken from outside: Intelligent Supplies uses up a health pickup without calling `Touch` or `TryPickup`. It also records the powerup behind each effect the player has: the monster pack's runes give effects and are no powerups themselves.
- `ThinkerIterator` sweeps must pass a statnum.

## Loadout

| File | Role |
|---|---|
| `screens/tabloadout.txt` | LOADOUT tab |
| `shell/loadoutsets.txt` | `PDA_LoadoutSets`: parses and edits `pda_loadout_sets` |
| `shell/loadoutroster.txt` | `PDA_LoadoutRoster`: weapons from the player's slot table, or from the class defaults before a pawn exists, plus `PB_UpgradeItem` descendants; `Stock` lists every weapon a set may give |
| `shell/newgamegrants.txt` | `PDA_NewGameGrants`: grant bits, equipping, `ClearIntro`; `PDA_RunKit`, one launch's choices; `PDA_RunArm`, the `STAT_STATIC` Thinker that carries them |

- `pda_loadout_sets`: `NAME;STRIP;CLASS,CLASS;HARD;DOOM` records joined by `|`. `PDA_LoadoutSets.Take` drops a record with any other field count. `CLASS*2` gives the weapon twice.
- `PDA_WeaponFinds.Open` is the loadout gate: a weapon found, or a start item of the player class; an upgrade with the weapon its tree row names. LOADOUT draws a closed row as a silhouette and lets it be turned off, never on. A set gives only its open entries (`OpenEntry`); NEW GAME offers a built-in set only when every entry is open, and a set of the player's when any is. ALL FOUND WEAPONS and PB WEAPON UPGRADES give only open classes.
- `ActivateAt` writes the launched set's open entries as a record to `pda_loadout_chosen`; the DEFAULT row calls `Deactivate`, which empties it; `PDA_RunKit.FromChoices` reads the kit from it.
- `pda_newgame_grants` bits: GOD 1, GUNS 2, UPGRADES 4, PACK 8 (`G_*` constants).
- `ClearIntro` zeroes `PB_NoEffectInvul`, `CantDoAction`, `DoingHelmetAnim`, `sae_extcam`, `sae_deathcam`, which PB's `HelmetAnimation` clears at its end; the strip destroys the weapon running it.
- `PDA_LoadoutSets.AddDefaults` derives the built-in sets from the slot table on every parse. `Save` writes only the player's sets, and `Parse` drops a stored record marked `DOOM`.
- `pda_newgame_grants` is offered again next time; `pda_loadout_chosen` is read only at launch. Play reads only the `PDA_RunKit` copied from them.
- A set's weapon brings the ammo its pickup holds, and a start weapon keeps its start ammo. ALL FOUND WEAPONS fills every pool.
- `PDA_NewGameGrants.Upgrades` finds PB's upgrades: every `PB_UpgradeItem` except the tree's `gun` rows, plus its `replaces` rows.
- `pda_newgame_class` is the CLASS column's choice. `PDA_LoadoutRoster.PlayerType` is the class being played in a run and that choice elsewhere; LAUNCH writes it to the engine's `playerclass` when the game has more than one class.
- `PDA_TabNewGame.Start` starts an episode's first map with `Menu.StartGameDirect`, which plays the episode intro, and any other map with `map`.
- ALL FOUND WEAPONS is given on the pawn's first tic (`WorldTick`), when the slot table is filled.
- `SlotTable` omits a weapon with no art (`HasArt`), a `+WEAPON.CHEATNOTWEAPON` weapon that only its own `SlotNumber` slots (`Gag`), and, without PB, one that another class replaces (`Replaced`). NEW GAME omits a set with no open entry (`UsableAt`) and, through `Offered`, the PB upgrades row without PB and the backpack row in Hexen. `PDA_RunKit` drops their bits; neither changes what is stored.
- The PDA can share an ini with PB on a stack without PB: every stored name may be unloaded.
- NEW GAME builds an episode's map list by following `NextMap` and `NextSecretMap` from its start map.
- Hardcore destroys weapons the player does not hold, weapon pieces that build one (`PieceGun`), PB upgrade pickups that give one (`pickup` and `gun` rows of `pda_loadout_tree.txt`), and DEHACKED-edited pickups that give one (`DehackedGun`), in `WorldThingSpawned` and in a load-time `SweepWeapons`; ammo, armor, health and upgrades for held guns stay. A destroyed item with a special or a tid leaves a `PDA_EmptyPickup` carrying both. `CheckReplacement` only substitutes classes (`info.cpp:621-624`).
- `ClearInventory` skips `+UNDROPPABLE` (PB ammo). `StripExcept` collects before it destroys: a destroy also takes the weapon's sister, and losing the weapon in hand runs a select that can remove other items. It keeps a kept weapon's `SisterWeapon`.
- After a resurrect or an in-place respawn the kit is given again without the strip (`Carried`).

Equip state in `PDA_NewGameGrants`:

| Event | Action |
|---|---|
| LAUNCH | Set `pda_launch` |
| `WorldUnloaded` | On a map change, give the pawn a `PDA_ResetMark`. Keep the kit in `dying` when `died` is set, for a death that restarts the level |
| `NewGame` (static handlers only, `g_level.cpp:1447`) | Clear `equipped`; clear `pda_launch`. Carry a new `PDA_RunKit` in `PDA_RunArm` when it was set, or `dying` after a level-restart death. Any other new game has no kit |
| `WorldLoaded` | Clear `pda_launch` and `dying`; cache `PDA_RunArm.Current` for `Hardcore`; with `IsSaveGame`, set `equipped` and clear `died`. Take the `PDA_ResetMark`; a missing one means the map change reset the inventory, so equip and strip again before `SweepWeapons` |
| `PlayerDied` | Set `died` |
| Player spawn (`PlayerRespawned` has no savegame guard, `p_mobj.cpp:5785-5811`) | In a single-player run, equip from `PDA_RunArm.Current` when `equipped` is clear or `died` is set; then set `equipped`, clear `died` |

## ARMORY

`PDA_TabArmory` (`screens/tabarmory.txt`) reads `CSH_Armory` (`integrations/arcade/weapons.txt`).

- Pages: PICKUP when the weapon lies on a floor (`SpawnsAt`), IN HAND, one page per `@pages` row, UPGRADE. V turns them.
- IN HAND plays a `PDA_WeaponView` loop: idle `pda_armory_hold` tics, Fire, idle `pda_armory_gap`, AltFire (then `Zoomout`), idle, Reload. A fire step shorter than `pda_armory_burst` repeats. Steps the weapon does not declare itself (`CSH_Armory.OwnLabel`) are left out.
- `PDA_WeaponView` walks frames as the weapon layer runs them: sprite and frame carry through 0-tic states, `####` and `#` (`p_pspr.cpp:521-531`); frames that paint nothing are skipped. A page's `SUB` swaps sprite bases the weapon's own code swaps (`A_SetWeaponSprite`).
- The facts column lists the buttons the weapon answers (`ButtonsAt`: own `AltFire`, `Zoom`, `WeaponSpecial`) and the `@keys` rows as Action - Key pairs, then the modes by card group (KEYS, FIRE, ALT, AKIMBO, PART, RELOAD, OTHER) with their `@notes` lines. MAGAZINE shows only with an own `Reload`, or for a `pda_magazines.txt` row, whose reserve is then the AMMO (Ashes keeps loaded rounds in `AmmoType1`); `@figures` hides a figure or the Modes pair.
- `@keys` and `@notes` rows carry a WHEN list (`CSH_Armory.WhenHolds`): `gate:TOKEN` held, `mod:WORD` loaded (`PDA_Presence.Named`), `on:`/`off:CVAR`. `mode:NAME` draws the row indented under that mode's row (`DrawAnchored`), dimmed while the mode is locked. The heavy DMR shows Thermal's scope and palette keys under Sniper Mode once upgraded, and a line while `thv_scope` is off.
- UPGRADE draws the pickup while the carried weapon has it or every entry is unlocked; no find is recorded for an upgrade, so its caption is FITTED or NOT FITTED.
- Facts that overflow first widen the column to `FACTS_MAX` of the panel (`FactsFit` measures with every draw skipped), then scroll in a `PDA_Scroll`: the wheel over the column, PgUp/PgDn (otherwise they page the shelf). Shrinking the type does nothing on pixel faces: `PDA_Text.Snap` rounds small steps back.

Where a weapon's modes come from (PB):

| Source | Read by |
|---|---|
| The special wheel (`PB_SpecialWheel_Mode` allocations, comments stripped; a gate is the `if(FindInventory(...))` whose brace follows the condition; `PB_SetUsableWheel` gates the whole wheel) | `make_equipment.py` |
| The Weapon Special key on a wheelless weapon: the `Label: Value` strings its code prints, in LANGUAGE order; akimbo from `*_NOAKIMBO` | `make_equipment.py` |
| What alt-fire does, gates PB states only in code, the default of a toggle, pages and their sprite swaps, hidden figures, extra keys (PB's and other mods') | `tools/armory_hand.txt`, by hand. A key's command and a WHEN cvar must exist in PB's or an `Addons/CUSTOM` keyconf or cvarinfo |

Each hand line names the PB states it describes; `tools/armory_hand.lock` holds their hashes and `make_equipment.py` fails when one changes. Re-read those states, fix the lines, rerun with `--accept`. A new page or a change to a game's art needs `make_weapon_crops.py` again.

Runtime facts on every game (`CSH_Armory.SpecFor`, `ButtonsOf`):

| Figure | Rule |
|---|---|
| AMMO and its picture | `PDA_Monsters.ItemNameOf`, as EQUIPMENT names it; a `pda_magazines.txt` row names its RESERVE wherever it sits; one attack spending two tagged types (`+WEAPON.PRIMARY_USES_BOTH`, Hexen's fourth weapons) names both and costs both PER SHOT. Picture: `@ammoart`, the Spawn frame, else `Inventory.Icon` |
| MAGAZINE | the row's SIZE, else an untagged `AmmoType2`'s MaxAmount on a weapon with its own `Reload` |
| Powered row | a `+WEAPON.POWERED_UP` sister weapon's cost (Heretic), labelled by the pickup that gives `PowerWeaponLevel2` |
| Key pairs | own `AltFire`, `Zoom`, `WeaponSpecial`, `User1`-`User4`, named by the first KEYCONF `AddMenuKey` for the command (Ashes: Lantern, Bootknife) |
| Flags | `+WEAPON.MELEEWEAPON`, `+WEAPON.EXPLOSIVE`; never `+WEAPON.AMMO_OPTIONAL`, which PB, Brutal Doom Platinum and Ashes set on guns that spend ammo by hand |

A game's own facts (`tools/armory_games.txt`, `pda_game_facts.txt`) apply only while `PDA_Presence.Game` names that game, PB loaded or not. On ARMORY, `CSH_Armory.ApplyFigures` sets NAME, ART, AMMO, AMMOART, PER SHOT, MAGAZINE and FLAGS over the defaults after `SpecFor`, `CARD -` drops a weapon the game never gives, and `SLOT -` hides the slot label; its notes and pages join PB's. On EQUIPMENT, `CSH_Kit.Push` renames, moves, pictures or drops a row; an ARMOR row other than BasicArmor's counts its own class.

EQUIPMENT on a game without PB's kit (`CSH_Kit.BuildBase`), and beside PB's kit when PB loads over another game or a mod whose weapons PB's class does not slot (`BuildForeign`: items, keys, ammo; PB's armor stays on its HUD):

- A class needs a picture and is one the game places: `pda_game_items.txt` lists every engine inventory class and the games whose DoomEdNums place it (`Here`); a mod's class standing in another's place counts only where that class is placed and while it holds the place (`Placeable`).
- A key a game replaces with its own pickup keeps its row under the pickup's name and picture (`AddKey`). `+INVENTORY.ISKEYITEM` items list under KEYS.
- Ammo rows are what the player collects (`AddAmmo`): a magazine (the table's, else an untagged `AmmoType2` of a weapon with its own `Reload`) is no row.
- Rows that read the same under the same picture are one row counting every class (`alsoRow`). Hexen's flechette is the pawn's own (`Held`).
- ARMOR is pictured by the item that gives the most; a bonus counts in ArmorBonus's place or another item's (Ashes).

Harness: `E:/tmp/conv_audit/games.ps1 [-Src] -Suffix _rN -Cfg E:/tmp/conv_audit/dump.cfg` prints every card and row (probe `conv_audit/probe`), `readout_diff.py OLD NEW` compares runs; PB alone and Doom II must not change. Evidence per game: `E:/tmp/conv_audit/FINDINGS.md`.

## Settings tab

`PDA_TabSettings` (`screens/tabsettings.txt`) draws every row of the Options menu tree itself. Rooted at `OptionsMenu` (`Categorized()`), a column lists the categories beside the page; a consumer rooted at its own menu gets one list.

| Member | Behavior |
|---|---|
| `BuildCategories` | The engine's OptionsMenu doors in their order and gaps (`EngineDoors` reads the first MENUDEF lump with an `OptionMenu "OptionsMenu"` block, the engine's); GENERAL for the root's rows that open no submenu; a mod's option menu its main menu opens (`MainMenuDoors`, PB's `PBSettings`); every other mod door under MODS |
| `ListSubs`, `OpenSub` | The selected category lists its hostable doors under it in the column on a guide line (`SubsOf`); a click, or Up/Down through them, opens one as its door would. The lit entry is the walk's first step (`ActiveSub`). `ShortenSubs` leaves off a last word every submenu shares (PB's "Settings"); the trail keeps the full label. Leaving a category's page keeps its cursor (`KeepPlace`): Esc back returns to the door |
| `Keep`, `Resume` | Leaving the tab, by a tab switch or any close of the device, keeps its place in `PDA_Bridge.places` (`PDA_SettingsPlace`, one per tab class, for the session): category and the keyboard's column entry by `CatKey`, the submenu walk, the search, the cursor, each category's cursor and both scroll offsets. The next visit opens there (user, 2026-12-14); the journal still starts empty. A category or menu gone since ends the walk there. Only a tab entered on this page keeps, since closing calls `OnLeave` on every tab. `pda_dev 1` prints `SETTINGS resume`. Probe: `E:/tmp/keepplace/shot.ps1 -Iwad DOOM2.WAD -Map MAP01 -Files @("E:\M.Doom\Addons\CUSTOM\pda") -Out keepplace -Cfg E:/tmp/keepplace/kp.cfg` |
| `Collect`, `Shows`, `NameMatches` | Search walks the column's categories in order, each menu once, and counts each category's matches (`catHits`); a category also shows when its name, menu name or a submenu's name holds every term (`catNamed`). While searching the column keeps those categories, with their counts, and hides gaps and submenus; Up/Down moves through them and opening one (click, Enter) clears the search and shows its page (user, 2026-12-14). Probe: `E:/tmp/navmx/searchshot.ps1` with `E:/tmp/navmx/searchprobe` (`sp_query`, `sp_x`/`sp_y`) |
| `LayCats`, `SetEntry` | The column's measured layout, remade on `layDirty` or a new face, width or unit: a label too long for one line, after `PShrink`, sets on up to `ENTRY_LINES` lines at full size. Hit tests and the reveal read `catH`/`subH` |
| `HeadingHeight` | A heading row (StaticText, a search group) too long for one line takes every line of it in the reading face; `DrawHeading` draws them in that height. Text is never cut where it can wrap |
| `FlowChips` | Every option list that is no switch shows all its values as chips, beside the label or wrapped on lines under it; binding rows show a chip per key with its x, then the add chip. Rows have their own heights (`LayoutRows`, `rowTop`) |
| `Switches` | A switch: 2 values, `CVAR_Bool`, one on-word and one off-word (`BoolWord`). `PDA_Chrome.Toggle` shows the state by the knob's side and fill, never a hue |
| `DrawTrack` | Track, white handle, and on UZDoom 5 a notch under the default (`PDA_EngineCaps.DefaultFloat`). A press on the track grabs it; a press on the number scrubs it, or types a value when released without a drag (`GrabNumber`, `ScrubTo`) |
| `Begin`, `Commit`, `Undo`, `UndoAll` | Every change is a `PDA_SetStep` (a cvar's value, an option's selection, a slider's value, one key's command). A change to the row the last step covers extends that step. Backspace with an empty search undoes |
| `Changed` | Against the default where `PDA_EngineCaps.Differs` reads one (UZDoom 5), else against the value when first changed while the tab was up. Flag rows (`OptionMenuItemFlagOption`) use the second rule; Del and RESET PAGE leave them |
| `SplitIcon`, `LabelText` | A label's leading symbol (`IconPoint`: arrows, technical symbols, shapes, symbols, dingbats) and its color escape draw as an icon centered in a slot `ICON_K` line heights wide: in the face where it has the glyph, else in `PDA_Page.GlyphFace`'s engine face at a whole pixel scale. PB writes its submenus so (`\cg⛧\c- Spawn Settings`, language.enu). Rows, headings, the page title, the trail and the category column |
| `TipFor` | Author text only: the tab's `RowHelp`, a MENUDEF `Tooltip` line (`ReadTips`; `MenuItemBase.GetTooltip` is version 4.15.1), or a `$<LABEL>_TIP` LANGUAGE string. A MENUDEF `Tooltip` fails the load on GZDoom 4.12.2 and 4.14.2 (measured), so the PDA's mods use the string |
| `Remove`, `RemoveKey` | Del, or a click on a key's x: on a binding row unbinds that key (`KeyBindings.SetBind(key, "")`); elsewhere `CVar.ResetToDefault`. `SetBind` is a fatal error outside menu code, so every caller runs from input |
| `FooterLegend`, `PDA_Legend` | Action - Key pairs for where the keyboard is, on the page's hint line from the content's edge (`PDA_Page.DrawLegend`), as every destination's. UNDO, UNDO ALL, WATCH and RESET PAGE are buttons on the page title's row (`DrawPageHead`); none asks first |
| `TogglePeek`, `DrawBare` | WATCH: the cursor's row alone at the screen foot over the game. `PDA_Page.Ticker` sets `pda_watching` while the active tab is `Bare()` and `OnDestroy` clears it; Arcade Doom reads it to draw its score card and threat panel under the device |
| `IsHeading` | `!Selectable() && !IsGrayed()`. A press on a grayed row shows THAT SETTING IS NOT AVAILABLE RIGHT NOW |
| `CanHost(act)` | True for a door to an `OptionMenuDescriptor` with items, except `JoystickConfigMenu`. Other doors draw ENGINE SCREEN and open the engine's screen |
| `ReportTree` | With `pda_dev 1`: row census, categories, rows with author text, engine doors; then, on change, the center of each key's x on the cursor's row and of UNDO |

Probes: `E:/tmp/setshot.ps1` with `E:/tmp/setprobe` photographs categories, a search and an undo; engine cvars refuse a probe's write outside menu input, so it changes `pda_nav`. `E:/tmp/keyshot.ps1` with `E:/tmp/keyprobe` removes Fire's Mouse1 with a click on its x and restores it with UNDO (Live runs). `E:/tmp/subnavshot.ps1` with `E:/tmp/subnav_probe` walks PB's submenus in the column by keyboard and clicks one and a category at `sn_x`/`sn_y`, `sn_cx`/`sn_cy` (screen pixels from a first run's photo).

## Corruption Cards

- CARDS (`integrations/corruptioncards.txt`, order 790) is listed only with Corruption Cards (`PDA_Presence.Cards`).
- The `ccards_*` rule cvars apply only to a custom game, so the tab draws them only in CUSTOM mode (`DrawCustom`). PERMANENT CARDS there is `ccards_permaprogression + 1` levels; below zero is NEVER.
- `Lasts` derives PERMANENT and THIS LEVEL from deck order. It marks nothing with the Joker in the deck, or in a CUSTOM game's temporary level. A map that deals no card (a revisit, or one Corruption Cards bans) shows its last permanent card as THIS LEVEL.
- `pda_cc_deck` separates cards with byte 30 and fields with byte 31; `pda_cc_state` uses byte 31 (`acs_source/pda_ccb.acs`).
- `PDA_CCBridge` refreshes every 35 tics (`integrations/ccbridge.txt`, `EVERY`) and empties the cached deck on every map load and while `pda_cc_bridge` is off.
- `pda_cc_bridge` is a player setting: it turns the deck reading off, the player's way out when a Corruption Cards update renames an accessor, since `ScriptCall` to a missing function is an `I_Error` (VkDoom `p_acs.cpp:5219`).

## Rail orders

The public list in `../pda_themes/docs/tabs.md` names only the PDA's rows and `pda_themes`'.

| Order | Destination |
|---|---|
| 5, 6 | NEW GAME, LOADOUT |
| 10-50 | THIS MAP, PROGRESS, MAP, BESTIARY, ARMORY, EQUIPMENT, SKILLS |
| 57, 58, 59 | RELICS, CHRONICLE, DEMO (Services, `pda_themes`; DEMO while `pda_dev` is 1) |
| 72 | ENCOUNTERS (Service, `FuckableMonsters`) |
| 74 | COMPENDIUM catalog (Service; `RECIPES` in `tools/build_catalog.py`) |
| 76 | COMPENDIONIUM catalog (Service; `RECIPES` in `tools/build_catalog.py`) |
| 790, 800, 900-990 | CARDS, SETTINGS, SAVE, LOAD, UI, QUIT |
| 820 | HUD MAP (drawn tab, `hud_arranger`) |

## Map catalogs

The `SET=` form is produced by `tools/build_catalog.py`, whose `TEMPLATE` (`OpenOf`) is generated into each map collection's own pk3. A change to the grammar means editing `TEMPLATE` and rebuilding every producer:

| Producer | Archive | Build |
|---|---|---|
| `Compendium_PDACatalog` (`zscript/compendium.zs`) | `Addons/CUSTOM/Compendium/Compendium-v1a.pk3` | `python tools/build_catalog.py compendium --stage E:/tmp/cat_comp --pack E:/tmp/Compendium-v1a.pk3` |
| `Compendium_PDACatalog` (`zscript/compendium.zs`) | `Addons/MAPLIB/Compendium/Compendium-v1a.pk3` | `python tools/build_catalog.py compendium --archive E:/M.Doom/Addons/MAPLIB/Compendium/Compendium-v1a.pk3 --stage E:/tmp/cat_comp_maplib --pack E:/tmp/maplib/Compendium-v1a.pk3` |
| `Compendionium_PDACatalog` (`zscript/compendionium.zs`) | `Addons/CUSTOM/compendionium/Compendionium_C.pk3` | `python tools/build_catalog.py compendionium --stage E:/tmp/cat_cc --pack E:/tmp/Compendionium_C.pk3` |

Each build needs its own `--stage` and `--pack`: the tool empties a stage it made and refuses any other non-empty directory. `--pack` writes a copy; install it over the archive while no engine holds it. The same build writes the catalog lump `pdacat/<name>.txt`, which `shell/mapname.txt` (`PDA_MapData.ReadCatalogs`) also reads for mapset titles.

## Open defects

- `PDA_ArcData` hand-copies the arcade's zones, elements and rank ladder with no diff audit (`integrations/arcade/data.txt`).

## Themes

`Addons/CUSTOM/pda_themes` (`Addons/GAMEPLAY/pda_themes.pk3`) holds the themes that are not the PDA's own, the guides for authors of other mods (`DEVELOPING.md`, `docs/`), and their examples.

- A skin or map role, a Service request or a stable member changed here changes in those guides, in the same change.
- `demo.zs` (DEMO tab) and `demoskills.zs` (SKILLS DEMO pages) show every Service answer while `pda_dev` is 1. A new layout, `pda.open` answer or page block gets a row or page there.
- Its repository is public and this one is private. Keep working notes, quotations, paths, names of unpublished mods and links to this repository out of it.
- No file of it names a PDA class. Every class begins `PDAThemes_`, and every include, sound and cvar `pda_themes`.

Unheard by ear: the sounds of `pda_themes`' `tools/make_sound.py`.

### Themes so far

| Theme | Verdict |
|---|---|
| UAC Station (the PDA's `PDA_Skin.Station`) | the default until 2026-12-12. "A bit dull and lifeless", then given a type pass; no complaint since. Its rail is icons only (user, 2026-12-14; `railIconsOnly`) |
| GHOST (the PDA's `shell/ghost.txt`) | asked for as "more project brutality, a little cleaner, more blues", with "ghost in the shell, rudimentary pda" |
| DOOM 1993 (the PDA's `shell/doom93.txt`) | The default since 2026-12-12, "for purists": the engine's own fonts (NewSmallFont, BigFont). First "a very good attempt", "a little TOO true to 1994" (stone status bar, skull, bevels, on black); a title-picture backdrop was "too much", cramped. Redone 2026-12-13 as the overlay the user picked from three mockups ("I like B"): the game dimmed behind glass, gray menu names on a red bar, flat controls, a glass foot band, the melt. Asked with it: a footer with more structure, closer spacing checks, and the list's width given back to the page. Its first wheel (stone blocks, rivets, a skull) was rethought at the user's request 2026-12-14: the menu bent round, dark glass and the red bar at the pointer (`dial*`) |
| Grimoire (`pda_themes/grimoire.zs`) | "I love it". A module of its own: copying it into the PDA "will cause a conflict". 2026-12-14 (user): a bar "top or bottom positioned", "classic fantasy UI": seats on a leather strip with gem-set iron ends (`strip9`); then its side rail, a thumb index of leather tabs in gilt pages (`index9`, `tab9`). Its grained tabs and gilt pages drew as streaks once stretched and were rejected the same day as "weird created wood textures", with the hover (half of the pulled-out open tab) broken: redone in the bar's smooth steel, gold and black leather, hover in `tab9_hot` (`railCellHotArt`) |
| Charnel (`pda_themes/charnel.zs`) | for BlooM, after its walls that rot to meat and pipes. "That transition is AWESOME"; later "too slow": `turnPace=1.8` puts the rot at half a second (2026-12-14) |
| Cybergoth | neon and stained glass. "I love it but it doesn't fit", too near Bloodstained. Kept only at `E:/tmp/cybergoth_backup` |
| Castle, Codec (`pda_themes/<name>.zs`, art by `tools/make_conversions.py`) | for Brutal Wolfenstein and Siren, after the arcade's themes of those names, whose directions the user approved; each goes on the first time in its game (`PDAThemes_Handler.Own`). No verdict yet |
| Console, Brutal | removed at the user's request. `PDA_Skin.Default` stays as the base of the others |
| The Dark Sanctum (`pda_themes/sanctum.zs`) | Doom's hell in church, a wheel and the shatter. Removed 2026-12-12, restored 2026-12-14 at the user's request from the 12-12 copy. Its first rail (a boxed list of stained-glass roundels) was rethought at the user's request the same day: a hymn board of black marble (`board9`, `slot9`) |
| Lost Levels, Decay | removed at the user's request (2026-12-14); copies in `E:/tmp/removed_themes/2026-12-14` (scripts, art, faces, sounds, and the shared files before the edit) |
| Wasteland, PLAIN | removed at the user's request (2026-12-12); copies in `E:/tmp/removed_themes`. `PDA_Skin.Plain` stays as the base the themes name |

| The user said | Apply |
|---|---|
| "focus put on type and text. readable, but lofi" | typefaces first; `textPixel` for pixel faces |
| text larger, wheel entries larger, larger still; fewer, roomier sections | `textScale`, `wheelText`, `wheelShows` |
| the sweep "doesn't make sense in the hexen universe" | a transition that belongs to the universe |
| the blood "needs more detail" | painted detail over repeated strips and gradients |
| a layout builder is "a lot to support"; "make the theme specify it" | skin roles; no player override, no arranging screens |
| "remove pda temporarily" | look at the game without the PDA first |
| "maybe save as an option and then build on it" | a variation is a new theme beside the old one |
| "After the corresponding theme names, display (Bloom) or (Hexen)" | `skin.for`: the game after the name, in lists only |
| "you aren't duplicating or copying existing resources that don't belong to us" | draw every image; compare with `E:/tmp/blood/own.py`, which hashes ours against the games and mods |

### Other modules

- `Addons/CUSTOM/pda_showcase`: the theming demo the user records, a self-playing tour with the profile `roms/PDA Theme Demo.zdl` and its own config. Compile it with the PDA when `PDA_Page`, `PDA_Skin` or a role it names changes.
- Session m-doom-22 works on the map files; message it before editing them.

### Theme harness

In `E:/tmp/grim` and `E:/tmp/d94`; forward slashes in paths:

| Script | Use |
|---|---|
| `grim/comp.sh IWAD mod...` | `-norun`; 57 is clean. A redefinition prints no "Script error": on 127 read the tail of `c.log` |
| `grim/run.ps1 -Out n -Iwad X.WAD -Map M -Files "a;b" -Want "MAP,SKILLS," -Cfg f.cfg [-Title] [-Exe engine]` | visits destinations and saves `shots/n/<LABEL>.png`. Labels in `-Want` each end in a comma; empty visits all |
| `d94/pb.ps1 -Out n -Cfg f.cfg [-Want ...]` | the same on the Project Brutality stack |
| `d94/gprun.ps1 ... -Want "wwwsdwws"` | SKILLS pages: w waits, d and u move, e opens, s shoots |
| `d94/spb.ps1 -Out show -Cfg E:/tmp/d94/sh.cfg -Extra E:/M.Doom/Addons/CUSTOM/pda_themes` | a shot of each moment of the demo |
| `grim/vrun.ps1 -Cfg seq0.cfg -Title`, or `seq1.cfg -Map M`, `seq2.cfg` | the game without the PDA: menus; play and intermission; a late moment of play |
| `grim/frun.ps1` with `fprobe/` | freezes a `PDA_Turn` at five ages, and a page mid-decode |
| `d94/film.sh what IWAD MAP files [-NoMon] [-Ini f]` | films a scene of `d94/rp/zscript.txt` into `d94/rec/f_<what>.mp4`, at about 27 frames a second; `rec.ps1` is the camera. Then the PDA's `tools/make_clip.py` |
| `pdaconv/film.ps1 [-Only theme] [-Mon]` | films the SKILLS clip of each conversion theme in its own game into `pdaconv/rec/<theme>_theme.mp4`; probe `pdaconv/cp` (`rec_plan` names the tabs, `rec_seed` marks the game's monsters and weapons found). Its camera `pdaconv/rec.ps1` runs from PowerShell; `d94/rec.ps1` films red there and needs bash |
| `d94/b.sh IWAD MAP cfg mod...` | UI by keyboard and pointer, and the wireframe's cost |
| `d94/mont.py OUT COLS WIDTH files...` | a contact sheet |

`d94/u.cfg` wears UAC Station at 2560x1440 with the player's nearest filtering and finds; `g.cfg` GHOST; `a.cfg` DOOM 1993. `shots/u4` and `u2` are the present Station. `E:/tmp/blood/mp` is a probe for `rec.ps1` that films two changes of destination in each theme of `mp_skins`; `E:/tmp/d94/irun.ps1` photographs the device at an intermission in each theme of `-Want`.

Numpy, Pillow and fontTools: `C:/Users/e-bla/miniconda3/envs/computer/python.exe`. `pda_themes`' `tools/make_grimoire.py` has noise, relief lighting, metal, stone and leather; `make_fonts.py` and `tools/make_fontuac.py` make faces from OFL sources.

Shipping: the user often has the game open. Check `tasklist` for an engine; pack to `.new`, back up to `E:/tmp`, rename. Backups: `E:/tmp/<name>.pk3.before-<change>`.

### Traps

- The Bash tool collapses backslashes in heredocs: write a script with Write when it holds any.
- ZScript reserves `in`, `let`, `play` and more as method names in any case, and a method and a constant that differ only in case collide.
- Window shape: `run.ps1` ignores `-W`/`-H`; put `win_w` and `win_h` in the cfg, or every aspect test is 16:9.
- A killed engine writes no ini: a probe that needs its cvars kept runs `quit` through `PDA_Page.DeferCommand`.
- `CR_` colors come from a glyph's luminance: flat white makes `CR_GOLD` lemon. `CR_BLACK` runs up to `#505050`; multiply by `PDA_Skin.OUTLINE` for black.
- Text starts six units inside a panel: keep `panelArt` outside that.
- A larger `textScale` overruns any room sized as `PX * u`; use `PDA_Text.Tall`.
- `PDA_NineSlice` clamps an inset to half the image.
- A warped image is one `Shape2D` mesh; slices of `DrawTexture` show steps. Each shape draws once a frame.
- What `DrawRail` draws at less than full opacity must draw once a frame; the transition redraws only a navigation that overlaps the page.
- A theme's change must not move another theme: diff `run.ps1` captures before and after.

## Live runs

| Script (`E:/tmp`) | Use |
|---|---|
| `grim/run.ps1` | Photographs destinations (Theme harness) |
| `setshot.ps1` with `setprobe/` | SETTINGS: categories, a search, an undo of a mod cvar |
| `keyshot.ps1` with `keyprobe/` | SETTINGS: a click on a key's x removes it, a click on UNDO restores it. Run once with `pda_dev 1` for the positions the readout prints, then again with `kp_x`, `kp_y`, `kp_ux`, `kp_uy` in the `-Cfg` file |
| `findprobe_run.ps1` with `findprobe/` | Finds: provenance of a weapon, the reset events |
| `modsprobe/run.ps1 -Out n` with `modsprobe/probe/` | SAVE and LOAD over copies of saves in `modsprobe/saves`, records seeded: no record, same mods, the mod list, another mod setup, codes, the name entry over the mod list |
| `ldprobe_run.ps1` with `ldprobe/` | LOADOUT and NEW GAME: slot table, sets, a launched kit (`-Chosen`), the weapons held and their ammo |
| `pda_audit.ps1`, `pda_audit2.ps1` | ARMORY, BESTIARY, EQUIPMENT, LOADOUT and NEW GAME photographed in each conversion |
| `fatal_text.ps1 -Id <pid>` | The text of an engine's Fatal Error window, which never reaches `-stdout` |
| `engine_sweep.ps1` | Closes the engines a run left behind |
| `demo/batch.ps1 [-Only a,b]` with `demo/dp` | Showcase clips at 2560x1440 60 fps: PDA tours, arcade fights, parry kicks, per game (`demo/games.ps1`). `demo/rec.ps1` films at `i_timescale 0.25`; `demo/finish.sh` encodes to `E:/M.Doom/Captures/pda_demo` |

- Capture with PrintWindow; size from `GetWindowRect`, crop the client area.
- Never pass `-skill`: it autostarts and every handler fires twice. Put skill and map in the cfg or use `+map`. Pass cvars through `-exec <cfg>`. Redirect `-stdout`; `+logfile` produces nothing.
- Keyboard injection never reaches the engine. Call `MenuEvent(mkey, true)` for `MKEY_*`; set `PDA_Input.curX/curY/wheelNet` every tic; click with `Hover(x,y,true)` then `Activate()` in one `UiTick`, which runs outside menu code. A click that must run inside it (a key bind write) goes through `PDA_Input`: set `live`, `curX`/`curY` and bump `moveSeq`, then bump `clickSeq` a tic later; on UZDoom 5 the page performs it in its Drawer (`keyprobe/`). Open a destination with `Menu.SetMenu('CSH_ResultsPage')` then call `PDA_Page.Focus(index)`.
- Run a control for every measurement; require a control difference under 0.05% of the frame.
- Pass `-nomonsters` on the command line; a cfg cannot set it. Set `use_mouse false`.
- Leave Corruption Cards out of unattended runs. Seed the CARDS tab with `pda_cc_deck`/`pda_cc_state` in the `-Cfg` file.
- PROGRESS needs rows for the current `csh_setkey`; seed `csh_score_table` in the `-Cfg` file with `sv_cheats 1`.
- Isolate PB's HUD by diffing `screenblocks 11` against `12`.
