// Serves the sparring-partner roster to PDA_Picker over the engine's Service bus
// (engine/service.zs); pick.for names the opener class ParryRange_Picker.
// GetStringUI is virtual ui (service.zs:44-47), so Choose may set CVAR_MOD cvars
// (vmnatives.cpp:906-917) and send network events.
class ParryRange_Service : Service
{
	// `switch` on a String fails to compile ("Numeric type expected").
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "pick.for")
			return "ParryRange_Picker";

		if (request == "pick.head")
			return "SPARRING PARTNER;WHO YOU WANT ON THE FIRING LINE";

		if (request == "pick.skin")
			return SkinName();

		if (request == "pick.rows")
			return Table();

		// Records are LABEL;SUB;CLIP (see SparringModes). pick.modes reads
		// LABEL;SUB; pick.pane returns CLIP.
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

	// pda_palette as a skin name; 0 is the default look (""). Read via FindCVar.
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

	// One string: ui cannot cache into play-scope fields, and per-row requests re-parse rangemon.txt 145 times.
	// Record: CLASS;CHAINS;NAME;ART;CARD,CARD. Empty CHAINS animates Spawn/See/Missile/Melee.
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

			// Cast via a variable; a literal naming an absent class fails the load.
			if (!(class<Actor>)(bits[0])) continue;

			// Rows without drawable art are dropped: 23 of 145 on the real stack.
			TextureID t = ParryRange_Picker.ArtForRow(bits[3], bits[0]);
			if (!t.IsValid()) continue;

			if (table.Length() > 0) table = table .. "|";

			// Caption from the class name; Tags collide (PB_ZombieScientistGK and
			// ZombieScientist are both "Zombie Scientist").
			String pretty = Spaced(bits[0]);

			String what = bits[1].Length() > 0
						? "THROWS " .. Spaced(bits[1])
						  .. "    SPEED " .. bits[2]
						: "MELEE ONLY";

			// ART is the front-view frame (sprite + "1"). The card's last line is
			// the exact class name, which summon needs.
			table = table .. bits[0] .. ";;" .. pretty .. ";"
						  .. bits[3] .. "1;" .. pretty
						  .. "," .. what
						  .. "," .. bits[0];
		}

		return table;
	}

	// Sparring modes from every Service that answers:
	//   GetStringUI("sparring.for")     "ParryRange", or "" for any room
	//   GetStringUI("sparring.modes")   "LABEL;SUB;CLIP|LABEL;SUB;CLIP"
	// With no answers the picker shows no mode tabs.
	private ui String SparringModes()
	{
		String packed = "";

		ServiceIterator it = ServiceIterator.Find("");
		if (!it) return packed;

		Service s;
		while (s = it.Next())
		{
			if (!s) continue;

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

	// Class name as words: PB_ZombieScientistChainsawGK -> "PB ZOMBIE SCIENTIST CHAINSAW GK".
	// Duplicates the arcade bestiary's rule; sharing it would add a cross-mod dependency.
	private ui static String Spaced(String raw)
	{
		String spaced = "";
		int n = raw.Length();

		for (int i = 0; i < n; i++)
		{
			String ch = raw.Mid(i, 1);

			if (ch == "_") { spaced = spaced .. " "; continue; }

			bool upper = (ch == ch.MakeUpper() && ch != ch.MakeLower());
			bool digit = (ch >= "0" && ch <= "9");

			if (i > 0)
			{
				String prev = raw.Mid(i - 1, 1);
				bool prevLower = (prev == prev.MakeLower()
								  && prev != prev.MakeUpper());
				bool prevDigit = (prev >= "0" && prev <= "9");

				// A capital after a lowercase letter or digit starts a word;
				// all-caps runs (GK, PB) stay whole.
				if (upper && (prevLower || prevDigit))
					spaced = spaced .. " ";

				// A digit after a lowercase letter starts a word: GayImp1 -> GAY IMP 1,
				// D3HellGuardianGK keeps D3.
				else if (digit && prevLower)
					spaced = spaced .. " ";
			}

			spaced = spaced .. ch;
		}

		// Strips ; , and |, the packed table's separators.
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

	// Row of the current partner; the picker opens on it.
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

	// Mode is set before the respawn: PlacePartner reads parryrange_cancel to
	// position the monster. The class travels in a cvar; a netevent carries integers only.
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

		// Non-empty closes the picker.
		return p[0];
	}
}
