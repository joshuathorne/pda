# The PDA

A tabbed console UI for Doom mods. Widgets, chrome, and a save/load screen that
is genuinely better than the stock one — and a seam for other mods to hang
their own screens on.

It does nothing on its own. It is a framework that other mods draw with.

## Install

**Load it BEFORE any mod that uses it.**

```
uzdoom.exe -iwad DOOM2.WAD -file pda.pk3 joshs_arcade_doom.pk3
```

This is not a preference. ZScript resolves a base class only against archives
that are already loaded, so a consumer loaded first fails with:

```
Class CSH_ProgressPanel has unknown base class PDA_Grid
```

— an error that says nothing about load order. Measured, not assumed.

- **Source of truth:** `Addons/CUSTOM/pda/`
- **Shipped build:** `Addons/GAMEPLAY/pda.pk3` — repack with
  `python tools/pack.py Addons/CUSTOM/pda Addons/GAMEPLAY/pda.pk3`
- **Needs:** GZDoom 4.12 or newer, or any recent fork (UZDoom, VKDoom).
  Verified against 4.12.2 through UZDoom 5.0.3 — see the arcade mod's
  `tools/port_matrix.ps1`.

## What is in it

| Class | What it owns |
|---|---|
| `PDA_Grid` | Layout, cursor, scroll, hit-test. A 2D sprite grid, or a 1-column list via `CreateList` |
| `PDA_Tabs` | The vertical rail |
| `PDA_Chrome` | Scanlines, chassis, the UAC header, flares, the transition, sunken panels |
| `PDA_Text` / `PDA_TextDraw` | Outlined text, which is what makes one font readable over the level behind it |
| `PDA_SavePanel` | Save and load, on `SavegameManager` |
| `PDA_Bridge` | The engine figures a menu cannot reach |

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

**It cannot write a save outside a level.** `G_SaveGame` requires
`gamestate == GS_LEVEL` and otherwise writes nothing, printing to a console
nobody reads. The panel asks the same question the engine does and says so on
screen; the list, the thumbnails and the comments still work.

## Credits

Written for Josh's Arcade Doom and split out when a second mod wanted it.
