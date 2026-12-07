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
			return "AUTOSAVE;tt";

		if (request == "guide.page")
			return Page(s);

		return "";
	}

	// Blocks split on "|", fields on ";"; payloads must contain neither.
	private ui String Page(String key)
	{
		if (key == "tt") return PageAutosave();

		return "";
	}

	// Shown on every page: a disabled autosave is otherwise indistinguishable from a working one.
	// disableautosave is an engine cvar (VkDoom g_game.cpp:2228-2230).
	private ui String OffNote()
	{
		if (!temporal_enabled)
			return "|NOTE;Switched off. AUTOSAVE tab, Autosave.";

		if (disableautosave >= 2)
			return "|NOTE;The engine refuses autosaves entirely. AUTOSAVE"
				 .. " tab, Engine autosave: Never.";

		if (Temporal_Handler.NoSlots())
			return "|NOTE;No autosave slots, so nothing is kept. AUTOSAVE"
				 .. " tab, Autosave slots.";

		return "";
	}

	private ui String PageAutosave()
	{
		String doc = "HEAD;AUTOSAVE"
			.. OffNote()
			.. "|TEXT;The device writes points you can step back to."
			.. "|RULE;"
			.. "|TEXT;" .. Worth();

		if (!Earns()) return doc;

		doc = doc .. "|TEXT;" .. Safe();

		if (Temporal_Handler.NoSlots()) return doc;

		return doc
			.. "|RULE;"
			.. "|HEAD;HOW FAR BACK"
			.. "|TEXT;" .. Reach()
			.. "|NOTE;" .. Slots();
	}

	// True when any progress kind, the clock included, earns points.
	private ui bool Earns()
	{
		return temporal_w_secret > 0 || temporal_w_weapon > 0
			|| temporal_w_boss > 0 || temporal_w_area > 0
			|| temporal_w_clock > 0;
	}

	// Lists only the safety rules the settings leave on.
	private ui String Safe()
	{
		int floorPct = temporal_health_floor;
		int dwell = temporal_dwell;
		int lockout = temporal_lockout;

		String s = "It waits for the fight to end: you on the ground";

		if (floorPct > 0)
			s = s .. String.Format(" with at least %d%% health", floorPct);

		s = s .. ", nothing hunting you";

		if (temporal_latent)
			s = s .. ", no sleeping monster nearby that can see you";

		if (dwell > 0)
			s = s .. String.Format(", for %s", Secs(dwell));

		s = s .. ".";

		if (lockout > 0)
			s = s .. String.Format(" A switch you press, a key, a line you cross,"
				.. " or a wall set off by your shot or one aimed at you makes it"
				.. " wait at least %s.", Secs(lockout));

		return s;
	}

	// Lists only the progress kinds whose weight is above zero.
	private ui String Worth()
	{
		if (!Earns())
		{
			String none = "Nothing is set to count as progress, so the device"
						.. " never saves inside a map. AUTOSAVE tab, WHAT COUNTS.";

			return temporal_at_start
				 ? none .. " It still saves as a new game starts."
				 : none;
		}

		String s = "";

		if (temporal_w_secret > 0) s = Add(s, "a secret");
		if (temporal_w_weapon > 0) s = Add(s, "a weapon you did not have");
		if (temporal_w_boss > 0)   s = Add(s, "a boss");
		if (temporal_w_area > 0)   s = Add(s, "ground you have never walked");

		if (s.Length() == 0)
			return "Only staying alive counts, so a save comes after a long"
				 .. " enough stretch. AUTOSAVE tab, WHAT COUNTS.";

		String doc = String.Format("You earn points for %s. An autosave takes %d.",
								   s, Temporal_Handler.Threshold());

		if (temporal_w_clock > 0)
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
		int secs = Temporal_Handler.Cooldown();
		int slots = autosavecount;

		String s = String.Format("One every %d seconds at most inside a map, ", secs)
				 .. (slots == 1 ? "into a single slot." : String.Format("over %d slots.", slots));

		if (disableautosave <= 0)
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

	private ui String Secs(int tics)
	{
		return String.Format("%.1f seconds", double(tics) / TICRATE);
	}

	// The AUTOSAVE tab edits autosavecount.
	private ui String Slots()
	{
		int n = autosavecount;

		String shared = n == 1
					  ? "Autosaves share the engine's one slot, so each replaces the last."
					  : String.Format("Autosaves share the engine's %d slots, so the %s"
									  .. " overwrites the oldest.", n, Nth(n + 1));

		return shared .. " Raise Autosave slots on the AUTOSAVE tab to keep more history.";
	}

	// English ordinal: 3rd, 11th, 21st.
	private ui String Nth(int n)
	{
		int u = n % 10;
		String suffix = (n % 100 >= 11 && n % 100 <= 13) ? "th"
					  : u == 1 ? "st" : u == 2 ? "nd" : u == 3 ? "rd" : "th";

		return String.Format("%d%s", n, suffix);
	}
}
