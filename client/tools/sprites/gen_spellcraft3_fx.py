#!/usr/bin/env python3
"""The spell effects and projectiles of a purchased 32 px spell effect set, appended to pair 105 (O896; client pair 106).

    python3 -I gen_spellcraft3_fx.py build DAT SPR OUT_DIR --src DIR            # OUT_DIR gets Tibia.dat, Tibia.spr, strips/
    python3 -I gen_spellcraft3_fx.py build DAT SPR OUT_DIR --src DIR --write    # also writes the table and the sums
    python3 -I gen_spellcraft3_fx.py check          # CI, no art, no pair: table rules, sums, ids file, tags, catalog agree
    python3 -I gen_spellcraft3_fx.py ids [--check]  # server/data/lib/chaos_spellcraft3_fx_ids.lua, the tags of
                                                    # server/data/spells/spell_fx_elements.csv, the catalog
                                                    # server/data/spells/spellcraft3_fx_catalog.csv, the keep rows of
                                                    # art_import/hd_fx_map.csv and the fallback rows of
                                                    # server/data/lib/chaos_wide_missiles.lua
    python3 -I gen_spellcraft3_fx.py live DAT SPR   # the pair holds every effect and missile at its id, pixel for pixel
                                                    # (pending while client_pair.PAIR_ASSETS < 106)

Owner 2026-12-06 (O896): the 500 effects of the third volume of a purchased spell effect set (docs/CREDITS.md names it and
its author; this file does not) go into pair 106. The set ships every effect in two views and two tile sizes; only the
oblique 32 px renders are read (the game's own angle and size): auras, magic circles, tile fields, bursts, impacts,
status skins and melee hits become effects, the projectiles become missiles.

The licence lets us edit the art and ship it inside the compiled game files, never pass the sheets on or train a model on
them. So no picture is in the repository: committed are this script, the table art_import/spellcraft3_fx.csv (one row per
effect or missile: our name, the pack's category and effect id, src = 12 hex of the sha256 of the sheet file, the cut) and
art_import/spellcraft3_fx.sums (the digest of every built strip). The sheets are read by this local script only; nothing
is sent to a web or AI service.

The cut (the O733 house rules of gen_wst_more_fx.py, every effect):
  alpha     the soft glows quantised: alpha at least HI of 255 is solid, at least LO the one glow level GLOW (144,
            docs/SPRITE_STYLE.md), under LO gone; then the lone pixels (anim_fixes.isolated_px) removed
  layers    the set draws 290 effects as a back and a front layer round a body. Our engine draws a magic effect in one
            layer over the creatures of its tile, so the combined sheet is read (flattened, as the set's own readme
            allows); the back and front sheets are not used
  frames    empty frames dropped, a frame equal to the one before merged into it (its time added: column durs), at most
            MAX_PHASES
  one-shot  ends empty: a blank last phase when the last frame still holds more than END_SHARE of the peak art
  loop      closes: cut to the longest run 0..k whose jump back to frame 0 is at most LOOP_RATIO x the mean step, else out
  place     the pack's anchor tile on the target tile; a non-directional effect whose art centre is more than CENTRE_PX
            from the tile middle is moved by whole pixels onto it; the canvas follows the art (dx, dy: send offset)
  out       a dither or dissolve mesh (clean_pack_dither.mesh_mask, MESH_PX), art cut by the pack's own frame (EDGE_RUN px
            on its border), a loop that does not close, more than MAX_TILES tiles a side, almost no art
  headings  a directional burst or melee hit is 8 effects, n ne e se s sw w nw: all 8 pass or the set is out
Missiles (the projectiles): the 8 heading rows into the client's 3 x 3 direction patterns (gen_pack27_fx.MISSILE_DIR, the
centre pattern flies south), the anchor tile's middle on MISSILE_CENTRE, every pattern the same phases (a frame merged only
when all eight headings repeat it), at most MAX_MISSILE_TILES a side. Missile ids are one byte on the wire of a client
without the 16-bit missiles of O737, and pair 105 ends at missile 253; 254 is the engine's weapon-type marker and 255 the
last one-byte id, so both stay blank and the projectiles start at FIRST_MISSILE = 256 (server: data/lib/chaos_wide_missiles.lua
gates them on client_pair.PAIR_MISSILE_U16 and the engine patch; every missile has a one-byte fallback by its element,
FALLBACK_BY_TAG, the rows this script writes into that file).
Element tag (spell_fx_elements.csv for the effects, the ids file for both): the element the pack's effect id names
(ELEMENT_WORDS), kept only when the measured hue of the art agrees (HUE_OK); else `any`.

Input pair: pair 105 only (dat md5 IN_MD5, 8,457 effects, 253 missiles). New effect ids 8458.. dense, in table order; new
missiles 254, 255 blank, then 256.. dense. Needs numpy and Pillow (the fx venv of CI). Deterministic.
"""
import argparse
import colorsys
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
SPEC = os.path.join(ART, 'spellcraft3_fx.csv')
SUMS = os.path.join(ART, 'spellcraft3_fx.sums')
HD_MAP = os.path.join(ART, 'hd_fx_map.csv')
LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_spellcraft3_fx_ids.lua')
WIDE = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_wide_missiles.lua')
TAGS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')
CATALOG = os.path.join(ROOT, 'server', 'data', 'spells', 'spellcraft3_fx_catalog.csv')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

IN_MD5 = '0d46d4b6de708e0e1ef1457b50138153'     # client_pair.PAIR_ASSETS_DAT_MD5 of pair 105
NEED_EFFECTS, NEED_MISSILES = 8457, 253
FIRST = NEED_EFFECTS + 1
PAD_MISSILES = (254, 255)                       # kept blank: the weapon-type marker and the last one-byte id
FIRST_MISSILE = 256
PAIR = 106
PREFIX = 'sc3_'
LO, HI = 0.22, 0.6                              # alpha / 255: >= HI solid, >= LO the glow level, else gone
GLOW = 144
MAX_PHASES = 48
MAX_TILES = 9
MAX_MISSILE_TILES = 3
END_SHARE = 0.3
LOOP_RATIO = 2.5
CENTRE_PX = 12
MESH_PX = 100
EDGE_RUN = 8
MIN_PX = 24
FEET_NONE = (0, 0)
DIRS8 = ['e', 'se', 's', 'sw', 'w', 'nw', 'n', 'ne']       # the row order of a directional sheet
OUR_DIRS = ['n', 'ne', 'e', 'se', 's', 'sw', 'w', 'nw']    # our suffix order
META_SHA = 'f1483960658e'                       # sha256 (12 hex) of the set's sorted effect ids: the set, not named here
CATS = {'auras': 'aura', 'circles': 'circle', 'fields': 'field', 'bursts': 'burst', 'impacts': 'impact',
        'status': 'status', 'melee': 'melee', 'projectiles': 'missile'}
ELEMENT_WORDS = [
    ('fire', 'flame fire ember watchfire'),
    ('ice', 'frost crystal tide faceted glass'),
    ('energy', 'thunder arc'),
    ('earth', 'venom verdant sand stone terra bramble spore geode quicksand pitch'),
    ('holy', 'radiant healing'),
    ('death', 'shadow void grave blood abyssal cursed'),
    ('arcane', 'arcane spirit star mirage orrery'),
    ('physical', 'steel gale zephyr iron sawblade dart'),
]
WORD_EL = {w: el for el, ws in ELEMENT_WORDS for w in ws.split()}
TAGS_ALL = ('any',) + tuple(el for el, _ in ELEMENT_WORDS)
# the one-byte missile a client without 16-bit missiles sees instead (the stock element missiles of the engine)
FALLBACK_BY_TAG = {'fire': 4, 'energy': 5, 'death': 11, 'ice': 29, 'earth': 30, 'holy': 31, 'arcane': 36,
                   'physical': 10, 'any': 36}
FIELDS = ['kind', 'id', 'name', 'cat', 'eid', 'dir', 'src', 'loop', 'frames', 'w', 'h', 'phases', 'ms', 'durs', 'dx', 'dy',
          'mx', 'my', 'element', 'hue', 'tag', 'cut', 'why']
CAT_FIELDS = ['kind', 'id', 'name', 'family', 'element', 'shape', 'size', 'frames', 'play']
HD_REASON = 'O896: a purchased spell effect keeps its pixel art'


# ----------------------------------------------------------------------------------------------------- choice
def name_element(eid):
    for t in str(eid or '').lower().split('_'):
        if t in WORD_EL:
            return WORD_EL[t]
    return ''


def hue_ok(el, h, s, lum):
    """does the measured colour (hue degrees, saturation 0..1, luma 0..255) fit the element of the name"""
    pale = s < 0.25
    return {
        'fire': (h <= 55 or h >= 330) and not pale,
        'ice': 160 <= h <= 255 or (pale and lum > 140),
        'energy': 35 <= h <= 80 or 160 <= h <= 300 or (pale and lum > 140),
        'earth': 45 <= h <= 175 or (15 <= h <= 50 and lum < 160),
        'holy': 30 <= h <= 80 or (pale and lum > 130),
        'death': h >= 230 or h <= 25 or lum < 90 or pale,
        'arcane': 215 <= h <= 345,
        'physical': pale or 15 <= h <= 60,
    }.get(el, False)


def tag_of(el, hue):
    if not el or not hue:
        return 'any'
    h, s, lum = hue
    return el if hue_ok(el, h, s, lum) else 'any'


def colour(frames):
    """(hue degrees, mean saturation, mean luma) of the kept pixels; the hue is the saturation-weighted circular mean"""
    import numpy as np
    px = np.concatenate([f[f[..., 3] > 0][:, :3] for f in frames if (f[..., 3] > 0).any()]).astype(np.float64) / 255.0
    if len(px) > 20000:
        px = px[:: len(px) // 20000 + 1]
    mx, mn = px.max(1), px.min(1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-9), 0)
    hs = np.array([colorsys.rgb_to_hsv(*p)[0] for p in px]) * 2 * math.pi
    x, y = float((np.cos(hs) * s).sum()), float((np.sin(hs) * s).sum())
    h = (math.degrees(math.atan2(y, x)) + 360) % 360
    lum = float((px @ np.array([0.299, 0.587, 0.114])).mean() * 255)
    return round(h), round(float(s.mean()), 2), round(lum)


# ----------------------------------------------------------------------------------------------------- sources
class Src:
    def __init__(self, eid, cat, meta, path):
        self.eid, self.cat, self.meta, self.path = eid, cat, meta, path

    @property
    def kind(self):
        return 'missile' if self.cat == 'missile' else 'effect'


def sha12(path):
    with open(path, 'rb') as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:12]


def set_sha(meta):
    return hashlib.sha256(','.join(sorted(str(e.get('id', '')) for e in meta.get('effects', []))).encode()).hexdigest()[:12]


def discover(srcs):
    """-> ([Src] in table order: effects by category and id, then the missiles, [missing sheets])"""
    found, missing, seen = [], [], set()
    for s in srcs:
        for p in sorted(glob.glob(os.path.join(s, '**', 'metadata.json'), recursive=True)):
            d = json.load(open(p, encoding='utf-8'))
            if set_sha(d) != META_SHA:
                continue
            root = os.path.dirname(p)
            for e in d['effects']:
                v = (e.get('variants') or {}).get('oblique/32')
                if not v or e['id'] in seen or e.get('category') not in CATS:
                    continue
                seen.add(e['id'])
                path = os.path.join(root, v['files']['all'])
                if not os.path.isfile(path):
                    missing.append(e['id'])
                    continue
                found.append(Src(e['id'], CATS[e['category']], e, path))
    order = list(CATS.values())
    found.sort(key=lambda x: (x.kind == 'missile', order.index(x.cat), x.eid))
    return found, missing


def quant(f):
    """RGBA -> alpha 0 / GLOW / 255 (LO, HI), the colour kept, fully clear pixels zeroed"""
    import numpy as np
    out = f.copy()
    a = f[..., 3].astype(np.int32)
    out[..., 3] = np.where(a >= int(round(HI * 255)), 255, np.where(a >= int(round(LO * 255)), GLOW, 0)).astype(np.uint8)
    out[out[..., 3] == 0] = 0
    return out


def fix(f):
    """-> (frame, lone pixels removed)"""
    import anim_fixes as AF
    q = quant(f)
    iso = AF.isolated_px(q)
    n = int(iso.sum())
    if n:
        q[iso] = 0
    return q, n


def load(src):
    """-> (rows {row: [frames]}, anchor px, ms, loop, directional, edge run of the pack frames, lone pixels removed)"""
    import numpy as np
    from PIL import Image
    e = src.meta
    v = e['variants']['oblique/32']
    img = np.asarray(Image.open(src.path).convert('RGBA'))
    fw, fh, nrow = v['frame_w'], v['frame_h'], v['rows']
    assert img.shape[0] == fh * nrow and img.shape[1] % fw == 0, (src.eid, img.shape)
    rows, edge, lone = {}, 0, 0
    for r in range(nrow):
        rows[r] = []
        for i in range(img.shape[1] // fw):
            g, n = fix(img[r * fh:(r + 1) * fh, i * fw:(i + 1) * fw])
            rows[r].append(g)
            edge = max(edge, edge_run(g))
            lone += n
    ax, ay = v['anchor_tile']
    directional = bool(e.get('directions')) and nrow == 8
    return rows, (ax * 32, ay * 32), int(round(1000 / e['fps'])), bool(e.get('loop')), directional, edge, lone


# ----------------------------------------------------------------------------------------------------- cutting
def edge_run(f):
    """the longest run of art on the four borders of a frame"""
    import numpy as np
    a = f[..., 3] > 0
    best = 0
    for line in (a[0, :], a[-1, :], a[:, 0], a[:, -1]):
        if not line.any():
            continue
        d = np.diff(np.concatenate([[0], line.astype(np.int8), [0]]))
        best = max(best, int((np.nonzero(d == -1)[0] - np.nonzero(d == 1)[0]).max()))
    return best


def step(a, b):
    import numpy as np
    u = (a[..., 3] > 0) | (b[..., 3] > 0)
    if not u.any():
        return 0.0
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2) > 12
    return float((d & u).sum() / u.sum())


def loop_ratio(frames):
    steps = [step(frames[i - 1], frames[i]) for i in range(1, len(frames))]
    m = sum(steps) / len(steps) if steps else 0
    return step(frames[-1], frames[0]) / max(1e-6, m)


def close_loop(n, ratio_of):
    """the longest k (from n down to half) with ratio_of(k) <= LOOP_RATIO, or None"""
    for k in range(n, max(4, (n + 1) // 2) - 1, -1):
        if ratio_of(k) <= LOOP_RATIO:
            return k
    return None


def cut(frames, ms, loop):
    """-> (frames, durations ms, why-out or ''): the frame rules of the docstring"""
    import numpy as np
    fr = [f for f in frames if f[..., 3].any()]
    if not fr:
        return [], [], 'no_art'
    keep, durs = [fr[0]], [ms]
    for f in fr[1:]:
        if np.array_equal(f, keep[-1]):
            durs[-1] += ms
        else:
            keep.append(f)
            durs.append(ms)
    if loop and len(keep) >= 4 and loop_ratio(keep) > LOOP_RATIO:
        best = close_loop(len(keep), lambda k: loop_ratio(keep[:k]))
        if best is None:
            return [], [], 'loop_jump'
        keep, durs = keep[:best], durs[:best]
    if len(keep) > MAX_PHASES:
        return [], [], 'too_long'
    return keep, durs, ''


def tile_sized(meta):
    """a seamless floor, a wall block or a one-tile frame: art that meets the tile's edge by design, never `clipped`"""
    v = meta['variants']['oblique/32']
    return meta.get('tiling') in ('seamless', 'block') or (v['frame_w'], v['frame_h']) == (32, 32)


def quality(frames, edge):
    """the art rules on the cut frames: '' or the reason it is out (edge -1: tile-sized art, no edge rule)"""
    import clean_pack_dither as cpd
    px = [int((f[..., 3] > 0).sum()) for f in frames]
    if max(px) < MIN_PX:
        return 'no_art'
    if edge >= EDGE_RUN:
        return 'clipped'
    if sum(int(cpd.mesh_mask(f).sum()) for f in frames) >= MESH_PX:
        return 'mesh'
    return ''


def centroid(frames, anchor, point):
    """art centre relative to the target tile middle, px (the frames placed by anchor -> point)"""
    import numpy as np
    sx = sy = tot = 0.0
    for f in frames:
        ys, xs = np.nonzero(f[..., 3])
        sx += float((xs + 0.5).sum())
        sy += float((ys + 0.5).sum())
        tot += len(xs)
    return sx / tot - anchor[0] + point[0] - 16, sy / tot - anchor[1] + point[1] - 16


def border_runs(a):
    """the longest art run (alpha > 0) on the left, top, right and bottom border of one frame"""
    import numpy as np
    out = []
    for line in (a[:, 0], a[0, :], a[:, -1], a[-1, :]):
        d = np.diff(np.concatenate([[0], (line > 0).astype(np.int8), [0]]))
        out.append(int((np.nonzero(d == -1)[0] - np.nonzero(d == 1)[0]).max()) if line.any() else 0)
    return out


def canvas(frames, anchor, point, name, max_tiles, grow_ok=True):
    """-> (placed frames, w, h, right, bottom) or None when bigger than max_tiles. The canvas follows the art; a side where
    the art runs EDGE_RUN px or more along the border gets one more tile (O733 rule `clipped`)"""
    import gen_pack27_fx as G
    left, top, right, bottom = G.bbox_tiles(frames, anchor, point)
    for _ in range(3):
        w, h = left + 1 + right, top + 1 + bottom
        if w > max_tiles or h > max_tiles:
            return None
        placed = [G.place(f, anchor, point, left, top, w, h, name) for f in frames]
        runs = [max(r) for r in zip(*[border_runs(c[..., 3]) for c in placed])]
        grow = [r >= EDGE_RUN and grow_ok for r in runs]
        if not any(grow):
            return placed, w, h, right, bottom
        left, top, right, bottom = left + grow[0], top + grow[1], right + grow[2], bottom + grow[3]
    return None


def convert_effect(src, base):
    """-> ([(row, strip)], '') of one pack effect (8 for a heading set), or ([], reason)"""
    import numpy as np
    rows, anchor, ms, loop, directional, edge, lone = load(src)
    base['cut'] = 'lone %d' % lone
    flat = tile_sized(src.meta)
    if flat:
        edge = -1
    heads = [(d, rows[DIRS8.index(d)]) for d in OUR_DIRS] if directional else [('', rows[0])]
    out = []
    for hd, fr in heads:
        frames, durs, why = cut(fr, ms, loop)
        why = why or quality(frames, edge)
        if why:
            return [], why
        mx = my = 0
        if not directional:
            cx, cy = centroid(frames, anchor, FEET_NONE)
            if math.hypot(cx, cy) > CENTRE_PX:
                mx, my = -int(round(cx)), -int(round(cy))
        pt = (FEET_NONE[0] + mx, FEET_NONE[1] + my)
        peak = max(int((f[..., 3] > 0).sum()) for f in frames)
        ending = not loop and (frames[-1][..., 3] > 0).sum() > END_SHARE * peak
        name = PREFIX + src.eid + ('_' + hd if hd else '')
        got = canvas(frames, anchor, pt, name, MAX_TILES, grow_ok=not flat)
        if got is None:
            return [], 'too_big'
        placed, w, h, dx, dy = got
        if ending:
            placed.append(np.zeros_like(placed[0]))
            durs = durs + [ms]
        strip = np.concatenate(placed, axis=1)
        el = name_element(src.eid)
        hue = colour(frames)
        r = dict(base, kind='effect', name=name, dir=hd, loop=int(loop), frames=len(fr), w=w, h=h, phases=len(durs), ms=ms,
                 durs=';'.join(str(x) for x in durs) if any(x != ms for x in durs) else '', dx=dx, dy=dy, mx=mx, my=my,
                 element=el, hue='%d:%.2f:%d' % hue, tag=tag_of(el, hue))
        out.append((r, strip))
    return out, ''


def convert_missile(src, base):
    """-> ([(row, strip)], '') of one projectile: the 3 x 3 direction patterns, or ([], reason)"""
    import numpy as np
    import gen_pack27_fx as G
    rows, anchor, ms, loop, directional, edge, lone = load(src)
    base['cut'] = 'lone %d' % lone
    if not directional:
        return [], 'no_headings'
    pats = {pat: rows[DIRS8.index(d)] for pat, d in G.MISSILE_DIR.items()}
    n = min(len(v) for v in pats.values())
    live_i = [i for i in range(n) if any(rows[r][i][..., 3].any() for r in range(8))]
    if not live_i:
        return [], 'no_art'
    keep, durs = [live_i[0]], [ms]              # frame indices; a frame merged only when all headings repeat it
    for i in live_i[1:]:
        if all(np.array_equal(rows[r][i], rows[r][keep[-1]]) for r in range(8)):
            durs[-1] += ms
        else:
            keep.append(i)
            durs.append(ms)
    east = [rows[DIRS8.index('e')][i] for i in keep]
    if len(keep) >= 4 and loop_ratio(east) > LOOP_RATIO:
        best = close_loop(len(keep), lambda k: loop_ratio(east[:k]))
        if best is None:
            return [], 'loop_jump'
        keep, durs = keep[:best], durs[:best]
    if len(keep) > MAX_PHASES:
        return [], 'too_long'
    allf = [rows[r][i] for r in range(8) for i in keep]
    why = quality(allf, edge)
    if why:
        return [], why
    if any(not any(rows[DIRS8.index(d)][i][..., 3].any() for i in keep) for d in DIRS8):
        return [], 'no_art'
    pt = G.MISSILE_CENTRE
    centre = (anchor[0] + 16, anchor[1] + 16)
    name = PREFIX + src.eid
    order = [(pat, rows[DIRS8.index(d)][i]) for pat, d in G.MISSILE_DIR.items() for i in keep]
    got = canvas([f for _, f in order], centre, pt, name, MAX_MISSILE_TILES)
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
    el = name_element(src.eid)
    hue = colour(allf)
    r = dict(base, kind='missile', name=name, dir='', loop=1, frames=n, w=w, h=h, phases=k, ms=ms,
             durs=';'.join(str(x) for x in durs) if any(x != ms for x in durs) else '', dx=dx, dy=dy, mx=0, my=0,
             element=el, hue='%d:%.2f:%d' % hue, tag=tag_of(el, hue))
    return [(r, strip)], ''


def convert(src):
    base = dict(kind='out', id='', name=PREFIX + src.eid, cat=src.cat, eid=src.eid, dir='', src=sha12(src.path),
                loop=int(bool(src.meta.get('loop'))), frames=int(src.meta.get('frames') or 0), w='', h='', phases='',
                ms=int(round(1000 / src.meta['fps'])), durs='', dx='', dy='', mx='', my='', element=name_element(src.eid),
                hue='', tag='', cut='', why='')
    got, why = (convert_missile if src.kind == 'missile' else convert_effect)(src, base)
    if why:
        return [], dict(base, why=why)
    return got, None


STRIPS = None


def work(src):
    """one pack effect -> ([rows with the strip digest], out row or None); the strips go to STRIPS as PNG"""
    from PIL import Image
    import numpy as np
    got, out = convert(src)
    rows = []
    for r, s in got:
        r['sum'] = digest(s)
        if STRIPS:
            Image.fromarray(np.ascontiguousarray(s)).save(os.path.join(STRIPS, r['name'] + '.png'), optimize=False)
        rows.append(r)
    return rows, out


def set_strips(path):
    global STRIPS
    STRIPS = path


# ----------------------------------------------------------------------------------------------------- table
def digest(strip):
    import numpy as np
    return hashlib.sha256(np.ascontiguousarray(strip).tobytes() + repr(strip.shape).encode()).hexdigest()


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
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n')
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


def table_errors(rows, outs=()):
    """rules of the table that hold without art"""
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
        if not r['name'].startswith(PREFIX + r['eid']) or r['cat'] not in CATS.values():
            errs.append('%s: name, effect id or category' % r['name'])
        if len(r['src']) != 12 or any(c not in '0123456789abcdef' for c in r['src']):
            errs.append('%s: src is not 12 hex' % r['name'])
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
        durs = durations(r)
        if not (1 <= ph <= MAX_PHASES + 1 and len(durs) == ph and all(d % ms == 0 for d in durs)):
            errs.append('%s: phases or durations' % r['name'])
        if r['tag'] not in ('any', r['element']) or (r['element'] and r['element'] not in WORD_EL.values()):
            errs.append('%s: tag' % r['name'])
        if r['dir']:
            if (int(r['mx']), int(r['my'])) != (0, 0):
                errs.append('%s: a heading is never moved' % r['name'])
            sets.setdefault(r['name'][:-len(r['dir']) - 1], []).append(r['dir'])
        elif math.hypot(int(r['mx']), int(r['my'])) and math.hypot(int(r['mx']), int(r['my'])) < CENTRE_PX - 2:
            errs.append('%s: moved although it stood within %d px' % (r['name'], CENTRE_PX))
    for base, ds in sets.items():
        if ds != OUR_DIRS:
            errs.append('%s: the headings are not %s in order' % (base, ' '.join(OUR_DIRS)))
    return errs


def dat_md5(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def pair_ok(dat_path, dat):
    return dat_md5(dat_path) == IN_MD5 and len(dat.effects) == NEED_EFFECTS and len(dat.missiles) == NEED_MISSILES


def import_spec(path, strips, rows, pads=()):
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua', 'blank'])
        for p in pads:
            w.writerow(['', 'missile', 'sc3_pad_%d' % p, os.path.join(strips, 'pad.png'), 1, 1, 1, 100, 0, 0, 'blank', 'soft',
                        '', '', '1'])
        for r in rows:
            w.writerow(['', r['kind'], r['name'], os.path.join(strips, r['name'] + '.png'), r['w'], r['h'], r['phases'],
                        r['ms'], r['dx'], r['dy'], r['cat'], 'soft', ';'.join(str(d) for d in durations(r)), '', ''])


CHUNK = 600                                 # things per import_fx_art.py run (it holds every frame of a run in memory)


def build(dat, spr, out, srcs, write, jobs):
    import shutil
    from multiprocessing import Pool
    import numpy as np
    from PIL import Image
    from datspr import Dat
    d = Dat(dat)
    if not pair_ok(dat, d):
        sys.exit('refused: the input pair is not pair 105 (dat md5 %s, %d effects, %d missiles; this step needs md5 %s with '
                 '%d effects and %d missiles)' % (dat_md5(dat), len(d.effects), len(d.missiles), IN_MD5, NEED_EFFECTS,
                                                  NEED_MISSILES))
    del d
    out = os.path.abspath(out)
    strips = os.path.join(out, 'strips')
    os.makedirs(strips, exist_ok=True)
    found, missing = discover(srcs)
    if not found:
        sys.exit('no metadata of the set under %s' % ', '.join(srcs))
    with Pool(max(1, jobs), initializer=set_strips, initargs=(strips,)) as p:
        res = p.map(work, found, chunksize=2)
    rows, outs = [], []
    for got, o in res:
        rows += got
        if o:
            outs.append(o)
    ne, nm = assign_ids(rows)
    str_rows = [{k: str(v) for k, v in r.items()} for r in rows]
    errs = table_errors(str_rows, [{k: str(v) for k, v in o.items()} for o in outs])
    if errs:
        sys.exit('\n'.join(errs[:40]))
    print('pack effects %d (missing sheets %d), effects %d (%d..%d), missiles %d (%d..%d), out %d' % (
        len(found), len(missing), ne, FIRST, FIRST + ne - 1, nm, FIRST_MISSILE, FIRST_MISSILE + nm - 1, len(outs)))
    why = {}
    for o in outs:
        why.setdefault(o['why'], []).append(o['eid'])
    for k, v in sorted(why.items()):
        print('  out %-10s %4d  %s' % (k, len(v), ' '.join(v[:8])))
    texts = {SPEC: spec_text([{k: r[k] for k in FIELDS} for r in rows], [{k: o[k] for k in FIELDS} for o in outs]),
             SUMS: sums_text(rows)}
    if write:
        for p_, t in texts.items():
            open(p_, 'w', newline='').write(t)
            print('wrote', os.path.relpath(p_, ROOT))
    else:
        bad = [p_ for p_, t in texts.items() if not os.path.exists(p_) or open(p_, newline='').read() != t]
        if bad:
            sys.exit('the sheets do not give the committed %s (run with --write after a wanted change)' % ', '.join(
                os.path.relpath(p_, ROOT) for p_ in bad))
    Image.fromarray(np.zeros((96, 96, 4), np.uint8)).save(os.path.join(strips, 'pad.png'))
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    parts = [eff[k:k + CHUNK] for k in range(0, len(eff), CHUNK)] + [mis]
    cur_dat, cur_spr, prev = dat, spr, None
    first_e = FIRST
    for k, part in enumerate(parts):
        spec = os.path.join(strips, 'import_%03d.csv' % k)
        is_mis = part is mis
        import_spec(spec, strips, part, PAD_MISSILES if is_mis else ())
        last = k == len(parts) - 1
        step_out = out if last else os.path.join(out, 'part_%03d' % k)
        cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', cur_dat, '--ours-spr', cur_spr,
               '--out-dir', step_out, '--spec', spec, '--keep-donor-names']
        if is_mis:
            cmd += ['--expect-first-missile', str(NEED_MISSILES + 1), '--wide-missiles']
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
    L = ['-- GENERATED by client/tools/sprites/gen_spellcraft3_fx.py from art_import/spellcraft3_fx.csv (O896). Do not edit by hand.',
         '-- Spell effects and projectiles of a purchased 32 px spell effect set (docs/CREDITS.md), drawn by client pair %d:' % PAIR,
         '-- %d effects at the ids %d..%d and %d missiles at %d..%d (254 and 255 stay blank).' % (
             ne, FIRST, FIRST + ne - 1, nm, FIRST_MISSILE, FIRST_MISSILE + nm - 1),
         '-- A directional burst or melee hit has 8 entries, <name>_n .. <name>_nw (the heading from the caster).',
         '-- dx, dy: the send offset (the bottom-right tile of the art is the target tile + dx, dy); ms: the whole play (an',
         '-- effect) or one loop (a missile); el: the element tag; fb: the one-byte missile a client without 16-bit missiles',
         '-- sees instead (also in data/lib/chaos_wide_missiles.lua). Sent only through data/lib/chaos_spellcraft3_fx.lua,',
         '-- which sends nothing while config.lua chaosClientPair is below %d.' % PAIR,
         'ChaosSpellcraft3FxIds = {',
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


WIDE_BEGIN = '\t-- BEGIN gen_spellcraft3_fx.py (O896): the projectiles of pair 106, one-byte fallback by element'
WIDE_END = '\t-- END gen_spellcraft3_fx.py'


def replace_fallback_block(text, begin, end, block):
    """C.FALLBACK of chaos_wide_missiles.lua with the rows of one tool between its markers: the block in place when its
    markers are there, else at the end of the table; the rows of other tools are kept (O1002: two tools write here)"""
    pat = re.compile(r'C\.FALLBACK = \{(?:\}|\n(?:.*\n)*?\})\n')
    m = pat.search(text)
    assert m, 'chaos_wide_missiles.lua: no C.FALLBACK table'
    body = m.group(0)[len('C.FALLBACK = {'):-2].split('\n')
    body = [l for l in body if l]
    if begin in body:
        i = body.index(begin)
        j = body.index(end, i)
        body = body[:i] + [begin] + block + [end] + body[j + 1:]
    else:
        body = body + [begin] + block + [end]
    new = 'C.FALLBACK = {\n' + '\n'.join(body) + '\n}\n'
    return text[:m.start()] + new + text[m.end():]


def wide_text(rows):
    """chaos_wide_missiles.lua with the fallback rows of this step's missiles between its markers in C.FALLBACK"""
    text = open(WIDE, encoding='utf-8', newline='').read()
    block = ['\t[%s] = %d,' % (r['id'], fallback(r)) for r in rows if r['kind'] == 'missile']
    return replace_fallback_block(text, WIDE_BEGIN, WIDE_END, block)


def ids(check, rows=None):
    rows = read_spec() if rows is None else rows
    want = {LUA: lua_text(rows), TAGS: tags_text(rows), CATALOG: catalog_text(rows), HD_MAP: hd_text(rows),
            WIDE: wide_text(rows)}
    if check:
        bad = 0
        for p, text in want.items():
            have = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else None
            print(os.path.relpath(p, ROOT) + (': up to date' if have == text else ': OUT OF DATE (run gen_spellcraft3_fx.py ids)'))
            bad += have != text
        return 1 if bad else 0
    for p, text in want.items():
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
        print('wrote', os.path.relpath(p, ROOT))
    return 0


# the set's title and its author, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ['pixel' + ' spellcraft', 'pixel' + '_spellcraft', 'vol' + '. 3', 'vol' + '_3']
PACK_RE = re.compile(r'\b' + 'w' + r'st(_|\b)')           # the author's prefix as tools/ci/check_names.py finds it


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS) or bool(PACK_RE.search(t))


def check():
    rows = read_spec() if os.path.exists(SPEC) else []
    outs = read_outs() if os.path.exists(SPEC) else []
    errs = table_errors(rows, outs)
    ne = sum(1 for r in rows if r['kind'] == 'effect')
    nm = len(rows) - ne
    if not rows or read_total() != [ne, nm]:
        errs.append('spellcraft3_fx.csv: no rows, or the total rows do not record the %d effects and %d missiles' % (ne, nm))
    if len({r['eid'] for r in rows}) + len(outs) != 500:
        errs.append('spellcraft3_fx.csv: every one of the 500 pack effects is an effect, a missile or an out row')
    sums = [l.split('  ', 1)[1].strip() for l in open(SUMS) if l.strip()] if os.path.exists(SUMS) else []
    if sums != [r['name'] for r in rows]:
        errs.append('spellcraft3_fx.sums does not list the table names in order')
    for p in (SPEC, SUMS, LUA, CATALOG, os.path.abspath(__file__)):         # no pack name outside docs/CREDITS.md
        text = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
        if names_pack(text):
            errs.append('%s names the pack' % os.path.relpath(p, ROOT))
        if '.png' in text.lower() and p != os.path.abspath(__file__):
            errs.append('%s names a picture file' % os.path.relpath(p, ROOT))
    for e in errs[:40]:
        print(e)
    bad = ids(True) if rows else 1
    print('spellcraft3 fx: %d effects %d..%d, %d missiles %d..%d, %d out, %s' % (
        ne, FIRST, FIRST + ne - 1, nm, FIRST_MISSILE, FIRST_MISSILE + nm - 1, len(outs),
        'OK' if not errs and not bad else 'PROBLEMS'))
    return 1 if errs or bad else 0


def live(dat_path, spr_path, pending_ok=None):
    """the pair holds each effect and missile at its id: size, phases, durations and the pixels of the sums; 254 and 255
    blank. A pair that ends at effect 8457 is pending while client_pair.PAIR_ASSETS < PAIR"""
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
        print('spellcraft3 fx live: pending (pair %d, windows-assets is older): the pair ends at effect %d' % (PAIR, NEED_EFFECTS))
        return 0
    spr = Spr(spr_path)
    sums = read_sums()
    errs = []
    if len(dat.effects) < FIRST + ne - 1 or len(dat.missiles) < FIRST_MISSILE + nm - 1:
        errs.append('the pair has %d effects and %d missiles' % (len(dat.effects), len(dat.missiles)))
    else:
        for p in PAD_MISSILES:
            if any(dat.missiles[p - 1].sprites):
                errs.append('missile %d is not blank' % p)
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
        if digest(strip) != sums.get(r['name']):
            errs.append('%s: pixels differ from the sum' % r['name'])
    for e in errs[:40]:
        print(e)
    print('spellcraft3 fx live: %d effects at %d..%d, %d missiles at %d..%d, %s' % (
        ne, FIRST, FIRST + ne - 1, nm, FIRST_MISSILE, FIRST_MISSILE + nm - 1,
        'OK' if not errs else '%d problem(s)' % len(errs)))
    return 1 if errs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['build', 'check', 'ids', 'live'])
    ap.add_argument('rest', nargs='*')
    ap.add_argument('--src', action='append', default=[])
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--jobs', type=int, default=max(1, min(4, os.cpu_count() or 1)))
    a = ap.parse_args()
    if a.cmd == 'build':
        if not a.src or len(a.rest) != 3:
            sys.exit('build DAT SPR OUT_DIR --src DIR [--src DIR ...]')
        return build(a.rest[0], a.rest[1], a.rest[2], a.src, a.write, a.jobs)
    if a.cmd == 'ids':
        return ids(a.check)
    if a.cmd == 'live':
        if len(a.rest) != 2:
            sys.exit('live DAT SPR')
        return live(*a.rest)
    return check()


if __name__ == '__main__':
    sys.exit(main())
