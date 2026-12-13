#!/usr/bin/env python3
"""The picked spell effects and projectiles of the fourth volume of a purchased spell effect set, for client pair 122 (O1002).

    python3 -I gen_spellcraft4_fx.py table --src DIR [--src DIR] [--write]   # the cut from the sheets alone (no pair) ->
                                                                             # art_import/spellcraft4_fx.csv and .sums
    python3 -I gen_spellcraft4_fx.py build DAT SPR OUT_DIR --src DIR ...     # pair 121 only -> OUT_DIR (Tibia.dat, Tibia.spr,
                                                                             # strips/); the sheets must give the table
    python3 -I gen_spellcraft4_fx.py check          # CI, no art, no pair: table rules, the selection, sums, ids file, tags
    python3 -I gen_spellcraft4_fx.py ids [--check]  # server/data/lib/chaos_spellcraft4_fx_ids.lua, the sc4_ tags of
                                                    # server/data/spells/spell_fx_elements.csv, the catalog
                                                    # server/data/spells/spellcraft4_fx_catalog.csv, the keep rows of
                                                    # art_import/hd_fx_map.csv and this step's block of fallback rows in
                                                    # server/data/lib/chaos_wide_missiles.lua
    python3 -I gen_spellcraft4_fx.py live DAT SPR   # the pair holds every effect and missile at its id, pixel for pixel
                                                    # (pending while client_pair.PAIR_ASSETS < 122)

Owner 2026-12-12 (O1002, pt-BR): "use as que podem se encaixar" (use the effects of the new set that fit). The set (v2.0 of
the fourth volume, docs/CREDITS.md names it and its author; this file does not) has 500 effects in ten families, each drawn
for 32 px and for 64 px tiles, oblique view. The choice is committed apart: art_import/spellcraft4v2_select.csv (288 picks
with the size to read, 32 native or 64 halved, and 212 rejects with their reason). Only the picks are cut here.

The licence lets us edit the art and ship it inside the compiled game files, never pass the sheets on or train a model on
them. No picture is in the repository: committed are this script, the table art_import/spellcraft4_fx.csv (one row per
effect or missile: our name, the pack's family and effect id, the size read, src = 12 hex of the sha256 of the sheet file,
the cut) and art_import/spellcraft4_fx.sums (the digest of every strip). The sheets are read by this local script only;
nothing is sent to a web or AI service.

The cut (the O733 / O896 house rules, gen_spellcraft3_fx.py, every pick):
  size      `size` of the selection: 32 the 32 px sheet, 64 the 64 px sheet halved (gen_pack36_fx.halve: premultiplied 2 x 2
            mean, hard alpha), the anchor tile in tiles either way
  alpha     alpha at least HI of 255 is solid, at least LO the one glow level GLOW (144), under LO gone; lone pixels removed
  layers    the combined sheet (back + front flattened: our engine draws a magic effect in one layer over its tile)
  time      every phase EFFECT_MS (100 ms, docs/SPRITE_CRAFT.md: effects 100 ms a phase), a missile MISSILE_MS (83 ms, the stock
            missiles); the pack's frame order kept
  frames    empty frames dropped, a frame equal to the one before merged into it (its time added: column durs), at most
            MAX_PHASES
  one-shot  ends empty: a blank last phase when the last frame still holds more than END_SHARE of the peak art
  loop      closes: cut to the longest run 0..k whose jump back to frame 0 is at most LOOP_RATIO x the mean step, else out
  place     the pack draws an effect on a character's tile for a body standing a quarter tile right of and below the tile
            middle (24, 24); ours stands on FEET (16.5, 20, O585). The families that sit on the body (BODY: auras, circles,
            impacts, status marks, melee hits) are moved by FOOT_SHIFT whole pixels; the tile families (single-tile blasts,
            bursts, 5x5 areas, waves and cones: footprints of tiles) keep the pack's place. The canvas follows the art (dx, dy:
            the send offset); a side the art runs EDGE_RUN px along gets one more tile
  out       a frame with a dither mesh of MESH_FRAME px or more (clean_pack_dither.mesh_mask; MESH_ALLOW names the picks whose
            hits are fine rune lines, seen at 4x in the selection), art cut by the pack's own frame (EDGE_RUN px on its border,
            not for one-tile art), a loop that does not close, more than MAX_TILES tiles a side, almost no art
  headings  a melee hit, a wave or a cone is 8 effects, n ne e se s sw w nw: all 8 pass or the set is out
Missiles (the projectiles): the 8 heading rows into the client's 3 x 3 direction patterns (gen_pack27_fx.MISSILE_DIR), the
tile middle on MISSILE_CENTRE, every pattern the same phases, at most MAX_MISSILE_TILES a side. Missile ids are 16 bit
(O737): pair 121 ends at missile 419, so these are 420.. (server: data/lib/chaos_wide_missiles.lua, one-byte fallback by
element, FALLBACK_BY_TAG, the rows of this step between its own markers).
Element tag (spell_fx_elements.csv for the effects, the ids file for both): the element of the pack's colour scheme (`kind`
in the set's metadata, KIND_EL), kept only when the measured hue of the art agrees (gen_spellcraft3_fx.hue_ok); else `any`.

Input pair: pair 121 only (dat md5 IN_MD5, 9,756 effects, 419 missiles). New effect ids 9757.. dense, in table order; new
missiles 420.. dense. Needs numpy and Pillow (the fx venv of CI). Deterministic.
"""
import argparse
import csv
import glob
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SELECT = os.path.join(ART, 'spellcraft4v2_select.csv')
SPEC = os.path.join(ART, 'spellcraft4_fx.csv')
SUMS = os.path.join(ART, 'spellcraft4_fx.sums')
HD_MAP = os.path.join(ART, 'hd_fx_map.csv')
LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_spellcraft4_fx_ids.lua')
WIDE = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_wide_missiles.lua')
TAGS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')
CATALOG = os.path.join(ROOT, 'server', 'data', 'spells', 'spellcraft4_fx_catalog.csv')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
import gen_spellcraft3_fx as S  # noqa: E402  (the O896 cut: alpha, lone pixels, frames, loops, canvas, colour)

IN_MD5 = '4512de8992b36c1d3c9ee2bc656814d6'     # client_pair.PAIR_ASSETS_DAT_MD5 of pair 121 (windows-assets d3a21a88)
NEED_EFFECTS, NEED_MISSILES = 9756, 419
FIRST = NEED_EFFECTS + 1
FIRST_MISSILE = NEED_MISSILES + 1
PAIR = 122
PREFIX = 'sc4_'
EFFECT_MS, MISSILE_MS = 100, 83
MAX_PHASES = 48
MAX_TILES = 9
MAX_MISSILE_TILES = 3
MESH_FRAME = 20
MIN_PX = 24
EDGE_RUN = 8
END_SHARE = 0.3
FOOT_SHIFT = (-8, -4)                           # (16.5, 20) - (24, 24), whole pixels
BODY = ('aura', 'circle', 'impact', 'status', 'melee')
DIRS8 = ['e', 'se', 's', 'sw', 'w', 'nw', 'n', 'ne']       # the row order of a directional sheet
OUR_DIRS = ['n', 'ne', 'e', 'se', 's', 'sw', 'w', 'nw']    # our suffix order
META_SHA = '2eb84d24da6e'                       # sha256 (12 hex) of the set's sorted effect ids: the set, not named here
FAMILIES = ['auras', 'circles', 'tile_blasts', 'bursts', 'area_skills', 'impacts', 'status', 'melee', 'waves_cones',
            'projectiles']
CATS = {'auras': 'aura', 'circles': 'circle', 'tile_blasts': 'tile', 'bursts': 'burst', 'area_skills': 'area',
        'impacts': 'impact', 'status': 'status', 'melee': 'melee', 'projectiles': 'missile'}
CAT_VALUES = ('aura', 'circle', 'tile', 'burst', 'area', 'impact', 'status', 'melee', 'cone', 'wave', 'missile')
# a pick whose mesh hits are where fine rune lines cross (a false hit, seen at 4x in the selection)
MESH_ALLOW = {'pyre_compass', 'abyss_keyhole_seal', 'arterial_pact_ring', 'crimson_wax_seal', 'glacier_rune_lock'}
KIND_EL = {'hellfire_ember': 'fire', 'solar_flame': 'fire', 'obsidian_magma': 'fire', 'ash_soot': 'fire',
           'holy_gilded': 'holy', 'amber_honey': 'holy', 'lunar_mist': 'ice',
           'blue_plasma': 'energy', 'storm_volt': 'energy', 'aurora_borealis': 'energy',
           'glacier_frost': 'ice', 'abyssal_tide': 'ice', 'frostfire_cyan': 'ice',
           'emerald_briar': 'earth', 'desert_sand': 'earth', 'venom_acid': 'earth', 'plague_bile': 'earth',
           'spore_biolum': 'earth', 'jade_spirit': 'earth',
           'void_eclipse': 'death', 'blood_crimson': 'death', 'necrotic_soul': 'death', 'ivory_bone': 'death',
           'blood_moon': 'death', 'ruby_garnet': 'death',
           'astral_nebula': 'arcane', 'arcane_cobalt': 'arcane', 'twilight_indigo': 'arcane', 'amethyst_crystal': 'arcane',
           'opal_prism': 'arcane', 'rose_quartz': 'arcane', 'sakura_petal': 'arcane',
           'silver_steel': 'physical', 'mercury_chrome': 'physical', 'copper_verdigris': 'physical', 'clockwork_brass': 'physical'}
ELEMENTS = ('fire', 'ice', 'energy', 'earth', 'holy', 'death', 'arcane', 'physical')
FALLBACK_BY_TAG = S.FALLBACK_BY_TAG
FIELDS = ['kind', 'id', 'name', 'cat', 'eid', 'dir', 'size', 'src', 'loop', 'frames', 'w', 'h', 'phases', 'ms', 'durs', 'dx',
          'dy', 'mx', 'my', 'element', 'hue', 'tag', 'cut', 'why']
CAT_FIELDS = ['kind', 'id', 'name', 'family', 'element', 'shape', 'size', 'frames', 'play']
HD_REASON = 'O1002: a purchased spell effect keeps its pixel art'


# ----------------------------------------------------------------------------------------------------- selection
def read_select(path=None):
    with open(path or SELECT, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def picks(path=None):
    """{effect id: selection row} of the picks"""
    return {r['id']: r for r in read_select(path) if r['pick'] == 'use'}


def cat_of(meta):
    fam = meta.get('category')
    if fam == 'waves_cones':
        return 'cone' if (meta.get('footprint') or {}).get('shape') == 'cone' else 'wave'
    return CATS.get(fam)


# ----------------------------------------------------------------------------------------------------- sources
class Src:
    def __init__(self, eid, meta, size, path):
        self.eid, self.meta, self.size, self.path = eid, meta, size, path
        self.cat = cat_of(meta)

    @property
    def kind(self):
        return 'missile' if self.cat == 'missile' else 'effect'


def find_sheet(roots, rel):
    for r in roots:
        p = os.path.join(r, rel)
        if os.path.isfile(p):
            return p
    return None


def discover(srcs, sel):
    """-> ([Src] in table order, [missing sheets]): the picks of the selection, the sheet of the size picked"""
    meta = None
    roots = []
    for s in srcs:
        roots.append(s)
        for p in sorted(glob.glob(os.path.join(s, '**', 'metadata.json'), recursive=True)):
            d = json.load(open(p, encoding='utf-8'))
            if S.set_sha(d) == META_SHA and meta is None:
                meta = d
                roots.insert(0, os.path.dirname(p))
    if meta is None:
        return [], []
    for s in srcs:                                              # a second folder holds the other size beside its readme
        for p in sorted(glob.glob(os.path.join(s, '**', 'oblique'), recursive=True)):
            if os.path.isdir(p) and os.path.dirname(p) not in roots:
                roots.append(os.path.dirname(p))
    found, missing = [], []
    for e in meta['effects']:
        if e['id'] not in sel:
            continue
        size = sel[e['id']]['size']
        v = (e.get('variants') or {}).get('oblique/' + size)
        path = find_sheet(roots, v['files']['all']) if v else None
        if not path:
            missing.append(e['id'])
            continue
        found.append(Src(e['id'], e, size, path))
    found.sort(key=lambda x: (x.kind == 'missile', FAMILIES.index(x.meta['category']), x.eid))
    return found, missing


def fix(f):
    return S.fix(f)


def halve(f):
    import gen_pack36_fx as P
    return P.halve(f)


def load(src):
    """-> (rows {row: [frames]}, anchor px, loop, directional, edge run, lone pixels removed)"""
    import numpy as np
    from PIL import Image
    e = src.meta
    v = e['variants']['oblique/' + src.size]
    img = np.asarray(Image.open(src.path).convert('RGBA'))
    fw, fh, nrow = v['frame_w'], v['frame_h'], v['rows']
    assert img.shape[0] == fh * nrow and img.shape[1] % fw == 0, (src.eid, img.shape)
    rows, edge, lone = {}, 0, 0
    for r in range(nrow):
        rows[r] = []
        for i in range(img.shape[1] // fw):
            f = img[r * fh:(r + 1) * fh, i * fw:(i + 1) * fw]
            if src.size == '64':
                f = halve(f)
            g, n = fix(f)
            rows[r].append(g)
            edge = max(edge, S.edge_run(g))
            lone += n
    ax, ay = v['anchor_tile']
    directional = bool(e.get('directions')) and nrow == 8
    return rows, (ax * 32, ay * 32), bool(e.get('loop')), directional, edge, lone


# ----------------------------------------------------------------------------------------------------- cutting
def cut(frames, ms, loop):
    """the O896 frame rules at our phase time"""
    old = S.MAX_PHASES
    S.MAX_PHASES = MAX_PHASES
    try:
        return S.cut(frames, ms, loop)
    finally:
        S.MAX_PHASES = old


def tile_sized(src):
    """one-tile frames: art that meets the tile's edge by design, never `clipped`"""
    v = src.meta['variants']['oblique/' + src.size]
    return (v['frame_w'], v['frame_h']) == ((32, 32) if src.size == '32' else (64, 64))


def mesh_px(frames):
    import clean_pack_dither as cpd
    return max(int(cpd.mesh_mask(f).sum()) for f in frames)


def quality(frames, edge, eid):
    """'' or the reason the cut frames are out (edge -1: tile-sized art, no edge rule)"""
    px = [int((f[..., 3] > 0).sum()) for f in frames]
    if max(px) < MIN_PX:
        return 'no_art'
    if edge >= EDGE_RUN:
        return 'clipped'
    if eid not in MESH_ALLOW and mesh_px(frames) >= MESH_FRAME:
        return 'mesh'
    return ''


def element_of(meta):
    return KIND_EL.get(meta.get('kind') or '', '')


def tag_of(el, hue):
    if not el or not hue:
        return 'any'
    h, s, lum = hue
    return el if S.hue_ok(el, h, s, lum) else 'any'


def convert_effect(src, base):
    """-> ([(row, strip)], '') of one pick (8 for a heading set), or ([], reason)"""
    import numpy as np
    rows, anchor, loop, directional, edge, lone = load(src)
    base['cut'] = 'lone %d' % lone
    flat = tile_sized(src)
    if flat:
        edge = -1
    heads = [(d, rows[DIRS8.index(d)]) for d in OUR_DIRS] if directional else [('', rows[0])]
    mx, my = FOOT_SHIFT if src.cat in BODY else (0, 0)
    el = element_of(src.meta)
    out = []
    for hd, fr in heads:
        frames, durs, why = cut(fr, EFFECT_MS, loop)
        why = why or quality(frames, edge, src.eid)
        if why:
            return [], why
        peak = max(int((f[..., 3] > 0).sum()) for f in frames)
        ending = not loop and (frames[-1][..., 3] > 0).sum() > END_SHARE * peak
        name = PREFIX + src.eid + ('_' + hd if hd else '')
        got = S.canvas(frames, anchor, (mx, my), name, MAX_TILES, grow_ok=not flat)
        if got is None:
            return [], 'too_big'
        placed, w, h, dx, dy = got
        if ending:
            placed.append(np.zeros_like(placed[0]))
            durs = durs + [EFFECT_MS]
        strip = np.concatenate(placed, axis=1)
        hue = S.colour(frames)
        r = dict(base, kind='effect', name=name, dir=hd, loop=int(loop), w=w, h=h, phases=len(durs), ms=EFFECT_MS,
                 durs=';'.join(str(x) for x in durs) if any(x != EFFECT_MS for x in durs) else '', dx=dx, dy=dy, mx=mx,
                 my=my, element=el, hue='%d:%.2f:%d' % hue, tag=tag_of(el, hue))
        out.append((r, strip))
    return out, ''


def convert_missile(src, base):
    """-> ([(row, strip)], '') of one projectile: the 3 x 3 direction patterns, or ([], reason)"""
    import numpy as np
    import gen_pack27_fx as G
    rows, anchor, loop, directional, edge, lone = load(src)
    base['cut'] = 'lone %d' % lone
    if not directional:
        return [], 'no_headings'
    n = min(len(rows[r]) for r in range(8))
    live_i = [i for i in range(n) if any(rows[r][i][..., 3].any() for r in range(8))]
    if not live_i:
        return [], 'no_art'
    ms = MISSILE_MS
    keep, durs = [live_i[0]], [ms]
    for i in live_i[1:]:
        if all(np.array_equal(rows[r][i], rows[r][keep[-1]]) for r in range(8)):
            durs[-1] += ms
        else:
            keep.append(i)
            durs.append(ms)
    east = [rows[DIRS8.index('e')][i] for i in keep]
    if len(keep) >= 4 and S.loop_ratio(east) > S.LOOP_RATIO:
        best = S.close_loop(len(keep), lambda k: S.loop_ratio(east[:k]))
        if best is None:
            return [], 'loop_jump'
        keep, durs = keep[:best], durs[:best]
    if len(keep) > MAX_PHASES:
        return [], 'too_long'
    allf = [rows[r][i] for r in range(8) for i in keep]
    why = quality(allf, -1 if tile_sized(src) else edge, src.eid)
    if why:
        return [], why
    if any(not any(rows[DIRS8.index(d)][i][..., 3].any() for i in keep) for d in DIRS8):
        return [], 'no_art'
    centre = (anchor[0] + 16, anchor[1] + 16)
    name = PREFIX + src.eid
    order = [(pat, rows[DIRS8.index(d)][i]) for pat, d in G.MISSILE_DIR.items() for i in keep]
    got = S.canvas([f for _, f in order], centre, G.MISSILE_CENTRE, name, MAX_MISSILE_TILES)
    if got is None:
        return [], 'too_big'
    placed, w, h, dx, dy = got
    k = len(keep)
    W, H = w * 32, h * 32
    strip = np.zeros((3 * H, 3 * W * k, 4), np.uint8)
    for j, (x, y) in enumerate(G.MISSILE_DIR):
        for f in range(k):
            x0 = (x * k + f) * W
            strip[y * H:(y + 1) * H, x0:x0 + W] = placed[j * k + f]
    el = element_of(src.meta)
    hue = S.colour(allf)
    r = dict(base, kind='missile', name=name, dir='', loop=1, w=w, h=h, phases=k, ms=ms,
             durs=';'.join(str(x) for x in durs) if any(x != ms for x in durs) else '', dx=dx, dy=dy, mx=0, my=0,
             element=el, hue='%d:%.2f:%d' % hue, tag=tag_of(el, hue))
    return [(r, strip)], ''


def convert(src):
    base = dict(kind='out', id='', name=PREFIX + src.eid, cat=src.cat, eid=src.eid, dir='', size=src.size,
                src=S.sha12(src.path), loop=int(bool(src.meta.get('loop'))), frames=int(src.meta.get('frames') or 0), w='',
                h='', phases='', ms=MISSILE_MS if src.kind == 'missile' else EFFECT_MS, durs='', dx='', dy='', mx='', my='',
                element=element_of(src.meta), hue='', tag='', cut='', why='')
    got, why = (convert_missile if src.kind == 'missile' else convert_effect)(src, base)
    if why:
        return [], dict(base, why=why)
    return got, None


STRIPS = None


def work(src):
    """one pick -> ([rows with the strip digest], out row or None); the strips go to STRIPS as PNG"""
    from PIL import Image
    import numpy as np
    got, out = convert(src)
    rows = []
    for r, s in got:
        r['sum'] = S.digest(s)
        if STRIPS:
            Image.fromarray(np.ascontiguousarray(s)).save(os.path.join(STRIPS, r['name'] + '.png'), optimize=False)
        rows.append(r)
    return rows, out


def set_strips(path):
    global STRIPS
    STRIPS = path


def run_all(srcs, jobs, strips=None):
    """the cut of every pick -> (rows with ids, out rows, missing sheets)"""
    from multiprocessing import Pool
    found, missing = discover(srcs, picks())
    if not found:
        sys.exit('no metadata of the set under %s' % ', '.join(srcs))
    if jobs > 1:
        with Pool(jobs, initializer=set_strips, initargs=(strips,)) as p:
            res = p.map(work, found, chunksize=2)
    else:
        set_strips(strips)
        res = [work(s) for s in found]
    rows, outs = [], []
    for got, o in res:
        rows += got
        if o:
            outs.append(o)
    assign_ids(rows)
    return rows, outs, missing


# ----------------------------------------------------------------------------------------------------- table
def assign_ids(rows):
    e = m = 0
    for r in rows:
        if r['kind'] == 'effect':
            r['id'] = FIRST + e
            e += 1
        else:
            r['id'] = FIRST_MISSILE + m
            m += 1
    return e, m


def spec_text(rows, outs):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    w.writerows(outs)
    ne = sum(1 for r in rows if r['kind'] == 'effect')
    nm = len(rows) - ne
    w.writerow(dict(kind='total', id=ne, name='effects_%d_%d' % (FIRST, FIRST + ne - 1)))
    w.writerow(dict(kind='total', id=nm, name='missiles_%d_%d' % (FIRST_MISSILE, FIRST_MISSILE + nm - 1)))
    return buf.getvalue()


def sums_text(rows):
    return ''.join('%s  %s\n' % (r['sum'], r['name']) for r in rows)


def read_all(path=None):
    with open(path or SPEC, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def read_spec(path=None):
    return [r for r in read_all(path) if r['kind'] in ('effect', 'missile')]


def read_outs(path=None):
    return [r for r in read_all(path) if r['kind'] == 'out']


def read_total(path=None):
    return [int(r['id']) for r in read_all(path) if r['kind'] == 'total']


def read_sums(path=None):
    return dict(l.strip().split('  ', 1)[::-1] for l in open(path or SUMS) if l.strip())


def durations(r):
    return [int(x) for x in r['durs'].split(';')] if r['durs'] else [int(r['ms'])] * int(r['phases'])


def table_errors(rows, outs=(), sel=None):
    """rules of the table that hold without art (sel: the picks of the selection, {id: row})"""
    errs = []
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    if [int(r['id']) for r in eff] != list(range(FIRST, FIRST + len(eff))):
        errs.append('effect ids are not %d.. in order' % FIRST)
    if [int(r['id']) for r in mis] != list(range(FIRST_MISSILE, FIRST_MISSILE + len(mis))):
        errs.append('missile ids are not %d.. in order' % FIRST_MISSILE)
    if rows and max(int(r['id']) for r in rows) > 65535:
        errs.append('an id past 65535')
    if [r['kind'] for r in rows] != ['effect'] * len(eff) + ['missile'] * len(mis):
        errs.append('the effects come before the missiles')
    names = [r['name'] for r in rows] + [r['name'] for r in outs]
    if len(set(names)) != len(names):
        errs.append('names are not unique')
    sets = {}
    for r in list(rows) + list(outs):
        if not r['name'].startswith(PREFIX + r['eid']) or r['cat'] not in CAT_VALUES:
            errs.append('%s: name, effect id or category' % r['name'])
        if len(r['src']) != 12 or any(c not in '0123456789abcdef' for c in r['src']):
            errs.append('%s: src is not 12 hex' % r['name'])
        if r['size'] not in ('32', '64'):
            errs.append('%s: size is 32 or 64' % r['name'])
        if sel is not None:
            p = sel.get(r['eid'])
            if not p:
                errs.append('%s: not a pick of the selection' % r['name'])
            elif (p['size'], p['src']) != (r['size'], r['src']):
                errs.append('%s: size or src differ from the selection' % r['name'])
        if r['kind'] == 'out':
            if not r['why'] or r['id']:
                errs.append('%s: an out row has a reason and no id' % r['name'])
            continue
        if r['why']:
            errs.append('%s: a kept row has no reason to be out' % r['name'])
        if (r['kind'] == 'missile') != (r['cat'] == 'missile'):
            errs.append('%s: only the projectiles are missiles' % r['name'])
        cap = MAX_MISSILE_TILES if r['kind'] == 'missile' else MAX_TILES
        w, h, dx, dy, ph, ms = (int(r[k]) for k in ('w', 'h', 'dx', 'dy', 'phases', 'ms'))
        if not (1 <= w <= cap and 1 <= h <= cap and 0 <= dx < w and 0 <= dy < h):
            errs.append('%s: size or offset' % r['name'])
        if ms != (MISSILE_MS if r['kind'] == 'missile' else EFFECT_MS):
            errs.append('%s: phase time' % r['name'])
        durs = durations(r)
        if not (1 <= ph <= MAX_PHASES + 1 and len(durs) == ph and all(d % ms == 0 for d in durs)):
            errs.append('%s: phases or durations' % r['name'])
        if r['tag'] not in ('any', r['element']) or (r['element'] and r['element'] not in ELEMENTS):
            errs.append('%s: tag' % r['name'])
        want = FOOT_SHIFT if r['cat'] in BODY else (0, 0)
        if (int(r['mx']), int(r['my'])) != want:
            errs.append('%s: the move is %s for a %s' % (r['name'], want, r['cat']))
        if r['dir']:
            sets.setdefault(r['name'][:-len(r['dir']) - 1], []).append(r['dir'])
    for base, ds in sets.items():
        if ds != OUR_DIRS:
            errs.append('%s: the headings are not %s in order' % (base, ' '.join(OUR_DIRS)))
    return errs


def table(srcs, write, jobs):
    """the cut of the picks from the sheets alone -> the table and the sums (written with --write, else compared)"""
    rows, outs, missing = run_all(srcs, jobs)
    if missing:
        sys.exit('missing sheets: %s' % ' '.join(missing[:20]))
    str_rows = [{k: str(v) for k, v in r.items()} for r in rows]
    str_outs = [{k: str(v) for k, v in o.items()} for o in outs]
    errs = table_errors(str_rows, str_outs, picks())
    if errs:
        sys.exit('\n'.join(errs[:40]))
    ne = sum(1 for r in rows if r['kind'] == 'effect')
    nm = len(rows) - ne
    print('picks %d, effects %d (%d..%d), missiles %d (%d..%d), out %d' % (
        len({r['eid'] for r in rows}) + len(outs), ne, FIRST, FIRST + ne - 1, nm, FIRST_MISSILE, FIRST_MISSILE + nm - 1,
        len(outs)))
    for o in outs:
        print('  out %-10s %s' % (o['why'], o['eid']))
    texts = {SPEC: spec_text(rows, outs), SUMS: sums_text(rows)}
    if write:
        for p, t in texts.items():
            open(p, 'w', newline='').write(t)
            print('wrote', os.path.relpath(p, ROOT))
        return 0
    bad = [p for p, t in texts.items() if not os.path.exists(p) or open(p, newline='').read() != t]
    for p in bad:
        print('%s differs from the sheets (run table --write after a wanted change)' % os.path.relpath(p, ROOT))
    return 1 if bad else 0


# ----------------------------------------------------------------------------------------------------- pair
def dat_md5(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def pair_ok(dat_path, dat):
    return dat_md5(dat_path) == IN_MD5 and len(dat.effects) == NEED_EFFECTS and len(dat.missiles) == NEED_MISSILES


def import_spec(path, strips, rows):
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua', 'blank'])
        for r in rows:
            w.writerow(['', r['kind'], r['name'], os.path.join(strips, r['name'] + '.png'), r['w'], r['h'], r['phases'],
                        r['ms'], r['dx'], r['dy'], r['cat'], 'soft', ';'.join(str(d) for d in durations(r)), '', ''])


CHUNK = 600                                 # things per import_fx_art.py run (it holds every frame of a run in memory)


def build(dat, spr, out, srcs, jobs):
    import shutil
    from datspr import Dat
    d = Dat(dat)
    if not pair_ok(dat, d):
        sys.exit('refused: the input pair is not pair 121 (dat md5 %s, %d effects, %d missiles; this step needs md5 %s with '
                 '%d effects and %d missiles)' % (dat_md5(dat), len(d.effects), len(d.missiles), IN_MD5, NEED_EFFECTS,
                                                  NEED_MISSILES))
    del d
    out = os.path.abspath(out)
    strips = os.path.join(out, 'strips')
    os.makedirs(strips, exist_ok=True)
    rows, outs, missing = run_all(srcs, max(1, jobs), strips)
    if missing:
        sys.exit('missing sheets: %s' % ' '.join(missing[:20]))
    str_rows = [{k: str(v) for k, v in r.items()} for r in rows]
    texts = {SPEC: spec_text(rows, outs), SUMS: sums_text(rows)}
    bad = [p for p, t in texts.items() if not os.path.exists(p) or open(p, newline='').read() != t]
    if bad:
        sys.exit('the sheets do not give the committed %s (run table --write after a wanted change)' % ', '.join(
            os.path.relpath(p, ROOT) for p in bad))
    eff = [r for r in str_rows if r['kind'] == 'effect']
    mis = [r for r in str_rows if r['kind'] == 'missile']
    parts = [eff[k:k + CHUNK] for k in range(0, len(eff), CHUNK)] + ([mis] if mis else [])
    cur_dat, cur_spr, prev = dat, spr, None
    first_e = FIRST
    for k, part in enumerate(parts):
        spec = os.path.join(strips, 'import_%03d.csv' % k)
        is_mis = part is mis
        import_spec(spec, strips, part)
        last = k == len(parts) - 1
        step_out = out if last else os.path.join(out, 'part_%03d' % k)
        cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', cur_dat, '--ours-spr', cur_spr,
               '--out-dir', step_out, '--spec', spec, '--keep-donor-names', '--wide-missiles']
        if is_mis:
            cmd += ['--expect-first-missile', str(FIRST_MISSILE)]
        else:
            cmd += ['--expect-first-effect', str(first_e)]
            first_e += len(part)
        if subprocess.run(cmd).returncode:
            sys.exit('import_fx_art.py failed')
        if prev:
            shutil.rmtree(prev)
        prev = None if last else step_out
        cur_dat, cur_spr = os.path.join(step_out, 'Tibia.dat'), os.path.join(step_out, 'Tibia.spr')
        for f in ('chaos_vfx_art.lua', 'vfx_art_catalog.csv'):             # this step's ids come from the table
            p_ = os.path.join(step_out, f)
            if os.path.exists(p_):
                os.remove(p_)
    return live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), pending_ok=False)


# ----------------------------------------------------------------------------------------------------- server files
def total_ms(r):
    return sum(durations(r))


def fallback(r):
    return FALLBACK_BY_TAG[r['tag']]


def lua_text(rows):
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    ne, nm = len(eff), len(mis)
    L = ['-- GENERATED by client/tools/sprites/gen_spellcraft4_fx.py from art_import/spellcraft4_fx.csv (O1002). Do not edit by hand.',
         '-- The picked spell effects and projectiles of a purchased 32 px spell effect set (docs/CREDITS.md), drawn by client pair %d:' % PAIR,
         '-- %d effects at the ids %d..%d and %d missiles at %d..%d.' % (ne, FIRST, FIRST + ne - 1, nm, FIRST_MISSILE,
                                                                      FIRST_MISSILE + nm - 1),
         '-- A melee hit, a wave or a cone has 8 entries, <name>_n .. <name>_nw (the heading from the caster).',
         '-- dx, dy: the send offset (the bottom-right tile of the art is the target tile + dx, dy); ms: the whole play (an',
         '-- effect) or one loop (a missile); el: the element tag; fb: the one-byte missile a client without 16-bit missiles',
         '-- sees instead (also in data/lib/chaos_wide_missiles.lua). Sent only through data/lib/chaos_spellcraft4_fx.lua,',
         '-- which sends nothing while config.lua chaosClientPair is below %d.' % PAIR,
         'ChaosSpellcraft4FxIds = {',
         '\tpair = %d, first = %d, count = %d, missileFirst = %d, missileCount = %d,' % (PAIR, FIRST, ne, FIRST_MISSILE, nm),
         '\teffects = {']
    for r in eff:
        L.append('\t\t%s = {id = %s, dx = %s, dy = %s, ms = %d, el = "%s"},' % (
            r['name'], r['id'], r['dx'], r['dy'], total_ms(r), r['tag']))
    L += ['\t},', '\tmissiles = {']
    for r in mis:
        L.append('\t\t%s = {id = %s, dx = %s, dy = %s, ms = %d, el = "%s", fb = %d},' % (
            r['name'], r['id'], r['dx'], r['dy'], total_ms(r), r['tag'], fallback(r)))
    L += ['\t},', '}']
    return '\n'.join(L) + '\n'


def tags_text(rows):
    """spell_fx_elements.csv with this step's effect rows (id, name, element) in id order, the other rows as they are"""
    with open(TAGS, encoding='utf-8', newline='') as fh:
        keep = [l for l in fh.read().splitlines() if not (l.split(',')[1:2] and l.split(',')[1].startswith(PREFIX))]
    mine = ['%s,%s,%s' % (r['id'], r['name'], r['tag']) for r in rows if r['kind'] == 'effect']
    return '\n'.join(keep[:1] + sorted(keep[1:] + mine, key=lambda l: int(l.split(',')[0]))) + '\n'


def catalog_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CAT_FIELDS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow(dict(kind=r['kind'], id=r['id'], name=r['name'], family=r['cat'], element=r['tag'],
                        shape=r['cat'] + (':' + r['dir'] if r['dir'] else ''), size='%sx%s' % (r['w'], r['h']),
                        frames=r['phases'], play='loop' if r['loop'] == '1' else 'once'))
    return buf.getvalue()


def hd_text(rows):
    """hd_fx_map.csv with a keep row for every effect and missile of this step (the pixel art stays with HD on)"""
    with open(HD_MAP, encoding='utf-8', newline='') as fh:
        lines = fh.read().splitlines()
    head, body = lines[0], [l for l in lines[1:] if not l.split(',')[8:9] == [HD_REASON]]
    mine = []
    for r in rows:
        mine.append('%s,%s,keep,%d,%d,0,0,normal,%s,%s/%s %sx%spx %sf' % (
            r['kind'], r['id'], max(1, min(8, max(int(r['w']), int(r['h'])))), 0 if r['kind'] == 'missile' else total_ms(r),
            HD_REASON, r['tag'], r['cat'], int(r['w']) * 32, int(r['h']) * 32, r['phases']))
    order = {'effect': 0, 'missile': 1}
    allr = body + mine
    allr.sort(key=lambda l: (order[l.split(',')[0]], int(l.split(',')[1])))
    return '\n'.join([head] + allr) + '\n'


WIDE_BEGIN = '\t-- BEGIN gen_spellcraft4_fx.py (O1002): the projectiles of pair 122, one-byte fallback by element'
WIDE_END = '\t-- END gen_spellcraft4_fx.py'


def wide_text(rows):
    """chaos_wide_missiles.lua with this step's fallback rows between its markers in C.FALLBACK"""
    text = open(WIDE, encoding='utf-8', newline='').read()
    block = ['\t[%s] = %d,' % (r['id'], fallback(r)) for r in rows if r['kind'] == 'missile']
    return S.replace_fallback_block(text, WIDE_BEGIN, WIDE_END, block)


def ids(check, rows=None):
    rows = read_spec() if rows is None else rows
    want = {LUA: lua_text(rows), TAGS: tags_text(rows), CATALOG: catalog_text(rows), HD_MAP: hd_text(rows),
            WIDE: wide_text(rows)}
    if check:
        bad = 0
        for p, text in want.items():
            have = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else None
            print(os.path.relpath(p, ROOT) + (': up to date' if have == text else ': OUT OF DATE (run gen_spellcraft4_fx.py ids)'))
            bad += have != text
        return 1 if bad else 0
    for p, text in want.items():
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
        print('wrote', os.path.relpath(p, ROOT))
    return 0


# the set's title and its author, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ['pixel' + ' spellcraft', 'pixel' + '_spellcraft', 'vol' + '. 4', 'vol' + '_4']


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS) or bool(S.PACK_RE.search(t))


def check():
    rows = read_spec() if os.path.exists(SPEC) else []
    outs = read_outs() if os.path.exists(SPEC) else []
    sel = picks()
    errs = table_errors(rows, outs, sel)
    ne = sum(1 for r in rows if r['kind'] == 'effect')
    nm = len(rows) - ne
    if not rows or read_total() != [ne, nm]:
        errs.append('spellcraft4_fx.csv: no rows, or the total rows do not record the %d effects and %d missiles' % (ne, nm))
    if {r['eid'] for r in rows} | {o['eid'] for o in outs} != set(sel) or len({r['eid'] for r in rows}) + len(outs) != len(sel):
        errs.append('spellcraft4_fx.csv: every pick of the selection is an effect, a missile or an out row, once')
    if len(read_select()) != 500 or len(sel) != 288:
        errs.append('spellcraft4v2_select.csv: 500 rows, 288 picks')
    sums = [l.split('  ', 1)[1].strip() for l in open(SUMS) if l.strip()] if os.path.exists(SUMS) else []
    if sums != [r['name'] for r in rows]:
        errs.append('spellcraft4_fx.sums does not list the table names in order')
    for p in (SPEC, SUMS, LUA, CATALOG, SELECT, os.path.abspath(__file__)):     # no pack name outside docs/CREDITS.md
        text = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
        if names_pack(text):
            errs.append('%s names the pack' % os.path.relpath(p, ROOT))
        if '.png' in text.lower() and p != os.path.abspath(__file__):
            errs.append('%s names a picture file' % os.path.relpath(p, ROOT))
    for e in errs[:40]:
        print(e)
    bad = ids(True) if rows else 1
    print('spellcraft4 fx: %d effects %d..%d, %d missiles %d..%d, %d out, %s' % (
        ne, FIRST, FIRST + ne - 1, nm, FIRST_MISSILE, FIRST_MISSILE + nm - 1, len(outs),
        'OK' if not errs and not bad else 'PROBLEMS'))
    return 1 if errs or bad else 0


def live(dat_path, spr_path, pending_ok=None):
    """the pair holds each effect and missile at its id: size, phases, durations and the pixels of the sums. A pair that ends
    at effect 9756 is pending while client_pair.PAIR_ASSETS < PAIR"""
    import numpy as np
    from datspr import Dat, Spr
    from import_vfx import render_back
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    dat = Dat(dat_path)
    rows = read_spec()
    ne = sum(1 for r in rows if r['kind'] == 'effect')
    nm = len(rows) - ne
    if len(dat.effects) == NEED_EFFECTS and pending_ok:
        print('spellcraft4 fx live: pending (pair %d, windows-assets is older): the pair ends at effect %d' % (PAIR, NEED_EFFECTS))
        return 0
    spr = Spr(spr_path)
    sums = read_sums()
    errs = []
    if len(dat.effects) < FIRST + ne - 1 or len(dat.missiles) < FIRST_MISSILE + nm - 1:
        errs.append('the pair has %d effects and %d missiles' % (len(dat.effects), len(dat.missiles)))
    for r in rows if not errs else []:
        mis = r['kind'] == 'missile'
        t = (dat.missiles if mis else dat.effects)[int(r['id']) - 1]
        ph, w, h = int(r['phases']), int(r['w']), int(r['h'])
        if (t.w, t.h, t.phases) != (w, h, ph):
            errs.append('%s: size or phases differ at %s' % (r['name'], r['id']))
            continue
        if t.anim and list(t.anim[3][0::2]) != durations(r):
            errs.append('%s: durations differ' % r['name'])
        back = render_back(t, spr, 1)
        if mis:
            W, H = w * 32, h * 32
            strip = np.zeros((3 * H, 3 * W * ph, 4), np.uint8)
            for y in range(3):
                for x in range(3):
                    for f in range(ph):
                        strip[y * H:(y + 1) * H, (x * ph + f) * W:(x * ph + f + 1) * W] = back[(f, x, y, 0)]
        else:
            strip = np.concatenate([back[(f, 0, 0, 0)] for f in range(ph)], axis=1).copy()
        strip[strip[..., 3] == 0] = 0
        if S.digest(strip) != sums.get(r['name']):
            errs.append('%s: pixels differ from the sum' % r['name'])
    for e in errs[:40]:
        print(e)
    print('spellcraft4 fx live: %d effects at %d..%d, %d missiles at %d..%d, %s' % (
        ne, FIRST, FIRST + ne - 1, nm, FIRST_MISSILE, FIRST_MISSILE + nm - 1,
        'OK' if not errs else '%d problem(s)' % len(errs)))
    return 1 if errs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['table', 'build', 'check', 'ids', 'live'])
    ap.add_argument('rest', nargs='*')
    ap.add_argument('--src', action='append', default=[])
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--jobs', type=int, default=max(1, min(4, os.cpu_count() or 1)))
    a = ap.parse_args()
    if a.cmd == 'table':
        if not a.src:
            sys.exit('table --src DIR [--src DIR ...] [--write]')
        return table(a.src, a.write, a.jobs)
    if a.cmd == 'build':
        if not a.src or len(a.rest) != 3:
            sys.exit('build DAT SPR OUT_DIR --src DIR [--src DIR ...]')
        return build(a.rest[0], a.rest[1], a.rest[2], a.src, a.jobs)
    if a.cmd == 'ids':
        return ids(a.check)
    if a.cmd == 'live':
        if len(a.rest) != 2:
            sys.exit('live DAT SPR')
        return live(*a.rest)
    return check()


if __name__ == '__main__':
    sys.exit(main())
