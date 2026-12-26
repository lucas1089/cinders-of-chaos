#!/usr/bin/env python3
"""Tests of the realms drawn by code in the area planner: the abyss and the astral heaven (O1121, areagen_config.lua `tworealms`), the
land of rot and the blighted crypt (O1170, `rotrealms`; server/README.md): the six biomes of each exist from its client pair on and not before, a hunt plan of each open biome and a dungeon of
each hall compile with no QA error, every walkable tile is reached, the map tile audit and the look audit are clean, the tiles hold the
realm's own grounds only, the same bytes come twice. Needs luajit and numpy.

usage: python3 -I server/tools/area_plan_tworealms_test.py [PAIR]        # one set only: 123 or 125
       python3 -I server/tools/area_plan_tworealms_test.py picture BIOME OUT.png     # the plan drawn from the committed sheets
"""
import csv
import hashlib
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import audit_map_plans as AMP  # noqa: E402
import audit_map_tiles as AMT  # noqa: E402
import audit_plan_look as APL  # noqa: E402
import client_pair  # noqa: E402

# client pair: (its themes, the key prefix of their grounds)
SETS = {client_pair.PAIR_FORGE_OBJECTS: {'burning_abyss': 'ab_', 'astral_heaven': 'as_'}, client_pair.PAIR_ROT: {'rot_land': 'rl_', 'blight_crypt': 'tc_'}}
KINDS = ('', '_cave', '_hall')
MONSTERS = {'b': ('Cinderclaw', 'Infernal Demon'), 'a': ('Hellhunter Pyrarch', 'Infernal Demon')}
fails = checks = 0


def ok(cond, what):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print('FAIL', what)


def pair_of(biome):
    return next(pair for pair, themes in SETS.items() if any(biome.startswith(t) for t in themes))


def plan(biome):
    """a hunt of three zones, or of three rooms in a hall"""
    m = MONSTERS['a' if biome.startswith('a') else 'b']
    zones = [{'id': 'camp', 'floor': 1, 'shape': 'room', 'size': 'small', 'place': 'southwest', 'role': 'camp', 'pz': True},
             {'id': 'field', 'floor': 1, 'shape': 'room', 'size': 'large', 'place': 'northwest'},
             {'id': 'deep', 'floor': 1, 'shape': 'room', 'size': 'large', 'place': 'east'}]
    return {'schema': 'chaos-area-plan/1', 'id': 'o1121_' + biome, 'name': 'Realm Test', 'biome': biome, 'size': [80, 64], 'floors': 1,
            'level': [300, 480], 'seed': 1121, 'repair_reach': True, 'decoration': 'normal', 'light': 'normal', 'zones': zones,
            'paths': [{'from': 'camp', 'to': 'field', 'width': 3}, {'from': 'field', 'to': 'deep', 'width': 3}],
            'entry': {'zone': 'camp'}, 'exit': {'zone': 'camp'},
            'spawns': [{'zone': 'field', 'monster': m[0], 'count': 14, 'pack': 2, 'respawn': 90},
                       {'zone': 'deep', 'monster': m[1], 'count': 12, 'respawn': 120}]}


def digest(r):
    return hashlib.sha256(r['otbm'] + r['frame_otbm'] + r['spawn_xml'].encode()).hexdigest()


def rows():
    with open(os.path.join(ROOT, 'server', 'data', 'items', 'forge_objects.csv'), encoding='utf-8', newline='') as f:
        return {int(r['server_id']): r for r in csv.DictReader(f)}


def tests(only=None):
    ids = rows()
    for PAIR, themes in SETS.items():
        if only in (None, str(PAIR)):
            tests_of(PAIR, themes, ids)
    print('realms drawn by code in the planner: %d checks, %d failed' % (checks, fails))
    return 1 if fails or not checks else 0


def tests_of(PAIR, themes, ids):
    names = [t + k for t in themes for k in KINDS]
    old, new = set(C.catalogue(client_pair=PAIR - 1)['biomes']), set(C.catalogue(client_pair=PAIR)['biomes'])
    ok(new - old == set(names), 'the pair brings the six biomes and nothing else: %s' % sorted(new ^ old))
    for biome in names:
        p = plan(biome)
        r = PC.compile_plan(p, client_pair=PAIR)
        ok(not [m for l, m in r['qa'] if l == 'ERROR'], '%s: QA %s' % (biome, [q for q in r['qa'] if q[0] == 'ERROR'][:3]))
        ok(digest(r) == digest(PC.compile_plan(p, client_pair=PAIR)), biome + ': the same bytes twice')
        tiles = r['tiles']
        side = next(s for t, s in themes.items() if biome.startswith(t))
        used = {t['ground'] for t in tiles.values()}
        stray = sorted(g for g in used if ids.get(g, {'key': ''})['key'][:3] != side)
        ok(not stray, '%s: grounds of another set: %s' % (biome, stray[:5]))
        ok(len(used) >= 2, biome + ': more than one floor')
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, p['id'] + '.json')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(p, f)
            found = AMP.audit_plan(path, log=lambda *_a: None, client_pair=PAIR)[1]
            bad = {c: next(iter(found.rows(c))) for c in AMT.CODES if found.count(c)}
            ok(not bad, '%s: map tile audit %s' % (biome, bad))
            look = APL.audit_plan(path, client_pair=PAIR)[1]
            ok(not look, '%s: look audit %s' % (biome, list(look)[:4]))

def picture(biome, out):
    import numpy as np
    from PIL import Image
    sys.path.insert(0, os.path.join(ROOT, 'client', 'tools', 'sprites'))
    import gen_rot_realms as R
    import gen_two_realms as T
    r = PC.compile_plan(plan(biome), client_pair=pair_of(biome))
    ids, objs, art = rows(), {o['key']: o for o, _h in T.plan() + R.plan()}, {}
    tiles = {k: v for src in (r['frame'], r['tiles']) for k, v in src.items()}
    xs, ys = [k[0] for k in tiles], [k[1] for k in tiles]
    x0, y0 = min(xs), min(ys)
    img = np.zeros(((max(ys) - y0 + 1) * 32, (max(xs) - x0 + 1) * 32, 3), np.uint8)
    unknown = set()

    def put(sid, x, y):
        o = objs.get(ids.get(sid, {'key': ''})['key'])
        if o is None:
            unknown.add(sid)
            return
        a = art.setdefault(o['key'], T.load(o))
        px, py = o['patterns']
        n, w, h = (y % py) * px + x % px, o['w'] * 32, o['h'] * 32
        left, top = (x - x0 + 1) * 32 - w, (y - y0 + 1) * 32 - h
        a = a[n * h + max(0, -top):n * h + h, max(0, -left):w]
        m = a[..., 3] > 0
        img[max(0, top):top + h, max(0, left):left + w][m] = a[..., :3][m]

    def items(k):
        return [i for i, _attrs in tiles[k]['items']]
    order = sorted(tiles, key=lambda k: (k[1], k[0]))
    for k in order:
        put(tiles[k]['ground'], k[0], k[1])
        for i in items(k):
            if ids.get(i, {'kind': ''})['kind'] == 'border':
                put(i, k[0], k[1])
    for k in order:
        for i in items(k):
            if ids.get(i, {'kind': ''})['kind'] != 'border':
                put(i, k[0], k[1])
    Image.fromarray(img).save(out)
    print(out, img.shape, 'not drawn:', sorted(unknown))
    return 0


if __name__ == '__main__':
    raise SystemExit(picture(*sys.argv[2:4]) if sys.argv[1:2] == ['picture'] else tests(*sys.argv[1:2]))
