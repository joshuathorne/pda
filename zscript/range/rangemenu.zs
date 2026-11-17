// The Parry Range menu.
//
// A real OptionMenu rather than anything drawn by hand: it scrolls, it takes
// the mouse and the keyboard, it obeys the player's menu scaling and it looks
// like the rest of the game's options for free. The one thing MENUDEF cannot
// do is list 91 monsters that are only known after the packs are read, so the
// items are built here at Init instead.
//
// The list is rangemon.txt - monsters that actually fire something the parry
// can catch, resolved from the state tables by tools/make_rangelist.py,
// because ZScript cannot see which projectile a state fires.
class ParryRange_Menu : OptionMenu
{
	// What a roster row's action starts with, which is also how one is
	// recognised again. See Init.
	const PICK = "set parryrange_partner";

	override void Init(Menu parent, OptionMenuDescriptor desc)
	{
		Super.Init(parent, desc);

		// THE ROSTER IS REMOVED BEFORE IT IS REBUILT, recognised by its own
		// action rather than by a count.
		//
		// M_SetMenu makes a FRESH instance on every open (menu.cpp:532), so an
		// instance flag cannot guard this and the roster stacks another copy
		// onto a descriptor the settings tab also borrows. Measured
		// idempotent: 16 rows -> 163 -> 163 -> 163.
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

			// A class the current stack does not define is not offered at all:
			// one generated list has to serve whatever is loaded.
			if (!(class<Actor>)(bits[0]))
				continue;

			// The label carries what it throws, because that is the whole
			// reason to pick one monster over another here.
			String label = String.Format("%s  \cu(%s)", bits[0], bits[1]);

			// A netevent carries integers only, so the class name travels in
			// the cvar and the event just asks for a respawn. Sending an
			// index instead would go stale the moment the list is
			// regenerated or a different pack is loaded.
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
