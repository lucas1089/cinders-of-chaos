#!/usr/bin/env python3
"""Tests of the planner's towns (O1054, server/README.md "Towns (O1054)").

Plan field `town` dresses the zones with buildings: a square (a focal statue ringed by four pillars on a cracked
diamond), trails from every door to the square, a path or an earlier trail (stones in a village, cracks in ruins), a
brazier where a ruins trail meets them, a shrine at the far end as the landmark, a well (a stone circle with a barrel
each side), hedged gardens (bushes 5 x 4 with a gate, plants and flowers inside), a crate and a barrel against a wall
of each building, flowers on the shore of a lake. Each piece whole or not at all and cutting no way; the manifest
lists the pieces, the refusals and the pieces the catalogues lack (gaps). The examples emberbrook_hollow.json (a
village by a lake) and duskmarrow_ruins.json (a desert town of ruined walls): no QA error or warning, every walkable
tile reached, every door and room reached, every ground contact in view bordered, the map tile, house and look
audits clean, the same bytes twice (and in Lua 5.3). The held village plans keep their tiles without the field; the
schema refusals. Needs luajit or lua5.3.

usage: python3 -I server/tools/area_plan_towns_test.py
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
import audit_houses as AH  # noqa: E402
import audit_plan_look as APL  # noqa: E402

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


def load(name):
    with open(os.path.join(EX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def bad(r):
    return [m for l, m in r['qa'] if l in ('ERROR', 'WARN')]


def pieces(r):
    return {t: (i, g) for t, i, g, c in r['dresser'].placed if c == 'town'}


def lua53(ex, otbm, name):
    if not (testskip.which('lua5.3') and testskip.which('luajit')):
        print('  (luajit or lua5.3 missing: the two interpreters are not compared)')
        return
    old = os.environ.get('LUAJIT')
    os.environ['LUAJIT'] = 'lua5.3'
    try:
        ok(PC.compile_plan(copy.deepcopy(ex))['otbm'] == otbm, '%s: the same bytes in Lua 5.3' % name)
    finally:
        if old is None:
            os.environ.pop('LUAJIT')
        else:
            os.environ['LUAJIT'] = old


def check_example(name, style):
    ex = load(name)
    ok(not C.errors(C.validate(ex, cat)), '%s validates' % name)
    r = PC.compile_plan(copy.deepcopy(ex))
    ok(not bad(r), '%s: no QA error or warning %s' % (name, bad(r)[:3]))
    walk = r['walk']
    dist = C.tile_reach(walk, r['arrival'], (), r['reach_edges'])
    out = [t for t in walk if t not in dist]
    ok(not out, '%s: every walkable tile reached (%d left)' % (name, len(out)))
    bg = PL.border_gaps(r, STAIRS)
    ok(not bg, '%s: every ground contact in view has its border piece %s' % (name, bg[:3]))
    try:
        import numpy  # noqa: F401
        import audit_map_plans as AMP
        import audit_map_tiles as AMT
        found = AMP.audit_plan(os.path.join(EX, name + '.json'), log=lambda *_a: None)[1]
        codes = {c: found.count(c) for c in AMT.CODES if found.count(c)}
        ok(not codes, '%s: the map tile audit is clean %s' % (name, codes))
    except ImportError:
        testskip.skip('numpy', 'the map tile audit')
    ok(not APL.audit_plan(os.path.join(EX, name + '.json'))[1], '%s: the look audit is clean' % name)
    ok(PC.compile_plan(copy.deepcopy(ex))['otbm'] == r['otbm'], '%s: the same bytes twice' % name)
    lua53(ex, r['otbm'], name)
    tiles = r['tiles']
    oz = r['arrival'][2]
    # every door and every room reached; the house audit rules on the whole houses
    for b in r['buildings']:
        ok(all(t in dist for t in b['outside']), '%s: the door of %s reached' % (name, b['id']))
        ok(all(t in dist for t in b['interior'] if t in walk), '%s: the rooms of %s reached' % (name, b['id']))
        if b['kind'] != 'house' or b.get('ruin'):
            continue
        n_floor = 1 + len(b.get('levels', ()))
        size = len(b['foot']) + sum(len(lv['interior']) + len(lv['walls']) for lv in b.get('levels', ()))
        roofed = sum(1 for t in b['foot'] if (t[0], t[1], oz - n_floor) in tiles) / float(len(b['foot']))
        ok(n_floor <= AH.MAX_FLOORS and AH.HOUSE_MIN_TILES <= size <= AH.HOUSE_MAX_TILES and roofed >= AH.ROOF_MIN_SHARE,
           '%s: %s keeps the house audit rules (floors, size, roof)' % (name, b['id']))
    tn = r['manifest']['stats']['town']
    ok(tn['style'] == style and tn['zones'], '%s: the manifest names the style and the town zones' % name)
    ok(len(tn['gaps']) == 5 and any('carpet' in g for g in tn['gaps']), '%s: the missing pieces are listed' % name)
    ok(all(set(x) >= {'kind', 'why'} for x in tn['refused']), '%s: every refusal names its kind and why' % name)
    kinds = {}
    for e in tn['placed']:
        kinds[e['kind']] = kinds.get(e['kind'], 0) + 1
    for k in ('square', 'landmark', 'well'):
        ok(kinds.get(k) == 1, '%s: one %s (%s)' % (name, k, kinds.get(k)))
    walled = [b for b in r['buildings'] if b.get('door') and b.get('outside')]
    ok(kinds.get('trail') == len(walled), '%s: a trail from every door (%s of %d)' % (name, kinds.get('trail'), len(walled)))
    ok(kinds.get('yard') == len(walled), '%s: a yard by every building (%s of %d)' % (name, kinds.get('yard'), len(walled)))
    ok(kinds.get('garden', 0) == ex['town'].get('gardens', 1), '%s: the gardens asked' % name)
    pc = pieces(r)
    d = r['dresser']
    G = d.groups
    spawns = {(s['x'], s['y'], s['z']) for s in r['spawns']}
    ok(not set(pc) & d.protected and not set(pc) & spawns, '%s: no town piece on a protected tile or a spawn' % name)
    blocking = {t for t, (_i, g) in pc.items() if G[g]['block']}
    ok(not blocking & d.corridor, '%s: no blocking town piece on a path' % name)

    def at(c, dx, dy):
        return pc.get((c[0] + dx, c[1] + dy, c[2]))
    for e in tn['placed']:
        c = tuple(e['at'])
        if e['kind'] == 'square':
            pil = [at(c, dx, dy) for dx, dy in ((3, 0), (-3, 0), (0, 3), (0, -3))]
            ok(at(c, 0, 0) and at(c, 0, 0)[1] == 'guardians' and all(p and 'pillar' in p[1] for p in pil),
               '%s: the square %s has its statue and four pillars' % (name, c))
        elif e['kind'] == 'landmark':
            ok(at(c, 0, 0) and at(c, 0, 0)[1] == 'statues', '%s: the landmark %s is a shrine' % (name, c))
        elif e['kind'] == 'well':
            ok(at(c, 0, 0) and at(c, 0, 0)[1] == 'stone_circle' and at(c, -1, 0)[1] == at(c, 1, 0)[1] == 'barrels',
               '%s: the well %s' % (name, c))
        elif e['kind'] == 'garden':
            hedge = [at(c, dx, dy) for dy in (-2, -1, 0, 1) for dx in range(-2, 3)
                     if (abs(dx) == 2 or dy in (-2, 1)) and (dx, dy) != (0, 1)]
            ok(all(p and p[1] == 'bushes' for p in hedge) and len(hedge) == 13, '%s: the garden %s has its hedge' % (name, c))
            ok((c[0], c[1] + 1, c[2]) in dist and (c[0], c[1], c[2]) in dist, '%s: the garden %s is open by its gate' % (name, c))
        elif e['kind'] == 'yard':
            ok(at(c, 0, 0) and at(c, 0, 0)[1] == 'crates', '%s: the yard %s has its crate' % (name, c))
        elif e['kind'] == 'brazier':
            ok(at(c, 0, 0) and G[at(c, 0, 0)[1]]['light'], '%s: the brazier %s is lit' % (name, c))
    trail_g = 'cracks' if style == 'ruins' else 'pebbles'
    ok(sum(1 for _i, g in pc.values() if g == trail_g) >= 10, '%s: the trails are %s' % (name, trail_g))
    return r, kinds


rv, kv = check_example('emberbrook_hollow', 'village')
ok(kv.get('pond') == 1 and not kv.get('brazier'), 'emberbrook_hollow: flowers by the lake, no braziers in a village')
rr, kr = check_example('duskmarrow_ruins', 'ruins')
ok(kr.get('brazier', 0) >= 2, 'duskmarrow_ruins: braziers where the trails meet the square or a path')
ok(any(x['kind'] == 'pond' for x in rr['manifest']['stats']['town']['refused']), 'duskmarrow_ruins: no lake, the pond is refused')

# the held village plans: no town piece and no manifest entry without the field; with it no new QA
for held in ('village_square', 'ruined_hamlet'):
    vs = load(held)
    v0 = PC.compile_plan(copy.deepcopy(vs))
    ok('town' not in v0['manifest']['stats'] and not pieces(v0), '%s: no town piece without the field' % held)
    vs['town'] = {'style': 'ruins' if held == 'ruined_hamlet' else 'village'}
    ok(not C.errors(C.validate(vs, cat)), '%s with a town validates' % held)
    v1 = PC.compile_plan(copy.deepcopy(vs))
    new = set(bad(v1)) - set(bad(v0))
    ok(not new, '%s with a town: no new QA error or warning %s' % (held, sorted(new)[:3]))
    vd = C.tile_reach(v1['walk'], v1['arrival'], (), v1['reach_edges'])
    ok(not [t for t in v1['walk'] if t not in vd], '%s with a town: every walkable tile reached' % held)
    ok(PC.compile_plan(copy.deepcopy(vs))['otbm'] == v1['otbm'], '%s with a town: the same bytes twice' % held)

# a town zone that does not exist is refused, the rest still laid
vs = load('village_square')
vs['town'] = {'zones': ['plaza', 'nowhere']}
tz = PC.compile_plan(vs)['manifest']['stats']['town']
ok(tz['zones'] == ['plaza'] and any(x['kind'] == 'zone' for x in tz['refused']), 'an unknown town zone is refused')

# the validator
for value in ({'gardens': 5}, {'style': 'castle'}, {'square': 1}, {'zones': 'plaza'}, {'fountain': True}):
    b = load('emberbrook_hollow')
    b['town'] = value
    ok(C.errors(C.validate(b, cat)), 'town %s refused' % value)

print('area_plan_towns_test: %d checks, %d failures' % (checks, fails))
sys.exit(1 if fails else 0)
