#!/usr/bin/env python3
"""The shield and the burn of game_statusfx, drawn by code (O1212; owner 2026-12-28: "efeito do magic shield nao esta bom",
"efeito de burn nao esta bom").

Every status of the layer but these two is an effect of the sprite pair, one flat picture over the character. These two
are pictures of the module, each in two halves: the back strip under the outfit, the front strip over it, so the body
stands INSIDE the ward and IN the fire and stays readable. No reference art, nothing third-party, no random draw.

  images/<art>_<side>_<half>.png   art: shield, burn; side: the canvas in px (SIDES: a body 1, 2 or 3 tiles wide, each
                                   drawn at its own size, never scaled); half: back, front
A sheet has COLS frames a row: the start, the loop, the stop (PARTS). statusfx_logic.lua L.ART holds the same numbers
(gen_status_art_test.py compares them).

The canvas is centred on the BODY: the middle of the line from the feet to the head. A look of this game leans up and to
the left, so on the canvas the feet are at +LEAN and the head at -LEAN from the centre.
  shield  a sphere of hexagonal cells that turns a fifth of a turn a loop (the cells repeat five times round the axis):
          a bright rim, cells that fade out towards the middle, a glint that sweeps over it, the far cells behind the body
  burn    heat of rising puffs summed and cut into flat colour bands: tongues behind the whole body from the feet to the
          head, low ones in front of the feet, embers
Alpha has the few levels of ALPHAS.

python3 -I client/tools/gen_status_art.py              # write the sheets into the module
python3 -I client/tools/gen_status_art.py --check      # the committed sheets have the pixels this draws (exit 1 if not)
python3 -I client/tools/gen_status_art.py --sheet OUT.png   # a look at every frame, never committed
"""
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'overlay', 'modules', 'game_statusfx', 'images')
SIDES = (64, 96, 128)
COLS = 8
PARTS = {'shield': (8, 24, 8), 'burn': (8, 24, 8)}      # frames of start, loop, stop
ALPHAS = (0, 36, 72, 144, 208, 255)
LEAN = (10.0, 13.0)     # feet = centre + LEAN, head = centre - LEAN, at 64 px
TAU = 2 * math.pi


def frac(v):
    return v - np.floor(v)


def rnd(i, k=0):
    """a fixed number 0..1 per particle (the same pixels every run)"""
    return float(frac(math.sin(i * 12.9898 + k * 78.233 + 0.5) * 43758.5453))


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grid(side):
    """x, y of every pixel centre from the canvas centre, in the units of the 64 px canvas"""
    c = (np.arange(side) + 0.5 - side / 2) * 64.0 / side
    return np.meshgrid(c, c)


def snap(rgb, alpha):
    """an RGBA frame: the alpha on its nearest level, an empty pixel empty"""
    levels = np.array(ALPHAS)
    a = levels[np.abs(alpha[..., None] - levels).argmin(-1)]
    out = np.zeros(alpha.shape + (4,), np.uint8)
    out[..., :3] = np.clip(np.round(rgb), 0, 255)
    out[..., 3] = a
    out[a == 0] = 0
    return out


# ---------------------------------------------------------------- shield
R = 27.0
DEEP, MID, LIGHT, WHITE = (np.array(c, float) for c in ((38, 74, 190), (72, 148, 255), (150, 220, 255), (240, 252, 255)))


def cells():
    """the 42 cell centres of the sphere: an icosahedron on its axis and the middles of its edges (12 pentagons, 30
    hexagons); it looks the same after a fifth of a turn"""
    v = [(0, 1, 0), (0, -1, 0)]
    h, r = 1 / math.sqrt(5), 2 / math.sqrt(5)
    for k in range(5):
        a = TAU * k / 5
        v.append((r * math.cos(a), h, r * math.sin(a)))
        v.append((r * math.cos(a + TAU / 10), -h, r * math.sin(a + TAU / 10)))
    v = np.array(v)
    mids = [(v[i] + v[j]) / np.linalg.norm(v[i] + v[j]) for i in range(12) for j in range(i) if v[i] @ v[j] > 0.4]
    return np.vstack([v, mids])


CELLS = cells()
TILT = 0.42              # the axis leans with the body


def sphere(side, turn, near):
    """per pixel: inside, distance from the middle 0..1, how much of a cell border it is 0..1, and the cell it is in"""
    x, y = grid(side)
    d = np.hypot(x, y) / R
    inside = d < 1
    z = np.sqrt(np.clip(1 - d * d, 0, 1)) * (1 if near else -1)
    p = np.stack([x / R, y / R, z], -1)
    ct, st = math.cos(TILT), math.sin(TILT)
    p = np.stack([p[..., 0] * ct - p[..., 1] * st, p[..., 0] * st + p[..., 1] * ct, p[..., 2]], -1)
    a = turn * TAU / 5
    ca, sa = math.cos(a), math.sin(a)
    p = np.stack([p[..., 0] * ca - p[..., 2] * sa, p[..., 1], p[..., 0] * sa + p[..., 2] * ca], -1)
    dots = p @ CELLS.T
    top = np.sort(dots, -1)
    gap = np.arccos(np.clip(top[..., -2], -1, 1)) - np.arccos(np.clip(top[..., -1], -1, 1))
    width = 0.055 * 64 / side + 0.03
    return x, y, d, inside, gap < width, dots.argmax(-1)


def shield(side, turn, t, grow, flash, keep):
    """(back, front): turn of the cells 0..1 a loop, t the clock of the glint, grow the share of the sphere that is there
    (it rises from the feet), flash 0..1 a white hit, keep(cell) -> False for a cell that is gone"""
    px = 64.0 / side
    out = []
    for near in (False, True):
        x, y, d, inside, edge, cell = sphere(side, turn, near)
        along = (x * LEAN[0] + y * LEAN[1]) / math.hypot(*LEAN) / R      # 1 at the feet's end, -1 at the head's
        there = inside & (along > 1 - 2.05 * grow)
        front_line = there & (along < 1 - 2.05 * grow + 0.13) & (grow < 1)
        gone = ~np.array([keep(i) for i in range(len(CELLS))])[cell]
        there &= ~gone
        rgb = np.zeros(d.shape + (3,)) + MID
        a = np.zeros(d.shape)
        if near:
            a = np.where(d > 0.80, 36, 0) + np.where(d > 0.91, 36, 0)
            rgb[d > 0.80] = MID
            e = edge & (d > 0.62)
            a = np.where(e, np.where(d > 0.80, 144, 72), a)
            rgb[e] = LIGHT
            # the glint: a band across the lean that goes from the head to the feet once a loop, borders only in the middle
            pos = -1.5 + 3.0 * float(frac(t))
            band = np.abs(along - pos) < 0.17
            g = band & edge & (d > 0.45)
            a = np.where(g, 208, a)
            rgb[g] = WHITE
            lit = band & ~edge & (d > 0.6)
            a = np.where(lit, np.maximum(a, 72), a)
            rgb[lit] = LIGHT
            rim = inside & (d > 1 - 1.5 * px / R)
            ang = np.arctan2(y, x)
            light = np.cos(ang - math.radians(-128))       # the light comes from the upper left
            a = np.where(rim, np.where(light > 0.25, 255, 208), a)
            rgb[rim] = MID
            rgb[rim & (light > 0.25)] = LIGHT
            rgb[rim & (light > 0.82)] = WHITE
            rgb[rim & (light < -0.55)] = LIGHT
            # the soft spot where the light falls on it
            spot = np.hypot((x + 12) * 0.8 + (y + 15) * 0.6, ((y + 15) * 0.8 - (x + 12) * 0.6) * 2.2) < 3.6
            a = np.where(spot & (d > 0.55), 208, a)
            rgb[spot & (d > 0.55)] = WHITE
        else:
            a = np.where(d > 0.62, 36, 0) + np.where(d > 0.86, 36, 0)
            rgb[...] = DEEP
            e = edge & (d > 0.45)
            a = np.where(e, 72, a)
            rgb[e] = MID
        a = np.where(front_line, 255, a)
        rgb[front_line] = WHITE
        if flash > 0:
            rgb = rgb + (WHITE - rgb) * flash
            a = np.where(a > 0, np.minimum(255, a + 72 * flash), a)
        a = np.where(there, a, 0)
        out.append(snap(rgb, a))
    return out


def shield_frames(side):
    ns, nl, nt = PARTS['shield']
    full = lambda i: True   # noqa: E731
    fr = []
    for f in range(ns):
        k = (f + 1) / ns
        fr.append(shield(side, (f - ns) / nl, 0.0, float(smooth(0, 0.8, k)), max(0.0, 1 - abs(k - 0.85) / 0.2) * 0.8, full))
    for f in range(nl):
        fr.append(shield(side, f / nl, f / nl, 1.0, 0.0, full))
    for f in range(nt):     # it breaks: a flash, then cell after cell goes
        q = f / nt
        fr.append(shield(side, q * nt / nl, 0.0, 1.0, max(0.0, 0.9 - 2.4 * q), lambda i, q=q: rnd(i, 7) >= q * 1.15 - 0.1))
    return fr


# ---------------------------------------------------------------- burn
# heat -> colour, the hottest first
BANDS = ((1.75, (255, 246, 190), 255), (1.20, (255, 210, 72), 255), (0.78, (255, 142, 30), 255), (0.50, (224, 70, 16), 255),
         (0.36, (140, 28, 14), 208))


def puffs(half):
    """the sources of a half: (share of the way from the feet to the head, step sideways, size, rise, seed)"""
    if half == 'back':
        out = []
        for i in range(17):
            s = -0.04 + 1.0 * i / 16
            out.append((s, 9.5 * (1 if i % 2 else -1) * (0.55 + 0.45 * rnd(i, 1)), 3.9 - 0.8 * s, 17 - 3 * s, i))
        return out
    # three tongues in front of the feet, with gaps between them, and three small ones that lick at the body's edge
    out = [(0.04, -10.5, 2.1, 8.0, 40), (-0.03, -2.0, 2.4, 6.5, 43), (0.10, 6.5, 2.3, 11.0, 47)]
    out += [(0.40, 8.0, 1.8, 8.0, 60), (0.60, -7.5, 1.8, 8.0, 61), (0.80, 7.5, 1.7, 7.5, 62)]
    return out


def burn(side, t, power, half, lift=0.0):
    """one half of the fire at loop phase t (every puff lives a whole number of times a loop), power 0..1"""
    x, y = grid(side)
    heat = np.zeros(x.shape)
    fx, fy = LEAN
    for s, off, size, rise, seed in puffs(half):
        lives = 2 if seed % 3 else 3
        for j in range(3):
            p = float(frac(t * lives + rnd(seed, 3) + j / 3.0 + 1e-7))
            cx = fx * (1 - 2 * s) + off + 1.7 * math.sin(TAU * (p + rnd(seed, 4))) * p
            cy = fy * (1 - 2 * s) + 1.0 - rise * p * (0.55 + 0.45 * power) - lift * p
            r = size * (1 - 0.78 * p) * (0.35 + 0.65 * power)
            if r < 0.4:
                continue
            q = ((x - cx) / r) ** 2 + ((y - cy) / (r * 1.7)) ** 2
            heat += (1.25 - 0.55 * p) * np.exp(-q * 1.15)
    heat *= power ** 0.5 if power > 0 else 0
    rgb, a = np.zeros(x.shape + (3,)), np.zeros(x.shape)
    done = np.zeros(x.shape, bool)
    for lim, col, alpha in BANDS:
        m = (heat >= lim) & ~done
        rgb[m], a[m] = col, alpha
        done |= m
    # embers: single pixels (2 x 2 on the largest canvas) that rise past the head
    img = snap(rgb, a)
    n = 7 if half == 'back' else 5
    w = 1 if side < 128 else 2
    for i in range(n):
        k = 90 + i + (20 if half == 'front' else 0)
        p = float(frac(t + rnd(k) + 1e-7))
        if power < 0.3 or p > 0.86:
            continue
        s = rnd(k, 1)
        ex = fx * (1 - 2 * s) + (rnd(k, 2) - 0.5) * 24 + 2.5 * math.sin(TAU * (p * 1 + rnd(k, 3)))
        ey = fy * (1 - 2 * s) - 4 - 20 * p
        col = BANDS[1][1] if p < 0.35 else BANDS[2][1] if p < 0.65 else BANDS[3][1]
        cx, cy = int((ex + 32) * side / 64), int((ey + 32) * side / 64)
        if 1 <= cx < side - 2 and 1 <= cy < side - 2:
            img[cy:cy + w, cx:cx + w] = tuple(col) + (255 if p < 0.65 else 208,)
    img[0], img[-1], img[:, 0], img[:, -1] = 0, 0, 0, 0
    return img


def burn_frames(side):
    ns, nl, nt = PARTS['burn']
    fr = []
    for f in range(ns):
        k = (f + 1) / ns
        power = float(smooth(0, 0.7, k)) * (1 + 0.12 * math.sin(math.pi * k))
        fr.append([burn(side, (f - ns) / nl, power, h, 5 * (1 - k)) for h in ('back', 'front')])
    for f in range(nl):
        fr.append([burn(side, f / nl, 1.0, h) for h in ('back', 'front')])
    for f in range(nt):
        power = 1 - (f + 1) / (nt + 0.5)
        fr.append([burn(side, f / nl, power, h, 6 * (1 - power)) for h in ('back', 'front')])
    return fr


DRAW = {'shield': shield_frames, 'burn': burn_frames}


def sheets():
    """{file name: RGBA array}"""
    out = {}
    for art, fn in DRAW.items():
        for side in SIDES:
            frames = fn(side)
            rows = -(-len(frames) // COLS)
            for h, half in enumerate(('back', 'front')):
                im = np.zeros((rows * side, COLS * side, 4), np.uint8)
                for i, fr in enumerate(frames):
                    r, c = divmod(i, COLS)
                    im[r * side:(r + 1) * side, c * side:(c + 1) * side] = fr[h]
                out['%s_%d_%s.png' % (art, side, half)] = im
    return out


def check(folder=OUT, want=None):
    """the names of the sheets that differ from what the script draws"""
    want = want or sheets()
    bad = [n for n in sorted(os.listdir(folder)) if n not in want] if os.path.isdir(folder) else []
    for name, im in want.items():
        p = os.path.join(folder, name)
        if not os.path.exists(p) or not np.array_equal(np.asarray(Image.open(p).convert('RGBA')), im):
            bad.append(name)
    return bad


def main(argv):
    if argv[:1] == ['--check']:
        bad = check()
        for n in bad:
            print('gen_status_art: %s is not what the script draws' % n)
        print('gen_status_art: %s' % ('FAILED' if bad else 'OK'))
        return 1 if bad else 0
    if argv[:1] == ['--sheet'] and len(argv) == 2:
        s = sheets()
        rows = []
        for art in DRAW:
            b, f = (Image.fromarray(s['%s_64_%s.png' % (art, h)]) for h in ('back', 'front'))
            bg = Image.new('RGBA', b.size, (60, 62, 56, 255))
            bg.alpha_composite(b)
            bg.alpha_composite(f)
            rows.append(bg)
        out = Image.new('RGBA', (rows[0].width, sum(r.height for r in rows)))
        y = 0
        for r in rows:
            out.paste(r, (0, y))
            y += r.height
        out.resize((out.width * 2, out.height * 2), Image.NEAREST).convert('RGB').save(argv[1])
        return 0
    if argv:
        print(__doc__)
        return 2
    os.makedirs(OUT, exist_ok=True)
    for name, im in sheets().items():
        Image.fromarray(im).save(os.path.join(OUT, name), optimize=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
