#!/usr/bin/env python3
"""Tests of gen_pack_decor4.py (O915): the committed table, sums and ids file; the cut (hard alpha, one box for all frames of an
animated piece, the largest blob of a sheet box with a cleared box, the canvas of whole tiles standing 1 px over the bottom, the
split of a piece over 4 x 4 tiles into parts with their offsets, an empty part dropped, the lift); the table rules; the pair step
on synthetic packs (a big piece split in parts, an animated sheet box stepped twelve times and one stepped three times at 150 ms,
a lit piece, a flat piece, a box with a neighbour cut away) and a synthetic pair (blank items up to FIRST, items appended, live,
the animation timing, a changed pixel, the same bytes twice, refusals, pending, out rows under the real bar, a missing file).
No pack art and no real pair: python3 -I client/tools/sprites/gen_pack_decor4_test.py (numpy, Pillow)."""
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_pack_decor4 as G  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_committed():
    rows, outs = G.read_all()
    ok(len(rows) == 219 and [o['key'] for o in outs] == ['chapel_candle'],
       'the committed table: 219 items, the single chapel candle out (%d, %d)' % (len(rows), len(outs)))
    ok(rows[0]['client_id'] == G.FIRST == 48200 and rows[-1]['client_id'] == G.FIRST + len(rows) - 1,
       'client ids 48200.. (after pair 113 and past the tier 2 gear server ids)')
    ok(G.FIRST + G.SERVER_OFFSET > 52194 and G.PREV_LAST < G.FIRST, 'no server id of the tier 2 gear 52000..52194')
    ok(G.table_errors(rows, outs) == [], 'the table rules: %s' % G.table_errors(rows, outs)[:3])
    ok(G.check() == [], 'check on the repository: %s' % G.check()[:3])
    ok(all(r['rows_off'] <= G.ALLOW for r in rows), 'every piece passes craft_check within ALLOW rows')
    anim = [r for r in rows if r['phases'] > 1]
    ok(len(anim) == 16 and all(r['ms'] == 150 for r in anim), '16 animated pieces at 150 ms a phase')
    by = {r['key']: r for r in rows}
    ok(all(by[k]['phases'] == 12 and by[k]['light_level'] for k in ('ember_cauldron', 'demon_face_cauldron')) and
       by['chapel_dragon_statue']['phases'] == 3 and by['chapel_candelabra']['light_level'] == 3,
       'the cauldrons bubble in twelve frames and glow, the chapel statues and candles in three')
    fam = {f: sum(1 for r in rows if r['family'] == f) for f in G.FAMILIES}
    ok(fam == {'cursed': 39, 'undead': 47, 'swamp': 32, 'cave': 31, 'treasure': 40, 'cauldron': 10, 'chapel': 20},
       'the families: %s' % fam)
    ok(sum(1 for r in rows if r['family'] == 'treasure' and r['kind'] == 'solid') == 40, 'forty chests, solid decor')
    parts = [r for r in rows if r['part']]
    ok({r['key'][:-2] for r in parts} >= {'winged_flesh_horror', 'lich_throne', 'bone_dragon_skeleton', 'giant_bone_centipede',
                                         'vine_beast_skeleton'} and all(r['w'] <= 4 and r['h'] <= 4 for r in rows),
       'the big set pieces in parts of at most 4 x 4 tiles')
    names = ' '.join(r['name'] for r in rows)
    ok('dragon' not in ' '.join(r['name'] for r in rows if r['family'] == 'cave') and 'castle' not in names and
       'monk' not in names and 'priest' not in names, 'no whimsical dragon or castle, no chapel people')
    for p in (G.TABLE, G.SUMS, G.IDS_LUA, os.path.abspath(__file__)):
        ok(not G.names_pack(open(p, encoding='utf-8').read()), 'no pack name in ' + os.path.basename(p))
    lua = open(G.IDS_LUA, encoding='utf-8').read()
    ok('M.first = 52200' in lua and 'M.last = %d' % (rows[-1]['server_id']) in lua and lua == G.ids_text(rows), 'the ids file')
    bad = [dict(r) for r in rows]
    bad[0]['server_id'] += 1
    ok(G.table_errors(bad), 'a server id off the rule')
    bad = [dict(r) for r in rows]
    bad[0]['flags'] = bad[0]['flags'].replace('notwalkable ', '')
    ok(G.table_errors(bad), 'a solid piece that does not block')
    bad = [dict(r) for r in rows]
    a = next(i for i, r in enumerate(bad) if r['phases'] > 1)
    bad[a]['otb_flags'] &= ~G.ANIM
    ok(G.table_errors(bad), 'an animated piece without the animation flag')
    bad = [dict(r) for r in rows]
    bad[a]['ms'] = 100
    ok(G.table_errors(bad), 'an animated piece off its timing')
    bad = [dict(r) for r in rows]
    bad[0]['src'] = 'pic.png'
    ok(G.table_errors(bad), 'src must be 12 hex')
    bad = [dict(r) for r in rows]
    s = next(i for i, r in enumerate(bad) if ' step ' in r['cut'])
    bad[s]['cut'] = bad[s]['cut'].split(' step ')[0]
    ok(G.table_errors(bad), 'an animated sheet box without its step')
    ok(G.table_errors(list(reversed(rows))), 'the rows in the order of the script')


def blob(w, h, seed=0, col=(90, 70, 110)):
    a = np.zeros((h, w, 4), np.uint8)
    yy, xx = np.mgrid[:h, :w]
    m = ((xx - w / 2.0) ** 2 / (w / 2.0) ** 2 + (yy - h / 2.0) ** 2 / (h / 2.0) ** 2) <= 1
    sh = np.clip(1.2 - 0.6 * yy / h + 0.2 * np.sin(xx * 0.7 + seed), 0.4, 1.6)
    a[..., :3] = np.clip(np.array(col)[None, None, :] * sh[..., None], 0, 255)
    a[..., 3] = m * 255
    return a


def test_cut():
    soft = blob(20, 20)
    soft[0:10, 0:10, 3] = 90
    p = G.prepare(soft)
    ok(set(np.unique(p[..., 3]).tolist()) <= {0, 255} and not p[p[..., 3] == 0].any(), 'hard alpha, no colour under clear')
    f1, f2 = np.zeros((40, 40, 4), np.uint8), np.zeros((40, 40, 4), np.uint8)
    f1[5:15, 5:15] = blob(10, 10)
    f2[20:30, 25:35] = blob(10, 10)
    c1, c2 = G.cut_frames([f1, f2])
    ok(c1.shape == c2.shape == (25, 30, 4), 'one box for all frames: %s' % (c1.shape,))
    try:
        G.cut_frames([np.zeros((8, 8, 4), np.uint8)])
        ok(False, 'an empty picture is refused')
    except G.PackError:
        pass
    m = np.zeros((20, 30), bool)
    m[2:12, 2:12] = True
    m[3:6, 13:16] = True                                     # 1 px gap: joined
    m[14:17, 20:28] = True                                   # far: dropped
    mb = G.main_blob(m)
    ok(mb[3, 14] and not mb[15, 22] and mb.sum() == 109, 'the largest blob, a neighbour across 1 px kept, a far one dropped')
    ok(not G.main_blob(np.zeros((4, 4), bool)).any(), 'an empty mask stays empty')
    sheet = np.zeros((60, 80, 4), np.uint8)
    sheet[5:45, 5:45] = blob(40, 40)
    sheet[30:44, 46:56] = blob(10, 14, 1, (150, 40, 40))     # a neighbour touching the box
    fr = G.frames_of({}, 'x', (0, 0, 60, 50, 'blob'), None, {'x': sheet})
    ok(fr[0][35, 50, 3] == 255, 'a touching neighbour stays without a cleared box')
    fr = G.frames_of({}, 'x', (0, 0, 60, 50, 'blob', (46, 30, 60, 50)), None, {'x': sheet})
    ok(fr[0][35, 50, 3] == 0 and fr[0][25, 25, 3] == 255, 'the cleared box cuts the neighbour away')
    ok(G.cut_text((0, 0, 60, 50, 'blob', (46, 30, 60, 50)), None) == '0 0 60 50 blob clear 46 30 60 50' and
       G.cut_text((1, 2, 3, 4), (0, 96, 12)) == '1 2 3 4 step 0 96 12' and G.cut_text(None, None) == '', 'the cut column')
    anim = np.zeros((40, 6 * 20, 4), np.uint8)
    for k in range(6):
        anim[5:15, k * 20 + 2 + k % 2:k * 20 + 12 + k % 2] = blob(10, 10, k)
    fr = G.frames_of({}, 'y', (0, 0, 20, 40), (20, 0, 6), {'y': anim})
    ok(len(fr) == 6 and not np.array_equal(fr[0], fr[1]), 'a sheet box stepped six times')
    ok(len(G.frames_of({}, 'y', (0, 0, 20, 40), (20, 0, 3), {'y': anim})) == 3, 'or three times')
    try:
        G.frames_of({}, 'y', (0, 0, 30, 40), (20, 0, 6), {'y': anim})
        ok(False, 'a step off the sheet is refused')
    except G.PackError:
        pass
    fr, W, H = G.canvas_of([blob(40, 50)])
    ok((W, H) == (2, 2) and fr[0][-1, :, 3].max() == 0 and fr[0][-2, :, 3].max() == 255, 'whole tiles, 1 px over the bottom')
    fr, W, H = G.canvas_of([blob(30, 31)])
    ok((W, H) == (1, 1), 'a piece of 31 px stands on one tile')
    ok(G.spans(7) == [(0, 4), (4, 7)] and G.spans(4) == [(0, 4)] and G.spans(9) == [(0, 3), (3, 6), (6, 9)], 'even spans')
    fr, W, H = G.canvas_of([blob(200, 140)])
    parts = G.split(fr, W, H)
    ok((W, H) == (7, 5) and [p[0] for p in parts] == ['a', 'b', 'c', 'd'], 'a 7 x 5 piece in four parts')
    ok([(p[1], p[2]) for p in parts] == [(-3, -2), (0, -2), (-3, 0), (0, 0)], 'the part offsets from the whole piece\'s tile')
    joined = np.zeros_like(fr[0])
    for _l, ox, oy, w, h, pf in parts:
        x1, y1 = (W + ox) * 32, (H + oy) * 32
        joined[y1 - h * 32:y1, x1 - w * 32:x1] = pf[0]
    ok(np.array_equal(joined, fr[0]), 'the parts laid by their offsets give the whole piece')
    thin = np.zeros((5 * 32, 2 * 32, 4), np.uint8)
    thin[-40:, :, :] = blob(64, 40)
    parts = G.split([thin], 2, 5)
    ok(len(parts) == 1 and parts[0][0] == 'a', 'a part with no art is dropped')
    base = G.prepare(blob(10, 10))
    up = G.lifted([base], 120)[0]
    ok(int(up[..., :3].sum()) > int(base[..., :3].sum()) and np.array_equal(up[..., 3], base[..., 3]), 'the lift brightens')
    ok(G.otb_of('solid', 'notwalkable notmoveable blockpath', 6) == (0, G.SOLID | G.PATH | G.ANIM, 0), 'otb of an animated solid')
    ok(G.otb_of('flat', 'notmoveable', 1) == (0, 0, 0), 'otb of a flat piece')


# ------------------------------------------------------------------------------------------------ the pair step
def write_srcs(root):
    os.makedirs(os.path.join(root, 'a', 'b'))
    paths = {}

    def save(name, a):
        p = os.path.join(root, 'a', 'b' if name.startswith('d') else '', name + '.png')
        Image.fromarray(a, 'RGBA').save(p)
        paths[name] = G.file_src(p)
    save('giant', blob(170, 110, 1, (150, 140, 120)))
    save('dstone', blob(26, 22, 2, (90, 80, 100)))
    pot = np.zeros((12 * 64, 32, 4), np.uint8)
    for k in range(12):
        pot[k * 64 + 4 + k % 2:k * 64 + 30 + k % 2, 3:29] = blob(26, 26, k, (140, 60, 70))
    save('pot', pot)
    anim = np.zeros((6 * 80, 120, 4), np.uint8)
    for k in range(6):
        anim[k * 80 + 10:k * 80 + 70, 20 + (k % 3):70 + (k % 3)] = blob(50, 60, k, (60, 90, 60))
        anim[k * 80 + 40:k * 80 + 60, 78:96] = blob(18, 20, k, (70, 70, 120))   # a neighbour inside the box
    save('tree', anim)
    return paths


def test_pair_step():
    from datspr import Dat
    import gen_loot_icons_test as LT
    tmp = tempfile.mkdtemp(prefix='packdecor4_test_')
    keep = (G.FIRST, G.ALLOW, G.DECOR)
    try:
        src = write_srcs(os.path.join(tmp, 'packs'))
        G.DECOR = [('syn_giant', 'synthetic giant', 'gigante sintético', 'cursed', 'solid', src['giant'], None, None, None),
                   ('syn_tree', 'synthetic tree', 'árvore sintética', 'chapel', 'solid', src['tree'], (0, 0, 100, 80, 'blob'),
                    (0, 80, 3), None),
                   ('syn_pot', 'synthetic pot', 'caldeirão sintético', 'cauldron', 'solid', src['pot'], (0, 0, 32, 32),
                    (0, 64, 12), (3, G.FIRE)),
                   ('syn_stone', 'synthetic stone', 'pedra sintética', 'cave', 'flat', src['dstone'], None, None, None)]
        G.FIRST = 3305
        srcs = [os.path.join(tmp, 'packs')]
        G.ALLOW = 99                                             # the pair step on pictures that pass a wide bar
        rows, outs, drawn = G.collect(srcs)
        ok(not outs and [r['key'] for r in rows] == ['syn_giant_a', 'syn_giant_b', 'syn_tree', 'syn_pot', 'syn_stone'],
           'the rows: %s' % [r['key'] for r in rows])
        ok(G.table_errors(rows, outs) == [], 'the table rules: %s' % G.table_errors(rows, outs)[:3])
        ok([r['client_id'] for r in rows] == list(range(3305, 3305 + len(rows))), 'client ids from FIRST')
        by = {r['key']: r for r in rows}
        ok(by['syn_giant_a']['name'] == 'synthetic giant (part a)' and by['syn_giant_a']['name_pt'] ==
           'gigante sintético (parte a)', 'a part names itself')
        t = by['syn_tree']
        ok(t['phases'] == 3 and t['ms'] == 150 and t['cut'] == '0 0 100 80 blob step 0 80 3' and t['otb_flags'] & G.ANIM,
           'an animated sheet box')
        ok(len(drawn['syn_tree']) == 3 and not np.array_equal(drawn['syn_tree'][0], drawn['syn_tree'][1]), 'three frames that move')
        ok(t['w'] == 2, 'the neighbour in the box is cut away (the tree alone is 2 tiles wide)')
        v = by['syn_pot']
        ok(v['phases'] == 12 and v['cut'] == '0 0 32 32 step 0 64 12' and v['light_level'] == 3 and
           'light:3:%d' % G.FIRE in v['flags'], 'a lit piece of twelve frames')
        ok('notwalkable' not in by['syn_stone']['flags'] and by['syn_stone']['otb_flags'] == 0, 'flat decor is walkable')
        lua = G.ids_text(rows)
        ok('M.first = 7305' in lua and 'part = "a", ox = -3, oy = 0' in lua and 'phases = 12' in lua, 'the ids file')
        table, sums = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums')
        open(table, 'w', encoding='utf-8', newline='').write(G.table_text(rows, outs))
        open(sums, 'w', encoding='utf-8', newline='').write(G.sums_text(rows, drawn))
        ok(G.read_all(table)[0] == rows, 'the table reads back')
        dat, spr = LT.synthetic_pair()
        logs = []
        o1 = os.path.join(tmp, 'o1')
        rc = G.build(dat, spr, o1, srcs, table=table, sums=sums, expect=3299, log=logs.append)
        ok(rc == 0 and not any(s.startswith('FAIL') for s in logs), 'build and live: %s' % logs[-3:])
        nd, od = Dat(os.path.join(o1, 'Tibia.dat')), Dat(dat)
        ok(len(nd.items) == len(od.items) + 5 + len(rows), 'five blank items, then %d items appended' % len(rows))
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.items, od.items)),
           'the old items are byte-identical')
        probs, pend = G.live(os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), table, sums, pending_ok=False)
        ok(probs == [] and pend == [], 'live on the built pair: %s' % probs[:3])
        probs, pend = G.live(dat, spr, table, sums, pending_ok=True)
        ok(probs == [] and len(pend) == len(rows), 'live: the input pair is pending while the assets are older')
        probs, pend = G.live(dat, spr, table, sums, pending_ok=False)
        ok(probs and 'not in it' in probs[0], 'live: the input pair fails once the pair is due')
        o2 = os.path.join(tmp, 'o2')
        G.build(dat, spr, o2, srcs, table=table, sums=sums, log=logs.append)
        ok(open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read() and
           open(os.path.join(o1, 'Tibia.dat'), 'rb').read() == open(os.path.join(o2, 'Tibia.dat'), 'rb').read(),
           'the same bytes twice')
        t2 = os.path.join(tmp, 't2.csv')
        open(t2, 'w', encoding='utf-8', newline='').write(G.table_text([dict(r, ms=100) if r['key'] == 'syn_tree' else r
                                                                        for r in rows], outs))
        probs, _ = G.live(os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), t2, sums, pending_ok=False)
        ok(any('ms a phase' in p for p in probs), 'live: an animation off its timing is found')
        for kw, why in ((dict(expect_md5='0' * 32), 'md5'), (dict(expect=3298), 'items end elsewhere')):
            try:
                G.build(dat, spr, os.path.join(tmp, 'r0'), srcs, table=table, sums=sums, log=logs.append, **kw)
                ok(False, 'refused: ' + why)
            except SystemExit as e:
                ok('refused' in str(e), 'refused by %s: %s' % (why, e))
        try:
            G.build(os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), os.path.join(tmp, 'r3'), srcs, table=table,
                    sums=sums, log=logs.append)
            ok(False, 'a pair that already holds FIRST is refused')
        except SystemExit as e:
            ok('already' in str(e), 'refused twice: %s' % e)
        lines = open(sums).read().splitlines()
        open(sums, 'w').write('\n'.join(lines[:-1] + ['0' * 64 + lines[-1][64:]]) + '\n')
        probs, _ = G.live(os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), table, sums, pending_ok=False)
        ok(any('differs from the sums' in p for p in probs), 'live: a changed pixel is found')
        try:
            G.build(dat, spr, os.path.join(tmp, 'r1'), srcs, table=table, sums=sums, log=logs.append)
            ok(False, 'a picture off its sum is refused')
        except G.PackError:
            pass
        G.ALLOW = keep[1]
        rows2, outs2, _ = G.collect(srcs)
        ok(all(o['why'].startswith('craft') for o in outs2), 'with the real bar a piece outside it is an out row with its reason')
        ok(G.table_errors(rows2, outs2) == [], 'the out rows keep the table rules')
        os.remove(os.path.join(tmp, 'packs', 'a', 'b', 'dstone.png'))
        try:
            G.collect(srcs)
            ok(False, 'a missing file is refused')
        except G.PackError as e:
            ok('no file' in str(e), 'a missing file is refused: %s' % e)
    finally:
        G.FIRST, G.ALLOW, G.DECOR = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_cut()
    test_pair_step()
    print('gen_pack_decor4_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
