#!/usr/bin/env python3
"""Floating number fonts of game_damagescatter (O877): the CC0 pixel number glyphs as OTClient bitmap fonts.

usage:
  python3 -I client/tools/gen_number_fonts.py           # write the sheets and .otfont files
  python3 -I client/tools/gen_number_fonts.py --check   # rebuild in memory, exit 1 unless the files match byte for byte

Source: client/tools/number_fonts/<style>_<size>.png and .json (a CC0 1.0 pack, docs/CREDITS.md; the json holds each
glyph's rectangle on the sheet, xoffset / yoffset and xadvance; every glyph carries its own outline, shadow and colour
ramp). Output: client/overlay/data/fonts/numbers/chaos-number-<style>-<size>px.png / .otfont (client_styles loads
data/fonts recursively).

The OTClient bitmap font is a grid: glyph `first-glyph + i` is cell i, row by row. The client reads a glyph's width
from the sheet (the last column with any alpha) and draws the next glyph at width + spacing x. Every glyph of the pack
is the same padded box (w = ink + 2 * padding, xadvance = w - 3 for the 8 px glyphs, w - 4 for the 16 px ones), so
each glyph sits at the left of its cell, its last box column is marked with one pixel of alpha 1 (invisible, like
make_fonts.py) and the .otfont spacing x is xadvance - w: the client then spaces the glyphs as the pack does.

The pack has no lowercase letters but `x`; the short numbers of the client (base patch 0018: "15.3k", "2.1M") need a
`k`. It is drawn here from a hand-placed fill mask (KFILL, the pack's K with the arms lowered under a stem of two
rows) with the style rules learned from the style's own K: outline ring(s) round the fill (8 neighbours), a shadow of
one (8 px) or two (16 px) rows under the ink, the fill coloured by row (ramp), the top edge of a stroke in the top
colour and, in the 16 px glyphs, the bottom edge in the bottom shade. The rules rebuild the pack's K pixel for pixel
(gen_number_fonts_test.py), so the k is drawn the way the pack draws its letters.

Colours: the client multiplies a glyph by the text colour. A font that carries its colour is shown with white text;
the damage font (white to warm grey) keeps the element colour the server sends. Two ramps are turned to the colours
the game uses today, since the pack colour would mislead: poison (purple in the pack) to the green of the poison
numbers, heal (green in the pack, the poison colour of this game) to the cyan of the heal numbers. The turn is one
hue rotation per font, so the hue-shifted shading of the ramp stays. Gold and XP are built but no number type uses
them yet (client/MANIFEST.md "Pixel number fonts (O877)").

Pure Python apart from Pillow to read the source sheets; the PNG writer is our own (one filter byte 0 per row, zlib
level 9), so the bytes do not move with the Pillow version."""
import colorsys
import json
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'number_fonts')
OUT = os.path.join(HERE, '..', 'overlay', 'data', 'fonts', 'numbers')
sys.path.insert(0, HERE)
import make_fonts  # noqa: E402  (layout and the .otfont text)

FIRST = 32
LAST = ord('k')  # space .. 'k': digits, + - % ! ? . , &, A-Z and the k of the short numbers; one 128 / 256 slot

# style key, source, recolour (target hue in degrees of the ramp's middle colour, or None)
FONTS = [
    ('damage', 'damage_8', None),        # white to warm grey: keeps the server's element colour
    ('critical', 'critical_16', None),
    ('heal', 'heal_8', 180.0),           # the heal numbers' cyan (TEXTCOLOR_MAYABLUE)
    ('mana', 'mana_8', None),
    ('poison', 'poison_8', 120.0),       # the poison numbers' green (TEXTCOLOR_LIGHTGREEN)
    ('burn', 'burn_8', None),
    ('gold', 'gold_8', None),            # no number type yet
    ('xp', 'xp_8', None),                # no number type yet (its teal is the heal cyan)
]

# the glyphs the style rules are learned from (and rebuilt by in the test)
LEARN = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'

# the lowercase k: fill mask of the 8 px glyph, 8 rows; the 16 px glyph doubles it (the pack's big glyphs are its
# small ones at 2x)
KFILL = [
    'XX....',
    'XX....',
    'XX..XX',
    'XX.XX.',
    'XXXX..',
    'XX.XX.',
    'XX..XX',
    'XX..XX',
]


# ---------------------------------------------------------------- pure parts (tested)
def png_bytes(w, h, pixels):
    """RGBA PNG of `pixels` (rows of (r, g, b, a) tuples), deterministic"""
    raw = bytearray()
    for row in pixels:
        raw.append(0)
        for p in row:
            raw.extend(p)

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))


def blank(w, h):
    return [[(0, 0, 0, 0)] * w for _ in range(h)]


def crop(img, x, y, w, h):
    return [list(r[x:x + w]) for r in img[y:y + h]]


def mask_of(rows, scale=1):
    """set of (y, x) of a text mask, each cell scale x scale"""
    out = set()
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c == 'X':
                for dy in range(scale):
                    for dx in range(scale):
                        out.add((y * scale + dy, x * scale + dx))
    return out


def dilate(cells):
    return {(y + dy, x + dx) for (y, x) in cells for dy in (-1, 0, 1) for dx in (-1, 0, 1)}


def big(json_data):
    return json_data['glyph_height'] >= 16


def rings(json_data):
    """outline rings round the fill: one in the 8 px glyphs, a dark one and a light rim in the 16 px ones"""
    return 2 if big(json_data) else 1


def shadow_rows(json_data):
    return 2 if big(json_data) else 1


def layers(fill, n_rings, n_shadow):
    """the parts of a glyph from its fill: [ring1, ring2 ...], shadow (cells under the ink, not ink)"""
    ink = set(fill)
    out = []
    for _ in range(n_rings):
        ring = dilate(ink) - ink
        out.append(ring)
        ink |= ring
    shadow = set()
    for k in range(1, n_shadow + 1):
        shadow |= {(y + k, x) for (y, x) in ink}
    return out, shadow - ink


def fill_role(fill, y, x, bottom_shade):
    """'top' (the cell above is not fill), 'bottom' (16 px only: the cell below is not fill) or 'ramp'"""
    if (y - 1, x) not in fill:
        return 'top'
    if bottom_shade and (y + 1, x) not in fill:
        return 'bottom'
    return 'ramp'


def learn_style(pairs, json_data):
    """colours of a style from its glyphs: pairs of (glyph pixels, fill mask in glyph coordinates). Answers
    {'rings': [c ...], 'shadow': c, 'fill': {(role, row): c}}; ValueError when one part, or one role of one row, has
    two colours (the rules would not rebuild the pack's glyphs)"""
    n_r, n_s = rings(json_data), shadow_rows(json_data)
    bottom_shade = big(json_data)
    seen = {}

    def add(key, glyph, cells):
        for (y, x) in cells:
            if 0 <= y < len(glyph) and 0 <= x < len(glyph[0]):
                seen.setdefault(key, set()).add(tuple(glyph[y][x]))
    for glyph, fill in pairs:
        ring_cells, shadow = layers(fill, n_r, n_s)
        for i, cells in enumerate(ring_cells):
            add(('ring', i), glyph, cells)
        add(('shadow', 0), glyph, shadow)
        for (y, x) in fill:
            add((fill_role(fill, y, x, bottom_shade), y), glyph, [(y, x)])
    for key, cols in seen.items():
        if len(cols) != 1:
            raise ValueError('%s %d has %d colours' % (key[0], key[1], len(cols)))
    one = {k: v.pop() for k, v in seen.items()}
    return {'rings': [one[('ring', i)] for i in range(n_r)], 'shadow': one[('shadow', 0)],
            'fill': {k: v for k, v in one.items() if k[0] in ('top', 'bottom', 'ramp')}}


def fill_colour(style, role, y):
    """the colour of a fill cell: its role on its row, else the ramp of its row, else the nearest ramp row"""
    f = style['fill']
    if (role, y) in f:
        return f[(role, y)]
    if ('ramp', y) in f:
        return f[('ramp', y)]
    rows = sorted(r for (k, r) in f if k == 'ramp')
    return f[('ramp', min(rows, key=lambda r: (abs(r - y), r)))]


def draw_glyph(style, json_data, fill, w, h):
    """a glyph w x h drawn from a fill mask (glyph coordinates) by the style rules"""
    img = blank(w, h)
    ring_cells, shadow = layers(fill, rings(json_data), shadow_rows(json_data))
    bottom_shade = big(json_data)

    def put(cells, c):
        for (y, x) in cells:
            if 0 <= y < h and 0 <= x < w:
                img[y][x] = c
    put(shadow, style['shadow'])
    for cells, c in zip(ring_cells, style['rings']):
        put(cells, c)
    for (y, x) in fill:
        put([(y, x)], fill_colour(style, fill_role(fill, y, x, bottom_shade), y))
    return img


def outer_colours(glyph, json_data):
    """the colours of the outline ring(s) and the shadow: what the K (a full box) shows on the rows above its fill
    and on its last ink row"""
    pad = json_data['padding']
    w = len(glyph[0])
    out = set()
    for y in range(pad):
        out |= {tuple(glyph[y][x]) for x in range(w) if glyph[y][x][3] > 0}
    last = max(y for y in range(len(glyph)) if any(p[3] > 0 for p in glyph[y]))
    out |= {tuple(glyph[last][x]) for x in range(w) if glyph[last][x][3] > 0}
    return out


def fill_from_glyph(glyph, outer):
    """the fill mask of a pack glyph: its ink that is not of an outline or shadow colour"""
    return {(y, x) for y in range(len(glyph)) for x in range(len(glyph[0]))
            if glyph[y][x][3] > 0 and tuple(glyph[y][x]) not in outer}


def hue_rotation(colours, target_deg):
    """degrees to turn a ramp so its middle colour (by brightness, among the saturated ones) lands on target"""
    sat = sorted((c for c in colours if colorsys.rgb_to_hsv(*[v / 255 for v in c[:3]])[1] > 0.25),
                 key=lambda c: sum(c[:3]))
    if not sat:
        return 0.0
    mid = sat[len(sat) // 2]
    h = colorsys.rgb_to_hsv(*[v / 255 for v in mid[:3]])[0] * 360
    return target_deg - h


def turn(c, deg):
    """a colour turned by deg degrees of hue, saturation and value kept"""
    if c[3] == 0 or deg == 0:
        return c
    h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in c[:3]])
    r, g, b = colorsys.hsv_to_rgb((h + deg / 360.0) % 1.0, s, v)
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)), c[3])


def recolour(img, deg):
    return [[turn(p, deg) for p in row] for row in img]


def mark_width(glyph):
    """the last column of the box gets alpha 1 when empty, so the client measures the whole box"""
    w = len(glyph[0])
    if all(row[w - 1][3] == 0 for row in glyph):
        glyph[0][w - 1] = (0, 0, 0, 1)
    return glyph


def font_name(key, json_data):
    return 'chaos-number-%s-%dpx' % (key, json_data['glyph_height'])


# ---------------------------------------------------------------- build
def read_png(path):
    from PIL import Image
    im = Image.open(path).convert('RGBA')
    w, h = im.size
    b = im.tobytes()
    data = [tuple(b[i:i + 4]) for i in range(0, len(b), 4)]
    return [data[y * w:(y + 1) * w] for y in range(h)]


def load(src):
    with open(os.path.join(SRC, src + '.json'), encoding='utf-8') as f:
        d = json.load(f)
    return d, read_png(os.path.join(SRC, src + '.png'))


def style_of(d, out):
    """the style rules learned from the letters and digits of a sheet (out: as glyphs_of builds it)"""
    outer = outer_colours(out['K'][0], d)
    pairs = [(out[ch][0], fill_from_glyph(out[ch][0], outer)) for ch in LEARN if ch in out]
    return learn_style(pairs, d), outer


def glyphs_of(d, sheet):
    """{char: (glyph pixels, xadvance, json row)} of a source sheet, the k added"""
    out = {}
    for c in d['chars']:
        out[c['char']] = (crop(sheet, c['x'], c['y'], c['w'], c['h']), c['xadvance'], c)
    K, _, kc = out['K']
    scale = 2 if big(d) else 1
    pad = d['padding']
    kfill = {(y + pad, x + pad) for (y, x) in mask_of(KFILL, scale)}
    style, _outer = style_of(d, out)
    kw = len(KFILL[0]) * scale + 2 * pad
    kimg = draw_glyph(style, d, kfill, kw, len(K))
    out['k'] = (kimg, kw - (kc['w'] - kc['xadvance']), dict(kc, w=kw, char='k'))
    return out


def build_font(key, src, hue):
    """{filename: bytes} of one font"""
    d, sheet = load(src)
    glyphs = glyphs_of(d, sheet)
    deg = 0.0
    if hue is not None:
        cols = {p for g, _, _ in glyphs.values() for row in g for p in row if p[3] > 0}
        deg = hue_rotation(cols, hue)
    over = {c['w'] - c['xadvance'] for _, _, c in glyphs.values()}
    if len(over) != 1:
        raise ValueError('%s: glyph boxes overhang their advance unevenly %r' % (src, over))
    over = over.pop()
    cell_w = max(len(g[0]) for g, _, _ in glyphs.values())
    cell_h = max(len(g) for g, _, _ in glyphs.values())
    count = LAST - FIRST + 1
    cols, rows, W, H, _slot = make_fonts.layout(count, cell_w, cell_h)
    img = blank(W, H)
    for i in range(count):
        ch = chr(FIRST + i)
        if ch == ' ' or ch not in glyphs:
            continue
        g = mark_width([list(r) for r in glyphs[ch][0]])
        if deg:
            g = recolour(g, deg)
        x0, y0 = (i % cols) * cell_w, (i // cols) * cell_h
        for y, row in enumerate(g):
            for x, p in enumerate(row):
                img[y0 + y][x0 + x] = p
    name = font_name(key, d)
    space = glyphs[' '][1] + over
    text = make_fonts.otfont_text(
        name, name, cell_h, cell_w, cell_h, space, first=FIRST, y_offset=0, spacing=(-over, 0),
        comment='Cinders of Chaos (O877): a floating number font of game_damagescatter, made by\n'
                'client/tools/gen_number_fonts.py from client/tools/number_fonts/%s (CC0 1.0, docs/CREDITS.md).\n'
                'Do not edit: run the generator.' % src)
    return {name + '.png': png_bytes(W, H, img), name + '.otfont': text.encode('utf-8')}


def build_all():
    out = {}
    for key, src, hue in FONTS:
        out.update(build_font(key, src, hue))
    return out


def main(argv):
    check = '--check' in argv
    files = build_all()
    bad = []
    if check:
        for n, data in sorted(files.items()):
            p = os.path.join(OUT, n)
            if not os.path.exists(p) or open(p, 'rb').read() != data:
                bad.append(n)
        extra = sorted(set(os.listdir(OUT)) - set(files)) if os.path.isdir(OUT) else []
        for n in extra:
            bad.append(n + ' (not made by the generator)')
        if bad:
            print('gen_number_fonts: out of date: %s; run python3 -I client/tools/gen_number_fonts.py' % ', '.join(bad))
            return 1
        print('gen_number_fonts: %d files up to date' % len(files))
        return 0
    os.makedirs(OUT, exist_ok=True)
    for n, data in sorted(files.items()):
        with open(os.path.join(OUT, n), 'wb') as f:
            f.write(data)
    print('gen_number_fonts: wrote %d files to %s' % (len(files), os.path.relpath(OUT)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
