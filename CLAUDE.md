# PDA maintainer instructions

Scope: editing the PDA itself (`Addons/CUSTOM/pda`, shipped as `Addons/GAMEPLAY/pda.pk3`).
Contributor protocols for other mods are in `../pda_themes/DEVELOPING.md` and `../pda_themes/docs/`; reference material is in `README.md`.

Sections Pre-implementation gate through Working principles are shared by the CLAUDE.md files of `joshs_arcade_doom`, `meteor_smash`, `parry`, `pda`, `satans_recall` and `thermal`; change them in all six.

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

- Never use a reserved word as a variable or method name. Keywords match case-insensitively: `Case()`, `States`, `Class`, `Const`, `Replaces`, `until`, `Play()`, `Extend()` and a local `stop`, `play` or `map` break the parse (measured).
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
- Rename a cvar in one pass: grep `^oldname` in `Game_Config/project_brutality.ini` and migrate the key, then grep every archive in the tree, pk3s included, for `FindCVar('oldname')`. A cross-archive `FindCVar` is a string no compiler checks; the reader gets null (`pda_watching`, declared by the PDA, read by `joshs_arcade_doom/csh_classes/feedback.txt`).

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
- Player copy (menu help, notices, SKILLS pages, ARMORY notes) is the fewest plain words: what a thing does and when, the exact rule, `Label: effect` lines, plain category nouns. No chat, no cleverness, no explaining what players know. The PDA's own SKILLS pages are the template (`pda/pda_classes/screens/pdapages.txt`).
- A move that takes more than one input is a MOVE row (`pda_themes/docs/skills.md`, Moves): `Slide=Run + [+crouch]`, `Super kick=Run + [+crouch] -> [+altattack]`. A word is a control with no key of its own (Run, which Always Run may hold), `[command]` the player's keys for it; `+` held together, `->` then, `,` the next press of a series.
- Treat presentation feedback ("unreadable", "too noisy") as a defect report; look for the cause in layout or effect caps before changing sizes or colors.
- Re-measure a cataloged number before relying on it.

## PDA compile

Proof readouts: `pda_dev 1` and `temporal_dev 1`. `temporal_dev`: 1 draws the autosave gate's state, progress and threat counts over play; 2 adds quiet time, lockout, cooldown, secrets and areas; 3 also prints the gate to the console once a second.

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
- `pack.py` skips `.git`, `tools/`, `__pycache__`, `.ruff_cache`, `.gitignore`, `.gitattributes`, and every `.md` except `README.md`, `DEVELOPING.md` and those in `docs/` (`tools/pack.py`, `SKIP_DIRS`, `SKIP_FILES`, `KEEP_DOCS`). `credits.txt` ships; it carries the Font Awesome attribution. `OFL.txt` ships; it carries the license and copyright lines of the typefaces of PDAFACE, FACET, PRAETOR and EMPLOYEE DATA DEVICE.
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
| `python tools/engine_matrix.py [mod dir]` | The mod loads on every engine from GZDoom 4.12.2 up, with the gate's positive and negative controls (Engine requirement). `--before`/`--after` add archives to the load: pass `--after ../pda_themes` whenever the tab, page, skin, chrome or input classes change. |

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
| `pda_classes/shell/` | Page, tab base, skin, skin service, input, bridge, report, status screen, mod presence, monster list, what the player has found, the map's keys and key doors, the main menu's rows (`mainmenurows.txt`), loadout and new-game data, map identity, title quiet, option-row removal, map overlay, face ink, controller pages |
| `pda_classes/screens/` | One destination or modal per file: save panel, settings, layout, a mod's settings and the help pages (`tabmenudoor.txt`), map, new game, loadout, replace UI, BESTIARY, ARMORY, EQUIPMENT, SKILLS, QUIT, guide, the PDA's SKILLS pages, module tab. No screen opens or names another destination. |
| `pda_classes/integrations/` | `ccbridge.txt`, `corruptioncards.txt`, `doom3.txt` (Doom III's menu maps run NEW GAME's choices), `arcade/` (data readers, `tabs/`, results page, main-menu gate, `CSH_StatusScreen`). BESTIARY, ARMORY and EQUIPMENT there run without Arcade Doom; its data adds figures, and its records unlock too |
| `pda_classes/temporal/` | Autosave: `temporal.zs` (`Temporal_Handler`, `Preset`) |
| `mapinfo.txt` | Event handler registration, `statscreen_single` |
| `cvarinfo.txt` | All `pda_*`, `temporal_*` cvars |
| `MENUDEF.txt`, `LANGUAGE.txt`, `KEYCONF.txt` | Options menus, strings, map aliases |
| `TEXTCOLO.txt` | Text colors for themes (`whiteText` and its like) |
| `fontdefs.txt` | `PDAFACE` (display face, `tools/make_font.py`), and the themes' faces |
| `sndinfo.txt`, `sounds/` | The themes' sounds (`tools/make_sound.py`): PRAETOR's destination change `pda/burn` (`cue`); EMPLOYEE DATA DEVICE's menu sounds `pda/edd/*` (`soundSet`), their `$rumble` lines at the top of the file |
| `LOADACS.txt`, `acs_source/`, `acs/` | Corruption Cards bridge ACS; compile `acs/PDACCB.o` from `acs_source/pda_ccb.acs` with acc by hand. Keep it at 868 bytes: a save refuses to load when a module's size changes |
| `graphics/` | Rail icons, UI slices, fonts, `tt_spin0-3`, the themes' art (`pda93`, `pdaghost`, `pdafacet`, `pdapraetor`) |
| `filter/` | Lumps for one game: `keyconf.slots` in `game-heretic` and `game-hexen` slots those games' weapons for a foreign player class (PB's marine). The arcade carries identical copies; `tools/audit_mapname_copies.py` compares them |
| `pda_iwadnames.txt`, `pda_loadout_tree.txt`, `pda_loadout_forbidden.txt`, `pda_weapon_art.txt`, `pda_magazines.txt`, `pda_kit_ammo.txt`, `pda_weapon_crops.txt`, `pda_weapon_walks.txt`, `pda_weapon_models.txt`, `pda_equipment.txt`, `pda_faceink.txt`, `pda_game_items.txt`, `pda_game_facts.txt`, `pda_game_options.txt` | Data lumps |
| `tools/` | Pack, audits, generators |

## Framework

- Every navigable screen is a `GenericMenu`. A Menu takes `M_Responder`'s first branch (`menu.cpp:619`), receives absolute mouse coordinates (`menu.zs:226-259`), and opens in a level, at the title and over an intermission. A `StatusScreen` receives only `InputEvent`s, which carry no cursor (`screenjob.zs:49`).
- An open menu pauses the playsim (`p_tick.cpp:56-72`), except while LAYOUT's look stick turns the view (`Menu.OnNoPause`, `PDA_TabLayout.UpdateLive`). `G_Ticker` ticks the screen job every tic (`g_game.cpp:1347-1353`; measured `menuOpen=1 paused=0`), and `Menu.Ticker` runs every tic (`menu.cpp:801-806`). Drive animation from `PDA_Page.pageTic`.
- ZScript has no mutable statics. State shared between ui objects lives in `ui` fields of a `StaticEventHandler`: `PDA_Input` (pointer and input counters) and `PDA_Bridge` (intermission figures and handshake).
- `PDA_Input` counters are running totals. `PDA_Page.DrainInput` subtracts the last value seen, every frame, and hands the active tab deltas through `Nav`, `Wheel` and `Hover`.
- Enter and a click both reach `PDA_Tab.Activate`. `PDA_Page.actByPointer` is true only while `PerformClick` runs; hover state stays live under a resting pointer. Every `Activate` picks its target with `ActTarget` and guards a pointer-only control with `ByPointer` (`shell/tab.txt`).
- `PDA_Page` translates keys itself: `TranslateKeyboardEvents` is false and `MenuKeyFor` copies `M_Responder`'s table, which drops Shift (`menu.cpp:657-672`). `Secondary` sends Shift+Enter and pad Y to `Toggled`. Pad X calls `Remove`; Backspace goes to `TypedKey`.
- `PDA_Input.padLast` is the device pressed last: a controller's `MenuEvent` or raw pad key sets it, a keyboard key, a click or `pda_mouse_slack` pixels of pointer travel clears it, and `InputProcess` does the same in play; `pda_dev 1` prints each change as a `KEYS` line. A probe's `MenuEvent(mkey, true)` is a controller press, so its captures show controller prompts unless the cfg sets `pda_key_icons 1`.
- On UZDoom 5 a click is latched at the end of one frame and performed at the top of the next `Drawer`; console commands queue through `DeferCommand` for the same place. Other engines act inside the input event (Engine requirement).
- An open entry or prompt is modal. `Focus` aborts both.
- A controller key the menu leaves untranslated (the right stick, thumb presses, Back, paddles), other than Y and the triggers the page uses, reaches the destination's `PadKey`, presses and releases (`PDA_Page.TakeInput`). MAP holds the action its automap bind names (`+am_pan*`, `+am_zoom*`, `am_gobig`, `am_zoom`), so Customize Controls' Automap Controls rebinds it; where the automap binds the right stick to nothing (uzdoom.pk3 `engine/commonbinds.txt`), up and down zoom and sideways orbits. The D-pad reaches `Nav`, which pans in both views. Under the overlay's held automap key, `PDA_MapOverlay.PadMove` hands a controller key with an Automap Controls bind to the same `PadKey` and swallows it until its release or the automap key's (the engine's defaults: D-pad pans, LB and RB zoom, `engine/commonbinds.txt`); a key bound to a `KeptCommand` stays the player's, and the sticks always move the player (polled through their binds, `c_buttons.cpp` AddAxes). Measured 2026-12-30 through PDA_TabMap.PadKey with real binds (`mprobe`): RB zoom 1 to 2.5, D-pad right focus -64 to 221; the overlay's events are untested (a ui probe cannot write an InputEvent). The controls strip names those keys on a controller (`PadKeyFor`). `pda_dev 1` prints a `MAP pad` line per key. Measured 2026-12-30 (`E:/tmp/d3menu/mshot.ps1` with `mprobe`, PadKey and Nav driven directly; no controller on the machine): 3D orbit distance 683 to 276 for a held second, flat zoom 1 to 2.5, D-pad pan.
- `PDA_Page.Drawer` draws the footer, transition and prompt after the tab body, because a body may return early.
- Where the game shows its own screens the device shows them through its ground (`PDA_Backdrop`, `shell/backdrop.txt`; user, 2026-12-19: "on the WAD start screen, I would like the native mod graphics to show through on start, and switch to the theme when the map is in progress", then the UI rows "Opening Backdrop: Native/Conversion Mod/PDA" and "Intermission: Native/PDA", where "if the conversion mod overrides the native intermission graphic, that should be considered native"). `PDA_Page.GameArt` leaves out ground art, light and wire at the title (`pda_backdrop_opening`) and at an intermission (`pda_backdrop_intermission`); at the title the theme's ground covers the picture at `pda_opening_cover` (0.6), at an intermission the default theme's ground (black, `PDA_Page.DarkGlass`, `PDA_SkinService.DefaultTheme`) at `pda_inter_cover` (0.7, the default theme's own dim; 0.9 read as black) whatever theme is worn; with the backdrop set to PDA the theme's ground covers the title or intermission whole (`covers`), since a see-through theme let the picture show brighter under PDA than under Native (user, 2026-12-21) (user, 2026-12-20: "Match the one being used on the default theme"; 2026-12-21: title backdrops 20% darker, 40% to 60%, and the default theme's own dim lightened 0.90 to 0.70, "it's too dark", the intermission keeping 90%). The intermission defaults to PDA (user, 2026-12-20), the opening to Conversion Mod, which shows the theme's ground where the engine's title is the game's own (user, 2026-12-30: "falling back to PDA if there isn't one"; `PDA_Backdrop.OpeningMode`, `PDA_MapData.ModTitle`: a TITLEMAP, or on UZDoom 5 a title picture from an archive after the IWAD other than the engine's `lights`, `brightmaps` and `game_widescreen_gfx`); a level shows the theme. Opening: Conversion Mod lets the engine's title show (a TITLEMAP when an archive holds one, VkDoom `d_main.cpp:1516-1520`: PB's, Ravik's sounds' after it; else the title page and demos); Native draws the title picture over it (`PDA_Backdrop.Draw`: the last MAPINFO/ZMAPINFO `titlepage`, else TITLEPIC, else TITLE; on the PB profile DoomChristmas's TITLEPIC). Intermission: Native or PDA (values 0 and 2 of `EBackdrop`; any value but PDA is Native). Native shows the picture the status screen draws under the page (exitpic, enterpic or INTERPIC, a conversion's own included), never another status screen (user, 2026-12-20: Native is "only about the art showing behind the pda intermission screen", not the game's real intermission screen). `pda_dev 1` prints `BACKDROP` lines. Probes: `E:/tmp/volspk/vcap.ps1 -Set '+set pda_backdrop_opening N'` (title, `vprobe`; TEST 2 walks the cursor down 14 rows), `E:/tmp/volspk/icap.ps1 -PB -Combos "SKIN:BACK,..."` (intermission, `iprobe`).
- The footer's row holds the master volume's speaker (`PDA_Volume`, `widgets/volume.txt`; user, 2026-12-19: "a speaker that presents a slider on click"), `PDA_Layout.REG_SPEAKER`: left of the button, or at the content's right edge where the row has none, as tall as the row and wide enough for the skin's `buttonArt` ends (`PDA_Volume.Width`). `PDA_Layout.FootLeft` is where the row starts; the destination's legend (`DrawLegend`) and the arcade's status readout stop there. A click on the speaker shows a vertical slider of `snd_mastervolume` in a panel above it; the page routes the input: a press on the speaker or the panel goes to it first (`CLK_VOLUME`), a press elsewhere while it shows only puts it away, a held press drags it (`Hold`, as `heldGrip`), the wheel over either steps `STEP` and shows it, and while it shows the arrows step it and Enter or Esc put it away. Destinations see the pointer at -1, -1 while it is over the speaker or the panel. The writes run where `PerformClick` and `DrainInput` run, menu code on every engine. `pda_dev 1` prints each change as a `VOLUME` line. Probe: `E:/tmp/volspk/vcap.ps1 -Out <dir> [-Profile <ZDL name>] [-Map MAP01] -Set '+set snd_mastervolume 0.5' -Combos "SKIN:NAV:EDGE:TAB:TEST,..."` with `E:/tmp/volspk/vprobe`; TEST 1 clicks the speaker, clicks the track at a quarter, rolls two notches up and sends Esc, printing the volume after each.
- `PDA_Page.OnDestroy` calls `OnLeave` on every tab; release engine resources there. Take video frames from `PDA_ClipShelf` (`../pda_themes/docs/classes.md` Lifecycle and drawing).
- The menu rebuilds every tab on each open. Data that costs a lump walk lives on a static handler: map lists and titles in `PDA_MapData` (`shell/mapname.txt`), save records and the mod stamp in `PDA_SaveStampHandler` (`screens/savestamp.txt`).
- `PDA_Bridge.LevelIsRun` and `RunPawn` exclude the title map and demos, which raise every game event.
- Play code keyed on `consoleplayer` or a `nosave` cvar differs per machine, so it returns when `multiplayer`: the run kit and the autosave. NEW GAME and `map:` refuse a netgame with `PDA_Page.NetRefusal`.
- A map for which any Service answers `practice.map` keeps no finds and gets no autosave (`PDA_Bridge.Practice`; `../pda_themes/DEVELOPING.md` Practice maps). So does a game's own menu map, a start map of its `pda_game_options.txt` section (`PDA_GameOptionMaps.Here`: Doom III's MAP51, MAP52, MAP57; measured 2026-12-30, its autosave on MAP51 gone). Arcade Doom asks `ParryRange_Service` the same for its records (`CSH_Records.Practice`); the training range (`Addons/CUSTOM/training_range`) answers for its map.
- `PDA_TitleQuiet` parks other mods' HUDs on the title map only and restores them from `WorldUnloaded`, from `OnUnregister`, when `pda_title_quiet` turns off, and on `ShowAll` (`shell/titlequiet.txt`).
- THIS MAP is the PDA's own screen; Arcade Doom fills in its figures (user, 2026-12-21: "I want the PDA to own that functionality and it should work 80-90% and have additional info filled in with arcade"). `PDA_MapRun` (`shell/maprun.txt`, a level handler, so saves carry it) splits monster deaths as the arcade's `SlayerOf` does: the player's kills, infighting, the map's. At `WorldUnloaded` it publishes `pda_last_run` (`ERun`) and `pda_last_tally` (the player's kills by monster, grid rows with SPRITE, NAME, COUNT, HP and CLASS) and counts a finish in `pda_map_finishes` under `PDA_MapKeys.RecordKey`. THIS MAP draws the map name, the engine tally, KILLS, INFIGHTING, ENVIRONMENT, TIMES CLEARED and that roster; a banked arcade run (`csh_last_summary`) replaces the summary and roster with the arcade's and adds score, grade, chains, set figures, hit zones and elements. The page opens at every intermission (`CSH_StatusScreen.Mode`: the arcade's `csh_tally_page` where it loads, else in place of the tally). Proof: `E:/tmp/volspk/icap.ps1 -Zdl E:/tmp/volspk/noarc_nocc.zdl -Map MAP02 -Set "+set ia_mix 1"` (4 kills, 1 infighting, 1 environment).
- Arcade grid rows: `SPRITE;NAME;COUNT;HP;TOOK;RESISTS;CLASS` joined by `|`, shared by THIS MAP (`csh_last_tally`, `pda_last_tally`), BESTIARY (`csh_bestiary`) and PROGRESS. A cell shows its count where the tab's `CellCounts` says so (the arcade's by default, THIS MAP always); the card's ELEMENTS line needs a RESISTS field. RESISTS holds each element's damage taken in percent, `LO/HI` where that element's weapons differ, `:`-joined (`PDA_GridTab.ResistRange`; the arcade's AGENTS.md, Species factors). BESTIARY's card draws it as five cells, THIS MAP's and PROGRESS's as one line. `PDA_GridTab.UsableRow` accepts 3 or more fields. A new grid source uses this format.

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
| `make_icons.py` | Outlined full-color icons: rail, element, carets; and `STENCILS`, white glyphs with no outline for icons a page draws in the skin's ink (the volume speaker). `joshs_arcade_doom/tools/make_icons.py` draws the arcade's `cshicon` set from this file's `ELEMENTS` through `element_frames`. `make_icons.py NAME CODEPOINT OUTDIR` writes a consumer's `NAME.png` and `NAME_r.png` into its own tree (`pair`). |
| `make_retro_icons.py` | The rail icon set: 1-bit `_r` icons, which a theme asks for with `iconSuffix=_r` (BARE-ASS IN HELL, GHOST; `pda_themes`' CHARNEL, WASTELAND) |
| `make_padart.py` | `graphics/pdafacet/pad<size>.png`, `graphics/pdapraetor/pad<size>.png`: the two themes' controller buttons (`padArt`), one strip of 29 cells per height; `PDA_PadArt` (`widgets/padart.txt`) holds the cell order and the heights. Standard library only; about 40 s |
| `make_font.py` | `PDAFACE`; its `render` also draws the arcade's `CSHARCADE` (`joshs_arcade_doom/tools/make_font.py`) |
| `make_clip.py VIDEO_OR_FOLDER...` | `.ivf` clips for SKILLS pages, from video files, into `clips/`. The PDA's pages (`screens/pdapages.txt`) play `pda_<page>.ivf`, filmed by `E:/tmp/d94/film.sh`. DEVELOPERS is a short cut of `pda_showcase` (all eight themes, each on its own destination and its own map) filmed with the probe `E:/tmp/blood/dp` through `E:/tmp/demo/rec.ps1`; LAYOUT is PB HUD dragged in the editor, then Glory Kills' HUD and Gearbox's weapon blocks arranged in play, `E:/tmp/meteor/probe_layoutfilm/film.ps1` (it loads `pda_themes`, whose adapter gives PB HUD the span that keeps it under the pointer). Film off screen with `E:/tmp/demo/rec.ps1`: `E:/tmp/d94/rec.ps1` films its window on screen, and those frames came out red, the red channel full on every pixel (2026-12-16) |
| `make_art93.py` | The BARE-ASS IN HELL theme's art, `graphics/pda93/`: the glass foot band, the menu's red bar, the melt; its type is the engine's own fonts. Needs numpy |
| `make_fontghost.py`, `make_artghost.py` | The GHOST theme: `GHOTEXT`, `GHOHEAD`, `graphics/pdaghost/`. The same |
| `make_artfacet.py [part...]`, `make_artpraetor.py [part...]` | The art of FACET (`graphics/pdafacet/`) and PRAETOR (`graphics/pdapraetor/`), drawn with `themeart.py`; each part seeds its own generator. Moved from `pda_themes` 2026-12-15, regenerated byte for byte. Numpy and Pillow: the `computer` env below (Theme harness) |
| `make_fontthemes.py [--fetch] [FONT...]` | FACET's and PRAETOR's faces, `FACTEXT`, `FACHEAD` (`graphics/pdafacet/font`), `PRATEXT`, `PRAHEAD` (`graphics/pdapraetor/font`), and their `fontdefs.txt` block, from OFL sources in `PDA_FONTS` (default `E:/tmp/grim/fonts`; `--fetch` downloads them). Then rerun `make_faceink.py` for the PDA. Needs fontTools |
| `make_sound.py [name...]` | `sounds/pdapraetor/burn.wav`, PRAETOR's `cue`; `sounds/pdaedd/*.wav`, EMPLOYEE DATA DEVICE's beeps (`soundSet`), at -18 to -24 dBFS over their loudest tenth of a second |
| `make_mapart.py` | `graphics/pdaui/map_base.png`, `map_glow.png` (`PDA_MapFigure`) |
| `make_bars.py [theme...]` | The bars of GHOST and BARE-ASS IN HELL (`pdaghost/strip9`, `bracket9`, `pda93/strip9`); BARE-ASS IN HELL's open name uses its list's `row9.png` |
| `../pda_themes/tools/make_faceink.py MOD_DIR [--engine PK3]` | `pda_faceink.txt`: each FONTDEFS face's capitals in its line, and with `--engine "Source Ports/UZDoom 5.0.3/uzdoom.pk3"` NewSmallFont's and NewConsoleFont's. Rerun for the PDA with `--engine`, and for `pda_themes`, when a face changes |
| `make_turnart.py` | `graphics/pdaui/turn_shade.png` (`PDA_Turn`) |
| `make_notice.py` | `graphics/tt_spin*.png` from `tools/art/` |
| `make_iwadnames.py` | `pda_iwadnames.txt` |
| `make_loadout_tree.py [pb.pk3 [ADDON...]]` | `pda_loadout_tree.txt`, PB and its add-ons as `make_equipment.py` reads them |
| `make_magazines.py [archive...]` | `pda_magazines.txt`: weapons whose own code reloads one ammo from the other, with the size the reload stops at; NEW GAME fills those magazines, ARMORY names the reserve as AMMO and the size as MAGAZINE. Reads the conversions and the weapon mods by default (`DEFAULT`); `METERS` skips a second ammo that holds a charge or count the weapon builds itself (Russian Overkill's Mutilator, Powercube, Pushka, Stachanov, Violator). Rerun when a conversion or weapon mod updates |
| `make_kit_ammo.py` | `pda_kit_ammo.txt`: weapons whose own pickup gives no ammo and that a CustomInventory pickup hands out with their ammo (WEAPON;AMMO;AMOUNT, the smallest such pickup), read per game of `tools/games.py`, pk3s only; NEW GAME gives that ammo with a kit's weapon (`LoadKitAmmo`). Rerun when a conversion updates |
| `make_game_items.py [uzdoom.pk3]` | `pda_game_items.txt`: every engine inventory class and the games whose DoomEdNums place it; EQUIPMENT drops another game's class that a mod's same-named sprite would picture. Rerun when the engine updates |
| `make_weapon_models.py [pb.pk3]` | `pda_weapon_models.txt`: the angle sheet PB ships for each weapon and upgrade pickup (`GRAPHICS/voxel-sprite-renders`), for ARMORY |
| `make_equipment.py [--accept] [pb.pk3 [ADDON...]]` | `pda_equipment.txt`: PB's equipment cards, ammo art, weapon modes, effect pickups and upgrades, by name, for ARMORY, EQUIPMENT and `PDA_PowerFinds`; plus ARMORY's notes, pages and figures from `tools/armory_hand.txt` (ARMORY). An ADDON loads after PB and declares cards, wheels and upgrades through PB's classes; with no arguments, the newest file of each `ADDON_GLOBS` pattern (Project Brutality Extended, below). Run it with the player's PB pk3 named: the default picks the newest staging pk3, and a newer PB moves the hand lines' states |
| `make_game_options.py` | `pda_game_options.txt`: what a game asks for before a new game, for NEW GAME's column of them (`PDA_GameOptions`). A recipe (`RECIPES`) names the game's base class, the properties its options declare and the cvars it reads (Brutal Doom Platinum: `BDPModifier`, `bdp_active_modifiers`, `bdp_unlocked_modifiers`, `bdp_modifiers_allunlocked`); every class under the base is a row, its icon resolved to the full path that wins in the game's archives. A valued recipe lists rows that set an int cvar to one of their values, gated by the game's unlock cvars, on the start maps it names, and checks every `SCRIPT_` and `LINE_` constant of its driver on each of those maps (Doom III: `integrations/doom3.txt`). Rerun when the game updates |
| `make_game_upgrades.py` | `pda_game_upgrades.txt`: each Doom 2016-style game's mods, upgrades, masteries, suit items, runes and currency from its archives (readers in `tools/game_upgrades/`), and its shop. Rerun when one of those games updates |
| `make_game_facts.py [--accept]` | `pda_game_facts.txt`: ARMORY and EQUIPMENT facts per game from `tools/armory_games.txt` (figure, note, page and item lines; ARMORY section), checked against each game's archives (`tools/games.py`). Each line names the states it describes; `tools/armory_games.lock` holds their hashes and a run fails when a game changes one: re-read those states, fix the lines, rerun with `--accept` |
| `make_weapon_walks.py GAME=LOG ...` | `pda_weapon_walks.txt`: the frames of each IN HAND step a loaded gun plays past a jump, per game, for the steps where that differs from the fall-through (`CSH_Armory.WalkAt`, `PDA_WeaponView.Replay`). `weapon_states.py` parses the scripts the engine compiles (root DECORATE and ZSCRIPT and their `#include`s, first definition winning) into state graphs; `state_jumps.py` runs each jump: `A_JumpIfInventory`, `A_JumpIf`, `A_Jump` at 240 of 256 or more, and the ZScript action functions and state blocks the game writes, under a model player holding the weapon, full magazines and reserves (one short of full in a reload step), cvars at their CVARINFO defaults, and nothing else. Magazines are the weapons' ammo types, `pda_magazines.txt`, and what a weapon's reload states give. A played-once step ends at the loaded idle or at a reload label. Same logs as `make_weapon_crops.py`; a class is written only when this tool's own walk reproduces every step the PDA dumped (DEHACKED edits are invisible to it: Legacy of Rust's plasma rifle and BFG). In a game of `LAYERED` (ro, guncaster, trailblazer, painslayer) `psprites.py` replays each weapon tic by tic with every psprite layer, as `PlayerPawn.TickPSprites` runs them: from Select to the idle's cycle, then each button held until a layer takes it; a step where a layer other than the weapon layer paints (every step, when one paints in the idle) gets a sixth field, each frame's layers (`LAYER:LUMP:DX:DY[:OPTS]` joined by `+`, `=` the weapon layer alone at rest). Those rows ship when every label a painting layer ran from walks in the PDA as here: its `chain` rows make the next `pda_dev` run print `CHAIN` lines, so a new game takes two runs. A class whose IN HAND page holds another label takes its steps from the page and gets no simulated rows (Painslayer's chaingun); a page that names or drops a button's label leaves that button's step out (Russian Overkill's mode-switch reloads, `RELOAD=-`). Russian Overkill takes one log per player class in one run. A game of `UNMODELED` (hd: its guns keep their rounds in `weaponstatus[]`, which the model reads as empty) gets no rows; a run with its log drops those it had. Brutal Doom Platinum, Siren and Golden Souls start overlays too and stay single-layer until reviewed. Rerun when a game updates, then `make_weapon_crops.py` from a fresh run |
| `make_weapon_crops.py GAME=LOG ...` | `pda_weapon_crops.txt`: one ARMORY framing box per loop step, from the alpha bounds of the frames a `pda_dev 1` run that opens ARMORY prints as `CROP <class> <step> <lump>...` lines (`PDA_TabArmory.ReportLoops`); a layered step's `LAYERS` line frames it by its layers at their offsets. One log per game in `tools/games.py` (Hexen once per class; the harness's `run_<game>_<suffix>.log`); it reads each game's archives as the engine stacks them: `game_widescreen_gfx.pk3`, `filter/` folders, WAD sprite markers and TEXTURES lumps in pk3s and WADs, comments stripped. A row applies where the step's first frame, that frame's size and its last new frame match (`CSH_Armory.CropAt`); a step without one is framed by its frames' rectangles (`PDA_WeaponView.FramesRect`). Rerun after a change to `armory_hand.txt` pages or to a game's art |
| `make_addon_rows.py BASE LOG ADDON...` | Walk and crop rows for the weapons add-on archives declare, over any game (user, 2026-12-20: "I can never code them all"): BASE a `games.py` `GAMES` or `BASES` key, LOG a `pda_dev 1` ARMORY run of BASE plus the ADDONs (`E:/tmp/genw/live.ps1` runs the PB stack with the seven loadable PB add-ons), each ADDON a path under `E:/M.Doom`. The stack runs through both generators as the game `*`; only classes an ADDON declares get rows, walk rows under `*` (`CSH_GenLump.ForGame` hands them to every game, PB and Doom included), crop rows by class. BASE's own rows never change; the src lines of add-ons an earlier run named stay. Rerun when an add-on joins a profile or updates |
| `build_catalog.py` | Map-collection catalogs inside their own pk3s (Map catalogs) |

New rail icons need a Font Awesome line in `credits.txt`.

## Quick reference

| Task | Use | Location |
|---|---|---|
| Add a built-in destination | Subclass `PDA_SharedTab`; set `Label`, `Order`, `Contexts`, `Listed` | `shell/tab.txt`, `screens/` |
| Add a destination | Subclass `PDA_GridTab`. Build its rows from engine classes and show Arcade Doom's data as extra figures; gate `Listed()` on `PDA_Presence.Arcade()` only when every row is arcade data (PROGRESS) | `integrations/arcade/tabs/` |
| Give a framework tab an icon | `CSH_ResultsPage.IconFor` (SAVE, LOAD, exact `PDA_TabSettings`); the page's answer wins over the tab's | `integrations/arcade/resultspage.txt`, `shell/page.txt` |
| Read another mod's state | Cvars by name; `ServiceIterator.Find("<Service>")` | `integrations/` |
| Change a member that other mods' tabs call | `../pda_themes/docs/classes.md` Stable members | `shell/`, `widgets/chrome.txt` |
| Choose a color | A `PDA_Skin` role | `shell/skin.txt` |
| Play a menu sound | `PDA_Sound.Start("menu/choose")` in place of `Menu.MenuSound`: it plays the worn theme's own (`soundSet`, published as `pda_sound_set`); a cue through `S_StartSound` takes `PDA_Sound.Of` | `shell/sound.txt` |
| A theme's own transition | `turnDraw`, `turnTime`, `turnVeil` in its roles; `PDA_SkinService.Build` keeps its Service as `turnBy`, which `PDA_Turn.Call` asks `skin.turn` each frame inside `PDA_Clip.Push` of the box (pda_themes docs/themes.md, Drawing a transition) | `widgets/turn.txt` |
| The skin's `cue` | `PDA_Page.Focus` plays it through `PDA_Sound` as the transition starts; the arcade results page adds `intermission/nextstage` where the skin names none | `shell/page.txt` |
| Add a skin role | A `PDA_Skin` field with its default in `Plain()`, the parent, a line in `PDA_SkinService.Set` or `ArtSlot`, a row in `../pda_themes/docs/themes.md` Roles or Art roles | `shell/skin.txt`, `shell/skinservice.txt` |
| Change the navigation | `PDA_Tabs` (side rail), `PDA_List` (side menu), `PDA_Bar` (a menu or rail along the top or bottom), `PDA_Wheel`; `PDA_Page.MakeRail` builds the one `Form` (`pda_nav`: Auto, Menu, Rail, Wheel; Auto is the skin's `nav`), `NavEdge` (`pda_nav_edge`: Auto, Left, Right, Top, Bottom; Auto is `MenuEdge`/`RailEdge`) and `IconsOnly` (`pda_rail_names`; Auto is `railIconsOnly`) pick. The wheel stands on the left and needs `wheelArt` (`PDA_Skin.HasWheel`): Grimoire, Charnel and Wasteland (user, 2026-12-15: "The wheel is corny. It should only be on the left and only for select themes"); without one, Wheel falls back to the skin's own and UI lights Auto. UI shows Navigation, then Position for a menu or rail and Rail Shows for a rail (`PDA_TabReplaceUI.RowKind`, user: "totally contextual on the ui page"), then BACKDROP's Opening and Intermission, then Controller Buttons while the engine's controller support (`use_joystick`) is on (`PadRow`; user, 2026-12-30); the Toggle System UI label stands inline left of its switch, over it only where the line is wider than the page (`DrawSwitch`); with the arcade, its column holds Follows Theme, its themes, then Callouts as chips and HUD as a toggle (`csh_callouts`, `csh_hud` by name, `Switched`; user, 2026-12-21: "This is just a broader setting", then "below the theme list", "a proper toggle"); PDA Settings keeps every row (`audit_dials.py`). A column taller than the room scrolls with the cursor, as the stacked layout does (`navTall`). Bar and rail cell art is nine-slice at the bar's or row's height; art whose two insets on an axis meet stretches its bands to fill (`PDA_NineSlice`), since a menu's bar is shorter than a rail's. A bar keeps `AIR` (5 units) inside its strip's bands, and its icon's room holds `iconRingArt` (`PDA_Bar.Socket`). Overflow: `PDA_List` and `PDA_Bar` scroll a window that keeps the open one in view (`Roll` wraps round), `PDA_Tabs` compresses its rows; measured with `E:/tmp/navmx/manytabs` (20 extra destinations, `navprobe_count`). TAB and Shift+TAB step destinations round (`PDA_Page.DrainInput`, `viewSeq`), and a controller's RB and LB, which the menu sends as the page keys (`MenuKey`; user, 2026-12-18); the triggers page instead (`TakeInput`) | `widgets/tabs.txt`, `list.txt`, `bar.txt`, `wheel.txt`, `nineslice.txt` |
| Shape a theme's controls | Roles `controlForm` (`flat`, `cut`, `pixel`, `bevel`) and `chipArt`/`chipOnArt`; every switch, chip, handle, radio, segment and key cap draws through `PDA_Chrome.Body` or that art | `widgets/chrome.txt`, `widgets/keycap.txt`, `../pda_themes/docs/themes.md` |
| Change a theme of the PDA's | A Service of roles on the parent (`PDA_Skin.Plain`): BARE-ASS IN HELL (`PDA_Doom93`), EMPLOYEE DATA DEVICE (`PDA_EmployeeData`), GHOST (`PDA_Ghost`), FACET (`PDA_Facet`), PRAETOR (`PDA_Praetor`); `PDA_SkinService.Rank` orders them after the default | `shell/doom93.txt`, `shell/edd.txt`, `shell/ghost.txt`, `shell/facet.txt`, `shell/praetor.txt`, `shell/skin.txt` |
| Put on a PDA theme the first time in its game | `PDA_SkinPairing.Paired`: FACET for `PDA_Presence.Game` "siren", PRAETOR for `PDA_Presence.Doom2016`; `pda_skin_paired` keeps it to once. A module pairs its own themes (`pda_themes` `PDAThemes_Handler.Own`, `pda_themes_worn`) | `shell/skinpairing.txt` |
| List or set the theme | `PDA_SkinService.Themes`, `Theme`, `SetTheme` | `shell/skinservice.txt` |
| List values OptionValues cannot hold | Subclass `PDA_ListRow` as `OptionMenuItem<X>` | `widgets/listrow.txt` |
| Choose a font | The threaded `Font f`; `PDA_Page.ReadFace(f)` for prose | `shell/page.txt`, `ReadFace` |
| Size text | `PDA_Text.Scale(f, px, u)` | `widgets/text.txt`, `PDA_Text.Scale` |
| Center a label in a box | `PDA_Text.MidTop(f, scl, top, h)`, `page.PMidTop` for PText: on the face's capitals (`PDA_FaceInk`, `pda_faceink.txt`); `pda_dev 1` prints each face's FACE INK row | `widgets/text.txt`, `shell/faceink.txt` |
| Lay out | `u = PDA_Layout.Scale(W,H)`; `PDA_Rect` splits | `widgets/layout.txt` |
| Clip | `PDA_Clip.Push` / `Pop` (intersects with the current clip) | `widgets/layout.txt`, `PDA_Clip.Narrow` |
| Scroll a region | `PDA_Scroll.Begin`/`End`; hit-test with `Inside`. Every drawn scrollbar (`PDA_Scroll.Draw`, `PDA_Grid.DrawBar`, `PDA_GridTab.DrawScrollBar`) shows a `PDA_Grip`, listed on `PDA_Input.grips` for the frame; `PDA_Page.DispatchClick` takes a press on one before the row under it and drives it while held (`heldGrip`), Hover and Press held off meanwhile (user, 2026-12-18: dragging a scrollbar changed the row's setting). A new bar shows a grip the same way | `widgets/scroll.txt`, `widgets/grip.txt` |
| Nest a grid in a scroll | Grid draws every row; host calls `RevealScreen` and gates hits with `Inside` | `shell/gridtab.txt`, `PDA_GridTab.RosterUnbounded` |
| Ask for text or yes/no | `PDA_Page.OpenEntry` / `Confirm` → tab `TextEntered` / `Confirmed` | `shell/page.txt`, `OpenEntry`, `Confirm` |
| Act on Enter or a click | `ActTarget`, `ByPointer` | `shell/tab.txt` |
| Run a console command | `PDA_Page.DeferCommand` | `shell/page.txt`, `DeferCommand` |
| Resolve the skin without a page | `PDA_SkinService.Resolve`; rebuild when `Stamp` changes | `shell/skinservice.txt` |
| Resolve the face without a page | `PDA_Page.DeviceFace(skin)` | `shell/page.txt`, `DeviceFace` |
| Change how the map draws actors | `PDA_TabMap.EMapLook` (`pda_map_style`); a value a mod may set is a `PDA_MapTheme` role (`../pda_themes/docs/maps.md`, `shell/maptheme.txt`); `pda_dev 1` prints the cost of lines and figures | `screens/tabmap.txt`, `widgets/mapfigure.txt` |
| Change the automap overlay's keys | `PDA_MapOverlay.InputProcess`: a tap of the `togglemap` key opens or closes the map, a press past `pda_map_tap` moves it (`NavPress`, `NAV_KEYS`), and a key bound to one of `KeptCommand`'s commands stays the player's. `DrawModes` names both in the map's upper left corner and lights the hold while it lasts. The press that starts a hold on an open map closes the engine's and `kept` holds this one up, so `automapactive` is false until the map closes; `pda_map_up` is true for as long as the map shows, and a mod that hides its overlays under the automap reads both. The handler is last in Order (`OnRegister`), so the map covers every other handler's overlay; in a save made before that, from the next map on. Reopening the engine's takes a console command, which runs only in a menu's event, and a menu eats the keys pressed while it is up (gzdoom g4.14.2 `menu.cpp`, `M_Responder`) | `shell/mapoverlay.txt` |
| Name a map, list the stack's maps | `PDA_MapName`, `PDA_MapData.Get` | `shell/mapname.txt` |
| Draw a destination's keys | `page.DrawLegend(f, what, keys, left)`: Action - Key pairs on the hint line (`PDA_Legend`). On a controller `PDA_Legend.Shown` draws the page keys as the buttons that do the same; write `"M|Pad_Y"` where a pad button reaches a letter key's action, and leave a key with none as it is | `shell/page.txt`, `widgets/legend.txt` |
| Show a move's inputs | `PDA_MoveChain` (`Read`, `StepWidth`, `DrawStep`): `[command]` as the player's keys, a word as `PDA_Keycap.Control`, `+` `->` `,` as geometry. SKILLS' MOVE block shares the key column with adjacent KEYS blocks (`PDA_Guide.KeyColumn`, `MoveRow`) | `widgets/movechain.txt`, `screens/guide.txt` |
| Show a command's keys | `PDA_Keycap.DrawCommand` / `ShownFor`: the binds on the device shown (`PadShown`: `pda_key_icons`, else `PDA_Input.padLast`), drawn in `pda_pad_style`. A binding editor lists every key, each by `PDA_Keycap.Draw` when `IsPad` | `widgets/keycap.txt` |
| Name an item | `PDA_Monsters.ItemNameOf`: the Tag, else the noun of its pickup message (Brutal Doom Platinum tags no ammo), else for ammo the shortest name its pickup subclasses give (BlooM). ARMORY's AMMO and EQUIPMENT both use it | `shell/monsters.txt` |
| Show a slider's value as words | Subclass `PDA_WordSlider` as `OptionMenuItem<X>`; override `Words` | `widgets/wordslider.txt` |
| Host an engine option row | `PDA_TabSettings` (`BeginBind`, `RunCommand`, `BeginField`) | `screens/tabsettings.txt`, `screens/borrowedmenus.txt` |
| Add a settings-backed tab | Subclass `PDA_TabSettings`; override `RootMenu`, `Searchable`, `RowHelp` | `screens/tabsettings.txt` |
| Lay out HUD elements | `PDA_TabLayout` (Layout tab) | `screens/tablayout.txt` |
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
| Read the map's keys and key doors | `PDA_MapKeys.Get()`, then `KeyCount`, `KeyAt`, `KeyFound`, `KeysFound`, `DoorCount`, `DoorsOpened`: live in play, settled at `WorldUnloaded` (`Ready`); a level handler that saves carry. A key door is a locked door special or `ACS_LockedExecuteDoor` (`KindOf`); it opens on a successful activation or a risen sector. `LockOf` is the automap's lock reading, shared with MAP. Each map's best pair of each kind is kept in `pda_map_keys` (`Record`, `Better`: the larger share found) under `RecordKey` (name plus a hash of its lumps); `Recorded(map)` reads it, for MAP's caption and PROGRESS's meters. `pda_dev 1` prints `MAPKEYS` lines at load and at the map's end | `shell/mapkeys.txt`, MAP (`KeysText`), THIS MAP (`DrawKeyFigures`), PROGRESS (`ReadRecord`) |
| Request an autosave | `Autosave()` (special 15) | `temporal/temporal.zs`, `Temporal_Handler.Fire` |
| Offer a game's own options at NEW GAME | A recipe in `RECIPES`, then rerun the generator | `tools/make_game_options.py`, `shell/gameoptions.txt` |
| Add another mod's weapon modes, card lines, clip pages or loadout upgrades | Its Service answers `armory.*` and `loadout.upgrades` through `GetStringData`; the PDA reads them with `PDA_Ask.Records` | `../pda_themes/docs/armory.md`, `integrations/arcade/weapons.txt` (`LoadServices`), `shell/loadoutroster.txt` (`ServiceUpgrades`) |
| Add a handler | Class + `mapinfo.txt` `AddEventHandlers` | `mapinfo.txt` |

## Load order

The player's order is in README.md Requirements; consumer load errors are in `../pda_themes/DEVELOPING.md` Load order.

- The end-of-level tally draws Doom's layout in Doom and Chex Quest and `RavenStatusScreen`'s in the other games (`DrawRaven`, in `PDA_StatusScreen`).
- `statscreen_single`: last archive wins (`gi.cpp:477`; read at `wi_stuff.cpp:1168`). The PDA names `CSH_StatusScreen`; the arcade sets none.
- Three archives set `statscreen_single`: `pda.pk3`, Project Brutality (`PB_DoomStatusScreen`, loaded before the PDA), The City of the Damned. ZScript cannot read the settled value; check it at a real intermission in a live run.
- `temporal_teleportation.pk3` and `pda.pk3` both declare `Temporal_Handler`.
- Player profile: `E:/M.Doom/roms/Project Brutality.zdl`.

## Engine requirement

`pda.pk3` loads on GZDoom 4.12.2-4.14.2, UZDoom 4.14.3, VKDoom and UZDoom 5.0.3. The calls that differ go through `PDA_EngineCaps` (`engine/caps.txt`):

| Class | Runs on |
|---|---|
| `PDA_CapsNative` | UZDoom 5: `AllEpisodes`, `AllSkills`, `Wads.GetLumpContainer`, `Wads.GetContainerName`, `Font.GetChar`, `MenuItemBase.Visible`, cvar defaults (`Differs`, `DefaultFloat`), display scales and units, `Weapon.bExplosive`, `JoystickConfig.Reset` (`ResetPad`) |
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
| `server` | Serialized into savegames, `noarchive` included (`g_game.cpp:1980`), so a load reverts it; a write is queued for the next tic, which runs under a menu too (`d_netinfo.cpp:654`) | Avoid. State that must ride in a save goes in a `STAT_STATIC` Thinker (`PDA_RunArm`) |
| `user` | `CVAR_USERINFO`; `FindCVar` returns the master copy, `GetCVar(name, player)` the player's; a write over 256 bytes is a fatal `I_Error` | Avoid |

- A non-mod cvar can be written only inside `OnUIEvent`, `OnInputEvent`, `MenuEvent` or, on UZDoom 5 and VKDoom, `Drawer` (`DMenu::InMenu`, `menu.cpp:286-324`). GZDoom through 4.14.2 and UZDoom 4.14.3 refuse the `Drawer` (measured), so write from a tab's input overrides (`Activate`, `Nav`, `Wheel`, `Drag`), never from `Draw`. A write from `Ticker` aborts with `Attempt to change CVAR ... outside of menu code`.
- A write rounds to the cvar's real type (`CVar.GetRealType`).
- Every unknown key in the ini's archive sections becomes a live String cvar (`gameconfigfile.cpp:782-788`), so `FindCVar` succeeds for a mod that is no longer loaded. Test presence with `PDA_Presence`.

## Engine facts

- A server cvar written from play lands 1 to 17 tics later on UZDoom 5 (measured 2026-12-30, `D3_Class`), and a map change can drop it; a mod's own ACS write can land in between. Write it, then wait until it reads back (`PDA_Doom3Start.SendClass`).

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

- `M_Responder` takes Esc before any event handler sees it (`menu.cpp:778`), and while a menu is up a key's release goes to the menu, so a `+command`'s `-` half never runs; `PDA_LayoutPlay.UiTick` ends its hold when a menu opens.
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
- Under a menu UZDoom 5 still polls a stick's bound axes every tic (UZDoom 5.0.3's own source, github.com/UZDoom/UZDoom at tag 5.0.3: `c_buttons.cpp:141-153`, `ButtonMap::GetAxes`), and `G_Ticker` still copies each tic's command into `players[].cmd` (`g_game.cpp:1337-1348`); the menu takes every button press (`menu.cpp:751-838`). Under `Menu.OnNoPause` play runs (`p_tick.cpp:110-127`) and the mouse still reaches only the menu (`d_main.cpp:3141`).
- `Level.setFrozen` sets `frozenstate` bit 1, which freezes players too unless their `timefreezer` is set (`actorinlines.h:174-195`); `Level.isFrozen()` returns both bits.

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
- A Service can answer a request it does not know with the request's own text: D4D's `D4ReplaceService` does for every request (`3-D4D.pk3 ZD4D/Spawners.txt:544-602`), which made a "pda.tab" tab and a "skin.name" theme. Discovery asks through `PDA_Ask.Of` (`shell/ask.txt`), which takes that echo as no answer.

Saves and autosave:

- Static event handlers are `OF_Transient` (`events.cpp:335-338`) and are not saved. Save records persist in the `pda_savestamps` ini index.
- `ReadSaveStrings` reads the save list once per session (`loadsavemenu.cpp:63`); `SlotFault` catches files changed outside the game.
- A missing class on load is `I_Error` → `D_ErrorCleanup` (`p_saveg.cpp:955`), which wipes the session.
- Use `Autosave()`: it refuses a dead player, multiplayer, demos, `disableautosave>=2` and `autosavecount==0`. Never use `Level.MakeAutoSave()`: it saves a dead player and the engine reloads it on every death.
- A save request during a pending gameaction is dropped silently; `Temporal_Handler.Fire` tests for one and keeps its progress for the next tic.
- Every autosave restarts the autosave's progress and cooldown (`Temporal_Handler.Heard`, user 2026-12-15): a mod's checkpoint (Siren's map lines), ACS `Autosave()` and the level-start save set `gameaction` to `ga_autosave` in `RunNetSpecs`, before `P_Ticker`; `Level.MakeAutoSave()` from a later handler goes unseen. Measured with a probe autosave at 20 s on MAP01: progress 19 to 0, cooldown restarted.
- An autosave's note goes on the first autosave pending after the request (`Temporal_Handler.UiTick`): `UiTick` runs after `RunNetSpecs` and under a menu (VkDoom `g_game.cpp:1320`), and the tic after it sees the save pending, `autosavenum` names the file written.
- `Temporal_Handler` is saved with the level. Fields that describe the save in progress are `transient`; a load would replay them.
- The engine never autosaves a new game (`g_level.cpp:659`; signature at `:1338`). Detect one by `level.maptime == level.totaltime`, which holds only on a game's first map (`Temporal_Handler.Attempt`). `WorldLoaded` is skipped for a non-static handler on savegame load (`events.cpp:662`).
- Autosave files are `auto%02d` at `(autosavenum+1)%autosavecount` (`g_game.cpp:2254-2270`). Read `autosavenum` `PDA_SaveStampHandler.SETTLE_TICS` after a request.
- A pickup that enters the inventory is never destroyed, so `WorldThingDestroyed` misses it (a stacked pickup is destroyed via `HoldAndDestroy`, `inventory.zs:1089-1099`). Poll inventory and `level.found_secrets`.
- `pda_monsters_found`, `pda_weapons_found` and `pda_powerups_found` hold `CLASS` keys (`PDA_Finds`): one find per monster type, shared by every game of an ini section. The engine keeps one section per game family (Doom, Heretic, Hexen), so a Hexen find counts in Hexen with or without PB. A class that a loaded `DEHACKED` lump edits adds `@` and the lump's size (`PDA_Dehacked`), since every mapset's patch uses the same class names.
- `PDA_FindWatch` records a kill by the console player and the weapon in hand. The killer is the `DamageSource` of the lethal `WorldThingDamaged`; an `A_Die`, which has none, is credited to the monster's target. A kill unlocks the BESTIARY entry with the class's name.
- `pda_unlock_all` (PDA Settings, Unlock All Entries) unlocks every BESTIARY, ARMORY and EQUIPMENT entry through `PDA_Finds.AllUnlocked`, and BESTIARY's and ARMORY's headings count every entry while it is on (user, 2026-12-15); kill counts stay real. The store and the loadout gate (`PDA_WeaponFinds.Open`) still read real finds.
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
- `PDA_WeaponFinds.Open` is the loadout gate: a weapon found, or a start item of the player class; an upgrade with the weapon its tree row names; another mod's upgrade when its Service says OPEN. LOADOUT draws a closed row as a silhouette and lets it be turned off, never on. A set gives only its open entries (`OpenEntry`); NEW GAME offers a built-in set only when every entry is open, and a set of the player's when any is. ALL FOUND WEAPONS and PB WEAPON UPGRADES give only open classes.
- `ActivateAt` writes the launched set's open entries as a record to `pda_loadout_chosen`; the DEFAULT row calls `Deactivate`, which empties it; `PDA_RunKit.FromChoices` reads the kit from it.
- `pda_newgame_grants` bits: GOD 1, GUNS 2, UPGRADES 4, PACK 8 (`G_*` constants).
- `ClearIntro` zeroes `PB_NoEffectInvul`, `CantDoAction`, `DoingHelmetAnim`, `sae_extcam`, `sae_deathcam`, which PB's `HelmetAnimation` clears at its end; the strip destroys the weapon running it.
- `PDA_LoadoutSets.AddDefaults` derives the built-in sets from the slot table on every parse. `Save` writes only the player's sets, and `Parse` drops a stored record marked `DOOM`.
- `pda_newgame_grants` is offered again next time; `pda_loadout_chosen` is read only at launch. Play reads only the `PDA_RunKit` copied from them.
- A set's weapon brings the ammo its pickup holds, and a start weapon keeps its start ammo. ALL FOUND WEAPONS fills every pool.
- A weapon whose own pickup holds no ammo (`AmmoGive` 0) brings what the game's pickup gives with it, into an empty pool (`LoadKitAmmo`, `pda_kit_ammo.txt`; BlooM's dynamite from `DTNTBox`, `RTNTBox`, `TNTBundle`; Brutal Doom Platinum's weapon spawners). A gun an inventory reset keeps (`+UNDROPPABLE`: D4D, Death Foretold) and the class does not give again gets its pickup's ammo (`Refill`).
- `PDA_NewGameGrants.Upgrades` finds PB's upgrades: every `PB_UpgradeItem` except the tree's `gun` rows, plus its `replaces` rows, plus other mods' upgrades.
- Other mods' upgrades come from their Services' `loadout.upgrades` (`PDA_LoadoutRoster.ServiceUpgrades`; `../pda_themes/docs/armory.md`): rows under their weapon, an empty tag `???`; a set gives the class as an upgrade item (`GiveUpgradeItem`). Meteor Smash's elements hang under PB's fists, open once found (user, 2026-12-19: "just like other upgrade items. If I've discovered toxic and I want to have it from the start, I select it. It doesn't need to be actually selected as the alt fire mode").
- `pda_newgame_class` is the CLASS column's choice. `PDA_LoadoutRoster.PlayerType` is the class being played in a run and that choice elsewhere; LAUNCH writes it to the engine's `playerclass` when the game has more than one class.
- CLASS starts with RANDOM where the game allows it (`gameinfo.norandomplayerclass` false, as the engine's class menu offers it; `playerclass` Random rolls one); with nothing chosen the first real class is the row. An episode start whose MAPINFO says `noskillmenu` (`PDA_EngineCaps.EpisodeNoSkill`; HD's Firing Range) grays every DIFFICULTY row but the regular one, which LAUNCH takes, as the engine skips its skill menu (`doommenu.cpp:1302-1305`).
- Stand-ins: where the engine keeps one class and a mod's root MAPINFO listed several that a later list replaced (Doom III's ten under PB; `PDA_LoadoutRoster.StandIns`), the CLASS column lists those. LAUNCH leaves `playerclass` alone; `PDA_RunKit.stand` carries the choice, and `Equip` gives the class that plays the stand-in's max health, full health and the armor among its start items (`StandIn`). On Doom III's menu maps `PDA_Doom3Start` also writes the stand-in's index to `D3_Class` and holds the start script until it lands. A blank display name lists as the class name (`PDA_LoadoutRoster.ClassName`; Doom III's Sissy is eight spaces, which `playerclass` matches exactly, `d_netinfo.cpp:164`). The engine's own games list classes under `mapinfo/` in uzdoom.pk3, so Hexen's three under PB stay out. Measured 2026-12-30 (`E:/tmp/d3menu/run.sh`, `probe`): Doom Baby 25 health, 200 armor, D3_Class 8; Sissy 200, 200, 9; William 150, 0, 2, kept on MAP01.
- `PDA_TabNewGame.Start` starts an episode's first map with `Menu.StartGameDirect`, which plays the episode intro, and any other map with `map`. Where MAPINFO cannot be read it opens the game's own New Game, the main menu's first row (`PDA_GameOptions.NewGameMenu`; Brutal Doom Platinum's modifier screen).
- A game's own options before a start are NEW GAME's column under LOADOUT (`COL_OPTIONS`, `PDA_GameOptions`, `pda_game_options.txt`), shown only where the running game has some (`PDA_Presence.Game` and the class loaded). Rows lock as the game keeps them (Brutal Doom Platinum: `bdp_unlocked_modifiers`, `bdp_modifiers_allunlocked`; the PDA's Unlock All Entries leaves them). The choice is `pda_newgame_options`, every game's class names. The game reads its cvar as each map loads, and a server cvar's write lands a tic later (`d_netinfo.cpp:654`), so entering NEW GAME writes the choice (`Hold`), a toggle rewrites it, and leaving without LAUNCH gives the run its own value back (`Release`). Measured on Brutal Doom Platinum with `E:/tmp/modprobe/probe` (`a.cfg`, `mp_x`/`mp_y`): BDP enables the chosen modifiers on the first map. A valued row (Doom III) cycles its offered values on Enter, stores `cvar=value` in `pda_newgame_options` and holds its cvar the same way; the section shows only for a start on one of its maps (`Applies`). On Doom III's menu maps `PDA_Doom3Start` covers the screen with the theme's ground and runs the map's own scripts (`ACS_Execute` by number) until its skull marks each choice, then the start script; only for a game LAUNCH started (`PDA_RunArm`). Other row kinds: a held cvar (`!`, Brutal Doom Black Edition's `bdplayerisalivebebe` 1 under Damnation, as its skill menu sets it), a loadout slot and item codes (`~`, `^`: Hideous Destructor's NOMENU classes HDP_L1-20 join the CLASS column with their loadout's name and items, `LoadoutClasses`, `LoadoutLines`), a gated skill (`%`, Doom 64: Unseen Evil's Cracked only where E1M1 matches), and valued rows read from a game's own New Game OptionMenu (Doom 4: Titan). Measured 2026-12-30 with `E:/tmp/d3menu/grun.sh` (`gprobe`): the held cvar 0 -> 1 -> 0, Titan's two rows, HD's 20 slots, Cracked hidden. Measured 2026-12-30 on `roms/Doom III.zdl` with `E:/tmp/d3menu/run.sh` (button-command and launch runs, `probe`) and `ngshot.ps1` (`ngprobe`): New Game, New Game Plus, Plus II and Speed Run (MAP77) reached with the chosen save points and weapons; a game started without LAUNCH keeps D3's walk-through menu.
- ALL FOUND WEAPONS is given on the pawn's first tic (`WorldTick`), when the slot table is filled. It leaves out PB's Zorch Rifle outside Chex Quest (`OtherGame`; the user: it degrades the atmosphere in the inventory, while ARMORY keeps listing it). Before it, when none of the kit's guns is held any more, the kit is equipped again, once (`Stripped`): a map's ENTER script that clears the inventory runs after `PlayerSpawned` (Ashes: Afterglow's MAP10).
- `SlotTable` omits a weapon with no art (`HasArt`), a `+WEAPON.CHEATNOTWEAPON` weapon that only its own `SlotNumber` slots (`Gag`), and, without PB, one that another class replaces (`Replaced`). NEW GAME omits a set with no open entry (`UsableAt`) and, through `Offered`, the PB upgrades row without PB and the backpack row in Hexen. `PDA_RunKit` drops their bits; neither changes what is stored.
- The PDA can share an ini with PB on a stack without PB: every stored name may be unloaded.
- NEW GAME builds an episode's map list by following `NextMap` and `NextSecretMap` from its start map.
- Hardcore destroys weapons the player does not hold, weapon pieces that build one (`PieceGun`), PB upgrade pickups that give one (`pickup` and `gun` rows of `pda_loadout_tree.txt`), and DEHACKED-edited pickups that give one (`DehackedGun`): at load in `SweepWeapons`, and during play hidden in `WorldThingSpawned` (`bSpecial` and `bInvisible`) and destroyed on the next `WorldTick` (`DiscardPending`), since a destroy inside the event hands every later handler a null `Thing` (Brutal Doom Platinum's `SalInvisHandler` and Doom 64 Unseen Evil's handler read it unchecked: VM abort, measured). Ammo, armor, health and upgrades for held guns stay. A destroyed item with a special or a tid leaves a `PDA_EmptyPickup` carrying both. `CheckReplacement` only substitutes classes (`info.cpp:621-624`).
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
| `WorldTick`, the pawn's first tic | Destroy Hardcore's hidden guns (every tic). Equip again once when none of the kit's guns is held (`kitCheck`); then ALL FOUND WEAPONS |

## ARMORY

`PDA_TabArmory` (`screens/tabarmory.txt`) reads `CSH_Armory` (`integrations/arcade/weapons.txt`).

- Pages: PICKUP when the weapon lies on a floor (`SpawnsAt`), IN HAND, one page per `@pages` row, another mod's clip pages (`armory.pages`, `PG_CLIP`: the movie letterboxed and framed as a SKILLS page frames one), UPGRADE; ICON alone when none of the first three shows and the weapon has a picture (a game's `ART` fact: Total Chaos's inventory icons). V turns them.
- IN HAND plays a `PDA_WeaponView` loop: idle `pda_armory_hold` tics, Fire, idle `pda_armory_gap`, AltFire (then `Zoomout`, after the raised sights hold `pda_armory_hold`: AddStep's `linger`), idle, Reload. A fire step shorter than `pda_armory_burst` repeats. Steps the weapon does not declare itself (`CSH_Armory.OwnLabel`) are left out.
- A held step keeps only its cycle: the frames from the state its chain loops back to (`Walk`'s `cycle`; `make_weapon_walks.py` `walk(cycle=True)` for loop rows). Many idles open with the weapon's raise (Trailblazer's `Ready` then `ReadyMain`, 28 of Brutal Wolfenstein's 50); looped whole, the raise replayed through every hold (user, 2026-12-19: "the gun is lifted 5 times"). PB's idles have no lead-in. A layered row's idle is the simulator's cycle already.
- The camera holds one view over an idle and the actions after it, the union of their crops (`PlanViews`), and eases to it at the idle's start, so every action plays under a still camera (user, 2026-12-19: aim and reload stuttered while the camera eased into each 5-tic step). An idle that runs into another idle, as the loop's last runs into its first, shares that one's view (user, 2026-12-30: a weapon with Fire alone zoomed in at rest and back out; `E:/tmp/zoomback/run.ps1 -Weapon Pistol`, then `cam.py` on its log, counts the draws that move the camera: 98 before, 0 after). Proof: `E:/tmp/stutter/run.ps1 -Weapon <class>` traces each tick and draw of an instrumented copy (`instrument.py`); `bbox.py LOG pb` prints the gun's on-screen box per tic, `render.py` draws the tics as a strip.
- `PDA_WeaponView` walks frames as the weapon layer runs them: sprite and frame carry through 0-tic states, `####` and `#` (`p_pspr.cpp:521-531`); frames that paint nothing are skipped. A page's `SUB` swaps sprite bases the weapon's own code swaps (`A_SetWeaponSprite`).
- A weapon no generator has rows for (an add-on gun) is named by its Tag, else its class name in words (`PDA_Monsters.NameOf`: AutoCannon is AUTO CANNON); a class the engine renamed for a second declaration (`NAME@archive@lump`) gets no card when the plain class exists; its IN HAND frames are its runtime walk, framed by `FramesRect`, until `make_addon_rows.py` writes its rows. The engine gives ZScript no state by position (`State` has `NextState` and `DistanceTo` only, gzdoom-rt `doombase.zs:564-587`; `FindStateByString` takes labels, `p_states.cpp:308-312`), so no runtime rule can follow a jump.
- ZScript shows no state's action, so that walk takes every jump's fall-through: behind an ammo check, the empty gun. A step a loaded gun plays differently arrives from `pda_weapon_walks.txt` (`CSH_Armory.WalkAt(i, label, mode)`, mode `loop` for the held idle, `once` for the rest) and replaces the walk.
- A weapon drawn on overlay layers (Guncaster, Painslayer's rifle, Trailblazer's twin guns, Russian Overkill's hands) gets each frame's layers from the row's sixth field (`CSH_Armory.LayersAt`): `PDA_WeaponView.Draw` draws them in order through `PDA_Viewport.DrawLayer`, each at its anchor offset, scaled, mirrored about x 160, flipped, additive (`STYLE_Add`), at its alpha (`tNN`) as the row says; `FramesRect` takes their union. A weapon whose idle has a layered row plays only the steps that have one. A silhouette leaves additive layers out. AltFire and Reload play when the weapon declares them or a layered row for them exists (Longhorn aims on Reload with no Reload state; Guncaster's AltFire is a spell the model has no mana for, so it has no row).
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
| Another mod's modes, card lines and clip pages: its Service's `armory.modes`, `armory.notes`, `armory.pages` (`../pda_themes/docs/armory.md`) | `CSH_Armory.LoadServices`, each time ARMORY opens, after the lumps. A mode with no name is kept back: `???`, its icon a silhouette, shut while every entry is unlocked (`Kept`). Meteor Smash answers for PB's fists: the smash an ALT-FIRE mode with its lines under it, each element a mode gated on its upgrade, the punch clip (user, 2026-12-19: "treated like a proper fist alt-fire mode", unfound elements "a grey outline with question marks") |

Each hand line names the PB states it describes; `tools/armory_hand.lock` holds their hashes and `make_equipment.py` fails when one changes. Re-read those states, fix the lines, rerun with `--accept`. A new page or a change to a game's art needs `make_weapon_crops.py` again.

Runtime facts on every game (`CSH_Armory.SpecFor`, `ButtonsOf`):

| Figure | Rule |
|---|---|
| AMMO and its picture | `PDA_Monsters.ItemNameOf`, as EQUIPMENT names it; a `pda_magazines.txt` row names its RESERVE wherever it sits; one attack spending two tagged types (`+WEAPON.PRIMARY_USES_BOTH`, Hexen's fourth weapons) names both and costs both PER SHOT. Picture: `@ammoart`, the Spawn frame, else `Inventory.Icon` |
| MAGAZINE | the row's SIZE, else the MaxAmount of an untagged `AmmoType2` other than `AmmoType1`, on a weapon with its own `Reload` (D4D's shotgun names its shells in both and reloads to swap mods) |
| Powered row | a `+WEAPON.POWERED_UP` sister weapon's cost (Heretic), labeled by the pickup that gives `PowerWeaponLevel2` |
| Key pairs | own `AltFire`, `Zoom`, `WeaponSpecial`, `User1`-`User4`, named by the first KEYCONF `AddMenuKey` for the command (Ashes: Lantern, Bootknife) |
| Flags | `+WEAPON.MELEEWEAPON`, `+WEAPON.EXPLOSIVE`; never `+WEAPON.AMMO_OPTIONAL`, which PB, Brutal Doom Platinum and Ashes set on guns that spend ammo by hand |

A game's own facts (`tools/armory_games.txt`, `pda_game_facts.txt`) apply only while `PDA_Presence.Game` names that game, PB loaded or not. On ARMORY, `CSH_Armory.ApplyFigures` sets NAME, ART, AMMO, AMMOART, PER SHOT, MAGAZINE and FLAGS over the defaults after `SpecFor`, `CARD -` drops a weapon the game never gives, and `SLOT -` hides the slot label; its notes and pages join PB's. On EQUIPMENT, `CSH_Kit.Push` renames, moves, pictures or drops a row; an ARMOR row other than BasicArmor's counts its own class.

EQUIPMENT on a game without PB's kit (`CSH_Kit.BuildBase`), and beside PB's kit when PB loads over another game or a mod whose weapons PB's class does not slot (`BuildForeign`: items, keys, ammo; PB's armor stays on its HUD):

- A class needs a picture and is one the game places: `pda_game_items.txt` lists every engine inventory class and the games whose DoomEdNums place it (`Here`); a mod's class standing in another's place counts only where that class is placed and while it holds the place (`Placeable`).
- A key a game replaces with its own pickup keeps its row under the pickup's name and picture (`AddKey`). `+INVENTORY.ISKEYITEM` items list under KEYS.
- Ammo rows are what the player collects (`AddAmmo`): a magazine (the table's, else an untagged `AmmoType2` of a weapon with its own `Reload`) is no row. Ammo a game replaces with an Ammo subclass of it keeps its row, pictured by the stand-in: picking that up fills the parent pool (`AmmoStandIn`, `ammo.zs:143-153`; the Doom 64 remakes, Golden Souls).
- Rows that read the same under the same picture, the game's facts applied, are one row counting every class (`alsoRow`); powerups merge too and are found when any of their classes is (`PushPower`; Brutal Wolfenstein's per-skill health items). Hexen's flechette is the pawn's own (`Held`).
- ARMOR is pictured by the item that gives the most; a bonus counts in ArmorBonus's place or another item's (Ashes).

Harness: `& E:/tmp/conv_audit/games.ps1 [-Src | -Pda <pk3>] -Suffix _sfx [-Cfg E:/tmp/conv_audit/quick.cfg] -Only a,b` prints every card and row (probe `conv_audit/probe`) for 40 setups (the seven weapon mods ro, guncaster, trailblazer, painslayer, metadoom, hd, bdoom, Brutal Doom v21 bd21, LiTDoom lit, Black Edition bdbe and Project MSX msx among them), Siren and Pandemonia (pand) on GZDoom 4.12.2 (UZDoom 5 compiles Siren only with `Mods/Siren/siren_uzdoom5.pk3` after it) and the seven Doom 2016-style games with monsters on (D4D aborts under `-nomonsters`); `quick.cfg` skips photos. `readout_diff.py OLD NEW` compares runs; PB alone and Doom II must not change; `E:/tmp/d4ship/diffall.py OLD NEW` runs it over every setup and adds BESTIARY names. Probe cvars: `ca_bestiary 1` prints each listed monster (`CA|B`), `ca_tokens "Class=N,Class"` sets inventory and draws the first weapon named, `ca_shop 1` presses U on EQUIPMENT and reports the menu left open, `ca_eqcat`/`ca_eqmax` photograph one EQUIPMENT chip. A proof of held state runs with `pda_unlock_all 0`; a card shows only a weapon in `pda_weapons_found`. Evidence per game: `E:/tmp/conv_audit/FINDINGS.md`.

## Doom 2016 family

D4D, Embers of Armageddon, Death Foretold, Titan, Argent, Zion and Doom 4 Vanilla (`PDA_Presence.Game` words d4d, embers, foretold, titan, argent, zion, d4v; `tools/games.py`).

- A marker class is checked against every pk3 under `Mods/` and `Addons/` before it is used: the add-on DmgIndicatorsv2.pk3 declares D4D's `D4DHandler`, and Embers' monster pack declares Death Foretold's `D4TBlood`. Titan is asked before Death Foretold: Titan's folder ships `Doom4PlayerDMWeps` in `d4t_monsters_standalone.pk3`.
- BESTIARY: an untagged monster whose class name holds the name of the tagged class it replaces takes that class's tag (Titan's `Titan_ZombieMan_Arcade` is ZOMBIEMAN; `PDA_Monsters.NameOf`). Of two classes with one name, one that replaces the other's parent is listed (`StandsFor`: Titan's Lost Soul over the engine's `BetaSkull`).
- EQUIPMENT: a pickup that replaces a weapon, ammo, a key or armor is that item's pickup and no powerup (`PDA_Powerups.Kind`; Titan's `Bluecard_Pickup`). Pickup messages lose "EQUIPPED ", an ammo's "BATTERY OF " and a trailing " +N" (`MessageName`).
- Upgrades are read-only. `tools/make_game_upgrades.py` writes `pda_game_upgrades.txt` from each game's reader in `tools/game_upgrades/` (D4D, Embers, Death Foretold, Titan). `@weaponmodes` rows are ARMORY modes (`CSH_Armory.LoadModes` reads the lump after PB's): mods under MODS on the ALT axis, upgrades under UPGRADES or under the mod they belong to (Embers), masteries under MASTERY. A gate `TOKEN:N` is held at a count of N (D4D's stamina rungs 25/50/100; Death Foretold's 10 EMG pieces). NEEDS `-` shows no line under a locked row. `@kit` rows are EQUIPMENT's UPGRADES category (`CSH_Kit.AddUpgrades`): TIERS 0 shows the count, 1 OWNED or LOCKED, more a gauge. Death Foretold's completionist perks and a purchase whose token is the weapon itself (Titan) have no row. Argent keeps its mods as fields of its weapons; it has its MOD KIT powerup row only.
- U on ARMORY and EQUIPMENT, during a run, opens the game's own shop (`PDA_Shop`, the lump's `@shop` row): the device and every menu close first, since D4D applies purchases only when its menu closes with none open (`ZGui/Menu.txt:225-249`). MENU opens the menu (D4D `D4DUpgradeMenu`, Embers `UpgradeMenu`); SCRIPT sends `pda_shop`, and `PDA_Bridge.NetworkProcess` runs the ACS script for the player (Titan `MenuButtonscript`). Measured: each opens with no menu under it; Titan's sets `UpgradeMenuOpened`.
- PRAETOR goes on the first time the PDA loads in one of these games (`PDA_SkinPairing`, `PDA_Presence.Doom2016`).
- The Modes - key pair names PB's wheel and shows only with PB.
- `ART -` (tools/armory_games.txt) marks a Spawn frame that is another item's: the card draws the first-person frame (Titan's fists spawn as `CLIP A`).
- Death Foretold's DM weapons are deathmatch-only (`CARD -`); its grenade launcher's `VirtualGrenade` is a two-shot load of rockets.
- Loadouts give no upgrades (the PB upgrades row is PB's). STRIP destroys weapons only (`StripExcept`), so the upgrade, mod and currency tokens these games keep as inventory stay.

## Weapon mods over Doom

Russian Overkill, Guncaster, Trailblazer, Painslayer, MetaDoom, Hideous Destructor and Beautiful Doom (`PDA_Presence.Game` words ro, guncaster, trailblazer, painslayer, metadoom, hd, bdoom; `tools/games.py`, each pk3 cut from `Repos/` and named by its commit; profiles `roms/Doom - <name>.zdl`). Project MSX with Project Malice (msx, by `msx_player`; profiles `roms/Doom - Project MSX + Project Malice - *.zdl`) and Pandemonia with Insurrection (pand, by `PandInsWeapon`; `roms/Doom - Pandemonia.zdl`, GZDoom 4.12.2) are in the same list. Brutal Doom v21 (bd21), Black Edition 3.37 (bdbe) and LiTDoom 0.5 Beta (litdoom, Brutal Doom v21 Gold with its own weapons and items) are told apart in `PDA_Presence.Game` by `Shot_Gun2`, `BEDoomer` and `MiseryDoomer`, its Survivalist class; LiTDoom also declares v21's `BrutalWeapon`, `Doomer2` and `TacticalDoomer`.

- Each is told apart by a class only it declares, checked against every pk3 under `Mods/` and `Addons/`. Beautiful Doom plays as `DoomPlayer`: its `BD_DoomPlayer` is never compiled (its `ZScript.zc` leaves `bdoomplayer.zc` out), so its weapon pickup token marks it. The words come after Heretic's and Hexen's: the rows describe each mod over Doom II.
- Their facts are `tools/armory_games.txt` sections like any game's, researched with citations into each repo (user, 2026-12-19). `weapon_states.archive_files` lists a filter's root ZSCRIPT beside the archive's own (Guncaster's `filter/Game-Doom/Zscript.txt`, Hideous Destructor's `filter/doom.id/zscript.zs`): the engine compiles both (`resourcefile.cpp:496-540`, `thingdef.cpp:424`).
- Project Brutality Extended (PBX, `Mods/Project Brutality Extended/pbx-*.pk3`) is a PB add-on with no game word: it plays as `PBX_PlayerPawn : PB_PlayerPrawn` over PB, and needs a PB that declares the add-on equipment slots (PB 958633162, 2026-12-23; `games.py` `BASES` `pb_staging`). Its rows join PB's: `make_equipment.py` and `make_loadout_tree.py` read its archive after PB's (`ADDON_GLOBS`), and `make_addon_rows.py pb_staging LOG <pbx pk3>` writes its walks and crops. The wheels call PBX's helpers (`PBX_AddWheel`, `PBX_LaserWheel`, `PBX_ScopeWheel`, `PBX_NVGWheel`, `PBX_GenericWheel`, `Zscript/Weapons/BaseWeapon/PBX_WeaponWheel.zs`), which `pbx_faces` rewrites as the faces they push; a gate is `PBX_CheckInv`, a placeholder face a token with `_No` (`PLACEHOLDER`), a paged container (`CSSGWeaponWheelPage1`) joins its other pages, and its laser, scope and night-vision faces are PART. Its CSSG shell upgrades name their token in `PBX_UpgradeBase.upgradetoken` (`token_upgrades`). EQUIPMENT drops a card row whose card class does not resolve, so PBX's `JetPackCard`, which spends PB's `PB_Fuel`, stays out without PBX (`CSH_Kit.BuildKit`). Measured 2026-12-31 with `E:/tmp/pbx/audit.ps1` (`run.ps1` readouts): 17 more EQUIPMENT cards, modes on 22 PBX weapons, 12 upgrades; PB alone and Doom II 0 changes. PBX's own data slips show as PBX writes them: `PBX_NukeAmmo` carries PB's pistol-round tag, and the CSSG offers every shell type whatever is held (`AddUpgradeSlot` tests `if((toCheck))`, the string; measured 2026-12-31 with `E:/tmp/pbx/cssgprobe`: 12 shell faces with no upgrade held).
- Gun Bonsai is an add-on with no game word. Its SKILLS pages are `pda_themes`' `bonsaiguide.zs`, listed while its Service loads. ARMORY shows none of its data: its levels, XP and upgrades live in plain Objects that only its own code can read (user, 2026-12-19: keep it skipped).

## Settings tab

`PDA_TabSettings` (`screens/tabsettings.txt`) draws every row of the Options menu tree itself. Rooted at `OptionsMenu` (`Categorized()`), a column lists the categories beside the page; a consumer rooted at its own menu gets one list.

| Member | Behavior |
|---|---|
| `BuildCategories` | A game's own options first, where its main menu has no engine Options row (`PDA_MainMenuRows.MM_OPTIONS`: Ashes' CONFIG list, Total Chaos, Golden Souls, Zion), under the game's name (`GameHead`, `PDA_MainMenuRows.GameTitle`: the first archive's GAMEINFO STARTUPTITLE) (user, 2026-12-19); then the engine's OptionsMenu doors in their order and gaps (`EngineDoors` reads the first MENUDEF lump with an `OptionMenu "OptionsMenu"` block, the engine's); GENERAL for the root's rows that open no submenu; then every other main-menu row without a tab of its own (`MainMenuDoors` over `PDA_MainMenuRows`; `Skipped` lists the ones with a tab and the engine's yes/no prompts, and the first row is the game's New Game): a mod's option menu (PB's `PBSettings`, which also has its own tab), each option menu a list opens, under the list's name, and any other screen as a page whose one row is an ENGINE SCREEN door (`screenDoors`); every other mod door under MODS. Read This is left to its own tab. Labels: `RowText`. Survey of 21 profiles' main menus: `E:/tmp/mmdump/zrun.ps1` (`zall.txt`); their categories with `pda_dev 1`: `E:/tmp/mmdump/crun.ps1` |
| `ListSubs`, `OpenSub` | The selected category lists its hostable doors under it in the column on a guide line (`SubsOf`); a click, or Up/Down through them, opens one as its door would. The lit entry is the walk's first step (`ActiveSub`). `ShortenSubs` leaves off a last word every submenu shares (PB's "Settings"); the trail keeps the full label. Leaving a category's page keeps its cursor (`KeepPlace`): Esc back returns to the door |
| `Keep`, `Resume` | Leaving the tab, by a tab switch or any close of the device, keeps its place in `PDA_Bridge.places` (`PDA_SettingsPlace`, one per `PlaceName`, the tab class with a mod settings tab's menu, for the session): category and the keyboard's column entry by `CatKey`, the submenu walk, the search, the cursor, each category's cursor and both scroll offsets. The next visit opens there (user, 2026-12-14); the journal still starts empty. A category or menu gone since ends the walk there. Only a tab entered on this page keeps, since closing calls `OnLeave` on every tab. `pda_dev 1` prints `SETTINGS resume`. Probe: `E:/tmp/keepplace/shot.ps1 -Iwad DOOM2.WAD -Map MAP01 -Files @("E:\M.Doom\Addons\CUSTOM\pda") -Out keepplace -Cfg E:/tmp/keepplace/kp.cfg` |
| `Collect`, `Shows`, `NameMatches` | Search walks the column's categories in order, each menu once, and counts each category's matches (`catHits`); a category also shows when its name, menu name or a submenu's name holds every term (`catNamed`). While searching the column keeps those categories, with their counts, and hides gaps and submenus; Up/Down moves through them and opening one (click, Enter) clears the search and shows its page (user, 2026-12-14). Probe: `E:/tmp/navmx/searchshot.ps1` with `E:/tmp/navmx/searchprobe` (`sp_query`, `sp_x`/`sp_y`) |
| `LayCats`, `SetEntry` | The column's measured layout, remade on `layDirty` or a new face, width or unit: a label too long for one line, after `PShrink`, sets on up to `ENTRY_LINES` lines at full size. Hit tests and the reveal read `catH`/`subH` |
| `HeadingHeight` | A heading row (StaticText, a search group) too long for one line takes every line of it in the reading face; `DrawHeading` draws them in that height. Text is never cut where it can wrap |
| `FlowChips` | Every option list that is no switch shows all its values as chips, beside the label or wrapped on lines under it; binding rows show a chip per key with its x, a controller key as its button (`PDA_Keycap.Draw`), then the add chip. Rows have their own heights (`LayoutRows`, `rowTop`) |
| `Switches` | A switch: 2 values, `CVAR_Bool`, one on-word and one off-word (`BoolWord`). `PDA_Chrome.Toggle` shows the state by the knob's side and fill, never a hue |
| `DrawTrack` | Track, white handle, and on UZDoom 5 a notch under the default (`PDA_EngineCaps.DefaultFloat`). A press on the track grabs it; a press on the number scrubs it, or types a value when released without a drag (`GrabNumber`, `ScrubTo`) |
| `Begin`, `Commit`, `Undo`, `UndoAll` | Every change is a `PDA_SetStep` (a cvar's value, an option's selection, a slider's value, one key's command). A change to the row the last step covers extends that step. A cvar step that reads unchanged when `Commit` runs waits up to `SETTLE_TICS` and is recorded once its queued server write lands (`Park`, `Settle`). Backspace with an empty search undoes |
| `Changed` | Against the default where `PDA_EngineCaps.Differs` reads one (UZDoom 5), else against the value when first changed while the tab was up. Flag rows (`OptionMenuItemFlagOption`) use the second rule; Del and RESET PAGE leave them |
| `SplitIcon`, `LabelText` | A label's leading symbol (`IconPoint`: arrows, technical symbols, shapes, symbols, dingbats) and its color escape draw as an icon centered in a slot `ICON_K` line heights wide: in the face where it has the glyph, else in `PDA_Page.GlyphFace`'s engine face at a whole pixel scale. PB writes its submenus so (`\cg⛧\c- Spawn Settings`, language.enu). Rows, headings, the page title, the trail and the category column |
| `TipFor` | Author text only: the tab's `RowHelp`, a MENUDEF `Tooltip` line (`ReadTips`; `MenuItemBase.GetTooltip` is version 4.15.1), or a `$<LABEL>_TIP` LANGUAGE string. A MENUDEF `Tooltip` fails the load on GZDoom 4.12.2 and 4.14.2 (measured), so the PDA's mods use the string |
| `Remove`, `RemoveKey` | Del, pad X, or a click on a key's x: on a binding row unbinds that key (`KeyBindings.SetBind(key, "")`); elsewhere `CVar.ResetToDefault`. `SetBind` is a fatal error outside menu code, so every caller runs from input |
| `FooterLegend`, `PDA_Legend` | Action - Key pairs for where the keyboard is, on the page's hint line from the content's edge (`PDA_Page.DrawLegend`), as every destination's. UNDO, UNDO ALL and RESET PAGE are buttons on the page title's row (`DrawPageHead`); none asks first |
| `IsHeading` | `!Selectable() && !IsGrayed()`. A press on a grayed row shows THAT SETTING IS NOT AVAILABLE RIGHT NOW |
| `Hostable(act)` | The doors the tab walks into: an `OptionMenuDescriptor` with items (`CanHost`, which refuses `JoystickConfigMenu`); a controller's door, as its page `*pad<n>` (`DoorAct`, `PadPage`; `PDA_PadPages` in `shell/padpages.txt`, the rows `OptionMenuItemJoyConfigMenu.SetController` builds, in player terms with the reset asked on the device, built on entering and again in `Tick` when a controller comes or goes, a walk into a pad that went climbing out); a list menu of static text and pictures only (`StaticPage`, `FillStatic`: headings and `PDA_PictureRow`s fitted to the list; Target Spy's Crosshair Pieces Reference). Other doors draw ENGINE SCREEN and open the engine's screen (user, 2026-12-18: forwarding to an engine page loses the PDA's improvements) |
| `ReportTree` | With `pda_dev 1`: row census, categories, rows with author text, and every door no category hosts (`engine screens`, walking the root's tree and each main-menu category's; 0 on the player's stack, 2026-12-18); then, on change, the center of each key's x on the cursor's row and of UNDO |
| Subclass hooks | `BuildCategories` (virtual, with `ClearCategories` and `AddCat`), `Recategorize` (builds them again where the tab is up, keeping the page shown while its category stays), `ShowCategory` (by place, where two categories open one menu), `ListsSubmenus`, `CanShow`, `BeginDraw`, `LayCats`, `DrawCats`, `DrawPageHead(..., titled)`, `DrawWalk`, `DrawRows`, `HelpHeight`, `DrawHelp`, `FooterLegend`, `DrawPaint`, `Shown`, `Painting`, `Cur` (the cursor's row), `OwnRows` (a page's rows that no option menu holds), `ActRow` (Enter or a click on a row the subclass acts on itself, from input), `DropSteps` (forgets a row's undo steps before its engine object dies); the journal's `Begin`, `Commit` and `Record(was, joined)`: a joined step undoes with the step before it. `PDA_TabLayout` arranges them in its panel |

Probes: `E:/tmp/setshot.ps1` with `E:/tmp/setprobe` photographs categories, a search and an undo; engine cvars refuse a probe's write outside menu input, so it changes `pda_nav`. `E:/tmp/keyshot.ps1` with `E:/tmp/keyprobe` removes Fire's Mouse1 with a click on its x and restores it with UNDO (Live runs). `E:/tmp/subnavshot.ps1` with `E:/tmp/subnav_probe` walks PB's submenus in the column by keyboard and clicks one and a category at `sn_x`/`sn_y`, `sn_cx`/`sn_cy` (screen pixels from a first run's photo).

## Main-menu entries

A game's main menu speaks for its modder (user, 2026-12-19: "if they wanted those settings to be prominent and highlighted, I think they should be"). `PDA_MainMenuRows.Read` (`shell/mainmenurows.txt`) sorts the rows the device has no tab for: `MM_SETTINGS`, an option menu beside the engine's Options (PB, BlooM, Brutal Doom Platinum, the D4 family's mod options); `MM_OPTIONS`, an option menu or list where the main menu has no engine Options row; `MM_HELP`, `ReadThisMenu`; `MM_SCREEN`, any other.

| Member | Behavior |
|---|---|
| `PDA_MenuDoorTab` (`screens/tabmenudoor.txt`) | One per `MM_SETTINGS` row, added after the class walk (`PDA_Page.Discover`), order 801: SETTINGS with one category, the mod's menu, its submenus in the column; named as the main menu names it, noted MOD SETTINGS unless the name starts "Mod " (Painslayer's Mod Settings, Guncaster's and Trailblazer's Mod Controls; `Note`); its icon is the main menu's cursor picture (user, 2026-12-19: "whatever the main menu highlight icon is"; `PDA_Tab.Picture`, `PDA_MainMenuRows.Selector`, the MENUDEF `Selector` as `ListMenuDescriptor.mSelector`: Doom's M_SKULL1, which DoomChristmas makes an ornament on the PB profile, BlooM's own skull, Heretic's M_SLCTR1), drawn in its own colors in every navigation and animated while lit; the puzzle-piece where the menu has no cursor picture or one more than `SHAPE` times as wide as tall or as tall as wide (Embers of Armageddon's selection box) |
| `PDA_HelpTab` | One for the first `MM_HELP` row, order 805: ReadThisMenu's pages (the map's F1 picture, else GAMEINFO's infoPage list) fitted in the content, a 200-line page at 4:3; Left/Right, the wheel, Enter and a click on the picture turn them |
| `PDA_Tab.Note`, `PDA_Tabs.Push(label, icon, note)` | A small dim line under the name in every navigation: the rail and the menu list shrink a noted name to its room and, where a face drawn in whole pixels stops short, break it at a space onto two lines (`NotedScale`, `SplitName`); the menu list gives a noted row its own height (`Measure`, `rowH`); the bar grows a note line while any destination has a note; the wheel shrinks the name by `NOTED_NAME` and runs the note under it. A note may go down to one screen pixel per face pixel (`NoteScale`) so it stays smaller than the names. An icon-only rail or bar shows the icon alone |

Photos: `E:/tmp/mmdump/mdcap.ps1 -Profile <ZDL name> -Out <dir> -Combos "SKIN:NAV:EDGE:TAB,..."` with `E:/tmp/mmdump/mdprobe` (title screen, `pda_mainmenu 1`; `station` wears the default theme; NAV and EDGE are `pda_nav`/`pda_nav_edge`, `-` for Auto; a combo cannot start with `-`, which the engine reads as a switch). Corruption Cards is left out of PB profile runs.

## Layout tab

Held out of 1.0 (user, 2026-12-16: "I just want that tab to not be available to people"; "I'll undo it when I'm ready"), and turned on from the PDA's Developer page (user, 2026-12-31): Enable Layout Tab, `pda_layout_tab`, help "Live edit display settings and UI widgets. Currently in Development." (the user's words). `PDA_TabLayout.Shipped` reads it: `Listed`, `PDA_Pages` (LAYOUT's SKILLS page and INTEGRATIONS' HUD-mods lines) and `PDA_LayoutPlay`'s keys follow it, and a reopened device rebuilds its tabs. Layout Panel Position sits on the Developer page beside it. KEYCONF runs a fixed command set on every line (VkDoom `c_dispatch.cpp:178-189`, `keysections.cpp:156-225`) and `filter/` selects by game, so nothing there gates: KEYCONF holds LAYOUT's aliases alone (`+pda_layout`, `pda_layout_lower`, `pda_layout_raise`), their binds are the Developer page's `Control` rows, and no key is bound by default. To ship LAYOUT: move Layout Panel Position back to PDA Settings, put the keys back in KEYCONF's section with their defaults (`'`, KP-, KP+; pda 495dabd), and let `Shipped` return true or drop the page. Proof of both states: `E:/tmp/layout_v1/live.sh` with the probe `E:/tmp/layout_v1/probe`.

`PDA_TabLayout` (`screens/tablayout.txt`) subclasses `PDA_TabSettings`. It is always bare. Its column lists PICTURE's pages and CONTROLLER's, then over a fully entered level the HUD elements, each element's page its own option menu in SETTINGS' rows and journal. Mods add elements and settings through `layout.*` (`../pda_themes/docs/layout.md`). Design map: https://claude.ai/artifact/E67RgaaX3ccVrKQcRDmfD3.

| Member | Behavior |
|---|---|
| `PDA_LayoutFinder` | Walks OptionsMenu, then the main menu's option menus, each menu once. An element is a menu with an X and a Y slider: the X cvar's twin first, the same name with its axis letter as y (`pi_xkey`, `pi_ykey`, `TwinAt`), else the Y whose cvar shares the longest prefix, `PREFIX_MIN` or more. The axis comes from the cvar's name before its label (`_x`, `xoffset`, `xmargin`, `position_x`, `horizontal`), since the minimap labels its Y slider "X Position"; a cvar naming sensitivity, speed, recoil, sway, aim, range or distance is no position, and such a word in the label rules out only an axis read from the label (Zion labels `HUD_XOffset` "HUD horizontal distance"). Its size slider shares the prefix less a trailing position word and holds what a twin's name has after its axis letter (`pi_keysize` for the keys; a sibling without that word never takes it), or is the only scale slider of a one-element menu. Named by the door that opens the menu less its signs and a trailing Options, Settings or Menu (`Tidy`: "± Status Widget Options" is "Status Widget"), grouped under the OptionsMenu or main menu door the walk came through; elements sharing a menu are named by their X slider's label less its axis and position words (`PartName`); the one whose label names nothing keeps the menu's name, else they are numbered. On the player's stack: 10 elements, none false |
| PICTURE | `PDA_LayoutFinder.PictureCvar`: the engine's settings the LAYOUT survey measured changing a paused frame and the LAYOUT check confirms, by page (Image, View, Rendering, Scaling), both engines' names where they differ (`vid_fixgamma`/`vid_gamma`); a cvar no menu shows is left out. `layout.picture` rows go on a Mods page. The pages are categories named `*picture<page>` whose rows `OwnRows` supplies. `RowHelp` adds a line to the rows a game can keep off the paused frame, measured on the D4 family: FOV (applied once play resumes), the HUD scales (an SBARINFO or ACS HUD at its own scale), crosshair scale (a game's own crosshair) |
| `Gate` | HUD elements list only in a level the player is in (`PDA_Bridge.LevelIsRun`), alive, after a tic, while no Service answers `layout.ready` with a reason; elsewhere the line under the list says what they wait for. A change while the tab is up rebuilds the column in place (`Recategorize`) |
| `AdoptElements` | `layout.hud` records `NAME;X;Y;SIZE;MENU;WHEN;GROUP`, each axis `[-]cvar[,SPAN][,MIN:MAX]` (`AxisSpec`; MIN:MAX is the range a drag and edit in play reach, `PDA_LayoutElem.RangeOf`, in place of the slider's): one with an element's X slider (else Y) restates it, another joins its GROUP or its menu's; groups regroup in first-appearance order. `PDA_LayoutElem` keeps each element's sliders, page, group, WHEN, span, direction and Service |
| `layout.box`, `layout.show` | The shown element's box draws as an outline and a press inside one picks it (`PickAt`, `Show`); `Tell` sends `layout.show` with the picked element's name and `""` to the one before |
| `Slide` | A press and drag on the game, outside the panel, moves the shown element's X and Y sliders from their values at the press, through the element's declared span and direction; without one the slider's range spans the screen but never more units than the screen has pixels, so an element never outruns the pointer (the minimap counts pixels to 10000). The drag is one undo step for both rows |
| `Wheel` | Over the game, a step of the size slider per notch; notches before a server cvar's write lands build on the value last written (`wheelWant`), as `PDA_LayoutPlay.StepFrom` does in play |
| Panel | `pda_layout_side` left, center or right; P, Shift+Enter or pad Y cycles it, the plates in its head pick one. The element list takes at most `COLUMN_SHARE` of the panel; the page head draws its buttons without the title. `BareUnit` (the page's unit while LAYOUT shows) sizes the panel as on a 16:9 screen of the screen's height, at most `PANEL_MAX` of its width, never below the page's `u`; text floors (`PDA_Text.LeastPx`, `LeastPixel`) read the screen's shorter side, so a portrait screen keeps the panel's proportions. The head's PDA plate returns to the tab LAYOUT opened from (`cameFrom`, through `PDA_Input.viewSeq` as TAB does); the legend names Tab. `PANEL_ALPHA` lets the game show through the panel. `PDA_Page.Focus` never remembers a bare tab, so the device reopens on a tab with its rail. PICTURE's Mods page heads each menu's rows with `PDA_LayoutFinder.PictureHead` (the mod as SETTINGS lists it, then the menu's title) |
| `ListsSubmenus`, `CanShow` | Both false: an element's submenus stay doors on its page, and a guide's LINK opens SETTINGS |
| IN PLAY | After the elements, while the gate passes: one page (`*play`) of the settings Services mark as felt in play. `AdoptPlays` reads `layout.play` records `SETTING;LABEL;MIN,MAX;STEP`: one that overrides nothing lists the setting's own slider row; one with a LABEL, range or step lists an `OptionMenuItemSlider` of its own that keeps the row's gray-out, so a label its menu shares ("World Multiplier") can be named apart. A cvar no CVARINFO declares is refused. E pins the cursor's row (`PinSetting`) |
| CONTROLLER | After PICTURE, everywhere (`PDA_PadPages`): Options (`*controller`), `JoystickOptions`' rows less its controller doors and their notes, with Bind sticks under the switch that turns controllers on while a stick direction has no bind (UZDoom 5, where sticks move the player only through binds, `PDA_EngineCaps.StickBinds`; it binds the engine's `commonbinds.txt` commands, one undo step, through `ActRow`); Rumble (`*rumble`, where the engine has `HapticsOptions`), its rows and Test rumble, a command row running `rumble 35 1 1 1 1` (UZDoom 5.0.3 source, `m_haptics.cpp` CCMD rumble); then a page per connected controller (`*pad<n>`), the engine's own rows (`OptionMenuItemJoyConfigMenu.SetController`) relabeled by class name (Speed, Press point, Curve point N push/speed) with the reset asked on the device (`PDA_PadReset`, `PDA_EngineCaps.ResetPad`). The engine refills `JoystickOptions` with new doors when a controller comes, goes or is switched off, deleting the old objects at once (UZDoom 5.0.3 source, `i_xinput.cpp:1050-1059`): `Stale` compares the doors in `Tick` and `Draw`, and SETTINGS' `RefreshPads` drops the old rows' undo steps (`DropSteps`) |
| Readout | On a CONTROLLER page two squares (`PDA_Stick`) show each tic's command (`PDA_PadPages.Sample`): MOVE and STRAFE as a share of full run, TURN and LOOK of a full push at speed 1.0 (1280 angle units a tic, UZDoom 5.0.3 source, `g_game.cpp:90`). A paused tic leaves the command as built; a played one as the player's think changed it, so a played tic reads `original_cmd` (UZDoom 5.0.3 source, `p_user.cpp:1676-1677`). The line under the list names what keeps the sticks from working |
| `UpdateLive` | On a CONTROLLER page while the gate passes, outside a netgame, demo, prompt or entry: a turn or look in the command sends `pda_pad_hold` 1 every `PDA_PadHold.RENEW` tics; once the hold is in place the menu lets play run (`Menu.OnNoPause`), so the look stick turns the view behind the panel. `REST_TICS` at rest, leaving the page or the tab, a prompt, or `OnLeave` set `Menu.On` and send 0. LAYOUT stamps `PDA_LayoutPlay.liveTic` every live tic; `UiTick` pauses play and ends the hold when the stamp goes stale (another menu over the device, the device gone) |
| `PDA_PadHold` (`shell/padhold.txt`) | A Thinker the hold's netevent makes (`PDA_LayoutPlay.NetworkProcess`, typed netevents refused): `level.setFrozen(true)` when its bit is clear, the player's `timefreezer` set so that bit spares them, `CF_FROZEN` to zero the move and keep the turn. `Release` gives back each value and destroys it; it lapses after `LAPSE` played tics without a renewal and on `WorldUnloaded`. A save taken during a hold carries it and lets go on load |
| `PDA_LayoutPlay` (`shell/layoutplay.txt`) | Edit in play. E pins the shown element (`Pin`) or IN PLAY's setting (`PinSetting`) and closes the device; `pda_layout_lower`/`pda_layout_raise` (KEYCONF, default `KP-`/`KP+` where free: every engine bind set leaves them to the automap) send `event pda_layout_step -1`/`1`, which `Step` takes on the setting's step grid, from the value last written when presses come within a tic (a server cvar lands a tic later); `+pda_layout` (KEYCONF, default `'`) sends `event pda_layout_hold 1`/`0`; while held, `InputProcess` eats mouse travel and the wheel and writes the element's cvars (`Travel`, `Grow`), travel in the mouse's own counts with `m_sensitivity_x/y` and the invert switches undone (`Counts`); `RenderOverlay` draws the strip over play. Only cvars a CVARINFO declares are pinned (`Declares`): an engine cvar's write outside menu code aborts. A static handler, so saves carry none of it; level handlers see input first, so Gearbox keeps the wheel while its menu is open. `UiTick` ends the pin when play ends and when a menu opens after the pinning device closed: Esc's menu eats the key's release (`menu.cpp:775-783`) |

`pda_dev 1` prints `LAYOUT ready`, each refused `layout.*` answer and the tallies, each element's sliders and Service, and each drag's travel and values. Adapters for public mods: `../pda_themes/pda_themes/layout.zs`; Arcade Doom answers for its threat panel and score card (`CSH_Service`), Thermal for its label (`THV_Service`), each with the box its renderer draws. Probe: `E:/tmp/layout/lrun.ps1 -Out <dir> [-Title] [-Set "lp_mode=1","lp_elem=0"]` with `E:/tmp/layout/lprobe` runs the player's profile without CorruptionCards and mk-champions and with the PDA's source folder: mode 0 photographs every element, mode 1 drags, wheels, moves the panel and undoes on one element. `E:/tmp/layout/lrun_src.ps1` also takes the arcade's and Thermal's source folders; with `E:/tmp/layout/lprobe4`, `lp_mode` 4 edits in play and a menu ends it, 5 flips the gate, 6 undoes a server cvar's wheel step, 7 moves Gearbox's wheel in play, 8 drags Thermal's label, 9 tunes IN PLAY settings through the Lower and Raise aliases, 10 prints the live binds. `E:/tmp/layout/player_engine.ps1` exits 1 while an engine outside the harness runs. CONTROLLER: `E:/tmp/layout/lrun_src.ps1 -Out <dir> -Probe E:/tmp/layout/jprobe -Mode 1` (`jp_mode` 0) turns the view with `+right` from the console over a rocket rising 0.2 a tic, prints the player, the hold and the rocket before, during and after, presses Bind sticks over unbound sticks and undoes it, then closes the device as the rocket's control; `jp_mode` 1 photographs the Options page, 2 closes the device mid-turn, 3 opens an engine menu mid-turn, 4 presses Test rumble (with `developer 3` and `haptics_debug 1` the engine prints `testing rumble with params`).

LAYOUT check: every PICTURE row and every element without a WHEN must change a paused frame; an element with a WHEN is measured through the sample its Service draws while picked (`layout.show`), and one that draws none counts as in play only, as does a `layout.picture` row with a help line (`CVAR;HELP`, shown by `RowHelp` from `pictureHelp`). Run `E:/tmp/layout/lrun_src.ps1 -Out lcheck_run -Probe "E:/tmp/layout/lcheck" -Mode 1 -Max 480 -Set "pda_dev=0"`, then `python -I E:/tmp/layout/lcheck.py E:/tmp/layout/lcheck_run` (exit 0 passes, 1 fails, 2 incomplete or noisy). It changes each item as the survey did (a quarter of a slider's range, an option's next value) under an undimmed menu, judges each against its own control frame, scales the picture to 0.5 for Use Linear Scaling, and stands two monster-flagged barrels in view for Sprite shadows. Run it after any change to `PictureCvar` or to the finder; 35 of 45 change the frame, Cook Grenades' countdown through its sample, and 10 are in play only: 6 elements with a WHEN and PB's 4 helped visor rows (2026-12-15).

Screen shapes and installs:

| Tool | Use |
|---|---|
| `E:/tmp/layout/lrun_fresh.ps1` | The player's profile on a fresh minimal ini (windowed `-W` x `-H`, `vid_scalemode 0`); test screen shapes and resolution here, never on a copied ini. `-Themes <pk3 or dir>` replaces pda_themes, `-Arcade` loads the arcade's source, `-Extra @('a.pk3',...)` appends archives, `-Drop <regex>` leaves profile archives out, `-Set @('k=v',...)` quotes a value with spaces. Pass arrays through `powershell -Command "& 'script' -Set @(...)"`, never `-File` |
| `E:/tmp/layout/lprobe4` modes | 15 PB HUD drag on a wide or tall window; 16 opening frames (title card, score card); 17 the arcade's Threat Panel and Score Card with their boxes; 18 Scale Mode to 320x200 and back by Backspace and Del (`LP_PassMenu` presses keys in its Drawer); 19 the PDA plate and reopening; 20 PICTURE's Mods page; 21 Target Spy's drag; 22 the device on its landing tab; 23 a destination change at 0.2 s and 0.5 s; 24 Simple HUD Add-ons' units; 25 Ammo Info's drag; 26 PB's visor settings in play; 27 Meteor Smash's Charge Gauge (box, drag, undo, PB's X margin); 28 the gauge on the title map (with `-Title`) |
| `E:/tmp/layout/stage4.py LIVE OUT ROOT rel[=PATH]...` | A pk3: the installed one with only the named files from the tree, or from PATH. Build every install from the live pk3 plus this mod's files; a file another session has unfinished work in ships as this mod's hunks applied to the installed copy (`E:/tmp/layout/build_ship.py`) |
| Install | Compile the packages in the profile's order (baseline 9 script errors: 8 droplets, 1 PB translation), run `player_engine.ps1`, back up the live pk3 to `E:/tmp/layout/backup/`, copy, `cmp`, and message the sessions editing the same pk3 before and after |

An engine cvar changes only from menu code: input events (`OnUIEvent`, `OnInputEvent`, `MenuEvent`, `menu.cpp:280-330`) and, on UZDoom 5, a menu's `Drawer`; a `Ticker` or an event handler aborts. Both runners restore a minimized test window (`SW_SHOWNOACTIVATE`) before a grab; a grab of a zero-size window otherwise ends the run and leaves its engine open.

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
| 57, 58, 59 | RELICS, CHRONICLE, DEMO (Services, `pda_themes`; DEMO while `pda_themes_demo` is on, Options > PDA Themes) |
| 72 | ENCOUNTERS (Service, `FuckableMonsters`) |
| 74 | COMPENDIUM catalog (Service; `RECIPES` in `tools/build_catalog.py`) |
| 76 | COMPENDIONIUM catalog (Service; `RECIPES` in `tools/build_catalog.py`) |
| 790, 800, 801, 805, 810, 900-990 | CARDS, SETTINGS, a mod's settings (`PDA_MenuDoorTab`), the help pages (`PDA_HelpTab`), LAYOUT, SAVE, LOAD, UI, QUIT |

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
- `demo.zs` (DEMO tab) and `demoskills.zs` (SKILLS DEMO pages) show every Service answer while `pda_themes_demo` is on (Options > PDA Themes > Demo Tab and Pages). A new layout, `pda.open` answer or page block gets a row or page there.
- Its repository is public and this one is private. Keep working notes, quotations, paths, names of unpublished mods and links to this repository out of it.
- No file of it names a PDA class. Every class begins `PDAThemes_`, and every include, sound and cvar `pda_themes`.
- Its generators and pack are in its `DEVELOPING.md` Building this module. The SKILLS DEMO clip comes from this mod's tool: from `pda_themes`, `python ../pda/tools/make_clip.py VIDEO -o clips` writes `clips/charnel.ivf`.
- Before shipping it, from `Addons/CUSTOM/pda`: `python ../joshs_arcade_doom/tools/audit_dependencies.py ../pda_themes` and `python tools/engine_matrix.py --after ../pda_themes`.

Unheard by ear: the sounds of `pda_themes`' `tools/make_sound.py`.

### Themes so far

| Theme | Verdict |
|---|---|
| UAC Station | removed at the user's request (2026-12-15: "if UAC station is like a template theme, it needs to be completely dried up and stowed away where it isn't seen"); no theme named it as a base. The default until 2026-12-12; "a bit dull and lifeless", then given a type pass. Its 1-bit rail icons stay as the rail icon set (`iconSuffix=_r`); its faces, colors, panel, plate, bar and emblem art, generators and constructor are in `E:/tmp/removed_themes/2026-12-15/uac_station` |
| GHOST (the PDA's `shell/ghost.txt`) | asked for as "more project brutality, a little cleaner, more blues", with "ghost in the shell, rudimentary pda". 2026-12-31 (user): the menu's bullet is "the project brutality cyan rotating UAC logo when it's loaded": role `cursorMark` draws `PDA_Mark` (PB's `uac_NNp` frames, tinted live) in `markInk` 32c8ff, the arrow without PB |
| BARE-ASS IN HELL (the PDA's `shell/doom93.txt`, `PDA_Doom93`; DOOM 1993 until 2026-12-15, DEFAULT until 2026-12-30, DOOM until 2026-12-31) | Renamed DEFAULT at the user's request (2026-12-15: "PB stays on doom 1993, but that theme should be renamed default"), then DOOM (2026-12-30: "The default theme should be called Doom, not default, and be listed as Doom (default)"), then BARE-ASS IN HELL (2026-12-31: "the current Doom (default) theme should be renamed Bare-Ass In Hell"; the arcade's Doom keeps its name, "leave the arcade theme alone"), listed as Bare-Ass In Hell (default); lists show `(default)` in place of a game, so it answers no `skin.for`. The default since 2026-12-12, "for purists": the engine's own fonts (NewSmallFont, BigFont). First "a very good attempt", "a little TOO true to 1994" (stone status bar, skull, bevels, on black); a title-picture backdrop was "too much", cramped. Redone 2026-12-13 as the overlay the user picked from three mockups ("I like B"): the game dimmed behind glass, gray menu names on a red bar, flat controls, a glass foot band, the melt. Asked with it: a footer with more structure, closer spacing checks, and the list's width given back to the page. Its first wheel (stone blocks, rivets, a skull) was rethought at the user's request 2026-12-14: the menu bent round, dark glass and the red bar at the pointer (`dial*`) |
| Grimoire (`pda_themes/grimoire.zs`) | "I love it". A module of its own: copying it into the PDA "will cause a conflict". 2026-12-14 (user): a bar "top or bottom positioned", "classic fantasy UI": seats on a leather strip with gem-set iron ends (`strip9`); then its side rail, a thumb index of leather tabs in gilt pages (`index9`, `tab9`). Its grained tabs and gilt pages drew as streaks once stretched and were rejected the same day as "weird created wood textures", with the hover (half of the pulled-out open tab) broken: redone in the bar's smooth steel, gold and black leather, hover in `tab9_hot` (`railCellHotArt`). 2027-01-01 (user: "update the documentation in pda_themes and update an example to show and demonstrate" contributed sound sets): the worked example of `soundSet` (docs/themes.md Sounds), six book sounds under `pda_themes/grimoire/` (tick, cursor, change, backup, advance, choose; -26 to -18 dBFS) by `make_sound.py grimoire`; clear, invalid and the two intermission sounds stay the game's. Heretic defines no `intermission/tick` (S_GetLength 0), so its tick is new sound there. No verdict yet |
| Charnel (`pda_themes/charnel.zs`) | for BlooM, after its walls that rot to meat and pipes. "That transition is AWESOME"; later "too slow": `turnPace=1.8` puts the rot at half a second (2026-12-14). Its wheel, a flesh gear, was removed as "hokey" (2026-12-30): menu or rail only |
| Cybergoth | neon and stained glass. "I love it but it doesn't fit", too near Bloodstained. Kept only at `E:/tmp/cybergoth_backup` |
| Castle (`pda_themes/castle.zs`, art by `tools/make_conversions.py`) | Castle for Brutal Wolfenstein, after the arcade's theme of that name, whose direction the user approved; it goes on the first time in its game (`PDAThemes_Handler.Own`). No verdict yet |
| Wasteland (`pda_themes/wasteland.zs`; CODEC until 2026-12-15) | made after Siren's codec calls; "now the ashes theme", renamed WASTELAND by the user's pick (2026-12-15; the arcade's Wasteland pairs with it by `theme.skin`, the arcade's Codec stays Siren's and pairs with none): `skin.for` Ashes, goes on first in Ashes (`Ashesmap`), the wheel on the left by default. Its text was "not easily readable" in SETTINGS: VT323 is no true pixel font (a 40-unit dot grid), so its faces are rasterized at 25 px, where a dot is a pixel, 2 units a dot (`textPixel=2`), and `textPairAt=1200` keeps it at 1 screen pixel a dot below 1200 (1080p fits) and 2 above (1440p). Side rail frame off (`railFrame=0`, the user via m-doom-e3) |
| Console, Brutal | removed at the user's request |
| PRAETOR (the PDA's `shell/praetor.txt`, `PDA_Praetor`; art by `tools/make_artpraetor.py`; in `pda_themes` until 2026-12-15) | for the Doom 4 conversions; the user named Embers of Armageddon the best of them (2026-12-15), so it follows Embers: menus in Michroma (Embers' own menu face, OFL), the game dimmed red as behind its menus, the open name boxed in red with `>>` chevrons, HUD-style frosted glass, dossier tabs along the top, the rot as a burn (char, then glowing coal). Research frames: `E:/tmp/d4look` (Embers title, menus and six Doom II maps; `run.ps1 -Game X -Mode title|maps`). Its weapon wheel was rejected the same day: "no wheel. Too corny"; it has no wheel. Goes on first in any D4 game (`PDA_SkinPairing`, `PDA_Presence.Doom2016`) |
| FACET (the PDA's `shell/facet.txt`, `PDA_Facet`; art by `tools/make_artfacet.py`; in `pda_themes` until 2026-12-15) | for Siren: minimal techno-noir in blue, after Siren's own quiet interface. Picked from three mockups (Hairline, Facet, Noir), then "give it some copper in the backdrop, but use the triangles": copper only in the ground's triangles at the foot, `statusLiveInk` and the map's keys. A full-strength ground was too busy live; it stays calm where the page is read. Solid navy with GHOST's turning wireframe since 2026-12-15 (`dim=1.0`, `wire`). Goes on first in Siren (`PDA_SkinPairing`, `PDA_Presence.Game` "siren") |
| EMPLOYEE DATA DEVICE (the PDA's `shell/edd.txt`, `PDA_EmployeeData`); art by `tools/make_artedd.py`, faces EDDTEXT/EDDHEAD by `make_fontthemes.py`, line icons `<stem>_o.png` by `make_icons.py` | after Doom 3's PDA (2026-12-31). Mockups (Field Unit, Handheld, Hellbreach): https://claude.ai/artifact/G8czHw2oJ5ciNAZtzceGut, renderer `E:/tmp/d3pda/mock.py`. The user first took Handheld and Hellbreach, the seeker lines, the name Employee Data Device, no pairing; HELLBREACH was built beside PRAETOR in EMPLOYEE DATA DEVICE's structure, then removed at the user's word ("do away with the hellbreach theme", 2026-12-31; its class, art and pre-removal sources in `E:/tmp/removed_themes/2026-12-31/hellbreach`). EMPLOYEE DATA DEVICE stands second in the list, after the default ("make employee data device the second choice after bare-ass in hell": `PDA_SkinService.Rank` 0). Its sounds are beeps ("tone down the sound effects of EDD, more beeps fewer gunshots": `soundSet=pda/edd/`, `PDA_Sound`; Doom's pistol played for `menu/choose`, `menu/advance` and `intermission/tick`). After the first build: "the intention is there, it's the details that are lacking"; then "ditch handheld, just go with field unit. That does away with the overlay": the device frame and its page offset were removed from the PDA (`frameArt`, `frameInset`, `Screen.SetOffset`; copies in `E:/tmp/pda.pk3.before-ghostbadge`). Field Unit as built, at the user's asks: nav with no icons and white lamps ("lose the icons, go to the white indicators": `railIcons=0`, `railNamesEnd`, lamp in `railCellArt`), rows centered with less spacing (`railRowH=52`, `railCentered`), "the header should go full width above the nav" (`headerFull`), Doom 3's header (`headerFlip`, `deviceTag` UAC-ID 134981; EMPLOYEE DATA DEVICE on it, "I prefer the employee data device wording"), "folder tabs and darkened/gradient backdrops on the windows" (`panelTabArt`, glass ramp baked in `panel9`), then "the file tabs should be on the left" and "more consistency on what is and isn't contained in a file panel" (`filePanels`: `PDA_Chrome.FilePanel`/`FilePad`/`FileRoom` round SETTINGS' columns, NEW GAME whole, LOADOUT's columns, SKILLS' topics, the catalog shelves and rosters, the UI page), small-capital headings (`smallCaps`), and "it requires a form component design language" (`keyArt`, `switchArt`, `knobArt`). Proof: captures on the PB stack at 2560x1440 with the player's nearest filtering (`E:/tmp/d3pda/pbrun.ps1`, cfgs in `E:/tmp/d3pda/cfg`); other themes captured identical before and after. Traps: the harness's default filtering drops thin stems in the header's small text, the player's settings read; `navArt` sized a side rail even with `railFrame=0` (fixed at the user's pick: `PDA_Tabs` Layout and Width read the frame only with `railFrame`, and a side rail is as wide as its longest name, `NamesNeed`, `FIT_SLACK`; WASTELAND's side rail moved, names whole, `E:/tmp/d3pda/wl_final2.png`). Every theme: LOADOUT's lists had no scrollbar ("this has always been an issue"); `PDA_Grid.DrawBar` now draws as `PDA_Scroll` does (8 wide, track and thumb) and LOADOUT, NEW GAME's columns, SKILLS' topics and the ARMORY/EQUIPMENT/module shelves call it, rows giving the gutter to it while a list scrolls (probe `E:/tmp/d3pda/lprobe`, a seeded `pda_loadout_sets`). No verdict on the Field Unit build yet. 2027-01-01 (user: "while a game is active, add the map in the backdrop like it is in ghost"): `wire=6fdbe8|wireAlpha=0.8`, and `panel9`'s glass from 0.90-0.97 to 0.72-0.78 opacity (`make_artedd.py`), since at the old glass the wire showed at 5-9% behind the file panels; text stays clear over it (captures `E:/tmp/grim/shots/eddwirefinal`) |
| The move of 2026-12-15 | at the user's decision the PDA ships BARE-ASS IN HELL, GHOST, PRAETOR and FACET, and `pda_themes` keeps GRIMOIRE, CHARNEL, CASTLE and WASTELAND with RELICS, CHRONICLE, SKILLS, the map style and the demos. Art, faces, colors, the burn sound and the first-load pairing moved with FACET and PRAETOR; the regenerated files matched the old byte for byte |
| The Dark Sanctum | removed at the user's request (2026-12-15: "drop dark sanctum, though I do like the darkness transition"), after "cute rather than scary". Its darkness transition (`bleedArt` `shadow.png`, a near-black sheet with no texture in its body; `shadow_sheet` in `make_sanctum.py`) is saved inactive at the user's request (2026-12-15: "drop the darkness transition, or save it inactive"), used by no theme; the whole theme is in `E:/tmp/removed_themes/2026-12-15/pda_themes_before_sanctum.tar` |
| Lost Levels, Decay | removed at the user's request (2026-12-14); copies in `E:/tmp/removed_themes/2026-12-14` (scripts, art, faces, sounds, and the shared files before the edit) |
| Wasteland, PLAIN | removed at the user's request (2026-12-12); copies in `E:/tmp/removed_themes`. `PDA_Skin.Plain` is the one parent every theme names (`skin.base` `"plain"`): `Default()`, `Station()` and `Base()` were folded into it at the user's request (2026-12-15: one bare, invisible parent), with the values `plain` had |

| The user said | Apply |
|---|---|
| "focus put on type and text. readable, but lofi" | typefaces first; `textPixel` for pixel faces |
| text larger, wheel entries larger, larger still; fewer, roomier sections | `textScale`, `wheelText`, `wheelShows` |
| the sweep "doesn't make sense in the hexen universe" | a transition that belongs to the universe |
| the blood "needs more detail" | painted detail over repeated strips and gradients |
| a layout builder is "a lot to support"; "make the theme specify it" | skin roles; no player override, no arranging screens |
| "remove pda temporarily" | look at the game without the PDA first |
| "fix that [the cue], but can we give themers the ability to make transitions" (2027-01-01) | the cue plays on every destination change, so BARE-ASS IN HELL and GHOST click `menu/cursor` and the pda_themes cues are heard; `turnDraw` + `skin.turn` let a theme's Service draw its own, SHUTTER (`demoturn.zs`, listed while `pda_themes_demo` is on) the example |
| "work with the colors on the load and save screens to stand out but still work with their respective themes" (2027-01-01) | roles `warnText`, `badText`, `goodText` (TEXTCOLO) for a save's state in `PDA_SavePanel`; each theme but BARE-ASS IN HELL sets three from its own colors (Praetor's warn deeper than its counted amber, Castle's rose and moss to read on its red list); the comment is `whiteText`, ordinary rows `grayText`. Captures with the player's stamps: `E:/tmp/loadcol` (`st_*.cfg` carry `pda_savestamps` with the save paths rewritten) |
| "maybe save as an option and then build on it" | a variation is a new theme beside the old one |
| "After the corresponding theme names, display (Bloom) or (Hexen)" | `skin.for`: the game after the name, in lists only |
| "The default theme should be called Doom, not default, and be listed as Doom (default)", the others "in capital case, not all caps" (2026-12-30) | `PDA_SkinService.Titles`: each name through `PDA_Text.Capitals`, the default's `(default)` in place of a game; the arcade's list on the UI tab gives names only, its Doom marked the same |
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

`d94/g.cfg` wears GHOST at 2560x1440 with the player's nearest filtering and finds; `a.cfg` BARE-ASS IN HELL. `E:/tmp/blood/mp` is a probe for `rec.ps1` that films two changes of destination in each theme of `mp_skins`; `E:/tmp/d94/irun.ps1` photographs the device at an intermission in each theme of `-Want`.

Numpy, Pillow and fontTools: `C:/Users/e-bla/miniconda3/envs/computer/python.exe`. `pda_themes`' `tools/make_grimoire.py` has noise, relief lighting, metal, stone and leather; `make_fonts.py` makes faces from OFL sources.

Shipping: the user often has the game open. Check `tasklist` for an engine; pack to `.new`, back up to `E:/tmp`, rename. Backups: `E:/tmp/<name>.pk3.before-<change>`.

### Traps

- The Bash tool collapses backslashes in heredocs: write a script with Write when it holds any.
- ZScript reserves `in`, `let`, `play` and more as method names in any case, and a method and a constant that differ only in case collide.
- Window shape: `run.ps1` ignores `-W`/`-H`; put `win_w` and `win_h` in the cfg, or every aspect test is 16:9.
- A killed engine writes no ini: a probe that needs its cvars kept runs `quit` through `PDA_Page.DeferCommand`.
- `CR_` colors come from a glyph's luminance: flat white makes `CR_GOLD` lemon. `CR_BLACK` runs up to `#505050`; multiply by `PDA_Skin.OUTLINE` for black.
- Text starts six units inside a panel: keep `panelArt` outside that.
- A larger `textScale` overruns any room sized as `PX * u`; use `PDA_Text.Tall`.
- UI sizes each column from its contents: the navigation from its chips, a list from its names. Short of width, the navigation goes centered under the lists and the body scrolls to the cursor (`PDA_TabReplaceUI.Draw`). Probe a theme change there at 1920x1080 with the side menu, at 2421x1424 with a rail along the top, and with the arcade's chooser open (`csh_theme_choice` set): `E:/tmp/ghostlist/run.ps1` with `probe/` (`ghl_seq` names the themes to choose; `@n` aims at item n).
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
| `keystats/run.ps1 [-Phase 0/1/2] [-Load auto02.zds] [-Shots 1] [-Extra "+set csh_tally_page 3"] [-Files ...]` with `keystats/probe/` | KEYS and KEY DOORS on Doom II MAP04: a locked switch pressed without and with its key, a door opened by script, a key left lying; phase 1 autosaves and phase 2 loads it; `-Shots 1` ends on the intermission |
| `keystats/run2.ps1 -Name r [-Files ...]` with `keystats/probe2/` | `pda_map_keys` over three MAP04 visits in one session (a worse run keeps the record, a better key count replaces only the keys); photographs MAP and PROGRESS (screenshots every 35 tics, each view held 140) |
| `modsprobe/run.ps1 -Out n` with `modsprobe/probe/` | SAVE and LOAD over copies of saves in `modsprobe/saves`, records seeded: no record, same mods, the mod list, another mod setup, codes, the name entry over the mod list |
| `ldprobe_run.ps1` with `ldprobe/` | LOADOUT and NEW GAME: slot table, sets, a launched kit (`-Chosen`), the weapons held and their ammo |
| `pda_audit.ps1`, `pda_audit2.ps1` | ARMORY, BESTIARY, EQUIPMENT, LOADOUT and NEW GAME photographed in each conversion |
| `fatal_text.ps1 -Id <pid>` | The text of an engine's Fatal Error window, which never reaches `-stdout`. UZDoom 5 draws that window itself (ZWidget) and the script reads nothing; capture it with `keystats/grab.ps1 -Id <pid> -Out <png>` and read the image |
| `engine_sweep.ps1` | Closes the engines a run left behind |
| `demo/batch.ps1 [-Only a,b]` with `demo/dp` | Showcase clips at 2560x1440 60 fps: PDA tours, arcade fights, parry kicks, per game (`demo/games.ps1`). `demo/rec.ps1` films at `i_timescale 0.25`; `demo/finish.sh` encodes to `E:/M.Doom/Captures/pda_demo` |

- Capture with PrintWindow; size from `GetWindowRect`, crop the client area.
- Never pass `-skill`: it autostarts and every handler fires twice. Put skill and map in the cfg or use `+map`. Pass cvars through `-exec <cfg>`. Redirect `-stdout`; `+logfile` produces nothing.
- A probe's own menu sets `DontDim` and `DontBlur`, or the engine dims the game under it and lighting changes measure as nothing (`E:/tmp/layout/lcheck`).
- A probe's drag holds `PDA_Input.live` and `curX`/`curY` every tic and calls `page.SetCapture(true)`: the page presses only while capture is on.
- Keyboard injection never reaches the engine. Call `MenuEvent(mkey, true)` for `MKEY_*`; set `PDA_Input.curX/curY/wheelNet` every tic; click with `Hover(x,y,true)` then `Activate()` in one `UiTick`, which runs outside menu code. A click that must run inside it (a key bind write) goes through `PDA_Input`: set `live`, `curX`/`curY` and bump `moveSeq`, then bump `clickSeq` a tic later; on UZDoom 5 the page performs it in its Drawer (`keyprobe/`). Open a destination with `Menu.SetMenu('CSH_ResultsPage')` then call `PDA_Page.Focus(index)`.
- Run a control for every measurement; require a control difference under 0.05% of the frame.
- Pass `-nomonsters` on the command line; a cfg cannot set it. Set `use_mouse false`.
- Leave Corruption Cards out of unattended runs. Seed the CARDS tab with `pda_cc_deck`/`pda_cc_state` in the `-Cfg` file.
- PROGRESS needs rows for the current `csh_setkey`; seed `csh_score_table` in the `-Cfg` file with `sv_cheats 1`.
- Isolate PB's HUD by diffing `screenblocks 11` against `12`.
