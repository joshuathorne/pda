// Opens PDA_Picker with itself as parent; ParryRange_Service answers the pick.*
// protocol for this opener class.
class ParryRange_Picker : ListMenu
{
	// PDA_Picker, or null without the framework. Must be GenericMenu; see Ticker.
	private class<GenericMenu> better;
	private bool handed;
	private bool handedBack;
	override void Init(Menu parent, ListMenuDescriptor desc)
	{
		Super.Init(parent, desc);

		// Name via a variable: a literal in a class<T> cast binds at compile time.
		Name want = 'PDA_Picker';
		better = (class<GenericMenu>)(want);
	}

	// Runs inside the child's Close (menu.cpp:348-361); this menu closes on the next tic.
	override void OnReturn()
	{
		if (better) handedBack = true;
	}

	// Hands off in the Ticker: ActivateMenu is non-virtual (menu.zs:148) and Init
	// runs before this menu activates. Stays on the stack as the routing parent.
	override void Ticker()
	{
		Super.Ticker();

		if (handedBack)
		{
			handedBack = false;
			Close();
			return;
		}

		if (!better || handed) return;

		handed = true;

		// Menu.Init is non-virtual (menu.zs:156); GenericMenu makes it virtual
		// (menu.zs:381-387). Held as a Menu, the base Init runs and the first frame aborts.
		// Measured abort: "tried to read from address zero" in PDA_Grid.FirstVisible.
		let m = GenericMenu(new(better));

		if (m)
		{
			m.Init(self);
			m.ActivateMenu();
			return;
		}

		// Close so the player is not left on an empty menu.
		Close();
	}

	override void Drawer()
	{
		// Covers the tic before hand-off and the tic after return.
		Screen.Dim(0, 0.75, 0, 0, int(Screen.GetWidth()),
				   int(Screen.GetHeight()));
	}

	// Static so ParryRange_Service applies the same art rule to pick.rows.
	static TextureID ArtForRow(String artName, String clsName)
	{
		TextureID t;

		if (artName.Length() > 0)
		{
			t = TexMan.CheckForTexture(artName .. "1", TexMan.Type_Any);
			if (!t.IsValid())
				t = TexMan.CheckForTexture(artName .. "0", TexMan.Type_Any);

			// A valid name can paint nothing (NULLA: 6 of 145 rows); require 2x2.
			if (t.IsValid())
			{
				Vector2 sz = TexMan.GetScaledSize(t);
				if (sz.x >= 2 && sz.y >= 2)
					return t;
			}
		}

		return ArtFromClass(clsName);
	}

	// First drawable frame from the class's state chains. GetSpriteTexture and
	// GetDefaultByType are ui-legal (playerdisplay.zs:96-99, :293).
	private static TextureID ArtFromClass(String clsName)
	{
		TextureID none;

		if (clsName.Length() == 0)
			return none;

		class<Actor> c = (class<Actor>)(clsName);
		if (!c)
			return none;

		let def = GetDefaultByType(c);
		if (!def)
			return none;

		// Spawn alone resolves nothing for 56 of 363 monsters. FindStateByString
		// because a StateLabel binds at compile time (actor.zs:823-824).
		static const String LABELS[] = { "Spawn", "See", "Missile", "Melee",
										 "Pain", "Raise" };

		for (int L = 0; L < LABELS.Size(); L++)
		{
			State s = def.FindStateByString(LABELS[L]);

			for (int n = 0; n < 16 && s; n++, s = s.NextState)
			{
				TextureID tex;
				bool flip;
				vector2 sc;
				[tex, flip, sc] = s.GetSpriteTexture(0);

				if (!tex.IsValid())
					continue;

				// TNT1A0 is valid and paints nothing; require 2x2.
				Vector2 sz = TexMan.GetScaledSize(tex);
				if (sz.x < 2 || sz.y < 2)
					continue;

				return tex;
			}
		}

		return none;
	}
}
