#!/usr/bin/env python3
"""Test of the map editor's "Generate here (Gerar aqui)" (O861, patch 0101). mapeditor/tools/generate_here_vectors.json
is written by genhere_core_test.cpp --write from the core editor/core/cindersgenhere.h: the grade tables of the three
layouts and the plans of a row of forms. Here, with the real area planner:

- every cell of the grade tables is laid out again (area_plan_core.layout, seeds 1, 5, 99 and 12345, biome cave): the
  grade the core picks fits the box, so a form the core accepts never fails in the planner's placement;
- every plan validates with no error, has the default origin and no spawns, and compiles with no QA error; its tiles
  lie inside the box at the origin on its floor; the same plan compiles to the same bytes twice.

Needs luajit or lua5.3 (the area generator).

usage: python3 -I mapeditor/tools/generate_here_test.py
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402

checks = fails = 0


def ok(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print('FAIL', what)


vectors = json.load(open(os.path.join(HERE, 'generate_here_vectors.json'), encoding='utf-8'))
plans = vectors['plans']
sides = vectors['sides']
cat = C.catalogue(False)
GRADES = ['small', 'medium', 'large', 'huge']
ok(len(plans) >= 6, 'six plans or more')
ok(set(vectors['tables']) == {'loop', 'chain', 'open'}, 'three layouts')

# the shape of each layout, taken from a plan of the vectors (the core writes the zones and paths)
shapes = {}
for plan in plans:
    ids = tuple(z['id'] for z in plan['zones'])
    layout = {('camp', 'ridge', 'heart', 'hollow'): 'loop', ('camp', 'middle', 'far'): 'chain', ('camp', 'field'): 'open'}.get(ids)
    ok(layout is not None, '%s: a known layout %s' % (plan['id'], ids))
    if layout and layout not in shapes:
        shapes[layout] = plan
ok(set(shapes) == {'loop', 'chain', 'open'}, 'a plan of every layout')


def laid_out(base, W, H, grade):
    p = copy.deepcopy(base)
    p['biome'] = 'cave'
    p['size'] = [W, H]
    for z in p['zones']:
        if z['id'] != 'camp':
            z['size'] = GRADES[grade]
    if [i for i in C.validate(p, cat) if i.level == 'ERROR']:
        return False
    for seed in (1, 5, 99, 12345):
        p['seed'] = seed
        try:
            C.layout(p, cat)
        except Exception:
            return False
    return True


for name, table in sorted(vectors['tables'].items()):
    if name not in shapes:
        continue
    bad = []
    for r, H in enumerate(sides):
        for c, W in enumerate(sides):
            g = table[r][c]
            if g >= 0 and not laid_out(shapes[name], W, H, g):
                bad.append((W, H, g))
    ok(not bad, '%s: every grade of the table fits (%d do not, e.g. %s)' % (name, len(bad), bad[:3]))

for plan in plans:
    pid = plan['id']
    issues = C.validate(plan, cat)
    errs = [i for i in issues if i.level == 'ERROR']
    ok(not errs, '%s validates: %s' % (pid, '; '.join('%s %s' % (i.path, i.message) for i in errs)))
    ok(plan['origin']['x'] == 14800 and plan['origin']['y'] == 14800, '%s: the default origin' % pid)
    ok('spawns' not in plan, '%s: no spawns' % pid)
    if errs:
        continue
    res = PC.compile_plan(plan, pair24=False, cat=cat)
    qa_err = [m for lvl, m in res['qa'] if lvl == 'ERROR']
    ok(not qa_err, '%s: no QA error: %s' % (pid, qa_err[:3]))
    ok(len(res['otbm']) > 100, '%s: an OTBM' % pid)
    ox, oy, oz = plan['origin']['x'], plan['origin']['y'], plan['origin']['z']
    W, H = plan['size']
    outside = [p for p in res['tiles'] if not (ox <= p[0] < ox + W and oy <= p[1] < oy + H and p[2] == oz)]
    ok(not outside, '%s: every tile inside the box on its floor (%d outside, e.g. %s)' % (pid, len(outside), outside[:2]))
    # rock is no tile: the editor empties the box before the import (clearBox)
    ok(len(res['tiles']) >= W * H // 5, '%s: a fifth of the box or more has tiles (%d of %d)' % (pid, len(res['tiles']), W * H))

first = PC.compile_plan(plans[0], pair24=False, cat=cat)
again = PC.compile_plan(plans[0], pair24=False, cat=cat)
ok(again['otbm'] == first['otbm'], 'the same bytes twice')

print('generate here: %d checks, %d failed' % (checks, fails))
sys.exit(1 if fails else 0)
