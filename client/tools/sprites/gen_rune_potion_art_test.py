#!/usr/bin/env python3
"""python3 -I client/tools/sprites/gen_rune_potion_art_test.py : gen_rune_potion_art.py (O846, pair 95) on synthetic GIFs and a
synthetic pair: the source found by the digest of the file, the GIF's own frames and timing, the recolour (only the hue
window turns), the house rules, `make` (refusals: another pair, a missing source, a table that does not match the GIF),
`build` (items animated in place: flags kept, one duration a phase, the append-only guard, same bytes twice) and `live`
(the animated form, the still form pending or not); `check` on synthetic lists; then the committed table, sums and wire
rows against the server's rune and potion lists. Synthetic pictures only (CI uses the fx venv)."""
import colorsys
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
import gen_rune_potion_art as G  # noqa: E402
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


def stone(glow, phase, n):
    """a 32 px rune: a grey stone, a glyph of colour `glow` that grows with the phase"""
    a = np.zeros((32, 32, 4), np.uint8)
    yy, xx = np.mgrid[0:32, 0:32]
    body = (xx - 16) ** 2 + (yy - 18) ** 2 <= 100
    a[body] = (110, 105, 100, 255)
    r = 2 + (phase * 5) // max(1, n - 1)
    glyph = (xx - 16) ** 2 + (yy - 18) ** 2 <= r * r
    a[glyph] = glow + (255,)
    return a


def write_gif(path, frames, ms):
    """a GIF of RGBA frames with hard alpha: palette index 0 is the transparent colour"""
    pal_frames = []
    for f in frames:
        cols = sorted({tuple(int(v) for v in px[:3]) for px in f.reshape(-1, 4) if px[3]})
        idx = {c: i + 1 for i, c in enumerate(cols)}
        p = np.zeros(f.shape[:2], np.uint8)
        for y in range(f.shape[0]):
            for x in range(f.shape[1]):
                if f[y, x, 3]:
                    p[y, x] = idx[tuple(int(v) for v in f[y, x, :3])]
        im = Image.fromarray(p, 'P')
        palette = [0, 0, 0] + [v for c in cols for v in c]
        im.putpalette(palette + [0] * (768 - len(palette)))
        pal_frames.append(im)
    pal_frames[0].save(path, save_all=True, append_images=pal_frames[1:], duration=ms, loop=0, transparency=0,
                       disposal=2, optimize=False)


def synthetic(c):
    recs = [t.record({y * 32 + x: (120, 110, 100, 255) for y in range(10, 26) for x in range(8, 24)}),   # 1 a rune still
            t.record({y * 32 + x: (180, 30, 30, 255) for y in range(8, 28) for x in range(12, 20)}),    # 2 a potion still
            t.record({y * 32 + x: (30, 30, 180, 255) for y in range(8, 28) for x in range(12, 20)})]    # 3 untouched
    stack = bytes([4, 17])                                            # 10.98: stackable, pickupable
    light = stack + bytes([22]) + struct.pack('<HH', 3, 215)          # and a light
    items = [t.entry(stack, [t.group([1])]),                          # 100 rune
             t.entry(light, [t.group([2])]),                          # 101 potion with a light
             t.entry(stack, [t.group([3])])]                          # 102 not in the table
    base = t.good_parts()
    return c.pair(recs, items, base[2], base[3], base[4])


def hue_of(px):
    return colorsys.rgb_to_hsv(*(np.array(px[:3]) / 255.0))[0] * 360


def test_units():
    ok(G.parse_recolor('') is None and G.parse_recolor('270-320:-175') == (270, 320, -175), 'recolor cells parse')
    for bad in ('270-320', '320-270:+10', '0-400:+5', '10-20:+0', 'x'):
        try:
            G.parse_recolor(bad)
            ok(False, 'recolor %r is refused' % bad)
        except ValueError:
            pass
    f = stone((160, 60, 220), 3, 4)                                   # purple glyph (hue ~ 280) on a grey stone
    g = G.recolor(f, (260, 300, -175))
    ok(abs(hue_of(g[18, 16]) - ((hue_of(f[18, 16]) - 175) % 360)) < 2, 'the glyph turns by the delta')
    ok(tuple(g[9, 16]) == tuple(f[9, 16]), 'the grey stone stays')
    ok(np.array_equal(G.recolor(f, (0, 40, 90)), f), 'a hue outside the window stays')
    ok(np.array_equal(g, G.recolor(f, (260, 300, -175))), 'the recolour is deterministic')
    fr = [stone((200, 60, 30), i, 4) for i in range(4)]
    ok(G.house_rules(fr, [90, 90, 90, 270]) == [], 'a good look passes')
    soft = [x.copy() for x in fr]
    soft[1][18, 16, 3] = 128
    ok(any('soft alpha' in b for b in G.house_rules(soft, [90] * 4)), 'soft alpha is refused')
    ok(any('nothing moves' in b for b in G.house_rules([fr[0], fr[0]], [90, 90])), 'a look that does not move is refused')
    ok(any('duration' in b for b in G.house_rules(fr, [10, 90, 90, 90])), 'a duration under 50 ms is refused')
    ok(any('frames' in b for b in G.house_rules(fr[:1], [90])), 'one frame is refused')


def test_pair():
    c = t.Case()
    try:
        dat, spr = synthetic(c)
        md5 = G.file_md5(dat)
        pack = os.path.join(c.dir, 'pack', 'deep')
        os.makedirs(pack)
        rune = [stone((160, 60, 220), i, 5) for i in range(5)]
        pot = [stone((220, 40, 40), i, 3) for i in range(3)]
        write_gif(os.path.join(pack, 'a.gif'), rune, [180, 90, 90, 90, 450])
        write_gif(os.path.join(pack, 'b.gif'), pot, [90, 90, 270])
        fr, ms = G.gif_frames(os.path.join(pack, 'a.gif'))
        ok(len(fr) == 5 and ms == [180, 90, 90, 90, 450] and all(np.array_equal(x, y) for x, y in zip(fr, rune)),
           'the GIF reads back frame for frame with its durations')
        srcs = G.find_sources([os.path.join(c.dir, 'pack')])
        sa, sb = G.file_src(os.path.join(pack, 'a.gif')), G.file_src(os.path.join(pack, 'b.gif'))
        ok(set(srcs) == {sa, sb}, 'the sources are found by digest in any sub folder')

        rows = [dict(n=1, client_id=100, server_id=2268, kind='rune', name='Test Rune', src=sa, recolor='260-300:-175',
                     frames=5, ms=[180, 90, 90, 90, 450]),
                dict(n=2, client_id=101, server_id=32085, kind='potion', name='test potion', src=sb, recolor='',
                     frames=3, ms=[90, 90, 270])]
        table, sums, wire = (os.path.join(c.dir, n) for n in ('t.csv', 's.sums', 'w.csv'))
        open(table, 'w').write(G.table_text(rows))
        ok(G.read_table(table) == rows, 'the table reads back')
        lines, drawn, bad = G.make(dat, spr, [c.dir], table, md5)
        ok(bad == [] and [ln[0] for ln in lines] == [100, 101], 'make: both looks pass: %s' % bad)
        ok(not np.array_equal(drawn[100][4], rune[4]) and np.array_equal(drawn[101][2], pot[2]),
           'the rune is recoloured, the potion is not')
        open(sums, 'w').write(G.sums_text(lines))
        ok(set(G.read_sums(sums)) == {100, 101}, 'the sums read back')
        try:
            G.make(dat, spr, [c.dir], table, 'e' * 32)
            ok(False, 'another pair is refused')
        except SystemExit:
            pass
        _l, _d, bad = G.make(dat, spr, [os.path.join(c.dir, 'nothing')], table, md5)
        ok(len(bad) == 2 and all('no GIF' in b for b in bad), 'a missing source is named: %s' % bad)
        open(table, 'w').write(G.table_text([dict(rows[0], ms=[90] * 5), rows[1]]))
        _l, _d, bad = G.make(dat, spr, [c.dir], table, md5)
        ok(any('the GIF plays' in b for b in bad), 'a table that does not match the GIF is refused')
        open(table, 'w').write(G.table_text(rows))

        out = os.path.join(c.dir, 'out')
        quiet(G.build, dat, spr, out, [c.dir], table, sums, md5)
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, table, sums, pending_ok=False) == ([], []), 'live: the built pair holds every look')
        ok(G.live(dat, spr, table, sums, pending_ok=True) == ([], [100, 101]), 'live: the still pair is pending')
        bad, _p = G.live(dat, spr, table, sums, pending_ok=False)
        ok(len(bad) == 2 and all('one phase' in b for b in bad), 'live: the still pair once due: %s' % bad)
        old = {x.id: x for x in cp.parse_dat(open(dat, 'rb').read())[2]['item']}
        new = {x.id: x for x in cp.parse_dat(open(od, 'rb').read())[2]['item']}
        for cid in (100, 101, 102):
            ok(new[cid].flags == old[cid].flags, 'item %d keeps its flag bytes' % cid)
        ok(new[100].groups[0].phases == 5 and new[101].groups[0].phases == 3 and new[102].groups[0].phases == 1,
           'phases: 5, 3, and the untouched item 1')
        import datspr
        nd = datspr.Dat(od)
        ok(nd.items[0].anim[:3] == G.ANIM_HEAD and tuple(nd.items[0].anim[3]) == (180, 180, 90, 90, 90, 90, 90, 90, 450, 450),
           'animator async, forever, from phase 0, the GIF durations (min = max)')
        r = cp.check(od, os_, auras={2}, monsters={}, old=(dat, spr), allow_changed=cp.parse_allow('item:100-101'))
        ok(r.ok, 'the append-only guard passes with the two items allowed to change: ' + r.text())
        ok(not cp.check(od, os_, auras={2}, monsters={}, old=(dat, spr)).ok, 'without the allowance the guard sees them')
        out2 = os.path.join(c.dir, 'out2')
        quiet(G.build, dat, spr, out2, [c.dir], table, sums, md5)
        ok(open(od, 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read()
           and open(os_, 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same bytes twice')
        open(sums, 'w').write(G.sums_text([lines[0], (101, lines[1][1], 'f' * 64)]))
        try:
            quiet(G.build, dat, spr, os.path.join(c.dir, 'out3'), [c.dir], table, sums, md5)
            ok(False, 'build refuses looks that differ from the sums')
        except SystemExit as e:
            ok('differ' in str(e), 'build refuses looks that differ from the sums: %s' % e)

        # check without a pair, on synthetic lists
        open(sums, 'w').write(G.sums_text(lines))
        open(wire, 'w').write('server,client,animation,group\n2268,100,1,\n32085,101,1,\n')
        runes, pots = {2268: 'Test Rune'}, {32085: (101, 'test potion')}
        ok(G.check(table, sums, wire, runes, pots) == [], 'check: table, sums, wire and lists agree: %s'
           % G.check(table, sums, wire, runes, pots))
        bad = G.check(table, sums, wire, {2268: 'Test Rune', 2269: 'Other Rune'}, pots)
        ok(any('no look' in b for b in bad), 'check: a rune the vendors sell with no look')
        open(wire, 'w').write('server,client,animation,group\n2268,100,0,\n')
        bad = G.check(table, sums, wire, runes, pots)
        ok(any('animation 0' in b for b in bad) and any('item 101' in b for b in bad), 'check: a wire row off, a node missing')
        open(table, 'w').write(G.table_text([rows[0], dict(rows[1], src=sa, recolor='260-300:-175')]))
        ok(any('same look' in b for b in G.check(table, sums, wire, runes, pots)), 'check: two items on one look')
    finally:
        shutil.rmtree(c.dir, ignore_errors=True)


def test_repo():
    bad = G.check()
    ok(bad == [], 'the committed table, sums and wire rows agree with the server lists: %s' % bad)
    rows = G.read_table()
    ok(sum(r['kind'] == 'rune' for r in rows) == 36 and sum(r['kind'] == 'potion' for r in rows) == 12,
       '36 runes and 12 Everfull potions')
    ok(sum(bool(r['recolor']) for r in rows) == 4, 'four recolours (three walls and the poison bomb)')
    text = open(G.TABLE, encoding='utf-8').read().lower() + open(G.SUMS, encoding='utf-8').read().lower()
    ok('.gif' not in text and '.png' not in text, 'no source file name in the committed files')


test_units()
test_pair()
test_repo()
print('gen_rune_potion_art_test: %s' % ('OK' if not FAILS else '%d FAILED' % len(FAILS)))
sys.exit(1 if FAILS else 0)
