"""Where a weapon's jumps lead when a loaded gun with spare ammo runs them: the model make_weapon_walks.py replays
IN HAND steps with.

The player in the model holds the weapon and its ammo and nothing else: no powerup, token, upgrade or second gun.
Each Ammo (and the weapon's AmmoType1/AmmoType2) is full in a fire step, so "is it loaded?" checks pass; in a
reload step each is one short of full, so "is it full?" checks fail while "is there any?" checks pass. Cvars read
their CVARINFO defaults. Anything else a condition reads (actor fields, buttons, ACS) is 0, which is also what the
fall-through walk assumes. A_Jump takes its first target only when it nearly always jumps (JUMP_SURE of 256): a
rarer jump is a flourish (Siren's lever-action spin, 150).

Action functions a game defines in ZScript are run from their source by a small interpreter; one that uses a
construct it does not know (a loop, a switch) makes no jump.

With a psprite simulator attached (`Interp.sim`, psprites.py) the interpreter also runs what the overlay layers need:
the actions that make and move layers, void functions for their side effects, enum and const values, cvars by bare
name, the step's buttons, invoker fields and the model's inventory as actions change them, `switch`, and loops whose
body holds no `return` (skipped). Without one it reads as it did when the shipped single-layer rows were proven.
"""
import re
from pathlib import Path

ENGINE_ARCHIVE = 'uzdoom.pk3:'       # the engine's own scripts; their natives are modeled by name or not at all


class Bail(Exception):
    pass


class Target:
    """A state an action function returned: a label as the running class sees it, or an offset from the calling
    state."""
    __slots__ = ('label', 'offset')

    def __init__(self, label=None, offset=None):
        self.label = label
        self.offset = offset


# ---------------------------------------------------------------------------------------------------- tokens
TOKEN = re.compile(r'''
    (?P<num>0[xX][0-9a-fA-F]+|\d+\.\d*(?:[eE][-+]?\d+)?|\.\d+|\d+)[fFuUlL]*
  | (?P<str>"(?:[^"\\]|\\.)*")
  | (?P<name>'(?:[^'\\]|\\.)*')
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op>~==|<<=|>>=|>>>|\.\.|::|==|!=|<=|>=|&&|\|\||<<|>>|\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|[-+*/%<>=!~&|^?:;,.(){}\[\]])
''', re.X)


_TOKENS = {}


def tokenize(text):
    if text not in _TOKENS:
        _TOKENS[text] = _tokenize(text)
    return _TOKENS[text]


def _tokenize(text):
    out = []
    pos, n = 0, len(text)
    while pos < n:
        if text[pos].isspace():
            pos += 1
            continue
        m = TOKEN.match(text, pos)
        if not m:
            raise Bail('token at %r' % text[pos:pos + 20])
        kind = m.lastgroup
        val = m.group(0)
        if kind == 'num':
            v = m.group('num')
            val = int(v, 16) if v.lower().startswith('0x') else (float(v) if ('.' in v or 'e' in v.lower()) else int(v))
        elif kind == 'str':
            val = bytes(val[1:-1], 'latin-1').decode('unicode_escape', errors='replace')
        elif kind == 'name':
            val = val[1:-1]
        out.append((kind, val))
        pos = m.end()
    out.append(('eof', None))
    return out


# ---------------------------------------------------------------------------------------------------- model
MAGAZINES = Path(__file__).resolve().parent.parent / 'pda_magazines.txt'


GIVE = re.compile(r'(?i)\b(?:a_)?(?:giveinventory|setinventory)\s*\(\s*"([^"]+)"')
QUOTED = re.compile(r'"([^"]+)"')


def refilled(G, k):
    """Lower-case items the states of k's reload labels give: its magazines, wherever it keeps them (Golden Souls'
    OaU_Shot, an Ammo no weapon names). The walk follows every link and every label an action names; a charge
    counter (BlooM's ThrowPower) is given while a button is held, never by a reload."""
    out = set()
    todo = []
    for a in G.ancestors(k):
        for lab in a.labels:
            if 'reload' in lab:
                got = G.find_label(k, lab)
                if got:
                    todo.append(got)
    seen = set()
    while todo and len(seen) < 3000:
        s = todo.pop()
        o, i = s
        key = (o.name.lower(), i)
        if key in seen or i < 0 or i >= len(o.states):
            continue
        seen.add(key)
        st = o.states[i]
        code = st.action + '(' + st.args + ')' + st.block
        out.update(m.group(1).lower() for m in GIVE.finditer(code))
        for m in QUOTED.finditer(st.args + st.block):
            got = G.find_label(k, m.group(1)) if '::' not in m.group(1) else None
            if got:
                todo.append(got)
        nxt = G.next_of(o, i)
        if nxt:
            todo.append(nxt)
    # A flag a reload passes on its way (Brutal Wolfenstein's kick sets IsKickingIn3rdPerson) holds one.
    mags = set()
    for low in out:
        c = G.get(low)
        try:
            if c and int(G.prop(c, 'inventory.maxamount') or 1) > 1:
                mags.add(low)
        except ValueError:
            pass
    return mags


def weapon_ammo(G):
    """Lower-case classes every model player carries rounds of: what some weapon fires (Weapon.AmmoType1/2) and
    pda_magazines.txt's magazines and reserves. An Ammo class no weapon names can be a flag kept in an ammo slot
    (Ashes' lightlit: the lantern is lit) or a charge counter (BlooM's ThrowPowerBig: full means the dynamite blows
    up in hand); a weapon's own magazines come from `refilled`."""
    if getattr(G, '_weapon_ammo', None) is None:
        out = set()
        for k in G.classes.values():
            for key in ('weapon.ammotype1', 'weapon.ammotype2'):
                v = k.props.get(key)
                if v:
                    out.add(v.lower())
        if MAGAZINES.exists():
            for line in MAGAZINES.read_text(encoding='utf-8').splitlines():
                f = line.split(';')
                if line.startswith('#') or len(f) < 3:
                    continue
                out.update(x.lower() for x in f[1:3] if x)
        G._weapon_ammo = out
    return G._weapon_ammo


class Model:
    # The model player's own fields, as a fresh pawn has them (PlayerPawn Health 100, player.zs); a weapon reads its
    # owner's health bare in an action (Trailblazer's Macheterang `A_JumpIf(Health <= 75, 1)`).
    PAWN = {'health': 100}
    PAWN_PATHS = ('self.health', 'player.health', 'player.mo.health', 'invoker.owner.health', 'owner.health')

    def __init__(self, G, cvars, runner, reload):
        self.G = G
        self.cvars = cvars
        self.runner = runner
        self.reload = reload
        self.ammo = weapon_ammo(G) | refilled(G, runner)
        self.inv = None         # lower-case class -> count as a simulator's actions set it; None reads the model alone

    def max_of(self, k):
        v = self.G.prop(k, 'inventory.maxamount')
        try:
            return int(v)
        except (TypeError, ValueError):
            return 1

    def count(self, item):
        """How many of `item` the model player carries."""
        if not isinstance(item, str) or not item:
            return 0
        low = item.lower()
        k = self.G.get(low)
        if k is None:
            return 0
        if self.inv is not None and low in self.inv:
            return self.inv[low]
        if low == self.runner.name.lower():
            return 1
        if low in self.ammo:
            mx = max(1, self.max_of(k))
            return mx - 1 if self.reload else mx
        return 0

    def item_max(self, item):
        k = self.G.get(item) if isinstance(item, str) else None
        return max(1, self.max_of(k)) if k else 1

    def cvar(self, name):
        if not isinstance(name, str):
            return 0
        return self.cvars.get(name.lower(), 0)


# ---------------------------------------------------------------------------------------------------- interpreter
BUILTIN_NONE = {
    'a_jumpifnoammo', 'a_jumpifcloser', 'a_jumpiftargetinlos', 'a_jumpifinTargetlos', 'a_jumpifhealthlower',
    'a_jumpiftracercloser', 'a_jumpifmastercloser', 'a_jumpifintargetinventory', 'a_jumpiftargetinsidemeleerange',
    'a_jumpiftargetoutsidemeleerange', 'a_checkflag', 'a_checkfloor', 'a_checkceiling', 'a_checkproximity',
    'a_checksight', 'a_checksightorrange', 'a_checkrange', 'a_checkspecies', 'a_checkblock', 'a_checklof',
    'a_refire', 'a_clearrefire', 'a_checkreload', 'a_jumpifarmortype', 'a_checkplayerdone',
}


BUDGET = 20000      # tokens one jump may read, helpers included; past it the jump is not taken
JUMP_SURE = 240     # A_Jump chance (of 256) the walk takes


class Interp:
    def __init__(self, model, functions, depth=0, budget=None, sim=None):
        self.m = model
        self.functions = functions
        self.depth = depth
        self.budget = budget if budget is not None else [BUDGET]
        self.sim = sim          # a psprites.Sim: the calling layer's actions act on it

    # -- entry points
    def action(self, name, args_text):
        """What a state's action `name(args)` returns: a Target or None."""
        self.budget[0] = BUDGET
        args = self.parse_args(args_text)
        got = self.call(name, args)
        return got if isinstance(got, Target) else None

    def block(self, code):
        self.budget[0] = BUDGET
        toks = tokenize(code)
        self.toks, self.i = toks, 0
        self.locals = {}
        try:
            while self.peek()[0] != 'eof':
                self.progress(self.statement)
        except _Return as r:
            return r.value if isinstance(r.value, Target) else None
        except _Break:
            return None
        return None

    def evaluate(self, text):
        """The value of an expression's source text, with this interpreter's simulator and no locals."""
        save = (getattr(self, 'toks', None), getattr(self, 'i', 0), getattr(self, 'locals', {}))
        try:
            self.toks, self.i, self.locals = tokenize(text), 0, {}
            return self.expr()
        finally:
            self.toks, self.i, self.locals = save

    # -- token helpers
    def peek(self, k=0):
        return self.toks[min(self.i + k, len(self.toks) - 1)]

    def next(self):
        self.budget[0] -= 1
        if self.budget[0] < 0:
            raise Bail('budget')
        t = self.toks[min(self.i, len(self.toks) - 1)]
        self.i += 1
        return t

    def accept(self, val):
        t = self.peek()
        if t[0] in ('op', 'id') and (t[1] == val or (t[0] == 'id' and t[1].lower() == val)):
            self.i += 1
            return True
        return False

    def expect(self, val):
        if not self.accept(val):
            raise Bail('expected %s got %r' % (val, self.peek()))

    def parse_args(self, text):
        """[(name or None, value)] of an action's argument text, evaluated with no locals."""
        if not text.strip():
            return []
        self.toks, self.i, self.locals = tokenize(text), 0, {}
        return self.arglist(end='eof')

    def arglist(self, end=')'):
        out = []
        while True:
            t = self.peek()
            if (end == 'eof' and t[0] == 'eof') or (t[0] == 'op' and t[1] == end):
                break
            name = None
            if t[0] == 'id' and self.peek(1) == ('op', ':') and self.peek(2) != ('op', ':'):
                name = t[1].lower()
                self.i += 2
            out.append((name, self.expr()))
            if not self.accept(','):
                break
        return out

    # -- statements
    def progress(self, stmt, *args):
        """Runs one statement; a statement that reads nothing (one skipped up to a stray `)`) bails, where the loop
        reading statements would spin forever (Russian Overkill's Violator)."""
        at = self.i
        stmt(*args)
        if self.i == at:
            raise Bail('statement at %r' % (self.peek(),))

    def statement(self, run=True):
        t = self.peek()
        if t == ('op', '{'):
            self.next()
            while self.peek() != ('op', '}'):
                if self.peek()[0] == 'eof':
                    raise Bail('eof in block')
                self.progress(self.statement, run)
            self.next()
            return
        if t == ('op', ';'):
            self.next()
            return
        if t[0] == 'id':
            w = t[1].lower()
            if w == 'if':
                self.next()
                self.expect('(')
                cond = self.expr() if run else None
                if not run:
                    self.skip_expr()
                self.expect(')')
                take = run and truthy(cond)
                self.statement(run and take)
                if self.accept('else'):
                    self.statement(run and not take)
                return
            if w == 'return':
                self.next()
                val = None
                if self.peek() != ('op', ';'):
                    val = self.expr() if run else self.skip_expr()
                self.accept(';')
                if run:
                    raise _Return(val)
                return
            if self.sim is not None and w in ('for', 'while', 'foreach', 'do'):
                self.skip_loop(w, run)
                return
            if self.sim is not None and w == 'switch':
                self.switch(run)
                return
            if self.sim is not None and w in ('break', 'continue'):
                self.next()
                self.accept(';')
                if run:
                    raise _Break()
                return
            if w in ('for', 'while', 'do', 'switch', 'foreach', 'break', 'continue', 'goto'):
                if run:
                    raise Bail(w)
                self.skip_statement()
                return
            if w == 'let' or (self.peek(1)[0] == 'id' and self.peek(2) in (('op', '='), ('op', ';'), ('op', ','))) \
                    or (w == 'class' and self.peek(1) == ('op', '<')):
                self.declaration(run)
                return
        if run:
            self.expr()
        else:
            self.skip_expr()
        self.accept(';')

    def skip_loop(self, w, run):
        """A loop under the simulator: skipped, its side effects lost; one whose body can return bails, since its
        result would decide the jump."""
        self.next()
        if w != 'do':
            self.expect('(')
            self.skip_parens()
        start = self.i
        self.skip_statement()
        if w == 'do' and self.accept('while'):
            self.expect('(')
            self.skip_parens()
            self.accept(';')
        if run and any(t[0] == 'id' and t[1].lower() == 'return' for t in self.toks[start:self.i]):
            raise Bail(w)

    def skip_parens(self):
        """Past the `)` that closes an already-opened `(`."""
        depth = 1
        while depth:
            t = self.next()
            if t[0] == 'eof':
                raise Bail('eof in parens')
            if t == ('op', '('):
                depth += 1
            elif t == ('op', ')'):
                depth -= 1

    def switch(self, run):
        """switch (value) { case X: ... } with fall-through and break; case values are evaluated in order."""
        self.next()
        self.expect('(')
        val = self.expr() if run else self.skip_expr()
        self.expect(')')
        if not run:
            self.skip_statement()
            return
        self.expect('{')
        cases, depth, j = [], 0, self.i
        while True:
            t = self.toks[min(j, len(self.toks) - 1)]
            if t[0] == 'eof':
                raise Bail('eof in switch')
            if t == ('op', '{'):
                depth += 1
            elif t == ('op', '}'):
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0 and t[0] == 'id' and t[1].lower() == 'case':
                self.i = j + 1
                v = self.expr()
                self.expect(':')
                cases.append((v, self.i))
                j = self.i
                continue
            elif depth == 0 and t[0] == 'id' and t[1].lower() == 'default' and self.toks[j + 1] == ('op', ':'):
                cases.append((_DEFAULT, j + 2))
            j += 1
        end = j
        at = next((pos for v, pos in cases if v is not _DEFAULT and arith('==', val, v)), None)
        if at is None:
            at = next((pos for v, pos in cases if v is _DEFAULT), None)
        if at is not None:
            self.i = at
            try:
                while self.i < end:
                    t = self.peek()
                    if t[0] == 'id' and t[1].lower() == 'case':
                        self.next()
                        self.skip_expr()
                        self.expect(':')
                        continue
                    if t[0] == 'id' and t[1].lower() == 'default' and self.peek(1) == ('op', ':'):
                        self.i += 2
                        continue
                    self.progress(self.statement)
            except _Break:
                pass
        self.i = end + 1

    def declaration(self, run):
        # skip the type: words, <...>, [] until NAME followed by = ; ,
        while True:
            t = self.peek()
            if t[0] == 'id' and self.peek(1) in (('op', '='), ('op', ';'), ('op', ',')):
                break
            if t[0] == 'eof':
                raise Bail('declaration')
            self.next()
        while True:
            name = self.next()[1].lower()
            val = 0
            if self.accept('='):
                val = self.expr() if run else self.skip_expr()
            if run:
                self.locals[name] = val
            if not self.accept(','):
                break
        self.accept(';')

    def skip_statement(self):
        depth = 0
        while True:
            t = self.next()
            if t[0] == 'eof':
                return
            if t == ('op', '{'):
                depth += 1
            elif t == ('op', '}'):
                depth -= 1
                if depth <= 0:
                    return
            elif t == ('op', ';') and depth == 0:
                return

    def skip_expr(self):
        depth = 0
        while True:
            t = self.peek()
            if t[0] == 'eof':
                return None
            if t[0] == 'op' and t[1] in '([{':
                depth += 1
            elif t[0] == 'op' and t[1] in ')]}':
                if depth == 0:
                    return None
                depth -= 1
            elif t == ('op', ';') and depth == 0:
                return None
            elif t == ('op', ',') and depth == 0:
                return None
            self.next()

    # -- expressions (C precedence)
    def expr(self):
        return self.assign()

    ASSIGN_OPS = ('=', '+=', '-=', '*=', '/=', '|=', '&=', '^=', '<<=', '>>=')

    def assign(self):
        start = self.i
        t = self.peek()
        if self.sim is not None and self.writes_member():
            return self.member_write()
        if t[0] == 'id' and self.peek(1)[0] == 'op' and self.peek(1)[1] in ('=', '+=', '-=', '*=', '/=', '|=', '&='):
            name = t[1].lower()
            op = self.peek(1)[1]
            self.i += 2
            val = self.assign()
            if name in self.locals:
                cur = self.locals[name]
                self.locals[name] = val if op == '=' else arith(op[0], cur, val)
            return val
        self.i = start
        return self.ternary()

    def tok(self, j):
        return self.toks[min(j, len(self.toks) - 1)]

    def writes_member(self):
        """True when the tokens ahead are `a.b[c].d OP ...` or `a.b++`: a write to a member or an element."""
        j = self.i
        if self.tok(j) in (('op', '++'), ('op', '--')):
            j += 1
        if self.tok(j)[0] != 'id':
            return False
        j += 1
        dotted = False
        while True:
            t = self.tok(j)
            if t == ('op', '.') and self.tok(j + 1)[0] == 'id':
                j += 2
                dotted = True
            elif t == ('op', '['):
                depth = 0
                while True:
                    u = self.tok(j)
                    if u[0] == 'eof':
                        return False
                    if u == ('op', '['):
                        depth += 1
                    elif u == ('op', ']'):
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                j += 1
                dotted = True
            elif t == ('op', '('):
                depth = 0
                while True:
                    u = self.tok(j)
                    if u[0] == 'eof':
                        return False
                    if u == ('op', '('):
                        depth += 1
                    elif u == ('op', ')'):
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                j += 1
                if self.tok(j) != ('op', '.'):
                    return False
            else:
                break
        t = self.tok(j)
        if self.tok(self.i) in (('op', '++'), ('op', '--')):
            return dotted
        return dotted and t[0] == 'op' and (t[1] in self.ASSIGN_OPS or t[1] in ('++', '--'))

    def member_write(self):
        """Applies `a.b.c OP value` under the simulator: psprite fields (psprites.PSpriteRef), invoker fields; any
        other target is evaluated and dropped."""
        pre = None
        if self.peek() in (('op', '++'), ('op', '--')):
            pre = self.next()[1]
        lv = self.postfix(lvalue=True, last=pre is not None)
        op = pre[0] + '=' if pre else self.next()[1]
        if op in ('++', '--'):
            op = op[0] + '='
            val = 1
        elif pre:
            val = 1
        else:
            val = self.assign()
        if isinstance(lv, _LValue):
            cur = self.sim.read(lv.base, lv.path, lv.name)
            new = val if op == '=' else arith(op[:-1], cur, val)
            self.sim.write(lv.base, lv.path, lv.name, new)
            return new
        return val

    def ternary(self):
        c = self.binary(0)
        if self.accept('?'):
            a = self.assign()
            self.expect(':')
            b = self.assign()
            return a if truthy(c) else b
        return c

    LEVELS = [('||',), ('&&',), ('|',), ('^',), ('&',), ('==', '!=', '~=='), ('<', '<=', '>', '>='), ('<<', '>>', '>>>'),
              ('+', '-'), ('*', '/', '%')]

    def binary(self, level):
        if level >= len(self.LEVELS):
            return self.unary()
        left = self.binary(level + 1)
        while True:
            t = self.peek()
            if self.sim is not None and level == 6 and t[0] == 'id' and t[1].lower() == 'is':
                self.next()
                self.unary()
                left = 0
                continue
            if t[0] == 'op' and t[1] in self.LEVELS[level]:
                self.next()
                if t[1] == '||':
                    right = self.binary(level + 1)
                    left = 1 if (truthy(left) or truthy(right)) else 0
                elif t[1] == '&&':
                    right = self.binary(level + 1)
                    left = 1 if (truthy(left) and truthy(right)) else 0
                else:
                    right = self.binary(level + 1)
                    left = arith(t[1], left, right)
            else:
                return left

    def unary(self):
        t = self.peek()
        if t[0] == 'op' and t[1] in ('!', '-', '+', '~'):
            self.next()
            v = self.unary()
            if t[1] == '!':
                return 0 if truthy(v) else 1
            if t[1] == '-':
                return -num(v)
            if t[1] == '~':
                return ~int(num(v))
            return v
        if t[0] == 'op' and t[1] in ('++', '--'):
            self.next()
            return self.unary()
        # cast: (int) x
        if t == ('op', '(') and self.peek(1)[0] == 'id' and self.peek(1)[1].lower() in ('int', 'double', 'float', 'bool') \
                and self.peek(2) == ('op', ')'):
            self.i += 3
            return self.unary()
        return self.postfix()

    def postfix(self, lvalue=False, last=False):
        """A primary and its members, calls and elements. `lvalue` stops at the member an assignment writes (with
        `last`, the chain's final member: a prefix ++) and returns it as an _LValue."""
        v, path = self.primary()
        while True:
            t = self.peek()
            if t == ('op', '.'):
                self.next()
                member = self.next()[1]
                after = self.peek()
                if lvalue and after[0] in ('op', 'eof') and (after[1] in self.ASSIGN_OPS or after[1] in ('++', '--')
                                                            or (last and after[1] not in ('.', '(', '['))):
                    return _LValue(v, path, str(member).lower())
                path = (path + '.' + str(member).lower()) if path else None
                v = self.member(path, v, str(member).lower())
                if self.peek() == ('op', '('):
                    self.next()
                    args = self.arglist()
                    self.expect(')')
                    v = self.method(path, v, args, str(member).lower())
            elif t == ('op', '['):
                self.next()
                self.expr()
                self.expect(']')
                v = 0
                if lvalue and self.peek()[0] == 'op' and (self.peek()[1] in self.ASSIGN_OPS
                                                          or self.peek()[1] in ('++', '--')):
                    return None
            elif t[0] == 'op' and t[1] in ('++', '--'):
                self.next()
            else:
                return v

    def primary(self):
        t = self.next()
        if t[0] in ('num', 'str', 'name'):
            return t[1], None
        if t == ('op', '('):
            v = self.expr()
            if self.sim is not None and self.peek() == ('op', ','):
                # A vector literal, (x, y) or (x, y, z).
                parts = [v]
                while self.accept(','):
                    parts.append(self.expr())
                self.expect(')')
                return Vec(*parts[:3]), None
            self.expect(')')
            return v, None
        if t[0] == 'id':
            name = t[1]
            low = name.lower()
            if low in ('true',):
                return 1, None
            if low in ('false', 'null', 'none'):
                return None if low != 'false' else 0, None
            if self.peek() == ('op', '::'):
                self.next()
                name = self.next()[1]
                low = name.lower()
            if self.sim is not None and self.peek() == ('op', '[') and self.peek(1)[0] == 'id' \
                    and self.peek(2) == ('op', ']') and self.peek(3) == ('op', '('):
                self.i += 3         # random[sfx](...): the named stream changes nothing here
            if self.peek() == ('op', '('):
                self.next()
                args = self.arglist()
                self.expect(')')
                return self.call(low, args), None
            if low in self.locals:
                return self.locals[low], None
            if self.sim is not None:
                got = self.sim.name(low)
                if got is not None:
                    return got, low
            return Model.PAWN.get(low, 0), low
        raise Bail('primary %r' % (t,))

    def member(self, path, v, name=None):
        if isinstance(v, tuple) and v[0] == 'cvar':
            return v
        if self.sim is not None:
            got = self.sim.member(path, v, name)
            if got is not None:
                return got
        if path in Model.PAWN_PATHS:
            return Model.PAWN['health']
        if path in ('invoker.ammo1', 'self.ammo1'):
            return ('ammo', self.m.G.prop(self.m.runner, 'weapon.ammotype1'))
        if path in ('invoker.ammo2', 'self.ammo2'):
            return ('ammo', self.m.G.prop(self.m.runner, 'weapon.ammotype2'))
        if path and path.endswith('.amount') and isinstance(v, tuple) and v[0] == 'ammo':
            return self.m.count(v[1])
        if isinstance(v, tuple) and v[0] == 'ammo' and path and path.endswith('.amount'):
            return self.m.count(v[1])
        return 0

    def method(self, path, v, args, name=None):
        p = path or ''
        if self.sim is not None:
            got = self.sim.method(self, p, v, args, name)
            if got is not None:
                return got
        if p.endswith('.getint') or p.endswith('.getfloat') or p.endswith('.getbool') or p.endswith('.getstring'):
            return v[1] if isinstance(v, tuple) and v[0] == 'cvar' else 0
        if p.endswith('.countinv'):
            return self.m.count(argval(args, 0))
        if p.endswith('.findinventory'):
            return 1 if self.m.count(argval(args, 0)) > 0 else None
        if p.startswith('cvar.') and (p.endswith('.getcvar') or p.endswith('.findcvar')):
            return ('cvar', self.m.cvar(argval(args, 0)))
        return 0

    # -- calls
    def call(self, low, args):
        m = self.m
        if self.sim is not None:
            got = self.sim.call(self, low, args)
            if got is not None:
                return got
        if low in ('resolvestate', 'state'):
            return target_of(argval(args, 0))
        if low == 'countinv':
            return m.count(argval(args, 0))
        if low == 'findinventory':
            return 1 if m.count(argval(args, 0)) > 0 else None
        if low in ('getcvar', 'getcvarstring'):
            return m.cvar(argval(args, 0))
        if low in ('random', 'frandom', 'random2', 'frandompick', 'randompick'):
            v = argval(args, 0)
            return v if isinstance(v, (int, float)) else 0
        if low == 'a_jumpifinventory':
            item, amount, label = argval(args, 0), num(argval(args, 1)), argval(args, 2)
            ptr = argval(args, 3)
            if ptr not in (None, 0):
                return None
            have = m.count(item)
            if have <= 0:
                return None
            if amount > 0:
                return target_of(label) if have >= amount else None
            return target_of(label) if have >= m.item_max(item) else None
        if low == 'a_jumpif':
            return target_of(argval(args, 1)) if truthy(argval(args, 0)) else None
        if low == 'a_jump':
            chance = num(argval(args, 0))
            if chance >= JUMP_SURE and len(args) > 1:
                return target_of(args[1][1])
            return None
        if low in BUILTIN_NONE:
            return None
        fn = self.functions(low)
        # A void function returns no state and decides no condition; its side effects are the playsim's, which only
        # a simulator keeps (the overlays a helper starts: Painslayer's DrawRifleOverlays).
        if fn is not None and (fn[2] != 'void' or self.sim is not None) and self.depth < 6:
            params, body, _ret = fn
            sub = Interp(m, self.functions, self.depth + 1, self.budget, self.sim)
            sub.toks, sub.i = tokenize(body), 0
            sub.locals = bind(params, args, sub if self.sim is not None else None)
            try:
                while sub.peek()[0] != 'eof':
                    sub.progress(sub.statement)
            except _Return as r:
                return r.value
            except _Break:
                return None
            except Bail:
                if fn[2] != 'void':
                    raise
            return None
        return 0


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class _Break(Exception):
    pass


_DEFAULT = object()     # a switch's default label


class _LValue:
    """The target of a member write: the object it belongs to, its dotted path and the member's name."""
    __slots__ = ('base', 'path', 'name')

    def __init__(self, base, path, name):
        self.base = base
        self.path = path
        self.name = name


class SimValue:
    """A value only a simulator makes (an object reference, a vector): equal only to itself."""
    __slots__ = ()


class Vec(SimValue):
    """A vector value under the simulator: (x, y[, z])."""
    __slots__ = ('x', 'y', 'z')

    def __init__(self, x=0, y=0, z=0):
        self.x, self.y, self.z = x, y, z


def target_of(v):
    if isinstance(v, Target):
        return v
    if v is None or v == 0 and not isinstance(v, str):
        return None
    if isinstance(v, str):
        if v.lower() in ('', 'null', 'none'):
            return None
        return Target(label=v)
    if isinstance(v, int) and v > 0:
        return Target(offset=v)
    return None


def bind(params, args, evaluator=None):
    """Locals of a call: defaults, then positional, then named arguments. With an `evaluator` (an Interp under a
    simulator) a default is evaluated from its source text, so an enum default reads its value."""
    out = {}
    pos = 0
    for name, default, raw in params:
        out[name] = default
        if evaluator is not None and raw:
            try:
                out[name] = evaluator.evaluate(raw)
            except (Bail, RecursionError, IndexError):
                pass
    named = {n: v for n, v in args if n}
    for n, v in args:
        if n:
            continue
        if pos < len(params):
            out[params[pos][0]] = v
        pos += 1
    for n, v in named.items():
        out[n] = v
    return out


def argval(args, i):
    if i < len(args):
        return args[i][1]
    return None


def num(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return v
    return 0


def truthy(v):
    if v is None:
        return False
    if isinstance(v, Target):
        return True
    if isinstance(v, str):
        return len(v) > 0
    if isinstance(v, tuple):
        return True
    return v != 0


def arith(op, a, b):
    if op in ('==', '!=') and (isinstance(a, SimValue) or isinstance(b, SimValue)):
        same = a is b
        return 1 if (same if op == '==' else not same) else 0
    if op in ('==', '!='):
        same = (a == b) or (num(a) == num(b) and not isinstance(a, str) and not isinstance(b, str))
        return 1 if (same if op == '==' else not same) else 0
    if op == '~==':
        return 1 if str(a).lower() == str(b).lower() else 0
    x, y = num(a), num(b)
    try:
        if op == '<':
            return 1 if x < y else 0
        if op == '<=':
            return 1 if x <= y else 0
        if op == '>':
            return 1 if x > y else 0
        if op == '>=':
            return 1 if x >= y else 0
        if op == '+':
            return x + y
        if op == '-':
            return x - y
        if op == '*':
            return x * y
        if op == '/':
            return (x / y if isinstance(x, float) or isinstance(y, float) else int(x / y)) if y else 0
        if op == '%':
            return x % y if y else 0
        if op == '&':
            return int(x) & int(y)
        if op == '|':
            return int(x) | int(y)
        if op == '^':
            return int(x) ^ int(y)
        if op == '<<':
            return int(x) << int(y)
        if op in ('>>', '>>>'):
            return int(x) >> int(y)
    except (OverflowError, ValueError):
        return 0
    return 0


# ---------------------------------------------------------------------------------------------------- functions
FUNC_HEAD = re.compile(r'(?is)\b(?:action\s+)?(?:(?:static|virtual|override|final|clearscope|play|ui|private|protected|'
                       r'native)\s+)*(state|void|bool|int|double|float)\s+(\w+)\s*\(([^()]*)\)\s*(?:const\s*)?\{')


def function_index(G):
    """Per class (lower name): {function (lower): (params, body, return type)} for the ZScript functions it
    defines."""
    out = {}
    for low, k in G.classes.items():
        if not k.zs or k.origin.startswith(ENGINE_ARCHIVE):
            continue
        fns = {}
        for m in FUNC_HEAD.finditer(k.body):
            ret = m.group(1).lower()
            name = m.group(2).lower()
            params = []
            for p in m.group(3).split(','):
                p = p.strip()
                if not p:
                    continue
                default = None
                raw = ''
                if '=' in p:
                    p, d = p.split('=', 1)
                    d = d.strip()
                    raw = d
                    try:
                        default = tokenize(d)[0][1]
                    except Bail:
                        default = None
                    if isinstance(default, str) and default.lower() == 'null':
                        default = None
                words = p.split()
                if words:
                    params.append((words[-1].lower(), default, raw))
            i = m.end() - 1
            depth, j = 0, i
            while j < len(k.body):
                c = k.body[j]
                if c == '"':
                    j += 1
                    while j < len(k.body) and k.body[j] != '"':
                        j += 2 if k.body[j] == '\\' else 1
                elif c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            fns.setdefault(name, (params, k.body[i + 1:j], ret))
        if fns:
            out[low] = fns
    return out


def cvar_defaults(game, arcs):
    """Lower-case cvar name -> default value from the game's CVARINFO lumps (later archives override)."""
    out = {}
    decl = re.compile(r'(?im)^\s*(?:(?:server|user|nosave|noarchive|cheat|latch|handlerclass\s*\(\s*"[^"]*"\s*\))\s+)*'
                      r'(int|float|bool|string|color)\s+(\w+)\s*(?:=\s*("[^"]*"|[^;\s]+))?\s*;')
    for a in arcs:
        for label, short, reader in a.get('#roots', []):
            if short != 'cvarinfo':
                continue
            text = reader().decode('latin-1')
            text = re.sub(r'//[^\n]*', '', text)
            for m in decl.finditer(text):
                kind, name, val = m.group(1).lower(), m.group(2).lower(), (m.group(3) or '')
                if kind == 'bool':
                    out[name] = 1 if val.lower() == 'true' or val == '1' else 0
                elif kind == 'int':
                    try:
                        out[name] = int(val, 0)
                    except ValueError:
                        out[name] = 0
                elif kind == 'float':
                    try:
                        out[name] = float(val)
                    except ValueError:
                        out[name] = 0.0
                else:
                    out[name] = val.strip('"')
    return out
