"""D4D (Doom 4 For Doom 3.0) upgrade catalog, read from the pk3s.

rows(archives) parses the archives in load order and returns one dict per
ownable upgrade tier plus the shop currencies:

    weapon    weapon class the upgrade needs (UpgradeItem.GunNeeded), or ''
    kind      'mod' | 'upgrade' | 'mastery' | 'rune' | 'suit' | 'currency' | 'other'
    token     inventory class whose count says the player owns it
    tier      1 for untiered items; 1..N for tiered items
    need      CountInv(token) at which the shop paints this tier OWNED
              (the tier's UpgradeItem.QuantityN; equals tier for most items)
    name      the label the shop shows for the item (LANGUAGE text when the
              menu label is a $KEY); the shop appends no tier numeral
    tiertext  the shop's StaticTextTier line(s) for this tier, or ''
    group     shop menu path above the item, e.g. 'Weapons > Shotgun'
    active    inventory class present while this mod is the selected one, or ''
    src       '<name path:line>; <class path:line>'

Every class deriving from UpgradeItem in the loaded ZScript (followed from
each archive's root ZSCRIPT lump through #include) is a candidate; the
mod's own IsUpgradeBlacklisted list and the 'UpgradeBase' name rule drop
the abstract and disabled ones.

Run with no arguments to print the table for the installed D4D archives.
"""
import bisect
import re
import sys
import zipfile

DEFAULT_ARCHIVES = [
    'E:/M.Doom/Mods/D4D - Doom For Doom/1-MC_Utility.pk3',
    'E:/M.Doom/Mods/D4D - Doom For Doom/2-D4DResources.pk3',
    'E:/M.Doom/Mods/D4D - Doom For Doom/3-D4D.pk3',
]

KINDS = ('mod', 'upgrade', 'mastery', 'rune', 'suit', 'currency', 'other')


# ---------------------------------------------------------------------------
# Virtual filesystem: later archives override earlier ones by full path.
# ---------------------------------------------------------------------------
class VFS:
    def __init__(self, archives):
        self.files = {}      # lower path -> (archive name, path, zip, info)
        self.order = []      # (archive name, path, zip, info) in load order
        self.zips = []
        for a in archives:
            z = zipfile.ZipFile(a)
            self.zips.append(z)
            an = a.replace('\\', '/').split('/')[-1]
            for info in z.infolist():
                if info.is_dir():
                    continue
                rec = (an, info.filename, z, info)
                self.files[info.filename.lower()] = rec
                self.order.append(rec)
        self._cache = {}

    def roots(self, base):
        """Root lumps named base (any extension), in load order."""
        out = []
        for rec in self.order:
            p = rec[1]
            if '/' in p:
                continue
            if p.split('.')[0].lower() == base.lower():
                out.append(rec)
        return out

    def lookup(self, path):
        return self.files.get(path.replace('\\', '/').lstrip('/').lower())

    def text(self, rec):
        key = (rec[0], rec[1])
        if key not in self._cache:
            data = rec[2].read(rec[3])
            if data.startswith(b'\xef\xbb\xbf'):
                data = data[3:]
            try:
                t = data.decode('utf-8')
            except UnicodeDecodeError:
                t = data.decode('latin-1')
            self._cache[key] = t.replace('\r\n', '\n').replace('\r', '\n')
        return self._cache[key]


def where(rec, text, pos):
    return '%s/%s:%d' % (rec[0], rec[1], text.count('\n', 0, pos) + 1)


class Lines:
    """Position -> 1-based line number."""
    def __init__(self, text):
        self.nl = [i for i, c in enumerate(text) if c == '\n']

    def __call__(self, pos):
        return bisect.bisect_left(self.nl, pos) + 1


# ---------------------------------------------------------------------------
# Lexing helpers
# ---------------------------------------------------------------------------
def strip_comments(t):
    """Blank // and /* */ comments, keeping strings and line numbers."""
    out = []
    i, n = 0, len(t)
    while i < n:
        c = t[i]
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            j = t.find('\n', i)
            j = n if j < 0 else j
            out.append(' ' * (j - i))
            i = j
        elif c == '/' and i + 1 < n and t[i + 1] == '*':
            j = t.find('*/', i + 2)
            j = n if j < 0 else j + 2
            out.append(''.join('\n' if ch == '\n' else ' ' for ch in t[i:j]))
            i = j
        elif c == '"' or c == "'":
            j = i + 1
            while j < n and t[j] != c:
                if t[j] == '\\':
                    j += 1
                elif t[j] == '\n' and c == "'":
                    break      # a stray apostrophe never spans lines
                j += 1
            out.append(t[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def blocks(t):
    """All brace blocks: list of [open, close, depth, header] (t is comment-free)."""
    res, stack = [], []
    last_stmt = 0
    i, n = 0, len(t)
    while i < n:
        c = t[i]
        if c == '"' or c == "'":
            j = i + 1
            while j < n and t[j] != c:
                if t[j] == '\\':
                    j += 1
                elif t[j] == '\n' and c == "'":
                    break
                j += 1
            i = j + 1
            continue
        if c == '{':
            b = [i, None, len(stack), t[last_stmt:i].strip()]
            res.append(b)
            stack.append(b)
            last_stmt = i + 1
        elif c == '}':
            if stack:
                stack.pop()[1] = i
            last_stmt = i + 1
        elif c == ';':
            last_stmt = i + 1
        i += 1
    for b in res:
        if b[1] is None:
            b[1] = n
    return res


TOKEN_RE = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])*'|-?\d+(?:\.\d+)?|[A-Za-z_$][\w.$]*|\S''')


def tokens(t):
    lines = Lines(t)
    return [(m.group(0), lines(m.start())) for m in TOKEN_RE.finditer(t)]


def unquote(s):
    if len(s) >= 2 and s[0] == s[-1] and s[0] in '"\'':
        s = s[1:-1]
        s = s.replace('\\n', '\n').replace('\\"', '"').replace('\\\\', '\\')
    return s


# ---------------------------------------------------------------------------
# LANGUAGE
# ---------------------------------------------------------------------------
def load_language(vfs):
    """key(lower) -> (text, 'path:line'); English sections, later lumps win."""
    rank = {'enu': 3, 'en': 2, 'default': 1}
    table = {}
    for rec in vfs.roots('language'):
        t = strip_comments(vfs.text(rec))
        toks = tokens(t)
        i, n = 0, len(toks)
        cur = 0
        while i < n:
            tk, ln = toks[i]
            if tk == '[':
                j = i + 1
                tags = []
                while j < n and toks[j][0] != ']':
                    tags.append(toks[j][0].lower())
                    j += 1
                cur = max([rank.get(x, 0) for x in tags] or [0])
                i = j + 1
                continue
            if tk.startswith('$'):            # $ifgame(...) prefix
                j = i + 1
                if j < n and toks[j][0] == '(':
                    while j < n and toks[j][0] != ')':
                        j += 1
                i = j + 1
                continue
            if i + 2 < n and toks[i + 1][0] == '=' and re.match(r'[A-Za-z_]', tk):
                j = i + 2
                parts = []
                while j < n and toks[j][0][:1] == '"':
                    parts.append(unquote(toks[j][0]))
                    j += 1
                if cur:
                    key = tk.lower()
                    old = table.get(key)
                    if old is None or cur >= old[2]:
                        table[key] = (''.join(parts), '%s/%s:%d' % (rec[0], rec[1], ln), cur)
                i = j + 1 if j < n and toks[j][0] == ';' else j
                continue
            i += 1
    return {k: (v[0], v[1]) for k, v in table.items()}


def localize(lang, s, src):
    """Resolve a $KEY label the way the menu does; returns (text, src)."""
    if s.startswith('$'):
        hit = lang.get(s[1:].lower())
        if hit:
            return hit
    return s, src


# ---------------------------------------------------------------------------
# ZScript classes
# ---------------------------------------------------------------------------
CLASS_RE = re.compile(r'(?is)\b(extend\s+)?class\s+(\w+)\s*(?::\s*(\w+))?[^{]*$')


class ZClass:
    def __init__(self, name, parent, rec, text, body, line):
        self.name, self.parent, self.rec = name, parent, rec
        self.text, self.body, self.line = text, body, line
        self.props = {}          # lower prop -> list of raw arg tokens
        self.extends = []        # (rec, text, body) of `extend class` blocks

    @property
    def src(self):
        return '%s/%s:%d' % (self.rec[0], self.rec[1], self.line)


def load_zscript(vfs):
    """Follow each root ZSCRIPT lump through #include; return files in order."""
    files, seen = [], set()

    def visit(rec, chain):
        key = (rec[0], rec[1].lower())
        if key in seen:
            return
        seen.add(key)
        t = strip_comments(vfs.text(rec))
        files.append((rec, t))
        for m in re.finditer(r'(?im)^\s*#include\s+"([^"]+)"', t):
            inc = m.group(1).replace(chr(92), '/')
            hit = None if inc.startswith('.') else vfs.lookup(inc)
            if hit is None:
                base = rec[1].rsplit('/', 1)[0].split('/') if '/' in rec[1] else []
                for part in inc.split('/'):
                    if part == '..':
                        base = base[:-1]
                    elif part not in ('.', ''):
                        base.append(part)
                hit = vfs.lookup('/'.join(base))
            if hit is None:
                print('warning: include not found: %s (%s)' % (inc, where(rec, t, m.start())),
                      file=sys.stderr)
                continue
            visit(hit, chain + [key])

    for rec in vfs.roots('zscript'):
        visit(rec, [])
    return files


def parse_default(body_text):
    props = {}
    toks = [tk for tk, _ in tokens(body_text)]
    i, n = 0, len(toks)
    while i < n:
        tk = toks[i]
        if tk in ('+', '-') and i + 1 < n:
            i += 2
            if i < n and toks[i] == ';':
                i += 1
            continue
        if tk == ';':
            i += 1
            continue
        args = []
        j = i + 1
        while j < n and toks[j] != ';':
            if toks[j] != ',':
                args.append(toks[j])
            j += 1
        props[tk.lower()] = args
        i = j + 1
    return props


BLOCKS = {}


def file_blocks(rec, t):
    key = (rec[0], rec[1])
    if key not in BLOCKS:
        BLOCKS[key] = blocks(t)
    return BLOCKS[key]


def load_classes(files):
    classes = {}
    for rec, t in files:
        lines = Lines(t)
        bl = file_blocks(rec, t)
        owners = []                       # (open, close, ZClass) for this file
        for b in bl:
            if b[2] != 0:
                continue
            m = CLASS_RE.search(b[3])
            if not m:
                continue
            name = m.group(2)
            line = lines(t.rfind(name, 0, b[0]))
            body = (b[0], b[1])
            if m.group(1):
                c = classes.get(name.lower())
                if c:
                    c.extends.append((rec, t, body))
                continue
            c = ZClass(name, m.group(3) or '', rec, t, body, line)
            classes[name.lower()] = c
            owners.append((b[0], b[1], c))
        for b in bl:
            if b[2] == 1 and b[3].lower() == 'default':
                for o, e, c in owners:
                    if o < b[0] < e:
                        c.props.update(parse_default(t[b[0] + 1:b[1]]))
                        break
    return classes


def code_unit(bl, pos):
    """Outermost enclosing block below class level that is not States/Default."""
    for b in sorted((b for b in bl if b[0] < pos < b[1]), key=lambda b: b[2]):
        if b[2] >= 1 and not re.match(r'(?i)(states|default)\b', b[3]):
            return b
    return None


# ---------------------------------------------------------------------------
# Blacklist, currencies, active-mod tokens
# ---------------------------------------------------------------------------
def load_blacklist(files):
    """The mod's IsUpgradeBlacklisted: exact names, name substrings, crate-only."""
    names, subs, crate, src = set(), [], set(), ''
    for rec, t in files:
        m = re.search(r'\bIsUpgradeBlacklisted\s*\([^)]*\)\s*\{', t)
        if not m:
            continue
        bl = file_blocks(rec, t)
        b = next(b for b in bl if b[0] == m.end() - 1)
        body = t[b[0]:b[1]]
        src = where(rec, t, m.start())
        cm = re.search(r'if\s*\(\s*crate\s*\)\s*\{([^}]*)\}', body)
        if cm:
            crate |= {x.lower() for x in re.findall(r'''==\s*["'](\w+)["']''', cm.group(1))}
            body = body[:cm.start()] + body[cm.end():]
        for a in re.finditer(r'(?i)\w*blacklist\w*\s*\[\s*\]\s*=\s*\{([^}]*)\}', body):
            names |= {x.lower() for x in re.findall(r'''["'](\w+)["']''', a.group(1))}
        subs += re.findall(r'IndexOf\s*\(\s*"([^"]+)"\s*\)\s*>=\s*0', body)
    return names, subs, crate, src


def blacklisted(bl, name):
    names, subs, _, _ = bl
    return name.lower() in names or any(s.lower() in name.lower() for s in subs)


def load_currencies(files, classes):
    """Classes the shop deducts from: SetItem("X", -..., true)."""
    out = {}
    for rec, t in files:
        for m in re.finditer(r'''SetItem\s*\(\s*"(\w+)"\s*,\s*-\s*(abs\s*\(\s*cost\s*\)|\d+)''', t, re.I):
            k = m.group(1).lower()
            if k in classes and k not in out:
                out[k] = {'cls': classes[k].name, 'charge': m.group(2), 'src': where(rec, t, m.start())}
    return out


def currency_label(files, lang, cur):
    """The words the shop prints beside a currency amount."""
    hit = lang.get(cur['cls'].lower())
    if hit:
        return hit
    for rec, t in files:
        if cur['charge'].lower().startswith('abs'):
            # the price-paying currency: the label of the shop's credit readout
            m = re.search(r'(?is)class\s+\w*Credit\w*[^{]*\{.*?Super\.Init\s*\(\s*"([^"]+)"', t)
            if m:
                return m.group(1), where(rec, t, m.start(1))
        else:
            m = re.search(r'''AppendFormat\s*\(\s*"[^"%]*%d\s+([^"]+?)\s+remaining''', t)
            if m:
                return m.group(1), where(rec, t, m.start(1))
    return cur['cls'], cur['src']


ARR_RE = re.compile(r'(?i)static\s+const\s+[\w<>\s]+?\s+(\w+)\s*\[\s*\]\s*=\s*\{([^}]*)\}')


def table_actives(files, classes, upg):
    """Paired static arrays: [UpgradeItem...] aligned with [token...]."""
    out = {}
    for rec, t in files:
        bl = file_blocks(rec, t)
        groups = {}
        for m in ARR_RE.finditer(t):
            ents = [(x.group(1), m.start(2) + x.start(1))
                    for x in re.finditer(r'''["'](\w+)["']''', m.group(2))]
            unit = code_unit(bl, m.start()) or [0]
            groups.setdefault(unit[0], []).append((m.group(1), ents))
        for arrs in groups.values():
            for an, a in arrs:
                if not a or not all(x.lower() in upg for x, _ in a):
                    continue
                for bn, b in arrs:
                    if len(b) != len(a) or bn == an:
                        continue
                    if all(x.lower() in classes and x.lower() not in upg
                           and is_a(classes, x, 'Inventory') for x, _ in b):
                        for (u, _), (tok, pos) in zip(a, b):
                            out.setdefault(u.lower(), (classes[tok.lower()].name,
                                                       where(rec, t, pos)))
    return out


SET_RE = re.compile(r'''(?i)\b(?:A_)?(Set|Give)Inventory\s*\(\s*["'](\w+)["']\s*(?:,\s*(-?\d+)\s*)?\)''')


def toggle_active(classes, upg, cls, weapon):
    """An upgrade-gated selection flag in the weapon's own code: within one
    code unit that tests CountInv(cls), a MaxAmount-1 token is set to exactly
    1 and set to exactly 0 (a flip, as the Pistol's lance and the grenade
    launcher's cluster mode do)."""
    w = classes.get(weapon.lower())
    if not w:
        return None
    srcs = [(w.rec, w.text)] + [(r, t) for r, t, _ in w.extends]
    pat = re.compile(r'''CountInv\s*\(\s*["']%s["']\s*\)''' % re.escape(cls), re.I)
    found = {}
    for rec, t in srcs:
        bl = file_blocks(rec, t)
        for m in pat.finditer(t):
            unit = code_unit(bl, m.start())
            if not unit:
                continue
            seg = t[unit[0]:unit[1]]
            on, off = {}, set()
            for s in SET_RE.finditer(seg):
                op, tok, amt = s.group(1).lower(), s.group(2).lower(), s.group(3)
                if tok in upg or tok not in classes or not is_a(classes, tok, 'Inventory'):
                    continue
                if iprop(classes, tok, 'inventory.maxamount', 1) != 1:
                    continue
                if op == 'set' and amt == '0':
                    off.add(tok)
                elif amt == '1' or (op == 'give' and amt is None):
                    on.setdefault(tok, where(rec, t, unit[0] + s.start()))
            for tok in on:
                if tok in off:
                    found.setdefault(tok, on[tok])
    if len(found) == 1:
        tok, src = next(iter(found.items()))
        return classes[tok].name, src
    return None


# ---------------------------------------------------------------------------
# MENUDEF and KEYCONF
# ---------------------------------------------------------------------------
def parse_menu_body(toks, i, rec):
    items, n = [], len(toks)
    while i < n:
        tk, ln = toks[i]
        if tk == '}':
            return items, i + 1
        if tk == '{':
            sub, i = parse_menu_body(toks, i + 1, rec)
            items.extend(sub)
            continue
        if re.match(r'[A-Za-z_]', tk):
            if i + 1 < n and toks[i + 1][0] == '(':        # IfOption(...) { }
                j, depth = i + 1, 0
                while j < n:
                    if toks[j][0] == '(':
                        depth += 1
                    elif toks[j][0] == ')':
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                j += 1
                if j < n and toks[j][0] == '{':
                    sub, i = parse_menu_body(toks, j + 1, rec)
                    items.extend(sub)
                else:
                    i = j
                continue
            args, j = [], i + 1
            if j < n and toks[j][1] == ln and toks[j][0] not in ('{', '}', ','):
                args.append(toks[j][0])
                j += 1
                while j + 1 < n and toks[j][0] == ',':
                    args.append(toks[j + 1][0])
                    j += 2
            items.append({'kw': tk.lower(), 'args': [unquote(a) for a in args],
                          'src': '%s/%s:%d' % (rec[0], rec[1], ln)})
            i = j
            continue
        i += 1
    return items, i


def load_menudef(vfs):
    menus = {}
    for rec in vfs.roots('menudef'):
        toks = tokens(strip_comments(vfs.text(rec)))
        i, n = 0, len(toks)
        while i < n:
            hdr = []
            while i < n and toks[i][0] != '{':
                hdr.append(toks[i])
                i += 1
            if i >= n:
                break
            items, i = parse_menu_body(toks, i + 1, rec)
            if len(hdr) < 2:
                continue
            kw, name = hdr[-2][0].lower(), unquote(hdr[-1][0])
            if len(hdr) >= 3 and hdr[-1][0].lower() == 'protected':
                kw, name = hdr[-3][0].lower(), unquote(hdr[-2][0])
            src = '%s/%s:%d' % (rec[0], rec[1], hdr[-1][1])
            if kw in ('optionmenu', 'listmenu'):
                menus[name.lower()] = {'kind': kw, 'name': name, 'items': items, 'src': src}
            elif kw in ('addoptionmenu', 'addlistmenu'):
                m = menus.get(name.lower())
                if m:
                    m['items'].extend(items)
    return menus


def load_aliases(vfs):
    out = []
    for rec in vfs.roots('keyconf'):
        t = strip_comments(vfs.text(rec))
        for m in re.finditer(r'(?im)^[ \t]*alias\s+(\S+)\s+"([^"]*)"', t):
            out.append((m.group(1), m.group(2), where(rec, t, m.start())))
    return out


def menu_tree_has(menus, root, kw):
    seen, queue = set(), [root]
    while queue:
        n = queue.pop(0).lower()
        if n in seen or n not in menus:
            continue
        seen.add(n)
        for it in menus[n]['items']:
            if it['kw'] == kw:
                return True
            a = it['args']
            if it['kw'] == 'textitem' and len(a) >= 3:
                queue.append(a[2])
            elif it['kw'].startswith('submenu') and len(a) >= 2:
                queue.append(a[1])
    return False


def find_shop(menus, aliases):
    """KEYCONF aliases that open a menu whose tree holds Purchase items."""
    hits = []
    for name, cmd, src in aliases:
        m = re.search(r'(?i)\bopenmenu\s+"?([\w.]+)"?', cmd)
        if m and menu_tree_has(menus, m.group(1), 'purchase'):
            hits.append({'alias': name, 'cmd': cmd, 'menu': menus[m.group(1).lower()]['name'],
                         'src': src, 'menu_src': menus[m.group(1).lower()]['src']})
    binds = []
    for mn, m in menus.items():
        for it in m['items']:
            if it['kw'] == 'control' and len(it['args']) >= 2:
                for h in hits:
                    if it['args'][1].lower() == h['alias'].lower():
                        binds.append({'menu': m['name'], 'label': it['args'][0], 'src': it['src']})
    return hits, binds


def walk_shop(menus, root):
    """Depth-first in menu order from the shop root; item(lower) -> where its
    Purchase row sits (the menu path that leads there)."""
    found, order, seen = {}, [], set()

    def visit(name, path, weapon):
        if name.lower() in seen or name.lower() not in menus:
            return
        seen.add(name.lower())
        m = menus[name.lower()]
        tiers = [it for it in m['items'] if it['kw'] == 'statictexttier']
        title = next((it for it in m['items'] if it['kw'] == 'title'), None)
        for it in m['items']:
            if it['kw'] == 'purchase' and it['args']:
                k = it['args'][0].lower()
                if k not in found:
                    found[k] = {'path': path, 'weapon': weapon, 'tiers': tiers,
                                'title': title, 'menu': m}
                    order.append(k)
        for it in m['items']:
            kw, a = it['kw'], it['args']
            if kw == 'textitem' and len(a) >= 3:
                visit(a[2], path + [(a[0].strip(), it, '')], weapon)
            elif kw == 'submenuweapon' and len(a) >= 2:
                visit(a[1], path + [(a[0], it, '')], a[2] if len(a) >= 3 else weapon)
            elif kw == 'submenureqs' and len(a) >= 2:
                visit(a[1], path + [(a[0], it, a[2] if len(a) >= 3 else '')], weapon)
            elif kw == 'submenu' and len(a) >= 2:
                visit(a[1], path + [(a[0], it, '')], weapon)

    visit(root, [], '')
    return found, order


# ---------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------
QPROPS = ('upgradeitem.quantity', 'upgradeitem.quantity2',
          'upgradeitem.quantity3', 'upgradeitem.quantity4')
QDEFAULT = (1, -1, -1, -1)


def survey(archives):
    vfs = VFS(archives)
    lang = load_language(vfs)
    files = load_zscript(vfs)
    classes = load_classes(files)
    upg = {k for k, c in classes.items()
           if k != 'upgradeitem' and is_a(classes, c.name, 'UpgradeItem')}
    bl = load_blacklist(files)
    menus = load_menudef(vfs)
    aliases = load_aliases(vfs)
    shops, binds = find_shop(menus, aliases)
    shop_items, shop_order = walk_shop(menus, shops[0]['menu']) if shops else ({}, [])
    tables = table_actives(files, classes, upg)
    currencies = load_currencies(files, classes)

    def rank(k):
        return (shop_order.index(k) if k in shop_order else len(shop_order),
                classes[k].rec[1], classes[k].line)

    rows, skipped, info = [], [], {}
    for k in sorted(upg, key=rank):
        c = classes[k]
        if blacklisted(bl, c.name):
            skipped.append((c.name, 'blacklisted', c.src))
            continue
        shop = shop_items.get(k)
        weapon = sprop(classes, c.name, 'upgradeitem.gunneeded') or (shop['weapon'] if shop else '')
        if weapon and weapon.lower() in classes:
            weapon = classes[weapon.lower()].name
        qs = [iprop(classes, c.name, p, d) for p, d in zip(QPROPS, QDEFAULT)]
        steps = [(i + 1, q) for i, q in enumerate(qs) if q > -1]
        maxamt = iprop(classes, c.name, 'inventory.maxamount', 1)

        # name
        if shop and shop['path'] and shop['path'][-1][2].lower() == k:
            label, it, _ = shop['path'][-1]
            name, nsrc = localize(lang, label, it['src'])
            group = ' > '.join(localize(lang, p[0], '')[0] for p in shop['path'][:-1])
        elif shop and shop['title']:
            name, nsrc = localize(lang, shop['title']['args'][0], shop['title']['src'])
            group = ' > '.join(localize(lang, p[0], '')[0] for p in shop['path'])
        else:
            name, nsrc = lang.get(k, (c.name, c.src))
            group = ''

        # active token: a paired mod/token table whose token the weapon's own
        # code also uses, else an upgrade-gated flag flip in the weapon's code
        act = tables.get(k)
        if act and weapon:
            w = classes.get(weapon.lower())
            texts = [w.text] + [t for _, t, _ in w.extends] if w else []
            if not any(re.search(r'''["']%s["']''' % re.escape(act[0]), t, re.I) for t in texts):
                act = None
        if not act and weapon:
            act = toggle_active(classes, upg, c.name, weapon)
        active, asrc = act if act else ('', '')

        if active:
            kind = 'mod'
        elif shop and shop['path'] and re.search(r'(?i)\bsuit\b', shop['path'][0][0]):
            kind = 'suit'
        elif weapon or shop:
            kind = 'upgrade'
        else:
            kind = 'other'

        info[c.name] = {'maxamount': maxamt, 'steps': steps, 'active_src': asrc,
                        'in_shop': bool(shop), 'class_src': c.src}
        for tier, need in steps:
            tt = ''
            if len(steps) > 1:
                lines = [localize(lang, it['args'][0], '')[0] for it in (shop['tiers'] if shop else [])
                         if len(it['args']) >= 3 and it['args'][1].lower() == k
                         and re.fullmatch(r'-?\d+', it['args'][2]) and int(it['args'][2]) == tier]
                if not lines:
                    d = sprop(classes, c.name, 'upgradeitem.desc%d' % tier)
                    lines = [localize(lang, d, '')[0]] if d else []
                tt = ' / '.join(x for x in lines if x.strip())
            rows.append({'weapon': weapon, 'kind': kind, 'token': c.name, 'tier': tier,
                         'need': need, 'name': name, 'tiertext': tt, 'group': group,
                         'active': active, 'src': '%s; %s' % (nsrc, c.src)})

    for k, cur in currencies.items():
        name, nsrc = currency_label(files, lang, cur)
        rows.append({'weapon': '', 'kind': 'currency', 'token': cur['cls'], 'tier': 1,
                     'need': 1, 'name': name, 'tiertext': '', 'group': '', 'active': '',
                     'src': '%s; %s' % (nsrc, classes[k].src)})
        info[cur['cls']] = {'maxamount': iprop(classes, cur['cls'], 'inventory.maxamount', 1),
                            'charge_src': cur['src'], 'class_src': classes[k].src}

    meta = {'shops': shops, 'binds': binds, 'skipped': skipped, 'blacklist': bl,
            'info': info, 'not_in_shop': [classes[k].name for k in upg
                                          if k not in shop_items and not blacklisted(bl, classes[k].name)],
            'shop_without_class': [k for k in shop_order if k not in classes]}
    return rows, meta


def rows(archives):
    return survey(archives)[0]


# ---------------------------------------------------------------------------
def main(argv):
    archives = argv[1:] or DEFAULT_ARCHIVES
    rs, meta = survey(archives)
    cols = ('kind', 'weapon', 'token', 'tier', 'need', 'active', 'name', 'tiertext', 'group', 'src')

    def cell(r, c):
        return str(r[c]).replace('\n', ' / ')
    width = {c: max(len(c), *(len(cell(r, c)) for r in rs)) for c in cols}
    print('  '.join(c.ljust(width[c]) for c in cols).rstrip())
    print('  '.join('-' * width[c] for c in cols))
    for r in rs:
        print('  '.join(cell(r, c).ljust(width[c]) for c in cols).rstrip())
    print()
    counts = {}
    for r in rs:
        counts[r['kind']] = counts.get(r['kind'], 0) + 1
    print('rows: %d  (%s)' % (len(rs), ', '.join('%s %d' % (k, counts.get(k, 0)) for k in KINDS)))
    print('distinct tokens: %d' % len({r['token'] for r in rs}))
    for s in meta['shops']:
        print('shop: alias %s = "%s" (%s); menu %s (%s)' % (s['alias'], s['cmd'], s['src'],
                                                         s['menu'], s['menu_src']))
    for b in meta['binds']:
        print('shop bind row: "%s" in %s (%s)' % (b['label'], b['menu'], b['src']))
    names, subs, crate, src = meta['blacklist']
    print('blacklist (%s): names %s; substrings %s; crate-only %s'
          % (src, sorted(names), subs, sorted(crate)))
    for n, why, src in meta['skipped']:
        print('skipped: %s (%s) %s' % (n, why, src))
    if meta['not_in_shop']:
        print('not in shop: %s' % ', '.join(meta['not_in_shop']))
    if meta['shop_without_class']:
        print('shop entries without a class: %s' % ', '.join(meta['shop_without_class']))
    for n, i in meta['info'].items():
        if len(i.get('steps', [])) > 1 or 'charge_src' in i:
            print('max %-18s MaxAmount %-10d steps %s  %s' % (n, i['maxamount'], i.get('steps', ''),
                                                               i['class_src']))
    for n, i in meta['info'].items():
        if i.get('active_src'):
            print('active %-26s %s' % (n, i['active_src']))





def ancestry(classes, name):
    out, seen = [], set()
    c = classes.get(name.lower())
    while c and c.name.lower() not in seen:
        seen.add(c.name.lower())
        out.append(c)
        c = classes.get(c.parent.lower()) if c.parent else None
    return out


def prop(classes, name, key, default=None):
    for c in ancestry(classes, name):
        if key in c.props:
            return c.props[key]
    return default


def iprop(classes, name, key, default):
    v = prop(classes, name, key)
    if not v:
        return default
    try:
        return int(float(v[0]))
    except ValueError:
        return default


def sprop(classes, name, key, default=''):
    v = prop(classes, name, key)
    return unquote(v[0]) if v else default


ENGINE_INVENTORY = {
    'inventory', 'custominventory', 'ammo', 'backpackitem', 'armor', 'basicarmor',
    'basicarmorpickup', 'basicarmorbonus', 'hexenarmor', 'health', 'healthpickup',
    'key', 'puzzleitem', 'powerup', 'powerupgiver', 'weapon', 'weaponpiece',
    'weaponholder', 'mapreveal', 'fakeinventory', 'stateprovider',
}


def is_a(classes, name, base):
    """True when name derives from base; engine classes end the parsed chain."""
    chain = ancestry(classes, name)
    names = [c.name.lower() for c in chain]
    if chain and chain[-1].parent:
        names.append(chain[-1].parent.lower())   # first engine (unparsed) ancestor
    b = base.lower()
    if b in names:
        return True
    return b == 'inventory' and names and names[-1] in ENGINE_INVENTORY


if __name__ == '__main__':
    main(sys.argv)
