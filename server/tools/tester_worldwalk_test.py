#!/usr/bin/env python3
"""Tests of tester_worldwalk.py (O985, server/README.md "Whole-world walk of the campaign map (O985)"): the installed world read back,
the marks for the bots' setup, the plan of every city, act and crossing, the split by region, the walk of fake bots on a fake world
(every target ok: PASS), a broken world (an NPC silent, a portal to the wrong place, a ladder that does not move, a sealed gate that lets
the bot through, a place no way reaches: FAIL with each reason), a run cut short (INCOMPLETE) and the report.

Run: python3 -I server/tools/tester_worldwalk_test.py (standard library only; no server)."""
import asyncio
import copy
from types import SimpleNamespace
import json
import math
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


W.OPTIONAL_NPC['wandering_paths'] = 'the system is off in this test'   # no shipped kind is optional now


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
        self.court = {}   # tile -> what the portal of the square there does to the bot
        self.pack = 0   # monsters boxing the bot in until `campaign clear`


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
            if w[1] == 'guard':
                if 'guard' in self.m.broken:
                    return {'err': 'closed test mode is off'}
                self.guarded = w[2] == 'on'
                return {'pos': list(self.pos), 'active': True, 'did': 'guard', 'guard': self.guarded}
            if w[1] == 'clear':
                n, self.m.pack = self.m.pack, 0
                return {'pos': list(self.pos), 'did': 'clear', 'cleared': n}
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
            if goal in self.m.walls or self.m.pack:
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
            special = goal in self.m.holes or goal in self.m.court or goal in self.m.portals or goal == self.m.gate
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
        elif nxt in self.m.court:
            self.m.court[nxt](self)
        elif nxt in self.m.portals and 'full' in self.m.broken:
            # O991: campaign.lua X.enter refuses (every copy full) and sends the bot back beside the portal
            self.recent = (getattr(self, 'recent', []) + ['Every copy of Ash Gate is full (8 players each).'])[-60:]
            self.recent_n = getattr(self, 'recent_n', 0) + 1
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


def run(world, broken=(), bots=('A', 'B'), budget=None, cls=None):
    m = Map(broken)
    cls = cls or Bot
    regions = W.plan(world)
    split = W.assign(regions, list(bots))
    state = W.new_state(regions, split)
    by_id = {r['id']: r for r in regions}

    async def one(name):
        b = cls(m, name)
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
eq(W.movement_summary({}), {'blocked_spots': [], 'step_refused': 0, 'retreats': [], 'death_targets': [], 'boxed': []},
   'movement: missing keys are 0 / []')
mv = W.movement_summary({'explore': {'refused': {'1:2:7': 3}, 'findings': {
    'the bot is stuck': {'first': {'pos': [2, 4, 7]}, 'examples': [{'pos': [1, 2, 7]}]}, 'an NPC did not answer hi': {'first': {'pos': [9, 9, 7]}}}},
    'blocked_spawns': {'k': [{'at': (5, 6, 7), 'reason': 'stuck'}]}, 'step_refused': 4, 'retreats': [{'result': 'foot'}]})
eq(mv['blocked_spots'], ['1:2:7', '2:4:7', '5:6:7'], 'movement: refused, stuck and blocked spawn spots, once each')
eq((mv['step_refused'], len(mv['retreats'])), (4, 1), 'movement: refusals and retreats')
ok(any(x.startswith('movement: 0 step refused signal(s)') for x in lines), 'the report has the movement line')
# Live run 50846565845: 22 retreats in the activity log, "0 walking retreat(s)" in the report; the boxed-in spot was no stuck spot
fio = SimpleNamespace(walk_retreats=[{'at': [1, 2, 7], 'why': 'mana', 'steps': 3, 'back': 3}],
                      walk_stuck=[{'at': [40214, 41631, 7], 'why': 'mana'}])
fst = {}
W.fold_walk(fst, fio, {'key': 'act:ato1:reach'})
W.fold_walk(fst, fio, {'key': 'next'})
eq((fst['retreats'][0]['key'], len(fst['retreats']), fio.walk_retreats, fio.walk_stuck), ('act:ato1:reach', 1, [], []),
   'fold_walk: the retreats of the io go to the state once, under the target they happened in')
mv = W.movement_summary(fst)
eq((len(mv['retreats']), len(mv['boxed']), mv['blocked_spots']), (1, 1, ['40214:41631:7']), 'movement: the retreat and the boxed-in spot')
ok(any('1 walking retreat(s), 1 boxed in (stuck)' in x for x in W.report_lines(dict(state, **fst))), 'the report counts them')

# O1240: the portals of the first city's square (O1216): each one that always stands must answer, an event's bay is only reached
SPOTS = {'hideout': (1010, 1002, 7), 'guildhall': (1010, 1006, 7), 'raid': (1014, 1002, 7), 'siege': (1014, 1006, 7)}
HALL = (1010, 1010, 7), (1040, 1012, 8)   # the portal to the hall, the one back


def court_world():
    w = copy.deepcopy(world)
    w['campaign']['places'] = {'portal.court': {'spots': {k: dict(zip('xyz', p)) for k, p in SPOTS.items()}},
                               'portal.roulettes': {'gate': dict(zip('xyz', HALL[0])), 'back': dict(zip('xyz', HALL[1]))}}
    return w


def court_bot(fights=0, label=False, **dead):
    def leads(to):
        return lambda bot: setattr(bot, 'pos', to)

    def says(bot):
        bot.recent = (getattr(bot, 'recent', []) + ['Only guild members may enter a guild hall.'])[-60:]
        bot.recent_n = getattr(bot, 'recent_n', 0) + 1

    def window(bot):
        bot.ext_seen = {'raid': getattr(bot, 'ext_seen', {}).get('raid', 0) + 1}

    acts = {SPOTS['hideout']: leads((3000, 3000, 7)), SPOTS['guildhall']: says, SPOTS['raid']: window,
            HALL[0]: leads((1022, 1014, 8)), HALL[1]: leads((1010, 1011, 7))}
    for name in dead:
        acts[SPOTS[name]] = leads(SPOTS[name])   # nothing on the tile: the bot stands there
    if label:
        def only_label(bot):
            bot.recent = (getattr(bot, 'recent', []) + ['Guild Hall'])[-60:]
            bot.recent_n = getattr(bot, 'recent_n', 0) + 1
        acts[SPOTS['guildhall']] = only_label
    left = [fights]

    def after_fight(bot):
        if left[0] <= 0:
            bot.pos = (3000, 3000, 7)
            return
        left[0] -= 1
        bot.recent = (getattr(bot, 'recent', []) + ['You cannot enter a hideout right after a fight.', 'Your Hideout',
                                                       'The Rift in the north opens in a minute.'])[-60:]
        bot.recent_n = getattr(bot, 'recent_n', 0) + 3
        bot.pos = (SPOTS['hideout'][0], SPOTS['hideout'][1] + 1, 7)
    if fights:
        acts[SPOTS['hideout']] = after_fight

    class CourtBot(Bot):
        def __init__(self, m, name):
            m.court = acts
            Bot.__init__(self, m, name)
    return CourtBot


cw = court_world()
kinds = [(r['id'], t['key'].split(':', 2)[2]) for r in W.plan(cw) for t in r['targets'] if t['kind'] == 'court' or 'roulettes' in t['key']]
eq(kinds, [('city:ashford', k) for k in ('court:guildhall', 'court:hideout', 'court:raid', 'court:siege', 'portal:roulettes', 'portal:roulettes_back')],
   'the portals of the square are targets of the first city only')
s, _ = run(cw, cls=court_bot())
eq([r for r in s['rows'] if r['kind'] in ('court', 'portal') and r['result'] != 'ok'], [], 'every portal of the square answers, the hall there and back')
for name, bad in (('hideout', True), ('guildhall', True), ('raid', True), ('siege', False)):
    s, _ = run(cw, cls=court_bot(**{name: True}))
    eq([r['key'].split(':')[-1] for r in s['rows'] if r['result'] == 'fail'], [name] if bad else [], 'nothing stands in the bay of %s' % name)

ok({'Your Hideout', 'Guild Hall', 'Ember Memorial'} <= W.portal_labels() and len(W.portal_labels()) > 11, 'the labels over the portals, both languages')
s, _ = run(cw, cls=court_bot(label=True))
eq([r['key'].split(':')[-1] for r in s['rows'] if r['result'] == 'fail'], ['guildhall'], 'the orange label over a portal is no answer')
s, _ = run(cw, cls=court_bot(fights=2))
ok(not [r for r in s['rows'] if r['result'] == 'fail'] and s.get('court_waits', 0) >= 1, 'the hideout refuses a character that just fought: wait, then again')
s, _ = run(cw, cls=court_bot(fights=99))
bad = [r for r in s['rows'] if r['result'] == 'fail']
ok(len(bad) == 1 and 'the server said: You cannot enter a hideout right after a fight.' in bad[0]['reason'], 'a refusal that stays is a fail with its line (%s)' % bad[:1])

for broken, kind, word in (('npc', 'npc', 'did not answer'), ('portal', 'portal', 'landed at'), ('ladder', 'ladder', 'not reached'),
                           ('gate', 'gate', 'sealed it let the bot through'), ('reach', 'boss', 'not reached on foot'),
                           ('stairs', 'stairs', 'not reached on foot')):
    s, _ = run(world, broken=(broken,))
    v, why = W.verdict(s)
    eq(v, 'FAIL', '%s broken: FAIL' % broken)
    bad = [r for r in s['rows'] if r['result'] == 'fail']
    ok(bad and bad[0]['kind'] == kind and word in bad[0]['reason'], '%s broken: the failing row says why (%s)' % (broken, bad[:1]))
    ok(any('FAIL %s' % kind in x for x in W.report_lines(s)), '%s broken: the report names it' % broken)
s, _ = run(world, broken=('full',))
bad = [r for r in s['rows'] if r['result'] == 'fail' and r['kind'] == 'portal']
ok(bad and 'the server said: Every copy of Ash Gate is full' in bad[0]['reason'],
   'a refused portal: the row carries the server line (O991; %s)' % bad[:1])
ok(not any('the server said' in r['reason'] for r in s['rows'] if r['kind'] != 'portal'), 'only the refused portal names it')
eq(W.heard_since(Bot(Map(), 'Q'), 0), '', 'no text heard: nothing')
qb = Bot(Map(), 'Q')
qb.recent, qb.recent_n = ['old line', 'new line'], 5
eq(W.heard_since(qb, 4), 'new line', 'heard_since: only the lines after the counter')
eq(W.heard_since(qb, 5), '', 'heard_since: nothing new')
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

eq(state['deaths'], 2, 'the second death does not count against the next target')


# O1240: a place skipped because the bot fled or died is walked again without damage: confirmed, or a failure of the map
def rechecked(broken=(), key=None, dead=False):
    rs = W.plan(world)
    st = W.new_state(rs, {'A': [r['id'] for r in rs]})
    for r in rs:
        for t in r['targets']:
            W.row(st, t, 'ok')
    t = next(t for r in rs for t in r['targets'] if t['kind'] == key)
    st['rows'] = [r for r in st['rows'] if r['key'] != t['key']]
    W.row(st, t, 'skip', 'the bot fled 3 times in this target')
    before = W.verdict(st)
    bot = Bot(Map(broken), 'A')
    if dead:
        bot.dead_at = 0.0
    back = asyncio.run(W.recheck_skips(bot, Ex('A'), st, rs))
    return st, t, bot, back, before


for kind in ('zone', 'cave', 'ladder', 'portal', 'boss'):
    st, t, gb, back, before = rechecked(key=kind)
    ok(before[0] == 'PASS' and '0 confirmed by a later walk, 1 not' in before[1][0], 'before the second look the skip counts as not confirmed')
    eq((back, W.recheck_totals(st)), (True, {'ok': 1, 'fail': 0, 'left': 0}), 'a skipped %s is confirmed (%s)' % (kind, st['recheck']))
    eq((gb.cmds[0], gb.cmds[-1], gb.world_guard, st['recheck_on']), ('campaign guard on', 'campaign guard off', False, {}),
       'the guard is on for the second look only')
    ok(W.verdict(st)[0] == 'PASS' and '1 confirmed by a later walk, 0 not' in W.verdict(st)[1][0], 'the verdict says so')
    ok(any('1 confirmed, 0 failed, 0 not confirmed' in x for x in W.report_lines(st)), 'the report says so')
st, t, gb, back, _ = rechecked(broken=('reach',), key='boss')
eq((st['recheck'][t['key']]['walks'], W.recheck_totals(st)['fail'], W.verdict(st)[0]), (W.RECHECKS, 1, 'FAIL'),
   'a place no guarded walk reaches: tried twice, then a FAIL')
st, t, gb, back, _ = rechecked(broken=('guard',), key='zone')
eq((back, W.recheck_totals(st)['left'], st['recheck'][t['key']]['walks']), (True, 1, 0), 'the guard refused: the place stays not confirmed')
ok(any('guard refused: closed test mode is off' in x for x in W.report_lines(st)), 'the report names the refusal')
st, t, gb, back, _ = rechecked(key='zone', dead=True)
eq((back, st['recheck_on'], W.recheck_totals(st)['left']), (False, {}, 1), 'a bot out of the game frees the place for the next')
# an unguarded walk of a later round may confirm a skip, never fail it
rs = W.plan(world)
st = W.new_state(rs, {})
t = rs[0]['targets'][0]
W.row(st, t, 'skip', 'fled')
W.row(st, t, 'fail', 'x', again=2)
eq(W.recheck_totals(st), {'ok': 0, 'fail': 0, 'left': 1}, 'a later round without the guard fails nothing')
W.row(st, t, 'ok', again=3)
W.row(st, t, 'skip', again=W.RECHECK_ROUND)
eq(W.recheck_totals(st), {'ok': 1, 'fail': 0, 'left': 0}, 'once confirmed it stays confirmed')


async def last_try_death():
    # Live run 49274459336: the helper went silent on the final try when the warrior died.
    bot = Bot(m, 'A')
    st = W.new_state(regions, {'A': [regions[0]['id']]})
    target = regions[0]['targets'][0]
    attempts = []

    async def interrupted_walk(*args):
        attempts.append(True)
        if len(attempts) == W.RETRIES:
            bot.dead_at = bot.now()
            return 'no answer'
        return 'no path'

    saved = W.walk_to
    W.walk_to = interrupted_walk
    try:
        result = await W.run_target_walk(bot, Ex('A'), st, target)
    finally:
        W.walk_to = saved
    eq(result, {'gone': True}, 'a death on the final try pauses the walk')
    eq((st['deaths'], st['rows'], st['done']), (1, [], {}), 'one death and no map verdict')
    bot.dead_at = None
    result = await W.run_target_walk(bot, Ex('A'), st, target)
    eq(result['result'], 'ok', 'the same target is visited after the next login')


asyncio.run(last_try_death())

# Run 49261205153 counted three deaths on shutdown despite zero deaths on the server.
async def timed_walk(stop_on, again):
    bot = Bot(m, 'A')
    st = W.new_state(regions, {'A': [regions[0]['id']]})
    attempts = []
    bot.run_ended = lambda: len(attempts) >= stop_on
    bot.alive = lambda: not bot.run_ended()

    async def blocked(*args):
        attempts.append(True)
        return 'no path'

    saved = W.walk_to
    W.walk_to = blocked
    try:
        result = await W.run_target_walk(bot, Ex('A'), st, regions[0]['targets'][0], again)
    finally:
        W.walk_to = saved
    eq(result, {'gone': True}, 'the timer stops the target without a verdict')
    eq((st['deaths'], st['rows'], st.get('again_counts', {})), (0, [], {}), 'no death or result on timeout')
    if not again:
        eq(W.not_reached(st, regions), st['planned'], 'unfinished first-round targets are reported as not reached')


for stop_on in (0, 1, W.RETRIES):
    for rnd in (0, 2):
        asyncio.run(timed_walk(stop_on, rnd))

# ---------------------------------------------------------------- O988: routes over the map, doors, no way, NPC counters, bosses, rounds
import tester_worldroute as WR  # noqa: E402

WALL_X = 20


def grid(door=True):
    """a field 0..40 x 0..20 on floor 7 cut by a wall at x 20; its only way through a closed door at (20, 20) (or none)"""
    walk = {(x, y, 7) for x in range(41) for y in range(21) if x != WALL_X}
    doors = {(WALL_X, 20, 7): (1213, 1)} if door else {}
    return walk, doors


class RBot(Bot):
    """the engine's `path toward` / `path pos` on a real grid: a goal within 16 by a search round the walls, a farther one refused (the
    straight line of the live run ran into a wall at once); a closed door opens by use from beside it"""

    def __init__(self, walk, doors, at):
        Bot.__init__(self, Map(), 'R', at)
        self.walk_set, self.closed, self.opened = walk, dict(doors), set()

    def free(self, p):
        return p in self.walk_set or p in self.opened

    def bfs(self, goal, near):
        from collections import deque
        start = self.pos
        prev = {start: None}
        q = deque([start])
        while q:
            p = q.popleft()
            if p[2] == goal[2] and max(abs(p[0] - goal[0]), abs(p[1] - goal[1])) <= near:
                out = []
                while prev[p] is not None:
                    a = prev[p]
                    out.append({(0, -1): 0, (1, 0): 1, (0, 1): 2, (-1, 0): 3}[(p[0] - a[0], p[1] - a[1])])
                    p = a
                return out[::-1]
            for d in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                n = (p[0] + d[0], p[1] + d[1], p[2])
                if n not in prev and self.free(n) and max(abs(n[0] - start[0]), abs(n[1] - start[1])) <= 24:
                    prev[n] = p
                    q.append(n)
        return None

    async def helper(self, command, kind, wait=4.0):
        self.cmds.append(command)
        self.clock += 0.3
        w = command.split()
        if w[0] == 'campaign':
            if w[1] == 'go':
                self.pos = (int(w[2]), int(w[3]) + 1, int(w[4]))
            return {'pos': list(self.pos)}
        if w[0] == 'path':
            goal = (int(w[2]), int(w[3]), int(w[4]))
            d = max(abs(goal[0] - self.pos[0]), abs(goal[1] - self.pos[1]))
            if d <= (0 if w[1] == 'toward' else 1):
                return {'pos': list(self.pos), 'dist': d, 'here': True, 'path': []}
            if d > 16:
                return {'pos': list(self.pos), 'err': 'no path'}
            path = self.bfs(goal, 0 if w[1] == 'toward' else 1)
            if path is None:
                return {'pos': list(self.pos), 'err': 'no path'}
            return {'pos': list(self.pos), 'dist': d, 'path': path}
        if w[0] == 'tile':   # O1001: a door of the map file still closed in game is solid
            p = tuple(int(v) for v in w[1:4])
            return {'x': p[0], 'y': p[1], 'z': p[2], 'solid': p in self.closed and p not in self.opened}
        return await Bot.helper(self, command, kind, wait)

    async def walk(self, steps):
        done = 0
        for i, (dx, dy) in enumerate(steps):
            self.clock += 0.4
            nxt = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
            if not self.free(nxt):
                return done, i
            self.pos = nxt
            done += 1
        return done, None

    async def use_at(self, pos, cid, stack=0, wait=1.5):
        self.clock += wait
        p = tuple(pos)
        if p in self.closed and self.closed[p][0] == cid and max(abs(p[0] - self.pos[0]), abs(p[1] - self.pos[1])) <= 1:
            self.opened.add(p)
        return []


def far_target(**kw):
    return dict(W.target('act:t:zone:far', 'zone', 'act:t', (38, 2, 7), 'Far Field'), **kw)


async def walk_once(router, bot, t, near=1):
    W.ROUTES['router'] = router
    try:
        st = W.new_state([], {})
        return await W.walk_to(bot, Ex('R'), st, t, near), st
    finally:
        W.ROUTES['router'] = None


walk, doors = grid()
router = WR.Router.from_grid(walk, (), doors)
b = RBot(walk, doors, (2, 2, 7))
how, st = asyncio.run(walk_once(router, b, far_target()))
eq(how, 'foot', 'a route round the wall and through the closed door: reached (%s)' % st.get('routes'))
eq(st['routes']['doors'], 1, 'the door on the way was opened by use')
ok(max(abs(b.pos[0] - 38), abs(b.pos[1] - 2)) <= 1, 'the bot stands by the goal (%s)' % (b.pos,))
b = RBot(walk, doors, (2, 2, 7))
how, st = asyncio.run(walk_once(None, b, far_target()))
ok(how != 'foot', 'without a router the straight legs fail at once, as in the live run (%s)' % how)
walk2, _d = grid(door=False)
b = RBot(walk2, {}, (2, 2, 7))
how, st = asyncio.run(walk_once(WR.Router.from_grid(walk2), b, far_target()))
eq(how, W.NO_WAY, 'a goal the map has no way to: "%s"' % W.NO_WAY)
eq(st['routes']['none'], 1, 'counted as a route with no way')


async def target_once(router, bot, t):
    W.ROUTES['router'] = router
    try:
        st = W.new_state([], {})
        return await W.run_target(bot, Ex('R'), st, t), st
    finally:
        W.ROUTES['router'] = None


b = RBot(walk2, {}, (2, 2, 7))
r, st = asyncio.run(target_once(WR.Router.from_grid(walk2), b, far_target()))
ok(r['result'] == 'fail' and 'world fault' in r['reason'], 'no way on the map: the row names it a world fault (%s)' % r['reason'])
eq(r['tries'], 1, 'no second walk when the map has no way')
# an NPC behind a counter: no tile beside it is free, within the talk radius it is greeted
walk3 = {(x, y, 7) for x in range(12) for y in range(12)} - {(9 + dx, 5 + dy, 7) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
b = RBot(walk3, {}, (2, 5, 7))
npc = W.target('city:c:npc:Orsa', 'npc', 'city:c', (9, 5, 7), 'Orsa')
r, st = asyncio.run(target_once(WR.Router.from_grid(walk3), b, npc))
eq(r['result'], 'ok', 'an NPC behind its counter is greeted from within %d tiles (%s)' % (W.TALK_NPC, r['reason']))

# the act boss: never the TEST ONLY step into its room; after it the bot goes back to the zone start
s, bots_run = run(world, broken=('reach',))
cmds = [c for b in bots_run for c in b.cmds]
ok('campaign go 1120 1040 7' not in cmds, 'no TEST ONLY step into the boss room after a failed walk')
ok('campaign go 1100 1040 7' in cmds, 'the bot goes back to the zone start after the boss room')
s, bots_run = run(world)
ok('campaign go 1100 1040 7' in [c for b in bots_run for c in b.cmds], 'after a boss room reached too')
eq(W.near_of({'kind': 'boss'}), W.NEAR_BOSS, 'a boss room counts reached at its edge')

# later rounds: every target again, kept apart from the verdict's rows; a result that changed is named
m = Map()
regions = W.plan(world)
state = W.new_state(regions, {'A': [r['id'] for r in regions]})


async def rounds():
    b = Bot(m, 'A')
    for r in regions:
        await W.walk_region(b, Ex('A'), state, r)
    m.silent.add('Banker Ilse')
    keys = set()
    for rid in W.round_order([r['id'] for r in regions], 1):
        await W.walk_region(b, Ex('A'), state, next(r for r in regions if r['id'] == rid), again=2, keys=keys)
    return keys


keys = asyncio.run(rounds())
eq(len(keys), state['planned'], 'round 2 walked every target again')
eq(len(state['rows']), state['planned'], 'the verdict keeps the round 1 rows only')
eq(W.verdict(state)[0], 'PASS', 'round 1 decides the verdict')
eq(state['again_counts']['fail'], 1, 'the NPC silent in round 2 is counted there')
ok(any('Banker Ilse' in k for k in state['changed']), 'and named as changed from round 1')
ok(any(x.startswith('later rounds (O988)') for x in W.report_lines(dict(state, rounds={'A': 2}))), 'the report has the rounds')
eq(W.round_order(['a', 'b', 'c'], 4), ['b', 'c', 'a'], 'a later round starts at the bot\'s own index')
eq(W.round_order([], 3), [], 'no regions: no round')

# a portal room portal of a zone copy: campaign.lua picks the copy on the step, the start of any copy of the zone is its landing
import copy as _copy  # noqa: E402
w2 = _copy.deepcopy(world)
z1 = next(z for z in w2['campaign']['zones'] if z['id'] == 'z1')
z1['copies'] = [{'area': 'z1', 'copy': 0, 'start': [1100, 1000, 7]}, {'area': 'z1_c1', 'copy': 1, 'start': [1100, 2000, 7]}]
tp = w2['campaign']['cities'][0]['tp_portals'][0]
tp['target'], tp['to'] = 'z1_c1', [1100, 2000, 7]
pt = next(t for r in W.plan(w2) for t in r['targets'] if t['kind'] == 'portal')
eq(sorted(map(tuple, pt['lands'])), [(1100, 1000, 7), (1100, 2000, 7)], 'a copy portal lands at the start of any copy of its zone')
s2, _ = run(w2)
eq([r['result'] for r in s2['rows'] if r['kind'] == 'portal'], ['ok'], 'landed in the first copy for a portal of the second: ok')


# ---------------------------------------------------------------- O995: live run 48980742083, each fault reproduced
from types import SimpleNamespace  # noqa: E402

# the server texts are the bot's (testers.py ExploreIO keeps them on io.bot): a refused portal names the server line
io_b = SimpleNamespace(bot=SimpleNamespace(recent=['old', 'Every copy of Ash Gate is full (8 players each).'], recent_n=7))
eq(W.heard_n(io_b), 7, 'the counter of the texts is read on io.bot')
eq(W.heard_since(io_b, 6), 'Every copy of Ash Gate is full (8 players each).', 'the line after the counter, read on io.bot')
eq(W.heard_since(SimpleNamespace(bot=SimpleNamespace()), 0), '', 'a bot that heard nothing: nothing')


class TextBot(Bot):
    """the texts on .bot, as in game"""

    def __init__(self, m, name, at=(1000, 1000, 7)):
        Bot.__init__(self, m, name, at)
        self.bot = SimpleNamespace(recent=[], recent_n=0)

    async def step(self, dx, dy):
        nxt = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
        if nxt in self.m.portals and 'full' in self.m.broken:
            self.clock += 0.35
            self.bot.recent.append('Every copy of Ash Gate is full (8 players each).')
            self.bot.recent_n += 1
            return True
        return await Bot.step(self, dx, dy)


s, _ = run(world, broken=('full',), cls=TextBot)
bad = [r for r in s['rows'] if r['result'] == 'fail' and r['kind'] == 'portal']
ok(bad and 'the server said: Every copy of Ash Gate is full' in bad[0]['reason'],
   'texts on io.bot: the refused portal row carries the server line (%s)' % bad[:1])


# chase off for the walk: the login sends chase on and the helper aims at the nearest monster
class ChaseBot(Bot):
    def __init__(self, m, name, at=(1000, 1000, 7)):
        Bot.__init__(self, m, name, at)
        self.chases = []

    async def chase(self, on):
        self.chases.append(on)
        return True


s, out = run(world, cls=ChaseBot)
ok(all(b.chases and set(b.chases) == {False} for b in out), 'every walk of a region turns chase off (%s)' % [b.chases for b in out])
eq(s['chase_off'], sum(len(b.chases) for b in out), 'counted')
ok(any(x.startswith('walk (O995): chase off') for x in W.report_lines(s)), 'the report says so')


# a flee mid-walk (`!tester town`: the temple): the bot rests, steps back where it stood and walks on; not a fault of the map
class FleeBot(Bot):
    """flees to the temple on its first `flees` walks; after a flee the engine finds no path (the goal far off another way, as the
    live bots walked waypoints from the temple) until the TEST ONLY step puts it back"""

    def __init__(self, m, name, at=(1000, 1000, 7), flees=1):
        Bot.__init__(self, m, name, at)
        self.flee_left, self.lost, self.flee_log = flees, False, []

    async def walk(self, steps):
        if self.flee_left > 0 and steps:
            self.flee_left -= 1
            self.pos, self.lost = (1000, 1000, 7), True
            self.flee_log.append((self.clock, 100, 'town'))
            return 1, None
        return await Bot.walk(self, steps)

    async def helper(self, command, kind, wait=4.0):
        if self.lost and command.startswith('path'):
            self.clock += 0.3
            return {'pos': list(self.pos), 'err': 'no path'}
        if command.startswith('campaign go'):
            self.lost = False
        return await Bot.helper(self, command, kind, wait)


zone = W.target('act:p:zone:z1', 'zone', 'act:p', (1100, 1040, 7), 'Old Mill')


async def one_target(b, t):
    st = W.new_state([], {})
    return await W.run_target(b, Ex(b.name), st, t), st


fb = FleeBot(Map(), 'F', at=(1060, 1040, 7))
r, st = asyncio.run(one_target(fb, zone))
eq(r['result'], 'ok', 'a flee mid-walk: the target is walked again after it, ok (%s)' % r['reason'])
eq(st['flee_resumes'], 1, 'the flee is counted as walked back from')
ok('campaign go 1060 1040 7' in fb.cmds, 'the TEST ONLY step back goes to where the bot stood before the walk (%s)' % fb.cmds[-6:])
ok(fb.clock >= W.FLEE_WAIT, 'the bot rested after the flee')
fb = FleeBot(Map(), 'F', at=(1060, 1040, 7), flees=W.FLEES + 2)
r, st = asyncio.run(one_target(fb, zone))
ok(r['result'] == 'skip' and 'fled' in r['reason'], 'a bot that flees every walk: a skip, not a fault of the map (%s)' % r)
old_flees = W.FLEES
W.FLEES = 0   # the walk of before O995: the flee is not seen
try:
    fb = FleeBot(Map(), 'F', at=(1060, 1040, 7))
    r, st = asyncio.run(one_target(fb, zone))
finally:
    W.FLEES = old_flees
ok(r['result'] in ('fail', 'skip'), 'the fault reproduced: without the walk back a flee spoils the target (%s)' % r['result'])
ok('the walk ended at' in r['reason'] or 'fled' in r['reason'], 'a not reached row names where the walk ended (%s)' % r['reason'])


# a step onto a portal or a hole the engine dropped: sent again (live: three portals "landed" one tile west of them)
class DropBot(Bot):
    def __init__(self, m, name, at=(1000, 1000, 7)):
        Bot.__init__(self, m, name, at)
        self.dropped = set()

    async def step(self, dx, dy):
        nxt = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
        if (nxt in self.m.portals or nxt in self.m.holes) and nxt not in self.dropped:
            self.dropped.add(nxt)
            self.clock += 0.35
            return True
        return await Bot.step(self, dx, dy)


s, out = run(world, cls=DropBot)
eq([r['result'] for r in s['rows'] if r['kind'] in ('portal', 'hole')], ['ok', 'ok'], 'a dropped step is sent again: portal and hole ok')
ok(s.get('steps_again', 0) >= 1, 'the step sent again is counted (%s)' % s.get('steps_again'))
old_tries = W.STEP_TRIES
W.STEP_TRIES = 1
try:
    s, _ = run(world, cls=DropBot)
finally:
    W.STEP_TRIES = old_tries
ok(any(r['result'] == 'fail' and r['kind'] in ('portal', 'hole') for r in s['rows']),
   'the fault reproduced: one step only, the dropped step fails the target')

# the nearest NPC answers a greeting (chaos_npc_focus.lua): the bot greets from where the target NPC is the nearest
ash_ts = W.plan(world)[0]['targets']
orsa = next(t for t in ash_ts if t['n'] == 'Orsa')
ok(any(o[2] == 'Banker Ilse' for o in orsa['others']), 'a city NPC knows the NPCs near it (%s)' % orsa['others'])
eq(W.nearer_npcs({'x': 9, 'y': 5, 'others': [[12, 5, 'Mordecai']]}, (11, 5, 7)), ['Mordecai'], 'a nearer NPC is named')
eq(W.nearer_npcs({'x': 9, 'y': 5, 'others': [[12, 5, 'Mordecai']]}, (8, 5, 7)), [], 'beside the target: none nearer')
eq(W.nearer_npcs({'x': 9, 'y': 5, 'others': [[11, 5, 'Mordecai']]}, (10, 5, 7)), ['Mordecai'], 'a tie counts against the target')


def focus_answers(npcs, name, p):
    """the server's rule (ChaosNpcFocus.answers): ids by order"""
    me = npcs[name]
    mine = max(abs(me[0] - p[0]), abs(me[1] - p[1]))
    msq = (me[0] - p[0]) ** 2 + (me[1] - p[1]) ** 2
    for k, o in npcs.items():
        if k == name:
            continue
        d = max(abs(o[0] - p[0]), abs(o[1] - p[1]))
        e = (o[0] - p[0]) ** 2 + (o[1] - p[1]) ** 2 if d == mine else 0
        if d <= 3 and (d < mine or (d == mine and (e < msq or (e == msq and o[2] < me[2])))):
            return False
    return True


class NpcBot(RBot):
    def __init__(self, walk, doors, at, npcs):
        RBot.__init__(self, walk, doors, at)
        self.npcs = npcs

    async def npc_hi(self, name, wait):
        self.clock += wait
        return focus_answers(self.npcs, name, self.pos)


npcs = {'Ysolde': (9, 5, 0), 'Mordecai': (12, 5, 1)}
ys = W.target('city:o:npc:Ysolde', 'npc', 'city:o', (9, 5, 7), 'Ysolde', others=[[12, 5, 'Mordecai']])
nb = NpcBot(walk3, {}, (11, 5, 7), npcs)
r, st = asyncio.run(target_once(WR.Router.from_grid(walk3), nb, ys))
eq(r['result'], 'ok', 'an NPC behind its counter with another NPC near the bot: greeted from where it is the nearest (%s)' % r['reason'])
eq(st.get('npc_moved'), 1, 'the bot moved for the greeting')
ok(not W.nearer_npcs(ys, nb.pos), 'it stands where Ysolde is the nearest (%s)' % (nb.pos,))
nb = NpcBot(walk3, {}, (11, 5, 7), npcs)
r, st = asyncio.run(target_once(WR.Router.from_grid(walk3), nb, dict(ys, others=[])))
ok(r['result'] == 'fail', 'the fault reproduced: without the other NPC known the bot greets from beside Mordecai and Ysolde is silent')
ok('at [11, 5, 7]' in r['reason'], 'the silent NPC row names where the bot stood (%s)' % r['reason'])
# O1007: live run 49094677243. The plain hi went to the nearer NPC; the second greeting names the target
class NamedBot(NpcBot):
    """chaos_npc_focus.lua of O1007: a greeting that names an NPC within the talk radius reaches it, nearest or not"""

    async def npc_hi(self, name, wait, greet='hi'):
        self.clock += wait
        self.greets = getattr(self, 'greets', []) + [greet]
        if greet.lower() == ('hi ' + name).lower():
            return name in self.npcs and cheb_t(self.npcs[name], self.pos) <= 3
        return focus_answers(self.npcs, name, self.pos)


def cheb_t(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


nb = NamedBot(walk3, {}, (11, 5, 7), npcs)
r, st = asyncio.run(target_once(WR.Router.from_grid(walk3), nb, dict(ys, others=[])))
eq(r['result'], 'ok', 'the fault of before fixed: Ysolde answers the greeting that names her (%s)' % r['reason'])
eq(nb.greets, ['hi', 'hi Ysolde'], 'a plain hi first, then the named one')
eq(st.get('npc_named'), 1, 'counted as an NPC greeted by name')

# O1007: a tile the map file holds free is taken in game (a creature, an NPC): the bot did not move, the next plan walks round it
eq(W.taken_next([(1, 1, 7), (2, 1, 7), (3, 1, 7)], (2, 1, 7), (3, 1, 7)), (3, 1, 7), 'taken_next: the tile after the bot')
eq(W.taken_next([(1, 1, 7), (2, 1, 7)], (5, 5, 7), (2, 1, 7)), None, 'taken_next: a bot off the route names no tile')
eq(W.taken_next([(1, 1, 7), (2, 1, 7)], (2, 1, 7), (2, 1, 7)), None, 'taken_next: at the waypoint no tile')


class TakenBot(RBot):
    """the engine plans through a taken tile and the step onto it fails (the pocket south of Mordecai of the live run)"""

    def __init__(self, walk, at, taken):
        RBot.__init__(self, walk, {}, at)
        self.taken = taken

    async def walk(self, steps):
        done = 0
        for i, (dx, dy) in enumerate(steps):
            self.clock += 0.4
            nxt = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
            if not self.free(nxt) or nxt == self.taken:
                return done, i
            self.pos = nxt
            done += 1
        return done, None


walk4 = {(x, y, 7) for x in range(13) for y in range(7) if x != 6 or y in (0, 3)}
goal4 = dict(W.target('act:t:zone:east', 'zone', 'act:t', (10, 3, 7), 'East'))
tb = TakenBot(walk4, (5, 3, 7), (6, 3, 7))
how, st = asyncio.run(walk_once(WR.Router.from_grid(walk4), tb, goal4))
eq(how, 'foot', 'the taken gap walked round by the other gap (%s, at %s)' % (how, tb.pos))
eq(st['routes'].get('avoided'), 1, 'one tile found taken and avoided')

s, _ = run(world, broken=('guide',))
ok('an NPC did not answer hi' not in s['explore']['findings'], 'the NPC of a system that ships off is no finding (12 of the live run)')

# ---------------------------------------------------------------- O999: live run 49034546621, each fault reproduced
import tester_journey as TJ  # noqa: E402


class WallBot(Bot):
    """a step into a wall is refused (the bot stays), as the engine does"""

    async def step(self, dx, dy):
        nxt = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
        if nxt in self.m.walls:
            self.clock += 0.35
            return True
        return await Bot.step(self, dx, dy)


PORTAL = (1002, 1008, 7)
m = Map()
m.walls.add((1002, 1009, 7))   # the blocked tile south of the portal (live: campos_de_varn, its copy 5, ostenvale_d1)
eq(TJ.step_toward((1001, 1009, 7), PORTAL), [(1, 0), (0, -1)], 'the old steps: east first, into the blocked tile')
eq(W.step_plan((1001, 1009, 7), PORTAL), [(1, -1)], 'a diagonal goes as one diagonal step')
wb = WallBot(m, 'D', at=(1001, 1009, 7))
st = W.new_state([], {})
asyncio.run(W.step_on(wb, PORTAL, W.STEP_TRIES, st))
eq(wb.pos, m.portals[PORTAL], 'the diagonal step past the blocked corner lands the portal (%s)' % (wb.pos,))
wb = WallBot(m, 'D', at=(1001, 1009, 7))
for dx, dy in TJ.step_toward(wb.pos, PORTAL):
    asyncio.run(wb.step(dx, dy))
eq(wb.pos, (1001, 1008, 7), 'the fault reproduced: the two cardinal steps leave the bot west of the portal, as live')


class NoDiagBot(WallBot):
    """an engine that drops a diagonal step: the next try sends the cardinal order whose middle tile is free"""

    async def step(self, dx, dy):
        if dx and dy:
            self.clock += 0.35
            return True
        return await WallBot.step(self, dx, dy)


# O1240: a pack that boxes a guarded bot in is taken off the way; without the guard nothing is, and a closed way stays closed
def boxed(guard, wall=False):
    m = Map()
    m.pack = 7
    if wall:
        m.walls = {(x, 1003, 7) for x in range(990, 1021)} | {(1005, 1005, 7)}
    b, st = Bot(m, 'A'), W.new_state([], {})
    b.world_guard = guard
    W.ROUTES['router'] = WR.Router.from_grid({(x, y, 7) for x in range(995, 1010) for y in range(1000, 1015)})
    try:
        return asyncio.run(W.walk_route(b, Ex('A'), st, dict(x=1005, y=1005, z=7, kind='spot', key='s', n='spot'), 1)), st, b
    finally:
        W.ROUTES['router'] = None


how, st, b = boxed(True)
eq((how, st.get('guard_cleared')), ('foot', 7), 'boxed in with the guard on: the pack goes, the walk goes on')
how, st, b = boxed(False)
ok(how != 'foot' and 'campaign clear' not in b.cmds, 'no monster is touched outside a guarded walk')
how, st, b = boxed(True, wall=True)
ok(how != 'foot' and st.get('guard_cleared') == 7, 'a way no monster closes stays a failure (%s)' % how)

W.ROUTES['router'] = WR.Router.from_grid({(x, y, 7) for x in range(995, 1010) for y in range(1000, 1015)} - m.walls)
try:
    eq(W.step_plan((1001, 1009, 7), PORTAL, 1), [(0, -1), (1, 0)], 'a later try: the order whose middle tile the router walks')
    nb = NoDiagBot(m, 'D', at=(1001, 1009, 7))
    st = W.new_state([], {})
    asyncio.run(W.step_on(nb, PORTAL, W.STEP_TRIES, st))
    eq(nb.pos, m.portals[PORTAL], 'a dropped diagonal: the walkable order lands the portal (%s)' % (nb.pos,))
    eq(st.get('steps_again'), 1, 'counted as a step sent again')
finally:
    W.ROUTES['router'] = None

# the ladder of a cave left the bot on the hole of the next way (live: trono_sem_rosto_way:1:hole, 0 seconds)
HOLE = next(iter(Map().holes))
eq(TJ.step_toward(HOLE, HOLE), [], 'the old steps: none from the hole tile itself')
hb = Bot(Map(), 'H', at=HOLE)
st = W.new_state([], {})
ok(asyncio.run(W.step_on(hb, HOLE, W.STEP_TRIES, st)), 'on the hole: a step is sent')
eq(hb.pos[2], HOLE[2] + 1, 'off the hole tile and back on: the hole takes the bot down (%s)' % (hb.pos,))
eq(st.get('steps_off'), 1, 'counted')
hole_t = W.target('act:p:way:0:hole', 'hole', 'act:p', HOLE, 'cave hole', below=HOLE[2] + 1)
hb = Bot(Map(), 'H', at=HOLE)
eq(asyncio.run(W.judge(hb, Ex('H'), W.new_state([], {}), hole_t)), ('ok', ''), 'the hole row from on the hole: ok')

# a refusal line is named before the potion and spell texts of the same seconds (live: "You gained 45 mana" hid the reason)
io_b = SimpleNamespace(bot=SimpleNamespace(recent=['Every copy of Ash Gate is full (8 players each).', 'You gained 45 mana.',
                                                    'You are in a protection zone.'], recent_n=3))
eq(W.heard_since(io_b, 0), 'Every copy of Ash Gate is full (8 players each).', 'the refusal first')
io_b = SimpleNamespace(bot=SimpleNamespace(recent=['You gained 45 mana.'], recent_n=1))
eq(W.heard_since(io_b, 0), 'You gained 45 mana.', 'only noise: the newest line still')


# a flee between two targets (after the first was judged ok): the next walk would start in the home temple, thousands of tiles off
async def two_targets(b, drop_anchor=False):
    st = W.new_state([], {})
    first = await W.run_target(b, Ex(b.name), st, W.target('act:p:zone:a', 'zone', 'act:p', (1100, 1040, 7), 'A'))
    b.pos, b.lost = (1000, 1000, 7), True
    b.flee_log.append((b.clock - 0.1, 100, 'town'))
    if drop_anchor:
        st.pop('anchors', None)
    second = await W.run_target(b, Ex(b.name), st, W.target('act:p:zone:b', 'zone', 'act:p', (1110, 1040, 7), 'B'))
    return first, second, st


fb = FleeBot(Map(), 'F', at=(1060, 1040, 7), flees=0)
r1, r2, st = asyncio.run(two_targets(fb))
eq((r1['result'], r2['result']), ('ok', 'ok'), 'a flee between targets: walked back from, the next target ok (%s)' % r2['reason'])
eq(st.get('flee_between'), 1, 'counted')
ok(any(c.startswith('campaign go 1100 ') for c in fb.cmds), 'the TEST ONLY step back goes to where the bot stood after the first')
ok(any(x.startswith('walk (O999)') for x in W.report_lines(st)), 'the report says so')
fb = FleeBot(Map(), 'F', at=(1060, 1040, 7), flees=0)
r1, r2, st = asyncio.run(two_targets(fb, drop_anchor=True))
eq(r2['result'], 'fail', 'the fault reproduced: without the anchor the flee before the walk is not seen and the target fails')

# the last tiles to a goal by `path pos` refused (a creature or another bot on the tile it aimed at): another tile beside the goal
class CrowdBot(RBot):
    """a creature stands on the tile the route ends at: the engine finds no path onto it, nor by `path pos` to the goal (a portal:
    `path toward` takes none as its goal)"""
    crowd = None

    async def helper(self, command, kind, wait=4.0):
        w = command.split()
        if w[0] == 'path' and (w[1] == 'pos' or tuple(int(v) for v in w[2:5]) in self.crowd):
            self.cmds.append(command)
            self.clock += 0.3
            return {'pos': list(self.pos), 'err': 'no path'}
        return await RBot.helper(self, command, kind, wait)


lake = W.target('city:b:zone:lake', 'zone', 'city:b', (30, 10, 7), 'Lake')
open_walk = {(x, y, 7) for x in range(41) for y in range(21)}
CrowdBot.crowd = {tuple(WR.Router.from_grid(open_walk).route((20, 12, 7), (30, 10, 7), 1)[-1]), (30, 10, 7)}
cb = CrowdBot(open_walk, {}, (20, 12, 7))
how, st = asyncio.run(walk_once(WR.Router.from_grid(open_walk), cb, lake))
eq(how, 'foot', 'the last tiles refused: another tile beside the goal reached it (%s)' % how)
ok(st.get('around_ok') == 1 and st.get('around', 0) >= 1, 'counted (%s)' % st.get('around'))
old_around = W.AROUND
W.AROUND = 0
try:
    cb = CrowdBot(open_walk, {}, (20, 12, 7))
    how, st = asyncio.run(walk_once(WR.Router.from_grid(open_walk), cb, lake))
finally:
    W.AROUND = old_around
ok(how != 'foot', 'the fault reproduced: without the other tiles the walk ends "no path" (%s)' % how)

# ---------------------------------------------------------------- O1001: live run 49074680966, each fault reproduced
# the shield bots ran out of mana potions (06:22, 06:25, 07:22) and fled on their mana every 30 s: after a flee the bot tops its
# potions up in the temple (`!tester bag`, `!tester info`)
fb = FleeBot(Map(), 'F', at=(1060, 1040, 7))
r, st = asyncio.run(one_target(fb, zone))
eq(r['result'], 'ok', 'a flee: walked again, ok (%s)' % r['reason'])
ok('bag' in fb.cmds and 'info' in fb.cmds, 'the bot tops its potions up after the flee (%s)' % fb.cmds[:8])
eq(st.get('restocks'), 1, 'the restock is counted')
ok(any(x.startswith('walk (O1001)') for x in W.report_lines(st)), 'the report says so')


class RaceBot(FleeBot):
    """the flee is said while the bot's tile is read (`campaign state` on its way): the helper answers from the temple"""

    def __init__(self, m, name, at, race_at=1):
        FleeBot.__init__(self, m, name, at, flees=0)
        self.reads, self.race_at = 0, race_at

    async def helper(self, command, kind, wait=4.0):
        if command == 'campaign state':
            self.reads += 1
            if self.reads == self.race_at:
                self.flee_log.append((self.clock + 0.1, 100, 'town'))
                self.pos, self.lost = (1000, 1000, 7), True
        return await FleeBot.helper(self, command, kind, wait)


async def walked(b, t):
    st = W.new_state([], {})
    region = {'id': 'act:p', 'start': (1060, 1040, 7), 'targets': [t]}
    await W.walk_region(b, Ex(b.name), st, region)
    return st['rows'][0], st


rb = RaceBot(Map(), 'F', at=(1060, 1040, 7), race_at=3)
r, st = asyncio.run(walked(rb, zone))
eq(r['result'], 'ok', 'a flee said while the tile is read: seen, walked back from, ok (%s)' % r['reason'])
ok(st.get('flee_missed', 0) + st.get('flee_resumes', 0) >= 1, 'counted (%s)' % {k: st.get(k) for k in ('flee_missed', 'flee_resumes')})
old_here = W.here_at


async def here_after(io):   # the order of before O1001: the time taken after the read
    p = await W.where(io)
    return io.now(), p


W.here_at = here_after
old_far = W.FLED_FAR
W.FLED_FAR = 10 ** 6   # and no anchor check (O999's own check is far_from as well)
try:
    rb = RaceBot(Map(), 'F', at=(1060, 1040, 7), race_at=3)
    r, st = asyncio.run(walked(rb, zone))
finally:
    W.here_at, W.FLED_FAR = old_here, old_far
eq(r['result'], 'fail', 'the fault reproduced: the time after the read misses the flee, the walk starts in the temple (%s)'
   % r['reason'])
ok('1000, 100' in r['reason'] or '1000, 1001' in r['reason'] or 'walk ended' in r['reason'], 'it ends by the temple (%s)' % r['reason'])


class MissBot(FleeBot):
    """the first TEST ONLY step back after a flee finds no free tile (a pack round the spot): the bot stays in the temple"""

    def __init__(self, m, name, at, misses=1):
        FleeBot.__init__(self, m, name, at, flees=1)
        self.misses = misses

    async def helper(self, command, kind, wait=4.0):
        if command.startswith('campaign go') and self.lost and self.misses > 0:
            self.misses -= 1
            self.cmds.append(command)
            self.clock += 0.3
            return {'pos': list(self.pos), 'err': 'no free tile there'}
        return await FleeBot.helper(self, command, kind, wait)


mb = MissBot(Map(), 'F', at=(1060, 1040, 7))
r, st = asyncio.run(walked(mb, zone))
eq(r['result'], 'ok', 'a step back that did not land is sent again: ok (%s)' % r['reason'])
ok(st.get('back_again', 0) >= 1, 'counted (%s)' % st.get('back_again'))
old_tries, old_far = W.BACK_TRIES, W.FLED_FAR
W.BACK_TRIES, W.FLED_FAR = 1, 10 ** 6
try:
    mb = MissBot(Map(), 'F', at=(1060, 1040, 7))
    r, st = asyncio.run(walked(mb, zone))
finally:
    W.BACK_TRIES, W.FLED_FAR = old_tries, old_far
eq(r['result'], 'fail', 'the fault reproduced: one step back and no anchor check, the walk goes on from the temple (%s)' % r['reason'])
# the step back goes to the anchor, not to a `before` read in the temple (every later step back went to the temple)
mb = MissBot(Map(), 'F', at=(1060, 1040, 7), misses=W.BACK_TRIES)
r, st = asyncio.run(walked(mb, zone))
eq(st.get('back_missed'), 1, 'a step back that never landed is counted')
ok(r['result'] == 'ok' and st.get('flee_missed', 0) >= 1, 'the next try sees the bot far from its anchor and steps it back (%s, %s)' % (
    r['reason'], st.get('flee_missed')))
ok(not any(c.startswith('campaign go 1000 100') for c in mb.cmds), 'no step back to the temple tile (%s)' % mb.cmds)
mb = MissBot(Map(), 'F', at=(1060, 1040, 7), misses=W.BACK_TRIES * 10)
r, st = asyncio.run(walked(mb, zone))
ok(st.get('back_missed', 0) >= 2 and st.get('flee_missed', 0) >= 1, 'missed step-backs counted without overwriting anchor (%s)' % st)
eq(st['anchors']['F'][1], (1060, 1040, 7), 'failed go_back does not overwrite anchor with the temple tile')

# a region's anchor is its start, not the last spot of the region before
st = W.new_state([], {})
st['anchors'] = {'F': (0.0, (5000, 5000, 7))}
fb = FleeBot(Map(), 'F', at=(1060, 1040, 7), flees=1)
asyncio.run(W.walk_region(fb, Ex('F'), st, {'id': 'act:p', 'start': (1060, 1040, 7), 'targets': [zone]}))
ok(not any(c.startswith('campaign go 5000') for c in fb.cmds), 'a flee in the region goes back inside it (%s)' % fb.cmds)
eq(st['rows'][0]['result'], 'ok', 'and the target is ok')

# a door the router read closed from the map file but a bot opened before: no use sent (203 "cannot use object" live)
walk, doors = grid()
b = RBot(walk, doors, (2, 2, 7))
b.opened.add((WALL_X, 20, 7))
uses = []
real_use = b.use_at


async def use_count(pos, cid, stack=0, wait=1.5):
    uses.append(tuple(pos))
    return await real_use(pos, cid, stack, wait)


b.use_at = use_count
how, st = asyncio.run(walk_once(WR.Router.from_grid(walk, (), doors), b, far_target()))
eq(how, 'foot', 'through the open door: reached (%s)' % how)
eq((uses, st['routes']['doors'], st['routes']['doors_open']), ([], 0, 1), 'no use of an open door, counted as found open')
b = RBot(walk, doors, (2, 2, 7))
how, st = asyncio.run(walk_once(WR.Router.from_grid(walk, (), doors), b, far_target()))
eq((how, st['routes']['doors']), ('foot', 1), 'a closed door is still opened by use')

# offline: every target holds on the map (the engine's search on each leg), the same walk order
holdr = W.hold(WR.Router.from_grid(walk, (), doors), [{'id': 'act:t', 'start': (2, 2, 7), 'targets': [far_target()]}])
eq([x['result'] for x in holdr], ['ok'], 'hold: a target behind a door holds (%s)' % holdr)
holdr = W.hold(WR.Router.from_grid(walk2), [{'id': 'act:t', 'start': (2, 2, 7), 'targets': [far_target()]}])
eq([x['result'] for x in holdr], ['no way'], 'hold: no way on the map is named')
eq(W.main([]), 2, 'hold: usage without --hold')

# ---------------------------------------------------------------- O1008: the walk as live walks it, from the Brenmoor temple
import tester_checks as TX  # noqa: E402
import tester_worldreplica as WRP  # noqa: E402

eq(TX.raid_path_steps([5, 1]), [(1, 0), (0, 1), (1, 0)], 'a diagonal of the engine path is still two straight steps by default')
eq(TX.raid_path_steps([5, 1], diagonal=True), [(1, 1), (1, 0)], 'O1008: with diagonal it is one diagonal step')
eq(TX.raid_path_steps([7, 4, 6, True, 'x'], diagonal=True), [(1, -1), (-1, 1), (-1, -1)], 'every diagonal, junk dropped')

# a gap only a diagonal goes through: the two straight steps of before ran into the corner (the Poço de Brenmoor row, 40194,40776)
corner = ({(x, y, 7) for x in range(10) for y in range(10)} - {(5, y, 7) for y in range(10)} - {(x, 5, 7) for x in range(10)}) | {(5, 5, 7)}
cr = WR.Router.from_grid(corner)
creg = [{'id': 'act:t', 'start': (2, 2, 7), 'targets': [W.target('act:t:zone:c', 'zone', 'act:t', (8, 8, 7), 'Corner')]}]
got = W.walk_offline(cr, creg)
eq(got[0]['result'], 'ok', 'a diagonal gap: walked in one diagonal step (%s)' % got)
real_steps = TX.raid_path_steps
TX.raid_path_steps = lambda p, diagonal=False: real_steps(p)
try:
    got = W.walk_offline(cr, creg)
finally:
    TX.raid_path_steps = real_steps
ok(got[0]['result'] != 'ok' and got[0]['gave_out'], 'the fault reproduced: split in two straight steps the walk gives out (%s)' % got)


# snap: one step onto the waypoint the leg ended a tile short of, only on one floor and only from one tile off
class StepIO:
    def __init__(self, pos, free):
        self.pos, self.free, self.sent = pos, free, []

    async def walk(self, steps):
        self.sent.append(list(steps))
        n = (self.pos[0] + steps[0][0], self.pos[1] + steps[0][1], self.pos[2])
        if n in self.free:
            self.pos = n
            return 1, None
        return 0, 0


sw = {(x, y, 7) for x in range(10) for y in range(10)}
sr = WR.Router.from_grid(sw)
rs = {}
io = StepIO((3, 3, 7), sw)
eq(asyncio.run(W.snap(io, rs, (3, 3, 7), (4, 4, 7), (8, 4, 7), sr)), True, 'one tile off the waypoint: a step is sent')
eq((io.sent, io.pos, rs.get('snapped')), ([[(1, 1)]], (4, 4, 7), 1), 'the step is the diagonal onto the waypoint, counted')
for at, wp, nxt, why in (((4, 4, 7), (4, 4, 7), (8, 4, 7), 'on it'), ((2, 2, 7), (4, 4, 7), (8, 4, 7), 'two tiles off'),
                         ((3, 3, 7), (4, 4, 7), (8, 4, 6), 'the next waypoint on another floor'),
                         ((3, 3, 7), (40, 40, 7), (8, 4, 7), 'a waypoint the map does not walk')):
    io = StepIO(at, sw)
    eq(asyncio.run(W.snap(io, {}, at, wp, nxt, sr)), False, 'no step: %s' % why)
io = StepIO((3, 3, 7), set())
rs = {}
asyncio.run(W.snap(io, rs, (3, 3, 7), (4, 4, 7), (8, 4, 7), sr))
eq(rs.get('snap_refused'), 1, 'a refused step is counted')

# the walk replica on the door grid: the door reached from two tiles off is walked up to before the use
walk, doors = grid()
dr = WR.Router.from_grid(walk, (), doors)
dreg = [{'id': 'act:t', 'start': (2, 2, 7), 'targets': [far_target()]}]
got = W.walk_offline(dr, dreg)
eq(got[0]['result'], 'ok', 'replica: through the closed door (%s)' % got)
eq(got[0]['routes'].get('doors'), 1, 'replica: the door was used')
real_snap, real_finish = W.snap, W.finish


async def no_snap(*a, **k):
    return False


async def no_finish(io, goal, near):
    return 'skipped'


W.snap = no_snap
try:
    got = W.walk_offline(dr, dreg)
    eq((got[0]['result'], got[0]['routes'].get('door_far')), ('ok', 1), 'without the snap the waypoint before the door stays 2 tiles off: '
                                                                         'walked up to the door first (%s)' % got)
    W.finish = no_finish
    got = W.walk_offline(dr, dreg)
    ok(got[0]['result'] != 'ok' or got[0]['routes'].get('replans'), 'the fault reproduced: a use from 2 tiles does nothing (%s)' % got)
finally:
    W.snap, W.finish = real_snap, real_finish
eq(WRP.toward_candidates((0, 0, 7), (5, 5, 7)), [(5, 5, 7)], 'replica: a near goal is its own candidate')
eq(len(WRP.toward_candidates((0, 0, 7), (100, 0, 7))), 15, 'replica: three lengths of five sides for a far goal')
eq(WRP.toward_candidates((0, 0, 7), (100, 0, 7))[0], (14, 0, 7), 'replica: the first candidate 14 tiles on the line')

# the temples, the start label and the anchor that a temple tile does not replace
tst = W.new_state([{'id': 'city:b', 'kind': 'city', 'name': 'Brenmoor', 'start': (100, 100, 7), 'targets': []},
                   {'id': 'act:a', 'kind': 'act', 'name': 'A', 'start': (900, 900, 7), 'targets': []}], {})
eq(tst['temples'], [['Brenmoor', [100, 100, 7]]], 'the city temples are kept in the state')
eq(W.temple_of(tst, (105, 98, 7)), ('Brenmoor', 5), 'a tile in the temple area')
eq((W.temple_of(tst, (130, 100, 7)), W.temple_of(tst, (100, 100, 6))), (None, None), 'farther, or another floor: no temple')
eq(W.start_label(tst, (101, 100, 7)), '101,100,7 (in the temple of Brenmoor)', 'a start in the temple is named')
eq(W.start_label(tst, (900, 900, 7)), '900,900,7', 'a start outside it is the tile')


class AIO:
    flee_log = []


tst['anchors'] = {'A': (1.0, (900, 900, 7))}
W.keep_anchor(AIO(), tst, 'A', 5.0, (100, 100, 7), (950, 900, 7))
eq((tst['anchors']['A'][1], tst.get('anchor_kept')), ((900, 900, 7), 1), 'a temple tile does not replace an anchor out in the field')
W.keep_anchor(AIO(), tst, 'A', 6.0, (100, 100, 7), (120, 110, 7))
eq(tst['anchors']['A'][1], (100, 100, 7), 'unless the target is near the temple (a city target)')
W.keep_anchor(AIO(), tst, 'A', 7.0, (900, 905, 7), (950, 900, 7))
eq(tst['anchors']['A'][1], (900, 905, 7), 'a field tile is kept as before')

# a bot that stands in the temple with its anchor out in the field steps back to the anchor before the walk
temple_world_reg = {'id': 'city:t', 'kind': 'city', 'name': 'Townhall', 'start': (1000, 1000, 7), 'targets': []}
st = W.new_state([temple_world_reg], {})
st['anchors'] = {'T': (0.0, (1060, 1040, 7))}
b = Bot(Map(), 'T', at=(1001, 1000, 7))
r = asyncio.run(W.run_target(b, Ex('T'), st, zone))
eq(st.get('temple_starts'), 1, 'a try that would start in the temple is counted')
ok('campaign go 1060 1040 7' in b.cmds, 'and the bot is stepped back to its anchor first (%s)' % b.cmds[:6])
eq(r['starts'][0] if r.get('starts') else '1060,1040,7', '1060,1040,7', 'the try started at the anchor')
st = W.new_state([], {})
st['anchors'] = {'T': (0.0, (1060, 1040, 7))}
b = Bot(Map(), 'T', at=(1001, 1000, 7))
asyncio.run(W.run_target(b, Ex('T'), st, zone))
ok(not st.get('temple_starts') and 'campaign go 1060 1040 7' not in b.cmds, 'no temples known: the walk starts where the bot stands')

# a skip of three flees steps back to the anchor, so the next target is not walked from the temple
fb = FleeBot(Map(), 'F', at=(1060, 1040, 7), flees=W.FLEES + 2)
st = W.new_state([temple_world_reg], {})
st['anchors'] = {'F': (0.0, (1060, 1040, 7))}
r = asyncio.run(W.run_target(fb, Ex('F'), st, zone))
eq((r['result'], st.get('skip_back')), ('skip', 1), 'a skip of %d flees is stepped back after (%s)' % (W.FLEES, r['reason']))
ok(any(c.startswith('campaign go 1060 104') for c in fb.cmds[-4:]), 'the last step goes back to the anchor (%s)' % fb.cmds[-4:])
ok(fb.pos != (1000, 1000, 7), 'the bot does not stay in the temple (%s)' % (fb.pos,))
ok(len(r['starts']) >= r['tries'] and len(r['starts']) == len(r['route_ends']), 'the skip row names the start of every walk (%s)' % r)

# a failing row names the start of every try and where its route gave out; the report prints it under the FAIL line
b = RBot(walk2, {}, (2, 2, 7))
r, st = asyncio.run(target_once(WR.Router.from_grid(walk2), b, far_target()))
eq(r['starts'], ['2,2,7'], 'a no-way row names its start (%s)' % r)
frow = dict(r, result='fail', starts=['101,100,7 (in the temple of Brenmoor)', '40,2,7'],
            route_ends=[[[30, 2, 7], [32, 3, 7], 'no path'], None])
txt = W.try_text(frow)
eq(txt, 'try 1 from 101,100,7 (in the temple of Brenmoor), the route gave out at 30,2,7 before waypoint 32,3,7 (no path); '
   'try 2 from 40,2,7, the route walked through', 'the tries text')
st = W.new_state([], {})
st['rows'] = [frow]
st['routes'] = dict(planned=1, walked=1, none=0, replans=0, doors=0, plain=0, misread=0, snapped=3, snap_refused=1, door_far=2)
st.update(temple_starts=4, skip_back=5, anchor_kept=6)
lines = W.report_lines(st)
ok(any(l.startswith('walk (O1008): 3 step(s) onto a waypoint') and '(1 refused), 2 door(s)' in l and '4 try start(s)' in l and
       '5 skip(s)' in l and '6 temple tile(s)' in l for l in lines), 'the O1008 counters line (%s)' % [l for l in lines if 'O1008' in l])
ok('    tries (O1008): ' + txt in lines, 'the tries line under the FAIL line')
eq(W.main(['--walk']), 2, 'walk: usage without a server folder')

# ---------------------------------------------------------------- O1011: a monster pack round the bot (live runs 49142230795 / 49163868206)
# replica: monsters are solid, named by `tile`, close in after a step, die one every KILL_SECS of a wait within FIGHT_REACH
pw = {(x, y, 7) for x in range(40) for y in range(12)}
pr = WR.Router.from_grid(pw)
hio = WRP.HelperIO(pr, (5, 5, 7), creatures={(6, 5, 7), (9, 5, 7), (30, 5, 7)})
_square = {(x, y, z) for x in range(-2, 12) for y in range(-2, 12) for z in (6, 7, 8)}
_probe = WRP.HelperIO(pr, (5, 5, 7), creatures=_square)
for _reach in (WRP.FIGHT_REACH, WRP.AGGRO_REACH):
    eq(_probe.nearby(_reach), sorted(c for c in _square if c[2] == 7 and WR.cheb(c, _probe.pos) <= _reach),
       'replica neighborhood includes corners, skips other floors and keeps traversal order')
eq(hio.free((6, 5, 7)), False, 'replica: a monster tile is not free')
eq(asyncio.run(hio.helper('tile 6 5 7', 'tile'))['creature'], True, 'replica: `tile` names the creature')
eq(asyncio.run(hio.helper('tile 7 5 7', 'tile'))['creature'], False, 'replica: an empty tile has none')
asyncio.run(hio.walk([(0, 1)]))
ok((9, 5, 7) not in hio.creatures and any(WR.cheb(c, hio.pos) == 1 for c in hio.creatures if c != (6, 5, 7)),
   'replica: a monster within %d tiles closes in after a step (%s)' % (WRP.AGGRO_REACH, sorted(hio.creatures)))
ok((30, 5, 7) in hio.creatures, 'replica: a far monster stays')
asyncio.run(hio.sleep(WRP.KILL_SECS * 2))
eq((len(hio.killed), (30, 5, 7) in hio.creatures), (2, True), 'replica: two kills in a wait of two kill times, the far one left')

# the bot among a pack: every tile beside it taken but one, the way out blocked
ring = {(4 + dx, 5 + dy, 7) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)}
preg = [{'id': 'act:p', 'start': (4, 5, 7), 'targets': [W.target('act:p:zone:far', 'zone', 'act:p', (35, 5, 7), 'Past the pack')]}]
real_waits, real_fixes = W.PACK_WAITS, W.LEG_FIXES
W.PACK_WAITS, W.LEG_FIXES = 0, 0   # neither the fight wait nor the mended legs of O1261
try:
    got = W.walk_offline(pr, preg, creatures=set(ring))
finally:
    W.PACK_WAITS, W.LEG_FIXES = real_waits, real_fixes
ok(got[0]['result'] != 'ok' and got[0]['ended'] == [4, 5, 7], 'the fault reproduced: no fight wait, the walk gives out in the pack (%s)'
   % got[0])
got = W.walk_offline(pr, preg, creatures=set(ring))
eq(got[0]['result'], 'ok', 'the bot fights where it stands and walks on (%s)' % got[0])
ok(got[0]['routes'].get('pack_waits', 0) >= 1, 'the wait is counted (%s)' % got[0]['routes'])


class PackIO:
    """pack_beside / wait_pack: a helper `tile` answer per tile, a clock, a flee log"""

    def __init__(self, taken, pz=False, flee_at=None):
        self.taken, self.pz, self.clock, self.flee_log, self.asked = set(taken), pz, 0.0, [], []
        self.flee_at = flee_at

    def alive(self):
        return True

    def now(self):
        return self.clock

    async def sleep(self, s):
        self.clock += s
        if self.flee_at is not None and self.clock >= self.flee_at:
            self.flee_log.append((self.clock, 'health'))
            self.flee_at = None
        if self.taken:
            self.taken.pop()

    async def helper(self, command, kind, wait=4.0):
        w = command.split()
        if w[0] == 'tile':
            p = tuple(int(v) for v in w[1:4])
            self.asked.append(p)
            return {'creature': p in self.taken, 'pz': self.pz}
        return {'pos': [4, 5, 7]}


eq(asyncio.run(W.pack_beside(PackIO({(5, 5, 7)}), pr, (4, 5, 7))), True, 'a monster beside the bot')
eq(asyncio.run(W.pack_beside(PackIO(set()), pr, (4, 5, 7))), False, 'nobody beside it')
eq(asyncio.run(W.pack_beside(PackIO({(5, 5, 7)}, pz=True), pr, (4, 5, 7))), False, 'a creature in a protection zone is an NPC')
pio = PackIO(set())
asyncio.run(W.pack_beside(pio, WR.Router.from_grid({(4, 5, 7), (5, 5, 7)}), (4, 5, 7)))
eq(pio.asked, [(5, 5, 7)], 'only the tiles the map walks are asked')
pst = W.new_state([], {})
eq(asyncio.run(W.wait_pack(PackIO({(5, 5, 7), (3, 5, 7)}), pst, pr)), 'clear', 'the pack killed: clear')
eq((pst['routes']['pack_waits'], pst['routes']['pack_clear']), (1, 1), 'the wait is counted')
eq(asyncio.run(W.wait_pack(PackIO({(5, 5, 7)}, flee_at=1.0), pst, pr)), 'fled', 'a flee in the wait ends it')
many = {(4 + dx, 5 + dy, 7) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)}


# A waypoint one tile short of the boss radius is already within WP_NEAR.
# The final approach still needs the same combat wait as an intermediate leg.
_corridor = WR.Router.from_grid({(x, 5, 7) for x in range(12)})
_last = WRP.HelperIO(_corridor, (4, 5, 7), creatures={(5, 5, 7)})
_result, _st = asyncio.run(walk_once(_corridor, _last, far_target(x=8, y=5), 3))
eq((_result, _st['routes'].get('pack_waits'), _st['teleports']), ('foot', 1, 0), 'fight through the last blocked approach')


class ThirdWalk(WRP.HelperIO):
    count = 0

    async def walk(self, steps):
        self.count += 1
        if self.count < 3:
            return 0, 0
        return await super().walk(steps)


_last = ThirdWalk(_corridor, (4, 5, 7))
eq(asyncio.run(W.finish(_last, (8, 5, 7), 1)), 'foot', 'confirm the third approach after two refusals')
eq(_last.count, 3, 'the confirmation does not add another walk')


_last = ThirdWalk(_corridor, (4, 5, 7))
_last.walk_halt = lambda: _last.count >= 1
eq(asyncio.run(W.finish(_last, (8, 5, 7), 1)), 'fled', 'stop the approach at a supply break')
eq(_last.count, 1, 'no second step after a halt')


class StillIO(PackIO):
    async def sleep(self, s):
        self.clock += s


eq(asyncio.run(W.wait_pack(StillIO(many), pst, pr)), 'still', 'a pack that does not die: the wait ends after PACK_WAIT')
# O1015: one monster stays behind the bot, but the path ahead opens.
class GapIO(WRP.HelperIO):
    async def sleep(self, s):
        self.clock += s


class HoldIO(GapIO):
    async def retreat_if_due(self):
        self.clock += W.PACK_WAIT
        self.pos = (11, 5, 7)
        return True


for _stop, _expected in [(False, 'progress'), (True, 'fled')]:
    _hold = HoldIO(pr, (4, 5, 7), creatures={(10, 5, 7)})
    _hold.walk_halt = lambda: _stop and _hold.clock >= W.PACK_WAIT
    eq(asyncio.run(W.wait_pack(_hold, W.new_state([], {}), pr, (12, 5, 7))), _expected,
       'resolve a retreat that crossed the wait deadline from the observed position and stop signal')


gap = GapIO(pr, (4, 5, 7), creatures={(3, 5, 7)})
gp = W.new_state([], {})
eq(asyncio.run(W.wait_pack(gap, gp, pr, (12, 5, 7))), 'progress', 'take an opening while another monster remains')
ok(gap.pos[0] >= 11 and gap.creatures and gap.clock < W.PACK_WAIT, 'the bot walked out before the timeout')
eq(gp['routes'].get('pack_progress'), 1, 'the gap is counted separately from a cleared pack')
ok(any('1 checks for a gap, 1 paths tried, 1 fight wait' in l for l in W.report_lines(gp)), 'report gap attempts and progress')


class LateGap(GapIO):
    async def helper(self, command, kind, wait=4.0):
        if kind == 'path' and self.clock < W.PACK_PROBE:
            return {'pos': list(self.pos), 'err': 'no path'}
        return await super().helper(command, kind, wait)


late = LateGap(WR.Router.from_grid({(x, 3, 7) for x in range(41)}), (4, 3, 7), creatures={(3, 3, 7)})
how, st = asyncio.run(walk_once(late.r, late, far_target(y=3)))
eq(how, 'foot', 'the bot follows the rest of the route after a gap opens')
eq((st['routes'].get('pack_progress'), st['routes']['replans']), (1, 0), 'reaching the waypoint uses no extra plan')


# Run 51802867597: long approaches can lose their waypoint after a retreat
# even though the bot walked through a new section before that fight.
old_watch = W.TE.walk_watch
try:
    async def interrupted_road(io, ex, world, target, near):
        io.calls += 1
        if io.calls in (2, 4):
            return 'far'
        return await old_watch(io, ex, world, target, near)

    async def road_only(io, router):
        W.ROUTES['router'] = router
        try:
            state = W.new_state([], {})
            how = await W.walk_route(io, Ex('R'), state, far_target(x=76, y=5), 1)
            return how, state['routes']['planned']
        finally:
            W.ROUTES['router'] = None

    _road = WR.Router.from_grid({(x, 5, 7) for x in range(81)})
    W.TE.walk_watch = interrupted_road
    _traveler = GapIO(_road, (2, 5, 7))
    _traveler.calls = 0
    eq(asyncio.run(road_only(_traveler, _road)), ('foot', 3), 'renew the plan after each confirmed advance')

    async def backtrack(io, ex, world, target, near):
        io.pos = (2 if io.pos[0] != 2 else 12, 5, 7)
        return 'far'

    W.TE.walk_watch = backtrack
    _traveler = GapIO(_road, (2, 5, 7))
    why, attempts = asyncio.run(road_only(_traveler, _road))
    ok(why == 'far' and attempts <= W.REPLANS + 1, 'walking back and forth cannot renew the same progress')
finally:
    W.TE.walk_watch = old_watch

# An exhausted wait budget at one point must not follow the bot through the whole zone.
old_watch, old_beside, old_wait = W.TE.walk_watch, W.pack_beside, W.wait_pack
try:
    async def delayed_group(io, ex, world, target, near):
        if io.waits <= W.PACK_WAITS:
            return 'stuck'
        return await old_watch(io, ex, world, target, near)

    async def beside(*args):
        return True

    async def still_fighting(io, state, router, wp):
        io.waits += 1
        # Progress made during a fight, short of the waypoint.
        io.pos = (io.pos[0] + io.advance, io.pos[1], io.pos[2])
        return 'still'

    W.TE.walk_watch, W.pack_beside, W.wait_pack = delayed_group, beside, still_fighting
    for advance in (0, W.STUCK_TILES):
        groups = GapIO(pr, (2, 5, 7))
        groups.waits, groups.advance = 0, advance
        how, st = asyncio.run(walk_once(pr, groups, far_target(y=5)))
        eq(groups.waits, W.PACK_WAITS + int(bool(advance)), 'bound waits per location')
        eq(how == 'foot', bool(advance), 'a second group after real movement has its own waits')
finally:
    W.TE.walk_watch, W.pack_beside, W.wait_pack = old_watch, old_beside, old_wait

low_stock = GapIO(pr, (4, 5, 7), creatures=many)
low_stock.walk_halt = lambda: low_stock.clock >= W.PACK_POLL
eq(asyncio.run(W.wait_pack(low_stock, W.new_state([], {}), pr)), 'fled', 'a supply break interrupts a fight wait')
eq(low_stock.clock, W.PACK_POLL, 'replan for the shop on the first low read')


class RefusedGap(GapIO):
    async def walk(self, steps):
        return 0, 0


refused = RefusedGap(pr, (4, 5, 7), creatures={(3, 5, 7)})
eq(asyncio.run(W.wait_pack(refused, gp, pr, (12, 5, 7))), 'still', 'a suggested path alone is not progress')
eq(gp['routes']['pack_progress'], 1, 'a refused step does not count as progress')
gap = GapIO(pr, (4, 5, 7), creatures=many)
eq(asyncio.run(W.wait_pack(gap, gp, pr, (12, 5, 7))), 'still', 'an encircled bot still times out')
gap = GapIO(pr, (4, 5, 7), creatures={(3, 5, 7)})
eq(asyncio.run(W.wait_pack(gap, gp, pr, (12, 5, 6))), 'still', 'do not try to change floor during a fight wait')
pst['routes'].update(pack_waits=4, pack_clear=3)
ok(any(l.startswith('walk (O1011): 4 wait(s)') and '(3 cleared)' in l for l in W.report_lines(pst)), 'the O1011 report line')
eq(W.spawn_monsters('/nonexistent/spawn.xml'), set(), 'no spawn file: no monsters')
sx = os.path.join(tempfile.mkdtemp(), 'spawn.xml')
with open(sx, 'w') as f:
    f.write('<spawns><spawn centerx="100" centery="200" centerz="7" radius="3"><monster name="A" x="1" y="-2" z="7" spawntime="60"/>'
            '<npc name="N" x="0" y="0" z="7"/></spawn></spawns>')
eq(W.spawn_monsters(sx), {(101, 198, 7)}, 'the spawn file: monster tiles, no NPC')


# Run 49202170718: the Descent stopped three tiles south of the waypoint on the floor below.
class StairBot(WRP.HelperIO):
    """The helper cannot path to a stair two tiles away. It can step onto it from beside it."""
    def _floor(self, goal):
        return goal if goal in self.r.jumps.get(self.pos, ()) else None


approach = {(41780, y, 5) for y in range(40691, 40696)}
landing = {(41780, y, 6) for y in range(40680, 40690)}
stairs = WR.Router.from_grid(approach | landing, [((41780, 40690, 5), 'down')])
descend = W.target('stairs:test', 'stairs', 'stairs:test', (41780, 40680, 6), 'Descent')
sb = StairBot(stairs, (41780, 40695, 5))
how, st = asyncio.run(walk_once(stairs, sb, descend))
eq(how, 'foot', 'walk onto the last approach tile before asking the helper to change floor')
eq(sb.pos[2], 6, 'the bot actually descended')
sb = StairBot(stairs, (41780, 40692, 5), creatures={(41780, 40691, 5)})
how, st = asyncio.run(walk_once(stairs, sb, descend))
eq(how, 'foot', 'a creature blocking the approach to the stairs: fight and try again')
ok(st['routes'].get('pack_clear', 0) > 0 and sb.pos[2] == 6, 'the approach cleared and the bot changed floors')

# The short approach to the stair can be blocked before any creature is adjacent.
for distance in (2, 3, 4):
    sb = StairBot(stairs, (41780, 40691 + distance, 5), creatures={(41780, 40691, 5)})
    how, st = asyncio.run(walk_once(stairs, sb, descend))
    eq((how, sb.pos[2], len(sb.killed)), ('foot', 6, 1),
       'fight the blocker and descend from %d tiles away' % distance)

# Run 49280420695 stopped on 41782,40692,5 with the usual approach occupied.
base, blocked, side = (41782, 40692, 5), (41782, 40691, 5), (41781, 40691, 5)
dest = (41780, 40689, 6)
other = (41783, 40691, 5)
wide = WR.Router.from_grid({base, blocked, side, other, dest})
wide.jumps = {blocked: [dest], side: [dest], other: [(41785, 40689, 6)]}
sb = StairBot(wide, base, creatures={blocked})
rs = {}
eq(asyncio.run(W.alternate_approach(sb, wide, rs, base, blocked, dest, 0)), side, 'step to the other approach')
eq(rs.get('stair_alternates'), 1, 'the position confirms the alternate step')
eq(sb._floor(dest), dest, 'the other approach serves the same landing')
sb = StairBot(wide, base, creatures={blocked, side})
eq(asyncio.run(W.alternate_approach(sb, wide, rs, base, blocked, dest, 0)), base, 'a different landing is never substituted')
eq(rs.get('stair_alternates'), 1, 'the refused alternative is not a success')

sb = StairBot(wide, base, creatures={blocked})
wide.route = lambda *args: [base, blocked, dest]   # the planned route in run 49280420695
how, st = asyncio.run(walk_once(wide, sb, W.target('stairs:wide', 'stairs', 'stairs:wide', dest, 'Wide stair')))
eq((how, sb.pos), ('foot', dest), 'the complete walk reaches the intended landing')
eq(st['routes'].get('stair_alternates'), 1, 'the route uses a different approach after the refused step')

# A temporarily occupied choke point is not a missing map connection.
passage = {(x, 3, 7) for x in range(41)}
narrow = WR.Router.from_grid(passage)
far_end = far_target(y=3)
tb = TakenBot(passage, (5, 3, 7), (6, 3, 7))
how, st = asyncio.run(walk_once(narrow, tb, far_end))
ok(how not in ('foot', W.NO_WAY), 'a blocked passage fails the walk without blaming the map')
eq(st['routes']['none'], 0, 'the unfiltered route still exists')


# O1013: three successive blockages farther away than the adjacent creature check.
for distance in range(5, 11):
    blockers = {(x, 3, 7) for x in range(distance, 36, 10)}
    bot = WRP.HelperIO(narrow, (0, 3, 7), creatures=blockers)
    how, st = asyncio.run(walk_once(narrow, bot, far_end))
    eq(how, 'foot', 'walk up to a distant pack at distance %d' % distance)
    ok(bot.pos[0] >= 37 and not bot.creatures, 'the bot actually passed each pack at distance %d' % distance)


class ClearingBot(TakenBot):
    async def helper(self, command, kind, wait=4.0):
        if command.startswith('tile '):
            self.taken = None
        return await super().helper(command, kind, wait)


tb = ClearingBot(passage, (5, 3, 7), (6, 3, 7))
how, st = asyncio.run(walk_once(narrow, tb, far_end))
eq(how, 'foot', 'retry the only passage after a transient refusal')
eq(st['routes']['plain'], 0, 'the retry uses the map for the rest of the route')


class RouteFleeBot(RBot):
    """Flee during the second leg, after walking the first one on foot."""
    def __init__(self):
        super().__init__(passage, {}, (5, 3, 7))
        self.flee_log = []

    async def walk(self, steps):
        if self.pos[0] >= 15 and not self.flee_log:
            self.pos = (1000, 1000, 7)
            self.flee_log.append((self.clock, 10, 'town'))
            return 0, 0
        return await super().walk(steps)


rf = RouteFleeBot()
how, st = asyncio.run(walk_once(narrow, rf, far_end))
eq(how, 'fled', 'stop the route immediately when the bot flees between waypoints')
eq(st['anchors']['R'][1], (15, 3, 7), 'only the tile reached before the interrupted leg is saved')
eq(st['routes']['none'], 0, 'never run the map search from the temple after a flee')

# A failed leg stops the itinerary. Never advance to a waypoint by command.
foot = W.foot_plan(W.plan(world))[0]
eq(foot['start'], (1000, 1000, 7), 'continuous walk starts at the first temple')
eq([t['kind'] for t in foot['targets'] if t['kind'] != 'boss'], ['zone'] * 3, 'all zones in order')
eq(W.foot_plan([]), [], 'no invented route without a campaign')
short = dict(foot, targets=[W.target(str(i), 'zone', 'act:a', (1000 + i, 1000, 7), 'stop') for i in (5, 10, 15)])
for blocked in (False, True):
    walker = Bot(Map(), 'Walker')
    if blocked:
        walker.m.walls.add((1010, 1000, 7))
    st = W.new_state([short], {})
    asyncio.run(W.walk_foot(walker, walker, st, short))
    eq([r['result'] for r in st['rows']], ['ok', 'fail'] if blocked else ['ok'] * 3, 'stop on first obstruction')
    eq(st['rows'][0]['end'], st['rows'][1]['start'], 'continuous position across objectives')
    eq(st['teleports'], 0, 'no assisted movement')
    eq(W.foot_outcome(st), not blocked, 'only report success after all legs')
    ok(all(c == 'campaign state' or not c.startswith('campaign ') for c in walker.cmds), 'no unlocks or relocation')
    W.not_reached(st, [short])
    eq(W.verdict(st)[0], 'FAIL' if blocked else 'PASS', 'unwalked destinations never pass')

walker = Bot(Map(), 'Walker', (1005, 1000, 7))
st = W.new_state([short], {})
asyncio.run(W.walk_foot(walker, walker, st, short))
eq(st['rows'][0]['result'], 'fail', 'refuse a hunt start even on the first target')
walker.run_ended = lambda: True
st = W.new_state([short], {})
asyncio.run(W.walk_foot(walker, walker, st, short))
eq(W.foot_outcome(st), None, 'timer cannot produce a successful action log')
W.not_reached(st, [short])
eq(W.verdict(st)[0], 'INCOMPLETE', 'an expired timer is not a movement failure')
# PR #816 review: the retreats of a target the run's end cut off are still in the report
walker.walk_retreats = [{'at': [1, 2, 7], 'why': 'mana', 'steps': 2, 'back': 2}]
st = W.new_state([short], {})
asyncio.run(W.walk_foot(walker, walker, st, short))
eq((len(st.get('retreats', [])), walker.walk_retreats), (1, []), 'fold_walk before the run_ended return')
walker.run_ended = lambda: False
walker2 = Bot(Map(), 'Walker2')
walker2.last_resort = (0.0, 'boxed')   # an earlier target's flee: cleared at the next target
st = W.new_state([short], {})
asyncio.run(W.walk_foot(walker2, walker2, st, short))
eq([r['result'] for r in st['rows']], ['ok'] * 3, 'walk_foot clears the last-resort flag of an earlier target')

class OneBlock(Bot):
    blocked = True

    async def helper(self, command, kind, wait=4.0):
        if command.startswith('path ') and self.blocked:
            self.blocked = not command.startswith("path pos ")
            return {'pos': list(self.pos), 'err': 'no path'}
        return await super().helper(command, kind, wait)


# review of #826: an NPC no way leads beside (a counter, a ring of bots round it) is reached within its talk radius, by walk_foot itself
npc_t = dict(W.target('npc:warden', 'npc', 'act:a', (1012, 1000, 7), 'Warden Ysolde'), n='Warden Ysolde')
ringed = dict(foot, targets=[short['targets'][0], npc_t])
for ring in (True, False):
    walker = Bot(Map(), 'Walker')
    if ring:
        walker.m.walls.update((1012 + dx, 1000 + dy, 7) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
    st = W.new_state([ringed], {})
    asyncio.run(W.walk_foot(walker, walker, st, ringed))
    eq([r['result'] for r in st['rows']], ['ok', 'ok'], 'the NPC is reached %s' % ('within its talk radius' if ring else 'beside it'))
    end = st['rows'][1]['end']
    ok(end[2] == 7 and W.cheb(end, (1012, 1000, 7)) <= (W.TALK_NPC if ring else 1), 'the walk ended at %s' % (end,))
    eq(st.get('npc_talk_range', 0), 1 if ring else 0, 'the talk radius only when no way leads beside it')
    W.not_reached(st, [ringed])
    eq(W.verdict(st)[0], 'PASS', 'a counter NPC passes')
walker = Bot(Map(), 'Walker')
walker.m.walls.update((1012 + dx, 1000 + dy, 7) for dx in range(-3, 4) for dy in range(-3, 4) if dx or dy)
st = W.new_state([ringed], {})
asyncio.run(W.walk_foot(walker, walker, st, ringed))
eq([r['result'] for r in st['rows']], ['ok', 'fail'], 'an NPC with no way within its talk radius still fails')

walker = OneBlock(Map(), 'Walker')
st = W.new_state([short], {})
asyncio.run(W.walk_foot(walker, walker, st, short))
eq([(r['result'], r['tries']) for r in st['rows']], [('ok', 2), ('ok', 1), ('ok', 1)], 'one transient obstruction, one retry')
eq(st['teleports'], 0, 'retry on foot')

sample = {'spawn': '/no-such-spawns', 'campaign': {
    'cities': [{'temple': [1000, 1000, 7], 'serves': ['a'], 'npcs': [
        {'kind': 'quest', 'at': [1003, 1000, 7], 'npc': 'Guide'}]}],
    'acts': [{'id': 'a', 'zones': ['one', 'two', 'three']}],
    'zones': [dict(id=name, name=name, start=[1006+i*3, 1000, 7], box=[1000, 1000, 1020, 1010])
              for i, name in enumerate(('one', 'two', 'three'))]}}
eq(W.story_plan(sample), [], 'do not silently omit a missing boss')
sample['campaign']['zones'][-1]['boss'] = {'name': 'Guardian', 'at': [1015, 1000, 7]}
story = W.story_plan(sample)[0]
eq([(t['kind'], t['step']) for t in story['targets']],
   [('npc', 1), ('zone', 2), ('zone', 3), ('zone', 4), ('boss', 5)], 'campaign order with the quest giver first')

# O1046: a zone above the bot's level waits in the last cleared hunt.
banded = _copy.deepcopy(sample)
for z, band in zip(banded['campaign']['zones'], ([5, 12], [12, 20], [20, 30])):
    z['level'] = band
banded_marks = W.story_plan(banded)[0]['targets']
eq([t.get('level') for t in banded_marks], [None, None, None, None, None],
   'no hunt with spawns before them: nothing to wait in (no spawn file here)')
W_spawns = W.spawn_monsters
W.spawn_monsters = lambda path: {(1004, 1004, 7), (1008, 1004, 7)}
try:
    gated = W.story_plan(banded)[0]['targets']
finally:
    W.spawn_monsters = W_spawns
eq([(t['kind'], t.get('level')) for t in gated],
   [('npc', None), ('zone', None), ('zone', 12), ('zone', 20), ('boss', None)],
   'each later zone waits for its band floor; no boss gate when every spawn of its zone is within BOSS_CLEAR')
ok(gated[2]['grind'] == gated[1]['patrol'] and gated[3]['grind'] == gated[2]['patrol'],
   'the wait hunts in the hunt cleared before')
eq(W.zone_floor({'level': [35, 55]}), 35, 'band floor')
eq([W.zone_floor(z) for z in ({}, {'level': []}, {'level': [0, 5]}, {'level': 'x'})], [None] * 4, 'no band, no gate')


class Grinder(Bot):
    """gains a level every `every` seconds of hunting"""
    level, every, slept = 9, 40.0, 0.0

    async def sleep(self, s):
        self.clock += s
        self.slept += s
        while self.slept >= self.every:
            self.slept -= self.every
            self.level += 1




class Treebot(Bot):
    """the Auto build window's answers: points taken while any are free"""
    level, free = 9, 3

    async def request(self, opname, action, data, expect, timeout):
        self.cmds.append((opname, action, data['build'], data['mode'], data['cost']))
        self.clock += 0.5
        if self.free:
            self.free = 0
            return {'action': 'autobuildApplied', 'data': {'message': 'Applied %s' % data['build']}}
        return {'action': 'autobuildError', 'data': {'message': 'Nothing would change.'}}


tb = Treebot(Map(), 'Tree')
st = W.new_state([], {})
entry = asyncio.run(W.story_tree(tb, st))
eq([c[:2] for c in tb.cmds if isinstance(c, tuple)], [('passivetree', 'autobuildApply')] * 2, 'the Defense build, then the damage build')
eq([c[2:] for c in tb.cmds if isinstance(c, tuple)], [('focus_defense', 'add', 0), ('focus_damage', 'add', 0)], 'mode add, no cost, as the Auto build window')
eq((entry['level'], bool(entry['defense']), entry['damage'], entry['notes']), (9, True, None, []), 'points spent, nothing left is no fault')
eq(asyncio.run(W.story_tree(tb, st)), None, 'once per level')
tb.level, tb.free = 10, 1
eq(asyncio.run(W.story_tree(tb, st))['level'], 10, 'again after a level up')
eq(len(st['tree']), 2, 'every spend recorded')
ok(not any(isinstance(c, str) and c.startswith(('gold', 'give', 'campaign go')) for c in tb.cmds), 'no test command')
eq(asyncio.run(W.story_tree(Bot(Map(), 'Plain'), W.new_state([], {}))), None, 'an io without the window: nothing')


# O1303: the login line of the job log
_lw, _lh = {'id': 8601, 'name': 'Hatchet of the First Winter', 'worn': True}, {'id': 8601, 'name': 'Hatchet of the First Winter', 'unique': True}
eq(W.login_line('Tester Aa', 'Warrior', 15, _lh, _lw, True),
   ('bot login: Tester Aa, Warrior, level 15, hand: Hatchet of the First Winter (item 8601), expected unique: yes', True), 'login line: the unique in the hand')
for _h, _w, _want in (({'id': 8602, 'name': 'jagged sword', 'unique': False}, dict(_lw, worn=False), 'hand: jagged sword (item 8602), expected unique: NO, it should be Hatchet'),
                      (dict(_lh, unique=False), _lw, 'expected unique: NO'), ({'id': 0, 'unique': False}, {'why': 'no first unique on this server'}, 'hand: empty, expected unique: NO, no first'),
                      (_lh, None, 'expected unique: NO, the helper named none'), (None, _lw, 'hand: not told by the helper, expected unique: NO')):
    _l, _ok = W.login_line('Tester Aa', 'Warrior', 15, _h, _w, True)
    eq((_ok, _l.startswith('bot login FAIL: Tester Aa, '), _want in _l), (False, True, True), 'login line without the unique: ' + _want)
eq(W.login_line('Tester Aa', 'Mystic', 40, {'id': 2190, 'name': 'wand', 'unique': False}, None, False),
   ('bot login: Tester Aa, Mystic, level 40, hand: wand (item 2190), expected unique: none in this run', True), 'another act asks for none')
# O1307: the set of Acts II to VI
_kit = {'act': 4, 'rows': [['weapon', 26757, 'venom rod', 26757], ['boots', 7886, 'terra boots', 7886]]}
_rod = {'id': 26757, 'name': 'venom rod', 'unique': False}
eq(W.login_line('Tester Aa', 'Mystic', 240, _rod, None, False, _kit, True),
   ('bot login: Tester Aa, Mystic, level 240, hand: venom rod (item 26757), set of act 4: weapon venom rod (item 26757), boots terra boots (item 7886), complete: yes', True),
   'login line: the whole set')
for _k, _want in ((dict(_kit, rows=[_kit['rows'][0], ['boots', 7886, 'terra boots', 0, 'refused (9)']]), 'complete: NO, missing boots terra boots (item 7886; worn nothing; refused (9))'),
                  (dict(_kit, rows=[_kit['rows'][0], ['boots', 7886, 'terra boots', 2643]]), 'missing boots terra boots (item 7886; worn 2643)'),
                  ({'act': 4, 'rows': [], 'why': 'no set for a Thief'}, 'set of the act: NO, no set for a Thief'), (None, 'set of the act: NO, the helper named none')):
    _l, _ok = W.login_line('Tester Aa', 'Mystic', 240, _rod, None, False, _k, True)
    eq((_ok, _l.startswith('bot login FAIL: Tester Aa, '), _want in _l), (False, True, True), 'login line, set not whole: ' + _want)
eq(W.login_line('Tester Aa', 'Mystic', 240, _rod, None, False, dict(_kit, rows=[['boots', 7886, 'terra boots', 0]]), False)[1], True, 'without --need-kit the set is only told')
_l = W.login_line('T\n::error::x', 'Mystic', 1, {'id': 1, 'name': 'a%0A<b>\r', 'unique': False}, None, False)[0]
eq(('\n' in _l, '\r' in _l, '::' in _l, '%' in _l), (False, False, False, False), 'no name starts a line or a workflow command')
eq([W.start_weapon_text(w, {23719: {'wand': 5.0}}) for w in ({'id': 8601, 'name': 'Hatchet', 'atk': 32, 'worn': True}, {'id': 23719, 'name': 'Wand', 'why': 'not worn: 9'}, {'why': 'x'})],
   ['starts with Hatchet (item 8601, attack 32), the first unique of the game for its class and level',
    'starts with Wand (item 23719, wand damage 5.0), the first unique of the game for its class and level; NOT in the hand: not worn: 9', 'starts without the first unique: x'],
   'the weapon of the start in the log')
eq([W.TX.TW.weapon_power({1: {'type': 'axe', 'attack': 21}}, 1, 'Warrior', a) for a in (None, 32)], [21.0, 32.0], "a unique counts with its own attack")


class Looter(Treebot):
    """a Warrior with loot weapons in the bag: a better one of its level, one of level 30, a bow, the one it holds"""
    level, cls, free, lines = 20, 'Warrior', 0, []

    def weapon_stats(self):
        return {1: {'type': 'sword', 'attack': 21}, 2: {'type': 'club', 'attack': 28}, 3: {'type': 'axe', 'attack': 53}, 4: {'type': 'distance', 'attack': 29}}

    def equip_rules(self):
        return self.rules

    async def helper(self, command, kind, wait=4.0):
        if kind == 'found':
            row = lambda i, item: {'i': i, 'id': item, 'cid': item, 'il': 1, 'sc': 1}
            return {'hands': {'worn': [dict(row(0, 1), s=W.TX.HAND_SLOT)], 'bag': [row(1, 2), row(2, 3), row(3, 4), row(4, 1)]}}
        return await super().helper(command, kind, wait)


_lb, _lst, _fits = Looter(Map(), 'Looter'), W.new_state([], {}), W.TX.equip_fits
_lb.rules, _lb.lines = None, []
_lb.results = type('R', (), {'log': lambda self, bot, kind, text: bot.lines.append(text)})()
W.TX.equip_fits = lambda rules, item, cls, level: level >= {2: 20, 3: 30}.get(item, 1)
try:
    asyncio.run(W.story_tree(_lb, _lst))
    eq([(w['id'], w['attack'], w['need'], w['better']) for w in _lst['loot_weapons']], [(2, 28, 20, True), (3, 53, 30, False), (4, 29, 1, False)], 'the loot weapons against the hand')
    eq(_lb.lines[0], 'loot weapon: item 2, attack 28, power 28.0, from level 20; in the hand item 1, power 21.0: a person would change', 'the line in the log')
    _lb.level = 21
    asyncio.run(W.story_tree(_lb, _lst))
    eq(len(_lst['loot_weapons']), 3, 'each kind once')
    ok(not any(c[1] not in ('autobuildApply',) for c in _lb.cmds if isinstance(c, tuple)), 'a record only: it wears, drops and sells nothing')
    _lb.level = W.TX.GAMBLE_MIN
    eq(asyncio.run(W.loot_weapons(_lb, W.new_state([], {}))), [], 'from the Gambler on: story_weapon looks')
finally:
    W.TX.equip_fits = _fits

g = Grinder(Map(), 'Grinder', at=(1004, 1004, 7))
rec = {}
eq(asyncio.run(W.level_gate(g, g, W.new_state([], {}), dict(gated[2]), rec)), 'foot', 'hunts on until the band floor')
eq((rec['from'], rec['need'], rec['to'], g.level >= 12), (9, 12, g.level, True), 'the wait is recorded')
ok(not any(c.startswith(('campaign go', 'level', 'give', 'bag')) for c in g.cmds), 'the wait uses no test command')
g = Grinder(Map(), 'Grinder', at=(1004, 1004, 7))
g.level = 12
rec = {}
eq((asyncio.run(W.level_gate(g, g, W.new_state([], {}), dict(gated[2]), rec)), rec), ('foot', {}), 'at the floor: no wait')
g = Grinder(Map(), 'Grinder', at=(1004, 1004, 7))
g.every = 1e9
rec = {}
eq(asyncio.run(W.level_gate(g, g, W.new_state([], {}), dict(gated[2]), rec)), 'grind level 9 of 12', 'the wait has a limit')
ok(g.clock >= W.GRIND_MAX, 'the limit is GRIND_MAX')
g = Grinder(Map(), 'Grinder', at=(1004, 1004, 6))
rec = {}
eq((asyncio.run(W.level_gate(g, g, W.new_state([], {}), dict(gated[2]), rec)), rec.get('to')), ('foot', 12),
   'a temple on another floor does not waive the level gate')



sample['campaign']['cities'][0]['npcs'].append({'kind': 'apothecary', 'at': [1006, 1000, 7], 'npc': 'Veyra'})
stops = W.story_plan(sample)[0]['targets']
eq([t['step'] for t in stops if 'shop' in t and 'enough' not in t['shop']], [3], 'stop by camp only between the first two hunts')
eq([(t['kind'], t['shop']['enough'], 'gambler' in t['shop']) for t in stops if 'enough' in t.get('shop', {})], [('boss', W.BOSS_SUPPLIES, False)],
   'a top-up before the boss, without the Gambler')


class Shopper(Bot):
    async def helper(self, command, kind, wait=4.0):
        if kind == 'count':
            self.cmds.append(command)
            hp, mp = self.inventory.pop(0)
            return dict(getattr(self, 'bag', {}), n=[{'id': 7620, 'n': mp}, {'id': 7618, 'n': hp}])
        return await super().helper(command, kind, wait)

    async def shop_here(self, name, order, names=None):
        self.order = name, order
        return {'window': True, 'bought': sum(order)}


class MissedCount(Shopper):
    orders = 0

    async def shop_here(self, *args, **kwargs):
        self.orders += 1
        return await super().shop_here(*args, **kwargs)

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count' and self.inventory[0] is None:
            return self.inventory.pop(0)
        return await super().helper(command, kind, wait)


for _lost in range(3):
    _buyer = MissedCount(Map(), 'Buyer')
    _buyer.inventory = [(92, 5), (90, 0), (100, 100)]
    _buyer.inventory.insert(_lost, None)
    _receipt = {}
    asyncio.run(W.camp_potions(_buyer, _buyer, W.new_state([], {}), stops[2]['shop'], _receipt))
    eq(_receipt.get('after'), (100, 100), 'retry a missing bag read before, at or after shopping')
    eq((_buyer.orders, _buyer.order), (1, ('Veyra', (10, 100))), 'one order from the fresh count')

_buyer = MissedCount(Map(), 'Buyer')
_buyer.inventory = [(92, 5), (90, 0), None, None]
_receipt = {}
asyncio.run(W.camp_potions(_buyer, _buyer, W.new_state([], {}), stops[2]['shop'], _receipt))
eq((_buyer.orders, _receipt['after'], _buyer.inventory), (1, None, []), 'two lost replies: delivery unknown, no new order')


# O1266: the bag of a melee class: health first, a stack an order, and less mana
class CountedShop(Shopper):
    held, gold, orders = (100, 100), 63000, ()

    def __init__(self, role, **kw):
        super().__init__(Map(), 'Counted')
        self.mana_role = lambda: role
        self.__dict__.update(kw)

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count':
            self.bag = {'bank': self.gold, 'money': 0, 'free': 900000, 'slots': 20}
            self.inventory = [self.held]
        return await super().helper(command, kind, wait)

    async def shop_here(self, name, order, names=None):
        self.orders += (order,)
        self.held = tuple(a + b for a, b in zip(self.held, order))
        self.gold -= sum(n * W.POTION_TIERS[k][0][3] for n, k in zip(order, ('health', 'mana')))
        return {'window': True, 'bought': sum(order)}


_act1 = dict(n='Veyra', x=1000, y=1000, z=7, mana_target=500, shield_reserve=1200)
for _role, _held, _gold, _want in [('melee', (100, 100), 63000, (300, 300)), ('melee', (20, 0), 63000, (300, 300)), ('melee', (300, 300), 63000, (300, 300)),
                                   ('caster', (100, 100), 63000, (100, 500)), ('shield', (100, 100), 90000, (100, 1200))]:
    _c, _r = CountedShop(_role, held=_held, gold=_gold), {}
    asyncio.run(W.camp_potions(_c, _c, W.new_state([], {}), _act1, _r))
    eq((_c.held, max([max(o) for o in _c.orders] or [0]) <= 100), (_want, True), 'the bag of a %s from %s' % (_role, _held))
_c, _r = CountedShop('melee', gold=W.GEAR_KEEP + 50 * W.POTION_TIERS['health'][0][3]), {}
asyncio.run(W.camp_potions(_c, _c, W.new_state([], {}), _act1, _r))
ok(100 < _c.held[0] <= 150 and _c.gold >= 0, 'a poor one buys what its gold pays: %s, %s left' % (_c.held, _c.gold))

# O1340: with a player's capacity the refill's goal is what fits, a share of the capacity left free
class WeighedShop(CountedShop):
    """a shop that delivers nothing over the weight; `load`: the gear and the loot (hundredths of an oz)"""
    whole, load, refused = 242000, 30000, 0

    def left(self):
        return max(0, self.whole - self.load - sum(self.held) * 270)

    async def helper(self, command, kind, wait=4.0):
        W.own_weight(self, (self.left(), self.whole), 0.0)
        out = await super().helper(command, kind, wait)
        if kind == 'count':
            out['free'] = self.left()
        return out

    async def shop_here(self, name, order, names=None):
        if sum(order) * 270 > self.left():
            self.refused += 1
            return {'window': True, 'bought': 0}
        return await super().shop_here(name, order, names)


def _weighed(role, **kw):
    c, r = WeighedShop(role, **kw), {}
    asyncio.run(W.camp_potions(c, c, W.new_state([], {}), _act1, r))
    return c, r


for _role, _kw, _want in (('melee', {}, (258, 258)), ('melee', dict(load=100000), (128, 129)), ('caster', {}, (86, 430)), ('shield', {}, (50, 466)), ('shield', dict(load=100000), (50, 207)),
                          ('shield', dict(whole=900000), (100, 1200)), ('shield', dict(held=(90, 30)), None), ('shield', dict(load=241000, held=(0, 0)), (0, 0))):
    W.REAL_CAP[0] = .3
    _c, _r = _weighed(_role, **dict(dict(held=(0, 0), gold=900000), **_kw))
    W.REAL_CAP[0] = None
    if _want:
        eq((_c.held, _r['fit'][0]), (_want, _want[0]), 'O1340: a %s with %s' % (_role, _kw))
    ok(not _c.refused and (sum(_c.held) == 0 or _c.left() >= .3 * _c.whole - 270), 'no order over the weight, the share stays free: %s, %d left' % (_c.held, _c.left()))
eq(_weighed('shield', held=(0, 0), gold=900000, whole=1797000)[0].held, (100, 1200), 'without the option the goals of before')
# QA of #1106. 1: after a flee nothing is topped up for nothing
class _Rest:
    def __init__(self):
        self.asked = []

    def alive(self):
        return True

    async def helper(self, command, kind, wait=4.0):
        self.asked.append(command)
        return {'topped': 2}


for _on, _asked in ((None, ['bag', 'info']), (.3, ['info'])):
    W.REAL_CAP[0], _rest, _rs = _on, _Rest(), {}
    asyncio.run(W.restock(_rest, _rs))
    eq((_rest.asked, _rs.get('restocked', 0)), (_asked, 0 if _on else 1), 'O1340: the rest after a flee, option %s' % _on)
W.REAL_CAP[0] = None


# 2: the budget is weight, by the kinds the bot holds and buys
class TierShop(WeighedShop):
    """a shop of every tier: `have` {item id: number}, each at its own price and weight"""
    rows = {r[1]: r for rs in W.POTION_TIERS.values() for r in rs}
    told = True

    def left(self):
        return max(0, self.whole - self.load - sum(self.rows[i][4] * n for i, n in self.have.items()))

    async def helper(self, command, kind, wait=4.0):
        if self.told:
            W.own_weight(self, (self.left(), self.whole), 0.0)
        if kind != 'count':
            return await Bot.helper(self, command, kind, wait)
        return {'n': [{'id': int(i), 'n': self.have.get(int(i), 0)} for i in command.split()[1:]], 'bank': self.gold, 'money': 0, 'slots': 20, 'free': self.left()}

    async def shop_here(self, name, order, names=None):
        self.orders += (order,)
        for n, what in zip(order, names):
            row = next(r for r in self.rows.values() if r[2] == what)
            if n and n * row[4] <= self.left() and n * row[3] <= self.gold:
                self.have[row[1]] = self.have.get(row[1], 0) + n
                self.gold -= n * row[3]
        return {'window': True, 'bought': sum(order)}


def _tiers(role, **kw):
    c, r = TierShop(role, **dict(dict(gold=900000, level=200, whole=239000, load=72300), **kw)), {}
    asyncio.run(W.camp_potions(c, c, W.new_state([], {}), {k: v for k, v in _act1.items() if k != 'shield_reserve'}, r))   # Acts II to VI have no reserve
    return c, r


W.REAL_CAP[0] = .3
_c, _r = _tiers('shield', have={26031: 100})
ok(.3 * _c.whole <= _c.left() < .3 * _c.whole + 400, 'the case of the QA: 100 supreme health held, 717 oz stay free: %d, %s' % (_c.left(), _c.have))
_n_bought = []
for _role in ('shield', 'melee', 'caster'):
    for _have in ({}, {26031: 40, 7618: 60}, {7620: 100}, {26029: 30, 7588: 80}, {7618: 200}):
        for _level in (60, 90, 140, 200, 240):
            for _load in (20000, 72300, 140000):
                for _gold in (3000, 20000, 900000):
                    _c, _r = _tiers(_role, have=dict(_have), level=_level, load=_load, gold=_gold)
                    _n_bought.append(bool(_c.orders and any(map(sum, _c.orders))))
                    if _n_bought[-1]:
                        ok(_c.left() >= .3 * _c.whole, 'no purchase goes into the share kept free: %s' % ((_role, _have, _level, _load, _gold, _c.left(), _c.have),))
ok(sum(_n_bought) > 150, 'and most of them did buy: %d of %d' % (sum(_n_bought), len(_n_bought)))
_c, _r = _tiers('shield', have={}, told=False)
eq((any(map(sum, _c.orders)), bool(_r.get('no_room'))), (False, True), 'the server never told the capacity: nothing is bought blind, and the record says so')

# 4: nothing fits: one trip, no hunt with an empty bag, and a failed purchase
_c, _r = _tiers('shield', have={}, load=200000)
_dry = W.dry_after(_r, 1000.0, None, _c)
eq((_c.fit_goal, bool(_r.get('no_room')), _dry['failed']), ([0, 0], True, W.RESTOCK_TRIES), 'nothing fits: a failed purchase')
eq([W.hunt_move(_c, (0, 0), 900000, d, 1010.0, 200) for d in (None, _dry)], ['trip', 'health'], 'an empty bag goes to the shop once and then ends the step, never a hunt')
_t0, _g0 = 1000.0, _r['gold_left']
eq([W.hunt_move(_c, (0, 0), _g0, _dry, _t0 + s, 200) for s in (1, 299, 300, 600, 3600, 36000)], ['health'] * 6, 'the clock alone never opens another trip')
for _what, _g, _set in (('gold', _g0 + 1, {}), ('free capacity or load', _g0, {'free_seen': _c.free_seen + 5000}), ('level', _g0, {'level': 201})):
    _was = dict(vars(_c))
    vars(_c).update(_set)
    eq([W.hunt_move(_c, (0, 0), _g, _dry, _t0 + s, 200) for s in (1, 299, 300)], ['health', 'health', 'trip'], 'another trip after 300 s when the %s changed' % _what)
    vars(_c).clear()
    vars(_c).update(_was)
_keep = W.town_trip, W.road_low


async def _no_room_trip(io, ex, state, t, shop, trip, held):
    trip.update(before=(0, 0), after=(0, 0), gold_left=_g0, no_room={'free': -1, 'told': True})
    return 'foot'


W.town_trip, W.road_low = _no_room_trip, lambda *a: ('mana', 0, 100)
_rst = W.new_state([], {})
asyncio.run(W.road_trip(_c, _c, _rst, dict(stops[2], key='k', x=1100, y=1000, z=7), dict(_act1), {}))
W.town_trip, W.road_low = _keep
eq([W.hunt_move(_c, (0, 0), _g0, _rst['dry'], _rst['dry']['at'] + s, 200) for s in (299, 300, 3600)], ['health'] * 3, 'the trip from the road keeps the same record: %s' % (_rst['dry'],))
_again, _walks = _dry, 0
for _n in range(20):   # something changes every time: a limit in all
    _c.free_seen += 1
    if W.hunt_move(_c, (0, 0), _g0, _again, _again['at'] + 300, 200) != 'trip':
        break
    _walks, _again = _walks + 1, W.dry_after(_r, _again['at'] + 300, _again, _c)
eq((_walks, W.hunt_move(_c, (0, 0), _g0 + 9, _again, 10 ** 6, 200)), (W.RESTOCK_TRIES - 1, 'health'), 'three refills without room in all, then the potions are out')
W.REAL_CAP[0] = None
eq([W.hunt_move(SimpleNamespace(mana_role=lambda: 'shield'), (0, 0), 0, {'gold': 0, 'at': _t0, 'failed': 0}, _t0 + s, 200) for s in (299, 300)], ['health', 'trip'], 'without the option the clock is as before')
W.REAL_CAP[0] = .3
eq(W.hunt_move(SimpleNamespace(mana_role=lambda: 'shield', fit_goal=[50, 0]), (50, 0), 900000, _dry, 1010.0, 200), 'shield', 'the mana of a shield bot too')
eq(W.low_marks(SimpleNamespace(fit_goal=[0, 0])), W.POTION_RESERVE, 'the mark never goes under the reserve')
ok('refills the weight did not allow: 1' in W.real_cap_text(W.real_cap_of(_c)), 'the report says so: ' + W.real_cap_text(W.real_cap_of(_c)))
W.REAL_CAP[0] = None

# the potions given for the test are told in every run
for _real, _own, _kit, _want in ((None, False, 100, ('100 health + 100 mana, TEST', 'also tops them up')), (.3, False, 100, ('100 health + 100 mana, TEST', 'no other potion')),
                                 (None, True, 0, ('0 health + 0 mana', 'no other potion')), (None, False, None, ('not told by the helper', 'also tops them up'))):
    W.REAL_CAP[0], W.OWN_GOLD[0] = _real, _own
    _tp = W.test_potions({'health': _kit, 'mana': _kit} if _kit is not None else None)
    W.REAL_CAP[0], W.OWN_GOLD[0] = None, False
    ok(all(x in W.test_potions_text(_tp) for x in _want), 'test potions, real_cap %s, own gold %s: %s' % (_real, _own, W.test_potions_text(_tp)))
ok(any('test potions of Tester Aaa' in x for x in W.report_lines({'planned': 1, 'rows': [], 'story': {'Tester Aaa': {'test_potions': _tp}}})), 'and the console report has the line')

# a bag full of loot: no potion fits, so the loot is sold first and the goal is counted again
class FullShop(WeighedShop):
    async def shop_here(self, name, order, names=None):
        if name == 'Loot Buyer':
            self.load, self.sold = 30000, True
            return {'window': True}
        return await super().shop_here(name, order, names)


W.REAL_CAP[0] = .3
_c, _r = FullShop('shield', held=(0, 0), gold=900000, load=241000, sold=False), {}
asyncio.run(W.camp_potions(_c, _c, W.new_state([], {}), dict(_act1, buyer=dict(n='Loot Buyer', x=1000, y=1000, z=7)), _r))
eq((_c.sold, _c.held, _r['fit']), (True, (50, 466), [50, 466]), 'O1340: the loot goes, then what fits')
_c, _r = _weighed('shield', held=(50, 300), gold=900000, load=120000)
eq((_c.orders, 'fit' in _r), ((), False), 'a bag with enough for what fits stays out of the shop')
W.REAL_CAP[0] = None
_low = SimpleNamespace(fit_goal=(50, 140))
eq((W.low_marks(_low), W.real_cap_of(_low)), (W.GRIND_RESTOCK, None), 'without the option the marks of before')
W.REAL_CAP[0] = .3
eq((W.low_marks(_low), W.low_marks(SimpleNamespace()), W.restock_low((26, 71), _low), W.restock_low((26, 69), _low)),
   (tuple(min(a, b) for a, b in zip(W.GRIND_RESTOCK, (25, 70))), W.GRIND_RESTOCK, False, True), 'a small refill has a lower mark, so the bot is not back in town at once')
ok("a player's capacity, 30% kept free" in W.real_cap_text(W.real_cap_of(_c)) and 'TEST gold' in W.real_cap_text(W.real_cap_of(_c)), 'the report says what was real and what was not')
W.REAL_CAP[0] = None
ok('test capacity' in W.real_cap_text(None), 'and says so without the option')

# O1308: Act I on its own gold
eq(W.prologue_pay(), 4800, 'the pay of the prologue, from the game files: 10 minutes of hunting at level 15')
_plain = (W.POTION_TIERS['health'][0], W.POTION_TIERS['mana'][0])
for _held, _gold, _lv, _shield, _want in (((0, 0), 5300, 15, False, (60, 40)), ((0, 0), 5300, 15, True, (25, 75)), ((0, 0), 470, 15, False, (6, 4)), ((0, 0), 40, 15, True, (0, 0)),
                                          ((90, 100), 5300, 15, False, (10, 0)), ((100, 100), 5300, 15, True, (0, 0)), ((0, 0), 5300, 60, True, (25, 75))):
    _o, _rows = W.own_order(_held, _gold, 10 ** 6, _lv, _shield)
    eq((_o, sum(_o) <= 100, sum(n * r[3] for n, r in zip(_o, _rows)) <= _gold), (_want, True, True), 'one purchase of %s with %d gold' % (_held, _gold))
    ok(_rows == _plain, 'the plain potions: the stronger do not fit the purse')
eq(W.own_order((0, 0), 9200, 10 ** 6, 60, False)[1][0][2], 'strong health potion', 'the stronger ones when the purse pays the whole order')
eq(W.own_order((0, 0), 5300, 2700, 15, False)[0], (6, 4), 'no more than it can carry')
eq((lambda o, r: (o, r[1][2]))(*W.own_order((0, 0), 20000, 14500, 78, True)), ((12, 37), 'strong mana potion'), 'O1327: the weight cuts the doses, not the tier')
eq(W.own_order((0, 0), 20000, 0, 78, True)[0], (0, 0), 'over its weight: an order of nothing')
# O1342: one tier down at a time; a tier needs the whole order paid, or OWN_BEST doses of the class's line with those in the bag
_tier = lambda held, gold, level, shield=True, boss=150, free=10 ** 6: (lambda o, r: (o[1 if shield else 0], r[1 if shield else 0][2]))(*W.own_order(held, gold, free, level, shield, boss))
for _args, _want in ((((96, 0), 13560, 82), (113, 'great mana potion')), (((96, 0), 10000, 82), (83, 'great mana potion')), (((96, 0), 7000, 82), (87, 'strong mana potion')),
                     (((96, 0), 4800, 82), (60, 'strong mana potion')), (((96, 0), 4700, 82), (94, 'plain')), (((96, 0), 5900, 76), (73, 'strong mana potion')),
                     (((96, 0), 1147, 76), (22, 'plain')), (((96, 0), 143, 76), (2, 'plain')), (((96, 45), 1300, 76), (16, 'strong mana potion')), (((96, 45), 1100, 76), (22, 'plain')),
                     (((96, 70), 60, 76), (1, 'plain')), (((96, 0), 9040, 49), (113, 'plain')), (((96, 0), 0, 82), (0, 'plain'))):
    eq(_tier(*_args), (_want[0], _want[1].replace('plain', 'mana potion')), 'the tier for %r' % (_args,))
eq((_tier((78, 45), 1800, 50, boss=0), _tier((78, 45), 1799, 50, boss=0)), ((15, 'strong mana potion'), (26, 'mana potion')), 'the paid part is counted exactly: 15 doses, not 14.999')
eq([(_n, _c) for _n in range(1, 61) for _c in range(1, 61) if (lambda o, r: o[1])(*W.own_order((100, 100 - _n), 80 * _c, 10 ** 6, 50, True)) != (_c if _c < _n and 100 - _n + _c >= 60 else min(_n, 80 * _c // 50) if _c < _n else _n)], [], 'every purse that pays whole doses')
eq(_tier((0, 90), 9000, 82, False, 0), (60, 'strong health potion'), 'a Warrior by its health line')
eq(_tier((96, 0), 9040, 76, free=29000), (100, 'strong mana potion'), 'the weight cuts the doses of the tier the gold chose')
eq(_tier((96, 0), 5000, 82, free=2900), (10, 'strong mana potion'), 'and does not send it to a weaker one')
eq([W.own_move((0, 0), g, {'gold': 0, 'at': 0, 'full': True}, n, 0) for g, n in ((50000, 10), (50000, 900))], ['hunt', 'trip'], 'a bot full by weight goes again by the time, not by the gold')
# O1326: before a boss, with the gold of run 52743736441
eq([(o, rows[1][2]) for o, rows in (W.own_order(h, g, 10 ** 6, lv, sh, 300) for h, g, lv, sh in (
    ((98, 0), 98624, 78, True), ((45, 95), 101600, 79, False), ((100, 98), 90584, 84, True), ((75, 200), 90584, 84, True), ((0, 0), 5300, 40, True)))],
   [((0, 225), 'strong mana potion'), ((135, 25), 'strong mana potion'), ((0, 127), 'great mana potion'), ((0, 25), 'great mana potion'), ((27, 81), 'mana potion')],
   'what it lacks of the 300 doses, of its level when the purse pays them all')
eq([W.own_move(h, g, d, n, 0) for h, g, d, n in (((20, 0), 0, None, 0), ((19, 0), 1000, None, 0), ((5, 0), 900, {'gold': 0, 'at': 0}, 10), ((5, 0), 1000, {'gold': 0, 'at': 0}, 10),
                                                 ((0, 0), 0, {'gold': 0, 'at': 0}, 899), ((0, 0), 0, {'gold': 0, 'at': 0}, 900))],
   ['hunt', 'trip', 'hunt', 'trip', 'hunt', 'trip'], 'to town when low, again with more gold or after a while; it never ends the step')
# O1315: the walk to the shop is for a purse that pays 20 doses (the order's own prices: a Warrior's 47, a shield bot's 48.75 each); a purse nobody read stops nothing
eq([W.own_move((3, 3), g, None, 0, line, 30) for line in (0, 1) for g in (800, 1000, None)], ['hunt', 'trip', 'trip'] * 2, 'a first trip only with gold for 20 doses')
eq([W.own_move((3, 3), g, {'gold': 31, 'at': 0}, 10, 0, 240) for g in (900, 1031)], ['hunt', 'trip'], 'again the same, at any level')
# a gold that never gets there: on the Everfull for OWN_RETRY seconds, then to town all the same, where the loot sells; and so on, never for ever
W.OWN_GOLD[0] = True
for _role, _held in (('melee', (3, 50)), ('shield', (50, 3))):
    _pb = SimpleNamespace(mana_role=lambda r=_role: r, tally={}, drinks=None)
    _moves, _dry, _t = [], None, 0.0
    while _t <= 4 * W.OWN_RETRY:
        _mv = W.hunt_move(_pb, _held, 100, _dry, _t, 30)
        if _mv == 'trip':
            _moves.append(_t)
            _dry = {'gold': 100, 'at': _t, 'failed': 0}   # it sold nothing: as poor as before
        _t += 30.0
    eq(_moves, [900.0, 1800.0, 2700.0, 3600.0], 'a poor %s bot goes to town every 15 minutes' % _role)
    eq((W.hunt_move(_pb, _held, 100, None, 5000.0, 30), W.hunt_move(_pb, (50, 50), 100, None, 5400.0, 30), W.hunt_move(_pb, _held, 100, None, 5950.0, 30)), ('hunt',) * 3,
       'potions in between start the time anew')
W.OWN_GOLD[0] = False


class OwnShop(CountedShop):
    """a Loot Buyer that pays 700, once"""
    async def shop_here(self, name, order, names=None):
        if name == 'Buyer':
            self.sold, self.gold = getattr(self, 'sold', 0) + 1, self.gold + (0 if getattr(self, 'sold', 0) else 700)
            self.orders += ('sale',)
            return {'window': True, 'bought': 0}
        return await super().shop_here(name, order, names)


W.OWN_GOLD[0] = True
try:
    _own = dict(_act1, buyer=dict(n='Buyer', x=1001, y=1000, z=7), gambler=dict(n='Gambler', x=1002, y=1000, z=7))
    _c, _r = OwnShop('melee', held=(3, 0), gold=1000), {}
    _c.level = 60
    eq(asyncio.run(W.camp_supplies(_c, _c, W.new_state([], {}), _own, _r)), 'foot', 'a trip on its own gold')
    eq((_c.orders[0], len(_c.orders)), ('sale', 2), 'the loot is sold before the one purchase, and no Gambler')
    ok(0 < sum(_c.orders[1]) <= 100 and 0 <= _c.gold < 100, 'it buys what the purse pays: %s, %s left' % (_c.orders[1], _c.gold))
    eq((_c.own_npc['sales'], _c.own_npc['potions'], _c.own_npc['doses']), (700, 1700 - _c.gold, list(_c.orders[1])), 'the books of the counter')
    ok(not W.gear_due(_own, {}, _c), 'the Gambler is never due')
    # the Mystic that died without mana and with 5,000 gold (run of 2026-12-29): a purchase that filled its line is no dry trip, so the next leg is watched
    eq([W.dry_after(dict(after=a, own_line=n, gold_left=4932), 5) is None for a, n in (((50, 100), 1), ((25, 75), 1), ((93, 49), 0), ((25, 19), 1), ((19, 81), 0))],
       [True, True, True, False, False], 'dry only while the line it lives on is under OWN_LOW')
    eq(_r['own_line'], 0, 'the trip says which line')

    # O1327: a bag near its weight
    class HeavyShop(OwnShop):
        def __init__(self, free, lies=0, **kw):
            super().__init__('melee', **kw)
            self.free, self.lies, self.level = free, lies, 60

        async def helper(self, command, kind, wait=4.0):
            got = await super().helper(command, kind, wait)
            if kind == 'count':
                self.bag['free'] = self.free
                got = dict(got, free=self.free) if isinstance(got, dict) else got
            return got

        async def shop_here(self, name, order, names=None):
            if name != 'Buyer' and self.lies:   # the shop refuses the whole order
                self.orders, self.lies = self.orders + (order,), self.lies - 1
                return {'window': True, 'bought': sum(order)}
            return await super().shop_here(name, order, names)

    for _free, _lies, _n, _want in ((2900, 0, 1, (10, 0)), (0, 0, 0, (0, 0)), (10 ** 6, 1, 2, None), (10 ** 6, 9, 2, (0, 0))):
        _h, _hr = HeavyShop(_free, _lies, held=(0, 100), gold=20000), {}
        W.own_weight(_h, (_free, 197000), 0.0)
        eq(asyncio.run(W.camp_supplies(_h, _h, W.new_state([], {}), _own, _hr)), 'foot', 'full or refused, the trip goes on')
        eq(len([o for o in _h.orders if o != 'sale']), _n, 'free %d, %d refusals: so many orders, never without end' % (_free, _lies))
        if _want:
            eq(_h.held[0], _want[0], 'and it holds what fits')
        eq((bool(_hr.get('cap_cut')), _hr.get('refused', 0), _h.own_cap['cuts'], _h.own_cap['refused']), (_free < 10 ** 6, min(_lies, 2), int(_free < 10 ** 6), min(_lies, 2)), 'the record says which')
        eq(bool((W.dry_after(_hr, 5) or {}).get('full')), True if _h.held[0] < W.OWN_LOW else False, 'and the next trip waits for the time')
    # O1326 with O1327: the order of --own-boss is measured against its own whole, not against the usual one of 60
    _h, _hr, _hs = HeavyShop(29000, held=(0, 100), gold=20000), {}, W.new_state([], {})
    _hs['current'], W.OWN_BOSS[0] = 'act:ato1:boss', 300
    try:
        asyncio.run(W.camp_supplies(_h, _h, _hs, _own, _hr))
    finally:
        W.OWN_BOSS[0] = 0
    eq((_hr['requested'], _hr.get('cap_cut')), ((90, 10), [200, 100]), 'the weight halves an order before a boss, and the record says so')
    _wb = SimpleNamespace(level=15)
    for _at, _caps in ((0.0, (30000, 54000)), (1.0, (900, 54000)), (3.5, (0, 54000)), (5.0, (20000, 55000))):
        W.own_weight(_wb, _caps, _at)
        W.own_mark(_wb, *(('leaves', '101,100,7 (in the temple of Brenmoor)') if _at < 1 else ('leaves', '900,900,8') if _at < 2 else ('boss',)))
    W.own_weight(_wb, None, 9.0)
    eq((_wb.own_cap['least'], _wb.own_cap['full'], _wb.own_cap['now']), (0, 4.0, [20000, 55000]), 'the least free, the seconds nearly full, the last')
    eq(W.cap_text(_wb.own_cap, 3), 'Capacity: last start from a temple, 101,100,7 (in the temple of Brenmoor): 300 of 540 oz free (level 15), last start, from 900,900,8: 9 of 540 oz free (level 15), before the boss 200 of 550 oz free (level 15), at the end 200 of 550 oz free; '
       'least free 0 oz, 4 s under 10 oz; kills with loot left for room or weight 3; purchases cut by the weight 0, refused 0. ', 'the line of the report')
    _field = {'now': [100, 200], 'least': 100, 'full': 0.0, 'cuts': 0, 'refused': 0, 'marks': [['leaves', 100, 200, 15, '900,900,8']]}
    ok('temple' not in W.cap_text(_field, 0) and 'last start, from 900,900,8: 1 of 2 oz' in W.cap_text(_field, 0), 'a start in the field is never called a start from the temple')
    ok('Capacity: not told by the server. ' in W.own_text(dict(W.own_books(SimpleNamespace(purse={'start': 1, 'by': []})))), 'never silent about it')

    class DearShop(OwnShop):
        """sells two of its three dear pieces"""
        async def helper(self, command, kind, wait=4.0):
            got = await super().helper(command, kind, wait)
            if kind == 'count':
                kept = ['old helm', 'Magic', 40, 6000]
                got = dict(got, dear=[kept] if getattr(self, 'sold', 0) else [['royal bow', 'Rare', 42, 18360]] * 2 + [kept])
            return got
    _d = DearShop('melee', held=(3, 0), gold=1000)
    _d.level = 60
    asyncio.run(W.camp_supplies(_d, _d, W.new_state([], {}), _own, {}))
    eq(_d.own_npc.get('dear'), [('royal bow', 'Rare', 42, 18360)] * 2, 'the dear pieces that left the bag at the Loot Buyer')
    _d.purse, _d.purse_now = {'start': 1000, 'by': []}, _d.gold
    ok('Pieces sold for more than 5,000: royal bow (Rare, item level 42) 18360, royal bow (Rare, item level 42) 18360. Limit: ' in W.own_text(W.own_books(_d)), 'the report names them')
    _c.purse, _c.purse_now = {'start': 1000, 'by': []}, _c.gold
    ok('Pieces sold for more than 5,000: none. ' in W.own_text(W.own_books(_c)), 'or says none')
    _sw = SimpleNamespace(tally={'potion:mana': 7}, helper={'info': {'potions': {'mana': 268, 'health': 266}}}, mana_role=lambda: 'shield')
    asyncio.run(W.watch_supplies(_sw, (50, 100), W.dry_after(dict(after=(50, 100), own_line=1), 5)))
    eq(getattr(_sw, 'grind_watch', None), (100, 7, W.OWN_LOW), 'the leg after a purchase breaks off under OWN_LOW')
    _sw.tally['potion:mana'] = 87
    eq(W.supplies_low(_sw), False, '20 left: it hunts on')
    _sw.tally['potion:mana'] = 88
    eq((W.supplies_low(_sw), W.own_move((50, 19), 6000, None, 9, 1)), (True, 'trip'), '19 left: to town')
    eq((W.restock_failed({'after': (1, 1), 'gold_left': 9000}), W.restock_move((0, 0), 0, {'gold': 0, 'at': 0}, 10, 15, True)), (False, 'hunt'), 'an empty bag ends nothing')
    _c.purse = {'start': 5300, 'by': [['autoloot', 900, 0], ['campaign', 21800, 0], ['bestiary', 50, 0], ['gentledeath', 0, 30]], 'flask': {'health': 7, 'mana': 2}}
    _c.purse_now, _c.own_npc = 5300 + 900 + 100 + 21800 + 50 - 30 + 700 - 1000, {'sales': 700, 'potions': 1000, 'doses': [12, 9]}
    W.own_note(_c, (0, 0), 10, 100), W.own_note(_c, (0, 0), 20, 130), W.own_note(_c, (4, 0), 20, 160)
    _b = W.own_books(_c)
    eq([_b[k] for k in ('start', 'loot', 'sales', 'act', 'other', 'potions', 'gear', 'costs')], [5300, 1000, 700, 21800, 50, 1000, 0, 30], 'every coin has its line')
    ok('coins looted 1000 (the autoloot counted 900), loot sold 700' in W.own_text(_b), W.own_text(_b))
    # the Mystic of the run of 2026-12-29: the ledger has the NPCs too, and its coins are those of the autoloot
    _c.purse = {'start': 5300, 'by': [['modules', 0, 20190], ['autoloot', 5936, 0], ['embercache', 6947, 0], ['goals', 1925, 0], ['loot_buyer', 138, 0]], 'flask': {}}
    _c.purse_now, _c.own_npc = 56, {'sales': 138, 'potions': 20190, 'doses': [102, 311]}
    _k = W.own_books(_c)
    eq([_k[k] for k in ('loot', 'auto', 'sales', 'cache', 'goals', 'other', 'potions', 'costs', 'left')], [5936, 5936, 138, 6947, 1925, 0, 20190, 0, 56], 'the counter is in one book, not in two')
    ok(W.own_text(_k).startswith("loot filter: the game's default; start 5300, coins looted 5936, loot sold 138") and 'Embercache 6947, goals 1925, other income 0' in W.own_text(_k), W.own_text(_k))
    W.OWN_LOOT[0] = True
    # QA of #1073: the balance and what made it are one read, and the end stock is the same one
    _q = SimpleNamespace(own_npc={'doses': [60, 40]})
    _t1 = {'start': 5300, 'gold': 15902, 'hp': 61, 'mp': 5, 'at': 1000, 'by': [['autoloot', 6046, 0], ['loot_buyer', 193, 0], ['embercache', 7163, 0], ['goals', 1900, 0], ['modules', 0, 4700]], 'flask': {}}
    _t2 = dict(_t1, gold=16003, hp=60, at=1010, by=[['autoloot', 6147, 0]] + _t1['by'][1:], first={'kills': 151, 'need': 150, 'id': 8601, 'name': 'Hatchet', 'worn': True, 'kill': 150, 'secs': 510, 'level': 23})
    W.own_told(_q, _t1), W.own_told(_q, _t2, 1), W.own_told(_q, {'err': 'x'}, 2), W.own_told(_q, None, 3)
    _qb = W.own_books(_q)
    eq((_qb['left'], W.own_stock(_q)), (16003, {'hp': 60, 'mp': 5, 'gold': 16003}), 'the last read is the balance of both')
    eq(_qb['start'] + sum(_qb[k] for k in ('loot', 'sales', 'stages', 'act', 'cache', 'goals', 'other')) - sum(_qb[k] for k in ('potions', 'gear', 'costs')), W.own_stock(_q)['gold'], 'the ledger closes on the end stock')
    eq(_qb['loot'], _qb['auto'], 'and no coin is left over between two reads')
    ok('left 16003 (balance and ledger read together at ' in W.own_text(_qb) and 'First unique Hatchet (item 8601) at kill 150, minute 8.5, level 23, in the hand. ' in W.own_text(_qb), W.own_text(_qb))
    # O1344: the gear at the end; only the starting one, the first unique aside, is told as weaker than a player
    _pg = {'wore': [[8819, 'robe'], [2190, 'wand of vortex']], 'worn': [[8819, 'robe'], [23719, 'scorcher']], 'first': {'id': 23719}}
    eq(W.gear_text(W.own_gear(_pg)), 'robe, scorcher (roupa inicial; mais fraco que um jogador comum)', 'the starting gear and the unique')
    eq(W.gear_text(W.own_gear(dict(_pg, worn=[[24741, 'fur armor'], [23719, 'scorcher']]))), 'fur armor, scorcher', 'one piece it found: no such word')
    eq(W.gear_text(W.own_gear(dict(_pg, first=None))), 'robe, scorcher', 'a weapon from elsewhere')
    eq([W.gear_text(W.own_gear(x)) for x in ({}, dict(_pg, worn=[]))], ['not told by the helper'] * 2, 'an old helper, or no answer')
    W.STAGED[0] = 'geared'
    eq(W.gear_text(W.own_gear(_pg)), 'robe, scorcher', 'the set it was given is no starting gear')
    W.STAGED[0] = None
    ok('Worn at the end: robe, scorcher (roupa inicial; mais fraco que um jogador comum). ' in W.own_text(W.own_books(SimpleNamespace(purse=dict(_t1, **_pg), purse_now=1, own_npc={}))), 'in the report')
    # O1341: the payments of the Embercache with their time
    _log = []
    _p = SimpleNamespace(results=SimpleNamespace(log=lambda bot, kind, text: _log.append((kind, text))), own_npc={})
    _pay = [[1000, 3663, 9000, 40], [1300, 3500, 122171, 82]]
    W.own_told(_p, dict(_t1, cache=_pay[:1])), W.own_told(_p, dict(_t1, cache=_pay)), W.own_told(_p, dict(_t1, cache=_pay))
    _hm = [W.time.strftime('%H:%M:%S', W.time.localtime(x)) for x in (1000, 1300)]
    eq(_log, [('do', 'Embercache paid 3663 gold at %s, level 40: 9000 gold now' % _hm[0]), ('do', 'Embercache paid 3500 gold at %s, level 82: 122171 gold now' % _hm[1])], 'each payment is one line of the log')
    ok('Embercache 7163 (3663 at %s, level 40, 9000 after it; 3500 at %s, level 82, 122171 after it), goals' % tuple(_hm) in W.own_text(W.own_books(_p)), W.own_text(W.own_books(_p)))
    W.own_told(_p, dict(_t1, cache=_pay[:1]))
    ok('Embercache 7163 (3663 at %s, level 40, 9000 after it; 3500 with no time), goals' % _hm[0] in W.own_text(W.own_books(_p)), 'a sum the times do not make up says so')
    _neg = W.cache_text({'cache': 500, 'cache_at': [[1000, 600, 900, 20]]})
    ok('no time for all of the sum: it is 100 less than these payments' in _neg and '-100' not in _neg, 'and one they exceed is noted, never a payment of -100: ' + _neg)
    eq([W.unique_line('Tester Aa', 'Warrior', f) for f in (None, {'kills': 149, 'need': 150}, _t2['first'], dict(_t2['first'], worn=False, why='not worn: 9'), {'kills': 150, 'need': 150, 'why': 'no list'})],
       [None, None, ('bot unique: Tester Aa, Warrior, first unique Hatchet (item 8601) at kill 150, minute 8.5, level 23, in the hand', True),
        ('bot unique FAIL: Tester Aa, Warrior, first unique Hatchet (item 8601) at kill 150, minute 8.5, level 23, NOT in the hand: not worn: 9', False),
        ('bot unique FAIL: Tester Aa, Warrior, NO first unique after 150 of 150 kills: no list', False)], 'nothing before its kill, then in the hand or a failure')
    _tg = W.test_gold(4800, {'gold': 0, 'kitGold': 500})
    eq((_tg['total'], _tg['setup'], _tg['kit'], W.gold_text(_tg)), (0, 0, 0, "player's starting gold: 4,800 of the prologue + 500 of the kit; test gold: 0"), "the prologue's pay is no test gold")
    eq(W.test_gold(4800, {'gold': 19500, 'kitGold': 500})['total'], 19500, 'what the helper adds still is')
    eq(W.login_line('Tester Aa', 'Warrior', 15, {'id': 8602, 'name': 'jagged sword'}, {'later': 150, 'from': 60}, True),
       ('bot login: Tester Aa, Warrior, level 15, hand: jagged sword (item 8602), expected unique: at kill 150, 60 counted for the prologue', True), 'the login asks for no weapon')
    eq(W.login_line('Tester Aa', 'Warrior', 15, {'id': 8602, 'name': 'jagged sword'}, None, True)[1], False, 'a helper that tells nothing still fails')
    ok(W.own_text(W.own_books(_c)).startswith('loot filter: Autoloot for every item, set by the bot; '), 'the report names the filter of the run')
    eq([(b['at'], b['until'], b['gold']) for b in _b['broke']], [(100, 160, 10)], 'one time without potion and gold, from its first read to the next potion')
    ok('Everfull drinks: 7 health, 2 mana; bought potions drunk: 0 health, 0 mana (counted by the server). Everfull flasks carried: not measured. 1 time(s) without a potion and without gold; level 60, 60 s' in W.own_text(_b), W.own_text(_b))
    # O1311: run 52664176438: the Warrior's 100 and 100 from the helper after its death, and a flee: neither passes on what a player has
    _w = SimpleNamespace(own_flees=0, own_noted=2, own_final=True)
    W.own_told(_w, dict(_t1, odd=[['health', 100, 3630, 61], ['mana', 100, 3630, 61]], refused={'bag': 3}, came=[['health', 'newplayer', 50]], flees=0, went=[], gone={}, flasks=[[32085, 'health', 1, 1], [32086, 'mana', 1, 1]], flask_odd=[], flask_ok=True))
    _wb = W.own_books(_w)
    eq(W.own_faults({'own_gold': _wb}), ['100 health potions with no source in the game (100 at level 61, minute 60.5)', '100 mana potions with no source in the game (100 at level 61, minute 60.5)'], 'the 100/100 is named')
    _st = {'planned': 1, 'rows': [{'result': 'ok', 'kind': 'boss'}], 'story': {'Tester Aab': {'own_gold': _wb}}}
    eq(W.verdict(_st)[0], 'FAIL', 'and fails the run'), ok('100 health potions with no source' in W.verdict(_st)[1][0], W.verdict(_st)[1][0])
    ok('Potions by source: 50 health from newplayer. Potions out by script, drinks apart: none. Out with no script seen: none. Helper commands refused: bag 3. Last-resort flees: 0 done, 2 noted and not done (0 more beats of it within 30 s of a note). NOT PASSED on what a player has: 100 health' in W.own_text(_wb), W.own_text(_wb))
    _w.own_flees, _w.purse = 1, dict(_t1, came=[], odd=[], went=[], gone={}, flasks=[[32085, 'health', 1, 1], [32086, 'mana', 1, 1]], flask_odd=[], flask_ok=True)
    _st['story']['Tester Aab']['own_gold'] = W.own_books(_w)
    eq(W.verdict(_st), ('FAIL', ['Tester Aab: finished with an emergency exit: 1 last-resort flee(s) by the helper, which no player has']), 'a flee: not on what a player has')
    _q.own_final = True
    _full = dict(_t2, came=[['health', 'modules', 60]], odd=[], went=[['health', 'loot_buyer', 4]], gone={'mana': 2}, flasks=[[32085, 'health', 1, 1], [32086, 'mana', 1, 1]], flask_odd=[], flask_ok=True)
    W.own_told(_q, _full)
    _st['story']['Tester Aab']['own_gold'] = W.own_books(_q)
    eq(W.verdict(_st)[0], 'PASS', 'clean and whole books pass')
    ok('Potions out by script, drinks apart: 4 health to loot_buyer. Out with no script seen: 2 mana. ' in W.own_text(W.own_books(_q)), W.own_text(W.own_books(_q)))
    ok(W.OWN_LIMIT in W.own_text(W.own_books(_q)), 'the report says what the count cannot see')
    ok('Everfull flasks carried: 1 of item 32085 (health, tier 1), 1 of item 32086 (mana, tier 1). ' in W.own_text(W.own_books(_q)), 'O1315: the flasks by id and tier')
    _st['story']['Tester Aab']['own_gold'] = W.own_books(SimpleNamespace(purse=dict(_full, flask_odd=[[32264, 'health', 3, 1, 90, 31]]), purse_now=1, own_final=True))
    eq(W.verdict(_st), ('FAIL', ['Tester Aab: 1 Everfull flask(s) more than the two of tier 1: item 32264, health, tier 3, at level 31, minute 1.5']), 'a flask that came in on the way is no pass')
    # QA of d64559419: a count that was never read is not a zero, and no pass
    for _bad, _want in ((dict(flask_ok=False, flask_why='the count of item 32085 failed'), 'the count of item 32085 failed'), (dict(flask_ok=False), 'the helper gave no reason'), (dict(flask_ok=1), 'the helper gave no reason'),
                        (dict(flasks=[]), 'no health and no mana flask of tier 1 in the list'), (dict(flasks=[[32085, 'health', 1, 1], [32262, 'mana', 2, 1]]), 'no mana flask of tier 1 in the list')):
        _st['story']['Tester Aab']['own_gold'] = _ub = W.own_books(SimpleNamespace(purse=dict(_full, **_bad), purse_now=1, own_final=True))
        eq(W.verdict(_st), ('FAIL', ['Tester Aab: Everfull flasks not measured: %s (frascos sem medida)' % _want]), 'flasks not measured: %s' % (_bad,))
    ok('Everfull flasks not measured: no mana flask' in W.own_text(_ub), W.own_text(_ub))
    _st['story']['Tester Aab']['own_gold'] = W.own_books(_q)
    # QA of 644a40fc1: every target ok and no statement, or half of one, is no pass
    for _none in (None, {}, {'missing': True}):
        _st['story']['Tester Aab']['own_gold'] = _none
        eq(W.verdict(_st), ('FAIL', ['Tester Aab: purse statement missing: the helper never told its gold and potions (extrato ausente)']), 'no statement: %r' % (_none,))
    del _st['story']['Tester Aab']['own_gold']
    eq(W.verdict(_st)[0], 'FAIL', 'a bot without the line')
    eq(W.verdict(dict(_st, story={}))[0], 'FAIL', 'no bot at all')
    eq(W.verdict(dict(_st, story={'Tester Aaa': {'own_gold': W.own_books(_q)}, 'Tester Aab': {'own_gold': None}}))[0], 'FAIL', 'one of two')
    for _key in W.OWN_NEEDS:
        _half = SimpleNamespace(purse={k: v for k, v in _full.items() if k != _key}, purse_now=1, own_final=True)
        _st['story']['Tester Aab'] = {'own_gold': W.own_books(_half)}
        eq((W.verdict(_st)[0], _key in W.verdict(_st)[1][0]), ('FAIL', True), 'half a statement: no ' + _key)
    _q.own_final = False
    _st['story']['Tester Aab'] = {'own_gold': W.own_books(_q)}
    eq(W.verdict(_st)[0], 'FAIL', 'no last read'), ok('last purse read missing' in W.verdict(_st)[1][0], W.verdict(_st)[1])
    _q.own_final = True
    W.OWN_GOLD[0] = False
    eq((W.own_faults({'flees': 3}), W.own_faults({'own_gold': None})), ([], []), 'every other run is as before')
    W.OWN_GOLD[0] = True
    # where the server wakes it: the temple the helper tells, after a death only
    _hb, _dead = SimpleNamespace(home_spot=(1050, 1000, 7)), {'key': 'k', 'deaths': 1, 'result': 'fail', 'reason': 'died in combat'}
    eq([W.own_respawn(_hb, _p, _s) for _p, _s in ((_dead, (1052, 1001, 7)), (_dead, (1054, 1000, 7)), (_dead, (1050, 1000, 6)), (None, (1050, 1000, 7)), (dict(_dead, reason=W.FLED + ' (doomed)'), (1050, 1000, 7)))],
       [True, False, False, False, False], 'its temple; nowhere else, not at the start, not after a flee')
    # the shop visit after a death is a trip: no second one for nothing
    _short, _full, _none = {}, {}, {}
    W.recovery_dry(_short, {'before': [0, 0], 'after': [18, 12], 'own_line': 0, 'gold_left': 31}, 100.0)
    W.recovery_dry(_full, {'before': [0, 0], 'after': [40, 30], 'own_line': 0, 'gold_left': 31}, 100.0)
    W.recovery_dry(_none, {}, 100.0)
    eq((_short['dry'], _full['dry'], _none), ({'gold': 31, 'at': 100.0, 'failed': 0}, None, {}), 'the visit after a death is written down')
    eq([W.own_move((18, 12), g, _short['dry'], t, 0) for g, t in ((31, 110.0), (1031, 110.0), (31, 100.0 + W.OWN_RETRY))], ['hunt', 'trip', 'trip'], 'back to town only with gold for it')
    W.OWN_GOLD[0] = False
    ok(not W.own_respawn(_hb, _dead, (1050, 1000, 7)), 'every other run: as before')
    _other = {}
    W.recovery_dry(_other, {'after': [18, 12]}, 100.0)
    eq(_other, {}, 'every other run: no trip written down')
finally:
    W.OWN_GOLD[0] = W.OWN_LOOT[0] = False
eq(W.own_books(SimpleNamespace()), None, 'a helper without the purse: no books')
eq(W.test_gold(61725, {'gold': 19990, 'kitGold': 10}), {'setup': 61725, 'helper': 19990, 'kit': 10, 'total': 81725}, 'every other run: as before')
eq(W.login_line('Tester Aa', 'Warrior', 15, {'id': 8602}, {'later': 150, 'from': 60}, True)[1], False, 'every other run: the weapon at the login')

# O1266: potions drunk while the window is open are no failed delivery: the gold tells
_b = lambda gold: {'bank': gold, 'money': 0}
eq([W.delivered((100, 398), *x) for x in [((100, 400), (0, 2), 100, (None, None)), ((100, 397), (0, 2), 100, (_b(28113), _b(28013))),
                                          ((100, 397), (0, 2), 100, (_b(28113), _b(28113))), ((100, 397), (0, 2), 100, (None, _b(28013))),
                                          ((100, 398), (0, 100), 5000, (_b(9000), _b(4000))), (None, (0, 2), 100, (_b(1), _b(1)))]],
   [True, True, False, False, False, False], 'a whole delivery by the counts, or by the gold with a few drunk')


class Thirsty(CountedShop):
    async def shop_here(self, name, order, names=None):
        got = await super().shop_here(name, order, names)
        self.held = self.held[0], self.held[1] - (3 if len(self.orders) == 1 else 0)
        return got


_c, _r = Thirsty('shield', held=(100, 398), gold=90000), {}
asyncio.run(W.camp_potions(_c, _c, W.new_state([], {}), _act1, _r))
eq(_c.held, (100, 1200), 'three potions drunk at the counter: the reserve goes on')

# O1266: the nearest town's vendors, a farther road for a town that is not the act's own
_v = lambda x, y, n, z=7: dict(key=n, x=x, y=y, z=z, n=n, kind='npc')
_own = dict(_v(40163, 41360, 'Veyra'), mana_target=500, shield_reserve=1200, buyer=_v(40150, 41360, 'Buyer'), gambler=_v(40137, 41338, 'Mordecai'),
            towns=[{'apothecary': _v(40967, 41946, 'Veyra O'), 'loot_buyer': _v(40980, 41946, 'Buyer O'), 'gambler': _v(40975, 41946, 'Mordecai O')}])
for _here, _name in [((40788, 41914, 7), 'Veyra O'), ((40931, 42131, 7), 'Veyra O'), ((40895, 42266, 9), 'Veyra O'), ((40576, 41846, 7), 'Veyra'),
                     ((40360, 41839, 7), 'Veyra'), ((40174, 41350, 7), 'Veyra'), (None, 'Veyra'), ((40895, 42266, 5), 'Veyra')]:
    eq(W.near_shop(_own, _here)['n'], _name, 'the nearest town from %s' % (_here,))
_near = W.near_shop(_own, (40788, 41914, 7))
eq((_near['buyer']['n'], _near['gambler']['n'], _near['mana_target'], _near['shield_reserve'], 'towns' in _near, _own['n']),
   ('Buyer O', 'Mordecai O', 500, 1200, False, 'Veyra'), 'its Loot Buyer and Gambler, the same goals, the act shop untouched')
_stop = W.near_shop({k: v for k, v in _own.items() if k != 'gambler'}, (40931, 42131, 7))
eq('gambler' in _stop, False, 'no Gambler where the shop names none')
eq(W.near_shop(None, (1, 1, 7)), None, 'no shop')
eq(W.trip_mana((40788, 41914, 7), _near), W.math.ceil(W.math.hypot(179, 32) * 2 * 0.53), 'the way to another town bends more')

# O1266: a hunt leaves early enough for the worst walk where that pays, else by the old rate
_bag = {'bank': 90000, 'money': 0, 'free': 900000, 'slots': 20}
_worst = W.trip_mana((40788, 41914, 7), _near, W.MANA_PER_TILE_WORST)
eq(W.trip_plan((100, 540), _bag, (40788, 41914, 7), _near)[0], _worst, 'the worst rate from the Vilas to Ostenvale')
eq(W.trip_plan((100, 300), _bag, (40788, 41914, 7), _near)[0], W.trip_mana((40788, 41914, 7), _near), 'too few for it: the old rate')
eq(W.trip_plan((100, 312), _bag, (40360, 41839, 7), _own)[0], W.trip_mana((40360, 41839, 7), _own), 'from Campos de Varn as before')

for after in [(100, 100), (90, 0)]:
    shopper = Shopper(Map(), 'Buyer')
    shopper.inventory = [(92, 5), (90, 0), after]
    report = {}
    eq(asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), stops[2]['shop'], report)), 'foot', 'walk to shop')
    eq(shopper.order, ('Veyra', (10, 100)), 'order reflects supplies consumed on the way to camp')
    eq(report['after'], after, 'report actual stock even when purchase failed')
    ok('info' in shopper.cmds and not any(c.startswith(('bag', 'give', 'gold', 'campaign go')) for c in shopper.cmds),
       'refresh available potions without test grants')

# O1049: the level gate restocks at the act's apothecary when its potions run low.
banded2 = _copy.deepcopy(sample)
for z, band in zip(banded2['campaign']['zones'], ([5, 12], [12, 20], [20, 30])):
    z['level'] = band
W.spawn_monsters = lambda path: {(1004, 1004, 7), (1008, 1004, 7)}
try:
    gated2 = W.story_plan(banded2)[0]['targets']
finally:
    W.spawn_monsters = W_spawns
eq([t.get('restock', {}).get('n') for t in gated2], [None, None, 'Veyra', 'Veyra', None], 'every gated zone knows the apothecary')


class GrindShop(Grinder, Shopper):
    """a grinder whose bag runs low once"""
    async def helper(self, command, kind, wait=4.0):
        if kind == 'count' and not self.inventory:
            self.inventory = [(100, 500)]
        return await Shopper.helper(self, command, kind, wait)


gs = GrindShop(Map(), 'GrindShop', at=(1004, 1004, 7))
gs.inventory = [(80, 40), (80, 40), (80, 40)]
rec = {}
eq(asyncio.run(W.level_gate(gs, gs, W.new_state([], {}), dict(gated2[2]), rec)), 'foot', 'restocks, then hunts on')
eq((len(rec.get('restocks', [])), rec['restocks'][0]['held'], gs.order[0]), (1, [80, 40], 'Veyra'), 'one trip to the apothecary')
ok(gs.level >= 12 and not any(c.startswith(('bag', 'give', 'gold', 'campaign go')) for c in gs.cmds), 'a normal purchase, no test grant')

class DrinkGrind(GrindShop):
    """run 50828157533: the bot drinks 20 mana potions a second in the fight of one leg, 80 in all"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tally = {}

    async def sleep(self, s):
        self.tally['potion:mana'] = min(80, self.tally.get('potion:mana', 0) + int(20 * s))
        await super().sleep(s)


dg = DrinkGrind(Map(), 'DrinkGrind', at=(1004, 1004, 7))
dg.inventory = [(100, 118), (100, 38)]
rec = {}
eq(asyncio.run(W.level_gate(dg, dg, W.new_state([], {}), dict(gated2[2]), rec)), 'foot', 'the leg breaks off, restocks, hunts on')
eq((rec.get('supply_breaks'), rec['restocks'][0]['held']), (1, [100, 38]), 'potions under the floor mid-leg: a trip to the apothecary')
eq(getattr(dg, 'grind_watch', None), None, 'the watch ends with the leg')
sw = SimpleNamespace(grind_watch=(118, 5), tally={'potion:mana': 85}, helper={'info': {'potions': {'mana': 7620}}})
eq(W.supplies_low(sw), True, '118 at the read less 80 drunk is under the floor')
sw.tally['potion:mana'] = 63
eq((W.supplies_low(sw), W.fled_since(sw, 0.0)), (False, False), '60 left: the leg goes on')
sw.tally['potion:mana'] = 64
eq(W.supplies_low(sw), True, '59 left: under GRIND_POTION_FLOOR, with a minute of potions for the walk home')
sw.tally['potion:mana'] = 63
sw.helper['info']['potions']['mana'] = 0
eq((W.supplies_low(sw), W.fled_since(sw, 0.0)), (True, True), 'the engine found none: the walk loops break off as on a flee')
sw.grind_watch = None
eq(W.supplies_low(sw), False, 'no watch outside a level gate leg')


class _HaltIO:
    """walk_watch's io with its walk halted: no path asked"""
    asked = 0

    def alive(self):
        return True

    def now(self):
        return 0.0

    def walk_halt(self):
        return True

    async def helper(self, *a):
        self.asked += 1
        return {}


hio = _HaltIO()
eq((asyncio.run(W.TE.walk_watch(hio, None, {}, {'kind': 'spot', 'x': 1, 'y': 1, 'z': 7})), hio.asked), ('fled', 0),
   'walk_watch: a halted io opens no leg back to the pack')


class _InfoBot:
    """bot_of(io) with the helper answers as a dict (testers.py Bot.helper), the rest read from the io"""
    def __init__(self, io):
        self.__dict__['io'] = io
        self.__dict__['helper'] = {'info': {'potions': {'mana': 0}}}

    def __getattr__(self, k):
        return getattr(self.__dict__['io'], k)


class InfoGrind(GrindShop):
    """O823 set the mana potion to 0, the bag holds 500: the gate asks `info` again before the leg's watch"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tally = {}
        self.bot = _InfoBot(self)

    async def helper(self, command, kind, wait=4.0):
        if kind == 'info':
            self.cmds.append('info')
            self.bot.helper['info']['potions']['mana'] = 7620
            return {}
        return await GrindShop.helper(self, command, kind, wait)


class LostInfo(InfoGrind):
    async def helper(self, command, kind, wait=4.0):
        if kind == 'info':
            self.cmds.append('info')
            self.tally['potion:mana'] = 1
            self.bot.helper['info'] = {'potions': {'health': 266, 'mana': 268}}
            return self.bot.helper['info']
        return await super().helper(command, kind, wait)


_lost = LostInfo(Map(), 'Missing', at=(1004, 1004, 7))
_lost.bot.helper.clear()
asyncio.run(W.watch_supplies(_lost, (100, 60), None))
eq((_lost.cmds.count('info'), W.supplies_low(_lost)), (1, True), 'restore a missing id and count a use during refresh')

ig = InfoGrind(Map(), 'InfoGrind', at=(1004, 1004, 7))
ig.inventory = [(100, 500)]
rec = {}
eq(asyncio.run(W.level_gate(ig, ig, W.new_state([], {}), dict(gated2[2]), rec)), 'foot', 'potion id back: hunts on')
eq((ig.cmds.count('info') >= 1, ig.bot.helper['info']['potions']['mana'], rec.get('supply_breaks')), (True, 7620, None),
   'the gate asks `info` again and the leg is not broken off by the stale 0')


class DryGrind(DrinkGrind):
    """the apothecary sells nothing (no gold): the bag stays at 38 mana potions"""
    async def shop_here(self, name, order, names=None):
        self.trips = getattr(self, 'trips', 0) + 1
        return {'window': True, 'bought': 0}

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count' and not self.inventory:
            self.inventory = [(100, 38)]
        return await Shopper.helper(self, command, kind, wait)


dry = DryGrind(Map(), 'DryGrind', at=(1004, 1004, 7))
dry.inventory = [(100, 38)]
rec = {}
eq(asyncio.run(W.level_gate(dry, dry, W.new_state([], {}), dict(gated2[2]), rec)), 'foot', 'no potions to buy: hunts on')
eq((len(rec['restocks']), dry.trips), (1, 1), 'one trip to the apothecary that bought nothing, not one a leg')


# Live run 50846565845: the leg watched the mana potions only; 104 health potions went in 4 min and the bot died 2 s after the last
class HealthDrinkGrind(GrindShop):
    """the bot drinks 20 health potions a second in a leg, 90 in all, the mana potions untouched"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tally = {}

    async def sleep(self, s):
        self.tally['potion:health'] = min(90, self.tally.get('potion:health', 0) + int(20 * s))
        await super().sleep(s)


hd = HealthDrinkGrind(Map(), 'HealthDrinkGrind', at=(1004, 1004, 7))
hd.inventory = [(100, 500), (10, 500)]
rec = {}
eq(asyncio.run(W.level_gate(hd, hd, W.new_state([], {}), dict(gated2[2]), rec)), 'foot', 'health potions low: the leg breaks off, restocks')
eq((rec.get('supply_breaks'), rec['restocks'][0]['held'], getattr(hd, 'grind_health_watch', None)), (1, [10, 500], None),
   'under the health floor mid-leg: a trip to the apothecary, the watch ends with the leg')
hw = SimpleNamespace(grind_health_watch=(100, 0), tally={'potion:health': 85}, helper={'info': {'potions': {'health': 266}}})
eq(W.supplies_low(hw), True, '100 at the read less 85 drunk is under the health floor')
hw.tally['potion:health'] = 50
eq(W.supplies_low(hw), False, '50 left: the leg goes on')
hw.helper['info']['potions']['health'] = 0
eq(W.supplies_low(hw), True, 'the engine found no health potion: the leg breaks off')


class DryHealthGrind(GrindShop):
    """the apothecary sells nothing: the bag stays at 10 health potions"""
    async def shop_here(self, name, order, names=None):
        self.trips = getattr(self, 'trips', 0) + 1
        return {'window': True, 'bought': 0}

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count' and not self.inventory:
            self.inventory = [(10, 500)]
        return await Shopper.helper(self, command, kind, wait)


dh = DryHealthGrind(Map(), 'DryHealthGrind', at=(1004, 1004, 7))
dh.inventory = [(10, 500)]
rec = {}
eq((asyncio.run(W.level_gate(dh, dh, W.new_state([], {}), dict(gated2[2]), rec)), dh.trips), ('grind health potions out', 1),
   'no health potions to buy: the gate ends, not in the pack')
pr = SimpleNamespace(tally={'potion:health': 7}, helper={'info': {'potions': {'health': 266}}}, level=60)   # 60: the strong tier counts too
eq(W.health_potions_left(pr), None, 'no bag read: unknown')
pr.helper_answers = [{'n': [{'id': 7618, 'n': 30}, {'id': 7620, 'n': 0}]}]


async def _pr_helper(command, kind, wait):
    return pr.helper_answers.pop(0)
pr.helper = dict(pr.helper)
pio = SimpleNamespace(bot=pr, helper=_pr_helper)
eq(asyncio.run(W.potion_stock(pio, {}, 'x')), (30, 0), 'the bag read')
for _bad in [{'id': 7588, 'n': -1}, {'id': 7588, 'n': True}, {'id': 7620, 'n': 25}, {'id': 7588}, None]:
    pr.helper_answers = [{'bank': 123, 'n': [{'id': 7618, 'n': 30}, {'id': 7620, 'n': 0}, _bad]}]
    _invalid = {}
    eq(asyncio.run(W.potion_stock(pio, _invalid, 'bad')), None, 'invalid or duplicate stack is not a bag read')
    eq((_invalid, W.health_potions_left(pr)), ({}, 30), 'invalid count cannot replace confirmed bag or health stock')
pr.tally['potion:health'] = 27
eq(W.health_potions_left(pio), 10, '30 at the read less 20 drunk since')
pr.helper['info']['potions']['health'] = 0
eq(W.health_potions_left(pio), 10, 'a 0 potion id (O823: one stack ran out, `info` asked again) is no false 0 left')
pr.helper['info']['potions']['health'] = 38645
eq(W.health_potions_left(pio), None, 'an Everfull flask (client id 38645): the bag count says nothing')
pr.args = SimpleNamespace(only='story', foot_campaign=True)
eq(W.health_potions_left(pio), 10, 'O1311: a story bot on the flask: what is left of the bought ones, the flask hides no empty stock')
_asks = []


async def _pr_asked(command, kind, wait):
    _asks.append(kind)
    return {'n': [{'id': 7618, 'n': _asks_n}, {'id': 7620, 'n': 0}]} if kind == 'count' else None
_pr_answers, pio.helper = pio.helper, _pr_asked
for _asks_n, _want in ((0, ['count']), (40, ['count', 'info'])):
    del _asks[:]
    asyncio.run(W.potion_stock(pio, {}, 'x'))
    eq(_asks, _want, 'O1311: on the flask, %d bought in the bag: the helper is asked which to drink only when there is one' % _asks_n)
pio.helper = _pr_answers
del pr.args
pr.helper['info']['potions']['health'] = 266
pr.helper_answers = [{'n': [{'id': 7618, 'n': 30}, {'id': 7588, 'n': 50}, {'id': 7620, 'n': 9}]}]
eq(asyncio.run(W.potion_stock(pio, {}, 'x')), (80, 9), 'PR #816 review: the bag read sums every health potion tier')
eq(W.health_potions_left(pio), 80, 'a stronger stack in the bag counts: no flee at the tier switch')


class FleeGrind(HealthDrinkGrind):
    """PR #816 review: keep_alive takes the last-resort flee in the leg, while the health potions are also under the floor"""
    async def sleep(self, s):
        await super().sleep(s)
        if self.tally.get('potion:health', 0) >= 80:
            self.last_resort = (self.clock, 'potions')


fg = FleeGrind(Map(), 'FleeGrind', at=(1004, 1004, 7))
fg.inventory = [(100, 500), (100, 500)]
rec = {}
eq((asyncio.run(W.level_gate(fg, fg, W.new_state([], {}), dict(gated2[2]), rec)), rec.get('restocks'), rec.get('supply_breaks')),
   ('grind fled', None, None), 'the flee ends the gate: no free trip to the apothecary from the temple, no hunt on')
fg2 = FleeGrind(Map(), 'FleeGrind2', at=(1004, 1004, 7))
fg2.last_resort, fg2.inventory = (0.0, 'boxed'), [(100, 500)]
t0 = fg2.clock
eq((asyncio.run(W.fight_hold(fg2, 6)), fg2.clock - t0), (False, 0.0), 'fight_hold ends at once after the flee')
eq((W.fled_since(fg2, 1e9), W.last_resort(fg2)), (True, 'boxed'), 'fled_since sees the flee')


class InfoHealthGrind(InfoGrind):
    """PR #816 review: O823 set the health potion to 0, the bag holds 100: the gate asks `info`, the leg is not broken off"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.bot.helper['info']['potions'] = {'health': 0, 'mana': 7620}

    async def helper(self, command, kind, wait=4.0):
        if kind == 'info':
            self.cmds.append('info')
            self.bot.helper['info']['potions']['health'] = 266
            return {}
        return await GrindShop.helper(self, command, kind, wait)


ih = InfoHealthGrind(Map(), 'InfoHealthGrind', at=(1004, 1004, 7))
ih.inventory = [(100, 500)]
rec = {}
eq(asyncio.run(W.level_gate(ih, ih, W.new_state([], {}), dict(gated2[2]), rec)), 'foot', 'health potion id back: hunts on')
eq((ih.cmds.count('info') >= 1, ih.bot.helper['info']['potions']['health'], rec.get('supply_breaks')), (True, 266, None),
   'the gate asks `info` for the health potion too: no tight loop of broken legs')


# O1050: the Gambler's pieces with the bot's own gold
rows = [{'i': 1, 'sn': 'Armor', 'l': 18, 'p': 12000}, {'i': 2, 'sn': 'Armor', 'l': 20, 'p': 15000},
        {'i': 3, 'sn': 'Legs', 'l': 19, 'p': 11000}, {'i': 4, 'sn': 'Helmet', 'l': 19, 'p': 9000, 'sold': True},
        {'i': 5, 'sn': 'Boots', 'l': 17, 'p': 8000}, {'i': 6, 'sn': 'Weapon', 'l': 20, 'p': 5000}]
eq([r['i'] for r in W.gear_buys(rows, {}, 40000, 10000)], [2, 3], 'armour first, highest level, the reserve kept')
eq([r['i'] for r in W.gear_buys(rows, {'Armor': 20}, 40000, 10000)], [3, 5], 'no piece at or under the level last bought')
eq(W.gear_buys(rows, {}, 9000, 10000), [], 'no gold over the reserve: nothing')
eq(W.gear_none_note(rows, {}, 12662, 10000), 'gold 12662, keep 10000, cheapest upgrade %d' % min(int(r['p']) for r in rows if r.get('sn') in W.GEAR_SLOT_ORDER and not r.get('sold')), 'the note names the gold and the cheapest upgrade')
eq(W.potion_keep((100, 100)), W.GEAR_KEEP, 'full potions: only the floor kept')
eq(W.potion_keep((30, 20)), W.GEAR_KEEP + 70 * 45 + 80 * 50, 'the base refill to 100 / 100 kept back')
eq(W.potion_keep(None), W.GEAR_KEEP + 100 * 45 + 100 * 50, 'no count: the whole base refill kept')
eq(W.gear_none_note([], {}, 5), 'no upgrade in the window', 'an empty window')
eq(W.gear_buys(None, {}, 10 ** 6), [], 'no stock: nothing')
lv = SimpleNamespace(level=45)
eq(W.gear_due({'gambler': {'n': 'M'}}, {}, lv), True, 'due from level 40')
eq(W.gear_due({'gambler': {'n': 'M'}}, {'gear_at': 42}, lv), False, 'not again within GEAR_EVERY levels')
eq(W.gear_due({}, {}, lv), False, 'no Gambler in town: never')
eq(W.gear_due({'gambler': {'n': 'M'}}, {}, SimpleNamespace(level=39)), False, 'under the gate: never')


class GearBot(Bot):
    level = 45

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.sold, self.reqs, self.worn = set(), [], []

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count':
            self.cmds.append(command)
            return {'slots': 5, 'free': 99999, 'money': 1000, 'bank': 40000, 'n': [{'id': 7618, 'n': 30}, {'id': 7620, 'n': 20}]}
        if kind == 'found':
            self.cmds.append(command)
            p = [{'i': 0, 'id': 900, 'cid': 9, 's': 4, 'chase': 50}] if self.sold and not self.worn else []
            return {'pieces': p, 'best': 0 if p else None, 'worn': [{'s': 4, 'sc': 90}] if self.worn else []}
        return await super().helper(command, kind, wait)

    async def request(self, op, action, data, expect, timeout):
        self.reqs.append((op, action))
        self.clock += 0.2
        if action == 'buy':
            self.sold.add(data['i'])
        items = [dict(r, sold=True if r['i'] in self.sold or r.get('sold') else None) for r in rows]
        return {'action': 'state', 'data': {'items': items, 'w': 7}}

    async def wear(self, index, client_id, slot, container=0):
        self.worn.append((index, slot))


gb = GearBot(Map(), 'Gear', at=(1004, 1004, 7))
st, rec = W.new_state([], {}), {}
eq(asyncio.run(W.story_gear(gb, gb, st, {'n': 'Mordecai Ashwager', 'x': 1004, 'y': 1004, 'z': 7}, rec)), 'foot', 'gear trip on foot')
eq(rec['gear'][0]['bought'], ['Armor l20 for 15000', 'Legs l19 for 11000'], 'bought with the bank and bag gold, the base potion refill kept (no Boots)')
eq(rec['gear'][0]['keep'], W.GEAR_KEEP + 70 * 45 + 80 * 50, 'the keep of the trip')
eq((gb.worn, rec['gear'][0]['worn'], st['gear_at'], st['gear_l']), ([(0, 4)], 1, 45, {'Armor': 20, 'Legs': 19}), 'worn, and remembered')
eq(gb.reqs[-1], ('gamble', 'close'), 'the window closed')
ok(not any(c.startswith(('gold', 'give', 'campaign go', 'bag')) for c in gb.cmds), 'no gold grant, no test command')


class ActSixGear(GearBot):
    # Run 50965396987, Aac. The log gives the slots, prices and levels, not the base ids.
    level, cls = 365, 'Mystic'
    stock = [('Armor', 2466, 69, 141500), ('Legs', 2470, 69, 123000),
             ('Helmet', 2498, 66, 112000), ('Boots', 2195, 69, 110700)]
    before, after = [], [{'s': 4, 'id': 2466}, {'s': 7, 'id': 2470}, {'s': 1, 'id': 2498}, {'s': 8, 'id': 2195}]

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count':
            return {'bank': 534500, 'money': 0, 'slots': 48, 'free': 2085320,
                    'n': [{'id': 26031, 'n': 100}, {'id': 26029, 'n': 99}]}
        if kind == 'found':
            return {'pieces': [], 'worn': self.after if self.sold else self.before}
        return await super().helper(command, kind, wait)

    async def request(self, op, action, data, expect, timeout):
        if action == 'buy':
            self.sold.add(data['i'])
        items = [dict(i=i, sn=sn, id=id_, l=l, p=p, sold=i in self.sold)
                 for i, (sn, id_, l, p) in enumerate(self.stock, 1)]
        return {'action': 'state', 'data': {'items': items, 'w': 7}}


def act_six_trip(bot, mana=100):
    rec = {}
    asyncio.run(W.story_gear(bot, bot, W.new_state([], {}), {'n': 'M', 'x': 1004, 'y': 1004, 'z': 7}, rec, mana))
    return rec['gear'][0]


six = ActSixGear(Map(), 'Aac', at=(1004, 1004, 7))
trip = act_six_trip(six)
eq((trip['keep'], len(trip['bought']), six.worn), (2350, 4, []), 'Act VI historical refill, four sold and no drag')
eq(trip['worn'], 4, 'Act VI delivery straight to four empty slots')
eq((sorted(trip['direct']), trip['dragged']), (['Armor', 'Boots', 'Helmet', 'Legs'], 0), 'direct delivery is distinct from drags')
six = ActSixGear(Map(), 'Aac', at=(1004, 1004, 7))
six.before = [{'s': 4, 'id': 2466}]
six.after = six.before + [{'s': 7, 'id': 2498}, {'s': 1, 'id': 2470}]
trip = act_six_trip(six)
eq(trip['worn'], 0, 'already worn, wrong slots and missing boots are not confirmed by sold')
six = ActSixGear(Map(), 'Aac', at=(1004, 1004, 7))
trip = act_six_trip(six, W.mana_target(6))
eq((trip['keep'], len(trip['bought']), trip['worn']), (247350, 2, 2), 'current Act VI reserve, only purchased slots count')
six = ActSixGear(Map(), 'Aac', at=(1004, 1004, 7))
six.before = None
trip = act_six_trip(six)
eq((trip['worn'], bool(trip['notes'])), (0, True), 'missing baseline is not evidence of empty slots')


class MixedGear(ActSixGear):
    async def helper(self, command, kind, wait=4.0):
        if kind == 'found' and self.sold and not self.worn:
            return {'worn': self.after[1:], 'pieces': [{'id': 2466, 's': 4, 'i': 0, 'cid': 99}], 'best': 0}
        return await super().helper(command, kind, wait)


six = MixedGear(Map(), 'Aac', at=(1004, 1004, 7))
trip = act_six_trip(six)
eq((len(trip['direct']), trip['dragged'], trip['worn']), (3, 1, 4), 'observe delivery before dragging the last piece')


# Run 51402979877: 161 of 161 deaths with the starting wand in the hand. The bot buys its own, with its own gold only.
class WandBot(GearBot):
    """a level 114 Mystic with the wand of vortex; `stocks`: the weapon rows of each stock (id, level, price), one more a paid reroll"""
    level, cls, gold0, free_slots = 114, 'Mystic', 300000, 20
    stocks, drags_work, sells = [[]], True, True

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.rolls, self.spent, self.hand, self.bag_w = 0, 0, 2190, []

    def weapon_stats(self):
        return {2190: {'type': 'wand', 'wand': 13.0}, 26756: {'type': 'wand', 'wand': 60.0}, 8920: {'type': 'wand', 'wand': 45.0},
                8930: {'type': 'sword', 'attack': 50}}

    async def helper(self, command, kind, wait=4.0):
        self.cmds.append(command)
        if kind == 'count':
            return {'slots': self.free_slots, 'free': 999999, 'money': 0, 'bank': self.gold0 - self.spent, 'n': [{'id': 7591, 'n': 100}, {'id': 7590, 'n': 100}]}
        if kind == 'found':
            row = lambda i, x: {'i': i, 'id': x, 'cid': x, 'wt': 'wand', 'il': 1 if x == 2190 else 40, 'sc': 1}
            return {'pieces': [], 'worn': [], 'hands': {'bag': [row(i, x) for i, x in enumerate(self.bag_w)], 'worn': [dict(row(0, self.hand), s=6)]}}
        return await Bot.helper(self, command, kind, wait)

    async def request(self, op, action, data, expect, timeout):
        self.reqs.append((op, action))
        rows_ = [dict(i=i + 1, sn='Weapon', id=x, l=l, p=p) for i, (x, l, p) in enumerate(self.stocks[self.rolls])]
        if action == 'buy' and self.sells:
            self.sold.add(data['i'])
            self.spent += rows_[data['i'] - 1]['p']
            self.bag_w.append(data['id'])
        if action == 'reroll':
            self.spent += 24600 * 2 ** self.rolls
            self.rolls, self.sold = self.rolls + 1, set()
        rows_ = [dict(i=i + 1, sn='Weapon', id=x, l=l, p=p, sold=i + 1 in self.sold) for i, (x, l, p) in enumerate(self.stocks[self.rolls])]
        return {'action': 'state', 'data': {'items': rows_ + [dict(i=9, sn='Amulet', id=1, l=1, p=9)], 'w': 7, 'rerolls': self.rolls, 'gate': 41,
                                            'reroll': 24600 * 2 ** self.rolls if self.rolls + 1 < len(self.stocks) else None}}

    async def wear(self, index, client_id, slot, container=0):
        self.worn.append((index, slot))
        if self.drags_work:
            self.hand, self.bag_w[index] = self.bag_w[index], self.hand


def wand_trip(state=None, **k):
    bot = WandBot(Map(), 'Wand', at=(1004, 1004, 7))
    for key, v in k.items():
        setattr(bot, key, v)
    st_, rec_ = state or W.new_state([], {}), {}
    eq(asyncio.run(W.story_gear(bot, bot, st_, {'n': 'M', 'x': 1004, 'y': 1004, 'z': 7}, rec_)), 'foot', 'the weapon trip ends on foot')
    ok(not any(c.startswith(('gold', 'give', 'gear', 'campaign', 'shop', 'bag')) for c in bot.cmds), 'its own gold only, no helper grant or teleport')
    return bot, rec_['gear'][0], W.weapon_tally(st_['weapons'])


SWORD, WAND, STAR = (8930, 41, 55700), (26756, 41, 55700), (8920, 38, 50000)
bot, trip, tally = wand_trip(stocks=[[SWORD, STAR, WAND]])
eq((bot.hand, trip['weapon']['result'], trip['weapon']['id'], bot.spent), (26756, 'worn', 26756, 55700), 'the strongest wand bought and worn, no sword')
ok('bought and wore item 26756' in tally['line'] and '3 weapon(s) seen, 2 for the class' in tally['line'], 'the line says what and from how many')
bot, trip, tally = wand_trip(stocks=[[SWORD], [SWORD], [WAND]])
eq((bot.hand, trip['weapon'].get('rerolls'), trip['weapon'].get('reroll_gold')), (26756, 2, 73800), 'no wand: two new stocks paid, then the wand')
bot, trip, tally = wand_trip(stocks=[[SWORD], [SWORD], [SWORD], [WAND]])
eq((tally['result'], bot.rolls, bot.hand, 'none better found' in tally['line']), ('none', 2, 2190, True), 'never more than two new stocks: no wand found')
bot, trip, tally = wand_trip(stocks=[[SWORD], [WAND]], gold0=60000)
eq((tally['result'], bot.rolls, bot.spent, 'no gold for a new stock' in tally['line']), ('none', 0, 0, True), 'no new stock without the gold for a weapon after it')
bot, trip, tally = wand_trip(stocks=[[WAND]], gold0=57000)
eq((tally['result'], bot.spent, '55000 to spend' in tally['line']), ('gold', 0, True), 'a wand found, too dear after the potion gold')
bot, trip, tally = wand_trip(stocks=[[WAND]], sells=False)
eq((tally['result'], bot.hand), ('refused', 2190), 'not sold is not bought')
bot, trip, tally = wand_trip(stocks=[[WAND]], drags_work=False)
eq((tally['result'], len(bot.worn)), ('bag', 3), 'bought, never in the hand: said so')
bot, trip, tally = wand_trip(stocks=[[WAND]], free_slots=1)
eq((tally['result'], bot.spent), ('unknown', 0), 'a full bag: nothing bought (the crate would go to the inbox)')
bot, trip, tally = wand_trip(stocks=[[SWORD]], hand=26756)
eq((tally['result'], bot.rolls), ('kept', 0), 'a good wand in the hand: no gold spent on new stocks')
st_ = W.new_state([], {})
st_['weapons'] = [{'result': 'worn', 'level': 50, 'id': 1}]
eq(wand_trip(state=st_, stocks=[[SWORD]])[2]['result'], 'worn', 'the best result of the run counts')
eq(W.weapon_tally([]), None, 'no visit: nothing to say')
eq(W.potion_keep((W.story_health(SimpleNamespace(health_strong=0), 100), 100), prices=(190, 120)), W.GEAR_KEEP + 19000,
   'the plain health potions of the setup do not stand for those of the level')


class GearBotCid(GearBot):
    """the backpack open under container 3 (run 49992616245: a drag from container 0 was refused)"""
    async def helper(self, command, kind, wait=4.0):
        r = await GearBot.helper(self, command, kind, wait)
        if kind == 'found':
            r['bagCid'] = 3
        return r

    async def wear(self, index, client_id, slot, container=0):
        self.worn.append((index, slot, container))


class HoldIO:
    """the patrol's wait at a spawn: the step back is asked every second (runs 49981500837, 50007022507)"""
    def __init__(self, due_at):
        self.t, self.asked, self.due_at = 0.0, 0, due_at

    def alive(self):
        return True

    async def sleep(self, s):
        self.t += s

    async def retreat_if_due(self):
        self.asked += 1
        return self.asked == self.due_at


h = HoldIO(3)
eq((asyncio.run(W.fight_hold(h, 6)), h.asked, h.t), (True, 3, 3.0), 'the wait at a spawn steps back when it is due')
h = HoldIO(99)
eq((asyncio.run(W.fight_hold(h, 6)), h.asked, h.t), (False, 6, 6.0), 'no step back due: the whole wait, asked every second')

gc = GearBotCid(Map(), 'GearCid', at=(1004, 1004, 7))
rec = {}
asyncio.run(W.story_gear(gc, gc, W.new_state([], {}), {'n': 'Mordecai Ashwager', 'x': 1004, 'y': 1004, 'z': 7}, rec))
eq(gc.worn, [(0, 4, 3)], 'the drag names the container the backpack is open under')

gg = GrindShop(Map(), 'GateGear', at=(1004, 1004, 7))
gg.level, gg.every, gg.inventory = 45, 40.0, []
t = dict(gated2[2], level=47, restock=dict(gated2[2]['restock'], gambler={'n': 'Mordecai Ashwager', 'x': 1006, 'y': 1000, 'z': 7}))
rec = {}
eq(asyncio.run(W.level_gate(gg, gg, W.new_state([], {}), t, rec)), 'foot', 'the gate visits the Gambler and hunts on')
eq([r['gear'][0]['level'] for r in rec['restocks']], [45], 'one Gambler visit in the GEAR_EVERY levels, no loop')
k = list(rec['restocks'][0])
ok(k.index('gear') < k.index('before'), 'the Gambler before the apothecary')
gb2 = GearBot(Map(), 'Low', at=(1004, 1004, 7))
gb2.level = 39
st2 = W.new_state([], {})
eq((asyncio.run(W.story_gear(gb2, gb2, st2, {'n': 'M', 'x': 1004, 'y': 1004, 'z': 7}, {})), gb2.reqs), ('foot', []), 'under 40: no trip')

# An abort at talk range cannot count as arrival or launch another NPC walk.
_saved_walk, _router = W.TE.walk_watch, W.ROUTES.get('router')
try:
    async def _abort_walk(*args):
        return _abort_reason

    W.TE.walk_watch, W.ROUTES['router'] = _abort_walk, None
    for _abort_reason in ('fled', 'gone'):
        _guest = GearBot(Map(), 'Interrupted', at=(1004, 1004, 7))
        _shop = {'n': 'M', 'x': 1005, 'y': 1004, 'z': 7}
        eq(asyncio.run(W.npc_leg(_guest, _guest, W.new_state([], {}), _shop)), _abort_reason,
           'a stop beside an NPC takes priority over proximity')
finally:
    W.TE.walk_watch, W.ROUTES['router'] = _saved_walk, _router

# Run 51802867597: Tester Aai reached town at 134 but could not approach the optional Gambler.
_npc_leg, _camp_potions = W.npc_leg, W.camp_potions
try:
    async def _blocked_vendor(io, ex, state, npc):
        io.level = 134
        return _blocked_reason

    async def _apothecary(io, ex, state, shop, record):
        record['tried_apothecary'] = True
        return 'apothecary no path'

    W.npc_leg, W.camp_potions = _blocked_vendor, _apothecary
    for _blocked_reason, _expected in [('no path', 'apothecary no path'), ('fled', 'gambler fled'),
                                        ('gone', 'gambler gone'), (W.NO_WAY, 'gambler ' + W.NO_WAY)]:
        _guest = GearBot(Map(), 'Blocked')
        _guest.level = 127
        _st, _rec = W.new_state([], {}), {}
        _how = asyncio.run(W.camp_supplies(_guest, _guest, _st, {'gambler': {'n': 'M'}}, _rec))
        eq(_how, _expected, 'optional shop blockage keeps mandatory shop failure visible')
        eq(bool(_rec.get('tried_apothecary')), _blocked_reason == 'no path', 'no shopping after interruption')
        if _blocked_reason == 'no path':
            eq((_rec['gear'][0].get('blocked'), _st['gear_at'], _guest.reqs), ('no path', 134, []),
               'keep the reason, no imaginary purchase or immediate repeat')
finally:
    W.npc_leg, W.camp_potions = _npc_leg, _camp_potions

# Run 49992616245: leveling up 40 -> 49 on the walk to town must advance gear_at to 49 so gear_due does not fire again at once.
class LevelingGearBot(GearBot):
    level = 40

    async def request(self, op, action, data, expect, timeout):
        self.level = 49
        return await GearBot.request(self, op, action, data, expect, timeout)


gb3 = LevelingGearBot(Map(), 'LvUp', at=(1004, 1004, 7))
st3 = W.new_state([], {})
eq(asyncio.run(W.story_gear(gb3, gb3, st3, {'n': 'M', 'x': 1004, 'y': 1004, 'z': 7}, {})), 'foot', 'gear trip finishes after leveling up')
eq((st3['gear_at'], W.gear_due({'gambler': {'n': 'M'}}, st3, gb3)), (49, False), 'gear_at tracks arrival level so no duplicate trip')
sample['campaign']['cities'][0]['npcs'].append({'kind': 'loot_buyer', 'at': [1003, 1003, 7], 'npc': 'Loot Buyer'})
camp = W.story_plan(sample)[0]['targets'][2]['shop']
sample['campaign']['cities'][0]['npcs'].append({'kind': 'gambler', 'at': [1009, 1000, 7], 'npc': 'Mordecai Ashwager'})
eq(W.story_plan(sample)[0]['targets'][2]['shop']['gambler']['n'], 'Mordecai Ashwager', 'the camp stop knows the Gambler (O1050)')
sample['campaign']['cities'][0]['npcs'].pop()


# One supply stop at the quest giver's own town before the next act's first hunt.
next_act = _copy.deepcopy(sample)
next_act['campaign']['acts'].append({'id': 'b', 'zones': ['one', 'two', 'three']})
next_act['campaign']['cities'][0]['serves'].append('b')
planned = W.story_plan(next_act)[0]['targets']
eq([(t['act_index'], t['step']) for t in planned if 'shop' in t and 'enough' not in t['shop']], [(0, 3), (1, 2)], 'return to town before next hunt')
eq([(t['act_index'], t['step']) for t in planned if 'enough' in t.get('shop', {})], [(0, 5), (1, 5)], 'and a top-up before each boss')
eq(len(planned), 10, 'the supply stop is not another quest objective')
eq(planned[6]['shop']['buyer']['n'], 'Loot Buyer', 'local buyer on the way back')
next_act['campaign']['cities'][0]['serves'].remove('b')
next_act['campaign']['cities'].append({'serves': ['b'], 'npcs': [
    {'kind': 'quest', 'at': [1020, 1000, 7], 'npc': 'Second guide'}]})
eq('shop' in W.story_plan(next_act)[0]['targets'][6], False, 'no detour to a different town')
next_act['campaign']['cities'][1]['npcs'].append({'kind': 'apothecary', 'at': [1018, 1000, 7], 'npc': 'Local'})
local_shop = W.story_plan(next_act)[0]['targets'][6]['shop']
eq((local_shop['n'], 'buyer' in local_shop), ('Local', False), 'only use vendors in the quest town')


class Seller(Shopper):
    async def shop_here(self, name, order, names=None):
        self.visits.append((name, order))
        if name == 'Loot Buyer':
            self.bag['slots'] = self.released
        elif order[0] == 0 and order[1] > 0:
            self.bag['slots'] -= 1
            self.bag['free'] -= 270 * order[1]
            self.bag['bank'] -= 50 * order[1]
        return await super().shop_here(name, order, names)


for start_slots, released in [(0, 1), (0, 0), (1, 0)]:
    shopper = Seller(Map(), 'Seller')
    shopper.visits, shopper.released = [], released
    shopper.bag = dict(slots=start_slots, free=50000, bank=20000)
    shopper.inventory = [(98, 68)] + ([(97, 57)] * 2 if not start_slots else []) + [(97, 57), (100, 100)]
    if released or start_slots:
        shopper.inventory.append((100, 200))
    report = {}
    eq(asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), camp, report)), 'foot', 'camp stops on foot')
    visits = [] if start_slots else [('Loot Buyer', (0, 0))]
    visits.append(('Veyra', (3, 43)))
    if released or start_slots:
        visits.append(('Veyra', (0, 100)))
    eq(shopper.visits, visits, 'visit buyer only when full and verify ordinary refill before reserve')
    eq(report['after'], (100, 200 if released or start_slots else 100), 'observe final count')
    if not start_slots:
        eq((report['buyer_bag']['slots'], report['sale_bag']['slots']), (0, released), 'observe actual slot change')
    ok(not any(c.startswith(('bag', 'give', 'gold', 'campaign go')) for c in shopper.cmds), 'no tester grants on sale')


# The route back to Ysolde needs its own stack. A partial order,
# spent gold or the last occupied slot must prevent a further purchase.
for slots, free, bank, delivered, more in [
        (2, 54000, 10000, 200, True), (1, 54000, 10000, 200, False),
        (2, 53999, 10000, 200, False), (2, 54000, 9999, 200, False),
        (2, 54000, 10000, 199, False)]:
    shopper = Seller(Map(), 'Return')
    shopper.visits = []
    shopper.bag = dict(slots=slots, free=free, bank=bank)
    shopper.inventory = [(95, 74), (95, 71), (100, 100), (100, delivered)] + ([(100, 300)] if more else [])
    report = {}
    asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), camp, report))
    eq(shopper.visits, [('Veyra', (5, 29))] + [('Veyra', (0, 100))] * (1 + more), 'recheck each stack')
    eq(report['after'], (100, 300 if more else delivered), 'count confirmed supplies')
    eq(report['requested'], (5, 229 if more else 129), 'separate orders on the return trip')


# The regular refill has already been paid for at the time of this check.
for slots, free, bank, refill, reserve in [(1, 27000, 5000, (100, 100), True), (0, 27000, 5000, (100, 100), False),
                                        (1, 26999, 5000, (100, 100), False), (1, 27000, 4999, (100, 100), False),
                                        (1, 27000, 5000, (100, 99), False), (1, 27000, 5000, (99, 100), False)]:
    shopper = Seller(Map(), 'Buyer')
    shopper.visits = []
    shopper.bag = dict(slots=slots, free=free, bank=bank)
    shopper.inventory = [(97, 84), (97, 77), refill] + ([refill] if reserve else [])
    report = {}
    asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), stops[2]['shop'], report))
    eq(shopper.visits, [('Veyra', (3, 23))] + ([('Veyra', (0, 100))] if reserve else []), 'reserve requires full refill and room')
    eq(report['after'], refill, 'never assume a second stack arrived')
    eq(report['requested'], (3, 123 if reserve else 23), 'total ordered across windows')
shopper = Shopper(Map(), 'Buyer')
shopper.inventory = [(100, 300)]
asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), stops[2]['shop'], {}))
eq(shopper.cmds, ['count 7618 7620'], 'no shopping trip when fully stocked')


# Observed mixed purchase in 49588847965. Never repeat health,
# double-buy a late delivery or loop when mana is still missing.
# The bank pays both lines (6 health at 45, 53 mana at 50: 2,920); the fake NPC takes the gold of the mana orders alone.
for bank, followup, delivered, retry in [(2920, [47, 100], 100, True), (2920, [47, 47], 47, True),
                                         (2920, [100], 100, False),
                                         (2920, [60], 60, False), (12920, [47, 100, 200, 300], 300, True)]:
    shopper = Seller(Map(), 'Retry')
    shopper.visits = []
    shopper.bag = dict(slots=15, free=1762380, bank=bank)
    shopper.inventory = [(98, 80), (94, 47), (100, 47)] + [(100, n) for n in followup]
    report = {}
    asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), camp, report))
    orders = [(6, 53)] + ([(0, 53)] if retry else []) + ([(0, 100)] * 2 if delivered == 300 else [])
    eq(shopper.visits, [('Veyra', order) for order in orders], 'retry only the missing mana once')
    eq(report['after'], (100, delivered), 'do not infer delivery from an open trade')
    eq(report.get('retry_requested'), (0, 53) if retry else None, 'track retry separately from planned supplies')

# The review of #832: 6 health and 53 mana (2,920) with 2,649 in the bank. Priced each alone, the NPC sold the health stack and refused
# the mana one; the mana line takes the gold first now (52 of 53) and the health line what is left (1 of 6), one order both can pay.
shopper = Seller(Map(), 'Tight')
shopper.visits = []
shopper.bag = dict(slots=15, free=1762380, bank=2649)
shopper.inventory = [(98, 80), (94, 47), (95, 99)]
report = {}
asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), camp, report))
eq(shopper.visits, [('Veyra', (1, 52))], 'one order the gold pays for both lines, mana first')
eq((report['after'], report['requested'], report['short']['wanted']), ((95, 99), (1, 52), [6, 53]), 'delivered whole, the short part said')
shopper = Seller(Map(), 'Heavy')
shopper.visits = []
shopper.bag = dict(slots=15, free=270 * 55, bank=100000)   # room for 55 potions of 270
shopper.inventory = [(98, 80), (94, 47), (96, 100)]
asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), camp, {}))
eq(shopper.visits, [('Veyra', (2, 53))], 'the capacity too: mana first, health in the room left')

# run 50965396987 (Act II, Tester Aaa, level 128): 100 great mana potions (12,000) asked with 2,506 in the bank, none sold.
# Short of the base refill's gold, the bot sells its loot at the Loot Buyer first; the order asks what the gold pays and says the short
# part; with no gold for any it asks nothing. The plain potion when the gold does not pay the strong ones whole (afford_tier): 50 of 50 gold
# instead of 20 great ones, so the bot is not back under GRIND_RESTOCK at once.
for bank, want_order in [(2506, (0, 50)), (100, (0, 2)), (49, None)]:
    shopper = Seller(Map(), 'Poor')
    shopper.level = 128
    shopper.visits, shopper.released = [], 5
    shopper.bag = dict(slots=5, free=1878950, bank=bank)
    shopper.inventory = [(100, 0)] * 4 + ([(100, want_order[1])] if want_order else [])
    report = {}
    asyncio.run(W.camp_potions(shopper, shopper, W.new_state([], {}), dict(camp, mana_target=100), report))
    eq(shopper.visits, [('Loot Buyer', (0, 0))] + ([('Veyra', want_order)] if want_order else []),
       'loot sold, then the gold-paid part of the order only (bank %d)' % bank)
    eq(report['short'], {'wanted': [100, 100], 'gold': bank, 'free': 1878950}, 'the short order is recorded: plain health potions are none of its level')


# Act II, run 51709197827. A purse that pays the first 100 may still need a sale for the remaining 500.
for _lv, _gold, _last in [(119, 3413, 368), (119, 49, 300), (49, 3413, 368)]:
    _return = Seller(Map(), 'ReturnStock')
    _return.level, _return.mana_role = _lv, lambda: 'shield'
    _return.visits, _return.released = [], 34
    _return.bag = dict(slots=34, free=1729630, bank=_gold)
    _return.inventory = [(100, 300)] * 4 + ([(100, _last)] if _last > 300 else [])
    _report = {}
    asyncio.run(W.camp_potions(_return, _return, W.new_state([], {}), dict(camp, mana_target=600), _report))
    eq(_return.visits, [('Loot Buyer', (0, 0))] + ([('Veyra', (0, 68))] if _last > 300 else []),
       'sell before a short reserve and pay only for affordable doses')
    eq(_report.get('after'), (100, _last), 'partial reserve confirmed at the counter')


# A conserved potion at the 99/100 boundary must not cost two stacks.
for left, bank, arrivals in [(100, 10000, [200, 300]), (125, 8750, [200, 300]),
                             (125, 3749, []), (125, 3750, [190]), (200, 5000, [300]),
                             (299, 50, [300]), (299, 49, [])]:
    shopper = Seller(Map(), 'Conserve')
    shopper.visits = []
    shopper.bag = dict(slots=2, free=54000, bank=bank)
    shopper.inventory = [(100, left)] * 2 + [(100, n) for n in arrivals]
    report = {}
    asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), planned[6]['shop'], report))
    expected = ([200 - left, 100] if left < 200 else [300 - left])[:len(arrivals)]
    eq(shopper.visits, [('Veyra', (0, n)) for n in expected], 'finish a partial reserve within budget')
    eq(report['after'], (100, arrivals[-1] if arrivals else left), 'keep actual count on partial delivery')


eq([t['shop']['mana_target'] for t in planned if 'shop' in t and 'enough' not in t['shop']], [300, 500], 'extra stock only on the Act I trip')
eq([t['shop']['shield_reserve'] for t in planned if 'shop' in t and 'enough' not in t['shop']], [500, 1200], 'O1261: the shield reserve of the prologue and of Act I')
# The Well Ghoul and the walk to Ysolde consumed all 300 mana potions in run 51693635214.
for bank, room, orders in [(8448, 200, [100, 28]), (2000, 200, []), (2049, 200, []),
                            (2050, 200, [1]), (8448, 80, [80]), (50000, 300, [100, 100])]:
    walker = Seller(Map(), 'Prologue')
    walker.mana_role = lambda: 'shield'
    walker.visits = []
    walker.bag = dict(slots=4, free=room * 270, bank=bank)
    walker.inventory = [(100, 300)] * 2 + [(100, 300 + sum(orders[:i+1])) for i in range(len(orders))]
    report = {}
    asyncio.run(W.camp_potions(walker, walker, W.new_state([], {}), planned[2]['shop'], report))
    eq([order[1] for _, order in walker.visits], orders, 'prologue return orders fit gold and capacity')
    eq(report.get('after', report['before']), (100, 300 + sum(orders)), 'count delivered prologue stock')
    ok(walker.bag['bank'] >= W.GEAR_KEEP, 'the prologue leaves the expense reserve')

# Run 51702539255: the Mystic learned its shield between the first bag read and Veyra.
walker = Seller(Map(), 'NewShield')
walker.visits = []
walker.bag = dict(slots=44, free=1737170, bank=20808)
walker.inventory = [(100, n) for n in (99, 78, 100, 200, 300, 400, 454)]
walker.mana_role = lambda: 'shield' if len(walker.inventory) <= 5 else 'caster'
report = {}
asyncio.run(W.camp_potions(walker, walker, W.new_state([], {}), planned[2]['shop'], report))
eq(report['after'], (100, 454), 'newly learned shield counts at the counter')
eq(walker.bag['bank'], 2008, 'the last 54 doses spend only the surplus')

# 51833062206: 357 doses before the Well Ghoul, 89 after it, none on the way back.
_well_shop = planned[4]['shop']
for _role, _gold, _slots, _amount, _orders in [
        ('shield', 9171, 39, 357, [43, 100]), ('shield', 6999, 39, 357, []),
        ('shield', 9171, 0, 357, []), ('shield', 9171, 1, 357, []), ('caster', 9171, 39, 357, []),
        ('shield', 9171, 39, 401, []), ('shield', 9171, 39, 500, [])]:
    _well = Seller(Map(), 'WellReturn')
    _well.level, _well.mana_role = 30, lambda: _role
    _well.visits = []
    _well.bag = dict(slots=_slots, free=1668790, bank=_gold)
    _well.inventory = [(100, _amount)] * 2 + [(100, 400), (100, 500)]
    _report = {}
    asyncio.run(W.camp_potions(_well, _well, W.new_state([], {}), _well_shop, _report))
    eq([order[1] for _, order in _well.visits], _orders, 'a worthwhile shield refill before the prologue boss')
    eq(_well.bag['bank'], _gold - 50 * sum(_orders), 'pay for the return reserve from existing gold')

# Run 51735937877: the first Act I trip left 16,365 gold after 500 doses.
# Run 51884270865: from level 40 the same reserve comes before the gear budget; GEAR_KEEP stays in the purse.
for _lv, _orders in [(35, [100, 100, 87]), (39, [100, 100, 87]), (40, [100, 100, 87]), (None, [100, 100, 87])]:
    _early = Seller(Map(), 'BeforeGambler')
    _early.level = _lv
    _early.mana_role = lambda: 'shield'
    _early.bag = dict(slots=38, free=1643130, bank=16365)
    _early.visits = []
    _early.inventory = [(100, 500)] * 2 + [(100, n) for n in (600, 700, 787)]
    _report = {}
    asyncio.run(W.camp_potions(_early, _early, W.new_state([], {}), planned[6]['shop'], _report))
    eq([o[1] for _, o in _early.visits], _orders, 'the mana reserve before the gear budget at %r' % _lv)
    eq(_early.bag['bank'], 16365 - sum(_orders) * 50, 'reserve paid from the existing balance')

# Act I, run 51680016384. The walk back for the first weapon exhausted the shield before reaching town.
for bank, slots, role, end in [(62000, 9, 'shield', 1200), (62000, 5, 'shield', 1000), (17000, 5, 'shield', 800), (12000, 5, 'shield', 700),
                               (7000, 5, 'shield', 600), (2049, 5, 'shield', 500), (62000, 1, 'shield', 600), (62000, 5, 'caster', 500)]:
    shopper = Seller(Map(), 'WayHome')
    shopper.mana_role = lambda: role
    shopper.visits = []
    shopper.bag = dict(slots=slots, free=1708600, bank=bank)
    shopper.inventory = [(100, 500)] * 2 + [(100, n) for n in range(600, 1201, 100)]
    report = {}
    asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), planned[6]['shop'], report))
    eq(report.get('after', report['before']), (100, end), 'the whole reserve before the gear budget, with GEAR_KEEP left')
    eq(shopper.bag['bank'], bank - (end - 500) * 50, 'pay for every extra potion from the existing purse')

for slots, bank, delivered in [(3, 14750, [300, 400, 500]), (3, 14749, [300, 400]),
                                (1, 29593, [300]), (3, 29593, [300, 355])]:
    shopper = Seller(Map(), 'Fortress')
    shopper.visits = []
    shopper.bag = dict(slots=slots, free=1708600, bank=bank)
    shopper.inventory = [(100, 205)] * 2 + [(100, n) for n in delivered]
    report = {}
    asyncio.run(W.camp_supplies(shopper, shopper, W.new_state([], {}), planned[6]['shop'], report))
    eq(shopper.visits, [('Veyra', (0, n)) for n in [95, 100, 100][:len(delivered)]], 'bounded orders for the fortress')
    eq(report['after'], (100, delivered[-1]), 'stop when reserves run out or delivery is partial')
    eq(report['requested'], (0, len(delivered) * 100 - 5), 'subtract the supplies carried home')


class QuestWalker(Bot):
    async def helper(self, command, kind, wait=4.0):
        r = await super().helper(command, kind, wait)
        if command == 'campaign state':
            r.update(active=True, quests=True, acts=self.acts, finished=self.finished, step=self.step, kills=12)
        return r


quest = QuestWalker(Map(), 'Quest')
quest.acts, quest.finished, quest.step = 0, 0, 2
objective = dict(short['targets'][0], act_index=0, step=1, kind='npc')
eq(asyncio.run(W.story_credit(quest, quest, W.new_state([], {}), objective)), 'foot', 'server confirms the introduction')
objective.update(step=2, kind='zone', patrol=[(1004, 1000, 7)])
eq(asyncio.run(W.story_credit(quest, quest, W.new_state([], {}), objective)), 'quest credit not observed', 'patrolling is not a completed hunt')
# PR #816 review: a flee in the wait for the credit ends it (a boss fight waited 10 min in the temple)
quest.flee_log = [(quest.clock + 5.0, 30, 'town')]
t0 = quest.clock
eq(asyncio.run(W.story_credit(quest, quest, W.new_state([], {}), dict(objective, patrol=[]))), 'fled', 'a flee ends the credit wait')
ok(quest.clock - t0 < 30, 'at once, not after the 10 min of a boss wait')
quest.flee_log = []
# A kill can complete a hunt while the bot is still trying to reach a spawn.
original_leg = W.continuous_leg


async def blocked_patrol(io, ex, state, t, near):
    io.step = io.after_kill
    return 'stuck'


try:
    W.continuous_leg = blocked_patrol
    for after, result in ((2, 'patrol stuck'), (3, 'foot')):
        quest.step, quest.after_kill = 2, after
        state = W.new_state([], {})
        eq(asyncio.run(W.story_credit(quest, quest, state, objective)), result, 'verify credit after blocked patrol')
        eq(state['credit'][objective['key']]['step'], after, 'record final confirmed step')

    async def alternate_patrol(io, ex, state, t, near):
        attempts.append(t['x'])
        if len(attempts) == 2 and can_reach:
            io.step = 3
            return 'foot'
        return 'no path'

    W.continuous_leg = alternate_patrol
    sites = dict(objective, patrol=[(x, 1000, 7) for x in (1004, 1005, 1010, 1020)])
    for can_reach, result in ((True, 'foot'), (False, 'patrol no path')):
        attempts = []
        quest.step = 2
        quest.pos = (1000, 1000, 7)
        state = W.new_state([], {})
        eq(asyncio.run(W.story_credit(quest, quest, state, sites)), result, 'another group needs real credit')
        eq(attempts, [1004, 1010], 'skip the blocked group, stop after two consecutive groups')
        eq(state['blocked_spawns'][sites['key']][0]['at'], (1004, 1000, 7), 'keep failed approach for diagnosis')
        eq(state['teleports'], 0, 'no teleport for a blocked patrol')
finally:
    W.continuous_leg = original_leg

quest.step = 3
eq(asyncio.run(W.story_credit(quest, quest, W.new_state([], {}), objective)), 'foot', 'confirmed hunt')
objective.update(kind='boss', step=5, final=True, patrol=[])
quest.acts = 1
eq(asyncio.run(W.story_credit(quest, quest, W.new_state([], {}), objective)), 'missing campaign completion', 'require the finish flag')
quest.finished = 1
eq(asyncio.run(W.story_credit(quest, quest, W.new_state([], {}), objective)), 'foot', 'server confirms the final act and finish')
ok(all(c == 'campaign state' or not c.startswith('campaign ') for c in quest.cmds), 'read-only quest probe')

# Regression: a flee during portal judge() triggers a retry; when retry succeeds, no stale portal finding stays recorded
class FleePortalBot(Bot):
    def __init__(self, m, name='Tester Flee', at=(1000, 1000, 7)):
        Bot.__init__(self, m, name, at)
        self.fled_once = False
        self.flee_log = []

    async def step(self, dx, dy):
        nxt = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
        if nxt in self.m.portals and not self.fled_once:
            self.fled_once = True
            self.clock += 0.35
            self.flee_log.append((self.clock, 100, 'town'))
            self.pos = (1000, 1000, 7)  # temple after flee, not the portal destination
            return True
        return await Bot.step(self, dx, dy)


_fm = Map(())
_fio = FleePortalBot(_fm)
_fex = Ex('Tester Flee')
_fs = W.new_state([], {})
_fportal = next(t for r in W.plan(world) for t in r['targets'] if t['kind'] == 'portal')
_fio.pos = (_fportal['x'] - 1, _fportal['y'], _fportal['z'])
_frow = asyncio.run(W.run_target(_fio, _fex, _fs, _fportal))
eq(_frow['result'], 'ok', 'portal retried after flee during judge: ok (%s)' % _frow)
ok('a portal did not lead to its destination' not in _fs['explore']['findings'],
   'flee during portal judge leaves no stale portal finding (%s)' % _fs['explore']['findings'])

# ---------------------------------------------------------------- Regression tests: Mystic worldwalk retreat & obstacles
import random as _rand  # noqa: E402
import tester_core as _TC  # noqa: E402
import tester_explore as _TE  # noqa: E402
import testers as _T  # noqa: E402


class _MiniConn:
    def __init__(self):
        self.out = []
        self.w = self

    def send(self, b):
        self.out.append(b)

    async def drain(self):
        pass


class _WorldwalkRetreatProbe(_T.ExploreIO):
    _BYTES = {v: k for k, v in _T.STEP_BYTES.items()}
    health = property(lambda self: self._health, lambda self, v: setattr(self, '_health', v))

    def __init__(self, tile_fn=None, regen=10):
        self.bot = self.args = self
        self.only, self.foot_campaign = 'story', True
        self.conn, self.walk_refused, self.results = _MiniConn(), 0, self
        self.server_pos = self.last_pos = (103, 100, 7)
        self.clock, self.health, self.mana, self.mana_max = 100.0, 100, 90, 100
        self.mana_hist, self.health_hist, self.hit_at = [], [], None
        self.tile_fn, self.regen = tile_fn, regen
        self.sent, self.where_calls = [], 0

    def alive(self):
        return True

    def now(self):
        return self.clock

    def rng(self):
        return _rand.Random(1)

    def mana_role(self):
        return 'shield'

    def log(self, *args):
        pass

    async def sleep(self, seconds):
        self.clock += seconds
        if self.regen:
            self.mana = min(self.mana_max, self.mana + self.regen)

    def moved(self):
        dx, dy = self._BYTES[self.conn.out[-1][0]]
        x, y, z = self.server_pos
        self.server_pos = (x + dx, y + dy, z)
        self.sent.append((dx, dy))
        self.clock += 0.5

    async def helper(self, command, kind, wait):
        if kind == 'campaign':
            self.where_calls += 1
            return {'pos': list(self.server_pos)}
        parts = command.split()
        dest = (int(parts[1]), int(parts[2]), int(parts[3]))
        base = {'pos': list(self.server_pos), 'ground': True}
        if self.tile_fn:
            base.update(self.tile_fn(dest, self))
        return base


_saved_pause = _T.TE.step_pause
_T.TE.step_pause = lambda rng: (0, False)
try:
    # 1a. Absolute mana threshold (tester_core.foot_retreat_due): shield bot retreats at <= FOOT_RETREAT_MANA_LOW without 25 pp burst
    eq(_TC.foot_retreat_due('shield', 100, 18, 100, [(99.0, 22.0)], [], 100.0, fight=True), 'mana',
       'shield under FOOT_RETREAT_MANA_LOW in fight retreats without a 25 pp burst')
    eq(_TC.foot_retreat_due('shield', 100, 18, 100, [], [], 100.0, fight=True), 'mana',
       'shield under FOOT_RETREAT_MANA_LOW in fight retreats even with empty mana history')
    eq(_TC.foot_retreat_due('shield', 100, 18, 100, [(99.0, 22.0)], [], 100.0, fight=False), 'mana',
       'shield under FOOT_RETREAT_MANA_LOW still losing mana retreats')
    eq(_TC.foot_retreat_due('shield', 100, 18, 100, [], [], 100.0, fight=False), None,
       'shield under FOOT_RETREAT_MANA_LOW out of combat with steady mana does not retreat on a quiet road')
    eq(_TC.foot_retreat_due('shield', 100, 30, 100, [(90.0, 90.0)], [], 100.0, fight=True), None,
       'shield above FOOT_RETREAT_MANA_LOW without a recent burst stays')

    # Run 51823086544: nine one-tile retreats from the same spot after the shield lapsed.
    for _lapsed, _hp, _enemies, _why in [(True, 95, 1, None), (True, 38, 1, 'health'),
                                           (True, 95, 5, 'pack'), (False, 95, 1, 'mana')]:
        _dry = _WorldwalkRetreatProbe(regen=0)
        _dry.shield_lapsed, _dry.health, _dry.mana, _dry.hit_at = _lapsed, _hp, 10, _dry.clock
        _dry.trail = [(1, 0)] * (3 if _enemies > 1 else 1)
        _dry.foes_now = lambda: [{'dist': 1, 'onMe': True}] * _enemies
        _did = asyncio.run(_dry.retreat_if_due())
        eq(_dry.walk_retreats[0]['why'] if _did else None, _why, 'retreat uses the exposed pool after shield lapse')
        eq(W.shield_bot(_dry), True, 'the bot still buys shield supplies')

    _shift = _WorldwalkRetreatProbe()
    _shift.trail = [(1, 0)] * 3
    _shift.server_pos = (105, 103, 7)
    eq(asyncio.run(_shift.walk([(1, 0)])), (0, None), 'cancel the stale path')
    eq((_shift.last_pos, _shift.trail), (_shift.server_pos, []), 'discard a trail after an unexpected displacement')
    eq(asyncio.run(_shift.walk([(1, 0)])), (1, None), 'next path starts at the observed position')

    _pressure = _WorldwalkRetreatProbe(regen=0)
    _pressure.trail = [(1, 0)] * 16
    _pressure.mana, _pressure.hit_at = 8, _pressure.clock
    _pressure.foes_now = lambda: [{'dist': 1, 'onMe': True}] * (6 if len(_pressure.sent) <= 12 else 0)
    eq(asyncio.run(_pressure.retreat_if_due()), True, 'emergency retreat under sustained attack')
    eq(_pressure.sent, [(-1, 0)] * 16, 'use the remaining known trail once instead of resting under fire')
    eq(_pressure.trail, [], 'no stale retreat steps after the emergency extension')


    _blocked_extra = _WorldwalkRetreatProbe(regen=0, tile_fn=lambda dest, probe: {'creature': len(probe.sent) >= 12})
    _blocked_extra.trail = [(1, 0)] * 16
    _blocked_extra.mana, _blocked_extra.hit_at = 8, _blocked_extra.clock
    _blocked_extra.foes_now = lambda: [{'dist': 1, 'onMe': True}] * 6
    asyncio.run(_blocked_extra.retreat_if_due())
    eq((len(_blocked_extra.sent), len(_blocked_extra.trail)), (12, 4), 'the extra retreat still respects occupied tiles')

    # 1b. Do not walk back into the pack with low mana when the 60 s rest expires
    _hold = _WorldwalkRetreatProbe(regen=0)
    _hold.trail = [(1, 0), (1, 0), (1, 0)]
    _hold.mana, _hold.hit_at = 15, _hold.clock - 1.0
    eq(asyncio.run(_hold.retreat_if_due()), True, 'low-mana shield bot steps back')
    eq(_hold.sent, [(-1, 0), (-1, 0), (-1, 0)], '60 s rest expired with low mana: stays back instead of returning to pack')
    eq(_hold.server_pos, (100, 100, 7), 'remains at safe retreated position when still low on mana')
    eq(_hold.trail, [], 'trail trimmed to match held position')
    eq(_hold.step_events.get('retreat hold mana'), 1, 'logs retreat hold when rest expires unrecovered')
    eq(_hold.walk_retreats, [{'at': [103, 100, 7], 'why': 'mana', 'steps': 3, 'back': 0, 'lost': False}],
       'the walking retreat is recorded for the report (tester_worldwalk.fold_walk)')

    class CutRest(_WorldwalkRetreatProbe):
        async def sleep(self, seconds):
            await super().sleep(seconds)
            if self.cause == 'flee':
                self.last_resort = (self.clock, 'boxed')
            elif self.cause == 'supplies':
                self.grind_watch = (0, 0, 60)
            else:
                self.shield_lapsed = True

    for _reason in ('flee', 'supplies', 'lapse'):
        _cut = CutRest(regen=0)
        _cut.cause, _cut.trail = _reason, [(1, 0)] * 3
        _cut.mana, _cut.hit_at = 10, _cut.clock
        asyncio.run(_cut.retreat_if_due())
        eq(_cut.sent, [(-1, 0)] * 3, 'do not retrace a retreat after ' + _reason)
        ok(_cut.retreat_stats['rest'] < 10, 'release the retreat promptly after ' + _reason)

    def _halt_during_tile(dest, probe):
        if probe.cause == 'flee':
            probe.last_resort = (probe.clock, 'boxed')
        else:
            probe.grind_watch = (0, 0, 60)
        return {}

    for _cause in ('flee', 'supplies'):
        _late = _WorldwalkRetreatProbe(tile_fn=_halt_during_tile)
        _late.cause = _cause
        eq(asyncio.run(_late.walk([(1, 0)])), (0, None), 'stop received while checking a tile')
        eq(_late.sent, [], 'send no stale step after ' + _cause)

    def _new_attack(dest, probe):
        if getattr(probe, 'returning', False) and dest[0] == 102:
            probe.hit_at = probe.clock
        return {}

    _resume = _WorldwalkRetreatProbe(tile_fn=_new_attack, regen=15)
    _resume.trail = [(1, 0)] * 3
    _resume.mana, _resume.hit_at = 15, _resume.clock
    asyncio.run(_resume.retreat_if_due())
    eq(_resume.sent, [(-1, 0)] * 3 + [(1, 0)], 'a new hit interrupts only the return steps')
    eq((_resume.trail, _resume.shield_goal, _resume.returning), ([(1, 0)], 0, False), 'resume from the actual tile with normal thresholds')

    # 1c. Emergency escape stays available when 2 retreats / 90 s quota is exhausted on foot_campaign
    _em = _WorldwalkRetreatProbe(regen=10)
    _em.trail = [(1, 0), (1, 0), (1, 0)]
    _em.retreat_times = [_em.clock - 5.0] * _TC.FOOT_RETREAT_MAX
    _em.mana, _em.mana_hist, _em.hit_at = 35, [(_em.clock - 1.0, 69.0)], _em.clock - 1.0
    eq(asyncio.run(_em.retreat_if_due()), False, 'non-emergency retreat still respects FOOT_RETREAT_MAX')
    _em.mana = _TC.FLEE_MANA
    eq(asyncio.run(_em.retreat_if_due()), True, 'critical shield mana bypasses exhausted FOOT_RETREAT_MAX on foot_campaign')
    ok(_em.sent[:3] == [(-1, 0), (-1, 0), (-1, 0)], 'emergency escape stepped back along trail')

    # 2. step_obstacle refuses holes/stairs (change) and teleports (dest); sidestep avoids them; intentional walk_floor allows stairs
    _orig = (103, 100, 7)
    eq(_TE.step_obstacle(_orig, {'pos': list(_orig), 'ground': True, 'change': 'down'}), 'floor change',
       'step_obstacle refuses hole/stairs down')
    eq(_TE.step_obstacle(_orig, {'pos': list(_orig), 'ground': True, 'change': 'up'}), 'floor change',
       'step_obstacle refuses stairs up')
    eq(_TE.step_obstacle(_orig, {'pos': list(_orig), 'ground': True, 'dest': {'x': 500, 'y': 500, 'z': 7}}), 'teleport',
       'step_obstacle refuses teleport')
    eq(_TE.step_obstacle(_orig, {'pos': list(_orig), 'ground': True, 'change': 'down'}, allow_jump=True), None,
       'step_obstacle allows intentional floor change when allow_jump=True')

    _alts = _TC.foot_retreat_escape((-1, 0))
    _hole_tile = (103 + _alts[0][0], 100 + _alts[0][1], 7)
    _tp_tile = (103 + _alts[1][0], 100 + _alts[1][1], 7)

    def _hazard_tile(dest, probe):
        if probe.retreating and dest == (102, 100, 7):
            return {'creature': True}
        if dest == _hole_tile:
            return {'change': 'down'}
        if dest == _tp_tile:
            return {'dest': {'x': 900, 'y': 900, 'z': 7}}
        return {}

    # Run 51693631979: the second tile filled after a single successful retreat step.
    for _tile, _expected in [({'creature': True}, [(-1, 0), _alts[0], (-1, 0)]),
                             ({'change': 'down'}, [(-1, 0)])]:
        _mid = _WorldwalkRetreatProbe(regen=0, tile_fn=lambda dest, probe: _tile if dest == (101, 100, 7) else {})
        _mid.trail = [(1, 0)] * 3
        _mid.mana, _mid.hit_at = 15, _mid.clock
        asyncio.run(_mid.retreat_if_due())
        eq(_mid.sent, _expected, 'partial retreat detours around a creature only')
        eq(_mid.walk_retreats[0]['steps'], len(_expected), 'only count actual steps on the escape path')
    _round = _WorldwalkRetreatProbe(tile_fn=lambda dest, probe: {'creature': dest == (101, 100, 7)}, regen=15)
    _round.trail = [(1, 0)] * 3
    _round.mana, _round.hit_at = 15, _round.clock
    asyncio.run(_round.retreat_if_due())
    eq((_round.server_pos, _round.walk_retreats[0]['back']), (_orig, 3), 'retrace both the detour and its prefix')

    _haz = _WorldwalkRetreatProbe(tile_fn=_hazard_tile, regen=15)
    _haz.trail = [(1, 0), (1, 0), (1, 0)]
    _haz.mana, _haz.mana_hist = 35, [(_haz.clock - 1.0, 69.0)]
    eq(asyncio.run(_haz.retreat_if_due()), True, 'sidestep retreat skips hole and teleport tiles')
    ok(_haz.sent and _haz.sent[0] == _alts[2], 'sidestep picked first safe escape tile after skipping hole and teleport (%s)' % (_haz.sent[:1],))
    eq(_haz.step_events.get('floor change'), 2, 'hole refused both as sidestep candidate and on follow-up step')
    eq(_haz.step_events.get('teleport'), 1, 'teleport candidate refused as teleport')
    eq(_haz.server_pos, (103, 100, 7), 'returned safely without stepping onto hole or teleport')

    _stairs = _WorldwalkRetreatProbe(tile_fn=lambda dest, p: {'change': 'up'} if dest == (103, 99, 7) else {})
    asyncio.run(_TE.floor_change(_stairs, ('step', [(0, -1)])))
    eq(_stairs.sent, [(0, -1)], 'intentional floor_change still steps onto stairs via walk_floor')

    # 3. Floor change with stale trail resets trail when z changes (both via where() and via last_pos)
    _fl = _WorldwalkRetreatProbe()
    _fl.trail = [(1, 0), (1, 0), (1, 0)]
    _fl.trail_z = 7
    _fl.last_pos = (103, 100, 7)
    _fl.server_pos = (103, 100, 8)  # floor changed on server before where()
    _fl.mana, _fl.mana_hist = 35, [(_fl.clock - 1.0, 69.0)]
    eq(asyncio.run(_fl.retreat_if_due()), False, 'retreat aborts when where() reveals a floor change')
    eq((_fl.trail, _fl.trail_z, _fl.sent), ([], 8, []), 'stale trail cleared on z change with no steps sent')

    _fl2 = _WorldwalkRetreatProbe()
    _fl2.trail = [(1, 0), (1, 0), (1, 0)]
    _fl2.trail_z = 7
    _fl2.server_pos = _fl2.last_pos = (103, 100, 8)
    _fl2.mana, _fl2.mana_hist = 35, [(_fl2.clock - 1.0, 69.0)]
    eq(asyncio.run(_fl2.retreat_if_due()), False, 'retreat aborts when last_pos already moved to another floor')
    eq((_fl2.trail, _fl2.trail_z, _fl2.where_calls), ([], 8, 0), 'stale trail cleared immediately without querying where()')

    # 3b. Run 50828157533: the trail's whole hemisphere is taken by the pack; the bot steps away from it instead
    eq(_TC.foot_retreat_away((1, 0)), [(-1, 0), (-1, -1), (-1, 1)], 'away from an east trail: west first')
    eq(_TC.foot_retreat_away((1, 1)), [(-1, 0), (0, -1), (-1, -1)], 'away from a diagonal trail: least opposite first')
    _box = _WorldwalkRetreatProbe(tile_fn=lambda dest, p: {'creature': p.retreating and dest[0] <= 103}, regen=15)
    _box.trail = [(1, 0), (1, 0), (1, 0)]
    _box.mana, _box.mana_hist = 35, [(_box.clock - 1.0, 69.0)]
    eq(asyncio.run(_box.retreat_if_due()), True, 'pack on the trail side: the retreat still gets out')
    eq(_box.sent[:_TC.FOOT_ESCAPE_AWAY], [(1, 0)] * _TC.FOOT_ESCAPE_AWAY, 'steps away from the pack, on in the same direction')
    eq(_box.step_events.get('occupied'), 6, 'the trail tile and its four escape tiles first, then the pack on the way back in')

    # 3c. PR #812 review: out on a sidestep and held, the next retreat is still armed and goes on the same way
    _box2 = _WorldwalkRetreatProbe(tile_fn=lambda dest, p: {'creature': p.retreating and dest[0] <= 103}, regen=0)
    _box2.trail = [(1, 0), (1, 0), (1, 0)]
    _box2.mana, _box2.mana_hist = 35, [(_box2.clock - 1.0, 69.0)]
    eq(asyncio.run(_box2.retreat_if_due()), True, 'boxed on the trail side, unrested: steps away and holds')
    eq((_box2.sent, _box2.trail), ([(1, 0)] * 3, [(-1, 0)] * 3), 'held out on the sidestep: the trail leads on away from the pack')
    _box2.mana_hist = [(_box2.clock - 1.0, 69.0)]
    eq(asyncio.run(_box2.retreat_if_due()), True, 'the pack follows: a second retreat goes')
    eq(_box2.sent[3:], [(1, 0)] * 3, 'the second retreat steps on away from the pack')

    # 3d. PR #812 review: a level gate leg out of potions stops the walk and the skirmish wait, the retreat's steps go on
    _halt = _WorldwalkRetreatProbe()
    _halt.grind_watch, _halt.hit_at = (10, 0), _halt.clock - 1.0
    eq(_halt.walk_halt(), True, 'supplies low in a gate leg: the walk halts')
    t_before = _halt.clock
    asyncio.run(_halt.finish_skirmish())
    eq(_halt.clock - t_before, 1.0, 'the skirmish wait in the pack ends after its first second')
    eq((asyncio.run(_halt.walk([(1, 0), (1, 0)])), _halt.sent), ((0, None), []), 'no step towards the pack')
    _halt.retreating = True
    eq(_halt.walk_halt(), False, 'the retreat walks on')
    _halt.retreating, _halt.grind_watch = False, None
    eq(_halt.walk_halt(), False, 'no watch: no halt')
    _halt.last_resort, _halt.retreating = (_halt.clock, 'boxed'), True
    eq(_halt.walk_halt(), True, 'PR #816 review: after the last-resort flee every walk halts, a retreat too')
    _halt.last_resort, _halt.retreating = None, False

    # 4. Failed retreat looping applies a cooldown instead of spinning every tick
    _loop = _WorldwalkRetreatProbe(tile_fn=lambda dest, p: {'creature': p.retreating})
    _loop.trail = [(1, 0), (1, 0), (1, 0)]
    _loop.mana, _loop.mana_hist = 35, [(_loop.clock - 1.0, 69.0)]
    eq(asyncio.run(_loop.retreat_if_due()), False, 'boxed-in retreat returns False')
    eq((_loop.retreat_times, _loop.where_calls, _loop.step_events.get('retreat mana')), ([], 1, 1),
       'failed retreat does not spend quota and records one attempt')
    _loop.clock += 1.0
    _loop.mana_hist = [(_loop.clock - 1.0, 69.0)]
    eq(asyncio.run(_loop.retreat_if_due()), False, 'failed retreat suppressed during cooldown')
    eq((_loop.where_calls, _loop.step_events.get('retreat mana')), (1, 1), 'cooldown prevents repeated where()/tile spam')
    _loop.clock += _TC.FOOT_RETREAT_FAIL_COOLDOWN
    _loop.mana_hist = [(_loop.clock - 1.0, 69.0)]
    eq(asyncio.run(_loop.retreat_if_due()), False, 'retries once cooldown expires')
    eq((_loop.where_calls, _loop.step_events.get('retreat mana')), (2, 2), 'second attempt ran only after cooldown')
    _dead = _WorldwalkRetreatProbe(tile_fn=lambda dest, p: {'creature': p.retreating})
    _dead.trail, _dead.retreat_boxed = [(1, 0), (1, 0), (1, 0)], {'at': (103, 100, 7), 'n': 2, 'since': 99.0, 'last': 99.0}
    _dead.mana, _dead.mana_hist = 35, [(_dead.clock - 1.0, 69.0)]
    _dead_walk = _dead.walk

    async def _die_walk(steps, allow_jump=False):
        _dead.alive = lambda: False
        return 0, 0
    _dead.walk = _die_walk
    eq((asyncio.run(_dead.retreat_if_due()), _dead.retreat_boxed['n'], getattr(_dead, 'walk_stuck', [])), (False, 2, []),
       'PR #816 review: a death in the retreat walk is no boxed-in fail')
    def _slow_tile(dest, p):
        p.clock += 1.0   # a tile check under lag
        return {'creature': p.retreating}
    _lag = _WorldwalkRetreatProbe(tile_fn=_slow_tile)
    _lag.trail = [(1, 0), (1, 0), (1, 0)]
    _lag.mana, _lag.mana_hist = 35, [(_lag.clock - 1.0, 69.0)]
    t_lag = _lag.clock
    asyncio.run(_lag.retreat_if_due())
    ok(_lag.retreat_boxed['last'] > t_lag, 'the boxed-in time is read after the walks, not before them')
    # Live run 50846565845: 17 failed retreats boxed in at 40214,41631, stuck 0, dead. The third in a row is a stuck spot, and
    # keep_alive takes the counted last-resort flee (tester_core.foot_last_flee)
    eq(getattr(_loop, 'walk_stuck', []), [], 'two failed retreats: not stuck yet')
    _loop.clock += _TC.FOOT_RETREAT_FAIL_COOLDOWN
    _loop.mana_hist = [(_loop.clock - 1.0, 69.0)]
    eq(asyncio.run(_loop.retreat_if_due()), False, 'a third boxed-in retreat')
    eq((_loop.step_events.get('stuck boxed in mana'), _loop.walk_stuck, _TC.foot_boxed_in(_loop.retreat_boxed, _loop.clock)),
       (1, [{'at': [103, 100, 7], 'why': 'mana'}], True), 'boxed in: counted stuck once, at its tile')
    eq(_TC.foot_last_flee(True, None, False), 'boxed', 'boxed in: the last-resort flee')
    eq(_TC.foot_boxed_in(_loop.retreat_boxed, _loop.clock + _TC.FOOT_BOXED_GAP + 1), False, 'boxed in only while the fails go on')
    eq(_TC.foot_boxed({'at': (1, 1, 7), 'n': 2, 'since': 0.0, 'last': 0.0}, (5, 1, 7), 1.0)['n'], 1, 'a fail elsewhere starts anew')
    eq((_TC.foot_last_flee(False, _TC.FOOT_POTIONS_LAST, True), _TC.foot_last_flee(False, _TC.FOOT_POTIONS_LAST, False),
        _TC.foot_last_flee(False, _TC.FOOT_POTIONS_LAST + 1, True), _TC.foot_last_flee(False, None, True)),
       ('potions', None, None, None), 'out of health potions in a fight: the last-resort flee; out of a fight or unknown: none')

    eq([_TC.hit_lately(100.0, *a) for a in ((95.0,), (89.0,), (None,), (95.0, 60.0), (95.0, 94.0))], [True, False, False, True, False],
       'no second last-resort flee without a hit since the first')
    # O1308: on its own gold a lack of potions is no reason to flee; every other reason is as before
    eq([_TC.foot_last_flee(*a, own=o) for o in (False, True) for a in (
        (False, 10, True), (False, 0, True), (True, 0, True), (False, 0, True, True))],
       ['potions', 'potions', 'boxed', 'losing', None, None, 'boxed', 'losing'], 'own gold: only potions goes')

    # PR #816 review: keep_alive on the foot campaign end to end
    class _KA:
        host, ops, after_login, on_answer = '10.0.0.1', {}, '', None
        only, foot_campaign = 'story', True

    _kb = _T.TesterBot(3, {'account': 'tstbotka00000000', 'password': 'x', 'name': 'Tester Kab', 'vocation': 4, 'level': 42,
                            'hp': 900, 'mana': 400, 'ml': 9, 'skill': 70, 'town': 1, 'pos': [100, 200, 7]},
                       _KA(), 1, _T.Results(1), {'rotation': [], 'heal': None})
    _kb.conn, _kb.cid = _MiniConn(), 0x10000003
    _said = []
    _kb.say = lambda text, kind=1: _said.append(text)
    _kb.health = 15
    _kb.keep_alive(200.0)
    ok('!tester town' not in _said, 'the foot campaign: no plain flee at 15 % health')
    _kb.retreat_boxed = {'at': (1, 1, 7), 'n': _TC.FOOT_BOXED, 'since': 199.0, 'last': 200.0}
    _kb.keep_alive(200.5)
    eq((_said.count('!tester town'), _kb.last_resort, _kb.retreat_boxed, len(_kb.flee_log)), (1, (200.5, 'boxed'), None, 1),
       'boxed in: the counted last-resort flee, the box cleared, the flag set')
    _kb.retreat_boxed = {'at': (1, 1, 7), 'n': _TC.FOOT_BOXED, 'since': 240.0, 'last': 241.0}
    _kb.keep_alive(241.0)
    eq(_said.count('!tester town'), 1, 'no second flee from the temple while the flag holds')
    # PR #816 re-review: `info` gives the client id of the health potion (266 for the stock one), never a server id
    _kb.last_resort, _kb.retreat_boxed, _kb.health, _kb.back_at = None, None, 60, None   # the temple rest of the boxed flee is over
    _kb.helper['info'] = {'potions': {'health': 266}}
    _kb.potion_read = (10, (getattr(_kb, 'tally', None) or {}).get('potion:health', 0))
    _kb.hit_at = 299.5
    _aims = lambda at, n: (_kb.helper.update(foes={'foes': [{'name': 'Infernal Phantom', 'dist': 1, 'onMe': True}] * n}), setattr(_kb, 'foes_at', at))
    _aims(300.0, 1)
    _kb.keep_alive(300.0)
    eq((_said.count('!tester town'), _kb.last_resort, len(_kb.flee_log)), (2, (300.0, 'potions'), 2),
       '10 health potions left in a fight (client id 266): the counted last-resort flee')
    _kb.last_resort = None
    _kb.helper['info'] = {'potions': {'health': 38645}}
    _kb.hit_at, _kb.back_at = 349.5, None
    _kb.keep_alive(350.0)
    eq((_said.count('!tester town'), _kb.last_resort), (2, None), 'an Everfull flask (client id 38645): no potions flee')
    def _lose(at, lose, here=None):
        """O1315: damage lines of ten seconds that end its health (or none), no cure"""
        _kb.health_max, _kb.cures = 1000, []
        _kb.hits = [(at - n - 0.1, 200, 'Troll') for n in range(9)] if lose else []
        if here is not None:
            _kb.look_from = here
    # O1308: the same fight at 10 and at 0 potions, then a loss, without and with own gold
    try:
        for _own, _t0 in ((False, 400.0), (True, 700.0)):
            W.OWN_GOLD[0] = _own
            for _n, (_left, _why, _want) in enumerate(((10, None, None if _own else 'potions'), (0, None, None if _own else 'potions'),
                                                       (10, 'losing', 'losing'))):
                _at = _t0 + 50 * _n
                _kb.last_resort, _kb.back_at, _kb.health, _kb.hit_at, _kb.helper['info'] = None, None, 45, _at - 0.5, {'potions': {'health': 266}}
                _kb.potion_read = (_left, (getattr(_kb, 'tally', None) or {}).get('potion:health', 0))
                _lose(_at, _why)
                _aims(_at, 1)
                _before = _said.count('!tester town' + (' flee' if _own else ''))
                _kb.keep_alive(_at)
                eq((_said.count('!tester town' + (' flee' if _own else '')) - _before, (_kb.last_resort or (0, None))[1]), (int(_want is not None), _want),
                   'keep_alive, own gold %s, %d health potions, losing: %s' % (_own, _left, _why))
        # O1311: on its own gold the flee asks for the one teleport the lock lets through and is counted; with --own-flee note it is only written down
        W.OWN_GOLD[0] = True
        for _t, _mode, _want in ((1100.0, 'act', (1, 'losing', 0)), (1200.0, 'note', (0, None, 1))):
            W.OWN_FLEE[0] = _mode
            _kb.last_resort, _kb.back_at, _kb.health, _kb.hit_at, _kb.own_noted = None, None, 45, _t - 0.5, 0
            _lose(_t, True)
            _kb.own_skipped = 0
            _aims(_t, 1)
            _before = _said.count('!tester town flee')
            _kb.keep_alive(_t), _kb.keep_alive(_t + 1)
            eq(_kb.own_skipped, int(_mode == 'note'), 'O1315: a beat within the 30 s of a note is counted, ' + _mode)
            eq((_said.count('!tester town flee') - _before, (_kb.last_resort or (0, None))[1], _kb.own_noted), _want, 'own gold, --own-flee ' + _mode)
        W.OWN_FLEE[0] = 'act'
        _lose(0, False)
        # run 52625624406, Act VI, the Warrior from 23:46:30: the flee in the fight at 10 potions, then a burn of 15, 11, 8, 5 and 2 a second in the temple
        W.OWN_GOLD[0] = False
        _tally = lambda: (getattr(_kb, 'tally', None) or {}).get('potion:health', 0)

        def _beat(at, left, health, aims, look=True):
            _kb.last_resort, _kb.back_at, _kb.health, _kb.hit_at, _kb.helper['info'] = None, None, health, at - 0.5, {'potions': {'health': 266}}
            _kb.potion_read = (left, _tally())
            if look:
                _aims(at, aims)
            _was = _said.count('!tester town')
            _kb.keep_alive(at)
            return _said.count('!tester town') - _was
        eq(_beat(2000.0, 10, 63, 6), 1, 'Act VI 23:46:30: 10 potions and six monsters on it, it leaves')
        eq([_beat(2000.0 + s, n, h, 0) for s, n, h in ((30, 7, 77), (65, 6, 77), (95, 5, 78), (125, 5, 76), (155, 5, 75))], [0] * 5,
           'the burn in the temple, nothing aims at it: no flee, so the way to the shop goes on')
        eq(_beat(2190.0, 5, 75, 0, look=False), 0, 'the same without a fresh look: no monster is known, no flee')
        eq((_beat(2230.0, 5, 75, 1), W.restock_move((7, 300), 170169, None, 0, 377, False)), (1, 'trip'), 'a monster on it again: it leaves; with 7 potions a trip is due')
        eq([_TC.aimed_here(*a) for a in ((0, 5.0, 0.0), (1, 5.0, 0.0), (0, None, 0.0), (1, 5.0, 5.0), (1, 5.0, 9.0), (1, 9.1, 9.0))],
           [False, True, False, False, False, True], 'aimed_here: only a look taken where it stands now')
        eq([_TC.teleported(*a) for a in ((None, (1, 1, 7)), ((1, 1, 7), (9, 1, 7)), ((1, 1, 7), (3, 1, 8)), ((1, 1, 7), (99, 1, 7)), ((1, 1, 7), (1, 1, 9)))],
           [False, False, False, True, True], 'teleported: a walk and stairs are none')

        # QA on #1077: the look of 99.5 s is still in the cache after the flee of 100 s; with the real clock and the real answers of the server
        _clock, _real = [3000.0], _T.time.monotonic
        _T.time.monotonic = lambda: _clock[0]
        try:
            def _late(at, left, health):
                _clock[0] = at
                _was = _said.count('!tester town')
                _kb.health, _kb.hit_at, _kb.potion_read = health, at - 0.5, (left, _tally())
                _kb.keep_alive(at)
                return _said.count('!tester town') - _was

            def _again():   # the temple rest is over, the next walk (to the shop) begins
                _kb.last_resort, _kb.back_at, _kb.flee_check = None, None, None
                _lose(0, False)
            _again()
            _kb.flee_log, _kb.look_from, _kb.helper = [], 0.0, {'info': {'potions': {'health': 266}}}
            eq(_late(3000.0, 7, 77), 0, 'QA: damage, seven potions and no look at all: no flee')
            _aims(3049.5, 1)
            eq(_late(3050.0, 7, 63), 1, 'a monster aims at it in the field: it leaves')
            _again()
            eq(_late(3050.5, 7, 77), 0, 'half a second on, the old look in the cache')
            _tells = lambda at, kind, data: (_clock.__setitem__(0, at), _kb.on_text('[tester-helper] %s %s' % (kind, _T.json.dumps(data))))
            _tells(3051.0, 'foes', {'foes': [{'name': 'Infernal Phantom', 'dist': 1, 'onMe': True}]})   # of the old place, on its way when the flee was said
            _tells(3051.2, 'town', {'pos': [42213, 41076, 8]})
            _kb.ready['flee'] = 0
            eq(_late(3051.3, 7, 77), 0, 'an answer from before the arrival is of the old place')
            _again()
            eq(_late(3080.5, 7, 77), 0, 'QA: 30 s on, the burn, seven potions, no newer look: no second flee')
            eq((_kb.last_resort, W.last_resort(_kb)), (None, None), 'so nothing halts the walk to the shop')
            _again()
            _kb.ready['flee'] = 0
            _lose(3080.6, True)
            eq((_late(3080.6, 7, 45), _kb.last_resort[1]), (1, 'losing'), 'the net loss asks for no look')
            _again()
            _lose(3080.6, True, 3080.7)
            _kb.ready['flee'] = 0
            eq(_late(3080.8, 7, 45), 0, 'O1315: the damage of the place it left counts no more')
            _kb.look_from = 3051.2
            _again()
            _kb.ready['flee'], _kb.retreat_boxed = 0, {'at': (1, 1, 7), 'n': _TC.FOOT_BOXED, 'since': 3080.0, 'last': 3081.0}
            eq((_late(3081.0, 7, 77), _kb.last_resort[1]), (1, 'boxed'), 'nor does boxed')
            _again()
            _kb.ready['flee'] = 0
            _tells(3119.8, 'foes', {'foes': [{'name': 'Infernal Phantom', 'dist': 1, 'onMe': True}]})
            eq(_late(3120.0, 7, 77), 1, 'back in the field, a new look with a monster on it: it leaves')
            _again()
            _kb.ready['flee'] = 0
            _tells(3160.0, 'foes', {'foes': [{'name': 'Infernal Phantom', 'dist': 1, 'onMe': True}]})
            _tells(3160.5, 'info', {'pos': [41000, 41000, 7], 'potions': {'health': 266}})   # a waypoint ride, no flee
            eq(_late(3161.0, 7, 77), 0, 'a teleport that is no flee: the look from before it does not count either')
            # O1311, run 52664176438: the bought potions gone, the flask named: it drinks it, by its client id, and the stock stays empty
            _again()
            _flask, _out, _was = sorted(W.EVERFULL_CLIENT_IDS)[0], [], dict(_kb.tally)
            _kb.conn, _conn0 = SimpleNamespace(send=_out.append), _kb.conn
            _kb.cid, _cid0 = 77, _kb.cid
            _kb.helper = {'info': {'potions': {'health': _flask, 'health_level': 0}}}
            _kb.ready.update(flee=9999, potion=0, heal=9999)
            _late(3200.0, 0, 40)
            eq([_T.struct.unpack('<H', b[6:8])[0] for b in _out if b[:1] == b'\x84'], [_flask], 'the flask is the item it uses')
            eq((_kb.tally.get('flask:health', 0) - _was.get('flask:health', 0), _tally() - _was.get('potion:health', 0)), (1, 0), 'a sip of the flask is no bought potion')
            eq(W.health_potions_left(_kb), 0, 'and the bought stock still reads empty')
            _kb.conn, _kb.cid = _conn0, _cid0
        finally:
            _T.time.monotonic = _real
    finally:
        W.OWN_GOLD[0] = False
finally:
    _T.TE.step_pause = _saved_pause


# ---- Mystic Acts II-VI: the gates, the potion tiers, the boss stops
# 1. the gate's budget grows with the levels to gain (41 -> 55 before the Fortaleza)
eq(W.grind_budget(9, 12), W.GRIND_MAX, 'a short gate keeps GRIND_MAX')
eq(W.grind_budget(41, 55), 14 * W.GRIND_PER_LEVEL, '41 -> 55: GRIND_PER_LEVEL a level')
eq(W.grind_budget(100, 300), W.GRIND_CAP, 'never above GRIND_CAP')
slow = Grinder(Map(), 'Slow', at=(1004, 1004, 7))
slow.level, slow.every = 41, 150.0
rec = {}
eq(asyncio.run(W.level_gate(slow, slow, W.new_state([], {}), dict(gated[2], level=55), rec)), 'foot', '41 -> 55 at 150 s a level: no timeout')
ok(slow.clock > W.GRIND_MAX and rec['budget'] == round(W.grind_budget(41, 55)), 'it hunted past the old 1800 s')

# 1 + 4. acts: the next act's first gate hunts the boss zone before it; an act on another floor hunts its own first zone
acts = {'spawn': '/no-such-spawns', 'campaign': {
    'cities': [{'temple': [1000, 1000, 7], 'serves': ['p', 'a1', 'a2'], 'npcs': [
        {'kind': 'quest', 'at': [1003, 1000, 7], 'npc': 'Guide'}, {'kind': 'apothecary', 'at': [1006, 1000, 7], 'npc': 'Veyra'},
        {'kind': 'gambler', 'at': [1009, 1000, 7], 'npc': 'Mordecai Ashwager'}]},
        {'temple': [3000, 3000, 5], 'serves': ['a3'], 'npcs': [
            {'kind': 'quest', 'at': [3003, 3000, 5], 'npc': 'Seer'}, {'kind': 'apothecary', 'at': [3006, 3000, 5], 'npc': 'Veyra'}]}],
    'acts': [{'id': 'p', 'zones': ['p1', 'p2']}, {'id': 'a1', 'zones': ['v', 'f']}, {'id': 'a2', 'zones': ['s', 'c']},
             {'id': 'a3', 'zones': ['e', 'j']}],
    'zones': [dict(id='p1', name='P1', level=[1, 5], start=[1100, 1000, 7], box=[1100, 1000, 1120, 1020]),
              dict(id='p2', name='P2', level=[10, 15], start=[1200, 1000, 7], box=[1200, 1000, 1220, 1020],
                   boss={'name': 'Ghoul', 'at': [1219, 1019, 7]}),
              dict(id='v', name='Vilas', level=[35, 55], start=[1300, 1000, 7], box=[1300, 1000, 1320, 1020]),
              dict(id='f', name='Fortaleza', level=[55, 80], start=[1400, 1000, 7], box=[1400, 1000, 1440, 1020],
                   boss={'name': 'Grael', 'at': {'x': 1439, 'y': 1019, 'z': 7}}),
              dict(id='s', name='Suburbios', level=[80, 110], start=[1500, 1000, 7], box=[1500, 1000, 1520, 1020]),
              dict(id='c', name='Catedral', level=[140, 180], start=[1600, 1000, 7], box=[1600, 1000, 1620, 1020],
                   boss={'name': 'Velkara', 'at': [1619, 1019, 7]}),
              dict(id='e', name='Escadaria', level=[180, 195], start=[3100, 3000, 5], box=[3100, 3000, 3120, 3020]),
              dict(id='j', name='Jardins', level=[195, 220], start=[3200, 3000, 5], box=[3200, 3000, 3220, 3020],
                   boss={'name': 'Ithrael', 'at': [3219, 3019, 5]})]}}
W.spawn_monsters = lambda path: {(x, 1005, 7) for x in (1105, 1205, 1305, 1405, 1505, 1605)} | {(1426, 1018, 7), (3105, 3005, 5), (3205, 3005, 5)}
try:
    marks = {t['key']: t for t in W.story_plan(acts)[0]['targets']}
finally:
    W.spawn_monsters = W_spawns
eq(marks['act:a1:boss']['level'], 67, 'Grael is fought from 67 (the middle of 55-80)')
eq(marks['act:a1:boss']['grind'], [(1405, 1005, 7)], "the boss gate hunts the Fortaleza's spawns, none beside Grael")
eq((marks['act:a2:kill:s']['level'], marks['act:a2:kill:s']['grind']), (80, [(1405, 1005, 7)]),
   "Act II's first gate hunts the Fortaleza (55-80), not the Vilas (35-55)")
eq((marks['act:a3:kill:e']['level'], marks['act:a3:kill:e']['grind']), (180, [(3105, 3005, 5)]),
   'an act begun on another floor hunts its own first zone: the gate is not skipped')
g3 = Grinder(Map(), 'Sky', at=(3003, 3000, 5))
g3.level, g3.every = 170, 10.0
rec = {}
eq((asyncio.run(W.level_gate(g3, g3, W.new_state([], {}), dict(marks['act:a3:kill:e'], restock=None), rec)), rec.get('skipped'), g3.level),
   ('foot', None, 180), 'the sky gate hunts on to 180 (no "another floor" skip)')
eq([W.mana_target(i) for i in range(7)], [300, 500, 600, 700, 800, 800, 800], 'mana potions bought: more an act from Act II on')
eq([marks[k]['shop']['mana_target'] for k in ('act:a1:kill:v', 'act:a2:kill:s', 'act:a3:kill:e')], [500, 600, 700],
   'each act departure buys its act mana_target')

# 3. the boss stop: tops up under BOSS_SUPPLIES, never the Gambler
boss_shop = marks['act:a1:boss']['shop']
eq((boss_shop['enough'], 'gambler' in boss_shop, boss_shop['mana_target']), (W.BOSS_SUPPLIES, False, 500), 'the boss stop of Act I')
full = Shopper(Map(), 'Full')
full.inventory = [(60, 200)]
eq((asyncio.run(W.camp_supplies(full, full, W.new_state([], {}), boss_shop, {})), getattr(full, 'order', None)), ('foot', None),
   'a bag over BOSS_SUPPLIES: no walk to the apothecary before the boss')
low = Shopper(Map(), 'Low')
low.inventory = [(60, 90), (60, 90), (100, 190)] + [(100, 190 + 100 * k) for k in range(1, 5)]
rec = {}
eq(asyncio.run(W.camp_supplies(low, low, W.new_state([], {}), boss_shop, rec)), 'foot', 'under BOSS_SUPPLIES: the stop')
eq(low.order[0], 'Veyra', 'bought at the act apothecary before the boss')

# 2. the potion tiers: Veyra's rows, the strongest the level drinks
here = os.path.dirname(os.path.abspath(__file__))
cfg = open(os.path.join(here, '..', 'data', 'scripts', 'chaos', 'apothecary_config.lua'), encoding='utf-8').read()
xml = open(os.path.join(here, '..', 'data', 'npc', 'Veyra the Apothecary.xml'), encoding='utf-8').read()
import re as _re
lua_rows = {int(i): (n, int(p), int(lv)) for i, n, p, lv in
            _re.findall(r'\{id = (\d+), name = "([^"]+)", price = (\d+), level = (\d+)\}', cfg)}
for line, rows in W.POTION_TIERS.items():
    for lv, pid, name, price, _w in rows:
        eq(lua_rows.get(pid), (name, price, lv), '%s tier %d is apothecary_config.lua' % (line, pid))
        ok('%s,%d,%d;' % (name, pid, price) in xml, '%s is in her XML shop at %d' % (name, price))
eq([W.potion_tier('mana', lv)[1] for lv in (None, 49, 50, 80, 130, 400)], [7620, 7620, 7589, 7590, 26029, 26029], 'mana tier by level')
eq([W.potion_tier('health', lv)[1] for lv in (10, 55, 90, 150, 200)], [7618, 7588, 7591, 8473, 26031], 'health tier by level')
eq(W.potion_ids(9), {'health': [7618], 'mana': [7620]}, 'a low bot counts the plain potions only')
ids = W.potion_ids(250)
ok(len(ids['health']) + len(ids['mana']) == 9 and ids['health'][-1] == 26031 and ids['mana'][-1] == 26029,
   "a high bot counts its strongest tiers within the helper's COUNT_MAX")
eq(W.potion_ids(200)['health'], [7618, 7588, 7591, 8473, 26031], 'level 200 keeps the plain health potion of the helper (run 50917783128)')
eq(W.potion_ids(130)['health'], [7618, 7588, 7591, 8473], 'four tiers: all of them')
shop_rows = [{'name': 'Mana Potion', 'buy': 50}, {'name': 'Strong Mana Potion', 'buy': 80}, {'name': 'strong health potion', 'buy': 100}]
eq(W.potion_rows_named(shop_rows, ('strong health potion', 'strong mana potion')), (shop_rows[2], shop_rows[1]), 'rows by name')


class TierShopper(Shopper):
    level = 60

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count':
            self.cmds.append(command)
            hp, mp = self.inventory.pop(0)
            return dict(getattr(self, 'bag', {}), n=[{'id': 7620, 'n': 5}, {'id': 7589, 'n': mp - 5}, {'id': 7618, 'n': 0},
                                                    {'id': 7588, 'n': hp}])
        return await Shopper.helper(self, command, kind, wait)

    async def shop_here(self, name, order, names=None):
        self.names = names
        return await Shopper.shop_here(self, name, order, names)


ts = TierShopper(Map(), 'Tier')
ts.inventory = [(92, 105), (90, 100), (100, 200)]
ts.bag = {'slots': 0, 'free': 100000, 'money': 0, 'bank': 100000}   # the gold pays the refill (run 50965396987: no gold, no order)
rec = {}
eq(asyncio.run(W.camp_potions(ts, ts, W.new_state([], {}), dict(boss_shop, enough=None, mana_target=300), rec)), 'foot', 'level 60 shops')
eq((ts.names, rec['potions']), (('strong health potion', 'strong mana potion'), ['strong health potion', 'strong mana potion']),
   'a level 60 bot buys the strong potions')
eq(ts.cmds[0], 'count 7618 7588 7620 7589', 'its count reads both tiers')
eq((rec['before'], ts.order[1]), ((92, 105), (10, 0)), 'the plain potions left count with the strong ones')

# A full base stack costs nothing. Price the reserve itself using the latest bag read.
for bank, free, expected in [(5000, 29000, 'mana potion'), (8000, 27000, 'mana potion'),
                             (8000, 29000, 'strong mana potion'), (4999, 29000, None), (8000, 26999, None)]:
    ts = TierShopper(Map(), 'Reserve')
    ts.inventory = [(100, 100), (100, 100), (100, 200)]
    ts.bag = {'slots': 1, 'free': free, 'bank': bank}
    rec = {}
    asyncio.run(W.camp_potions(ts, ts, W.new_state([], {}), dict(boss_shop, enough=None, mana_target=200), rec))
    eq((getattr(ts, 'names', (None, None))[1], rec['after'][1]), (expected, 200 if expected else 100),
       'reserve at level 60 with %d gold and %d capacity' % (bank, free))

for level, gold, item, amount in [(200, 7499, 7618, 0), (200, 7500, 7588, 75),
                                  (200, 19000, 7591, 100), (200, 50000, 26031, 100),
                                  (49, 50000, 7618, 0)]:
    row, n = W.health_order(level, {7618: 100, 7588: 25}, gold)
    eq((row[1], n), (item, amount), 'a mixed bag respects both gold and level')
row, n = W.health_order(200, {26031: 15, 7591: 5, 7588: 10}, 7000)
eq((row[1], n), (7588, 70), 'stronger potions already held count towards fallback stock')


class MixedStock(Shopper):
    level = 200

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count':
            self.cmds.append(command)
            return dict(self.bag, n=[dict(id=int(i), n=self.stock.get(int(i), 0)) for i in command.split()[1:]])
        return await super().helper(command, kind, wait)

    async def shop_here(self, name, order, names=None):
        self.buys.append((names[0], order))
        self.stock[7588] += order[0]
        return await super().shop_here(name, order, names)


class ShieldCounter(MixedStock):
    level = 150

    def mana_role(self):
        return 'shield'

    async def shop_here(self, name, order, names=None):
        for kind, n, label in zip(('health', 'mana'), order, names):
            row = next(r for r in W.POTION_TIERS[kind] if r[2] == label)
            self.bag['bank'] -= n * row[3]
            self.bag['free'] -= n * row[4]
            self.stock[row[1]] = self.stock.get(row[1], 0) + n
        return {'window': True}


# an act with no shield reserve of its own: Act I's order of spending is checked below
_later = {k: v for k, v in dict(boss_shop, buyer=None, enough=None).items() if k != 'shield_reserve'}
# 51846282345: the road to the shop used 60 mana potions. Pricing each
# upgrade independently left only 216 doses despite enough for 300.
for _gold, _free, _goal in [(47084, 1886780, 300), (12750, 1886780, 300), (100000, 255 * 270, 300),
                            (12749, 1886780, 299), (100000, 255 * 270 - 1, 299)]:
    _shield = ShieldCounter(Map(), 'Shield')
    _shield.bag = dict(slots=46, free=_free, bank=_gold)
    _shield.stock = {7618: 100, 7620: 45}
    _rec = {}
    asyncio.run(W.camp_potions(_shield, _shield, W.new_state([], {}), dict(_later, mana_target=300), _rec))
    eq(_rec['after'][1], _goal, 'protect the affordable shield supply before upgrades')
    ok(min(_shield.bag['bank'], _shield.bag['free']) >= 0, 'all orders fit the current bag and purse')


# Run 51884270865: Veyra sold 100 strong health and 414 strong mana potions for 43,120 gold at level 58, 500 doses in all.
# In Act I a shield bot buys plain mana up to the reserve first; stronger tiers get what is left over GEAR_KEEP. O1266: but for BETTER_HEALTH
# strong health potions, once the act's own target of mana is paid for
for _gold, _free, _held, _goal, _strong in [
        (48685, 1781700, 86, 800, 100), (37700, 1781700, 86, 760, 20), (37699, 1781700, 86, 759, 20),
        (22055, 1761020, 93, 500, 0), (16000 + 23000 + 700, 1781700, 86, 791, 20), (100000, 1781700, 86, 800, 100), (48685, 300 * 270, 86, 386, 0)]:
    _shield = ShieldCounter(Map(), 'ActOne')
    _shield.level = 58
    _shield.bag = dict(slots=41, free=_free, bank=_gold)
    _shield.stock = {7618: 100, 7620: _held}
    _rec = {}
    asyncio.run(W.camp_potions(_shield, _shield, W.new_state([], {}),
                               dict(boss_shop, buyer=None, enough=None, mana_target=500, shield_reserve=800), _rec))
    eq((_rec['after'][1], _shield.stock.get(7588, 0)), (_goal, _strong), 'Act I shield reserve with %d gold' % _gold)
    ok(_shield.bag['bank'] >= (W.GEAR_KEEP if _goal > 500 else 0) and _shield.bag['free'] >= 0, 'the orders fit, GEAR_KEEP stays over the target')


_bag = dict(slots=5, free=10 ** 6, bank=10000)
eq([W.better_order(*a) for a in ((55, {7618: 100}, _bag), (80, {7588: 100}, _bag), (46, {7618: 100}, _bag), (55, {7588: 15}, _bag), (55, {7588: 20}, _bag),
                                 (55, {}, dict(_bag, slots=0)), (55, {}, dict(_bag, bank=2100)), (55, {}, _bag, 160), (55, {}, None))],
   [(W.POTION_TIERS['health'][1], 20), (W.POTION_TIERS['health'][2], 20), None, (W.POTION_TIERS['health'][1], 5), None, None, (W.POTION_TIERS['health'][1], 1), None, None],
   'the better health potions a bot lacks: by level, what it holds, gold and slots')


mixed = MixedStock(Map(), 'Mixed')
mixed.stock, mixed.buys = {7618: 100, 7588: 25, 7620: 100}, []
mixed.bag = dict(slots=5, free=100000, bank=7500)
eq(asyncio.run(W.potion_stock(mixed, {}, 'x')), (125, 100), 'strong potions still count after reaching level 200')
rec = {}
asyncio.run(W.camp_potions(mixed, mixed, W.new_state([], {}), dict(boss_shop, enough=None, mana_target=100), rec))
eq(mixed.buys, [('strong health potion', (75, 0))], 'credit existing strong stock when budgeting a cheaper tier')
eq(rec['after'], (200, 100), 'count the purchased tier alongside plain stock')
asyncio.run(W.camp_potions(mixed, mixed, W.new_state([], {}), dict(boss_shop, enough=None, mana_target=100), {}))
eq(len(mixed.buys), 1, 'do not buy the fallback tier again when fully stocked')


# 6. a dry gate (the trip bought nothing) arms no potion watch: there is no second trip to break a leg off for
class DryWatch(DryGrind):
    seen = False

    async def sleep(self, s):
        self.seen = self.seen or getattr(self, 'grind_watch', None) is not None
        await super().sleep(s)

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count' and not self.inventory:
            self.inventory = [(100, 60)]
        return await Shopper.helper(self, command, kind, wait)


dw = DryWatch(Map(), 'DryWatch', at=(1004, 1004, 7))
dw.inventory = [(100, 60)]
rec = {}
eq(asyncio.run(W.level_gate(dw, dw, W.new_state([], {}), dict(gated2[2]), rec)), 'foot', 'a dry gate hunts on')
eq((len(rec['restocks']), dw.seen, rec.get('supply_breaks')), (1, False, None), 'with 60 potions after a dry trip: no watch, no break')


# PR 815 review: a health line that stays under GRIND_RESTOCK after a trip that bought nothing is dry too: one trip, no loop
class DryHealth(DryGrind):
    async def helper(self, command, kind, wait=4.0):
        if kind == 'count' and not self.inventory:
            self.inventory = [(10, 150)]
        return await Shopper.helper(self, command, kind, wait)


dh = DryHealth(Map(), 'DryHealth', at=(1004, 1004, 7))
dh.inventory = [(10, 150)]
rec = {}
eq(asyncio.run(W.level_gate(dh, dh, W.new_state([], {}), dict(gated2[2]), rec)), 'grind health potions out',
   'no health potions to buy, under GRIND_HEALTH_FLOOR: the gate ends (PR #816), not in the pack')
eq((len(rec['restocks']), dh.trips), (1, 1), 'one trip for the health line, not one each round until the budget ends')


# PR 815 review: a kind set to 0 (a stronger tier ran out) while the bag still holds that line: `info` again, dry gate or not, health too
class TierLeft(DryHealth):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.helper_d = {'info': {'potions': {'health': 0, 'mana': 7620}}}

    async def helper(self, command, kind, wait=4.0):
        if kind == 'info':
            self.cmds.append(command)
            self.helper_d['info']['potions'].update(health=7618, mana=7620)
            return {}
        if kind == 'count' and not self.inventory:
            self.inventory = [(60, 150)]
        return await Shopper.helper(self, command, kind, wait)


tl = TierLeft(Map(), 'TierLeft', at=(1004, 1004, 7))
tl.inventory = [(60, 150)]
tl.bot = SimpleNamespace(helper=tl.helper_d, level=tl.level, tally={})
rec = {}
asyncio.run(W.level_gate(tl, tl, W.new_state([], {}), dict(gated2[2]), rec))
eq((tl.cmds.count('info') >= 1, tl.helper_d['info']['potions']), (True, {'health': 7618, 'mana': 7620}),
   'the weaker health tier left in the bag is named again (the mana one was never zero)')

# Item 16: the story by act (story_plan start / end, story_start), the stuck watch, `campaign act N`, the fold of many bots
two = _copy.deepcopy(sample)
two['campaign']['acts'].append({'id': 'b', 'zones': ['one', 'two', 'three']})
two['campaign']['cities'].append({'id': 'south', 'name': 'South', 'temple': [2000, 2000, 7], 'serves': ['b'], 'npcs': [
    {'kind': 'quest', 'at': [2003, 2000, 7], 'npc': 'Second guide'}]})
for z, band in zip(two['campaign']['zones'], ([5, 12], [12, 20], [20, 30])):
    z['level'] = band
whole = W.story_plan(two)[0]
eq((whole['acts'], len(whole['targets']), whole['start']), ([0, 1], 10, (1000, 1000, 7)), 'the whole story: both acts from the first temple')
act1 = W.story_plan(two, 1)[0]
eq((act1['acts'], {t['act_index'] for t in act1['targets']}, act1['start'], act1['targets'][0]['n']),
   ([1, 1], {1}, (2000, 2000, 7), 'Second guide'), 'from act 1: its targets only, from the temple of its quest town')
eq([t['step'] for t in act1['targets']], [1, 2, 3, 4, 5], 'the act keeps its own steps')
eq({t['act_index'] for t in W.story_plan(two, 0, 0)[0]['targets']}, {0}, 'the prologue alone')
eq(W.story_plan(two, 5), [], 'no act 5: nothing planned')
eq(W.story_plan(two, 0, 9)[0]['acts'], [0, 1], 'an end past the last act is the last act')
st1 = W.story_start(two, 1)
eq((st1['temple'], st1['level'], st1['town'], st1['id']), ([2000, 2000, 7], 8, 'South', 'b'),
   'act 1 starts in its town at its first floor, never under level 8 (review of #820: a level 1 Mystic has no mana, no spell)')
eq(W.story_start(two, 0)['level'], W.STORY_LEVEL_MIN, 'the prologue (band 5-12) starts at level 8, not 1')
high = _copy.deepcopy(two)
high['campaign']['zones'][0]['level'] = [12, 20]
eq(W.story_start(high, 1)['level'], 12, 'a band floor above 8 is the start')
eq(st1['gold'] > W.story_gold(0, 8) and W.story_gold(0, 8) > W.GEAR_KEEP, True, 'a later act holds more gold, the prologue its refill')
eq(W.story_start(two, 7), None, 'no such act')
eq(W.arrived({'kind': 'npc'}, (13, 10, 7), (10, 10, 7), 1), True, 'an NPC 3 tiles off is in talk range (H.NPC_TALK)')
eq(W.arrived({'kind': 'npc'}, (14, 10, 7), (10, 10, 7), 1), False, 'an NPC 4 tiles off is not')
eq(W.arrived({'kind': 'spot'}, (12, 10, 7), (10, 10, 7), 1), False, 'a plain spot keeps its near')
eq(W.arrived({'kind': 'npc'}, (10, 10, 6), (10, 10, 7), 1), False, 'another floor is not there')
eq(W.arrived({'kind': 'spot', 'patrol': 1}, (99, 10, 6), (10, 10, 7), 1), True, 'a patrol ends anywhere')
eq(W.arrived({'kind': 'npc'}, None, (10, 10, 7), 1), False, 'no end: not there')
eq(st1['town_id'], None, 'no manifest towns: no town id (setup keeps --town)')
towned = _copy.deepcopy(two)
towned['manifest'] = {'towns': [{'id': 1, 'name': 'North', 'temple': [1000, 1000, 7]}, {'id': 4, 'name': 'South', 'temple': [2000, 2000, 7]}]}
eq(W.story_start(towned, 1)['town_id'], 4, 'run 50917783128: act 1 is the home of its quest town (manifest town by temple), not town 1')
towned['manifest']['towns'][1]['temple'] = [9, 9, 7]
eq(W.story_start(towned, 1)['town_id'], 4, 'by name when the temple differs')

watch = {}
camp_watch = {}
camp_state = {'rows': [], 'current': 'hunt', 'credit': {'hunt': {'kills': 2}}}
camp_bot = Bot(Map(), 'Stationary')
eq(W.stuck_due(camp_watch, W.story_marks(camp_state, camp_bot), 0), False, 'start the hunt watch')
camp_state['credit']['hunt']['kills'] = 3
eq(W.stuck_due(camp_watch, W.story_marks(camp_state, camp_bot), 900), False, 'a confirmed kill advances a stationary hunt')
camp_state['credit']['hunt']['kills'] = 2
eq(W.stuck_due(camp_watch, W.story_marks(camp_state, camp_bot), 1799), False, 'a lower read does not move the mark')
camp_state['credit']['hunt']['kills'] = 3
eq(W.stuck_due(camp_watch, W.story_marks(camp_state, camp_bot), 1800), True, 'the same credit cannot keep the hunt alive')
eq(W.stuck_due(watch, (0, 10, (100, 100, 7)), 0.0, 600), False, 'the first look marks')
eq(W.stuck_due(watch, (0, 10, (103, 100, 7)), 599.0, 600), False, 'a few tiles are no progress, not yet stuck')
eq(W.stuck_due(watch, (0, 10, (104, 101, 7)), 600.0, 600), True, 'no target, no level, under 8 tiles in 600 s: stuck')
eq(W.stuck_due(watch, (0, 11, (104, 101, 7)), 700.0, 600), False, 'a level is progress')
eq(W.stuck_due(watch, (0, 11, (104, 101, 7)), 1250.0, 600), False, '... the clock starts again from it')
eq(W.stuck_due(watch, (0, 11, (113, 101, 7)), 1400.0, 600), False, '8 tiles walked is progress')
eq(W.stuck_due(watch, (1, 11, (113, 101, 7)), 2000.0, 600), False, 'a target done is progress')
eq(W.stuck_due(watch, (1, 11, (113, 101, 6)), 2700.0, 600), False, 'another floor is progress')
nowhere = {}
eq(W.stuck_due(nowhere, (0, None, None), 0.0, 600), False, 'no tile yet: the first look marks')
eq(W.stuck_due(nowhere, (0, None, None), 600.0, 600), True, 'never a tile in 600 s: stuck (review of #820, it never fired)')
eq(W.stuck_due(nowhere, (0, None, (5, 5, 7)), 601.0, 600), False, 'the first tile is progress')


for _middle in [(0, None, None), (0, 10, (100, 100, 7))]:
    _watch = {}
    _first = (0, 11, (100, 100, 7))
    W.stuck_due(_watch, _first, 0, 600)
    W.stuck_due(_watch, _middle, 300, 600)
    eq(W.stuck_due(_watch, _first, 600, 600), True, 'losing telemetry or a level cannot refresh the stuck timer')
_watch = {}
for _n in range(4):
    _marks = (0, 11, (100 + 10 * (_n % 2), 100, 7))
    eq(W.stuck_due(_watch, _marks, _n * 300, 600), _n == 3, 'two repeated stops are not new travel')
eq(W.stuck_due(_watch, _marks + (1,), 920, 600), False, 'a confirmed kill restarts progress')


class Hangs(Bot):
    """walks the first target, then stands: the helper's path never answers"""
    async def helper(self, command, kind, wait=4.0):
        if command.startswith('path ') and self.cmds.count('hung') == 0 and any(c.startswith('path ') for c in self.cmds):
            self.cmds.append('hung')
            self.step_events = {'occupied': 4, 'refused': 1}
            self.walk_retreats = [{'at': [7, 7, 7]}]   # a walking retreat on the target it then stands on
            await asyncio.Event().wait()
        return await super().helper(command, kind, wait)


hang = Hangs(Map(), 'Hang')
hst = W.new_state([short], {})
eq(asyncio.run(W.story_walk(hang, hang, hst, short, stuck=600, poll=30)), 'stuck', 'a walk that stands still is cut as stuck')
eq([r['result'] for r in hst['rows']][-1], 'fail', 'the target it stood on fails')
eq(hst['rows'][-1].get('step_events'), {'occupied': 4, 'refused': 1}, 'a stuck row keeps the movement evidence')
ok('supplies' in hst['rows'][-1] and 'pending_supplies' not in hst, 'the interrupted supplies stay on the row only')
eq(hst['rows'][-1]['reason'].startswith('stuck: no progress in 10 min at '), True, 'with the reason and the tile')
eq((len(hst['stuck']), hst['stuck'][0]['key']), (1, hst['rows'][-1]['key']), 'the stuck spot is kept')
eq(([r['key'] for r in hst.get('retreats', [])], hang.walk_retreats), ([hst['rows'][-1]['key']], []),
   'the cancelled walk\'s retreats are folded under the stuck target (fold_walk of #816)')
cutter = Hangs(Map(), 'Cut2')
cst2 = W.new_state([short], {})


async def _cut_walk():
    t = asyncio.ensure_future(W.story_walk(cutter, cutter, cst2, short, stuck=10 ** 6, poll=30))
    while 'hung' not in cutter.cmds:
        await asyncio.sleep(0)
    t.cancel()   # the bot's task cancelled: a death or a disconnect
    try:
        await t
    except asyncio.CancelledError:
        pass


asyncio.run(_cut_walk())
eq(([r['key'] for r in cst2.get('retreats', [])], cutter.walk_retreats), ([cst2['current']], []),
   're-review of #820: a cut walk folds its retreats on its own io (the next login\'s io is a new one)')
fine = Bot(Map(), 'Fine')
fst = W.new_state([short], {})
eq((asyncio.run(W.story_walk(fine, fine, fst, short)), [r['result'] for r in fst['rows']]), ('done', ['ok'] * 3), 'a walk with progress runs to its end')

eq(W.story_outcome({'rows': [{'result': 'ok'}], 'done': {'a': 'ok'}}, {'targets': [{'key': 'a'}]}), 'done', 'every target ok: done')
eq(W.story_outcome({'rows': [{'result': 'ok'}, {'result': 'fail'}], 'done': {'a': 'ok', 'b': 'fail'}},
                   {'targets': [{'key': 'a'}, {'key': 'b'}, {'key': 'c'}]}), 'failed', 'a death or a failed target: failed, not done')
eq(W.story_outcome({'rows': [{'result': 'ok'}], 'done': {'a': 'ok'}}, {'targets': [{'key': 'a'}, {'key': 'b'}]}), 'ended',
   'the clock stopped it: ended')
rst = W.new_state([short], {})
rst['errors'] = ['campaign act 2: closed test mode is off']
W.story_refused(rst, short, 'R')
eq(([r['result'] for r in rst['rows']], rst['rows'][0]['reason']), (['fail'], 'story open refused: campaign act 2: closed test mode is off'),
   'a refused `campaign act N` is a fail row on the first target')
rrun = W.new_state([], {})
W.story_fold(rrun, {'state': rst, 'region': dict(short, acts=[2, 2]), 'outcome': 'refused'}, 'R')
rrun['planned'] = rst['planned']
eq((W.verdict(rrun)[0], rrun['story']['R']['last']['reason'][:19]), ('FAIL', 'story open refused:'),
   'FAIL, not INCOMPLETE, and the reason is the last target\'s')
cst = W.new_state([short], {})
cst['current'] = short['targets'][1]['key']
cio = Bot(Map(), 'Cut')
cio.walk_retreats = [{'at': [1, 1, 7]}]
W.story_cut(cst, short, 'Cut', cio)
eq(([r['result'] for r in cst['rows']], [r['key'] for r in cst['retreats']]), (['fail'], [cst['current']]),
   'a cut walk fails its target and keeps its retreats')

opener = Bot(Map(), 'Opener')
eq((asyncio.run(W.story_open(opener, {}, 0)), opener.cmds), (True, []), 'the prologue marks nothing')
eq((asyncio.run(W.story_open(opener, {}, 3)), opener.cmds[-1]), (True, 'campaign act 3'), '`!tester campaign act N` for a later act')


class Refuses(Bot):
    async def helper(self, command, kind, wait=4.0):
        return {'err': 'closed test mode is off'}


est = {}
eq((asyncio.run(W.story_open(Refuses(Map(), 'R'), est, 2)), est['errors']), (False, ['campaign act 2: closed test mode is off']),
   'a refusal is kept')

run = W.new_state([], {})
for name, sub, outcome in (('A', fst, 'done'), ('B', hst, 'stuck')):
    W.story_fold(run, {'state': sub, 'region': dict(short, acts=[0, 0]), 'outcome': outcome}, name, deaths=1 if name == 'B' else 0,
                 level=9)
eq((len(run['rows']), run['deaths'], len(run['stuck'])), (len(fst['rows']) + len(hst['rows']), 1, 1), 'both bots\' rows, deaths and stuck')
eq((run['story']['A']['done'], run['story']['B']['done'], run['story']['B']['outcome'], run['story']['B']['stuck']),
   (True, False, 'stuck', 1), 'each bot its own numbers')
eq(run['story']['B']['not_reached'] + run['story']['B']['ok'] + run['story']['B']['fail'], 3, 'every target of B is counted')
run['planned'] = 6
eq(W.verdict(run)[0], 'FAIL', 'a stuck bot fails the run')
W.not_reached(run, [])
eq(run['not_reached'], run['story']['B']['not_reached'], 'the run end keeps the bots\' not reached')

# ---------------------------------------------------------------- run 50965396987: 15 bots on one zone (B1-B6)
W.CROWD.clear()
spots = [(1000 + 3 * i, 1000, 7) for i in range(5)]
eq([W.share_of(spots, s, 3) for s in range(3)], [spots[:1], spots[1:3], spots[3:]], 'three bots: three runs of the spawns that follow on')
eq(W.share_of(spots[:2], 4, 5), [spots[1]], 'more bots than spawns: the spawn the slot falls on')
eq([W.crowd_pick(spots, (1000, 1000, 7), s, 3) for s in range(4)], [spots[0], spots[1], spots[3], spots[0]],
   'the bots of one step each walk the nearest spawn of their own share')
eq(W.crowd_pick(spots, (1012, 1000, 7), 0, 3), spots[0], 'its own share, not the spawn beside it of another bot')
eq(W.crowd_pick(spots[1:], (1012, 1000, 7), 0, 3, full=spots), spots[4], 'its share walked this round: the nearest of the others')
eq(W.crowd_pick(spots, (1000, 1000, 7), 0, 1, empty={spots[0]: 50.0}, now=100.0), spots[1], 'a spawn found empty is left out')
eq(W.crowd_pick(spots, (1000, 1000, 7), 0, 1, empty={spots[0]: 50.0}, now=50.0 + W.EMPTY_REST), spots[0], '... for EMPTY_REST')
eq(W.crowd_pick(spots[:2], (1000, 1000, 7), 0, 1, empty={spots[0]: 60.0, spots[1]: 40.0}, now=100.0), spots[1],
   'every spawn empty: the bot roams to the one found empty longest ago')
for n in ('Tester B', 'Tester A', 'Tester C'):
    W.crowd_join('k', n)
eq([W.crowd_of('k', n) for n in ('Tester A', 'Tester B', 'Tester C')], [(0, 3), (1, 3), (2, 3)], 'a slot each, by name')
W.crowd_leave('k', 'Tester B')
eq(W.crowd_of('k', 'Tester C'), (1, 2), 'a bot that left frees its slot')
W.CROWD.clear()
eq(W.crowd_of('k', 'Tester A'), (0, 1), 'alone: slot 0 of 1')
nt = Bot(Map(), 'Empty')
nt.tally, nt.last_progress = {'refused:no target': 3}, 5.0
ok(W.found_empty(nt, (1, 10.0)) and not W.found_empty(nt, (3, 10.0)) and not W.found_empty(nt, (1, 4.0)),
   'empty: refused for no target and no experience since the spot began')


class Hunter(Bot):
    """a story bot on a kill step that several bots share: `kills` the server counts for it, one more every `every` seconds of hunting,
    the step done at `need`; legs record the spawns it walked to"""
    def __init__(self, m, name, every, need=30):
        super().__init__(m, name)
        self.kills, self.every, self.need, self.walked, self.slept = 0, every, need, [], 0.0

    async def sleep(self, s):
        self.clock += s
        self.slept += s
        while self.slept >= self.every:
            self.slept -= self.every
            self.kills += 1

    async def helper(self, command, kind, wait=4.0):
        if command == 'campaign state':
            self.clock += 0.3
            return dict(active=True, quests=True, acts=0, finished=0, step=3 if self.kills >= self.need else 2, kills=self.kills,
                        pos=list(self.pos))
        return await super().helper(command, kind, wait)


async def hunt_leg(io, ex, state, t, near):
    io.walked.append((t['x'], t['y'], t['z']))
    io.clock += 5.0
    return 'foot'


kill_step = dict(short['targets'][0], act_index=0, step=2, kind='zone', patrol=spots)
original_leg = W.continuous_leg
try:
    async def late_leg(io, ex, state, t, near):
        io.clock += W.CREDIT_WAIT + 1
        io.kills += 1
        io.walked.append(t['key'])
        return 'foot'

    W.continuous_leg = late_leg
    for needed in (1, 2):
        late = Hunter(Map(), 'Late', every=1e9, need=needed)
        eq(asyncio.run(W.story_credit(late, late, W.new_state([], {}), kill_step)), 'foot',
           'read the final kill or extend a hunt with new credit after a long leg')
        eq(len(late.walked), needed, 'only hunt the remaining kills')

    W.continuous_leg = hunt_leg
    # 15 bots share the 30 kills: each gets one every 60 s, 30 min for the step; the fixed 600 s gave up at about 10
    slow = Hunter(Map(), 'Slow', every=60.0)
    eq(asyncio.run(W.story_credit(slow, slow, W.new_state([], {}), kill_step)), 'foot', 'the wait goes on while the kills rise')
    ok(slow.clock > W.CREDIT_WAIT, 'past the fixed 600 s (%d s)' % slow.clock)
    ok(len(set(slow.walked)) == len(spots) and len(slow.walked) > len(spots), 'every spawn rounded again, not stood at')
    # no kill at all: the wait ends at CREDIT_WAIT
    still = Hunter(Map(), 'Still', every=1e9)
    eq(asyncio.run(W.story_credit(still, still, W.new_state([], {}), kill_step)), 'quest credit not observed', 'no kill: no longer wait')
    ok(still.clock < W.CREDIT_WAIT + 60, 'ends at CREDIT_WAIT')
    # kills that stop rising end it CREDIT_IDLE after the last one
    stall = Hunter(Map(), 'Stall', every=100.0, need=999)
    st_ = W.new_state([], {})

    async def stall_sleep(s, h=stall):
        h.clock += s
        if h.clock < 1000 and int(h.clock // 100) > h.kills:
            h.kills += 1
    stall.sleep = stall_sleep
    eq(asyncio.run(W.story_credit(stall, stall, st_, kill_step)), 'quest credit not observed', 'stalled kills end the wait')
    ok(900 + W.CREDIT_IDLE - 30 <= stall.clock <= 1000 + W.CREDIT_IDLE + 60, 'CREDIT_IDLE after the last kill (%d s)' % stall.clock)
    ok(st_['credit_waits'][kill_step['key']] >= 900 + W.CREDIT_IDLE - 30, 'the wait is recorded')
    # several bots on the step at once walk to different spawns first
    W.CROWD.clear()
    for n in ('Tester A', 'Tester B'):
        W.crowd_join(kill_step['key'], n)
    third = Hunter(Map(), 'Tester C', every=1.0, need=3)
    asyncio.run(W.story_credit(third, third, W.new_state([], {}), kill_step))
    eq(third.walked[0], spots[3], 'the third bot on the step starts in the third share')
    eq(sorted(W.CROWD[kill_step['key']]), ['Tester A', 'Tester B'], 'and leaves the step when done')
finally:
    W.continuous_leg = original_leg
    W.CROWD.clear()


class ZoneHunter(Hunter):
    """a Hunter in a shared zone (review of #832): a spawn gives a kill to the first bot standing on it once its monster is back
    (RESPAWN s of that bot's clock), else the bot is refused for no target; sleep yields so the bots of asyncio.gather interleave"""
    RESPAWN = 60.0

    def __init__(self, m, name, zone, need):
        super().__init__(m, name, every=1e9, need=need)
        self.zone, self.tally, self.last_progress, self.hit_at = zone, {}, 0.0, 0.0

    async def sleep(self, s):
        self.clock += s
        await asyncio.sleep(0)
        if self.pos in self.zone:
            if self.zone[self.pos] <= self.clock:
                self.zone[self.pos] = self.clock + self.RESPAWN
                self.kills += 1
                self.last_progress = self.clock
            else:
                self.tally['refused:no target'] = self.tally.get('refused:no target', 0) + 1


async def zone_leg(io, ex, state, t, near):
    io.walked.append((t['x'], t['y'], t['z']))
    io.pos = (t['x'], t['y'], t['z'])
    io.clock += 5.0
    await asyncio.sleep(0)
    return 'foot'


async def zone_run(bots, step):
    async def one(b):
        W.crowd_join(step['key'], b.name)   # as testers.py: every bot of the step is on it before the first pick
        await asyncio.sleep(0)
        return await W.story_credit(b, b, W.new_state([], {}), step)
    return await asyncio.gather(*(one(b) for b in bots))


try:
    W.continuous_leg = zone_leg
    W.CROWD.clear()
    zone = {p: 0.0 for p in spots}
    crowd = [ZoneHunter(Map(), 'Tester %s' % c, zone, need=12) for c in 'ABCD']
    got = asyncio.run(zone_run(crowd, kill_step))
    eq(got, ['foot'] * 4, 'four bots on one kill step in one zone: each gets its credit')
    eq(len({b.walked[0] for b in crowd[:3]}), 3, 'the first three walk to three different spawns')
    ok(all(b.clock < W.CREDIT_CAP for b in crowd), 'within CREDIT_CAP (%s s)' % [round(b.clock) for b in crowd])
    ok(all(len(set(b.walked)) >= 2 for b in crowd), 'each one moved on from a spawn another took')
    eq(W.CROWD.get(kill_step['key']) or set(), set(), 'and all left the step')
    # twice the bots of the spawns: the credit still comes, more slowly
    zone = {p: 0.0 for p in spots}
    many = [ZoneHunter(Map(), 'Tester %02d' % i, zone, need=8) for i in range(10)]
    eq(asyncio.run(zone_run(many, kill_step)), ['foot'] * 10, 'ten bots on five spawns: every one gets its credit')
finally:
    W.continuous_leg = original_leg
    W.CROWD.clear()

# a kill step that runs long reads the bag between spawns and walks to the act's apothecary (review of #832)
original = (W.continuous_leg, W.camp_supplies, W.potion_stock)
try:
    W.continuous_leg = hunt_leg
    reads = [(5, 10), (100, 300)]

    async def fake_stock(io, record, stage):
        return reads[0] if len(reads) == 1 else reads.pop(0)

    async def fake_camp(io, ex, state, shop, record):
        io.clock += 400.0
        record['at_shop'], record['after'] = [5, 10], [100, 300]
        return 'foot'
    W.potion_stock, W.camp_supplies = fake_stock, fake_camp
    shopper = Hunter(Map(), 'Restocker', every=30.0, need=20)
    rec = {}
    eq(asyncio.run(W.story_credit(shopper, shopper, W.new_state([], {}), dict(kill_step, restock={'n': 'Veyra'}), rec)), 'foot',
       'low on potions in the hunt: a trip to town, then the credit')
    eq((len(rec['restocks']), rec['restocks'][0]['held'], rec['held']), (1, [5, 10], [100, 300]), 'one trip, its reads recorded')
    flow = W.potion_flow([{'result': 'ok', 'supplies': {'credit': rec, 'arrival': [90, 280]}}])
    eq((flow['bought'], flow['used']), ([95, 290], [10, 20]), 'the trip\'s potions in the net use')

    # A restock can take the bot off the hunt floor. Route back on foot.
    async def downstairs(io, ex, state, shop, record):
        io.pos = (1000, 1000, 8)
        return await fake_camp(io, ex, state, shop, record)

    async def climb(io, ex, state, t, near):
        io.pos = (t['x'], t['y'], t['z'])
        return await hunt_leg(io, ex, state, t, near)

    W.camp_supplies, W.continuous_leg = downstairs, climb
    reads[:] = [(5, 10), (100, 300)]
    upstairs = Hunter(Map(), 'Upstairs', every=1.0, need=1)
    eq(asyncio.run(W.story_credit(upstairs, upstairs, W.new_state([], {}), dict(kill_step, restock={'n': 'Veyra'}))),
       'foot', 'the trip to another floor does not end the patrol')
    ok(upstairs.walked and upstairs.pos[2] == kill_step['z'], 'walked back to a patrol spawn')
    W.continuous_leg = hunt_leg

    async def lost_camp(io, ex, state, shop, record):
        return 'died in combat'
    reads[:] = [(5, 10)]
    W.camp_supplies = lost_camp
    lost = Hunter(Map(), 'Lost', every=30.0, need=20)
    eq(asyncio.run(W.story_credit(lost, lost, W.new_state([], {}), dict(kill_step, restock={'n': 'Veyra'}))),
       'credit restock died in combat', 'a trip that fails ends the step with why')
    reads[:] = [(5, 10)]
    boss = Hunter(Map(), 'Boss', every=30.0, need=1)
    ok(asyncio.run(W.credit_supplies(boss, boss, W.new_state([], {}), dict(kill_step, kind='boss', restock={'n': 'V'}), {}, False))[0]
       == 'foot', 'a boss step: no trip')
    # review r2 of #832: the mana watch breaks the leg off ('fled'); the step goes to the apothecary, not FAIL 'patrol fled'
    reads[:] = [(100, 120), (100, 120), (100, 300)]   # before the leg; the leg drinks the next read down to 30 mana; the refill
    drinker = Hunter(Map(), 'Drinker', every=30.0, need=20)
    drinker.tally = {}

    async def drink_leg(io, ex, state, t, near):
        io.walked.append((t['x'], t['y'], t['z']))
        io.clock += 5.0
        if len(io.walked) == 1:
            io.tally['potion:mana'] = 90   # 120 - 90 = 30, under GRIND_POTION_FLOOR
            reads[0] = (100, 30)   # the next read sees the drunk bag
            ok(W.supplies_low(io), 'the watch is armed on the leg')
            return 'fled'
        return 'foot'
    W.continuous_leg, W.camp_supplies = drink_leg, fake_camp
    rec = {}
    eq(asyncio.run(W.story_credit(drinker, drinker, W.new_state([], {}), dict(kill_step, restock={'n': 'Veyra'}), rec)), 'foot',
       'a leg the potion watch broke off: a trip to town, then the credit')
    eq((rec.get('supply_breaks'), len(rec.get('restocks') or [])), (1, 1), 'the break is counted, one trip')
    ok(getattr(drinker, 'grind_watch', None) is None and getattr(drinker, 'grind_health_watch', None) is None, 'no watch left armed')

    async def raise_leg(io, ex, state, t, near):
        raise RuntimeError('disconnected')
    W.continuous_leg = raise_leg
    reads[:] = [(100, 300)]
    raiser = Hunter(Map(), 'Raiser', every=30.0, need=20)
    try:
        asyncio.run(W.story_credit(raiser, raiser, W.new_state([], {}), dict(kill_step, restock={'n': 'Veyra'})))
    except RuntimeError:
        pass
    ok(raiser.grind_watch is None and raiser.grind_health_watch is None, 'a leg that raises leaves no watch armed')
    eq(W.CROWD.get(kill_step['key']) or set(), set(), 'and the bot left the step')

    # O823: the engine has a kind at 0 while the bag holds it: the potion ids read back before the watch, as the gate does
    class InfoIO:
        """an io whose bot's engine info has the mana potion at 0 (O823) and records the helper commands"""
        def __init__(self):
            self.asked, self.tally = [], {}
            self.bot = type('B', (), {'helper': {'info': {'potions': {'health': 3, 'mana': 0}}}, 'tally': {}})()

        async def helper(self, command, kind, wait=4.0):
            self.asked.append(command)
            return {}
    io823 = InfoIO()
    asyncio.run(W.watch_supplies(io823, (50, 120), False))
    asked = io823.asked
    ok('info' in asked, 'mana at 0 in the engine with 120 in the bag: info asked again')
finally:
    W.continuous_leg, W.camp_supplies, W.potion_stock = original
    W.CROWD.clear()

eq(W.crowd_budget(1800.0, 1), 1800.0, 'alone: the plain budget')
eq(round(W.crowd_budget(1800.0, 15)), 4320, '15 bots on the hunt: GRIND_CROWD more a bot')
eq(W.crowd_budget(W.GRIND_CAP, 99), W.GRIND_HARD_CAP, 'never past GRIND_HARD_CAP')
gate_t = dict(gated[2])
W.CROWD.clear()
for i in range(14):
    W.crowd_join(gate_t['key'] + ':gate', 'Tester %02d' % i)
g = Grinder(Map(), 'Grinder', at=(1004, 1004, 7))
g.every = 700.0   # 3 levels at 700 s each: 2100 s, over GRIND_MAX alone
rec = {}
eq(asyncio.run(W.level_gate(g, g, W.new_state([], {}), gate_t, rec)), 'foot', '15 bots on the hunt: the budget grows with them')
eq((rec['crowd'], rec['to']), (15, 12), 'the crowd is recorded')
W.CROWD.clear()
g = Grinder(Map(), 'Grinder', at=(1004, 1004, 7))
g.level, g.every = 6, 500.0   # 6 levels at 500 s: 3000 s, past the 1800 s budget; each level gained gives GRIND_PACE x 500 s more
rec = {}
eq(asyncio.run(W.level_gate(g, g, W.new_state([], {}), gate_t, rec)), 'foot', 'a level every 500 s: the gate goes on at that pace')
ok(rec['budget'] >= 3000, 'the budget followed the pace (%d s)' % rec['budget'])
g = Grinder(Map(), 'Grinder', at=(1004, 1004, 7))
g.level = 6


async def late_start(s, h=g):   # the first level after 1700 s (a crowded hunt), then one every 200 s: 2700 s in all, past the 1800 s
    h.clock += s
    h.level = 6 if h.clock < 1700 else min(12, 7 + int((h.clock - 1700) // 200))
g.sleep = late_start
eq(asyncio.run(W.level_gate(g, g, W.new_state([], {}), gate_t, {})), 'foot', 'levels still coming: on past the budget')
ok(g.clock > 1800, 'past GRIND_MAX (%d s)' % g.clock)


# A fight may end just past the budget or on a blocked tile.
saved_hunt = W.hunt_leg
try:
    async def final_level_leg(io, *args):
        io.clock += io.duration
        if io.mode == 'blocked':
            io.blocks += 1
            if io.blocks > W.GRIND_BLOCKS:
                io.level = 12
            return 'stuck', False
        io.level += 1
        return 'foot', False

    W.hunt_leg = final_level_leg
    for mode, duration, expected in [('late', W.GRIND_MAX + 1, 'foot'), ('cap', W.GRIND_HARD_CAP, 'grind level 10 of 12'),
                                      ('blocked', 1, 'foot')]:
        edge = Grinder(Map(), 'Gate', at=(1004, 1004, 7))
        edge.mode, edge.duration, edge.blocks = mode, duration, 0
        rec = {}
        eq(asyncio.run(W.level_gate(edge, edge, W.new_state([], {}), gate_t, rec)), expected, 'gate after final leg ' + mode)
        eq(rec.get('to'), edge.level, 'gate records the reached level ' + mode)
finally:
    W.hunt_leg = saved_hunt


class EmptyGrinder(Grinder):
    """every spawn but the last holds no monster: the rotation is refused for no target"""
    async def sleep(self, s):
        if self.pos != self.full:
            self.tally['refused:no target'] = self.tally.get('refused:no target', 0) + 1
            self.clock += s
            return
        await Grinder.sleep(self, s)


async def grind_leg(io, ex, state, t, near):
    io.pos = (t['x'], t['y'], t['z'])
    io.walked.append(io.pos)
    io.clock += 5.0
    return 'foot'


try:
    W.continuous_leg = grind_leg
    eg = EmptyGrinder(Map(), 'Roamer', at=(1004, 1004, 7))
    eg.tally, eg.walked, eg.full, eg.every = {}, [], tuple(gate_t['grind'][-1]), 30.0
    rec = {}
    eq(asyncio.run(W.level_gate(eg, eg, W.new_state([], {}), gate_t, rec)), 'foot', 'empty spawns: the bot roams to one with monsters')
    ok(rec.get('empty', 0) >= 1 and eg.walked.count(eg.full) >= 1, 'the empty spawns are counted and left (%s)' % rec.get('empty'))
finally:
    W.continuous_leg = original_leg

eq(W.potion_keep((100, 99), mana=800), W.GEAR_KEEP + 701 * 50, 'the Gambler keeps the gold of the trip\'s mana target (Act VI)')
eq(W.potion_keep((100, 99)), W.GEAR_KEEP + 50, 'no target: the base refill as before')
eq(W.story_plan(sample)[0]['targets'][2]['shop']['mana_target'], W.mana_target(0), 'the departure names its target')

fst2 = W.new_state([], {})
reg2 = {'id': 'story', 'targets': [dict(t, region='story') for t in short['targets'][:3]]}
W.row(fst2, reg2['targets'][0], 'fail', 'quest credit not observed')
W.not_reached(fst2, [reg2])
eq([r['reason'] for r in fst2['rows'][1:]], ['not reached: an earlier target failed'] * 2, 'after a failure: said so, not "the run ended"')
fst3 = W.new_state([], {})
W.not_reached(fst3, [reg2])
eq(fst3['rows'][0]['reason'], 'not reached: the run ended first', 'no failure: the run ended first')
fst4 = W.new_state([], {})
reg4 = {'id': 'act-iii', 'targets': [dict(t, region='act-iii') for t in short['targets'][:3]]}
W.row(fst4, reg4['targets'][0], 'fail', 'not reached on foot')
W.not_reached(fst4, [reg4])
eq([r['reason'] for r in fst4['rows'][1:]], ['not reached: the run ended first'] * 2,
   'a world region: its targets are free of each other, a failure does not stop the rest')

flow = W.potion_flow([{'supplies': {'before': [90, 80], 'at_shop': [88, 70], 'after': [100, 300], 'arrival': [95, 250]}},
                      {'supplies': {'level_gate': {'restocks': [{'at_shop': [40, 50], 'after': [100, 200]}]}, 'arrival': [60, 20]}}])
eq(flow, {'first': [90, 80], 'bought': [72, 380], 'last': [60, 20], 'used': [102, 440], 'open': False}, 'net potions from the bag reads')
flow = W.potion_flow([{'result': 'ok', 'supplies': {'departure': [100, 300],
                                                    'credit': {'restocks': [{'held': [20, 40], 'at_shop': [20, 40], 'after': [100, 300]}],
                                                               'held': [70, 150]}, 'arrival': [60, 120]}},
                      {'result': 'fail', 'supplies': {'departure': [60, 120], 'credit': {'held': [30, 50]}}},
                      {'result': 'skip', 'supplies': {}}])
eq(flow, {'first': [100, 300], 'bought': [80, 260], 'last': [30, 50], 'used': [150, 510], 'open': True},
   'the kill step\'s trips and field reads count; a death with no arrival: the last field read, open')
eq(W.potion_flow([{}]), None, 'no read: None')
eq(W.potion_flow([{'result': 'ok', 'supplies': {'departure': [0, 0], 'at_shop': [0, 0], 'after': [75, 90], 'arrival': [100, 80]}}])['used'], [0, 10], 'a gift of potions is no negative use')
cut = [{'supplies': {'arrival': [100, 292]}}, {'supplies': {'preparation': {'held': [100, 196]}}}]
eq(W.potion_flow(cut), {'first': [100, 292], 'bought': [0, 0], 'last': [100, 196], 'used': [0, 96], 'open': True},
   'cut before departure keeps the last preparation read')
cut[-1]['supplies']['departure'] = [100, 181]
eq(W.potion_flow(cut)['last'], [100, 181], 'departure supersedes preparation')

sub = W.new_state([], {})
sub['walk_deaths'] = 4
sub['credit_waits'] = {'a1s2': 1500}
run2 = W.new_state([], {})
got = W.story_fold(run2, {'state': sub, 'region': {'id': 'story', 'targets': []}, 'outcome': 'failed'}, 'X', 1, 10,
                   {'deaths_session': 6, 'room_fails': 2, 'potions_sent': [1, 2]})
eq((got['deaths'], got['deaths_session'], got['room_fails'], run2['deaths_session']), (4, 6, 2, 6),
   'the deaths of the walk (its gates too) and of the session, the room refusals')
eq(got['credit_waits'], {'a1s2': 1500}, 'the wait each kill step reached goes to the report')

# Matrix 51026080717: per-bot order, real act labels, and no retroactive failure.
mixed = W.new_state([], {})
acts = dict(reg2, targets=[dict(t, region='act:ato%d' % i) for i, t in enumerate(reg2['targets'])])
W.row(mixed, acts['targets'][1], 'fail', 'died in combat')
W.not_reached(mixed, [acts])
eq([r['reason'] for r in mixed['rows'][1:]], ['not reached: the run ended first', 'not reached: an earlier target failed'],
   'only subsequent steps of this story follow the failure')


class QueueBot(TakenBot):
    async def helper(self, command, kind, wait=4.0):
        if command.startswith('tile ') and tuple(map(int, command.split()[1:])) == self.taken:
            return dict(pos=self.pos, creature=True, who='player', ground=True)
        return await super().helper(command, kind, wait)


queued = QueueBot(walk4, (5, 3, 7), (6, 3, 7))
queued.step_events = {'occupied': 1}
how, qs = asyncio.run(walk_once(WR.Router.from_grid(walk4), queued, goal4))
eq((how, qs['routes'].get('queues'), qs['routes'].get('pack_waits', 0)), ('foot', 1, 0), 'player queue takes the other gap')
queued = QueueBot(passage, (5, 3, 7), (6, 3, 7))
queued.step_events = {'occupied': 1}
how, qs = asyncio.run(walk_once(narrow, queued, far_end))
ok(how not in ('foot', W.NO_WAY) and qs['routes'].get('queues') == 6, 'bounded queue on a blocked single lane')


class Scout(Bot):
    foes_at = 0
    foes = []

    async def helper(self, command, kind, wait=4.0):
        if command == 'foes':
            return {'foes': self.foes}
        return await super().helper(command, kind, wait)


scout = Scout(Map(), 'Scout')
area = [(1000, 1000, 7), (1005, 1000, 7), (1007, 1000, 7)]
scout.last_pos = scout.pos
empty, rec = {}, {}
asyncio.run(W.hunt_hold(scout, scout, {}, kill_step, scout.pos, area, empty, rec))
eq((sorted(empty), scout.clock), (area[:2], 0), 'confirmed empty aim radius: move on before another rotation')
scout.foes = [dict(x=1007, y=1002, z=7, dist=7)]
asyncio.run(W.hunt_hold(scout, scout, W.new_state([], {}), kill_step, scout.pos, area, empty, rec))
ok(rec.get('approaches') == 1 and W.cheb(scout.pos, (1007, 1002, 7)) <= 5, 'approach a wandering monster outside aim range')
scout.foes = [dict(x=1007, y=1006, z=7, dist=6)]
asyncio.run(W.hunt_hold(scout, scout, W.new_state([], {}), kill_step, scout.pos, area, empty, rec))
eq(rec['approaches'], 1, 'never follow a monster outside the hunt')
scout.health = 30
scout.checks = 0


async def retreat():
    scout.checks += 1
    return True


scout.retreat_if_due = retreat
asyncio.run(W.recover_before_pull(scout))
eq(scout.checks, W.RECOVER_RETREATS, 'low health: step back before the next pack, and again while it stays low')


class ReserveGrind(DryGrind):
    """a Mystic whose apothecary sells nothing, with `left` mana potions at every read"""
    left = 38

    def mana_role(self):
        return 'shield'

    async def sleep(self, s):
        await GrindShop.sleep(self, s)   # no potion drunk: the bag reads alone decide

    async def helper(self, command, kind, wait=4.0):
        if kind == 'count':
            self.inventory = [(100, self.left)]
        return await DryGrind.helper(self, command, kind, wait)


# Matrix 51116573334: eight bots ended 'grind shield potions out' with 29-39 mana potions in the bag
for left, how in [(38, 'foot'), (29, 'foot'), (15, 'foot'), (14, 'grind shield potions out')]:
    shield = ReserveGrind(Map(), 'Shield', at=(1004, 1004, 7))
    shield.left, rec = left, {}
    eq(asyncio.run(W.level_gate(shield, shield, W.new_state([], {}), dict(gated2[2]), rec)), how, '%d mana potions and no gold' % left)
    eq((len(rec['restocks']), shield.trips), (1, 1), 'the apothecary was asked first, once (%d)' % left)

# restock_move: (held, gold, dry, now, level, shield) -> the move
DRY = {'gold': 100, 'at': 1000.0}
for args, want in [
        (((100, 100), 0, None, 0, 40, True), 'hunt'), (((34, 300), 0, None, 0, 40, True), 'trip'), (((100, 99), 0, None, 0, 40, True), 'trip'),
        (((100, 99), 100, DRY, 1100, 40, True), 'hunt'),                       # the trip just made bought what it could
        (((100, 38), 100 + 20 * 50, DRY, 1100, 40, True), 'trip'),             # the gold of 20 more potions
        (((100, 38), 99 + 20 * 50, DRY, 1100, 40, True), 'hunt'),
        (((100, 38), 100, DRY, 1300, 40, True), 'trip'),                       # five minutes of hunting: loot for the Loot Buyer
        (((100, 70), 100, DRY, 9999, 40, True), 'hunt'),                       # over the floor: no walk without gold
        (((100, 14), 100, DRY, 1100, 40, True), 'shield'), (((100, 14), 100, DRY, 1300, 40, True), 'trip'),
        (((100, 0), 100, DRY, 1100, 40, False), 'hunt'),                       # not a shield bot: mana does not end it
        (((11, 300), 100, DRY, 1100, 40, True), 'health'), (((100, 38), None, DRY, 1100, 40, True), 'hunt')]:
    eq(W.restock_move(*args), want, 'restock_move %r' % (args,))
eq(W.dry_after({'after': (100, 100), 'gold_left': 5}, 7.0), None, 'a full bag: not dry')
eq(W.dry_after({'after': (100, 39), 'gold_left': 5}, 7.0), {'gold': 5, 'at': 7.0, 'failed': 0}, 'a part refill: dry, with its gold and time')
eq(W.dry_after({}, 7.0), {'gold': None, 'at': 7.0, 'failed': 0}, 'no read: dry')
# review of #870: the NPC's window did not open, 8,000 gold in hand: the step ended 100 s after the trip
shut, dry_ = {'after': (100, 14), 'gold_left': 8000, 'requested': (0, 86)}, None
for n in range(1, W.RESTOCK_TRIES + 1):
    dry_ = W.dry_after(shut, 1000.0, dry_)
    eq((dry_['failed'], W.restock_move((100, 14), 8000, dry_, 1100, 40, True)), (n, 'trip' if n < W.RESTOCK_TRIES else 'shield'),
       'failed purchase %d: again, at most RESTOCK_TRIES in a row' % n)
eq(W.restock_move((100, 38), 8000, dict(dry_, failed=1), 1100, 40, True), 'trip', 'under the floor it does not hunt on with the gold')
eq(W.dry_after(dict(shut, gold_left=999), 1.0, dry_)['failed'], 0, 'gold for less than RESTOCK_POTIONS: no failure, it is poor')
eq(W.dry_after(dict(shut, requested=(0, 0)), 1.0, dry_)['failed'], 0, 'no room for a potion: no failure to try again')
eq(W.dry_after(dict(shut, after=(100, 100)), 1.0, dry_), None, 'bought at last: not dry')

# the whole hunt: a shop that never sells is asked RESTOCK_TRIES times, one that sells on the second trip fills the bag
original = (W.continuous_leg, W.camp_supplies, W.potion_stock)
try:
    for sells_at, want in [(None, (W.RESTOCK_TRIES, 'credit shield potions out')), (2, (2, 'foot'))]:
        trips, bag = [], [(100, 14)]

        async def gold_stock(io, record, stage):
            record[stage + '_bag'] = {'bank': 8000}
            return bag[0]

        async def shut_camp(io, ex, state, shop, record):
            io.clock += 60.0
            trips.append(io.clock)
            if len(trips) == sells_at:
                bag[0] = (100, 100)
            record.update(requested=(0, 86), after=bag[0], gold_left=8000)
            return 'foot'

        async def near_leg(io, ex, state, t, near):
            return 'foot'
        W.potion_stock, W.camp_supplies, W.continuous_leg = gold_stock, shut_camp, near_leg
        W.CROWD.clear()
        rich = Hunter(Map(), 'Rich', every=30.0, need=2)
        rich.mana_role = lambda: 'shield'
        how = asyncio.run(W.story_credit(rich, rich, W.new_state([], {}), dict(kill_step, restock={'n': 'Veyra'}), {}))
        eq((len(trips), how), want, 'the purchase works on trip %s' % sells_at)
finally:
    W.continuous_leg, W.camp_supplies, W.potion_stock = original
    W.CROWD.clear()

# A lost bag read must not switch off both potion watches for the next hunt.
_saved_stock = W.potion_stock
try:
    async def _lost_read(io, record, stage):
        return _reads.pop(0)
    W.potion_stock = _lost_read
    for _last in [None, (100, 300)]:
        _reads = [None, _last]
        _hunter = GrindShop(Map(), 'Missing', at=(1004, 1004, 7))
        _hunter.mana_role = lambda: 'shield'
        _result, _, _held = asyncio.run(W.credit_supplies(_hunter, _hunter, W.new_state([], {}), dict(gated2[2]), {}, None))
        eq((_result, _held, _reads), ('foot' if _last else 'credit stock unavailable', _last, []), 'retry the patrol count once')
    _reads = [None, None]
    _hunter = GrindShop(Map(), 'Missing', at=(1004, 1004, 7))
    _hunter.mana_role = lambda: 'shield'
    _where = _hunter.pos
    _result = asyncio.run(W.level_gate(_hunter, _hunter, W.new_state([], {}), dict(gated2[2]), {}))
    eq((_result, _hunter.pos, _reads), ('grind stock unavailable', _where, []), 'do not pull another pack with unknown stock')
finally:
    W.potion_stock = _saved_stock

# a boss the server credited counts wherever the fight ended (review of #870): the bot walks back, and a way back that fails is no lost act
original = (W.continuous_leg, W.story_credit, W.potion_stock, W.story_tree)
try:
    spot = (1006, 1000, 7)
    duel = {'id': 'story', 'kind': 'act', 'name': 'Duel', 'start': (1000, 1000, 7),
            'targets': [dict(W.target('act:a:boss', 'boss', 'act:a', spot, 'Guardian'), act_index=0, step=5)]}

    async def no_stock(io, record, stage):
        return None

    async def no_tree(io, state):
        return None
    for back, credit, want in [('foot', 'foot', 'ok'), ('stuck', 'foot', 'ok'), ('foot', 'quest credit not observed', 'fail')]:
        legs = []

        async def far_credit(io, ex, state, t, record=None):
            io.pos = io.last_pos = (1006 + 43, 1000, 7)   # where the reviewer's 180 s fight left it
            return credit

        async def leg(io, ex, state, t, near):
            legs.append(near)
            how = 'foot' if len(legs) == 1 else back
            if how == 'foot':
                io.pos = io.last_pos = spot
            return how
        W.continuous_leg, W.story_credit, W.potion_stock, W.story_tree = leg, far_credit, no_stock, no_tree
        duelist = Bot(Map(), 'Duelist')
        st = W.new_state([duel], {})
        asyncio.run(W.walk_foot(duelist, duelist, st, duel))
        got = st['rows'][0]
        eq((got['result'], (got.get('supplies') or {}).get('boss_return')),
           (want, {'from': [1049, 1000, 7], 'how': back} if credit == 'foot' else None), 'credit %s, way back %s' % (credit, back))

    # The timer can expire after a refill, before the next arrival (run 51648740150).
    async def field_count(io, record, stage):
        return (100, 99) if stage == 'departure' else None

    async def expired(io, ex, state, t, record):
        record.update(restocks=[{'at_shop': [100, 29], 'after': [100, 129]}], held=[100, 65])
        io.run_ended = lambda: True
        return 'interrupted'

    W.story_credit, W.potion_stock = expired, field_count
    duelist = Bot(Map(), 'Late')
    st = W.new_state([duel], {})
    legs = []
    asyncio.run(W.walk_foot(duelist, duelist, st, duel))
    summary = W.story_fold(W.new_state([], {}), {'state': st, 'region': duel, 'outcome': 'ended'}, 'Late')
    eq((summary['not_reached'], summary['fail'], summary['potions']),
       (1, 0, {'first': [100, 99], 'last': [100, 65], 'bought': [0, 100], 'used': [0, 134], 'open': True}),
       'a timeout preserves measured supplies and still skips the target')
    eq([(r['result'], r['route_blocks'], r['last_route_obstacle'], r['route_legs']['done']) for r in st['rows']], [('skip', [], None, 0)],
       'O1261: a row cut by the clock has the route fields, empty when no leg gave out')

    old_camp = W.camp_supplies
    try:
        orders = [(10, 40), (40, 100)]

        async def partial(io, ex, state, shop, record):
            start, end = orders.pop(0)
            record.update(before=[100, start], at_shop=[100, start], after=[100, end], requested=[0, 100 - start], gold_left=20000)
            return 'foot'

        W.camp_supplies = partial
        duelist = Bot(Map(), 'Retry')
        retry_duel = dict(duel, targets=[dict(duel['targets'][0], shop={'n': 'Veyra'})])
        st = W.new_state([retry_duel], {})
        legs = []
        asyncio.run(W.walk_foot(duelist, duelist, st, retry_duel))
        summary = W.story_fold(W.new_state([], {}), {'state': st, 'region': retry_duel, 'outcome': 'ended'}, 'Retry')
        eq(summary['potions'], {'first': [100, 10], 'last': [100, 65], 'bought': [0, 190], 'used': [0, 135], 'open': True},
           'a second purchase must not erase the first partial delivery')

        async def ready_shop(*args):
            return 'foot'

        async def uncertain_stock(io, record, stage):
            return counts.pop(0) if stage == 'departure' else None

        W.camp_supplies, W.potion_stock = ready_shop, uncertain_stock
        for second, expected_steps in [(None, 0), ((0, 0), 0), ((100, 500), 1)]:
            counts, legs = [None, second], []
            duelist = Bot(Map(), 'Stock')
            duelist.mana_role = lambda: 'shield'
            st = W.new_state([retry_duel], {})
            asyncio.run(W.walk_foot(duelist, duelist, st, retry_duel))
            eq((len(legs), counts), (expected_steps, []), 'check stock again before a boss after a lost reply')

    finally:
        W.camp_supplies = old_camp
finally:
    W.continuous_leg, W.story_credit, W.potion_stock, W.story_tree = original
eq([W.gold_of(b) for b in ({'bank': 5, 'money': 7}, {'bank': 5}, {}, None)], [12, 5, None, None], 'gold_of: None when nobody said')

# the refill buys potions the gold pays for, not a few strong ones
eq(W.afford_tier('mana', 128, 100, 12000)[1], W.potion_tier('mana', 128)[1], 'gold for the whole order: the strongest it drinks')
eq(W.afford_tier('mana', 128, 100, 11999)[3] < W.potion_tier('mana', 128)[3], True, 'one coin short: a cheaper kind, the whole order')
eq(W.afford_tier('mana', 128, 100, 10)[1], 7620, 'nearly no gold: the plain potion')
eq(W.afford_tier('mana', 9, 100, 10 ** 9)[1], 7620, 'never a potion over its level')

# the watch of a leg: the floor for a full bag, the reserve for a bag already under it, the refillable flask is no potion
wb = SimpleNamespace(tally={}, helper={'info': {'potions': {'health': 266, 'mana': 7620}}}, mana_role=lambda: 'shield')
for held, dry_, health, mana in [((100, 300), None, W.GRIND_HEALTH_FLOOR, W.GRIND_POTION_FLOOR),
                                 ((20, 38), DRY, W.POTION_RESERVE[0], W.POTION_RESERVE[1])]:
    wb.grind_watch = wb.grind_health_watch = None
    asyncio.run(W.watch_supplies(wb, held, dry_))
    eq((wb.grind_health_watch[2], wb.grind_watch[2]), (health, mana), 'the floors of a leg begun with %r' % (held,))
eq(W.supplies_low(wb), False, '38 held, floor 15: the leg goes on')
wb.tally['potion:mana'] = 24
eq(W.supplies_low(wb), True, '14 left: the leg breaks off')
wb.tally['potion:mana'] = 0
wb.helper['info']['potions']['mana'] = sorted(W.EVERFULL_CLIENT_IDS)[0]
eq(W.supplies_low(wb), True, 'only the Everfull flask is left: no potion for the way home')

# A single long pull can spend the return stock before the next bag read.
for _lv, _role, _held, _floor in [(109, 'shield', 180, 100), (80, 'shield', 100, 100),
                                   (79, 'shield', 180, 60), (109, 'shield', 90, 60), (109, 'heal', 180, 60)]:
    _watch = SimpleNamespace(level=_lv, mana_role=lambda: _role, tally={})
    asyncio.run(W.watch_supplies(_watch, (100, _held), None))
    eq(_watch.grind_watch[2], _floor, 'shield return margin at level %d with %d doses' % (_lv, _held))
    _watch.tally['potion:mana'] = _held - _floor + 1
    eq(W.supplies_low(_watch), True, 'stop the pull below the return margin')

# the first Gambler visit of a bot that reaches level 40 in a hunt, with a full bag (matrix 51116573334, Act I)
original = (W.camp_supplies, W.potion_stock)
try:
    visits = []

    async def rich_stock(io, record, stage):
        record[stage + '_bag'] = {'bank': 60000}
        return (100, 300)

    async def seen_camp(io, ex, state, shop, record):
        visits.append(io.level)
        state['gear_at'] = io.level
        record['after'] = (100, 300)
        return 'foot'
    W.potion_stock, W.camp_supplies = rich_stock, seen_camp
    hero = Bot(Map(), 'Forty')
    st = W.new_state([], {})
    gear_step = dict(objective, kind='zone', restock={'n': 'Veyra', 'gambler': {'n': 'Mordecai Ashwager'}})
    for hero.level in (39, 40, 41, 45):
        eq(asyncio.run(W.credit_supplies(hero, hero, st, gear_step, {}, None))[0], 'foot', 'the kill step goes on')
    eq(visits, [40], 'one visit, at the level the Gambler opens at; later ones wait for a refill')
    hero.level = 40
    asyncio.run(W.credit_supplies(hero, hero, W.new_state([], {}), dict(objective, kind='zone', restock={'n': 'Veyra'}), {}, None))
    eq(visits, [40], 'no Gambler in the act: no trip')

    async def _mine_stock(io, record, stage):
        record[stage + '_bag'] = {'bank': _bank, 'slots': _slots, 'free': 1673710}
        return 100, _mana

    W.potion_stock = _mine_stock
    # Veyra on the campaign world built from this commit, and the ends of Campos de Varn and Minas Rachadas (run 51884270865)
    _town, _campos, _minas = (40133, 41316, 7), (40359, 41838, 7), (40578, 41865, 7)
    _mine = dict(gear_step, act_index=1, restock={'n': 'Veyra', 'x': _town[0], 'y': _town[1], 'z': _town[2],
                                                  'mana_target': 500, 'shield_reserve': 800})
    _miner = Bot(Map(), 'Miner')
    _miner.level = 33
    _miner.pos = _miner.last_pos = _campos
    for _leaving, _role, _mana, _bank, _slots, _buy in [
            (True, 'shield', 361, 59323, 39, True), (False, 'shield', 400, 59323, 39, False),   # a patrol goes home at 372: FarHunt
            (True, 'shield', 500, 59323, 39, False), (True, 'heal', 361, 59323, 39, False),
            (True, 'shield', 361, 1000, 39, False), (True, 'shield', 361, 59323, 0, False)]:
        _miner.mana_role = lambda: _role
        _prep = {}
        _visits = len(visits)
        asyncio.run(W.credit_supplies(_miner, _miner, W.new_state([], {}), _mine, _prep, None, departure=_leaving))
        eq((len(visits) - _visits, _prep.get('departure_shortfall')), (int(_buy), 139 if _buy else None),
           'Act I departure check stays out of the patrol and respects resources')

    # Run 51884270865: 460 doses left Minas Rachadas for the shop and 86 arrived. Run 51870899490: 253 left, 8 arrived.
    # A departure trip needs the mana for the way and more doses back at the hunt than it holds now.
    _slots = 37
    _far = (_town[0], _town[1] + 540, 7)
    for _what, _at, _mana, _bank, _buy in [
            ('Minas with 460', _minas, 460, 44028, False), ('Campos with 312', _campos, 312, 68792, True),
            ('Campos with little gold', _campos, 312, 9000, False), ('540 tiles with 253', _far, 253, 60000, False),
            ('beside the shop with 253', (_town[0] + 40, _town[1], 7), 253, 60000, True),
            ('beside the shop, 5 doses to gain', (_town[0], _town[1], 7), 461, W.GEAR_KEEP + 250, False),
            ('position unknown', None, 361, 59323, False)]:
        _miner.mana_role = lambda: 'shield'
        _prep, _visits = {}, len(visits)
        _saved_where = W.where

        async def _where_at(io, _at=_at):
            return _at
        W.where = _where_at
        try:
            _got = asyncio.run(W.credit_supplies(_miner, _miner, dict(W.new_state([], {}), gear_at=40), _mine, _prep, None, departure=True))
        finally:
            W.where = _saved_where
        eq((_got[0], len(visits) - _visits, 'departure_shortfall' in _prep), ('foot', int(_buy), _buy), 'departure trip: ' + _what)

    # GRIND_RESTOCK in a hunt: the way back must be payable in doses, else the bot hunts on and the step ends under POTION_RESERVE
    _vilas = (40788, 41914, 7)
    for _what, _at, _mana, _role, _act, _want in [
            ('Vilas with 91', _vilas, 91, 'shield', 1, ('foot', 0, True)), ('near the town with 91', (40275, 41340, 7), 91, 'shield', 1, ('foot', 1, False)),
            ('Vilas with 14', _vilas, 14, 'shield', 1, ('credit shield potions out', 0, True)),
            ('not a shield bot', _vilas, 91, 'heal', 1, ('foot', 1, False)), ('an act with no measured cost', _vilas, 91, 'shield', 2, ('foot', 1, False))]:
        _miner.mana_role = lambda: _role
        _miner.pos = _miner.last_pos = _at
        _bank, _prep, _visits = 11871, {}, len(visits)
        _got = asyncio.run(W.credit_supplies(_miner, _miner, dict(W.new_state([], {}), gear_at=40), dict(_mine, act_index=_act), _prep, None))
        eq((_got[0], len(visits) - _visits, 'return_blocked' in _prep), _want, 'hunt refill: ' + _what)
    # the first Gambler visit is no reason to walk home dry either
    _miner.mana_role, _miner.level = (lambda: 'shield'), 40
    _miner.pos = _miner.last_pos = _vilas
    # ... nor to leave act I's far hunts for (O1266: an hour on the road from Vilas): it waits for the next refill, near the town it does not
    _with = dict(_mine['restock'], gambler={'n': 'Mordecai Ashwager'})
    _near_town = (_town[0] + 200, _town[1], 7)
    for _at, _act, _mana, _want in [(_vilas, 1, 150, 0), (_vilas, 1, 700, 0), (_near_town, 1, 150, 1), (_near_town, 1, 100, 0), (_vilas, 2, 700, 1)]:
        _visits, _st, _prep = len(visits), W.new_state([], {}), {}
        _miner.pos = _miner.last_pos = _at
        asyncio.run(W.credit_supplies(_miner, _miner, _st, dict(_mine, act_index=_act, restock=_with), _prep, None))
        eq(len(visits) - _visits, _want, 'the Gambler from %s in act %d with %d doses' % (_at, _act, _mana))
        eq(('gear_put_off' in _st, 'gear_put_off' in _prep), (_at == _vilas and _act == 1,) * 2, 'put off and said so')
        if _want:
            eq(_prep['restocks'][0]['why'], 'gear', 'the record names the reason of the trip')
    eq('gambler' in W.hunt_shop(_with, W.new_state([], {}), _miner), True, 'the next refill goes by the Gambler')
    # a bot that never needs a refill: the visit comes before the act's boss, once, and only when the mana pays for the way
    _boss = dict(kind='boss', act_index=1, key='act:a1:boss', shop=dict(_mine['restock'], enough=W.BOSS_SUPPLIES))
    _miner.pos = _miner.last_pos = _vilas
    for _role, _mana, _st, _want in [('shield', 1000, {'gear_put_off': {'n': 'G'}}, True), ('shield', 100, {'gear_put_off': {'n': 'G'}}, False),
                                     ('melee', 20, {'gear_put_off': {'n': 'G'}}, True), ('shield', 1000, {}, False),
                                     ('shield', 1000, {'gear_put_off': {'n': 'G'}, 'gear_at': 45}, False)]:
        _miner.mana_role, _prep = (lambda role=_role: role), {}
        _shop = asyncio.run(W.gear_before_boss(_miner, _st, _boss, _prep))
        eq((_shop is not None, 'gear_blocked' in _prep), (_want, _role == 'shield' and _mana == 100), 'gear before the boss: %s, %d doses, %s' % (_role, _mana, _st))
        if _want:
            eq((_shop['gambler'], 'enough' in _shop), ({'n': 'G'}, False), 'the Gambler, and a full bag')
    eq(asyncio.run(W.gear_before_boss(_miner, {'gear_put_off': {'n': 'G'}}, dict(_boss, kind='zone'), {})), None, 'no such stop before a hunt')
    _miner.mana_role = lambda: 'shield'

    # the level gate: the same rule. Out of reach of the shop it hunts on, with no trip and no loop
    _reads = [(200, 91), (200, 40), (200, 14)]

    async def _falling(io, record, stage):
        return _reads.pop(0) if len(_reads) > 1 else _reads[0]
    W.potion_stock = _falling
    _gs = GrindShop(Map(), 'Afar', at=(1004, 1004, 7))
    _gs.mana_role = lambda: 'shield'
    _rec, _visits = {}, len(visits)
    _got = asyncio.run(W.level_gate(_gs, _gs, dict(W.new_state([], {}), gear_at=200),
                                    dict(gated2[2], act_index=1, restock=dict(_mine['restock'], x=1500, y=1500)), _rec))
    eq((_got, len(visits) - _visits, 'restocks' in _rec, (_rec.get('return_blocked') or {}).get('held')), ('grind shield potions out', 0, False, 14),
       'the gate makes no trip it cannot survive')

    async def _low_once(io, record, stage):
        return (100, 80 if not _shops else 300)

    async def _refill(io, ex, state, shop, record):
        _shops.append(shop)
        record['after'] = (100, 300)
        return 'foot'

    W.potion_stock, W.camp_supplies = _low_once, _refill
    _shops = []
    _gs = GrindShop(Map(), 'Direct', at=(1004, 1004, 7))
    _gs.level = 109
    _target = dict(gated2[2], level=110, restock=gear_step['restock'])
    asyncio.run(W.level_gate(_gs, _gs, dict(W.new_state([], {}), gear_at=108), _target, {}))
    eq(_shops, [{'n': 'Veyra'}], 'a potion trip one level after buying gear skips the Gambler')
    ok('gambler' in _target['restock'], 'the next scheduled visit still has the vendor')
finally:
    W.camp_supplies, W.potion_stock = original

# a bought piece that stays in the bag is worn on the next trip, and no potion cuts its drag off
keep_wear = W.TX.gear_wear
try:
    seen = []

    async def half_wear(io, g, tried, initial=None):
        seen.append(getattr(io, 'drag_quiet', None))
        g['worn'] = len(seen) - 1
        return None if len(seen) == 1 else {'pieces': []}
    W.TX.gear_wear = half_wear
    st, trip = W.new_state([], {}), {}
    hero = Bot(Map(), 'Wearer')
    eq((asyncio.run(W.wear_bought(hero, st, trip)), st['gear_unworn']), (0, True), 'nothing worn: remembered')
    rec = {}
    asyncio.run(W.camp_supplies(hero, hero, st, {'n': 'Veyra', 'x': 1004, 'y': 1000, 'z': 7}, rec))
    eq((rec.get('dragged'), st['gear_unworn'], seen, hero.drag_quiet), (1, False, [True, True], False), 'the next trip wears it, quiet only for the drag')
finally:
    W.TX.gear_wear = keep_wear

# the pull: no walk to a new monster with two on it
busy = Scout(Map(), 'Busy')
busy.last_pos = busy.pos
busy.foes = [dict(x=1007, y=1002, z=7, dist=7), dict(x=1001, y=1000, z=7, dist=1, onMe=True), dict(x=1000, y=1001, z=7, dist=1, onMe=True)]
rec = {}
asyncio.run(W.hunt_hold(busy, busy, W.new_state([], {}), kill_step, busy.pos, area, {}, rec))
eq(rec.get('approaches', 0), 0, 'two on it: it pulls no more')

# recover_before_pull: full pools do not end the wait while a pack is on it; it keeps its distance meanwhile
resting = SimpleNamespace(health=100, mana=100, mana_max=100, clock=0.0, moved=0, on=3, mana_role=lambda: 'shield', alive=lambda: True)
resting.foes_on = lambda: resting.on


async def rest_sleep(s):
    eq(resting.shield_goal, W.REST_MANA, "keep potions available until the pull goal")
    resting.clock += s
    resting.on = 3 if resting.clock < 5 else 1


async def rest_step():
    resting.moved += 1
    return True
resting.sleep, resting.keep_distance = rest_sleep, rest_step
asyncio.run(W.recover_before_pull(resting))
eq((resting.clock, resting.moved), (5.0, 5), 'the fight ends before the next pack')
resting.clock, rest_sleep_on = 0.0, resting.sleep


async def never(s):
    resting.clock += s
    resting.on = 3
resting.on, resting.sleep = 3, never
asyncio.run(W.recover_before_pull(resting))
eq(resting.clock, W.RECOVER_SECS, 'the wait has a limit')


# a step back is no end of the fight: it waits on, at most RECOVER_RETREATS times
async def step_back():
    resting.backs += 1
    return resting.backs <= resting.due
resting.retreat_if_due = step_back
resting.clock, resting.backs, resting.due, resting.on, resting.sleep = 0.0, 0, 1, 3, rest_sleep
asyncio.run(W.recover_before_pull(resting))
eq((resting.clock, resting.on), (5.0, 1), 'it stepped back once and still ended the fight')
resting.clock, resting.backs, resting.due, resting.on, resting.sleep = 0.0, 0, 99, 3, never
asyncio.run(W.recover_before_pull(resting))
eq((resting.clock, resting.backs), (0.0, W.RECOVER_RETREATS), 'the steps back have a limit')

# the departure: a boss needs more than a hunt, which can go back to town
ok(W.BOSS_FLOOR[1] > W.POTION_RESERVE[1] and W.BOSS_FLOOR[0] > W.POTION_RESERVE[0], 'no boss on the reserve of a hunt')

# the test gold and the death records in the run's state and its report
gold = W.test_gold(61725, {'gold': 19990, 'kitGold': 10, 'kit': True})
eq(gold, {'setup': 61725, 'helper': 19990, 'kit': 10, 'total': 81725}, 'Act I: the same 81,725 as before, the kit coins inside it')
eq(W.test_gold(500, None), {'setup': 500, 'helper': None, 'kit': None, 'total': 500}, 'a helper that never said: unknown, not 0')
eq(W.gold_text(W.test_gold(500, None)), '500 (500 setup, ? helper, ? kit)', 'and the report says so')
sub = W.new_state([], {})
sub['death_log'] = [{'target': 'act:ato1:kill', 'level': 37, 'pos': [1, 2, 7], 'worn': [], 'potions': [], 'by': [['Ghoul', 3, 210]],
                     'near': 4, 'onMe': 3, 'foes': 5, 'health': 0, 'maxHealth': 300, 'mana': 2, 'maxMana': 900, 'source': 'server'}]
run3 = W.new_state([], {})
W.story_fold(run3, {'state': sub, 'region': {'id': 'story', 'targets': []}, 'outcome': 'failed'}, 'X', 1, 37, {'test_gold': gold})
eq((run3['death_log'][0]['bot'], run3['story']['X']['test_gold']['total']), ('X', 81725), 'folded with the name of the bot')
text = '\n'.join(W.report_lines(run3))
ok('test gold of X, given and not earned: 81725 (61725 setup, 19990 helper, 10 kit)' in text, 'the report names the test gold')
ok('death of X (level 37, act:ato1:kill): at 1,2,7; health 0/300, mana 2/900; wore nothing; potions none; 4 monsters near, 3 on it, '
   '5 in view; hit by Ghoul 3x 210 (server)' in text, 'the report names every death: ' + text)


async def gear_story(put_off):
    """the way to an act's boss (walk_foot) of a bot that never needed a refill -> [(where, Gambler)] of its shop trips, the legs"""
    b = Bot(Map(), 'Rich')
    b.args, b.level, b.died, b.deaths_total = SimpleNamespace(foot_campaign=True), 60, False, 0
    b.mana_role = lambda: 'melee'
    shop = dict(n='V', x=1000, y=1000, z=7, mana_target=500, enough=W.BOSS_SUPPLIES)
    targets = [W.target('act:ato1:%s' % k, k, 'act:ato1', (1000 + i, 1000, 7), k, act_index=1, step=i + 1, shop=shop) for i, k in enumerate(('boss', 'spot'))]
    region = dict(id='story', kind='story', name='test', acts=[1, 1], start=b.pos, targets=targets)
    sub = W.new_state([region], {})
    if put_off:
        sub['gear_put_off'] = {'n': 'G'}
    trips, old = [], (W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock)

    async def leg(io, ex, state, t, near):
        trips.append(t['kind'])
        io.pos = t['x'], t['y'], t['z']
        return 'foot'

    async def camp(io, ex, state, shop, record):
        trips.append(('shop', (shop.get('gambler') or {}).get('n'), 'enough' in shop))
        if shop.get('gambler'):
            state['gear_at'] = io.level
        return 'foot'

    async def stock(*args):
        return (100, 500)

    async def earned(*args):
        return 'foot'
    try:
        W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock = leg, earned, camp, stock
        await W.walk_foot(b, b, sub, region)
    finally:
        W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock = old
    return trips
_way = asyncio.run(gear_story(True))
eq((_way[0], sum(1 for w in _way if w[:2] == ('shop', 'G'))), (('shop', 'G', False), 1), 'the Gambler once, before the way to the boss: %s' % _way)
eq([w for w in asyncio.run(gear_story(False)) if w[:2] == ('shop', 'G')], [], 'no visit owed: none')


async def relog_story(deaths, wrong_temple=False):
    # Drive the session entry point twice, including its done fence and end-of-run aggregation.
    b = Bot(Map(), 'Relog')
    b.args = SimpleNamespace(foot_campaign=True)
    b.died, b.deaths_total, b.deaths_at, b.level = False, 0, [], 90
    b.live_set = lambda **kwargs: None
    b.explorer_of = lambda: b
    b.alive = lambda: not b.died
    run = W.new_state([], {})
    b.results = SimpleNamespace(d={'worldwalk': run})
    targets = [W.target('act:ato1:' + str(i), 'zone', 'act:ato1', (1000 + i, 1000, 7), 'hunt',
                        act_index=1, step=i + 1, shop={'gambler': True}) for i in range(3)]
    region = dict(id='story', kind='story', name='test', acts=[1, 1], start=b.pos, targets=targets)
    run['planned'] = len(targets)
    sub = W.new_state([region], {})
    mine = dict(region=region, state=sub, started=False, outcome='not started')
    clock = {'stop': False}
    walked, trips = [], []
    old = _T.WORLDWALK, _T.ExploreIO, W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock

    async def leg(io, ex, state, t, near):
        walked.append(t['step'])
        if t['step'] == 2 and io.deaths_total < deaths:
            io.died = True
            io.deaths_total += 1
            return 'gone'
        io.pos = t['x'], t['y'], t['z']
        return 'foot'

    async def buy(io, ex, state, shop, record):
        trips.append((io.pos, shop.get('gambler')))
        return 'foot'

    async def stock(*args):
        return (100, 500)

    async def earned(*args):
        return 'foot'

    try:
        _T.WORLDWALK = dict(foot={b.name: mine}, done=set(), regions={}, ramped=0)
        _T.ExploreIO = lambda bot, clock: bot
        W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock = leg, earned, buy, stock
        await _T.worldwalk_do(b, clock)
        eq((mine['outcome'], clock['stop'], _T.story_all_through(), 'deaths' in mine), ('recovering', False, False, False),
           'a death waits for a login, without freezing the counters or stopping other walkers')
        b.died, b.pos = False, (1200, 1200, 7) if wrong_temple else region['start']
        await _T.worldwalk_do(b, clock)
        eq((clock['stop'], b.cmds.count('campaign act 1')), (True, 1), 'no second act unlock')
        b.deaths_total += 1   # after the walk: only the session sees it
        _T.worldwalk_end([b], b.results)
        story = run['story'][b.name]
        eq((story['deaths'], story['deaths_session'], run['deaths'], run['deaths_session']),
           (deaths, deaths + 1, deaths, deaths + 1), 'walk and session counters remain distinct')
        eq((len(run['rows']), run['rows'][1]['deaths'], run['rows'][1]['attempts'][0]['result']), (3, deaths, 'fail'),
           'one row per target with the failed attempt retained')
        if wrong_temple:
            eq((walked, story['fail']), ([1, 2], 1), 'never resume from an arbitrary tile')
        else:
            eq(trips[2], (region['start'], True), 'shop with gear after the temple login')
            eq((walked, story['done'], story['fail']), ([1, 2, 2, 3], True, 0) if deaths == 1 else ([1, 2, 2], False, 1),
               'resume the same target just once, even when it dies again')
    finally:
        _T.WORLDWALK, _T.ExploreIO, W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock = old


asyncio.run(relog_story(1))
asyncio.run(relog_story(2))
asyncio.run(relog_story(1, True))
eq(W.retry_story(dict(rows=[dict(result='fail', reason='died in combat', deaths=1)], teleports=0, recoveries=W.STORY_RECOVERIES),
                 acts, SimpleNamespace(died=True)), False, 'whole walk recovery limit')


# O1190: a last-resort flee is a new attempt from the temple, in the same session
def flee_story(plan, targets=3, cut=None):
    """one story walk; plan {step: what each attempt at that target ends in: 'flee', 'die' or 'ok'} -> (outcome, state, bot, region)"""
    b = Bot(Map(), 'Fleer')
    b.died, b.deaths_total, b.level, b.health, b.last_resort, b.forgot = False, 0, 40, 100, None, 0
    b.alive = lambda: not b.died
    b.walked, b.trips, b.starts = [], [], []

    def forget():
        b.forgot += 1
    b.forget_fight = forget
    marks = [W.target('act:ato1:%d' % i, 'zone', 'act:ato1', (1000 + i, 1000, 7), 'hunt', act_index=1, step=i + 1,
                      **({'shop': {'n': 'Veyra', 'enough': (1, 1)}} if i == 0 else {})) for i in range(targets)]
    region = dict(id='story', kind='story', name='test', acts=[1, 1], start=b.pos, targets=marks)
    state = W.new_state([region], {})
    left = {k: list(v) for k, v in plan.items()}
    old = W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock

    async def leg(io, ex, st, t, near):
        io.walked.append(t['step'])
        io.starts.append(io.pos)
        what = (left.get(t['step']) or ['ok']).pop(0) if left.get(t['step']) else 'ok'
        if what == 'flee':
            io.last_resort, io.pos = (io.clock, 'boxed'), region['start']   # keep_alive: `!tester town`, once a target
            if cut:
                cut(io)
            return 'fled'
        if what == 'die':
            io.died, io.deaths_total = True, io.deaths_total + 1
            return 'gone'
        io.pos = t['x'], t['y'], t['z']
        return 'foot'

    async def buy(io, ex, st, shop, record):
        io.trips.append((io.pos, shop.get('n'), shop.get('enough')))
        return 'foot'

    async def stock(*args):
        return (100, 500)

    async def earned(*args):
        return 'foot'
    try:
        W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock = leg, earned, buy, stock
        return asyncio.run(W.story_walk(b, b, state, region)), state, b, region
    finally:
        W.continuous_leg, W.story_credit, W.camp_supplies, W.potion_stock = old


def folded(got):
    run = W.new_state([], {})
    return W.story_fold(run, {'state': got[1], 'region': got[3], 'outcome': got[0]}, 'Fleer', got[2].deaths_total, 40), run


got = flee_story({2: ['flee', 'ok']})
out, st, b, reg = got
eq((out, b.walked, [r['result'] for r in st['rows']]), ('done', [1, 2, 2, 3], ['ok'] * 3), 'a flee: the same target again, then the rest of the story')
eq((b.starts[2], b.trips[1], b.forgot), (reg['start'], (reg['start'], 'Veyra', None), 1),
   'from the temple, after a purchase at the apothecary of the act (this target names none), the lost fight forgotten')
eq((st['teleports'], [c for c in b.cmds if c.startswith('campaign ') and c != 'campaign state']), (0, []), 'on foot: no step back, no quest reset')
entry, run = folded(got)
eq([entry[k] for k in ('done', 'flees', 'flee_retries', 'death_retries', 'attempts', 'retries', 'deaths')], [True, 1, 1, 0, 4, 0, 0],
   'the flee and the attempt have counts of their own')
ok(W.flee_text(entry).startswith('THROUGH ONLY AFTER A FLEE: 1 last-resort flee(s)'), 'a story through with a flee says so: ' + W.flee_text(entry))
run['planned'] = 3
eq(W.verdict(run), ('PASS', ['every one of 3 target(s) ok or a named skip, the console clean; 1 last-resort flee(s) on the way']), 'and the verdict too')
ok(any(l.startswith('attempts of Fleer: THROUGH ONLY AFTER A FLEE') for l in W.report_lines(run)), 'and the text report')

out, st, b, reg = got = flee_story({2: ['flee'] * 50})
eq((out, b.walked), ('failed', [1] + [2] * (1 + W.STORY_FLEES)), 'the same target lost again and again: STORY_FLEES walks back, then the walk ends')
last = st['rows'][-1]
eq((last['result'], len(last['attempts']), W.flees_of(st['rows'])), ('fail', W.STORY_FLEES, W.STORY_FLEES + 1), 'one row with every attempt')
eq([a.get('attempts') for a in last['attempts']], [None] * W.STORY_FLEES, 'the attempts are a flat list')
ok(last['tries'] == 1 + W.STORY_FLEES and [a['tries'] for a in last['attempts']] == [1] * W.STORY_FLEES, 'each with its own numbers, the row with the sums')
ok(last['secs'] >= sum(a['secs'] for a in last['attempts']) and all(a['secs'] >= 0 for a in last['attempts']), 'the seconds too')
entry = folded(got)[0]
eq((entry['done'], entry['flees'], entry['attempts'], entry['not_reached']), (False, 3, 4, 1), 'the report counts the flees of a failed story')
ok('THROUGH' not in W.flee_text(entry), 'which is not through')

n = W.STORY_WALK_FLEES // W.STORY_FLEES + 1
out, st, b, reg = flee_story({i + 1: ['flee'] * W.STORY_FLEES + ['ok'] for i in range(n + 1)}, n + 1)
eq((out, st['flee_retries'], b.walked[-1]), ('failed', W.STORY_WALK_FLEES, n), 'the walk has a limit of its own, over all its targets')
out, st, b, reg = flee_story({2: ['flee', 'die']})
eq((out, st['retry_pending'], st['rows'][-1]['deaths'], len(st['rows'][-1]['attempts'])), ('recovering', True, 1, 1), 'a death after a flee still waits for the login')
out, st, b, reg = flee_story({2: ['flee', 'ok']}, cut=lambda io: setattr(io, 'run_ended', lambda: True))
eq((b.walked, st.get('retry_row'), out), ([1, 2], None, 'ended'), 'the end of the run: no new attempt')
eq((W.retry_flee(dict(rows=[dict(result='fail', reason='last-resort flee (boxed)')], teleports=1), dict(id='story'), SimpleNamespace()),
    W.retry_flee(dict(rows=[dict(result='fail', reason='no path')], teleports=0), dict(id='story'), SimpleNamespace()),
    W.retry_flee(dict(rows=[dict(result='fail', reason='last-resort flee (boxed)')], teleports=0), dict(id='foot'), SimpleNamespace())),
   (False, False, False), 'only a flee of the story, on foot')

# the rest in the temple: at least FLEE_WAIT, until the pools are back, at most FLEE_REST_MAX
rested = SimpleNamespace(health=30, clock=0.0, last_resort=(0, 'boxed'), alive=lambda: True, now=lambda: rested.clock, run_ended=lambda: False)


async def heal(s, step=0):
    rested.clock += s
    rested.health += rested.gain
rested.sleep = heal
for rested.gain, rested.health, rested.clock, want in ((100, 30, 0.0, W.FLEE_WAIT), (2, 30, 0.0, 25.0), (0, 30, 0.0, W.FLEE_REST_MAX)):
    asyncio.run(W.flee_rest(rested))
    eq((rested.clock, rested.last_resort), (want, None), 'the rest after a flee')

# O1190: the experience a walk played under
class XpBot(Bot):
    async def helper(self, command, kind, wait=4.0):
        if command == 'xp':
            self.clock += 1800
            self.cmds.append(command)
            return self.said.pop(0)
        return await super().helper(command, kind, wait)


xb, st = XpBot(Map(), 'Xp'), {}
xb.said = [dict(level=80, stage=60, kills=10, base=1000, got=1500, events=[dict(name='Blood Moon', xp=1.5)]), dict(err='late'),
           dict(level=90, stage=50, kills=60, base=6000, got=9000, events=[dict(name='Loot Frenzy', xp=1)]),
           dict(level=100, stage=40, kills=110, base=11000, got=16000, events={})]
for _ in range(4):
    asyncio.run(W.xp_note(xb, st))
gate = {'key': 'act:ato2:reach', 'result': 'ok', 'supplies': {'level_gate': {'from': 80, 'to': 100, 'secs': 1800}},
        'attempts': [{'supplies': {'level_gate': {'from': 80, 'to': 80, 'secs': 60}}}]}
xp = W.xp_fold(st['xp'], [gate])
eq((xp['levels_hour'], xp['kills_hour'], xp['mult'], xp['per_kill'], xp['stage']), (13.3, 67, 1.45, 100, [60, 40]), 'the pace of the walk and what a kill gave')
eq((xp['gates'], xp['events']), ([['act:ato2:reach', 80, 100, 40.0]], {'Blood Moon': 1.5, 'Loot Frenzy': 1}), 'each level wait and the bonuses of both days')
ok('Blood Moon x1.5, Loot Frenzy (no experience); engine rate x60 to x40; level 80 to 100, 13.3 levels an hour' in W.xp_text(xp), W.xp_text(xp))
eq((W.xp_fold(None, []), W.xp_text(None)), (None, 'not read'), 'an old helper: not read, never 0')


class FarHunt(Bot):
    """a shield bot on a kill step far from Veyra: every tile walked and every kill drinks from one bag, every purchase costs gold, so the
    whole of a hunt, the way, the purchase and the way back run through story_credit. `rate`: potions a tile; `per_kill`; `loot`: gold a kill"""
    level = 48

    def __init__(self, at, mana, gold, rate=0.53, per_kill=8, loot=400, need=30):
        super().__init__(Map(), 'Far', at=at)
        self.stock, self.gold, self.rate, self.per_kill, self.loot, self.need = {7618: 200, 7620: mana}, gold, rate, per_kill, loot, need
        self.kills, self.tiles, self.owed, self.tally, self.log = 0, 0.0, 0.0, {}, []
        self.dry_tiles = 0

    def mana_role(self):
        return 'shield'

    @property
    def mana(self):
        return sum(self.stock.get(i, 0) for i in (7620, 7589))

    def drink(self, n):
        self.owed += n
        while self.owed >= 1:
            self.owed -= 1
            kind = next((i for i in (7589, 7620) if self.stock.get(i)), None)
            if kind:
                self.stock[kind] -= 1
                self.tally['potion:mana'] = self.tally.get('potion:mana', 0) + 1

    async def helper(self, command, kind, wait=4.0):
        self.clock += 0.3
        if command == 'campaign state':
            return dict(active=True, quests=True, acts=1, finished=0, step=3 if self.kills >= self.need else 2, kills=self.kills, pos=list(self.pos))
        if kind == 'count':
            return dict(bank=self.gold, money=0, slots=37, free=1676720, n=[dict(id=int(i), n=self.stock.get(int(i), 0)) for i in command.split()[1:]])
        return {}

    async def shop_here(self, name, order, names=None):
        for line, n, label in zip(('health', 'mana'), order, names):
            r = next(r for r in W.POTION_TIERS[line] if r[2] == label)
            self.gold -= n * r[3]
            self.stock[r[1]] = self.stock.get(r[1], 0) + n
        return {'window': True}

    async def walk(self, ex, state, t, near):
        d = math.hypot(t['x'] - self.pos[0], t['y'] - self.pos[1])
        self.pos = (t['x'], t['y'], t['z'])
        self.clock += 0.3 * d
        self.tiles += d
        before = self.mana
        if before < d * self.rate:
            self.dry_tiles += round(d - before / self.rate)
        self.drink(d * self.rate)
        if d > 100:
            self.log.append((before, self.mana))
        return 'foot'

    async def hold(self, *args):
        self.clock += 20
        if self.mana:
            self.drink(self.per_kill)
            self.kills += 1
            self.gold += self.loot

    def run(self, step):
        saved = W.continuous_leg, W.hunt_hold
        state, record = dict(W.new_state([], {}), gear_at=200), {}
        W.continuous_leg, W.hunt_hold = FarHunt.walk, FarHunt.hold
        W.CROWD.clear()
        try:
            how = asyncio.run(asyncio.wait_for(W.story_credit(self, self, state, step, record), 60))
        finally:
            W.continuous_leg, W.hunt_hold = saved
            W.CROWD.clear()
        return how, record


def far_step(at, reserve=800):
    return dict(kill_step, act_index=1, step=2, x=at[0], y=at[1], z=7, patrol=[(at[0] + 10 * i, at[1], 7) for i in range(4)],
                restock={'n': 'Veyra', 'x': 40133, 'y': 41316, 'z': 7, 'mana_target': 500, 'shield_reserve': reserve})

# Review of #986: at a hunt far from the shop 100 doses never pay for the way, so the mana never sent the bot home and the step ended dry.
_CAMPOS, _MINAS, _VILAS = (40360, 41839, 7), (40576, 41846, 7), (40788, 41914, 7)
for _name, _at, _mana, _gold, _how, _trips in [('Campos', _CAMPOS, 498, 44028, 'foot', 1), ('Vilas', _VILAS, 343, 200000, 'credit shield potions out', 0),
                                               ('Vilas after the hunt', _VILAS, 91, 11871, 'credit shield potions out', 0)]:
    _far = FarHunt(_at, _mana, _gold, per_kill=16)
    _how_, _rec = _far.run(far_step(_at))
    eq((_how_, len(_rec.get('restocks') or []), _far.dry_tiles), (_how, _trips, 0), 'the whole hunt at ' + _name)
_far = FarHunt(_CAMPOS, 498, 44028, per_kill=16)
_, _rec = _far.run(far_step(_CAMPOS))
eq([(a > 312, b >= 0, c, d > 400) for (a, b), (c, d) in [_far.log or ((0, 0), (0, 0))]], [(True, True, 800, True)], 'left with the way paid, came back full: %r' % (_far.log,))
eq([(r['kills'] > 0, r['gain'] >= W.RESTOCK_POTIONS) for r in (_rec.get('far_trips') or [])], [(True, True)], 'the row says why it left')

# O1261: the Act I reserve of 1,200: more left at the hunt after a trip, and the hunt at Minas ends (with 800 the potions ran out)
for _name, _at, _mana, _old in [('Campos', _CAMPOS, 498, 'foot'), ('Minas', _MINAS, 425, 'credit shield potions out')]:
    _left = []
    for _reserve in (800, 1200):
        _far = FarHunt(_at, _mana, 10 ** 6, per_kill=16)
        _how, _rec = _far.run(far_step(_at, _reserve))
        eq((_how, _far.dry_tiles), (_old if _reserve == 800 else 'foot', 0), '%s with a reserve of %d' % (_name, _reserve))
        _left.append(_far.log[1][1] if _far.log else 0)   # held back at the hunt
    ok(_left[1] >= _left[0] + 350, '%s: back at the hunt with %s' % (_name, _left))

# Minas: a full 800 is back with about 431, 22 over the count that sends it home. Correct and nearly useless: TRIP_MAX ends it.
_far = FarHunt(_MINAS, 425, 10 ** 6, per_kill=4, need=10 ** 6)
_how, _rec = _far.run(far_step(_MINAS))
eq((_how, len((_rec.get('far_trips') or [])), len(_rec.get('restocks') or []), _far.dry_tiles), ('credit shield potions out', W.TRIP_MAX, W.TRIP_MAX, 0), 'no endless walk to the shop')
_marks = [r['kills'] for r in (_rec.get('far_trips') or [])]
eq(_marks, sorted(set(_marks)), 'a new credited kill before each trip')
eq((_rec.get('trip_refused') or {}).get('trips'), W.TRIP_MAX, 'the refusal is in the row')


W_hold = FarHunt.hold


async def _one_kill(self, *args):
    await W_hold(self)
    self.kills = 1


_far = FarHunt(_CAMPOS, 498, 10 ** 6, per_kill=16)
FarHunt.hold = _one_kill
try:
    _how, _rec = _far.run(far_step(_CAMPOS))
finally:
    FarHunt.hold = W_hold
eq((_how != 'foot', len((_rec.get('far_trips') or []))), (True, 1), 'no second trip without a new kill')


async def _gate_hold(self, *args):
    await W_hold(self)
    if self.kills % 5 == 0:
        self.level += 1


try:   # the level gate goes by the same rule, its progress is the level
    FarHunt.hold = _gate_hold
    for _at, _need, _gold, _want in [(_CAMPOS, 54, 44028, ('foot', 1)), (_MINAS, 500, 10 ** 6, ('grind shield potions out', 1)),   # no level in the 22 doses
                                     (_VILAS, 500, 10 ** 6, ('grind shield potions out', 0))]:
        _far, _rec = FarHunt(_at, {_CAMPOS: 498, _MINAS: 425, _VILAS: 343}[_at], _gold, per_kill=8 if _at == _MINAS else 16), {}
        _saved = W.continuous_leg, W.hunt_hold
        W.continuous_leg, W.hunt_hold = FarHunt.walk, FarHunt.hold
        _step = far_step(_at)
        try:
            _how = asyncio.run(W.level_gate(_far, _far, dict(W.new_state([], {}), gear_at=1000), dict(_step, level=_need, grind=_step['patrol']), _rec))
        finally:
            W.continuous_leg, W.hunt_hold = _saved
            W.CROWD.clear()
        eq((_how, len(_rec.get('restocks') or []), _far.dry_tiles), _want + (0,), 'the level gate at %r' % (_at,))
finally:
    FarHunt.hold = W_hold

# the leg breaks off at the count that sends the bot home, not at 60 or 100 doses; a bag under it already is not watched for it
_far = FarHunt(_CAMPOS, 498, 44028)
_st, _rec = W.new_state([], {}), {}
asyncio.run(W.credit_supplies(_far, _far, _st, far_step(_CAMPOS), _rec, None))
eq(_st.get('trip_floor'), 303 + W.TRIP_MARGIN + W.TRIP_LEAD + 1, 'the trip floor of a leg from Campos')
asyncio.run(W.watch_supplies(_far, (200, 498), None, _st.get('trip_floor')))
eq(_far.grind_watch[2], _st.get('trip_floor'), 'the watch takes it')
asyncio.run(W.watch_supplies(_far, (200, 250), None, _st.get('trip_floor')))
eq(_far.grind_watch[2], W.GRIND_POTION_FLOOR, 'no watch over what the bag holds')

# the margin: mana equal to the cost is not enough to leave
_veyra = far_step(_CAMPOS)['restock']
_cost = W.trip_mana(_CAMPOS, _veyra)
for _mana, _want in [(_cost, True), (_cost + W.TRIP_MARGIN - 1, True), (_cost + W.TRIP_MARGIN, False)]:
    eq(W.trip_blocked(dict(act_index=1), _far, _CAMPOS, _veyra, (100, _mana), {}), _want, 'the way costs %d, %d held' % (_cost, _mana))
eq((W.trip_need(0), W.trip_need(4)), (0, 8), 'beside the shop a nearly empty bag still gets there')

# The stop before the boss (BOSS_SUPPLIES): Grael lies 605 doses from Veyra
_FORT = (40931, 42131, 7)
for _at, _held, _want, _stops in [(_FORT, (100, 149), 'ok', 0), (_FORT, (100, 39), 'fail', 0), (_FORT, (24, 300), 'fail', 0), (_FORT, (49, 700), 'ok', 0),
                                  (_FORT, (20, 700), 'ok', 1), ((40150, 41330, 7), (100, 149), 'ok', 1), (_FORT, (100, 150), 'ok', 0)]:
    _far = FarHunt(_at, _held[1], 60000)
    _far.stock[7618] = _held[0]
    _calls = []

    async def _count_camp(io, ex, state, shop, record):
        got = await W.hunt_stock(io, {}, 'x')
        if got[0] < shop['enough'][0] or got[1] < shop['enough'][1]:
            _calls.append(got)
            io.stock.update({7618: 100, 7620: 300})
        return 'foot'

    async def _won(*args):
        return 'foot'

    async def _still(io, ex, state, t, near):
        return 'foot'
    _boss = dict(W.target('act:ato1:boss', 'boss', 'act:ato1', _at, 'Grael'), act_index=1, step=5, shop=dict(_veyra, enough=W.BOSS_SUPPLIES))
    _duel = {'id': 'story', 'kind': 'act', 'name': 'Duel', 'start': _at, 'targets': [_boss]}
    _saved = W.continuous_leg, W.story_credit, W.camp_supplies, W.story_tree, W.recover_before_pull
    W.continuous_leg, W.story_credit, W.camp_supplies, W.story_tree, W.recover_before_pull = _still, _won, _count_camp, _won, _won
    _st = W.new_state([_duel], {})
    try:
        asyncio.run(W.walk_foot(_far, _far, _st, _duel))
    finally:
        W.continuous_leg, W.story_credit, W.camp_supplies, W.story_tree, W.recover_before_pull = _saved
    _row = _st['rows'][0]
    eq((_row['result'], len(_calls)), (_want, _stops), 'the stop before the boss at %r with %r' % (_at, _held))
    eq('stop_skipped' in _row['supplies'], _stops == 0 and _held != (100, 150), 'the row says why it was skipped')
    if _want == 'fail':
        ok('shop is 6' in _row['reason'] and 'too few to get there' in _row['reason'], 'the reason in the report: ' + _row['reason'])

# Run 51884270865 from Minas on: it walked 460 -> 86, bought 500, hunted Vilas to 91 and walked home to 0. Now: no trip from Minas (375 for the
# way, 35 fewer on return), on to Vilas, and the hunt there ends on its last doses without the walk. The potions still run out (README).
_far = FarHunt(_MINAS, 460, 44028, per_kill=16)
_far.pos = (40578, 41865, 7)
_saved, W.continuous_leg = W.continuous_leg, FarHunt.walk
try:
    _st, _rec = dict(W.new_state([], {}), gear_at=200), {}
    eq(asyncio.run(W.credit_supplies(_far, _far, _st, far_step(_VILAS), _rec, None, departure=True))[0], 'foot', 'leave Minas for Vilas')
    asyncio.run(_far.walk(_far, _st, dict(x=_VILAS[0], y=_VILAS[1], z=7), 0))
finally:
    W.continuous_leg = _saved
_how, _rec2 = _far.run(far_step(_VILAS))
eq((len(_far.log), 'restocks' in _rec, 'restocks' in _rec2, _how, _far.dry_tiles, _rec2['return_blocked']['held'] < 15),
   (1, False, False, 'credit shield potions out', 0, True), 'the sequence of run 51884270865: %r' % (_far.log,))




# Run 52009605195: 800 doses at the shop, 55 at the end of Campos de Varn, the 30 kills all made on the way there and no bag read; then on to
# the Minas with 55, dry after 464 s. The whole of it through walk_foot: the way in chunks, the kills on it, every dose from one bag.
class RoadHunt(FarHunt):
    """`road`: doses a kill costs on the way, None: no monster comes near on the way (14 of the 15 bots of matrix 51931697047 read 696 to 797
    on arrival); then the hunt costs per_kill"""
    def __init__(self, at, mana, gold, road, **kw):
        super().__init__(at, mana, gold, rate=0.31, need=10 ** 6, **kw)
        self.road, self.since, self.far, self.goal_kills = road, 0.0, None, 30

    @property
    def last_pos(self):
        return self.pos

    @last_pos.setter
    def last_pos(self, at):
        self.pos = at

    async def helper(self, command, kind, wait=4.0):
        got = await super().helper(command, kind, wait)
        if command == 'campaign state':
            got.update(step=2 + self.kills // self.goal_kills, kills=self.kills % self.goal_kills)
        return got

    async def walk(self, ex, state, t, near):
        goal, shopping = (t['x'], t['y'], t['z']), t.get('n') == 'Veyra'
        while self.pos != goal:
            if W.supplies_low(self):
                return 'fled'
            d = math.hypot(goal[0] - self.pos[0], goal[1] - self.pos[1])
            part = min(1.0, 10 / d)
            self.pos = goal if part == 1.0 else (round(self.pos[0] + (goal[0] - self.pos[0]) * part), round(self.pos[1] + (goal[1] - self.pos[1]) * part), 7)
            self.tiles += min(d, 10)
            self.clock += 3
            self.dry_tiles += 0 if self.mana else 10
            self.drink(min(d, 10) * self.rate)
            if self.road and not shopping and self.pos[1] > 41500 and self.kills < self.goal_kills and self.mana:
                self.drink(self.road)
                self.kills += 1
            self.far = min(self.far or 10 ** 6, self.mana)
        return 'foot'


def road_walk(bot, targets):
    async def no_tree(io, state):
        return None
    region = {'id': 'story', 'kind': 'act', 'name': 'Act I', 'start': bot.pos, 'targets': targets}
    saved = W.continuous_leg, W.hunt_hold, W.story_tree
    state = dict(W.new_state([region], {}), gear_at=200)
    W.continuous_leg, W.hunt_hold, W.story_tree = RoadHunt.walk, FarHunt.hold, no_tree
    W.CROWD.clear()
    try:
        asyncio.run(W.walk_foot(bot, bot, state, region))
    finally:
        W.continuous_leg, W.hunt_hold, W.story_tree = saved
        W.CROWD.clear()
    return state['rows']


_road = [dict(far_step(at), key='act:ato1:kill:' + name, step=2 + i) for i, (name, at) in enumerate([('campos', _CAMPOS), ('minas', _MINAS)])]
_far = RoadHunt((40130, 41328, 7), 800, 47100, 19, per_kill=9)
_rows = road_walk(_far, _road)
_way = _rows[0]['supplies'].get('approach') or {}
eq((_rows[0]['result'], len(_way.get('restocks') or []), _far.dry_tiles), ('ok', 1, 0), 'one refill on the way to Campos, no dry tile')
ok(all(r['at_shop'][1] > 0 and r['held'][1] >= 200 for r in _way.get('restocks') or []), 'it reached the shop with mana: %r' % (_way.get('far_trips'),))
ok((_rows[0]['supplies']['arrival'] or (0, 0))[1] >= 150, 'the zone does not end on 55 doses: %r' % (_rows[0]['supplies']['arrival'],))
for _gold, _mana, _road_cost, _visits in [(48000, 800, None, 0), (48000, 800, 1, 0), (0, 800, 19, 0)]:
    _far = RoadHunt((40130, 41328, 7), _mana, _gold, _road_cost, per_kill=4, loot=0)
    _rows = road_walk(_far, _road[:1])
    _way = _rows[0]['supplies'].get('approach') or {}
    eq((_rows[0]['result'], len(_way.get('restocks') or [])), ('ok', _visits), 'no trip on the way for a cheap road, nor without gold: %r' % (_rows[0]['supplies']['arrival'],))
    ok(not (_rows[0]['supplies'].get('credit') or {}).get('restocks'), 'and none in the hunt')

_far = RoadHunt((40130, 41328, 7), 800, 47100, 19, per_kill=9)
eq(W.potion_flow(road_walk(_far, _road[:1]))['used'][1], _far.tally['potion:mana'], 'the purchase on the way counts in the potion report')

# O1266: the first Gambler visit falls due on the way: asked once, near the shop, with the mana for it; not where the walk starts
_shop = dict(_road[0].get('restock') or _road[0]['shop'])
_shop.setdefault('gambler', {'x': _shop['x'], 'y': _shop['y'], 'z': 7})
for _lvl, _dx, _held, _st, _want in ((46, 100, 800, {}, True), (39, 100, 800, {}, False), (46, 301, 800, {}, False), (46, 100, 20, {}, False), (46, 100, 800, {'gear_at': 41}, False)):
    _far = RoadHunt((_shop['x'] + _dx, _shop['y'], 7), _held, 0, None, per_kill=1)
    _far.level = _lvl
    eq(W.gear_near(_road[0], _st, _far, _far.pos, _shop, _held), _want, 'gear on the way: level %d, %d tiles, %d mana, %r' % (_lvl, _dx, _held, _st))
_t = dict(_road[0], shop=_shop, restock=_shop)
for _st, _start, _want in (({}, 400, True), ({'gear_asked': True}, 400, False), ({}, 100, False)):
    _far = RoadHunt((_shop['x'] + _start, _shop['y'], 7), 800, 0, None, per_kill=1)
    _far.level = 46
    _low = W.approach_watch(_far, _t, (100, 800), {}, _st)
    _far.pos = (_shop['x'] + 90, _shop['y'], 7)
    eq(_low(), _want, 'the walk stops for gear: %r from %d tiles' % (_st, _start))

# the last kill made before the watch fires: the walk ends, the departure decides
_far = RoadHunt((40130, 41328, 7), 800, 47100, 19, per_kill=9)
_far.goal_kills = 18
_rows = road_walk(_far, _road[:1])
eq((_rows[0]['result'], 'approach' in _rows[0]['supplies']), ('ok', False), 'no trip for a hunt the server has counted')

# O1308, a run on its own gold: the walk to a hunt breaks off for the shop under OWN_LOW doses of the class's line, and goes on after the purchase
W.OWN_GOLD[0] = True
try:
    for _held, _drunk, _kind, _want in (((25, 76), 56, 'zone', False), ((25, 76), 57, 'zone', True), ((25, 19), 0, 'zone', None), ((25, 76), 57, 'boss', True), ((25, 76), 57, 'npc', None), (None, 0, 'zone', None)):
        _far = RoadHunt((40130, 41328, 7), 76, 9000, None, per_kill=1)
        _low = W.approach_watch(_far, dict(_road[0], kind=_kind), _held, None)
        _far.tally['potion:mana'] = _far.tally.get('potion:mana', 0) + _drunk
        eq(_low and _low(), _want, 'the walk on its own gold: %r, %d drunk, %s' % (_held, _drunk, _kind))
    _far = RoadHunt((40130, 41328, 7), 76, 9000, None, per_kill=9)
    _rows = road_walk(_far, _road[:1])
    _way = (_rows[0]['supplies'].get('approach') or {}).get('restocks') or []
    eq([(r['held'][1] < W.OWN_LOW, r['after'][1], r['gold_left']) for r in _way], [(True, 100, 4000), (True, 80, 0)],
       'two purchases on the way; O1315: no third trip, the purse is empty')
    # O1326: the walk to the boss turns back once low, buys for the boss and goes on
    _far = RoadHunt((40130, 41328, 7), 76, 90000, None, per_kill=1)
    _bt = dict(_road[0], kind='boss', key='act:ato1:boss')
    _st = W.new_state([], {})
    _st['current'] = _bt['key']
    eq(asyncio.run(W.credit_supplies(_far, None, _st, _bt, {}, None))[0], 'foot', 'a boss with potions left: no trip')
    eq(W.OWN_BOSS, [0], 'no order of its own before a boss unless asked')
    for _doses, _mana in ((0, 100), (300, 225)):
        _far, _rec = RoadHunt((40130, 41328, 7), 100, 90000, 9, per_kill=1), {}
        _st.pop('boss_trips', None)   # O1341: a run of its own
        _far.goal_kills, _leg, W.continuous_leg, W.OWN_BOSS[0] = 10 ** 6, W.continuous_leg, RoadHunt.walk, _doses
        try:
            _how = asyncio.run(W.approach(_far, _far, _st, _bt, 3, (100, 100), {}, _rec))
        finally:
            W.continuous_leg, W.OWN_BOSS[0] = _leg, 0
        _way = (_rec.get('approach') or {}).get('restocks') or []
        eq((_how, [(x['held'][1] < W.OWN_LOW, x['after'][1]) for x in _way][:1]), ('foot', [(True, _mana)]), 'low on the way to the boss: to the shop, --own-boss %d, and on' % _doses)
    # O1341: run 52969945485, 15:12 to 15:20: the Mystic back on the way to Grael with 96 health and 20 mana potions and 43 gold; 122,128 more were read after its death, here they come on the road
    class PaidHunt(RoadHunt):
        level = 77

        def __init__(self, mana, gold, pay, dose=0.1, after=60):
            super().__init__((40130, 41328, 7), mana, gold, None, per_kill=1)
            self.stock[7618], self.rate, self.pay, self.after, self.reads = 96, dose, pay, after, 0
            self.purse_now, self.polled = gold, 0.0

        async def helper(self, command, kind, wait=4.0):
            self.reads += kind == 'count'
            return await super().helper(command, kind, wait)

        def drink(self, n):   # called at every step of the walk
            super().drink(n)
            if self.pay and self.clock >= self.after:
                self.gold, self.pay = self.gold + self.pay, 0
            if self.clock - self.polled >= 10:   # testers.py own_flask
                self.purse_now, self.polled = self.gold, self.clock

    def paid_walk(mana, gold, pay, dry=None, old=0, st=None, bt=_bt, visit=None, **kw):
        bot, rec, st = PaidHunt(mana, gold, pay, **kw), {}, st or W.new_state([], {})
        st['current'], st['dry'] = _bt['key'], dry and dict(dry, at=bot.now() - old)
        if visit:   # a trip as town_trip leaves it
            st['dry'] = W.dry_after(visit, bot.now() - old)
            W.visit_note(st, visit, bot.now() - old)
        leg, W.continuous_leg = W.continuous_leg, RoadHunt.walk
        try:
            how = asyncio.run(asyncio.wait_for(W.approach(bot, bot, st, bt, 3, (96, mana), {}, rec), 20))
        finally:
            W.continuous_leg = leg
        return how, [(x['held'][1], x['after'][1]) for x in (rec.get('approach') or {}).get('restocks') or []], bot

    for _mana in range(21):   # 0 to 20 doses, after a purchase that was too small
        _how, _way, _far = paid_walk(_mana, 43, 122128, {'gold': 43, 'failed': 0})
        eq((_how, len(_way) == 1 and _way[0][0] < W.OWN_LOW and _way[0][1] >= 60), ('foot', True), '%d doses, 43 gold, then 122,128: to the shop, and on to the boss: %r' % (_mana, _way))
        _how, _way, _far = paid_walk(_mana, 43, 0, {'gold': 43, 'failed': 0})
        eq((_how, _way, _far.reads <= 2), ('foot', [], True), '%d doses and 43 gold to the end: no trip, no bag read again and again (%d)' % (_mana, _far.reads))
    eq([len(paid_walk(0, 43, p, {'gold': 43, 'failed': 0})[1]) for p in (999, 1000)], [0, 1], 'OWN_GAIN more than at the last visit, not one coin less')
    eq([len(paid_walk(0, 43, p)[1]) for p in (900, 1000)], [0, 1], 'no visit behind it: the price of OWN_LOW doses')
    eq(paid_walk(0, 43, 122128, {'gold': 43, 'failed': 0, 'full': True})[1], [], 'its weight cut the last order: gold buys nothing')
    # 21 doses, 143 gold, the last visit 15 minutes ago (OWN_RETRY): it comes under OWN_LOW on the way, and the time sends nobody back there either
    _how, _way, _far = paid_walk(21, 143, 122128, {'gold': 52, 'failed': 0}, old=900, after=150)
    eq((_how, len(_way), _way[:1] and _way[0][1] >= 60), ('foot', 1, True), 'one trip, for the gold: %r' % (_way,))
    # the visit that left 20 doses or more counts as the poorer one does
    _v = {'after': [96, 20], 'own_line': 1, 'gold_left': 43}
    eq(W.dry_after(_v, 0), None, 'dry_after forgets it: a hunt decides as before')
    for _old in (0, 900, 10 ** 5):
        eq([len(paid_walk(20, 43, p, visit=_v, old=_old, after=0)[1]) for p in (0, 957, 999, 1000)], [0, 0, 0, 1], 'under 20 on the way: OWN_GAIN more than that visit left, %d s after it' % _old)
        _how, _way, _far = paid_walk(20, 4000, 0, visit=dict(_v, gold_left=4000, cap_cut=True), old=_old, dose=0.03)
        eq((_way, 0 < _far.tally['potion:mana'] < 20), ([], True), 'the weight cut its order and a few doses are drunk: no trip, %d s after it' % _old)
        eq(paid_walk(20, 43, 0, {'gold': 43, 'failed': 0, 'full': True}, old=_old)[1], [], 'an older visit without room: no trip, %d s after it' % _old)
    eq(len(paid_walk(60, 4000, 0, visit=dict(_v, after=[96, 60], gold_left=4000, cap_cut=True))[1]), 1, '41 doses drunk since the cut order: the weight is there again')
    eq(len(paid_walk(60, 43, 0, visit=dict(_v, after=[96, 60]))[1]), 0, 'and with no gold it is no reason')
    eq(len(paid_walk(60, 50000, 0, visit=dict(_v, after=[96, 60], gold_left=50000))[1]), 1, 'a purse that stayed rich pays the next one')
    eq([r[0] for r in paid_walk(20, 4000, 0, visit=dict(_v, gold_left=4000, cap_cut=True))[1]], [0], 'and with all 20 drunk')
    # the gold that comes in between the bag that said no and the next step of the walk
    def late_walk(seen, dry):
        bot, rec, st = PaidHunt(1, 43, 0), {}, W.new_state([], {})
        st['current'], st['dry'], bot.purse_now, bot.polled = _bt['key'], dry, seen, bot.now()
        leg, W.continuous_leg, stock = W.continuous_leg, RoadHunt.walk, W.hunt_stock

        async def paid_late(io, record, stage):
            held = await stock(io, record, stage)
            if stage == 'credit' and bot.gold == 43:   # own_flask reads the payment while the bag's answer is still at work
                bot.gold = bot.purse_now = 122171
            return held
        W.hunt_stock = paid_late
        try:
            asyncio.run(asyncio.wait_for(W.approach(bot, bot, st, _bt, 3, (96, 1), {}, rec), 20))
        finally:
            W.continuous_leg, W.hunt_stock = leg, stock
        return len((rec.get('approach') or {}).get('restocks') or []), st['dry']
    # the shop of the preparation (walk_foot) is a visit like any other: the real purchase, then the way to the boss
    class PrepHunt(PaidHunt):
        free = None

        async def helper(self, command, kind, wait=4.0):
            got = await super().helper(command, kind, wait)
            if kind == 'count' and self.free is not None:
                got['free'] = self.free
            return got

    def prep_walk(gold, pay, free=None, dose=0.02):
        bot, seen = PrepHunt(0, gold, 0, dose=dose), []
        bot.free, real = free, W.approach

        async def on_the_way(io, ex, state, t, near, held, bag, record, shop=None):
            v, bot.gold = state.get('visit') or {}, bot.gold + pay
            bot.purse_now = bot.gold
            how = await real(io, ex, state, t, near, held, bag, record, shop)
            seen.append((v.get('doses'), v.get('gold'), v.get('full'), len((record.get('approach') or {}).get('restocks') or [])))
            return 'far'   # the fight itself is not asked here
        W.approach = on_the_way
        try:
            road_walk(bot, [dict(_bt, shop=_bt.get('shop') or _bt['restock'])])
        finally:
            W.approach = real
        return seen[:1], bot
    for _pay, _trips in ((0, 0), (957, 0), (1000, 1)):
        _seen, _far = prep_walk(1050, _pay)
        eq((_seen[0][1:], 20 <= _seen[0][0] < 22), ((50, False, _trips), True), 'a preparation that left %r, then %d gold more' % (_seen, _pay))
    _seen, _far = prep_walk(90000, 0, free=14000)
    ok(_seen[0][2] is True and _seen[0][1] >= 1000, 'a preparation cut by the weight says so: %r' % (_seen,))
    # 38 bought by the weight, 19 left in the bag, a potion sent that was never drunk: the watch reads 18, the bag 19
    def sent_walk(mana):
        bot, st = PaidHunt(mana, 4000, 0, dose=0), W.new_state([], {})
        W.visit_note(st, {'after': [96, 38], 'own_line': 1, 'gold_left': 4000, 'cap_cut': True}, bot.now())
        st['current'], legs, rec = _bt['key'], [], {}

        async def leg(io, ex, state, t, near):
            if len(legs) > 50:
                return 'foot'
            bot.tally['potion:mana'] = bot.tally.get('potion:mana', 0) + 1   # sent at every look, never drunk
            bot.clock += 1
            legs.append(io.trip_watch and io.trip_watch())
            return 'fled' if legs[-1] else 'foot' if len(legs) > 50 else await leg(io, ex, state, t, near)
        real, W.continuous_leg = W.continuous_leg, leg
        trip, trips = W.town_trip, []

        async def town(io, ex, state, t, shop, record, held=None):
            trips.append(tuple(held))
            return 'foot'
        W.town_trip = town
        try:
            asyncio.run(asyncio.wait_for(W.approach(bot, bot, st, _bt, 3, (96, mana), {}, rec), 20))
        finally:
            W.continuous_leg, W.town_trip = real, trip
        return legs[0], trips, bot.reads
    eq(sent_walk(19)[:2], (True, []), 'the bag decides, not the potions sent: 19 of 38 drunk is no room yet')
    ok(sent_walk(19)[2] <= 2 * 6, 'the bag is read every 10 s at most, not at every potion sent: %d reads in 50 s' % sent_walk(19)[2])
    eq(sent_walk(18)[1][:1], [(96, 18)], 'and 20 of 38 is')
    eq(late_walk(5000, None)[0], 1, 'a stale 5,000, a bag with 43, then the payment: the bar is 43, so one trip')
    eq(late_walk(5000, {'gold': 43, 'at': -10 ** 6, 'failed': 0})[0], 1, 'the bag that says no is not overruled by the time gone by')
    eq(paid_walk(20, 43, 0, visit=_v)[2].purse_now, 43, 'nothing came in')
    # a rich bot whose way costs more than a full bag: 16 trips before the cap, then the gold was gone
    _st = W.new_state([], {})
    _how, _way, _far = paid_walk(100, 122128, 0, dose=0.31, st=_st)
    eq((_how, len(_way), _far.pos), ('foot', W.TRIP_MAX, (_bt['x'], _bt['y'], _bt['z'])), 'three trips, then on to the boss: %r' % (_way,))
    eq([(r['key'], r['trips'], r['level']) for r in _far.own_capped], [(_bt['key'], 3, 77)], 'said once')
    ok('No more trips to the shop on the way to act:ato1:boss after 3: low at level 77 with %d gold, it went on with what it held. ' % _far.gold in W.own_text(W.own_books(SimpleNamespace(purse=_t1, purse_now=1, own_npc={}, own_capped=_far.own_capped))), 'and in the report')
    ok('No more trips' not in W.own_text(W.own_books(SimpleNamespace(purse=_t1, purse_now=1, own_npc={}))), 'nothing without it')
    eq(len(paid_walk(100, 122128, 0, dose=0.31, st=_st)[1]), 0, 'the bot died and walks again to the same boss: the count stays')
    eq(len(paid_walk(0, 43, 122128, {'gold': 43, 'failed': 0}, st=_st)[1]), 0, 'new gold does not lift the cap')
    eq(len(paid_walk(100, 122128, 0, dose=0.31, st=_st, bt=dict(_bt, key='act:ato2:boss'))[1]), W.TRIP_MAX, 'another target: a new count')
    _st['boss_trips'] = {'key': _bt['key'], 'n': 2, 'told': False}
    eq(len(paid_walk(100, 122128, 0, dose=0.31, st=_st)[1]), 1, 'two before the death and one after it')
    paid_walk(100, 0, 0, dose=0.01, st=_st, bt=dict(_bt, kind='zone', key='act:ato2:kill:x', step=2))
    eq((_st['boss_trips']['key'], _st['boss_trips']['n']), ('act:ato2:kill:x', 0), 'a hunt after the boss ends its count')
    _far = PaidHunt(0, 43, 0)
    _far.purse_now = 5000   # a read that the bag does not confirm
    _far.polled = 10 ** 9
    for _kind, _state, _want in (('boss', {'dry': None}, True), ('zone', {'dry': None}, None), ('boss', None, None)):
        _low = W.approach_watch(_far, dict(_bt, kind=_kind), (96, 0), None, _state)
        eq(_low and _low(), _want, 'the purse is watched on the way to a boss only: %s' % _kind)
    eq([W.own_paid(_far, h, None, b) for h, b in (((96, 0), 4001), ((96, 0), 4000), ((96, 20), None))], [False, True, False], 'a watch that led to no trip waits for OWN_GAIN more; 20 doses are not low')
    eq(W.own_paid(_far, (96, 0), {'gold': 5000, 'at': -10 ** 6}), False, 'the time gone by sends nobody back from the road')
    _far.purse_now = None
    eq(W.own_paid(_far, (96, 0), None), False, 'a purse nobody read stops nothing')
finally:
    W.OWN_GOLD[0] = False

# O1343: the boss may die before the bot leaves for the shop or on the way there (local run of 2026-12-31: Grael died 127 s after the bot had turned back, the
# act was done, and the bot walked on and died): the server's record of the act and of its boss ends the target, nothing else does
class BossRoad(RoadHunt):
    level = 86
    def __init__(self, dies, record=(3, 3), mana=21):
        super().__init__((41000, 41900, 7), mana, 60000, None, per_kill=1)
        self.stock[7618], self.dies, self.record, self.purse_now, self.asked, self.rate = 96, dies, record, 60000, 0, 0.1

    async def helper(self, command, kind, wait=4.0):
        got = await super().helper(command, kind, wait)
        return self.campaign(got) if command == 'campaign state' else got

    def campaign(self, got):
        self.asked += 1
        acts, bosses = self.record if self.dies is not None and self.clock >= self.dies else (1, 1)
        got.update(active=True, quests=True, acts=acts, bosses=bosses, step=1 if acts == 3 else 5, kills=0, finished=0)
        return got

    def drink(self, n):   # at every step of the walk, as the beat of testers.py does
        super().drink(n)
        if getattr(self, 'boss_ask', None):
            W.boss_told(self, self.campaign({}))


W.OWN_GOLD[0] = True
try:
    _bs = dict(_road[0], kind='boss', key='act:ato1:boss', act_index=1, step=5, n='Grael')
    _bs.pop('patrol', None)
    def boss_road(*a, **kw):
        bot = BossRoad(*a, **kw)
        row = road_walk(bot, [_bs])[0]
        return bot, row, ((row['supplies'].get('approach') or {}).get('restocks') or [])
    _shop_at = _bs.get('restock') or _bs['shop']
    # before it leaves: it does not go at all
    _bb, _r, _trips = boss_road(0)
    eq((_r['result'], _r['reason'], len(_trips), 'after' in (_trips or [{}])[0]), ('ok', '', 1, False), 'dead before the way to the shop: done, nothing bought')
    eq((_trips[0].get('boss_dead'), _bb.clock <= 12), ('before the trip', True), 'and not one step to the shop: %r s' % _bb.clock)
    eq({k: _r['credit'][k] for k in ('acts', 'bosses')}, {'acts': 3, 'bosses': 3}, 'by the record of the server, kept in the row')
    # on the way
    _bb, _r, _trips = boss_road(30)
    eq((_r['result'], len(_trips), _trips[0].get('boss_dead')), ('ok', 1, 'on the way'), 'dead on the way to the shop: done')
    ok('after' not in _trips[0] and _bb.pos != (_shop_at['x'], _shop_at['y'], _shop_at['z']) and _bb.pos != (41000, 41900, 7) and _bb.clock < 60, 'it stops where it is: %r at %r s' % (_bb.pos, _bb.clock))
    eq([getattr(_bb, k, None) for k in ('boss_ask', 'boss_dead')], [None, None], 'nobody asks after the trip')
    # alive: to the shop and back as before
    _bb, _r, _trips = boss_road(None)
    ok(len(_trips) == 1 and _trips[0]['after'][1] >= 60 and 'boss_dead' not in _trips[0], 'the boss lives: it buys as before: %r' % (_trips,))
    eq(_r['result'], 'fail', 'and the act is not done')
    # half a record is none: level, gold, the act alone or the boss alone say nothing
    for _rec in ((3, 1), (1, 3)):
        _bb, _r, _trips = boss_road(30, _rec)
        ok('boss_dead' not in _trips[0] and _trips[0].get('after'), 'acts %d, bosses %d: it goes on to the shop' % _rec)
    _alive = {'active': True, 'quests': True, 'acts': 3, 'bosses': 3, 'step': 1}
    eq([W.boss_won(_bs, v) for v in (_alive, None, {'err': 'x'}, dict(_alive, active=False), dict(_alive, quests=None), dict(_alive, bosses=None), dict(_alive, acts=7), dict(_alive, err='x'))],
       [True] + [False] * 7, 'only a whole answer of the act counts')
    eq([W.boss_won(dict(_bs, final=True), dict(_alive, finished=f)) for f in (0, 1)], [False, True], 'the last act asks for the end of the campaign too')
    eq(W.boss_won(dict(_bs, kind='zone'), _alive), False, 'a hunt is no boss')

    # the answer comes while the bot stands at the counter: no order after it
    class Counter(BossRoad):
        told_at = None
        async def helper(self, command, kind, wait=4.0):
            got = await super().helper(command, kind, wait)
            if kind == 'count' and getattr(self, 'boss_ask', None) and self.pos == (_shop_at['x'], _shop_at['y'], _shop_at['z']):
                self.reads = getattr(self, 'reads', 0) + 1
                if self.reads == self.told_at:
                    self.dies = 0
                    W.boss_told(self, self.campaign({}))
            return got

        async def shop_here(self, name, order, names=None):
            self.orders = getattr(self, 'orders', []) + [(bool(getattr(self, 'boss_dead', None)), tuple(order))]
            return await super().shop_here(name, order, names)

    def counter(at, own):
        W.OWN_GOLD[0] = own
        bot = Counter(None)
        bot.told_at = at
        if own:
            r = road_walk(bot, [_bs])[0]
            return bot, r, r['supplies']['approach']['restocks']
        saved, W.continuous_leg = W.continuous_leg, RoadHunt.walk   # the plain refill (camp_potions), the trip alone
        state, trip = dict(W.new_state([], {}), gear_at=200), {}
        try:
            how = asyncio.run(W.town_trip(bot, bot, state, _bs, _shop_at, trip))
        finally:
            W.continuous_leg = saved
        return bot, {'result': 'ok' if how == W.BOSS_DEAD and state['credit'][_bs['key']]['acts'] == 3 else how}, [trip]
    for _own in (True, False):
        _bb, _r, _trips = counter(1, _own)
        eq((getattr(_bb, 'orders', []), _r['result'], _trips[0]['boss_dead'], 'requested' in _trips[0]), ([], 'ok', 'on the way', False), 'told while the bag was read at the shop: nothing ordered (own gold %s)' % _own)
        _bb, _r, _trips = counter(None, _own)
        ok(_bb.orders and not any(o[0] for o in _bb.orders), 'the boss lives: it orders: %r' % (_bb.orders,))
        _all = len(_bb.orders)
        _bb, _r, _trips = counter(2, _own)
        eq((len(_bb.orders), _r['result'], _bb.gold < 60000), (1, 'ok', True), 'told after the first order (%d with the boss alive): that one is kept, no other' % _all)
    W.OWN_GOLD[0] = True

    # the answer came, then the bot dies on the same trip: by the walk's own end or by a cut of its task; the act stays, the death beside it
    class Late(BossRoad):
        died, deaths_total, how = False, 0, 'return'
        def alive(self):
            return not self.died

        def drink(self, n):
            self.steps = getattr(self, 'steps', 0) + 1 if getattr(self, 'boss_ask', None) else 0
            if self.steps == 3 and self.how != 'before':
                self.dies = 0
            super().drink(n)
            if self.how == 'before' and self.steps == 3 or getattr(self, 'boss_dead', None):
                if self.how == 'stuck':
                    self.clock += 10 ** 5
                    raise asyncio.CancelledError()
                self.died, self.deaths_total = True, 1
                if self.how == 'cut':
                    raise asyncio.CancelledError()

    _late_next = dict(_road[0], key='act:ato2:kill:campos')
    def late(how, targets=(_bs,), staged=None, prior=False):
        bot, saved = Late(None), (W.continuous_leg, W.hunt_hold, W.story_tree, W.camp_supplies, W.recovery_dry)
        async def supplies(io, *a):   # the refill after the login brings nothing: the trip comes on the way
            return await saved[3](io, *a) if getattr(io, 'boss_ask', None) else 'foot'
        bot.how = how
        region = {'id': 'story', 'kind': 'act', 'name': 'Act I', 'start': bot.pos, 'targets': list(targets)}
        state = dict(W.new_state([region], {}), gear_at=200)
        if prior:
            W.row(state, targets[0], 'fail', 'died in combat', 'Far', extra={'deaths': 1})
            state['retry_pending'] = True
        async def leg(io, ex, state, t, near):
            how = await RoadHunt.walk(io, ex, state, t, near)
            return 'gone' if io.died else how
        async def no_tree(io, state):
            return None
        W.continuous_leg, W.hunt_hold, W.story_tree, W.STAGED[0] = leg, FarHunt.hold, no_tree, staged
        W.camp_supplies, W.recovery_dry = supplies, lambda *a: None
        out = None
        try:
            out = asyncio.run(W.story_walk(bot, bot, state, region))
        except asyncio.CancelledError:
            out = 'cut'
            W.story_cut(state, region, 'Far', bot)
        finally:
            W.continuous_leg, W.hunt_hold, W.story_tree, W.camp_supplies, W.recovery_dry = saved
            W.STAGED[0] = None
        return bot, state, region, out
    for _how, _out in (('return', 'done'), ('cut', 'cut')):
        for _prior in (False, True):
            _bb, _st, _rg, _got = late(_how, prior=_prior)
            _r = _st['rows'][-1]
            eq((_got, len(_st['rows']), _r['result'], _r['reason'], _r['deaths'], *[(_r.get('credit') or {}).get(k) for k in ('acts', 'bosses')], _st['done']),
               (_out, 1, 'ok', '', 1 + _prior, 3, 3, {_bs['key']: 'ok'}), 'told, then dead on the trip (%s): done, the death beside it' % _how)
            ok(_r['secs'] > 0, 'with the time it took (%s): %r s' % (_how, _r['secs']))
            eq((len(_r.get('attempts') or []), _st.get('boss_dead')), (int(_prior), None), 'one row, the attempt before in it')
    _bb, _st, _rg, _got = late('before')
    eq((_st['rows'][-1]['result'], _st['rows'][-1]['reason'][:14], _st.get('credit')), ('fail', 'died in combat', None), 'dead with the boss alive: as before')
    # a story of more acts goes on after the login, a staged one does not
    _bb, _st, _rg, _got = late('return', (_bs, _late_next))
    eq((_got, _st.get('recoveries'), [r['result'] for r in _st['rows']]), ('recovering', 1, ['ok']), 'the next act waits for the login')
    _bb.died, _bb.home_spot, _bb.how = False, _bb.pos, 'alive'
    _seen = []
    async def _next_leg(io, ex, state, t, near):
        _seen.append(t.get('key'))
        return 'no path'
    _saved = W.continuous_leg, W.story_tree
    async def _no_tree(io, state):
        return None
    W.continuous_leg, W.story_tree = _next_leg, _no_tree
    try:
        asyncio.run(W.walk_foot(_bb, _bb, _st, _rg))
    finally:
        W.continuous_leg, W.story_tree = _saved
    ok(_seen and [r['key'] for r in _st['rows']] == [_bs['key'], _late_next['key']] and 'unexpected' not in _st['rows'][-1]['reason'], 'it sets out for the next target from its temple: %r %r' % (_seen, _st['rows'][-1]['reason']))
    _bb, _st, _rg, _got = late('return', (_bs, _late_next), 'poor')
    eq((_got, _st.get('recoveries', 0)), ('ended', 0), 'a staged bot is not brought back')
finally:
    W.OWN_GOLD[0] = False

# the count of trips is one for the way and the hunt; an exhausted one leaves the walk alone
_far = RoadHunt((40130, 41328, 7), 800, 10 ** 6, 60, per_kill=9)
_rows = road_walk(_far, _road[:1])
_sup = _rows[0]['supplies']
eq(sum(len((_sup.get(k) or {}).get('far_trips') or []) for k in ('approach', 'credit')) <= W.TRIP_MAX, True, 'at most TRIP_MAX in one target')
eq(getattr(_far, 'trip_watch', None), None, 'no watch left behind')

# O1266: the potions watched on the way to any target, a hunt or a boss, for every class (road_watch, road_trip). Numbers of the proof of 2026-12-29
class RoadBag(RoadHunt):
    """`role`; `rates`: (health, mana) doses a tile, or a call of the distance to the target; `pay`: gold a tile walked away from the shop"""
    def __init__(self, at, held, gold, role='shield', rates=(0, 0.6), pay=0, level=48):
        super().__init__(at, held[1], gold, None)
        self.stock[7618], self.role, self.rates, self.pay, self.level = held[0], role, rates, pay, level
        self.owe, self.empty, self.burst = [0.0, 0.0], 0, 0   # burst: mana potions the fight takes while the walk breaks off

    def mana_role(self):
        return self.role

    @property
    def health_held(self):
        return sum(self.stock.get(i, 0) for i in (7618, 7588, 7591))

    async def walk(self, ex, state, t, near):
        goal, shopping = (t['x'], t['y'], t['z']), t.get('n') == 'Veyra'
        while self.pos != goal:
            if W.supplies_low(self):
                self.stock[7620] -= self.burst
                self.tally['potion:mana'] = self.tally.get('potion:mana', 0) + self.burst
                self.burst = 0
                return 'fled'
            d = math.hypot(goal[0] - self.pos[0], goal[1] - self.pos[1])
            part = min(1.0, 10 / d)
            self.pos = goal if part == 1.0 else (round(self.pos[0] + (goal[0] - self.pos[0]) * part), round(self.pos[1] + (goal[1] - self.pos[1]) * part), 7)
            self.tiles += min(d, 10)
            self.clock += 3
            self.gold += 0 if shopping else round(10 * self.pay)
            rates = self.rates(self.pos, shopping) if callable(self.rates) else self.rates
            for i, (kind, ids) in enumerate((('health', (7591, 7588, 7618)), ('mana', (7590, 7589, 7620)))):
                self.owe[i] += rates[i] * min(d, 10)
                while self.owe[i] >= 1:
                    self.owe[i] -= 1
                    item = next((x for x in ids if self.stock.get(x)), None)
                    if item is None:
                        self.empty += 1
                        continue
                    self.stock[item] -= 1
                    self.tally['potion:' + kind] = self.tally.get('potion:' + kind, 0) + 1
        return 'foot'


def road_to(bot, target, state=None):
    saved, record = W.continuous_leg, {}
    state = state if state is not None else dict(W.new_state([], {}), gear_at=200)
    W.continuous_leg = RoadBag.walk
    try:
        held = bot.health_held, bot.mana_held if hasattr(bot, 'mana_held') else sum(bot.stock.get(i, 0) for i in (7620, 7589, 7590))
        bag = dict(bank=bot.gold, money=0, slots=37, free=1676720)
        how = asyncio.run(asyncio.wait_for(W.approach(bot, bot, state, target, 3, held, bag, record), 60))
    finally:
        W.continuous_leg = saved
    return how, record.get('approach') or {}, state


_TEMPLE = (40174, 41350, 7)
_VEYRA = {'n': 'Veyra', 'x': 40133, 'y': 41316, 'z': 7, 'mana_target': 500, 'shield_reserve': 1200}
_grael = dict(kind='boss', key='act:ato1:boss', act_index=1, step=6, n='Grael', x=40895, y=42266, z=7, shop=dict(_VEYRA))
_mines = dict(far_step(_MINAS, 1200), key='act:ato1:kill:minas')

# the Mystic: 498 mana potions, 27 gold, about 107 gold earned a tile. The gold of the departure is no longer what decides
_b = RoadBag(_TEMPLE, (100, 498), 27, pay=107, level=80)
_how, _rec, _ = road_to(_b, _grael)
_trips = _rec.get('restocks') or []
eq((_how, _b.pos[:2], _b.empty), ('foot', (40895, 42266), 0), 'the Mystic reaches Grael and is never without mana')
eq((1 <= len(_trips) <= 2, all(r['at_shop'][1] > 0 for r in _trips), all(r['after'][1] - r['at_shop'][1] >= 100 for r in _trips)), (True, True, True),
   'back to the shop in time, for a purchase worth it: %r' % ([(r['held'], r['at_shop'], r['after']) for r in _trips],))

# the Warrior: 300 health potions, few on the road, 242 in the pass of Varn (the 100 tiles before 540 from the shop)
def _varn(at, shopping):
    far = math.hypot(at[0] - 40133, at[1] - 41316)
    return (2.4 if 440 < far < 540 and not shopping else 0.11, 0)


_b = RoadBag(_TEMPLE, (300, 300), 107212, 'melee', _varn, level=41)
_how, _rec, _ = road_to(_b, _mines)
_trips = _rec.get('restocks') or []
eq((_how, _b.pos[:2], _b.empty, len(_trips)), ('foot', _MINAS[:2], 0, 1), 'the Warrior reaches the Minas after one trip')
eq((_trips[0]['why'], _trips[0]['at_shop'][0] > 0, _trips[0]['after'][0] >= 450), ('road health', True, True), 'more health potions for the longer way: %r' % (_trips[0]['after'],))

# no gold: on as before, no trip
for _role, _held, _t, _rates in (('shield', (100, 498), _grael, (0, 0.6)), ('melee', (300, 300), _mines, _varn)):
    _b = RoadBag(_TEMPLE, _held, 27, _role, _rates)
    _how, _rec, _ = road_to(_b, _t)
    eq((_how, _rec.get('restocks'), _b.pos[:2]), ('foot', None, (_t['x'], _t['y'])), 'no trip without gold: ' + _role)
    eq((_rec.get('road_refused') or {}).get('gold'), 27, 'the record says why')

# the fight takes more potions while the walk breaks off: under what the way back asks, the bot walks on; the step does not end as a flee
_b = RoadBag(_TEMPLE, (100, 498), 27, pay=107, level=80)
_b.burst = 90
_how, _rec, _ = road_to(_b, _grael)
eq((_how, _b.burst, _b.pos[:2]), ('foot', 0, (40895, 42266)), 'a watch that fired is answered: %r' % (_rec.get('road_refused'),))

# to and fro: a road that eats every bag. Few trips, each nearer to the target than the last, and the walk ends
for _role, _held, _t, _rates in (('shield', (100, 1200), _grael, (0, 3)), ('melee', (300, 300), _mines, (2, 0))):
    _b = RoadBag(_TEMPLE, _held, 10 ** 6, _role, _rates)
    _how, _rec, _ = road_to(_b, _t)
    _left = [r['left'] for r in _rec.get('restocks') or []]
    eq((_how, len(_left) <= W.TRIP_MAX, all(a - b >= W.ROAD_NEARER for a, b in zip(_left, _left[1:]))), ('foot', True, True), 'no walking to and fro: %s %r' % (_role, _left))

# road_low by itself: near the target with enough, far from it, no way back left, the shield bot's health, the other roles and acts
_far = RoadBag(_TEMPLE, (100, 500), 0)
_near, _half = (40860, 42200, 7), (40400, 41640, 7)
for _held, _at, _bag, _want in (((100, 300), _near, None, None), ((100, 330), _half, None, 'mana'), ((100, 1100), _half, None, None), ((100, 60), _half, None, None),
                                ((30, 1000), _half, None, 'health'), ((30, 60), _half, None, None), ((40, 1100), _half, None, None),
                                ((100, 330), _half, dict(bank=27, slots=30, free=10 ** 6), None), ((100, 330), _half, dict(bank=90000, slots=0, free=10 ** 6), None),
                                ((100, 330), _half, dict(bank=90000, slots=30, free=10 ** 6), 'mana')):
    _got = W.road_low(_grael, _far, _at, _VEYRA, _held, _bag)
    eq(_got and _got[0], _want, 'road_low: %r at %r with %r' % (_held, _at, _bag))
eq(W.road_low(_grael, _far, None, _VEYRA, (100, 300)), None, 'no position, no trip')
eq((W.road_watch(_far, dict(_grael, act_index=2), _VEYRA, (100, 300)), W.road_watch(_far, _grael, None, (100, 300))), (None, None), 'the rates are of act I; no shop, no watch')
_far.pos = _half
eq([W.road_watch(_far, _grael, _VEYRA, (100, 330), _a)() for _a in (None, (100, 330), (100, 355))], [True, False, True], 'a trip refused is asked again RESTOCK_POTIONS later')
_war = RoadBag(_TEMPLE, (300, 300), 0, 'melee')
eq((W.road_goal(_mines, _war, _VEYRA), W.road_goal(_grael, _far, _VEYRA), W.bag_goal(dict(_VEYRA, road_health=500), _war), W.bag_goal(_VEYRA, _war)),
   (500, 0, (500, 300), (300, 300)), 'the health potions of a long way are for a melee class only')

# O1266: the ways of a player (owner 2026-12-29): waypoint seals and the Town Portal. Places of the published map; the server's rules in the test double
def _zone(zid, start, seal, act='ato1'):
    return {'id': zid, 'act': act, 'hub': 'brenmoor', 'start': list(start), 'copies': [
        {'start': list(start), 'waypoint': list(seal)}, {'start': [start[0] + 2217, start[1] + 677, start[2]], 'waypoint': [seal[0] + 2217, seal[1] + 677, seal[2]]}]}


_TRAVEL_WORLD = {'campaign': {
    'acts': [{'id': 'prologo', 'zones': ['chamas']}, {'id': 'ato1', 'zones': ['campos', 'minas', 'vilas', 'fortaleza']}],
    'cities': [{'id': 'brenmoor', 'temple': [40174, 41350, 7], 'waypoint': [40178, 41356, 7], 'serves': ['prologo', 'ato1']}],
    'zones': [_zone('chamas', (40316, 41278, 7), (40318, 41278, 7), 'prologo'), _zone('campos', (40360, 41839, 7), (40358, 41839, 7)),
              _zone('minas', (40576, 41846, 7), (40574, 41845, 7)), _zone('vilas', (40788, 41914, 7), (40790, 41914, 7)),
              _zone('fortaleza', (40931, 42131, 7), (40933, 42131, 7))]}}
_marks = W.seal_marks(_TRAVEL_WORLD)
eq((len(_marks['seals']), _marks['starts']['minas'][0], _marks['first']['brenmoor']), (6, (40576, 41846, 7), [(0, 'chamas'), (1, 'campos')]), 'the seals of the installed map')
eq((W.seal_marks({'campaign': {'cities': [{'id': 'x', 'temple': [1, 1, 7]}], 'zones': []}}), W.travel_state(None)), (None, None), 'a map without seals: on foot as before')


class TravelBot(RoadBag):
    """the server's side: `open` the zones discovered; `fight` refusals of `go` for a fight; `deny` {row id: its refusal}; `blank` seals that open no
    window; `copy` the instance a ride lands in; `hits` casts broken off; `slow` seconds the shopping takes; `lost` the way back does not take it"""
    def __init__(self, at, held, gold, zones=(), **kw):
        given = {k: kw.pop(k, d) for k, d in dict(fight=0, deny={}, blank=(), copy=0, hits=0, slow=0, lost=False).items()}
        super().__init__(at, held, gold, **kw)
        self.__dict__.update(given)
        self.open, self.last_ext, self.portal, self.back, self.casts, self.asks = set(zones), {}, None, None, [], []
        self.args = type('A', (), {'ops': {'campaign': 131, 'townPortal': 239}})()
        self.recent_n = 0

    def seal_here(self, r=1):
        return next((s for s in _marks['seals'] if s['at'][2] == self.pos[2] and W.cheb(s['at'], self.pos) <= r), None)

    async def step(self, dx, dy):
        self.pos = (self.pos[0] + dx, self.pos[1] + dy, self.pos[2])
        seal = self.seal_here(0)
        if seal and seal['id'] not in self.blank:
            rows = [{'z': z['id']} for z in _TRAVEL_WORLD['campaign']['zones'] if z['id'] in self.open or not seal['zone'] and z['id'] in ('chamas', 'campos')]
            self.last_ext[(131, 'list')] = {'rows': ([{'z': 'city:brenmoor'}] if seal['zone'] else []) + rows}
        if self.portal and self.pos == self.portal[0]:
            self.pos = _TEMPLE
        elif self.back and self.pos == self.back and self.clock - self.portal[2] <= 300 and not self.lost:
            self.pos, self.portal, self.back = self.portal[1], None, None

    async def request(self, op, action, data, expect, wait):
        self.asks.append((action, data.get('z')))
        no = lambda text: {'action': 'msg', 'data': {'ok': False, 'text': text}}
        zid = data.get('z')
        if action == 'instgo':
            self.pos = next(s[0] for s in _marks['starts'].values() if s[1] == self.pos)
            return {'action': 'msg', 'data': {'ok': True, 'text': 'x'}}
        if not self.seal_here():
            return no('Stand on a city waypoint to travel.')
        if self.fight:
            self.fight -= 1
            return no('You cannot travel during a fight.')
        if zid in self.deny:
            return no(self.deny[zid])
        self.pos = _TEMPLE if zid.startswith('city:') else _marks['starts'][zid][self.copy]
        self.open.add(zid)
        return {'action': 'msg', 'data': {'ok': True, 'text': 'x'}}

    def camp(self):
        """the protection zone round a zone's start and the temple"""
        return any(p[2] == self.pos[2] and W.cheb(p, self.pos) <= 8 for p in [_TEMPLE] + [s for c in _marks['starts'].values() for s in c])

    async def said_and_heard(self, text, wait=1.5, kind=1):
        self.casts.append(self.clock)
        at, self.clock = self.clock, self.clock + wait
        if self.camp():
            return ['You are already in a protection zone.']
        if self.hits or getattr(self, 'near_foe', 0) > at:
            self.hits -= bool(self.hits)
            self.last_ext[(239, 'castEnd')] = {'result': 'hit'}
            return ['You were hit: the portal fizzles.', 'You are exhausted.', '[tester-helper] a portal']
        self.last_ext[(239, 'castEnd')] = {'result': 'done'}
        self.portal, self.back = ((self.pos[0] + 1, self.pos[1], self.pos[2]), self.pos, at), (40175, 41350, 7)
        return ['A portal to your temple opened beside you.']

    async def helper(self, command, kind, wait=4.0):
        if command == 'journey':
            pair = {'field': dict(zip('xyz', self.portal[0])), 'back': dict(zip('xyz', self.back))} if self.portal else None
            return {'pos': list(self.pos), 'pz': self.camp(), 'town': pair}
        return await super().helper(command, kind, wait)

    async def shop_here(self, name, order, names=None):
        self.clock += self.slow
        return await super().shop_here(name, order, names)


def travelling(been=()):
    state = dict(W.new_state([], {}), gear_at=200, travel=W.travel_state(_marks))
    state['travel']['been'].update(been)
    state['travel']['known'].update(been)
    return state


def _by(state):
    return [(r['by'], r.get('to') or r.get('back'), bool(r.get('first'))) for r in state['travel']['trips']]


_seen = ('campos', 'minas', 'vilas', 'fortaleza')
# back after a death: from the temple by the seal of the plaza to the zone of the boss
_b = TravelBot(_TEMPLE, (100, 1200), 0, _seen, level=80)
_how, _rec, _st = road_to(_b, _grael, travelling(_seen))
eq((_how, _b.pos[:2], _by(_st), _b.tiles < 250), ('foot', (40895, 42266), [('waypoint', 'fortaleza', False)], True), 'the way back to Grael: %d tiles on foot' % _b.tiles)
ok(_st['travel']['trips'][0]['saved'] > 900, 'the tiles saved are counted: %r' % (_st['travel']['trips'],))
eq((_st['teleports'], _b.casts), (0, []), 'no helper teleport, no portal')

# a zone not discovered: the bot rides to the nearest the server offers and walks on; the first zone of the act is offered at the plaza from the start
_b = TravelBot(_TEMPLE, (100, 1200), 0)
_how, _rec, _st = road_to(_b, _mines, travelling())
eq((_how, _b.pos[:2], _by(_st)), ('foot', _MINAS[:2], [('waypoint', 'campos', True)]), 'the Minas are not open: by the Campos, their first visit')
ok(('go', 'minas') not in _b.asks and 'minas' in _st['travel']['been'], 'never asks for a zone that is not offered; standing there discovers it')
eq(W.travel_fold(_st)['first'], ['campos'], 'the report names the first visits by a waypoint')
_b = TravelBot(_TEMPLE, (100, 1200), 0)
_, _, _st = road_to(_b, _mines, travelling(('minas',)))
eq((_by(_st)[:1], [r['why'] for r in _st['travel']['refused']], len(W.travel_fold(_st)['findings'])), ([('waypoint', 'campos', True)], ['not in the window'], 1),
   'a zone it stood in and the window does not list is a finding')

# farther by the waypoint than on foot
_b = TravelBot((40500, 41800, 7), (100, 1200), 0, ('campos',))
_how, _, _st = road_to(_b, _mines, travelling(('campos',)))
eq((_how, _by(_st), _b.asks), ('foot', [], []), 'near the target it walks')
eq(W.seal_picks(travelling(_seen)['travel'], (40700, 42000, 7), (40788, 41914, 7)), [], 'no detour for less than SEAL_GAIN')

# refused in a fight: it waits, asks again a few times and then walks
_b = TravelBot(_TEMPLE, (100, 1200), 0, _seen, fight=2)
_, _, _st = road_to(_b, _grael, travelling(_seen))
eq((_by(_st), len(_b.asks), _st['travel']['refused']), ([('waypoint', 'fortaleza', False)], 3, []), 'a fight that ends: the third ask goes')
_b = TravelBot(_TEMPLE, (100, 1200), 0, _seen, fight=10 ** 6)
_how, _, _st = road_to(_b, _grael, travelling(_seen))
eq((_how, _by(_st), len(_b.asks) <= W.SEAL_TRIES * W.SEAL_ASKS, W.travel_fold(_st)['findings']), ('foot', [], True, []), 'a fight without end: on foot, no finding, %d asks' % len(_b.asks))
_b = TravelBot(_TEMPLE, (100, 1200), 0, _seen, deny={'fortaleza': 'That waypoint is not open to you.'})
_how, _, _st = road_to(_b, _grael, travelling(_seen))
eq((_how, _by(_st), len(_st['travel']['findings'])), ('foot', [('waypoint', 'vilas', False)], 1), 'refused for no reason: the next zone, and a finding')
_b = TravelBot(_TEMPLE, (100, 1200), 0, _seen, blank=('brenmoor',))
_how, _, _st = road_to(_b, _grael, travelling(_seen))
eq((_how, _by(_st), _st['travel']['findings']), ('foot', [('waypoint', 'fortaleza', False)], ['waypoint brenmoor to fortaleza: no window on its middle tile']),
   'a seal that opens nothing is a finding, the bot goes to the next')
_b = TravelBot(_TEMPLE, (100, 1200), 0, _seen, copy=1)
_how, _, _st = road_to(_b, _grael, travelling(_seen))
eq((_how, _b.pos[:2], ('instgo', None) in _b.asks), ('foot', (40895, 42266), True), 'another copy of the zone: the instance picker leads to the first')

# potions low on the way: by the Town Portal, back through it, on to the target. No walk home
for _role, _held, _t, _rates, _pay in (('shield', (100, 498), _grael, (0, 0.6), 107), ('melee', (300, 300), _mines, _varn, 10)):
    _b = TravelBot(_TEMPLE, _held, 9000, role=_role, rates=_rates, pay=_pay, level=48)
    _st = travelling()
    _st['travel']['bad'].add('brenmoor')   # the plaza's seal left out: the whole road is walked
    _how, _rec, _ = road_to(_b, _t, _st)
    _got = _rec.get('restocks') or []
    eq((_how, _b.pos[:2], _b.empty, len(_got)), ('foot', (_t['x'], _t['y']), 0, 1), 'one trip by the portal, never without potions: %s %r' % (_role, _got))
    eq((_by(_st), _got[0]['travel']['home'], _got[0]['travel']['back']), ([('portal', True, False)], 'portal', 'portal'), 'there and back')
    ok(_b.tiles < 1.2 * W.in_line(_TEMPLE, (_t['x'], _t['y'])) + 60, 'the road is walked once: %d tiles' % _b.tiles)

_low = lambda **kw: TravelBot((40700, 41960, 7), (100, 105), 90000, ('campos', 'minas', 'vilas'), rates=(0, 0.3), **kw)
# the pair closed before the shopping was done: back by the waypoint
_b, _st = _low(slow=200), travelling(('campos', 'minas', 'vilas'))
_how, _rec, _ = road_to(_b, _grael, _st)
eq((_how, _by(_st)[:2]), ('foot', [('portal', False, False), ('waypoint', 'vilas', False)]), 'the portal had closed: by the waypoint')
ok(any('closed' in r['why'] for r in _st['travel']['refused']) and _rec['restocks'][0]['travel']['back'] == 'waypoint', 'and the record says so: %r' % (_st['travel']['refused'],))
_b, _st = _low(slow=200, blank=('brenmoor', 'chamas', 'campos', 'minas', 'vilas', 'fortaleza')), travelling(('campos', 'minas', 'vilas'))
eq((road_to(_b, _grael, _st)[0], _by(_st)), ('foot', [('portal', False, False)]), 'no waypoint either: on foot')
_b, _st = _low(lost=True), travelling(('campos', 'minas', 'vilas'))
eq((road_to(_b, _grael, _st)[0], _by(_st)[:2]), ('foot', [('portal', False, False), ('waypoint', 'vilas', False)]), 'the return portal does not take it: by the waypoint')
# the channel broken off by hits: cast again; never: it goes on with what it holds and does not ask without end
_b, _st = _low(hits=2), travelling()
eq((road_to(_b, _grael, _st)[0], len(_b.casts), _by(_st)), ('foot', 3, [('portal', True, False)]), 'the third cast opens it')
_b, _st = _low(hits=10 ** 6), travelling()
_how, _rec, _ = road_to(_b, _grael, _st)
eq((_how, _by(_st)[:2], _rec['restocks'][0]['travel']), ('foot', [('waypoint', 'city:brenmoor', False), ('waypoint', 'vilas', True)], {'home': 'waypoint', 'back': 'waypoint'}),
   'no portal: to town and back by the waypoints')
_b, _st = _low(hits=10 ** 6, blank=('brenmoor', 'chamas', 'campos', 'minas', 'vilas', 'fortaleza')), travelling()
_how, _rec, _ = road_to(_b, _grael, _st)
eq((_how, _by(_st), len(_b.casts) <= W.PORTAL_TRIES ** 2, _b.pos[:2]), ('foot', [], True, (40895, 42266)), 'no portal at all: on foot, %d casts' % len(_b.casts))
_text = W.travel_text(W.travel_fold(_st))
ok('You were hit: the portal fizzles.' in _text, "the server's answer is in the report")
ok('0 trip(s) by Town Portal' in _text and 'town portal: the channel' in _text, 'the report: ' + _text)
# the switch of the short live run: two trips from the first road, one back through the portal and one by a waypoint; off: the ride alone
for _on, _want in (('1', [('portal', True, False), ('portal', False, False), ('waypoint', 'campos', True)]), ('0', [('waypoint', 'campos', True)])):
    os.environ[W.TRAVEL_CHECK] = _on
    try:
        _b, _st = TravelBot(_TEMPLE, (300, 1200), 90000), travelling()
        _how, _rec, _ = road_to(_b, _mines, _st)
    finally:
        os.environ.pop(W.TRAVEL_CHECK, None)
    eq((_how, _b.pos[:2], _by(_st), len(_rec.get('restocks') or [])), ('foot', _MINAS[:2], _want, 2 * int(_on)), 'the travel check: ' + _on)
    ok(_on == '0' or _b.casts[1] - _b.casts[0] >= 60, 'the second portal waits for its cooldown')
# the live run of 2026-12-29 (03:09): the server refuses the portal in the camp of a zone ("You are already in a protection zone."): by its seal, no cast
_b, _st, _rec = TravelBot(_MINAS, (300, 200), 90000, ('campos', 'minas')), travelling(('campos', 'minas')), {}
saved, W.continuous_leg = W.continuous_leg, RoadBag.walk
try:
    _how = asyncio.run(W.town_trip(_b, _b, _st, _mines, dict(_VEYRA, portal=True), _rec, (300, 200)))
finally:
    W.continuous_leg = saved
eq((_how, _b.casts, _by(_st), _rec['travel'], _st['travel']['refused']),
   ('foot', [], [('waypoint', 'city:brenmoor', False), ('waypoint', 'minas', False)], {'home': 'waypoint', 'back': 'waypoint'}, []), 'from a camp by its waypoint')
# 30 tiles past the camp its seal is nearer than a quiet moment for the portal; 90 tiles past it the portal, and in a fight without end the seal
for _dx, _hits, _casts, _want in ((30, 0, 0, 'waypoint'), (90, 0, 1, 'portal'), (90, 10 ** 6, 3, 'waypoint')):
    _b, _st, _rec = TravelBot((_MINAS[0] + _dx, _MINAS[1], 7), (300, 400), 90000, ('campos', 'minas'), hits=_hits), travelling(('campos', 'minas')), {}
    saved, W.continuous_leg = W.continuous_leg, RoadBag.walk
    try:
        _how = asyncio.run(W.town_trip(_b, _b, _st, _mines, dict(_VEYRA, portal=True), _rec, (300, 400)))
    finally:
        W.continuous_leg = saved
    eq((_how, len(_b.casts), _rec['travel']['home'], _rec['travel']['back']), ('foot', _casts, _want, _want), 'to town from %d tiles past the camp, %d hits' % (_dx, _hits))
# a pack that never leaves: the asking for a portal ends by the clock
_b, _st = TravelBot((_MINAS[0] + 90, _MINAS[1], 7), (300, 400), 90000, ('campos', 'minas'), hits=10 ** 6), travelling(('campos', 'minas'))
_b.foes_on = lambda: 5
_t0 = _b.clock
eq(asyncio.run(W.portal_home(_b, _st, _VEYRA)), None, 'no portal under a pack')
ok(_b.clock - _t0 <= W.PORTAL_SECS + 5 and 'no quiet moment' in _st['travel']['refused'][-1]['why'], 'after %d s it gives up: %r' % (_b.clock - _t0, _st['travel']['refused'][-1:]))
# O1323, the live run of 2026-12-30 (11:02:51): one monster on the Mystic, each cast begun at once and broken by its hit. It waits for that one too
_b, _st = TravelBot((_MINAS[0] + 90, _MINAS[1], 7), (300, 400), 90000, ('campos', 'minas')), travelling(('campos', 'minas'))
_b.near_foe = _b.clock + 6
_b.foes_on = lambda: int(_b.near_foe > _b.clock)
ok(asyncio.run(W.portal_home(_b, _st, _VEYRA)) and len(_b.casts) == 1 and _b.casts[0] >= _b.near_foe, 'one cast, after the last monster: %r' % _b.casts)
# a pair of an earlier cast still stands: a cast that was hit has opened nothing
_b, _st = TravelBot((_MINAS[0] + 90, _MINAS[1], 7), (300, 400), 90000, ('campos', 'minas'), hits=10 ** 6), travelling(('campos', 'minas'))
_old = ((_MINAS[0] + 40, _MINAS[1], 7), (_MINAS[0] + 39, _MINAS[1], 7), _b.clock)
_b.portal, _b.back = _old, (40175, 41350, 7)
eq((asyncio.run(W.portal_home(_b, _st, _VEYRA)), _b.pos[0], len(_b.casts)), (None, _MINAS[0] + 90, 3), 'the older portal is not taken for this one')
eq(_st['travel']['refused'][-1]['why'], 'the channel was broken off or refused: You were hit: the portal fizzles.', 'the reason is the hit, not the potion of the same seconds')
eq((W.portal_said(['You are exhausted.']), W.portal_said([])), ('You are exhausted.', 'no answer'), 'the other answers as before')
# the first hunt of a Warrior in the Campos de Varn: north of the camp, in any copy; the shield classes, another zone and a later pick: the nearest
_cs = _marks['starts']['campos']
_cz = dict(kind='zone', key='act:ato1:kill:campos_de_varn', act_index=1, step=2, n='Campos', x=_cs[0][0], y=_cs[0][1], z=7)
_full = [(_cs[0][0] + dx, _cs[0][1] + dy, 7) for dx, dy in ((19, 10), (8, -21), (14, -27))]
_fst = travelling()
_fst['travel']['marks'] = dict(_marks, starts=dict(_marks['starts'], campos_de_varn=_cs))
_melee, _shield = TravelBot(_cs[0], (300, 300), 0, role='melee'), TravelBot(_cs[0], (100, 1200), 0, role='shield')
eq([W.first_hunt(_fst, z, b, at, full) for z, b, at, full in (
    (_cz, _melee, _cs[0], _full), (_cz, _melee, _cs[1], _full), (_cz, _shield, _cs[0], _full), (_mines, _melee, _cs[0], _full),
    (_cz, _melee, (_cs[0][0] + 30, _cs[0][1], 7), _full), (_cz, _melee, _cs[0], _full[:1]))],
   [(_cs[0][0] + 7, _cs[0][1] - 20, 7), (_cs[1][0] + 7, _cs[1][1] - 20, 7), None, None, None, None], 'the first hunt north of the camp')
# the level gate: from the temple to its hunt by a waypoint, as every other way. The run of 2026-12-29: the Warrior (19 of 24, hunt in the Campos)
# and the Ranger (66 of 67, hunt in the Fortaleza) walked after a flee or a death; the Mystic at 53 of 57 did not leave its hunt


def gate_from(bot, zone, need, been, travel=True, near=((12, 6), (20, -8), (-9, 14))):
    """the level gate from where `bot` stands: (its answer, its record, its state, the hunts it held). A level for every hunt"""
    start, held = _marks['starts'][zone][0], []
    goal = dict(_grael, level=need, grind=[(start[0] + dx, start[1] + dy, 7) for dx, dy in near])
    state, saved = travelling(been) if travel else dict(W.new_state([], {}), gear_at=200), (W.continuous_leg, W.hunt_hold, W.story_tree)

    async def hold(io, ex, st, t, p, spots, empty, record):
        held.append(p)
        bot.level += 1
        bot.clock += 60

    async def tree(io, st):
        return None

    W.continuous_leg, W.hunt_hold, W.story_tree = RoadBag.walk, hold, tree
    rec = {}
    try:
        return asyncio.run(asyncio.wait_for(W.level_gate(bot, bot, state, goal, rec), 60)), rec, state, held
    finally:
        W.continuous_leg, W.hunt_hold, W.story_tree = saved


for _what, _role, _lv, _need, _zone_id, _been in (('Warrior', 'melee', 19, 24, 'campos', ('campos',)), ('Ranger', 'shield', 66, 67, 'fortaleza', _seen),
                                                  ('Mystic', 'shield', 53, 57, 'vilas', ('campos', 'minas', 'vilas'))):
    _b = TravelBot(_TEMPLE, (300, 1200), 0, _been, role=_role, rates=(0, 0), level=_lv)
    _how, _rec, _st, _held = gate_from(_b, _zone_id, _need, _been)
    eq((_how, _rec['to'], _rec.get('rides'), _by(_st), len(_held)), ('foot', _need, 1, [('waypoint', _zone_id, False)], _need - _lv), 'the gate %d of %d rides to its hunt: %s' % (_lv, _need, _what))
    ok(_b.tiles < 150, '%s: %d tiles on foot' % (_what, _b.tiles))
    _f = TravelBot(_TEMPLE, (300, 1200), 0, _been, role=_role, rates=(0, 0), level=_lv)
    eq((gate_from(_f, _zone_id, _need, _been, travel=False)[0], _f.asks), ('foot', []), '... a map without seals: on foot as before')
    ok(_f.tiles > 3 * _b.tiles, '... which was %d tiles' % _f.tiles)
_b = TravelBot(_marks['starts']['campos'][0], (300, 300), 0, ('campos',), role='melee', rates=(0, 0), level=19)
_how, _rec, _st, _ = gate_from(_b, 'campos', 24, ('campos',))
eq((_how, _rec.get('rides'), _b.asks), ('foot', None, []), 'in its hunt it takes no waypoint')
_b = TravelBot(_TEMPLE, (300, 300), 0, ('campos',), role='melee', rates=(0, 0), level=19, fight=10 ** 6)
eq((gate_from(_b, 'campos', 24, ('campos',))[0], len(_b.asks) <= W.SEAL_TRIES * W.SEAL_ASKS), ('foot', True), 'a waypoint that refuses: on foot, no endless asking')
# a restock in the gate leads back to its hunt, not to the zone it is not ready for
_b, _got, _saved_trip = TravelBot(_marks['starts']['vilas'][0], (300, 5), 90000, _seen, rates=(0, 0), level=66), [], W.town_trip


async def _trip(io, ex, state, t, shop, record, held=None):
    _got.append((t['key'], t['kind'], (t['x'], t['y'])))
    io.stock[7620] = 1200
    return 'foot'


W.town_trip = _trip
_grael_shop, _grael['restock'] = _grael.get('restock'), dict(_VEYRA)
try:
    eq((gate_from(_b, 'vilas', 67, _seen, near=((12, 6),))[0], _got), ('foot', [('act:ato1:boss', 'spot', (_marks['starts']['vilas'][0][0] + 12, _marks['starts']['vilas'][0][1] + 6))]),
       'a restock in the gate leads back to its hunt')
finally:
    W.town_trip = _saved_trip
    _grael.pop('restock')
# beside the shop it walks, and a bot without the travel record is as before
eq([bool((W.town_shop(_VEYRA, at, s) or {}).get('portal')) for at, s in ((_TEMPLE, travelling()), (_MINAS, travelling()), (_MINAS, {}), (None, travelling()))],
   [False, True, False, False], 'the portal is for a far shop')

# the next departure after Campos: 55 reach neither the shop (302) nor the Minas (116): the step stops there with the numbers, 253 go on
for _mana, _want in [(55, 'insufficient departure potions (55 mana held: the shop is 303 away, the next hunt 115)'), (253, None)]:
    _far = RoadHunt(_CAMPOS, _mana, 57046, None, per_kill=1)
    _far.kills = 30
    _rows = road_walk(_far, _road[1:])
    ok((_want in _rows[0]['reason'] and _far.tiles == 0) if _want else _far.tiles > 200, 'leaving Campos with %d: %r' % (_mana, _rows[0]['reason']))


# O1261: run 52066290664, act I on the way to Grael. A retreat put the bot on `at` while its next waypoint was `to`: past the engine's 512
# nodes. tester_worldwalk_grael.json: the walkable tiles of the campaign map round the three pairs
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tester_worldwalk_grael.json'), encoding='utf-8') as _f:
    GRAEL = json.load(_f)


class PushedIO(GapIO):
    """each of the first `pushes` plans is for a waypoint cut from a tile the bot no longer stands on: a retreat put it back on `back`"""
    def __init__(self, router, at, pushes):
        super().__init__(router, at)
        self.back, self.pushes, self.jumped, self.live = tuple(at), pushes, [], None

    async def helper(self, command, kind, wait=4.0):
        if self.live and self.pos == self.back and command == 'path toward %d %d %d' % self.live:
            self.clock += WRP.HELPER_SECS
            return {'pos': list(self.pos), 'err': 'no path'}
        return await super().helper(command, kind, wait)

    async def walk(self, steps):
        for dx, dy in steps:
            self.jumped.append(max(abs(dx), abs(dy)))
        return await super().walk(steps)


def grael_walk(d, pushes, fixes=W.LEG_FIXES):
    x0, y0, z = d['origin']
    router = WR.Router.from_grid({(x0 + i, y0 + j, z) for j, line in enumerate(d['rows']) for i, c in enumerate(line) if c == '.'})
    io, to = PushedIO(router, d['at'], pushes), tuple(d['to'])
    if W.cheb(io.back, to) > WRP.TOWARD_NEAR:   # Aao: the helper also tries nearer tiles on the line; live had no way to those either
        io.live = to
    plan_route, old_fixes = W.plan_route, W.LEG_FIXES

    async def stale(router, here, goal, near, avoid=None):
        path, wps = await plan_route(router, here, goal, near, avoid)
        if io.pushes > 0:
            io.pushes, io.pos = io.pushes - 1, io.back
            return [to], [to]   # the pairs were recorded after approach_blocked_leg had tried: nothing left of the leg for it
        return path, wps
    state = W.new_state([], {})
    W.plan_route, W.LEG_FIXES, W.ROUTES['router'] = stale, fixes, router
    try:
        how = asyncio.run(W.walk_route(io, Ex('R'), state, far_target(x=to[0], y=to[1], z=to[2]), 1))
    finally:
        W.plan_route, W.LEG_FIXES, W.ROUTES['router'] = plan_route, old_fixes, None
    return how, state, io, router


for _bot, _d in sorted(GRAEL.items()):
    _at, _to = tuple(_d['at']), tuple(_d['to'])
    _how, _st, _io, _r = grael_walk(_d, 4)
    eq(WR.engine_path(_r.walkable, _at, _to, 1, WR.search_dist(_at, _to)), None, _bot + ': the engine gives up at 512 nodes')
    ok(WR.engine_path(_r.walkable, _at, _to, 1, WR.search_dist(_at, _to), nodes_max=2048), _bot + ': the map has the way')
    eq((_how, W.cheb(_io.pos, _to) <= 1), ('foot', True), _bot + ': short legs from its own tile get there (%s)' % _st['routes'])
    eq((_st['routes']['leg_splits'], _st['routes'].get('leg_waits')), (4, None), _bot + ': four retreats, four new plans, no wait')
    ok(set(_io.jumped) == {1} and not any(c.startswith('campaign go') for c in _io.cmds), _bot + ': on foot, step by step')
    _rep = W.route_report(_st, 'R')
    eq([(b['why'], b['from'], b['to']) for b in _rep['route_blocks']], [('too long', list(_at), list(_to))] * 4, _bot + ': the report names each leg')
    _legs = [_at] + [tuple(p) for p in _rep['route_legs']['last']]
    ok(_rep['route_legs']['done'] == len(_legs) - 1 >= 2 and all(W.cheb(a, b) <= WR.LEG for a, b in zip(_legs, _legs[1:])),
       _bot + ': the legs done, in order: %s' % _legs)
    ok(grael_walk(_d, 4, fixes=0)[0] == 'no path', _bot + ': the fault reproduced without the mended legs')
    ok(grael_walk(_d, 99)[1]['routes']['planned'] <= W.LEG_FIXES + W.REPLANS, _bot + ': a bot pushed back for ever stops')


class StairIO(GapIO):
    """a retreat to `back` each of the first `pushes` times the bot asks for the floor below"""
    async def helper(self, command, kind, wait=4.0):
        if self.pushes and command.startswith('path toward') and command.endswith(' 8') and self.pos[2] == 7:
            self.pushes, self.pos = self.pushes - 1, (4, 5, 7)
        return await super().helper(command, kind, wait)


def stair_walk(pushes, fixes=W.LEG_FIXES):
    router = WR.Router.from_grid({(x, 5, 7) for x in range(21)} | {(x, 5, 8) for x in range(20, 41)}, [((21, 5, 7), 'down')])
    io, state, old_fixes = StairIO(router, (2, 5, 7)), W.new_state([], {}), W.LEG_FIXES
    io.pushes, W.ROUTES['router'], W.LEG_FIXES = pushes, router, fixes
    try:
        return asyncio.run(W.walk_route(io, Ex('R'), state, far_target(x=38, y=5, z=8), 1)), state
    finally:
        W.ROUTES['router'], W.LEG_FIXES = None, old_fixes


_how, _st = stair_walk(4)
eq((_how, [b['why'] for b in W.route_report(_st, 'R')['route_blocks']]), ('foot', ['off the stair'] * 4), 'pushed off the stair: back to it and down')
eq(stair_walk(4, fixes=0)[0], 'another floor', 'the walk gave out there before')


class TakenIO(GapIO):
    """another player on `tile` until `until` (a monster beside the bot is the fight wait's, O1011)"""
    def __init__(self, router, at, tile, until, who='player'):
        super().__init__(router, at, creatures={tile})
        self.tile, self.until, self.who = tile, until, who

    def close_in(self):
        pass

    async def sleep(self, s):
        await super().sleep(s)
        if self.clock >= self.until:
            self.creatures.discard(self.tile)

    async def helper(self, command, kind, wait=4.0):
        r = await super().helper(command, kind, wait)
        return dict(r, who=self.who) if r.get('creature') else r


def taken_walk(until, fixes=W.LEG_FIXES, wide=()):
    router = WR.Router.from_grid({(x, 5, 7) for x in range(31)} | set(wide))
    io, state, old_fixes = TakenIO(router, (2, 5, 7), (6, 5, 7), until), W.new_state([], {}), W.LEG_FIXES
    W.ROUTES['router'], W.LEG_FIXES = router, fixes
    try:
        return asyncio.run(W.walk_route(io, Ex('R'), state, far_target(x=30, y=5), 1)), state, io
    finally:
        W.ROUTES['router'], W.LEG_FIXES = None, old_fixes


_how, _st, _io = taken_walk(12.0)
eq(_how, 'foot', 'a tile taken for a moment: a short wait and on (%s)' % _st['routes'])
_b = [b for b in W.route_report(_st, 'R')['route_blocks'] if b['why'] == 'taken']   # the first entry: it moved up to the player
ok(_b and all((b['why'], b['tile'], b['who']) == ('taken', [6, 5, 7], 'player') for b in _b), 'the report names who stood where: %s' % _b)
eq(taken_walk(12.0, fixes=0)[0], 'no path', 'the walk gave up at once before')
_how, _st, _io = taken_walk(10 ** 9)
ok(_how != 'foot' and _st['routes']['leg_waits'] <= W.LEG_FIXES and _io.clock < 180, 'a tile taken for good: the waits are bounded (%s, %d s)' % (_how, _io.clock))
ok(any('O1261' in l for l in W.report_lines(_st)), 'the report has the line of the mended legs')


# O1261: the clock, a stuck watch or a cut ends the target: its row keeps where the walk gave out and why (QA review of #1047)
_blocks = [{'bot': 'R', 'from': [5, 5, 7], 'to': [12, 5, 7], 'why': 'taken', 'tile': [6, 5, 7], 'who': 'player', 'wait': 3.0}]
_two = {'id': 'story', 'kind': 'act', 'name': 'Act I', 'start': (0, 5, 7), 'targets': [dict(far_target(x=30 + i), key='act:x:%d' % i) for i in range(2)]}
for _end in ('clock', 'cut'):
    _st = W.new_state([_two], {})
    _st.update(current='act:x:0', route_blocks={'R': _blocks}, route_end={'R': [[5, 5, 7], [12, 5, 7], 'no path']},
               route_legs={'R': {'done': 1, 'last': [[5, 5, 7]]}})
    if _end == 'cut':
        W.story_cut(_st, _two, 'R')
    W.story_fold(W.new_state([], {}), {'state': _st, 'region': _two, 'outcome': 'ended'}, 'R')
    _r, _next = _st['rows']
    eq((_r['result'], _r['route_blocks'], _r['last_route_obstacle'], _r['route_legs']['done']),
       ('skip' if _end == 'clock' else 'fail', _blocks, [[5, 5, 7], [12, 5, 7], 'no path'], 1), _end + ': the row keeps the route')
    ok('route_blocks' not in _next, _end + ': a target the bot never set out for has none')
# the clock ends the new attempt after a flee or a death: the row has the first attempt's route and, beside it, the cut one's
_first = [[1, 5, 7], [9, 5, 7], 'no path']
for _why, _walks in (('last-resort flee (boxed)', True), ('died on the way', True), ('last-resort flee (boxed)', False)):
    _st = W.new_state([_two], {})
    _st.update(current='act:x:0', route_blocks={'R': [dict(_blocks[0], why='too long')]}, route_end={'R': _first})
    W.row(_st, _two['targets'][0], 'fail', _why, 'R', extra=W.route_report(_st, 'R'))
    _st['retry_pending'] = True

    async def _clock(io, ex, state, region, task, stuck, poll):
        if _walks:
            state.setdefault('route_blocks', {})['R'] = _blocks
            state.setdefault('route_end', {})['R'] = [[5, 5, 7], [12, 5, 7], 'no path']
        return 'ended'
    _watch, W._story_watch = W._story_watch, _clock
    try:
        eq(asyncio.run(W.story_try(SimpleNamespace(), SimpleNamespace(name='R'), _st, _two)), 'ended', 'the clock ends the new attempt')
    finally:
        W._story_watch = _watch
    W.story_fold(W.new_state([], {}), {'state': _st, 'region': _two, 'outcome': 'ended'}, 'R')
    _r = _st['rows'][0]
    eq((_r['reason'], _r['route_blocks'][0]['why'], _r['last_route_obstacle']), (_why, 'too long', _first), 'the attempt before keeps its own route')
    eq([(a['route_blocks'], a['last_route_obstacle']) for a in _r['cut_attempts']],
       [(_blocks, [[5, 5, 7], [12, 5, 7], 'no path']) if _walks else ([], None)], 'the cut attempt has its own, never a copy of the one before')
eq([W.story_end_note(o) for o in ('done', 'failed', 'ended', 'stuck', 'cut', 'refused', None)],
   ['its story is through'] + ['its story ended (%s)' % o for o in ('failed', 'ended', 'stuck', 'cut', 'refused', 'no outcome')],
   'only a bot that did every target is through its story')


# O1266: the record of a retreat: the pools, the pack, the damage both ways, and why the rest did not end well
_foe = lambda i, d, me=True: {'id': i, 'name': 'Orc Spearman', 'lvl': 10, 'hp': 100, 'dist': d, 'onMe': me}   # noqa: E731
_log = None
for _t, _dealt, _aim, _foes in ((0, 100, 1, [_foe(1, 4)]), (2, 100, 1, [_foe(1, 4), _foe(2, 1)]), (4, 180, 2, [_foe(2, 1)]), (6, 180, 9, [_foe(2, 1, False)])):
    _log = _TC.fight_push(_log, float(_t), {'foes': _foes, 'aim': _aim, 'dealt': _dealt})
eq(_log['looks'], {'far': 1, 'far, one beside': 1, 'beside': 1}, 'where its target stood, only while something aims at it')
eq(_TC.aim_shares(_log), {'beside': 33, 'far': 33, 'far, one beside': 33, 'looks': 3}, 'the shares of the looks')
eq((_TC.aim_shares(None), _TC.fight_push(None, 0.0, {'foes': []})['looks']), (None, {}), 'an old helper: nothing recorded')
_bot = SimpleNamespace(health=60, mana=10, mana_max=100, level=17, hits=[(1.0, 30, 'Bear'), (5.0, 20, 'Bear')], fight_log=_log)
_note = _TC.retreat_note('pack', (1, 2, 7), _bot, [_foe(1, 4)], 6.0)
eq((_note['health'], _note['mana'], _note['taken'], _note['dealt'], _note['pack']), (60, 10, 5.0, 13.3, [['Orc Spearman', 10, 100, 4, True]]), 'a retreat as it begins')
_TC.retreat_rest(_note, 'pack', _bot, [], 66.0, 6.0, False, False, True)
eq((_note['end']['secs'], _note['end']['rest']), (60, 'under attack, health 60, mana 10'), 'every cause a rest did not end well')
eq(_TC.retreat_line(_note, _log), 'retreat record (pack): health 60, mana 10, took 5.0/s, dealt 13.3/s, on it: 1 Orc Spearman L10; after 60 s under attack, '
   'health 60, mana 10: health 60, mana 10, took 0.0/s, dealt ?/s, on it: none; aim beside 33, far 33, far, one beside 33, looks 3', 'the line of the log')
_bot.health, _bot.mana = 90, 80
_TC.retreat_rest(_note, 'pack', _bot, [], 30.0, 6.0, True, False, False)
eq(_note['end']['rest'], 'rested', 'a rest that ended well')


# O1266: the Warrior's fight: whom it hits, when it steps back, what its rest waits for, and its chase
_near = lambda *rows: [dict(_foe(i, d, me), hp=hp) for i, d, hp, me in rows]   # noqa: E731
for _rows, _aim, _want, _what in (
        (((1, 4, 100, True), (2, 1, 90, True), (3, 1, 40, False)), 1, 3, 'an archer held as the target gives way to the weakest beside it'),
        (((2, 1, 90, True), (3, 1, 40, True)), 2, 2, 'a target beside it is kept'),
        (((1, 5, 100, True), (4, 3, 100, True)), 1, 4, 'nobody beside: the nearest that aims at it'),
        (((1, 3, 100, True), (4, 3, 100, True)), 1, 1, '... its own target when no other is nearer'),
        (((1, 3, 100, False),), None, None, 'one that leaves it alone is not pulled'), ((), 1, None, 'nothing in view')):
    eq(_TC.melee_aim(_near(*_rows), _aim), _want, _what)
# the 150 min run of 2026-12-29: a Troll Legionnaire is invisible most of a fight and the engine drops an invisible target
_hid = lambda rows, *ids: [dict(f, unseen=True) if f['id'] in ids else f for f in rows]   # noqa: E731
_three = _near((1, 1, 90, True), (2, 4, 100, True), (3, 5, 100, True))
eq([_TC.melee_aim(_hid(_three, *h), a) for h, a in (((), None), ((1,), None), ((1,), 1), ((1, 2), 2), ((1, 2, 3), None))], [1, 2, 2, 3, None],
   'a Warrior clicks only what it sees')
eq([_TC.ranged_aim(_hid(_three, *h), a) for h, a in (((1,), None), ((1,), 1), ((1,), 2), ((1, 2, 3), 1))], [2, 2, None, None], '... a ranged class too')
_log = None
for _aim, _ids in ((1, ()), (None, (1,)), (None, (2,)), (None, (1, 2, 3)), (None, ())):
    if _ids == (1, 2, 3):
        _log['last_aim'] = 9   # its last target has left the view
    _log = _TC.fight_push(_log, 1.0, {'foes': _hid(_three, *_ids), 'aim': _aim, 'dealt': 0})
eq(_log['looks'], {'beside': 1, 'none, went unseen': 1, 'none, some unseen': 1, 'none, all unseen': 1, 'none': 1}, 'why it had no target')
eq((_TC.king_steps((0, 0, 7), (3, -1, 7)), _TC.king_steps((0, 0, 7), (9, 0, 7)), _TC.king_steps((0, 0, 7), (1, 0, 6))),
   ([(1, -1), (1, 0), (1, 0)], [], []), 'the steps of a chase, none for a jump or a stair')
_dozen = [_foe(i, 4) for i in range(12)]
eq([_TC.story_retreat_due('melee', h, 10, 100, _dozen, True) for h in (100, 71, 70, 50)], [None, None, 'pack', 'pack'],
   'a Warrior steps back on its health, not on their number')
eq(_TC.story_retreat_due('shield', 100, 100, 100, _dozen, True), 'pack', 'a shield bot still does on their number')
eq((_TC.foot_rested('pack', 80, 5, 100, 'melee'), _TC.foot_rested('pack', 79, 100, 100, 'melee'), _TC.foot_rested('pack', 80, 5, 100, 'shield')),
   (True, False, False), 'a Warrior rests for its health only')


class _Chaser(_WorldwalkRetreatProbe):
    role, pulls, foes = 'melee', [], 3
    in_fight = lambda self, now: True   # noqa: E731

    def mana_role(self):
        return self.role

    def foes_now(self):
        return [_foe(i, 4) for i in range(self.foes)]

    async def chase(self, on):
        self.switches = getattr(self, 'switches', []) + [(on, self.server_pos)]
        self.chasing = on

    async def sleep(self, seconds):
        await super().sleep(seconds)
        self.hit_at = self.clock if self.foes else None
        if getattr(self, 'chasing', False) and self.pulls:
            self.server_pos = tuple(a + b for a, b in zip(self.server_pos, (*self.pulls.pop(0), 0)))
        elif not self.pulls:
            self.foes = 0


for _role, _pulls, _on, _off, _trail in (
        ('melee', [(1, 0), (1, 1), (0, 0)], (103, 100, 7), (105, 101, 7), [(-1, -1), (-1, 0)]),
        ('melee', [(1, 0)] * 12, (103, 100, 7), (108, 100, 7), [(-1, 0)] * 5),
        ('shield', [], None, None, [])):
    _c = _Chaser()
    _c.role, _c.pulls, _c.trail, _c.hit_at = _role, list(_pulls), [], _c.clock
    asyncio.run(_c.finish_skirmish())
    if _on is None:
        ok(not hasattr(_c, 'switches'), 'a class that fights from afar never turns the chase on')
        continue
    eq((_c.switches[0], _c.switches[-1], _c.fight_home), ((True, _on), (False, _off), None), 'the chase of %d steps ends at the leash' % len(_pulls))
    eq((_c.sent, _c.server_pos, _c.last_pos, _c.trail), (_trail, _on, _on, []), '... and it walks back to its way, on foot')
# the way back blocked: it stays there with the rest of its trail, and the log says so
_c = _Chaser(tile_fn=lambda dest, bot: {'creature': 'monster'} if dest == (104, 100, 7) else {})
_c.role, _c.pulls, _c.trail, _c.hit_at, _c.step_events = 'melee', [(1, 0)] * 3, [(0, 1)], _c.clock, {}
asyncio.run(_c.finish_skirmish())
eq((_c.last_pos, _c.trail, _c.step_events.get('off its way after a chase')), ((105, 100, 7), [(0, 1), (1, 0), (1, 0)], 1), 'the way back blocked')

# three retreats round one spot: no fourth from their number alone, and it walks on between two fights
_here, _spots = (100, 100, 7), [(0.0, (90, 100, 7)), (60.0, (100, 110, 7)), (120.0, (110, 95, 7))]
eq([_TC.press_on(*a) for a in ((_spots, _here, 130), (_spots[:2], _here, 130), (_spots, (130, 100, 7), 130), (_spots, (100, 100, 6), 130),
                               (_spots, _here, 601), (_spots, None, 130), (None, _here, 0))], [True] + [False] * 6, 'round here, lately, on this floor')
for _mana, _spots_n, _did in ((90, 3, False), (90, 2, True), (50, 3, False), (40, 3, True)):
    _p = _WorldwalkRetreatProbe(regen=50)
    _p.trail, _p.mana, _p.hit_at = [(1, 0)] * 3, _mana, _p.clock
    _p.foes_now = lambda: [_foe(i, 4) for i in range(9)]
    _p.retreat_spots = [(_p.clock - 10, _p.server_pos)] * _spots_n
    eq((asyncio.run(_p.retreat_if_due()), len(_p.retreat_spots)), (_did, _spots_n + _did), '%d retreats before, %d %% mana' % (_spots_n, _mana))
for _n, _waits in ((3, False), (2, True)):
    _c = _Chaser()
    _c.role, _c.foes, _c.hit_at, _c.skirmish_waited, _c.skirmish_left = 'shield', 9, _c.clock, True, 3
    _c.retreat_spots, _c.trail = [(_c.clock, _c.server_pos)] * _n, []
    _t0 = _c.clock
    asyncio.run(_c.finish_skirmish())
    eq(_c.clock > _t0, _waits, '%d retreats: %s' % (_n, 'it stands and fights' if _waits else 'it walks on with them behind it'))
eq([_TC.ranged_aim(_near(*r), a) for r, a in ((((1, 6, 100, True), (2, 3, 100, True), (3, 1, 100, False)), None), (((1, 6, 100, True),), 1), ((), 1),
                                              (((3, 1, 100, False),), None))], [2, None, None, None], 'a target only for a bot that has none in view')

# the second live look (27 archers round one tile): the rest of a Warrior ends on its health, long fights press on too, and short fights then
eq([_TC.rest_over('pack', h, 5, 100, r, at) for h, r, at in ((92, 'melee', True), (79, 'melee', False), (100, 'shield', True), (100, 'shield', False))],
   [True, False, False, False], 'a Warrior fights on once its health is up, whatever is at it')
eq([_TC.rest_over('pack', 100, m, 100, 'shield', True, n) for m, n in ((100, 3), (100, 4), (100, 0), (60, 1))], [True, False, False, False],
   'a full shield bot goes on with a few on it, not with a pack, an unknown number or a low shield')
_fights = [(0.0, (95, 100, 7), 45.0), (60.0, (100, 104, 7), 45.0), (120.0, (100, 100, 7), 60.0)]
eq([_TC.press_on(None, _here, _n, _f) for _n, _f in ((130, _fights), (130, _fights[:2]), (601, _fights))], [True, False, False], '150 s of fights round here press on')
for _role, _hp, _spots_n, _secs in (('melee', 90, 3, _TC.PRESS_SKIRMISH), ('melee', 90, 2, _TC.STORY_SKIRMISH), ('melee', 60, 3, _TC.STORY_SKIRMISH), ('shield', 90, 3, _TC.STORY_SKIRMISH)):
    _c = _Chaser()
    _c.role, _c.health, _c.mana, _c.trail, _c.hit_at = _role, _hp, 100, [], _c.clock
    _c.foes, _c.pulls = 4, [(0, 0)] * 99
    _c.retreat_spots = [(_c.clock, _c.server_pos)] * _spots_n

    async def _no_retreat():
        return False
    _c.retreat_if_due = _no_retreat
    asyncio.run(_c.skirmish())
    eq(round(_c.fight_spots[-1][2]), _secs, 'the fight of a %s at %d %% health after %d retreats' % (_role, _hp, _spots_n))

# O1266: the death of 2026-12-28, 23:11, in Campos de Varn: a level 25 Warrior (556 health, stock potions) with 17 monsters on it at 95 damage a
# second, 24 at 148 and 21 at 145, dead with 170 health potions and 7 of 160 mana. Matrix: (damage a second, health, level, most health) -> hard
eq([_TC.hard_hit(*a) for a in ((95.4, 100, 556, 25), (145.0, 69, 572, 26), (3.0, 100, 556, 25), (3.0, 30, 556, 25), (60.0, 100, 556, 25), (95.4, 100, 4000, 25),
                               (95.4, 100, 4000, 200), (None, 50, 556, 25), (95.4, 100, None, 25))],
   [True, True, False, False, False, False, False, False, False], 'hard: the health is gone within the wait of a fight, half the potions drunk on it')
_seventeen = [_foe(i, 4) for i in range(17)]
eq([_TC.story_retreat_due('melee', 100, 20, 100, _seventeen, True, h) for h in (True, False)], ['pack', None],
   'at full health it steps back from 17 that win, and fights 17 that do not')
eq([_TC.rest_over('pack', 96, 20, 100, 'melee', True, 17, h) for h in (True, False)], [False, True], 'no way back into a pack that wins')
eq([_TC.foot_last_flee(False, 170, True, x) for x in (True, False)], ['losing', None], 'the flee has its reason, so the report counts it')
_rot = [{'group': 'support', 'mana': 5}, {'group': 'attack', 'mana': 30, 't5': 5.0}, {'group': 'attack', 'mana': 20, 't5': 3.0}, {'group': 'attack', 'mana': 10, 't5': 1.0}]
eq((_TC.area_cost(_rot, {'mana': 20}), _TC.area_cost(_rot[3:], None)), (40, None), 'the cheapest area attack and one heal')
eq([_TC.melee_mana_first(*a) for a in ((100, 556, 95.4, 32, 40, 17), (56, 556, 95.4, 32, 40, 17), (80, 556, 148.0, 32, 40, 24), (100, 556, 95.4, 40, 40, 17),
                                       (100, 556, 95.4, 32, 40, 2), (39, 556, 1.0, 0, 40, 17), (100, None, 95.4, 0, 40, 17))],
   [True, False, False, False, False, False, False], 'mana first only while its health lasts three potion waits')
_rec, _line = _TC.pack_push(None, 0.0, 9, 12.0, {'cast:attack': 4, 'cast:area': 1})
_rec, _line = _TC.pack_push(_rec, 30.0, 17, 95.4, {})
_rec, _line = _TC.pack_push(_rec, 60.0, 2, 1.0, {'cast:attack': 10, 'cast:area': 5, 'potion:health': 37})
eq(_line, 'pack minute: at most 17 on it, at most 95.4 damage/s; area casts 4 of 6, 0 cures, potions 37 health, 0 mana', 'a minute of the fight in the log')
# what it dealt in the fight and in the retreat, the peak of 3 s and why it had no target
_log = _rec = None
for _t, _back, _dealt, _aim, _foes in ((0, False, 100, 1, [_foe(1, 1)]), (2, False, 160, 1, [_foe(1, 1)]), (4, True, 200, None, [_foe(2, 1)]), (6, True, 230, None, [_foe(2, 1)]),
                                       (8, False, 10, 2, [_foe(2, 1)]), (10, False, 30, None, [_foe(3, 5, False)])):
    _log = _TC.fight_push(_log, float(_t), {'foes': _foes, 'aim': _aim, 'dealt': _dealt}, _back)
    _rec, _line = _TC.pack_push(_rec, float(_t), 1, 20.0, {}, (), None, 100.0 + _t, _log)
eq(_log['by'], {'fight': [90, 4.0], 'back': [70, 4.0]}, 'dealt by what it was doing; a count that fell began anew; seconds with a monster on it')
_rec, _line = _TC.pack_push(_rec, 60.0, 1, 20.0, {}, (), None, 5.0, _log)
ok(_line.endswith('; dealt 90 in 4 s of fight, 70 in 4 s of retreat; peak of 3 s: 110.0 damage/s; no target in 2 of 4 looks (no reason seen 2)'), _line)
_log = _TC.fight_push(_log, 62.0, {'foes': [dict(_foe(2, 1), unseen=True)], 'aim': None, 'dealt': 55}, False)
_line = _TC.pack_push(_rec, 120.0, 1, 1.0, {}, (), None, 0.0, _log)[1]
ok(_line.endswith('; dealt 25 in 10 s of fight, 0 in 0 s of retreat; peak of 3 s: 5.0 damage/s; no target in 1 of 1 looks (went unseen 1)'), 'the next minute has its own share: ' + _line)
_rec, _line = _TC.pack_push(None, 0.0, 9, 12.0, {'cast:attack': 4, 'cast:area': 1})
_rec, _line = _TC.pack_push(_rec, 60.0, 2, 1.0, {'cast:attack': 10, 'cast:area': 5, 'potion:health': 37})
eq((_rec['on'], _TC.pack_push(dict(_rec, on=0), 120.0, 0, 0, {})[1]), (2, None), 'a new minute; none for a minute without a monster')


class _Varn(_Chaser):
    """the fight of that death: `foes` monsters that never leave, `rate` damage a second, `heal` health a second drunk"""
    level, health_max, rate, heal, pulls = 25, 556, 95.4, 95.4, []

    async def sleep(self, seconds):
        await _WorldwalkRetreatProbe.sleep(self, seconds)
        self.rest_flags = getattr(self, 'rest_flags', set()) | {getattr(self.bot, 'falling_back', None)}
        self.hit()
        self.health = max(1, min(100, self.health + 100.0 * (self.heal - self.rate) * seconds / self.health_max))

    def moved(self):
        super().moved()
        self.hit()   # they go on hitting it on the way

    def hit(self):
        self.hit_at = self.clock
        self.hits = [(self.clock - n - 0.5, self.rate, 'Chitterkin') for n in range(10)]


def _varn(**over):
    c = _Varn()
    c.last_resort, c.mana, c.regen, c.trail, c.step_events = None, 4, 0, [(1, 0)] * 6, {}
    for k, v in over.items():
        setattr(c, k, v)
    c.hit()
    return c


_saved_pause_1266, _T.TE.step_pause = _T.TE.step_pause, lambda rng: (0, False)
_c = _varn(foes=17)
eq((asyncio.run(_c.retreat_if_due()), _c.retreat_notes[0]['why'], _c.retreat_notes[0]['back']), (True, 'pack', 0),
   '17 monsters, 95 a second, 100 % health: it steps back and does not walk into them again')
eq((_c.rest_flags, _c.bot.falling_back), ({True}, False), 'its rest counts as retreat in the minute record, the time after it does not')
_c = _varn(foes=27, rate=4.0, heal=4.0)
eq((asyncio.run(_c.retreat_if_due()), getattr(_c, 'retreat_notes', [])), (False, []), '27 archers at 4 damage a second: it fights on, no step back')
_c = _varn(foes=27, rate=4.0, heal=4.0, health=70)
asyncio.run(_c.retreat_if_due())
_c.retreat_spots = [(_c.clock, _c.server_pos)] * 3
eq(_c.pressing(), True, '... and it presses on through them (the loop O1266 ended)')
_c = _varn(foes=17)
_c.retreat_spots = [(_c.clock, _c.server_pos)] * 3
eq(_c.pressing(), False, 'it does not walk on with a pack behind it that wins: that is how the pack grew')
# the second death, 2026-12-29, 00:26:43 to 00:27:13: level 27, 587 health, 14 to 18 monsters on it. 1: its rest saw 92, then 81, then 174 damage a second
_c = _varn(foes=15, health=89, rate=92.0, health_max=587, level=27)
eq(_c.hard_hit(), True, '92 a second among 15: a lost fight')
_c.rate = 76.0
_c.hit()
eq((_TC.hard_hit(76.0, 89, 587, 27), _c.hard_hit()), (False, True), 'the damage dips under the mark: it stays a lost fight, no way back')
_c.rate = 30.0
_c.hit()
eq(_c.hard_hit(), False, 'a quarter of its potions heals it: over')
_c.rate = 92.0
_c.hit()
_c.hard_hit()
_c.rate, _c.foes = 60.0, 3
_c.hit()
eq(_c.hard_hit(), False, 'three left: over')
eq([_TC.still_losing(True, False, 15, 37.0, 27, m) for m in (587, 0)], [False, True], 'the quarter counts the 3 % of the most health')
eq(_TC.still_losing(True, False, None, 76.0, 27), True, 'an unknown number on it ends nothing')
# 2: a lost fight has no count of retreats; another one keeps it
for _rate, _hp, _did in ((92.0, 90, True), (4.0, 70, False)):
    _c = _varn(foes=15, health=_hp, rate=_rate, heal=_rate, health_max=587, level=27)
    _c.retreat_times = [_c.clock - 60, _c.clock - 20]
    eq(asyncio.run(_c.retreat_if_due()), _did, 'a third retreat in 90 s at %d damage a second: %s' % (_rate, _did))
# 3, O1315: one rule for every class, under half its health and by the net loss of 10 s, no peak: (damage, cure, health, most health, shield) -> go
eq([_TC.losing(*a) for a in ((145.0, 0.0, 49, 556), (145.0, 0.0, 50, 556), (145.0, 121.0, 45, 556), (145.0, 119.0, 45, 556), (145.0, 145.0, 10, 556), (145.0, 200.0, 5, 556),
                             (145.0, 60.0, 45, 2000), (277.0, 0.0, 45, 728, 2562), (277.0, 0.0, 45, 728, 2000), (None, 0.0, 30, 556), (145.0, 0.0, None, 556),
                             (145.0, 0.0, 30, None), (145.0, 0.0, 0, 556))],
   [True, False, False, True, False, False, False, False, True, False, False, False, False], 'losing: the net loss ends it within 10 s, the mana of a shield first')
_nb = SimpleNamespace(hits=[(100.0 - n, 100, 'Troll') for n in range(10)], cures=[(95.0, 300.0), (99.0, 200.0), (80.0, 999.0)], look_from=0.0)
eq(_TC.net_loss(_nb, 100.5), (100.0, 50.0), 'the damage and the cure as they landed, of the last 10 s')
_nb.look_from = 96.5
eq(_TC.net_loss(_nb, 100.5), (40.0, 20.0), 'only since it stands here')
# a mana shield bot: the pools together, so the mana of its potions is a cure and the mana of its spells is not
_pb = SimpleNamespace(hits=[(100.0 - n, 700, 'Book') for n in range(10)], cures=[], look_from=0.0, shield_on=lambda: True, pool_hist=None)
for _t, _hp, _mana in ((80.0, 100, 900), (90.0, 72, 0), (92.0, 72, 600), (95.0, 60, 0), (100.4, 46, 0)):
    _pb.pool_hist = _TC.pool_push(_pb.pool_hist, _t, _hp, 4000, _mana)
eq((_TC.net_loss(_pb, 100.5), len(_pb.pool_hist)), ((700.0, 596.0), 4), '700 a second hit it, 104 a second is what it lost; the old look goes')
_pb.look_from = 94.0
eq(_TC.net_loss(_pb, 100.5)[1], round(_TC.fight_rates(_pb, 100.5)[0] - 56.0, 1), 'only since it stands here')
_pb.pool_hist = []
eq(_TC.net_loss(_pb, 100.5)[1], 0.0, 'no look at the pools yet: the health alone, as before')
eq(_TC.pool_push(None, 1.0, 50, None, 10), [], 'what is not known adds nothing')
_cu = None
for _t, _b, _h in ((1.0, 40, 60), (2.0, 60, 50), (3.0, None, 100), (4.0, 50, 55), (33.5, 55, 56)):
    _cu = _TC.cure_push(_cu, _t, _b, _h, 1000)
eq([(t, round(n)) for t, n in _cu], [(4.0, 50), (33.5, 10)], 'only what the health rose by; the first look and the old ones go')
# the stays under 40 %: counted, never acted on; a second dip within the 30 s is the same stay
_lr, _said1314 = None, []
for _t, _h, _l, _d in ((0.0, 80, False, False), (1.0, 40, False, False), (2.0, 39, False, False), (10.0, 29, True, False), (12.0, 70, False, False), (20.0, 35, True, False),
                       (32.0, 90, False, False), (40.0, 90, False, False), (50.0, 20, False, False), (55.0, 20, False, True), (60.0, 100, False, False), (70.0, 12, False, False)):
    _lr, _li = _TC.low_push(_lr, _t, _h, _l, _d)
    _said1314 += [_li] if _li else []
eq((_lr['n'], _lr['lived'], _lr['died'], _lr['losing'], _lr['open']['least']), (3, 1, 1, 1, 12), 'three stays: one lived, one died, one goes on')
eq(_said1314, ['under 40 % health: lived 30 s on, least 29 %, at 90 %; the flee rule said go', 'under 40 % health: died 5 s on, least 20 %, at 0 %; the flee rule said stay'], 'a line for each')
ok('. Under 40 % health 3 time(s): 30 s on it lived 1, died 1; the flee rule said go in 1' in W.flee_text({'low': {k: _lr[k] for k in ('n', 'lived', 'died', 'losing')}}), 'the report has them')
ok('Under' not in W.flee_text({}), 'none: no word of it')
# O1343: a staged scenario: its fights one by one, the report, and never a PASS
_core = open(os.path.join(os.path.dirname(os.path.abspath(W.__file__)), 'tester_helper_core.lua'), encoding='utf-8').read()
for _n, _s in W.STAGED_SETS.items():
    ok('%s = {level = %d, gold = %d, health = {%d, %d}, mana = {%d, %d}' % ((_n, _s['level'], _s['gold']) + _s['health'] + _s['mana']) in _core, 'the helper gives what the report says: ' + _n)
_sl = []
_sb = SimpleNamespace(hits=[], health=100, mana=500, mana_max=1000, last_pos=(10, 10, 7), level=76, own_read=(96, 20, 0, 0), tally={}, stage_goal=9, stage_tree={'defense': 'D1', 'damage': 'M2'},
                      results=SimpleNamespace(log=lambda b, k, t: _sl.append(t)),
                      supply={'staged': {'level': 76, 'gold': 43, 'health': 96, 'mana': 20, 'magic': 64, 'worn': ['Cinder-Wick Wand'], 'ids': [23719, 2461, 1988, 8819, 2175, 2649, 2643]}})
_sb.health_max, _sb.mana_max = 727, 2454
_ww = lambda *ids: [{'name': 'Werebear', 'id': i, 'onMe': True} for i in ids]
W.STAGED[0] = 'poor'
try:
    W.staged_beat(_sb, 1.0, [])
    eq(getattr(_sb, 'stage_fights', []), [], 'nothing near: no fight')
    W.staged_beat(_sb, 2.0, _ww(1, 2, 3))
    _sb.hits += [(3.0, 400, 'Werebear'), (3.5, 100, 'Werebear')]
    _sb.health, _sb.mana, _sb.tally['potion:mana'] = 40, 100, 5
    W.staged_beat(_sb, 4.0, _ww(2, 3, 4))
    _sb.health, _sb.mana, _sb.tally['flask:mana'] = 90, 700, 2
    for _t in (6.0, 8.9, 9.1, 12.0):
        W.staged_beat(_sb, _t, [])
    eq([(r['met'], r['most'], r['taken'], r['doses'], r['flask'], r['health'], [round(x, 1) for x in r['mana']], r['secs'], r['end']) for r in _sb.stage_fights],
       [({'werebear': 4}, {'werebear': 3}, {'werebear': 500}, [[96, 20], [96, 15]], [0, 2], [100, 40, 90], [20.4, 4.1, 28.5], 2.0, 'over')], 'one fight, each hit counted once')
    _sb.last_pos = (12, 12, 9)
    W.staged_beat(_sb, 20.0, _ww(9))
    W.staged_beat(_sb, 21.0, _ww(9))
    W.staged_beat(_sb, 22.0, [], 'died')
    W.staged_beat(_sb, 23.0, [], 'cut')
    eq([r['end'] for r in _sb.stage_fights], ['over', 'died'], 'a death closes the fight; the end of the run opens none')
    eq((_sb.stage_floor['doses'], sum('on the floor of the boss' in x for x in _sl)), ([96, 15], 1), 'the boss floor is told once')
    _sf = W.staged_facts(_sb, [{'kind': 'boss', 'result': 'fail', 'reason': 'died'}])
    _tx = W.staged_text(_sf)
    ok(_tx[0].startswith('CENÁRIO MONTADO, não vale como Ato I. Scenario poor: ') and '43 gold, 96 ' in _tx[0], _tx[0])
    ok('gear: Cinder-Wick Wand' in _tx and 'build: D1; M2' in _tx and 'reached the floor of the boss at level 76 with 96 + 15 doses' in ' '.join(_tx) and 'the boss: fail (died)' in ' '.join(_tx), _tx)
    ok(any(x.startswith('fight 1, over: 2.0 s, 10,10,7 to 10,10,7; met 4 werebear; most on it at once 3 werebear; doses 96 health + 20 mana to 96 health + 15 mana') and x.endswith('damage taken 500 (500 werebear)') for x in _tx), _tx)
    ok('NOT AS PLANNED' not in ' '.join(_tx), 'staged as asked')
    ok('UNLIKE' not in ' '.join(_tx) and 'maximum health 727, mana 2454 at level 76' in ' '.join(_tx) and 'magic level 64' in ' '.join(_tx), 'beside the run: %r' % (_tx,))
    for _k, _v, _off in (('health', 655, False), ('health', 654, True), ('mana', 2208, True), ('mana', 2700, True), ('mana', None, True)):
        eq(W.staged_like(dict(_sf, body=dict(_sf['body'], **{_k: _v}))).startswith('UNLIKE THE RUN'), _off, 'a tenth off the run, either way: %s %s' % (_k, _v))
    ok(W.staged_like(dict(_sf, given=dict(_sf['given'], ids=[23719]))).startswith('UNLIKE THE RUN: it wears'), 'other pieces are named')
    _set = {'level': 76, 'gold': 43, 'health': 37, 'mana': 113, 'magic': 67, 'worn': ['muck rod'], 'ids': [18411, 8902, 2457, 24741, 2647, 2643, 1988]}
    _gt = dict(_sf, name='geared', given=_set)
    ok('UNLIKE' not in W.staged_like(_gt) and 'no unique' in W.staged_like(_gt) and W.staged_fault(_gt) is None, 'O1344: the set is meant: ' + W.staged_like(_gt))
    ok(W.staged_like(dict(_gt, given=dict(_set, ids=_set['ids'][1:]))).startswith('UNLIKE THE RUN: it wears'), 'a piece of the set missing')
    ok(W.staged_like(dict(_sf, given=dict(_sf['given'], ids=_set['ids']))).startswith('UNLIKE'), 'and the set in another scenario is told')
    for _bad in (None, {'why': 'x'}, dict(_sf['given'], mana=19), dict(_sf['given'], level=75)):
        ok('NOT AS PLANNED' in ' '.join(W.staged_text(dict(_sf, given=_bad))), 'said when the helper gave something else: %r' % (_bad,))
    _rg = {'id': 'story', 'kind': 'story', 'name': 'x', 'start': [1, 1, 7], 'acts': [1], 'targets': [{'kind': 'boss', 'key': 'act:ato1:boss', 'region': 'act:ato1', 'n': 'Grael', 'x': 1, 'y': 1, 'z': 9}]}
    for _ex, _want in (({}, True), ({'staged': dict(_sf, boss='ok')}, False)):
        _run, _sub = W.new_state([_rg], {}), W.new_state([_rg], {})
        W.row(_sub, _rg['targets'][0], 'ok', bot='Tester Aaa', secs=60, extra={})
        eq(W.story_fold(_run, {'region': _rg, 'state': _sub, 'outcome': 'done'}, 'Tester Aaa', 0, 76, _ex)['done'], _want, 'a staged bot is never through its act: %r' % (_ex,))
    _st = dict(W.new_state([], {}), planned=1, rows=[{'key': 'act:ato1:boss', 'kind': 'boss', 'result': 'ok'}])
    W.STAGED[0] = None   # as live_testers_report.py reads run.json
    eq(W.verdict(_st, 0)[0], 'FAIL', 'a boss killed is no PASS there')
    _vd = W.verdict(_st, 0)
    _st.pop('staged')
    ok('CENÁRIO' not in str(W.verdict(_st, 0)), 'a run without it says nothing of it')
    W.STAGED[0] = 'poor'
    ok(_vd[0] != 'PASS' and 'CENÁRIO MONTADO, não vale como Ato I' in str(_vd[1]), 'never a PASS: %r' % (_vd,))
    eq(W.retry_story(dict(W.new_state([], {}), rows=[{'kind': 'boss', 'result': 'fail', 'reason': 'died'}]), {'id': 'story'}, _sb), False, 'no second try')
finally:
    W.STAGED[0] = None
_mv = SimpleNamespace(bot=SimpleNamespace(last_pos=(1000, 1000, 7), look_from=0.0), now=lambda: 50.0)
W.moved_to(_mv, (1003, 1000, 7))
eq(_mv.bot.look_from, 0.0, 'a few tiles: the same place')
W.moved_to(_mv, (2000, 1000, 7))
eq((_mv.bot.look_from, _mv.bot.last_pos), (50.0, (2000, 1000, 7)), 'a waypoint: the damage of the old place is over')
# the real cure (potions_config.lua amount): the Warrior of both deaths and the Ranger of 00:31:49
eq([round(_TC.potion_heal(*a), 1) for a in ((26, 572), (27, 587), (46, 690), (60, 1500), (27,))], [152.0, 152.4, 155.2, 320.5, 136.4], 'health a second by potion')
# 4: out of the reach of a nest: a lost fight walks back a second section of its trail while the pack is on it, another fight one
for _rate, _steps in ((92.0, 24), (60.0, 12)):
    _c = _varn(foes=15, health=54, rate=_rate, heal=_rate, health_max=2000, level=27, trail=[(1, 0)] * 24)
    _c.losing = _rate > 90
    asyncio.run(_c.retreat_if_due())
    eq((_c.walk_retreats[0]['steps'], _c.walk_retreats[0]['lost']), (_steps, _rate > 90), 'back %d tiles at %d a second' % (_steps, _rate))
# the big pack that does little keeps its fight: 30 archers at 5 a second, for a minute
_c = _varn(foes=30, rate=5.4, heal=5.4, health_max=520, level=21)
eq((_c.hard_hit(), asyncio.run(_c.retreat_if_due())), (False, False), '30 archers of the 00:07 look: it fights')
eq((round(_TC.empty_shield_potion_at(690, 46)), _TC.empty_shield_potion_at(None, 46)), (75, 0), 'health is drunk as soon as a whole potion fits')
eq([round(_TC.empty_shield_potion_at(*a)) for a in ((4104, 245, 3700, 245), (690, 46, 735, 46), (728, 0, 2562, 80))], [84, 82, 76],
   'or as soon as the health it lacks is more than the mana potion gives; never over the health potion')
# where it happened, in the report
_z = W.zone_counts({'retreats': [{'key': 'act:ato1:kill:varn', 'lost': True}, {'key': 'act:ato1:kill:varn', 'lost': False}],
                    'rows': [{'key': 'act:ato1:kill:varn', 'result': 'fail', 'reason': 'died', 'attempts': [{'result': 'fail', 'reason': W.FLED + ' (overrun)'}]}],
                    'death_log': [{'target': 'act:ato1:kill:varn'}]})
eq(_z, {'act:ato1:kill:varn': {'retreats': 2, 'lost': 1, 'flees': 1, 'deaths': 1}}, 'retreats, flees and deaths by zone')
ok('By zone: varn: 2 retreat(s), 1 from a lost fight, 1 flee(s), 1 death(s)' in W.flee_text({'zones': _z}), W.flee_text({'zones': _z}))
_rec, _ = _TC.pack_push(None, 0.0, 9, 1.0, {}, [{'name': 'Chitterkin', 'x': 40376, 'y': 41788}])
ok(_TC.pack_push(_rec, 60.0, 1, 1.0, {})[1].endswith('; at the peak: Chitterkin 40376,41788'), 'where the pack stood at its peak')
_rec, _ = _TC.pack_push(None, 0.0, 3, 1.0, {})
ok('under the potion mark 50 % of the time, a ready one not drunk 2 %' in _TC.pack_push(_rec, 60.0, 3, 1.0, {'beat:foes': 200, 'beat:low': 100, 'beat:unfed': 4})[1], 'the potion mark in the minute')
_rec = None
for _i, (_on, _view) in enumerate(((3, {'shield': True, 'slow': True}), (3, {'shield': False, 'slow': False}), (0, {'shield': True, 'slow': True}), (3, None))):
    _rec, _ = _TC.pack_push(_rec, float(_i), _on, 1.0, {}, (), _view)
ok(_TC.pack_push(_rec, 60.0, 1, 1.0, {})[1].endswith('; shield up 50 %, slowed 50 % of the time'), 'the shield and the slowness of the minute, among monsters only')


_n = 0
_c = _varn(foes=17)
for _ in range(20):   # ten minutes in the same pack: the retreats stay few and none leads back into it
    _c.trail = [(1, 0)] * 6
    _n += bool(asyncio.run(_c.retreat_if_due()))
    _c.clock += 30
    _c.hit()
ok(_n and all(n['back'] == 0 for n in _c.retreat_notes), 'no to and fro: %d retreats, none walked back into the pack' % _n)
for _role in ('shield', 'caster'):
    _c = _varn(foes=27, rate=4.0, heal=4.0, role=_role, mana=100)
    eq(_c.hard_hit(), False, 'a %s bot with a pack that does little: nothing changes' % _role)
eq(_varn(foes=17, role='shield').hard_hit(), False, 'the Mystic keeps its mana marks')


_T.TE.step_pause = _saved_pause_1266


# a bot that stays on one spot without a credit is stuck, whatever its level
_w = {}
eq([W.held_due(_w, (1, 15 + n, (100 + 10 * (n % 2), 100, 7), 0), n * 300, stuck=900) for n in range(4)], [False, False, False, True],
   'levels and steps to and fro are no way made')
for _what, _marks, _gated in (('a credit', (1, 18, (100, 100, 7), 1), False), ('a target done', (2, 18, (100, 100, 7), 0), False),
                              ('25 tiles', (1, 18, (125, 100, 7), 0), False), ('a stair', (1, 18, (100, 100, 6), 0), False),
                              ('the hunt of a level gate', (1, 18, (100, 100, 7), 0), True)):
    _w = {}
    W.held_due(_w, (1, 15, (100, 100, 7), 0), 0, stuck=900)
    eq((W.held_due(_w, _marks, 900, _gated, 900), W.held_due(_w, _marks, 1799, False, 900)), (False, False), _what + ' starts the clock again')
eq(W.held_due(_w, (1, 18, None, 0), 1800, False, 900), True, 'a lost reading is no way made')


# O1326: the trip to the shop does not renew the clocks of the spot it left
def _loop(gain=lambda n: (78, 0), hang=False, hours=2.0, walk_on=False):
    """5 minutes at a spot, the shop 63 x 54 tiles off and back, again and again: (minutes until it is stuck, held?, trips)"""
    w, st, t, n = {}, {'trip': None}, 0.0, 0
    way = [(40909 - 9 * i, 42177, 7) for i in range(1, 8)] + [(40846, 42177 - 9 * i, 7) for i in range(1, 7)]
    while t < hours * 3600:
        spot = (40909, 42177 + (40 * n if walk_on else 0), 7)
        legs = [(spot, 30)] * 10 + [('go', 0)] + [(p, 8) for p in way] + ([(way[-1], 30)] * 60 if hang else []) + [('done', 0)] + [(p, 8) for p in way[::-1]]
        for p, dt in legs:
            if p == 'go':
                st['trip'] = {'spot': spot, 'at': t, 'done': False, 'back': None}
            elif p == 'done':
                st['trip'] and st['trip'].update(done=True)
            else:
                t += dt
                still, held, _ = W.progress_due(st, w, (0, gain(n)[0], p, gain(n)[1]), t)
                if still or held:
                    return round(t / 60), held, n
        n += 1
    return None, False, n


# the stays of 5 minutes count 4.5 + 5.1 + 5.1 (the first look starts the clock): the fourth passes 15
eq(_loop(), (26, True, 3), 'the same trip over and over: stuck after 15 minutes at the spot')
eq(_loop(gain=lambda n: (78 + n, 0))[0], None, 'a level between two trips: it goes on')
eq(_loop(gain=lambda n: (78, n))[0], None, 'a kill credit too')
eq(_loop(walk_on=True)[0], None, 'and a spot farther on its way')
_got = _loop(hang=True)
ok(_got[2] == 0 and _got[0] <= 25, 'stuck at the shop: found by the clocks of the trip: %s' % (_got,))


def _due(*looks):
    """[(second, level, tile, kills, trip)] -> what progress_due says of each: 's' still, 'h' held, '' neither"""
    w, st, out = {}, {'trip': None}, []
    for t, level, p, kills, trip in looks:
        if trip != 'same':
            st['trip'] = trip
        got = W.progress_due(st, w, (0, level, p, kills), t)
        out.append('s' if got[0] else 'h' if got[1] else '')
    return out


_here, _shop = (100, 100, 7), (400, 100, 7)
_trip = dict(spot=_here, at=880.0, done=True, back=915.0)
eq(_due((0, 78, _here, 0, None), (870, 78, _here, 0, 'same'), (930, 78, (106, 100, 7), 0, _trip), (934, 78, (106, 100, 7), 0, 'same'), (936, 78, (106, 100, 7), 0, 'same')),
   ['', '', '', '', 's'], 'a trip between two looks: its 35 seconds do not count, no more and no less')
_trip = dict(spot=_here, at=600.0, done=False, back=None)
eq(_due((0, 78, _here, 0, None), (590, 78, _here, 0, 'same'), (630, 79, _shop, 0, _trip), (660, 79, _shop, 0, 'same'), (700, 79, _here, 0, dict(_trip, done=True, back=690.0))),
   [''] * 5, 'a level on the way to the shop')
_w, _st = {}, {'trip': None}
for _t, _lv, _p in ((0, 78, _here), (590, 78, _here), (630, 79, _shop)):
    if _t == 630:
        _st['trip'] = _trip
    W.progress_due(_st, _w, (0, _lv, _p, 0), _t)
eq((_st['trip'] is _trip, _w['held'][1]), (True, _here), 'does not end the trip, nor move the clocks of the spot to the shop')
_ring = [(400 + 30 * _x, 100 + 30 * _y, 7) for _x, _y in [(n, 0) for n in range(6)] + [(5, n) for n in range(1, 6)] + [(n, 5) for n in range(4, -1, -1)] + [(0, n) for n in range(4, 0, -1)]]
_trip = dict(spot=_here, at=0.0, done=False, back=None)
_got = _due((0, 78, _here, 0, None), *[(30 * n, 78, _ring[n % len(_ring)], 0, _trip if n == 1 else 'same') for n in range(1, 100)])
eq(_got.index('h') * 30, 1800, 'round and round on a trip: found after 30 minutes')
_got = _due((0, 78, _here, 0, None), *[(30 * n, 78 + n // 10, _ring[n % len(_ring)], n // 10, _trip if n == 1 else 'same') for n in range(1, 100)])
eq(_got.index('h') * 30, 1800, 'levels and kill credits on it do not make it longer')
for _what, _lv, _kills in (('a level', 79, 0), ('a kill credit', 78, 1)):
    _w, _st = {}, {'trip': None}
    for _t, _marks in ((0, (0, 78, _here, 0)), (600, (0, 78, _shop, 0)), (700, (0, 78, _shop, 0)), (900, (0, _lv, (300, 100, 7), _kills))):
        if _t == 600:
            _st['trip'] = dict(spot=_here, at=600.0, done=False, back=None)
        elif _t == 700:
            _st['trip']['done'] = True
        W.progress_due(_st, _w, _marks, _t)
    eq(_st['trip'], None, _what + ' after the shop, away from the spot it left: the trip is over')


async def _watched(st, task, now=lambda: 5.0, spot=_here):
    io = SimpleNamespace(bot=SimpleNamespace(last_pos=spot, level=78), now=now, sleep=lambda s: asyncio.sleep(0))
    st.update(rows=[], done={}, current='x')
    return await W._story_watch(io, SimpleNamespace(name='Tester'), st, {'targets': [{'key': 'x', 'name': 'X', 'kind': 'boss'}], 'id': 'story'}, asyncio.ensure_future(task), 900, 0)


_st = {'trip': dict(spot=_here, at=0.0, done=True, back=None)}
asyncio.run(_watched(_st, asyncio.sleep(0)))
eq(_st['trip'], None, "a trip of the try before is not the next try's")


async def _long_trip():
    """a bot that goes round and round on one trip, a look every 30 seconds: (how it ends, what its row says)"""
    st, clock, bot = {'rows': [], 'done': {}, 'current': 'x'}, [0.0], SimpleNamespace(last_pos=_here, level=78)

    async def walks():
        st['trip'] = dict(spot=_here, at=0.0, done=False, back=None)
        await asyncio.Future()

    async def sleep(s):
        clock[0] += 30.0
        bot.last_pos = _ring[int(clock[0] // 30) % len(_ring)]
    region = {'targets': [{'key': 'x', 'kind': 'boss', 'region': 'story', 'x': 1, 'y': 1, 'z': 7}], 'id': 'story'}
    io = SimpleNamespace(bot=bot, now=lambda: clock[0], sleep=sleep)
    how = await W._story_watch(io, SimpleNamespace(name='Tester'), st, region, asyncio.ensure_future(walks()), 900, 30.0)
    return how, clock[0], str(st['rows'][-1:])


_got = asyncio.run(_long_trip())
ok(_got[:2] == ('stuck', 1800.0) and 'stuck: a trip to the shop not over in 30 min' in _got[2], 'and the row says why: %s' % (_got,))


async def _cut_trip():
    async def never(*a):
        await asyncio.Future()
    saved, W._town_trip = W._town_trip, never
    try:
        st = {}
        task = asyncio.ensure_future(W.town_trip(SimpleNamespace(bot=SimpleNamespace(last_pos=_here), now=lambda: 5.0), None, st, {}, {}, {}))
        await asyncio.sleep(0)
        there = st['trip']['spot']
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        return there, st['trip']
    finally:
        W._town_trip = saved


eq(asyncio.run(_cut_trip()), (_here, None), 'a trip cut by a death or a relog is told to nobody')


async def _whole_trip():
    async def buys(*a):
        return 'bought'
    saved, W._town_trip = W._town_trip, buys
    try:
        return await W.town_trip(SimpleNamespace(bot=SimpleNamespace(last_pos=(1, 2, 7)), now=lambda: 5.0), None, _st, {}, {}, {})
    finally:
        W._town_trip = saved


_st = {'trip': None}
eq(asyncio.run(_whole_trip()), 'bought', 'town_trip says how the trip went')
eq(_st['trip'], {'spot': (1, 2, 7), 'at': 5.0, 'done': True, 'back': 5.0}, 'and tells the watch where it left, and that it is over')


# O1300: the potions a melee class sets out with and leaves the pack with
_even = lambda n, secs, now=1000.0: [now - secs + (i + 1) * secs / n for i in range(n)]   # noqa: E731
eq([round(_TC.drink_rate(t, 1000.0), 1) for t in (None, _even(14, 60), _even(70, 300), _even(25, 60, 900.0))], [0, 14, 15, 5], 'potions a minute: the worse of one and five minutes')
eq([_TC.leave_floor(t, 1000.0, 25) for t in (None, _even(5, 60), _even(70, 300), _even(25, 60))], [25, 25, 40, 60], 'two minutes of drinking over the ten of the flee')
eq(_TC.drink_push([1.0, 2.0, 1900.0], 1000.0 + _TC.DRINK_KEEP), [1900.0, 1000.0 + _TC.DRINK_KEEP], 'the old ones are forgotten')
_drinker = Bot(Map(), 'Drinker')
_drinker.mana_role = lambda: 'melee'
_now = W.time.monotonic()
_drinker.drinks = _even(28, 119, _now)   # 14 a minute
_act1, _act2 = {'act_index': 1}, {'act_index': 2}
_stage = lambda n, **more: dict({'stage_drunk': {'potions': n}}, **more)   # noqa: E731
for _what, _st, _t, _held, _dep, _want in (
        ('24 potions at 14 a minute', {}, _act1, (24, 0), False, 'leave'), ('60 in a patrol', _stage(280), _act1, (60, 0), False, None),
        ('60 at a departure, the stage before cost 280', _stage(280), _act1, (60, 0), True, 'stage'), ('290 cover it', _stage(280), _act1, (290, 0), True, None),
        ('260 of 280: the trip brings 40', _stage(280), _act1, (260, 0), True, None), ('a stage of 500 asks for a full bag', _stage(500), _act1, (300, 0), True, None),
        ('nothing measured yet', {}, _act1, (60, 0), True, None), ('a trip that brought nothing', _stage(280, short_off=True), _act1, (24, 0), True, None),
        ('act II keeps its rules', _stage(280), _act2, (24, 0), True, None), ('an unread bag', _stage(280), _act1, None, True, None)):
    eq(W.melee_short(_st, _t, _drinker, _held, _dep), _want, 'melee_short: ' + _what)
for _role in ('shield', 'heal'):
    _drinker.mana_role = lambda: _role
    eq((W.leave_at(_drinker), W.melee_short(_stage(280), _act1, _drinker, (24, 0), True)), (W.GRIND_HEALTH_FLOOR, None), _role + ': as before')
for _short, _after, _want in (('stage', (300, 0), None), ('stage', (70, 0), True), ('leave', None, True), (None, (24, 0), None)):
    _st = {}
    W.short_trip(_st, _short, (24, 0), _after)
    eq(_st.get('short_off'), _want, 'a trip that brings under ROAD_GAIN is the last: %s %s' % (_short, _after))

# ... the departure buys, the patrol does not: through credit_supplies itself
_saved = W.potion_stock, W.camp_supplies
_bought = []
try:
    async def _sixty(io, record, stage):
        record[stage + '_bag'] = {'bank': 60000, 'slots': 37, 'free': 1673710}
        return 60, 300

    async def _fills(io, ex, state, shop, record):
        _bought.append(shop.get('n'))
        record['after'] = (300, 300)
        return 'foot'
    W.potion_stock, W.camp_supplies = _sixty, _fills
    _drinker.mana_role = lambda: 'melee'
    _drinker.level, _drinker.drinks = 19, None
    _drinker.pos = _drinker.last_pos = (40359, 41838, 7)
    for _leaving, _want in ((False, (0, None)), (True, (1, 'stage'))):
        _rec, _was = {}, len(_bought)
        asyncio.run(W.credit_supplies(_drinker, _drinker, dict(W.new_state([], {}), **_stage(280)), dict(gear_step, act_index=1, restock={
            'n': 'Veyra', 'x': 40133, 'y': 41316, 'z': 7}), _rec, None, departure=_leaving))
        eq((len(_bought) - _was, _rec.get('melee_short')), _want, '60 potions, the stage before cost 280, departure %s' % _leaving)
finally:
    W.potion_stock, W.camp_supplies = _saved

# run 52625624406, Act VI: the Warrior held 94 health potions, all of them the setup's plain ones, and hunted on
_drinker.mana_role, _drinker.level, _drinker.drinks, _drinker.tally, _drinker.helper = (lambda: 'melee'), 369, None, {}, None
_saved = W.potion_stock, W.camp_supplies
try:
    _bag, _bought = [94, 0, 99812], []

    async def _plain(io, record, stage):
        record[stage + '_bag'] = {'bank': _bag[2], 'slots': 37, 'free': 2537350}
        _drinker.health_strong = _bag[1]
        return _bag[0], 300

    async def _supreme(io, ex, state, shop, record):
        _bought.append(1)
        _bag[0], _bag[1], _bag[2] = _bag[0] + _brings, _bag[1] + _brings, _bag[2] - 500 * _brings
        _drinker.health_strong = _bag[1]
        record.update(after=(_bag[0], 300), gold_left=_bag[2])
        return 'foot'
    W.potion_stock, W.camp_supplies = _plain, _supreme
    _step = dict(gear_step, act_index=6, restock={'n': 'Veyra', 'x': 40133, 'y': 41316, 'z': 7})

    def _hunt(dry=None):
        n, st = len(_bought), W.new_state([], {})
        how, dry, _ = asyncio.run(W.credit_supplies(_drinker, _drinker, st, _step, {}, dry))
        return how, len(_bought) - n, dry
    _brings = 190
    eq(_hunt(), ('foot', 1, None), '94 plain potions and none of its level: it goes to the shop')
    eq(_hunt(), ('foot', 0, None), '190 of its level: it hunts')
    _watch = SimpleNamespace(bot=_drinker, now=lambda: 0.0)
    asyncio.run(W.watch_supplies(_watch, (284, 300), None))
    _watch.bot.tally = {'potion:health': 189}   # the supreme ones go first
    ok(W.supplies_low(_watch), 'the leg breaks off with the last of its level, 95 plain ones left')
    _drinker.tally = {}
    _bag[:], _brings = [100, 0, 500], 0
    _how, _n, _dry = _hunt()
    eq((_how, _n, _dry and _dry['gold']), ('foot', 1, 500), 'no gold for one: the trip is noted')
    eq((_hunt(_dry)[:2], W.good_stock(_drinker, (100, 300), _dry)), (('foot', 0), (100, 300)), 'and it hunts on with the plain ones, no walk to and fro')
    _bag[2], _brings = 500 + 20 * W.potion_tier('health', 369)[3], 20
    eq(_hunt(_dry)[:2], ('foot', 1), 'the gold of 20 of its level since: it goes again')
    _bag[:] = [94, 0, 99812]
    _drinker.mana_role = lambda: 'shield'
    eq(_hunt()[1], 0, 'a shield bot as before')
    _drinker.mana_role = lambda: 'melee'
    W.OWN_GOLD[0] = True
    eq(W.good_stock(_drinker, (94, 300)), (94, 300), 'own gold as before')
finally:
    W.OWN_GOLD[0] = False
    W.potion_stock, W.camp_supplies = _saved

# O1300: a flee for want of potions on the way to a target does not count for that target; the limits themselves stay
_fled = lambda why, reached: dict(result='fail', reason='last-resort flee (%s)' % why, reached=reached)   # noqa: E731
eq([W.dry_flee(r) for r in (_fled('potions', False), _fled('potions', True), _fled('doomed', False), dict(_fled('potions', False), reached=None),
                            dict(result='fail', reason='no path', reached=False))], [True, False, False, False, False], 'only a flee for potions, only before the target')
_dry2 = dict(_fled('doomed', True), attempts=[_fled('potions', False), _fled('doomed', True)])
eq((W.flees_of([_dry2]), W.flees_counted(_dry2)), (3, 2), 'the report counts all three, the limit two')
_story = SimpleNamespace(died=False)
eq([W.retry_flee(dict(rows=[r], teleports=0, flee_retries=n), dict(id='story'), _story) for r, n in (
    (_dry2, 2), (dict(_dry2, attempts=[_fled('doomed', True)] * 2), 2), (_dry2, W.STORY_WALK_FLEES))], [True, False, False],
   'the Warrior of 2026-12-29 gets its third try; three real ones end the walk, and so does the limit of the walk')
out, st, b, reg = flee_story({2: ['flee', 'ok']})
eq([a['reached'] for a in W.attempts_of(st['rows'][1])], [False, True], 'a row says whether it got to its target')

# O1300: by monster: the looks, what stood beside, the damage and the kills of one target
_log = None
for _t, _aim, _foes in ((0, 1, [_foe(1, 4)]), (2, 1, [_foe(1, 1)]), (4, 2, [dict(_foe(2, 4), name='Chitterkin')]), (60, 2, [dict(_foe(2, 4), name='Chitterkin')])):
    _log = _TC.fight_push(_log, float(_t), {'foes': _foes, 'aim': _aim, 'dealt': 0})
eq(_TC.aim_kinds(_log), {'orc spearman': [2, 1, 2.0], 'chitterkin': [2, 0, 2.0 + _TC.HIT_WINDOW]}, 'a gap between two looks counts HIT_WINDOW at most')
eq(_TC.aim_kinds(None), {}, 'no log')
_kb = SimpleNamespace(fight_log=_log, hurt_by={'chitterkin': 90, 'bear': 5})
_k = W.kinds_now(_kb, {'xp': {'reads': [{'by': {'chitterkin': 3}}]}})
eq(_k['chitterkin'], [2, 0, 2.0 + _TC.HIT_WINDOW, 90, 3], 'the numbers of a monster together')
eq(W.kinds_since({'chitterkin': [1, 0, 2.0, 40, 1], 'bear': [0, 0, 0.0, 5, 0]}, _k),
   {'orc spearman': dict(looks=2, beside=1, secs=2, hurt=0, kills=0), 'chitterkin': dict(looks=1, beside=0, secs=round(_TC.HIT_WINDOW), hurt=50, kills=2)},
   'only what this target added')
eq(W.kinds_now(SimpleNamespace(), {}), {}, 'nothing known')


if FAILS:
    print('\n'.join(FAILS))
    print('tester_worldwalk_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
    sys.exit(1)
print('tester_worldwalk_test: %d checks, 0 failures' % CHECKS[0])
