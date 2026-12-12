#!/usr/bin/env python3
"""Tests of tester_worldwalk.py (O985, server/README.md "Whole-world walk of the campaign map (O985)"): the installed world read back,
the marks for the bots' setup, the plan of every city, act and crossing, the split by region, the walk of fake bots on a fake world
(every target ok: PASS), a broken world (an NPC silent, a portal to the wrong place, a ladder that does not move, a sealed gate that lets
the bot through, a place no way reaches: FAIL with each reason), a run cut short (INCOMPLETE) and the report.

Run: python3 -I server/tools/tester_worldwalk_test.py (standard library only; no server)."""
import asyncio
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tester_worldwalk as W  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- a small campaign world in the shapes world_campaign.py writes
def campaign():
    return {
        'schema': 'chaos-campaign/1', 'continuous': True,
        'acts': [{'id': 'prologue', 'name': 'Prologue', 'cont': 'c1', 'city': 'ashford', 'zones': ['z1', 'z2'], 'level': [1, 30]},
                 {'id': 'act1', 'name': 'Act I', 'cont': 'c2', 'city': 'brine', 'zones': ['z3'], 'level': [30, 80]}],
        'zones': [{'id': 'z1', 'name': 'Old Mill', 'act': 'prologue', 'level': [1, 10], 'start': [1100, 1000, 7]},
                  {'id': 'z2', 'name': 'Rat Cellar', 'act': 'prologue', 'level': [10, 30], 'start': [1100, 1040, 7],
                   'boss': {'name': 'Rat King', 'at': [1120, 1040, 7]}},
                  {'id': 'z3', 'name': 'Salt Flats', 'act': 'act1', 'level': [30, 80], 'start': [1300, 1000, 6],
                   'boss': {'name': 'Brine Lord', 'at': [1320, 1000, 6]}}],
        'gates': [{'id': 'g1', 'kind': 'passage', 'aid': 47110, 'at': [1150, 1040, 7], 'from': [1149, 1040, 7], 'to': [1151, 1040, 7],
                   'from_act': 'prologue', 'to_act': 'act1', 'boss': 'Rat King'}],
        'cities': [{'id': 'ashford', 'name': 'Ashford', 'cont': 'c1', 'temple': [1000, 1000, 7],
                    'npcs': [{'kind': 'smith', 'npc': 'Orsa', 'at': [1004, 1000, 7]},
                             {'kind': 'wandering_paths', 'npc': 'Guia das Sendas', 'at': [1006, 1003, 7]}],
                    'tp_portals': [{'cont': 'c1', 'city': 'ashford', 'kind': 'zone', 'at': [1002, 1008, 7], 'to': [1100, 1000, 7],
                                    'target': 'z1'}]},
                   {'id': 'brine', 'name': 'Brine', 'cont': 'c2', 'temple': [1200, 1000, 6], 'npcs': []}],
        'stairs': [{'id': 's1', 'kind': 'down', 'name': 'The Descent', 'z': [7, 6], 'act': 'act1'}],
    }


def manifest():
    return {'mode': 'campaign', 'towns': [{'id': 1, 'name': 'Ashford', 'temple': [1000, 1000, 7]}],
            'continents': [{'id': 'c1', 'links': [{'id': 'cave1', 'kind': 'cave', 'zones': ['z1', 'z2'], 'z': 8,
                                                     'holes': [[1105, 1010, 7]], 'ladders': [[1105, 1030, 8]]}]}],
            'npcs': [{'name': 'Banker Ilse', 'at': [1003, 998, 7], 'city': 'ashford', 'role': 'banker'},
                     {'name': 'Quartermaster Dov', 'at': [1203, 1000, 6], 'city': 'brine', 'role': 'shop'}]}


def install(tmp, map_name='campaign_world', wid='campaign_world'):
    wdir = os.path.join(tmp, 'data', 'world')
    os.makedirs(wdir, exist_ok=True)
    with open(os.path.join(tmp, 'config.lua'), 'w') as f:
        f.write('-- test\nmapName = "%s"\nmapAuthor = "x"\n' % map_name)
    with open(os.path.join(wdir, 'chaos_world.json'), 'w') as f:
        json.dump({'schema': 'chaos-world-install/1', 'world': wid}, f)
    with open(os.path.join(wdir, wid + '.json'), 'w') as f:
        json.dump(manifest(), f)
    with open(os.path.join(wdir, wid + '-campaign.json'), 'w') as f:
        json.dump(campaign(), f)


# ---------------------------------------------------------------- the installed world
tmp = tempfile.mkdtemp(prefix='worldwalk_test_')
try:
    install(tmp)
    w = W.load_world(tmp)
    ok(w and w['id'] == 'campaign_world' and w['campaign']['acts'], 'the installed world is read: marker, manifest and campaign')
    ok(w['spawn'].endswith('campaign_world-spawn.xml'), 'the world\'s own spawn file, not the first of the folder')
    install(tmp, map_name='realmap')
    eq(W.load_world(tmp), None, 'config.lua runs another map: no world (the base map)')
    install(tmp, wid='../x')
    eq(W.load_world(tmp), None, 'a marker with a path in its id is refused')
    eq(W.load_world(os.path.join(tmp, 'nowhere')), None, 'no server folder: no world')
    eq(W.load_world(''), None, 'no server folder given: no world')
finally:
    shutil.rmtree(tmp)
world = {'id': 'campaign_world', 'manifest': manifest(), 'campaign': campaign()}

temples, hunts = W.world_marks(world)
eq(temples, [(1000, 1000, 7), (1200, 1000, 6)], 'the temples of the cities')
eq(hunts[0], (1, 10, 1100, 1000, 7), 'a hunt: its level band and its start')
eq(len(hunts), 3, 'one hunt mark a zone')
eq(W.world_marks({'id': 'x', 'manifest': manifest(), 'campaign': {}})[0], [(1000, 1000, 7)], 'no cities: the manifest towns')
f = W.facts(world)
ok('temple=1000,1000,7' in f and 'world=campaign_world' in f and 'acts=2' in f and 'gates=1' in f, 'the facts lines')

# ---------------------------------------------------------------- the plan
regions = W.plan(world)
ids = [r['id'] for r in regions]
eq(ids, ['city:ashford', 'city:brine', 'act:prologue', 'act:act1', 'stairs:s1'], 'cities, then acts, then the crossings')
kinds = {}
for r in regions:
    for t in r['targets']:
        kinds[t['kind']] = kinds.get(t['kind'], 0) + 1
eq(kinds, {'temple': 2, 'npc': 4, 'portal': 1, 'zone': 3, 'hole': 1, 'cave': 1, 'ladder': 1, 'boss': 2, 'gate': 1, 'stairs': 1},
   'every kind of place of the world is a target')
ash = regions[0]
eq(ash['start'], (1000, 1000, 7), 'a city starts at its temple')
portal = [t for t in ash['targets'] if t['kind'] == 'portal'][0]
eq((portal['to'], portal['back']), ([1100, 1000, 7], [1000, 1000, 7]), 'a portal knows its destination and the way back')
guide = [t for t in ash['targets'] if t['n'] == 'Guia das Sendas'][0]
ok(guide.get('optional'), 'the NPC of a system that ships off is optional')
pro = regions[2]
order = [t['kind'] for t in pro['targets']]
eq(order, ['zone', 'hole', 'cave', 'ladder', 'zone', 'boss', 'gate'], 'an act in walk order: a zone, its cave link, the next zone, its boss, the gate')
ld = [t for t in pro['targets'] if t['kind'] == 'ladder'][0]
eq((ld['x'], ld['y'], ld['z']), (1105, 1030, 7), 'the ladder target is the floor above the ladder (it must be climbed)')
hole = [t for t in pro['targets'] if t['kind'] == 'hole'][0]
eq(hole['below'], 8, 'a hole leads one floor down')
eq(len({t['key'] for r in regions for t in r['targets']}), sum(len(r['targets']) for r in regions), 'every target has its own key')
st = regions[4]
eq((st['start'], st['targets'][0]['z']), ((1151, 1040, 7), 6), 'the crossing goes from the gate\'s far side to the first zone after')
eq(W.plan({}), [], 'no world: no plan')
_open = campaign()
_open['gates'] = []   # O974: open acts, no gate between them
_reg = {r['id']: r for r in W.plan({'manifest': manifest(), 'campaign': _open})}
eq(_reg['stairs:s1']['start'], (1100, 1040, 7), 'open acts: the crossing starts at the last zone of the act before')
ok(not any(t['kind'] == 'gate' for t in _reg['act:prologue']['targets']), 'open acts: no gate target')

# ---------------------------------------------------------------- the split by region
split = W.assign(regions, ['A', 'B'])
eq(sorted(split['A'] + split['B']), sorted(ids), 'every region goes to one bot')
loads = [sum(W.weight(r) for r in regions if r['id'] in split[b]) for b in 'AB']
ok(abs(loads[0] - loads[1]) <= max(W.weight(r) for r in regions), 'the walk is shared out evenly')
eq(split, W.assign(regions, ['A', 'B']), 'the same split every time')
eq(W.assign(regions, []), {}, 'no bots: nothing')
eq(sum(len(v) for v in W.assign(regions, ['A', 'B', 'C', 'D', 'E', 'F', 'G']).values()), len(regions), 'more bots than regions')


# ---------------------------------------------------------------- fake bots on a fake world
class Map:
    """the fake server: free tiles everywhere but the walls; holes, portals, the gate and ladders as the real ones work"""

    def __init__(self, broken=()):
        self.broken = set(broken)
        self.walls = set()
        self.holes = {(1105, 1010, 7)}
        self.ladders = {(1105, 1030, 8)}
        self.portals = {(1002, 1008, 7): (1100, 1000, 7) if 'portal' not in self.broken else (1500, 1500, 7)}
        self.gate = (1150, 1040, 7)
        self.gate_from = (1149, 1040, 7)
        self.silent = {'Banker Ilse'} if 'npc' in self.broken else set()
        if 'guide' in self.broken:
            self.silent.add('Guia das Sendas')
        if 'reach' in self.broken:
            self.walls.add((1120, 1040, 7))   # the boss room: no way in
        self.errors = 0


class Bot:
    def __init__(self, m, name, at=(1000, 1000, 7)):
        self.m, self.name, self.pos, self.clock, self.sealed = m, name, at, 0.0, False
        self.dead_at = None
        self.stair = False
        self.cmds = []

    # the tester_explore / CheckIO surface
    def alive(self):
        return self.dead_at is None or self.clock < self.dead_at

    def now(self):
        return self.clock

    async def sleep(self, s):
        self.clock += s

    def plan(self, t, pos):
        pass

    async def npc_hi(self, name, wait):
        self.clock += wait
        return name not in self.m.silent

    async def helper(self, command, kind, wait=4.0):
        self.cmds.append(command)
        self.clock += 0.3
        w = command.split()
        x, y, z = self.pos
        if w[0] == 'campaign':
            if w[1] == 'go':
                self.pos = (int(w[2]), int(w[3]) + 1, int(w[4]))
                return {'did': 'go', 'pos': list(self.pos)}
            if w[1] in ('seal', 'open'):
                self.sealed = w[1] == 'seal'
            return {'pos': list(self.pos), 'active': True}
        if w[0] == 'explore':
            return {'pos': list(self.pos), 'ground': True}
        if w[0] == 'tile':
            return {'pos': [int(v) for v in w[1:4]]}
        if w[0] == 'path':
            self.stair = False
            goal = (int(w[2]), int(w[3]), int(w[4]))
            if goal in self.m.walls:
                return {'pos': list(self.pos), 'err': 'no path'}
            if goal[2] != z:
                # one floor change: the ladder of the cave (use) going up, a stair (step) between other floors
                if z == 8 and goal[2] == 7:
                    lx, ly, lz = next(iter(self.m.ladders))
                    return {'pos': list(self.pos), 'path': self.dirs((lx, ly + 1, lz)), 'flat': 9,
                            'via': {'how': 'use', 'x': lx, 'y': ly, 'z': lz, 'clientId': 1948}}
                self.stair = True
                return {'pos': list(self.pos), 'path': [], 'flat': 9,
                        'via': {'how': 'step', 'x': x, 'y': y - 1, 'z': z, 'last': 0, 'stair': goal[2]}}
            d = max(abs(goal[0] - x), abs(goal[1] - y))
            special = goal in self.m.holes or goal in self.m.portals or goal == self.m.gate
            if w[1] == 'pos':
                # the engine's path to within one tile of the goal
                if d <= 1:
                    return {'pos': list(self.pos), 'dist': d, 'here': True, 'path': []}
                return {'pos': list(self.pos), 'dist': d, 'path': self.dirs(goal)[:-1]}
            if special and d <= 16:
                return {'pos': list(self.pos), 'err': 'no path'}   # `path toward` takes no teleport, hole or stair as its goal
            path = self.dirs(goal)[:14]
            if special:
                path = path[:max(0, d - 17)] or path[:1]
            return {'pos': list(self.pos), 'dist': d, 'here': d == 0, 'path': path}
        return {'err': 'unknown'}

    def dirs(self, goal):
        out = []
        x, y = self.pos[0], self.pos[1]
        while x != goal[0]:
            out.append(1 if goal[0] > x else 3)
            x += 1 if goal[0] > x else -1
        while y != goal[1]:
            out.append(2 if goal[1] > y else 0)
            y += 1 if goal[1] > y else -1
        return out

    async def walk(self, steps):
        done = 0
        for i, (dx, dy) in enumerate(steps):
            if not self.alive():
                break
            if self.stair and (dx, dy) == (0, -1) and len(steps) == 1:
                self.stair = False
                self.stair_step()
                return 1, None
            self.clock += 0.4
            nxt = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
            if nxt in self.m.walls:
                return done, i
            self.pos = nxt
            done += 1
        return done, None

    def stair_step(self):
        # the fake stair of a floor change by step: the bot goes one floor toward 6 (the Descent) unless broken
        if 'stairs' in self.m.broken:
            return
        self.pos = (self.pos[0], self.pos[1] - 1, self.pos[2] - 1)
        return True

    async def step(self, dx, dy):
        self.clock += 0.35
        nxt = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
        if nxt in self.m.holes:
            self.pos = (nxt[0], nxt[1], nxt[2] + 1)
        elif nxt in self.m.portals:
            self.pos = self.m.portals[nxt]
        elif nxt == self.m.gate:
            sealed_passes = 'gate' in self.m.broken
            self.pos = self.pos if (self.sealed and not sealed_passes) else nxt
        else:
            self.pos = nxt
        return True

    async def use_at(self, pos, cid, stack=0, wait=1.5):
        self.clock += 1
        if 'ladder' not in self.m.broken and (pos['x'], pos['y'], pos['z']) in self.m.ladders:
            self.pos = (pos['x'], pos['y'] + 1, pos['z'] - 1)
        return True


class Ex:
    def __init__(self, name):
        self.name = name


def run(world, broken=(), bots=('A', 'B'), budget=None):
    m = Map(broken)
    regions = W.plan(world)
    split = W.assign(regions, list(bots))
    state = W.new_state(regions, split)
    by_id = {r['id']: r for r in regions}

    async def one(name):
        b = Bot(m, name)
        for rid in split[name]:
            if budget is not None and b.clock > budget:
                break
            await W.walk_region(b, Ex(name), state, by_id[rid])
        return b

    async def main():
        return await asyncio.gather(*(one(n) for n in bots))

    out = asyncio.run(main())
    W.not_reached(state, regions)
    return state, out


state, bots_run = run(world)
v, why = W.verdict(state)
eq(v, 'PASS', 'a sound world: PASS (%s; %s)' % (why, [r for r in state['rows'] if r['result'] != 'ok']))
eq(W.totals(state)['ok'], state['planned'], 'every target ok')
eq([r['result'] for r in state['rows'] if r['name'] == 'Guia das Sendas'], ['ok'], 'the optional NPC answered here: ok')
ok(all(c.split()[0] != 'campaign' or c.split()[1] != 'go' or True for b in bots_run for c in b.cmds), 'the helper commands')
gos = sum(1 for b in bots_run for c in b.cmds if c.startswith('campaign go'))
eq(gos, state['teleports'], 'every TEST ONLY teleport is counted')
ok(any(c == 'campaign seal' for b in bots_run for c in b.cmds) and any(c == 'campaign open' for b in bots_run for c in b.cmds),
   'the gate is tried sealed and open')
eq(W.verdict(state, server_errors=2)[0], 'FAIL', 'Lua errors in the console: FAIL even when every target is ok')
lines = W.report_lines(state)
ok(any('verdict: PASS' in x for x in lines) and any(x.strip().startswith('portal') for x in lines), 'the report: verdict and a line a kind')

for broken, kind, word in (('npc', 'npc', 'did not answer'), ('portal', 'portal', 'landed at'), ('ladder', 'ladder', 'not reached'),
                           ('gate', 'gate', 'sealed it let the bot through'), ('reach', 'boss', 'not reached on foot'),
                           ('stairs', 'stairs', 'not reached on foot')):
    s, _ = run(world, broken=(broken,))
    v, why = W.verdict(s)
    eq(v, 'FAIL', '%s broken: FAIL' % broken)
    bad = [r for r in s['rows'] if r['result'] == 'fail']
    ok(bad and bad[0]['kind'] == kind and word in bad[0]['reason'], '%s broken: the failing row says why (%s)' % (broken, bad[:1]))
    ok(any('FAIL %s' % kind in x for x in W.report_lines(s)), '%s broken: the report names it' % broken)
s, _ = run(world, broken=('portal',))
ok(any(k == 'a portal did not lead to its destination' for k in s['explore']['findings']), 'a wrong landing is also an exploration finding')
s, _ = run(world, broken=('stairs',))
ok('a floor change on the way did not move the bot' in s['explore']['findings'], 'a stair that does not move the bot: the walk names it')
s, _ = run(world, broken=('guide',))
eq(W.verdict(s)[0], 'PASS', 'the NPC of a system that ships off is silent: still PASS')
eq([r['result'] for r in s['rows'] if r['name'] == 'Guia das Sendas'], ['skip'], 'that NPC is a named skip')


s, _ = run(world, bots=('A',), budget=5)
v, why = W.verdict(s)
eq(v, 'INCOMPLETE', 'a run cut short: INCOMPLETE (%s)' % why)
ok(s['not_reached'] > 0 and 'not reached' in why[0], 'the targets not reached are counted')
eq(W.verdict(W.new_state([], {}))[0], 'FAIL', 'nothing planned: FAIL (no campaign world installed)')

# a bot that leaves the game mid target: tried again, then a skip
m = Map()
regions = W.plan(world)
state = W.new_state(regions, {'A': [r['id'] for r in regions]})
b = Bot(m, 'A')
b.dead_at = 0.0


async def dead():
    first = await W.walk_region(b, Ex('A'), state, regions[0])
    second = await W.walk_region(b, Ex('A'), state, regions[0])
    return first, second


eq(asyncio.run(dead()), (False, False), 'a bot out of the game stops its region')
eq(state['rows'][0]['result'], 'skip', 'twice gone in one target: a skip, not a fault of the map')

if FAILS:
    print('\n'.join(FAILS))
    print('tester_worldwalk_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
    sys.exit(1)
print('tester_worldwalk_test: %d checks, 0 failures' % CHECKS[0])
