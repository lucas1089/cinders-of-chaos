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
    """Every piece the generator owns: the default set (kit/, kit/x2/) and each identity variant (kit/variants/NAME/)."""
    out = {}
    with variant('plain'):
        for name, img in pieces(1).items():
            out[name + '.png'] = img
        for name, img in pieces(2).items():
            out['x2/' + name + '.png'] = img
    for v in VARIANT_NAMES:
        if v == 'plain':
            continue
        for name, img in variant_pieces(v, 1).items():
            out['variants/%s/%s.png' % (v, name)] = img
        for name, img in variant_pieces(v, 2).items():
            out['variants/%s/x2/%s.png' % (v, name)] = img
    return out


# ====================================================================== identity variants
# Three looks with an identity of their own, drawn by the same code (docs/UI_DESIGN_SYSTEM.md "Identity variants").
# A variant keeps every token role, every piece name, size, sheet layout and image-border of the default set, so a
# window built on ChaosKit follows when the pieces and the token values are swapped. It adds a quiet texture to the
# window surfaces (under 6 L* of the token, test held), a dressed title band, frame rings, ornament pieces for the
# corners of windows and cards, and a divider with a centre ornament. Ornament lives on edges and headers only.
# 'plain' is the default and stays the live set until the owner picks one (DEFAULT_VARIANT).
VARIANT_NAMES = ['plain', 'forge', 'reliquary', 'obsidian']
DEFAULT_VARIANT = 'plain'
VARIANT_TITLES = {'plain': 'Plano', 'forge': 'Forja de Brasas', 'reliquary': 'Relicário', 'obsidian': 'Obsidiana do Caos'}

# token values a variant changes (every other token keeps the default value); the doc table holds them
VARIANT_TOKENS = {
    'forge': [
        ('surface.base', '#161310'), ('surface.title', '#1e1915'), ('surface.inset', '#0c0a08'),
        ('surface.raised', '#26201b'), ('surface.raisedHover', '#302821'), ('surface.raisedPressed', '#191512'),
        ('surface.selected', '#33200f'), ('surface.tooltip', '#110e0c'), ('surface.disabled', '#1a1714'),
        ('border.outer', '#050403'), ('border.subtle', '#2f2821'), ('border.strong', '#4d4237'),
        ('border.disabled', '#26211c'), ('highlight', '#3a3129'),
        ('text.primary', '#f0e4d0'), ('text.secondary', '#b5a68e'), ('text.muted', '#938470'),
        ('text.disabled', '#5e5348'), ('text.onAccent', '#1e1006'),
        ('accent', '#ec8233'), ('accent.hover', '#fa9d50'), ('accent.pressed', '#c86b25'), ('accent.edge', '#7c3a0f'),
    ],
    'reliquary': [
        ('surface.base', '#141418'), ('surface.title', '#1b1b21'), ('surface.inset', '#0b0b0e'),
        ('surface.raised', '#22222a'), ('surface.raisedHover', '#2c2c35'), ('surface.raisedPressed', '#17171c'),
        ('surface.selected', '#2a2416'), ('surface.tooltip', '#0f0f13'), ('surface.disabled', '#18181c'),
        ('border.outer', '#040405'), ('border.subtle', '#2a2a31'), ('border.strong', '#5a4a2c'),
        ('border.disabled', '#232329'), ('highlight', '#2f2f38'),
        ('text.primary', '#efe3c8'), ('text.secondary', '#b4a98f'), ('text.muted', '#918774'),
        ('text.disabled', '#5a564c'), ('text.onAccent', '#1a1206'),
        ('accent', '#dca844'), ('accent.hover', '#ecc062'), ('accent.pressed', '#b08530'), ('accent.edge', '#6c4e16'),
    ],
    'obsidian': [
        ('surface.base', '#120f17'), ('surface.title', '#18141e'), ('surface.inset', '#09080c'),
        ('surface.raised', '#201b28'), ('surface.raisedHover', '#2a2333'), ('surface.raisedPressed', '#16121b'),
        ('surface.selected', '#2c1712'), ('surface.tooltip', '#0e0c12'), ('surface.disabled', '#17141c'),
        ('border.outer', '#040306'), ('border.subtle', '#28222f'), ('border.strong', '#433955'),
        ('border.disabled', '#221d29'), ('highlight', '#2e2739'),
        ('text.primary', '#ece4dc'), ('text.secondary', '#ada2a0'), ('text.muted', '#8c8288'),
        ('text.disabled', '#585058'), ('text.onAccent', '#1e0e06'),
        ('accent', '#f07a34'), ('accent.hover', '#ff9752'), ('accent.pressed', '#cc6627'), ('accent.edge', '#7a2c0c'),
    ],
}

# shades inside the pieces (derived in the generator, never in a style); the default set's derived hexes are mapped too
VARIANT_SHADES = {
    'forge': {
        'k': '#060504', 'iron_dk': '#241d17', 'iron': '#463b31', 'iron_lt': '#6a5948', 'iron_hi': '#9a836b',
        'rivet': '#cdb491', 'ember_dk': '#5c230a', 'ember': '#c2561a', 'ember_hi': '#f48a38', 'molten': '#ffc072',
        '#57505f': '#62564a', '#5c5466': '#685b4d', '#08070a': '#070605', '#fbbf80': '#ffc68a', '#3a3442': '#3e352c',
        '#bb4836': '#bc4a32', '#cc5444': '#cc5640',
    },
    'reliquary': {
        'k': '#050506', 'stone_dk': '#0e0e12', 'stone_lt': '#26262e', 'gold_dk': '#5e4920', 'gold': '#a48338',
        'gold_lt': '#d4b25c', 'gold_hi': '#f2db96', 'parch': '#e9d7aa',
        '#57505f': '#7a6334', '#5c5466': '#7a6334', '#08070a': '#07070a', '#fbbf80': '#f6d98e', '#3a3442': '#34343e',
        '#bb4836': '#bb4836', '#cc5444': '#cc5444',
    },
    'obsidian': {
        'k': '#040306', 'obs_dk': '#0a080e', 'obs': '#1c1724', 'obs_lt': '#2e2639', 'sheen': '#3c3150',
        'violet_dk': '#3b2569', 'violet': '#7c52d6', 'violet_hi': '#b994ff', 'lava_dk': '#4c170a', 'lava': '#c2461a',
        'lava_hi': '#ff8c3c',
        '#57505f': '#5a4c70', '#5c5466': '#5f5076', '#08070a': '#060509', '#fbbf80': '#ffbe86', '#3a3442': '#352c44',
        '#bb4836': '#bb4836', '#cc5444': '#cc5444',
    },
}
# texture of the window surfaces: kind and amplitude in 8-bit levels (gen_ui_kit_test.py holds the L* bound)
VARIANT_TEXTURE = {'forge': ('hammered', 5), 'reliquary': ('stone', 5), 'obsidian': ('glass', 4)}
# ornament pieces a variant adds, with their image size at 1x (cells stacked top to bottom: TL, TR, BL, BR)
ORNAMENTS = [
    ('surface_grain', 64, 64, 1),         # the window body's texture, laid over the body (image-repeated)
    ('ornament_band', 42, 6, 1),          # the title band's foot (rivets, filigree, lava), tiled across at bar - 3
    ('ornament_corner', 24, 24, 4),       # window corners laid over the frame (the title moves VARIANT_TITLE_SHIFT)
    ('ornament_edge_h', 32, 6, 1),        # frame strip along the top and bottom edge between the corners (tiles)
    ('ornament_edge_v', 6, 32, 1),        # frame strip along the left and right edge (tiles)
    ('ornament_card', 10, 10, 4),         # corners of cards, tooltips and toasts
    ('divider', 16, 5, 1),                # a section divider: tiles across (image-border-left / right 0)
    ('divider_ornament', 24, 9, 1),       # the centre mark laid over a divider
]
VARIANT_TITLE_SHIFT = (16, 2)   # a variant window draws its title at 12 + 16, 5 + 2: clear of the corner and the strip
GLYPH_PIECES = ('close', 'close_mobile', 'checkbox', 'checkbox_mobile', 'chevron')


class variant:
    """with variant(name): the token table T (and the derived shades) of that variant while drawing."""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        global T, CUR
        self.saved = (T, CUR)
        T = variant_table(self.name)
        CUR = self.name
        return T

    def __exit__(self, *a):
        global T, CUR
        T, CUR = self.saved


CUR = 'plain'


def variant_table(name):
    t = dict(TOKENS)
    if name != 'plain':
        t.update(dict(VARIANT_TOKENS[name]))
        t.update(VARIANT_SHADES[name])
    return t


def variant_token_list(name):
    over = dict(VARIANT_TOKENS.get(name, []))
    return [(k, over.get(k, v)) for k, v in TOKENS]


# ---------------------------------------------------------------------- raster helpers of the variants (1x grid)
def _hash(i, j, seed):
    h = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffff) / 65535.0


def pnoise(x, y, px, py, cx, cy, seed):
    """Value noise in [0, 1], periodic with period px x py, lattice cells about cx x cy: a tiled region stays seamless."""
    gx = max(1, int(round(px / float(cx))))
    gy = max(1, int(round(py / float(cy))))
    u = (x % px) / float(px) * gx
    v = (y % py) / float(py) * gy
    i0, j0 = int(u), int(v)
    fu, fv = u - i0, v - j0
    fu = fu * fu * (3 - 2 * fu)
    fv = fv * fv * (3 - 2 * fv)
    a = _hash(i0 % gx, j0 % gy, seed)
    b = _hash((i0 + 1) % gx, j0 % gy, seed)
    c = _hash(i0 % gx, (j0 + 1) % gy, seed)
    d = _hash((i0 + 1) % gx, (j0 + 1) % gy, seed)
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def texture_value(kind, x, y, px, py):
    """-1..1 at x, y of a tile of px x py."""
    if kind == 'hammered':
        n = 0.55 * pnoise(x, y, px, py, 7, 5, 11) + 0.30 * pnoise(x, y, px, py, 3, 3, 12) + 0.15 * pnoise(x, y, px, py, 1, 1, 13)
    elif kind == 'stone':
        n = 0.45 * pnoise(x, y, px, py, 10, 4, 21) + 0.30 * pnoise(x, y, px, py, 4, 2, 22) + 0.25 * pnoise(x, y, px, py, 1, 1, 23)
    else:   # glass: long smooth swells and a fine glint
        n = 0.75 * pnoise(x, y, px, py, 14, 7, 31) + 0.25 * pnoise(x, y, px, py, 3, 2, 32)
    return max(-1.0, min(1.0, (n - 0.5) * 2.6))


def shade(col, d):
    r, g, b, a = rgba(col) if isinstance(col, str) else col
    return (max(0, min(255, r + d)), max(0, min(255, g + d)), max(0, min(255, b + d)), a)


def mix(c1, c2, t):
    a = rgba(c1) if isinstance(c1, str) else c1
    b = rgba(c2) if isinstance(c2, str) else c2
    return tuple(int(round(a[i] * (1 - t) + b[i] * t)) for i in range(3)) + (255,)


def put(img, x, y, col):
    if 0 <= x < img.width and 0 <= y < img.height:
        img.putpixel((x, y), rgba(col) if isinstance(col, str) else col)


def tint_px(img, x, y, col, t):
    """Blend col over an opaque pixel by t (keeps the alpha hard)."""
    if 0 <= x < img.width and 0 <= y < img.height:
        p = img.getpixel((x, y))
        if p[3]:
            img.putpixel((x, y), mix(p, col, t)[:3] + (p[3],))


def same(p, name):
    return p[3] and p[:3] == rgba(name)[:3]


def mirror(cell, fx, fy):
    out = cell
    if fx:
        out = out.transpose(Image.FLIP_LEFT_RIGHT)
    if fy:
        out = out.transpose(Image.FLIP_TOP_BOTTOM)
    return out


def corner_sheet(tl):
    return sheet([tl, mirror(tl, True, False), mirror(tl, False, True), mirror(tl, True, True)])


def up2(img):
    return img.resize((img.width * 2, img.height * 2), Image.NEAREST)


# ---------------------------------------------------------------------- frames
def uniform_ring(img, name):
    """Ring 1 of a frame in the variant's frame colour (one colour along each side: the engine stretches edges)."""
    sh = VARIANT_SHADES[name]
    col = sh[{'forge': 'iron_lt', 'reliquary': 'gold', 'obsidian': 'obs_lt'}[name]]
    w, h = img.size
    for y in range(h):
        for x in range(w):
            if min(x, y, w - 1 - x, h - 1 - y) == 1 and img.getpixel((x, y))[3]:
                put(img, x, y, col)


def window_variant(name, bar):
    """The window piece of a variant at 1x. The engine stretches the edges and the centre of a 9-slice, so every
    row of the title band is one colour along x, every ring one colour along its side, and the body flat: all detail
    that repeats (rivets, filigree, lava, grain) is in the tiled ornament pieces laid over it (image-repeated)."""
    sh = VARIANT_SHADES[name]
    img = window(1, bar)
    W, top = 48, 2 + bar + 1
    H = top + 24
    ring = sh[{'forge': 'iron_lt', 'reliquary': 'gold', 'obsidian': 'obs_lt'}[name]]
    inner = sh[{'forge': 'iron_dk', 'reliquary': 'stone_dk', 'obsidian': 'obs_dk'}[name]]
    for y in range(H):
        for x in range(W):
            d = min(x, y, W - 1 - x, H - 1 - y)
            p = img.getpixel((x, y))
            if d == 1 and p[3]:
                put(img, x, y, ring)
    for y in range(top, H - 2):
        put(img, 2, y, inner)
        put(img, W - 3, y, inner)
    for x in range(3, W - 3):
        put(img, x, H - 3, inner)
    b0, b1 = 2, 2 + bar
    rows = band_profile(name, bar)
    for y in range(b0, b1 + 1):
        col = rows.get(y)
        if col is None:
            continue
        for x in range(3, W - 3):
            put(img, x, y, col)
    return img


def band_profile(name, bar):
    """Row -> colour of the title band (rows 2 .. 2 + bar; the divider row is 2 + bar)."""
    sh = VARIANT_SHADES[name]
    b0, b1 = 2, 2 + bar
    rows = {b0: shade(sh['iron'], 4) if name == 'forge' else (sh['stone_lt'] if name == 'reliquary' else sh['sheen'])}
    if name == 'forge':
        s0 = b1 - 5
        rows.update({s0: sh['iron_hi'], s0 + 1: sh['iron_lt'], s0 + 2: sh['iron'], s0 + 3: sh['iron_dk'],
                     s0 + 4: mix(sh['k'], sh['ember_dk'], 0.8), b1: mix(sh['ember_dk'], sh['ember'], 0.6)})
    elif name == 'reliquary':
        rows.update({b1 - 2: sh['gold_dk'], b1 - 1: sh['k'], b1: rgba('border.subtle')})
    else:
        rows.update({b0 + 1: mix('surface.title', sh['sheen'], 0.45), b1 - 1: sh['k'], b1: sh['lava']})
    return rows


def band_tile(name, bar=28):
    """The detail of the band's foot, tiled across the window (42 px): rows bar - 3 .. bar + 2 of the window."""
    sh = VARIANT_SHADES[name]
    b1 = 2 + bar
    y0 = b1 - 5
    rows = band_profile(name, bar)
    img = new(42, 6)
    for j in range(6):
        y = y0 + j
        for x in range(42):
            col = rows.get(y, rgba('surface.title'))
            put(img, x, j, col)
    if name == 'forge':
        for x in range(42):
            put(img, x, 1, shade(sh['iron_lt'], int((pnoise(x, 0, 42, 1, 5, 1, 61) - 0.5) * 12)))
            put(img, x, 2, shade(sh['iron'], int((pnoise(x, 0, 42, 1, 6, 1, 62) - 0.5) * 12)))
            heat = pnoise(x, 0, 42, 1, 7, 1, 63)
            put(img, x, 4, mix(sh['k'], sh['ember_dk'], 0.55 + 0.45 * heat))
            put(img, x, 5, mix(sh['ember_dk'], sh['ember_hi'], 0.15 + 0.85 * heat))
        for cx in (10, 31):
            put(img, cx, 1, sh['rivet'])
            put(img, cx - 1, 1, sh['iron_hi'])
            put(img, cx, 2, sh['iron_hi'])
            put(img, cx + 1, 2, sh['k'])
            put(img, cx, 3, sh['k'])
    elif name == 'reliquary':
        L = 3   # the gold rule row in the tile
        for x in range(42):
            put(img, x, 5, sh['gold_dk'] if x % 7 == 3 else rgba('border.subtle'))
        for x0 in (7, 21, 35):
            put(img, x0, L, sh['gold_lt'])
            put(img, x0, L - 1, sh['gold'])
            put(img, x0 - 1, L - 1, sh['gold_dk'])
            put(img, x0 + 1, L - 1, sh['gold_dk'])
            put(img, x0, L - 2, sh['gold_lt'])
            put(img, x0 - 1, L - 2, sh['gold'])
            put(img, x0 + 1, L - 2, sh['gold'])
            put(img, x0, L - 3, sh['gold'])
            put(img, x0 + 7, L - 1, sh['gold_dk'])
    else:
        for x in range(42):
            if pnoise(x, 0, 42, 1, 6, 1, 71) > 0.55:
                tint_px(img, x, 3, sh['violet_dk'], 0.45)
            n = pnoise(x, 0, 42, 1, 5, 1, 72)
            put(img, x, 5, sh['lava_hi'] if n > 0.72 else (sh['lava'] if n > 0.36 else sh['lava_dk']))
    return img


def grain_tile(name):
    """64 x 64 of the window body with the variant's texture, seamless: laid over the body with image-repeated."""
    kind, amp = VARIANT_TEXTURE[name]
    img = Image.new('RGBA', (64, 64), rgba('surface.base'))
    for y in range(64):
        for x in range(64):
            n = texture_value(kind, x, y, 64, 64)
            img.putpixel((x, y), shade('surface.base', int(round(n * amp))))
    return img


def tooltip_variant(name):
    img = tooltip(1)
    uniform_ring(img, name)
    sh = VARIANT_SHADES[name]
    mark = sh[{'forge': 'ember', 'reliquary': 'gold_lt', 'obsidian': 'violet'}[name]]
    for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
        put(img, x, y, mark)
    return img


def toast_variant(name):
    out = []
    for k in ('info', 'success', 'warning', 'danger'):
        img = toast(1, k)
        uniform_ring(img, name)
        col = rgba({'info': 'info', 'success': 'success', 'warning': 'warning', 'danger': 'danger'}[k])
        for y in range(2, 22):
            put(img, 2, y, shade(col, 40))
            put(img, 4, y, shade(col, -50))
        out.append(img)
    return sheet(out)


def button_variant(name, kind, state):
    """The default button cell recoloured by the variant tokens, then dressed: a bevel on the 4 px border rows
    (the middle stays flat, so stretching or tiling look alike) and the variant's corner touch."""
    sh = VARIANT_SHADES[name]
    img = button(1, kind, state)
    n = 24
    if state == 'disabled':
        return img
    top_light = state != 'pressed'
    fill = img.getpixel((12, 12))
    for x in range(2, n - 2):
        if top_light and state != 'focus':
            put(img, x, 2, shade(fill, 14))
        put(img, x, n - 2, shade(fill, -26))
        put(img, x, n - 3, shade(fill, -10))
    if name == 'forge' and kind == 'secondary':
        for x, y in ((3, 3), (n - 4, 3), (3, n - 4), (n - 4, n - 4)):
            put(img, x, y, sh['iron_hi'])
            put(img, x + (1 if x < 12 else -1), y + (1 if y < 12 else -1), sh['k'])
    if name == 'forge' and kind == 'primary' and state in ('normal', 'hover'):
        for x in range(2, n - 2):
            put(img, x, 1, sh['molten'] if state == 'hover' else sh['ember_hi'])
    if name == 'reliquary' and kind == 'secondary':
        edge = sh['gold'] if state in ('hover', 'focus') else sh['gold_dk']
        if state == 'focus':
            edge = 'accent'
        for x in range(1, n - 1):
            put(img, x, 0, edge)
            put(img, x, n - 1, edge)
        for y in range(1, n - 1):
            put(img, 0, y, edge)
            put(img, n - 1, y, edge)
        for x, y in ((1, 1), (n - 2, 1), (1, n - 2), (n - 2, n - 2)):
            put(img, x, y, sh['gold_lt'] if state != 'pressed' else sh['gold'])
    if name == 'obsidian' and kind == 'secondary':
        for i in range(2, 7):
            put(img, i, 1, sh['violet_dk'] if state == 'normal' else sh['violet'])
            put(img, 1, i, sh['violet_dk'] if state == 'normal' else sh['violet'])
    if name == 'obsidian' and kind == 'primary' and state in ('normal', 'hover'):
        for x in range(2, n - 2):
            put(img, x, 1, sh['lava_hi'])
    return img


def tab_variant(name, state):
    sh = VARIANT_SHADES[name]
    img = tab(1, state)
    w, h = img.size
    base_line = sh['iron_dk'] if name == 'forge' else 'border.subtle'
    for x in range(w):
        put(img, x, h - 1, base_line)
    if state == 'checked':
        if name == 'forge':           # molten line, heat rising into the tab
            for x in range(w):
                put(img, x, h - 1, sh['ember'])
                put(img, x, h - 2, sh['molten'])
                put(img, x, h - 3, sh['ember_hi'])
                tint_px(img, x, h - 4, sh['ember'], 0.35)
                tint_px(img, x, h - 5, sh['ember'], 0.18)
                tint_px(img, x, h - 6, sh['ember'], 0.08)
        elif name == 'reliquary':     # a gilded rule with a lit edge
            for x in range(w):
                put(img, x, h - 1, sh['gold_dk'])
                put(img, x, h - 2, sh['gold_lt'])
                put(img, x, h - 3, sh['gold'])
                tint_px(img, x, h - 4, sh['gold'], 0.16)
                put(img, x, 1, mix('surface.selected', sh['gold_dk'], 0.6))
        else:                         # lava under the tab, a void glow over it
            for x in range(w):
                put(img, x, h - 1, sh['lava'])
                put(img, x, h - 2, sh['lava_hi'])
                put(img, x, h - 3, sh['lava'])
                tint_px(img, x, h - 4, sh['violet'], 0.30)
                tint_px(img, x, h - 5, sh['violet'], 0.14)
                tint_px(img, x, h - 6, sh['violet'], 0.06)
    if state == 'hover':
        for x in range(w):
            put(img, x, h - 2, sh[{'forge': 'ember_dk', 'reliquary': 'gold_dk', 'obsidian': 'violet_dk'}[name]])
    return img


def row_variant(name, state):
    sh = VARIANT_SHADES[name]
    img = row(1, state)
    if state == 'selected':
        a, b = (sh[k] for k in {'forge': ('molten', 'ember'), 'reliquary': ('gold_lt', 'gold_dk'),
                                'obsidian': ('lava_hi', 'violet')}[name])
        for y in range(1, 23):
            put(img, 0, y, a)
            put(img, 1, y, b)
            tint_px(img, 2, y, b, 0.3)
    return img


def slot_variant(name, state):
    sh = VARIANT_SHADES[name]
    img = slot(1, state)
    if state == 'disabled':
        return img
    n = 36
    low = sh[{'forge': 'iron_dk', 'reliquary': 'stone_lt', 'obsidian': 'obs_lt'}[name]]
    for i in range(2, n - 1):
        put(img, i, n - 2, low)
        put(img, n - 2, i, low)
    if state in ('normal', 'hover', 'pressed'):
        dot = sh[{'forge': 'iron_lt', 'reliquary': 'gold_dk', 'obsidian': 'violet_dk'}[name]]
        for x, y in ((1, 1), (n - 2, 1), (1, n - 2), (n - 2, n - 2)):
            put(img, x, y, dot)
    return img


def slot_rarity_variant(name):
    """The white rarity rim (tinted by image-color), a stronger rim of the variant's own shape."""
    n = 36
    img = new(n, n)
    W = rgba('white')
    if name == 'forge':     # 2 px forged rim, square rivet heads on the corners
        for i in (1, 2):
            for x in range(i + 2, n - i - 2):
                put(img, x, i, W)
                put(img, x, n - 1 - i, W)
            for y in range(i + 2, n - i - 2):
                put(img, i, y, W)
                put(img, n - 1 - i, y, W)
        for cx, cy in ((1, 1), (n - 5, 1), (1, n - 5), (n - 5, n - 5)):
            for x in range(cx, cx + 4):
                for y in range(cy, cy + 4):
                    put(img, x, y, W)
    elif name == 'reliquary':   # 1 px gilt rim, pointed corners reaching in (a lancet tip on each)
        for x in range(3, n - 3):
            put(img, x, 1, W)
            put(img, x, n - 2, W)
        for y in range(3, n - 3):
            put(img, 1, y, W)
            put(img, n - 2, y, W)
        for (cx, cy, dx, dy) in ((1, 1, 1, 1), (n - 2, 1, -1, 1), (1, n - 2, 1, -1), (n - 2, n - 2, -1, -1)):
            for k in range(6):
                put(img, cx + dx * k, cy, W)
                put(img, cx, cy + dy * k, W)
            for k in range(1, 4):
                put(img, cx + dx * k, cy + dy * k, W)
            put(img, cx + dx * 1, cy + dy * 2, W)
            put(img, cx + dx * 2, cy + dy * 1, W)
    else:   # shard rim: notched corners and a rune tick by each corner
        for i in (1, 2):
            for x in range(i + 4, n - i - 4):
                put(img, x, i, W)
                put(img, x, n - 1 - i, W)
            for y in range(i + 4, n - i - 4):
                put(img, i, y, W)
                put(img, n - 1 - i, y, W)
        for (cx, cy, dx, dy) in ((1, 1, 1, 1), (n - 2, 1, -1, 1), (1, n - 2, 1, -1), (n - 2, n - 2, -1, -1)):
            for k in range(5):
                put(img, cx + dx * (4 - k), cy + dy * k, W)
                put(img, cx + dx * (5 - k), cy + dy * k, W)
            put(img, cx + dx * 4, cy + dy * 4, W)
            put(img, cx + dx * 5, cy + dy * 5, W)
    return img


def card_variant(name):
    sh = VARIANT_SHADES[name]
    img = card(1)
    top = sh[{'forge': 'iron_lt', 'reliquary': 'stone_lt', 'obsidian': 'sheen'}[name]]
    for x in range(2, 14):
        put(img, x, 1, top)
    edge = sh['gold_dk'] if name == 'reliquary' else 'border.subtle'
    if name == 'reliquary':
        for x in range(1, 15):
            put(img, x, 0, edge)
            put(img, x, 15, edge)
        for y in range(1, 15):
            put(img, 0, y, edge)
            put(img, 15, y, edge)
    return img


# ---------------------------------------------------------------------- ornaments (1x; x2 is the same art doubled)
def _shape_shade(img, inside, light, mid, dark, outline, noise_seed=None):
    """Fill the pixel set `inside` with a bevel: light where the outside is up or left, dark where it is down or right,
    an outline ring round it."""
    for (x, y) in inside:
        up = (x, y - 1) not in inside
        left = (x - 1, y) not in inside
        down = (x, y + 1) not in inside
        right = (x + 1, y) not in inside
        if up or left or down or right:
            continue
        if (x, y - 2) not in inside or (x - 2, y) not in inside:
            col = light
        elif (x, y + 2) not in inside or (x + 2, y) not in inside:
            col = dark
        else:
            col = mid
            if noise_seed is not None:
                col = shade(mid, int(round((_hash(x, y, noise_seed) - 0.5) * 10)))
        put(img, x, y, col)
    for (x, y) in inside:
        if ((x, y - 1) not in inside or (x - 1, y) not in inside or (x, y + 1) not in inside
                or (x + 1, y) not in inside):
            put(img, x, y, outline)


def _bevel_set(img, inside, light, mid, dark, outline, seed=None, amp=10):
    _shape_shade(img, inside, light, mid, dark, outline, seed)


def _rivet(img, cx, cy, sh, big=False):
    """A domed rivet head: lit top left, shadow bottom right."""
    if big:
        pts = {(cx + dx, cy + dy) for dx in range(-2, 3) for dy in range(-2, 3) if abs(dx) + abs(dy) <= 3}
        for (x, y) in pts:
            put(img, x, y, sh['iron'])
        for (x, y) in pts:
            if (x + 1, y) not in pts or (x, y + 1) not in pts:
                put(img, x, y, sh['k'])
        put(img, cx - 1, cy - 1, sh['rivet'])
        put(img, cx, cy - 1, sh['iron_hi'])
        put(img, cx - 1, cy, sh['iron_hi'])
        put(img, cx - 2, cy, sh['iron_lt'])
        put(img, cx, cy - 2, sh['iron_lt'])
        put(img, cx + 1, cy, sh['iron_dk'])
        put(img, cx, cy + 1, sh['iron_dk'])
    else:
        put(img, cx, cy, sh['rivet'])
        put(img, cx - 1, cy, sh['iron_hi'])
        put(img, cx, cy - 1, sh['iron_hi'])
        put(img, cx + 1, cy, sh['k'])
        put(img, cx, cy + 1, sh['k'])
        put(img, cx + 1, cy + 1, sh['k'])


def corner_forge():
    """A forged corner bracket: a square boss with a domed rivet, two bevelled arms with rivets, an ember-lit seam."""
    sh = VARIANT_SHADES['forge']
    img = new(24, 24)
    ins = set()
    for y in range(24):
        for x in range(24):
            boss = x < 12 and y < 12
            arm_h = y < 8 and (x < 20 or (y >= x - 20 and y <= 7 - (x - 20)))
            arm_v = x < 8 and (y < 20 or (x >= y - 20 and x <= 7 - (y - 20)))
            if boss or arm_h or arm_v:
                ins.add((x, y))
    _shape_shade(img, ins, sh['iron_hi'], sh['iron'], sh['iron_dk'], sh['k'], 91)
    # the boss: a raised plate edge and an ember-lit seam round its inner corner
    for i in range(2, 11):
        put(img, i, 11, sh['k'])
        put(img, 11, i, sh['k'])
    for i in range(3, 11):
        put(img, i, 10, sh['ember_dk'] if i < 7 else sh['ember'])
        put(img, 10, i, sh['ember_dk'] if i < 7 else sh['ember'])
    put(img, 10, 10, sh['ember_hi'])
    put(img, 11, 11, sh['molten'])
    put(img, 12, 11, sh['ember'])
    put(img, 11, 12, sh['ember'])
    _rivet(img, 5, 5, sh, big=True)
    _rivet(img, 16, 4, sh)
    _rivet(img, 4, 16, sh)
    return img


def corner_reliquary():
    """A carved stone spandrel under a pointed arch, gilded on its edges, a trefoil and a lancet tip."""
    sh = VARIANT_SHADES['reliquary']
    img = new(24, 24)
    ins = set()
    for y in range(24):
        for x in range(24):
            if (x - 24) ** 2 + (y - 24) ** 2 >= 19 ** 2 or x < 5 or y < 5:
                ins.add((x, y))
    for (x, y) in ins:
        put(img, x, y, shade(sh['stone_lt'], int(round(texture_value('stone', x, y, 24, 24) * 5))))
    for (x, y) in ins:
        edge_out = (x + 1, y) not in ins or (x, y + 1) not in ins or (x + 1, y + 1) not in ins
        if edge_out:
            put(img, x, y, sh['gold'])
    for (x, y) in ins:   # a dark line inside the arch's gilt edge
        if (x, y) in ins and ((x + 2, y) not in ins or (x, y + 2) not in ins) and img.getpixel((x, y))[:3] != rgba(sh['gold'])[:3]:
            put(img, x, y, sh['k'])
    for i in range(0, 24):       # outer gilt rule along the frame, beaded
        put(img, i, 0, sh['k'])
        put(img, 0, i, sh['k'])
        put(img, i, 1, sh['gold_lt'] if i % 3 == 1 else sh['gold'])
        put(img, 1, i, sh['gold_lt'] if i % 3 == 1 else sh['gold'])
        put(img, i, 2, sh['gold_dk'])
        put(img, 2, i, sh['gold_dk'])
    # trefoil in the spandrel
    for cx, cy in ((7, 5), (5, 7), (7, 7)):
        for dx, dy in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)):
            put(img, cx + dx, cy + dy, sh['gold'])
        put(img, cx, cy, sh['gold_hi'])
    put(img, 6, 6, sh['gold_lt'])
    put(img, 9, 9, sh['gold_lt'])
    put(img, 10, 10, sh['gold'])
    # lancet tips at the arm ends
    for t in range(3):
        put(img, 21 - t, 3, sh['gold_lt'] if t == 0 else sh['gold'])
        put(img, 3, 21 - t, sh['gold_lt'] if t == 0 else sh['gold'])
    return img


def corner_obsidian():
    """A cracked obsidian shard over the corner: lava in its veins, a void-violet rune of our own cut into it."""
    sh = VARIANT_SHADES['obsidian']
    img = new(24, 24)
    notch = {3: 1, 7: -1, 12: 1, 16: -1, 19: 1}
    ins = set()
    for y in range(24):
        for x in range(24):
            th_h = 8 - x * 5 // 23 + notch.get(x, 0)
            th_v = 8 - y * 5 // 23 + notch.get(y, 0)
            if y < th_h or x < th_v or x + y < 15:
                ins.add((x, y))
    _shape_shade(img, ins, sh['sheen'], sh['obs'], sh['obs_dk'], sh['k'], 93)
    # glassy facets: a sheen streak across the boss
    for k in range(3, 11):
        put(img, k, 13 - k, mix(sh['obs'], sh['sheen'], 0.7))
    # the rune: a diamond with a vertical stroke and two barbs
    rune = [(6, 2), (5, 3), (7, 3), (4, 4), (8, 4), (5, 5), (7, 5), (6, 6),
            (6, 3), (6, 4), (6, 5), (6, 7), (5, 8), (7, 8)]
    for x, y in rune:
        put(img, x, y, sh['violet'])
    put(img, 6, 4, sh['violet_hi'])
    for x, y in ((3, 4), (9, 4), (6, 9)):
        tint_px(img, x, y, sh['violet'], 0.35)
    # lava veins along the arms, brightest where the crack is widest
    for x, y, c in ((11, 3, 'lava_dk'), (12, 3, 'lava'), (13, 2, 'lava_hi'), (14, 2, 'lava'), (15, 3, 'lava_dk'),
                    (17, 2, 'lava'), (18, 2, 'lava_dk'),
                    (3, 11, 'lava_dk'), (3, 12, 'lava'), (2, 13, 'lava_hi'), (2, 14, 'lava'), (3, 15, 'lava_dk'),
                    (2, 17, 'lava'), (2, 18, 'lava_dk'), (9, 9, 'lava'), (10, 10, 'lava_hi'), (11, 11, 'lava_dk')):
        put(img, x, y, sh[c])
    return img


def edge_strip(name, horizontal):
    """A frame strip of 6 px laid along a window edge (tiles every 32 px): same light from the top left on every
    side, an outline on both long edges."""
    sh = VARIANT_SHADES[name]
    L, T = 32, 6
    img = new(L, T) if horizontal else new(T, L)

    def p(i, j, col):   # i along the strip, j across (0 = outer)
        if horizontal:
            put(img, i, j, col)
        else:
            put(img, j, i, col)
    for i in range(L):
        if name == 'forge':
            n = pnoise(i, 0, L, 1, 6, 1, 101 + horizontal)
            rows = [sh['k'], sh['iron_hi'], shade(sh['iron_lt'], int((n - 0.5) * 14)),
                    shade(sh['iron'], int((n - 0.5) * 12)), sh['iron_dk'], sh['k']]
        elif name == 'reliquary':
            n = pnoise(i, 0, L, 1, 5, 1, 111 + horizontal)
            worn = sh['gold'] if n > 0.35 else sh['gold_dk']
            rows = [sh['k'], worn, sh['gold_dk'], sh['stone_dk'], sh['gold_dk'], sh['k']]
            if i % 4 == 2:
                rows[3] = sh['gold'] if i % 8 == 2 else sh['gold_dk']
        else:
            n = pnoise(i, 0, L, 1, 5, 1, 121 + horizontal)
            rows = [sh['k'], sh['sheen'], sh['obs'], sh['obs_dk'], sh['obs'], sh['k']]
            rows[3] = sh['lava_hi'] if n > 0.78 else (sh['lava'] if n > 0.55 else (sh['lava_dk'] if n > 0.4 else sh['k']))
            if _hash(i, 0, 131 + horizontal) > 0.9:
                rows[4] = sh['violet_dk']
        for j, col in enumerate(rows):
            p(i, j, col)
    if name == 'forge':
        for c in (15,):
            if horizontal:
                _rivet(img, c, 2, sh)
            else:
                _rivet(img, 2, c, sh)
    return img


def card_corner(name):
    """10 px corner marks of cards, tooltips and toasts."""
    sh = VARIANT_SHADES[name]
    img = new(10, 10)
    if name == 'forge':
        ins = {(x, y) for y in range(10) for x in range(10) if (y < 4 and x < 9 - max(0, y - 1)) or (x < 4 and y < 9 - max(0, x - 1))}
        _shape_shade(img, ins, sh['iron_hi'], sh['iron_lt'], sh['iron'], sh['k'])
        put(img, 2, 2, sh['rivet'])
        put(img, 3, 3, sh['k'])
        put(img, 4, 4, sh['ember'])
    elif name == 'reliquary':
        for i in range(1, 9):
            put(img, i, 1, sh['gold'] if i < 7 else sh['gold_dk'])
            put(img, 1, i, sh['gold'] if i < 7 else sh['gold_dk'])
            put(img, i, 0, sh['k'] if i < 8 else CLEAR)
            put(img, 0, i, sh['k'] if i < 8 else CLEAR)
        put(img, 1, 1, sh['gold_hi'])
        for x, y, c in ((3, 3, 'gold_lt'), (4, 3, 'gold'), (3, 4, 'gold'), (5, 5, 'gold_dk'), (2, 3, 'gold_dk'),
                        (3, 2, 'gold_dk')):
            put(img, x, y, sh[c])
    else:
        for i in range(0, 8):
            put(img, i, 0, sh['k'])
            put(img, 0, i, sh['k'])
            put(img, i, 1, sh['violet'] if i < 5 else sh['violet_dk'])
            put(img, 1, i, sh['violet'] if i < 5 else sh['violet_dk'])
        put(img, 1, 1, sh['violet_hi'])
        put(img, 3, 3, sh['lava_hi'])
        put(img, 4, 3, sh['lava_dk'])
        put(img, 3, 4, sh['lava_dk'])
    return img


def divider_tile(name):
    sh = VARIANT_SHADES[name]
    img = new(16, 5)
    for x in range(16):
        if name == 'forge':
            heat = pnoise(x, 0, 16, 1, 5, 1, 81)
            put(img, x, 1, sh['iron_lt'])
            put(img, x, 2, mix(sh['ember_dk'], sh['ember'], 0.2 + 0.7 * heat))
            put(img, x, 3, sh['iron_dk'])
        elif name == 'reliquary':
            put(img, x, 1, sh['gold_dk'])
            put(img, x, 3, sh['gold_dk'])
            if x % 8 == 4:
                put(img, x, 2, sh['gold'])
        else:
            n = pnoise(x, 0, 16, 1, 4, 1, 82)
            put(img, x, 1, mix('surface.base', sh['violet_dk'], 0.5))
            put(img, x, 2, sh['lava'] if n > 0.6 else sh['k'])
            put(img, x, 3, sh['obs_lt'])
    return img


def divider_mark(name):
    sh = VARIANT_SHADES[name]
    img = new(24, 9)
    cx, cy = 12, 4
    if name == 'forge':     # a diamond rivet head with an ember core
        ins = {(x, y) for y in range(9) for x in range(24) if abs(x - cx) + abs(y - cy) <= 4}
        _shape_shade(img, ins, sh['iron_hi'], sh['iron'], sh['iron_dk'], sh['k'])
        for x, y, c in ((cx, cy, 'molten'), (cx - 1, cy, 'ember_hi'), (cx + 1, cy, 'ember'), (cx, cy - 1, 'ember_hi'),
                        (cx, cy + 1, 'ember')):
            put(img, x, y, sh[c])
        for x in (cx - 8, cx + 8):
            put(img, x, cy, sh['iron_hi'])
            put(img, x, cy - 1, sh['k'])
            put(img, x, cy + 1, sh['k'])
    elif name == 'reliquary':   # a quatrefoil in a lozenge
        for y in range(9):
            for x in range(24):
                d = abs(x - cx) + abs(y - cy)
                if d == 4:
                    put(img, x, y, sh['gold'])
                elif d < 4:
                    put(img, x, y, sh['stone_dk'])
        for x, y in ((cx, cy - 2), (cx, cy + 2), (cx - 2, cy), (cx + 2, cy)):
            put(img, x, y, sh['gold_lt'])
        put(img, cx, cy, sh['gold_hi'])
        for x in (cx - 7, cx + 7):
            put(img, x, cy, sh['gold'])
            put(img, x - 1, cy, sh['gold_dk'])
            put(img, x + 1, cy, sh['gold_dk'])
    else:                       # a rune diamond, void-violet, a lava spark in it
        for y in range(9):
            for x in range(24):
                d = abs(x - cx) + abs(y - cy)
                if d == 4:
                    put(img, x, y, sh['violet'])
                elif d < 4:
                    put(img, x, y, sh['obs_dk'])
        for y in range(cy - 3, cy + 4):
            put(img, cx, y, sh['violet_hi'])
        put(img, cx, cy, sh['lava_hi'])
        for x in (cx - 7, cx + 7):
            put(img, x, cy, sh['violet_dk'])
            put(img, x + (1 if x < cx else -1), cy, sh['violet'])
    return img


def ornaments(name):
    corner = {'forge': corner_forge, 'reliquary': corner_reliquary, 'obsidian': corner_obsidian}[name]()
    return {
        'surface_grain': grain_tile(name),
        'ornament_band': band_tile(name),
        'ornament_corner': corner_sheet(corner),
        'ornament_edge_h': edge_strip(name, True),
        'ornament_edge_v': edge_strip(name, False),
        'ornament_card': corner_sheet(card_corner(name)),
        'divider': divider_tile(name),
        'divider_ornament': divider_mark(name),
    }


def variant_pieces(name, s):
    """name -> image of a variant at scale s: the default pieces (same names, sizes and cells) dressed by the variant,
    plus its ornament pieces."""
    with variant(name):
        if s == 2:
            one = variant_pieces(name, 1)
            out = {}
            glyphs = pieces(2)
            for k, img in one.items():
                out[k] = glyphs[k] if k in GLYPH_PIECES else up2(img)
            return out
        p = pieces(1)
        p['window'] = window_variant(name, 28)
        p['window_mobile'] = window_variant(name, 36)
        p['tooltip'] = tooltip_variant(name)
        p['toast'] = toast_variant(name)
        p['card'] = card_variant(name)
        for k in ('primary', 'secondary', 'danger'):
            p['button_' + k] = sheet([button_variant(name, k, st) for st in STATES5])
        p['tab'] = sheet([tab_variant(name, st) for st in STATES5 + ['checked']])
        p['row'] = sheet([row_variant(name, st) for st in STATES5 + ['selected']])
        p['slot'] = sheet([slot_variant(name, st) for st in STATES5])
        p['slot_rarity'] = slot_rarity_variant(name)
        p.update(ornaments(name))
        return p


def variant_window_texture_lstar(name):
    """(token L*, lowest L*, highest L*) of the textured window body of a variant (the 1x centre tile)."""
    with variant(name):
        img = variant_pieces(name, 1)['surface_grain']
        base = rgba('surface.base')
    vals = [lstar(img.getpixel((x, y))) for y in range(img.height) for x in range(img.width)]
    return lstar(base), min(vals), max(vals)


def lstar(c):
    def lin(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    y = 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])
    return 116 * y ** (1 / 3.0) - 16 if y > 0.008856 else 903.3 * y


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


def kit_pieces(s):
    """The pieces of the variant being drawn (the default set, or a variant with its ornaments)."""
    return pieces(s) if CUR == 'plain' else variant_pieces(CUR, s)


def draw_window(img, P, x, y, w, h, mobile=False):
    """A kit window with the ornament children a variant adds (frame strips, corners); returns the title offset."""
    top = (2 + (36 if mobile else 28) + 1)
    img.alpha_composite(nine(P['window_mobile' if mobile else 'window'], w, h, 3, top, 3, 3), (x, y))
    if 'ornament_corner' not in P:
        return (12, 0)
    img.alpha_composite(nine(P['surface_grain'], w - 6, h - top - 3, 0, 0, 0, 0), (x + 3, y + top))
    bar = 36 if mobile else 28
    img.alpha_composite(nine(P['ornament_band'], w - 6, 6, 0, 0, 0, 0), (x + 3, y + bar - 3))
    eh, ev = P['ornament_edge_h'], P['ornament_edge_v']
    img.alpha_composite(nine(eh, w - 48, 6, 0, 0, 0, 0), (x + 24, y))
    img.alpha_composite(nine(eh, w - 48, 6, 0, 0, 0, 0), (x + 24, y + h - 6))
    img.alpha_composite(nine(ev, 6, h - 48, 0, 0, 0, 0), (x, y + 24))
    img.alpha_composite(nine(ev, 6, h - 48, 0, 0, 0, 0), (x + w - 6, y + 24))
    cells = [clip(P['ornament_corner'], i, 24) for i in range(4)]
    for c, (cx, cy) in zip(cells, ((x, y), (x + w - 24, y), (x, y + h - 24), (x + w - 24, y + h - 24))):
        img.alpha_composite(c, (cx, cy))
    return (12 + VARIANT_TITLE_SHIFT[0], VARIANT_TITLE_SHIFT[1])


def draw_card_corners(img, P, x, y, w, h):
    if 'ornament_card' not in P:
        return
    cells = [clip(P['ornament_card'], i, 10) for i in range(4)]
    for c, (cx, cy) in zip(cells, ((x, y), (x + w - 10, y), (x, y + h - 10), (x + w - 10, y + h - 10))):
        img.alpha_composite(c, (cx, cy))


def draw_divider(img, P, x, y, w):
    """A section divider at y (its 1 px line in the default set)."""
    if 'divider' not in P:
        hline(img, x, x + w, y, 'border.subtle')
        return
    img.alpha_composite(nine(P['divider'], w, 5, 0, 0, 0, 0), (x, y - 2))
    m = P['divider_ornament']
    img.alpha_composite(m, (x + (w - m.width) // 2, y - m.height // 2))


def draw_states_sheet(path):
    P1, P2 = kit_pieces(1), kit_pieces(2)
    W, H = 1280, 1260
    img = game_bg(W, H, 3)
    # a plain surface behind the grid so the states read
    tx0, ty0 = draw_window(img, P1, 16, 16, W - 32, H - 32)
    text(img, 16 + tx0, 22 + ty0, 'UI kit (%s): every component, every state (1x; right column 2x)' % VARIANT_TITLES[CUR],
         'title', 'text.primary')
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
    draw_card_corners(img, P1, x0 + 150, y, 220, 78)
    text(img, x0 + 160, y + 6, 'Lâmina do Crepúsculo', 'body', 'rarity.legendary')
    text(img, x0 + 160, y + 24, 'Espada de uma mão  ·  Nível 120', 'caption', 'text.secondary')
    text(img, x0 + 160, y + 40, '+42 de ataque', 'body', 'text.primary')
    text(img, x0 + 160, y + 56, '+8% de dano de fogo', 'body', 'info')
    label(x0 + 400, y + 4, 'toast')
    for i, (k, msg) in enumerate((('info', 'Grupo criado'), ('success', 'Missão concluída'),
                                  ('warning', 'Mochila quase cheia'), ('danger', 'Você morreu'))):
        tt = nine(clip(P1['toast'], i, 24), 200, 32, 6, 4, 4, 4)
        img.alpha_composite(tt, (x0 + 460 + (i % 2) * 210, y + (i // 2) * 40))
        draw_card_corners(img, P1, x0 + 460 + (i % 2) * 210, y + (i // 2) * 40, 200, 32)
        text(img, x0 + 472 + (i % 2) * 210, y + (i // 2) * 40, msg, 'body', 'text.primary', h=32)
    y += 96
    label(x0, y + 4, 'empty state')
    img.alpha_composite(nine(P1['panel'], 260, 110, 2, 2, 2, 2), (x0 + 150, y))
    img.alpha_composite(P1['empty'], (x0 + 150 + 114, y + 12))
    text(img, x0 + 150, y + 50, 'Nada aqui ainda', 'body', 'text.secondary', 'center', 260)
    text(img, x0 + 150, y + 68, 'Itens que você pegar aparecem aqui.', 'caption', 'text.muted', 'center', 260)
    # confirm dialog
    dx, dy = x0 + 460, y - 10
    dtx, dty = draw_window(img, P1, dx, dy, 320, 150)
    text(img, dx + dtx, dy + 2 + dty, 'Descartar item?', 'title', 'text.primary', h=30)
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
    # ornaments of a variant: window corners, card corners, the divider and its mark (1x and 2x)
    label(x0, y + 4, 'ornaments')
    if 'ornament_corner' in P1:
        for i in range(4):
            img.alpha_composite(clip(P1['ornament_corner'], i, 24), (x0 + 150 + i * 28, y - 6))
            img.alpha_composite(clip(P1['ornament_card'], i, 10), (x0 + 150 + i * 14, y + 22))
        img.alpha_composite(nine(P1['ornament_edge_h'], 64, 6, 0, 0, 0, 0), (x0 + 270, y - 4))
        img.alpha_composite(nine(P1['ornament_edge_v'], 6, 30, 0, 0, 0, 0), (x0 + 340, y - 6))
        draw_divider(img, P1, x0 + 360, y + 12, 140)
        img.alpha_composite(clip(P2['ornament_corner'], 0, 48), (x0 + 510, y - 12))
        img.alpha_composite(P2['divider_ornament'], (x0 + 566, y))
        img.alpha_composite(nine(P1['card'], 120, 40, 2, 2, 2, 2), (x0 + 640, y - 4))
        draw_card_corners(img, P1, x0 + 640, y - 4, 120, 40)
        text(img, x0 + 652, y - 4, 'Cartão do hub', 'body', 'text.primary', h=40)
    else:
        text(img, x0 + 150, y, 'none: the default set is flat', 'caption', 'text.muted')
    y += 44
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
    P = kit_pieces(1)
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
    ttx, tty = draw_window(img, P, wx, wy, ww, wh, mobile)
    text(img, wx + ttx, wy + 2 + tty, 'Inventário', 'display' if mobile else 'title', 'text.primary', h=bar)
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
    draw_card_corners(img, P, hx, hy, 230, 80)
    text(img, hx + 10, hy + 6, 'Lâmina do Crepúsculo', 'body', 'rarity.unique')
    text(img, hx + 10, hy + 24, 'Espada de uma mão  ·  Nível 120', 'caption', 'text.secondary')
    text(img, hx + 10, hy + 40, '+42 de ataque', 'body', 'text.primary')
    text(img, hx + 10, hy + 56, 'Clique direito: equipar', 'caption', 'text.muted')
    # a toast at the top centre
    tw = 260
    tx = (W - tw) // 2
    img.alpha_composite(nine(clip(P['toast'], 1, 24), tw, 32, 6, 4, 4, 4), (tx, 12))
    draw_card_corners(img, P, tx, 12, tw, 32)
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
        name = argv[argv.index('--variant') + 1] if '--variant' in argv else DEFAULT_VARIANT
        if name not in VARIANT_NAMES:
            print('gen_ui_kit: no variant %s (%s)' % (name, ', '.join(VARIANT_NAMES)))
            return 2
        with variant(name):
            draw_states_sheet(os.path.join(d, 'kit_states.png'))
            mock_inventory(1280, 720, False, os.path.join(d, 'mock_1280x720.png'))
            mock_inventory(960, 540, True, os.path.join(d, 'mock_960x540.png'))
        print('gen_ui_kit: previews in', d)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
