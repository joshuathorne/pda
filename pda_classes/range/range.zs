// Training range. Fires one parryable shot at a time from a fixed distance and grades the catch.
// Partners are chosen by class name; monster packs reroll editor numbers on every load.

// The sparring partners: on Project Brutality, the rows of rangemon.txt (CLASS|PROJECTILE|SPEED|SPRITE,
// tools/make_rangelist.py) the stack can spawn and draw; otherwise the game's own monsters, whose
// shots are unnamed.
class ParryRange_Roster
{
	Array<String> cls;
	Array<String> shot;
	Array<String> speed;
	Array<String> art;
	Array<bool> ranged;

	// Null when the lump is missing.
	clearscope static ParryRange_Roster Read()
	{
		if (!PDA_Presence.Brutality())
			return FromGame();

		int lump = Wads.CheckNumForFullName("rangemon.txt");
		if (lump < 0)
			return null;

		let r = new("ParryRange_Roster");

		Array<String> lines;
		String all = Wads.ReadLump(lump);
		all.Split(lines, "\n");

		for (int i = 0; i < lines.Size(); i++)
		{
			String line = lines[i];
			line.Replace("\r", "");
			if (line.Mid(0, 1) == "#")
				continue;

			Array<String> bits;
			line.Split(bits, "|");
			if (bits.Size() < 4)
				continue;

			class<Actor> c = bits[0];
			if (!c || !PDA_Monsters.Real(c))
				continue;

			TextureID t = ParryRange_Picker.ArtForRow(bits[3], bits[0]);
			if (!t.IsValid())
				continue;

			r.cls.Push(bits[0]);
			r.shot.Push(bits[1]);
			r.speed.Push(bits[2]);
			r.art.Push(bits[3]);
			r.ranged.Push(bits[1].Length() > 0);
		}

		return r;
	}

	private clearscope static ParryRange_Roster FromGame()
	{
		let r = new("ParryRange_Roster");

		Array<class<Actor> > list;
		PDA_Monsters.List(list);

		for (int i = 0; i < list.Size(); i++)
		{
			if (PDA_Monsters.Hazard(list[i]))
				continue;

			// Sprite and frame, as rangemon.txt names them.
			String front = PDA_SpriteFrame.FromClass(list[i]);

			r.cls.Push(list[i].GetClassName());
			r.shot.Push("");
			r.speed.Push("0");
			r.art.Push(front.Left(5));
			r.ranged.Push(GetDefaultByType(list[i]).MissileState != null);
		}

		return r;
	}

	// The class's row, or -1.
	clearscope int Row(String c) const
	{
		for (int i = 0; i < cls.Size(); i++)
		{
			if (cls[i] ~== c)
				return i;
		}

		return -1;
	}
}

class ParryRange_Handler : EventHandler
{
	const RANGE_MAP = "PARRYRNG";

	// Map coordinates. tools/make_range.py reads every const below and fails when
	// one lands off the deck or in the wrong pen.

	// Pen rows alternate sides of the firing line (y = 0), starting LANE_HALF out,
	// so no pen monster spawns on the partner's line of fire.
	const LANE_HALF = 96.0;

	// Ranged pen, east of the blockmonsters line (make_range.py PEN_EDGE): PEN_COLS slots per row.
	const PEN_X0    = 96;
	const PEN_DX    = 96;
	const PEN_DY    = 64;
	const PEN_COLS  = 5;
	const PEN_SLOTS = 35;

	// Melee pen, west of the blockmonsters line: MELEE_ROWS slots per column.
	const MELEE_X0    = -256;
	const MELEE_DX    = 64;
	const MELEE_DY    = 64;
	const MELEE_ROWS  = 6;
	const MELEE_SLOTS = 24;

	// Partner on the firing line: melee reach in cancel mode, otherwise far
	// enough to force ranged attacks.
	const NEAR_X = -256.0;
	const FAR_X  = 384.0;

	// Drill dials: OptionMenuItemParryRangeSlider shows these bounds and Fire clamps to them.
	const SPEED_MIN    = 2.0;		// map units per tic
	const SPEED_MAX    = 80.0;
	const SPEED_STEP   = 2.0;
	const DIST_MIN     = 64.0;		// map units
	const DIST_MAX     = 1024.0;
	const DIST_STEP    = 32.0;
	const INTERVAL_MIN = 35;		// tics
	const INTERVAL_MAX = 280;
	const INTERVAL_STEP = 35;

	// Slider bounds and step for a drill dial; zeros for any other cvar.
	clearscope static double, double, double Bounds(Name dial)
	{
		switch (dial)
		{
			case 'parryrange_speed':    return SPEED_MIN, SPEED_MAX, SPEED_STEP;
			case 'parryrange_distance': return DIST_MIN, DIST_MAX, DIST_STEP;
			case 'parryrange_interval': return INTERVAL_MIN, INTERVAL_MAX, INTERVAL_STEP;
		}

		return 0, 0, 0;
	}

	// Tics between shots.
	clearscope static int Interval()
	{
		return clamp(parryrange_interval, INTERVAL_MIN, INTERVAL_MAX);
	}

	private bool  inFlight;        // a shot awaits its grade
	private Actor shot;            // the shot in flight; null once destroyed
	private int   nextTic;         // maptime of the next shot
	private int   fired, caught, streak, best;

	private ParryRange_Roster partners;	// null when rangemon.txt is missing
	private Actor partner;
	private String placed;         // class name of the partner last spawned
	private Array<Actor> melee;    // melee pen partners, healed every tic

	// Plinth centre and top; tools/make_range.py builds the block from these and checks
	// it stays inside the start view and off the firing line.
	// Its lines block the use trace, so the use-hook's box covers the west face (make_range.py checks it).
	const PLINTH_X = -384.0;	// centre of the block
	const PLINTH_Y = 72.0;
	const PLINTH_TOP = 40.0;	// top height

	const PED_X = -436.0;		// use-hook centre
	const PED_Y = 72.0;

	// maptime to open the picker on arrival; 0 = done.
	private int openAt;

	// maptime to run SkipIntro; 0 = done.
	private int skipAt;

	// Notices printed once per visit.
	private bool saidSuppressed;

	clearscope static bool OnRangeMap()
	{
		return level.MapName == RANGE_MAP;
	}

	// The drills key on consoleplayer, so a multiplayer game leaves the range inert.
	clearscope static bool OnRange()
	{
		return OnRangeMap() && !multiplayer;
	}

	// Range controls arrive as netevents from menu items and keybinds.
	override void NetworkProcess(ConsoleEvent e)
	{
		if (!OnRange())
			return;

		if (e.Name == 'parryrange_next')
			Step(1);
		else if (e.Name == 'parryrange_prev')
			Step(-1);
		else if (e.Name == 'parryrange_respawn')
			PlacePartner(PartnerName());
	}

	// Steps from the partner on the field and writes its name back, so the
	// preview card and the next visit follow.
	private void Step(int dir)
	{
		int n = partners ? partners.cls.Size() : 0;
		if (n == 0)
			return;

		// A partner off the roster steps to the first or last row.
		int at = partners.Row(placed);
		int next = at < 0 ? (dir > 0 ? 0 : n - 1) : ((at + dir) % n + n) % n;

		PartnerCvar().SetString(partners.cls[next]);
		PlacePartner(PartnerName());
	}

	override void WorldLoaded(WorldEvent e)
	{
		if (OnRangeMap() && multiplayer)
			Console.Printf("\cg%s", StringTable.Localize("$RANGE_SINGLE_PLAYER"));

		if (!OnRange())
			return;

		nextTic = level.maptime + 70;

		// Buddha keeps WorldThingDamaged firing; god zeroes damage and the engine
		// skips the event unless realdamage > 0 (VkDoom p_interaction.cpp:1529-1534).
		let p = players[consoleplayer];
		if (p && p.mo)
			p.cheats |= CF_BUDDHA;

		// IntroductionSequence makes PB_RespectIfNeeded (BaseWeapon_Functions.zsc)
		// skip the helmet animation. Looked up by name so the mod loads without PB.
		// Leaves the player's archived PB_NoHelmetAnimation cvar untouched.
		String introTok = "IntroductionSequence";
		let introCls = (class<Inventory>)(introTok);

		if (p && p.mo && introCls)
			p.mo.GiveInventory(introCls, 1);

		// A menu opened during the level fade-in is dismissed with it.
		openAt = level.maptime + 12;
		skipAt = level.maptime + 2;

		Console.Printf("\n\cd%s\c-  %s  %s", StringTable.Localize("$RANGE_TITLE"),
		               StringTable.Localize("$RANGE_FLOOR_BANDS"), StringTable.Localize("$RANGE_USE_PEDESTAL"));

		LoadRoster();

		// One On One skips parryrange_monsters and parryrange_melee and prints that
		// it did; both are archived and may hold an old list.
		if (parryrange_solo)
		{
			if (Trim(parryrange_monsters).Length() > 0 || Trim(parryrange_melee).Length() > 0)
				Console.Printf(Says("$RANGE_SOLO_SKIPS_PEN"));
		}
		else
		{
			SpawnPartners();
		}

		PlacePartner(PartnerName());

		// Spawned at runtime; editor numbers belong to the loaded monster pack.
		Actor.Spawn("ParryRange_Pedestal", (PED_X, PED_Y, 0));
	}

	// Exit line: height and distance below the top edge, design units.
	const EXIT_H   = 17.0;
	const EXIT_TOP = 8.0;

	// How to leave.
	override void RenderOverlay(RenderEvent e)
	{
		if (!OnRange() || automapactive || Menu.GetCurrentMenu())
			return;

		double W = Screen.GetWidth();
		double u = PDA_Layout.Scale(W, Screen.GetHeight());
		Font f = PDA_Page.ReadFace(PDA_Page.DeviceFace(null));

		PDA_Text.Draw(f, StringTable.Localize("$RANGE_LEAVE"), W * 0.5, EXIT_TOP * u, Font.CR_GRAY,
		              PDA_Text.Scale(f, EXIT_H, u), true, 0.7);
	}

	// player.cheats travels through ChangeLevel. A new game rebuilds player_t
	// (VkDoom g_level.cpp:494-503) and a load restores the saved cheats.
	override void WorldUnloaded(WorldEvent e)
	{
		if (!OnRange())
			return;

		let p = players[consoleplayer];
		if (p)
			p.cheats &= ~CF_BUDDHA;
	}

	// Cuts PB's weapon respect animation short; it plays whenever level.time == 0
	// (BaseWeapon_Functions.zsc). The tokens are PB's LedgeClimb abort cleanup (BaseWeapon.zc);
	// snapping the psprite with CantDoAction left in place soft-locks the player.
	// Suppressing it needs PB's weapon field `respected`, which would fail the load without PB.
	private void SkipIntro()
	{
		let p = players[consoleplayer];
		if (!p || !p.mo)
			return;

		Array<String> toks;
		toks.Push("CantDoAction");
		toks.Push("DoingHelmetAnim");
		toks.Push("PB_NoEffectInvul");
		toks.Push("sae_extcam");
		toks.Push("sae_deathcam");
		toks.Push("Zoomed");

		for (int i = 0; i < toks.Size(); i++)
		{
			// Looked up by name so the mod loads without PB.
			let c = (class<Inventory>)(toks[i]);
			if (!c)
				continue;

			let it = p.mo.FindInventory(c);
			if (it)
				it.Destroy();
		}

		let w = p.ReadyWeapon;
		if (!w)
			return;

		// Ready3 is PB's ready loop; Ready covers other weapons.
		State rd = w.FindStateByString("Ready3");
		if (!rd)
			rd = w.FindStateByString("Ready");

		if (rd)
			p.SetPsprite(PSP_WEAPON, rd);
	}

	private void LoadRoster()
	{
		partners = ParryRange_Roster.Read();
		if (!partners)
		{
			Console.Printf("\cg%s", StringTable.Localize("$RANGE_ROSTER_MISSING"));
			return;
		}

		int shots = 0;
		for (int i = 0; i < partners.shot.Size(); i++)
		{
			if (partners.shot[i].Length() > 0)
				shots++;
		}

		if (shots > 0)
			Console.Printf(Says("$RANGE_ROSTER_COUNT"), partners.cls.Size(), shots);
		else
			Console.Printf(Says("$RANGE_ROSTER_TOTAL"), partners.cls.Size());
	}

	// The class's tag, or its name when it has none (VkDoom p_mobj.cpp:7886-7906).
	private clearscope static String TagOf(String cls)
	{
		class<Actor> c = (class<Actor>)(cls);
		return c ? GetDefaultByType(c).GetTag() : cls;
	}

	// Console line prefixed with the range's name; `id` is a LANGUAGE format string.
	private clearscope static String Says(String id, bool warn = false)
	{
		return String.Format("%s%s\c-: ", warn ? "\cg" : "\cd", StringTable.Localize("$RANGE_NAME"))
		       .. StringTable.Localize(id);
	}

	// Opens the picker for the pedestal (play -> ui), for the sending player only (VkDoom events.cpp:1629).
	// By class name: M_SetMenu creates a GenericMenu subclass with no descriptor (VkDoom menu.cpp:572-585).
	// The override inherits ui scope (VkDoom events.zs:195); writing `ui` on it fails to
	// compile with "Attempt to change scope for virtual function".
	override void InterfaceProcess(ConsoleEvent e)
	{
		if (e.Name == 'parryrange_pick')
			Menu.SetMenu('ParryRange_Picker');
	}

	// One On One: removes what a partner summons.
	// The event arrives on the thing's first tick (VkDoom dthinker.cpp:601-610, p_mobj.cpp:5100).
	override void WorldThingSpawned(WorldEvent e)
	{
		if (!OnRange() || !parryrange_solo)
			return;

		let mo = e.Thing;
		if (!mo || !mo.bISMONSTER || mo == partner)
			return;

		Remove(mo);

		if (!saidSuppressed)
		{
			saidSuppressed = true;
			Console.Printf(Says("$RANGE_SOLO_REMOVES"));
		}
	}

	// Takes a monster off the map and out of the level's kill total.
	private void Remove(Actor mo)
	{
		if (!mo)
			return;

		mo.ClearCounters();
		mo.Destroy();
	}

	// Spawns `named` on the firing line. Any class in the stack works, so
	// melee-only monsters serve for cancel practice.
	private void PlacePartner(String named)
	{
		Remove(partner);

		// One On One also removes the map's own monsters, whose attacks otherwise
		// drive the cancel countdown.
		if (parryrange_solo)
		{
			Array<Actor> doomed;
			let it = ThinkerIterator.Create("Actor", Thinker.STAT_DEFAULT);
			Actor mo;
			while (mo = Actor(it.Next()))
			{
				if (mo.bISMONSTER && mo.health > 0)
					doomed.Push(mo);
			}

			for (int i = 0; i < doomed.Size(); i++)
				Remove(doomed[i]);
		}

		partner = SpawnByName(named, (Cancelling() ? NEAR_X : FAR_X, 0.0, 0.0));
		if (!partner)
			return;

		placed = named;
		partner.angle = 180;

		// MinMissileChance 0 makes A_Chase take every ranged opening (default 200
		// declines most).
		if (!Cancelling())
			partner.MinMissileChance = 0;

		// The partner's name, with its shot in parentheses unless it is melee-only.
		String label = TagOf(named);
		int at = partners ? partners.Row(named) : -1;
		if (at >= 0 && partners.shot[at].Length() > 0)
			label = String.Format("%s (%s)", label, TagOf(partners.shot[at]));

		Console.Printf(Says(Cancelling() ? "$RANGE_PARTNER_CANCEL" : "$RANGE_PARTNER_FIRING_LINE"), label);
	}

	// Cancel mode: Arcade Doom drives the cancel countdown.
	clearscope static bool Cancelling()
	{
		return parryrange_cancel && PDA_Presence.Arcade();
	}

	// Where the chosen partner is stored. Configs are shared between stacks with and without PB.
	clearscope static CVar PartnerCvar()
	{
		return CVar.FindCVar(PDA_Presence.Brutality() ? 'parryrange_partner' : 'parryrange_partner_vanilla');
	}

	// The chosen partner; empty takes the first roster row, and so does a name off the roster
	// without PB.
	clearscope static String PartnerName()
	{
		String n = Trim(PartnerCvar().GetString());
		let r = ParryRange_Roster.Read();

		if (n.Length() > 0 && (PDA_Presence.Brutality() || r.Row(n) >= 0))
			return n;

		return r && r.cls.Size() > 0 ? r.cls[0] : "";
	}

	private clearscope static String Trim(String s)
	{
		int a = 0, b = int(s.Length());
		while (a < b && s.Mid(a, 1) == " ") a++;
		while (b > a && s.Mid(b - 1, 1) == " ") b--;
		return s.Mid(a, b - a);
	}

	// Runtime class lookup on a trimmed name; a name absent from the stack returns null.
	private Actor SpawnByName(String n, vector3 at)
	{
		if (n.Length() == 0)
			return null;

		class<Actor> c = (class<Actor>)(n);
		if (!c)
		{
			Console.Printf(Says("$RANGE_NO_SUCH_MONSTER", true), n);
			return null;
		}

		let mo = Actor.Spawn(c, at);
		if (!mo)
			Console.Printf(Says("$RANGE_WOULD_NOT_SPAWN", true), n);

		return mo;
	}

	private void SpawnPartners()
	{
		int pen = SpawnList(parryrange_monsters, false);
		if (pen > 0)
			Console.Printf(Says("$RANGE_PEN_COUNT"), pen);

		int near = SpawnList(parryrange_melee, true);
		if (near > 0)
			Console.Printf(Says("$RANGE_MELEE_COUNT"), near);
	}

	// Entries are NAME or NAME*COUNT ("PB_KnightGK*20, PB_MancubusGK*10"), filling
	// the melee pen or the ranged pen slot by slot. Returns the number spawned.
	private int SpawnList(String list, bool meleePen)
	{
		Array<String> entries;
		list.Split(entries, ",");

		int cap = meleePen ? MELEE_SLOTS : PEN_SLOTS;
		int slot = 0;

		for (int i = 0; i < entries.Size(); i++)
		{
			String raw = Trim(entries[i]);
			int count = 1;

			int star = raw.IndexOf("*");
			if (star >= 0)
			{
				count = max(1, Trim(raw.Mid(star + 1)).ToInt());
				raw = Trim(raw.Mid(0, star));
			}

			for (int k = 0; k < count && slot < cap; k++)
			{
				vector3 at = meleePen
					? (MELEE_X0 + (slot / MELEE_ROWS) * MELEE_DX, RowY(slot % MELEE_ROWS, MELEE_DY), 0)
					: (PEN_X0 + (slot % PEN_COLS) * PEN_DX, RowY(slot / PEN_COLS, PEN_DY), 0);

				let mo = SpawnByName(raw, at);
				if (!mo)
					break;          // bad name; skip its remaining count

				mo.angle = 180;
				if (meleePen)
					melee.Push(mo);
				slot++;
			}
		}

		return slot;
	}

	// Pen row `row`: even rows south of the firing line, odd rows north, LANE_HALF out and stepping `dy`.
	private clearscope static double RowY(int row, double dy)
	{
		double off = LANE_HALF + (row / 2) * dy;
		return row % 2 == 0 ? -off : off;
	}

	// Heals melee pen partners to spawn health each tic; healing keeps their pain reactions.
	private void KeepPartnerStanding()
	{
		for (int i = 0; i < melee.Size(); i++)
		{
			let mo = melee[i];
			if (mo && mo.health > 0 && mo.health < mo.SpawnHealth())
				mo.health = mo.SpawnHealth();
		}
	}

	override void WorldTick()
	{
		if (!OnRange())
			return;

		if (openAt > 0 && level.maptime >= openAt)
		{
			openAt = 0;

			let p = players[consoleplayer];
			if (p && p.mo && p.mo.health > 0)
				EventHandler.SendInterfaceEvent(consoleplayer,
				                                "parryrange_pick");
		}

		if (skipAt > 0 && level.maptime >= skipAt)
		{
			skipAt = 0;
			SkipIntro();
		}

		KeepPartnerStanding();

		let pawn = players[consoleplayer].mo;
		if (!pawn || pawn.health <= 0)
			return;

		if (inFlight)
			Watch(pawn);
		else if (parryrange_drill && level.maptime >= nextTic && PDA_Presence.Parry())
			Fire(pawn);
	}

	// Parry mod classes and cvars are looked up by name: a literal binds at
	// compile time and fails the load without that mod.

	private clearscope static class<Actor> BallType()
	{
		Name n = 'Parry_TestBall';
		return (class<Actor>)(n);
	}

	private clearscope static class<Inventory> MarkType()
	{
		Name n = 'Parry_Mark';
		return (class<Inventory>)(n);
	}

	private clearscope static vector3 Mid(Actor a)
	{
		return (a.pos.x, a.pos.y, a.pos.z + a.height * 0.5);
	}

	// Declared by the parry mod: Watch grades only a shot of Parry_TestBall, so the cvar exists.
	private clearscope static double PerfectDist()
	{
		return CVar.FindCVar('parry_perfect_dist').GetFloat();
	}

	private void Fire(PlayerPawn pawn)
	{
		double dist = clamp(parryrange_distance, DIST_MIN, DIST_MAX);

		// Spawned only in open space; a ball inside a wall is an unavoidable miss.
		vector3 from = (pawn.pos.x + cos(pawn.angle) * dist,
		                pawn.pos.y + sin(pawn.angle) * dist,
		                pawn.pos.z + pawn.height * 0.5);

		let ball = Actor.Spawn(BallType(), from);
		if (!ball)
			return;

		if (!ball.TestMobjLocation())
		{
			ball.Destroy();
			Console.Printf(Says("$RANGE_NO_OPEN_SPACE", true), dist);
			nextTic = level.maptime + 35;
			return;
		}

		// Speed goes in Vel only. The tracker's speed cap reads the Speed property
		// at spawn, so the class default keeps fast practice shots trackable.
		double sp = clamp(parryrange_speed, SPEED_MIN, SPEED_MAX);
		ball.angle = ball.AngleTo(pawn);
		ball.Vel = (Mid(pawn) - Mid(ball)).Unit() * sp;

		shot = ball;
		inFlight = true;
		fired++;
	}

	private void Watch(PlayerPawn pawn)
	{
		// Parried: carries Parry_Mark, or its target is the player. Parry_Handler.Launch
		// sets target first, and the mark can fail to attach (logged under parry_debug).
		let markType = MarkType();

		bool parried = shot && ((markType && shot.FindInventory(markType))
		                        || (shot.target && shot.target == pawn));

		if (parried)
		{
			// Centre to centre, as Parry_Handler.Sweep (parry.zs) measures it for PERFECT.
			double d = level.Vec3Diff(Mid(pawn), Mid(shot)).Length();
			caught++;
			streak++;
			if (streak > best)
				best = streak;

			String grade = d <= PerfectDist() ? "\cf" .. StringTable.Localize("$RANGE_PERFECT")
			                                  : "\cd" .. StringTable.Localize("$RANGE_CAUGHT");
			Console.Printf("%s\c- " .. StringTable.Localize("$RANGE_CATCH_LINE"),
			               grade, d, caught, fired, streak, best);

			EndShot();
			return;
		}

		// A destroyed or non-missile shot is a miss (hit the player, a wall, or expired).
		if (!shot || !shot.bMISSILE)
		{
			streak = 0;
			Console.Printf("\cg%s\c-  " .. StringTable.Localize("$RANGE_MISS_LINE"),
			               StringTable.Localize("$RANGE_MISSED"), caught, fired);
			EndShot();
		}
	}

	private void EndShot()
	{
		inFlight = false;
		shot = null;
		nextTic = level.maptime + Interval();
	}
}

// Fits the range map to the loaded game: tools/make_range.py builds it with Doom's sky flat and supplies.
class ParryRange_MapFit : LevelPostProcessor
{
	const DOOM_SKY = "F_SKY1";
	const PLAYER_START = 1;		// editor number

	protected void Apply(Name checksum, String mapname)
	{
		if (!(mapname ~== ParryRange_Handler.RANGE_MAP))
			return;

		// The map loader's own lookup (VkDoom maploader.cpp:171-172).
		TextureID sky = TexMan.CheckForTexture(DOOM_SKY, TexMan.Type_Flat, TexMan.Overridable | TexMan.TryAny);

		for (int i = 0; i < level.Sectors.Size(); i++)
		{
			if (level.Sectors[i].GetTexture(Sector.ceiling) == sky)
				level.Sectors[i].SetTexture(Sector.ceiling, skyflatnum);
		}

		if (gameinfo.gametype & GAME_DoomChex)
			return;

		// Editor number 0 spawns nothing (VkDoom p_mobj.cpp:5833).
		for (uint i = 0; i < GetThingCount(); i++)
		{
			if (GetThingEdNum(i) != PLAYER_START)
				SetThingEdNum(i, 0);
		}
	}
}

// Use-hook that opens the partner picker. P_UseTraverse calls Used() on actors
// along the use trace; returning true consumes the press (VkDoom p_map.cpp:5769-5777).
class ParryRange_Pedestal : Actor
{
	// Full paths: tools/make_range.py writes SW_OFF on the plinth's west face, and
	// tools/make_rangetex.py draws both.
	const SW_OFF = "graphics/PRGSWCH.png";
	const SW_ON  = "graphics/PRGSWON.png";

	// make_range.py checks this box covers the switch face.
	const PED_RADIUS = 28;

	private int switchLine;		// index into Level.Lines, -1 if not found
	private int flipTic;		// maptime the switch texture resets

	Default
	{
		Radius PED_RADIUS;
		Height 64;
		+NOGRAVITY
		+DONTTHRUST
		+NOTELEPORT
		+NOBLOOD
		+NODAMAGE
		+DONTSPLASH
	}

	// Invisible; the plinth is map geometry. Must stay in the blockmap, which
	// P_UseLines walks.
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();

		switchLine = -1;

		// Switch line found by texture so map edits keep it correct.
		TextureID want = SwitchTexture(SW_OFF);

		for (int i = 0; i < Level.Lines.Size(); i++)
		{
			let ln = Level.Lines[i];
			if (ln && ln.sidedef[0] &&
				ln.sidedef[0].GetTexture(Side.bottom) == want)
			{
				switchLine = i;
				break;
			}
		}

		let p = Actor.Spawn("ParryRange_PedestalCard",
							(ParryRange_Handler.PLINTH_X,
							 ParryRange_Handler.PLINTH_Y,
							 ParryRange_Handler.PLINTH_TOP + 28));
		if (p)
			p.target = self;
	}

	override void Tick()
	{
		Super.Tick();

		if (flipTic > 0 && level.maptime >= flipTic)
		{
			flipTic = 0;
			SetSwitch(SW_OFF);
		}
	}

	private void SetSwitch(String tex)
	{
		if (switchLine < 0 || switchLine >= Level.Lines.Size())
			return;

		let ln = Level.Lines[switchLine];
		if (ln && ln.sidedef[0])
			ln.sidedef[0].SetTexture(Side.bottom, SwitchTexture(tex));
	}

	// The lookup the map loader makes for a sidedef (VkDoom maploader.cpp:171-172).
	private static TextureID SwitchTexture(String path)
	{
		return TexMan.CheckForTexture(path, TexMan.Type_Wall, TexMan.Overridable | TexMan.TryAny);
	}

	override bool Used(Actor user)
	{
		if (!user || !user.player)
			return false;

		// Manual switch animation: the line has no special, so the engine does
		// not animate it.
		SetSwitch(SW_ON);
		flipTic = level.maptime + 20;

		EventHandler.SendInterfaceEvent(user.PlayerNumber(), "parryrange_pick");
		A_StartSound("switches/normbutn", CHAN_AUTO);
		return true;
	}
}

// Preview of the chosen partner above the plinth, using the monster's own sprite.
class ParryRange_PedestalCard : Actor
{
	private String shown;		// the partner cvar as last adopted
	private bool resolved;

	Default
	{
		Radius 1;
		Height 1;
		Alpha 0.9;
		+NOBLOCKMAP
		+NOGRAVITY
		+NOINTERACTION
		+NOTELEPORT
		+DONTSPLASH
		+BRIGHT
	}

	override void Tick()
	{
		Super.Tick();

		if (bDESTROYED)
			return;

		if (!target)
		{
			Destroy();
			return;
		}

		// Re-resolved only when the cvar changes.
		String raw = ParryRange_Handler.PartnerCvar().GetString();

		if (!resolved || raw != shown)
		{
			resolved = true;
			shown = raw;
			Adopt(ParryRange_Handler.PartnerName());
		}

		angle += 1.4;
	}

	private void Adopt(String name)
	{
		sprite = GetDefaultByType("ParryRange_PedestalCard").sprite;
		Scale = (1.0, 1.0);

		State s = PDA_SpriteFrame.DrawableState((class<Actor>)(name));
		if (!s)
			return;

		sprite = s.sprite;
		frame  = s.Frame;

		vector2 size = TexMan.GetScaledSize(s.GetSpriteTexture(0));
		double k = clamp(40.0 / max(8.0, size.y), 0.25, 2.0);
		Scale = (k, k);
	}

	// Never re-entered: SetState rewrites `frame` from a named frame on every entry
	// (VkDoom p_mobj.cpp:564-567), which would undo Adopt.
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}
}
