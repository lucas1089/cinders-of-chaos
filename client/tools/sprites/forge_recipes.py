#!/usr/bin/env python3
"""Recipes of the Forge's sprite workshop (O1116): a new item made from an item the pair already has. objects.json keeps the client id of the
source, the change of colour, the shape of an edge and the pixels the owner painted; the picture itself is drawn from the pair when the lot is
built, so no picture of the pair ever enters git. forge_objects.py reads this file; nothing here writes.

A recipe: {"item": client id, "colour": {...}, "edge": {"piece": "n", "seed": 1, "rough": 2, "wide": 9}, "paint": [[y, x, n, "rrggbb" or ""], ...]}
colour: hue -180..180, sat / light / contrast / warm -100..100, tint "rrggbb" with much 0..100, only [from, to] (hues of the wheel, may wrap).
"""
import re

import numpy as np

PIECES = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')
SLIDERS = {'hue': 180, 'sat': 100, 'light': 100, 'contrast': 100, 'warm': 100}
HEX = re.compile(r'[0-9a-f]{6}')
MOST_RUNS = 60000


def whole(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def errors(r):
    """what is wrong with a recipe's words and numbers"""
    if not isinstance(r, dict) or set(r) - {'item', 'colour', 'edge', 'paint'}:
        return ['a receita tem um campo desconhecido']
    out = []
    if not whole(r.get('item'), 100, 65535):
        out.append('a receita parte de um item do par')
    c = r.get('colour') or {}
    if not isinstance(c, dict) or set(c) - set(SLIDERS) - {'tint', 'much', 'only'} or not all(whole(c.get(k, 0), -m, m) for k, m in SLIDERS.items()) \
            or not whole(c.get('much', 0), 0, 100) or ('tint' in c and not (isinstance(c['tint'], str) and HEX.fullmatch(c['tint']))) \
            or ('only' in c and not (isinstance(c['only'], list) and len(c['only']) == 2 and all(whole(v, 0, 359) for v in c['only']))):
        out.append('a mudança de cor tem um número fora da faixa')
    e = r.get('edge')
    if e is not None and not (isinstance(e, dict) and not set(e) - {'piece', 'seed', 'rough', 'wide'} and e.get('piece') in PIECES and whole(e.get('seed', 1), 0, 9999)
                              and whole(e.get('rough', 2), 0, 4) and whole(e.get('wide', 9), 5, 14)):
        out.append('a borda da receita tem um número fora da faixa')
    p = r.get('paint') or []
    if not isinstance(p, list) or len(p) > MOST_RUNS or not all(isinstance(q, list) and len(q) == 4 and whole(q[0], 0, 8191) and whole(q[1], 0, 8191) and whole(q[2], 1, 8192)
                                                                and isinstance(q[3], str) and (q[3] == '' or HEX.fullmatch(q[3])) for q in p):
        out.append('os pixels pintados da receita estão errados')
    return out


# ---------------------------------------------------------------- the picture of an item
def sheet_of(dat, spr, item):
    """(sheet as forge_objects.py lays an item: a column a frame, a row a pattern; its numbers)"""
    from datspr import sprite_index
    if not 100 <= item <= dat.counts[0]:
        raise ValueError('o par não tem o item %d' % item)
    t = dat.items[item - 100]
    if t.pz != 1 or t.phases > 64:
        raise ValueError('o item %d tem um formato que o ateliê não abre' % item)
    W, H = t.w * 32, t.h * 32
    out = np.zeros((H * t.px * t.py, W * t.phases, 4), np.uint8)
    for f in range(t.phases):
        for y in range(t.py):
            for x in range(t.px):
                for layer in range(t.layers):
                    for hh in range(t.h):
                        for ww in range(t.w):
                            a = spr.sprite(t.sprites[sprite_index(t, x, y, 0, layer, f, ww, hh)])
                            if a is not None:
                                y0, x0 = (y * t.px + x) * H + (t.h - 1 - hh) * 32, f * W + (t.w - 1 - ww) * 32
                                cell, on = out[y0:y0 + 32, x0:x0 + 32], a[..., 3] > 0
                                cell[on] = a[on]
    return out, dict(w=t.w, h=t.h, frames=[t.phases], ms=[int(t.anim[3][0]) if t.phases > 1 and t.anim else 120], patterns=[t.px, t.py], flags=dict(t.flags))


# ---------------------------------------------------------------- colour
def _hsl(rgb):
    hi, lo = rgb.max(-1), rgb.min(-1)
    d, light = hi - lo, (hi + lo) / 2
    sat = np.where(d == 0, 0, d / np.maximum(1e-9, 1 - np.abs(2 * light - 1)))
    k = np.maximum(d, 1e-9)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.where(hi == r, ((g - b) / k) % 6, np.where(hi == g, (b - r) / k + 2, (r - g) / k + 4)) * 60
    return np.where(d == 0, 0, hue), np.clip(sat, 0, 1), light


def _rgb(hue, sat, light):
    a = sat * np.minimum(light, 1 - light)
    def f(n):
        k = (n + hue / 30) % 12
        return light - a * np.clip(np.minimum(k - 3, 9 - k), -1, 1)
    return np.stack([f(0), f(8), f(4)], -1)


def colour(sheet, c):
    """the sheet with the change of colour; the alpha stays"""
    c = {k: v for k, v in (c or {}).items() if v}
    if not c or (set(c) <= {'only', 'much'}):
        return sheet
    out, rgb = sheet.copy(), sheet[..., :3].astype(np.float64) / 255
    hue, sat, light = _hsl(rgb)
    on = sheet[..., 3] > 0
    if 'only' in c:
        lo, hi = c['only']
        on &= ((hue - lo) % 360 <= (hi - lo) % 360) & (sat > 0.06)
    s, q = c.get('sat', 0) / 100, c.get('light', 0) / 100
    new = _rgb((hue + c.get('hue', 0)) % 360, np.clip(sat * (1 + s) if s <= 0 else sat + (1 - sat) * sat * s * 2, 0, 1), light)
    if 'tint' in c:  # the light of every pixel stays, its hue becomes the tint's
        t = np.array([int(c['tint'][k:k + 2], 16) for k in (0, 2, 4)], np.float64) / 255
        th, ts, _ = _hsl(t[None])
        m = c.get('much', 100) / 100
        new = new * (1 - m) + _rgb(np.broadcast_to(th, hue.shape), np.broadcast_to(ts, hue.shape), light) * m
    k = c.get('contrast', 0) / 100
    if k:
        mid = new[on].mean() if on.any() else 0.5
        new = (new - mid) * (1 + k) + mid
    new = new * (1 + q) if q <= 0 else new + (1 - new) * q * 0.7
    warm = c.get('warm', 0) / 100
    new = new * np.array([1 + 0.25 * warm, 1, 1 - 0.25 * warm])
    out[on, :3] = np.clip(np.rint(new[on] * 255), 0, 255).astype(np.uint8)
    return out


# ---------------------------------------------------------------- an edge from a texture
def _wave(seed, rough):
    """32 whole steps that begin and end at 0, so two pieces side by side meet; no run longer than 5"""
    r, at, out = np.random.default_rng(seed), 0, []
    for k in range(32):
        if k % 2 == 0 and r.random() < 0.75:
            at += int(r.integers(-1, 2))
        near = min(k, 31 - k)
        at = max(-min(rough, near), min(rough, near, at))
        out.append(at)
    return np.array(out)


def edge_mask(piece, seed=1, rough=2, wide=9):
    """where the ground lies over its neighbour: the band of a side (n, e, s, w), a corner alone (c..), a bend (d..)"""
    u, v = np.meshgrid(np.arange(32), np.arange(32))
    waves = {k: wide + _wave(seed * 8 + n, rough) for n, k in enumerate('nesw')}
    deep = {'n': waves['n'][u] - v, 's': waves['s'][u] - (31 - v), 'w': waves['w'][v] - u, 'e': waves['e'][v] - (31 - u)}  # > 0 inside
    if piece in deep:
        return deep[piece] > 0
    a, b = deep[piece[1]], deep[piece[2]]
    if piece[0] == 'c':  # a rounded lobe in the corner
        return (a > 0) & (b > 0) & ~((a <= 3) & (b <= 3) & (a + b <= 4))
    return (a > 0) | (b > 0) | ((a > -3) & (b > -3) & (a + b > -3))


def edge(texture, e):
    """one border piece of a ground: its own texture inside the shape, a dark broken rim, a lit line where the light falls (from the north-west)"""
    m = edge_mask(e['piece'], e.get('seed', 1), e.get('rough', 2), e.get('wide', 9))
    a = texture[:32, :32].astype(np.float64)
    p = np.pad(m, 1, mode='edge')
    up, down, left, right = ~p[:-2, 1:-1], ~p[2:, 1:-1], ~p[1:-1, :-2], ~p[1:-1, 2:]
    rim = m & (up | down | left | right)
    q = np.pad(rim, 1)
    second = m & ~rim & (q[:-2, 1:-1] | q[2:, 1:-1] | q[1:-1, :-2] | q[1:-1, 2:])
    lit = np.pad(m & (up | left), 1)
    lit = second & (lit[:-2, 1:-1] | lit[1:-1, :-2])
    k = np.ones((32, 32))
    k[rim] = 0.42
    k[second] = 0.8
    k[lit] = 1.18
    out = np.zeros((32, 32, 4), np.uint8)
    out[..., :3] = np.clip(np.rint(a[..., :3] * k[..., None]), 0, 255)
    out[..., 3] = 255
    out[~m] = 0
    return out


# ---------------------------------------------------------------- the painted pixels
def runs(before, after):
    """the pixels of `after` that differ from `before`, as runs of one colour; '' takes a pixel out"""
    out = []
    diff = np.any(before != after, -1) & ~((before[..., 3] == 0) & (after[..., 3] == 0))
    for y in np.nonzero(diff.any(1))[0]:
        x = 0
        while x < after.shape[1]:
            if not diff[y, x]:
                x += 1
                continue
            c, n = after[y, x].tobytes(), 1
            while x + n < after.shape[1] and diff[y, x + n] and after[y, x + n].tobytes() == c:
                n += 1
            out.append([int(y), x, n, '%02x%02x%02x' % tuple(int(v) for v in after[y, x, :3]) if after[y, x, 3] else ''])
            x += n
    return out


def paint(sheet, rows):
    out = sheet.copy()
    for y, x, n, c in rows or ():
        if y >= out.shape[0] or x + n > out.shape[1]:
            raise ValueError('um pixel pintado cai fora da folha')
        out[y, x:x + n] = [int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255] if c else 0
    return out


def render(dat, spr, r):
    """(sheet, numbers) of a recipe"""
    sheet, nums = sheet_of(dat, spr, r['item'])
    sheet = colour(sheet, r.get('colour'))
    if r.get('edge'):
        if nums['w'] != 1 or nums['h'] != 1 or not (sheet[:32, :32, 3] == 255).all():
            raise ValueError('uma borda nasce de um chão de 1 tile, sem buraco')
        sheet, nums = edge(sheet, r['edge']), dict(nums, frames=[1], patterns=[1, 1])
    return paint(sheet, r.get('paint')), nums
