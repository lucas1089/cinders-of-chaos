#!/usr/bin/env python3
"""Tests of fx_feet.py (O917): the O908 magic and O911 smoke effects at the player's feet, the art as it is.

The committed report (pair_fixes/fx_feet.csv, measured on pair 114 by `fx_feet.py table`): every effect that stands on the
floor (ground, floor, line) has its point within TOL px of the body's feet after the move, every effect in the air keeps its
place; the report, both tables and the send offset rows agree. The rule on synthetic frames. The pair step on a synthetic
pair: effects 9268..9291 in a made-up old form appended to a pair of 9,267 effects, moved, every phase's art the same pixels
at the new place, the feet rule held, refusals (the placeholder md5, a pair not in the old form), pending.
No pack art and no real pair: python3 -I client/tools/sprites/fx_feet_test.py (numpy, Pillow)."""
import csv
import io
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'server', 'tools'))
import fx_feet as FF  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with redirect_stdout(buf):
        try:
            rc = fn(*a, **k)
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 1
            buf.write(str(e.code))
    return rc, buf.getvalue()


def test_committed():
    import client_pair
    with open(FF.REPORT, newline='', encoding='utf-8') as f:
        rep = list(csv.DictReader(f))
    ok([int(r['id']) for r in rep] == [i for i in range(9268, 9292) if not 9271 <= i <= 9276],
       'the report names the 18 effects 9268..9291 in order, the six retired fire effects left out')
    ground = [r for r in rep if r['place'] != 'centre']
    ok(len(ground) == 11, 'eleven effects stand on the floor: %d' % len(ground))
    for r in rep:
        ax, ay = float(r['after_x']), float(r['after_y'])
        if r['place'] == 'centre':
            ok((r['shift_x'], r['shift_y']) == ('0', '0') and r['verdict'] == 'air, kept', r['name'] + ': in the air, kept')
            ok((r['w'], r['h'], r['dx'], r['dy']) == (r['w0'], r['h0'], r['dx0'], r['dy0']), r['name'] + ': the same canvas')
        else:
            ok(r['verdict'] == 'ground, moved', r['name'] + ': on the floor, moved')
        # the O917 bar: an effect on the floor at most TOL px from the body's feet, in the air from the tile middle
        ok(max(abs(ax), abs(ay)) <= FF.TOL, '%s (%s) stands %.1f, %.1f px off its point' % (r['name'], r['place'], ax, ay))
        ok(max(abs(float(r['plain_x'])), abs(float(r['plain_y']))) > FF.TOL or r['name'] == 'sm_column',
           r['name'] + ': a plain send drew it off its point before (the 1 x 5 column needs no offset)')
    ok(any(max(abs(float(r['sent_x'])), abs(float(r['sent_y']))) > 8 for r in ground), 'some floor effects stood far off')
    tables = {}
    for mod in FF.tools():
        places = FF.new_places(mod)
        old = {r['name']: r for r in FF.old_rows(mod)}
        for r in mod.read_spec():
            tables[r['name']] = r
            ok(r['place'] == places[r['name']], r['name'] + ': the table place is the script\'s')
            o = old[r['name']]
            ok([o[k] for k in ('id', 'src', 'phases', 'ms', 'tag', 'lone')] == [r[k] for k in ('id', 'src', 'phases', 'ms', 'tag',
                                                                                              'lone')],
               r['name'] + ': the same frames, phases and timing as before')
        ok(mod.FEET_PAIR == FF.PAIR, os.path.basename(mod.__file__) + ': FEET_PAIR is fx_feet.PAIR')
    for r in rep:
        t = tables[r['name']]
        o = {x['name']: x for m in FF.tools() for x in FF.old_rows(m)}[r['name']]
        ok((t['w'], t['h'], t['dx'], t['dy']) == (r['w'], r['h'], r['dx'], r['dy']), r['name'] + ': the report is the table')
        ok((int(t['mx']) - int(o['mx']), int(t['my']) - int(o['my'])) == (int(r['shift_x']), int(r['shift_y'])),
           r['name'] + ': the cut corner moves by the shift')
    extra = {int(r['id']): r for r in csv.DictReader(open(FF.EXTRA, newline='', encoding='utf-8'))}
    for r in rep:
        e = extra.get(int(r['id']))
        if (r['dx'], r['dy']) == ('0', '0'):
            ok(e is None, r['name'] + ': no send offset row')
        else:
            ok(e and (e['dx'], e['dy'], e['pair_from']) == (r['dx'], r['dy'], str(FF.PAIR)) and 'O917' in e['reason'],
               r['name'] + ': a send offset row gated at pair 115')
    lua = open(FF.OFFSETS, encoding='utf-8').read()
    ok('\t[9279] = {2, 1},' in lua and '\t[9279] = 115,' in lua, 'the Lua send offsets carry the rows and their gate')
    ok(not any('\t[%d] =' % i in lua for i in range(9271, 9277)), 'a retired fire effect has no send offset row')
    for mod in FF.tools():
        for r in mod.read_spec():
            if r['place'] == 'retired':
                o = {x['name']: x for x in FF.old_rows(mod)}[r['name']]
                ok(dict(r, place='') == dict(o, place='') and mod.read_sums()[r['name']] == FF.old_sums(mod)[r['name']],
                   r['name'] + ': retired, kept in the form before (pair 115 does not touch it)')
    ok(FF.PAIR == client_pair.PAIR_FX_FEET == 115 and client_pair.PAIR_ASSETS < FF.PAIR or client_pair.PAIR_ASSETS >= 115,
       'client_pair.PAIR_FX_FEET is fx_feet.PAIR')
    ok('NOT-SET' in FF.IN_MD5 or len(FF.IN_MD5) == 32, 'IN_MD5 is the pair 114 dat md5 or the named placeholder')
    import gen_outfit_centre as OC
    ok(tuple(FF.FEET) == tuple(OC.TARGET), 'FEET is the stock standing point (O585)')


def disc(h, w, cx, cy, r, colour=(220, 120, 40)):
    import numpy as np
    a = np.zeros((h, w, 4), np.uint8)
    yy, xx = np.mgrid[:h, :w]
    a[(xx - cx) ** 2 + (yy - cy) ** 2 <= r * r] = colour + (255,)
    return a


def test_rule():
    a = [disc(96, 96, 40, 50, 8)]
    ok(FF.PLACES[-1] == 'retired', 'retired is the last place: no rule, kept where its pair put it')
    for place in FF.PLACES[:-1]:
        (x, y), tgt = FF.point(a, place)
        ox, oy = FF.offset(a, place)
        ok(abs(x + ox - tgt[0]) <= 0.5 and abs(y + oy - tgt[1]) <= 0.5, place + ': its point on its target')
    ok(FF.point(a, 'centre')[1] == FF.MIDDLE and FF.point(a, 'ground')[1] == FF.FEET, 'centre on the middle, ground on the feet')
    tail = [disc(96, 96, 40, 40, 10)]
    tail[0][60, 0:30] = (200, 200, 200, 255)                     # a thin tail low on the left
    ok(FF.foot(tail)[0] < 30 and abs(FF.point(tail, 'line')[0][0] - FF.centre(tail)[0]) < 0.01,
       'a low tail drags the foot sideways, the line rule keeps the centre x')
    ok(FF.floor_line(tail) <= 60.5, 'the floor line')


def synthetic(tmp):
    """a pair of 9,308 effects whose 9268..9291 hold a made-up old form of the committed old rows (discs off their point),
    the old sums of it, and the temp tables"""
    import numpy as np
    from PIL import Image
    import gen_magic_fx_test as MT
    dat, spr = MT.synthetic_pair(9267)
    spec = os.path.join(tmp, 'append.csv')
    with open(spec, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha'])
        for mod in FF.tools():
            for r in FF.old_rows(mod):
                W, H, ph = int(r['w']) * 32, int(r['h']) * 32, int(r['phases'])
                ox0, oy0 = (int(r['dx']) + 1 - int(r['w'])) * 32, (int(r['dy']) + 1 - int(r['h'])) * 32
                cx, cy = 16 - ox0, 16 - oy0                         # the tile middle on the canvas
                if FF.new_places(mod)[r['name']] != 'centre':
                    cx, cy = cx + 7, cy + 4                          # a floor effect off the feet
                cx, cy = min(max(cx, 6), W - 7), min(max(cy, 6), H - 7)
                fr = [disc(H, W, cx, cy, 3 + k % 3, (200, 40 + 10 * k, 60)) for k in range(ph)]
                f = os.path.join(tmp, r['name'] + '.png')
                Image.fromarray(np.concatenate(fr, axis=1), 'RGBA').save(f)
                w.writerow(['effect', r['name'], f, r['w'], r['h'], ph, r['ms'], r['dx'], r['dy'], 'x', 'soft'])
        for k in range(9292, 9309):
            f = os.path.join(tmp, 'pad%d.png' % k)
            Image.fromarray(disc(32, 32, 16, 16, 4), 'RGBA').save(f)
            w.writerow(['effect', 'pad%d' % k, f, 1, 1, 1, 100, 0, 0, 'x', 'soft'])
    out = os.path.join(tmp, 'p0')
    cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out,
           '--spec', spec, '--keep-donor-names', '--wide-missiles']
    import subprocess
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    return os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')


def crops(frames):
    import numpy as np
    out = []
    for f in frames:
        ys, xs = np.nonzero(f[..., 3])
        out.append(f[ys.min():ys.max() + 1, xs.min():xs.max() + 1].tobytes() if len(xs) else b'')
    return out


def test_pair_step():
    from datspr import Dat, Spr
    tmp = tempfile.mkdtemp(prefix='fxfeet_test_')
    mods = FF.tools()
    keep = [(m, m.SPEC, m.SUMS, m.SPEC_OLD, m.SUMS_OLD) for m in mods]
    keep_ff = (FF.IN_MD5, FF.body_feet)
    try:
        dat, spr = synthetic(tmp)
        d, s = Dat(dat), Spr(spr)
        for m in mods:                                          # the old form of this synthetic pair
            m.SUMS_OLD = os.path.join(tmp, os.path.basename(m.SUMS_OLD))
            with open(m.SUMS_OLD, 'w') as fh:
                for r in FF.old_rows(m):
                    t = d.effects[int(r['id']) - 1]
                    fh.write('%s  %s\n' % (m.digest(m.render(t, s, t.phases)), r['name']))
        FF.body_feet = lambda dat, spr: FF.FEET
        form = FF.moved_form(d, s)
        for m, got in form.items():
            m.SPEC, m.SUMS = os.path.join(tmp, 'new_' + os.path.basename(m.SPEC)), os.path.join(tmp, 'new_' + os.path.basename(m.SUMS))
            open(m.SPEC, 'w').write(m.spec_text([r for r, _s, _sh in got]))
            open(m.SUMS, 'w').write(''.join('%s  %s\n' % (m.digest(st), r['name']) for r, st, _ in got))
        rc, out = quiet(FF.check, dat, spr, pending_ok=True)
        ok(rc == 0 and 'pending' in out, 'check: the old form is pending before pair 115: ' + out[-300:])
        rc, out = quiet(FF.check, dat, spr, pending_ok=False)
        ok(rc == 1, 'check: the old form fails once pair 115 is due')
        o1 = os.path.join(tmp, 'o1')
        rc, out = quiet(FF.build, dat, spr, o1)
        ok(rc == 1 and 'refused' in out and FF.IN_MD5 in out, 'build refuses a dat that is not pair 114 by its md5')
        rc, out = quiet(FF.build, dat, spr, o1, in_md5=FF.dat_md5(dat))
        ok(rc == 0 and 'fx feet: OK' in out, 'build and check: ' + out[-600:])
        nd, ns = Dat(os.path.join(o1, 'Tibia.dat')), Spr(os.path.join(o1, 'Tibia.spr'))
        moved = 0
        for m in mods:
            places = FF.new_places(m)
            for r in m.read_spec():
                i = int(r['id']) - 1
                a, b = FF.frames_of(d.effects[i], s), FF.frames_of(nd.effects[i], ns)
                ok(crops(a) == crops(b), r['name'] + ': every phase the same pixels (only the place moves)')
                same = nd.data[nd.effects[i].raw[0]:nd.effects[i].raw[1]] == d.data[d.effects[i].raw[0]:d.effects[i].raw[1]]
                if places[r['name']] in ('centre', 'retired'):
                    ok(same, r['name'] + ': an effect in the air or retired keeps its entry byte for byte')
                else:
                    moved += not same
        ok(moved == 11, 'eleven floor effects moved: %d' % moved)
        ok(all(nd.data[a.raw[0]:a.raw[1]] == d.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.effects[:9267], d.effects[:9267])),
           'every other effect is byte-identical')
        ok(FF.feet_errors(nd, ns) == [], 'every floor effect on the feet within TOL px')
        rc, out = quiet(FF.build, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), os.path.join(tmp, 'o2'),
                        in_md5=FF.dat_md5(os.path.join(o1, 'Tibia.dat')))
        ok(rc == 1 and 'not the old form' in out, 'a pair that is not in the old form is refused')
        rc, out = quiet(FF.build, dat, spr, os.path.join(tmp, 'o3'), in_md5=FF.dat_md5(dat))
        ok(rc == 0 and open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(tmp, 'o3', 'Tibia.spr'), 'rb').read(),
           'the same bytes twice')
        m0 = mods[0]
        lines = open(m0.SUMS).read().splitlines()
        lines[2] = '0' * 64 + lines[2][64:]
        open(m0.SUMS, 'w').write('\n'.join(lines) + '\n')
        rc, out = quiet(FF.check, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=False)
        ok(rc == 1, 'check: a changed sum is found')
    finally:
        for m, a, b, c, e in keep:
            m.SPEC, m.SUMS, m.SPEC_OLD, m.SUMS_OLD = a, b, c, e
        FF.IN_MD5, FF.body_feet = keep_ff
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        testskip.skip('numpy and Pillow', 'the whole test')
        return 0
    test_committed()
    test_rule()
    test_pair_step()
    print('fx_feet_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
