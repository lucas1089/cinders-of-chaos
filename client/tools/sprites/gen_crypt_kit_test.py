#!/usr/bin/env python3
"""Tests of gen_crypt_kit.py (O886): the table rules, the committed table, sums, ids file and wire table current, every piece holds
its rules (alpha 0 / 255 and 144 only on a lit glow, the crypt palette, no lone pixel, speck or hole, the statue inside the O728
lean band, four different phases of a lit piece), the grounds join their variants and the border sides repeat, the same bytes
twice, the words file names every drop, the drops are the only files read, the snap keeps bone out of the warm ramps, and
`build` / `live` on a small synthetic pair (112 items appended, a pair of another md5 or item count refused). No real pair:
python3 -I client/tools/sprites/gen_crypt_kit_test.py (numpy, Pillow)."""
import hashlib
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_crypt_kit as G  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402
import oblique_lean as OL  # noqa: E402

sys.path.insert(0, os.path.join(G.ROOT, 'server', 'tools'))
import client_pair  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_table():
    rows = G.pieces()
    ok(G.table_errors(rows) == [], 'the table holds its rules: %s' % G.table_errors(rows))
    ok(len(rows) == 112 and [r['client_id'] for r in rows] == list(range(46363, 46475)), '112 pieces at 46363..46474')
    ok([r['server_id'] for r in rows] == [r['client_id'] + 4000 for r in rows], 'server id = client id + 4000')
    ok(G.FIRST == G.EXPECT_ITEMS + 1 == 46363 and G.PAIR == 105 == client_pair.PAIR_CRYPT_KIT,
       'appended after the 46,362 items of pair 104, joins pair 105 (client_pair.PAIR_CRYPT_KIT)')
    groups = {}
    for r in rows:
        groups[r['group']] = groups.get(r['group'], 0) + 1
    ok(groups == {'ground': 15, 'border': 48, 'wall': 12, 'door': 6, 'decor': 25, 'lit': 6}, 'groups %s' % groups)
    ok(all(r['name'].startswith('crypt ') for r in rows) and len({r['name'] for r in rows}) == 112, 'names "crypt ...", none twice')
    ok(G.words_errors(rows) == [], 'every PixelLab drop has its words: %s' % G.words_errors(rows))
    drops = sorted(r['source'][len('pixellab:'):] for r in rows if r['source'].startswith('pixellab:'))
    ok(len(drops) == len(set(drops)) and all(os.path.exists(os.path.join(G.DROPS, d)) for d in drops), 'the drops are committed')
    ok(G.check(quiet=True) == 0, '`check` passes: table, sums, ids file, wire table, every piece')


def test_draw():
    arts = G.draw_all()
    rows = {r['key']: r for r in G.pieces()}
    G._DRAWN.clear()
    again = G.draw_all()
    ok(all(G.digest(arts[k]) == G.digest(again[k]) for k in arts), 'the same bytes twice')
    for k, r in rows.items():
        ok(G.piece_problems(r, arts[k]) == [], '%s: %s' % (k, G.piece_problems(r, arts[k])))
    ok(G.seam_problems(arts) == [], 'grounds and borders join: %s' % G.seam_problems(arts))
    lean = OL.lean(arts['statue'][0])
    ok(lean is not None and OL.LEAN[0] <= lean <= OL.LEAN[1], 'the statue leans %s, inside the O728 band' % lean)
    for k in G.LIT_KEYS:
        ok(len(arts[k]) == 4 and len({G.digest([f]) for f in arts[k]}) == 4, '%s flickers in four different phases' % k)
        ok(int(rows[k]['light_level']) > 0, '%s carries a light' % k)
    warm = {G.RH.unhex(h) for m in G.WARM for h in G.PALETTE['ramps'][m]}
    for k in ('bone_pile', 'skull_pile', 'bones_scattered', 'skeleton_slumped', 'statue'):
        a = arts[k][0]
        cols = {tuple(c) for c in a[a[..., 3] > 0][:, :3].tolist()}
        ok(not cols & warm, '%s keeps out of the flame and brass ramps' % k)


def test_snap():
    a = np.zeros((4, 4, 4), np.uint8)
    a[..., :3] = (214, 188, 120)      # a yellowed bone colour next to brass
    a[..., 3] = 255
    warm = {G.RH.unhex(h) for m in G.WARM for h in G.PALETTE['ramps'][m]}
    ok(tuple(G.snap(a)[0, 0, :3].tolist()) not in warm, 'without warm the snap never picks brass or flame')
    ok(tuple(G.snap(a, warm=True)[0, 0, :3].tolist()) in G.colours(), 'with warm it picks a palette colour')
    a[0, 0, 3] = 100
    ok(set(np.unique(G.snap(a)[..., 3]).tolist()) <= {0, 255}, 'the snap gives hard alpha')


def test_files_read():
    src = open(os.path.join(HERE, 'gen_crypt_kit.py'), encoding='utf-8').read()
    ok('http' not in src.replace('https://claude', '') and 'requests' not in src, 'no service')
    ok(src.count('Image.open(') == 1 and 'def load_drop' in src, 'the drops (load_drop) are the only pictures read')


def synthetic():
    recs = [t.record({0: t.RED, 1: t.RED, 40: (10, 20, 30, 255)}), t.record({5: (200, 100, 50, 128)}),
            t.record({0: t.YELLOW, 1: t.RED}), t.record({100 + k: (10 * k, 2, 3, 255) for k in range(20)}),
            t.record({200: (9, 9, 9, 255)}), t.record({300: (7, 7, 7, 255)})]
    items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([4])])]       # 100, 101
    base = t.good_parts()
    return recs, items, base[2], base[3], base[4]


def test_pair():
    c = t.Case()
    try:
        recs, items, outfits, effects, missiles = synthetic()
        dat, spr = c.pair(recs, items, outfits, effects, missiles)
        md5 = hashlib.md5(open(dat, 'rb').read()).hexdigest()
        out = os.path.join(c.dir, 'out')
        ok(G.build(dat, spr, out, want_md5=md5, first=102, expect=101) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, first=102, assets=105) == [], 'live: the pair holds the 112 pieces pixel for pixel')
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        new = cp.parse_dat(open(od, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 112, '112 items appended')
        ok(len(new['outfit']) == len(old['outfit']) and len(new['effect']) == len(old['effect'])
           and len(new['missile']) == len(old['missile']), 'outfits, effects and missiles untouched')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(G.live(dat, spr, first=102, assets=105), 'live: the input pair is not the output')
        ok(G.live(dat, spr, first=102, assets=104, log=lambda *a: None) == [], 'live: pending before pair 105')
        out2 = os.path.join(c.dir, 'out2')
        G.build(dat, spr, out2, want_md5=md5, first=102, expect=101)
        ok(open(os.path.join(out2, 'Tibia.dat'), 'rb').read() == open(od, 'rb').read() and
           open(os.path.join(out2, 'Tibia.spr'), 'rb').read() == open(os_, 'rb').read(), 'same inputs, same pair')
        for kw, what in ((dict(), 'a dat that is not pair 104'), (dict(want_md5=md5, expect=46362), 'a wrong item count')):
            try:
                G.build(dat, spr, os.path.join(c.dir, 'o3'), **dict(dict(first=102, expect=101), **kw))
                ok(False, what + ' is refused')
            except SystemExit:
                ok(True, what + ' is refused')
    finally:
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_table, test_draw, test_snap, test_files_read, test_pair):
    f()
print('gen_crypt_kit_test: OK (%d checks)' % N[0])
