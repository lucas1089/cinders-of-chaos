#!/usr/bin/env python3
"""Tests of gen_spellcraft4_fx.py (O1002): the committed table against the selection, the sums, ids file, tags, catalog, HD
keep rows and the wide missile fallback block (kept beside the O896 block); the table rules; the cut on synthetic sheets (a
64 px sheet halved, the body families moved onto our feet, the tile families not, the phase time, the dither mesh rule and its
named allow); the table step from two folders (the 64 px sheets beside the second readme), then the pair step on a synthetic
pair of 9,756 effects and 419 missiles (effects at 9757.., missiles at 420.., live, a changed pixel, the same bytes twice,
refusals, pending). No purchased art and no real pair: python3 -I client/tools/sprites/gen_spellcraft4_fx_test.py (numpy,
Pillow)."""
import csv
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
import gen_spellcraft4_fx as G  # noqa: E402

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
    sel = G.picks()
    ok(len(sel) == 288 and len(G.read_select()) == 500, 'the selection holds 288 picks of 500')
    ok(rows and G.table_errors(rows, outs, sel) == [], 'the committed table holds its rules: %s' % G.table_errors(rows, outs, sel)[:3])
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    ok(int(eff[0]['id']) == 9757 == G.FIRST, 'the first new effect is 9757, after effect 9756 of pair 121')
    ok(int(mis[0]['id']) == 420 == G.FIRST_MISSILE, 'the first projectile is missile 420, after missile 419 of pair 121')
    ok(G.read_total() == [len(eff), len(mis)], 'the total rows record the counts')
    ok(list(G.read_sums()) == [r['name'] for r in rows], 'one sum per row, in order')
    ok(quiet(G.check)[0] == 0, 'check passes on the repository')
    ok({r['eid'] for r in rows} | {o['eid'] for o in outs} == set(sel), 'every pick is a row or an out row')
    ok(all(sel[r['eid']]['size'] == r['size'] and sel[r['eid']]['src'] == r['src'] for r in rows),
       'the size and the sheet digest are the selection\'s')
    ok(len(mis) == sum(1 for p in sel.values() if p['family'] == 'projectiles'), 'every picked projectile is a missile')
    ok({r['cat'] for r in eff} >= {'aura', 'circle', 'tile', 'burst', 'area', 'impact', 'status', 'melee', 'cone', 'wave'},
       'every family is in')
    ok(all(r['ms'] == '100' for r in eff) and all(r['ms'] == '83' for r in mis), 'effects 100 ms a phase, missiles 83 ms')
    ok(all((r['mx'], r['my']) == ('-8', '-4') for r in eff if r['cat'] in G.BODY), 'the body families are on our feet')
    ok(any(r['size'] == '64' for r in rows), 'halved 64 px picks are in')
    for p in (G.SPEC, G.SUMS, G.LUA, G.CATALOG, G.SELECT, os.path.join(HERE, 'gen_spellcraft4_fx.py')):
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
    bad[0]['src'] = 'f' * 12
    ok(G.table_errors(bad, (), sel), 'src must be the selection\'s')
    bad = [dict(r) for r in eff[:3]]
    bad[0]['tag'] = 'holy' if bad[0]['element'] != 'holy' else 'ice'
    ok(G.table_errors(bad), 'the tag is any or the element of the colour scheme')
    bad = [dict(r) for r in eff[:3]]
    bad[0]['ms'] = '83'
    ok(G.table_errors(bad), 'an effect runs 100 ms a phase')
    body = [r for r in eff if r['cat'] in G.BODY][:1]
    ok(G.table_errors([dict(body[0], id=str(G.FIRST), mx='0', my='0')]), 'a body effect not on our feet is found')
    heads = [r for r in eff if r['dir']]
    ok(G.table_errors([dict(r, id=str(G.FIRST + i)) for i, r in enumerate(heads[:3])]), 'a heading set short of a heading')
    ok(G.table_errors([dict(mis[0], w='4')]), 'a missile is at most 3 tiles a side')
    ok(G.table_errors(list(reversed([eff[0], dict(mis[0])]))), 'the effects come before the missiles')
    ok(G.tag_of('fire', (20, 0.8, 120)) == 'fire' and G.tag_of('fire', (200, 0.8, 120)) == 'any', 'a hue that disagrees: any')
    ok(G.element_of({'kind': 'glacier_frost'}) == 'ice' and G.element_of({'kind': 'nothing'}) == '', 'the element of a scheme')


def test_server_files():
    rows = G.read_spec()
    for p, fn in ((G.LUA, G.lua_text), (G.TAGS, G.tags_text), (G.CATALOG, G.catalog_text), (G.HD_MAP, G.hd_text),
                  (G.WIDE, G.wide_text)):
        ok(open(p, encoding='utf-8', newline='').read() == fn(rows), os.path.basename(p) + ' is up to date')
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    ok('pair = 122, first = 9757, count = %d, missileFirst = 420, missileCount = %d' % (len(eff), len(mis)) in G.lua_text(rows),
       'pair, first and counts in the ids file')
    tags = G.tags_text(rows)
    ok('372,fire_nova,fire\n' in tags and ',sc3_' in tags, 'the other tag rows stay')
    ok('9757,%s,%s\n' % (eff[0]['name'], eff[0]['tag']) in tags and ',%s,' % mis[0]['name'] not in tags,
       'the effects are tagged, the missiles not (that file is by effect id)')
    hd = G.hd_text(rows)
    ok('missile,420,keep,' in hd and 'effect,9757,keep,' in hd and 'effect,8458,keep,' in hd,
       'HD effects keep the pixel art of the new ids; the O896 rows stay')
    wide = G.wide_text(rows)
    import gen_spellcraft3_fx as S3
    ok('\t[420] = %d,\n' % G.fallback(mis[0]) in wide and G.WIDE_BEGIN in wide and S3.WIDE_BEGIN in wide and '\t[256] = ' in wide,
       'the fallback rows in chaos_wide_missiles.lua, beside the O896 block')
    ok(S3.wide_text(S3.read_spec()) == open(G.WIDE, encoding='utf-8', newline='').read(), 'the O896 tool keeps this block')
    t = S3.replace_fallback_block('x\nC.FALLBACK = {}\ny\n', 'B', 'E', ['\t[1] = 2,'])
    ok(t == 'x\nC.FALLBACK = {\nB\n\t[1] = 2,\nE\n}\ny\n', 'a block into an empty table: %r' % t)
    ok(S3.replace_fallback_block(t, 'B', 'E', ['\t[3] = 4,']) == t.replace('[1] = 2', '[3] = 4'), 'a block replaced in place')
    sys.path.insert(0, os.path.join(G.ROOT, 'server', 'tools'))
    import client_pair
    ok(client_pair.PAIR_SPELLCRAFT4 == G.PAIR == 122, 'client_pair.PAIR_SPELLCRAFT4 is the pair of the step')
    ok(client_pair.PAIR_ASSETS < G.PAIR, 'pair 122 is not built yet (the owner waits for more changes)')
    ok(client_pair.PAIR_ASSETS_DAT_MD5 == G.IN_MD5 or client_pair.PAIR_ASSETS >= G.PAIR, 'the input is the pair 121 of windows-assets')
    door = open(os.path.join(G.ROOT, 'server', 'data', 'lib', 'chaos_spellcraft4_fx.lua')).read()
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
    f = [G.fix(blob(64, 64, 32, 32, r, soft=False))[0] for r in (0, 10, 10, 14, 18)]
    fr, durs, why = G.cut(f, G.EFFECT_MS, False)
    ok(not why and len(fr) == 3 and durs == [200, 100, 100], 'empty frames dropped, an equal frame merged: %s' % durs)
    mesh = np.zeros((64, 64, 4), np.uint8)
    mesh[::2, ::2] = (200, 50, 50, 255)
    mesh[1::2, 1::2] = (200, 50, 50, 255)
    ok(G.quality([mesh], 0, 'x') == 'mesh', 'a frame with a checker mesh is out')
    ok(G.quality([mesh], 0, sorted(G.MESH_ALLOW)[0]) == '', 'a named allow keeps it')
    ok(G.quality([G.S.quant(blob(64, 64, 32, 32, 20))], 0, 'x') == '', 'a quantised glow is no mesh')
    ok(G.quality([G.S.quant(blob(64, 64, 32, 32, 20))], G.EDGE_RUN, 'x') == 'clipped', 'art cut by the pack frame is out')
    h = G.halve(blob(128, 128, 64, 64, 40, soft=False))
    ok(h.shape == (64, 64, 4) and set(np.unique(h[..., 3]).tolist()) <= {0, 255}, 'a 64 px frame halved, hard alpha')


# ----------------------------------------------------------------------------------------------------- table and pair step
# (eid, family, loop, kind, size)
SET = [('ember_mantle', 'auras', True, 'solar_flame', '32'), ('frost_garland', 'auras', True, 'glacier_frost', '64'),
       ('ash_pop', 'tile_blasts', False, 'ash_soot', '32'), ('steel_sweep', 'melee', False, 'silver_steel', '32'),
       ('tide_wave', 'waves_cones', False, 'abyssal_tide', '32'), ('flame_comet', 'projectiles', True, 'solar_flame', '32'),
       ('unpicked_bell', 'auras', True, 'holy_gilded', '32')]


def frames_of(eid, fam, fw, n, row, scale):
    import numpy as np
    out = []
    for i in range(n):
        c = fw / 2
        if fam == 'projectiles':
            a = blob(fw, fw, c + 4 * scale * (row % 3 - 1), c + 4 * scale * (row // 3 - 1), (6 + i % 4) * scale, (255, 120, 20), False)
        elif fam in ('melee', 'waves_cones'):
            a = blob(fw, fw, c + 10 * scale * ((row % 4) - 1.5), c + 4 * scale, (6 + 3 * i) * scale, (40, 90, 230), False) \
                if i < n - 1 else np.zeros((fw, fw, 4), np.uint8)
        elif fam == 'tile_blasts':
            a = blob(fw, fw, c, c, (4 + 2 * i) * scale, (90, 90, 90)) if i < n - 1 else np.zeros((fw, fw, 4), np.uint8)
        else:
            a = blob(fw, fw, c, c, (18 + i % 4) * scale, (70, 150, 255) if 'frost' in eid else (255, 110, 20))
        out.append(a)
    return out


def write_set(root1, root2):
    """the 32 px sheets and the metadata in root1, the 64 px sheets beside a readme in root2 (as the set ships)"""
    import numpy as np
    from PIL import Image
    effects, sel = [], []
    for eid, fam, loop, kind, size in SET:
        n = 8
        nrow = 8 if fam in ('melee', 'projectiles', 'waves_cones') else 1
        variants = {}
        for sz, root in (('32', root1), ('64', root2)):
            scale = 1 if sz == '32' else 2
            fw = (32 if fam in ('projectiles', 'tile_blasts') else 96) * scale
            rel = 'oblique/%spx/%s/%s.png' % (sz, fam, eid)
            os.makedirs(os.path.join(root, os.path.dirname(rel)), exist_ok=True)
            sheet = np.concatenate([np.concatenate(frames_of(eid, fam, fw, n, r, scale), 1) for r in range(nrow)], 0)
            Image.fromarray(sheet).save(os.path.join(root, rel))
            anc = [0, 0] if fw == 32 * scale else [1, 1]
            variants['oblique/' + sz] = dict(frame_w=fw, frame_h=fw, tile=32 * scale, anchor_tile=anc, rows=nrow, columns=n,
                                             files=dict(all=rel))
        e = dict(id=eid, name=eid, category=fam, loop=loop, fps=14, frames=n, kind=kind, standin=fam != 'projectiles',
                 directions=['E', 'SE', 'S', 'SW', 'W', 'NW', 'N', 'NE'] if nrow == 8 else None, variants=variants)
        if fam == 'waves_cones':
            e['footprint'] = {'anchor': 'caster', 'shape': 'wave'}
        effects.append(e)
        sheet_path = os.path.join(root1 if size == '32' else root2, variants['oblique/' + size]['files']['all'])
        sel.append(dict(pick='reject' if eid.startswith('unpicked') else 'use', id=eid, family=fam, size=size,
                        src=G.S.sha12(sheet_path)))
    json.dump(dict(projections=['oblique'], tile_sizes=[32, 64], effects=effects), open(os.path.join(root1, 'metadata.json'), 'w'))
    open(os.path.join(root2, 'README.md'), 'w').write('readme\n')
    return sel


def synthetic_pair(effects=9756, missiles=419):
    import numpy as np
    import import_art_things as iat
    import check_pair_test as T
    recs = [iat.encode_sprite(np.full((32, 32, 4), 200, np.uint8)), iat.encode_sprite(np.full((32, 32, 4), 90, np.uint8))]
    items = [T.entry(bytes([17]), [T.group([1])])]
    effs = [T.entry(b'', [T.group([2])]) for _ in range(effects)]
    miss = [T.entry(b'', [T.group([1] * 9, px=3, py=3)]) for _ in range(missiles)]
    outfits = [T.entry(b'', [T.group([1] * 4, px=4, gtype=0)], outfit=True)]
    return T.Case().pair(recs, items, outfits, effs, miss)


def test_steps():
    from datspr import Dat
    tmp = tempfile.mkdtemp(prefix='sc4fx_test_')
    keep = (G.SPEC, G.SUMS, G.SELECT, G.META_SHA, G.IN_MD5)
    try:
        s1, s2 = os.path.join(tmp, 'x1'), os.path.join(tmp, 'x2')
        sel = write_set(s1, s2)
        G.META_SHA = G.S.set_sha(json.load(open(os.path.join(s1, 'metadata.json'))))
        G.SPEC, G.SUMS, G.SELECT = os.path.join(tmp, 't.csv'), os.path.join(tmp, 't.sums'), os.path.join(tmp, 'sel.csv')
        with open(G.SELECT, 'w', newline='') as fh:
            w = csv.DictWriter(fh, ['pick', 'id', 'family', 'size', 'src'], lineterminator='\n')
            w.writeheader()
            w.writerows(sel)
        found, missing = G.discover([s1, s2], G.picks())
        ok([s.eid for s in found] == ['ember_mantle', 'frost_garland', 'ash_pop', 'steel_sweep', 'tide_wave', 'flame_comet']
           and not missing, 'the picks read by the metadata, by family, then the missiles: %s' % [s.eid for s in found])
        ok(found[1].size == '64' and found[1].path.startswith(s2), 'a 64 px pick reads the sheet of the second folder')
        rc, out = quiet(G.table, [s1, s2], True, 1)
        ok(rc == 0 and 'effects 19 (9757..9775), missiles 1 (420..420), out 0' in out, 'table: ' + out[-600:])
        rows = {r['name']: r for r in G.read_spec()}
        ok(rows['sc4_ember_mantle']['mx'] == '-8' and rows['sc4_ember_mantle']['my'] == '-4', 'an aura moved onto our feet')
        ok(rows['sc4_ash_pop']['mx'] == '0' and rows['sc4_tide_wave_e']['mx'] == '0', 'a tile blast and a wave keep their place')
        ok(rows['sc4_tide_wave_n']['cat'] == 'wave' and rows['sc4_steel_sweep_nw']['dir'] == 'nw', 'heading sets of 8')
        ok(rows['sc4_frost_garland']['size'] == '64' and rows['sc4_frost_garland']['tag'] == 'ice', 'the halved pick, tagged ice')
        ok(rows['sc4_ember_mantle']['tag'] == 'fire', 'a fire aura tagged fire')
        ok(rows['sc4_ash_pop']['durs'].endswith(';100') or rows['sc4_ash_pop']['durs'] == '', 'a one-shot at 100 ms')
        ok(rows['sc4_flame_comet']['ms'] == '83', 'a missile at 83 ms')
        ok('unpicked' not in open(G.SPEC).read(), 'a reject of the selection is not cut')
        rc, out = quiet(G.table, [s1, s2], False, 1)
        ok(rc == 0, 'the sheets give the written table again: ' + out[-300:])
        dat, spr = synthetic_pair()
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r0'), [s1, s2], 1)
        ok(rc == 1 and 'refused' in out, 'a pair that is not pair 121 by its md5 is refused')
        G.IN_MD5 = G.dat_md5(dat)
        o1 = os.path.join(tmp, 'o1')
        rc, out = quiet(G.build, dat, spr, o1, [s1, s2], 1)
        ok(rc == 0 and 'live: 19 effects at 9757..9775, 1 missiles at 420..420, OK' in out, 'build and live: ' + out[-800:])
        nd, od = Dat(os.path.join(o1, 'Tibia.dat')), Dat(dat)
        ok(len(nd.effects) == 9775 and len(nd.missiles) == 420, '19 effects and 1 missile appended: %d %d' % (
            len(nd.effects), len(nd.missiles)))
        ok(any(nd.missiles[419].sprites) and (nd.missiles[419].px, nd.missiles[419].py) == (3, 3),
           'missile 420 draws, in 3 x 3 direction patterns')
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.effects[:9756], od.effects)),
           'the old effects are byte-identical')
        o2 = os.path.join(tmp, 'o2')
        rc, out = quiet(G.build, dat, spr, o2, [s1, s2], 1)
        ok(rc == 0 and open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read(),
           'the same bytes twice')
        rc, out = quiet(G.live, dat, spr, pending_ok=True)
        ok(rc == 0 and 'pending' in out, 'live: a pair 121 is pending while windows-assets is older')
        rc, out = quiet(G.live, dat, spr, pending_ok=False)
        ok(rc == 1 and 'the pair has 9756 effects' in out, 'live: the input pair fails once pair 122 is due')
        lines = open(G.SUMS).read().splitlines()
        open(G.SUMS, 'w').write('\n'.join(lines[:-1] + ['0' * 64 + lines[-1][64:]]) + '\n')
        rc, out = quiet(G.live, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=False)
        ok(rc == 1 and 'sc4_flame_comet: pixels differ from the sum' in out, 'live: a changed missile pixel is found')
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'o3'), [s1, s2], 1)
        ok(rc == 1 and 'do not give the committed' in out, 'build refuses when the sheets do not give the table')
        d2, s2p = synthetic_pair(9757)
        G.IN_MD5 = G.dat_md5(d2)
        rc, out = quiet(G.build, d2, s2p, os.path.join(tmp, 'r1'), [s1, s2], 1)
        ok(rc == 1 and 'refused' in out, 'refused: 9,757 effects')
    finally:
        G.SPEC, G.SUMS, G.SELECT, G.META_SHA, G.IN_MD5 = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_server_files()
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        testskip.skip('numpy and Pillow', 'the art tests')
        print('gen_spellcraft4_fx_test: %d checks OK' % N[0])
        return 0
    test_cut()
    test_steps()
    print('gen_spellcraft4_fx_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
