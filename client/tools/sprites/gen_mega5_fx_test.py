#!/usr/bin/env python3
"""Tests of gen_mega5_fx.py (O1060): the committed table against the plan, the sums, the pair 121 missile sums, the ids file,
tags and HD rows (the in-place missiles' old rows replaced); the table rules; the cut on synthetic sheets (a sequence of three
sheets on one canvas, a hold, a loop played twice, the body foot shift, the mesh allow of the thin shafts); the table step on a
synthetic set, then the pair step on a synthetic pair of 10,437 effects and 446 missiles (effects at 10438.., missiles 2, 14
and 3 rebuilt in place, every other entry byte for byte, live, a changed pixel, the same bytes twice, refusals, pending). No
purchased art and no real pair: python3 -I client/tools/sprites/gen_mega5_fx_test.py (numpy, Pillow)."""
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
import gen_mega5_fx as G  # noqa: E402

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
    ok(G.table_errors(rows) == [], 'the committed table holds its rules: %s' % G.table_errors(rows)[:3])
    ok([r['name'] for r in rows] == [p.name for p in G.plan()], 'the table is the plan')
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    ok([int(r['id']) for r in eff] == list(range(10438, 10443)), 'five effects 10438..10442, after the Vol. 4 step')
    ok(sorted(r['id'] for r in mis) == ['14', '2', '3'], 'the missiles 2, 14 and 3 in place, not 24, 50 or 54')
    ok({r['target'] for r in eff} == {'nsf_necromancer_plague_pit', 'nsf_necromancer_eternal_winter', 'nsf_thief_caltrops',
                                      'nsf_thief_serpent', 'nsf_thief_footsteps'}, 'the five approved spells')
    ok(list(G.read_sums()) == [r['name'] for r in rows], 'one sum per row, in order')
    ok(sorted(G.read_old()) == ['missile:14', 'missile:2', 'missile:3'], 'the pair 121 sums of the three missiles')
    ok(quiet(G.check)[0] == 0, 'check passes on the repository')
    ok(all(r['ms'] == '100' for r in eff) and all(r['ms'] == '83' for r in mis), 'effects 100 ms a phase, missiles 83 ms')
    ok(all((r['mx'], r['my']) == ('-8', '-4') for r in eff if r['cat'] in G.BODY), 'the stealth smoke is on our feet')
    for p in (G.SPEC, G.SUMS, G.OLD_SUMS, G.LUA, os.path.join(HERE, 'gen_mega5_fx.py')):
        ok(not G.names_pack(open(p, encoding='utf-8').read()), 'no pack name in ' + os.path.basename(p))
    for p in (G.SPEC, G.SUMS, G.OLD_SUMS, G.LUA):
        ok('.png' not in open(p).read().lower(), 'no picture file name in ' + os.path.basename(p))
    bad = [dict(r) for r in rows]
    bad[1]['id'] = '9'
    ok(G.table_errors(bad), 'a hole in the ids is found')
    bad = [dict(r) for r in rows]
    bad[0]['src'] = 'sheet.png'
    ok(G.table_errors(bad), 'src is 12 hex a sheet')
    bad = [dict(r) for r in rows]
    bad[5]['id'] = bad[5]['target'] = '24'
    ok(G.table_errors(bad), 'a missile other than the plan\'s')
    bad = [dict(r) for r in rows]
    bad[2]['durs'] = ''
    ok(G.table_errors(bad), 'a held effect that ends before its hold')
    bad = [dict(r) for r in rows]
    bad[4]['mx'] = '0'
    ok(G.table_errors(bad), 'a body effect not on our feet')
    bad = [dict(r) for r in rows]
    bad[0]['tag'] = 'fire'
    ok(G.table_errors(bad), 'the tag is any or the plan\'s element')
    ok(G.table_errors(rows[:-1]), 'a planned row missing')


def test_server_files():
    rows = G.read_spec()
    for p, fn in ((G.LUA, G.lua_text), (G.TAGS, G.tags_text), (G.HD_MAP, G.hd_text)):
        ok(open(p, encoding='utf-8', newline='').read() == fn(rows), os.path.basename(p) + ' is up to date')
    lua = G.lua_text(rows)
    ok('pair = 122, first = 10438, count = 5,' in lua, 'pair, first and count in the ids file')
    ok('nsf_thief_caltrops = {id = 10440, dx = 1, dy = 1, ms = 5100, el = "physical", fx = "m5_wpn_caltrops_scatter", once = true, '
       'centre = true},' in lua, 'the caltrops: once, at the centre, held for the five pulses')
    ok('fx = "m5_surf_poison", once = true, centre = true},' in lua, 'the poison pool: once, one pool at the centre')
    ok('m5_wpn_crossbow_bolt = {id = 2, dx = 1, dy = 1,' in lua and 'stock = "CONST_ANI_POWERBOLT"' in lua, 'the stock missiles')
    hd = G.hd_text(rows).splitlines()
    for m in ('2', '3', '14'):
        mine = [l for l in hd if l.startswith('missile,%s,' % m)]
        ok(len(mine) == 1 and G.HD_REASON in mine[0], 'one HD row for missile %s, ours' % m)
    ok(any(l.startswith('missile,24,dark_orb_loop,') for l in hd), 'missile 24 keeps its row')
    ok(any(l.startswith('effect,10437,keep,') for l in hd) and any(l.startswith('effect,10442,keep,') for l in hd),
       'the Vol. 4 rows stay beside ours')
    tags = G.tags_text(rows)
    ok('10438,m5_surf_poison,' in tags and ',sc4_' in tags and ',m5_wpn_crossbow_bolt,' not in tags, 'the effects are tagged, the missiles not')
    sys.path.insert(0, os.path.join(G.ROOT, 'server', 'tools'))
    import client_pair
    ok(client_pair.PAIR_MEGA5 == G.PAIR == 122, 'client_pair.PAIR_MEGA5 is the pair of the step')
    ok(client_pair.PAIR_ASSETS >= G.PAIR, 'pair 122 is built (inside pair 123)')
    ok(client_pair.PAIR_ASSETS_DAT_MD5 == G.PAIR121_MD5 or client_pair.PAIR_ASSETS >= G.PAIR, 'the old sums are of pair 121')
    door = open(os.path.join(G.ROOT, 'server', 'data', 'lib', 'chaos_mega5_fx.lua')).read()
    ok('C.PAIR = %d\n' % G.PAIR in door, 'the server door gates on the same pair')
    import gen_spellcraft4_fx as G4
    ok(G4.FIRST + len([r for r in G4.read_spec() if r['kind'] == 'effect']) == G.FIRST, 'the first id follows the Vol. 4 step')
    ok(G4.FIRST_MISSILE + len([r for r in G4.read_spec() if r['kind'] == 'missile']) - 1 == G.NEED_MISSILES,
       'the input missiles end where the Vol. 4 step ends')


def blob(fw, fh, cx, cy, r, rgb=(80, 200, 60), soft=False):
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
    a = [blob(64, 64, 48, 48, 6)] * 2
    b = [blob(32, 32, 16, 16, 7)]
    out, anchor = G.on_one_canvas([(a, (32, 32)), (b, (0, 0))])
    ok(anchor == (32, 32) and out[0].shape == (64, 64, 4), 'one canvas, the larger anchor')
    ok(np.array_equal(out[2][32:, 32:], b[0]) and not out[2][:32].any(), 'a one-tile sheet sits on the anchor tile')
    mesh = np.zeros((96, 96, 4), np.uint8)
    for i in range(30):
        mesh[20 + i, 20 + i] = (200, 200, 200, 255)
        mesh[21 + i, 20 + i] = (200, 200, 200, 255)
    checker = np.zeros((64, 64, 4), np.uint8)
    checker[::2, ::2] = (200, 50, 50, 255)
    checker[1::2, 1::2] = (200, 50, 50, 255)
    ok(G.quality([checker], 0) == 'mesh', 'a checker mesh is out')
    ok(G.quality([checker], 0, ('wpn_crossbow_bolt',)) == '', 'a named thin shaft is let through')
    ok(G.quality([checker], 0, ('wpn_crossbow_bolt', 'surf_poison_idle')) == 'mesh', 'only when every sheet is named')
    ok(G.quality([blob(64, 64, 32, 32, 20)], G.EDGE_RUN) == 'clipped', 'art cut by the frame is out')


# ----------------------------------------------------------------------------------------------------- table and pair step
# the sheets the plan reads: (family, frame size, anchor tile, frames, loop, directional, tiling)
SHEETS = {
    'surf_poison_spread': ('surfaces', 64, [1, 1], 6, False, False, None),
    'surf_poison_idle': ('surfaces', 32, [0, 0], 6, True, False, 'seamless'),
    'surf_poison_fade': ('surfaces', 32, [0, 0], 5, False, False, None),
    'surf_frost_spread': ('surfaces', 32, [0, 0], 6, False, False, None),
    'wpn_caltrops_scatter': ('weapons', 96, [1, 1], 8, False, False, None),
    'boom_gasbomb': ('explosions', 96, [1, 1], 8, False, False, None),
    'tf_stealth_crouch': ('transform', 64, [0, 0], 8, True, False, None),
    'wpn_crossbow_bolt': ('weapons', 96, [1, 1], 8, True, True, None),
    'wpn_ballista_bolt': ('weapons', 96, [1, 1], 8, True, True, None),
    'wpn_arrow_plain': ('weapons', 96, [1, 1], 8, True, True, None),
    'unpicked_lantern': ('light', 32, [0, 0], 4, True, False, None),
}


def frames_of(eid, fw, n, row, anchor):
    import numpy as np
    ax, ay = anchor[0] * 32 + 16, anchor[1] * 32 + 16
    out = []
    for i in range(n):
        if eid.startswith('wpn_') and 'caltrops' not in eid:
            out.append(blob(fw, fw, ax + 4 * (row % 3 - 1), ay + 4 * (row // 3 - 1), 4 + i % 4, (200, 190, 170)))
        elif eid == 'surf_poison_idle':
            out.append(blob(fw, fw, 16, 16, 8 + i % 3))
        elif eid.endswith('_fade'):
            out.append(blob(fw, fw, 16, 16, 9 - i) if i < n - 1 else np.zeros((fw, fw, 4), np.uint8))
        elif eid == 'tf_stealth_crouch':
            out.append(blob(fw, fw, 24, 24, 9 + i % 4, (90, 60, 140)))
        elif eid == 'surf_poison_spread':
            out.append(blob(fw, fw, ax, ay, 3 + i))
        elif eid == 'surf_frost_spread':
            out.append(blob(fw, fw, 16, 16, 3 + 2 * i, (150, 200, 255)))
        else:
            out.append(blob(fw, fw, ax, ay, 3 + 2 * i))
    return out


def write_set(root, projection='oblique'):
    import numpy as np
    from PIL import Image
    effects = []
    for eid, (fam, fw, anc, n, loop, directional, tiling) in sorted(SHEETS.items()):
        nrow = 8 if directional else 1
        rel = '%s/32px/%s/%s.png' % (projection, fam, eid)
        os.makedirs(os.path.join(root, os.path.dirname(rel)), exist_ok=True)
        sheet = np.concatenate([np.concatenate(frames_of(eid, fw, n, r, anc), 1) for r in range(nrow)], 0)
        Image.fromarray(sheet).save(os.path.join(root, rel))
        e = dict(id=eid, name=eid, category=fam, loop=loop, fps=12, frames=n, directions=['E', 'SE', 'S', 'SW', 'W', 'NW', 'N',
                 'NE'] if directional else None, variants={projection + '/32': dict(frame_w=fw, frame_h=fw, tile=32,
                 anchor_tile=anc, rows=nrow, columns=n, files=dict(all=rel))})
        if tiling:
            e['tiling'] = tiling
        effects.append(e)
    json.dump(dict(projections=[projection], tile_sizes=[32], effects=effects), open(os.path.join(root, 'metadata.json'), 'w'))


def synthetic_pair(effects=10437, missiles=446):
    import gen_spellcraft4_fx_test as T4
    return T4.synthetic_pair(effects, missiles)


def test_steps():
    from datspr import Dat
    tmp = tempfile.mkdtemp(prefix='mega5_test_')
    keep = (G.SPEC, G.SUMS, G.OLD_SUMS, G.META_SHA, G.PAIR121_MD5)
    try:
        src, td = os.path.join(tmp, 'set'), os.path.join(tmp, 'topdown')
        write_set(src)
        write_set(td, 'topdown')
        G.META_SHA = G.S.set_sha(json.load(open(os.path.join(src, 'metadata.json'))))
        G.SPEC, G.SUMS, G.OLD_SUMS = (os.path.join(tmp, n) for n in ('t.csv', 't.sums', 't.pair121.sums'))
        meta, root = G.find_meta([td, src])
        ok(root == src, 'the oblique edition is read, not the top-down one')
        rc, out = quiet(G.table, [td, src], True)
        ok(rc == 0 and 'effects 5 (10438..10442), missiles 3 in place (2 14 3)' in out, 'table: ' + out[-600:])
        rows = {r['name']: r for r in G.read_spec()}
        ok('unpicked' not in open(G.SPEC).read(), 'a sheet outside the plan is not cut')
        ok(rows['m5_surf_poison']['seq'].count(';') == 2 and len(rows['m5_surf_poison']['src'].split(';')) == 3,
           'the pool is three sheets, three digests')
        ok(sum(G.durations(rows['m5_surf_frost_spread'])) - 100 == 3000, 'the frost holds to 3000 ms, then a blank phase')
        ok(sum(G.durations(rows['m5_wpn_caltrops_scatter'])) >= 5000, 'the caltrops hold for the five pulses')
        st = rows['m5_tf_stealth_crouch']
        ok(st['loop'] == '1' and int(st['phases']) % 2 == 0 and (st['mx'], st['my']) == ('-8', '-4'),
           'the stealth loop twice, on our feet')
        ok(all(rows[n]['ms'] == '83' and rows[n]['phases'] == '8' for n in ('m5_wpn_crossbow_bolt', 'm5_wpn_arrow_plain')),
           'missiles at 83 ms')
        ok(quiet(G.table, [src], False)[0] == 0, 'the sheets give the written table again')
        dat, spr = synthetic_pair()
        G.PAIR121_MD5 = G.dat_md5(dat)
        ok(quiet(G.old, dat, spr, True)[0] == 0 and sorted(G.read_old()) == ['missile:14', 'missile:2', 'missile:3'], 'old sums')
        o1 = os.path.join(tmp, 'o1')
        rc, out = quiet(G.build, dat, spr, o1, [src])
        ok(rc == 0 and 'live: 5 effects at 10438..10442, missiles 2 14 3 in place, OK' in out, 'build and live: ' + out[-900:])
        nd, od = Dat(os.path.join(o1, 'Tibia.dat')), Dat(dat)
        ok(len(nd.effects) == 10442 and len(nd.missiles) == 446, 'five effects appended, no missile: %d %d' % (
            len(nd.effects), len(nd.missiles)))
        ok(all(nd.data[a.raw[0]:a.raw[1]] == od.data[b.raw[0]:b.raw[1]] for a, b in zip(nd.effects[:10437], od.effects)),
           'the old effects are byte-identical')
        same = [i for i in range(446) if nd.data[nd.missiles[i].raw[0]:nd.missiles[i].raw[1]] == od.data[
            od.missiles[i].raw[0]:od.missiles[i].raw[1]]]
        ok(len(same) == 443 and not {1, 2, 13} & set(same), 'only the missiles 2, 3 and 14 changed')
        ok((nd.missiles[1].w, nd.missiles[1].px, nd.missiles[1].py) == (int(rows['m5_wpn_crossbow_bolt']['w']), 3, 3),
           'missile 2 is the new size, in 3 x 3 direction patterns')
        o2 = os.path.join(tmp, 'o2')
        quiet(G.build, dat, spr, o2, [src])
        ok(open(os.path.join(o1, 'Tibia.spr'), 'rb').read() == open(os.path.join(o2, 'Tibia.spr'), 'rb').read(), 'the same bytes twice')
        rc, out = quiet(G.live, dat, spr, pending_ok=True)
        ok(rc == 0 and 'pending' in out and 'pair 121 form' in out, 'live: the input is pending, its missiles the old form')
        rc, out = quiet(G.live, dat, spr, pending_ok=False)
        ok(rc == 1 and 'the pair has 10437 effects' in out, 'live: the input fails once pair 122 is due')
        rc, out = quiet(G.live, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=True)
        ok(rc == 0 and 'OK' in out, 'live: the built pair passes while pending too')
        rc, out = quiet(G.build, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), os.path.join(tmp, 'r2'), [src])
        ok(rc == 1 and 'refused' in out, 'refused: a pair already built (10,442 effects)')
        lines = open(G.SUMS).read().splitlines()
        open(G.SUMS, 'w').write('\n'.join(lines[:-1] + ['0' * 64 + lines[-1][64:]]) + '\n')
        rc, out = quiet(G.live, os.path.join(o1, 'Tibia.dat'), os.path.join(o1, 'Tibia.spr'), pending_ok=False)
        ok(rc == 1 and 'm5_wpn_arrow_plain: pixels differ from the sum' in out, 'live: a changed missile pixel is found')
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'o3'), [src])
        ok(rc == 1 and 'do not give the committed' in out, 'build refuses when the sheets do not give the table')
        olds = open(G.OLD_SUMS).read().replace(open(G.OLD_SUMS).read()[:8], '00000000', 1)
        open(G.OLD_SUMS, 'w').write(olds)
        rc, out = quiet(G.build, dat, spr, os.path.join(tmp, 'r3'), [src])
        ok(rc == 1 and 'refused' in out and 'is not its pair 121 form' in out, 'refused: a missile that is not its pair 121 form')
        rc, out = quiet(G.live, dat, spr, pending_ok=True)
        ok(rc == 1 and 'DIFFER' in out, 'live pending: a changed old missile is found')
        d2, s2 = synthetic_pair(9756, 419)
        rc, out = quiet(G.build, d2, s2, os.path.join(tmp, 'r4'), [src])
        ok(rc == 1 and 'refused' in out and '9756 effects' in out, 'refused: pair 121 itself (run the Vol. 4 step first)')
        rc, out = quiet(G.old, d2, s2, False)
        ok(rc == 1 and 'refused' in out, 'old: refused on a pair that is not pair 121 by its md5')
    finally:
        G.SPEC, G.SUMS, G.OLD_SUMS, G.META_SHA, G.PAIR121_MD5 = keep
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    test_committed()
    test_server_files()
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        testskip.skip('numpy and Pillow', 'the art tests')
        print('gen_mega5_fx_test: %d checks OK' % N[0])
        return 0
    test_cut()
    test_steps()
    print('gen_mega5_fx_test: %d checks OK' % N[0])
    return 0


if __name__ == '__main__':
    sys.exit(main())
