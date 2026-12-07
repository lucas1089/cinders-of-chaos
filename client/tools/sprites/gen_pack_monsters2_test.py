#!/usr/bin/env python3
"""Test of gen_pack_monsters2.py (O916): python3 -I client/tools/sprites/gen_pack_monsters2_test.py

The committed table, sums, monster files and map against the rules (each rule with a failing case): 24 rows 3764-3787, every look
sheared (k 0.25 to 0.50) and in the O728 band, the skipped characters named with a reason, no pack name in the files. Synthetic pack
sheets drawn here (4 rows south, north, west, east of square cells, an idle of 4 and a walk of 6, hard alpha, the pack's file names):
the rows turned to the engine order, an empty east row drawn from the west row mirrored (column `east` says `mirror`), a row with some
empty cells refused, the k ladder (a tall 3x3 figure takes k 0.25, a short 2x2 figure a steeper k, a figure too short for the band at
K_MAX refused), the standing point, the idle that moves; `build` / `live` on a small synthetic input pair (first id 3): the same bytes
twice, an input pair of another outfit count or another dat md5 and an existing output folder refused, `live` against other sums, a
pair without the outfits pending below pair 115 and a problem from it, `sums_problems` against a changed table. Needs numpy and Pillow
(the fx venv of CI). Nothing drawn here is art of anyone."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import gen_pack_monsters2 as A  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402
import oblique_lean as L  # noqa: E402
from datspr import Dat  # noqa: E402
from import_outfits import parse_body  # noqa: E402

failed = 0
QUIET = dict(log=lambda *_: None)


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def figure(seed, row, i, cell, h):
    """an upright figure of our own, h px tall, feet 3 rows over the cell's bottom: a body, a head, a dark rim on the left, a mark on
    the side the sheet row faces, a hand that moves by the frame and legs that step"""
    a = np.zeros((cell, cell, 4), np.uint8)
    feet, cx, w = cell - 4, cell // 2, max(4, h // 5)
    top = feet - h
    col = (60 + (seed * 37) % 120, 40 + (seed * 11) % 60, 90 + (seed * 23) % 100, 255)
    a[top + 6:feet - 4, cx - w:cx + w] = col                    # body
    a[top:top + 7, cx - 3:cx + 3] = (200, 170, 140, 255)          # head
    a[top + 6:feet - 4, cx - w] = (16, 14, 24, 255)               # rim
    step = (i % 2) * 2
    a[feet - 4:feet + 1 - step, cx - w:cx - w + 3] = (50, 40, 30, 255)   # legs
    a[feet - 4:feet - 1 + step, cx + w - 3:cx + w] = (50, 40, 30, 255)
    hy = top + 10 + (i % 4)
    a[hy:hy + 3, cx + w:cx + w + 3] = (230, 200, 60, 255)         # the hand
    mx = cx + (0, 0, -w + 1, w - 3)[row]
    if row != 1:                                                  # the back (the pack's row 1, north) shows no mark
        a[top + 2:top + 4, mx:mx + 2] = (220, 40, 40, 255)
    return a


def sheet(path, seed, frames, cell, h, empty_row=None, hole=None):
    s = np.zeros((4 * cell, frames * cell, 4), np.uint8)
    for row in range(4):
        if row == empty_row:
            continue
        for i in range(frames):
            if (row, i) == hole:
                continue
            s[row * cell:(row + 1) * cell, i * cell:(i + 1) * cell] = figure(seed, row, i, cell, h)
    Image.fromarray(s, 'RGBA').save(path)


def pack(root, name, seed, h, cell=64, idle=4, walk=6, empty_row=None):
    os.makedirs(root, exist_ok=True)
    sheet(os.path.join(root, '%s_Idle_without_shadow.png' % name), seed, idle, cell, h, empty_row)
    sheet(os.path.join(root, '%s_Walk_without_shadow.png' % name), seed + 1, walk, cell, h, empty_row)
    return A.W._sha12(os.path.join(root, '%s_Idle_without_shadow.png' % name))


def main():
    # ---- the committed files
    t = A.rows()
    check(A.problems() == [], 'committed table: %s' % A.problems())
    check(A.monster_problems() == [], 'monsters: %s' % A.monster_problems())
    check(A.write_map(check=True) == [], 'monster_pack2_looks.csv is current')
    check([int(r['new']) for r in t] == list(range(3764, 3788)) and A.FIRST_NEW == 3764 and A.PAIR == 115, 'outfits 3764-3787 after the 3,763 of pair 114')
    check(all(L.K <= float(r['lean']) <= A.K_MAX and r['scale'] == '1.00' and r['float'] == '0' for r in t),
          'every look sheared by k 0.25-0.50, at its own size, on its feet')
    check(all(any(v != '-' and L.LEAN[0] <= float(v) <= L.LEAN[1] for v in r['leans'].split('/')[1:3]) for r in t),
          'every look leans 9-26 px in east or south')
    check(all(A.LEVEL_MIN <= lv <= A.LEVEL_MAX for _k, _c, _n, _m, lv, _f in A.MONSTERS), 'levels 8-300')
    check({r['tiles'] for r in t} == {'2x2', '3x3'} and all((r['tiles'] == '2x2') == (A.TILES_OF[r['key']] == 2) for r in t), 'sizes')
    check(len(A.SKIPPED) == 6 and all(why for why in A.SKIPPED.values()), 'the skipped characters, each with its reason')
    check(all(len(v) == 64 for v in A.read_sums().values()) and set(A.read_sums()) == {str(x) for x in range(3764, 3788)}, 'the sums')
    sys.path.insert(0, os.path.join(A.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_PACK_MONSTERS2 == A.PAIR, 'client_pair.PAIR_PACK_MONSTERS2 is the pair of the outfits')
    for f in (A.TABLE, A.SUMS, __file__, A.__file__, A.MAP):
        low = open(f, encoding='utf-8').read().lower()
        check('craft' + 'pix' not in low and 'gno' + 'll' not in low and 'mushroom-' + 'sprites' not in low, '%s names no pack' % os.path.basename(f))

    # ---- failing cases of the rules
    t2 = [dict(r) for r in t]
    check(any('new id' in x for x in A.problems([dict(t[0], new='3800')] + t2[1:])), 'a wrong id')
    check(any('sums' in x for x in A.problems(t, {})), 'sums naming other outfits')
    check(any('lean' in x for x in A.problems([dict(t[0], lean='0.10')] + t2[1:])), 'a look not sheared enough')
    check(any('lean' in x for x in A.problems([dict(t[0], lean='0.60')] + t2[1:])), 'a look sheared past K_MAX')
    check(any('size' in x for x in A.problems([dict(t[0], tiles='3x3')] + t2[1:])), 'a size other than MONSTERS gives')
    check(any('float' in x for x in A.problems([dict(t[0], float='1')] + t2[1:])), 'a floater')
    check(any('craft' in x for x in A.problems([dict(t[0], craft='shiny')] + t2[1:])), 'a craft form outside FORMS')
    check(any('walk' in x for x in A.problems([dict(t[0], walk='3')] + t2[1:])), 'a walk under 4')
    check(any('MONSTERS' in x for x in A.problems([t[1], t[0]] + t2[2:])), 'the rows out of order')
    check(A.level_range(9) == (7, 11) and A.level_range(298) == (269, 327), 'the <level> rule')

    tmp = tempfile.mkdtemp(prefix='o916test')
    try:
        folder = os.path.join(tmp, 'mon')
        shutil.copytree(A.MONSTER_DIR, folder)
        src = open(os.path.join(A.MONSTER_DIR, 'dustjaw_raider.xml'), encoding='utf-8').read()
        for bad_m, text in ((src.replace('type="297"', 'type="3764"'), 'stand-in'), (src.replace('min="7"', 'min="6"'), '<level>'),
                            (src.replace('name="Dustjaw Raider"', 'name="Raider"'), 'names'),
                            (src.replace('<flag summonable="0"/>', '<flag boss="1"/>'), 'no boss')):
            open(os.path.join(folder, 'dustjaw_raider.xml'), 'w', encoding='utf-8').write(bad_m)
            check(any(text in x for x in A.monster_problems(folder=folder)), 'monster rule %s' % text)
        sw = os.path.join(tmp, 'sw.csv')
        open(sw, 'w').write('plan,old,new,share\nx,Old,Dustjaw Raider,1\n')
        check(any('Brickhold Thirster spawns in no hunt' in x for x in A.monster_problems(swaps=sw)), 'a monster without a swap row')

        # ---- synthetic packs
        src_dir = os.path.join(tmp, 'packs')
        c1 = pack(os.path.join(src_dir, 'a', 'PNG'), 'Thing1', 3, 36)                    # a 2x2 figure, needs a steeper k
        c2 = pack(os.path.join(src_dir, 'b'), 'Thing2', 7, 76, cell=128)                 # a tall 3x3 figure, k 0.25 is enough
        c3 = pack(os.path.join(src_dir, 'c'), 'Thing3', 5, 36, empty_row=3)              # no east row: the west row mirrored
        c4 = pack(os.path.join(src_dir, 'd'), 'Thing4', 9, 14)                           # too short for the band
        hole = os.path.join(tmp, 'hole')
        os.makedirs(hole)
        sheet(os.path.join(hole, 'H_Idle_without_shadow.png'), 2, 4, 64, 36, hole=(2, 1))
        try:
            A.read_sheet(os.path.join(hole, 'H_Idle_without_shadow.png'))
        except ValueError as e:
            check('empty cell' in str(e), 'a row with an empty cell refused: %s' % e)
        else:
            check(False, 'a row with an empty cell passed')
        found = {c.id: c for c in A.K.discover([src_dir])}
        cells, how = A.read_sheet(found[c3].idle)
        check(how == {0: 'own', 1: 'mirror', 2: 'own', 3: 'own'}, 'east drawn from west: %s' % how)
        check(np.array_equal(cells[1][0], cells[3][0][:, ::-1]), 'the east picture is the west one mirrored')
        cells, how = A.read_sheet(found[c1].idle)
        check(np.array_equal(cells[2][0], A.D.G.cut(figure(3, 0, 0, 64, 36))) and np.array_equal(cells[0][0], A.D.G.cut(figure(3, 1, 0, 64, 36))),
              'the engine south and north are the pack\'s rows 1 and 2')

        want = ((c1, 'one'), (c2, 'two'), (c3, 'three'))
        tiles = {'one': 2, 'two': 3, 'three': 2}
        ms = A.measured([src_dir], want, first=3, tiles=tiles)
        tbl = [r for r, _p in ms]
        sums = A.pack_sums(ms)
        check([(r['new'], r['tiles'], r['idle'], r['idle_ms'], r['walk'], r['walk_ms'], r['west'], r['east']) for r in tbl] ==
              [('3', '2x2', '4', '300', '6', '100', 'own', 'own'), ('4', '3x3', '4', '300', '6', '100', 'own', 'own'),
               ('5', '2x2', '4', '300', '6', '100', 'own', 'mirror')], 'the rows: %s' % tbl)
        check(tbl[1]['lean'] == '0.25' and float(tbl[0]['lean']) > 0.25, 'k 0.25 for the tall figure, a steeper k for the short one: %s %s'
              % (tbl[0]['lean'], tbl[1]['lean']))
        for r, placed in ms:
            check(L.lean_ok(placed), '%s: in the O728 band (%s)' % (r['key'], r['leans']))
            al = np.concatenate([a[..., 3].ravel() for lst in placed.values() for a in lst])
            check(set(np.unique(al)) <= {0, 255}, '%s: hard alpha' % r['key'])
            m = A.P.measure_cells(r, placed)
            check(abs(m['stand'][0] - A.P.TX) <= A.P.STAND_TOL and abs(m['stand'][1] - m['want_y']) <= A.P.STAND_TOL,
                  '%s: the standing point (%s)' % (r['key'], m['stand']))
            check(m['idle_distinct'] >= 2, '%s: the idle moves' % r['key'])
        try:
            A.measured([src_dir], ((c4, 'four'),), first=3, tiles={'four': 2})
        except SystemExit as e:
            check('O728' in str(e), 'a figure too short for the band at K_MAX refused: %s' % e)
        else:
            check(False, 'a figure too short for the band passed')
        try:
            A.measured([src_dir], (('0' * 12, 'one'),), first=3, tiles=tiles)
        except SystemExit as e:
            check('no pack character' in str(e), 'an unknown src refused')

        # ---- the pair
        odat, ospr = WT.input_pair(tmp)
        out = os.path.join(tmp, 'out')
        new = A.build(odat, ospr, out, [src_dir], want, first=3, dat_md5=None, tiles=tiles, **QUIET)
        check(new == [3, 4, 5], 'new ids %s' % new)
        paths = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        d = Dat(paths[0])
        check(len(d.outfits) == 5, 'two old outfits and three new')
        g0, g1 = parse_body(d, d.outfit(4))
        check((g0.phases, g1.phases, (g0.w, g0.h)) == (4, 6, (3, 3)), 'idle 4, walk 6, 3x3')
        check(g0.anim == (0, 0, 0, (300, 300) * 4) and g1.anim == (0, 0, 0, (100, 100) * 6), 'durations')
        got = A.live(*paths, table=tbl, sums=sums, first=3, **QUIET)
        check(got == [], 'live passes: %s' % got)
        check(A.live(*paths, table=tbl, sums={'3': '0' * 64, '4': sums['4'], '5': sums['5']}, first=3, **QUIET) != [], 'live: other sums')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=114, **QUIET) == [], 'live: pending below pair 115')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=115, **QUIET) != [], 'live: a pair without the outfits at 115')
        out2 = os.path.join(tmp, 'again')
        A.build(odat, ospr, out2, [src_dir], want, first=3, dat_md5=None, tiles=tiles, **QUIET)
        check(open(paths[0], 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read() and
              open(paths[1], 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same pair twice')
        check(A.sums_problems([src_dir], tbl, sums) == [], 'the pack gives the table and the sums')
        check(any('other' in x for x in A.sums_problems([src_dir], [dict(tbl[0], pixels='1')] + tbl[1:], sums)), 'a changed table is named')
        for args, kw, text in (((odat, ospr, out, [src_dir], want), dict(first=3, dat_md5=None, tiles=tiles), 'exists'),
                               ((odat, ospr, os.path.join(tmp, 'o2'), [src_dir], want), dict(first=5, dat_md5=None, tiles=tiles), 'pair 114'),
                               ((odat, ospr, os.path.join(tmp, 'o3'), [src_dir], want), dict(first=3, tiles=tiles), 'md5')):
            try:
                A.build(*args, **dict(kw, **QUIET))
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'build did not refuse: ' + text)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check(A.main(['build', 'a', 'b']) == 2 and A.main(['nothing']) == 2, 'usage')
    print('gen_pack_monsters2_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
