# Loadout system — handoff, 2026-11-20

Written before a context compaction. `CLAUDE.md` in `joshs_arcade_doom` binds
this work; `DEVELOPING.md` beside this file is the framework reference. Read
both. What follows is what will otherwise have to be re-derived, and it was
expensive to derive.

**`pack.py` skips any `.md` that is not README/DEVELOPING, so this file does
not ship.**

---

## 1. What exists

Two surfaces, deliberately separate: you DEFINE sets in one place and CHOOSE
one in another.

| File | What |
|---|---|
| `pda_classes/screens/tabloadout.txt` | **LOADOUT tab**, rail order 6. Sets on the left, that set's contents on the right. |
| `pda_classes/screens/tabnewgame.txt` | **NEW GAME**, with the LOADOUT chooser column stacked under DIFFICULTY. |
| `pda_classes/shell/loadoutsets.txt` | `PDA_LoadoutSets` — the library. Data scope, parsed on demand. |
| `pda_classes/shell/loadoutroster.txt` | `PDA_LoadoutRoster` — what a set may name, and the default-set derivation. `ui`. |
| `pda_classes/shell/newgamegrants.txt` | `PDA_NewGameGrants` — the apply layer. `StaticEventHandler`. |
| `graphics/pdaicon/pda_tab_loadout*.png` | 4 variants, generated. See §6. |

### Cvars

```
pda_loadout           nosave   ";"-separated class names — the ACTIVE list
pda_loadout_strip     nosave   bool — the active list is the WHOLE kit
pda_loadout_sets      nosave   the library; format below
pda_loadout_seeded    nosave   bool — the three defaults have been written
pda_newgame_grants    nosave   the START WITH bits (archived, see §5)
pda_loadout_hardcore  server   bool — THIS RUN has no weapon pickups
```

`nosave` is CVAR_CONFIG_ONLY: archived, out of savegames, off the wire.
**`pda_loadout_hardcore` is deliberately the one exception** — see §5a.

The library's record is

```
NAME;STRIP;CLASS,CLASS;HARD;DOOM
```

Nesting is the framework's house rule: `|` records, `;` fields, `,` inside a
field. **The two flags are APPENDED, after the class list**, and that is what
makes an old three-field library readable — a reader expecting them in the
middle would take the class list for a flag and drop every set the player
owns. Measured: a `OLDSET;1;PB_Fists` record reads back with both flags off.

`PDA_LoadoutSets.ActivateAt` is the ONLY place the two separator formats meet
— it converts `,` to `;` when copying a set into `pda_loadout`.

**Parse partitions, Doom defaults first**, in two passes over the same
records, which is a stable partition. That is the only place grouping
happens: both screens index this object, so an order either applied for
itself would make row 3 a different set depending on which screen asked.

---

## 2. When the loadout applies — MEASURED, do not re-reason

`E:/tmp/ldprobe` + `E:/tmp/ld_e2e.ps1`, eight runs, UZDoom 5.0.3:

```
transition                    NewGame  PlayerSpawned  PlayerRespawned  Died
new game / `map`                 y          y               -           -
normal level progression         -          y               -           -
death -> level restart           y          y               -           y
death -> autoload backup save    -          -               y           y
death -> respawn in place        -          -               y           y
manual `load`                    -          -               -           -
```

Three facts carry the whole design:

- **`NewGame` is the only column that separates a run starting from a level
  loading**, and it reaches the STATIC manager alone (`g_level.cpp:1447`) —
  which is why `PDA_NewGameGrants` is a `StaticEventHandler`. A plain
  `EventHandler` is also rebuilt per level and could not hold `equipped`.
- **`PlayerRespawned` carries no `savegamerestore` guard where
  `PlayerSpawned` has one** (`p_mobj.cpp:5785-5811`), so a reborn player
  spawning inside an autoload still raises it. Between them they cover every
  death.
- **A manual load raises neither**, and the save already holds the gear. That
  correctness is the engine's, not a guard we keep.

The rule: `NewGame` clears `equipped`; `PlayerDied` sets `died`; a spawn
equips when either says so. `WorldLoaded` with `IsSaveGame` sets `equipped`
so a mid-campaign load does not re-equip on the next map.

**Other measured engine facts:**

- `BackupSaveName` is set by ANY successful save or load (`g_game.cpp:2490`,
  `:2179`) and cleared only by `G_NewInit` (`g_level.cpp:502`). So which death
  branch you get depends on whether you have ever saved.
- **A StaticEventHandler's play fields do NOT survive into a savegame.**
  Measured across two processes: saved at `spawns=3`, a fresh process loading
  that save read `spawns=0`. `PDA_SaveStampHandler`'s header claims otherwise
  and is wrong — see §7.
- Static handlers ARE created once at program start (`info.cpp:414`) and
  survive `G_InitNew`, so their fields hold across map changes and the
  death-restart within one session.

---

## 3. PB's helmet intro — the two bugs it caused, and the fix

Applying a loadout changes which weapon is selected. PB re-enters its
helmet-on-head intro on EVERY weapon select until `IntroductionSequence` is
held (`PB_RespectIfNeeded`, `BaseWeapon_Functions.zsc:2764-2775`). That select
lands one tic AFTER `PBHandler.PlayerEntered` has run its
`SetInventory("PB_NoEffectInvul", 0)` (`PBHandler.zc:192`), so:

- the intro granted invulnerability with nothing left to take it back — the
  player was invulnerable for its whole 207 tics with `player.cheats` clean,
  so nothing on screen said why;
- and stripping the weapon the animation was running on orphaned the state
  chain, so the `A_TakeInventory` block that ends it
  (`BaseWeapon.zc:340-346`) never ran and `CantDoAction` stuck forever.

**Fix, in `GiveLoadout`:** give PB its own `IntroductionSequence` token, then
`ClearIntro()` the five tokens the orphaned animation would have cleared
(`PB_NoEffectInvul`, `CantDoAction`, `DoingHelmetAnim`, `sae_extcam`,
`sae_deathcam`). All by name, skipped when absent.

Measured after: `inv=0 intro=1 cant=0 anim=0` from t=0 and stable; control
(no loadout) `inv=0 intro=0 cant=1 anim=1` until t=207.

**With `pb_NoHelmetAnimation true` the bug cannot occur** (`shouldHelmet` is
false), and the fix measures as an exact no-op there. The cvar is PB's,
`server bool`, default **false**.

### Other apply-layer decisions

- **Give first, then strip.** `StripExcept` runs after the gives so the player
  is never weaponless.
- **The strip walk holds the node BEFORE**, the shape `ClearInventory` uses
  (`inventory_util.zs:316-340`) and for its stated reason: destroying a weapon
  destroys its SISTER, so a cached `next` can already be gone. PB gives nearly
  every gun an akimbo sister.
- **`ClearInventory` is the wrong call** here: it skips `+UNDROPPABLE` /
  `+UNCLEARABLE`, and PB's whole ammo base carries `+UNDROPPABLE`.
- **Ammo is filled per given weapon** (`FillFor`), not globally. `FillAmmo`
  on every death made a loadout indistinguishable from infinite ammo.

---

## 4. Default sets — derivation

Seeded ONCE into the library as real, editable sets (`SeedDefaults`), guarded
by `pda_loadout_seeded` so deleting all three sticks.

Derived by **SelectionOrder, not slot position** — measured, and position was
wrong on both counts (PB's slot 1 is Axe/Chainsaw/Fists; slot 4 opens with the
Zorch Rifle):

| | rule | PB | vanilla |
|---|---|---|---|
| melee | slot 1, **highest** SelectionOrder | `PB_Fists` (3700) | `Fist` (3700) |
| sidearm | slot 2, **lowest** | `PB_Pistol` | `Pistol` |
| rifle | slot 4, **lowest** | `PB_DMR` (0) | `Chaingun` |

The rule independently lands on PB's own `Player.StartItem` list. Sets are
FISTS / PISTOL / RIFLE, all strip-on, all marked `builtin`.

**`SeedDefaults` used to mark itself done BEFORE checking it had a slot
table.** On a stack with no title map there is no pawn until a level loads,
so opening NEW GAME at the title set the flag, derived nothing, and lost the
three defaults permanently — the chooser then hid itself for want of
anything to choose. Measured on a bare DOOM.WAD. The flag is now set after
the check.

**A library written before the `builtin` flag existed is migrated once** by
`MarkOld()`, which marks the sets named FISTS/PISTOL/RIFLE. Its own state is
the data: the pass runs only while nothing in the library is marked, which
is true exactly once. Measured on a four-set pre-flag library — the three
moved to the top in order and the custom set kept its contents and its place
below the boundary.

The flag is a label and a sort key. A default stays editable, renameable and
deletable, because a row that behaves differently from the row under it is a
second set of rules to learn for no gain.

**The roster** is the player class's own slot table, read from `ui` and
measured readable at the TITLE SCREEN (29 weapons under PB, identical
in-level). A `Weapon` class walk answers 109 on the same stack and is useless.
Plus PB's `PB_UpgradeItem` family — **7 on the shipped staging pk3, 8 in the
repo**; `PB_M1PlasmaPickup` exists only in the repo. Total 36 rows + 1 mode
row.

---

## 5. START WITH — what changed

Five rows now: GOD MODE, ALL WEAPONS, PB WEAPON UPGRADES, BACKPACK, INFINITE
AMMO. ALL KEYS / BUDDHA / FULL ARMOR / NO MONSTERS were removed along with
everything behind them (`GiveKeys`, the armour lookup, the buddha line).

**Bit values were NOT repacked.** `pda_newgame_grants` is archived, so the
player's switches already sit in their ini as this pattern; renumbering would
silently hand them a different set. Surviving bits keep 1/2/4/32; 8, 16 and 64
are retired and read as nothing. Row indices are presentation and renumber
freely.

INFINITE AMMO is a **rule**: it writes `sv_infiniteammo` the instant Enter
lands on the row, before LAUNCH. `dmflags` is not archived, so it does not
survive a restart and leaves no evidence in the ini afterwards.

---

## 5a. HARDCORE — no weapon pickups, and why it is built the way it is

**No engine flag will do it.** `DF_NO_COOP_WEAPON_SPAWN` (`sv_noweaponspawn`)
is the only candidate and `p_mobj.cpp:6068` gates it on
`multiplayer && !deathmatch`, so it does nothing in single player.
`DF_NO_ITEMS` is broader than weapons.

**`CheckReplacement` cannot do it either.** The handoff's own earlier plan
said to return null from it; that is wrong. `info.cpp:621-624` reads

```cpp
if (Level && Level->localEventManager->CheckReplacement(this, &Replacement))
    return Replacement ? Replacement : this;
```

so a null replacement spawns the ORIGINAL. The hook can only substitute, and
substituting a weapon with a dummy breaks any mod that casts the result of
its own `Spawn`.

### The two halves, and why both are load-bearing

| half | what it catches |
|---|---|
| `WorldLoaded` → `SweepWeapons()` | the weapons the MAP placed |
| `WorldThingSpawned` → `Destroy()` | everything that appears later |

Measured on DOOM2 MAP01 under PB, hardcore on: the sweep removed **1**, and
the control (hardcore off) counted **3** on the floor at t=5. The other two
are PB spawners resolving on the first tic. Neither half alone is enough.

The sweep exists because **map things get their `PostBeginPlay` from the
level's first tic, not from the setup that spawned them** — the engine calls
it nowhere else (`dthinker.cpp:600-610`) — so `WorldThingSpawned` for a
weapon on the floor arrives *after* `WorldLoaded`, and a player standing on
one at t=0 could already have taken it.

### `owner` is the discriminator, and it is the only one that works

`GiveInventoryType` SPAWNS the item and offers it in the same breath
(`p_mobj.cpp:774-787`), so the loadout's own weapons pass through
`WorldThingSpawned` too. They survive because that event is deferred to the
fresh-thinker pass: by the time it fires the player already owns them.

**A flag set around the grant would protect nothing** — it would be false
again a tic before the event arrived. Measured: `floor=0 owned=2 held:
PB_Pistol PB_Fists` at t=5, 35 and 140 with hardcore on.

### Why the cvar is `server`

It is the one part of a loadout that must still be true in a game loaded a
week later. CVAR_SERVERINFO is the only scope a savegame carries
(`C_SerializeCVars` takes SERVERINFO and excludes `CVAR_CONFIG_ONLY`,
`g_game.cpp:1980`). **Measured end to end**: saved on a hardcore run, set the
cvar to 0, loaded the save → it read 1 again.

The cost is that a write to a serverinfo cvar travels on the net command
stream (`D_SendServerInfoChange`, `d_netinfo.cpp:654`) and lands a tic or two
late. That is why `ArmedIndex()` does NOT compare it — asking would answer
"no set armed" for the frames after a launch — and it is a second reason the
`WorldLoaded` sweep exists.

### What the rule actually is: NO NEW WEAPONS, not "no weapon pickups"

**A gun the player already holds is left on the floor**, because that one is
ammo. Without this the rule starves PB rather than making it hard.

Measured on MAP01, five summoned zombies killed: **13 weapons dropped** — 4
`PB_Pistol`, 5 `PB_DMR`, 2 `PB_Shotgun`, 3 `PB_Minigun`. PB's guns ARE its
ammo economy. With the exemption, the 4 pistols (the loadout's own sidearm)
survive and the other 9 do not.

And measured to pay: with the player's magazines emptied first, one dropped
pistol returned `PB_LowCalMag` 0 → 10 and was consumed. **With them full the
pickup is REFUSED** and the gun stays on the floor — the engine's own rule
for a weapon you already own (`Weapon::PickupForAmmo`). A first reading of
`took=0` was mistaken for "it pays nothing".

The test is `Holds()`: `players[consoleplayer].mo.FindInventory(w.GetClass())`.
It is asked in both halves, and the sweep can ask it because `PlayerSpawned`
runs before `WorldLoaded`, so the kit is already in hand.

Ammo, armour, health and PB's upgrade pickups are untouched. An upgrade is
not a weapon.

**It is per weapon CLASS, not all-or-nothing.** Measured side by side on
MAP01, same cfg, loadout `PB_Fists;PB_Pistol`, map monsters killed then three
summoned `PB_ZombieMan` killed:

```
                t=200 (map cleared)              t=420 (+3 summoned)
control   10: Shotgun RocketLauncher Axe     13: the same +3 DMR(drop)
              +3 Pistol(drop) +4 DMR(drop)
hardcore   4: Pistol(drop) x4                 4: unchanged
```

So a monster that was carrying a gun the player holds leaves it; every other
monster leaves no gun at all. Non-weapon drops are untouched by construction
— the hook tests `Weapon(e.Thing)` and returns otherwise.

**PB randomises a zombieman into variants, and they carry different guns.**
The three summoned `PB_ZombieMan` dropped DMRs, not pistols — which is why
the hardcore arm showed no increase and briefly looked broken. Only the
control said what had actually dropped.

**A run that drops nothing reads exactly like a broken exemption.** An
earlier run reported `floorweapons=0` and was taken as the exemption failing;
it had no drops at all. The per-spawn `holds=` readout and the control are
what settled both of these — print the decision, not just the outcome, and
never read a suppression result without its control.

**There is NO flicker, and the note that used to stand here was wrong.**
It reasoned that `WorldThingSpawned` is deferred to the fresh thinker pass,
taken to mean the next tic. It does not mean that:
`FThinkerCollection::RunThinkers` ticks the main lists and then loops the
FRESH lists *in the same tic* until no new thinkers appear
(`dthinker.cpp:101-115`, "Keep ticking the fresh thinkers until there are no
new ones"). A weapon dropped during a monster's death therefore runs its
PostBeginPlay - and this handler's `Destroy()` - inside that same
`P_Ticker`, before `D_Display` draws anything. No `CheckReplacement` dummy
is needed, and the substitution risk that came with one is moot.

---

## 5b. The library is HELD, not re-opened

`PDA_LoadoutSets.Open()` parses the cvar and builds five arrays. Both screens
asked it per visible ROW, so the cost was rows x sets every frame — and a
Menu's Drawer runs at the DISPLAY rate, not the tic rate.

Measured with `E:/tmp/ldshot/perf.txt`, 2000 calls, twice:

```
sets   Open()      Raw()       14 Open()/frame   % of a 6.94 ms 144 Hz frame
  3    0.0018 ms   0.0001 ms   0.025 ms          0.36%
 20    0.0102 ms   0.0001 ms   0.143 ms          2.06%
```

`Raw()` is a cvar read and does not grow with the library, so the fix is a
held instance plus `Refresh()`, which re-parses only when the string differs.
**The string IS the state, so comparing it is the whole invalidation rule** —
there is no second thing to keep in step. `Save()` updates the stored string,
so an edit leaves the cache current rather than one compare behind.

Each screen creates one in `OnAttach` and refreshes in `Draw` and `OnEnter`.
**The refresh must come AFTER `SeedDefaults()` in `OnEnter`**: taken before
it, the cursors are placed against an empty library and the loadout column
lands on row 0. That was introduced and caught in the same pass.

Verified live: a `pda_loadout_sets` rewritten from the console while the
screen was open appeared on the next frame, with the cursor unmoved.

At three sets this was never a problem. The reason to fix it is the shape —
O(rows x sets) — not the number.

---

## 6. Traps hit (each cost a run or a compile)

- **`out` and `in` are reserved** — `String out;` dies at its own declaration.
- **`UIEvent.Key_Tab` = 9 (ASCII), `InputEvent.Key_Tab` = 15 (DIK).** Both
  compile; comparing the wrong one never matches. This made the strip toggle
  unreachable for a whole build.
- **`UIEvent` is a struct with read-only fields** — cannot be synthesised to
  fake input in a probe.
- **A literal class name in `Spawn`/a cast resolves at compile time.** Always
  go via a variable.
- **`Actor.GetReplacement(cls)` is a clearscope STATIC**, not a method.
- **`PDA_Grid.MoveCursor` returns early while `cells` is 0**, and a column has
  no cells until its first `Layout()`, which happens in `Draw`. A probe that
  navigates before the first frame moves nothing and looks like broken input.
- **`PText` draws FROM the x it is given.** Right-aligning needs
  `rx - f.StringWidth(s) * scl`. Three separate overflow bugs came from this.
- **Reserving a column's exact height truncates one row** — `int((floor-top)/
  cellH)` lands a hair under. `ColHeight()` carries 2 units of slack.
- **`csh_score_table` / `csh_map_tally` / `csh_bestiary` are `cheat` cvars** —
  the console refuses them without `sv_cheats 1`. PROGRESS also filters rows
  by `CSH_Records.SetKeyNow()`, so seeded rows must be re-keyed (`169A` for
  plain DOOM2.WAD).
- **`+logfile` produces nothing on this build.** `-stdout` redirected is the
  only capture.
- **`Start-Process -ArgumentList` joins on spaces and quotes nothing** — a
  value with spaces arrives as several arguments. Drive cvars through
  `-exec <cfg>` instead.
- **The Bash tool collapses backslashes in heredocs** — write Python to a file
  with Write, never a heredoc, for anything regex- or escape-heavy.
- **`CheckReplacement` cannot delete an actor.** A null replacement spawns the
  original (`info.cpp:624`). It substitutes; it does not suppress.
- **`WorldThingSpawned` is deferred to the fresh-thinker pass**
  (`dthinker.cpp:600-610`), not raised at the spawn. So it arrives after
  `WorldLoaded` for map things, and after `CallTryPickup` for anything given
  — which is why an item given to the player already has an `owner` by then.
- **`-skill` on the command line starts a game by itself** (`autostart`,
  `d_main.cpp:2160`). See §7.
- **A `ui` function on a play class still has a play `self`.** `UiTick` on a
  StaticEventHandler cannot write `br.lastTabTitle` — "Expression must be a
  modifiable value" — nor its own plain `int` field. The field must be `ui`,
  and the write to another object's `ui` field must come out of a class
  declared `ui`.
- **`E:\tmp\inspect.py` shadows the stdlib**, and `logging` imports
  `traceback` imports `inspect`. Any Python that touches Pillow must run with
  a cwd other than `E:/tmp` (and `PYTHONPATH=E:/tmp/pylibs`).

---

## 7. Known defects NOT fixed

- **`PDA_SaveStampHandler`'s cross-stack warning can never fire.** Its header
  asserts a handler's play fields ride into the savegame; measured, they do
  not. On a fresh launch `stamp` is `""` so the `stamp.Length() > 0` guard
  skips — which is exactly the case it exists for (the user's "Unknown object
  class in savegame" screenshot).
- **`joshs_arcade_doom/tools/audit_statscreen_bounds.py` fails honestly.** It
  mirrors `CSH_TabNewGame`, a class arcade no longer has; its `LIST_FRAC`
  two-way split was replaced by the PDA's multi-column `SIDE_FRAC` screen. It
  had been dead since the PDA's `zscript/` → `pda_classes/` rename (silent
  FileNotFoundError) until the path was repointed. Needs its arithmetic
  re-derived.
- ~~Unexplained: a plain launch loads MAP01 twice.~~ **SOLVED — it was the
  harness.** `-skill` on the command line sets `autostart`
  (`d_main.cpp:2160-2165`), and `autostart` makes `D_DoomMain` call
  `G_InitNew(startmap)` during startup (`d_main.cpp:3623-3633`). The cfg's
  own `map` is then a SECOND start of the same level, so every handler fires
  twice. Measured: load #1 at `gamestate=6` (GS_STARTUP), load #2 at
  `gamestate=0`. Dropping `-skill` and setting the skill in the cfg gives
  TITLEMAP then MAP01, one equip. This is why the old `ld_min.ps1` bisect
  showed single loads — it passes no `-skill` — and the big runners showed
  doubles. The `GS_TITLELEVEL || demoplayback` guard was never at fault.
- **Co-op**: `Equip` and `PlayerDied` both gate on `consoleplayer`, so only
  player 1 is equipped.
- **`G_GUNS` vs a loadout**: ALL WEAPONS runs after `GiveLoadout` and gives
  everything, making a per-item list moot when both are on. Undecided.
- **`pda_loadout` is unbounded.** Nothing caps its length.

---

## 8. The requests of 2026-11-20 — ALL BUILT

### 8a. Hardcore — DONE. See §5a, which is the whole mechanism.

Edited as row 1 of the LOADOUT tab's contents list ("NO WEAPON PICKUPS",
reading WHOLE MAPSET / PICK UP WHAT YOU FIND). Shown on NEW GAME as a `HARD`
mark on the set's row, as two lines in the panel, and in the breadcrumb as
`+ HARDCORE` — the one choice on that screen a set's NAME does not say.

### 8b. Doom defaults sorted apart and flagged — DONE.

Stored as a fifth field, partitioned in `Parse` (§1), seeded by
`SeedDefaults` and migrated by `MarkOld` (§4). Both screens show the same
three marks in the same order: `DOOM` before the name, then the count, then
`ONLY` and `HARD`. Both draw an accent rule at the boundary, and only when a
row is visible on each side of it — a rule against the top edge of a
scrolled list reads as the list's own border.

### 8c. The NONE row — REMOVED, at the player's request.

**Removing it made the DEFAULT ROW load-bearing, and the first cut got it
wrong.** `RegularRow` returned `max(0, ArmedIndex())`, i.e. row 0 — which is
FISTS, one weapon and strip-on. Anyone pressing LAUNCH without reading the
column got a fists-only run. It now lands on the LAST Doom default (RIFLE),
the one that matches the stack's own start items. Verified on screen.

Every row of the chooser is now a kit. The defaults ARE the stack's own
starts — PB's `Player.StartItem` list is the DMR, the pistol and fists,
which is the RIFLE default exactly — so NONE was a second name for a row
above it. `Deactivate()` survives for the one case that still needs it: a
library with no sets at all, where the column hides itself.

`LoadoutRow()` is now a plain index, `RegularRow` is `max(0, ArmedIndex())`,
and `Start()` arms by `Shown(COL_LOADOUT)` rather than by row 0.

### 8d. The map column follows the episode — DONE.

**MAPINFO declares no membership.** An `episode` block names a START MAP and
nothing else, so the list is derived by walking `NextMap` and
`NextSecretMap` from it — the chain the engine itself follows. End markers
(`next = EndGame`) are stored as invented lump names, which the stack list
does not contain, so the walk stops on them without naming any.

Measured on The Ultimate Doom: 4 episodes, 9 maps each, secret maps
included and no bleed between episodes. On DOOM2: one episode, 32 maps
including MAP31/MAP32.

**The rows come out in the STACK's order, not the walk's.** The walk is
breadth first, so a secret map lands one place after the map that follows
its own entrance — episode 1 walked out as `E1M1 E1M2 E1M9 E1M3`, and
episode 3 as `E3M1 E3M2 E3M9 E3M3 E3M7 E3M4`. That was visible on screen and
is not a list anyone can scan.

Only with more than one episode, per the player: one episode is no filter at
all, and a thousand-map collection needs the column to be the library. A
walk that finds fewer than two maps falls back to the whole list too.

The "WHERE THE EPISODE STARTS" row goes when the filter is on, because the
episode's first map is then the first row. The unfiltered list keeps it.

## 8e. Two tooling findings from the audit follow-up

**THE COMPILE CHECK USED TO REPORT CLEAN ON A BROKEN STACK.** It grepped only
`Script error`, and a class failure prints none of those words — it prints
`unknown base class`, `Unable to resolve X as a type`, `Attempt to override
non-existent virtual function`, then `Execution could not continue` and
`N errors while compiling`. Measured: arcade loaded without the PDA produces
**157 errors** and the old check called it CLEAN. `E:/tmp/pda_compile.ps1`
now matches on the tally, the stop line and the class-failure phrasings, and
filters only PB's own `translation` line.

**Arcade has a HARD dependency on pda.pk3** — `CSH_Tab : PDA_Tab`,
`CSH_ResultsPage : PDA_Page`, `CSH_StatusScreen : PDA_StatusScreen` and more.
This is by design, and it also explains `audit_dependencies`' 7 "undeclared
cvar" findings: arcade reads `pda_palette`, `pda_chrome_on`, `pda_reveal`,
`pda_reveal_hold` and `pda_mainmenu` as bare identifiers, which resolve only
because the PDA is always loaded beneath it. Not a defect to fix; a coupling
to know about before anyone tries to ship arcade standalone.

**WATCH FOR A SECOND AGENT IN THE TREE.** Two compiles failed in
`tabsettings.txt` — once "Unexpected end of file", once "Unknown function
GetName" — neither caused by anything this session touched. The file's
mtime was later than the compile's start, and the offending call had already
been deleted by the time it was read. A compile error in a file you did not
touch, at a line that looks innocent, is the signature. Check mtimes before
hunting, and do NOT pack the directory: `pack.py` would carry the other
session's half-finished work into the player's build. `E:/tmp/pylibs/ship_mine.py`
substitutes only this session's files into the live pk3 and was used to ship.

---

## 9. How to test

**Compile (fast loop):**
```
"Source Ports/UZDoom 5.0.3/uzdoom.exe" -iwad "Source Ports/DOOM2.WAD" \
  -file "Addons/CUSTOM/pda" -norun -nosound -config "E:/tmp/scratch.ini" -stdout
```
Exit 57 clean, 127 errors. **UZDoom HANGS after printing script errors under
`-norun`** — poll for `Script error` and kill it.

**Full stack compile:** add PB staging, the GK pack and `joshs_arcade_doom`.
Expect exactly one error, PB's own `"translation" line 1`. Do not chase it.

**Live runs:**
- `E:/tmp/ld2_run.ps1 -Mods @(...) -Iwad DOOM.WAD -Cfg <cfg> -Shots N -Tag X`
  — **the current one.** Any mods, any IWAD, optional PrintWindow captures to
  `E:/tmp/<tag>frames`, and it greps `[LD2]` and the PDA's dev lines.
- `E:/tmp/pda_compile.ps1 -Mods @(...)` — the `-norun` loop, with the poll
  and kill that UZDoom's hang after script errors needs.
- `E:/tmp/ld_min.ps1`, `ld_e2e.ps1`, `ld_shot.ps1`, `ld_full_shot.ps1` — the
  older runners. **All four still pass `-skill`, so they double-load.**

**NEVER PASS `-skill` ON THE COMMAND LINE.** It sets `autostart` and the
engine starts the map before your cfg does — every handler then fires twice
and the log reads like a bug in the mod. Put `skill 3` in the cfg. This cost
a whole bisect: §7.

**The probe** is `E:/tmp/ldshot` (`LD2` + `LDOpen`). `LD2` dumps the set
library, counts floor-vs-held weapons at t=5/35/140, and replicates the
episode walk. `LDOpen` opens the device on a chosen destination with no
keyboard — set `ldopen 1` and `ldtab "PDA_TabLoadout"` in the cfg. It works
by writing `PDA_Bridge.lastTabTitle`, which is what the page restores from;
there is no console route to a tab and a menu key cannot be synthesised.

**CORRUPTION CARDS IS OUT OF EVERY HARNESS, by the player's standing
instruction.** Its modal game-mode screen freezes the player
(`CF_TOTALLYFROZEN`, which reads as `cheats=20480` and looks like a cheat the
loadout set) and waits for a click no unattended run can make. The lines are
commented, not deleted, so nobody re-adds them to "match the real stack".

**Always run a CONTROL.** Every real finding in this work came from running
the same measurement with and without a loadout armed; three wrong conclusions
came from not having one.

**Point the harness at the SOURCE tree, not the shipped pk3.** `ld_e2e.ps1`
loaded `Addons/GAMEPLAY/pda.pk3` for several runs and reported every fix as
ineffective because it was testing the last release.

**Ship:** `python tools/pack.py . <out>.pk3.new`, diff against the live pk3
(added/removed/changed/leaked), back up, then rename over the top. Never pack
while the engine might launch.
