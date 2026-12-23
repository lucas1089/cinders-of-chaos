#!/usr/bin/env python3
"""HD effects (O801): every magic effect and missile of the pair drawn from a smooth HD animation sheet when the player
turns the option on (Options > Graphics > Effects, "HD effects", default off; client base patch 0220, overlay module
game_hdfx). With the option off nothing changes.

Owner (2026-11-30): "Pode colocar uma opção para os players usarem os efeitos originais ou os em HD. Pode reescrever todos
os nossos efeitos em HD, depois a gente corrige os que estiverem pior." So the match is a plain committed table the owner
fixes by hand: art_import/hd_fx_map.csv.

    python3 -I gen_hd_fx.py fetch OUT_DIR [--write-sums]   # the sheets and json of every key in use, held to the sums
    python3 -I gen_hd_fx.py classify DAT SPR               # measures the pair, rewrites the auto rows of hd_fx_map.csv
    python3 -I gen_hd_fx.py build SRC_DIR [OUT_DIR]        # atlases, index.txt and map.txt in client/overlay/data/hdfx
    python3 -I gen_hd_fx.py map                            # after a hand row: map.txt and its sum only, no sheet needed
    python3 -I gen_hd_fx.py --check                        # CI, offline: table, index, sums, budget, map file current
    python3 -I gen_hd_fx.py live DAT SPR                   # every non-blank effect and missile of the pair has a row
    python3 -I gen_hd_fx.py preview DAT SPR SRC_DIR OUT.mp4  # pixel left, HD right, a sample (never committed)

Source "hdfx": procedural VFX sheets under CC BY 4.0, named in docs/CREDITS.md (modified: frames cut to 32 of 64, cells
resized to 64 or 128 px, re-timed). Every sheet: 8 x 8 cells of 128 px (the 1024 sheet), 64 frames row-major, 30 fps,
straight alpha with the colour bled under clear pixels. art_import/hd_fx_sources.csv lists the keys the tool may use and
their category; hd_fx_sources.sums holds the sha256 of each downloaded file. A downloaded file is data only: it is read as
JSON or as a picture, never run.

The table art_import/hd_fx_map.csv, one row per non-blank effect and missile of the pair:
    kind        effect or missile
    id          the dat id
    key         an hdfx key of hd_fx_sources.csv, or `keep` (the pixel sprite is drawn even with the option on)
    scale       the HD square in tiles (the side of the frame on the screen)
    duration_ms the effect's own time (from the dat), the one-shot sheet is stretched over it; 0 for a missile (its flight)
    offset_x/y  where the art's centre lies from the centre of the effect's tile, in pixels of a 32 px tile
    blend       add (additive, light) or normal
    reason      auto (written by classify) or a hand note: a row whose reason is not `auto` is never rewritten
    measured    what classify saw (element/shape, size, frames); for the reader only

Classify, per thing (pattern 0, or the centre pattern of a 3 x 3 directional effect; a missile its east pattern):
    element  server/data/spells/spell_fx_elements.csv for an effect, else ("any", or a missile) by the alpha weighted
             mean colour: grey -> neutral, brown (orange but dark) -> physical, then by hue
    shape    column (alpha box 1.6 x taller than wide), ring (the middle of the brightest frame emptier than its rim),
             big (2.5 tiles or more), loop (the last frame looks like the first and is not faded), scatter (alpha covers
             under a fifth of its box), else burst; a missile is shape `missile`
    key      LIBRARY[element, shape]; a physical or neutral missile (arrows, bolts, stones) keeps its sprite, and so do
             the footprints (KEEP_RANGES)
    scale    the alpha box in tiles over 0.7 (the HD art fills about 70% of its cell), at least 1, at most 6, halves
Build, per key the table uses: 32 of the 64 frames evenly (the fps halved, the time kept), cells of 64 px when no row
scales the key above 2 tiles, else 128 px; 8 columns. Straight alpha (the engine's normal blend is SRC_ALPHA,
ONE_MINUS_SRC_ALPHA and its additive one SRC_ALPHA, ONE). Missiles fly right in the sheet; the engine turns them to the
flight direction (Painter rotate), so no heading strips. Budget: client/overlay/data/hdfx at most 25 MB.

Needs numpy and Pillow (the fx venv of CI); `preview` needs ffmpeg.
"""
import argparse
import colorsys
import csv
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'hd_fx_map.csv')
SOURCES = os.path.join(ART, 'hd_fx_sources.csv')
SUMS = os.path.join(ART, 'hd_fx_sources.sums')
OUT = os.path.join(ROOT, 'client', 'overlay', 'data', 'hdfx')
ATLAS_SUMS = os.path.join(ART, 'hd_fx_atlases.sums')
ELEMENTS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')

CREDITS = os.path.join(ROOT, 'docs', 'CREDITS.md')   # names the hdfx source and the host of its sheets
SHEET = 1024                                # the sheet size fetched: 8 x 8 cells of 128 px
SRC_CELL = 128
FRAMES_OUT = 32
COLS_OUT = 8
BUDGET = 25 * 1024 * 1024
COLUMNS = ['kind', 'id', 'key', 'scale', 'duration_ms', 'offset_x', 'offset_y', 'blend', 'reason', 'measured']
KINDS = ('effect', 'missile')
EFFECT_TICKS = 75                           # the engine's frame time of an effect without an animator

ELEMENT_NAMES = ('fire', 'ice', 'energy', 'earth', 'death', 'holy', 'arcane', 'physical', 'neutral')
SHAPES = ('burst', 'ring', 'column', 'scatter', 'loop', 'big', 'missile')

# (element, shape) -> key; `keep` draws the pixel sprite. Spell looks only: no sci-fi, vehicle or cartoon sheets.
LIBRARY = {
    ('fire', 'burst'): 'fire_burst', ('fire', 'ring'): 'fire_splash', ('fire', 'column'): 'lava_eruption',
    ('fire', 'scatter'): 'spark_burst', ('fire', 'loop'): 'burning_status_loop', ('fire', 'big'): 'explosion',
    ('fire', 'missile'): 'fireball_projectile_loop',
    ('ice', 'burst'): 'snowflake_burst', ('ice', 'ring'): 'freeze_nova', ('ice', 'column'): 'ice_spikes_eruption',
    ('ice', 'scatter'): 'ice_shatter', ('ice', 'loop'): 'frost_aura_loop', ('ice', 'big'): 'frost_spread',
    ('ice', 'missile'): 'ice_shard_projectile_loop',
    ('energy', 'burst'): 'energy_hit', ('energy', 'ring'): 'electric_ground_ring_loop', ('energy', 'column'): 'sky_strike_impact',
    ('energy', 'scatter'): 'shock_zap_hit', ('energy', 'loop'): 'overload_aura_loop', ('energy', 'big'): 'chain_lightning',
    ('energy', 'missile'): 'energy_orb_loop',
    ('earth', 'burst'): 'acid_splash', ('earth', 'ring'): 'spore_burst', ('earth', 'column'): 'nature_leaves_swirl_loop',
    ('earth', 'scatter'): 'infected_spores_loop', ('earth', 'loop'): 'poison_status_loop', ('earth', 'big'): 'poison_cloud_loop',
    ('earth', 'missile'): 'acid_glob_loop',
    ('death', 'burst'): 'void_crack_burst', ('death', 'ring'): 'dark_nova', ('death', 'column'): 'shadow_tendrils_loop',
    ('death', 'scatter'): 'wraith_smoke_loop', ('death', 'loop'): 'curse_aura_loop', ('death', 'big'): 'explosion_dark_smoke',
    ('death', 'missile'): 'dark_orb_loop',
    ('holy', 'burst'): 'holy_light_burst', ('holy', 'ring'): 'halo_pulse_loop', ('holy', 'column'): 'level_up_pillar',
    ('holy', 'scatter'): 'star_glint', ('holy', 'loop'): 'heal_aura_loop', ('holy', 'big'): 'god_rays_loop',
    ('holy', 'missile'): 'light_arrow_loop',
    ('arcane', 'burst'): 'arcane_blast', ('arcane', 'ring'): 'rune_glyph_burst', ('arcane', 'column'): 'magic_swirl',
    ('arcane', 'scatter'): 'magic_sparkle_burst', ('arcane', 'loop'): 'spell_circle_loop', ('arcane', 'big'): 'portal_open',
    ('arcane', 'missile'): 'magic_missile_loop',
    ('physical', 'burst'): 'hit_star_flash', ('physical', 'ring'): 'impact_ring', ('physical', 'column'): 'ground_slam',
    ('physical', 'scatter'): 'rock_debris_burst', ('physical', 'loop'): 'stun_stars_loop', ('physical', 'big'): 'dust_cloud',
    ('physical', 'missile'): 'keep',
    ('neutral', 'burst'): 'smoke_puff', ('neutral', 'ring'): 'smoke_ring', ('neutral', 'column'): 'smoke_column_loop',
    ('neutral', 'scatter'): 'dark_smoke_puff', ('neutral', 'loop'): 'ground_fog_loop', ('neutral', 'big'): 'dust_cloud',
    ('neutral', 'missile'): 'keep',
}
# dark looks vanish when added onto a dark floor: they blend normally
NORMAL_BLEND = ('death', 'neutral', 'physical')
# effect ids that keep their sprite: the footprints of the cosmetics (O649), a print under the feet is no spell
KEEP_RANGES = ((5334, 5353),)


# ----------------------------------------------------------------------------------------------- tables

def read_sources(path=SOURCES):
    """key -> category of every key the tool may use"""
    out = {}
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            key = row['key'].strip()
            if not key or key in out:
                raise ValueError(f'{path}: empty or repeated key {key!r}')
            if not all(c.isalnum() or c == '_' for c in key) or not key.islower() and not key.replace('_', '').isdigit():
                raise ValueError(f'{path}: bad key {key!r}')
            cat = row['category'].strip()
            if not cat or not all(c.isalnum() or c == '-' for c in cat):
                raise ValueError(f'{path}: bad category for {key}')
            out[key] = cat
    return out


def read_sums(path=SUMS):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            digest, name = line.split(None, 1)
            out[name.strip()] = digest
    return out


def write_sums(sums, path):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        for name in sorted(sums):
            f.write(f'{sums[name]}  {name}\n')


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_table(path=TABLE):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f'{path}: columns must be {",".join(COLUMNS)}')
        for row in reader:
            rows.append(parse_row(row, path))
    return rows


def parse_row(row, where='table'):
    kind = row['kind']
    if kind not in KINDS:
        raise ValueError(f'{where}: bad kind {kind!r}')
    out = {'kind': kind, 'id': int(row['id']), 'key': row['key'].strip(), 'scale': float(row['scale']),
           'duration_ms': int(row['duration_ms']), 'offset_x': int(row['offset_x']), 'offset_y': int(row['offset_y']),
           'blend': row['blend'], 'reason': row['reason'].strip(), 'measured': row.get('measured', '') or ''}
    if out['id'] <= 0 or out['id'] > 65535:
        raise ValueError(f'{where}: bad id {out["id"]}')
    if not out['key']:
        raise ValueError(f'{where}: {kind} {out["id"]} has no key')
    if not (0.5 <= out['scale'] <= 8):
        raise ValueError(f'{where}: {kind} {out["id"]} scale {out["scale"]} outside 0.5..8')
    if not (0 <= out['duration_ms'] <= 60000):
        raise ValueError(f'{where}: {kind} {out["id"]} duration {out["duration_ms"]} outside 0..60000')
    if abs(out['offset_x']) > 256 or abs(out['offset_y']) > 256:
        raise ValueError(f'{where}: {kind} {out["id"]} offset beyond 256 px')
    if out['blend'] not in ('add', 'normal'):
        raise ValueError(f'{where}: {kind} {out["id"]} blend must be add or normal')
    if not out['reason']:
        raise ValueError(f'{where}: {kind} {out["id"]} has no reason (auto or a hand note)')
    return out


def fmt_scale(s):
    return f'{s:g}'


def write_table(rows, path=TABLE):
    rows = sorted(rows, key=lambda r: (KINDS.index(r['kind']), r['id']))
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([r['kind'], r['id'], r['key'], fmt_scale(r['scale']), r['duration_ms'], r['offset_x'],
                        r['offset_y'], r['blend'], r['reason'], r['measured']])


def read_elements(path=ELEMENTS):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            try:
                out[int(row['id'])] = row['element'].strip()
            except (KeyError, ValueError):
                continue
    return out


def check_rows(rows, sources):
    """the table rules: every key known, no repeated id; returns the errors"""
    errs = []
    seen = set()
    for r in rows:
        k = (r['kind'], r['id'])
        if k in seen:
            errs.append(f'{r["kind"]} {r["id"]} has two rows')
        seen.add(k)
        if r['key'] != 'keep' and r['key'] not in sources:
            errs.append(f'{r["kind"]} {r["id"]}: key {r["key"]!r} is not in hd_fx_sources.csv')
    return errs


# ----------------------------------------------------------------------------------------------- classify

def hue_element(rgb_mean, coverage_value=None):
    """an element by the alpha weighted mean colour (r, g, b in 0..255)"""
    r, g, b = (max(0.0, min(255.0, float(c))) / 255.0 for c in rgb_mean)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    deg = h * 360.0
    if v < 0.18:
        return 'death'
    if s < 0.22:
        return 'neutral'
    if 15 <= deg < 50 and v < 0.55:
        return 'physical'
    if deg < 15 or deg >= 345:
        return 'fire' if v >= 0.55 else 'death'
    if deg < 45:
        return 'fire'
    if deg < 70:
        return 'holy'
    if deg < 160:
        return 'earth'
    if deg < 205:
        return 'ice'
    if deg < 250:
        return 'energy'
    if deg < 300:
        return 'arcane'
    return 'death'


def measure_frames(frames):
    """frames: list of HxWx4 uint8 arrays (the canvas of the thing, bottom-right tile = the thing's tile).
    Returns None for a blank thing, else a dict of what classify needs."""
    import numpy as np
    if not frames:
        return None
    st = np.stack([f[..., 3].astype(np.float32) for f in frames])     # F x H x W alpha
    if st.max() <= 0:
        return None
    H, W = st.shape[1:]
    total = st.sum(axis=0)
    ys, xs = np.nonzero(total > 0)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    bw, bh = x1 - x0, y1 - y0
    wsum = float(total.sum())
    cy = float((total.sum(axis=1) * np.arange(H)).sum() / wsum)
    cx = float((total.sum(axis=0) * np.arange(W)).sum() / wsum)
    # colour: alpha weighted mean over every frame
    rgb = np.zeros(3)
    for f in frames:
        a = f[..., 3].astype(np.float64)
        rgb += (f[..., :3].astype(np.float64) * a[..., None]).sum(axis=(0, 1))
    rgb /= wsum
    sums = st.sum(axis=(1, 2))
    peak = int(np.argmax(sums))
    n = len(frames)
    loop = False
    if n >= 3:
        a0, a1 = st[0], st[-1]
        both = float(np.maximum(a0, a1).sum())
        diff = float(np.abs(a0 - a1).sum()) / both if both > 0 else 1.0
        loop = sums[-1] >= 0.5 * sums.max() and sums[0] >= 0.5 * sums.max() and diff < 0.45
    # ring: on the brightest frame, the inner disc against the rim around the centroid of that frame
    pf = st[peak]
    pw = float(pf.sum())
    py_ = float((pf.sum(axis=1) * np.arange(H)).sum() / pw)
    px_ = float((pf.sum(axis=0) * np.arange(W)).sum() / pw)
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.hypot(xx - px_, yy - py_)
    on = pf > 0
    R = float(rr[on].max()) if on.any() else 0.0
    ring = False
    if R >= 6:
        inner = pf[rr < 0.35 * R]
        rim = pf[(rr >= 0.55 * R) & (rr <= R)]
        if inner.size and rim.size:
            ring = float(inner.mean()) < 0.45 * float(rim.mean())
    fill = float((total > 0).sum()) / float(bw * bh)
    # travel: the art moves across the canvas (a comet, a fall, a strike that slides); the centroid of the first lit
    # quarter of the frames against the last lit quarter, in px. A centred HD sheet cannot follow it.
    lit = [k for k in range(n) if sums[k] > 0]
    travel = 0.0
    if len(lit) >= 4:
        q = max(1, len(lit) // 4)

        def cen(ks):
            a = st[ks].sum(axis=0)
            w = float(a.sum())
            return (float((a.sum(axis=0) * np.arange(W)).sum() / w), float((a.sum(axis=1) * np.arange(H)).sum() / w))
        (ax, ay), (bx, by) = cen(lit[:q]), cen(lit[-q:])
        travel = math.hypot(bx - ax, by - ay)
    return {'box': (x0, y0, bw, bh), 'size': (W, H), 'centre': (cx, cy), 'rgb': tuple(rgb), 'frames': n,
            'loop': bool(loop), 'ring': bool(ring), 'fill': fill, 'travel': travel}


def shape_of(m):
    bw, bh = m['box'][2], m['box'][3]
    extent = max(bw, bh) / 32.0
    if bh >= 1.6 * bw and bh >= 40:
        return 'column'
    if m['ring']:
        return 'ring'
    if extent >= 2.5:
        return 'big'
    if m['loop']:
        return 'loop'
    if m['fill'] < 0.2:
        return 'scatter'
    return 'burst'


def scale_of(m):
    extent = max(m['box'][2], m['box'][3]) / 32.0
    s = math.ceil(extent / 0.75 * 2) / 2.0
    return max(1.0, min(6.0, s))


def offset_of(m):
    """the art's centre from the centre of the thing's own tile (the bottom-right one), 32 px units"""
    W, H = m['size']
    cx, cy = m['centre']
    return int(round(cx - (W - 16))), int(round(cy - (H - 16)))


def duration_of(anim, phases):
    if anim and anim[3]:
        durs = anim[3]
        return int(round(sum((durs[i] + durs[i + 1]) / 2.0 for i in range(0, len(durs), 2))))
    return EFFECT_TICKS * max(1, phases)


# an effect whose art moves this far across its canvas keeps its sprite (owner 2026-11-30: a falling comet drawn as a
# centred HD burst was off its line; the cones and waves of eight headings too): at least TRAVEL_KEEP_PX and at least
# TRAVEL_KEEP_SHARE of the longer side of the art, so a burst that only spreads to one side keeps its HD sheet
TRAVEL_KEEP_PX = 48
TRAVEL_KEEP_SHARE = 0.6


def in_keep_ranges(kind, tid):
    return kind == 'effect' and any(a <= tid <= b for a, b in KEEP_RANGES)


def auto_row(kind, tid, m, element, anim=None, phases=1):
    """the classify row of one measured thing"""
    shape = 'missile' if kind == 'missile' else shape_of(m)
    key = LIBRARY[(element, shape)]
    if in_keep_ranges(kind, tid):
        key = 'keep'
    travel = m.get('travel', 0.0)
    if kind == 'effect' and travel >= TRAVEL_KEEP_PX and travel >= TRAVEL_KEEP_SHARE * max(m['box'][2], m['box'][3]):
        key = 'keep'
        shape = 'travel'
    ox, oy = (0, 0) if kind == 'missile' else offset_of(m)
    blend = 'normal' if element in NORMAL_BLEND else 'add'
    dur = 0 if kind == 'missile' else duration_of(anim, phases)
    scale = 1.0 if kind == 'missile' else scale_of(m)
    if kind == 'missile':
        scale = max(1.0, min(2.0, scale_of(m)))
    bw, bh = m['box'][2], m['box'][3]
    measured = f'{element}/{shape} {bw}x{bh}px {m["frames"]}f'
    return {'kind': kind, 'id': tid, 'key': key, 'scale': scale, 'duration_ms': dur, 'offset_x': ox, 'offset_y': oy,
            'blend': blend, 'reason': 'auto', 'measured': measured}


def element_for(kind, tid, m, elements):
    if kind == 'effect':
        e = elements.get(tid, 'any')
        if e in ELEMENT_NAMES:
            return e
    return hue_element(m['rgb'])


def thing_frames(thing, spr, kind):
    """every phase of the pattern classify looks at, as canvases"""
    import numpy as np
    import datspr
    if kind == 'missile':
        x, y = (2, 1) if thing.px >= 3 and thing.py >= 3 else (0, 0)
    else:
        x, y = (1, 1) if thing.px == 3 and thing.py == 3 else (0, 0)
    W, H = thing.w * 32, thing.h * 32
    out = []
    for ph in range(thing.phases):
        canvas = np.zeros((H, W, 4), np.uint8)
        drawn = False
        for hh in range(thing.h):
            for ww in range(thing.w):
                sid = thing.sprites[datspr.sprite_index(thing, x, y, 0, 0, ph, ww, hh)]
                a = spr.sprite(sid)
                if a is None:
                    continue
                ox, oy = (thing.w - 1 - ww) * 32, (thing.h - 1 - hh) * 32
                dst = canvas[oy:oy + 32, ox:ox + 32]
                sa = a[..., 3:4].astype(np.float32) / 255.0
                dst[..., :3] = (a[..., :3] * sa + dst[..., :3] * (1 - sa)).astype(np.uint8)
                dst[..., 3] = np.maximum(dst[..., 3], a[..., 3])
                drawn = True
        out.append(canvas if drawn else canvas)
    return out


def classify_pair(dat, spr, old_rows, elements, progress=None):
    """new table rows: hand rows kept as they are, every other non-blank thing measured again"""
    hand = {(r['kind'], r['id']): r for r in old_rows if r['reason'] != 'auto'}
    rows = []
    for kind, things in (('effect', dat.effects), ('missile', dat.missiles)):
        for i, t in enumerate(things):
            tid = i + 1
            if (kind, tid) in hand:
                rows.append(hand[(kind, tid)])
                continue
            frames = thing_frames(t, spr, kind)
            spr._cache.clear()
            m = measure_frames(frames)
            if m is None:
                continue
            rows.append(auto_row(kind, tid, m, element_for(kind, tid, m, elements), t.anim, t.phases))
            if progress and tid % 500 == 0:
                progress(f'{kind} {tid}/{len(things)}')
    return rows


def nonblank_ids(dat, spr):
    out = set()
    for kind, things in (('effect', dat.effects), ('missile', dat.missiles)):
        for i, t in enumerate(things):
            for sid in t.sprites:
                if sid and spr.sprite(sid) is not None and spr.sprite(sid)[..., 3].any():
                    out.add((kind, i + 1))
                    break
            spr._cache.clear()
    return out


# ----------------------------------------------------------------------------------------------- build

def keys_in_use(rows):
    """key -> the biggest scale a row draws it at"""
    out = {}
    for r in rows:
        if r['key'] == 'keep':
            continue
        out[r['key']] = max(out.get(r['key'], 0), r['scale'])
    return out


def cell_for(max_scale):
    return 64 if max_scale <= 2.0 else 128


def pick_frames(n_src, n_out=FRAMES_OUT):
    n = min(n_out, n_src)
    return [int(i * n_src / n) for i in range(n)]


def load_source(src_dir, key, sums=None):
    """(meta, RGBA picture) of a fetched key; sums (name -> sha256) refuse a changed file"""
    from PIL import Image
    jname, pname = f'{key}.json', f'{key}_sheet_{SHEET}.png'
    jb = open(os.path.join(src_dir, jname), 'rb').read()
    pb = open(os.path.join(src_dir, pname), 'rb').read()
    if sums is not None:
        for name, data in ((jname, jb), (pname, pb)):
            if sums.get(name) != sha256(data):
                raise ValueError(f'{name}: sha256 is not the one in hd_fx_sources.sums')
    meta = json.loads(jb.decode('utf-8'))
    for k in ('columns', 'rows', 'frames', 'fps', 'loop'):
        if k not in meta:
            raise ValueError(f'{jname}: no {k}')
    im = Image.open(io.BytesIO(pb))
    im.load()
    im = im.convert('RGBA')
    cols, rws = int(meta['columns']), int(meta['rows'])
    if im.size[0] % cols or im.size[1] % rws or im.size[0] // cols != im.size[1] // rws:
        raise ValueError(f'{pname}: {im.size} is not {cols} x {rws} square cells')
    if not (1 <= int(meta['frames']) <= cols * rws):
        raise ValueError(f'{jname}: frames outside the grid')
    return meta, im


def build_key(meta, im, cell):
    """one atlas: (PIL picture, index fields)"""
    from PIL import Image
    cols = int(meta['columns'])
    c = im.size[0] // cols
    nsrc = int(meta['frames'])
    picks = pick_frames(nsrc)
    n = len(picks)
    rows = (n + COLS_OUT - 1) // COLS_OUT
    out = Image.new('RGBA', (COLS_OUT * cell, rows * cell), (0, 0, 0, 0))
    for i, f in enumerate(picks):
        x, y = (f % cols) * c, (f // cols) * c
        fr = im.crop((x, y, x + c, y + c))
        if c != cell:
            fr = fr.resize((cell, cell), Image.LANCZOS)
        out.paste(fr, ((i % COLS_OUT) * cell, (i // COLS_OUT) * cell))
    fps = max(1, int(round(float(meta['fps']) * n / nsrc)))
    return out, {'cols': COLS_OUT, 'rows': rows, 'frames': n, 'fps': fps, 'cell': cell, 'loop': bool(meta['loop'])}


def index_text(entries):
    lines = ['chaos-hdfx 1', '# key file cols rows frames fps cell loop (generated by client/tools/sprites/gen_hd_fx.py build)']
    for key in sorted(entries):
        e = entries[key]
        lines.append(f'key {key} {key}.png {e["cols"]} {e["rows"]} {e["frames"]} {e["fps"]} {e["cell"]} {1 if e["loop"] else 0}')
    return '\n'.join(lines) + '\n'


def map_text(rows):
    """the id -> key map the client reads (game_hdfx), generated from hd_fx_map.csv; keep rows are left out"""
    lines = ['chaos-hdfx-map 1', '# kind id key scale duration_ms offset_x offset_y add (generated from art_import/hd_fx_map.csv)']
    for r in sorted(rows, key=lambda r: (KINDS.index(r['kind']), r['id'])):
        if r['key'] == 'keep':
            continue
        k = 'e' if r['kind'] == 'effect' else 'm'
        lines.append(f'{k} {r["id"]} {r["key"]} {fmt_scale(r["scale"])} {r["duration_ms"]} {r["offset_x"]} {r["offset_y"]} '
                     f'{1 if r["blend"] == "add" else 0}')
    return '\n'.join(lines) + '\n'


def parse_index(text):
    lines = [l for l in text.splitlines() if l and not l.startswith('#')]
    if not lines or lines[0] != 'chaos-hdfx 1':
        raise ValueError('index.txt: not a chaos-hdfx 1 file')
    out = {}
    for l in lines[1:]:
        w = l.split()
        if len(w) != 9 or w[0] != 'key':
            raise ValueError(f'index.txt: bad line {l!r}')
        out[w[1]] = {'file': w[2], 'cols': int(w[3]), 'rows': int(w[4]), 'frames': int(w[5]), 'fps': int(w[6]),
                     'cell': int(w[7]), 'loop': w[8] == '1'}
    return out


def build(src_dir, out_dir, rows, sums=None):
    """writes the atlases, index.txt and map.txt; returns {name: sha256} of every file written"""
    os.makedirs(out_dir, exist_ok=True)
    used = keys_in_use(rows)
    entries, written = {}, {}
    for key in sorted(used):
        meta, im = load_source(src_dir, key, sums)
        pic, e = build_key(meta, im, cell_for(used[key]))
        buf = io.BytesIO()
        pic.save(buf, 'PNG', optimize=True)
        data = buf.getvalue()
        with open(os.path.join(out_dir, f'{key}.png'), 'wb') as f:
            f.write(data)
        written[f'{key}.png'] = sha256(data)
        entries[key] = e
    for name, text in (('index.txt', index_text(entries)), ('map.txt', map_text(rows))):
        data = text.encode('utf-8')
        with open(os.path.join(out_dir, name), 'wb') as f:
            f.write(data)
        written[name] = sha256(data)
    # a key the table no longer uses leaves the folder
    for name in os.listdir(out_dir):
        if name.endswith('.png') and name not in written:
            os.remove(os.path.join(out_dir, name))
    return written


def rewrite_map(out_dir=OUT, table=TABLE, atlas_sums=ATLAS_SUMS):
    """map.txt and its sum again after a hand row. Refused when the rows ask for other atlases than the ones built (a new or
    an unused key, another cell size): that needs `build` with the sheets. Returns the number of rows drawn in HD"""
    rows = read_table(table)
    with open(os.path.join(out_dir, 'index.txt'), encoding='utf-8') as f:
        have = {k: e['cell'] for k, e in parse_index(f.read()).items()}
    want = {k: cell_for(v) for k, v in keys_in_use(rows).items()}
    if have != want:
        diff = sorted(k for k in set(have) | set(want) if have.get(k) != want.get(k))
        raise ValueError(f'the atlases change ({", ".join(diff)}): run build')
    data = map_text(rows).encode('utf-8')
    with open(os.path.join(out_dir, 'map.txt'), 'wb') as f:
        f.write(data)
    sums = read_sums(atlas_sums)
    sums['map.txt'] = sha256(data)
    write_sums(sums, atlas_sums)
    return sum(1 for r in rows if r['key'] != 'keep')


def folder_size(path):
    return sum(os.path.getsize(os.path.join(path, n)) for n in os.listdir(path) if os.path.isfile(os.path.join(path, n)))


def check(out_dir=OUT, table=TABLE, sources_path=SOURCES, atlas_sums=ATLAS_SUMS, budget=BUDGET):
    """the offline CI check; returns the errors"""
    errs = []
    try:
        rows = read_table(table)
        sources = read_sources(sources_path)
    except (ValueError, KeyError, OSError) as e:
        return [str(e)]
    if not rows:
        errs.append('hd_fx_map.csv has no rows')
    errs += check_rows(rows, sources)
    try:
        index = parse_index(open(os.path.join(out_dir, 'index.txt'), encoding='utf-8').read())
    except (OSError, ValueError) as e:
        return errs + [str(e)]
    for key in keys_in_use(rows):
        if key not in index:
            errs.append(f'key {key} of the table is not in index.txt (run build)')
    for key in index:
        if key not in keys_in_use(rows):
            errs.append(f'index.txt has {key} that no row uses (run build)')
    for key, e in index.items():
        if e['cell'] not in (64, 128) or e['frames'] > e['cols'] * e['rows'] or e['frames'] < 1:
            errs.append(f'index.txt: {key} has a bad grid')
    mp = os.path.join(out_dir, 'map.txt')
    if not os.path.exists(mp) or open(mp, encoding='utf-8').read() != map_text(rows):
        errs.append('map.txt is not current with hd_fx_map.csv (run build)')
    sums = read_sums(atlas_sums)
    present = {n for n in os.listdir(out_dir) if os.path.isfile(os.path.join(out_dir, n))}
    for name in sorted(present | set(sums)):
        if name not in sums:
            errs.append(f'{name} is in the folder but not in hd_fx_atlases.sums')
            continue
        if name not in present:
            errs.append(f'{name} of hd_fx_atlases.sums is missing')
            continue
        if sha256(open(os.path.join(out_dir, name), 'rb').read()) != sums[name]:
            errs.append(f'{name} does not match hd_fx_atlases.sums')
    size = folder_size(out_dir)
    if size > budget:
        errs.append(f'{out_dir} is {size} bytes, over the budget of {budget}')
    return errs


# ----------------------------------------------------------------------------------------------- fetch

def credits_base_url(path=CREDITS):
    """the host of the hdfx sheets, read from the credits entry whose Used for line names hdfx (the source's name is
    written only there, tools/ci/check_names.py)"""
    import re
    entry = []
    for line in open(path, encoding='utf-8'):
        if line.startswith('- **'):
            if any('(hdfx)' in l for l in entry):
                break
            entry = [line]
        elif entry:
            entry.append(line)
    if not any('(hdfx)' in l for l in entry):
        raise ValueError('docs/CREDITS.md has no entry that names (hdfx)')
    for line in entry:
        m = re.search(r'https://[a-z0-9.-]+\.pages\.dev', line)
        if m:
            return m.group(0)
    raise ValueError('the hdfx entry of docs/CREDITS.md names no sheet host')


def fetch(out_dir, keys, sources, sums, write_sums_to=None, opener=None, base_url=None):
    """downloads json and sheet of every key into out_dir (a folder of its own); refuses a file whose sha256 differs
    from the sums; with write_sums_to the sums of new keys are recorded instead"""
    opener = opener or (lambda url: urllib.request.urlopen(
        urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; asset-fetch)'}), timeout=60).read())
    os.makedirs(out_dir, exist_ok=True)
    base_url = base_url or credits_base_url()
    new = dict(sums)
    for key in sorted(keys):
        cat = sources[key]
        for name in (f'{key}.json', f'{key}_sheet_{SHEET}.png'):
            path = os.path.join(out_dir, name)
            data = open(path, 'rb').read() if os.path.exists(path) else opener(f'{base_url}/{cat}/{name}')
            digest = sha256(data)
            if name in sums and sums[name] != digest:
                raise ValueError(f'{name}: sha256 {digest} is not the one in hd_fx_sources.sums')
            if name not in sums:
                if write_sums_to is None:
                    raise ValueError(f'{name}: no sha256 in hd_fx_sources.sums (run fetch --write-sums once)')
                new[name] = digest
            if not os.path.exists(path):
                with open(path, 'wb') as f:
                    f.write(data)
    if write_sums_to is not None:
        write_sums(new, write_sums_to)
    return new


def library_keys():
    return {k for k in LIBRARY.values() if k != 'keep'}


# ----------------------------------------------------------------------------------------------- preview

def hd_frame_at(entry, elapsed_ms, duration_ms):
    """the same rule as chaoshdfx.h frameAt: a one-shot spread over the effect's time, a loop by its fps"""
    n = entry['frames']
    if entry['loop'] or duration_ms <= 0:
        return int(elapsed_ms * entry['fps'] / 1000) % n
    return min(n - 1, int(elapsed_ms * n / duration_ms))


def preview(dat, spr, src_dir, rows, out_mp4, sample=24, seconds=None, grid=(4, 3), zoom=2, page_ms=2400):
    """pixel left, HD right, on a dark floor; never committed"""
    import numpy as np
    from PIL import Image, ImageDraw
    T = 32 * zoom
    used = [r for r in rows if r['key'] != 'keep']
    effects = [r for r in used if r['kind'] == 'effect']
    missiles = [r for r in used if r['kind'] == 'missile']
    picks = []
    # one effect per key first (the variety), then missiles
    seen = set()
    for r in effects:
        if r['key'] not in seen:
            seen.add(r['key'])
            picks.append(r)
    picks = picks[:max(1, sample - 6)] + missiles[:6]
    entries, sheets = {}, {}
    for key in {r['key'] for r in picks}:
        meta, im = load_source(src_dir, key)
        pic, e = build_key(meta, im, cell_for(max(x['scale'] for x in picks if x['key'] == key)))
        entries[key], sheets[key] = e, pic
    cols, rows_n = grid
    per_page = cols * rows_n
    W, H = 1280, 720
    cw, ch = W // cols, H // rows_n
    pages = [picks[i:i + per_page] for i in range(0, len(picks), per_page)]
    fps = 30
    font_draw = None
    proc = subprocess.Popen(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                             '-s', f'{W}x{H}', '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                             '-crf', '26', '-pix_fmt', 'yuv420p', out_mp4], stdin=subprocess.PIPE)
    rng = np.random.default_rng(7)
    floor = (np.full((H, W, 3), (34, 30, 28), np.float32) + rng.normal(0, 4, (H, W, 1))).clip(0, 255)
    for page in pages:
        frames_cache = {}
        for r in page:
            t = (dat.effects if r['kind'] == 'effect' else dat.missiles)[r['id'] - 1]
            frames_cache[(r['kind'], r['id'])] = (t, thing_frames(t, spr, r['kind']))
            spr._cache.clear()
        for fi in range(page_ms * fps // 1000):
            ms = fi * 1000 / fps
            img = Image.fromarray(floor.astype(np.uint8), 'RGB').convert('RGBA')
            d = ImageDraw.Draw(img)
            for slot, r in enumerate(page):
                gx, gy = (slot % cols) * cw, (slot // cols) * ch
                d.rectangle([gx, gy, gx + cw - 1, gy + ch - 1], outline=(70, 64, 58, 255))
                d.text((gx + 6, gy + 4), f'{r["kind"]} {r["id"]}  {r["key"]}', fill=(220, 220, 220, 255))
                t, fr = frames_cache[(r['kind'], r['id'])]
                dur = r['duration_ms'] or 1000
                loc = ms % (dur + 300)
                # left: the pixel sprite at 2x
                lx, ly = gx + cw // 4, gy + ch // 2 + 10
                rx = gx + 3 * cw // 4
                if r['kind'] == 'missile':
                    k = (ms % 900) / 900.0
                    lx, rx = gx + 20 + int(k * (cw // 2 - 50)), gx + cw // 2 + 20 + int(k * (cw // 2 - 50))
                ph = min(len(fr) - 1, int(loc / max(1, dur) * len(fr))) if r['kind'] == 'effect' else int(ms / 100) % len(fr)
                if loc <= dur or r['kind'] == 'missile':
                    a = Image.fromarray(fr[ph], 'RGBA')
                    a = a.resize((a.size[0] * zoom, a.size[1] * zoom), Image.NEAREST)
                    img.alpha_composite(a, (lx + T // 2 - a.size[0], ly + T // 2 - a.size[1]))
                    e = entries[r['key']]
                    f = hd_frame_at(e, loc if r['kind'] == 'effect' else ms, r['duration_ms'])
                    c = e['cell']
                    cell = sheets[r['key']].crop(((f % e['cols']) * c, (f // e['cols']) * c, (f % e['cols']) * c + c,
                                                  (f // e['cols']) * c + c))
                    px = int(r['scale'] * T)
                    cell = cell.resize((px, px), Image.BILINEAR)
                    cxp = rx + r['offset_x'] * zoom
                    cyp = ly + r['offset_y'] * zoom
                    box = (cxp - px // 2, cyp - px // 2)
                    if r['blend'] == 'add':
                        base = np.asarray(img, np.float32)
                        ca = np.asarray(cell, np.float32)
                        x0, y0 = box
                        xs0, ys0 = max(0, x0), max(0, y0)
                        xe, ye = min(W, x0 + px), min(H, y0 + px)
                        if xe > xs0 and ye > ys0:
                            sub = ca[ys0 - y0:ye - y0, xs0 - x0:xe - x0]
                            base[ys0:ye, xs0:xe, :3] = np.clip(base[ys0:ye, xs0:xe, :3] + sub[..., :3] * sub[..., 3:4] / 255.0, 0, 255)
                            img = Image.fromarray(base.astype(np.uint8), 'RGBA')
                            d = ImageDraw.Draw(img)
                    else:
                        img.alpha_composite(cell, (max(0, box[0]), max(0, box[1])),
                                            (max(0, -box[0]), max(0, -box[1])))
            proc.stdin.write(np.asarray(img.convert('RGB')).tobytes())
    proc.stdin.close()
    proc.wait()
    return len(picks)


# ----------------------------------------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='offline CI check')
    sub = ap.add_subparsers(dest='cmd')
    p = sub.add_parser('fetch')
    p.add_argument('out_dir')
    p.add_argument('--write-sums', action='store_true')
    p = sub.add_parser('classify')
    p.add_argument('dat')
    p.add_argument('spr')
    p = sub.add_parser('build')
    p.add_argument('src_dir')
    p.add_argument('out_dir', nargs='?', default=OUT)
    sub.add_parser('map')
    p = sub.add_parser('live')
    p.add_argument('dat')
    p.add_argument('spr')
    p = sub.add_parser('preview')
    p.add_argument('dat')
    p.add_argument('spr')
    p.add_argument('src_dir')
    p.add_argument('out_mp4')
    p.add_argument('--sample', type=int, default=24)
    a = ap.parse_args(argv)
    sys.path.insert(0, HERE)
    if a.check:
        errs = check()
        for e in errs:
            print('gen_hd_fx:', e)
        if errs:
            return 1
        rows = read_table()
        print(f'gen_hd_fx: ok ({len(rows)} rows, {sum(1 for r in rows if r["key"] == "keep")} keep, '
              f'{len(keys_in_use(rows))} keys, {folder_size(OUT)} bytes)')
        return 0
    if a.cmd == 'fetch':
        sources = read_sources()
        keys = library_keys() | set(keys_in_use(read_table()))
        fetch(a.out_dir, keys, sources, read_sums(), SUMS if a.write_sums else None)
        print(f'gen_hd_fx: {len(keys)} keys in {a.out_dir}')
        return 0
    if a.cmd == 'classify':
        import datspr
        dat, spr = datspr.Dat(a.dat), datspr.Spr(a.spr)
        rows = classify_pair(dat, spr, read_table(), read_elements(), progress=lambda s: print(s, file=sys.stderr))
        errs = check_rows(rows, read_sources())
        if errs:
            for e in errs:
                print('gen_hd_fx:', e)
            return 1
        write_table(rows)
        print(f'gen_hd_fx: {len(rows)} rows ({sum(1 for r in rows if r["key"] == "keep")} keep)')
        return 0
    if a.cmd == 'build':
        rows = read_table()
        written = build(a.src_dir, a.out_dir, rows, read_sums())
        if os.path.abspath(a.out_dir) == os.path.abspath(OUT):
            write_sums(written, ATLAS_SUMS)
        print(f'gen_hd_fx: {len(written)} files, {folder_size(a.out_dir)} bytes in {a.out_dir}')
        size = folder_size(a.out_dir)
        if size > BUDGET:
            print(f'gen_hd_fx: over the budget of {BUDGET} bytes')
            return 1
        return 0
    if a.cmd == 'map':
        try:
            n = rewrite_map()
        except ValueError as e:
            print('gen_hd_fx:', e)
            return 1
        print(f'gen_hd_fx: map.txt written, {n} rows in HD')
        return 0
    if a.cmd == 'live':
        import datspr
        dat, spr = datspr.Dat(a.dat), datspr.Spr(a.spr)
        have = {(r['kind'], r['id']) for r in read_table()}
        missing = sorted(nonblank_ids(dat, spr) - have)
        for k, i in missing[:40]:
            print(f'gen_hd_fx: {k} {i} draws something but has no row in hd_fx_map.csv (run classify)')
        if missing:
            return 1
        print(f'gen_hd_fx: live ok ({len(have)} rows)')
        return 0
    if a.cmd == 'preview':
        import datspr
        dat, spr = datspr.Dat(a.dat), datspr.Spr(a.spr)
        n = preview(dat, spr, a.src_dir, read_table(), a.out_mp4, a.sample)
        print(f'gen_hd_fx: {n} things in {a.out_mp4}')
        return 0
    ap.print_help()
    return 2


if __name__ == '__main__':
    sys.exit(main())
