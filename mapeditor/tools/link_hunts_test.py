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
- bad requests are refused with the reason (schema, floor 15, no spots, areas too far apart);
- a chain (O865, patch 0107): three rooms in a row and four in a bend give one OTBM with two holes and two ladders a
  link, each hole from its link's lists, the holes of a middle area apart, no cave tile on another link's cave tile,
  one plan a link, the same bytes twice; the chain blocked under its second link is refused naming link 2; bad chain
  requests (no links, nine areas, a link with no spots) are refused.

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
pairs = [v for v in vectors if v['request']['schema'] == LH.SCHEMA]
chains = [v for v in vectors if v['request']['schema'] == LH.CHAIN_SCHEMA]
ok(len(pairs) == 3 and sum(1 for v in pairs if v['ok']) == 2, 'two working requests and a blocked one')
ok(len(chains) == 3 and sum(1 for v in chains if v['ok']) == 2, 'two working chains and a blocked one')

tmp = tempfile.mkdtemp(prefix='link_hunts_test_')
try:
    for v in pairs:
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

    # ---- chains (O865)
    for v in chains:
        req = v['request']
        name = v['name']
        out = os.path.join(tmp, name)
        code, res = run(req, out)
        n = len(req['links'])
        if not v['ok']:
            ok(code == 1 and not res['ok'] and res['error'].startswith('link 2: ') and 'busy tile' in res['error'],
               '%s: refused at link 2 for the busy floor below: %s' % (name, res.get('error')))
            ok(not os.path.exists(os.path.join(out, '%s.otbm' % req['id'])), '%s: no OTBM when refused' % name)
            continue
        ok(code == 0 and res['ok'], '%s: links (%s)' % (name, res.get('error')))
        if not res['ok']:
            continue
        z = req['z']
        holes = [tuple(h) for h in res['holes']]
        ladders = [tuple(l) for l in res['ladders']]
        ok(res['links'] == n and len(holes) == 2 * n and len(ladders) == 2 * n and len(res['caves']) == n,
           '%s: two holes and ladders and a cave a link' % name)
        for k, ln in enumerate(req['links']):
            ok(holes[2 * k][:2] in [tuple(p) for p in ln['a']] and holes[2 * k + 1][:2] in [tuple(p) for p in ln['b']],
               '%s: link %d takes a hole from each of its lists' % (name, k + 1))
        for k in range(1, n):
            h1, h2 = holes[2 * k - 1], holes[2 * k]
            ok(max(abs(h1[0] - h2[0]), abs(h1[1] - h2[1])) >= LH.HOLE_GAP, '%s: the middle area %d\'s holes apart' % (name, k + 1))
        ok(len(set(holes)) == len(holes), '%s: no hole twice' % name)
        ok(all(h[2] == z for h in holes) and all(l == (h[0], h[1], z + 1) for h, l in zip(holes, ladders)),
           '%s: the holes on the hunts\' floor, a ladder right under each' % name)
        path = os.path.join(out, res['otbm'])
        tiles = tiles_of(path)
        ok(sorted(k for k in tiles if k[2] == z) == sorted(holes), '%s: on the hunts\' floor only the hole tiles' % name)
        for l in ladders:
            ok(tiles.get(l, [None])[-1] == res['ladder_id'], '%s: ladder on top of the cave tile %s' % (name, l))
        busy = LH.Busy(req['busy'])
        cave = [k for k in tiles if k[2] == z + 1]
        ok(not any(busy.busy(k[0], k[1]) for k in cave), '%s: no tile on a busy tile of the floor below' % name)
        for k in range(n):
            ok(os.path.exists(os.path.join(out, '%s_%d-plan.json' % (req['id'], k + 1))), '%s: the plan of link %d' % (name, k + 1))
        # each link's cave tiles stay its own: the links compiled alone over the tiles before them
        code2, res2 = run(req, os.path.join(tmp, name + '_again'))
        ok(res2 == res, '%s: the same result twice' % name)
        ok(open(path, 'rb').read() == open(os.path.join(tmp, name + '_again', res['otbm']), 'rb').read(), '%s: the same bytes twice' % name)
    # no cave tile of one link under another's: replay the links and keep each one's cave tiles
    v = chains[0]
    req = v['request']
    seen = {}
    rows = [list(r) for r in req['busy']['rows']]
    b0 = req['busy']
    for k, ln in enumerate(req['links']):
        sub = dict(req, schema=LH.SCHEMA, id='%s_%d' % (req['id'], k + 1), name='%s %d' % (req['name'], k + 1),
                   seed=LH.link_seed(req['seed'], k), a=ln['a'], b=ln['b'], busy=dict(b0, rows=[''.join(r) for r in rows]))
        sub.pop('links')
        res, t, _p = LH.link(sub, log=lambda *a: None)
        mine = [kk for kk, tile in t.items() if kk[2] == req['z'] + 1 and not tile.get('frame')]
        ok(not any(kk in seen for kk in mine), 'chain_row: link %d covers no cave tile of a link before it' % (k + 1))
        for kk in mine:
            seen[kk] = k
            rows[kk[1] - b0['y0']][kk[0] - b0['x0']] = '1'
        break_after = k
    ok(break_after == len(req['links']) - 1, 'chain_row: every link replayed')
    ok(LH.link_seed(5, 0) == 5 and LH.link_seed(5, 1) == 7924 and LH.link_seed(2000000000, 1) == 7919, 'link seeds stay 1-2000000000')

    base = copy.deepcopy(chains[0]['request'])
    cases = [
        ('chain schema', dict(base, schema='x'), 'schema'),
        ('no links', dict(base, links=[]), 'links must list 1-7'),
        ('nine areas', dict(base, links=base['links'] * 4), 'links must list 1-7'),
        ('a link with no spots', dict(base, links=[base['links'][0], dict(base['links'][1], b=[])]), 'link 2: b must list'),
        ('chain floor 15', dict(base, z=15), 'z must be'),
    ]
    for label, req, words in cases:
        code, res = run(req, os.path.join(tmp, 'bad_' + label.replace(' ', '_')))
        ok(code == 1 and not res['ok'] and words in res['error'], 'refused: %s (%s)' % (label, res.get('error')))
    # the second link's spots all next to the first link's hole in the middle area: refused, named
    tight = copy.deepcopy(base)
    code, res = run(tight, os.path.join(tmp, 'tight_probe'))
    mid = res['holes'][1]
    tight['links'][1]['a'] = [[mid[0] + 1, mid[1]], [mid[0], mid[1] + 2]]
    code, res = run(tight, os.path.join(tmp, 'bad_tight'))
    ok(code == 1 and not res['ok'] and res['error'].startswith('link 2: no hole spot of area A lies apart'),
       'refused: the middle area\'s second hole next to the first (%s)' % res.get('error'))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('%d checks, %d failed' % (checks, fails))
sys.exit(1 if fails else 0)
