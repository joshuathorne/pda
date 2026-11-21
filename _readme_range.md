## The training range

A map for practising, reachable from *Parry and Cancel → Enter The
Training Range*. It drops you straight in; the sparring-partner grid opens as
you arrive.

- **Pick a partner from the grid** — every monster in the game that throws
  something catchable, drawn as its own sprite, because you recognise a
  cacodemon instantly and `PB_SpecialCacoDemonBall1` not at all.
- **Two modes.** *Parry* stands the partner on the firing line and has it
  shoot at you. *Cancel* stands it in reach so you can practise the windup.
- **The pedestal** beside you reopens the grid whenever you like — walk up
  and press use.
- **A drill** fires shots at you on a timer at a speed and distance you set,
  with range bands marked at 128, 256 and 384 units.

You cannot die here; the range gives you buddha on arrival. Dying to a drill
teaches nothing and a player watching their health is not watching the shot.

### The room

A lit deck under open sky, with the ground dropping away past its edge. It was
a corridor — one lane walled in `STARTAN3` under a 192 ceiling, which read as
a brown wooden tunnel for a screen whose whole job is to be an instrument.

The whole map is **generated**: `tools/make_range.py` writes UDMF straight into
`maps/PARRYRNG.wad`, with no node builder, because GZDoom builds nodes for UDMF
at load. Geometry is a grid of cells — every x boundary crosses every y
boundary, each cell becomes a sector, and what a cell *is* (deck, band, bay,
plinth, void) falls out of where it sits. Adding a feature is adding a
boundary.

The surfaces are generated too, by `tools/make_rangetex.py`: a grid deck,
emissive band strips, trim, panel, the void floor, the plinth's button face and
the sky. **The mod brings its own** rather than borrowing the IWAD's or Project
Brutality's, so the room looks the same on any stack and depends on neither.
The outer edge is `Line_Horizon` (special 9), so the void runs out to meet the
sky instead of ending in a wall.

`tools/build_plinth.py` is gone. It patched the finished wad afterwards and
pointed at `Addons/CUSTOM/parry/maps/` — a directory that does not exist, so it
had been dead for some time without anything noticing. One builder now.

**The coordinate contract is checked.** `pda_classes/range/range.zs` hardcodes the player
start, the pen's 35 slots, the plinth and the pedestal hook, and the generator
builds the room that has to contain them — the same numbers in two places.
`make_range.py` now verifies every one of them against the room it just built
and fails the build rather than shipping a pen that spawns monsters inside a
wall.

