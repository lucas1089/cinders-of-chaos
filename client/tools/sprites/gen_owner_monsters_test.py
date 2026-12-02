#!/usr/bin/env python3
"""Test of gen_owner_monsters.py (O841): python3 -I client/tools/sprites/gen_owner_monsters_test.py

The committed table, sums, sources, sheet frames, monster file and map against the rules (each rule with a failing case); the committed
pictures build as the table and the sums say (every frame rule, the O728 lean; a key of AS_DRAWN skips the lean only); `sheet_import` of a
synthetic sheet (4 rows x 8 frames of 96 px, drawn here at the game's angle): the standing picture is walk frame 0, the walk the 8 frames,
the idle a breath of 4 that moves, a sheet of another size refused; `build` / `live` on a small synthetic input pair (first id 3): the
new outfit 3x3, idle 4 of 300 ms and walk 8 of 100 ms, the same bytes twice, an input pair of another outfit count or another dat md5
and an existing output folder refused, `live` against other sums, a pair without the outfit pending below pair 94 and a problem from it.
Needs numpy and Pillow (the fx venv of CI). Nothing drawn here is art of anyone."""
import csv
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import gen_owner_monsters as A  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402
import oblique_lean as L  # noqa: E402
from datspr import Dat  # noqa: E402
from import_outfits import parse_body  # noqa: E402

failed = 0


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def figure(seed, di, i, lean=True):
    """a 96 x 96 figure of our own (a block body on two legs, hard alpha), sheared to the game's angle unless lean is False"""
    rng = np.random.default_rng(seed * 100 + di * 10 + i)
    a = np.zeros((96, 96, 4), np.uint8)
    x = 36 + 2 * di
    a[24:66, x:x + 24, :3] = rng.integers(30, 220, (42, 24, 3))
    a[24:66, x:x + 24, 3] = 255
    for lx in (x + 3 + (i % 2), x + 15 - (i % 2)):
        a[66:84, lx:lx + 5, :3] = 60
        a[66:84, lx:lx + 5, 3] = 255
    return L.shear(a, 0.25, L.feet_row(a)) if lean else a


def sheet(path, seed, lean=True, size=(96, 96)):
    s = np.zeros((4 * size[1], 8 * size[0], 4), np.uint8)
    for di in range(4):
        for i in range(8):
            f = figure(seed, di, i, lean)[:size[1], :size[0]]
            s[di * size[1]:(di + 1) * size[1], i * size[0]:(i + 1) * size[0]] = f
    Image.fromarray(s, 'RGBA').save(path)


def write_csv(path, rows_):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows_[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows_)


def main():
    # ---- the committed files
    check(A.problems() == [], 'committed table: %s' % A.problems())
    check(A.sources_problems() == [], 'sources: %s' % A.sources_problems())
    check(A.sheet_problems() == [], 'the committed frames are the sheet\'s: %s' % A.sheet_problems())
    check(A.monster_problems() == [], 'monsters: %s' % A.monster_problems())
    check(A.write_map(check=True) == [], 'monster_owner_looks.csv is current')
    check(A.map_rows() == [('Ghoul Shaman', 3234, 3747)], 'the map: the stand-in 3234, outfit 3747: %s' % A.map_rows())
    t = A.rows()
    check([int(r['new']) for r in t] == [3747] and A.FIRST_NEW == 3747 and A.PAIR == 94, 'outfit 3747 after the 3,746 of pair 93')
    check(all(r['tiles'] == '3x3' and r['lean'] == '0.00' and r['scale'] == '1.00' and (r['idle'], r['walk']) == ('4', '8') for r in t),
          'every look 3x3, never sheared, idle 4 and walk 8')
    check(A.built_problems() == [], 'the committed pictures build as the table: %s' % A.built_problems())
    check(A.AS_DRAWN == {}, 'the ghoul shaman leans in the band: no AS_DRAWN key')
    sys.path.insert(0, os.path.join(A.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_GHOUL == A.PAIR, 'client_pair.PAIR_GHOUL is the pair of the outfits')

    tmp = tempfile.mkdtemp(prefix='o841test')
    try:
        # ---- failing cases of the rules
        check(any('new id' in x for x in A.problems([dict(t[0], new='3800')])), 'a wrong id')
        check(any('sums' in x for x in A.problems(t, {})), 'sums naming other outfits')
        check(any('redraw is never sheared' in x for x in A.problems([dict(t[0], lean='0.25')])), 'a sheared row')
        ss = list(csv.DictReader(open(A.SOURCES, newline='', encoding='utf-8')))
        ps = os.path.join(tmp, 's.csv')
        for bad_s, text in ((dict(ss[0], monster='Nobody'), 'MONSTERS gives'), (dict(ss[0], owner_date='today'), 'date'),
                            (dict(ss[0], sheet_sha256='0' * 64), 'sha256'), (dict(ss[0], key='other'), 'keys')):
            write_csv(ps, [bad_s])
            check(any(text in x for x in A.sources_problems(ps)), 'sources rule %s' % text)
        folder = os.path.join(tmp, 'mon')
        os.makedirs(folder)
        src = open(os.path.join(A.MONSTER_DIR, 'ghoul_shaman.xml'), encoding='utf-8').read()
        for bad_m, text in ((src.replace('type="3234"', 'type="3747"'), 'stand-in'), (src.replace('min="1430"', 'min="1400"'), '<level>'),
                            (src.replace('name="Ghoul Shaman"', 'name="Ghoul"'), 'names'),
                            (src.replace('<flag summonable="0"/>', '<flag boss="1"/>'), 'no boss')):
            open(os.path.join(folder, 'ghoul_shaman.xml'), 'w', encoding='utf-8').write(bad_m)
            check(any(text in x for x in A.monster_problems(folder=folder)), 'monster rule %s' % text)
        sw = os.path.join(tmp, 'sw.csv')
        open(sw, 'w').write('plan,old,new,share\nx,Old,Other,1\n')
        check(any('spawns in no hunt' in x for x in A.monster_problems(swaps=sw)), 'a monster without a swap row')

        # ---- a synthetic sheet -> the redraw layout
        sh = os.path.join(tmp, 'sheet.png')
        sheet(sh, 4)
        root = os.path.join(tmp, 'root')
        A.sheet_import(sh, 'ghoulshaman', root, log=lambda *_: None)
        got = sorted(os.listdir(os.path.join(root, 'ghoulshaman')))
        check(got == sorted(A.D.STANDING + ('idle', 'sheet.png', 'walk')), 'sheet, standing pictures, idle and walk: %s' % got)
        pics = A.pictures_of_sheet(sh)
        south = np.array(Image.open(os.path.join(root, 'ghoulshaman', 'south.png')))
        check(np.array_equal(south, pics['walk'][2][0]), 'the standing picture is walk frame 0')
        idle = [np.array(Image.open(os.path.join(root, 'ghoulshaman', 'idle', 'south', 'frame_%03d.png' % i))) for i in range(4)]
        check(np.array_equal(idle[0], south) and any(not np.array_equal(idle[0], a) for a in idle[1:]), 'the idle breathes')
        check(len(os.listdir(os.path.join(root, 'ghoulshaman', 'walk', 'west'))) == 8, 'walk 8 frames')
        check(A.sheet_problems(root) == [], 'the imported frames are the sheet\'s: %s' % A.sheet_problems(root))
        Image.fromarray(np.zeros((96, 96, 4), np.uint8), 'RGBA').save(os.path.join(root, 'ghoulshaman', 'walk', 'east', 'frame_003.png'))
        Image.fromarray(south, 'RGBA').save(os.path.join(root, 'ghoulshaman', 'walk', 'east', 'frame_009.png'))
        bad = A.sheet_problems(root)
        check(any('frame_003.png is not' in x for x in bad) and any('frame_009.png belongs to no frame' in x for x in bad),
              'sheet_problems names a changed frame and a stray one: %s' % bad)
        A.sheet_import(sh, 'ghoulshaman', root, log=lambda *_: None)
        check(A.sheet_problems(root) == [], 'a second import writes the sheet\'s frames again')
        small = os.path.join(tmp, 'small.png')
        sheet(small, 4, size=(64, 64))
        for args, text in (((small, 'ghoulshaman'), 'a sheet of'), ((sh, 'nobody'), 'no key')):
            try:
                A.sheet_import(*args, root=root, log=lambda *_: None)
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'sheet_import did not refuse: ' + text)

        want = ((None, 'ghoulshaman', 'redraw'),)
        ms = A.measured(root, want, first=3)
        tbl = [r for r, _p in ms]
        sums = A.D.pack_sums(ms)
        check([(r['new'], r['tiles'], r['lean'], r['idle'], r['idle_ms'], r['walk'], r['walk_ms']) for r in tbl] ==
              [('3', '3x3', '0.00', '4', '300', '8', '100')], 'the rows: %s' % tbl)
        # an upright sheet misses the band; AS_DRAWN (the owner's word) lets it through
        up = os.path.join(tmp, 'up.png')
        sheet(up, 5, lean=False)
        root_up = os.path.join(tmp, 'root_up')
        A.sheet_import(up, 'ghoulshaman', root_up, log=lambda *_: None)
        try:
            A.measured(root_up, want, first=3)
        except SystemExit as e:
            check('O728' in str(e), 'an upright sheet misses the lean band: %s' % e)
        else:
            check(False, 'an upright sheet passed the lean band')
        A.AS_DRAWN['ghoulshaman'] = 'test'
        try:
            check(len(A.measured(root_up, want, first=3)) == 1, 'AS_DRAWN skips the lean band')
        finally:
            A.AS_DRAWN.clear()
        check(A.D.lean_problems is A._DRIVE_LEAN, 'the drive rule is back after the measure')

        # ---- the pair
        odat, ospr = WT.input_pair(tmp)
        out = os.path.join(tmp, 'out')
        new = A.build(odat, ospr, out, root, want, first=3, dat_md5=None, log=lambda *_: None)
        check(new == [3], 'new ids %s' % new)
        paths = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        d = Dat(paths[0])
        check(len(d.outfits) == 3, 'two old outfits and one new')
        g0, g1 = parse_body(d, d.outfit(3))
        check((g0.phases, g1.phases, (g0.w, g0.h)) == (4, 8, (3, 3)), 'idle 4, walk 8, 3x3')
        check(g0.anim == (0, 0, 0, (300, 300) * 4) and g1.anim == (0, 0, 0, (100, 100) * 8), 'durations')
        quiet = dict(log=lambda *_: None)
        check(A.live(*paths, table=tbl, sums=sums, first=3, **quiet) == [], 'live passes')
        check(A.live(*paths, table=tbl, sums={'3': '0' * 64}, first=3, **quiet) != [], 'live: other sums')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=93, **quiet) == [], 'live: pending below pair 94')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=94, **quiet) != [], 'live: a pair without the outfit at 94')
        out2 = os.path.join(tmp, 'again')
        A.build(odat, ospr, out2, root, want, first=3, dat_md5=None, log=lambda *_: None)
        check(open(paths[0], 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read() and
              open(paths[1], 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same pair twice')
        for args, kw, text in (((odat, ospr, out, root, want), dict(first=3, dat_md5=None), 'exists'),
                               ((odat, ospr, os.path.join(tmp, 'o2'), root, want), dict(first=5, dat_md5=None), 'pair 93'),
                               ((odat, ospr, os.path.join(tmp, 'o3'), root, want), dict(first=3), 'md5'),
                               ((odat, ospr, os.path.join(tmp, 'o4'), root, ((None, 'ghost', 'redraw'),)), dict(first=3, dat_md5=None),
                                'no redraw character')):
            try:
                A.build(*args, log=lambda *_: None, **kw)
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'build did not refuse: ' + text)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check(A.main(['build', 'a', 'b']) == 2 and A.main(['nothing']) == 2, 'usage')
    print('gen_owner_monsters_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
