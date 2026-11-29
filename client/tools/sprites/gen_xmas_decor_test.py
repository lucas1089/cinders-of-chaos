#!/usr/bin/env python3
"""Tests of gen_xmas_decor.py (O792): the committed table, sums and ids file hold their rules; on a synthetic pack (a still present,
a lit tree of four frames, a wall garland in two sides, an arch) the table, the sums, the hard alpha cut, the light colour, `build` /
`live` on a small synthetic pair (every piece appended at its size and phases, pixel for pixel, the append-only guard), and the
refusals (another pair, a changed picture, a picture with a lone pixel). No pack, no real pair:
python3 -I client/tools/sprites/gen_xmas_decor_test.py (numpy, Pillow)."""
import csv
import hashlib
import json
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_xmas_decor as G  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_repo():
    rows = G.read_table()
    ok(G.table_errors(rows) == [], 'the committed table holds its rules: %s' % G.table_errors(rows)[:3])
    ok(len(rows) == 658 and rows[0]['client_id'] == '44606' and rows[-1]['client_id'] == '45263', '658 items at 44606..45263')
    ok(G.FIRST == G.EXPECT_ITEMS + 1 == 44606 and G.PAIR == 93, 'appended after the 44,605 items of pair 92, joins pair 93')
    ok(G.PAIR92_DAT_MD5 == 'ffd3c876ae417f2eb688804abe203bcc', 'build takes the pair 92 dat only')
    ok(G.check(quiet=True) == 0, 'check passes on the repository')
    ok(G.cmd_ids(True) == 0, 'the ids file is current')
    text = open(G.SPEC, encoding='utf-8').read() + open(G.SUMS, encoding='utf-8').read()
    author = ''.join(chr(c) for c in (119, 115, 116))   # the pack author's short name, not written out: pack names live in docs/CREDITS.md only
    ok(author not in text.lower() and 'png' not in text.lower(), 'no pack name and no file name in the table or the sums')
    kinds = {r['blocking'] for r in rows}
    ok(kinds == {'solid', 'walk_behind', 'wall_overlay'}, 'the three kinds')
    lit = [r for r in rows if r['phases'] == '4']
    ok(len(lit) == 209 and all(int(r['otb_flags']) & G.ANIM and 'light:2:' in r['flags'] for r in lit),
       '209 lit pieces animate and give light')
    walls = [r for r in rows if r['blocking'] == 'wall_overlay']
    ok(len(walls) == 256 and all(r['flags'].startswith('hangable notmoveable') and int(r['otb_flags']) & G.HANG for r in walls),
       'the wall pieces hang')
    for mut, what in ((lambda r: r[1].update(client_id='9'), 'a hole in the ids'),
                      (lambda r: r[2].update(server_id='1'), 'a server id off the rule'),
                      (lambda r: r[3].update(flags='notmoveable'), 'flags off the kind'),
                      (lambda r: r[4].update(src='zz'), 'a src that is not 12 hex'),
                      (lambda r: r[5].update(name='Big Tree'), 'a name in capitals'),
                      (lambda r: r[6].update(key=r[0]['key']), 'a key twice'),
                      (lambda r: r[7].update(w='9'), 'a canvas over 6 tiles')):
        bad = [dict(r) for r in rows]
        mut(bad)
        ok(G.table_errors(bad), what + ' is found')
    src = open(os.path.join(HERE, 'gen_xmas_decor.py'), encoding='utf-8').read()
    ok('http' not in src.replace('https://', '') and 'requests' not in src and 'urllib' not in src, 'no service')


def picture(w, h, seed, lone=False):
    rng = np.random.RandomState(seed)
    a = np.zeros((h * 32, w * 32, 4), np.uint8)
    a[h * 32 - 24:h * 32 - 4, w * 32 - 26:w * 32 - 6, :3] = rng.randint(20, 240, (20, 20, 3))
    a[h * 32 - 24:h * 32 - 4, w * 32 - 26:w * 32 - 6, 3] = 255
    a[2:6, 2:10] = (200, 30, 30, 255)
    a[0, 20] = (0, 0, 0, 255) if lone else (0, 0, 0, 0)
    a[30, 1] = (5, 6, 7, 0)                 # colour under a clear pixel: cleared by the import
    return a


def piece(fid, canvas, fp, orient=None, frames=None):
    p = {'canvas': list(canvas), 'footprint': {'tiles': list(fp), 'tile': [canvas[0] // 32 - 1, canvas[1] // 32 - 1],
                                               'rect': [canvas[0] - 32 * fp[0], canvas[1] - 32 * fp[1], 32 * fp[0], 32 * fp[1]]},
         'orientation': orient, 'tiles': [canvas[0] // 32, canvas[1] // 32]}
    if frames:
        p['frames'] = frames
        p['fps'] = 6
        p['light_points'] = [{'colour': '#ffce40', 'kind': 'lamp', 'phase': 0, 'px': [3, 4]}]
    else:
        p['file'] = 'sprites/%s.png' % fid
    return p


def pack(d, lone=False):
    os.makedirs(os.path.join(d, 'sprites'))
    designs = [
        dict(id='gift_a', index=1, family='A', name='Small Red Present', blocking='solid', pieces=[piece('gift_a', (64, 32), (1, 1))]),
        dict(id='tree_b', index=2, family='B', name='Lit Tree', blocking='solid',
             pieces=[piece('tree_b', (64, 64), (1, 1), frames=['sprites/tree_b_f%d.png' % k for k in range(4)])]),
        dict(id='swag_c', index=3, family='C', name='Swag, Wall', blocking='wall_overlay',
             pieces=[piece('swag_c_h', (64, 64), (1, 1), 'h'), piece('swag_c_v', (64, 64), (1, 1), 'v')]),
        dict(id='arch_d', index=4, family='D', name='Light Arch', blocking='walk_behind', pieces=[piece('arch_d', (96, 64), (2, 1))]),
    ]
    pics = {'gift_a': picture(2, 1, 1, lone), 'swag_c_h': picture(2, 2, 3), 'swag_c_v': picture(2, 2, 4), 'arch_d': picture(3, 2, 5)}
    for k in range(4):
        pics['tree_b_f%d' % k] = picture(2, 2, 10 + k)
    for name, a in pics.items():
        Image.fromarray(a, 'RGBA').save(os.path.join(d, 'sprites', name + '.png'))
    json.dump({'count': 4, 'designs': designs}, open(os.path.join(d, 'catalog.json'), 'w'))
    return pics


def test_helpers():
    a = np.zeros((32, 32, 4), np.uint8)
    a[0, 0] = (9, 9, 9, 100)
    a[0, 1] = (9, 9, 9, 200)
    b = G.prepare(a)
    ok(tuple(b[0, 0]) == (0, 0, 0, 0) and tuple(b[0, 1]) == (9, 9, 9, 255), 'hard alpha cut at 128')
    ok(G.light_colour('#ffffff') == 215 and G.light_colour('#000000') == 0 and G.light_colour('#ff0000') == 180, 'the colour cube')


def synthetic_pair():
    recs = [t.record({0: t.RED, 1: t.RED, 40: (10, 20, 30, 255)}), t.record({5: (200, 100, 50, 128)})]
    items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([2])])]       # 100, 101
    base = t.good_parts()
    return recs, items, base[2], base[3], base[4]


def test_pack_and_pair():
    root = tempfile.mkdtemp(prefix='xmas_test_')
    c = t.Case()
    try:
        src = os.path.join(root, 'pack')
        pics = pack(src)
        spec, sums, ids = (os.path.join(root, n) for n in ('t.csv', 't.sums', 't.lua'))
        ok(G.cmd_table(src, True, spec=spec, sums=sums, first=102) == 0, 'table from the synthetic pack')
        rows = G.read_table(spec)
        ok([r['key'] for r in rows] == ['gift_a', 'tree_b', 'swag_c_h', 'swag_c_v', 'arch_d'], 'one row per piece, catalog order')
        ok(G.table_errors(rows, first=102, expect=5) == [], 'the synthetic table holds the rules: %s' % G.table_errors(rows, 102, 5))
        byk = {r['key']: r for r in rows}
        ok(byk['gift_a']['w'] == '2' and byk['gift_a']['h'] == '1' and byk['arch_d']['fw'] == '2', 'canvas and footprint kept')
        ok(byk['tree_b']['phases'] == '4' and byk['tree_b']['ms'] == '167' and byk['tree_b']['light_color'] == str(G.light_colour('#ffce40')),
           'the lit tree: four phases at 167 ms and the lamp colour')
        ok(byk['arch_d']['kind'] == 'xmas_arch' and byk['arch_d']['top_order'] == '3', 'the arch is drawn on top')
        ok(byk['gift_a']['src'] == hashlib.sha256(open(os.path.join(src, 'sprites', 'gift_a.png'), 'rb').read()).hexdigest()[:12],
           'src is the 12 hex of the picture file')
        open(ids, 'w').write(G.ids_text(rows))
        ok(G.check(src, quiet=True, spec=spec, sums=sums, ids=ids, first=102, expect=5) == 0, 'check --src on the synthetic pack')
        ok('["swag_c_h"] = {id = 4104' in G.ids_text(rows) and 'side = "h"' in G.ids_text(rows), 'the ids file names key, id, side')
        recs, items, outfits, effects, missiles = synthetic_pair()
        dat, spr = c.pair(recs, items, outfits, effects, missiles)
        md5 = hashlib.md5(open(dat, 'rb').read()).hexdigest()
        out = os.path.join(c.dir, 'out')
        kw = dict(want_md5=md5, first=102, expect=101, spec=spec, sums=sums, ids=ids, expect_rows=5)
        ok(G.build(dat, spr, out, src, **kw) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, src, spec=spec, first=102, sums=sums) == [], 'live: every piece pixel for pixel: %s' % G.live(od, os_, src, spec=spec, first=102, sums=sums))
        ok(G.live(od, os_, None, spec=spec, first=102, sums=sums) == [], 'live without the pack: sizes, phases, flags, the pictures of the sums')
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        new = cp.parse_dat(open(od, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 5, '5 items appended')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(G.live(dat, spr, None, spec=spec, first=102, sums=sums), 'live: the input pair is not the output')
        out2 = os.path.join(c.dir, 'out2')
        G.build(dat, spr, out2, src, **kw)
        ok(open(os.path.join(out2, 'Tibia.spr'), 'rb').read() == open(os_, 'rb').read() and
           open(os.path.join(out2, 'Tibia.dat'), 'rb').read() == open(od, 'rb').read(), 'same inputs, same pair')
        for bad_kw, what in ((dict(want_md5='0' * 32), 'a dat that is not pair 92'), (dict(expect=44605), 'a wrong item count')):
            try:
                G.build(dat, spr, os.path.join(c.dir, 'o3'), src, **dict(kw, **bad_kw))
                ok(False, what + ' is refused')
            except SystemExit:
                ok(True, what + ' is refused')
        # a changed picture: the sums no longer agree, check and build refuse
        a = pics['arch_d'].copy()
        a[40, 60] = (1, 2, 3, 255)
        Image.fromarray(a, 'RGBA').save(os.path.join(src, 'sprites', 'arch_d.png'))
        ok(G.check(src, quiet=True, spec=spec, sums=sums, ids=ids, first=102, expect=5) == 1, 'a changed picture fails check')
        try:
            G.build(dat, spr, os.path.join(c.dir, 'o4'), src, **kw)
            ok(False, 'a changed picture is refused by build')
        except SystemExit:
            ok(True, 'a changed picture is refused by build')
        # a lone pixel is refused by the table
        src2 = os.path.join(root, 'pack2')
        pack(src2, lone=True)
        ok(G.cmd_table(src2, False, spec=spec, sums=sums, first=102) == 1, 'a picture with a lone pixel is refused')
    finally:
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_repo, test_helpers, test_pack_and_pair):
    f()
print('gen_xmas_decor_test: OK (%d checks)' % N[0])
