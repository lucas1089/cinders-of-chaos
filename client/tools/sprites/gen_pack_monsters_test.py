#!/usr/bin/env python3
"""Test of gen_pack_monsters.py (O909): python3 -I client/tools/sprites/gen_pack_monsters_test.py

The committed table, sums, monster files and map against the rules (each rule with a failing case); the named exception (both keys,
reason "low, floating body", the floaters row, never sheared); synthetic pack sheets drawn here (4 rows south, north, west, east of
square cells, an idle of 6 and a walk of 8, hard alpha, the pack's file names): discovery by the idle sheet and its walk sibling (a copy
of the files is one character), the rows turned to the engine order, the frames on one canvas, the craft form, 3x3, idle phases from the
frame count (300 or 200 ms), walk 8 of 100 ms, the floaters row on the tile, a key outside the exception held to the O728 lean band;
`build` / `live` on a small synthetic input pair (first id 3): the same bytes twice, an input pair of another outfit count or another dat
md5 and an existing output folder refused, `live` against other sums, a pair without the outfits pending below pair 109 and a problem
from it, `sums_problems` against a changed table. Needs numpy and Pillow (the fx venv of CI). Nothing drawn here is art of anyone."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import gen_pack_monsters as A  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402
from datspr import Dat  # noqa: E402
from import_outfits import parse_body  # noqa: E402

failed = 0
QUIET = dict(log=lambda *_: None)


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def figure(seed, row, i, cell):
    """a floating orb of our own in a cell: a shaded body, a dark rim, an eye placed by the sheet row, bobbing by the frame"""
    a = np.zeros((cell, cell, 4), np.uint8)
    cy, cx, r = cell // 2 + (i % 3) - 1, cell // 2, cell // 4
    yy, xx = np.mgrid[0:cell, 0:cell]
    d2 = (yy - cy) ** 2 + (xx - cx) ** 2
    body = d2 <= r * r
    shade = np.clip(40 + (seed * 13) % 40 + (r * r - d2) * 140 // (r * r), 0, 255)
    a[body, 0] = shade[body] // 2
    a[body, 1] = shade[body] // 3
    a[body, 2] = shade[body]
    a[body, 3] = 255
    rim = body & (d2 >= (r - 1) ** 2)
    a[rim, :3] = (20, 16, 34)
    ex, ey = cx + (0, 0, -r // 2, r // 2)[row], cy + (r // 3, -r // 3, 0, 0)[row]
    if row != 1:                               # the back (north row 1 of the pack) shows no eye
        a[ey - 1:ey + 2, ex - 1:ex + 2, :3] = (220, 60, 230)
    a[cy + r:cy + r + 2 + (i % 2), cx - 2:cx + 2, :3] = (180, 120, 90)
    a[cy + r:cy + r + 2 + (i % 2), cx - 2:cx + 2, 3] = 255
    return a


def sheet(path, seed, frames, cell=64):
    s = np.zeros((4 * cell, frames * cell, 4), np.uint8)
    for row in range(4):
        for i in range(frames):
            s[row * cell:(row + 1) * cell, i * cell:(i + 1) * cell] = figure(seed, row, i, cell)
    Image.fromarray(s, 'RGBA').save(path)


def pack(root, name, seed, idle=6, walk=8, cell=64):
    os.makedirs(root, exist_ok=True)
    sheet(os.path.join(root, '%s_Idle_without_shadow.png' % name), seed, idle, cell)
    sheet(os.path.join(root, '%s_Walk_without_shadow.png' % name), seed + 1, walk, cell)
    return A.W._sha12(os.path.join(root, '%s_Idle_without_shadow.png' % name))


def main():
    # ---- the committed files
    t = A.rows()
    check(A.problems() == [], 'committed table: %s' % A.problems())
    check(A.monster_problems() == [], 'monsters: %s' % A.monster_problems())
    check(A.write_map(check=True) == [], 'monster_pack_looks.csv is current')
    check(A.map_rows() == [('Riftshard Golem', 3326, 3762), ('Hollowgaze Horror', 1449, 3763)], 'the map: %s' % A.map_rows())
    check([int(r['new']) for r in t] == [3762, 3763] and A.FIRST_NEW == 3762 and A.PAIR == 109, 'outfits 3762-3763 after the 3,761 of pair 108')
    check(all(r['tiles'] == '3x3' and r['lean'] == '0.00' and r['scale'] == '1.00' and r['float'] == '1' and r['walk'] == '8'
              and r['art'] == 'pack' for r in t), 'every look 3x3, never sheared, at game size, a floater, walk 8')
    check(A.EXCEPTIONS == {'shardgolem': 'low, floating body', 'gazehorror': 'low, floating body'}, 'the named exception: %s' % A.EXCEPTIONS)
    check(set(A.FLOAT) == set(A.KEYS), 'both keys take the floaters row')
    check(all(len(v) == 64 for v in A.read_sums().values()) and set(A.read_sums()) == {'3762', '3763'}, 'the sums')
    sys.path.insert(0, os.path.join(A.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_PACK_MONSTERS == A.PAIR, 'client_pair.PAIR_PACK_MONSTERS is the pair of the outfits')
    for f in (A.TABLE, A.SUMS, __file__, A.__file__):
        low = open(f, encoding='utf-8').read().lower()
        check('be' + 'holder' not in low and 'craft' + 'pix' not in low, '%s names no pack' % os.path.basename(f))

    # ---- failing cases of the rules
    check(any('new id' in x for x in A.problems([dict(t[0], new='3800'), t[1]])), 'a wrong id')
    check(any('sums' in x for x in A.problems(t, {})), 'sums naming other outfits')
    check(any('never sheared' in x for x in A.problems([dict(t[0], lean='0.25'), t[1]])), 'a sheared row')
    check(any('float' in x for x in A.problems([dict(t[0], float='0'), t[1]])), 'the floaters row of the exception')
    check(any('craft' in x for x in A.problems([dict(t[0], craft='shiny'), t[1]])), 'a craft form outside FORMS')
    check(any('ROWS' in x or 'rows' in x for x in A.problems([t[1], t[0]])), 'the rows out of order')
    check(A.D.FLOAT == ('aberration',) and A.D.lean_problems is A._DRIVE_LEAN, 'the drive rules are back after the checks')

    tmp = tempfile.mkdtemp(prefix='o909test')
    try:
        folder = os.path.join(tmp, 'mon')
        os.makedirs(folder)
        shutil.copy(os.path.join(A.MONSTER_DIR, 'hollowgaze_horror.xml'), folder)
        src = open(os.path.join(A.MONSTER_DIR, 'riftshard_golem.xml'), encoding='utf-8').read()
        for bad_m, text in ((src.replace('type="3326"', 'type="3762"'), 'stand-in'), (src.replace('min="1630"', 'min="1600"'), '<level>'),
                            (src.replace('name="Riftshard Golem"', 'name="Golem"'), 'names'),
                            (src.replace('<flag summonable="0"/>', '<flag boss="1"/>'), 'no boss')):
            open(os.path.join(folder, 'riftshard_golem.xml'), 'w', encoding='utf-8').write(bad_m)
            check(any(text in x for x in A.monster_problems(folder=folder)), 'monster rule %s' % text)
        sw = os.path.join(tmp, 'sw.csv')
        open(sw, 'w').write('plan,old,new,share\nx,Old,Riftshard Golem,1\n')
        check(any('Hollowgaze Horror spawns in no hunt' in x for x in A.monster_problems(swaps=sw)), 'a monster without a swap row')

        # ---- synthetic packs
        src_dir = os.path.join(tmp, 'packs')
        c1 = pack(os.path.join(src_dir, 'a', 'PNG'), 'Thing1', 3)
        c2 = pack(os.path.join(src_dir, 'b'), 'Thing2', 7, idle=4, cell=128)
        pack(os.path.join(src_dir, 'a', 'copy'), 'Thing1', 3)          # the same sheets twice: one character
        os.makedirs(os.path.join(src_dir, 'c'))
        sheet(os.path.join(src_dir, 'c', 'Lone_Idle_without_shadow.png'), 9, 4)   # no walk sibling: no character
        found = A.discover([src_dir])
        check(sorted(c.id for c in found) == sorted([c1, c2]), 'discovery: two characters, a copy once, no lone idle: %s' % [c.id for c in found])
        sh = A.read_sheet(found[[c.id for c in found].index(c1)].idle)
        check([len(sh[d]) for d in range(4)] == [6] * 4, 'six idle frames a direction')
        ref = figure(3, 0, 0, 64)
        check(np.array_equal(sh[2][0], A.D.G.cut(ref)), 'the engine south is the pack\'s first row')
        check(np.array_equal(sh[0][0], A.D.G.cut(figure(3, 1, 0, 64))) and np.array_equal(sh[3][0], A.D.G.cut(figure(3, 2, 0, 64)))
              and np.array_equal(sh[1][0], A.D.G.cut(figure(3, 3, 0, 64))), 'north, west and east from rows 2, 3 and 4')
        bad_sheet = os.path.join(tmp, 'bad.png')
        Image.fromarray(np.zeros((100, 64, 4), np.uint8), 'RGBA').save(bad_sheet)
        try:
            A.read_sheet(bad_sheet)
        except ValueError as e:
            check('square cells' in str(e), 'a sheet of other rows refused: %s' % e)
        else:
            check(False, 'a sheet of other rows passed')

        want = ((c1, 'shardgolem', 'pack'), (c2, 'gazehorror', 'pack'))
        ms = A.measured([src_dir], want, first=3)
        tbl = [r for r, _p in ms]
        sums = A.pack_sums(ms)
        check([(r['new'], r['tiles'], r['lean'], r['float'], r['idle'], r['idle_ms'], r['walk'], r['walk_ms']) for r in tbl] ==
              [('3', '3x3', '0.00', '1', '6', '200', '8', '100'), ('4', '3x3', '0.00', '1', '4', '300', '8', '100')], 'the rows: %s' % tbl)
        check(all(r['craft'] in A.FORMS and r['rows_off'].isdigit() for r in tbl), 'a craft form and its rows off')
        for r, placed in ms:
            al = np.concatenate([a[..., 3].ravel() for lst in placed.values() for a in lst])
            check(set(np.unique(al)) <= {0, 144, 255}, '%s: alpha 0 / 144 / 255 only' % r['key'])
            m = A.P.measure_cells(r, placed)
            check(abs(m['stand'][1] - A.P.FLOAT_LOW) <= A.P.STAND_TOL and abs(m['stand'][0] - A.P.TX) <= A.P.STAND_TOL,
                  '%s: the floaters row: lowest pixel on row 29, centred (%s)' % (r['key'], m['stand']))
            check(m['idle_distinct'] >= 2, '%s: the idle moves' % r['key'])
        # a key outside the named exception is held to the O728 lean band (the top-down orb does not lean)
        try:
            A.measured([src_dir], ((c1, 'otherkey', 'pack'),), first=3)
        except SystemExit as e:
            check('O728' in str(e), 'a key outside the exception misses the lean band: %s' % e)
        else:
            check(False, 'a key outside the exception passed the lean band')
        try:
            A.measured([src_dir], (('0' * 12, 'shardgolem', 'pack'),), first=3)
        except SystemExit as e:
            check('no pack character' in str(e), 'an unknown src refused')

        # ---- the pair
        odat, ospr = WT.input_pair(tmp)
        out = os.path.join(tmp, 'out')
        new = A.build(odat, ospr, out, [src_dir], want, first=3, dat_md5=None, **QUIET)
        check(new == [3, 4], 'new ids %s' % new)
        paths = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        d = Dat(paths[0])
        check(len(d.outfits) == 4, 'two old outfits and two new')
        g0, g1 = parse_body(d, d.outfit(3))
        check((g0.phases, g1.phases, (g0.w, g0.h)) == (6, 8, (3, 3)), 'idle 6, walk 8, 3x3')
        check(g0.anim == (0, 0, 0, (200, 200) * 6) and g1.anim == (0, 0, 0, (100, 100) * 8), 'durations')
        check(A.live(*paths, table=tbl, sums=sums, first=3, **QUIET) == [], 'live passes: %s' % A.live(*paths, table=tbl, sums=sums, first=3, **QUIET))
        check(A.live(*paths, table=tbl, sums={'3': '0' * 64, '4': sums['4']}, first=3, **QUIET) != [], 'live: other sums')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=108, **QUIET) == [], 'live: pending below pair 109')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=109, **QUIET) != [], 'live: a pair without the outfits at 109')
        out2 = os.path.join(tmp, 'again')
        A.build(odat, ospr, out2, [src_dir], want, first=3, dat_md5=None, **QUIET)
        check(open(paths[0], 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read() and
              open(paths[1], 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same pair twice')
        check(A.sums_problems([src_dir], tbl, sums) == [], 'the pack gives the table and the sums')
        check(any('other' in x for x in A.sums_problems([src_dir], [dict(tbl[0], pixels='1'), tbl[1]], sums)), 'a changed table is named')
        for args, kw, text in (((odat, ospr, out, [src_dir], want), dict(first=3, dat_md5=None), 'exists'),
                               ((odat, ospr, os.path.join(tmp, 'o2'), [src_dir], want), dict(first=5, dat_md5=None), 'pair 108'),
                               ((odat, ospr, os.path.join(tmp, 'o3'), [src_dir], want), dict(first=3), 'md5')):
            try:
                A.build(*args, **dict(kw, **QUIET))
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'build did not refuse: ' + text)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check(A.main(['build', 'a', 'b']) == 2 and A.main(['nothing']) == 2, 'usage')
    print('gen_pack_monsters_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
