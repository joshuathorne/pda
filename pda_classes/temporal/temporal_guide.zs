// The autosave's SKILLS page, contributed over `Service`.
// Every figure is read live from the cvars.
// `guide.for` answers the role "skills"; see PDA_Guide.Discover. "" would answer every guide.
class Temporal_Guide : Service
{
	// ZScript `switch` rejects a String; use if-chains.
	override String GetStringUI(String request, String s, int i, double d,
								Object o, Name n)
	{
		if (request == "guide.for")
			return "skills";

		if (request == "guide.entries")
			return "RECALL;tt";

		if (request == "guide.page")
			return Page(s);

		return "";
	}

	// Blocks split on "|", fields on ";"; payloads must contain neither.
	private ui String Page(String key)
	{
		if (key == "tt") return PageRecall();

		return "";
	}

	// Shown on every page: a disabled autosave is otherwise indistinguishable from a working one.
	private ui String OffNote()
	{
		if (!CvBool('temporal_enabled'))
			return "|NOTE;Switched off. AUTOSAVE tab, Autosave.";

		let dis = CVar.FindCVar("disableautosave");
		if (dis && dis.GetInt() >= 2)
			return "|NOTE;The engine refuses autosaves entirely. AUTOSAVE"
				 .. " tab, Engine autosave: Never.";

		return "";
	}

	// RECALL page

	private ui String PageRecall()
	{
		return "HEAD;RECALL"
			.. OffNote()
			.. "|TEXT;The device writes a point you can step back to. Not on"
			.. " a timer, and not when you touch something - it waits for a"
			.. " fight to end, and only bothers if you got something out of"
			.. " the fight."
			.. "|RULE;"
			.. "|TEXT;" .. Worth()
			.. "|TEXT;" .. String.Format(
				"Safe means nothing hunting you and nothing able to see you"
				.. " that has not woken, held for %s, with you on the ground"
				.. " and above %d%% health. A switch, a key or a crossed line"
				.. " holds it shut for %s longer.",
				Secs(CvInt('temporal_dwell')),
				CvInt('temporal_health_floor'),
				Secs(CvInt('temporal_lockout')))
			.. "|RULE;"
			.. "|HEAD;HOW FAR BACK"
			.. "|TEXT;" .. Reach()
			.. "|NOTE;" .. Slots();
	}

	// Lists only the progress kinds whose weight is above zero.
	private ui String Worth()
	{
		String s = "";

		if (CvInt('temporal_w_secret') > 0) s = Add(s, "a secret");
		if (CvInt('temporal_w_weapon') > 0) s = Add(s, "a weapon you did"
													   " not have");
		if (CvInt('temporal_w_boss') > 0)   s = Add(s, "a boss");
		if (CvInt('temporal_w_area') > 0)   s = Add(s, "ground you have"
													   " never walked");

		if (s.Length() == 0)
			return "Nothing is set to count as progress, so only the clock"
				 .. " earns a point. AUTOSAVE tab, WHAT COUNTS.";

		String doc = String.Format("Worth it means %s - %d points earns one.",
								   s, max(1, CvInt('temporal_threshold')));

		if (CvInt('temporal_w_clock') > 0)
			doc = doc .. " Staying alive counts slowly, so a dull stretch"
					  .. " earns one eventually.";

		return doc .. " A key counts for nothing - it usually springs the"
				   .. " ambush you would least like to arrive in.";
	}

	private ui String Add(String a, String b) const
	{
		return a.Length() == 0 ? b : a .. ", " .. b;
	}

	// Save interval times slot count. The time reach holds only within one map with
	// disableautosave > 0: level-start saves share the ring and the cooldown resets per map.
	private ui String Reach()
	{
		int secs = CvInt('temporal_cooldown');
		let c = CVar.FindCVar("autosavecount");
		int slots = c ? max(1, c.GetInt()) : 4;
		let d = CVar.FindCVar("disableautosave");

		String s = String.Format(
			"One every %d seconds at most inside a map, over %d slots.",
			secs, slots);

		if (!d || d.GetInt() <= 0)
			return s .. " The engine's own save at each level start takes a"
					 .. " slot too.";

		if (slots < 2) return s;

		int t = secs * (slots - 1);
		String back = t < 120 ? String.Format("%d seconds", t)
							  : String.Format("%d minutes", t / 60);

		return s .. " Inside one map the oldest is at least " .. back
				 .. " back. Fewer seconds fills the slots with the last few"
				 .. " minutes.";
	}




	// Helpers

	// Seconds of clock credit needed to reach `need` from zero.
	private ui int Drip(int need)
	{
		int per = CvInt('temporal_w_clock');
		return per > 0 ? need / per : 0;
	}

	private ui String Secs(int tics)
	{
		return String.Format("%.1f seconds", double(tics) / TICRATE);
	}

	// `autosavecount` is an engine cvar; the AUTOSAVE tab edits it.
	private ui String Slots()
	{
		let c = CVar.FindCVar("autosavecount");
		int n = c ? c.GetInt() : 4;

		return String.Format(
			"Recall points share the engine's %d autosave slots, so the %s"
			.. " overwrites the oldest. Raise Autosave slots on the AUTOSAVE tab"
			.. " to keep more history.", n, Nth(n + 1));
	}

	private ui String Nth(int n)
	{
		if (n == 2) return "second";
		if (n == 3) return "third";
		if (n == 4) return "fourth";
		if (n == 5) return "fifth";

		return String.Format("%dth", n);
	}

	private ui int CvInt(Name cv)
	{
		let c = CVar.FindCVar(cv);
		return c ? c.GetInt() : 0;
	}

	private ui bool CvBool(Name cv)
	{
		let c = CVar.FindCVar(cv);
		return c ? c.GetBool() : false;
	}
}
