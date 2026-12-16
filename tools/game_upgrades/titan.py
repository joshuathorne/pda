"""Upgrade catalog for Titan (D4T - Doom 4 - Titan).

rows(archives) reads the pk3(s) with zipfile and returns one dict per
ownable upgrade:

  weapon  weapon class (D4_Shotgun ...), '' for none
  kind    'mod' | 'upgrade' | 'currency' | 'other'
  token   inventory class; the player owns the row when CountInv(token) >= tier
  tier    1, or the tier number for HandGrenade_WhichTier
  name    text the game shows for it (shop menu, unlock message, token message)
  active  inventory class present while the mod is the selected one, or ''
  src     "<name path:line> ; <class path:line>"
  cost    extra key: shop price in UpgradeToken_Score (shop rows only)
  max     extra key: MaxAmount (currency row only)

Code lives in titan_base.pk3; titan_640p.pk3 holds only hires graphics.

Sources, all parsed from the archive:
  * scripts/upgrade.acs   the shop (ACS #801 opened by "MenuButtonscript"):
    CreateMenu pages give the shown name, the owned test
    `CheckInventory("T") == 0 && CheckInventory("UpgradeToken_Score") >= cost`
    and the button event; ButtonAction maps the event to UpgradeTest(k) and
    SetWeapon(weapon), or to a direct weapon purchase
  * scripts/upgrades.acs  UpgradeTest(k): the tokens given and the price taken
  * weapon DECORATE       `A_JumpIfInventory("T", 1, "Switch_to_X")`; the
    Switch_to_X block A_GiveInventory()s the active-mode token
  * scripts/grn_upg.acs   grenade tiers (HandGrenade_WhichTier) and their text
  * decorate/upgrades.txt UpgradeToken_Score (currency); scripts/tokens.acs text
Compiled acs/*.o string tables are checked against the parsed names.

Run with no arguments to print the table and per-kind counts.
"""

import os
import re
import struct
import sys
import zipfile

MOD_DIR = r"E:/M.Doom/Mods/D4T - Doom 4 - Titan"
DEFAULT_ARCHIVES = [os.path.join(MOD_DIR, "titan_base.pk3"), os.path.join(MOD_DIR, "titan_640p.pk3")]
CURRENCY = "UpgradeToken_Score"


# ---------------------------------------------------------------- archives

class Archives:
    """Lumps from one or more pk3s; a later archive overrides an earlier one."""

    def __init__(self, archives):
        self.files = {}
        for arc in archives:
            with zipfile.ZipFile(arc) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    low = info.filename.lower()
                    # only code/text lumps are needed; skip graphics and sounds
                    if low.startswith(("sprites/", "hires/", "graphics/", "sounds/", "music/",
                                       "brightmaps/", "models/", "textures/", "flats/")):
                        continue
                    self.files[low] = (os.path.basename(arc), info.filename, z.read(info.filename))

    def raw(self, path):
        hit = self.files.get(path.lower())
        return hit[2] if hit else None

    def text(self, path):
        hit = self.files.get(path.lower())
        if not hit:
            return None
        return hit[2].decode("latin-1").replace("\r\n", "\n").replace("\r", "\n")

    def real(self, path):
        hit = self.files.get(path.lower())
        return hit[1] if hit else path

    def names(self):
        return [v[1] for v in self.files.values()]


def strip_comments(src):
    """Blank out // and /* */ comments, keep strings and every newline."""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1])
            i = j + 1
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in src[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def block_end(text, open_pos):
    """Index of the brace closing the one at open_pos (strings skipped)."""
    depth, j = 0, open_pos
    while j < len(text):
        c = text[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return j
        elif c == '"':
            k = j + 1
            while k < len(text) and text[k] != '"':
                k += 2 if text[k] == "\\" else 1
            j = k
        j += 1
    return len(text)


# ---------------------------------------------------------------- DECORATE

ACTOR_RE = re.compile(r"(?im)^[ \t]*actor[ \t]+([A-Za-z0-9_.]+)[ \t]*(?::[ \t]*([A-Za-z0-9_.]+))?")


def decorate_files(arcs):
    order, seen = [], set()

    def visit(path):
        key = path.lower()
        if key in seen or arcs.text(path) is None:
            return
        seen.add(key)
        order.append(arcs.real(path))
        for m in re.finditer(r'(?im)^[ \t]*#include[ \t]+"([^"]+)"', strip_comments(arcs.text(path))):
            visit(m.group(1))

    for r in sorted(n for n in arcs.names() if "/" not in n and n.split(".")[0].upper() == "DECORATE"):
        visit(r)
    return order


def parse_actors(arcs):
    """lower name -> dict(name, parent, file, line, body, body_line). First definition wins."""
    actors = {}
    for path in decorate_files(arcs):
        text = strip_comments(arcs.text(path))
        for m in ACTOR_RE.finditer(text):
            brace = text.find("{", m.end())
            if brace < 0 or m.group(1).lower() in actors:
                continue
            end = block_end(text, brace)
            actors[m.group(1).lower()] = dict(
                name=m.group(1), parent=m.group(2) or "", file=path, line=line_of(text, m.start()),
                body=text[brace:end + 1], body_line=line_of(text, brace))
    return actors


def is_weapon(actors, key):
    seen = set()
    while key and key not in seen:
        seen.add(key)
        a = actors.get(key)
        if not a:
            return False
        key = a["parent"].lower()
        if key == "weapon":
            return True
    return False


def state_blocks(body):
    """label lower -> text of the lines after the label up to the next label."""
    blocks, cur, buf = {}, None, []
    for line in body.split("\n"):
        m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_.]*)\s*:\s*(.*)$", line)
        if m and not re.match(r"\s*\w+\s*::", line):
            if cur:
                blocks.setdefault(cur, "\n".join(buf))
            cur, buf = m.group(1).lower(), [m.group(2)]
        elif cur:
            buf.append(line)
    if cur:
        blocks.setdefault(cur, "\n".join(buf))
    return blocks


JUMP_RE = re.compile(r'A_JumpIfInventory\s*\(\s*"([^"]+)"\s*,\s*\d+\s*,\s*"([^"]+)"', re.I)


def active_tokens(weapon, switch_token):
    """owned token lower -> active token.

    The weapon jumps to its switch block on `switch_token`; inside that block
    `A_JumpIfInventory("Owned", 1, "Switch_to_X")` leads to a block that
    A_GiveInventory()s the active-mode token.
    """
    blocks = state_blocks(weapon["body"])
    switch_labels = {m.group(2).lower() for m in JUMP_RE.finditer(weapon["body"])
                     if m.group(1).lower() == switch_token.lower()}
    out = {}
    for lab in switch_labels:
        for m in JUMP_RE.finditer(blocks.get(lab, "")):
            blk = blocks.get(m.group(2).lower())
            if blk is None:
                continue
            gives = re.findall(r'A_GiveInventory\s*\(\s*"([^"]+)"', blk, re.I)
            if gives:
                out.setdefault(m.group(1).lower(), gives[0])
    return out


def switch_token(arcs):
    """Token the +modswitch script gives (D4_Modswitch), read from its ACS source."""
    for n in arcs.names():
        if n.lower().startswith("scripts/") and n.lower().endswith(".acs"):
            text = strip_comments(arcs.text(n))
            body, _ = function_body(text, r'script\s+"Switch_mods_on_certain_weapons"')
            if body:
                g = re.findall(r'GiveInventory\s*\(\s*"([^"]+)"', body, re.I)
                if g:
                    return g[0], n
    return "D4_Modswitch", ""


# ---------------------------------------------------------------- ACS

def acs_strings(blob):
    """STRL string table of a compiled ACS object (empty when absent)."""
    if not blob or blob[:4] != b"ACS\0":
        return []
    diro = struct.unpack_from("<I", blob, 4)[0]
    if blob[diro - 4:diro] in (b"ACSE", b"ACSe"):
        p, end = struct.unpack_from("<I", blob, diro - 8)[0], diro - 8
    else:
        p, end = diro, len(blob)
    while p + 8 <= end:
        cid, size = blob[p:p + 4], struct.unpack_from("<I", blob, p + 4)[0]
        if cid == b"STRL":
            s = blob[p + 8:p + 8 + size]
            count = struct.unpack_from("<I", s, 4)[0]
            offs = struct.unpack_from("<%dI" % count, s, 12)
            return [s[o:s.index(b"\0", o)].decode("latin-1") for o in offs]
        p += 8 + size
    return []


def acs_array(text, name):
    """String literals of `str name[..] = { ... };` as (value, line)."""
    clean = strip_comments(text)
    m = re.search(r"\bstr\s+%s\s*(\[[^\]]*\]\s*)+=\s*\{" % re.escape(name), clean, re.I)
    if not m:
        return []
    end = block_end(clean, m.end() - 1)
    return [(s.group(1), line_of(clean, m.end() + s.start()))
            for s in re.finditer(r'"((?:[^"\\]|\\.)*)"', clean[m.end():end])]


def function_body(text, header_re):
    m = re.search(header_re, text, re.I)
    if not m:
        return None, 0
    brace = text.find("{", m.end())
    return text[brace:block_end(text, brace) + 1], brace


def case_segments(body, base_text, base_pos):
    """[(case number, segment text, absolute offset)] of a switch body."""
    marks = list(re.finditer(r"(?i)\bcase\s+(\d+)\s*:", body))
    out = []
    for i, m in enumerate(marks):
        stop = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        out.append((int(m.group(1)), body[m.end():stop], base_pos + m.end()))
    return out


HUDMSG_RE = re.compile(r'HudMessage\s*\(\s*s\s*:\s*"((?:[^"\\]|\\.)*)"\s*;\s*[A-Z_|\s]+,\s*(\d+)\s*,'
                       r'\s*\w+\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)', re.I)
BUTTON_RE = re.compile(r'CreateButton\s*\(\s*"([^"]*)"\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,'
                       r'\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)', re.I)


def guard(head):
    """Condition of the `if (...) {` that directly precedes the end of head, else ''."""
    ifs = list(re.finditer(r"\bif\s*\(", head, re.I))
    if not ifs:
        return ""
    start = ifs[-1].end() - 1
    depth, j = 0, start
    while j < len(head):
        depth += {"(": 1, ")": -1}.get(head[j], 0)
        if depth == 0:
            break
        j += 1
    if head[j + 1:].strip() not in ("", "{"):
        return ""
    return head[start + 1:j]


def menu_pages(text):
    """page -> dict(texts=[(font, text, id, x, y, line)], buttons=[(x, y, event, cond, line)])."""
    clean = strip_comments(text)
    body, pos = function_body(clean, r"Function\s+Void\s+CreateMenu\s*\(")
    pages = {}
    for num, seg, off in case_segments(body, clean, pos):
        texts, buttons, font = [], [], ""
        events = sorted(
            [(m.start(), "font", m) for m in re.finditer(r'SetFont\s*\(\s*"([^"]+)"', seg, re.I)] +
            [(m.start(), "msg", m) for m in HUDMSG_RE.finditer(seg)] +
            [(m.start(), "btn", m) for m in BUTTON_RE.finditer(seg)], key=lambda e: e[0])
        for at, kind, m in events:
            if kind == "font":
                font = m.group(1).upper()
            elif kind == "msg":
                texts.append((font, m.group(1), int(m.group(2)), float(m.group(3)), float(m.group(4)),
                              line_of(clean, off + at)))
            else:
                buttons.append((int(m.group(3)), int(m.group(4)), int(m.group(7)),
                                guard(seg[:at]), line_of(clean, off + at)))
        pages[num] = dict(texts=texts, buttons=buttons)
    return pages


def button_actions(text):
    """event -> dict(gives, cost, upgrade_test, setweapon, page)."""
    clean = strip_comments(text)
    body, pos = function_body(clean, r"Function\s+Void\s+ButtonAction\s*\(")
    out = {}
    for num, seg, off in case_segments(body, clean, pos):
        cost = re.search(r'TakeInventory\s*\(\s*"%s"\s*,\s*(\d+)' % CURRENCY, seg, re.I)
        upg = re.search(r'ACS_NamedExecute\w*\s*\(\s*"UpgradeTest"\s*,\s*\d+\s*,\s*(\d+)', seg, re.I)
        sw = re.search(r'SetWeapon\s*\(\s*"([^"]+)"', seg, re.I)
        page = re.search(r"MenuPage\s*\[[^\]]*\]\s*=\s*(\d+)", seg)
        out[num] = dict(
            gives=re.findall(r'GiveInventory\s*\(\s*"([^"]+)"', seg, re.I),
            cost=int(cost.group(1)) if cost else None,
            upgrade_test=int(upg.group(1)) if upg else None,
            setweapon=sw.group(1) if sw else "",
            page=int(page.group(1)) if page else None,
            line=line_of(clean, off))
    return out


def upgrade_tests(text):
    """k -> dict(gives, cost) from `if (upgrade == k) { ... }` in script "UpgradeTest"."""
    clean = strip_comments(text)
    body, pos = function_body(clean, r'SCRIPT\s+"UpgradeTest"')
    out = {}
    for m in re.finditer(r"if\s*\(\s*upgrade\s*==\s*(\d+)\s*\)\s*\{", body, re.I):
        seg = body[m.end():block_end(body, m.end() - 1)]
        cost = re.search(r'TakeInventory\s*\(\s*"%s"\s*,\s*(\d+)' % CURRENCY, seg, re.I)
        out[int(m.group(1))] = dict(gives=re.findall(r'GiveInventory\s*\(\s*"([^"]+)"', seg, re.I),
                                    cost=int(cost.group(1)) if cost else None,
                                    line=line_of(clean, pos + m.start()))
    return out


# ---------------------------------------------------------------- rows

def find(arcs, path):
    return next((n for n in arcs.names() if n.lower() == path.lower()), None)


def rows(archives=None, warnings=None):
    archives = archives or DEFAULT_ARCHIVES
    arcs = Archives(archives)
    actors = parse_actors(arcs)
    warns = warnings if warnings is not None else []
    warn = warns.append

    def cls(name):
        return actors.get(name.lower())

    def class_src(name):
        a = cls(name)
        return "%s:%d" % (a["file"], a["line"]) if a else "(no DECORATE class %s)" % name

    def canon(name):
        a = cls(name)
        return a["name"] if a else name

    out = []
    up_path = find(arcs, "scripts/upgrade.acs")
    ut_path = find(arcs, "scripts/upgrades.acs")
    up_text = arcs.text(up_path)
    pages = menu_pages(up_text)
    actions = button_actions(up_text)
    tests = upgrade_tests(arcs.text(ut_path))
    compiled = set(acs_strings(arcs.raw("acs/upgrade.o")))
    swtok, _ = switch_token(arcs)

    # --- shop: weapon upgrades / mods
    for pnum, page in sorted(pages.items()):
        title = next((t[1] for t in page["texts"] if t[2] == 217), "")
        for bx, by, event, cond, bline in page["buttons"]:
            act = actions.get(event)
            if not act:
                continue
            owned = re.search(r'CheckInventory\s*\(\s*"([^"]+)"\s*\)\s*==\s*0', cond, re.I)
            price = re.search(r'CheckInventory\s*\(\s*"%s"\s*\)\s*>=\s*(\d+)' % CURRENCY, cond, re.I)
            if act["upgrade_test"] is not None:
                test = tests.get(act["upgrade_test"], {})
                token = owned.group(1) if owned else ""
                if not token:
                    warn("page %d event %d: no owned test" % (pnum, event))
                    continue
                if token.lower() not in [g.lower() for g in test.get("gives", [])]:
                    warn("%s: menu tests it but UpgradeTest(%s) gives %s"
                         % (token, act["upgrade_test"], test.get("gives")))
                cost = int(price.group(1)) if price else None
                if test.get("cost") is not None and cost is not None and test["cost"] != cost:
                    warn("%s: menu price %d, UpgradeTest takes %d" % (token, cost, test["cost"]))
                names = [t for t in page["texts"]
                         if t[0] == "DBFPLAIN" and t[2] != 217 and not t[1].strip().isdigit()]
                hit = [t for t in names if abs(t[3] - (bx + 64)) < 1] or \
                      sorted(names, key=lambda t: abs(t[3] - (bx + 64)))[:1]
                name, nline = (hit[0][1], hit[0][5]) if hit else (token, bline)
                weapon = canon(act["setweapon"])
                w = cls(weapon)
                active = ""
                if w:
                    active = canon(active_tokens(w, swtok).get(token.lower(), ""))
                if not active and w is None:
                    warn("%s: SetWeapon %r is no DECORATE weapon" % (token, act["setweapon"]))
                if compiled and name not in compiled:
                    warn("%s: name %r missing from compiled acs/upgrade.o" % (token, name))
                out.append(dict(weapon=weapon, kind="mod" if active else "upgrade",
                                token=canon(token), tier=1, name=name, active=active,
                                src="%s:%d ; %s" % (up_path, nline, class_src(token)),
                                cost=cost if cost is not None else test.get("cost")))

    # --- shop: weapon purchases (confirmation pages)
    for event, act in sorted(actions.items()):
        bought = [g for g in act["gives"] if cls(g) and is_weapon(actors, g.lower())]
        if not bought or act["cost"] is None:
            continue
        weapon = canon(bought[0])
        name, nline = weapon, act["line"]
        for pnum, page in pages.items():
            if any(b[2] == event for b in page["buttons"]):
                names = [t for t in page["texts"] if t[0] == "DBFPLAIN"
                         and not t[1].strip().isdigit() and not t[1].rstrip().endswith(":")]
                if names:
                    name, nline = names[0][1], names[0][5]
        if compiled and name not in compiled:
            warn("%s: name %r missing from compiled acs/upgrade.o" % (weapon, name))
        out.append(dict(weapon=weapon, kind="other", token=weapon, tier=1, name=name, active="",
                        src="%s:%d ; %s" % (up_path, nline, class_src(weapon)), cost=act["cost"]))

    # --- grenade tiers
    g_path = find(arcs, "scripts/grn_upg.acs")
    if g_path:
        g_text = strip_comments(arcs.text(g_path))
        arr_name = re.search(r"HudMessage\s*\(\s*s\s*:\s*(\w+)\s*\[", g_text)
        texts = acs_array(arcs.text(g_path), arr_name.group(1) if arr_name else "GrenadeTextArray")
        body, pos = function_body(g_text, r'SCRIPT\s+"GrenadeUpg"')
        tier = 0
        for m in re.finditer(r"if\s*\(\s*upgrade\s*==\s*(\d+)\s*\)\s*\{", body or "", re.I):
            seg = body[m.end():block_end(body, m.end() - 1)]
            tok = re.search(r'GiveInventory\s*\(\s*"(HandGrenade_WhichTier)"\s*,\s*(\d+)', seg, re.I)
            msg = re.search(r'"GrenadeUpgradeMsg"\s*,\s*\d+\s*,\s*(\d+)', seg)
            if not tok:
                continue
            tier += int(tok.group(2))
            idx = int(msg.group(1)) if msg else -1
            name, nline = texts[idx] if 0 <= idx < len(texts) else ("grenade tier %d" % tier, 0)
            out.append(dict(weapon="", kind="other", token=canon(tok.group(1)), tier=tier, name=name,
                            active="", src="%s:%d ; %s" % (g_path, nline, class_src(tok.group(1)))))
        maxamt = re.search(r"MaxAmount\s+(\d+)", (cls("HandGrenade_WhichTier") or {}).get("body", ""))
        if maxamt and int(maxamt.group(1)) != tier:
            warn("HandGrenade_WhichTier MaxAmount %s, tiers found %d" % (maxamt.group(1), tier))

    # --- currency
    c = cls(CURRENCY)
    t_path = find(arcs, "scripts/tokens.acs")
    cname, cline = CURRENCY, 0
    if t_path:
        t_text = arcs.text(t_path)
        m = re.search(r'"(Upgrade Token)s? Gained', t_text)
        if m:
            cname, cline = m.group(1), line_of(t_text, m.start())
    maxamt = re.search(r"MaxAmount\s+(\d+)", c["body"]) if c else None
    out.append(dict(weapon="", kind="currency", token=canon(CURRENCY), tier=1, name=cname, active="",
                    src="%s:%d ; %s" % (t_path, cline, class_src(CURRENCY)),
                    max=int(maxamt.group(1)) if maxamt else None))
    return out


# ---------------------------------------------------------------- CLI

def print_table(rs, warns):
    cols = ["weapon", "kind", "token", "tier", "active", "cost", "name", "src"]
    w = {c: max(len(c), *(len(str(r.get(c, "") if r.get(c) is not None else "")) for r in rs))
         for c in cols[:-1]}

    def cell(r, c):
        v = r.get(c, "")
        return "" if v is None else str(v)

    print("  ".join(c.ljust(w[c]) if c in w else c for c in cols))
    for r in rs:
        print("  ".join(cell(r, c).ljust(w[c]) if c in w else cell(r, c) for c in cols))
    print()
    counts = {}
    for r in rs:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    print("rows:", len(rs), " ".join("%s=%d" % kv for kv in sorted(counts.items())))
    for x in warns:
        print("note:", x)


if __name__ == "__main__":
    ws = []
    print_table(rows(sys.argv[1:] or None, ws), ws)
