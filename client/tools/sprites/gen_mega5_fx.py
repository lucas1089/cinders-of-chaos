#!/usr/bin/env python3
"""Five spell effects and three stock projectiles from the fifth volume of a purchased effect set, for client pair 122 (O1060).

    python3 -I gen_mega5_fx.py table --src DIR [--write]    # the cut from the sheets alone (no pair) -> art_import/mega5_fx.csv
                                                            # and .sums
    python3 -I gen_mega5_fx.py old DAT SPR [--write]        # the pair 121 form of the missiles redrawn in place ->
                                                            # art_import/mega5_fx.pair121.sums (pair 121 only, by its dat md5)
    python3 -I gen_mega5_fx.py build DAT SPR OUT_DIR --src DIR   # the output of step 8 of pair 122 (10,437 effects, 446 missiles,
                                                            # missiles 2, 3, 14 in their pair 121 form) -> OUT_DIR
    python3 -I gen_mega5_fx.py check          # CI, no art, no pair: the plan, the table rules, sums, ids file, tags, HD rows
    python3 -I gen_mega5_fx.py ids [--check]  # server/data/lib/chaos_mega5_fx_ids.lua, the m5_ tags of
                                              # server/data/spells/spell_fx_elements.csv and the rows of art_import/hd_fx_map.csv
    python3 -I gen_mega5_fx.py live DAT SPR   # the pair holds every effect and missile of the table, pixel for pixel; while
                                              # client_pair.PAIR_ASSETS < 122 a pair without them must hold the pair 121 missiles

Owner 2026-12-18 (O1060, pt-BR): after the triage of the two new zips and a before / after video, "Trocar" (swap) for eight
slots and nothing else. The set (v1.9 of the fifth volume, oblique view, 500 effects in eleven families; docs/CREDITS.md
names it and its author, this file does not) is read from its 32 px sheets. The top-down edition of the same set is not used:
its art leans the wrong way for our camera.

  PLAN (the approved swaps; the other picks of the triage stay as they are: "Manter" and "Talvez" are not cut here)
    effects, appended after the last effect of the input (10438..):
      Plague Pit (366)       the poison pool: spread, one idle loop, fade, sent once on every tile of the zone
      Eternal Winter (377)   the hoarfrost spread, its last frame held for the whole ultimate, sent once on every tile
      Caltrop Scatter (339)  the 3 x 3 caltrop scatter, its last frame held for the five pulses, sent once at the zone centre
      Smoke Serpent (348)    the poison gas bomb on every tile of the bending beam (one step)
      Silent Step (351)      the stealth smoke at the caster's feet, its loop played twice
    missiles, rebuilt IN PLACE at the stock ids (the engine and every script keep sending them):
      2 (CONST_ANI_BOLT)     the crossbow bolt
      14 (CONST_ANI_POWERBOLT) the ballista bolt
      3 (CONST_ANI_ARROW)    the plain arrow
  Not swapped, on purpose: 24 (piercing bolt), 50 (drill bolt) and 54 (simple arrow). 24 and 50 are the coloured looks of two
  ammunition bands of data/lib/chaos_archery_config.lua (piercingbolt, drillbolt); one plain bolt for all three bolt bands would
  erase the difference the bands draw. 54 is no band's ammunition and would only copy 3.

The licence lets us edit the art and ship it inside the compiled game files, never pass the sheets on or train a model on them.
No picture is in the repository: committed are this script, the table art_import/mega5_fx.csv (one row per effect or missile:
our name, its target, the set's effect ids, src = 12 hex of the sha256 of each sheet file, the cut) and the digests of every
strip (art_import/mega5_fx.sums) and of the pair 121 missiles it replaces (art_import/mega5_fx.pair121.sums). The sheets are
read by this local script only; nothing is sent to a web or AI service.

The cut (the O896 / O1002 house rules, gen_spellcraft3_fx.py and gen_spellcraft4_fx.py, every pick):
  alpha     at least HI of 255 solid, at least LO the one glow level GLOW (144), under LO gone; lone pixels removed
  layers    the combined sheet (back + front flattened: our engine draws a magic effect in one layer over its tile)
  time      every effect phase EFFECT_MS (100 ms), a missile MISSILE_MS (83 ms); the set's frame order kept
  frames    empty frames dropped, a frame equal to the one before merged into it (column durs), at most MAX_PHASES
  sequence  the sheets of `seq` in order, each placed by its own anchor tile on one canvas; the set draws every step to end on
            the first frame of the next, so the joins do not jump
  hold      a one-shot whose art must outlast the spell (`hold` ms): its last art phase lasts until then
  one-shot  ends empty: a blank last phase when the last frame still holds more than END_SHARE of the peak art
  loop      closes: cut to the longest run 0..k whose jump back to frame 0 is at most LOOP_RATIO x the mean step; `repeat`
            plays the closed loop that many times in one effect
  place     the set draws a character's effect for a body a quarter tile right of and below the tile middle (24, 24); ours
            stands on FEET (16.5, 20, O585). The body families (BODY) move by FOOT_SHIFT whole pixels; the tile families keep
            the set's place. The canvas follows the art (dx, dy: the send offset)
  out       a dither mesh of MESH_FRAME px or more in a frame (MESH_ALLOW names the false hits), art cut by the set's own
            frame (EDGE_RUN px on its border, not for one-tile art), a loop that does not close, more than MAX_TILES tiles a
            side, almost no art: the step stops, every planned pick must pass
Missiles: the 8 heading rows into the client's 3 x 3 direction patterns (gen_pack27_fx.MISSILE_DIR), the tile middle on
MISSILE_CENTRE, every pattern the same phases, at most MAX_MISSILE_TILES a side. A stock missile redrawn bigger than a tile
is sent at its send offset by the engine override of src-patch 0045 (Game.setMissileEffect: data/lib/chaos_pack29_vfx.lua
maps CONST_ANI_BOLT, CONST_ANI_POWERBOLT and CONST_ANI_ARROW to the names of data/lib/chaos_mega5_fx_ids.lua, which
data/lib/chaos_mega5_fx.lua registers only from client pair 122), as O526 did for 5 and 37.
Element tag (spell_fx_elements.csv, the ids file): the plan's element, kept only when the measured hue of the art agrees
(gen_spellcraft3_fx.hue_ok); else `any`.

Input pair: the output of step 8 of "Pair 122 (pending)" in client/MANIFEST.md (NEED_EFFECTS effects, NEED_MISSILES missiles),
whose missiles 2, 3 and 14 are still their pair 121 form (the .pair121.sums). New effect ids FIRST.. dense, in table order.
Needs numpy and Pillow (the fx venv of CI). Deterministic.
"""
import argparse
import csv
import glob
import hashlib
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'mega5_fx.csv')
SUMS = os.path.join(ART, 'mega5_fx.sums')
OLD_SUMS = os.path.join(ART, 'mega5_fx.pair121.sums')
HD_MAP = os.path.join(ART, 'hd_fx_map.csv')
LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_mega5_fx_ids.lua')
TAGS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
import gen_spellcraft3_fx as S  # noqa: E402  (the O896 cut: alpha, lone pixels, frames, loops, canvas, colour)

PAIR121_MD5 = '4512de8992b36c1d3c9ee2bc656814d6'   # client_pair.PAIR_ASSETS_DAT_MD5 of pair 121 (the `old` sums only)
NEED_EFFECTS, NEED_MISSILES = 10437, 446        # pair 121 (9,756 effects, 419 missiles) after gen_spellcraft4_fx.py build
FIRST = NEED_EFFECTS + 1
PAIR = 122
PREFIX = 'm5_'
EFFECT_MS, MISSILE_MS = 100, 83
MAX_PHASES = 64
MAX_TILES = 5
MAX_MISSILE_TILES = 3
MESH_FRAME = 20
MIN_PX = 24
EDGE_RUN = 8
END_SHARE = 0.3
FOOT_SHIFT = (-8, -4)                           # (16.5, 20) - (24, 24), whole pixels
BODY = ('aura',)
DIRS8 = ['e', 'se', 's', 'sw', 'w', 'nw', 'n', 'ne']       # the row order of a directional sheet
META_SHA = '8e841094517f'                       # sha256 (12 hex) of the set's sorted effect ids: the set, not named here
# a pick whose mesh hits are the 1 px shaft of a diagonal heading (se, nw: 16-20 px; the metric counts a diagonal line as a
# checker, client/MANIFEST.md "Effect and item fixes of pair 122 (O1034)" Skipped), seen at 4x in the triage
MESH_ALLOW = {'wpn_crossbow_bolt', 'wpn_arrow_plain'}
ELEMENTS = ('fire', 'ice', 'energy', 'earth', 'holy', 'death', 'arcane', 'physical')
CAT_VALUES = ('surface', 'area', 'burst', 'aura', 'missile')
FIELDS = ['kind', 'id', 'name', 'target', 'cat', 'seq', 'src', 'loop', 'frames', 'w', 'h', 'phases', 'ms', 'durs', 'dx', 'dy',
          'mx', 'my', 'element', 'hue', 'tag', 'once', 'centre', 'cut']
HD_REASON = 'O1060: a purchased effect or projectile keeps its pixel art'

# (name, kind, target, cat, the set's effect ids played in order, element, hold ms, once, centre, repeat): the owner's swaps.
# target: the new spell's effect name (data/scripts/chaos/new_spells_*_config.lua nsfx) or the stock missile id.
# hold: Eternal Winter's phases run 6 x 500 ms, Caltrop Scatter pulses 5 x 1000 ms (server/tests/mega5_fx_test.lua checks).
# once: the zone or the ultimate sends it on its first step only; centre: on the middle tile of the step only.
PLAN = [
    ('m5_surf_poison', 'effect', 'nsf_necromancer_plague_pit', 'surface',
     ('surf_poison_spread', 'surf_poison_idle', 'surf_poison_fade'), 'earth', 0, 1, 0, 1),
    ('m5_surf_frost_spread', 'effect', 'nsf_necromancer_eternal_winter', 'surface', ('surf_frost_spread',), 'ice', 3000, 1, 0, 1),
    ('m5_wpn_caltrops_scatter', 'effect', 'nsf_thief_caltrops', 'area', ('wpn_caltrops_scatter',), 'physical', 5000, 1, 1, 1),
    ('m5_boom_gasbomb', 'effect', 'nsf_thief_serpent', 'burst', ('boom_gasbomb',), 'earth', 0, 0, 0, 1),
    ('m5_tf_stealth_crouch', 'effect', 'nsf_thief_footsteps', 'aura', ('tf_stealth_crouch',), 'death', 0, 0, 0, 2),
    ('m5_wpn_crossbow_bolt', 'missile', '2', 'missile', ('wpn_crossbow_bolt',), 'physical', 0, 0, 0, 1),
    ('m5_wpn_ballista_bolt', 'missile', '14', 'missile', ('wpn_ballista_bolt',), 'physical', 0, 0, 0, 1),
    ('m5_wpn_arrow_plain', 'missile', '3', 'missile', ('wpn_arrow_plain',), 'physical', 0, 0, 0, 1),
]
STOCK = {'2': 'CONST_ANI_BOLT', '3': 'CONST_ANI_ARROW', '14': 'CONST_ANI_POWERBOLT'}


class Pick:
    def __init__(self, row):
        (self.name, self.kind, self.target, self.cat, self.seq, self.element, self.hold, self.once, self.centre,
         self.repeat) = row


def plan():
    return [Pick(r) for r in PLAN]


# ----------------------------------------------------------------------------------------------------- sources
def find_meta(srcs):
    """-> (metadata, its folder) of the oblique edition of the set, or (None, None)"""
    for s in srcs:
        for p in sorted(glob.glob(os.path.join(s, '**', 'metadata.json'), recursive=True)):
            d = json.load(open(p, encoding='utf-8'))
            if S.set_sha(d) == META_SHA and 'oblique' in (d.get('projections') or []):
                return d, os.path.dirname(p)
    return None, None


def discover(srcs, picks=None):
    """-> ({effect id: (meta, sheet path)} of every sheet the plan reads, [missing effect ids]); ({}, []) without the set"""
    meta, root = find_meta(srcs)
    if meta is None:
        return {}, []
    by_id = {e['id']: e for e in meta['effects']}
    found, missing = {}, []
    for p in picks or plan():
        for eid in p.seq:
            e = by_id.get(eid)
            v = e and (e.get('variants') or {}).get('oblique/32')
            path = os.path.join(root, v['files']['all']) if v else None
            if not path or not os.path.isfile(path):
                missing.append(eid)
            else:
                found[eid] = (e, path)
    return found, missing


def fix(f):
    return S.fix(f)


def tile_sized(meta):
    """a seamless floor or a one-tile frame: art that meets the tile's edge by design, never `clipped`"""
    v = meta['variants']['oblique/32']
    return meta.get('tiling') == 'seamless' or (v['frame_w'], v['frame_h']) == (32, 32)


def load(meta, path):
    """-> (rows {row: [frames]}, anchor px, edge run, lone pixels removed)"""
    import numpy as np
    from PIL import Image
    v = meta['variants']['oblique/32']
    img = np.asarray(Image.open(path).convert('RGBA'))
    fw, fh, nrow = v['frame_w'], v['frame_h'], v['rows']
    assert img.shape[0] == fh * nrow and img.shape[1] % fw == 0, (meta['id'], img.shape)
    rows, edge, lone = {}, 0, 0
    for r in range(nrow):
        rows[r] = []
        for i in range(img.shape[1] // fw):
            g, n = fix(img[r * fh:(r + 1) * fh, i * fw:(i + 1) * fw])
            rows[r].append(g)
            edge = max(edge, S.edge_run(g))
            lone += n
    ax, ay = v['anchor_tile']
    return rows, (ax * 32, ay * 32), edge, lone


def on_one_canvas(parts):
    """[(frames, anchor px)] of the sheets of a sequence -> (frames all on one canvas, the common anchor px)"""
    import numpy as np
    ax = max(a[0] for _, a in parts)
    ay = max(a[1] for _, a in parts)
    right = max(f[0].shape[1] - a[0] for f, a in parts)
    bottom = max(f[0].shape[0] - a[1] for f, a in parts)
    out = []
    for frames, (x, y) in parts:
        for f in frames:
            c = np.zeros((ay + bottom, ax + right, 4), np.uint8)
            c[ay - y:ay - y + f.shape[0], ax - x:ax - x + f.shape[1]] = f
            out.append(c)
    return out, (ax, ay)


# ----------------------------------------------------------------------------------------------------- cutting
def cut(frames, ms, loop):
    """the O896 frame rules at our phase time"""
    old = S.MAX_PHASES
    S.MAX_PHASES = MAX_PHASES
    try:
        return S.cut(frames, ms, loop)
    finally:
        S.MAX_PHASES = old


def mesh_px(frames):
    import clean_pack_dither as cpd
    return max(int(cpd.mesh_mask(f).sum()) for f in frames)


def quality(frames, edge, eids=()):
    """'' or the reason the cut frames are out (edge -1: tile-sized art, no edge rule)"""
    px = [int((f[..., 3] > 0).sum()) for f in frames]
    if max(px) < MIN_PX:
        return 'no_art'
    if edge >= EDGE_RUN:
        return 'clipped'
    if not (eids and set(eids) <= MESH_ALLOW) and mesh_px(frames) >= MESH_FRAME:
        return 'mesh'
    return ''


def tag_of(el, hue):
    if not el or not hue:
        return 'any'
    h, s, lum = hue
    return el if S.hue_ok(el, h, s, lum) else 'any'


def fmt_durs(durs, ms):
    return ';'.join(str(x) for x in durs) if any(x != ms for x in durs) else ''


def convert_effect(p, found, base):
    """-> ([(row, strip)], '') of one planned effect, or ([], reason)"""
    import numpy as np
    parts, edge, lone, flat = [], 0, 0, True
    for eid in p.seq:
        meta, path = found[eid]
        rows, anchor, e, n = load(meta, path)
        parts.append((rows[0], anchor))
        lone += n
        if not tile_sized(meta):
            edge, flat = max(edge, e), False
    loop = len(p.seq) == 1 and bool(found[p.seq[0]][0].get('loop'))
    base['cut'] = 'lone %d' % lone
    frames, anchor = on_one_canvas(parts)
    frames, durs, why = cut(frames, EFFECT_MS, loop)
    why = why or quality(frames, -1 if flat else edge, p.seq)
    if why:
        return [], why
    if p.repeat > 1:
        frames, durs = frames * p.repeat, durs * p.repeat
    if p.hold and sum(durs) < p.hold:
        durs[-1] += p.hold - sum(durs)
    peak = max(int((f[..., 3] > 0).sum()) for f in frames)
    ending = not loop and (frames[-1][..., 3] > 0).sum() > END_SHARE * peak
    mx, my = FOOT_SHIFT if p.cat in BODY else (0, 0)
    got = S.canvas(frames, anchor, (mx, my), p.name, MAX_TILES, grow_ok=not flat)
    if got is None:
        return [], 'too_big'
    placed, w, h, dx, dy = got
    if ending:
        placed.append(np.zeros_like(placed[0]))
        durs = durs + [EFFECT_MS]
    if len(durs) > MAX_PHASES + 1:
        return [], 'too_long'
    strip = np.concatenate(placed, axis=1)
    hue = S.colour(frames)
    r = dict(base, loop=int(loop), w=w, h=h, phases=len(durs), ms=EFFECT_MS, durs=fmt_durs(durs, EFFECT_MS), dx=dx, dy=dy,
             mx=mx, my=my, hue='%d:%.2f:%d' % hue, tag=tag_of(p.element, hue))
    return [(r, strip)], ''


def convert_missile(p, found, base):
    """-> ([(row, strip)], '') of one projectile: the 3 x 3 direction patterns, or ([], reason)"""
    import numpy as np
    import gen_pack27_fx as G
    meta, path = found[p.seq[0]]
    rows, anchor, edge, lone = load(meta, path)
    base['cut'] = 'lone %d' % lone
    if not (meta.get('directions') and len(rows) == 8):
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
    why = quality(allf, -1 if tile_sized(meta) else edge, p.seq)
    if why:
        return [], why
    if any(not any(rows[DIRS8.index(d)][i][..., 3].any() for i in keep) for d in DIRS8):
        return [], 'no_art'
    centre = (anchor[0] + 16, anchor[1] + 16)
    order = [(pat, rows[DIRS8.index(d)][i]) for pat, d in G.MISSILE_DIR.items() for i in keep]
    got = S.canvas([f for _, f in order], centre, G.MISSILE_CENTRE, p.name, MAX_MISSILE_TILES)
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
    hue = S.colour(allf)
    r = dict(base, loop=1, w=w, h=h, phases=k, ms=ms, durs=fmt_durs(durs, ms), dx=dx, dy=dy, mx=0, my=0,
             hue='%d:%.2f:%d' % hue, tag=tag_of(p.element, hue))
    return [(r, strip)], ''


def convert(p, found):
    metas = [found[e][0] for e in p.seq]
    base = dict(kind=p.kind, id='', name=p.name, target=p.target, cat=p.cat, seq=';'.join(p.seq),
                src=';'.join(S.sha12(found[e][1]) for e in p.seq), loop='', frames=sum(int(m.get('frames') or 0) for m in metas),
                w='', h='', phases='', ms=MISSILE_MS if p.kind == 'missile' else EFFECT_MS, durs='', dx='', dy='', mx='', my='',
                element=p.element, hue='', tag='', once=p.once, centre=p.centre, cut='')
    got, why = (convert_missile if p.kind == 'missile' else convert_effect)(p, found, base)
    if why:
        return [], '%s: %s' % (p.name, why)
    return got, ''


def run_all(srcs, strips=None):
    """the cut of every planned pick -> rows with ids and the strip digest (the strips to `strips` as PNG)"""
    from PIL import Image
    import numpy as np
    picks = plan()
    found, missing = discover(srcs, picks)
    if not found and not missing:
        sys.exit('no metadata of the set under %s' % ', '.join(srcs))
    if missing:
        sys.exit('missing sheets: %s' % ' '.join(missing))
    rows, bad = [], []
    for p in picks:
        got, why = convert(p, found)
        if why:
            bad.append(why)
        for r, s in got:
            r['sum'] = S.digest(s)
            if strips:
                Image.fromarray(np.ascontiguousarray(s)).save(os.path.join(strips, r['name'] + '.png'), optimize=False)
            rows.append(r)
    if bad:
        sys.exit('out (every planned pick must pass): ' + '; '.join(bad))
    assign_ids(rows)
    return rows


# ----------------------------------------------------------------------------------------------------- table
def assign_ids(rows):
    e = 0
    for r in rows:
        if r['kind'] == 'effect':
            r['id'] = FIRST + e
            e += 1
        else:
            r['id'] = int(r['target'])
    return e


def spec_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def sums_text(rows):
    return ''.join('%s  %s\n' % (r['sum'], r['name']) for r in rows)


def read_spec(path=None):
    with open(path or SPEC, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def read_sums(path=None):
    return dict(l.strip().split('  ', 1)[::-1] for l in open(path or SUMS) if l.strip())


def durations(r):
    return [int(x) for x in r['durs'].split(';')] if r['durs'] else [int(r['ms'])] * int(r['phases'])


def table_errors(rows):
    """rules of the table that hold without art: the plan, in its order, ids, sizes, times, tags"""
    errs = []
    picks = plan()
    if [r['name'] for r in rows] != [p.name for p in picks]:
        errs.append('the table is not the plan, in order')
    eff = [r for r in rows if r['kind'] == 'effect']
    if [int(r['id']) for r in eff] != list(range(FIRST, FIRST + len(eff))):
        errs.append('effect ids are not %d.. in order' % FIRST)
    if [r['kind'] for r in rows] != ['effect'] * len(eff) + ['missile'] * (len(rows) - len(eff)):
        errs.append('the effects come before the missiles')
    by = {p.name: p for p in picks}
    for r in rows:
        p = by.get(r['name'])
        if not p:
            continue
        if (r['kind'], r['target'], r['cat'], r['seq'], r['element'], str(r['once']), str(r['centre'])) != (
                p.kind, p.target, p.cat, ';'.join(p.seq), p.element, str(p.once), str(p.centre)):
            errs.append('%s: kind, target, family, sequence, element, once or centre differ from the plan' % r['name'])
        if r['kind'] == 'missile' and (r['id'] != r['target'] or r['target'] not in STOCK):
            errs.append('%s: a missile is rebuilt in place at a stock id of STOCK' % r['name'])
        srcs = r['src'].split(';')
        if len(srcs) != len(p.seq) or any(len(s) != 12 or any(c not in '0123456789abcdef' for c in s) for s in srcs):
            errs.append('%s: src is one 12 hex digest a sheet' % r['name'])
        if not r['name'].startswith(PREFIX) or r['cat'] not in CAT_VALUES:
            errs.append('%s: name or family' % r['name'])
        cap = MAX_MISSILE_TILES if r['kind'] == 'missile' else MAX_TILES
        w, h, dx, dy, ph, ms = (int(r[k]) for k in ('w', 'h', 'dx', 'dy', 'phases', 'ms'))
        if not (1 <= w <= cap and 1 <= h <= cap and 0 <= dx < w and 0 <= dy < h):
            errs.append('%s: size or offset' % r['name'])
        if ms != (MISSILE_MS if r['kind'] == 'missile' else EFFECT_MS):
            errs.append('%s: phase time' % r['name'])
        durs = durations(r)
        if not (1 <= ph <= MAX_PHASES + 1 and len(durs) == ph and all(d % ms == 0 for d in durs)):
            errs.append('%s: phases or durations' % r['name'])
        if p.hold and sum(durs) < p.hold:
            errs.append('%s: the art ends before its hold of %d ms' % (r['name'], p.hold))
        if r['tag'] not in ('any', r['element']) or r['element'] not in ELEMENTS:
            errs.append('%s: tag' % r['name'])
        want = FOOT_SHIFT if r['cat'] in BODY else (0, 0)
        if (int(r['mx']), int(r['my'])) != want:
            errs.append('%s: the move is %s for a %s' % (r['name'], want, r['cat']))
    return errs


def table(srcs, write):
    """the cut of the plan from the sheets alone -> the table and the sums (written with --write, else compared)"""
    rows = run_all(srcs)
    str_rows = [{k: str(v) for k, v in r.items()} for r in rows]
    errs = table_errors(str_rows)
    if errs:
        sys.exit('\n'.join(errs))
    ne = sum(1 for r in rows if r['kind'] == 'effect')
    print('mega5 fx: effects %d (%d..%d), missiles %d in place (%s)' % (
        ne, FIRST, FIRST + ne - 1, len(rows) - ne, ' '.join(r['target'] for r in str_rows if r['kind'] == 'missile')))
    texts = {SPEC: spec_text(rows), SUMS: sums_text(rows)}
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


def strip_of(t, spr, mis):
    """the frames of a dat thing as the table's strip (a missile: its 3 x 3 patterns), clear pixels zeroed"""
    import numpy as np
    from import_vfx import render_back
    back = render_back(t, spr, 1)
    ph = t.phases
    if mis:
        W, H = t.w * 32, t.h * 32
        strip = np.zeros((3 * H, 3 * W * ph, 4), np.uint8)
        for y in range(3):
            for x in range(3):
                for f in range(ph):
                    strip[y * H:(y + 1) * H, (x * ph + f) * W:(x * ph + f + 1) * W] = back[(f, x % t.px, y % t.py, 0)]
    else:
        strip = np.concatenate([back[(f, 0, 0, 0)] for f in range(ph)], axis=1).copy()
    strip[strip[..., 3] == 0] = 0
    return strip


def old_text(dat, spr):
    return ''.join('%s  missile:%s\n' % (S.digest(strip_of(dat.missiles[int(m) - 1], spr, True)), m)
                   for m in sorted(STOCK, key=int))


def old(dat_path, spr_path, write):
    """the pair 121 form of the stock missiles this step replaces -> art_import/mega5_fx.pair121.sums"""
    from datspr import Dat, Spr
    if dat_md5(dat_path) != PAIR121_MD5:
        sys.exit('refused: `old` reads pair 121 only (dat md5 %s)' % PAIR121_MD5)
    text = old_text(Dat(dat_path), Spr(spr_path))
    if write:
        open(OLD_SUMS, 'w', newline='').write(text)
        print('wrote', os.path.relpath(OLD_SUMS, ROOT))
        return 0
    same = os.path.exists(OLD_SUMS) and open(OLD_SUMS, newline='').read() == text
    print('%s: %s' % (os.path.relpath(OLD_SUMS, ROOT), 'up to date' if same else 'DIFFERS'))
    return 0 if same else 1


def read_old(path=None):
    return dict(l.strip().split('  ', 1)[::-1] for l in open(path or OLD_SUMS) if l.strip())


def old_errors(dat, spr):
    """the missiles of STOCK that are not their pair 121 form in this pair"""
    want = read_old()
    return ['missile %s is not its pair 121 form' % m for m in sorted(STOCK, key=int)
            if S.digest(strip_of(dat.missiles[int(m) - 1], spr, True)) != want.get('missile:' + m)]


def import_spec(path, strips, rows):
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua', 'blank'])
        for r in rows:
            w.writerow([r['target'] if r['kind'] == 'missile' else '', r['kind'], r['name'],
                        os.path.join(strips, r['name'] + '.png'), r['w'], r['h'], r['phases'], r['ms'], r['dx'], r['dy'],
                        r['cat'], 'soft', ';'.join(str(d) for d in durations(r)), '', ''])


def build(dat, spr, out, srcs):
    from datspr import Dat, Spr
    d = Dat(dat)
    if len(d.effects) != NEED_EFFECTS or len(d.missiles) != NEED_MISSILES:
        sys.exit('refused: the input pair has %d effects and %d missiles; this step takes the output of step 8 of pair 122 '
                 '(%d effects, %d missiles)' % (len(d.effects), len(d.missiles), NEED_EFFECTS, NEED_MISSILES))
    errs = old_errors(d, Spr(spr))
    if errs:
        sys.exit('refused: ' + '; '.join(errs))
    del d
    out = os.path.abspath(out)
    strips = os.path.join(out, 'strips')
    os.makedirs(strips, exist_ok=True)
    rows = run_all(srcs, strips)
    texts = {SPEC: spec_text(rows), SUMS: sums_text(rows)}
    bad = [p for p, t in texts.items() if not os.path.exists(p) or open(p, newline='').read() != t]
    if bad:
        sys.exit('the sheets do not give the committed %s (run table --write after a wanted change)' % ', '.join(
            os.path.relpath(p, ROOT) for p in bad))
    str_rows = [{k: str(v) for k, v in r.items()} for r in rows]
    spec = os.path.join(strips, 'import.csv')
    import_spec(spec, strips, str_rows)
    cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out,
           '--spec', spec, '--keep-donor-names', '--wide-missiles', '--expect-first-effect', str(FIRST)]
    if subprocess.run(cmd).returncode:
        sys.exit('import_fx_art.py failed')
    for f in ('chaos_vfx_art.lua', 'vfx_art_catalog.csv'):             # this step's ids come from the table
        p_ = os.path.join(out, f)
        if os.path.exists(p_):
            os.remove(p_)
    return live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), pending_ok=False)


# ----------------------------------------------------------------------------------------------------- server files
def total_ms(r):
    return sum(durations(r))


def lua_text(rows):
    eff = [r for r in rows if r['kind'] == 'effect']
    mis = [r for r in rows if r['kind'] == 'missile']
    L = ['-- GENERATED by client/tools/sprites/gen_mega5_fx.py from art_import/mega5_fx.csv (O1060). Do not edit by hand.',
         '-- Five spell effects and three stock projectiles of a purchased 32 px effect set (docs/CREDITS.md), drawn by client',
         '-- pair %d: effects %d..%d, and the missiles %s rebuilt in place at their stock ids.' % (
             PAIR, FIRST, FIRST + len(eff) - 1, ', '.join(r['id'] for r in mis)),
         '-- effects: by the new spell\'s effect name (nsfx); fx the table name, dx / dy the send offset, ms the whole play, el the',
         '-- element tag; once = a zone or a phased ultimate sends it on its first step only, centre = on the middle tile of that',
         '-- step only. missiles: stock = the engine constant the override of src-patch 0045 sends at dx / dy.',
         '-- Read only through data/lib/chaos_mega5_fx.lua, which answers nothing while config.lua chaosClientPair is below %d.' % PAIR,
         'ChaosMega5FxIds = {',
         '\tpair = %d, first = %d, count = %d,' % (PAIR, FIRST, len(eff)),
         '\teffects = {']
    for r in sorted(eff, key=lambda r: r['target']):
        extra = (', once = true' if r['once'] == '1' else '') + (', centre = true' if r['centre'] == '1' else '')
        L.append('\t\t%s = {id = %s, dx = %s, dy = %s, ms = %d, el = "%s", fx = "%s"%s},' % (
            r['target'], r['id'], r['dx'], r['dy'], total_ms(r), r['tag'], r['name'], extra))
    L += ['\t},', '\tmissiles = {']
    for r in mis:
        L.append('\t\t%s = {id = %s, dx = %s, dy = %s, ms = %d, el = "%s", stock = "%s"},' % (
            r['name'], r['id'], r['dx'], r['dy'], total_ms(r), r['tag'], STOCK[r['id']]))
    L += ['\t},', '}']
    return '\n'.join(L) + '\n'


def tags_text(rows):
    """spell_fx_elements.csv with this step's effect rows (id, name, element) in id order, the other rows as they are"""
    with open(TAGS, encoding='utf-8', newline='') as fh:
        keep = [l for l in fh.read().splitlines() if not (l.split(',')[1:2] and l.split(',')[1].startswith(PREFIX))]
    mine = ['%s,%s,%s' % (r['id'], r['name'], r['tag']) for r in rows if r['kind'] == 'effect']
    return '\n'.join(keep[:1] + sorted(keep[1:] + mine, key=lambda l: int(l.split(',')[0]))) + '\n'


def hd_text(rows):
    """hd_fx_map.csv with a keep row for every effect and missile of this step (the pixel art stays with HD on); the
    in-place missiles' rows take the place of their old ones"""
    with open(HD_MAP, encoding='utf-8', newline='') as fh:
        lines = fh.read().splitlines()
    ours = {(r['kind'], str(r['id'])) for r in rows}
    head = lines[0]
    body = [l for l in lines[1:] if l.split(',')[8:9] != [HD_REASON] and tuple(l.split(',')[:2]) not in ours]
    mine = []
    for r in rows:
        mine.append('%s,%s,keep,%d,%d,0,0,normal,%s,%s/%s %sx%spx %sf' % (
            r['kind'], r['id'], max(1, min(8, max(int(r['w']), int(r['h'])))), 0 if r['kind'] == 'missile' else total_ms(r),
            HD_REASON, r['tag'], r['cat'], int(r['w']) * 32, int(r['h']) * 32, r['phases']))
    order = {'effect': 0, 'missile': 1}
    allr = body + mine
    allr.sort(key=lambda l: (order[l.split(',')[0]], int(l.split(',')[1])))
    return '\n'.join([head] + allr) + '\n'


def ids(check, rows=None):
    rows = read_spec() if rows is None else rows
    want = {LUA: lua_text(rows), TAGS: tags_text(rows), HD_MAP: hd_text(rows)}
    if check:
        bad = 0
        for p, text in want.items():
            have = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else None
            print(os.path.relpath(p, ROOT) + (': up to date' if have == text else ': OUT OF DATE (run gen_mega5_fx.py ids)'))
            bad += have != text
        return 1 if bad else 0
    for p, text in want.items():
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
        print('wrote', os.path.relpath(p, ROOT))
    return 0


# the set's title and its author, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ['mega' + ' vfx', 'mega' + '_vfx', 'vol' + '. 5', 'vol' + '_5']


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS) or bool(S.PACK_RE.search(t))


def check():
    rows = read_spec() if os.path.exists(SPEC) else []
    errs = table_errors(rows) if rows else ['mega5_fx.csv: no rows']
    sums = [l.split('  ', 1)[1].strip() for l in open(SUMS) if l.strip()] if os.path.exists(SUMS) else []
    if sums != [r['name'] for r in rows]:
        errs.append('mega5_fx.sums does not list the table names in order')
    olds = sorted(read_old()) if os.path.exists(OLD_SUMS) else []
    if olds != sorted('missile:' + m for m in STOCK):
        errs.append('mega5_fx.pair121.sums: one digest for each of the missiles %s' % ' '.join(sorted(STOCK, key=int)))
    for p in (SPEC, SUMS, OLD_SUMS, LUA, os.path.abspath(__file__)):     # no pack name outside docs/CREDITS.md
        text = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
        if names_pack(text):
            errs.append('%s names the pack' % os.path.relpath(p, ROOT))
        if '.png' in text.lower() and p != os.path.abspath(__file__):
            errs.append('%s names a picture file' % os.path.relpath(p, ROOT))
    for e in errs:
        print(e)
    bad = ids(True) if rows else 1
    ne = sum(1 for r in rows if r['kind'] == 'effect')
    print('mega5 fx: %d effects %d..%d, %d missiles in place, %s' % (
        ne, FIRST, FIRST + ne - 1, len(rows) - ne, 'OK' if not errs and not bad else 'PROBLEMS'))
    return 1 if errs or bad else 0


def live(dat_path, spr_path, pending_ok=None):
    """the pair holds each effect and missile at its id: size, phases, durations and the pixels of the sums. A pair without
    them (effects up to NEED_EFFECTS or fewer) is pending while client_pair.PAIR_ASSETS < PAIR: then its missiles 2, 3, 14
    must be their pair 121 form"""
    from datspr import Dat, Spr
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    dat = Dat(dat_path)
    spr = Spr(spr_path)
    rows = read_spec()
    ne = sum(1 for r in rows if r['kind'] == 'effect')
    if len(dat.effects) < FIRST and pending_ok:
        errs = old_errors(dat, spr)
        for e in errs:
            print(e)
        print('mega5 fx live: pending (pair %d, windows-assets is older): the pair ends at effect %d; the missiles %s %s' % (
            PAIR, len(dat.effects), ' '.join(sorted(STOCK, key=int)), 'are their pair 121 form' if not errs else 'DIFFER'))
        return 1 if errs else 0
    sums = read_sums()
    errs = []
    if len(dat.effects) < FIRST + ne - 1:
        errs.append('the pair has %d effects' % len(dat.effects))
    for r in rows if not errs else []:
        mis = r['kind'] == 'missile'
        t = (dat.missiles if mis else dat.effects)[int(r['id']) - 1]
        ph, w, h = int(r['phases']), int(r['w']), int(r['h'])
        if (t.w, t.h, t.phases) != (w, h, ph):
            errs.append('%s: size or phases differ at %s' % (r['name'], r['id']))
            continue
        if t.anim and list(t.anim[3][0::2]) != durations(r):
            errs.append('%s: durations differ' % r['name'])
        if S.digest(strip_of(t, spr, mis)) != sums.get(r['name']):
            errs.append('%s: pixels differ from the sum' % r['name'])
    for e in errs:
        print(e)
    print('mega5 fx live: %d effects at %d..%d, missiles %s in place, %s' % (
        ne, FIRST, FIRST + ne - 1, ' '.join(r['id'] for r in rows if r['kind'] == 'missile'),
        'OK' if not errs else '%d problem(s)' % len(errs)))
    return 1 if errs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['table', 'old', 'build', 'check', 'ids', 'live'])
    ap.add_argument('rest', nargs='*')
    ap.add_argument('--src', action='append', default=[])
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'table':
        if not a.src:
            sys.exit('table --src DIR [--src DIR ...] [--write]')
        return table(a.src, a.write)
    if a.cmd == 'old':
        if len(a.rest) != 2:
            sys.exit('old DAT SPR [--write]')
        return old(a.rest[0], a.rest[1], a.write)
    if a.cmd == 'build':
        if not a.src or len(a.rest) != 3:
            sys.exit('build DAT SPR OUT_DIR --src DIR [--src DIR ...]')
        return build(a.rest[0], a.rest[1], a.rest[2], a.src)
    if a.cmd == 'ids':
        return ids(a.check)
    if a.cmd == 'live':
        if len(a.rest) != 2:
            sys.exit('live DAT SPR')
        return live(*a.rest)
    return check()


if __name__ == '__main__':
    sys.exit(main())
