# PDA developer guide

For authors of other mods who add a destination, a SKILLS page, a skin, a map style or a picker to the PDA, or who draw with its widgets. `README.md` is the reference for the device itself.

`example_service.txt` is a complete Service that contributes a destination, a SKILLS page, a skin and a map style. `zscript.txt` leaves it out of the build. Copy it, rename the class, and change `TAB_LABEL`, `SKIN_NAME`, `STYLE_NAME` and `GUIDE_KEY`.

`Addons/CUSTOM/pda_grimoire` is a full-size module made of Services alone: a theme with its own art, typefaces and sound, two destinations, SKILLS pages and a map style.

## Routes

| Route | Contributes | Dependency |
|---|---|---|
| `Service` answering `pda.*` | a rail destination | none |
| `Service` answering `guide.*` | SKILLS pages | none |
| `Service` answering `skin.*` | a skin the player selects: colours, typefaces, art, sound, navigation | none |
| `Service` answering `map.*` | a map style, and icons or colours for actors on the map | none |
| `Service` answering `pick.*` | the contents of a modal picker | none |
| `Service` answering `sparring.*` | practice modes in the training range picker | none |
| subclass of `PDA_StampSource` | a line in every save's mod stamp | pda.pk3 at compile time |
| subclass of `PDA_StatusScreen` | the end-of-level page | pda.pk3 at compile time |
| subclass of `PDA_SharedTab` | a destination you draw yourself | pda.pk3 at compile time |
| subclass of `PDA_Page`, `PDA_Tabs` | a whole device, a rail | pda.pk3 at compile time |
| widgets (`PDA_Grid`, `PDA_Chrome`, ...) | drawing and navigation | pda.pk3 at compile time |

A mod that subclasses a `PDA_` class or declares a `PDA_` typed field fails to load without pda.pk3. A Service-only mod loads with or without it.

## Load order

| Mod type | Order |
|---|---|
| Service only | any |
| subclasses or types a `PDA_` class | after pda.pk3 |

| Load error | Cause |
|---|---|
| `Class <x> has unknown base class PDA_<y>` | a subclass, with pda.pk3 missing or loaded after your mod |
| `Unable to resolve PDA_<x> as a type.` | a `PDA_` typed field or variable, with pda.pk3 missing or loaded after your mod |
| `Class name PDA_<x> already exists` | your mod ships a copy of a PDA class (`zcc_compile.cpp:882`) |

## Services

`Service` is an engine class (`wadsrc/static/zscript/engine/service.zs`). Subclass it and override:

| Method | Returns |
|---|---|
| `String GetStringUI(String request, String s, int i, double d, Object o, Name n)` | string answers |
| `int GetIntUI(String request, String s, int i, double d, Object o, Name n)` | counts and indices |

Both are `virtual ui`. `request` is the verb, such as `"pda.row"`. The PDA passes a path or key in `s` and a row index in `i`. Return `""` or `0` for any request you do not answer.

- Discovery: the PDA walks every Service with `ServiceIterator.Find("")`. A Service needs no registration. Register an `EventHandler` in your mod with `AddEventHandlers` in MAPINFO GameInfo.
- Scope: answers run in ui scope. A ui override may write a mod cvar and call `EventHandler.SendNetworkEvent`.
- Caching: a field takes its class's scope and `Service` has none, so a Service field is plain data and writable from `GetStringUI` when the mod's root ZSCRIPT lump declares `version "2.4"` or later (`zcc_compile.cpp:1498-1516`). An `#include`d file inherits the root lump's version (`zcc_parser.cpp:323`), so a `version` line anywhere else changes nothing; below 2.4, every field is play. One instance lives for the session, so a field caches across opens.
- Class lookup: resolve an optional class through a `Name` or `String` variable. A Name literal in a `class<T>` cast binds at compile time.

### Separators

Protocols nest separators, outer to inner:

| Separator | Splits |
|---|---|
| `\|` | records |
| `;` | fields of a record |
| `,` | items inside a field |
| `=` | a caption from its value (CHAINS, guide `KEYS`) |
| `/` | paces of one move (CHAINS) |

A nested list must use a different separator from its parent; the parent's split consumes it. `String.Split` appends to its array, so clear the array before each split.

### Diagnostics

Set `pda_dev 1` in the console. Each protocol then prints every rejected answer as

```
PDA  <ServiceClass>  <request> -> "<raw answer>"
```

with the reason, and each discovery pass prints a tally: `destinations (pda.*)`, `skins (skin.*)`, `map styles (map.*)`, `guide entries for <role>`, `picker for <opener>`. `0 of 0` means no Service answered; `0 of N` means answers arrived and were refused.

## Destinations

A Service that answers `pda.tab` gets a rail destination. The PDA draws it; the Service supplies data.

### Verbs

| Call | `s` | `i` | Answer |
|---|---|---|---|
| `GetStringUI("pda.tab")` | | | `"LABEL;ORDER;CONTEXTS;ICON"`; `""` opts out |
| `GetStringUI("pda.layout", path)` | path | | `"LIST"`, `"PANEL"`, anything else is a grid |
| `GetStringUI("pda.head", path)` | path | | one heading line, or `"FIGURE\|SUBLINE"` |
| `GetIntUI("pda.rows", path)` | path | | row count |
| `GetStringUI("pda.row", path, n)` | path | row | `"CLASS;NAME;SUB;CHAINS"` |
| `GetStringUI("pda.card", path, n)` | path | row | `"TITLE\|LINE\|LINE..."` |
| `GetStringUI("pda.art", path, n)` | path | row | `"path\|path..."`, or `""` |
| `GetStringUI("pda.open", path, n)` | path | row | action on Enter; see below |

### pda.tab fields

| Field | Required | Value |
|---|---|---|
| LABEL | yes | rail text |
| ORDER | no | rail position, ascending; default 100 |
| CONTEXTS | no | bitmask; default 7; 0 also means 7 |
| ICON | no | texture path with extension inside your pk3; the page's `IconFor(tab)` wins over it |

An icon in the rail's style: `python tools/make_icons.py NAME CODEPOINT OUTDIR` (Font Awesome 6 Free Solid, codepoint in hex) writes `NAME.png` and the Station skin's `NAME_r.png` into your tree. Credit Font Awesome (CC BY 4.0) in your mod.

| Context | Bit |
|---|---|
| intermission (`PDA_Page.CTX_INTERMISSION`) | 1 |
| in a level (`CTX_LEVEL`) | 2 |
| title screen (`CTX_TITLE`) | 4 |
| all (`CTX_ALL`) | 7 |

Write the number in a Service. Naming `PDA_Page` makes pda.pk3 a compile-time dependency.

Rail orders in use (ties sort by label, then class name):

| Order | Destination |
|---|---|
| 5, 6 | NEW GAME, LOADOUT |
| 10-55 | THIS MAP, PROGRESS, BESTIARY, ARMORY, EQUIPMENT, SKILLS, MAP |
| 57, 58 | RELICS, CHRONICLE (Services, `pda_grimoire`) |
| 71 | SATAN'S RECALL (Service, `satans_recall`) |
| 72 | ENCOUNTERS (Service, `FuckableMonsters`) |
| 74 | COMPENDIUM catalogue (Service; `RECIPES` in `tools/build_catalog.py`) |
| 76 | COMPENDIONIUM catalogue (Service; `RECIPES` in `tools/build_catalog.py`) |
| 800, 850-990 | SETTINGS, CARDS, AUTOSAVE, SAVE, LOAD, REPLACE UI, QUIT |
| 820 | HUD MAP (drawn tab, `hud_arranger`) |

Pick an order that no other mod uses: 56 to 799 for a Service, 56 to 990 for a tab you draw yourself. The rail shows 17 labelled rows (`TAB_H` 62 in a 1080 design height) or 31 with the skin role `railIconsOnly` at full height; with more, every row shrinks to fit (`widgets/tabs.txt`, `Layout`).

### Rows

| Field | Value |
|---|---|
| CLASS | actor class name, animated live in the cell; empty draws the row's first `pda.art` texture |
| NAME | caption |
| SUB | second line |
| CHAINS | optional comma list of state labels, replacing Spawn/See/Missile/Melee |

A CHAINS entry is one of:

| Form | Effect |
|---|---|
| `Label` | plays that state chain |
| `CAPTION=Label` | plays it under a caption |
| `CAPTION=A/B/C` | one move at several durations, shown as a PACE control |
| `CAPTION=!Label` | plays once, then returns to the interrupted chain |

### Layouts

| `pda.layout` | Shape | Use for |
|---|---|---|
| `GRID` (default) | cells above, card below | pictures with short cards |
| `LIST` | one full-width line per row | long lists |
| `PANEL` | subject, facts, shelf; one picture size for every row | a roster of things: creatures, weapons, people |

### pda.open

| Answer | Effect |
|---|---|
| `""` | Enter pages the row's pictures |
| `">SUBPATH"` | navigates to SUBPATH; Esc returns with the cursor kept |
| `"map:LUMP"` | starts that map after a yes/no prompt; refused on screen in a netgame or when no loaded archive has the map |
| `"event:NAME,a,b,c"` | `SendNetworkEvent(NAME, a, b, c)`; delivered only in a level or a title map (`events.cpp:383`) |
| `"tab:CLASS,ARG"` | focuses the first destination of CLASS and calls its `Handoff(ARG)` |

A click on an unselected cell selects it; a click on the selected cell runs `pda.open`.

### Handoff

NEW GAME (`PDA_TabNewGame.Handoff`, `screens/tabnewgame.txt`) takes one argument:

| Argument | Effect |
|---|---|
| `SET=<name>\|PICK=<lump>\|<lump>;<title>\|...` | replaces the map column with that set and picks `PICK` |

The `SET=` form is produced by `tools/build_catalog.py`, whose `TEMPLATE` (`OpenOf`) is generated into each map collection's own pk3. A change to the grammar means editing `TEMPLATE` and rebuilding every producer:

| Producer | Archive | Build |
|---|---|---|
| `Compendium_PDACatalog` (`zscript/compendium.zs`) | `Addons/CUSTOM/Compendium/Compendium-v1a.pk3` | `python tools/build_catalog.py compendium --stage E:/tmp/cat_comp --pack E:/tmp/Compendium-v1a.pk3` |
| `Compendium_PDACatalog` (`zscript/compendium.zs`) | `Addons/MAPLIB/Compendium/Compendium-v1a.pk3` | `python tools/build_catalog.py compendium --archive E:/M.Doom/Addons/MAPLIB/Compendium/Compendium-v1a.pk3 --stage E:/tmp/cat_comp_maplib --pack E:/tmp/maplib/Compendium-v1a.pk3` |
| `Compendionium_PDACatalog` (`zscript/compendionium.zs`) | `Addons/CUSTOM/compendionium/Compendionium_C.pk3` | `python tools/build_catalog.py compendionium --stage E:/tmp/cat_cc --pack E:/tmp/Compendionium_C.pk3` |

Each build needs its own `--stage` and `--pack`: the tool empties a stage it made and refuses any other non-empty directory. `--pack` writes a copy; install it over the archive while no engine holds it. The same build writes the catalogue lump `pdacat/<name>.txt`, which `shell/mapname.txt` (`PDA_MapData.ReadCatalogues`) also reads for mapset titles.

### Paths

`path` is a string your Service defines. `""` is the root. The PDA passes back whatever `">SUBPATH"` you last returned. Answers may read state. The PDA reads `pda.layout` when a path opens, and a row's CLASS on that row's first draw, keeping its animation until the path opens again. It reads `pda.head`, `pda.rows`, `pda.row`, `pda.card` and `pda.art` every frame, so rows may come and go while a path is open, and it keeps cursor and scroll state itself. `pda.open` runs once per activation (`PDA_ModuleTab.Activate`) and may act.

### Sample

```zscript
class MyMod_RelicService : Service
{
	static const String ROWS[] =
	{
		"DoomImp;IMP;throws fireballs",
		"Demon;PINKY;melee only"
	};

	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "pda.tab")    return "RELICS;75;7;graphics/mymod/relics.png";
		if (request == "pda.layout") return "PANEL";
		if (request == "pda.head")   return "" .. ROWS.Size() .. "|RELICS FOUND";
		if (request == "pda.row")    return (i >= 0 && i < ROWS.Size()) ? ROWS[i] : "";
		if (request == "pda.card")   return "RELIC " .. i .. "|Found on MAP01.";
		if (request == "pda.open")   return "event:mymod_relic," .. i;
		return "";
	}

	override int GetIntUI(String request, String s, int i, double d,
						  Object o, Name n)
	{
		return request == "pda.rows" ? ROWS.Size() : 0;
	}
}
```

A live reference: `Addons/CUSTOM/satans_recall/sr_classes/sr_pda.zs` (LIST layout, `pda.open` writes cvars and returns `""`).

### Cache

```zscript
class MyMod_CatalogueService : Service
{
	ui Array<String> rows;

	override int GetIntUI(String request, String s, int i, double d,
						  Object o, Name n)
	{
		if (request != "pda.rows") return 0;
		if (rows.Size() == 0) Fill();
		return rows.Size();
	}

	ui void Fill()
	{
		rows.Clear();
		Wads.ReadLump(Wads.CheckNumForFullName("mymod_catalogue.txt")).Split(rows, "\n");
	}
}
```

## SKILLS pages

The SKILLS destination (`CSH_TabSkills`, order 50, every context) ships no pages; every entry comes from a Service. It rebuilds its list on each visit.

### Verbs

| Call | Answer |
|---|---|
| `GetStringUI("guide.for")` | a role: `"skills"`, or `""` for every host |
| `GetStringUI("guide.entries")` | `"TITLE;KEY\|TITLE;KEY;PARENT\|..."` |
| `GetStringUI("guide.page", KEY)` | the page for KEY, as blocks |

- KEY is your own string and comes back unchanged in `s`.
- Modules sort by the title of their first entry; your entries keep their order.
- PARENT is a KEY from your own entries. Children must follow their parent. A parent that does not resolve leaves the entry at the top level.
- A row with children is a group: activating it opens or closes it and selects the first child. A group may answer `guide.page` with an overview.

### Blocks

A page is `KIND;PAYLOAD` blocks joined by `|`. A payload cannot contain `|` or `;`.

| Block | Payload |
|---|---|
| `HEAD` | heading |
| `TEXT` | paragraph |
| `NOTE` | quieter paragraph |
| `IMAGE` | texture path with extension |
| `VIDEO` | `.ivf` path; loops. `tools/make_clip.py` converts a video file |
| `KEYS` | `LABEL=command,LABEL=command`; draws the player's binds for each console command, or UNBOUND |
| `RULE` | divider; empty payload |

A page with `IMAGE` or `VIDEO` puts short prose over its media. Prose taller than 45% of the pane scrolls on the left instead, with the media on the right. Media stacks in block order. A page without media uses the full width. A child page does not inherit its group's media. Missing media draws the path it looked for. `TEXT` and `NOTE` draw in the skin face when it has lowercase, otherwise in `NewSmallFont`.

Read numbers in prose from your cvars at answer time so the page matches the settings.

### Sample

```zscript
class MyMod_GuideService : Service
{
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "guide.for")
			return "skills";

		if (request == "guide.entries")
			return "MY MOD;mm|DODGE;mm.dodge;mm|BLOCK;mm.block;mm";

		if (request == "guide.page")
		{
			if (s == "mm")
				return "HEAD;MY MOD|TEXT;Two moves. Pick one on the left.";

			if (s == "mm.dodge")
			{
				let cv = CVar.FindCVar('mymod_dodge_tics');
				int tics = cv ? cv.GetInt() : 0;
				return "HEAD;DODGE"
					.. "|TEXT;A dodge lasts " .. tics .. " tics."
					.. "|KEYS;DODGE=+user1"
					.. "|IMAGE;graphics/mymod/dodge.png";
			}

			if (s == "mm.block")
				return "HEAD;BLOCK|TEXT;Hold to block.|RULE;|KEYS;BLOCK=+user2";
		}

		return "";
	}
}
```

## Skins

A skin is a set of named roles on `PDA_Skin`. Every PDA screen, including screens from other mods, draws through the roles.

### Built-in skins

| `pda_palette` | Constructor | `skin.base` |
|---|---|---|
| | `PDA_Skin.Default()` | `""` or `"default"`: the base of the others, which no player chooses |
| 2 | `PDA_Skin.Plain()` | `"plain"` |
| 3 (default) | `PDA_Skin.Station()` | `"station"` |

`PDA_Skin.ByIndex(i)` returns the constructor for index i.

### Resolution order

1. `pda_skin`: a contributed skin chosen by name.
2. Otherwise the page's `MakeSkin()`, which returns `ByIndex(pda_palette)`.
3. `pda_skin_roles` applies on top of either.

### Contributed skins

| Call | Answer |
|---|---|
| `GetStringUI("skin.name")` | display name, 24 characters or fewer; `""` opts out |
| `GetStringUI("skin.for")` | the game it is made for, shown after its name: `"Hexen"` reads `GRIMOIRE (Hexen)`; `""` shows none |
| `GetStringUI("skin.base")` | base skin; an unknown value uses Default |
| `GetStringUI("skin.roles")` | `"role=value\|role=value"` |
| `GetStringUI("skin.map")` | map roles that apply while this skin is in use, as `map.roles` ([Map styles](#map-styles)) |

Unset roles keep the base skin's value. Later roles win. The player selects the skin at REPLACE UI, at Settings, The PDA, Theme, or with `pda_skin "NAME"`; `pda_skin ""` returns to the page's own.

```zscript
class MyMod_SkinService : Service
{
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "skin.name")  return "MY MOD RED";
		if (request == "skin.base")  return "station";
		if (request == "skin.roles") return "accent=ff4040|rule=802020|dim=0.9";
		return "";
	}
}
```

Tune live, then paste the same string into `skin.roles`:

```
set pda_skin_roles "accent=ff4040|rule=802020|dim=0.9"
```

`pda_skin_roles` applies at once and overrides every other skin (`shell/page.txt`, `Ticker`; `shell/skinservice.txt`, `Resolve`).

### Value formats

| Type | Format |
|---|---|
| Color | `RRGGBB` (opaque) or `AARRGGBB` hex, `#` prefix optional |
| double | decimal, `0.72` |
| int | whole number |
| bool | `1`, `0`, `true`, `false`, `yes`, `no`, any case |
| String | as written |

`inkHover` and `headerInk` read the packed alpha as a tint amount; `AARRGGBB` with alpha `00` applies no tint. In ZScript, `Color(r, g, b)` has alpha 0, so write these two with four arguments (`shell/skin.txt`, `inkHover`).

### Roles

| Group | Roles |
|---|---|
| ground and panels | `ground`, `chassis`, `glass`, `glassEdge`, `well`, `dim` |
| structure | `rule`, `divider`, `scan`, `scanAlpha`, `ruleWeight` |
| selection | `accent`, `accentDim`, `select`, `hover`, `cursor` |
| ink | `ink`, `inkDim`, `inkHover`, `absent` |
| transitions | `glow`, `seek`, `flash`, `flare` |
| graticule | `grid`, `gridAlpha`, `gridDiv`, `gridMajor`, `gridSquare`, `regMarks` |
| wash | `wash`, `washAlpha`, `washFromTop` |
| header | `header` (0 removes the bar), `headerInk`, `headerSplit`, `markInk`, `deviceName` |
| status legend | `statusText`, `statusInk`, `statusLive`, `statusLiveInk` (live shows in a level) |
| panel shape | `panelFill` (0 = outline), `panelScan` (used when `panelFill` is 0), `cornerCut`, `edgeGround` |
| frame | `frameRules` (0 removes the side rules, corner brackets and the rules around the content) |
| navigation | `nav` (`rail`, `wheel`, or `list`: a name to a line, like a game's menu), `navEdge` (`left`, `right`, `top` or `bottom`; the wheel and the list take a side), `wheelShows` (the most destinations on the wheel at once; 0 is all), `railIconsOnly`, `iconSuffix` |
| type | `face`, `headFace`: FONTDEFS names ([Typeface](#typeface)); `textScale`, the size of all text, and `wheelText`, the navigation's names over that (0.75 to 2); `whiteText`, `grayText`, `dimText`, `goldText`, TEXTCOLO names for the white, grey, dark grey and gold that text is written in; `restText`, one for the navigation's names but the open one, in `headFace`; `typeOn`, headings type themselves out; `textPixel`, font units to one pixel of a face drawn in pixels; `smallCaps`, headings and the navigation as "New Game", for a `headFace` that is hard to read in capitals; `ringScale` |
| sound | `cue`: the SNDINFO name played on a destination change |
| wireframe | `wireAlpha` (0 is off), `wire`: the explored map, turning behind the page |
| bar | `barStats`: the player's face, health and armor on `barArt`, under a list |
| decode | `decode`: between destinations, figures clear off the page in `seek`, and its text turns from figures into letters |
| emblem | `emblemAlpha`, `emblemFrac`, `emblemBiasX`, `emblemSpin` (degrees a second) |

`nav` is the skin's preference. The player's Settings, The PDA, Navigation overrides it. Wheel art is drawn for the left edge and mirrored for the right. With `wheelShows`, the mouse wheel turns the wheel while the pointer is on it.

### Art roles

An art role takes a full image path inside your pk3. An image that does not resolve is reported under `pda_dev 1` and leaves the role empty.

| Role | Draws |
|---|---|
| `groundArt` | the whole screen, cropped to its shape |
| `cornerArt` | the top-left corner, mirrored into the other three: of the screen with the wheel, of the page with a rail |
| `emblem` | a mark washed under the page. It resets `emblemAlpha`, `emblemFrac` and `emblemBiasX`, so set those after it |
| `panelArt`, `plateArt` | nine-slice for each panel's border and the header plate, as `path,left,top,right,bottom` with insets in image pixels |
| `footArt` | repeated along the rule above the footer |
| `lifeArt` | rides `footArt` at the player's health; hidden outside a run |
| `bleedArt` | between destinations: a sheet that runs down the screen and off it. As wide as the screen and 2.6 times its height, opaque from 22% to 74% of the way down |
| `leafArt` | between destinations: the underside of a page that lifts and turns over, its free edge on the left and its fold on the right. `groundArt` is the page's face. `bleedArt`, `meltArt`, `rotArt` and `shatterArt` win over it |
| `meltArt` | between destinations: a sheet as large as the screen, whose columns slide off it as Doom's screen does. `bleedArt` wins over it, and `decode` over them all |
| `shatterArt` | between destinations: a window as large as the screen that lights, cracks from one point, `seek` showing in the cracks, and falls in pieces. `bleedArt`, `meltArt` and `rotArt` win over it |
| `rotArt`, `rotArt2` | between destinations: a plate as large as the screen that is eaten through in patches, and what shows under it before that goes too. `bleedArt` and `meltArt` win over it |
| `barArt` | repeated along the foot of the screen, behind the hints and the button: 124 pixels tall |
| `gaugeArt`, `gaugeArt2` | with `barStats`: health and armor as gauges, filled from the left, in place of percentages |
| `faceArt` | the frame of the face beside the gauges |
| `buttonArt`, `buttonOnArt` | nine-slice for a button, and for one that is chosen |
| `rowArt` | nine-slice under the open name of a list |
| `cursorArt`, `cursorArt2` | beside that name; it blinks between the two |

Except for `groundArt`, `emblem`, `bleedArt`, `leafArt`, `meltArt`, `shatterArt`, `rotArt`, the gauges, `faceArt`, the cursors and the nine-slices, an image pixel is a design unit.

| Wheel role | Draws |
|---|---|
| `wheelArt` | the wheel's still part: left edge at the screen's, centred vertically |
| `wheelHubArt`, `wheelRimArt` | parts that turn with the open destination, centred on the wheel |
| `seatArt`, `seatOnArt` | under each icon, and under the open destination's |
| `pointerArt` | at the open destination, centred 214 units from the wheel's centre |

The wheel's centre is 170 units left of the screen, its names run from 262 to 486 units out, its icons sit at 532 and its rim at 580 (`pda_classes/widgets/wheel.txt`). A skin with no wheel art gets the PDA's own, in `well`, `rule`, `select` and `accent`.

Rail and wheel icons take `iconSuffix`: the PDA tries `<stem><suffix><ext>` first, then the declared icon. To redraw the PDA's icons, ship yours at its paths, such as `graphics/pdaicon/pda_tab_map_g.png` for `iconSuffix=_g`.

```zscript
class MyMod_ArtSkin : Service
{
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "skin.name")  return "MY MOD STONE";
		if (request == "skin.base")  return "plain";
		if (request == "skin.roles")
			return "nav=wheel|face=MYFACE|headFace=MYTITLES"
				.. "|groundArt=graphics/mymod/ground.png"
				.. "|panelArt=graphics/mymod/panel9.png,28,28,28,28";
		return "";
	}
}
```

### Nine-slice art

`PDA_NineSlice` draws corners at fixed size, stretches edges along one axis and the centre along both.

- An edge cell must be constant along the axis it stretches; put detail in the corners.
- Leave 1-3 px between each inset and the art's geometry; filtering bleeds across the seam.
- Bake opacity into the PNG. A transparent centre is supported.
- For a bar with a diagonal end, set top and bottom insets to half the height each.
- Verify by drawing the same art at two sizes and measuring a corner.
- Keep art outside six units of a panel's edge; text starts there.
- `tools/make_ui_slices.py` prints `SetPanelArt`/`SetPlateArt` calls with matching insets.

### Typeface

The page draws with `skin.face` when set, otherwise `PDAFACE` (65 units tall), falling back to `BigFont`. Text drawn through `page.PText` is scaled by `PageFont height / face height`, so any height works; include in it the space to leave between two lines, since prose sets one line against the next. `headFace` draws headings and the wheel's names, at `face`'s scale: `PText` at `PDA_Page.HEAD_SCL` or larger, `PText` with `head` true, and the SKILLS `HEAD` block. Measure those with the same `head` argument of `PWidth`, `PHeight` and `PShrink`. A taller `headFace` makes larger headings. White and grey headings keep its glyphs' own colours. It needs `face` set. With `textPixel`, sizes round so that each pixel of the letters covers whole screen pixels, and an outline is one of those pixels (`PDA_Text.Snap`); draw both faces at one pixel size. Destination names are capitals, so map A-Z to readable forms. A PNG font with flat white glyphs needs `MinLuminosity 0` and `MaxLuminosity 255` in FONTDEFS; without them `CR_` colours render dark (`fontdefs.txt`, `UACTEXT`).

## Map styles

A map style sets how the MAP tab and the automap overlay draw. The player picks one with the STYLE button, M on the MAP tab, or the Map: Style key.

### Contributed styles

| Call | Answer |
|---|---|
| `GetStringUI("map.name")` | display name, 24 characters or fewer, unique; `""` opts out |
| `GetStringUI("map.base")` | `"lights"`, `"diorama"` or `"classic"`; any other value is Lights |
| `GetStringUI("map.roles")` | `"role=value\|role=value"`; an unset role keeps the base's value |

```zscript
class MyMod_MapService : Service
{
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "map.name")  return "NIGHT VISION";
		if (request == "map.base")  return "lights";
		if (request == "map.roles") return "wall=2f7f4f|awake=f0ff60|asleep=2fbf5f|you=90ffb0";
		return "";
	}
}
```

Select it from the console with `pda_map_style 3` and `pda_map_theme "NIGHT VISION"`. Tune live, then paste the same string into `map.roles`:

```
set pda_map_roles "awake=f0ff60|glow=1.2"
```

Roles apply in this order: the skin's `skin.map`, the style's `map.roles`, then `pda_map_roles`.

### Map roles

Colours are `RRGGBB`. A number outside its range takes the nearest limit.

| Role | Value | Sets |
|---|---|---|
| `wall`, `edge` | colour | walls and inner edges; unset, the skin's `rule` and `inkDim` |
| `secret`, `missed` | colour | found and missed secrets |
| `key` | colour | a key or lock that LOCKDEFS gives no colour |
| `awake`, `asleep` | colour | monsters; Classic draws both in `asleep` |
| `friend` | colour | friendly monsters; unset, the skin's `accent` |
| `item` | colour | items |
| `you` | colour | the player, their light and view cone |
| `cone` | 0 to 0.95 | view cone opacity at the player; 0 hides it. Lights and Diorama |
| `coneReach` | 0 to 2048 map units | view cone length |
| `dark` | 0 to 1 | opacity of an unlit wall over a lit one. Lights |
| `lampReach` | 0 to 2048 map units | the player's light on walls. Lights |
| `awakeReach`, `asleepReach` | 0 to 512 map units | a monster's light on walls. Lights |
| `keyReach` | 0 to 2048 map units | a key's light on walls. Lights |
| `pulse` | 0 to 1 | depth of an awake monster's pulse. Lights |
| `glow` | 0.25 to 4 | glow size over the standard. Lights |
| `glowArt`, `baseArt` | image path | the glow (Lights) and the round base (Diorama): white, square, shaped by alpha |

### Actor marks

A Service can change how an actor class shows, in every style.

| Call | Answer |
|---|---|
| `GetIntUI("map.marks")` | 1 to be asked for marks |
| `GetStringUI("map.mark", className)` | `"field=value\|field=value"`, or `""` for no change |

| Field | Value |
|---|---|
| `name` | 24 characters or fewer, in the map's legend; `art` needs one |
| `color` | `RRGGBB`: its mark, and its light in Lights |
| `art` | image path: an icon in place of its figure or marker, and over its glow in Lights |
| `hide` | `1` leaves it off the map |

The map shows monsters, items and keys; a mark adds no other actor. It asks once for each class, the chosen style's Service first, and takes the first answer. The legend lists up to 4 names; give one name to several classes to share an entry.

## Picker

`PDA_Picker` is a modal choose-one grid with an optional mode strip and a preview pane. Your mod owns the opener menu and the data; the PDA draws the screen.

### Verbs

The picker routes to the one Service whose `pick.for` equals the opener's class name.

| Call | Arguments | Answer |
|---|---|---|
| `GetStringUI("pick.for")` | | opener class name; `""` opts out |
| `GetStringUI("pick.head")` | | `"TITLE;SUBTITLE"` |
| `GetStringUI("pick.skin")` | | `""` for the device's skin, or `"station"`, `"plain"` |
| `GetStringUI("pick.rows")` | | `"REC\|REC\|..."`, the whole table |
| `GetIntUI("pick.start")` | | initially selected row |
| `GetStringUI("pick.modes")` | | `"LABEL;SUB\|..."`, up to 8 modes, or `""` for no strip |
| `GetIntUI("pick.mode")` | | initially selected mode |
| `GetStringUI("pick.pane")` | `i` = mode | `.ivf` clip or texture path |
| `GetStringUI("pick.choose")` | `i` = row, `d` = mode | commit; `""` keeps the picker open, anything else closes it |

`REC` is `"CLASS;CHAINS;NAME;ART;CARD,CARD,..."`. CLASS animates in the cell; ART is a texture path for a row without a class; the first CARD line is the title. Card lines wrap to the panel, and the first 7 wrapped lines show. A record may carry extra trailing fields; the picker ignores them.

Every row and mode index the picker sends (`pick.pane`, `pick.choose`) and every one it reads (`pick.start`, `pick.mode`) is the record's position in your own `pick.rows` or `pick.modes` answer. A record without a NAME (rows) or LABEL (modes) is refused and reported, and it keeps its number, so the indices after it still match your table.

### Opener

Ship a `ListMenu` as the MENUDEF target. It looks up `PDA_Picker` by name and hands over in its first `Ticker`.

- Hold the class as `class<GenericMenu>`. `Menu.Init` is not virtual (`menu.zs:156`); a Menu-typed `new` runs the base `Init` and the picker aborts on its first frame.
- The opener is activated after `Init` returns, so the handover runs in `Ticker`.
- Without pda.pk3 the lookup is null and your opener runs its own fallback.

```
ListMenu "MyModPicker"
{
	Class "MyMod_Picker"
}
```

```zscript
class MyMod_Picker : ListMenu
{
	private class<GenericMenu> picker;
	private bool handed;
	private bool returned;

	override void Init(Menu parent, ListMenuDescriptor desc)
	{
		Super.Init(parent, desc);
		Name want = 'PDA_Picker';
		picker = (class<GenericMenu>)(want);
	}

	override void OnReturn()
	{
		if (picker) returned = true;
	}

	override void Ticker()
	{
		Super.Ticker();

		if (returned) { returned = false; Close(); return; }
		if (!picker || handed) return;

		handed = true;
		let m = GenericMenu(new(picker));
		if (m) { m.Init(self); m.ActivateMenu(); }
		else Close();
	}
}

class MyMod_PickerService : Service
{
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "pick.for")   return "MyMod_Picker";
		if (request == "pick.head")  return "PARTNER;WHO TO FIGHT";
		if (request == "pick.rows")  return "DoomImp;;IMP;;IMP,Throws fireballs.|Demon;;PINKY;;PINKY,Melee only.";
		if (request == "pick.choose")
		{
			let cv = CVar.FindCVar('mymod_partner');
			if (cv) cv.SetInt(i);
			return "ok";
		}
		return "";
	}
}
```

Open it with `openmenu MyModPicker`. A live reference: `pda_classes/range/rangepicker.zs` and `rangeservice.zs`.

### Sparring modes

The training range picker collects practice modes from every Service (`range/rangeservice.zs`, `SparringModes`).

| Call | Answer |
|---|---|
| `GetStringUI("sparring.for")` | `"ParryRange"`, or `""` for any range |
| `GetStringUI("sparring.modes")` | `"LABEL;SUB;CLIP;TOKEN\|LABEL;SUB;CLIP;TOKEN"` |

| Field | Value |
|---|---|
| LABEL, SUB | tab name and the line under it |
| CLIP | `.ivf` or texture path for the preview pane |
| TOKEN | `parry` (partner fires from the line) or `cancel` (partner attacks in reach); any other value drops the record, and `cancel` is dropped without Arcade Doom |

With no valid record the picker shows no mode tabs and no preview pane.

## Drawn destinations

Subclass `PDA_SharedTab`. Declaring the class is enough; the page instantiates every candidate when it opens.

The device the player opens is `CSH_ResultsPage`. Its discovery keeps subclasses of its own tab base and of `PDA_SharedTab`; a direct `PDA_Tab` subclass compiles and never appears (`shell/page.txt`, `Discover`).

### Identity

| Virtual | Default | Purpose |
|---|---|---|
| `String Label()` | `""` | rail text; `""` keeps it off the rail |
| `String Icon()` | `""` | rail icon, full path with extension |
| `int Order()` | 100 | rail position; ties sort by label, then class name |
| `int Contexts()` | `CTX_ALL` | where it is offered |
| `bool Listed()` | true | false removes it; checked when the page opens |
| `String HeaderText()` | `""` | non-empty replaces the title bar line while open |
| `bool IsAction()` | false | true: a rail click runs `Activate()` without focusing |
| `bool LandsWhenDead()` | false | true: the device opens here while the player is dead |
| `bool IsTitleExit()` | false | true: at the title the footer names this tab and focuses it |
| `PDA_Skin Sk()` | page skin | palette for this tab |
| `bool Bare()` | false | true hides the ground, rail, header and footer and gives the tab the whole screen |

Do not make a destination class abstract; discovery instantiates every candidate.

### Lifecycle and drawing

| Virtual | Called |
|---|---|
| `OnAttach()` | once, when the page adopts the tab; build widgets here |
| `OnEnter()` / `OnLeave()` | on focus change |
| `Tick()` | every tic for every tab, focused or not, including while the game is paused |
| `Draw(Font f, double left, double right, double top, double u)` | every frame |
| `Handoff(String arg)` | from `pda.open` `"tab:CLASS,ARG"` |

- The device is a menu, so the game is paused while it is open. Animate from `page.pageTic`, which counts page tics and advances while paused.
- The page calls `OnLeave()` on every tab when it closes.
- Take video frames from `PDA_ClipShelf`: call `Show(path)` each frame for the current one. The clip loops, and restarts once it has been off screen for a second.
- A clip with a same-named `.ogg`, `.flac`, `.mp3`, `.opus` or `.wav` beside it gets that file as a soundtrack, which stops the game music (`movieplayer.cpp:531-535`, `:915-917`). The shelf refuses such a clip; `Fault(path)` gives the text the guide and picker show in its place.

### Input

Input arrives as per-frame deltas.

| Virtual | Input |
|---|---|
| `Nav(int dx, int dy)` | arrows, d-pad |
| `Wheel(int step)` | mouse wheel |
| `Hover(double mx, double my, bool moved)` | pointer position |
| `Drag(double dx, double dy)` | drag delta; read position from `Hover` |
| `Press(bool down)` | button state each frame; default forwards to `NavGrid()` |
| `Activate()` | Enter, click; fires on button down |
| `Remove()` | Del |
| `Toggled()` | secondary action: Shift+Enter, or pad Y |
| `bool Back()` | Esc; true consumes it |
| `bool TypedChar(int ch)`, `bool TypedKey(int key)` | typed input; true consumes it |
| `bool HeldKey(int key, bool down)` | a keyboard key going down, repeating or coming up; true consumes it |
| `TextEntered(String s)`, `TextAborted()` | result of `page.OpenEntry` |
| `Confirmed()` | yes from `page.Confirm` |
| `bool Answered(int mkey, bool fromcontroller)` | `MKEY_Input` or `MKEY_Abort` from a key-capture menu the tab opened; true consumes it |
| `PDA_Grid NavGrid()` | the grid `Press` drives; default the `grid` field |

Enter and a click both call `Activate()`, and hover state stays live under a resting pointer. Choose what to act on by input source:

| Call | Returns |
|---|---|
| `ActTarget(hovered, cursor)` | `hovered` for a click, `cursor` for Enter; do nothing on -1, a click on nothing |
| `ByPointer()` | true inside a click's `Activate()`; test it before acting on a control only the pointer reaches |

In `Hover`, move a cursor only when `moved` is true, so a resting pointer leaves the arrow keys free.

Run a console command with `page.DeferCommand(cmd)`; the page runs it where the engine allows one. The last call before that wins.

Ask text and yes/no questions through `page.OpenEntry(seed)` and `page.Confirm(question)`; both draw inside the device. An entry holds `PDA_Page.ENTRY_MAX` characters; pass a second argument for another limit, `PDA_Page.ENTRY_FREE` for none. An entry is modal; Esc, a click or a destination change aborts it with `TextAborted()`.

### Sizes

`u = min(H / 1080, W / 1920)`: the design canvas is 1920x1080. Write every size as `n * u`, pads included. Size text with `PDA_Text.Scale(f, designPx, u)` and draw it with `PDA_Text.Draw`. `Scale` never returns less than the `PDA_Text.MIN_TEXT_PX` screen-pixel floor, so measure the layout with the scale it returns. Derive a smaller or multiplied scale with `PDA_Text.Resize(f, scl, k)`, which keeps the floor; a room that holds text grows with the floored text.

`page.PText` takes a raw scale tuned to the 65-unit face and applies the face factor and the floor itself; do not pass it a `PDA_Text.Scale` result. Measure PText text with `page.PWidth(f, s, scl)` and `page.PHeight(f, scl)`, and hand `page.PScale(f, scl)` to anything that draws or fits with `PDA_Text` (`Fit`, `Segments`, `ValueWell`, `BreakLines` widths).

### Art paths

Reference art by full path with extension, such as `"Graphics/mymod/relics.png"`. A bare name is truncated to the 8-character lump name and can resolve to another mod's lump.

### Sample

```zscript
class MyMod_TabRelics : PDA_SharedTab
{
	static const String NAMES[] = { "SKULL KEY", "SOUL SPHERE", "BERSERK" };

	override String Label()    { return "RELICS"; }
	override String Icon()     { return "Graphics/mymod/relics.png"; }
	override int    Order()    { return 120; }
	override int    Contexts() { return PDA_Page.CTX_LEVEL | PDA_Page.CTX_INTERMISSION; }

	override void OnAttach()
	{
		grid = PDA_Grid.CreateList(48);
	}

	override void Nav(int dx, int dy)
	{
		if (grid) grid.MoveCursor(dx, dy);
	}

	override void Hover(double mx, double my, bool moved)
	{
		if (grid) grid.hover = grid.CellAt(mx, my);
	}

	override void Activate()
	{
		if (!grid) return;

		int i = ActTarget(grid.hover, grid.cursor);
		if (i >= 0) grid.cursor = i;
	}

	override void Draw(Font f, double left, double right, double top, double u)
	{
		if (!page || !grid) return;

		double floorY = Screen.GetHeight() - 130 * u;
		grid.Layout(left, right, top, floorY, u, NAMES.Size());

		double scl = PDA_Text.Scale(f, 26, u);

		for (int i = grid.FirstVisible(); i < grid.LastVisible(); i++)
		{
			int col = (i == grid.cursor) ? Font.CR_GOLD : Font.CR_GRAY;
			PDA_Text.Draw(f, NAMES[i], grid.CellLeft(i) + 12 * u,
						  grid.CellTop(i), col, scl, false, 1.0);
		}
	}
}
```

Worked destinations: `pda_classes/integrations/arcade/tabs/` (THIS MAP, PROGRESS, BESTIARY, ARMORY, EQUIPMENT, SKILLS, QUIT) and `pda_classes/screens/`. Of these, THIS MAP and PROGRESS are listed only with Arcade Doom.

### Stable members

A drawn destination can rely on these. Changing one is a breaking change.

| Class | Members |
|---|---|
| `PDA_SharedTab` | every virtual in Identity, Lifecycle and drawing, and Input; `page`, `ActTarget`, `ByPointer` |
| `PDA_Page` | `CTX_*`, `PAGE_TRAVEL` (a `Nav` dy this large is PgUp or PgDn), `TITLE_SCL`; `skin`, `cx`, `PText`, `PScale`, `PWidth`, `PHeight` |
| `PDA_Skin` | `accent`, `glass`, `glassEdge`, `hover`, `ink`, `select`, `well` |
| `PDA_Chrome` | `RuleT`, `Edges`, `Panel`, `Plate` |
| `PDA_Input` | `Get()`, `live`, `curX`, `curY`: the pointer in screen pixels, valid while `live` |
| `PDA_Declared` | `Has(cvar)`, `Find(cvar)`: whether a loaded mod declares a numeric or colour cvar |
| `PDA_Report` | `On()`, `Note(text)`: a console line under `pda_dev 1` |
| `PDA_TitleQuiet` | `ShowAll()`: shows the HUDs the PDA hides on the title map, until the title map ends |

Reference: `hud_arranger`, a drawn destination in its own archive.

### Page hooks

A mod with its own `PDA_Page` subclass can override:

| Virtual | Purpose |
|---|---|
| `class<PDA_Tab> TabBase()` | which subclasses count as this page's destinations |
| `bool Accepts(PDA_Tab t)` | veto any destination, Service destinations included |
| `PDA_Skin MakeSkin()` | default skin, under a contributed one |
| `String IconFor(PDA_Tab t)` | rail icon for any tab; non-empty wins over the tab's `Icon()` and `pda.tab` ICON |
| `PDA_Layout MakeLayout()` | region placement |
| `bool Chrome()` / `bool Animate()` | frame and count-up; default `pda_chrome_on` / `pda_reveal` |
| `bool Reveals()` | whether the page counts up on open; default true at an intermission |
| `double RevealSpeed()` | count-up speed; default `pda_reveal_speed` |
| `int ResolveContext()` | the context, resolved once into the `context` field |
| `PDA_Tabs MakeRail()` | a `PDA_Tabs` subclass as the rail |
| `String HeaderText()` | title bar line |
| `String FooterLabel()` / `bool FooterAct()` | bottom-corner button; `""` draws none; false from `FooterAct` leaves the device |

## Save notes

`pda_save_notes` is a public cvar. To annotate a save in the LOAD list, append a `KEY>NOTE` claim to it, after a `|` when the cvar is not empty.

- KEY is the save's file name without directory, such as `auto01.zds`. A note cannot contain `|` or `>`.
- Append the claim as you request the save, or within a second of its write. The PDA binds it to that write and drops a claim no save answers within 3 seconds of play without a menu (`screens/savestamp.txt`, `CLAIM_SLACK` and `CLAIM_TICS`).
- The note goes when its file is overwritten or deleted.

## Save stamps

The LOAD list marks a save made with a different set of mods. On UZDoom 5 it compares the list of loaded files and any contributed lines; elsewhere, contributed lines alone. Contribute a line to that stamp by declaring a class; the PDA instantiates every subclass.

```zscript
class MyMod_StampSource : PDA_StampSource
{
	override String Stamp() const { return "MYMOD2"; }
}
```

- `Stamp()` is `clearscope`.
- `Stamp()` is compared verbatim. Return only facts about what is loaded; a value that changes in play, such as score, time or map, mismatches every save.
- To tag another mod, test `Wads.CheckNumForFullName` for a lump only that mod ships, on a path under its own directory. A root lump two mods carry tags the wrong one. `integrations/arcade/stamp.txt` is a live reference.

## End-of-level page

Subclass `PDA_StatusScreen` (a `DoomStatusScreen`) and name the subclass in MAPINFO `GameInfo { statscreen_single = "MyMod_StatusScreen" }`. The last archive that sets the key wins.

| Virtual | Default | Purpose |
|---|---|---|
| `Name PageClassName()` | `'None'` | the page to open; must be a `GenericMenu` subclass |
| `int PageMode()` | 0 | 0 off, 1 instead of the tally, 2 after it, 3 before it |
| `bool Animate()` | true | false draws the settled state at once |
| `bool HasContent()` | true | false behaves as the stock screen |
| `Sound PageCue()` | `"intermission/paststats"` | sound played when the page closes |

Live reference: `integrations/arcade/statscreen.txt` (`CSH_StatusScreen`).

## Cvars a mod can read

The PDA publishes these; all are `nosave noarchive`.

| Cvar | Value |
|---|---|
| `pda_map_pack` | the mapset's name |
| `pda_map_title` | the map's own name, or `""` |

## Widgets

All widgets are ui scope and take the skin or font as an argument. They require pda.pk3 at compile time.

### Text

| Call | Purpose |
|---|---|
| `PDA_Text.Scale(Font f, double px, double u)` | scale that draws f at px design units tall |
| `PDA_Text.Resize(Font f, double scl, double k)` | `scl * k`, never below the `MIN_TEXT_PX` floor; for shrink-to-fit and other derived scales |
| `PDA_Text.Fit(f, s, room, scl)` | `s` truncated with ".." to fit `room` pixels at `scl` |
| `page.PText(f, s, x, y, col, scl, center, alpha, tint = 0, head = false)` | outlined text at a raw scale tuned to the 65-unit face; `head` draws it as a heading |
| `page.PScale(f, scl)` | the draw scale PText uses for raw scale `scl` (face factor, floor) |
| `page.PWidth(f, s, scl, head = false)`, `page.PHeight(f, scl, head = false)` | width and line height as PText draws them |
| `page.PShrink(f, s, scl, room, head = false)` | `scl`, reduced until PText draws `s` inside `room` pixels or reaches the floor |
| `PDA_Text.Draw(f, s, x, y, int col, scl, bool center, alpha, Color tint = 0, double ringScl = 1.0)` | outlined text; `ringScl` 0 removes the outline |
| `PDA_Text.Para(f, s, x, y, w, int col, scl, alpha, u)` | `s` wrapped to `w` pixels; returns the next paragraph's y |
| `PDA_Text.Ring(scl, glyphH = 0)` | outline width: `max(2, 2.5 / scl)`, capped at 10% of glyph height |
| `PDA_Page.ReadFace(Font f)` | f if it has lowercase, else `NewSmallFont` |

```zscript
double scl = PDA_Text.Scale(f, 19.5, u);
PDA_Text.Draw(f, "SOME TEXT", x, y, Font.CR_WHITE, scl, true, 1.0);
```

### Navigation

| Class | Methods | Purpose |
|---|---|---|
| `PDA_Grid` | `Create(cellW, cellH, barW, colsMax, stretch)`, `CreateList(rowH)`, `Layout(lx, rx, top, floorY, u, count)`, `FirstVisible()`, `LastVisible()` (exclusive), `CellLeft(i)`, `CellTop(i)`, `CellAt(mx, my)`, `MoveCursor(dx, dy)`, `ScrollView(step)`, `FollowCursor()`; fields `cursor`, `hover` | cell grid or one-column list |
| `PDA_Pager` | `Create(wrap)`, `SetCount(n)`, `Go(i)`, `Move(d)`, `Home()`, `Layout(cx, top, u)`, `PageAt(mx, my)`, `Draw(f, sk, alpha)` | one item at a time with pips |
| `PDA_Strip` | `Create()`, `Push(icon, label)`, `Go(i)`, `Move(d)`, `Layout(cx, top, u, maxW)`, `CellAt(mx, my)`, `Draw(f, sk, alpha, labelScl)`; fields `cursor`, `hover` (set it from `CellAt`) | a small row of icon choices |
| `PDA_Scroll` | `Create()`, `Begin(x, y, w, h)`, `End(bodyHeight)`, `WheelRows(notches, rowPx)` (a body without uniform rows passes `WHEEL_ROW * u`), `Reveal(y0, y1)`, `RevealScreen(sy0, sy1)`, `Inside(mx, my)`, `Draw(f, sk, u, alpha)` | clipped scrolling region |
| `PDA_Tabs` | `Push(label, icon)`, `Layout(lx, top, u, sk)`, `TabAt(mx, my)`, `Draw(f, sk, alpha)` | the rail |
| `PDA_Board` | `Rows()`, `Total()`, `Sync()`, `Layout(...)`, `Hover(mx, my)`, `Draw(f, sk, alpha)` | base class for a scrolling ranked board |

`Layout` runs every frame; it clamps `cursor` and keeps it visible. `MoveCursor` has no effect before the first `Layout`.

```zscript
grid = PDA_Grid.CreateList(rowH);
grid.Layout(left, right, top, floorY, u, count);

for (int i = grid.FirstVisible(); i < grid.LastVisible(); i++)
{
	double cx = grid.CellLeft(i), cy = grid.CellTop(i);
}
```

```zscript
scroll = PDA_Scroll.Create();
double y = scroll.Begin(x, top, w, h);
scroll.End(contentHeight);
scroll.Draw(f, sk, u);
if (scroll.Inside(mx, my)) { }
```

`Begin` returns the y of the body's top and pushes a clip; `End` records the body height and restores the clip. The clip affects drawing only, so test pointer hits with `Inside`. A `PDA_Grid` inside a `PDA_Scroll` must draw every row; the host keeps the cursor visible with `RevealScreen`.

### Chrome and controls

| Call | Purpose |
|---|---|
| `PDA_Chrome.Panel(x, y, w, h, u, sk, alpha = 1)` | sunken content panel |
| `PDA_Chrome.Meter(x, y, w, h, sk, frac, Color fill, alpha = 1)` | fill bar |
| `PDA_Chrome.Header(f, x, y, w, u, context, sk, alpha = 1, textScl = 0, live = false)` | header bar; `live` selects the live status legend; returns its height |
| `PDA_Chrome.Plate(f, sk, label, x, y, w, h, u, hot, scl, alpha = 1)` | button plate; `scl` is the draw scale, from `PDA_Text.Scale` |
| `PDA_Chrome.Toggle(x, y, w, h, sk, on, grey, alpha = 1)` | on/off switch |
| `PDA_Chrome.Radio(x, y, d, sk, on, grey, alpha = 1)` | radio mark |
| `PDA_Chrome.Segments(f, x, y, w, h, sk, labels, active, grey, scl, u, alpha = 1)` | a few named values; `scl` is the draw scale `SegmentsFit` tested |
| `PDA_Chrome.SegmentAt(x, w, n, mx)` | segment under the pointer, -1 outside |
| `PDA_Chrome.ValueWell(f, x, y, w, h, sk, value, grey, scl, u, alpha = 1)` | one value from a long list |
| `PDA_Chrome.Chevron(x, y, h, Color col, alpha, u, back, down = false)` | arrow mark |
| `PDA_Keycap.DrawCommand(f, sk, command, x, y, u, alpha = 1)` | the player's binds for a console command; returns width |
| `PDA_Keycap.WidthForCommand(f, command, u)` | width of the above |
| `PDA_Mark.Draw(cx, cy, size, Color ink, alpha = 1)` | the UAC badge from PB's frames; returns the width drawn, 0 without PB (draw a fallback on 0) |

Use `Toggle` for a bool cvar with generic labels (ON/OFF, YES/NO), `Segments` for up to four labels that fit, `ValueWell` for the rest. Test label fit with `PDA_Chrome.SegmentsFit(f, w, labels, scl, u)`; `PDA_TabSettings.ShapeOf` in `screens/tabsettings.txt` is the reference rule.

```zscript
Array<String> labels;
labels.Push("LOW");
labels.Push("MID");
labels.Push("HIGH");
PDA_Chrome.Panel(x, y, w, h, u, sk);
PDA_Chrome.Toggle(x, y, w, h, sk, true, false);
PDA_Chrome.Segments(f, x, y, w, h, sk, labels, 1, false, scl, u);
PDA_Chrome.ValueWell(f, x, y, w, h, sk, "NIGHTMARE", false, scl, u);
int seg = PDA_Chrome.SegmentAt(x, w, labels.Size(), mx);
PDA_Keycap.DrawCommand(f, sk, "+use", x, y, u);
```

### Geometry and clipping

| Call | Purpose |
|---|---|
| `PDA_Layout.Scale(W, H)` | `u` without a layout |
| `PDA_Rect.Make(x, y, w, h)` | rectangle |
| `r.SplitTop(h)`, `SplitBottom`, `SplitRight` | two rectangles |
| `r.Contains(px, py)` | hit test |
| `PDA_Clip.Push(x, y, w, h)` | intersects with the current clip; returns the previous one |
| `PDA_Clip.Pop(x, y, w, h)` | restores the clip `Push` returned |
| `PDA_Clip.Fill(Color col, alpha, x, y, w, h)` | solid rectangle cut to the clip |
| `PDA_Clip.Line(x1, y1, x2, y2, thickness, Color col, int alpha)` | thick line cut to the clip; `alpha` 0-255 |

Restore a clip with `Pop`. Do not call `Screen.ClearClipRect`; it also clears the clip of whatever contains your drawing. `Screen.Dim` draws past the clip's right and bottom edges; use `Fill`. `Screen.DrawThickLine` ignores the clip; use `Line`.

```zscript
PDA_Rect r = PDA_Rect.Make(x, y, w, h);
PDA_Rect head, body;
[head, body] = r.SplitTop(40 * u);

int ox, oy, ow, oh;
[ox, oy, ow, oh] = PDA_Clip.Push(body.x, body.y, body.w, body.h);
PDA_Clip.Pop(ox, oy, ow, oh);
```

### Sprites and art

| Call | Purpose |
|---|---|
| `PDA_SpriteView.Create()`, `Show(class<Actor>)`, `Tick()`, `Live()`, `FitHeight(w, h, rotation = 0)`, `Draw(x, y, w, h, alpha, rotation = 0)`, `PhaseName()` | a live animated actor, anchored centre-bottom |
| `PDA_SpriteView.CreateWeapon()` | `PDA_WeaponView` for weapon states |
| `PDA_LabelView.CreateLabels(spec)` | a view playing a CHAINS spec |
| `PDA_Viewport.DrawView(PDA_Rect box, view, PDA_Rect crop, alpha, rotation = 0)` | a view drawn cropped |
| `PDA_Viewport.DrawFitted(PDA_Rect box, tex, alpha, masked = true, anchor = 0)` | a texture fitted inside a box, centred unless `anchor` adds `FIT_TOP`, `FIT_BOTTOM` or `FIT_RIGHT` |
| `PDA_NineSlice.Make(path, l, t, r, b)`, `Draw(x, y, w, h, u, alpha = 1)` | nine-slice art |
| `PDA_SpriteFrame.FromClass(cls)`, `FromState(s)`, `Pickup(cls)`, `FromLive(mo)` | sprite name an actor draws (clearscope) |
| `PDA_Table.Parse(packed, columns, from = "")`, `Open(cvarName, columns)`, `Get(row, col)`, `ColOf(name)`, `Find(col, value)`, `PackRows()` | packed string tables |

`Show(null)` blanks a view; showing the same class again does nothing.

A destination may read a class's defaults and states with `GetDefaultByType` in ui scope. It takes a `class<Actor>`; a `String` or `Name` variable fails to compile (`codegen_doom.cpp:650-655`). Cast the name to `class<Actor>` first.

```zscript
view = PDA_SpriteView.Create();
view.Show(cls);
view.Tick();

if (view.Live())
{
	double h = view.FitHeight(w, maxH);
	view.Draw(x, y, w, h, 1.0);
}
```

## Troubleshooting

Turn on `pda_dev 1` first.

| Symptom | Cause | Fix |
|---|---|---|
| Service destination missing, tally `0 of 0` | Service not loaded, or the request string is misspelt | check the pk3 is in the stack and the verb is `pda.tab` |
| tally `0 of N` | answer refused | read the reason line above the tally |
| `PDA_SharedTab` subclass missing | `Label()` is `""`, `Contexts()` excludes the current context, or `Listed()` is false | fix the override |
| `PDA_Tab` subclass missing | direct `PDA_Tab` subclass | extend `PDA_SharedTab` |
| wrong or blank icon | bare lump name | full path with extension |
| fields land in the wrong place | a nested list reuses its parent's separator | use `\|`, `;`, `,` in that order |
| `Expression must be a modifiable value` on a field write in `GetStringUI` | the field or its class is declared `play`, or the mod's root ZSCRIPT lump has no `version` line (parses as 2.3) | drop `play`, or add `version "2.4"` or later to the root ZSCRIPT lump |
| `event:` does nothing at an intermission | network events need a level or title map | write a cvar from `pda.open` instead |
| guide child at top level | PARENT key not in your entries, or child listed before parent | fix the key or the order |
| picker never opens; `no service answered pick.for` | `pick.for` differs from the opener's class name | return the exact class name |
| picker aborts on its first frame | picker class held as `class<Menu>` | hold it as `class<GenericMenu>` |
| tint has no effect | `Color(r, g, b)` has alpha 0 | `Color(a, r, g, b)` or `AARRGGBB` |
| Enter acts on what the mouse rests on | `Activate()` reads hover state for both inputs | choose with `ActTarget` |
| `Attempt to redefine` | two members differ only in case | run `python tools/audit_case_collisions.py pda_classes ../yourmod` from the pda directory |
| EventHandler never runs | not registered | add it to `AddEventHandlers` in your MAPINFO |

## Checks

Compile your mod against the PDA without starting a game:

```
"Source Ports/UZDoom 5.0.3/uzdoom.exe" -iwad "Source Ports/DOOM2.WAD" -file Addons/CUSTOM/pda -file <your mod> -norun -nosound -config <own ini> -stdout
```

Exit 57 (1337 in PowerShell) is clean; 127 is script errors. Read the output for `Script error`, `Execution could not continue`, `unknown base class`, `Unable to resolve` and `Attempt to override non-existent virtual function`. A directory loads with `-file`.

The PDA loads on GZDoom 4.12.2 and newer, UZDoom and VKDoom. To check your mod with it on each installed engine, run from the pda directory:

```
python tools/engine_matrix.py --after <your mod>
```

`PDA_EngineCaps` (`pda_classes/engine/caps.txt`) answers for episodes, skills, archives and option rows on every supported engine. Call it in place of `AllEpisodes`, `AllSkills`, `Wads.GetLumpContainer`, `Wads.GetContainerName` and `Font.GetChar`, which an older engine fails to compile.

`tools/audit_docs.py` checks every `PDA_` call in this file's samples against the source.
