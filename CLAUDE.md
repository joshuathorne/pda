# PDA maintainer instructions

Scope: editing the PDA itself (`Addons/CUSTOM/pda`, shipped as `Addons/GAMEPLAY/pda.pk3`).
Contributor protocols for other mods are in `DEVELOPING.md`; reference material is in `README.md`.

## Pre-implementation gate

Read the source before hooking any engine API, event, cvar, menu class or another mod's class. Cite it in the comment: engine sources by file:line, mod sources by file and symbol.

| Source | Location |
|---|---|
| Engine ZScript and C++ | `E:/M.Doom/Repos/VkDoom`, `E:/M.Doom/Repos/gzdoom-rt` |
| Project Brutality | `E:/M.Doom/Repos/Project_Brutality` |
| Arcade Doom | `E:/M.Doom/Addons/CUSTOM/joshs_arcade_doom` |
| Satan's Recall | `E:/M.Doom/Addons/CUSTOM/satans_recall` |
| Shipped builds (may differ from the repos) | `E:/M.Doom/Addons/GAMEPLAY/*.pk3` |

Both engine repos approximate UZDoom 5.0.3 and lack its own APIs, such as `AllEpisodes`/`AllSkills`.

Skip the gate only for edits confined to PDA logic that touch no engine or cross-mod surface.

## Post-implementation gate

A clean compile proves only that the archive loads. Ship every change with one of these proofs:

1. Citation: the source that settles the behaviour.
2. Measurement: numbers from a script or a live run, with a control.
3. Readout: a `pda_dev` (or `temporal_dev`) trace the user can check.

With none of the three, report the feature as unverified.

Verify the edit landed:

- Assert each replacement anchor exists before replacing.
- After patching, grep for what you added and what you removed.
- After a structural edit, check brace balance and the file head.

## Compile loop

Single archive: the `-norun` command, exit codes and error strings are in DEVELOPING.md Checks. Run it from `E:/M.Doom`; `-norun` exits 1337, which the OS reports as 57.

Full player profile:

```powershell
powershell -File E:\tmp\sr_pda_zdl_compile.ps1 -Zdl "E:\M.Doom\roms\Project Brutality.zdl" -Log "E:\tmp\<name>.log"
```

- `-Log` is mandatory and must be under `E:\tmp`.
- Baseline: 9 script errors from other mods (8 in `droplets_1.3.1.pk3:decorate.txt`, 1 PB `"translation" line 1`). Treat any other error as caused by the edit.
- A class failure prints no "Script error"; `E:/tmp/pda_compile.ps1` greps the log for every error string in DEVELOPING.md Checks.
- Never pass an array to `E:/tmp/compile.ps1 -Files`: extra mods bind to `-Log`/`-Shot` and the second file is deleted.

| Script (`E:/tmp`) | Use |
|---|---|
| `sr_pda_zdl_compile.ps1` | `-norun` of the player profile |
| `zdl_compile.ps1` | `-norun` of any other `.zdl` profile |
| `pda_compile.ps1` | `-norun` of the PDA with the full error grep |
| `stack_files.ps1` | The single copy of the load order; dot-source and call `Get-StackFiles -Mode src` (source trees) or `-Mode pk3`; `-WithCards` adds Corruption Cards |
| `stack_compile.ps1` | `-norun` of the stack with the PDA and Arcade source trees |
| `mod_compile.ps1 <mod>` | `-norun` of one `Addons/CUSTOM/<mod>` directory alone |

## Packing

The stack loads the pk3. A source edit has no effect in game until packed.

```bash
cd E:/M.Doom
python Addons/CUSTOM/pda/tools/pack.py Addons/CUSTOM/pda Addons/GAMEPLAY/pda.pk3.new
```

- Diff the `.new` against the live pk3, back up the live one, then rename over it.
- Never pack while the engine might launch.
- `pack.py` skips `.git`, `tools/`, `__pycache__`, `.gitignore`, `.gitattributes`, and every `.md` except `README.md` and `DEVELOPING.md` (`tools/pack.py`, `SKIP_DIRS`, `SKIP_FILES`, `KEEP_DOCS`). `credits.txt` ships; it carries the Font Awesome attribution.
- If a compile error appears in a file you did not edit, check its mtime: another session may be editing the tree. Then pack only your files with `E:/tmp/pylibs/ship_mine.py`.

## Audits

Run from `Addons/CUSTOM/pda`. All must exit 0 before shipping.

| Command | Enforces |
|---|---|
| `python tools/audit_discipline.py` | The four house rules: colour, font, canvas, clip |
| `python tools/audit_docs.py` | Every `PDA_X.Member(` and bound-local `.Member(` in the ```` ```zscript ```` blocks of `DEVELOPING.md` and `README.md`, and anywhere in `example_service.txt`, exists and takes no extra arguments. Missing required arguments go undetected. Fails if any of the three files is missing. |
| `python tools/audit_case_collisions.py [roots...]` | No identifiers in one class that differ only in case (`Attempt to redefine`). Default root `pda_classes/`; pass `../yourmod` to check a consumer. |
| `python tools/audit_enginechrome.py` | The engine back button never draws over the device; bans `OpenTextEnter`/`StartMessage`; no PDA menu chains `Super.Drawer()` |
| `python tools/audit_art_names.py` | Every art reference is a full path, so 8-char lump-name collisions are inert |
| `python tools/audit_temporal.py` | Every `temporal_` cvar (except `temporal_dev`) has a `TT_Options` row, every `TT_` string resolves, presets cover every dial, README Autosave defaults match `cvarinfo.txt`, the SKILLS page names live cvars |

`audit_temporal.py` parses `README.md` from `## Autosave` to the next `## ` and matches the row labels Progress per save, Time between saves, Calm first, Lowest health, Wait for sleeping monsters, Wait after keys, switches (`tools/audit_temporal.py`, `ROWS`, `main`). Renaming that heading or those labels requires editing `ROWS`.

Cross-mod gates live in `joshs_arcade_doom/tools`: `audit_comments.py ../pda`, `audit_dials.py` (run from `E:/M.Doom`), `audit_dependencies.py`. `audit_dependencies.py` misses a foreign class whose name is also an engine word.

## House rules

| Rule | Exempt files (`tools/audit_discipline.py`, `COLOUR_OK`, `FONT_OK`, `CANVAS_OK`, `CLIP_OK`) |
|---|---|
| Colours come only from `PDA_Skin` roles; no `Color(...)` or hex literal elsewhere | `skin.txt`, `keycap.txt` (pad buttons), `skinservice.txt` (parser), `tabmap.txt` (map legend), `equipment.txt` (low-ammo gauge) |
| No file names a font; the page resolves one face and threads it as `Font f` | `skin.txt`, `page.txt`, `picker.txt`, `guide.txt`, `resultspage.txt`, `mapoverlay.txt`, `temporal.zs` |
| `DESIGN_W`/`DESIGN_H` are declared once | `widgets/layout.txt` |
| Clip only through `PDA_Clip.Push`/`Pop`; never finish with `Screen.ClearClipRect` | `widgets/layout.txt` |

Further rules:

- Rules shared with mod authors are in DEVELOPING.md: art paths (Art paths), text sizing and `PText` (Sizes), class lookup through a variable (Services), EventHandler registration (Services), face height and luminosity (Typeface), tint alpha (Value formats), clipping (Geometry and clipping).
- Derive line advance from `f.GetHeight()*scl`.
- Draw structural marks (chevrons, toggles) as geometry. Fonts are for labels.
- Never hand the screen to an engine menu for text entry or yes/no. Use `PDA_Page.OpenEntry`/`Confirm`; `OpenTextEnter` and `StartMessage` are banned (`tools/audit_enginechrome.py`, `BANNED`).
- No file under `integrations/` names a class of the mod it reads. Read cvars by name, open menus by name, resolve classes through a variable, gate with `Listed()`.
- Never edit generated files; edit the generator and rerun (see Generators).
- Comments: short, present tense, state what the code is. Cite the source for non-obvious reasons.
- No backwards compatibility: removing a thing removes every trace.
- Never write to `C:`; scratch goes to `E:/tmp`.
- No git actions unless asked.

## Folder map

| Path | Contents |
|---|---|
| `zscript.txt` | Includes in dependency order. A file may move folders; its include position must stay ahead of its users. |
| `pda_classes/widgets/` | ui-scope drawing and navigation primitives; take skin, font and rect as arguments |
| `pda_classes/shell/` | Page, tab base, skin, skin service, input, bridge, report, status screen, loadout and new-game data, map identity, title quiet, map overlay |
| `pda_classes/screens/` | One destination or modal per file: save panel, settings, autosave, map, HUD map, new game, loadout, replace UI, picker, guide, module tab. No screen opens or names another destination. |
| `pda_classes/integrations/` | `ccbridge.txt`, `corruptioncards.txt`, `arcade/` (Arcade Doom's device half: data readers, `tabs/`, results page, main-menu gate, `CSH_StatusScreen`, stamp) |
| `pda_classes/range/` | Training range handler, menu, picker, service |
| `pda_classes/temporal/` | Autosave: `temporal.zs` (`Temporal_Handler`), `temporal_guide.zs` (SKILLS page), `temporal_words.zs` (value words, `TemporalSlider`) |
| `mapinfo.txt` | Event handler registration, `statscreen_single`, map `PARRYRNG` |
| `cvarinfo.txt` | All `pda_*`, `parryrange_*`, `temporal_*` cvars |
| `MENUDEF.txt`, `LANGUAGE.txt`, `KEYCONF.txt` | Options menus (incl. `TT_Options`), strings, map/range aliases |
| `fontdefs.txt` | `PDAFACE` (display face, from `joshs_arcade_doom/tools/make_font.py`), `PDAMONO` |
| `LOADACS.txt`, `acs_source/`, `acs/` | Corruption Cards bridge ACS; compile `acs/PDACCB.o` from `acs_source/pda_ccb.acs` with acc by hand |
| `graphics/` | Rail icons, UI slices, fonts, range textures, `tt_spin0-3` |
| `maps/`, `TEXTURES.txt`, `rangemon.txt` | Training range map, textures, monster roster |
| `pda_iwadnames.txt`, `pda_loadout_tree.txt`, `pda_loadout_forbidden.txt`, `pda_weapon_art.txt` | Data lumps |
| `example_service.txt` | Reference Service; excluded from `zscript.txt` |
| `tools/` | Pack, audits, generators |

## Generators

Pillow lives at `E:/tmp/pylibs`. Set `PYTHONPATH=E:/tmp/pylibs` and run from a cwd other than `E:/tmp`, where `inspect.py` shadows the stdlib.

| Script | Output |
|---|---|
| `make_tabicons.py` | Rail icons (base, H, `_r`, H_r per icon), Font Awesome |
| `make_retro_icons.py` | `_r` 1-bit icons for the Station skin |
| `make_ui_slices.py` | Nine-slice art; prints the `SetPanelArt`/`SetPlateArt` calls with insets |
| `make_emblem.py` | UAC emblem |
| `make_mono_font.py` | `PDAMONO` at 65 units |
| `make_notice.py` | `graphics/tt_spin*.png` from `tools/art/` |
| `make_rangetex.py` | `PRG*` range textures |
| `make_range.py` | `maps/PARRYRNG.wad` (UDMF). Holds `ZS_*` copies of `range.zs` constants (player start, 35 pen slots, pedestal, plinth) and fails on mismatch; update both together. |
| `make_rangelist.py` | `rangemon.txt` from PB, GK and monster-pack pk3s; rerun when monster packs change |
| `make_iwadnames.py` | `pda_iwadnames.txt` (see Open defects) |
| `make_loadout_tree.py [pb.pk3]` | `pda_loadout_tree.txt` |

New rail icons need a Font Awesome line in `credits.txt`.

## Quick reference

| Task | Use | Location |
|---|---|---|
| Add a built-in destination | Subclass `PDA_SharedTab`; set `Label`, `Order`, `Contexts`, `Listed` | `shell/tab.txt`, `screens/` |
| Add an arcade destination | Subclass `CSH_Tab`; gate `Listed()` on `PDA_ArcData.Present()` | `integrations/arcade/tabs/` |
| Give a framework tab an icon | `CSH_ResultsPage.IconFor` (SAVE, LOAD, exact `PDA_TabSettings`); the page's answer wins over the tab's | `integrations/arcade/resultspage.txt`, `shell/page.txt` |
| Read another mod's state | Cvars by name; `ServiceIterator.Find("<Service>")` | `integrations/` |
| Choose a colour | A `PDA_Skin` role | `shell/skin.txt` |
| Choose a font | The threaded `Font f`; `PDA_Page.ReadFace(f)` for prose | `shell/page.txt`, `ReadFace` |
| Size text | `PDA_Text.Scale(f, px, u)` | `widgets/text.txt`, `PDA_Text.Scale` |
| Lay out | `u = PDA_Layout.Scale(W,H)`; `PDA_Rect` splits | `widgets/layout.txt` |
| Clip | `PDA_Clip.Push` / `Pop` (intersects with the current clip) | `widgets/layout.txt`, `PDA_Clip.Narrow` |
| Scroll a region | `PDA_Scroll.Begin`/`End`; hit-test with `Inside` | `widgets/scroll.txt` |
| Nest a grid in a scroll | Grid draws every row; host calls `RevealScreen` and gates hits with `Inside` | `integrations/arcade/tabs/base.txt`, `CSH_Tab.RosterUnbounded` |
| Ask for text or yes/no | `PDA_Page.OpenEntry` / `Confirm` → tab `TextEntered` / `Confirmed` | `shell/page.txt`, `OpenEntry`, `Confirm` |
| Host an engine option row | `PDA_TabSettings` (`PDA_KeyGrab`, `PDA_CmdRunner`, `BeginField`) | `screens/tabsettings.txt`, `screens/borrowedmenus.txt` |
| Add a settings-backed tab | Subclass `PDA_TabSettings`; override `RootMenu`, `Searchable`, `ValueText`, `RowHelp` | `screens/tabautosave.txt` |
| Report a rejected contribution | `PDA_Report` (prints under `pda_dev 1`) | `shell/report.txt` |
| Stamp saves for a mod | DEVELOPING.md Save stamps | `screens/savestamp.txt`, `integrations/arcade/stamp.txt` |
| Annotate a save | Append `KEY>NOTE` to `pda_save_notes` | `cvarinfo.txt`, `pda_save_notes` |
| Add a HUD MAP element | A `PDA_HudElem` seed, gated on its mod's cvars | `screens/hudmap.txt` |
| Add a cvar | `cvarinfo.txt`, scope per Cvar scope below | `cvarinfo.txt` |
| Request an autosave | `Autosave()` (special 15) | `temporal/temporal.zs`, `Temporal_Handler.Fire` |
| Add a handler | Class + `mapinfo.txt` `AddEventHandlers` | `mapinfo.txt` |

## Load order

The order and its rules are in README.md Load order; consumer load errors are in DEVELOPING.md Load order.

- `statscreen_single`: last archive wins (`gi.cpp:477`; read at `wi_stuff.cpp:1168`). The PDA names `CSH_StatusScreen`; the arcade names its device-free `CSH_ResultsScreen`.
- Four archives set `statscreen_single`: `joshs_arcade_doom.pk3`, `pda.pk3`, `mdoom.pk3`, The City of the Damned. ZScript cannot read the settled value; check it at a real intermission with `E:/tmp/order_shot.ps1`.
- `temporal_teleportation.pk3` and `pda.pk3` both declare `Temporal_Handler` and `Temporal_Guide`.
- Player profile: `E:/M.Doom/roms/Project Brutality.zdl`.

## Engine requirement

`pda.pk3` requires UZDoom 5.0.3. `PDA_TabNewGame` reads `AllEpisodes`/`AllSkills` (`screens/tabnewgame.txt`); on another port the unknown identifier fails the whole archive. The rest of the ZScript targets version 4.12.

Portable route: build the lists from the items of `MenuDescriptor.GetDescriptor('EpisodeMenu')` and `('SkillMenu')`. The descriptors carry names only, so per-skill descriptions, `MustConfirmText` and difficulty factors are lost (`src/menu/doommenu.cpp:1271-1300`).

## Cvar scope

| Scope | Behaviour | Use for |
|---|---|---|
| `nosave` | `CVAR_CONFIG_ONLY`: archived, excluded from savegames and network; a write applies before the call returns | Anything read from a menu at the title; path-like data |
| `server` | Serialized into savegames (`g_game.cpp:1980`); a write from a menu is queued until the next world tic (`c_cvars.cpp:291-293`) | State that must ride in a save (`pda_loadout_hardcore`, `temporal_*`, `parryrange_*`) |
| `user` | `CVAR_USERINFO`; `FindCVar` returns the master copy, `GetCVar(name, player)` the player's; a write over 256 bytes is a fatal `I_Error` | Avoid |

- A non-mod cvar can be written only inside `OnUIEvent`, `OnInputEvent`, `MenuEvent` or `Drawer` (`DMenu::InMenu`, `menu.cpp:286-324`). A write from `Ticker` aborts with `Attempt to change CVAR ... outside of menu code`.
- A write rounds to the cvar's real type (`CVar.GetRealType`).
- Before renaming a cvar, grep `Game_Config/project_brutality.ini` and every archive for the old name, and migrate the key. The engine rewrites that ini on exit; check `Get-Process uzdoom` first and keep a backup.

## Engine facts

ZScript:

- Identifiers are case-insensitive across kinds: a field `entering` redefines `Entering()`.
- `out`, `in` are reserved; `map` is a type, so `map = x;` parses as a declaration.
- A ternary cannot mix `Name` and `String`.
- `LastIndexOf` is broken; use `RightIndexOf`.
- `UIEvent.Key_Tab` is 9; `InputEvent.Key_Tab` is 15.
- A ui method on a play class still has a play `self` and cannot write its plain fields.
- A backslash literal fails to lex: use `String.Format("%c", 92)`.

Menus:

- `GenericMenu.Init` is virtual (`menu.zs:381-386`); see DEVELOPING.md Opener.
- `MOUSE_Click` fires on button down (`menu.zs:230`). `MOUSE_Release` arrives only while `mMouseCapture` is set.
- Any engine menu without its own `OnUIEvent` sets `BackbuttonTime` on mouse move, making the top-left corner a live `MKEY_Back` target (`menu.zs:196-262`). `PDA_Page.Drawer` zeroes `BackbuttonTime`/`BackbuttonAlpha` (`shell/page.txt`, `Drawer`).
- Freeing an engine resource inside a `Drawer` crashes natively with no VM error; act on clicks from `Ticker`.
- `OptionMenuItemCommand` runs only when `OptionMenu(Menu.GetCurrentMenu()).GetItem(mAction)==self` (`optionmenuitems.zs:198`) and only inside menu code (`vmnatives.cpp:1138-1141`); `PDA_CmdRunner` satisfies both.
- The settings tab edits colour cvars directly; the engine colour picker runs only inside its own menu (`colorpickermenu.zs:54-62`).
- A heading row is `!Selectable() && !IsGrayed()`.
- `M_SetMenu` keeps the PDA as parent (`menu.cpp:532`), so Esc from a menu opened by name returns to the device.

Drawing:

- `Color(r,g,b)` has alpha 0 (`base.zs:343`); `SetColorOverlay` ignores alpha-0 colours (`v_2ddrawer.cpp:400-411`).
- `Screen.DrawThickLine` ignores the clip rect (`v_2ddrawer.cpp:1047,1082`).
- `DTA_SrcX/Y/Width/Height` is a real source rect (`v_draw.cpp:1120-1131`); `PDA_NineSlice` depends on it. Verify nine-slice art at two sizes.
- Flat-white antialiased glyphs collapse `CR_` ramps (`font.cpp:1040-1065`).
- Font heights (`GetHeight()`): `PDAFACE` 65, `NewSmallFont` 18, `NewConsoleFont` 16, `BigFont` 16, `ConFont` 8. Generate skin faces at 65.
- A face has real lowercase iff its `a` glyph differs from `A`. `Font.CanPrint` upper-cases its input on any face without MixedCase (`font.cpp:908`).
- `StatusScreen.cwidth` is real pixels; coordinates are 320x200 clean space (`statscreen.zs:959-961`).

Services:

- `ServiceIterator` works from ui scope; `AllServices` is unreachable.
- Arcade roster: `ServiceIterator.Find("CSH_RosterService")` → `GetStringUI("roster")`, a `PDA_Table` with columns `SPRITE;NAME;CLASS;HAZARD;BAND` (`PDA_ArcRoster`, `integrations/arcade/roster.txt`). BESTIARY reads it.
- `ScriptCall` to an unloaded class is a fatal `I_Error` (`p_acs.cpp:5211-5215`); `PDA_CCBridge` checks for `CCards_Functions` by variable before running the ACS.

Saves and autosave:

- Static event handlers are `OF_Transient` (`events.cpp:335-338`) and are not saved. `PDA_SaveStampHandler.stamp` is lost on load; only the `pda_savestamps` ini index persists.
- `ReadSaveStrings` reads the save list once per session (`loadsavemenu.cpp:63`); `SlotFault` catches files changed outside the game.
- A missing class on load is `I_Error` → `D_ErrorCleanup` (`p_saveg.cpp:955`), which wipes the session.
- Use `Autosave()`: it refuses a dead player, multiplayer, demos, `disableautosave>=2` and `autosavecount==0`. Never use `Level.MakeAutoSave()`: it saves a dead player and the engine reloads it on every death.
- A save request during a pending gameaction is dropped silently; the handler retries.
- The engine never autosaves a new game (`g_level.cpp:659`; signature at `:1338`). Detect one by `level.totaltime == 0` in `WorldLoaded`; `WorldLoaded` is skipped for a non-static handler on savegame load (`events.cpp:662`).
- Autosave files are `auto%02d` at `(autosavenum+1)%autosavecount` (`g_game.cpp:2254-2270`). Read `autosavenum` about 12 tics after a save.
- A pickup that enters the inventory is never destroyed, so `WorldThingDestroyed` misses it (a stacked pickup is destroyed via `HoldAndDestroy`, `inventory.zs:1089-1099`). Poll inventory and `level.found_secrets`.
- `ThinkerIterator` sweeps must pass a statnum.

## Loadout

| File | Role |
|---|---|
| `screens/tabloadout.txt` | LOADOUT tab |
| `shell/loadoutsets.txt` | `PDA_LoadoutSets`: parses and edits `pda_loadout_sets` |
| `shell/loadoutroster.txt` | `PDA_LoadoutRoster`: weapons from the player class's slot table plus `PB_UpgradeItem` descendants; `SeedDefaults` |
| `shell/newgamegrants.txt` | `PDA_NewGameGrants`: grant bits, equipping, `ClearIntro` |

- `pda_loadout_sets`: `NAME;STRIP;CLASS,CLASS;HARD;DOOM` records joined by `|`. HARD and DOOM read as 0 when absent; `PDA_LoadoutSets.Parse` drops a record under three fields. `CLASS*2` gives the weapon twice.
- `ActivateAt` writes the set's class list to `pda_loadout` with `,` converted to `;`.
- `pda_newgame_grants` bits: GOD 1, GUNS 2, UPGRADES 4, PACK 32 (`G_*` constants). Bits 8, 16, 64 are reserved; never reuse them.
- `ClearIntro` zeroes `PB_NoEffectInvul`, `CantDoAction`, `DoingHelmetAnim`, `sae_extcam`, `sae_deathcam`, which stay set for the level when PB's intro is skipped.
- `SeedDefaults` runs once, guarded by `pda_loadout_seeded`. `PDA_TabLoadout.OnEnter` calls it before `PDA_LoadoutSets.Open`/`Refresh`, which read what it writes.
- NEW GAME builds an episode's map list by following `NextMap` and `NextSecretMap` from its start map.
- Hardcore destroys weapons the player does not hold, in `WorldThingSpawned` and in a load-time `SweepWeapons`; ammo, armour, health and upgrades stay. `CheckReplacement` only substitutes classes (`info.cpp:621-624`).
- `ClearInventory` skips `+UNDROPPABLE` (PB ammo). `StripExcept` holds the previous node because destroying a weapon also destroys its akimbo sister.

Equip state in `PDA_NewGameGrants`:

| Event | Action |
|---|---|
| `NewGame` (static handlers only, `g_level.cpp:1447`) | Clear `equipped` |
| `WorldLoaded` with `IsSaveGame` | Set `equipped` |
| `PlayerDied` | Set `died` |
| Player spawn (`PlayerRespawned` has no savegame guard, `p_mobj.cpp:5785-5811`) | Equip when `equipped` is clear or `died` is set; then set `equipped`, clear `died` |

## Settings tab

`PDA_TabSettings` (`screens/tabsettings.txt`) walks the Options menu tree from `RootMenu()` to `SearchDepth()` (6) and draws every row itself. `RootLabel()` names the root in the breadcrumb.

| Member | Behaviour |
|---|---|
| `ShapeOf` | Toggle: 2 values, `CVAR_Bool` (`IsBoolPair`), generic labels (ON/OFF, YES/NO, TRUE/FALSE, ENABLED/DISABLED). Segments: up to `SEG_MAX` (4) values that pass `PDA_Chrome.SegmentsFit`. Otherwise a well. A bool pair whose labels do not fit stays a Toggle. |
| `KindOf` | Classifies each row; an empty label is `KIND_BLANK`. `DrawHint` shows one line per kind; a refusal replaces the hint. |
| `IsHeading` | `!Selectable() && !IsGrayed()`. A press on a grayed row shows THAT SETTING IS NOT AVAILABLE RIGHT NOW. |
| `CanHost(act)` | True for a door to an `OptionMenuDescriptor` with items. Other doors draw ENGINE SCREEN and open the engine's screen (3 of 156 on the player stack). |
| `BuildEngineRows` | Fills the reverb selector menus on entry. The MIDI device list and joystick config stay unreachable. |
| `SearchMenu()` | `os_Menu`, the engine search row; the tab drops it and answers search itself. |
| `BeginBind` | Sets `foreign` and `mWaiting` and opens `PDA_KeyGrab`; the key returns through `Answered()`. |
| `BeginNumber` | Slider rows take a typed number, except when `ValueText` returns a word or a ScaleSlider shows its off word. |
| `ReportTree` | With `pda_dev 1`, entering the tab prints a row census by kind and names every door handed to the engine. |

## HUD MAP

`screens/hudmap.txt`. Each element is a box mapped to the real element by its cvars.

- Mapping per axis: `frac = off + offPerSize*size + slope*value`.

| Builder | Sets |
|---|---|
| `.Sized(cvar, base)` | Scales the box with a size cvar |
| `.SizeOffset(xPer, yPer)` | `offPerSize` |
| `.Anchor(ax, ay)` | The mapped point inside the box |
| `.Rung(canvasH)` | Adds a canvas height to the ladder that derives the slope |

- A placement solves the offset and keeps the seed's slope; a second placement fits the slope.
- `pda_hudmap` stores `XCV;xoff;xscl;yoff;yscl;w;h;SEEDID` records joined by `|` (`PDA_HudMap.Save`). `Restore` drops a record whose `SEEDID` differs from the live `SeedId()`, so correcting a seed or changing resolution discards the calibration.

| Seed | Source |
|---|---|
| GLORY HUD | Measured within 2px at 2560x1377 and 1584x861 |
| MINIMAP | `ucm_minimap.zsc` arithmetic |
| PB HUD DEADZONE | Frame with insets on a 320x540 canvas; cluster boxes measured by diffing `screenblocks 11` against `12` at three window sizes |

## Corruption Cards

- CARDS (`integrations/corruptioncards.txt`, order 850) is listed only when the cvar `ccards_log` exists.
- `PermAt(i)`: every deck entry except the last is permanent; the last is permanent when `IsPermanentChoice` is true.
- The cadence row shows `ccards_permaprogression + 1`.
- `PDA_CCBridge` refreshes every 35 tics (`integrations/ccbridge.txt`, `EVERY`).

## Open defects

- The `pda_hudmap` comment in `cvarinfo.txt` lists seven fields; records carry an eighth, the seed id (`PDA_HudMap.Save`).
- `PDA_ArcData` hand-copies the arcade's zones, elements and rank ladder with no diff audit (`integrations/arcade/data.txt`).
- `audit_comments.py ../pda` measures `temporal` from the standalone tree (`tt_classes/temporal.zs`).
- `joshs_arcade_doom/tools/audit_statscreen_bounds.py` fails: `LIST_FRAC` is absent from `screens/tabnewgame.txt`.
- HUD MAP: BULLET TIME, WAR TROPHIES and both weapon-wheel seeds are unmeasured. The control strip half-covers PB's health/armour box.
- Loadout equips only `consoleplayer`; `pda_loadout` has no length cap; ALL WEAPONS overrides a loadout.
- `KEYCONF.txt` has no `addkeysection`; its rows join the previous archive's section (`keysections.cpp:90,124-140`). Arcade's `keyconf.txt` `defaultbind` lines bind nonexistent `csh_map*` aliases; the `pda_map*` aliases have no default keys.
- The `zscript.txt` header comment references `UI.md`, which is at `joshs_arcade_doom/UI.md`. The `integrations/arcade/tabs/skills.txt` header cites `pda/zscript/guide.txt`; `tools/make_range.py` cites `zscript/range/range.zs`. Neither path exists.
- `credits.txt` has no Font Awesome lines for the AUTOSAVE and REPLACE UI rail icons (`pda_tab_autosave*`, `pda_tab_replaceui*`).
- The `screens/savestamp.txt` header comment and the `PDA_SaveStampHandler.WorldLoaded` comment say `stamp` survives a load.
- `tools/make_iwadnames.py` writes to `joshs_arcade_doom/pda_iwadnames.txt` (`OUT`); rerunning it leaves the PDA copy unchanged.
- The `statscreen_single` comment in `mapinfo.txt` cites `g_mapinfo.cpp:2778`; the key is `gi.cpp:477`.

## Live runs

| Script (`E:/tmp`) | Use |
|---|---|
| `hud_shot.ps1` | Opens the device over a map or `-Title`, copies the player ini, redirects `-savedir`, crops the client area, takes `-Seed <cfg>`. Wipes `E:/tmp/hudframes` each run. Forwards only `HUD:` lines; grep `E:/tmp/hud.log` for the rest. |
| `hud_probe/` | Directory mod that `hud_shot.ps1` loads. `pda_probe_want` names the destination to open; `pda_probe_act` is `""` (still), `wheel`, `drag`, `reopen` or `die`. |
| `order_shot.ps1` | Full stack to a real intermission |
| `ld2_run.ps1` | General runner |
| `ld_e2e.ps1`, `ld_shot.ps1`, `ld_full_shot.ps1` | Pass `-skill 3`; remove it before use |

- Capture with PrintWindow; size from `GetWindowRect`, crop the client area.
- Never pass `-skill`: it autostarts and every handler fires twice. Put skill and map in the cfg or use `+map`. Pass cvars through `-exec <cfg>`. Redirect `-stdout`; `+logfile` produces nothing.
- Keyboard injection never reaches the engine. Call `MenuEvent` for `MKEY_*`; set `PDA_Input.curX/curY/wheelNet` every tic; click with `Hover(x,y,true)` then `Activate()` in one `UiTick`. Open a destination with `Menu.SetMenu('CSH_ResultsPage')` plus `PDA_Input.Get().wantTab`.
- Run a control for every measurement; require a control difference under 0.05% of the frame.
- Pass `-nomonsters` on the command line; a cfg cannot set it. Set `use_mouse false`.
- Leave Corruption Cards out of unattended runs. Seed the CARDS tab with `pda_cc_bridge false` plus `pda_cc_deck`/`pda_cc_state` (`E:/tmp/hud_seed_cards.cfg`).
- PROGRESS needs rows for the current `csh_setkey`; seed `csh_score_table` (`E:/tmp/hud_seed.cfg`) with `sv_cheats 1`.
- Isolate PB's HUD by diffing `screenblocks 11` against `12`.
