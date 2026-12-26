#!/usr/bin/env python3
"""Tests of gen_two_realms.py (O1121): the committed lot is what the plan names, a piece drawn again is the committed sheet pixel for pixel,
the loop closes, every ground, bridge and edge fits its neighbour with no seam (the 4 x 4 patterns are one picture that wraps), an edge
keeps to its side, the rules refuse a sheet that breaks them. CI uses the fx venv (numpy, Pillow)."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_two_realms as T  # noqa: E402
import realms_grounds as G  # noqa: E402


def tiles(o, a, frame=0):
    """the 4 x 4 patterns of a one-tile piece put together: 128 x 128"""
    px, py = o['patterns']
    return np.vstack([np.hstack([a[(y * px + x) * 32:(y * px + x) * 32 + 32, frame * 32:frame * 32 + 32] for x in range(px)]) for y in range(py)])


class Realms(unittest.TestCase):
    """the facts below are this set's; gen_rot_realms_test.py runs the same tests on the land of rot and the blighted crypt"""
    tool, rules, pieces = T, T, 123
    again = ('ab_magma_dne', 'ab_flesh_n', 'as_edge_w', 'as_cloud', 'ab_wall_corner', 'ab_brazier', 'as_harp')
    edges = ('ab_magma', 'ab_flesh', 'ab_souls', 'as_cloud', 'as_edge')
    floor, moving = 'ab_floor', 'ab_brazier'

    @classmethod
    def setUpClass(cls):
        cls.plan = cls.tool.plan()
        cls.objs = {o['key']: o for o, _how in cls.plan}
        cls.how = {o['key']: how for o, how in cls.plan}

    def test_the_lot_is_the_plan(self):
        self.assertEqual(self.rules.check(), [])
        self.assertEqual(len(self.objs), self.pieces)

    def test_drawn_again_it_is_the_committed_sheet(self):
        for key in self.again:
            o = self.objs[key]
            got = self.rules.sheet((o, self.how[key]))[1]
            self.assertTrue(np.array_equal(got, T.load(o)), key)

    def test_grounds_wrap(self):
        """over the seam of the picture neighbouring pixels differ no more than inside it"""
        for key in self.tool.GROUNDS:
            full = tiles(self.objs[key], T.load(self.objs[key]))[..., :3].astype(int)
            inside = np.abs(np.diff(full, axis=1)).sum(2).mean(0)
            self.assertLessEqual(np.abs(full[:, 0] - full[:, -1]).sum(1).mean(), inside.max() * 1.5 + 1, key)
            inside = np.abs(np.diff(full, axis=0)).sum(2).mean(1)
            self.assertLessEqual(np.abs(full[0] - full[-1]).sum(1).mean(), inside.max() * 1.5 + 1, key)

    def test_the_loop_closes(self):
        """the step from the last phase to the first is no bigger than the biggest step inside the loop"""
        for key, o in self.objs.items():
            if o['frames'][0] < 3:
                continue
            a, w = T.load(o).astype(int), o['w'] * 32
            f = [a[:, i * w:i * w + w] for i in range(o['frames'][0])]
            steps = [np.abs(f[i] - f[i - 1]).sum() for i in range(len(f))]
            self.assertLessEqual(steps[0], max(steps[1:]) * 1.25 + 1, key)

    def test_an_edge_keeps_to_its_side(self):
        near = {'n': (0, 1), 's': (0, -1), 'w': (1, 0), 'e': (-1, 0)}
        for fam in self.edges:
            for side, (dx, dy) in near.items():
                m = T.load(self.objs['%s_%s' % (fam, side)])[:32, :32, 3] > 0
                far = m[-3:] if dy > 0 else m[:3] if dy < 0 else m[:, -3:] if dx > 0 else m[:, :3]
                close = m[:1] if dy > 0 else m[-1:] if dy < 0 else m[:, :1] if dx > 0 else m[:, -1:]
                self.assertTrue(m.any() and close.mean() > 0.9, '%s_%s touches its side' % (fam, side))
                self.assertLess(far.mean(), 0.2, '%s_%s leaves the other side free' % (fam, side))

    def test_the_rules_refuse(self):
        o = self.objs[self.floor]
        a = T.load(o).copy()
        self.assertEqual(T.art_errors(o, a), [])
        a[4, 4, 3] = 0
        self.assertTrue(T.art_errors(o, a))
        mover = self.objs[self.moving]
        still = T.load(mover).copy()
        w = mover['w'] * 32
        still[:] = np.tile(still[:, :w], (1, still.shape[1] // w, 1))
        self.assertIn(self.moving + ': it does not move', T.art_errors(mover, still))
        self.assertEqual(set(G.LIP), {'n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw'})


if __name__ == '__main__':
    unittest.main()
