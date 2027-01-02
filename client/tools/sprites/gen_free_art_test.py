#!/usr/bin/env python3
"""Tests of gen_free_art.py (O1357): the committed lot is what the plan names, the tiles of a floor fit each other in any order, an edge
keeps to its side and joins the next piece, a cut needs its source picture, the three effects stand on their tile. No source picture is
needed. CI uses the fx venv (numpy, Pillow)."""
import csv
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_free_art as A  # noqa: E402

OBJ = {o['key']: o for o, _how in A.PLAN}
FLOORS = {fam: ['fr_%s_%02d' % (fam, k) for k in range(1, row[0] + 1)] for fam, row in A.GROUNDS.items()}
load = lambda key: A.Z.load(OBJ[key])


class FreeArt(unittest.TestCase):
    def test_the_lot_is_the_plan(self):
        self.assertEqual(A.Z.check(), [])
        self.assertEqual(len(OBJ), 341)
        self.assertEqual({k for k, how in ((o['key'], h) for o, h in A.PLAN) if how[0] == 'cut'}, set(A.cuts()))

    def test_every_cut_is_as_many_pictures_as_the_piece_has(self):
        for o, how in A.PLAN:
            if how[0] == 'cut':
                n = o['frames'][0] * (o['patterns'][0] * o['patterns'][1] if o['cat'] == 'item' else 1)
                self.assertEqual(len(A.cuts()[o['key']]), n, o['key'])
                for _src, _x, _y, w, h in A.cuts()[o['key']]:
                    self.assertTrue(0 < w <= o['w'] * 32 and 0 < h <= o['h'] * 32, o['key'])

    def test_the_tiles_of_a_floor_fit_in_any_order(self):
        """the step over a seam is at most a little bigger than the steps inside the tiles"""
        for fam, keys in FLOORS.items():
            tiles = [load(k)[..., :3].astype(int) for k in keys]
            inside = np.mean([np.abs(np.diff(t, axis=1)).sum(2).mean() for t in tiles])
            seams = [np.abs(a[:, -1] - b[:, 0]).sum(1).mean() for a in tiles for b in tiles] + [np.abs(a[-1] - b[0]).sum(1).mean() for a in tiles for b in tiles]
            self.assertLess(np.mean(seams), inside * 1.8 + 6, fam)  # the slate boulders meet at dark joints: 1.74

    def test_an_edge_keeps_to_its_side(self):
        far = {'n': np.s_[-3:], 's': np.s_[:3], 'w': np.s_[:, -3:], 'e': np.s_[:, :3]}
        near = {'n': np.s_[:1], 's': np.s_[-1:], 'w': np.s_[:, :1], 'e': np.s_[:, -1:]}
        for fam in A.GROUNDS:
            for side in ('' if fam == 'root' else 'nesw'):
                m = load('fr_%s_%s' % (fam, side))[:32, :32, 3] > 0
                self.assertGreater(m[near[side]].mean(), .6, fam + side)
                self.assertLess(m[far[side]].mean(), .1, fam + side)

    def test_a_cut_needs_its_source(self):
        with tempfile.TemporaryDirectory() as d:
            Image.new('RGBA', (32, 32), (255, 0, 255, 255)).save(os.path.join(d, 'other.png'))
            with self.assertRaises(SystemExit):
                A.sources(d)

    def test_the_lot_starts_after_pair_127(self):
        """two effects of pair 127 are in no lot of the Forge (data/lib/chaos_ground_fix_fx_ids.lua)"""
        lot = A.lot_of(A.F.read())
        self.assertEqual((lot['pair'], lot['first_item'], lot['first_effect']), (128, 48748, 10445))

    def test_the_effects_stand_on_their_tile(self):
        for key in A.EFFECTS:
            o = OBJ['fr_' + key]
            a, w = load('fr_' + key), o['w'] * 32
            m = np.any([a[:, k * w:k * w + w, 3] > 0 for k in range(o['frames'][0])], axis=0)
            self.assertGreater(m[-32:, -32:].mean(), .2, key)

    def test_no_backdrop_is_left(self):
        for key in OBJ:
            a = load(key)
            self.assertFalse((A.backdrop(a) & (a[..., 3] > 0)).any(), key)

    def test_names_are_for_players(self):
        for o in OBJ.values():
            self.assertLessEqual(len(o['name']), 50)
            self.assertNotEqual(o['name'], o['name_pt'])

    def test_no_source_is_named_here(self):
        with open(A.CUTS, encoding='utf-8', newline='') as f:
            self.assertTrue(all(len(r['src']) == 12 for r in csv.DictReader(f)))


if __name__ == '__main__':
    unittest.main()
