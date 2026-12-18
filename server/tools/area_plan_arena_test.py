#!/usr/bin/env python3
"""Tests of the planner's alcoves and boss arena (O1054, server/README.md "Alcoves and the boss arena (O1054)").

Plan field `arena` lays a mirror-symmetric ring of blocking lights of the biome kit round the most open tile of the boss
room: 4, 8, 12 or 16 points, every orbit whole, one look. A dungeon boss room that the hall step dresses with mirrored
pillars keeps that and gets no ring. Plan field `alcoves` lays one set (wall piece, light, wall piece) in a bay every
`step` tiles along the straight wall runs of each zone, each bay whole. With either field the hall pillars go down first
and stay as many as without. No new QA error, the same bytes twice, refusals of the schema, no piece without the fields.
Needs luajit or lua5.3 (the generator).

usage: python3 -I server/tools/area_plan_arena_test.py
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
cat = C.catalogue(False)


def errors_of(res):
    return {m for l, m in res['qa'] if l == 'ERROR'}


def cat_tiles(res, name):
    return [t for t, _i, _g, c in res['dresser'].placed if c == name]


# a cave hunt with its boss in the open crater (the lava example, the crater made the boss room with one way in)
lava = json.load(open(os.path.join(EX, 'lava_cave.json'), encoding='utf-8'))
for z in lava['zones']:
    if z['id'] == 'vents':
        z['place'] = 'north'
    if z['id'] == 'crater':
        z.update(role='boss', place='east', size='medium')
lava['paths'] = [{'from': 'mouth', 'to': 'flow'}, {'from': 'flow', 'to': 'crater', 'width': 4},
                 {'from': 'flow', 'to': 'vents'}, {'from': 'vents', 'to': 'slag'},
                 {'from': 'slag', 'to': 'forge', 'width': 2}]
lava['connections'] = [{'type': 'teleport', 'from': 'forge', 'to': 'mouth', 'two_way': False},
                       {'type': 'teleport', 'from': 'crater', 'to': 'mouth', 'two_way': False}]
lava['spawns'] = [s for s in lava['spawns'] if s['zone'] != 'crater']
lava['boss'] = {'zone': 'crater', 'monster': 'Infernal Demon'}
ok(not C.errors(C.validate(lava, cat)), 'the cave boss plan validates')
plain = PC.compile_plan(lava, pair24=False, cat=cat)
ok(not cat_tiles(plain, 'arena'), 'no arena piece without the field')
for ring in (4, 8, 12, 16):
    plan = copy.deepcopy(lava)
    plan['arena'] = {'ring': ring}
    ok(not C.errors(C.validate(plan, cat)), 'ring %d validates' % ring)
    res = PC.compile_plan(plan, pair24=False, cat=cat)
    new = errors_of(res) - errors_of(plain)
    ok(not new, 'ring %d: no new QA error %s' % (ring, sorted(new)[:3]))
    pts = cat_tiles(res, 'arena')
    ok(len(pts) == ring, 'ring %d: %d points' % (ring, len(pts)))
    if not pts:
        continue
    cx2 = min(t[0] for t in pts) + max(t[0] for t in pts)
    cy2 = min(t[1] for t in pts) + max(t[1] for t in pts)
    s = set(pts)
    for t in pts:
        # the mirror images across both axes and the diagonals through the centre are points of the ring
        mx, my = cx2 - t[0], cy2 - t[1]
        ok((mx, t[1], t[2]) in s and (t[0], my, t[2]) in s, 'ring %d: %s mirrored across the axes' % (ring, t))
        dx2, dy2 = 2 * t[0] - cx2, 2 * t[1] - cy2
        ok(((cx2 + dy2) // 2, (cy2 + dx2) // 2, t[2]) in s, 'ring %d: %s mirrored across the diagonal' % (ring, t))
        ok(t not in res['walk'], 'ring %d: the point %s blocks' % (ring, t))
    ok(cx2 % 2 == 0 and cy2 % 2 == 0, 'ring %d: the centre is a tile' % ring)
    ok(res['dresser'].zone_of.get(((cx2 // 2), (cy2 // 2), pts[0][2])) is res['dresser'].zone_of.get(res['dresser'].boss),
       'ring %d: round a tile of the boss room' % ring)
    ok(len({g for _t, _i, g, c in res['dresser'].placed if c == 'arena'}) == 1, 'ring %d: one look' % ring)
    if ring == 12:
        again = PC.compile_plan(plan, pair24=False, cat=cat)
        ok(again['otbm'] == res['otbm'], 'ring 12: the same bytes twice')

# a dungeon boss room keeps its mirrored hall pillars and statues, and gets no ring
crypt = json.load(open(os.path.join(EX, 'crypt_boss.json'), encoding='utf-8'))
cplain = PC.compile_plan(crypt, pair24=False, cat=cat)
cplan = copy.deepcopy(crypt)
cplan['arena'] = {'ring': 8}
cplan['alcoves'] = {'step': 5}
cplan['rhythm'] = {'step': 6}
cres = PC.compile_plan(cplan, pair24=False, cat=cat)
ok(not (errors_of(cres) - errors_of(cplain)), 'crypt: no new QA error %s' % sorted(errors_of(cres) - errors_of(cplain))[:3])
ok(not cat_tiles(cres, 'arena'), 'crypt: the hall boss room gets no ring')
for name in ('hall pillars', 'hall statues'):
    ok(len(cat_tiles(cres, name)) == len(cat_tiles(cplain, name)) > 0,
       'crypt: %s kept (%d / %d)' % (name, len(cat_tiles(cres, name)), len(cat_tiles(cplain, name))))
alc = [(t, g) for t, _i, g, c in cres['dresser'].placed if c == 'alcoves']
ok(len(alc) >= 9 and len(alc) % 3 == 0, 'crypt: three bays or more, each of three pieces (%d)' % len(alc))
seq = cres['dresser'].fixed.get('alcove')
for k in range(0, len(alc) - 2, 3):
    bay = alc[k:k + 3]
    ts = [t for t, _g in bay]
    ok([g for _t, g in bay] == seq, 'crypt: bay %d is the one set' % (k // 3))
    ok(all(t[2] == ts[0][2] for t in ts) and (len({t[0] for t in ts}) == 1 or len({t[1] for t in ts}) == 1)
       and max(abs(ts[0][0] - ts[2][0]), abs(ts[0][1] - ts[2][1])) == 2, 'crypt: bay %d in one line %s' % (k // 3, ts))
    ok(all(cres['dresser'].dist.get(t) == 1 for t in ts), 'crypt: bay %d along the wall' % (k // 3))
ok(not cat_tiles(cplain, 'alcoves'), 'no alcove piece without the field')
cagain = PC.compile_plan(cplan, pair24=False, cat=cat)
ok(cagain['otbm'] == cres['otbm'], 'crypt: the same bytes twice')

bad = copy.deepcopy(lava)
for field, val in (('arena', {'ring': 6}), ('arena', {'ring': 8, 'radius': 4}), ('alcoves', {'step': 3}),
                   ('alcoves', {'step': 13}), ('alcoves', {'step': 5, 'set': 'x'})):
    b = copy.deepcopy(bad)
    b[field] = val
    ok(C.errors(C.validate(b, cat)), '%s %s refused' % (field, val))

print('area_plan_arena_test: %d checks, %d failures' % (checks, fails))
sys.exit(1 if fails else 0)
