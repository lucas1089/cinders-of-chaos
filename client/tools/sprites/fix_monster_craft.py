#!/usr/bin/env python3
"""Craft fixes of our own monster art by code, pair 117 (O947; client/MANIFEST.md "Pair 117"; docs/CRAFT_AUDIT_MONSTERS.md
"Audit of 2026-12-09").

    python3 -I fix_monster_craft.py check                 # every row: the committed pictures are the fixed form, the set's table and sums
                                                          #   name them, the pair 116 forms are kept
    python3 -I fix_monster_craft.py apply [KEY...]        # the pictures of a row in the pair 116 form -> the fixed form (in place, once)
    python3 -I fix_monster_craft.py tables                # each touched set's table and sums rows of the fixed keys measured again
    python3 -I fix_monster_craft.py build DAT SPR OUT_DIR  # pair 116 in (its dat md5), pair 117 out: the outfits rewritten in place
    python3 -I fix_monster_craft.py live DAT SPR          # the pair holds every fixed outfit as the sets' tables and sums say

Owner 2026-12-09 (pt-BR): "Pode arrumar. Veja todos os outros que fizemos também pra ver se precisam de correção", after the review
of the Rimehide Mauler (a white fur body that drowned its ice accent, leaning at the top of the O728 band) and the Lord of the Pit (a
loose lava patch on the back in the north and west views). The audit of every monster we drew is docs/CRAFT_AUDIT_MONSTERS.md; this
tool fixes, by code on the committed pictures, the ones that break the "Monster art" rules of CLAUDE.md. No generator is used.

Operations (FIXES, applied in this order to every picture of a direction: the four standing pictures, the idle and the walk frames):
  remap   the body (every opaque pixel that is not the accent) moved by its luma onto a dark low-key ramp (charcoal, navy, plum:
          hue-shifted, shadows cool, lights warmer), so the one saturated accent (hue range `accent`, saturation over ACCENT_SAT)
          on the edges reads; the outline stays the darkest step. Equal colours stay equal, so the palette count does not grow.
  shear   oblique_lean.shear with a negative k: the figure stands up by k px a row, the feet line of each direction read from its
          standing picture (the same line for its idle and walk frames), the lean nearer the middle of the O728 band.
  cracks  in the directions named (the back views), every lava blob of the accent bigger than CRACK_BLOB px becomes the body with a
          crack along its middle line (thinned, then one px wide on each side), as the chest cracks of the front views read.
  tips    in the directions named, lava parts wholly in the top TIP_ROWS of the figure (flames the motion lit on a horn tip in one
          direction only) cleared.
  specks  8-connected parts of a picture under the row's share (SPECK_SHARE by default) of its opaque pixels and apart from the body
          dropped (loose tips, embers).

Every row is applied once: art_import/monster_craft.csv holds the digest (12 hex of the sha256 of every picture file of the folder,
in sorted order) before and after; `apply` refuses a folder in neither form. The sets' tables and sums are measured again (`tables`);
their pair 116 forms are kept as art_import/<set>.pair116.csv / .sums and the sets' `live` takes them while client_pair.PAIR_ASSETS is
under PAIR (117). `build` rewrites the outfits in a pair 116 in place (gen_pixellab_monsters.rewrite_outfits: new sprite records
appended, every other thing byte for byte). Needs numpy and Pillow (the fx venv).

O1028 (pair 122): fix_idle_breath.py gave the idle of the apex and drive rows a new breath after this fix; `check` takes its after form
(art_import/idle_breath.csv) as fixed, `live` passes the fixed form with the old breath while PAIR_ASSETS is under 122, and `build` on
pair 116 now writes the new breath (the sums are the pair 122 ones; pair 117 is built and live, so it is not built again).
"""
import csv
import glob
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
RECORD = os.path.join(ART, 'monster_craft.csv')
RECORD_HEADER = ['set', 'key', 'outfit', 'ops', 'before', 'after']
PAIR = 117                          # client_pair.PAIR_MONSTER_CRAFT
PAIR116_DAT_MD5 = '59831a9010a978fd54b47bff5b4ad217'   # client_pair.PAIR_ASSETS_DAT_MD5 at PAIR_ASSETS 116
DIRS = ('north', 'east', 'south', 'west')
ACCENT_SAT = 0.35
CRACK_BLOB = 40                     # px of the accent a blob must have to be a patch (the chest cracks of the front are thin lines)
SPECK_SHARE = 0.004
ACCENT_LIFT = 1.2                   # the accent a step lighter than drawn, so it reads on the darker body
GAMMA = 1.35                        # the remap's mid tones pushed down: a low-key body

# the dark low-key ramps: stops (t, rgb), t the luma share of the picture's lightest body pixel
SLATE = ((0.0, (9, 10, 16)), (0.30, (22, 26, 38)), (0.60, (40, 48, 64)), (0.85, (62, 72, 90)), (1.0, (86, 96, 114)))
PLUM = ((0.0, (10, 8, 14)), (0.30, (26, 20, 34)), (0.60, (46, 36, 58)), (0.85, (68, 56, 82)), (1.0, (92, 80, 106)))
ASH = ((0.0, (12, 11, 16)), (0.30, (34, 32, 42)), (0.60, (66, 64, 78)), (0.85, (98, 96, 112)), (1.0, (176, 172, 192)))  # the lightest body pixels keep a pale light
CHARCOAL = ((0.0, (10, 9, 12)), (0.30, (28, 26, 32)), (0.60, (52, 48, 56)), (0.85, (80, 74, 82)), (1.0, (106, 98, 104)))

# set -> (module, the folder of its pictures, the table and sums file names without the extension)
SETS = {
    'apex': ('gen_apex_monsters', 'apex_monsters', 'apex_monsters'),
    'drive': ('gen_drive_monsters', 'drive_redraw', 'drive_monsters'),
    'oblique': ('gen_oblique_monsters', 'oblique_monsters', 'oblique_monsters'),
    'realm': ('gen_realm_bosses', 'realm_bosses', 'realm_bosses'),
}

# (set, key, outfit, monster, ops): the verdicts of docs/CRAFT_AUDIT_MONSTERS.md "Audit of 2026-12-09" that code can fix
FIXES = (
    ('apex', 'rimehide', 3734, 'Rimehide Mauler',
     {'remap': ('SLATE', (165, 250)), 'shear': -0.20}),
    ('drive', 'gazer', 3577, 'Gazer Spectre',
     {'remap': ('PLUM', (245, 310)), 'shear': -0.20}),
    ('drive', 'seraph', 3561, "Paladin's Apparition",
     {'remap': ('CHARCOAL', (25, 70))}),
    ('oblique', 'icelich', 3755, 'Ice Lich',
     {'shear': -0.30}),
    ('oblique', 'lizard', 3752, 'Lizard Magistrate',
     {'shear': -0.25}),
    ('realm', 'pitlord', 3760, 'Lord of the Pit',
     {'cracks': ('north', 'west'), 'tips': ('west',), 'specks': SPECK_SHARE}),
    ('realm', 'angel', 3761, 'Chaos Angel',
     {'remap': ('ASH', (250, 320)), 'specks': SPECK_SHARE}),
)
RAMPS = {'SLATE': SLATE, 'PLUM': PLUM, 'ASH': ASH, 'CHARCOAL': CHARCOAL}


def ops_text(ops):
    out = []
    for k in ('remap', 'shear', 'cracks', 'tips', 'specks'):
        if k not in ops:
            continue
        v = ops[k]
        if k == 'remap':
            out.append('remap %s accent %d-%d' % (v[0].lower(), v[1][0], v[1][1]))
        elif k == 'shear':
            out.append('shear %g' % v)
        elif k in ('cracks', 'tips'):
            out.append('%s %s' % (k, '+'.join(v)))
        else:
            out.append('specks %g' % v)
    return '; '.join(out)


# ---------------------------------------------------------------- pictures

def folder_of(set_, key):
    return os.path.join(ART, SETS[set_][1], key)


def picture_files(path):
    out = [os.path.join(path, d + '.png') for d in DIRS]
    for g in ('idle', 'walk'):
        for d in DIRS:
            out += sorted(glob.glob(os.path.join(path, g, d, '*.png')))
    return out


def digest(path):
    h = hashlib.sha256()
    for f in picture_files(path):
        h.update(os.path.relpath(f, path).encode() + b'\0')
        with open(f, 'rb') as fh:
            h.update(fh.read())
    return h.hexdigest()[:12]


def _load(f):
    import numpy as np
    from PIL import Image
    return np.array(Image.open(f).convert('RGBA'))


def _save(f, a):
    from PIL import Image
    Image.fromarray(a, 'RGBA').save(f, optimize=True)


def by_direction(path):
    """{direction index: [file of the standing picture, then the idle and walk frames]}"""
    out = {}
    for i, d in enumerate(DIRS):
        out[i] = ([os.path.join(path, d + '.png')] + sorted(glob.glob(os.path.join(path, 'idle', d, '*.png')))
                  + sorted(glob.glob(os.path.join(path, 'walk', d, '*.png'))))
    return out


def hsv(a):
    """hue (degrees), saturation, value of an RGB(A) array"""
    import numpy as np
    rgb = a[..., :3].astype(np.float64) / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = np.maximum(mx - mn, 1e-9)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-9), 0.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, s, mx


def luma(a):
    return 0.299 * a[..., 0].astype(float) + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def accent_mask(a, hues):
    h, s, v = hsv(a)
    lo, hi = hues
    inside = ((h >= lo) & (h <= hi)) | ((h + 360 >= lo) & (h + 360 <= hi))
    return (a[..., 3] > 0) & (s > ACCENT_SAT) & (v > 0.25) & inside


def ramp_at(t, ramp):
    import numpy as np
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,))
    for (t0, c0), (t1, c1) in zip(ramp, ramp[1:]):
        m = (t >= t0) & (t <= t1)
        f = ((t - t0) / max(t1 - t0, 1e-9))[m]
        out[m] = np.array(c0) * (1 - f[:, None]) + np.array(c1) * f[:, None]
    return np.round(out).astype(np.uint8)


def remap(pics, ramp, hues):
    """the body of every picture onto the ramp by its luma (one scale for the whole look: the lightest body pixel of all of them is
    the top of the ramp), the accent kept"""
    import numpy as np
    top = 1.0
    for a in pics:
        body = (a[..., 3] > 0) & ~accent_mask(a, hues)
        if body.any():
            top = max(top, float(luma(a)[body].max()))
    out = []
    for a in pics:
        b = a.copy()
        body = (a[..., 3] > 0) & ~accent_mask(a, hues)
        b[..., :3][body] = ramp_at((luma(a)[body] / top) ** GAMMA, ramp)
        acc = (a[..., 3] > 0) & ~body
        b[..., :3][acc] = np.clip(a[..., :3][acc].astype(float) * ACCENT_LIFT, 0, 255).astype(np.uint8)
        out.append(b)
    return out


def shear_direction(pics, k):
    """oblique_lean.shear of every picture with the feet line of the first (the standing picture)"""
    import oblique_lean as L
    feet = L.feet_row(pics[0])
    return [L.shear(a, k, feet) for a in pics]


def _components(mask):
    """label array (8-connected) and the count"""
    import numpy as np
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    n = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        n += 1
        stack = [(y0, x0)]
        lab[y0, x0] = n
        while stack:
            y, x = stack.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n
                        stack.append((yy, xx))
    return lab, n


def despeck(a, share=SPECK_SHARE):
    """drop the 8-connected parts under share of the opaque pixels (the body, the biggest part, stays)"""
    import numpy as np
    o = a[..., 3] > 0
    lab, n = _components(o)
    if n < 2:
        return a
    sizes = np.bincount(lab.ravel())[1:]
    keep = max(1, int(share * o.sum()))
    b = a.copy()
    for i, s in enumerate(sizes, 1):
        if s < keep and i != int(np.argmax(sizes)) + 1:
            b[lab == i] = 0
    return b


def thin(mask):
    """Zhang-Suen thinning of a boolean mask"""
    import numpy as np
    m = np.pad(mask.astype(np.uint8), 1)
    changed = True
    while changed:
        changed = False
        for step in (0, 1):
            p2, p3, p4, p5 = m[:-2, 1:-1], m[:-2, 2:], m[1:-1, 2:], m[2:, 2:]
            p6, p7, p8, p9 = m[2:, 1:-1], m[2:, :-2], m[1:-1, :-2], m[:-2, :-2]
            c = m[1:-1, 1:-1]
            nb = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            seq = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
            tr = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                cond = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                cond = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            rm = (c == 1) & (nb >= 2) & (nb <= 6) & (tr == 1) & cond
            if rm.any():
                m[1:-1, 1:-1][rm] = 0
                changed = True
    return m[1:-1, 1:-1].astype(bool)


def grow(mask):
    import numpy as np
    p = np.pad(mask, 1)
    return (p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:])


LAVA = (0, 50)


def cracks(a, blob=CRACK_BLOB):
    """every lava blob of more than blob px: the body colours, ranked by the blob's own luma, and its middle line (thinned, one px
    on each side) kept lava, so a patch reads as a crack"""
    import numpy as np
    acc = accent_mask(a, LAVA)
    lab, n = _components(acc)
    if not n:
        return a
    o = a[..., 3] > 0
    body = o & ~acc
    if not body.any():
        return a
    bl = luma(a)[body]
    cols = a[..., :3][body]
    order = np.argsort(bl, kind='stable')
    cols, bl = cols[order], bl[order]
    b = a.copy()
    sizes = np.bincount(lab.ravel())[1:]
    for i, s in enumerate(sizes, 1):
        if s <= blob:
            continue
        m = lab == i
        line = grow(thin(m)) & m
        rest = m & ~line
        lu = luma(a)[rest]
        r = np.argsort(np.argsort(lu, kind='stable'), kind='stable') / max(1, len(lu) - 1)
        # the patch's darkest ranks onto the body's 15th percentile, its lightest onto the 70th: a shaded plate, not a hole
        idx = np.clip(((0.15 + 0.55 * r) * (len(cols) - 1)).astype(int), 0, len(cols) - 1)
        b[..., :3][rest] = cols[idx]
    return b


TIP_ROWS = 0.22


def tips(a, rows=TIP_ROWS):
    """lava parts whose every pixel lies in the top `rows` share of the figure (flames the motion lit on a horn tip in one
    direction only) cleared"""
    import numpy as np
    o = a[..., 3] > 0
    ys = np.nonzero(o.any(1))[0]
    if not len(ys):
        return a
    cut = ys.min() + rows * (ys.max() - ys.min() + 1)
    lab, n = _components(accent_mask(a, LAVA))
    b = a.copy()
    for i in range(1, n + 1):
        yy = np.nonzero(lab == i)[0]
        if yy.max() < cut:
            b[lab == i] = 0
    return b


def fixed_pictures(set_, key, ops, path=None):
    """{file: picture} of a folder with the ops applied, from the pictures on disk"""
    path = folder_of(set_, key) if path is None else path
    out = {}
    groups = by_direction(path)
    allf = [f for d in range(4) for f in groups[d]]
    pics = {f: _load(f) for f in allf}
    if 'remap' in ops:
        name, hues = ops['remap']
        new = remap([pics[f] for f in allf], RAMPS[name], hues)
        pics = dict(zip(allf, new))
    for d in range(4):
        fs = groups[d]
        cur = [pics[f] for f in fs]
        if 'cracks' in ops and DIRS[d] in ops['cracks']:
            cur = [cracks(a) for a in cur]
        if 'tips' in ops and DIRS[d] in ops['tips']:
            cur = [tips(a) for a in cur]
        if 'specks' in ops:
            cur = [despeck(a, ops['specks']) for a in cur]
        if 'shear' in ops:
            cur = shear_direction(cur, ops['shear'])
        out.update(zip(fs, cur))
    return out


# ---------------------------------------------------------------- the record

def record_rows(path=None):
    path = RECORD if path is None else path
    if not os.path.exists(path):
        return []
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def record_text(rs):
    return ','.join(RECORD_HEADER) + '\n' + ''.join(','.join(r[k] for k in RECORD_HEADER) + '\n' for r in rs)


def apply(keys=(), log=print):
    """apply the ops of FIXES to the pictures of each row (all, or the keys named) in the pair 116 form; write the record"""
    have = {(r['set'], r['key']): r for r in record_rows()}
    out = []
    for set_, key, oid, _m, ops in FIXES:
        path = folder_of(set_, key)
        now = digest(path)
        r = have.get((set_, key))
        if keys and key not in keys:
            if r:
                out.append(r)
            continue
        if r and now == r['after']:
            log('%s %s: fixed already' % (set_, key))
            out.append(r)
            continue
        if r and now != r['before']:
            raise SystemExit('refused: %s %s is neither the pair 116 form %s nor the fixed form %s (it is %s)'
                             % (set_, key, r['before'], r['after'], now))
        for f, a in fixed_pictures(set_, key, ops, path).items():
            _save(f, a)
        after = digest(path)
        out.append({'set': set_, 'key': key, 'outfit': str(oid), 'ops': ops_text(ops), 'before': now, 'after': after})
        log('%s %s (%d): %s, %s -> %s' % (set_, key, oid, ops_text(ops), now, after))
    order = {(s, k): i for i, (s, k, _o, _m, _p) in enumerate(FIXES)}
    out.sort(key=lambda r: order[(r['set'], r['key'])])
    with open(RECORD, 'w', encoding='utf-8', newline='') as f:
        f.write(record_text(out))
    return out


# ---------------------------------------------------------------- the sets' tables

def module(set_):
    import importlib
    return importlib.import_module(SETS[set_][0])


def set_paths(set_):
    base = os.path.join(ART, SETS[set_][2])
    return base + '.csv', base + '.sums', base + '.pair116.csv', base + '.pair116.sums'


def W_sums(set_, old=False):
    """the sums of a set ({outfit: digest}), its pair 116 form with old"""
    import gen_wst_outfits as W
    _t, sums, _ot, old_s = set_paths(set_)
    return W.read_sums(old_s if old else sums)


def measure_row(set_, key, oid):
    """(row, groups) of one fixed key as its set measures it from the committed pictures"""
    M = module(set_)
    want = ((None, key, 'redraw'),)
    if set_ == 'drive':
        (r, placed), = M.measured([], want, oid)
        return r, M.groups_of(r, placed)
    (r, placed), = M.measured(want=want, first=oid)
    ctx = getattr(M, 'tiles', None)
    if ctx is not None and hasattr(M, 'TILES_OF'):
        with ctx(M.TILES_OF.get(key, 3)):
            return r, M.D.groups_of(r, placed)
    return r, M.D.groups_of(r, placed)


def tables(log=print):
    """each touched set: keep its pair 116 table and sums (once), then the rows of the fixed keys measured again"""
    import shutil
    import gen_drive_monsters as D
    import gen_wst_outfits as W
    for set_ in SETS:
        keys = [(k, o) for s, k, o, _m, _p in FIXES if s == set_]
        if not keys:
            continue
        M = module(set_)
        table, sums, old_t, old_s = set_paths(set_)
        if not os.path.exists(old_t):
            shutil.copyfile(table, old_t)
            shutil.copyfile(sums, old_s)
        rs = D.rows(table)
        sm = W.read_sums(sums)
        for k, oid in keys:
            r2, groups = measure_row(set_, k, oid)
            for i, r in enumerate(rs):
                if r['key'] == k:
                    rs[i] = {h: r2[h] for h in D.HEADER}
            sm[str(oid)] = W.spec_digest(groups)
            log('%s %s: table row and sum measured again (lean %s, disp %s, colours %s, pixels %s)'
                % (set_, k, r2['lean'], r2['disp'], r2['colours'], r2['pixels']))
        with open(table, 'w', encoding='utf-8', newline='') as f:
            f.write(D.table_text(rs))
        with open(sums, 'w', encoding='utf-8', newline='') as f:
            f.write(M.sums_text(sm))


def pair_assets():
    sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
    try:
        import client_pair
        return int(client_pair.PAIR_ASSETS)
    except Exception:
        return 0


def live_form(set_, assets=None):
    """(table rows, sums) a set's `live` holds a pair to: its pair 116 form while client_pair.PAIR_ASSETS is under PAIR, else None"""
    import gen_drive_monsters as D
    import gen_wst_outfits as W
    assets = pair_assets() if assets is None else assets
    _t, _s, old_t, old_s = set_paths(set_)
    if assets < PAIR and os.path.exists(old_t):
        return D.rows(old_t), W.read_sums(old_s)
    return None


# ---------------------------------------------------------------- check, build, live

def problems():
    """every row: the folder in its fixed form, the set's table row and sum built from it, the pair 116 forms kept and naming the
    before form's outfit; the record names the rows of FIXES in order"""
    import gen_drive_monsters as D
    import gen_wst_outfits as W
    import fix_idle_breath as IB
    out = []
    rec = record_rows()
    want = [(s, k) for s, k, _o, _m, _p in FIXES]
    if [(r['set'], r['key']) for r in rec] != want:
        out.append('art_import/monster_craft.csv does not name the rows of FIXES in order (run apply)')
        return out
    for (set_, key, oid, _m, ops), r in zip(FIXES, rec):
        if r['outfit'] != str(oid) or r['ops'] != ops_text(ops):
            out.append('%s %s: the record says outfit %s, %s; FIXES says %d, %s' % (set_, key, r['outfit'], r['ops'], oid, ops_text(ops)))
        now = digest(folder_of(set_, key))
        if now != r['after'] and now != IB.after_of(set_, key, r['after']):   # O1028: the new idle breath of a fixed row
            out.append('%s %s: the pictures are %s, not the fixed form %s (run apply)' % (set_, key, now, r['after']))
        table, sums, old_t, old_s = set_paths(set_)
        if not (os.path.exists(old_t) and os.path.exists(old_s)):
            out.append('%s: the pair 116 form %s is missing (run tables)' % (set_, os.path.basename(old_t)))
            continue
        old = {x['key']: x for x in D.rows(old_t)}
        if old.get(key, {}).get('new') != str(oid):
            out.append('%s %s: the pair 116 table has no row at outfit %d' % (set_, key, oid))
        cur = {x['key']: x for x in D.rows(table)}
        sm, osm = W.read_sums(sums), W.read_sums(old_s)
        if sm.get(str(oid)) == osm.get(str(oid)):
            out.append('%s %s: the sum of outfit %d is the pair 116 one (run tables)' % (set_, key, oid))
        try:
            r2, groups = measure_row(set_, key, oid)
        except (SystemExit, ValueError) as e:
            out.append('%s %s: does not build: %s' % (set_, key, e))
            continue
        if any(r2[h] != cur.get(key, {}).get(h) for h in D.HEADER):
            out.append('%s %s: the table row is not the one the pictures build (run tables)' % (set_, key))
        if W.spec_digest(groups) != sm.get(str(oid)):
            out.append('%s %s: the sum of outfit %d is not the one the pictures build (run tables)' % (set_, key, oid))
    return out


def _md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def build(dat, spr, out_dir, dat_md5=PAIR116_DAT_MD5, log=print):
    """pair 116 in -> pair 117 in OUT_DIR: every outfit of FIXES in its pair 116 form gets its fixed entry; one already fixed is left;
    any other refuses. Returns the ids rewritten."""
    import gen_drive_monsters as D
    import gen_pixellab_monsters as P
    import gen_wst_outfits as W
    from datspr import Dat, Spr
    if dat_md5 is not None and _md5(dat) != dat_md5:
        raise SystemExit('refused: the input dat md5 is %s, pair 116 is %s' % (_md5(dat), dat_md5))
    d, sp = Dat(dat), Spr(spr)
    changes = {}
    for set_, key, oid, _m, _ops in FIXES:
        _t, sums, _ot, old_s = set_paths(set_)
        new, old = W.read_sums(sums).get(str(oid)), W.read_sums(old_s).get(str(oid))
        if len(d.outfits) < oid:
            raise SystemExit('refused: the pair has %d outfits, %s is outfit %d' % (len(d.outfits), key, oid))
        got = W.digest(d, sp, oid)
        if got == new:
            log('%d (%s): fixed already' % (oid, key))
            continue
        if got != old:
            raise SystemExit('refused: outfit %d (%s) is neither the pair 116 form nor the fixed one: another pair' % (oid, key))
        r2, groups = measure_row(set_, key, oid)
        if W.spec_digest(groups) != new:
            raise SystemExit('refused: %s does not build as the sums say (run tables)' % key)
        fb, fl = P.flags_of(r2)
        changes[oid] = (fb, fl, groups)
        log('%d (%s): rewritten, displacement %s' % (oid, key, r2['disp']))
    if not changes:
        log('nothing to do: every outfit is fixed already, nothing written')
        return []
    D.P.rewrite_outfits(dat, spr, out_dir, changes, log=log)
    return sorted(changes)


def live(dat, spr, log=print, assets=None):
    """every fixed outfit as the set's sums have it; while client_pair.PAIR_ASSETS is under PAIR its pair 116 form passes as pending.
    The sets' own `live` hold the rest (shape, durations, pixels, standing point)."""
    import gen_wst_outfits as W
    import fix_idle_breath as IB
    from datspr import Dat, Spr
    a = pair_assets() if assets is None else assets
    out, pending = [], 0
    d, sp = Dat(dat), Spr(spr)
    for set_, key, oid, _m, _ops in FIXES:
        _t, sums, _ot, old_s = set_paths(set_)
        if len(d.outfits) < oid:
            out.append('outfit %d (%s): the pair has %d outfits' % (oid, key, len(d.outfits)))
            continue
        got = W.digest(d, sp, oid)
        if got == W.read_sums(sums).get(str(oid)):
            continue
        if a < PAIR and got == W.read_sums(old_s).get(str(oid)):
            pending += 1
            continue
        if a < IB.PAIR and got == IB.old_sum(set_, oid):
            continue        # O1028: the fixed form with the old idle breath, live until pair 122 (fix_idle_breath.py live holds it)
        out.append('outfit %d (%s): neither the fixed form of %s nor%s the pair 116 one' % (
            oid, key, os.path.basename(sums), '' if a < PAIR else ' (from pair %d)' % PAIR))
    log('live: %d fixed outfits checked, %d pending (pair 116 form, PAIR_ASSETS %d), %d problems' % (len(FIXES), pending, a, len(out)))
    return out


def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    if cmd == 'check':
        p = problems()
        for line in p:
            print('PROBLEM', line)
        print('monster_craft: %d rows, %d problems' % (len(FIXES), len(p)))
        return 1 if p else 0
    if cmd == 'apply':
        apply(tuple(a))
        return 0
    if cmd == 'tables':
        tables()
        return 0
    if cmd == 'build' and len(a) == 3:
        p = problems()
        if p:
            print('\n'.join(p))
            return 1
        ids = build(*a)
        if ids:
            p = live(os.path.join(a[2], 'Tibia.dat'), os.path.join(a[2], 'Tibia.spr'))
            for line in p:
                print('PROBLEM', line)
            print('built: outfits %s rewritten in place' % ', '.join(map(str, ids)))
            return 1 if p else 0
        return 0
    if cmd == 'live' and len(a) == 2:
        p = live(*a)
        for line in p:
            print('PROBLEM', line)
        return 1 if p else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
