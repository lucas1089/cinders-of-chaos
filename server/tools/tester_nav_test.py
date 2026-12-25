#!/usr/bin/env python3
"""python3 -I server/tools/tester_nav_test.py : tester_nav.py on a synthetic map (no map data needed).

The map: floor 7 has a west and an east room cut by a wall; the east room has a closed door in it; a ladder in the west room
climbs to floor 6, a corridor there leads east to a stair down into the east room; a hole in the west room drops into a
dead pocket of floor 8 (no way back) and a teleport in the pocket leads back. The planner finds the ladder way, never the
pocket, leaves out a blacklisted way, keeps to the cost; astar walks each leg; the door is walkable at a cost; the door cascade,
NPC anchors and reservations, the noise and lanes, the route CSV and its validator, the valves, the trip with a way that did not
move the bot, the cache round trip and the offline gate.
"""
import os, sys, tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_dead_holes as CD  # noqa: E402
import tester_nav as N  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


GRASS, WALL, HOLE, LADDER, STAIR, DOOR, CRATE, TP = 100, 300, 383, 1386, 459, 1209, 1739, 1387
NAMES = {GRASS: 'grass', WALL: 'stone wall', HOLE: 'hole', LADDER: 'ladder', STAIR: 'stairs', DOOR: 'closed door',
         CRATE: 'crate', TP: 'magic forcefield'}
KINDS = N.NavKinds({GRASS, HOLE, STAIR}, {WALL, DOOR, CRATE}, {HOLE: {'down'}, STAIR: {'down'}}, NAMES,
                   doors={DOOR}, usable={CRATE}, teleports={TP})


def build():
    t = {}

    def room(x0, y0, x1, y1, z):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                t[(x, y, z)] = [GRASS]
    room(0, 0, 9, 9, 7)        # west room
    room(11, 0, 20, 9, 7)      # east room
    for y in range(0, 10):
        t[(10, y, 7)] = [GRASS, WALL]
    t[(15, 5, 7)] = [GRASS, DOOR]     # a closed door inside the east room
    t[(16, 5, 7)] = [GRASS, CRATE]
    t[(2, 2, 7)] = [GRASS, LADDER]    # ladder up from the west room
    room(1, 1, 20, 3, 6)              # corridor on floor 6
    t[(19, 2, 6)] = [STAIR]           # stair down into the east room (lands at 19,2,7)
    t[(5, 8, 7)] = [HOLE]             # hole into the dead pocket
    room(4, 7, 6, 9, 8)
    t[(6, 9, 8)] = [GRASS, TP]
    return t


def main():
    tiles = build()
    world = CD.World(tiles)
    nav = N.NavMap.build(KINDS, world, list(tiles), teleports=[((6, 9, 8), TP, (1, 1, 7))])
    W, E = (1, 5, 7), (18, 7, 7)
    check(nav.walkable(W) and nav.walkable(E), 'rooms walkable')
    check(nav.comp(W) != nav.comp(E), 'the wall cuts the rooms: %s %s' % (nav.comp(W), nav.comp(E)))
    check(not nav.walkable((10, 4, 7)), 'the wall is no place to stand')
    check(nav.is_door((15, 5, 7)) and nav.walkable((15, 5, 7)), 'a closed door is walkable, marked as a door')
    kinds = sorted(p.kind for p in nav.portals)
    check(kinds == ['step', 'step', 'teleport', 'use'], 'ways: %s' % kinds)

    legs = N.plan(nav, W, E)
    check(legs is not None, 'a way west to east')
    ports = [x for k, x in legs or [] if k == 'portal']
    check([p.kind for p in ports] == ['use', 'step'], 'by the ladder and the stair: %s' % [p.kind for p in ports])
    check(legs and legs[-1] == ('walk', E), 'the last leg ends at the goal')
    pos = W
    for k, x in legs or []:
        if k == 'walk':
            path = N.astar(nav, pos, x)
            check(path is not None and path[0] == pos and path[-1] == x, 'leg %s -> %s walks' % (pos, x))
            pos = x
        else:
            pos = x.land
    # the pocket: a goal there is reached by the hole, and the way back is the teleport
    pk = (5, 8, 8)
    lp = N.plan(nav, W, pk)
    check(lp and [x.kind for k, x in lp if k == 'portal'] == ['step'], 'into the pocket by the hole')
    back = N.plan(nav, pk, W)
    check(back and [x.kind for k, x in back if k == 'portal'] == ['teleport'], 'out of the pocket by the teleport')
    # blacklist: the ladder left out, no way east (the pocket's teleport only leads back west)
    ladder = next(p for p in nav.portals if p.kind == 'use')
    bl = N.Blacklist(ttl=600)
    bl.mark(ladder.pid, 0.0)
    check(N.plan(nav, W, E, bl.active(1.0)) is None, 'with the ladder blacklisted there is no way east')
    check(not bl.active(601.0), 'the blacklist runs out after 10 minutes')
    check(N.plan(nav, W, (10, 4, 7)) is None, 'no plan to a wall')

    # door cascade
    steps = N.door_steps(nav, (14, 5, 7), [(15, 5, 7), (16, 5, 7)])
    check(steps and steps[0] == ('door', (15, 5, 7)), 'the door on the next tile first: %s' % steps)
    steps = N.door_steps(nav, (17, 4, 7), [(16, 5, 7)])
    check(steps[0] == ('use', (16, 5, 7)) and ('door', (16, 5, 7)) not in steps, 'a blocker is used: %s' % steps)
    steps = N.door_steps(nav, (12, 5, 7), [(13, 5, 7), (14, 5, 7), (15, 5, 7)])
    check(('walk_door', (15, 5, 7)) in steps, 'the closed door further on the path: %s' % steps)
    # door cost: a path round the door when it is short
    p = N.astar(nav, (14, 5, 7), (17, 5, 7))
    check(p is not None and (15, 5, 7) not in p, 'walks round a door when the way round is short')

    # NPC anchors and reservations
    npc = (13, 1, 7)
    a = N.anchors(nav, npc, origin=(18, 8, 7))
    check(0 < len(a) <= 6 and all(N.cheb(q, npc) <= 3 and q[2] == 7 for q in a), 'anchors near the NPC: %s' % a)
    check(all(nav.comp(q) == nav.comp(E) for q in a), 'anchors on the bot side of the wall')
    res = N.Reservations(ttl=20)
    t1, t2 = res.pick('a', a, 0.0), res.pick('b', a, 0.0)
    check(t1 != t2, 'two bots take two anchor tiles')
    check(res.pick('c', a[:1], 30.0) == a[0], 'a hold runs out')

    # noise and lanes
    check(all(0 <= N.tile_noise(s, 1, 2, 7) <= N.NOISE_MAX for s in range(50)), 'noise 0..7')
    check(N.tile_noise(3, 1, 2, 7) == N.tile_noise(3, 1, 2, 7), 'noise the same for one seed')
    paths = {tuple(N.astar(nav, (11, 9, 7), (20, 0, 7), seed=s)) for s in range(8)}
    check(len(paths) > 1, 'bots of other seeds take other lanes (%d paths)' % len(paths))
    check([N.lane(i) for i in range(3)] == [-1, 0, 1], 'three lanes')
    check(len({N.patrol_start(10, s) for s in range(30)}) > 3, 'patrols start at different waypoints')

    # routes
    d = tempfile.mkdtemp()
    good = os.path.join(d, 'good.csv')
    with open(good, 'w') as f:
        f.write('route,seq,kind,x,y,z,arg\n'
                'east_trip,1,walk,1,5,7,\neast_trip,2,portal,2,2,7,\neast_trip,3,walk,18,7,7,\n'
                'east_trip,4,npc,13,1,7,Ilsa\neast_trip,5,wait,18,8,7,5\n')
    probs = N.validate(N.load_routes(good), nav)
    check(not probs, 'a good route passes: %s' % probs)
    bad = os.path.join(d, 'bad.csv')
    with open(bad, 'w') as f:
        f.write('route,seq,kind,x,y,z,arg\n'
                'Bad Name,1,walk,1,5,7,\nr2,1,fly,1,5,7,\nr2,1,walk,10,4,7,\nr3,1,npc,13,1,7,\nr4,1,wait,1,5,7,soon\n'
                'r5,1,walk,1,5,7,\nr5,2,walk,5,8,8,\nr5,3,walk,1,5,7,\n')
    probs = N.validate(N.load_routes(bad), nav)
    text = ' | '.join(probs)
    for want in ('route name', "kind 'fly'", 'seq missing or repeated', 'no tile a bot stands on', 'npc needs',
                 'wait needs seconds'):
        check(want in text, 'validator says %r: %s' % (want, text))
    check(not N.validate(N.load_routes(good)), 'without a map only the rows are checked')

    # valves and the trip
    v = N.Valve(30, 0.0)
    check(not v.over(30.0) and v.over(30.5), 'the waypoint valve opens after 30 s')
    stats = N.NavStats()
    trip = N.Trip(nav, W, E, N.Blacklist(), stats, 0.0)
    leg = trip.next_leg(W, 1.0)
    check(leg[0] == 'walk', 'the first leg walks to the ladder: %s' % (leg,))
    leg = trip.next_leg(leg[1], 2.0)
    check(leg[0] == 'portal' and leg[1].kind == 'use', 'then the ladder')
    # the ladder did not move the bot: blacklisted, replanned, no way left
    leg = trip.next_leg(W, 3.0)
    check(stats.n['portal_fail'] == 1 and stats.n['replans'] >= 1, 'a way that did not move the bot is counted: %s' % stats.n)
    check(leg == ('stuck', 'no way'), 'no way left after the blacklist: %s' % (leg,))
    trip = N.Trip(nav, W, E, N.Blacklist(), N.NavStats(), 0.0)
    check(trip.next_leg(W, 1000.0) == ('stuck', 'travel'), 'the travel valve stops a trip after 15 minutes')
    trip = N.Trip(nav, W, W, N.Blacklist(), N.NavStats(), 0.0)
    check(trip.next_leg(W, 1.0) is None, 'at the goal: arrived')
    # walk_to_plain stops beside the goal. A trip must not issue the same final leg 40 times.
    trip = N.Trip(nav, W, E, N.Blacklist(), N.NavStats(), 0.0)
    trip.legs = [('walk', E)]
    check(trip.next_leg((17, 7, 7), 1.0) is None, 'the final leg accepts an adjacent tile in the destination region')
    trip = N.Trip(nav, W, E, N.Blacklist(), N.NavStats(), 0.0)
    trip.legs = [('walk', E)]
    check(trip.next_leg((17, 7, 6), 1.0) == ('walk', E), 'a different floor cannot complete the trip')
    check(trip.next_leg((16, 7, 7), 2.0) == ('walk', E), 'two tiles still require walking')
    hb = stats.heartbeat(5.0, goal='east', leg='walk')
    check(hb['nav']['portals'] == 1 and hb['goal'] == 'east', 'heartbeat carries the counters')

    # cache
    cpath = os.path.join(d, 'nav.gz')
    nav.save(cpath, [['m', 1, 2]])
    n2 = N.NavMap.load(cpath, [['m', 1, 2]])
    check(n2 is not None and n2.comps == nav.comps and len(n2.portals) == len(nav.portals), 'cache round trip')
    check(n2 and N.plan(n2, W, E) is not None and n2.is_door((15, 5, 7)), 'the cached map plans and knows doors')
    check(N.NavMap.load(cpath, [['m', 1, 3]]) is None, 'a cache of another map time is not used')

    # blocks, not one dense box (live run 50864702823: one box over the base world's floors took 9.3 GB)
    far = {(x, y, 7): [GRASS] for x in range(0, 5) for y in range(0, 5)}
    far.update({(x, y, 7): [GRASS] for x in range(20000, 20005) for y in range(30000, 30005)})
    far[(20005, 30005, 7)] = [GRASS, WALL]
    far[(4, 4, 7)] = [GRASS, TP]
    fnav = N.NavMap.build(KINDS, CD.World(far), list(far), teleports=[((4, 4, 7), TP, (20001, 30001, 7))])
    cells = sum(f.w * f.h for fs in fnav.floors.values() for f in fs)
    check(len(fnav.floors[7]) == 2 and cells <= 50, 'two far rooms are two small blocks: %d cells' % cells)
    check(fnav.walkable((2, 2, 7)) and fnav.walkable((20004, 30004, 7)) and not fnav.walkable((10000, 15000, 7)), 'both rooms walkable, the void not')
    check(fnav.comp((2, 2, 7)) != fnav.comp((20002, 30002, 7)) and fnav.comps == 2, 'each block its own region')
    fpath = os.path.join(d, 'far.gz')
    fnav.save(fpath, [['far']])
    f2 = N.NavMap.load(fpath, [['far']])
    check(f2 is not None and f2.comp((20002, 30002, 7)) == fnav.comp((20002, 30002, 7)) and len(f2.floors[7]) == 2, 'blocks survive the cache')
    flegs = N.plan(fnav, (1, 1, 7), (20003, 30003, 7))
    check(flegs is not None and [x.kind for k, x in flegs if k == 'portal'] == ['teleport'], 'a plan between far blocks: %s' % flegs)
    check(N.split_blocks([]) == [], 'no points, no block')
    import gzip, json
    v1 = os.path.join(d, 'v1.gz')
    with gzip.open(v1, 'wb') as out:
        head = json.dumps({'v': 1, 'key': [['far']], 'comps': 2, 'portals': [], 'floors': {'7': [0, 0, 5, 5, []]}}).encode()
        out.write(b'%d\n' % len(head) + head + bytes(100))
    check(N.NavMap.load(v1, [['far']]) is None, 'a cache of version 1 is not used')
    check(N.split_blocks([(0, 0, 7), (16, 0, 7), (40, 0, 7), (40, 20, 7)]) and
          sorted(len(g) for g in N.split_blocks([(0, 0, 7), (16, 0, 7), (40, 0, 7), (40, 20, 7)])) == [1, 1, 2], 'a band over 16 empty tiles cuts a block')

    # the capped build (live run 50864702823: the base world's build OOM-killed the run on a 16 GB runner)
    mi = os.path.join(d, 'meminfo')
    with open(mi, 'w') as f:
        f.write('MemTotal:       16384000 kB\nMemAvailable:    8192000 kB\n')
    check(N.mem_available_mb(mi) == 8000 and N.mem_available_mb(os.path.join(d, 'none')) is None, 'MemAvailable read in MB')
    check(N.nav_cap_mb(8000) == 4000 and N.nav_cap_mb(100) == N.NAV_MEM_MIN_MB and N.nav_cap_mb(None) is None, 'the cap: half the free memory')
    keep = N.mem_available_mb
    N.mem_available_mb = lambda path='': 2048
    hit_map, hit_cache = os.path.join(d, 'hit.otbm'), os.path.join(d, 'hit.nav.gz')
    fnav.save(hit_cache, N.map_key(hit_map, os.path.join(d, 'items.otb'), os.path.join(d, 'items.xml')))
    try:
        hit = N.build_capped(hit_map, d, hit_cache)   # no map file: a child would fail, the current cache is read first
        check(hit is not None and hit.comps == fnav.comps, 'a current cache is read with no child')
    except RuntimeError as e:
        check(False, 'build_capped spawned a child for a current cache: %s' % e)
    try:
        N.build_capped(os.path.join(d, 'no.otbm'), d, os.path.join(d, 'no.nav.gz'))
        check(False, 'a child that built no map raises')
    except RuntimeError as e:
        check('MB cap' in str(e), 'the capped build names its cap: %s' % e)
    finally:
        N.mem_available_mb = keep
    try:
        import resource  # noqa: F401
        import subprocess
        p = subprocess.run([sys.executable, '-I', '-c', 'import sys; sys.path.insert(0, %r); import tester_nav as N; N.set_mem_cap(512); '
                            'bytearray(1 << 31)' % HERE], capture_output=True, text=True)
        check(p.returncode != 0 and 'MemoryError' in p.stderr, 'past the cap an allocation is a MemoryError: %s' % p.stderr[-200:])
        p = subprocess.run([sys.executable, '-I', '-c', 'import sys, resource; sys.path.insert(0, %r); import tester_nav as N; '
                            'resource.setrlimit(resource.RLIMIT_DATA, (1 << 30, 1 << 30)); N.set_mem_cap(4096); '
                            'print(resource.getrlimit(resource.RLIMIT_DATA))' % HERE], capture_output=True, text=True)
        check(p.returncode == 0 and str(1 << 30) in p.stdout, 'the cap never goes above a hard limit already set: %s %s' % (p.stdout, p.stderr[-200:]))
    except ImportError:   # Windows: build_capped reads the map in the process
        testskip.skip('the resource module', 'the memory cap')

    # NavMap.from_map (the base world, live run 50880851331): the same blocks, regions and ways as build() from the arrays of a map
    import numpy as np
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'map'))
    import otbm
    mt = dict(tiles)
    mt[(3, 3, 9)] = []                   # a tile with no item
    mt[(4, 3, 9)] = [WALL, GRASS]        # no ground first
    mt[(5, 3, 9)] = [GRASS, HOLE]        # a way
    for x in range(40, 44):              # a block past the gap on the same floor
        mt[(x, 5, 9)] = [GRASS]
    mt[(41, 5, 9)] = [GRASS, DOOR, TP]   # a door before the way
    mt[(42, 5, 9)] = [GRASS, LADDER]
    keys = sorted(mt)
    cnt = np.array([len(mt[k]) for k in keys], np.uint16)
    arr = dict(x=np.array([k[0] for k in keys], np.uint16), y=np.array([k[1] for k in keys], np.uint16),
               z=np.array([k[2] for k in keys], np.uint8), flags=np.zeros(len(keys), np.uint32), house=np.zeros(len(keys), np.uint32),
               off=(np.cumsum(cnt.astype(np.int64)) - cnt).astype(np.uint32), cnt=cnt)
    m = otbm.Map(arr, np.array([i for k in keys for i in mt[k]], np.uint16), [], {})
    tps = [((6, 9, 8), TP, (1, 1, 7)), ((41, 5, 9), TP, (1, 1, 7))]

    def shape(nv):
        fl = [(z, f.x0, f.y0, f.w, f.h, sorted(f.door), list(f.lab)) for z in sorted(nv.floors) for f in nv.floors[z]]
        return fl, nv.comps, sorted(p.row() for p in nv.portals)
    want = shape(N.NavMap.build(KINDS, CD.World(mt), list(mt), tps))
    got = shape(N.NavMap.from_map(KINDS, m, tps))
    check(got == want, 'from_map builds what build() builds: %s / %s' % (got[1:], want[1:]))
    check(len(want[0]) >= 4 and want[2], 'the parity map has blocks past the gap and ways: %d blocks' % len(want[0]))
    check(sorted(map(sorted, ([(int(v),) for v in g] for g in N.split_blocks_idx(np.array([0, 1, 30]), np.array([0, 0, 0]))))) ==
          [[(0,), (1,)], [(2,)]], 'split_blocks_idx cuts at the gap')
    om = otbm.Map(arr, m.items, [], {})
    om._raw = ('raw',)
    otbm.drop_raw(om)
    check(om._raw is None, 'drop_raw frees the raw stream')

    # the gate
    cases = [('west_east', W, E, 'reach', 60.0), ('pocket_back', pk, W, 'reach', None),
             ('wall', W, (10, 4, 7), 'none', None)]
    fails = N.gate(nav, cases)
    check(not fails, 'the gate passes: %s' % fails)
    fails = N.gate(nav, [('tight', W, E, 'reach', 5.0), ('none_wrong', W, E, 'none', None)])
    check(len(fails) == 2, 'the gate fails a cost over the limit and an unexpected way: %s' % fails)

    print('tester_nav_test: %s' % ('OK' if not failed else '%d failure(s)' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
