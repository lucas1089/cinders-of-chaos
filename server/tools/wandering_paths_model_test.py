#!/usr/bin/env python3
"""Tests of tools/wandering_paths_model.py (O964): the real numbers pass, and each failure the check names is found on a
changed copy of them (gold over the limit, an option that buys no more, a price out of order, an option that pays back,
rerolls that do not grow, P.goldRow and the model apart)."""
import copy
import os
import sys
import unittest
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wandering_paths_model as W  # noqa: E402

LUA = testskip.which(os.environ.get('LUAJIT', 'luajit'))


@unittest.skipUnless(LUA, 'testskip.which found no luajit')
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


SERVER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL_PLANS = ('rimecrown_depths', 'lanternless_catacombs')   # live tester run 2026-12-11: a level 1000 path's hunts (900-1200 after raise)

SPAWN_LUA = r"""
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/wandering_paths_config.lua")
dofile("data/scripts/chaos/wandering_paths_core.lua")
local P = ChaosWanderingPathsCore
local id, x, y, z, lo, hi, file = arg[1], tonumber(arg[2]), tonumber(arg[3]), tonumber(arg[4]), tonumber(arg[5]), tonumber(arg[6]), arg[7]
local hunts = P.hunts(cfg, {places = {{id = id, name = id, level = {lo, hi}, arrival = {x = x, y = y, z = z}}}})
local f = io.open(file, "rb")
local text = f:read("*a")
f:close()
local c = P.spawnCounts(cfg, hunts, text)
local kept = P.withSpawns(cfg, hunts, c)
local w = {area = {radius = 8, floors = 0}}
local win = P.spawnCounts(w, {{id = "win", level = 1, at = {x = x, y = y, z = z}}}, text, nil)
print(c[id], #kept, win.win, cfg.minSpawns)
"""


@unittest.skipUnless(LUA, 'testskip.which found no luajit')
class RealHuntSpawns(unittest.TestCase):
    """O971: the hunts of the live run's path, compiled from the real plans: the arrival (the protection zone camp) has no spawn within the 8
    tiles the v62 helper looked at, the area round it holds far more than minSpawns, so the core keeps the hunt and the bot must walk in"""

    def test_real_plans(self):
        import json
        import subprocess
        import tempfile
        lua = os.environ.get('LUAJIT', 'luajit')
        with tempfile.TemporaryDirectory() as out:
            script = os.path.join(out, 'spawn.lua')
            with open(script, 'w') as f:
                f.write(SPAWN_LUA)
            for pid in REAL_PLANS:
                plan = os.path.join(SERVER, 'tools', 'areaplan', 'plans', pid + '.json')
                subprocess.run([sys.executable, '-I', os.path.join(SERVER, 'tools', 'area_planner.py'), 'compile', plan, out],
                               check=True, capture_output=True)
                man = json.load(open(os.path.join(out, pid + '.json')))
                lo, hi = json.load(open(plan))['level']
                x, y, z = man['arrival']
                got = subprocess.run([lua, script, pid, str(x), str(y), str(z), str(lo), str(hi), os.path.join(out, pid + '-spawn.xml')],
                                     cwd=SERVER, check=True, capture_output=True, text=True).stdout.split()
                area, kept, window, need = (int(v) for v in got)
                self.assertGreaterEqual(area, 50, '%s: the area round the arrival holds the hunt\'s spawns' % pid)
                self.assertGreaterEqual(area, need, pid)
                self.assertEqual(kept, 1, '%s: the core keeps a hunt with spawns' % pid)
                self.assertEqual(window, 0, '%s: no spawn within 8 tiles of the arrival on its floor (the camp): the cause of the live SKIP' % pid)


class Survival(unittest.TestCase):
    """O979 (live run 6): the survival rule on a fake survival table, then on the real numbers"""

    @staticmethod
    def table(damage=100.0, heal=150.0):
        rows = {c: {'damage': damage, 'heal': heal, 'pool': 1000.0, 'health': 1000.0} for c in ('a', 'b', 'c')}
        return lambda h, gap: {'rows': rows, 'median': {'damage': damage}}

    @staticmethod
    def nums(plain, harder):
        return {'survival': [{'level': 1000, 'tier': 5, 'top': 1.15, 'raised': 1.2, 'plain': plain, 'harder': harder}]}

    @staticmethod
    def stack(hit, heal=1.0, ground=0.0):
        return {'hit': hit, 'heal': heal, 'ground': ground, 'mods': ['x %s' % hit]}

    def test_mild_stacks_pass(self):
        rows = W.survival_rows(self.nums([self.stack(1.2)], [self.stack(1.4)]), self.table())
        self.assertEqual(W.survival_problems(rows), [])
        self.assertEqual([r['hunt'] for r in rows], [1150, 1200])

    def test_plain_roll_that_kills(self):
        # 1.8 x the plain hunt is under the relative cap, but with healing equal to the plain damage the median class heals
        # 0.56 x the stack and dies in 12.5 s: a failure of the plain roll only
        rows = W.survival_rows(self.nums([self.stack(1.8)], [self.stack(1.0)]), self.table(heal=100.0))
        errs = W.survival_problems(rows)
        self.assertTrue(any('level 1000 plain' in e and 'dies in' in e for e in errs), errs)
        self.assertFalse(any('level 1000 all' in e for e in errs), errs)

    def test_bought_roll_over_the_relative_cap(self):
        rows = W.survival_rows(self.nums([self.stack(1.0)], [self.stack(1.5, heal=0.6)]), self.table())
        errs = W.survival_problems(rows)
        self.assertTrue(any('level 1000 all' in e and 'presses' in e for e in errs), errs)

    def test_ground_counts(self):
        st = self.stack(1.0, ground=10.0)
        e = W.stack_eval(self.table()(0, 0), st)
        self.assertAlmostEqual(e['pressure'], (100.0 + 1000.0 * 0.10 * W.GROUND_STAND) / 150.0)

    def test_no_pack_is_named(self):
        rows = W.survival_rows(self.nums([], []), lambda h, gap: {'rows': {}, 'median': {'damage': 0}})
        self.assertEqual(W.survival_problems(rows), ['no level with a hunt pack for the survival check'])

    @unittest.skipUnless(LUA, 'testskip.which found no luajit')
    def test_real_numbers_hold(self):
        nums = W.numbers()
        self.assertEqual([s['level'] for s in nums['survival']], W.SURVIVAL_LEVELS)
        rows = W.survival_rows(nums)
        self.assertEqual(W.survival_problems(rows), [])
        for r in rows:
            if not r.get('skip'):
                for st in nums['survival'][0]['harder']:
                    self.assertLessEqual(st['pressure'], 1.5 + 1e-6)


if __name__ == '__main__':
    unittest.main()
