#!/usr/bin/env python3
"""Test of fix_monster_craft.py (O947): python3 -I client/tools/sprites/fix_monster_craft_test.py

The committed rows (check: the pictures in the fixed form, the sets' tables and sums built from them, the pair 116 forms kept and
taken by `live_form` while client_pair.PAIR_ASSETS is under 117); each operation on synthetic pictures (remap: body darker, accent
kept, no new colour per old one, alpha kept; shear: the lean goes down; cracks: a lava patch becomes a thin line on the body; tips:
a flame wholly over the head goes; specks: a loose island goes, the body stays); then the whole way on a synthetic set: pictures of a
synthetic PixelLab drop (gen_relook_monsters_test.drop), a synthetic input pair holding them in the old form, `apply` once (a second
run leaves them, a folder in neither form refused), `tables` (the old forms kept), `build` rewrites the outfit in place (live passes,
the old form pending under the pair and a problem from it, a second build writes nothing, a pair in neither form refused). Needs numpy
and Pillow (the fx venv of CI). Nothing drawn here is art of anyone."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import fix_monster_craft as F  # noqa: E402
import gen_apex_monsters as A  # noqa: E402
import gen_relook_monsters as R  # noqa: E402
import gen_relook_monsters_test as RT  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402
import oblique_lean as L  # noqa: E402
from datspr import Dat  # noqa: E402

failed = 0


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def colours(a):
    o = a[..., 3] > 0
    return {tuple(c) for c in a[..., :3][o]}


def committed():
    check(F.problems() == [], 'the committed rows: %s' % F.problems())
    sys.path.insert(0, os.path.join(F.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_MONSTER_CRAFT == F.PAIR == 117, 'client_pair.PAIR_MONSTER_CRAFT is pair 117')
    check(client_pair.PAIR_ASSETS < F.PAIR or F.live_form('apex') is None, 'the pair 116 forms are taken only under pair 117')
    check([(r['set'], r['key']) for r in F.record_rows()] == [(s, k) for s, k, _o, _m, _p in F.FIXES], 'the record names FIXES')
    check(len({o for _s, _k, o, _m, _p in F.FIXES}) == len(F.FIXES), 'one row an outfit')
    for set_ in {s for s, _k, _o, _m, _p in F.FIXES}:
        t = F.live_form(set_, assets=116)
        check(t is not None and F.live_form(set_, assets=117) is None, '%s: the pair 116 form under 117 only' % set_)
        old = {r['key']: r for r in t[0]}
        for s, k, o, _m, _p in F.FIXES:
            if s == set_:
                check(t[1].get(str(o)) != F.W_sums(set_).get(str(o)), '%s: the pair 116 sum of %d differs' % (k, o))
                check(old[k]['new'] == str(o), '%s: the pair 116 row at %d' % (k, o))


def ops():
    # remap: a white body with an ice accent
    a = np.zeros((40, 40, 4), np.uint8)
    a[5:35, 10:30] = (230, 232, 236, 255)
    a[5:35, 10] = (20, 20, 24, 255)
    a[20:24, 12:16] = (180, 180, 186, 255)
    a[6:9, 20:26] = (90, 170, 250, 255)
    b, = F.remap([a], F.SLATE, (165, 250))
    check(np.array_equal(a[..., 3], b[..., 3]), 'remap keeps the alpha')
    check(F.luma(b)[10, 20] < 100 and F.luma(a)[10, 20] > 200, 'remap: the white body goes dark (%.0f)' % F.luma(b)[10, 20])
    check(F.luma(b)[10, 20] > F.luma(b)[21, 13] > F.luma(b)[10, 10], 'remap keeps the order of the shades')
    check(F.hsv(b)[1][7, 22] > 0.5 and F.luma(b)[7, 22] >= F.luma(a)[7, 22], 'remap keeps the accent, a step lighter')
    check(len(colours(b)) <= len(colours(a)), 'remap adds no colour')
    # shear: a figure leaning 20 px stands up
    fig = np.zeros((80, 80, 4), np.uint8)
    for y in range(10, 74):
        x = 20 + (y - 10) // 3
        fig[y, x:x + 14] = (50, 50, 60, 255)
    before = L.lean(fig)
    after = L.lean(F.shear_direction([fig], -0.2)[0])
    check(before - after > 7 and after > 0, 'shear -0.2 stands it up: %.1f -> %.1f' % (before, after))
    check(int((F.shear_direction([fig], -0.2)[0][..., 3] > 0).sum()) == int((fig[..., 3] > 0).sum()), 'shear loses no pixel')
    # cracks: a lava patch on a dark body
    body = np.zeros((60, 60, 4), np.uint8)
    body[5:55, 5:55] = (40, 40, 46, 255)
    body[10:50, 10:50] = (36, 36, 42, 255)
    body[20:40, 22:34] = (250, 110, 30, 255)
    c = F.cracks(body)
    lava = F.accent_mask(c, F.LAVA)
    check(0 < lava.sum() < 0.4 * 240, 'cracks: the 240 px patch keeps a thin line (%d px)' % lava.sum())
    check(not F.accent_mask(c, F.LAVA)[20:40, 22].any() and np.array_equal(c[..., 3], body[..., 3]), 'cracks: its edge is body, no hole')
    small = body.copy()
    small[20:40, 22:34] = (36, 36, 42, 255)
    small[30:32, 30:34] = (250, 110, 30, 255)
    check(np.array_equal(F.cracks(small), small), 'cracks: a thin crack stays as drawn')
    # tips: a flame wholly over the head
    t = body.copy()
    t[0:5] = 0
    t[5:7, 40:44] = (250, 110, 30, 255)
    t[45:47, 20:24] = (250, 110, 30, 255)
    u = F.tips(t)
    check(not u[5:7, 40:44, 3].any() and u[45:47, 20:24, 3].all(), 'tips: the flame over the head goes, a lower one stays')
    # specks and thinning
    s = body.copy()
    s[0:2, 0:2] = (200, 200, 200, 255)
    d = F.despeck(s)
    check(not d[0:2, 0:2, 3].any() and np.array_equal(d[5:55, 5:55], s[5:55, 5:55]), 'despeck: the island goes, the body stays')
    m = np.zeros((20, 20), bool)
    m[5:15, 4:16] = True
    th = F.thin(m)
    check(0 < th.sum() < 25 and (th & m).sum() == th.sum(), 'thin: a block thins to a line inside it (%d px)' % th.sum())


def pipeline():
    tmp = tempfile.mkdtemp(prefix='o947test')
    saved = (F.ART, F.RECORD, F.FIXES, A.ROOT)
    try:
        dr = os.path.join(tmp, 'drop')
        RT.drop(dr, 'alpha', 4)
        art = os.path.join(tmp, 'art')
        root = os.path.join(art, 'apex_monsters')
        R.drop_import(dr, {'alpha': 'alpha'}, root, log=lambda *_: None)
        F.ART, F.RECORD, A.ROOT = art, os.path.join(art, 'monster_craft.csv'), root
        F.FIXES = (('apex', 'alpha', 3, 'Alpha', {'remap': ('SLATE', (165, 250)), 'specks': F.SPECK_SHARE}),)
        want = ((None, 'alpha', 'redraw'),)
        ms = A.measured(root, want, first=3)
        table, sums, old_t, old_s = F.set_paths('apex')
        with open(table, 'w', encoding='utf-8', newline='') as f:
            f.write(A.table_text([r for r, _p in ms]))
        with open(sums, 'w', encoding='utf-8', newline='') as f:
            f.write(A.sums_text(A.D.pack_sums(ms)))
        odat, ospr = WT.input_pair(tmp)
        p116 = os.path.join(tmp, 'p116')
        A.build(odat, ospr, p116, root, want, first=3, dat_md5=None, log=lambda *_: None)
        pin = (os.path.join(p116, 'Tibia.dat'), os.path.join(p116, 'Tibia.spr'))
        quiet = dict(log=lambda *_: None)

        before = F.digest(os.path.join(root, 'alpha'))
        rec = F.apply(**quiet)
        check(rec[0]['before'] == before and rec[0]['after'] != before, 'apply: the record before / after')
        check(F.digest(os.path.join(root, 'alpha')) == rec[0]['after'], 'apply wrote the fixed pictures')
        again = F.apply(**quiet)
        check([(r['key'], r['after']) for r in again] == [(r['key'], r['after']) for r in rec], 'a second apply leaves them: %s' % again)
        check(any('run tables' in x for x in F.problems()), 'check names the stale table before tables')
        F.tables(**quiet)
        check(os.path.exists(old_t) and os.path.exists(old_s), 'tables keeps the old forms')
        check(F.problems() == [], 'check after tables: %s' % F.problems())
        F.tables(**quiet)
        check(F.W_sums('apex', old=True) != F.W_sums('apex'), 'a second tables keeps the old form as it was')

        out = os.path.join(tmp, 'p117')
        check(F.build(*pin, out, dat_md5=None, **quiet) == [3], 'build rewrites outfit 3')
        pout = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        check(len(Dat(pout[0]).outfits) == len(Dat(pin[0]).outfits), 'no outfit added')
        check(F.live(*pout, assets=117, **quiet) == [], 'live on the new pair')
        check(F.live(*pin, assets=116, **quiet) == [], 'live: the old form pending under pair 117')
        check(F.live(*pin, assets=117, **quiet) != [], 'live: the old form a problem from pair 117')
        check(A.live(*pout, table=A.D.rows(table), sums=A.read_sums(sums), first=3, **quiet) == [], "the set's own live on the new pair")
        check(F.build(*pout, os.path.join(tmp, 'again'), dat_md5=None, **quiet) == []
              and not os.path.exists(os.path.join(tmp, 'again')), 'a second build writes nothing')
        dr2, root2 = os.path.join(tmp, 'drop2'), os.path.join(tmp, 'other')
        RT.drop(dr2, 'alpha', 9)
        R.drop_import(dr2, {'alpha': 'alpha'}, root2, log=lambda *_: None)
        pother = os.path.join(tmp, 'pother')
        A.build(odat, ospr, pother, root2, want, first=3, dat_md5=None, log=lambda *_: None)
        for args, kw, text in (((os.path.join(pother, 'Tibia.dat'), os.path.join(pother, 'Tibia.spr'), os.path.join(tmp, 'x1')),
                                dict(dat_md5=None), 'neither'),
                               ((odat, ospr, os.path.join(tmp, 'x3')), dict(dat_md5=None), 'outfits'),
                               ((*pin, os.path.join(tmp, 'x2')), dict(), 'md5')):
            try:
                F.build(*args, **kw, **quiet)
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'build did not refuse: ' + text)
        # a folder in neither form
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
        F.ART, F.RECORD, F.FIXES, A.ROOT = saved
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    committed()
    ops()
    pipeline()
    check(F.main(['build', 'a']) == 2 and F.main(['nothing']) == 2, 'usage')
    print('fix_monster_craft_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
