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
- Works with Doom, Heretic, Hexen and the games under Compatibility

## Compatibility

Tested on these versions. BESTIARY, ARMORY and EQUIPMENT list each game's own monsters, weapons and items.

| Game | Version | Notes |
|---|---|---|
| Doom, Doom II, Heretic, Hexen | | Hexen's ARMORY follows the class you play |
| Project Brutality | Staging 11-1-26 | Weapon modes and upgrades, equipment cards. Also loads over Ashes, Heretic, Hexen and Total Chaos |
| Brutal Doom Platinum | 4.0 alpha | Its game modifiers are a column in NEW GAME |
| Ashes 2063, Ashes: Afterglow | Enriched 2.23, Afterglow 1.10 | |
| BlooM | | |
| Total Chaos | | |
| Siren: Episode One | | Siren itself stops on UZDoom 5; it runs on GZDoom 4.12.2 |
| Brutal Wolfenstein | 7.0 | |
| Doom 64: Unseen Evil, Doom 64 Retribution | 1.0.3, 1.5 | |
| The Golden Souls Remastered | 1.0 | |
| Legacy of Rust | | |
| Embers of Armageddon | 1.9.3 | Weapon mods, upgrades, masteries, runes and points on ARMORY and EQUIPMENT; U opens its upgrade menu |
| D4D (Doom 4 For Doom) | 3.0 Alpha 8.8 | Weapon mods, upgrades and credits on ARMORY and EQUIPMENT; U opens its upgrade menu. D4D itself stops on UZDoom 5; it runs on GZDoom 4.14 |

# For Developers
Any mod can add themes, tabs, and SKILLS (tutorial) pages with video clips. The guides and working examples are in [pda_themes](https://github.com/joshuathorne/pda_themes).

## Requirements

- Requires GZDoom 4.12.2 or newer, UZDoom or VKDoom.
- UZDoom 5.0.3 has every feature. Other engines differ in these:

| Feature | Below UZDoom 5.0.3 and on VKDoom |
|---|---|
| NEW GAME episodes and difficulties | Read from the mapset's MAPINFO. When that cannot be read, LAUNCH opens the game's own new game menu. |
| Title of a mapset that no catalog lists | The game's name alone, such as DOOM 2 |
| SETTINGS | DEL resets no setting |
| ARMORY | No EXPLOSIVE mark |
| Fonts | Some custom fonts give way to the standard one in running text |

- Other mods are optional. Each adds tabs and features:

## PDA is extended by other mods

PDA can be used vanilla or with
- Project Brutality
- Ultimate Monster Pack
- Corruption Cards

PDA is also compatible with Bloom and Hexen

## Load order

1. Load `pda.pk3` before any mod that builds on its classes. So PDA -> Corruption Cards
2. Load Joshs_arcade_doom before PDA if using it. 

### Map keys

Each default key applies when nothing else is bound to it. Rebind them in the controls menu.

| Control | Command | Default key |
|---|---|---|
| Map: Toggle Keys | `pda_mapkeys` | K |
| Map: Toggle Monsters | `pda_mapmonsters` | J |
| Map: Toggle Items | `pda_mapitems` | H |
| Map: Flat / 3D | `pda_mapview` | Y |
| Map: Style | `pda_mapstyle` | Keypad . |
| Map: Zoom In | `pda_mapzoomin` | Keypad * |
| Map: Zoom Out | `pda_mapzoomout` | Keypad / |
| Map: Fit | `pda_mapfit` | Keypad 5 |


## Tabs

Listed in rail order. TAB opens the next tab and Shift+TAB the one before, round from the last to the first. When there are more tabs than fit, a list and the bar scroll to keep the open one in view, the mouse wheel scrolls them round from the end to the start, and a side rail draws its rows closer together.

| Tab | Shows | You can |
|---|---|---|
| NEW GAME | Player class and episode (when the stack has more than one), map, skill, loadout and start options, and the game's own options before a start (Brutal Doom Platinum's modifiers: its locked ones stay locked until its pickup unlocks them) | Pick each, then LAUNCH |
| LOADOUT | Your named weapon sets and every weapon the stack loads, with PB upgrades under their gun. A weapon is locked until you find it; your class's starting weapons are always open | Build and name sets from the weapons you have found; set each set's rules (below) |
| THIS MAP | The level just finished (end of level only; Arcade Doom) | |
| PROGRESS | Records for the current mapset (Arcade Doom; appears once a record exists) | |
| BESTIARY | The monsters of the stack, each grayed until you kill one, and a card for the one picked: its health, and with Arcade Doom its kills and, per element, the damage it takes against normal (BLAST +120% red, ACID -5% blue). An element whose weapons hit differently shows both ends: PB's zombies take +120% from rockets and -60% from grenade fragments | |
| ARMORY | The stack's weapons and upgrades, each weapon grayed until you find it: pick it up in a game and draw it. A weapon from a cheat (`give`), a loadout or ALL FOUND WEAPONS never counts. A card shows the floor pickup, the weapon in hand on a loop (held, fired, alt-fired, reloaded), and the buttons it answers. Project Brutality's weapons add their modes by button (fire modes, alt-fire, akimbo, attachments), what alt-fire does, and a page for each mode drawn differently; V turns the pages. In D4D, Embers of Armageddon, Death Foretold and Titan a weapon lists its mods, upgrades and masteries, lit when you own them | |
| EQUIPMENT | PB's equipment, or without it your items, ammo, armor and keys; and every powerup, grayed until you pick one up, with the time left on those running. In D4D, Embers of Armageddon, Death Foretold and Titan, UPGRADES lists suit upgrades, runes and currency. In D4D, Embers and Titan, U on ARMORY or EQUIPMENT closes the PDA and opens the game's own upgrade screen | |
| SKILLS | Guide pages, the PDA's own and those of every loaded mod that offers them | Read text, key binds, pictures and video |
| MAP | The automap, flat or 3D (in a level and at the end of one) | Drag to orbit (3D) or pan (flat); turn the orbit with the corner dial; pan with WASD; change the style with M or the STYLE button; toggle layers with the chips under the map. Monsters, items and keys show only in rooms you have explored |
| SETTINGS | The whole Options menu, drawn by the device: the engine's categories in a column, GENERAL for its single rows, a mod with its own main menu entry at the top, every other mod under MODS. A changed setting reads (changed), and the page counts them | Search by typing: the column keeps the categories with matching settings, each with its count, and those whose own name or a submenu's matches, so a mod or a category is found by name; opening one clears the search and shows its page; change any setting; type a slider's value with Enter, or drag its number; remove one key from a binding with its x or Del; Undo (Backspace) and Undo All; Reset Page |
| LAYOUT | The game, with a panel listing PICTURE (brightness, contrast, FOV, screen size, scaling and the other display settings, anywhere), CONTROLLER (anywhere) and, once you are in a level, every HUD element the loaded mods position (the minimap, PB's HUD, Gearbox's weapon blocks, the arcade's cards and more), grouped by mod | Pick an element; drag on the game to move it and turn the wheel to size it; its other settings are in the panel, with Undo (Backspace); P moves the panel left, center or right; the PDA plate at the panel's top, or Tab, goes back to the device, which always reopens on a tab with its rail. Some mods draw an element only at a moment of play (Gearbox's blocks while its menu is open): press E to edit it in play, then in the game hold the Layout key (' by default, under THE PDA in Customize Controls) to move it with the mouse and size it with the wheel; Esc, or any menu, ends it. IN PLAY lists settings you feel in play (Glory Kills' stun, Bullet Time X's speeds and length): E pins one, and in the game Lower and Raise (keypad - and + where free, under THE PDA in Customize Controls) step it. CONTROLLER lists the engine's controller options, its rumble settings with a test pulse, and a page per connected controller; two squares show what each stick gives, and in a level the look stick turns the view behind the panel; monsters wait and you stay in place. Bind sticks gives each unbound stick direction the engine's bind |
| AUTOSAVE | The autosave's settings | See [Autosave](#autosave) |
| SAVE | Your saves (in a level only) | Save to a new slot or over an old one |
| LOAD | Your saves | Load or delete a save |
| UI | Whether Escape opens the device; the theme and its navigation; Arcade Doom's theme when it is loaded | Turn it on or off; choose a theme; choose the navigation and where it stands; turn Follows Theme off to choose an arcade theme |
| QUIT | | Leave the game, after a yes/no |


### Saves and loads

- New save titles start with the mapset name, so a mapset's saves sort together.
- SAVE and LOAD state why an action is refused (dead, a demo playing, another save in progress, a save from another engine version, missing files) before you choose it.
- The load list marks each save the device recorded with a different set of mods, and asks before loading one. On UZDoom 5 it names the mods not loaded now and those added since. Loading such a save can drop the game to the console. It records saves made on the SAVE tab and its own autosaves; every other save is unmarked.
- On UZDoom 5, M (or Shift+Enter, or pad Y, or a click on the mods line) shows every mod a recorded save was made with, in load order: orange where not loaded now, then the mods added since. M again returns to the save list.
- Each autosave shows its age among the listed autosaves: NEWEST, 2ND NEWEST, OLDEST. The one the next autosave replaces is marked REPLACED NEXT in the list. An autosave can be renamed by saving over it; it keeps its place in that order.
- If the engine fails to write a save, the screen shows SAVE FAILED and the save's title.

## Settings

Options > PDA Settings.

| Setting | Default | Effect |
|---|---|---|
| Theme | DEFAULT | The device's theme: DEFAULT, Facet, Ghost, Praetor, or one from another mod; while that mod is not loaded, DEFAULT. The first time the device loads in Siren it puts on Facet, and in a Doom 4 conversion Praetor. Also on UI |
| Navigation | Auto | Menu: the destinations' names, as a game's menu. Rail: their icons, with or without names. Wheel, on themes that have one (Grimoire, Charnel, Wasteland): a wheel on the left, which the mouse wheel turns when it does not show every destination. Auto shows the one the theme is made with. Also on UI, which shows only the rows the navigation in use takes |
| Position | Auto | Where the menu or the rail stands: Left, Right, Top or Bottom, or on Auto each theme's own. On the right a menu or rail is the mirror of itself on the left; along the top or bottom it is a bar. Also on UI |
| Rail Shows | Auto | A rail's icons alone, or its icons and names, or on Auto each theme's own. Also on UI |
| Layout Panel Position | Right | Where LAYOUT's panel stands over the game: Left, Center or Right. P moves it while LAYOUT is open |
| Theme Effects | On | Off: no page transitions, text effects, frame or status bar |
| Key Prompts | Auto | The keys shown for an action on SKILLS pages, ARMORY, the key legends and the automap: Keyboard, Controller, or on Auto whichever you pressed last. On a controller, A opens, B goes back, X deletes, Y does a screen's second action, LB and RB page, the D-pad moves. SETTINGS shows every bind, a controller's as its button |
| Controller Buttons | Xbox | How controller buttons are drawn: Xbox (A B X Y, LB RB LT RT), PlayStation (Cross Circle Square Triangle, L1 R1 L2 R2) or Nintendo (B A Y X, L R ZL ZR). Each style labels the same spot on the pad. Also on UI, with a sample of the buttons |
| PDA Replaces Main Menu | Off | Escape opens the device in place of the main menu |
| PDA Map Replaces Automap | On | The device's map draws over the automap |
| Automap Opens In | 3D | The automap overlay's first view: Flat, 3D or Last Used |
| Map Style | Lights | Lights: you, monsters and keys glow and light the walls. Diorama: monsters, keys and you stand on the map as figures. Classic: markers and an arrow. In Lights and Diorama, red monsters are awake, amber ones asleep, and locked doors show their key's color. From A Mod: the style another mod adds, chosen with the STYLE button; Lights until there is one |
| Map Marker Size | 100% | Size of the map's markers and figures, 40% to 300% |
| Count Up On Open | On | Numbers count up when the device opens at the end of a level |
| Read The Corruption Cards Deck | On | Shown with Corruption Cards. Reads the active Corruption Cards deck. Turn off if a Corruption Cards update breaks the CORRUPTION CARDS tab |
| Hide Other HUDs On Title Screen | On | Shown with the minimap or GloryKills. Hides the minimap and the GloryKills HUD on the title screen, and restores them in a level |
| Reset Bestiary | | Locks every BESTIARY entry and clears Arcade Doom's kill counts per monster, after a yes/no |
| Reset Armory | | Locks every ARMORY and LOADOUT weapon and clears Arcade Doom's kill counts per weapon, after a yes/no. Sets keep their weapons; a set gives only those found again |
| Reset Equipment | | Locks every EQUIPMENT powerup, after a yes/no |

Console-only settings:

| Cvar | Default | Effect |
|---|---|---|
| `pda_skin_roles` | `""` | Color overrides over the current skin, as `role=value\|role=value` (for example `accent=ff4040\|rule=802020`) |
| `pda_map_theme` | `""` | Name of the map style another mod adds, used when Map Style is From A Mod |
| `pda_map_roles` | `""` | Overrides over the current map style, as `role=value\|role=value` (for example `awake=f0ff60\|glow=1.2`) |
| `pda_map_3d` | 1 | The MAP tab opens in the 3D view; switching views updates it |
| `pda_dev` | 0 | 1 prints to the console what each mod offered the device and what it took; returns to 0 when the game closes |
| `temporal_dev` | 0 | Autosave gate readout: 0 off, 1 state and reason, 2 adds threat terms, 3 also prints to the console each second |

## Autosave

The autosave saves after you make progress, at a moment when it is safe.

- Progress: secrets, weapons new to you, bosses (Cyberdemon and Spider Mastermind tier), new areas, and time alive each add points. A secret or a new weapon is 100, a boss 120, a new area 15, a second alive 1. A weapon counts once per level.
- Safe: no awake monster within range targets you, no sleeping monster within range can see you, health is at or above the preset's lowest health, you are on the ground, you have not just been hurt, you are not firing, you are not morphed, you are not on a damaging floor, the preset's calm time has passed, and its wait has passed since you took a key, used a switch or crossed a trigger line, or a shot by you or at you set one off.
- A save also lands one second into a new game.
- Any other autosave counts as one of its own: a mod's checkpoint or the engine's level-start save starts progress and the time between saves over.
- It never saves in a multiplayer game or on a practice map that another mod marks.
- AUTOSAVING shows at the bottom center of the screen while it saves.
- The load list marks each autosave with a note.

Set it on the SAVE tab or in PDA Settings: Off, Rarely, Normal (the default) or Often.

| Preset | Rarely | Normal | Often |
|---|---|---|---|
| Progress per save | 200 | 100 | 50 |
| Time between saves | 6 min | 3 min | 1.5 min |
| Calm first | 3 s | 2 s | 2 s |
| Lowest health | 40% | 30% | 20% |
| Wait after keys, switches | 4 s | 3 s | 2 s |

The engine's own autosave switch and slot count are engine options (SETTINGS, search: autosave); its level-start saves share the slots.

## Credits

- Rail icons: Font Awesome 6 Free Solid, https://fontawesome.com. Icons CC BY 4.0, fonts SIL OFL 1.1. `credits.txt` lists each file.
- Stock level names in `pda_iwadnames.txt`: id Software, Nerve Software, Raven Software and Digital Café, from the engine's string table.
- The header badge is Project Brutality's UAC logo, read from PB at run time; `pda.pk3` contains none of it.

## Developers

Maintainers of this repository: read [CLAUDE.md](CLAUDE.md).
