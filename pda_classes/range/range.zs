// The Training Range. Practice, not a fight.
//
// Learning a parry means seeing the same shot arrive the same way until the
// timing is in your hands. A room full of monsters teaches nothing: shots
// overlap, they come from angles, and half of what is on screen is gore. So
// this fires ONE shot at a time, from a fixed distance, on a cadence you set,
// and tells you what happened to it.
//
// Everything optional is off by default. Sparring partners are opt-in by class
// name, because the monster packs replace editor numbers with a roster that
// rerolls on every load, and practice you cannot repeat teaches nothing.

class ParryRange_Handler : EventHandler
{
	const RANGE_MAP = "PARRYRNG";

	// The pen is x 8..512, y -256..256. A grid of 35 fits with room to move.
	const PEN_X0    = 96;
	const PEN_Y0    = -192;
	const PEN_DX    = 96;
	const PEN_DY    = 64;
	const PEN_COLS  = 5;
	const PEN_SLOTS = 35;

	private Actor shot;            // the one in flight, if any
	private int   nextTic;         // when the next one goes out
	private int   fired, caught, streak, best;

	// The roster: monsters that actually throw something parryable, read from
	// rangemon.txt. ZScript cannot see which projectile a state fires, so the
	// list is resolved from the tables up front by tools/make_rangelist.py.
	private Array<String> roster;
	private Array<String> rosterShot;
	private int pick;
	private Actor partner;

	// The pedestal that opens the picker, and where it stands.
	//
	// NOT at (-512, 112) - level with the player start at (-512, 0)
	// and 112 units to the side. The start faces +x down the lane, so that is
	// exactly 90 degrees off-axis and OUTSIDE a 45-degree half-FOV: the
	// pedestal was there, correctly placed and working, and simply could not
	// be seen without turning round. It was reported as missing.
	//
	// 128 forward and 72 left puts it 29 degrees off-axis, in view the moment
	// the picker is dismissed, and still 72 units clear of the firing line
	// (which runs along y = 0) against a radius of 16. Verified inside the
	// room by a point-in-polygon pass over PARRYRNG's linedefs.
	//
	// The plinth itself is MAP GEOMETRY now, not a decoration sprite: a 56x56
	// block raised to 40 with a switch on its west face, built into
	// PARRYRNG.wad by tools/make_range.py. ParryRange_Pedestal is what is
	// left of it - an invisible use-hook standing in FRONT of that
	// face, because the plinth's own lines are blocking and the use trace
	// stops at them.
	const PLINTH_X = -384.0;	// centre of the block
	const PLINTH_Y = 72.0;
	const PLINTH_TOP = 40.0;	// its floor height

	const PED_X = -436.0;		// the hook: 24 units off the west face
	const PED_Y = 72.0;
	private Actor pedestal;

	// When to throw the picker up on arrival, 0 for never. See WorldLoaded.
	private int openAt;

	// When to cut the weapon's arrival animation short. See SkipIntro.
	private int skipAt;

	// True only while SpawnByName is placing something this handler asked for,
	// so the solo guard below does not eat the partner it was told to spawn.
	private bool placing;
	private bool saidSuppressed;   // the guard explains itself once, not per soul

	private bool OnRange() const
	{
		return level.MapName == RANGE_MAP;
	}

	// ------------------------------------------------------------- entering
	// The menu item sends this rather than running `map` itself: a console
	// command from a menu is awkward to make work across versions, and a
	// netevent is the pattern the rest of this tree already uses for keybinds.
	override void NetworkProcess(ConsoleEvent e)
	{
		if (e.Name == 'parryrange_open')
		{
			// THE MAP IS NOT THIS MOD'S ANY MORE. It lives with the PDA
			// framework, because a room for practising ANY move was never a
			// parry feature - so on a stack without that mod there is no
			// range to enter, and ChangeLevel to a map that does not exist
			// drops the player to the console with an engine error.
			//
			// FindLevelInfo answers null for a name no MAPINFO defines
			// (doombase.zs:378), which is the test.
			if (!LevelInfo.FindLevelInfo(RANGE_MAP))
			{
				Console.Printf("\cgThe training range is not loaded.\c- "
							   "It ships with the PDA mod.");
				return;
			}

			level.ChangeLevel(RANGE_MAP, 0, CHANGELEVEL_NOINTERMISSION);
		}
		else if (e.Name == 'parryrange_leave')
			level.ChangeLevel("", 0, CHANGELEVEL_NOINTERMISSION);
		else if (OnRange() && e.Name == 'parryrange_next')
		{
			pick++;
			PlacePartner();
		}
		else if (OnRange() && e.Name == 'parryrange_prev')
		{
			pick--;
			PlacePartner();
		}
		else if (OnRange() && e.Name == 'parryrange_respawn')
		{
			PlacePartner();
		}

	}

	override void WorldLoaded(WorldEvent e)
	{
		if (!OnRange())
			return;

		fired = 0; caught = 0; streak = 0; best = 0;
		shot = null;
		saidSuppressed = false;
		nextTic = level.maptime + 70;

		// A classroom. Dying to the partner teaches nothing, and a player who
		// has to watch their health is not watching the shot.
		//
		// BUDDHA, not GODMODE. God sets the damage to zero, and the engine
		// only fires WorldThingDamaged when realdamage > 0
		// (p_interaction.cpp:1529-1534), so under god nothing that learns from
		// being hit - the intent chain included - ever sees a thing. Buddha
		// takes the damage for real and just will not let you die.
		// players[consoleplayer] throughout this file is deliberate: the range
		// is a single-player classroom, the partner fires at the one person
		// doing it, and every reader of these numbers is that person. The
		// cue code in parry.zs loops players instead, because it spawns
		// actors into the playsim and this does not.
		let p = players[consoleplayer];
		if (p && p.mo)
			p.cheats |= CF_BUDDHA;

		// No helmet animation on the way in. PB plays it from
		// PB_RespectIfNeeded (BaseWeapon_Functions.zsc), which skips it when
		// the player already holds `IntroductionSequence` - the item PB
		// itself uses to mean "the intro has been seen". Given by NAME, so it
		// is a silent no-op without PB, and it does NOT touch the player's
		// archived PB_NoHelmetAnimation cvar, which is theirs.
		//
		// The range is a room you re-enter constantly; a two-second
		// put-the-helmet-on every time is two seconds of not practising.
		// Runtime lookup, never the literal: GiveInventory("Name") resolves the
		// class at COMPILE time, so naming a PB class directly stops this mod
		// loading without PB - which is exactly what it did on the first try.
		String introTok = "IntroductionSequence";
		let introCls = (class<Inventory>)(introTok);

		if (p && p.mo && introCls)
			p.mo.GiveInventory(introCls, 1);

		// Open the console on arrival, a few tics in rather than here: at
		// WorldLoaded the level is still fading in and a menu opened into
		// that is dismissed with it.
		openAt = level.maptime + 12;
		skipAt = level.maptime + 2;

		// One line. This is a room you re-enter constantly: the pace and the
		// bands are rows in the range's settings menu and the partner comes
		// out of a grid, so a briefing listing cvar names would only push the
		// line worth reading off the top.
		Console.Printf("\n\cdTraining Range\c-  -  bands at 128, 256 and 384 "
		               "units;  \ckUse\c- the pedestal to pick a partner");

		LoadRoster();

		// A named crowd is a stress test, not practice. One On One suppresses it
		// outright instead of leaving PlacePartner's sweep to clean up after
		// it - and SAYS so, because a dial that silently ignores a list the
		// player filled in is the same silent-gate failure this file has hit
		// three times. The player's own config carries nine monsters here from
		// an old stress test; archived cvars outlive the session that set them.
		if (parryrange_solo)
		{
			let cv = CVar.FindCVar('parryrange_monsters');
			if (cv && Trim(cv.GetString()).Length() > 0)
				Console.Printf("\cdparry range\c-: ignoring "
				               "\cjparryrange_monsters\c- - One On One is on");
		}
		else
		{
			SpawnPartners();
		}

		if (roster.Size() > 0)
		{
			let cv = CVar.FindCVar('parryrange_partner');
			if (cv && Trim(cv.GetString()).Length() > 0)
			{
				String want = Trim(cv.GetString());
				for (int i = 0; i < roster.Size(); i++)
				{
					if (roster[i] == want)
					{
						pick = i;
						break;
					}
				}
			}

			PlacePartner();
		}

		PlacePedestal();
	}

	// No arrival animation on the range.
	//
	// `IntroductionSequence` already suppresses the helmet, but PB falls
	// through to `shouldRespect = !invoker.respected || level.time == 0`
	// (BaseWeapon_Functions.zsc) - and level.time IS 0 on arrival, so respect
	// plays whatever we do. `respected` is a field on PB's own weapon class
	// and reaching it would make this file fail to load without PB.
	//
	// So the animation is cut short instead. The base WeaponRespect is only
	// `A_Jump(256, "SelectAnimation")`, so for most weapons this costs
	// nothing; the handful with a real flourish (Minigun, CryoRifle,
	// DTechRifle) are the ones it saves.
	//
	// The token list is PB's OWN abort list, copied from the cleanup its
	// LedgeClimb runs when it has to drop an animation part-way
	// (BaseWeapon.zc). Snapping the psprite without clearing these is how you
	// get a player who cannot act - CantDoAction is exactly what its name
	// says - and PB has a long history of precisely that soft-lock.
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
			// Runtime lookup, never the literal - a named PB class resolved at
			// compile time stops this mod loading without PB.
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

		// Ready3 is where PB's real ready loop lives; Ready is the fallback
		// for anything that is not a PB weapon.
		State rd = w.FindStateByString("Ready3");
		if (!rd)
			rd = w.FindStateByString("Ready");

		if (rd)
			p.SetPsprite(PSP_WEAPON, rd);
	}

	// ------------------------------------------------------------- partners
	// Read the generated roster once. Lines are CLASS|PROJECTILE|SPEED, and a
	// class that is not in the current stack is dropped here rather than
	// failing later - one list has to serve whatever is loaded.
	private void LoadRoster()
	{
		if (roster.Size() > 0)
			return;

		int lump = Wads.CheckNumForFullName("rangemon.txt");
		if (lump < 0)
		{
			Console.Printf("\cgparry range\c-: rangemon.txt missing - "
			               "run tools/make_rangelist.py");
			return;
		}

		Array<String> lines;
		String all = Wads.ReadLump(lump);
		all.Split(lines, "\n");

		for (int i = 0; i < lines.Size(); i++)
		{
			String line = Trim(lines[i]);
			if (line.Length() == 0 || line.Mid(0, 1) == "#")
				continue;

			Array<String> bits;
			line.Split(bits, "|");
			if (bits.Size() < 2)
				continue;

			String cls = Trim(bits[0]);
			if (!(class<Actor>)(cls))
				continue;

			roster.Push(cls);
			rosterShot.Push(Trim(bits[1]));
		}

		Console.Printf("\cdparry range\c-: %d monsters with a parryable shot",
		               roster.Size());
	}

	// play -> ui, for the pedestal.
	//
	// Opening a menu is a ui action and `Used` runs in play scope, so the
	// pedestal cannot call Menu.SetMenu itself. SendInterfaceEvent is the
	// supported crossing and the engine delivers it only to the player who
	// sent it (`if (playerNum == consoleplayer)`, events.cpp:1629), which is
	// what makes opening a menu from the world safe rather than a menu
	// appearing on somebody else's screen.
	// NO `ui` qualifier on the override, and this was settled by compiling
	// both ways on UZDoom 5.0.3 rather than by reasoning:
	//
	//   override ui void InterfaceProcess  ->  exit 127, "Attempt to change
	//                                          scope for virtual function
	//                                          InterfaceProcess"
	//   override void InterfaceProcess     ->  exit 57, clean
	//
	// The scope IS inherited from the base declaration (`virtual ui void`,
	// events.zs:195); restating it reads to the compiler as a change. The body
	// is still ui scope, which is why Menu.SetMenu is legal here.
	override void InterfaceProcess(ConsoleEvent e)
	{
		if (e.Name == 'parryrange_pick')
			Menu.SetMenu('ParryRangePicker');
	}

	// The card on a plinth, so the picker is reachable from inside the range
	// instead of only from the options tree.
	//
	// Spawned here, never placed in the map: an editor number is claimed by
	// whatever monster pack is loaded and rerolls every load, which has
	// already cost this file two empty measurements.
	private void PlacePedestal()
	{
		if (pedestal)
		{
			pedestal.Destroy();
			pedestal = null;
		}

		placing = true;
		pedestal = Actor.Spawn("ParryRange_Pedestal", (PED_X, PED_Y, 0));
		placing = false;
	}

	// One on one has to hold for the whole session, not only at load.
	//
	// The sweep in PlacePartner runs ONCE, so anything that arrives afterwards
	// was never caught - and three roster entries are monsters whose
	// "parryable projectile" is itself a monster, because make_rangelist.py
	// resolved what the state fires without asking what it was:
	//
	//     PB_PainElemental      | LaunchedLostSoul
	//     PB_SufferingElemental | LaunchedPhantasm
	//     Helemental            | HelementaldemonBall
	//
	// Measured with a single Pain Elemental partner on PB + the Oct-26 pack:
	// 1 monster at t3, 11 alive by t1268 and still climbing. The range tops
	// the partner up forever (KeepPartnerStanding), so a breeder breeds
	// forever. That is "the map has gone nuts".
	//
	// Destroying in the spawn hook is what PB itself does to projectiles it
	// rejects (PBHandler.zc:366-372). ClearCounters first, so a removed
	// monster does not inflate the level's kill total.
	override void WorldThingSpawned(WorldEvent e)
	{
		if (!OnRange() || !parryrange_solo || placing)
			return;

		let mo = e.Thing;
		if (!mo || !mo.bISMONSTER || mo == partner)
			return;

		mo.ClearCounters();
		mo.Destroy();

		if (!saidSuppressed)
		{
			saidSuppressed = true;
			Console.Printf("\cdparry range\c-: One On One is on - anything the "
			               "partner summons is removed as it appears");
		}
	}

	// One partner, replaced rather than added to: practice is one thing at a
	// time, and a second monster makes every measurement ambiguous.
	private void PlacePartner()
	{
		if (partner)
		{
			partner.Destroy();
			partner = null;
		}

		// One on one means one, and the map places melee monsters of its
		// own, and with those still standing the countdown being reported was
		// often some other monster's - 664 units from the partner it named.
		if (parryrange_solo)
		{
			let it = ThinkerIterator.Create("Actor");
			Actor mo;
			while (mo = Actor(it.Next()))
			{
				if (mo.bISMONSTER && mo.health > 0)
					mo.Destroy();
			}
		}

		// A named partner wins over the roster and is not filtered by it. The
		// roster only lists monsters with a parryable projectile, which is
		// exactly wrong for cancel practice - a cancel needs something that
		// swings at you.
		let want = CVar.FindCVar('parryrange_partner');
		String named = want ? Trim(want.GetString()) : "";

		if (named.Length() > 0)
		{
			vector3 spot = parryrange_cancel ? (-256.0, 0.0, 0.0)
			                                  : (384.0, 0.0, 0.0);
			partner = SpawnByName(named, spot);
			if (partner)
			{
				partner.angle = 180;
				if (!parryrange_cancel)
					partner.MinMissileChance = 0;
				Console.Printf("\cdparry range\c-: %s%s", named,
				               parryrange_cancel ? " - cancel mode, melee reach"
				                                  : " - on the firing line");
				return;
			}
		}

		if (roster.Size() == 0)
			return;

		pick = (pick + roster.Size()) % roster.Size();

		// Cancel mode puts it in your face; otherwise it stands on the firing
		// line, where distance alone forces it to shoot rather than swing.
		vector3 at = parryrange_cancel ? (-256.0, 0.0, 0.0) : (384.0, 0.0, 0.0);

		partner = SpawnByName(roster[pick], at);
		if (!partner)
			return;

		partner.angle = 180;

		// Shoot, do not shuffle. MinMissileChance is the reroll A_Chase makes
		// before taking a ranged opening - at the default 200 a monster
		// declines most of them, which is right in a map and useless in a
		// shooting. Cancel mode leaves it alone, because there the point is the
		// melee swing.
		if (!parryrange_cancel)
			partner.MinMissileChance = 0;

		Console.Printf("\cdparry range\c-: %s (%s)%s", roster[pick],
		               rosterShot[pick],
		               parryrange_cancel ? " - cancel mode, melee reach"
		                                  : " - on the firing line");
	}

	private static String Trim(String s)
	{
		int a = 0, b = int(s.Length());
		while (a < b && s.Mid(a, 1) == " ") a++;
		while (b > a && s.Mid(b - 1, 1) == " ") b--;
		return s.Mid(a, b - a);
	}

	// A runtime lookup, never a literal cast: naming a class that is not in
	// the current stack has to skip, not stop the mod loading.
	private Actor SpawnByName(String raw, vector3 at)
	{
		String n = Trim(raw);
		if (n.Length() == 0)
			return null;

		class<Actor> c = (class<Actor>)(n);
		if (!c)
		{
			Console.Printf("\cgparry range\c-: no class '%s' in this stack", n);
			return null;
		}

		// Every spawn this handler makes goes through here, which is why the
		// solo guard's exemption is set here rather than around each caller:
		// PlacePartner has four exit paths and a flag spanning them would be
		// one `return` away from being wrong.
		placing = true;
		let mo = Actor.Spawn(c, at);
		placing = false;

		if (!mo)
			Console.Printf("\cgparry range\c-: '%s' would not spawn", n);

		return mo;
	}

	// "PB_KnightGK*20, PB_MancubusGK*10" - a count after a star, so a crowd
	// can be set up without writing the same name twenty times. Laid out on a
	// grid inside the pen rather than a line, because a line of twenty runs
	// off the map and the ones outside it never see you.
	private void SpawnPartners()
	{
		let cv = CVar.FindCVar('parryrange_monsters');
		if (cv)
		{
			Array<String> entries;
			String list = cv.GetString();
			list.Split(entries, ",");

			int slot = 0;

			for (int i = 0; i < entries.Size(); i++)
			{
				String raw = Trim(entries[i]);
				int count = 1;

				int star = raw.IndexOf("*");
				if (star >= 0)
				{
					count = Trim(raw.Mid(star + 1)).ToInt();
					raw = Trim(raw.Mid(0, star));
					if (count < 1)
						count = 1;
				}

				for (int k = 0; k < count && slot < PEN_SLOTS; k++)
				{
					int col = slot % PEN_COLS;
					int row = slot / PEN_COLS;

					let mo = SpawnByName(raw, (PEN_X0 + col * PEN_DX,
					                           PEN_Y0 + row * PEN_DY, 0));
					if (!mo)
						break;          // the name is bad; no point repeating it

					mo.angle = 180;
					slot++;
				}
			}

			if (slot > 0)
				Console.Printf("\cdparry range\c-: %d partners in the pen", slot);
		}

		let mv = CVar.FindCVar('parryrange_melee');
		if (mv)
		{
			Array<String> mel;
			String mlist = mv.GetString();
			mlist.Split(mel, ",");

			int ms = 0;

			for (int i = 0; i < mel.Size(); i++)
			{
				String raw = Trim(mel[i]);
				int count = 1;

				int star = raw.IndexOf("*");
				if (star >= 0)
				{
					count = Trim(raw.Mid(star + 1)).ToInt();
					raw = Trim(raw.Mid(0, star));
					if (count < 1)
						count = 1;
				}

				for (int k = 0; k < count && ms < 24; k++)
				{
					let mo = SpawnByName(raw, (-256 + (ms / 6) * 96,
					                           -160 + (ms % 6) * 64, 0));
					if (!mo)
						break;

					mo.angle = 180;
					ms++;
				}
			}

			if (ms > 0)
				Console.Printf("\cdparry range\c-: %d melee partners", ms);
		}
	}

	// A cancel partner you cannot kill, because the point is the windup, not
	// the kill. Topped up rather than made invulnerable so it still flinches.
	private void KeepPartnerStanding()
	{
		let mv = CVar.FindCVar('parryrange_melee');
		if (!mv || Trim(mv.GetString()).Length() == 0)
			return;

		class<Actor> c = (class<Actor>)(Trim(mv.GetString()));
		if (!c)
			return;

		let it = ThinkerIterator.Create(c);
		Actor mo;
		while (mo = Actor(it.Next()))
		{
			if (mo.health > 0 && mo.health < mo.SpawnHealth())
				mo.health = mo.SpawnHealth();
		}
	}

	// -------------------------------------------------------- the auto-fire
	override void WorldTick()
	{
		if (!OnRange())
			return;

		// The console, on arrival. Once: openAt is cleared as it fires, and a
		// player who closes it gets the pedestal, not a menu that keeps
		// reopening itself.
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
		ReportCancelWindow();

		if (!parryrange_drill)
			return;

		let pawn = players[consoleplayer].mo;
		if (!pawn || pawn.health <= 0)
			return;

		if (shot)
			Watch(pawn);
		else if (level.maptime >= nextTic)
			Fire(pawn);
	}

	// Cancel mode's readout. The intent chain is what knows a monster is
	// about to land a hit; this just says so out loud, with the countdown, so
	// the window can be learned by watching a number as well as a flare.
	//
	// Reads the tracker by NAME, so the range needs no dependency on the mod
	// that owns it: without it there is simply nothing to report.
	private void ReportCancelWindow()
	{
		if (!parryrange_cancel || !partner || partner.health <= 0)
			return;

		// THE CVAR IS THE CHANNEL, DELIBERATELY, and it belongs to the PARRY
		// AND CANCEL mod - not to Arcade Doom, which this used to name in
		// all three places below. That mod's CVARINFO publishes it as its
		// cross-mod interface in as many words: "Read it with CVar.FindCVar
		// from any mod - it is null without this one, so it costs no
		// dependency either way." A null cvar already means "not loaded", so
		// a Service wrapper around this would add a class and a lookup to
		// buy decoupling the cvar has already bought.
		let pub = CVar.FindCVar('csh_intent_tics');
		if (!pub)
		{
			if (level.maptime % 350 == 0)
				Console.Printf("\cgparry range\c-: cancel mode needs the "
				               "parry and cancel mod loaded for the intent "
				               "chain");
			return;
		}

		// The countdown itself is not reported. A live value belongs on a bar
		// that empties, not in the console one line per tic - in cancel mode a
		// monster winds up every couple of seconds. This method is the
		// missing-dependency hint above and nothing else.
	}

	// ------------------------------------------------- the parry mod's numbers
	//
	// The auto-fire throws a PARRYABLE shot and grades the catch, so it needs
	// the middle of an actor and the radius a catch counts as perfect inside.
	// Both belong to the parry mod and NEITHER IS NAMED DIRECTLY: a
	// `Parry_Util.Center` call and a bare `parry_perfect_dist` bind at COMPILE
	// time, so either would fail the load for a player who has the device and
	// not that mod. By name they come back null and the shooting goes quiet.

	private static class<Actor> BallType()
	{
		Name n = 'Parry_TestBall';
		return (class<Actor>)(n);
	}

	private static class<Inventory> MarkType()
	{
		Name n = 'Parry_Mark';
		return (class<Inventory>)(n);
	}

	private static vector3 Mid(Actor a)
	{
		return (a.pos.x, a.pos.y, a.pos.z + a.height * 0.5);
	}

	// Read by name, for the reason above. The fallback is that mod's shipped
	// default, and it is only ever used in a session where nothing has fired.
	private static double PerfectDist()
	{
		let cv = CVar.FindCVar('parry_perfect_dist');
		return cv ? cv.GetFloat() : 56.0;
	}

	private void Fire(PlayerPawn pawn)
	{
		double dist = clamp(parryrange_distance, 64.0, 1024.0);

		// Spawn in open space or not at all: an earlier harness fired from a
		// flat distance and the ball appeared inside a wall, which read as a
		// miss the player could do nothing about.
		vector3 from = (pawn.pos.x + cos(pawn.angle) * dist,
		                pawn.pos.y + sin(pawn.angle) * dist,
		                pawn.pos.z + pawn.height * 0.5);

		// THROUGH A VARIABLE, and the test that proves it has to be. A literal
		// class name in a Spawn is resolved by the COMPILER, so this read
		// "Parry_TestBall" until a load with the device and no parry mod failed
		// outright - `Unknown class name 'Parry_TestBall' of type 'Actor'`, and
		// eight cascading errors behind it. Named in a variable the lookup is
		// deferred to runtime and simply comes back null, which is what lets the
		// room open for someone who has not got that mod.
		let ballType = BallType();
		if (!ballType)
			return;

		let ball = Actor.Spawn(ballType, from);
		if (!ball)
			return;

		if (!ball.TestMobjLocation())
		{
			ball.Destroy();
			Console.Printf("\cgparry range\c-: no open space %.0f units ahead "
			               "- turn to face down the lane", dist);
			nextTic = level.maptime + 35;
			return;
		}

		// Velocity carries the speed, not the Speed property: that property is
		// read at spawn time by the tracker's cap, and leaving it at the class
		// default keeps a fast practice shot trackable so the range can teach
		// timing above the cap as well as below it.
		double sp = clamp(parryrange_speed, 2.0, 80.0);
		ball.angle = ball.AngleTo(pawn);
		ball.Vel = (Mid(pawn) - Mid(ball)).Unit() * sp;

		shot = ball;
		fired++;
	}

	private void Watch(PlayerPawn pawn)
	{
		// Parried shots carry the parry mod's mark and change hands, so either
		// test alone is enough; both are cheap. The mark is reached through a
		// variable for the reason given in Fire(), and the ownership test stands
		// alone on a stack where the class does not exist.
		let markType = MarkType();

		bool parried = shot && ((markType && shot.FindInventory(markType))
		                        || (shot.target && shot.target == pawn));

		if (parried)
		{
			double d = pawn.Distance3D(shot);
			caught++;
			streak++;
			if (streak > best)
				best = streak;

			String grade = d <= PerfectDist() ? "\cfPERFECT" : "\cdCAUGHT";
			Console.Printf("%s\c- at %.0f units  -  %d of %d, streak %d "
			               "(best %d)", grade, d, caught, fired, streak, best);

			shot = null;
			nextTic = level.maptime + max(1, parryrange_interval);
			return;
		}

		// Gone without being parried: it hit you, hit a wall, or expired.
		if (!shot || !shot.bMISSILE)
		{
			streak = 0;
			Console.Printf("\cgMISSED\c-  -  %d of %d", caught, fired);
			shot = null;
			nextTic = level.maptime + max(1, parryrange_interval);
		}
	}
}

// The pedestal: press Use on it to open the partner grid.
//
// `Used` is the engine's own route for pressing use on a THING, not a linedef.
// P_UseTraverse walks the use trace and calls the virtual on every actor along
// it, and a true return consumes the press (p_map.cpp:5769-5777). So this
// needs no editor number, no linedef special and no map edit - which matters,
// because editor numbers in this stack belong to whatever monster pack is
// loaded.
//
// It has to be in the blockmap to be found by that trace, so it is a normal
// solid actor. It stands beside the start, clear of the firing line.
class ParryRange_Pedestal : Actor
{
	const SW_OFF = "SW1COMP";
	const SW_ON  = "SW2COMP";

	private int switchLine;		// index into Level.Lines, -1 if not found
	private int flipTic;		// when to let the button back out

	Default
	{
		Radius 28;
		Height 64;
		+NOGRAVITY
		+DONTTHRUST
		+NOTELEPORT
		+NOBLOOD
		+NODAMAGE
		+DONTSPLASH
	}

	// Invisible: the thing you see is the plinth, which is part of the map.
	// NOT +NOBLOCKMAP - P_UseLines walks the blockmap, so a thing outside it
	// is never offered to the trace and Used() would never fire.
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

		// The switch face, found by its texture rather than by an index, so
		// editing the map cannot silently point this at another wall.
		TextureID want = TexMan.CheckForTexture(SW_OFF, TexMan.Type_Wall);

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

		// The preview rides ABOVE THE PLINTH, not above this hook - the hook
		// stands in front of the block, the card belongs on top of it.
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
			ln.sidedef[0].SetTexture(Side.bottom,
									 TexMan.CheckForTexture(tex, TexMan.Type_Wall));
	}

	override bool Used(Actor user)
	{
		if (!user || !user.player)
			return false;

		// Pressed in, and back out on its own. The engine's own switch
		// animation only runs for a line with a working special, and this
		// line deliberately has none - the picker is opened from here, not
		// from the map.
		SetSwitch(SW_ON);
		flipTic = level.maptime + 20;

		EventHandler.SendInterfaceEvent(user.PlayerNumber(), "parryrange_pick");
		A_StartSound("switches/normbutn", CHAN_AUTO);
		return true;
	}
}

// What is currently chosen, hovering over the plinth, wearing the monster's
// own sprite.
//
// The same borrowed-sprite trick the aura, the parry flash and the cancel cue
// all use: there is no art to make for 91 monsters, and the sprite is always
// the right shape and colour because it IS the monster's.
//
// A monster's Spawn label is often a zero-tic dispatch frame, so the first
// state is not reliably drawable - the arcade mod measured 56 of 363 monsters
// resolving nothing from Spawn alone. Hence the short walk, and the texture
// check: a name that resolves can still fail the lookup it is drawn through.
class ParryRange_PedestalCard : Actor
{
	private String shown;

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

		// Only when the choice changes: a cvar read and a state walk every tic
		// for a decoration is the kind of cost that adds up invisibly.
		let cv = CVar.FindCVar('parryrange_partner');
		String want = cv ? cv.GetString() : "";

		if (want != shown)
		{
			shown = want;
			Adopt(want);
		}

		// A slow turn, because a static sprite on a plinth reads as scenery
		// and a moving one reads as a control.
		angle += 1.4;
	}

	private void Adopt(String name)
	{
		sprite = GetDefaultByType("ParryRange_PedestalCard").sprite;
		Scale = (1.0, 1.0);

		class<Actor> c = (class<Actor>)(name);
		if (!c)
			return;

		let def = GetDefaultByType(c);
		if (!def)
			return;

		State s = def.SpawnState;
		for (int n = 0; n < 8 && s; n++, s = s.NextState)
		{
			TextureID tex;
			bool flip;
			vector2 sc;
			[tex, flip, sc] = s.GetSpriteTexture(0);

			if (!tex.IsValid())
				continue;

			sprite = s.sprite;
			frame  = s.Frame;

			// Big monsters would swallow the plinth; small ones would vanish
			// on it. Normalised to a target height instead of trusting the
			// monster's own scale.
			vector2 size = TexMan.GetScaledSize(tex);
			double h = max(8.0, size.y);
			double k = clamp(40.0 / h, 0.25, 2.0);
			Scale = (k, k);
			return;
		}
	}

	States
	{
	Spawn:
		TNT1 A 1;
		Wait;
	}
}
