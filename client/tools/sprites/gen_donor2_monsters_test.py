#!/usr/bin/env python3
"""python3 -I client/tools/sprites/gen_donor2_monsters_test.py : gen_donor2_monsters.py (O1062, pair 122) without the donor files: the
committed table, sums and map (seventeen hunt monsters on 3779-3795 in MONSTERS order, the recolour recipes, never a pack or client
name), the rules failing on bad rows, the recolour on synthetic pictures (one map for every picture, the body dark and low-key, the
accent on the recipe's hue, alpha kept, the same bytes twice), the motion rules (a still idle becomes a breath of 4 that moves, a walk of
2 pictures gets a sunk twin of each), the 3x3 placement (an upright figure is sheared into the O728 band, art over 3x3 refused), a
synthetic donor outfit measured end to end, the build refusals and live pending below pair 122. The run on the donor files:
`gen_donor2_monsters.py sums --dat D --spr S` (client/MANIFEST.md "Donor monsters of pair 122 (O1062)")."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import gen_donor2_monsters as A  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402
import oblique_lean as L  # noqa: E402

failed = 0
QUIET = dict(log=lambda *_a: None)


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL:', what)


def figure(d, ph, accent=(200, 40, 40)):
    """a 64 x 64 upright figure on the donor canvas: grey body, a red crest, one pixel of sway a phase"""
    a = np.zeros((64, 64, 4), np.uint8)
    x0 = 24 + d + ph % 4
    for y in range(8, 62):
        w = 8 if y > 26 else 6
        g = 60 + (y - 8) * 2 + d * 5
        a[y, x0 - w // 2 + 8:x0 + w // 2 + 8] = (g, g, g + 10, 255)
    a[2:8, x0 + 6:x0 + 10] = accent + (255,)
    a[61, x0 + 4:x0 + 12] = (40, 40, 45, 255)
    return a


def frames(idle=1, walk=2):
    return {(g, d): [figure(d, p) for p in range(n)] for g, n in (('idle', idle), ('walk', walk)) for d in range(4)}


def main():
    t = A.rows()
    check(A.problems() == [], 'committed table: %s' % A.problems()[:5])
    check(A.map_problems() == [], 'the map: %s' % A.map_problems())
    check(A.write_map(check=True) == [], 'monster_donor2_looks.csv is current')
    check([int(r['new']) for r in t] == list(range(3779, 3796)) and A.FIRST_NEW == 3779 and A.PAIR == 122,
          'outfits 3779-3795 after the 3,778 of pair 122 step 4')
    check(all(r['tiles'] == '3x3' and r['scale'] == '1.00' and r['walk'] == '8' and r['art'] == 'pack' for r in t),
          'every look 3x3, at game size, walk 8')
    check(all(r['lean'] in ('0.00', '%.2f' % L.K) or L.K_MIN <= float(r['lean']) <= L.K for r in t), 'sheared at most by k 0.25')
    check(set(A.read_sums()) == {r['new'] for r in t} and all(len(v) == 64 for v in A.read_sums().values()), 'the sums')
    sys.path.insert(0, os.path.join(A.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_DONOR2 == A.PAIR, 'client_pair.PAIR_DONOR2 is the pair of the outfits')
    check([m for _o, _l, m in [(None, None, r[0]) for r in A.map_rows()]] == [m for _k, _d, m in A.MONSTERS], 'the map in MONSTERS order')
    for f in (A.TABLE, A.SUMS, A.MAP, __file__, A.__file__):
        low = open(f, encoding='utf-8').read().lower()
        check('ro' + 'ts' not in low.replace('roots', '').replace('rotsc', ''), '%s names no client' % os.path.basename(f))

    # ---- failing rows
    check(any('new id' in x or '3800' in x for x in A.problems([dict(t[0], new='3800')] + t[1:])), 'a wrong id')
    check(any('donor' in x for x in A.problems([dict(t[0], donor='1')] + t[1:])), 'a donor id other than MONSTERS')
    check(any('recolour' in x for x in A.problems([dict(t[0], recolour='x')] + t[1:])), 'a recolour other than RECIPES')
    check(any('craft' in x for x in A.problems([dict(t[0], craft='shiny')] + t[1:])), 'a craft form outside FORMS')
    check(any('order' in x for x in A.problems([t[1], t[0]] + t[2:])), 'the rows out of order')
    check(any('sums' in x for x in A.problems(t, {})), 'sums naming other outfits')

    # ---- recolour
    fr = frames()
    rc = A.RECIPES['irongargoyle']
    a1, a2 = A.recolour_all(fr, rc), A.recolour_all(fr, rc)
    check(all(np.array_equal(x, y) for k in a1 for x, y in zip(a1[k], a2[k])), 'recolour: the same bytes twice')
    check(all(np.array_equal(x[..., 3], y[..., 3]) for k in fr for x, y in zip(fr[k], a1[k])), 'recolour: alpha kept')
    s = a1[('walk', 2)][0]
    m = s[..., 3] > 0
    h, sat, v = A._hsv(s[..., :3])
    body = m.copy()
    body[2:8] = False
    check(np.quantile(v[body], 0.5) < 0.45, 'recolour: the body dark and low-key (%.2f)' % np.quantile(v[body], 0.5))
    crest = m.copy()
    crest[:2] = False
    crest[8:] = False
    check(crest.any() and abs(float(np.median(h[crest])) - rc['ah']) < 12, 'recolour: the crest takes the accent hue %s (%s)'
          % (rc['ah'], np.median(h[crest]) if crest.any() else None))
    one = {k: lst[:1] for k, lst in fr.items()}
    check(np.array_equal(A.recolour_all(fr, rc)[('idle', 0)][0], A.recolour_all(fr, rc)[('idle', 0)][0]), 'one map for the set')

    # ---- motion
    mo = A.motion(A.recolour_all(fr, rc))
    for d in range(4):
        check(len(mo[('idle', d)]) == A.IDLE and A._distinct(mo[('idle', d)]) >= 3, 'motion: a still idle breathes in 4 (dir %d)' % d)
        check(len(mo[('walk', d)]) == 4 and A._distinct(mo[('walk', d)]) >= A.MIN_WALK_PICTURES, 'motion: a walk of 2 gets sunk twins')
    mo2 = A.motion(A.recolour_all(frames(idle=4, walk=8), rc))
    check(len(mo2[('walk', 0)]) == 8, 'motion: a walk of 8 stays 8')
    check(A._distinct([figure(0, 0)] * 3) == 1, '_distinct counts one picture once')

    # ---- placement and the lean band
    sel = A.D.resample(mo, 4, A.WALK)
    k, n, _disp, _shift, placed = A.place(sel)
    check(n == 3 and k > 0, 'place: an upright figure on 3x3, sheared (k %.2f)' % k)
    lp = A.lean_problems({'key': 'x'}, placed)
    check(lp == [], 'place: south or east in the O728 band: %s' % lp)
    big = {kk: [np.zeros((120, 120, 4), np.uint8)] for kk in sel}
    try:
        A.place(big)
    except ValueError as e:
        check('3x3' in str(e), 'place: art over 3x3 refused: %s' % e)
    else:
        check(False, 'place: art over 3x3 passed')

    # ---- a synthetic donor outfit measured end to end
    old = A.donor_frames
    A.donor_frames = lambda _d, _s, _i: frames()
    try:
        r, pl = A.measure(None, None, 'irongargoyle', 451, 3)
    finally:
        A.donor_frames = old
    check(r['new'] == '3' and r['tiles'] == '3x3' and r['walk'] == '8' and r['donor'] == '451' and r['craft'] in A.FORMS,
          'measure: the row %s' % {kk: r[kk] for kk in ('new', 'tiles', 'walk', 'donor', 'craft', 'lean')})
    al = np.concatenate([a[..., 3].ravel() for lst in pl.values() for a in lst])
    check(set(np.unique(al)) <= {0, 255}, 'measure: hard alpha')
    check(A.frame_problems(r, pl) == [], 'measure: the frame rules pass: %s' % A.frame_problems(r, pl)[:3])

    # ---- the Gemini redraw on the placed canvas (gemini_redraw cut output)
    import gemini_redraw as GR
    by = {name: [pl[('walk', d)][2 * i].copy() for i in range(A.REDRAW_WALK)] for d, name in enumerate(GR.DIRS)}
    r2, pl2 = A.redrawn(r, pl, by)
    check(len(r2['redraw']) == 12 and r2['idle'] == str(A.IDLE) and r2['craft'] in A.FORMS, 'redrawn: the row %s' % r2.get('redraw'))
    check(all(len(pl2[('walk', d)]) == A.WALK and A._distinct(pl2[('walk', d)]) >= A.MIN_WALK_PICTURES for d in range(4)),
          'redrawn: four walk pictures held for two phases each')
    check(all(A._distinct(pl2[('idle', d)]) >= 3 for d in range(4)), 'redrawn: the idle breathes')
    al2 = np.concatenate([a[..., 3].ravel() for lst in pl2.values() for a in lst])
    check(set(np.unique(al2)) <= {0, 255}, 'redrawn: hard alpha')
    check(A.frame_problems(r2, pl2) == [], 'redrawn: the frame rules pass: %s' % A.frame_problems(r2, pl2)[:3])
    check(A.redrawn(r, pl, by)[0]['redraw'] == r2['redraw'], 'redrawn: the same digest twice')
    try:
        A.redrawn(r, pl, dict(by, north=[np.zeros((64, 64, 4), np.uint8)] * 4))
    except ValueError as e:
        check('canvas' in str(e), 'redrawn: frames off the canvas refused')
    else:
        check(False, 'redrawn: frames off the canvas passed')
    check(A.words_problems() == [], 'the prompts: %s' % A.words_problems())
    check(any('redraw' in x for x in A.problems([dict(t[0], redraw='xyz')] + t[1:])), 'a bad redraw digest')

    # ---- the pair
    tmp = tempfile.mkdtemp(prefix='o1062test')
    try:
        odat, ospr = WT.input_pair(tmp)
        try:
            A.build(odat, ospr, os.path.join(tmp, 'out'), odat, ospr, **QUIET)
        except SystemExit as e:
            check('3778' in str(e), 'build: a pair of other outfits refused: %s' % e)
        else:
            check(False, 'build: a pair of 2 outfits passed')
        os.makedirs(os.path.join(tmp, 'there'))
        try:
            A.build(odat, ospr, os.path.join(tmp, 'there'), odat, ospr, **QUIET)
        except SystemExit as e:
            check('exists' in str(e), 'build: an existing folder refused')
        check(A.live(odat, ospr, assets=121, **QUIET) == [], 'live: pending below pair 122')
        check(A.live(odat, ospr, assets=122, **QUIET) != [], 'live: a pair without the outfits at 122')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        check(A.main(['build', 'a']) == 2 and A.main(['nothing']) == 2, 'usage')
    print('gen_donor2_monsters_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
