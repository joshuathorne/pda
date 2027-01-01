"""Generate the art of EMPLOYEE DATA DEVICE (graphics/pdaedd/, pda_classes/shell/edd.txt), after Doom 3's PDA:
beveled steel frames with folder tabs over darkened glass, a grid behind, gunmetal pill buttons with a lamp at the
left, a header plate stepped down on a slant.

Run: python tools/make_artedd.py [part...]     (default: every part)
Needs numpy and Pillow. The controller buttons are make_padart.py's, the rail's line icons make_icons.py's.

| Part     | Files                                   | What                                                        |
| ground   | gridglass.jpg                           | the glass: a grid lighter toward the top, the boot screen's rings |
| panels   | panel9, foldertab, list9, plate9        | the steel frame round glass darkening toward its foot; the folder tab standing on it; the menu's frame; the header's plate |
| controls | button9, button9_on, chip9, chip9_on, key9, switch9, knob9 | pills square at the left with a lamp slot, round at the right; key caps; a switch's groove and knob |
| nav      | cell9, cell9_on, cell9_hot, row9, strip9, slot9, slot9_on | the side rail's pills, a lamp at the left (the open one longer, its lamp lit); the list's band; the bar's ledge and slots |

One pixel is a design unit, except the screen-sized images. Each part seeds its own generator, so one made alone
matches a full run.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

import themeart as ta
from themeart import nine, solid

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
SS = 4

class Theme:
    def __init__(self, folder, **k):
        self.folder = folder
        for key, v in k.items():
            setattr(self, key, np.array(v, dtype=float) if isinstance(v, tuple) else v)  # a pair of colors too


EDD = Theme(
    "pdaedd",
    ground=(7, 15, 18), haze=(24, 50, 58), grid=(27, 48, 53), major=(38, 68, 76), ring=(33, 70, 79),
    glass=(6, 15, 18), glass_top=(15, 34, 40), glass_foot=(3, 7, 8),
    plate_dark=((36, 52, 55), (12, 20, 22)), plate_lit=((84, 110, 114), (30, 44, 47)),
    steel_hi=(122, 154, 158), steel=(64, 88, 92), steel_lo=(24, 36, 39), edge=(172, 202, 205),
    outline=(2, 4, 5), well=(4, 9, 10),
    pill_hi=(84, 108, 111), pill_lo=(30, 44, 47), pill_hi_on=(128, 160, 164), pill_lo_on=(52, 74, 78),
    pill_hot=(100, 126, 130), lamp=(232, 252, 255), lamp_glow=(111, 219, 232), slot_on=(150, 236, 246),
    slot_on_lo=(52, 160, 176), select=(29, 86, 103), accent=(111, 219, 232))



def out(t, name):
    d = os.path.join(HERE, "..", "graphics", t.folder)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name)


def save(t, im, name, ins=None, role=None, sides=True, along=True):
    if ins:
        nine(im, ins, along=along, sides=sides)
    im.save(out(t, name + ".png"), optimize=True)
    if ins:
        ta.report(t.folder, role, name, ins)


# --- Drawing at SS times --------------------------------------------------------------------------------------------
def big(w, h):
    return Image.new("L", (w * SS, h * SS), 0)


def small(m, w, h):
    return np.asarray(m.resize((w, h), Image.LANCZOS)).astype(float) / 255


def rrect(w, h, box, r):
    m = big(w, h)
    x0, y0, x1, y1 = box
    ImageDraw.Draw(m).rounded_rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], radius=r * SS, fill=255)
    return small(m, w, h)


def pill(w, h, box, r_left, r_right):
    """A pill whose left corners round by r_left and right ones by r_right."""
    m = big(w, h)
    x0, y0, x1, y1 = box
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], radius=r_right * SS, fill=255)
    d.rectangle([x0 * SS + r_left * SS, y0 * SS, (x1 - r_right) * SS, y1 * SS - 1], fill=255)
    d.rounded_rectangle([x0 * SS, y0 * SS, (x1 - r_right) * SS, y1 * SS - 1], radius=r_left * SS, fill=255)
    return small(m, w, h)


def layer(h, w, rgb):
    return np.broadcast_to(np.asarray(rgb, float), (h, w, 3)).copy()


def lay(dst, rgb, a):
    return ta.over(dst, rgb if np.ndim(rgb) == 3 else layer(a.shape[0], a.shape[1], rgb), a)


def rows(h, w, top, bot, y0=0, y1=None):
    """A vertical ramp from `top` at row y0 to `bot` at row y1."""
    y1 = h if y1 is None else y1
    f = np.clip((np.arange(h, dtype=float) - y0) / max(1, y1 - y0), 0, 1)[:, None, None]
    return np.broadcast_to(top * (1 - f) + bot * f, (h, w, 3)).copy()


# --- Panels -------------------------------------------------------------------------------------------------------
def steel_ring(t, w, h, r, th, ins, tab=None, fade=False):
    """Doom 3's panel frame: a steel ring th wide, lit along the top and shaded along the foot within those insets
    only (the sides stretch), a dark outline round it and a dark lip inside; glass within, darkening from the top
    toward the foot with `fade`. `tab` (x0, x1) thickens the top for a stretch, as the menu's frame raises one."""
    l, tp, rr, bt = ins
    outer = rrect(w, h, (0, 0, w, h), r)
    inner = rrect(w, h, (th, th, w - th, h - th), max(1, r - th))
    ring = np.clip(outer - inner, 0, 1)
    if tab:
        x0, x1 = tab
        tb = big(w, h)
        ImageDraw.Draw(tb).polygon([(x0 * SS, 0), (x1 * SS, 0), ((x1 - 3) * SS, (th + 2) * SS), ((x0 + 3) * SS, (th + 2) * SS)],
                                   fill=255)
        ring = np.maximum(ring, small(tb, w, h) * outer)
        inner = np.clip(inner - small(tb, w, h), 0, 1)
    y = np.arange(h, dtype=float)[:, None]
    lit = np.clip(1 - y / max(1, tp), 0, 1)
    dark = np.clip((y - (h - bt)) / max(1, bt), 0, 1)
    col = layer(h, w, t.steel)
    col = col + (t.steel_hi - t.steel) * lit[..., None] + (t.steel_lo - t.steel) * dark[..., None]
    if fade:
        # 0.72 to 0.78: the explored level turning behind the page (wire) shows through.
        rgb, a = rows(h, w, t.glass_top, t.glass_foot), inner * (0.72 + 0.06 * (y / max(1, h - 1)))
    else:
        rgb, a = layer(h, w, t.glass), inner * 0.93
    rgb, a = lay((rgb, a), col, ring)
    # Outline outside, lip inside, a lit line inside the top edge.
    edge_out = np.clip(outer - rrect(w, h, (1, 1, w - 1, h - 1), r - 1), 0, 1)
    lip = np.clip(rrect(w, h, (th - 0.5, th - 0.5, w - th + 0.5, h - th + 0.5), max(1, r - th)) - inner, 0, 1)
    shine = np.clip(rrect(w, h, (1, 1, w - 1, h - 1), r - 1) - rrect(w, h, (1, 2.2, w - 1, h - 1), r - 1), 0, 1)
    shine *= np.clip(1 - y / max(1, tp), 0, 1)
    rgb, a = lay((rgb, a), t.outline, edge_out * 0.9)
    rgb, a = lay((rgb, a), t.outline, lip * 0.85)
    rgb, a = lay((rgb, a), t.edge, shine * 0.8)
    return solid(rgb, a * 255)


def panels(t):
    ta.seed(3101)
    # Panels: the glass darkening toward the foot, tall enough that the stretch keeps the ramp smooth under nearest
    # filtering; art within six units of the edge. Its middle stretches as one ramp, so only its bands are checked.
    w, h = 128, 320
    ins = (24, 20, 24, 20)
    im = steel_ring(t, w, h, 12, 4.5, ins, fade=True)
    px = np.asarray(im).astype(int)
    assert abs(px[:, ins[0]:w - ins[2]] - px[:, ins[0]:ins[0] + 1]).max() <= 2, "a band varies along it"
    save(t, im, "panel9")
    ta.report(t.folder, "panelArt", "panel9", ins)

    # The folder tab standing on a tall panel's top edge (PDA_Chrome.Panel): its foot sinks 6 under the frame.
    w, h = 112, 20
    body = big(w, h)
    ImageDraw.Draw(body).polygon([(0, h * SS), (14 * SS, 1 * SS), ((w - 14) * SS, 1 * SS), (w * SS, h * SS)], fill=255)
    body = small(body, w, h)
    inner = big(w, h)
    ImageDraw.Draw(inner).polygon([(3 * SS, h * SS), (15.5 * SS, 2.5 * SS), ((w - 15.5) * SS, 2.5 * SS), ((w - 3) * SS, h * SS)],
                                  fill=255)
    inner = small(inner, w, h)
    rgb, a = rows(h, w, t.steel_hi, t.steel), body
    rgb, a = lay((rgb, a), t.outline, np.clip(body - inner, 0, 1) * 0.9)
    yy = np.arange(h)[:, None] * np.ones((1, w))
    rgb, a = lay((rgb, a), t.edge, inner * ((yy >= 2.5) & (yy < 3.5)) * 0.9)
    save(t, solid(rgb, a * 255), "foldertab")
    print("   panelTabArt=graphics/%s/foldertab.png" % t.folder)

    # The menu's frame, Doom 3's PDA FILES: the same steel, a raised stretch at its head inside the corner cell.
    ins = (96, 30, 24, 24)
    save(t, steel_ring(t, 128, 96, 12, 5, ins, tab=(16, 78)), "list9", ins, "navArt")

    # The header's plate: steel stepped down on a slant, dark to the left, a lit plate in the right corner cell
    # where the device's name and tag stand (headerFlip).
    w, h, step = 1100, 46, 380
    rgb = rows(h, w, t.plate_dark[0], t.plate_dark[1])
    a = np.ones((h, w))
    plate = big(w, h)
    ImageDraw.Draw(plate).polygon([((step + 20) * SS, 0), (w * SS, 0), (w * SS, h * SS), ((step + 20 + h * 0.9) * SS, h * SS)],
                                  fill=255)
    pm = small(plate, w, h)
    rgb, a = lay((rgb, a), rows(h, w, t.plate_lit[0], t.plate_lit[1]), pm)
    sl = big(w, h)
    ImageDraw.Draw(sl).line([((step + 20) * SS, 0), ((step + 20 + h * 0.9) * SS, h * SS)], fill=255, width=int(1.6 * SS))
    rgb, a = lay((rgb, a), t.edge, small(sl, w, h) * 0.9)
    y = np.arange(h)[:, None] * np.ones((1, w))
    rgb, a = lay((rgb, a), t.steel_hi, ((y >= h - 3) & (y < h - 1)).astype(float))
    rgb, a = lay((rgb, a), t.outline, (y >= h - 1).astype(float))
    ins = (20, 23, w - step, 23)
    save(t, solid(rgb, a * 255), "plate9", ins, "plateArt", sides=False)


# --- Controls -----------------------------------------------------------------------------------------------------
def gun_pill(t, w, h, box, r_left, r_right, on=False, hot=False, lamp=None, slot=None):
    """A gunmetal pill: a vertical ramp, a lit line under the top, an outline. `lamp` (x0, x1) is a narrow lamp
    slot, lit when on; `slot` (x0, y0, x1, y1) a window behind an icon, lit when on."""
    body = pill(w, h, box, r_left, r_right)
    x0, y0, x1, y1 = box
    hi, lo = (t.pill_hi_on, t.pill_lo_on) if on else ((t.pill_hot, t.pill_lo) if hot else (t.pill_hi, t.pill_lo))
    rgb, a = rows(h, w, hi, lo, y0, y1), body * 0.97
    inner = pill(w, h, (x0 + 1.3, y0 + 1.3, x1 - 1.3, y1 - 1.3), max(1, r_left - 1.3), max(1, r_right - 1.3))
    shine = np.clip(inner - pill(w, h, (x0 + 1.3, y0 + 2.6, x1 - 1.3, y1 - 1.3), max(1, r_left - 1.3), max(1, r_right - 1.3)), 0, 1)
    rgb, a = lay((rgb, a), t.edge, shine * (0.85 if on else 0.6))
    rgb, a = lay((rgb, a), t.outline, np.clip(body - inner, 0, 1) * 0.95)
    if lamp:
        lx0, lx1 = lamp
        ly0, ly1 = y0 + (y1 - y0) * 0.24, y1 - (y1 - y0) * 0.24
        frame = rrect(w, h, (lx0 - 1, ly0 - 1, lx1 + 1, ly1 + 1), 1)
        core = rrect(w, h, (lx0, ly0, lx1, ly1), 1)
        rgb, a = lay((rgb, a), t.outline, frame)
        if on:
            halo = ta.blur(core * 255, 3.0) / 255
            rgb, a = lay((rgb, a), t.lamp_glow, np.clip(halo * 1.4, 0, 1) * body)
            rgb, a = lay((rgb, a), t.lamp, core)
        else:
            rgb, a = lay((rgb, a), t.well * 1.6, core)
    if slot:
        sx0, sy0, sx1, sy1 = slot
        frame = rrect(w, h, (sx0 - 1.5, sy0 - 1.5, sx1 + 1.5, sy1 + 1.5), 5)
        core = rrect(w, h, (sx0, sy0, sx1, sy1), 4)
        rgb, a = lay((rgb, a), t.outline, frame)
        if on:
            rgb, a = lay((rgb, a), rows(h, w, t.slot_on, t.slot_on_lo, sy0, sy1), core)
            halo = ta.blur(frame * 255, 4.0) / 255
            rgb, a = lay((rgb, a), t.lamp_glow, np.clip(halo - frame, 0, 1) * 0.6 * body)
        else:
            rgb, a = lay((rgb, a), rows(h, w, t.well, t.well * 2.2, sy0, sy1), core)
            sh = np.clip(core - rrect(w, h, (sx0, sy0 + 2, sx1, sy1), 4), 0, 1)
            rgb, a = lay((rgb, a), t.outline, sh * 0.8)
    return solid(rgb, a * 255)


def controls(t):
    ta.seed(3102)
    # Buttons, 44 tall (PDA_Chrome.BUTTON_H): the lamp in the left end, the right end round. The ends hold the
    # whole height (top and bottom insets meet), so the round end keeps its shape.
    w, h = 120, 44
    for name, on in (("button9", False), ("button9_on", True)):
        im = gun_pill(t, w, h, (1, 1, w - 1, h - 1), 5, 21, on=on, lamp=(8, 15))
        save(t, im, name, (24, 22, 24, 22), "buttonOnArt" if on else "buttonArt")

    # Chips, 34 tall (PDA_Chrome.CHIP_H): the same, smaller.
    w, h = 96, 34
    for name, on in (("chip9", False), ("chip9_on", True)):
        im = gun_pill(t, w, h, (1, 1, w - 1, h - 1), 4, 16, on=on, lamp=(6, 12))
        save(t, im, name, (20, 17, 19, 17), "chipOnArt" if on else "chipArt")

    # Key caps (PDA_Keycap.CAP_H): a dark well in a steel edge, lit along the top.
    w, h = 48, 34
    body = rrect(w, h, (1, 1, w - 1, h - 1), 6)
    inner = rrect(w, h, (2.2, 2.2, w - 2.2, h - 2.2), 5)
    rgb, a = layer(h, w, t.well), body * 0.96
    rgb, a = lay((rgb, a), t.steel, np.clip(body - inner, 0, 1))
    y = np.arange(h)[:, None] * np.ones((1, w))
    top = np.clip(inner - rrect(w, h, (2.2, 3.4, w - 2.2, h - 2.2), 5), 0, 1) * (y < 9)
    rgb, a = lay((rgb, a), t.edge, top * 0.55)
    save(t, solid(rgb, a * 255), "key9", (9, 9, 9, 9), "keyArt")

    # A switch's groove: a dark pill sunk into the panel, shaded at the top, lit along the foot.
    w, h = 80, 34
    body = pill(w, h, (1, 1, w - 1, h - 1), 16, 16)
    inner = pill(w, h, (2.4, 2.4, w - 2.4, h - 2.4), 14.6, 14.6)
    rgb, a = layer(h, w, t.well), body
    rgb, a = lay((rgb, a), t.steel_lo, np.clip(body - inner, 0, 1))
    y = np.arange(h, dtype=float)[:, None] * np.ones((1, w))
    rgb, a = lay((rgb, a), t.steel, np.clip(body - inner, 0, 1) * (y > h * 0.6))
    rgb, a = lay((rgb, a), t.outline, np.clip(inner - pill(w, h, (2.4, 5, w - 2.4, h - 2.4), 14.6, 14.6), 0, 1) * 0.9)
    save(t, solid(rgb, a * 255), "switch9", (17, 17, 17, 17), "switchArt")

    # The knob: a steel pill inside the groove, its lamp at the outer end lit; dimmed by the PDA when off.
    w, h = 64, 34
    im = gun_pill(t, w, h, (3, 3, w - 3, h - 3), 14, 14, on=True)
    save(t, im, "knob9", (17, 17, 17, 17), "knobArt")


# --- Navigation ---------------------------------------------------------------------------------------------------
def nav(t):
    ta.seed(3103)
    # The side rail's rows, 52 tall (railRowH): Doom 3's buttons, a pill 44 tall with a lamp at the left and no icon
    # (railIcons=0); the name stands back from the round end (railNamesEnd), where the right band begins. At rest it
    # stops 26 short of the row's end; the open one runs to the end, its lamp lit white.
    w, h = 220, 52
    for name, on, hot, short in (("cell9", False, False, 26), ("cell9_hot", False, True, 14), ("cell9_on", True, False, 2)):
        im = gun_pill(t, w, h, (2, 4, w - short, 48), 5, 22, on=on, hot=hot, lamp=(10, 19))
        role = "railCellOnArt" if on else ("railCellHotArt" if hot else "railCellArt")
        save(t, im, name, (30, 26, short + 24, 26), role)

    # The list's band under the open name: the selection's teal (or ember), a lit line along its top and foot.
    w, h = 40, 30
    rgb, a = layer(h, w, t.select), np.full((h, w), 0.92)
    y = np.arange(h)[:, None] * np.ones((1, w))
    rgb, a = lay((rgb, a), t.accent, (y < 1).astype(float) * 0.35)
    rgb, a = lay((rgb, a), t.accent, (y >= h - 2).astype(float) * 0.9)
    save(t, solid(rgb, a * 255), "row9", (6, 6, 6, 6), "rowArt")

    # The bar: Doom 3's WEAPONS ledge, a steel edge toward the page (drawn for the top, mirrored at the foot), and
    # a light tab at each end. Its bands are thin: they are the room the bar keeps clear.
    w, h = 120, 64
    rgb, a = layer(h, w, t.well * 1.8), np.full((h, w), 0.95)
    y = np.arange(h)[:, None] * np.ones((1, w))
    rgb, a = lay((rgb, a), t.outline, (y < 2).astype(float))
    rgb, a = lay((rgb, a), t.steel_hi, ((y >= h - 4) & (y < h - 1)).astype(float))
    rgb, a = lay((rgb, a), t.outline, (y >= h - 1).astype(float))
    for x0, sgn in ((4, -1), (w - 24, 1)):
        tab = rrect(w, h, (x0, 8, x0 + 20, h - 8), 4)
        rgb, a = lay((rgb, a), t.edge * 0.82, tab)
        tri = big(w, h)
        cx, cy = x0 + 10, h / 2
        ImageDraw.Draw(tri).polygon([((cx - 4 * sgn) * SS, (cy - 7) * SS), ((cx - 4 * sgn) * SS, (cy + 7) * SS),
                                     ((cx + 5 * sgn) * SS, cy * SS)], fill=255)
        rgb, a = lay((rgb, a), t.outline, small(tri, w, h))
    save(t, solid(rgb, a * 255), "strip9", (28, 5, 28, 5), "barStripArt", sides=False)

    # The bar's slots: dark, edged in steel; the open one in the selection with a lamp along its top.
    w, h = 48, 48
    for name, on in (("slot9", False), ("slot9_on", True)):
        body = rrect(w, h, (1, 1, w - 1, h - 1), 6)
        inner = rrect(w, h, (2.5, 2.5, w - 2.5, h - 2.5), 5)
        rgb, a = layer(h, w, t.select if on else t.well), body * 0.95
        rgb, a = lay((rgb, a), t.accent if on else t.steel, np.clip(body - inner, 0, 1))
        if on:
            y = np.arange(h)[:, None] * np.ones((1, w))
            lamp = ((y >= 4) & (y < 8)).astype(float) * inner
            rgb, a = lay((rgb, a), t.lamp, lamp)
        save(t, solid(rgb, a * 255), name, (10, 10, 10, 10), "barCellOnArt" if on else "barCellArt")


# --- Ground -------------------------------------------------------------------------------------------------------
def rings(img, cx, cy, color, alpha, scale=1.0):
    d = ImageDraw.Draw(img)
    c = tuple(int(v) for v in color) + (int(alpha * 255),)
    specs = [(70, 4, 0, 360), (120, 2, 0, 360), (175, 10, 20, 160), (175, 10, 200, 340), (240, 2, 0, 360),
             (300, 14, 100, 250), (300, 14, 280, 420), (365, 3, 0, 360), (420, 6, 30, 80), (420, 6, 210, 260)]
    for r, wdt, a0, a1 in specs:
        r *= scale * SS
        d.arc([cx * SS - r, cy * SS - r, cx * SS + r, cy * SS + r], a0, a1, fill=c, width=int(wdt * scale * SS))
    for k in range(48):
        ang = math.radians(k * 7.5)
        r0, r1 = 330 * scale * SS, (345 if k % 4 else 355) * scale * SS
        d.line([(cx * SS + r0 * math.cos(ang), cy * SS + r0 * math.sin(ang)),
                (cx * SS + r1 * math.cos(ang), cy * SS + r1 * math.sin(ang))], fill=c, width=int(1.5 * SS))


def ground(t):
    ta.seed(3104)
    y = np.arange(H, dtype=float)[:, None]
    x = np.arange(W, dtype=float)[None, :]
    rgb = layer(H, W, t.ground)
    # A haze: the glass lighter toward the top, as the PDA's screen.
    hz = np.exp(-(((x - W * 0.5) / (W * 0.55)) ** 2 + ((y + H * 0.15) / (H * 0.55)) ** 2))
    rgb += (t.haze - t.ground) * hz[..., None]
    # The grid: 24 apart, every fifth heavier.
    gx, gy = (x % 24 < 1), (y % 24 < 1)
    mx, my = (x % 120 < 1), (y % 120 < 1)
    g = (gx | gy).astype(float) * 0.55
    gm = (mx | my).astype(float) * 0.75
    rgb = rgb * (1 - g[..., None]) + t.grid * g[..., None]
    rgb = rgb * (1 - gm[..., None]) + t.major * gm[..., None]
    # The boot screen's rings, faint, low and right: the page is read nearer the middle.
    ri = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    rings(ri, 1440, 740, t.ring, 0.42, 0.95)
    ri = np.asarray(ri.resize((W, H), Image.LANCZOS)).astype(float)
    ra = ri[..., 3:] / 255
    rgb = rgb * (1 - ra) + ri[..., :3] * ra
    # A vignette.
    v = np.clip(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2, 0, 1.6)
    rgb *= (1 - 0.32 * np.clip(v - 0.35, 0, 1))[..., None]
    # Named apart from every role: a bare string equal to a lump name resolves to it (tools/audit_art_names.py).
    name = "gridglass.jpg"
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(out(t, name), quality=92)
    print("   groundArt=graphics/%s/%s" % (t.folder, name))


PARTS = {"ground": ground, "panels": panels, "controls": controls, "nav": nav}


def main():
    args = sys.argv[1:]
    parts = args or list(PARTS)
    print(EDD.folder)
    for p in parts:
        PARTS[p](EDD)
    return 0


if __name__ == "__main__":
    sys.exit(main())
