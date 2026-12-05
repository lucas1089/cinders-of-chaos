#!/usr/bin/env python3
"""python3 -I client/tools/sprites/gen_item_packs_test.py : gen_item_packs.py (O866, pair 100) on synthetic packs and a synthetic
pair: both pack layouts (one folder an icon with its README; static / spritesheet / gif folders with one README), the frames of the
spritesheet and the GIF fallback when the spritesheet is drawn apart, hard alpha, one still phase for frames of one picture, the
same icon of two packs once (owned by OWNER_ORDER), a second picture under a taken key, the kind / stock / name rules and
NAME_CLASH, the table and sums, `check` with and without the packs, `build` (refusals: another pair, a picture off the sums; items
appended with the stock item's flags less market data, the pack durations, the append-only guard, same bytes twice) and `live`
(the built pair, a pair without the items pending or not); then the committed table, sums, wire rows and ids file. Synthetic
pictures only (CI uses the fx venv)."""
import io
import os
import shutil
import struct
import sys
from contextlib import redirect_stdout

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_item_packs as G  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402

FAILS = []


def ok(cond, msg):
    if not cond:
        FAILS.append(msg)
        print('FAIL:', msg)


def quiet(fn, *a, **kw):
    with redirect_stdout(io.StringIO()):
        return fn(*a, **kw)


def icon(colour, phase, n, shape=0):
    """a 32 px icon: a bar of `colour` whose glow grows with the phase; `shape` moves it"""
    a = np.zeros((32, 32, 4), np.uint8)
    a[6 + shape:26, 14:18] = colour + (255,)
    r = 1 + (phase * 4) // max(1, n - 1)
    a[16 - r:16 + r, 16 - r:16 + r] = (250, 240, 120, 255)
    return a


def sheet(path, frames):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(np.concatenate(frames, axis=1), 'RGBA').save(path)


def write_gif(path, frames, ms):
    """a GIF of RGBA frames with hard alpha: palette index 0 is the transparent colour"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pal_frames = []
    for f in frames:
        cols = sorted({tuple(int(v) for v in px[:3]) for px in f.reshape(-1, 4) if px[3]})
        idx = {c: i + 1 for i, c in enumerate(cols)}
        p = np.zeros(f.shape[:2], np.uint8)
        ys, xs = np.nonzero(f[..., 3])
        for y, x in zip(ys, xs):
            p[y, x] = idx[tuple(int(v) for v in f[y, x, :3])]
        im = Image.fromarray(p, 'P')
        palette = [0, 0, 0] + [v for c in cols for v in c]
        im.putpalette(palette + [0] * (768 - len(palette)))
        pal_frames.append(im)
    pal_frames[0].save(path, save_all=True, append_images=pal_frames[1:], duration=ms, loop=0, transparency=0, disposal=2,
                       optimize=False)


def one_folder_icon(folder, key, frames, ms):
    sheet(os.path.join(folder, key, key + '_spritesheet.png'), frames)
    open(os.path.join(folder, key, 'README.txt'), 'w').write(
        'X\n\nFrame durations (milliseconds, in order): %s\n' % ' '.join(str(m) for m in ms))


def packs(root):
    """four synthetic packs; returns ({key: frames as imported}, --src list)"""
    sw = os.path.join(root, 'p_swords')
    iron = [icon((150, 150, 160), i, 3) for i in range(3)]
    same = [icon((90, 200, 90), i, 4, 2) for i in range(4)]
    soft = [f.copy() for f in iron]
    soft[0][10, 15, 3] = 200                     # snapped to 255
    soft[1][3, 3] = (9, 9, 9, 60)                # snapped to 0
    one_folder_icon(sw, 'iron_sword', soft, [100, 100, 300])
    one_folder_icon(sw, 'same_sword', same, [80, 80, 80, 400])
    one_folder_icon(sw, 'rapier', [icon((200, 200, 220), i, 2, 4) for i in range(2)], [90, 90])
    kn = os.path.join(root, 'p_knight')
    one_folder_icon(kn, 'same_sword', same, [80, 80, 80, 400])          # the same pixels: once, owned by swords
    helm = [icon((120, 60, 30), i, 2, 6) for i in range(2)]
    one_folder_icon(kn, 'knight_helm', helm, [200, 200])
    open(os.path.join(kn, 'README.txt'), 'w').write('a pack\n')
    bo = os.path.join(root, 'p_boots')
    still = icon((60, 60, 200), 0, 1, 1)
    sheet(os.path.join(bo, 'static', 'boots', 'still_boots.png'), [still])
    glow = [icon((60, 200, 200), i, 2, 3) for i in range(2)]
    sheet(os.path.join(bo, 'static', 'boots', 'glow_boots.png'), glow[:1])
    sheet(os.path.join(bo, 'spritesheet', 'boots', 'glow_boots.png'), glow)
    flat = icon((200, 60, 200), 0, 1, 5)
    sheet(os.path.join(bo, 'static', 'boots', 'flat_boots.png'), [flat])
    sheet(os.path.join(bo, 'spritesheet', 'boots', 'flat_boots.png'), [flat] * 3)
    open(os.path.join(bo, 'README.txt'), 'w').write('PACK\n\n[boots]\n  glow_boots   2 frames: 150 150\n'
                                                     '  flat_boots   3 frames: 110 110 110\n  still_boots  static\n')
    se = os.path.join(root, 'p_sets')
    other = [icon((220, 120, 40), i, 2, 7) for i in range(2)]
    sheet(os.path.join(se, 'static', 'glow_boots.png'), other[:1])
    sheet(os.path.join(se, 'spritesheet', 'glow_boots.png'), [other[0]] * 3 + [other[1]])   # drawn apart from the GIF
    write_gif(os.path.join(se, 'gif', 'glow_boots.gif'), other, [120, 240])
    open(os.path.join(se, 'README.txt'), 'w').write('[set]\n  glow_boots  2 frames: 120 240\n')
    want = {'iron_sword': iron, 'same_sword': same, 'knight_helm': helm, 'still_boots': [still], 'glow_boots': glow,
            'flat_boots': [flat], 'glow_set_boots': other}
    return want, ['swords=' + sw, 'knight=' + kn, 'boots=' + bo, 'sets=' + se]


def synthetic(c):
    recs = [t.record({y * 32 + x: (120, 110, 100, 255) for y in range(10, 26) for x in range(8, 24)}),
            t.record({y * 32 + x: (180, 30, 30, 255) for y in range(8, 28) for x in range(12, 20)})]
    name = b'sword'
    market = struct.pack('<HHHH', 20, 3264, 3264, len(name)) + name + struct.pack('<HH', 0, 0)
    weapon = bytes([7, 17, 33]) + struct.pack('<H', 6) + bytes([34]) + market + bytes([254])  # multiuse pickupable cloth market usable
    boots = bytes([17, 33]) + struct.pack('<H', 8)                                            # pickupable, feet
    items = [t.entry(weapon, [t.group([1])]), t.entry(boots, [t.group([2])])]                  # 100, 101
    base = t.good_parts()
    return c.pair(recs, items, base[2], base[3], base[4])


def test_units():
    ok(G.name_of('rope', 'tools', 'tool') == 'Coiled Rope' and G.name_of('coat_of_plates', 'armor', 'robe') == 'Coat of Plates',
       'names: NAME_CLASH and small words')
    ok(G.name_of('captain', 'armor', 'armor') == 'Captain Armor' and G.name_of('augur_robe', 'armor', 'robe') == 'Augur Robe',
       'names: an armour key without an armour word ends in Armor')
    ok(G.kind_of('swords', 'knight_greatsword') == 'greatsword' and G.kind_of('maces', 'soul_gem_maul') == 'maul' and
       G.kind_of('tools', 'unlit_torch') == 'light' and G.kind_of('knight', 'paladin_sword') == 'sword' and
       G.kind_of('sets', 'arena_greaves') == 'boots' and G.kind_of('sets', 'candle_cowl') == 'hat' and
       G.kind_of('mage', 'stone_book') == 'spellbook' and G.kind_of('axes_maces', 'bell_mace') == 'club', 'kinds by category and words')
    ok(G.stock_of('tool', 'azurite_pickaxe') == 3456 and G.stock_of('tool', 'bucket') == 3003 and G.stock_of('container', 'x') == 2854,
       'stock items: the tool of the name, else the rope')
    a = np.zeros((32, 32, 4), np.uint8)
    a[1, 1] = (10, 20, 30, 127)
    a[2, 2] = (10, 20, 30, 128)
    p, soft = G.prepare(a)
    ok(soft == 2 and tuple(p[1, 1]) == (0, 0, 0, 0) and tuple(p[2, 2]) == (10, 20, 30, 255), 'hard alpha at 128, colour cleared')
    ok(G.readme_durations('[a]\n  x_y  2 frames: 10 20\n  z  static\n') == {'x_y': [10, 20], 'z': []}, 'README lines read')
    try:
        G.readme_durations('  x  3 frames: 10 20\n')
        ok(False, 'a README line of the wrong count is refused')
    except G.PackError:
        pass


def test_packs():
    c = t.Case()
    try:
        want, srcs = packs(os.path.join(c.dir, 'packs'))
        rows, drawn, st = G.collect(srcs)
        keys = [r['key'] for r in rows]
        ok(keys == ['iron_sword', 'rapier', 'same_sword', 'knight_helm', 'flat_boots', 'glow_boots', 'still_boots', 'glow_set_boots'],
           'items in CATEGORIES order, the shared icon once, a second picture keyed with its category word: %s' % keys)
        ok(st['icons'] == 9 and st['duplicates'] == 1 and st['snapped'] == 2 and st['collapsed'] == 1, 'stats: %s' % st)
        for k, fr in want.items():
            ok(len(drawn[k]) == len(fr) and all(np.array_equal(a, b) for a, b in zip(drawn[k], fr)), '%s frames as imported' % k)
        by = {r['key']: r for r in rows}
        ok(by['iron_sword']['ms'] == [100, 100, 300] and by['flat_boots']['frames'] == 1 and by['flat_boots']['ms'] == [] and
           by['still_boots']['frames'] == 1 and by['glow_set_boots']['ms'] == [120, 240], 'frames and durations')
        ok(by['glow_set_boots']['src'] == G.file_src(os.path.join(c.dir, 'packs', 'p_sets', 'gif', 'glow_boots.gif')),
           'the GIF is the source when the spritesheet is drawn apart')
        ok(by['rapier']['name'] == 'Duelling Rapier' and by['knight_helm']['kind'] == 'helmet' and by['same_sword']['stock'] == 3264,
           'name, kind and stock of the rows')
        ok([r['client_id'] for r in rows] == list(range(G.FIRST, G.FIRST + 8)) and
           all(r['server_id'] == r['client_id'] + 4000 for r in rows), 'ids from %d, server + 4000' % G.FIRST)
        ok(G.table_errors(rows) == [], 'the rows pass the table rules: %s' % G.table_errors(rows))
        try:
            G.collect(['swords=' + srcs[0].split('=')[1], 'swords=' + srcs[1].split('=')[1]])
            ok(False, 'a category twice is refused')
        except G.PackError:
            pass
        try:
            G.collect([srcs[0].split('=')[1]])
            ok(False, 'table needs CAT=DIR')
        except G.PackError:
            pass

        table, sums, wire, ids = (os.path.join(c.dir, n) for n in ('t.csv', 's.sums', 'w.csv', 'i.lua'))
        open(table, 'w').write(G.table_text(rows))
        open(sums, 'w').write(G.sums_text(rows, drawn))
        open(wire, 'w').write(G.wire_text(rows))
        open(ids, 'w').write(G.ids_text(rows))
        back = G.read_table(table)
        ok([dict(r, ms=list(r['ms'])) for r in back] == rows, 'the table reads back')
        ok(G.wire_text(rows).count('\n') == 1 + sum(r['frames'] > 1 for r in rows), 'wire rows: the animated ones')
        ok(G.check(None, table, sums, wire, ids) == [], 'check without the packs')
        ok(G.check(srcs, table, sums, wire, ids) == [], 'check with the packs: %s' % G.check(srcs, table, sums, wire, ids))
        open(wire, 'w').write('server,client,animation,group\n')
        ok(any('item_wire' in b or 'w.csv' in b for b in G.check(None, table, sums, wire, ids)), 'check: stale wire rows')
        open(wire, 'w').write(G.wire_text(rows))
        open(ids, 'w').write('x')
        ok(any('stale' in b for b in G.check(None, table, sums, wire, ids)), 'check: a stale ids file')
        open(ids, 'w').write(G.ids_text(rows))
        bad_rows = [dict(r) for r in rows]
        bad_rows[0]['kind'] = 'axe'
        ok(any('kind' in b for b in G.table_errors(bad_rows)), 'table: a kind off the rule')

        # the pair: items 100 (a weapon with market data) and 101 (boots); the rows go after 101 on these stock items
        dat, spr = synthetic(c)
        md5 = G.file_md5(dat)
        prow = [dict(r, client_id=102 + i, server_id=4102 + i, stock=101 if 'boots' in r['key'] else 100) for i, r in enumerate(rows)]
        ptab = os.path.join(c.dir, 'p.csv')
        open(ptab, 'w').write(G.table_text(prow))
        out = os.path.join(c.dir, 'out')
        try:
            quiet(G.build, dat, spr, out, [os.path.join(c.dir, 'packs')], ptab, sums, 'e' * 32, 101)
            ok(False, 'another pair is refused')
        except SystemExit as e:
            ok('refused' in str(e), 'another pair is refused: %s' % e)
        quiet(G.build, dat, spr, out, [os.path.join(c.dir, 'packs')], ptab, sums, md5, 101)
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, ptab, sums, pending_ok=False) == ([], []), 'live: the built pair holds every item: %s'
           % (G.live(od, os_, ptab, sums, pending_ok=False),))
        ok(G.live(dat, spr, ptab, sums, pending_ok=True) == ([], [r['client_id'] for r in prow]), 'live: a pair without the items is pending')
        bad, _p = G.live(dat, spr, ptab, sums, pending_ok=False)
        ok(len(bad) == 1 and 'not in it' in bad[0], 'live: a pair without the items once due: %s' % bad)
        import datspr
        import import_donor_things as idt
        nd = datspr.Dat(od)
        ok(nd.counts[0] == 101 + len(prow), 'the item count grows by the rows')
        nt = {x.id: x for x in idt.parse_dat(nd.data, idt.OUR_KINDS)['item']}
        iron = next(r for r in prow if r['key'] == 'iron_sword')
        names = [datspr.TABLE_NEW.get(b) for b, _v in nt[iron['client_id']].flags]
        ok(names == ['multiuse', 'pickupable', 'cloth', 'usable'], 'the stock flags less the market data: %s' % names)
        ti = nd.items[iron['client_id'] - 100]
        ok(ti.phases == 3 and tuple(ti.anim[:3]) == G.ANIM_HEAD and tuple(ti.anim[3]) == (100, 100, 100, 100, 300, 300),
           'animator async, forever, from phase 0, the pack durations')
        still = next(r for r in prow if r['key'] == 'still_boots')
        ok(nd.items[still['client_id'] - 100].phases == 1, 'a still icon has one phase')
        r = cp.check(od, os_, old=(dat, spr), new_only=True, auras=set(), monsters={})
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        out2 = os.path.join(c.dir, 'out2')
        quiet(G.build, dat, spr, out2, [os.path.join(c.dir, 'packs')], ptab, sums, md5, 101)
        ok(open(od, 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read()
           and open(os_, 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same bytes twice')
        txt = open(sums).read().replace(G.digest(drawn['rapier']), 'f' * 64)
        open(sums, 'w').write(txt)
        try:
            quiet(G.build, dat, spr, os.path.join(c.dir, 'out3'), [os.path.join(c.dir, 'packs')], ptab, sums, md5, 101)
            ok(False, 'build refuses a picture off the sums')
        except SystemExit as e:
            ok('rapier' in str(e), 'build refuses a picture off the sums: %s' % e)
    finally:
        shutil.rmtree(c.dir, ignore_errors=True)


def test_repo():
    bad = G.check()
    ok(bad == [], 'the committed table, sums, wire rows and ids file agree: %s' % bad[:5])
    rows = G.read_table()
    ok(len(rows) == 535 and rows[0]['client_id'] == 45497 and rows[-1]['client_id'] == 46031, '535 items, 45497..46031')
    ok(sum(r['frames'] > 1 for r in rows) == 512, '512 animated, 23 still')
    cats = {}
    for r in rows:
        cats[r['category']] = cats.get(r['category'], 0) + 1
    ok(not ({'mage', 'knight', 'axes_maces'} & set(cats)), 'the mixed packs repeat icons of the others only')
    text = (open(G.TABLE, encoding='utf-8').read() + open(G.SUMS, encoding='utf-8').read()).lower()
    ok('.gif' not in text and '.png' not in text and 'drive' not in text, 'no source file name in the committed files')


test_units()
test_packs()
test_repo()
print('gen_item_packs_test: %s' % ('OK' if not FAILS else '%d FAILED' % len(FAILS)))
sys.exit(1 if FAILS else 0)
