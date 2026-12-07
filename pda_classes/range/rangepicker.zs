// Opens PDA_Picker with itself as parent; ParryRange_Service answers pick.* for it. By class name:
// M_SetMenu creates a GenericMenu subclass that has no MENUDEF descriptor (VkDoom menu.cpp:572-585).
class ParryRange_Picker : GenericMenu
{
	private bool handed;
	private bool handedBack;

	// Runs inside the child's Close (menu.cpp:348-361); this menu closes on the next tic.
	override void OnReturn()
	{
		handedBack = true;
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

		if (handed) return;

		handed = true;

		let m = PDA_Picker(new('PDA_Picker'));
		m.Init(self);
		m.ActivateMenu();
	}

	override void Drawer()
	{
		// Covers the tic before hand-off and the tic after return.
		Screen.Dim(0, 0.75, 0, 0, int(Screen.GetWidth()),
				   int(Screen.GetHeight()));
	}

	// The named sprite's front view, else the class's own art; invalid when neither paints.
	clearscope static TextureID ArtForRow(String artName, String clsName)
	{
		TextureID t;

		if (artName.Length() > 0)
		{
			t = TexMan.CheckForTexture(artName .. "1", TexMan.Type_Any);
			if (!t.IsValid())
				t = TexMan.CheckForTexture(artName .. "0", TexMan.Type_Any);

			if (PDA_SpriteFrame.Paints(t))
				return t;
		}

		TextureID none;
		State s = PDA_SpriteFrame.DrawableState((class<Actor>)(clsName));
		return s ? s.GetSpriteTexture(0) : none;
	}
}
