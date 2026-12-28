#!/usr/bin/env python3
"""Tests of the jewelry looks (gen_jewelry_art.py, jewelry_code_art.py; O1241).

python3 -I client/tools/sprites/gen_jewelry_art_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import gen_jewelry_art as G  # noqa: E402
import jewelry_code_art as J  # noqa: E402

RINGS = (2166, 6300, 18408, 28691, 26808)
TWO_PARTS = (2170,)   # the gem floats between the horns of the moon (owner approved 2026-12-28)


def expect(ok, what):
    if not ok:
        raise SystemExit('FAIL: ' + what)
    print('ok:', what)


def pieces(mask):
    """how many parts the shape has, corners joined"""
    left, n = {tuple(p) for p in np.argwhere(mask)}, 0
    while left:
        n, todo = n + 1, [left.pop()]
        while todo:
            y, x = todo.pop()
            near = {(y + j, x + i) for j in (-1, 0, 1) for i in (-1, 0, 1)} & left
            left -= near
            todo += near
    return n


def test_drawings():
    expect(len(J.ART) == 20 and not set(J.ART) & set(G.PIXELLAB), 'twenty drawings, none of a PixelLab look')
    tiles = {sid: J.tile(sid) for sid in J.ART}
    expect(all((J.tile(s) == t).all() for s, t in tiles.items()), 'the same drawing twice')
    expect(len({t.tobytes() for t in tiles.values()}) == 20, 'no two looks are the same')
    for sid, t in tiles.items():
        a = t[..., 3]
        rgb = {tuple(int(v) for v in c[:3]) for c in t[a > 0]}
        bad = []
        if t.shape != (32, 32, 4) or t.dtype != np.uint8 or set(np.unique(a)) != {0, 255}:
            bad.append('32 x 32, alpha 0 or 255')
        if t[a == 0].any():
            bad.append('colour under a clear pixel')
        if (255, 0, 255) in rgb or not 6 <= len(rgb) <= 40:
            bad.append('%d colours' % len(rgb))
        if pieces(a > 0) != (2 if sid in TWO_PARTS else 1):
            bad.append('a loose part')
        # every pixel at the shape's edge is the outline, but where the shape meets the canvas
        pad = np.pad(a > 0, 1, constant_values=True)
        inner = pad[1:-1, :-2] & pad[1:-1, 2:] & pad[:-2, 1:-1] & pad[2:, 1:-1]
        edge = (a > 0) & ~inner
        dark = (t[..., :3] == J.OUT).all(-1)
        if dark[edge].mean() < .9:
            bad.append('outline on %.0f%% of the edge' % (100 * dark[edge].mean()))
        ys, xs = np.nonzero(a)
        if ys.max() - ys.min() < 24 or xs.max() - xs.min() < 18:
            bad.append('too small for the slot')
        # a necklace hangs open at the top, a ring has its hole below the stone
        hole = a[4:10, 13:19] if sid not in RINGS else a[18:24, 12:20]
        if not (hole == 0).any():
            bad.append('no opening')
        expect(not bad, 'item %d%s' % (sid, ': ' + ', '.join(bad) if bad else ''))


def test_atlas():
    expect(G.check_spec() == [], 'PICKS, the two art kinds and chaos_jewelry.lua agree')
    expect(G.main(['build', '--check']) == 0, 'the committed atlas and things file are current')
    expect(G.client_id(26807) == 38638 and G.client_id(2168) == 38612, 'client ids as in pair 35')
    keep, J.ART[26807] = J.ART[26807], J.ART[27215]
    try:
        expect(G.main(['build', '--check']) == 1, 'a changed drawing makes the atlas stale')
    finally:
        J.ART[26807] = keep


def test_live():
    """a pair as datspr / import_donor_things read it, faked: one sprite an item"""
    import datspr
    import import_art_things as iat
    import import_donor_things as idt
    look = {G.client_id(p[0]): iat.decoded(G.pixellab_tile(p[0]) if p[0] in G.PIXELLAB else J.tile(p[0])) for p in G.PICKS}

    class Thing:
        def __init__(self, cid):
            self.id, self.groups = cid, [{'sprites': (cid,)}]

    class Sprites:
        def __init__(self, _path):
            pass

        def sprite(self, i):
            return look[i]

    class Data:
        def __init__(self, _path):
            self.data = b''

    keep = datspr.Dat, datspr.Spr, idt.parse_dat
    datspr.Dat, datspr.Spr = Data, Sprites
    idt.parse_dat = lambda _d, _k: {'item': [Thing(c) for c in look]}
    try:
        expect(G.live('', '', 126) == [], 'live: every look at its id')
        look[38638] = np.zeros((32, 32, 4), np.uint8)
        expect(len(G.live('', '', 126)) == 1, 'live: a wrong look is named from pair 126')
        expect(G.live('', '', 125) == [], 'live: a drawn look is pending before pair 126')
        look[38612] = look[38638]
        expect(len(G.live('', '', 125)) == 1, 'live: a PixelLab look is held before pair 126 too')
    finally:
        datspr.Dat, datspr.Spr, idt.parse_dat = keep


if __name__ == '__main__':
    test_drawings()
    test_atlas()
    test_live()
    print('gen_jewelry_art_test: ok')
