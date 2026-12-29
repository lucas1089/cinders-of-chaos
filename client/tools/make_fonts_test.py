#!/usr/bin/env python3
"""Tests of the pure parts of make_fonts.py (no Pillow needed): atlas slots, sheet layout, glyph range (cp1252
32..255), the cell rows (vertical_fit), the .otfont text, variable font axes, the font atlas allocator, and the
shipped sheets' glyph ranges. Run: python3 -I client/tools/make_fonts_test.py"""
import os, struct, sys, unittest
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_fonts as M
from PIL import Image


class Slots(unittest.TestCase):
    def test_slot_size(self):
        self.assertEqual(M.slot_size(10, 20), 32)
        self.assertEqual(M.slot_size(121, 117), 128)
        self.assertEqual(M.slot_size(256, 114), 256)
        self.assertEqual(M.slot_size(257, 10), 512)
        self.assertEqual(M.slot_size(352, 210), 512)  # the base Verdana Bold-11px sheet
        self.assertIsNone(M.slot_size(2049, 1))

    def test_layout_prefers_the_smallest_slot(self):
        cols, rows, w, h, slot = M.layout(95, 11, 13)
        self.assertEqual(slot, 128)
        self.assertGreaterEqual(cols * rows, 95)
        self.assertLessEqual(max(w, h), 128)
        cols, rows, w, h, slot = M.layout(95, 22, 26)
        self.assertEqual(slot, 256)
        self.assertEqual((w, h), (cols * 22, rows * 26))

    def test_layout_too_big(self):
        with self.assertRaises(ValueError):
            M.layout(5000, 64, 64)

    def test_glyph_chars(self):
        g = M.glyph_chars(32, 126)
        self.assertEqual(len(g), 95)
        self.assertEqual(g[0], (32, ' '))
        self.assertEqual(g[-1], (126, '~'))
        self.assertEqual(dict(M.glyph_chars(128, 129))[128], '€')  # cp1252 euro
        self.assertIsNone(dict(M.glyph_chars(129, 129))[129])          # undefined in cp1252
        self.assertEqual(dict(M.glyph_chars(233, 233, 'latin-1'))[233], 'é')

    def test_glyph_text(self):
        # the client draws a byte per glyph, 32..255 as cp1252: what each cell gets
        self.assertEqual(M.glyph_text('A'), 'A')
        self.assertEqual(M.glyph_text('\xe7'), '\xe7')    # ç
        self.assertEqual(M.glyph_text('\u20ac'), '\u20ac')  # € (byte 128)
        self.assertEqual(M.glyph_text('\xa0'), '')         # no-break space: an advance only
        self.assertEqual(M.glyph_text('\xad'), '-')        # soft hyphen drawn as a hyphen
        self.assertIsNone(M.glyph_text('\x7f'))            # DEL: empty cell (the client gives it width 1)
        self.assertIsNone(M.glyph_text(None))              # undefined in cp1252 (129, 141, 143, 144, 157)
        full = M.glyph_chars(32, 255)
        self.assertEqual(len(full), 224)
        self.assertEqual(sum(1 for _, ch in full if M.glyph_text(ch)), 217)
        self.assertEqual(dict(full)[0x97], '\u2014')         # em dash
        self.assertEqual(dict(full)[0x93] + dict(full)[0x94], '\u201c\u201d')

    def test_vertical_fit(self):
        # rows 2..19 painted in a 21-row line box: the empty top rows are cut and given back by y-offset, the
        # bottom stays (same text box), the line advance stays 21
        self.assertEqual(M.vertical_fit((2, 19), 21), (2, 19, 2, 2))
        # tight: the empty bottom row goes too (one row shorter one-line box), advance still 21
        self.assertEqual(M.vertical_fit((2, 20), 21, tight=True), (2, 18, 2, 3))
        # an accented capital 2 rows above the line box: the cell grows, nothing is cut, the text moves down 2
        top, height, y_off, sp = M.vertical_fit((-2, 14), 13)
        self.assertEqual((top, height, y_off), (-2, 16, 0))
        self.assertEqual(height + sp, 16)  # line advance 13 + 2 above + 1 below
        # a box that is used to the edges: unchanged
        self.assertEqual(M.vertical_fit((0, 22), 22), (0, 22, 0, 0))

    def test_otfont_text(self):
        t = M.otfont_text('fontin-14px', 'fontin-14px', 19, 16, 19, 4, spacing=(-1, 0))
        self.assertIn('name: fontin-14px', t)
        self.assertIn('glyph-size: 16 19', t)
        self.assertIn('spacing: -1 0', t)
        self.assertIn('first-glyph: 32', t)
        self.assertEqual(M.parse_otfont(t), {'name': 'fontin-14px', 'texture': 'fontin-14px'})


class Shipped(unittest.TestCase):
    """the bitmap fonts in overlay/data/fonts/chaos/ (make_ofl_fonts.sh): their sheets hold every glyph from
    first-glyph to the end of the range (else the client draws nothing for the bytes past the sheet)"""
    DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'overlay', 'data', 'fonts', 'chaos')
    RANGE = {
        'chaos-display-16px': 126,       # canonical place names
        'chaos-dungeon-title-40px': 126, # canonical dungeon titles; the window falls back for other characters
    }
    # the letters Brazilian Portuguese needs (pt_br.lua turned into cp1252 by locale_core.lua)
    PT_BR = '\xe1\xe0\xe2\xe3\xe9\xea\xed\xf3\xf4\xf5\xfa\xfc\xe7\xc1\xc0\xc2\xc3\xc9\xca\xcd\xd3\xd4\xd5\xda\xdc\xc7'

    def sheet(self, n, otfont=None):
        """width(byte) of a shipped font as the client measures it (the last column with any alpha; 0: no glyph),
        and the .otfont spacing"""
        import re
        text = open(otfont or os.path.join(self.DIR, n + '.otfont'), encoding='utf-8').read()
        gw, gh = [int(x) for x in re.search(r'glyph-size: (\d+) (\d+)', text).group(1, 2)]
        first = int(re.search(r'first-glyph: (\d+)', text).group(1))
        from PIL import Image
        img = Image.open(os.path.join(self.DIR, n + '.png'))
        cols, rows = img.size[0] // gw, img.size[1] // gh
        alpha = img.convert('RGBA').getchannel('A').load()

        def width(byte):
            i = byte - first
            if i < 0 or i >= cols * rows:
                return 0
            x0, y0 = (i % cols) * gw, (i // cols) * gh
            used = [x for x in range(gw) if any(alpha[x0 + x, y0 + y] for y in range(gh))]
            return used[-1] + 1 if used else 0
        return width

    STUBS = ('chaos-outline-12px',)  # dropped fonts: a stub with a loaded font's name (no atlas slot)

    def names(self):
        return [n[:-7] for n in sorted(os.listdir(self.DIR)) if n.endswith('.otfont') and n[:-7] not in self.STUBS]

    def test_stubs(self):
        for n in self.STUBS:
            info = M.parse_otfont(open(os.path.join(self.DIR, n + '.otfont'), encoding='utf-8').read())
            self.assertEqual(info['name'], 'Icon-VBold-11px', n)
            self.assertFalse(os.path.exists(os.path.join(self.DIR, n + '.png')), n)

    def test_pt_br_glyphs(self):
        # every full-range font draws each pt-BR letter, and its accented forms advance like the
        # plain letter (the splash: "APERTE QUALQUER TECLA PARA COME\xc7AR")
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest(testskip.skip('Pillow', 'the picture cases'))
        for n in self.names():
            width = self.sheet(n)
            if self.RANGE.get(n, 255) < 192:
                self.assertEqual(width(0xc7), 0, n)
                continue
            for ch in self.PT_BR:
                b = ch.encode('cp1252')[0]
                self.assertGreater(width(b), 0, '%s lacks %r' % (n, ch))
            for plain, accented in (('A', '\xc1\xc0\xc2\xc3'), ('E', '\xc9\xca'), ('O', '\xd3\xd4\xd5'), ('U', '\xda'),
                                    ('a', '\xe1\xe0\xe2\xe3'), ('e', '\xe9\xea'), ('o', '\xf3\xf4\xf5'), ('u', '\xfa')):
                for ch in accented:
                    self.assertLessEqual(abs(width(ch.encode('cp1252')[0]) - width(ord(plain))), 1, '%s %r' % (n, ch))

    def test_q_advance(self):
        # the client spaces the next glyph after a glyph's last painted column: a Q tail must not make a gap
        # ("Q UALQ UER"); Q advances about like O
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest(testskip.skip('Pillow', 'the picture cases'))
        for n in self.names():
            width = self.sheet(n)
            self.assertLessEqual(width(ord('Q')), width(ord('O')) + 2, n)
            self.assertLessEqual(width(ord('q')), max(width(ord('o')), width(ord('p'))) + 2, n)

    def test_ranges(self):
        import re
        names = self.names()
        self.assertEqual(len(names), 10)
        for n in names:
            text = open(os.path.join(self.DIR, n + '.otfont'), encoding='utf-8').read()
            gw, gh = [int(x) for x in re.search(r'glyph-size: (\d+) (\d+)', text).group(1, 2)]
            first = int(re.search(r'first-glyph: (\d+)', text).group(1))
            height = int(re.search(r'height: (\d+)', text).group(1))
            w, h = M.png_size(os.path.join(self.DIR, n + '.png'))
            cells = (w // gw) * (h // gh)
            last = self.RANGE.get(n, 255)
            self.assertEqual(first, 32, n)
            self.assertGreaterEqual(cells, last - first + 1, n)
            self.assertEqual(height, gh, n)  # the glyph rect is the whole cell
            self.assertLessEqual(M.slot_size(w, h), 512, n)

    def test_overrides_are_aliases(self):
        # the unused stock fonts the overlay replaces carry the name of a font loaded before them: no atlas slot
        fonts = os.path.join(self.DIR, '..')
        for n in ('Verdana-Strikethrough-11px', 'Verdana-11px-italic', 'Verdana Bold-10px', 'Verdana Bold-11px-low-space',
                  'Verdana-8px-antialiased-espaco', 'Verdana-8px', 'var-cip-font', 'verdana-9px-italic',
                  'terminus-10px', 'var-cip-font-wheel'):
            info = M.parse_otfont(open(os.path.join(fonts, n + '.otfont'), encoding='utf-8').read())
            self.assertEqual(info['name'], 'Icon-VBold-11px', n)
            self.assertLess('Icon-VBold-11px.otfont', n + '.otfont')  # loads first (sorted)


class StockReplacements(unittest.TestCase):
    """the small stock UI fonts whose sheets lack the pt-BR letters, replaced by PT Sans sheets (make_ofl_fonts.sh):
    each .otfont in overlay/data/fonts/ keeps the stock name and geometry (so no style or text box changes) and points
    at its sheet in chaos/, which keeps a 256 atlas slot like the stock sheet"""
    FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'overlay', 'data', 'fonts')
    # name: (glyph-size, height, y-offset, spacing height, space-width) of the stock font
    STOCK = {
        'verdana-9px': ((13, 13), 13, 0, -4, 3),
        'verdana-9px-bold': ((13, 14), 12, 0, 0, 6),
        'verdana-9px-rounded': ((13, 14), 12, 0, 0, 6),  # O1097: one row more, for the descenders; a wider space
        'verdana-11px-rounded': ((16, 16), 16, -2, -3, 6),
        'verdana-11px-rounded-lowspace': ((16, 16), 16, -2, -3, 6),
        'verdana-8px-rounded': ((12, 12), 12, 0, 0, 12),
    }

    def read(self, name):
        import re
        text = open(os.path.join(self.FONTS, name + '.otfont'), encoding='utf-8').read()

        def val(key):
            return re.search(r'^\s*%s:\s*(.+?)\s*$' % key, text, re.M).group(1)
        return text, val

    def test_geometry(self):
        for name, (cell, height, y_off, spacing_h, space) in self.STOCK.items():
            text, val = self.read(name)
            self.assertEqual(val('name'), name)
            self.assertTrue(val('texture').startswith('chaos/chaos-ui-'), name)
            self.assertEqual(tuple(int(x) for x in val('glyph-size').split()), cell, name)
            self.assertEqual(int(val('height')), height, name)
            self.assertEqual(int(val('y-offset')), y_off, name)
            self.assertEqual(int(val('spacing').split()[1]), spacing_h, name)
            self.assertEqual(int(val('space-width')), space, name)
            self.assertEqual(int(val('first-glyph')), 32, name)
            w, h = M.png_size(os.path.join(self.FONTS, val('texture') + '.png'))
            self.assertEqual(M.slot_size(w, h), 256, name)
            self.assertGreaterEqual((w // cell[0]) * (h // cell[1]), 224, name)  # glyphs 32..255
        # the lowspace font is the 11 px one (the body font is that tight itself since O1097)
        self.assertEqual(self.read('verdana-11px-rounded-lowspace')[1]('texture'),
                         self.read('verdana-11px-rounded')[1]('texture'))
        self.assertEqual(self.read('verdana-11px-rounded-lowspace')[1]('spacing'),
                         self.read('verdana-11px-rounded')[1]('spacing'))

    def test_pt_br_letters(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest(testskip.skip('Pillow', 'the picture cases'))
        sheet = Shipped.sheet.__get__(self)
        for name in self.STOCK:
            _, val = self.read(name)
            self.DIR = os.path.join(self.FONTS, os.path.dirname(val('texture')))
            width = sheet(os.path.basename(val('texture')), otfont=os.path.join(self.FONTS, name + '.otfont'))
            for ch in Shipped.PT_BR:
                plain = M.composed(ch)[0] if M.composed(ch) else 'c' if ch == '\xe7' else 'C'
                plain = {'\u0131': 'i'}.get(plain, plain)
                b = ch.encode('cp1252')[0]
                self.assertGreater(width(b), 0, '%s lacks %r' % (name, ch))
                self.assertLessEqual(abs(width(b) - width(ord(plain))), 1, '%s %r' % (name, ch))


class PixelAccents(unittest.TestCase):
    def test_composed(self):
        self.assertEqual(M.composed('\xe1'), ('a', M.MARKS['\u0301']))   # á: a + acute
        self.assertEqual(M.composed('\xca'), ('E', M.MARKS['\u0302']))   # Ê
        self.assertEqual(M.composed('\xf5'), ('o', M.MARKS['\u0303']))   # õ
        self.assertEqual(M.composed('\xed')[0], '\u0131')                 # í: the dotless i
        self.assertIsNone(M.composed('\xe7'))   # ç keeps the font's cedilla
        self.assertIsNone(M.composed('\xe5'))   # å: no pixel ring
        self.assertIsNone(M.composed('a'))
        self.assertIsNone(M.composed(''))
        # grave and acute lean opposite ways, so they never look alike
        self.assertNotEqual(M.MARKS['\u0300'], M.MARKS['\u0301'])

    def test_place_mark(self):
        # an acute over ink columns 1..4 whose top row is 5: centred, its last row at 3 (row 4 stays empty)
        self.assertEqual(sorted(M.place_mark(M.MARKS['\u0301'], 1, 4, 5)), [(2, 3), (3, 2)])
        # a circumflex over a 1 px stem
        self.assertEqual(sorted(M.place_mark(M.MARKS['\u0302'], 3, 3, 4)), [(2, 2), (3, 1), (4, 2)])
        # never left of the cell
        self.assertTrue(all(x >= 0 for x, _ in M.place_mark(M.MARKS['\u0303'], 0, 0, 5)))

    def test_otfont_comment(self):
        text = M.otfont_text('a', 'b', 10, 10, 10, 3, comment='one\ntwo 100%')
        self.assertTrue(text.startswith('// one\n// two 100%\nFont\n'))
        self.assertEqual(M.parse_otfont(text)['name'], 'a')


class Border(unittest.TestCase):
    def test_disc_offsets(self):
        self.assertEqual(M.disc_offsets(0), [(0, 0)])
        self.assertEqual(len(M.disc_offsets(1)), 5)       # the origin and its 4 neighbours
        self.assertEqual(len(M.disc_offsets(1.5)), 9)     # + the diagonals (1.41)
        self.assertEqual(len(M.disc_offsets(4)), 49)
        self.assertNotIn((4, 1), M.disc_offsets(4))       # outside the circle
        self.assertIn((-4, 0), M.disc_offsets(4))

    def test_ring_pad(self):
        self.assertEqual(M.ring_pad(), 0)
        self.assertEqual(M.ring_pad(outline=1), 1)
        self.assertEqual(M.ring_pad(border=1.0), 1)
        self.assertEqual(M.ring_pad(border=1.2), 2)
        self.assertEqual(M.ring_pad(outline=2, border=1.0), 2)

    def test_clip_width(self):
        self.assertEqual(M.clip_width(12, 0, 11), 12)        # 1 px of antialiased edge past the advance stays
        self.assertEqual(M.clip_width(20, 0, 11), 12)        # a long tail is cut 1 px past the advance
        self.assertEqual(M.clip_width(20, 2, 11, 0), 13)     # the left shift counts, no overhang at all
        self.assertEqual(M.clip_width(20, 0, 11, None), 20)  # no limit
        self.assertEqual(M.clip_width(9, 0, 11), 9)

    def test_squeeze(self):
        self.assertEqual(M.squeeze(15, 1, 1, None), 15)
        self.assertEqual(M.squeeze(15, 1, 1, 13), 11)
        self.assertEqual(M.squeeze(9, 1, 1, 13), 9)
        with self.assertRaises(ValueError):
            M.squeeze(9, 3, 3, 6)


class RenderTest(unittest.TestCase):
    """make_fonts.render on a shipped OFL font (needs Pillow, skipped without it)"""

    def test_full_range(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest(testskip.skip('Pillow', 'the picture cases'))
        import re, shutil, tempfile
        font = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fonts-src', 'AlegreyaSans',
                            'AlegreyaSans-Medium.ttf')
        d = tempfile.mkdtemp()
        try:
            r = M.render(font, 12, 't', d, shadow=(1, 1), space_width=3)
            self.assertEqual(r['range'], (32, 255))
            text = open(os.path.join(d, 't-12px.otfont')).read()
            gw, gh = [int(x) for x in re.search(r'glyph-size: (\d+) (\d+)', text).group(1, 2)]
            sx = int(re.search(r'spacing: (-?\d+)', text).group(1))
            img = Image.open(os.path.join(d, 't-12px.png'))
            cols = img.size[0] // gw
            alpha = img.getchannel('A').load()

            def width(byte):  # BitmapFont::calculateGlyphsWidthsAutomatically: the last column with any alpha
                i = byte - 32
                x0, y0 = (i % cols) * gw, (i // cols) * gh
                cols_used = [x for x in range(gw) if any(alpha[x0 + x, y0 + y] for y in range(gh))]
                return cols_used[-1] + 1 if cols_used else 0
            self.assertEqual(width(0xA0) + sx, 3)                # no-break space advances like the space
            self.assertGreater(width(0xC1), 0)                  # Á
            self.assertGreater(width(0x80), 0)                  # €
            self.assertEqual(width(0x81), 0)                    # undefined: empty
            self.assertEqual(width(ord('A')), width(0xC1))      # Á advances like A
            # Á reaches above the font's line box: the cell and the line get that room (y-offset 0, nothing cut)
            self.assertGreater(r['line'], r['old_line'])
            self.assertEqual(r['y_offset'], 0)
        finally:
            shutil.rmtree(d)

    def test_border(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest(testskip.skip('Pillow', 'the picture cases'))
        import re, shutil, tempfile
        font = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fonts-src', 'AlegreyaSans',
                            'AlegreyaSans-Medium.ttf')
        d = tempfile.mkdtemp()
        try:
            r = M.render(font, 12, 'b', d, space_width=3, border=1.0, border_color=(0, 0, 0, 230), max_cell_width=13)
            self.assertEqual(r['cell'][0], 13)
            self.assertEqual(sorted(r['squeezed']), sorted('\u2030\u2014'))  # per mille and em dash
            self.assertEqual(r['slot'], 256)
            text = open(os.path.join(d, 'b-12px.otfont')).read()
            gw, gh = [int(x) for x in re.search(r'glyph-size: (\d+) (\d+)', text).group(1, 2)]
            self.assertEqual(int(re.search(r'spacing: (-?\d+)', text).group(1)), -1)  # the border is taken back
            img = Image.open(os.path.join(d, 'b-12px.png')).convert('RGBA')
            cols = img.size[0] // gw
            px = img.load()

            def cell(byte):
                i = byte - 32
                x0, y0 = (i % cols) * gw, (i // cols) * gh
                return [[px[x0 + x, y0 + y] for x in range(gw)] for y in range(gh)]
            c = cell(ord('l'))
            # white ink, dark ring, soft (partial alpha) ring pixels, nothing wraps into the far right column
            self.assertTrue(any(p[:3] == (255, 255, 255) and p[3] > 200 for row in c for p in row))
            ring = [p for row in c for p in row if p[3] and p[:3] == (0, 0, 0)]
            self.assertTrue(ring)
            self.assertTrue(any(0 < p[3] < 200 for p in ring))
            self.assertTrue(all(row[gw - 1][3] == 0 for row in c[1:]))
            # the first column holds the ring left of the ink, the ink itself starts one pixel in
            self.assertTrue(any(row[0][3] for row in c))
        finally:
            shutil.rmtree(d)


class SlotSpareTest(unittest.TestCase):
    """make_fonts.py slot_spare against the cases of client/tools/chaosfontslot_test.cpp (base patch 0236, O898)"""
    CASES = [
        ((512, 352, 210, 0, 0), [(0, 256), (256, 256)]),       # the stock bold 11 px sheet
        ((512, 200, 300, 512, 0), [(768, 0), (768, 256)]),     # tall and narrow: the right half
        ((512, 304, 294, 0, 0), []),                           # wider and taller than half
        ((128, 120, 112, 0, 0), []),                           # an 8 px number font
        ((256, 256, 64, 1024, 512), [(1024, 640), (1152, 640)]),  # exactly half is not wider than half
        ((256, 128, 256, 0, 0), [(128, 0), (128, 128)]),
        ((32, 20, 10, 0, 0), []),                              # no slot under 32
        ((64, 40, 10, 64, 64), [(64, 96), (96, 96)]),
        ((512, 0, 0, 0, 0), []),
    ]
    PATCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'base-patches',
                         '0236-font-atlas-spare-squares.patch')
    CPP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chaosfontslot_test.cpp')

    def test_cases(self):
        for args, want in self.CASES:
            self.assertEqual(M.slot_spare(*args), want, args)

    def test_same_cases_as_the_cpp_test(self):
        # every case here is a line of the C++ test, so the model and the engine rule are held to one table
        cpp = open(self.CPP, encoding='utf-8').read()
        for (slot, w, h, x, y), want in self.CASES:
            call = 'chaos::fontSlotSpare(%d, %d, %d, %d, %d), {%s}' % (
                slot, w, h, x, y, ', '.join('{%d, %d}' % p for p in want))
            self.assertIn(call, cpp)

    def test_the_engine_gives_them_back(self):
        # the model trusts the engine: base patch 0236 puts the spare squares on the free list of the half size
        text = open(self.PATCH, encoding='utf-8').read()
        self.assertIn('+++ b/src/framework/graphics/chaosfontslot.h', text)
        self.assertIn('+++ b/src/framework/graphics/atlas.cpp', text)
        self.assertIn('+        for (const auto& spare : chaos::fontSlotSpare(32 << index, sheet.width(), sheet.height(), '
                      'location.x, location.y))', text)
        self.assertIn('+            m_locations[1][index - 1].push_back(Point(spare.first, spare.second));', text)


class ShippedAtlasTest(unittest.TestCase):
    """the font atlas of the assembled client, without the base tree (O898): the base fonts of base_fonts.csv (names and
    sheet sizes only) under the overlay's data/fonts, as assemble_client.sh lays them out. A font set that does not fit
    stops the client at start ("[Atlas] Out of space for new fonts"); windows-package run 147 found it only there."""
    HERE = os.path.dirname(os.path.abspath(__file__))
    BASE = os.path.join(HERE, 'base_fonts.csv')
    OVERLAY = os.path.join(HERE, '..', 'overlay', 'data', 'fonts')

    def test_shipped_set_fits(self):
        self.assertTrue(M.atlas_check_with_base(self.BASE, self.OVERLAY, quiet=True))

    def test_room_left(self):
        # room for one more 512 sheet after the shipped set, so the next font does not stop the client at once
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(M.atlas_check_with_base(self.BASE, self.OVERLAY))
        free = int(out.getvalue().strip().splitlines()[-1].split('free ')[1].split(' px')[0])
        self.assertGreaterEqual(free, 512 * 512)

    def test_base_list(self):
        rows = M.read_base_list(self.BASE)
        names = {r[1] for r in rows}
        for n in ('Icon-VBold-11px', 'Verdana Bold-11px', 'verdana-11px-antialised', 'cipsoftFont'):
            self.assertIn(n, names)
        for rel, name, tex, w, h in rows:
            self.assertTrue(rel.endswith('.otfont'), rel)
            if tex:
                self.assertTrue(0 < w <= 2048 and 0 < h <= 2048, rel)

    def test_base_list_round_trip(self):
        import tempfile, shutil
        d = tempfile.mkdtemp()
        try:
            fonts = os.path.join(d, 'fonts')
            os.makedirs(os.path.join(fonts, 'sub'))
            open(os.path.join(fonts, 'a.png'), 'wb').write(M.png_stub(352, 210))
            open(os.path.join(fonts, 'a.otfont'), 'w').write('Font\n  name: a\n  texture: a\n')
            open(os.path.join(fonts, 'sub', 'b.png'), 'wb').write(M.png_stub(120, 112))
            open(os.path.join(fonts, 'sub', 'b.otfont'), 'w').write('Font\n  name: b\n  texture: b.png\n')
            open(os.path.join(fonts, 'c.otfont'), 'w').write('Font\n  name: c\n  texture: /data/fonts/a\n')
            self.assertEqual(M.base_font_rows(fonts), [('a.otfont', 'a', 'a.png', 352, 210),
                                                      ('c.otfont', 'c', '', 0, 0),
                                                      ('sub/b.otfont', 'b', 'sub/b.png', 120, 112)])
            csv_path = os.path.join(d, 'base.csv')
            M.write_base_list(fonts, csv_path)
            self.assertEqual(M.read_base_list(csv_path), M.base_font_rows(fonts))
            # an overlay file of the same path replaces the base one: here a stub with the name of a loaded font
            overlay = os.path.join(d, 'overlay')
            os.makedirs(overlay)
            open(os.path.join(overlay, 'c.otfont'), 'w').write('Font\n  name: a\n  texture: a\n')
            self.assertTrue(M.atlas_check_with_base(csv_path, overlay, quiet=True))
        finally:
            shutil.rmtree(d)


class AtlasTest(unittest.TestCase):
    def test_buddy_like_the_client(self):
        a = M.Atlas()
        self.assertEqual(a.place(300, 300, 'a'), (0, 0))      # 512: 2048 -> 1024 -> 512 split
        self.assertEqual(a.place(200, 200, 'b'), (0, 512))     # 256: the next 512 is split
        self.assertEqual(a.free_area(), 2048 * 2048 - 512 * 512 - 256 * 256)

    def test_spare_squares_back(self):
        # base patch 0236 (O898): a wide short sheet gives the lower half of its slot back, and the next sheet takes it
        a = M.Atlas()
        self.assertEqual(a.place(300, 200, 'a'), (0, 0))      # 512 slot, 300 x 200: (0, 256) and (256, 256) come back
        self.assertEqual(a.place(200, 200, 'b'), (0, 256))     # a 256 sheet takes the first of them
        self.assertEqual(a.free_area(), 2048 * 2048 - 512 * 256 - 256 * 256)
        self.assertEqual(a.place(200, 100, 'c'), (256, 256))   # 200 x 100: its lower half (two 128 squares) comes back
        self.assertEqual(a.free_area(), 2048 * 2048 - 512 * 256 - 256 * 256 - 256 * 128)

    def test_out_of_space(self):
        a = M.Atlas()
        for i in range(16):
            self.assertIsNotNone(a.place(512, 512))
        self.assertIsNone(a.place(10, 10))
        self.assertEqual(a.free_area(), 0)

    def test_fragmentation(self):
        # 63 slots of 256 and one 512 request: a 256 left over cannot take a 512
        a = M.Atlas()
        for i in range(63):
            a.place(256, 256)
        self.assertEqual(a.free_area(), 65536)
        self.assertIsNone(a.place(300, 10))
        self.assertIsNotNone(a.place(200, 200))

    def test_png_size(self):
        import tempfile, zlib
        d = tempfile.mkdtemp()
        p = os.path.join(d, 'a.png')
        ihdr = struct.pack('>II5B', 300, 17, 8, 6, 0, 0, 0)
        with open(p, 'wb') as f:
            crc = struct.pack('>I', zlib.crc32(b'IHDR' + ihdr))
            f.write(b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + ihdr + crc)
        self.assertEqual(M.png_size(p), (300, 17))
        open(p, 'wb').write(b'not a png at all, not at all')
        self.assertIsNone(M.png_size(p))

    def test_axis_values(self):
        axes = [{'name': b'Weight', 'minimum': 400, 'default': 400, 'maximum': 900},
                {'name': b'Width', 'minimum': 75, 'default': 100, 'maximum': 100}]
        self.assertEqual(M.axis_values(axes, {}), [400, 100])
        self.assertEqual(M.axis_values(axes, {'wght': 600}), [600, 100])
        self.assertEqual(M.axis_values(axes, {'wght': 1000, 'wdth': 50}), [900, 75])  # clamped to the range
        with self.assertRaises(KeyError):
            M.axis_values(axes, {'opsz': 12})

    def test_check_folder(self):
        import tempfile
        d = tempfile.mkdtemp()
        try:
            from PIL import Image
        except ImportError:
            self.skipTest(testskip.skip('Pillow', 'the atlas folder check'))
        Image.new('RGBA', (300, 200)).save(os.path.join(d, 'x.png'))
        open(os.path.join(d, 'x.otfont'), 'w').write(M.otfont_text('x', 'x', 10, 10, 10, 3))
        os.mkdir(os.path.join(d, 'sub'))
        Image.new('RGBA', (100, 100)).save(os.path.join(d, 'sub', 'y.png'))
        open(os.path.join(d, 'sub', 'y.otfont'), 'w').write(M.otfont_text('y', 'y', 10, 10, 10, 3))
        self.assertEqual([os.path.basename(p) for p in M.load_order([d])], ['y.otfont', 'x.otfont'])
        self.assertTrue(M.atlas_check([d], quiet=True))
        # a second font of the same name is skipped by the client: it takes no slot, so 63 more 256 sheets still fit
        Image.new('RGBA', (2048, 2048)).save(os.path.join(d, 'big.png'))
        open(os.path.join(d, 'z.otfont'), 'w').write(M.otfont_text('x', 'big', 10, 10, 10, 3))
        self.assertTrue(M.atlas_check([d], quiet=True))


class InkCurve(unittest.TestCase):
    def test_ends_stay_and_the_middle_fills(self):
        mask = Image.new('L', (3, 1))
        mask.putdata([0, 128, 255])
        self.assertEqual(list(M.ink_curve(mask, 1.0).getdata()), [0, 128, 255])
        low, mid, high = M.ink_curve(mask, 0.7).getdata()
        self.assertEqual((low, high), (0, 255))
        self.assertGreater(mid, 128)


if __name__ == '__main__':
    unittest.main()
