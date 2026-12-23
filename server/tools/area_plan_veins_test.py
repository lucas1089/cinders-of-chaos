#!/usr/bin/env python3
"""Tests of the planner's veins and ring plateaus (O1054, server/README.md "Veins and ring plateaus (O1054)").

Plan field `veins` draws thin winding lines of the biome's walkable crack ground (lava cracks) from pool to pool on the
floor below; plan field `plateaus.pool` gives each plateau a lava pool on its top, a walkable ring round it. The example
examples/ember_crowns.json holds both: no QA error or warning, every walkable tile on every floor reached, every ground
contact in view with its border piece, the map tile audit and the look audit clean, a pool on each plateau with the
top's edge laid over it, the vein tiles walkable and near no pool, the same bytes twice. Without the fields every tile
is as before (a vein changes only its own tiles), a biome with no lava gets no pool, the schema refusals. Needs luajit
or lua5.3 (the generator).

usage: python3 -I server/tools/area_plan_veins_test.py
"""
import copy
import json
import os
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import area_plan_plateau as PL  # noqa: E402

checks = fails = 0


def ok(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print('FAIL', what)


EX = os.path.join(HERE, 'areaplan', 'examples')
cat = C.catalogue(False)
STAIRS = {3687, 3688}
CRACKS = 5815      # areagen_config.lua families.cracks
LAVA = 598         # families.lava, the first ground


def load(name):
    with open(os.path.join(EX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def bad(r):
    return [m for l, m in r['qa'] if l in ('ERROR', 'WARN')]


ec = load('ember_crowns')
ok(not C.errors(C.validate(ec, cat)), 'ember_crowns validates')
r = PC.compile_plan(ec)
ok(not bad(r), 'ember_crowns: no QA error or warning %s' % bad(r)[:3])
ox, oy, oz = r['origin']
tiles, walk = r['tiles'], r['walk']
edges = [e for l in r['links'] for e in l['edges']] + [(t['at'], t['to']) for t in r['teleports']] + r['plateau_edges']
dist = C.tile_reach(walk, r['arrival'], (), edges)
out = [t for t in walk if t not in dist]
ok(not out, 'ember_crowns: every walkable tile reached (%d left, first %s)' % (len(out), sorted(out)[:1]))
bg = PL.border_gaps(r, STAIRS)
ok(not bg, 'ember_crowns: every ground contact in view has its border piece (%d without) %s' % (len(bg), bg[:3]))
try:
    import numpy  # noqa: F401
    import audit_map_plans as AMP
    import audit_map_tiles as AMT
    found = AMP.audit_plan(os.path.join(EX, 'ember_crowns.json'), log=lambda *_a: None)[1]
    codes = {c: found.count(c) for c in AMT.CODES if found.count(c)}
    ok(not codes, 'ember_crowns: the map tile audit is clean %s' % codes)
except ImportError:
    testskip.skip('numpy', 'the map tile audit')
import audit_plan_look as APL  # noqa: E402
ok(not APL.audit_plan(os.path.join(EX, 'ember_crowns.json'))[1], 'ember_crowns: the look audit is clean')

# ring plateaus: a pool on each top, walkable ring round it, the top's edge over it
recs = r['plateaus']
ok(len(recs) == 2 and all(rec.get('pool') for rec in recs), 'two ring plateaus, each with a pool')
for rec in recs:
    pool = set(rec['pool'])
    lab = 'plateau %s' % rec['id']
    ok(all(t[2] == oz - 1 for t in pool), '%s: the pool lies on the top, one floor up' % lab)
    ok(len(pool) >= 20, '%s: a pool of 20 tiles or more (%d)' % (lab, len(pool)))
    ok(not pool & walk, '%s: the pool blocks' % lab)
    ok(all(tiles[t]['ground'] == LAVA for t in pool), '%s: the pool is lava ground' % lab)
    edged = [t for t in pool if any((t[0] + dx, t[1] + dy, t[2]) in walk for dx, dy in PL.D8)]
    ok(edged and all(tiles[t]['items'] for t in edged), '%s: the top lays its edge over every pool tile by the ground' % lab)
    ring_walk = [t for lv in rec['levels'] for t in lv['walk']]
    ok(len(ring_walk) >= PL.MIN_TOP and all(t in dist for t in ring_walk), '%s: the ring round the pool is walked' % lab)
    ok(not [t for t in ring_walk if t in pool], '%s: no walkable tile in the pool' % lab)
ok([s for s in r['manifest']['stats']['plateaus'] if s.get('pool')] and
   all(s.get('pool') == len(rec['pool']) for s, rec in zip(r['manifest']['stats']['plateaus'], recs)),
   'the manifest counts each pool')

# veins: crack ground on walkable tiles of the floor below, never by a pool
plain = copy.deepcopy(ec)
plain.pop('veins')
rp = PC.compile_plan(plain)
vein = [t for t in tiles if t[2] == oz and tiles[t]['ground'] == CRACKS and rp['tiles'].get(t, {}).get('ground') != CRACKS]
ok(len(vein) >= 30, 'veins: 30 tiles of cracks or more (%d)' % len(vein))
ok(sum(1 for t in vein if t in walk) >= 0.85 * len(vein),
   'veins: walkable ground (a light, a rock or a cliff foot may stand on one, as on any floor) %d of %d'
   % (sum(1 for t in vein if t in walk), len(vein)))
pools0 = {t for t in tiles if t[2] == oz and tiles[t]['ground'] == LAVA}
ok(not [t for t in vein if any((t[0] + dx, t[1] + dy, t[2]) in pools0 for dx, dy in PL.D8)], 'veins: no vein tile by a pool')
moved = [t for t in tiles if t[2] == oz and rp['tiles'].get(t, {}).get('ground') != tiles[t]['ground'] and t not in vein]
ok(not moved, 'veins: only the vein tiles change ground (%d others, first %s)' % (len(moved), sorted(moved)[:2]))
again = PC.compile_plan(ec)
ok(again['otbm'] == r['otbm'], 'ember_crowns: the same bytes twice')

# off: no pool, no vein
nopool = copy.deepcopy(plain)
nopool['plateaus'].pop('pool')
rn = PC.compile_plan(nopool)
ok(rn['plateaus'] and not [rec for rec in rn['plateaus'] if rec.get('pool')], 'without pool: no pool on a plateau')
ok('pool' not in json.dumps(rn['manifest']['stats']['plateaus']), 'without pool: the manifest as before')
hh = load('highland_hunt')
hp = copy.deepcopy(hh)
hp['plateaus']['pool'] = True
rh = PC.compile_plan(hp)
ok(rh['plateaus'] and not [rec for rec in rh['plateaus'] if rec.get('pool')], 'a forest has no lava: no pool')
hv = copy.deepcopy(hh)
hv['veins'] = {'width': 1}
ok(PC.compile_plan(hv)['otbm'] == PC.compile_plan(hh)['otbm'], 'a forest has no crack family: no vein, the same bytes')

# the lava cave example: veins between its pools
lc = load('lava_cave')
lv_ = copy.deepcopy(lc)
lv_['veins'] = {'width': 2, 'reach': 60}
ok(not C.errors(C.validate(lv_, cat)), 'lava_cave with veins validates')
rl, rl0 = PC.compile_plan(lv_), PC.compile_plan(lc)
diff = [t for t in rl['tiles'] if rl0['tiles'].get(t, {}).get('ground') != rl['tiles'][t]['ground']]
ok(diff and all(rl['tiles'][t]['ground'] == CRACKS for t in diff), 'lava_cave: the veins change only their own tiles (%d)' % len(diff))
ok(not (set(m for l, m in rl['qa'] if l == 'ERROR') - set(m for l, m in rl0['qa'] if l == 'ERROR')), 'lava_cave: no new QA error')

for field, val in (('veins', {'width': 3}), ('veins', {'reach': 5}), ('veins', {'width': 1, 'family': 'x'})):
    b = copy.deepcopy(lc)
    b[field] = val
    ok(C.errors(C.validate(b, cat)), '%s %s refused' % (field, val))
b = copy.deepcopy(ec)
b['plateaus']['pool'] = 'yes'
ok(C.errors(C.validate(b, cat)), 'plateaus.pool not a boolean refused')

print('area_plan_veins_test: %d checks, %d failures' % (checks, fails))
sys.exit(1 if fails else 0)
