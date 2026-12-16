// Temporal Teleportation: the device's autosave.
// Setting: temporal_autosave (the SAVE tab, PDA Settings). Registered in mapinfo.txt.
//
// A save fires when both hold, at the active preset's numbers (Preset):
//   progress  `debt` reaches Threshold (secrets, first weapons, bosses, new sectors, time alive)
//   safety    no threat for Dwell tics, player steady, no arming event within the lockout
//
// Non-static: savegames and hub snapshots archive this handler (VkDoom p_saveg.cpp:1030), so the ledger
// survives a load and a hub return. WorldLoaded is skipped on a savegame restore (VkDoom events.cpp:662)
// and runs with IsReopen on a hub return, after the snapshot is restored (VkDoom g_level.cpp:1474, :1522).

class Temporal_Handler : EventHandler
{
	// Ledger
	private int debt;
	private int seenSecrets;
	private Array<Name> heldWeapons;	// weapon classes held at any point this level
	private bool weaponsKnown;		// false until the first poll records the held weapons
	private int seenKeys;
	private Array<int> visited;

	// Gate. quietSince is -1 while anything threatens.
	private int quietSince;
	private int lockUntil;

	// maptime of the last save request, -1 for none; drives the notice. Transient: maptime is
	// restored on load (VkDoom p_saveg.cpp:976), so a saved stamp would redraw the notice.
	private transient int noticeTic;

	private int lastSaveTic;
	private bool ready;

	// Debug readout. Transient: WriteFields skips only transient/meta/static fields (VkDoom symbols.cpp:398).
	transient int dbgActive, dbgLatent, dbgLooks;
	transient String dbgWhy;

	// Runs on every new level (VkDoom p_setup.cpp:466, events.cpp:281) and for a handler read from a save
	// or hub snapshot (VkDoom p_saveg.cpp:1032).
	override void OnRegister()
	{
		noticeTic = -1;
	}

	// Level entry

	override void WorldLoaded(WorldEvent e)
	{
		// Inventory carried in from another level sets the baseline.
		weaponsKnown = false;
		seenKeys = -1;
		if(e.IsReopen) return;

		// A new level constructs a fresh handler (VkDoom events.cpp:589-621), so every other field starts zeroed.
		seenSecrets = level.found_secrets;
		quietSince = -1;
		lastSaveTic = -100000;

		// G_InitNew sets GS_TITLELEVEL before the load and leaves GS_STARTUP alone (VkDoom g_level.cpp:648-655).
		ready = gamestate != GS_TITLELEVEL && !PDA_Bridge.Practice();
	}

	// Progress

	override void WorldThingDied(WorldEvent e)
	{
		if(!ready || !e || !e.Thing) return;

		let a = e.Thing;
		if(!a.bIsMonster && !a.bCountKill) return;

		// BOSS: Cyberdemon and Spider Mastermind tier (wadsrc cyberdemon.zs, spidermaster.zs; PB CyberDemon.zc).
		if(a.bBoss)
		{
			Credit(temporal_w_boss);
			Tally(0, 0, 1, 0);
		}
	}

	// Fires only when the special succeeded (VkDoom p_spec.cpp:183) and before it is cleared (:185-189).
	// A player's switches, crossings and shots, and shots aimed at a player, start ambushes, so they
	// arm the lockout and earn no credit.
	override void WorldLineActivated(WorldEvent e)
	{
		if(!ready || !e || !e.ActivatedLine || !e.Thing) return;

		int how = e.ActivationType;

		// The activator's own body: use from either side (VkDoom p_map.cpp:5840), a bump under
		// +CANPUSHWALLS (p_map.cpp:2330; player.zs:114), a crossing (p_map.cpp:2759-2761).
		if(how == SPAC_Use || how == SPAC_UseBack || how == SPAC_Push || how == SPAC_Cross)
		{
			if(e.Thing.player) Arm();
			return;
		}

		// Shots pass the hitscan's shooter (VkDoom p_trace.cpp:574, :579) or the missile's target
		// (p_map.cpp:2342); the missile itself under LEVEL2_MISSILESACTIVATEIMPACT (:2334-2338) and
		// for a +PCROSS missile (:2769).
		if(how == SPAC_Impact || how == SPAC_PCross)
		{
			Actor shooter = (e.Thing.bMissile && e.Thing.target) ? e.Thing.target : e.Thing;
			if(shooter.player || (shooter.target && shooter.target.player)) Arm();
		}
	}

	// Tick

	override void WorldTick()
	{
		if(!ready) { dbgWhy = "OFF ON THIS MAP"; return; }

		let p = players[consoleplayer];
		if(!p || !p.mo) return;

		Heard();
		Poll(p);
		Measure(p);
		Attempt();
		Trace();
	}

	// Every autosave restarts progress and the cooldown: a mod's checkpoint (Siren's map lines), ACS Autosave(),
	// the engine's level-start save and this device's own request. All of them set gameaction in RunNetSpecs,
	// before P_Ticker, and write at the top of the next G_Ticker (VkDoom d_net.cpp:2507, g_game.cpp:1169-1198,
	// :1272, :1327). Level.MakeAutoSave() sets it directly, so one called after this handler's tick goes unseen.
	private void Heard()
	{
		if(gameaction != ga_autosave) return;

		debt = 0;
		lastSaveTic = level.maptime;
		ClearTally();
	}

	private void Poll(PlayerInfo p)
	{
		// No secret event exists; the counter increments at VkDoom p_spec.cpp:643.
		int sec = level.found_secrets;
		if(sec > seenSecrets)
		{
			Credit(temporal_w_secret * (sec - seenSecrets));
			Tally(sec - seenSecrets, 0, 0, 0);
		}
		seenSecrets = sec;

		// Weapons and keys are polled: in single player a map pickup becomes the inventory item
		// (Inventory.CreateCopy returns self, VkDoom inventory.zs:417-436), so WorldThingDestroyed never fires.
		// A weapon earns credit once per class per level, so a drop and re-pickup earns nothing.
		// Only slotted weapons count: PB's taunt and ledge-grab items are slotless Weapons (VkDoom a_weapons.cpp:261).
		bool slots = HasSlots(p);
		int fresh = 0, key = 0;
		for(Inventory i = p.mo.Inv; i; i = i.Inv)
		{
			if(i is "Weapon")
			{
				if(!slots || !p.weapons.LocateWeapon(Weapon(i).GetClass())) continue;

				Name cls = i.GetClassName();
				if(heldWeapons.Find(cls) == heldWeapons.Size())
				{
					heldWeapons.Push(cls);
					if(weaponsKnown) fresh++;
				}
			}
			else if(i is "Key") key++;
		}
		if(slots) weaponsKnown = true;

		if(fresh > 0)
		{
			Credit(temporal_w_weapon * fresh);
			Tally(0, fresh, 0, 0);
		}

		// A key pickup arms the lockout: it often triggers an ambush whose monsters have no target yet.
		if(seenKeys >= 0 && key > seenKeys) Arm();
		seenKeys = key;

		// New sectors, per level, low weight. The level's first sector is the baseline.
		let sec2 = p.mo.CurSector;
		if(sec2)
		{
			int idx = sec2.Index();
			if(visited.Find(idx) == visited.Size())
			{
				if(visited.Size() > 0)
				{
					Credit(temporal_w_area);
					Tally(0, 0, 0, 1);
				}
				visited.Push(idx);
			}
		}

		// Time alive, credited once a second.
		if(level.maptime > 0 && (level.maptime % TICRATE) == 0)
			Credit(temporal_w_clock);
	}

	// A new pawn's slot table stays empty until its PostBeginPlay (VkDoom player.zs:202), which runs after
	// the first WorldTick (VkDoom p_tick.cpp:171-173).
	private bool HasSlots(PlayerInfo p)
	{
		for(int s = 0; s < PlayerPawn.NUM_WEAPON_SLOTS; s++)
			if(p.weapons.SlotSize(s) > 0) return true;
		return false;
	}

	private void Credit(int points)
	{
		if(points > 0) debt += points;
	}

	// Progress counts since the last autosave, for its note in the load list. Saved with `debt`,
	// which they explain.
	private int tSecret, tWeapon, tBoss, tArea;

	private void Tally(int secret, int weapon, int boss, int area)
	{
		tSecret += secret;
		tWeapon += weapon;
		tBoss   += boss;
		tArea   += area;
	}

	// Save note text; PDA_SaveStamp.Annotate strips the index separators.
	private String Reason() const
	{
		String s = "";

		if(tSecret > 0)
			s = Join(s, String.Format("%d secret%s", tSecret,
									  tSecret == 1 ? "" : "s"));
		if(tWeapon > 0)
			s = Join(s, String.Format("%d weapon%s", tWeapon,
									  tWeapon == 1 ? "" : "s"));
		if(tBoss > 0)
			s = Join(s, String.Format("%d boss%s", tBoss,
									  tBoss == 1 ? "" : "es"));

		// Areas only when nothing else counted.
		if(s.Length() == 0 && tArea > 0)
			s = String.Format("%d new area%s", tArea,
							  tArea == 1 ? "" : "s");

		if(s.Length() == 0) s = "time alive";

		return s;
	}

	private String Join(String a, String b) const
	{
		return a.Length() == 0 ? b : a .. ", " .. b;
	}

	// The active preset's number: temporal_autosave 1 is rarely, 3 often, any other value normal.
	clearscope static int Preset(int rarely, int normal, int often)
	{
		if(temporal_autosave == 1) return rarely;
		if(temporal_autosave == 3) return often;
		return normal;
	}

	// Progress points per save.
	clearscope static int Threshold()
	{
		return max(1, Preset(temporal_threshold_rarely, temporal_threshold_normal, temporal_threshold_often));
	}

	// Seconds between saves inside a map.
	clearscope static int Cooldown()
	{
		return max(1, Preset(temporal_cooldown_rarely, temporal_cooldown_normal, temporal_cooldown_often));
	}

	// Tics of quiet before a save.
	clearscope static int Dwell()
	{
		return max(0, Preset(temporal_dwell_rarely, temporal_dwell_normal, temporal_dwell_often));
	}

	// autosavecount is an engine cvar clamped to 0 and up (VkDoom g_game.cpp:2230-2234).
	clearscope static bool NoSlots()
	{
		return autosavecount == 0;
	}

	// True while the engine writes no autosave at all: DEM_CHECKAUTOSAVE's refusals that outlast a
	// moment (VkDoom d_net.cpp:2492-2503).
	clearscope static bool EngineRefuses()
	{
		return multiplayer || disableautosave >= 2 || NoSlots();
	}

	private void Arm()
	{
		lockUntil = level.maptime + max(0, Preset(temporal_lockout_rarely, temporal_lockout_normal, temporal_lockout_often));
	}

	// Threat
	//
	// One full sweep a tic costs 1-2 us (PB MAP02, 151 actors at STAT_DEFAULT).
	// Pass the statnum: the default walks all 128 stat lists (147 nodes vs 52 on PB MAP01).
	// A class filter still visits every node (Next() calls IsKindOf per node); only the statnum shortens the walk.

	private void Measure(PlayerInfo p)
	{
		int active = 0, latent = 0, looks = 0;
		double ar = temporal_threat_range, lr = temporal_latent_range;
		bool wantLatent = temporal_latent;

		ThinkerIterator it = ThinkerIterator.Create("Actor",
												   Thinker.STAT_DEFAULT);
		Actor a;
		while(a = Actor(it.Next()))
		{
			if(!a.bIsMonster && !a.bCountKill) continue;
			if(a.health <= 0 || a.bCorpse || a.bFriendly) continue;

			double d = a.Distance3D(p.mo);

			// Active: targeting the player, or `threshold` > 0 (set on damage, VkDoom p_interaction.cpp:906,
			// decays per A_Chase). bInCombat stays set for the whole level once seen; do not use it.
			if(a.target == p.mo || a.threshold > 0)
			{
				if(d <= ar) active++;
				continue;
			}

			// Latent: unwoken, within lr, and with line of sight. Without the sight test MAP01's start
			// counts 6 monsters through the first door and holds the gate shut.
			// SF_IGNOREVISIBILITY so invisibility does not read as safe.
			if(wantLatent && !a.target && d <= lr)
			{
				looks++;
				if(a.CheckSight(p.mo, SF_IGNOREVISIBILITY)) latent++;
			}
		}

		dbgActive = active;
		dbgLatent = latent;
		dbgLooks = looks;

		bool clear = (active == 0 && latent == 0) && Steady(p);

		if(clear)
		{
			if(quietSince < 0) quietSince = level.maptime;
		}
		else quietSince = -1;
	}

	// Player safety: alive, unhurt, not firing, grounded, off hazards, unmorphed, above the health floor.
	private bool Steady(PlayerInfo p)
	{
		if(p.playerstate != PST_LIVE) return false;
		if(p.mo.health <= 0) return false;
		if(p.morphtics > 0) return false;
		if(p.damagecount > 0 || p.poisoncount > 0 || p.hazardcount > 0)
			return false;
		if(p.attackdown || p.refire > 0) return false;
		if(!p.onground) return false;

		let s = p.mo.CurSector;
		if(s && (s.damageamount > 0 || (s.Flags & Sector.SECF_HAZARD)))
			return false;

		int floorPct = clamp(Preset(temporal_health_floor_rarely, temporal_health_floor_normal, temporal_health_floor_often), 0, 100);
		if(p.mo.health * 100 < p.mo.GetMaxHealth(true) * floorPct)
			return false;

		return true;
	}

	// Save

	private void Attempt()
	{
		if(temporal_autosave <= 0) { dbgWhy = "OFF"; return; }

		// disableautosave: 2 forbids all autosaves; 1 ("scripts only") permits this one.
		// Both are engine cvars (VkDoom g_game.cpp:2228-2230).
		if(disableautosave >= 2) { dbgWhy = "DISABLED"; return; }
		if(NoSlots()) { dbgWhy = "NO SLOTS"; return; }

		if(multiplayer) { dbgWhy = "MULTIPLAYER"; return; }

		// New-game checkpoint, one second into the first map. The two clocks agree only there:
		// G_InitNew zeroes both (VkDoom g_level.cpp:620-621), a level change only maptime (:1443).
		if(temporal_at_start && level.maptime == TICRATE && level.totaltime == TICRATE)
		{
			Fire("game start");
			return;
		}

		if(level.maptime - lastSaveTic < Cooldown() * TICRATE)
		{
			dbgWhy = "COOLDOWN";
			return;
		}

		if(debt < Threshold()) { dbgWhy = "NO PROGRESS"; return; }

		if(level.maptime < lockUntil) { dbgWhy = "ARMED"; return; }

		if(quietSince < 0)
		{
			dbgWhy = (dbgActive > 0 || dbgLatent > 0) ? "THREAT" : "UNSTEADY";
			return;
		}

		if(level.maptime - quietSince < Dwell())
		{
			dbgWhy = "SETTLING";
			return;
		}

		Fire(Reason());
	}

	// A note goes on the first autosave pending after the request, which is this device's own unless another
	// mod's request was already in flight. G_Ticker writes a pending save at its top, then runs RunNetSpecs and
	// UiTick (VkDoom g_game.cpp:1169-1198, :1272, :1320), and G_DoAutoSave sets autosavenum to the slot it wrote
	// (:2261-2262), so UiTick names the file the tic after it sees the save pending. UiTick runs under a menu.
	// A request with no save pending within SETTLE_TICS was refused and keeps no note.
	private transient String noteText;
	private transient int noteSeq;
	private transient ui int noteSeqSeen;
	private transient ui int noteWait;		// tics the request still waits for its save to go pending
	private transient ui bool noteWriting;	// its save is pending, written at the top of the next tic
	private transient ui int notePass;		// gametic of the last UiTick pass

	private void ArmNote(String note)
	{
		noteText = note;
		noteSeq++;
		ClearTally();
	}

	override void UiTick()
	{
		// A pass per game tic; see PDA_SaveStampHandler.UiTick.
		if(gametic == notePass) return;
		notePass = gametic;

		if(noteWriting)
		{
			noteWriting = false;
			SettleNote();
			return;
		}

		if(noteSeq != noteSeqSeen)
		{
			noteSeqSeen = noteSeq;
			noteWait = PDA_SaveStampHandler.SETTLE_TICS;
		}

		if(noteWait <= 0) return;

		if(gameaction == ga_autosave)
		{
			noteWait = 0;
			noteWriting = true;
		}
		else noteWait--;
	}

	// autosavenum is an engine cvar (VkDoom g_game.cpp:2226).
	private ui void SettleNote()
	{
		String file = PDA_SavePanel.AutoName(autosavenum);

		PDA_SaveStamp.Annotate(file, noteText);

		if(temporal_dev >= 3)
			Console.Printf("TTNOTE %s -> %s", file, noteText);
	}

	private void ClearTally()
	{
		tSecret = 0; tWeapon = 0; tBoss = 0; tArea = 0;
	}

	// temporal_dev 3: prints the gate state to stdout once a second, for headless verification.
	private void Trace()
	{
		if(temporal_dev < 3) return;
		if((level.maptime % TICRATE) != 0) return;

		Console.Printf(
			"TT t=%d %s prog=%d/%d act=%d lat=%d/%d quiet=%d/%d lock=%d cool=%d",
			level.maptime, dbgWhy.Length() > 0 ? dbgWhy : "-",
			debt, Threshold(), dbgActive, dbgLatent, dbgLooks,
			Quiet(), Dwell(), Locked(), Cooling());
	}

	// Autosave() (special 15, VkDoom actionspecials.h:16) goes through DEM_CHECKAUTOSAVE (VkDoom d_net.cpp:2492),
	// which refuses a dead player, multiplayer, demos, disableautosave >= 2 and autosavecount 0.
	// It also clears LEVEL2_NOAUTOSAVEHINT, which ZScript cannot write (Level.info.flags2 is readonly).
	// Level.MakeAutoSave() (VkDoom g_game.cpp:3157) skips those checks and saves a dead player, which the
	// engine reloads on every death while cl_restartondeath is false, the default (VkDoom g_game.cpp:1773-1776;
	// measured 13 reloads). Do not use it.
	// A refusal spends no progress, so the gate asks again next tic.
	// `note` is the save's text in the load list.
	private void Fire(String note)
	{
		if(gamestate != GS_LEVEL || gameaction != ga_nothing
		   || players[consoleplayer].playerstate != PST_LIVE)
		{
			dbgWhy = "BUSY";
			return;
		}

		dbgWhy = "SAVING";
		Autosave();
		debt = 0;
		lastSaveTic = level.maptime;
		ArmNote(note);

		// Stamped at the request; the write lands about PDA_SaveStampHandler.SETTLE_TICS later.
		noticeTic = level.maptime;
	}

	// Gate state accessors

	clearscope int Progress() const { return debt; }

	// Tics of quiet so far, -1 while something threatens.
	clearscope int Quiet() const
	{
		return quietSince < 0 ? -1 : level.maptime - quietSince;
	}

	clearscope int Locked() const
	{
		return max(0, lockUntil - level.maptime);
	}

	clearscope int Cooling() const
	{
		int c = Cooldown() * TICRATE - (level.maptime - lastSaveTic);
		return max(0, c);
	}

	// Autosave notice. Frame count and size are printed by tools/make_notice.py
	// (source: tools/art/doomspinskullbox.gif).
	const NOTE_FRAMES = 4;

	// Frame time in ms (mean of the gif's 120/100 ms). Uses MSTime, independent of the playsim.
	const NOTE_MS = 110;

	// Frame width / height, 37 / 36.
	const NOTE_ASPECT = 1.0278;
	// Icon height in canvas units.
	const NOTE_ICON_H = 32.2;

	// Virtual canvas for every position below.
	const NOTE_W = 1920.0;
	const NOTE_H = 1080.0;

	// Distance from the bottom edge to the notice's center, canvas units: above the row of
	// HUD panels mods draw along the bottom edge.
	const NOTE_UP   = 230.0;

	// Text scale multiplies NewSmallFont's glyph height.
	// NOTE_ICON_H, NOTE_TEXT and NOTE_GAP are tuned together; resize by scaling all three.
	const NOTE_TEXT = 1.68;
	const NOTE_GAP  = 14.0;		// icon to text, canvas units

	// Fade in/out duration, tics.
	const NOTE_FADE = 10;

	private ui void DrawNotice()
	{
		if(!temporal_notify || noticeTic < 0) return;

		int dur = max(20, temporal_notify_tics);
		int age = level.maptime - noticeTic;
		if(age < 0 || age > dur) return;

		double a = min(1.0, min(age, dur - age) / double(NOTE_FADE));
		if(a <= 0) return;

		Font f = newsmallfont;
		if(!f) return;

		// Animated ellipsis appended to the localized word: 0-3 dots, 300 ms each.
		int dots = int((MSTime() / 300) % 4);
		String word = StringTable.Localize("$TT_SAVING");
		for(int i = 0; i < dots; i++) word = word .. ".";

		double scl = NOTE_TEXT;
		double vw = NOTE_W / scl;
		double vh = NOTE_H / scl;

		// Icon and text centered as one block, measured with three dots so it holds still.
		double iconW = NOTE_ICON_H * NOTE_ASPECT;
		double textW = f.StringWidth(word .. "...") * scl;
		double total = iconW + NOTE_GAP + textW;

		double cy = NOTE_H - NOTE_UP;
		double x  = NOTE_W * 0.5 - total * 0.5;

		DrawSpin(x + iconW * 0.5, cy, NOTE_ICON_H, a);

		Screen.DrawText(f, Font.CR_GOLD,
						(x + iconW + NOTE_GAP) / scl,
						PDA_Text.MidTop(f, scl, cy, 0) / scl,
						word,
						DTA_VirtualWidthF, vw,
						DTA_VirtualHeightF, vh,
						DTA_KeepRatio, true,
						DTA_Alpha, a);
	}

	// Draws the spin icon centered on (cx, cy), canvas units. Look up by full path: an
	// 8-character lump name truncates and can match another mod's art.
	// The art is pre-colored by tools/make_notice.py; DTA_FillColor would stencil it flat.
	private ui void DrawSpin(double cx, double cy, double h, double a)
	{
		if(h <= 0) return;

		String nm = String.Format("graphics/tt_spin%d.png",
								  int((MSTime() / NOTE_MS) % NOTE_FRAMES));
		TextureID t = TexMan.CheckForTexture(nm, TexMan.Type_Any);
		if(!t.IsValid()) return;

		double w = h * NOTE_ASPECT;

		Screen.DrawTexture(t, false, cx - w * 0.5, cy - h * 0.5,
						   DTA_DestWidthF, w,
						   DTA_DestHeightF, h,
						   DTA_TopLeft, true,
						   DTA_VirtualWidthF, NOTE_W,
						   DTA_VirtualHeightF, NOTE_H,
						   DTA_KeepRatio, true,
						   DTA_Alpha, a);
	}

	override void RenderOverlay(RenderEvent e)
	{
		// A menu pauses the playsim (VkDoom p_tick.cpp:56-72); the notice and readout would freeze.
		if(Menu.GetCurrentMenu()) return;

		DrawNotice();

		if(temporal_dev <= 0) return;

		int y = 4;
		Row(4, y, Font.CR_WHITE, String.Format(
			"TEMPORAL  %s", dbgWhy.Length() > 0 ? dbgWhy : "-"));

		y += 10;
		Row(4, y, Progress() >= Threshold()
				   ? Font.CR_GREEN : Font.CR_DARKGRAY,
			String.Format("  progress %d / %d", Progress(),
						  Threshold()));

		y += 10;
		Row(4, y, (dbgActive > 0 || dbgLatent > 0)
				   ? Font.CR_RED : Font.CR_GREEN,
			String.Format("  threat %d active  %d latent (%d traced)",
						  dbgActive, dbgLatent, dbgLooks));

		if(temporal_dev < 2) return;

		y += 10;
		int q = Quiet();
		Row(4, y, q >= Dwell() ? Font.CR_GREEN : Font.CR_GOLD,
			String.Format("  quiet %s / %d",
						  q < 0 ? "-" : String.Format("%d", q),
						  Dwell()));

		y += 10;
		Row(4, y, Font.CR_DARKGRAY, String.Format(
			"  lock %d   cool %d   secrets %d   areas %d",
			Locked(), Cooling(), seenSecrets, visited.Size()));
	}

	private ui void Row(int x, int y, int col, String s)
	{
		Screen.DrawText(smallfont, col, x, y, s);
	}
}
