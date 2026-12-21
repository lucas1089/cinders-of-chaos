#!/usr/bin/env python3
"""A free AI sheet (3 x 3 objects on flat magenta) to game pieces, one art pixel per pixel (docs/TUTORIAL_ASSETS_IA.md step 9).

    python3 -I ai_sheet_cells.py ANSWER.png OUT_DIR [--grid 3] [--names a,b,c,...] [--colours 24] [--report OUT.json]

A model asked for nine objects draws each one at a block size of its own, and the block is not a whole number of pixels
(the tutorial tests of 2026-12-21: 4.0 to 17 px in a 2048 px answer, the chest 5.35 px beside eight of 6.8 to 6.95 px). pixel_grid.py
takes a whole block and finds one for the whole picture, so it read 1. Here each cell is cut first and gets its own block:
  1. the answer cut into GRID x GRID equal cells, row by row;
  2. per cell the block (BLOCK_MIN to BLOCK_MAX, a step of BLOCK_STEP) whose grid catches the largest share of the colour
     edges, less the share a grid of that size catches by chance (1 / block), and its phase (gemini_redraw.best_phase);
  3. one sample per block (gemini_redraw.sample: the median of the middle pixels, the key clear), the palette to COLOURS
     colours with the highlights kept (reduce_sheet) and the art pass (alpha 0 / 255, specks, pinholes, lone colours);
  4. the key's fringe: a light pink pixel on a thin part goes; a darker pixel tinted to magenta (red and blue both over
     green, close to each other) takes the nearest colour of the piece that has no such tint;
  5. the art on the smallest canvas of 32, 64 or 96 px that holds it with a 1 px margin, as the client draws a thing: a
     1 x 1 piece centred at the bottom, a larger one at the bottom right.
OUT_DIR gets one PNG per cell (NAME.png, or cell_R_C.png) and the report (block, art size, canvas, colours, fringe pixels)
on stdout or in --report. It paints nothing new. Needs numpy and Pillow (the fx venv of CI).
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gemini_redraw as G  # noqa: E402

# a block under 3.5 px reads half a real block on fine detail (the tree of the 2026-12-21 test read 3.4 for 6.85); the
# item set of the same day was drawn at 4.0 px, so the floor sits below it; asked for 30 px icons the model drew 16 px
# blocks (a 10 px ceiling read half of them)
BLOCK_MIN, BLOCK_MAX, BLOCK_STEP = 3.5, 24.0, 0.05
COLOURS = 24
# the key's fringe is told by its hue: magenta is 300 degrees, a violet accent of the art 260 to 290 (the voidbound set of
# the 2026-12-21 test lost its violet runes to a rule on red and blue over green alone)
KEY_HUE = (292.0, 335.0)
PINK_SUM = 300      # a pink fringe pixel is light: r + g + b over this ...
PINK_SAT = 0.25     # ... and saturated at least this much
TINT_SAT = 0.12     # a darker pixel of the key's hue this saturated is tinted by it


def cells(a, grid):
    """the answer cut into grid x grid equal cells, row by row"""
    h, w = a.shape[:2]
    out = []
    for r in range(grid):
        for c in range(grid):
            y0, y1 = int(round(r * h / grid)), int(round((r + 1) * h / grid))
            x0, x1 = int(round(c * w / grid)), int(round((c + 1) * w / grid))
            out.append(a[y0:y1, x0:x1])
    return out


def find_block(a, lo=BLOCK_MIN, hi=BLOCK_MAX, step=BLOCK_STEP):
    """(block, phase x, phase y, n): the fractional grid that meets the colour edges of the cell best"""
    ex, ey = G.edge_counts(a)
    total = max(1, int(ex.sum() + ey.sum()))
    best = None
    for b in np.arange(lo, hi + step / 2, step):
        b = float(b)
        n = int(max(a.shape[:2]) / b)
        if n < 2:
            continue
        px, py = G.best_phase(ex, b, n), G.best_phase(ey, b, n)
        xs = np.floor(px + b * np.arange(1, n) + 0.5).astype(int) - 1
        ys = np.floor(py + b * np.arange(1, n) + 0.5).astype(int) - 1
        xs, ys = xs[(xs >= 0) & (xs < len(ex))], ys[(ys >= 0) & (ys < len(ey))]
        score = (ex[xs].sum() + ey[ys].sum()) / total - 1.0 / b
        if best is None or score > best[0]:
            best = (score, b, px, py, n)
    return best[1:]


def hue_sat(g):
    """(hue in degrees, saturation) of an int RGB array"""
    g = g.astype(float)
    mx, mn = g.max(-1), g.min(-1)
    d = np.where(mx - mn == 0, 1, mx - mn)
    r, gg, b = g[..., 0], g[..., 1], g[..., 2]
    h = np.where(mx == r, (gg - b) / d % 6, np.where(mx == gg, (b - r) / d + 2, (r - gg) / d + 4)) * 60.0
    h = np.where(mx - mn == 0, -1.0, h)
    sat = np.where(mx == 0, 0, (mx - mn) / np.where(mx == 0, 1, mx))
    return h, sat


def drop_fringe(s):
    """(piece, fringe pixels): the key's light pink out, its tinted dark pixels to the nearest untinted colour"""
    s = s.copy()
    g = s[..., :3].astype(int)
    on = s[..., 3] > 0
    h, sat = hue_sat(g)
    keyhue = (h >= KEY_HUE[0]) & (h <= KEY_HUE[1])
    pink = on & keyhue & (sat >= PINK_SAT) & (g.sum(-1) > PINK_SUM)
    s[pink] = 0
    on = s[..., 3] > 0
    tint = on & keyhue & (sat >= TINT_SAT)
    pal = np.unique(s[on & ~tint][:, :3], axis=0).astype(int)
    if tint.any() and len(pal):
        d = ((g[tint][:, None, :] - pal[None, :, :]) ** 2).sum(-1)
        s[tint, :3] = pal[d.argmin(1)].astype(np.uint8)
    return s, int(pink.sum() + tint.sum())


def place(s):
    """the art on a 32, 64 or 96 px canvas: 1 x 1 centred at the bottom, larger at the bottom right, 1 px margin"""
    on = s[..., 3] > 0
    if not on.any():
        return np.zeros((32, 32, 4), np.uint8)
    ys, xs = np.where(on)
    s = s[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = s.shape[:2]
    side = next((c for c in (32, 64, 96) if max(h, w) <= c - 1), None)
    if side is None:
        raise ValueError('art of %d x %d px does not fit 96 px' % (w, h))
    out = np.zeros((side, side, 4), np.uint8)
    y0 = side - 1 - h
    x0 = (side - w) // 2 if side == 32 else side - 1 - w
    out[y0:y0 + h, x0:x0 + w] = s
    return out


def piece(cell, colours=COLOURS):
    """(canvas, report) of one cell"""
    a = np.asarray(cell, np.uint8)
    b, px, py, n = find_block(a)
    s = G.sample(a, b, (px, py), n)
    s, rgb_c, lab_c = G.reduce_sheet(s, colours)
    s = G.art_pass(s, rgb_c, lab_c)
    s, fringe = drop_fringe(s)
    out = place(s)
    on = out[..., 3] > 0
    ys, xs = np.where(on) if on.any() else (np.array([0]), np.array([0]))
    return out, {'block': round(b, 2), 'art': [int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)],
                 'canvas': int(out.shape[0]), 'colours': int(len(np.unique(out[on][:, :3], axis=0))),
                 'fringe': fringe}


def run(answer, out_dir, grid=3, names=None, colours=COLOURS):
    a = np.array(Image.open(answer).convert('RGBA'))
    parts = cells(a, grid)
    names = names or ['cell_%d_%d' % divmod(i, grid) for i in range(len(parts))]
    if len(names) != len(parts):
        raise ValueError('%d names for %d cells' % (len(names), len(parts)))
    os.makedirs(out_dir, exist_ok=True)
    report = {}
    for name, c in zip(names, parts):
        img, rep = piece(c, colours)
        Image.fromarray(img, 'RGBA').save(os.path.join(out_dir, name + '.png'))
        report[name] = rep
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('answer')
    ap.add_argument('out_dir')
    ap.add_argument('--grid', type=int, default=3)
    ap.add_argument('--names', default='', help='comma list, row by row')
    ap.add_argument('--colours', type=int, default=COLOURS)
    ap.add_argument('--report', default='')
    a = ap.parse_args(argv)
    names = [n.strip() for n in a.names.split(',') if n.strip()] or None
    rep = run(a.answer, a.out_dir, a.grid, names, a.colours)
    text = json.dumps(rep, indent=1, sort_keys=True)
    if a.report:
        with open(a.report, 'w') as f:
            f.write(text + '\n')
    print(text)


if __name__ == '__main__':
    main()
