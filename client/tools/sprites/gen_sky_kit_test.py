#!/usr/bin/env python3
"""Tests of gen_sky_kit.py (O885): the committed table, sums, ids file and wire table hold their rules and name no file or path;
the recolour (every colour a colour of our palettes, the shading order kept), the house rules (alpha 0 / 144 / 255, a lone pixel
dropped, a mesh refused, a loop that does not close refused), the ruin treatments (crack, cut, topple, scorch) and the refusals of
a bad one; on a synthetic kit (catalog.json and small PNG files, never the bought kit) with a cut-down choice: the table, the
sums, the ids and wire rows, a raft put together from its modular pieces, `check --src`, `build` / `live` on a small synthetic
pair (every row appended pixel for pixel, the append-only guard) and the refusals (another pair, a changed picture).
No kit, no real pair: python3 -I client/tools/sprites/gen_sky_kit_test.py (numpy, Pillow)."""
import json
import os
import re
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_sky_kit as G  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def refused(fn, what):
    try:
        fn()
    except (SystemExit, G.PackError):
        ok(True, what + ' is refused')
        return
    ok(False, what + ' is refused')


def palette_colours():
    cols = set()
    for pal in G.palettes().values():
        for ramp in pal['ramps'].values():
            cols.update(G.unhex(h) for h in ramp)
    return cols


# ------------------------------------------------------------------------------------------------------------- the repository
GENERIC = {'kit', 'sky', 'island', 'and', 'the', 'props', 'tileset', 'tiles', 'style'}


def pack_words():
    """the words of the pack's title and author in docs/CREDITS.md (the entry that names gen_sky_kit.py), less the plain
    English words the game uses anyway: the pack name lives only there and in the files made from it"""
    lines = open(os.path.join(G.ROOT, 'docs', 'CREDITS.md'), encoding='utf-8').read().split('\n')
    for k, line in enumerate(lines):
        if line.startswith('- **') and any('gen_sky_kit.py' in x for x in lines[k + 1:k + 5]):
            words = re.findall(r'[a-z]+', (line + ' ' + lines[k + 1].split(':', 1)[1]).lower())
            return tuple(sorted({w for w in words if w not in GENERIC and len(w) >= 3}))
    return ()


def test_repo():
    rows = G.read_table()
    ok(G.table_errors(rows) == [], 'the committed table holds its rules: %s' % G.table_errors(rows)[:3])
    ok(len(rows) == 155 and rows[0]['client_id'] == '46232' and rows[-1]['client_id'] == '46386', '155 items at 46232..46386')
    ok(rows[0]['server_id'] == '50232' and rows[-1]['server_id'] == '50386', 'server ids 50232..50386')
    ok(G.FIRST == G.EXPECT_ITEMS + 1 == 46232 and G.PAIR == 104, 'appended after the 46,231 items of pair 103, joins pair 104')
    ok(G.PAIR103_DAT_MD5 == '68d1875ac8441436e7c5dea75e26ac1c', 'build takes the pair 103 dat only')
    ok(G.check(quiet=True) == 0, 'check passes on the repository')
    ok(G.cmd_gen(True, G.IDS_LUA, G.ids_text(rows), 'ids') == 0, 'the ids file is current')
    ok(G.cmd_gen(True, G.WIRE, G.wire_text(rows), 'wire') == 0, 'the wire table is current')
    text = open(G.SPEC, encoding='utf-8').read() + open(G.SUMS, encoding='utf-8').read()
    pack = pack_words()
    ok(len(pack) >= 3, 'the pack words read from docs/CREDITS.md: %d' % len(pack))
    for word in ('png', 'json', '.dat', '.spr', 'var/tmp', 'scratch', 'kit_v1') + pack:
        ok(word not in text.lower(), 'no file name, path or pack word in the table or the sums')
    ok(all(re.match(r'^[0-9a-f]{12}(\+[0-9a-f]{12})*$', r['src_ids']) for r in rows),
       'src_ids are kit sprite digests only, no kit sprite name')
    script = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gen_sky_kit.py'), encoding='utf-8').read().lower()
    for word in pack:
        ok(word not in script, 'no pack word in the script')
    kinds = {}
    for r in rows:
        kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
    ok(kinds == {'ground': 5, 'void': 1, 'border': 81, 'solid': 64, 'flat': 4}, 'the kinds: %s' % kinds)
    fams = {}
    for r in rows:
        fams[r['family']] = fams.get(r['family'], 0) + 1
    ok((fams['kit_cliff'], fams['kit_ruin'], fams['kit_raft']) == (20, 12, 2), 'cliffs, ruins and rafts')
    anim = [r for r in rows if int(r['phases']) > 1]
    ok(len(anim) == 18 and all(r['ms'] == '100' and r['phases'] == '8' for r in anim), '18 animated rows, 8 phases at 100 ms')
    ok(G.wire_text(rows).count('\n') == 19, 'the wire table: the 18 animated rows')
    rafts = [r for r in rows if r['family'] == 'kit_raft']
    ok([(r['w'], r['h']) for r in rafts] == [('5', '4'), ('4', '4')], 'a raft of W x H cells is one W + 2 x H + 2 item')
    ok(all(r['treat'] for r in rows if r['family'] == 'kit_ruin'), 'every ruin carries a treatment')
    ok(all(r['treat'].startswith(('grain:', 'lip:')) for r in rows if r['kind'] in ('ground', 'void', 'border') or r['family'] in ('kit_cliff', 'kit_raft')),
       'grounds, edges, cliffs and rafts carry the grain (O887; a lip the grain of its O857 shape)')
    ok(not any(r['treat'] for r in rows if r['family'] == 'kit_decor'), 'the props keep their pictures')


# ------------------------------------------------------------------------------------------------------------- rules
def picture(seed, w=32, h=32, soft=False):
    rng = np.random.RandomState(seed)
    a = np.zeros((h, w, 4), np.uint8)
    a[4:h - 2, 6:w - 4, :3] = rng.randint(40, 250, (h - 6, w - 10, 3))
    a[4:h - 2, 6:w - 4, 3] = 255
    if soft:
        a[2:4, 6:w - 4] = (250, 200, 60, 120)
    return a


def test_rules():
    rec = G.parse_recipe(G.RECIPES['marble'])
    pal = palette_colours()
    a = G.snap_alpha(picture(1, soft=True))
    ok(set(np.unique(a[..., 3]).tolist()) <= {0, 144, 255} and (a[..., 3] == 144).sum() > 0, 'alpha snapped to 0 / 144 / 255')
    b = picture(2)
    b[0, 0] = (0, 0, 0, 0)
    b[1, 1] = (255, 255, 255, 255)
    b[1, 2:] = 0
    ok(G.snap_alpha(b)[1, 1, 3] == 0, 'a lone opaque pixel is dropped')
    c = G.recolour(a, rec)
    cols = {tuple(int(v) for v in p[:3]) for p in c.reshape(-1, 4) if p[3]}
    ok(cols <= pal, 'every recoloured colour is a palette colour')
    on = a[..., 3] > 0
    ok(np.corrcoef(G.luma(a[..., :3])[on], G.luma(c[..., :3])[on])[0, 1] > 0.5, 'the shading order is kept')
    ok(G.mesh(np.where(np.arange(32)[:, None, None] % 2 == 0, picture(3), 0).astype(np.uint8)), 'a mesh is found')
    refused(lambda: G.parse_recipe('base=nope.nope@0-1'), 'a ramp that is not ours')
    refused(lambda: G.parse_recipe('gold=wyrm.gold@0-1'), 'a recipe without base')
    # treatments
    fig = G.recolour(G.snap_alpha(G.place(picture(4, 20, 50), 2, 2)), rec)
    cr = G.treat(fig, 'crack:5:4', rec)
    ok((cr != fig).any() and ((cr[..., 3] > 0) == (fig[..., 3] > 0)).all(), 'crack: dark lines on the figure, the outline kept')
    cu = G.treat(fig, 'cut:0.5:3', rec)
    rows0 = np.nonzero((fig[..., 3] > 0).any(1))[0]
    rows1 = np.nonzero((cu[..., 3] > 0).any(1))[0]
    ok(rows1[0] > rows0[0] + 15 and rows1[-1] == rows0[-1], 'cut: the top half broken off, the foot kept')
    tp = G.treat(fig, 'topple', rec)
    ys, xs = np.nonzero(tp[..., 3] > 0)
    y0, x0 = np.nonzero(fig[..., 3] > 0)
    ok((ys.max() - ys.min(), xs.max() - xs.min()) == (x0.max() - x0.min(), y0.max() - y0.min()) and ys.max() == 63 and xs.max() == 63,
       'topple: the figure on its side, anchored at the bottom right')
    sc = G.treat(fig, 'scorch:7:0.5', rec)
    soot = {tuple(int(v) for v in x) for x in G.parse_recipe('base=' + G.SOOT)['base'][0]}
    changed = (sc[..., :3] != fig[..., :3]).any(-1)
    ok(changed.sum() > 0.3 * (fig[..., 3] > 0).sum() and
       {tuple(int(v) for v in p) for p in sc[..., :3][changed]} <= soot, 'scorch: about half under soot colours')
    for tr in (cr, cu, tp, sc):
        ok(set(np.unique(tr[..., 3]).tolist()) <= {0, 144, 255}, 'a treated picture keeps the alpha rule')
        ok({tuple(int(v) for v in p[:3]) for p in tr.reshape(-1, 4) if p[3]} <= pal, 'a treated picture keeps our palette')
    ok(G.treat(fig, 'crack:5:4', rec).tobytes() == cr.tobytes(), 'a treatment is the same bytes twice')
    flat = G.recolour(G.snap_alpha(np.dstack([np.full((32, 32, 3), 180, np.uint8), np.full((32, 32), 255, np.uint8)])), rec)
    gr = G.treat(flat, 'grain:3:0.40', rec)
    moved = (gr[..., :3] != flat[..., :3]).any(-1)
    ok(0.15 < moved.mean() < 0.45 and (gr[..., 3] == 255).all(), 'grain: about the share moved, a ground stays opaque')
    ok({tuple(int(v) for v in p[:3]) for p in gr.reshape(-1, 4)} <= pal, 'grain keeps our palette')
    ok(moved[0].any() and moved[:, 0].any() and moved[-1].any(), 'grain reaches the edges: no frame round the tile')
    ramp = [tuple(int(v) for v in c) for c in rec['base'][0]]
    k0 = ramp.index(tuple(int(v) for v in flat[0, 0, :3]))
    ok({abs(ramp.index(tuple(int(v) for v in p)) - k0) for p in gr[..., :3][moved]} == {1}, 'grain: one shade down or up')
    for bad in ('crack:1', 'cut:0.95:1', 'scorch:1:0.99', 'melt:1:2', 'crack:x:2', 'grain:1:0.9'):
        refused(lambda bad=bad: G.parse_treat(bad), 'treatment %s' % bad)
    big = np.zeros((32, 64, 4), np.uint8)
    big[0:32, 0:64] = (100, 100, 100, 255)
    refused(lambda: G.treat(big, 'topple', rec), 'a topple that does not fit its canvas')


# ------------------------------------------------------------------------------------------------------------- synthetic kit
SYN = dict(GROUNDS=[('kit_marble', 'ashen marble terrace', 'terrace')],
           VOID=('kit_void', 'dusk sky void', 'void'),
           EDGES=[('kit_cloud', 'rim', 'dusk cloud rim', 'cloud')],
           CLIFFS=['top', 's'],
           PROPS=[('lantern', 'solid', 'light', 'dusk lantern', 206),
                  ('statue_deity', 'solid', 'figure', 'statue of a forgotten deity', 0)],
           RUINS=[('statue_deity_toppled', 'statue_deity', 'solid', 'figure', 'toppled deity statue',
                   'topple;crack:16:4;scorch:17:0.25')],
           RAFTS=[('cloud_raft_2x2', 2, 2, 'small cloud raft')],
           SHAPED=[('kit_marble', 'sky_cloud', 'test lip')])
RAFT_PIECES = ['raft_nw', 'raft_ne', 'raft_sw', 'raft_se']


def kit(root):
    """catalog.json and its PNG files for the synthetic choice (neutral sprite ids), and the pick file (key,kit_ids) that
    names the kit sprites of each row"""
    sprites = []
    pick = {}

    def put(sid, arrs, ms=None):
        files = []
        for k, a in enumerate(arrs):
            rel = 'p/%s_%d.png' % (sid, k)
            os.makedirs(os.path.join(root, 'p'), exist_ok=True)
            Image.fromarray(a, 'RGBA').save(os.path.join(root, rel))
            files.append(rel)
        sp = {'id': sid, 'w': arrs[0].shape[1], 'h': arrs[0].shape[0]}
        if len(files) > 1:
            sp['anim_files'] = files
            sp['frame_ms'] = ms
        else:
            sp['file'] = files[0]
        sprites.append(sp)

    def solid(seed, w=32, h=32, col=None):
        a = np.zeros((h, w, 4), np.uint8)
        rng = np.random.RandomState(seed)
        a[..., :3] = rng.randint(150, 240, (h, w, 3)) if col is None else col
        a[..., 3] = 255
        return a
    for i in range(1, 10):
        put('ground_%d' % i, [solid(i)])
    pick['kit_marble'] = '+'.join('ground_%d' % i for i in range(1, 10))
    for i in range(1, 257):
        put('void_%d' % i, [solid(300 + i, col=(90, 110, 170))])
    pick['kit_void'] = '+'.join('void_%d' % i for i in range(1, 257))
    for nm in G.LIP:
        put('rim_%s' % nm, [picture(500 + len(sprites))])
        pick['kit_cloud_rim_%s' % nm] = 'rim_%s' % nm
    for nm in G.EXTRA:
        put('rim_%s' % nm, [picture(600 + len(sprites))])
        pick['kit_cloud_rim_x%s' % nm[3:]] = 'rim_%s' % nm
    for c in SYN['CLIFFS']:
        put('cliff_%s' % c, [picture(700 + len(sprites), 64, 64)])
        pick['kit_cliff_%s' % c] = 'cliff_%s' % c
    base = picture(800, 24, 30)
    frames = []
    for f in range(8):
        a = base.copy()
        a[8:12, 8:16, :3] = (250, 200, 60) if f in (2, 3, 4, 5) else (230, 190, 80)
        frames.append(a)
    put('lantern', frames, ms=140)
    put('statue', [picture(900, 44, 56)])
    pick.update(kit_lantern='lantern', kit_statue_deity='statue', kit_statue_deity_toppled='statue')
    for k, sid in enumerate(RAFT_PIECES):
        a = np.zeros((80, 80, 4), np.uint8)
        a[24:72, 24:72] = (200, 210, 230 - k, 255)
        put(sid, [a])
    pick['kit_cloud_raft_2x2'] = '+'.join(RAFT_PIECES)
    with open(os.path.join(root, 'catalog.json'), 'w') as f:
        json.dump({'sprites': sprites}, f)
    with open(os.path.join(root, 'pick.csv'), 'w') as f:
        f.write('key,kit_ids\n' + ''.join('%s,%s\n' % kv for kv in pick.items()))
    return root


def synthetic_pair():
    recs = [t.record({0: t.RED, 1: t.RED, 40: (10, 20, 30, 255)}), t.record({5: (200, 100, 50, 128)})]
    items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([2])])]       # 100, 101
    base = t.good_parts()
    return recs, items, base[2], base[3], base[4]


def test_kit_and_pair():
    root = tempfile.mkdtemp(prefix='sky_kit_test_')
    c = t.Case()
    keep = {k: getattr(G, k) for k in SYN}
    for k, v in SYN.items():
        setattr(G, k, v)
    try:
        src = kit(os.path.join(root, 'kit'))
        spec, sums, ids, wire = (os.path.join(root, n) for n in ('t.csv', 't.sums', 't.lua', 'w.csv'))
        refused(lambda: G.cmd_table(src, True, spec=spec, sums=sums, first=102), 'a first import without a pick file')
        ok(G.cmd_table(src, True, spec=spec, sums=sums, first=102, pick=os.path.join(src, 'pick.csv')) == 0,
           'table from the synthetic kit and its pick file')
        rows = G.read_table(spec)
        ok(G.cmd_table(src, False, spec=spec, sums=sums, first=102) == 0, 'the table again from its own digests, no pick file')
        ok(all(re.match(r'^[0-9a-f]{12}(\+[0-9a-f]{12})*$', r['src_ids']) for r in rows), 'src_ids are digests')
        ok(not any(n in r['src_ids'] for r in rows for n in ('ground', 'void', 'rim', 'cliff', 'raft', 'statue', 'lantern')),
           'no kit sprite name in the table')
        byk0 = {r['key']: r for r in rows}
        ok(byk0['kit_statue_deity_toppled']['src_ids'] == byk0['kit_statue_deity']['src_ids'], 'a ruin takes its prop\'s sprite')
        bad = [dict(r) for r in rows]
        bad[0]['src_ids'] = 'ground_1'
        ok(any('digests' in e for e in G.table_errors(bad, first=102)), 'a kit sprite name in src_ids is refused')
        bad = [dict(r, src_ids=byk0['kit_lantern']['src_ids']) if r['key'] == 'kit_statue_deity_toppled' else r for r in rows]
        ok(any('ruin' in e for e in G.table_errors(bad, first=102)), 'a ruin on another sprite is refused')
        ok(len(rows) == 1 + 1 + 19 + 2 + 2 + 1 + 1 + 12, 'one row per choice: %d' % len(rows))
        ok(G.table_errors(rows, first=102) == [], 'the synthetic table holds the rules: %s' % G.table_errors(rows, 102))
        byk = {r['key']: r for r in rows}
        mb, vd, ln, raft = byk['kit_marble'], byk['kit_void'], byk['kit_lantern'], byk['kit_cloud_raft_2x2']
        ok((mb['px'], mb['py'], mb['speed'], mb['otb_group']) == ('3', '3', '100', '1'), 'a ground: 3 x 3 patterns, speed 100')
        ok((vd['px'], vd['py']) == ('16', '16') and 'notwalkable' in vd['flags'], 'the void: 16 x 16 patterns, it blocks')
        ok((ln['phases'], ln['ms'], ln['light_color']) == ('8', '100', '206') and 'light:2:206' in ln['flags'],
           'the lantern: the kit\'s 140 ms played at 100 ms, its light')
        ok((raft['w'], raft['h'], raft['phases'], raft['src_ids'].count('+')) == ('4', '4', '1', 3), 'the raft: 4 x 4, four pieces')
        ok(byk['kit_cliff_top']['w'] == '2' and byk['kit_cloud_rim_xns']['kind'] == 'border', 'a cliff is 2 x 2, an extra a border')
        ok(all(len(r['src']) == 12 for r in rows), 'src is 12 hex')
        cat = G.load_catalog(src)
        fr = G.row_frames(src, cat, raft)[(0, 0, 0)]
        ys, xs = np.nonzero(fr[..., 3] > 0)
        ok((ys.min(), ys.max(), xs.min(), xs.max()) == (24, 32 + 71, 24, 32 + 71), 'the raft pieces joined on one canvas')
        tp = G.row_frames(src, cat, byk['kit_statue_deity_toppled'])[(0, 0, 0)]
        ys, xs = np.nonzero(tp[..., 3] > 0)
        ok(xs.max() - xs.min() > ys.max() - ys.min(), 'the toppled statue lies on its side')
        # the lips (owner 2026-12-06): the O857 shapes in the colours of the ground they border
        lips = [r for r in rows if G.lip_of(r)]
        ok(len(lips) == 12 and [r['piece'] for r in lips] == ['lip_' + n for n in G.LIP]
           and all(r['src_ids'] == mb['src_ids'] and r['kind'] == 'border' for r in lips),
           'the lip rows: 12 pieces in the planner\'s order, on the ground\'s kit sprites')
        gf = G.ground_frames(src, cat, lips[0])
        gcols = {tuple(c) for a in gf.values() for c in a[a[..., 3] == 255][:, :3]}
        des = []
        for r in lips:
            lf = G.row_frames(src, cat, r)
            a = lf[(0, 0, 0)]
            des.append(G.lip_delta_e(lf, gf))
            ok(set(np.unique(a[..., 3]).tolist()) <= {0, 255} and (a[..., 3] > 0).any() and not (a[..., 3] > 0).all(),
               '%s: hard alpha, a shape, not a full tile' % r['key'])
            ok({tuple(c) for c in a[a[..., 3] == 255][:, :3]} <= gcols, '%s: every colour a colour of its ground' % r['key'])
            ok(G.picture_problems(lf, r) == [], '%s: the picture rules' % r['key'])
        ok(max(des) <= G.LIP_DELTA_E, 'each lip\'s mean colour within %.1f delta E of its ground (%s)'
           % (G.LIP_DELTA_E, ', '.join('%.1f' % d for d in des)))
        vf = G.row_frames(src, cat, vd)
        ok(G.lip_delta_e(G.row_frames(src, cat, lips[0]), vf) > G.LIP_DELTA_E, 'a lip against another ground is told apart')
        ok(len(G.lip_ramp(gf)) == G.LIP_STEPS and list(G.luma(G.lip_ramp(gf))) == sorted(G.luma(G.lip_ramp(gf))),
           'the ramp: LIP_STEPS colours, shadow to light')
        refused(lambda: G.parse_treat('lip:sky_nothing:n'), 'a lip of an unknown shape')
        refused(lambda: G.parse_treat('lip:sky_cloud:x'), 'a lip of an unknown piece')
        open(ids, 'w').write(G.ids_text(rows))
        open(wire, 'w').write(G.wire_text(rows))
        ok('["kit_lantern"] = {id = 4125, w = 1, h = 1, group = "decor", family = "kit_decor", piece = "lantern", walk = false, '
           'lit = true, phases = 8}' in G.ids_text(rows), 'the ids file: key, id, size, walk, lit, phases: %s' % G.ids_text(rows))
        ok(G.wire_text(rows) == 'server,client,animation,group\n4125,125,1,\n', 'the wire table: the animated row only')
        ok(G.check(src, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=102) == 0, 'check --src on the kit')
        old_de = G.LIP_DELTA_E
        G.LIP_DELTA_E = 0.01
        try:
            ok(G.check(src, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=102) == 1,
               'check --src fails a lip off its ground\'s colour')
        finally:
            G.LIP_DELTA_E = old_de
        recs, items, outfits, effects, missiles = synthetic_pair()
        dat, spr = c.pair(recs, items, outfits, effects, missiles)
        md5 = G.md5_of(dat)
        out = os.path.join(c.dir, 'out')
        kw = dict(want_md5=md5, first=102, expect=101, spec=spec, sums=sums, ids=ids, wire=wire)
        ok(G.build(dat, spr, out, src, **kw) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, src, spec=spec, first=102, sums=sums) == [], 'live: every row pixel for pixel: %s'
           % G.live(od, os_, src, spec=spec, first=102, sums=sums))
        ok(G.live(od, os_, None, spec=spec, first=102, sums=sums) == [], 'live without the kit: sizes, flags, the sums')
        new = cp.parse_dat(open(od, 'rb').read())[2]
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + len(rows), 'every row appended')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(G.live(dat, spr, None, spec=spec, first=102, sums=sums, assets=104), 'live: the input pair is not the output')
        msgs = []
        ok(G.live(dat, spr, None, spec=spec, first=102, sums=sums, log=msgs.append, assets=103) == [] and 'pending' in msgs[0],
           'live: a pair without the items is pending while PAIR_ASSETS < 104')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o3'), src, **dict(kw, want_md5='0' * 32)), 'a dat that is not pair 103')
        a = np.array(Image.open(os.path.join(src, 'p/statue_0.png')))
        a[10:14, 8:12, :3] = (10, 200, 10)
        Image.fromarray(a, 'RGBA').save(os.path.join(src, 'p/statue_0.png'))
        ok(G.check(src, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=102) == 1, 'a changed picture fails check --src')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o4'), src, **kw), 'a changed picture')
        os.remove(os.path.join(src, 'catalog.json'))
        refused(lambda: G.load_catalog(src), 'a folder without catalog.json')
    finally:
        for k, v in keep.items():
            setattr(G, k, v)
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_repo, test_rules, test_kit_and_pair):
    f()
print('gen_sky_kit_test: OK (%d checks)' % N[0])
