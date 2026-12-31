"""Generate the art of EMPLOYEE DATA DEVICE (graphics/pdaedd/, pda_classes/shell/edd.txt) and HELLBREACH
(graphics/pdahellbreach/, pda_classes/shell/hellbreach.txt), both after Doom 3's PDA: beveled steel frames, smoked
glass on a grid, gunmetal pill buttons with a lamp at the left, and EMPLOYEE DATA DEVICE's device round the screen.

Run: python tools/make_artedd.py [part...] [--only edd|hellbreach]     (default: every part of both)
Needs numpy and Pillow. The controller buttons are make_padart.py's.

| Part     | Files                                   | What                                                        |
| ground   | lcd.jpg (EDD), breach.jpg (HELLBREACH)  | the glass: a grid, the boot screen's rings; EDD's scanlines and glare, HELLBREACH's fracture lit from beneath |
| frame    | frame.png (EDD)                         | the device round the screen: rubbered gunmetal, a stepped lip, lamps, a speaker, keys and a select wheel |
| panels   | panel9, list9, plate9                   | the steel frame with a raised stretch along the top; the menu's frame; the header's plate |
| controls | button9, button9_on, chip9, chip9_on, key9, switch9, knob9 | pills square at the left with a lamp slot, round at the right; key caps; a switch's groove and knob |
| nav      | cell9, cell9_on, cell9_hot, row9, strip9, slot9, slot9_on | the side rail's pills (the open one pulled out, its slot lit behind the icon); the list's band; the bar's ledge and slots |

One pixel is a design unit, except the screen-sized images. Each part seeds its own generator, so one made alone
matches a full run.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import themeart as ta
from themeart import nine, solid

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
SS = 4

# The frame's opening, design units in from the left, top, right and bottom (edd.txt frameInset), and its corners.
OPEN = (46, 34, 92, 40)
OPEN_R = 30
# The frame's nine-slice insets: the hardware stands in the corner cells, the bands are plain.
FRAME_INS = (400, 470, 400, 470)


class Theme:
    def __init__(self, folder, **k):
        self.folder = folder
        for key, v in k.items():
            setattr(self, key, np.array(v, dtype=float) if isinstance(v, tuple) else v)


EDD = Theme(
    "pdaedd",
    ground=(7, 15, 18), haze=(24, 50, 58), grid=(27, 48, 53), major=(38, 68, 76), ring=(33, 70, 79),
    glass=(6, 15, 18), steel_hi=(122, 154, 158), steel=(64, 88, 92), steel_lo=(24, 36, 39), edge=(172, 202, 205),
    outline=(2, 4, 5), well=(4, 9, 10),
    pill_hi=(84, 108, 111), pill_lo=(30, 44, 47), pill_hi_on=(128, 160, 164), pill_lo_on=(52, 74, 78),
    pill_hot=(100, 126, 130), lamp=(232, 252, 255), lamp_glow=(111, 219, 232), slot_on=(150, 236, 246),
    slot_on_lo=(52, 160, 176), select=(29, 86, 103), accent=(111, 219, 232))

HELL = Theme(
    "pdahellbreach",
    ground=(8, 7, 8), haze=(28, 14, 14), grid=(29, 37, 40), major=(44, 51, 55), ring=(62, 28, 22),
    glass=(9, 8, 9), steel_hi=(120, 124, 126), steel=(70, 72, 74), steel_lo=(26, 26, 27), edge=(196, 188, 182),
    outline=(3, 3, 3), well=(7, 6, 6),
    pill_hi=(84, 88, 90), pill_lo=(30, 31, 33), pill_hi_on=(146, 110, 98), pill_lo_on=(60, 32, 27),
    pill_hot=(104, 104, 106), lamp=(255, 196, 160), lamp_glow=(255, 106, 69), slot_on=(255, 150, 104),
    slot_on_lo=(170, 44, 22), select=(96, 22, 16), accent=(255, 106, 69))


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
def steel_ring(t, w, h, r, th, ins, tab=None):
    """Doom 3's panel frame: a steel ring th wide, lit along the top and shaded along the foot within those insets
    only (the sides stretch), a dark outline round it and a dark lip inside; glass within. `tab` (x0, x1) thickens
    the top for a stretch, as the PDA's panels raise one."""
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
    # Panels: 128 across, a raised stretch in the top-left corner cell; art within six units of the edge.
    w = h = 128
    ins = (104, 20, 24, 20)
    save(t, steel_ring(t, w, h, 12, 4.5, ins, tab=(20, 92)), "panel9", ins, "panelArt")

    # The menu's frame, Doom 3's PDA FILES: the same steel, a raised stretch at its head inside the corner cell.
    ins = (96, 30, 24, 24)
    save(t, steel_ring(t, 128, 96, 12, 5, ins, tab=(16, 78)), "list9", ins, "navArt")

    # The header's plate.
    if t is EDD:
        # A dark strip along the screen's top, a steel rule under it.
        w, h = 64, 46
        rgb, a = layer(h, w, t.well), np.full((h, w), 0.62)
        y = np.arange(h)[:, None] * np.ones((1, w))
        rgb, a = lay((rgb, a), t.steel_hi, ((y >= h - 3) & (y < h - 1)).astype(float) * 0.9)
        rgb, a = lay((rgb, a), t.outline, (y >= h - 1).astype(float))
        ins = (16, 23, 16, 23)
    else:
        # Steel stepped down on a slant: dark to the left, a lit plate in the right corner cell for the status.
        w, h, step = 1100, 46, 380
        rgb = rows(h, w, np.array([46, 50, 52.0]), np.array([16, 17, 18.0]))
        a = np.ones((h, w))
        plate = big(w, h)
        ImageDraw.Draw(plate).polygon([((step + 20) * SS, 0), (w * SS, 0), (w * SS, h * SS), ((step + 20 + h * 0.9) * SS, h * SS)],
                                      fill=255)
        pm = small(plate, w, h)
        rgb, a = lay((rgb, a), rows(h, w, np.array([88, 92, 95.0]), np.array([32, 33, 35.0])), pm)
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
    # The side rail's rows, 62 tall (PDA_Tabs.TAB_H): a pill 46 tall with a window behind the icon (icon 30 square,
    # 14 in from the edge, centered in the row less 3). At rest it stops 26 short of the row's end; the open one
    # runs to the end, as Doom 3 pulls out the open button, its window lit behind the icon.
    w, h = 220, 62
    slot = (10, 11, 48, 48)
    for name, on, hot, short in (("cell9", False, False, 26), ("cell9_hot", False, True, 14), ("cell9_on", True, False, 2)):
        im = gun_pill(t, w, h, (2, 8, w - short, 54), 5, 23, on=on, hot=hot, slot=slot)
        role = "railCellOnArt" if on else ("railCellHotArt" if hot else "railCellArt")
        save(t, im, name, (66, 31, short + 25, 31), role)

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


def cracks(t, w, h, rng):
    """Broken glass: from each impact, near-straight spokes that kink and seldom fork, joined by short ring breaks
    near the impact; a dark break, a hot core, a glow."""
    hot, core = Image.new("L", (w, h), 0), Image.new("L", (w, h), 0)
    dark = Image.new("L", (w, h), 0)
    dh, dc, dd = ImageDraw.Draw(hot), ImageDraw.Draw(core), ImageDraw.Draw(dark)

    def line(pts, wdt):
        dh.line(pts, fill=255, width=max(1, int(wdt * 3)))
        dd.line(pts, fill=255, width=max(1, int(wdt * 1.6)))
        dc.line(pts, fill=255, width=max(1, int(round(wdt * 0.5))))

    def spoke(x, y, ang, length, wdt, depth):
        pts, step = [(x, y)], 34
        for _ in range(int(length / step)):
            ang += rng.uniform(-0.1, 0.1) if rng.random() > 0.2 else rng.uniform(-0.35, 0.35)
            x += math.cos(ang) * step
            y += math.sin(ang) * step
            pts.append((x, y))
            if depth < 1 and rng.random() < 0.06:
                spoke(x, y, ang + rng.choice((-1, 1)) * rng.uniform(0.4, 0.8), length * 0.35, wdt * 0.6, depth + 1)
        line(pts, wdt)
        return pts

    for ox, oy, n, reach, a0, a1 in ((w - 70, h - 60, 12, (360, 900), 182, 280), (w + 30, -20, 6, (180, 380), 100, 170)):
        angs = sorted(rng.uniform(a0, a1) for _ in range(n))
        arms = [spoke(ox, oy, math.radians(a), rng.uniform(*reach), rng.uniform(1.4, 2.6), 0) for a in angs]
        # Ring breaks: short chords between neighbouring spokes, nearer the impact.
        for ring in (2, 4, 7):
            for p, q in zip(arms, arms[1:]):
                if rng.random() < 0.65 and len(p) > ring and len(q) > ring:
                    line([p[ring], q[ring]], 1.1)

    glow = np.asarray(hot.filter(ImageFilter.GaussianBlur(9))).astype(float) / 255
    return glow, np.asarray(dark).astype(float) / 255, np.asarray(core.filter(ImageFilter.GaussianBlur(0.6))).astype(float) / 255


def ground(t):
    ta.seed(3104)
    rng = np.random.default_rng(3104)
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
    if t is EDD:
        # The panel's lines, and a broad soft glare across the glass from the top left.
        scan = (y % 3 < 1).astype(float) * 0.10
        rgb *= (1 - scan[..., None])
        gl = np.clip(1 - np.abs((x * 0.55 + y) - 520) / 520, 0, 1) ** 2 * np.clip(1 - x / (W * 0.6), 0, 1)
        rgb += np.array([200, 235, 240.0]) * (gl * 0.055)[..., None]
    else:
        # What is behind the glass: heat rising from the foot, and the fracture lit from it.
        heat = np.exp(-(((x - W * 0.78) / (W * 0.42)) ** 2 + ((y - H * 1.15) / (H * 0.42)) ** 2))
        rgb += np.array([110, 22, 8.0]) * (heat * 0.9)[..., None]
        glow, dark, core = cracks(t, W, H, rng)
        rgb += np.array([255, 70, 20.0]) * (glow * 0.4)[..., None]
        rgb = rgb * (1 - dark[..., None] * 0.7)
        rgb += np.array([255, 190, 120.0]) * (core * 0.55)[..., None]
        # The foot stays calm: hints are read there.
        calm = np.clip((y - (H - 200)) / 110, 0, 1) * 0.82
        rgb = rgb * (1 - calm[..., None]) + t.ground * calm[..., None]
    # A vignette.
    v = np.clip(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2, 0, 1.6)
    rgb *= (1 - 0.32 * np.clip(v - 0.35, 0, 1))[..., None]
    # Named apart from every role: a bare string equal to a lump name resolves to it (tools/audit_art_names.py).
    name = "lcd.jpg" if t is EDD else "breach.jpg"
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(out(t, name), quality=92)
    print("   groundArt=graphics/%s/%s" % (t.folder, name))


# --- The device ---------------------------------------------------------------------------------------------------
def sdf_rrect(x, y, x0, y0, x1, y1, r):
    """Signed distance to a rounded rectangle: negative inside."""
    cx, cy, bx, by = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    qx, qy = np.abs(x - cx) - bx + r, np.abs(y - cy) - by + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def frame(t):
    """The device round the screen, at 1920 by 1080. Shading comes from distances to the opening and the outer
    edge alone, so each band is the same along its length and stretches clean; the hardware stands in the corner
    cells (FRAME_INS)."""
    ta.seed(3105)
    l, tp, r, b = OPEN
    y, x = np.mgrid[0:H, 0:W].astype(float) + 0.5
    d_open = sdf_rrect(x, y, l, tp, W - r, H - b, OPEN_R)          # > 0 on the body
    d_out = -sdf_rrect(x, y, 2, 2, W - 2, H - 2, 44)               # > 0 inside the outer edge
    # Height: a stepped lip rising from the glass, a flat body, rounded off at the outer edge.
    lip = np.clip(d_open / 9, 0, 1) ** 0.8 * 0.6 + np.clip((d_open - 9) / 5, 0, 1) * 0.4
    hgt = lip * np.clip(d_out / 16, 0, 1) ** 0.6
    gy, gx = np.gradient(hgt * 26)
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    light = np.array([-0.45, -0.75, 0.48])
    light /= np.linalg.norm(light)
    lam = np.clip((n * light).sum(2), 0, 1)
    base = np.array([38, 42, 45.0])
    rgb = base * (0.45 + 0.85 * lam)[..., None]
    spec = np.clip(lam - 0.78, 0, 1) * 4
    rgb += np.array([150, 160, 166.0]) * (spec * 0.35)[..., None]
    a = np.clip(d_open + 0.5, 0, 1) * np.clip(d_out + 0.5, 0, 1)
    # Inside the opening, a dark gasket and a shadow falling a little onto the glass.
    gasket = np.clip(1 - np.abs(d_open + 1.5) / 1.5, 0, 1)
    shadow = np.clip(1 + d_open / 16, 0, 1) * (d_open <= 0)
    rgb = rgb * (1 - gasket[..., None]) + np.zeros(3) * gasket[..., None]
    a = np.maximum(a, np.maximum(gasket, shadow * 0.55))
    rgb = np.where((d_open <= 0)[..., None] & (gasket < 0.5)[..., None], 0, rgb)
    im = solid(rgb, a * 255)

    d = ImageDraw.Draw(im, "RGBA")
    # Lamps at the top left, green lit and red dark.
    for i, (c, on) in enumerate((((56, 208, 106), True), ((210, 58, 42), False))):
        cx, cy = 22, 128 + i * 28
        if on:
            halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(halo).ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=c + (150,))
            im.alpha_composite(halo.filter(ImageFilter.GaussianBlur(5)))
            d = ImageDraw.Draw(im, "RGBA")
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=tuple(int(v * (1 if on else 0.35)) for v in c) + (255,),
                  outline=(10, 11, 12, 255))
    # A speaker in the top-left corner cell.
    for k in range(7):
        sx = 160 + k * 26
        d.rounded_rectangle([sx, 12, sx + 16, 19], radius=3, fill=(8, 9, 10, 255))
    # Screws.
    for sx, sy in ((24, 22), (W - 26, 22), (24, H - 22), (W - 26, H - 22)):
        d.ellipse([sx - 6, sy - 6, sx + 6, sy + 6], fill=(26, 29, 31, 255), outline=(75, 84, 88, 255))
        d.line([(sx - 4, sy), (sx + 4, sy)], fill=(11, 12, 13, 255), width=2)
    # The right side's controls: a rocker and a key in the top corner cell, the select wheel and two keys in the
    # bottom one; nothing in the band between, which stretches.
    cx = W - r / 2
    for y0, y1 in ((150, 290), (320, 372), (840, 892), (920, 972)):
        d.rounded_rectangle([cx - 20, y0, cx + 20, y1], radius=14, fill=(27, 31, 33, 255), outline=(69, 78, 82, 255),
                            width=2)
        d.line([(cx - 12, y0 + 6), (cx + 12, y0 + 6)], fill=(91, 102, 107, 255), width=1)
    d.ellipse([cx - 32, 650, cx + 32, 800], fill=(22, 26, 28, 255), outline=(77, 87, 91, 255), width=2)
    d.ellipse([cx - 16, 693, cx + 16, 757], fill=(34, 40, 42, 255), outline=(95, 106, 111, 255), width=1)
    # The model, stamped small in the bottom-left corner cell.
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(os.environ.get("PDA_FONTS", "E:/tmp/grim/fonts") + "/Saira.ttf", 13)
        f.set_variation_by_axes([600, 125])
        d.text((70, H - 13), "EDD-2145", font=f, fill=(84, 94, 99, 255), anchor="ls")
    except OSError:
        pass
    save(t, im, "frame", FRAME_INS, "frameArt")
    print("   frameInset=%d,%d,%d,%d" % OPEN)


PARTS = {"ground": ground, "frame": frame, "panels": panels, "controls": controls, "nav": nav}


def main():
    args = sys.argv[1:]
    themes = [EDD, HELL]
    if "--only" in args:
        i = args.index("--only")
        themes = [EDD] if args[i + 1] == "edd" else [HELL]
        del args[i:i + 2]
    parts = args or list(PARTS)
    for t in themes:
        print(t.folder)
        for p in parts:
            if p == "frame" and t is not EDD:
                continue
            PARTS[p](t)
    return 0


if __name__ == "__main__":
    sys.exit(main())
