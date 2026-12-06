# PDA developer guide

For authors of other mods who add a destination, a SKILLS page, a skin or a picker to the PDA, or who draw with its widgets. `README.md` is the reference for the device itself.

`example_service.txt` is a complete Service that contributes a destination, a SKILLS page and a skin. `zscript.txt` leaves it out of the build. Copy it, rename the class, and change `TAB_LABEL`, `SKIN_NAME` and `GUIDE_KEY`.

## Routes

| Route | Contributes | Dependency |
|---|---|---|
| `Service` answering `pda.*` | a rail destination | none |
| `Service` answering `guide.*` | SKILLS pages | none |
| `Service` answering `skin.*` | a skin the player selects | none |
| `Service` answering `pick.*` | the contents of a modal picker | none |
| `Service` answering `sparring.*` | practice modes in the training range picker | none |
| subclass of `PDA_StampSource` | a line in every save's mod stamp | pda.pk3 at compile time |
| subclass of `PDA_StatusScreen` | the end-of-level page | pda.pk3 at compile time |
| subclass of `PDA_SharedTab` | a destination you draw yourself | pda.pk3 at compile time |
| subclass of `PDA_Page`, `PDA_Skin`, `PDA_Tabs` | a whole device, skin art, a rail | pda.pk3 at compile time |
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

## Services

`Service` is an engine class (`wadsrc/static/zscript/engine/service.zs`). Subclass it and override:

| Method | Returns |
|---|---|
| `String GetStringUI(String request, String s, int i, double d, Object o, Name n)` | string answers |
| `int GetIntUI(String request, String s, int i, double d, Object o, Name n)` | counts and indices |

Both are `virtual ui`. `request` is the verb, such as `"pda.row"`. The PDA passes a path or key in `s` and a row index in `i`. Return `""` or `0` for any request you do not answer.

- Discovery: the PDA walks every Service with `ServiceIterator.Find("")`. A Service needs no registration. Register an `EventHandler` in your mod with `AddEventHandlers` in MAPINFO GameInfo.
- Scope: answers run in ui scope. A ui override may write a mod cvar and call `EventHandler.SendNetworkEvent`.
- Caching: store a cache in a `ui`-qualified field; it is writable from `GetStringUI` and persists for the session, one instance per Service. An unqualified field is play scope and cannot be written from a ui call (`screens/module.txt`, `PDA_ModuleTab`).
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

with the reason, and each discovery pass prints a tally: `destinations (pda.*)`, `skins (skin.*)`, `guide entries for <role>`, `picker for <opener>`. `0 of 0` means no Service answered; `0 of N` means answers arrived and were refused.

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

| Context | Bit |
|---|---|
| intermission (`PDA_Page.CTX_INTERMISSION`) | 1 |
| in a level (`CTX_LEVEL`) | 2 |
| title screen (`CTX_TITLE`) | 4 |
| all (`CTX_ALL`) | 7 |

Write the number in a Service. Naming `PDA_Page` makes pda.pk3 a compile-time dependency.

Rail orders in use (ties sort by class name):

| Order | Destination |
|---|---|
| 5, 6 | NEW GAME, LOADOUT |
| 10-55 | THIS MAP, PROGRESS, BESTIARY, ARMORY, EQUIPMENT, SKILLS, MAP |
| 70 | SATAN'S RECALL (a Service) |
| 800-990 | SETTINGS, HUD MAP, CARDS, AUTOSAVE, SAVE, LOAD, REPLACE UI, QUIT |

Pick an order between 56 and 799 that no other mod uses. The rail shows 17 labelled rows (`TAB_H` 62 in a 1080 design height) or 31 with the skin role `railIconsOnly`; rows past that are cut off (`widgets/tabs.txt`, `TAB_H` and `ICON_H`).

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
| `"map:LUMP"` | starts that map after a yes/no prompt |
| `"event:NAME,a,b,c"` | `SendNetworkEvent(NAME, a, b, c)`; delivered only in a level or a title map (`events.cpp:383`) |
| `"tab:CLASS,ARG"` | focuses the first destination of CLASS and calls its `Handoff(ARG)` |

A click on an unselected cell selects it; a click on the selected cell runs `pda.open`.

### Paths

`path` is a string your Service defines. `""` is the root. The PDA passes back whatever `">SUBPATH"` you last returned. Answers must depend only on `(path, row)`; the PDA keeps cursor and scroll state.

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
| `VIDEO` | `.ivf` path; loops |
| `KEYS` | `LABEL=command,LABEL=command`; draws the player's binds for each console command, or UNBOUND |
| `RULE` | divider; empty payload |

A page with `IMAGE` or `VIDEO` splits into scrolling prose on the left and fixed media on the right; a page without media uses the full width. A child page does not inherit its group's media. Missing media draws the path it looked for. `TEXT` and `NOTE` draw in the skin face when it has lowercase, otherwise in `NewSmallFont`.

Read numbers in prose from your cvars at answer time so the page matches the settings (`temporal/temporal_guide.zs`, `Temporal_Guide.Slots`).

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
| 0 | `PDA_Skin.Default()` | `""` or `"default"` |
| 1 | `PDA_Skin.Brutal()` | `"brutal"` |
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
| `GetStringUI("skin.base")` | base skin; an unknown value uses Default |
| `GetStringUI("skin.roles")` | `"role=value\|role=value"` |

Unset roles keep the base skin's value. The player selects the skin with `pda_skin "NAME"`; `pda_skin ""` returns to the page's own.

```zscript
class MyMod_SkinService : Service
{
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "skin.name")  return "MY MOD RED";
		if (request == "skin.base")  return "brutal";
		if (request == "skin.roles") return "accent=ff4040|rule=802020|dim=0.9";
		return "";
	}
}
```

Tune live, then paste the same string into `skin.roles`:

```
set pda_skin_roles "accent=ff4040|rule=802020|dim=0.9"
```

`pda_skin_roles` applies when the device is next opened, or when `pda_palette` or `pda_skin` changes, and overrides every other skin (`shell/page.txt`, `BuildSkin`; `shell/skinservice.txt`, `ApplyConsole`).

### Value formats

| Type | Format |
|---|---|
| Color | `RRGGBB` (opaque) or `AARRGGBB` |
| double | decimal, `0.72` |
| int | whole number |
| bool | `1`, `0`, `true`, `false`, `yes` |
| String | as written |

`inkHover`, `inkPress` and `headerInk` read the packed alpha as a tint amount; `AARRGGBB` with alpha `00` applies no tint. In ZScript, `Color(r, g, b)` has alpha 0, so write these three with four arguments (`shell/skin.txt`, `inkHover`).

### Roles

| Group | Roles |
|---|---|
| ground and panels | `ground`, `chassis`, `glass`, `glassEdge`, `well`, `dim`, `chromeAlpha` |
| structure | `rule`, `divider`, `scan`, `scanAlpha`, `ruleWeight` |
| selection | `accent`, `accentDim`, `select`, `hover`, `cursor` |
| ink | `ink`, `inkDim`, `inkHover`, `inkPress`, `absent` |
| transitions | `glow`, `seek`, `flash`, `flare` |
| graticule | `grid`, `gridAlpha`, `gridDiv`, `gridMajor`, `gridSquare`, `regMarks` |
| wash | `wash`, `washAlpha`, `washFromTop` |
| header | `headerInk`, `headerSplit`, `markInk`, `deviceName` |
| status legend | `statusText`, `statusInk`, `statusLive`, `statusLiveInk` (live shows in a level) |
| panel shape | `panelFill` (0 = outline), `panelScan` (used when `panelFill` is 0), `cornerCut`, `edgeGround` |
| rail | `railIconsOnly`, `iconSuffix` |
| text | `ringScale` |
| emblem | `emblemAlpha`, `emblemFrac`, `emblemBiasX` |

### Art slots

Art slots need a `PDA_Skin` object, so they require pda.pk3 at compile time. Set `face`, `emblem`, `panelArt` and `plateArt` in code; `skin.roles` sets the roles above only.

| Slot | Set with | Draws |
|---|---|---|
| emblem | `SetEmblem(path, alpha = 0.055, frac = 0.64, biasX = 0.72)` | a mark washed under the graticule |
| rail icons | `iconSuffix` | the rail tries `<stem><suffix><ext>` (the declared path with the suffix before its extension) first, then the declared icon |
| panel art | `SetPanelArt(path, l, t, r, b)` | nine-slice over each panel's fill and scanlines |
| plate art | `SetPlateArt(path, l, t, r, b)` | nine-slice replacing the header plate |
| face | `face` field | the device font |

Insets are in source pixels. A path that does not resolve leaves the slot empty. Start a skin from a constructor such as `PDA_Skin.Default()`.

```zscript
class MyMod_Page : PDA_Page
{
	override PDA_Skin MakeSkin()
	{
		let sk = PDA_Skin.Station();
		sk.SetEmblem("Graphics/mymod/emblem.png");
		sk.SetPanelArt("Graphics/mymod/panel9.png", 28, 28, 28, 28);
		return sk;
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
- `tools/make_ui_slices.py` prints `SetPanelArt`/`SetPlateArt` calls with matching insets.

### Typeface

The page draws with `skin.face` when set, otherwise `PDAFACE` (65 units tall), falling back to `BigFont`. Text drawn through `page.PText` is scaled by `PageFont height / face height`, so make a custom face 65 units tall. A PNG font with flat white glyphs needs `MinLuminosity 0` and `MaxLuminosity 255` in FONTDEFS; without them `CR_` colours render dark (`fontdefs.txt`, `PDAMONO`).

## Picker

`PDA_Picker` is a modal choose-one grid with an optional mode strip and a preview pane. Your mod owns the opener menu and the data; the PDA draws the screen.

### Verbs

The picker routes to the one Service whose `pick.for` equals the opener's class name.

| Call | Arguments | Answer |
|---|---|---|
| `GetStringUI("pick.for")` | | opener class name; `""` opts out |
| `GetStringUI("pick.head")` | | `"TITLE;SUBTITLE"` |
| `GetStringUI("pick.skin")` | | `""`, `"brutal"`, `"station"`, `"plain"` |
| `GetStringUI("pick.rows")` | | `"REC\|REC\|..."`, the whole table |
| `GetIntUI("pick.start")` | | initially selected row |
| `GetStringUI("pick.modes")` | | `"LABEL;SUB\|..."`, or `""` for no strip |
| `GetIntUI("pick.mode")` | | initially selected mode |
| `GetStringUI("pick.pane")` | `i` = mode | `.ivf` clip or texture path |
| `GetStringUI("pick.choose")` | `i` = row, `d` = mode | commit; `""` keeps the picker open, anything else closes it |

`REC` is `"CLASS;CHAINS;NAME;ART;CARD,CARD,..."`. CLASS animates in the cell; ART is a texture path for a row without a class; the first CARD line is the title. A record may carry extra trailing fields; the picker ignores them.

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
| `GetStringUI("sparring.modes")` | `"LABEL;SUB;CLIP\|LABEL;SUB;CLIP"`; CLIP is an `.ivf` or texture path for the preview pane |

With no answers the picker shows no mode tabs and no preview pane.

## Drawn destinations

Subclass `PDA_SharedTab`. Declaring the class is enough; the page instantiates every candidate when it opens.

The device the player opens is `CSH_ResultsPage`. Its discovery keeps subclasses of its own tab base and of `PDA_SharedTab`; a direct `PDA_Tab` subclass compiles and never appears (`shell/page.txt`, `Discover`).

### Identity

| Virtual | Default | Purpose |
|---|---|---|
| `String Label()` | `""` | rail text; `""` keeps it off the rail |
| `String Icon()` | `""` | rail icon, full path with extension |
| `int Order()` | 100 | rail position |
| `int Contexts()` | `CTX_ALL` | where it is offered |
| `bool Listed()` | true | false removes it; checked when the page opens |
| `bool Built()` | true | false draws a placeholder |
| `String HeaderText()` | `""` | non-empty replaces the title bar line while open |
| `bool IsAction()` | false | true: a rail click runs `Activate()` without focusing |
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
| `Toggled()` | Insert |
| `bool Back()` | Esc; true consumes it |
| `bool TypedChar(int ch)`, `bool TypedKey(int key)` | typed input; true consumes it |
| `TextEntered(String s)`, `TextAborted()` | result of `page.OpenEntry` |
| `Confirmed()` | yes from `page.Confirm` |
| `bool Answered(int mkey, bool fromcontroller)` | `MKEY_Input` from a borrowed engine item |
| `PDA_Grid NavGrid()` | the grid `Press` drives; default the `grid` field |

Ask text and yes/no questions through `page.OpenEntry(seed)` and `page.Confirm(question)`; both draw inside the device.

### Sizes

`u = min(H / 1080, W / 1920)`: the design canvas is 1920x1080. Write every size as `n * u`. Size text with `PDA_Text.Scale(f, designPx, u)` and draw it with `PDA_Text.Draw`. `page.PText` applies the face factor itself; do not pass it a `PDA_Text.Scale` result.

### Art paths

Reference art by full path with extension, such as `"Graphics/mymod/relics.png"`. A bare name is truncated to the 8-character lump name and can resolve to another mod's lump.

### Sample

```zscript
class MyMod_TabRelics : PDA_SharedTab
{
	static const String NAMES[] = { "SKULL KEY", "SOUL SPHERE", "BERSERK" };

	override String Label()    { return "RELICS"; }
	override String Icon()     { return "Graphics/mymod/relics.png"; }
	override int    Order()    { return 75; }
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
		if (grid && grid.hover >= 0) grid.cursor = grid.hover;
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

Worked destinations: `pda_classes/integrations/arcade/tabs/` (THIS MAP, PROGRESS, BESTIARY, ARMORY, EQUIPMENT, SKILLS, QUIT) and `pda_classes/screens/`.

### Page hooks

A mod with its own `PDA_Page` subclass can override:

| Virtual | Purpose |
|---|---|
| `class<PDA_Tab> TabBase()` | which subclasses count as this page's destinations |
| `bool Accepts(PDA_Tab t)` | veto any destination, Service destinations included |
| `PDA_Skin MakeSkin()` | default skin |
| `int SkinKey()` | a number that changes when `MakeSkin` would answer differently; a change rebuilds the skin |
| `String IconFor(PDA_Tab t)` | rail icon for any tab; non-empty wins over the tab's `Icon()` and `pda.tab` ICON |
| `PDA_Layout MakeLayout()` | region placement |
| `bool Chrome()` / `bool Animate()` | frame and count-up; default `pda_chrome_on` / `pda_reveal` |
| `bool Reveals()` | whether the page counts up on open; default true at an intermission |
| `double RevealSpeed()` | count-up speed; default `pda_reveal_speed` |
| `int ResolveContext()` | the context, resolved once into the `context` field |
| `PDA_Tabs MakeRail()` | a `PDA_Tabs` subclass as the rail |
| `Font PageFont()` | device face |
| `String HeaderText()` | title bar line |
| `String FooterLabel()` / `bool FooterAct()` | bottom-corner button; `""` draws none; false from `FooterAct` leaves the device |

## Save notes

`pda_save_notes` is a public cvar. Append `KEY>NOTE` records joined by `|` to annotate a save in the LOAD list. KEY is the save's file name without directory, such as `auto01.zds`. A note cannot contain `|` or `>`.

## Save stamps

The LOAD list marks a save made with a different set of mods. Contribute a line to that stamp by declaring a class; the PDA instantiates every subclass.

```zscript
class MyMod_StampSource : PDA_StampSource
{
	override String Stamp() const { return "MYMOD2"; }
	override String Label() const { return "My Mod"; }
}
```

- `Stamp()` and `Label()` are `clearscope`; play and ui both call them.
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
| `pda_setkey` | a fingerprint of the mapset |
| `pda_mapcount` | maps in the mapset |
| `pda_cat_lump` | lump number of a map catalogue, -1 none, -2 not looked up yet |
| `pda_hudmap_preview` | true while HUD MAP lays out its boxes; draw a sample of an event-only HUD element while it is set |

## Widgets

All widgets are ui scope and take the skin or font as an argument. They require pda.pk3 at compile time.

### Text

| Call | Purpose |
|---|---|
| `PDA_Text.Scale(Font f, double px, double u)` | scale that draws f at px design units tall |
| `PDA_Text.Draw(f, s, x, y, int col, scl, bool center, alpha, Color tint = 0, double ringScl = 1.0)` | outlined text; `ringScl` 0 removes the outline |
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
| `PDA_Strip` | `Create()`, `Push(icon, label)`, `Go(i)`, `Move(d)`, `Layout(cx, top, u, maxW)`, `CellAt(mx, my)`, `Draw(f, sk, alpha, labelScl)` | a small row of icon choices |
| `PDA_Scroll` | `Create()`, `Begin(x, y, w, h)`, `End(bodyHeight)`, `Move(px)`, `Restore(at)`, `Reveal(y0, y1)`, `RevealScreen(sy0, sy1)`, `Inside(mx, my)`, `Draw(f, sk, u, alpha)` | clipped scrolling region |
| `PDA_Tabs` | `Push(label, icon)`, `Layout(lx, top, u, sk)`, `TabAt(mx, my)`, `Draw(f, sk, alpha)` | the rail |
| `PDA_Board` | `Rows()`, `Total()`, `Sync()`, `Layout(...)`, `Hover(mx, my)`, `Draw(f, alpha)` | base class for a scrolling ranked board |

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
| `PDA_Chrome.Header(f, x, y, w, u, context, sk, alpha = 1, textScl = 0, ctxFlags = 0)` | header bar; returns its height |
| `PDA_Chrome.Plate(f, page, label, x, y, w, h, u, hot, textScale)` | button plate |
| `PDA_Chrome.Toggle(x, y, w, h, sk, on, grey, alpha = 1)` | on/off switch |
| `PDA_Chrome.Radio(x, y, d, sk, on, grey, alpha = 1)` | radio mark |
| `PDA_Chrome.Segments(f, x, y, w, h, sk, labels, active, grey, scl, u, alpha = 1)` | a few named values |
| `PDA_Chrome.SegmentAt(x, w, n, mx)` | segment under the pointer, -1 outside |
| `PDA_Chrome.ValueWell(f, x, y, w, h, sk, value, grey, scl, u, alpha = 1)` | one value from a long list |
| `PDA_Chrome.Chevron(x, y, h, Color col, alpha, u, back, down = false)` | arrow mark |
| `PDA_Keycap.DrawCommand(f, sk, command, x, y, u, alpha = 1)` | the player's binds for a console command; returns width |
| `PDA_Keycap.WidthForCommand(f, command, u)` | width of the above |
| `PDA_Mark.Draw(cx, cy, size, Color ink, alpha = 1)` | the UAC badge from PB's frames; returns the width drawn, 0 without PB (draw a fallback on 0) |

Use `Toggle` for a bool cvar with generic labels (ON/OFF, YES/NO), `Segments` for up to four labels that fit, `ValueWell` for the rest. Test label fit with `PDA_Chrome.SegmentsFit(f, w, labels, scl)`; `PDA_TabSettings.ShapeOf` in `screens/tabsettings.txt` is the reference rule.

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
| `r.SplitTop(h)`, `SplitBottom`, `SplitLeft`, `SplitRight` | two rectangles |
| `r.Contains(px, py)` | hit test |
| `PDA_Clip.Push(x, y, w, h)` | intersects with the current clip; returns the previous one |
| `PDA_Clip.Pop(x, y, w, h)` | restores the clip `Push` returned |
| `PDA_Clip.Visible(x, y, w, h)` | whether a box shows inside the clip |

Restore a clip with `Pop`. Do not call `Screen.ClearClipRect`; it also clears the clip of whatever contains your drawing. `Screen.DrawThickLine` ignores the clip; test with `PDA_Clip.Visible` first.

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
| `PDA_NineSlice.Make(path, l, t, r, b)`, `Draw(x, y, w, h, u, alpha = 1)` | nine-slice art |
| `PDA_SpriteFrame.FromClass(cls)`, `FromState(s)`, `Pickup(cls)`, `FromLive(mo)` | sprite name an actor draws (clearscope) |
| `PDA_Table.Parse(packed, columns)`, `Open(cvarName, columns)`, `Get(row, col)`, `ColOf(name)`, `Find(col, value)`, `PackRows()` | packed string tables |

`Show(null)` blanks a view; showing the same class again does nothing.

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
| rail ends early | more than 17 labelled rows | choose an order that places yours above the cut, or ship an icon-only skin |
| wrong or blank icon | bare lump name | full path with extension |
| fields land in the wrong place | a nested list reuses its parent's separator | use `\|`, `;`, `,` in that order |
| cannot write a field in `GetStringUI` | field is play scope | declare it `ui` |
| `event:` does nothing at an intermission | network events need a level or title map | write a cvar from `pda.open` instead |
| guide child at top level | PARENT key not in your entries, or child listed before parent | fix the key or the order |
| picker never opens; `no service answered pick.for` | `pick.for` differs from the opener's class name | return the exact class name |
| picker aborts on its first frame | picker class held as `class<Menu>` | hold it as `class<GenericMenu>` |
| tint has no effect | `Color(r, g, b)` has alpha 0 | `Color(a, r, g, b)` or `AARRGGBB` |
| `Attempt to redefine` | two members differ only in case | run `python tools/audit_case_collisions.py pda_classes ../yourmod` from the pda directory |
| EventHandler never runs | not registered | add it to `AddEventHandlers` in your MAPINFO |

## Checks

Compile your mod against the PDA without starting a game:

```
"Source Ports/UZDoom 5.0.3/uzdoom.exe" -iwad "Source Ports/DOOM2.WAD" -file Addons/CUSTOM/pda -file <your mod> -norun -nosound -config <own ini> -stdout
```

Exit 57 is clean; 127 is script errors. Read the output for `Script error`, `Execution could not continue`, `unknown base class`, `Unable to resolve` and `Attempt to override non-existent virtual function`. A directory loads with `-file`.

`tools/audit_docs.py` checks every `PDA_` call in this file's samples against the source.
