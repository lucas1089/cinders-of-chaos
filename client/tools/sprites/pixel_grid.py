#!/usr/bin/env python3
# Parts of this file adapt Dotsmith (repository michyaraque/dotsmith), under this licence:
#
# MIT License
#
# Copyright (c) 2026 Michael Araque
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Picture to a clean pixel grid (O781; docs/SPRITE_FORGE.md "pixel_grid.py").

An AI drop (PixelLab, a local model) often comes back larger than its art: every art pixel painted as an s x s block,
the blocks a little noisy, the grid shifted by a pixel or two, the edge blended into a flat backdrop. This tool brings it
back to one art pixel per pixel, before item_post.py / oblique_lean.py / style_check.py. It paints nothing.

    python3 -I pixel_grid.py scale IN.png                  # prints the block size and grid phase it finds
    python3 -I pixel_grid.py clean IN.png OUT.png [--scale auto|N] [--colours 24] [--theme NAME] [--no-key] [--speck 3]
                                                  [--method auto|vote|median]

Steps of `clean`, in order:
  1. backdrop: the exact key #ff00ff anywhere, and a flat border colour (the channel median of the border, half the
     border or more within KEY_TOL of it, |dr| + |dg| + |db|; a border of the exact key that a blur or JPEG left near it
     is the key) flood filled from the border within KEY_TOL, enclosed holes when within KEY_TOL / 2 (the gap between
     two legs), then its blended rim: a rim pixel that reads as less than half art (the backdrop mixed with its inner
     neighbour) goes too (key_fringe);
  2. scale: an exact nearest upscale (every s x s block one colour, at most 0.1 % off) is found first; else the block
     size of a painted render from where its colour edges fall (painted_scale: only the peak of each edge along a row
     or column, over the noise, counts, so a blur or JPEG does not spread it; the largest period whose edges gather on
     one phase as well as the best one); `--scale N` forces it;
  3. phase: the offset (0 to s - 1 a side) where the blocks are flattest (least spread of colour inside a block);
  4. one pixel per block. A painted or forced scale with a colour cap (`--method auto`): the vote. The picture is
     reduced to the cap first (k-means in Lab on the median of each block's core, started from the median cut, three
     times the cap, then the nearest centres merged), then each block takes the colour most of its pixels fall on (the
     core counts 1, the rim CELL_RIM); a blended rim colour near the backdrop goes. An exact upscale, a native picture or
     `--colours 0`: the median of each channel. Alpha 0 or 255 (docs/SPRITE_STYLE.md); a transparent pixel carries no
     colour;
  5. specks: opaque islands (8-connected) under `--speck` px dropped (no lone pixels, no two-pixel specks);
  6. palette: `--theme` snaps every colour to that theme of style_palettes.json (style_check.snap), else median cut to
     at most `--colours` (item_post.clamp; 0 keeps every colour; a vote is already under the cap).
Same input, same bytes: no randomness.

Parts adapt the depixel and the upscale check of Dotsmith (MIT, Copyright (c) 2026 Michael Araque,
https://github.com/michyaraque/dotsmith, commit 4e33791): the grid phase search, the block median, the upscale test.
Rewritten in Python here; docs/CREDITS.md. Needs numpy and Pillow (the fx venv of CI).
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import item_post  # noqa: E402

KEY = (255, 0, 255)       # the spr colour key
KEY_TOL = 60              # |dr| + |dg| + |db| to the measured backdrop
BORDER_SHARE = 0.5        # the backdrop covers at least this share of the border
EXACT_SCALES = (32, 16, 8, 4, 2)
MIN_CELLS = 8             # a scale leaves at least 8 art pixels a side
EXACT_OFF = 0.001         # share of pixels an exact upscale may miss (compression noise)
PAINTED_SCALES = range(2, 17)
CONC_MIN = 0.35          # below this the edges do not sit on any grid: a native picture
CONC_TIE = 0.85
NOISE_MULT = 3.0          # an edge peak stands this many times over the median change
NOISE_FLOOR = 24.0        # and over this much change (sum of the four premultiplied channels)
FRINGE_PASSES = 2
RIM_KEY = 2.5            # a rim colour this near the backdrop (x KEY_TOL) is its blend
FRINGE_SHARE = 0.5        # a rim pixel with less than half of its inner neighbour's colour is backdrop
SPECK = 3
KMEANS_ITERS = 24
KMEANS_OVER = 3           # k-means runs with 3 x the colours asked, then the nearest centres merge
MERGE_DE = 4.0            # two centres nearer than this in Lab are one colour split by noise
CELL_RIM = 0.25           # weight of a block's rim pixels in the colour vote (the core counts 1)


def load(path):
    return np.array(Image.open(path).convert('RGBA'))


def save(a, path):
    Image.fromarray(a.astype(np.uint8), 'RGBA').save(path)


# ------------------------------------------------------------------------------------------------------------- backdrop
def border_pixels(a):
    h, w = a.shape[:2]
    return np.concatenate([a[0], a[h - 1], a[1:h - 1, 0], a[1:h - 1, w - 1]])


def backdrop_colour(a, tol=KEY_TOL):
    """the flat border colour (rgb ints, the channel median of the opaque border) when BORDER_SHARE of the whole
    border lies within tol of it, else None."""
    b = border_pixels(a)
    opaque = b[b[:, 3] >= 128][:, :3].astype(int)
    if len(opaque) < BORDER_SHARE * len(b):
        return None
    col = np.median(opaque, axis=0).astype(int)
    near = (np.abs(opaque - col).sum(-1) < tol).sum()
    if near < BORDER_SHARE * len(b):
        return None
    return tuple(int(v) for v in col)


def key_out(a, tol=KEY_TOL):
    """a copy with the exact key, a flat border backdrop and its blended fringe made transparent; (out, backdrop or
    None). A backdrop of the exact key that a blur or JPEG left near the key is the key itself."""
    out = a.copy()
    rgb = out[..., :3].astype(int)
    exact = (rgb[..., 0] == KEY[0]) & (rgb[..., 1] == KEY[1]) & (rgb[..., 2] == KEY[2]) & (out[..., 3] > 0)
    out[exact] = 0
    col = backdrop_colour(out, tol)
    if col is None and exact.any() and (border_pixels(exact[..., None])[:, 0]).any():
        col = KEY
    if col is None:
        return out, None
    near = (np.abs(rgb - np.array(col)).sum(-1) < tol) & (out[..., 3] >= 128)
    h, w = near.shape
    way = near | exact
    seen = np.zeros_like(near)
    stack = [(y, x) for x in range(w) for y in (0, h - 1) if way[y, x]]
    stack += [(y, x) for y in range(h) for x in (0, w - 1) if way[y, x]]
    while stack:
        y, x = stack.pop()
        if seen[y, x]:
            continue
        seen[y, x] = True
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w and way[yy, xx] and not seen[yy, xx]:
                stack.append((yy, xx))
    out[seen] = 0
    hole = (np.abs(rgb - np.array(col)).sum(-1) < tol // 2) & (out[..., 3] >= 128)
    out[hole] = 0                      # enclosed holes (between legs, inside a ring) only when nearly exact
    for _ in range(FRINGE_PASSES):
        out = key_fringe(out, col, tol)
    return out, col


def key_fringe(a, col, tol=KEY_TOL):
    """the blended rim between the keyed backdrop and the art made transparent.

    A rim pixel c (opaque, its neighbour on one side keyed) is read as a mix of the backdrop B and its inner neighbour N
    on the other side: c = B + t (N - B). With t under FRINGE_SHARE and a small rest |c - B - t (N - B)| it is more
    backdrop than art, so it goes. An inner neighbour near the backdrop proves nothing and keeps the pixel."""
    out = a.copy()
    rgb = a[..., :3].astype(float)
    op = a[..., 3] >= 128
    bk = np.array(col, float)
    h, w = op.shape
    go = np.zeros_like(op)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if h < 3 or w < 3:
            continue
        # p at [y, x], the keyed side at [y - dy, x - dx], the inner side at [y + dy, x + dx]
        P = (slice(1, h - 1), slice(1, w - 1))
        Kd = (slice(1 - dy, h - 1 - dy), slice(1 - dx, w - 1 - dx))
        In = (slice(1 + dy, h - 1 + dy), slice(1 + dx, w - 1 + dx))
        c = rgb[P] - bk
        v = rgb[In] - bk
        vv = (v * v).sum(-1)
        t = (c * v).sum(-1) / np.maximum(vv, 1e-9)
        rest = np.abs(c - t[..., None] * v).sum(-1)
        hit = (op[P] & ~op[Kd] & op[In] & (np.abs(v).sum(-1) > tol) & (t < FRINGE_SHARE) & (rest < tol))
        go[P] |= hit
    out[go] = 0
    return out


# ---------------------------------------------------------------------------------------------------------------- scale
def exact_scale(a):
    """the largest nearest-neighbour upscale factor of a (1 when it is native)."""
    h, w = a.shape[:2]
    for s in EXACT_SCALES:
        if w % s or h % s or w // s < MIN_CELLS or h // s < MIN_CELLS:
            continue
        top = a[::s, ::s].repeat(s, 0).repeat(s, 1)
        off = np.any(top != a, axis=-1).sum()
        if off <= EXACT_OFF * w * h:
            return s
    return 1


def edge_energy(a):
    """(column energy, row energy): colour change between a pixel and its left / upper neighbour, alpha weighted."""
    f = a.astype(float)
    f = np.concatenate([f[..., :3] * (f[..., 3:] / 255.0), f[..., 3:]], -1)
    ex = np.abs(np.diff(f, axis=1)).sum(-1).sum(0)       # change at column x+1
    ey = np.abs(np.diff(f, axis=0)).sum(-1).sum(1)
    return np.concatenate([[0], ex]), np.concatenate([[0], ey])


def _peaks(d):
    """d: (rows, n) colour change between neighbours along a row. Only the peak of each edge, above the noise, counts:
    a blur spreads one art edge over two or three changes, noise and JPEG put small changes everywhere."""
    on = d[d > 0]
    if not len(on):
        return np.zeros(d.shape[1])
    thr = max(NOISE_MULT * float(np.median(on)), NOISE_FLOOR)
    left = np.pad(d, ((0, 0), (1, 0)))[:, :-1]
    right = np.pad(d, ((0, 0), (0, 1)))[:, 1:]
    keep = (d > thr) & (d >= left) & (d > right)
    return np.where(keep, d, 0.0).sum(0)


def edge_peaks(a):
    """(column profile, row profile) of the edge peaks: at x the edges between columns x - 1 and x."""
    f = a.astype(float)
    f = np.concatenate([f[..., :3] * (f[..., 3:] / 255.0), f[..., 3:]], -1)
    dx = np.abs(np.diff(f, axis=1)).sum(-1)
    dy = np.abs(np.diff(f, axis=0)).sum(-1)
    return np.concatenate([[0], _peaks(dx)]), np.concatenate([[0], _peaks(dy.T)])


def _concentration(ex, ey, s):
    total = ex.sum() + ey.sum()
    bx = max(ex[p::s].sum() for p in range(s))
    by = max(ey[p::s].sum() for p in range(s))
    share = (bx + by) / total
    return (share - 1.0 / s) / (1 - 1.0 / s)


def painted_scale(a):
    """(scale, concentration) of a painted render: the period whose colour edges gather on one phase.

    The edges are the peaks of the colour change along every row and column (edge_peaks), so a blur of a pixel or JPEG
    noise does not spread them. share(s) = the peak energy on the best phase of period s; noise puts 1 / s of itself
    there by chance, so the concentration (share - 1 / s) / (1 - 1 / s) leaves it out. The true size and its divisors
    gather every edge (the same concentration), a multiple about half of them: the largest period within CONC_TIE of the
    best wins. A plain change sum (edge_energy) is the fallback when no peak stands out."""
    h, w = a.shape[:2]
    scales = [s for s in PAINTED_SCALES if w // s >= MIN_CELLS and h // s >= MIN_CELLS]
    if not scales:
        return 1, 0.0
    for ex, ey in (edge_peaks(a), edge_energy(a)):
        if ex.sum() + ey.sum() <= 0:
            continue
        conc = {s: _concentration(ex, ey, s) for s in scales}
        best = max(conc.values())
        if best < CONC_MIN:
            continue
        s = max(k for k, v in conc.items() if v >= CONC_TIE * best)
        return s, conc[s]
    return 1, 0.0


def flattest_phase(a, s):
    """(dy, dx) where the s x s blocks are flattest: the least mean colour spread inside a block."""
    h, w = a.shape[:2]
    pad = np.pad(a.astype(float), ((0, s), (0, s), (0, 0)), mode='edge')
    best = None
    for dy in range(s):
        for dx in range(s):
            hh, ww = (h - dy) // s, (w - dx) // s
            if hh < 1 or ww < 1:
                continue
            blk = pad[dy:dy + hh * s, dx:dx + ww * s].reshape(hh, s, ww, s, 4)
            score = blk.std(axis=(1, 3)).mean()
            if best is None or score < best[0] - 1e-9:
                best = (score, dy, dx)
    return best[1], best[2]


def find_grid(a, scale='auto'):
    """(scale, dy, dx, how)."""
    if scale != 'auto':
        s = int(scale)
        how = 'forced'
    else:
        s = exact_scale(a)
        how = 'exact upscale'
        if s == 1:
            s, _lift = painted_scale(a)
            how = 'painted render' if s > 1 else 'native'
    if s == 1:
        return 1, 0, 0, how
    if how == 'exact upscale':
        return s, 0, 0, how
    dy, dx = flattest_phase(a, s)
    return s, dy, dx, how


def depixel(a, s, dy=0, dx=0):
    """one pixel per s x s block from (dy, dx): channel median, alpha cut 0 / 255."""
    if s == 1:
        out = a.copy()
    else:
        h, w = a.shape[:2]
        hh, ww = (h - dy) // s, (w - dx) // s
        blk = a[dy:dy + hh * s, dx:dx + ww * s].reshape(hh, s, ww, s, 4).transpose(0, 2, 1, 3, 4)
        blk = blk.reshape(hh, ww, s * s, 4).astype(float)
        out = np.floor(np.median(blk, axis=2) + 0.5).clip(0, 255).astype(np.uint8)
    out = item_post.cut_alpha(out)
    out[out[..., 3] == 0] = 0
    return out


def to_lab(rgb):
    """sRGB 0..255 (n, 3) -> CIE Lab (D65), so a colour distance is about what the eye sees."""
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], -1)


def _nearest(lab, centres):
    """index of the nearest centre of each row, in chunks so a large drop stays small in memory."""
    out = np.empty(len(lab), np.int64)
    for i in range(0, len(lab), 65536):
        d = ((lab[i:i + 65536, None, :] - centres[None, :, :]) ** 2).sum(-1)
        out[i:i + 65536] = d.argmin(1)
    return out


def kmeans_lab(px, k, weights=None, iters=KMEANS_ITERS):
    """(k or fewer centres as rgb ints, the centres in Lab): k-means in Lab of the rgb pixels px (n, 3).

    The start is the median cut palette of the same pixels (no randomness: same input, same centres). Each centre ends
    as the weighted mean rgb of its members; a centre with no member is dropped."""
    px = np.asarray(px, np.uint8)
    w = np.ones(len(px)) if weights is None else np.asarray(weights, float)
    uniq, inv = np.unique(px, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    uw = np.bincount(inv, weights=w, minlength=len(uniq))
    if len(uniq) <= k:
        return uniq.astype(int), to_lab(uniq)
    strip = Image.fromarray(px.reshape(1, -1, 3), 'RGB')
    q = strip.quantize(colors=k, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    start = np.array(q.getpalette()[:3 * k], float).reshape(-1, 3)
    centres = to_lab(start)
    ulab = to_lab(uniq)
    urgb = uniq.astype(float)
    lab_c = centres
    rgb_c = start
    last = None
    for _ in range(iters):
        idx = _nearest(ulab, lab_c)
        if last is not None and np.array_equal(idx, last):
            break
        last = idx
        n = np.bincount(idx, weights=uw, minlength=len(lab_c))
        live = n > 0
        lab_c = np.stack([np.bincount(idx, weights=uw * ulab[:, j], minlength=len(n)) for j in range(3)], -1)
        rgb_c = np.stack([np.bincount(idx, weights=uw * urgb[:, j], minlength=len(n)) for j in range(3)], -1)
        lab_c = lab_c[live] / n[live, None]
        rgb_c = rgb_c[live] / n[live, None]
    return np.floor(rgb_c + 0.5).clip(0, 255).astype(int), lab_c


def reduce_colours(px, colours, merge=MERGE_DE):
    """(rgb ints, Lab) of at most `colours` colours for the pixels px: k-means with more centres than asked
    (KMEANS_OVER x), then the two nearest centres in Lab merged (weighted by their pixels) until `colours` are left and no
    two lie within `merge` (a texture whose stones differ by a tint asks for less). k-means alone splits a large area into shades and merges the small accents; over-split and
    merge keeps a small accent that is far from the rest."""
    px = np.asarray(px, np.uint8)
    k0 = max(KMEANS_OVER * colours, colours + 8)
    rgb_c, lab_c = kmeans_lab(px, k0)
    n = np.bincount(_nearest(to_lab(px), lab_c), minlength=len(lab_c)).astype(float)
    rgb_c = rgb_c.astype(float)
    lab_c = lab_c.astype(float)
    while len(lab_c) > 1:
        d = ((lab_c[:, None, :] - lab_c[None, :, :]) ** 2).sum(-1)
        d[np.diag_indices(len(d))] = np.inf
        i, j = np.unravel_index(int(d.argmin()), d.shape)
        if len(lab_c) <= colours and d[i, j] >= merge ** 2:
            break
        i, j = min(i, j), max(i, j)
        t = n[i] + n[j]
        wi, wj = (n[i] / t, n[j] / t) if t > 0 else (0.5, 0.5)
        lab_c[i] = wi * lab_c[i] + wj * lab_c[j]
        rgb_c[i] = wi * rgb_c[i] + wj * rgb_c[j]
        n[i] = t
        keep = np.arange(len(lab_c)) != j
        lab_c, rgb_c, n = lab_c[keep], rgb_c[keep], n[keep]
    return np.floor(rgb_c + 0.5).clip(0, 255).astype(int), lab_c


def cell_weights(s):
    """(s, s) weight of each pixel of a block: the core 1, the rim CELL_RIM (a blur or a shifted edge sits on the rim)."""
    wt = np.full((s, s), CELL_RIM if s >= 3 else 1.0)
    if s >= 3:
        wt[1:s - 1, 1:s - 1] = 1.0
    return wt


def vote(a, s, dy=0, dx=0, colours=24, backdrop=None):
    """one pixel per s x s block from (dy, dx), for noisy or blurred renders: the whole picture is reduced to at most
    `colours` colours first (reduce_colours), then each block takes the colour most of its pixels fall on (the core counts,
    the rim a little), not a mean or a median that a blur or JPEG drags off every art colour. A block is opaque when its
    weighted share of opaque pixels is half or more; a transparent pixel carries no colour. With the backdrop given, a
    blended rim colour near it goes (drop_rim_backdrop)."""
    h, w = a.shape[:2]
    hh, ww = (h - dy) // s, (w - dx) // s
    blk = a[dy:dy + hh * s, dx:dx + ww * s].reshape(hh, s, ww, s, 4).transpose(0, 2, 1, 3, 4).reshape(hh, ww, s * s, 4)
    wt = cell_weights(s).reshape(-1)
    opq = blk[..., 3] >= 128
    share = (opq * wt).sum(-1) / wt.sum()
    on = share >= 0.5
    out = np.zeros((hh, ww, 4), np.uint8)
    if not on.any():
        return out
    cells = blk[on]                                    # (m, s*s, 4)
    copq = cells[..., 3] >= 128
    core = copq & (wt >= 1.0)[None, :]
    # the samples of the k-means: the median of each block's opaque core (its opaque pixels when the core is clear),
    # so the noise of a block is gone before the colours are counted
    has = core.any(1)
    pick = np.where(has[:, None], core, copq)
    c = np.where(pick[..., None], cells[..., :3].astype(float), np.nan)
    fit = np.floor(np.nanmedian(c, 1) + 0.5).clip(0, 255).astype(np.uint8)
    rgb_c, lab_c = reduce_colours(fit, colours)
    flat = cells[..., :3].reshape(-1, 3)
    idx = _nearest(to_lab(flat), lab_c).reshape(cells.shape[0], -1)
    m, k = cells.shape[0], len(lab_c)
    score = np.zeros((m, k))
    rows = np.repeat(np.arange(m), cells.shape[1])
    np.add.at(score, (rows, idx.reshape(-1)), (copq * wt[None, :]).reshape(-1))
    win = score.argmax(1)                              # ties go to the lower index: same input, same bytes
    col = np.zeros((m, 4), np.uint8)
    col[:, :3] = rgb_c[win]
    col[:, 3] = 255
    out[on] = col
    if backdrop is not None:
        out = drop_rim_backdrop(out, backdrop)
    return out


def drop_rim_backdrop(a, backdrop, tol=KEY_TOL):
    """a colour within RIM_KEY x tol of the backdrop that only ever sits on the rim of the art (every pixel of it
    touches a transparent pixel) is the backdrop's blend, not art: it goes. The same colour inside the art stays."""
    out = a.copy()
    on = out[..., 3] > 0
    d = np.abs(out[..., :3].astype(int) - np.array(backdrop)).sum(-1)
    pad = np.pad(on, 1)
    inner = pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]
    near = on & (d < RIM_KEY * tol)
    for c in np.unique(out[near][:, :3], axis=0):
        same = near & np.all(out[..., :3] == c, -1)
        if not (same & inner).any():
            out[same] = 0
    return out


def despeckle(a, speck=SPECK):
    out = a.copy()
    if speck <= 1:
        return out
    lab, n = item_post.label8(a[..., 3] > 0)
    if n:
        sizes = np.bincount(lab.ravel(), minlength=n + 1)
        small = (sizes < speck)
        small[0] = False
        out[small[lab]] = 0
    return out


def theme_palette(name):
    import style_check
    pal = style_check.load_palettes()['themes'][name]['palette']
    return np.array([style_check.unhex(c) for c in pal])


def palette(a, colours=24, theme=None):
    if theme:
        import style_check
        return style_check.snap(a, theme_palette(theme))
    if colours and colours > 0:
        return item_post.clamp(a, colours)
    return a


def clean(a, scale='auto', colours=24, theme=None, key=True, speck=SPECK, method='auto'):
    """(clean picture, facts)."""
    facts = {'in': '%dx%d' % (a.shape[1], a.shape[0])}
    b = a
    if key:
        b, col = key_out(a)
        facts['backdrop'] = '#%02x%02x%02x' % col if col else 'none'
    s, dy, dx, how = find_grid(b, scale)
    facts.update(scale=s, phase=(dy, dx), how=how)
    use_vote = method == 'vote' or (method == 'auto' and how != 'exact upscale')
    if s > 1 and use_vote and colours and colours > 0:
        out = vote(b, s, dy, dx, colours, col if key else None)
        facts['colour'] = 'vote'
    else:
        out = depixel(b, s, dy, dx)
        facts['colour'] = 'median'
    out = despeckle(out, speck)
    out = palette(out, colours, theme)
    facts['out'] = '%dx%d' % (out.shape[1], out.shape[0])
    facts['colours'] = int(len(np.unique(out[out[..., 3] > 0][:, :3], axis=0)))
    return out, facts


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('scale', help='print the block size and grid phase of a picture')
    s.add_argument('png')
    c = sub.add_parser('clean', help='picture -> one art pixel per pixel, hard alpha, palette')
    c.add_argument('png')
    c.add_argument('out')
    c.add_argument('--scale', default='auto', help='auto (default) or the block size')
    c.add_argument('--colours', type=int, default=24, help='median cut to at most N colours (0 keeps all)')
    c.add_argument('--theme', help='snap to a theme of style_palettes.json instead')
    c.add_argument('--no-key', action='store_true', help='keep the backdrop')
    c.add_argument('--speck', type=int, default=SPECK, help='drop opaque islands under N px')
    c.add_argument('--method', choices=('auto', 'vote', 'median'), default='auto',
                   help='one pixel per block: auto (vote for a painted render, median for an exact upscale), vote, median')
    args = p.parse_args(argv)
    a = load(args.png)
    if args.cmd == 'scale':
        b, col = key_out(a)
        sc, dy, dx, how = find_grid(b)
        print('%s: scale %d, phase dy %d dx %d (%s), backdrop %s' % (
            args.png, sc, dy, dx, how, '#%02x%02x%02x' % col if col else 'none'))
        return 0
    out, facts = clean(a, args.scale, args.colours, args.theme, not args.no_key, args.speck, args.method)
    save(out, args.out)
    print('%s -> %s: %s' % (args.png, args.out, ', '.join('%s %s' % kv for kv in facts.items())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
