// Parry Range options menu. Roster rows are built at Init from rangemon.txt
// (tools/make_rangelist.py); MENUDEF cannot list classes known only at load.
class ParryRange_Menu : OptionMenu
{
	// Prefix of a roster row's action; Init uses it to find existing rows.
	const PICK = "set parryrange_partner";

	override void Init(Menu parent, OptionMenuDescriptor desc)
	{
		Super.Init(parent, desc);

		// M_SetMenu builds a fresh instance per open (menu.cpp:532) on a shared
		// descriptor, so old roster rows go first. Measured: 16 -> 163 -> 163 rows.
		for (int i = desc.mItems.Size() - 1; i >= 0; i--)
		{
			let it = desc.mItems[i];
			if (!it) continue;

			String act = it.GetAction();

			if (act.IndexOf(PICK) == 0)
				desc.mItems.Delete(i);
		}

		int lump = Wads.CheckNumForFullName("rangemon.txt");
		if (lump < 0)
		{
			desc.mItems.Push(new("OptionMenuItemStaticText").InitDirect(
				"rangemon.txt missing - run tools/make_rangelist.py",
				Font.CR_RED));
			return;
		}

		Array<String> lines;
		String all = Wads.ReadLump(lump);
		all.Split(lines, "\n");

		int shown = 0;

		for (int i = 0; i < lines.Size(); i++)
		{
			String line = lines[i];
			line.Replace("\r", "");
			if (line.Length() == 0 || line.Mid(0, 1) == "#")
				continue;

			Array<String> bits;
			line.Split(bits, "|");
			if (bits.Size() < 2)
				continue;

			if (!(class<Actor>)(bits[0]))
				continue;

			String label = String.Format("%s  \cu(%s)", bits[0], bits[1]);

			// The class name travels in the cvar; a netevent carries integers only.
			String cmd = String.Format(
				"%s \"%s\"; netevent parryrange_respawn", PICK, bits[0]);

			desc.mItems.Push(new("OptionMenuItemCommand").Init(
				label, cmd, false, true));
			shown++;
		}

		if (shown == 0)
		{
			desc.mItems.Push(new("OptionMenuItemStaticText").InitDirect(
				"no listed monster exists in this stack", Font.CR_RED));
		}
	}
}
