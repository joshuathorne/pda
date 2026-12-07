// Autosave setting values in player units (seconds, metres, saves per event), with named bands.
// Used by the TemporalSlider rows in MENUDEF.txt.
class Temporal_Words ui
{
	// A slider's value as words, or "" for an unhandled cvar.
	clearscope static String Value(Name act)
	{
		let c = CVar.FindCVar(act);
		if(!c) return "";

		int v = c.GetInt();

		if(act == 'temporal_cooldown')
			return Band(v, 90, 240, 0, "OFTEN", "NORMAL", "RARELY", "")
				.. " - " .. Dur(Temporal_Handler.Cooldown());

		if(act == 'temporal_threshold')
			return Band(v, 60, 150, 250, "LOW", "NORMAL", "HIGH", "VERY HIGH");

		if(act == 'temporal_w_secret') return Per(v, "SECRETS");
		if(act == 'temporal_w_weapon') return Per(v, "WEAPONS");
		if(act == 'temporal_w_boss')   return Per(v, "BOSSES");
		if(act == 'temporal_w_area')   return Per(v, "AREAS");

		if(act == 'temporal_w_clock')
		{
			if(v <= 0) return "OFF";
			return "1 SAVE PER " .. Dur(max(Needed(v), Temporal_Handler.Cooldown()));
		}

		if(act == 'temporal_dwell')
		{
			if(v <= 0) return "AT ONCE";
			return Band(v, 35, 105, 0, "SHORT", "NORMAL", "LONG", "")
				.. " - " .. Dur(v / double(TICRATE));
		}

		if(act == 'temporal_health_floor')
		{
			if(v <= 0) return "ANY";
			return Band(v, 35, 65, 0, "WOUNDED", "HEALTHY", "NEAR FULL", "")
				.. String.Format(" - %d%%+", v);
		}

		if(act == 'temporal_lockout')
		{
			if(v <= 0) return "OFF";
			return Band(v, 70, 140, 0, "SHORT", "NORMAL", "LONG", "")
				.. " - " .. Dur(v / double(TICRATE));
		}

		if(act == 'temporal_latent_range')
			return Band(v, 256, 640, 0, "NEAR", "SAME ROOM", "FAR", "")
				.. " - " .. Metres(v);

		if(act == 'temporal_threat_range')
			return Band(v, 640, 1408, 0, "NEAR", "MEDIUM", "FAR", "")
				.. " - " .. Metres(v);

		if(act == 'temporal_notify_tics')
			return Dur(v / double(TICRATE));

		if(act == 'autosavecount') return Slots(v);

		return "";
	}

	// Slot count and time reach. The reach holds only within one map with disableautosave > 0:
	// level-start saves share the ring and the cooldown resets per map.
	clearscope static String Slots(int n)
	{
		String s = n == 1 ? "1 SLOT" : String.Format("%d SLOTS", n);

		if(disableautosave <= 0) return s .. " - LEVEL STARTS SHARE THEM";
		if(n < 2) return s;

		return s .. " - " .. Dur((n - 1) * Temporal_Handler.Cooldown())
			.. "+ BACK IN A MAP";
	}

	// What earns one save under the current weights; "" when nothing does.
	clearscope static String Recipe()
	{
		Array<String> ways;

		Count(ways, temporal_w_secret, "A SECRET", "SECRETS");
		Count(ways, temporal_w_weapon, "A WEAPON", "WEAPONS");
		Count(ways, temporal_w_boss, "A BOSS", "BOSSES");
		Count(ways, temporal_w_area, "A NEW AREA", "NEW AREAS");

		if(temporal_w_clock > 0)
			ways.Push(Dur(Needed(temporal_w_clock)) .. " ALIVE");

		if(ways.Size() == 0) return "";

		String s = ways[0];
		for(int i = 1; i < ways.Size(); i++)
			s = s .. (i == ways.Size() - 1 ? " OR " : ", ") .. ways[i];

		return s;
	}

	// For a cvar known to be declared.
	clearscope static int Cv(Name cv)
	{
		return CVar.FindCVar(cv).GetInt();
	}

	// Band name for v. c <= 0 means three bands.
	private clearscope static String Band(int v, int a, int b, int c, String n0,
							   String n1, String n2, String n3)
	{
		if(v <= a) return n0;
		if(v <= b) return n1;
		if(c <= 0 || v <= c) return n2;
		return n3;
	}

	// Events (seconds, for the clock) that earn one save at weight w > 0. A save spends the
	// whole total (Temporal_Handler.Fire), so overshoot never carries over.
	private clearscope static int Needed(int w)
	{
		return (Temporal_Handler.Threshold() + w - 1) / w;
	}

	private clearscope static String Per(int w, String plural)
	{
		if(w <= 0) return "OFF";

		int k = Needed(w);
		if(k > 1) return String.Format("1 SAVE PER %d %s", k, plural);

		return "1 SAVE EACH";
	}

	private clearscope static void Count(out Array<String> ways, int w,
							  String one, String plural)
	{
		if(w <= 0) return;

		int k = Needed(w);
		ways.Push(k <= 1 ? one : String.Format("%d %s", k, plural));
	}

	// "45 S", "1.5 MIN", "3 MIN".
	clearscope static String Dur(double secs)
	{
		if(secs < 60)
			return secs == floor(secs) ? String.Format("%d S", int(secs))
									   : String.Format("%.1f S", secs);

		double m = secs / 60.0;
		return m == floor(m) ? String.Format("%d MIN", int(m))
							 : String.Format("%.1f MIN", m);
	}

	// 32 map units per metre (player height 56 = 1.75 m).
	private clearscope static String Metres(int units)
	{
		return String.Format("%d M", units / 32);
	}
}

// MENUDEF name `TemporalSlider`, same args as `Slider`.
class OptionMenuItemTemporalSlider : PDA_WordSlider
{
	override String Words() { return Temporal_Words.Value(mAction); }
}
