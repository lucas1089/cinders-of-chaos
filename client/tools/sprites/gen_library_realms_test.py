#!/usr/bin/env python3
"""Tests of gen_library_realms.py (O863): the committed table, sums and ids file hold their rules; on two synthetic library volumes
(a dat that mixes formats thing by thing, a plain sprz) the walker, the parse at the table offset, the pictures (layers drawn into
one, every pattern and phase, hard alpha), the rows by kind, the table, the sums, `check --src`, `build` / `live` on a small
synthetic pair (every row appended pixel for pixel, the append-only guard) and the refusals (another pair, a changed sprite, a
thing that no longer ends where the table says). No library, no real pair:
python3 -I client/tools/sprites/gen_library_realms_test.py (numpy, Pillow)."""
import os
import shutil
import struct
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_library_realms as G  # noqa: E402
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
    except SystemExit:
        ok(True, what + ' is refused')
        return
    ok(False, what + ' is refused')


# ------------------------------------------------------------------------------------------------------------- the repository
def test_repo():
    rows = G.read_table()
    ok(G.table_errors(rows) == [], 'the committed table holds its rules: %s' % G.table_errors(rows)[:3])
    ok(len(rows) == 118 and rows[0]['client_id'] == '45379' and rows[-1]['client_id'] == '45496', '118 items at 45379..45496')
    ok(rows[0]['server_id'] == '49379' and rows[-1]['server_id'] == '49496', 'server ids 49379..49496')
    ok(G.FIRST == G.EXPECT_ITEMS + 1 == 45379 and G.PAIR == 98, 'appended after the 45,378 items of pair 97, joins pair 98')
    ok(G.PAIR97_DAT_MD5 == 'dd2e417b2d939804f61adf1480388e97', 'build takes the pair 97 dat only')
    ok(G.check(quiet=True) == 0, 'check passes on the repository')
    ok(G.cmd_ids(True) == 0, 'the ids file is current')
    text = open(G.SPEC, encoding='utf-8').read() + open(G.SUMS, encoding='utf-8').read()
    for word in ('png', 'gif', '.dat', '.spr', 'var/tmp', 'vault'):
        ok(word not in text.lower(), 'no file name or path in the table or the sums (%s)' % word)
    kinds = {}
    for r in rows:
        kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
    ok(kinds == {'ground': 25, 'void': 1, 'border': 12, 'solid': 62, 'flat': 18}, 'the five kinds: %s' % kinds)
    ok({r['family'] for r in rows if r['role'] == 'sky'} <= {r['family'] for r in rows if r['family'].startswith('heaven_')} and
       all(r['family'].startswith('hell_') for r in rows if r['role'] == 'hell'), 'sky families heaven_*, hell families hell_*')
    edges = [r for r in rows if r['kind'] == 'border']
    ok([r['piece'] for r in edges] == ['edge_' + n for n in G.BORDER_NAMES] and all(r['family'] == 'hell_base' for r in edges),
       'the 12 lava cobble edges in the planner order')
    lava = [r for r in rows if r['kind'] == 'void']
    ok(len(lava) == 1 and lava[0]['family'] == 'hell_lava' and int(lava[0]['otb_flags']) & G.SOLID, 'the lava blocks')
    dropped = ('crystal_white', 'gargoyle', 'bell', 'pew', 'beam', 'shrine', 'star', 'fan', 'holyflame')
    ok(not [r for r in rows if r['family'].startswith('heaven_') and any(d in r['family'] for d in dropped)],
       'none of the pieces the owner dropped')
    for mut, what in ((lambda r: r[1].update(client_id='9'), 'a hole in the ids'),
                      (lambda r: r[2].update(server_id='1'), 'a server id off the rule'),
                      (lambda r: r[3].update(flags=r[3]['flags'] + ' notwalkable'), 'a ground that blocks'),
                      (lambda r: r[4].update(src='zz'), 'a src that is not 12 hex'),
                      (lambda r: r[5].update(name='Heaven realm X'), 'a name in capitals'),
                      (lambda r: r[6].update(key=r[0]['key']), 'a key twice'),
                      (lambda r: r[7].update(w='9'), 'a canvas over 3 tiles'),
                      (lambda r: r[8].update(fmt='raw'), 'an unknown format'),
                      (lambda r: r[-1].update(otb_flags='4'), 'otb flags off the kind'),
                      (lambda r: r[10].update(src_id='1'), 'a thing that is not the choice')):
        bad = [dict(r) for r in rows]
        mut(bad)
        ok(G.table_errors(bad), what + ' is found')
    src = open(os.path.join(HERE, 'gen_library_realms.py'), encoding='utf-8').read()
    ok('http' not in src and 'requests' not in src and 'urllib' not in src and 'subprocess' not in src,
       'no service, nothing run')


# ------------------------------------------------------------------------------------------------------------- helpers
def test_helpers():
    a = np.zeros((32, 32, 4), np.uint8)
    a[0, 0] = (9, 9, 9, 100)
    a[0, 1] = (9, 9, 9, 200)
    b = G.prepare(a)
    ok(tuple(b[0, 0]) == (0, 0, 0, 0) and tuple(b[0, 1]) == (9, 9, 9, 255), 'hard alpha cut at 128')
    ok(G.fmt_of('old-a0-u1-g1') == ('old', False, True, True) and G.fmt_text(('new', True, False, False)) == 'new-a1-u0-g0',
       'format text both ways')
    try:
        G.fmt_of('new-a2')
        ok(False, 'a bad format is refused')
    except G.LibraryError:
        ok(True, 'a bad format is refused')
    try:
        G.parse_thing(b'\x00' * 12 + bytes([200]), 12, ('new', True, True, False))
        ok(False, 'an unknown flag does not parse')
    except G.Bad:
        ok(True, 'an unknown flag does not parse')
    ok(G.dat_flags('ground', {'ground': 150, 'fullground': True}, 150) == 'ground:150 fullground', 'a ground keeps its speed')
    ok(G.dat_flags('void', {'ground': 100}, 100) == 'ground:100 notwalkable', 'the void blocks')
    ok(G.dat_flags('solid', {'ground': 1, 'fullground': True}, 0) == 'notmoveable notwalkable blockpath',
       'solid decor blocks, no ground flag')
    ok(G.dat_flags('flat', {'blockpath': True, 'light': (3, 200)}, 0) == 'notmoveable blockpath light:3:200',
       'flat decor keeps blockpath and light')
    ok(G.otb_of('border', 'notmoveable', 1) == (0, G.ONTOP, 1), 'a border is on top, order 1')
    ok(G.otb_of('flat', 'top notmoveable', 2) == (0, G.ONTOP | G.ANIM, 3), 'a top piece order 3, animated')
    ok(G.otb_of('void', 'ground:100 notwalkable', 1) == (1, G.SOLID, 0), 'the void is a ground that blocks')
    fr = {(x, y, f): np.full((32, 64, 4), 10 * (x + 2 * y) + f + 1, np.uint8) for x in range(2) for y in range(2) for f in range(3)}
    row = dict(w=2, h=1, px=2, py=2, phases=3)
    at = G.atlas_of(fr, row)
    ok(at.shape == (128, 192, 4) and at[32, 0, 0] == 11 and at[64, 64, 0] == 22 and at[96, 128, 0] == 33,
       'atlas: one row per pattern x first, one column per phase')


# ------------------------------------------------------------------------------------------------------------- synthetic library
def u16_group(sprites, w=1, h=1, px=1, py=1, phases=1):
    e = bytearray([w, h])
    if w > 1 or h > 1:
        e.append(32 * max(w, h))
    e += bytes([1, px, py, 1, phases])
    if phases > 1:
        e += struct.pack('<Bib', 1, 0, 0) + struct.pack('<%dI' % (2 * phases), *([120] * (2 * phases)))
    return bytes(e) + struct.pack('<%dH' % len(sprites), *sprites)


def sprz_bytes(records, per=2):
    """an sprz file: header, chunk table, plain chunks of `per` records"""
    chunks = []
    for i in range(0, len(records), per):
        rs = records[i:i + per]
        offs, pos = [0], 0
        for r in rs:
            pos += len(r)
            offs.append(pos)
        chunks.append(struct.pack('<%dI' % len(offs), *offs) + b''.join(rs))
    head = struct.pack('<4sIIIIII', b'SVZ1', 0, len(records), 0, per, len(chunks), 0)
    pos = len(head) + 12 * len(chunks)
    table = b''
    for c in chunks:
        table += struct.pack('<QI', pos, len(c))
        pos += len(c)
    return head + table + b''.join(chunks)


def block(colour, shift=0, soft=False):
    px = {k: colour for k in range(64 + shift, 600 + shift)}
    if soft:
        px.update({k: colour[:3] + (90,) for k in range(700, 720)})   # under the cut: cleared
    return t.record(px)


def library(root):
    raw, big = os.path.join(root, 'raw'), os.path.join(root, 'big')
    os.makedirs(raw)
    os.makedirs(big)
    # volume 001 (no suffix): 100 a ground with 2 x 2 patterns, 101 a lit flame of 2 phases that blocks the path, 102 unused
    rec1 = [block((200, 200, 210, 255), k) for k in range(4)] + [block((250, 120, 20, 255), 0, True), block((250, 180, 40, 255), 3)]
    items1 = [t.entry(bytes([0]) + struct.pack('<H', 150), [t.group([1, 2, 3, 4], px=2, py=2)]),
              t.entry(bytes([15, 22]) + struct.pack('<HH', 3, 200), [t.group([5, 6], phases=2, anim=(1, 0, 0, [120] * 4))]),
              t.entry(b'', [t.group([1])])]
    open(os.path.join(raw, 'shelf.dat'), 'wb').write(t.dat_bytes(items1, [], [], []))
    open(os.path.join(big, 'shelf.sprz'), 'wb').write(sprz_bytes(rec1))
    # volume 004: 100 a ground, 101 an edge piece written with u16 sprite ids, 102 a 2 x 2 tree of two layers
    rec4 = [block((60, 50, 40, 255)), block((90, 30, 20, 255), 5)] + [block((30, 30, 30, 255), k) for k in range(8)]
    tree = bytearray([2, 2, 64, 2, 1, 1, 1, 1]) + struct.pack('<8I', *range(3, 11))
    items4 = [t.entry(bytes([0]) + struct.pack('<H', 110), [t.group([1])]),
              bytes([2]) + b'\xff' + u16_group([2]),
              bytes([12]) + b'\xff' + bytes(tree)]
    open(os.path.join(raw, 'shelf-004.dat'), 'wb').write(t.dat_bytes(items4, [], [], []))
    open(os.path.join(raw, 'shelf-004.sprz'), 'wb').write(sprz_bytes(rec4, per=3))
    return [raw, big], rec1


SYN_CHOICE = [('heaven_floor', 'sky', 'ground', 'test marble', [('001', 100)]),
              ('heaven_flame', 'sky', 'flat', 'test flame', [('001', 101)]),
              ('hell_base', 'hell', 'ground', 'test cobble', [('004', 100)]),
              ('hell_tree', 'hell', 'solid', 'test tree', [('004', 102)])]
SYN_BORDER = ('hell_base', 'test edge', '004', {n: 101 for n in G.BORDER_NAMES})


def synthetic_pair():
    recs = [t.record({0: t.RED, 1: t.RED, 40: (10, 20, 30, 255)}), t.record({5: (200, 100, 50, 128)})]
    items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([2])])]       # 100, 101
    base = t.good_parts()
    return recs, items, base[2], base[3], base[4]


def test_library_and_pair():
    root = tempfile.mkdtemp(prefix='realms_test_')
    c = t.Case()
    keep = (G.CHOICE, G.BORDER)
    G.CHOICE, G.BORDER = SYN_CHOICE, SYN_BORDER
    try:
        srcs, rec1 = library(root)
        ok(G.volume_files(srcs, '001')[1].endswith('shelf.sprz') and G.volume_files(srcs, '004')[0].endswith('shelf-004.dat'),
           'volumes found by their stem, dat and sprz in different folders')
        try:
            G.volume_files(srcs, '007')
            ok(False, 'a missing volume is refused')
        except G.LibraryError:
            ok(True, 'a missing volume is refused')
        lib = G.Library(srcs)
        found = lib.locate('004', [100, 101, 102])
        ok(G.fmt_text(found[101][2]) == 'new-a1-u0-g0' and G.fmt_text(found[102][2]) == 'new-a1-u1-g0',
           'the walker reads a volume that mixes formats thing by thing: %s' % {k: G.fmt_text(v[2]) for k, v in found.items()})
        ok(lib.vol('001')[1].record(5) == rec1[4] and lib.vol('001')[1].record(99) == b'', 'sprz records by id, blank past the end')
        spec, sums, ids = (os.path.join(root, n) for n in ('t.csv', 't.sums', 't.lua'))
        ok(G.cmd_table(srcs, True, spec=spec, sums=sums, first=102) == 0, 'table from the synthetic library')
        rows = G.read_table(spec)
        ok(len(rows) == 16 and [r['key'] for r in rows[:4]] == ['heaven_floor_a', 'heaven_flame_a', 'hell_base_a', 'hell_base_edge_n'],
           'one row per choice, the edges after the cobble')
        ok(G.table_errors(rows, first=102) == [], 'the synthetic table holds the rules: %s' % G.table_errors(rows, 102))
        byk = {r['key']: r for r in rows}
        fl, tr, fo = byk['heaven_flame_a'], byk['hell_tree_a'], byk['heaven_floor_a']
        ok((fo['px'], fo['py'], fo['speed'], fo['flags']) == ('2', '2', '150', 'ground:150'), 'the floor: 2 x 2 patterns, speed 150')
        ok((fl['phases'], fl['ms'], fl['light_level'], fl['light_color']) == ('2', '120', '3', '200') and 'blockpath' in fl['flags'],
           'the flame: two phases at 120 ms, its light, blockpath kept')
        ok((tr['w'], tr['h']) == ('2', '2') and int(tr['otb_flags']) == G.SOLID | G.PATH, 'the tree: 2 x 2, solid')
        ok(byk['hell_base_edge_s']['top_order'] == '1' and byk['hell_base_edge_s']['fmt'] == 'new-a1-u0-g0', 'edges: order 1, u16 ids')
        _f, g = lib.thing(tr)
        fr = G.thing_frames(lib.vol('004')[1], g)
        ok(len(fr) == 1 and fr[(0, 0, 0)].shape == (64, 64, 4) and set(np.unique(fr[(0, 0, 0)][..., 3])) <= {0, 255},
           'the tree: one 64 x 64 picture, layers drawn into one, hard alpha')
        fl_fr = G.thing_frames(lib.vol('001')[1], lib.thing(fl)[1])
        ok(not (fl_fr[(0, 0, 0)][..., 3] == 90).any() and len(fl_fr) == 2, 'the soft pixels under the cut are cleared')
        open(ids, 'w').write(G.ids_text(rows))
        ok('["hell_tree_a"] = {id = 4117, w = 2, h = 2, group = "decor", family = "hell_tree", piece = "a", walk = false}'
           in G.ids_text(rows), 'the ids file: key, id, size, group, family, walk')
        ok(G.check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, first=102) == 0, 'check --src on the synthetic library')
        recs, items, outfits, effects, missiles = synthetic_pair()
        dat, spr = c.pair(recs, items, outfits, effects, missiles)
        md5 = G.md5_of(dat)
        out = os.path.join(c.dir, 'out')
        kw = dict(want_md5=md5, first=102, expect=101, spec=spec, sums=sums, ids=ids)
        ok(G.build(dat, spr, out, srcs, **kw) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, srcs, spec=spec, first=102, sums=sums) == [], 'live: every row pixel for pixel: %s'
           % G.live(od, os_, srcs, spec=spec, first=102, sums=sums))
        ok(G.live(od, os_, None, spec=spec, first=102, sums=sums) == [], 'live without the library: sizes, flags, the sums')
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        new = cp.parse_dat(open(od, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 16, '16 items appended')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(G.live(dat, spr, None, spec=spec, first=102, sums=sums), 'live: the input pair is not the output')
        out2 = os.path.join(c.dir, 'out2')
        G.build(dat, spr, out2, srcs, **kw)
        ok(open(os.path.join(out2, 'Tibia.spr'), 'rb').read() == open(os_, 'rb').read() and
           open(os.path.join(out2, 'Tibia.dat'), 'rb').read() == open(od, 'rb').read(), 'same inputs, same pair')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o3'), srcs, **dict(kw, want_md5='0' * 32)), 'a dat that is not pair 97')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o3'), srcs, **dict(kw, expect=45378)), 'a wrong item count')
        # a changed sprite in the library: the sums and the table no longer agree
        p = os.path.join(srcs[1], 'shelf.sprz')
        good = open(p, 'rb').read()
        rec1b = list(rec1)
        rec1b[0] = block((10, 200, 10, 255))
        open(p, 'wb').write(sprz_bytes(rec1b))
        ok(G.check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, first=102) == 1, 'a changed sprite fails check --src')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o4'), srcs, **kw), 'a changed sprite')
        open(p, 'wb').write(good)
        # a thing that no longer ends where the table says
        bad = [dict(r) for r in rows]
        bad[0]['end'] = str(int(bad[0]['end']) + 1)
        try:
            lib2 = G.Library(srcs)
            lib2.thing(bad[0])
            ok(False, 'a thing off its table end is refused')
        except G.LibraryError:
            ok(True, 'a thing off its table end is refused')
    finally:
        G.CHOICE, G.BORDER = keep
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_repo, test_helpers, test_library_and_pair):
    f()
print('gen_library_realms_test: OK (%d checks)' % N[0])
