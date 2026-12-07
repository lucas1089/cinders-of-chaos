#!/usr/bin/env python3
"""Tests of gen_pack_tiles.py (O910): the committed table, sums and ids file; the 12 border pieces of a synthetic 3 x 3 patch
and 2 x 2 hole measured against the edge band of their names (and the union rule of a ground with no hole); the texture of the
plain tile (only the fill colour moved, its own shades, tiles at 32 px, the same bytes twice); the decoration cut (a part of a
sheet by a point, the canvas size, standing 1 px over the bottom); the table rules; the pair step on synthetic sheets and a
synthetic pair (items appended after the last item, ground / border / solid / flat flags, live, a changed pixel, the same bytes
twice, refusals, pending). No pack art and no real pair: python3 -I client/tools/sprites/gen_pack_tiles_test.py (numpy,
Pillow)."""
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_pack_tiles as G  # noqa: E402

N = [0]
FILL = (96, 140, 60)
DARK = (70, 108, 44)
LIGHT = (120, 166, 82)


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_committed():
    rows, outs = G.read_all()
    ok(G.table_errors(rows, outs) == [], 'the committed table holds its rules: %s' % G.table_errors(rows, outs)[:3])
    ok(rows[0]['client_id'] == G.FIRST == 46770 and rows[-1]['client_id'] == G.FIRST + len(rows) - 1,
       'items from 46770 in order')
    fams = [r for r in rows if r['kind'] in ('ground', 'border')]
    ok(len(fams) == 4 * 15, 'four grounds of 3 tiles and 12 border pieces')
    ok(G.check() == [], 'check passes on the repository: %s' % G.check()[:3])
    ok(all(r['rows_off'] <= G.ALLOW for r in rows if r['kind'] != 'border'), 'every tile and decoration passes craft_check')
    ok(all(r['speed'] > 0 for r in rows if r['kind'] == 'ground'), 'every ground has a speed')
    ok(all('blockpath' in r['flags'] for r in rows if r['kind'] == 'solid'), 'solid decor blocks the path')
    ok(any(r['light_level'] for r in rows), 'the glowing pieces carry a light')
    ids = open(G.IDS_LUA, encoding='utf-8').read()
    ok(ids == G.ids_text(rows), 'the ids file is current')
    ok(not G.names_pack(ids + open(G.TABLE, encoding='utf-8').read()), 'no pack name in the table or the ids file')
    bad = [dict(r) for r in rows]
    bad[0]['src'] = 'grass.png'
    ok(G.table_errors(bad, outs), 'src must be 12 hex')
    bad = [dict(r) for r in rows]
    bad[0]['flags'] = 'notwalkable'
    ok(G.table_errors(bad, outs), 'a ground with other flags')
    bad = [dict(r) for r in rows]
    bad[5]['form'] = 'bare' if bad[5]['form'] != 'bare' else 'full'
    ok(G.table_errors(bad, outs), 'two forms in one family')
    ok(G.table_errors([r for r in rows if r['key'] != 'wild_grass_edge_dnw'], outs), 'a border piece missing')
    bad = [dict(r) for r in rows]
    d = next(r for r in bad if r['kind'] == 'solid')
    d['flags'] = d['flags'].replace('blockpath', 'blockmissile')
    ok(G.table_errors(bad, outs), 'solid decor without blockpath')


# ------------------------------------------------------------------------------------------------ synthetic sheets
def ground_sheet(hole=True):
    """6 x 3 cells of 16 px: a 3 x 3 patch at (0, 0) (an island: each edge cell has the ground on its inner 10 px) and a 2 x 2
    hole at (3, 0) (the ground round a clear middle); the fill is one colour, the edges carry the darker and lighter shade"""
    s = np.zeros((48, 96, 4), np.uint8)
    yy, xx = np.mgrid[:48, :48]
    island = (yy >= 6) & (yy < 42) & (xx >= 6) & (xx < 42)
    s[:48, :48][island] = FILL + (255,)
    rim = island & ((yy < 8) | (xx < 8) | (yy >= 40) | (xx >= 40))
    s[:48, :48][rim] = DARK + (255,)
    s[:48, :48][island & (yy == 8) & (xx > 8) & (xx < 40)] = LIGHT + (255,)
    if hole:
        hy, hx = np.mgrid[:32, :32]
        g = ~((hy >= 10) & (hy < 22) & (hx >= 10) & (hx < 22))
        s[:32, 48:80][g] = FILL + (255,)
    return s


def corners(a, n=4):
    """which of the four n x n corners of a tile are mostly opaque"""
    out = set()
    for nm, (y, x) in (('TL', (0, 0)), ('TR', (0, 32 - n)), ('BL', (32 - n, 0)), ('BR', (32 - n, 32 - n))):
        if (a[y:y + n, x:x + n, 3] > 0).mean() > 0.5:
            out.add(nm)
    return out


WANT = {'n': {'TL', 'TR'}, 's': {'BL', 'BR'}, 'w': {'TL', 'BL'}, 'e': {'TR', 'BR'},
        'cnw': {'TL'}, 'cne': {'TR'}, 'csw': {'BL'}, 'cse': {'BR'},
        'dnw': {'TL', 'TR', 'BL'}, 'dne': {'TL', 'TR', 'BR'}, 'dse': {'TR', 'BL', 'BR'}, 'dsw': {'TL', 'BL', 'BR'}}


def test_borders():
    for hole in (True, False):
        parts = G.ground_parts(ground_sheet(hole), (0, 0), (3, 0) if hole else None)
        ok(set(parts) == set(G.BORDER_NAMES) | {'fill'}, 'the fill and the 12 pieces')
        for nm in G.BORDER_NAMES:
            ok(corners(parts[nm]) == WANT[nm], '%s (hole %s): ground in the corners %s, not %s'
               % (nm, hole, sorted(WANT[nm]), sorted(corners(parts[nm]))))
            a = parts[nm][..., 3]
            ok(set(np.unique(a).tolist()) <= {0, 255}, '%s: hard alpha' % nm)
        n = parts['n'][..., 3] > 0
        ok(n[:6].all() and not n[16:].any(), 'a border is half a tile deep')
    p = G.ground_parts(ground_sheet(True), (0, 0), (3, 0))
    ok((p['dnw'][20, 20, 3] == 0) and (p['dnw'][2, 2, 3] == 255), 'an inner corner keeps its clear corner')


def test_texture():
    parts = G.ground_parts(ground_sheet(), (0, 0), (3, 0))
    t = parts['fill']
    cols = {tuple(c) for c in t[..., :3].reshape(-1, 3)}
    ok(FILL in cols and DARK in cols and LIGHT in cols, 'the fill takes the darker and lighter shade of its own patch')
    ok(len(cols) == 3, 'no other colour: %s' % sorted(cols))
    ok((t[..., 3] == 255).all(), 'the tile is opaque')
    share = (t[..., :3] != FILL).any(-1).mean()
    ok(0.05 < share < 0.30, 'clumps cover a part of the tile: %.2f' % share)
    big = np.tile(t, (2, 2, 1))
    ok(np.array_equal(big[16:48, 16:48], np.roll(np.roll(t, -16, 0), -16, 1)), 'the texture wraps at 32 px')
    ok(np.array_equal(G.ground_parts(ground_sheet(), (0, 0), (3, 0))['fill'], t), 'the same bytes twice')
    flat = np.zeros((16, 16, 4), np.uint8)
    flat[...] = FILL + (255,)
    t2 = G.texture(G.quad(flat, flat, flat, flat), [flat])
    ok(len({tuple(c) for c in t2[..., :3].reshape(-1, 3)}) == 3, 'with no shades in the patch it makes its own two')
    marked = G.quad(flat, flat, flat, flat)
    marked[16:32, 16:32, :3] = (10, 10, 200)
    t3 = G.texture(marked, [flat])
    ok((t3[16:32, 16:32, :3] == (10, 10, 200)).all(), 'only the fill colour is moved')


def blob(w, h, seed=0, col=(90, 70, 110)):
    a = np.zeros((h, w, 4), np.uint8)
    yy, xx = np.mgrid[:h, :w]
    m = ((xx - w / 2.0) ** 2 / (w / 2.0) ** 2 + (yy - h / 2.0) ** 2 / (h / 2.0) ** 2) <= 1
    sh = np.clip(1.2 - 0.6 * yy / h + 0.2 * np.sin(xx * 0.7 + seed), 0.4, 1.6)
    a[..., :3] = np.clip(np.array(col)[None, None, :] * sh[..., None], 0, 255)
    a[..., 3] = m * 255
    return a


def test_decor_cut():
    sheet = np.zeros((64, 128, 4), np.uint8)
    sheet[4:24, 4:20] = blob(16, 20)
    sheet[10:60, 60:110] = blob(50, 50, 1)
    one = G.cut_object(sheet, (12, 12))
    ok(one.shape[:2] == (20, 16), 'a point cuts its own part of a sheet: %s' % (one.shape[:2],))
    near = G.cut_object(sheet, (4, 4))
    ok(near.shape[:2] == (20, 16), 'a point beside a part finds its nearest opaque pixel')
    try:
        G.cut_object(sheet, (40, 40))
        ok(False, 'a point far from any part is refused')
    except G.PackError:
        pass
    big = G.cut_object(sheet, (85, 35))
    c, W, H = G.canvas_of(big)
    ok((W, H) == (2, 2) and c.shape[:2] == (64, 64), 'a 50 px object on a 2 x 2 canvas')
    ok(c[-1, :, 3].max() == 0 and c[-2, :, 3].max() == 255, 'the art stands 1 px over the bottom')
    c, W, H = G.canvas_of(G.cut_object(sheet, (12, 12)))
    ok((W, H) == (1, 1), 'a small object on one tile')


# ------------------------------------------------------------------------------------------------ the pair step
def write_srcs(root):
    os.makedirs(os.path.join(root, 'a', 'b'))
    paths = {}

    def save(name, a):
        p = os.path.join(root, 'a', 'b' if name.startswith('d') else '', name + '.png')
        Image.fromarray(a, 'RGBA').save(p)
        paths[name] = G.file_src(p)
    save('ground', ground_sheet(True))
    save('slate', ground_sheet(False))
    det = np.zeros((64, 64, 4), np.uint8)
    det[8:14, 8:12] = (60, 50, 40, 255)
    det[40:44, 40:46] = (150, 140, 120, 255)
    det[44:50, 6:10] = (70, 60, 50, 255)
    save('detail', det)
    save('dtree', blob(50, 58, 2, (40, 90, 50)))
    sheet = np.zeros((64, 96, 4), np.uint8)
    sheet[4:30, 4:30] = blob(26, 26, 3, (80, 60, 140))
    sheet[30:62, 50:90] = blob(40, 32, 4, (120, 110, 100))
    save('props', sheet)
    return paths


def test_pair_step():
    from datspr import Dat
    import gen_loot_icons_test as LT
    tmp = tempfile.mkdtemp(prefix='packtiles_test_')
    keep = (G.FIRST, G.EXPECT_ITEMS, G.ALLOW, G.GROUNDS, G.DECOR)
    try:
        src = write_srcs(os.path.join(tmp, 'packs'))
        G.GROUNDS = [('syn_moss', 'synthetic moss', 'musgo sintético', 150, 1.0, src['ground'], (0, 0), (3, 0),
                      [(), ((src['detail'], 0, 0),), ((src['detail'], 32, 32),)]),
                     ('syn_slate', 'synthetic slate', 'ardósia sintética', 130, 1.1, src['slate'], (0, 0), None,
                      [(), ((src['detail'], 0, 32),)])]
        G.DECOR = [('syn_tree', 'synthetic tree', 'árvore sintética', 'solid', src['dtree'], None, None),
                   ('syn_crystal', 'synthetic crystal', 'cristal sintético', 'solid', src['props'], (16, 16), (3, 119)),
                   ('syn_stones', 'synthetic stones', 'pedras sintéticas', 'flat', src['props'], (70, 46), None)]
        G.FIRST, G.EXPECT_ITEMS = 3300, 3299
        srcs = [os.path.join(tmp, 'packs')]
        G.ALLOW = 99                                             # the pair step on pictures that pass a wide bar
        rows, outs, drawn = G.collect(srcs)
        ok(len(rows) == 3 + 12 + 2 + 12 + 3 and not outs, 'two grounds with their pieces and 3 decorations: %d' % len(rows))
        ok(G.table_errors(rows, outs) == [], 'the table rules: %s' % G.table_errors(rows, outs)[:3])
        ok([r['client_id'] for r in rows] == list(range(3300, 3300 + len(rows))), 'client ids after the last item')
        by = {r['key']: r for r in rows}
        ok(by['syn_moss_a']['flags'].startswith('ground:150') and by['syn_moss_a']['otb_group'] == 1, 'a ground')
        ok(by['syn_moss_b']['detail'] == src['detail'] and by['syn_moss_a']['detail'] == '', 'the plain tile has no detail')
        ok(by['syn_moss_edge_n']['top_order'] == 1 and 'clip' in by['syn_moss_edge_n']['flags'], 'a border is on top')
        ok((by['syn_tree']['w'], by['syn_tree']['h']) == (2, 2) and 'notwalkable' in by['syn_tree']['flags'], 'a 2 x 2 tree')
        ok(by['syn_crystal']['light_level'] == 3 and 'light:3:119' in by['syn_crystal']['flags'], 'a lit crystal')
        ok('notwalkable' not in by['syn_stones']['flags'] and by['syn_stones']['otb_flags'] == 0, 'flat decor is walkable')
        ok(not np.array_equal(drawn['syn_moss_a'], drawn['syn_moss_b']), 'the variants differ')
        lua = G.ids_text(rows)
        ok('M.first = 7300' in lua and 'syn_moss_edge_dsw' in lua, 'the ids file names the server ids')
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
        os.remove(os.path.join(tmp, 'packs', 'a', 'b', 'dtree.png'))
        try:
            G.collect(srcs)
            ok(False, 'a missing file is refused')
        except G.PackError as e:
            ok('no file' in str(e), 'a missing file is refused: %s' % e)
    finally:
        G.FIRST, G.EXPECT_ITEMS, G.ALLOW, G.GROUNDS, G.DECOR = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_borders()
    test_texture()
    test_decor_cut()
    test_pair_step()
    print('gen_pack_tiles_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
