#!/usr/bin/env python3
"""Tests of gen_library_nature.py (O880): the committed table, sums, ids file and wire table hold their rules; the house rules of the
art (alpha 0 / 144 / 255, a lone pixel dropped, a mesh refused, a loop that does not close refused); on two synthetic library
volumes the rows by kind, the edge pieces after their ground, the table, the sums, the wire rows, `check --src`, `build` / `live` on
a small synthetic pair (every row appended pixel for pixel, the append-only guard) and the refusals (another pair, a changed
sprite). No library, no real pair: python3 -I client/tools/sprites/gen_library_nature_test.py (numpy, Pillow)."""
import os
import shutil
import struct
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_library_nature as G  # noqa: E402
import gen_library_realms as R  # noqa: E402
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
    ok(len(rows) == 200 and rows[0]['client_id'] == '46032' and rows[-1]['client_id'] == '46231', '200 items at 46032..46231')
    ok(rows[0]['server_id'] == '50032' and rows[-1]['server_id'] == '50231', 'server ids 50032..50231')
    ok(G.FIRST == G.EXPECT_ITEMS + 1 == 46032 and G.PAIR == 103, 'appended after the 46,031 items of pair 102, joins pair 103')
    ok(G.PAIR102_DAT_MD5 == 'f757d780682c692736929f3567747e6f', 'build takes the pair 102 dat only')
    ok(G.check(quiet=True) == 0, 'check passes on the repository')
    ok(G.cmd_gen(True, G.IDS_LUA, G.ids_text(rows), 'ids') == 0, 'the ids file is current')
    ok(G.cmd_gen(True, G.WIRE, G.wire_text(rows), 'wire') == 0, 'the wire table is current')
    text = open(G.SPEC, encoding='utf-8').read() + open(G.SUMS, encoding='utf-8').read()
    for word in ('png', 'gif', '.dat', '.spr', 'var/tmp', 'vault'):
        ok(word not in text.lower(), 'no file name or path in the table or the sums (%s)' % word)
    roles = {}
    for r in rows:
        roles[r['role']] = roles.get(r['role'], 0) + 1
    ok(roles == {'swamp': 104, 'water': 8, 'lava': 67, 'fire': 8, 'banner': 13}, 'the five roles: %s' % roles)
    edges = [r for r in rows if r['kind'] == 'border']
    ok(len(edges) == 12 * len(G.BORDERS), 'whole 12 piece edge sets only')
    for fam, bset, _w, _v, ids in G.BORDERS:
        got = [r['piece'] for r in edges if r['family'] == fam and r['piece'].startswith(bset + '_')]
        ok(got == ['%s_%s' % (bset, n) for n in G.BORDER_NAMES] and sorted(ids) == sorted(G.BORDER_NAMES),
           '%s %s: the 12 pieces in the planner order' % (fam, bset))
    for r in rows:
        if r['family'] in ('nat_lava', 'nat_redlava', 'nat_lavafall', 'nat_brazier', 'nat_flame', 'nat_firepit'):
            ok(int(r['light_level']) > 0, '%s keeps its light' % r['key'])
        if r['kind'] == 'void':
            ok(int(r['otb_flags']) & G.SOLID, '%s blocks (water and lava)' % r['key'])
    wire = open(G.WIRE, encoding='utf-8').read().split('\n')[1:-1]
    anim = [r for r in rows if int(r['phases']) > 1]
    ok(len(wire) == len(anim) == 105 and all(not int(r['otb_flags']) & G.ANIM for r in rows),
       'the 105 animated rows are in the wire table, the table carries no FLAG_ANIMATION')
    have = {(r['vol'], int(r['src_id'])) for r in rows}
    for dup in (('005', 14442), ('001', 7359), ('004', 21886), ('004', 26967), ('004', 26499), ('004', 26979)):
        ok(dup not in have, 'a thing pair 102 holds already is left out (%s:%d)' % dup)
    for mut, what in ((lambda r: r[1].update(client_id='9'), 'a hole in the ids'),
                      (lambda r: r[2].update(server_id='1'), 'a server id off the rule'),
                      (lambda r: r[0].update(flags=r[0]['flags'] + ' notwalkable'), 'a ground that blocks'),
                      (lambda r: r[4].update(src='zz'), 'a src that is not 12 hex'),
                      (lambda r: r[5].update(name='Swamp X'), 'a name in capitals'),
                      (lambda r: r[6].update(key=r[0]['key']), 'a key twice'),
                      (lambda r: r[7].update(w='9'), 'a canvas over 3 tiles'),
                      (lambda r: r[8].update(fmt='raw'), 'an unknown format'),
                      (lambda r: r[-1].update(otb_flags=str(int(r[-1]['otb_flags']) | G.ANIM)), 'FLAG_ANIMATION in the table'),
                      (lambda r: r[-1].update(otb_flags='4'), 'otb flags off the kind'),
                      (lambda r: r[10].update(src_id='1'), 'a thing that is not the choice')):
        bad = [dict(r) for r in rows]
        mut(bad)
        ok(G.table_errors(bad), what + ' is found')
    src = open(os.path.join(HERE, 'gen_library_nature.py'), encoding='utf-8').read()
    ok('http' not in src and 'requests' not in src and 'urllib' not in src and 'subprocess' not in src,
       'no service, nothing run')


# ------------------------------------------------------------------------------------------------------------- house rules
def test_rules():
    a = np.zeros((32, 32, 4), np.uint8)
    a[5:9, 5:9] = (9, 9, 9, 255)
    a[5, 10] = (8, 8, 8, 40)        # cleared
    a[6, 10] = (8, 8, 8, 100)       # glow 144
    a[7, 10] = (8, 8, 8, 230)       # 255
    a[20, 20] = (200, 0, 0, 255)    # a lone pixel inside: dropped
    a[0, 31] = (200, 0, 0, 255)     # a lone pixel on the edge: kept (it joins the next tile)
    b = G.prepare(a)
    ok(tuple(b[5, 10]) == (0, 0, 0, 0) and b[6, 10, 3] == 144 and b[7, 10, 3] == 255, 'alpha snapped to 0 / 144 / 255')
    ok(b[20, 20, 3] == 0 and b[0, 31, 3] == 255, 'a lone pixel inside the tile dropped, one on the edge kept')
    ok(set(np.unique(b[..., 3]).tolist()) <= {0, 144, 255}, 'three alpha levels only')
    m = np.zeros((32, 32, 4), np.uint8)
    m[2:30:2, 4:28] = (50, 60, 70, 255)
    ok(G.mesh(m) and not G.mesh(b), 'a picture with every second row empty is a mesh')
    row = dict(w=1, h=1, px=1, py=1, phases=1)
    ok(G.picture_problems({(0, 0, 0): m}, row), 'a mesh is refused')
    ok(G.picture_problems({(0, 0, 0): np.zeros((32, 32, 4), np.uint8)}, row), 'an empty picture is refused')
    soft = b.copy()
    soft[10, 10] = (1, 1, 1, 77)
    ok(G.picture_problems({(0, 0, 0): soft}, row), 'an alpha off the three levels is refused')
    # a loop: four phases that move step by step and come back, against one whose last phase jumps away
    def ph(k):
        p = np.zeros((32, 32, 4), np.uint8)
        p[4:20, 4 + k:12 + k] = (100, 50, 20, 255)
        return p
    good = {(0, 0, f): ph(s) for f, s in enumerate((0, 2, 4, 2))}
    bad = {(0, 0, f): ph(s) for f, s in enumerate((0, 3, 6, 9))}       # walks away and never comes back
    r4 = dict(row, phases=4)
    ok(G.picture_problems(good, r4) == [], 'a loop that comes back passes: %s' % G.picture_problems(good, r4))
    ok(G.picture_problems(bad, r4), 'a loop whose last phase jumps away is refused')
    ok(G.otb_of('border', 'notmoveable') == (0, G.ONTOP, 1), 'a border is on top, order 1')
    ok(G.otb_of('void', 'ground:100 notwalkable') == (1, G.SOLID, 0), 'water and lava are grounds that block')
    ok(G.otb_of('solid', 'bottom blockmissile notmoveable notwalkable blockpath') == (0, G.ONTOP | G.SOLID | G.PATH | G.MISSILE, 2),
       'a banner: bottom order 2, blocks, no animation flag')
    ok(G.dat_flags('flat', {'blockpath': True, 'light': (3, 206)}, 0) == 'notmoveable blockpath light:3:206',
       'a fire pit keeps blockpath and its light')


# ------------------------------------------------------------------------------------------------------------- synthetic library
def u16_group(sprites):
    return bytes([1, 1, 1, 1, 1, 1, 1]) + struct.pack('<%dH' % len(sprites), *sprites)


def sprz_bytes(records, per=2):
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
        px.update({k: colour[:3] + (90,) for k in range(700, 720)})   # a soft glow: snapped to 144
    return t.record(px)


def library(root):
    raw, big = os.path.join(root, 'raw'), os.path.join(root, 'big')
    os.makedirs(raw)
    os.makedirs(big)
    # volume 001: 100 a bog ground with 2 x 2 patterns, 101 a lit flame of 2 phases with a soft glow, 102 unused
    rec1 = [block((40, 60, 30, 255), k) for k in range(4)] + [block((250, 120, 20, 255), 0, True), block((250, 180, 40, 255), 3)]
    items1 = [t.entry(bytes([0]) + struct.pack('<H', 150), [t.group([1, 2, 3, 4], px=2, py=2)]),
              t.entry(bytes([15, 22]) + struct.pack('<HH', 3, 200), [t.group([5, 6], phases=2, anim=(1, 0, 0, [120] * 4))]),
              t.entry(b'', [t.group([1])])]
    open(os.path.join(raw, 'shelf.dat'), 'wb').write(t.dat_bytes(items1, [], [], []))
    open(os.path.join(big, 'shelf.sprz'), 'wb').write(sprz_bytes(rec1))
    # volume 004: 100 a lava ground (it blocks), 101 a 2 x 2 brazier of two layers, 102..113 edge pieces written with u16 sprite ids
    rec4 = [block((220, 80, 10, 255)), block((90, 30, 20, 255), 5)] + [block((30, 30, 30, 255), k) for k in range(8)]
    tree = bytearray([2, 2, 64, 2, 1, 1, 1, 1]) + struct.pack('<8I', *range(3, 11))
    items4 = [t.entry(bytes([0]) + struct.pack('<H', 110), [t.group([1])]),
              bytes([12]) + b'\xff' + bytes(tree)] + [bytes([2]) + b'\xff' + u16_group([2])] * 12
    open(os.path.join(raw, 'shelf-004.dat'), 'wb').write(t.dat_bytes(items4, [], [], []))
    open(os.path.join(raw, 'shelf-004.sprz'), 'wb').write(sprz_bytes(rec4, per=3))
    return [raw, big], rec1


SYN_CHOICE = [('nat_bog', 'swamp', 'ground', 'test bog', [('001', 100)]),
              ('nat_flame', 'fire', 'flat', 'test flame', [('001', 101)]),
              ('nat_lava', 'lava', 'void', 'test molten', [('004', 100)]),
              ('nat_brazier', 'fire', 'solid', 'test brazier', [('004', 101)])]
SYN_BORDERS = [('nat_bog', 'edge', 'test edge', '004', {n: 102 + k for k, n in enumerate(G.BORDER_NAMES)})]


def synthetic_pair():
    recs = [t.record({0: t.RED, 1: t.RED, 40: (10, 20, 30, 255)}), t.record({5: (200, 100, 50, 128)})]
    items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([2])])]       # 100, 101
    base = t.good_parts()
    return recs, items, base[2], base[3], base[4]


def test_library_and_pair():
    root = tempfile.mkdtemp(prefix='nature_test_')
    c = t.Case()
    keep = (G.CHOICE, G.BORDERS)
    G.CHOICE, G.BORDERS = SYN_CHOICE, SYN_BORDERS
    try:
        srcs, rec1 = library(root)
        lib = R.Library(srcs)
        spec, sums, ids, wire = (os.path.join(root, n) for n in ('t.csv', 't.sums', 't.lua', 'w.csv'))
        ok(G.cmd_table(srcs, True, spec=spec, sums=sums, first=102) == 0, 'table from the synthetic library')
        rows = G.read_table(spec)
        ok(len(rows) == 16 and [r['key'] for r in rows[:3]] == ['nat_bog_a', 'nat_bog_edge_n', 'nat_bog_edge_e'],
           'one row per choice, the edges right after their ground')
        ok(G.table_errors(rows, first=102) == [], 'the synthetic table holds the rules: %s' % G.table_errors(rows, 102))
        byk = {r['key']: r for r in rows}
        fo, fl, lv, br = byk['nat_bog_a'], byk['nat_flame_a'], byk['nat_lava_a'], byk['nat_brazier_a']
        ok((fo['px'], fo['py'], fo['speed'], fo['flags']) == ('2', '2', '150', 'ground:150'), 'the bog: 2 x 2 patterns, speed 150')
        ok((fl['phases'], fl['ms'], fl['light_level'], fl['light_color']) == ('2', '120', '3', '200') and 'blockpath' in fl['flags'],
           'the flame: two phases at 120 ms, its light, blockpath kept')
        ok(lv['flags'] == 'ground:110 notwalkable' and int(lv['otb_flags']) == G.SOLID, 'the lava: a ground that blocks')
        ok((br['w'], br['h']) == ('2', '2') and int(br['otb_flags']) == G.SOLID | G.PATH, 'the brazier: 2 x 2, solid')
        fr = G.thing_frames(lib.vol('001')[1], lib.thing(fl)[1])
        ok(len(fr) == 2 and (fr[(0, 0, 0)][..., 3] == 144).sum() == 20, 'the soft glow kept at alpha 144')
        open(ids, 'w').write(G.ids_text(rows))
        open(wire, 'w').write(G.wire_text(rows))
        ok('["nat_brazier_a"] = {id = 4117, w = 2, h = 2, group = "decor", family = "nat_brazier", piece = "a", walk = false}'
           in G.ids_text(rows), 'the ids file: key, id, size, group, family, walk')
        ok('["nat_flame_a"] = {id = 4115, w = 1, h = 1, group = "decor", family = "nat_flame", piece = "a", lit = true, phases = 2}'
           in G.ids_text(rows), 'the ids file: lit and phases')
        ok(G.wire_text(rows) == 'server,client,animation,group\n4115,115,1,\n', 'the wire table: the animated row only')
        ok(G.check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=102) == 0, 'check --src on the library')
        recs, items, outfits, effects, missiles = synthetic_pair()
        dat, spr = c.pair(recs, items, outfits, effects, missiles)
        md5 = G.md5_of(dat)
        out = os.path.join(c.dir, 'out')
        kw = dict(want_md5=md5, first=102, expect=101, spec=spec, sums=sums, ids=ids, wire=wire)
        ok(G.build(dat, spr, out, srcs, **kw) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, srcs, spec=spec, first=102, sums=sums) == [], 'live: every row pixel for pixel: %s'
           % G.live(od, os_, srcs, spec=spec, first=102, sums=sums))
        ok(G.live(od, os_, None, spec=spec, first=102, sums=sums) == [], 'live without the library: sizes, flags, the sums')
        new = cp.parse_dat(open(od, 'rb').read())[2]
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 16, '16 items appended')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(G.live(dat, spr, None, spec=spec, first=102, sums=sums, assets=103), 'live: the input pair is not the output')
        msgs = []
        ok(G.live(dat, spr, None, spec=spec, first=102, sums=sums, log=msgs.append, assets=102) == [] and 'pending' in msgs[0],
           'live: a pair without the items is pending while PAIR_ASSETS < 103')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o3'), srcs, **dict(kw, want_md5='0' * 32)), 'a dat that is not pair 102')
        p = os.path.join(srcs[1], 'shelf.sprz')
        rec1b = list(rec1)
        rec1b[0] = block((10, 200, 10, 255))
        open(p, 'wb').write(sprz_bytes(rec1b))
        ok(G.check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=102) == 1, 'a changed sprite fails check --src')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o4'), srcs, **kw), 'a changed sprite')
    finally:
        G.CHOICE, G.BORDERS = keep
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_repo, test_rules, test_library_and_pair):
    f()
print('gen_library_nature_test: OK (%d checks)' % N[0])
