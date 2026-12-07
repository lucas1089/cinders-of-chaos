#!/usr/bin/env python3
"""Tests of gen_fire_fx.py (O914): the committed table, sums, ids file, tags and HD keep rows; the cut (the 2 x 2 halving,
alpha 0 / 144 / 255, lone pixels, the art centre on the tile middle, the art foot on the floor, art cut by the pack frame with
the floor line left out for ground effects and a tight pick let through, a mesh tail trimmed from a one-shot, a loop that does
not close, wide art nudged into 4 tiles); the table rules; the pair step on synthetic frames of two packs and a synthetic pair
of 9,291 effects and 363 missiles (effects appended at 9292.., live, a changed pixel, the same bytes twice, refusals, pending).
No pack art and no real pair: python3 -I client/tools/sprites/gen_fire_fx_test.py (numpy, Pillow)."""
import io
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_fire_fx as G  # noqa: E402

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
    ok(len(rows) == len(G.PICKS) == 17 and G.table_errors(rows) == [], 'the committed table holds its rules: %s' %
       G.table_errors(rows)[:3])
    ok(int(rows[0]['id']) == 9292 == G.FIRST, 'the first new effect is 9292, after effect 9291 of pair 112')
    ok(G.read_total() == [17], 'the total row records the count')
    ok(list(G.read_sums()) == [r['name'] for r in rows], 'one sum per row, in order')
    ok(quiet(G.check)[0] == 0, 'check passes on the repository')
    ok(all(r['ms'] == '100' for r in rows), 'every phase 100 ms (the packs give no timing)')
    ok(all(int(r['w']) <= 4 and int(r['h']) <= 4 for r in rows), 'no effect over 4 x 4 tiles')
    ok([r['name'] for r in rows if r['loop'] == '1'] == ['fb_fire_shield', 'fb_small_fire'], 'two loops')
    ok([r['name'] for r in rows if r['scale'] == '1'] == ['fb_small_fire'], 'only the small fire keeps the pack size')
    tags = {r['name']: r['tag'] for r in rows}
    ok(tags['fb_poison_burst'] == tags['fb_poison_ring'] == 'earth', 'gas is poison')
    ok(tags['fb_energy_ring'] == tags['fb_energy_burst'] == tags['fb_sky_strike'] == 'energy', 'blue and lightning are energy')
    ok(tags['fb_explosion_dual'] == 'physical' and tags['fb_boss_blast'] == 'fire', 'a heavy blow and a boss burst')
    ok(not any('fireball' in r['name'] for r in rows), 'no fireball (one heading only)')
    ok(all(r['loop'] == '1' or int(r['phases']) + int(r['tail']) >= int(r['frames']) for r in rows),
       'a one-shot keeps every frame but a counted mesh tail')
    for p in (G.SPEC, G.SUMS, G.LUA, os.path.join(HERE, 'gen_fire_fx.py'), os.path.abspath(__file__)):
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
    bad[1]['tail'] = '1'
    ok(G.table_errors(bad), 'a loop with a trimmed tail')
    bad = [dict(r) for r in rows]
    bad[2]['w'] = '5'
    ok(G.table_errors(bad), 'an effect wider than 4 tiles')
    ok(G.table_errors(list(reversed(rows))), 'the picks in the order of the script')
    ok(quiet(G.ids, True, rows)[0] == 0, 'the ids file, the tags and the HD rows agree')
    lua = open(G.LUA).read()
    ok('first = 9292, count = 17' in lua and 'fb_sky_strike = {id = 9308' in lua, 'the ids file')
    tagtext = open(G.TAGS).read()
    ok('\n9292,fb_fire_pillar,fire\n' in tagtext and '\n9302,fb_poison_burst,earth\n' in tagtext, 'the tags')
    hd = open(G.HD_MAP).read()
    ok(hd.count(G.HD_REASON) == 17, 'one HD keep row per effect')


def disc(size, cx, cy, r, colour=(220, 120, 40)):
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
    h = G.halve(disc(65, 32, 32, 12))
    ok(h.shape == (33, 33, 4), 'halving pads an odd size and halves it: %s' % (h.shape,))
    full = np.zeros((4, 4, 4), np.uint8)
    full[:2, :2] = (200, 100, 50, 255)
    full[2:, 2:] = (10, 10, 10, 0)
    h = G.halve(full)
    ok(tuple(h[0, 0]) == (200, 100, 50, 255) and h[1, 1, 3] == 0, 'a solid block keeps its colour, a clear one stays clear')
    half = np.zeros((2, 2, 4), np.uint8)
    half[0, 0] = (200, 100, 50, 255)
    hh = G.halve(half)
    ok(tuple(hh[0, 0, :3]) == (200, 100, 50) and hh[0, 0, 3] == 64, 'premultiplied: a quarter cover keeps the colour')
    a = disc(64, 32, 32, 10)
    a[2, 60] = (200, 200, 200, 255)
    c, n = G.clean(a)
    ok(n == 1 and not c[2, 60, 3], 'a lone pixel is removed')
    ok(set(np.unique(c[..., 3]).tolist()) <= {0, 144, 255}, 'only the three alpha levels')
    c2, _ = G.clean(disc(128, 64, 64, 20), 2)
    ok(c2.shape[:2] == (64, 64) and set(np.unique(c2[..., 3]).tolist()) <= {0, 144, 255}, 'scale 2 halves the frame')
    c3, _ = G.clean(disc(96, 48, 48, 20), '4/3')
    ok(c3.shape[:2] == (72, 72) and set(np.unique(c3[..., 3]).tolist()) <= {0, 144, 255}, 'scale 4/3 keeps 3/4 of the size')
    soft = disc(64, 32, 32, 10)
    soft[:, :20, 3] = 100
    cs, _ = G.clean(soft, 1, True)
    ok(not cs[:, :20, 3].any() and cs[:, 24:, 3].any(), 'solid: translucent source pixels go, full ones stay')
    blob = disc(64, 32, 32, 12)
    ok(not G.frag(blob), 'one shape is not broken up')
    crumbs = np.zeros((64, 64, 4), np.uint8)
    for i in range(8):
        crumbs[4 + 7 * i:7 + 7 * i, 4 + 7 * i:7 + 7 * i] = (200, 90, 40, 255)
    ok(G.frag(crumbs), 'eight small islands are a broken-up frame')
    big = crumbs.copy()
    big[30:60, 2:40] = (200, 90, 40, 255)
    ok(not G.frag(big), 'a big body with some debris is not broken up')
    ok(sorted(G.islands(crumbs[..., 3] > 0)) == [9] * 8, 'islands counts 8-connected pieces')
    dot = blob.copy()
    dot[2, 2:5] = (250, 250, 250, 255)
    d = G.despeck(dot, 5)
    ok(not d[2, 2:5, 3].any() and (d[..., 3] > 0).sum() == (blob[..., 3] > 0).sum(), 'despeck clears a small island only')
    wide = np.zeros((32, 160, 4), np.uint8)
    wide[10:20, :] = (200, 90, 40, 255)
    cr = G.crop_centred([wide], -64, 3)[0]
    xs = np.nonzero(cr[..., 3].any(0))[0]
    ok(xs.min() - 64 == -32 and xs.max() - 64 == 63, 'the crop keeps the 3 centred tiles: %d..%d' % (xs.min() - 64, xs.max() - 64))
    ok(G.offset([disc(64, 20, 40, 6)], 'centre') == (-4, -24), 'centre: the art centre on the tile middle')
    ox, oy = G.offset([disc(64, 20, 40, 6)], 'ground')
    ok(ox == -4 and oy + 46 == G.FEET_Y, 'ground: the art foot on the floor line')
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
    tmp = tempfile.mkdtemp(prefix='firefx_tail_')
    try:
        from PIL import Image
        files, paths = [], {}
        for k in range(8):
            a = disc(64, 32, 32, 6 + 2 * k)
            if k >= 6:
                a = np.zeros_like(a)
                yy, xx = np.mgrid[:64, :64]
                m = ((xx + yy) % 2 == 0) & (abs(xx - 32) < 16) & (abs(yy - 32) < 16)
                a[m] = (220, 120, 40, 255)
            fn = 'T%d' % k
            p = os.path.join(tmp, fn + '.png')
            Image.fromarray(a, 'RGBA').save(p)
            files.append(fn)
            paths['fire:T/' + fn] = p
        ok(int(cpd.mesh_mask(G.clean(np.asarray(Image.open(paths['fire:T/T7'])))[0]).sum()) >= 1, 'the test mesh is a mesh')
        row, strip = G.build_effect(('fb_test', 'fire:T', files, 0, 'centre', 'fire', 1, 0, 'test'), paths)
        ok(row['tail'] == 2 and row['phases'] <= 7, 'a mesh tail of 2 frames is trimmed: %s' % row['tail'])
        try:
            G.build_effect(('fb_test', 'fire:T', files, 1, 'centre', 'fire', 1, 0, 'test'), paths)
            ok(False, 'a loop with a mesh is refused, never trimmed')
        except AssertionError:
            pass
        # wide art: 150 px of a 160 px frame halved to 75 px; centred it spans 4 tiles, so it fits after a nudge or fits as is
        wide, wpaths = [], {}
        for k in range(3):
            a = np.zeros((96, 160, 4), np.uint8)
            a[40:56, 5 + k:150 + k] = (220, 120, 40, 255)
            fn = 'W%d' % k
            p = os.path.join(tmp, fn + '.png')
            Image.fromarray(a, 'RGBA').save(p)
            wide.append(fn)
            wpaths['blast:W/' + fn] = p
        row, _ = G.build_effect(('fb_wide', 'blast:W', wide, 0, 'centre', 'fire', 2, 0, 'test'), wpaths)
        ok(row['w'] <= G.MAX_TILES, 'wide art fits in 4 tiles: %s' % row['w'])
        huge = {}
        for k in range(3):
            a = np.zeros((96, 320, 4), np.uint8)
            a[40:56, 5:300] = (220, 120, 40, 255)
            p = os.path.join(tmp, 'H%d.png' % k)
            Image.fromarray(a, 'RGBA').save(p)
            huge['blast:H/H%d' % k] = p
        try:
            G.build_effect(('fb_huge', 'blast:H', ['H0', 'H1', 'H2'], 0, 'centre', 'fire', 2, 0, 'test'), huge)
            ok(False, 'art wider than 4 tiles after halving is refused')
        except AssertionError as e:
            ok('too big' in e.args[0], 'too big: %s' % (e.args,))
        clip = {}
        for k in range(3):
            a = disc(64, 32, 32, 10)
            a[0, 5:40] = (220, 120, 40, 255)
            p = os.path.join(tmp, 'C%d.png' % k)
            Image.fromarray(a, 'RGBA').save(p)
            clip['fire:C/C%d' % k] = p
        try:
            G.build_effect(('fb_clip', 'fire:C', ['C0', 'C1', 'C2'], 0, 'centre', 'fire', 1, 0, 'test'), clip)
            ok(False, 'art cut by the pack frame is refused')
        except AssertionError as e:
            ok('clipped by the pack frame' in e.args[0], 'clipped: %s' % (e.args,))
        row, _ = G.build_effect(('fb_clip', 'fire:C', ['C0', 'C1', 'C2'], 0, 'centre', 'fire', 1, 1, 'test'), clip)
        ok(row['phases'] >= 3, 'a tight pick fills its pack frame by design')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def write_frames(fire, blast, broken=None):
    """synthetic frames for every pick: a disc that moves (one-shots grow, loops turn); scale 2 picks are drawn at twice the
    size; `broken` = a pick whose frames run off the top of the frame"""
    import numpy as np
    from PIL import Image
    roots = {'fire': fire, 'blast': blast}
    for name, folder, files, loop, place, tag, scale, tight, note in G.PICKS:
        pack, sub = folder.split(':')
        d = os.path.join(roots[pack], 'Pack', sub)
        os.makedirs(d, exist_ok=True)
        sc = 4 / 3 if scale == '4/3' else int(scale)
        size = int(64 * sc)
        for k, fn in enumerate(files):
            if fn in files[:k]:
                continue                                                  # a frame played again (the lava puddle's way back)
            n = len(files)
            if loop:
                t = 2 * np.pi * k / n
                a = disc(size, int(size / 2 + 3 * sc * np.cos(t)), int(size / 2 + 3 * sc * np.sin(t)), int(6 * sc))
            else:
                r = int((4 + int(14 * (k + 1) / n)) * sc)                       # grows: the last frame is the peak
                a = disc(size, size // 2, size - 2 - r if place == 'ground' else size // 2, r, (90, 160, 230))
            if name == broken:
                a[0, :, :] = (250, 250, 250, 255)
            if k == 0:
                a[2, 2] = (255, 255, 255, 255)                                # a lone pixel on the first frame
            Image.fromarray(a, 'RGBA').save(os.path.join(d, fn + '.png'))


def test_pair_step():
    from datspr import Dat
    import gen_magic_fx_test as MT
    tmp = tempfile.mkdtemp(prefix='firefx_test_')
    keep = (G.SPEC, G.SUMS, G.IN_MD5)
    try:
        fire, blast = os.path.join(tmp, 'fire'), os.path.join(tmp, 'blast')
        write_frames(fire, blast)
        G.SPEC, G.SUMS = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums')
        dat, spr = MT.synthetic_pair(9291)
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r0'), [fire, blast], True)
        ok(rc == 1 and 'refused' in out, 'a pair that is not pair 112 by its md5 is refused')
        G.IN_MD5 = G.dat_md5(dat)
        o1 = os.path.join(tmp, 'o1')
        rc, out = quiet(G.build, dat, spr, o1, [fire, blast], True)
        ok(rc == 0 and 'fire fx live: 17 effects at 9292..9308, OK' in out, 'build and live: ' + out[-800:])
        ok(not os.path.exists(os.path.join(o1, 'strips')), 'no cut art left beside the pair')
        rows = G.read_spec()
        ok(G.table_errors(rows) == [], 'the written table holds its rules: %s' % G.table_errors(rows)[:3])
        ok(all(int(r['lone']) >= 1 for r in rows), 'the lone pixels are counted')
        by = {r['name']: r for r in rows}
        ok(int(by['fb_fire_flower']['phases']) == 12, 'a one-shot that ends full gets a blank last phase')
        ok(int(by['fb_fire_shield']['phases']) == 8, 'a loop keeps its frames')
        ok(int(by['fb_sky_strike']['frames']) == 14, 'the strike takes its start, cycle and end frames')
        nd, od = Dat(os.path.join(o1, 'Tibia.dat')), Dat(dat)
        ok(len(nd.effects) == 9308 and len(nd.missiles) == 363, '17 effects appended, no missile: %d %d' % (
            len(nd.effects), len(nd.missiles)))
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.effects[:9291], od.effects)),
           'the old effects are byte-identical')
        o2 = os.path.join(tmp, 'o2')
        rc, out = quiet(G.build, dat, spr, o2, [fire, blast], False)
        ok(rc == 0, 'the written table matches a second build: ' + out[-300:])
        ok(open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read(),
           'the same bytes twice')
        rc, out = quiet(G.live, dat, spr, pending_ok=True)
        ok(rc == 0 and 'pending' in out, 'live: a pair 112 is pending while the assets are older')
        rc, out = quiet(G.live, dat, spr, pending_ok=False)
        ok(rc == 1 and 'the pair has 9291 effects' in out, 'live: the input pair fails once pair 113 is due')
        lines = open(G.SUMS).read().splitlines()
        open(G.SUMS, 'w').write('\n'.join(lines[:-1] + ['0' * 64 + lines[-1][64:]]) + '\n')
        rc, out = quiet(G.live, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=False)
        ok(rc == 1 and 'fb_sky_strike: pixels differ from the sum' in out, 'live: a changed pixel is found')
        bf, bb = os.path.join(tmp, 'bf'), os.path.join(tmp, 'bb')
        write_frames(bf, bb, broken='fb_phoenix')
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r1'), [bf, bb], False)
        ok(rc == 1 and 'clipped' in out, 'art cut by the pack frame is refused: ' + out[-200:])
        os.remove(os.path.join(blast, 'Pack', 'Lightning', 'Lightning_cycle2.png'))
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r2'), [fire, blast], False)
        ok(rc == 1 and 'not found' in out, 'a missing frame is refused')
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r2b'), [blast, fire], False)
        ok(rc == 1 and 'not found' in out, 'the packs in the wrong order are refused')
        d2, s2 = MT.synthetic_pair(9292)
        G.IN_MD5 = G.dat_md5(d2)
        rc, out = quiet(G.build, d2, s2, os.path.join(tmp, 'r3'), [fire, blast], False)
        ok(rc == 1 and 'refused' in out, 'refused: 9,292 effects')
    finally:
        G.SPEC, G.SUMS, G.IN_MD5 = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        print('gen_fire_fx_test: numpy / Pillow missing, the art tests are skipped')
        print('gen_fire_fx_test: %d checks OK' % N[0])
        return 0
    test_cut()
    test_pair_step()
    print('gen_fire_fx_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
