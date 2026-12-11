#!/usr/bin/env python3
"""Tests of tools/wandering_paths_model.py (O964): the real numbers pass, and each failure the check names is found on a
changed copy of them (gold over the limit, an option that buys no more, a price out of order, an option that pays back,
rerolls that do not grow, P.goldRow and the model apart)."""
import copy
import os
import shutil
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wandering_paths_model as W  # noqa: E402

HAVE_LUA = shutil.which(os.environ.get('LUAJIT', 'luajit')) is not None


@unittest.skipUnless(HAVE_LUA, 'needs luajit')
class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nums = W.numbers()

    def fresh(self):
        return copy.deepcopy(self.nums)

    @staticmethod
    def sets(nums, level):
        for row in nums['levels']:
            if row['level'] == level:
                return row, {s['name']: s for s in row['sets']}
        raise KeyError(level)

    def test_real_numbers_pass(self):
        self.assertEqual(W.problems(self.nums), [])
        self.assertEqual([r['level'] for r in self.nums['levels']], [400, 1000, 1500, 2000, 2500])

    def test_gold_over_the_limit(self):
        nums = self.fresh()
        row, s = self.sets(nums, 1000)
        s['all']['party']['ratio'] = nums['limit'] + 0.1
        errs = W.problems(nums)
        self.assertTrue(any('above' in e and 'all (party)' in e for e in errs), errs)

    def test_model_holds_goldrow(self):
        nums = self.fresh()
        row, s = self.sets(nums, 2000)
        s['plain']['solo']['ratio'] += 0.01
        errs = W.problems(nums)
        self.assertTrue(any('P.goldRow' in e for e in errs), errs)

    def test_goldrow_formula(self):
        e = {'seconds': 1800, 'ratio': 1.0, 'extras': 0.2, 'quantity': 20, 'gilded': 10, 'coffer': 0}
        row = {'level': 1000, 'coin': 0.25, 'goblin': 100000, 'coffer': 0}
        g = W.gold_row(e, row, 0, 1, 0, 0.5, lambda lv: 1000000)
        self.assertAlmostEqual(g['kills'], 1.1 * 1.15)
        self.assertAlmostEqual(g['own'], 10000 / 0.5)
        self.assertAlmostEqual(g['ratio'], 1.1 * 1.15 + 0.02)
        paid = W.gold_row(e, row, 50000, 5, 0, 0.5, lambda lv: 1000000)
        self.assertAlmostEqual(paid['own'], (10000 - 10000) / 0.5)

    def test_not_monotone(self):
        nums = self.fresh()
        row, s = self.sets(nums, 1500)
        s['harder']['e']['power'] = s['addmod']['e']['power'] - 0.01
        errs = W.problems(nums)
        self.assertTrue(any('harder: dearer than addmod' in e for e in errs), errs)
        nums = self.fresh()
        row, s = self.sets(nums, 1500)
        s['harder']['gross']['ratio'] = s['addmod']['gross']['ratio'] - 0.001
        errs = W.problems(nums)
        self.assertTrue(any('harder: dearer than addmod' in e for e in errs), errs)

    def test_option_buys_nothing(self):
        nums = self.fresh()
        row, s = self.sets(nums, 400)
        s['raise']['e']['reward'] = s['plain']['e']['reward']
        errs = W.problems(nums)
        self.assertTrue(any('raise: buys no more' in e for e in errs), errs)

    def test_price_order(self):
        nums = self.fresh()
        row, s = self.sets(nums, 2500)
        s['addmod']['price'] = s['raise']['price']
        errs = W.problems(nums)
        self.assertTrue(any('addmod: price' in e for e in errs), errs)

    def test_not_a_sink(self):
        nums = self.fresh()
        row, s = self.sets(nums, 1000)
        s['harder']['price'] = 1000
        errs = W.problems(nums)
        self.assertTrue(any('not a sink' in e for e in errs), errs)

    def test_rerolls_grow(self):
        nums = self.fresh()
        row, s = self.sets(nums, 1000)
        row['rerolls'][2] = row['rerolls'][1]
        errs = W.problems(nums)
        self.assertTrue(any('rerolls' in e for e in errs), errs)

    def test_price_by_level(self):
        nums = self.fresh()
        nums['levels'][-1]['prices']['raise'] = 1
        errs = W.problems(nums)
        self.assertTrue(any('raise: price falls' in e for e in errs), errs)

    def test_report(self):
        text = W.report(self.nums, detail=True)
        self.assertIn('| 2500 | all |', text)
        self.assertIn('rerolls', text)


if __name__ == '__main__':
    unittest.main()
