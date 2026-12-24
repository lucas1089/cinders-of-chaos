#!/usr/bin/env python3
"""Tests of campaign_shape.py (O1110): the web of rooms of a campaign zone. No build, no map, a second or two.
Run: python3 -I server/tools/campaign_shape_test.py"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import area_plan_core as C    # noqa: E402
import campaign_shape as CS   # noqa: E402
import world_continent as WCN   # noqa: E402

checks = 0


def ok(cond, msg):
    global checks
    checks += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def reach(rooms, ways, start, without=None):
    seen, todo = {start}, [start]
    while todo:
        n = todo.pop()
        for a, b in ways:
            for p, q in ((a, b), (b, a)):
                if p == n and q not in seen and q != without:
                    seen.add(q)
                    todo.append(q)
    return seen


loops = 0
for kind in CS.SIZES:
    for seed in range(12):
        W, H = 200, 148 + 4 * (seed % 14)
        box = (CS.EDGE, CS.EDGE, W - CS.EDGE, H - CS.EDGE)

        def one():
            rng = random.Random('%s-%d' % (kind, seed))
            camp = CS.side_spot(rng, 'w', 9, 9, box, (0.2, 0.8))
            boss = CS.side_spot(rng, 'e', 30, 30, box)
            fixed = dict(camp=camp, boss=boss)
            if kind == 'dungeon':
                fixed = {k: CS.snap(r, box) for k, r in fixed.items()}
            return CS.web(rng, box, kind, CS.middle(camp), CS.middle(boss), fixed, 'boss', ('camp',))
        rooms, ways = one()
        what = '%s seed %d' % (kind, seed)
        ok((rooms, ways) == one(), what + ': the same web twice')
        ok(8 <= len(rooms) <= C.MAX_ZONES_PER_FLOOR, what + ': %d rooms' % len(rooms))
        ok(all(r[0] >= box[0] and r[1] >= box[1] and r[0] + r[2] <= box[2] and r[1] + r[3] <= box[3] for r in rooms.values()),
           what + ': every room inside the box')
        rs = list(rooms.items())
        ok(all(CS.apart(a, b) for i, (_n, a) in enumerate(rs) for _m, b in rs[i + 1:]), what + ': the rooms stand apart')
        ok(reach(rooms, ways, 'camp') == set(rooms), what + ': every room reached from the camp')
        ok(sum('boss' in w for w in ways) == 1, what + ': one way into the boss room')
        ok(reach(rooms, ways, 'camp', 'boss') == set(rooms) - {'boss'}, what + ': no room behind the boss room')
        areas = sorted(r[2] * r[3] for n, r in rs if n not in ('camp', 'boss'))
        ok(areas[-1] >= 2 * areas[0], what + ': rooms of many sizes (%d to %d tiles)' % (areas[0], areas[-1]))
        loops += len(ways) - len(rooms) + 1
        if kind == 'dungeon':
            ok(all(CS.middle(r)[i] % CS.STEP == 0 for r in rooms.values() for i in (0, 1)), what + ': middles on the lattice')
ok(loops >= 36, 'loops to hunt round: %d in 36 webs' % loops)

# the noise of the land: no leading direction (before O1110 one wave led and the groves stood in slanted stripes)
import numpy as np   # noqa: E402
xs, ys = np.arange(40000, 40512), np.arange(42000, 42512)
for seed in range(3):
    f = WCN.noise_field(seed, xs, ys, 2.2)
    ok(np.array_equal(f, WCN.noise_field(seed, xs, ys, 2.2)), 'noise: the same field twice')
    ok(np.allclose(f[100:200, 50:90], WCN.noise_field(seed, xs[50:90], ys[100:200], 2.2)), 'noise: a window is a part of the field')
    ok(0.38 < f.std() < 0.54, 'noise: the spread the shares were set for (%.2f)' % f.std())
    p = np.abs(np.fft.fft2(f - f.mean())) ** 2
    ok(np.sort(p.ravel())[-2:].sum() < 0.25 * p.sum(), 'noise: no single wave leads')

# the stairs of a hunt of three floors never share a tile: the foot of one stair is no place for the next one down
import json   # noqa: E402
import world_campaign as WC   # noqa: E402
import world_gen as WG   # noqa: E402
spec = json.load(open(os.path.join(HERE, 'areaplan', 'world', 'examples', 'campaign_world.json'), encoding='utf-8'))
deep = [(c['theme'], z) for c in spec['campaign']['continents'] for a in c['acts'] for z in a['zones'] if z.get('floors', 1) > 2]
ok(deep, 'stairs: the campaign has hunts of three floors')
cat = C.catalogue(client_pair=116)
for theme, cz in deep:
    th = WG.THEMES[theme]
    biome, _ = WC.pick_biome(cz['biome'], cat, th, cz['id'])
    for seed in range(12):
        plan = WC.zone_plan(cz, (0, 0, 0, 0), 7, biome, cat['biomes'][biome]['kind'], seed, ['Snake', 'Spider'], 'n', 'e', (1, 1, 7),
                            th, random.Random(seed), None, spawn_target=25, band=[5, 12])
        try:
            links = C.layout(dict(plan, seed=seed), cat)['links']
        except C.LayoutError:
            continue
        ok(all(max(abs(a['x'] - b['x']), abs(a['y'] - b['y'])) >= 3 for a in links for b in links if b['floor'] == a['floor'] + 1),
           'stairs: %s, seed %d: no stair on the foot of another' % (cz['id'], seed))

# plan field `slivers`: rock of one or two tiles between two ways is opened, a plan without it keeps its tiles
_t, cz = next((t, z) for t, z in deep)
th = WG.THEMES[_t]
biome, _ = WC.pick_biome(cz['biome'], cat, th, cz['id'])
import area_plan_compile as AC   # noqa: E402
plan = WC.zone_plan(cz, (0, 0, 0, 0), 7, biome, cat['biomes'][biome]['kind'], 3, ['Snake', 'Spider'], 'n', 'e', (1, 1, 7), th,
                    random.Random(3), None, spawn_target=25, band=[5, 12])
plan['origin'] = {'x': 15000, 'y': 15000, 'z': 7}
ok(plan.get('slivers') is True, 'slivers: the campaign asks for it')


def thin(walk):
    """rock tiles with floor on both sides within two tiles, straight across"""
    return sum(1 for (x, y, z) in walk for dx, dy in ((1, 0), (0, 1))
               if (x + dx, y + dy, z) not in walk and (x + 2 * dx, y + 2 * dy, z) in walk)


with_, without = (AC.compile_plan(p, client_pair=116)['walk'] for p in (plan, {k_: v for k_, v in plan.items() if k_ != 'slivers'}))
ok(thin(with_) < thin(without), 'slivers: fewer walls one tile thick (%d, %d without)' % (thin(with_), thin(without)))

# the copies of an act: under it or beside, never over anything
lay = dict(conts=[dict(rect=(40000, 40000, 41000, 41000))], act_order=['a', 'b'],
           regions=None)
box_of = {'a': (40000, 40000, 40399, 40699), 'b': (40500, 40000, 40999, 40999)}
keep, WCN.act_region_box = WCN.act_region_box, lambda _lay, a: box_of[a]
try:
    got = WCN.copy_blocks(lay, lambda a: 8)
finally:
    WCN.act_region_box = keep
bl = [b for _x, _y, b in got.values()]
ok(len(bl) == 14, 'copies: seven more of each act')
ok(all(a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1] for i, a in enumerate(bl) for b in bl[i + 1:] + [(40000, 40000, 41000, 41000)]),
   'copies: none over another or the continent')
ok(max(b[3] for b in bl) < 41000 + 4 * 1100, 'copies: in columns, not one tall pile (%d)' % max(b[3] for b in bl))
print('campaign_shape_test: %d checks ok' % checks)
