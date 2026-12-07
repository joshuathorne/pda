# PDA

`pda.pk3` is a UZDoom UI replacement that brings many quality of life additions.
- Map launch screen with Episode selection, modes, loadouts etc.
- Custom Loadouts
- Detailed mapset stats and history
- Enhanced intermission screen with more level data and monster information
- Bestiary
- Armory
- Equipment screen
- 3D Map
- Settings with real-time search
- Load/Save/Exit
- Enhanced save data with suggested WAD/Map save names, and record of mod stack used.
- Autosave with configurable criteria

# For Developers
PDA runs services that allow any mod to hook in and define a 
- Custom theme
- custom tab/tabs
- Entries in the skills (tutorials) tab that includes video clip support.
See more on this below.

## Requirements

- Requires GZDoom 4.12.2 or newer, UZDoom or VKDoom.
- UZDoom 5.0.3 has every feature. Other engines differ in these:

| Feature | Below UZDoom 5.0.3 and on VKDoom |
|---|---|
| NEW GAME episodes and difficulties | Read from the mapset's MAPINFO. When that cannot be read, LAUNCH opens the game's own new game menu. |
| Title of a mapset that no catalogue lists | The game's name alone, such as DOOM 2 |
| SETTINGS | DEL resets no setting |
| ARMORY | No EXPLOSIVE mark |
| Fonts | Some custom fonts give way to the standard one in running text |

- Other mods are optional. Each adds tabs and features:

| Mod | Adds |
|---|---|
| Project Brutality | The rotating UAC badge in the header, PB weapon upgrades in NEW GAME and LOADOUT, its monsters in the training range |
| Josh's Arcade Doom | THIS MAP, PROGRESS, the device as the end-of-level screen, the range's Cancel mode. In BESTIARY and ARMORY: kills, and monsters and weapons locked until you kill or hold them |
| Project Brutality and Josh's Arcade Doom | PB's fire modes and upgrades in ARMORY, and its grenades and launchers in EQUIPMENT |
| Corruption Cards | CARDS |
| Satan's Recall | SATAN'S RECALL |
| HUD Arranger | HUD MAP |
| Parry, Thermal, Arcade Doom | Pages in SKILLS |
| Parry | The training range's auto-fire and the mode tabs in its partner picker |

## Load order

1. Load `joshs_arcade_doom.pk3` before `pda.pk3`. Both set the end-of-level screen, and the last one loaded wins. In the reverse order, the end of a level shows Arcade Doom's results card.
2. Load `pda.pk3` before any mod that builds on its classes. Load `hud_arranger.pk3` directly after it.
3. Never load `temporal_teleportation.pk3` with `pda.pk3`. The autosave is part of `pda.pk3`, and loading both stops the game from starting.

Reference order: `satans_recall`, `joshs_arcade_doom`, `pda`, `hud_arranger`, `parry`, `thermal`.

## Access

| Where | How |
|---|---|
| Title screen and main menu | Choose PDA (hotkey P) |
| Anywhere, with PDA Replaces Main Menu on | Press Escape |
| End of a level, with Arcade Doom loaded | Opens on its own when there is a run to show; Arcade Doom's `csh_tally_page` sets when: 0 off, 1 instead of the tally, 2 after it, 3 before it |
| Automap | Press the automap key; with PDA Map Replaces Automap on, the device's map draws over it |

- Escape reopens the tab you last closed it from. When you are dead it opens LOAD.
- At the title, Escape closes a device opened from the main menu. With PDA Replaces Main Menu on, the device is the main menu and stays open.
- The button in the bottom corner reads CONTINUE in a level or at the end of one, and NEW GAME at the title. At the title the button is hidden while NEW GAME is the open tab.
- The left rail shows only the tabs for the current context: in a level, at the end of a level, or at the title.

### Map keys

Each default key applies when nothing else is bound to it. Rebind them in the controls menu.

| Control | Command | Default key |
|---|---|---|
| Map: Toggle Keys | `pda_mapkeys` | K |
| Map: Toggle Monsters | `pda_mapmonsters` | J |
| Map: Toggle Items | `pda_mapitems` | H |
| Map: Flat / 3D | `pda_mapview` | Y |
| Map: Zoom In | `pda_mapzoomin` | Keypad * |
| Map: Zoom Out | `pda_mapzoomout` | Keypad / |
| Map: Fit | `pda_mapfit` | Keypad 5 |

The automap overlay takes keyboard input; mouse input goes to the game.

## Tabs

Listed in rail order.

| Tab | Shows | You can |
|---|---|---|
| NEW GAME | Player class and episode (when the stack has more than one), map, skill, loadout and start options | Pick each, then LAUNCH |
| LOADOUT | Your named weapon sets and every weapon the stack loads, with PB upgrades under their gun | Build and name sets; set each set's rules (below) |
| THIS MAP | The level just finished (end of level only; Arcade Doom) | |
| PROGRESS | Records for the current mapset (Arcade Doom; appears once a record exists) | |
| BESTIARY | The monsters of the stack | |
| ARMORY | The stack's weapons and upgrades | |
| EQUIPMENT | PB's equipment, or without it your items, ammo, armor and keys; and every powerup, greyed until you pick one up, with the time left on those running | |
| SKILLS | Guide pages from every loaded mod that offers them, including the autosave's AUTOSAVE page | Read text, key binds, pictures and video |
| MAP | The automap, flat or 3D (in a level and at the end of one) | Drag to orbit (3D) or pan (flat); turn the orbit with the corner dial; pan with WASD; toggle layers with the chips under the map |
| SATAN'S RECALL | Satan's Recall's replay settings (Satan's Recall) | Press Enter on a row to step its value |
| SETTINGS | The whole Options menu, drawn by the device | Search by typing; change any setting; type a number into a slider with Enter; watch a setting change over the game with Shift+Enter or pad Y |
| HUD MAP | Boxes for other mods' HUD elements (HUD Arranger; in a level or at the title) | Drag or nudge a box to move that element; PLACE lines a box up with the real one when they differ; Del undoes it |
| CARDS | Corruption Cards progress, run rules, records and the active deck | Read them; open the Corruption Cards compendium |
| AUTOSAVE | The autosave's settings | See [Autosave](#autosave) |
| SAVE | Your saves (in a level only) | Save to a new slot or over an old one |
| LOAD | Your saves | Load or delete a save |
| REPLACE UI | Whether Escape opens the device | Turn it on or off |
| QUIT | | Leave the game, after a yes/no |

- Enter acts on the highlighted item; a click acts on what is under the pointer.
- On a save, a loadout set or a roster entry, the first click selects it and a second click acts on it.

Rows marked ENGINE SCREEN open the engine's own screen; Esc returns to the device. Pressing a grayed setting shows THAT SETTING IS NOT AVAILABLE RIGHT NOW.

In a destination another mod contributes with animated rows:

| Input | Effect |
|---|---|
| Click a move, or 1-9 | Play that move |
| Left, Right | Step the held move |
| `-`, `=`, or the pace buttons | Change the move's pace |
| 0 | Resume the cycle |

### NEW GAME start options

| Option | Effect |
|---|---|
| GOD MODE | Start invulnerable |
| ALL WEAPONS | Start with every weapon and full ammo, on top of the loadout; upgraded guns come with PB WEAPON UPGRADES |
| PB WEAPON UPGRADES | (Project Brutality) Start with every PB weapon upgrade and the gun it belongs to; with ONLY THESE WEAPONS, upgrades only the set's guns |
| BACKPACK | (Every game except Hexen) Start with a backpack |
| INFINITE AMMO | Firing costs no ammo, from the moment you toggle it until you turn it off or quit; a save keeps the setting it was made with |

- The other options and the loadout last for the run LAUNCH starts. A game started any other way gets none of them.
- They are given again after a death, unless a save is loaded.
- In a multiplayer game they are unavailable and LAUNCH refuses.

### Loadout rules

| Rule | When on |
|---|---|
| ONLY THESE WEAPONS | You start with only the set's weapons; the class's start weapons are removed |
| NO NEW WEAPONS | Weapons you do not hold, and the pieces that build them, never appear; a gun you carry still gives ammo; ammo, armour, health and upgrades for guns you hold appear as usual; a removed gun that triggers something in the map leaves a pickup that gives no weapon |

NEW GAME lists the sets with a weapon this stack has, for the class chosen there. LOADOUT keeps every set, and marks the weapons that are NOT LOADED.

NEW GAME opens on the DEFAULT row, the weapons and ammo the game normally starts you with. In any other set, a start weapon keeps its start ammo and an added one brings what its pickup holds.

### Saves and loads

- New save titles start with the mapset name, so a mapset's saves sort together.
- SAVE and LOAD state why an action is refused (dead, a demo playing, another save in progress, a save from another engine version, missing files) before you choose it.
- The load list marks each save the device recorded with a different set of mods, and asks before loading one. Loading such a save can drop the game to the console. It records saves made on the SAVE tab and its own autosaves; every other save is unmarked.
- An autosave can be renamed by saving over it. It keeps its slot, and the list shows how many autosaves are left before that slot is overwritten.
- If the engine fails to write a save, the screen shows SAVE FAILED and the save's title, and the console names the save and suggests `opensaves`.

## Settings

Options > PDA Settings.

| Setting | Default | Effect |
|---|---|---|
| Palette | UAC Station | The device's colours: Console, Brutal, Plain or UAC Station |
| Console Look | On | Off draws the content without the frame, grid and header plate |
| Darken The Backdrop | 0.72 | How dark the game behind the device is drawn: 0 untouched, 1 black |
| PDA Replaces Main Menu | Off | Escape opens the device in place of the main menu |
| PDA Map Replaces Automap | On | The device's map draws over the automap |
| Automap Opens In | 3D | The automap overlay's first view: Flat, 3D or Last Used |
| Map Marker Size | 1.0 | Size of the map's markers and your arrow, 0.4 to 3.0 |
| Count Up On Open | On | Numbers count up when the device opens at the end of a level |
| Read The Corruption Cards Deck | On | Shown with Corruption Cards. Reads the active Corruption Cards deck. Turn off if a Corruption Cards update breaks the CARDS tab |
| Quiet Other HUDs Off-Map | On | Shown with the minimap or GloryKills. Hides the minimap and GloryKill's HUD while no map is being played, and restores them in a level |

Console-only settings:

| Cvar | Default | Effect |
|---|---|---|
| `pda_skin` | `""` | Name of a skin another mod contributes; empty uses Palette |
| `pda_skin_roles` | `""` | Colour overrides over the current skin, as `role=value\|role=value` (for example `accent=ff4040\|rule=802020`) |
| `pda_reveal_speed` | 1.0 | Speed of the count-up |
| `pda_reveal_hold` | 25 | How long a finished page ignores input, in tics; 25 is 0.7 seconds (35 tics = 1 second) |
| `pda_map_3d` | 1 | The MAP tab opens in the 3D view; switching views updates it |
| `pda_station_dim_gain` | 1.32 | Extra backdrop darkening for the UAC Station skin; 1.0 turns it off |
| `pda_dev` | 0 | 1 prints to the console what each mod offered the device and what it took; returns to 0 when the game closes |
| `temporal_dev` | 0 | Autosave gate readout: 0 off, 1 state and reason, 2 adds threat terms, 3 also prints to the console each second |

## Autosave

The autosave saves after you make progress, at a moment when it is safe.

- Progress: secrets, weapons new to you, bosses (Cyberdemon and Spider Mastermind tier), new areas, and time alive each add points. A weapon counts once per level.
- Safe: no awake monster within range targets you, no sleeping monster within range can see you, health is at or above Lowest health, you are on the ground, you have not just been hurt, you are not firing, you are not morphed, you are not on a damaging floor, Calm first has elapsed, and Wait after keys, switches has elapsed since you took a key, used a switch or crossed a trigger line, or a shot by you or at you set one off.
- A save also lands one second into a new game.
- It never saves in a multiplayer game or on the training range.
- AUTOSAVING shows at the bottom centre of the screen while it saves.
- The load list marks each autosave with a note.

Set it on the AUTOSAVE tab or Options > Autosave. The presets Save often, Balanced and Save rarely set every timing, weight and safety setting at once; Balanced matches the defaults. The tab marks the preset that matches as SET NOW.

| Setting | Default | Unit | Effect |
|---|---|---|---|
| Progress per save | 100 | points | Progress needed before a save; a secret or a new weapon is 100 |
| Time between saves | 180 | seconds | Least time between two saves in one map; restarts each map |
| Calm first | 2 s | seconds | Quiet time required before a save |
| Lowest health | 30 | percent | No save below this health |
| Wait for sleeping monsters | on | | No save while a sleeping monster within range can see you |
| Wait after keys, switches | 3 s | seconds | Delay after a key, switch or line |

Other settings on the tab:

- Autosave (on), Save at game start (on).
- Progress points: Secret found 100, New weapon 100, Boss killed 120, New area 15, Time alive 1 per second.
- Sleeping monsters within 512 units; Awake monsters within 1280 units.
- Show AUTOSAVING (on), shown for 2 seconds.
- Engine autosave: Never blocks these saves; Scripts Only stops the engine's level-start save and keeps these.
- Autosave slots: the number of autosave files kept in rotation, 1 to 20, shared with the engine's level-start saves.

## Training range

A practice map with one monster that attacks you at a set speed, distance and interval. You take damage but cannot die on the range.

Enter from Options > Training Range Settings > Enter The Range. It asks first: entering starts a new game and loses anything unsaved. The range is single-player only. To leave, load a game or start a new one.

Nothing you do there counts toward Arcade Doom's records or the powerups found in EQUIPMENT.

| Setting | Default | Effect |
|---|---|---|
| Mode | Parry | Parry: the partner fires from range. Cancel: the partner fights in melee. Shown with Arcade Doom |
| One On One | On | Only the chosen partner |
| Auto-fire At You | On | The partner fires on a timer. Shown with Parry, as are the three settings below |
| Shot Speed | 12 | Map units per tic, 2 to 80; an imp fireball is 10, a rocket 20 |
| Firing Distance | 384 | Map units, 64 to 1024 |
| Time Between Shots | 2 s | 1 to 8 seconds |
| Ranged Pen | empty | Extra monsters to place as you enter, with One On One off: class names separated by commas, `*N` for several (`PB_KnightGK*20`) |
| Melee Pen | empty | The same, for melee monsters |

- Choose Partner opens a picker of the stack's monsters: Project Brutality's, or the game's own without it.
- Press Use on the pedestal to reopen the picker.
- The floor is banded at 128, 256 and 384 units.
- Respawn The Partner restores it. The commands `parryrange_next`, `parryrange_prev` and `parryrange_respawn` are bindable.

## Credits

- Rail icons: Font Awesome 6 Free Solid, https://fontawesome.com. Icons CC BY 4.0, fonts SIL OFL 1.1. `credits.txt` lists each file.
- Stock level names in `pda_iwadnames.txt`: id Software, Nerve Software, Raven Software and Digital Café, from the engine's string table.
- `rangemon.txt`: class names and numbers read from Project Brutality and the GK monster packs.
- The header badge is Project Brutality's UAC logo, read from PB at run time; `pda.pk3` contains none of it.
- Corruption Cards art on the CARDS tab is read from Corruption Cards at run time; `pda.pk3` contains none of it.

## Developers

Mod authors adding a tab, guide page or skin: read [DEVELOPING.md](DEVELOPING.md).
Maintainers of this repository: read [CLAUDE.md](CLAUDE.md).
