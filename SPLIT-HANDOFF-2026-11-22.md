# Arcade Doom and the PDA, split — record, 2026-11-22

**The split is DONE except the player's launcher** (§7). Both archives load
alone, both are packed, the full stack is at its 9-error baseline, and the
device was photographed working across the boundary.

Read `HANDOFF-2026-11-22.md` beside this for everything else about these two
mods. `CLAUDE.md` in `joshs_arcade_doom` binds the work. `pack.py` ships only
`README.md` and `DEVELOPING.md`, so this file does not go into the build.

---

## 1. What it was, measured

**`joshs_arcade_doom` did not load without `pda.pk3`.** Loading the source
alone: **159 errors**, five of them unknown base classes and the rest the
cascade from those — every `override` in a class whose base never resolved.

The player chose: no bridge archive. The screens move INTO the PDA as an
integration, and the arcade keeps a small end screen of its own so it is still
a complete mod on its own.

## 2. What it is now, measured

| | |
|---|---|
| `joshs_arcade_doom.pk3` alone | **0 script errors** |
| `pda.pk3` alone | **0 script errors** |
| both, source and pk3 | 0 |
| the full 31-file stack | **9** — PB's own `"translation" line 1` plus 8 droplets. The documented baseline, unchanged |
| `audit_dependencies` | green, and it now catches the class of bug it used to miss (§5) |
| every other audit, both mods | green. `audit_statscreen_bounds` is back to its own pre-existing `tabnewgame.txt has no const LIST_FRAC`; `audit_comments` is at +0 for both mods and still +20 on `temporal`, which is neither of these |

**17 files and 7,912 lines moved** into `pda/pda_classes/integrations/arcade/`
— the nine destinations under `tabs/`, the results page, the main-menu gate,
the ARMORY board, the save stamp, the status screen, and the four data
readers. 43 files stay in the arcade.

## 3. The two things the plan had wrong

### `species.txt` could not move, and the audit could not see why

The earlier plan listed it among four "move free" readers. That verdict was
reached per CLASS — `CSH_Roster` — and the file carries **three**. The other
two are `CSH_Species`, which `score.txt:3290` calls on **every kill** to name
the tally, and `CSH_Tiers`, which `CSH_Roster` needs.

So the naming is wanted on both sides: the arcade writes the tally with it,
and the bestiary joins its unmet-species shelf to that tally with it. Move it
and the arcade stops loading alone; leave it and the PDA does.

**It stays in the arcade, and the shelf asks for the answer.**
`CSH_RosterService` publishes the whole built roster as one packed table over
the engine's `Service` channel, matched by string; `PDA_ArcRoster` reads it
through `PDA_Table.Parse`. Neither archive names a class of the other's, the
walk stays where the naming rule lives, and nothing is duplicated.

The bestiary tab's own rewire was **two lines** — the field's type and its
`Create()` — because `PDA_ArcRoster` carries the same seven accessor names
`CSH_Roster` had.

`species.txt` also had two `PDA_SpriteFrame.FromClass` calls from the earlier
rewire. Those went back to the arcade's own `CSH_TallyArt.FromClass`, which
has the identical signature and is what `PDA_SpriteFrame` was ported from.

### The enum terminators

`CSH_EL_COUNT` and `CSH_ZONE_COUNT` are bare identifiers in four of the moved
tabs, and a class scan does not see an enum. `PDA_ArcData` already carried
copies of both enums; they just lacked the terminator. Added, same bases and
same order, with a note saying why they must agree.

## 4. The gates — 5 of 7, not 8

`PDA_Tab.Listed()` decides whether a destination is on the rail at all. The
plan said eight; there are **seven destinations**, because `CSH_Tab` and
`CSH_TabPanel` are bases and `PDA_Page` already drops anything whose `Label()`
is empty (`shell/page.txt:287`).

**Gated on `PDA_ArcData.Present()`**: THIS MAP, PROGRESS, ARMORY, EQUIPMENT,
BESTIARY. Each is about the arcade's figures. PROGRESS keeps its own
`Rows() > 0` check behind the new one.

**Deliberately NOT gated**: SKILLS and QUIT, on what their own headers say.

- SKILLS *"supplies NONE of its own"* entries — `PDA_Guide.Discover` walks
  `Service`, so it is where the parry mod and the thermal imager put their
  pages. Gating it on the arcade would hide theirs with it.
- QUIT is the page's only exit at the title: `CSH_ResultsPage.Leave` returns
  true there, and quit.txt's header says in terms that *"taking the back door
  away without putting the front one in is a trap"*.

**The cost, stated**: both draw their rail icon from
`Graphics/cshicon/csh_tab_*.png`, which is in the arcade's pk3. On a PDA-only
stack they are label-only rows. That is a configuration nobody runs today —
before the split, `pda.pk3` alone had no page to open at all, `CSH_ResultsPage`
being the only `PDA_Page` anywhere — so it is worth knowing rather than
fixing. **If you would rather have the arcade's rail be all-or-nothing, it is
one `Listed()` line each.**

## 5. The audit gap this found, now closed

`audit_dependencies` matched five patterns, none of which has punctuation for a
**static call**: `PDA_SpriteFrame.FromClass(c)` is an identifier and a dot, and
it binds at compile time exactly like an inheritance. Two sat in `species.txt`
while the audit read green and the mod would not load.

It now finds them by **subtraction** — every capitalised identifier used as a
static receiver, minus every identifier in the engine's ZScript and every name
this mod declares. Both exclusion sets are parsed, not hand-kept, which is the
file's own stated philosophy.

Receipt: with one call put back it reports
`csh_classes/species.txt :190 static call -> PDA_SpriteFrame`, and with the
tree as it stands it reports nothing. **Zero false positives** — the first
draft had ten, all engine globals (`AllActorClasses`, `Pos`, `Super`) or the
mod's own const arrays (`FISTS`, `TYPES`), which is what the two sets remove.

What it still cannot see: a foreign class whose name is also a word in the
engine's ZScript. That is the price of a parsed exclusion list, and the right
trade — the names this is about are mod-prefixed.

## 6. `statscreen_single` decides the load order, and it is backwards today

Verified first-hand, not inherited: `G_ParseMapInfo` walks lumps with
`FindLumpMulti` in load order (`g_mapinfo.cpp:2700-2790`) and
`GAMEINFOKEY_STRING` is a plain `gameinfo.key = sc.String` (`gi.cpp:170-175`).
**Last archive to name one wins.** ZScript cannot read the settled value —
`GameInfoStruct` in `doombase.zs` does not declare the field — so this was
measured by driving a real map to a real intermission and photographing it.

| order | what came up |
|---|---|
| pda, then arcade (**today's**) | the **phantom** — stock Doom plus `SCORE 41228 GRADE OMEGA / CHAIN X38 STYLE 1`, and `Diagnose()` printed *"the plain end screen is showing with a device installed - load pda.pk3 AFTER joshs_arcade_doom.pk3"* |
| arcade, then pda | the **device**, complete — rail, THIS MAP at 38821, the 19-cell kill grid with live sprites, SET TOTAL / MAPS / BEST / AVERAGE, FLAWLESS, the damage-source bar |

The second is the whole integration proven live: PDA-resident screens reading
the arcade's cvars, `PDA_ArcData`'s rank ladder, and the roster drawing
sprites over the Service.

`E:/tmp/stack_files.ps1` has been swapped, so every harness run uses the right
order. **The player's launcher has not** — see §7.

## 7. The one step left — THE PLAYER'S, and they said leave it

Asked on 2026-11-22; the answer was **leave my launcher alone**. So it is
written out here instead and nothing in `roms/` was touched. Until it is made,
the phantom end screen comes up instead of the device and the console says why
on the first intermission.

`roms/Project Brutality.zdl`, lines 16-20. Move `pda.pk3` down past
`joshs_arcade_doom.pk3` and renumber the three keys between:

```
  BEFORE                                   AFTER
  file11=...GAMEPLAY/pda.pk3               file11=...GAMEPLAY/satans_recall.pk3
  file12=...GAMEPLAY/satans_recall.pk3     file12=...GAMEPLAY/temporal_teleportation.pk3
  file13=...GAMEPLAY/temporal_telep....    file13=...GAMEPLAY/joshs_arcade_doom.pk3
  file14=...GAMEPLAY/joshs_arcade_doom     file14=...GAMEPLAY/pda.pk3
  file15=...GAMEPLAY/parry_cancel.pk3      file15=...GAMEPLAY/parry_cancel.pk3   (unchanged)
```

Nothing else moves, and nothing else is affected:

- **ZScript does not care.** Classes resolve globally once every archive is
  loaded, and neither of these two names a class of the other's any more.
- **Nothing loading between them binds the PDA.** Checked, not assumed:
  `satans_recall`, `temporal_teleportation` and `parry_cancel` mention
  `PDA_Guide` in COMMENTS only — all three reach the device through `Service`,
  which is a runtime lookup by string. `thermal` names nothing of the PDA's at
  all.
- **No lump collisions** between the two archives, per the audits.
- Both pk3s load alone, and the full stack compiles at its 9-error baseline,
  in **either** order. Only which end screen appears changes.

In ZDL itself this is selecting `pda.pk3` in the file list and moving it down
three places; the file above is what that writes.

## 8. What this cost

- **`pda.pk3` grew by ~7,900 lines** and is majority arcade integration. The
  trade the player accepted.
- **The arcade loses its device.** Alone it is scoring, callouts, the HUD, the
  records and the phantom's four figures — no tabs, no roster, no board.
- **Four small lookups live in two places**: the hit zones, the elements,
  their two counts, and the rank ladder, in `CSH_Records`/`hitlocation.txt`/
  `elements.txt` and again in `PDA_ArcData`. Nothing enforces agreement. The
  rank ladder already caught one divergence during the earlier rewire (a
  ported `1 E, 0 F` against a real ladder with no E), so this is a live risk,
  not a theoretical one. **A gate for it is the obvious next piece of work.**
- **The cvar schema replaces a compiler-enforced contract.** `csh_defaults.txt`
  and the audits manage that class of risk; it is still a downgrade.

## 9. Harness

| script | what |
|---|---|
| `E:/tmp/compile.ps1` | the `-norun` loop that cannot hang; photographs the fatal dialog |
| `E:/tmp/stack_files.ps1` | the one copy of the stack order, `-Mode src\|pk3` |
| `E:/tmp/order_shot.ps1` | drives the full stack to a real intermission and photographs it. `-PdaLast` swaps the order without touching the launcher |
| `E:/tmp/solo_probe/` | kills the monsters with the player as source, then `Level.ExitLevel` |
| `E:/tmp/split_plan.py` | the two-way check: does either archive name a class whose file is in the other |
| `E:/tmp/check_includes.py` | every `#include` resolves and every source file is included, both mods |
| `E:/tmp/essay_count.py` | essay lines per file, by `audit_comments`' own rule |

`E:/tmp/build_solo.py` is **deleted** — it stripped the coupled files out of
the arcade, and the arcade is clean now.

**`E:/tmp` holds an `inspect.py`** that shadows the stdlib for any script
living there. Every tool above drops its own directory from `sys.path` before
importing anything; copy that preamble into anything new.
