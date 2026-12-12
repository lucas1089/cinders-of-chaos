#!/usr/bin/env python3
"""The effects and missiles of the new spells of every class, drawn by code (O982, docs/NOVAS_MAGIAS.md 9, lot 0: the core). Our own
art: no art file is read, none is sent to a generator (owner decision for O982: art by code only, no PixelLab).

    python3 -I gen_new_spell_fx.py check                  # CI: every line's table and sums are what its spec draws, the ids file,
                                                          # the element tags and the missile fallbacks are current, every id in
                                                          # its line's block
    python3 -I gen_new_spell_fx.py table [LINE ...]       # writes art_import/new_spell_fx/<key>.csv and .sums from the specs
    python3 -I gen_new_spell_fx.py ids [--check]          # server/data/lib/chaos_new_spell_fx_ids.lua and the nsf_ tags of
                                                          # server/data/spells/spell_fx_elements.csv
    python3 -I gen_new_spell_fx.py sheets OUT_DIR [LINE]  # PNG strips of every row (never committed)
    python3 -I gen_new_spell_fx.py live DAT SPR           # a built pair holds every row at its id, pixel for pixel
The pair itself: build_pair_new_spells.py (pair 120 -> client_pair.PAIR_NEW_SPELLS, 121).

The blocks (server/data/scripts/chaos/new_spells_config.lua, read through server/tools/new_spells.py): 64 effects and 8 missiles a
line, effects 9309-9756 and missiles 364-419 in the line order Warrior, Ranger, Mystic, Thief, Necromancer, Monk, Templar. A line's
rows get the ids of its block in the order of its spec, effects and missiles apart; a row past the block is refused. The block does
not move when a line has fewer rows: the pair is padded with blank effects / missiles up to each block's start.

A line's spec is client/tools/sprites/new_spell_fx/<key>.py: LINE and ROWS, a list of dicts (the lot of the line writes them):
  name      nsf_<key>_<word>: lower case, unique; the server sends it by this name (data/lib/chaos_new_spell_fx.lua)
  kind      effect | missile
  recipe    one of RECIPES below
  element   physical fire ice energy earth death holy arcane: the palette, the spell_fx_elements.csv tag and a missile's one-byte
            fallback (FALLBACK_BY_ELEMENT, for a client without 16-bit missiles, O737)
  w, h      tiles of the canvas (an effect 1-4, a missile 1)
  phases    frames (effect 4-12, missile 1-4); ms the time of a frame (50-200, 100 by the craft bar)
  seed      a whole number: the same bytes every run
  dx, dy    the send offset (the bottom-right tile of the art is the target tile + dx, dy); 0 for a 1 x 1 effect and a missile
  size      a recipe's scale 0.4-1.0 (share of the canvas)
  note      what it is, in words

The look (docs/SPRITE_STYLE.md, docs/SPRITE_CRAFT.md): alpha 0, 144 (the one glow level) or 255; four colours an element (core,
light, rim, glow); no dark outline on light; a one-shot effect ends empty, a missile loops. Needs numpy (and Pillow for `sheets`).
"""
import csv
import hashlib
import importlib.util
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
import new_spells as NS  # noqa: E402

SPECS = os.path.join(HERE, 'new_spell_fx')
ART = os.path.join(HERE, 'art_import', 'new_spell_fx')
LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_new_spell_fx_ids.lua')
TAGS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')
PAIR = NS.CFG['pair']
FX_BEFORE, MISSILES_BEFORE = NS.CFG['fx_before'], NS.CFG['missiles_before']
GLOW = 144
ELEMENTS = ('physical', 'fire', 'ice', 'energy', 'earth', 'death', 'holy', 'arcane')
# element -> core, light, rim, glow (RGB)
PALETTES = {
    'physical': ((255, 250, 236), (214, 204, 186), (128, 116, 102), (182, 168, 148)),
    'fire': ((255, 250, 220), (255, 196, 84), (214, 74, 26), (255, 132, 44)),
    'ice': ((250, 255, 255), (176, 230, 255), (58, 138, 214), (122, 196, 255)),
    'energy': ((255, 255, 255), (188, 226, 255), (58, 116, 246), (104, 166, 255)),
    'earth': ((246, 255, 216), (168, 214, 92), (74, 126, 40), (128, 182, 64)),
    'death': ((240, 230, 255), (176, 132, 236), (86, 40, 148), (132, 82, 206)),
    'holy': ((255, 255, 236), (255, 232, 140), (226, 150, 34), (255, 204, 92)),
    'arcane': ((255, 240, 255), (236, 160, 255), (150, 52, 196), (204, 110, 246)),
}
# a missile's one-byte fallback by element (the rule of gen_spellcraft3_fx.py FALLBACK_BY_TAG)
FALLBACK_BY_ELEMENT = {'fire': 4, 'energy': 5, 'death': 11, 'ice': 29, 'earth': 30, 'holy': 31, 'arcane': 36, 'physical': 10}
RECIPES = ('burst', 'ring', 'pulse', 'sigil', 'slash', 'pillar', 'orb')   # orb: the missile recipe
FIELDS = ['id', 'name', 'kind', 'recipe', 'element', 'w', 'h', 'phases', 'ms', 'seed', 'dx', 'dy', 'size', 'note']
NAME = re.compile(r'^nsf_[a-z]+_[a-z0-9_]+$')


# ------------------------------------------------------------------------------------------------------- specs
def line_key(line):
    return NS.CFG['lines'][line]['key']


def load_spec(line, folder=SPECS):
    """the ROWS of a line's spec module (a missing module is a line with no rows yet)"""
    path = os.path.join(folder, line_key(line) + '.py')
    if not os.path.isfile(path):
        return []
    spec = importlib.util.spec_from_file_location('nsf_' + line_key(line), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if getattr(mod, 'LINE', None) != line:
        raise SystemExit('%s: LINE is %r, not %r' % (path, getattr(mod, 'LINE', None), line))
    return [dict(r) for r in mod.ROWS]


def assign(line, rows):
    """the rows with their ids: effects from the line's effect block, missiles from its missile block, in spec order"""
    r = NS.CFG['lines'][line]
    nxt = {'effect': r['fx'][0], 'missile': r['missiles'][0]}
    out = []
    for row in rows:
        row = dict(row)
        row['id'] = nxt[row['kind']]
        nxt[row['kind']] += 1
        out.append(row)
    return out


def row_errors(line, rows):
    """the problems of a line's rows (an empty list when sound)"""
    bad = []
    r = NS.CFG['lines'][line]
    key = line_key(line)
    names = set()
    for row in rows:
        n = row.get('name', '?')
        if not NAME.match(n) or not n.startswith('nsf_%s_' % key):
            bad.append('%s: a name is nsf_%s_<word>' % (n, key))
        if n in names:
            bad.append('%s: twice' % n)
        names.add(n)
        if row.get('kind') not in ('effect', 'missile'):
            bad.append('%s: kind effect or missile' % n)
            continue
        if row.get('recipe') not in RECIPES or (row['recipe'] == 'orb') != (row['kind'] == 'missile'):
            bad.append('%s: recipe %s (a missile is an orb, an effect one of the others)' % (n, row.get('recipe')))
        if row.get('element') not in ELEMENTS:
            bad.append('%s: element %s' % (n, row.get('element')))
        lo, hi = r['fx'] if row['kind'] == 'effect' else r['missiles']
        if 'id' in row and not lo <= row['id'] <= hi:
            bad.append('%s: id %d outside the %s block %d-%d' % (n, row['id'], line, lo, hi))
        w, h, ph = row.get('w', 1), row.get('h', 1), row.get('phases', 0)
        if row['kind'] == 'effect' and not (1 <= w <= 4 and 1 <= h <= 4 and 4 <= ph <= 12):
            bad.append('%s: an effect is 1-4 x 1-4 tiles and 4-12 frames' % n)
        if row['kind'] == 'missile' and not (w == 1 and h == 1 and 1 <= ph <= 4 and row.get('dx', 0) == 0 and row.get('dy', 0) == 0):
            bad.append('%s: a missile is 1 x 1, 1-4 frames, no offset' % n)
        if not 50 <= row.get('ms', 0) <= 200:
            bad.append('%s: ms 50-200' % n)
        if not 0.4 <= row.get('size', 0) <= 1.0:
            bad.append('%s: size 0.4-1.0' % n)
        if not (0 <= row.get('dx', 0) < w and 0 <= row.get('dy', 0) < h):
            bad.append('%s: dx, dy inside the canvas' % n)
        if not isinstance(row.get('seed'), int):
            bad.append('%s: a whole number seed' % n)
        if not row.get('note'):
            bad.append('%s: a note' % n)
    return bad


# ------------------------------------------------------------------------------------------------------- drawing
def _put(img, x, y, rgb, a):
    """one pixel; a stronger alpha wins, an equal alpha keeps the brighter colour"""
    h, w = img.shape[:2]
    x, y = int(round(x)), int(round(y))
    if 0 <= x < w and 0 <= y < h:
        if a > img[y, x, 3] or (a == img[y, x, 3] and sum(rgb) > int(img[y, x, :3].sum())):
            img[y, x, :3] = rgb
            img[y, x, 3] = a


def _disc(img, cx, cy, r, rgb, a):
    for y in range(int(cy - r - 1), int(cy + r + 2)):
        for x in range(int(cx - r - 1), int(cx + r + 2)):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                _put(img, x, y, rgb, a)


def _ellipse_ring(img, cx, cy, rx, thick, rgb, a, squash=0.5):
    """a ring on the floor: the oblique view draws a circle as an ellipse half as high as wide"""
    ry = max(rx * squash, 0.5)
    steps = max(16, int(rx * 8))
    for i in range(steps):
        t = 2 * math.pi * i / steps
        for k in range(thick):
            _put(img, cx + (rx - k) * math.cos(t), cy + (ry - k * squash) * math.sin(t), rgb, a)


def frames(row):
    """the frames of a row: a list of H x W x 4 uint8 arrays (a missile: 9 patterns x phases, west/centre/east by north/centre/south)"""
    import numpy as np
    pal = PALETTES[row['element']]
    core, light, rim, glow = pal
    w, h, ph = row['w'] * 32, row['h'] * 32, row['phases']
    rnd = random.Random(row['seed'])
    size = row['size']
    # the target point: where a creature's feet are on the target tile (the tile at the send offset from the bottom right)
    tx = w - 32 * (1 + row.get('dx', 0)) + 16
    ty = h - 32 * (1 + row.get('dy', 0)) + 20
    out = []
    recipe = row['recipe']
    if recipe == 'orb':
        for py in range(3):
            for px in range(3):
                vx, vy = px - 1, py - 1
                n = math.hypot(vx, vy) or 1
                for f in range(ph):
                    img = np.zeros((h, w, 4), np.uint8)
                    r = 3 + 3 * size + (f % 2)
                    for k in range(1, 6):   # the tail, behind the flight
                        _disc(img, 16 - vx / n * k * 2.2, 16 - vy / n * k * 2.2, max(r - k * 0.9, 0.6), glow, GLOW)
                    _disc(img, 16, 16, r, rim, 255)
                    _disc(img, 16, 16, r - 1.5, light, 255)
                    _disc(img, 16 - 1, 16 - 1, max(r - 3, 0.8), core, 255)
                    out.append(img)
        return out
    reach = min(w, h) * 0.5 * size
    sparks = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(0.4, 1.0)) for _ in range(6 + int(10 * size))]
    for f in range(ph):
        img = np.zeros((h, w, 4), np.uint8)
        t = f / max(ph - 1, 1)                       # 0 .. 1 over the play
        live = f < ph - 1                            # the last frame is empty: a one-shot ends empty
        if recipe == 'burst' and live:
            r = 2 + reach * t
            _disc(img, tx, ty - 4, max(reach * (1 - t) * 0.5, 1), core if t < 0.4 else light, 255)
            _ellipse_ring(img, tx, ty, r, 2, rim, 255)
            _ellipse_ring(img, tx, ty, r + 2, 1, glow, GLOW)
            for ang, sp in sparks:
                d = r * sp * 1.2
                _put(img, tx + d * math.cos(ang), ty - 4 + d * math.sin(ang) * 0.5 - 6 * t, light, 255)
        elif recipe == 'ring' and live:
            _ellipse_ring(img, tx, ty, 3 + reach * t, 2, light, 255)
            _ellipse_ring(img, tx, ty, 2 + reach * t, 1, rim, 255)
        elif recipe == 'pulse' and live:
            for k in range(2):
                r = (reach * (t + k * 0.5)) % reach + 2
                _ellipse_ring(img, tx, ty, r, 1, light if k == 0 else rim, 255)
            _disc(img, tx, ty - 2, 2 + 2 * size, glow, GLOW)
        elif recipe == 'sigil' and live:
            r = reach * min(1.0, 0.4 + t)
            _ellipse_ring(img, tx, ty, r, 1, rim, 255)
            for i in range(5):                        # a star of five points on the floor
                a1, a2 = 2 * math.pi * i / 5 + t, 2 * math.pi * (i + 2) / 5 + t
                for s in range(20):
                    q = s / 19
                    _put(img, tx + r * ((1 - q) * math.cos(a1) + q * math.cos(a2)),
                         ty + r * 0.5 * ((1 - q) * math.sin(a1) + q * math.sin(a2)), light, 255)
        elif recipe == 'slash' and live:
            arc = math.pi * 0.9 * min(1.0, t * 1.6)
            for s in range(40):
                a = -math.pi * 0.45 + arc * s / 39
                for k in range(3):
                    rr = reach - k
                    _put(img, tx + rr * math.cos(a), ty - 8 + rr * math.sin(a) * 0.6, (core, light, rim)[k], 255)
            _put(img, tx, ty - 8, glow, GLOW)
        elif recipe == 'pillar' and live:
            top = ty - (h - 8) * min(1.0, t * 2)
            half = 2 + 3 * size * (1 - abs(0.5 - t))
            for y in range(int(top), int(ty)):
                for x in range(int(tx - half), int(tx + half) + 1):
                    _put(img, x, y, core if abs(x - tx) < half / 2 else light, 255)
                _put(img, tx - half - 1, y, glow, GLOW)
                _put(img, tx + half + 1, y, glow, GLOW)
            _ellipse_ring(img, tx, ty, half + 3, 1, rim, 255)
        out.append(img)
    return out


def strip(row):
    """the frames side by side (a missile: its 9 patterns of phases frames each, row by row), transparent pixels black"""
    import numpy as np
    fr = frames(row)
    if row['kind'] == 'missile':
        ph = row['phases']
        rows = [np.concatenate([fr[(py * 3 + px) * ph + f] for px in range(3) for f in range(ph)], axis=1) for py in range(3)]
        s = np.concatenate(rows, axis=0)
    else:
        s = np.concatenate(fr, axis=1)
    s = s.copy()
    s[s[..., 3] == 0] = 0
    return s


def digest(arr):
    return hashlib.sha256(arr.tobytes() + str(arr.shape).encode()).hexdigest()[:16]


def strip_errors(row, s):
    """the look rules on a drawn strip: alpha 0 / 144 / 255 only, something drawn, an effect ends empty"""
    import numpy as np
    bad = []
    if set(np.unique(s[..., 3]).tolist()) - {0, GLOW, 255}:
        bad.append('%s: alpha other than 0, %d, 255' % (row['name'], GLOW))
    if not (s[..., 3] > 0).any():
        bad.append('%s: nothing drawn' % row['name'])
    if row['kind'] == 'effect':
        last = s[:, -row['w'] * 32:]
        if (last[..., 3] > 0).any():
            bad.append('%s: a one-shot effect ends empty' % row['name'])
    return bad


# ------------------------------------------------------------------------------------------------------- tables
def table_path(line, folder=ART):
    return os.path.join(folder, line_key(line) + '.csv')


def sums_path(line, folder=ART):
    return os.path.join(folder, line_key(line) + '.sums')


def table_text(rows):
    lines = [','.join(FIELDS)]
    for r in rows:
        lines.append(','.join(str(r.get(k, '')).replace(',', ';') for k in FIELDS))
    return '\n'.join(lines) + '\n'


def sums_text(rows):
    return ''.join('%s %s\n' % (r['name'], digest(strip(r))) for r in rows)


def read_table(line, folder=ART):
    p = table_path(line, folder)
    if not os.path.isfile(p):
        return []
    out = []
    for r in csv.DictReader(open(p, encoding='utf-8')):
        row = dict(r)
        for k in ('id', 'w', 'h', 'phases', 'ms', 'seed', 'dx', 'dy'):
            row[k] = int(row[k])
        row['size'] = float(row['size'])
        out.append(row)
    return out


def all_rows(folder=ART):
    out = []
    for line in NS.CFG['line_order']:
        out += [dict(r, line=line) for r in read_table(line, folder)]
    return out


# ------------------------------------------------------------------------------------------------------- server files
def lua_text(rows):
    L = ['-- GENERATED by client/tools/sprites/gen_new_spell_fx.py from art_import/new_spell_fx/*.csv (O982). Do not edit by hand.',
         '-- The effects and missiles of the new spells of every class, drawn by code (our own art), in client pair %d:' % PAIR,
         '-- effects %d-%d and missiles %d-%d, a block of 64 effects and 8 missiles a line (new_spells_config.lua lines).' % (
             FX_BEFORE + 1, NS.CFG['lines'][NS.CFG['line_order'][-1]]['fx'][1], MISSILES_BEFORE + 1,
             NS.CFG['lines'][NS.CFG['line_order'][-1]]['missiles'][1]),
         '-- effects: dx, dy the send offset; ms the whole play. missiles: fb the one-byte fallback of a client without 16-bit',
         '-- missiles (O737). data/lib/chaos_new_spell_fx.lua sends them only when config.lua chaosClientPair is %d or more.' % PAIR,
         'ChaosNewSpellFxIds = {',
         '\tpair = %d,' % PAIR,
         '\teffects = {']
    for r in rows:
        if r['kind'] == 'effect':
            L.append('\t\t%s = {id = %d, dx = %d, dy = %d, ms = %d, el = "%s", line = "%s"},' % (
                r['name'], r['id'], r['dx'], r['dy'], r['ms'] * r['phases'], r['element'], r['line']))
    L += ['\t},', '\tmissiles = {']
    for r in rows:
        if r['kind'] == 'missile':
            L.append('\t\t%s = {id = %d, fb = %d, el = "%s", line = "%s"},' % (
                r['name'], r['id'], FALLBACK_BY_ELEMENT[r['element']], r['element'], r['line']))
    L += ['\t},', '}']
    return '\n'.join(L) + '\n'


def tags_text(rows, text=None):
    """spell_fx_elements.csv with this step's effect rows (id, name, element) in id order, the other rows as they are"""
    if text is None:
        text = open(TAGS, encoding='utf-8', newline='').read()
    lines = text.splitlines()
    keep = [l for l in lines[1:] if not (l.split(',')[1:2] and l.split(',')[1].startswith('nsf_'))]
    mine = ['%d,%s,%s' % (r['id'], r['name'], r['element']) for r in rows if r['kind'] == 'effect']
    return '\n'.join(lines[:1] + sorted(keep + mine, key=lambda l: int(l.split(',')[0]))) + '\n'


def ids(check_only, quiet=False, folder=ART):
    rows = all_rows(folder)
    want = {LUA: lua_text(rows), TAGS: tags_text(rows)}
    bad = 0
    for p, text in want.items():
        have = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else None
        if check_only:
            if not quiet:
                print(os.path.relpath(p, ROOT) + (': up to date' if have == text else ': OUT OF DATE (run gen_new_spell_fx.py ids)'))
            bad += have != text
        elif have != text:
            open(p, 'w', encoding='utf-8', newline='\n').write(text)
            print('wrote', os.path.relpath(p, ROOT))
    return 1 if bad else 0


def write_tables(lines, specs=SPECS, folder=ART, quiet=False):
    os.makedirs(folder, exist_ok=True)
    for line in lines:
        rows = assign(line, load_spec(line, specs))
        bad = row_errors(line, rows)
        if bad:
            raise SystemExit('\n'.join(bad))
        for p, t in ((table_path(line, folder), table_text(rows)), (sums_path(line, folder), sums_text(rows))):
            open(p, 'w', encoding='utf-8', newline='\n').write(t)
            if not quiet:
                print('wrote', os.path.relpath(p, ROOT))


def check(quiet=False, specs=SPECS, folder=ART):
    errs = []
    for line in NS.CFG['line_order']:
        rows = assign(line, load_spec(line, specs))
        errs += row_errors(line, rows)
        key = line_key(line)
        if not os.path.isfile(table_path(line, folder)) or not os.path.isfile(sums_path(line, folder)):
            errs.append('art_import/new_spell_fx/%s.csv and .sums are missing (run gen_new_spell_fx.py table)' % key)
            continue
        have = open(table_path(line, folder), encoding='utf-8').read()
        if have != table_text(rows):
            errs.append('art_import/new_spell_fx/%s.csv is not the table of its spec (run gen_new_spell_fx.py table)' % key)
        if rows:
            try:
                sums = sums_text(rows)
            except ImportError:
                errs.append('numpy is needed to draw the rows')
                continue
            if open(sums_path(line, folder), encoding='utf-8').read() != sums:
                errs.append('art_import/new_spell_fx/%s.sums: the script draws other pixels (run gen_new_spell_fx.py table)' % key)
            for r in rows:
                errs += strip_errors(r, strip(r))
        elif open(sums_path(line, folder), encoding='utf-8').read() != '':
            errs.append('art_import/new_spell_fx/%s.sums lists rows the spec has not' % key)
    if folder == ART and ids(True, quiet=True, folder=folder):
        errs.append('chaos_new_spell_fx_ids.lua or the nsf_ tags are out of date (run gen_new_spell_fx.py ids)')
    for e in errs if not quiet else []:
        print('FAIL', e)
    if not quiet:
        rows = all_rows(folder)
        print('new spell fx: %d effects and %d missiles over %d lines, pair %d, %s' % (
            sum(r['kind'] == 'effect' for r in rows), sum(r['kind'] == 'missile' for r in rows), len(NS.CFG['line_order']),
            PAIR, 'OK' if not errs else '%d problem(s)' % len(errs)))
    return 1 if errs else 0


def sheets(out, lines):
    from PIL import Image
    os.makedirs(out, exist_ok=True)
    for line in lines:
        for r in assign(line, load_spec(line)):
            Image.fromarray(strip(r)).save(os.path.join(out, r['name'] + '.png'))
            print(r['name'])
    return 0


def live(dat_path, spr_path, folder=ART):
    """the pair holds every row at its id: size, frames, time and the pixels of the sums"""
    import numpy as np
    sys.path.insert(0, HERE)
    from datspr import Dat, Spr
    from import_vfx import render_back
    dat, spr = Dat(dat_path), Spr(spr_path)
    errs = []
    last = NS.CFG['lines'][NS.CFG['line_order'][-1]]
    if len(dat.effects) < last['fx'][1] or len(dat.missiles) < last['missiles'][1]:
        errs.append('the pair has %d effects and %d missiles, pair %d has %d and %d' % (
            len(dat.effects), len(dat.missiles), PAIR, last['fx'][1], last['missiles'][1]))
    n = 0
    for line in NS.CFG['line_order'] if not errs else []:
        sums = dict(l.split() for l in open(sums_path(line, folder), encoding='utf-8').read().splitlines() if l.strip())
        for r in read_table(line, folder):
            n += 1
            t = (dat.effects if r['kind'] == 'effect' else dat.missiles)[r['id'] - 1]
            if (t.w, t.h, t.phases) != (r['w'], r['h'], r['phases']):
                errs.append('%s: size or frames differ at %d' % (r['name'], r['id']))
                continue
            back = render_back(t, spr, 1)
            if r['kind'] == 'effect':
                s = np.concatenate([back[(f, 0, 0, 0)] for f in range(r['phases'])], axis=1)
            else:
                s = np.concatenate([np.concatenate([back[(f, px, py, 0)] for px in range(3) for f in range(r['phases'])], axis=1)
                                    for py in range(3)], axis=0)
            s = s.copy()
            s[s[..., 3] == 0] = 0
            if digest(s) != sums.get(r['name']):
                errs.append('%s: pixels differ from the sum' % r['name'])
    for e in errs:
        print('FAIL', e)
    print('new spell fx live: %d rows, %s' % (n, 'OK' if not errs else '%d problem(s)' % len(errs)))
    return 1 if errs else 0


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    cmd, rest = argv[0], argv[1:]
    if cmd == 'check':
        return check()
    if cmd == 'table':
        write_tables(rest or NS.CFG['line_order'])
        return 0
    if cmd == 'ids':
        return ids('--check' in rest)
    if cmd == 'sheets' and rest:
        return sheets(rest[0], rest[1:] or NS.CFG['line_order'])
    if cmd == 'live' and len(rest) == 2:
        return live(rest[0], rest[1])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
