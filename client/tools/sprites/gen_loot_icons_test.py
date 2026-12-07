#!/usr/bin/env python3
"""Tests of gen_loot_icons.py (O908): the committed names, table, sums and ids file; the cut (hard alpha, the mirror of a picture
lit from the right, the desaturation to the bar, a picture no form brings inside the bar is an out row); the table rules; the
pack scan (the backdrop folder skipped, a plain form that is the same file as its element form is one item, a missing icon
refused); the pair step on synthetic packs and a synthetic pair (items appended after the last item, the dat flags by
category, live, a changed pixel, the same bytes twice, refusals, pending). No pack art and no real pair:
python3 -I client/tools/sprites/gen_loot_icons_test.py (numpy, Pillow)."""
import csv
import io
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_loot_icons as G  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_committed():
    names = G.read_names()
    ok(G.name_errors(names) == [], 'the names file holds its rules: %s' % G.name_errors(names)[:3])
    ok(len(names) == 78 + 48 * 3, '78 clubs and 48 icons of each other pack are named')
    rows, outs = G.read_all()
    ok(G.table_errors(rows, outs) == [], 'the committed table holds its rules: %s' % G.table_errors(rows, outs)[:3])
    ok(len(rows) == 196 and rows[0]['client_id'] == 46574 and rows[-1]['client_id'] == 46769, '196 items at 46574..46769')
    ok(len(rows) + len(outs) == len(names), 'every name is a row or an out row')
    ok(G.check() == [], 'check passes on the repository: %s' % G.check()[:3])
    ok(all(r['tier'] in G.TIER_BAND and G.TIER_BAND[r['tier']][0] <= r['level'] <= G.TIER_BAND[r['tier']][1]
           for r in rows if r['kind'] == 'club'), 'club levels inside their tier band')
    ok(all(r['rows_off'] <= G.ALLOW for r in rows), 'every kept icon passes craft_check')
    ok(G.tier_level(dict(category='mace', variant='effect', n=1)) == ('boss', 400), 'an element form is a boss club')
    ok(G.tier_level(dict(category='mace', variant='plain', n=48)) == ('hunt', 500), 'the last plain shape at the top of the hunt band')
    ok(G.tier_level(dict(category='loot', variant='single', n=3)) == ('', ''), 'no tier for a material')
    bad = [dict(r) for r in rows]
    bad[0]['src'] = 'Icon1.png'
    ok(G.table_errors(bad, outs), 'src must be 12 hex')
    bad = [dict(r) for r in rows]
    bad[3]['level'] = 5
    ok(G.table_errors(bad, outs), 'a level off the rule')
    ok(G.table_errors(rows[1:], outs), 'a row missing')
    bad = [dict(r) for r in rows]
    bad[1]['src'] = bad[0]['src']
    ok(G.table_errors(bad, outs), 'two rows on one file')


def icon(seed, right=False, sat=1.0):
    a = np.zeros((32, 32, 4), np.uint8)
    yy, xx = np.mgrid[:32, :32]
    m = ((xx - 16) ** 2 / 90. + (yy - 17) ** 2 / 60.) <= 1
    base = np.array([110 + seed * 7 % 60, 80, 60], np.float64)
    base = base.mean() + (base - base.mean()) * sat
    lx = (xx - 16) / 12. if right else (16 - xx) / 12.
    sh = np.clip(1 + 0.45 * lx + 0.3 * (17 - yy) / 10., 0.3, 1.7)
    a[..., :3] = np.clip(base[None, None, :] * sh[..., None] + (seed % 5), 0, 255)
    a[..., 3] = m * 200
    return a


def test_cut():
    import craft_check as cc
    a = icon(1)
    p = G.prepare(a)
    ok(set(np.unique(p[..., 3]).tolist()) == {0, 255} and not p[p[..., 3] == 0].any(), 'hard alpha, no colour under clear')
    _, m0, _, _, _ = G.craft(icon(1), 'loot')
    _, m1, _, _, _ = G.craft(icon(1, right=True), 'loot')
    ok(m0 == 0 and m1 == 1, 'a picture lit from the right is mirrored, one lit from the left is not')
    top = 0.2
    a = G.prepare(icon(2, sat=3.0))
    d, k = G.desaturate(a, top)
    ok(k == 1 and cc.frame_metrics(d)['sat_mean'] < cc.frame_metrics(a)['sat_mean'] / 2, 'pulled toward its luma')
    ok(np.array_equal(d[..., 3], a[..., 3]), 'the alpha kept')
    d2, k2 = G.desaturate(d, 0.9)
    ok(k2 == 0 and np.array_equal(d, d2), 'a picture under the top is kept')
    _, _, _, f, off = G.craft(icon(3), 'relic')
    ok(f == '' and off > G.ALLOW, 'a synthetic blob no form brings inside the bar has no form (an out row)')


def write_packs(root, n=3):
    """four synthetic packs: clubs 1..n with an element form each (club 2's plain form the same file as its element form),
    and n icons of each other pack; a backdrop folder that must be skipped"""
    srcs = []
    names = []
    for cat, folder in (('mace', 'mace'), ('loot', 'loot'), ('relic', 'artifacts'), ('scroll', 'scrolls')):
        d = os.path.join(root, folder, 'PNG', 'Transperent')
        b = os.path.join(root, folder, 'PNG', 'Background')
        os.makedirs(d)
        os.makedirs(b)
        for i in range(1, n + 1):
            seed = 10 * len(srcs) + i
            Image.fromarray(icon(seed, right=(i == 1)), 'RGBA').save(os.path.join(d, 'Icon%d.png' % i))
            Image.fromarray(np.full((32, 32, 4), 255, np.uint8), 'RGBA').save(os.path.join(b, 'Icon%d.png' % i))
            if cat == 'mace':
                if i == 2:
                    shutil.copy(os.path.join(d, 'Icon2.png'), os.path.join(d, 'Icon2_no_effect.png'))
                    names.append(dict(category=cat, n=i, variant='single', key='club_%d' % i, name='Club %d' % i,
                                      name_pt='Clava %d' % i, element='fire', fit='1'))
                    continue
                Image.fromarray(icon(seed + 100), 'RGBA').save(os.path.join(d, 'Icon%d_no_effect.png' % i))
                names.append(dict(category=cat, n=i, variant='plain', key='club_%d' % i, name='Club %d' % i,
                                  name_pt='Clava %d' % i, element='ice', fit='2' if i == 3 else '1'))
                names.append(dict(category=cat, n=i, variant='effect', key='frost_club_%d' % i, name='Frost Club %d' % i,
                                  name_pt='Clava %d de Geada' % i, element='ice', fit='2' if i == 3 else '1'))
            else:
                names.append(dict(category=cat, n=i, variant='single', key='%s_%d' % (cat, i), name='%s %d' % (cat.title(), i),
                                  name_pt='%s %d pt' % (cat.title(), i), element='', fit=''))
        srcs.append('%s=%s' % (cat, os.path.join(root, folder)))
    return srcs, names


def synthetic_pair(items=3200):
    import struct
    import import_art_things as iat
    import check_pair_test as T
    recs = [iat.encode_sprite(np.full((32, 32, 4), 200, np.uint8)), iat.encode_sprite(np.full((32, 32, 4), 90, np.uint8))]
    name = b'club'
    market = struct.pack('<HHHH', 20, 3270, 3270, len(name)) + name + struct.pack('<HH', 0, 0)
    club = bytes([7, 17, 33]) + struct.pack('<H', 6) + bytes([34]) + market + bytes([254])  # multiuse pickupable cloth market usable
    its = [T.entry(club if i + 100 == 3270 else bytes([17]), [T.group([1])]) for i in range(items)]
    effs = [T.entry(b'', [T.group([2])])]
    miss = [T.entry(b'', [T.group([1])])]
    outfits = [T.entry(b'', [T.group([1] * 4, px=4, gtype=0)], outfit=True)]
    return T.Case().pair(recs, its, outfits, effs, miss)


def test_pair_step():
    from datspr import Dat
    tmp = tempfile.mkdtemp(prefix='looticons_test_')
    keep = (G.FIRST, G.EXPECT_ITEMS, G.ALLOW)
    try:
        srcs, names = write_packs(os.path.join(tmp, 'packs'))
        ok(G.name_errors(names) == [], 'the synthetic names hold the rules: %s' % G.name_errors(names))
        G.FIRST, G.EXPECT_ITEMS = 3300, 3299
        rows, outs, drawn = G.collect(srcs, names)
        ok(not rows and len(outs) == len(names), 'with the real bar every synthetic blob is an out row')
        G.ALLOW = 99                                             # the pair step on pictures that pass a wide bar
        rows, outs, drawn = G.collect(srcs, names)
        ok(len(rows) == 3 + 2 + 9 and not outs, '5 clubs (club 2 one item: its plain file is its element file) and 9 icons: %d'
           % len(rows))
        ok(G.table_errors(rows, outs, names) == [], 'the table rules: %s' % G.table_errors(rows, outs, names)[:3])
        ok([r['client_id'] for r in rows] == list(range(3300, 3300 + len(rows))), 'client ids after the last item')
        ok(sum(r['mirror'] for r in rows) >= 4, 'the icons lit from the right are mirrored')
        by = {r['key']: r for r in rows}
        ok(by['club_1']['tier'] == 'hunt' and by['frost_club_1']['tier'] == 'boss', 'plain hunt, element form boss')
        table, sums = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums')
        open(table, 'w', encoding='utf-8', newline='').write(G.table_text(rows, outs))
        open(sums, 'w', encoding='utf-8', newline='').write(G.sums_text(rows, drawn))
        ok(G.read_all(table) == (rows, outs) or [r['key'] for r in G.read_table(table)] == [r['key'] for r in rows],
           'the table reads back')
        dat, spr = synthetic_pair()
        logs = []
        o1 = os.path.join(tmp, 'o1')
        G.build(dat, spr, o1, srcs, table=table, sums=sums, expect=3299, log=logs.append)
        ok(any('live on the output: OK' in s for s in logs), 'build and live: %s' % logs[-3:])
        nd, od = Dat(os.path.join(o1, 'Tibia.dat')), Dat(dat)
        ok(len(nd.items) == len(od.items) + len(rows), '%d items appended' % len(rows))
        probs, pend = G.live(os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), table, sums, pending_ok=False)
        ok(probs == [] and pend == [], 'live on the built pair: %s' % probs[:3])
        probs, pend = G.live(dat, spr, table, sums, pending_ok=True)
        ok(probs == [] and len(pend) == len(rows), 'live: the input pair is pending while the assets are older')
        probs, pend = G.live(dat, spr, table, sums, pending_ok=False)
        ok(probs and 'not in it' in probs[0], 'live: the input pair fails once the pair is due')
        o2 = os.path.join(tmp, 'o2')
        G.build(dat, spr, o2, srcs, table=table, sums=sums, expect=3299, log=logs.append)
        ok(open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read() and
           open(os.path.join(o1, 'Tibia.dat'), 'rb').read() == open(os.path.join(o2, 'Tibia.dat'), 'rb').read(),
           'the same bytes twice')
        lines = open(sums).read().splitlines()
        open(sums, 'w').write('\n'.join(lines[:-1] + ['0' * 64 + lines[-1][64:]]) + '\n')
        probs, _ = G.live(os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), table, sums, pending_ok=False)
        ok(any('differs from the sums' in p for p in probs), 'live: a changed pixel is found')
        try:
            G.build(dat, spr, os.path.join(tmp, 'r1'), srcs, table=table, sums=sums, expect=3299, log=logs.append)
            ok(False, 'a picture off its sum is refused')
        except G.PackError:
            pass
        open(sums, 'w', encoding='utf-8', newline='').write(G.sums_text(rows, drawn))
        try:
            G.build(dat, spr, os.path.join(tmp, 'r2'), srcs, table=table, sums=sums, expect=3298, log=logs.append)
            ok(False, 'a pair whose items end elsewhere is refused')
        except SystemExit as e:
            ok('refused' in str(e), 'refused: %s' % e)
        os.remove(os.path.join(tmp, 'packs', 'loot', 'PNG', 'Transperent', 'Icon3.png'))
        try:
            G.collect(srcs, names)
            ok(False, 'a missing icon is refused')
        except G.PackError as e:
            ok('missing' in str(e), 'a missing icon is refused: %s' % e)
        try:
            G.parse_src(['wands=' + tmp])
            ok(False, 'an unknown category is refused')
        except G.PackError:
            pass
    finally:
        G.FIRST, G.EXPECT_ITEMS, G.ALLOW = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_cut()
    test_pair_step()
    print('gen_loot_icons_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
