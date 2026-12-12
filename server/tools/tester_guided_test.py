#!/usr/bin/env python3
"""Tests of tester_guided.py (O820, the guided tester run): the checklist data, the split among 4 bots, the row runner on fake bots, the report
section, the live view and the CLI flags of testers.py. Standard library only; run with python3 -I server/tools/tester_guided_test.py"""
import asyncio
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bot_live as BL  # noqa: E402
import tester_checks as TX  # noqa: E402
import tester_guided as G  # noqa: E402
import testers as T  # noqa: E402

TABLE = json.load(open(os.path.join(HERE, 'tester_scenarios.json'), encoding='utf-8'))


def checklist():
    return G.build_checklist(TABLE, TX.LEVEL_GATES, TX.CLOSED_KEYS)


def bots(n=4, cls='Knight', level=2500):
    return [{'name': 'Tester B%d' % i, 'cls': cls, 'level': level} for i in range(n)]


class FakeIO:
    """a bot for GuidedRun: scripted outcomes per row key, a clock that moves by the seconds each step takes"""

    def __init__(self, outcomes=None, closed=True, level=2500, cls='Knight', online=None, low=False, take=5.0):
        self.outcomes = {k: list(v) for k, v in (outcomes or {}).items()}
        self.closed, self.lvl, self.cls = closed, level, cls
        self.on = online
        self.low = low
        self.take = take
        self.t = 0.0
        self.calls = []
        self.lines = []
        self.shown = []
        self.gone = False
        self.restocks = 0
        self.hunts = 0
        self.cleaned = []

    def alive(self):
        return not self.gone

    def closed_on(self):
        return self.closed

    def level(self):
        return self.lvl

    def online(self, name):
        return True if self.on is None else name in self.on

    def now(self):
        return self.t

    def log(self, text):
        self.lines.append(text)

    def show(self, row, last, todo):
        self.shown.append((row['key'], (last or {}).get('result')))

    def supplies_low(self):
        return self.low

    async def restock(self):
        self.restocks += 1
        self.low = False
        return 'pass bought potions'

    async def short_hunt(self, seconds):
        self.hunts += 1
        self.t += seconds
        return 'hunted %d s' % seconds

    async def timed_out(self, row):
        self.cleaned.append(row['key'])

    async def sleep(self, s):
        self.t += s

    async def attempt(self, row):
        self.calls.append(row['key'])
        self.t += self.take
        seq = self.outcomes.get(row['key'])
        out = seq.pop(0) if seq else (G.OK, '', 0)
        if out == 'hang':
            await asyncio.sleep(5)
        if out[0] == 'died':
            self.gone = True
        if out[0] == 'raise':
            raise RuntimeError('boom')
        return out


def mk(key, **kw):
    r = G.row(key, G.A_UI, 'does', 'proof', kw.pop('via', ('check', key)), **kw)
    r['bot'] = 'Tester B0'
    r.setdefault('partners', kw.get('partners', []))
    return r


def run(coro):
    return asyncio.run(coro)


class ChecklistData(unittest.TestCase):
    def test_every_row_is_valid(self):
        rows = checklist()
        keys = [r['key'] for r in rows]
        self.assertEqual(len(keys), len(set(keys)), 'a row key twice')
        for r in rows:
            self.assertIn(r['area'], G.AREAS, r['key'])
            self.assertIn(r['via'][0], G.KINDS, r['key'])
            self.assertTrue(r['does'] and r['proof'], r['key'])
            self.assertGreaterEqual(r['level'], 0)
            self.assertGreaterEqual(r['pair'], 0)
            if r['via'][0] == 'none':
                self.assertTrue(r['via'][1], 'a "no test yet" row needs its reason: %s' % r['key'])
        for a in G.AREAS:
            self.assertTrue([r for r in rows if r['area'] == a and r['via'][0] != 'none'], 'area %s has no row to run' % a)

    def test_every_check_of_tester_checks_is_a_row_once(self):
        rows = checklist()
        used = [r['via'][1] for r in rows if r['via'][0] == 'check']
        self.assertEqual(len(used), len(set(used)))
        self.assertEqual(set(used), set(TX.KEYS) | set(TX.CLOSED_KEYS))
        for r in rows:
            if r['via'][0] == 'check' and r['via'][1] in TX.CLOSED_KEYS:
                self.assertTrue(r['closed'], '%s is a closed check' % r['key'])
            if r['via'][0] == 'check' and r['via'][1] in TX.LEVEL_GATES:
                self.assertEqual(r['level'], TX.LEVEL_GATES[r['via'][1]], r['key'])

    def test_the_realm_war_row(self):   # O864 phase 7: one row; while the war is off its check says SKIP "realm war off"
        rows = [r for r in checklist() if r['key'] == 'closed_realmwar']
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r['via'], ('check', 'closed_realmwar'))
        self.assertTrue(r['closed'])
        self.assertEqual(r['level'], 0, 'no level gate: a low bot still hears that the war is off')

        class OffIO:
            async def helper(self, command, kind, wait=4.0):
                return {'err': 'realm war off', 'on': False}

            async def request(self, *a):
                raise AssertionError('nothing is asked of the game while the war is off')

            async def sleep(self, s):
                pass
        res = run(TX.check_closed_realmwar(OffIO(), 'Tester B0', 'Knight', 100))
        self.assertEqual((res.status, res.detail), (TX.SKIP, 'realm war off'))
        self.assertEqual(T.GUIDED_STATUS.get(res.status), G.SKIP)
        io = FakeIO({'closed_realmwar': [(G.SKIP, res.detail, 0)]})
        g = G.GuidedRun('Tester B0', [mk('closed_realmwar', closed=True)], None, seed=1)
        run(g.run(io))
        self.assertEqual((g.results[0]['result'], g.results[0]['reason']), (G.SKIP, 'realm war off'))
        self.assertEqual(io.calls, ['closed_realmwar'], 'a SKIP is not retried')

    def test_behaviour_rows_name_a_real_step_and_module(self):
        rows = checklist()
        seen = set()
        for r in rows:
            if r['via'][0] != 'behaviour':
                continue
            _, name, module = r['via']
            self.assertTrue(callable(getattr(T.TesterBot, 'do_' + name, None)), 'testers.py has no do_%s (%s)' % (name, r['key']))
            self.assertTrue(os.path.exists(os.path.join(HERE, module + '.py')), module)
            seen.add(module)
        for m in ('tester_social', 'tester_trade', 'tester_quests', 'tester_home', 'tester_guild', 'tester_groupcontent', 'tester_pvp',
                  'tester_style', 'tester_craft', 'tester_codex', 'tester_shops', 'tester_events', 'tester_auction', 'tester_wager',
                  'tester_daily', 'tester_explore'):
            self.assertIn(m, seen, 'no row uses %s' % m)

    def test_walk_and_probe_rows(self):
        rows = checklist()
        walks = {r['via'][1] for r in rows if r['via'][0] == 'walk'}
        self.assertEqual(walks, {'hunt', 'town'})
        self.assertTrue(any(r['via'][0] == 'probe' for r in rows))

    def test_opcode_rows_from_the_scenario_table(self):
        rows = checklist()
        ops = {r['via'][1] for r in rows if r['via'][0] == 'opcode'}
        want = {n for n, e in TABLE['opcodes'].items() if not e.get('out') and e.get('actions')}
        self.assertEqual(ops, want)
        self.assertEqual(next(r for r in rows if r['key'] == 'op_bank').get('place'), 'bank')
        self.assertEqual(G.opcode_rows({}), [])

    def test_the_quiet_opcodes_of_o834(self):   # O840: no answer by design is no FAIL
        rows = {r['via'][1]: r for r in checklist() if r['via'][0] == 'opcode'}
        for name in ('rift', 'npcTravel', 'trainerMeter'):
            self.assertIn(name, rows)
            self.assertTrue(rows[name].get('quiet'), name)
        self.assertEqual(rows['cardDeck'].get('acts'), ('sync',), 'the action that always answers')
        for name, acts in (('fxOwner', ('hello',)), ('botdet', ('integrity', 'tools')), ('clientGuardHello', ('hello', 'integrity'))):
            silent = TABLE['opcodes'][name].get('silent') or {}
            for a in acts:
                self.assertIn(a, silent, '%s %s is one-way' % (name, a))
                self.assertTrue(silent[a])
        for name in G.OPCODE_STATE:
            self.assertIn(name, TABLE['opcodes'], 'OPCODE_STATE names an opcode of the table')
        # live run 2026-12-10: windows that answer only in a state the row does not make, a level gate, a step before the requests
        for name in ('altar', 'ashRite', 'sessionRecap'):
            self.assertTrue(rows[name].get('quiet'), name)
        self.assertEqual(rows['waystoneAtlas']['level'], 1100)
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos')
        for name, level in G.OPCODE_LEVEL.items():
            self.assertIn(name, TABLE['opcodes'])
            cfg = {'waystoneAtlas': 'waystone_atlas_config.lua'}[name]
            with open(os.path.join(root, cfg)) as f:
                self.assertRegex(f.read(), r'\bminLevel = %d,' % level, '%s: the level of its config' % name)
        # O984: a window a config switch turns off is a SKIP with the switch (the Waystone and Ember Atlas are off for the beta)
        for name, cfgfile in G.OPCODE_SWITCH.items():
            self.assertIn(name, TABLE['opcodes'])
            with open(os.path.join(root, cfgfile)) as f:
                off = re.search(r'^\s*enabled\s*=\s*false\s*,', f.read(), re.M) is not None
            self.assertEqual(G.switched_off(name) == cfgfile, off, name)
            if off:
                self.assertIn('switched off', rows[name]['quiet'], name)
        self.assertIsNone(G.switched_off('riftAtlas'), 'the Rift Atlas has no switch: the beta keeps it')
        self.assertEqual((rows['containerTidy'].get('prep'), rows['monsterbar'].get('prep'), rows['monsterbar']['hunt']), ('bag', 'hunt', True))
        self.assertEqual(TABLE['opcodes']['monsterbar']['hints']['query'], {'cid': '$monster'})
        self.assertEqual(TABLE['opcodes']['containerTidy']['hints']['peek'], {'cid': 0})
        import tester_scenarios as TS
        runner = TS.Scenarios.__new__(TS.Scenarios)
        runner.opcodes = {173: ('cardDeck', TABLE['opcodes']['cardDeck'])}
        self.assertEqual(runner.opcode_steps(173, ('sync',)), [('op', 173, 'sync')])
        self.assertEqual(runner.opcode_steps(173, ('nope',)), [])

    def test_no_test_yet_rows(self):
        rows = checklist()
        nt = {r['key'][3:] for r in rows if r['via'][0] == 'none'}
        self.assertIn('antibot', nt)
        self.assertNotIn('pinnacle', nt, 'pinnacle_walk covers it')
        self.assertNotIn('treasure_goblin', nt, 'goblin_walk covers it')
        self.assertNotIn('item_fusion', nt, 'the craft row covers it')
        kinds = {n for n, s in TABLE['systems'].items() if s.get('kind') in ('out', 'staff')}
        self.assertTrue(nt <= kinds)
        self.assertEqual(G.passive_count(TABLE), len([1 for s in TABLE['systems'].values() if s.get('kind') == 'passive']))

    def test_limits_have_reasons_and_name_rows(self):
        rows = checklist()
        via = {r['via'][1] for r in rows if r['via'][0] in ('check', 'behaviour')}
        for k, (secs, why) in G.LIMIT_ROW.items():
            self.assertTrue(secs > 0 and why, k)
            if k != 'hunt_short':
                self.assertIn(k, via, 'LIMIT_ROW names no row: %s' % k)
        for k, (secs, why) in G.LIMITS.items():
            self.assertIn(k, G.KINDS)
            self.assertTrue(secs > 0 and why)
        for r in rows:
            self.assertGreater(G.limit_of(r)[0], 0)
        self.assertEqual(G.limit_of(next(r for r in rows if r['key'] == 'closed_raid'))[0], 1500)
        self.assertGreater(G.limit_of(next(r for r in rows if r['key'] == 'closed_raid'))[0], TX.RAID_BUDGET + TX.RAID_LEAVE_WAIT)
        self.assertGreater(G.limit_of(next(r for r in rows if r['key'] == 'rift_walk'))[0], TX.RIFT_BUDGET_TWO)

    def test_pair_rows(self):
        rows = {r['key']: r for r in checklist()}
        for k in ('party', 'party_xp', 'loot_stranger', 'closed_arena_fight', 'closed_pvp_fight', 'trade', 'closed_raid'):
            self.assertGreaterEqual(rows[k]['pair'], 1, k)
        for k in ('closed_dungeon', 'pinnacle_party'):
            self.assertEqual(rows[k]['pair'], 3)
        self.assertTrue(rows['closed_pvp_fight']['closed'], 'PvP only in closed mode (PvP places only, testers only)')


class Split(unittest.TestCase):
    def test_even_split_of_4(self):
        rows = checklist()
        plan = G.assign(rows, bots())
        sizes = sorted(len(v) for v in plan.values())
        self.assertEqual(len(plan), 4)
        self.assertLessEqual(sizes[-1] - sizes[0], 3, sizes)   # the two class rows go to their owner's bot only when it has the class
        self.assertEqual(sum(sizes), len(G.runnable(rows)))
        allkeys = [r['key'] for v in plan.values() for r in v]
        self.assertEqual(len(allkeys), len(set(allkeys)))
        uni = G.assign([r for r in rows if not r['classes']], bots())
        s2 = sorted(len(v) for v in uni.values())
        self.assertLessEqual(s2[-1] - s2[0], 1, 'a quarter each')

    def test_areas_follow_the_bot_order(self):
        plan = G.assign([r for r in checklist() if not r['classes']], bots())
        order = {a: i for i, a in enumerate(G.AREAS)}
        firsts = [min(order[r['area']] for r in plan['Tester B%d' % i]) for i in range(4)]
        self.assertEqual(firsts, sorted(firsts))

    def test_class_and_level_rows_move(self):
        bs = [{'name': 'A', 'cls': 'Knight', 'level': 100}, {'name': 'B', 'cls': 'Beastmaster', 'level': 300},
              {'name': 'C', 'cls': 'Knight', 'level': 2000}, {'name': 'D', 'cls': 'Lich', 'level': 600}]
        plan = G.assign(checklist(), bs)
        owner = {r['key']: n for n, rs in plan.items() for r in rs}
        self.assertEqual(owner['beastmaster_wolf'], 'B')
        self.assertEqual(owner['necro_minions'], 'D')
        self.assertEqual(owner['pinnacle_walk'], 'C', 'level 1800 row to the bot that has it')
        for n, rs in plan.items():
            for r in rs:
                self.assertEqual(r['bot'], n)

    def test_long_and_last_rows_at_the_end(self):
        plan = G.assign(checklist(), bots())
        for n, rs in plan.items():
            longs = [G.limit_of(r)[0] >= G.LONG for r in rs if not r['last']]
            self.assertEqual(longs, sorted(longs), n)
            lasts = [r['last'] for r in rs]
            self.assertEqual(lasts, sorted(lasts))
        owner = [rs for rs in plan.values() if any(r['key'] == 'ascension_walk' for r in rs)][0]
        self.assertEqual(owner[-1]['key'], 'ascension_walk')

    def test_partners_are_other_bots_of_the_run(self):
        plan = G.assign(checklist(), bots())
        names = set(plan)
        for n, rs in plan.items():
            for r in rs:
                self.assertEqual(len(r['partners']), min(r['pair'], 3), r['key'])
                self.assertNotIn(n, r['partners'])
                self.assertTrue(set(r['partners']) <= names)
        one = G.assign(checklist(), bots(1))
        self.assertTrue(all(r['partners'] == [] for r in one['Tester B0']))
        self.assertEqual(G.assign(checklist(), []), {})


class Select(unittest.TestCase):
    """--only of a guided run (the live tester run in CI): rows by key or by area, the unknown names told"""

    def test_empty_keeps_every_row(self):
        rows = checklist()
        kept, unknown = G.select_rows(rows, '')
        self.assertEqual(len(kept), len(rows))
        self.assertEqual(unknown, [])

    def test_by_key_and_by_area(self):
        rows = checklist()
        key = G.runnable(rows)[0]['key']
        kept, unknown = G.select_rows(rows, key + ', economy ,nosuchrow')
        self.assertIn(key, [r['key'] for r in kept])
        self.assertTrue(any(r['area'] == 'economy' for r in kept))
        self.assertTrue(all(r['key'] == key or r['area'] == 'economy' for r in kept))
        self.assertEqual(unknown, ['nosuchrow'])
        plan = G.assign(kept, bots())
        self.assertEqual(sum(len(v) for v in plan.values()), len(G.runnable(kept)))


class Runner(unittest.TestCase):
    def go(self, rows, io, hub=None):
        g = G.GuidedRun('Tester B0', rows, hub, seed=1)
        done = run(g.run(io))
        return g, done

    def test_ok(self):
        io = FakeIO()
        g, done = self.go([mk('a'), mk('b')], io)
        self.assertTrue(done)
        self.assertEqual([r['result'] for r in g.results], [G.OK, G.OK])
        self.assertEqual(io.calls, ['a', 'b'])
        self.assertEqual(g.results[0]['seconds'], 5)
        self.assertTrue(g.finished)
        self.assertEqual(io.shown[1], ('b', G.OK))

    def test_fail_after_one_retry_never_a_third(self):
        io = FakeIO({'a': [(G.FAIL, 'x broke', 0), (G.FAIL, 'x broke', 0), (G.OK, '', 0)]})
        g, _ = self.go([mk('a'), mk('b')], io)
        self.assertEqual(io.calls, ['a', 'a', 'b'])
        self.assertEqual(g.results[0]['result'], G.FAIL)
        self.assertEqual(g.results[0]['tries'], 2)
        self.assertEqual(g.results[0]['reason'], 'x broke')
        for k in ('a', 'b'):
            self.assertLessEqual(io.calls.count(k), 1 + G.RETRIES)

    def test_retry_that_passes(self):
        io = FakeIO({'a': [(G.FAIL, 'first', 0), (G.OK, '', 0)]})
        g, _ = self.go([mk('a')], io)
        self.assertEqual(g.results[0]['result'], G.OK)
        self.assertEqual(g.results[0]['tries'], 2)
        self.assertEqual(g.results[0]['seconds'], 10)

    def test_two_reasons_kept(self):
        io = FakeIO({'a': [(G.FAIL, 'one', 0), (G.FAIL, 'two', 0)]})
        g, _ = self.go([mk('a')], io)
        self.assertEqual(g.results[0]['reason'], 'one / two')

    def test_skip_is_not_retried(self):
        io = FakeIO({'a': [(G.SKIP, 'level', 0)]})
        g, _ = self.go([mk('a')], io)
        self.assertEqual(io.calls, ['a'])
        self.assertEqual(g.results[0]['result'], G.SKIP)

    def test_skip_closed_mode_off(self):
        io = FakeIO(closed=False)
        g, _ = self.go([mk('c', closed=True), mk('d')], io)
        self.assertEqual(io.calls, ['d'])
        self.assertEqual((g.results[0]['result'], g.results[0]['reason']), (G.SKIP, 'closed mode off'))

    def test_skip_class_and_level(self):
        io = FakeIO(level=100, cls='Knight')
        g, _ = self.go([mk('w', classes=('Beastmaster',)), mk('p', level=1800)], io)
        self.assertEqual(io.calls, [])
        self.assertIn('Beastmaster', g.results[0]['reason'])
        self.assertIn('1800', g.results[1]['reason'])

    def test_time_limit(self):
        G.LIMIT_ROW['zz_slow'] = (0.05, 'a test limit')
        try:
            io = FakeIO({'zz_slow': ['hang', 'hang']})
            r = mk('zz_slow')
            g, _ = self.go([r, mk('b')], io)
        finally:
            del G.LIMIT_ROW['zz_slow']
        self.assertEqual(io.calls, ['zz_slow', 'zz_slow', 'b'])
        self.assertEqual(g.results[0]['result'], G.FAIL)
        self.assertIn('time limit', g.results[0]['reason'])
        self.assertEqual(io.cleaned, ['zz_slow', 'zz_slow'])

    def test_a_step_that_breaks_is_a_failed_try(self):
        io = FakeIO({'a': [('raise',), ('raise',)]})
        g, _ = self.go([mk('a')], io)
        self.assertEqual(g.results[0]['result'], G.FAIL)
        self.assertIn('boom', g.results[0]['reason'])

    def test_death_goes_on_after_the_next_login(self):
        io = FakeIO({'a': [('died', 'x', 0), (G.OK, '', 0)]})
        g = G.GuidedRun('Tester B0', [mk('a'), mk('b')], seed=1)
        self.assertFalse(run(g.run(io)))
        self.assertEqual(g.results, [])
        io.gone = False   # the next login
        self.assertTrue(run(g.run(io)))
        self.assertEqual([r['result'] for r in g.results], [G.OK, G.OK])
        self.assertEqual(g.results[0]['tries'], 2)

    def test_two_deaths_are_a_skip(self):
        io = FakeIO({'a': [('died', 'x', 0), ('died', 'x', 0)]})
        g = G.GuidedRun('Tester B0', [mk('a'), mk('b')], seed=1)
        run(g.run(io))
        io.gone = False
        run(g.run(io))
        io.gone = False
        run(g.run(io))
        self.assertEqual(g.results[0]['result'], G.SKIP)
        self.assertIn('died in both tries', g.results[0]['reason'])
        self.assertEqual(io.calls.count('a'), 2)

    def test_walk_fallback_counted(self):
        io = FakeIO({'a': [(G.FAIL, 'no', 1), (G.OK, '', 2)]})
        g, _ = self.go([mk('a')], io)
        self.assertEqual(g.results[0]['fallbacks'], 3)
        lines = G.report_lines({'plan': {'Tester B0': ['a']}, 'rows': g.results})
        self.assertIn('helper teleports in place of walking: 3', '\n'.join(lines))

    def test_supplies_and_short_hunt_only_when_needed(self):
        io = FakeIO(low=True)
        g, _ = self.go([mk('a'), mk('h', hunt=True), mk('b')], io)
        self.assertEqual(io.restocks, 1)
        self.assertEqual(io.hunts, 1)
        self.assertEqual((g.supplies, g.hunts), (1, 1))

    def test_unreached_rows(self):
        g = G.GuidedRun('Tester B0', [mk('a'), mk('b')], seed=1)
        g.finish('not reached: the run ended')
        self.assertEqual([r['result'] for r in g.results], [G.SKIP, G.SKIP])
        self.assertTrue(g.finished)

    def test_sink_gets_every_verdict(self):
        got = []
        g = G.GuidedRun('Tester B0', [mk('a'), mk('c', closed=True)], seed=1, sink=got.append)
        run(g.run(FakeIO(closed=False)))
        self.assertEqual([d['key'] for d in got], ['a', 'c'])


class Pairs(unittest.TestCase):
    def test_hub(self):
        h = G.GuidedHub(['A', 'B', 'C'])
        self.assertFalse(h.free_for('B', 'A'), 'an idle bot of the run is no partner unless held')
        self.assertTrue(h.free_for('Someone Else', 'A'))
        self.assertTrue(h.begin('B'))
        self.assertFalse(h.claim('A', ['B']), 'B is in a row of its own')
        h.end('B')
        self.assertTrue(h.claim('A', ['B']))
        self.assertTrue(h.free_for('B', 'A'))
        self.assertFalse(h.free_for('B', 'C'))
        self.assertFalse(h.begin('B'), 'a held bot starts no row')
        self.assertFalse(h.claim('C', ['B']))
        h.release('A')
        self.assertEqual(h.state['B'], 'idle')
        h.finish('C')
        self.assertTrue(h.claim('A', ['C']))
        h.release('A')
        self.assertEqual(h.state['C'], 'done')

    def test_pair_row_holds_its_partner(self):
        hub = G.GuidedHub(['Tester B0', 'Tester B1'])
        seen = []

        class PairIO(FakeIO):
            async def attempt(self, row):
                seen.append((hub.state['Tester B1'], hub.free_for('Tester B1', 'Tester B0')))
                return await FakeIO.attempt(self, row)
        r = mk('party', pair=1)
        r['partners'] = ['Tester B1']
        g = G.GuidedRun('Tester B0', [r], hub, seed=1)
        run(g.run(PairIO()))
        self.assertEqual(seen, [('held', True)])
        self.assertEqual(hub.state['Tester B1'], 'idle', 'released after the row')
        self.assertEqual(g.results[0]['result'], G.OK)

    def test_partner_offline_or_busy(self):
        r = mk('party', pair=1)
        r['partners'] = ['Tester B1']
        g = G.GuidedRun('Tester B0', [dict(r)], G.GuidedHub(['Tester B0', 'Tester B1']), seed=1)
        io = FakeIO(online=set())
        run(g.run(io))
        self.assertEqual(io.calls, [])
        self.assertIn('not in game', g.results[0]['reason'])
        hub = G.GuidedHub(['Tester B0', 'Tester B1'])
        hub.begin('Tester B1')   # the partner is in a long row of its own
        g = G.GuidedRun('Tester B0', [dict(r)], hub, seed=1)
        io = FakeIO()
        run(g.run(io))
        self.assertEqual(g.results[0]['result'], G.SKIP)
        self.assertIn('partner busy', g.results[0]['reason'])
        self.assertGreaterEqual(io.t, G.PAIR_WAIT[0])
        g = G.GuidedRun('Tester B0', [dict(r, partners=[])], G.GuidedHub(['Tester B0']), seed=1)
        run(g.run(FakeIO()))
        self.assertIn('one bot', g.results[0]['reason'])

    def test_two_bots_claim_each_other(self):
        """A's pair row wants B and B's pair row wants A: one waits as the other's partner, both rows end, no deadlock"""
        hub = G.GuidedHub(['A', 'B'])
        ra, rb = mk('pa', pair=1), mk('pb', pair=1)
        ra['partners'], rb['partners'] = ['B'], ['A']

        class Real(FakeIO):
            async def sleep(self, s):
                self.t += s
                await asyncio.sleep(0)

            async def attempt(self, row):
                self.calls.append(row['key'])
                for _ in range(5):
                    await asyncio.sleep(0)
                return G.OK, '', 0
        ga, gb = G.GuidedRun('A', [ra], hub, seed=1), G.GuidedRun('B', [rb], hub, seed=2)

        async def both():
            return await asyncio.gather(ga.run(Real()), gb.run(Real()))
        self.assertEqual(run(both()), [True, True])
        self.assertEqual((ga.results[0]['result'], gb.results[0]['result']), (G.OK, G.OK))
        self.assertTrue(hub.all_done())


class Report(unittest.TestCase):
    def test_section(self):
        rows = checklist()
        plan = G.assign(rows, bots())
        st = G.new_state(rows, plan, TABLE)
        st['rows'] = [{'area': 'economy', 'key': 'chore_gamble', 'bot': 'Tester B1', 'result': G.OK, 'seconds': 40, 'reason': '', 'fallbacks': 0, 'tries': 1},
                      {'area': 'combat', 'key': 'dual_blades', 'bot': 'Tester B0', 'result': G.FAIL, 'seconds': 90, 'reason': 'no off hand hit', 'fallbacks': 1, 'tries': 2},
                      {'area': 'social', 'key': 'closed_guards', 'bot': 'Tester B2', 'result': G.SKIP, 'seconds': 0, 'reason': 'closed mode off', 'fallbacks': 0, 'tries': 0}]
        text = '\n'.join(G.report_lines(st))
        self.assertTrue(text.startswith('== Guided run (O820)'))
        nt = len([r for r in rows if r['via'][0] == 'none'])
        self.assertIn('totals: OK 1, FAIL 1, SKIP 1, no test yet %d' % nt, text)
        self.assertLess(text.index('FAIL combat / dual_blades'), text.index('chore_gamble'))
        table = text[text.index('area '):]
        self.assertLess(table.index('dual_blades'), table.index('closed_guards'))
        self.assertLess(table.index('closed_guards'), table.index('chore_gamble'))
        self.assertIn('NO TEST YET', text)
        self.assertIn('passive systems', text)
        self.assertEqual(G.report_lines({}), [])
        self.assertEqual(G.report_lines(None), [])


class Live(unittest.TestCase):
    def test_guided_view(self):
        r = {'key': 'closed_market', 'area': 'economy', 'does': 'lists and buys'}
        v = BL.decision_view('guided', guided=(r, {'key': 'chore_gamble', 'result': G.OK, 'seconds': 40, 'reason': ''}, [r, {'key': 'trade'}]))
        self.assertEqual(v['goal'], 'Teste: closed_market')
        self.assertIn('chore_gamble: OK in 40 s', v['why'])
        self.assertEqual(v['plan'], ['Teste: trade'])
        v = BL.guided_view(r)
        self.assertIn('first row', v['why'])
        self.assertIn('guided', BL.GOALS)

    def test_testers_guided_free(self):
        self.assertTrue(T.guided_free('Tester Abc', 'Tester Bcd'))
        T.GUIDED['hub'] = G.GuidedHub(['Tester Abc', 'Tester Bcd'])
        try:
            self.assertFalse(T.guided_free('Tester Abc', 'Tester Bcd'))
            T.GUIDED['hub'].claim('Tester Bcd', ['Tester Abc'])
            self.assertTrue(T.guided_free('Tester Abc', 'Tester Bcd'))
        finally:
            T.GUIDED['hub'] = None


class Cli(unittest.TestCase):
    BASE = ['run', '--server-dir', '/nonexistent', '--key-file', '/nonexistent/key']

    def test_guided_flag(self):
        a = T.parse(self.BASE + ['--guided'])
        self.assertTrue(a.guided)
        self.assertEqual(a.count, G.BOTS)
        self.assertEqual(T.parse(self.BASE + ['--guided', '--count', '6']).count, 6)
        self.assertIsNone(T.parse(self.BASE).count)
        self.assertFalse(T.parse(self.BASE).guided)
        a = T.parse(self.BASE + ['--guided', '--closed'])
        self.assertTrue(a.guided and a.closed)

    def test_guided_refusals(self):
        for extra in (['--journey'], ['--keystones'], ['--checks'], ['--video', '--checks', '--closed', '--only', 'pinnacle_party']):
            with self.assertRaises(SystemExit, msg=extra):
                T.parse(self.BASE + ['--guided'] + extra)

    def test_a_guided_closed_run_walks(self):
        class B:
            pass
        b = B()
        b.args = T.parse(self.BASE + ['--guided', '--closed'])
        self.assertTrue(T.TesterBot.walking(b))
        b.args = T.parse(self.BASE + ['--closed'])
        self.assertFalse(T.TesterBot.walking(b))

    def test_act_picks_guided(self):
        self.assertTrue(callable(T.TesterBot.do_guided))
        self.assertFalse(T.TesterBot.guided_done)
        self.assertIn('--guided (O820', T.__doc__)


if __name__ == '__main__':
    unittest.main()
