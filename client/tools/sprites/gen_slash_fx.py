#!/usr/bin/env python3
"""Melee slash effects of a purchased slash pack, appended after effect 8316 of pair 100 (O878; client pair 101).

    python3 -I gen_slash_fx.py build DAT SPR OUT_DIR --src DIR            # OUT_DIR gets Tibia.dat, Tibia.spr, strips/
    python3 -I gen_slash_fx.py build DAT SPR OUT_DIR --src DIR --write    # also writes the table and the sums
    python3 -I gen_slash_fx.py check          # CI, no art, no pair: table rules, sums, ids file, tags agree
    python3 -I gen_slash_fx.py ids [--check]  # server/data/lib/chaos_slash_fx_ids.lua and the tags of
                                              # server/data/spells/spell_fx_elements.csv
    python3 -I gen_slash_fx.py live DAT SPR   # the pair holds every effect at its id, pixel for pixel (pending while
                                              # client_pair.PAIR_ASSETS < 101)

Owner 2026-12-06 (O878): the purchased melee slash pack (docs/CREDITS.md names it and its author; this file does not)
becomes the hit effect of the melee auto attack, by weapon family and element (server: data/lib/chaos_slash_fx.lua,
data/scripts/chaos/melee_slash*.lua; server/README.md "Melee slashes (O878)").

The pack's licence lets us edit, resize and ship the effects inside the game files, never pass the sheets on or train a
model on them. So no picture is in the repository: committed are this script, the table art_import/slash_fx.csv (one row
per effect: our name, the school, the pack's effect number in its school, src = 12 hex of the sha256 of the combined strip
file, the cut counts, the frame times, the heading) and art_import/slash_fx.sums (the digest of every built strip). The
pack's own effect names are not written either: an effect is known by the sha256 of its name (NAMES). The sheets are read
by this local script only; nothing is sent to a web or AI service. The pack's viewer page is never opened.

The cut, every effect (the flattened "combined" strip of 128 px frames):
  halve     premultiplied 2 x 2 mean (gen_pack36_fx.halve's maths), then alpha 0 / 144 / 255: at least HI of the mean
            alpha is solid, at least LO the one glow level (docs/SPRITE_STYLE.md), under LO gone; the glow level carries
            the soft rings of the impacts
  stipple   fix_stipple.redraw stage 2 (the Bayer holes and the lattice of a halved glow); a filled pixel takes the glow
            level when most of its art sides are glow
  strays    anim_fixes.isolated_px removed
  guard     clean_pack_dither.mesh_mask after the fixes: MESH_PX or more mesh pixels over the frames is out
  frames    empty frames at the ends dropped, a frame equal to the one before merged into it (its time added: column durs);
            the pack's frame times kept
  end       a one-shot ends empty: a blank last phase when the last frame still holds more than END_SHARE of the peak art
            (the slams that end on a scorch mark)
  place     a 3 x 3 canvas, send offset (1, 1): the pack's target-feet anchor (halved) on FEET of the target tile, the
            standing point of our bodies (O585)
  headings  a slash or a thrust is 4 effects n e s w: the pack draws them striking east; north and south turn the art a
            quarter round the feet point, west mirrors it. Every other kind (spin, slam, impact, guard) is one effect
  out       OUT (named by the owner's plan) and any effect that still fails the rules after the fixes (mesh, art cut by
            the canvas, no art): a row of kind `out` with the reason, no id
Tags (spell_fx_elements.csv): by school (TAG), a stone piece of the gale school is earth.

Input pair: pair 100 only (dat md5 IN_MD5, 8,316 effects, 253 missiles). New ids 8317.. dense, in table order; no
missile. Needs numpy and Pillow (the fx venv of CI). Deterministic: the same sheets give the same strips.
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
SPEC = os.path.join(ART, 'slash_fx.csv')
SUMS = os.path.join(ART, 'slash_fx.sums')
LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_slash_fx_ids.lua')
TAGS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

NEED_EFFECTS, NEED_MISSILES = 8316, 253     # pair 100
IN_MD5 = '9c7c03cba29631fa91b636ed4c1cdf77'  # client_pair.PAIR_ASSETS_DAT_MD5 of pair 100
FIRST = NEED_EFFECTS + 1
PAIR = 101
PREFIX = 'sl_'
W = H = 3
DX = DY = 1
FEET = (16, 20)                             # the standing point of a body on its tile (gen_outfit_centre.py, O585)
LO, HI = 0.22, 0.6                          # halved mean alpha: >= HI solid, >= LO the glow level, else gone
GLOW = 144
END_SHARE = 0.15
MESH_PX = 100
MIN_PX = 24
MAX_PHASES = 32
HEADED = ('slash', 'thrust')
DIRS = ['n', 'e', 's', 'w']
SCHOOLS = ['steel', 'flame', 'blood', 'void', 'holy', 'venom', 'astral', 'gale']
TAG = {'steel': 'physical', 'flame': 'fire', 'blood': 'death', 'void': 'death', 'holy': 'holy', 'venom': 'earth',
       'astral': 'energy', 'gale': 'physical'}
TAG_ONE = {'gale_stonefang': 'earth', 'gale_quake': 'earth'}
# the pack's effects by the sha256 of their name (12 hex) -> our key (school_word)
NAMES = {
    '78099faa1014': 'steel_drawcut', '2d3e2da34c44': 'steel_cleave', 'def37556abf3': 'steel_xcut',
    '474511e096fa': 'steel_lunge', 'f4050a75db6f': 'steel_whirl', 'f4a350b45f7a': 'steel_crater',
    '3ed96f8469cd': 'steel_parry', '34148f06eb75': 'steel_bulwark',
    '45bd3482a1a6': 'flame_arc', '86ff7258049a': 'flame_upcut', '2a54b0b25083': 'flame_fissure',
    '316da80d3f57': 'flame_whirl', '74fc76ff0b9e': 'flame_flurry', 'fbe866b66985': 'flame_sweep',
    'c6015d33417a': 'flame_stomp', '0e4e16a4f48c': 'flame_burst',
    '47e2311a0aac': 'blood_rend', '00793a5997f9': 'blood_claw', 'cfffbb1e26f5': 'blood_impale',
    'f0ad35e590ad': 'blood_burst', '31eca84943cc': 'blood_spin', 'd6bbb528682f': 'blood_spikes',
    'ddc3a267074c': 'blood_reap', 'a9108f4b06e9': 'blood_drain',
    '2f1a38ecc8d0': 'void_riftcut', '04105047c9dd': 'void_claws', 'c1df4e9bd75b': 'void_cleave',
    '65ce4095ffe1': 'void_eclipse', 'e44f4446b717': 'void_pierce', 'de233b9b5d8d': 'void_eruption',
    '24de5033b53e': 'void_spin', '10ceed579abf': 'void_shatter',
    '92a2465d2214': 'holy_smite', '02d8a7f4ee08': 'holy_slash', 'd3b998f2fbd7': 'holy_cross',
    '3d61a5ee2e0b': 'holy_nova', 'b90684071070': 'holy_cleave', 'ca03d4c0cf72': 'holy_spin',
    'e8a3d67fe946': 'holy_lance', '8d9cde3e8916': 'holy_ward',
    '10b7fa6d3297': 'venom_lash', '8f38fd35b497': 'venom_briar', '1f3909509ad6': 'venom_splash',
    '70532af06032': 'venom_cyclone', '5056ec099322': 'venom_fangs', '8da6911a0423': 'venom_spores',
    '4014892ac120': 'venom_impale', '73126175bcb0': 'venom_slam',
    '4bbbc7b4d638': 'astral_slash', '926160b098af': 'astral_runes', '7a9c11295162': 'astral_starfall',
    '6af17fd8ab68': 'astral_thrust', 'a28f7bc0b4ce': 'astral_whirl', 'd229174ab1b0': 'astral_crush',
    '0f7fdf438ca5': 'astral_meteor', '01732a77a6bb': 'astral_ward',
    '86a251061ec2': 'gale_crescent', '9bbccbc8eb93': 'gale_upcut', 'd799993f290e': 'gale_stonefang',
    'ea60298faf2e': 'gale_flurry', '27b0c2e1edde': 'gale_boulder', '79384d0368d2': 'gale_dash',
    '42d250cddbce': 'gale_quake', 'd2c5123286dd': 'gale_sandward',
}
# left out by the plan (the reason goes into the table)
OUT = {'gale_dash': 'stipple'}              # a dash streak whose halved glow stays a dither after the fixes (measured)
FIELDS = ['kind', 'id', 'name', 'school', 'num', 'src', 'shape', 'dir', 'frames', 'w', 'h', 'phases', 'ms', 'durs',
          'dx', 'dy', 'cut', 'tag', 'why']


def sha12(data):
    return hashlib.sha256(data).hexdigest()[:12]


def tag_of(key):
    return TAG_ONE.get(key, TAG[key.split('_')[0]])


# ----------------------------------------------------------------------------------------------------- sources
class Src:
    def __init__(self, key, num, shape, folder, anim):
        self.key, self.num, self.shape, self.folder, self.anim = key, num, shape, folder, anim

    @property
    def school(self):
        return self.key.split('_')[0]

    def strip_path(self):
        return os.path.join(self.folder, self.anim['strips']['combined'])


def discover(srcs):
    """-> ([Src] in the pack index order, [unknown effect count]) of every pack index under the --src folders"""
    found, unknown, seen = [], 0, set()
    for s in srcs:
        for p in sorted(glob.glob(os.path.join(s, '**', 'pack-index.json'), recursive=True)):
            root = os.path.dirname(p)
            idx = json.load(open(p, encoding='utf-8'))
            per = {}
            for e in idx.get('effects', []):
                key = NAMES.get(sha12(str(e.get('name', '')).encode('utf-8')))
                if not key or key in seen:
                    unknown += 0 if key else 1
                    continue
                seen.add(key)
                folder = os.path.join(root, e['folder'])
                anim = json.load(open(os.path.join(folder, 'animation.json'), encoding='utf-8'))
                sch = key.split('_')[0]
                per[sch] = per.get(sch, 0) + 1
                found.append(Src(key, per[sch], str(e.get('kind', '')), folder, anim))
    return found, unknown


def load(src):
    """-> (frames 128 px RGBA uint8, ms of each frame, anchor (x, y) in the 128 px frame)"""
    import numpy as np
    from PIL import Image
    a = src.anim
    img = np.asarray(Image.open(src.strip_path()).convert('RGBA'))
    fw, fh = a['native_cell']
    frames, ms = [], []
    for f in a['frames']:
        x, y = int(f['strip_x']), int(f['strip_y'])
        frames.append(img[y:y + fh, x:x + fw].copy())
        ms.append(int(f['duration_ms']))
    assert all(fr.shape == (fh, fw, 4) for fr in frames), (src.key, 'frame outside the strip')
    return frames, ms, tuple(a['anchor']['target_feet'])


# ----------------------------------------------------------------------------------------------------- cutting
def halve3(fr):
    """128 px art -> 64 px: premultiplied 2 x 2 mean, alpha to 0 / GLOW / 255 (LO, HI)"""
    import numpy as np
    a = fr.astype(np.float64) / 255.0
    al = a[:, :, 3:4]
    pm = np.concatenate([a[:, :, :3] * al, al], 2)
    m = (pm[0::2, 0::2] + pm[1::2, 0::2] + pm[0::2, 1::2] + pm[1::2, 1::2]) / 4.0
    am = m[:, :, 3]
    rgb = np.where(am[..., None] > 0, m[:, :, :3] / np.maximum(am[..., None], 1e-9), 0)
    out = np.zeros(am.shape + (4,), np.uint8)
    out[..., :3] = np.clip(np.round(rgb * 255), 0, 255).astype(np.uint8)
    out[..., 3] = np.where(am >= HI - 1e-9, 255, np.where(am >= LO - 1e-9, GLOW, 0)).astype(np.uint8)
    out[out[..., 3] == 0] = 0
    return out


def fix(img):
    """-> (fixed frame, stipple fills, stipple drops, isolated pixels removed)"""
    import numpy as np
    import fix_stipple as FS
    import anim_fixes as AF
    if not (img[..., 3] > 0).any():
        return img, 0, 0, 0
    out, nf, nd = FS.redraw(img, stage=2)
    filled = (img[..., 3] == 0) & (out[..., 3] > 0)
    if filled.any():                        # a filled hole takes the glow level when most of its art sides are glow
        a0 = img[..., 3]
        p = np.pad(a0, 1)
        h, w = a0.shape
        sides = [p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        glow = sum((s == GLOW).astype(np.int8) for s in sides)
        solid = sum((s == 255).astype(np.int8) for s in sides)
        out[..., 3][filled & (glow > solid)] = GLOW
    iso = AF.isolated_px(out)
    n = int(iso.sum())
    if n:
        out = out.copy()
        out[iso] = 0
    out[out[..., 3] == 0] = 0
    return out, nf, nd, n


def cut(frames, ms):
    """-> (frames, durations ms, why-out or ''): empty ends dropped, equal frames merged, a blank end"""
    import numpy as np
    lo, hi = 0, len(frames)
    while lo < hi and not frames[lo][..., 3].any():
        lo += 1
    while hi > lo and not frames[hi - 1][..., 3].any():
        hi -= 1
    if lo >= hi:
        return [], [], 'no_art'
    keep, durs = [frames[lo]], [ms[lo]]
    for f, d in zip(frames[lo + 1:hi], ms[lo + 1:hi]):
        if np.array_equal(f, keep[-1]):
            durs[-1] += d
        else:
            keep.append(f)
            durs.append(d)
    peak = max(int((f[..., 3] > 0).sum()) for f in keep)
    if peak < MIN_PX:
        return [], [], 'no_art'
    if int((keep[-1][..., 3] > 0).sum()) > END_SHARE * peak:
        keep.append(np.zeros_like(keep[-1]))
        durs.append(ms[hi - 1])
    if len(keep) > MAX_PHASES:
        return [], [], 'too_long'
    return keep, durs, ''


def place(f, anchor, heading):
    """one cut frame -> the W x H canvas: the anchor on FEET of the middle tile, turned for the heading round it.
    None when art falls off the canvas."""
    import numpy as np
    S = 2 * max(f.shape[0], f.shape[1]) + 64
    c = S // 2
    big = np.zeros((S, S, 4), np.uint8)
    ax, ay = int(round(anchor[0])), int(round(anchor[1]))
    big[c - ay:c - ay + f.shape[0], c - ax:c - ax + f.shape[1]] = f
    if heading == 'n':
        big = np.rot90(big, 1)
    elif heading == 's':
        big = np.rot90(big, -1)
    elif heading == 'w':
        big = big[:, ::-1]
    fx, fy = DX * 32 + FEET[0], DY * 32 + FEET[1]
    win = big[c - fy:c - fy + H * 32, c - fx:c - fx + W * 32]
    if int((win[..., 3] > 0).sum()) != int((big[..., 3] > 0).sum()):
        return None
    return np.ascontiguousarray(win)


def guard(frames):
    """'mesh' when the fixed frames still hold MESH_PX or more mesh pixels (clean_pack_dither.mesh_mask), else ''"""
    import clean_pack_dither as cpd
    return 'mesh' if sum(int(cpd.mesh_mask(f).sum()) for f in frames) >= MESH_PX else ''


def convert(src):
    """-> ([(row, strip)], None) of one pack effect (4 for a heading set), or ([], the out row)"""
    with open(src.strip_path(), 'rb') as fh:
        digest12 = sha12(fh.read())
    raw, ms, anchor = load(src)
    nf = nd = ni = 0
    fixed = []
    for f in raw:
        g, a, b, c = fix(halve3(f))
        fixed.append(g)
        nf, nd, ni = nf + a, nd + b, ni + c
    base = dict(kind='out', id='', name=PREFIX + src.key, school=src.school, num=src.num, src=digest12, shape=src.shape,
                dir='', frames=len(raw), w='', h='', phases='', ms=ms[0], durs='', dx='', dy='',
                cut='fill %d drop %d stray %d' % (nf, nd, ni), tag=tag_of(src.key), why='')
    if src.key in OUT:
        return [], dict(base, why=OUT[src.key])
    frames, durs, why = cut(fixed, ms)
    why = why or guard(frames)
    if why:
        return [], dict(base, why=why)
    anchor = (anchor[0] / 2.0, anchor[1] / 2.0)
    out = []
    for hd in (DIRS if src.shape in HEADED else ['']):
        placed = [place(f, anchor, hd or 'e') for f in frames]
        if any(p is None for p in placed):
            return [], dict(base, why='clipped')
        import numpy as np
        strip = np.concatenate(placed, axis=1)
        unit = ms[0]
        r = dict(base, kind='effect', name=PREFIX + src.key + ('_' + hd if hd else ''), dir=hd, w=W, h=H,
                 phases=len(durs), ms=unit, durs=';'.join(str(d) for d in durs) if any(d != unit for d in durs) else '',
                 dx=DX, dy=DY)
        out.append((r, strip))
    return out, None


# ----------------------------------------------------------------------------------------------------- table
def digest(strip):
    import numpy as np
    return hashlib.sha256(np.ascontiguousarray(strip).tobytes() + repr(strip.shape).encode()).hexdigest()


def spec_text(rows, outs):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    w.writerows(outs)
    n = len(rows)
    w.writerow(dict(kind='total', id=n, name='effects_%d_%d' % (FIRST, FIRST + n - 1)))
    return buf.getvalue()


def sums_text(rows):
    return ''.join('%s  %s\n' % (r['sum'], r['name']) for r in rows)


def read_all(path=None):
    with open(path or SPEC, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def read_spec(path=None):
    return [r for r in read_all(path) if r['kind'] == 'effect']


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
    ids = [int(r['id']) for r in rows]
    if ids != list(range(FIRST, FIRST + len(ids))):
        errs.append('effect ids are not %d.. in order' % FIRST)
    if ids and ids[-1] > 65535:
        errs.append('an effect id past 65535')
    names = [r['name'] for r in rows] + [r['name'] for r in outs]
    if len(set(names)) != len(names):
        errs.append('names are not unique')
    keys = set(NAMES.values())
    sets = {}
    for r in list(rows) + list(outs):
        base = r['name'][len(PREFIX):]
        if r['dir']:
            base = base[:-len(r['dir']) - 1]
        if not r['name'].startswith(PREFIX) or base not in keys:
            errs.append('%s: not a name of NAMES' % r['name'])
            continue
        if r['school'] != base.split('_')[0] or r['school'] not in SCHOOLS:
            errs.append('%s: school' % r['name'])
        if not (1 <= int(r['num'] or 0) <= 8):
            errs.append('%s: effect number in its school' % r['name'])
        if len(r['src']) != 12 or any(c not in '0123456789abcdef' for c in r['src']):
            errs.append('%s: src is not 12 hex' % r['name'])
        if r['tag'] != tag_of(base):
            errs.append('%s: tag' % r['name'])
        if r['kind'] == 'out':
            if not r['why'] or r['id']:
                errs.append('%s: an out row has a reason and no id' % r['name'])
            continue
        if r['why']:
            errs.append('%s: an effect has no reason to be out' % r['name'])
        if (int(r['w']), int(r['h']), int(r['dx']), int(r['dy'])) != (W, H, DX, DY):
            errs.append('%s: size or offset' % r['name'])
        ph, ms = int(r['phases']), int(r['ms'])
        durs = durations(r)
        if not (2 <= ph <= MAX_PHASES and len(durs) == ph and all(d >= ms for d in durs)):
            errs.append('%s: phases or durations' % r['name'])
        if r['shape'] in HEADED:
            if r['dir'] not in DIRS:
                errs.append('%s: a %s has a heading' % (r['name'], r['shape']))
            sets.setdefault(base, []).append(r['dir'])
        elif r['dir']:
            errs.append('%s: only a slash or a thrust has headings' % r['name'])
    for base, ds in sets.items():
        if ds != DIRS:
            errs.append('%s: the headings are not %s in order' % (base, ' '.join(DIRS)))
    got = {r['name'][len(PREFIX):] for r in outs}
    if not set(OUT) <= got:
        errs.append('the plan leaves %s out: no out row' % ', '.join(sorted(set(OUT) - got)))
    return errs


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
            w.writerow(['', 'effect', r['name'], os.path.join(strips, r['name'] + '.png'), r['w'], r['h'], r['phases'], r['ms'],
                        r['dx'], r['dy'], r['shape'], 'soft', ';'.join(str(d) for d in durations(r)), '', ''])


def work(src, strips):
    from PIL import Image
    import numpy as np
    got, out = convert(src)
    rows = []
    for r, s in got:
        r['sum'] = digest(s)
        if strips:
            Image.fromarray(np.ascontiguousarray(s)).save(os.path.join(strips, r['name'] + '.png'), optimize=False)
        rows.append(r)
    return rows, out


def build(dat, spr, out, srcs, write):
    from datspr import Dat
    d = Dat(dat)
    if not pair_ok(dat, d):
        sys.exit('refused: the input pair is not pair 100 (dat md5 %s, %d effects, %d missiles; this step needs md5 %s with '
                 '%d effects and %d missiles)' % (dat_md5(dat), len(d.effects), len(d.missiles), IN_MD5, NEED_EFFECTS,
                                                  NEED_MISSILES))
    del d
    out = os.path.abspath(out)
    strips = os.path.join(out, 'strips')
    os.makedirs(strips, exist_ok=True)
    found, unknown = discover(srcs)
    if not found:
        sys.exit('no pack index with known effects under %s' % ', '.join(srcs))
    rows, outs = [], []
    for s in found:
        got, o = work(s, strips)
        rows += got
        if o:
            outs.append(o)
    for i, r in enumerate(rows):
        r['id'] = FIRST + i
    errs = table_errors([{k: str(v) for k, v in r.items()} for r in rows], [{k: str(v) for k, v in o.items()} for o in outs])
    if errs:
        sys.exit('\n'.join(errs[:40]))
    print('pack effects %d (unknown %d), effects %d (%d..%d), out %d: %s' % (
        len(found), unknown, len(rows), FIRST, FIRST + len(rows) - 1, len(outs),
        ' '.join('%s=%s' % (o['name'], o['why']) for o in outs)))
    texts = {SPEC: spec_text([{k: r[k] for k in FIELDS} for r in rows], [{k: o[k] for k in FIELDS} for o in outs]),
             SUMS: sums_text(rows)}
    if write:
        for p, t in texts.items():
            open(p, 'w', newline='').write(t)
            print('wrote', os.path.relpath(p, ROOT))
    else:
        bad = [p for p, t in texts.items() if not os.path.exists(p) or open(p, newline='').read() != t]
        if bad:
            sys.exit('the sheets do not give the committed %s (run with --write after a wanted change)' % ', '.join(
                os.path.relpath(p, ROOT) for p in bad))
    spec = os.path.join(strips, 'import.csv')
    import_spec(spec, strips, rows)
    cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat, '--ours-spr', spr,
           '--out-dir', out, '--spec', spec, '--expect-first-effect', str(FIRST), '--keep-donor-names']
    if subprocess.run(cmd).returncode:
        sys.exit('import_fx_art.py failed')
    for f in ('chaos_vfx_art.lua', 'vfx_art_catalog.csv'):         # this step's ids come from the table
        p = os.path.join(out, f)
        if os.path.exists(p):
            os.remove(p)
    return live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), pending_ok=False)


# ----------------------------------------------------------------------------------------------------- server files
def total_ms(r):
    return sum(durations(r))


def lua_text(rows):
    n = len(rows)
    L = ['-- GENERATED by client/tools/sprites/gen_slash_fx.py from art_import/slash_fx.csv (O878). Do not edit by hand.',
         '-- Melee slash effects of a purchased slash pack (docs/CREDITS.md), drawn by client pair %d:' % PAIR,
         '-- %d effects at the ids %d..%d, each 3 x 3 tiles sent at the target tile + (dx, dy). No projectile.' % (
             n, FIRST, FIRST + n - 1),
         '-- A slash or a thrust has 4 entries, <name>_n .. <name>_w (the heading from the attacker to the target).',
         '-- ms: the whole play; el: the element tag of server/data/spells/spell_fx_elements.csv. Sent only through',
         '-- data/lib/chaos_slash_fx.lua, which sends nothing while config.lua chaosClientPair is below %d.' % PAIR,
         'ChaosSlashFxIds = {',
         '\tpair = %d, first = %d, count = %d,' % (PAIR, FIRST, n),
         '\teffects = {']
    for r in rows:
        L.append('\t\t%s = {id = %s, dx = %s, dy = %s, ms = %d, el = "%s"},' % (
            r['name'], r['id'], r['dx'], r['dy'], total_ms(r), r['tag']))
    L += ['\t},', '}']
    return '\n'.join(L) + '\n'


def tags_text(rows):
    """spell_fx_elements.csv with this step's rows (id, name, element) in id order, the other rows as they are"""
    with open(TAGS, encoding='utf-8', newline='') as fh:
        keep = [l for l in fh.read().splitlines() if not (l.split(',')[1:2] and l.split(',')[1].startswith(PREFIX))]
    mine = ['%s,%s,%s' % (r['id'], r['name'], r['tag']) for r in rows]
    return '\n'.join(keep[:1] + sorted(keep[1:] + mine, key=lambda l: int(l.split(',')[0]))) + '\n'


def ids(check, rows=None):
    rows = read_spec() if rows is None else rows
    want = {LUA: lua_text(rows), TAGS: tags_text(rows)}
    if check:
        bad = 0
        for p, text in want.items():
            have = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else None
            print(os.path.relpath(p, ROOT) + (': up to date' if have == text else ': OUT OF DATE (run gen_slash_fx.py ids)'))
            bad += have != text
        return 1 if bad else 0
    for p, text in want.items():
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
        print('wrote', os.path.relpath(p, ROOT))
    return 0


# the pack's title and its author, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ['slashes ' + '& impacts', 'slashes ' + 'and impacts', 'tera' + 'rush', 'slashes_' + '&_impacts']


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS)


def check():
    rows = read_spec() if os.path.exists(SPEC) else []
    outs = read_outs() if os.path.exists(SPEC) else []
    errs = table_errors(rows, outs)
    n = len(rows)
    if not rows or read_total() != [n]:
        errs.append('slash_fx.csv: no rows, or the total row does not record the %d effects' % n)
    if len(rows) and len({r['name'].rsplit('_', 1)[0] if r['dir'] else r['name'] for r in rows}) + len(outs) != len(NAMES):
        errs.append('slash_fx.csv: every pack effect is an effect or an out row')
    sums = [l.split('  ', 1)[1].strip() for l in open(SUMS) if l.strip()] if os.path.exists(SUMS) else []
    if sums != [r['name'] for r in rows]:
        errs.append('slash_fx.sums does not list the table names in order')
    for p in (SPEC, SUMS, LUA, os.path.abspath(__file__)):              # no pack name outside docs/CREDITS.md
        text = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
        if names_pack(text):
            errs.append('%s names the pack' % os.path.relpath(p, ROOT))
        if '.png' in text.lower() and p != os.path.abspath(__file__):
            errs.append('%s names a picture file' % os.path.relpath(p, ROOT))
    for e in errs[:40]:
        print(e)
    bad = ids(True) if rows else 1
    print('slash fx: %d effects %d..%d, %d out, %s' % (n, FIRST, FIRST + n - 1, len(outs),
                                                      'OK' if not errs and not bad else 'PROBLEMS'))
    return 1 if errs or bad else 0


def live(dat_path, spr_path, pending_ok=None):
    """the pair holds each effect at its id: size, phases, durations and the pixels of the sums; a pair that ends at
    effect 8316 is pending while client_pair.PAIR_ASSETS < PAIR"""
    import numpy as np
    from datspr import Dat, Spr
    from import_vfx import render_back
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    dat = Dat(dat_path)
    rows = read_spec()
    n = len(rows)
    if len(dat.effects) == NEED_EFFECTS and pending_ok:
        print('slash fx live: pending (pair %d, windows-assets is older): the pair ends at effect %d' % (PAIR, NEED_EFFECTS))
        return 0
    spr = Spr(spr_path)
    sums = read_sums()
    errs = []
    if len(dat.effects) < FIRST + n - 1 or len(dat.missiles) < NEED_MISSILES:   # O896: pair 106 appends missiles 254..
        errs.append('the pair has %d effects and %d missiles' % (len(dat.effects), len(dat.missiles)))
    for r in rows if not errs else []:
        t = dat.effects[int(r['id']) - 1]
        ph = int(r['phases'])
        if (t.w, t.h, t.phases) != (W, H, ph):
            errs.append('%s: size or phases differ at %s' % (r['name'], r['id']))
            continue
        if t.anim and list(t.anim[3][0::2]) != durations(r):
            errs.append('%s: durations differ' % r['name'])
        back = render_back(t, spr, 1)
        strip = np.concatenate([back[(f, 0, 0, 0)] for f in range(ph)], axis=1).copy()
        strip[strip[..., 3] == 0] = 0
        if digest(strip) != sums.get(r['name']):
            errs.append('%s: pixels differ from the sum' % r['name'])
    for e in errs[:40]:
        print(e)
    print('slash fx live: %d effects at %d..%d, %s' % (n, FIRST, FIRST + n - 1, 'OK' if not errs else '%d problem(s)' % len(errs)))
    return 1 if errs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['build', 'check', 'ids', 'live'])
    ap.add_argument('rest', nargs='*')
    ap.add_argument('--src', action='append', default=[])
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'build':
        if not a.src or len(a.rest) != 3:
            sys.exit('build DAT SPR OUT_DIR --src DIR [--src DIR ...]')
        return build(a.rest[0], a.rest[1], a.rest[2], a.src, a.write)
    if a.cmd == 'ids':
        return ids(a.check)
    if a.cmd == 'live':
        if len(a.rest) != 2:
            sys.exit('live DAT SPR')
        return live(*a.rest)
    return check()


if __name__ == '__main__':
    sys.exit(main())
