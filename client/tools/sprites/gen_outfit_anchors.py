#!/usr/bin/env python3
"""Where each outfit stands, for the character select's big preview (client/MANIFEST.md "Character select").

usage: python3 -I client/tools/sprites/gen_outfit_anchors.py Tibia.dat Tibia.spr [--out PATH] [--check]

The character select draws a character 3 or 4 times its size on a stone dais. Our sprites are oblique: the body leans
up and left with its height, and its lowest pixel is often a cape tip, a weapon or a trailing robe, not the feet; some
looks float and have no feet at all. So the anchor is what the eye reads (owner, 2026-10-13: the first anchors, the
lowest row and the median column of the lowest quarter, left looks off-centre, the flying ones most). This tool
reads the pair and writes, per creature thing (outfits, wings and auras share that category), from the first
south-facing frame (base layer with every addon pattern, phase 0), in the coordinates the client draws it in: pixels
relative to the top left of the creature's own tile, displacement applied (the client draws a thing's bottom right
32x32 cell on its tile, the other cells up and left, all moved up and left by the displacement).

  [id] = {cx, ground, top, left, right, w, h, float, reach}
    cx, ground  the point that goes on the dais centre (--centre; default feet): the centre of the feet, the
             alpha-weighted centroid of the lowest GROUND_MASS of the body's solid mass (the legs' columns only, so a
             cape tip or a weapon under the feet does not count); a floating look's is found the same way (the
             character select then lifts it: CharSelectCore.HOVER). The older anchors keep the row where that band
             begins and take cx from the body: its visual centre (body: the alpha-weighted centroid of its solid
             pixels, what it holds, a blade, a staff, a torch, a chain up to four pixels wide, left out by an opening
             of the mask, and of what is left only the biggest connected part), the box of the whole figure (bbox) or
             halfway between the two (blend)
    top, left, right  the visible bounds, everything counted (to keep the whole picture inside the screen)
    w, h     the thing's size in tiles (the client centres a big aura by (w-1)*16, (h-1)*16)
    float    1 for a look drawn floating (a robe or a wraith tail, no feet: FLOATING, chosen by eye), else 0
    reach    how far the solid body reaches left or right of cx (3% of its columns trimmed on each side): the
             character select picks a bigger dais for a wide body

Output (default): client/overlay/modules/client_chaos_charselect/outfit_anchors.lua, a Lua table the module loads
(`CharSelectAnchors`; charselect_core.lua does the placement). Things with no visible pixel are left out; the module
falls back to the size and displacement for them (and for looks of a newer pair). Deterministic: the same pair
writes the same file; --check exits 1 when the file differs from what the pair gives. Regenerate it with every new
pair (the dat md5 is written in the file).
"""
import argparse
import hashlib
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from datspr import Dat, Spr, sprite_index  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
OUT = os.path.join(REPO, 'client', 'overlay', 'modules', 'client_chaos_charselect', 'outfit_anchors.lua')
ALPHA = 64          # a pixel counts as visible from this alpha on
GROUND_MASS = 0.12  # the ground row: where the lowest 12% of the solid mass begins
TRIM = 0.03         # reach: columns trimmed on each side
# Looks drawn floating, chosen by eye on the pair (a robe or a wraith tail, no pair of feet): the Lich's chained
# black robe, the robed wizard, the Bone Lord wraiths and the Necromancer ascension's robes. Winged characters float
# by the engine's own lift (GameWingOffset) and need no entry.
# The horizontal anchor. Compared live on the ten test characters and the class looks (owner, 2026-10-13: "move the
# characters left"): the full figure's box and the blend move most looks right (weapons and staffs held out to the
# left and right), the body centroid with CharSelectCore.NUDGE_X = -2 read best. --centre writes the others.
# Feet (2026-10-16, owner: "still misaligned", a Test Thief in stock look 130): every sprite of the pair leans up
# and left with its height, stock looks too, so the body's centroid is up and left of its feet; centring the centroid
# (with the nudge) left the feet 12 sprite pixels right of and 3 below the dais centre. The feet's own centre is the
# point that stands on the dais, on any look (client/MANIFEST.md "Where a character stands").
CENTRES = ('feet', 'body', 'bbox', 'blend')
CENTRE = 'feet'
FLOATING = {2059, 2077, 2167, 2168, 2183, 2184}


def south_alpha(t, spr):
    """alpha of the first south frame with every addon (pattern y): characters wear their class looks with both
    addons, and an addon (a cape, a staff) can reach below or beside the body"""
    x = 2 if t.px >= 4 else 0
    W, H = t.w * 32, t.h * 32
    alpha = np.zeros((H, W), np.uint8)
    for yy in range(max(1, t.py)):
        for hh in range(t.h):
            for ww in range(t.w):
                a = spr.sprite(t.sprites[sprite_index(t, x, yy, 0, 0, 0, ww, hh)])
                if a is not None:
                    oy, ox = (t.h - 1 - hh) * 32, (t.w - 1 - ww) * 32
                    np.maximum(alpha[oy:oy + 32, ox:ox + 32], a[..., 3], out=alpha[oy:oy + 32, ox:ox + 32])
    return alpha


def _erode(m):
    out = m.copy()
    H, W = m.shape
    p = np.pad(m, 1)                     # a pixel outside the mask is off
    for dy in range(3):
        for dx in range(3):
            out &= p[dy:dy + H, dx:dx + W]
    return out


def solid(mask, r=1):
    """the mask without its thin parts: an opening with a square of side 2r + 1 (r = 1: lines one or two pixels wide,
    r = 2: also a staff, a torch or a spear up to four wide); the mask itself when nothing is left"""
    core = mask
    for _ in range(r):
        core = _erode(core)
    for _ in range(r):
        core = ~_erode(~core)
    core &= mask
    return core if core.any() else mask


def parts(mask):
    """the 8-connected parts of a mask, each a list of (y, x)"""
    H, W = mask.shape
    seen = np.zeros_like(mask)
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        part, stack = [], [(y0, x0)]
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            part.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < H and 0 <= xx < W and mask[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        stack.append((yy, xx))
        yield part


def run_parts(mask):
    """the 8-connected parts of a mask as row runs: (rows, starts, ends, part), run k covering row rows[k], columns
    starts[k] to ends[k] - 1, of the part numbered part[k] (the index of the part's first run in row-major order, so the
    order in which parts() yields them). A union-find over the runs: a run touches the runs of the row above that overlap
    it or meet it corner to corner. The same parts as parts()'s flood fill at a tenth of its time (it was most of the live
    pair job)."""
    m = np.asarray(mask) != 0
    edge = np.diff(np.pad(m, ((0, 0), (1, 1))).view(np.int8), axis=1)
    rows, starts = np.nonzero(edge == 1)
    ends = np.nonzero(edge == -1)[1]
    rows, starts, ends = rows.tolist(), starts.tolist(), ends.tolist()
    n = len(rows)
    up = list(range(n))

    def root(k):
        while up[k] != k:
            up[k] = up[up[k]]
            k = up[k]
        return k

    prev, k = (0, 0), 0                  # the runs of the row above, [first, last)
    while k < n:
        y, first = rows[k], k
        while k < n and rows[k] == y:
            k += 1
        p0, p1 = prev if prev[1] > prev[0] and rows[prev[0]] == y - 1 else (0, 0)
        j = p0
        for i in range(first, k):
            s, e = starts[i], ends[i]
            while j < p1 and ends[j] < s:            # the run above ends left of this one's corner
                j += 1
            q = j
            while q < p1 and starts[q] <= e:         # overlaps or meets corner to corner (column e is right of e - 1)
                a, b = root(i), root(q)
                if a != b:
                    up[max(a, b)] = min(a, b)        # the root stays the part's first run
                q += 1
        prev = (first, k)
    return rows, starts, ends, [root(i) for i in range(n)]


def largest_part(mask):
    """the biggest 8-connected part of a mask (what the body holds, cut off by the opening, falls away); of parts of the
    same size the one parts() yields first"""
    rows, starts, ends, part = run_parts(mask)
    if not rows:
        raise ValueError('largest_part of an empty mask')
    size = {}
    for i, r in enumerate(part):
        size[r] = size.get(r, 0) + ends[i] - starts[i]
    best = min(size, key=lambda r: (-size[r], r))    # biggest; of equal ones the first part in row-major order
    out = np.zeros_like(mask)
    for i, r in enumerate(part):
        if r == best:
            out[rows[i], starts[i]:ends[i]] = True
    return out


def parts_touching(mask, lo, hi):
    """the 8-connected parts of a mask that have a pixel in the columns lo to hi, as one mask"""
    rows, starts, ends, part = run_parts(mask)
    keep = {r for i, r in enumerate(part) if starts[i] <= hi and ends[i] > lo}
    out = np.zeros_like(mask)
    for i, r in enumerate(part):
        if r in keep:
            out[rows[i], starts[i]:ends[i]] = True
    return out


def measure(alpha, ox=0, oy=0, floating=False, centre=CENTRE):
    """(cx, ground, top, left, right, float, reach) of one frame's alpha (canvas pixel + (ox, oy) = tile pixel), or
    None when nothing is visible"""
    mask = alpha >= ALPHA
    if not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    # the centre and the reach: the body without what it holds (a staff, a torch, a spear: r = 2; the leaves or the
    # flame at a staff's end are then cut off from the body and fall away with the smaller parts)
    body = largest_part(solid(mask, 2))
    cy, cxs = np.nonzero(body)
    w = alpha[cy, cxs].astype(np.float64)
    cx = float((cxs + 0.5) @ w / w.sum())
    # the horizontal anchor (CENTRES): the body's centroid; the box of the whole figure (body, weapons, shields,
    # addons; a body thing has no wings or aura); or halfway between the two
    box = (xs.min() + xs.max() + 1) / 2
    body_cx, cx = cx, {'body': cx, 'bbox': box, 'blend': (cx + box) / 2}.get(centre, cx)  # feet: below
    # the ground: legs are thin, so only lines one or two pixels wide are left out (r = 1), and only the columns the
    # body spans count (a staff held out beside it does not)
    core = solid(mask, 1)
    span = np.zeros_like(core)
    span[:, cxs.min():cxs.max() + 1] = True
    core = core & span if (core & span).any() else core
    rows = core.sum(axis=1).astype(np.float64)
    from_bottom = np.cumsum(rows[::-1]) / rows.sum()
    ground = len(rows) - int(np.searchsorted(from_bottom, GROUND_MASS))
    if centre == 'feet':
        # the feet: the centroid of that lowest band, weighted by alpha. A foot of a leaning look reaches right of the
        # body's columns, so the band takes every part (thin lines left out) of those rows that touches them; a
        # staff's foot standing beside the body touches none and stays out.
        full = solid(mask, 1)
        full[:ground] = False
        band = parts_touching(full, cxs.min(), cxs.max())
        if not band.any():
            band = core.copy()
            band[:ground] = False
        fy, fx = np.nonzero(band)
        fw = alpha[fy, fx].astype(np.float64)
        if fw.sum() > 0:   # else (a speck of a few pixels): the body's centre and the band's first row
            cx = float((fx + 0.5) @ fw / fw.sum())
            ground = int(np.floor(float((fy + 0.5) @ fw / fw.sum())))
    lo, hi = np.quantile(cxs, TRIM), np.quantile(cxs + 1, 1 - TRIM)
    reach = max(body_cx - lo, hi - body_cx)   # the body's own spread, whatever the anchor
    return (int(np.floor(cx + ox + 0.5)), ground + oy, int(ys.min()) + oy, int(xs.min()) + ox,
            int(xs.max()) + 1 + ox, 1 if floating else 0, int(np.ceil(reach)))


def anchor_of(t, spr, lid=0, centre=CENTRE):
    """measure() of a creature thing's first south frame, in its tile pixels"""
    W, H = t.w * 32, t.h * 32
    dx, dy = t.flags.get('displacement', (0, 0)) if isinstance(t.flags.get('displacement'), tuple) else (0, 0)
    # the dat stores two u16: a negative displacement reads as 65536 - n
    dx, dy = (v - 65536 if v > 32767 else v for v in (dx, dy))
    return measure(south_alpha(t, spr), -(W - 32) - dx, -(H - 32) - dy, lid in FLOATING, centre)


def build(dat_path, spr_path, centre=CENTRE):
    dat = Dat(dat_path)
    spr = Spr(spr_path)
    md5 = hashlib.md5(open(dat_path, 'rb').read()).hexdigest()
    rows = []
    for i, t in enumerate(dat.outfits, 1):
        if not t.sprites:
            continue
        a = anchor_of(t, spr, i, centre)
        if a is None:
            continue
        rows.append('[%d]={%d,%d,%d,%d,%d,%d,%d,%d,%d}' % ((i,) + a[:5] + (t.w, t.h) + a[5:]))
    lines = ['-- Generated by client/tools/sprites/gen_outfit_anchors.py from the pair with dat md5 %s.' % md5,
             '-- Do not edit: regenerate with the tool for every new pair. Per creature thing (outfits, wings, auras):',
             '-- [id] = {centre x, ground row, top, left, right, width, height, floating, reach}: pixels at 1x relative to',
             "-- the top left of the creature's own tile, displacement applied (first south frame); width and height in",
             '-- tiles; floating 1 or 0; reach: how far the solid body reaches either side of its centre.',
             'CharSelectAnchors = {', '  dat = "%s",' % md5]
    for k in range(0, len(rows), 6):
        lines.append('  ' + ','.join(rows[k:k + 6]) + ',')
    lines.append('}')
    lines.append('return CharSelectAnchors')
    return '\n'.join(lines) + '\n', len(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('dat')
    ap.add_argument('spr')
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--centre', choices=CENTRES, default=CENTRE, help='the horizontal anchor (default %(default)s)')
    a = ap.parse_args(argv)
    text, n = build(a.dat, a.spr, a.centre)
    if a.check:
        have = open(a.out, encoding='utf-8').read() if os.path.exists(a.out) else ''
        if have != text:
            print('%s is not what the pair gives: run %s' % (a.out, os.path.basename(__file__)))
            return 1
        print('outfit anchors up to date (%d things)' % n)
        return 0
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote %s (%d things)' % (os.path.relpath(a.out, REPO), n))
    return 0


if __name__ == '__main__':
    sys.exit(main())
