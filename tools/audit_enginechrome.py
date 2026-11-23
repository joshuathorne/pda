#!/usr/bin/env python3
"""The engine's own menu chrome must never draw over the device.

WHY THIS EXISTS
---------------
Reported from play as "clicking a loadout set triggers the uzdoom overlay -
you can only see it because of the icon in the upper left". The icon is
M_BACK_D, GZDoom's menu BACK BUTTON, and the whole chain is engine code:

  1. the device opens an engine menu that keeps drawing the device under it.
     `PDA_Page.OpenEntry` does this - TextEnterMenu's Drawer opens with
     `mParentMenu.Drawer()` (textentermenu.zs:315);
  2. that menu does NOT override OnUIEvent, so the base one runs and any
     mouse move sets `BackbuttonTime = 4*GameTicRate` (menu.zs:240);
  3. its Drawer ENDS in `Super.Drawer()` (textentermenu.zs:376), and
     `Menu.Drawer` paints the button whenever `self == GetCurrentMenu()`,
     `BackbuttonAlpha > 0`, `m_show_backbutton >= 0` and `m_use_mouse`
     (menu.zs:274-292).

`m_show_backbutton` picks the corner, and 0 - the default - is the top left,
which on this page is the top of the destination rail. `MouseEventBack` makes
that corner a live click target as well, firing MKEY_Back from it.

Nothing in the chain is ours to change, so `PDA_Page.Drawer` holds the two
globals at zero. It works because the engine menu calls the PARENT's Drawer
before its own `Super.Drawer()`, so our line lands first.

WHAT IT CHECKS
--------------
  SUPPRESS   page.txt's Drawer still zeroes BackbuttonTime and
             BackbuttonAlpha. Delete that and the button comes back.
  CHAIN      no PDA menu chains Super.Drawer(). That paints the engine's
             chrome directly, which is the same bug by a shorter route.
  BANNED     nobody calls OpenTextEnter or StartMessage. Both open an
             engine menu that keeps drawing this page underneath, so the
             engine's corner hotspot is live behind it; and a TextEnterMenu
             draws nothing at all, which looks exactly like a dead click.
             The device asks and types for itself - PDA_Page.OpenEntry and
             PDA_Page.Confirm.

SUPPRESS still matters with both of those gone, because a BORROWED engine
row can open a helper menu of its own - the key-binding EnterKey menu the
settings strip inherits - and that one draws through this page too.

`Menu.SetMenu` is deliberately NOT a failure: it REPLACES the device with
another screen, and the engine's chrome belongs to the engine there. Those
sites are listed, not judged.

Run from anywhere:  python Addons/CUSTOM/pda/tools/audit_enginechrome.py
"""
import os
import pathlib
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_MOD = os.path.dirname(_HERE)
ZS = os.path.join(_MOD, "pda_classes")

# The file that must hold the suppression, because every engine menu a
# borrowed row opens draws this one underneath.
GATEKEEPER = "page.txt"

# The device types and asks for itself - PDA_Page.OpenEntry and
# PDA_Page.Confirm - so asking the engine for either is banned outright.
BANNED = r"\b(OpenTextEnter|StartMessage)\s*\("
REPLACES = r"\bMenu\s*\.\s*SetMenu\s*\("
CHAIN = r"\bSuper\s*\.\s*Drawer\s*\("


def strip(src):
    """Comments and string bodies out, so prose cannot trip a check."""
    src = re.sub(r"//[^\n]*", "", src)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r'"(?:[^"\\]|\\.)*"', '""', src)
    return src


def files():
    root = pathlib.Path(ZS)

    for f in sorted(root.rglob("*")):
        if f.suffix in (".txt", ".zs") and f.is_file():
            raw = f.read_text(encoding="utf-8")
            yield f.relative_to(root).as_posix(), strip(raw)


def line_of(src, pos):
    return src.count("\n", 0, pos) + 1


def main():
    fails = []
    replaces = []
    scanned = 0

    page = None

    for path, src in files():
        scanned += 1
        name = os.path.basename(path)

        if name == GATEKEEPER:
            page = src

        for m in re.finditer(CHAIN, src):
            fails.append((path, line_of(src, m.start()), "CHAIN",
                          "Super.Drawer() paints the engine's menu chrome "
                          "over this page. Draw what this page needs."))

        for m in re.finditer(BANNED, src):
            fails.append((path, line_of(src, m.start()), "BANNED",
                          m.group(1) + "() hands the screen to an engine menu "
                          "that keeps drawing this page underneath, so the "
                          "engine's corner hotspot is live behind it. Use "
                          "PDA_Page.OpenEntry or PDA_Page.Confirm."))

        for m in re.finditer(REPLACES, src):
            replaces.append((path, line_of(src, m.start())))

    # ------------------------------------------------------------- SUPPRESS
    if page is None:
        fails.append((GATEKEEPER, 0, "SUPPRESS", "not found at all."))
    else:
        drawer = re.search(r"override\s+void\s+Drawer\s*\(\s*\)", page)
        ok = False

        if drawer:
            body = page[drawer.end():drawer.end() + 4000]
            ok = (re.search(r"\bBackbuttonTime\s*=\s*0", body)
                  and re.search(r"\bBackbuttonAlpha\s*=\s*0", body))

        if not ok:
            fails.append((GATEKEEPER, 0, "SUPPRESS",
                          "PDA_Page.Drawer no longer zeroes BackbuttonTime "
                          "and BackbuttonAlpha. The engine's back button "
                          "draws in the corner m_show_backbutton names, "
                          "which on this page is the rail."))

    print("audit_enginechrome - the engine's menu chrome over the device")
    print("=" * 62)
    print(f"  files scanned             {scanned:4d}")
    print(f"  menus that REPLACE this one {len(replaces):2d}  "
          "(the engine's chrome is correct there)")

    for path, ln in replaces:
        print(f"      {path}:{ln}")

    if not fails:
        print()
        print("OK - the back button cannot draw over this page.")
        return 0

    print()
    for path, ln, rule, why in fails:
        where = f"{path}:{ln}" if ln else path
        print(f"  {rule:9s} {where}")
        print(f"            {why}")

    print()
    print(f"FAIL - {len(fails)} engine-chrome leak(s).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
