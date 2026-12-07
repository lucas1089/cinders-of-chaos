#!/usr/bin/env python3
"""Tests of gen_loot_icons2.py (O914): the committed names, table, sums and ids file; the cut (the hard alpha at 128 and
nothing else, a treasure piece cut from its sheet by its box and set on the cell's foot, a box that cuts art refused); the
name and table rules; the pack scan (a Background folder skipped, the plain staff form, a missing icon refused, two items of one
picture refused); the pair step on ten synthetic packs and a synthetic pair (items appended after the last item, the dat flags
by category, live, a changed pixel, the same bytes twice, refusals, pending). No pack art and no real pair:
python3 -I client/tools/sprites/gen_loot_icons2_test.py (numpy, Pillow)."""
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
import gen_loot_icons2 as G  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_committed():
    names = G.read_names()
    ok(G.name_errors(names) == [], 'the names file holds its rules: %s' % G.name_errors(names)[:3])
    ok(len(names) == 576 == sum(G.COUNTS.values()), '576 icons are named')
    rows = G.read_table()
    ok(G.table_errors(rows) == [], 'the committed table holds its rules: %s' % G.table_errors(rows)[:3])
    ok(rows[0]['client_id'] == 47423 and rows[-1]['client_id'] == 47998 and rows[-1]['server_id'] == 51998,
       '576 items at 47423..47998, server 51423..51998')
    ok(G.check() == [], 'check passes on the repository: %s' % G.check()[:3])
    ok(G.FIRST == G.EXPECT_ITEMS + 1 == 47423, 'the items start after item 47422 of pair 112')
    ok(G.FLAGS['gem'] == 'stackable pickupable' and G.FLAGS['staff'] == 'pickupable', 'the dat flags by category')
    pots = [r for r in names if r['category'] == 'potion']
    ok(len({p['ref'].split('/')[0] for p in pots}) == 10, 'ten potion colour families')
    ok('epic' not in ' '.join(r['key'] for r in names), 'no 16 px weapon icon')
    ok(not any('chest' in r['key'] for r in names if r['category'] == 'treasure'), 'no chest (a later pair)')
    for p in (G.TABLE, G.SUMS, G.NAMES, G.IDS_LUA, os.path.join(HERE, 'gen_loot_icons2.py'), os.path.abspath(__file__)):
        ok(not G.names_pack(open(p, encoding='utf-8').read()), 'no pack name in ' + os.path.basename(p))
    bad = [dict(r) for r in rows]
    bad[0]['src'] = 'Icon1.png'
    ok(G.table_errors(bad), 'src must be 12 hex')
    bad = [dict(r) for r in rows]
    bad[3]['server_id'] = 5
    ok(G.table_errors(bad), 'a server id off the rule')
    bad = [dict(r) for r in rows]
    bad[4]['name'] = 'Another Name'
    ok(G.table_errors(bad), 'a name that is not the names file')
    ok(G.table_errors(rows[1:]), 'a row missing')
    bad = [dict(r) for r in rows]
    bad[1]['src'] = bad[0]['src']
    ok(G.table_errors(bad), 'two rows on one file')
    nb = [dict(r) for r in names]
    nb[1]['name'] = nb[0]['name'].upper()
    ok(G.name_errors(nb), 'a name twice (case does not count)')
    nb = [dict(r) for r in names]
    nb[0]['ref'] = 'x'
    ok(G.name_errors(nb), 'a ref off its form')
    ok(G.name_errors(names[1:]), 'a count off')
    nb = [dict(r) for r in names]
    pi = [i for i, r in enumerate(nb) if r['category'] == 'potion']
    nb[pi[1]]['ref'] = nb[pi[1]]['ref'].split('/')[0] + '/' + nb[pi[0]]['ref'].split('/')[1]
    ok(G.name_errors(nb), 'a potion shape twice')


def icon(seed, size=32):
    a = np.zeros((size, size, 4), np.uint8)
    yy, xx = np.mgrid[:size, :size]
    m = ((xx - 16) ** 2 / (40. + seed % 50) + (yy - 17) ** 2 / 60.) <= 1
    a[..., 0] = 60 + seed * 7 % 180
    a[..., 1] = 40 + seed * 13 % 200
    a[..., 2] = 90
    a[..., 3] = np.where(m, 220, 0)
    a[0, 0] = (255, 255, 255, 100)                     # a faint pixel the cut takes away
    return a


def test_cut():
    a = icon(1)
    p = G.prepare(a)
    ok(set(np.unique(p[..., 3]).tolist()) == {0, 255} and not p[p[..., 3] == 0].any(), 'hard alpha, no colour under clear')
    on = a[..., 3] >= 128
    ok(np.array_equal(p[on][:, :3], a[on][:, :3]), 'the colours of the kept pixels are not touched')
    sheet = np.zeros((40, 60, 4), np.uint8)
    sheet[5:15, 4:12] = (200, 160, 40, 255)
    sheet[16, 6] = (200, 160, 40, 255)                 # joined to the piece within 2 px
    sheet[5:15, 30:40] = (90, 90, 200, 255)            # another piece, outside the box
    c = G.treasure_cut(sheet, 'a:4,5,8,12')
    ys, xs = np.nonzero(c[..., 3])
    ok(c.shape == (32, 32, 4) and ys.max() == 32 - G.TREASURE_FOOT - 1, 'the piece stands on the cell foot')
    ok(abs((xs.min() + xs.max()) / 2 - 15.5) <= 1 and not (c[..., 2] == 200).any(), 'centred, the other piece left out')
    try:
        G.treasure_cut(sheet, 'a:4,5,8,9')
        ok(False, 'a box that cuts the art is refused')
    except G.PackError:
        pass
    big = np.zeros((60, 60, 4), np.uint8)
    big[2:40, 2:40] = 255
    try:
        G.treasure_cut(big, 'a:2,2,38,38')
        ok(False, 'a piece that does not fit the cell is refused')
    except G.PackError:
        pass


SMALL = {'staff': 3, 'sigil': 2, 'undead': 2, 'demon': 2, 'bone': 2, 'craft': 2, 'gem': 2, 'armour': 2, 'potion': 2,
         'treasure': 2}


def write_packs(root):
    """ten synthetic packs with SMALL icons each and their names; a Background folder that must be skipped"""
    srcs, names, seed = [], [], 0
    for cat in G.CATEGORIES:
        d = os.path.join(root, cat, 'PNG', 'Transperent')
        b = os.path.join(root, cat, 'PNG', 'Background')
        os.makedirs(d)
        os.makedirs(b)
        refs = []
        if cat == 'staff':
            refs = [('1', 'Icon1.png'), ('1n', 'Icon1_no_effect.png'), ('2', 'Icon2.png')]
        elif cat == 'armour':
            refs = [('01', 'icons_14_1.png'), ('100', 'icons_14_100.png')]
        elif cat == 'potion':
            refs = [('1/01', 'Icons_12_1_1.png'), ('3/02', 'Icons_12_3_2.png')]
        elif cat == 'treasure':
            for stem, colour in (('Icons', (220, 180, 40)), ('Objects', (160, 160, 170))):
                s = np.zeros((40, 40, 4), np.uint8)
                s[6:20, 5:17] = colour + (255,)
                Image.fromarray(s, 'RGBA').save(os.path.join(d, stem + '.png'))
            refs = [('a:5,6,12,14', None), ('b:5,6,12,14', None)]
        else:
            refs = [('%d' % i, 'Icon%d.png' % i) for i in (1, 2)]
        for ref, fn in refs:
            seed += 1
            if fn:
                Image.fromarray(icon(seed), 'RGBA').save(os.path.join(d, fn))
                Image.fromarray(np.full((32, 32, 4), 255, np.uint8), 'RGBA').save(os.path.join(b, fn))
            key = '%s_%d' % (cat, seed)
            names.append(dict(category=cat, ref=ref, key=key, name='%s Thing %d' % (cat.title(), seed),
                              name_pt='Coisa %d' % seed))
        srcs.append('%s=%s' % (cat, os.path.join(root, cat)))
    return srcs, names


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with redirect_stdout(buf):
        return fn(*a, **k)


def test_pair_step():
    from datspr import Dat
    import gen_loot_icons_test as LT
    tmp = tempfile.mkdtemp(prefix='looticons2_test_')
    keep = (G.FIRST, G.EXPECT_ITEMS, dict(G.COUNTS))
    try:
        G.COUNTS.clear()
        G.COUNTS.update(SMALL)
        srcs, names = write_packs(os.path.join(tmp, 'packs'))
        ok(G.name_errors(names) == [], 'the synthetic names hold the rules: %s' % G.name_errors(names))
        G.FIRST, G.EXPECT_ITEMS = 3300, 3299
        rows, drawn = G.collect(srcs, names)
        ok(len(rows) == sum(SMALL.values()), 'every named icon is a row: %d' % len(rows))
        ok(G.table_errors(rows, names) == [], 'the table rules: %s' % G.table_errors(rows, names)[:3])
        ok([r['client_id'] for r in rows] == list(range(3300, 3300 + len(rows))), 'client ids after the last item')
        ok(all(r['cut'] == 1 for r in rows if r['category'] != 'treasure'), 'the faint pixel is counted as cut')
        ok(len({r['src'] for r in rows if r['category'] == 'treasure'}) == 2, 'treasure from its two sheets')
        table, sums = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums')
        open(table, 'w', encoding='utf-8', newline='').write(G.table_text(rows))
        open(sums, 'w', encoding='utf-8', newline='').write(G.sums_text(rows, drawn))
        ok([r['key'] for r in G.read_table(table)] == [r['key'] for r in rows], 'the table reads back')
        dat, spr = LT.synthetic_pair()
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
        twin = os.path.join(tmp, 'packs', 'gem', 'PNG', 'Transperent')
        shutil.copy(os.path.join(twin, 'Icon1.png'), os.path.join(twin, 'Icon2.png'))
        try:
            G.collect(srcs, names)
            ok(False, 'two items of one picture are refused')
        except G.PackError as e:
            ok('same picture' in str(e), 'the same picture: %s' % e)
        os.remove(os.path.join(tmp, 'packs', 'craft', 'PNG', 'Transperent', 'Icon2.png'))
        try:
            G.collect(srcs, names)
            ok(False, 'a missing icon is refused')
        except G.PackError as e:
            ok('not in the pack folder' in str(e), 'a missing icon is refused: %s' % e)
        for bad in (['wands=' + tmp], ['gem=' + tmp, 'gem=' + tmp], ['gem' + tmp]):
            try:
                G.parse_src(bad)
                ok(False, 'a bad --src is refused: %s' % bad)
            except G.PackError:
                pass
    finally:
        G.FIRST, G.EXPECT_ITEMS = keep[0], keep[1]
        G.COUNTS.clear()
        G.COUNTS.update(keep[2])
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_cut()
    quiet(test_pair_step)
    print('gen_loot_icons2_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
