#!/usr/bin/env python3
"""Tests of the planner's tone patches (O1054, server/README.md "Tone patches (O1054)").

Plan field `tones` lays a few big organic blobs, 6-20 tiles across, of the biome's own second grounds (snow with ice
sheets and grey rock, rock with basalt and lava cracks) on every floor, before the small patches. The example
examples/frostmere_drifts.json is a snow field: no QA error or warning, every walkable tile reached, every ground
contact in view with its border piece, the map tile audit and the look audit clean, two tones or more, the blobs big
and many, no straight blob edge over 8 tiles, the same bytes twice and in Lua 5.3 as in LuaJIT. Without the field the
small patches stay small; a lava cave with tones keeps its QA; the schema refusals and the dungeon warning. Needs
luajit or lua5.3 (the generator).

usage: python3 -I server/tools/area_plan_tones_test.py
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
ICE = {671, 6683, 6684, 6685, 6686}                       # areaplan_build.lua families.st_ice
ROCK = {9068, 9069, 9070, 9071, 9072, 9073}               # areagen_config.lua families.rockfloor
D4 = ((0, -1), (1, 0), (0, 1), (-1, 0))


def load(name):
    with open(os.path.join(EX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def bad(r):
    return [m for l, m in r['qa'] if l in ('ERROR', 'WARN')]


def blobs(tiles):
    """4-connected parts of a set of tiles"""
    left, out = set(tiles), []
    while left:
        start = left.pop()
        part, todo = {start}, [start]
        while todo:
            x, y, z = todo.pop()
            for dx, dy in D4:
                n = (x + dx, y + dy, z)
                if n in left:
                    left.remove(n)
                    part.add(n)
                    todo.append(n)
        out.append(part)
    return out


def longest_side(part):
    """the longest run of blob tiles along one side with no blob tile beyond it"""
    best = 0
    for dx, dy in D4:
        ax, ay = abs(dy), abs(dx)
        for (x, y, z) in part:
            if (x + dx, y + dy, z) in part or ((x - ax, y - ay, z) in part and (x - ax + dx, y - ay + dy, z) not in part):
                continue
            n = 0
            while (x + ax * n, y + ay * n, z) in part and (x + ax * n + dx, y + ay * n + dy, z) not in part:
                n += 1
            best = max(best, n)
    return best


def ground_of(r, ids):
    return {t for t in r['walk'] if t in r['tiles'] and r['tiles'][t]['ground'] in ids}


fm = load('frostmere_drifts')
ok(not C.errors(C.validate(fm, cat)), 'frostmere_drifts validates')
r = PC.compile_plan(fm)
ok(not bad(r), 'frostmere_drifts: no QA error or warning %s' % bad(r)[:3])
walk = r['walk']
edges = [e for l in r['links'] for e in l['edges']] + [(t['at'], t['to']) for t in r['teleports']] + r['plateau_edges']
dist = C.tile_reach(walk, r['arrival'], (), edges)
out = [t for t in walk if t not in dist]
ok(not out, 'frostmere_drifts: every walkable tile reached (%d left, first %s)' % (len(out), sorted(out)[:1]))
bg = PL.border_gaps(r, STAIRS)
ok(not bg, 'frostmere_drifts: every ground contact in view has its border piece (%d without) %s' % (len(bg), bg[:3]))
try:
    import numpy  # noqa: F401
    import audit_map_plans as AMP
    import audit_map_tiles as AMT
    found = AMP.audit_plan(os.path.join(EX, 'frostmere_drifts.json'), log=lambda *_a: None)[1]
    codes = {c: found.count(c) for c in AMT.CODES if found.count(c)}
    ok(not codes, 'frostmere_drifts: the map tile audit is clean %s' % codes)
except ImportError:
    testskip.skip('numpy', 'the map tile audit')
import audit_plan_look as APL  # noqa: E402
ok(not APL.audit_plan(os.path.join(EX, 'frostmere_drifts.json'))[1], 'frostmere_drifts: the look audit is clean')
ok(PC.compile_plan(copy.deepcopy(fm))['otbm'] == r['otbm'], 'frostmere_drifts: the same bytes twice')
if testskip.which('lua5.3') and testskip.which('luajit'):
    old = os.environ.get('LUAJIT')
    os.environ['LUAJIT'] = 'lua5.3'
    try:
        ok(PC.compile_plan(copy.deepcopy(fm))['otbm'] == r['otbm'], 'frostmere_drifts: the same bytes in Lua 5.3')
    finally:
        if old is None:
            os.environ.pop('LUAJIT')
        else:
            os.environ['LUAJIT'] = old
else:
    print('  (luajit or lua5.3 missing: the two interpreters are not compared)')

# the tones: big blobs of ice sheets and grey rock over the snow
ice, rock = ground_of(r, ICE), ground_of(r, ROCK)
share = (len(ice) + len(rock)) / len(walk)
ok(len(ice) >= 300 and len(rock) >= 300, 'two tones: %d ice and %d rock tiles' % (len(ice), len(rock)))
ok(0.2 <= share <= 0.5, 'the tones cover 20-50 %% of the walkable floor (%.0f %%)' % (100 * share))
big = [p for tone in (ice, rock) for p in blobs(tone) if len(p) >= 40]
ok(len(big) >= 5, 'five blobs of 40 tiles or more (%d)' % len(big))
for p in big:
    xs = [t[0] for t in p]
    ys = [t[1] for t in p]
    across = max(max(xs) - min(xs), max(ys) - min(ys)) + 1
    ok(6 <= across <= 40, 'a blob of %d tiles is 6-40 tiles across (%d)' % (len(p), across))
runs = sorted((longest_side(p) for p in big), reverse=True)
ok(runs and runs[0] <= 8, 'no straight blob edge over 8 tiles (longest %s)' % runs[:3])
ok(not [t for t in ice | rock if t not in walk], 'the tones lie on walkable ground only')

# without the field: the small patches only
plain = copy.deepcopy(fm)
plain.pop('tones')
rp = PC.compile_plan(plain)
ice0, rock0 = ground_of(rp, ICE), ground_of(rp, ROCK)
ok(len(ice0) + len(rock0) < (len(ice) + len(rock)) / 2,
   'without tones the second grounds stay small (%d against %d)' % (len(ice0) + len(rock0), len(ice) + len(rock)))
big0 = [p for tone in (ice0, rock0) for p in blobs(tone) if len(p) >= 40]
ok(len(big0) < len(big), 'without tones fewer big blobs (%d against %d)' % (len(big0), len(big)))
ok(PC.compile_plan(copy.deepcopy(plain))['otbm'] == rp['otbm'], 'without tones: the same bytes twice')

# a lava cave with tones: basalt and lava cracks in big blobs, no new QA error, borders in place
lc = load('lava_cave')
base_qa = [m for l, m in PC.compile_plan(copy.deepcopy(lc))['qa'] if l == 'ERROR']
lt = copy.deepcopy(lc)
lt['tones'] = {'count': 2, 'share': 35}
ok(not C.errors(C.validate(lt, cat)), 'lava_cave with tones validates')
rl = PC.compile_plan(lt)
ok([m for l, m in rl['qa'] if l == 'ERROR'] == base_qa, 'lava_cave with tones: no new QA error %s' % rl['qa'][:2])
ok(not PL.border_gaps(rl, STAIRS), 'lava_cave with tones: every ground contact in view has its border piece')
basalt = ground_of(rl, {17625, 17626, 17627, 17628})
ok(any(len(p) >= 40 for p in blobs(basalt)), 'lava_cave with tones: a basalt blob of 40 tiles or more')

# the validator
b = copy.deepcopy(fm)
b['tones'] = {'size': [8, 3]}
ok(C.errors(C.validate(b, cat)), 'tones.size with the larger first refused')
for key, value in (('count', 5), ('count', 1), ('share', 60), ('share', 5), ('size', [1, 4]), ('shade', 2)):
    b = copy.deepcopy(fm)
    b['tones'] = {key: value}
    ok(C.errors(C.validate(b, cat)), 'tones.%s = %s refused' % (key, value))
cr = load('crypt_boss')
cr['tones'] = {'count': 2}
ws = [i for i in C.validate(cr, cat) if i.level == 'WARN' and 'tones' in i.msg]
ok(ws, 'tones in a dungeon biome: a warning')

print('area_plan_tones_test: %d checks, %d failures' % (checks, fails))
sys.exit(1 if fails else 0)
