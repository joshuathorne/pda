#!/usr/bin/env python3
"""Fail when an engine menu, its back button or a message box can draw over the PDA.

Run: python Addons/CUSTOM/pda/tools/audit_enginechrome.py [script dir]. Default: this mod's. Exit 1 on a leak, 0 otherwise.
"""
import os
import pathlib
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_MOD = os.path.dirname(_HERE)
PDA = os.path.join(_MOD, "pda_classes")
ZS = sys.argv[1] if len(sys.argv) > 1 else PDA

# An engine menu over the page draws it, then the back button while BackbuttonAlpha > 0
# (textentermenu.zs:315,376; menu.zs:244,276-294). PDA_Page.Drawer in GATEKEEPER zeroes both.
GATEKEEPER = "page.txt"

# Both open an engine menu over the page; use PDA_Page.OpenEntry / PDA_Page.Confirm.
BANNED = r"\b(OpenTextEnter|StartMessage)\s*\("
# Menus M_SetSpecialMenu turns into a message box (doommenu.cpp:203-290); the
# NetgameMessage ones come from menudef.txt:155-288 and this mod's MENUDEF.
PROMPT_MENUS = {"quitmenu", "endgamemenu", "startgameconfirm", "savegamemenu",
                "skillmenu", "playerclassmenu", "episodemenu", "loadgamemenu"}
# (file, menu) pairs a file may pass to a sink: none. A name the code computes is no literal and goes
# unscanned: PDA_TabNewGame.Start opens PDA_GameOptions.NewGameMenu after refusing a netgame, and SETTINGS'
# main-menu doors leave out PROMPT_MENUS (PDA_TabSettings.Skipped).
ALLOWED = set()
# Commands that open one (doommenu.cpp:379-414, 446-560, 1432-1453).
PROMPT_CMDS = {"menu_quit", "menu_endgame", "quicksave", "quickload",
               "menu_save", "menu_load", "menu_game"}
# Calls whose string arguments name a menu or run a console command.
SINKS = r"\b(SetMenu|DeferCommand|RunCommand|Run|Init)\s*\("
LITERAL = r"""(['"])((?:(?!\1)[^\\\n]|\\.)*)\1"""
# Menu.SetMenu to any other name replaces the page, so its sites are listed.
REPLACES = r"\bMenu\s*\.\s*SetMenu\s*\("
CHAIN = r"\bSuper\s*\.\s*Drawer\s*\("


def uncomment(src):
    """Strip comments, keeping line count."""
    src = re.sub(r"//[^\n]*", "", src)
    return re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"),
                  src, flags=re.S)


def files():
    """Yield (path, code without comments or string bodies, code without comments)."""
    root = pathlib.Path(ZS)

    for f in sorted(root.rglob("*")):
        if f.suffix in (".txt", ".zs") and f.is_file():
            text = uncomment(f.read_text(encoding="utf-8"))
            code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
            yield f.relative_to(root).as_posix(), code, text


def line_of(src, pos):
    return src.count("\n", 0, pos) + 1


def netgame_menus():
    """Menu names this mod's MENUDEF gives a NetgameMessage."""
    path = os.path.join(_MOD, "MENUDEF.txt")
    if not os.path.isfile(path):
        return set()

    src = uncomment(open(path, encoding="utf-8").read())
    found = set()
    for m in re.finditer(r"\b(?:ListMenu|OptionMenu)\s+\"([^\"]+)\"\s*\{", src):
        depth, i = 1, m.end()
        while depth and i < len(src):
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
        if re.search(r"\bNetgameMessage\b", src[m.end():i]):
            found.add(m.group(1).lower())
    return found


def call_args(src, start):
    """Text from `start` (just past an opening parenthesis) to its match."""
    depth, i = 1, start
    while depth and i < len(src):
        c = src[i]
        if c in "\"'":
            end = re.match(LITERAL, src[i:])
            i += end.end() if end else 1
            continue
        depth += {"(": 1, ")": -1}.get(c, 0)
        i += 1
    return src[start:i - 1]


def prompt_in(literal, menus):
    """The prompt a sink literal opens: a whole menu name, or a command at the
    head of any `;`-separated statement. None otherwise."""
    if literal.strip().lower() in menus:
        return literal.strip()
    for stmt in literal.split(";"):
        head = stmt.strip().split(" ")[0].lower()
        if head in PROMPT_CMDS:
            return head
    return None


def main():
    fails = []
    replaces = []
    scanned = 0

    page = None
    menus = PROMPT_MENUS | netgame_menus()

    for path, src, text in files():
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

        for m in re.finditer(SINKS, text):
            for lit in re.finditer(LITERAL, call_args(text, m.end())):
                hit = prompt_in(lit.group(2), menus)
                if hit and (path, hit.lower()) not in ALLOWED:
                    fails.append((path, line_of(text, m.start()), "PROMPT",
                                  hit + " opens the engine's message box "
                                  "over this page. Use PDA_Page.Confirm, and "
                                  "PDA_Page.DeferCommand for the action."))

        for m in re.finditer(REPLACES, src):
            replaces.append((path, line_of(src, m.start())))

    if ZS != PDA:
        pass    # only this mod carries the page
    elif page is None:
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

    print("audit_enginechrome - engine menus, back button and message boxes over the device")
    print("=" * 80)
    print(f"  files scanned             {scanned:4d}")
    print(f"  menus that REPLACE this one {len(replaces):2d}  "
          "(the engine's chrome is correct there)")

    for path, ln in replaces:
        print(f"      {path}:{ln}")

    if not fails:
        print()
        print("OK - no engine menu, back button or message box can draw over this page.")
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
