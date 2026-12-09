#!/usr/bin/env python3
"""Test of gen_banana_monsters.py (O948): python3 -I client/tools/sprites/gen_banana_monsters_test.py

The committed table, sums, words, pictures, monsters and map against the rules (each rule with a failing case: a wrong id, sums naming
other outfits, rows out of order, a sheared row, a 4x4 row, words off the keys or naming another source, a monster file with another
name, a look of the new outfits, another level or a boss flag, a monster in no hunt swap); the committed pictures build as the table
and the sums say (every frame rule, the O728 lean band); the size swap of tiles() is undone after the block; the art pass held (alpha 0
or 255 only, the standing picture is idle frame 0, the Crimson Lich's robe dark: no robe pixel above a value of 0.36); `build` / `live`
on a small synthetic input pair (first id 3) with the committed pictures: two 3x3 outfits, idle 4 of 300 ms and walk 8 of 100 ms, the
same bytes twice, `live` pending below pair 118 and a problem from it, an input pair of another outfit count, a synthetic pair without
the O947 outfits and an existing output folder refused. Needs numpy and Pillow (the fx venv of CI)."""
import colorsys
import csv
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_banana_monsters as A  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402
from datspr import Dat  # noqa: E402
from import_outfits import parse_body  # noqa: E402

failed = 0


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def write_csv(path, rows_):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows_[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows_)


def art_checks():
    import numpy as np
    from PIL import Image
    for k in A.KEYS:
        base = os.path.join(A.ROOT, k)
        for d in ('north', 'east', 'south', 'west'):
            check(open(os.path.join(base, d + '.png'), 'rb').read() == open(os.path.join(base, 'idle', d, 'frame_000.png'), 'rb').read(),
                  '%s %s: the standing picture is idle frame 0' % (k, d))
        for grp, n in (('idle', 4), ('walk', 8)):
            for d in ('north', 'east', 'south', 'west'):
                for i in range(n):
                    a = np.array(Image.open(os.path.join(base, grp, d, 'frame_%03d.png' % i)).convert('RGBA'))
                    check(set(np.unique(a[..., 3]).tolist()) <= {0, 255}, '%s %s %s %d: hard alpha' % (k, grp, d, i))
    a = np.array(Image.open(os.path.join(A.ROOT, 'crimsonlich', 'south.png')).convert('RGBA'))
    top = 0.0
    for c in {tuple(x) for x in a[a[..., 3] > 0][:, :3].tolist()}:
        h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in c])
        if s > 0.4 and (h * 360 >= 300 or h * 360 < 4):
            top = max(top, v)
    check(0 < top <= 0.36, 'the Crimson Lich robe is dark (value %.2f)' % top)


def main():
    # ---- the committed files
    check(A.problems() == [], 'committed table: %s' % A.problems())
    check(A.words_problems() == [], 'words: %s' % A.words_problems())
    check(A.monster_problems() == [], 'monsters: %s' % A.monster_problems())
    check(A.write_map(check=True) == [], 'monster_banana_looks.csv is current')
    mr = A.map_rows()
    check([r[2] for r in mr] == [3764, 3765], 'the map: outfits 3764-3765')
    check([r[1] for r in mr] == [3204, 1421], 'the stand-in looks are the committed ones: %s' % [r[1] for r in mr])
    t = A.rows()
    check([int(r['new']) for r in t] == [3764, 3765], 'outfits 3764..3765 after the 3,763 of pair 117')
    check(A.FIRST_NEW == 3764 and A.PAIR == 118 and A.PAIR_BEFORE == 117, 'pair 118 from outfit 3764, on pair 117')
    check(all(r['tiles'] == '3x3' and r['lean'] == '0.00' and (r['idle'], r['walk']) == ('4', '8') and
              (r['idle_ms'], r['walk_ms']) == ('300', '100') for r in t),
          'every look 3x3, at the source angle (never sheared), idle 4 of 300 ms and walk 8 of 100 ms')
    check(A.built_problems() == [], 'the committed pictures build as the table: %s' % A.built_problems())
    sys.path.insert(0, os.path.join(A.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_BANANA_MONSTERS == A.PAIR and client_pair.PAIR_MONSTER_CRAFT == A.PAIR_BEFORE,
          'client_pair.PAIR_BANANA_MONSTERS is the pair of the outfits, PAIR_MONSTER_CRAFT its input')
    art_checks()

    # ---- tiles(): the drive module's size comes back after the block
    before = A.D.TILES
    with A.tiles(4):
        check(A.D.TILES == 4, 'inside tiles(4): 4x4')
    check(A.D.TILES == before, 'after tiles(): the drive value is back')

    tmp = tempfile.mkdtemp(prefix='o948test')
    try:
        # ---- failing cases of the rules
        check(any('new id' in x for x in A.problems([dict(t[0], new='3800')] + t[1:])), 'a wrong id')
        check(any('sums' in x for x in A.problems(t, {k: v for k, v in list(A.read_sums().items())[1:]})), 'sums naming other outfits')
        check(any('rows' in x for x in A.problems(t[::-1])), 'rows out of order')
        check(any('never sheared' in x for x in A.problems([dict(t[0], lean='0.25')] + t[1:])), 'a sheared row')
        check(any('3x3' in x for x in A.problems([dict(t[0], tiles='4x4')] + t[1:])), 'a 4x4 row')
        ws = list(csv.DictReader(open(A.WORDS, newline='', encoding='utf-8')))
        pw = os.path.join(tmp, 'w.csv')
        for bad_w, text in ((dict(ws[0], monster='Nobody'), 'MONSTERS gives'), (dict(ws[0], source='fury'), 'MONSTERS gives'),
                            (dict(ws[0], prompt='a lich'), 'too short')):
            write_csv(pw, [bad_w] + ws[1:])
            check(any(text in x for x in A.words_problems(pw)), 'words rule %s' % text)
        write_csv(pw, ws[::-1])
        check(any('MONSTERS' in x for x in A.words_problems(pw)), 'words out of order')
        mdir = os.path.join(tmp, 'mon')
        os.makedirs(mdir)
        for _k, _m, _l, f, _s in A.MONSTERS:
            shutil.copy(os.path.join(A.MONSTER_DIR, f), mdir)
        check(A.monster_problems(folder=mdir) == [], 'the copied files pass')
        lp = os.path.join(mdir, 'crimson_lich.xml')
        good = open(lp, encoding='utf-8').read()
        for bad, text in ((good.replace('name="Crimson Lich"', 'name="Red Lich"'), 'names'),
                          (good.replace('<look type="3204"', '<look type="3764"'), 'stand-in'),
                          (good.replace('<level min="1030" max="1070"', '<level min="1000" max="1040"'), 'the rule is'),
                          (good.replace('<flag summonable="0"/>', '<flag summonable="0"/>\n\t\t<flag rewardboss="1"/>'), 'no boss')):
            open(lp, 'w', encoding='utf-8').write(bad)
            check(any(text in x for x in A.monster_problems(folder=mdir)), 'monster rule %s' % text)
        open(lp, 'w', encoding='utf-8').write(good)
        sw = os.path.join(tmp, 's.csv')
        open(sw, 'w', encoding='utf-8').write('plan,old,new,share\nshroudhallow_tomb,Acid Hydra,Crimson Lich,1\n')
        check(any('Stormguard spawns in no hunt' in x for x in A.monster_problems(folder=mdir, swaps=sw)), 'a monster in no swap')

        # ---- the pair: both keys from the committed pictures
        ms = A.measured(None, A.ROWS, first=3)
        tbl = [r for r, _p in ms]
        sums = A.D.pack_sums(ms)
        check([(r['new'], r['tiles'], r['idle'], r['walk']) for r in tbl] == [('3', '3x3', '4', '8'), ('4', '3x3', '4', '8')],
              'the rows: %s' % [(r['new'], r['tiles']) for r in tbl])
        odat, ospr = WT.input_pair(tmp)
        out = os.path.join(tmp, 'out')
        new = A.build(odat, ospr, out, None, A.ROWS, first=3, craft=False, log=lambda *_: None)
        check(new == [3, 4], 'new ids %s' % new)
        paths = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        d = Dat(paths[0])
        check(len(d.outfits) == 4, 'two old outfits and two new')
        for oid in (3, 4):
            g0, g1 = parse_body(d, d.outfit(oid))
            check((g0.phases, g1.phases, (g0.w, g0.h)) == (4, 8, (3, 3)), 'outfit %d: idle 4, walk 8, 3x3' % oid)
            check(g0.anim == (0, 0, 0, (300, 300) * 4) and g1.anim == (0, 0, 0, (100, 100) * 8), 'outfit %d: durations' % oid)
        quiet = dict(log=lambda *_: None)
        check(A.live(*paths, table=tbl, sums=sums, first=3, **quiet) == [], 'live passes')
        check(A.live(*paths, table=tbl, sums={**sums, '4': '0' * 64}, first=3, **quiet) != [], 'live: other sums')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=117, **quiet) == [], 'live: pending below pair 118')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=118, **quiet) != [], 'live: a pair without the outfits at 118')
        out2 = os.path.join(tmp, 'again')
        A.build(odat, ospr, out2, None, A.ROWS, first=3, craft=False, log=lambda *_: None)
        check(open(paths[0], 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read() and
              open(paths[1], 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same pair twice')
        for args, kw, text in (((odat, ospr, out, None, A.ROWS), dict(first=3, craft=False), 'exists'),
                               ((odat, ospr, os.path.join(tmp, 'o2'), None, A.ROWS), dict(first=5, craft=False), 'pair 117'),
                               ((odat, ospr, os.path.join(tmp, 'o3'), None, A.ROWS), dict(first=3), 'pair 117')):
            try:
                A.build(*args, log=lambda *_: None, **kw)
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'build did not refuse: ' + text)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check(A.main(['build', 'a', 'b']) == 2 and A.main(['nothing']) == 2, 'usage')
    print('gen_banana_monsters_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
