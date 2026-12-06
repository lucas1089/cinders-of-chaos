#!/usr/bin/env python3
"""python3 -I client/tools/sprites/gen_void_lip_test.py : the void lips of the sky floors (O906, pair 107). The table (72 rows,
ids 46502-46573, server +4000, six sets of the 12 planner pieces, the O857 face under the six pieces of the old void set), the
drawing (the same bytes twice, alpha 0 / 255, no black rim, the band narrow where the face hangs, the face kept under its pieces,
the craft bar), `check` on the repository, the ids file against areagen_config.lua `voidlip`, no art file read, and the build on
a synthetic pair: appended only, live pixel for pixel, refusals, pending before pair 107. Needs numpy and Pillow (the fx venv)."""
import hashlib
import os
import re
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_void_lip as V  # noqa: E402
import gen_ruined_heaven as G  # noqa: E402
import craft_fix as F  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402

sys.path.insert(0, os.path.join(V.ROOT, 'server', 'tools'))
import client_pair  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_table():
    rows = V.pieces()
    ok(len(rows) == 72, '72 pieces')
    ok([r['client_id'] for r in rows] == list(range(46502, 46574)), 'client ids 46502-46573 in order')
    ok(all(r['server_id'] == r['client_id'] + 4000 for r in rows), 'server id = client id + 4000')
    ok(V.table_errors(rows) == [], 'the table holds its rules')
    for s in V.SETS:
        mine = [r for r in rows if r['set'] == s]
        ok([r['piece'] for r in mine] == list(V.LIP), '%s: the 12 pieces in the planner order' % s)
        ok({r['piece']: r['face'] for r in mine if r['face']} == V.FACE_OF, '%s: the O857 face under the six old pieces' % s)
    ok(client_pair.PAIR_VOID_LIP == V.PAIR == 107, 'the gate is pair 107')
    ok(V.EXPECT_ITEMS + 1 == V.FIRST, 'appended right after the 46,501 items of pair 106')


def test_draw():
    a, b = V.draw_all(), V.draw_all()
    ok(all(V.digest(a[k]) == V.digest(b[k]) for k in a), 'the same bytes twice')
    ok(len({V.digest(x) for x in a.values()}) == 72, '72 different pictures')
    faces = {r['key']: r for r in G.pieces() if r['group'] == 'face'}
    gart = G.draw_all('p107')
    for r in V.pieces():
        fr = a[r['key']]
        ok(V.piece_problems(r, fr) == [], '%s: %s' % (r['key'], V.piece_problems(r, fr)))
        res = F.cc.measure(fr, 'border')
        ok(res is not None, '%s: measured by the craft bar' % r['key'])
        if r['face']:
            fk = [k for k, fr2 in faces.items() if fr2['piece'] == r['face']]
            ok(fk, '%s: the face %s is a ruined heaven piece' % (r['key'], r['face']))
            face = gart[fk[0]][0]
            ok(((face[..., 3] == 255) & (fr[0][..., 3] == 0)).sum() == 0, '%s: the face is kept under the lip' % r['key'])
    ok(V.join_problems(a) == [], 'the side bands meet themselves across the tile edge')
    # narrow band where the face hangs: the north piece covers less of the tile than the south piece (no face there)
    for s in V.SETS:
        n = V.lip_mask(V.SET_SEED[s], 'n').sum()
        so = V.lip_mask(V.SET_SEED[s], 's').sum()
        ok(n < so, '%s: the band is narrow on the face side (%d < %d px)' % (s, n, so))
    ok(V.check(quiet=True) == 0, 'check passes on the repository')


def test_config():
    cfg = open(os.path.join(V.ROOT, 'server', 'data', 'scripts', 'chaos', 'areagen_config.lua'), encoding='utf-8').read()
    block = cfg[cfg.index('\tvoidlip = {'):cfg.index('\tcryptkit = {')]
    ok('pair = 107' in block, 'areagen_config.lua voidlip: pair 107')
    for r in V.pieces():
        m = re.search(r'%s_voidedge = \{[^}]*\b%s = (\d+)' % (r['set'], r['piece']), block)
        ok(m and int(m.group(1)) == r['server_id'], '%s: areagen_config.lua names server id %d' % (r['key'], r['server_id']))


def test_no_art_read():
    src = open(os.path.join(HERE, 'gen_void_lip.py'), encoding='utf-8').read()
    body = src[src.index('def heaven_surface'):src.index('def digest')]
    ok('open(' not in body and 'Image.open' not in body, 'the drawing reads no file')
    ok('http' not in src and 'requests' not in src, 'no service')


def test_pair():
    c = t.Case()
    try:
        recs = [t.record({0: t.RED, 1: t.RED}), t.record({5: (200, 100, 50, 255)})]
        items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([2])])]       # 100, 101
        base = t.good_parts()
        dat, spr = c.pair(recs, items, base[2], base[3], base[4])
        md5 = hashlib.md5(open(dat, 'rb').read()).hexdigest()
        out = os.path.join(c.dir, 'out')
        quiet = lambda *a: None  # noqa: E731
        ok(V.build(dat, spr, out, want_md5=md5, first=102, expect=101) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(V.live(od, os_, first=102, assets=107) == [], 'live: the 72 pieces pixel for pixel')
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        new = cp.parse_dat(open(od, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 72, '72 items appended')
        ok(len(new['outfit']) == len(old['outfit']) and len(new['effect']) == len(old['effect'])
           and len(new['missile']) == len(old['missile']), 'outfits, effects and missiles untouched')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(V.live(dat, spr, first=102, assets=107, log=quiet) != [], 'live: the input pair is not the output')
        ok(V.live(dat, spr, first=102, assets=106, log=quiet) == [], 'live: pending before pair 107 is on windows-assets')
        out2 = os.path.join(c.dir, 'out2')
        V.build(dat, spr, out2, want_md5=md5, first=102, expect=101)
        ok(open(os.path.join(out2, 'Tibia.dat'), 'rb').read() == open(od, 'rb').read() and
           open(os.path.join(out2, 'Tibia.spr'), 'rb').read() == open(os_, 'rb').read(), 'same inputs, same pair')
        for kw, what in ((dict(), 'a dat that is not pair 106'), (dict(want_md5=md5, expect=46501), 'a wrong item count')):
            try:
                V.build(dat, spr, os.path.join(c.dir, 'o3'), **dict(dict(first=102, expect=101), **kw))
                ok(False, what + ' is refused')
            except SystemExit:
                ok(True, what + ' is refused')
    finally:
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_table, test_draw, test_config, test_no_art_read, test_pair):
    f()
print('gen_void_lip_test: OK (%d checks)' % N[0])
