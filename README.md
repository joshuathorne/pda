# PDA

A total replacement UI for UZDoom, GZDoom and VKDoom. New-game screen with custom game modes, custom loadouts, a bestiary, armory and equipment lists gated on discovery, 3D automap, searchable settings, saves that record their mods, autosaves and more.

## Requirements

- GZDoom 4.12.2 or later, VKDoom or UZDoom. Tested on GZDoom 4.12.2 to 4.14.2, UZDoom 4.14.3 and 5.0.3, and VKDoom.
- Load `pda.pk3` after Project Brutality and Josh's Arcade Doom.

UZDoom 5.0.3 runs every feature. On older engines and VKDoom:

| Feature | Difference |
|---|---|
| NEW GAME | Where the mapset's episodes and skills cannot be read, LAUNCH opens the game's own new game menu |
| LOAD | Marks a save made with other mods, without naming them |
| SETTINGS | (changed) and RESET PAGE cover only changes made since the tab opened |

BESTIARY, ARMORY and EQUIPMENT list each game's own monsters, weapons and items. Tested games:

| Game | Version | Notes |
|---|---|---|
| Doom, Doom II, Heretic, Hexen | | |
| Project Brutality | Staging 11-1-26 | Weapon modes, upgrades and equipment cards |
| Brutal Doom Platinum | 4.0 alpha | Its modifiers in NEW GAME |
| Brutal Doom | v21.14.0 | The slug guns and the Shotvolver have cards of their own |
| LiTDoom | 0.5 Beta | Weapon and item names as the game gives them |
| Brutal Doom Black Edition | 3.37 | NEW GAME starts a Damnation run alive, as its skill menu does |
| Ashes 2063, Ashes: Afterglow | Enriched 2.23, Afterglow 1.10 | |
| BlooM | | |
| Total Chaos | | No EQUIPMENT tab |
| Siren: Episode One | | On UZDoom 5, load `siren_uzdoom5.pk3` directly after Siren; or run it on GZDoom 4.12.2 |
| Brutal Wolfenstein | 7.0 | |
| Doom 64: Unseen Evil, Doom 64 Retribution | 1.0.3, 1.5 | Unseen Evil's Cracked difficulty shows where its own menu shows it |
| The Golden Souls Remastered | 1.0 | |
| Doom III | 1.1a | Its characters, save points, game mode and weapons in NEW GAME; LAUNCH starts the first level. Under Project Brutality a character brings its health, starting armor and story choices to PB's marine |
| Legacy of Rust | | |
| Embers of Armageddon | 1.9.3 | Weapon mods and upgrades; U opens its upgrade menu |
| D4D (Doom 4 For Doom) | 3.0 Alpha 8.8 | Weapon mods and upgrades; U opens its upgrade menu. On UZDoom 5, load `d4d_uzdoom5.pk3` directly after `3-D4D.pk3` |
| Doom 4: Death Foretold | 2.5 BFG Edition | Weapon upgrades |
| Doom 4: Titan | | Weapon upgrades; U opens its upgrade menu. Its weapon type and token multiplier in NEW GAME |
| Doom 4: Argent | 1.0.0 | |
| Doom 4: Zion | V8 Alpha | |
| Doom 4 Vanilla | 2 | |
| Russian Overkill | git c984fe7 | Needs GZDoom 4.13.1 or later, or UZDoom; fails on VKDoom |
| Guncaster | git 5f44fc7 | Needs GZDoom 4.14.0 or later, or UZDoom; fails on VKDoom |
| Trailblazer | git a7b7d68 | |
| Painslayer | git a6e338d | ARMORY shows each weapon's Fire and Alt-fire as Mod Settings sets them by default |
| MetaDoom | git 638444f | |
| Hideous Destructor | git 2e4e686 | UZDoom 5 only. AMMO names the magazine or round each gun loads. NEW GAME's CLASS lists its loadouts with their items; edit them in its options' Loadout Editor |
| Beautiful Doom | git 96fcd0c | A note for the Enhanced or Modern weapon set names the set |
| Pandemonia, with Anarchy, Insurrection and Renovation | 2.5.4.2 | Pandemonia fails to load on UZDoom 5; run it on GZDoom 4.12.2. MAGAZINE and PER SHOT come from Insurrection's own magazines |
| Project MSX, with Project Malice | 0.2a, Update 5 | AMMO names the reserve and MAGAZINE the magazine; KEYS name MSX's Reload and Alternate Function keys |

Weapons from other mods get cards too. IN HAND plays each gun's own animations; these Project Brutality weapon add-ons also show their loaded Fire and Reload: AutoCANNON, PB 3.0 Cryo Shotgun, Demon-Tech Atomizer.

## Use

- The main menu's PDA row opens the device. With PDA Replaces Main Menu on, Esc opens it.
- Esc closes it. TAB and Shift+TAB move between tabs.
- Del deletes a save, removes a key from a binding or resets a setting.
- The speaker in the bottom right corner sets the master volume. Click it or scroll over it for the slider; then click, drag, scroll or use the arrow keys.
- On a controller, A selects, B goes back, X deletes, Y runs a screen's second action, LB and RB move between tabs, and LT and RT change pages.
- On the MAP tab, the D-pad pans and the right stick zooms (up and down) and orbits the 3D view (sideways). Controller keys bound under Automap Controls in Customize Controls pan and zoom it too, and replace the right stick's defaults.

On the automap, tap the automap key (Tab) to open or close the map. Hold it to move the map; you can still walk, use and fire. The upper left corner of the map shows both, and lights the second while you hold the key.

| While held | Does |
|---|---|
| Mouse | Orbits in 3D, pans the flat map |
| Wheel, - and = | Zoom |
| D-pad, LB and RB | Pan and zoom, as Automap Controls in Customize Controls binds them |
| V | Flat or 3D |
| M | Next style |
| 1 to 6 | Shows or hides a layer |
| F | Follows you again |
| 0 | Resets the view |

Automap keys, under THE PDA in Customize Controls. A default key applies while nothing else uses it.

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

| Tab | Shows |
|---|---|
| NEW GAME | Class, episode, map, difficulty, loadout and START WITH options (god mode, infinite ammo, every found weapon, PB weapon upgrades, a backpack), and the game's own options |
| LOADOUT | Your weapon sets for NEW GAME, built from weapons you have found |
| THIS MAP | The level you finished: tally, keys, kills, infighting, times cleared and a kill roster. With Josh's Arcade Doom, also score, grade and chains |
| PROGRESS | With Josh's Arcade Doom, records for the current mapset, with each map's best keys found and key doors opened |
| MAP | The automap, flat or 3D. Above it: explored, secrets, keys found and key doors opened, with your best on that map when an earlier run did better |
| BESTIARY | Each monster you have killed: health, attacks, and with Josh's Arcade Doom its kills and element damage |
| ARMORY | Each weapon you have found: its pickup, the weapon in hand, its ammo and buttons |
| EQUIPMENT | Items, ammo, armor, keys and powerups you have picked up |
| SKILLS | Guide pages from the PDA and other mods |
| CARDS | With Corruption Cards, the cards in play |
| SETTINGS | Every option, searchable. Backspace undoes a change. A game that puts its own options on its main menu (Ashes 2063, Total Chaos) has them first, under its name |
| Mod settings | A mod that puts its settings on the game's main menu gets a tab after SETTINGS, for example Project Brutality, BlooM |
| Help pages | The game's Read This pages: READ THIS!, INFO. Left, Right, the wheel, Enter or a click turn the pages |
| SAVE, LOAD | Saves |
| UI | Theme, navigation, backdrops, controller buttons, PDA Replaces Main Menu; with Josh's Arcade Doom, its theme, Callouts and HUD |
| QUIT | Leave the game |

## Saves

- New saves are named after the mapset.
- LOAD marks a save made with other mods and asks before loading it. On UZDoom 5, M lists the save's mods.
- REPLACED NEXT marks the autosave the next autosave overwrites.

## Autosave

The autosave saves after progress (secrets, new weapons, boss kills, new areas). It saves only while no monster within 1280 map units is hunting you, no sleeping monster within 512 can see you, your health is above the preset's lowest, and you stand on the ground, hold your fire and stay off damaging floors. Set it to Off, Rarely, Normal (default) or Often on the SAVE tab or in PDA Settings.

| Preset | Rarely | Normal | Often |
|---|---|---|---|
| Progress per save | 200 | 100 | 50 |
| Time between saves | 6 min | 3 min | 1.5 min |
| Calm first | 3 s | 2 s | 2 s |
| Lowest health | 40% | 30% | 20% |
| Wait after keys, switches | 4 s | 3 s | 2 s |

The engine's own autosave and slot count: SETTINGS, search "autosave".

## Settings

Options > PDA Settings. The same rows are in SETTINGS.

| Setting | Default | Effect |
|---|---|---|
| Theme | Bare-Ass In Hell | Bare-Ass In Hell, Ghost, Praetor, Facet, or one another mod adds. Siren first loads with Facet, the Doom 4 games with Praetor |
| Navigation | Auto | Menu, Rail or Wheel. Auto: the theme's own |
| Position | Auto | Left, Right, Top or Bottom. Auto: the theme's own |
| Rail Shows | Auto | Icons, or Icons And Names |
| Theme Effects | On | Off: no page transitions, text effects, frame, graticule, header plate or status bar |
| Key Prompts | Auto | Keyboard or Controller. Auto: the device you used last |
| Controller Buttons | Xbox | Xbox, PlayStation or Nintendo labels. The UI tab shows it while controller support is on |
| PDA Replaces Main Menu | Off | On: Esc opens the PDA in place of the main menu |
| Opening Backdrop | Conversion Mod | Behind the PDA on the title screen. Native: the game's title picture. Conversion Mod: the title screen a mod runs, such as Project Brutality's, or its title picture; the theme's backdrop when no mod brings one. PDA: the theme's backdrop. In a level the theme's backdrop shows |
| Intermission Backdrop | PDA | Behind the PDA between levels. Native: the game's intermission picture. PDA: the theme's backdrop |
| Autosave | Normal | Off, Rarely, Normal or Often |
| PDA Map Replaces Automap | On | The PDA's map draws over the automap |
| Automap Opens In | 3D | Flat, 3D or Last Used |
| Map Style | Lights | Lights, Diorama, Classic, or a style another mod adds |
| Map Marker Size | 100% | 40% to 300% |
| Count Up On Open | On | Figures count up when a page opens |
| Read The Corruption Cards Deck | On | With Corruption Cards. Turn it off if the game stops with an "ACS call to unknown" error naming CCards |
| Hide Other HUDs On Title Screen | On | With Ultimate Classic Minimap or GloryKills. Hides Ultimate Classic Minimap's and GloryKills' HUDs on the title screen |
| Unlock All Entries | Off | Shows every BESTIARY, ARMORY and EQUIPMENT entry |
| Reset Bestiary, Reset Armory, Reset Equipment | | Locks every entry again, after a yes/no. Bestiary and Armory also clear kill counts; Armory also relocks LOADOUT |

## Changes to the game

- The end of a level opens the PDA on THIS MAP in place of the game's tally, Project Brutality's included.

## Integrations

- Josh's Arcade Doom: THIS MAP, PROGRESS, kill counts.
- Project Brutality: weapon modes, upgrades, equipment cards.
- Corruption Cards: CARDS tab.
- Meteor Smash: the smash and its elements as alt-fire modes on the fists' ARMORY card, with a clip; found elements as fist upgrades in LOADOUT.
- Thermal Vision: its scope and palette keys on the heavy DMR's ARMORY card.
- Mods with SKILLS pages (Parry, Meteor Smash, Cook Grenades, Slide Dash, Thermal Vision, Satan's Recall and more): their pages under SKILLS.
- Gun Bonsai 0.11 dev build: SKILLS pages, with PDA Themes loaded.
- PDA Themes: more themes; Heretic and Hexen tabs.
- Ultimate Classic Minimap, GloryKills: hidden on the title screen.

## Credits

- Icons: Font Awesome 6 Free Solid, https://fontawesome.com. Icons CC BY 4.0, fonts SIL OFL 1.1.
- Typefaces, SIL OFL 1.1 (`OFL.txt`): Anton, IBM Plex Sans Condensed, Chakra Petch, Saira, Michroma.
- Stock level names: id Software, Nerve Software, Raven Software and Digital Café, from the engine's string table.
- Brutal Doom Platinum's modifier names and descriptions: its authors.
- The header's UAC badge: Project Brutality's, loaded from its archive.
- The autosave notice: cut from Doom's art, id Software's.
- `credits.txt` lists each file.

Mods can add themes, map styles, tabs and SKILLS pages: guide and examples in [pda_themes](https://github.com/joshuathorne/pda_themes).
