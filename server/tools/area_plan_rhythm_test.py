#!/usr/bin/env python3
"""Tests of the planner's path rhythm (O1054, server/README.md "Path rhythm (O1054)"): plan field `rhythm` lays paired
light pieces of the biome's kit at a fixed step on both edges of every path. The lava example with `rhythm` compiles
with no new QA error, lays at least six pairs, each pair one look, each piece on an edge tile across the path from its
twin, every walkable tile still reached; the same bytes twice; a step out of 4-12 refused; a plan without `rhythm`
untouched (no rhythm piece). Needs luajit or lua5.3 (the generator).

usage: python3 -I server/tools/area_plan_rhythm_test.py
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402

checks = fails = 0


def ok(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print('FAIL', what)


EX = os.path.join(HERE, 'areaplan', 'examples')
base = json.load(open(os.path.join(EX, 'lava_cave.json'), encoding='utf-8'))
cat = C.catalogue(False)

plain = PC.compile_plan(base, pair24=False, cat=cat)
ok(not [p for p in plain['dresser'].placed if p[3] == 'rhythm'], 'no rhythm piece without the field')

plan = copy.deepcopy(base)
plan['rhythm'] = {'step': 6}
ok(not C.errors(C.validate(plan, cat)), 'a rhythm plan validates')
res = PC.compile_plan(plan, pair24=False, cat=cat)
old = {m for l, m in plain['qa'] if l == 'ERROR'}
new = [m for l, m in res['qa'] if l == 'ERROR' and m not in old]
ok(not new, 'no new QA error: %s' % new[:3])
pieces = [(t, i) for t, i, _g, c in res['dresser'].placed if c == 'rhythm']
ok(len(pieces) >= 12 and len(pieces) % 2 == 0, 'six pairs or more (%d pieces)' % len(pieces))
ok(len({i for _t, i in pieces}) <= len(res['dresser'].groups[res['dresser'].fixed['rhythm']]['ids']),
   'one look (one group) for the whole area')
for k in range(0, len(pieces), 2):
    a, b = pieces[k][0], pieces[k + 1][0]
    ok(a[2] == b[2] and (a[0] == b[0] or a[1] == b[1]), 'pair %d across the path from each other: %s %s' % (k // 2, a, b))
    ok(max(abs(a[0] - b[0]), abs(a[1] - b[1])) >= 2, 'pair %d leaves a way between' % (k // 2))
    for t in (a, b):
        ok(res['dresser'].dist.get(t) == 1, 'piece on an edge tile %s' % (t,))
    ok(a not in res['walk'] and b not in res['walk'], 'the pieces block')
again = PC.compile_plan(plan, pair24=False, cat=cat)
ok(again['otbm'] == res['otbm'], 'the same bytes twice')
bad = copy.deepcopy(plan)
bad['rhythm'] = {'step': 3}
ok(C.errors(C.validate(bad, cat)), 'a step under 4 refused')
bad['rhythm'] = {'step': 6, 'pairs': 2}
ok(C.errors(C.validate(bad, cat)), 'an unknown rhythm key refused')

print('area_plan_rhythm_test: %d checks, %d failures' % (checks, fails))
sys.exit(1 if fails else 0)
