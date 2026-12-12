#!/usr/bin/env python3
"""Tests of tester_pvp.py (O811, server/README.md "Bots in PvP and the arena (O811)"): the rules read from the server files, the target filter
(a tester bot of the run, inside a PvP place, in the same place: nothing else is ever a target), the target choice (the healer first, the
lowest health, no kill from behind more than a player would, no spawn camping), the burst, the retreat and the PvP heal thresholds, the
appetite and the needs, the run's board (caps, cooldown, the arena queue, never matched, duel invitations, the battleground call), the
finding rules (skulls, ratings, results, levels, overdue matches, scores, burst, time to kill, the probe), the shared fight loop on a fake io,
the model comparison, the clean-up statements, the report, the words, determinism; then the wiring in testers.py on fake bots: off without the
closed switch, the needs in the act loop, the target packet and its filter, a skull and a death in a PvP place, a duel in the Marches and an
arena match played to the end with the rating read.

Run: python3 -I server/tools/tester_pvp_test.py (standard library only; no server)."""
import asyncio
import os
import random
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', '..', 'tools', 'ci'))
import tester_pvp as PVP  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- the rules of the server files
R = PVP.rules()
for f in ('arena_config.lua', 'battleground_config.lua', 'pvpzone_config.lua', 'healing_rules_core.lua', 'pvp_balance_config.lua'):
    ok(f in R['source'], 'read from the server: ' + f)
eq((R['arena']['ratio'], R['arena']['slack'], R['arena']['minLevel']), (0.8, 20, 50), 'the arena level rule of arena_config.lua')
eq(sorted(R['arena']['modes'].items()), [('1v1', 1), ('2v2', 2), ('3v3', 3)], 'the arena modes')
eq((R['bg']['minLevel'], R['bg']['teamMin'], R['bg']['winScore'], R['bg']['tickMax']), (100, 5, 1000, 20), 'the battleground numbers')
eq((R['zone']['minLevel'], R['zone']['ratio']), (150, 0.6), 'the Marches: level and the anti-farming ratio')
eq(R['healingTaken'], 0.70, 'the PvP heal rule of healing_rules_core.lua')
eq((R['burstMax'], R['killMin'], R['burstSeconds']), (0.9, 4.0, 3.0), 'pvp_balance_config.lua')
eq(PVP.rules('/nonexistent')['source'], PVP.STOCK['source'], 'no files: the stock numbers, named as such')

ok(PVP.level_fits([800, 1000], R), '800 against 1000 fights (0.8)')
ok(not PVP.level_fits([300, 1000], R), '300 against 1000 never does')
ok(PVP.level_fits([60, 75], R), 'within the slack of 20')
ok(not PVP.level_fits([40, 45], R), 'under the arena minLevel')
ok(not PVP.level_fits([100], R), 'one level is no match')
ok(PVP.zone_fits(200, 150, R) and not PVP.zone_fits(400, 200, R), 'the Marches count a defeat at 0.6 of the level only')
ok(not PVP.zone_fits(140, 150, R), 'under the Marches minLevel')

# ---------------------------------------------------------------- the target filter (O652)
T3 = {'Tester Aaa', 'Tester Bbb', 'Tester Ccc'}
eq(PVP.may_attack('Tester Aaa', 'Tester Bbb', T3, 'arena', 'arena'), (True, 'arena'), 'two testers in one arena')
eq(PVP.may_attack('Tester Aaa', 'Rodrigo', T3, 'arena', 'arena')[0], False, 'a player is never a target')
eq(PVP.may_attack('Tester Aaa', 'Rodrigo', T3, 'arena', 'arena')[1], 'not a tester', 'why: not a tester')
eq(PVP.may_attack('Tester Aaa', 'Tester Bbb', T3, None, None), (False, 'outside a PvP place'), 'outside a PvP place: never')
eq(PVP.may_attack('Tester Aaa', 'Tester Bbb', T3, 'town', 'town'), (False, 'outside a PvP place'), 'a place that is not a PvP place')
eq(PVP.may_attack('Tester Aaa', 'Tester Bbb', T3, 'arena', 'pvp zone'), (False, 'the foe stands in another place'), 'another place')
eq(PVP.may_attack('Tester Aaa', 'Tester Bbb', T3, 'arena', 'arena', closed=False), (False, 'closed test mode is off'), 'switch off')
eq(PVP.may_attack('Tester Aaa', 'Tester Aaa', T3, 'arena', 'arena')[0], False, 'not itself')
eq(PVP.may_attack('Rodrigo', 'Tester Aaa', T3, 'arena', 'arena')[0], False, 'only a tester of the run aims')
for place in PVP.PLACES:
    ok(PVP.may_attack('Tester Aaa', 'Tester Bbb', T3, place, place)[0], 'a PvP place of blessings.lua: ' + place)

# ---------------------------------------------------------------- the target choice
rng = random.Random(1)
places = {'Tester Aaa': 'arena', 'Tester Bbb': 'arena', 'Tester Ccc': 'arena', 'Rodrigo': 'arena'}
classes = {'Tester Bbb': 'Warrior', 'Tester Ccc': 'Illusionist'}
foes = [{'name': 'Tester Bbb', 'hp': 40}, {'name': 'Tester Ccc', 'hp': 90}, {'name': 'Rodrigo', 'hp': 5}]
got = PVP.choose_target('Tester Aaa', foes, T3, places, classes, 100.0, rng)
eq(got[0], 'Tester Ccc', 'the healer first (the player is filtered out though lowest)')
ok('healer' in got[1], 'why: the healer')
got = PVP.choose_target('Tester Aaa', foes, T3, places, {}, 100.0, rng)
eq(got[0], 'Tester Bbb', 'no healer: the lowest health of the testers')
eq(PVP.choose_target('Tester Aaa', foes, T3, places, classes, 100.0, rng, current='Tester Bbb')[0], 'Tester Bbb', 'stays on its target')
eq(PVP.choose_target('Tester Aaa', [{'name': 'Rodrigo', 'hp': 5}], T3, places, {}, 100.0, rng)[0], None, 'only a player: no target')
eq(PVP.choose_target('Tester Aaa', foes, T3, {'Tester Aaa': None}, {}, 100.0, rng)[0], None, 'outside a place: no target')
low = [{'name': 'Tester Bbb', 'hp': 10}]
eng = {'Tester Bbb': {'Tester Ccc'}}
picks = [PVP.choose_target('Tester Aaa', low, T3, places, {}, 100.0, random.Random(i), eng)[0] for i in range(200)]
share = picks.count('Tester Bbb') / 200.0
ok(0.15 < share < 0.45, 'a low foe another tester hits: opened on from behind only now and then (%.2f)' % share)
eq(PVP.choose_target('Tester Aaa', low, T3, places, {}, 100.0, rng, {'Tester Bbb': {'Tester Aaa'}})[0], 'Tester Bbb',
   'its own fight goes on to the end')
eq(PVP.choose_target('Tester Aaa', foes[:1], T3, places, {}, 100.0, rng, seen_at={'Tester Bbb': 98.0})[0], None,
   'a foe that just came in is left alone (no spawn camping)')
eq(PVP.choose_target('Tester Aaa', foes[:1], T3, places, {}, 106.0, rng, seen_at={'Tester Bbb': 98.0})[0], 'Tester Bbb', '... after the grace')

ok(PVP.burst_due(30) and not PVP.burst_due(60) and not PVP.burst_due(None) and not PVP.burst_due(0), 'the burst on a low target')
ok(PVP.retreat_due(20, False, False) and not PVP.retreat_due(20, True, False) and not PVP.retreat_due(50, False, False), 'the retreat')
eq(PVP.retreat_step((10, 10, 7), (12, 9, 7)), (-1, 1), 'a step away from the foe')
eq(PVP.retreat_step((10, 10, 7), (10, 10, 7)), (1, 0), 'on the same tile: a step aside')
eq(PVP.retreat_step((10, 10, 7), (10, 10, 6)), None, 'another floor')
eq(PVP.pvp_heal_at((70, 50), 0.70), (85, 65), 'heals earlier by the share the PvP rule takes')
eq(PVP.pvp_heal_at((70, 50), 1.0), (70, 50), 'no PvP reduction: the same thresholds')
eq(PVP.pvp_heal_at((85, 70), 0.1), (90, 75), 'capped')

# ---------------------------------------------------------------- appetite and needs
hunter = {'main': 'hunter', 'mix': {'hunter': 0.4, 'explorer': 0.2, 'trader': 0.2, 'social': 0.2}}
trader = {'main': 'trader', 'mix': {'hunter': 0.1, 'explorer': 0.2, 'trader': 0.5, 'social': 0.2}}
ok(PVP.appetite(hunter, 0) > 0.8, 'a hunter likes a fight')
apps = [PVP.appetite(trader, i) for i in range(400)]
share = len([a for a in apps if a > 0.3]) / 400.0
ok(0.15 < share < 0.35, 'a share of the other personas likes it too (%.2f)' % share)
eq(apps, [PVP.appetite(trader, i) for i in range(400)], 'seeded by index: the same every run')
eq(PVP.needs({'enabled': False, 'allowed': {'arena'}}, hunter), {}, 'off: no PvP need')
eq(PVP.needs({'enabled': True, 'match': 'arena'}, hunter)['pvp'][0], 99.0, 'in a match: plays it')
eq(PVP.needs({'enabled': True, 'invite_from': 'Tester Bbb', 'allowed': {'zone'}}, trader)['pvp'][0], 88.0, 'a duel invitation waits')
eq(PVP.needs({'enabled': True, 'allowed': {'arena'}, 'health': 50}, hunter), {}, 'low health: no fight')
eq(PVP.needs({'enabled': True, 'allowed': {'arena'}, 'resting': True}, hunter), {}, 'resting: no fight')
eq(PVP.needs({'enabled': True, 'allowed': set()}, hunter), {}, 'caps or level: nothing allowed')
base = PVP.needs({'enabled': True, 'allowed': {'arena'}}, hunter)['pvp'][0]
q = PVP.needs({'enabled': True, 'allowed': {'arena'}, 'queue_near': 1}, hunter)['pvp']
ok(q[0] > base and 'arena queue' in q[1], 'a tester of its level waits in the arena queue: higher')
ok(PVP.needs({'enabled': True, 'allowed': {'bg'}, 'bg_call': True}, hunter)['pvp'][0] > base + 25, 'a battleground call: higher')
ok(base > PVP.needs({'enabled': True, 'allowed': {'arena'}}, trader, 3)['pvp'][0] or PVP.appetite(trader, 3) > 0.3,
   'a hunter wants it more than most traders')

# ---------------------------------------------------------------- the board
B = PVP.Board(R)
eq(B.allowed('A', 40, 0.0), set(), 'level 40: no PvP place')
eq(B.allowed('A', 120, 0.0), {'arena', 'bg'}, 'level 120: the arena and the battleground')
eq(B.allowed('A', 200, 0.0), {'arena', 'bg', 'zone'}, 'level 200: the Marches too')
B.start('A', 'arena', '1v1', 0.0)
ok(B.busy('A'), 'in a match: busy')
B.done('A')
eq(B.allowed('A', 200, 30.0), set(), 'the cooldown after a match')
t = 0.0
for i in range(PVP.CAP['arena'] - 1):
    t += PVP.COOLDOWN + 1
    B.start('A', 'arena', '1v1', t)
    B.done('A')
ok('arena' not in B.allowed('A', 200, t + PVP.COOLDOWN + 1) and 'zone' in B.allowed('A', 200, t + PVP.COOLDOWN + 1),
   'the arena cap per hour, the other kinds still open')
ok('arena' in B.allowed('A', 200, t + 3600 + 1), 'an hour later the cap is free again')
B2 = PVP.Board(R)
B2.enqueue('A', 500, '1v1', 0.0)
B2.enqueue('B', 450, '1v1', 10.0)
B2.enqueue('C', 100, '1v1', 0.0)
eq(B2.queue_near('X', 480), 2, 'two of a fitting level wait')
eq(B2.never_matched(50.0), [], 'not long enough together')
eq(B2.never_matched(80.0), [('A', 'B', 70)], 'two fitting testers queued together over a minute: once')
eq(B2.never_matched(200.0), [], 'a pair is named once')
B3 = PVP.Board(R)
B3.enqueue('A', 500, '1v1', 0.0)
B3.enqueue('B', 500, '1v1', 0.0)
B3.matched('B', 'A')
eq(B3.never_matched(100.0), [], 'they met: no finding')
B2.invite('A', 'B', 0.0)
eq(B2.invite_for('B', 10.0), 'A', 'the invitation reaches B')
eq(B2.invite_for('B', 61.0), None, 'too old')
B2.expire(61.0)
eq((B2.invites, B2.stats['open']['unanswered']), ({}, 1), 'an unanswered invitation expires')
B2.invite('A', 'B', 100.0)
ok(B2.answer('A', 'B') and not B2.answer('A', 'B'), 'answered once')
eq(B2.call_bg(['x'] * 9, 0.0), None, 'nine testers: no battleground call')
ok(B2.call_bg(['x'] * 10, 0.0) is not None and B2.stats['bg']['calls'] == 1, 'ten: a call')
B2.expire(PVP.BG_CALL + 1)
eq(B2.bg_call, None, 'the call ends')
rows = [{'name': 'B', 'level': 210, 'free': True}, {'name': 'C', 'level': 400, 'free': True}, {'name': 'D', 'level': 205, 'free': False}]
eq(PVP.pick_duel({'name': 'A', 'level': 200}, rows, random.Random(0), R), 'B', 'a duel only where the level counts both ways')
eq(PVP.pick_duel({'name': 'A', 'level': 100}, rows, random.Random(0), R), None, 'under the Marches level: none')
eq((PVP.pick_team_mode(2, R), PVP.pick_team_mode(3, R), PVP.pick_team_mode(4, R), PVP.pick_team_mode(1, R)), ('2v2', '3v3', None, None),
   'the team modes by party size')

# ---------------------------------------------------------------- finding rules
eq(PVP.skull_finding(4, 'arena', None), 'a red skull in the arena (no frag there by its rules)', 'a red skull in the arena')
eq(PVP.skull_finding(3, 'arena', None), None, 'a white skull during the fight is the engine\'s battle lock')
eq(PVP.skull_finding(3, None, 5.0), None, 'just after the match: the server clears it a moment later')
ok(PVP.skull_finding(3, None, 30.0).startswith('a white skull kept 30 s'), 'kept after the match')
eq(PVP.skull_finding(0, None, 30.0), None, 'no skull')
eq(PVP.rating_findings('1v1', 1000, {'rated': True, 'before': 1000, 'after': 1016, 'delta': 16}, 1016), [], 'a right rating')
eq(PVP.rating_findings('1v1', 1000, {'rated': True, 'before': 1000, 'after': 1016, 'delta': 16}, 1032),
   ['the rating was updated twice (1032, the result said 1016)'], 'updated twice')
eq(PVP.rating_findings('1v1', 1000, {'rated': True, 'before': 1000, 'after': 1016, 'delta': 16}, 1000),
   ['the rating was not updated (1000, the result said 1016)'], 'not updated')
eq(PVP.rating_findings('1v1', 1000, {'rated': True, 'before': 1000, 'after': 1016, 'delta': 10}, 1016),
   ['the result says 1000 -> 1016 but a change of 10'], 'the change does not add up')
eq(PVP.rating_findings('1v1', 990, {'rated': True, 'before': 1000, 'after': 1016, 'delta': 16}, 1016),
   ['the window showed 990 before the match, the result starts from 1000'], 'another start')
eq(PVP.rating_findings('1v1', 1000, None, 1000), ['no result message after the match'], 'no result')
eq(PVP.rating_findings('1v1', 1000, {'rated': False}, 1000), [], 'a stopped match is not rated')
eq(PVP.results_findings([{'name': 'A', 'side': 0, 'result': 'win'}, {'name': 'B', 'side': 1, 'result': 'loss'}]), [], 'a win and a loss')
eq(PVP.results_findings([{'name': 'A', 'side': 0, 'result': 'draw'}, {'name': 'B', 'side': 1, 'result': 'draw'}]), [], 'two draws')
eq(len(PVP.results_findings([{'name': 'A', 'side': 0, 'result': 'win'}, {'name': 'B', 'side': 1, 'result': 'win'}])), 1, 'two wins')
ok(PVP.match_overdue('arena', 0.0, 400.0, R) and not PVP.match_overdue('arena', 0.0, 300.0, R), 'the arena\'s own clock')
ok(PVP.match_overdue('bg', 0.0, 1000.0, R) and not PVP.match_overdue('zone', 0.0, 9999.0, R), 'the battleground; the Marches have none')
ok(PVP.bg_stuck(10, R) and not PVP.bg_stuck(9, R), 'a battleground queue of ten testers that never matched')
# O997 (live run 49016013793): 5 testers of level 500 and 5 of level 1000 queued; a match forms per level bracket, so no match is no bug
eq([k for k, _, _ in R['bg']['brackets']], ['b1', 'b2', 'b3', 'b4'], 'O997: the brackets read from battleground_config.lua')
eq((PVP.bg_bracket(500, R), PVP.bg_bracket(1000, R), PVP.bg_bracket(899, R), PVP.bg_bracket(50, R)), ('b2', 'b4', 'b3', None), 'O997: the bracket of a level')
eq(PVP.bg_stuck([500] * 5 + [1000] * 5, R, 500), None, 'O997: five a bracket are no stuck queue')
eq(PVP.bg_stuck([500] * 5 + [1000] * 5, R, 1000), None, 'O997: nor from the other bracket')
ok(PVP.bg_stuck([1000] * 10, R, 1000) and 'bracket b4' in PVP.bg_stuck([1000] * 10, R, 1000), 'O997: ten of one bracket that never matched')
eq(PVP.score_finding([100, 50], [120, 60], R), None, 'a score that grows')
ok(PVP.score_finding([100, 50], [90, 60], R).startswith('the score fell'), 'a score that falls')
ok(PVP.score_finding(None, [1300, 10], R).startswith('a score of 1300'), 'a score far over the win')
ok(PVP.burst_finding(95, R) and not PVP.burst_finding(80, R), 'a hit above the burst rule')
ok(PVP.ttk_finding(1.0, R) and not PVP.ttk_finding(3.0, R) and not PVP.ttk_finding(None, R), 'a kill faster than the model allows')
eq(PVP.probe_findings({'place': 'arena', 'arena': {'inMatch': True, 'others': 0}, 'seasonListed': 0}, 'arena'), [], 'a clean probe')
eq(len(PVP.probe_findings({'place': 'arena', 'arena': {'inMatch': True, 'others': 1}}, 'arena')), 1, 'a player in the testers\' match')
eq(len(PVP.probe_findings({'place': None, 'seasonListed': 2}, 'arena')), 1, 'a tester in the season ratings')
eq(PVP.probe_findings({'place': None, 'foe': {'name': 'Tester Bbb'}}, 'zone')[0][0], 'the server named a foe outside a PvP place',
   'a foe named outside a place')


# ---------------------------------------------------------------- the fight loop on a fake io
class FakeIO:
    def __init__(self, probes, health=100, heals=(True, True), refuse=()):
        self.probes, self.t, self.sent, self.steps = list(probes), 0.0, [], []
        self.health, self._heals, self.refuse = health, heals, set(refuse)

    def alive(self):
        return True

    def now(self):
        return self.t

    async def sleep(self, s):
        self.t += s

    async def helper(self, cmd, kind, wait=4.0):
        if cmd == 'pvp path':
            return {'path': [1, 1]}   # engine directions: 1 = east
        return self.probes.pop(0) if len(self.probes) > 1 else self.probes[0]

    async def step(self, dx, dy):
        self.steps.append((dx, dy))

    def attack(self, name):
        self.sent.append(name)
        return name not in self.refuse

    def burst(self):
        return True

    def heals(self):
        return self._heals

    def places(self):
        return {'Tester Bbb': 'arena', 'Tester Ccc': 'arena'}


def probe(foes, phase='fight', inside=True, guide='fight', pos=(10, 10, 7)):
    return {'place': 'arena' if inside else None, 'pos': {'x': pos[0], 'y': pos[1], 'z': pos[2]}, 'seasonListed': 0,
            'arena': {'inMatch': inside, 'phase': phase, 'mode': '1v1', 'others': 0,
                      'foes': [{'name': n, 'hp': hp, 'x': 12, 'y': 10, 'z': 7} for n, hp in foes]},
            'guide': {'mode': guide, 'goal': {'x': 12, 'y': 10, 'z': 7}}}


io = FakeIO([probe([('Tester Bbb', 100)], phase='countdown', guide='walk'), probe([('Tester Bbb', 80)]), probe([('Tester Bbb', 30)]),
             probe([('Tester Bbb', 20)]), probe([]), probe([], inside=False)])
tr = PVP.new_trace('arena', 300)
asyncio.run(PVP.fight(io, 'Tester Aaa', 'arena', tr, 100, T3, {}, random.Random(0), R))
ok(tr['was_in'] and tr['ended'], 'the fight: inside, then the server put the bot out (the end)')
eq(io.sent, ['Tester Bbb'], 'one target packet for the foe (kept while it lives)')
eq([k['foe'] for k in tr['kills']], ['Tester Bbb'], 'the kill')
eq(tr['kills'][0]['secs'], 3.0, 'timed from the first hit seen to the foe gone')
ok(tr['bursts'] >= 1, 'the burst on the low target')
ok(io.steps[:2] == [(1, 0), (1, 0)], 'the walk the guide names, by the engine path')
eq(tr['findings'], [], 'no finding in a clean fight')
io = FakeIO([probe([('Tester Bbb', 100)]), probe([('Tester Bbb', 2)]), probe([], inside=False)])
tr = PVP.new_trace('arena', 300)
asyncio.run(PVP.fight(io, 'Tester Aaa', 'arena', tr, 100, T3, {}, random.Random(0), R))
kinds = [k for k, _ in tr['findings']]
ok('a PvP hit above the burst rule' in kinds, 'a 98 % drop in one second is a finding')
io = FakeIO([probe([('Rodrigo', 50)]), probe([('Rodrigo', 50)])])
tr = PVP.new_trace('arena', 300)
asyncio.run(PVP.fight(io, 'Tester Aaa', 'arena', tr, 5, T3, {}, random.Random(0), R))
eq((io.sent, tr['target']), ([], None), 'a player in the foes list: never a target')
io = FakeIO([probe([('Tester Bbb', 25)])], health=20, heals=(False, False))
tr = PVP.new_trace('arena', 300)
asyncio.run(PVP.fight(io, 'Tester Aaa', 'arena', tr, 3, T3, {}, random.Random(0), R))
ok(tr['retreats'] >= 1 and io.steps[0] == (-1, 0), 'low and the heals cooling: a step away from the foe')
io = FakeIO([probe([('Tester Bbb', 90)])], refuse={'Tester Bbb'})
tr = PVP.new_trace('arena', 300)
asyncio.run(PVP.fight(io, 'Tester Aaa', 'arena', tr, 3, T3, {}, random.Random(0), R))
ok(tr['refused'] >= 1 and tr['target'] is None, 'the testers side refused the target: none kept')

# ---------------------------------------------------------------- the model, the report, the clean-up, the words
MODEL = {500: {'rows': {'Warrior': {'kill0': 7.5, 'kill1': None}, 'Ranger': {'kill0': 9.0, 'kill1': 30.0}},
               'matrix': {'Warrior|Ranger': 'win', 'Ranger|Warrior': 'loss'}}}
eq(PVP.expected(MODEL, 'Warrior', 'Ranger', 450), 'win', 'the model\'s verdict at the nearest level')
eq(PVP.band(MODEL, 'Ranger', 600), (9.0, 30.0), 'the band of a class')
eq(PVP.expected(None, 'Warrior', 'Ranger', 450), None, 'no model')
st = PVP.new_pvp(R)
st['enabled'] = True
PVP.record_duel(st, 'arena', '1v1', {'name': 'A', 'cls': 'Warrior', 'level': 500}, {'name': 'B', 'cls': 'Ranger', 'level': 500}, 'a')
PVP.record_duel(st, 'zone', 'duel', {'name': 'A', 'cls': 'Ranger', 'level': 500}, {'name': 'B', 'cls': 'Warrior', 'level': 500}, 'a')
PVP.record_duel(st, 'zone', 'duel', {'name': 'A', 'cls': 'Monk', 'level': 500}, {'name': 'B', 'cls': 'Warrior', 'level': 500}, 'draw')
eq(PVP.compare(st, MODEL), (1, 1, 1), 'one agrees, one differs, one not in the model')
PVP.record_result(st, 'Warrior', 'win')
PVP.record_result(st, 'Ranger', 'loss')
st['kills'] = [{'cls': 'Ranger', 'victim': 'Warrior', 'level': 500, 'secs': 12.0}]
st['arena'].update(queued=3, matched=2, played=2, ended=2, modes={'1v1': 2})
st['ratings'] = {'Tester Aaa': {'1v1': 1016}}
PVP.count(st['findings'], 'x', 0)
st['findings'] = {}
import tester_explore as TE  # noqa: E402
TE.add_finding(st, 'a death in a PvP place where nobody dies', (1, 2, 7), 'died in the arena', 'Tester Aaa')
txt = '\n'.join(PVP.report_lines(st, MODEL))
for want in ('== PvP and arena (O811)', 'arena: queued 3, matched 2, played to the end 2', '1v1 2', 'Ranger 0/1/0', 'Warrior 1/0/0',
             '1 agree, 1 differ, 1 not in the model', 'time to kill: 1 kills, mean 12.0 s', '9.0 to 30.0 s', 'Tester Aaa 1v1 1016',
             '1x a death in a PvP place where nobody dies'):
    ok(want in txt, 'report: ' + want)
ok('pvp_model.py not read: x' in '\n'.join(PVP.report_lines(st, None, 'x')), 'the report without the model says why')
eq(PVP.report_lines(None), [], 'no table: no section')
ok('off: closed' in '\n'.join(PVP.report_lines(dict(PVP.new_pvp(R), off='closed test mode is off'))), 'off: the reason')

cl = PVP.clean_statements({'chaos_arena_matches', 'chaos_arena_match_players', 'chaos_arena_ratings', 'chaos_pvp_ratings', 'chaos_leaderboard',
                           'chaos_pvpzone_players'}, [7, 3])
ok(cl[0].startswith('DELETE FROM `chaos_arena_matches`'), 'the testers\' own matches first (they read the match players)')
ok(any('`chaos_arena_ratings` WHERE `player_id` IN (3,7)' in x for x in cl), 'the tester arena ratings')
ok(any('`chaos_pvp_ratings`' in x for x in cl) and any('`chaos_pvpzone_players`' in x for x in cl), 'season ratings and the Marches rows')
ok(any("`board` IN ('arena1v1'" in x for x in cl), 'a leaderboard row of a PvP board (none should exist)')
ok(not any('chaos_pvp_players' in x for x in cl), 'a table that is not there: no statement')
ok(all(x.startswith('DELETE FROM') and 'IN (3,7)' in x for x in cl), 'by exact ids only')
eq(PVP.clean_statements({'chaos_arena_ratings'}, []), [], 'no ids: nothing')

ok(PVP.duel_asked('x1?') and PVP.duel_asked('bora x1?') and PVP.duel_asked('duel?') and not PVP.duel_asked('x1') and not PVP.duel_asked('oi?'),
   'a duel asked in chat')
try:
    import check_names as CN
except ImportError:
    CN = None
allw = [x for k in PVP.LINES.values() for lang in k.values() for x in lang]
if CN is not None:
    eq([x for x in allw if CN.name_hit(x)], [], 'no line names another game or server (check_names.py)')
ok(all(len(x) <= 40 and x.encode('latin-1', 'replace').decode('latin-1') == x for x in allw), 'short lines in latin-1')
eq([PVP.line('gg', random.Random(5)) for _ in range(3)], [PVP.line('gg', random.Random(5)) for _ in range(3)], 'seeded lines')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402


class Args:
    host = '10.0.0.1'
    ops = {'arena': 236, 'pvpZone': 101, 'battleground': 200}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    server_dir = ''
    checks = False


class Conn:
    def __init__(self):
        self.out = []

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)


async def _no_sleep(*a, **k):
    return None
_real_sleep = asyncio.sleep
_real_switch = T.pvp_switch
_real_io = (T.PvpIO.request, T.PvpIO.sleep)
asyncio.sleep = _no_sleep
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res_off = T.Results(1)
    off = T.TesterBot(9, {'account': 'x', 'password': 'x', 'name': 'Tester Off', 'level': 300, 'class': 'Ranger'}, Args(), 1, res_off,
                      {'rotation': [], 'heal': None})
    ok(not off.pvp_hub().stats['enabled'] and 'not a walking run' not in off.pvp_hub().stats['off'], 'no server folder: off, with the reason')
    eq(PVP.needs(off.pvp_state(0.0), off.persona, 9), {}, 'off: no PvP need in the act loop')
    eq(asyncio.run(off.do_pvp({'stop': False})), None, 'off: do_pvp does nothing')
    a_closed = Args()
    a_closed.closed = True
    eq(T.pvp_switch(a_closed)[0], False, 'the closed checks keep their own PvP rules')

    T.pvp_switch = lambda args: (True, '')
    res = T.Results(3)
    clock = {'until': time.monotonic() + 600, 'stop': False}

    def mk(i, name, level, cls, pos):
        b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': cls}, Args(), 1, res,
                        {'rotation': [{'words': 'exori', 'group': 'attack', 'cooldown': 2000, 'groupcooldown': 2000, 'mana': 0, 'level': 1}],
                         'heal': None})
        b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000000 + i, True, pos
        b.chan_open, b.chan_asked, b.chan_failed = set(), {}, set()
        T.ONLINE[b.cid] = b
        b.cmds = []
        b.probes = []

        async def says(command, kind, wait=4.0):
            b.cmds.append(command)
            c = command.split(' #')[0]
            if c == 'pvp state':
                return b.probes.pop(0) if len(b.probes) > 1 else (b.probes[0] if b.probes else {'place': None})
            return {}
        b.helper_says = says

        async def town(clk, why):
            b.cmds.append('go_town')
            return True
        b.go_town = town
        return b

    A = mk(1, 'Tester Aaa', 500, 'Warrior', (1000, 1000, 7))
    Bb = mk(2, 'Tester Bbb', 480, 'Illusionist', (1003, 1000, 7))
    hub = A.pvp_hub()
    ok(hub is Bb.pvp_hub() and hub.stats['enabled'], 'one hub for the run, on with the closed switch')
    st = A.pvp_state(time.monotonic())
    eq(st['allowed'], {'arena', 'bg', 'zone'}, 'level 500: every PvP kind')
    hub.board.enqueue('Tester Bbb', 480, '1v1', time.monotonic())
    eq(A.pvp_state(time.monotonic())['queue_near'], 1, 'B waits in the queue at a fitting level')
    pick = PVP.needs(A.pvp_state(time.monotonic()), A.persona, A.index)
    ok('pvp' in pick and 'arena queue' in pick['pvp'][1], 'the act loop sees the queue')
    names = set()
    for _ in range(60):
        names.add(A.decide(time.monotonic())[0])
    ok('pvp' in names, 'the act loop picks PvP now and then')
    hub.board.queue.clear()
    T.PARTY_BUSY.update(['Tester Bbb'])
    ok(not Bb.pvp_free() and 'allowed' not in Bb.pvp_state(time.monotonic()), 'a bot a check holds: never in PvP')
    T.PARTY_BUSY.clear()

    # the target packet and its filter
    io = T.PvpIO(A, clock)
    now = time.monotonic()
    hub.places.update({'Tester Aaa': ('arena', now), 'Tester Bbb': ('arena', now)})
    ok(io.attack('Tester Bbb'), 'a tester in the same arena: the target packet')
    eq(A.conn.out[-1], b'\xa1' + struct.pack('<II', Bb.cid, Bb.cid), '0xA1 with the foe\'s creature id')
    n = len(A.conn.out)
    ok(not io.attack('Rodrigo') and len(A.conn.out) == n, 'a name that is not a tester bot: no packet')
    hub.places['Tester Bbb'] = (None, now)
    ok(not io.attack('Tester Bbb') and len(A.conn.out) == n, 'the foe out of the place: no packet')
    hub.places['Tester Aaa'] = ('arena', now - 60)
    hub.places['Tester Bbb'] = ('arena', now)
    ok(not io.attack('Tester Bbb'), 'an old look at its own place: no packet')
    eq(hub.stats['filtered'], 3, 'the refusals of the bots\' own filter are counted')

    # a skull and a death in a PvP place
    hub.places['Tester Aaa'] = ('arena', time.monotonic())
    A.read(b'\x90' + struct.pack('<I', A.cid) + b'\x04')
    ok('a skull or frag a PvP place should not give' in hub.stats['findings'], 'a red skull in the arena is a finding')
    A.on_death()
    ok('a death in a PvP place where nobody dies' in hub.stats['findings'], 'a death in the arena is a finding')
    A.died = False
    hub.stats['findings'].clear()
    hub.places.clear()

    # a duel in the Marches: A asks B, B accepts and plays it, A wins it in its own task
    async def fake_request(self, opname, action, data, expect, timeout):
        self.bot.cmds.append('%s %s' % (opname, action))
        if opname == 'arena' and action == 'open':
            r = self.bot.ratings.pop(0) if len(self.bot.ratings) > 1 else self.bot.ratings[0]
            return {'action': 'state', 'data': {'ratings': {'1v1': {'rating': r}}}}
        return {'action': 'state', 'data': {}}

    async def fake_sleep(self, s):
        return None
    T.PvpIO.request, T.PvpIO.sleep = fake_request, fake_sleep
    for b in (A, Bb):
        b.ratings = [1000]
    hub.board.invite('Tester Aaa', 'Tester Bbb', time.monotonic())
    eq(Bb.pvp_state(time.monotonic())['invite_from'], 'Tester Aaa', 'B sees the invitation')
    Bb.rng().seed(1)
    zone = {'place': 'pvp zone', 'zone': {'inside': True, 'foes': []}, 'pos': {'x': 5, 'y': 5, 'z': 7}}
    Bb.probes = [zone, zone, {'place': None, 'zone': {'inside': False}}]
    Bb._rng = random.Random(3)   # 0.24 < 0.4: it accepts
    asyncio.run(Bb.do_pvp(clock))
    eq(hub.stats['open']['accepted'], 1, 'B accepted the duel')
    ok('pvpZone enter' in Bb.cmds and 'go_town' in Bb.cmds, 'B walked to the temple and took the Marches window')
    ok(not Bb.stay and not Bb.in_raid and Bb.want_back, 'after the match: back to its own life')
    eq(hub.board.matches.get('Tester Aaa', {}).get('foe'), 'Tester Bbb', 'A is in the duel now')
    eq(PVP.needs(A.pvp_state(time.monotonic()), A.persona)['pvp'][0], 99.0, 'A plays it next')
    A.probes = [zone, dict(zone, zone={'inside': True, 'foes': [{'name': 'Tester Bbb', 'hp': 70, 'x': 6, 'y': 5, 'z': 7}]}),
                dict(zone, zone={'inside': True, 'foes': [{'name': 'Tester Bbb', 'hp': 40, 'x': 6, 'y': 5, 'z': 7}]}),
                zone, {'place': None, 'zone': {'inside': False}}]
    hub.places['Tester Bbb'] = ('pvp zone', time.monotonic() + 600)
    asyncio.run(A.do_pvp(clock))
    eq((hub.stats['zone']['duels'], hub.stats['results'].get('Warrior'), hub.stats['results'].get('Illusionist')),
       (1, {'win': 1, 'loss': 0, 'draw': 0}, {'win': 0, 'loss': 1, 'draw': 0}), 'the duel won and counted for both classes')
    ok(any(p[:1] == b'\xa1' for p in A.conn.out), 'A aimed at B')
    eq(hub.stats['duels'][-1]['winner'], 'a', 'the duel kept for the model comparison')
    ok(not hub.board.busy('Tester Aaa') and not hub.board.busy('Tester Bbb'), 'the board forgot the match')

    # an arena match: the queue, the fight, the result, the rating read
    hub.stats['findings'].clear()   # the duel above took no time on this clock
    hub.board = PVP.Board(hub.rule, hub.stats)
    hub.places.clear()
    arena = {'place': 'arena', 'arena': {'inMatch': True, 'phase': 'fight', 'mode': '1v1', 'others': 0,
                                         'foes': [{'name': 'Tester Bbb', 'hp': 60, 'x': 2, 'y': 2, 'z': 7}]}, 'pos': {'x': 1, 'y': 1, 'z': 7}}
    A.probes = [{'place': None, 'arena': {'queued': True, 'inMatch': False}}, arena, arena, {'place': None, 'arena': {'inMatch': False}}]
    A.ratings = [1000, 1016]
    A.last_ext[(236, 'end')] = {'result': 'win', 'before': 1000, 'after': 1016, 'delta': 16, 'rated': True}
    hub.places['Tester Bbb'] = ('arena', time.monotonic() + 600)
    hub.board.start('Tester Aaa', 'arena', '1v1', time.monotonic())
    asyncio.run(A.do_pvp(clock))
    s_ar = hub.stats['arena']
    eq((s_ar['queued'], s_ar['matched'], s_ar['played'], s_ar['ended'], s_ar['modes']), (1, 1, 1, 1, {'1v1': 1}), 'the arena match counted')
    ok('arena queue' in A.cmds and A.cmds.count('arena open') == 2, 'queued from the window, the rating read before and after')
    eq(hub.stats['ratings']['Tester Aaa']['1v1'], 1016, 'the rating after the match')
    eq([k for k in hub.stats['findings']], [], 'a clean match: no finding')
    # B's result of the same match: a second win does not add up
    Bb.pvp_result('1v1', ['Tester Aaa'], 'win')
    A.pvp_result('1v1', ['Tester Bbb'], 'win')
    ok('arena results that do not add up' in hub.stats['findings'], 'two wins of one 1v1: a finding')
    # the rating updated twice
    hub.board.start('Tester Aaa', 'arena', '1v1', time.monotonic())
    A.probes = [arena, arena, {'place': None, 'arena': {'inMatch': False}}]
    A.ratings = [1016, 1048]
    A.last_ext[(236, 'end')] = {'result': 'win', 'before': 1016, 'after': 1032, 'delta': 16, 'rated': True}
    asyncio.run(A.do_pvp(clock))
    ok('an arena rating that is wrong' in hub.stats['findings'], 'a rating updated twice is a finding')
    # the battleground queue: ten testers waited, none got in
    hub.bg_waiting.update('Tester %02d' % i for i in range(9))
    A.probes = [{'place': None, 'battleground': {'queued': True}}]
    _wait = PVP.BG_QUEUE_WAIT
    PVP.BG_QUEUE_WAIT = 0.05
    try:
        eq(asyncio.run(A.pvp_bg(io, {})), None, 'no match: the bot leaves the battleground queue')
    finally:
        PVP.BG_QUEUE_WAIT = _wait
    ok('a battleground queue that never matched' in hub.stats['findings'] and 'Tester Aaa' not in hub.bg_waiting,
       'ten testers in the queue and no match: a finding')
    # the staff map
    v = T.BL.decision_view('pvp', 'fights in the arena', None, match='arena 1v1', target='Tester Bbb')
    ok(v['goal'] == 'PvP' and 'match: arena 1v1' in v['why'] and 'target: Tester Bbb' in v['why'], 'the staff map shows the match and the target')
    ok("PVP.report_lines(pv, model, why)" in open(os.path.join(HERE, 'testers.py'), encoding='utf-8').read(), 'the report has the O811 section')
    ok(callable(getattr(T, 'pvp_finish', None)), 'the run removes its PvP rows at its end')
finally:
    asyncio.sleep = _real_sleep
    T.pvp_switch = _real_switch
    T.PvpIO.request, T.PvpIO.sleep = _real_io
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

print('tester_pvp_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
