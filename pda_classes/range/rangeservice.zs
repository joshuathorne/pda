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

		if (request == "pick.rows")
			return Table();

		// pick.modes reads a record's LABEL;SUB; pick.pane returns its CLIP.
		if (request == "pick.modes")
			return SparringModes(true);

		if (request == "pick.pane")
			return ModeField(i, F_CLIP);

		if (request == "pick.choose")
			return Choose(i, int(d));

		return "";
	}

	override int GetIntUI(String request, String s, int i, double d, Object o,
						  Name n)
	{
		if (request == "pick.mode")
			return CurrentMode();

		if (request == "pick.start")
			return StartRow();

		return 0;
	}

	// "practice.map": 1 when the map named `s` keeps no records.
	override int GetIntData(String request, String s, int i, double d, Object o, Name n)
	{
		return request == "practice.map" && s ~== ParryRange_Handler.RANGE_MAP;
	}

	// One string: per-row requests would re-parse rangemon.txt for every row.
	// Record: CLASS;CHAINS;NAME;ART;CARD,CARD. Empty CHAINS animates Spawn/See/Missile/Melee.
	private ui String Table()
	{
		String table = "";

		let r = ParryRange_Roster.Read();
		if (!r) return table;

		Map<String, int> used;

		for (int i = 0; i < r.cls.Size(); i++)
		{
			if (i > 0) table = table .. "|";

			// A name two monsters share is numbered.
			String pretty = Plain(PDA_Monsters.NameOf((class<Actor>)(r.cls[i])));

			int n = used.GetIfExists(pretty) + 1;
			used.Insert(pretty, n);
			if (n > 1) pretty = String.Format("%s %d", pretty, n);

			String what = r.shot[i].Length() > 0
						? "THROWS " .. Spaced(r.shot[i])
						  .. ",SPEED " .. r.speed[i]
						: r.ranged[i] ? "RANGED" : "MELEE ONLY";

			// ART is the front-view frame (sprite + "1"). The card's last line is
			// the exact class name, which summon needs.
			table = table .. r.cls[i] .. ";;" .. pretty .. ";"
						  .. r.art[i] .. "1;" .. pretty
						  .. "," .. what
						  .. "," .. r.cls[i];
		}

		return table;
	}

	// Contract: pda_themes docs/pickers.md "Sparring modes".
	private ui String SparringModes(bool report = false)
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

			Array<String> recs;
			s.GetStringUI("sparring.modes").Split(recs, "|", TOK_SKIPEMPTY);

			for (int i = 0; i < recs.Size(); i++)
			{
				String token = Field(recs[i], F_TOKEN);

				if (token != PARRY_TOKEN && token != CANCEL_TOKEN)
				{
					if (report)
						PDA_Report.Bad(s, "sparring.modes", recs[i],
									   "TOKEN must be parry or cancel.");
					continue;
				}

				// Cancel practice needs Arcade Doom (ParryRange_Handler.Cancelling).
				if (token == CANCEL_TOKEN && !PDA_Presence.Arcade())
					continue;

				packed = packed.Length() == 0 ? recs[i] : packed .. "|" .. recs[i];
			}
		}

		return packed;
	}

	// Record fields. TOKEN names what a mode does to the range; LABEL is display text.
	const F_CLIP = 2;
	const F_TOKEN = 3;
	const PARRY_TOKEN = "parry";
	const CANCEL_TOKEN = "cancel";

	private clearscope static String Field(String rec, int field)
	{
		Array<String> p;
		rec.Split(p, ";");

		return field < p.Size() ? p[field] : "";
	}

	private clearscope static bool IsCancel(String token)
	{
		return token == CANCEL_TOKEN;
	}

	// The published mode the range is in, or 0 when none matches.
	private ui int CurrentMode()
	{
		Array<String> recs;
		SparringModes().Split(recs, "|");

		for (int i = 0; i < recs.Size(); i++)
			if (IsCancel(Field(recs[i], F_TOKEN)) == ParryRange_Handler.Cancelling()) return i;

		return 0;
	}

	// One field of one mode's record, or "" for a mode nobody published.
	private ui String ModeField(int mode, int field)
	{
		Array<String> recs;
		SparringModes().Split(recs, "|");

		return mode >= 0 && mode < recs.Size() ? Field(recs[mode], field) : "";
	}

	// Class name as words: PB_ZombieScientistChainsawGK -> "PB ZOMBIE SCIENTIST CHAINSAW GK".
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

		return Plain(spaced).MakeUpper();
	}

	// The text without ; , and |, the packed table's separators.
	private ui static String Plain(String s)
	{
		s.Replace(";", "");
		s.Replace("|", "");
		s.Replace(",", "");
		return s;
	}

	// Row of the current partner; the picker opens on it.
	private ui int StartRow()
	{
		let r = ParryRange_Roster.Read();
		return r ? max(0, r.Row(ParryRange_Handler.PartnerName())) : 0;
	}

	// Mode is set before the respawn: PlacePartner reads parryrange_cancel to
	// position the monster. The class travels in a cvar; a netevent carries integers only.
	// The picker opens on CurrentMode and sends 0 with no strip: neither case writes the mode.
	private ui String Choose(int row, int mode)
	{
		let r = ParryRange_Roster.Read();
		if (!r || row < 0 || row >= r.cls.Size()) return "";

		String token = ModeField(mode, F_TOKEN);
		if (token.Length() > 0 && mode != CurrentMode())
			CVar.FindCVar('parryrange_cancel').SetBool(IsCancel(token));

		ParryRange_Handler.PartnerCvar().SetString(r.cls[row]);

		EventHandler.SendNetworkEvent("parryrange_respawn");

		// Non-empty closes the picker.
		return r.cls[row];
	}
}
