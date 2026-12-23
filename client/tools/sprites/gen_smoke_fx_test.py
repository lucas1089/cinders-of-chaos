#!/usr/bin/env python3
"""Tests of gen_smoke_fx.py (O911): the committed table, sums, ids file, tags and HD keep rows; the cut (alpha 0 / 144 / 255,
lone pixels, every pixel neutral grey, the art centre on the tile middle, the art foot on the floor, art cut by the pack frame
with the floor line left out for ground effects, a mesh tail trimmed from a one-shot, a loop that does not close); the table
rules; the pair step on synthetic frames and a synthetic pair of 9,280 effects and 363 missiles (effects appended at 9281..,
live, a changed pixel, the same bytes twice, refusals, pending). No pack art and no real pair:
python3 -I client/tools/sprites/gen_smoke_fx_test.py (numpy, Pillow)."""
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
import gen_smoke_fx as G  # noqa: E402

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
    rows = G.read_spec()
    ok(len(rows) == len(G.PICKS) == 11 and G.table_errors(rows) == [], 'the committed table holds its rules: %s' %
       G.table_errors(rows)[:3])
    ok(int(rows[0]['id']) == 9281 == G.FIRST, 'the first new effect is 9281, after effect 9280 of pair 110')
    ok(G.read_total() == [11], 'the total row records the count')
    ok(list(G.read_sums()) == [r['name'] for r in rows], 'one sum per row, in order')
    ok(quiet(G.check)[0] == 0, 'check passes on the repository')
    ok(all(r['ms'] == '100' for r in rows), 'every phase 100 ms (the pack gives no timing)')
    ok(all(r['tag'] == 'any' for r in rows), 'grey smoke belongs to no element')
    ok([r['name'] for r in rows if r['loop'] == '1'] == ['sm_column', 'sm_wisp'], 'two loops')
    ok(all(r['loop'] == '1' or int(r['phases']) + int(r['tail']) >= int(r['frames']) for r in rows),
       'a one-shot keeps every frame but a counted mesh tail')
    for p in (G.SPEC, G.SUMS, G.LUA, os.path.join(HERE, 'gen_smoke_fx.py'), os.path.abspath(__file__)):
        ok(not G.names_pack(open(p, encoding='utf-8').read()), 'no pack name in ' + os.path.basename(p))
    for p in (G.SPEC, G.SUMS, G.LUA):
        ok('.png' not in open(p).read().lower(), 'no picture file name in ' + os.path.basename(p))
    bad = [dict(r) for r in rows]
    bad[1]['id'] = '9'
    ok(G.table_errors(bad), 'a hole in the ids is found')
    bad = [dict(r) for r in rows]
    bad[0]['src'] = 'frame.png ' * int(bad[0]['frames'])
    ok(G.table_errors(bad), 'src must be 12 hex a frame')
    bad = [dict(r) for r in rows]
    bad[0]['tag'] = 'wind'
    ok(G.table_errors(bad), 'an unknown tag')
    bad = [dict(r) for r in rows]
    bad[0]['place'] = 'tile'
    ok(G.table_errors(bad), 'an unknown place')
    bad = [dict(r) for r in rows]
    bad[9]['tail'] = '1'
    ok(G.table_errors(bad), 'a loop with a trimmed tail')
    ok(G.table_errors(list(reversed(rows))), 'the picks in the order of the script')
    ok(quiet(G.ids, True, rows)[0] == 0, 'the ids file, the tags and the HD rows agree')
    lua = open(G.LUA).read()
    ok('first = 9281, count = 11' in lua and 'sm_column = {id = 9290, dx = 0, dy = 0, dx0 = 0, dy0 = 0' in lua and
       'sm_ring_1 = {id = 9285, dx = 1, dy = 1, dx0 = 1, dy0 = 0' in lua, 'the ids file')
    tags = open(G.TAGS).read()
    ok('\n9281,sm_circle_burst,any\n' in tags and '\n9291,sm_wisp,any\n' in tags, 'the tags')
    hd = open(G.HD_MAP).read()
    ok(hd.count(G.HD_REASON) == 11, 'one HD keep row per effect')


def disc(size, cx, cy, r, colour=(150, 150, 150)):
    import numpy as np
    a = np.zeros((size, size, 4), np.uint8)
    yy, xx = np.mgrid[:size, :size]
    m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    a[m] = colour + (255,)
    return a


def test_cut():
    import numpy as np
    import clean_pack_dither as cpd
    f = np.zeros((8, 8, 4), np.uint8)
    f[..., :3] = 100
    f[0, 0, 3], f[0, 1, 3], f[0, 2, 3] = 40, 100, 200
    q = G.quant(f)
    ok((q[0, 0, 3], q[0, 1, 3], q[0, 2, 3]) == (0, 144, 255), 'alpha levels 0 / 144 / 255: %s' % q[0, :3, 3])
    ok(not q[0, 0, :3].any(), 'a cleared pixel has no colour')
    a = disc(64, 32, 32, 10, (200, 120, 60))
    a[2, 60] = (200, 200, 200, 255)
    c, n = G.clean(a)
    ok(n == 1 and not c[2, 60, 3], 'a lone pixel is removed')
    ok(set(np.unique(c[..., 3]).tolist()) <= {0, 144, 255}, 'only the three alpha levels')
    m = c[..., 3] > 0
    ok((c[..., 0][m] == c[..., 1][m]).all() and (c[..., 1][m] == c[..., 2][m]).all(), 'a tinted puff becomes neutral grey')
    ok(G.offset([disc(64, 20, 40, 6)], 'centre') == (-4, -24), 'centre: the art centre on the tile middle')
    import fx_feet
    a = [disc(64, 20, 40, 6)]
    for place in ('ground', 'floor', 'line'):
        (x, y), tgt = fx_feet.point(a, place)
        ox, oy = G.offset(a, place)
        ok(tgt == fx_feet.FEET and abs(x + ox - 16.5) <= 0.5 and abs(y + oy - 20) <= 0.5, place + ': on the body\'s feet (O917)')
    top = disc(64, 32, 32, 10)
    top[0, 10:30, 3] = 255
    ok(G.edge_run(top) >= G.EDGE_RUN and G.edge_run(top, True) >= G.EDGE_RUN, 'art cut at the top is found')
    floor = disc(64, 32, 32, 10)
    floor[-1, 10:30, 3] = 255
    ok(G.edge_run(floor) >= G.EDGE_RUN and G.edge_run(floor, True) == 0, 'the floor line counts only for a centred effect')
    turn = [disc(64, 32 + int(10 * np.cos(k * np.pi / 2)), 32 + int(10 * np.sin(k * np.pi / 2)), 6) for k in range(4)]
    ok(G.loop_ratio(turn) <= G.LOOP_RATIO, 'a turning loop closes')
    walk = [disc(64, 16 + 3 * k, 32, 10) for k in range(6)]
    ok(G.loop_ratio(walk) > G.LOOP_RATIO, 'a loop that jumps back does not close')
    # a one-shot whose last frames thin into a mesh loses them (at most MAX_TAIL), and says so
    tmp = tempfile.mkdtemp(prefix='smokefx_tail_')
    try:
        from PIL import Image
        files, paths = [], {}
        for k in range(8):
            a = disc(64, 32, 32, 6 + 2 * k)
            if k >= 6:
                a = np.zeros_like(a)
                yy, xx = np.mgrid[:64, :64]
                m = ((xx + yy) % 2 == 0) & (abs(xx - 32) < 16) & (abs(yy - 32) < 16)
                a[m] = (150, 150, 150, 255)
            fn = 'T%d' % k
            p = os.path.join(tmp, fn + '.png')
            Image.fromarray(a, 'RGBA').save(p)
            files.append(fn)
            paths['T/' + fn] = p
        ok(int(cpd.mesh_mask(G.clean(np.asarray(Image.open(paths['T/T7'])))[0]).sum()) >= 1, 'the test mesh is a mesh')
        row, strip = G.build_effect(('sm_test', 'T', files, 0, 'centre', 'any', 'test'), paths)
        ok(row['tail'] == 2 and row['phases'] <= 7, 'a mesh tail of 2 frames is trimmed: %s' % row['tail'])
        try:
            G.build_effect(('sm_test', 'T', files, 1, 'centre', 'any', 'test'), paths)
            ok(False, 'a loop with a mesh is refused, never trimmed')
        except AssertionError:
            pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def write_frames(src, broken=None):
    """synthetic frames for every pick: a grey disc that moves (one-shots grow, loops turn); `broken` = a pick whose frames
    run off the top of the frame"""
    import numpy as np
    from PIL import Image
    for name, folder, files, loop, place, tag, note in G.PICKS:
        d = os.path.join(src, folder)
        os.makedirs(d, exist_ok=True)
        size = 64
        for k, fn in enumerate(files):
            n = len(files)
            if loop:
                t = 2 * np.pi * k / n
                a = disc(size, int(32 + 6 * np.cos(t)), int(30 + 6 * np.sin(t)), 12, (120, 120, 130))
            else:
                r = 4 + int(14 * (k + 1) / n)                                # grows: the last frame is the peak
                a = disc(size, 32, 62 - r if place == 'ground' else 32, r, (170, 170, 160))
            if name == broken:
                a[0, :, :] = (250, 250, 250, 255)
            a[1, 1] = (255, 255, 255, 255) if k == 0 else a[1, 1]      # a lone pixel on the first frame
            Image.fromarray(a, 'RGBA').save(os.path.join(d, fn + '.png'))


def test_pair_step():
    from datspr import Dat
    import gen_magic_fx_test as MT
    tmp = tempfile.mkdtemp(prefix='smokefx_test_')
    keep = (G.SPEC, G.SUMS, G.IN_MD5)
    try:
        src = os.path.join(tmp, 'pack')
        write_frames(src)
        G.SPEC, G.SUMS = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums')
        dat, spr = MT.synthetic_pair(9280)
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r0'), src, True)
        ok(rc == 1 and 'refused' in out, 'a pair that is not pair 110 by its md5 is refused')
        G.IN_MD5 = G.dat_md5(dat)
        o1 = os.path.join(tmp, 'o1')
        rc, out = quiet(G.build, dat, spr, o1, src, True)
        ok(rc == 0 and 'smoke fx live: 11 effects at 9281..9291, OK' in out, 'build and live: ' + out[-800:])
        ok(not os.path.exists(os.path.join(o1, 'strips')), 'no cut art left beside the pair')
        rows = G.read_spec()
        ok(G.table_errors(rows) == [], 'the written table holds its rules: %s' % G.table_errors(rows)[:3])
        ok(all(int(r['lone']) >= 1 for r in rows), 'the lone pixels are counted')
        by = {r['name']: r for r in rows}
        ok(int(by['sm_circle_burst']['phases']) == 11, 'a one-shot that ends full gets a blank last phase')
        ok(int(by['sm_column']['phases']) == 6, 'a loop keeps its frames')
        nd, od = Dat(os.path.join(o1, 'Tibia.dat')), Dat(dat)
        ok(len(nd.effects) == 9291 and len(nd.missiles) == 363, '11 effects appended, no missile: %d %d' % (
            len(nd.effects), len(nd.missiles)))
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.effects[:9280], od.effects)),
           'the old effects are byte-identical')
        o2 = os.path.join(tmp, 'o2')
        rc, out = quiet(G.build, dat, spr, o2, src, False)
        ok(rc == 0, 'the written table matches a second build: ' + out[-300:])
        ok(open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read(),
           'the same bytes twice')
        rc, out = quiet(G.live, dat, spr, pending_ok=True)
        ok(rc == 0 and 'pending' in out, 'live: a pair 110 is pending while the assets are older')
        rc, out = quiet(G.live, dat, spr, pending_ok=False)
        ok(rc == 1 and 'the pair has 9280 effects' in out, 'live: the input pair fails once pair 111 is due')
        lines = open(G.SUMS).read().splitlines()
        open(G.SUMS, 'w').write('\n'.join(lines[:-1] + ['0' * 64 + lines[-1][64:]]) + '\n')
        rc, out = quiet(G.live, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=False)
        ok(rc == 1 and 'sm_wisp: pixels differ from the sum' in out, 'live: a changed pixel is found')
        bad = os.path.join(tmp, 'bad')
        write_frames(bad, broken='sm_skull')
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r1'), bad, False)
        ok(rc == 1 and 'clipped' in out, 'art cut by the pack frame is refused: ' + out[-200:])
        os.remove(os.path.join(src, 'Cycled_smoke', 'Cycled_smoke2.png'))
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r2'), src, False)
        ok(rc == 1 and 'not found' in out, 'a missing frame is refused')
        d2, s2 = MT.synthetic_pair(9281)
        G.IN_MD5 = G.dat_md5(d2)
        rc, out = quiet(G.build, d2, s2, os.path.join(tmp, 'r3'), src, False)
        ok(rc == 1 and 'refused' in out, 'refused: 9,281 effects')
    finally:
        G.SPEC, G.SUMS, G.IN_MD5 = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        testskip.skip('numpy and Pillow', 'the art tests')
        print('gen_smoke_fx_test: %d checks OK' % N[0])
        return 0
    test_cut()
    test_pair_step()
    print('gen_smoke_fx_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
