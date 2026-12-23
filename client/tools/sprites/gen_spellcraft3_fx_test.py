#!/usr/bin/env python3
"""Tests of gen_spellcraft3_fx.py (O896): the committed table, sums, ids file, tags, catalog, HD keep rows and wide missile
fallbacks; the cut (alpha 0 / 144 / 255, lone pixels, empty frames dropped, equal frames merged with their time, the blank
end of a one-shot, a loop cut to close); a tile-sized floor is not `clipped`; the table rules; the pair step on a synthetic
set and a synthetic pair of 8,457 effects and 253 missiles (effects appended at 8458.., missiles 254 and 255 blank and the
projectiles at 256.., live, a changed pixel, the same bytes twice, refusals, pending). No purchased art and no real pair:
python3 -I client/tools/sprites/gen_spellcraft3_fx_test.py (numpy, Pillow)."""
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
import gen_spellcraft3_fx as G  # noqa: E402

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
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    ok(int(eff[0]['id']) == 8458 == G.FIRST, 'the first new effect is 8458, after effect 8457 of pair 105')
    ok(int(mis[0]['id']) == 256 == G.FIRST_MISSILE, 'the first projectile is missile 256')
    ok(G.read_total() == [len(eff), len(mis)], 'the total rows record the counts')
    ok(list(G.read_sums()) == [r['name'] for r in rows], 'one sum per row, in order')
    ok(quiet(G.check)[0] == 0, 'check passes on the repository')
    ok(len({r['eid'] for r in rows}) + len(outs) == 500, 'every pack effect is a row or an out row')
    ok(all(o['why'] and not o['id'] for o in outs), 'out rows have a reason and no id')
    ok({r['cat'] for r in eff} == set(G.CATS.values()) - {'missile'}, 'every effect category is in')
    ok(any(r['dir'] for r in eff), 'directional effects are in')
    floors = [r for r in eff if r['eid'].endswith('_floor')]
    ok(floors, 'the seamless floors are in (tile-sized art, no edge rule)')
    for p in (G.SPEC, G.SUMS, G.LUA, G.CATALOG, os.path.join(HERE, 'gen_spellcraft3_fx.py')):
        ok(not G.names_pack(open(p, encoding='utf-8').read()), 'no pack name in ' + os.path.basename(p))
    for p in (G.SPEC, G.SUMS, G.LUA, G.CATALOG):
        ok('.png' not in open(p).read().lower(), 'no picture file name in ' + os.path.basename(p))
    bad = [dict(r) for r in eff[:3]]
    bad[1]['id'] = '9'
    ok(G.table_errors(bad), 'a hole in the ids is found')
    bad = [dict(r) for r in eff[:3]]
    bad[0]['src'] = 'sheet.png'
    ok(G.table_errors(bad), 'src must be 12 hex')
    bad = [dict(r) for r in eff[:3]]
    bad[0]['tag'] = 'holy' if bad[0]['element'] != 'holy' else 'ice'
    ok(G.table_errors(bad), 'the tag is any or the element of the name')
    heads = [r for r in eff if r['dir']]
    ok(G.table_errors([dict(r, id=str(G.FIRST + i)) for i, r in enumerate(heads[:3])]), 'a heading set short of a heading')
    big = dict(mis[0], w='4')
    ok(G.table_errors([big]), 'a missile is at most 3 tiles a side')
    ok(G.table_errors(list(reversed([eff[0], dict(mis[0])]))), 'the effects come before the missiles')
    ok(G.name_element('flame_aureole') == 'fire' and G.name_element('tide_gyre') == 'ice' and G.name_element('orbit') == '',
       'the element of the name')
    ok(G.tag_of('fire', (20, 0.8, 120)) == 'fire' and G.tag_of('fire', (200, 0.8, 120)) == 'any', 'a hue that disagrees: any')


def test_server_files():
    rows = G.read_spec()
    for p, fn in ((G.LUA, G.lua_text), (G.TAGS, G.tags_text), (G.CATALOG, G.catalog_text), (G.HD_MAP, G.hd_text),
                  (G.WIDE, G.wide_text)):
        ok(open(p, encoding='utf-8', newline='').read() == fn(rows), os.path.basename(p) + ' is up to date')
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    ok('pair = 106, first = 8458, count = %d, missileFirst = 256, missileCount = %d' % (len(eff), len(mis)) in G.lua_text(rows),
       'pair, first and counts in the ids file')
    tags = G.tags_text(rows)
    ok('372,fire_nova,fire\n' in tags, 'the other tag rows stay')
    ok('8458,%s,%s\n' % (eff[0]['name'], eff[0]['tag']) in tags and ',%s,' % mis[0]['name'] not in tags,
       'the effects are tagged, the missiles not (that file is by effect id)')
    hd = G.hd_text(rows)
    ok('missile,256,keep,' in hd and 'effect,8458,keep,' in hd, 'HD effects keep the pixel art of the new ids')
    wide = G.wide_text(rows)
    ok('\t[256] = %d,\n' % G.fallback(mis[0]) in wide and G.WIDE_BEGIN in wide, 'the fallback rows in chaos_wide_missiles.lua')
    ok(all(v not in (0, 254) and 1 <= v <= 255 for v in G.FALLBACK_BY_TAG.values()), 'every fallback is a one-byte missile')
    sys.path.insert(0, os.path.join(G.ROOT, 'server', 'tools'))
    import client_pair
    ok(client_pair.PAIR_SPELLCRAFT3 == G.PAIR == 106, 'client_pair.PAIR_SPELLCRAFT3 is the pair of the step')
    ok(client_pair.PAIR_MISSILE_U16 <= G.PAIR, 'the pair carries 16-bit missiles')
    door = open(os.path.join(G.ROOT, 'server', 'data', 'lib', 'chaos_spellcraft3_fx.lua')).read()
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


def test_cut():
    import numpy as np
    q = G.quant(blob(64, 64, 32, 32, 20))
    lv = set(np.unique(q[..., 3]).tolist())
    ok(lv == {0, G.GLOW, 255}, 'alpha quantised to 0 / 144 / 255: %s' % lv)
    ok(not q[q[..., 3] == 0][:, :3].any(), 'a clear pixel has no colour')
    lone = np.zeros((64, 64, 4), np.uint8)
    lone[10, 10] = lone[30:34, 30:34] = (200, 50, 50, 255)
    got, ni = G.fix(lone)
    ok(ni == 1 and got[10, 10, 3] == 0 and got[31, 31, 3] == 255, 'a lone pixel goes, a block stays')
    f = [G.fix(blob(64, 64, 32, 32, r, soft=False))[0] for r in (0, 10, 10, 14, 18)]
    fr, durs, why = G.cut(f, 83, False)
    ok(not why and len(fr) == 3 and durs == [166, 83, 83], 'empty frames dropped, an equal frame merged: %s' % durs)
    ok(G.cut([np.zeros((64, 64, 4), np.uint8)] * 3, 83, False)[2] == 'no_art', 'no art')
    loop = [G.fix(blob(64, 64, 32, 32, r, soft=False))[0] for r in (8, 9, 10, 11, 12, 13, 14, 26)]
    fr, durs, why = G.cut(loop, 83, True)
    ok(not why and len(fr) < len(loop), 'a loop with a jump back is cut to close: %d frames' % len(fr))
    mesh = np.zeros((64, 64, 4), np.uint8)
    mesh[::2, ::2] = (200, 50, 50, 255)
    mesh[1::2, 1::2] = (200, 50, 50, 255)
    ok(G.quality([mesh, mesh], 0) == 'mesh', 'a checker mesh is out')
    ok(G.quality([G.quant(blob(64, 64, 32, 32, 20))], 0) == '', 'a quantised glow is no mesh')
    ok(G.quality([G.quant(blob(64, 64, 32, 32, 20))], G.EDGE_RUN) == 'clipped', 'art cut by the pack frame is out')
    ok(G.quality([G.quant(blob(64, 64, 32, 32, 20))], -1) == '', 'tile-sized art has no edge rule')


# ----------------------------------------------------------------------------------------------------- pair step
SET = [('flame_aureole', 'auras', True, None), ('frost_floor', 'fields', True, 'seamless'),
       ('steel_sweep', 'melee', False, None), ('void_crater', 'impacts', False, None),
       ('flame_comet', 'projectiles', True, None)]


def frames_of(eid, cat, fw, n, row):
    import numpy as np
    out = []
    for i in range(n):
        if cat == 'fields':
            a = np.zeros((32, 32, 4), np.uint8)
            a[:, :] = (60 + 10 * (i % 4), 120, 220, 255)
        elif cat == 'projectiles':
            a = blob(fw, fw, fw / 2 + 4 * (row % 3 - 1), fw / 2 + 4 * (row // 3 - 1), 6 + (i % 4), (255, 120, 20), soft=False)
        elif cat == 'melee':
            a = blob(fw, fw, fw / 2 + 10 * ((row % 4) - 1.5), fw / 2 + 4, 6 + 3 * i, (230, 230, 240), soft=False) if i < n - 1 \
                else np.zeros((fw, fw, 4), np.uint8)
        elif cat == 'impacts':
            a = blob(fw, fw, fw / 2, fw / 2, 4 + 4 * i, (120, 40, 200)) if i < n - 1 else np.zeros((fw, fw, 4), np.uint8)
        else:
            a = blob(fw, fw, fw / 2, fw / 2, 18 + (i % 4), (255, 110, 20))
        out.append(a)
    return out


def write_set(root):
    import numpy as np
    from PIL import Image
    effects = []
    for eid, cat, loop, tiling in SET:
        fw = 32 if cat == 'fields' else 96
        n = 8
        nrow = 8 if cat in ('melee', 'projectiles') else 1
        rel = 'oblique/32px/%s/%s.png' % (cat, eid)
        os.makedirs(os.path.join(root, os.path.dirname(rel)), exist_ok=True)
        sheet = np.concatenate([np.concatenate(frames_of(eid, cat, fw, n, r), 1) for r in range(nrow)], 0)
        Image.fromarray(sheet).save(os.path.join(root, rel))
        anc = [0, 0] if cat == 'fields' else [1, 1]
        e = dict(id=eid, name=eid, category=cat, loop=loop, fps=12, frames=n, layers=['all'], standin=False,
                 directions=['E', 'SE', 'S', 'SW', 'W', 'NW', 'N', 'NE'] if nrow == 8 else None,
                 variants={'oblique/32': dict(frame_w=fw, frame_h=fw, tile=32, anchor_tile=anc, rows=nrow, columns=n,
                                              files=dict(all=rel))})
        if tiling:
            e['tiling'] = tiling
        effects.append(e)
    json.dump(dict(projections=['oblique'], tile_sizes=[32], effects=effects), open(os.path.join(root, 'metadata.json'), 'w'))


def synthetic_pair(effects=8457, missiles=253):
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
    tmp = tempfile.mkdtemp(prefix='sc3fx_test_')
    keep = (G.SPEC, G.SUMS, G.META_SHA, G.IN_MD5)
    try:
        src = os.path.join(tmp, 'set')
        write_set(src)
        G.META_SHA = G.set_sha(json.load(open(os.path.join(src, 'metadata.json'))))
        G.SPEC, G.SUMS = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums')
        found, missing = G.discover([src])
        ok([s.eid for s in found] == ['flame_aureole', 'frost_floor', 'void_crater', 'steel_sweep', 'flame_comet'] and not missing,
           'the set read by its metadata, effects by category, then the missiles: %s' % [s.eid for s in found])
        dat, spr = synthetic_pair()
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r0'), [src], True, 1)
        ok(rc == 1 and 'refused' in out, 'a pair that is not pair 105 by its md5 is refused')
        G.IN_MD5 = G.dat_md5(dat)
        o1 = os.path.join(tmp, 'o1')
        rc, out = quiet(G.build, dat, spr, o1, [src], True, 1)
        ok(rc == 0 and 'live: 11 effects at 8458..8468, 1 missiles at 256..256, OK' in out, 'build and live: ' + out[-800:])
        rows = G.read_spec()
        names = [r['name'] for r in rows]
        ok(names[:3] == ['sc3_flame_aureole', 'sc3_frost_floor', 'sc3_void_crater'] and names[3] == 'sc3_steel_sweep_n'
           and names[-1] == 'sc3_flame_comet', 'table order: %s' % names)
        floor = rows[1]
        ok((floor['w'], floor['h']) == ('1', '1'), 'the seamless floor stays one tile')
        crater = rows[2]
        ok(not crater['loop'] == '1', 'the impact is a one-shot')
        nd, od = Dat(os.path.join(o1, 'Tibia.dat')), Dat(dat)
        ok(len(nd.effects) == 8468 and len(nd.missiles) == 256, '11 effects and 3 missiles appended: %d %d' % (
            len(nd.effects), len(nd.missiles)))
        ok(not any(nd.missiles[253].sprites) and not any(nd.missiles[254].sprites), 'missiles 254 and 255 are blank')
        ok(any(nd.missiles[255].sprites) and (nd.missiles[255].px, nd.missiles[255].py) == (3, 3),
           'missile 256 draws, in 3 x 3 direction patterns')
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.effects[:8457], od.effects)),
           'the old effects are byte-identical')
        o2 = os.path.join(tmp, 'o2')
        rc, out = quiet(G.build, dat, spr, o2, [src], False, 1)
        ok(rc == 0, 'the committed table matches a second build: ' + out[-300:])
        ok(open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read(),
           'the same bytes twice')
        rc, out = quiet(G.live, dat, spr, pending_ok=True)
        ok(rc == 0 and 'pending' in out, 'live: a pair 105 is pending while windows-assets is older')
        rc, out = quiet(G.live, dat, spr, pending_ok=False)
        ok(rc == 1 and 'the pair has 8457 effects' in out, 'live: the input pair fails once pair 106 is due')
        lines = open(G.SUMS).read().splitlines()
        open(G.SUMS, 'w').write('\n'.join(lines[:-1] + ['0' * 64 + lines[-1][64:]]) + '\n')
        rc, out = quiet(G.live, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=False)
        ok(rc == 1 and 'sc3_flame_comet: pixels differ from the sum' in out, 'live: a changed missile pixel is found')
        d2, s2 = synthetic_pair(8458)
        G.IN_MD5 = G.dat_md5(d2)
        rc, out = quiet(G.build, d2, s2, os.path.join(tmp, 'r1'), [src], False, 1)
        ok(rc == 1 and 'refused' in out, 'refused: 8,458 effects')
    finally:
        G.SPEC, G.SUMS, G.META_SHA, G.IN_MD5 = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_server_files()
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        testskip.skip('numpy and Pillow', 'the art tests')
        print('gen_spellcraft3_fx_test: %d checks OK' % N[0])
        return 0
    test_cut()
    test_pair_step()
    print('gen_spellcraft3_fx_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
