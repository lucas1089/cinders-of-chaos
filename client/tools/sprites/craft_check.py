#!/usr/bin/env python3
"""Craft bar of the sprite library (O887; docs/SPRITE_CRAFT.md).

The owner's sprite library was swept by craft_measure.py: every thing of every volume, sorted into kinds (ground, border, wall,
decor, items, outfits by size, effects, missiles) and measured here (palette, ramps, outline, light, alpha, form, texture,
grounds, animation). craft_bar.json holds the bands per kind (10th, 50th and 90th percentile) and which numbers a new sprite of
the kind is held to. This script scores our art against them and says what is off and how to fix it.

    python3 -I craft_check.py check --kind KIND FILE...         # a PNG; a strip of square frames is an animation (--cell N, --ms N)
    python3 -I craft_check.py measure [--kind KIND] FILE...     # every number as JSON
    python3 -I craft_check.py dat DAT SPR --ids 123,130-140,o:5,e:7,m:3 [--kind KIND]   # things of a pair, kind from the dat
    python3 -I craft_check.py kinds                             # the kinds and their checked numbers

`dat` reads what the game draws (gate F2, docs/FIGURAS_MAGIAS_F2.md): every frame of the animation; the look on the first frame
with enough drawing (start_frame), and a thing with no such frame is EMPTY and fails; a missile in its eight directions
(DIRS), and it fails when one direction fails. `check` and `measure` read the picture they are given from its frame 0, and
craft_measure.py keeps the reading that made the bar (frame 0, 16 phases, a missile's north west).

A row out of its band prints "OFF  metric value (band lo..hi)  fix: ...". `check` and `dat` exit 1 when a sprite has more off
rows than --allow (default 3): a band from the library's 10th to 90th percentile leaves one in five library sprites out of a
two-sided row, so a row off is a hint, not a failure; 85% of the library things pass at 3. The library is two crafts, palette art
(under 64 colours) and painted art; a sprite is held to the bands of its own (--style to choose). Needs numpy and Pillow (the fx venv of CI). No library content is read here.
"""
import argparse
import json
import math
import os
import sys
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BAR = os.path.join(HERE, 'craft_bar.json')

KINDS = ('ground', 'liquid', 'border', 'wall', 'decor_small', 'decor_large', 'decor_multi', 'hangable', 'item', 'wear',
         'container', 'light', 'outfit_1', 'outfit_2', 'outfit_3', 'outfit_4', 'effect', 'missile')

# the library is two crafts: palette art (fewer than PALETTE_MAX colours in frame 0) and painted art (more); a band of each
STYLES = ('palette', 'painted')
PALETTE_MAX = 64

# the look of a thing is read on the first frame with enough drawing: at least START_SHARE of the pixels of its fullest frame and
# never under MIN_PX, the fewest frame_metrics takes. START_SHARE is the bar's own floor: the bands come from frame 0 of the
# stock effects, and in nine of ten of them frame 0 holds 4.7% or more of the fullest frame (the 10th percentile, the
# percentile the bands use). A frame under that is a spark before the drawing: its colours per pixel and noise say nothing.
MIN_PX = 8
START_SHARE = 0.05

# the pattern (x, y) of a 3 x 3 missile per direction of the shot; (1, 1) is a shot onto its own tile, which no spell sends
DIRS = {'nw': (0, 0), 'n': (1, 0), 'ne': (2, 0), 'e': (2, 1), 'se': (2, 2), 's': (1, 2), 'sw': (0, 2), 'w': (0, 1)}

# market categories of the dat (u16 of the market flag): weapons and worn pieces
WEAR_MARKET = {1, 2, 3, 7, 8, 11, 13, 16, 17, 18, 19, 20, 21, 22}
CONTAINER_MARKET = {4}

# metric -> (text when too low, text when too high): the fix hints
HINTS = {
    'colours': ('too few colours: add one or two shades per ramp, shade the form instead of a flat fill',
                'too many colours: snap to ramps of 4-8 shades, drop near-duplicates (resample or palette pass)'),
    'colour_density': ('flat: too few colours for its size, shade the form with ramps',
                       'noisy palette: too many one-off colours, snap near shades together'),
    'ramp_main': ('main ramp too short: give the main material 4+ shades from shadow to light',
                  'main ramp too long: merge shades closer than 10 luma'),
    'ramp_step': ('ramp steps too close: shades closer than the band read as banding or mush, widen the steps',
                  'ramp steps too far: jumps between shades, add a mid shade'),
    'hue_turn': ('no hue shift: shift shadows toward cool (blue / purple) and lights toward warm (yellow / orange)',
                 'hue swings too far along the ramp: keep the shift within about 30 degrees'),
    'luma_p5': ('darkest shade too dark: lift the deepest shadow off black', 'no real dark: add a deep shadow shade'),
    'luma_p95': ('no real highlight: add a light shade on the lit side', 'highlights too bright: pull the top shade down'),
    'dark_share': ('too little dark: a dark core and outline anchor the form', 'too much near-black: lighten the body'),
    'light_share': ('no highlight pixels', 'too much near-white: highlights are small accents'),
    'sat_mean': ('too grey: give the material its hue', 'too saturated: desaturate the body, keep saturation for accents'),
    'rim_dark': ('outline too weak: darken the rim against the inside (a selective outline)',
                 'outline too heavy: let lit edges stay lighter (selective outline)'),
    'outline_black': ('', 'outline too black: use a dark shade of the neighbouring colour, not black'),
    'outline_thick': ('', 'outline too thick: one pixel of dark rim'),
    'inner_lines': ('no inner lines: separate parts with a dark line', 'too many inner lines: let shading separate parts'),
    'lit_x': ('lit from the wrong side: the library lights from the left, put lights on the left',
              'lit from the wrong side: the library lights from the left / top-left, move lights left'),
    'lit_y': ('lit from below: light the top', 'top too bright compared with the library: soften the top light'),
    'hl_dx': ('highlight too far left', 'highlight on the right: put it top-left of the form'),
    'hl_dy': ('highlight too high', 'highlight too low: put it in the top half'),
    'semi_share': ('hard alpha where the library uses soft: glow, shadow and water edges take alpha 144-ish',
                   'too much semi-transparent: keep the body at alpha 255'),
    'alpha_levels': ('', 'too many alpha levels: use 0, one or two soft levels and 255'),
    'lean': ('stands too straight: shear to the oblique angle (oblique_lean.py, k 0.25)',
             'leans too far: lower the shear'),
    'fill': ('frayed or thin: fill the silhouette', 'a block: break the silhouette'),
    'art_h': ('too small for its tile: fill the cell', 'too tall: shrink'),
    'art_w': ('too narrow: fill the cell', 'too wide: shrink'),
    'margin_r': ('', 'not anchored bottom-right: move the art down and right in its canvas'),
    'margin_b': ('', 'not anchored to the bottom: move the art down'),
    'noise': ('too smooth / flat: add texture (2-4 px clusters of a neighbour shade)',
              'too noisy: merge one-pixel specks into clusters, blur then re-snap'),
    'dither': ('', 'ordered dither: the library almost never dithers, use clusters or a mid shade'),
    'cluster': ('pixel soup: same-colour clusters too small, group shades into 2-6 px clusters',
                'large flat areas: break them with texture clusters'),
    'lone': ('', 'too many lone pixels: merge them into their neighbour shade'),
    'flat_runs': ('', 'long flat runs (banding / flat fill): break runs with a neighbour shade'),
    'specks': ('', 'stray specks: remove pixels that differ from all 8 neighbours'),
    'seam': ('', 'does not tile: the left / right and top / bottom edges must match (wrap the texture)'),
    'variant_diff': ('variants too alike: change the clusters, not only one pixel', 'variants too different: keep the material'),
    'transparent': ('border too opaque: a border piece covers only its edge band', 'border too thin'),
    'phases': ('too few frames for the kind', 'too many frames: the library uses fewer'),
    'ms': ('frames too fast', 'frames too slow'),
    'change': ('animation barely moves: change more pixels a step', 'animation flickers: change fewer pixels a step'),
    'closure': ('the loop holds a frame at the end', 'the loop jumps: make the last frame one step from the first'),
    'fade_last': ('', 'the effect does not fade out: the last frame should be small or empty'),
    'tail_dither': ('', 'dithered fade tail: fade by shrinking and alpha, not by a checker grid'),
}


# ----------------------------------------------------------------------------------------------------------------- helpers
def shift(m, dy, dx, fill=0):
    """m moved by (dy, dx): out[y, x] = m[y - dy, x - dx]"""
    out = np.full_like(m, fill)
    h, w = m.shape[:2]
    if abs(dy) >= h or abs(dx) >= w:
        return out
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = m[ys, xs]
    return out


N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


def erode(m):
    out = m.copy()
    for dy, dx in N4:
        out &= shift(m, dy, dx, False)
    return out


def luma(rgb):
    rgb = rgb.astype(np.float32)
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def hsv(rgb):
    c = rgb.astype(np.float32) / 255.0
    mx, mn = c.max(-1), c.min(-1)
    d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0.0)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    dd = np.maximum(d, 1e-6)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60.0
    h = np.where(d > 1e-6, h, 0.0)
    return h, s, mx


def circ_mean(deg, w=None):
    r = np.radians(deg)
    w = np.ones_like(r) if w is None else w
    return math.degrees(math.atan2(float((np.sin(r) * w).sum()), float((np.cos(r) * w).sum()))) % 360.0


def hue_delta(a, b):
    return (a - b + 180.0) % 360.0 - 180.0


def rgb_key(rgb):
    rgb = rgb.astype(np.int64)
    return rgb[..., 0] << 16 | rgb[..., 1] << 8 | rgb[..., 2]


def lean(a):
    """gen_class_redraw.lean (the O610 measure): centroid of the bottom quarter of the cropped picture right of the top quarter's"""
    m = a[..., 3] > 0
    ys, xs = np.nonzero(m)
    if len(ys) < 30:
        return None
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    k = max(1, m.shape[0] // 4)
    x = np.arange(m.shape[1])
    top, bot = m[:k], m[-k:]
    if not top.sum() or not bot.sum():
        return None
    return float((bot.sum(0) * x).sum() / bot.sum() - (top.sum(0) * x).sum() / top.sum())


def r3(v):
    if v is None:
        return None
    if isinstance(v, (int, np.integer)):
        return int(v)
    v = float(v)
    if not math.isfinite(v):
        return None
    return round(v, 3)


# ------------------------------------------------------------------------------------------------------------- one picture
def frame_metrics(a, ground=False):
    """the numbers of one RGBA picture (H x W x 4 uint8); None when it has under MIN_PX visible pixels"""
    with np.errstate(all='ignore'), warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        return _frame_metrics(a, ground)


def _frame_metrics(a, ground):
    al = a[..., 3]
    vis = al > 0
    n = int(vis.sum())
    if n < MIN_PX:
        return None
    H, W = al.shape
    solid = al >= 128
    ns = max(1, int(solid.sum()))
    rgb = a[..., :3]
    L = luma(rgb)
    h, s, v = hsv(rgb)
    out = {'px': n}
    Ls = np.where(solid, L, 0.0)
    # palette
    keys = rgb_key(rgb)
    kv = keys[vis]
    uk, inv, cnt = np.unique(kv, return_inverse=True, return_counts=True)
    out['colours'] = len(uk)
    out['colour_density'] = len(uk) / n
    Lv, sv, hv = L[vis], s[vis], h[vis]
    out['luma_p5'] = float(np.percentile(Lv, 5))
    out['luma_p50'] = float(np.percentile(Lv, 50))
    out['luma_p95'] = float(np.percentile(Lv, 95))
    out['dark_share'] = float((Lv < 32).mean())
    out['light_share'] = float((Lv > 224).mean())
    out['sat_mean'] = float(sv.mean())
    q1, q3 = np.percentile(Lv, 25), np.percentile(Lv, 75)
    out['sat_dark'] = float(sv[Lv <= q1].mean())
    out['sat_light'] = float(sv[Lv >= q3].mean())
    # ramps: the unique colours by hue family (12 buckets, grey apart), each family's colours sorted by luma
    ucol = np.stack([(uk >> 16) & 255, (uk >> 8) & 255, uk & 255], -1).astype(np.uint8)
    uh, us, uv = hsv(ucol)
    ul = luma(ucol)
    fam = np.where((us < 0.15) | (uv < 0.1), 12, (((uh + 15) % 360) // 30).astype(int))
    ramps, steps, turns, warmer = [], [], [], []
    main_len, main_px = 0, -1
    for f in np.unique(fam):
        sel = fam == f
        k = int(sel.sum())
        px = int(cnt[sel].sum())
        if px > main_px:
            main_px, main_len = px, k
        if k >= 3:
            ramps.append(k)
            lv = np.sort(ul[sel])
            gaps = np.diff(lv)
            gaps = gaps[gaps > 0.5]
            if len(gaps):
                steps.append(float(np.median(gaps)))
        if f < 12 and k >= 4:
            order = np.argsort(ul[sel])
            hh, ww = uh[sel][order], cnt[sel][order].astype(np.float64)
            q = max(1, k // 4)
            hd, hl = circ_mean(hh[:q], ww[:q]), circ_mean(hh[-q:], ww[-q:])
            d = hue_delta(hl, hd)
            turns.append(abs(d))
            # lights warmer: the light end is nearer to yellow-orange (40 degrees) than the dark end
            warmer.append(1.0 if math.cos(math.radians(hl - 40)) > math.cos(math.radians(hd - 40)) else 0.0)
    out['ramps'] = len(ramps)
    out['ramp_main'] = main_len
    out['ramp_step'] = float(np.median(steps)) if steps else None
    out['hue_turn'] = float(np.median(turns)) if turns else None
    out['lights_warmer'] = float(np.mean(warmer)) if warmer else None
    # outline
    inner = erode(solid)
    rim = solid & ~inner
    ring2 = inner & ~erode(inner)
    deep = erode(inner)
    nrim = int(rim.sum())
    out['rim_px'] = nrim
    if nrim >= 6 and inner.sum() >= 6:
        Li = np.where(inner, L, 0.0)
        cnt_i = np.zeros_like(L)
        sum_i = np.zeros_like(L)
        for dy in (-2, -1, 0, 1, 2):
            for dx in (-2, -1, 0, 1, 2):
                sum_i += shift(Li, dy, dx)
                cnt_i += shift(inner.astype(np.float32), dy, dx)
        lin = np.where(cnt_i > 0, sum_i / np.maximum(cnt_i, 1), np.nan)
        ok = rim & np.isfinite(lin)
        dark = ok & (L < 0.8 * lin - 4)
        out['rim_dark'] = float(dark.sum() / max(1, ok.sum()))
        nd = int(dark.sum())
        if nd >= 3:
            mx = rgb.max(-1)
            out['outline_black'] = float((mx[dark] < 40).sum() / nd)
            # the dark rim follows the hue of the inside (a coloured selective outline)
            ch = dark & (s > 0.12) & (mx >= 40)
            if ch.sum() >= 3:
                hs = np.where(inner, np.sin(np.radians(h)) * s, 0.0)
                hc = np.where(inner, np.cos(np.radians(h)) * s, 0.0)
                ss, cc = np.zeros_like(L), np.zeros_like(L)
                for dy in (-2, -1, 0, 1, 2):
                    for dx in (-2, -1, 0, 1, 2):
                        ss += shift(hs, dy, dx)
                        cc += shift(hc, dy, dx)
                ih = np.degrees(np.arctan2(ss, cc)) % 360
                out['outline_follow'] = float((np.abs(hue_delta(h[ch], ih[ch])) < 45).mean())
            if ring2.sum() and deep.sum() >= 4:
                lin2 = float(np.median(L[deep]))
                out['outline_thick'] = 1.0 + float((L[ring2] < 0.8 * lin2 - 4).mean()) / max(0.2, out['rim_dark'])
        # inner lines: inside pixels darker than their 8-neighbourhood
        nbm = np.zeros_like(L)
        nbc = np.zeros_like(L)
        for dy, dx in N8:
            nbm += shift(Ls, dy, dx)
            nbc += shift(solid.astype(np.float32), dy, dx)
        loc = nbm / np.maximum(nbc, 1)
        if inner.sum() >= 8:
            out['inner_lines'] = float((L[inner] < 0.7 * loc[inner] - 4).mean())
    # light: luma against position inside the solid box, highlight placement
    ys, xs = np.nonzero(solid if ns >= 8 else vis)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    if len(ys) >= 16 and bw >= 4 and bh >= 4:
        xn = (xs - (x0 + x1) / 2) / max(1, bw / 2)
        yn = (ys - (y0 + y1) / 2) / max(1, bh / 2)
        lv = L[ys, xs]
        A = np.stack([np.ones_like(xn), xn, yn], 1)
        coef = np.linalg.lstsq(A, lv, rcond=None)[0]
        out['lit_x'] = float(coef[1])      # luma per half box toward the right
        out['lit_y'] = float(-coef[2])     # luma per half box toward the top
        thr = np.percentile(lv, 95)
        hi = lv >= thr
        out['hl_dx'] = float(xn[hi].mean() - xn.mean())
        out['hl_dy'] = float(yn[hi].mean() - yn.mean())
    # alpha
    semi = vis & (al < 255)
    out['alpha_levels'] = int(len(np.unique(al[vis])))
    out['semi_share'] = float(semi.sum() / n)
    if semi.sum():
        vrim = vis & ~erode(vis)
        out['semi_rim'] = float((semi & vrim).sum() / semi.sum())
        out['semi_dark'] = float((L[semi] < 64).mean())
        out['semi_bright'] = float((L[semi] > 160).mean())
        out['shadow_share'] = float((semi & (L < 64)).sum() / n)
    # form
    ys, xs = np.nonzero(vis)
    out['art_w'] = int(xs.max() - xs.min() + 1)
    out['art_h'] = int(ys.max() - ys.min() + 1)
    out['margin_r'] = int(W - 1 - xs.max())
    out['margin_b'] = int(H - 1 - ys.max())
    out['margin_l'] = int(xs.min())
    out['margin_t'] = int(ys.min())
    out['fill'] = n / float(out['art_w'] * out['art_h'])
    out['lean'] = lean(a) if out['art_h'] >= 16 else None
    if n >= 16:
        # main axis of the silhouette: 0 = flat, 45 = rising to the right (the diagonal of a weapon), 90 = upright
        cy, cx = ys.mean(), xs.mean()
        cov = np.cov(np.stack([xs - cx, cy - ys]))
        ev, evec = np.linalg.eigh(cov)
        vx, vy = evec[:, 1]
        ang = math.degrees(math.atan2(vy, vx)) % 180.0
        out['axis_deg'] = ang
        out['elong'] = float(math.sqrt(max(ev[1], 1e-6) / max(ev[0], 1e-6)))
    # texture
    innerv = inner if inner.sum() >= 8 else solid
    box = np.zeros_like(L)
    bc = np.zeros_like(L)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            box += shift(Ls, dy, dx)
            bc += shift(solid.astype(np.float32), dy, dx)
    mean3 = box / np.maximum(bc, 1)
    out['noise'] = float(np.abs(L - mean3)[innerv].mean())
    up, dn, lf, rt = shift(L, 1, 0), shift(L, -1, 0), shift(L, 0, 1), shift(L, 0, -1)
    d1, d2, d3, d4 = shift(L, 1, 1), shift(L, 1, -1), shift(L, -1, 1), shift(L, -1, -1)
    t = 12.0
    hi4 = (up > L + t) & (dn > L + t) & (lf > L + t) & (rt > L + t)
    lo4 = (up < L - t) & (dn < L - t) & (lf < L - t) & (rt < L - t)
    diag = (np.abs(d1 - L) < t) & (np.abs(d2 - L) < t) & (np.abs(d3 - L) < t) & (np.abs(d4 - L) < t)
    deepv = erode(inner) if erode(inner).sum() >= 8 else innerv
    out['dither'] = float(((hi4 | lo4) & diag)[deepv].mean())
    # same-colour clusters (4-connected): count by the Euler number V - E + F of each colour's pixels
    K = np.where(solid, keys, -1)
    eh = (K[:, :-1] == K[:, 1:]) & (K[:, :-1] >= 0)
    ev = (K[:-1, :] == K[1:, :]) & (K[:-1, :] >= 0)
    fq = eh[:-1, :] & eh[1:, :] & ev[:, :-1] & ev[:, 1:]
    comps = max(1, ns - int(eh.sum()) - int(ev.sum()) + int(fq.sum()))
    out['cluster'] = ns / float(comps)
    same = np.zeros(K.shape, bool)
    for dy, dx in N4:
        same |= (shift(K, dy, dx, -2) == K)
    out['lone'] = float((~same & solid).sum() / ns)
    brk = np.ones(K.shape, bool)
    brk[:, 1:] = (K[:, 1:] != K[:, :-1])
    rid = np.cumsum(brk.ravel()).reshape(K.shape)
    rlen = np.bincount(rid.ravel())
    run = (rlen[rid] >= 6) & solid
    out['flat_runs'] = float(run[solid].sum() / ns)
    vn = np.zeros(vis.shape, np.int32)
    for dy, dx in N8:
        vn += shift(vis, dy, dx, False)
    iso = vis & (vn == 0)
    diffall = np.ones(L.shape, bool)
    for dy, dx in N8:
        diffall &= np.abs(shift(L, dy, dx) - L) > 48
    out['specks'] = float((iso.sum() + (diffall & inner).sum()) / n)
    # ground: tiling error (wrap edges against inside neighbours), only for a full opaque tile
    if ground and solid.all() and H >= 8 and W >= 8:
        inside = (np.abs(np.diff(L, axis=1)).mean() + np.abs(np.diff(L, axis=0)).mean()) / 2
        edge = (np.abs(L[:, 0] - L[:, -1]).mean() + np.abs(L[0, :] - L[-1, :]).mean()) / 2
        out['seam'] = float(edge / max(1.0, inside))
    out['transparent'] = 1.0 - n / float(H * W)
    out['rim_rough'] = float(nrim / math.sqrt(ns)) if ns else None
    return {k: r3(v) for k, v in out.items()}


def frame_change(a, b):
    """share of the pixels visible in either frame whose colour or alpha changed visibly"""
    va, vb = a[..., 3] > 0, b[..., 3] > 0
    u = va | vb
    if not u.any():
        return 0.0
    dl = np.abs(luma(a[..., :3]) - luma(b[..., :3]))
    da = np.abs(a[..., 3].astype(np.int32) - b[..., 3].astype(np.int32))
    ch = ((dl > 8) & va & vb) | (da > 64)
    return float(ch[u].sum() / u.sum())


def seq_metrics(frames, ms=None):
    """the animation numbers of a list of pictures (one loop) and their durations (ms, one or a list)"""
    out = {'phases': len(frames)}
    if ms is not None:
        m = list(ms) if isinstance(ms, (list, tuple)) else [ms] * len(frames)
        out['ms'] = float(np.median(m))
        out['loop_ms'] = float(sum(m))
    if len(frames) < 2:
        return out
    ch = [frame_change(frames[i], frames[i + 1]) for i in range(len(frames) - 1)]
    out['change'] = float(np.mean(ch))
    last = frame_change(frames[-1], frames[0])
    out['closure'] = last / max(1e-6, out['change'])
    out['equal_frames'] = int(sum(1 for c in ch if c == 0.0))
    area = np.array([float((f[..., 3] > 0).sum()) for f in frames])
    if area.max() > 0:
        out['area_range'] = float((area.max() - area.min()) / max(1.0, area.mean()))
        out['fade_last'] = float(area[-1] / area.max())
        out['peak_at'] = float(int(area.argmax()) / (len(frames) - 1))
        fm = frame_metrics(frames[-1]) if area[-1] >= 8 else None
        out['tail_dither'] = fm['dither'] if fm else 0.0
    return {k: r3(v) for k, v in out.items()}


# ------------------------------------------------------------------------------------------------------------------- kinds
def classify(cat, flags, w, h, phases, art_h=None):
    """the craft kind of a dat thing: cat 'i', 'o', 'e' or 'm', flags by datspr names"""
    if cat == 'o':
        return 'outfit_%d' % min(4, max(w, h))
    if cat == 'e':
        return 'effect'
    if cat == 'm':
        return 'missile'
    if 'ground' in flags:
        return 'liquid' if phases > 1 else 'ground'
    if 'clip' in flags:
        return 'border'
    mk = flags.get('market')
    mcat = mk[0] if isinstance(mk, tuple) else None
    if 'container' in flags or mcat in CONTAINER_MARKET:
        return 'container'
    if 'cloth' in flags or mcat in WEAR_MARKET:
        return 'wear'
    if 'light' in flags and 'pickupable' not in flags:
        return 'light'
    if 'hangable' in flags or 'hookS' in flags or 'hookE' in flags:
        return 'hangable'
    if 'bottom' in flags and 'notwalkable' in flags:
        return 'wall'
    if 'pickupable' in flags:
        return 'item'
    if w * h > 1:
        return 'decor_multi'
    if 'notwalkable' in flags and (art_h is None or art_h >= 24):
        return 'decor_large'
    return 'decor_small'


def start_frame(frames):
    """the index of the first frame with enough drawing (START_SHARE of the fullest, MIN_PX at least), None when no frame has"""
    area = [int((f[..., 3] > 0).sum()) for f in frames]
    if not area or max(area) < MIN_PX:
        return None
    return next(i for i, n in enumerate(area) if n >= MIN_PX and n >= START_SHARE * max(area))


def measure(frames, kind=None, ms=None, variants=None, start=0):
    """the look of frame `start`, the animation numbers when there are 2+ frames, the variant difference of a ground"""
    fm = frame_metrics(frames[start], ground=kind in ('ground', 'liquid'))
    if fm is None:
        return None
    res = dict(fm)
    if len(frames) > 1 or ms is not None:
        res.update(seq_metrics(frames, ms))
    if variants and len(variants) > 1:
        res['variants'] = len(variants)
        res['variant_diff'] = r3(np.mean([frame_change(variants[0], b) for b in variants[1:]]))
    return res


# --------------------------------------------------------------------------------------------------------------- the bar
def load_bar(path=None):
    with open(path or BAR) as f:
        return json.load(f)


def style_of(res):
    return 'palette' if (res.get('colours') or 0) < PALETTE_MAX else 'painted'


def check(res, kind, bar, style=None):
    """[(metric, value, lo, hi, ok, fix)] for the checked numbers of the kind, in the bands of its style (palette or painted,
    by its colour count unless given) when the bar has them"""
    k = bar['kinds'].get(kind)
    if k is None:
        raise SystemExit('unknown kind %r (kinds: %s)' % (kind, ', '.join(sorted(bar['kinds']))))
    style = style or style_of(res)
    checks = k.get('styles', {}).get(style, {}).get('check') or k.get('check', {})
    rows = []
    for m, band in sorted(checks.items()):
        v = res.get(m)
        if v is None:
            continue
        lo, hi = band.get('lo'), band.get('hi')
        low = lo is not None and v < lo
        high = hi is not None and v > hi
        fix = ''
        if low or high:
            pair = HINTS.get(m, ('below the library band', 'above the library band'))
            fix = pair[1 if high else 0] or ('above the library band' if high else 'below the library band')
        rows.append((m, v, lo, hi, not (low or high), fix))
    return rows


def _band(lo, hi):
    f = lambda x: '-' if x is None else ('%g' % x)
    return '%s..%s' % (f(lo), f(hi))


def print_rows(name, kind, rows, allow, out=None, style=''):
    out = out or sys.stdout
    off = [r for r in rows if not r[4]]
    verdict = 'PASS' if len(off) <= allow else 'FAIL'
    out.write('%s  %s  kind %s %s %d of %d rows off\n' % (verdict, name, kind, style, len(off), len(rows)))
    for m, v, lo, hi, ok, fix in rows:
        if not ok:
            out.write('  OFF  %-14s %-8g (band %s)  fix: %s\n' % (m, v, _band(lo, hi), fix))
    return verdict == 'PASS'


# ----------------------------------------------------------------------------------------------------------------- input
def load_png(path, cell=None):
    from PIL import Image
    a = np.array(Image.open(path).convert('RGBA'))
    H, W = a.shape[:2]
    if cell is None:
        cell = H if (W > H and W % H == 0) else None
    if cell and W % cell == 0 and H % cell == 0 and (W > cell or H > cell):
        return [a[y:y + cell, x:x + cell] for y in range(0, H, cell) for x in range(0, W, cell)]
    return [a]


def parse_ids(text):
    """'123,130-132,o:5,e:7' -> [('i', 123), ('i', 130), ...]"""
    out = []
    for part in text.split(','):
        part = part.strip()
        if not part:
            continue
        cat = 'i'
        if ':' in part:
            cat, part = part.split(':', 1)
            cat = cat[0].lower()
        if '-' in part:
            a, b = part.split('-', 1)
            out += [(cat, i) for i in range(int(a), int(b) + 1)]
        else:
            out.append((cat, int(part)))
    return out


def pair_thing(dat, spr, cat, tid, max_phases=None, pattern=None):
    """(frames of group 0, ms list or None, ground variants, flags, w, h) of a thing of a datspr pair: south, layer 0; every
    phase unless max_phases says fewer, the first pattern (an outfit's south) unless `pattern` (x, y) says another"""
    lst = {'i': dat.items, 'o': dat.outfits, 'e': dat.effects, 'm': dat.missiles}[cat]
    first = 100 if cat == 'i' else 1
    t = lst[tid - first]
    g = t.groups[0]
    w, h, _exact, layers, px, py, pz, ph, sp, anim = g

    def pic(x, y, p):
        img = np.zeros((h * 32, w * 32, 4), np.uint8)
        for hh in range(h):
            for ww in range(w):
                i = ((((((p * pz) * py + y) * px + x) * layers) * h + hh) * w + ww)
                a = spr.sprite(sp[i]) if i < len(sp) else None
                if a is not None:
                    y0, x0 = (h - 1 - hh) * 32, (w - 1 - ww) * 32
                    sub = img[y0:y0 + 32, x0:x0 + 32]
                    m = a[..., 3] > 0
                    sub[m] = a[m]
        return img
    x0, y0 = pattern or (2 if (cat == 'o' and px >= 4) else 0, 0)
    frames = [pic(x0, y0, p) for p in range(min(ph, max_phases or ph))]
    ms = list(anim[3][0::2][:len(frames)]) if anim else None
    variants = [pic(x, y, 0) for y in range(min(py, 4)) for x in range(min(px, 4))] if 'ground' in t.flags else None
    return frames, ms, variants, t.flags, w, h


def directions(dat, cat, tid):
    """[(name, pattern)] a thing is measured in: the eight of a missile with 3 x 3 patterns, else its one picture"""
    if cat == 'm':
        g = dat.missiles[tid - 1].groups[0]
        if g[4] >= 3 and g[5] >= 3:
            return list(DIRS.items())
    return [('', None)]


def read_thing(dat, spr, cat, tid, kind=None):
    """[{dir, frame, kind, metrics}] of a thing as the game draws it, one a direction; frame and metrics None when it is empty"""
    out = []
    for name, pattern in directions(dat, cat, tid):
        frames, ms, variants, flags, w, h = pair_thing(dat, spr, cat, tid, pattern=pattern)
        start = start_frame(frames)
        res = None if start is None else measure(frames, None, ms, variants, start)
        k = kind or classify(cat, flags, w, h, len(frames), res and res.get('art_h'))
        if res and k in ('ground', 'liquid'):
            res.update(frame_metrics(frames[start], ground=True) or {})
        out.append({'dir': name, 'frame': start, 'kind': k, 'metrics': res})
    return out


# ------------------------------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    for nm in ('check', 'measure'):
        p = sub.add_parser(nm)
        p.add_argument('--kind', required=(nm == 'check'), choices=KINDS)
        p.add_argument('--cell', type=int)
        p.add_argument('--ms', type=int)
        p.add_argument('--allow', type=int, default=3)
        p.add_argument('--style', choices=STYLES)
        p.add_argument('files', nargs='+')
    p = sub.add_parser('dat')
    p.add_argument('dat')
    p.add_argument('spr')
    p.add_argument('--ids', required=True)
    p.add_argument('--kind', choices=KINDS)
    p.add_argument('--allow', type=int, default=3)
    p.add_argument('--style', choices=STYLES)
    p.add_argument('--json', action='store_true')
    sub.add_parser('kinds')
    a = ap.parse_args(argv)
    if a.cmd == 'kinds':
        bar = load_bar()
        for k in KINDS:
            e = bar['kinds'].get(k, {})
            print('%-12s n %-6s checks %s' % (k, e.get('n', 0), ', '.join(sorted(e.get('check', {})))))
        return 0
    if a.cmd in ('check', 'measure'):
        bar = load_bar() if a.cmd == 'check' else None
        ok = True
        for f in a.files:
            frames = load_png(f, a.cell)
            res = measure(frames, a.kind, a.ms)
            if res is None:
                print('EMPTY  %s' % f)
                ok = False
                continue
            if a.cmd == 'measure':
                print(json.dumps({'file': f, 'kind': a.kind, 'metrics': res}, sort_keys=True))
            else:
                ok &= print_rows(f, a.kind, check(res, a.kind, bar, a.style), a.allow, style=a.style or style_of(res))
        return 0 if ok else 1
    sys.path.insert(0, HERE)
    import datspr
    dat, spr = datspr.Dat(a.dat), datspr.Spr(a.spr)
    bar = load_bar()
    ok = True
    for cat, tid in parse_ids(a.ids):
        thing = '%s:%d' % (cat, tid)
        rows = read_thing(dat, spr, cat, tid, a.kind)
        bad = []
        for r in rows:
            name, res = (thing + ' ' + r['dir']).strip(), r['metrics']
            if res is None:
                print('FAIL  %s  kind %s EMPTY: no frame has %d visible pixels' % (name, r['kind'], MIN_PX))
                bad.append(r['dir'])
            elif a.json:
                print(json.dumps(dict(r, thing=thing), sort_keys=True))
            elif not print_rows(name, r['kind'], check(res, r['kind'], bar, a.style), a.allow, style=a.style or style_of(res)):
                bad.append(r['dir'])
        if len(rows) > 1 and not a.json:
            print('%s  %s  %d of %d directions fail%s' % ('FAIL' if bad else 'PASS', thing, len(bad), len(rows),
                                                          ': ' + ', '.join(bad) if bad else ''))
        ok &= not bad
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
