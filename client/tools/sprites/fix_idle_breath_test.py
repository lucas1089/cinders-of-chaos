#!/usr/bin/env python3
"""Test of fix_idle_breath.py (O1027): python3 -I client/tools/sprites/fix_idle_breath_test.py

The PixelLab sheet set (one placed sheet a key) is held in `committed`; the pipeline runs on a folder set.

The committed rows (check: the idle frames are the new breath of the standing pictures, the record names every redraw row of the three
sets, the pair 121 forms kept and taken by `live_form` only under pair 122, the craft fix takes the new form); the breath on a synthetic
figure (rest, half, full, half: 0 / 1 / 2 / 1 rows taller, three distinct pictures, the feet row the same in every phase, no new colour,
hard alpha; the old default of fun_costume_motion keeps its 0 / 1 / 1 / 1); then the whole way on a synthetic set: a synthetic
PixelLab drop, an input pair holding it in the old form, `apply` once (a second run leaves it, a folder in neither form refused),
`tables` (the old forms kept), `build` rewrites the outfit in place (live passes, the old form pending under pair 122 and a problem from
it, a second build writes nothing, a pair in neither form refused). Needs numpy and Pillow (the fx venv). Nothing drawn here is art."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import fix_idle_breath as F  # noqa: E402
import fix_monster_craft as MC  # noqa: E402
import fun_costume_motion as M  # noqa: E402
import gen_apex_monsters as A  # noqa: E402
import gen_relook_monsters as R  # noqa: E402
import gen_relook_monsters_test as RT  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402
from datspr import Dat  # noqa: E402

failed = 0


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def committed():
    check(F.problems() == [], 'the committed rows: %s' % F.problems())
    sys.path.insert(0, os.path.join(F.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_IDLE_BREATH == F.PAIR == 122, 'client_pair.PAIR_IDLE_BREATH is pair 122')
    check(client_pair.PAIR_ASSETS < F.PAIR or F.live_form('apex') is None, 'the pair 121 forms are taken only under pair 122')
    rows = F.all_rows()
    check(len(rows) == 52 and [s for s, _k, _o in rows].count('drive') == 26 and [s for s, _k, _o in rows].count('pixellab') == 15,
          'the rows: 10 apex, 26 drive redraws, the ghoul, 15 PixelLab man-shaped keys (%d)' % len(rows))
    import gen_pixellab_monsters as P
    check(not {k for s, k, _o in rows if s == 'pixellab'} & set(P.SHEAR), 'the SHEAR keys (PixelLab idle of their own) untouched')
    check(len({o for _s, _k, o in rows}) == len(rows), 'one row an outfit')
    check(3564 not in {o for _s, _k, o in rows} and 3571 not in {o for _s, _k, o in rows}, 'the wolf and the crab (pack art) untouched')
    for set_ in F.ORDER:
        t = F.live_form(set_, assets=121)
        check(t is not None and F.live_form(set_, assets=122) is None, '%s: the pair 121 form under 122 only' % set_)
    check(MC.problems() == [], 'the craft fix takes the new breath of its rows: %s' % MC.problems())
    # every committed idle of the three sets: rest, half, full, half
    for set_, key, _o in rows:
        path = F.folder_of(set_, key)
        if set_ in F.SHEET_SETS:
            r = F.sheet_row(set_, key)
            _a, cells = P.read_sheet(r)
        for di, d in enumerate(F.DIRS):
            fr = cells[('idle', di)] if set_ in F.SHEET_SETS else [F._load(f) for f in F.idle_files(path, d)]
            tops = [int(np.nonzero(a[..., 3])[0].min()) for a in fr]
            feet = [int(np.nonzero(a[..., 3])[0].max()) for a in fr]
            if [tops[0] - t for t in tops] != [0, 1, 2, 1] or len(set(feet)) != 1:
                check(False, '%s %s %s: tops %s, feet %s' % (set_, key, d, tops, feet))
                break


def blob():
    a = np.zeros((48, 48, 4), np.uint8)
    for y in range(8, 44):
        w = 6 + (y - 8) // 4
        a[y, 24 - w:24 + w] = (60 + y, 40, 50, 255)
    a[8:12, 20:28] = (220, 80, 30, 255)
    return a


def rule():
    a = blob()
    br = F.breath(a)
    tops = [int(np.nonzero(x[..., 3])[0].min()) for x in br]
    check([tops[0] - t for t in tops] == [0, 1, 2, 1], 'the breath: 0 / 1 / 2 / 1 rows taller (%s)' % tops)
    check(np.array_equal(br[0], a), 'phase 0 is the standing picture')
    check(not np.array_equal(br[1], br[2]) and np.array_equal(br[1], br[3]) and not np.array_equal(br[0], br[1]),
          'A B C B: three distinct pictures, the loop closes by one row')
    check(all(np.array_equal(x[43], a[43]) for x in br), 'the feet row stays on its line in every phase')
    cols = {tuple(c) for c in a[a[..., 3] > 0][:, :3]}
    check(all({tuple(c) for c in x[x[..., 3] > 0][:, :3]} <= cols for x in br), 'no new colour')
    check(all(set(np.unique(x[..., 3])) <= {0, 255} for x in br), 'hard alpha')
    old = M.breath_cycle(a, 4)
    otops = [int(np.nonzero(x[..., 3])[0].min()) for x in old]
    check([otops[0] - t for t in otops] == [0, 1, 1, 1], 'the default breath of fun_costume_motion keeps its bytes (0 / 1 / 1 / 1)')


def pipeline():
    tmp = tempfile.mkdtemp(prefix='o1027test')
    saved = (F.ART, F.RECORD, F.ORDER, A.ROOT)
    quiet = dict(log=lambda *_: None)
    try:
        dr = os.path.join(tmp, 'drop')
        RT.drop(dr, 'alpha', 4)
        art = os.path.join(tmp, 'art')
        root = os.path.join(art, 'apex_monsters')
        R.drop_import(dr, {'alpha': 'alpha'}, root, **quiet)
        # the old breath in the folder, as the three sets had it
        for d, s in zip(F.DIRS, F.STANDING):
            for f, a in zip(F.idle_files(os.path.join(root, 'alpha'), d), M.breath_cycle(F._load(os.path.join(root, 'alpha', s)), 4)):
                F._save(f, a)
        F.ART, F.RECORD, F.ORDER, A.ROOT = art, os.path.join(art, 'idle_breath.csv'), ('apex',), root
        want = ((None, 'alpha', 'redraw'),)
        ms = A.measured(root, want, first=3)
        table, sums, old_t, old_s = F.set_paths('apex')
        with open(table, 'w', encoding='utf-8', newline='') as f:
            f.write(A.table_text([r for r, _p in ms]))
        with open(sums, 'w', encoding='utf-8', newline='') as f:
            f.write(A.sums_text(A.D.pack_sums(ms)))
        check(F.all_rows() == [('apex', 'alpha', 3)], 'the synthetic set has one row')
        odat, ospr = WT.input_pair(tmp)
        p121 = os.path.join(tmp, 'p121')
        A.build(odat, ospr, p121, root, want, first=3, dat_md5=None, **quiet)
        pin = (os.path.join(p121, 'Tibia.dat'), os.path.join(p121, 'Tibia.spr'))

        before = F.digest(os.path.join(root, 'alpha'))
        rec = F.apply(**quiet)
        check(rec[0]['before'] == before and rec[0]['after'] != before, 'apply: the record before / after')
        check(F.digest(os.path.join(root, 'alpha')) == rec[0]['after'], 'apply wrote the new breath')
        again = F.apply(**quiet)
        check([(r['key'], r['after']) for r in again] == [(r['key'], r['after']) for r in rec], 'a second apply leaves it')
        check(any('run tables' in x for x in F.problems()), 'check names the stale tables before tables')
        F.tables(**quiet)
        check(os.path.exists(old_t) and os.path.exists(old_s), 'tables keeps the old forms')
        check(F.problems() == [], 'check after tables: %s' % F.problems())
        F.tables(**quiet)
        check(F.old_sum('apex', 3) != A.W.read_sums(sums).get('3'), 'a second tables keeps the old form as it was')

        out = os.path.join(tmp, 'p122')
        check(F.build(*pin, out, **quiet) == [3], 'build rewrites outfit 3')
        pout = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        check(len(Dat(pout[0]).outfits) == len(Dat(pin[0]).outfits), 'no outfit added')
        check(F.live(*pout, assets=122, **quiet) == [], 'live on the new pair')
        check(F.live(*pin, assets=121, **quiet) == [], 'live: the old form pending under pair 122')
        check(F.live(*pin, assets=122, **quiet) != [], 'live: the old form a problem from pair 122')
        check(A.live(*pout, table=A.D.rows(table), sums=A.read_sums(sums), first=3, **quiet) == [], "the set's own live on the new pair")
        check(A.live(*pin, table=A.D.rows(old_t), sums=A.read_sums(old_s), first=3, **quiet) == [], "the set's live on the old pair, old form")
        check(F.build(*pout, os.path.join(tmp, 'again'), **quiet) == [] and not os.path.exists(os.path.join(tmp, 'again')),
              'a second build writes nothing')
        dr2, root2 = os.path.join(tmp, 'drop2'), os.path.join(tmp, 'other')
        RT.drop(dr2, 'alpha', 9)
        R.drop_import(dr2, {'alpha': 'alpha'}, root2, **quiet)
        pother = os.path.join(tmp, 'pother')
        A.build(odat, ospr, pother, root2, want, first=3, dat_md5=None, **quiet)
        for args, text in (((os.path.join(pother, 'Tibia.dat'), os.path.join(pother, 'Tibia.spr'), os.path.join(tmp, 'x1')), 'neither'),
                           ((odat, ospr, os.path.join(tmp, 'x2')), 'outfits')):
            try:
                F.build(*args, **quiet)
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'build did not refuse: ' + text)
        p = os.path.join(root, 'alpha', 'south.png')
        a = F._load(p)
        a[0, 0] = (1, 2, 3, 255)
        F._save(p, a)
        try:
            F.apply(**quiet)
        except SystemExit as e:
            check('neither' in str(e), 'apply refuses a folder in neither form: %s' % e)
        else:
            check(False, 'apply did not refuse a folder in neither form')
    finally:
        F.ART, F.RECORD, F.ORDER, A.ROOT = saved
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    committed()
    rule()
    pipeline()
    check(F.main(['build', 'a']) == 2 and F.main(['nothing']) == 2, 'usage')
    print('fix_idle_breath_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
