#!/usr/bin/env python3
"""Tests of tools/rarityforge_model.py (O931) on synthetic numbers, then the real config passes. Run: python3 -I
server/tools/rarityforge_model_test.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rarityforge_model as M  # noqa: E402

BASE = """forge ilvlDiv=100 npcFloor=1.25 minLevel=100 chance=0.1 pity=divine
step place=1 gold=10000 tier=1 count=1 tierName=Faint tierMin=100 tierGold=1000
step place=2 gold=100000 tier=2 count=1 tierName=Lucid tierMin=500 tierGold=3000
step place=3 gold=500000 tier=4 count=1 tierName=Searing tierMin=1000 tierGold=20000
npc place=1 items=10 floorHits=3 worstRatio=1.25 worstId=2400 worstIlvl=0 maxGain=1000
npc place=2 items=10 floorHits=0 worstRatio=2.0 worstId=2400 worstIlvl=0 maxGain=2000
npc place=3 items=10 floorHits=0 worstRatio=3.0 worstId=2400 worstIlvl=0 maxGain=3000
divine p=0.1 n=27 ramp=0.25 mean=9.0 shift=0.098 derived=27
hunt level=100 gold=100000
hunt level=500 gold=1000000
hunt level=1000 gold=1500000
"""


def edit(text, old, new):
    assert old in text, old
    return text.replace(old, new)


class Model(unittest.TestCase):
    def test_parse(self):
        n = M.numbers(BASE)
        self.assertEqual(n['forge']['npcFloor'], 1.25)
        self.assertEqual(len(n['step']), 3)
        self.assertEqual(n['step'][2]['tierName'], 'Searing')
        self.assertEqual(n['hunt'][1], (500, 1000000))

    def test_clean(self):
        self.assertEqual(M.problems(M.numbers(BASE)), [])

    def test_hours(self):
        rows = M.table(M.numbers(BASE))
        self.assertAlmostEqual(rows[0]['gold'], 20000)
        self.assertAlmostEqual(rows[0]['hours'], 0.2)
        self.assertAlmostEqual(rows[1]['hours'], 0.2)

    def test_divine(self):
        d = M.divine(M.numbers(BASE))
        self.assertAlmostEqual(d['meanGold'], 9.0 * 1000000)
        self.assertAlmostEqual(d['meanHours'], 6.0)
        self.assertAlmostEqual(d['worstHours'], 18.0)

    def test_loop(self):
        bad = M.problems(M.numbers(edit(BASE, 'worstRatio=1.25', 'worstRatio=1.05')))
        self.assertTrue(any('NPC gain' in b for b in bad), bad)
        bad = M.problems(M.numbers(edit(BASE, 'npcFloor=1.25', 'npcFloor=1.0')))
        self.assertTrue(any('npcFloor' in b for b in bad), bad)

    def test_step_hours(self):
        bad = M.problems(M.numbers(edit(BASE, 'gold=10000 tier=1', 'gold=100 tier=1')))
        self.assertTrue(any('step 1' in b for b in bad), bad)
        bad = M.problems(M.numbers(edit(BASE, 'gold=100000 tier=2', 'gold=2000000 tier=2')))
        self.assertTrue(any('step 2' in b for b in bad), bad)

    def test_divine_limits(self):
        bad = M.problems(M.numbers(edit(BASE, 'mean=9.0', 'mean=11.0')))
        self.assertTrue(any('1 / chance' in b for b in bad), bad)
        bad = M.problems(M.numbers(edit(BASE, 'derived=27', 'derived=30')))
        self.assertTrue(any('deriveN' in b for b in bad), bad)
        bad = M.problems(M.numbers(edit(BASE, 'shift=0.098', 'shift=0.2')))
        self.assertTrue(any('shift' in b or 'moves' in b for b in bad), bad)
        bad = M.problems(M.numbers(edit(BASE, 'gold=500000 tier=4', 'gold=50000 tier=4')))
        self.assertTrue(any('on average' in b for b in bad), bad)
        bad = M.problems(M.numbers(edit(BASE, 'n=27 ramp', 'n=60 ramp')))
        self.assertTrue(any('certain try' in b for b in bad), bad)

    def test_real(self):
        self.assertEqual(M.problems(), [])
        d = M.divine()
        self.assertEqual(d['n'], 27)
        self.assertLessEqual(d['mean'], 10.0)


if __name__ == '__main__':
    unittest.main()
