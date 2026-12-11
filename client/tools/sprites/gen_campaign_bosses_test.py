#!/usr/bin/env python3
"""Test of gen_campaign_bosses.py (O966): python3 -I client/tools/sprites/gen_campaign_bosses_test.py

The committed table, sums, words, pictures, boss files and map against the rules (each rule with a failing case: a wrong id, sums naming
other outfits, rows out of order, a 3x3 row, words off the keys or too short or without a PixelLab id, a boss file with another name, the
new look in the file, a look other than the config's, no boss flag, a missing file, a picture out of the O728 band); the committed
pictures build as the table and the sums say; the size swap of tiles() is undone after the block; the art (alpha 0 or 255 only, the
standing picture is idle frame 0, every idle moves, south or east in the lean band, IMPORT names every key); `build` / `live` on a small
synthetic input pair (first id 3) with two of the committed bosses: two 4x4 outfits, idle 4 of 300 ms and walk 8 of 100 ms, the same
bytes twice, `live` pending below pair 120 and a problem from it, an input pair of another outfit count, another dat md5 and an
existing output folder refused. Needs numpy and Pillow (the fx venv of CI)."""
import csv
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_campaign_bosses as A  # noqa: E402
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
    check(sorted(A.IMPORT) == sorted(A.KEYS), 'IMPORT names every key')
    for k in A.KEYS:
        base = os.path.join(A.ROOT, k)
        for d in ('north', 'east', 'south', 'west'):
            check(open(os.path.join(base, d + '.png'), 'rb').read() == open(os.path.join(base, 'idle', d, 'frame_000.png'), 'rb').read(),
                  '%s %s: the standing picture is idle frame 0' % (k, d))
            idle = [open(os.path.join(base, 'idle', d, 'frame_%03d.png' % i), 'rb').read() for i in range(4)]
            check(len(set(idle)) > 1, '%s %s: the idle moves (O533)' % (k, d))
        for grp, n in (('idle', 4), ('walk', 8)):
            for d in ('north', 'east', 'south', 'west'):
                for i in range(n):
                    a = np.array(Image.open(os.path.join(base, grp, d, 'frame_%03d.png' % i)).convert('RGBA'))
                    check(a.shape == (160, 160, 4), '%s %s %s %d: the 160 px canvas of size 112' % (k, grp, d, i))
                    check(set(np.unique(a[..., 3]).tolist()) <= {0, 255}, '%s %s %s %d: hard alpha' % (k, grp, d, i))
    check(A.lean_problems() == [], 'every boss in the O728 band: %s' % A.lean_problems())


def main():
    # ---- the committed files
    check(A.problems() == [], 'committed table: %s' % A.problems())
    check(A.words_problems() == [], 'words: %s' % A.words_problems())
    check(A.monster_problems() == [], 'boss files: %s' % A.monster_problems())
    check(A.write_map(check=True) == [], 'monster_campaign_looks.csv is current')
    mr = A.map_rows()
    check([r[2] for r in mr] == list(range(3766, 3773)), 'the map: outfits 3766-3772 in act order')
    check([r[0] for r in mr] == [m for _k, m, _f, _a in A.MONSTERS], 'the map: the bosses in act order')
    check([r[1] for r in mr] == [18, 1497, 1534, 1538, 1537, 1536, 2126], 'the stand-in looks are the committed ones: %s'
          % [r[1] for r in mr])
    t = A.rows()
    check([int(r['new']) for r in t] == list(range(3766, 3773)), 'outfits 3766..3772 after the 3,765 of pair 119')
    check(A.FIRST_NEW == 3766 and A.PAIR == 120 and A.PAIR_BEFORE == 119, 'pair 120 from outfit 3766, on pair 119')
    check(all(r['tiles'] == '4x4' and r['lean'] == '0.00' and (r['idle'], r['walk']) == ('4', '8') and
              (r['idle_ms'], r['walk_ms']) == ('300', '100') for r in t),
          'every look 4x4, never sheared at build, idle 4 of 300 ms and walk 8 of 100 ms')
    check(A.built_problems() == [], 'the committed pictures build as the table: %s' % A.built_problems())
    sys.path.insert(0, os.path.join(A.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_CAMPAIGN_BOSSES == A.PAIR, 'client_pair.PAIR_CAMPAIGN_BOSSES is the pair of the outfits')
    check(A.PAIR119_DAT_MD5 == '2e68acf95b7b3810d7226dfad335b11e', 'the input pair is pair 119 slim')
    art_checks()

    # ---- tiles(): the drive module's size comes back after the block
    before = A.D.TILES
    with A.tiles(4):
        check(A.D.TILES == 4, 'inside tiles(4): 4x4')
    check(A.D.TILES == before, 'after tiles(): the drive value is back')

    tmp = tempfile.mkdtemp(prefix='o966test')
    try:
        # ---- failing cases of the rules
        check(any('new id' in x for x in A.problems([dict(t[0], new='3800')] + t[1:])), 'a wrong id')
        check(any('sums' in x for x in A.problems(t, {k: v for k, v in list(A.read_sums().items())[1:]})), 'sums naming other outfits')
        check(any('rows' in x for x in A.problems(t[::-1])), 'rows out of order')
        check(A.problems([dict(t[0], tiles='3x3')] + t[1:]) != [], 'a 3x3 row')
        ws = list(csv.DictReader(open(A.WORDS, newline='', encoding='utf-8')))
        pw = os.path.join(tmp, 'w.csv')
        for bad_w, text in ((dict(ws[0], monster='Nobody'), 'MONSTERS gives'), (dict(ws[0], description='a ghoul'), 'too short'),
                            (dict(ws[0], pixellab_id='abc'), 'not a PixelLab')):
            write_csv(pw, [bad_w] + ws[1:])
            check(any(text in x for x in A.words_problems(pw)), 'words rule %s' % text)
        write_csv(pw, ws[::-1])
        check(any('MONSTERS' in x for x in A.words_problems(pw)), 'words out of order')
        check(A.words_problems(os.path.join(tmp, 'none.csv')) != [], 'no words file')
        mdir = os.path.join(tmp, 'mon')
        os.makedirs(mdir)
        for _k, _m, f, _a in A.MONSTERS:
            shutil.copy(os.path.join(A.BOSS_DIR, f), mdir)
        check(A.monster_problems(folder=mdir) == [], 'the copied files pass')
        gp = os.path.join(mdir, 'grael.xml')
        good = open(gp, encoding='utf-8').read()
        for bad, text in ((good.replace('name="Grael"', 'name="Graelo"', 1), 'names'),
                          (good.replace('<look type="1497"', '<look type="3767"'), 'stand-in'),
                          (good.replace('<look type="1497"', '<look type="1498"'), 'config'),
                          (good.replace('isboss="1"', 'isboss="0"'), 'boss flag')):
            check(bad != good, 'the case changes the file: %s' % text)
            open(gp, 'w', encoding='utf-8').write(bad)
            check(any(text in x for x in A.monster_problems(folder=mdir)), 'boss rule %s' % text)
        os.remove(gp)
        check(any('no boss file' in x for x in A.monster_problems(folder=mdir)), 'a missing boss file')
        open(gp, 'w', encoding='utf-8').write(good)
        rdir = os.path.join(tmp, 'root')
        shutil.copytree(os.path.join(A.ROOT, 'thraxas'), os.path.join(rdir, 'thraxas'))
        from PIL import Image
        for d in ('south', 'east'):
            im = Image.open(os.path.join(rdir, 'thraxas', d + '.png'))
            im.transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(rdir, 'thraxas', d + '.png'))
        check(any('O728' in x for x in A.lean_problems(('thraxas',), root=rdir)), 'a mirrored picture leans out of the band')

        # ---- the pair: two bosses from the committed pictures
        want = (A.ROWS[0], A.ROWS[5])
        ms = A.measured(None, want, first=3)
        tbl = [r for r, _p in ms]
        sums = A.D.pack_sums(ms)
        check([(r['new'], r['tiles'], r['idle'], r['walk']) for r in tbl] == [('3', '4x4', '4', '8'), ('4', '4x4', '4', '8')],
              'the rows: %s' % [(r['new'], r['tiles']) for r in tbl])
        odat, ospr = WT.input_pair(tmp)
        out = os.path.join(tmp, 'out')
        quiet = dict(log=lambda *_: None)
        new = A.build(odat, ospr, out, None, want, first=3, dat_md5=None, **quiet)
        check(new == [3, 4], 'new ids %s' % new)
        paths = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        d = Dat(paths[0])
        check(len(d.outfits) == 4, 'two old outfits and two new')
        for oid in (3, 4):
            g0, g1 = parse_body(d, d.outfit(oid))
            check((g0.phases, g1.phases, (g0.w, g0.h)) == (4, 8, (4, 4)), 'outfit %d: idle 4, walk 8, 4x4' % oid)
            check(g0.anim == (0, 0, 0, (300, 300) * 4) and g1.anim == (0, 0, 0, (100, 100) * 8), 'outfit %d: durations' % oid)
        check(A.live(*paths, table=tbl, sums=sums, first=3, **quiet) == [], 'live passes')
        check(A.live(*paths, table=tbl, sums={**sums, '4': '0' * 64}, first=3, **quiet) != [], 'live: other sums')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=119, **quiet) == [], 'live: pending below pair 120')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=120, **quiet) != [], 'live: a pair without the outfits at 120')
        out2 = os.path.join(tmp, 'again')
        A.build(odat, ospr, out2, None, want, first=3, dat_md5=None, **quiet)
        check(open(paths[0], 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read() and
              open(paths[1], 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same pair twice')
        for args, kw, text in (((odat, ospr, out, None, want), dict(first=3, dat_md5=None), 'exists'),
                               ((odat, ospr, os.path.join(tmp, 'o2'), None, want), dict(first=5, dat_md5=None), 'outfits'),
                               ((odat, ospr, os.path.join(tmp, 'o3'), None, want), dict(first=3, dat_md5='0' * 32), 'md5')):
            try:
                A.build(*args, **quiet, **kw)
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'build did not refuse: ' + text)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check(A.main(['build', 'a', 'b']) == 2 and A.main(['nothing']) == 2, 'usage')
    print('gen_campaign_bosses_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
