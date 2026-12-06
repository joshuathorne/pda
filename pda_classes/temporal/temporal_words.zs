// Autosave setting values in player units (seconds, metres, saves per event), with named bands.
// Used by PDA_TabAutosave.ValueText and the TemporalSlider rows in MENUDEF.txt.
class Temporal_Words ui
{
	// A slider's value as words, or "" for an unhandled cvar.
	static String Value(Name act)
	{
		int v = Cv(act);
		int need = max(1, Cv("temporal_threshold"));

		if(act == 'temporal_cooldown')
			return Band(v, 90, 240, 0, "OFTEN", "NORMAL", "RARELY", "")
				.. " - " .. Dur(v);

		if(act == 'temporal_threshold')
			return Band(v, 60, 150, 250, "LOW", "NORMAL", "HIGH", "VERY HIGH");

		if(act == 'temporal_w_secret') return Per(v, need, "SECRETS");
		if(act == 'temporal_w_weapon') return Per(v, need, "WEAPONS");
		if(act == 'temporal_w_boss')   return Per(v, need, "BOSSES");
		if(act == 'temporal_w_area')   return Per(v, need, "AREAS");

		if(act == 'temporal_w_clock')
		{
			if(v <= 0) return "OFF";
			return "1 SAVE PER " .. Dur((need + v - 1) / v);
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
	static String Slots(int n)
	{
		String s = n == 1 ? "1 SLOT" : String.Format("%d SLOTS", n);

		if(Cv("disableautosave") <= 0) return s .. " - LEVEL STARTS SHARE THEM";
		if(n < 2) return s;

		return s .. " - " .. Dur((n - 1) * Cv("temporal_cooldown"))
			.. "+ BACK IN A MAP";
	}

	// What earns one save under the current weights.
	static String Recipe()
	{
		int need = max(1, Cv("temporal_threshold"));
		Array<String> ways;

		Count(ways, Cv("temporal_w_secret"), need, "A SECRET", "SECRETS");
		Count(ways, Cv("temporal_w_weapon"), need, "A WEAPON", "WEAPONS");
		Count(ways, Cv("temporal_w_boss"), need, "A BOSS", "BOSSES");
		Count(ways, Cv("temporal_w_area"), need, "A NEW AREA", "NEW AREAS");

		int clock = Cv("temporal_w_clock");
		if(clock > 0) ways.Push(Dur((need + clock - 1) / clock) .. " ALIVE");

		if(ways.Size() == 0) return "NOTHING - EVERY KIND IS OFF";

		String s = ways[0];
		for(int i = 1; i < ways.Size(); i++)
			s = s .. (i == ways.Size() - 1 ? " OR " : ", ") .. ways[i];

		return s;
	}

	static int Cv(Name cv)
	{
		let c = CVar.FindCVar(cv);
		return c ? c.GetInt() : 0;
	}

	// Band name for v. c <= 0 means three bands.
	private static String Band(int v, int a, int b, int c, String n0,
							   String n1, String n2, String n3)
	{
		if(v <= a) return n0;
		if(v <= b) return n1;
		if(c <= 0 || v <= c) return n2;
		return n3;
	}

	// Events per save at weight w. A save spends the whole total (Temporal_Handler.Want),
	// so overshoot never carries over.
	private static String Per(int w, int need, String plural)
	{
		if(w <= 0) return "OFF";

		int k = (need + w - 1) / w;
		if(k > 1) return String.Format("1 SAVE PER %d %s", k, plural);

		return "1 SAVE EACH";
	}

	private static void Count(out Array<String> ways, int w, int need,
							  String one, String plural)
	{
		if(w <= 0) return;

		int k = (need + w - 1) / w;
		ways.Push(k <= 1 ? one : String.Format("%d %s", k, plural));
	}

	// "45 S", "1.5 MIN", "3 MIN".
	static String Dur(double secs)
	{
		if(secs < 60)
			return secs == floor(secs) ? String.Format("%d S", int(secs))
									   : String.Format("%.1f S", secs);

		double m = secs / 60.0;
		return m == floor(m) ? String.Format("%d MIN", int(m))
							 : String.Format("%.1f MIN", m);
	}

	// 32 map units per metre (player height 56 = 1.75 m).
	private static String Metres(int units)
	{
		return String.Format("%d M", units / 32);
	}
}

// Slider that draws Temporal_Words beside the bar. MENUDEF name `TemporalSlider`, same args as
// `Slider`. Bar length matches the engine's (optionmenuitems.zs:747); the words replace the bar
// when both do not fit.
class OptionMenuItemTemporalSlider : OptionMenuItemSlider
{
	override int Draw(OptionMenuDescriptor desc, int y, int indent,
					  bool selected)
	{
		String words = Temporal_Words.Value(mAction);
		if(words.Length() == 0) return Super.Draw(desc, y, indent, selected);

		bool grey = IsGrayed();
		drawLabel(indent, y, selected ? OptionMenuSettings.mFontColorSelection
									  : OptionMenuSettings.mFontColor, grey);
		mDrawX = indent + CursorSpace();

		int bar = (12 * 16 + 4) * CleanXfac_1;
		int wide = Menu.OptionWidth(words) * CleanXfac_1;

		if(mDrawX + bar + wide <= screen.GetWidth())
		{
			DrawSlider(mDrawX, y, mMin, mMax, GetSliderValue(), -1, indent,
					   grey);
			drawText(mDrawX + bar, y, Font.CR_DARKGRAY, words, grey);
		}
		else
		{
			mSliderShort = 0;
			drawText(mDrawX, y, Font.CR_DARKGRAY, words, grey);
		}

		return indent;
	}
}
