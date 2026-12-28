#!/usr/bin/env python3
"""python3 -I client/tools/gen_status_art_test.py: the sheets of gen_status_art.py (O1212): the frame numbers and sizes
of statusfx_logic.lua, alpha levels, a clear border, loops that close, the body kept readable, the shield round it, the
end of a stop, the committed files and --check on a changed one."""
import os
import re
import shutil
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_status_art as G  # noqa: E402

LOGIC = os.path.join(HERE, '..', 'overlay', 'modules', 'game_statusfx', 'statusfx_logic.lua')
SHEETS = G.sheets()


def frame(art, side, half, i):
    r, c = divmod(i, G.COLS)
    return SHEETS['%s_%d_%s.png' % (art, side, half)][r * side:(r + 1) * side, c * side:(c + 1) * side]


def parts(art):
    a, b, c = G.PARTS[art]
    return range(0, a), range(a, a + b), range(a + b, a + b + c)


class Sheets(unittest.TestCase):
    def test_logic_numbers(self):
        with open(LOGIC, encoding='utf-8') as f:
            text = f.read()
        rows = {m[0]: tuple(map(int, m[1:])) for m in
                re.findall(r'(\w+) = \{ start = (\d+), loop = (\d+), stop = (\d+) \}', text)}
        self.assertEqual(rows, G.PARTS)
        self.assertEqual(int(re.search(r'L\.ART_COLS = (\d+)', text)[1]), G.COLS)
        self.assertEqual(tuple(map(int, re.search(r'L\.ART_SIDE = \{([^}]*)\}', text)[1].split(','))), G.SIDES)

    def test_alpha_and_border(self):
        for name, im in SHEETS.items():
            self.assertTrue(set(np.unique(im[..., 3])) <= set(G.ALPHAS), name)
            self.assertFalse(im[im[..., 3] == 0].any(), name)
        for art in G.PARTS:
            for side in G.SIDES:
                for i in range(sum(G.PARTS[art])):
                    for half in ('back', 'front'):
                        a = frame(art, side, half, i)[..., 3]
                        self.assertFalse(a[0].any() or a[-1].any() or a[:, 0].any() or a[:, -1].any(), (art, side, i))

    def test_loops_close_and_move(self):
        for art in G.PARTS:
            loop = parts(art)[1]
            for half in ('back', 'front'):
                fr = [frame(art, 64, half, i).astype(int) for i in loop]
                step = [np.abs(fr[i] - fr[i - 1]).sum() for i in range(1, len(fr))]
                self.assertGreater(min(step), 0, (art, half))
                self.assertLessEqual(np.abs(fr[0] - fr[-1]).sum(), 1.3 * max(step), (art, half, 'the seam'))

    def test_the_body_stays_readable(self):
        # the middle of the body, from the head to the feet, 5 px to each side
        x, y = G.grid(64)
        n = np.hypot(*G.LEAN)
        along, across = (x * G.LEAN[0] + y * G.LEAN[1]) / n, (x * G.LEAN[1] - y * G.LEAN[0]) / n
        core = (np.abs(along) < 13) & (np.abs(across) < 5)
        for art, most in (('shield', 0.05), ('burn', 0.18)):
            cover = [(frame(art, 64, 'front', i)[..., 3][core] >= 144).mean() for i in parts(art)[1]]
            self.assertLess(np.mean(cover), most, art)

    def test_the_shield_holds_the_body_and_the_fire_its_length(self):
        x, y = G.grid(64)
        a = frame('shield', 64, 'front', parts('shield')[1][0])[..., 3]
        ys, xs = np.nonzero(a)
        self.assertLessEqual(abs((xs.min() + xs.max()) / 2 - 31.5), 1)
        self.assertLessEqual(abs((ys.min() + ys.max()) / 2 - 31.5), 1)
        self.assertGreater(G.R, 1.4 * np.hypot(*G.LEAN))
        for end in (1, -1):
            near = np.hypot(x - end * G.LEAN[0], y - end * G.LEAN[1]) < 12
            for i in parts('burn')[1]:
                self.assertGreater((frame('burn', 64, 'back', i)[..., 3][near] > 0).sum(), 25, (end, i))

    def test_start_grows_and_stop_ends(self):
        for art in G.PARTS:
            start, loop, stop = parts(art)
            area = lambda i: sum((frame(art, 64, h, i)[..., 3] > 0).sum() for h in ('back', 'front'))   # noqa: E731
            whole = area(loop[0])
            self.assertLess(area(start[0]), 0.35 * whole, art)
            self.assertLess(area(stop[-1]), 0.35 * whole, art)
            self.assertGreater(area(stop[0]), 0.6 * whole, art)

    def test_committed(self):
        self.assertEqual(G.check(want=SHEETS), [])
        with tempfile.TemporaryDirectory() as d:
            for n in SHEETS:
                shutil.copy(os.path.join(G.OUT, n), d)
            p = os.path.join(d, 'burn_64_back.png')
            im = np.asarray(Image.open(p)).copy()
            im[40, 40] = (1, 2, 3, 255)
            Image.fromarray(im).save(p)
            Image.fromarray(im).save(os.path.join(d, 'other.png'))
            self.assertEqual(sorted(G.check(d, SHEETS)), ['burn_64_back.png', 'other.png'])


if __name__ == '__main__':
    unittest.main()
