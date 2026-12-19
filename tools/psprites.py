"""A weapon's psprite layers tic by tic, as the engine runs them, for make_weapon_walks.py's layered IN HAND rows.

Guncaster, Painslayer's rifle, Trailblazer's twin guns and Russian Overkill's hands draw on overlay layers that
A_Overlay starts, often from anonymous functions that read the fire buttons; the weapon layer itself can be TNT1.
`Sim` keeps every layer the engine would: its state, tics, sprite and frame, offset, flags, scale, pivot, render style
and alpha. `tick` runs them in ascending layer order (PlayerPawn.TickPSprites, player.zs:507-544): a layer that changed
state this tic waits for the next one (DPSprite::SetState sets processPending, p_pspr.cpp:491), and after the layers the
weapon layer takes Fire, AltFire, Reload, Zoom or User1-4 where A_WeaponReady allowed it (CheckWeaponFire,
player.zs:438-469; P_CheckWeaponButtons, p_pspr.cpp:706-731). Actions run through state_jumps.Interp with this
simulator attached, under the loaded-gun Model; their layer is the one whose state runs them.

`idle` selects the weapon and ticks until the layers repeat: that cycle is the held idle. `step` holds a button from
the idle until some layer leaves it, then releases it, and records each tic until the layers are back in the idle.
A tic's `composite` is the layers that paint, in draw order (hw_weapon.cpp:707), each at its offset from the resting
weapon layer in the PDA's anchor space.
"""
import copy
import re

from state_jumps import Bail, Interp, SimValue, Target, Vec, argval, num, truthy

# Layers and the weapon's rest (constants.zs:791-796, 1046-1047).
PSP_STRIFEHANDS = -1
PSP_WEAPON = 1
PSP_FLASH = 1000
PSP_TARGETCENTER = 2147483647 - 2
WEAPONTOP = 32
WEAPONBOTTOM = 128

# PSPF_ (constants.zs:763-775); a weapon's new layer gets DEFAULT_FLAGS (p_pspr.cpp:218-219, 340).
PSPF_ADDWEAPON = 1 << 0
PSPF_ADDBOB = 1 << 1
PSPF_POWDOUBLE = 1 << 2
PSPF_CVARFAST = 1 << 3
PSPF_ALPHA = 1 << 4
PSPF_RENDERSTYLE = 1 << 5
PSPF_FLIP = 1 << 6
PSPF_FORCEALPHA = 1 << 7
PSPF_FORCESTYLE = 1 << 8
PSPF_MIRROR = 1 << 9
PSPF_PIVOTPERCENT = 1 << 11
DEFAULT_FLAGS = PSPF_ADDWEAPON | PSPF_ADDBOB | PSPF_POWDOUBLE | PSPF_CVARFAST | PSPF_PIVOTPERCENT

# WF_ (constants.zs:1195-1206): SetState on the weapon layer clears READY through USER4 (p_pspr.cpp:485-489).
WF_WEAPONREADY = 1 << 0
WF_WEAPONBOBBING = 1 << 1
WF_WEAPONREADYALT = 1 << 2
WF_WEAPONSWITCHOK = 1 << 3
WF_WEAPONRELOADOK = 1 << 5
WF_WEAPONZOOMOK = 1 << 6
WF_USER1OK = 1 << 8
WF_RESET = (WF_WEAPONREADY | WF_WEAPONREADYALT | WF_WEAPONBOBBING | WF_WEAPONSWITCHOK | WF_WEAPONRELOADOK
            | WF_WEAPONZOOMOK | (15 * WF_USER1OK))

# WRF_ (constants.zs:196-207).
WRF_NOBOB = 1
WRF_NOSWITCH = 2
WRF_NOPRIMARY = 4
WRF_NOSECONDARY = 8
WRF_NOFIRE = WRF_NOPRIMARY | WRF_NOSECONDARY
WRF_ALLOWRELOAD = 16
WRF_ALLOWZOOM = 32
WRF_ALLOWUSER1 = 128

# BT_ (constants.zs:825-856) and GetPlayerInput's numbers (constants.zs:799-823).
BT_ATTACK = 1 << 0
BT_ALTATTACK = 1 << 5
BT_RELOAD = 1 << 6
BT_ZOOM = 1 << 7
BT_USER1 = 1 << 21
INPUT_OLDBUTTONS, INPUT_BUTTONS, MODINPUT_OLDBUTTONS, MODINPUT_BUTTONS = 0, 1, 8, 9

# The buttons P_CheckWeaponButtons tries, in order (p_pspr.cpp:97-105).
BUTTON_CHECKS = ((WF_WEAPONZOOMOK, BT_ZOOM, 'Zoom'), (WF_WEAPONRELOADOK, BT_RELOAD, 'Reload'),
                 (WF_USER1OK, BT_USER1, 'User1'), (WF_USER1OK << 1, BT_USER1 << 1, 'User2'),
                 (WF_USER1OK << 2, BT_USER1 << 2, 'User3'), (WF_USER1OK << 3, BT_USER1 << 3, 'User4'))

# WOF_ (p_pspr.cpp:742-750).
WOF_KEEPX, WOF_KEEPY, WOF_ADD, WOF_ZEROY = 1, 2, 4, 32

# ERenderStyle (renderstyle.h:58-79): a native enum, so no script declares it. The additive ones draw additive.
STYLES = ('none', 'normal', 'fuzzy', 'soultrans', 'optfuzzy', 'stencil', 'translucent', 'add', 'shaded',
          'translucentstencil', 'shadow', 'subtract', 'addstencil', 'addshaded', 'multiply', 'inversemultiply',
          'colorblend', 'source', 'coloradd')
STYLE_NONE, STYLE_NORMAL = 0, 1
ADDITIVE = {STYLES.index(s) for s in ('add', 'addstencil', 'addshaded', 'coloradd')}

# The step buttons IN HAND plays, by the label BuildLoop gives the step.
STEP_BUTTONS = {'fire': BT_ATTACK, 'altfire': BT_ALTATTACK, 'reload': BT_RELOAD}

# The screen in anchor space: 320x200 with WEAPONTOP at 0, widened by a 16:9 view's margins (426.7 wide); weaponview.txt
# SCREEN_X0..Y1 is the PDA's copy.
SCREEN = (-53.4, -WEAPONTOP, 373.4, 200 - WEAPONTOP)

IDLE_MAX = 1050     # tics from Select within which the layers must repeat (30 s)
HOLD_MAX = 35       # tics a button is held before the step counts as one the weapon does not take
CHAIN_MAX = 2000    # states one SetState may pass; more is a 0-tic loop the engine would hang in
WALK_MAX = 400      # PDA_WeaponView's limits (weaponview.txt:19-21)
ONCE_MAX = 175
FRAMES_MAX = 150


def painted_x(bb, w, ox, dx, sx, mirror, flip):
    """(x0, x1) of a layer's painted pixels: alpha bounds `bb` in anchor space, width `w` and offset `ox` in scaled
    pixels, its anchor at `dx`, scale `sx`. PSPF_MIRROR reflects the layer's rect about x 160 and PSPF_FLIP flips the
    texture inside it (HUDSprite::GetWeaponRect, hw_weapon.cpp:519, :542-555)."""
    left, right = bb[0] + ox, bb[2] + ox
    if flip:
        left, right = w - right, w - left
    edge = 320 - dx - sx * (w - ox) if mirror else dx - sx * ox
    return edge + sx * left, edge + sx * right


# ---------------------------------------------------------------------------------------------------- constants
ENUM = re.compile(r'(?is)\benum\s+\w*\s*(?::\s*\w+\s*)?\{([^{}]*)\}')
CONST = re.compile(r'(?im)(?<![\w.])const\s+(\w+)\s*=\s*([^;]+);')


class _ConstEnv:
    """The simulator interface Interp needs to evaluate enum and const values: names only."""

    def __init__(self, values):
        self.values = values

    def name(self, low):
        return self.values.get(low)

    def member(self, path, v, name=None):
        return {'int.max': 2147483647, 'int.min': -2147483648, 'uint.max': 4294967295}.get(path)

    def method(self, interp, path, v, args, name=None):
        return None

    def call(self, interp, low, args):
        return None


def constants(G):
    """Lower-case name -> value of every enum member and const the game's ZScript declares, engine first; the
    first declaration of a name stands."""
    if getattr(G, '_constants', None) is not None:
        return G._constants
    values = {}
    env = _ConstEnv(values)
    interp = Interp(None, lambda name: None, sim=env)

    def value(text):
        try:
            return interp.evaluate(text)
        except Exception:       # a value the interpreter cannot read stays undeclared
            return None

    for _label, text, zs in G.scripts:
        if not zs:
            continue
        for m in ENUM.finditer(text):
            nxt = 0
            for item in m.group(1).split(','):
                item = item.strip()
                if not item:
                    continue
                name, _, expr = item.partition('=')
                name = name.strip().lower()
                if not re.match(r'^\w+$', name):
                    continue
                v = value(expr) if expr.strip() else nxt
                if not isinstance(v, (int, float)):
                    v = nxt
                values.setdefault(name, v)
                nxt = int(v) + 1
        for m in CONST.finditer(text):
            v = value(m.group(2))
            if v is not None:
                values.setdefault(m.group(1).lower(), v)
    G._constants = values
    return values


# ---------------------------------------------------------------------------------------------------- values
class _Obj(SimValue):
    """A pointer the simulator only needs to be non-null: player, self, invoker, owner."""
    __slots__ = ('what',)

    def __init__(self, what):
        self.what = what


PLAYER, SELF, INVOKER, OBJECT = _Obj('player'), _Obj('self'), _Obj('invoker'), _Obj('object')
CHAIN_OBJECTS = ('owner', 'player', 'mo', 'readyweapon', 'invoker', 'cmd', 'caller', 'target')


class PSpriteRef(SimValue):
    """A PSprite handle: FindPSprite / GetPSprite of a layer."""
    __slots__ = ('layer',)

    def __init__(self, layer):
        self.layer = layer


class _VecRef(SimValue):
    """A layer's scale or pivot, read or written by component."""
    __slots__ = ('layer', 'which')

    def __init__(self, layer, which):
        self.layer = layer
        self.which = which


class _Bound(SimValue):
    """A method of a PSprite handle (SetState)."""
    __slots__ = ('ref', 'name')

    def __init__(self, ref, name):
        self.ref = ref
        self.name = name


class _StateRef(SimValue):
    __slots__ = ('state',)

    def __init__(self, state):
        self.state = state


class Layer:
    """One DPSprite (p_pspr.cpp:166-220): a new layer shows sprite 0 (TNT1), at 0, 0, scale 1, style Normal."""
    __slots__ = ('id', 'state', 'tics', 'sprite', 'frame', 'x', 'y', 'flags', 'sx', 'sy', 'px', 'py', 'halign',
                 'valign', 'style', 'alpha', 'rot', 'pending', 'entry', 'dead')

    def __init__(self, lid):
        self.id = lid
        self.state = None
        self.tics = 0
        self.sprite = 'TNT1'
        self.frame = 0
        self.x = self.y = 0.0
        self.flags = DEFAULT_FLAGS
        self.sx = self.sy = 1.0
        self.px = self.py = 0.0
        self.halign = self.valign = 0
        self.style = STYLE_NORMAL
        self.alpha = 1.0
        self.rot = 0.0
        self.pending = True
        self.entry = ''         # the label this layer last entered by name
        self.dead = False

    def copy(self):
        o = Layer.__new__(Layer)
        for k in Layer.__slots__:
            setattr(o, k, getattr(self, k))
        return o


def arg(args, i, name, default=None):
    """A call's argument by name, else by position, else `default`."""
    for n, v in args:
        if n == name:
            return v
    if i < len(args) and args[i][0] is None:
        return args[i][1]
    return default


def fmt(v):
    """A coordinate or percent at one decimal, without a trailing .0."""
    r = round(float(v), 1)
    if r == int(r):
        return str(int(r))
    return '%.1f' % r


# ---------------------------------------------------------------------------------------------------- simulator
class Sim:
    def __init__(self, G, art, functions, consts, model, runner):
        self.G = G
        self.art = art
        self.functions = functions
        self.consts = consts
        self.m = model
        self.m.inv = {}
        self.runner = runner
        self.layers = {}
        self.wstate = 0
        self.buttons = self.old = self.prev = 0
        self.altfire = False
        self.refire = 0
        self.fields = {}
        self.callers = []
        self.painted = set()        # labels whose layers painted a recorded tic
        self.lowered = False

    def copy(self):
        o = copy.copy(self)
        o.m = copy.copy(self.m)
        o.m.inv = dict(self.m.inv)
        o.layers = {k: L.copy() for k, L in self.layers.items()}
        o.fields = dict(self.fields)
        o.callers = []
        o.painted = set(self.painted)
        return o

    # -- states
    def label(self, name, owner=None):
        """A state label as the weapon sees it (FStateLabelStorage, p_states.cpp:343-377); None for none."""
        if isinstance(name, Target):
            return self.label(name.label, owner) if name.label else None
        if not isinstance(name, str) or not name or name.lower() in ('null', 'none'):
            return None
        if '::' in name:
            return self.G.resolve_goto(owner or self.runner, name)
        return self.G.find_label(self.runner, name)

    def valid(self, s):
        return s is not None and 0 <= s[1] < len(s[0].states)

    def layer(self, lid):
        """FindPSprite; 0 is the calling layer (A_Overlay* with layer 0, p_pspr.cpp:812)."""
        if lid == 0 and self.callers:
            lid = self.callers[-1]
        L = self.layers.get(int(num(lid)))
        return L if L is not None and not L.dead else None

    def create(self, lid):
        """P_CreatePsprite: a new layer replaces one with its id (p_pspr.cpp:212-213)."""
        lid = int(num(lid))
        old = self.layers.get(lid)
        if old is not None:
            old.dead = True
        L = Layer(lid)
        self.layers[lid] = L
        return L

    def get_psprite(self, lid):
        L = self.layer(lid) if lid else None
        return L if L is not None else self.create(lid)

    def destroy(self, L):
        L.dead = True
        L.state = None
        if self.layers.get(L.id) is L:
            del self.layers[L.id]

    def set_state(self, L, s, entry=None):
        """DPSprite::SetState (p_pspr.cpp:483-590): 0-tic states pass in one call, each running its action; a
        returned state is jumped to in the same tic; a null state removes the layer."""
        if L.id == PSP_WEAPON:
            self.wstate &= ~WF_RESET
        L.pending = False
        if entry:
            L.entry = entry.label if isinstance(entry, Target) else entry
        n = 0
        while True:
            if not self.valid(s):
                self.destroy(L)
                return
            n += 1
            if n > CHAIN_MAX:
                raise Bail('0-tic loop')
            k, j = s
            st = k.states[j]
            L.state = s
            if st.sprite != '----':
                if st.frame >= 0:
                    L.frame = st.frame
                if st.sprite != '####':
                    L.sprite = st.sprite
            L.tics = st.tics
            if L.id != PSP_FLASH:
                if st.ox:
                    L.x = st.ox
                if st.oy:
                    L.y = st.oy
            if st.action or st.block:
                t = self.run(L, st)
                if L.dead or self.layers.get(L.id) is not L:
                    return
                if t is not None:
                    to = self.target(t, s)
                    if to is not None:
                        if t.label:
                            L.entry = t.label
                        s = to
                        L.tics = 0
                        continue
                if L.state is None:
                    self.destroy(L)
                    return
            s = self.G.next_of(*L.state)
            if L.tics != 0:
                return

    def target(self, t, s):
        """The state an action's returned Target names: a label as the weapon sees it, or an offset from the
        calling state's line."""
        if not isinstance(t, Target):
            return None
        if t.offset:
            k, j = s
            to = (k, k.states[j].first + t.offset)
            return to if self.valid(to) else None
        return self.label(t.label, s[0])

    def run(self, L, st):
        self.callers.append(L.id)
        try:
            it = Interp(self.m, self.functions, sim=self)
            t = it.block(st.block) if st.block else it.action(st.action, st.args)
        except (Bail, RecursionError, IndexError, ZeroDivisionError, OverflowError):
            t = None
        finally:
            self.callers.pop()
        return t

    # -- the tic
    def tick(self):
        """One P_PlayerThink of the layers (DPSprite::NewTick, then TickPSprites)."""
        self.old, self.prev = self.prev, self.buttons
        for L in self.layers.values():
            L.pending = True
        cur = None
        while True:
            ahead = [lid for lid in self.layers if cur is None or lid > cur]
            if not ahead:
                break
            cur = min(ahead)
            L = self.layers[cur]
            if L.pending and L.state is not None and L.tics != -1:
                L.tics -= 1
                if L.tics == 0:
                    self.set_state(L, self.G.next_of(*L.state))
        if self.wstate & (WF_WEAPONREADY | WF_WEAPONREADYALT):
            self.check_fire()
        self.check_buttons()

    def check_fire(self):
        if self.wstate & WF_WEAPONREADY and self.buttons & BT_ATTACK:
            s = (self.label('Hold') if self.refire else None) or self.label('Fire')
            self.altfire = False
            if s is not None:
                self.set_state(self.get_psprite(PSP_WEAPON), s, 'Fire')
        elif self.wstate & WF_WEAPONREADYALT and self.buttons & BT_ALTATTACK:
            if self.label('AltFire') is None:
                return
            s = (self.label('AltHold') if self.refire else None) or self.label('AltFire')
            self.altfire = True
            self.set_state(self.get_psprite(PSP_WEAPON), s, 'AltFire')

    def check_buttons(self):
        for flag, button, name in BUTTON_CHECKS:
            if self.wstate & flag and self.buttons & button:
                s = self.label(name)
                if s is not None:
                    self.set_state(self.get_psprite(PSP_WEAPON), s, name)
                    return

    # -- what a tic shows
    def tuple(self):
        """Which state each layer is in: a tic of the idle has one of the idle's tuples."""
        return tuple(sorted((lid, L.state[0].name.lower(), L.state[1]) for lid, L in self.layers.items()
                            if L.state is not None))

    def key(self):
        """Everything a later tic of the layers depends on but invoker fields and inventory (a counter there
        would keep the layers from ever repeating)."""
        return (self.wstate,) + tuple(
            (lid, L.state[0].name.lower(), L.state[1], L.tics, L.sprite, L.frame, round(L.x, 3), round(L.y, 3),
             L.flags, round(L.sx, 4), round(L.sy, 4), round(L.px, 4), round(L.py, 4), L.halign, L.valign, L.style,
             round(L.alpha, 3)) for lid, L in sorted(self.layers.items()) if L.state is not None)

    def composite(self):
        """The layers that paint, in draw order: (layer, lump, dx, dy, opts), dx/dy the layer's anchor from the
        resting weapon layer (hw_weapon.cpp:236-258: x, y plus the weapon layer's with PSPF_ADDWEAPON)."""
        wep = self.layers.get(PSP_WEAPON)
        wx, wy = (wep.x, wep.y) if wep is not None else (0.0, WEAPONTOP)
        out = []
        for lid in sorted(self.layers):
            L = self.layers[lid]
            # The flash layer A_GunFlash runs is left out, as IN HAND leaves it out of every weapon.
            if L.state is None or lid in (PSP_FLASH,) or lid >= PSP_TARGETCENTER or len(L.sprite) != 4 \
                    or not 0 <= L.frame < 29:
                continue
            lump = '%s%s0' % (L.sprite, chr(65 + L.frame))
            if not self.art.paints(lump):
                continue
            # DPSprite::GetRenderStyle (p_pspr.cpp:375-445) for a player drawn Normal at full alpha.
            style = L.style if L.flags & PSPF_RENDERSTYLE else STYLE_NORMAL
            alpha = L.alpha if L.flags & (PSPF_ALPHA | PSPF_FORCEALPHA) else 1.0
            if style == STYLE_NONE or alpha <= 0.004 or L.sx <= 0 or L.sy <= 0:
                continue
            add = lid != PSP_WEAPON and bool(L.flags & PSPF_ADDWEAPON)
            dx, dy = L.x + (wx if add else 0.0), L.y + (wy if add else 0.0) - WEAPONTOP
            mirror, flip = bool(L.flags & PSPF_MIRROR), bool(L.flags & PSPF_FLIP)
            if L.sx != 1 or L.sy != 1:
                dx, dy = self.scaled_anchor(L, lump, dx, dy, mirror, flip)
            if not self.on_screen(lump, dx, dy, L.sx, L.sy, mirror, flip):
                continue
            opts = ('m' if mirror else '') + ('f' if flip else '') + ('a' if style in ADDITIVE else '')
            if alpha < 0.995:
                opts += 't' + fmt(alpha * 100)
            if L.sx != 1 or L.sy != 1:
                opts += 's' + fmt(L.sx * 100) + ('' if abs(L.sx - L.sy) < 1e-6 else '/' + fmt(L.sy * 100))
            out.append((lid, lump, fmt(dx), fmt(dy), opts))
            if L.entry:
                self.painted.add(L.entry)
        return tuple(out)

    def on_screen(self, lump, dx, dy, sx, sy, mirror, flip):
        """False when the lump's painted pixels fall wholly outside SCREEN (Guncaster parks its kick's feet at
        y 200)."""
        b, g = self.art.bounds(lump), self.art.geometry(lump)
        if not b or not g:
            return True
        x0, x1 = painted_x(b, g[0], g[2], dx, sx, mirror, flip)
        y0, y1 = dy + sy * b[1], dy + sy * b[3]
        return x1 > SCREEN[0] and x0 < SCREEN[2] and y1 > SCREEN[1] and y0 < SCREEN[3]

    def scaled_anchor(self, L, lump, dx, dy, mirror, flip):
        """The anchor a row gives a scaled layer: the PDA scales it about its own anchor, the engine about a corner
        of its rect set by HAlign/VAlign plus the pivot (HUDSprite::GetWeaponRect, hw_weapon.cpp:519-627)."""
        g = self.art.geometry(lump)
        if not g:
            return dx, dy
        w, h, ox, oy = g
        x1 = (320 - (dx - ox + w)) if mirror else (dx - ox)
        y1 = dy - oy
        ax = (0.0, 0.5, 1.0)[min(max(L.halign, 0), 2)]
        ay = (0.0, 0.5, 1.0)[min(max(L.valign, 0), 2)]
        px = -L.px if flip else L.px
        if flip:
            ax = 1 - ax
        if L.flags & PSPF_PIVOTPERCENT:
            cx, cy = x1 + w * (ax + px), y1 + h * (ay + L.py)
        else:
            cx, cy = x1 + w * ax + px, y1 + h * ay + L.py
        a0 = (320 - dx) if mirror else dx
        anchor_x = cx * (1 - L.sx) + L.sx * a0
        anchor_y = cy * (1 - L.sy) + L.sy * dy
        return ((320 - anchor_x) if mirror else anchor_x), anchor_y

    # -- the interpreter's hooks
    def name(self, low):
        if low in self.consts:
            return self.consts[low]
        if low in ('player', 'owner'):
            return PLAYER
        if low == 'self':
            return SELF
        if low == 'invoker':
            return INVOKER
        if low in self.m.cvars:
            return self.m.cvars[low]
        return None

    def member(self, path, v, name=None):
        p = path or ''
        name = name or p.rsplit('.', 1)[-1]
        if isinstance(v, PSpriteRef):
            return self.psp_read(v.layer, name)
        if isinstance(v, _VecRef):
            L = self.layer(v.layer)
            if L is None:
                return 0
            return {('scale', 'x'): L.sx, ('scale', 'y'): L.sy, ('pivot', 'x'): L.px,
                    ('pivot', 'y'): L.py}.get((v.which, name), 0)
        if isinstance(v, Vec):
            return getattr(v, name, 0) if name in ('x', 'y', 'z') else 0
        if isinstance(v, tuple) and v and v[0] == 'ammo':
            # An ammo pointer held in a local (`let a = invoker.ammo1; a.amount`).
            if name == 'amount':
                return self.m.count(v[1])
            if name == 'maxamount':
                return self.m.item_max(v[1])
            return 0
        if p.endswith('cmd.buttons') or p.endswith('cmd.ucmd.buttons') or (name == 'buttons' and v is OBJECT):
            return self.buttons
        if p.endswith('.oldbuttons') or p.endswith('.original_oldbuttons') or \
                (name in ('oldbuttons', 'original_oldbuttons') and isinstance(v, _Obj)):
            return self.old
        if p.endswith('.refire'):
            return self.refire
        if p in ('int.max', 'int.min'):
            return 2147483647 if p == 'int.max' else -2147483648
        if name in CHAIN_OBJECTS:
            return OBJECT
        if p.startswith('invoker.') and p.count('.') == 1 and name not in ('ammo1', 'ammo2'):
            if name in ('ammotype1', 'ammotype2', 'ammouse1', 'ammouse2', 'ammogive1', 'ammogive2'):
                got = self.G.prop(self.runner, 'weapon.' + name)
                if name.startswith('ammotype'):
                    return got or 0
                try:
                    return int(got) if got is not None else 0
                except ValueError:
                    return 0
            return self.fields.get(name, 0)
        return None

    def psp_read(self, lid, name):
        L = self.layer(lid)
        if L is None:
            return 0
        if name in ('scale', 'pivot'):
            return _VecRef(lid, name)
        if name == 'setstate':
            return _Bound(PSpriteRef(lid), name)
        if name == 'curstate':
            return _StateRef(L.state) if L.state is not None else 0
        if name in ('caller', 'owner'):
            return OBJECT
        if name == 'id':
            return L.id
        if name == 'rotation':
            return L.rot
        if name in ('x', 'y', 'frame', 'sprite', 'tics', 'alpha', 'halign', 'valign'):
            return getattr(L, name)
        bit = PSP_BITS.get(name)
        if bit:
            return 1 if L.flags & bit else 0
        return 0

    def read(self, base, path, name):
        if isinstance(base, PSpriteRef):
            return self.psp_read(base.layer, name)
        if isinstance(base, _VecRef):
            return self.member(None, base, name)
        if base is INVOKER:
            return self.fields.get(name, 0)
        return 0

    def write(self, base, path, name, value):
        """A member write: a layer's field (PSprite, p_pspr.cpp:121-158), a component of its scale or pivot, or an
        invoker field. Other targets change nothing the layers show."""
        if isinstance(base, PSpriteRef):
            L = self.layer(base.layer)
            if L is None:
                return
            if name in ('x', 'y', 'alpha'):
                setattr(L, name, float(num(value)))
            elif name in ('frame', 'tics', 'halign', 'valign'):
                setattr(L, name, int(num(value)))
            elif name == 'sprite' and isinstance(value, str) and len(value) == 4:
                L.sprite = value.upper()
            elif name == 'rotation':
                L.rot = float(num(value))
            elif name in PSP_BITS:
                L.flags = (L.flags | PSP_BITS[name]) if truthy(value) else (L.flags & ~PSP_BITS[name])
        elif isinstance(base, _VecRef):
            L = self.layer(base.layer)
            if L is None or name not in ('x', 'y'):
                return
            attr = {'scale': 's', 'pivot': 'p'}[base.which] + name
            setattr(L, attr, float(num(value)))
        elif base is INVOKER:
            self.fields[name] = value

    def method(self, interp, path, v, args, name=None):
        name = name or path.rsplit('.', 1)[-1]
        if isinstance(v, _Bound) and v.name == 'setstate':
            L = self.layer(v.ref.layer)
            st = argval(args, 0)
            if L is not None:
                self.set_state(L, self.label(st), st)
            return 0
        if name == 'setpsprite':
            lid, st = argval(args, 0), argval(args, 1)
            self.set_state(self.get_psprite(int(num(lid))), self.label(st), st)
            return 0
        if name == 'findpsprite':
            L = self.layer(int(num(argval(args, 0))) or -999999)
            return PSpriteRef(L.id) if L is not None else 0
        if name == 'getpsprite':
            L = self.get_psprite(int(num(argval(args, 0))))
            return PSpriteRef(L.id)
        if name in ('findstate', 'resolvestate', 'findstatebystring'):
            st = argval(args, 0)
            return st if isinstance(st, Target) else (Target(label=st) if isinstance(st, str) and st else 0)
        if name in INVENTORY_CALLS:
            return self.call(interp, name, args)
        parts = path.split('.')
        if (len(parts) == 2 and parts[0] in ('invoker', 'self') or v is INVOKER or v is SELF) \
                and interp.functions(name) is not None:
            got = interp.call(name, args)
            return 0 if got is None else got
        return None

    def call(self, interp, low, args):
        fn = SIM_CALLS.get(low)
        if fn is None:
            return None
        got = fn(self, args)
        return 0 if got is None else got

    # -- actions
    def caller(self):
        return self.layers.get(self.callers[-1]) if self.callers else None

    def a_overlay(self, args):
        """A_Overlay (p_pspr.cpp:1174-1192): refused with nooverride over a layer that exists."""
        lid = int(num(arg(args, 0, 'layer', 0)))
        start = arg(args, 1, 'start')
        if truthy(arg(args, 2, 'nooverride', 0)) and self.layer(lid) is not None:
            return 0
        owner = self.caller().state[0] if self.caller() is not None and self.caller().state else None
        L = self.create(lid)
        self.set_state(L, self.label(start, owner), start)
        return 1

    def a_clearoverlays(self, args):
        """A_ClearOverlays (p_pspr.cpp:1195-1236)."""
        start = int(num(arg(args, 0, 'sstart', 0)))
        stop = int(num(arg(args, 1, 'sstop', 0)))
        safety = truthy(arg(args, 2, 'safety', 1))
        if not start and not stop:
            start, stop = -2147483648, (PSP_TARGETCENTER - 1) if safety else 2147483647
        n = 0
        for lid in sorted(self.layers):
            if lid < start or lid == 0:
                continue
            if lid > stop:
                break
            if safety and lid in (PSP_STRIFEHANDS, PSP_WEAPON, PSP_FLASH):
                continue
            L = self.layers.get(lid)
            if L is not None:
                self.set_state(L, None)
                n += 1
        return n

    def offset(self, lid, args, first):
        """A_OverlayOffset / A_WeaponOffset (p_pspr.cpp:895-944)."""
        wx = num(arg(args, first, 'wx', 0))
        wy = num(arg(args, first + 1, 'wy', 32))
        flags = int(num(arg(args, first + 2, 'flags', 0)))
        if flags & WOF_KEEPX and flags & WOF_KEEPY:
            return
        L = self.layer(lid)
        if L is None:
            return
        if not flags & WOF_KEEPX:
            L.x = L.x + wx if flags & WOF_ADD else float(wx)
        if not flags & WOF_KEEPY:
            L.y = L.y + wy if flags & WOF_ADD else float(wy)

    def a_overlayoffset(self, args):
        self.offset(int(num(arg(args, 0, 'layer', PSP_WEAPON))), args, 1)

    def a_weaponoffset(self, args):
        self.offset(PSP_WEAPON, args, 0)

    def a_overlayflags(self, args):
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        flags = int(num(arg(args, 1, 'flags', 0)))
        if L is not None:
            L.flags = (L.flags | flags) if truthy(arg(args, 2, 'set', 0)) else (L.flags & ~flags)

    def a_overlayscale(self, args):
        """A_OverlayScale (p_pspr.cpp:800-824): wy 0 copies wx unless WOF_ZEROY."""
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        wx, wy = num(arg(args, 1, 'wx', 1)), num(arg(args, 2, 'wy', 0))
        flags = int(num(arg(args, 3, 'flags', 0)))
        if L is None or (flags & WOF_KEEPX and flags & WOF_KEEPY):
            return
        if not flags & WOF_ZEROY and wy == 0:
            wy = wx
        if not flags & WOF_KEEPX:
            L.sx = L.sx + wx if flags & WOF_ADD else float(wx)
        if not flags & WOF_KEEPY:
            L.sy = L.sy + wy if flags & WOF_ADD else float(wy)

    def a_overlaypivot(self, args):
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        wx, wy = num(arg(args, 1, 'wx', 0.5)), num(arg(args, 2, 'wy', 0.5))
        flags = int(num(arg(args, 3, 'flags', 0)))
        if L is None or (flags & WOF_KEEPX and flags & WOF_KEEPY):
            return
        if not flags & WOF_KEEPX:
            L.px = L.px + wx if flags & WOF_ADD else float(wx)
        if not flags & WOF_KEEPY:
            L.py = L.py + wy if flags & WOF_ADD else float(wy)

    def a_overlaypivotalign(self, args):
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        h, v = int(num(arg(args, 1, 'halign', 0))), int(num(arg(args, 2, 'valign', 0)))
        if L is not None:
            if 0 <= h <= 2:
                L.halign = h
            if 0 <= v <= 2:
                L.valign = v

    def a_overlayalpha(self, args):
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        if L is not None:
            L.alpha = min(max(float(num(arg(args, 1, 'alph', 1))), 0.0), 1.0)

    def a_overlayrenderstyle(self, args):
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        if L is not None:
            L.style = int(num(arg(args, 1, 'style', STYLE_NORMAL)))

    def a_overlayrotate(self, args):
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        deg, flags = float(num(arg(args, 1, 'degrees', 0))), int(num(arg(args, 2, 'flags', 0)))
        if L is not None:
            L.rot = L.rot + deg if flags & WOF_ADD else deg

    def overlayid(self, args):
        return self.callers[-1] if self.callers else 0

    def overlayx(self, args):
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        return L.x if L is not None else 0

    def overlayy(self, args):
        L = self.layer(int(num(arg(args, 0, 'layer', 0))))
        return L.y if L is not None else 0

    def a_gunflash(self, args):
        """A_GunFlash (weapons.zs:192-221): AltFlash after an alt fire, else Flash, on PSP_FLASH."""
        label = arg(args, 0, 'flashlabel')
        s = self.label(label) if label else ((self.label('AltFlash') if self.altfire else None)
                                              or self.label('Flash'))
        self.set_state(self.get_psprite(PSP_FLASH), s, label or 'Flash')

    def a_weaponready(self, args):
        """A_WeaponReady (weapons.zs:430-439): which fire and buttons the weapon layer takes this tic."""
        flags = int(num(arg(args, 0, 'flags', 0)))
        if not flags & WRF_NOSWITCH:
            self.wstate |= WF_WEAPONSWITCHOK
        if flags & WRF_NOFIRE != WRF_NOFIRE:
            self.wstate |= (0 if flags & WRF_NOPRIMARY else WF_WEAPONREADY) | \
                (0 if flags & WRF_NOSECONDARY else WF_WEAPONREADYALT)
        if not flags & WRF_NOBOB:
            self.wstate |= WF_WEAPONBOBBING
        if flags & WRF_ALLOWRELOAD:
            self.wstate |= WF_WEAPONRELOADOK
        if flags & WRF_ALLOWZOOM:
            self.wstate |= WF_WEAPONZOOMOK
        for n in range(4):
            if flags & (WRF_ALLOWUSER1 << n):
                self.wstate |= WF_USER1OK << n

    def a_raise(self, args):
        """A_Raise (weapons.zs:298-330): the weapon layer rises and takes Ready at WEAPONTOP."""
        L = self.get_psprite(PSP_WEAPON)
        if L.y <= WEAPONBOTTOM:
            L.sx = L.sy = 1.0
            L.px = L.py = 0.0
            L.halign = L.valign = 0
            L.rot = 0.0
        L.y -= num(arg(args, 0, 'raisespeed', 6))
        if L.y > WEAPONTOP:
            return
        L.y = WEAPONTOP
        self.set_state(L, self.label('Ready'), 'Ready')

    def a_lower(self, args):
        L = self.get_psprite(PSP_WEAPON)
        L.y += num(arg(args, 0, 'lowerspeed', 6))
        if L.y >= WEAPONBOTTOM:
            self.lowered = True

    def a_settics(self, args):
        L = self.caller()
        if L is not None:
            L.tics = int(num(arg(args, 0, 'tics', 0)))

    def getplayerinput(self, args):
        n = int(num(arg(args, 0, 'inputnum', 0)))
        if n in (INPUT_BUTTONS, MODINPUT_BUTTONS):
            return self.buttons
        if n in (INPUT_OLDBUTTONS, MODINPUT_OLDBUTTONS):
            return self.old
        return 0

    def give(self, args):
        item, amount = arg(args, 0, 'type'), int(num(arg(args, 1, 'amount', 1)))
        if isinstance(item, str) and self.G.get(item):
            self.m.inv[item.lower()] = min(self.m.count(item) + max(amount, 0), self.m.item_max(item))
            return 1
        return 0

    def take(self, args):
        item, amount = arg(args, 0, 'type'), int(num(arg(args, 1, 'amount', 0)))
        if isinstance(item, str) and self.G.get(item):
            self.m.inv[item.lower()] = 0 if amount <= 0 else max(0, self.m.count(item) - amount)
            return 1
        return 0

    def setinv(self, args):
        item, amount = arg(args, 0, 'type'), int(num(arg(args, 1, 'amount', 0)))
        if isinstance(item, str) and self.G.get(item):
            self.m.inv[item.lower()] = max(0, min(amount, self.m.item_max(item)))
            return 1
        return 0

    def clamp(self, args):
        v, lo, hi = num(argval(args, 0)), num(argval(args, 1)), num(argval(args, 2))
        return min(max(v, lo), hi)

    def getspriteindex(self, args):
        """GetSpriteIndex: a sprite by its first four characters (HD's getspriteindex("TNT1A0"))."""
        v = argval(args, 0)
        return v[:4].upper() if isinstance(v, str) and len(v) >= 4 else 0


PSP_BITS = {'baddweapon': PSPF_ADDWEAPON, 'baddbob': PSPF_ADDBOB, 'bpowdouble': PSPF_POWDOUBLE,
            'bcvarfast': PSPF_CVARFAST, 'bflip': PSPF_FLIP, 'bmirror': PSPF_MIRROR, 'bpivotpercent': PSPF_PIVOTPERCENT,
            'bplayertranslated': 1 << 10, 'binterpolate': 1 << 12}

INVENTORY_CALLS = ('a_giveinventory', 'giveinventory', 'a_takeinventory', 'takeinventory', 'a_setinventory',
                   'setinventory')

SIM_CALLS = {
    'a_overlay': Sim.a_overlay, 'a_clearoverlays': Sim.a_clearoverlays, 'a_overlayoffset': Sim.a_overlayoffset,
    'a_weaponoffset': Sim.a_weaponoffset, 'a_overlayflags': Sim.a_overlayflags,
    'a_overlayscale': Sim.a_overlayscale, 'a_overlaypivot': Sim.a_overlaypivot,
    'a_overlaypivotalign': Sim.a_overlaypivotalign, 'a_overlayalpha': Sim.a_overlayalpha,
    'a_overlayrenderstyle': Sim.a_overlayrenderstyle, 'a_overlayrotate': Sim.a_overlayrotate,
    'overlayid': Sim.overlayid, 'overlayx': Sim.overlayx, 'overlayy': Sim.overlayy, 'a_gunflash': Sim.a_gunflash,
    'a_weaponready': Sim.a_weaponready, 'a_raise': Sim.a_raise, 'a_lower': Sim.a_lower, 'a_settics': Sim.a_settics,
    'getplayerinput': Sim.getplayerinput, 'clamp': Sim.clamp, 'getspriteindex': Sim.getspriteindex,
    'a_giveinventory': Sim.give, 'giveinventory': Sim.give, 'a_takeinventory': Sim.take,
    'takeinventory': Sim.take, 'a_setinventory': Sim.setinv, 'setinventory': Sim.setinv,
    'min': lambda s, a: min(num(argval(a, 0)), num(argval(a, 1))),
    'max': lambda s, a: max(num(argval(a, 0)), num(argval(a, 1))),
    'abs': lambda s, a: abs(num(argval(a, 0))),
}


# ---------------------------------------------------------------------------------------------------- the driver
def group(comp):
    """A composite as a row's layer group: LAYER:LUMP:DX:DY[:OPTS] joined by +, "=" for the weapon layer alone at
    rest."""
    if len(comp) == 1 and comp[0][0] == PSP_WEAPON and comp[0][2:] == ('0', '0', ''):
        return '='
    return '+'.join('%d:%s:%s:%s' % c[:4] + (':' + c[4] if c[4] else '') for c in comp)


def key_lump(comp):
    """The lump an old reader plays for the frame: the weapon layer's when it paints, else the lowest layer's."""
    for c in comp:
        if c[0] == PSP_WEAPON:
            return c[1]
    return comp[0][1]


def merge(comps):
    """[(composite, tics)]: tics that paint nothing are dropped, equal neighbors merge; FRAMES_MAX at most."""
    out = []
    for c in comps:
        if not c:
            continue
        if out and out[-1][0] == c:
            out[-1][1] += 1
        else:
            out.append([c, 1])
    return [(c, t) for c, t in out[:FRAMES_MAX]]


def idle(sim):
    """Selects the weapon (BringUpWeapon: the weapon layer at WEAPONBOTTOM, Select) and ticks with no button until
    the layers repeat: (the cycle's composites, its tuples, the simulator at its first tic), or None."""
    L = sim.get_psprite(PSP_WEAPON)
    L.y = float(WEAPONBOTTOM)
    sim.set_state(L, sim.label('Select'), 'Select')
    seen, comps, tups = {}, [], []
    for t in range(IDLE_MAX):
        sim.tick()
        k = sim.key()
        if k in seen:
            a = seen[k]
            return comps[a:], set(tups[a:]), sim.copy()
        seen[k] = t
        comps.append(sim.composite())
        tups.append(sim.tuple())
    return None


def step(base, tuples, button):
    """The tics a press of `button` plays from the idle: held until a layer leaves the idle, released, recorded
    until the layers are back in it or settle in a loop of their own. (composites, simulator) or None when no
    layer takes the press."""
    sim = base.copy()
    sim.painted = set()
    comps, seen, taken = [], {}, False
    for t in range(HOLD_MAX + ONCE_MAX):
        sim.buttons = 0 if taken else button
        sim.tick()
        tup = sim.tuple()
        if not taken:
            if tup in tuples:
                if t + 1 >= HOLD_MAX:
                    return None
                continue
            taken = True
        elif tup in tuples or sim.lowered:
            break
        k = sim.key()
        if k in seen:
            comps = comps[:seen[k]]
            break
        seen[k] = len(comps)
        comps.append(sim.composite())
        if len(comps) >= ONCE_MAX:
            break
    return comps, sim


def overlaid(comps):
    """True when a layer other than the weapon layer paints in any of `comps`."""
    return any(c[0] != PSP_WEAPON for comp in comps for c in comp)


def replay(G, art, functions, consts, model, runner):
    """[(label, mode, composites, painted labels)] of a weapon from Select: its held idle, then each step IN HAND
    plays on a button the weapon takes (STEP_BUTTONS); a reload from the idle of a reload's model (one round
    short of full, state_jumps.Model). [] when the layers never repeat."""
    got = idle(Sim(G, art, functions, consts, model(False), runner))
    if not got:
        return []
    comps, tuples, base = got
    # The cycle again from its first tic, to learn which chains paint in it.
    rerun = base.copy()
    rerun.painted = set()
    rerun.composite()
    for _ in range(len(comps) - 1):
        rerun.tick()
        rerun.composite()
    out = [(None, 'loop', comps, rerun.painted)]
    for label in ('Fire', 'AltFire', 'Reload'):
        start, ready = base, tuples
        if label == 'Reload':
            again = idle(Sim(G, art, functions, consts, model(True), runner))
            if not again:
                continue
            _c, ready, start = again
        res = step(start, ready, STEP_BUTTONS[label.lower()])
        if res and merge(res[0]):
            out.append((label, 'once', res[0], res[1].painted))
    return out
