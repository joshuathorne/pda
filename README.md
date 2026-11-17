# The PDA

A tabbed console UI for Doom mods. Widgets, chrome, and a save/load screen that
is genuinely better than the stock one — and a seam for other mods to hang
their own screens on.

It does nothing on its own. It is a framework that other mods draw with.

## Adding something to this device?

**Start with [DEVELOPING.md](DEVELOPING.md)** — "I want to add X, what do I
type", with worked examples and the traps that compile clean. This file is the
reference behind it: what every class is, and why.

Then copy **[example_service.txt](example_service.txt)**, beside this file. One
`Service` class, ~150 lines, contributing all three — a destination, a SKILLS
page and a skin — and naming no class of ours. It is deliberately NOT compiled
into this pk3; it is there to be taken.

And when something you wrote does not appear: **`pda_dev 1`**. Silence is the
one thing this framework used to be bad at.

### What each file here is

| File | What it is |
|---|---|
| `DEVELOPING.md` | The task guide. Read this first |
| `README.md` | This — the reference |
| `example_service.txt` | A complete worked `Service` to copy. Not compiled |
| `zscript.txt` | The include list, in dependency order, with the reason for each |
| `zscript/` | The framework. One class per concern, each with its own header |
| `cvarinfo.txt` | The device's four, documented below, plus the range's own |
| `tools/` | The audits, and `pack.py` |
| `mapinfo.txt`, `TEXTURES.txt`, `rangemon.txt`, `KEYCONF.txt` | The training range's own — a PLACE the device links to, not part of the device. See `mapinfo.txt` for why it lives here |

## Install

**Load it BEFORE any mod that uses it.**

```
uzdoom.exe -iwad DOOM2.WAD -file pda.pk3 joshs_arcade_doom.pk3
```

This is not a preference. ZScript resolves a type only against archives that
are already loaded, so a consumer loaded first fails like this — measured with
the order reversed, not assumed:

```
csh_classes/progress.txt,    line 54:  Unable to resolve PDA_Grid as a type.
csh_classes/armory.txt,      line 26:  Unable to resolve PDA_Grid as a type.
csh_classes/resultspage.txt, line 105: Unable to resolve PDA_Grid as a type.
csh_classes/progress.txt,    line 47:  Unable to resolve all fields for class CSH_ProgressPanel
...
9 errors, 0 warnings
```

Not one of those nine lines mentions load order, which is why this section
exists. The two failures look different and mean different things — both
measured:

| What you see | What it means |
|---|---|
| `Unable to resolve PDA_<x> as a type` | this mod IS loaded, but AFTER the mod that uses it |
| `Class <x> has unknown base class PDA_<y>` | this mod is NOT LOADED AT ALL |

## This dependency is hard, and cannot be otherwise

A consumer that subclasses `PDA_Tab` or declares a `PDA_Grid` field **cannot
load without this mod**, and no amount of care changes that: ZScript binds a
base class and a typed field at COMPILE time, so there is no runtime left in
which to fall back. A mod that wants to work with and without the PDA has to
reach it the other way — by Name, at runtime:

```zscript
class<Menu> cls = (class<Menu>)('PDA_SomePage');   // a Name, never a literal
if (!cls) { ...own screen... }                     // absent: do it yourself
```

That is the only pattern that degrades, and it is the pattern every OPTIONAL
cross-mod hook uses. A framework that provides base classes is a prerequisite,
not an option — so it is declared as one, in the README, in the load order, and
in the consumer's own dependency audit.

**A module that only wants ONE screen does not have to pay that** — see below.

## Modules carry their own entries

A *consumer* is built around the device and subclasses `PDA_Tab`. A **module**
is any other mod that wants a single destination here, and it should not have
to make this pk3 mandatory to get one, nor ship a second pk3 nobody remembers
to load.

So a module declares a `Service` — an **engine** class, in
`engine/service.zs`, present in every GZDoom — and answers a handful of string
requests.
It binds to nothing of ours. With no PDA loaded nobody calls it and it costs
one allocation at startup; with a PDA loaded, every page finds it and builds a
destination from what it says.

```zscript
class MyMod_PDAEntry : Service
{
    override String GetStringUI(String request, String s, int row,
                                double d, Object o, Name n)
    {
        Name r = request;                  // switch wants a Name, not a String
        switch (r)
        {
            case 'pda.tab':    return "MY TAB;70;7";    // LABEL;ORDER;CONTEXTS
            case 'pda.head':   return "15|WHAT THIS LIST IS";  // FIGURE|SUBLINE
            case 'pda.row':    return "SomeActor;;NAME;SUBTITLE";
            case 'pda.card':   return "TITLE|a line|another line";
            case 'pda.art':    return "";               // "path|path|..."
            case 'pda.layout': return "PANEL";          // see below
        }
        return "";
    }

    override int GetIntUI(String request, String s, int row,
                          double d, Object o, Name n)
    {
        Name r = request;
        return r == 'pda.rows' ? 12 : 0;
    }
}
```

The module never draws, never holds a cursor and never learns what a grid is.
`PDA_ModuleTab` owns all of that — the shelf, the card or panel, the **preview**
that plays the selected row at a size you can actually watch, and the **move
list** that names its chains and lets you pick one.

### Three shapes, and `pda.layout` picks one

| answer | shape |
|---|---|
| *(anything else)* | **GRID** — cells above, a card under them. Right for a shelf of pictures whose rows have little to say. |
| `LIST` | one line per row, full width. For a thousand maps. |
| `PANEL` | the **catalogue shape**: `SUBJECT │ FACTS │ SHELF`. |

`PANEL` is the arrangement this family of screens already uses — the consuming
mod's own BESTIARY, ARMORY and EQUIPMENT are all built on it — so a module that
asks for it lands on that rail looking like one of them rather than like a
guest. Ask for it when a row is a **thing**: a creature, a weapon, a person.

It is not only a look. In the grid shape the picture lives in a band under the
cells whose height follows **the card's line count**, so the row with the most
to say gets the biggest preview and every other row gets a thumbnail. The
panel is the same size for all of them, which is the point of a shelf.

`pda.head` may answer `FIGURE|SUBLINE` — a count in gold over what it counts,
which is the heading the neighbours draw. A module that answers one plain line
gets exactly what it always got.

### Hover lights, the click commits

Across every shape: **hover highlights what the pointer is on, and a click
takes it.** A click on a cell that is not the selection takes that cell; a
click on the one that is does whatever `pda.open` says — so the rule reads as
"click to pick, click again to act" and `pda.open` stays reachable.

That is a fix as much as a convention. `Activate` used to act on the CURSOR,
and the cursor only ever followed a pointer that was *moving* — so a player who
opened the device with the mouse already resting on a cell, or who moved to one
and stopped a frame too early, clicked one cell and acted on another. The cure
was to jiggle the mouse and click again, which is what *"you have to click
several times"* looks like from the other side.

The move list is the tab's other direct control, and it exists because a
preview that cycles on a timer is unusable when you want to see one particular
thing. Click a row to play it, `1`-`9` to pick by number, left/right to step
once one is held, `-`/`=` for the pace, `0` to hand it back to the cycle. Those
are the page's own keys, so they cannot reach a game binding and cannot close
anything — which matters, because a mod's own action keys are registered with
`addmenukey` and *do* fire while a menu is open.

Hovering a move used to play it outright. In the card shape the strip sat in a
corner and nothing crossed it; the catalogue shape puts the moves **between**
the picture and the shelf, so every trip to the shelf dragged the pointer over
them and restarted whatever it passed.

A chain spec is `CAPTION=StateLabel`, with two modifiers:

| | |
|---|---|
| `CAPTION=A/B/C` | the same move at other **paces** — a second axis, offered as a PACE control rather than as more rows |
| `CAPTION=!State` | a **one-shot**: plays once, then hands back to whatever it interrupted |

The one-shot is ported semantics, not a presentation choice. HDoom's special
and climax blocks end with `goto Super::ChangeState`, which returns you to the
scene you were in — the climax is not an exit — and a preview that looped one
forever would be describing a state the mod does not have. A weapon's
Fire → Ready is the same shape.

Paces exist for the same reason in reverse: three speeds of one scene are the
same frames at tics 4, 3 and 2, so listing them would have turned one roster's
eleven moves into thirty-three.

**A fourth nested separator, and like the other three it may not be one of its
parents:** `|` between records, `;` between fields, `,` between chains, `/`
inside a chain.

A bare state label still works and still reads fine for a weapon's
Ready/Fire/Reload. A bare label reads fine for a weapon's
Ready/Fire/Reload; a caption is what makes `SexScene_3_Special` into
`SCENE 3 SPECIAL`, which is a thing you can pick rather than decode.

The strip flows into two columns when one will not hold it. That is not
cosmetic: the first roster to use it has eleven moves on one row, and a single
column silently dropped the last three. A row's `CLASS` is animated live in its cell;
the second field is an optional **comma**-separated list of state labels to
animate instead of the actor's own Spawn/See/Missile/Melee, for a class whose
animation lives under labels the engine has no field for.

Three nested separators and **they must all differ** — `|` between records,
`;` between a record's fields, `,` inside a field. The chain list shared `;`
with the record for one build and the record split swallowed it, so every cell
drew its first two chain labels where the name and the count belong.

Pages keep their veto: `PDA_Page.Accepts()` sees a module tab like any other.

A module's answers are read-only, pure functions of a row index. Everything
that changes while the screen is open — cursor, scroll, which picture of a set
you are looking at — is the tab's, because the tab is `ui` and can hold it. A
`Service` subclass is play scope, so a ui call into one could not write a field
there anyway.

> **Why this works at all, and it was measured rather than assumed:**
> `ServiceIterator` resolves from `ui` scope and `GetStringUI` answers — a
> probe in `RenderOverlay`, the same scope a Menu is, printed
> `found=1 answers=[ui-ok]` on UZDoom 5.0.3. The global `AllServices` is
> declared `internal` and genuinely cannot be touched by a mod, which is a
> *different* fact from the iterator being out of reach. Conflating the two
> would have sent this through a play-side relay it does not need.

- **Source of truth:** `Addons/CUSTOM/pda/`
- **Shipped build:** `Addons/GAMEPLAY/pda.pk3` — repack with
  `python tools/pack.py Addons/CUSTOM/pda Addons/GAMEPLAY/pda.pk3`
- **Needs:** GZDoom 4.12 or newer, or any recent fork (UZDoom, VKDoom).
  Verified against 4.12.2 through UZDoom 5.0.3 — see the arcade mod's
  `tools/port_matrix.ps1`.

  **The FRAMEWORK still meets that. Josh's Arcade Doom no longer does**, and
  the reason is worth knowing before anything else reaches for a new API.
  Its NEW GAME destination reads `AllEpisodes` and `AllSkills`, which exist
  only in UZDoom 5.0.3 — and ZScript resolves identifiers across the whole
  ARCHIVE, so an unknown one does not disable a class, it refuses the entire
  mod. One destination took the port matrix from 7 of 9 to 1 of 9. Measured:
  with that one file excluded, GZDoom 4.14.2, 4.12.2 and VKDoom all load
  clean again.

  The portable route, if the ports are ever wanted back: build the lists from
  `MenuDescriptor.GetDescriptor('EpisodeMenu' / 'SkillMenu')`, the way
  `PDA_TabSettings` already borrows the engine's own option rows. That costs
  the per-skill description, because `MustConfirmText` and the difficulty
  factors hang off `SkillInfo` and nowhere else.

## What is in it

Grouped by what you reach for it for. Everything is `ui` scope and takes the
skin or the font rather than picking one.

### Drawing

| Class | What it owns |
|---|---|
| `PDA_Text` / `PDA_TextDraw` | Outlined text, which is what makes one font readable over the level behind it. Size through `PDA_Text.Scale`, never a bare multiplier |
| `PDA_Chrome` | Scanlines, the graticule, chassis, the UAC header and its status tab, registration marks, flares, the transition, sunken panels, meters |
| `PDA_Keycap` | What key does a thing, drawn as the key - the player's own binds, pad buttons as buttons, no art |
| `PDA_Mark` | The UAC badge, turning. Drawn off Project Brutality's own 40 frames; falls back to lettering without them |
| `PDA_NineSlice` | A PNG stretched as a UI element: fixed corners, stretching edges |

### Navigating

| Class | What it owns |
|---|---|
| `PDA_Grid` | Layout, cursor, scroll, hit-test. A 2D sprite grid, or a 1-column list via `CreateList` |
| `PDA_Pager` | One of many - page N of M, with wrap |
| `PDA_Scroll` | A region that scrolls, clipping itself and putting the clip back |
| `PDA_Strip` | A short horizontal row of icon-and-label chips |
| `PDA_Tabs` | The vertical rail. Subclass it to replace the navigation outright |

### Showing something

| Class | What it owns |
|---|---|
| `PDA_SpriteView` | A live, animated actor preview - `PDA_WeaponView` and `PDA_LabelView` pick other chains |
| `PDA_Viewport` | A cropped, zoomable window onto one frame. Needed because first-person weapon art is a screen canvas |

### Geometry and the shell

| Class | What it owns |
|---|---|
| `PDA_Page` | The device itself: discovery, context, the clock, the shell, input, the intermission handshake |
| `PDA_Tab` / `PDA_SharedTab` | A destination. Declare a subclass and it appears - there is no register call |
| `PDA_Layout` | Where every region sits, and **the one declaration of the design canvas**. `PDA_Layout.Scale(W, H)` when you have no layout |
| `PDA_Rect` | A rectangle and its splitters. Split rather than compute: four rectangles from one parent cannot drift |
| `PDA_Clip` | `Push`/`Pop` the clip rectangle. **Never `ClearClipRect` to finish** - that discards whatever clipped *you* |
| `PDA_Input` | The one mailbox a page reads travel out of |

### Contributed over `Service` - no dependency either way

| Class | What it owns |
|---|---|
| `PDA_ModuleTab` | A destination contributed by a mod that cannot link to us - `pda.*` |
| `PDA_Picker` | A modal **choose one of these**, driven by data - `pick.*` |
| `PDA_Guide` | A stack of entries and the page each opens - text, images and video - `guide.*` |
| `PDA_SkinService` | A whole theme, as named roles - `skin.*` |
| `PDA_Report` | Why a contribution did not appear. See **Cvars** |

### The framework's own screens

| Class | What it owns |
|---|---|
| `PDA_SavePanel` | Save and load, on `SavegameManager` |
| `PDA_TabSave` / `PDA_TabLoad` / `PDA_TabSaveBase` | Those two as destinations any page gets for free |
| `PDA_TabSettings` | The engine's own option rows, borrowed out of MENUDEF, with a live search |
| `PDA_StatusScreen` | **The end-of-level screen itself** - the intermission state machine |
| `PDA_Bridge` | The engine figures a menu cannot reach, the page-to-screen handshake, and where the device was last open |
| `PDA_SaveStamp` / `PDA_StampSource` / `PDA_SaveStampHandler` | What was loaded when a save was made, so the load list can warn before you load it |

## Cvars

| Cvar | What it does |
|---|---|
| `pda_dev` | **Turn this on first when something you contributed does not appear.** Every protocol then says what it rejected and why, and each discovery pass says how many it adopted of how many were offered |
| `pda_skin` | Wear a skin a mod contributed, by the name it answers to `skin.name`. Empty leaves the consumer's own choice alone |
| `pda_skin_roles` | Roles applied over the current skin, live. What you arrive at is already what goes in `skin.roles` |
| `pda_savestamps` | The save-stamp index. Written by the device, not meant to be edited |

All `nosave` - archived to the ini, kept out of savegames, kept off the wire.
That is also the only scope a menu can read at the title screen: `user` means
CVAR_USERINFO, and `CVar.GetCVar` returns the master copy rather than the
player's without a `PlayerInfo` argument, and before a game starts there is no
player to pass.

## Checking your work

```
python tools/audit_discipline.py        # colour, font, canvas and clip rules
python tools/audit_docs.py              # DEVELOPING.md's samples still resolve
python tools/audit_case_collisions.py zscript ../yourmod
```

The last one matters more than it looks: ZScript identifiers are
case-insensitive, so a field `grid` and a method `Grid()` in one class is a
hard "Attempt to redefine" that names the identifier without explaining why.

## The look is a SKIN, and a skin is ROLES

Every surface used to carry its own colour literals — 21 `Color(r, g, b)`
calls across the chrome, the rail and the cell renderer, the commonest three
repeated three times each. That is not 21 decisions, it is a dozen ROLES
wearing 21 hats, and it meant the look could not be changed without editing
every file that draws.

`PDA_Skin` names what a colour is FOR. "accent" is where you are; "rule" is
structure; "well" is a ground to read against. Override `PDA_Page.MakeSkin()`
and the whole device changes, **including screens written by somebody else**,
because every one of them draws through the same roles.

Four ship: `Default()` (the instrument blue it was designed in), `Brutal()`
(taken off Project Brutality's own art and cvars), `Plain()` (greys, for a
consumer that wants the behaviour and not the look), and `Station()` — a
terminal bolted to a bulkhead, which is the one that exercises everything
below.

### A mod can contribute a fifth, with no dependency on us

Overriding `MakeSkin()` means subclassing `PDA_Page`, which is a hard
dependency — and for a long time theming was the ONE contribution that needed
one, while destinations, guide pages and pickers all went over `Service`
naming nothing of ours. `pick.skin` proved the gap by letting a module NAME
one of the four built-ins and giving it no way to define a fifth.

`PDA_SkinService` closes it. Answer three requests:

```zscript
if (request == "skin.name")  return "MY THEME";       // 24 chars or fewer
if (request == "skin.base")  return "station";        // or brutal/plain/""
if (request == "skin.roles") return "accent=ff4040|rule=802020|dim=0.9";
```

Then `pda_skin "MY THEME"`. A role is a **name, not a position**, so a skin
that sets three of them is three fields long and keeps the rest from its base
— which is also what lets roles be added here later without breaking yours.

Colours are `RRGGBB` or `AARRGGBB`, and **six digits means opaque**. That is
not cosmetic: three roles read the colour's packed alpha as a blend amount, so
a tint written with a zero alpha is silently no tint at all. The short form
cannot fall into it.

### Tune one live, then paste it

```
set pda_skin_roles "accent=ff4040|rule=802020|dim=0.9"
```

Applied over whatever skin is current, on the next frame, beating everything
including a contributed skin — which is what makes tuning one possible. The
string you arrive at **is** what goes in `skin.roles`; there is no export step
and nothing to transcribe.

### Roles beyond colour

A palette alone cannot carry a look. These are the roles that are not
colours, and between them they do more work than the colours do. All default
to what the device drew before they existed, so a skin that says nothing is
unchanged.

| Role | What it decides |
|---|---|
| `ruleWeight` | How heavy the frame, chassis rules and panel edges draw, in design units. A 2-unit rule reads as a moulded bezel; a 1-unit one as a line on a drafting sheet. One palette at the two weights is two devices |
| `gridSquare` · `gridMajor` | `gridDiv` alone cuts both axes into the same count, so a 16:9 cell is 1.78x wider than tall — a chart. Square cells read as drafting paper, and a heavier line every Nth gives the field a UNIT the eye can count |
| `panelFill` · `panelScan` | A 0 fill makes every panel an OUTLINE with the graticule running through it. `panelScan` is then load-bearing rather than decorative: with no ground, text sits on ruled lines |
| `cornerCut` | Chamfers a panel's corners — and `PDA_Chrome.Frame` reads it too, so the device's own corners match. One decision, not two |
| `edgeGround` | A ground under the rail and the footer strip. They are one field because they are one idea: the device's two EDGES |
| `railIconsOnly` | Icons with no labels, **and** a rail narrow enough to hold them. One field, because a rail that drops its labels and keeps its width is a stripe of empty beside a column of pictures |
| `headerInk` · `headerSplit` · `deviceName` | Inverts the title plate, ends it short on a diagonal with a darker band carrying on, and renames it |
| `statusText` / `statusLive` | Two legends in a slanted tab, picked by the page's `CTX_*`: `CTX_LEVEL` takes the live one, everything else the idle one. A status that never changes is a label |
| `ringScale` | See **the ring is sized for a stem** below |
| `face` | See **a skin's typeface** below |

### Art slots: `emblem`, `iconSuffix`, `panelArt`, `plateArt`

**The framework ships no art** — the same call that keeps it silent rather
than carrying an SNDINFO — so no skin here resolves any of these and a
CONSUMER names its own files. An unresolvable path leaves the slot empty,
which is the degradation that matters: a skin naming art that is not loaded
draws the rest of itself correctly instead of leaving holes where its panels
were.

- **`SetEmblem(path, …)`** — a house mark washed across the glass, under the
  graticule. Ruling the grid over it is what keeps it reading as something
  printed on the panel rather than a window onto something behind it.
- **`iconSuffix`** — a whole second ICON SET, found by appending to each
  stem. The rail tries `<stem><suffix>.png` first and falls back to the
  declared path, so a consumer ships one set or two and neither side has to
  agree in advance.
- **`SetPanelArt` / `SetPlateArt`** — `PDA_NineSlice`. Panel art draws OVER
  the fill and the scanline ground, so a frame-only PNG with a transparent
  centre composes with them; plate art replaces the header plate entirely,
  because its fill, emboss and diagonal end are one surface and a drawn plate
  that kept the other two would be cut twice and lit twice.

### `PDA_NineSlice` — a PNG that can be a UI element at any size

Four insets cut the art into nine: the CORNERS draw at a fixed size, the EDGES
stretch along one axis, the CENTRE on both. One 96x96 PNG is a correct border
at 200x80 and at 1400x600, with the same size rivet in its corner.

It is possible because this engine has a real source rectangle.
`DTA_SrcX/SrcY/SrcWidth/SrcHeight` normalise against the texture's display
size (`v_draw.cpp:1120-1131`) and become the quad's UVs
(`v_2ddrawer.cpp:458-461`) — the engine's own comment says they supersede the
"poorly implemented `DTA_WindowLeft/Right`".

**Verify one by measuring, never by eye.** Drawn at a single panel size, a
nine-slice that is ignoring its source rect looks perfectly plausible. The
test is the same art at two sizes: ours measured a 17px chamfer on a 1771px
panel and 16px on a 115px button — 15.4x apart, 1px different.

Three things constrain the ARTWORK, and all three are invisible in the file:

- **An edge cell must be constant along the axis it stretches.** Left and
  right stretch vertically, so their every row must match; top and bottom
  stretch horizontally, so their every column must. Detail lives in the
  corners, which never stretch, or it smears.
- **Insets need a pixel or three of margin.** A supersampled render reduced
  with LANCZOS bleeds across the boundary, and an inset sitting exactly on the
  geometry puts that bleed inside the stretching cell.
- **Opacity bakes in.** A PNG cannot follow a palette, so a border's alpha has
  to live in the file — and a second skin wanting the same bezel in its own
  colours needs a second file.

A horizontal bar CAN still have a diagonal end, even though its right edge
cell stretches vertically: give it no vertical middle (top and bottom insets
each half the height) and the two right-hand CORNER cells meet and hold the
whole slant at a fixed width.

### A skin's typeface, and the three traps under it

`face` swaps the device's font. `PDA_Page` resolves it in one place, because
`PageFont()` was only ever read once and `f` is handed to everything from
there down.

**1. Height is an API, not a style.** A consumer's text scales are raw
multipliers against ITS OWN face, and its layout does
`y += f.GetHeight() * scl`. Measured on this stack: CSHARCADE 65,
NewConsoleFont 16, NewSmallFont 18, BigFont 16, ConFont 8. Hand a 65-unit
consumer a 16-unit face and every line advances a quarter of its distance and
the text overlaps itself.

`PDA_Page.PText` is the compensation point and catches most of it — 118 of
Josh's Arcade Doom's 153 scale sites come through there, so one multiply fixes
the DRAWS. Nothing can reach the sites that only MEASURE. **So a skin's face
should be generated at the consumer's own height**; `FaceK()` then evaluates
to 1.0 by itself and stays as a safety net for any other face.

New framework code should size text with **`PDA_Text.Scale(f, px, u)`** —
design units of HEIGHT, divided by the height you have — which is
font-independent and needs no compensation at all. A site using it must call
`PDA_Text.Draw` directly and never `PText`, or it is compensated twice.

**2. A flat-white font has no `CR_` colours.** `FFont::LoadTranslations`
(`font.cpp:1040-1065`) scans every glyph for the font's luminosity RANGE and
builds each ramp across it. An antialiased glyph composited by PIL is pure
white with varying ALPHA, so every inked pixel measures 255 — min equals max,
the ramp collapses, and `CR_ORANGE` renders dark brown. Declare
`MinLuminosity 0` / `MaxLuminosity 255` in FONTDEFS (`v_font.cpp:270-279`).
CSHARCADE escapes this only by accident, because its shear transform resamples
RGB against the transparent background and leaves it a 12-255 spread.

The tell, if this bites: the header stays bright while body text goes dark,
because the header tints with `DTA_ColorOverlay` and never touches a ramp.

**3. The ring is sized for a stem, not a face.** `PDA_Text.Ring` returns about
8 design units, which leaves a core on a display face's 12-14 unit stems and
swallows a screen face's 5. Use a bold cut and set `ringScale`.

> **A TINT MUST CARRY AN ALPHA.** ZScript's three-argument `Color(r, g, b)`
> leaves alpha at **0** — the engine's own struct comment says so
> (`base.zs:344`) — and `SetColorOverlay` bails on `color.a != 0`
> (`v_2ddrawer.cpp:400-411`). Every other colour here goes to `Screen.Dim`,
> which takes its alpha separately and ignores the packed one, which is why
> this hid for so long: `inkHover` and `inkPress` had **never** tinted
> anything. Write tint roles four-argument.

## A modal picker, for a mod that cannot link to us

`PDA_ModuleTab` gives a mod a DESTINATION on the rail. `PDA_Picker` gives it
the other shape: a screen opened **instead of** a menu, showing a grid of
things, and with a **result** — the one thing a module tab refuses, because its
protocol is deliberately read-only.

The mod ships a plain `ListMenu` as its MENUDEF target — a class it owns, so it
always exists — and that class looks us up at Init **by name through a
variable**, hands over at its first `Ticker`, and follows the player back out
on `OnReturn`:

```zscript
Name want = 'PDA_Picker';
better = (class<GenericMenu>)(want);     // null when this pk3 is absent
...
let m = GenericMenu(new(better));        // GenericMenu, never Menu
m.Init(self);                            // we are the parent, and the routing
m.ActivateMenu();
```

Two things in that snippet are load-bearing and both have bitten:

- **`class<GenericMenu>`, never `class<Menu>`.** `Menu.Init` is not virtual
  (`menu.zs:156`); `GenericMenu` exists only to introduce a virtual one
  (`menu.zs:381-387`). Held as a `Menu`, the screen runs the base `Init`, never
  its own, and aborts on the first frame reading a widget it never built.
- **The handover is in `Ticker`, not `Init` or `ActivateMenu`.** `ActivateMenu`
  is `native void` with no `virtual` and overriding it fails at load;
  `Init` is too early, because the menu system activates the opener right
  after it, on top of whatever it opened.

The picker finds the module by asking every `Service` which opener it serves —
`GetStringUI("pick.for")` against the parent's class name — so neither side
ever names a class belonging to the other. The rest of the protocol is in
`zscript/picker.txt`'s header.

**Text in a picker is sized in design PIXELS**, not in scale factors, and
`PDA_Strip.Draw` and `PDA_Chrome.Header` both take an optional override for the
same reason: the rest of this framework's text constants were tuned against a
consumer's own face at 72pt, and a stock engine font's glyphs are about a sixth
of that, which turns 0.24 into three pixels.

## A guide anyone can add a page to

`PDA_Guide` is the reading primitive: a list on the left, a page on the right.
A page is TEXT, IMAGES and VIDEO in whatever order the author wants, which is
the shape a manual actually has.

Entries come from the host **and from any mod that answers**, over the same
`Service` channel as the module tab and the picker — so a mod adds a page by
subclassing an ENGINE class and keeping every line of it in its own repo:

```
GetStringUI("guide.for")        the host, e.g. "CSH_TabSkills" — "" answers all
GetStringUI("guide.entries")    "TITLE;KEY|TITLE;KEY;PARENT|..."
GetStringUI("guide.page", KEY)  "HEAD;..|TEXT;..|KEYS;..|IMAGE;..|VIDEO;..|RULE;"
```

A **third field names the parent's key**, which is how a mod keeps its own
pages under one row of a stack everybody writes into — five mods contributing
four pages each is a list nobody reads; collapsed, it is five rows. A parent is
resolved within one module's own entries, so two modules may both use the key
`window`; an unresolvable one leaves the entry at the top level rather than
dropping it, and children must follow their parent in the list. The format did
not have to change for this: the parse already took the first two fields and
ignored the rest, so every module written before it reads exactly as it did.

A row with children is a **group** — activating it opens or closes it instead
of turning a page, and opening lands the cursor on its first child so the pane
is never blank. It may still answer `guide.page` for its own key; an overview
is the right thing to show while it is selected.

`KEY` is the module's own name for the entry and travels back untouched, so it
never has to know which index it landed on. Module entries are marked in the
stack, because where a page came from is a fair question about a list anything
can add to.

Blocks are separated by `|` and a block's two fields by `;`, so a payload may
contain neither — a paragraph that wants a line break is two blocks. Text is
wrapped with the engine's own `Font.BreakLines`; an image or clip that will not
resolve says **which file it wanted** rather than leaving a hole.

### The page is two panes when it has media

Prose runs down the left half and scrolls; pictures and clips sit in the right
half and **do not**. The media pane starts at the top and stays there, so the
demonstration is still on screen when you have read your way down to the part
that needs it.

The two are separate panes and not two columns of one, and that is the whole
point: media used to share the prose's scroll viewport, which meant the
viewport's clip sliced a clip image in half at the edge, the scroll's own
"there is more below" rule drew a line across it, and the scrollbar ran down
the top of it — three borders through a picture. The scroll viewport is now the
width of the prose column alone, so the bar and both edge rules belong to the
text and cross nothing else. The prose column also keeps the bar's lane clear
whether or not the bar is up, because whether it IS up depends on how tall the
body came to — a width that changed on the frame the bar appeared would reflow
the page under the reader.

A page with no `IMAGE` and no `VIDEO` keeps the whole pane. Half a page of text
beside nothing is just a narrower page.

### SETTINGS walks the menu tree itself

The rows were always the engine's real `OptionMenuItem`s, so a slider slid and
an option cycled in place — but a **submenu** did not: `OptionMenuItemSubmenu`'s
own `Activate` calls `Menu.SetMenu`, which opens the stock option menu over the
device. The root options screen is almost entirely doors (six submenus and a
static text in the engine's own menudef), so in practice the first click always
left. The rows were native; the navigation was not.

A door is now walked through in place. The tab keeps a trail of descriptor
names, lists the deepest one, and draws a breadcrumb that is also the way back
out — the mouse has no Esc, so without that a pointer-only player could walk in
and never leave. Esc unwinds the search field first, then one room, and only
then reaches the page.

Two things it will not walk into, and both hand the row back to the engine:
a **command** (`OptionMenuItemCommand` is a submenu by inheritance but is a
verb), and a descriptor with **no items of its own** — the option search, the
reverb editors and the joystick config are a `Class` and a `Title` and nothing
else, and build their rows in that class's `Init`. The test is the items and
not the class: `GameplayMenu` and `CompatibilityMenu` both declare a class
*and* carry a full body, so a class test would have refused the two menus most
worth having here.

**A framework must not require a glyph.** The chevron that marked a door was
`PText(">")`, and the consumer's face has no angle brackets — so the one mark
that said "this row leads somewhere" rendered as nothing, and every submenu
looked like a setting with no value. Anything structural is geometry now; the
breadcrumb's separator is `/`, which is a mark a face is likely to carry.

### A slider says what scale it is on, and takes a typed number

A meter 190 design units wide, snapped to the row's own step, can be *aimed*
at but not *stated* — and no width fixes that for a range like `0..65535`. So
the meter stays the coarse control and the number becomes the precise one:
**Enter on the row, or a click anywhere on it that is not the meter**, opens an
entry seeded with the value already there. The answer is clamped to the row's
range and deliberately **not** snapped to its step — the step is how far an
arrow key travels, not what the cvar can hold, and somebody who typed `1.37`
meant `1.37`.

The row also prints its **range** beside the meter, and the value at the
precision its `mStep` justifies — a step of `1` shown as `2.00` is false
precision, and a step of `0.05` shown as `2` hides every move the arrow keys
make. Range is as far as honesty goes: the engine carries no units for a
slider, `mMin`/`mMax`/`mStep` being the whole of what a MENUDEF declares.

**`TextEntered` writes an engine cvar, so where it is called from matters.** A
non-mod cvar may only be written while `DMenu::InMenu` is raised, which the
engine does around `OnUIEvent`, `OnInputEvent`, `MenuEvent` and `Drawer` and
*not* around `Ticker` (`menu.cpp:286-324, 409`). The real path — `MKEY_Input`
→ `MenuEvent` → here — is inside it. A probe that drove it from a `Ticker`
instead got `Attempt to change CVAR 'm_sensitivity_y' outside of menu code`
and a VM abort.

**A child inherits its group's media** when it declares none of its own. The
pages under a group are one section of one manual and the clip at the top of it
demonstrates the whole section, so without this the group opened in two columns
and every page beneath it dropped back to one wide column — the layout changed
on every row of the same section, and the demonstration vanished the moment you
opened the page explaining it. A child that brings its own picture or clip
keeps it and inherits nothing. One level, which is all the tree has.

### A paragraph is not drawn in the Doom font

`SmallFont` is bold, italic, condensed and **uppercase only** — every lowercase
glyph maps to its capital. Four words of that is a label; four paragraphs is
shouting. `TEXT` and `NOTE` are drawn in `NewSmallFont`, which is upright and
has real lowercase, and which the engine builds from `newconsolefont.hex` at
startup and fatals without (`v_font.cpp:876-879`) — so it needs no fallback and
cannot be replaced out from under a page. `HEAD` keeps the device's face.

### KEYS — what to press, read out of the player's own binds

```
KEYS;KICK=+user4,PUNCH=+attack,SLASH=+user2
```

One row per move. The right of each `=` is a **console command, never a key**:
a module says what the move IS, and `PDA_Keycap` resolves it through
`Bindings.GetAllKeysForCommand` and draws every key bound to it. So a manual
cannot state a default that a rebind has already made false, and a player with
both a key and a pad button sees both. An unbound command draws `UNBOUND`,
which is the truth and is something to act on.

A keyboard or mouse key keeps the **engine's own name**, because that is the
string the Controls menu shows. A gamepad key does not: `Pad_A`, `LShoulder`,
`LTrigger` and `DPadUp` (`c_bind.cpp:147-150`) are not printed on any
controller, so they are drawn as A/B/X/Y in their four colours, LB/RB, LT/RT,
LS/RS and START/BACK. The engine ships no controller glyphs and this framework
ships no graphics at all — measured, one hit for "pad" in `uzdoom.pk3` and it is
a source file — so a face button is built out of `Screen.Dim` bands inset on a
circle profile, which is also why it reads as pixel art rather than as a vector
icon.

`=` is a fourth nested separator inside a field, the same way a module tab's
move strip takes `/` inside a chain.

## How a tab takes input

Travel, never events. The page drains the mailbox once a frame and hands the
active tab a delta, so a dropped frame costs a step instead of desynchronising
anything.

| Override | What arrives |
|---|---|
| `Nav(dx, dy)` | arrow keys and a controller's stick, in steps |
| `Wheel(step)` | wheel notches, down positive |
| `Hover(mx, my, moved)` | where the pointer is, and whether it moved this frame |
| `Drag(dx, dy)` | pixels travelled since last frame while the button is held |
| `Activate()` | Enter, or a click — which is the button going DOWN |
| `TypedChar(ch)` / `TypedKey(k)` | raw keystrokes, before the page acts on them |
| `Back()` | Esc. Return true to consume it and unwind one step of your own |

Two things about `Drag` that are engine behaviour rather than choices:

- **It has no origin and no DragStart.** A tab that must not act when the press
  began elsewhere tests where the POINTER is — `Hover` has already run this
  frame — which is the same test it needs anyway to know the pointer is over
  its own viewport.
- **A press is a click.** `MOUSE_Click` is raised on button DOWN
  (`menu.zs:230`), so `Activate()` fires at the start of a drag, never at the
  end. A drag and a click therefore never compete for one gesture.

The release edge is reliable because the engine only delivers `MOUSE_Release`
while `mMouseCapture` is set, and it sets capture exactly when
`MouseEvent(MOUSE_Click)` returned true (`menu.zs:230-260`) — which the page
does unconditionally.

## The end screen is the PDA's

A consumer does not build an intermission. `PDA_StatusScreen` owns the whole
two-object handshake — publishing the engine's MONSTERS/ITEMS/SECRETS/TIME
figures where a menu can read them, opening the page, and the three different
ways an intermission can end. A consumer subclasses it, says what the page is
and when, and adds information:

```zscript
class MyStatusScreen : PDA_StatusScreen
{
    override Name PageClassName() { return 'MyPage'; }   // a GenericMenu
    override int  PageMode()      { return my_page_cvar; }
    override bool Animate()       { return my_animate_cvar; }
    override bool HasContent()    { return HaveSomethingToShow(); }
}
```

then names it in its own MAPINFO:

```
gameInfo { statscreen_single = "MyStatusScreen" }
```

`PageMode()` is `0` off, `1` instead of the engine tally, `2` after it, `3`
before it. All four are exercised. Override nothing and it does nothing —
`PageMode` defaults to `0`.

**No cvars.** The framework declares none for this on purpose: a consumer
already has a config file, an options menu, and a player who has configured
both, so policy is a method you override rather than a second cvar meaning the
same thing. The PDA sets `statscreen_single` for nobody — a framework that
replaced the intermission just by being loaded would not be one.

**The page must be a `GenericMenu`.** Not a style rule: `Menu.Init` is not
virtual (`menu.zs:152`) and `GenericMenu` exists for no other reason than to
introduce a virtual one, which the engine says in its own comment at
`menu.zs:376`. A page held as a plain `Menu` and sent `Init` runs the base and
never its own — which compiles clean and then aborts on the first frame with
*"tried to write to address zero"*.

The design rules — why every screen is a `GenericMenu`, the scope split, the
shared row format — are in `UI.md`, which currently lives with Josh's Arcade
Doom and should move here when the page itself does.

## Why it is its own mod

The same sprite grid was written twice, independently, and had already drifted
on cell size by the time anyone noticed. Keeping one copy inside one mod only
solves that for that mod; a second mod that wants the grid has to copy it, and
two archives declaring one class is a fatal load error:

```
Class name PDA_Grid already exists
```

So it had to be a file MOVE into something both can depend on, rather than a
copy. That is this.

## Save and load

`PDA_SavePanel` is the PDA's own, built on `SavegameManager` — a fully exposed
native `ui` struct that the stock menu has no privileged access to. It honours
`bMissingWads`, `bOldVersion`, `bNoDelete`, netgame blocking and a delete
confirmation, because the failure mode there is lost player data.

**Every refusal the engine makes is a console line and nothing else**, and both
halves are deferred — `DoSave` and `LoadSavegame` clear the menus themselves and
the work happens on the next tic, so the screen that asked is gone before the
answer exists. The PDA closed the same way whether a save was written or
refused. So the panel asks every one of the engine's own questions before it
offers the action, and puts the answer on the notice line under the list:

| asked | refused when |
| --- | --- |
| `SaveBlocker` | a save is already being written, a demo is playing, `gamestate` is not `GS_LEVEL`, or the player is dead in single play — `G_SaveGame`'s own four |
| `LoadBlocker` | a netgame (`$LOADNET`), or a load already in flight |
| `SlotFault` | the slot was written by another engine version, needs files that are not loaded, or **the file cannot be read** |

That last one is the engine's `TXT_COULDNOTREAD` family, caught in advance:
`ExtractSaveData` leaves `SaveCommentString` empty when it cannot open the save,
find `info.json` in it and parse it — the same three tests `G_DoLoadGame` makes.
It matters because **the save list is read once per session**: `ReadSaveStrings`
returns immediately unless the list is empty and nothing rescans the directory,
so a save deleted or truncated outside the game stays a row for the rest of the
run.

**A save made under a different mod stack asks before it loads.** A class the
save names and the stack no longer has is `I_Error("Failed to load savegame")`,
which runs `D_ErrorCleanup` — the session you were playing is wiped and you land
on a fullscreen console. The orange row and the two named stacks under the
thumbnail were already there; now there is a step between them and that.

**A write that fails is reported where you are looking.** Nothing can ask the
disk in advance, so `PDA_SaveStampHandler` watches for the file a few tics later
— a new filename in the list, or a changed comment for an overwrite, the comment
carrying the save's creation and elapsed time. No file, and it says so on screen
rather than leaving you believing you have a save you do not.

A click on a row the cursor is not on selects it; acting takes a second one.

## Credits

Written for Josh's Arcade Doom and split out when a second mod wanted it.
