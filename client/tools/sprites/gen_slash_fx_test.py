#!/usr/bin/env python3
"""Tests of gen_slash_fx.py (O878): the committed table, sums, ids file and tags; the cut (halve to alpha 0 / 144 / 255,
empty ends dropped, equal frames merged with their time, the blank end of a slam that ends on a mark); the placement on
the 3 x 3 canvas (the feet anchor on the target's feet, the four headings turned round it, art off the canvas refused);
the table rules; the pair step on a synthetic pack and a synthetic pair of 8,316 effects and 253 missiles (append at
8317.., live, a changed pixel, the same bytes twice, refusals, pending). No purchased art and no real pair:
python3 -I client/tools/sprites/gen_slash_fx_test.py (numpy, Pillow)."""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_slash_fx as G  # noqa: E402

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
    rows, outs = G.read_spec(), G.read_outs()
    ok(rows and G.table_errors(rows, outs) == [], 'the committed table holds its rules: %s' % G.table_errors(rows, outs)[:3])
    ok(int(rows[0]['id']) == 8317 == G.FIRST, 'the first new effect is 8317, after effect 8316 of pair 100')
    ok(G.read_total() == [len(rows)], 'the total row records the count')
    ok(list(G.read_sums()) == [r['name'] for r in rows], 'one sum per effect, in order')
    ok(quiet(G.check)[0] == 0, 'check passes on the repository')
    ok([o['name'] for o in outs] == ['sl_gale_dash'] and outs[0]['why'], 'the plan leaves the dash out, with its reason')
    ok(len(G.NAMES) == 64 and len(set(G.NAMES.values())) == 64, '64 pack effects, one key each')
    ok({r['school'] for r in rows} == set(G.SCHOOLS), 'every school has effects')
    heads = [r for r in rows if r['dir']]
    ok(heads and all(r['shape'] in G.HEADED for r in heads), 'only slashes and thrusts have headings')
    blanks = [r for r in rows if r['shape'] == 'slam' and r['durs']]
    ok(blanks, 'slams with merged or blank end phases')
    for p in (G.SPEC, G.SUMS, G.LUA, os.path.join(HERE, 'gen_slash_fx.py')):
        ok(not G.names_pack(open(p, encoding='utf-8').read()), 'no pack name in ' + os.path.basename(p))
    for p in (G.SPEC, G.SUMS, G.LUA):
        ok('.png' not in open(p).read().lower(), 'no picture file name in ' + os.path.basename(p))
    bad = [dict(r) for r in rows[:3]]
    bad[1]['id'] = '9'
    ok(G.table_errors(bad, outs), 'a hole in the ids is found')
    bad = [dict(r) for r in rows[:4]]
    bad[0]['src'] = 'sheet.png'
    ok(G.table_errors(bad, outs), 'src must be 12 hex')
    bad = [dict(r) for r in rows[:4]]
    bad[0]['tag'] = 'ice'
    ok(G.table_errors(bad, outs), 'the tag follows the school')
    ok(G.table_errors([dict(r, id=str(G.FIRST + i)) for i, r in enumerate(heads[:3])], outs), 'a slash short of a heading')
    ok(G.table_errors(rows, []), 'the out row of the plan must be there')
    ok(G.tag_of('gale_quake') == 'earth' and G.tag_of('gale_crescent') == 'physical' and G.tag_of('flame_arc') == 'fire',
       'tags by school, the stone pieces earth')


def test_server_files():
    rows = G.read_spec()
    ok(open(G.LUA).read() == G.lua_text(rows), 'chaos_slash_fx_ids.lua is up to date')
    ok('pair = 101, first = 8317, count = %d' % len(rows) in G.lua_text(rows), 'pair, first and count in the ids file')
    tags = G.tags_text(rows)
    ok(open(G.TAGS, newline='').read() == tags, 'the tags are up to date')
    ok('372,fire_nova,fire\n' in tags, 'the other tag rows stay')
    ok('8317,%s,%s\n' % (rows[0]['name'], rows[0]['tag']) in tags, 'the first slash is tagged')
    sys.path.insert(0, os.path.join(G.ROOT, 'server', 'tools'))
    import client_pair
    ok(client_pair.PAIR_SLASH == G.PAIR == 101, 'client_pair.PAIR_SLASH is the pair of the step')
    door = open(os.path.join(G.ROOT, 'server', 'data', 'lib', 'chaos_slash_fx.lua')).read()
    ok('C.PAIR = %d\n' % G.PAIR in door, 'the server door gates on the same pair')


def blob(fw, fh, cx, cy, r, rgb=(255, 128, 0), soft=True):
    import numpy as np
    ys, xs = np.indices((fh, fw))
    d = np.sqrt((xs + 0.5 - cx) ** 2 + (ys + 0.5 - cy) ** 2)
    a = np.zeros((fh, fw, 4), np.uint8)
    a[..., 0], a[..., 1], a[..., 2] = rgb
    a[..., 3] = (np.clip(1.25 - d / r, 0, 1) * 255).astype(np.uint8) if r > 0 else 0
    if not soft:
        a[..., 3] = np.where(a[..., 3] > 0, 255, 0)
    a[a[..., 3] == 0] = 0
    return a


def bar(fw, fh, x0, x1, y0, y1, rgb=(220, 220, 240)):
    import numpy as np
    a = np.zeros((fh, fw, 4), np.uint8)
    a[y0:y1, x0:x1] = rgb + (255,)
    return a


def test_cut_and_place():
    import numpy as np
    h = G.halve3(blob(128, 128, 64, 64, 30))
    lv = set(np.unique(h[..., 3]).tolist())
    ok(h.shape == (64, 64, 4) and lv == {0, G.GLOW, 255}, 'halved to 64 px with alpha 0 / 144 / 255: %s' % lv)
    ok(not h[h[..., 3] == 0][:, :3].any(), 'a clear pixel has no colour')
    f = [G.fix(G.halve3(blob(128, 128, 64, 64, r, soft=False)))[0] for r in (0, 20, 20, 28, 34, 0)]
    fr, durs, why = G.cut(f, [50] * 6)
    ok(not why and len(fr) == 4 and durs == [100, 50, 50, 50], 'empty ends dropped, an equal frame merged, a blank end: %s' % durs)
    ok(not fr[-1][..., 3].any(), 'the blank end phase is empty')
    fade = [G.fix(G.halve3(blob(128, 128, 64, 64, r, soft=False)))[0] for r in (24, 30, 4, 0)]
    fr, durs, why = G.cut(fade, [55] * 4)
    ok(not why and len(fr) == 3 and durs == [55] * 3, 'a one-shot that fades out gets no blank end')
    ok(G.cut([np.zeros((64, 64, 4), np.uint8)] * 3, [50] * 3)[2] == 'no_art', 'no art')
    lone = np.zeros((64, 64, 4), np.uint8)
    lone[10, 10] = lone[30:34, 30:34] = (200, 50, 50, 255)
    got, _f, _d, ni = G.fix(lone)
    ok(ni == 1 and got[10, 10, 3] == 0 and got[31, 31, 3] == 255, 'a lone pixel goes, a block stays')
    # a bar east of the feet anchor (32, 49) of a halved frame
    east = bar(64, 64, 34, 60, 44, 47)
    c = G.place(east, (32, 49), 'e')
    fx, fy = G.DX * 32 + G.FEET[0], G.DY * 32 + G.FEET[1]
    ys, xs = np.nonzero(c[..., 3])
    ok(c.shape == (96, 96, 4) and xs.min() == fx + 2 and ys.min() == fy - 5, 'east: the anchor on the feet of the middle tile')
    n = G.place(east, (32, 49), 'n')
    ys, xs = np.nonzero(n[..., 3])
    ok(ys.max() < fy and xs.min() >= fx - 5 and xs.max() < fx + 5, 'north: the bar points up from the feet')
    s = G.place(east, (32, 49), 's')
    ys, xs = np.nonzero(s[..., 3])
    ok(ys.min() >= fy and xs.max() <= fx + 5, 'south: down from the feet')
    w = G.place(east, (32, 49), 'w')
    ys, xs = np.nonzero(w[..., 3])
    ok(xs.max() < fx, 'west: mirrored to the left of the feet')
    ok(int((n[..., 3] > 0).sum()) == int((east[..., 3] > 0).sum()) == int((w[..., 3] > 0).sum()), 'no pixel lost turning')
    ok(G.place(bar(64, 64, 0, 64, 0, 3), (32, 49), 'n') is None, 'art that falls off the canvas: None')
    mesh = np.zeros((64, 64, 4), np.uint8)
    mesh[::2, ::2] = (200, 50, 50, 255)
    mesh[1::2, 1::2] = (200, 50, 50, 255)
    ok(G.guard([mesh, mesh]) == 'mesh', 'a checker mesh left after the fixes is out')
    ok(G.guard([G.halve3(blob(128, 128, 64, 64, 30))]) == '', 'a halved glow is no mesh')


PACK = [('Test Cut', 'slash', 'steel_cleave'), ('Test Slam', 'slam', 'steel_crater'), ('Test Empty', 'impact', 'flame_burst')]


def write_pack(root):
    """a synthetic pack: an east slash, a slam that ends on a mark, an impact with no art"""
    import numpy as np
    from PIL import Image
    effects = []
    for name, kind, _key in PACK:
        folder = os.path.join(root, 'Effects', name)
        os.makedirs(os.path.join(folder, 'strips'))
        if kind == 'slash':
            frames = [np.zeros((128, 128, 4), np.uint8)] + [bar(128, 128, 64, 64 + w, 88, 94) for w in (20, 34, 48)]
        elif kind == 'slam':
            frames = [blob(128, 128, 64, 98, r, (160, 150, 140), soft=False) for r in (10, 18, 26, 22, 22)]
        else:
            frames = [np.zeros((128, 128, 4), np.uint8)] * 2       # nothing drawn
        Image.fromarray(np.concatenate(frames, 1)).save(os.path.join(folder, 'strips', name + ' strip.png'))
        anim = dict(name=name, native_cell=[128, 128], anchor=dict(target_feet=[64, 98]),
                    strips=dict(combined='strips/%s strip.png' % name),
                    frames=[dict(index=i, strip_x=128 * i, strip_y=0, duration_ms=50) for i in range(len(frames))])
        json.dump(anim, open(os.path.join(folder, 'animation.json'), 'w'))
        effects.append(dict(name=name, kind=kind, folder='Effects/' + name))
    effects.append(dict(name='Not Known', kind='slash', folder='Effects/none'))
    json.dump(dict(count=len(effects), effects=effects), open(os.path.join(root, 'pack-index.json'), 'w'))


def synthetic_pair(effects=8316, missiles=253):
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
    tmp = tempfile.mkdtemp(prefix='slashfx_test_')
    keep = (G.SPEC, G.SUMS, dict(G.NAMES), dict(G.OUT), G.IN_MD5)
    try:
        write_pack(os.path.join(tmp, 'pack'))
        G.NAMES.clear()
        G.NAMES.update({hashlib.sha256(n.encode()).hexdigest()[:12]: k for n, _kind, k in PACK})
        G.OUT.clear()
        G.SPEC, G.SUMS = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums')
        found, unknown = G.discover([os.path.join(tmp, 'pack')])
        ok([s.key for s in found] == ['steel_cleave', 'steel_crater', 'flame_burst'] and unknown == 1,
           'the pack index read by the digest of the names: %s, %d unknown' % ([s.key for s in found], unknown))
        dat, spr = synthetic_pair()
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r0'), [os.path.join(tmp, 'pack')], True)
        ok(rc == 1 and 'refused' in out, 'a pair that is not pair 100 by its md5 is refused')
        G.IN_MD5 = G.dat_md5(dat)
        o1 = os.path.join(tmp, 'o1')
        rc, out = quiet(G.build, dat, spr, o1, [os.path.join(tmp, 'pack')], True)
        ok(rc == 0 and 'live: 5 effects at 8317..8321, OK' in out, 'build and live: ' + out[-500:])
        ok('sl_flame_burst=no_art' in out, 'the empty impact is out')
        rows, outs = G.read_spec(), G.read_outs()
        ok([r['name'] for r in rows] == ['sl_steel_cleave_n', 'sl_steel_cleave_e', 'sl_steel_cleave_s', 'sl_steel_cleave_w',
                                        'sl_steel_crater'], 'table order: %s' % [r['name'] for r in rows])
        ok(outs and outs[0]['why'] == 'no_art' and not outs[0]['id'], 'the out row records its reason')
        crater = rows[-1]
        ok(G.durations(crater)[-2:] == [100, 50], 'the equal frames merged, the mark gets a blank end: %s' % crater['durs'])
        od, nd = Dat(dat), Dat(os.path.join(o1, 'Tibia.dat'))
        ok(len(nd.effects) == 8321 and len(nd.missiles) == 253, '5 effects appended, no missile')
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.effects[:8316], od.effects)),
           'the old effects are byte-identical')
        t = nd.effects[8316]
        ok((t.w, t.h) == (3, 3), 'a 3 x 3 effect')
        o2 = os.path.join(tmp, 'o2')
        rc, out = quiet(G.build, dat, spr, o2, [os.path.join(tmp, 'pack')], False)
        ok(rc == 0, 'the committed table matches a second build: ' + out[-300:])
        ok(open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read(), 'the same bytes twice')
        rc, out = quiet(G.live, dat, spr, pending_ok=True)
        ok(rc == 0 and 'pending' in out, 'live: a pair 100 is pending while windows-assets is older')
        rc, out = quiet(G.live, dat, spr, pending_ok=False)
        ok(rc == 1 and 'the pair has 8316 effects' in out, 'live: the input pair fails once pair 101 is due')
        lines = open(G.SUMS).read().splitlines()
        open(G.SUMS, 'w').write('\n'.join(['0' * 64 + lines[0][64:]] + lines[1:]) + '\n')
        rc, out = quiet(G.live, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=False)
        ok(rc == 1 and 'pixels differ from the sum' in out, 'live: a changed pixel is found')
        d2, s2 = synthetic_pair(8317)
        G.IN_MD5 = G.dat_md5(d2)
        rc, out = quiet(G.build, d2, s2, os.path.join(tmp, 'r1'), [os.path.join(tmp, 'pack')], False)
        ok(rc == 1 and 'refused' in out, 'refused: 8,317 effects')
    finally:
        G.SPEC, G.SUMS = keep[0], keep[1]
        G.NAMES.clear()
        G.NAMES.update(keep[2])
        G.OUT.clear()
        G.OUT.update(keep[3])
        G.IN_MD5 = keep[4]
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_server_files()
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        testskip.skip('numpy and Pillow', 'the art tests')
        print('gen_slash_fx_test: %d checks OK' % N[0])
        return 0
    test_cut_and_place()
    test_pair_step()
    print('gen_slash_fx_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
