#!/usr/bin/env python3
"""Seventeen fire, blast and lightning effects of two purchased effect packs appended to pair 112 (O914; client pair 113).

    python3 -I gen_fire_fx.py build DAT SPR OUT_DIR --src FIRE_DIR BLAST_DIR            # pair 112 -> OUT_DIR (Tibia.dat,
                                                          # Tibia.spr; the cut strips live in a temp folder only)
    python3 -I gen_fire_fx.py build DAT SPR OUT_DIR --src FIRE_DIR BLAST_DIR --write    # also writes the table and the sums
    python3 -I gen_fire_fx.py check          # CI, no art, no pair: table rules, sums, ids file, tags, HD rows agree
    python3 -I gen_fire_fx.py ids [--check]  # server/data/lib/chaos_fire_fx_ids.lua, the tags of
                                             # server/data/spells/spell_fx_elements.csv, the keep rows of art_import/hd_fx_map.csv
    python3 -I gen_fire_fx.py live DAT SPR   # the pair holds every effect at its id, pixel for pixel (pending while
                                             # client_pair.PAIR_ASSETS < 113)
    python3 -I gen_fire_fx.py preview OUT.mp4 --dat D --spr S   # every effect at game size over a body on a pair floor
                                             # (ffmpeg; never committed)

Owner 2026-12-07 (O914): two purchased effect packs of one vendor (docs/CREDITS.md names them; this file does not): a fire
magic pack and an explosion pack. The licence allows commercial game use and edits; it forbids passing the source files on,
shipping them so a player can save the art, and any AI use. So no picture is in the repository: committed are this script, the
table art_import/fire_fx.csv (one row per effect: our name, src = 12 hex of the sha256 of each frame file in order, the cut)
and art_import/fire_fx.sums (the digest of every built strip). The frames are read by this local script only; nothing is sent
to any service or fed to a style or rule learner. The shipped client carries the art in the encrypted pair (O827, O904).

Picks (PICKS): from the fire pack the fire pillar, the fire shield ring, the fire flower burst, the magma geyser, the lava
puddle, the small fire, the fire hurricane and the phoenix; from the explosion pack the plain and the two-colour explosion, the
gas burst and gas ring (poison), the blue ring and blue oval (energy), the ring blast, the nuclear blast (a boss burst) and the
lightning strike from the sky (its start, cycle and end frames). Not taken: the fireball (one heading only), the lava drop, the
fire loops and the smoke of the explosion pack (pair 111 has smoke), the icons.

The cut (the house rules of gen_magic_fx.py, O908, and gen_smoke_fx.py, O911):
  scale     1: the pack's pixels as drawn (the small fire); 2: halved to tile scale, a premultiplied 2 x 2 mean (the packs
            draw these at about twice our size; every explosion is halved)
  alpha     0 / 144 / 255 (a halved edge keeps one glow level), lone pixels removed (anim_fixes.isolated_px)
  colour    the O887 colour map (craft_fix.tone: darks cool, lights warm, saturated colours kept)
  frames    in the pack's order, MS ms each (the packs give no timing); empty frames dropped; the last frames of a fade that
            break up into a dither mesh are cut (TAIL, at most MAX_TAIL); a one-shot whose last frame still holds more than
            END_SHARE of its peak art gets a blank last phase (it ends empty); a loop closes (the jump back to frame 0 at most
            LOOP_RATIO x the mean step)
  place     centre: the art's alpha centre of all frames on the tile middle (16, 16); ground: the art's foot (the
            alpha-weighted centroid of the lowest GROUND_MASS of its mass, all frames summed: the base it rises from) on
            FEET, the standing point of a body on the target tile (O585: x 16.5, y 20 after the outfit's displacement;
            effects carry none); floor: the alpha centre on FEET (a flat thing spread under the feet). The client draws an
            effect with its bottom-right tile on the tile it is sent to, so the canvas follows the art round the target
            tile, at most MAX_TILES x MAX_TILES tiles; the art is never moved off its point to fit. dx, dy is the send
            offset; `ids` also writes it as a row of pair_fixes/fx_send_offsets_extra.csv (gated at PAIR) and
            server/data/lib/chaos_fx_send_offsets.lua, so every send of the id at a target tile, a plain one included,
            draws on that tile (owner fix 2026-12-07: a plain send drew the lava puddle a tile and the boss blast two
            tiles left of the player; the ground rule had put the base on y 30, 10 px under the feet; two wide blasts
            were nudged sideways off the body)
  out       a dither mesh left after the tail cut, art cut by the pack frame (EDGE_RUN px on its border; the bottom row of
            a ground effect is its floor line and not counted; a pick marked `tight` fills its pack frame by design: the
            fire pillar)
The craft bar of an effect (craft_check kind `effect`) is printed by `build`; it is a hint, not a gate.

Input pair: pair 112 only (dat md5 IN_MD5, 9,291 effects, 363 missiles). New effects 9292.. dense, in table order; no missile.
Needs numpy and Pillow (the fx venv of CI). Deterministic.
"""
import argparse
import csv
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'fire_fx.csv')
SUMS = os.path.join(ART, 'fire_fx.sums')
HD_MAP = os.path.join(ART, 'hd_fx_map.csv')
LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_fire_fx_ids.lua')
TAGS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')
EXTRA = os.path.join(HERE, 'pair_fixes', 'fx_send_offsets_extra.csv')     # the send offsets of every Position:sendMagicEffect
OFFSETS = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_fx_send_offsets.lua')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

IN_MD5 = '614f75ce28a5aea32d5d8fdd8db8a6a0'     # the dat md5 of pair 112 (O912)
NEED_EFFECTS, NEED_MISSILES = 9291, 363
FIRST = NEED_EFFECTS + 1
PAIR = 113                                      # client_pair.PAIR_FIRE_LOOT
PREFIX = 'fb_'
MS = 100
LO, HI, GLOW = 0.22, 0.6, 144
END_SHARE = 0.3
MAX_TAIL = 6
LOOP_RATIO = 2.5
MESH_PX = 100
EDGE_RUN = 8
MAX_TILES = 5
FEET = (16.5, 20.0)                             # the stock body's standing point on its tile (gen_outfit_centre.TARGET, O585)
GROUND_MASS = 0.12                              # the art's foot: the lowest band of this share of its mass (as a body's feet)
FEET_TOL = 2                                    # px: `live` holds every ground or floor effect's foot this close to body 128's
PLACES = ('centre', 'ground', 'floor')
PACKS = ('fire', 'blast')
TAGS_ALL = ('fire', 'ice', 'energy', 'earth', 'holy', 'death', 'physical', 'any')
HD_REASON = 'O914: a fire or blast pack effect keeps its pixel art'


def _seq(stem, n, first=1):
    return ['%s%d' % (stem, i) for i in range(first, n + 1)]


# (name, pack folder as PACK:Folder, frame files in order, loop, place, element tag, scale, tight, what it is for)
PICKS = [
    ('fb_fire_pillar', 'fire:Fire_pillar', _seq('fire_pillar_', 8), 0, 'ground', 'fire', 2, 1,
     'a pillar of fire that roars up from the floor'),
    ('fb_fire_shield', 'fire:Fire_shield', _seq('fire_shield_', 8), 1, 'centre', 'fire', 2, 0,
     'a ring of fire that circles the target'),
    ('fb_fire_flower', 'fire:Fire_flower', _seq('fire_flower_', 11), 0, 'centre', 'fire', 2, 0,
     'a burst of fire that opens like a flower'),
    ('fb_magma_geyser', 'fire:Magma_geyser', _seq('magma_geyser_', 11), 0, 'ground', 'fire', 2, 0,
     'a geyser of magma that bursts from the floor'),
    ('fb_lava_puddle', 'fire:Lava_paddle', _seq('lava_padlle_', 10), 0, 'floor', 'fire', 2, 0,
     'a puddle of lava that spreads and cools'),
    ('fb_small_fire', 'fire:Small_fire', _seq('phoenix_', 6), 1, 'ground', 'fire', 1, 0,
     'a small fire that keeps burning'),
    ('fb_fire_hurricane', 'fire:Fire_hurracane', _seq('Fire_hurracane', 14), 0, 'ground', 'fire', 2, 0,
     'a whirl of fire that sweeps up and scatters'),
    ('fb_phoenix', 'fire:Phoenix', _seq('phoenix_', 16), 0, 'centre', 'fire', 2, 0,
     'a flame that spreads its wings as a phoenix and burns away'),
    ('fb_explosion', 'blast:Explosion', _seq('Explosion', 10), 0, 'centre', 'fire', 2, 0,
     'a burst of fire and smoke'),
    ('fb_explosion_dual', 'blast:Explosion_two_colors', _seq('Explosion_two_colors', 10), 0, 'centre', 'physical', 2, 0,
     'a blast of two colours, for a heavy blow'),
    ('fb_poison_burst', 'blast:Explosion_gas', _seq('Explosion_gas', 10), 0, 'centre', 'earth', 2, 0,
     'a cloud of poison gas that bursts'),
    ('fb_poison_ring', 'blast:Explosion_gas_circle', _seq('Explosion_gas_circle', 10), 0, 'centre', 'earth', 2, 0,
     'a ring of poison gas that bursts outward'),
    ('fb_energy_ring', 'blast:Explosion_blue_circle', _seq('Explosion_blue_circle', 10), 0, 'centre', 'energy', 2, 0,
     'a ring of energy that bursts outward'),
    ('fb_energy_burst', 'blast:Explosion_blue_oval', _seq('Explosion_blue_oval', 10), 0, 'centre', 'energy', 2, 0,
     'a wide burst of energy'),
    ('fb_ring_blast', 'blast:Circle_explosion', _seq('Circle_explosion', 10), 0, 'centre', 'fire', 2, 0,
     'a blast that opens into a burning ring'),
    ('fb_boss_blast', 'blast:Nuclear_explosion', _seq('Nuclear_explosion', 10), 0, 'ground', 'fire', 2, 0,
     'a huge blast that rises as a cloud, for a boss'),
    ('fb_sky_strike', 'blast:Lightning', _seq('Lightning_beginning', 5) + _seq('Lightning_cycle', 6) + _seq('Lightning_end', 3),
     0, 'ground', 'energy', 2, 1, 'a bolt that strikes from the sky'),
]
FIELDS = ['kind', 'id', 'name', 'folder', 'frames', 'src', 'loop', 'place', 'scale', 'w', 'h', 'phases', 'ms', 'dx', 'dy',
          'mx', 'my', 'tag', 'lone', 'tail', 'craft', 'note']
STATIC = ['name', 'folder', 'loop', 'place', 'tag', 'scale', 'note']


# ----------------------------------------------------------------------------------------------------- the art
def sha12(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def halve(f):
    """a 2 x 2 premultiplied mean (odd sizes padded with clear pixels); the alpha stays a mean, quant() cuts it"""
    import numpy as np
    h, w = f.shape[:2]
    p = np.zeros((h + h % 2, w + w % 2, 4), np.float64)
    p[:h, :w] = f
    a = p[:, :, 3:4] / 255.0
    pre = np.concatenate([p[:, :, :3] * a, a], 2)
    s = (pre[0::2, 0::2] + pre[1::2, 0::2] + pre[0::2, 1::2] + pre[1::2, 1::2]) / 4.0
    al = s[:, :, 3:4]
    rgb = np.where(al > 0, s[:, :, :3] / np.maximum(al, 1e-9), 0)
    return np.clip(np.rint(np.concatenate([rgb, al * 255.0], 2)), 0, 255).astype(np.uint8)


def quant(f):
    import numpy as np
    out = f.copy()
    a = f[..., 3].astype(np.int32)
    out[..., 3] = np.where(a >= int(round(HI * 255)), 255, np.where(a >= int(round(LO * 255)), GLOW, 0)).astype(np.uint8)
    out[out[..., 3] == 0] = 0
    return out


def clean(f, scale=1):
    """-> (frame, lone pixels removed): halved when scale is 2, the alpha levels, the lone pixels, the colour map"""
    import anim_fixes as AF
    import craft_fix as F
    q = quant(halve(f) if scale == 2 else f)
    iso = AF.isolated_px(q)
    n = int(iso.sum())
    if n:
        q[iso] = 0
    return F.tone(q), n


def find_frames(srcs):
    """{pack:folder/stem: path} of the PNG files under each source dir (FIRE_DIR is pack `fire`, BLAST_DIR `blast`)"""
    out = {}
    for pack, src in zip(PACKS, srcs):
        for base, _dirs, files in os.walk(src):
            for f in sorted(files):
                if f.lower().endswith('.png'):
                    out.setdefault(pack + ':' + os.path.basename(base) + '/' + f[:-4], os.path.join(base, f))
    return out


def edge_run(f, ground=False):
    """the longest run of art on the frame's border (the bottom row left out for art that stands on the floor: the pack
    draws its ground line there)"""
    import numpy as np
    a = f[..., 3] > 0
    best = 0
    for line in ((a[0, :], a[:, 0], a[:, -1]) if ground else (a[0, :], a[-1, :], a[:, 0], a[:, -1])):
        if line.any():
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


def centre(frames):
    """(x, y): the alpha centre of all frames summed, in frame pixels"""
    import numpy as np
    w = sum(f[..., 3].astype(np.float64) for f in frames)
    ys, xs = np.nonzero(w)
    return float((w[ys, xs] * (xs + 0.5)).sum() / w[ys, xs].sum()), float((w[ys, xs] * (ys + 0.5)).sum() / w[ys, xs].sum())


def foot(frames):
    """(x, y): the art's foot, the alpha-weighted centroid of the lowest rows that hold GROUND_MASS of the mass of all
    frames summed (the band a body's feet are measured on, O585), in frame pixels"""
    import numpy as np
    w = sum(f[..., 3].astype(np.float64) for f in frames)
    rows = w.sum(axis=1)
    from_bottom = np.cumsum(rows[::-1]) / rows.sum()
    top = len(rows) - 1 - int(np.searchsorted(from_bottom, GROUND_MASS))
    band = w.copy()
    band[:top] = 0
    ys, xs = np.nonzero(band)
    return (float((band[ys, xs] * (xs + 0.5)).sum() / band[ys, xs].sum()),
            float((band[ys, xs] * (ys + 0.5)).sum() / band[ys, xs].sum()))


def offset(frames, place):
    """(ox, oy): where the frame's corner goes, from the target tile's corner (see `place` in the docstring)"""
    if place == 'centre':
        (x, y), (tx, ty) = centre(frames), (16, 16)
    else:
        (x, y), tx, ty = (foot(frames) if place == 'ground' else centre(frames)), FEET[0], FEET[1]
    return int(round(tx - x)), int(round(ty - y))


def build_effect(pick, paths):
    """-> (row, strip uint8) of one pick, or raises AssertionError with the reason it is out"""
    import numpy as np
    import clean_pack_dither as cpd
    import gen_pack27_fx as G
    from PIL import Image
    name, folder, files, loop, place, tag, scale, tight, note = pick
    raw = [np.asarray(Image.open(paths[folder + '/' + f]).convert('RGBA')) for f in files]
    if not tight:
        assert max(edge_run(a, place != 'centre') for a in raw) < EDGE_RUN, (name, 'clipped by the pack frame')
    fr, lone = [], 0
    for a in raw:
        c, n = clean(a, scale)
        fr.append(c)
        lone += n
    fr = [f for f in fr if f[..., 3].any()]
    assert fr, (name, 'no art')
    tail = 0
    while not loop and tail < MAX_TAIL and len(fr) > 2 and sum(int(cpd.mesh_mask(f).sum()) for f in fr) >= MESH_PX:
        fr.pop()
        tail += 1
    assert sum(int(cpd.mesh_mask(f).sum()) for f in fr) < MESH_PX, (name, 'mesh')
    if loop and len(fr) >= 4:
        assert loop_ratio(fr) <= LOOP_RATIO, (name, 'the loop does not close')
    ox, oy = offset(fr, place)
    left, top, right, bottom = G.bbox_tiles(fr, (0, 0), (ox, oy))
    w, h = left + 1 + right, top + 1 + bottom
    assert w <= MAX_TILES and h <= MAX_TILES, (name, 'too big', w, h)
    placed = [G.place(f, (0, 0), (ox, oy), left, top, w, h, name) for f in fr]
    peak = max(int((f[..., 3] > 0).sum()) for f in fr)
    if not loop and (fr[-1][..., 3] > 0).sum() > END_SHARE * peak:
        placed.append(np.zeros_like(placed[0]))
    strip = np.concatenate(placed, axis=1)
    import craft_fix as F
    off = F.rows_off(placed, 'effect', ms=MS)
    row = dict(kind='effect', name=name, folder=folder, frames=len(files),
               src=' '.join(sha12(paths[folder + '/' + f]) for f in files), loop=loop, place=place, scale=scale, w=w, h=h,
               phases=len(placed), ms=MS, dx=right, dy=bottom, mx=ox, my=oy, tag=tag, lone=lone, tail=tail,
               craft=' '.join(m for m, *_ in off), note=note)
    return row, strip


def digest(strip):
    import numpy as np
    return hashlib.sha256(np.ascontiguousarray(strip).tobytes() + repr(strip.shape).encode()).hexdigest()


def build_rows(src):
    paths = find_frames(src)
    src = ' '.join(src)
    out = []
    for i, p in enumerate(PICKS):
        miss = [f for f in p[2] if p[1] + '/' + f not in paths]
        if miss:
            sys.exit('%s: frames %s not found under %s' % (p[0], ', '.join(miss[:3]), src))
        try:
            row, strip = build_effect(p, paths)
        except AssertionError as e:
            sys.exit('refused: %s' % ' '.join(str(x) for x in e.args[0]) if e.args and isinstance(e.args[0], tuple) else
                     'refused: %s' % e)
        row['id'] = FIRST + i
        out.append((row, strip))
    return out


# ----------------------------------------------------------------------------------------------------- table
def spec_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n')
    w.writeheader()
    w.writerows([{k: r[k] for k in FIELDS} for r in rows])
    n = len(rows)
    w.writerow(dict(kind='total', id=n, name='effects_%d_%d' % (FIRST, FIRST + n - 1)))
    return buf.getvalue()


def sums_text(pairs):
    return ''.join('%s  %s\n' % (digest(s), r['name']) for r, s in pairs)


def read_spec(path=None):
    with open(path or SPEC, newline='', encoding='utf-8') as fh:
        return [r for r in csv.DictReader(fh) if r['kind'] == 'effect']


def read_total(path=None):
    with open(path or SPEC, newline='', encoding='utf-8') as fh:
        return [int(r['id']) for r in csv.DictReader(fh) if r['kind'] == 'total']


def read_sums(path=None):
    return dict(l.strip().split('  ', 1)[::-1] for l in open(path or SUMS) if l.strip())


def table_errors(rows):
    errs = []
    if [int(r['id']) for r in rows] != list(range(FIRST, FIRST + len(rows))):
        errs.append('effect ids are not %d.. in order' % FIRST)
    want = [[str(x) for x in (p[0], p[1], p[3], p[4], p[5], p[6], p[8])] for p in PICKS]
    if [[r[k] for k in STATIC] for r in rows] != want:
        errs.append('the table does not list the picks of the script in order')
    for r in rows:
        srcs = r['src'].split()
        if len(srcs) != int(r['frames']) or any(not re.fullmatch(r'[0-9a-f]{12}', s) for s in srcs):
            errs.append('%s: src is one 12 hex digest a frame file' % r['name'])
        w, h, dx, dy, ph, ms = (int(r[k]) for k in ('w', 'h', 'dx', 'dy', 'phases', 'ms'))
        if not (1 <= w <= MAX_TILES and 1 <= h <= MAX_TILES and 0 <= dx < w and 0 <= dy < h):
            errs.append('%s: size or offset' % r['name'])
        if ms != MS or not 1 <= ph <= int(r['frames']) + 1 or (r['loop'] == '1' and ph > int(r['frames'])):
            errs.append('%s: phases or ms' % r['name'])
        if r['scale'] not in ('1', '2'):
            errs.append('%s: scale is 1 or 2' % r['name'])
        if r['place'] not in PLACES or r['tag'] not in TAGS_ALL or not r['name'].startswith(PREFIX):
            errs.append('%s: place, tag or name' % r['name'])
        if not 0 <= int(r['tail']) <= MAX_TAIL or (r['loop'] == '1' and r['tail'] != '0'):
            errs.append('%s: tail' % r['name'])
    return errs


def dat_md5(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def import_spec(path, strips, pairs):
    from PIL import Image
    import numpy as np
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua', 'blank'])
        for r, s in pairs:
            f = os.path.join(strips, r['name'] + '.png')
            Image.fromarray(np.ascontiguousarray(s)).save(f, optimize=False)
            w.writerow(['', 'effect', r['name'], f, r['w'], r['h'], r['phases'], r['ms'], r['dx'], r['dy'], r['folder'],
                        'soft', '', '', ''])


def build(dat, spr, out, src, write):
    from datspr import Dat
    d = Dat(dat)
    if dat_md5(dat) != IN_MD5 or len(d.effects) != NEED_EFFECTS or len(d.missiles) != NEED_MISSILES:
        sys.exit('refused: the input pair is not pair 112 (dat md5 %s, %d effects, %d missiles; this step needs md5 %s with %d '
                 'effects and %d missiles)' % (dat_md5(dat), len(d.effects), len(d.missiles), IN_MD5, NEED_EFFECTS,
                                               NEED_MISSILES))
    del d
    pairs = build_rows(src)
    rows = [r for r, _ in pairs]
    errs = table_errors([{k: str(v) for k, v in r.items()} for r in rows])
    if errs:
        sys.exit('\n'.join(errs))
    for r in rows:
        print('  %-20s %d %dx%d %2d phases  craft rows off: %s' % (r['name'], r['id'], r['w'], r['h'], r['phases'],
                                                                   r['craft'] or 'none'))
    texts = {SPEC: spec_text(rows), SUMS: sums_text(pairs)}
    if write:
        for p, t in texts.items():
            open(p, 'w', newline='', encoding='utf-8').write(t)
            print('wrote', os.path.relpath(p, ROOT))
    else:
        bad = [p for p, t in texts.items() if not os.path.exists(p) or open(p, newline='', encoding='utf-8').read() != t]
        if bad:
            sys.exit('the frames do not give the committed %s (run with --write after a wanted change)' % ', '.join(
                os.path.relpath(p, ROOT) for p in bad))
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as strips:                          # the cut art never stays on disk
        spec = os.path.join(strips, 'import.csv')
        import_spec(spec, strips, pairs)
        cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat, '--ours-spr', spr, '--out-dir',
               out, '--spec', spec, '--expect-first-effect', str(FIRST), '--keep-donor-names', '--wide-missiles']
        if subprocess.run(cmd).returncode:
            sys.exit('import_fx_art.py failed')
    for f in ('chaos_vfx_art.lua', 'vfx_art_catalog.csv'):                # this step's ids come from the table
        p = os.path.join(out, f)
        if os.path.exists(p):
            os.remove(p)
    return live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), pending_ok=False)


# ----------------------------------------------------------------------------------------------------- server files
def total_ms(r):
    return int(r['ms']) * int(r['phases'])


def lua_text(rows):
    n = len(rows)
    L = ['-- GENERATED by client/tools/sprites/gen_fire_fx.py from art_import/fire_fx.csv (O914). Do not edit by hand.',
         '-- Fire, blast and lightning effects of two purchased packs (docs/CREDITS.md), drawn by client pair %d: %d effects at the ids %d..%d.' % (
             PAIR, n, FIRST, FIRST + n - 1),
         '-- dx, dy: the send offset (the bottom-right tile of the art is the target tile + dx, dy), also a row of',
         '-- data/lib/chaos_fx_send_offsets.lua, which adds it to every send of the id; ms: the whole play (one',
         '-- loop for a loop); el: the element tag; loop: it plays as long as it is sent again. Sent only through',
         '-- data/lib/chaos_fire_fx.lua, which sends nothing while config.lua chaosClientPair is below %d.' % PAIR,
         'ChaosFireFxIds = {',
         '\tpair = %d, first = %d, count = %d,' % (PAIR, FIRST, n),
         '\teffects = {']
    for r in rows:
        L.append('\t\t%s = {id = %s, dx = %s, dy = %s, ms = %d, el = "%s", loop = %s},  -- %s' % (
            r['name'], r['id'], r['dx'], r['dy'], total_ms(r), r['tag'], 'true' if r['loop'] == '1' else 'false', r['note']))
    L += ['\t},', '}']
    return '\n'.join(L) + '\n'


def tags_text(rows):
    with open(TAGS, encoding='utf-8', newline='') as fh:
        keep = [l for l in fh.read().splitlines() if not (l.split(',')[1:2] and l.split(',')[1].startswith(PREFIX))]
    mine = ['%s,%s,%s' % (r['id'], r['name'], r['tag']) for r in rows]
    return '\n'.join(keep[:1] + sorted(keep[1:] + mine, key=lambda l: int(l.split(',')[0]))) + '\n'


def hd_text(rows):
    with open(HD_MAP, encoding='utf-8', newline='') as fh:
        lines = fh.read().splitlines()
    head, body = lines[0], [l for l in lines[1:] if not l.split(',')[8:9] == [HD_REASON]]
    mine = ['effect,%s,keep,%d,%d,0,0,normal,%s,%s/%s %sx%spx %sf' % (
        r['id'], max(1, min(8, max(int(r['w']), int(r['h'])))), total_ms(r), HD_REASON, r['tag'], r['place'],
        int(r['w']) * 32, int(r['h']) * 32, r['phases']) for r in rows]
    order = {'effect': 0, 'missile': 1}
    allr = body + mine
    allr.sort(key=lambda l: (order[l.split(',')[0]], int(l.split(',')[1])))
    return '\n'.join([head] + allr) + '\n'


def extra_rows(rows):
    """[[id, dx, dy, pair_from, reason]] of the send offset rows of these effects (O736 table, gated at PAIR): any send of
    the id at a target tile, a script's or the engine's, goes out at target + dx, dy, so the art stands on the target"""
    out = []
    for r in rows:
        if (int(r['dx']), int(r['dy'])) == (0, 0):
            continue
        where = {'centre': "centre on its middle", 'ground': "foot on the body's feet", 'floor': "centre on the body's feet"}
        pt = FEET if r['place'] != 'centre' else (16, 16)
        out.append([r['id'], r['dx'], r['dy'], str(PAIR), 'O914 %s (%sx%s, pair %d, gen_fire_fx.py, place %s): the client draws '
                    'the bottom-right tile on the tile it is sent to; +%s,+%s tile puts the art\'s %s on the target tile '
                    '(x %.1f, y %.1f px)' % (r['name'], r['w'], r['h'], PAIR, r['place'], r['dx'], r['dy'], where[r['place']],
                                             pt[0], pt[1])])
    return out


def extra_text(rows):
    """pair_fixes/fx_send_offsets_extra.csv with the rows of these effects put in, the others kept"""
    have = list(csv.reader(io.StringIO(open(EXTRA, encoding='utf-8', newline='').read())))
    keep = [r for r in have[1:] if not FIRST <= int(r[0]) < FIRST + len(rows)]
    o = io.StringIO()
    w = csv.writer(o, lineterminator='\n')
    w.writerow(have[0])
    w.writerows(sorted(keep + extra_rows(rows), key=lambda r: int(r[0])))
    return o.getvalue()


def offsets_text(extra_csv):
    """server/data/lib/chaos_fx_send_offsets.lua from the pack36 rows and this extra table (gen_fx_send_offsets.py)"""
    import gen_fx_send_offsets as SO
    with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8', newline='') as f:
        f.write(extra_csv)
    try:
        return SO.render(SO.offsets(), SO.extra(f.name))
    finally:
        os.unlink(f.name)


def ids(check, rows=None):
    rows = read_spec() if rows is None else rows
    ex = extra_text(rows)
    want = {LUA: lua_text(rows), TAGS: tags_text(rows), HD_MAP: hd_text(rows), EXTRA: ex, OFFSETS: offsets_text(ex)}
    if check:
        bad = 0
        for p, text in want.items():
            have = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else None
            print(os.path.relpath(p, ROOT) + (': up to date' if have == text else ': OUT OF DATE (run gen_fire_fx.py ids)'))
            bad += have != text
        return 1 if bad else 0
    for p, text in want.items():
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
        print('wrote', os.path.relpath(p, ROOT))
    return 0


# the vendor's name and the pack's title, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ('craft' + 'pix', 'fire' + ' magic effects', 'fire' + ' magic sprite', 'explosion' + ' sprite', 'explosion' + ' effects pixel')


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS)


def check():
    rows = read_spec() if os.path.exists(SPEC) else []
    errs = table_errors(rows)
    if not rows or read_total() != [len(rows)]:
        errs.append('fire_fx.csv: no rows, or the total row does not record the %d effects' % len(rows))
    sums = [l.split('  ', 1)[1].strip() for l in open(SUMS) if l.strip()] if os.path.exists(SUMS) else []
    if sums != [r['name'] for r in rows]:
        errs.append('fire_fx.sums does not list the table names in order')
    for p in (SPEC, SUMS, LUA, os.path.abspath(__file__)):
        text = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
        if names_pack(text):
            errs.append('%s names the pack' % os.path.relpath(p, ROOT))
        if '.png' in text.lower() and p != os.path.abspath(__file__):
            errs.append('%s names a picture file' % os.path.relpath(p, ROOT))
    for e in errs:
        print(e)
    bad = ids(True) if rows else 1
    print('fire fx: %d effects %d..%d, %s' % (len(rows), FIRST, FIRST + len(rows) - 1, 'OK' if not errs and not bad else 'PROBLEMS'))
    return 1 if errs or bad else 0


def render(t, spr, ph):
    import numpy as np
    from import_vfx import render_back
    back = render_back(t, spr, 1)
    strip = np.concatenate([back[(f, 0, 0, 0)] for f in range(ph)], axis=1).copy()
    strip[strip[..., 3] == 0] = 0
    return strip


def displacement(t):
    """(x, y) of a thing's dat displacement, signed (none: 0, 0)"""
    d = t.flags.get('displacement') or (0, 0)
    return tuple(v - 65536 if v >= 32768 else v for v in d)


def origin(t, r):
    """(x, y) of the effect canvas's top-left pixel from the target tile's top-left, as the client draws it: the bottom-right
    tile on the tile it is sent to (target + dx, dy), the dat displacement taken off"""
    ddx, ddy = displacement(t)
    return (int(r['dx']) + 1 - t.w) * 32 - ddx, (int(r['dy']) + 1 - t.h) * 32 - ddy


def body_feet(dat, spr, look=128):
    """(x, y) of a body's standing point on its tile facing south, its displacement applied (gen_outfit_centre, O585)"""
    import gen_outfit_centre as OC
    return OC.direction_feet(dat.outfits[look - 1], spr)[2]


def feet_points(dat, spr, rows, feet):
    """[(name, place, (x, y) of the art's foot (ground) or centre (floor) on the target tile, error px)] of every ground and
    floor effect, drawn as the client draws it next to a body whose standing point is `feet`"""
    out = []
    for r in rows:
        if r['place'] == 'centre':
            continue
        t = dat.effects[int(r['id']) - 1]
        W = t.w * 32
        strip = render(t, spr, int(r['phases']))
        fr = [strip[:, i * W:(i + 1) * W] for i in range(int(r['phases']))]
        fr = [f for f in fr if f[..., 3].any()]
        x, y = foot(fr) if r['place'] == 'ground' else centre(fr)
        ox, oy = origin(t, r)
        p = (x + ox, y + oy)
        out.append((r['name'], r['place'], p, max(abs(p[0] - feet[0]), abs(p[1] - feet[1]))))
    return out


def live(dat_path, spr_path, pending_ok=None, feet=None):
    """the pair holds each effect at its id: size, phases, durations and the pixels of the sums. A pair that ends at effect
    9291 is pending while client_pair.PAIR_ASSETS < PAIR"""
    from datspr import Dat, Spr
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    dat = Dat(dat_path)
    rows = read_spec()
    n = len(rows)
    if len(dat.effects) == NEED_EFFECTS and pending_ok:
        print('fire fx live: pending (pair %d, the pair ends at effect %d)' % (PAIR, NEED_EFFECTS))
        return 0
    spr = Spr(spr_path)
    sums = read_sums()
    errs = []
    if len(dat.effects) < FIRST + n - 1:
        errs.append('the pair has %d effects' % len(dat.effects))
    for r in rows if not errs else []:
        t = dat.effects[int(r['id']) - 1]
        ph, w, h = int(r['phases']), int(r['w']), int(r['h'])
        if (t.w, t.h, t.phases) != (w, h, ph):
            errs.append('%s: size or phases differ at %s' % (r['name'], r['id']))
            continue
        if ph > 1 and (t.anim is None or set(t.anim[3]) != {int(r['ms'])}):
            errs.append('%s: durations differ' % r['name'])
        if digest(render(t, spr, ph)) != sums.get(r['name']):
            errs.append('%s: pixels differ from the sum' % r['name'])
    if not errs:
        if feet is None:
            feet = body_feet(dat, spr) if len(dat.outfits) >= OUTFIT else FEET
        for name, place, p, err in feet_points(dat, spr, rows, feet):
            if err > FEET_TOL:
                errs.append('%s: its %s stands at %.1f, %.1f, %.1f px off the body\'s feet %.1f, %.1f' % (
                    name, 'foot' if place == 'ground' else 'centre', p[0], p[1], err, feet[0], feet[1]))
    for e in errs:
        print(e)
    print('fire fx live: %d effects at %d..%d, %s' % (n, FIRST, FIRST + n - 1, 'OK' if not errs else '%d problem(s)' % len(errs)))
    return 1 if errs else 0


# ----------------------------------------------------------------------------------------------------- preview
FLOOR = 4526                                    # a grass ground of the base pair (preview only)
OUTFIT = 128                                    # a stock body standing on the target tile (preview, live feet check)


def preview(out, dat_path, spr_path, scale=2, seconds=6):
    """an MP4: each effect at game size (scaled `scale` x, nearest) playing on a 7 x 7 pair floor, a body on the target tile,
    the name below; then all of them at once (never committed)"""
    import numpy as np
    from PIL import Image, ImageDraw
    from datspr import Dat, Spr
    dat, spr = Dat(dat_path), Spr(spr_path)
    rows = read_spec()
    from import_vfx import render_back
    floor = render_back(dat.items[FLOOR - 100], spr, 1)[(0, 0, 0, 0)]
    body = None
    try:
        body = render_back(dat.outfits[OUTFIT - 1], spr, 1).get((0, 2, 0, 0))
    except Exception:
        body = None
    looks = []
    for r in rows:
        t = dat.effects[int(r['id']) - 1]
        looks.append((r, [render(t, spr, 1 + f)[:, f * int(r['w']) * 32:] for f in range(int(r['phases']))]))
    G = 7
    base = np.zeros((G * 32, G * 32, 4), np.uint8)
    for y in range(G):
        for x in range(G):
            base[y * 32:(y + 1) * 32, x * 32:(x + 1) * 32] = floor
    tgt = (3, 3)

    def scene(items, now):
        img = Image.fromarray(base.copy(), 'RGBA')
        if body is not None:
            b = Image.fromarray(body, 'RGBA')
            bx, by = displacement(dat.outfits[OUTFIT - 1])
            img.alpha_composite(b, (tgt[0] * 32 + 32 - b.width - bx, tgt[1] * 32 + 32 - b.height - by))
        for r, fr in items:
            ph = (now // int(r['ms'])) % len(fr) if r['loop'] == '1' else min(len(fr) - 1, now // int(r['ms']))
            f = Image.fromarray(np.ascontiguousarray(fr[ph]), 'RGBA')
            ox, oy = origin(dat.effects[int(r['id']) - 1], r)
            x, y = tgt[0] * 32 + ox, tgt[1] * 32 + oy
            img.alpha_composite(f, (x, y)) if x >= 0 and y >= 0 else img.paste(f, (x, y), f)
        return img.resize((G * 32 * scale, G * 32 * scale), Image.NEAREST)

    tick = 50
    with tempfile.TemporaryDirectory() as tmp:
        k = 0
        W, H = 1280, 720
        for r, fr in looks:
            span = max(1500, int(r['ms']) * len(fr) + 500) if r['loop'] != '1' else 2000
            for now in range(0, span, tick):
                img = Image.new('RGB', (W, H), (16, 14, 18))
                sc = scene([(r, fr)], now)
                img.paste(sc, ((W - sc.width) // 2, 40))
                d = ImageDraw.Draw(img)
                d.text((20, 12), 'pair %d effect %s  %s  (%sx%s, %s phases, %s ms, game size x%d)' % (
                    PAIR, r['id'], r['name'], r['w'], r['h'], r['phases'], r['ms'], scale), fill=(230, 220, 200))
                d.text((20, H - 24), r['note'], fill=(200, 190, 170))
                img.save(os.path.join(tmp, 'f%05d.png' % k))
                k += 1
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(1000 // tick), '-i', os.path.join(tmp, 'f%05d.png'),
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-crf', '23', '-an', out],
                       check=True)
    print('wrote', out, os.path.getsize(out), 'bytes')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['build', 'check', 'ids', 'live', 'preview'])
    ap.add_argument('rest', nargs='*')
    ap.add_argument('--src', nargs=2)
    ap.add_argument('--dat')
    ap.add_argument('--spr')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'build':
        if not a.src or len(a.rest) != 3:
            sys.exit('build DAT SPR OUT_DIR --src FIRE_DIR BLAST_DIR')
        return build(a.rest[0], a.rest[1], a.rest[2], a.src, a.write)
    if a.cmd == 'ids':
        return ids(a.check)
    if a.cmd == 'live':
        if len(a.rest) != 2:
            sys.exit('live DAT SPR')
        return live(*a.rest)
    if a.cmd == 'preview':
        if len(a.rest) != 1 or not a.dat or not a.spr:
            sys.exit('preview OUT.mp4 --dat D --spr S')
        preview(a.rest[0], a.dat, a.spr)
        return 0
    return check()


if __name__ == '__main__':
    sys.exit(main())
