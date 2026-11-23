# Developing against the PDA

Task-oriented. `README.md` is the reference — what every class is and why;
this is "I want to add X, what do I type".

Three things a mod adds, and none of them need you to touch this pk3:

| I want... | Route | Depends on the PDA? |
|---|---|---|
| A destination on the rail | `Service` answering `pda.*` | no |
| A destination I fully control | subclass `PDA_Tab` | yes, hard |
| A page in SKILLS | `Service` answering `guide.*` | no |
| A modal chooser | `Service` answering `pick.*` | no |
| A different look | `Service` answering `skin.*` | no |
| A different look, as the consumer | subclass `PDA_Skin`, override `MakeSkin()` | yes, hard |

`Service` is an **engine** class (`engine/service.zs`), present in every
GZDoom. A mod that goes that route binds to nothing of ours: with no PDA
loaded nobody calls it and it costs one allocation at startup.

---

## 1. A tab, without depending on us

Declare a `Service` and answer string requests. `PDA_ModuleTab` builds the
destination — shelf, cursor, card or panel, preview — from what you say.

```zscript
class MyMod_PDAEntry : Service
{
    // `s` is the PATH (see below), `row` the cell index.
    override String GetStringUI(String request, String s, int row,
                                double d, Object o, Name n)
    {
        Name r = request;              // switch wants a Name, not a String
        switch (r)
        {
            // LABEL;ORDER;CONTEXTS;ICON - the icon is optional, and a
            // PATH with its extension so it cannot collide with another
            // mod's art at 8 characters.
            case 'pda.tab':
                return "RELICS;70;7;graphics/mymod_relics.png";
            case 'pda.head':   return "12|WHAT YOU HAVE FOUND";  // FIGURE|SUB
            case 'pda.row':    return RowFor(row);
            case 'pda.card':   return "TITLE|a line|another";
            case 'pda.art':    return "";             // "path|path|..."
            case 'pda.layout': return "PANEL";        // or "LIST", else a grid
        }
        return "";
    }

    override int GetIntUI(String request, String s, int row,
                          double d, Object o, Name n)
    {
        return Name(request) == 'pda.rows' ? 12 : 0;
    }

    private String RowFor(int i)
    {
        // CLASS;NAME;SUB;CHAINS
        //
        // CLASS is an actor class, animated LIVE in the cell. With no class
        // the cell draws its first `pda.art` texture instead, which is what
        // a roster of pictures wants. CHAINS is an optional comma list of
        // state labels to animate instead of Spawn/See/Missile/Melee.
        return "MyRelic;AMBER LENS;found in the vaults;";
    }
}
```

`ORDER` sorts the rail (ours use 5–60; 900+ is the framework's own).
`CONTEXTS` is a bitmask — `7` is everywhere. See `PDA_Page.CTX_*`.
`ICON` is a texture path shipped in **your** pk3; leave it off and your
destination is a label-only row. A consumer's `IconFor()` still outranks it,
because the look of its own rail is the consumer's call.

**`pda.layout` picks the shape.** `PANEL` is the catalogue shape every other
destination on this rail uses — the subject large on the left, the facts beside
it, the shelf on the right — and it is what a roster of *things* wants: the
picture is then the same size for every row instead of following how many lines
that row's card happened to have. `LIST` is one line per row for a long
catalogue; anything else is the plain grid with a card under it.

**Every request carries a `path`,** and the module invents it: the tab hands
back whatever string you last gave it. A module with one flat roster ignores
the argument entirely. Where the player *is* belongs to the tab, like the
cursor — your answers stay a pure function of `(path, row)` with no state on
your side.

**Register it.** A `Service` is found by being declared, but an
`EventHandler` is not — if your mod uses one, add it in MAPINFO:

```
GameInfo { AddEventHandlers = "MyMod_Handler" }
```

## 2. A tab you fully control

Subclass `PDA_Tab`. This binds your archive to ours at compile time, so load
order matters: **the PDA must load first**, or you get `unknown base class`,
which says nothing about load order.

A minimal destination is four overrides:

```zscript
class MyMod_TabRelics : PDA_Tab
{
    override String Label()    { return "RELICS"; }           // "" keeps it off the rail
    override String Icon()     { return "Graphics/myicons/relics.png"; }
    override int    Order()    { return 70; }
    override int    Contexts() { return PDA_Page.CTX_ALL; }

    override void Draw(Font f, double left, double right, double top, double u)
    {
        if (!page) return;

        // `u` is the scale: the page is laid out in a 1080-high design space,
        // so every size you write is `n * u`. Never a raw pixel count.
        page.PText(f, "RELICS", page.cx, top, Font.CR_GRAY, 0.44 * u,
                   true, page.LabelAlpha(page.Reveal(PDA_Page.ROW_STEP)));
    }
}
```

Add input by overriding `NavGrid()`, `Activate()`, `Back()`, `TypedChar()` —
see **How a tab takes input** in `README.md`, and
`pda_classes/integrations/arcade/tabs/` for nine worked ones.

Override `HeaderText()` to put your own line in the device's title bar while
your destination is open; `""` (the default) leaves the page's there.

**Three traps, all of which compile clean:**

- Your art must be referenced by **full path with extension**
  (`"Graphics/myicons/relics.png"`). A bare lump name truncates to 8
  characters and silently resolves to somebody else's file.
- Sizes come from the font's own metrics (`f.GetHeight() * scale`), never a
  constant tuned against one font.
- The rail fits **17 labelled destinations** (`REG_RAIL` sits at y=0 and
  `u <= H/1080`, so `n * TAB_H(62) <= 1080`). The 18th falls off the bottom
  at every resolution at once.

## 3. A SKILLS page

Same `Service` shape, three requests. Your pages live in your repo and appear
when your mod is loaded.

```zscript
class MyMod_GuideEntry : Service
{
    override String GetStringUI(String request, String s, int row,
                                double d, Object o, Name n)
    {
        switch (Name(request))
        {
            case 'guide.for':
                return "skills";            // the ROLE, never a class name
                                            // "" offers it to every host

            case 'guide.entries':
                // TITLE;KEY  or  TITLE;KEY;PARENT - PARENT nests it under
                // another entry's key, which is how a mod keeps its pages
                // under one row of a list everybody writes into.
                return "RELICS;relics"
                       .. "|THE AMBER LENS;lens;relics"
                       .. "|THE IRON KEY;key;relics";

            case 'guide.page':
                return PageFor(s);          // `s` is the KEY
        }
        return "";
    }

    private String PageFor(String key)
    {
        if (key == "lens")
            return "HEAD;THE AMBER LENS"
                   .. "|TEXT;It shows what the dark is hiding."
                   .. "|IMAGE;Graphics/myart/lens.png"
                   .. "|KEYS;USE=+use,DROP=invdrop";

        return "";
    }
}
```

Block types: `HEAD`, `TEXT`, `IMAGE` (full path), `VIDEO` (`.ivf`, looping),
`KEYS` (`LABEL=command,...`, drawn from the **player's own binds**, so a page
never states a default a rebind has made false).

Numbers in prose should be read live from your cvars rather than typed —
a README that states a default goes stale the day the default changes.

## 4. Theming

A skin is **roles**, not colours. Nothing names a colour; everything names a
role and the skin decides what that looks like.

```zscript
class MyMod_Skin : PDA_Skin
{
    static PDA_Skin Amber()
    {
        let s = PDA_Skin.Default();     // always from Default(), never new()

        s.ground    = Color(18, 14, 10);    // the whole-screen ground
        s.chassis   = Color(44, 34, 20);    // the title bar
        s.glass     = Color(12, 9, 6);      // a sunken panel
        s.accent    = Color(232, 170, 60);  // active marker, bright rules
        s.select    = Color(78, 56, 20);    // the selected row, filled
        s.hover     = Color(52, 38, 14);
        s.ink       = Color(248, 238, 220); // body text
        s.cursor    = Color(255, 196, 80);  // the grid cursor, loud on purpose

        return s;
    }
}
```

Hand it to the page by overriding `MakeSkin()` on your own `PDA_Page`
subclass:

```zscript
override PDA_Skin MakeSkin() { return MyMod_Skin.Amber(); }
```

`PDA_Skin.Default()`, `.Brutal()`, `.Station()` and `.Plain()` are worked
examples in `pda_classes/shell/skin.txt` — `Station()` is the one to read, because it
documents *why* each value is what it is.

### Art slots

| Slot | What it replaces |
|---|---|
| `emblem` | the device's mark |
| `iconSuffix` | swaps every rail icon for a variant (`icon.png` → `iconDark.png`) |
| `panelArt` | `PDA_Chrome.Panel`'s border, drawn OVER the fill |
| `plateArt` | the header bar, the whole plate |
| `face` | the device's font |

### Nine-slice PNGs — one file at any size

`panelArt` and `plateArt` are `PDA_NineSlice`. Four insets cut the art into
nine: **corners** draw at a fixed size, **edges** stretch along one axis, the
**centre** on both. One 96×96 PNG is a correct border at 200×80 and at
1400×600, with the same size rivet in its corner.

```zscript
// path, then the left/top/right/bottom insets in SOURCE pixels.
s.SetPanelArt("Graphics/myart/panel.png", 24, 24, 24, 24);
s.SetPlateArt("Graphics/myart/plate.png", 40, 12, 40, 12);
```

It works because this engine has a real source rectangle —
`DTA_SrcX/SrcY/SrcWidth/SrcHeight` normalise against the texture's display
size (`v_draw.cpp:1120-1131`) and become the quad's UVs
(`v_2ddrawer.cpp:458-461`).

**Three constraints on the artwork, all invisible in the file:**

- **An edge cell must be constant along the axis it stretches.** Left and
  right stretch vertically, so every row of them must match; top and bottom
  stretch horizontally, so every column must. Detail lives in the corners,
  which never stretch, or it smears.
- **Insets need a pixel or three of margin.** A supersampled render reduced
  with LANCZOS bleeds across the boundary, and an inset sitting exactly on
  the geometry puts that bleed inside the stretching cell.
- **Opacity bakes in.** A PNG cannot follow a palette, so a border's alpha
  lives in the file — a second skin wanting the same bezel in its own colours
  needs a second file.

A horizontal bar *can* still have a diagonal end even though its right edge
stretches vertically: give it no vertical middle (top and bottom insets each
half the height) so the two right-hand corner cells meet and hold the whole
slant at a fixed width.

**Verify a nine-slice by measuring, never by eye.** Drawn at one panel size,
a nine-slice ignoring its source rect looks perfectly plausible. The test is
the same art at two sizes: ours measured a 17px chamfer on a 1771px panel and
16px on a 115px button — 15.4× apart, 1px different.

---

## 4b. A skin, without depending on us

Answer three requests and the player can wear your theme.

```zscript
class MyMod_Skin : Service
{
    override String GetStringUI(String request, String s, int i, double d,
                                Object o, Name n)
    {
        if (request == "skin.name")  return "MY THEME";   // <= 24 chars
        if (request == "skin.base")  return "station";    // or brutal/plain/""
        if (request == "skin.roles")
            return "accent=ff4040|rule=802020|dim=0.9|deviceName=MY DEVICE";
        return "";
    }
}
```

Then `pda_skin "MY THEME"`. Empty goes back to the consumer's own.

A role is a **name, not a position**, so a skin that sets three of them is
three fields long and keeps everything else from its base. That is also what
lets roles be added here later without breaking yours.

| Type | Value |
|---|---|
| Color | `RRGGBB` or `AARRGGBB` — **six digits means opaque** |
| double | `0.72` |
| int | `20` |
| bool | `1` / `0` |
| String | the text |

The six-digit rule matters: three roles read the colour's packed alpha as a
blend amount, and a tint written with a zero alpha is silently no tint at all.
Here, short means opaque.

### Tune it live, then paste

Do not edit-repack-relaunch to try a colour:

```
set pda_skin_roles "accent=ff4040|rule=802020|dim=0.9"
```

That applies over whatever skin is current, on the next frame, and beats
everything — including a contributed skin, which is what makes tuning one
possible. **The string you arrive at is already what goes in `skin.roles`.**
There is no export step.

---

## 4c. When nothing appears

```
pda_dev 1
```

Every protocol then says what it rejected and why, and each discovery pass
says how many it adopted of how many were offered:

```
PDA  skins (skin.*): adopted 1 of 1 offered
PDA  destinations (pda.*): adopted 0 of 1 offered
PDA  MyMod_Entry  pda.tab -> ";50"
       a destination needs a LABEL. Format is "LABEL;ORDER;CONTEXTS" and
       only LABEL is required.
```

The tally is the useful half: **"0 of 0" and "0 of 1" are different bugs.**
The first is nobody answering — your request string is wrong, or your Service
never loaded. The second is being found and refused, and the line above it
says why.

A picker that nothing claims prints the full set of `pick.for` names on offer
beside the one it was looking for, because that fault is nearly always a near
miss.

---

## 4d. A whole worked example

**`example_service.txt`**, beside this file. One `Service` class, ~150 lines, that
contributes **all three** — a destination, a SKILLS page and a skin — and
names no class of ours.

It ships here as a file to COPY, and `zscript.txt` deliberately does not
include it: it adds no class to this pk3 and nothing in the device knows it
exists. Copy it into your own mod, rename the class, change the three
constants at the top.

It compiles with the PDA absent, which is the point of the whole Service
design and is worth checking once in your own tree:

```
-file YourMod            # alone: compiles, nobody calls it
-file pda -file YourMod  # together: your tab appears
```

---

## 5. The widget library

Everything below lives in `pda_classes/widgets/`. The other four folders are
`shell/` (the device itself), `screens/` (destinations), `range/` (the training
map) and `integrations/` (a destination about another mod). Where a file goes
is a claim about what it depends on — see **The five folders** in `README.md`.

Everything a tab draws with. **Reach for these before writing a draw loop** —
each one already handles the thing that bites: scrolling that follows a cursor,
text that survives a busy background, a clip that gets put back.

All of them are `ui` and all of them take the skin or the font rather than
picking one. Nothing here reads a cvar.

| I need... | Use |
|---|---|
| Text that reads over anything | `PDA_Text.Draw` |
| A grid of cells with a cursor | `PDA_Grid` |
| A vertical list with a scrollbar | `PDA_Grid.CreateList` |
| A region that scrolls | `PDA_Scroll` |
| Page N of M | `PDA_Pager` |
| A row of icon chips | `PDA_Strip` |
| The rail itself, differently | subclass `PDA_Tabs` |
| A monster or weapon, animating | `PDA_SpriteView` |
| One frame, cropped to a box | `PDA_Viewport` |
| "Press [E]" in the player's own binds | `PDA_Keycap` |
| Panels, meters, the header | `PDA_Chrome` |
| Toggles, radios, segmented groups | `PDA_Chrome.Toggle` / `.Radio` / `.Segments` |
| A chevron, or a value that is one of several | `PDA_Chrome.Chevron` / `.ValueWell` |
| Rectangles and splits | `PDA_Rect` |
| The design scale with no layout | `PDA_Layout.Scale` |
| Narrowing the clip | `PDA_Clip` |
| Art that stretches without smearing | `PDA_NineSlice` |
| The turning UAC badge | `PDA_Mark` |

### Text

```zscript
PDA_Text.Draw(f, "SOME TEXT", x, y, Font.CR_WHITE, scl, center, alpha,
              tint, ringScl);

double scl = PDA_Text.Scale(f, 19.5, u);   // "19.5 design units tall"
```

**Always size through `PDA_Text.Scale`, never a bare multiplier.** It converts
a height in design units into a scale for *this* face, so a page keeps its
proportions when a skin swaps the font. A hardcoded `0.30 * u` was tuned
against one face and is a different size on every other.

The outline ring is what makes text legible over the intermission's art. It is
capped at a tenth of the glyph, because a constant ring is a *growing* fraction
of a shrinking letter — at 2.5px it was 20% of a rail label's height and filled
its cancels. `ringScl = 0` turns it off, which is right on an opaque plate.

### Grid

```zscript
grid = PDA_Grid.Create();                  // cells
grid = PDA_Grid.CreateList(rowH);          // one column, full width

// Every frame: the box and the COUNT together.
grid.Layout(left, right, top, floorY, u, count);

for(int i = grid.FirstVisible(); i < grid.LastVisible(); i++)
{
    double cx = grid.CellLeft(i), cy = grid.CellTop(i);
}
```

`Layout` takes the count — there is no separate setter, because a count that
can be set without re-laying out is a count the scroll bounds have not seen.
It calls `FollowCursor` for you and clamps `cursor` into range.

`LastVisible()` is **exclusive** — `i < LastVisible()`, not `<=`. The cursor is
the public field `grid.cursor`.

### Scroll

```zscript
double y = scroll.Begin(x, top, w, h);   // returns the first y to draw at
...draw...
scroll.End(contentHeight);               // tells it how far it may travel
```

`Begin` narrows the clip and `End` puts it back. Between them, draw in
unclipped coordinates starting at the returned `y` — the widget has already
offset it.

`scroll.Restore(at)` puts the view back where a caller remembers it being,
clamped — for a tab that borrows one scroll for two screens and has to come
back to where the player was.

### Keycaps

```zscript
PDA_Keycap.DrawCommand(f, sk, "+use", x, y, u);
double w = PDA_Keycap.WidthForCommand(f, "+use", u);
```

Takes a **command**, not a key. It reads the player's own binds, so a page
never claims `E` to someone who rebound it, and it draws a pad button as the
button rather than as the engine's name for it.

### Chrome

```zscript
PDA_Chrome.Panel(x, y, w, h, u, sk);       // a sunken well for content
PDA_Chrome.Meter(x, y, w, h, sk, frac, fillColor);
double barH = PDA_Chrome.Header(f, x, y, w, u, context, sk);
```

`PDA_Chrome.Draw` is the page's job, not a tab's — a tab draws *into* the glass
the chrome has already laid down.

### Form controls

```zscript
PDA_Chrome.Toggle(x, y, w, h, sk, on, grey);          // two states, no names
PDA_Chrome.Radio(x, y, d, sk, on, grey);              // one mark, for rows
PDA_Chrome.Segments(f, x, y, w, h, sk, labels, active, grey, scl);
PDA_Chrome.ValueWell(f, x, y, w, h, sk, value, grey, scl);
PDA_Chrome.Chevron(x, y, h, col, alpha, u, back);

int seg = PDA_Chrome.SegmentAt(x, w, n, mx);          // -1 when outside
```

**Pick the shape from the number of choices.** Two states that read as an
on/off pair are a `Toggle`; a handful of *named* ones are `Segments`, which is
a radio group on one row; a long list is a `ValueWell`, which keeps the word
and only adds the affordance. `PDA_TabSettings.ShapeOf` is the worked version
of exactly that rule.

**`Segments` and `SegmentAt` share their arithmetic**, so a click cannot land
on a segment the player cannot see — the same bargain the slider's meter makes
with its grab. Pass the pointer's absolute x.

**All geometry, no glyphs.** A framework does not own the font, so a mark that
is a letter is a mark that can render as nothing — which is how every submenu
in the settings tab once looked like a setting with no value. The two that take
a `Font` take it for the *consumer's own labels*, never for a mark.

### Geometry

```zscript
PDA_Rect r = PDA_Rect.Make(x, y, w, h);
PDA_Rect top, rest;
[top, rest] = r.SplitTop(40 * u);          // also Bottom / Left / Right
if(r.Contains(mx, my)) ...

double u = PDA_Layout.Scale(W, H);         // when you have no PDA_Layout
```

**Split rather than compute.** Four rectangles derived from one parent cannot
drift apart; four sets of arithmetic can, and did.

### Clipping

```zscript
int ox, oy, ow, oh;
[ox, oy, ow, oh] = PDA_Clip.Push(box.x, box.y, box.w, box.h);
...draw...
PDA_Clip.Pop(ox, oy, ow, oh);
```

**Never `Screen.ClearClipRect` to finish.** Clear means "draw anywhere", and
whatever clipped *you* loses its clip for the rest of the frame. `Pop` restores
what was there — including restoring *no* clip, which is the case the raw form
gets wrong. `Save`/`Narrow` are the two halves, for a caller that narrows only
sometimes.

### Sprite previews

```zscript
view = PDA_SpriteView.Create();

view.Show(cls);                  // null to blank it; walks the state chains
view.Tick();

if(view.Live())
{
    double h = view.FitHeight(w, maxH);
    view.Draw(x, y, w, h, alpha);
    String phase = view.PhaseName();   // "MELEE", "PAIN" - what it is doing
}
```

It anchors **centre-bottom**, so a tall monster and a short one stand on the
same line instead of floating at different heights.

`PDA_WeaponView` and `PDA_LabelView` are subclasses that know about weapon
sprites and labelled variants. For a cropped window onto one frame rather than
a fitted whole, use `PDA_Viewport.DrawView(box, view, crop, alpha, rotation)`.

---

## 6. House rules

The four the audit enforces (`tools/audit_discipline.py`), and why each exists.

**Colour comes from the skin.** No `Color(...)` and no `0xRRGGBB` outside
`skin.txt`. A literal anywhere else is a surface that cannot be reskinned, and
the device ships four skins. The one standing exception is the controller
button colours in `keycap.txt` — a green A is a fact about the hardware.

**The page owns the font.** `PDA_Page` resolves one face and threads it as
`Font f`. Do not name `smallfont`. The exceptions are all places where the
choice *is* the decision and each says so in the source — notably save titles,
which are whatever the player typed and so cannot go through an uppercase-only
face.

**One canvas.** `PDA_Layout` declares `DESIGN_W`/`DESIGN_H`. It lived in four
places once, and the fourth had quietly drifted to a height-only scale that
disagreed with the other three at any aspect but 16:9.

**Clip through `PDA_Clip`.** See above.

Run them with:

```
python tools/audit_discipline.py
python tools/audit_case_collisions.py
```

The second one matters more than it looks: ZScript identifiers are
case-insensitive, so a field `grid` and a method `Grid()` in one class is a
hard compile error that names the identifier without explaining why.

---

## Checking it worked

Compiling is not working. `-norun` proves the archive **loads**:

```bash
"Source Ports/UZDoom 5.0.3/uzdoom.exe" -iwad "Source Ports/DOOM2.WAD" \
  -file "Addons/CUSTOM/pda" -file "Addons/CUSTOM/<your mod>" \
  -norun -nosound -config "E:/tmp/scratch.ini" -stdout
```

Exit **57** clean, **127** script errors with file and line. A directory
loads directly, so there is no repackaging between iterations — **but the
player runs the pk3**, so repack before asking anyone to look.

A destination that compiles can still be invisible, because a tab is found by
being *declared*. The cheap check is a throwaway `StaticEventHandler` that
asks the same question `PDA_Page` does:

```zscript
for (int i = 0; i < AllClasses.Size(); i++)
{
    class<PDA_Tab> t = (class<PDA_Tab>)(AllClasses[i]);
    if (!t) continue;

    let d = PDA_Tab(new(t));
    if (d && d.Label().Length() > 0)
        Console.Printf("RAIL %-12s order=%d", d.Label(), d.Order());
}
```

Run it with `-stdout` redirected to a file; `Console.Printf` from a live
session is captured there.
