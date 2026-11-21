// The sparring partner picker - a SHIM onto the framework's own.
//
// PDA_Picker is a grid of things with a mode row and a selection pane, which
// is exactly this screen, so this class does not draw one. It opens that and
// passes ITSELF as the parent: the framework routes on the opener's class
// name, asking every Service which opener it serves, so neither side ever
// names a class belonging to the other. ParryRange_Service answers the
// `pick.*` protocol and owns what the choices are.
//
// ArtForRow is static because ParryRange_Service applies the same rule when it
// builds `pick.rows`, and one rule in two places drifts.
class ParryRange_Picker : ListMenu
{
	// The framework's picker, when the framework is loaded. Resolved once at
	// Init, because a lookup that can fail should fail where it can be
	// handled rather than in the middle of a draw.
	// Typed as a GenericMenu and not a Menu, which is load-bearing - see the
	// Ticker. `GenericMenu` is an ENGINE class (menu.zs:381-387), so naming it
	// costs this mod no dependency at all.
	private class<GenericMenu> better;
	private bool handed;
	private bool handedBack;
	override void Init(Menu parent, ListMenuDescriptor desc)
	{
		Super.Init(parent, desc);

		// A Name in a VARIABLE, never a literal: a literal in a class<T> cast
		// binds at COMPILE time, which fails two opposite ways - null for a
		// class that exists, and a fatal "Unknown class name" for one that
		// does not. Through a variable it is a runtime lookup.
		Name want = 'PDA_Picker';
		better = (class<GenericMenu>)(want);
	}

	// The framework's picker closed. `Close` sets CurrentMenu to the parent
	// and calls this on it (menu.cpp:348-361), so this is where we learn the
	// player is on their way back out - and we are a pass-through, so we go
	// with them.
	//
	// The close itself happens on the next tic rather than here: this runs
	// INSIDE the child's Close, which carries on afterwards to start a
	// transition and destroy that child, and closing ourselves underneath it
	// is reentrancy for no gain.
	override void OnReturn()
	{
		if (better) handedBack = true;
	}

	// Hand the screen to the framework instead of taking it, then follow the
	// player back out when they leave it.
	//
	// IN THE TICKER, because there is nowhere earlier. `ActivateMenu` is
	// `native void` with no `virtual` (menu.zs:148) and overriding it is a
	// load-time "Attempt to override non-existent virtual function"; `Init`
	// is too early, because the menu system calls Init and THEN activates us,
	// which would put this menu straight back on top of the one it opened.
	//
	// We pass OURSELVES as the parent, which is what the framework routes on:
	// it asks every Service which opener it serves and keeps the one that
	// answers with this class's name. That makes this object the link between
	// the two sides, so it stays on the stack rather than closing here.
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

		// HELD AS A GenericMenu, NOT A Menu. `Menu.Init` is not virtual
		// (menu.zs:156); GenericMenu exists for no other reason than to
		// introduce a virtual one (menu.zs:381-387). A screen held as a Menu
		// and sent Init therefore runs the BASE and never its own, which
		// compiles clean, opens an uninitialised screen, and aborts on the
		// first frame - measured here as "tried to read from address zero,
		// called from PDA_Grid.FirstVisible", a null widget the screen's own
		// Init would have built.
		let m = GenericMenu(new(better));

		if (m)
		{
			m.Init(self);
			m.ActivateMenu();
			return;
		}

		// It exists and would not build. Close rather than sit on an empty
		// menu the player cannot leave.
		Close();
	}

	override void Drawer()
	{
		// The gap on either side of the framework's picker - the tic before
		// the Ticker hands over, and the one after it hands back. A dim and
		// nothing else: drawing the level there would flash it.
		Screen.Dim(0, 0.75, 0, 0, int(Screen.GetWidth()),
				   int(Screen.GetHeight()));
	}

	// The same test, callable without an instance.
	//
	// Static because ParryRange_Service applies it too: the PDA's copy of this
	// screen must offer the same monsters as ours, and two copies of a
	// 23-of-145 rule would drift the first time either was touched.
	static TextureID ArtForRow(String artName, String clsName)
	{
		TextureID t;

		if (artName.Length() > 0)
		{
			t = TexMan.CheckForTexture(artName .. "1", TexMan.Type_Any);
			if (!t.IsValid())
				t = TexMan.CheckForTexture(artName .. "0", TexMan.Type_Any);

			// The size test applies HERE as well, not only in the walk: 6 of
			// the 145 rows resolved a perfectly valid texture by name that
			// paints nothing (`NULLA` and friends). Taking IsValid as the
			// answer is what left them blank.
			if (t.IsValid())
			{
				Vector2 sz = TexMan.GetScaledSize(t);
				if (sz.x >= 2 && sz.y >= 2)
					return t;
			}
		}

		return ArtFromClass(clsName);
	}

	// The engine's own answer: walk the class's Spawn chain and take the first
	// frame that actually resolves to a texture.
	//
	// A monster's Spawn label is often a zero-tic dispatch frame, so the first
	// state is not reliably drawable - hence the short walk rather than one
	// lookup. GetSpriteTexture resolves sprite + frame + rotation in one go
	// and needs no string building, which is what the name-based path gets
	// wrong. Both it and GetDefaultByType are used by the engine's own MENUS
	// (playerdisplay.zs:96-99, :293), so they are legal from ui scope here.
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

		// Spawn first, because that is what the monster looks like standing
		// still, then the labels that are guaranteed to have real art on
		// anything that fights. Arcade measured 56 of 363 monsters resolving
		// NOTHING from Spawn alone, so one label is not enough.
		//
		// FindStateByString, not FindState: a StateLabel resolves at COMPILE
		// time, so a label chosen at runtime cannot be one (actor.zs:823-824).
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

				// IsValid is NOT "draws something". TNT1A0 - the null sprite
				// so many Spawn chains begin with - returns a perfectly valid
				// TextureID and paints nothing, which is how the first
				// version of this walk "recovered" seventeen cells that were
				// still blank on screen. Caught by looking at a capture, not
				// by the cancel that said zero.
				Vector2 sz = TexMan.GetScaledSize(tex);
				if (sz.x < 2 || sz.y < 2)
					continue;

				return tex;
			}
		}

		return none;
	}
}
