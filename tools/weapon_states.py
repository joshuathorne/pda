"""A game's actor classes and their state graphs, parsed from DECORATE and ZScript source, for the generators that
replay a weapon's frames (make_weapon_walks.py).

A state is (owner, index): the class that declares it and its place in that class's state list, as the engine lays
states out. `Goto` targets resolve against the declaring class when it is compiled; a label an action function
names resolves against the class that runs it (FStateLabelStorage::GetState, p_states.cpp:343-377).
"""
import os
import re
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from games import archives, filters_of  # noqa: E402
from make_equipment import strip_comments  # noqa: E402

# Ashes names its includes unquoted (decorate.txt: `#Include Actors/Weapons/Revolver.txt`).
INCLUDE = re.compile(r'(?im)^[ \t]*#include[ \t]+(?:"([^"]+)"|([^\s"]+))')


def archive_files(p, filters):
    """full name -> bytes reader of one archive, as the engine names its lumps: a pk3 whose every file sits in one
    folder loses that folder (FResourceFile::FindCommonFolder, resourcefile.cpp:415), its filter/<name>/ folders
    for this game override the root by full name, least specific first; a WAD's lumps go by their eight-character
    names. '#roots' lists every root-level lump in the engine's order, a filter's after the archive's own."""
    out = {}
    if p.suffix.lower() == '.wad':
        data = p.read_bytes()
        count, off = struct.unpack_from('<ii', data, 4)
        for i in range(count):
            pos, size, nm = struct.unpack_from('<ii8s', data, off + 16 * i)
            nm = nm.rstrip(b'\0').decode('latin-1').upper()
            read = (lambda d=data, a=pos, b=size: d[a:a + b])
            out.setdefault('#roots', []).append(('%s:%s#%d' % (p.name, nm, i), nm.lower(), read))
            out[nm.lower()] = read
        return out
    z = zipfile.ZipFile(p)
    names = [n for n in z.namelist() if not n.endswith('/')]
    common = ''
    tops = {n.split('/', 1)[0] for n in names}
    if len(tops) == 1 and all('/' in n for n in names) and next(iter(tops)).lower() != 'filter':
        common = next(iter(tops)) + '/'
    ranked = []
    for n in names:
        path = n[len(common):]
        rank = 0
        if path.lower().startswith('filter/'):
            parts = path.split('/', 2)
            if len(parts) < 3 or parts[1].lower() not in filters:
                continue
            path, rank = parts[2], 1 + filters.index(parts[1].lower())
        ranked.append((rank, path, n))
    ranked.sort(key=lambda r: (r[0], r[1].lower()))
    for _rank, path, n in ranked:
        out[path.lower()] = (lambda z=z, n=n: z.read(n))
    # Root files are lumps by their short names: zscript.txt is ZSCRIPT. A filter's root file stays a lump of its own
    # after the archive's (FResourceFile::FilterLumps renames it and moves it to the end, resourcefile.cpp:496-540),
    # and every ZSCRIPT lump compiles (thingdef.cpp:424): Guncaster's filter/Game-Doom/Zscript.txt and Hideous
    # Destructor's filter/doom.id/zscript.zs beside their root ones. An #include still finds the last (`out`).
    for _rank, path, n in ranked:
        if '/' not in path:
            out.setdefault('#roots', []).append(('%s:%s' % (p.name, n[len(common):].lower()),
                                                 os.path.splitext(path)[0].lower(), (lambda z=z, n=n: z.read(n))))
    return out


def strip_comments_dec(src):
    """DECORATE with // and /* */ comments blanked. States read strings with escapes off (thingdef_states.cpp:347),
    so `"[\"` is a whole string there; a backslash-quote counts as an escape only when another quote follows on
    its line (`Obituary "%o was \"x\""`)."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            while j < n and src[j] != '"' and src[j] != '\n':
                if src[j] == '\\' and j + 1 < n and src[j + 1] == '"':
                    eol = src.find('\n', j + 2)
                    if '"' in src[j + 2:eol if eol >= 0 else n]:
                        j += 2
                        continue
                j += 1
            out.append(src[i:j + 1])
            i = j + 1
        elif src.startswith('//', i):
            j = src.find('\n', i)
            i = n if j < 0 else j
        elif src.startswith('/*', i):
            j = src.find('*/', i + 2)
            end = n if j < 0 else j + 2
            out.append('\n' * src.count('\n', i, end))
            i = end
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def loaded_scripts(game):
    """(name, text, zscript) of every script the engine compiles for a game, in its order: each archive's ZSCRIPT
    lumps, then each archive's DECORATE lumps, each followed through its #includes (looked up by full name, the
    last archive holding it winning). Script files nothing includes are left out."""
    paths = archives(game, engine=True)
    arcs = [archive_files(p, filters_of(game)) for p in paths]
    names, home, shorts = {}, {}, {}
    for p, a in zip(paths, arcs):
        for k, v in a.items():
            if not k.startswith('#'):
                names[k] = v
                home[k] = p.name
        # A name no file has is tried as a lump's short name (CheckNumForFullName's trynormal): Golden Souls'
        # decorate.dec includes DEC_ITEM, its root dec_item.txt.
        for _label, short, reader in a.get('#roots', []):
            shorts[short] = (reader, p.name)
    for short, (reader, arc) in shorts.items():
        if short not in names:
            names[short] = reader
            home[short] = arc

    out, seen = [], set()

    def read(label, reader, zs, rel):
        raw = reader().decode('latin-1')
        text = strip_comments(raw) if zs else strip_comments_dec(raw)
        out.append((label, text, zs))
        for m in INCLUDE.finditer(text):
            visit(m.group(1) or m.group(2), zs, rel)

    def visit(name, zs, rel):
        key = name.lower().replace('\\', '/')
        if key not in names and rel:
            key = os.path.normpath(os.path.join(rel, key)).replace('\\', '/').lower()
        if key in seen or key not in names:
            return
        seen.add(key)
        read('%s:%s' % (home[key], key), names[key], zs, os.path.dirname(key))

    # Every archive's ZSCRIPT lumps compile before any DECORATE; a WAD may hold several lumps of one name.
    for word, zs in (('zscript', True), ('decorate', False)):
        for a in arcs:
            for label, short, reader in a.get('#roots', []):
                if short == word:
                    read(label, reader, zs, '')
    return out

# A class head fills its line: `Actor mo;` inside a ZScript function is no head.
HEAD = re.compile(r'(?im)^[ \t]*(actor|class)[ \t]+"?([\w.]+)"?(?:[ \t]*:[ \t]*"?([\w.]+)"?)?'
                  r'(?:[ \t]+replaces[ \t]+"?([\w.]+)"?)?'
                  r'(?:[ \t]+(?:\d+|native|abstract|play|ui|version[ \t]*\([^)]*\)))*[ \t]*\{?[ \t]*\r?$')
STATES = re.compile(r'(?i)\bstates\b\s*(?:\([^)]*\))?\s*\{')
FLAGWORDS = {'bright', 'fast', 'slow', 'nodelay', 'canraise'}
FLOW = {'goto', 'loop', 'stop', 'wait', 'fail'}


class State:
    __slots__ = ('sprite', 'frame', 'tics', 'action', 'args', 'block', 'flow', 'target', 'line', 'first', 'ox', 'oy')

    def __init__(self, sprite, frame, tics, action, args, block, line, first):
        self.sprite = sprite        # upper-case four characters; "####" keeps the sprite, "----" sprite and frame
        self.frame = frame          # 0-28, or -1 for "#" (keeps the frame)
        self.tics = tics
        self.action = action        # lower-case action name or ""
        self.args = args            # raw argument text
        self.block = block          # raw anonymous function body or ""
        self.flow = 'next'          # next | goto | loop | stop | wait | fail
        self.target = None          # goto text, or the loop's state index
        self.line = line
        self.first = first          # index of the first state of its line: a jump offset counts from it
        self.ox = self.oy = 0       # Offset(x, y): misc1/misc2, set on the psprite when nonzero (p_pspr.cpp:537-547)


class Klass:
    def __init__(self, name, parent, replaces, zs, body, origin):
        self.name = name
        self.parent = parent
        self.replaces = replaces
        self.zs = zs
        self.body = body
        self.origin = origin
        self.states = []
        self.labels = {}            # lower-case dotted label -> index into states, or ('goto', text) / None
        self.props = {}


class Scanner:
    """Tokens of a states block with whether a line break came before each (DECORATE ends an action at a line
    break, thingdef_states.cpp)."""
    # DECORATE reads states with escapes off (thingdef_states.cpp:347), so "\" is a frame letter there.
    TOKEN_ZS = re.compile(r'"(?:[^"\\]|\\.)*"|::|----|#+|[A-Za-z0-9_]+|\S')
    TOKEN_DEC = re.compile(r'"[^"]*"|::|----|#+|[A-Za-z0-9_]+|\S')

    def __init__(self, text, base_line, zs=True):
        self.text = text
        self.pos = 0
        self.base_line = base_line
        self.zs = zs
        self.TOKEN = self.TOKEN_ZS if zs else self.TOKEN_DEC

    def _skip(self):
        crossed = False
        n = len(self.text)
        while self.pos < n and self.text[self.pos] in ' \t\r\n\f\v':
            if self.text[self.pos] == '\n':
                crossed = True
            self.pos += 1
        return crossed

    def peek(self, k=0):
        save = self.pos
        out = None
        for _ in range(k + 1):
            crossed = self._skip()
            m = self.TOKEN.match(self.text, self.pos)
            if not m:
                out = None
                break
            out = (m.group(0), crossed)
            self.pos = m.end()
        self.pos = save
        return out

    def next(self):
        crossed = self._skip()
        m = self.TOKEN.match(self.text, self.pos)
        if not m:
            return None
        self.pos = m.end()
        return (m.group(0), crossed)

    def line(self):
        return self.base_line + self.text.count('\n', 0, self.pos)

    def balanced(self, open_c, close_c):
        """Raw text between the next `open_c` and its match; the scanner stops past it."""
        self._skip()
        if self.pos >= len(self.text) or self.text[self.pos] != open_c:
            return ''
        depth, i, n = 0, self.pos, len(self.text)
        start = i + 1
        while i < n:
            c = self.text[i]
            if c == '"':
                i += 1
                while i < n and self.text[i] != '"':
                    i += 2 if self.text[i] == '\\' and self.zs else 1
            elif c == open_c:
                depth += 1
            elif c == close_c:
                depth -= 1
                if depth == 0:
                    self.pos = i + 1
                    return self.text[start:i]
            i += 1
        self.pos = n
        return self.text[start:]


def unquote(tok):
    return tok[1:-1] if tok.startswith('"') and tok.endswith('"') and len(tok) >= 2 else tok


def frame_index(ch):
    """AddStates, p_states.cpp:966-990: '#' keeps the frame, '^' is frame 27 (a backslash), letters fold to upper
    case."""
    if ch == '#':
        return -1
    if ch == '^':
        return 92 - 65
    return (ord(ch) & 223) - 65


def parse_states(k, text, base_line):
    """Appends a states block's states and labels to class `k`."""
    sc = Scanner(text, base_line, k.zs)
    pending = []                 # labels waiting for their state
    last_label = None            # index the next Loop returns to: the latest label's (SetLoop, p_states.cpp:945)
    before = [None]              # the state a label followed with no flow keyword (laststatebeforelabel)

    def attach(target):
        for lab in pending:
            k.labels[lab] = target
        pending.clear()

    while True:
        t = sc.next()
        if t is None:
            break
        tok, _crossed = t
        low = tok.lower()

        if tok == ';' or tok == '}':
            continue

        # label: word(.word)* ':'
        if re.match(r'^[A-Za-z_]\w*$', tok):
            j, name = 0, tok
            while True:
                a = sc.peek(j)
                b = sc.peek(j + 1)
                if a and a[0] == '.' and b and re.match(r'^[A-Za-z_]\w*$', b[0]):
                    name += '.' + b[0]
                    j += 2
                    continue
                break
            a = sc.peek(j)
            if a and a[0] == ':':
                for _ in range(j + 1):
                    sc.next()
                pending.append(name.lower())
                last_label = len(k.states)
                continue

        if low in FLOW:
            st = k.states[-1] if k.states else None
            if low == 'goto':
                tgt = sc.next()[0]
                if sc.peek() and sc.peek()[0] == '::':
                    sc.next()
                    tgt += '::' + sc.next()[0]
                while sc.peek() and sc.peek()[0] == '.':
                    sc.next()
                    tgt += '.' + sc.next()[0]
                if sc.peek() and sc.peek()[0] == '+':
                    sc.next()
                    tgt += '+' + sc.next()[0]
                if pending:
                    # A label straight before a Goto names its target, and the state that ran into the label goes
                    # there too (SetGotoLabel, p_states.cpp:865-885).
                    attach(('goto', tgt))
                    if before[0] is not None:
                        before[0].flow, before[0].target = 'goto', tgt
                elif st:
                    st.flow, st.target = 'goto', tgt
            elif low == 'loop':
                if st:
                    st.flow, st.target = 'loop', last_label
            elif low in ('stop', 'fail'):
                if pending:
                    attach(None)
                    if before[0] is not None:
                        before[0].flow = 'stop'
                elif st:
                    st.flow = low
            elif low == 'wait':
                if st:
                    st.flow = 'wait'
            before[0] = None
            continue

        # frame line: sprite frames tics [flags] [action]
        sprite = unquote(tok).upper()
        line = sc.line()
        ft = sc.next()
        if ft is None:
            break
        frames = unquote(ft[0])
        tt = sc.next()
        if tt is None:
            break
        neg = False
        if tt[0] == '-':
            neg = True
            tt = sc.next()
        if tt[0].lower() == 'random':
            raw = sc.balanced('(', ')')
            nums = re.findall(r'-?\d+', raw)
            tics = int(nums[0]) if nums else 0
        else:
            try:
                tics = int(tt[0])
            except ValueError:
                tics = 0
        if neg:
            tics = -tics

        # DECORATE reads flags and the action on the frame's own line, except a `{` block
        # (thingdef_states.cpp:263); ZScript ends the frame at `;` or the block.
        ofs = (0, 0)
        while True:
            p = sc.peek()
            if not p or (p[1] and not k.zs):
                break
            pl = p[0].lower()
            if pl in FLAGWORDS:
                sc.next()
            elif pl in ('light', 'offset') and sc.peek(1) and sc.peek(1)[0] == '(':
                sc.next()
                inner = sc.balanced('(', ')')
                nums = re.findall(r'-?\d+(?:\.\d+)?', inner)
                if pl == 'offset' and len(nums) >= 2:
                    ofs = (float(nums[0]), float(nums[1]))
            else:
                break

        action = args = block = ''
        p = sc.peek()
        if p and (k.zs or not p[1] or p[0] == '{'):
            if p[0] == '{':
                block = sc.balanced('{', '}')
            elif re.match(r'^[A-Za-z_]\w*$', p[0]) and p[0].lower() not in FLOW:
                q = sc.peek(1)
                if not (q and q[0] in (':', '.')):
                    # A_Foo, or Super::A_Foo / Class::A_Foo
                    name = sc.next()[0]
                    if sc.peek() and sc.peek()[0] == '::':
                        sc.next()
                        name = sc.next()[0]
                    action = name.lower()
                    if sc.peek() and sc.peek()[0] == '(':
                        args = sc.balanced('(', ')')

        first = len(k.states)
        for ch in frames:
            st = State(sprite, frame_index(ch), tics, action, args, block, line, first)
            st.ox, st.oy = ofs
            k.states.append(st)
        if len(k.states) > first:
            attach(first)
            before[0] = k.states[-1]


def parse_props(k):
    """Inventory.MaxAmount, Weapon.AmmoType1/2 and friends from a class body."""
    for m in re.finditer(r'(?im)^\s*(inventory\.maxamount|weapon\.ammotype[12]?|weapon\.ammouse[12]?|'
                         r'weapon\.ammogive[12]?|ammo\.backpackmaxamount)\s*[= ]?\s*("?)([\w.]+)\2', k.body):
        key = m.group(1).lower()
        if key == 'weapon.ammotype':
            key = 'weapon.ammotype1'
        if key == 'weapon.ammouse':
            key = 'weapon.ammouse1'
        k.props.setdefault(key, m.group(3))


class Game:
    def __init__(self, game):
        self.game = game
        self.classes = {}
        self.arcs = [archive_files(p, filters_of(game)) for p in archives(game, engine=True)]
        # (name, text, zscript) of every compiled script; psprites.constants reads their enums and consts.
        self.scripts = loaded_scripts(game)
        # The first definition of a name stands: ZScript refuses a second and DECORATE renames it.
        for path, src, _zs in self.scripts:
            heads = list(HEAD.finditer(src))
            for i, h in enumerate(heads):
                end = heads[i + 1].start() if i + 1 < len(heads) else len(src)
                name = h.group(2)
                if name.lower() in self.classes:
                    continue
                # DECORATE declares `actor`, ZScript `class`, whatever the lump's extension.
                zs = h.group(1).lower() == 'class'
                k = Klass(name, h.group(3), h.group(4), zs, src[h.start():end], path)
                base_line = src.count('\n', 0, h.start()) + 1
                for m in STATES.finditer(k.body):
                    sc = Scanner(k.body, 0, zs)
                    sc.pos = m.end() - 1
                    inner = sc.balanced('{', '}')
                    parse_states(k, inner, base_line + k.body.count('\n', 0, m.end()))
                parse_props(k)
                self.classes[name.lower()] = k

    def get(self, name):
        return self.classes.get((name or '').lower())

    def parent(self, k):
        if k.parent:
            return self.get(k.parent)
        if k.name.lower() == 'actor':
            return None
        return self.get('actor')

    def ancestors(self, k):
        seen = []
        while k and k not in seen:
            seen.append(k)
            k = self.parent(k)
        return seen

    def descends(self, k, base):
        return any(a.name.lower() == base.lower() for a in self.ancestors(k))

    def prop(self, k, key):
        for a in self.ancestors(k):
            if key in a.props:
                return a.props[key]
        return None

    def find_label(self, k, label, depth=0):
        """(owner, index) of a label as class k sees it, or None."""
        label = label.lower()
        for a in self.ancestors(k):
            if label in a.labels:
                v = a.labels[label]
                if v is None:
                    return None
                if isinstance(v, tuple):
                    return self.resolve_goto(a, v[1], depth + 1) if depth < 8 else None
                return (a, v)
        return None

    def resolve_goto(self, k, text, depth=0):
        """(owner, index) a `Goto` in class k reaches."""
        off = 0
        m = re.match(r'^(.*)\+(\d+)$', text)
        if m:
            text, off = m.group(1), int(m.group(2))
        owner, _, label = text.rpartition('::')
        if owner.lower() == 'super':
            base = self.parent(k)
        elif owner:
            base = self.get(owner)
        else:
            base = k
        got = self.find_label(base, label, depth) if base else None
        if not got:
            return None
        return (got[0], got[1] + off)

    def next_of(self, k, i):
        """The state after (k, i), as the engine links it."""
        st = k.states[i]
        if st.flow == 'next':
            return (k, i + 1) if i + 1 < len(k.states) else None
        if st.flow == 'goto':
            return self.resolve_goto(k, st.target)
        if st.flow == 'loop':
            return (k, st.target) if st.target is not None else None
        if st.flow == 'wait':
            return (k, i)
        return None

    def in_sequence(self, s, base):
        """FState::InStateSequence: s lies on the contiguous run that starts at base."""
        if base is None or s is None:
            return False
        k, i = base
        while True:
            if (k, i) == s:
                return True
            nxt = self.next_of(k, i)
            if nxt != (k, i + 1):
                return False
            i += 1
