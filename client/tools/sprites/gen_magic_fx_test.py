#!/usr/bin/env python3
"""Tests of gen_magic_fx.py (O908): the committed table, sums, ids file, tags and HD keep rows; the cut (alpha 0 / 144 / 255,
lone pixels, the art centre on the tile middle, the art foot on the body's feet (O917), the blank end
of a one-shot, a loop that does not close, art cut by the pack frame); the table rules; the pair step on synthetic frames and a
synthetic pair of 9,267 effects and 363 missiles (effects appended at 9268.., live, a changed pixel, the same bytes twice,
refusals, pending). No pack art and no real pair: python3 -I client/tools/sprites/gen_magic_fx_test.py (numpy, Pillow)."""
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
import gen_magic_fx as G  # noqa: E402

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
    ok(len(rows) == len(G.PICKS) == 13 and G.table_errors(rows) == [], 'the committed table holds its rules: %s' %
       G.table_errors(rows)[:3])
    ok(int(rows[0]['id']) == 9268 == G.FIRST, 'the first new effect is 9268, after effect 9267 of pair 107')
    ok(G.read_total() == [13], 'the total row records the count')
    ok(list(G.read_sums()) == [r['name'] for r in rows], 'one sum per row, in order')
    ok(quiet(G.check)[0] == 0, 'check passes on the repository')
    ok(all(r['ms'] == '100' for r in rows), 'every phase 100 ms (the house timing)')
    old = {r['name']: r for r in G.read_spec(G.SPEC_OLD)}
    out = [r for r in rows if r['place'] == 'retired']
    ok([r['name'] for r in out] == list(G.RETIRED) == ['mx_fire_burst', 'mx_fire_loop'] + ['mx_firewall_%d' % i for i in range(1, 5)],
       'O917 follow-up: the six fire effects are retired')
    ok(all(dict(r, place='') == dict(old[r['name']], place='') for r in out) and
       all(G.read_sums()[r['name']] == G.read_sums(G.SUMS_OLD)[r['name']] for r in out),
       'a retired effect stays in the pair 108 form: row and sums')
    ok(G.read_spec(G.SPEC_OLD)[5]['place'] == 'tile' and len(G.read_sums(G.SUMS_OLD)) == 13,
       'the form pairs 108-114 hold is kept for live')
    ok(all(r['loop'] == '1' or int(r['phases']) >= int(r['frames']) for r in rows), 'a one-shot keeps every frame')
    for p in (G.SPEC, G.SUMS, G.LUA, os.path.join(HERE, 'gen_magic_fx.py')):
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
    bad[5]['place'] = 'tile'
    ok(G.table_errors(bad), 'the O908 place tile is gone (O917)')
    ok(G.table_errors(list(reversed(rows))), 'the picks in the order of the script')
    ok(quiet(G.ids, True, rows)[0] == 0, 'the ids file, the tags and the HD rows agree')
    lua = open(G.LUA).read()
    ok('first = 9268, count = 13' in lua and 'retired = {mx_fire_burst = 9271, mx_fire_loop = 9272,' in lua and
       'mx_firewall_4 = {' not in lua and 'mx_spikes = {id = 9270' in lua, 'the ids file: the retired ones are not effects')
    tags = open(G.TAGS).read()
    ok('\n9268,mx_explosion,fire\n' in tags and '\n9280,mx_spiral,death\n' in tags and ',mx_fire' not in tags, 'the tags')
    hd = open(G.HD_MAP).read()
    ok(hd.count(G.HD_REASON) == 13, 'one HD keep row per effect')


def disc(size, cx, cy, r, colour=(220, 120, 40)):
    import numpy as np
    a = np.zeros((size, size, 4), np.uint8)
    yy, xx = np.mgrid[:size, :size]
    m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    a[m] = colour + (255,)
    return a


def test_cut():
    import numpy as np
    f = np.zeros((8, 8, 4), np.uint8)
    f[..., :3] = 100
    f[0, 0, 3], f[0, 1, 3], f[0, 2, 3] = 40, 100, 200
    q = G.quant(f)
    ok((q[0, 0, 3], q[0, 1, 3], q[0, 2, 3]) == (0, 144, 255), 'alpha levels 0 / 144 / 255: %s' % q[0, :3, 3])
    ok(not q[0, 0, :3].any(), 'a cleared pixel has no colour')
    a = disc(64, 32, 32, 10)
    a[2, 60] = (200, 200, 200, 255)
    c, n = G.clean(a)
    ok(n == 1 and not c[2, 60, 3], 'a lone pixel is removed')
    ok(set(np.unique(c[..., 3]).tolist()) <= {0, 144, 255}, 'only the three alpha levels')
    ok(G.offset([disc(64, 20, 40, 6)], 'centre') == (-4, -24), 'centre: the art centre on the tile middle')
    import fx_feet
    a = [disc(64, 20, 40, 6)]
    for place in ('ground', 'floor', 'line'):
        (x, y), tgt = fx_feet.point(a, place)
        ox, oy = G.offset(a, place)
        ok(tgt == fx_feet.FEET and abs(x + ox - 16.5) <= 0.5 and abs(y + oy - 20) <= 0.5, place + ': on the body\'s feet (O917)')
    edge = disc(64, 32, 32, 10)
    edge[0, 10:30, 3] = 255
    ok(G.edge_run(edge) >= G.EDGE_RUN and G.edge_run(disc(64, 32, 32, 10)) == 0, 'art cut by the frame is found')
    turn = [disc(64, 32 + int(10 * np.cos(k * np.pi / 2)), 32 + int(10 * np.sin(k * np.pi / 2)), 6) for k in range(4)]
    ok(G.loop_ratio(turn) <= G.LOOP_RATIO, 'a turning loop closes')
    walk = [disc(64, 16 + 3 * k, 32, 10) for k in range(6)]
    ok(G.loop_ratio(walk) > G.LOOP_RATIO, 'a loop that jumps back does not close')


SIZE = {'centre': 96, 'ground': 96, 'floor': 96, 'line': 96, 'retired': 96}


def write_frames(src, broken=None):
    """synthetic frames for every pick: a disc that moves (one-shots grow and shrink, loops turn); `broken` = a pick whose
    frames run off the frame"""
    import numpy as np
    from PIL import Image
    for name, folder, files, loop, place, tag, note in G.PICKS:
        d = os.path.join(src, folder)
        os.makedirs(d, exist_ok=True)
        size = 64 if name in G.FULL_FRAME else SIZE[place]
        for k, fn in enumerate(files):
            n = len(files)
            if name in G.FULL_FRAME:
                a = disc(size, 32 + (k % 3) - 1, 34, 26, (230, 90 + 20 * k, 30))
            elif loop:
                t = 2 * np.pi * k / n
                a = disc(size, int(48 + 8 * np.cos(t)), int(48 + 8 * np.sin(t)), 14, (90, 40, 160))
            else:
                r = 4 + int(18 * (k + 1) / n)                                # grows: the last frame is the peak
                a = disc(size, 48, 70 - r if place == 'ground' else 48, r, (240, 200, 60))
            if name == broken:
                a[0, :, :] = (250, 250, 250, 255)
            a[1, 1] = (255, 255, 255, 255) if k == 0 else a[1, 1]      # a lone pixel on the first frame
            Image.fromarray(a, 'RGBA').save(os.path.join(d, fn + '.png'))


def synthetic_pair(effects=9267, missiles=363):
    import numpy as np
    import import_art_things as iat
    import check_pair_test as T
    recs = [iat.encode_sprite(np.full((32, 32, 4), 200, np.uint8)), iat.encode_sprite(np.full((32, 32, 4), 90, np.uint8))]
    items = [T.entry(bytes([17]), [T.group([1])])]
    effs = [T.entry(b'', [T.group([2])]) for _ in range(effects)]
    miss = [T.entry(b'', [T.group([1] * 9, px=3, py=3)]) for _ in range(missiles)]
    outfits = [T.entry(b'', [T.group([1] * 4, px=4, gtype=0)], outfit=True)]
    return T.Case().pair(recs, items, outfits, effs, miss)


def test_pair_step():
    from datspr import Dat
    tmp = tempfile.mkdtemp(prefix='magicfx_test_')
    keep = (G.SPEC, G.SUMS, G.IN_MD5)
    try:
        src = os.path.join(tmp, 'pack')
        write_frames(src)
        G.SPEC, G.SUMS = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums')
        dat, spr = synthetic_pair()
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r0'), src, True)
        ok(rc == 1 and 'refused' in out, 'a pair that is not pair 107 by its md5 is refused')
        G.IN_MD5 = G.dat_md5(dat)
        o1 = os.path.join(tmp, 'o1')
        rc, out = quiet(G.build, dat, spr, o1, src, True)
        ok(rc == 0 and 'magic fx live: 13 effects at 9268..9280, OK' in out, 'build and live: ' + out[-800:])
        ok(not os.path.exists(os.path.join(o1, 'strips')), 'no cut art left beside the pair')
        rows = G.read_spec()
        ok(G.table_errors(rows) == [], 'the written table holds its rules: %s' % G.table_errors(rows)[:3])
        ok(all(int(r['lone']) >= 1 for r in rows), 'the lone pixels are counted')
        by = {r['name']: r for r in rows}
        ok(int(by['mx_explosion']['phases']) == 10, 'a one-shot that ends full gets a blank last phase')
        ok(int(by['mx_spiral']['phases']) == 3, 'a loop keeps its frames')
        nd, od = Dat(os.path.join(o1, 'Tibia.dat')), Dat(dat)
        ok(len(nd.effects) == 9280 and len(nd.missiles) == 363, '13 effects appended, no missile: %d %d' % (
            len(nd.effects), len(nd.missiles)))
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.effects[:9267], od.effects)),
           'the old effects are byte-identical')
        wall = nd.effects[by['mx_firewall_1']['id'] and int(by['mx_firewall_1']['id']) - 1]
        ok((wall.w, wall.h, wall.phases) == (int(by['mx_firewall_1']['w']), int(by['mx_firewall_1']['h']), 3),
           'a fire wall is its table size, 3 phases')
        o2 = os.path.join(tmp, 'o2')
        rc, out = quiet(G.build, dat, spr, o2, src, False)
        ok(rc == 0, 'the written table matches a second build: ' + out[-300:])
        ok(open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read(),
           'the same bytes twice')
        rc, out = quiet(G.live, dat, spr, pending_ok=True)
        ok(rc == 0 and 'pending' in out, 'live: a pair 107 is pending while the assets are older')
        rc, out = quiet(G.live, dat, spr, pending_ok=False)
        ok(rc == 1 and 'the pair has 9267 effects' in out, 'live: the input pair fails once pair 108 is due')
        lines = open(G.SUMS).read().splitlines()
        open(G.SUMS, 'w').write('\n'.join(lines[:-1] + ['0' * 64 + lines[-1][64:]]) + '\n')
        rc, out = quiet(G.live, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=False)
        ok(rc == 1 and 'mx_spiral: pixels differ from the sum' in out, 'live: a changed pixel is found')
        bad = os.path.join(tmp, 'bad')
        write_frames(bad, broken='mx_midas')
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r1'), bad, False)
        ok(rc == 1 and 'clipped' in out, 'art cut by the pack frame is refused: ' + out[-200:])
        os.remove(os.path.join(src, 'Spiral', 'Spiral2.png'))
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r2'), src, False)
        ok(rc == 1 and 'not found' in out, 'a missing frame is refused')
        d2, s2 = synthetic_pair(9268)
        G.IN_MD5 = G.dat_md5(d2)
        rc, out = quiet(G.build, d2, s2, os.path.join(tmp, 'r3'), src, False)
        ok(rc == 1 and 'refused' in out, 'refused: 9,268 effects')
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
        print('gen_magic_fx_test: %d checks OK' % N[0])
        return 0
    test_cut()
    test_pair_step()
    print('gen_magic_fx_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
