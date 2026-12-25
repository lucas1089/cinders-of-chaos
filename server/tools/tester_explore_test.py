#!/usr/bin/env python3
"""Tests of tester_explore.py (O803, server/README.md "Bots that walk and explore (O803)"): the personalities, the needs and the pick, the
pauses, the stand watch, the regions shared out by bot index, the finding rules, the choice of the next place, one exploration on a fake
map and the report sections.

Run: python3 -I server/tools/tester_explore_test.py (standard library only; no server)."""
import asyncio
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tester_core as TC  # noqa: E402
import tester_explore as TE  # noqa: E402
import tester_checks as TX  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- personality
p0, p1, p5 = TE.personality(0), TE.personality(1), TE.personality(5)
eq(p0, TE.personality(0), 'a seed gives the same personality')
eq([TE.personality(i)['main'] for i in range(8)], list(TE.PERSONAS) * 2, 'the main persona goes round by index: as many of each in a run')
ok(abs(sum(p0['mix'].values()) - 1.0) < 0.01, 'the mix adds up to 1')
ok(max(p0['mix'], key=p0['mix'].get) == p0['main'] and p0['mix'][p0['main']] > 0.4, 'the main persona is the largest share')
ok(p1['mix'] != p5['mix'], 'two bots of one persona do not share their mix')

# ---------------------------------------------------------------- needs and the pick
explorer = {'main': 'explorer', 'mix': {'explorer': 0.55, 'hunter': 0.15, 'trader': 0.15, 'social': 0.15}}
hunter = {'main': 'hunter', 'mix': {'explorer': 0.15, 'hunter': 0.55, 'trader': 0.15, 'social': 0.15}}
trader = {'main': 'trader', 'mix': {'explorer': 0.15, 'hunter': 0.15, 'trader': 0.55, 'social': 0.15}}
n = TE.needs({'health': 30, 'resting': True}, hunter)
top = max(n, key=lambda k: n[k][0])
eq(top, 'rest', 'a resting bot: the rest first (the O800 health rule)')
ok('30 %' in n['rest'][1] and 'protection zone' in n['rest'][1], 'the rest says the health and that it walks in the protection zone')
ok('hunt' not in n and 'explore' not in n and 'back' not in n, 'no hunt, no exploration and no walk back while resting')
n = TE.needs({'health': 90, 'back': True}, hunter)
eq(max(n, key=lambda k: n[k][0]), 'back', 'the rest is over: back to a hunt')
ok('rest is over' in n['back'][1], 'the reason of the walk back')
n = TE.needs({'health': 100, 'at_hunt': True, 'since': {'explore': 30}}, hunter)
eq(max(n, key=lambda k: n[k][0]), 'hunt', 'a hunter at its hunt that explored a moment ago hunts')
ok('back' not in n, 'no walk back while at the hunt')
n = TE.needs({'health': 100, 'at_hunt': True, 'unvisited': 5}, explorer)
eq(max(n, key=lambda k: n[k][0]), 'explore', 'an explorer that never explored, places near: explores')
ok('never' in n['explore'][1] and '5 unvisited' in n['explore'][1], 'the reason of the exploration')
ok(TE.needs({'at_hunt': True, 'hunt_failing': True}, hunter)['hunt'][0] < TE.needs({'at_hunt': True}, hunter)['hunt'][0],
   'a hunt that gives nothing scores lower')
n = TE.needs({'at_hunt': True, 'keep_due': True, 'bag': 0.9}, trader)
eq(max(n, key=lambda k: n[k][0]), 'keep', 'a full bag: keep it')
ok('90 %' in n['keep'][1], 'the bag share in the reason')
ok('party' not in TE.needs({}, explorer) and 'party' in TE.needs({'others': 3}, explorer), 'a party only with other testers online')
ok('opcodes' not in TE.needs({}, explorer) and 'opcodes' in TE.needs({'scenarios': True}, explorer), 'a client window only with the table')
ok(TE.needs({'idle': 12}, explorer)['wander'][0] > TE.needs({'idle': 0}, explorer)['wander'][0], 'standing makes a few steps likelier')
ok(TE.needs({'kills': 2}, hunter)['loot'][0] > 20, 'kills with loot: take it')
for k, (v, why) in TE.needs({'others': 2, 'scenarios': True, 'at_hunt': True}, explorer).items():
    ok(isinstance(v, float) or isinstance(v, int), 'score of %s is a number' % k)
    ok(why and isinstance(why, str), 'every score has a reason (%s)' % k)
ok(set(TE.needs({'others': 2, 'scenarios': True, 'at_hunt': True}, explorer)) <= set(TC.BEHAVIOURS),
   'every need is a behaviour of the scheduler (its report counters)')

rng = random.Random(3)
picks = {}
scores = {'a': (100, 'a'), 'b': (50, 'b'), 'c': (10, 'c'), 'd': (5, 'd')}
for _ in range(2000):
    k = TE.choose(scores, None, rng)[0]
    picks[k] = picks.get(k, 0) + 1
ok(picks['a'] > picks['b'] > picks['c'], 'the best score is picked most, some randomness')
ok('d' not in picks, 'only the three best are picked')
eq(TE.choose(scores, {'c'}, rng)[0], 'c', 'only ready behaviours')
eq(TE.choose({'a': (0, '')}, None, rng), None, 'nothing above 0: None')
eq(TE.choose(scores, set(), rng), None, 'nothing ready: None')

# ---------------------------------------------------------------- pauses
rng = random.Random(1)
ps = [TE.human_pause(rng) for _ in range(500)]
ok(min(ps) >= 0.3 and max(ps) <= 2.0, 'pauses of 0.3 to 2 s')
ok(sum(ps) / len(ps) < 1.0, 'mostly short pauses')
st = [TE.step_pause(rng) for _ in range(2000)]
ok(all(TE.STEP_PAUSE[0] <= s <= TE.STEP_PAUSE[1] + TE.LINGER[1] for s, _ in st), 'a step pause, a short stop now and then')
ok(0 < sum(1 for _, ling in st if ling) < 300, 'a stop to look round after a few steps in a hundred')

# ---------------------------------------------------------------- the stand watch
w = TE.IdleWatch(10)
w.moved(0.0, 'login')
w.moved(4.0, 'hunt')
eq(w.over, 0, 'a short stand is no stand')
w.moved(19.0, 'checks')
eq((w.over, w.longest, w.by), (1, 15.0, {'checks': 1}), 'a stand over 10 s counted by what the bot did')
ok(not w.due(20.0) and w.due(26.5), 'due after FIDGET_AT seconds')
w.reset(100.0)
w.moved(105.0, 'hunt')
eq(w.over, 1, 'a login or a death is no stand')
world = TE.new_world()
TE.merge_stand(world, w)
TE.merge_stand(world, w)
eq(world['stand'], {'over': 1, 'longest': 15.0, 'by': {'checks': 1}}, 'the stands go into the run once')

# ---------------------------------------------------------------- regions and coverage
eq(TE.region_key((130, 64, 7)), '2:1:7', 'region key as the helper (64 tiles)')
eq(TE.cell_key((33, 15, 7)), '2:0:7', 'cell key (16 tiles)')
keys = ['%d:0:7' % i for i in range(10)]
shares = [TE.assign_regions(keys, i, 3) for i in range(3)]
eq(sorted(sum(shares, [])), sorted(keys), 'three bots share every region out')
ok(all(len(s) >= 3 for s in shares) and not set(shares[0]) & set(shares[1]), 'no region twice')
eq(TE.assign_regions(keys[:2], 5, 100), [keys[1]], 'fewer regions than bots: round robin')
eq(TE.assign_regions([], 1, 3), [], 'no regions')
ok(TE.cover(world, {'x': 100, 'y': 100, 'z': 7}) and TE.cover(world, [101, 100, 7]), 'a position covers its cell')
eq(world['cells'], {'6:6:7': 2}, 'one cell, two looks')
ok(not TE.cover(world, None), 'no position: nothing')
ok(TE.set_regions(world, [{'key': '1:1:7', 'x': 100, 'y': 100, 'z': 7, 'n': 3}, {'key': 'bad'}]) and list(world['regions_all']) == ['1:1:7'],
   'the map regions of the helper, the bad rows left out')
ok(not TE.set_regions(world, [{'key': '2:2:7', 'x': 1, 'y': 1, 'z': 7}]), 'the regions are read once')

# ---------------------------------------------------------------- findings
eq(TE.text_finding('You see a %s.'), ('a format placeholder in a text', 'You see a %s.'), 'a %s placeholder')
eq(TE.text_finding('Welcome back, {name} of the guild.')[0], 'a template placeholder in a text', 'a {name} placeholder')
# O823: an NPC's keyword markup is no template (the run of 2026-11-30: 5112 false findings)
eq(TE.text_finding('Welcome, young Tester Aab! If you are heavily wounded or poisoned, I can {heal} you for free.'), None, 'O823: an NPC keyword {heal}')
eq(TE.text_finding("Ore, herbs, hides and fish, Tester Aac: I pay for all of it. Ask me to {sell}, about this week's {demand}, or {trade}."), None,
   'O823: several NPC keywords')
eq(TE.text_finding('I can bring you to {Thais} for a few coins.'), None, 'O823: a place name as a keyword')
eq(TE.text_finding('You found {item_name} in the chest.')[0], 'a template placeholder in a text', 'O823: an underscore name is a template')
eq(TE.text_finding('Well done, {playerName}, take this.')[0], 'a template placeholder in a text', 'O823: a camelCase name is a template')
eq(TE.text_finding('The chest holds {count} pieces of gold.')[0], 'a template placeholder in a text', 'O823: {count} is a template')
eq(TE.text_finding('Ask me to {sell} or pay {cost.gold} now.')[0], 'a template placeholder in a text', 'O823: a template next to a keyword')
eq(TE.text_finding('Your reward: nil gold coins.')[0], 'a Lua value in a text', 'nil in a sentence')
eq(TE.text_finding('You got table: 0x55d0c0 from the chest.')[0], 'a Lua value in a text', 'a Lua table printed')
eq(TE.text_finding('You gained 1500 experience points.'), None, 'a normal text')
eq(TE.text_finding('{"action":"x","data":{"a":1}}'), None, 'window JSON is not a text')
eq(TE.text_finding('[tester-helper] info {"name": nil}'), None, 'the helper own lines are left out')
eq(TE.text_finding('nil'), None, 'not a sentence')
eq(TE.text_finding('A vanilla ice cream for you, sir.'), None, 'a word with nil inside is no Lua value')
eq(TE.refused_finding({'creature': True, 'solid': True}), None, 'a creature in the way is expected')
eq(TE.refused_finding({'ground': False}), ('the engine path led over a tile with no ground', 'no ground'), 'no ground')
eq(TE.refused_finding({'ground': True, 'solid': True})[0], 'the engine path led into a tile that blocks', 'a wall on the path')
eq(TE.refused_finding({'ground': True, 'house': True})[0], 'the engine path led onto a house tile', 'a house tile')
eq(TE.refused_finding({'ground': True})[0], 'a step refused on a free tile', 'a free tile')
eq(TE.refused_finding({'err': 'too far'}), None, 'an unknown tile is no finding')
_orig = (10, 10, 7)
eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True}), None, 'step_obstacle accepts free tile')
eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True, 'creature': True, 'who': 'player', 'pz': True}), None,
   'a player in a protection zone is walked through (run 50917783128)')
eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True, 'creature': True, 'who': 'player'}), 'occupied', 'a player outside a pz blocks')
for _k in ('house', 'depot'):
    eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True, 'creature': True, 'who': 'player', 'pz': True, _k: True}), 'occupied',
       'a player on a %s tile in a pz blocks (src-patch 0101 tileAllows, review of #826)' % _k)
eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True, 'creature': True, 'who': 'npc', 'pz': True}), 'occupied', 'an NPC blocks')
eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True, 'creature': True, 'pz': True}), 'occupied', 'an old helper (no who) blocks')
eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True, 'change': 'down'}), 'floor change', 'step_obstacle refuses floor change')
eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True, 'dest': {'x': 50, 'y': 50, 'z': 7}}), 'teleport', 'step_obstacle refuses teleport')
eq(TE.step_obstacle(_orig, {'pos': [10, 10, 7], 'ground': True, 'change': 'down'}, allow_jump=True), None, 'step_obstacle allow_jump permits floor change')
gate = {'x': 10, 'y': 10, 'z': 7, 'dest': {'x': 500, 'y': 500, 'z': 7}}
eq(TE.gate_finding(gate, (9, 10, 7), (500, 501, 7)), None, 'the teleport led where it says')
eq(TE.gate_finding(gate, (9, 10, 7), (10, 10, 7))[0], 'a teleport did not move the bot', 'a teleport that keeps the bot')
eq(TE.gate_finding(gate, (9, 10, 7), (300, 300, 6))[0], 'a teleport put the bot somewhere else', 'a teleport to another place')
eq(TE.gate_finding(gate, (9, 10, 7), (500, 500, 7), ground=False)[0], 'a teleport landed on no ground', 'a landing on no ground')
st = {'x': 10, 'y': 10, 'z': 7, 'change': 'up'}
eq(TE.gate_finding(st, (9, 10, 7), (10, 9, 6)), None, 'stairs up to the floor above')
eq(TE.gate_finding(st, (9, 10, 7), (10, 10, 7))[0], 'stairs did not move the bot', 'stairs that keep the bot')
eq(TE.gate_finding(st, (9, 10, 7), (10, 10, 5))[0], 'stairs led to an unexpected floor', 'stairs two floors up')
eq(TE.gate_finding(dict(st, change='down'), (9, 10, 7), (10, 10, 8)), None, 'stairs down')
eq(TE.window_finding(77, '{"broken'), ('a window answer that is not JSON', 'opcode 77: {"broken'), 'a window answer that does not parse')
# O823: map bytes after a false 0x32 header (x 10034 = 0x32 0x27: "opcode 39") are no window answer
_bin = (b'{k\xffj.\x272\x27\x07\x00^k\xffj/\x272\x27\x07\x00').decode('latin-1')
eq(TE.window_finding(39, _bin), None, 'O823: binary bytes after a false header: no finding')
eq(TE.window_finding(39, '{"broken', {77, 250}), None, 'O823: an opcode the server does not use: no finding')
eq(TE.window_finding(77, '{"broken', {77, 250})[0], 'a window answer that is not JSON', 'O823: a known opcode that does not parse')
_pt = '{"nome":"Ma' + 'çã'.encode('utf-8').decode('latin-1')
eq(TE.window_finding(77, _pt)[0], 'a window answer that is not JSON', 'O823: pt-BR UTF-8 text is text')
w2 = TE.new_world()
for i in range(6):
    TE.add_finding(w2, 'k', (i, 0, 7), 'd%d' % i, 'Tester A')
TE.add_finding(w2, 'k', (0, 0, 7), 'again', 'Tester B')
f = w2['findings']['k']
eq((f['n'], f['first']['pos'], len(f['examples']), f['bots']), (7, [0, 0, 7], TE.EXAMPLES, ['Tester A', 'Tester B']),
   'a finding kind: the count, the first position, a few other places, the bots')

# ---------------------------------------------------------------- the next place
answer = {'pos': {'x': 100, 'y': 100, 'z': 7},
          'marks': [{'k': 'depot', 'n': 'Depot', 'x': 105, 'y': 100, 'z': 7}, {'k': 'hunt', 'n': 'Rats', 'x': 140, 'y': 100, 'z': 7, 'hot': True},
                    {'k': 'npc', 'n': 'Ana', 'x': 180, 'y': 100, 'z': 7}],
          'gates': [{'x': 102, 'y': 102, 'z': 7, 'dest': {'x': 900, 'y': 900, 'z': 7}}, {'x': 98, 'y': 98, 'z': 7, 'change': 'down'}],
          'npcs': [{'n': 'Bo the Smith', 'x': 101, 'y': 104, 'z': 7}, {'x': 1, 'y': 1, 'z': 7}]}
c = TE.candidates(answer)
eq(len(c), 5, 'marks, gates and NPCs; the hot hunt and the nameless NPC left out')
ok(any(t['kind'] == 'gate' and t['k'] == 'stairs down' for t in c), 'a stair is a place')
world = TE.new_world()
t = TE.pick_target(c, (100, 100, 7), world, set(), set(), random.Random(1))
ok(t is not None and TE.cheb((100, 100, 7), (t['x'], t['y'], t['z'])) <= 5, 'a near place first')
mine = {TE.place_key(x) for x in c if TE.cheb((100, 100, 7), (x['x'], x['y'], x['z'])) <= 5}
t = TE.pick_target(c, (100, 100, 7), world, mine, set(), random.Random(1))
eq(t['n'], 'Ana', 'the places it reached are done: the far one next')
eq(TE.pick_target(c, (100, 100, 7), world, {TE.place_key(x) for x in c}, set(), random.Random(1)), None, 'all done: None')
two = [{'kind': 'npc', 'k': 'npc', 'n': 'Bo', 'x': 104, 'y': 100, 'z': 7}, {'kind': 'npc', 'k': 'npc', 'n': 'Ana', 'x': 120, 'y': 100, 'z': 7}]
TE.note_place(world, two[0], True)
t = TE.pick_target(two, (100, 100, 7), world, set(), set(), random.Random(1))
eq(t['n'], 'Ana', 'a place another bot reached comes after one no bot reached a little further')
two = [{'kind': 'mark', 'k': 'depot', 'n': 'Depot', 'x': 105, 'y': 100, 'z': 7}, {'kind': 'mark', 'k': 'npc', 'n': 'Ana', 'x': 150, 'y': 100, 'z': 7}]
t = TE.pick_target(two, (100, 100, 7), TE.new_world(), set(), {'2:1:7'}, random.Random(1))
eq(t['n'], 'Ana', 'the bot\'s own region first')
ok('NPC Ana' == TE.label({'kind': 'npc', 'n': 'Ana', 'x': 1, 'y': 1, 'z': 7}), 'a label')


# ---------------------------------------------------------------- one exploration on a fake map
class FakeIO:
    """a bot on a line of tiles: `path toward` answers 10 steps east at a time; a wall at x = 115 refuses a step once; the teleport at
    (130, 100) leads to 900,900 (or nowhere when `broken`); the NPC says hi back unless `silent`"""

    def __init__(self, broken=False, silent=False, wall=True):
        self.pos = [100, 100, 7]
        self.t = 0.0
        self.broken, self.silent, self.wall = broken, silent, wall
        self.said = []
        self.turns = 0
        self.planned = None

    def now(self):
        return self.t

    def alive(self):
        return True

    async def sleep(self, s):
        self.t += s

    def plan(self, t, pos):
        self.planned = t

    async def helper(self, command, kind, wait):
        self.said.append(command)
        self.t += 0.5
        p = {'x': self.pos[0], 'y': self.pos[1], 'z': self.pos[2]}
        if command == 'explore regions':
            return {'regions': [{'key': '1:1:7', 'x': 100, 'y': 100, 'z': 7, 'n': 4}, {'key': '9:9:7', 'x': 600, 'y': 600, 'z': 7, 'n': 2}]}
        if command.startswith('explore'):
            return {'pos': p, 'ground': True, 'marks': [], 'npcs': [{'n': 'Ana', 'x': 140, 'y': 100, 'z': 7}],
                    'gates': [{'x': 130, 'y': 100, 'z': 7, 'dest': {'x': 900, 'y': 900, 'z': 7}}]}
        if command.startswith('path'):
            words = command.split()
            gx = 140 if words[1] == 'npc' else int(words[2])
            d = abs(gx - self.pos[0])
            return {'pos': p, 'dist': d, 'path': [1] * min(10, max(0, d - 1)) if d > 1 else [], 'here': d <= 1}
        if command.startswith('tile'):
            return {'x': 115, 'y': 100, 'z': 7, 'ground': True, 'solid': True, 'creature': False}
        return None

    async def walk(self, steps):
        for i, (dx, dy) in enumerate(steps):
            if self.wall and self.pos[0] + dx == 115:
                self.wall = False
                return i, i
            self.pos[0] += dx
            self.pos[1] += dy
        return len(steps), None

    async def step(self, dx, dy):
        self.pos[0] += dx
        self.pos[1] += dy
        if (self.pos[0], self.pos[1]) == (130, 100) and not self.broken:
            self.pos = [900, 900, 7]

    async def turn(self, d):
        self.turns += 1

    async def npc_hi(self, name, wait):
        return not self.silent


ex = TE.Explorer('Tester Exa', 0, 2, seed=5)
world = TE.new_world()
io_ = FakeIO()
outcome, t = asyncio.run(TE.explore_once(io_, ex, world))
eq((outcome, t['kind']), ('reached', 'gate'), 'the teleport is the first place (near, never reached)')
eq(io_.pos, [900, 900, 7], 'the bot stepped on it and was moved')
eq(world['findings'].get('a teleport did not move the bot'), None, 'a working teleport is no finding')
ok('the engine path led into a tile that blocks' in world['findings'], 'the wall the path led into is a finding with its tile')
eq(world['findings']['the engine path led into a tile that blocks']['first']['pos'], [115, 100, 7], 'the tile of the refused step')
ok(world['regions_all'] and len(ex.regions(world)) == 1, 'the map regions are read once and shared out')
ok(io_.planned is t, 'the staff map got the place')
ok(any(c.startswith('path toward 130 100 7') for c in io_.said), 'the walk goes in legs (`path toward`)')
eq(world['walks']['arrived'], 1, 'one place reached')
ok(TE.place_key(t) in ex.mine, 'the bot remembers the place')

io_ = FakeIO(broken=True, wall=False)
wb = TE.new_world()
outcome, t = asyncio.run(TE.explore_once(io_, TE.Explorer('Tester Exb', 1, 2, seed=5), wb))
world['findings'].update(wb['findings'])
ok(outcome == 'reached' and 'a teleport did not move the bot' in world['findings'], 'a teleport that keeps the bot is a finding')

io_ = FakeIO(silent=True, wall=False)
ex2 = TE.Explorer('Tester Exc', 2, 3, seed=5)
ex2.mine.add(TE.place_key({'kind': 'gate', 'k': 'teleport', 'x': 130, 'y': 100, 'z': 7}))
outcome, t = asyncio.run(TE.explore_once(io_, ex2, world))
eq((outcome, t['kind']), ('reached', 'npc'), 'then the NPC')
ok('an NPC did not answer hi' not in world['findings'], 'one silent greeting is not yet a finding')
ex3 = TE.Explorer('Tester Exd', 3, 4, seed=5)
ex3.mine = set(ex2.mine) - {TE.place_key(t)}
asyncio.run(TE.explore_once(FakeIO(silent=True, wall=False), ex3, world))
ok('an NPC did not answer hi' in world['findings'], 'two silent greetings of one NPC are')


class StuckIO(FakeIO):
    async def helper(self, command, kind, wait):
        r = await FakeIO.helper(self, command, kind, wait)
        if command.startswith('path'):
            r['dist'] = 30   # never nearer
            r['here'] = False
            r['path'] = [1, 1]
        return r

    async def walk(self, steps):
        return len(steps), None


w3 = TE.new_world()
outcome, t = asyncio.run(TE.explore_once(StuckIO(wall=False), TE.Explorer('Tester Exe', 0, 1, seed=5), w3))
eq(outcome, 'missed', 'a walk that gets no nearer misses')
ok('a stuck spot (no way nearer for two legs)' in w3['findings'], 'and is a stuck spot')
p = list(w3['places'].values())[0]
eq((p['reached'], p['why']), (0, 'stuck'), 'the place is in the coverage as not reached, with why')


class DetourIO(FakeIO):
    async def helper(self, command, kind, wait):
        return {'pos': list(self.pos), 'dist': 30, 'here': self.pos[0] >= 106, 'path': [1, 1]}


eq(asyncio.run(TE.walk_watch(DetourIO(wall=False), TE.Explorer('Tester Exf', 0, 1), TE.new_world(),
                             {'kind': 'spot', 'x': 106, 'y': 130, 'z': 7})), 'foot', 'three legs along a wall are not a stall')


class PingPongIO(DetourIO):
    async def helper(self, command, kind, wait):
        self.said.append(command)
        return {'pos': list(self.pos), 'dist': 130 - self.pos[0], 'path': [1]}

    async def walk(self, steps):
        self.pos = [201 - self.pos[0], 100, 7]
        return 1, None


_loop = PingPongIO(wall=False)
eq(asyncio.run(TE.walk_watch(_loop, TE.Explorer('Tester Loop', 0, 1), TE.new_world(),
                             {'kind': 'spot', 'x': 130, 'y': 100, 'z': 7})), 'stuck', 'replan a two-tile loop')
eq(len(_loop.said), 4, 'the repeated shorter leg is not fresh progress')


class FloorsIO(FakeIO):
    """O840 follow-up (helper v58): the place on floor 6, the bot on floor 7: `path toward` answers the walk to a ladder at 104,100 and its
    use (`via` how use); the use takes the bot up unless `broken`; on floor 6 the goal is 3 tiles east"""

    def __init__(self, broken=False):
        FakeIO.__init__(self, wall=False)
        self.broken = broken
        self.used = []

    async def helper(self, command, kind, wait):
        self.said.append(command)
        p = {'x': self.pos[0], 'y': self.pos[1], 'z': self.pos[2]}
        if command.startswith('path toward') and self.pos[2] == 7:
            return {'pos': p, 'floor': -1, 'path': [1] * (103 - self.pos[0]), 'name': 'toward',
                    'via': {'how': 'use', 'x': 104, 'y': 100, 'z': 7, 'clientId': 1948, 'stack': 1}}
        if command.startswith('path toward'):
            d = abs(110 - self.pos[0])
            return {'pos': p, 'dist': d, 'path': [1] * max(0, d - 1), 'here': d <= 1}
        return await FakeIO.helper(self, command, kind, wait)

    async def use_at(self, pos, client_id, stack=0):
        self.used.append((pos['x'], pos['y'], pos['z'], client_id, stack))
        if not self.broken:
            self.pos = [pos['x'], pos['y'], 6]


class InterruptedFloor(FloorsIO):
    async def walk(self, steps):
        if not self.used and self.pos[2] == 7:
            return 0, None
        return await super().walk(steps)


_interrupted = InterruptedFloor()
asyncio.run(TE.walk_watch(_interrupted, TE.Explorer('Tester Exg', 0, 1), TE.new_world(),
                          {'kind': 'mark', 'k': 'hunt', 'n': 'Upper Hunt', 'x': 110, 'y': 100, 'z': 6}))
eq(_interrupted.used, [], 'an interrupted approach never uses a distant ladder')


eq(len(_interrupted.said), 3, 'repeated interrupted approaches replan without exhausting the floor budget')


_fio = FloorsIO()
_w = TE.new_world()
_goal = {'kind': 'mark', 'k': 'hunt', 'n': 'Upper Hunt', 'x': 110, 'y': 100, 'z': 6}
eq(asyncio.run(TE.walk_watch(_fio, TE.Explorer('Tester Exg', 0, 1), _w, _goal)), 'foot', 'O840: a hunt mark on another floor is walked to')
eq(_fio.used, [(104, 100, 7, 1948, 1)], 'O840: the ladder on the way is used by its client id and stack')
eq(_fio.pos[2], 6, 'O840: the bot is on the goal\'s floor')
_fio = FloorsIO(broken=True)
_w = TE.new_world()
eq(asyncio.run(TE.walk_watch(_fio, TE.Explorer('Tester Exh', 0, 1), _w, _goal)), 'stuck', 'O840: a ladder that does not take the bot up')
ok('a floor change on the way did not move the bot' in _w['findings'], 'O840: is a finding')
eq(_w['findings']['a floor change on the way did not move the bot']['first']['pos'], [104, 100, 7], 'O840: with the ladder\'s tile')
eq(TX.floor_action({'how': 'step', 'x': 1, 'y': 2, 'z': 7, 'last': 4}), ('step', [(-1, 1)]), 'a stair south-west: one diagonal even beside a wall')
eq(TX.floor_action({'how': 'rope', 'x': 1, 'y': 2, 'z': 7, 'tool': 3003, 'clientId': 386}),
   ('rope', 3003, {'x': 1, 'y': 2, 'z': 7}, 386, 0), 'O840: the rope on a rope spot')
eq(TX.floor_action({'how': 'use', 'x': 1, 'y': 2, 'z': 7}), None, 'O840: a use without the client id: nothing to do')
eq(TX.path_via({'via': {'x': 1, 'y': 2, 'z': 7}}), None, 'O840: a leg\'s end tile is no floor change')
eq(TX.path_left({'flat': 30, 'floor': -1}), 30, 'O840: on another floor the distance left is the flat one')
eq(TX.path_left({'dist': 4, 'flat': 30}), 4, 'O840: dist first')


class NothingIO(FakeIO):
    async def helper(self, command, kind, wait):
        if command == 'explore':
            return {'pos': {'x': 1, 'y': 1, 'z': 7}, 'marks': [], 'gates': [], 'npcs': [], 'ground': False}
        return await FakeIO.helper(self, command, kind, wait)


w4 = TE.new_world()
eq(asyncio.run(TE.explore_once(NothingIO(), TE.Explorer('Tester Exf', 0, 1), w4))[0], 'nothing new', 'nothing near: nothing new')
ok('the bot stands on no ground' in w4['findings'], 'standing on no ground is a finding')


class DeadIO(FakeIO):
    async def helper(self, command, kind, wait):
        return None


eq(asyncio.run(TE.explore_once(DeadIO(), TE.Explorer('Tester Exg', 0, 1), TE.new_world()))[0], 'no answer', 'no helper: no answer')

# ---------------------------------------------------------------- the report
TE.note_fallback(world, 'hunt: the walk by the hall did not arrive in 240 s')
TE.note_place(world, {'kind': 'mark', 'k': 'quest', 'n': 'Old Well', 'x': 300, 'y': 300, 'z': 8}, False, 'no path')
world['picks'] = {'hunt': 10, 'explore': 4}
world['personas'] = {'explorer': 1, 'hunter': 2}
world['stand'] = {'over': 2, 'longest': 31.0, 'by': {'checks': 2}}
world['cells'] = {'6:6:7': 3}
world['regions'] = {'1:1:7': 3}
lines = TE.report_lines(world)
text = '\n'.join(lines)
ok(lines[0] == '== Bots that walk and explore (O803)', 'the first section')
ok('decisions (utility picks): hunt 10, explore 4' in text and 'personalities: explorer 1, hunter 2' in text, 'the decisions and personalities')
ok('helper teleports in place of walking: 1 (hunt: the walk by the hall did not arrive in 240 s 1)' in text, 'the fallbacks with their reasons')
ok('standing still over 10 s: 2 times, longest 31 s; while checks 2' in text, 'the stands')
ok('== Map coverage' in text and 'regions of 64x64 tiles with places: 1 of 2 visited (50 %)' in text, 'the coverage of the regions')
ok('regions never reached (most places first): 9:9:7 (600,600,7, 2 places)' in text, 'the regions never reached')
ok('never reached: quest Old Well (300,300,8), 1 tries: no path' in text, 'the places never reached, with why')
ok('== Exploration findings' in text and 'a teleport did not move the bot; first: Tester Exb at 130,100,7' in text,
   'the findings by kind with the first position')
eq(TE.report_lines({}), [], 'no exploration: no sections')

print('tester_explore_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f_ in FAILS:
    print('FAIL ' + f_)
sys.exit(1 if FAILS else 0)
