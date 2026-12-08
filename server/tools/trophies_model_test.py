#!/usr/bin/env python3
"""Tests of tools/trophies_model.py (O932) on synthetic configs, then the real config passes. Run: python3 -I
server/tools/trophies_model_test.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trophies_model as M  # noqa: E402

CFG = '''return {
	firstItem = 60301,
	grades = {"Bronze", "Silver", "Gold"},
	drop = {first = true, chance = 0.25},
	fuse = {copies = 3, gold = {50000, 250000}},
	bosses = {
		{key = "a", stat = "a", boss = "A", stockId = 1},
		{key = "b", stat = "b", boss = "B", stockId = 2}
	}
}'''
HUNT = 'hunting = {{100, 100000}, {800, 1000000}}\n}'


class Model(unittest.TestCase):
    def setUp(self):
        self.hunt = M.hunting(HUNT)

    def test_parse(self):
        c = M.config(CFG)
        self.assertEqual(c['chance'], 0.25)
        self.assertEqual(c['gold'], [50000, 250000])
        self.assertEqual(c['bosses'], 2)
        self.assertEqual(c['power'], [])

    def test_table(self):
        rows = M.table(M.config(CFG), self.hunt)
        self.assertAlmostEqual(rows[1]['kills'], 9.0)
        self.assertAlmostEqual(rows[2]['kills'], 33.0)
        self.assertEqual(rows[2]['gold'], 400000)
        self.assertAlmostEqual(rows[2]['hours'], 0.4)

    def test_clean(self):
        self.assertEqual(M.problems(M.config(CFG), self.hunt, set()), [])

    def test_npc_price(self):
        bad = M.problems(M.config(CFG), self.hunt, {60303})
        self.assertTrue(any('NPC buys' in b for b in bad), bad)

    def test_power(self):
        bad = M.problems(M.config(CFG.replace('firstItem', 'bonus = 2,\n\tfirstItem')), self.hunt, set())
        self.assertTrue(any('cosmetic' in b for b in bad), bad)

    def test_pace(self):
        bad = M.problems(M.config(CFG.replace('chance = 0.25', 'chance = 0.05')), self.hunt, set())
        self.assertTrue(any('Gold trophy takes' in b for b in bad), bad)
        self.assertTrue(any('first Silver' in b for b in bad), bad)
        bad = M.problems(M.config(CFG.replace('chance = 0.25', 'chance = 1')), self.hunt, set())
        self.assertTrue(any('Gold trophy takes' in b for b in bad), bad)

    def test_gold(self):
        bad = M.problems(M.config(CFG.replace('{50000, 250000}', '{500000, 2500000}')), self.hunt, set())
        self.assertTrue(any('hunting gold' in b for b in bad), bad)
        bad = M.problems(M.config(CFG.replace('{50000, 250000}', '{0, 0}')), self.hunt, set())
        self.assertTrue(any('no sink' in b for b in bad), bad)

    def test_real(self):
        self.assertEqual(M.problems(), [])


if __name__ == '__main__':
    unittest.main()
