#!/usr/bin/env python3
"""ai_sheet_cells.py on a synthetic answer: nine objects on magenta, each drawn at a fractional block of its own, with the
key's pink fringe; the block, the art size, no key colour left, the canvas and the anchor. No service, no repository art."""
import os
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ai_sheet_cells as A  # noqa: E402

KEY = (255, 0, 255)
PAL = [(20, 18, 24), (52, 48, 56), (92, 86, 96), (150, 140, 120), (230, 120, 40), (250, 200, 90)]
VIOLET = (150, 70, 230)   # an accent of the art: red and blue over green like the key, but 275 degrees
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


def art(w, h, seed):
    """a w x h piece: an outline of the darkest colour round blocks of the others"""
    rng = np.random.RandomState(seed)
    a = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        for x in range(w):
            edge = x in (0, w - 1) or y in (0, h - 1)
            c = PAL[0] if edge else PAL[1 + ((x // 3 + y // 2 + rng.randint(2)) % (len(PAL) - 1))]
            a[y, x] = c + (255,)
    a[h // 3, 1:w - 1] = VIOLET + (255,)   # a violet rune line across the piece
    return a


def paint(cell_px, a, block, ox, oy):
    """a cell of cell_px on the key with the art drawn at a fractional block from (ox, oy), and a light pink rim"""
    cell = np.zeros((cell_px, cell_px, 3), np.uint8)
    cell[:] = KEY
    h, w = a.shape[:2]
    for y in range(h):
        for x in range(w):
            y0, y1 = int(round(oy + y * block)), int(round(oy + (y + 1) * block))
            x0, x1 = int(round(ox + x * block)), int(round(ox + (x + 1) * block))
            cell[y0:y1, x0:x1] = a[y, x, :3]
    # the blended rim a model leaves: one light pink pixel column left of the art
    x = int(round(ox)) - 1
    cell[int(oy):int(round(oy + h * block)), x] = (250, 150, 240)
    # and a dark outline block tinted by the key at the art's left edge, one art pixel wide, on a whole block
    by = int(round(oy + (h // 2) * block))
    bx = int(round(ox))
    cell[by:by + int(block), bx:bx + int(block)] = (70, 30, 66)
    return cell


def main():
    blocks = [5.35, 6.85, 6.8, 6.95, 5.35, 6.8, 6.85, 6.9, 5.35]
    sizes = [(30, 28), (28, 29), (27, 42), (26, 46), (42, 48), (31, 36), (34, 39), (44, 44), (32, 34)]
    cell_px = 683
    sheet = np.zeros((cell_px * 3, cell_px * 3, 3), np.uint8)
    for i, (b, (w, h)) in enumerate(zip(blocks, sizes)):
        r, c = divmod(i, 3)
        ox, oy = 120.4 + i, 90.7 + 2 * i
        sheet[r * cell_px:(r + 1) * cell_px, c * cell_px:(c + 1) * cell_px] = paint(cell_px, art(w, h, i), b, ox, oy)
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, 'answer.png')
        Image.fromarray(sheet, 'RGB').save(src)
        names = ['p%d' % i for i in range(9)]
        rep = A.run(src, os.path.join(d, 'out'), 3, names)
        for i, n in enumerate(names):
            r = rep[n]
            w, h = sizes[i]
            check(abs(r['block'] - blocks[i]) <= 0.1, '%s block %s, drawn at %s' % (n, r['block'], blocks[i]))
            check(abs(r['art'][0] - w) <= 1 and abs(r['art'][1] - h) <= 1, '%s art %s, drawn %s' % (n, r['art'], (w, h)))
            want = 32 if max(w, h) <= 31 else 64
            check(r['canvas'] == want, '%s canvas %d, want %d' % (n, r['canvas'], want))
            img = np.array(Image.open(os.path.join(d, 'out', n + '.png')).convert('RGBA'))
            on = img[..., 3] > 0
            check(set(np.unique(img[..., 3])) <= {0, 255}, '%s alpha 0 / 255 only' % n)
            g = img[on][:, :3].astype(int)
            tinted = ((g[:, 0] - g[:, 1] > 15) & (g[:, 2] - g[:, 1] > 15) & (np.abs(g[:, 0] - g[:, 2]) < 30)).sum()
            check(tinted == 0, '%s %d key-tinted pixels left' % (n, tinted))
            violet = (np.abs(g - np.array(VIOLET)).sum(-1) < 20).sum()
            check(violet >= w - 3, '%s keeps its violet accent (%d of %d px)' % (n, violet, w - 2))
            ys, xs = np.where(on)
            check(ys.max() == img.shape[0] - 2, '%s stands on the bottom row less the 1 px margin' % n)
            if want == 64:
                check(xs.max() == img.shape[1] - 2, '%s anchored at the bottom right' % n)
        try:
            A.run(src, os.path.join(d, 'x'), 3, ['only', 'two'])
            check(False, 'a wrong count of names is refused')
        except ValueError:
            pass
    print('ai_sheet_cells_test: %s' % ('OK' if fails == 0 else '%d FAILED' % fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
