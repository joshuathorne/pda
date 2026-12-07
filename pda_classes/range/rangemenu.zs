// Drill dial slider. MENUDEF name `ParryRangeSlider`, args label and cvar; bounds and step come
// from ParryRange_Handler.Bounds, the range the handler clamps to.
class OptionMenuItemParryRangeSlider : PDA_WordSlider
{
	OptionMenuItemParryRangeSlider Init(String label, Name command)
	{
		double lo, hi, step;
		[lo, hi, step] = ParryRange_Handler.Bounds(command);

		Super.Init(label, command, lo, hi, step, 0);
		return self;
	}

	override String Words()
	{
		if (mAction != 'parryrange_interval')
			return "";

		return Temporal_Words.Dur(ParryRange_Handler.Interval() / double(TICRATE));
	}
}
