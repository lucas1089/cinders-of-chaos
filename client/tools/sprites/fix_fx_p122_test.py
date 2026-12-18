#!/usr/bin/env python3
"""Test of fix_fx_p122.py (O1034): python3 -I client/tools/sprites/fix_fx_p122_test.py

Every op on a synthetic pair (counts, what it does to the pixels and the phases), the build with --write (table counts and
sums), the build of a pair that verifies, a second build that writes nothing, refusals (another count, a wrong phase count,
a shift that cuts art, a thing that does not change, a thing in neither form, out-dir is the input dir), live (fixed,
pending below pair 122, failing from 122, neither form), forms / fixed_ids, and the committed table and sums. Needs numpy.
Nothing drawn here is art."""
import contextlib
import csv
import io
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import anim_fixes as AF  # noqa: E402
import check_pair_test as t  # noqa: E402
import fix_fx_p122 as F  # noqa: E402
import fix_pack_fx as FP  # noqa: E402

BODY = (200, 90, 220, 255)
PINK = (230, 60, 180, 255)
DARK = (20, 20, 20, 255)


def quiet(fn, *a, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            r = fn(*a, log=print, **kw)
        except SystemExit as e:
            return ('exit', str(e)), buf.getvalue()
    return r, buf.getvalue()


def box(x0, y0, x1, y1, col=BODY, cond=lambda x, y: True):
    return {y * 32 + x: col for y in range(y0, y1) for x in range(x0, x1) if cond(x, y)}


def parts():
    """effects 1-11, missile 1, items 100-104 (each one defect), effect 12 untouched"""
    pix = [
        box(4, 4, 28, 28, cond=lambda x, y: (x % 2, y % 2) != (1, 1)),          # 1 Bayer holes: unstipple
        {**box(10, 10, 22, 22), **{2 * 32 + x: BODY for x in range(4, 28, 2)}},  # 2 a dotted line: bridge
        box(4, 4, 28, 28, cond=lambda x, y: (x + y) % 2 == 0),                   # 3 a checker: demesh
        {**box(10, 10, 22, 22), 2 * 32 + 2: DARK, 30 * 32 + 30: (255, 255, 255, 255)},   # 4 a dark stray and a spark: strays
        {**box(10, 10, 22, 22), **box(8, 8, 24, 10, (200, 90, 220, 100)), **box(8, 22, 24, 24, (200, 90, 220, 30))},  # 5 soft
        box(8, 8, 24, 24, PINK),                                                 # 6 pink: hue
        box(14, 10, 26, 22),                                                     # 7 off the middle: shift
        box(12, 10, 32, 22),                                                     # 8 cut on the east edge: feather
        box(6, 6, 26, 26),                                                       # 9 ends at full size: fade
        box(10, 10, 22, 22),                                                     # 10 a long hold: keep
        box(12, 12, 20, 20),                                                     # 11 missile art
        box(10, 10, 22, 22, (90, 90, 90, 255)),                                  # 12 item phase A
        box(10, 10, 22, 22, (150, 150, 150, 255)),                               # 13 item phase B
        box(10, 10, 22, 22, (220, 220, 220, 255)),                               # 14 item phase C
        box(6, 6, 26, 26, (200, 200, 60, 255)),                                  # 15 untouched
    ]
    recs = [t.record(p) for p in pix]
    ms2 = [83, 83] * 2
    effects = [t.entry(b'', [t.group([1, 1], phases=2, anim=(0, 0, 0, ms2))]),
               t.entry(b'', [t.group([2], phases=1)]),
               t.entry(b'', [t.group([3, 3], phases=2, anim=(0, 0, 0, ms2))]),
               t.entry(b'', [t.group([4])]),
               t.entry(b'', [t.group([5])]),
               t.entry(b'', [t.group([6])]),
               t.entry(b'', [t.group([7])]),
               t.entry(b'', [t.group([8])]),
               t.entry(b'', [t.group([9, 9], phases=2, anim=(0, 0, 0, ms2))]),
               t.entry(b'', [t.group([10] * 4, phases=4, anim=(0, 0, 0, [83, 83] * 4))]),
               t.entry(b'', [t.group([15])]),
               t.entry(b'', [t.group([15])])]
    missiles = [t.entry(b'', [t.group([11] * 18, px=3, py=3, phases=2, anim=(0, 0, 0, [50, 50] * 2))])]
    items = [t.entry(b'', [t.group([12, 13, 14], phases=3, anim=(1, 0, 0, [120, 120] * 3))]),       # 100 jumps: pingpong
             t.entry(b'', [t.group([12, 13], phases=2, anim=(1, 0, 0, [120, 120] * 2))]),            # 101 blips a picture: still
             t.entry(b'', [t.group([14] * 4, phases=4, anim=(1, 0, 0, [120, 120] * 4))]),            # 102 shimmer
             t.entry(b'', [t.group([12, 13], phases=2, anim=(1, 0, 0, [50, 50, 2000, 2000]))]),      # 103 floor
             t.entry(b'', [t.group([13, 13], phases=2, anim=(1, 0, 0, [60, 60] * 2))])]             # 104 retime
    return recs, items, [t.entry(b'', [t.group([15], gtype=0)], outfit=True)], effects, missiles


ROWS = [('effect', 1, 'unstipple', 'stage=1'), ('effect', 2, 'bridge', ''), ('effect', 3, 'demesh', ''),
        ('effect', 4, 'strays', ''), ('effect', 5, 'quantise', 'lo=64;hi=200'),
        ('effect', 6, 'hue', 'from=300-340;to=215;sat=0.2'), ('effect', 7, 'shift', 'dx=-4;dy=0'),
        ('effect', 8, 'feather', 'width=2;sides=e'), ('effect', 9, 'fade', 'of=2;steps=2'), ('effect', 10, 'keep', 'of=4;keep=0-1'),
        ('missile', 1, 'retime', 'ms=83;from=50'), ('item', 100, 'pingpong', 'of=3'), ('item', 101, 'still', 'of=2'),
        ('item', 102, 'shimmer', 'amp=0.4;top=0.34'), ('item', 103, 'retime', 'floor=83;from=1025'),
        ('item', 104, 'retime', 'ms=125;from=60')]


def write_rows(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(F.COLS)
        for r in rows:
            w.writerow(list(r) + ['test'])


def frame(dat, spr, kind, i, phase=0, x=0, y=0):
    _d, s, things = FP.load(dat, spr)
    st = AF.Store(s)
    ts = AF.TS(FP.thing_of(things, kind, i))
    g = ts.groups[0]
    return AF.frame(st, g, x=x, y=y, phase=phase), g


def test_ops(c):
    dat, spr = c.pair(*parts())
    tab = os.path.join(c.dir, 'fx.csv')
    sums = os.path.join(c.dir, 'fx.sums')
    write_rows(tab, ROWS)
    got, text = quiet(F.build, dat, spr, None, dry_run=True, write=True, table=tab, sums_path=sums)
    got = got[0]
    t.expect(isinstance(got, dict) and len(got) == len(ROWS), 'build --write: one sum a thing: %s' % text[-400:])
    rows = F.read_table(tab)
    t.expect(all('n' in AF.args_of(r['args']) and int(AF.args_of(r['args'])['n']) > 0 for r in rows), 'every row has its count')
    t.expect('O1034' in open(sums).read().splitlines()[0], 'the sums name O1034')
    t.expect(quiet(F.check, table=tab, sums_path=sums)[0] == 0, 'check: table and sums agree')
    out = os.path.join(c.dir, 'out')
    got2, text = quiet(F.build, dat, spr, out, table=tab, sums_path=sums)
    t.expect(got2[0] == got and 'verified' in text, 'build verifies: %s' % text[-400:])
    od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
    t.expect(open(dat, 'rb').read() != open(od, 'rb').read() and os.path.getsize(spr) < os.path.getsize(os_),
             'a new pair, new sprite records after the old ones')
    # each op
    f1, _ = frame(od, os_, 'effect', 1)
    t.expect((f1[5:27, 5:27, 3] == 255).all(), 'unstipple: the Bayer holes are filled')
    f2, _ = frame(od, os_, 'effect', 2)
    t.expect((f2[2, 4:27, 3] > 0).all(), 'bridge: the dotted line is a line')
    f3, _ = frame(od, os_, 'effect', 3)
    b3, _ = frame(dat, spr, 'effect', 3)
    t.expect((f3[..., 3] > 0).sum() < (b3[..., 3] > 0).sum(), 'demesh: the checker dots go')
    f4, _ = frame(od, os_, 'effect', 4)
    t.expect(f4[2, 2, 3] == 0 and f4[30, 30, 3] == 255, 'strays: the dark stray goes, the bright spark stays')
    f5, _ = frame(od, os_, 'effect', 5)
    t.expect(set(np.unique(f5[..., 3]).tolist()) <= {0, 144, 255} and f5[8, 12, 3] == 144 and f5[22, 12, 3] == 0,
             'quantise: 100 -> 144, 30 -> 0')
    f6, _ = frame(od, os_, 'effect', 6)
    h, s, v = F.hsv(f6[12:13, 12:13])
    t.expect(abs(float(h[0, 0]) - 215) < 25 and f6[12, 12, 2] > f6[12, 12, 0], 'hue: pink turns blue (%s)' % f6[12, 12])
    f7, _ = frame(od, os_, 'effect', 7)
    t.expect(f7[10, 10, 3] == 255 and f7[10, 22, 3] == 0, 'shift: the art moves 4 px west')
    f8, _ = frame(od, os_, 'effect', 8)
    t.expect(f8[15, 31, 3] == 0 and f8[15, 30, 3] == 144 and f8[15, 29, 3] == 255, 'feather: the cut edge fades')
    _f, g9 = frame(od, os_, 'effect', 9)
    a9, b9 = frame(od, os_, 'effect', 9, 2)[0], frame(od, os_, 'effect', 9, 3)[0]
    t.expect(g9['phases'] == 4 and (a9[..., 3] > 0).sum() == 400 and set(np.unique(a9[..., 3]).tolist()) == {0, 144}
             and 0 < (b9[..., 3] > 0).sum() < 400, 'fade: two phases, the glow level, then a smaller core')
    t.expect(AF.durations(g9)[-1] == (83, 83), 'fade: the new phases take the last phase time')
    t.expect(frame(od, os_, 'effect', 10)[1]['phases'] == 2, 'keep: two phases kept')
    _f, gm = frame(od, os_, 'missile', 1)
    t.expect(all(x == (83, 83) for x in AF.durations(gm)), 'retime: the missile at 83 ms')
    _f, g100 = frame(od, os_, 'item', 100)
    t.expect(g100['phases'] == 4 and np.array_equal(frame(od, os_, 'item', 100, 3)[0], frame(od, os_, 'item', 100, 1)[0]),
             'pingpong: A B C B')
    _f, g101 = frame(od, os_, 'item', 101)
    t.expect(g101['phases'] == 2 and g101['anim'] and np.array_equal(frame(od, os_, 'item', 101, 1)[0], frame(od, os_, 'item', 101, 0)[0]),
             'still: every phase shows phase 0, the phase count and the animator kept (the item wire)')
    s0, s2 = frame(od, os_, 'item', 102, 0)[0], frame(od, os_, 'item', 102, 2)[0]
    t.expect(int(s2[12, 12, 0]) > int(s0[12, 12, 0]) or s0[12, 12, 0] == 255, 'shimmer: the top shade is brighter mid loop')
    _f, g103 = frame(od, os_, 'item', 103)
    t.expect(AF.durations(g103) == [(83, 83), (2000, 2000)], 'retime floor: the short phase raised, the hold kept')
    _f, g104 = frame(od, os_, 'item', 104)
    t.expect(all(x == (125, 125) for x in AF.durations(g104)), 'retime: the item loop at 125 ms')
    e12 = FP.load(dat, spr)
    e12n = FP.load(od, os_)
    t.expect(e12[0][e12[2]['effect'][11].raw[0]:e12[2]['effect'][11].raw[1]]
             == e12n[0][e12n[2]['effect'][11].raw[0]:e12n[2]['effect'][11].raw[1]], 'effect 12 is byte for byte the same')
    # live and forms
    t.expect(quiet(F.live, od, os_, assets=122, sums_path=sums)[0] == 0, 'live: the built pair is fixed')
    r, text = quiet(F.live, dat, spr, assets=121, sums_path=sums)
    t.expect(r == 0 and 'pending' in text, 'live: the input pair is pending under 122')
    t.expect(quiet(F.live, dat, spr, assets=122, sums_path=sums)[0] == 1, 'live: the input pair fails from 122')
    f = F.forms(od, os_, sums)
    t.expect(set(f.values()) == {'after'} and set(F.forms(dat, spr, sums).values()) == {'before'}, 'forms: after and before')
    # a second build writes nothing
    _r, text = quiet(F.build, od, os_, os.path.join(c.dir, 'out2'), table=tab, sums_path=sums)
    t.expect('nothing to do' in text and not os.path.exists(os.path.join(c.dir, 'out2')), 'a second run writes nothing')
    # refusals
    r, _ = quiet(F.build, dat, spr, os.path.dirname(dat), table=tab, sums_path=sums)
    t.expect(r[0] == 'exit', 'refused: out-dir is the input dir')
    other = c.pair(*parts()[:3], parts()[3][:3] + [parts()[3][11]] * 9, parts()[4])
    r, text = quiet(F.build, other[0], other[1], None, dry_run=True, table=tab, sums_path=sums)
    t.expect(r[0] == 'exit' and 'not in their pair 121 form' in r[1], 'refused: things in neither form: %s' % (r,))
    t.expect(quiet(F.live, other[0], other[1], assets=121, sums_path=sums)[0] == 1, 'live: neither form fails')
    bad = os.path.join(c.dir, 'bad.csv')
    for name, row, want in (('another count', ('effect', 3, 'demesh', 'n=1'), 'the row says'),
                            ('a wrong phase count', ('effect', 9, 'fade', 'of=5;steps=2'), 'the row wants'),
                            ('a shift that cuts art', ('effect', 7, 'shift', 'dx=8'), 'cut art'),
                            ('a thing that does not change', ('effect', 12, 'demesh', ''), 'do not change'),
                            ('a wrong median', ('missile', 1, 'retime', 'ms=83;from=70'), 'the row wants'),
                            ('an item down to one phase', ('item', 100, 'keep', 'of=3;keep=0'), 'lose its animation')):
        write_rows(bad, [row])
        counted = 'n=' in row[3]
        r, _ = quiet(F.build, dat, spr, None, dry_run=True, write=not counted, table=bad,
                     sums_path=sums if counted else os.path.join(c.dir, 'bad.sums'))
        t.expect(r[0] == 'exit' and want in r[1], 'refused: %s (%s)' % (name, r))
    # the same pair and table give the same bytes
    out3 = os.path.join(c.dir, 'out3')
    quiet(F.build, dat, spr, out3, table=tab, sums_path=sums)
    t.expect(open(od, 'rb').read() == open(os.path.join(out3, 'Tibia.dat'), 'rb').read()
             and open(os_, 'rb').read() == open(os.path.join(out3, 'Tibia.spr'), 'rb').read(), 'deterministic')
    # measure: the numbers move the way the fixes say
    (b, a), _ = quiet(F.measure, dat, spr, table=tab)
    t.expect(a[('effect', 5)]['semi'] == 0 < b[('effect', 5)]['semi'], 'measure: the soft alpha share drops to 0')
    t.expect(a[('effect', 9)]['fade'] < b[('effect', 9)]['fade'] == 1.0, 'measure: the fade drops')
    t.expect(a[('missile', 1)]['ms'] == 83.0, 'measure: the missile median')


def test_committed():
    rows = F.read_table()
    sums = F.read_sums()
    keys = F.keys_of(rows)
    t.expect(quiet(F.check)[0] == 0, 'check of the committed table: %s' % quiet(F.check)[1])
    t.expect(len(keys) == len(sums) > 200 and all(b != a for b, a in sums.values()), 'the sums: %d things, each changes' % len(sums))
    t.expect(set(r['op'] for r in rows) <= set(F.OPS) and all(r['kind'] in F.KINDS for r in rows), 'known ops and kinds')
    t.expect(all(r['reason'].startswith('audit') for r in rows), 'every reason names its audit')
    sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'server', 'tools'))
    import client_pair
    t.expect(client_pair.PAIR_FX_FIXES == F.PAIR == 122, 'client_pair.PAIR_FX_FIXES is pair 122')
    # the things of other O1034-era tables: no thing another step of pair 122 rewrites
    import fix_idle_breath as IB
    t.expect(not [k for k in keys if k[0] == 'outfit'] and IB.PAIR == F.PAIR, 'outfits are fix_idle_breath\'s, not here')


def main():
    c = t.Case()
    test_ops(c)
    test_committed()
    shutil.rmtree(c.dir, ignore_errors=True)
    if t.FAILS:
        print('%d failed' % len(t.FAILS))
        return 1
    print('fix_fx_p122_test: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
