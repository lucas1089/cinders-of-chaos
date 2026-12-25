#!/usr/bin/env python3
"""Tests of tester_worldroute.py (O988, server/README.md "Routes of the world walk (O988)"): the A* route over a plain grid round
a wall, through a closed door, down a hole and up a ladder; no way; the waypoints; items.xml floorchange down read; the load
refusals (no map: None, the reason logged).

Run: python3 -I server/tools/tester_worldroute_test.py (standard library only)."""
import os
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tester_worldroute as R  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


def steps_ok(path, router):
    """each step one tile on a floor (walkable or a door) or a floor change the router knows"""
    for a, b in zip(path, path[1:]):
        if a[2] == b[2]:
            if R.cheb(a, b) != 1 or not (router.walkable(b) or b in router.doors):
                return False
        elif b not in router.jumps.get(a, ()):
            return False
    return True


# a field 0..30 x 0..10 cut by a wall at x 15 with one gap at y 10
walk = {(x, y, 7) for x in range(31) for y in range(11) if x != 15 or y == 10}
r = R.Router.from_grid(walk)
p = r.route((1, 1, 7), (29, 1, 7))
ok(p is not None and p[0] == (1, 1, 7), 'a route round the wall')
ok(steps_ok(p, r), 'every step of it is one walkable tile')
ok((15, 10, 7) in p, 'it goes through the gap')
ok(R.cheb(p[-1], (29, 1, 7)) <= 1, 'it ends within one tile of the goal')
ok(R.cheb(r.route((1, 1, 7), (29, 1, 7), near=0)[-1], (29, 1, 7)) <= 1, 'near 0 counts as one (a goal is often a counter)')
# no gap: no way
walk2 = {(x, y, 7) for x in range(31) for y in range(11) if x != 15}
eq(R.Router.from_grid(walk2).route((1, 1, 7), (29, 1, 7)), None, 'a wall with no gap: no way')
# the same wall with a closed door
doors = {(15, 5, 7): (1213, 1)}
r3 = R.Router.from_grid(walk2, (), doors)
p3 = r3.route((1, 1, 7), (29, 1, 7))
ok(p3 is not None and (15, 5, 7) in p3, 'a closed door joins the two sides')
eq(r3.door((15, 5, 7)), (1213, 1), 'the door is known by its tile')
wp = R.waypoints(p3, leg=10, doors=doors)
k = wp.index((15, 5, 7))
ok(k > 0 and R.cheb(wp[k - 1], (15, 5, 7)) == 1, 'the waypoint before the door is beside it')
eq(wp[-1], p3[-1], 'the last waypoint is the end of the route')
ok(all(R.cheb(a, b) <= 10 for a, b in zip([p3[0]] + wp, wp) if a[2] == b[2]), 'waypoints at most LEG apart')
# floors: a hole at (5, 5, 7) down to floor 8, a ladder at (20, 5, 8) up to floor 7 beyond a wall
up = {(x, y, 7) for x in range(31) for y in range(11) if x != 15}
cave = {(x, y, 8) for x in range(3, 23) for y in range(3, 8)}
changes = [((5, 5, 7), 'down'), ((20, 5, 8), 'up')]
walk4 = (up | cave) - {(5, 5, 7), (20, 5, 8)}
r4 = R.Router.from_grid(walk4, changes)
p4 = r4.route((1, 1, 7), (25, 1, 7))
ok(p4 is not None and any(q[2] == 8 for q in p4), 'down the hole, through the cave, up the ladder')
ok(steps_ok(p4, r4), 'every floor change of it is a known jump')
wp4 = R.waypoints(p4)
ch = [i for i in range(1, len(p4)) if p4[i][2] != p4[i - 1][2]]
eq(len(ch), 2, 'two floor changes')
for i in ch:
    ok(p4[i - 1] in wp4 and p4[i] in wp4, 'the tiles on both sides of a floor change are waypoints')
ok(r4.route((1, 1, 7), (25, 1, 8)) is None, 'a goal on a floor with no tile there: no way')
eq(R.waypoints([]), [], 'no path: no waypoints')
eq(R.waypoints([(1, 1, 7)]), [(1, 1, 7)], 'one tile: itself')
# a start on a floor change (the bot just took it) uses the tiles round it
eq(r4.route((5, 5, 7), (2, 5, 7))[0] != (5, 5, 7), True, 'a start on no walkable tile begins beside it')

# O991: the engine's own search (Map::getPathMatching). Live run 48937350021: routes planned, the 10 tile legs "no path"
field = {(x, y, 7) for x in range(60) for y in range(60)}
fw = field.__contains__
eq(R.engine_path(fw, (5, 30, 7), (15, 30, 7), 1, 0), None, 'search distance 0: a 10 tile leg on open ground is no path (100 closed nodes)')
ok(R.engine_path(fw, (5, 30, 7), (11, 30, 7), 1, 0) is not None, 'search distance 0: a 6 tile leg is found')
e = R.engine_path(fw, (5, 30, 7), (15, 30, 7), 1, R.search_dist((5, 30, 7), (15, 30, 7)))
ok(e is not None and R.cheb(e[-1], (15, 30, 7)) <= 1, 'with the helper\'s search distance the 10 tile leg is found')
ok(all(R.cheb(a, b) == 1 for a, b in zip([(5, 30, 7)] + e, e)), 'the engine path is one tile a step')
eq(R.search_dist((5, 30, 7), (15, 30, 7)), 18, 'search distance: the leg + 8 (H.searchDist of the helper)')
ed = R.engine_path(fw, (5, 5, 7), (15, 15, 7), 1, R.search_dist((5, 5, 7), (15, 15, 7)))
ok(ed is not None and all(a[0] == b[0] or a[1] == b[1] for a, b in zip([(5, 5, 7)] + ed, ed)),
   'a diagonal leg walks in straight steps (a diagonal step costs 25, two straight 20)')
eq(R.engine_path(fw, (5, 30, 7), (6, 30, 7), 1, 0), [], 'a goal in range at the start: an empty path')
wall_ = {(x, y, 7) for x in range(40) for y in range(20) if not (x == 20 and y < 18)}
ok(R.engine_path(wall_.__contains__, (17, 5, 7), (23, 5, 7), 1, R.search_dist((17, 5, 7), (23, 5, 7))) is not None,
   'round the end of a wall inside the search box')
eq(R.engine_path(wall_.__contains__, (17, 5, 7), (23, 5, 7), 1, 6), None, 'a box too small for the detour: no path')
diag = [(5 + i, 5 + i, 7) for i in range(31)]
lg = R.legs(diag, fw)
eq(lg[-1], diag[-1], 'legs: the last waypoint is the end of the route')
prev, bad = diag[0], 0
for w in lg:
    if R.engine_path(fw, prev, w, 1, R.search_dist(prev, w)) is None:
        bad += 1
    prev = w
eq(bad, 0, 'legs: every leg of a long diagonal is one the engine finds')
ok(len(lg) > len(R.waypoints(diag)), 'legs: a diagonal is cut shorter than LEG')
lg3 = R.legs(p3, r3.walkable, doors)
k3 = lg3.index((15, 5, 7))
ok(R.cheb(lg3[k3 - 1], (15, 5, 7)) == 1, 'legs: the waypoint before a door is beside it')
lg4 = R.legs(p4, r4.walkable)
for i in ch:
    ok(p4[i - 1] in lg4 and p4[i] in lg4, 'legs: both sides of a floor change are waypoints')
eq(R.legs([], fw), [], 'legs: no path, no waypoints')

# items.xml floorchange down
tmp = tempfile.mkdtemp()
xml = os.path.join(tmp, 'items.xml')
with open(xml, 'w', encoding='latin-1') as f:
    f.write('<items>\n<item id="100" name="stone"/>\n<item id="8972" name="large hole">\n'
            '\t<attribute key="floorchange" value="down"/>\n</item>\n<item fromid="200" toid="202" name="rift">\n'
            '\t<attribute key="floorchange" value="down"/>\n</item>\n<item id="300" name="stairs">\n'
            '\t<attribute key="floorchange" value="north"/>\n</item>\n</items>\n')
eq(R.xml_floor_down(xml), {8972, 200, 201, 202}, 'the down ids of items.xml (a range too, not north)')
logged = []
eq(R.Router.load(tmp, 'nowhere', log=logged.append), None, 'no map: no router')
ok(logged and 'no map routes' in logged[0], 'the reason goes to the log (%s)' % logged)

# O1007: tiles found taken in game (live run 49094677243: the pocket south of an NPC in the Ostenvale plaza)
walk5 = {(x, y, 7) for x in range(13) for y in range(7) if x != 6 or y in (0, 3)}
r5 = R.Router.from_grid(walk5)
ok((6, 3, 7) in r5.route((5, 3, 7), (10, 3, 7)), 'the short way goes by the low gap')
p5 = r5.route((5, 3, 7), (10, 3, 7), avoid={(6, 3, 7)})
ok(p5 is not None and (6, 3, 7) not in p5 and (6, 0, 7) in p5, 'an avoided tile: the route takes the other gap')
eq(r5.route((5, 3, 7), (10, 3, 7), avoid={(6, 3, 7), (6, 0, 7)}), None, 'both gaps taken: no way')
lg5 = R.legs(p5, r5.walkable, avoid={(6, 3, 7)})
for a, b in zip([p5[0]] + lg5, lg5):
    ep = R.engine_path(r5.walkable, a, b, 1, R.search_dist(a, b))
    ok(ep is not None and (6, 3, 7) not in ep, 'legs: the engine path of %s -> %s does not cross the taken tile' % (a, b))
ok(len(R.legs(p5, r5.walkable)) < len(lg5), 'without avoid the engine would cut back through the taken gap')

# O1011: a leg the engine finds only with its last nodes (live run 49163868206: 42012,40867 -> 42020,40858 needed all 512 here and
# the engine gave up live, twice) is no leg; legs keeps every leg within LEG_NODES
a11, b11 = (20, 40, 7), (28, 33, 7)
ok(R.engine_path(fw, a11, b11, 1, R.search_dist(a11, b11)) is not None, 'the 8 x 7 diagonal is found within the engine\'s 512 nodes')
eq(R.engine_path(fw, a11, b11, 1, R.search_dist(a11, b11), nodes_max=R.LEG_NODES), None, '... not within LEG_NODES')
ok(R.LEG_NODES < R.ENGINE_NODES, 'LEG_NODES is a margin under the engine\'s limit')
p11 = [(20 + i, 40 - i, 7) for i in range(0, 8)] + [(28, 33, 7)]
lg11 = R.legs(p11, fw)
ok(lg11[0] != (28, 33, 7) and lg11[-1] == (28, 33, 7), 'legs: the diagonal is cut (%s)' % lg11)
prev, bad = p11[0], 0
for w in lg11:
    if R.engine_path(fw, prev, w, 1, R.search_dist(prev, w), nodes_max=R.LEG_NODES) is None:
        bad += 1
    prev = w
eq(bad, 0, 'legs: every leg is found within LEG_NODES')

# Cross a block boundary. Two turns are possible, but only the upper
# road stays clear. The sole route must still work when both are busy.
roads = {(x, y, 7) for x in range(195, 316) for y in (0, 14)}
roads.update((x, y, 7) for y in range(15) for x in (195, 315))
start, goal = (195, 7, 7), (315, 7, 7)
r = R.Router.from_grid(roads)
direct = r.route(start, goal)
spawns = [(x, 0, 7) for x in range(240, 270)]
r.prefer_quiet_roads(spawns)
quiet = r.route(start, goal)
ok((255, 0, 7) in direct and (255, 14, 7) in quiet, 'take the quieter road')
ok(steps_ok(quiet, r) and R.cheb(quiet[-1], goal) <= 1, 'continuous steps to the same goal')
ok((255, 0, 7) in r.route(start, goal, avoid={(255, 14, 7)}), 'a pack cannot close the only road')
r.prefer_quiet_roads([(x, y, 8) for x, y, z in spawns])
eq(r.route(start, goal), direct, 'ignore other floors')
r.prefer_quiet_roads(spawns)
eq(r.route((240, 0, 7), (270, 0, 7)), R.Router.from_grid(roads).route((240, 0, 7), (270, 0, 7)), 'patrol stays direct')


# A camp on the shorter road used to cost less than the walk around it.
r.prefer_quiet_roads([(x, 0, 7) for x in range(250, 257)])
detour = r.route((195, 0, 7), (315, 0, 7))
ok((255, 14, 7) in detour and steps_ok(detour, r), 'a modest detour avoids a dense group on a long road')
ok((255, 0, 7) in r.route((195, 0, 7), (315, 0, 7), avoid={(255, 14, 7)}), 'a forced crossing remains possible')

# floor_change_kind: real TFS floor changes only, never ItemDB name guesses (e.g. decorative lava hole 389/8575/22571)
for lid in (389, 8575, 22571):
    eq(R.floor_change_kind(lid, 16785409, False, set()), None, 'decorative lava hole %d is no floor change' % lid)
eq(R.floor_change_kind(3687, 0, True, set()), 'up', 'stone stairs with xml floorchange -> up')
eq(R.floor_change_kind(8972, 0, True, {8972}), 'down', 'large hole with xml floorchange down -> down')
eq(R.floor_change_kind(1386, 67117056, False, set()), 'up', 'action ladder -> up')
eq(R.floor_change_kind(430, 0, False, set()), 'down', 'action sewer grate -> down')

# Diagonal squeeze penalty: prefer a slightly longer open corridor over a 1-sqm diagonal wall crack
sq_walk = {(x, y, 8) for x in range(10) for y in range(6) if x != 4}
sq_walk -= {(3, 2, 8), (5, 2, 8)}                    # block cardinal neighbors so (4, 2) is diagonal-only
sq_walk.update({(3, 1, 8), (4, 2, 8), (5, 3, 8)})   # diagonal crack across x=4 around y=2
sq_walk.add((4, 5, 8))                              # open corridor at y=5
r_sq = R.Router.from_grid(sq_walk)
p_sq = r_sq.route((2, 2, 8), (6, 2, 8))
ok(p_sq is not None and (4, 5, 8) in p_sq and (4, 2, 8) not in p_sq, 'prefer open corridor over diagonal wall crack')
sq_only = sq_walk - {(4, 5, 8)}
p_only = R.Router.from_grid(sq_only).route((2, 2, 8), (6, 2, 8))
ok(p_only is not None and (4, 2, 8) in p_only, 'still cross diagonal crack when it is the only way')

# Regression: Router._load() runs cleanly (no NameError on C) and ignores decorative lava holes while keeping stairs/grates/doors
try:
    import numpy as _np
except ImportError:
    _np = testskip.skip('numpy', 'the load of a map') and None

if _np is not None:
    import types as _types
    _tmp_srv = tempfile.mkdtemp()
    os.makedirs(os.path.join(_tmp_srv, 'data', 'items'))
    os.makedirs(os.path.join(_tmp_srv, 'data', 'world'))
    open(os.path.join(_tmp_srv, 'data', 'items', 'items.otb'), 'wb').close()
    open(os.path.join(_tmp_srv, 'data', 'world', 'testmap.otbm'), 'wb').close()
    with open(os.path.join(_tmp_srv, 'data', 'items', 'items.xml'), 'w', encoding='latin-1') as _f:
        _f.write('<items>\n<item id="8972" name="large hole"><attribute key="floorchange" value="down"/></item>\n</items>\n')

    _C = {'ground': 1, 'floorchg': 6, 'door': 7, 'other': 11}
    _GROUND, _LAVA_HOLE, _STAIRS, _GRATE, _DOOR = 100, 8575, 3687, 430, 1213

    class _FakeDB:
        def __init__(self, otb, xml=None):
            N = 65536
            self.flags = _np.zeros(N, _np.uint32)
            self.group = _np.zeros(N, _np.uint8)
            self.cls = _np.full(N, _C['other'], _np.uint8)
            self.floorchange = _np.zeros(N, bool)
            self.name = [''] * N
            self.order = _np.zeros(N, _np.uint8)
            self.cid = _np.zeros(N, _np.uint16)
            self.group[_GROUND] = 1
            self.cls[_GROUND] = _C['ground']
            self.flags[_LAVA_HOLE] = 16785409
            self.cls[_LAVA_HOLE] = _C['floorchg']
            self.name[_LAVA_HOLE] = 'lava hole'
            self.floorchange[_STAIRS] = True
            self.cls[_STAIRS] = _C['floorchg']
            self.name[_STAIRS] = 'stone stairs'
            self.cls[_GRATE] = _C['floorchg']
            self.name[_GRATE] = 'sewer grate'
            self.flags[_DOOR] = 1
            self.cls[_DOOR] = _C['door']
            self.name[_DOOR] = 'wooden door'
            self.cid[_DOOR] = 555

    _stacks = [
        # z=7: 3x3 walkable around (10,10) + grate at (14,10) + door at (12,10)
        (9, 10, 7, [_GROUND]), (10, 10, 7, [_GROUND]), (11, 10, 7, [_GROUND]),
        (12, 10, 7, [_GROUND, _DOOR]), (13, 10, 7, [_GROUND]), (14, 10, 7, [_GROUND, _GRATE]),
        (20, 10, 7, [_GROUND]),
        # z=8: decorative lava hole at (10,10) beside (9,10); real stairs at (20,10) beside (19,10); walkable below grate (14,10)
        (9, 10, 8, [_GROUND]), (10, 10, 8, [_GROUND, _LAVA_HOLE]),
        (14, 10, 8, [_GROUND]),
        (19, 10, 8, [_GROUND]), (20, 10, 8, [_GROUND, _STAIRS]),
    ]
    _xs, _ys, _zs, _offs, _cnts, _flat = [], [], [], [], [], []
    for _x, _y, _z, _st in _stacks:
        _xs.append(_x); _ys.append(_y); _zs.append(_z)
        _offs.append(len(_flat)); _cnts.append(len(_st)); _flat.extend(_st)

    class _FakeMap:
        tiles = {'x': _np.array(_xs), 'y': _np.array(_ys), 'z': _np.array(_zs),
                 'off': _np.array(_offs), 'cnt': _np.array(_cnts), 'house': _np.zeros(len(_stacks), _np.uint32)}
        items = _np.array(_flat, _np.uint16)

        def stack(self, i):
            o, c = _offs[i], _cnts[i]
            return self.items[o:o + c]

    _otbm_mod = _types.ModuleType('otbm')
    _otbm_mod.load_otbm = lambda _p: _FakeMap()
    _itemdb_mod = _types.ModuleType('itemdb')
    _itemdb_mod.C = _C
    _itemdb_mod.ItemDB = _FakeDB
    _saved = {k: sys.modules.get(k) for k in ('otbm', 'itemdb')}
    try:
        sys.modules['otbm'] = _otbm_mod
        sys.modules['itemdb'] = _itemdb_mod
        _lr = R.Router._load(_tmp_srv, 'testmap')
    finally:
        for _k, _v in _saved.items():
            if _v is None:
                sys.modules.pop(_k, None)
            else:
                sys.modules[_k] = _v

    ok(_lr is not None, 'Router._load succeeds without NameError')
    ok((10, 10, 7) not in _lr.jumps.get((9, 10, 8), ()), 'decorative lava hole 8575 creates no jump to z=7')
    ok((20, 10, 7) in _lr.jumps.get((19, 10, 8), ()), 'real stone stairs 3687 creates jump up to z=7')
    ok((14, 10, 8) in _lr.jumps.get((13, 10, 7), ()), 'real sewer grate 430 creates jump down to z=8')
    eq(_lr.door((12, 10, 7)), (555, 1), 'closed door is registered in router.doors')

if FAILS:
    print('\n'.join(FAILS))
    print('tester_worldroute_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
    sys.exit(1)
print('tester_worldroute_test: %d checks, 0 failures' % CHECKS[0])
