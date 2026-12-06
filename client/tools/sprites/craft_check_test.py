#!/usr/bin/env python3
"""Tests of craft_check.py and craft_measure.py (O887) on synthetic pictures, a synthetic dat and synthetic stats. No library."""
import contextlib
import io
import json
import os
import struct
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import craft_check as CC  # noqa: E402
import craft_measure as CM  # noqa: E402


def blob(size=32, r=11, colour=(120, 90, 60), cx=None, cy=None):
    a = np.zeros((size, size, 4), np.uint8)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    yy, xx = np.mgrid[:size, :size]
    m = (yy - cy) ** 2 + (xx - cx) ** 2 <= r * r
    a[m] = colour + (255,)
    return a, m


def shaded(size=32, r=11, outline=(40, 25, 15), light='left'):
    """a ball lit from one side, ramp of 6 shades with a hue turn, a one-pixel outline"""
    a, m = blob(size, r)
    yy, xx = np.mgrid[:size, :size]
    sx = -1 if light == 'left' else 1
    t = ((xx - size / 2) * sx - (yy - size / 2)) / (2 * r) + 0.5
    t = np.clip(t, 0, 1)
    ramp = [(40, 30, 70), (70, 50, 80), (110, 70, 70), (150, 100, 60), (190, 140, 70), (230, 190, 110)]
    idx = np.clip((t * len(ramp)).astype(int), 0, len(ramp) - 1)
    for i, c in enumerate(ramp):
        a[m & (idx == i), :3] = c
    rim = m & ~CC.erode(m)
    a[rim, :3] = outline
    return a


class FrameMetrics(unittest.TestCase):
    def test_flat_blob(self):
        a, _ = blob()
        f = CC.frame_metrics(a)
        self.assertEqual(f['colours'], 1)
        self.assertEqual(f['ramp_main'], 1)
        self.assertEqual(f['rim_dark'], 0.0)
        self.assertEqual(f['dither'], 0.0)
        self.assertEqual(f['alpha_levels'], 1)
        self.assertGreater(f['cluster'], 100)

    def test_empty(self):
        self.assertIsNone(CC.frame_metrics(np.zeros((32, 32, 4), np.uint8)))

    def test_outline_and_ramps(self):
        f = CC.frame_metrics(shaded())
        self.assertGreater(f['rim_dark'], 0.6)
        self.assertEqual(f['outline_black'], 0.0)
        self.assertGreaterEqual(f['ramp_main'], 2)
        self.assertGreater(f['luma_p95'], f['luma_p5'] + 80)
        b = CC.frame_metrics(shaded(outline=(5, 5, 5)))
        self.assertEqual(b['outline_black'], 1.0)

    def test_light_side(self):
        left = CC.frame_metrics(shaded(light='left'))
        right = CC.frame_metrics(shaded(light='right'))
        self.assertLess(left['lit_x'], 0)
        self.assertGreater(right['lit_x'], 0)
        self.assertLess(left['hl_dx'], 0)
        self.assertGreater(left['lit_y'], 0)

    def test_dither(self):
        a, m = blob(r=13)
        yy, xx = np.mgrid[:32, :32]
        a[m & ((yy + xx) % 2 == 0), :3] = (200, 160, 120)
        self.assertGreater(CC.frame_metrics(a)['dither'], 0.5)
        self.assertGreater(CC.frame_metrics(a)['lone'], 0.9)

    def test_alpha(self):
        a, m = blob()
        a[m, 3] = 144
        f = CC.frame_metrics(a)
        self.assertEqual(f['semi_share'], 1.0)
        a2, _ = blob()
        self.assertEqual(CC.frame_metrics(a2)['semi_share'], 0.0)

    def test_lean_and_margins(self):
        a = np.zeros((64, 64, 4), np.uint8)
        for y in range(10, 60):
            x = 20 + (y - 10) // 3
            a[y, x:x + 8] = (90, 90, 90, 255)
        f = CC.frame_metrics(a)
        self.assertGreater(f['lean'], 9)
        self.assertEqual(f['margin_b'], 4)
        self.assertEqual(f['art_h'], 50)

    def test_seam(self):
        rng = np.random.default_rng(1)
        tile = np.zeros((32, 32, 4), np.uint8)
        tile[..., 3] = 255
        noise = rng.integers(80, 120, (32, 32))
        tile[..., 0] = tile[..., 1] = tile[..., 2] = noise
        seamless = CC.frame_metrics(tile, ground=True)['seam']
        grad = tile.copy()
        g = np.tile(np.linspace(40, 220, 32).astype(np.uint8), (32, 1))
        for c in range(3):
            grad[..., c] = g
        self.assertLess(seamless, 1.5)
        self.assertGreater(CC.frame_metrics(grad, ground=True)['seam'], 10)

    def test_specks_and_runs(self):
        a, m = blob(r=13)
        a[16, 16, :3] = (255, 255, 255)
        a[2, 2] = (200, 0, 0, 255)
        f = CC.frame_metrics(a)
        self.assertGreater(f['specks'], 0)
        self.assertGreater(f['flat_runs'], 0.8)


class Sequences(unittest.TestCase):
    def test_still_and_fade(self):
        a = shaded()
        s = CC.seq_metrics([a, a, a], 100)
        self.assertEqual(s['change'], 0.0)
        self.assertEqual(s['equal_frames'], 2)
        self.assertEqual(s['ms'], 100.0)
        fr = [shaded(r=r) for r in (12, 9, 6, 3)]
        s = CC.seq_metrics(fr, [80, 80, 80, 80])
        self.assertLess(s['fade_last'], 0.2)
        self.assertEqual(s['peak_at'], 0.0)
        self.assertGreater(s['change'], 0.2)

    def test_measure_variants(self):
        a = shaded()
        b = shaded(light='right')
        res = CC.measure([a], 'ground', variants=[a, b])
        self.assertEqual(res['variants'], 2)
        self.assertGreater(res['variant_diff'], 0.1)


class Kinds(unittest.TestCase):
    def test_classify(self):
        c = CC.classify
        self.assertEqual(c('o', {}, 2, 2, 1), 'outfit_2')
        self.assertEqual(c('o', {}, 6, 6, 1), 'outfit_4')
        self.assertEqual(c('e', {}, 1, 1, 5), 'effect')
        self.assertEqual(c('m', {}, 1, 1, 1), 'missile')
        self.assertEqual(c('i', {'ground': 150}, 1, 1, 1), 'ground')
        self.assertEqual(c('i', {'ground': 150}, 1, 1, 4), 'liquid')
        self.assertEqual(c('i', {'clip': True}, 1, 1, 1), 'border')
        self.assertEqual(c('i', {'bottom': True, 'notwalkable': True}, 1, 1, 1), 'wall')
        self.assertEqual(c('i', {'pickupable': True, 'market': (20, 0, 0)}, 1, 1, 1), 'wear')
        self.assertEqual(c('i', {'container': True}, 1, 1, 1), 'container')
        self.assertEqual(c('i', {'light': (3, 200)}, 1, 1, 1), 'light')
        self.assertEqual(c('i', {'hangable': True}, 1, 1, 1), 'hangable')
        self.assertEqual(c('i', {'pickupable': True}, 1, 1, 1), 'item')
        self.assertEqual(c('i', {}, 2, 2, 1), 'decor_multi')
        self.assertEqual(c('i', {'notwalkable': True}, 1, 1, 1, art_h=30), 'decor_large')
        self.assertEqual(c('i', {'notwalkable': True}, 1, 1, 1, art_h=12), 'decor_small')

    def test_parse_ids(self):
        self.assertEqual(CC.parse_ids('100,102-103,o:5,e:7,m:2'),
                         [('i', 100), ('i', 102), ('i', 103), ('o', 5), ('e', 7), ('m', 2)])


class Check(unittest.TestCase):
    BAR = {'kinds': {'item': {'check': {'colours': {'lo': 10, 'hi': 60}, 'outline_black': {'hi': 0.5},
                                        'dither': {'hi': 0.01}}}}}

    def test_rows_and_hints(self):
        a, _ = blob()
        rows = CC.check(CC.measure([a], 'item'), 'item', self.BAR)
        off = {r[0]: r for r in rows if not r[4]}
        self.assertIn('colours', off)
        self.assertIn('add one or two shades', off['colours'][5])
        self.assertNotIn('dither', off)
        b = CC.measure([shaded(outline=(0, 0, 0))], 'item')
        off = {r[0] for r in CC.check(b, 'item', self.BAR) if not r[4]}
        self.assertIn('outline_black', off)

    def test_cli_on_png(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            strip = np.concatenate([shaded(r=r) for r in (12, 10, 8)], axis=1)
            p = os.path.join(d, 's.png')
            Image.fromarray(strip, 'RGBA').save(p)
            frames = CC.load_png(p)
            self.assertEqual(len(frames), 3)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = CC.main(['measure', '--kind', 'effect', '--ms', '100', p])
            self.assertEqual(rc, 0)
            m = json.loads(buf.getvalue().splitlines()[0])['metrics']
            self.assertEqual(m['phases'], 3)
            bar = os.path.join(d, 'bar.json')
            with open(bar, 'w') as f:
                json.dump({'kinds': {'effect': {'check': {'phases': {'lo': 5}, 'colour_density': {'hi': 0.0001},
                                                          'dither': {'hi': 0.0}}}}}, f)
            old = CC.BAR
            try:
                CC.BAR = bar
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    rc = CC.main(['check', '--kind', 'effect', '--allow', '1', p])
                self.assertEqual(rc, 1)
                self.assertIn('OFF  phases', out.getvalue())
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(CC.main(['check', '--kind', 'effect', '--allow', '2', p]), 0)
            finally:
                CC.BAR = old


class CommittedBar(unittest.TestCase):
    def test_bar_shape(self):
        bar = CC.load_bar()
        self.assertGreater(bar['volumes'], 30)
        for k in CC.KINDS:
            self.assertIn(k, bar['kinds'], k)
        checked = 0
        for k, e in bar['kinds'].items():
            for m, b in e['check'].items():
                checked += 1
                self.assertIn(m, CC.HINTS, m)
                if 'lo' in b and 'hi' in b:
                    self.assertLessEqual(b['lo'], b['hi'], (k, m))
        self.assertGreater(checked, 100)
        with open(CC.BAR) as f:
            text = f.read()
        # numbers only: no volume file name, no thing list
        for word in ('Tibia', '.sprz', '.dat', 'library-'):
            self.assertNotIn(word, text)
        self.assertNotIn('"ids"', text)
        self.assertNotIn('"vol"', text)


def tiny_dat():
    """2 items (a ground, a pickupable), 1 outfit of 2 phases, 1 effect, 1 missile; new flag table, animator, u32 ids"""
    b = struct.pack('<IHHHH', 0x4A10, 101, 1, 1, 1)

    def group(w, h, ph, ids):
        g = bytes([w, h]) + (bytes([32]) if w > 1 or h > 1 else b'') + bytes([1, 1, 1, 1, ph])
        if ph > 1:
            g += bytes([0]) + struct.pack('<ib', -1, 0) + b''.join(struct.pack('<II', 120, 120) for _ in range(ph))
        return g + b''.join(struct.pack('<I', i) for i in ids)
    b += bytes([0]) + struct.pack('<H', 150) + b'\xff' + group(1, 1, 1, [1])
    b += bytes([17]) + b'\xff' + group(1, 1, 1, [2])
    b += b'\xff' + group(1, 1, 2, [3, 4])
    b += b'\xff' + group(1, 1, 1, [5])
    b += b'\xff' + group(1, 1, 1, [6])
    return b


class Measure(unittest.TestCase):
    def test_walk(self):
        things = CM.walk_all(tiny_dat())
        self.assertEqual([(c, i) for c, i, _f, _g in things], [('i', 100), ('i', 101), ('o', 1), ('e', 1), ('m', 1)])
        c, i, fl, gr = things[0]
        self.assertEqual(fl['ground'], 150)
        self.assertIn('pickupable', things[1][2])
        og = things[2][3][0]
        self.assertEqual(og[6], 2)
        self.assertEqual(og[8][1], -1)
        mr = CM.meta_row('o', things[2][2], things[2][3])
        self.assertEqual(mr['loop'], -1)
        self.assertEqual(mr['ms'], 120)

    def test_bar_from_stats(self):
        rng = np.random.default_rng(3)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 's.jsonl')
            with open(p, 'w') as f:
                for i in range(60):
                    m = {'px': 500, 'colours': int(rng.integers(10, 40)), 'colour_density': float(rng.random()),
                         'dither': 0.0}
                    f.write(json.dumps({'vol': '001', 'id': 100 + i, 'meta': {'cat': 'i', 'w': 1, 'h': 1, 'ph': 1,
                                                                              'kind': 'item'}, 'm': m, 'hash': str(i),
                                        'mkind': 'item'}) + '\n')
                f.write(json.dumps({'vol': '001', 'border_runs': [12, 12, 20]}) + '\n')
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                CM.main(['bar', '--stats', p])
            bar = json.loads(buf.getvalue())
            e = bar['kinds']['item']
            self.assertEqual(e['n'], 60)
            self.assertIn('colour_density', e['check'])
            self.assertLess(e['check']['colour_density']['lo'], e['check']['colour_density']['hi'])
            self.assertEqual(e['check']['dither'], {'hi': 0.0})
            self.assertEqual(e['why'], CM.WHY)
            self.assertEqual(bar['border_runs']['top'][0], [12, 0.667])
            self.assertNotIn('001', json.dumps(bar['kinds']))


if __name__ == '__main__':
    unittest.main()
