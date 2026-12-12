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
FIELDS = ['id', 'name', 'kind', 'recipe', 'form', 'element', 'w', 'h', 'phases', 'ms', 'seed', 'dx', 'dy', 'size', 'note']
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
        row['form'] = form_of(row)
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
        fm = form_of(row)
        if fm not in FORMS or (fm in MISSILE_FORMS) != (row['kind'] == 'missile'):
            bad.append('%s: form %s (a missile takes one of %s)' % (n, fm, ', '.join(MISSILE_FORMS)))
        if row.get('tone') and row['tone'] not in RAMPS:
            bad.append('%s: tone %s' % (n, row['tone']))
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
# The art pass of O982 (owner: "good art quality for the new spells"). A frame is painted as two float fields: the density d (how
# much is there: under DENS_GLOW nothing, up to DENS_SOLID the one glow level 144, above it the body at 255) and the heat k (0 the
# darkest shade of the element's ramp, 1 its hot core). Shapes paint both (blob, stroke, shard, band, glow), lit from the top left;
# a grain of 2-3 px clusters moves the heat and the edge a little, so the forms carry texture; the heat picks one of the eight
# colours of the element's ramp (hue-shifted: cool shadows, warm lights, a hot element-coloured core, never a white disc); a
# selective rim darkens the lower right edge of the body, lone specks are merged. A row's form (FORMS) is its silhouette and motion:
# shards fly and turn, flames lick up, dust rolls out, bolts strike from above, rays turn, wisps curl up, a slash sweeps its arc
# from frame 0 and leaves a fading trail, a pillar tapers up with rising motes, a ring is a filled band that throws debris, a sigil
# is drawn as glyph strokes and breaks into motes. Missiles: hard alpha, a dark rim, a head, a body and a tail on the heading of
# each of the 9 patterns of the missile (gen_spellcraft3_fx.py pattern order).
DENS_GLOW, DENS_SOLID = 0.24, 0.5
# element -> 8 colours from the deepest shade to the hot core (hue-shifted: shadows cool, lights warm)
RAMPS = {
    'physical': ((30, 28, 42), (56, 54, 68), (86, 84, 92), (118, 114, 116), (152, 146, 140), (186, 178, 164), (214, 206, 186),
                 (238, 230, 206)),
    'fire': ((58, 14, 34), (112, 22, 24), (170, 42, 18), (214, 78, 20), (240, 122, 28), (250, 168, 50), (255, 206, 92),
             (255, 234, 150)),
    'ice': ((20, 24, 74), (30, 56, 122), (40, 96, 170), (62, 140, 208), (100, 184, 234), (148, 216, 248), (190, 238, 255),
            (222, 250, 255)),
    'energy': ((22, 16, 80), (34, 38, 140), (44, 76, 206), (64, 120, 244), (100, 166, 255), (146, 204, 255), (190, 228, 255),
               (222, 242, 255)),
    'earth': ((30, 28, 18), (54, 56, 22), (78, 92, 28), (104, 128, 38), (136, 162, 50), (172, 194, 72), (208, 220, 108),
              (234, 238, 156)),
    'death': ((20, 10, 34), (44, 18, 64), (74, 30, 104), (106, 48, 142), (140, 78, 182), (174, 116, 214), (204, 160, 238),
              (228, 202, 250)),
    'holy': ((84, 36, 22), (136, 70, 20), (186, 110, 24), (222, 152, 36), (244, 192, 64), (252, 220, 106), (255, 238, 156),
             (255, 248, 202)),
    'arcane': ((36, 12, 54), (72, 20, 98), (114, 34, 144), (154, 58, 186), (192, 92, 222), (220, 134, 244), (238, 180, 255),
               (248, 214, 255)),
    'blood': ((36, 8, 22), (78, 12, 24), (124, 18, 26), (168, 30, 32), (204, 52, 40), (230, 86, 58), (246, 130, 92),
              (252, 178, 140)),
}
PALETTES = {el: (RAMPS[el][7], RAMPS[el][6], RAMPS[el][3], RAMPS[el][5]) for el in ELEMENTS}   # core, light, rim, glow (legacy)

# a form is the silhouette and the motion of a row; the recipe gives a default, the words of the name and the note choose
FORMS = ('sparks', 'dust', 'shards', 'splash', 'flame', 'bones', 'rays', 'wisps', 'crack', 'bolt', 'leaves', 'smoke', 'face',
         'shield', 'points', 'glint', 'implode', 'shock', 'flamering', 'marks', 'aura', 'orbit', 'mist', 'drip', 'bubbles',
         'glyph', 'reticle', 'chains', 'square', 'arc', 'claw', 'cross', 'crescent', 'wings', 'streak', 'whirl', 'column', 'beam',
         'spikes', 'hand', 'threads', 'wall', 'rise',
         'arrow', 'bolt_shot', 'dart', 'orb', 'shard_shot', 'spark_orb', 'meteor', 'bone_shot', 'wraith', 'spear', 'wheel',
         'chain', 'anvil', 'shield_shot', 'hawk', 'ray', 'flame_bolt')
MISSILE_FORMS = FORMS[FORMS.index('arrow'):]
DEFAULT_FORM = {
    'burst': {'physical': 'sparks', 'fire': 'flame', 'ice': 'shards', 'energy': 'bolt', 'earth': 'crack', 'death': 'wisps',
              'holy': 'rays', 'arcane': 'leaves'},
    'ring': 'shock', 'pulse': 'aura', 'sigil': 'glyph', 'slash': 'arc', 'pillar': 'column', 'orb': 'orb',
}
# (recipe or '*', words, form): the first whose word is in the name or the note
FORM_WORDS = [
    ('orb', ('fire bolt', 'ember'), 'flame_bolt'), ('orb', ('meteor',), 'meteor'), ('orb', ('ice bolt', 'needle', 'glass'), 'shard_shot'),
    ('orb', ('static', 'energy bolt'), 'spark_orb'), ('orb', ('arrow',), 'arrow'), ('orb', ('ray of sun',), 'ray'),
    ('orb', ('black bolt', 'heavy bolt', 'long bolt', 'sparks'), 'bolt_shot'), ('orb', ('dart', 'kunai'), 'dart'),
    ('orb', ('bone',), 'bone_shot'), ('orb', ('wraith',), 'wraith'), ('orb', ('spear',), 'spear'), ('orb', ('wheel',), 'wheel'),
    ('orb', ('chain',), 'chain'), ('orb', ('anvil',), 'anvil'), ('orb', ('shield',), 'shield_shot'), ('orb', ('hawk',), 'hawk'),
    ('ring', ('implode',), 'implode'), ('ring', ('flame', 'roar'), 'flamering'), ('ring', ('feather', 'paw', 'leaves', 'brush'), 'marks'),
    ('ring', ('mist', 'threads', 'swirl'), 'orbit'),
    ('sigil', ('reticle',), 'reticle'), ('sigil', ('chain', 'ribbon', 'cage'), 'chains'), ('sigil', ('square', 'frame', 'bones in a circle'), 'square'),
    ('sigil', ('crack',), 'crack'),
    ('slash', ('claw',), 'claw'), ('slash', ('cross', 'cuts round'), 'cross'), ('slash', ('crescent', 'moon'), 'crescent'),
    ('slash', ('wings',), 'wings'), ('slash', ('streak', 'wind', 'trail', 'glint'), 'streak'), ('slash', ('spin', 'whirl'), 'whirl'),
    ('slash', ('crack',), 'crack'),
    ('pillar', ('hand',), 'hand'), ('pillar', ('spike',), 'spikes'), ('pillar', ('from above', 'falls from', 'sunbeam', 'bolt strikes'), 'beam'),
    ('pillar', ('wall',), 'wall'), ('pillar', ('streak',), 'rise'), ('pillar', ('threads', 'notes', 'drops rise', 'scent', 'sparks', 'breaths'), 'threads'),
    ('pulse', ('drip', 'venom'), 'drip'), ('pulse', ('bubble',), 'bubbles'), ('pulse', ('mist', 'breath', 'fog', 'smoke'), 'mist'),
    ('pulse', ('points', 'turn round', 'spiral', 'eyes'), 'orbit'), ('pulse', ('lines', 'footprints', 'plates', 'splinters'), 'marks'),
    ('burst', ('splinter', 'bone'), 'bones'), ('burst', ('skull', 'face', 'wraith', 'image strikes'), 'face'),
    ('burst', ('shield',), 'shield'), ('burst', ('points', 'seal'), 'points'), ('burst', ('glint',), 'glint'),
    ('burst', ('lightning', 'spark'), 'sparks'), ('burst', ('shard', 'shatter', 'hail', 'kaleido', 'thorn', 'chips'), 'shards'),
    ('burst', ('petal', 'feather', 'lotus'), 'leaves'), ('burst', ('dust', 'powder', 'puff', 'smoke', 'snow', 'mist'), 'dust'),
    ('burst', ('rubble', 'crater', 'stones', 'crack', 'quake'), 'crack'), ('burst', ('ember', 'flame', 'magma', 'meteor', 'fire'), 'flame'),
    ('burst', ('drop', 'blood', 'venom', 'splash'), 'splash'), ('burst', ('gate', 'sun', 'light', 'dawn'), 'rays'),
    ('burst', ('shadow', 'void', 'hollow', 'dark'), 'wisps'),
]
TONE_WORDS = ('blood', 'red maelstrom', 'drops')   # a physical or fire row about blood takes the blood ramp


def form_of(row):
    if row.get('form'):
        return row['form']
    text = (row.get('name', '') + ' ' + row.get('note', '')).lower().replace('_', ' ')
    rec = row.get('recipe')
    for r, words, form in FORM_WORDS:
        if r == rec and any(w in text for w in words):
            return form
    d = DEFAULT_FORM.get(rec, 'sparks')
    return d.get(row.get('element'), 'sparks') if isinstance(d, dict) else d


def ramp_of(row):
    if row.get('tone'):
        return RAMPS[row['tone']]
    text = (row.get('name', '') + ' ' + row.get('note', '')).lower()
    if row.get('element') in ('physical', 'fire') and any(w in text for w in TONE_WORDS):
        return RAMPS['blood']
    if row.get('element') == 'physical' and form_of(row) == 'sparks':   # struck iron throws hot sparks
        return RAMPS['fire']
    return RAMPS[row['element']]


def _noise(rs, h, w, cell):
    """value noise in -1..1 of clusters about `cell` px"""
    import numpy as np
    gh, gw = h // cell + 3, w // cell + 3
    g = rs.uniform(-1, 1, (gh, gw)).astype(np.float32)
    y = np.arange(h, dtype=np.float32) / cell
    x = np.arange(w, dtype=np.float32) / cell
    y0, x0 = y.astype(int), x.astype(int)
    fy, fx = (y - y0)[:, None], (x - x0)[None, :]
    a = g[y0][:, x0]
    b = g[y0][:, x0 + 1]
    c = g[y0 + 1][:, x0]
    d = g[y0 + 1][:, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


class Cv:
    """the two fields of a frame and the shapes that paint them"""

    def __init__(self, w, h):
        import numpy as np
        self.np = np
        self.w, self.h = w, h
        self.d = np.zeros((h, w), np.float32)
        self.k = np.zeros((h, w), np.float32)
        self.Y, self.X = np.mgrid[0:h, 0:w].astype(np.float32)

    def paint(self, d, k):
        np = self.np
        d = np.clip(d, 0, 1)
        k = np.broadcast_to(np.asarray(k, np.float32), d.shape)
        take = (d > 0.02) & (d >= self.d * 0.85)
        self.k = np.where(take, k, self.k)
        self.d = np.maximum(self.d, d)

    def blob(self, cx, cy, rx, ry, k, d=1.0, shade=0.3, soft=0.35):
        np = self.np
        u, v = (self.X - cx) / max(rx, 0.6), (self.Y - cy) / max(ry, 0.6)
        r = np.sqrt(u * u + v * v)
        dd = np.clip((1 - r) / soft, 0, 1) * d
        lu, lv = u + 0.5, v + 0.5
        sh = 1 - np.clip(np.sqrt(lu * lu + lv * lv) / 1.5, 0, 1)
        self.paint(dd, k * (1 - shade) + k * shade * 2 * sh)

    def glow(self, cx, cy, rx, ry, k, d=0.42):
        np = self.np
        u, v = (self.X - cx) / max(rx, 0.6), (self.Y - cy) / max(ry, 0.6)
        r = np.sqrt(u * u + v * v)
        self.paint(np.clip((1 - r) * 3, 0, 1) * min(d, 0.46), k)

    def stroke(self, pts, w0, w1, k0, k1, d=1.0):
        """a polyline whose half width goes from w0 to w1 and heat from k0 to k1; the centre line is hotter"""
        np = self.np
        if len(pts) < 2:
            return
        segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        lens = [max(math.hypot(b[0] - a[0], b[1] - a[1]), 1e-3) for a, b in segs]
        tot = sum(lens)
        best = np.full(self.d.shape, 1e9, np.float32)
        sval = np.zeros(self.d.shape, np.float32)
        acc = 0.0
        for (a, b), L in zip(segs, lens):
            vx, vy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            px, py = self.X - a[0], self.Y - a[1]
            tt = np.clip(px * vx + py * vy, 0, L)
            dist = np.hypot(px - tt * vx, py - tt * vy)
            s = (acc + tt) / tot
            wl = w0 + (w1 - w0) * s
            rel = dist / np.maximum(wl, 0.3)
            upd = rel < best
            best = np.where(upd, rel, best)
            sval = np.where(upd, s, sval)
            acc += L
        wl = w0 + (w1 - w0) * sval
        dd = np.clip((1 - best) * np.maximum(wl, 0.5) / 0.7, 0, 1) * d
        kk = (k0 + (k1 - k0) * sval) * (0.78 + 0.22 * np.clip(1 - best, 0, 1))
        self.paint(dd, kk)

    def shard(self, cx, cy, ang, length, width, k, d=1.0):
        """a crystal kite: the tip ahead, the lit facet on the upper left"""
        np = self.np
        c, s = math.cos(ang), math.sin(ang)
        px, py = self.X - cx, self.Y - cy
        along = px * c + py * s
        across = -px * s + py * c
        front, back = length * 0.62, length * 0.38
        half = width * 0.5
        lim = np.where(along >= 0, half * (1 - along / front), half * (1 + along / back))
        inside = (along > -back) & (along < front) & (np.abs(across) < lim)
        edge = np.clip((lim - np.abs(across)) / 0.9, 0, 1)
        nx, ny = -s, c                                  # the side whose normal faces up-left is lit
        lit = (nx * -1 + ny * -1) > 0
        side = np.where((across > 0) == lit, 1.18, 0.72)
        kk = k * side * (0.85 + 0.15 * np.clip(along / front, -1, 1))
        self.paint(np.where(inside, edge * d, 0), kk)

    def band(self, cx, cy, r, th, k, d=1.0, squash=0.5, wob=0.0, ph=0.0, a0=None, a1=None):
        """a ring on the floor (the oblique view halves its height), thickness moved by a wobble round it"""
        np = self.np
        if r <= 0.5:
            return
        ux, uy = self.X - cx, (self.Y - cy) / squash
        rr = np.hypot(ux, uy)
        a = np.arctan2(uy, ux)
        tl = th * (1 + wob * (0.6 * np.sin(3 * a + ph) + 0.4 * np.sin(7 * a + 2.3 * ph)))
        dist = np.abs(rr - r) * np.where(np.abs(uy) > 0, 1.0, 1.0)
        dd = np.clip((tl - dist) / 0.8, 0, 1) * d
        if a0 is not None:
            aa = (a - a0) % (2 * math.pi)
            dd = np.where(aa <= (a1 - a0) % (2 * math.pi), dd, 0)
        kk = k * (1.12 - 0.3 * np.clip((rr - r) / max(th, 0.5) * 0.5 + 0.5, 0, 1)) * (1 - 0.15 * (np.sin(a) < 0))
        self.paint(dd, kk)

    def star4(self, cx, cy, size, k, ang=0.0):
        for q in range(2):
            a = ang + q * math.pi / 2
            dx, dy = math.cos(a) * size, math.sin(a) * size
            self.stroke([(cx - dx, cy - dy), (cx, cy), (cx + dx, cy + dy)], 0.4, 0.4, k * 0.8, k * 0.8)
            self.stroke([(cx - dx, cy - dy), (cx, cy)], 0.3, 1.5, k * 0.75, k)
            self.stroke([(cx, cy), (cx + dx, cy + dy)], 1.5, 0.3, k, k * 0.75)


def _ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 2


def _fade(t, start):
    return 1.0 - min(max((t - start) / max(1e-3, 1 - start), 0.0), 1.0)


def _parts(rnd, n, spread=1.0):
    """n particles: angle, speed, lift, size, phase"""
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + rnd.uniform(-0.35, 0.35) * spread) / n
        out.append((a, rnd.uniform(0.6, 1.0), rnd.uniform(0.3, 1.0), rnd.uniform(0.7, 1.2), rnd.uniform(0, 2 * math.pi)))
    return out


# ---------------------------------------------------------------------- effect forms: draw(cv, c, t) with c the row's context
def _f_sparks(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    if t < 0.34:
        q = 1 - t / 0.34
        cv.glow(cx, cy, R * 0.9 * (0.6 + q * 0.4), R * 0.7, 0.55)
        cv.star4(cx, cy, R * (0.45 + 0.4 * q), 0.95, ang=c['spin'])
        cv.blob(cx, cy, R * 0.28 * q + 1.6, R * 0.24 * q + 1.4, 0.9)
    for a, sp, lift, sz, _ in c['P']:
        p = R * (0.2 + 0.85 * _ease(t)) * sp
        hx = cx + math.cos(a) * p
        hy = cy + math.sin(a) * p * 0.7 - lift * 4 * t + 9 * t * t
        L = R * 0.55 * (1 - t) + 3
        tx, ty = hx - math.cos(a) * L, hy - math.sin(a) * L * 0.7 + 3 * t
        cv.stroke([(tx, ty), (hx, hy)], 0.5, (1.9 - 0.8 * t) * sz, 0.45, 0.97)
        cv.blob(hx, hy, 1.3 * sz * (1 - 0.4 * t) + 0.5, 1.3 * sz * (1 - 0.4 * t) + 0.5, 0.97)
    cv.band(c['tx'], c['ty'], R * (0.35 + 0.6 * _ease(t)), 1.3 * _fade(t, 0.5) + 0.3, 0.45, d=0.45)


def _f_glint(cv, c, t):
    cx, cy, R = c['cx'], c['cy'] - 2, c['R']
    s = math.sin(math.pi * min(1.0, t * 1.15))
    cv.glow(cx, cy, R * 0.8 * s + 2, R * 0.6 * s + 2, 0.6)
    cv.star4(cx, cy, R * (0.3 + 0.75 * s), 0.98, ang=0.25 * t + c['spin'])
    cv.blob(cx, cy, 1.5 + 2.5 * s, 1.5 + 2.5 * s, 0.95)
    for i, (a, sp, lift, sz, ph) in enumerate(c['P'][:5]):
        on = math.sin(math.pi * ((t * 2 + i * 0.37) % 1.0))
        if on > 0.3 and t < 0.92:
            px, py = cx + math.cos(a) * R * 0.75 * sp, cy + math.sin(a) * R * 0.6 * sp
            cv.star4(px, py, 2 + 2 * on * sz, 0.85)


def _f_dust(cv, c, t):
    tx, ty, R = c['tx'], c['ty'] - 2, c['R']
    end = _fade(t, 0.55)
    for a, sp, lift, sz, ph in c['P']:
        dist = R * (0.12 + 0.62 * _ease(t)) * sp
        px, py = tx + math.cos(a) * dist, ty + math.sin(a) * dist * 0.4 - lift * 7 * t
        r = R * (0.2 + 0.2 * t) * sz * (0.35 + 0.65 * end)
        cv.blob(px, py, r, r * 0.8, 0.42 + 0.22 * (1 - t), shade=0.45)
    for a, sp, lift, sz, ph in c['Q']:
        x = tx + math.cos(a) * R * 0.95 * sp * t
        y = ty - 2 - (lift * 1.4 * t - 1.6 * t * t) * R * 0.7
        if t < 0.95:
            cv.blob(x, y, 1.3 * sz + 0.4, 1.1 * sz + 0.4, 0.62)


def _f_smoke(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    end = _fade(t, 0.5)
    for i, (a, sp, lift, sz, ph) in enumerate(c['P']):
        h = (0.15 + 0.85 * _ease(t)) * R * 1.1 * lift
        px = tx + math.cos(a) * R * 0.35 * sp + math.sin(ph + t * 5) * 2
        py = ty - 4 - h
        r = R * (0.24 + 0.18 * t) * sz * (0.3 + 0.7 * end)
        cv.blob(px, py, r, r * 0.85, 0.36 + 0.25 * (1 - t) * (i % 2), shade=0.5)


def _f_shards(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    if t < 0.3:
        q = 1 - t / 0.3
        cv.glow(cx, cy, R * 0.85, R * 0.65, 0.6)
        for a, sp, lift, sz, ph in c['P'][:5]:
            cv.shard(cx + math.cos(a) * 2, cy + math.sin(a) * 2, a, R * 0.75 * q + 4, R * 0.3 * q + 2.5, 0.82)
    for a, sp, lift, sz, ph in c['P']:
        p = R * (0.18 + 0.78 * _ease(t)) * sp
        px, py = cx + math.cos(a) * p, cy + math.sin(a) * p * 0.75 - lift * 3 * t + 7 * t * t
        L = (R * 0.55 * (1 - 0.55 * t) + 3) * sz
        cv.shard(px, py, a + c['spin'] * t * 3 * (1 if sp > 0.8 else -1), L * 1.15, L * 0.55, 0.8)
    if t > 0.15:
        cv.band(c['tx'], c['ty'], R * (0.3 + 0.55 * _ease(t)), 1.6 * _fade(t, 0.5) + 0.4, 0.5, d=0.45, wob=0.4, ph=c['spin'])


def _f_splash(cv, c, t):
    tx, ty, R = c['tx'], c['ty'] - 2, c['R']
    e = _ease(t)
    if t < 0.75:
        cv.blob(tx, ty + 1, R * (0.35 + 0.55 * e), R * (0.18 + 0.25 * e), 0.38, shade=0.4)
    if t < 0.55:
        hh = R * 0.9 * math.sin(math.pi * t / 0.55)
        cv.stroke([(tx, ty), (tx, ty - hh)], R * 0.28, R * 0.1 + 0.8, 0.55, 0.85)
        cv.blob(tx, ty - hh, R * 0.18 + 1, R * 0.18 + 1, 0.9)
    for a, sp, lift, sz, ph in c['P']:
        x = tx + math.cos(a) * R * 1.0 * sp * e
        y = ty - (lift * 2.2 * t - 2.2 * t * t) * R * 0.8 + math.sin(a) * R * 0.25 * e
        r = (1.6 + 0.9 * sz) * (1 - 0.4 * t)
        cv.stroke([(x - math.cos(a) * 2, y + 2 * (1 - 2 * t)), (x, y)], r * 0.5, r, 0.6, 0.88)


def _f_flame(cv, c, t):
    tx, ty, R = c['tx'], c['ty'] - 1, c['R']
    env = math.sin(math.pi * min(1.0, t * 1.08)) ** 0.7
    f = c['f']
    order = sorted(c['P'], key=lambda p: math.sin(p[0]))
    for a, sp, lift, sz, ph in order:
        bx = tx + math.cos(a) * R * 0.55 * sp
        by = ty + math.sin(a) * R * 0.22 * sp
        hgt = R * (0.9 + 0.9 * lift) * env * sz + 2
        pts = []
        for j in range(6):
            q = j / 5
            sway = math.sin(q * 2.6 + f * 1.9 + ph) * 3.2 * q
            pts.append((bx + sway, by - q * hgt))
        front = 0.25 if math.sin(a) < 0 else 0.0
        cv.stroke(pts, R * 0.24 * sz * (0.5 + 0.5 * env) + 1, 0.4, 0.92 - front, 0.5 - front)
    if env > 0.2:
        cv.blob(tx, ty - 2, R * 0.38 * env + 1, R * 0.2 * env + 1, 0.97)
    for i, (a, sp, lift, sz, ph) in enumerate(c['Q']):
        y = ty - ((t * 1.3 + ph / 6.3) % 1.0) * R * 2.0
        x = tx + math.cos(a) * R * 0.6 * sp + math.sin(ph + t * 7) * 2
        if t < 0.97:
            cv.blob(x, y, 1.1 * sz + 0.3, 1.1 * sz + 0.3, 0.9)
    if t > 0.55:
        q = (t - 0.55) / 0.45
        for a, sp, lift, sz, ph in c['P'][:3]:
            cv.blob(tx + math.cos(a) * 4, ty - R * (0.8 + q) * lift, R * 0.2 * (1 - q * 0.5) + 1, R * 0.17 + 1, 0.12, shade=0.4)


def _f_bones(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    if t < 0.5:
        q = 1 - t / 0.5
        cv.blob(cx, cy + 2, R * 0.5 * q + 2, R * 0.38 * q + 2, 0.16, shade=0.5)
    for a, sp, lift, sz, ph in c['P']:
        p = R * (0.2 + 0.75 * _ease(t)) * sp
        x = cx + math.cos(a) * p
        y = cy + math.sin(a) * p * 0.6 - (lift * 1.6 * t - 1.8 * t * t) * R * 0.45
        rot = ph + t * 6 * (1 if sp > 0.8 else -1)
        L = (R * 0.32 + 2) * sz * (1 - 0.3 * t)
        dx, dy = math.cos(rot) * L / 2, math.sin(rot) * L / 2
        cv.stroke([(x - dx, y - dy), (x + dx, y + dy)], 0.9, 0.9, 0.72, 0.8)
        cv.blob(x - dx, y - dy, 1.4, 1.4, 0.82)
        cv.blob(x + dx, y + dy, 1.2, 1.2, 0.68)


def _f_rays(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    s = math.sin(math.pi * min(1.0, t * 1.1))
    n = 8
    cv.glow(cx, cy, R * (0.5 + 0.5 * s), R * (0.4 + 0.4 * s), 0.6)
    for i in range(n):
        a = 2 * math.pi * i / n + c['spin'] + 0.5 * t
        L = R * (0.35 + 0.7 * s) * (1.0 if i % 2 == 0 else 0.62)
        cv.stroke([(cx, cy), (cx + math.cos(a) * L, cy + math.sin(a) * L * 0.8)], 1.9 * (0.5 + 0.5 * s), 0.3, 0.98, 0.62)
    cv.blob(cx, cy, R * 0.22 * (0.5 + s) + 1.2, R * 0.22 * (0.5 + s) + 1.2, 0.96)
    cv.band(c['tx'], c['ty'], R * (0.3 + 0.6 * _ease(t)), 1.4 * _fade(t, 0.5) + 0.4, 0.62, d=0.45)


def _f_wisps(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    end = _fade(t, 0.6)
    cv.blob(tx, ty - 3, R * 0.55 * end + 1, R * 0.25 * end + 1, 0.12, shade=0.4)
    for i, (a, sp, lift, sz, ph) in enumerate(c['P'][:6]):
        hgt = R * (0.6 + 1.1 * _ease(t)) * lift + 3
        pts = []
        for j in range(7):
            q = j / 6
            r = R * 0.45 * sp * (0.4 + q)
            pts.append((tx + math.cos(a + q * 2.2 + t * 3) * r, ty - 3 + math.sin(a + q * 2.2 + t * 3) * r * 0.35 - q * hgt))
        cv.stroke(pts, (2.6 * sz) * (0.4 + 0.6 * end) + 0.4, 0.4, 0.22, 0.7 + 0.2 * (i % 2))


def _f_crack(cv, c, t):
    tx, ty, R = c['tx'], c['ty'] - 2, c['R']
    reveal = _ease(t * 1.8)
    end = _fade(t, 0.65)
    for path in c['C']:
        n = max(2, int(len(path) * reveal + 0.5))
        pts = [(tx + x, ty + y) for x, y in path[:n]]
        cv.glow(tx + path[min(n, len(path)) - 1][0] * 0.5, ty + path[min(n, len(path)) - 1][1] * 0.5, R * 0.5, R * 0.3, 0.7, d=0.4 * end)
        cv.stroke(pts, 1.5 * end + 0.5, 0.7, 0.1, 0.15)
        cv.stroke(pts, 0.9 * end + 0.4, 0.4, 0.97, 0.8, d=end)
    for a, sp, lift, sz, ph in c['Q']:
        x = tx + math.cos(a) * R * 0.8 * sp * t
        y = ty - (lift * 2.0 * t - 2.2 * t * t) * R * 0.6
        if t < 0.95:
            cv.shard(x, y, ph + t * 5, 3.5 * sz + 1.5, 3 * sz + 1.5, 0.6)
    if t > 0.1:
        q = (t - 0.1) / 0.9
        for a, sp, lift, sz, ph in c['P'][:4]:
            d = R * (0.3 + 0.5 * q) * sp
            r = R * 0.2 * sz * (1 - 0.6 * q) + 1
            cv.blob(tx + math.cos(a) * d, ty + math.sin(a) * d * 0.4 - 4 * q, r * 1.3, r, 0.5, shade=0.45)


def _f_bolt(cv, c, t):
    tx, ty, R, f = c['tx'], c['ty'] - 3, c['R'], c['f']
    rs = random.Random(c['seed'] * 31 + f)
    if t < 0.62:
        x, y = tx + rs.uniform(-R * 0.5, R * 0.5), 0.0
        pts = [(x, y)]
        while y < ty - 2:
            y = min(ty, y + rs.uniform(3, 6))
            x = tx + (x - tx) * 0.55 + rs.uniform(-3.5, 3.5)
            pts.append((x, y))
        pts[-1] = (tx, ty)
        q = 1 - t / 0.62
        cv.glow(tx, ty - 2, R * 0.9, R * 0.5, 0.6)
        cv.stroke(pts, 1.2 + 0.8 * q, 1.6 + 0.6 * q, 0.85, 0.98)
        for _ in range(2):
            i = rs.randrange(1, len(pts) - 1)
            bx, by = pts[i]
            cv.stroke([(bx, by), (bx + rs.uniform(-7, 7), by + rs.uniform(2, 7))], 0.8, 0.3, 0.8, 0.6)
    for a, sp, lift, sz, ph in c['P']:
        p = R * (0.25 + 0.8 * _ease(t)) * sp
        hx, hy = tx + math.cos(a) * p, ty + math.sin(a) * p * 0.45 - lift * 6 * math.sin(math.pi * t)
        L = 3 + 3 * (1 - t)
        cv.stroke([(hx - math.cos(a) * L, hy - math.sin(a) * L * 0.45), (hx, hy)], 0.3, 1.1, 0.6, 0.95)
    cv.band(tx, ty + 1, R * (0.25 + 0.6 * _ease(t)), 1.6 * _fade(t, 0.4) + 0.4, 0.75, d=0.7 if t < 0.5 else 0.45)


def _f_leaves(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    if t < 0.3:
        cv.glow(cx, cy, R * 0.7, R * 0.5, 0.6)
        cv.blob(cx, cy, R * 0.3 * (1 - t / 0.3) + 1.5, R * 0.25 * (1 - t / 0.3) + 1.5, 0.92)
    for a, sp, lift, sz, ph in c['P']:
        ang = a + t * 2.0 * (1 if sp > 0.8 else -0.8)
        r = R * (0.25 + 0.65 * _ease(t)) * sp
        x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r * 0.6 - lift * R * 0.6 * t + 4 * t * t
        L = (6 + 3 * sz) * (1 - 0.35 * t)
        cv.shard(x, y, ang + ph + t * 2.2, L, L * 0.55, 0.72)


def _f_face(cv, c, t):
    cx, cy, R = c['cx'], c['cy'] - 3 - 6 * t, c['R']
    s = min(1.0, t * 3) * _fade(t, 0.55)
    if s <= 0.05:
        s = 0.12
    rx, ry = R * 0.5 * (0.6 + 0.4 * s), R * 0.6 * (0.6 + 0.4 * s)
    cv.glow(cx, cy, rx + 4, ry + 4, 0.4)
    for i in range(3):
        y0 = cy + ry * 0.6
        cv.stroke([(cx - rx * 0.6 + i * rx * 0.6, y0), (cx - rx * 0.6 + i * rx * 0.6 + math.sin(t * 6 + i) * 3, y0 + R * 0.6 * s + 2)],
                  rx * 0.35, 0.3, 0.6, 0.3)
    cv.blob(cx, cy, rx, ry, 0.8, shade=0.35)
    cv.blob(cx - rx * 0.4, cy - ry * 0.05, rx * 0.26 + 0.6, ry * 0.24 + 0.6, 0.03, soft=0.3)
    cv.blob(cx + rx * 0.4, cy - ry * 0.05, rx * 0.26 + 0.6, ry * 0.24 + 0.6, 0.03, soft=0.3)
    cv.blob(cx, cy + ry * 0.5, rx * 0.3 + 0.4, ry * 0.25 * (0.5 + s) + 0.4, 0.05, soft=0.3)


def _f_shield(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    sc = (1.35 - 0.35 * _ease(t * 4)) * (0.35 + 0.65 * _fade(t, 0.6))
    w, h = R * 0.62 * sc + 1, R * 0.8 * sc + 1
    np = cv.np
    u, v = (cv.X - cx) / w, (cv.Y - cy + h * 0.25) / h
    inside = (np.abs(u) < 1) & (v > -0.75) & (v < 0.75 + 0.6 * (1 - np.abs(u)))
    edge = np.clip(np.minimum(1 - np.abs(u), v + 0.75) * w / 1.2, 0, 1)
    cv.glow(cx, cy, w + 5, h + 4, 0.6)
    cv.paint(np.where(inside, edge, 0), 0.62 + 0.25 * (u < -0.05) - 0.12 * (v > 0.5))
    rim = inside & (edge < 0.75 + 0.0 * u)
    cv.paint(np.where(rim, 1.0, 0), 0.96)
    cv.stroke([(cx, cy - h * 0.6), (cx, cy + h * 0.75)], 0.8, 0.5, 0.95, 0.8)
    if t < 0.5:
        for i in range(8):
            a = 2 * math.pi * i / 8 + c['spin']
            L = R * (0.7 + 0.5 * t)
            cv.stroke([(cx + math.cos(a) * L * 0.6, cy + math.sin(a) * L * 0.5), (cx + math.cos(a) * L, cy + math.sin(a) * L * 0.8)],
                      1.2, 0.3, 0.9, 0.6)


def _f_points(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    pts = c['S']
    n = len(pts)
    cv.glow(cx, cy, R * 0.8, R * 0.8, 0.5, d=0.3 + 0.1 * math.sin(math.pi * t))
    for i, (px, py) in enumerate(pts):
        on = t * (n + 2) - i
        if 0 <= on <= 3.2:
            s = math.sin(math.pi * on / 3.2)
            cv.star4(cx + px * R, cy + py * R, 1.5 + 3.5 * s, 0.95, ang=0.3 * i)
            cv.blob(cx + px * R, cy + py * R, 1.2 + s, 1.2 + s, 0.98)
        if i and 0 <= on <= 3.5:
            ax, ay = pts[i - 1]
            cv.stroke([(cx + ax * R, cy + ay * R), (cx + px * R, cy + py * R)], 0.6, 0.6, 0.62, 0.62, d=0.45)


def _f_implode(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    r = R * (1.0 - 0.85 * _ease(t))
    cv.band(tx, ty - 4, r, 2.4 * (0.4 + 0.6 * t), 0.4, wob=0.5, ph=t * 4)
    for a, sp, lift, sz, ph in c['P']:
        p = r * sp * 1.15
        x, y = tx + math.cos(a + t * 2) * p, ty - 4 + math.sin(a + t * 2) * p * 0.5
        cv.stroke([(x, y), (x + math.cos(a + t * 2) * 5, y + math.sin(a + t * 2) * 2.5)], 1.4, 0.3, 0.55, 0.3)
    q = min(1.0, t * 1.5)
    cv.blob(tx, ty - 6, R * 0.25 * q + 1.5, R * 0.2 * q + 1.5, 0.06 if t < 0.85 else 0.85)
    cv.glow(tx, ty - 6, R * 0.4 * q + 3, R * 0.3 * q + 3, 0.7)


def _f_shock(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    r = R * (0.12 + 0.88 * _ease(t))
    th = (R * 0.13 + 1.5) * (1 - 0.6 * t)
    cv.glow(tx, ty, r + th + 2, (r + th + 2) * 0.5, 0.5, d=0.34)
    cv.band(tx, ty, r, th, 0.72, wob=0.55, ph=c['spin'] + t)
    cv.band(tx, ty, r * 0.72, th * 0.45, 0.5, d=0.45, wob=0.4, ph=c['spin'])
    deb = c['debris']
    for a, sp, lift, sz, ph in c['Q']:
        x = tx + math.cos(a) * r * (0.9 + 0.2 * sp)
        y = ty + math.sin(a) * r * 0.5 - lift * R * 0.35 * math.sin(math.pi * t)
        _debris(cv, deb, x, y, a, sz, t, ph)


def _debris(cv, deb, x, y, a, sz, t, ph):
    if t > 0.96:
        return
    if deb == 'chunk':
        cv.shard(x, y, ph + t * 5, 3.5 * sz + 1.5, 2.8 * sz + 1.4, 0.58)
    elif deb == 'ember':
        cv.blob(x, y - 2, 1.1 * sz + 0.5, 1.4 * sz + 0.5, 0.92)
    elif deb == 'flake':
        cv.shard(x, y, ph + t * 3, 4 * sz + 1, 2.2 * sz + 1, 0.85)
    elif deb == 'wisp':
        cv.stroke([(x, y), (x + math.sin(ph + t * 4) * 2, y - 6 * sz)], 1.5, 0.3, 0.3, 0.68)
    else:
        cv.star4(x, y - 1, 2 + 1.3 * sz, 0.9, ang=ph)


DEBRIS = {'physical': 'chunk', 'earth': 'chunk', 'fire': 'ember', 'ice': 'flake', 'death': 'wisp', 'energy': 'spark',
          'holy': 'spark', 'arcane': 'spark'}


def _f_flamering(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    r = R * (0.3 + 0.62 * _ease(t * 1.3))
    env = math.sin(math.pi * min(1.0, t * 1.08)) ** 0.7
    cv.band(tx, ty, r, 1.6 + 1.2 * env, 0.55, wob=0.4, ph=c['spin'])
    n = 12
    items = []
    for i in range(n):
        a = 2 * math.pi * i / n + c['spin']
        items.append((math.sin(a), a, i))
    for _, a, i in sorted(items):
        bx, by = tx + math.cos(a) * r, ty + math.sin(a) * r * 0.5
        hgt = (R * 0.28 + 3) * env * (0.7 + 0.3 * math.sin(i * 1.7 + c['f']))
        pts = [(bx + math.sin(q * 2.5 + c['f'] * 1.7 + i) * 1.6 * q, by - q * hgt) for q in (0, 0.25, 0.5, 0.75, 1.0)]
        cv.stroke(pts, 2.4 * env + 0.6, 0.3, 0.92, 0.45)


def _f_marks(cv, c, t):
    """small marks (feathers, prints, flakes, strokes) that come round a ring one after the other and fade"""
    tx, ty, R = c['tx'], c['ty'], c['R']
    n = 10 if c['big'] else 6
    r = R * 0.82
    for i in range(n):
        a = 2 * math.pi * i / n + c['spin'] + 0.6 * t
        on = t * (n * 0.8 + 4) - i * 0.8
        if on < 0 or t > 0.97:
            continue
        s = min(1.0, on / 1.5) * _fade(t, 0.7)
        x, y = tx + math.cos(a) * r, ty + math.sin(a) * r * 0.5 - 2
        L = (R * 0.22 + 3) * (0.5 + 0.5 * s)
        cv.shard(x, y - 2 * s, a + math.pi / 2, L, L * 0.45, 0.78)
        cv.blob(x - math.cos(a) * 2, y + 1, 1.2 * s + 0.4, 0.9 * s + 0.4, 0.5)
    cv.band(tx, ty, r, 1.6, 0.55)


def _f_aura(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    s = math.sin(math.pi * min(1.0, t * 1.1))
    cv.glow(tx, ty - R * 0.5, R * 0.7, R * 0.9, 0.55, d=0.3 + 0.14 * s)
    for k in range(2):
        q = (t * 1.2 + k * 0.5) % 1.0
        cv.band(tx, ty, R * (0.25 + 0.75 * q) * (0.85 if c['big'] else 1.0), 1.8 * (1 - q) + 0.5, 0.72 - 0.2 * k, wob=0.3, ph=k)
    for a, sp, lift, sz, ph in c['Q']:
        y = ty - ((t * 1.4 + ph / 6.3) % 1.0) * R * 1.6
        x = tx + math.cos(a) * R * 0.75 * sp
        if t < 0.96:
            cv.blob(x, y, 1.2 * sz + 0.4, 1.5 * sz + 0.4, 0.88)
            cv.stroke([(x, y + 1), (x, y + 4 * sz + 1)], 0.8, 0.3, 0.7, 0.4, d=0.45)


def _f_orbit(cv, c, t):
    tx, ty, R = c['tx'], c['ty'] - 8 * (0 if c['big'] else 1), c['R']
    s = math.sin(math.pi * min(1.0, t * 1.1))
    n = 4 if c['big'] else 5
    cv.band(tx, ty + (0 if c['big'] else 8), R * 0.85, 2.0 + 1.2 * s, 0.4, d=0.42)
    if c['big']:
        cv.glow(tx, ty, R * 0.6, R * 0.32, 0.45, d=0.3 + 0.1 * s)
    for i in range(n):
        a = 2 * math.pi * i / n + t * 2.4 + c['spin']
        pts = [(tx + math.cos(a - q * 0.9) * R * 0.8, ty + math.sin(a - q * 0.9) * R * 0.4) for q in (0.7, 0.45, 0.2, 0.0)]
        cv.stroke(pts, 0.8, 2.6 * s + 1.2, 0.4, 0.8)
        hx, hy = pts[-1]
        L = (R * 0.2 + 4) * (0.6 + 0.4 * s)
        cv.shard(hx, hy, a + math.pi / 2, L, L * 0.6, 0.92)


def _f_mist(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    end = _fade(t, 0.6)
    for i, (a, sp, lift, sz, ph) in enumerate(c['P']):
        ang = a + t * 2.4
        x, y = tx + math.cos(ang) * R * 0.6 * sp, ty - 3 + math.sin(ang) * R * 0.3 * sp - lift * R * 0.7 * t
        r = R * (0.2 + 0.12 * math.sin(ph + t * 4)) * sz * (0.35 + 0.65 * end)
        cv.blob(x, y, r * 1.3, r, 0.5 + 0.2 * (i % 2), shade=0.5)


def _f_drip(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    for i, (a, sp, lift, sz, ph) in enumerate(c['P'][:5]):
        q = (t * 1.6 + i * 0.23) % 1.0
        x = tx + math.cos(a) * R * 0.55 * sp
        top = ty - R * 1.2
        if t > 0.95:
            continue
        if q < 0.35:
            cv.blob(x, top, 1.5 + 2 * q, 1.5 + 3 * q, 0.75)
        else:
            y = top + (q - 0.35) / 0.65 * R * 1.15
            cv.stroke([(x, y - 4), (x, y)], 0.6, 1.8 * sz, 0.6, 0.85)
        if q > 0.85:
            cv.band(x, ty, 2 + 4 * (q - 0.85) / 0.15, 0.9, 0.6)
    cv.blob(tx, ty, R * 0.5 * (0.3 + 0.7 * _ease(t)) * _fade(t, 0.75) + 0.5, R * 0.2 * _fade(t, 0.75) + 0.5, 0.35, shade=0.4)


def _f_bubbles(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    for i, (a, sp, lift, sz, ph) in enumerate(c['P']):
        q = (t * 1.3 + ph / 6.3) % 1.0
        if t > 0.95:
            continue
        x = tx + math.cos(a) * R * 0.5 * sp + math.sin(q * 6 + ph) * 1.5
        y = ty - 2 - q * R * (1.0 + 0.8 * lift)
        r = (1.4 + 1.8 * sz) * (0.6 + 0.6 * q)
        cv.blob(x, y, r, r, 0.62)
        cv.blob(x - r * 0.35, y - r * 0.35, r * 0.35 + 0.3, r * 0.35 + 0.3, 0.97)
    cv.blob(tx, ty, R * 0.55, R * 0.25, 0.3, d=_fade(t, 0.7), shade=0.4)


def _f_glyph(cv, c, t):
    tx, ty, R = c['tx'], c['ty'] - 1, c['R']
    draw = _ease(t / 0.45)
    end = _fade(t, 0.72)
    k = 0.75 + 0.2 * math.sin(math.pi * min(1.0, t * 1.5))
    th = (1.1 if not c['big'] else 1.6) * (0.5 + 0.5 * end) + 0.3
    a0 = c['spin']
    cv.glow(tx, ty, R * 1.05, R * 0.55, 0.6, d=0.36)
    cv.band(tx, ty, R * 0.95, th, k, a0=a0, a1=a0 + 2 * math.pi * draw - 1e-3)
    cv.band(tx, ty, R * 0.62, th * 0.7, k * 0.85, d=0.9, a0=a0 + math.pi, a1=a0 + math.pi + 2 * math.pi * draw - 1e-3)
    n = c['npts']
    step = 2 if n in (5, 7) else 1
    pts = [(tx + math.cos(a0 + 2 * math.pi * i / n - t * 0.6) * R * 0.92, ty + math.sin(a0 + 2 * math.pi * i / n - t * 0.6) * R * 0.46)
           for i in range(n)]
    nseg = n
    shown = draw * nseg
    for i in range(nseg):
        if shown <= i:
            break
        a, b = pts[(i * step) % n], pts[((i + 1) * step) % n]
        q = min(1.0, shown - i)
        cv.stroke([a, (a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q)], th * 0.8, th * 0.8, k, k)
    for i in range(n):                                   # runes at the points
        x, y = pts[i]
        if draw > i / n:
            cv.blob(x, y, 1.6 + 0.6 * c['big'], 1.4 + 0.4 * c['big'], 0.95)
    if t > 0.6:                                          # the sigil breaks into motes that rise
        q = (t - 0.6) / 0.4
        for a, sp, lift, sz, ph in c['Q']:
            x = tx + math.cos(a) * R * 0.9 * sp
            y = ty + math.sin(a) * R * 0.45 * sp - q * R * 0.8 * lift
            cv.blob(x, y, 1.1 * sz + 0.4, 1.3 * sz + 0.4, 0.9)


def _f_reticle(cv, c, t):
    tx, ty, R = c['tx'], c['cy'], c['R']
    r = R * (1.0 - 0.55 * _ease(t / 0.7))
    end = _fade(t, 0.8)
    cv.band(tx, ty, r, 1.3 * end + 0.3, 0.8, squash=0.9)
    for i in range(4):
        a = math.pi / 2 * i + c['spin'] * 0.1
        cv.stroke([(tx + math.cos(a) * (r + 4), ty + math.sin(a) * (r + 4) * 0.9), (tx + math.cos(a) * (r - 3), ty + math.sin(a) * (r - 3) * 0.9)],
                  1.3 * end + 0.3, 0.4, 0.9, 0.7)
    if t > 0.7:
        cv.blob(tx, ty, 2 + 3 * (t - 0.7) / 0.3, 2 + 3 * (t - 0.7) / 0.3, 0.97)
        cv.glow(tx, ty, R * 0.6, R * 0.55, 0.7)


def _f_chains(cv, c, t):
    tx, ty, R = c['tx'], c['cy'] + 2, c['R']
    r = R * (1.05 - 0.35 * _ease(t / 0.6))
    end = _fade(t, 0.75)
    n = 10 if not c['big'] else 16
    for i in range(n):
        a = 2 * math.pi * i / n + c['spin'] + t * 0.8
        x, y = tx + math.cos(a) * r, ty + math.sin(a) * r * 0.5 + math.sin(a * 2 + t * 3) * 2
        rot = a + math.pi / 2
        L = 2.6 * end + 1.3
        cv.stroke([(x - math.cos(rot) * L, y - math.sin(rot) * L * 0.5), (x + math.cos(rot) * L, y + math.sin(rot) * L * 0.5)],
                  1.4 if i % 2 else 0.9, 1.4 if i % 2 else 0.9, 0.78 if i % 2 else 0.55, 0.9)
    cv.glow(tx, ty, r + 3, r * 0.55 + 2, 0.55, d=0.34)


def _f_square(cv, c, t):
    tx, ty, R = c['tx'], c['ty'], c['R']
    draw = _ease(t / 0.45)
    end = _fade(t, 0.75)
    s = R * 0.9
    corners = [(tx - s, ty), (tx, ty - s * 0.5), (tx + s, ty), (tx, ty + s * 0.5)]
    th = 1.5 * end + 0.5
    cv.glow(tx, ty, s * 1.05, s * 0.55, 0.55, d=0.34)
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        q = min(1.0, max(0.0, draw * 4 - i))
        if q > 0:
            cv.stroke([a, (a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q)], th, th, 0.78, 0.78)
        if draw * 4 > i:
            cv.shard(a[0], a[1] - 3, -math.pi / 2, 7 * (0.6 + 0.4 * end), 4, 0.9)
    cv.band(tx, ty, s * 0.42, th * 0.8, 0.85, a0=c['spin'], a1=c['spin'] + 2 * math.pi * draw - 1e-3)


def _arc_pts(cx, cy, r, a0, a1, n=14, squash=0.62):
    return [(cx + math.cos(a0 + (a1 - a0) * i / (n - 1)) * r, cy + math.sin(a0 + (a1 - a0) * i / (n - 1)) * r * squash) for i in range(n)]


def _crescent(cv, cx, cy, r, a0, span, head, tail, width, k, squash=0.62, d=1.0):
    """a filled crescent from tail to head (shares of span), thick in the middle, a hot leading edge"""
    if head - tail <= 0.02:
        return
    n = 16
    pts = _arc_pts(cx, cy, r, a0 + span * tail, a0 + span * head, n, squash)
    mid = (n - 1) / 2.0
    for i in range(n - 1):
        q = (i + 0.5) / (n - 1)
        w = width * math.sin(math.pi * min(1.0, max(0.02, q))) ** 0.8 + 0.4
        kk = k * (0.55 + 0.45 * q)
        cv.stroke([pts[i], pts[i + 1]], w, width * math.sin(math.pi * (i + 1) / (n - 1)) ** 0.8 + 0.4, kk, k * (0.55 + 0.45 * (i + 1) / (n - 1)), d=d)


def _f_arc(cv, c, t, a0=None, span=None, r=None):
    cx, cy, R = c['cx'], c['cy'], c['R']
    a0 = -math.pi * 0.95 + c['spin'] * 0.2 if a0 is None else a0
    span = math.pi * 1.15 if span is None else span
    r = R * 0.95 if r is None else r
    head = 0.45 + 0.55 * _ease(t / 0.4)
    tail = max(0.0, (t - 0.25) / 0.75) * 1.02
    w = (R * 0.2 + 1.6) * (1 - 0.4 * t)
    _crescent(cv, cx, cy + 2, r * 0.88, a0, span, head * 0.95, max(0, tail - 0.25), w * 0.7, 0.45, d=0.46)   # the trail glow
    _crescent(cv, cx, cy, r, a0, span, head, tail, w, 0.95)
    if t < 0.75:
        hx = cx + math.cos(a0 + span * head) * r
        hy = cy + math.sin(a0 + span * head) * r * 0.62
        for a, sp, lift, sz, ph in c['P'][:4]:
            cv.stroke([(hx, hy), (hx + math.cos(a) * 5 * sp, hy + math.sin(a) * 4 * sp + 3 * t)], 0.9, 0.3, 0.9, 0.6)


def _f_claw(cv, c, t):
    for i, off in enumerate((-0.28, 0.0, 0.28)):
        R = c['R']
        cc = dict(c, cx=c['cx'] + off * R * 0.9, cy=c['cy'] + off * R * 0.5)
        tt = max(0.0, min(1.0, t - i * 0.06))
        _f_arc(cv, cc, tt, a0=-math.pi * 0.75, span=math.pi * 0.6, r=R * 0.95)


def _f_cross(cv, c, t):
    _f_arc(cv, c, t, a0=-math.pi * 1.0, span=math.pi * 0.9)
    _f_arc(cv, c, max(0.0, t - 0.12), a0=0.05, span=-math.pi * 0.9)


def _f_crescent(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    grow = _ease(t / 0.35)
    end = _fade(t, 0.65)
    w = (R * 0.3 + 2) * grow * (0.4 + 0.6 * end)
    cv.glow(cx, cy, R * 1.05, R * 0.7, 0.55, d=0.36)
    _crescent(cv, cx + 4 * t, cy, R * 0.92, math.pi * 0.62, math.pi * 1.0, 1.0, 0.0, w, 0.95 * (0.6 + 0.4 * end) + 0.05, squash=0.9)


def _f_wings(cv, c, t):
    cx, cy, R = c['cx'], c['cy'] - 2, c['R']
    close = _ease(t / 0.6)
    end = _fade(t, 0.7)
    for sgn in (-1, 1):
        base = (cx + sgn * 2, cy)
        for j in range(4):
            a = -math.pi / 2 + sgn * (math.pi * (0.85 - 0.45 * close) - j * 0.24)
            L = (R * (0.95 - j * 0.14)) * (0.5 + 0.5 * end) + 2
            tip = (base[0] + math.cos(a) * L, base[1] + math.sin(a) * L * 0.8)
            cv.stroke([base, tip], 2.6 - j * 0.4, 0.4, 0.95 - j * 0.1, 0.62)


def _f_streak(cv, c, t):
    cx, cy, R = c['cx'], c['cy'], c['R']
    a = c['spin'] * 0.3 - 0.35
    head = _ease(t / 0.45)
    tail = max(0.0, (t - 0.2) / 0.8)
    L = R * 1.05
    p = lambda q: (cx - math.cos(a) * L + math.cos(a) * 2 * L * q, cy - math.sin(a) * L + math.sin(a) * 2 * L * q)
    w = R * 0.16 + 1.4
    if head - tail > 0.02:
        cv.stroke([p(tail), p(head)], 0.4, w * (1 - 0.5 * t), 0.45, 0.97)
        cv.stroke([p(max(0, tail - 0.1)), p(head)], 0.5, w * 1.6, 0.5, 0.6, d=0.45)
    for a2, sp, lift, sz, ph in c['P'][:4]:
        q = min(1.0, head) - 0.15 * sp
        x, y = p(max(0, q))
        cv.blob(x + math.cos(a2) * 4 * t, y + math.sin(a2) * 4 * t, 1.0 * sz * (1 - t) + 0.4, 0.8 * sz * (1 - t) + 0.4, 0.8)


def _f_whirl(cv, c, t):
    cx, cy, R = c['cx'], c['cy'] + 3, c['R']
    head = 0.35 + 0.65 * _ease(t / 0.55)
    tail = max(0.0, (t - 0.3) / 0.7)
    _crescent(cv, cx, cy, R * 0.92, c['spin'], math.pi * 2.0, head, tail, R * 0.16 + 1.4, 0.92, squash=0.5)
    for a, sp, lift, sz, ph in c['Q']:
        if t > 0.2 and t < 0.95:
            x = cx + math.cos(a) * R * (0.8 + 0.35 * t) * sp
            y = cy + math.sin(a) * R * 0.45 * sp - (lift * 1.5 * t - 1.5 * t * t) * R * 0.4
            cv.blob(x, y, 1.2 * sz + 0.4, 1.4 * sz + 0.4, 0.7)


def _taper_body(cv, tx, ty, top, wb, wt, k, f, rough=0.0, seed=0):
    np = cv.np
    hgt = max(ty - top, 1.0)
    q = np.clip((ty - cv.Y) / hgt, 0, 1)
    half = wb + (wt - wb) * q
    wav = np.sin(cv.Y * 0.55 + f * 1.3 + seed) * rough + np.sin(cv.Y * 1.3 - f * 2.1) * rough * 0.5
    x = cv.X - tx - wav
    inside = (cv.Y <= ty) & (cv.Y >= top) & (np.abs(x) < half)
    edge = np.clip((half - np.abs(x)) / 0.9, 0, 1) * np.clip((cv.Y - top) / 2.0, 0, 1)
    kk = k * (1.08 - 0.42 * np.abs(x) / np.maximum(half, 0.5)) * (0.75 + 0.3 * (1 - q)) + 0.12 * (x < -half * 0.2)
    cv.paint(np.where(inside, edge, 0), kk)


def _f_column(cv, c, t):
    tx, ty, R, h = c['tx'], c['ty'], c['R'], c['h']
    up = _ease(t / 0.3)
    end = _fade(t, 0.62)
    top = ty - (h - 6) * up
    wb = (c['w'] * 0.3) * (0.5 + 0.5 * end) + 1
    cv.glow(tx, (ty + top) / 2, wb + 6, (ty - top) / 2 + 4, 0.55, d=0.34)
    cv.blob(tx, ty, wb * 1.9, wb * 0.75, 0.5, shade=0.3)
    _taper_body(cv, tx, ty, top + 4 * (1 - end), wb, 0.6, 0.86, c['f'], rough=0.8, seed=c['spin'])
    for a, sp, lift, sz, ph in c['Q']:
        q = (t * 1.5 + ph / 6.3) % 1.0
        if t < 0.96:
            x = tx + math.cos(a) * (wb + 4) * sp
            y = ty - q * (h - 4)
            cv.blob(x, y, 1.1 * sz + 0.4, 1.5 * sz + 0.4, 0.9)
    cv.band(tx, ty, wb * 1.6 + 3 * up, 1.2, 0.8, d=0.7 * end + 0.2)


def _f_beam(cv, c, t):
    tx, ty, R, h = c['tx'], c['ty'], c['R'], c['h']
    down = _ease(t / 0.25)
    end = _fade(t, 0.55)
    bot = 2 + (ty - 2) * down
    wb = (c['w'] * 0.22) * (0.35 + 0.65 * end) + 1
    np = cv.np
    inside = (cv.Y <= bot) & (np.abs(cv.X - tx) < wb + (cv.Y < bot - 3) * 0)
    cv.glow(tx, bot / 2 + 2, wb + 5, bot / 2 + 3, 0.6, d=0.34)
    cv.paint(np.where(inside, np.clip((wb - np.abs(cv.X - tx)) / 0.9, 0, 1), 0),
             0.98 - 0.45 * np.abs(cv.X - tx) / max(wb, 1) - 0.1 * (cv.Y < bot * 0.4))
    if down >= 0.99:
        cv.band(tx, ty, R * (0.4 + 0.5 * _ease((t - 0.25) / 0.6)), 1.5 * end + 0.4, 0.8)
        cv.blob(tx, ty - 1, wb * 1.4 + 1, wb * 0.6 + 1, 0.97)
        for a, sp, lift, sz, ph in c['Q']:
            q = (t - 0.25) / 0.75
            cv.blob(tx + math.cos(a) * R * 0.7 * sp * q, ty - lift * 10 * math.sin(math.pi * q), 1.0 * sz + 0.4, 1.0 * sz + 0.4, 0.9)


def _f_spikes(cv, c, t):
    tx, ty, R, h = c['tx'], c['ty'], c['R'], c['h']
    end = _fade(t, 0.65)
    for i, (a, sp, lift, sz, ph) in enumerate(sorted(c['P'][:5], key=lambda p: math.sin(p[0]))):
        up = _ease((t - i * 0.05) / 0.3)
        bx, by = tx + math.cos(a) * R * 0.55 * sp, ty + math.sin(a) * R * 0.22 * sp
        L = (h * 0.55 * (0.6 + 0.4 * lift)) * up * (0.4 + 0.6 * end) + 1
        lean = math.cos(a) * 0.3
        cv.shard(bx + math.sin(lean) * L * 0.25, by - L * 0.38, -math.pi / 2 + lean, L, (3.5 + 2 * sz) * (0.6 + 0.4 * up), 0.8)
    cv.blob(tx, ty, R * 0.7, R * 0.28, 0.2, d=end, shade=0.4)


def _f_hand(cv, c, t):
    tx, ty, R, h = c['tx'], c['ty'], c['R'], c['h']
    up = _ease(t / 0.4)
    grip = max(0.0, (t - 0.45) / 0.3)
    end = _fade(t, 0.75)
    wrist = ty - h * 0.3 * up
    palm = ty - h * 0.52 * up
    cv.blob(tx, ty, R * 0.75, R * 0.28, 0.12, d=0.9 * end + 0.1, shade=0.4)
    if up < 0.05:
        return
    cv.stroke([(tx, ty), (tx + 1, wrist)], 4.2 * (0.5 + 0.5 * end), 3.4 * (0.5 + 0.5 * end), 0.5, 0.62)
    cv.blob(tx + 1, palm + 3, 5 * (0.5 + 0.5 * end), 5.5 * (0.5 + 0.5 * end), 0.68)
    for j in range(4):
        fx = tx + 1 + (j - 1.5) * 3.0
        ang = -math.pi / 2 + (j - 1.5) * 0.22 + grip * (0.9 if j < 2 else -0.9) * 0.6
        L = 8 * (1 - 0.35 * grip) * (0.5 + 0.5 * end)
        cv.stroke([(fx, palm), (fx + math.cos(ang) * L, palm + math.sin(ang) * L)], 1.4, 0.8, 0.7, 0.9)
    cv.stroke([(tx - 4, palm + 3), (tx - 8 + 3 * grip, palm - 1)], 1.3, 0.8, 0.66, 0.85)


def _f_threads(cv, c, t):
    tx, ty, R, h = c['tx'], c['ty'], c['R'], c['h']
    end = _fade(t, 0.7)
    cv.glow(tx, ty - h * 0.35, R * 0.55 + 4, h * 0.4, 0.55, d=0.32)
    cv.band(tx, ty, R * 0.6, 1.2 * end + 0.4, 0.75)
    for i, (a, sp, lift, sz, ph) in enumerate(c['P'][:6]):
        q = (t * 1.2 + ph / 6.3) % 1.0
        hh = h * 0.7 * (0.4 + 0.6 * lift)
        y0 = ty - q * hh
        pts = [(tx + math.cos(a + j * 0.5 + t * 3) * R * 0.5 * sp, y0 - j * 3) for j in range(4)]
        if t < 0.96:
            cv.stroke(pts, 0.5, 1.3 * sz + 0.3, 0.5, 0.95)
            cv.blob(pts[-1][0], pts[-1][1], 1.3 * sz + 0.4, 1.3 * sz + 0.4, 0.97)


def _f_wall(cv, c, t):
    tx, ty, R, h = c['tx'], c['ty'], c['R'], c['h']
    up = _ease(t / 0.3)
    end = _fade(t, 0.65)
    np = cv.np
    hw = c['w'] * 0.36
    top = ty - h * 0.75 * up
    inside = (np.abs(cv.X - tx) < hw) & (cv.Y < ty) & (cv.Y > top)
    shade = 0.55 + 0.25 * (cv.X < tx - hw * 0.3) + 0.12 * ((cv.Y - top) < 3) - 0.1 * (cv.X > tx + hw * 0.5)
    bricks = (((cv.Y - top).astype(int) % 6) == 0) | ((((cv.X + 3 * ((cv.Y - top).astype(int) // 6 % 2)).astype(int)) % 8) == 0)
    cv.glow(tx, (ty + top) / 2, hw + 4, (ty - top) / 2 + 3, 0.6, d=0.34)
    cv.paint(np.where(inside, np.clip(end * 2, 0, 1), 0), np.where(bricks, 0.3, shade) * (0.7 + 0.3 * end) + 0.2 * (1 - end))
    for a, sp, lift, sz, ph in c['Q'][:5]:
        if t > 0.5 and t < 0.97:
            q = (t - 0.5) / 0.5
            cv.shard(tx + math.cos(a) * hw * sp, top + 6 + q * 18 * lift, ph + q * 4, 4 * sz + 1.5, 3 * sz + 1.2, 0.6)


def _f_rise(cv, c, t):
    tx, ty, R, h = c['tx'], c['ty'], c['R'], c['h']
    head = _ease(t / 0.35)
    tail = max(0.0, (t - 0.25) / 0.75)
    y = lambda q: ty - 2 - (h - 8) * q
    if head - tail > 0.02:
        cv.glow(tx, (y(head) + y(tail)) / 2, 5, abs(y(head) - y(tail)) / 2 + 3, 0.55, d=0.34)
        cv.stroke([(tx, y(tail)), (tx + 1, y(head))], 0.5, 2.6, 0.5, 0.97)
    cv.band(tx, ty, R * 0.6 * _ease(t * 2), 1.4 * _fade(t, 0.4) + 0.3, 0.75)
    for a, sp, lift, sz, ph in c['P'][:5]:
        q = max(0.0, head - 0.3 * sp)
        if t < 0.95:
            cv.blob(tx + math.cos(a) * 4 * sp, y(q) + 3, 1.0 * sz + 0.4, 1.4 * sz + 0.4, 0.8)


EFFECT_FORMS = {
    'sparks': _f_sparks, 'dust': _f_dust, 'shards': _f_shards, 'splash': _f_splash, 'flame': _f_flame, 'bones': _f_bones,
    'rays': _f_rays, 'wisps': _f_wisps, 'crack': _f_crack, 'bolt': _f_bolt, 'leaves': _f_leaves, 'smoke': _f_smoke,
    'face': _f_face, 'shield': _f_shield, 'points': _f_points, 'glint': _f_glint, 'implode': _f_implode, 'shock': _f_shock,
    'flamering': _f_flamering, 'marks': _f_marks, 'aura': _f_aura, 'orbit': _f_orbit, 'mist': _f_mist, 'drip': _f_drip,
    'bubbles': _f_bubbles, 'glyph': _f_glyph, 'reticle': _f_reticle, 'chains': _f_chains, 'square': _f_square, 'arc': _f_arc,
    'claw': _f_claw, 'cross': _f_cross, 'crescent': _f_crescent, 'wings': _f_wings, 'streak': _f_streak, 'whirl': _f_whirl,
    'column': _f_column, 'beam': _f_beam, 'spikes': _f_spikes, 'hand': _f_hand, 'threads': _f_threads, 'wall': _f_wall,
    'rise': _f_rise,
}


# ---------------------------------------------------------------------- missiles: a shape on the heading, drawn at heading 0 (east)
def _m_shape(cv, form, x, y, a, L, f, el):
    """the missile's body with its head at (x, y) pointing along a; L its length"""
    c, s = math.cos(a), math.sin(a)
    P = lambda along, across: (x + c * along - s * across, y + s * along + c * across)
    if form in ('arrow', 'bolt_shot', 'dart', 'spear'):
        shaft = {'arrow': 1.0, 'bolt_shot': 0.75, 'dart': 0.85, 'spear': 1.1}[form] * L
        w = {'arrow': 0.9, 'bolt_shot': 1.4, 'dart': 1.3, 'spear': 1.1}[form]
        cv.stroke([P(-shaft, 0), P(-2, 0)], w, w, 0.38, 0.55)
        hl = {'arrow': 6, 'bolt_shot': 6, 'dart': 6, 'spear': 9}[form]
        cv.shard(*P(-hl * 0.4, 0), a, hl, hl * 0.7, 0.85)
        if form in ('arrow', 'bolt_shot'):
            for sg in (-1, 1):
                cv.stroke([P(-shaft + 1, 0), P(-shaft - 3, sg * 3)], 1.0, 0.6, 0.55, 0.45)
        if form == 'spear':
            cv.stroke([P(-shaft, 0), P(-shaft - 6, 0)], 2.0, 0.4, 0.6, 0.4)
    elif form in ('orb', 'spark_orb', 'flame_bolt', 'meteor', 'wraith'):
        r = {'orb': 4.5, 'spark_orb': 5.0, 'flame_bolt': 4.0, 'meteor': 5.5, 'wraith': 4.5}[form]
        tail_k = 0.35 if form == 'meteor' else 0.55
        pts = [P(-L * q, math.sin(q * 7 + f * 2) * (1.6 if form in ('flame_bolt', 'wraith') else 0.4) * q) for q in (1.0, 0.75, 0.5, 0.25, 0)]
        cv.stroke(pts, 0.6, r * 0.85, tail_k, 0.85)
        if form == 'meteor':
            cv.blob(x, y, r, r, 0.42, shade=0.5)
            cv.blob(*P(r * 0.2, -r * 0.2), r * 0.45, r * 0.45, 0.25)
            cv.stroke([P(-r * 1.2, -r * 0.6), P(-r * 2.4, -r * 0.9)], 1.4, 0.4, 0.95, 0.75)
        elif form == 'wraith':
            cv.blob(x, y, r, r * 1.1, 0.75)
            cv.blob(*P(r * 0.1, -r * 0.35), 1.0, 1.0, 0.03, soft=0.3)
            cv.blob(*P(r * 0.1, r * 0.35), 1.0, 1.0, 0.03, soft=0.3)
        else:
            cv.blob(x, y, r, r, 0.78, shade=0.4)
            cv.blob(*P(r * 0.15, -r * 0.3), r * 0.4, r * 0.4, 0.98)
        if form == 'spark_orb':
            for i in range(3):
                b = a + 2 * math.pi * i / 3 + f * 1.1
                cv.stroke([(x + math.cos(b) * r, y + math.sin(b) * r), (x + math.cos(b + 0.4) * (r + 4), y + math.sin(b + 0.4) * (r + 4))],
                          1.0, 0.5, 0.95, 0.7)
    elif form in ('shard_shot', 'ray'):
        cv.stroke([P(-L, 0), P(-L * 0.3, 0)], 0.5, 1.8, 0.4, 0.7)
        cv.shard(*P(-L * 0.28, 0), a, L * 0.7, 5.2 if form == 'shard_shot' else 4.0, 0.85)
    elif form == 'bone_shot':
        rot = a + f * math.pi / 2
        dx, dy = math.cos(rot) * L * 0.33, math.sin(rot) * L * 0.33
        cv.stroke([(x - dx, y - dy), (x + dx, y + dy)], 1.5, 1.5, 0.72, 0.78)
        for sg in (-1, 1):
            cv.blob(x + sg * dx - math.sin(rot) * 1.4, y + sg * dy + math.cos(rot) * 1.4, 1.8, 1.8, 0.85)
            cv.blob(x + sg * dx + math.sin(rot) * 1.4, y + sg * dy - math.cos(rot) * 1.4, 1.8, 1.8, 0.7)
    elif form in ('wheel', 'chain', 'shield_shot'):
        r = {'wheel': 7.5, 'chain': 6.0, 'shield_shot': 7.5}[form]
        cv.stroke([P(-L * 0.9, 0), P(-r, 0)], 0.5, r * 0.6, 0.3, 0.55)
        if form == 'shield_shot':
            cv.blob(x, y, r, r, 0.6, shade=0.45)
            cv.band(x, y, r - 1, 1.2, 0.95, squash=1.0)
            cv.blob(x - 1, y - 1, 1.8, 1.8, 0.98)
        else:
            cv.band(x, y, r - 1.2, 1.5 if form == 'wheel' else 1.8, 0.85, squash=1.0 if form == 'wheel' else 0.55)
            if form == 'wheel':
                for i in range(4):
                    b = f * math.pi / 4 + i * math.pi / 2
                    cv.stroke([(x, y), (x + math.cos(b) * (r - 1), y + math.sin(b) * (r - 1))], 0.9, 0.9, 0.9, 0.7)
                cv.blob(x, y, 1.8, 1.8, 0.98)
    elif form == 'anvil':
        rot = f * math.pi / 2
        np = cv.np
        cv.stroke([P(-L * 0.9, 0), P(-6, 0)], 0.5, 3.5, 0.3, 0.5)
        u = (cv.X - x) * math.cos(rot) + (cv.Y - y) * math.sin(rot)
        v = -(cv.X - x) * math.sin(rot) + (cv.Y - y) * math.cos(rot)
        body = ((np.abs(u) < 7) & (v > -4) & (v < -1)) | ((np.abs(u) < 3) & (v >= -1) & (v < 2)) | ((np.abs(u) < 5) & (v >= 2) & (v < 4))
        cv.paint(np.where(body, 1.0, 0), 0.45 + 0.3 * (v < -2.5) + 0.12 * (u < 0))
    elif form == 'hawk':
        flap = math.sin(f * math.pi) * 0.5
        for sg in (-1, 1):
            cv.stroke([P(-3, 0), P(-8, sg * (8 - 3 * flap)), P(-13, sg * (9 - 2 * flap))], 2.4, 0.6, 0.72, 0.5)
        cv.stroke([P(-12, 0), P(1, 0)], 1.8, 2.2, 0.55, 0.8)
        cv.shard(*P(1, 0), a, 4, 3, 0.9)
        cv.stroke([P(-12, 0), P(-17, 0)], 2.6, 0.6, 0.5, 0.4)


def missile_frames(row, ramp):
    import numpy as np
    out = []
    form = row['form']
    ph = row['phases']
    L = 18 + 7 * row['size']
    for py in range(3):
        for px in range(3):
            vx, vy = px - 1, py - 1
            a = math.atan2(vy, vx) if (vx or vy) else math.pi / 2
            for f in range(ph):
                cv = Cv(32, 32)
                n = math.hypot(vx, vy) or 1
                # the head ahead of the tile centre, the body and tail behind it
                hx, hy = 16 + math.cos(a) * L * 0.45, 16 + math.sin(a) * L * 0.45
                _m_shape(cv, form, hx, hy, a, L, f, row['element'])
                out.append(finish(cv, ramp, row['seed'] * 7, missile=True, step=f))
    return out


# ---------------------------------------------------------------------- frames to pixels
def finish(cv, ramp, seed, missile=False, step=0):
    """the two fields to RGBA: grain, the ramp, the glow level, the rim, specks merged;
    the grain holds still over the loop and a smaller part of it moves each step"""
    import numpy as np
    rs = np.random.RandomState(seed % (2 ** 31))
    g = _noise(rs, cv.h, cv.w, 3) * 0.65 + _noise(rs, cv.h, cv.w, 5) * 0.35
    rm = np.random.RandomState((seed * 31 + step + 1) % (2 ** 31))
    g = g * 0.8 + _noise(rm, cv.h, cv.w, 3) * 0.2
    d = cv.d + g * 0.07
    k = np.clip(cv.k + g * (0.16 if missile else 0.12), 0, 0.999)
    solid = d >= (0.42 if missile else DENS_SOLID)
    glow = (d >= DENS_GLOW) & ~solid & (not missile)
    near = solid.copy()                                 # the glow is a halo: at most 3 px from the body
    for _ in range(3):
        Q = np.pad(near, 1)
        near = near | Q[:-2, 1:-1] | Q[2:, 1:-1] | Q[1:-1, :-2] | Q[1:-1, 2:]
    glow &= near
    N = 8 if missile else 15                            # an effect also takes the mid shades between the ramp's eight
    idx = np.clip((k * N).astype(int), 0, N - 1)
    S = np.pad(solid, 1)
    up, dn, lf, rt = S[:-2, 1:-1], S[2:, 1:-1], S[1:-1, :-2], S[1:-1, 2:]
    rim_lr = solid & (~dn | ~rt)
    rim_ul = solid & (~up | ~lf)
    s1 = 1 if missile else 2
    idx = np.where(rim_lr & (idx < N - 2), idx - 2 * s1, idx)
    idx = np.where(rim_ul & ~rim_lr & (idx < N - 3), idx - s1, idx)
    idx = np.clip(idx, 0, N - 1)
    if missile:                                         # a dark rim round the body: one pixel of the deepest shade
        grow = (up | dn | lf | rt) & ~solid
        idx = np.where(grow, 0, idx)
        solid = solid | grow
    # specks: an inner body pixel two or more shades from all its 8 neighbours takes their middle shade
    P = np.pad(idx, 1, mode='edge')
    nb = [P[1 + dy:P.shape[0] - 1 + dy, 1 + dx:P.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
    far = np.ones(idx.shape, bool)
    for n in nb:
        far &= np.abs(n - idx) >= (2 if missile else 4)
    inner = solid & np.pad(np.pad(solid, 1)[:-2, 1:-1] & np.pad(solid, 1)[2:, 1:-1] & np.pad(solid, 1)[1:-1, :-2] & np.pad(solid, 1)[1:-1, 2:], 0)
    med = np.median(np.stack(nb), axis=0).astype(int)
    idx = np.where(far & inner, med, idx)
    vis = solid | glow
    V = np.pad(vis, 1)
    cnt = sum(V[1 + dy:V.shape[0] - 1 + dy, 1 + dx:V.shape[1] - 1 + dx].astype(int) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
    vis &= cnt >= 2
    solid &= vis
    glow &= vis
    R8 = np.array(ramp, np.float32)
    pal = R8.astype(np.uint8) if missile else np.array(
        [R8[i // 2] if i % 2 == 0 else (R8[i // 2] + R8[i // 2 + 1]) / 2 for i in range(15)]).round().astype(np.uint8)
    img = np.zeros((cv.h, cv.w, 4), np.uint8)
    gidx = np.clip(idx, 2 * s1, 5 * s1)
    img[..., :3] = np.where(solid[..., None], pal[idx], np.where(glow[..., None], pal[gidx], 0))
    img[..., 3] = np.where(solid, 255, np.where(glow, GLOW, 0))
    return img


def context(row):
    w, h = row['w'] * 32, row['h'] * 32
    rnd = random.Random(row['seed'])
    tx = w - 32 * (1 + row.get('dx', 0)) + 16
    ty = h - 32 * (1 + row.get('dy', 0)) + 20                # FEET: the body's standing point (O585)
    big = row['w'] > 1 and row['h'] > 1
    size = row['size']
    if big:
        R = (min(w, h) * 0.5 - 2) * size
    else:
        R = 16.5 * size
    form = row['form']
    c = {'w': w, 'h': h, 'tx': tx, 'ty': ty, 'cx': tx, 'cy': ty - (9 if not big else 8), 'R': R, 'big': big,
         'seed': row['seed'], 'spin': rnd.uniform(0, 2 * math.pi), 'npts': rnd.choice((4, 5, 6, 7)) if form == 'glyph' else 0}
    if row['h'] > row['w']:                              # a tall canvas: the body stands on the bottom tile
        c['cy'] = ty - 10
    np_ = 7 + rnd.randrange(4) + (4 if big else 0)
    c['P'] = _parts(rnd, np_)
    c['Q'] = _parts(rnd, 6 + rnd.randrange(4) + (6 if big else 0))
    c['S'] = [(rnd.uniform(-0.55, 0.55), rnd.uniform(-0.6, 0.45)) for _ in range(5 + rnd.randrange(3))]
    c['C'] = []
    for i in range(3 + rnd.randrange(3) + (3 if big else 0)):
        a = 2 * math.pi * i / 5 + rnd.uniform(-0.4, 0.4)
        x = y = 0.0
        path = [(0.0, 0.0)]
        for j in range(5):
            a += rnd.uniform(-0.6, 0.6)
            step = R * 0.2
            x += math.cos(a) * step
            y += math.sin(a) * step * 0.5
            path.append((x, y))
        c['C'].append(path)
    c['debris'] = DEBRIS[row['element']]
    return c


def frames(row):
    """the frames of a row: a list of H x W x 4 uint8 arrays (a missile: 9 patterns x phases, west/centre/east by north/centre/south)"""
    import numpy as np
    row = dict(row)
    row['form'] = form_of(row)
    ramp = ramp_of(row)
    if row['kind'] == 'missile':
        return missile_frames(row, ramp)
    w, h, ph = row['w'] * 32, row['h'] * 32, row['phases']
    c = context(row)
    draw = EFFECT_FORMS[row['form']]
    out = []
    for f in range(ph):
        if f == ph - 1:                                  # a one-shot ends empty
            out.append(np.zeros((h, w, 4), np.uint8))
            continue
        t = min(1.0, (f + 0.6) / max(ph - 1, 1))
        c['f'] = f
        cv = Cv(w, h)
        draw(cv, c, t)
        out.append(finish(cv, ramp, row['seed'] * 101, step=f))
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
