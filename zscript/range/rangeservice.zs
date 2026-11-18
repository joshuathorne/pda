// The sparring-partner roster, offered to whatever can draw it better.
//
// The range ships its own picker (rangepicker.zs) and always will: a menu of
// names needs no art and no grid, so it is what answers on a stack where
// nothing else is loaded. But a roster of MONSTERS wants a sprite grid with
// a mode strip, a scroll, a cursor and a card - and cells that ANIMATE
// rather than showing one still frame - and that is a thing other mods have
// already built better than a menu can.
//
// ---------------------------------------------------------------------------
// WHY A `Service` AND NOT A DIRECT CALL
//
// The range reaches the device over the same channel a stranger would use,
// came with them unchanged, because the reason for it did not move: the mod
// that draws the roster best is not this one. Arcade Doom's bestiary owns an
// animated monster grid, and ZScript binds a class at COMPILE time, so
// reaching for it directly would make THAT pk3 mandatory for the device.
//
// `Service` (engine/service.zs) is an ENGINE class, so this file depends on
// nothing but GZDoom. If no better grid is loaded nobody ever calls these
// methods and the whole cost is one allocation at startup. If one is present
// it finds us, asks in strings, and we answer in strings.
//
// `GetStringUI` is declared `virtual ui` (service.zs:44-47), which is what
// makes the commit at the bottom legal: a ui override may write a CVAR_MOD
// cvar (vmnatives.cpp:906-917) and may send a network event, and those two are
// the entire action this picker has ever performed.
//
// ---------------------------------------------------------------------------
// THE ROUTING IS OUR OWN CLASS NAME
//
// `pick.for` answers "ParryRange_Picker" - the menu class THIS MOD owns and
// opens the picker from. The framework matches it against the opener it was
// given as a parent. Neither side names a class belonging to the other.
class ParryRange_Service : Service
{
	// IF-CHAINS AND NOT A SWITCH. ZScript's `switch` takes a numeric type or a
	// Name; handed a String it fails with "Numeric type expected" at the
	// switch itself, which points at the dispatch rather than at the strings.
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "pick.for")
			return "ParryRange_Picker";

		if (request == "pick.head")
			return "SPARRING PARTNER;WHO YOU WANT ON THE FIRING LINE";

		// The player's palette, never our opinion of one: the device has a
		// config key for this and a screen that picks its own look makes the
		// device inconsistent with itself.
		//
		// Read through FindCVar, never as a bare identifier - that cvar
		// belongs to a different mod and a bare read would not compile
		// without it.
		if (request == "pick.skin")
			return SkinName();

		if (request == "pick.rows")
			return Table();

		// The modes, from whoever teaches one. See SparringModes() - this
		// screen publishes none of its own, and a stack with no module
		// offering one gets no tabs and no clip rather than two tabs that do
		// nothing.
		//
		// The picker wants "LABEL;SUB" and a record is "LABEL;SUB;CLIP",
		// whose tail it ignores - a record may carry more fields than the
		// reader takes, and that is what lets one record serve both this
		// request and the pane below.
		if (request == "pick.modes")
			return SparringModes();

		if (request == "pick.pane")
			return ModeField(i, 2);

		if (request == "pick.choose")
			return Choose(i, int(d));

		return "";
	}

	override int GetIntUI(String request, String s, int i, double d, Object o,
						  Name n)
	{
		if (request == "pick.mode")
		{
			let mc = CVar.FindCVar('parryrange_cancel');
			return (mc && mc.GetBool()) ? 1 : 0;
		}

		if (request == "pick.start")
			return StartRow();

		return 0;
	}

	// The device's palette as the framework names it, from whatever config key
	// is actually present. 0 is the default look and answers "", so a player
	// who has set nothing gets the look everything else here has.
	private ui String SkinName()
	{
		let c = CVar.FindCVar('pda_palette');
		if (!c) return "";

		switch (c.GetInt())
		{
			case 1: return "brutal";
			case 2: return "plain";
		}

		return "";
	}

	// ------------------------------------------------------------- the table
	//
	// ONE string, because a Service cannot cache a parse: its fields are play
	// scope, this method is ui, and ui may not write play. A row-by-row
	// protocol would therefore re-read and re-split rangemon.txt once per row
	// - 145 parses of a 145-line lump to open one screen.
	//
	// Record: "CLASS;CHAINS;NAME;ART;CARD,CARD". CHAINS is empty, which tells
	// the framework to animate the monster's own Spawn/See/Missile/Melee - the
	// right set for a monster, and the reason these cells move at all.
	private ui String Table()
	{
		String table = "";

		int lump = Wads.CheckNumForFullName("rangemon.txt");
		if (lump < 0) return table;

		Array<String> lines;
		String all = Wads.ReadLump(lump);
		all.Split(lines, "\n");

		for (int i = 0; i < lines.Size(); i++)
		{
			String line = lines[i];
			line.Replace("\r", "");

			if (line.Length() == 0 || line.Mid(0, 1) == "#") continue;

			Array<String> bits;
			line.Split(bits, "|");
			if (bits.Size() < 4) continue;

			// Not in this stack, not on the shelf. A runtime cast of a
			// variable, never a literal - a literal naming an absent class is
			// a fatal "Unknown class name" that fails the whole archive.
			if (!(class<Actor>)(bits[0])) continue;

			// The same art test the mod's own picker applies, so the two
			// screens offer the same monsters: a cell that paints nothing is
			// not a choice, because you pick out of this grid by recognising
			// something. Measured at 23 of 145 rows on the real stack.
			TextureID t = ParryRange_Picker.ArtForRow(bits[3], bits[0]);
			if (!t.IsValid()) continue;

			if (table.Length() > 0) table = table .. "|";

			// The caption is a readable form of the CLASS NAME, never a Tag.
			// A Tag is readable already, but two classes may share one -
			// PB_ZombieScientistGK and ZombieScientist both answer "Zombie
			// Scientist" - and that puts two cells on screen the player
			// cannot tell apart. A class name is unique by construction.
			String pretty = Spaced(bits[0]);

			// The card says how this partner comes at you, which is the
			// fact you pick one on. A row with no projectile is a MELEE
			// ONLY one - the roster carries those now, and "THROWS " with
			// nothing after it is what a bare card prints for them.
			String what = bits[1].Length() > 0
						? "THROWS " .. Spaced(bits[1])
						  .. "    SPEED " .. bits[2]
						: "MELEE ONLY";

			// ART is the sprite's front-view name rather than the base, so
			// the framework can resolve it without knowing the convention.
			// The card carries the EXACT class name as its second line: the
			// caption is a readable rendering and the summon takes the real
			// one, so the screen has to show the real one somewhere.
			table = table .. bits[0] .. ";;" .. pretty .. ";"
						  .. bits[3] .. "1;" .. pretty
						  .. "," .. what
						  .. "," .. bits[0];
		}

		return table;
	}

	// --------------------------------------------------- the sparring modes
	//
	// The room owns the floor, the roster and this picker. It does not own
	// what you practise in it, so the modes are collected off the Service bus
	// the way SKILLS collects its pages - and nothing here knows who answers.
	//
	//   GetStringUI("sparring.for")     "ParryRange", or "" for any room
	//   GetStringUI("sparring.modes")   "LABEL;SUB;CLIP|LABEL;SUB;CLIP"
	//
	// No answers, no tabs and no clip pane: the picker is then a list of
	// monsters to put on the floor, which is what the room can do alone.
	private ui String SparringModes()
	{
		String packed = "";

		ServiceIterator it = ServiceIterator.Find("");
		if (!it) return packed;

		Service s;
		while (s = it.Next())
		{
			if (!s) continue;

			// "" answers any room, so a module with one mode in it does not
			// have to know who is asking.
			String want = s.GetStringUI("sparring.for");
			if (want.Length() > 0 && want != "ParryRange") continue;

			String mine = s.GetStringUI("sparring.modes");
			if (mine.Length() == 0) continue;

			packed = packed.Length() == 0 ? mine : packed .. "|" .. mine;
		}

		return packed;
	}

	// One field of one mode's record, or "" for a mode nobody published.
	private ui String ModeField(int mode, int field)
	{
		Array<String> recs;
		SparringModes().Split(recs, "|");

		if (mode < 0 || mode >= recs.Size()) return "";

		Array<String> p;
		recs[mode].Split(p, ";");

		return field < p.Size() ? p[field] : "";
	}

	// A class name as words: PB_ZombieScientistChainsawGK becomes
	// "PB ZOMBIE SCIENTIST CHAINSAW GK".
	//
	// A space goes in front of a capital that FOLLOWS A LOWERCASE LETTER,
	// which is the rule that leaves an all-caps run like GK or PB intact
	// instead of exploding it into single letters. Underscores are spaces.
	//
	// The arcade mod's bestiary spaces its species names with the same test
	// and it is written out again here rather than shared, because sharing it
	// would mean this file naming a class in another mod - the one dependency
	// a Service exists to avoid.
	private ui static String Spaced(String raw)
	{
		String spaced = "";
		int n = raw.Length();

		for (int i = 0; i < n; i++)
		{
			String ch = raw.Mid(i, 1);

			if (ch == "_") { spaced = spaced .. " "; continue; }

			// A character whose case equals its own upper form is an
			// uppercase letter; a digit equals both forms and so never
			// matches. That identity is also the digit test below.
			bool upper = (ch == ch.MakeUpper() && ch != ch.MakeLower());
			bool digit = (ch >= "0" && ch <= "9");

			if (i > 0)
			{
				String prev = raw.Mid(i - 1, 1);
				bool prevLower = (prev == prev.MakeLower()
								  && prev != prev.MakeUpper());
				bool prevDigit = (prev >= "0" && prev <= "9");

				// A capital starts a word when it follows a lowercase letter
				// or a digit. An all-caps run - the GK and PB this stack is
				// full of - has neither before it and so stays whole, and
				// `DNImpVariant1GK` gets its GK back off the 1.
				if (upper && (prevLower || prevDigit))
					spaced = spaced .. " ";

				// A VARIANT NUMBER IS ITS OWN WORD. Without this, PB's four
				// imp variants captioned GAY IMP1 through GAY IMP3 with the
				// digit welded to the word, which reads as a typo rather than
				// as the thing telling the four cells apart.
				//
				// ONLY AFTER A LOWERCASE LETTER, which is the difference
				// between a variant number and a digit that is part of the
				// name. Splitting after any letter turned D3HellGuardianGK
				// into "D 3HELL GUARDIAN GK" - the 3 belongs to the D, and
				// the capital rule above is what separates it from Hell.
				else if (digit && prevLower)
					spaced = spaced .. " ";
			}

			spaced = spaced .. ch;
		}

		// ; , and | are the packed table's three separators and this string
		// travels inside all of them.
		String clean = "";
		int len = spaced.Length();

		for (int i = 0; i < len; i++)
		{
			String ch = spaced.Mid(i, 1);

			if (ch == ";" || ch == "|" || ch == ",") continue;

			clean = clean .. ch;
		}

		return clean.MakeUpper();
	}

	// Which row is already chosen. The framework opens on it, so reopening the
	// picker does not lose the partner you are already sparring with.
	private ui int StartRow()
	{
		let cv = CVar.FindCVar('parryrange_partner');
		if (!cv) return 0;

		String want = cv.GetString();
		if (want.Length() == 0) return 0;

		String table = Table();

		Array<String> recs;
		table.Split(recs, "|");

		for (int i = 0; i < recs.Size(); i++)
		{
			Array<String> p;
			recs[i].Split(p, ";");

			if (p.Size() > 0 && p[0] == want) return i;
		}

		return 0;
	}

	// ------------------------------------------------------------ the commit
	//
	// The class name travels in a cvar because a netevent carries integers
	// only; the event just asks the handler to place whatever is named.
	//
	// THE MODE IS SET FIRST and that is not cosmetic: `parryrange_cancel`
	// decides where PlacePartner stands the monster, so setting it after the
	// respawn would place this one by the PREVIOUS mode and only take effect
	// on the
	// next one.
	private ui String Choose(int row, int mode)
	{
		String table = Table();

		Array<String> recs;
		table.Split(recs, "|");

		if (row < 0 || row >= recs.Size()) return "";

		Array<String> p;
		recs[row].Split(p, ";");

		if (p.Size() < 1 || p[0].Length() == 0) return "";

		let mc = CVar.FindCVar('parryrange_cancel');
		if (mc) mc.SetBool(mode == 1);

		let cv = CVar.FindCVar('parryrange_partner');
		if (cv) cv.SetString(p[0]);

		EventHandler.SendNetworkEvent("parryrange_respawn");

		// Non-empty means "the choice landed, close the picker".
		return p[0];
	}
}
