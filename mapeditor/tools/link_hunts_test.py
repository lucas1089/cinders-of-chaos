#!/usr/bin/env python3
"""Test of the map editor's "Link hunts (Ligar hunts)" (O862, patch 0102) and server/tools/link_hunts.py.
mapeditor/tools/link_hunts_vectors.json is written by linkhunts_core_test.cpp --write from the core
editor/core/cinderslinkhunts.h: requests of synthetic maps (two rooms, the hole spots by the core's rule, the floor
below). Here each request runs through the real tool:

- a request the core expects to work writes result.json, <id>.otbm and <id>-plan.json; the two holes are the first
  spots of their lists whose tile below is a free walkable cave tile with a walkable tile south of it (world_gen's own
  test), each on the hunts' floor with its ladder right under it; the OTBM read back holds the cave tiles at the map's
  positions on the floor below, a ladder on each ladder tile, the two hole tiles with no ground and only the hole, no
  tile on a busy tile of the floor below; the same request gives the same bytes twice;
- the blocked request is refused with the busy tiles named and writes no OTBM;
- bad requests are refused with the reason (schema, floor 15, no spots, areas too far apart).

Needs luajit or lua5.3 (the area generator).

usage: python3 -I mapeditor/tools/link_hunts_test.py
"""
import copy
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

import link_hunts as LH  # noqa: E402
import otbm  # noqa: E402

checks = fails = 0


def ok(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print('FAIL', what)


def run(req, out):
    path = os.path.join(out, 'req.json')
    os.makedirs(out, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(req, f)
    code = LH.main([path, out])
    with open(os.path.join(out, 'result.json'), encoding='utf-8') as f:
        return code, json.load(f)


def tiles_of(path):
    """{(x, y, z): [ids]}: the inline ground first when there is one, then the item nodes"""
    m = otbm.load_otbm(path)
    t = m.tiles
    return {(int(t['x'][i]), int(t['y'][i]), int(t['z'][i])): [int(v) for v in m.stack(i)] for i in range(len(m))}


vectors = json.load(open(os.path.join(HERE, 'link_hunts_vectors.json'), encoding='utf-8'))['vectors']
ok(len(vectors) == 3 and sum(1 for v in vectors if v['ok']) == 2, 'two working requests and a blocked one')

tmp = tempfile.mkdtemp(prefix='link_hunts_test_')
try:
    for v in vectors:
        req = v['request']
        name = v['name']
        out = os.path.join(tmp, name)
        code, res = run(req, out)
        busy = LH.Busy(req['busy'])
        if not v['ok']:
            ok(code == 1 and not res['ok'] and 'busy tile' in res['error'], '%s: refused for the busy floor below: %s' % (name, res.get('error')))
            ok(not os.path.exists(os.path.join(out, '%s.otbm' % req['id'])), '%s: no OTBM when refused' % name)
            continue
        ok(code == 0 and res['ok'], '%s: links (%s)' % (name, res.get('error')))
        if not res['ok']:
            continue
        z = req['z']
        a = [tuple(p) for p in req['a']]
        b = [tuple(p) for p in req['b']]
        holes = [tuple(h) for h in res['holes']]
        ladders = [tuple(l) for l in res['ladders']]
        ok(holes[0][:2] in a and holes[1][:2] in b, '%s: a hole from each list' % name)
        ok(all(h[2] == z for h in holes), '%s: the holes on the hunts\' floor' % name)
        ok(all(l == (h[0], h[1], z + 1) for h, l in zip(holes, ladders)), '%s: a ladder right under each hole' % name)
        path = os.path.join(out, res['otbm'])
        tiles = tiles_of(path)
        cave = [k for k in tiles if k[2] == z + 1]
        top = [k for k in tiles if k[2] == z]
        ok(sorted(top) == sorted(holes), '%s: on the hunts\' floor only the two hole tiles' % name)
        for h in holes:
            ok(tiles[h] == [res['hole_id']], '%s: hole tile %s has no ground, only the hole' % (name, h))
        for l in ladders:
            t = tiles.get(l, [])
            ok(len(t) >= 2 and t[0] != res['ladder_id'] and t[-1] == res['ladder_id'], '%s: ladder on top of the cave tile %s' % (name, l))
            ok((l[0], l[1] + 1, l[2]) in tiles, '%s: a cave tile south of the ladder %s' % (name, l))
        ok(not any(busy.busy(k[0], k[1]) for k in cave), '%s: no tile on a busy tile of the floor below' % name)
        ok(len(cave) == res['tiles'] + res['frame'], '%s: cave and frame tiles counted' % name)
        cx, cy, cw, ch, cz = res['cave']
        ok(cz == z + 1 and all(cx - 10 <= k[0] < cx + cw + 10 and cy - 8 <= k[1] < cy + ch + 8 for k in cave),
           '%s: every tile in the cave\'s box and its frame' % name)
        # the earlier spots of the list were skipped only for the cave's own reason
        plan = json.load(open(os.path.join(out, '%s-plan.json' % req['id']), encoding='utf-8'))
        ok(plan['origin']['z'] == z + 1 and plan['zones'][0]['role'] == 'passage', '%s: the plan of world_gen.link_plan' % name)
        # deterministic
        code2, res2 = run(req, os.path.join(tmp, name + '_again'))
        ok(res2 == res, '%s: the same result twice' % name)
        ok(open(path, 'rb').read() == open(os.path.join(tmp, name + '_again', res['otbm']), 'rb').read(), '%s: the same bytes twice' % name)

    base = copy.deepcopy(next(v['request'] for v in vectors if v['ok']))
    cases = [
        ('schema', dict(base, schema='x'), 'schema'),
        ('floor 15', dict(base, z=15), 'z must be'),
        ('no spots', dict(base, a=[]), 'a must list'),
        ('busy rows', dict(base, busy=dict(base['busy'], rows=base['busy']['rows'][:-1])), 'busy must be'),
        ('far apart', dict(base, b=[[p[0] + 400, p[1]] for p in base['b']]), 'too far apart'),
    ]
    for label, req, words in cases:
        code, res = run(req, os.path.join(tmp, 'bad_' + label.replace(' ', '_')))
        ok(code == 1 and not res['ok'] and words in res['error'], 'refused: %s (%s)' % (label, res.get('error')))
    # a spot list whose tiles lie over no cave floor: no hole fits
    far = dict(base, a=[[base['a'][0][0] + 1000, base['a'][0][1]]] + base['a'])
    code, res = run(far, os.path.join(tmp, 'bad_far_spot'))
    ok(code == 1 and not res['ok'], 'refused: the best spot far off makes the cave too large (%s)' % res.get('error'))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('%d checks, %d failed' % (checks, fails))
sys.exit(1 if fails else 0)
