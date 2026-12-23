#!/usr/bin/env python3
"""Tests of the planner's ridges and chasms (O1054, server/README.md "Ridges and chasms (O1054)").

Plan field `ridges` lays winding ridges of the stock mountain, one tile of rock with its rim, cut open every few tiles;
plan field `chasms` lays the water's rivers and lakes (O739) as black pits of the stock pitch black gap with the
mountain rim round them and plank bridges over them, never a ford. The example examples/cinderwake_canyon.json holds
both: no QA error or warning, every walkable tile reached, every ground contact in view with its border piece, the map
tile audit and the look audit clean, the same bytes twice. A ridge never cuts a region in two, its rock and its rim
block, it winds; a pit blocks, the floor lays its rim on it, a bridge crosses it. Without the fields every tile is as
before; the schema refusals. Needs luajit or lua5.3 (the generator).

usage: python3 -I server/tools/area_plan_ridges_test.py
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
MOUNTAIN = 919                     # areagen_config.lua families.mountain
GRAVEL = set(range(4468, 4480))    # pieces.gravel, the mountain rim
PIT = 9726                         # water.chasm.families.water_chasm
PLANKS = 405                       # water.chasm.families.water_chasmbridge
SHORE = set(range(36483, 36502))   # water.shore, the sand beach pieces
FORD = 36457                       # water.families.water_ford


def load(name):
    with open(os.path.join(EX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def bad(r):
    return [m for l, m in r['qa'] if l in ('ERROR', 'WARN')]


def ids(t):
    return {i for i, _a in t['items']}


cw = load('cinderwake_canyon')
ok(not C.errors(C.validate(cw, cat)), 'cinderwake_canyon validates')
r = PC.compile_plan(cw)
ok(not bad(r), 'cinderwake_canyon: no QA error or warning %s' % bad(r)[:3])
ox, oy, oz = r['origin']
tiles, walk = r['tiles'], r['walk']
edges = [e for l in r['links'] for e in l['edges']] + [(t['at'], t['to']) for t in r['teleports']]
dist = C.tile_reach(walk, r['arrival'], (), edges)
out = [t for t in walk if t not in dist]
ok(not out, 'cinderwake_canyon: every walkable tile reached (%d left, first %s)' % (len(out), sorted(out)[:1]))
bg = PL.border_gaps(r, STAIRS)
ok(not bg, 'cinderwake_canyon: every ground contact in view has its border piece (%d without) %s' % (len(bg), bg[:3]))
try:
    import numpy  # noqa: F401
    import audit_map_plans as AMP
    import audit_map_tiles as AMT
    found = AMP.audit_plan(os.path.join(EX, 'cinderwake_canyon.json'), log=lambda *_a: None)[1]
    codes = {c: found.count(c) for c in AMT.CODES if found.count(c)}
    ok(not codes, 'cinderwake_canyon: the map tile audit is clean %s' % codes)
except ImportError:
    testskip.skip('numpy', 'the map tile audit')
import audit_plan_look as APL  # noqa: E402
ok(not APL.audit_plan(os.path.join(EX, 'cinderwake_canyon.json'))[1], 'cinderwake_canyon: the look audit is clean')
again = PC.compile_plan(cw)
ok(again['otbm'] == r['otbm'], 'cinderwake_canyon: the same bytes twice')
st = r['manifest']['stats']

# chasms: black pits that block, the floor's rim on them, plank bridges, no ford, no shore
pits = {t for t, d in tiles.items() if d['ground'] == PIT}
ok(len(pits) >= 100, 'chasms: 100 pit tiles or more (%d)' % len(pits))
ok(st.get('chasms', {}).get('deep') == len(pits), 'chasms: the manifest counts the pit tiles')
ok(not pits & walk, 'chasms: a pit blocks')
planks = {t for t, d in tiles.items() if d['ground'] == PLANKS}
rimmed = [t for t in pits if any((t[0] + dx, t[1] + dy, t[2]) in walk - planks for dx, dy in PL.D8)]
ok(rimmed and all(ids(tiles[t]) & GRAVEL for t in rimmed), 'chasms: every pit tile by the floor (not a bridge) carries the rim')
ok(planks and planks <= walk and all(t in dist for t in planks), 'chasms: the plank bridges are walked (%d)' % len(planks))
ok(any(any((t[0] + dx, t[1] + dy, t[2]) in pits for dx, dy in PL.D8) for t in planks), 'chasms: a bridge lies over the pit')
ok(st['chasms']['bridges'] >= 1 and st['chasms']['fords'] == 0, 'chasms: a bridge, never a ford %s' % st['chasms'])
ok(not [t for t, d in tiles.items() if d['ground'] == FORD or ids(d) & SHORE], 'chasms: no ford ground, no shore piece')
ok('water' not in st, 'chasms: the manifest names chasms, not water')
spots = [(s['x'], s['y'], s['z']) for s in r['spawns']]
ok(not [t for t in spots if t in pits or t in planks], 'chasms: no spawn on a pit or a bridge')
ok([m for l, m in r['qa'] if l == 'INFO' and m.startswith('chokepoint: bridge')], 'chasms: QA names each bridge a chokepoint')

# ridges: the mountain on tiles that were floor, rock and rim block, it winds, no region cut in two
plain = copy.deepcopy(cw)
plain.pop('ridges')
rp = PC.compile_plan(plain)
rock = {t for t, d in tiles.items() if d['ground'] == MOUNTAIN and rp['tiles'].get(t, {}).get('ground') != MOUNTAIN}
rs = st.get('ridges', {})
ok(rs.get('ridges', 0) >= 3, 'ridges: three or more laid %s' % rs)
ok(len(rock) == rs.get('rock'), 'ridges: the manifest counts the rock tiles (%d, %s)' % (len(rock), rs.get('rock')))
ok(rs.get('gaps', 0) >= rs.get('ridges', 0), 'ridges: every ridge cut open at least once %s' % rs)
floor_g = {rp['tiles'][t]['ground'] for t in rp['walk']} - {PLANKS}
ok(rock and all(rp['tiles'][t]['ground'] in floor_g for t in rock), 'ridges: laid on the floor only (a tree may stand there without)')
ok(not rock & walk, 'ridges: the rock blocks')
rim = {(t[0] + dx, t[1] + dy, t[2]) for t in rock for dx, dy in PL.D8} - rock
ok(rim and all(ids(tiles[t]) & GRAVEL for t in rim if t in tiles), 'ridges: the rim lies on every tile beside the rock')
ok(not rim & walk, 'ridges: the rim blocks')
ok(not [t for t in rock if any((t[0] + dx, t[1] + dy, t[2]) in pits for dx in range(-3, 4) for dy in range(-3, 4))],
   'ridges: no ridge by a chasm')
runs = 0
for axis in (0, 1):
    lines = {}
    for t in rock:
        lines.setdefault(t[1 - axis], []).append(t[axis])
    for line in lines.values():
        line.sort()
        n = 1
        for a_, b_ in zip(line, line[1:]):
            n = n + 1 if b_ == a_ + 1 else 1
            runs = max(runs, n)
ok(runs <= 6, 'ridges: no straight line of rock over 6 tiles (%d)' % runs)

# off: the fields absent change nothing; ridges alone, chasms alone
both_off = copy.deepcopy(plain)
both_off.pop('chasms')
r0 = PC.compile_plan(both_off)
ok(not [t for t, d in r0['tiles'].items() if d['ground'] == PIT], 'without the fields: no pit')
ok('ridges' not in r0['manifest']['stats'] and 'chasms' not in r0['manifest']['stats'], 'without the fields: the manifest as before')
hh = load('highland_hunt')
ok(PC.compile_plan(hh)['otbm'] == PC.compile_plan(copy.deepcopy(hh))['otbm'], 'a held plan compiles the same')
ronly = copy.deepcopy(cw)
ronly.pop('chasms')
ro = PC.compile_plan(ronly)
ok(not bad(ro) and ro['manifest']['stats']['ridges']['ridges'] >= 1, 'ridges alone: laid, no QA error %s' % bad(ro)[:2])
ok(not [t for t, d in ro['tiles'].items() if d['ground'] == PIT], 'ridges alone: no pit')
lc = load('lava_cave')
lr = copy.deepcopy(lc)
lr['ridges'] = {'count': 2}
rl, rl0 = PC.compile_plan(lr), PC.compile_plan(lc)
ok(not (set(m for l, m in rl['qa'] if l == 'ERROR') - set(m for l, m in rl0['qa'] if l == 'ERROR')), 'lava_cave with ridges: no new QA error')
lrd = C.tile_reach(rl['walk'], rl['arrival'], (), [e for l in rl['links'] for e in l['edges']] + [(t['at'], t['to']) for t in rl['teleports']])
ok(not [t for t in rl['walk'] if t not in lrd], 'lava_cave with ridges: every walkable tile reached')

# refusals
for field, val in (('ridges', {'count': 9}), ('ridges', {'length': [30, 14]}), ('ridges', {'gap': [3, 6]}),
                   ('ridges', {'floor': 4}), ('ridges', {'turn': 50}), ('chasms', {'pits': [{'zone': 'nowhere'}]}),
                   ('chasms', {'rifts': [{'course': 'west-east', 'width': [5, 3]}]}), ('chasms', {'fords': 1})):
    b = copy.deepcopy(cw)
    b[field] = val
    ok(C.errors(C.validate(b, cat)), '%s %s refused' % (field, val))
b = copy.deepcopy(cw)
b['water'] = {'rivers': [{'course': 'west-east'}]}
ok(C.errors(C.validate(b, cat)), 'chasms and water in one plan refused')

print('area_plan_ridges_test: %d checks, %d failures' % (checks, fails))
sys.exit(1 if fails else 0)
