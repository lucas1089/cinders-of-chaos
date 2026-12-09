#!/usr/bin/env python3
"""Tests of gen_library_waterfalls.py (O942): the committed table, sums, ids file and wire table hold their rules; the 2 x 2 block
filter that halves a 64 px volume (hard alpha, no new colour); the shared library reader of gen_library_realms.py finds the sprite
size of a volume (32 or 64 px) and, with resync, steps over stray bytes between two things; on two synthetic library volumes (one of
64 px sprites) the rows by kind, the table, the sums, the wire rows, `check --src`, `build` / `live` on a small synthetic pair (every
row appended pixel for pixel, the append-only guard) and the refusals (another pair, a changed sprite). No library, no real pair:
python3 -I client/tools/sprites/gen_library_waterfalls_test.py (numpy, Pillow)."""
import os
import shutil
import struct
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_library_waterfalls as G  # noqa: E402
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
    ok(len(rows) == 64 and rows[0]['client_id'] == '48419' and rows[-1]['client_id'] == '48482', '64 items at 48419..48482')
    ok(rows[0]['server_id'] == '52419' and rows[-1]['server_id'] == '52482', 'server ids 52419..52482')
    ok(G.FIRST == G.EXPECT_ITEMS + 1 == 48419 and G.PAIR == 116, 'appended after the 48,418 items of pair 115, joins pair 116')
    sys.path.insert(0, os.path.join(G.ROOT, 'server', 'tools'))
    import client_pair
    ok(G.PAIR == client_pair.PAIR_WATERFALLS, 'the pair is client_pair.PAIR_WATERFALLS')
    ok(G.PAIR115_DAT_MD5 == '601bae9e5aea8fa4b44866f6704d0f3f', 'build takes the pair 115 dat only')
    ok(G.check(quiet=True) == 0, 'check passes on the repository')
    ok(G.cmd_gen(True, G.IDS_LUA, G.ids_text(rows), 'ids') == 0, 'the ids file is current')
    ok(G.cmd_gen(True, G.WIRE, G.wire_text(rows), 'wire') == 0, 'the wire table is current')
    text = open(G.SPEC, encoding='utf-8').read() + open(G.SUMS, encoding='utf-8').read()
    for word in ('png', 'gif', '.dat', '.spr', 'var/tmp', 'vault'):
        ok(word not in text.lower(), 'no file name or path in the table or the sums (%s)' % word)
    fams = {}
    for r in rows:
        fams[r['family']] = fams.get(r['family'], 0) + 1
    ok(fams == {'wf_classic': 10, 'wf_curtain': 9, 'wf_glacial': 11, 'wf_jade': 11, 'wf_night': 7, 'wf_nightglow': 10,
                'wf_swamp': 6}, 'the six sets and the night glow twin: %s' % fams)
    ok({r['cell'] for r in rows if r['vol'] == '013'} == {'64'} and {r['cell'] for r in rows if r['vol'] != '013'} == {'32'},
       'volume 013 is the 64 px one, halved')
    for r in rows:
        if '_fall' in r['key'] or '_stream_' in r['key'] or '_body_' in r['key']:
            ok(r['kind'] == 'solid' and int(r['otb_flags']) & 1, '%s: a fall blocks' % r['key'])
    ok([r['key'] for r in rows if r['kind'] == 'ground'] == ['wf_classic_pool'], 'the classic pool is the one walkable water')
    have = {(r['vol'], int(r['src_id'])) for r in rows}
    for dup in (('001', 16486), ('001', 16487), ('001', 16488)):
        ok(dup not in have, 'the swamp water pair 103 holds already is left out (%s:%d)' % dup)
    ok(not have & G.other_things(), 'no thing of another library table')
    wire = open(G.WIRE, encoding='utf-8').read().split('\n')[1:-1]
    anim = [r for r in rows if int(r['phases']) > 1]
    ok(len(wire) == len(anim) == 64 and all(not int(r['otb_flags']) & G.ANIM for r in rows),
       'the 64 animated rows are in the wire table, the table carries no FLAG_ANIMATION')
    ok(all(r['ms'] == '100' for r in anim), 'the phase durations kept (100 ms)')
    for mut, what in ((lambda r: r[1].update(client_id='9'), 'a hole in the ids'),
                      (lambda r: r[2].update(server_id='1'), 'a server id off the rule'),
                      (lambda r: r[9].update(flags=r[9]['flags'] + ' notwalkable'), 'a shallow pool that blocks'),
                      (lambda r: r[3].update(kind='flat', flags='notmoveable', otb_flags='0'), 'a fall that does not block'),
                      (lambda r: r[4].update(src='zz'), 'a src that is not 12 hex'),
                      (lambda r: r[5].update(name='Waterfall X'), 'a name in capitals'),
                      (lambda r: r[6].update(key=r[0]['key']), 'a key twice'),
                      (lambda r: r[7].update(w='9'), 'a canvas over 2 tiles'),
                      (lambda r: r[8].update(fmt='raw'), 'an unknown format'),
                      (lambda r: r[0].update(cell='48'), 'a sprite size of 48'),
                      (lambda r: r[-1].update(otb_flags=str(int(r[-1]['otb_flags']) | G.ANIM)), 'FLAG_ANIMATION in the table'),
                      (lambda r: r[10].update(src_id='1'), 'a thing that is not the choice')):
        bad = [dict(r) for r in rows]
        mut(bad)
        ok(G.table_errors(bad), what + ' is found')
    ok(G.table_errors(rows, others={('004', 40919)}), 'a thing of another library table is found')
    src = open(os.path.join(HERE, 'gen_library_waterfalls.py'), encoding='utf-8').read()
    ok('http' not in src and 'requests' not in src and 'urllib' not in src and 'subprocess' not in src,
       'no service, nothing run')


# ------------------------------------------------------------------------------------------------------------- the block filter
def test_halve():
    a = np.zeros((4, 6, 4), np.uint8)
    a[0:2, 0:2] = (10, 20, 30, 255)                  # a whole block: kept
    a[0, 2] = (200, 0, 0, 255)                       # one pixel of four: cleared
    a[2, 0], a[2, 1], a[3, 0] = (50, 50, 50, 255), (90, 90, 90, 255), (90, 90, 90, 255)   # the common colour wins
    a[2, 2], a[2, 3] = (60, 60, 60, 255), (20, 20, 20, 255)   # a tie: the darker
    a[0:2, 4:6] = (0, 100, 200, 120)                 # a soft block: alpha 144
    a[2, 4], a[3, 5] = (0, 100, 200, 255), (0, 100, 200, 100)   # alpha tie: the higher
    b = G.halve(a)
    ok(b.shape == (2, 3, 4), 'half the size')
    ok(tuple(b[0, 0]) == (10, 20, 30, 255) and b[0, 1, 3] == 0, 'a full block kept, a lone pixel cleared')
    ok(tuple(b[1, 0]) == (90, 90, 90, 255) and tuple(b[1, 1]) == (20, 20, 20, 255), 'the common colour, ties to the darker')
    ok(tuple(b[0, 2]) == (0, 100, 200, 144) and tuple(b[1, 2]) == (0, 100, 200, 255), 'alpha 144 / 255, ties to the higher')
    cols = {tuple(p[:3]) for p in a.reshape(-1, 4) if p[3]}
    ok({tuple(p[:3]) for p in b.reshape(-1, 4) if p[3]} <= cols, 'no new colour')
    ok(set(np.unique(b[..., 3]).tolist()) <= {0, 144, 255}, 'three alpha levels only')


# ------------------------------------------------------------------------------------------------------------- synthetic library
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


def synthetic_pair():
    recs = [t.record({0: t.RED, 1: t.RED, 40: (10, 20, 30, 255)}), t.record({5: (200, 100, 50, 128)})]
    items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([2])])]       # 100, 101
    base = t.good_parts()
    return recs, items, base[2], base[3], base[4]


def pic_record(img):
    """an spr record of an S x S RGBA picture"""
    flat = img.reshape(-1, 4)
    return t.record({k: tuple(int(c) for c in flat[k]) for k in range(len(flat)) if flat[k, 3]})


def big_pic(colour, shift=0):
    """a 64 x 64 picture drawn in whole 2 x 2 blocks, so its half is exact"""
    small = np.zeros((32, 32, 4), np.uint8)
    small[4 + shift:28, 6:26 - shift] = colour
    small[10, 8:12] = (255, 255, 255, 255)
    return np.repeat(np.repeat(small, 2, axis=0), 2, axis=1), small


def library(root):
    raw, big = os.path.join(root, 'raw'), os.path.join(root, 'big')
    os.makedirs(raw)
    os.makedirs(big)
    # volume 001 (32 px): 100 a pool ground of 2 phases, 101 a 2 x 1 fall of 2 phases, 102 a 2 x 2 foam, 103 unused;
    # stray bytes before thing 101 (as volume 005 has before 18038)
    blue = [t.record({k: (20, 60 + 10 * s, 200, 255) for k in range(32 * s, 32 * s + 800)}) for s in range(2)]
    fall = [t.record({k: (90 + 20 * s, 160, 230, 255) for k in range(64 + s * 32, 900 + s * 32)}) for s in range(4)]
    foam = [t.record({k: (230, 240, 250, 255 if k % 64 < 40 else 120) for k in range(200, 1000)}) for _s in range(4)]
    rec1 = blue + fall + foam
    durs = [100] * 4
    items1 = [t.entry(bytes([0]) + struct.pack('<H', 200), [t.group([1, 2], phases=2, anim=(1, 0, 0, durs))]),
              b'\xfd\xfd\xfd' + t.entry(b'', [t.group([3, 4, 5, 6], w=2, phases=2, anim=(1, 0, 0, durs))]),
              t.entry(bytes([1]), [t.group([7, 8, 9, 10], w=2, h=2)]),
              t.entry(b'', [t.group([1])])]
    open(os.path.join(raw, 'shelf.dat'), 'wb').write(t.dat_bytes(items1, [], [], []))
    open(os.path.join(big, 'shelf.sprz'), 'wb').write(sprz_bytes(rec1))
    # volume 013 (64 px): 100 a deep water of 2 phases, 101 a 2 x 1 fall of one phase
    w0, s0 = big_pic((30, 120, 110, 255))
    w1, s1 = big_pic((30, 130, 115, 255), 1)
    f0, f1 = big_pic((150, 220, 200, 255))[0], big_pic((140, 210, 190, 255), 2)[0]
    rec13 = [pic_record(x) for x in (w0, w1, f0, f1)]
    water = bytes([0]) + struct.pack('<H', 100) + bytes([12, 29]) + struct.pack('<H', 3)   # ground 100, notwalkable, minimap 3
    items13 = [t.entry(water, [t.group([1, 2], phases=2, anim=(1, 0, 0, durs))]),
               t.entry(b'', [t.group([3, 4], w=2)])]
    open(os.path.join(raw, 'shelf-013.dat'), 'wb').write(t.dat_bytes(items13, [], [], []))
    open(os.path.join(raw, 'shelf-013.sprz'), 'wb').write(sprz_bytes(rec13, per=3))
    return [raw, big], rec1, (s0, s1)


SYN_CHOICE = [('classic', '001', [('pool', 'ground', 100), ('fall_s', 'solid', 101), ('foam_s', 'flat', 102)]),
              ('jade', '013', [('water', 'void', 100), ('fall_s', 'solid', 101)])]


def test_reader(srcs):
    lib = R.Library(srcs)
    ok(lib.vol('001')[1].cell == 32 and lib.vol('013')[1].cell == 64, 'the sprite size of a volume found from its records')
    ok(lib.vol('013')[1].sprite(1).shape == (64, 64, 4), 'a 64 px volume gives 64 x 64 pictures')
    try:
        lib.locate('001', [101])
        ok(False, 'stray bytes between two things are refused without resync')
    except R.LibraryError:
        ok(True, 'stray bytes refused without resync')
    hit = R.Library(srcs, resync=True).locate('001', [100, 101, 102])
    d = lib.vol('001')[0]
    ok(sorted(hit) == [100, 101, 102] and d[hit[101][0] - 3:hit[101][0]] == b'\xfd\xfd\xfd' and hit[101][0] == hit[100][1] + 3,
       'with resync the thing after the stray bytes is found where it starts')
    try:
        R.thing_frames(lib.vol('013')[1], (1, 1, 1, 1, 1, 1, 1, [1], None))
        ok(False, 'the realms step refuses a 64 px volume')
    except R.LibraryError:
        ok(True, 'the realms step refuses a 64 px volume')


def test_library_and_pair():
    root = tempfile.mkdtemp(prefix='waterfalls_test_')
    c = t.Case()
    keep = G.CHOICE
    G.CHOICE = SYN_CHOICE
    try:
        srcs, rec1, smalls = library(root)
        test_reader(srcs)
        lib = G.library(srcs)
        spec, sums, ids, wire = (os.path.join(root, n) for n in ('t.csv', 't.sums', 't.lua', 'w.csv'))
        ok(G.cmd_table(srcs, True, spec=spec, sums=sums, first=102) == 0, 'table from the synthetic library')
        rows = G.read_table(spec)
        ok([r['key'] for r in rows] == ['wf_classic_pool', 'wf_classic_fall_s', 'wf_classic_foam_s', 'wf_jade_water',
                                        'wf_jade_fall_s'], 'one row per choice in its order')
        ok(G.table_errors(rows, first=102, others=set()) == [], 'the synthetic table holds the rules: %s'
           % G.table_errors(rows, 102, others=set()))
        byk = {r['key']: r for r in rows}
        po, fa, fo, jw, jf = (byk[k] for k in ('wf_classic_pool', 'wf_classic_fall_s', 'wf_classic_foam_s', 'wf_jade_water',
                                                 'wf_jade_fall_s'))
        ok((po['flags'], po['otb_flags'], po['phases'], po['ms']) == ('ground:200', '0', '2', '100'), 'the pool: walkable, 2 phases')
        ok((fa['w'], fa['h']) == ('2', '1') and int(fa['otb_flags']) == 5 and 'notwalkable' in fa['flags'], 'the fall: 2 x 1, blocks')
        ok((fo['w'], fo['h'], fo['otb_flags']) == ('2', '2', '0'), 'the foam: 2 x 2, walkable')
        ok(jw['cell'] == '64' and jw['flags'] == 'ground:100 notwalkable minimap:3' and (jw['w'], jw['h']) == ('1', '1'),
           'the 64 px water: one tile, a ground that blocks, its minimap colour')
        ok(jf['cell'] == '64' and (jf['w'], jf['h']) == ('2', '1'), 'the 64 px fall keeps its tiles')
        fr = G.thing_frames(lib.vol('013')[1], lib.thing(jw)[1])
        ok(fr[(0, 0, 0)].shape == (32, 32, 4) and (fr[(0, 0, 0)] == smalls[0]).all() and (fr[(0, 0, 1)] == smalls[1]).all(),
           'a 64 px picture halved to 32 px exactly')
        ff = G.thing_frames(lib.vol('013')[1], lib.thing(jf)[1])
        ok(ff[(0, 0, 0)].shape == (32, 64, 4), 'a 64 px 2 x 1 thing is 64 x 32 px')
        fm = G.thing_frames(lib.vol('001')[1], lib.thing(fo)[1])
        ok((fm[(0, 0, 0)][..., 3] == 144).any() and set(np.unique(fm[(0, 0, 0)][..., 3]).tolist()) <= {0, 144, 255},
           'the soft foam kept at alpha 144')
        open(ids, 'w').write(G.ids_text(rows))
        open(wire, 'w').write(G.wire_text(rows))
        ok('["wf_classic_fall_s"] = {id = 4103, w = 2, h = 1, group = "decor", family = "wf_classic", piece = "fall_s", walk = false, '
           'phases = 2}' in G.ids_text(rows), 'the ids file: key, id, size, group, family, walk, phases')
        ok(G.wire_text(rows) == 'server,client,animation,group\n4102,102,1,\n4103,103,1,\n4105,105,1,\n',
           'the wire table: the animated rows only')
        ok(G.check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=102, others=set()) == 0,
           'check --src on the library')
        recs, items, outfits, effects, missiles = synthetic_pair()
        dat, spr = c.pair(recs, items, outfits, effects, missiles)
        md5 = G.md5_of(dat)
        out = os.path.join(c.dir, 'out')
        kw = dict(want_md5=md5, first=102, expect=101, spec=spec, sums=sums, ids=ids, wire=wire, others=set())
        ok(G.build(dat, spr, out, srcs, **kw) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, srcs, spec=spec, first=102, sums=sums) == [], 'live: every row pixel for pixel: %s'
           % G.live(od, os_, srcs, spec=spec, first=102, sums=sums))
        ok(G.live(od, os_, None, spec=spec, first=102, sums=sums) == [], 'live without the library: sizes, flags, the sums')
        new = cp.parse_dat(open(od, 'rb').read())[2]
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 5, '5 items appended')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        msgs = []
        ok(G.dups(od, os_, srcs, log=msgs.append) == [(k, 102 + i) for i, k in enumerate(r2['key'] for r2 in rows)],
           'dups: every thing of the built pair is found at its id')
        ok(G.dups(dat, spr, srcs, log=msgs.append) == [], 'dups: none in the input pair')
        ok(G.live(dat, spr, None, spec=spec, first=102, sums=sums, assets=116), 'live: the input pair is not the output')
        msgs = []
        ok(G.live(dat, spr, None, spec=spec, first=102, sums=sums, log=msgs.append, assets=115) == [] and 'pending' in msgs[0],
           'live: a pair without the items is pending while PAIR_ASSETS < 116')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o3'), srcs, **dict(kw, want_md5='0' * 32)), 'a dat that is not pair 115')
        p = os.path.join(srcs[1], 'shelf.sprz')
        rec1b = list(rec1)
        rec1b[0] = t.record({k: (10, 200, 10, 255) for k in range(0, 900)})
        open(p, 'wb').write(sprz_bytes(rec1b))
        ok(G.check(srcs, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=102, others=set()) == 1,
           'a changed sprite fails check --src')
        refused(lambda: G.build(dat, spr, os.path.join(c.dir, 'o4'), srcs, **kw), 'a changed sprite')
    finally:
        G.CHOICE = keep
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_repo, test_halve, test_library_and_pair):
    f()
print('gen_library_waterfalls_test: OK (%d checks)' % N[0])
