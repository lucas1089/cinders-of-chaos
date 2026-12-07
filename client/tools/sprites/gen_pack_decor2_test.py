#!/usr/bin/env python3
"""Tests of gen_pack_decor2.py (O911): the committed table, sums and ids file; the cut (hard alpha, one box for all frames of an
animated piece, the canvas of whole tiles standing 1 px over the bottom, the split of a piece over 4 x 4 tiles into parts with
their offsets, an empty part dropped, the lift); the table rules; the pair step on synthetic packs (a big piece split in parts,
an animated band of six frames at 150 ms, a lit piece, a flat piece) and a synthetic pair (items appended, live, the animation
timing, a changed pixel, the same bytes twice, refusals, pending, out rows under the real bar, a missing file). No pack art and
no real pair: python3 -I client/tools/sprites/gen_pack_decor2_test.py (numpy, Pillow)."""
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_pack_decor2 as G  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_committed():
    rows, outs = G.read_all()
    ok(len(rows) == 97 and not outs, 'the committed table: 97 items, none out (%d, %d)' % (len(rows), len(outs)))
    ok(rows[0]['client_id'] == G.FIRST == 46893 and rows[-1]['client_id'] == G.FIRST + len(rows) - 1,
       'client ids 46893.. after the 46,892 items of pair 110')
    ok(G.table_errors(rows, outs) == [], 'the table rules: %s' % G.table_errors(rows, outs)[:3])
    ok(G.check() == [], 'check on the repository: %s' % G.check()[:3])
    ok(all(r['rows_off'] <= G.ALLOW for r in rows), 'every piece passes craft_check within ALLOW rows')
    anim = [r for r in rows if r['phases'] > 1]
    ok(len(anim) == 6 and all(r['ms'] == 150 and r['src'] == G.U_ANIM for r in anim), 'six animated pieces at the pack timing')
    ok(any(r['key'] == 'weeping_dead_oak' for r in anim), 'the animated dead tree keeps its frames')
    ok({r['family'] for r in rows} == {'undead', 'cursed'}, 'both families')
    parts = [r for r in rows if r['part']]
    ok(any(r['key'] == 'bone_colossus_a' for r in parts) and all(r['w'] <= 4 and r['h'] <= 4 for r in rows),
       'the crowned skeleton in parts of at most 4 x 4 tiles')
    for p in (G.TABLE, G.SUMS, G.IDS_LUA, os.path.abspath(__file__)):
        ok(not G.names_pack(open(p, encoding='utf-8').read()), 'no pack name in ' + os.path.basename(p))
    lua = open(G.IDS_LUA, encoding='utf-8').read()
    ok('M.first = 50893' in lua and 'M.last = 50989' in lua and lua == G.ids_text(rows), 'the ids file')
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
    ok(G.table_errors(bad), 'an animated piece off the pack timing')
    bad = [dict(r) for r in rows]
    bad[0]['src'] = 'pic.png'
    ok(G.table_errors(bad), 'src must be 12 hex')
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
    fr, W, H = G.canvas_of([blob(40, 50)])
    ok((W, H) == (2, 2) and fr[0][-1, :, 3].max() == 0 and fr[0][-2, :, 3].max() == 255, 'whole tiles, 1 px over the bottom')
    fr, W, H = G.canvas_of([blob(30, 31)])
    ok((W, H) == (1, 1), 'a piece of 31 px stands on one tile')
    fr, W, H = G.canvas_of([blob(30, 32)])
    ok((W, H) == (1, 2), 'a piece of 32 px needs a second row for its 1 px')
    ok(G.spans(7) == [(0, 4), (4, 7)] and G.spans(4) == [(0, 4)] and G.spans(9) == [(0, 3), (3, 6), (6, 9)], 'even spans')
    fr, W, H = G.canvas_of([blob(200, 140)])
    parts = G.split(fr, W, H)
    ok((W, H) == (7, 5) and [p[0] for p in parts] == ['a', 'b', 'c', 'd'], 'a 7 x 5 piece in four parts: %s' % (
        [(p[0], p[3], p[4]) for p in parts],))
    ok([(p[1], p[2]) for p in parts] == [(-3, -2), (0, -2), (-3, 0), (0, 0)], 'the part offsets from the whole piece\'s tile')
    ok(all(p[3] <= 4 and p[4] <= 4 for p in parts), 'every part at most 4 x 4')
    joined = np.zeros_like(fr[0])
    for _l, ox, oy, w, h, pf in parts:
        x1, y1 = (W + ox) * 32, (H + oy) * 32
        joined[y1 - h * 32:y1, x1 - w * 32:x1] = pf[0]
    ok(np.array_equal(joined, fr[0]), 'the parts laid by their offsets give the whole piece')
    thin = np.zeros((5 * 32, 2 * 32, 4), np.uint8)
    thin[-40:, :, :] = blob(64, 40)
    parts = G.split([thin], 2, 5)
    ok(len(parts) == 1 and parts[0][0] == 'a', 'a part with no art is dropped')
    ok(G.split([blob(32, 32)], 1, 1)[0][0] == '', 'a piece that fits is one item')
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
    save('eye', blob(40, 30, 3, (140, 60, 70)))
    anim = np.zeros((120, G.ANIM_STRIDE * G.ANIM_FRAMES, 4), np.uint8)
    for k in range(G.ANIM_FRAMES):
        x = k * G.ANIM_STRIDE + 20 + (k % 3)
        anim[10:70, x:x + 50] = blob(50, 60, k, (60, 90, 60))
        anim[80:110, k * G.ANIM_STRIDE + 30:k * G.ANIM_STRIDE + 60] = blob(30, 30, k, (70, 70, 120))
    save('tree', anim)
    return paths


def test_pair_step():
    from datspr import Dat
    import gen_loot_icons_test as LT
    tmp = tempfile.mkdtemp(prefix='packdecor2_test_')
    keep = (G.FIRST, G.EXPECT_ITEMS, G.ALLOW, G.DECOR)
    try:
        src = write_srcs(os.path.join(tmp, 'packs'))
        G.DECOR = [('syn_giant', 'synthetic giant', 'gigante sintético', 'undead', 'solid', src['giant'], None, None),
                   ('syn_tree', 'synthetic tree', 'árvore sintética', 'undead', 'solid', src['tree'], (10, 70), (2, 104)),
                   ('syn_eye', 'synthetic eye', 'olho sintético', 'cursed', 'solid', src['eye'], None, (3, 104)),
                   ('syn_stone', 'synthetic stone', 'pedra sintética', 'cursed', 'flat', src['dstone'], None, None)]
        G.FIRST, G.EXPECT_ITEMS = 3300, 3299
        srcs = [os.path.join(tmp, 'packs')]
        G.ALLOW = 99                                             # the pair step on pictures that pass a wide bar
        rows, outs, drawn = G.collect(srcs)
        ok(not outs and [r['key'] for r in rows] == ['syn_giant_a', 'syn_giant_b', 'syn_tree', 'syn_eye',
                                                      'syn_stone'], 'the rows: %s' % [r['key'] for r in rows])
        ok(G.table_errors(rows, outs) == [], 'the table rules: %s' % G.table_errors(rows, outs)[:3])
        ok([r['client_id'] for r in rows] == list(range(3300, 3300 + len(rows))), 'client ids after the last item')
        by = {r['key']: r for r in rows}
        ok(by['syn_giant_a']['name'] == 'synthetic giant (part a)' and by['syn_giant_a']['name_pt'] ==
           'gigante sintético (parte a)', 'a part names itself')
        t = by['syn_tree']
        ok(t['phases'] == 6 and t['ms'] == 150 and t['band'] == '10-70' and t['otb_flags'] & G.ANIM, 'an animated piece')
        ok(len(drawn['syn_tree']) == 6 and not np.array_equal(drawn['syn_tree'][0], drawn['syn_tree'][1]), 'six frames that move')
        ok(t['light_level'] == 2 and 'light:2:104' in t['flags'], 'a lit piece')
        ok('notwalkable' not in by['syn_stone']['flags'] and by['syn_stone']['otb_flags'] == 0, 'flat decor is walkable')
        lua = G.ids_text(rows)
        ok('M.first = 7300' in lua and 'part = "a", ox = -3, oy = 0' in lua and 'phases = 6' in lua, 'the ids file')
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
        ok(len(nd.items) == len(od.items) + len(rows), '%d items appended' % len(rows))
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.items, od.items)),
           'the old items are byte-identical')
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
        t2 = os.path.join(tmp, 't2.csv')
        open(t2, 'w', encoding='utf-8', newline='').write(G.table_text([dict(r, ms=100) if r['key'] == 'syn_tree' else r
                                                                        for r in rows], outs))
        probs, _ = G.live(os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), t2, sums, pending_ok=False)
        ok(any('ms a phase' in p for p in probs), 'live: an animation off its timing is found')
        try:
            G.build(dat, spr, os.path.join(tmp, 'r0'), srcs, expect_md5='0' * 32, table=table, sums=sums, expect=3299,
                    log=logs.append)
            ok(False, 'an input of another md5 is refused')
        except SystemExit as e:
            ok('refused' in str(e), 'refused by md5: %s' % e)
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
        G.ALLOW = keep[2]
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
        G.FIRST, G.EXPECT_ITEMS, G.ALLOW, G.DECOR = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_cut()
    test_pair_step()
    print('gen_pack_decor2_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
