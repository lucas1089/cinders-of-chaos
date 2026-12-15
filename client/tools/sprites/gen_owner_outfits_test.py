#!/usr/bin/env python3
"""Test of gen_owner_outfits.py (O1026): python3 -I client/tools/sprites/gen_owner_outfits_test.py

No real art: synthetic contact sheets of the owner's layout (2278 x 4124, grey 51, label column 230, header 28, 16 x 32 cells of
128 px, art at 2x) and a small synthetic pair. The committed table, sums and ids file against the rules (each with a failing
case); the cut (2x to 1x, grey to alpha 0, a sheet of another size and a block that is not one colour refused, a part across a
cell edge found); the addon layers (pattern 1 only where the addon row differs, a pixel the addon row clears counted, 1+2 equal
to the composite gives 0, a differing 1+2 row a share); the displacement rule (never below 0, the rest named short); `build` and
`live` on the synthetic pair (two 2x2 outfits, 4 x 3 x 2 patterns, idle 8 of 200 ms, walk 8 of 100 ms, the displacement flag,
the same bytes twice, `live` pending below pair 122 and a problem from it, an input of another outfit count, a sheet that does not
cut to the table and an existing output folder refused). Needs numpy and Pillow (the fx venv of CI)."""
import hashlib
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_owner_outfits as G  # noqa: E402
import gen_wst_outfits as W  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402

failed = 0


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def refused(fn):
    try:
        fn()
    except SystemExit:
        return True
    return False


def sheet(path, seed, odd=False, cross=False, both_off=False, clear=False, size=None):
    """a synthetic owner sheet: a body block per cell moving with the phase and direction, addon 1 a band on top, addon 2 a
    band at the side, addon 1+2 both (or, both_off, one pixel colour changed); clear: addon 1 clears one body pixel"""
    import numpy as np
    from PIL import Image
    g = G.SHEET
    a = np.zeros((g['h'], g['w'], 4), np.uint8)
    a[..., :3] = 51
    a[..., 3] = 255
    a[2:20, 2:200, :3] = 200            # label text stand-ins
    one = np.zeros((32 * 64, 16 * 64, 3), np.uint8) + 51
    col = np.array([(seed * 40 + 30) % 256, 90, 140], np.uint8)
    for m in range(2):
        for ad in range(4):
            for d in range(4):
                r = G.row_of(m, ad, d)
                for c in range(16):
                    y0, x0 = r * 64, c * 64
                    ph = c % 8
                    by, bx = y0 + 30 - 4 * m, x0 + 20 + d * 2 + (ph % 4)
                    one[by:by + 22, bx:bx + 12] = col + [0, ph * 10, c // 8 * 30]
                    one[by + 21, bx + 3:bx + 9] = (10, 10, 10)      # a foot line
                    if ad in (1, 3):
                        one[by - 3:by, bx:bx + 12] = (220, 200, 40)
                        if clear and ad == 1:
                            one[by + 5, bx] = 51
                    if ad in (2, 3):
                        one[by + 4:by + 12, bx + 12:bx + 15] = (40, 200, 220)
                    if both_off and ad == 3:
                        one[by + 6, bx + 13] = (250, 0, 0)
    if cross:
        one[63:66, 300:302] = (255, 255, 255)
    big = one.repeat(2, 0).repeat(2, 1)
    a[g['y0']:g['y0'] + big.shape[0], g['x0']:g['x0'] + big.shape[1], :3] = big
    if odd:
        a[g['y0'] + 61, g['x0'] + 41, :3] = (1, 2, 3)
    if size:
        a = a[:size[1], :size[0]]
    Image.fromarray(a).save(path)
    return G.sha12(path)


def committed():
    t, s = G.rows(), G.read_sums()
    check(len(t) == 6 and not G.problems(), 'the committed table: %s' % G.problems()[:3])
    check(not G.write_ids(check=True), 'the ids file is current')
    check([r['new'] for r in t] == [str(3773 + i) for i in range(6)], 'outfits 3773-3778')
    bad = [dict(r) for r in t]
    bad[1]['new'] = '3999'
    check(any('3999' in p for p in G.problems(bad, s)), 'a wrong id is a problem')
    bad = [dict(r) for r in t]
    bad[0]['src'] = '000000000000'
    check(any('src' in p for p in G.problems(bad, s)), 'a wrong src is a problem')
    check(any('owner_outfits.sums names' in p for p in G.problems(t, dict(s, abcdefabcdef='0'))), 'an extra sum is a problem')
    check(any('order' in p for p in G.problems(list(reversed(t)), s)), 'rows out of order')
    bad = [dict(r) for r in t]
    bad[2]['disp_x'] = '-1'
    check(any('negative' in p for p in G.problems(bad, s)), 'a negative displacement')
    text = open(G.IDS, encoding='utf-8').read()
    for key, _src, name, pt, _d in G.OUTFITS:
        check(name in text and pt in text and key in text, '%s in the ids file' % key)


def cut_checks(tmp):
    import numpy as np
    p = os.path.join(tmp, 'a.png')
    sheet(p, 1)
    cells, rep = G.cut(p)
    check(cells.shape == (2, 4, 4, 2, 8, 64, 64, 4), 'cells shape %s' % (cells.shape,))
    check(set(np.unique(cells[..., 3]).tolist()) == {0, 255}, 'alpha 0 / 255')
    check(not (cells[..., 3] == 0).all(axis=(-1, -2)).any(), 'every frame has art')
    check(rep['crossing'] == 0, 'no part crosses a cell edge')
    check(int(cells[0, 0, 0, 0, 0, 30, 20, 3]) == 255 and int(cells[0, 0, 0, 0, 0, 0, 0, 3]) == 0, 'the body at 1x, the grey clear')
    check(not cells[0, 0, 0, 0, 0, 0:2, :, 3].any(), 'the label text is not in a cell')
    sheet(p, 1, odd=True)
    check(refused(lambda: G.cut(p)), 'a block of two colours refused')
    sheet(p, 1, size=(2000, 4124))
    check(refused(lambda: G.cut(p)), 'a sheet of another size refused')
    sheet(p, 1, cross=True)
    check(G.cut(p)[1]['crossing'] >= 1, 'a part across a cell edge found')
    sheet(p, 2)
    pats, st = G.addon_layers(G.cut(p)[0])
    check(st['removed'] == 0 and st['both_diff'] == 0 and st['both_diff_m'] == 0, 'addons that stack: %s' % st)
    check(not pats[0, 1, 0, 0, 0, 30:50, 20:30, 3].any(), 'pattern 1 holds no body pixel')
    check(pats[0, 1, 0, 0, 0, 27:30, 20:32, 3].all(), 'pattern 1 holds the band')
    sheet(p, 2, clear=True, both_off=True)
    pats, st = G.addon_layers(G.cut(p)[0])
    check(st['removed'] > 0, 'a pixel addon 1 clears is counted')
    check(0 < st['both_diff'] < 0.05, 'a differing 1+2 row: %s' % st['both_diff'])
    cells = G.cut(p)[0]
    disp, short, after = G.placement(cells)
    check(disp[0] >= 0 and disp[1] >= 0, 'displacement never below 0')
    (sx, sy), _ = G.standing(cells)
    check(short == (disp[0] - round(sx - 16.5), disp[1] - round(sy - 20)), 'short is the rest: %s' % (short,))


def build_checks(tmp):
    from datspr import Dat
    from import_outfits import parse_body
    src = os.path.join(tmp, 'src')
    os.makedirs(src)
    outs = []
    for i in range(2):
        s12 = sheet(os.path.join(src, 's%d.png' % i), 3 + i)
        outs.append(('t%d' % i, s12, 'Test %d' % i, 'Teste %d' % i, 'x'))
    odat, ospr = WT.input_pair(tmp)
    ms = G.measured([src], 3, outs)
    table = [{h: str(r[h]) for h in G.HEADER} for r, _s in ms]
    sums = {r['src']: W.spec_digest(sp) for r, sp in ms}
    out = os.path.join(tmp, 'out')
    ids = G.build(odat, ospr, out, [src], table=table, sums=sums, first=3, log=lambda *_: None, outfits=outs)
    check(ids == [3, 4], 'built ids %s' % ids)
    d = Dat(os.path.join(out, 'Tibia.dat'))
    for r in table:
        gs = parse_body(d, d.outfit(int(r['new'])))
        check([(g.w, g.h, g.layers, g.px, g.py, g.pz, g.phases) for g in gs] == [(2, 2, 1, 4, 3, 2, 8)] * 2, 'outfit shape')
        check(gs[0].anim[3][0] == 200 and gs[1].anim[3][0] == 100, 'idle 200 ms, walk 100 ms')
        check(dict(d.outfit(int(r['new'])).flags) == {'displacement': (int(r['disp_x']), int(r['disp_y']))}, 'the displacement flag')
    nd, ns = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
    check(G.live(nd, ns, table=table, sums=sums, first=3, log=lambda *_: None, assets=122) == [], 'live on the built pair')
    check(G.live(odat, ospr, table=table, sums=sums, first=3, log=lambda *_: None, assets=121) == [], 'pending below pair 122')
    check(G.live(odat, ospr, table=table, sums=sums, first=3, log=lambda *_: None, assets=122) != [], 'a problem from pair 122')
    bad = dict(sums)
    bad[table[0]['src']] = '0' * 64
    check(G.live(nd, ns, table=table, sums=bad, first=3, log=lambda *_: None, assets=122) != [], 'other pictures are a problem')
    out2 = os.path.join(tmp, 'out2')
    G.build(odat, ospr, out2, [src], table=table, sums=sums, first=3, log=lambda *_: None, outfits=outs)
    for f in ('Tibia.dat', 'Tibia.spr'):
        check(hashlib.md5(open(os.path.join(out, f), 'rb').read()).digest() ==
              hashlib.md5(open(os.path.join(out2, f), 'rb').read()).digest(), 'the same bytes twice: %s' % f)
    check(refused(lambda: G.build(odat, ospr, os.path.join(tmp, 'o3'), [src], table=table, sums=sums, first=4,
                                  log=lambda *_: None, outfits=outs)), 'another outfit count refused')
    check(refused(lambda: G.build(odat, ospr, out, [src], table=table, sums=sums, first=3, log=lambda *_: None,
                                  outfits=outs)), 'an existing output folder refused')
    check(refused(lambda: G.build(odat, ospr, os.path.join(tmp, 'o4'), [src], table=table, sums=bad, first=3,
                                  log=lambda *_: None, outfits=outs)), 'a sheet that does not cut to the sums refused')


def main():
    tmp = tempfile.mkdtemp(prefix='o1024t')
    try:
        committed()
        cut_checks(tmp)
        build_checks(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('gen_owner_outfits_test: %s' % ('FAILED %d' % failed if failed else 'ok'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
