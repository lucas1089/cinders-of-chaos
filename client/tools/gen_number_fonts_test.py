#!/usr/bin/env python3
"""Tests of gen_number_fonts.py (O877): the PNG writer, the mask and ring maths, the style rules (learned from the
letters and digits, they rebuild every glyph of every source sheet pixel for pixel), the drawn k (other than K, on the
pack's rows, advance like a letter), the recolour (hue turned, shading kept, the poison and heal ramps land on the game's
green and cyan), the sheet layout (one glyph per cell, width marker, slot), the .otfont values and the committed files
(--check). Needs Pillow (CI: the fx venv). Run: python3 -I client/tools/gen_number_fonts_test.py"""
import colorsys
import os
import re
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_number_fonts as G  # noqa: E402
import make_fonts  # noqa: E402


def T(img):
    return [[tuple(p) for p in row] for row in img]


def sheet_glyphs(src):
    d, sheet = G.load(src)
    out = {c['char']: (G.crop(sheet, c['x'], c['y'], c['w'], c['h']), c['xadvance'], c) for c in d['chars']}
    return d, out


def hue(c):
    return colorsys.rgb_to_hsv(*[v / 255 for v in c[:3]])[0] * 360


class Pure(unittest.TestCase):
    def test_png_bytes(self):
        px = [[(255, 0, 0, 255), (0, 0, 0, 0)], [(0, 255, 0, 128), (1, 2, 3, 4)]]
        data = G.png_bytes(2, 2, px)
        self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(data, G.png_bytes(2, 2, px))  # same bytes twice
        idat = data[data.index(b'IDAT') + 4:data.index(b'IEND') - 8]
        self.assertEqual(zlib.decompress(idat), bytes([0, 255, 0, 0, 255, 0, 0, 0, 0, 0, 0, 255, 0, 128, 1, 2, 3, 4]))
        from PIL import Image
        p = os.path.join(tempfile.mkdtemp(), 'x.png')
        open(p, 'wb').write(data)
        self.assertEqual(Image.open(p).convert('RGBA').getpixel((1, 1)), (1, 2, 3, 4))

    def test_mask_and_layers(self):
        m = G.mask_of(['X.', '.X'], 2)
        self.assertEqual(len(m), 8)
        self.assertIn((3, 3), m)
        rings, shadow = G.layers({(5, 5)}, 1, 1)
        self.assertEqual(len(rings[0]), 8)
        self.assertEqual(shadow, {(7, 4), (7, 5), (7, 6)})
        rings, shadow = G.layers({(5, 5)}, 2, 2)
        self.assertEqual(len(rings[1]), 16)
        self.assertEqual(len(shadow), 5 + 5)

    def test_fill_role(self):
        fill = {(0, 0), (1, 0), (2, 0)}
        self.assertEqual(G.fill_role(fill, 0, 0, False), 'top')
        self.assertEqual(G.fill_role(fill, 2, 0, False), 'ramp')
        self.assertEqual(G.fill_role(fill, 2, 0, True), 'bottom')
        self.assertEqual(G.fill_role(fill, 1, 0, True), 'ramp')

    def test_turn(self):
        c = (100, 48, 160, 255)
        t = G.turn(c, 120)
        self.assertAlmostEqual(hue(t), (hue(c) + 120) % 360, delta=2)
        self.assertEqual(max(t[:3]), max(c[:3]))  # value kept
        self.assertEqual(G.turn((0, 0, 0, 0), 90), (0, 0, 0, 0))
        self.assertEqual(G.turn((9, 9, 9, 255), 0), (9, 9, 9, 255))

    def test_mark_width(self):
        g = [[(0, 0, 0, 0)] * 3 for _ in range(2)]
        g[1][0] = (5, 5, 5, 255)
        G.mark_width(g)
        self.assertEqual(g[0][2], (0, 0, 0, 1))
        g2 = [[(0, 0, 0, 0), (1, 1, 1, 255)]]
        G.mark_width(g2)
        self.assertEqual(g2[0][1], (1, 1, 1, 255))


class Styles(unittest.TestCase):
    def test_rules_rebuild_every_glyph(self):
        for key, src, _hue in G.FONTS:
            d, out = sheet_glyphs(src)
            style, outer = G.style_of(d, out)
            for ch, (g, _adv, c) in out.items():
                if ch == ' ':
                    continue
                again = G.draw_glyph(style, d, G.fill_from_glyph(g, outer), c['w'], c['h'])
                self.assertEqual(T(again), T(g), '%s %r' % (src, ch))

    def test_boxes(self):
        for key, src, _hue in G.FONTS:
            d, out = sheet_glyphs(src)
            over = {c['w'] - c['xadvance'] for _g, _a, c in out.values()}
            self.assertEqual(over, {4 if G.big(d) else 3}, src)
            self.assertEqual({c['xoffset'] for _g, _a, c in out.values()}, {-d['padding']}, src)

    def test_k(self):
        for key, src, _hue in G.FONTS:
            d, out = sheet_glyphs(src)
            gl = G.glyphs_of(d, G.load(src)[1])
            k, kadv, kc = gl['k']
            K, Kadv, Kc = gl['K']
            self.assertEqual(len(k), len(K), src)
            self.assertEqual(len(k[0]), len(K[0]), src)  # the box of a letter
            self.assertEqual(kadv, Kadv, src)
            self.assertNotEqual(T(k), T(K), src)
            # every colour of the k is a colour of the pack's sheet
            sheet_cols = {tuple(p) for g, _a, _c in out.values() for row in g for p in row}
            self.assertLessEqual({tuple(p) for row in k for p in row}, sheet_cols, src)
            # its top two fill rows are the stem only (the ascender): no ink right of the stem there
            scale = 2 if G.big(d) else 1
            pad = d['padding']
            _style, outer = G.style_of(d, out)
            fill = G.fill_from_glyph(k, outer)
            for y in range(pad, pad + 2 * scale):
                self.assertEqual(sorted(x for (yy, x) in fill if yy == y), list(range(pad, pad + 2 * scale)),
                                 '%s row %d' % (src, y))
            # the arms: fill reaches the right side of the box lower down, as in the K
            self.assertIn((pad + 2 * scale, pad + 6 * scale - 1), fill, src)

    def test_recolour_targets(self):
        for key, src, target in G.FONTS:
            if target is None:
                continue
            d, out = sheet_glyphs(src)
            cols = {p for g, _a, _c in out.values() for row in g for p in row if p[3] > 0}
            deg = G.hue_rotation(cols, target)
            turned = {G.turn(c, deg) for c in cols}
            mid = sorted((c for c in turned if colorsys.rgb_to_hsv(*[v / 255 for v in c[:3]])[1] > 0.25),
                         key=lambda c: sum(c[:3]))
            self.assertAlmostEqual(hue(mid[len(mid) // 2]), target, delta=3, msg=src)
        # the pack's poison is purple: not green before the turn
        d, out = sheet_glyphs('poison_8')
        self.assertGreater(hue(out['0'][0][4][4]), 240)


class Sheets(unittest.TestCase):
    def test_build(self):
        files = G.build_all()
        self.assertEqual(len(files), 2 * len(G.FONTS))
        for key, src, _hue in G.FONTS:
            d, out = sheet_glyphs(src)
            name = G.font_name(key, d)
            text = files[name + '.otfont'].decode('utf-8')
            info = make_fonts.parse_otfont(text)
            self.assertEqual(info['name'], name)
            gw, gh = [int(x) for x in re.search(r'glyph-size: (\d+) (\d+)', text).group(1, 2)]
            sx = int(re.search(r'spacing: (-?\d+) ', text).group(1))
            space = int(re.search(r'space-width: (\d+)', text).group(1))
            self.assertEqual(int(re.search(r'first-glyph: (\d+)', text).group(1)), G.FIRST)
            self.assertEqual(int(re.search(r'height: (\d+)', text).group(1)), gh)
            self.assertEqual(space + sx, out[' '][1])  # the pack's space advance
            p = os.path.join(tempfile.mkdtemp(), 'x.png')
            open(p, 'wb').write(files[name + '.png'])
            from PIL import Image
            img = Image.open(p).convert('RGBA')
            cols = img.width // gw
            self.assertGreaterEqual(cols * (img.height // gh), G.LAST - G.FIRST + 1)
            self.assertLessEqual(make_fonts.slot_size(img.width, img.height), 256, name)
            alpha = img.getchannel('A').load()

            def width(ch):
                i = ord(ch) - G.FIRST
                x0, y0 = (i % cols) * gw, (i // cols) * gh
                used = [x for x in range(gw) if any(alpha[x0 + x, y0 + y] for y in range(gh))]
                return used[-1] + 1 if used else 0
            # the client's advance (width + spacing) is the pack's xadvance for every glyph, and the k's
            for ch in '0123456789+-%!?.,&ABCDEFGHIJKLMNOPQRSTUVWXYZ':
                self.assertEqual(width(ch) + sx, out[ch][1], '%s %r' % (name, ch))
            self.assertEqual(width('k') + sx, out['K'][1], name)
            self.assertEqual(width('a'), 0, name)  # no other lowercase letter

    def test_committed_files_current(self):
        self.assertEqual(G.main(['--check']), 0)


if __name__ == '__main__':
    unittest.main()
