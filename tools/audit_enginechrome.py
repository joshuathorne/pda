#!/usr/bin/env python3
"""Fail when the engine's menu back button can draw over the PDA.

Run: python Addons/CUSTOM/pda/tools/audit_enginechrome.py. Exit 1 on a leak, 0 otherwise.
"""
import os
import pathlib
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_MOD = os.path.dirname(_HERE)
ZS = os.path.join(_MOD, "pda_classes")

# An engine menu opened over the page calls the parent Drawer (textentermenu.zs:315),
# then Super.Drawer() (textentermenu.zs:376), which paints the back button when
# BackbuttonAlpha > 0 (menu.zs:274-292); any mouse move sets BackbuttonTime (menu.zs:240).
# PDA_Page.Drawer in GATEKEEPER must zero BackbuttonTime and BackbuttonAlpha.
GATEKEEPER = "page.txt"

# Both open an engine menu over the page; use PDA_Page.OpenEntry / PDA_Page.Confirm.
BANNED = r"\b(OpenTextEnter|StartMessage)\s*\("
# Menu.SetMenu replaces the page, so its sites are listed and pass.
REPLACES = r"\bMenu\s*\.\s*SetMenu\s*\("
CHAIN = r"\bSuper\s*\.\s*Drawer\s*\("


def strip(src):
    """Strip comments and string bodies."""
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
