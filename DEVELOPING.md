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
| A different look | subclass `PDA_Skin`, override `MakeSkin()` | yes, hard |

`Service` is an **engine** class (`engine/service.zs`), present in every
GZDoom. A mod that goes that route binds to nothing of ours: with no PDA
loaded nobody calls it and it costs one allocation at startup.

---

## 1. A tab, without depending on us

Declare a `Service` and answer string requests. `PDA_ModuleTab` builds the
destination — grid, cursor, card, preview pane — from what you say.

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
            case 'pda.tab':    return "RELICS;70;7";  // LABEL;ORDER;CONTEXTS
            case 'pda.head':   return "WHAT YOU HAVE FOUND";
            case 'pda.row':    return RowFor(row);
            case 'pda.card':   return "a line|another";
            case 'pda.art':    return "";             // "path|path|..."
            case 'pda.layout': return "";             // "LIST", else a grid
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
see **How a tab takes input** in `README.md`, and `csh_classes/tabs/` in
Arcade Doom for worked ones.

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
                return "CSH_TabSkills";     // "" offers it to every host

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
examples in `zscript/skin.txt` — `Station()` is the one to read, because it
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
