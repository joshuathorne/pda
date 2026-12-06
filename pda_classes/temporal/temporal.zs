// Temporal Teleportation: the device's autosave.
// Settings: screens/tabautosave.txt. Guide page: temporal_guide.zs. Registered in mapinfo.txt.
//
// A save fires when both hold:
//   progress  `debt` reaches temporal_threshold (secrets, first weapons, bosses, new sectors, time alive)
//   safety    no threat for temporal_dwell tics, player steady, no arming event within temporal_lockout tics
//
// Non-static: the save file archives this handler (p_saveg.cpp:1030), so the ledger survives a load.
// WorldLoaded is skipped for a non-static handler on a savegame restore (events.cpp:662), so the
// per-level reset runs on fresh levels only.

class Temporal_Handler : EventHandler
{
	// Ledger
	private int debt;
	private int seenSecrets;
	private int seenWeapons;
	private int seenKeys;
	private Array<int> visited;

	// Gate. quietSince is -1 while anything threatens.
	private int quietSince;
	private int lockUntil;

	// maptime of the last save request, -1 for none. Drives the on-screen notice only.
	private int noticeTic;

	// Saver. A pending request is retried: G_MakeAutoSave and Autosave both no-op silently while
	// a gameaction is pending, and WorldUnloaded's ga_completed overwrites it (g_level.cpp:804 vs :846).
	private int lastSaveTic;
	private bool pending;
	private bool startDone;
	private bool ready;

	// Debug readout. Transient: WriteFields skips only transient/meta/static fields (symbols.cpp:398).
	transient int dbgActive, dbgLatent, dbgLooks;
	transient String dbgWhy;

	// Per-level reset

	override void WorldLoaded(WorldEvent e)
	{
		debt = 0;
		seenSecrets = level.found_secrets;
		seenWeapons = -1;
		seenKeys = -1;
		visited.Clear();
		ClearTally();
		noteWait = 0;
		quietSince = -1;
		lockUntil = 0;
		lastSaveTic = -100000;
		noticeTic = -1;
		pending = false;
		ready = true;

		// totaltime is 0 on a new game's first map: G_InitNew zeroes it (g_level.cpp:621) and only
		// P_Ticker advances it (p_tick.cpp:184). The engine never autosaves a new game.
		startDone = level.totaltime > 0 || gamestate == GS_TITLELEVEL;
	}

	// Progress

	override void WorldThingDied(WorldEvent e)
	{
		if(!ready || !e || !e.Thing) return;

		let a = e.Thing;
		if(!a.bIsMonster && !a.bCountKill) return;

		// Boss: engine flag or SpawnHealth >= 1000, so monster packs need no class list.
		if(a.bBoss || a.SpawnHealth() >= 1000)
		{
			Credit(temporal_w_boss);
			Tally(0, 0, 1, 0);
		}
	}

	// Fires only when the special succeeded (p_spec.cpp:183) and before it is cleared (:185-189).
	// Switches, crossings and impacts start ambushes, so they arm the lockout and earn no credit.
	override void WorldLineActivated(WorldEvent e)
	{
		if(!ready || !e || !e.ActivatedLine) return;

		if(e.ActivationType == SPAC_Use || e.ActivationType == SPAC_Cross
		   || e.ActivationType == SPAC_Impact)
			Arm();
	}

	// Tick

	override void WorldTick()
	{
		if(!ready) return;

		let p = players[consoleplayer];
		if(!p || !p.mo) return;

		Poll(p);
		Measure(p);
		Attempt(p);
		SettleNote();
		Trace();
	}

	private void Poll(PlayerInfo p)
	{
		// No secret event exists; the counter increments at p_spec.cpp:643.
		int sec = level.found_secrets;
		if(sec > seenSecrets)
		{
			Credit(temporal_w_secret * (sec - seenSecrets));
			Tally(sec - seenSecrets, 0, 0, 0);
		}
		seenSecrets = sec;

		// Weapons and keys are polled: in single player a map pickup becomes the inventory item
		// (Inventory.CreateCopy returns self, inventory.zs:449-458), so WorldThingDestroyed never fires.
		int wep = 0, key = 0;
		for(Inventory i = p.mo.Inv; i; i = i.Inv)
		{
			if(i is "Weapon") wep++;
			else if(i is "Key") key++;
		}

		if(seenWeapons >= 0 && wep > seenWeapons)
		{
			Credit(temporal_w_weapon * (wep - seenWeapons));
			Tally(0, wep - seenWeapons, 0, 0);
		}
		seenWeapons = wep;

		// A key pickup arms the lockout: it often triggers an ambush whose monsters have no target yet.
		if(seenKeys >= 0 && key > seenKeys) Arm();
		seenKeys = key;

		// New sectors, per level, low weight.
		let sec2 = p.mo.CurSector;
		if(sec2)
		{
			int idx = sec2.Index();
			if(visited.Find(idx) == visited.Size())
			{
				visited.Push(idx);
				Credit(temporal_w_area);
				Tally(0, 0, 0, 1);
			}
		}

		// Time alive, credited once a second.
		if(level.maptime > 0 && (level.maptime % TICRATE) == 0)
			Credit(temporal_w_clock);
	}

	private void Credit(int points)
	{
		if(points > 0) debt += points;
	}

	// Progress counts for the save note shown in the load list.
	private int tSecret, tWeapon, tBoss, tArea;

	private void Tally(int secret, int weapon, int boss, int area)
	{
		tSecret += secret;
		tWeapon += weapon;
		tBoss   += boss;
		tArea   += area;
	}

	// Save note text. Must not contain "|" or ">", the index separators.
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

		if(s.Length() == 0) s = "quiet progress";

		return s;
	}

	private String Join(String a, String b) const
	{
		return a.Length() == 0 ? b : a .. ", " .. b;
	}

	private void Arm()
	{
		lockUntil = level.maptime + max(0, temporal_lockout);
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

			// Active: targeting the player, or `threshold` > 0 (set on damage, p_interaction.cpp:906,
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

		int floorPct = clamp(temporal_health_floor, 0, 100);
		if(p.mo.health * 100 < p.mo.GetMaxHealth(true) * floorPct)
			return false;

		return true;
	}

	// Save

	private void Attempt(PlayerInfo p)
	{
		if(pending)
		{
			if(Fire()) pending = false;
			return;
		}

		if(!temporal_enabled) { dbgWhy = "OFF"; return; }

		// disableautosave: 2 forbids all autosaves; 1 ("scripts only") permits this one.
		let dis = CVar.FindCVar("disableautosave");
		if(dis && dis.GetInt() >= 2) { dbgWhy = "DISABLED"; return; }

		let cnt = CVar.FindCVar("autosavecount");
		if(cnt && cnt.GetInt() == 0) { dbgWhy = "NO SLOTS"; return; }

		if(multiplayer) { dbgWhy = "MULTIPLAYER"; return; }

		// New-game checkpoint, one second into the first map.
		if(!startDone && temporal_at_start && level.maptime > TICRATE)
		{
			startDone = true;
			Want();
			return;
		}

		if(level.maptime - lastSaveTic < max(1, temporal_cooldown) * TICRATE)
		{
			dbgWhy = "COOLDOWN";
			return;
		}

		if(debt < max(1, temporal_threshold)) { dbgWhy = "NO PROGRESS"; return; }

		if(level.maptime < lockUntil) { dbgWhy = "ARMED"; return; }

		if(quietSince < 0)
		{
			dbgWhy = (dbgActive > 0) ? "THREAT" : "UNSTEADY";
			return;
		}

		if(level.maptime - quietSince < max(0, temporal_dwell))
		{
			dbgWhy = "SETTLING";
			return;
		}

		dbgWhy = "SAVING";
		Want();
	}

	private void Want()
	{
		debt = 0;
		lastSaveTic = level.maptime;
		ArmNote();
		if(!Fire()) pending = true;
	}

	// Save note, published on the `pda_save_notes` cvar for the load list.
	// G_DoAutoSave sets `autosavenum` to the slot it writes (g_game.cpp:2262-2265). The save
	// completes before WorldTick runs (g_game.cpp:1167 vs :1323), so a change in autosavenum
	// is the only signal. With one slot it never moves and slot 0 is correct.
	private int noteSlotWas;
	private int noteWait;

	private void ArmNote()
	{
		let n = CVar.FindCVar("autosavenum");
		noteSlotWas = n ? n.GetInt() : -1;

		// Tics before reading autosavenum back. Measured: 3 read the old slot.
		noteWait = 12;
	}

	private void SettleNote()
	{
		if(noteWait <= 0) return;
		if(--noteWait > 0) return;

		let n = CVar.FindCVar("autosavenum");
		let c = CVar.FindCVar("autosavecount");
		if(!n)
		{
			if(temporal_dev >= 3)
				Console.Printf("TTNOTE autosavenum unreadable");
			return;
		}

		int slot = n.GetInt();
		int count = c ? c.GetInt() : 4;

		if(temporal_dev >= 3)
			Console.Printf("TTNOTE settle slot=%d was=%d count=%d",
						   slot, noteSlotWas, count);

		// Slot unchanged with more than one slot: the engine refused the save.
		if(slot == noteSlotWas && count > 1) { ClearTally(); return; }

		Record(String.Format("auto%02d.zds", slot), Reason());
		ClearTally();
	}

	private void ClearTally()
	{
		tSecret = 0; tWeapon = 0; tBoss = 0; tArea = 0;
	}

	// Writes one record, replacing that slot's previous one. Capped at 24 records.
	private void Record(String key, String note)
	{
		let c = CVar.FindCVar("pda_save_notes");
		if(!c || key.Length() == 0 || note.Length() == 0) return;

		Array<String> recs;
		String raw = c.GetString();
		raw.Split(recs, "|", TOK_SKIPEMPTY);

		String s = key .. ">" .. note;
		int kept = 0;

		for(int i = 0; i < recs.Size() && kept < 23; i++)
		{
			Array<String> kv;
			recs[i].Split(kv, ">");

			if(kv.Size() < 2 || kv[0] == key) continue;

			s = s .. "|" .. recs[i];
			kept++;
		}

		c.SetString(s);

		if(temporal_dev >= 3)
			Console.Printf("TTNOTE %s -> %s", key, note);
	}

	// temporal_dev 3: prints the gate state to stdout once a second, for headless verification.
	private void Trace()
	{
		if(temporal_dev < 3) return;
		if((level.maptime % TICRATE) != 0) return;

		Console.Printf(
			"TT t=%d %s prog=%d/%d act=%d lat=%d/%d quiet=%d/%d lock=%d cool=%d",
			level.maptime, dbgWhy.Length() > 0 ? dbgWhy : "-",
			debt, max(1, temporal_threshold), dbgActive, dbgLatent, dbgLooks,
			Quiet(), max(0, temporal_dwell), Locked(), Cooling());
	}

	// Autosave() (special 15, actionspecials.h:16) goes through DEM_CHECKAUTOSAVE (d_net.cpp:2492),
	// which refuses a dead player, multiplayer, demos, disableautosave >= 2 and autosavecount 0.
	// It also clears LEVEL2_NOAUTOSAVEHINT, which ZScript cannot write (Level.info.flags2 is readonly).
	// Level.MakeAutoSave() (g_game.cpp:3157) skips those checks and saves a dead player, which the
	// engine reloads on every death while cl_restartondeath is false, the default (g_game.cpp:1773-1776;
	// measured 13 reloads). Do not use it.
	private bool Fire()
	{
		if(gamestate != GS_LEVEL) return false;
		if(gameaction != ga_nothing) return false;
		if(players[consoleplayer].playerstate != PST_LIVE) return false;

		Autosave();

		// Stamped at the request; the write lands about 12 tics later.
		noticeTic = level.maptime;
		return true;
	}

	// Gate state accessors

	clearscope int Active() const { return dbgActive; }
	clearscope int Latent() const { return dbgLatent; }
	clearscope int Progress() const { return debt; }
	clearscope String Why() const { return dbgWhy; }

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
		int c = max(1, temporal_cooldown) * TICRATE - (level.maptime - lastSaveTic);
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

	// Distance from the bottom edge, canvas units.
	const NOTE_UP   = 130.0;

	// Text scale multiplies the font's glyph height (NewSmallFont, ~13 px).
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

		// Animated ellipsis appended to the localised word: 0-3 dots, 300 ms each.
		int dots = int((MSTime() / 300) % 4);
		String word = StringTable.Localize("$TT_SAVING");
		for(int i = 0; i < dots; i++) word = word .. ".";

		double scl = NOTE_TEXT;
		double vw = NOTE_W / scl;
		double vh = NOTE_H / scl;

		// Icon and text centred as one block, measured with three dots so it holds still.
		double iconW = NOTE_ICON_H * NOTE_ASPECT;
		double textW = f.StringWidth(word .. "...") * scl;
		double total = iconW + NOTE_GAP + textW;

		double cy = NOTE_H - NOTE_UP;
		double x  = NOTE_W * 0.5 - total * 0.5;

		DrawSpin(x + iconW * 0.5, cy, NOTE_ICON_H, a);

		Screen.DrawText(f, Font.CR_GOLD,
						(x + iconW + NOTE_GAP) / scl,
						(cy - f.GetHeight() * scl * 0.5) / scl,
						word,
						DTA_VirtualWidthF, vw,
						DTA_VirtualHeightF, vh,
						DTA_KeepRatio, true,
						DTA_Alpha, a);
	}

	// Draws the spin icon centred on (cx, cy), canvas units. Look up by full path: an
	// 8-character lump name truncates and can match another mod's art.
	// The art is pre-coloured by tools/make_notice.py; DTA_FillColor would stencil it flat.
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
		// A menu pauses the playsim (p_tick.cpp:56-72); the notice and readout would freeze.
		if(!Menu.GetCurrentMenu()) DrawNotice();

		if(temporal_dev <= 0) return;

		if(Menu.GetCurrentMenu()) return;

		int y = 4;
		Row(4, y, Font.CR_WHITE, String.Format(
			"TEMPORAL  %s", dbgWhy.Length() > 0 ? dbgWhy : "-"));

		y += 10;
		Row(4, y, Progress() >= max(1, temporal_threshold)
				   ? Font.CR_GREEN : Font.CR_DARKGRAY,
			String.Format("  progress %d / %d", Progress(),
						  max(1, temporal_threshold)));

		y += 10;
		Row(4, y, (dbgActive > 0 || dbgLatent > 0)
				   ? Font.CR_RED : Font.CR_GREEN,
			String.Format("  threat %d active  %d latent (%d traced)",
						  dbgActive, dbgLatent, dbgLooks));

		if(temporal_dev < 2) return;

		y += 10;
		int q = Quiet();
		Row(4, y, q >= max(0, temporal_dwell) ? Font.CR_GREEN : Font.CR_GOLD,
			String.Format("  quiet %s / %d",
						  q < 0 ? "-" : String.Format("%d", q),
						  max(0, temporal_dwell)));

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
