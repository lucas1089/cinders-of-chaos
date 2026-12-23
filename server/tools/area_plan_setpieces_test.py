#!/usr/bin/env python3
"""Tests of the planner's small set pieces (O1054, server/README.md "Small set pieces (O1054)").

Plan field `set_pieces` lays, from the decoration kit groups, shrines of four (a statue on a cracked patch, a light at
each corner of the patch), plazas (a focal statue ringed by four pillars on a diamond of cracked tiles), statue
galleries (two rows of three statues, each with a cracked patch on the aisle, a lit altar at the head), guardian pairs
at the bridge ends and beside the building doors, and treasure nooks (crates and a barrel). Each piece goes down whole
or not at all, off the paths, spawns and special tiles, and cuts no way; the manifest lists every piece and refusal.
The example examples/ashvigil_reliquary.json: no QA error or warning, every walkable tile reached, every ground contact
in view bordered, the map tile and look audits clean, the same bytes twice (and in Lua 5.3). The village example with
door guards keeps its buildings' QA; the schema refusals; no piece without the field. Needs luajit or lua5.3.

usage: python3 -I server/tools/area_plan_setpieces_test.py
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
CATS = ('set pieces', 'guards', 'treasure')


def load(name):
    with open(os.path.join(EX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def bad(r):
    return [m for l, m in r['qa'] if l in ('ERROR', 'WARN')]


def pieces(r):
    """tile -> (id, group) of the set pieces"""
    return {t: (i, g) for t, i, g, c in r['dresser'].placed if c in CATS}


ex = load('ashvigil_reliquary')
ok(not C.errors(C.validate(ex, cat)), 'ashvigil_reliquary validates')
r = PC.compile_plan(copy.deepcopy(ex))
ok(not bad(r), 'ashvigil_reliquary: no QA error or warning %s' % bad(r)[:3])
walk = r['walk']
edges = [e for l in r['links'] for e in l['edges']] + [(t['at'], t['to']) for t in r['teleports']] + r['plateau_edges']
dist = C.tile_reach(walk, r['arrival'], (), edges)
out = [t for t in walk if t not in dist]
ok(not out, 'ashvigil_reliquary: every walkable tile reached (%d left)' % len(out))
bg = PL.border_gaps(r, STAIRS)
ok(not bg, 'ashvigil_reliquary: every ground contact in view has its border piece %s' % bg[:3])
try:
    import numpy  # noqa: F401
    import audit_map_plans as AMP
    import audit_map_tiles as AMT
    found = AMP.audit_plan(os.path.join(EX, 'ashvigil_reliquary.json'), log=lambda *_a: None)[1]
    codes = {c: found.count(c) for c in AMT.CODES if found.count(c)}
    ok(not codes, 'ashvigil_reliquary: the map tile audit is clean %s' % codes)
except ImportError:
    testskip.skip('numpy', 'the map tile audit')
import audit_plan_look as APL  # noqa: E402
ok(not APL.audit_plan(os.path.join(EX, 'ashvigil_reliquary.json'))[1], 'ashvigil_reliquary: the look audit is clean')
ok(PC.compile_plan(copy.deepcopy(ex))['otbm'] == r['otbm'], 'ashvigil_reliquary: the same bytes twice')
if testskip.which('lua5.3') and testskip.which('luajit'):
    old = os.environ.get('LUAJIT')
    os.environ['LUAJIT'] = 'lua5.3'
    try:
        ok(PC.compile_plan(copy.deepcopy(ex))['otbm'] == r['otbm'], 'ashvigil_reliquary: the same bytes in Lua 5.3')
    finally:
        if old is None:
            os.environ.pop('LUAJIT')
        else:
            os.environ['LUAJIT'] = old
else:
    print('  (luajit or lua5.3 missing: the two interpreters are not compared)')

sp = r['manifest']['stats']['set_pieces']
kinds = {}
for e in sp['placed']:
    kinds[e['kind']] = kinds.get(e['kind'], 0) + 1
want = ex['set_pieces']
for kind, key in (('shrine', 'shrines'), ('plaza', 'plazas'), ('gallery', 'galleries'), ('treasure', 'treasure')):
    ok(kinds.get(kind, 0) == want[key], '%s: %d laid, %d asked' % (kind, kinds.get(kind, 0), want[key]))
ok(kinds.get('guards', 0) >= 2, 'guards at two bridge ends or more (%d)' % kinds.get('guards', 0))
ok(all(set(x) >= {'kind', 'why'} for x in sp['refused']), 'every refusal names its kind and why')
pc = pieces(r)
d = r['dresser']
spawns = {(s['x'], s['y'], s['z']) for s in r['spawns']}
ok(not set(pc) & d.protected, 'no set piece on a protected tile')
ok(not set(pc) & spawns, 'no set piece on a spawn')
ok(not {t for t, (_i, g) in pc.items() if g != d.fixed.get('guard')} & d.corridor, 'no set piece but the guards on a path')
G = d.groups


def at(c, dx, dy):
    return pc.get((c[0] + dx, c[1] + dy, c[2]))


for e in sp['placed']:
    c = tuple(e['at']) if e['kind'] != 'guards' else None
    if e['kind'] == 'shrine':
        ok(at(c, 0, 0) and at(c, 0, 0)[1] == 'statues', 'shrine %s: a statue in the middle' % (c,))
        ring = [at(c, dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
        ok(all(p and p[1] == 'cracks' for p in ring), 'shrine %s: a cracked patch round it' % (c,))
        lights = [at(c, dx, dy) for dx in (-2, 2) for dy in (-2, 2)]
        ok(all(p and G[p[1]]['light'] and G[p[1]]['block'] for p in lights), 'shrine %s: a light at each corner' % (c,))
        ok(len({p[0] for p in lights if p}) == 1, 'shrine %s: one look of light' % (c,))
    elif e['kind'] == 'plaza':
        ok(at(c, 0, 0) and at(c, 0, 0)[1] == 'guardians', 'plaza %s: a focal statue' % (c,))
        pil = [at(c, dx, dy) for dx, dy in ((3, 0), (-3, 0), (0, 3), (0, -3))]
        ok(all(p and 'pillar' in p[1] for p in pil) and len({p[0] for p in pil if p}) == 1,
           'plaza %s: four pillars of one look on the axes' % (c,))
        ok(sum(1 for dx in range(-2, 3) for dy in range(-2, 3) if 0 < abs(dx) + abs(dy) <= 2
               and at(c, dx, dy) and at(c, dx, dy)[1] == 'cracks') == 12, 'plaza %s: the cracked diamond' % (c,))
    elif e['kind'] == 'gallery':
        flip = not (at(c, 4, 0) and at(c, 4, 0)[1] == 'altars')
        A = (lambda dx, dy: at(c, dy, dx)) if flip else (lambda dx, dy: at(c, dx, dy))
        ok(A(4, 0) and A(4, 0)[1] == 'altars', 'gallery %s: an altar at the head' % (c,))
        st = [A(x, 2 * s) for x in (-2, 0, 2) for s in (-1, 1)]
        ok(all(p and p[1] == 'statues' for p in st) and len({p[0] for p in st}) == 1,
           'gallery %s: two rows of three statues of one look' % (c,))
        aisle = [(c[0] + (0 if flip else x), c[1] + (x if flip else 0), c[2]) for x in range(-3, 4)]
        ok(all(t in walk for t in aisle), 'gallery %s: the aisle stays open' % (c,))
    elif e['kind'] == 'guards':
        a, b = (tuple(t) for t in e['at'])
        ok(pc.get(a) and pc.get(b) and pc[a][0] == pc[b][0] and G[pc[a][1]]['block'],
           'guards %s %s: a pair of one look' % (a, b))
        ok(a[0] == b[0] or a[1] == b[1], 'guards %s %s: across the way' % (a, b))
    elif e['kind'] == 'treasure':
        ok(at(c, 0, 0) and at(c, 0, 0)[1] == 'crates', 'treasure %s: a crate in the nook' % (c,))
        ok(d.zone_of.get(c) and c not in d.corridor, 'treasure %s: in a zone, off the paths' % (c,))

# the village with door guards: every building's QA as before, the doors reached
vs = load('village_square')
v0 = PC.compile_plan(copy.deepcopy(vs))
ok('set_pieces' not in v0['manifest']['stats'] and not pieces(v0), 'village: no set piece and no manifest entry without the field')
vs['set_pieces'] = {'shrines': 1, 'guards': True, 'treasure': 1}
ok(not C.errors(C.validate(vs, cat)), 'village with set pieces validates')
v1 = PC.compile_plan(copy.deepcopy(vs))
new = set(bad(v1)) - set(bad(v0))
ok(not new, 'village with set pieces: no new QA error or warning %s' % sorted(new)[:3])
vd = C.tile_reach(v1['walk'], v1['arrival'], (), v1['reach_edges'])
doors = [e for e in v1['manifest']['stats']['set_pieces']['placed'] if e['kind'] == 'guards' and e['by'] == 'door']
ok(len(doors) >= 3, 'village: guards beside three doors or more (%d)' % len(doors))
for b in v1['manifest']['buildings']:
    ok(all(tuple(t) in vd for t in b['outside']), 'village: the door of %s still reached' % b['id'])
ok(PC.compile_plan(copy.deepcopy(vs))['otbm'] == v1['otbm'], 'village with set pieces: the same bytes twice')

# refusals: a small cave cannot hold four shrines; the manifest says so
lc = load('lava_cave')
lc['set_pieces'] = {'shrines': 4, 'galleries': 2, 'guards': False, 'treasure': 0}
rl = PC.compile_plan(lc)
ref = {x['kind']: x for x in rl['manifest']['stats']['set_pieces']['refused']}
ok('gallery' in ref and ref['gallery']['laid'] < 2, 'lava_cave: the galleries that do not fit are refused')
ok(not [e for e in rl['manifest']['stats']['set_pieces']['placed'] if e['kind'] in ('guards', 'treasure')],
   'lava_cave: guards false and treasure 0 lay none')
ok(not [m for l, m in rl['qa'] if l == 'ERROR'], 'lava_cave with set pieces: no QA error')

# the validator
for value in ({'shrines': 5}, {'plazas': 4}, {'galleries': 3}, {'treasure': 9}, {'guards': 1}, {'fountains': 1}):
    b = copy.deepcopy(ex)
    b['set_pieces'] = value
    ok(C.errors(C.validate(b, cat)), 'set_pieces %s refused' % value)

print('area_plan_setpieces_test: %d checks, %d failures' % (checks, fails))
sys.exit(1 if fails else 0)
