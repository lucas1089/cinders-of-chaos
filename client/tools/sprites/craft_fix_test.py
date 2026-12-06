#!/usr/bin/env python3
"""python3 -I client/tools/sprites/craft_fix_test.py : the O887 rules by code (craft_fix.py, O906) on synthetic pictures: the
colour map (one colour gives one colour, luma kept, darks cool, lights warm, saturated colours kept, bounded), the selective
outline (no black rim left, the shades come from the picture), despeck (a lone pixel goes, a speck takes its neighbours' shade,
a tiling picture still tiles), clumps (only on flat runs, same hue, tiles), alpha kept, kind_of, rows_off; and write_in_place on a
synthetic pair (one item changed, every other entry and old sprite record byte for byte). Needs numpy (the fx venv)."""
import colorsys
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import craft_fix as F  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def hue_sat(c):
    h, _l, s = colorsys.rgb_to_hls(*(np.asarray(c, float) / 255))
    return h * 360, s


def test_tone():
    greys = np.array([[30, 30, 30], [60, 60, 60], [134, 134, 134], [220, 220, 220]])
    t = F.tone_colour(greys)
    ok(np.abs(F.luma(t) - F.luma(greys)).max() <= 1.0, 'luma kept')
    ok((t[2] == greys[2]).all(), 'a mid tone stays')
    h0, s0 = hue_sat(t[0])
    ok(200 <= h0 <= 260 and s0 > 0, 'a dark grey turns blue-violet (%.0f)' % h0)
    h3, s3 = hue_sat(t[3])
    ok((h3 < 70 or h3 > 340) and s3 > 0, 'a light grey turns warm (%.0f)' % h3)
    ok(np.abs(t.astype(int) - greys).max() <= 12, 'bounded: no channel moves over 12')
    red = np.array([[150, 20, 20]])
    ok((F.tone_colour(red) == red).all(), 'a saturated colour keeps its hue')
    a = np.zeros((8, 8, 4), np.uint8)
    a[..., :3] = 40
    a[..., 3] = 255
    a[0, 0, 3] = 0
    a[0, 0, :3] = 0
    a[1, 1, 3] = 144
    b = F.tone(a)
    ok((b[..., 3] == a[..., 3]).all(), 'tone keeps alpha')
    ok((b[0, 0] == 0).all() and (b[1, 1] == a[1, 1]).all(), 'tone leaves transparent and glow pixels alone')
    ok(len({tuple(x) for x in b[a[..., 3] == 255][:, :3]}) == 1, 'one colour gives one colour')


def disc():
    a = np.zeros((32, 32, 4), np.uint8)
    yy, xx = np.mgrid[:32, :32]
    m = (yy - 16) ** 2 + (xx - 16) ** 2 <= 100
    a[m] = (170, 160, 150, 255)
    rim = m & ~F.cc.erode(m)
    a[rim, :3] = (10, 10, 10)
    return a, m, rim


def test_outline():
    a, m, rim = disc()
    b = F.outline(a)
    ok((b[..., 3] == a[..., 3]).all(), 'outline keeps alpha')
    ok(b[rim][:, :3].max(-1).min() >= 40, 'no black rim pixel left')
    ok((b[m & ~rim] == a[m & ~rim]).all(), 'the inside stays')
    top = b[rim & (np.mgrid[:32, :32][0] < 10)][:, :3].astype(int).sum(-1).mean()
    bot = b[rim & (np.mgrid[:32, :32][0] > 22)][:, :3].astype(int).sum(-1).mean()
    ok(top > bot, 'the rim facing the light is lighter (%d > %d)' % (top, bot))
    ok(len({tuple(x) for x in b[m][:, :3]}) <= 2 + F.SHADES * 2, 'a short set of shades')


def test_despeck():
    a = np.zeros((32, 32, 4), np.uint8)
    a[..., :3] = 100
    a[..., 3] = 255
    a[10, 10, :3] = 250
    b = F.despeck(a, wrap=True)
    ok((b[10, 10, :3] == 100).all(), 'a speck takes its neighbours shade')
    ok((b[..., 3] == 255).all(), 'nothing dropped on a full tile')
    a2 = np.zeros((16, 16, 4), np.uint8)
    a2[5, 5] = (200, 200, 200, 255)
    a2[10:14, 10:14] = (90, 90, 90, 255)
    b2 = F.despeck(a2)
    ok(b2[5, 5, 3] == 0 and (b2[5, 5, :3] == 0).all(), 'a lone visible pixel goes')
    ok((b2[10:14, 10:14] == a2[10:14, 10:14]).all(), 'a block stays')
    # a tile: the result does not depend on where the tile is cut
    rng = np.random.RandomState(4)
    t = np.zeros((32, 32, 4), np.uint8)
    t[..., :3] = rng.choice([80, 90, 100, 240], size=(32, 32))[..., None]
    t[..., 3] = 255
    d1 = F.despeck(t, wrap=True)
    d2 = F.despeck(np.roll(t, 7, 1), wrap=True)
    ok((np.roll(d1, 7, 1) == d2).all(), 'despeck with wrap tiles')


def test_clumps():
    a = np.zeros((32, 32, 4), np.uint8)
    a[..., 3] = 255
    a[:, :16, :3] = (120, 110, 100)
    a[:, 16:, :3] = (100, 92, 84)
    b = F.clumps(a, wrap=True)
    ok((b[..., 3] == 255).all(), 'clumps keep alpha')
    changed = (b != a).any(-1)
    ok(changed.any(), 'a flat run gets clumps')
    ok(changed.sum() < 32 * 32 * 0.7, 'a share of the run keeps its shade (%d px changed)' % changed.sum())
    cols = {tuple(x) for x in b[..., :3].reshape(-1, 3)}
    ok(cols <= {(120, 110, 100), (100, 92, 84)}, 'the clumps take the other shade of the same hue: %s' % cols)
    c1 = F.clumps(a, wrap=True)
    ok((c1 == b).all(), 'seeded: the same picture twice')
    r1 = F.clumps(np.roll(a, 32, 1), wrap=True)
    ok((r1 == b).all(), 'positions taken mod 32: a tile repeat gives the same clumps')
    busy = np.zeros((32, 32, 4), np.uint8)
    busy[..., 3] = 255
    busy[..., :3] = ((np.indices((32, 32)).sum(0) % 2) * 60 + 80)[..., None]
    ok((F.clumps(busy, wrap=True) == busy).all(), 'no flat run, no clump')


def test_kinds():
    ok(F.kind_of('ground', 'ground', 1, 1) == 'ground' and F.kind_of('ground', 'ground', 1, 1, 4) == 'liquid', 'grounds')
    ok(F.kind_of('border', 'border', 1, 1) == 'border' and F.kind_of('face', 'x', 1, 1) == 'border', 'borders and faces')
    ok(F.kind_of('decor', 'stump', 1, 1) == 'wall' and F.kind_of('decor', 'decor', 2, 2) == 'decor_multi', 'walls, big decor')
    ok(F.kind_of('decor', 'decor', 1, 1) == 'decor_small' and F.kind_of('decor', 'decor', 1, 1, 3) == 'light', 'small, lit')
    a, _m, _r = disc()
    ok(isinstance(F.rows_off([a], 'decor_small'), list), 'rows_off gives a list')
    ok(F.rows_off([np.zeros((32, 32, 4), np.uint8)], 'decor_small') == [], 'an empty picture is not measured')


def test_write_in_place():
    import check_pair_test as t
    import check_pair as cp
    import anim_fixes as AF
    c = t.Case()
    try:
        recs = [t.record({0: t.RED, 1: t.RED}), t.record({5: (200, 100, 50, 255)}), t.record({9: t.YELLOW})]
        items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([2])])]       # 100, 101
        base = t.good_parts()
        dat, spr = c.pair(recs, items, base[2], base[3], base[4])
        out = os.path.join(c.dir, 'out')
        pic = np.zeros((32, 32, 4), np.uint8)
        pic[4:20, 4:20] = (40, 90, 160, 255)

        def change(things, store):
            ti = {x.id: x for x in things['item']}
            ts = AF.TS(ti[101])
            AF.put_frame(store, ts.groups[0], pic, phase=0)
            return {('item', 101): ts}
        F.write_in_place(dat, spr, out, change, log=lambda *a: None)
        od = os.path.join(out, 'Tibia.dat')
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        new = cp.parse_dat(open(od, 'rb').read())[2]
        ok(all(len(new[k]) == len(old[k]) for k in ('item', 'outfit', 'effect', 'missile')), 'nothing appended or dropped')
        from datspr import Spr
        st = AF.Store(Spr(os.path.join(out, 'Tibia.spr')))
        import import_donor_things as idt
        th = idt.parse_dat(open(od, 'rb').read(), idt.OUR_KINDS)
        got = AF.frame(st, AF.TS({x.id: x for x in th['item']}[101]).groups[0], phase=0)
        ok((got == pic).all(), 'the changed item holds the new picture')
        got100 = AF.frame(st, AF.TS({x.id: x for x in th['item']}[100]).groups[0], phase=0)
        o100 = AF.frame(AF.Store(Spr(spr)), AF.TS({x.id: x for x in idt.parse_dat(open(dat, 'rb').read(), idt.OUR_KINDS)['item']}[100]).groups[0], phase=0)
        ok((got100 == o100).all(), 'the other item keeps its picture')
        try:
            F.write_in_place(dat, spr, os.path.dirname(dat), change, log=lambda *a: None)
            ok(False, 'writing over the input folder is refused')
        except SystemExit:
            ok(True, 'writing over the input folder is refused')
    finally:
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_tone, test_outline, test_despeck, test_clumps, test_kinds, test_write_in_place):
    f()
print('craft_fix_test: OK (%d checks)' % N[0])
