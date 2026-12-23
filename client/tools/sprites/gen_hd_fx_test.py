#!/usr/bin/env python3
"""Tests of gen_hd_fx.py (HD effects, O801) on synthetic sheets and a synthetic pair: the classify rules, hand rows kept,
build sizes and grid, the budget, the map file, fetch against the sums, and the committed table, index and atlases.

python3 -I client/tools/sprites/gen_hd_fx_test.py
"""
import io
import json
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_hd_fx as G  # noqa: E402

FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL', what)


# ------------------------------------------------------------------ a synthetic pair

class FakeSpr:
    def __init__(self, sprites):
        self.sprites = sprites
        self._cache = {}

    def sprite(self, sid):
        return self.sprites.get(sid)


def tile(fn):
    a = np.zeros((32, 32, 4), np.uint8)
    for y in range(32):
        for x in range(32):
            c = fn(x, y)
            if c:
                a[y, x] = c
    return a


def disc(r, colour, cx=15.5, cy=15.5):
    return tile(lambda x, y: colour if (x - cx) ** 2 + (y - cy) ** 2 <= r * r else None)


def ring(r0, r1, colour):
    return tile(lambda x, y: colour if r0 * r0 <= (x - 15.5) ** 2 + (y - 15.5) ** 2 <= r1 * r1 else None)


def thing(sprites, w=1, h=1, phases=1, px=1, py=1, anim=None):
    return SimpleNamespace(w=w, h=h, px=px, py=py, pz=1, layers=1, phases=phases, sprites=sprites, anim=anim)


RED = (240, 70, 20, 255)
BLUE = (40, 160, 240, 255)
GREY = (130, 130, 130, 255)
BROWN = (110, 70, 30, 255)


def fake_pair():
    spr = {
        1: disc(6, RED), 2: disc(12, RED), 3: disc(3, RED),     # a fire burst that grows and fades
        4: ring(11, 14, BLUE),                                   # an ice ring
        5: tile(lambda x, y: BLUE if 10 <= x <= 20 else None),   # a column (two tiles high)
        6: disc(6, GREY),                                         # a grey loop (same first and last)
        7: tile(lambda x, y: RED if 8 <= y <= 22 and 4 <= x <= 28 else None),   # a fire missile
        8: tile(lambda x, y: BROWN if 14 <= y <= 17 and 2 <= x <= 29 else None),  # an arrow
        9: tile(lambda x, y: RED if (x % 9 == 0 and y % 9 == 0) else None),       # scattered sparks
        10: disc(7, GREY),
    }
    effects = [
        thing([1, 2, 3], phases=3, anim=(0, 0, 0, [100, 100, 100, 100, 50, 50])),   # 1 fire burst
        thing([4]),                                                                 # 2 ice ring
        thing([5, 5], h=2),                                                         # 3 column
        thing([6, 10, 6], phases=3),                                                 # 4 loop (grey, by hue)
        thing([0]),                                                                 # 5 blank
        thing([9]),                                                                 # 6 scatter
        thing([2] * 9, w=3, h=3),                                                   # 7 big
        thing([2]),                                                                 # 8 an element by the csv
    ]
    missiles = [thing([7] * 9, px=3, py=3), thing([8] * 9, px=3, py=3), thing([0] * 9, px=3, py=3)]
    return SimpleNamespace(effects=effects, missiles=missiles), FakeSpr(spr)


def test_classify():
    dat, spr = fake_pair()
    rows = G.classify_pair(dat, spr, [], {8: 'holy'})
    by = {(r['kind'], r['id']): r for r in rows}
    ok(('effect', 5) not in by and ('missile', 3) not in by, 'blank things get no row')
    ok(len(rows) == 9, f'every non-blank thing has a row ({len(rows)})')
    ok(by[('effect', 1)]['measured'].startswith('fire/burst'), f'fire burst: {by[("effect", 1)]["measured"]}')
    ok(by[('effect', 1)]['key'] == G.LIBRARY[('fire', 'burst')], 'burst key')
    ok(by[('effect', 1)]['duration_ms'] == 250, f'duration from the animator ({by[("effect", 1)]["duration_ms"]})')
    ok(by[('effect', 1)]['blend'] == 'add', 'fire adds')
    ok(by[('effect', 2)]['measured'].startswith('ice/ring'), f'ring: {by[("effect", 2)]["measured"]}')
    ok(by[('effect', 3)]['measured'].startswith('ice/column'), f'column: {by[("effect", 3)]["measured"]}')
    ok(by[('effect', 4)]['measured'].startswith('neutral/loop'), f'loop: {by[("effect", 4)]["measured"]}')
    ok(by[('effect', 4)]['blend'] == 'normal', 'a grey look blends normally')
    ok(by[('effect', 4)]['duration_ms'] == 3 * G.EFFECT_TICKS, 'no animator: 75 ms a phase')
    ok(by[('effect', 6)]['measured'].startswith('fire/scatter'), f'scatter: {by[("effect", 6)]["measured"]}')
    ok(by[('effect', 7)]['measured'].startswith('fire/big'), f'big: {by[("effect", 7)]["measured"]}')
    ok(by[('effect', 7)]['scale'] >= 3, 'a 3x3 canvas draws 3 tiles or more')
    ok(by[('effect', 7)]['offset_x'] == -32 and by[('effect', 7)]['offset_y'] == -32,
       f'a centred 3x3 effect sits one tile up-left of its own tile ({by[("effect", 7)]["offset_x"]})')
    ok(by[('effect', 8)]['measured'].startswith('holy/'), 'the element of spell_fx_elements.csv wins over the hue')
    ok(by[('missile', 1)]['key'] == G.LIBRARY[('fire', 'missile')], 'a red missile is a fireball')
    ok(by[('missile', 1)]['duration_ms'] == 0, 'a missile has no duration of its own')
    ok(by[('missile', 2)]['key'] == 'keep', f'an arrow keeps its sprite ({by[("missile", 2)]["measured"]})')
    ok(all(r['reason'] == 'auto' for r in rows), 'classify writes auto rows')

    # hand rows survive a new classify
    hand = dict(by[('effect', 1)], key='holy_light_burst', scale=1.5, reason='owner: gold, not fire')
    keep = dict(by[('effect', 2)], key='keep', reason='owner: the pixel ring is better')
    rows2 = G.classify_pair(dat, spr, [hand, keep] + [r for r in rows if r['id'] not in (1, 2) or r['kind'] != 'effect'], {8: 'holy'})
    by2 = {(r['kind'], r['id']): r for r in rows2}
    ok(by2[('effect', 1)] == hand, 'a hand row is never rewritten')
    ok(by2[('effect', 2)]['key'] == 'keep', 'a hand keep stays')
    ok(by2[('effect', 3)] == by[('effect', 3)], 'auto rows come out the same twice')

    # a comet that moves across its canvas keeps its sprite (owner 2026-11-30, effect 250)
    import numpy as np
    def blob(x, y):
        a = np.zeros((96, 96, 4), np.uint8)
        a[y:y + 8, x:x + 8] = BLUE
        return a
    comet = [blob(8 + 10 * k, 8 + 10 * k) for k in range(8)]
    m = G.measure_frames(comet)
    ok(m['travel'] >= G.TRAVEL_KEEP_PX, f'a comet travels ({m["travel"]:.0f} px)')
    r = G.auto_row('effect', 900, m, 'ice')
    ok(r['key'] == 'keep' and '/travel ' in r['measured'], f'a travelling effect keeps its sprite ({r["measured"]})')
    def bar(k):
        a = np.zeros((96, 96, 4), np.uint8)
        a[40:48, 8:16 + 10 * k] = BLUE
        return a
    spread = G.measure_frames([bar(k) for k in range(8)])
    ok(G.auto_row('effect', 902, spread, 'ice')['key'] != 'keep', f'a burst that spreads to one side keeps HD ({spread["travel"]:.0f} px)')
    still = G.measure_frames([blob(40, 40)] * 8)
    ok(still['travel'] < 1 and G.auto_row('effect', 901, still, 'ice')['key'] != 'keep', 'a still effect gets an HD sheet')

    # the footprints keep their sprite
    ok(G.auto_row('effect', 5340, G.measure_frames([disc(6, RED)]), 'fire')['key'] == 'keep', 'footprints keep')


def test_hue():
    ok(G.hue_element((240, 60, 20)) == 'fire', 'red-orange is fire')
    ok(G.hue_element((240, 220, 60)) == 'holy', 'yellow is holy')
    ok(G.hue_element((60, 200, 60)) == 'earth', 'green is earth')
    ok(G.hue_element((60, 200, 230)) == 'ice', 'cyan is ice')
    ok(G.hue_element((40, 60, 230)) == 'energy', 'blue is energy')
    ok(G.hue_element((150, 60, 220)) == 'arcane', 'violet is arcane')
    ok(G.hue_element((128, 128, 128)) == 'neutral', 'grey is neutral')
    ok(G.hue_element((20, 10, 25)) == 'death', 'near black is death')
    ok(G.hue_element((110, 70, 30)) == 'physical', 'brown is physical')


def sheet(tmp, key, loop=False, frames=64, colour=(255, 120, 30)):
    im = Image.new('RGBA', (1024, 1024), (0, 0, 0, 0))
    a = np.asarray(im).copy()
    for f in range(frames):
        x, y = (f % 8) * 128, (f // 8) * 128
        r = 10 + f
        yy, xx = np.mgrid[0:128, 0:128]
        m = (xx - 64) ** 2 + (yy - 64) ** 2 <= (r % 60) ** 2
        a[y:y + 128, x:x + 128][m] = colour + (200,)
    buf = io.BytesIO()
    Image.fromarray(a, 'RGBA').save(buf, 'PNG')
    meta = {'id': key, 'columns': 8, 'rows': 8, 'frames': frames, 'fps': 30, 'loop': loop, 'blending': 'additive'}
    jb = json.dumps(meta).encode()
    with open(os.path.join(tmp, f'{key}.json'), 'wb') as f:
        f.write(jb)
    with open(os.path.join(tmp, f'{key}_sheet_1024.png'), 'wb') as f:
        f.write(buf.getvalue())
    return {f'{key}.json': G.sha256(jb), f'{key}_sheet_1024.png': G.sha256(buf.getvalue())}


def row(kind, tid, key, scale=1.5, dur=600, blend='add', reason='auto'):
    return {'kind': kind, 'id': tid, 'key': key, 'scale': scale, 'duration_ms': dur, 'offset_x': 0, 'offset_y': -3,
            'blend': blend, 'reason': reason, 'measured': ''}


def test_build():
    tmp = tempfile.mkdtemp()
    try:
        src, out = os.path.join(tmp, 'src'), os.path.join(tmp, 'out')
        os.makedirs(src)
        sums = {}
        sums.update(sheet(src, 'small_burst'))
        sums.update(sheet(src, 'big_boom'))
        sums.update(sheet(src, 'orb_loop', loop=True))
        rows = [row('effect', 1, 'small_burst'), row('effect', 2, 'small_burst', scale=2),
                row('effect', 3, 'big_boom', scale=4), row('missile', 1, 'orb_loop', dur=0),
                row('missile', 2, 'keep', dur=0)]
        written = G.build(src, out, rows, sums)
        idx = G.parse_index(open(os.path.join(out, 'index.txt')).read())
        ok(set(idx) == {'small_burst', 'big_boom', 'orb_loop'}, 'index has every key in use, not keep')
        ok(idx['small_burst']['cell'] == 64 and idx['big_boom']['cell'] == 128, 'cell by the biggest scale of the key')
        ok(idx['small_burst']['frames'] == 32 and idx['small_burst']['fps'] == 15, '32 of 64 frames, the time kept')
        ok(idx['orb_loop']['loop'] and not idx['small_burst']['loop'], 'loop from the json')
        im = Image.open(os.path.join(out, 'small_burst.png'))
        ok(im.size == (8 * 64, 4 * 64) and im.mode == 'RGBA', f'small atlas 512 x 256 RGBA ({im.size})')
        ok(Image.open(os.path.join(out, 'big_boom.png')).size == (1024, 512), 'big atlas 1024 x 512')
        mp = open(os.path.join(out, 'map.txt')).read()
        ok('e 3 big_boom 4 600 0 -3 1' in mp and 'm 1 orb_loop' in mp and ' keep ' not in mp, 'map lines, keep left out')
        ok(mp == G.map_text(rows), 'map.txt is map_text of the rows')
        ok(set(written) == {'small_burst.png', 'big_boom.png', 'orb_loop.png', 'index.txt', 'map.txt'}, 'written files')
        # check: sums, budget, map current
        asums = os.path.join(tmp, 'atlases.sums')
        G.write_sums(written, asums)
        srcs = os.path.join(tmp, 'sources.csv')
        with open(srcs, 'w') as f:
            f.write('key,category\nsmall_burst,explosions\nbig_boom,explosions\norb_loop,energy-orbs-and-projectiles\n')
        tab = os.path.join(tmp, 'map.csv')
        G.write_table(rows, tab)
        ok(G.check(out, tab, srcs, asums) == [], f'a fresh build passes: {G.check(out, tab, srcs, asums)}')
        ok(any('budget' in e for e in G.check(out, tab, srcs, asums, budget=1000)), 'the budget is held')
        rows2 = rows + [row('effect', 9, 'small_burst')]
        G.write_table(rows2, tab)
        ok(any('map.txt' in e for e in G.check(out, tab, srcs, asums)), 'a stale map.txt fails')
        G.rewrite_map(out, tab, asums)
        ok(G.check(out, tab, srcs, asums) == [], 'map: map.txt and its sum follow the table without the sheets')
        kept = [r for r in rows2 if (r['kind'], r['id']) != ('effect', 9)] + [row('effect', 9, 'keep')]
        G.write_table(kept, tab)
        ok(G.rewrite_map(out, tab, asums) == 4 and G.check(out, tab, srcs, asums) == [], 'map: a row turned to keep leaves')
        G.write_table([r for r in rows if r['key'] != 'big_boom'], tab)
        try:
            G.rewrite_map(out, tab, asums)
            ok(False, 'map: an unused atlas needs build')
        except ValueError as e:
            ok('big_boom' in str(e), 'map: an unused atlas needs build')
        G.write_table(rows, tab)
        G.rewrite_map(out, tab, asums)
        G.write_table(rows + [row('effect', 9, 'nope')], tab)
        ok(any('nope' in e for e in G.check(out, tab, srcs, asums)), 'an unknown key fails')
        G.write_table(rows, tab)
        with open(os.path.join(out, 'big_boom.png'), 'ab') as f:
            f.write(b'x')
        ok(any('big_boom.png' in e for e in G.check(out, tab, srcs, asums)), 'a changed atlas fails')
        # a changed source sheet is refused
        bad = dict(sums)
        bad['orb_loop.json'] = '0' * 64
        try:
            G.build(src, out, rows, bad)
            ok(False, 'a source that does not match its sum is refused')
        except ValueError:
            pass
    finally:
        shutil.rmtree(tmp)


def test_fetch():
    tmp = tempfile.mkdtemp()
    try:
        src = os.path.join(tmp, 'src')
        os.makedirs(src)
        sums = sheet(src, 'k1')
        files = {n: open(os.path.join(src, n), 'rb').read() for n in os.listdir(src)}
        got = []

        def opener(url):
            got.append(url)
            return files[url.rsplit('/', 1)[1]]
        out = os.path.join(tmp, 'dl')
        G.fetch(out, {'k1'}, {'k1': 'cat-a'}, sums, opener=opener, base_url='https://host.example')
        ok(got == ['https://host.example/cat-a/k1.json', 'https://host.example/cat-a/k1_sheet_1024.png'], f'urls {got}')
        ok(sorted(os.listdir(out)) == sorted(files), 'both files saved')
        bad = dict(sums, **{'k1.json': 'f' * 64})
        try:
            G.fetch(os.path.join(tmp, 'dl2'), {'k1'}, {'k1': 'cat-a'}, bad, opener=opener, base_url='https://host.example')
            ok(False, 'a download that does not match its sum is refused')
        except ValueError:
            pass
        try:
            G.fetch(os.path.join(tmp, 'dl3'), {'k1'}, {'k1': 'cat-a'}, {}, opener=opener, base_url='https://host.example')
            ok(False, 'a key without sums is refused unless --write-sums')
        except ValueError:
            pass
        sp = os.path.join(tmp, 'new.sums')
        G.fetch(os.path.join(tmp, 'dl4'), {'k1'}, {'k1': 'cat-a'}, {}, sp, opener=opener, base_url='https://host.example')
        ok(G.read_sums(sp) == sums, '--write-sums records them')
    finally:
        shutil.rmtree(tmp)


def test_frame_rule():
    e = {'frames': 32, 'fps': 15, 'loop': False}
    ok(G.hd_frame_at(e, 0, 800) == 0, 'one-shot starts at frame 0')
    ok(G.hd_frame_at(e, 400, 800) == 16, 'one-shot half way at the middle frame')
    ok(G.hd_frame_at(e, 5000, 800) == 31, 'one-shot holds the last frame')
    e = {'frames': 32, 'fps': 15, 'loop': True}
    ok(G.hd_frame_at(e, 2200, 800) == int(2200 * 15 / 1000) % 32, 'loop wraps by fps')


def test_committed():
    rows = G.read_table()
    ok(len(rows) > 4000, f'the committed table covers the pair ({len(rows)} rows)')
    ok(G.check() == [], f'the committed table, index and atlases: {G.check()[:3]}')
    keys = set(G.read_sources())
    ok(G.library_keys() <= keys, 'every library key is in hd_fx_sources.csv')
    ok(all(r['kind'] != 'missile' or r['duration_ms'] == 0 for r in rows), 'missile rows have no duration')


def main():
    test_hue()
    test_classify()
    test_build()
    test_fetch()
    test_frame_rule()
    test_committed()
    if FAILS:
        print(f'gen_hd_fx_test: {len(FAILS)} failed')
        return 1
    print('gen_hd_fx_test: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
