#!/usr/bin/env python3
"""Tests of client/tools/gen_ui_kit.py, client_chaos_theme/chaos_kit.otui and docs/UI_DESIGN_SYSTEM.md.

  python3 -I client/tools/gen_ui_kit_test.py

- the pieces are the same on two runs, every x2 piece is twice its 1x piece, flat pieces have hard alpha
- every hex of chaos_kit.otui is a token; every image-source is a piece; every image-clip is a whole cell of
  its sheet; every image-border leaves a centre
- the colour table of the doc is TOKENS, word for word
- contrast (WCAG): primary text 7:1, secondary and muted text 4.5:1 on the surfaces, the button labels 4.5:1
- touch: every interactive component is at least 32 logical px on mobile
- kit_tokens.lua is what the generator writes and parses in LuaJIT and Lua 5.3 (when present)
- every font role names a font the overlay ships
- the HUD core of UI revamp batch 1 (BATCH1) uses tokens only: every hex of its .otui files and every hex string of its
  Lua files (tests aside) is a token value; BATCH1_ALLOWED names the exceptions with their reason
- identity variants (forge, reliquary, obsidian): piece names and sizes of the default set plus the ornaments, the
  contrast rules per variant, texture within 6 L*, window parts flat along the stretched axis, the doc variant table
"""
import importlib.util
import os
import re
import subprocess
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location('gen_ui_kit', os.path.join(HERE, 'gen_ui_kit.py'))
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)

OTUI = os.path.join(ROOT, 'client', 'overlay', 'modules', 'client_chaos_theme', 'chaos_kit.otui')
DOC = os.path.join(ROOT, 'docs', 'UI_DESIGN_SYSTEM.md')

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


def lum(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = lum(K.T[a]), lum(K.T[b])
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_pieces():
    a = K.all_images()
    b = K.all_images()
    check(sorted(a) == sorted(b), 'piece names differ between runs')
    for n in a:
        check(a[n].tobytes() == b[n].tobytes(), 'not deterministic: ' + n)
    for n, img in a.items():
        if n.startswith('x2/'):
            one = a[n[3:]]
            check(img.size == (one.width * 2, one.height * 2), 'x2 size of %s: %s vs %s' % (n, img.size, one.size))
    glyphs = set(K.SOFT_PIECES)
    for n, img in a.items():
        base = n.split('/')[-1][:-4]
        if base in glyphs:
            continue
        alphas = set(img.tobytes()[3::4])
        check(alphas <= {0, 255}, 'soft alpha in flat piece %s: %s' % (n, sorted(alphas)[:6]))


def parse_otui():
    """Blocks of chaos_kit.otui: style name -> list of (indent, key, value)."""
    styles = {}
    cur = None
    for raw in open(OTUI, encoding='utf-8'):
        line = raw.rstrip('\n')
        if not line.strip() or line.strip().startswith('//'):
            continue
        if not line.startswith(' '):
            cur = line.split('<')[0].strip()
            styles[cur] = []
            continue
        ind = len(line) - len(line.lstrip())
        if ':' in line:
            k, v = line.strip().split(':', 1)
            styles[cur].append((ind, k.strip(), v.strip()))
        else:
            styles[cur].append((ind, line.strip(), ''))
    return styles


def test_otui():
    text = open(OTUI, encoding='utf-8').read()
    values = {v.lower() for _, v in K.TOKENS}
    for h in re.findall(r'#[0-9a-fA-F]{6,8}\b', '\n'.join(l for l in text.splitlines() if not l.strip().startswith('//'))):
        check(h.lower() in values, 'chaos_kit.otui: %s is not a token' % h)
    imgs = K.pieces(1)
    styles = parse_otui()
    check(len(styles) >= 30, 'chaos_kit.otui has %d styles' % len(styles))
    for name, props in styles.items():
        check(name.startswith('ChaosKit'), 'style name %s does not start with ChaosKit' % name)
        src = None
        borders = {}
        for ind, k, v in props:
            if k == 'image-source':
                m = re.match(r'/images/chaos/kit/(\w+)$', v)
                check(m is not None, '%s: image-source %s is not a kit piece' % (name, v))
                if m:
                    check(m.group(1) in imgs, '%s: no piece %s' % (name, m.group(1)))
                    if ind == 2:
                        src = m.group(1)
            if k.startswith('image-border') and ind == 2:
                borders[k] = int(v)
        # clips: the cell grid of the piece the clip belongs to (the base piece, or the $mobile one)
        piece = src
        mobile_src = None
        block = ''
        clips = []   # (block, value)
        for ind, k, v in props:
            if ind == 2:
                block = k if k.startswith('$') else ''
                if k == 'image-clip':
                    clips.append(('', v))
                continue
            if block == '$mobile' and k == 'image-source':
                mobile_src = v.rsplit('/', 1)[1]
            if k == 'image-clip':
                clips.append((block, v))
        # the engine applies every matching state block in order: when $mobile swaps the sheet, each state block
        # that sets a clip needs a "$mobile <states>" twin after it, or the phone gets a desktop cell
        if mobile_src:
            blocks = [b for b, _ in clips]
            for b in blocks:
                if b.startswith('$') and not b.startswith('$mobile'):
                    check(('$mobile ' + b[1:]) in blocks, '%s: %s sets a clip but has no $mobile twin' % (name, b))
        for block, v in clips:
            p = mobile_src if (block.startswith('$mobile') and mobile_src) else piece
            if p is None:
                # a child style (ChaosKitToastInfo): the clip is on the parent's sheet
                parent = [s for s in styles if s != name and name.startswith(s)]
                p = next((v2.rsplit('/', 1)[1] for s2 in parent for i2, k2, v2 in styles[s2]
                          if k2 == 'image-source' and i2 == 2), None)
                if p is None:
                    continue
            img = imgs[p]
            x, y, w, h = (int(t) for t in v.split())
            check(x == 0 and w == img.width, '%s: clip %s not the full width of %s' % (name, v, p))
            check(y % h == 0 and y + h <= img.height, '%s: clip %s off the cells of %s (%dx%d)' % (name, v, p, img.width, img.height))
        if src:
            img = imgs[src]
            cell_h = img.height
            for ind, k, v in props:
                if k == 'image-clip' and ind == 2:
                    cell_h = int(v.split()[3])
            b = borders.get('image-border', 0)
            t = borders.get('image-border-top', b)
            bt = borders.get('image-border-bottom', b)
            le = borders.get('image-border-left', b)
            r = borders.get('image-border-right', b)
            if b or t or bt or le or r:
                check(t + bt < cell_h and le + r < img.width,
                      '%s: borders %s leave no centre in %s (%dx%d)' % (name, borders, src, img.width, cell_h))
    # the clipped sheets used by inheriting styles keep the parent's piece
    for need in ('ChaosKitWindow', 'ChaosKitDialog', 'ChaosKitCloseButton', 'ChaosKitButton', 'ChaosKitPrimaryButton',
                 'ChaosKitDangerButton', 'ChaosKitIconButton', 'ChaosKitTab', 'ChaosKitRow', 'ChaosKitSlot',
                 'ChaosKitSlotRarity', 'ChaosKitTooltip', 'ChaosKitToast', 'ChaosKitProgressBar', 'ChaosKitTextEdit',
                 'ChaosKitCheckBox', 'ChaosKitSlider', 'ChaosKitScrollBar', 'ChaosKitBadge', 'ChaosKitEmptyIcon',
                 'ChaosKitSeparator', 'ChaosKitScrim'):
        check(need in styles, 'chaos_kit.otui lacks ' + need)
    # the window's 9-slice borders and title offset are the generator's WINDOW_GEOM (base and $mobile)
    win = styles['ChaosKitWindow']
    for key, mob in (('window', False), ('window_mobile', True)):
        g = K.WINDOW_GEOM[key]
        want = {'image-border-left': str(g['lr']), 'image-border-right': str(g['lr']),
                'image-border-top': str(g['top']), 'image-border-bottom': str(g['bot']),
                'text-offset': '%d %d' % g['text']}
        got = {}
        block = ''
        for ind, k, v in win:
            if ind == 2:
                block = k if k.startswith('$') else ''
                if block:
                    continue
            if (block == '$mobile') == mob and k in want:
                got[k] = v
        for k, v in want.items():
            check(got.get(k) == v, 'ChaosKitWindow %s %s = %s, WINDOW_GEOM says %s' % (key, k, got.get(k), v))
        check(imgs[key].size == (g['w'], g['h']), '%s piece size %s' % (key, imgs[key].size))


def test_doc():
    check(os.path.exists(DOC), 'docs/UI_DESIGN_SYSTEM.md missing')
    if not os.path.exists(DOC):
        return
    rows = re.findall(r'^\|\s*`([a-zA-Z.]+)`\s*\|\s*`(#[0-9a-f]{6,8})`\s*\|', open(DOC, encoding='utf-8').read(), re.M)
    check(rows == [(k, v) for k, v in K.TOKENS], 'doc colour table differs from TOKENS:\n  doc %s\n  gen %s'
          % ([r for r in rows if r not in K.TOKENS][:5], [t for t in K.TOKENS if t not in rows][:5]))
    doc = open(DOC, encoding='utf-8').read()
    for n, d, m in K.SIZES:
        check(re.search(r'`%s`\s*\|\s*%d\s*\|\s*%d\s*\|' % (n, d, m), doc) is not None, 'doc size row of %s (%d / %d)' % (n, d, m))
    for role, f in K.FONT_ROLES:
        check(('`%s`' % f) in doc, 'doc names no font %s' % f)


def test_contrast():
    for fg in ('text.primary',):
        for bg in ('surface.base', 'surface.title', 'surface.inset', 'surface.raised', 'surface.raisedHover',
                   'surface.selected', 'surface.tooltip'):
            check(contrast(fg, bg) >= 7.0, '%s on %s %.2f < 7' % (fg, bg, contrast(fg, bg)))
    for fg in ('text.secondary', 'text.muted', 'danger.text', 'warning', 'info', 'success', 'accent'):
        for bg in ('surface.base', 'surface.inset', 'surface.tooltip', 'surface.title'):
            check(contrast(fg, bg) >= 4.5, '%s on %s %.2f < 4.5' % (fg, bg, contrast(fg, bg)))
    for fg, bg in (('text.onAccent', 'accent'), ('text.onAccent', 'accent.hover'), ('text.onAccent', 'accent.pressed'),
                   ('text.primary', 'danger'), ('text.primary', 'danger.hover'), ('text.primary', 'danger.pressed'),
                   ('text.onAccent', 'info'), ('text.onAccent', 'success')):
        check(contrast(fg, bg) >= 4.5, '%s on %s %.2f < 4.5' % (fg, bg, contrast(fg, bg)))
    for t in ('class.warrior', 'class.ranger', 'class.mystic', 'class.rogue', 'class.monk', 'class.necro',
              'class.templar', 'class.none', 'tint.chaos', 'tint.veiled', 'bar.shield') + tuple(
                  k for k, _ in K.TOKENS if k.startswith('element.')):
        for bg in ('surface.base', 'surface.inset', 'surface.tooltip'):
            check(contrast(t, bg) >= 4.5, '%s on %s %.2f < 4.5' % (t, bg, contrast(t, bg)))
    for r in ('rarity.common', 'rarity.uncommon', 'rarity.magic', 'rarity.rare', 'rarity.legendary', 'rarity.divine',
              'rarity.unique', 'rarity.set'):
        check(contrast(r, 'surface.tooltip') >= 4.5, '%s on the tooltip %.2f' % (r, contrast(r, 'surface.tooltip')))
    # chart fills (UI revamp batch 3): names and values are drawn over the bars, the bars stand off the well
    for t in (k for k, _ in K.TOKENS if k.startswith('chart.')):
        check(contrast('text.primary', t) >= 4.5, 'text.primary on %s %.2f < 4.5' % (t, contrast('text.primary', t)))
        check(contrast(t, 'surface.inset') >= 3.0, '%s on surface.inset %.2f < 3' % (t, contrast(t, 'surface.inset')))
    # disabled text must read as disabled: clearly under muted
    check(contrast('text.disabled', 'surface.base') < contrast('text.muted', 'surface.base') - 1.0, 'disabled vs muted')


def test_touch():
    sizes = {n: (d, m) for n, d, m in K.SIZES}
    for n in ('titleBar', 'button', 'iconButton', 'close', 'tab', 'row', 'slot', 'input'):
        check(sizes[n][1] >= 32, '%s is %d on mobile (< 32)' % (n, sizes[n][1]))
        check(sizes[n][0] >= 20, '%s is %d on desktop (< 20)' % (n, sizes[n][0]))
    styles = parse_otui()
    for name in ('ChaosKitButton', 'ChaosKitIconButton', 'ChaosKitCloseButton', 'ChaosKitTab', 'ChaosKitRow',
                 'ChaosKitSlot', 'ChaosKitTextEdit', 'ChaosKitCheckBox'):
        mob = False
        dims = []
        for ind, k, v in styles[name]:
            if ind == 2:
                mob = k == '$mobile'
            elif mob and k in ('size', 'height'):
                dims = [int(t) for t in v.split()]
        check(dims and min(dims) >= 32, '%s: $mobile size %s under 32' % (name, dims))


def test_lua_and_fonts():
    lua = K.lua_tokens()
    have = open(K.LUA_OUT, encoding='utf-8').read() if os.path.exists(K.LUA_OUT) else ''
    check(have == lua, 'kit_tokens.lua is stale (run gen_ui_kit.py)')
    for exe in ('luajit', 'lua5.3'):
        if testskip.which(exe):
            r = subprocess.run([exe, '-e', "local K = dofile(%r); assert(K.color('accent') == '%s'); "
                                "assert(K.size('slot', true) == 44); assert(rawget(_G, 'ChaosKit') == K)"
                                % (K.LUA_OUT, K.T['accent'])], capture_output=True, text=True)
            check(r.returncode == 0, '%s kit_tokens.lua: %s' % (exe, r.stderr.strip()))
    for role, name in K.FONT_ROLES:
        try:
            f = K.Font(name)
            check(f.measure('Inventário') > 0, 'font %s measures nothing' % name)
        except SystemExit as e:
            FAILS.append('font role %s: %s' % (role, e))


def rimmed(font_name):
    """True when the font sheet has a dark rim baked in (opaque near-black pixels): such a sheet tinted dark on a
    bright fill turns to mud (the primary button label of the first kit)."""
    f = K.Font(font_name)
    dark = 0
    data = f.tex.tobytes()
    for i in range(0, len(data), 4):
        if data[i + 3] >= 200 and data[i] + data[i + 1] + data[i + 2] < 60:
            dark += 1
    return dark > 0


def test_button_labels():
    roles = dict(K.FONT_ROLES)
    styles = parse_otui()
    for name in ('ChaosKitButton', 'ChaosKitPrimaryButton', 'ChaosKitDangerButton'):
        fonts = {}
        mob = False
        chain = [name] if name == 'ChaosKitButton' else ['ChaosKitButton', name]
        for st in chain:
            for ind, k, v in styles[st]:
                if ind == 2:
                    mob = k == '$mobile'
                    if k == 'font':
                        fonts['desktop'] = v
                elif mob and k == 'font':
                    fonts['mobile'] = v
        check(fonts.get('desktop') == roles['label'], '%s: label font %s, want %s' % (name, fonts.get('desktop'), roles['label']))
        check(fonts.get('mobile') == roles['labelMobile'], '%s: $mobile font %s, want %s' % (name, fonts.get('mobile'), roles['labelMobile']))
    for role in ('label', 'labelMobile'):
        check(not rimmed(roles[role]), 'button label font %s has a dark rim' % roles[role])
    # the old body font has the rim: this is what the test guards against
    check(rimmed(roles['body']), 'body font lost its rim: the rim test no longer tells anything')
    for fg, bg in (('text.onAccent', 'accent'), ('text.primary', 'danger'), ('text.primary', 'surface.raised')):
        check(contrast(fg, bg) >= 4.5, 'button label %s on %s %.2f < 4.5' % (fg, bg, contrast(fg, bg)))


# UI revamp batch 1 (docs/UI_REVAMP_AUDIT.md section 5): the HUD core on tokens only
BATCH1 = ('client_chaos_topbar', 'game_chaoshud', 'game_hotbar', 'game_shaderfx', 'game_buffbar', 'game_castbar',
          'game_energyshield', 'game_monsterbar', 'game_partyframes', 'game_chaosnotify', 'game_itemtooltip', 'game_chaosdock',
          'game_hudmove')
BATCH1_ALLOWED = {
    # the in-world name is read against a red creature body: a contrast reference, never drawn
    ('game_monsterbar/monsterbarstyle.lua', '#2a0c0a'),
}


def test_batch1_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay', 'modules')
    seen = 0
    for mod in BATCH1:
        folder = os.path.join(base, mod)
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if name.endswith('_test.lua') or not (name.endswith('.lua') or name.endswith('.otui')):
                continue
            with open(path, encoding='utf-8') as f:
                for n, line in enumerate(f, 1):
                    if name.endswith('.lua'):
                        found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
                    else:
                        found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
                    for h in found:
                        seen += 1
                        key = ('%s/%s' % (mod, name), h.lower())
                        check(h.lower() in values or key in BATCH1_ALLOWED,
                              '%s:%d colour %s is not a ChaosKit token value' % (key[0], n, h))
    check(seen > 50, 'batch 1 scan found only %d colours: the folders moved?' % seen)


def test_variants():
    """The live forge set and the plain rollback set: same piece names and sizes; contrast by the default rules in
    both; the forge body texture under 6 L* with text.primary at 7:1 on its lightest pixel; the stretched window
    parts flat (rows across the edge span, columns across the side span)."""
    check(K.DEFAULT_VARIANT in K.VARIANT_NAMES, 'DEFAULT_VARIANT %s unknown' % K.DEFAULT_VARIANT)
    sets = {v: {1: K.set_pieces(v, 1), 2: K.set_pieces(v, 2)} for v in K.VARIANT_NAMES}
    ref = sets[K.DEFAULT_VARIANT]
    for v, by in sets.items():
        for sc in (1, 2):
            check(set(by[sc]) == set(ref[sc]), '%s x%d names differ: %s' % (v, sc, sorted(set(by[sc]) ^ set(ref[sc]))[:6]))
            for n, img in by[sc].items():
                if n in ref[sc]:
                    check(img.size == ref[sc][n].size, '%s x%d %s size %s vs %s' % (v, sc, n, img.size, ref[sc][n].size))
                if n.split('/')[-1] not in K.SOFT_PIECES:
                    al = set(img.tobytes()[3::4])
                    check(al <= {0, 255}, '%s x%d soft alpha in %s' % (v, sc, n))
    for o, w, h in K.ORNAMENTS:
        check(ref[1][o].size == (w, h), 'ornament %s size %s' % (o, ref[1][o].size))
    for v in K.VARIANT_NAMES:
        before = len(FAILS)
        with K.variant(v):
            test_contrast()
        for i in range(before, len(FAILS)):
            FAILS[i] = '[%s] %s' % (v, FAILS[i])
    grain = sets['forge'][1]['surface_grain']
    light = max((grain.getpixel((x, y)) for y in range(grain.height) for x in range(grain.width)),
                key=lambda c: lum('#%02x%02x%02x' % c[:3]))
    lg = lum('#%02x%02x%02x' % light[:3])
    with K.variant('forge'):
        r = (lum(K.T['text.primary']) + 0.05) / (lg + 0.05)
    check(r >= 7.0, 'text.primary on the lightest grain %.2f < 7' % r)
    base, lo, hi = K.window_texture_lstar()
    check(max(base - lo, hi - base) <= 6.0, 'forge texture L* %.1f..%.1f around %.1f: over 6' % (lo, hi, base))
    for v in K.VARIANT_NAMES:
        for key, g in K.WINDOW_GEOM.items():
            img = sets[v][1][key]
            for y in range(img.height):
                row = [img.getpixel((x, y)) for x in range(g['lr'], img.width - g['lr'])]
                if len(set(row)) != 1:
                    check(False, '%s %s row %d not flat across the stretched top / bottom' % (v, key, y))
                    break
            for x in range(img.width):
                col = [img.getpixel((x, y)) for y in range(g['top'], img.height - g['bot'])]
                if len(set(col)) != 1:
                    check(False, '%s %s column %d not flat across the stretched sides' % (v, key, x))
                    break
    if os.path.exists(DOC):
        doc = open(DOC, encoding='utf-8').read()
        for v, rows in K.VARIANT_TOKENS.items():
            for k, val in rows:
                check(re.search(r'^\|\s*%s\s*\|\s*`%s`\s*\|\s*`%s`' % (v, re.escape(k), val), doc, re.M) is not None,
                      'doc rollback row %s %s %s' % (v, k, val))


# UI revamp batch 2 (inventory and character): the same rule for these files. The Loot Bag's Auto Seller files of
# game_pouches are batch 4 (loot) and stay out.
BATCH2 = {
    'game_bagpanel': None, 'game_stash': None, 'game_containertidy': None, 'game_loadouts': None,
    'game_spellbook': None, 'game_spellranks': None, 'game_spellsupports': None, 'game_chaosinfo': None,
    'game_pouches': ('pouches.otui', 'pouches.lua'),
}
BATCH2_ALLOWED = set()


def test_batch2_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay', 'modules')
    seen = 0
    for mod, only in sorted(BATCH2.items()):
        folder = os.path.join(base, mod)
        for name in sorted(os.listdir(folder)):
            if only is not None and name not in only:
                continue
            if name.endswith('_test.lua') or not (name.endswith('.lua') or name.endswith('.otui')):
                continue
            with open(os.path.join(folder, name), encoding='utf-8') as f:
                for n, line in enumerate(f, 1):
                    if name.endswith('.lua'):
                        found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
                    else:
                        found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
                    for h in found:
                        seen += 1
                        key = ('%s/%s' % (mod, name), h.lower())
                        check(h.lower() in values or key in BATCH2_ALLOWED,
                              '%s:%d colour %s is not a ChaosKit token value' % (key[0], n, h))
            if name.endswith('.otui'):
                text = open(os.path.join(folder, name), encoding='utf-8').read()
                # the kit's windows and controls, not the styles of before the revamp
                for old in ('ChaosMainWindow', 'ChaosButton', 'ChaosLabelDim', 'ChaosPanelDark', 'ChaosScrollBar',
                            'ChaosComboBox', 'ChaosTextEdit', 'ChaosTabButton', 'ChaosItemSlot', 'ChaosTitlePlate'):
                    check(not re.search(r'^\s*%s\b' % old, text, re.M) and ('< %s\n' % old) not in text,
                          '%s/%s still uses %s (UI revamp batch 2: kit styles only)' % (mod, name, old))
    check(seen > 80, 'batch 2 scan found only %d colours: the folders moved?' % seen)


# UI revamp batch 3 "Hunting loop" (docs/UI_REVAMP_AUDIT.md section 5): the combat windows (Hunt Tracker, DPS meter and
# Combat Log, Death Recap, Nemesis: one tab row, M7), Bestiary and its tracker, the Map Settings window (overlay, markers,
# minimap), the control strip, Trainer DPS, the Helper with its Support panel and Auto setup / rotation controls, and the
# Battle List rows (an overlay of the base data/styles file). Files relative to client/overlay. markermath.lua (party pin
# tints) and the minimap dots are on-map art, out of the kit.
BATCH3 = [
    'modules/game_hunt/hunt.otui', 'modules/game_hunt/hunt.lua', 'modules/game_hunt/huntmath.lua',
    'modules/game_dpsmeter/dpsmeter.otui', 'modules/game_dpsmeter/dpsmeter.lua', 'modules/game_dpsmeter/dpsmath.lua',
    'modules/game_deathrecap/deathrecap.otui', 'modules/game_deathrecap/deathrecap.lua',
    'modules/game_deathrecap/deathrecaplogic.lua',
    'modules/game_nemesis/nemesis.otui', 'modules/game_nemesis/nemesis.lua', 'modules/game_nemesis/nemesisview.lua',
    'modules/game_bestiary/bestiary.otui', 'modules/game_bestiary/tracker.otui', 'modules/game_bestiary/bestiary.lua',
    'modules/game_bestiary/bestiaryview.lua',
    'modules/game_mapoverlay/mapoverlay.otui', 'modules/game_mapoverlay/mapoverlay.lua',
    'modules/game_mapmarkers/mapmarkers.otui', 'modules/game_mapmarkers/mapmarkers.lua',
    'modules/game_trainerdps/trainerdps.otui', 'modules/game_trainerdps/trainerdps.lua',
    'modules/game_trainerdps/trainerdpslogic.lua',
    'modules/game_helper/styles/helper.otui', 'modules/game_helpersupport/supportspells.otui',
    'modules/game_helperrotation/autorotation_ui.lua', 'modules/game_helperrotation/autosetup_ui.lua',
    'data/styles/10-creaturebuttons.otui',
]
# a token value with an alpha byte: the HUD backs over the game view
BATCH3_ALLOWED = {('modules/game_mapoverlay/mapoverlay.otui', '#0c0a08cc'),
                  ('modules/game_mapoverlay/mapoverlay.otui', '#161310e6')}
OLD_STYLES = ('ChaosMainWindow', 'ChaosButton', 'ChaosLabelDim', 'ChaosPanelDark', 'ChaosScrollBar', 'ChaosComboBox',
              'ChaosTextEdit', 'ChaosTabButton', 'ChaosItemSlot', 'ChaosTitlePlate', 'ChaosLabel', 'ChaosCheckBox',
              'ChaosPanelHighlight', 'ChaosProgressBar', 'ChaosSeparator', 'ChaosBloodLabel', 'ChaosTitle')


def test_batch3_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH3:
        path = os.path.join(base, *rel.split('/'))
        check(os.path.isfile(path), 'batch 3 file %s is missing' % rel)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values or (rel, h.lower()) in BATCH3_ALLOWED,
                      '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        # the kit's windows and controls, not the styles of before the revamp (in .otui and in createWidget calls)
        for old in OLD_STYLES:
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 3: kit styles only)' % (rel, old))
    # one close control a window: the batch 3 windows lost their bottom Close buttons
    for rel in BATCH3:
        if rel.endswith('.otui'):
            text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    check(seen > 60, 'batch 3 scan found only %d colours: the files moved?' % seen)


# UI revamp batch 4 "Loot" (audit H3): the Loot window of game_lootfilter with its tabs (Filter, Alerts, Auto Loot, Auto
# Seller, Labels and beams, Loot Splitter) and the pages the other loot modules fill (game_autoloot, the Auto Seller of
# game_pouches, game_groundlabels, game_lootbeams, game_dropfeed). groundlabels.lua and lootbeams.lua draw on the map
# (label plates, beam colours): only their .otui and the settings code paths are held, through the .otui.
BATCH4 = [
    'modules/game_lootfilter/lootfilter.otui', 'modules/game_lootfilter/lootfilter.lua',
    'modules/game_autoloot/loot.otui', 'modules/game_autoloot/loot.lua',
    'modules/game_pouches/autoseller.otui', 'modules/game_pouches/autosellerview.lua',
    'modules/game_groundlabels/groundlabels.otui', 'modules/game_lootbeams/lootbeams.otui',
    'modules/game_dropfeed/dropfeed.otui', 'modules/game_dropfeed/dropfeed.lua',
]
# on-map art, not window chrome: the ground label plate (text, back, rim) and a token value with an alpha byte (the
# gone veil over a looted corpse row of the Loot tab)
BATCH4_ALLOWED = {('modules/game_groundlabels/groundlabels.otui', '#d8cfbf'),
                  ('modules/game_groundlabels/groundlabels.otui', '#0c0a0cd8'),
                  ('modules/game_groundlabels/groundlabels.otui', '#3a3230'),
                  ('modules/game_lootfilter/lootfilter.lua', '#0c0a08c8')}
# the windows batch 4 folded into the Loot window: their old window styles are gone
BATCH4_GONE = (('modules/game_pouches/autoseller.otui', 'AutoSellerWindow'),
               ('modules/game_groundlabels/groundlabels.otui', 'GroundLabelsWindow'),
               ('modules/game_lootbeams/lootbeams.otui', 'LootBeamsWindow'),
               ('modules/game_dropfeed/dropfeed.otui', 'ChaosDropFeedWindow'),
               ('modules/game_autoloot/loot.otui', 'MainWindow'))


def test_batch4_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH4:
        path = os.path.join(base, *rel.split('/'))
        check(os.path.isfile(path), 'batch 4 file %s is missing' % rel)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values or (rel, h.lower()) in BATCH4_ALLOWED,
                      '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES:
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 4: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel, style in BATCH4_GONE:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(not re.search(r'<\s*%s\s*$' % style, text, re.M) and not re.search(r'^%s\s*<' % style, text, re.M),
              '%s still defines or uses %s: it is a page of the Loot window now' % (rel, style))
    # one window: the Loot window has the kit X and the six tabs
    lf = open(os.path.join(base, 'modules', 'game_lootfilter', 'lootfilter.otui'), encoding='utf-8').read()
    check(lf.count('ChaosKitCloseButton') == 1, 'the Loot window has one kit X')
    for tab in ('filterTab', 'alertsTab', 'autolootTab', 'autosellTab', 'labelsTab', 'splitterTab'):
        check('id: %s' % tab in lf, 'the Loot window misses the tab %s' % tab)
    check(seen > 15, 'batch 4 scan found only %d colours: the files moved?' % seen)


# UI revamp batch 5 "Goals and rewards" (audit H1, H2): one Journal (game_goals) and one Rewards window (game_daily)
BATCH5 = [
    'modules/game_goals/goals.otui', 'modules/game_goals/goals.lua', 'modules/game_goals/mainquest.otui',
    'modules/game_goals/mainquest.lua', 'modules/game_goals/tracker.otui', 'modules/game_goals/goalsview.lua',
    'modules/game_goalboard/goalboard.otui', 'modules/game_goalboard/goalboard.lua',
    'modules/game_goalboard/goalboardlogic.lua', 'modules/game_bounty/bounty.otui', 'modules/game_bounty/bounty.lua',
    'modules/game_daily/daily.otui', 'modules/game_daily/daily.lua',
    'modules/game_weeklychest/weeklychest.otui', 'modules/game_weeklychest/weeklychest.lua',
    'modules/game_weeklychest/weeklyview.lua', 'modules/game_embercache/embercache.otui',
    'modules/game_embercache/embercache.lua', 'modules/game_embercache/cacheview.lua',
    'modules/game_achievements/achievements.otui', 'modules/game_achievements/achievements.lua',
    'modules/game_collectionlog/collectionlog.otui', 'modules/game_collectionlog/collectionlog.lua',
    'modules/game_collectionlog/collectionlogic.lua', 'modules/game_recap/recap.otui', 'modules/game_recap/recap.lua',
]
# the base styles the old windows used: a page or window of batch 5 is kit only
BATCH5_BASE = ('MainWindow', 'MiniPanel', 'Button', 'Label', 'Panel', 'ProgressBar', 'ChaosCloseX')
# windows that became pages: their old top level window style is gone
BATCH5_GONE = [
    ('modules/game_goalboard/goalboard.otui', 'ChaosMainWindow'), ('modules/game_bounty/bounty.otui', 'ChaosMainWindow'),
    ('modules/game_weeklychest/weeklychest.otui', 'ChaosMainWindow'),
    ('modules/game_embercache/embercache.otui', 'ChaosMainWindow'),
    ('modules/game_achievements/achievements.otui', 'ChaosMainWindow'),
    ('modules/game_collectionlog/collectionlog.otui', 'ChaosMainWindow'),
    ('modules/game_goals/mainquest.otui', 'ChaosMainWindow'),
]


def test_batch5_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH5:
        path = os.path.join(base, *rel.split('/'))
        check(os.path.isfile(path), 'batch 5 file %s is missing' % rel)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH5_BASE:
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 5: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel, style in BATCH5_GONE:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(not re.search(r'^\s*%s\s*$' % style, text, re.M), '%s still opens a %s: it is a page now' % (rel, style))
    # two windows: the Journal and the Rewards window, each with the kit X and its tabs
    for rel, tabs in (('modules/game_goals/goals.otui', ('goalsTab', 'mainquestTab', 'boardTab', 'bountyTab', 'tasksTab',
                                                         'questsTab')),
                      ('modules/game_daily/daily.otui', ('dailyTab', 'weeklyTab', 'cacheTab', 'achievementsTab',
                                                         'collectionTab'))):
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
        for tab in tabs:
            check('id: %s' % tab in text, '%s misses the tab %s' % (rel, tab))
    check(seen > 15, 'batch 5 scan found only %d colours: the files moved?' % seen)


# UI revamp batch 6 "Trade and NPC" (docs/UI_REVAMP_AUDIT.md section 5, M1 and H10)
BATCH6 = [
    'modules/game_market/market.otui', 'modules/game_market/market.lua', 'modules/game_market/marketpriceview.lua',
    'modules/game_shop/shop.otui', 'modules/game_shop/pay.otui', 'modules/game_shop/shop.lua', 'modules/game_shop/pay.lua',
    'modules/game_bank/bank.otui', 'modules/game_bank/bank.lua',
    'modules/game_npctradewindow/tradewindow.otui', 'modules/game_npctradewindow/tradeview.lua',
    'modules/game_npctalk/npctalk.otui', 'modules/game_npctalk/npctalk_logic.lua', 'modules/game_npctalk/npctalkview.lua',
    'modules/game_gamble/gamble.otui', 'modules/game_gamble/gamble.lua', 'modules/game_gamble/gambleview.lua',
    'modules/game_conquest/conquest.otui', 'modules/game_conquest/conquest.lua', 'modules/game_conquest/conquestview.lua',
    'modules/game_candlemarks/candlemarks.otui', 'modules/game_candlemarks/candlemarks.lua',
    'modules/game_candlemarks/candlemarksview.lua',
    'modules/game_itemfinder/itemfinder.otui', 'modules/game_itemfinder/itemfinder.lua',
]
BATCH6_BASE = ('MainWindow', 'Button', 'Label', 'Panel', 'TextEdit', 'HorizontalSeparator', 'VerticalScrollBar',
               'CheckBox', 'ComboBox', 'SpinBox', 'ChaosCloseX', 'ChaosWindow')
# windows with exactly one kit X (the Sell all window of the NPC trade has Cancel, the gift dialog Cancel)
BATCH6_WINDOWS = ['modules/game_market/market.otui', 'modules/game_shop/shop.otui', 'modules/game_bank/bank.otui',
                  'modules/game_npctradewindow/tradewindow.otui', 'modules/game_npctalk/npctalk.otui',
                  'modules/game_gamble/gamble.otui', 'modules/game_conquest/conquest.otui',
                  'modules/game_candlemarks/candlemarks.otui', 'modules/game_itemfinder/itemfinder.otui']
# windows that became pages or styles: their files are gone
BATCH6_GONE = ['modules/game_shop/giftoffer.otui', 'modules/game_shop/transfer.otui']


def test_batch6_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH6:
        path = os.path.join(base, *rel.split('/'))
        check(os.path.isfile(path), 'batch 6 file %s is missing' % rel)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH6_BASE:
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 6: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH6_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
    for rel in BATCH6_GONE:
        check(not os.path.exists(os.path.join(base, *rel.split('/'))), '%s is back: it is part of the Store now' % rel)
    # two tabbed windows: the Bank (deposit, withdraw, transfer) and the Store (Shop, Donate, Gift Coins)
    for rel, tabs in (('modules/game_bank/bank.otui', ('depositTab', 'withdrawTab', 'transferTab')),
                      ('modules/game_shop/shop.otui', ('shopTab', 'payTab', 'transferTab', 'shopPage', 'payPage',
                                                       'transferPage'))):
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        for tab in tabs:
            check('id: %s\n' % tab in text, '%s misses %s' % (rel, tab))
    check(seen > 30, 'batch 6 scan found only %d colours: the files moved?' % seen)


BATCH7 = [
    'modules/game_crafting/crafting.otui', 'modules/game_crafting/crafting.lua', 'modules/game_crafting/forge.otui',
    'modules/game_crafting/forge.lua', 'modules/game_crafting/forgeview.lua', 'modules/game_crafting/craftguide.otui',
    'modules/game_crafting/craftguide.lua', 'modules/game_crafting/craftguideview.lua',
    'modules/game_craftcube/craftcube.otui', 'modules/game_craftcube/craftcubeview.lua',
    'modules/game_craftingtable/craftingtable.otui', 'modules/game_craftingtable/craftingtable.lua',
    'modules/game_craftingtable/craftingtableview.lua', 'modules/game_professions/professions.otui',
    'modules/game_professions/professionsview.lua', 'modules/game_orbexchange/orbexchange.otui',
    'modules/game_orbexchange/orbexchange.lua', 'modules/game_orbexchange/orbexchangeview.lua',
    'modules/game_unveil/unveil.otui', 'modules/game_unveil/unveilview.lua', 'modules/game_altar/altar.otui',
]
BATCH7_WINDOWS = ['modules/game_crafting/crafting.otui', 'modules/game_craftingtable/craftingtable.otui',
                  'modules/game_professions/professions.otui', 'modules/game_orbexchange/orbexchange.otui',
                  'modules/game_unveil/unveil.otui', 'modules/game_altar/altar.otui']
# the pages of the Crafting window: no window, no close control of their own
BATCH7_PAGES = ['modules/game_crafting/forge.otui', 'modules/game_crafting/craftguide.otui',
                'modules/game_craftcube/craftcube.otui']


def test_batch7_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH7:
        path = os.path.join(base, *rel.split('/'))
        check(os.path.isfile(path), 'batch 7 file %s is missing' % rel)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH6_BASE + ('ChaosTitlePlate',):
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 7: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH7_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
    for rel in BATCH7_PAGES:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check('ChaosKitMainWindow' not in text and 'ChaosKitCloseButton' not in text,
              '%s is a page of the Crafting window: no window or X of its own' % rel)
    # one Crafting window: the Forge, Salvage, Recipe Cube and Guide tabs over one page each
    text = open(os.path.join(base, 'modules', 'game_crafting', 'crafting.otui'), encoding='utf-8').read()
    for key in ('forge', 'salvage', 'cube', 'guide'):
        check('id: %sTab\n' % key in text, 'crafting.otui misses %sTab' % key)
        check('id: %sPage\n' % key in text, 'crafting.otui misses %sPage' % key)
    for rel, gone in (('modules/game_crafting/forge.otui', 'forgeWindow'),
                      ('modules/game_crafting/craftguide.otui', 'craftGuideWindow'),
                      ('modules/game_craftcube/craftcube.otui', 'craftCubeWindow')):
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check('id: %s' % gone not in text, '%s is a window again (%s): it is a tab of the Crafting window' % (rel, gone))
    check(seen > 30, 'batch 7 scan found only %d colours: the files moved?' % seen)


# UI revamp batch 8 (Build, audit M8): the passive tree's chrome, its Build and Paragon windows with their tabs, the
# Trials, the mastery choice, Charms, the Deck of Cards and the Chaos Pact; every Lua and .otui file of the tree module
BATCH8 = sorted('modules/game_passivetree/' + f for f in os.listdir(os.path.join(
    ROOT, 'client', 'overlay', 'modules', 'game_passivetree')) if f.endswith(('.lua', '.otui')) and not f.endswith('_test.lua')) + [
    'modules/game_charms/charms.otui', 'modules/game_charms/charms.lua', 'modules/game_charms/charmsview.lua',
    'modules/game_carddeck/carddeck.otui', 'modules/game_carddeck/carddeck.lua', 'modules/game_carddeck/carddecklogic.lua',
    'modules/game_pact/pact.otui', 'modules/game_pact/pact.lua', 'modules/game_pact/pactview.lua']
BATCH8_WINDOWS = ['modules/game_passivetree/passivetree.otui', 'modules/game_passivetree/buildtools.otui',
                  'modules/game_passivetree/paragon.otui', 'modules/game_passivetree/trials.otui',
                  'modules/game_charms/charms.otui', 'modules/game_carddeck/carddeck.otui', 'modules/game_pact/pact.otui']
# the pages of the Build and Paragon windows: no window, no close control of their own
BATCH8_PAGES = ['modules/game_passivetree/autobuild.otui', 'modules/game_passivetree/buildshare.otui',
                'modules/game_passivetree/trends.otui', 'modules/game_passivetree/statinfo.otui',
                'modules/game_passivetree/paragonmastery.otui']


def test_batch8_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH8:
        path = os.path.join(base, *rel.split('/'))
        check(os.path.isfile(path), 'batch 8 file %s is missing' % rel)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH6_BASE + ('ChaosTitlePlate', 'ChaosPrimaryButton', 'VerticalScrollBar', 'FlatPanel'):
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 8: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH8_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
    for rel in BATCH8_PAGES:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check('ChaosKitWindow' not in text and 'ChaosKitMainWindow' not in text and 'ChaosKitCloseButton' not in text,
              '%s is a page of a tabbed window: no window or X of its own' % rel)
    tree = os.path.join(base, 'modules', 'game_passivetree')
    # one Build window: Auto build, Build Code, Trends and Stats over one page each
    text = open(os.path.join(tree, 'buildtools.otui'), encoding='utf-8').read()
    for key in ('auto', 'code', 'trends', 'stats'):
        check('id: %sTab\n' % key in text, 'buildtools.otui misses %sTab' % key)
        check('id: %sPage\n' % key in text, 'buildtools.otui misses %sPage' % key)
    # one Paragon window: Paragon and Mastery
    text = open(os.path.join(tree, 'paragon.otui'), encoding='utf-8').read()
    for key in ('paragon', 'mastery'):
        check('id: %sTab\n' % key in text, 'paragon.otui misses %sTab' % key)
        check('id: %sPage\n' % key in text, 'paragon.otui misses %sPage' % key)
    for rel, gone in (('autobuild.otui', 'autoBuildWindow'), ('buildshare.otui', 'buildShareWindow'),
                      ('trends.otui', 'trendsWindow'), ('statinfo.otui', 'statInfoWindow'),
                      ('paragonmastery.otui', 'paragonMasteryWindow')):
        text = open(os.path.join(tree, rel), encoding='utf-8').read()
        check('id: %s\n' % gone not in text, '%s is a window again (%s): it is a tab' % (rel, gone))
    # the contracts other modules read: the toolbar button style (game_loadouts), the trials button it follows,
    # the code edit (game_pact), the tree's close control
    text = open(os.path.join(tree, 'passivetree.otui'), encoding='utf-8').read()
    for need in ('TreeButton <', 'id: trialsButton', 'id: buildShareButton', 'id: closeX'):
        check(need in text, 'passivetree.otui misses %s' % need)
    check('id: codeEdit' in open(os.path.join(tree, 'buildshare.otui'), encoding='utf-8').read(),
          'buildshare.otui misses codeEdit (game_pact loads builds into it)')
    # the tree colours that also mark the Stats list read on the window
    for t in ('tree.primary', 'tree.secondary'):
        for bg in ('surface.base', 'surface.inset', 'surface.tooltip'):
            check(contrast(t, bg) >= 4.5, '%s on %s %.2f < 4.5' % (t, bg, contrast(t, bg)))
    check(seen > 60, 'batch 8 scan found only %d colours: the files moved?' % seen)


# UI revamp batch 9 (Group and social, audit H13): the Groups window (Party Finder pages and the Group Queue page), the
# ready check, party invite dialogs, the Guild window with its war rail page, Mentors, Inspect Player, Community and the
# Brazier, Leaderboards, Referral and Report Player
_B9_MODS = ('game_partyfinder', 'game_groupqueue', 'game_guild', 'game_guildwar', 'game_mentor', 'game_playerinspect',
            'game_community', 'game_leaderboard', 'game_referral', 'game_antibot')
BATCH9 = sorted('modules/%s/%s' % (m, f) for m in _B9_MODS for f in os.listdir(os.path.join(
    ROOT, 'client', 'overlay', 'modules', m)) if f.endswith(('.lua', '.otui')) and not f.endswith('_test.lua')) + [
    'modules/game_partyframes/partyframes.otui']
BATCH9_WINDOWS = ['modules/game_partyfinder/partyfinder.otui', 'modules/game_guild/guild.otui',
                  'modules/game_mentor/mentor.otui', 'modules/game_community/community.otui',
                  'modules/game_leaderboard/leaderboard.otui', 'modules/game_referral/referral.otui',
                  'modules/game_playerinspect/playerinspect.otui']
# the pages of the Groups and Guild windows: no window, no close control of their own
BATCH9_PAGES = ['modules/game_groupqueue/groupqueue.otui', 'modules/game_guildwar/guildwar.otui']
# a bottom bar with Close on the right as well as the kit X (owner 2026-12-08: the Leaderboards window "como na figura":
# Refresh, the pager and Close)
BATCH9_CLOSE_BAR = ('modules/game_leaderboard/leaderboard.otui',)
# small dialogs: Cancel (or the safe answer) closes them, no kit X
BATCH9_DIALOGS = ['modules/game_community/brazier.otui']
# a form dialog (Report Player): Cancel and the kit X in the title's socket (the UI tour showed the socket empty)
BATCH9_FORM_DIALOGS = ['modules/game_antibot/antibot.otui']


def test_batch9_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH9:
        path = os.path.join(base, *rel.split('/'))
        if rel.endswith('presence.otui'):
            continue  # the presence check of game_antibot keeps its own look (not a window of batch 9)
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH6_BASE + ('ChaosTitlePlate', 'ChaosPrimaryButton', 'VerticalScrollBar', 'FlatPanel'):
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 9: kit styles only)' % (rel, old))
        if rel.endswith('.otui') and rel not in BATCH9_CLOSE_BAR:
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH9_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
    for rel in BATCH9_PAGES:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        page = text.split('GqCheckWindow <')[0]
        check('ChaosKitWindow' not in page and 'ChaosKitMainWindow' not in page and 'ChaosKitCloseButton' not in page,
              '%s is a page of a tabbed window: no window or X of its own' % rel)
    for rel in BATCH9_DIALOGS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check('ChaosKitDialog' in text and 'ChaosKitCloseButton' not in text and "tr('Cancel')" in text,
              '%s is a small kit dialog that Cancel closes, no X' % rel)
    for rel in BATCH9_FORM_DIALOGS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check('ChaosKitDialog' in text and text.count('ChaosKitCloseButton') == 1 and "tr('Cancel')" in text,
              '%s is a kit form dialog that Cancel and the kit X close' % rel)
    pf = open(os.path.join(base, 'modules', 'game_partyframes', 'partyframes.otui'), encoding='utf-8').read()
    check('PartyInviteWindow < ChaosKitDialog' in pf, 'the party invite is a kit dialog')
    check(pf.count('ChaosKitCloseButton') <= 1, 'partyframes.otui: one X at most (the settings window)')
    gq = open(os.path.join(base, 'modules', 'game_groupqueue', 'groupqueue.otui'), encoding='utf-8').read()
    check('GqCheckWindow < ChaosKitDialog' in gq, 'the ready check is a kit dialog')
    # one Groups window: Browse, My Group and Queue over one page each
    text = open(os.path.join(base, 'modules', 'game_partyfinder', 'partyfinder.otui'), encoding='utf-8').read()
    for key in ('browse', 'my', 'queue'):
        check('id: %sTab\n' % key in text, 'partyfinder.otui misses %sTab' % key)
    for key in ('browsePanel', 'myPanel', 'queuePage'):
        check('id: %s\n' % key in text, 'partyfinder.otui misses %s' % key)
    # one Guild window: the guild and the war entries of the rail over two pages
    text = open(os.path.join(base, 'modules', 'game_guild', 'guild.otui'), encoding='utf-8').read()
    for key in ('railOverview', 'railMembers', 'railHall', 'railDepot', 'railTop', 'railWars', 'railDeclare',
                'railBoard', 'railBoss', 'guildPage', 'warPage'):
        check('id: %s\n' % key in text, 'guild.otui misses %s' % key)
    for rel, gone in (('game_groupqueue/groupqueue.otui', 'groupQueueWindow'), ('game_guildwar/guildwar.otui', 'guildWarWindow')):
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check('id: %s\n' % gone not in text, '%s is a window again (%s): it is a page' % (rel, gone))
    # Report Player feeds moderation: its fields stay
    text = open(os.path.join(base, 'modules', 'game_antibot', 'antibot.otui'), encoding='utf-8').read()
    for need in ('id: nameEdit', 'id: reasonBox', 'id: noteEdit', 'id: privacy', 'id: sendButton', 'max-length: 200'):
        check(need in text, 'antibot.otui misses %s (the report fields)' % need)
    # group roles and the leaderboard ranks read on every surface
    for t in ('role.tank', 'role.healer', 'role.dps', 'role.support', 'rank.gold', 'rank.silver', 'rank.bronze'):
        for bg in ('surface.base', 'surface.inset', 'surface.tooltip'):
            check(contrast(t, bg) >= 4.5, '%s on %s %.2f < 4.5' % (t, bg, contrast(t, bg)))
    check(seen > 80, 'batch 9 scan found only %d colours: the files moved?' % seen)


BATCH10 = (
    'modules/game_riftatlas/riftatlas.otui', 'modules/game_riftatlas/riftatlas.lua',
    'modules/game_riftatlas/riftatlasview.lua', 'modules/game_riftatlas/waystoneegview.lua',
    'modules/game_waystone/waystone.otui', 'modules/game_waystone/waystone.lua',
    'modules/game_rift/rift.otui', 'modules/game_rift/rift.lua', 'modules/game_rift/riftmath.lua',
    'modules/game_descent/descent.otui', 'modules/game_descent/descent.lua', 'modules/game_descent/descentmath.lua',
    'modules/game_raid/raid.otui', 'modules/game_raid/raid.lua', 'modules/game_raid/raidview.lua',
    'modules/game_bossspawns/bossspawns.otui', 'modules/game_bossspawns/bossspawns.lua',
    'modules/game_bossspawns/bossspawnsview.lua',
    'modules/game_hideout/hideout.otui', 'modules/game_hideout/hideout.lua',
    'modules/game_infinitytower/infinity_tower.otui', 'modules/game_infinitytower/infinity_tower.lua',
    'modules/game_infinitytower/towerpanel.otui', 'modules/game_infinitytower/towerskip.lua',
    'modules/game_dungeons/dungeons.otui', 'modules/game_dungeons/challenge.otui',
    'modules/game_dungeons/killcounter.otui', 'modules/game_dungeons/dungeons.lua',
    'modules/game_dungeons/dungeonsview.lua',
)
# the Dungeons window keeps its own inner scroll and table styles (O555 card art): colours only
BATCH10_STYLE_SKIP = ('modules/game_dungeons/',)
BATCH10_WINDOWS = ('modules/game_riftatlas/riftatlas.otui', 'modules/game_descent/descent.otui',
                   'modules/game_raid/raid.otui', 'modules/game_bossspawns/bossspawns.otui',
                   'modules/game_hideout/hideout.otui', 'modules/game_infinitytower/infinity_tower.otui',
                   'modules/game_dungeons/dungeons.otui')


def test_batch10_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH10:
        path = os.path.join(base, *rel.split('/'))
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        if rel.startswith(BATCH10_STYLE_SKIP):
            continue
        for old in OLD_STYLES + BATCH6_BASE + ('ChaosTitlePlate', 'ChaosPrimaryButton', 'VerticalScrollBar', 'FlatPanel'):
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 10: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH10_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
        check("!text: tr('Close')" not in text, '%s: the kit X is the one close control' % rel)
    # the Waystone device is a page of the Rift Atlas: no window or X of its own
    text = open(os.path.join(base, 'modules', 'game_waystone', 'waystone.otui'), encoding='utf-8').read()
    check('WaystonePage <' in text, 'waystone.otui defines WaystonePage')
    check('ChaosKitMainWindow' not in text and 'ChaosKitWindow' not in text and 'ChaosKitCloseButton' not in text,
          'waystone.otui is a page of the Rift Atlas: no window or X')
    text = open(os.path.join(base, 'modules', 'game_riftatlas', 'riftatlas.otui'), encoding='utf-8').read()
    for key in ('riftTab', 'waystoneTab', 'endgameTab', 'deviceTab', 'devicePage', 'egPanel', 'mapFrame'):
        check('id: %s\n' % key in text, 'riftatlas.otui misses %s' % key)
    # one Descent window: info, boon offer and merchant over one page each
    text = open(os.path.join(base, 'modules', 'game_descent', 'descent.otui'), encoding='utf-8').read()
    for key in ('descentWindow', 'infoTab', 'offerTab', 'shopTab', 'infoPage', 'offerPage', 'shopPage'):
        check('id: %s\n' % key in text, 'descent.otui misses %s' % key)
    for gone in ('DescentOfferWindow <', 'DescentShopWindow <', 'DescentInfoWindow <'):
        check(gone not in text, 'descent.otui has %s again: it is a page' % gone)
    # HUD ids stay: ChaosHudMove and the module code find them by name
    for rel, ids in (('game_rift/rift.otui', ('clock',)), ('game_descent/descent.otui', ('clock',)),
                     ('game_raid/raid.otui', ('clock',))):
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        for key in ids:
            check('id: %s\n' % key in text, '%s misses %s' % (rel, key))
    # endgame bars carry primary text, atlas tints read on the map ground
    for t in ('bar.run', 'bar.boss', 'bar.bossEnraged', 'bar.guardian'):
        check(contrast('text.primary', t) >= 4.5, 'text.primary on %s %.2f < 4.5' % (t, contrast('text.primary', t)))
    for t in ('atlas.nodeReach', 'atlas.nodeIdle'):
        check(contrast(t, 'surface.inset') >= 3, '%s on surface.inset %.2f < 3' % (t, contrast(t, 'surface.inset')))
    check(seen > 80, 'batch 10 scan found only %d colours: the files moved?' % seen)


BATCH11 = tuple('modules/' + r for r in (
    'game_arena/arena.otui', 'game_arena/arena.lua', 'game_arena/arenahud.otui', 'game_arena/arenatext.lua',
    'game_battleground/battleground.otui', 'game_battleground/battleground.lua', 'game_battleground/bgview.lua',
    'game_pvpzone/pvpzone.otui', 'game_pvpzone/pvpzone.lua', 'game_pvpzone/pvpzoneview.lua',
    'game_siege/siege.otui', 'game_siege/siege.lua', 'game_siege/siegehud.otui', 'game_siege/siegemath.lua',
    'game_realmwar/realmwar.otui', 'game_realmwar/realmwar.lua', 'game_realmwar/realmwarlogic.lua',
    'game_invasion/invasion.otui', 'game_invasion/invasion.lua', 'game_invasion/invasionhud.otui',
    'game_invasion/invasionmath.lua', 'game_invasion/minieventhud.otui', 'game_invasion/minieventmath.lua',
    'game_event/event.otui', 'game_event/event.lua', 'game_event/tooltip.otui', 'game_event/warning.otui',
    'game_event/hideseek_disguise.otui',
    'game_season/season.otui', 'game_season/season.lua', 'game_season/seasonjoin.otui',
    'game_season/journey.lua', 'game_season/journeyview.lua',
    'game_battlepass/battlepass.otui', 'game_battlepass/battlepass.lua', 'game_battlepass/passview.lua',
    'game_factions/factions.otui', 'game_factions/factions.lua', 'game_factions/factionsview.lua'))
BATCH11_WINDOWS = tuple('modules/' + r for r in (
    'game_arena/arena.otui', 'game_battleground/battleground.otui', 'game_realmwar/realmwar.otui',
    'game_invasion/invasion.otui', 'game_event/event.otui', 'game_event/warning.otui', 'game_season/season.otui',
    'game_factions/factions.otui'))
# pages of a host window (PvP, Season): no window or X of their own
BATCH11_PAGES = (('game_battleground/battleground.otui', 'BgPage <'), ('game_pvpzone/pvpzone.otui', 'PzPage <'),
                 ('game_siege/siege.otui', 'SiegePage <'), ('game_battlepass/battlepass.otui', 'PassContent <'))


def test_batch11_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH11:
        path = os.path.join(base, *rel.split('/'))
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH6_BASE + ('ChaosTitlePlate', 'ChaosPrimaryButton', 'VerticalScrollBar', 'FlatPanel'):
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 11: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH11_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
    for rel, style in BATCH11_PAGES:
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check(style in text, '%s defines %s' % (rel, style.rstrip(' <')))
        page = text.split(style, 1)[1] if style in text else ''
        page = re.split(r'\n(?=[A-Za-z])', page, maxsplit=1)[0]
        check('ChaosKitCloseButton' not in page, '%s: %s is a page of a host window, no X' % (rel, style.rstrip(' <')))
    # the PvP window hosts Arena, Battleground, Marches and Siege; Season hosts the Season Pass
    text = open(os.path.join(base, 'modules', 'game_arena', 'arena.otui'), encoding='utf-8').read()
    for key in ('pvpWindow', 'arenaTab', 'battlegroundTab', 'marchesTab', 'siegeTab',
                'arenaPage', 'battlegroundPage', 'marchesPage', 'siegePage'):
        check('id: %s\n' % key in text, 'arena.otui misses %s' % key)
    text = open(os.path.join(base, 'modules', 'game_season', 'season.otui'), encoding='utf-8').read()
    for key in ('seasonWindow', 'overviewTab', 'journeyTab', 'passTab', 'passPage'):
        check('id: %s\n' % key in text, 'season.otui misses %s' % key)
    # the Marches confirm is a small dialog: Cancel closes it, no X
    text = open(os.path.join(base, 'modules', 'game_pvpzone', 'pvpzone.otui'), encoding='utf-8').read()
    check('PzConfirm < ChaosKitDialog' in text and 'id: cancelButton' in text, 'the Marches confirm is a kit dialog')
    # the disguise picker of the hide and seek event closes by its pick only (named exception)
    text = open(os.path.join(base, 'modules', 'game_event', 'hideseek_disguise.otui'), encoding='utf-8').read()
    check('ChaosKitCloseButton' not in text, 'the disguise picker has no X: the pick closes it')
    # HUD ids stay: ChaosHudMove and the module code find them by name
    for rel, key in (('game_arena/arenahud.otui', 'arenaHud'), ('game_battleground/battleground.otui', 'battlegroundHud'),
                     ('game_pvpzone/pvpzone.otui', 'pvpZoneHud'), ('game_siege/siegehud.otui', 'siegeHud'),
                     ('game_invasion/invasionhud.otui', 'invasionHud'), ('game_invasion/minieventhud.otui', 'miniEventHud')):
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check('id: %s\n' % key in text, '%s misses %s' % (rel, key))
    # Realm War stays a restyle: the window waits for the server's first state
    text = open(os.path.join(base, 'modules', 'game_realmwar', 'realmwar.lua'), encoding='utf-8').read()
    check('window:hide()' in text, 'realmwar.lua hides the window until the server speaks')
    for t in ('bar.good', 'bar.mid', 'bar.low', 'bar.event', 'bar.embers'):
        check(contrast('text.primary', t) >= 4.5, 'text.primary on %s %.2f < 4.5' % (t, contrast('text.primary', t)))
    check(seen > 80, 'batch 11 scan found only %d colours: the files moved?' % seen)


BATCH12 = tuple('modules/' + r for r in (
    'game_outfitextras/outfitextras.otui', 'game_outfitextras/outfitextras.lua',
    'game_transmog/transmog.otui', 'game_transmog/transmog.lua', 'game_transmog/transmogview.lua',
    'game_cosmetics/cosmetics.otui', 'game_cosmetics/cosmetics.lua',
    'game_pets/pets.otui', 'game_pets/pets.lua',
    'game_townportal/townportal.otui', 'game_townportal/townportal.lua',
    'game_lookpreview/lookpreview.otui',
    'game_monsterinspect/monsterinspect.otui', 'game_monsterinspect/monsterinspect.lua',
    'game_monsterinspect/monsterinspect_logic.lua',
    'game_nameshaders/nameshaders.otui', 'game_nameshaders/nameshaders.lua'))
BATCH12_WINDOWS = tuple('modules/' + r for r in (
    'game_outfitextras/outfitextras.otui', 'game_monsterinspect/monsterinspect.otui', 'game_nameshaders/nameshaders.otui'))
# pages of the Wardrobe: no window or X of their own
BATCH12_PAGES = (('game_transmog/transmog.otui', 'TransmogPage <'), ('game_cosmetics/cosmetics.otui', 'CosmPage <'),
                 ('game_pets/pets.otui', 'PetsPage <'), ('game_townportal/townportal.otui', 'PortalPage <'))
# the chat colour sample of the Cosmetics page copies the console (LookPreviewCore CHAT_TEXT / CHAT_BG, held by
# lookpreview_core_test.lua): the game's own colours, not kit surfaces
BATCH12_SAMPLES = {'modules/game_cosmetics/cosmetics.lua': ('#f0f000', '#1c1a18')}


def test_batch12_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH12:
        path = os.path.join(base, *rel.split('/'))
        with open(path, encoding='utf-8') as f:
            text = f.read()
        allowed = BATCH12_SAMPLES.get(rel, ())
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values or h.lower() in allowed,
                      '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH6_BASE + ('ChaosTitlePlate', 'ChaosPrimaryButton', 'VerticalScrollBar', 'FlatPanel',
                                              'MainWindowTopBar'):
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 12: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH12_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
    for rel, style in BATCH12_PAGES:
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check(style in text, '%s defines %s' % (rel, style.rstrip(' <')))
        page = text.split(style, 1)[1] if style in text else ''
        page = re.split(r'\n(?=[A-Za-z])', page, maxsplit=1)[0]
        check('ChaosKitCloseButton' not in page, '%s: %s is a page of a host window, no X' % (rel, style.rstrip(' <')))
        mod = rel.split('/')[0]
        otmod = open(os.path.join(base, 'modules', mod, mod + '.otmod'), encoding='utf-8').read()
        check('- game_outfitextras' in otmod, '%s.otmod depends on game_outfitextras (the Wardrobe hosts its page)' % mod)
    # one Wardrobe: the tabs Outfit / Transmog / Cosmetics / Pets / Portal Style and one look preview
    text = open(os.path.join(base, 'modules', 'game_outfitextras', 'outfitextras.otui'), encoding='utf-8').read()
    for key in ('wardrobeWindow', 'outfitTab', 'transmogTab', 'cosmeticsTab', 'petsTab', 'portalTab', 'outfitPage',
                'transmogPage', 'cosmeticsPage', 'petsPage', 'portalPage', 'previewHost'):
        check('id: %s\n' % key in text, 'outfitextras.otui misses %s' % key)
    for rel in ('game_cosmetics/cosmetics.otui', 'game_pets/pets.otui'):
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check('id: lookPreview' not in text, '%s has a look preview of its own (the Wardrobe shares one)' % rel)
    # Name Shaders is restyled, not removed: its removal (audit M5) waits for the owner
    check(os.path.isfile(os.path.join(base, 'modules', 'game_nameshaders', 'nameshaders.otmod')),
          'game_nameshaders stays (its removal waits for the owner)')
    check(seen > 60, 'batch 12 scan found only %d colours: the files moved?' % seen)


BATCH13 = tuple('modules/' + r for r in (
    'client_chaos_options/options.otui', 'client_chaos_options/options.lua', 'client_chaos_options/optionsmirror.lua',
    'client_chaos_perf/perf.otui', 'client_chaos_access/access.otui',
    'game_chaossound/chaossound.otui', 'game_buffbar/buffbar.otui', 'game_damagescatter/damagescatter.otui',
    'game_helpsearch/helpsearch.otui', 'game_helpsearch/helpsearch.lua',
    'game_howitworks/howitworks.otui', 'game_howitworks/howitworks.lua',
    'game_codex/codex.otui',
    'game_patchnotes/patchnotes.otui', 'game_patchnotes/patchnotesview.lua',
    'game_chronicle/chronicle.otui', 'game_chronicle/chronicle.lua', 'game_chronicle/chronicleview.lua',
    'client_chaos_credits/credits.otui', 'client_chaos_credits/creditsview.lua'))
# hotbar.otui is not scanned whole: its bar keeps the base Label pieces of the hotbar itself; its Layout page
# (ChaosLayoutPage) is held as a page below
# the two host windows of batch 13 and the How it works card popup: one kit X each
BATCH13_WINDOWS = tuple('modules/' + r for r in (
    'client_chaos_options/options.otui', 'game_helpsearch/helpsearch.otui', 'game_howitworks/howitworks.otui',
    'client_chaos_perf/perf.otui'))
# pages of the Settings window (client_chaos_options) and of the Help window (game_helpsearch): no window or X
BATCH13_PAGES = (
    ('client_chaos_access/access.otui', 'AccessPage <', 'client_chaos_options'),
    ('game_chaossound/chaossound.otui', 'ChaosSoundPage <', 'client_chaos_options'),
    ('game_buffbar/buffbar.otui', 'BuffBarPage <', 'client_chaos_options'),
    ('game_damagescatter/damagescatter.otui', 'DamageScatterPage <', 'client_chaos_options'),
    ('game_hotbar/hotbar.otui', 'ChaosLayoutPage <', 'client_chaos_options'),
    ('game_howitworks/howitworks.otui', 'HowPage <', 'game_helpsearch'),
    ('game_codex/codex.otui', 'CodexPage <', 'game_helpsearch'),
    ('game_patchnotes/patchnotes.otui', 'PatchNotesPage <', 'game_helpsearch'),
    ('game_chronicle/chronicle.otui', 'ChroniclePage <', 'game_helpsearch'),
    ('client_chaos_credits/credits.otui', 'CreditsPage <', 'game_helpsearch'))
# the page widgets keep the window ids other modules look for (game_daily, the popup queue, the tours)
BATCH13_IDS = (('game_patchnotes/patchnotes.otui', 'patchNotesWindow'), ('game_codex/codex.otui', 'codexWindow'),
               ('game_chronicle/chronicle.otui', 'chronicleWindow'), ('client_chaos_credits/credits.otui', 'creditsWindow'))


def test_batch13_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    for rel in BATCH13:
        path = os.path.join(base, *rel.split('/'))
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH6_BASE + ('ChaosTitlePlate', 'ChaosPrimaryButton', 'VerticalScrollBar', 'FlatPanel',
                                              'MainWindowTopBar'):
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 13: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH13_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
    for rel, style, hostmod in BATCH13_PAGES:
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check(style in text, '%s defines %s' % (rel, style.rstrip(' <')))
        page = text.split(style, 1)[1] if style in text else ''
        page = re.split(r'\n(?=[A-Za-z])', page, maxsplit=1)[0]
        check('ChaosKitCloseButton' not in page, '%s: %s is a page of a host window, no X' % (rel, style.rstrip(' <')))
        mod = rel.split('/')[0]
        otmod = open(os.path.join(base, 'modules', mod, mod + '.otmod'), encoding='utf-8').read()
        check(hostmod in otmod, '%s.otmod depends on %s (it hosts the page)' % (mod, hostmod))
    for rel, wid in BATCH13_IDS:
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check('id: %s\n' % wid in text, '%s: the page keeps the id %s' % (rel, wid))
    # one Settings window: the eleven rail entries; one Help window: the six
    text = open(os.path.join(base, 'modules', 'client_chaos_options', 'options.otui'), encoding='utf-8').read()
    for key in ('settingsWindow', 'railGeneral', 'railGraphics', 'railInterface', 'railHotkeys', 'railSound',
                'railAccess', 'railNumbers', 'railBuffs', 'railLayout', 'railGamepad', 'railPerf',
                'searchEdit', 'pageSearch', 'searchEmpty'):
        check('id: %s\n' % key in text, 'options.otui misses %s' % key)
    text = open(os.path.join(base, 'modules', 'game_helpsearch', 'helpsearch.otui'), encoding='utf-8').read()
    for key in ('helpWindow', 'railSearch', 'railHow', 'railCodex', 'railNotes', 'railChronicle', 'railCredits',
                'searchPage', 'howPage', 'codexPage', 'notesPage', 'chroniclePage', 'creditsPage'):
        check('id: %s\n' % key in text, 'helpsearch.otui misses %s' % key)
    otmod = open(os.path.join(base, 'modules', 'game_helpsearch', 'game_helpsearch.otmod'), encoding='utf-8').read()
    check('game_howitworks' not in otmod, 'game_helpsearch must not depend on a module whose page it hosts')
    check(seen > 60, 'batch 13 scan found only %d colours: the files moved?' % seen)


BATCH14 = tuple('modules/' + r for r in (
    'client_chaos_login/login.otui', 'client_chaos_login/login.lua',
    'client_chaos_charselect/charselect.otui', 'client_chaos_charselect/charcreate.lua',
    'client_chaos_updater/updater.otui', 'client_chaos_firststart/firststart.otui',
    'game_chaossurvey/survey.otui', 'game_chaossurvey/survey.lua',
    'game_antibot/presence.otui', 'game_antibot/antibot_logic.lua',
    'game_admin/admin.otui', 'game_admin/admin.lua'))
# windows of batch 14 with one kit X (the updater, the first start and the presence check have none: they cannot be
# closed until they are done)
BATCH14_WINDOWS = tuple('modules/' + r for r in (
    'game_chaossurvey/survey.otui', 'game_admin/admin.otui', 'client_chaos_charselect/charselect.otui'))
BATCH14_NO_X = tuple('modules/' + r for r in (
    'client_chaos_updater/updater.otui', 'client_chaos_firststart/firststart.otui', 'game_antibot/presence.otui'))
# the window ids other code looks for (the checks, the escape list, the tester scenarios, the tours)
BATCH14_IDS = (('client_chaos_updater/updater.otui', 'chaosUpdatePanel'),
               ('client_chaos_firststart/firststart.otui', 'chaosFirstStartPanel'),
               ('client_chaos_charselect/charselect.otui', 'chaosCharSelect'),
               ('client_chaos_charselect/charselect.otui', 'chaosCreateCharacter'),
               ('game_chaossurvey/survey.otui', 'surveyWindow'),
               ('game_antibot/presence.otui', 'presenceCheckWindow'),
               ('game_admin/admin.otui', 'adminWindow'),
               ('client_chaos_topbar/topbar.otui', 'chaosUnlockWindow'))


def test_batch14_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    base = os.path.join(ROOT, 'client', 'overlay')
    seen = 0
    texts = []
    for rel in BATCH14:
        with open(os.path.join(base, *rel.split('/')), encoding='utf-8') as f:
            texts.append((rel, f.read()))
    # the unlock window is one style of topbar.otui: only that part is batch 14
    top = open(os.path.join(base, 'modules', 'client_chaos_topbar', 'topbar.otui'), encoding='utf-8').read()
    part = top.split('ChaosUnlockWindow <', 1)[1] if 'ChaosUnlockWindow <' in top else ''
    part = re.split(r'\n(?=[A-Za-z/])', part, maxsplit=1)[0]
    check(part != '', 'topbar.otui has no ChaosUnlockWindow')
    texts.append(('modules/client_chaos_topbar/topbar.otui', 'ChaosUnlockWindow <' + part))
    for rel, text in texts:
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            else:
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            for h in found:
                seen += 1
                check(h.lower() in values, '%s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        for old in OLD_STYLES + BATCH6_BASE + ('ChaosTitlePlate', 'ChaosPrimaryButton', 'VerticalScrollBar', 'FlatPanel',
                                              'MainWindowTopBar', 'ChaosStaticMainWindow', 'ChaosMenuButton',
                                              'ChaosMultilineTextEdit', 'ScrollablePanel'):
            if rel.endswith('.otui'):
                bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            else:
                bad = re.search(r"createWidget\('%s'" % old, text)
            check(not bad, '%s still uses %s (UI revamp batch 14: kit styles only)' % (rel, old))
        if rel.endswith('.otui'):
            check("!text: tr('Close')" not in text, '%s still has a Close button next to the kit X' % rel)
    for rel in BATCH14_WINDOWS:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check(text.count('ChaosKitCloseButton') == 1, '%s has one kit X' % rel)
    for rel in BATCH14_NO_X:
        text = open(os.path.join(base, *rel.split('/')), encoding='utf-8').read()
        check('ChaosKitCloseButton' not in text, '%s cannot be closed while it works: no X' % rel)
    for rel, wid in BATCH14_IDS:
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check('id: %s\n' % wid in text, '%s keeps the id %s' % (rel, wid))
    # the login panel: Sign in is the one primary action, titles in sentence case (audit M3)
    text = dict(texts)['modules/client_chaos_login/login.lua']
    check("makeButton('ChaosLoginPrimary', tr('Sign in')" in text, 'login.lua: Sign in is the primary action')
    check(text.count("'ChaosLoginPrimary'") == 1, 'login.lua: one primary action on the panel')
    for caps in ("tr('SIGN IN')", "tr('EXIT GAME')", "tr('CREATE ACCOUNT')"):
        check(caps not in text, 'login.lua still writes %s in capitals' % caps)
    for rel, caps in (('client_chaos_updater/updater.otui', 'CLIENT UPDATE'),
                      ('client_chaos_firststart/firststart.otui', 'GAME DATA')):
        text = open(os.path.join(base, 'modules', *rel.split('/')), encoding='utf-8').read()
        check(caps not in text, '%s: title in sentence case (audit M3)' % rel)
    otmod = open(os.path.join(base, 'modules', 'game_admin', 'game_admin.otmod'), encoding='utf-8').read()
    check('- client_chaos_theme' in otmod, 'game_admin.otmod depends on client_chaos_theme (kit styles)')
    check(seen > 40, 'batch 14 scan found only %d colours: the files moved?' % seen)


# base patch 0244 (owner 2026-12-08, "faça a correção das janelas antigas também"): the bug report, the Quest Log and the
# Loot Splitter of the base tree move onto the kit; their files are in the patch only, so the new side of it is read
OLDWIN_PATCH = os.path.join(ROOT, 'client', 'base-patches', '0244-old-windows-on-kit.patch')
OLDWIN_X = ('mods/game_questlog/questlog.otui', 'mods/game_lootsplitter/lootsplitter.otui',
            'mods/game_lootsplitter/advanced.otui', 'modules/game_bugreport/bugreport.otui')
OLDWIN_IDS = (('modules/game_bugreport/bugreport.otui', 'sendButton'), ('modules/game_bugreport/bugreport.otui', 'bugTextEdit'),
              ('mods/game_questlog/questlog.otui', 'questLogWindow'), ('mods/game_questlog/questlog.otui', 'journalButton'),
              ('mods/game_lootsplitter/lootsplitter.otui', 'lootSplitter'),
              ('mods/game_lootsplitter/lootsplitter.otui', 'resultLogContent'),
              ('mods/game_lootsplitter/advanced.otui', 'advancedOptionsWindow'),
              ('mods/game_lootsplitter/advanced.otui', 'playersList'))


def oldwin_files():
    """{file: new text of its hunks} of base patch 0244"""
    out, cur = {}, None
    with open(OLDWIN_PATCH, encoding='utf-8') as f:
        lines = f.read().split('\n')
    for i, line in enumerate(lines):
        if line.startswith('+++ b/') and i and lines[i - 1].startswith('--- a/'):
            cur = out.setdefault(line[6:], [])
        elif cur is not None and line[:1] in (' ', '+') and not line.startswith('+++ '):
            cur.append(line[1:])
    return {k: '\n'.join(v) + '\n' for k, v in out.items()}


def test_oldwindows_tokens():
    values = {v.lower() for _, v in K.TOKENS}
    files = oldwin_files()
    seen = 0
    for rel, text in files.items():
        if rel.endswith('questlog.otui'):
            text = text.split('QuestTrackerLabel <')[0]  # the tracker mini window is not part of the patch
        for n, line in enumerate(text.split('\n'), 1):
            if rel.endswith('.lua'):
                found = re.findall(r"['\"](#[0-9a-fA-F]{6,8})['\"]", line.split('--')[0])
            elif rel.endswith('.otui'):
                found = re.findall(r'#[0-9a-fA-F]{6,8}\b', line.split('//')[0])
            else:
                found = []
            for h in found:
                seen += 1
                check(h.lower() in values, '0244 %s:%d colour %s is not a ChaosKit token value' % (rel, n, h))
        if not rel.endswith('.otui'):
            continue
        for old in OLD_STYLES + ('MainWindow', 'StaticMainWindow', 'Button', 'TextEdit', 'TextList',
                                              'MultilineTextEdit', 'VerticalScrollBar', 'CheckBox', 'ComboBox',
                                              'HorizontalSeparator', 'ChaosPrimaryButton', 'FlatPanel'):
            bad = re.search(r'^\s*%s\s*$' % old, text, re.M) or re.search(r'<\s*%s\s*$' % old, text, re.M)
            check(not bad, '0244 %s still uses %s (kit styles only)' % (rel, old))
        check("tr('Close')" not in text, '0244 %s still has a Close button next to the kit X' % rel)
        check(len(re.findall(r'^\s*ChaosKitPrimaryButton\s*$', text, re.M)) == 1, '0244 %s has one primary action' % rel)
    for rel in OLDWIN_X:
        check(files.get(rel, '').count('ChaosKitCloseButton') == 1, '0244 %s has one kit X' % rel)
    bug = files.get('modules/game_bugreport/bugreport.otui', '')
    # a kit dialog with Cancel and the kit X in the title's socket (the UI tour showed the socket empty)
    check('< ChaosKitDialog' in bug and "tr('Cancel')" in bug, '0244 bug report is a kit dialog with Cancel and the kit X')
    for rel, wid in OLDWIN_IDS:
        check(re.search(r'^\s*id: %s$' % wid, files.get(rel, ''), re.M) is not None, '0244 %s keeps the id %s' % (rel, wid))
    for rel, text in files.items():
        if rel.endswith('.otmod'):
            check('- client_chaos_theme' in text, '0244 %s depends on client_chaos_theme (kit styles)' % rel)

# a rail entry (a page list on the left of a window: Settings, Info & Services, Help, Guild, Cosmetics, Admin) shows
# the open page by $checked or $on. A focusable one also keeps $focus: the engine focuses each new focusable child,
# so the last entry carried a second outline next to the open page (UI tour 2026-12-10: "Server Info", "Credits",
# "Guild Boss"). Every rail style built on ChaosKitRow sets focusable: false.
RAIL_NAME = re.compile(r'(Rail|PageButton|CategoryButton|KindRow)$')


def rail_styles(texts):
    """{style: (file, parent, focusable or None)} of the top-level styles of the given {file: otui text}."""
    styles = {}
    for rel, text in texts.items():
        cur = None
        for line in text.split('\n'):
            m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*<\s*([A-Za-z_][A-Za-z0-9_]*)\s*$', line)
            if m:
                cur = m.group(1)
                styles[cur] = [rel, m.group(2), None]
                continue
            if line and not line[0].isspace() and not line.startswith('//'):
                cur = None
                continue
            f = re.match(r'^  focusable:\s*(true|false)\s*$', line)
            if cur and f:
                styles[cur][2] = f.group(1) == 'true'
    return styles


def rail_faults(texts):
    styles = rail_styles(texts)

    def kit_row(name, seen=()):
        if name == 'ChaosKitRow':
            return True
        if name not in styles or name in seen:
            return False
        return kit_row(styles[name][1], seen + (name,))

    def focusable(name, seen=()):
        if name == 'ChaosKitRow' or name not in styles or name in seen:
            return True  # the kit row is focusable
        own = styles[name][2]
        return own if own is not None else focusable(styles[name][1], seen + (name,))

    out = []
    for name, (rel, parent, _) in sorted(styles.items()):
        if RAIL_NAME.search(name) and kit_row(parent) and focusable(name):
            out.append('%s: rail style %s is focusable (set focusable: false; the open page is $checked / $on)'
                       % (rel, name))
    return out


def test_rail_not_focusable():
    mods = os.path.join(ROOT, 'client', 'overlay', 'modules')
    texts = {}
    for d in sorted(os.listdir(mods)):
        md = os.path.join(mods, d)
        if not os.path.isdir(md):
            continue
        for f in sorted(os.listdir(md)):
            if f.endswith('.otui'):
                with open(os.path.join(md, f), encoding='utf-8') as fh:
                    texts['%s/%s' % (d, f)] = fh.read()
    for fault in rail_faults(texts):
        check(False, fault)
    rails = [n for n, (_, p, _) in rail_styles(texts).items() if RAIL_NAME.search(n)]
    check(len(rails) >= 6, 'rail rule sees only %d rail styles' % len(rails))
    # the rule itself: a focusable rail fails, through a parent style too; focusable: false passes
    fake = {'m/a.otui': 'BadRail < ChaosKitRow\n  height: 28\n\nGoodRail < ChaosKitRow\n  focusable: false\n'
                        '  $mobile:\n    height: 34\n\nBase < ChaosKitRow\n  height: 2\n\nDeepRail < Base\n'
                        '  height: 3\n\nListRow < ChaosKitRow\n  height: 4\n'}
    got = rail_faults(fake)
    check(len(got) == 2 and 'BadRail' in got[0] and 'DeepRail' in got[1], 'rail rule self-test: %r' % got)


def main():
    for t in (test_pieces, test_otui, test_doc, test_contrast, test_touch, test_lua_and_fonts, test_button_labels,
              test_batch1_tokens, test_batch2_tokens, test_batch3_tokens, test_batch4_tokens,
              test_batch5_tokens, test_batch6_tokens, test_batch7_tokens, test_batch8_tokens, test_batch9_tokens,
              test_batch10_tokens, test_batch11_tokens, test_batch12_tokens, test_batch13_tokens, test_batch14_tokens,
              test_oldwindows_tokens, test_variants, test_rail_not_focusable):
        t()
    for f in FAILS:
        print('FAIL', f)
    if FAILS:
        return 1
    print('gen_ui_kit_test: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
