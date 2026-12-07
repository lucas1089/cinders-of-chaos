#!/usr/bin/env python3
"""UI kit of the design system (docs/UI_DESIGN_SYSTEM.md): tokens and the image-border pieces of the base components.

usage: python3 -I client/tools/gen_ui_kit.py            write the pieces and the token table
       python3 -I client/tools/gen_ui_kit.py --check    fail when a committed file differs from what this draws
       python3 -I client/tools/gen_ui_kit.py --preview DIR   also write preview sheets (never committed):
                 kit_states.png (every component in every state, 1x and 2x), mock_1280x720.png, mock_960x540.png

Writes
  client/overlay/data/images/chaos/kit/*.png      1x pieces (what client_chaos_theme/chaos_kit.otui uses)
  client/overlay/data/images/chaos/kit/x2/*.png   the same pieces drawn at 2x (same layout, borders x2)
  client/overlay/modules/client_chaos_theme/kit_tokens.lua   TOKENS and SIZES as a Lua table (ChaosKit)

Flat art only: solid token colours, 1 px lines (2 px at 2x), chamfered corners, no texture, no blur, so the
pieces stay crisp under the engine's integer UI scale. Glyphs (close X, check mark, chevrons) are rasterised by a
4 x 4 coverage sample in plain Python, so the pixels do not depend on the Pillow version. Deterministic.
Every piece that tints (badge, rarity rim) is white and takes its colour from image-color in the style.
Needs Pillow only.
"""
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'client', 'overlay', 'data', 'images', 'chaos', 'kit')
LUA_OUT = os.path.join(ROOT, 'client', 'overlay', 'modules', 'client_chaos_theme', 'kit_tokens.lua')
FONTS = os.path.join(ROOT, 'client', 'overlay', 'data', 'fonts')

# ====================================================================== tokens
# The one list of colours. docs/UI_DESIGN_SYSTEM.md "Colour tokens" and chaos_kit.otui use exactly these
# (gen_ui_kit_test.py holds both). A value with 8 hex digits carries alpha.
TOKENS = [
    # surfaces
    ('surface.base', '#131117'),        # window body
    ('surface.title', '#1a171f'),       # window title bar, toast
    ('surface.inset', '#0c0b0f'),       # wells: panels, slots, inputs, tracks
    ('surface.raised', '#221e28'),      # secondary button, hovered row
    ('surface.raisedHover', '#2c2733'),
    ('surface.raisedPressed', '#18151c'),
    ('surface.selected', '#2a1d14'),    # selected row / tab body (ember tint)
    ('surface.tooltip', '#0f0d12'),
    ('surface.disabled', '#18161b'),
    ('scrim', '#000000a0'),             # behind a modal
    # borders
    ('border.outer', '#050406'),        # 1 px ring that lifts a window off the map
    ('border.subtle', '#2b2731'),
    ('border.strong', '#433c4a'),
    ('border.disabled', '#24212a'),
    ('highlight', '#2f2a36'),           # 1 px top light of a raised surface
    # text
    ('text.primary', '#ece5d8'),
    ('text.secondary', '#aaa192'),
    ('text.muted', '#8a8176'),
    ('text.disabled', '#5a534b'),
    ('text.onAccent', '#1c1208'),
    # accent: ember = act here, focus, selection
    ('accent', '#e58a3a'),
    ('accent.hover', '#f4a35c'),
    ('accent.pressed', '#b86a26'),
    ('accent.edge', '#8a4a16'),
    # meanings
    ('danger', '#a8321f'),
    ('danger.hover', '#b8382a'),
    ('danger.pressed', '#86271b'),
    ('danger.edge', '#5e1a13'),
    ('danger.text', '#f07a66'),
    ('success', '#5fb35a'),
    ('warning', '#e3c04f'),
    ('info', '#5c93d9'),
    # rarity (same values as game_itemtooltip / client_chaos_access)
    ('rarity.common', '#c8c8c8'),
    ('rarity.uncommon', '#5ccf5c'),
    ('rarity.magic', '#4a90ff'),
    ('rarity.rare', '#a35cf0'),
    ('rarity.legendary', '#ffd040'),
    ('rarity.divine', '#c8e8ff'),
    ('rarity.unique', '#e07b24'),
    ('rarity.set', '#58c878'),
    # bars
    ('bar.health', '#b3261e'),
    ('bar.mana', '#2f5fc4'),
    ('bar.xp', '#3fb8a8'),
    ('bar.shield', '#9a92ff'),
    # class lines (party frames, inspect): one hue a line of three classes (UI revamp batch 1)
    ('class.warrior', '#d9743a'),
    ('class.ranger', '#6fbf5a'),
    ('class.mystic', '#5a9be0'),
    ('class.rogue', '#a77be0'),
    ('class.monk', '#e0b84a'),
    ('class.necro', '#4fc2b0'),
    ('class.templar', '#f0e0a0'),
    ('class.none', '#9a9088'),
    # two item tints that are no rarity: chaos orbs and corrupted rolls, veiled (unrevealed) mods
    ('tint.chaos', '#e080d0'),
    ('tint.veiled', '#b48cff'),
    # spell elements (Spellbook names, area grid; UI revamp batch 2): one hue an element, 4.5:1 on every surface
    ('element.fire', '#ec6232'),
    ('element.ice', '#7fd3f0'),
    ('element.energy', '#b070ff'),
    ('element.earth', '#5fbf3a'),
    ('element.holy', '#f6e27a'),
    ('element.death', '#bc6ad4'),
    ('element.physical', '#b0a090'),
    ('element.healing', '#4fd07f'),
    ('element.lifedrain', '#ea5a72'),
    ('element.manadrain', '#5c88e8'),
    ('element.drown', '#4aa0d0'),
    ('element.arcane', '#d070e0'),
    ('white', '#ffffff'),
]
T = dict(TOKENS)

# spacing scale (logical px) and component sizes: desktop / mobile ($mobile)
SPACE = [('xxs', 2), ('xs', 4), ('s', 8), ('m', 12), ('l', 16), ('xl', 24), ('xxl', 32)]
SIZES = [
    # name, desktop, mobile
    ('titleBar', 28, 36),
    ('button', 24, 32),
    ('iconButton', 24, 32),
    ('close', 24, 32),
    ('tab', 28, 36),
    ('row', 24, 36),
    ('slot', 36, 44),
    ('input', 24, 32),
    ('checkbox', 16, 24),
    ('scrollbar', 8, 12),
    ('sliderKnob', 12, 16),
    ('progress', 12, 16),
    ('badge', 16, 18),
]
# fonts the engine has (client/overlay/data/fonts) by role
FONT_ROLES = [
    ('display', 'chaos-subtitle-16px'),
    ('title', 'chaos-heading-14px'),
    ('body', 'verdana-11px-rounded'),
    # button labels (UI revamp batch 1): no outline. The body sheet has a black outline baked in; dark text with a black
    # rim on the ember fill read muddy. PT Sans without a rim is crisp on every fill; 13 px on a phone
    ('label', 'chaos-body-12px'),
    ('labelMobile', 'chaos-body-13px'),
    ('caption', 'verdana-9px-rounded'),
    ('count', 'verdana-9px-bold'),
    ('overGame', 'chaos-outline-11px'),
]


def rgba(name_or_hex):
    h = T.get(name_or_hex, name_or_hex).lstrip('#')
    a = int(h[6:8], 16) if len(h) == 8 else 255
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


CLEAR = (0, 0, 0, 0)


# ====================================================================== raster helpers
def new(w, h):
    return Image.new('RGBA', (w, h), CLEAR)


def blend(img, x, y, col, cov=1.0):
    """col over the pixel at x, y with coverage cov (0..1)."""
    if cov <= 0:
        return
    r, g, b, a = col
    sa = a * cov / 255.0
    dr, dg, db, da = img.getpixel((x, y))
    da /= 255.0
    oa = sa + da * (1 - sa)
    if oa <= 0:
        return
    out = []
    for s, d in ((r, dr), (g, dg), (b, db)):
        out.append(int(round((s * sa + d * da * (1 - sa)) / oa)))
    img.putpixel((x, y), (out[0], out[1], out[2], int(round(oa * 255))))


def cham_fill(img, x0, y0, x1, y1, col, c=0, replace=True):
    """Fill [x0, x1) x [y0, y1) with corners cut by c px (a pixel stair: dx + dy < c is left out)."""
    for y in range(max(0, y0), min(img.height, y1)):
        for x in range(max(0, x0), min(img.width, x1)):
            if c:
                dx = min(x - x0, x1 - 1 - x)
                dy = min(y - y0, y1 - 1 - y)
                if dx + dy < c:
                    continue
            if replace:
                img.putpixel((x, y), col)
            else:
                blend(img, x, y, col)


def box(w, h, s, layers, c=1):
    """A chamfered box of nested 1-unit rings. layers: list of colours or None from the outside in; the last one
    fills the rest. Each ring is s px wide; the chamfer shrinks by one unit per ring, so a 2 unit chamfer gets a
    diagonal border."""
    img = new(w, h)
    for i, col in enumerate(layers):
        k = i * s
        if col is not None:
            cham_fill(img, k, k, w - k, h - k, rgba(col), max(0, (c - i) * s))
    return img


def hline(img, x0, x1, y, col, s=1):
    for yy in range(y, y + s):
        for x in range(x0, x1):
            img.putpixel((x, yy), rgba(col))


def vline(img, x, y0, y1, col, s=1):
    for xx in range(x, x + s):
        for y in range(y0, y1):
            img.putpixel((xx, y), rgba(col))


def _inside(pts, px, py):
    n = len(pts)
    ins = False
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
            ins = not ins
        j = i
    return ins


def poly(img, pts, col, ox=0, oy=0):
    """Antialiased polygon by a 4 x 4 coverage sample (pure Python, version independent)."""
    pts = [(x + ox, y + oy) for x, y in pts]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(img.height, int(max(ys)) + 1)):
        for x in range(max(0, int(min(xs))), min(img.width, int(max(xs)) + 1)):
            n = 0
            for sy in range(4):
                for sx in range(4):
                    if _inside(pts, x + (sx + 0.5) / 4, y + (sy + 0.5) / 4):
                        n += 1
            if n:
                blend(img, x, y, rgba(col), n / 16.0)


def stroke(img, p0, p1, w, col, ox=0, oy=0):
    """A straight stroke of width w as a quad."""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    ln = (dx * dx + dy * dy) ** 0.5 or 1.0
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    poly(img, [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], col, ox, oy)


def glyph_x(img, cx, cy, r, w, col):
    stroke(img, (cx - r, cy - r), (cx + r, cy + r), w, col)
    stroke(img, (cx - r, cy + r), (cx + r, cy - r), w, col)


def glyph_check(img, cx, cy, r, w, col):
    stroke(img, (cx - r, cy), (cx - r * 0.3, cy + r * 0.7), w, col)
    stroke(img, (cx - r * 0.3 - w * 0.25, cy + r * 0.7 + w * 0.25), (cx + r, cy - r * 0.75), w, col)


def glyph_chevron(img, cx, cy, r, w, col, down=True):
    k = 1 if down else -1
    stroke(img, (cx - r, cy - k * r / 2), (cx + w * 0.2, cy + k * (r / 2 + w * 0.2)), w, col)
    stroke(img, (cx - w * 0.2, cy + k * (r / 2 + w * 0.2)), (cx + r, cy - k * r / 2), w, col)


def sheet(cells):
    """Stack equal cells top to bottom."""
    w, h = cells[0].size
    out = new(w, h * len(cells))
    for i, c in enumerate(cells):
        out.paste(c, (0, i * h))
    return out


# ====================================================================== pieces
STATES5 = ['normal', 'hover', 'pressed', 'disabled', 'focus']


def window(s, bar):
    """Window frame: outer ring, strong border, title bar of `bar` px, a divider, the body. 48 wide."""
    W = 48 * s
    top = (2 + bar + 1) * s
    H = top + 24 * s
    img = box(W, H, s, ['border.outer', 'border.strong', 'surface.base'], c=2)
    cham_fill(img, 2 * s, 2 * s, W - 2 * s, (2 + bar) * s, rgba('surface.title'), 0)
    hline(img, 2 * s, W - 2 * s, 2 * s, 'highlight', s)
    hline(img, 2 * s, W - 2 * s, (2 + bar) * s, 'border.subtle', s)
    # keep the diagonal of the chamfer: re-cut the two top corners of the bar
    for y in range(2 * s, 3 * s):
        for x in list(range(2 * s, 3 * s)) + list(range(W - 3 * s, W - 2 * s)):
            img.putpixel((x, y), rgba('border.strong'))
    return img


def button(s, kind, state):
    n = 24 * s
    pal = {
        'primary': {'normal': ('accent.edge', 'accent', 'accent.hover'),
                    'hover': ('accent.edge', 'accent.hover', '#fbbf80'),
                    'pressed': ('accent.edge', 'accent.pressed', None),
                    'disabled': ('border.disabled', 'surface.disabled', None),
                    'focus': ('text.primary', 'accent', 'accent.hover')},
        'secondary': {'normal': ('border.strong', 'surface.raised', 'highlight'),
                      'hover': ('#57505f', 'surface.raisedHover', '#3a3442'),
                      'pressed': ('border.strong', 'surface.raisedPressed', None),
                      'disabled': ('border.disabled', 'surface.disabled', None),
                      'focus': ('accent', 'surface.raised', 'highlight')},
        'danger': {'normal': ('danger.edge', 'danger', '#bb4836'),
                   'hover': ('danger.edge', 'danger.hover', '#cc5444'),
                   'pressed': ('danger.edge', 'danger.pressed', None),
                   'disabled': ('border.disabled', 'surface.disabled', None),
                   'focus': ('text.primary', 'danger', '#bb4836')},
    }[kind][state]
    edge, fill, top = pal
    img = box(n, n, s, [edge, fill], c=1)
    if top:
        hline(img, s, n - s, s, top, s)
    if state == 'pressed':
        hline(img, s, n - s, s, 'border.outer', s)
    if state == 'focus' and kind != 'secondary':
        # a second ring inside the edge so the focus reads on a filled button too
        for i in range(s):
            k = s + i
            for x in range(k, n - k):
                img.putpixel((x, k), rgba('text.primary'))
                img.putpixel((x, n - 1 - k), rgba('text.primary'))
            for y in range(k, n - k):
                img.putpixel((k, y), rgba('text.primary'))
                img.putpixel((n - 1 - k, y), rgba('text.primary'))
    return img


def icon_button(s, state, glyph=None, n0=24):
    n = n0 * s
    if state in ('normal', 'disabled'):
        img = new(n, n)
    elif state == 'focus':
        img = box(n, n, s, ['accent', 'surface.raised'], c=1)
    else:
        fill = {'hover': 'surface.raisedHover', 'pressed': 'surface.raisedPressed'}[state]
        img = box(n, n, s, [fill], c=1)
    if glyph == 'close':
        col = {'normal': 'text.secondary', 'hover': 'text.primary', 'pressed': 'text.primary',
               'disabled': 'text.disabled', 'focus': 'text.primary'}[state]
        if state == 'hover':
            img = box(n, n, s, ['danger'], c=1)
        glyph_x(img, n / 2, n / 2, 4.5 * s * n0 / 24, 1.6 * s * n0 / 24, col)
    return img


def tab(s, state):
    w, h = 32 * s, 28 * s
    img = new(w, h)
    if state in ('hover', 'pressed', 'focus', 'checked'):
        fill = {'hover': 'surface.raised', 'pressed': 'surface.raisedPressed', 'focus': 'surface.raised',
                'checked': 'surface.selected'}[state]
        cham_fill(img, 0, 0, w, h, rgba(fill), s)
    hline(img, 0, w, h - s, 'border.subtle', s)
    if state == 'checked':
        hline(img, 0, w, h - 2 * s, 'accent', 2 * s)
    if state == 'focus':
        hline(img, 0, w, h - 2 * s, 'text.secondary', s)
    return img


def row(s, state):
    w, h = 16 * s, 24 * s
    img = new(w, h)
    if state == 'hover':
        img = box(w, h, s, ['surface.raised'], c=1)
    elif state == 'pressed':
        img = box(w, h, s, ['surface.raisedPressed'], c=1)
    elif state == 'focus':
        img = box(w, h, s, ['accent', 'surface.base'], c=1)
    elif state == 'selected':
        img = box(w, h, s, ['surface.selected'], c=1)
        vline(img, 0, s, h - s, 'accent', 2 * s)
    return img


def slot(s, state):
    n = 36 * s
    edge = {'normal': 'border.subtle', 'hover': 'border.strong', 'pressed': 'border.strong',
            'disabled': 'border.disabled', 'focus': 'accent'}[state]
    fill = 'surface.disabled' if state == 'disabled' else 'surface.inset'
    img = box(n, n, s, [edge, fill], c=1)
    if state != 'disabled':
        # inner shade on the top and left: the well sits below the surface
        hline(img, s, n - s, s, '#08070a', s)
        vline(img, s, s, n - s, '#08070a', s)
    if state == 'pressed':
        hline(img, s, n - s, 2 * s, '#08070a', s)
    if state == 'focus':
        for i in range(s):
            k = s + i
            for x in range(k, n - k):
                img.putpixel((x, k), rgba('accent.edge'))
                img.putpixel((x, n - 1 - k), rgba('accent.edge'))
            for y in range(k, n - k):
                img.putpixel((k, y), rgba('accent.edge'))
                img.putpixel((n - 1 - k, y), rgba('accent.edge'))
    return img


def slot_rarity(s):
    """White rim inside a slot plus corner ticks: tinted by the item's rarity (image-color)."""
    n = 36 * s
    img = new(n, n)
    for i in range(s):
        k = s + i
        for x in range(k + s, n - k - s):
            img.putpixel((x, k), rgba('white'))
            img.putpixel((x, n - 1 - k), rgba('white'))
        for y in range(k + s, n - k - s):
            img.putpixel((k, y), rgba('white'))
            img.putpixel((n - 1 - k, y), rgba('white'))
    # corner ticks, 4 units long, 2 units thick
    t = 4 * s
    for cx, cy, dx, dy in ((s, s, 1, 1), (n - 1 - s, s, -1, 1), (s, n - 1 - s, 1, -1), (n - 1 - s, n - 1 - s, -1, -1)):
        for a in range(t):
            for b in range(2 * s):
                img.putpixel((cx + dx * a, cy + dy * b), rgba('white'))
                img.putpixel((cx + dx * b, cy + dy * a), rgba('white'))
    return img


def panel(s):
    return box(16 * s, 16 * s, s, ['border.subtle', 'surface.inset'], c=1)


def card(s):
    img = box(16 * s, 16 * s, s, ['border.subtle', 'surface.raised'], c=1)
    hline(img, s, 15 * s, s, 'highlight', s)
    return img


def tooltip(s):
    return box(16 * s, 16 * s, s, ['border.outer', 'border.strong', 'surface.tooltip'], c=2)


def toast(s, kind):
    img = box(24 * s, 24 * s, s, ['border.outer', 'border.strong', 'surface.title'], c=2)
    col = {'info': 'info', 'success': 'success', 'warning': 'warning', 'danger': 'danger'}[kind]
    vline(img, 2 * s, 2 * s, 22 * s, col, 3 * s)
    return img


def input_box(s, state):
    edge = {'normal': 'border.subtle', 'hover': 'border.strong', 'pressed': 'border.strong',
            'disabled': 'border.disabled', 'focus': 'accent'}[state]
    fill = 'surface.disabled' if state == 'disabled' else 'surface.inset'
    img = box(24 * s, 24 * s, s, [edge, fill], c=1)
    if state != 'disabled':
        hline(img, s, 23 * s, s, '#08070a', s)
    return img


def checkbox(s, state, checked, n0=16):
    n = n0 * s
    edge = {'normal': 'border.strong', 'hover': '#5c5466', 'disabled': 'border.disabled', 'focus': 'accent'}[state]
    if checked and state != 'disabled':
        fill = 'accent.hover' if state == 'hover' else 'accent'
        edge = 'accent.edge' if state != 'focus' else 'text.primary'
    else:
        fill = 'surface.disabled' if state == 'disabled' else 'surface.inset'
    img = new(n, n)
    b = box(n - 2 * s, n - 2 * s, s, [edge, fill], c=1)
    img.paste(b, (s, s))
    if checked:
        col = 'text.disabled' if state == 'disabled' else 'text.onAccent'
        glyph_check(img, n / 2 + 0.2 * s, n / 2 - 0.3 * s, n * 0.24, 1.7 * s * n0 / 16, col)
    return img


def checkbox_sheet(s, n0=16):
    cells = []
    for checked in (False, True):
        for st in ('normal', 'hover', 'disabled', 'focus'):
            cells.append(checkbox(s, st, checked, n0))
    return sheet(cells)


def scroll_track(s):
    return box(8 * s, 16 * s, s, ['surface.inset'], c=1)


def scroll_thumb(s, state):
    fill = {'normal': 'border.strong', 'hover': '#5c5466', 'pressed': 'accent', 'disabled': 'border.disabled'}[state]
    return box(8 * s, 16 * s, s, [fill], c=1)


def slider_track(s):
    img = box(16 * s, 6 * s, s, ['border.subtle', 'surface.inset'], c=1)
    return img


def slider_knob(s, state):
    w, h = 12 * s, 16 * s
    edge = {'normal': 'border.outer', 'hover': 'border.outer', 'pressed': 'border.outer', 'disabled': 'border.disabled',
            'focus': 'text.primary'}[state]
    fill = {'normal': 'text.secondary', 'hover': 'text.primary', 'pressed': 'accent', 'disabled': 'surface.disabled',
            'focus': 'accent.hover'}[state]
    return box(w, h, s, [edge, fill], c=1)


def progress_track(s):
    return box(16 * s, 12 * s, s, ['border.subtle', 'surface.inset'], c=1)


def progress_frame(s):
    """The frame drawn over the fill: the border only, the middle clear."""
    img = progress_track(s)
    cham_fill(img, s, s, 15 * s, 11 * s, CLEAR, 0)
    return img


def badge(s):
    """White pill (16 high), tinted by image-color."""
    return box(16 * s, 16 * s, s, ['white'], c=3)


def chevron(s, state):
    n = 16 * s
    img = new(n, n)
    col = {'normal': 'text.secondary', 'hover': 'text.primary', 'pressed': 'accent', 'disabled': 'text.disabled',
           'focus': 'accent'}[state]
    glyph_chevron(img, n / 2, n / 2, 4 * s, 1.6 * s, col)
    return img


def empty_glyph(s):
    """A dashed outline box: 'nothing here'. 32 x 32, text.muted."""
    n = 32 * s
    img = new(n, n)
    dash, gap = 4 * s, 3 * s
    for k in range(0, n, dash + gap):
        for i in range(k, min(k + dash, n)):
            for t in range(s):
                for (x, y) in ((i, 2 * s + t), (i, n - 1 - 2 * s - t), (2 * s + t, i), (n - 1 - 2 * s - t, i)):
                    if 2 * s <= x < n - 2 * s and 2 * s <= y < n - 2 * s:
                        img.putpixel((x, y), rgba('text.muted'))
    return img


def pieces(s):
    """name -> image at scale s."""
    p = {}
    p['window'] = window(s, 28)
    p['window_mobile'] = window(s, 36)
    # the side panel mini windows (containers, skills, battle, inventory panel): the engine's 19 px title band
    p['miniwindow'] = window(s, 16)
    p['panel'] = panel(s)
    p['card'] = card(s)
    for k in ('primary', 'secondary', 'danger'):
        p['button_' + k] = sheet([button(s, k, st) for st in STATES5])
    p['icon_button'] = sheet([icon_button(s, st) for st in STATES5])
    p['close'] = sheet([icon_button(s, st, 'close') for st in STATES5])
    p['close_mobile'] = sheet([icon_button(s, st, 'close', 32) for st in STATES5])
    p['tab'] = sheet([tab(s, st) for st in STATES5 + ['checked']])
    p['row'] = sheet([row(s, st) for st in STATES5 + ['selected']])
    p['slot'] = sheet([slot(s, st) for st in STATES5])
    p['slot_rarity'] = slot_rarity(s)
    p['tooltip'] = tooltip(s)
    p['toast'] = sheet([toast(s, k) for k in ('info', 'success', 'warning', 'danger')])
    p['input'] = sheet([input_box(s, st) for st in STATES5])
    p['checkbox'] = checkbox_sheet(s, 16)
    p['checkbox_mobile'] = checkbox_sheet(s, 24)
    p['scroll_track'] = scroll_track(s)
    p['scroll_thumb'] = sheet([scroll_thumb(s, st) for st in ('normal', 'hover', 'pressed', 'disabled')])
    p['slider_track'] = slider_track(s)
    p['slider_knob'] = sheet([slider_knob(s, st) for st in STATES5])
    p['progress_track'] = progress_track(s)
    p['progress_frame'] = progress_frame(s)
    p['badge'] = badge(s)
    p['chevron'] = sheet([chevron(s, st) for st in STATES5])
    p['empty'] = empty_glyph(s)
    return p


def all_images():
    out = {}
    for name, img in pieces(1).items():
        out[name + '.png'] = img
    for name, img in pieces(2).items():
        out['x2/' + name + '.png'] = img
    return out


# ====================================================================== token table for Lua
def lua_tokens():
    L = ['-- Generated by client/tools/gen_ui_kit.py: do not edit (python3 -I client/tools/gen_ui_kit.py).',
         '-- The design system tokens (docs/UI_DESIGN_SYSTEM.md): colours, spacing, component sizes and font roles.',
         '-- Lua code that paints reads ChaosKit.color(\'accent\') instead of a literal hex.',
         'local K = {}', 'K.colors = {']
    for k, v in TOKENS:
        L.append("  ['%s'] = '%s'," % (k, v))
    L.append('}')
    L.append('K.space = { ' + ', '.join('%s = %d' % kv for kv in SPACE) + ' }')
    L.append('K.sizes = {')
    for n, d, m in SIZES:
        L.append('  %s = { %d, %d },' % (n, d, m))
    L.append('}')
    L.append('K.fonts = {')
    for r, f in FONT_ROLES:
        L.append("  %s = '%s'," % (r, f))
    L.append('}')
    L += ['K.images = \'/images/chaos/kit/\'',
          '', '-- the hex of a token ("#rrggbb" or "#rrggbbaa"), or fallback',
          'function K.color(name, fallback)', '  return K.colors[name] or fallback', 'end',
          '', '-- the size of a component, the mobile one when mobile is true',
          'function K.size(name, mobile)', '  local s = K.sizes[name]', '  if not s then return nil end',
          '  return mobile and s[2] or s[1]', 'end',
          '', '-- sandboxed module: the table is set on _G too (modules read rawget(_G, \'ChaosKit\'))',
          'ChaosKit = K', "if rawget(_G, 'ChaosKit') ~= K then _G.ChaosKit = K end", 'return K', '']
    return '\n'.join(L)


# ====================================================================== preview (never committed)
class Font:
    """Reads an .otfont and its sheet; widths found as the engine does (last column with alpha, plus spacing)."""

    def __init__(self, name):
        path = None
        for base, _, files in os.walk(FONTS):
            for f in files:
                if f.endswith('.otfont'):
                    t = open(os.path.join(base, f), encoding='utf-8', errors='ignore').read()
                    if ('name: %s\n' % name) in t:
                        path = os.path.join(base, f)
                        meta = t
        if not path:
            raise SystemExit('font not found: ' + name)
        kv = {}
        for line in meta.splitlines():
            line = line.strip()
            if ':' in line and not line.startswith('//'):
                k, v = line.split(':', 1)
                kv[k.strip()] = v.strip()
        tex = kv['texture']
        tex_path = os.path.join(os.path.dirname(path), tex + ('' if tex.endswith('.png') else '.png'))
        if not os.path.exists(tex_path):
            tex_path = os.path.join(FONTS, tex + ('' if tex.endswith('.png') else '.png'))
        self.tex = Image.open(tex_path).convert('RGBA')
        self.gw, self.gh = (int(x) for x in kv['glyph-size'].split())
        self.height = int(kv.get('height', self.gh))
        self.first = int(kv.get('first-glyph', 32))
        self.yoff = int(kv.get('y-offset', 0))
        sp = kv.get('spacing', '0 0').split()
        self.spx = int(sp[0])
        self.space = int(kv.get('space-width', 4))
        self.cols = self.tex.width // self.gw
        self.widths = {}
        self.cells = {}

    def cell(self, code):
        if code in self.cells:
            return self.cells[code]
        i = code - self.first
        x, y = (i % self.cols) * self.gw, (i // self.cols) * self.gh
        c = self.tex.crop((x, y, x + self.gw, y + self.gh))
        a = c.getchannel('A')
        w = 0
        for xx in range(self.gw - 1, -1, -1):
            if any(a.getpixel((xx, yy)) for yy in range(self.gh)):
                w = xx + 1
                break
        self.cells[code] = (c, w)
        return self.cells[code]

    def measure(self, text):
        w = 0
        for b in text.encode('cp1252'):
            w += (self.space if b == 32 else self.cell(b)[1]) + self.spx
        return w - self.spx if text else 0

    def draw(self, img, x, y, text, col):
        col = rgba(col)
        for b in text.encode('cp1252'):
            if b == 32:
                x += self.space + self.spx
                continue
            c, w = self.cell(b)
            img.alpha_composite(tinted_rgba(c, col), (x, y + self.yoff))
            x += w + self.spx
        return x


_FONTS = {}


def font(role):
    name = dict(FONT_ROLES)[role]
    if name not in _FONTS:
        _FONTS[name] = Font(name)
    return _FONTS[name]


def text(img, x, y, s, role='body', col='text.primary', align='left', w=None, h=None):
    f = font(role)
    tw = f.measure(s)
    if align == 'center' and w is not None:
        x += (w - tw) // 2
    elif align == 'right' and w is not None:
        x += w - tw
    if h is not None:
        y += (h - f.height) // 2
    f.draw(img, x, y, s, col)
    return tw


def nine(piece, w, h, l, t, r, b):
    """The piece stretched to w x h the way the engine draws image-border (edges and centre tiled)."""
    pw, ph = piece.size
    out = new(w, h)

    def part(x0, y0, x1, y1, dx, dy, dw, dh):
        if x1 <= x0 or y1 <= y0 or dw <= 0 or dh <= 0:
            return
        src = piece.crop((x0, y0, x1, y1))
        for yy in range(0, dh, y1 - y0):
            for xx in range(0, dw, x1 - x0):
                tile = src.crop((0, 0, min(x1 - x0, dw - xx), min(y1 - y0, dh - yy)))
                out.paste(tile, (dx + xx, dy + yy))
    cw, ch = w - l - r, h - t - b
    part(0, 0, l, t, 0, 0, l, t)
    part(pw - r, 0, pw, t, w - r, 0, r, t)
    part(0, ph - b, l, ph, 0, h - b, l, b)
    part(pw - r, ph - b, pw, ph, w - r, h - b, r, b)
    part(l, 0, pw - r, t, l, 0, cw, t)
    part(l, ph - b, pw - r, ph, l, h - b, cw, b)
    part(0, t, l, ph - b, 0, t, l, ch)
    part(pw - r, t, pw, ph - b, w - r, t, r, ch)
    part(l, t, pw - r, ph - b, l, t, cw, ch)
    return out


def clip(piece, i, cell_h):
    return piece.crop((0, i * cell_h, piece.width, (i + 1) * cell_h))


def tinted(piece, col):
    return tinted_rgba(piece, rgba(col))


def tinted_rgba(piece, col):
    r, g, b, a = col
    out = piece.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            pr, pg, pb, pa = px[x, y]
            px[x, y] = (pr * r // 255, pg * g // 255, pb * b // 255, pa * a // 255)
    return out


def game_bg(w, h, seed=7):
    """A dark stand-in for the game map: 32 px tiles of moss and stone with a vignette (preview only)."""
    import random
    rnd = random.Random(seed)
    img = Image.new('RGBA', (w, h), (0, 0, 0, 255))
    px = img.load()
    tiles = {}
    for ty in range(0, h, 32):
        for tx in range(0, w, 32):
            base = rnd.choice([(38, 44, 30), (34, 40, 28), (44, 42, 36), (30, 34, 26), (48, 46, 40)])
            tiles[(tx, ty)] = base
    for y in range(h):
        for x in range(w):
            br, bg, bb = tiles[(x // 32 * 32, y // 32 * 32)]
            n = ((x * 73856093) ^ (y * 19349663)) % 13 - 6
            dx, dy = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
            v = max(0.35, 1 - 0.5 * (dx * dx + dy * dy))
            px[x, y] = (int((br + n) * v), int((bg + n) * v), int((bb + n) * v), 255)
    return img


def item_icon(kind, size=32):
    """Simple placeholder item shapes for the mock (preview only, not game art)."""
    img = new(size, size)
    if kind == 'sword':
        stroke(img, (8, 24), (24, 8), 3, '#c8ccd4')
        stroke(img, (6, 20), (12, 26), 2.5, '#8a6a3a')
        stroke(img, (5, 27), (8, 24), 3, '#5a4128')
    elif kind == 'shield':
        poly(img, [(8, 7), (24, 7), (24, 17), (16, 26), (8, 17)], '#5a4a6a')
        poly(img, [(11, 10), (21, 10), (21, 16), (16, 22), (11, 16)], '#8a7aa0')
    elif kind == 'potion':
        poly(img, [(14, 6), (18, 6), (18, 11), (23, 17), (21, 26), (11, 26), (9, 17), (14, 11)], '#3b2730')
        poly(img, [(11, 17), (21, 17), (20, 24), (12, 24)], '#c0302a')
    elif kind == 'ring':
        for a in range(0, 360, 12):
            import math
            x = 16 + 7 * math.cos(math.radians(a))
            y = 17 + 7 * math.sin(math.radians(a))
            stroke(img, (x, y), (16 + 7 * math.cos(math.radians(a + 12)), 17 + 7 * math.sin(math.radians(a + 12))), 2.5, '#d8b04a')
        poly(img, [(14, 7), (18, 7), (19, 10), (13, 10)], '#7fd3f0')
    elif kind == 'helm':
        poly(img, [(9, 24), (9, 14), (12, 9), (20, 9), (23, 14), (23, 24), (19, 24), (19, 17), (13, 17), (13, 24)], '#7a7f8a')
    elif kind == 'gem':
        poly(img, [(16, 7), (24, 14), (16, 25), (8, 14)], '#a35cf0')
        poly(img, [(16, 7), (20, 14), (16, 25), (12, 14)], '#c895ff')
    elif kind == 'boots':
        poly(img, [(10, 8), (16, 8), (16, 20), (24, 22), (24, 26), (10, 26)], '#6a4a30')
    elif kind == 'gold':
        for cx, cy in ((12, 20), (19, 21), (16, 15)):
            poly(img, [(cx - 5, cy), (cx, cy - 3), (cx + 5, cy), (cx, cy + 3)], '#e3c04f')
    return img


def draw_states_sheet(path):
    P1, P2 = pieces(1), pieces(2)
    W, H = 1280, 1180
    img = game_bg(W, H, 3)
    # a plain surface behind the grid so the states read
    img.alpha_composite(nine(P1['window'], W - 32, H - 32, 3, 31, 3, 3), (16, 16))
    text(img, 30, 22, 'UI kit: every component, every state (1x; right column 2x)', 'title', 'text.primary')
    y = 64
    x0 = 40

    def label(x, yy, s):
        text(img, x, yy, s, 'caption', 'text.muted')

    names = ['normal', 'hover', 'pressed', 'disabled', 'focus']
    # buttons
    words = {'primary': 'Equipar', 'secondary': 'Ordenar', 'danger': 'Descartar'}
    tcol = {'primary': 'text.onAccent', 'secondary': 'text.primary', 'danger': 'text.primary'}
    for k in ('primary', 'secondary', 'danger'):
        label(x0, y + 6, 'button ' + k)
        for i, st in enumerate(names):
            x = x0 + 150 + i * 110
            b = nine(clip(P1['button_' + k], i, 24), 96, 24, 4, 4, 4, 4)
            img.alpha_composite(b, (x, y))
            col = 'text.disabled' if st == 'disabled' else tcol[k]
            text(img, x, y, words[k], 'label', col, 'center', 96, 24)
            if k == 'primary':
                label(x, y - 14, st)
        b2 = nine(clip(P2['button_' + k], 0, 48), 192, 48, 8, 8, 8, 8)
        img.alpha_composite(b2, (x0 + 720, y - 6))
        y += 40
    # icon + close
    label(x0, y + 6, 'icon button / close')
    for i, st in enumerate(names):
        x = x0 + 150 + i * 110
        img.alpha_composite(clip(P1['icon_button'], i, 24), (x, y))
        img.alpha_composite(clip(P1['chevron'], i, 16), (x + 4, y + 4))
        img.alpha_composite(clip(P1['close'], i, 24), (x + 40, y))
    img.alpha_composite(clip(P2['close'], 1, 48), (x0 + 720, y - 6))
    y += 44
    # tabs
    label(x0, y + 8, 'tab (last: checked)')
    for i, st in enumerate(names + ['checked']):
        x = x0 + 150 + i * 92
        t = nine(clip(P1['tab'], i, 28), 84, 28, 4, 4, 4, 4)
        img.alpha_composite(t, (x, y))
        col = {'checked': 'text.primary', 'hover': 'text.primary', 'disabled': 'text.disabled'}.get(st, 'text.secondary')
        text(img, x, y - 1, 'Mochila', 'body', col, 'center', 84, 28)
    y += 44
    # rows
    label(x0, y + 6, 'list row (last: selected)')
    for i, st in enumerate(names + ['selected']):
        x = x0 + 150 + i * 92
        r = nine(clip(P1['row'], i, 24), 84, 24, 3, 2, 2, 2)
        img.alpha_composite(nine(P1['panel'], 84, 24, 2, 2, 2, 2), (x, y))
        img.alpha_composite(r, (x, y))
        text(img, x + 8, y, 'Poção', 'body', 'text.disabled' if st == 'disabled' else 'text.primary', h=24)
    y += 40
    # slots
    label(x0, y + 12, 'slot + rarity rim')
    kinds = ['sword', 'shield', 'potion', 'ring', 'helm']
    rar = ['rarity.common', 'rarity.magic', 'rarity.rare', 'rarity.legendary', 'rarity.unique']
    for i, st in enumerate(names):
        x = x0 + 150 + i * 60
        img.alpha_composite(clip(P1['slot'], i, 36), (x, y))
        img.alpha_composite(item_icon(kinds[i]), (x + 2, y + 2))
        img.alpha_composite(tinted(P1['slot_rarity'], rar[i]), (x, y))
    for i, rr in enumerate(['rarity.uncommon', 'rarity.divine', 'rarity.set']):
        x = x0 + 470 + i * 44
        img.alpha_composite(clip(P1['slot'], 0, 36), (x, y))
        img.alpha_composite(item_icon('gem'), (x + 2, y + 2))
        img.alpha_composite(tinted(P1['slot_rarity'], rr), (x, y))
    img.alpha_composite(clip(P2['slot'], 4, 72), (x0 + 720, y - 18))
    img.alpha_composite(tinted(P2['slot_rarity'], 'rarity.legendary'), (x0 + 800, y - 18))
    y += 60
    # inputs
    label(x0, y + 6, 'input')
    for i, st in enumerate(names):
        x = x0 + 150 + i * 110
        img.alpha_composite(nine(clip(P1['input'], i, 24), 100, 24, 4, 4, 4, 4), (x, y))
        tc = {'disabled': 'text.disabled', 'normal': 'text.muted'}.get(st, 'text.primary')
        text(img, x + 6, y, 'Buscar...' if st == 'normal' else 'Espada', 'body', tc, h=24)
    y += 40
    # checkboxes
    label(x0, y + 2, 'checkbox (off / on)')
    for i, st in enumerate(['normal', 'hover', 'disabled', 'focus']):
        x = x0 + 150 + i * 110
        img.alpha_composite(clip(P1['checkbox'], i, 16), (x, y))
        img.alpha_composite(clip(P1['checkbox'], 4 + i, 16), (x + 24, y))
        label(x + 46, y + 2, st)
    img.alpha_composite(clip(P1['checkbox_mobile'], 4, 24), (x0 + 600, y - 4))
    img.alpha_composite(clip(P2['checkbox'], 4, 32), (x0 + 720, y - 8))
    y += 40
    # slider + scroll + progress
    label(x0, y + 4, 'slider')
    for i, st in enumerate(names):
        x = x0 + 150 + i * 110
        img.alpha_composite(nine(P1['slider_track'], 96, 6, 2, 2, 2, 2), (x, y + 5))
        img.alpha_composite(clip(P1['slider_knob'], i, 16), (x + 20 + i * 12, y))
    y += 36
    label(x0, y + 20, 'scroll bar')
    for i, st in enumerate(['normal', 'hover', 'pressed', 'disabled']):
        x = x0 + 150 + i * 60
        img.alpha_composite(nine(P1['scroll_track'], 8, 64, 2, 2, 2, 2), (x, y))
        img.alpha_composite(nine(clip(P1['scroll_thumb'], i, 16), 8, 24, 3, 3, 3, 3), (x, y + 8 + i * 6))
    x = x0 + 420
    label(x, y - 2, 'progress')
    for i, (c, pc) in enumerate((('bar.health', 0.72), ('bar.mana', 0.4), ('bar.xp', 0.9), ('accent', 0.55))):
        yy = y + 12 + i * 16
        img.alpha_composite(nine(P1['progress_track'], 200, 12, 2, 2, 2, 2), (x, yy))
        fill = Image.new('RGBA', (int(198 * pc), 10), rgba(c))
        img.alpha_composite(fill, (x + 1, yy + 1))
        img.alpha_composite(nine(P1['progress_frame'], 200, 12, 2, 2, 2, 2), (x, yy))
    y += 84
    # badges, tooltip, toasts, empty state
    label(x0, y + 2, 'badge')
    for i, (c, n, tc) in enumerate((('accent', '3', 'text.onAccent'), ('danger', '12', 'text.primary'),
                                    ('success', 'Novo', 'text.onAccent'), ('info', '99+', 'text.onAccent'))):
        x = x0 + 150 + i * 70
        bw = max(16, font('count').measure(n) + 10)
        img.alpha_composite(tinted(nine(P1['badge'], bw, 16, 6, 6, 6, 6), c), (x, y))
        text(img, x, y, n, 'count', tc, 'center', bw, 16)
    y += 36
    label(x0, y + 4, 'tooltip')
    tt = nine(P1['tooltip'], 220, 78, 4, 4, 4, 4)
    img.alpha_composite(tt, (x0 + 150, y))
    text(img, x0 + 160, y + 6, 'Lâmina do Crepúsculo', 'body', 'rarity.legendary')
    text(img, x0 + 160, y + 24, 'Espada de uma mão  ·  Nível 120', 'caption', 'text.secondary')
    text(img, x0 + 160, y + 40, '+42 de ataque', 'body', 'text.primary')
    text(img, x0 + 160, y + 56, '+8% de dano de fogo', 'body', 'info')
    label(x0 + 400, y + 4, 'toast')
    for i, (k, msg) in enumerate((('info', 'Grupo criado'), ('success', 'Missão concluída'),
                                  ('warning', 'Mochila quase cheia'), ('danger', 'Você morreu'))):
        tt = nine(clip(P1['toast'], i, 24), 200, 32, 6, 4, 4, 4)
        img.alpha_composite(tt, (x0 + 460 + (i % 2) * 210, y + (i // 2) * 40))
        text(img, x0 + 472 + (i % 2) * 210, y + (i // 2) * 40, msg, 'body', 'text.primary', h=32)
    y += 96
    label(x0, y + 4, 'empty state')
    img.alpha_composite(nine(P1['panel'], 260, 110, 2, 2, 2, 2), (x0 + 150, y))
    img.alpha_composite(P1['empty'], (x0 + 150 + 114, y + 12))
    text(img, x0 + 150, y + 50, 'Nada aqui ainda', 'body', 'text.secondary', 'center', 260)
    text(img, x0 + 150, y + 68, 'Itens que você pegar aparecem aqui.', 'caption', 'text.muted', 'center', 260)
    # confirm dialog
    dx, dy = x0 + 460, y - 10
    dlg = nine(P1['window'], 320, 150, 3, 31, 3, 3)
    img.alpha_composite(dlg, (dx, dy))
    text(img, dx + 12, dy + 2, 'Descartar item?', 'title', 'text.primary', h=30)
    img.alpha_composite(clip(P1['close'], 0, 24), (dx + 320 - 6 - 24, dy + 4))
    text(img, dx + 12, dy + 43, 'A Lâmina do Crepúsculo some para sempre.', 'body', 'text.secondary')
    text(img, dx + 12, dy + 61, 'Isso não pode ser desfeito.', 'body', 'text.secondary')
    bx = dx + 320 - 12 - 96
    img.alpha_composite(nine(clip(P1['button_danger'], 0, 24), 96, 24, 4, 4, 4, 4), (bx, dy + 150 - 12 - 24))
    text(img, bx, dy + 150 - 36, 'Descartar', 'label', 'text.primary', 'center', 96, 24)
    img.alpha_composite(nine(clip(P1['button_secondary'], 4, 24), 96, 24, 4, 4, 4, 4), (bx - 104, dy + 150 - 36))
    text(img, bx - 104, dy + 150 - 36, 'Cancelar', 'label', 'text.primary', 'center', 96, 24)
    y += 130
    # type scale
    label(x0, y + 4, 'type scale')
    xx = x0 + 150
    for role, sample in (('display', 'Inventário'), ('title', 'Inventário'), ('body', 'Capacidade 412 / 800'),
                         ('body', 'Equipar'), ('caption', 'Clique para usar'), ('count', '99+')):
        text(img, xx, y, sample, role, 'text.primary')
        label(xx, y + 26, role)
        xx += font(role).measure(sample) + 36
    y += 50
    # swatches
    label(x0, y + 4, 'colour tokens')
    sx, sy = x0 + 150, y
    for i, (k, v) in enumerate(TOKENS):
        cx = sx + (i % 7) * 150
        cy = sy + (i // 7) * 30
        sw = Image.new('RGBA', (16, 16), rgba(v))
        img.alpha_composite(box(18, 18, 1, ['border.strong'], c=0), (cx - 1, cy - 1))
        img.alpha_composite(sw, (cx, cy))
        text(img, cx + 20, cy, k, 'caption', 'text.secondary')
        text(img, cx + 20, cy + 12, v, 'caption', 'text.muted')
    img.convert('RGB').save(path)


def mock_inventory(W, H, mobile, path):
    """The inventory window built from kit pieces only, over a stand-in game map."""
    P = pieces(1)
    img = game_bg(W, H, 11)
    sz = {n: (m if mobile else d) for n, d, m in SIZES}
    bar = sz['titleBar']
    top = 2 + bar + 1
    pad = 12
    gap = 8
    slot = sz['slot']
    cols, rows_ = 6, 5
    eq_w = 3 * slot + 2 * 4
    grid_w = cols * slot + (cols - 1) * 4 + 8 + 4 + sz['scrollbar']
    ww = pad * 2 + eq_w + 16 + grid_w
    ww = ((ww + 39) // 40) * 40   # the 40 px window grid
    btn = sz['button']
    tabh = sz['tab']
    grid_h = rows_ * slot + (rows_ - 1) * 4 + 8
    wh = top + pad + tabh + gap + grid_h + gap + 18 + sz['progress'] + gap + btn + pad
    wh = ((wh + 7) // 8) * 8   # heights fit the content on the 8 px grid
    if mobile:
        wx = (W - ww) // 2
        wy = (H - wh) // 2
    else:
        # desktop: windows open in the column right of centre, top aligned under the HUD
        wx, wy = W // 2 + 40, 80
    img.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, 0)))
    winp = P['window_mobile'] if mobile else P['window']
    img.alpha_composite(nine(winp, ww, wh, 3, top, 3, 3), (wx, wy))
    text(img, wx + pad, wy + 2, 'Inventário', 'display' if mobile else 'title', 'text.primary', h=bar)
    cz = 32 if mobile else 24
    cl = clip(P['close_mobile'] if mobile else P['close'], 0, cz)
    img.alpha_composite(cl, (wx + ww - 4 - cz, wy + 2 + (bar - cz) // 2))
    cx, cy = wx + pad, wy + top + pad
    # tabs
    tabs = [('Equipamento', 'checked'), ('Mochila', 'normal'), ('Depósito', 'normal')]
    tx = cx
    for label_, st in tabs:
        tw = font('body').measure(label_) + 24 + (22 if label_ == 'Mochila' else 0)
        i = (STATES5 + ['checked']).index(st)
        img.alpha_composite(nine(clip(P['tab'], i, 28), tw, tabh, 4, 4, 4, 4), (tx, cy))
        if label_ != 'Mochila':
            text(img, tx, cy - 1, label_, 'body', 'text.primary' if st == 'checked' else 'text.secondary', 'center', tw, tabh)
        else:
            bw = 16
            bx = tx + tw - 12 - bw
            by = cy + (tabh - sz['badge']) // 2 - 1
            img.alpha_composite(tinted(nine(P['badge'], bw, sz['badge'], 6, 6, 6, 6), 'accent'), (bx, by))
            text(img, bx, by, '3', 'count', 'text.onAccent', 'center', bw, sz['badge'])
            text(img, tx + 12, cy - 1, label_, 'body', 'text.secondary', h=tabh)
            tx += tw
            continue
        tx += tw
    hline(img, tx, wx + ww - pad, cy + tabh - 1, 'border.subtle')
    cy += tabh + gap
    # equipment paper doll
    eq = [(1, 0, 'helm', 'rarity.rare'), (0, 1, 'sword', 'rarity.legendary'), (1, 1, None, None),
          (2, 1, 'shield', 'rarity.magic'), (0, 2, 'ring', 'rarity.unique'), (1, 2, 'boots', 'rarity.common'),
          (2, 2, None, None), (1, 3, None, None), (0, 0, None, None), (2, 0, 'potion', 'rarity.common')]
    for gx, gy, k, r in eq:
        x, y = cx + gx * (slot + 4), cy + 4 + gy * (slot + 4)
        img.alpha_composite(nine(clip(P['slot'], 0, 36), slot, slot, 3, 3, 3, 3), (x, y))
        if k:
            img.alpha_composite(item_icon(k), (x + (slot - 32) // 2, y + (slot - 32) // 2))
            img.alpha_composite(tinted(nine(P['slot_rarity'], slot, slot, 6, 6, 6, 6), r), (x, y))
    sy = cy + 4 + 4 * (slot + 4) + 4
    text(img, cx, sy, 'Ataque 184', 'body', 'text.secondary')
    text(img, cx, sy + 16, 'Defesa 96', 'body', 'text.secondary')
    # backpack grid in a panel with a scroll bar
    gx0 = cx + eq_w + 16
    pw = grid_w
    img.alpha_composite(nine(P['panel'], pw, grid_h, 2, 2, 2, 2), (gx0, cy))
    kinds = ['potion', 'potion', 'gem', 'gold', 'ring', 'sword', 'helm', None, 'boots', 'gem', 'shield', None,
             'gold', None, 'potion', None, None, 'gem', None, None, None, None, None, None, None, None, None, None, None, None]
    rr = {'gem': 'rarity.rare', 'ring': 'rarity.magic', 'sword': 'rarity.unique', 'helm': 'rarity.set',
          'shield': 'rarity.uncommon', 'boots': 'rarity.common'}
    for i in range(cols * rows_):
        x = gx0 + 4 + (i % cols) * (slot + 4)
        y = cy + 4 + (i // cols) * (slot + 4)
        st = 1 if i == 5 else (4 if i == 9 else 0)
        img.alpha_composite(nine(clip(P['slot'], st, 36), slot, slot, 3, 3, 3, 3), (x, y))
        k = kinds[i]
        if k:
            img.alpha_composite(item_icon(k), (x + (slot - 32) // 2, y + (slot - 32) // 2))
            if k in rr:
                img.alpha_composite(tinted(nine(P['slot_rarity'], slot, slot, 6, 6, 6, 6), rr[k]), (x, y))
            if k in ('potion', 'gold'):
                n = '25' if k == 'potion' else '100'
                tw = font('count').measure(n)
                text(img, x + slot - 3 - tw, y + slot - 14, n, 'count', 'text.primary')
    sbx = gx0 + pw - 4 - sz['scrollbar']
    img.alpha_composite(nine(P['scroll_track'], sz['scrollbar'], grid_h - 8, 2, 2, 2, 2), (sbx, cy + 4))
    img.alpha_composite(nine(clip(P['scroll_thumb'], 0, 16), sz['scrollbar'], (grid_h - 8) // 2, 3, 3, 3, 3), (sbx, cy + 4))
    cy += grid_h + gap
    # capacity
    text(img, cx, cy, 'Capacidade', 'body', 'text.secondary')
    cap = '412 / 800'
    text(img, cx, cy, cap, 'body', 'text.primary', 'right', ww - 2 * pad)
    cy += 18
    pw2 = ww - 2 * pad
    img.alpha_composite(nine(P['progress_track'], pw2, sz['progress'], 2, 2, 2, 2), (cx, cy))
    img.alpha_composite(Image.new('RGBA', (int((pw2 - 2) * 0.515), sz['progress'] - 2), rgba('accent')), (cx + 1, cy + 1))
    img.alpha_composite(nine(P['progress_frame'], pw2, sz['progress'], 2, 2, 2, 2), (cx, cy))
    cy += sz['progress'] + gap
    # buttons: secondary left, primary right
    bwid = 96 if not mobile else 120
    img.alpha_composite(nine(clip(P['button_secondary'], 0, 24), bwid, btn, 4, 4, 4, 4), (cx, cy))
    text(img, cx, cy, 'Ordenar', 'labelMobile' if mobile else 'label', 'text.primary', 'center', bwid, btn)
    px_ = wx + ww - pad - bwid
    img.alpha_composite(nine(clip(P['button_primary'], 0, 24), bwid, btn, 4, 4, 4, 4), (px_, cy))
    text(img, px_, cy, 'Equipar', 'labelMobile' if mobile else 'label', 'text.onAccent', 'center', bwid, btn)
    text(img, cx + bwid + 12, cy, 'Ouro 12.480', 'body', 'warning', h=btn)
    # tooltip beside the hovered slot (index 5: the sword)
    hx = gx0 + 4 + 5 * (slot + 4) + slot + 6
    hy = wy + top + pad + tabh + gap + 4
    if hx + 230 > W:
        hx = gx0 + 4 + 5 * (slot + 4) - 236
    img.alpha_composite(nine(P['tooltip'], 230, 80, 4, 4, 4, 4), (hx, hy))
    text(img, hx + 10, hy + 6, 'Lâmina do Crepúsculo', 'body', 'rarity.unique')
    text(img, hx + 10, hy + 24, 'Espada de uma mão  ·  Nível 120', 'caption', 'text.secondary')
    text(img, hx + 10, hy + 40, '+42 de ataque', 'body', 'text.primary')
    text(img, hx + 10, hy + 56, 'Clique direito: equipar', 'caption', 'text.muted')
    # a toast at the top centre
    tw = 260
    tx = (W - tw) // 2
    img.alpha_composite(nine(clip(P['toast'], 1, 24), tw, 32, 6, 4, 4, 4), (tx, 12))
    text(img, tx + 14, 12, 'Item recolhido: Poção de vida', 'body', 'text.primary', h=32)
    label_ = '%dx%d  %s' % (W, H, 'mobile ($mobile sizes)' if mobile else 'desktop')
    text(img, 8, H - 18, label_, 'caption', 'text.muted')
    img.convert('RGB').save(path)


# ====================================================================== main
def main(argv):
    imgs = all_images()
    lua = lua_tokens()
    if '--check' in argv:
        bad = []
        for name, img in sorted(imgs.items()):
            p = os.path.join(OUT, name)
            if not os.path.exists(p):
                bad.append('missing ' + name)
                continue
            have = Image.open(p).convert('RGBA')
            if have.size != img.size or have.tobytes() != img.tobytes():
                bad.append('stale ' + name)
        known = set(imgs)
        for base, _, files in os.walk(OUT):
            for f in files:
                rel = os.path.relpath(os.path.join(base, f), OUT).replace(os.sep, '/')
                if rel not in known:
                    bad.append('not drawn by the generator: ' + rel)
        if not os.path.exists(LUA_OUT) or open(LUA_OUT, encoding='utf-8').read() != lua:
            bad.append('stale kit_tokens.lua')
        for b in bad:
            print('gen_ui_kit --check:', b)
        if bad:
            return 1
        print('gen_ui_kit --check: %d images and kit_tokens.lua up to date' % len(imgs))
        return 0
    for name, img in sorted(imgs.items()):
        p = os.path.join(OUT, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        img.save(p, optimize=True)
    with open(LUA_OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(lua)
    print('gen_ui_kit: wrote %d images to %s and %s' % (len(imgs), OUT, LUA_OUT))
    if '--preview' in argv:
        d = argv[argv.index('--preview') + 1]
        os.makedirs(d, exist_ok=True)
        draw_states_sheet(os.path.join(d, 'kit_states.png'))
        mock_inventory(1280, 720, False, os.path.join(d, 'mock_1280x720.png'))
        mock_inventory(960, 540, True, os.path.join(d, 'mock_960x540.png'))
        print('gen_ui_kit: previews in', d)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
