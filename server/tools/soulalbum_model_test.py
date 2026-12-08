#!/usr/bin/env python3
"""Tests of tools/soulalbum_model.py (O930) on synthetic numbers, then the real config passes. Run: python3 -I
server/tools/soulalbum_model_test.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import soulalbum_model as M  # noqa: E402

BASE = """album slots=8 perPage=1 maxPerFamily=2 maxTotal=5 bestiaryMax=3
dust soulRecycle=1 legendary=0
band key=easy kps=100 studied=25 completed=500 price=4
hunt level=10 kills=1600
hunt level=100 kills=1500
"""


class Model(unittest.TestCase):
    def test_parse(self):
        n = M.numbers(BASE)
        self.assertEqual(n['album']['slots'], 8)
        self.assertEqual(n['band']['easy']['kps'], 100)
        self.assertEqual(n['hunt'][1], (100, 1500))

    def test_clean(self):
        self.assertEqual(M.problems(M.numbers(BASE)), [])

    def test_hours(self):
        r = M.table(M.numbers(BASE))[0]
        self.assertAlmostEqual(r['hours'], 8 * 100 * M.SPREAD / M.lin([(10, 1600), (100, 1500)], 30))

    def test_bonus_over(self):
        p = M.problems(M.numbers(BASE.replace('maxPerFamily=2', 'maxPerFamily=3')))
        self.assertTrue(any('album bonus' in x for x in p))
        self.assertTrue(any('Bestiary' in x for x in p))

    def test_legendary(self):
        self.assertTrue(M.problems(M.numbers(BASE.replace('legendary=0', 'legendary=2'))))

    def test_free_page(self):
        p = M.problems(M.numbers(BASE.replace('kps=100', 'kps=26')))
        self.assertTrue(any('page takes' in x for x in p))

    def test_ahead_of_studied(self):
        p = M.problems(M.numbers(BASE.replace('studied=25', 'studied=150')))
        self.assertTrue(any('ahead of Studied' in x for x in p))

    def test_price_loop(self):
        p = M.problems(M.numbers(BASE.replace('price=4', 'price=2')))
        self.assertTrue(any('under 3 duplicates' in x for x in p))

    def test_price_wall(self):
        p = M.problems(M.numbers(BASE.replace('price=4', 'price=20')))
        self.assertTrue(any('two Completed' in x for x in p))

    def test_real(self):
        self.assertEqual(M.problems(), [])


if __name__ == '__main__':
    unittest.main()
