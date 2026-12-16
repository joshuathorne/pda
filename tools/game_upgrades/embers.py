"""Embers of Armageddon 2025: the upgrade catalog, read from the mod's own archives.

rows(archives) -> list of dicts, one per ownable upgrade item (one per tier for counted items):

  weapon  weapon class the item belongs to ('' for non-weapon items)
  kind    'mod' | 'upgrade' | 'mastery' | 'rune' | 'suit' | 'currency' | 'other'
  token   inventory class; the player owns the row when CountInv(token) >= tier
  tier    1 for single items; 1..MaxAmount for counted items (one row per tier)
  name    the label the game's upgrade menus show for the item
  active  inventory class present while this mod/rune is the selected/equipped one, else ''
  src     '<path>:<line> of the name; <path>:<line> of the class'

Extra keys: group (mod, suit category or menu heading the item sits under), weapon_name
(the menu's label for the weapon), step (position in a purchase chain: suit tier, rune I/II),
requires (token the menu demands first), counter + goal (challenge counter class and its
MaxAmount), challenge (mastery challenge token), max (token MaxAmount), currency (class the
purchase spends), cost (price expression the menu computes, with its source line).

Rows come out per kind: currency, mod, upgrade, mastery, suit, rune, other.  'other' holds the
Praetor category unlocks and the Argent Cell routing counters (one row per level).

The catalog is walked from the game's own upgrade hub (ListMenu "UpgradeMenu" in MENUDEF)
through EOA's custom menu item classes; class facts come from the ZScript the archives load
(root ZSCRIPT lumps and their #include chains only).  Run with -I.
"""
import ast
import os
import re
import sys
import zipfile

MOD_DIR = "E:/M.Doom/Mods/D4E - Doom 4 - Embers of Armageddon Eternal/"
DEFAULT_ARCHIVES = [MOD_DIR + n for n in (
    "EOA Assets.pk3",
    "EOA Code.pk3",
    "ACES.pk3",
    "nashgoreFix.pk3",
    "STR_EOA_D4_Monsters_v1_6_eoa_1.9_fix.pk3",
)]

HUB_MENU = "UpgradeMenu"

# Engine classes the mod's classes derive from (gzdoom.pk3 is not among the archives).
ENGINE_PARENTS = {
    "doomweapon": "weapon", "weapon": "stateprovider", "stateprovider": "inventory",
    "custominventory": "stateprovider", "powerupgiver": "inventory", "powerup": "inventory",
    "ammo": "inventory", "armor": "inventory", "basicarmor": "armor", "health": "inventory",
    "inventory": "actor", "playerpawn": "actor", "actor": "thinker", "thinker": "object",
}


# ---------------------------------------------------------------- archives

class VFS:
    """Archives in load order; a later archive's file of the same path wins."""

    def __init__(self, archives):
        self.files = {}        # lower path -> (zip, entry, path)
        self.archives = []     # [(zip, [(path, entry)])] in load order
        for a in archives:
            z = zipfile.ZipFile(a)
            names = [n for n in z.namelist() if not n.endswith("/")]
            prefix = ""
            tops = {n.split("/")[0] for n in names}
            if len(tops) == 1 and names and all("/" in n for n in names):
                prefix = names[0].split("/")[0] + "/"   # single root folder is stripped
            entries = []
            for n in names:
                p = n[len(prefix):]
                entries.append((p, n))
                self.files[p.lower()] = (z, n, p)
            self.archives.append((z, entries))
        self._cache = {}

    @staticmethod
    def _decode(data):
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                pass
        return data.decode("latin-1", "replace")

    def read(self, path):
        hit = self.files.get(path.lower().lstrip("/"))
        if not hit:
            return None, None
        z, entry, p = hit
        key = (id(z), entry)
        if key not in self._cache:
            self._cache[key] = self._decode(z.read(entry))
        return self._cache[key], p

    def root_lumps(self, lump):
        """Every root-level file named <lump>[.ext] in every archive, in load order."""
        out = []
        for z, entries in self.archives:
            for p, entry in entries:
                if "/" not in p and p.split(".")[0].lower() == lump.lower():
                    out.append((self._decode(z.read(entry)), p))
        return out


# ---------------------------------------------------------------- text helpers

def strip_comments(text, single_quote_strings=True):
    """Return (code, skel): comments blanked in both; string contents also blanked in skel.
    Offsets and newlines are preserved, so positions map back to source lines."""
    code, skel = [], []
    i, n = 0, len(text)
    quotes = "\"'" if single_quote_strings else "\""
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            j = n if j < 0 else j
            code.append(" " * (j - i)); skel.append(" " * (j - i)); i = j
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank = re.sub(r"[^\n]", " ", text[i:j])
            code.append(blank); skel.append(blank); i = j
        elif c in quotes:
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            code.append(text[i:j])
            skel.append(c + re.sub(r"[^\n]", " ", text[i + 1:j - 1]) + text[j - 1:j])
            i = j
        else:
            code.append(c); skel.append(c); i += 1
    return "".join(code), "".join(skel)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def match_brace(skel, open_pos):
    depth = 0
    for k in range(open_pos, len(skel)):
        if skel[k] == "{":
            depth += 1
        elif skel[k] == "}":
            depth -= 1
            if depth == 0:
                return k
    return len(skel) - 1


def unquote(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def safe_int(expr, names):
    """Evaluate a ZScript integer constant expression (literals, names, + - * << >> | & ~)."""
    expr = expr.strip()
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return None

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.Name):
            return names[node.id.lower()]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.Invert, ast.UAdd)):
            v = ev(node.operand)
            return -v if isinstance(node.op, ast.USub) else (~v if isinstance(node.op, ast.Invert) else v)
        if isinstance(node, ast.BinOp):
            a, b = ev(node.left), ev(node.right)
            ops = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b,
                   ast.LShift: lambda: a << b, ast.RShift: lambda: a >> b,
                   ast.BitOr: lambda: a | b, ast.BitAnd: lambda: a & b, ast.BitXor: lambda: a ^ b}
            return ops[type(node.op)]()
        raise ValueError(expr)

    try:
        return ev(tree)
    except (KeyError, ValueError, TypeError):
        return None


# ---------------------------------------------------------------- ZScript

class ZClass:
    def __init__(self, name, parent, path, line):
        self.name, self.parent, self.path, self.line = name, parent, path, line
        self.props = {}        # lower property name -> (value, path, line)

    def prop(self, key):
        hit = self.props.get(key.lower())
        return hit[0] if hit else None


class ZScript:
    CLASS_RE = re.compile(r"(?im)^[ \t]*class[ \t]+(\w+)(?:[ \t]*:[ \t]*(\w+))?[^{;\n]*")
    ENUM_RE = re.compile(r"(?is)\benum\s+\w+\s*\{")
    CONST_RE = re.compile(r"(?im)^\s*const\s+(\w+)\s*=\s*([^;]+);")
    INCLUDE_RE = re.compile(r'(?im)^\s*#include\s+"([^"]+)"')

    def __init__(self, vfs):
        self.vfs = vfs
        self.classes = {}      # lower name -> ZClass
        self.consts = {}       # lower name -> int
        self.files = []        # [(path, code)] in compile order
        seen = set()
        for text, path in vfs.root_lumps("zscript"):
            self._parse(text, path, seen)

    def _parse(self, text, path, seen):
        code, skel = strip_comments(text)
        self.files.append((path, code))
        for m in self.INCLUDE_RE.finditer(code):
            inc = m.group(1).replace("\\", "/")
            if inc.lower() in seen:
                continue
            seen.add(inc.lower())
            itext, ipath = self.vfs.read(inc)
            if itext is not None:
                self._parse(itext, ipath, seen)
        for m in self.ENUM_RE.finditer(skel):
            close = match_brace(skel, m.end() - 1)
            value = -1
            for entry in code[m.end():close].split(","):
                entry = entry.strip()
                if not entry:
                    continue
                name, _, expr = entry.partition("=")
                v = safe_int(expr, self.consts) if expr.strip() else value + 1
                if v is not None:
                    value = v
                    self.consts[name.strip().lower()] = v
        for m in self.CONST_RE.finditer(skel):
            v = safe_int(code[m.start(2):m.end(2)], self.consts)
            if v is not None:
                self.consts[m.group(1).lower()] = v
        for m in self.CLASS_RE.finditer(skel):
            before = skel[max(0, m.start() - 16):m.start()]
            if re.search(r"(?i)extend\s*$", before):
                continue
            brace = skel.find("{", m.end())
            if brace < 0:
                continue
            close = match_brace(skel, brace)
            zc = ZClass(m.group(1), (m.group(2) or "").lower(), path, line_of(skel, m.start()))
            self._defaults(zc, code, skel, brace, close)
            self.classes[zc.name.lower()] = zc

    @staticmethod
    def _defaults(zc, code, skel, start, end):
        d = re.compile(r"(?i)\bdefault\s*\{").search(skel, start, end)
        if not d:
            return
        dclose = match_brace(skel, d.end() - 1)
        pos = d.end()
        for raw in code[d.end():dclose].split("\n"):
            for seg in raw.split(";"):
                s = seg.strip()
                if s and s[0] not in "+-":
                    m = re.match(r"([A-Za-z_][\w.]*)\s+(.+)$", s)
                    if m:
                        zc.props[m.group(1).lower()] = (unquote(m.group(2)), zc.path,
                                                        line_of(code, pos))
            pos += len(raw) + 1

    def get(self, name):
        return self.classes.get((name or "").lower())

    def is_a(self, name, base):
        base = base.lower()
        cur, hops = (name or "").lower(), 0
        while cur and hops < 64:
            if cur == base:
                return True
            zc = self.classes.get(cur)
            cur = zc.parent if zc else ENGINE_PARENTS.get(cur, "")
            hops += 1
        return False

    def inherited(self, name, key):
        """Default property value, looked up through the parent chain."""
        cur, hops = (name or "").lower(), 0
        while cur and hops < 64:
            zc = self.classes.get(cur)
            if not zc:
                return None
            v = zc.prop(key)
            if v is not None:
                return v
            cur, hops = zc.parent, hops + 1
        return None

    def max_amount(self, name):
        v = self.inherited(name, "inventory.maxamount")
        return safe_int(v, self.consts) if v is not None else 1

    def where(self, name):
        zc = self.get(name)
        return f"{zc.path}:{zc.line}" if zc else "?"

    def find_line(self, *needles):
        for path, code in self.files:
            for k, ln in enumerate(code.split("\n"), 1):
                if all(n in ln for n in needles):
                    return path, k, ln.strip()
        return None, None, None


# ---------------------------------------------------------------- MENUDEF and LANGUAGE

class MenuItem:
    def __init__(self, kind, args, path, line):
        self.kind, self.args, self.path, self.line = kind, args, path, line

    def arg(self, i, default=None):
        return self.args[i] if i < len(self.args) else default

    def where(self):
        return f"{self.path}:{self.line}"


class Menus:
    TOKEN_RE = re.compile(r'"(?:\\.|[^"\\\n])*"|-?0x[0-9A-Fa-f]+|-?\d+(?:\.\d*)?|-?\.\d+|[A-Za-z_][\w.]*|\S')

    def __init__(self, vfs):
        self.menus = {}        # lower name -> dict(name, kind, title, items)
        for text, path in vfs.root_lumps("menudef"):
            self._parse(text, path)
        self.strings = {}
        for text, path in vfs.root_lumps("language"):
            self._language(text)

    def _tokens(self, text):
        code, _ = strip_comments(text, single_quote_strings=False)
        for m in self.TOKEN_RE.finditer(code):
            yield m.group(0), line_of(code, m.start())

    def _parse(self, text, path):
        toks = list(self._tokens(text))
        i = 0
        while i < len(toks):
            t, ln = toks[i]
            low = t.lower()
            if low in ("optionmenu", "listmenu", "addoptionmenu", "addlistmenu", "imagescroller"):
                name = unquote(toks[i + 1][0])
                j = i + 2
                while j < len(toks) and toks[j][0] != "{":
                    j += 1
                items, j = self._block(toks, j + 1, path)
                key = name.lower()
                if low.startswith("add") and key in self.menus:
                    self.menus[key]["items"].extend(items)
                else:
                    title = next((unquote(it.arg(0, "")) for it in items if it.kind == "title"), "")
                    self.menus[key] = {"name": name, "kind": low, "title": title, "items": items,
                                       "where": f"{path}:{ln}"}
                i = j
            elif t == "{":
                _, i = self._block(toks, i + 1, path)
            else:
                i += 1

    def _block(self, toks, i, path):
        items = []
        while i < len(toks):
            t, ln = toks[i]
            if t == "}":
                return items, i + 1
            if t == "{":
                inner, i = self._block(toks, i + 1, path)
                items.extend(inner)
                continue
            if re.match(r"[A-Za-z_]", t):
                if i + 1 < len(toks) and toks[i + 1][0] == "(":
                    j = i + 1
                    while j < len(toks) and toks[j][0] != ")":
                        j += 1
                    i = j + 1
                    continue
                args, j = [], i + 1
                if j < len(toks) and toks[j][1] == ln and toks[j][0] not in "{}":
                    args.append(toks[j][0]); j += 1
                    while j + 1 < len(toks) and toks[j][0] == ",":
                        args.append(toks[j + 1][0]); j += 2
                items.append(MenuItem(t.lower(), [self._value(a) for a in args], path, ln))
                i = j
                continue
            i += 1
        return items, i

    @staticmethod
    def _value(tok):
        if tok.startswith('"'):
            return bytes(tok[1:-1], "latin-1", "replace").decode("unicode_escape", "replace") \
                if "\\" in tok else tok[1:-1]
        try:
            return int(tok, 0)
        except ValueError:
            return tok

    def _language(self, text):
        code, _ = strip_comments(text)
        for m in re.finditer(r'(?m)^\s*(\w+)\s*=\s*((?:"(?:\\.|[^"\\])*"\s*)+);', code):
            self.strings.setdefault(m.group(1).lower(),
                                    "".join(re.findall(r'"((?:\\.|[^"\\])*)"', m.group(2))))

    def label(self, s):
        if isinstance(s, str) and s.startswith("$"):
            return self.strings.get(s[1:].lower(), s)
        return s

    def get(self, name):
        return self.menus.get(str(name).lower())


# ---------------------------------------------------------------- the walk

def _flag(v):
    return isinstance(v, int) and v != 0


class Catalog:
    def __init__(self, archives):
        self.vfs = VFS(archives)
        self.z = ZScript(self.vfs)
        self.m = Menus(self.vfs)
        self.rows = []
        self.seen = set()
        self.currencies = {}   # class -> (label, where)
        self.readouts = []     # (class, label, where, group) from EOA_StaticText
        self.walked = set()

    # rows -------------------------------------------------------------
    def add(self, kind, token, name, name_src, weapon="", active="", tier=1, **extra):
        key = (kind, token.lower(), tier)
        if key in self.seen:
            return
        self.seen.add(key)
        row = {"weapon": weapon, "kind": kind, "token": token, "tier": tier, "name": name,
               "active": active, "src": f"{name_src}; {self.z.where(token)}"}
        row.update({"group": "", "weapon_name": "", "step": 0, "requires": "", "counter": "",
                    "goal": 0, "challenge": "", "max": self.z.max_amount(token),
                    "currency": "", "cost": ""})
        row.update(extra)
        self.rows.append(row)

    def cost_expr(self, cvar):
        if not isinstance(cvar, str) or cvar.lower() in ("nullcvar", "none", ""):
            return ""
        path, ln, text = self.z.find_line(f"{cvar}.SetInt(")
        if not text:
            return cvar
        m = re.search(r"SetInt\((.*)\);", text)
        return f"{cvar} = {m.group(1) if m else text}  [{path}:{ln}]"

    def purchase_in(self, menu_name, item_class):
        """The EOA_PurchaseMenu inside menu_name that grants item_class."""
        menu = self.m.get(menu_name)
        for it in (menu or {}).get("items", []):
            if it.kind == "eoa_purchasemenu" and str(it.arg(1, "")).lower() == item_class.lower():
                return it
        return None

    def note_currency(self, purchase, menu_name):
        """A purchase that takes a priced amount of CostItem makes CostItem a currency.
        EOA_PurchaseMenu.Init args: label, PurchaseItem, CostItem, command, minAmount(cvar),
        param, centered, CheckLessThan, Costless, ..."""
        cost_item, cvar = purchase.arg(2, "None"), purchase.arg(4, "")
        if str(cost_item).lower() == "none" or str(cvar).lower() in ("nullcvar", "0", "") \
                or _flag(purchase.arg(8, 0)):
            return
        if self.currencies.get(cost_item):
            return
        for it in self.m.get(menu_name)["items"]:
            if it.kind == "eoa_statictext" and str(it.arg(1, "")).lower() == cost_item.lower() \
                    and not _flag(it.arg(2, 0)):
                self.currencies[cost_item] = (self._fmt_label(it.arg(0, "")), it.where())
                return
        self.currencies.setdefault(cost_item, None)

    def _fmt_label(self, fmt):
        return re.sub(r"\s*:?\s*%d\s*$", "", str(self.m.label(fmt))).strip()

    # walk -------------------------------------------------------------
    def run(self):
        hub = self.m.get(HUB_MENU)
        if not hub:
            raise SystemExit(f"menu {HUB_MENU!r} not found")
        for it in hub["items"]:
            if it.kind in ("patchitem", "textitem") and len(it.args) >= 3:
                target = self.m.get(it.arg(2))
                branch = target["title"] if target else str(it.arg(2))
                self.walk(it.arg(2), {"branch": branch, "weapon": "", "weapon_name": "",
                                      "group": ""})
        return self.rows

    def walk(self, menu_name, ctx):
        menu = self.m.get(menu_name)
        if not menu or (menu_name.lower(), ctx["weapon"]) in self.walked:
            return
        self.walked.add((menu_name.lower(), ctx["weapon"]))
        title = self.m.label(menu["title"])
        heading = ""
        items = menu["items"]
        step = 0
        for idx, it in enumerate(items):
            k = it.kind
            if k == "statictext":
                text = str(self.m.label(it.arg(0, ""))).strip()
                h = re.match(r"^=+\s*(.*?)\s*=+$", text)
                if h:
                    heading = h.group(1)
            elif k == "eoa_submenu":
                label, inv, cmd = self.m.label(it.arg(0)), it.arg(1), it.arg(2)
                less = _flag(it.arg(6, 0))
                if self.z.is_a(inv, "Weapon"):
                    sub = self.m.get(cmd)
                    sub_title = self.m.label(sub["title"]) if sub else ""
                    group = sub_title.split(" - ", 1)[1] if " - " in sub_title else ""
                    self.walk(cmd, dict(ctx, weapon=inv, weapon_name=label, group=group))
                elif less:
                    buy = self.purchase_in(cmd, inv)
                    if buy:
                        self.note_currency(buy, cmd)
                    kind = "upgrade" if ctx["weapon"] else "other"
                    self.add(kind, inv, label, it.where(), weapon=ctx["weapon"],
                             group=ctx["group"], weapon_name=ctx["weapon_name"],
                             currency=buy.arg(2) if buy else "",
                             cost=self.cost_expr(buy.arg(4)) if buy else "")
                else:
                    sub = self.m.get(cmd)
                    active = ""
                    for sit in (sub or {}).get("items", []):
                        if sit.kind == "eoa_purchasemenu" and sit.arg(1, None) == "" \
                                and self.z.get(sit.arg(2)):
                            active = sit.arg(2)        # the menu's "Unequip Mod" takes this
                    if ctx["weapon"]:
                        self.add("mod", inv, label, it.where(), weapon=ctx["weapon"],
                                 active=active, group=label, weapon_name=ctx["weapon_name"])
                    else:
                        self.add("other", inv, label, it.where(), group=ctx["branch"])
                    self.walk(cmd, dict(ctx, group=label))
            elif k == "eoa_praetorsubmenu":
                label, prereq, inv, cmd = self.m.label(it.arg(0)), it.arg(1), it.arg(2), it.arg(3)
                step += 1
                buy = self.purchase_in(cmd, inv)
                if buy:
                    self.note_currency(buy, cmd)
                self.add("suit", inv, label, it.where(), group=ctx["group"], step=step,
                         requires=prereq, currency=buy.arg(2) if buy else "",
                         cost=self.cost_expr(buy.arg(4)) if buy else "")
            elif k == "eoa_masterytext":
                token = it.arg(0)
                mc = next((c for c in self.z.classes.values()
                           if str(c.prop("eoa_masterychallengetoken.masteryitem") or "").lower()
                           == token.lower()), None)
                name, src = None, None
                for later in items[idx + 1:]:
                    if later.kind == "statictext" and " - " in str(later.arg(0, "")):
                        name, src = str(later.arg(0)).split(" - ", 1)[0].strip(), later.where()
                        break
                if not name and mc and mc.prop("tag"):
                    name, src = mc.prop("tag"), f"{mc.path}:{mc.props['tag'][2]}"
                counter = mc.prop("eoa_masterychallengetoken.challengecounter") if mc else ""
                if counter and counter.lower() == token.lower():
                    counter = ""
                self.add("mastery", token, name or token, src or it.where(),
                         weapon=ctx["weapon"], group=ctx["group"],
                         weapon_name=ctx["weapon_name"], challenge=mc.name if mc else "",
                         counter=counter or "", goal=self.z.max_amount(counter) if counter else 0)
            elif k == "eoa_statictext":
                inv = it.arg(1, "")
                if _flag(it.arg(2, 0)) or not self.z.is_a(inv, "Inventory"):
                    continue                            # a cvar readout (prices)
                # an inventory readout: a currency or a counted upgrade, decided in finish()
                self.readouts.append((inv, self._fmt_label(it.arg(0, "")), it.where(),
                                      heading or title))
            elif k == "eoa_runemenu":
                self.walk(it.arg(1), dict(ctx, group=ctx["branch"]))
            elif k == "eoa_runeselectionmenu":
                self.rune(it, ctx)
            elif k == "submenu":
                self.walk(it.arg(1), ctx)

    def rune(self, it, ctx):
        label, value = self.m.label(it.arg(0)), it.arg(1)
        if not isinstance(value, int) or value == 0:
            return                                      # "Clear Rune"
        selected = next((c for c in self.z.classes.values()
                         if safe_int(str(c.prop("eoa_runeselectedtoken.runeconst") or "x"),
                                     self.z.consts) == value), None)
        if not selected:
            return
        rune = selected.prop("eoa_runeselectedtoken.runeitem")
        self.add("rune", rune, label, it.where(), active=selected.name, group=ctx["branch"],
                 step=1)
        upgraded = self.z.inherited(rune, "eoa_runetoken.runeitemii")
        if upgraded and self.z.get(upgraded) and upgraded.lower() != rune.lower():
            path, ln, _ = self.z.find_line(f'"{upgraded}"', '"II"')
            counter = self.z.inherited(rune, "eoa_runetoken.challengecounter") or ""
            self.add("rune", upgraded, f"{label} II", f"{path}:{ln}" if path else it.where(),
                     group=ctx["branch"], step=2, counter=counter,
                     goal=self.z.max_amount(counter) if counter else 0)

    def finish(self):
        for inv, label, where, group in self.readouts:
            if inv in self.currencies:
                self.currencies[inv] = self.currencies[inv] or (label, where)
        for cls, hit in self.currencies.items():
            label, where = hit if hit else (cls, self.z.where(cls))
            self.add("currency", cls, label, where)
        for inv, label, where, group in self.readouts:
            if inv not in self.currencies:
                for tier in range(1, max(1, self.z.max_amount(inv)) + 1):
                    self.add("other", inv, label, where, tier=tier, group=group)
        order = {k: i for i, k in enumerate(("currency", "mod", "upgrade", "mastery", "suit",
                                              "rune", "other"))}
        self.rows.sort(key=lambda r: order.get(r["kind"], 9))
        return self.rows


def crosscheck(cat):
    """Mod -> weapon by two other routes: the Field Drone package that grants the mod selects
    a weapon right after (FieldDrone.txt), and the mod class sits in its weapon's file."""
    out = []
    for r in cat.rows:
        if r["kind"] != "mod":
            continue
        pat = re.compile(r'A_GiveInventory\("%s"\);\s*A_SelectWeapon\("(\w+)"\)' % r["token"])
        hits = [(p, line_of(code, m.start()), m.group(1))
                for p, code in cat.z.files for m in pat.finditer(code)]
        drone = ", ".join(f"{w} [{p}:{ln}]" for p, ln, w in hits) or "none"
        same_file = cat.z.get(r["token"]).path == cat.z.get(r["weapon"]).path
        ok = all(w.lower() == r["weapon"].lower() for _, _, w in hits) and hits and same_file
        out.append(f"{'ok ' if ok else 'BAD'} {r['token']:18s} menu={r['weapon']:22s} "
                   f"drone={drone}  same_file={same_file}")
    return out


def rows(archives=None):
    cat = Catalog(archives or DEFAULT_ARCHIVES)
    cat.run()
    return cat.finish()


# ---------------------------------------------------------------- script

def _table(data):
    cols = ["kind", "weapon", "token", "tier", "name", "active", "group", "src"]
    width = {c: max(len(c), *(len(str(r[c])) for r in data)) for c in cols}
    print("  ".join(c.ljust(width[c]) for c in cols))
    print("  ".join("-" * width[c] for c in cols))
    for r in data:
        print("  ".join(str(r[c]).ljust(width[c]) for c in cols))


def main(argv):
    archives = argv[1:] or DEFAULT_ARCHIVES
    missing = [a for a in archives if not os.path.isfile(a)]
    if missing:
        raise SystemExit("missing archive(s): " + ", ".join(missing))
    cat = Catalog(archives)
    cat.run()
    data = cat.finish()
    _table(data)
    print()
    print("mod -> weapon cross-check:")
    for line in crosscheck(cat):
        print("  " + line)
    print()
    counts = {}
    for r in data:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    for k, v in counts.items():
        print(f"{k:9s} {v}")
    print(f"{'total':9s} {len(data)}")


if __name__ == "__main__":
    main(sys.argv)
