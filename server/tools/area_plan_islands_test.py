#!/usr/bin/env python3
"""Tests of the planner's island hunts (O1054, server/README.md "Island hunts (O1054)").

Plan field `islands` floods one floor as a sea: every tile the zones leave closed is deep water or lava, the zones stand
as islands with a round coast, the plan's paths off the zones are straight bridges, an island no path reaches gets a
crossing like any cut-off pocket. The example examples/pyreholm_isles.json is a lava sea: no QA error or warning, every
walkable tile reached, every ground contact in view with its border piece, the map tile audit and the look audit
clean, the same bytes twice. A water sea on the forest: shores, plank bridges and a ford. Without the field every tile
is as before; the schema refusals and warnings. Needs luajit or lua5.3 (the generator).

usage: python3 -I server/tools/area_plan_islands_test.py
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
LAVA = {598, 599, 600, 601}        # water.lava.families.water_lavasea (the stock lava)
COBBLE = 724                       # water.lava.families.water_lavabridge
DEEP = 36456                       # water.families.water_deep
FORD = 36457                       # water.families.water_ford
PLANKS = 405                       # water.families.water_bridge
SHORE = set(range(36483, 36502))   # water.shore, the sand beach pieces
D4 = ((0, -1), (1, 0), (0, 1), (-1, 0))


def load(name):
    with open(os.path.join(EX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def bad(r):
    return [m for l, m in r['qa'] if l in ('ERROR', 'WARN')]


def ids(t):
    return {i for i, _a in t['items']}


def reach(r):
    edges = [e for l in r['links'] for e in l['edges']] + [(t['at'], t['to']) for t in r['teleports']]
    return C.tile_reach(r['walk'], r['arrival'], (), edges)


def islands_of(walk, bridge):
    """the walkable regions once the bridges are taken away"""
    left, out = set(walk) - bridge, []
    while left:
        start = left.pop()
        seen, todo = {start}, [start]
        while todo:
            x, y, z = todo.pop()
            for dx, dy in PL.D8:
                n = (x + dx, y + dy, z)
                if n in left:
                    left.discard(n)
                    seen.add(n)
                    todo.append(n)
        out.append(seen)
    return out


ph = load('pyreholm_isles')
ok(not C.errors(C.validate(ph, cat)), 'pyreholm_isles validates')
r = PC.compile_plan(ph)
ok(not bad(r), 'pyreholm_isles: no QA error or warning %s' % bad(r)[:3])
tiles, walk = r['tiles'], r['walk']
dist = reach(r)
out = [t for t in walk if t not in dist]
ok(not out, 'pyreholm_isles: every walkable tile reached (%d left, first %s)' % (len(out), sorted(out)[:1]))
bg = PL.border_gaps(r, STAIRS)
ok(not bg, 'pyreholm_isles: every ground contact in view has its border piece (%d without) %s' % (len(bg), bg[:3]))
try:
    import numpy  # noqa: F401
    import audit_map_plans as AMP
    import audit_map_tiles as AMT
    found = AMP.audit_plan(os.path.join(EX, 'pyreholm_isles.json'), log=lambda *_a: None)[1]
    codes = {c: found.count(c) for c in AMT.CODES if found.count(c)}
    ok(not codes, 'pyreholm_isles: the map tile audit is clean %s' % codes)
except ImportError:
    testskip.skip('numpy', 'the map tile audit')
import audit_plan_look as APL  # noqa: E402
ok(not APL.audit_plan(os.path.join(EX, 'pyreholm_isles.json'))[1], 'pyreholm_isles: the look audit is clean')
ok(PC.compile_plan(copy.deepcopy(ph))['otbm'] == r['otbm'], 'pyreholm_isles: the same bytes twice')
st = r['manifest']['stats']

# the lava sea: it blocks, it is most of the box, the manifest counts it, the frame runs on as lava, no ford, no shore
sea = {t for t, d in tiles.items() if d['ground'] in LAVA}
ok(len(sea) >= 3000, 'lava sea: 3000 lava tiles or more (%d)' % len(sea))
ok(not sea & walk, 'lava sea: the lava blocks')
isl = st.get('islands', {})
ok(isl.get('seas') == 1 and isl.get('deep') == len(sea), 'lava sea: the manifest counts the sea %s' % isl)
ok('water' not in st and 'chasms' not in st, 'lava sea: the manifest names islands, not water or chasms')
fr = r['manifest'].get('frame') or {}
ok(fr.get('ground') in LAVA, 'lava sea: the view frame runs on as lava %s' % fr)
ok(isl.get('fords') == 0 and not [t for t, d in tiles.items() if d['ground'] == FORD or ids(d) & SHORE],
   'lava sea: no ford, no shore piece')

# the bridges: cobbled pavement over the lava, walked, chokepoints, no spawn on them
cobble = {t for t, d in tiles.items() if d['ground'] == COBBLE}
ok(cobble and cobble <= walk and all(t in dist for t in cobble), 'bridges: the cobbled bridges are walked (%d)' % len(cobble))
ok(isl.get('bridges', 0) >= 5, 'bridges: five or more %s' % isl)
spans = islands_of(cobble, set())
ok(spans and all(any((t[0] + dx, t[1] + dy, t[2]) in sea for t in g for dx, dy in D4) for g in spans),
   'bridges: every bridge lies over the lava (%d)' % len(spans))
spots = [(s['x'], s['y'], s['z']) for s in r['spawns']]
ok(not [t for t in spots if t in sea or t in cobble], 'bridges: no spawn on the sea or a bridge')
ok(len([m for l, m in r['qa'] if l == 'INFO' and m.startswith('chokepoint: bridge')]) == isl.get('crossings'),
   'bridges: QA names each crossing a chokepoint')

# the islands: one per zone at least, every zone's centre on land, round coasts (the outline rule held by the QA)
parts = [p for p in islands_of(walk, cobble) if len(p) >= 20]
ok(len(parts) >= len(ph['zones']), 'islands: %d islands for %d zones' % (len(parts), len(ph['zones'])))
for zid, z in sorted(r['manifest']['zones'].items()):
    x1, y1, x2, y2 = z['rect']
    c = ((x1 + x2) // 2, (y1 + y2) // 2, z['z'])
    ok(any((c[0] + dx, c[1] + dy, c[2]) in walk for dx in range(-1, 2) for dy in range(-1, 2)),
       'islands: the centre of %s is land' % zid)
coast = [t for t in sea if any((t[0] + dx, t[1] + dy, t[2]) in walk - cobble for dx, dy in D4)]
ok(coast and all(ids(tiles[t]) for t in coast), 'islands: every lava tile by an island carries an edge piece')

# a water sea on the forest: deep water, shores, plank bridges, a ford
fw = copy.deepcopy(ph)
fw['biome'] = 'forest'
fw['islands'] = {'sea': 'water', 'fords': 1}
fw.pop('ridges')
rw = PC.compile_plan(fw)
ok(not bad(rw), 'water sea: no QA error or warning %s' % bad(rw)[:3])
dw = reach(rw)
ok(not [t for t in rw['walk'] if t not in dw], 'water sea: every walkable tile reached')
wsea = {t for t, d in rw['tiles'].items() if d['ground'] == DEEP}
ok(len(wsea) >= 3000 and not wsea & rw['walk'], 'water sea: deep water that blocks (%d)' % len(wsea))
shore = [t for t in wsea if any((t[0] + dx, t[1] + dy, t[2]) in rw['walk'] and rw['tiles'][(t[0] + dx, t[1] + dy, t[2])]['ground']
                                not in (PLANKS, FORD) for dx, dy in D4)]
ok(shore and all(ids(rw['tiles'][t]) & SHORE for t in shore), 'water sea: a shore piece on every water tile by an island')
sea_st = rw['manifest']['stats']['islands']
ok(sea_st['bridges'] >= 5 and sea_st['fords'] <= 1, 'water sea: plank bridges and at most one ford %s' % sea_st)
ok(rw['manifest']['frame']['ground'] == DEEP, 'water sea: the view frame runs on as deep water')
ok(not PL.border_gaps(rw, STAIRS), 'water sea: every ground contact in view has its border piece')

# off: a plan without the field keeps its tiles; the islands field alone changes the sea floor only
lc = load('lava_cave')
r0 = PC.compile_plan(lc)
ok('islands' not in r0['manifest']['stats'] and not [t for t, d in r0['tiles'].items() if d['ground'] == COBBLE],
   'without the field: no sea, no bridge')
ok(r0['otbm'] == PC.compile_plan(copy.deepcopy(lc))['otbm'], 'a held plan compiles the same')

# refusals and warnings
for val in ({'sea': 'acid'}, {'floor': 4}, {'sea': 'lava', 'fords': 1}, {'fords': 9}, {'grow': 3}):
    b = copy.deepcopy(ph)
    b['islands'] = val
    ok(C.errors(C.validate(b, cat)), 'islands %s refused' % val)
for field, val in (('water', {'rivers': [{'course': 'west-east'}]}), ('chasms', {'pits': [{'zone': 'flow'}]})):
    b = copy.deepcopy(ph)
    b[field] = val
    ok(C.errors(C.validate(b, cat)), 'islands and %s in one plan refused' % field)
b = copy.deepcopy(ph)
b['paths'][0]['style'] = 'tunnel'
ok([i for i in C.validate(b, cat) if i.level == 'WARN' and 'winding bridge' in i.msg], 'a tunnel path over the sea warns')
b = copy.deepcopy(ph)
b['zones'] = b['zones'][:1]
b['paths'], b['spawns'], b['chests'] = [], [], []
ok([i for i in C.validate(b, cat) if i.level == 'WARN' and 'single island' in i.msg], 'one zone on the sea floor warns')

print('area_plan_islands_test: %d checks, %d failures' % (checks, fails))
sys.exit(1 if fails else 0)
