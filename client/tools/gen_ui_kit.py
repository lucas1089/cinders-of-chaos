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
    ('surface.base', '#161310'),        # window body
    ('surface.title', '#2a231d'),       # window title bar, toast
    ('surface.inset', '#0c0a08'),       # wells: panels, slots, inputs, tracks
    ('surface.raised', '#26201b'),      # secondary button, hovered row
    ('surface.raisedHover', '#302821'),
    ('surface.raisedPressed', '#191512'),
    ('surface.selected', '#3a1d0e'),    # selected row of a window not yet on bone (ember tint)
    ('surface.active', '#332b23'),      # checked tab, selected row of the kit (warm neutral, bone line)
    ('surface.tooltip', '#110e0c'),
    ('surface.disabled', '#1a1714'),
    ('scrim', '#000000a0'),             # behind a modal
    # borders
    ('border.outer', '#050403'),        # 1 px ring that lifts a window off the map
    ('border.subtle', '#2f2821'),
    ('border.strong', '#4d4237'),
    ('border.disabled', '#26211c'),
    ('highlight', '#3a3129'),           # 1 px top light of a raised surface
    # text
    ('text.primary', '#f0e4d0'),
    ('text.secondary', '#b5a68e'),
    ('text.muted', '#9b8c77'),
    ('text.disabled', '#5e5348'),
    ('text.onAccent', '#1e1006'),
    # accent: ember = act here (the one main action) and progress; focus and selection are bone
    ('accent', '#ec8233'),
    ('accent.hover', '#fa9d50'),
    ('accent.pressed', '#c86b25'),
    ('accent.edge', '#7c3a0f'),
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
    # chart series (UI revamp batch 3): the bars of a meter (DPS meter, Combat Log, Trainer DPS), one per source kind;
    # dark fills with text.primary at 4.5:1 over them, each 3:1 against surface.inset
    ('chart.spell', '#a8432a'),
    ('chart.rune', '#7a4bb0'),
    ('chart.weapon', '#7c6228'),
    ('chart.dot', '#367028'),
    ('chart.potion', '#286892'),
    ('chart.item', '#a03e62'),
    ('chart.summon', '#2c725c'),
    ('chart.other', '#6b5e50'),
    ('chart.heal', '#2a7034'),
    # passive tree map art (UI revamp batch 8): image tints of the node frames, the search and Stats frames on the map,
    # the veil over the backdrop. They tint drawn art; tree.primary and tree.secondary are also the Stats list text
    ('tree.nodeIdle', '#6f6f6f'),
    ('tree.planned', '#7fd8ff'),
    ('tree.plannedTint', '#cfefff'),
    ('tree.mastery', '#e6c27a'),
    ('tree.masteryOn', '#ffd98a'),
    ('tree.match', '#e8c25a'),
    ('tree.matchCurrent', '#ff7a2a'),
    ('tree.primary', '#e8c860'),
    ('tree.secondary', '#b8c0c8'),
    ('tree.veil', '#ffffffaa'),
    # group roles and ranks (UI revamp batch 9): the role of a slot, an applicant or a want in the Group window, and
    # the first three places of a leaderboard. Text colours, 4.5:1 on the base, the inset and the tooltip
    ('role.tank', '#7fb8e8'),
    ('role.healer', '#6fd8a8'),
    ('role.dps', '#e8846a'),
    ('role.support', '#c08ae8'),
    ('rank.gold', '#e8b84a'),
    ('rank.silver', '#a8b4c8'),
    ('rank.bronze', '#c87a3a'),
    # endgame bars and the atlas map (UI revamp batch 10): fills of the run, boss and guardian bars of the endgame
    # HUDs (Rift, Descent, Raid), text.primary 4.5:1 over them; the node tints of the Rift Atlas map art
    ('bar.run', '#8a3a10'),
    ('bar.boss', '#8a1010'),
    ('bar.bossEnraged', '#c01010'),
    ('bar.guardian', '#6a2ab0'),
    ('atlas.nodeReach', '#9a9090'),
    ('atlas.nodeIdle', '#6f6f6f'),
    # PvP and event bars (UI revamp batch 11): fills of the bars of the PvP, event and season windows and HUDs (Arena
    # health, invasion breach and horde, embers carried, pass XP, track and chapter progress), text.primary 4.5:1 over them
    ('bar.good', '#2a6a26'),
    ('bar.mid', '#7a5208'),
    ('bar.low', '#8a1010'),
    ('bar.event', '#6a2ab0'),
    ('bar.embers', '#8a4a10'),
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


def window(s, bar, w=None, h=None):
    """Window frame: outer ring, strong border, title bar of `bar` px, a divider, the body. 48 wide unless w, h."""
    W = (w or 48) * s
    top = (2 + bar + 1) * s
    H = h * s if h else top + 24 * s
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
                      'focus': ('text.primary', 'surface.raised', 'highlight')},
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
        img = box(n, n, s, ['text.primary', 'surface.raised'], c=1)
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
                'checked': 'surface.active'}[state]
        cham_fill(img, 0, 0, w, h, rgba(fill), s)
    hline(img, 0, w, h - s, 'border.subtle', s)
    if state == 'checked':
        hline(img, 0, w, h - 2 * s, 'text.primary', 2 * s)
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
        img = box(w, h, s, ['text.primary', 'surface.base'], c=1)
    elif state == 'selected':
        img = box(w, h, s, ['surface.active'], c=1)
        vline(img, 0, s, h - s, 'text.primary', 2 * s)
    return img


def slot(s, state):
    n = 36 * s
    edge = {'normal': 'border.subtle', 'hover': 'border.strong', 'pressed': 'border.strong',
            'disabled': 'border.disabled', 'focus': 'text.primary'}[state]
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
                img.putpixel((x, k), rgba('text.secondary'))
                img.putpixel((x, n - 1 - k), rgba('text.secondary'))
            for y in range(k, n - k):
                img.putpixel((k, y), rgba('text.secondary'))
                img.putpixel((n - 1 - k, y), rgba('text.secondary'))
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
    return box(16 * s, 16 * s, s, ['surface.inset'], c=1)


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
            'disabled': 'border.disabled', 'focus': 'text.primary'}[state]
    fill = 'surface.disabled' if state == 'disabled' else 'surface.inset'
    img = box(24 * s, 24 * s, s, [edge, fill], c=1)
    if state != 'disabled':
        hline(img, s, 23 * s, s, '#08070a', s)
    return img


def checkbox(s, state, checked, n0=16):
    n = n0 * s
    edge = {'normal': 'border.strong', 'hover': '#5c5466', 'disabled': 'border.disabled', 'focus': 'text.primary'}[state]
    if checked and state != 'disabled':
        fill = 'text.primary' if state in ('hover', 'focus') else 'text.secondary'
        edge = 'border.outer' if state != 'focus' else 'text.primary'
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
    fill = {'normal': 'border.strong', 'hover': '#5c5466', 'pressed': 'text.muted', 'disabled': 'border.disabled'}[state]
    return box(8 * s, 16 * s, s, [fill], c=1)


def slider_track(s):
    # the ring in border.strong: on a card (surface.raised) a border.subtle ring did not show (audit 24)
    img = box(16 * s, 6 * s, s, ['border.strong', 'surface.inset'], c=1)
    return img


def slider_knob(s, state):
    w, h = 12 * s, 16 * s
    edge = {'normal': 'border.outer', 'hover': 'border.outer', 'pressed': 'border.outer', 'disabled': 'border.disabled',
            'focus': 'text.primary'}[state]
    fill = {'normal': 'text.secondary', 'hover': 'text.primary', 'pressed': 'text.primary', 'disabled': 'surface.disabled',
            'focus': 'text.primary'}[state]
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
    col = {'normal': 'text.secondary', 'hover': 'text.primary', 'pressed': 'text.primary', 'disabled': 'text.disabled',
           'focus': 'text.primary'}[state]
    glyph_chevron(img, n / 2, n / 2, 4 * s, 1.6 * s, col)
    return img


def glyph_chevron_side(img, cx, cy, r, w, col, left=True):
    """A chevron that points left (or right): the down chevron turned a quarter."""
    k = 1 if left else -1
    stroke(img, (cx + k * r / 2, cy - r), (cx - k * (r / 2 + w * 0.2), cy + w * 0.2), w, col)
    stroke(img, (cx - k * (r / 2 + w * 0.2), cy - w * 0.2), (cx + k * r / 2, cy + r), w, col)


def chevron_side(s):
    """Two cells stacked: a chevron pointing left (show a side panel), then right (hide it). text.secondary; the
    icon button under it carries the state (game_rightpaneltoggle)."""
    n = 16 * s
    cells = []
    for left in (True, False):
        img = new(n, n)
        glyph_chevron_side(img, n / 2, n / 2, 4 * s, 1.6 * s, 'text.secondary', left)
        cells.append(img)
    return sheet(cells)


# an empty sack, mouth open: 'nothing here'. 16 x 16 pixels, each 2 x 2 units. . clear, k outline, m shade, s cloth,
# h light, i the dark inside
EMPTY_ART = (
    '................',
    '....kk....kk....',
    '...khhkkkkhhk...',
    '....khiiiishk...',
    '.....kiiiik.....',
    '....kmmmmmmk....',
    '.....khsssk.....',
    '....khssssmk....',
    '...khsssssmmk...',
    '..khhssssssmmk..',
    '..khsssssssmmk..',
    '..khssssssmmmk..',
    '..ksssssssmmmk..',
    '...kmssssmmmk...',
    '....kkkkkkkk....',
    '................',
)
# windows with their own glyph (emptystate.lua, opts.icon): empty_<name>.png, same inks, plus g (gold) for a coin
EMPTY_NAMED = {
    'guild': (          # a banner on its pole
        '................', '..kk........kk..', '..khkkkkkkkkhk..', '..kksssssssskk..', '...ksshhhhsmk...',
        '...kshhiihhmk...', '...kshiiiihmk...', '...kshhiihhmk...', '...ksshhhhsmk...', '...kssshhsmmk...',
        '...kssssssmmk...', '...ksskkkkmmk...', '...ksk....kmk...', '...kk......kk...', '................',
        '................'),
    'market': (         # a balance with two pans
        '................', '.......kk.......', '......khhk......', '..kkkkkhhkkkkk..', '.khhhhhhhhhhhhk.',
        '..kskkkhhkkksk..', '..ksk.khhk.ksk..', '.ks.sk.hh.ks.sk.', '.ks.sk.hh.ks.sk.', 'kggggk.hh.kggggk',
        '.kggk..hh..kggk.', '..kk...hh...kk..', '......khhk......', '....kksssskk....', '....kkkkkkkk....',
        '................'),
    'orb_exchange': (   # an orb and the two arrows of a trade
        '................', '.....kkkkkk.....', '.........khk....', '....kkkkkkhhk...', '....khhhhhhhhk..',
        '....kkkkkkhhk...', '......kkkkkk....', '.....khhsssk....', '.....khssssk....', '....kkkkkkkk....',
        '...khhkkkkkk....', '..khhhhhhhhk....', '...khhkkkkkk....', '....khk.........', '................',
        '................'),
    'supply_stash': (   # an open chest, nothing in it
        '................', '..kkkkkkkkkkkk..', '..khhhhhhhhhhk..', '..kssssssssssk..', '..kkkkkkkkkkkk..',
        '...kiiiiiiiik...', '...kiiiiiiiik...', '..kkkkkkkkkkkk..', '..khhhhggshhhk..', '..kssssggssmsk..',
        '..kssssssssmmk..', '..kssssssssmmk..', '..kkkkkkkkkkkk..', '................', '................',
        '................'),
    'loot_splitter': (  # one coin over two empty hands of a split
        '................', '......kkkk......', '.....kggggk.....', '.....kggggk.....',
        '......kkkk......', '.......hh.......', '.....hhhhhh.....', '.....h....h.....',
        '....hhh..hhh....', '.....h....h.....', '....kk....kk....', '...khhk..khhk...',
        '..khsssk.khsssk.', '..kssmmk.kssmmk.', '...kkkk...kkkk..', '................'),
    'nemesis': (        # a skull, eyes out
        '................', '.....kkkkkk.....', '...kkhhhhhhkk...', '..khhhhhhhhssk..', '..khhhhhhhhssk..',
        '..khiikhhkiisk..', '..khiikhhkiisk..', '..khhhhkkhhhsk..', '...khhhkkhhsk...', '....kkhhhhkk....',
        '....khkhkhsk....', '....kkkkkkkk....', '................', '................', '................',
        '................'),
    'death_recap': (    # a gravestone
        '................', '.....kkkkkk.....', '....khhhhhsk....', '...khhhhhhssk...', '...khhhiihssk...',
        '...khiiiiissk...', '...khhhiihssk...', '...khhhiihssk...', '...khhhhhhssk...', '...khhhhhhssk...',
        '...khhhhhhssk...', '..kkkkkkkkkkkk..', '.kmmmmmmmmmmmmk.', '.kkkkkkkkkkkkkk.', '................',
        '................'),
    'chronicle': (      # an open book, blank pages
        '................', '................', '..kkkk....kkkk..', '.khhhhkkkkhhhhk.',
        '.khhhhhkkhhhhhk.', '.khmmmhkkhmmmhk.', '.khhhhhkkhhhhhk.', '.khmmmhkkhmmmhk.',
        '.khhhhhkkhhhhhk.', '.khmmhhkkhmmhhk.', '.khhhhhkkhhhhhk.', '.kskkhhkkhhkksk.',
        '.kssskkkkkksssk.', '..kkk..kk..kkk..', '................', '................'),
}
EMPTY_INK = {'k': 'border.outer', 'i': 'surface.inset', 'm': 'border.strong', 's': 'text.muted', 'h': 'text.secondary',
             'g': 'warning'}


def empty_glyph(s, art=EMPTY_ART):
    n = 32 * s
    img = new(n, n)
    for y, line in enumerate(art):
        for x, c in enumerate(line):
            if c in EMPTY_INK:
                for dy in range(2 * s):
                    for dx in range(2 * s):
                        img.putpixel((x * 2 * s + dx, y * 2 * s + dy), rgba(EMPTY_INK[c]))
    return img


def pieces(s):
    """name -> image at scale s."""
    p = {}
    g, gm = WINDOW_GEOM['window'], WINDOW_GEOM['window_mobile']
    p['window'] = window(s, 28, g['w'], g['h'])
    p['window_mobile'] = window(s, 36, gm['w'], gm['h'])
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
    p['chevron_side'] = chevron_side(s)
    p['empty'] = empty_glyph(s)
    for k, art in EMPTY_NAMED.items():
        p['empty_' + k] = empty_glyph(s, art)
    p.update(plain_extras(s))
    return p


def all_images():
    """Every piece the generator owns: the live set (DEFAULT_VARIANT) in kit/ and kit/x2/."""
    out = {}
    for name, img in set_pieces(DEFAULT_VARIANT, 1).items():
        out[name + '.png'] = img
    for name, img in set_pieces(DEFAULT_VARIANT, 2).items():
        out['x2/' + name + '.png'] = img
    return out


# ====================================================================== identity: Forja de Brasas (the live look)
# Owner 2026-12-07: direction A "Forja de Brasas", made much stronger, is the live look. TOKENS hold its values.
# 'plain' is the look of before (VARIANT_TOKENS['plain']): it stays drawable to roll back (DEFAULT_VARIANT = 'plain'
# and the token values of that list). Both sets have the same piece names, sizes and borders, so chaos_kit.otui fits
# either. The window body stays calm (a texture under 6 L*, test held); all weight is on the frame and the header:
# a 6 px frame of blackened iron with a two-tone bevel, forged corner blocks (the close X sits in the socket of the
# right one), a hammered title plate with angled ends, an ember seam under it, rivets along the frame.
# Ornament never sits under text: the plate's text rows are flat, the riveted strips lie on the frame only.
VARIANT_NAMES = ['plain', 'forge']
DEFAULT_VARIANT = 'forge'
VARIANT_TITLES = {'plain': 'Plano', 'forge': 'Forja de Brasas'}

# token values of the look of before (every other token is shared); the doc table holds them
VARIANT_TOKENS = {
    'plain': [
        ('surface.base', '#131117'), ('surface.title', '#1a171f'), ('surface.inset', '#0c0b0f'),
        ('surface.raised', '#221e28'), ('surface.raisedHover', '#2c2733'), ('surface.raisedPressed', '#18151c'),
        ('surface.selected', '#2a1d14'), ('surface.tooltip', '#0f0d12'), ('surface.disabled', '#18161b'),
        ('border.outer', '#050406'), ('border.subtle', '#2b2731'), ('border.strong', '#433c4a'),
        ('border.disabled', '#24212a'), ('highlight', '#2f2a36'),
        ('text.primary', '#ece5d8'), ('text.secondary', '#aaa192'), ('text.muted', '#8a8176'),
        ('text.disabled', '#5a534b'), ('text.onAccent', '#1c1208'),
        ('accent', '#e58a3a'), ('accent.hover', '#f4a35c'), ('accent.pressed', '#b86a26'), ('accent.edge', '#8a4a16'),
    ],
}

# shades inside the forge pieces (derived here, never in a style); the default set's derived hexes are mapped too
FORGE_SHADES = {
    'k': '#060504', 'iron_dk': '#211b16', 'iron': '#3d332b', 'iron_lt': '#5f4f40', 'iron_hi': '#937c64',
    'rivet': '#d6bd98', 'ember_dk': '#6a260a', 'ember': '#cc5a1a', 'ember_hi': '#f68c38', 'molten': '#ffc66e',
    'recess': '#0b0907', 'bronze_dk': '#3d2c17', 'bronze': '#7a5a30', 'bronze_hi': '#a8834a',
    '#57505f': '#62564a', '#5c5466': '#685b4d', '#08070a': '#070605', '#fbbf80': '#ffc68a', '#3a3442': '#3e352c',
    '#bb4836': '#bc4a32', '#cc5444': '#cc5640',
}
VARIANT_SHADES = {'plain': {}, 'forge': FORGE_SHADES}
GRAIN_AMP = 4     # hammered texture of the window body, 8-bit levels (gen_ui_kit_test.py holds the L* bound)
FRAME = 6         # forge frame width (1x)

# window geometry (1x), shared by both sets: piece size, 9-slice borders, the close socket, the title offset.
# chaos_kit.otui ChaosKitWindow uses these numbers (the test holds them); x = the close X size of the style.
WINDOW_GEOM = {
    'window': dict(x=24, blk=33, lr=41, top=34, bot=22, w=98, h=72, text=(45, 11)),
    'window_mobile': dict(x=32, blk=41, lr=49, top=42, bot=22, w=114, h=80, text=(53, 14)),
}
PADDING = {'window': (43, 12), 'window_mobile': (51, 12)}   # (top, sides) of ChaosKitWindow
CARD_BORDER = 6
PLAQUE_END = 18
PLAQUE_H = {'plaque': 64, 'plaque_mobile': 76}            # the monster bar card (52 / 64) plus 6 above and below
PORTRAIT = {'portrait_ring': 56, 'portrait_ring_mobile': 72}
ORB = 76
# ornament pieces laid over a window by its style children (image-repeated): name, 1x size
ORNAMENTS = [
    ('surface_grain', 64, 64),      # the window body's hammered texture (under the content, never under the title)
    ('ornament_band', 48, 6),       # the plate's foot and the ember seam, between the corner blocks
    ('ornament_edge_t', 48, 6),     # riveted frame strips: top, bottom, left, right (lit top left)
    ('ornament_edge_b', 48, 6),
    ('ornament_edge_l', 6, 48),
    ('ornament_edge_r', 6, 48),
]
GLYPH_PIECES = ('close', 'close_mobile', 'checkbox', 'checkbox_mobile', 'chevron', 'chevron_side')
SOFT_PIECES = GLYPH_PIECES + ('slot_rarity',)    # soft alpha allowed (antialiased glyphs, the rarity glow)


class variant:
    """with variant(name): the token table T (and the derived shades) of that set while drawing."""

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


CUR = DEFAULT_VARIANT


def variant_table(name):
    t = dict(TOKENS)
    t.update(dict(VARIANT_TOKENS.get(name, [])))
    t.update(VARIANT_SHADES[name])
    return t


def variant_token_list(name):
    over = dict(VARIANT_TOKENS.get(name, []))
    return [(k, over.get(k, v)) for k, v in TOKENS]


# ---------------------------------------------------------------------- raster helpers of the forge set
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


def hammered(x, y, px, py):
    """-1..1: dents of a hammered plate, seamless on px x py."""
    n = 0.55 * pnoise(x, y, px, py, 7, 5, 11) + 0.30 * pnoise(x, y, px, py, 3, 3, 12) + 0.15 * pnoise(x, y, px, py, 1, 1, 13)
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


def mirror(cell, fx, fy):
    out = cell
    if fx:
        out = out.transpose(Image.FLIP_LEFT_RIGHT)
    if fy:
        out = out.transpose(Image.FLIP_TOP_BOTTOM)
    return out


def up2(img):
    return img.resize((img.width * 2, img.height * 2), Image.NEAREST)


def _shape_shade(img, inside, light, mid, dark, outline, noise_seed=None, amp=10):
    """Fill the pixel set `inside` with a bevel: light where the outside is up or left, dark where it is down or right,
    an outline ring round it; the middle hammered by noise when noise_seed is given."""
    for (x, y) in inside:
        if ((x, y - 1) not in inside or (x - 1, y) not in inside or (x, y + 1) not in inside
                or (x + 1, y) not in inside):
            continue
        if (x, y - 2) not in inside or (x - 2, y) not in inside:
            col = light
        elif (x, y + 2) not in inside or (x + 2, y) not in inside:
            col = dark
        else:
            col = mid
            if noise_seed is not None:
                col = shade(mid, int(round((_hash(x, y, noise_seed) - 0.5) * amp)))
        put(img, x, y, col)
    for (x, y) in inside:
        if ((x, y - 1) not in inside or (x - 1, y) not in inside or (x, y + 1) not in inside
                or (x + 1, y) not in inside):
            put(img, x, y, outline)


def _rivet(img, cx, cy, big=False):
    """A domed rivet head: lit top left, shadow bottom right (5 x 5 when big, else 3 x 3)."""
    sh = FORGE_SHADES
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


def _frame_rows(light):
    """The 6 frame rows from the outside in: the lit side (top, left) or the shadow side (bottom, right)."""
    sh = FORGE_SHADES
    if light:
        return [sh['k'], sh['iron_hi'], sh['iron_lt'], sh['iron_lt'], sh['iron'], sh['k']]
    return [sh['k'], sh['iron_lt'], sh['iron'], sh['iron'], sh['iron_dk'], sh['k']]


def _plate_rows(top):
    """Row -> colour of the title plate and the ember seam (rows FRAME .. top - 1), the same along x."""
    sh = FORGE_SHADES
    pb = top - 4
    rows = {FRAME: sh['recess'], FRAME + 1: mix(sh['iron_lt'], sh['iron_hi'], 0.5), FRAME + 2: sh['iron_lt'],
            pb - 1: sh['iron_dk'], pb: sh['k'],
            top - 3: sh['bronze'], top - 2: sh['bronze_hi'], top - 1: sh['bronze_dk']}
    for y in range(FRAME + 3, pb - 1):
        rows[y] = rgba('surface.title')
    return rows


def _plate_x0(g, y):
    """First x of the title plate on row y (its left end, angled at the top and the bottom)."""
    pb = g['top'] - 4
    return g['blk'] + 3 + max(0, 4 - (y - FRAME - 1), 4 - (pb - y))


def _block(g, socket):
    """A forged corner block (top left; the top right is its mirror) with its arm along the top frame. With socket:
    the well the close X sits in (the X of the style: x px, 4 px in from the top and the right edge)."""
    sh = FORGE_SHADES
    B, LR, X = g['blk'], g['lr'], g['x']
    img = new(LR, g['top'])
    ins = set()
    for y in range(B):
        for x in range(B):
            if x + y >= 3:
                ins.add((x, y))
    for x in range(B, LR - 1):     # the arm: a tapered bar on the top frame
        for y in range(0, 8 - (x - B) // 2):
            ins.add((x, y))
    _shape_shade(img, ins, sh['iron_hi'], sh['iron_lt'], sh['iron_dk'], sh['k'], 91, 14)
    if socket:
        # well under the X: X spans [B - X - 4 .. B - 4) once mirrored, i.e. here [4 .. 4 + X) from the left
        x0, y0, x1, y1 = 2, 2, X + 6, X + 6
        for y in range(y0, y1):
            for x in range(x0, x1):
                put(img, x, y, sh['recess'])
        for x in range(x0, x1):
            put(img, x, y0, sh['k'])
            put(img, x, y1 - 1, sh['iron_hi'] if x > x0 else sh['iron'])
        for y in range(y0, y1):
            put(img, x0, y, sh['k'])
            put(img, x1 - 1, y, sh['iron_lt'])
        # bronze glint in the well's lower lip
        for x in range(x0 + 2, x1 - 1):
            put(img, x, y1 - 2, sh['bronze_dk'])
        _rivet(img, x1 + (B - x1) // 2, B // 2 + 6)
        _rivet(img, x1 + (B - x1) // 2, 6)
    else:
        # a recessed panel, a big domed boss and a ring of small rivets
        p0, p1 = 6, B - 6
        for y in range(p0, p1):
            for x in range(p0, p1):
                put(img, x, y, shade(sh['iron_dk'], int((_hash(x, y, 93) - 0.5) * 8)))
        for i in range(p0, p1):
            put(img, i, p0, sh['k'])
            put(img, p0, i, sh['k'])
            put(img, i, p1 - 1, sh['iron'])
            put(img, p1 - 1, i, sh['iron'])
        c = B // 2
        for x in range(p0 + 1, p1 - 1):   # bronze seam across the panel
            put(img, x, c + 5, sh['bronze_dk'])
        cx = cy = c
        boss = {(cx + dx, cy + dy) for dx in range(-4, 5) for dy in range(-4, 5) if dx * dx + dy * dy <= 18}
        _shape_shade(img, boss, sh['rivet'], sh['iron_lt'], sh['iron_dk'], sh['k'])
        put(img, cx - 2, cy - 2, sh['molten'])
        put(img, cx - 1, cy - 2, sh['rivet'])
        put(img, cx - 2, cy - 1, sh['rivet'])
        for (rx, ry) in ((3, 3), (B - 4, 3), (3, B - 4), (B - 4, B - 4)):
            _rivet(img, rx, ry)
    # the arm's rivet and the bronze joints of block and frame
    _rivet(img, B + 2, 3)
    for y in range(FRAME, g['top']):
        put(img, B, y, sh['bronze_dk'] if y < g['top'] - 3 else sh['bronze_hi'])
    for x in range(1, FRAME - 1):
        put(img, x, B, sh['bronze'])
    return img


def _bottom_bracket(g):
    """The bracket of a bottom left corner (lr x bot, the bottom right is its mirror)."""
    sh = FORGE_SHADES
    LR, BOT = g['lr'], g['bot']
    img = new(LR, BOT)
    ins = set()
    for y in range(BOT):
        for x in range(LR):
            yy = BOT - 1 - y      # distance from the bottom edge
            vert = x < 8 and y >= (8 - x if x > 5 else 0) - 0
            horz = yy < 8 and x < 30 - max(0, yy - 5) * 2
            boss = x < 12 and yy < 12 and x + (11 - yy) <= 19
            if vert or horz or boss:
                ins.add((x, y))
    _shape_shade(img, ins, sh['iron_hi'], sh['iron_lt'], sh['iron_dk'], sh['k'], 95, 14)
    _rivet(img, 5, BOT - 6, big=True)
    _rivet(img, 3, 3)
    _rivet(img, 24, BOT - 4)
    for x in range(1, FRAME - 1):
        put(img, x, 0, sh['bronze'])
    for y in range(BOT - FRAME + 1, BOT - 1):
        put(img, 30, y, sh['bronze'])
    return img


def forge_window(key):
    """A forge window piece (1x). Edges and body are one colour along the axis the engine stretches; everything that
    varies (corner blocks, plate ends, brackets) sits in the corners of the 9-slice."""
    sh = FORGE_SHADES
    g = WINDOW_GEOM[key]
    W, H, LR, TOP, BOT = g['w'], g['h'], g['lr'], g['top'], g['bot']
    img = Image.new('RGBA', (W, H), rgba('surface.base'))
    light, dark = _frame_rows(True), _frame_rows(False)
    for y in range(H):
        for x in range(W):
            dt, dl, db, dr = y, x, H - 1 - y, W - 1 - x
            d = min(dt, dl, db, dr)
            if d >= FRAME:
                continue
            lit = min(dt, dl) <= min(db, dr)
            if dt == d and dr == d:
                lit = dt < dr or (x - (W - FRAME)) < (FRAME - 1 - y)
            if db == d and dl == d:
                lit = dl < db
            put(img, x, y, (light if lit else dark)[d])
    rows = _plate_rows(TOP)
    for y in range(FRAME, TOP):
        for x in range(FRAME, W - FRAME):
            put(img, x, y, sh['recess'])
    for y in range(FRAME, TOP):
        col = rows[y]
        if y < TOP - 3:
            if y == FRAME:
                continue
            x0 = _plate_x0(g, y)
            for x in range(x0, W - x0):
                put(img, x, y, col)
            if FRAME + 1 < y < TOP - 4:
                put(img, x0, y, sh['iron_hi'])
                put(img, W - 1 - x0, y, sh['iron_dk'])
            put(img, x0 - 1, y, sh['k'])
            put(img, W - x0, y, sh['k'])
        else:
            for x in range(g['blk'], W - g['blk']):
                put(img, x, y, col)
    tl = _block(g, False)
    tr = mirror(_block(g, True), True, False)
    img.alpha_composite(tl, (0, 0))
    img.alpha_composite(tr, (W - LR, 0))
    bl = _bottom_bracket(g)
    img.alpha_composite(bl, (0, H - BOT))
    img.alpha_composite(mirror(bl, True, False), (W - LR, H - BOT))
    return img


def edge_strip(side):
    """A riveted frame strip of 6 px (48 long, tiled by image-repeated) over the window frame: hammered, a big rivet."""
    sh = FORGE_SHADES
    L = 48
    rows = _frame_rows(side in ('t', 'l'))
    horizontal = side in ('t', 'b')
    img = new(L, FRAME) if horizontal else new(FRAME, L)
    for i in range(L):
        n = hammered(i, side == 'b' or side == 'r', L, 2)
        for j in range(FRAME):
            col = rows[j]
            if 1 <= j <= 4:
                col = shade(col, int(round(n * 9)))
            jj = j if side in ('t', 'l') else FRAME - 1 - j
            if horizontal:
                put(img, i, jj, col)
            else:
                put(img, jj, i, col)
    c = L // 2
    if horizontal:
        _rivet(img, c, 3 if side == 't' else 2, big=True)
    else:
        _rivet(img, 3 if side == 'l' else 2, c, big=True)
    return img


def band_tile():
    """The plate's foot and the seam (rows top - 6 .. top - 1 of a window), tiled between the corner blocks: hammer
    dents on the plate's last rows (under any text) and the bronze seam."""
    sh = FORGE_SHADES
    rows = _plate_rows(WINDOW_GEOM['window']['top'])
    top = WINDOW_GEOM['window']['top']
    img = new(48, 6)
    for j in range(6):
        y = top - 6 + j
        for x in range(48):
            put(img, x, j, rows[y])
    for x in range(48):
        n = hammered(x, 0, 48, 1)
        put(img, x, 0, shade(rows[top - 6], int(round(n * 8))))
        put(img, x, 1, shade(rows[top - 5], int(round(n * 10))))
        heat = pnoise(x, 0, 48, 1, 7, 1, 63)
        put(img, x, 3, mix(sh['bronze_dk'], sh['bronze'], 0.25 + 0.75 * heat))
        put(img, x, 4, mix(sh['bronze'], sh['bronze_hi'], heat))
        put(img, x, 5, mix(sh['k'], sh['bronze'], 0.35 + 0.5 * heat))
    return img


def grain_tile():
    """64 x 64 of the window body, hammered, seamless: laid over the body with image-repeated."""
    img = Image.new('RGBA', (64, 64), rgba('surface.base'))
    for y in range(64):
        for x in range(64):
            img.putpixel((x, y), shade('surface.base', int(round(hammered(x, y, 64, 64) * GRAIN_AMP))))
    return img


def forge_card(hover=False):
    """The card (16 x 16, 9-slice border 6): forged rim, two-tone, a rivet in each corner; hover: a bronze underline."""
    sh = FORGE_SHADES
    n = 16
    img = Image.new('RGBA', (n, n), rgba('surface.raisedHover' if hover else 'surface.raised'))
    for y in range(n):
        for x in range(n):
            d = min(x, y, n - 1 - x, n - 1 - y)
            lit = min(x, y) <= min(n - 1 - x, n - 1 - y)
            if d == 0:
                put(img, x, y, sh['k'])
            elif d == 1:
                put(img, x, y, sh['iron_lt'] if lit else sh['iron_dk'])
            elif d == 2 and lit:
                put(img, x, y, 'highlight')
    for (x, y) in ((0, 0), (n - 1, 0), (0, n - 1), (n - 1, n - 1)):
        put(img, x, y, CLEAR)
    _rivet(img, 3, 3)
    _rivet(img, n - 4, 3)
    if hover:
        _rivet(img, 3, n - 6)
        _rivet(img, n - 4, n - 6)
        for x in range(2, n - 2):
            put(img, x, n - 4, sh['bronze_hi'])
            put(img, x, n - 3, sh['bronze_hi'])
            put(img, x, n - 2, sh['bronze'])
    else:
        _rivet(img, 3, n - 4)
        _rivet(img, n - 4, n - 4)
    return img


def tooltip_variant():
    sh = FORGE_SHADES
    img = tooltip(1)
    w, h = img.size
    for y in range(h):
        for x in range(w):
            if min(x, y, w - 1 - x, h - 1 - y) == 1 and img.getpixel((x, y))[3]:
                put(img, x, y, sh['iron_lt'] if min(x, y) <= min(w - 1 - x, h - 1 - y) else sh['iron'])
    for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
        put(img, x, y, sh['rivet'])
    return img


def toast_variant():
    sh = FORGE_SHADES
    out = []
    for k in ('info', 'success', 'warning', 'danger'):
        img = toast(1, k)
        w, h = img.size
        for y in range(h):
            for x in range(w):
                if min(x, y, w - 1 - x, h - 1 - y) == 1 and img.getpixel((x, y))[3]:
                    put(img, x, y, sh['iron_lt'] if min(x, y) <= min(w - 1 - x, h - 1 - y) else sh['iron'])
        col = rgba(k)
        for y in range(2, 22):
            put(img, 2, y, shade(col, 40))
            put(img, 4, y, shade(col, -50))
        for x, y in ((w - 3, 2), (w - 3, h - 3)):
            put(img, x, y, sh['rivet'])
        out.append(img)
    return sheet(out)


def button_variant(kind, state):
    """Forge buttons: primary a hot iron slab with a molten edge, secondary a dark iron slab with corner rivets."""
    sh = FORGE_SHADES
    img = button(1, kind, state)
    n = 24
    if state == 'disabled':
        return img
    fill = img.getpixel((12, 12))
    for x in range(1, n - 1):        # forged outline outside the edge ring
        put(img, x, 0, sh['k'])
        put(img, x, n - 1, sh['k'])
    for y in range(1, n - 1):
        put(img, 0, y, sh['k'])
        put(img, n - 1, y, sh['k'])
    if kind == 'primary':
        hot = state == 'hover'
        top = sh['molten'] if state != 'pressed' else sh['k']
        for x in range(2, n - 2):
            put(img, x, 2, top)
            put(img, x, n - 3, sh['ember'] if not hot else sh['ember_hi'])
        for y in range(3, n - 3):
            put(img, 2, y, sh['ember_hi'] if not hot else sh['molten'])
            put(img, n - 3, y, sh['ember'] if not hot else sh['ember_hi'])
        return img
    for x in range(2, n - 2):
        if state != 'pressed':
            put(img, x, 2, shade(fill, 16))
        put(img, x, n - 3, shade(fill, -12))
    if kind == 'secondary':
        for x, y in ((2, 2), (n - 3, 2), (2, n - 3), (n - 3, n - 3)):
            put(img, x, y, sh['rivet'] if state != 'pressed' else sh['iron_hi'])
        if state == 'hover':
            for x in range(3, n - 3):
                put(img, x, n - 3, sh['bronze'])
    return img


def tab_variant(state):
    """Forge tabs: the checked one a warm iron slab with a bone line, hover a dark slab with bronze at its foot."""
    sh = FORGE_SHADES
    img = tab(1, state)
    w, h = img.size
    for x in range(w):
        put(img, x, h - 1, sh['iron_dk'])
    if state == 'checked':
        img = new(w, h)
        cham_fill(img, 0, 0, w, h, rgba(sh['k']), 1)
        cham_fill(img, 1, 1, w - 1, h, rgba('surface.active'), 1)
        for x in range(2, w - 2):
            put(img, x, 1, sh['iron_lt'])
        for x in range(1, w - 1):
            put(img, x, h - 3, 'text.primary')
            put(img, x, h - 2, 'text.primary')
        for x in range(w):
            put(img, x, h - 1, sh['bronze_dk'])
    elif state in ('hover', 'pressed', 'focus'):
        for x in range(1, w - 1):
            put(img, x, 0, sh['k'])
        for y in range(1, h - 1):
            put(img, 0, y, sh['k'])
            put(img, w - 1, y, sh['k'])
        for x in range(2, w - 2):
            put(img, x, 1, sh['iron'] if state != 'pressed' else sh['k'])
        if state == 'hover':
            for x in range(1, w - 1):
                put(img, x, h - 2, sh['bronze'])
    return img


def row_variant(state):
    sh = FORGE_SHADES
    img = row(1, state)
    if state == 'selected':
        for y in range(1, 23):
            put(img, 0, y, 'text.primary')
            put(img, 1, y, 'text.primary')
    return img


def slot_variant(state):
    """A forged inset: a two-tone iron rim with rivet heads at its corners, a shadowed well."""
    sh = FORGE_SHADES
    n = 36
    if state == 'disabled':
        return slot(1, state)
    rim_l = {'normal': sh['iron_lt'], 'hover': sh['iron_hi'], 'pressed': sh['iron'], 'focus': rgba('text.primary')}[state]
    rim_d = {'normal': sh['iron'], 'hover': sh['iron_lt'], 'pressed': sh['iron_dk'], 'focus': rgba('text.secondary')}[state]
    img = Image.new('RGBA', (n, n), rgba('surface.inset'))
    for y in range(n):
        for x in range(n):
            d = min(x, y, n - 1 - x, n - 1 - y)
            lit = min(x, y) <= min(n - 1 - x, n - 1 - y)
            if d == 0:
                put(img, x, y, sh['k'])
            elif d == 1:
                put(img, x, y, rim_l if lit else rim_d)
            elif d == 2:
                put(img, x, y, sh['k'] if lit else sh['iron_dk'])
    if state == 'pressed':
        for x in range(3, n - 3):
            put(img, x, 3, sh['k'])
    for (x, y) in ((1, 1), (n - 2, 1), (1, n - 2), (n - 2, n - 2)):
        put(img, x, y, sh['rivet'] if state != 'pressed' else sh['iron_hi'])
    for (x, y) in ((0, 0), (n - 1, 0), (0, n - 1), (n - 1, n - 1)):
        put(img, x, y, CLEAR)
    return img


def slot_rarity_variant():
    """The rarity rim (white, tinted by image-color): 2 px on the forged rim, square heads on the corners and a glow
    that fades into the well (soft alpha: the one piece besides the glyphs that has it)."""
    n = 36
    img = new(n, n)
    for y in range(n):
        for x in range(n):
            d = min(x, y, n - 1 - x, n - 1 - y)
            a = {1: 255, 2: 255, 3: 150, 4: 80, 5: 34}.get(d, 0)
            if a:
                img.putpixel((x, y), (255, 255, 255, a))
    for cx, cy in ((0, 0), (n - 4, 0), (0, n - 4), (n - 4, n - 4)):
        for x in range(cx, cx + 4):
            for y in range(cy, cy + 4):
                img.putpixel((x, y), (255, 255, 255, 255))
    return img


def forge_portrait(n):
    """The character plate's portrait in a forged iron ring: a square riveted plate with a round opening, an ember
    glow round the opening and four ember runes on the ring (opaque round the opening, so the square portrait
    reads round)."""
    sh = FORGE_SHADES
    img = new(n, n)
    c = (n - 1) / 2.0
    R = n / 2.0 - 5
    for y in range(n):
        for x in range(n):
            dx, dy = x - c, y - c
            d = (dx * dx + dy * dy) ** 0.5
            e = min(x, y, n - 1 - x, n - 1 - y)
            if d < R:
                continue
            if d < R + 1:
                col = sh['molten'] if dy > 0 else sh['ember_hi']
            elif d < R + 2:
                col = sh['ember'] if dy > -R * 0.3 else sh['ember_dk']
            elif d < R + 3:
                col = sh['k']
            elif d < R + 5:
                col = sh['iron_lt'] if (dx + dy) > 0 else sh['iron_dk']   # the opening's bevel, lit inside bottom right
            elif d < R + 6:
                col = sh['k']
            else:
                col = shade(sh['iron'], int(round(hammered(x, y, n, n) * 10)))
            if e == 0:
                col = sh['k']
            elif e == 1 and d >= R + 6:
                col = sh['iron_hi'] if min(x, y) <= min(n - 1 - x, n - 1 - y) else sh['iron_dk']
            put(img, x, y, col)
    for (x, y) in ((0, 0), (n - 1, 0), (0, n - 1), (n - 1, n - 1)):
        put(img, x, y, CLEAR)
    k = int(round(R + 3.5))
    ci = int(round(c))
    for (x, y, vx, vy) in ((ci, ci - k, 0, 1), (ci, ci + k, 0, 1), (ci - k, ci, 1, 0), (ci + k, ci, 1, 0)):
        for t in (-1, 0, 1):
            put(img, x + vy * t, y + vx * t, sh['ember_hi'] if t == 0 else sh['ember'])
    for (x, y) in ((4, 4), (n - 5, 4), (4, n - 5), (n - 5, n - 5)):
        _rivet(img, x, y, big=n >= 64)
    return img


def forge_orb(s):
    """The orb frame drawn over the orb's painted ring: a forged bezel with rivets and an ember line at the opening
    (the liquid of 50 at 76). Drawn at scale s (the style uses the 2x one, image-smooth)."""
    sh = FORGE_SHADES
    n = ORB * s
    img = new(n, n)
    c = (n - 1) / 2.0
    r_in = 24.5 * s
    r_out = 37.5 * s
    import math
    for y in range(n):
        for x in range(n):
            dx, dy = x - c, y - c
            d = (dx * dx + dy * dy) ** 0.5
            if d < r_in or d >= r_out:
                continue
            t = (d - r_in) / s
            if t < 1:
                col = sh['molten'] if dy > 0 else sh['ember_hi']
            elif t < 2:
                col = sh['ember_dk']
            elif t < 3:
                col = sh['k']
            elif d >= r_out - s:
                col = sh['k']
            elif d >= r_out - 2 * s:
                col = sh['iron_dk'] if (dx + dy) > 0 else sh['iron_hi']
            else:
                a = (-(dx + dy) / (d * 1.4142))                       # lit from the top left
                base = mix(sh['iron'], sh['iron_lt'], max(0.0, a)) if a > 0 else mix(sh['iron'], sh['iron_dk'], -a)
                col = shade(base, int(round(hammered(int(x / s), int(y / s), ORB, ORB) * 10)))
            put(img, x, y, col)
    rm = (r_in + 3 * s + r_out - 2 * s) / 2.0
    for i in range(8):
        ang = math.pi / 8 + i * math.pi / 4
        cx, cy = int(round(c + math.cos(ang) * rm)), int(round(c + math.sin(ang) * rm))
        if s == 1:
            _rivet(img, cx, cy)
        else:
            _rivet(img, cx, cy, big=True)
    return img


def forge_plaque(h):
    """The monster bar's plaque behind its card: a riveted iron plate with horned, spiked ends (3-slice along x,
    drawn at the widget's height so nothing stretches up and down)."""
    sh = FORGE_SHADES
    E = PLAQUE_END
    W = 2 * E + 8
    img = new(W, h)
    end = new(E, h)
    m = h // 2
    ins = set()
    pts_spike = [(0, m), (9, m - 7), (E, m - 7), (E, m + 7), (9, m + 7)]
    pts_top = [(1, 0), (6, 2), (E, 6), (E, 13), (10, 12), (6, 7)]
    pts_bot = [(x, h - 1 - y) for (x, y) in pts_top]
    for y in range(h):
        for x in range(E):
            px, py = x + 0.5, y + 0.5
            if (_inside(pts_spike, px, py) or _inside(pts_top, px, py) or _inside(pts_bot, px, py)
                    or (x >= 10 and 6 <= y < h - 6)):
                ins.add((x, y))
    _shape_shade(end, ins, sh['iron_hi'], sh['iron'], sh['iron_dk'], sh['k'], 97, 14)
    put(end, 1, 1, sh['molten'])
    put(end, 1, h - 2, sh['molten'])
    put(end, 1, m, sh['molten'])
    put(end, 2, m, sh['ember_hi'])
    _rivet(end, 13, m, big=True)
    _rivet(end, 13, 9)
    _rivet(end, 13, h - 10)
    img.alpha_composite(end, (0, 0))
    img.alpha_composite(mirror(end, True, False), (W - E, 0))
    for y in range(6, h - 6):
        for x in range(E, W - E):
            put(img, x, y, sh['iron_dk'])
    return img


def plain_extras(s):
    """The pieces the forge set adds, in the plain look (same names and sizes): the old card hover, the 1 px
    portrait rim, and clear ornaments (the otui lays them in either set)."""
    out = {}
    hov = box(16 * s, 16 * s, s, ['border.strong', 'surface.raisedHover'], c=1)
    hline(hov, s, 15 * s, 14 * s, 'accent', s)
    out['card_hover'] = hov
    for name, n in PORTRAIT.items():
        img = new(n * s, n * s)
        for i in range(n * s):
            for t in range(s):
                for (x, y) in ((i, t), (i, n * s - 1 - t), (t, i), (n * s - 1 - t, i)):
                    img.putpixel((x, y), rgba('border.strong'))
        out[name] = img
    out['orb_frame'] = new(ORB * s, ORB * s)
    for name, h in PLAQUE_H.items():
        out[name] = new((2 * PLAQUE_END + 8) * s, h * s)
    for name, w, h in ORNAMENTS:
        out[name] = new(w * s, h * s)
    return out


def forge_pieces(s):
    """name -> image of the forge set at scale s: the default pieces (same names, sizes and cells) forged, plus its
    ornament pieces. x2 is the 1x art doubled, but the glyphs and the orb frame are drawn at 2x."""
    with variant('forge'):
        if s == 2:
            one = forge_pieces(1)
            glyphs = pieces(2)
            out = {}
            for k, img in one.items():
                out[k] = glyphs[k] if k in GLYPH_PIECES else up2(img)
            out['orb_frame'] = forge_orb(2)
            return out
        p = pieces(1)
        p['window'] = forge_window('window')
        p['window_mobile'] = forge_window('window_mobile')
        p['card'] = forge_card(False)
        p['card_hover'] = forge_card(True)
        p['tooltip'] = tooltip_variant()
        p['toast'] = toast_variant()
        for k in ('primary', 'secondary', 'danger'):
            p['button_' + k] = sheet([button_variant(k, st) for st in STATES5])
        p['tab'] = sheet([tab_variant(st) for st in STATES5 + ['checked']])
        p['row'] = sheet([row_variant(st) for st in STATES5 + ['selected']])
        p['slot'] = sheet([slot_variant(st) for st in STATES5])
        p['slot_rarity'] = slot_rarity_variant()
        for name, n in PORTRAIT.items():
            p[name] = forge_portrait(n)
        p['orb_frame'] = forge_orb(1)
        for name, h in PLAQUE_H.items():
            p[name] = forge_plaque(h)
        p['surface_grain'] = grain_tile()
        p['ornament_band'] = band_tile()
        for side in 'tblr':
            p['ornament_edge_' + side] = edge_strip(side)
        return p


def set_pieces(name, s):
    """The pieces of a set at scale s."""
    if name == 'plain':
        with variant('plain'):
            return pieces(s)
    return forge_pieces(s)


def variant_pieces(name, s):
    return set_pieces(name, s)


def window_texture_lstar():
    """(token L*, lowest L*, highest L*) of the forge window body's texture tile."""
    with variant('forge'):
        img = grain_tile()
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
    """The pieces of the set being drawn."""
    return set_pieces(CUR, s)


def draw_window(img, P, x, y, w, h, mobile=False):
    """A kit window as ChaosKitWindow lays it: the 9-slice piece and its style children (the body texture, the
    plate's foot and seam, the riveted frame strips); returns the title offset of the style."""
    key = 'window_mobile' if mobile else 'window'
    g = WINDOW_GEOM[key]
    lr, top, bot = g['lr'], g['top'], g['bot']
    img.alpha_composite(nine(P[key], w, h, lr, top, lr, bot), (x, y))

    def lay(name, ax, ay, aw, ah):
        if aw > 0 and ah > 0:
            img.alpha_composite(tiled(P[name], aw, ah), (x + ax, y + ay))
    lay('surface_grain', 8, top, w - 16, h - top - 8)
    lay('ornament_band', lr, top - 6, w - 2 * lr, 6)
    lay('ornament_edge_t', lr, 0, w - 2 * lr, FRAME)
    lay('ornament_edge_b', lr, h - FRAME, w - 2 * lr, FRAME)
    lay('ornament_edge_l', 0, top, FRAME, h - top - bot)
    lay('ornament_edge_r', w - FRAME, top, FRAME, h - top - bot)
    return g['text']


def tiled(piece, w, h):
    """piece repeated over w x h from its top left (image-repeated)."""
    out = new(w, h)
    for yy in range(0, h, piece.height):
        for xx in range(0, w, piece.width):
            out.alpha_composite(piece.crop((0, 0, min(piece.width, w - xx), min(piece.height, h - yy))), (xx, yy))
    return out


def draw_card(img, P, x, y, w, h, hover=False):
    img.alpha_composite(nine(P['card_hover' if hover else 'card'], w, h, CARD_BORDER, CARD_BORDER, CARD_BORDER,
                             CARD_BORDER), (x, y))


def draw_card_corners(img, P, x, y, w, h):
    return


def draw_states_sheet(path):
    P1, P2 = kit_pieces(1), kit_pieces(2)
    W, H = 1280, 1310
    img = game_bg(W, H, 3)
    # a plain surface behind the grid so the states read
    tx0, ty0 = draw_window(img, P1, 16, 16, W - 32, H - 32)
    text(img, 16 + tx0, 16 + ty0, 'UI kit (%s): every component, every state (1x; right column 2x)' % VARIANT_TITLES[CUR],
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
    text(img, dx + dtx, dy + dty, 'Descartar item?', 'title', 'text.primary')
    img.alpha_composite(clip(P1['close'], 0, 24), (dx + 320 - 4 - 24, dy + 4))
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
    # forge pieces of the HUD: hub card and its hover, portrait ring, orb frame, monster bar plaque
    y += 24
    label(x0, y + 4, 'HUD pieces')
    draw_card(img, P1, x0 + 150, y - 4, 120, 40)
    text(img, x0 + 162, y - 4, 'Cartão do hub', 'body', 'text.primary', h=40)
    draw_card(img, P1, x0 + 280, y - 4, 120, 40, hover=True)
    text(img, x0 + 292, y - 4, 'Passe o mouse', 'body', 'text.primary', h=40)
    img.alpha_composite(P1['portrait_ring'], (x0 + 420, y - 12))
    img.alpha_composite(P2['orb_frame'].resize((76, 76), Image.LANCZOS), (x0 + 490, y - 22))
    pl = P1['plaque']
    img.alpha_composite(nine(pl, 300, pl.height, PLAQUE_END, 0, PLAQUE_END, 0), (x0 + 590, y - 18))
    draw_card(img, P1, x0 + 590 + 16, y - 12, 268, 52)
    text(img, x0 + 606, y - 6, 'Ashen Revenant', 'title', 'text.primary', 'center', 268)
    y += 64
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
    pad = 12
    top = PADDING['window_mobile' if mobile else 'window'][0] - pad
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
    text(img, wx + ttx, wy + tty, 'Inventário', 'display' if mobile else 'title', 'text.primary')
    cz = 32 if mobile else 24
    cl = clip(P['close_mobile'] if mobile else P['close'], 0, cz)
    img.alpha_composite(cl, (wx + ww - 4 - cz, wy + 4))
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
