#!/usr/bin/env python3
"""Tests of audit_path_hunts.py (O975): the reach rule on synthetic hunts (a camp with a way out, a sealed camp, an arrival on
another floor, a hole to the floor below, spawns outside the path's area), the config read, the hunts offered, one real plan."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audit_path_hunts as A

CFG = dict(minHuntLevel=400, minSpawns=10, radius=60, floors=2)


def camp(gap=True, z=7):
    """a 7 x 7 camp at (100, 100) walled round, a gap east when `gap`, and a hall 20 tiles west of it reached round the north"""
    walk = set()
    for x in range(60, 140):
        for y in range(80, 120):
            wall = (x in (96, 104) and 96 <= y <= 104) or (y in (96, 104) and 96 <= x <= 104)
            if wall and not (gap and x == 104 and y == 100):
                continue
            walk.add((x, y, z))
    return walk


class ReachRule(unittest.TestCase):
    def test_camp_with_way_out(self):
        spawns = [dict(x=80, y=100, z=7, count=4) for _ in range(3)]
        r = A.reach_row((100, 100, 7), camp(True), [], spawns, CFG)
        self.assertEqual((r['area'], r['reached']), (12, 12))
        self.assertTrue(r['ok'])
        self.assertGreater(r['nearest'], 20, 'round the camp, not through its west wall')

    def test_sealed_camp_fails(self):
        spawns = [dict(x=80, y=100, z=7, count=4) for _ in range(3)]
        r = A.reach_row((100, 100, 7), camp(False), [], spawns, CFG)
        self.assertEqual((r['area'], r['reached']), (12, 0))
        self.assertFalse(r['ok'])
        self.assertIsNone(r['nearest'])

    def test_arrival_off_the_walk_fails(self):
        spawns = [dict(x=80, y=100, z=7, count=20)]
        r = A.reach_row((100, 100, 8), camp(True), [], spawns, CFG)
        self.assertFalse(r['arrival_walkable'])
        self.assertFalse(r['ok'])

    def test_floor_below_by_a_hole(self):
        walk = camp(True) | {(x, y, 8) for x in range(70, 90) for y in range(90, 110)}
        spawns = [dict(x=75, y=100, z=8, count=12)]
        self.assertFalse(A.reach_row((100, 100, 7), walk, [], spawns, CFG)['ok'], 'no way down')
        r = A.reach_row((100, 100, 7), walk, [((110, 100, 7), (80, 100, 8))], spawns, CFG)
        self.assertTrue(r['ok'])
        self.assertEqual(r['reached'], 12)

    def test_outside_the_area_does_not_count(self):
        walk = {(x, 100, 7) for x in range(100, 300)}
        spawns = [dict(x=200, y=100, z=7, count=30), dict(x=150, y=100, z=7, count=5)]
        r = A.reach_row((100, 100, 7), walk, [], spawns, CFG)
        self.assertEqual((r['area'], r['reached']), (5, 5), 'only the spawns within the radius of the arrival')
        self.assertFalse(r['ok'])


class Inputs(unittest.TestCase):
    def test_config(self):
        c = A.read_config()
        for k in ('minHuntLevel', 'minSpawns', 'radius', 'floors'):
            self.assertGreater(c[k], 0, k)

    def test_hunt_level(self):
        self.assertEqual(A.hunt_level([1000, 1150]), 1075)
        self.assertEqual(A.hunt_level([500, 0]), 500)

    def test_offered(self):
        ids = {t[0] for t in A.offered(cfg=CFG)}
        self.assertIn('slagmourn_foundry', ids)
        self.assertNotIn('thistlewood_hollow', ids, 'a level 6-12 hunt is no path')

    def test_import_spawns(self):
        plan = {'origin': {'z': 11}, 'spawns': [{'points': [[10, 20, [[1, 0], [0, 1]]], [30, 40, []]]}]}
        self.assertEqual(A.import_spawns(plan), [dict(x=10, y=20, z=11, count=3), dict(x=30, y=40, z=11, count=1)])


class RealPlan(unittest.TestCase):
    def test_slagmourn_foundry(self):
        """the hunt of the fourth live run (2026-12-11): every monster of its area reached on foot, the nearest 36 steps out of the camp"""
        rows = []
        for pid, path, lv in A.offered():
            if pid == 'slagmourn_foundry':
                rows.append(A.audit_plan((pid, path, lv, A.read_config())))
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertTrue(r['ok'])
        self.assertEqual(r['arrival'], (14376, 14783, 10))
        self.assertEqual(r['reached'], r['area'])
        self.assertGreater(r['nearest'], 6, 'past the engine path search of the helper (100 closed nodes)')


if __name__ == '__main__':
    unittest.main()
