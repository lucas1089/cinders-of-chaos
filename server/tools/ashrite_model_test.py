#!/usr/bin/env python3
"""Tests of tools/ashrite_model.py (O922) on synthetic numbers: the parser, the tier reader, the pace, the risk, the
Ashborn, the reward rule and each failure the check names. No survival_model run (a fake median class)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ashrite_model as A  # noqa: E402

NUMS = """ring d=1 kills=15 seconds=170 alive=5 speed=0 magic=6 rare=1 gold=1.0 essences=0 orbs=1
party d=1 n=5 kills=45 alive=13
ring d=2 kills=20 seconds=150 alive=7 speed=20 magic=14 rare=3 gold=2 essences=1 orbs=2
party d=2 n=5 kills=60 alive=15
ring d=3 kills=26 seconds=130 alive=9 speed=40 magic=24 rare=6 gold=3.5 essences=2 orbs=3
party d=3 n=5 kills=78 alive=17
boss tier=legendary mult=1.5 seconds=150
seal goldPerRing=0.75
spawn oneIn=4000 cooldown=1800 seasonOneIn=2000
gold minutes=8.75
hunt level=100 kills=1500
hunt level=2500 kills=800
"""

TIERS = """
	magic = {label = "Magic", hp = 2.48, speed = 10, damage = 1.30, xp = 2.0},
	rare = {label = "Rare", hp = 4.90, speed = 20, damage = 1.50, xp = 4.0},
	legendary = {label = "Legendary", hp = 7.98, speed = 30, damage = 1.70, xp = 10.0},
"""


def surv(heal=3000.0, damage=2000.0, pool=15000.0):
    return {700: {'median': {'heal': heal, 'damage': damage, 'pool': pool}, 'balance': {'pack': 7, 'tierMean': 1.025}}}


class Model(unittest.TestCase):
    def setUp(self):
        self.nums = A.numbers(NUMS)
        self.t = A.tiers(TIERS)

    def test_parse(self):
        self.assertEqual(len(self.nums['rings']), 3)
        self.assertEqual(self.nums['party'][2]['kills'], 78)
        self.assertEqual(self.nums['boss']['tier'], 'legendary')
        self.assertEqual(self.nums['hunt'], [(100.0, 1500.0), (2500.0, 800.0)])
        self.assertEqual(self.t['rare']['hp'], 4.9)

    def test_means(self):
        r = self.nums['rings'][2]
        self.assertAlmostEqual(A.mean(r, self.t, 'hp'), 1 + 0.24 * 1.48 + 0.06 * 3.9)
        self.assertAlmostEqual(A.mean_speed(r, self.t), 40 + 2.4 + 1.2)

    def test_pace_rises(self):
        rows = A.pace(self.nums, self.t, 2500)
        self.assertTrue(rows[0]['need'] < rows[1]['need'] < rows[2]['need'])
        rate = 800 / 3600.0 * A.WALK
        self.assertAlmostEqual(rows[0]['need'], 15 * A.mean(self.nums['rings'][0], self.t, 'hp') / 170 / rate)

    def test_lin(self):
        self.assertEqual(A.lin([(0, 0), (10, 10)], 5), 5)
        self.assertEqual(A.lin([(0, 0), (10, 10)], 50), 10)
        self.assertEqual(A.lin([(0, 3), (10, 10)], -5), 3)

    def test_ok(self):
        errors, rk = A.problems(self.nums, self.t, surv())
        self.assertEqual(errors, [], errors)
        rows = rk[700]
        self.assertTrue(rows[0]['sustain'] > rows[2]['sustain'])

    def test_wall(self):
        errors, _ = A.problems(self.nums, self.t, surv(heal=1000.0))
        self.assertTrue(any('a wall' in e for e in errors), errors)

    def test_no_risk(self):
        errors, _ = A.problems(self.nums, self.t, surv(heal=20000.0))
        self.assertTrue(any('no risk' in e for e in errors), errors)

    def test_too_tight(self):
        self.nums['rings'][2]['seconds'] = 40
        errors, _ = A.problems(self.nums, self.t, surv())
        self.assertTrue(any('of the kill rate' in e for e in errors), errors)

    def test_free_top(self):
        self.nums['rings'][2]['kills'] = 8
        self.nums['party'][2]['kills'] = 24
        errors, _ = A.problems(self.nums, self.t, surv())
        self.assertTrue(any('free' in e or 'asks no more' in e for e in errors), errors)

    def test_pay_must_rise(self):
        self.nums['rings'][1]['gold'] = 0.5
        errors, _ = A.problems(self.nums, self.t, surv())
        self.assertTrue(any('pays no more a minute' in e for e in errors), errors)

    def test_boss_window(self):
        self.nums['boss']['mult'] = 6
        errors, _ = A.problems(self.nums, self.t, surv())
        self.assertTrue(any('Ashborn' in e for e in errors), errors)

    def test_report(self):
        _, rk = A.problems(self.nums, self.t, surv())
        text = A.report(self.nums, self.t, rk, detail=True)
        self.assertIn('ring 3 need / party', text)
        self.assertIn('hunt 700 ring 1', text)


if __name__ == '__main__':
    unittest.main()
