#!/usr/bin/env python3
"""Six player outfits from the owner's outfit sheets of 2026-12-15, outfits 3773-3778 of pair 122 (O1026; client/MANIFEST.md
"Owner outfits for pair 122 (O1026)"). Owner 2026-12-15 "Importar como está": the drawn angle is kept exactly, nothing is sheared
back, no lean is changed.

    python3 -I gen_owner_outfits.py check [--src DIR]          # table, sums and ids file agree; with DIR the sheets cut again agree too
    python3 -I gen_owner_outfits.py table --src DIR [--write]  # cut the sheets, print (or write) table and sums
    python3 -I gen_owner_outfits.py ids [--check]              # server/data/lib/chaos_owner_outfits_ids.lua from the table
    python3 -I gen_owner_outfits.py build DAT SPR OUT_DIR --src DIR   # pair 121 in (3,772 outfits), 6 outfits more out
    python3 -I gen_owner_outfits.py live DAT SPR               # the pair holds every outfit at its id (pending below pair 122)
    python3 -I gen_owner_outfits.py preview OUT.mp4 --dat D --spr S [--sheet OUT.png]   # in game at true size (never committed)

Source. Six contact sheets the owner gave (outside git, never committed, never sent to a web service or a generator), named here
only by the sha256 of the file (column `src`, 12 hex): `--src DIR` finds them in DIR by that sum, whatever the file names are.
Each sheet is 2278 x 4124 RGBA on flat grey (51, 51, 51): a label column 230 px wide, a header row 28 px high, then 16 columns
x 32 rows of 128 px cells (SHEET). Columns: idle 1-8, walk 1-8. Rows: (on foot, mounted) x (no addon, addon 1, addon 2, addon 1+2)
x (north, east, south, west), the engine's direction order. The art is drawn at 2x (every 2 x 2 block one colour, checked: a block
that is not refuses the sheet): every second pixel gives the 1x frame, a cell becomes the 64 x 64 canvas of a 2x2 outfit, the
figure where it is in its cell. The grey is alpha 0, every other pixel alpha 255 (the sparkles of the seer are art and stay).
Measured on the six sheets: the art sits inside its cell (no 8-connected part of a frame crosses into another cell).

Outfit. 2x2, one layer (the sheets are final colours: there is no colour mask, so head / body / legs / feet colours do nothing),
4 directions, 3 addon patterns, 2 mount patterns, frame group 0 idle 8 phases of IDLE_MS, group 1 walk 8 of WALK_MS. The client
draws addon pattern 0 and then the addon patterns over it, so pattern 1 holds only the pixels where the "addon 1" row differs from
"no addon" (pattern 2 likewise from "addon 2"). An addon row that is clear where the plain row is drawn cannot be told by an
overlay: those pixels are counted (`removed`). Pattern 0 + 1 + 2 is then compared with the sheet's "addon 1+2" row: the share of
its drawn pixels that differ is `both_diff` (on foot) and `both_diff_m` (mounted). The mounted rows go in mount pattern 1 as drawn
(the rider pose without a mount); `mount_lift` is the median of the four directions' foot row on foot minus mounted (px, + = up).

Standing point. The O585 point (gen_outfit_centre.TARGET, x 16.5 y 20 of the creature's tile) is met only by the dat
displacement of the whole outfit, never by moving a pixel: displacement = round(the standing point - TARGET) per axis, the
standing point the median of the four directions' feet (gen_outfit_anchors.measure 'feet', idle phase 0, no addon, on foot),
and never below 0 (a negative displacement switches the engine's draw pass): what is left is in `short_x` / `short_y`.

Pair. The outfits go after the 3,772 outfits of pair 121 (O966 ends at 3772): the row at line n (0-based) is outfit 3773 + n.
`build` takes a pair with 3,772 outfits: pair 121 itself, or pair 121 after gen_spellcraft4_fx.py build (it adds effects and
missiles only, and it needs the pair 121 dat md5, so it runs first: client/MANIFEST.md "Pair 122 (pending)"). Needs numpy and
Pillow (the fx venv) for everything but `check` and `ids` without --src; `preview` needs ffmpeg.
"""
import hashlib
import os
import statistics
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_wst_outfits as W  # noqa: E402

ART = os.path.join(HERE, 'art_import')
TABLE = os.path.join(ART, 'owner_outfits.csv')
SUMS = os.path.join(ART, 'owner_outfits.sums')
REPO = W.REPO
IDS = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_owner_outfits_ids.lua')
PAIR = 122                          # client_pair.PAIR_OWNER_OUTFITS
PAIR_BEFORE = 121
OUTFITS_BEFORE = 3772               # pair 121: outfits end at 3772 (O966 act bosses 3766-3772)
FIRST_NEW = OUTFITS_BEFORE + 1
SHEET = {'x0': 230, 'y0': 28, 'pitch': 128, 'scale': 2, 'cols': 16, 'rows': 32, 'w': 2278, 'h': 4124}
BG = (51, 51, 51)
CANVAS = 64
PHASES = 8
IDLE_MS = 200
WALK_MS = 100
COST = 750                          # the store's full outfit with both addons (docs/PRICES.md: outfits 300 / 500 / 750)
DIRS = ('north', 'east', 'south', 'west')
# key, the sheet's sha256 (12 hex), English name, pt-BR name, store line; in outfit order (our own words)
OUTFITS = (
    ('owner_starseer', 'a5c138182e79', 'Starlance Seer', 'Vidente da Lança Estelar',
     'A white-haired seer with a star-tipped lance and drifting sparkles. Addons: a violet mantle and a second charm.'),
    ('owner_wraith', 'c90e29f59b88', 'Hollow Wraith', 'Espectro Oco',
     'A hooded black wraith with burning red eyes. Addons: torn shrouds and a red-lit hood.'),
    ('owner_brawler', '7ce3415cd943', 'Pit Brawler', 'Lutador do Fosso',
     'A bare-chested brawler with wrapped fists. Addons: a fighting belt and a violet sash.'),
    ('owner_shade', '3754a91e39a0', 'Crimson Shade', 'Sombra Carmesim',
     'A lean black-clad shade with a red scarf and blades. Addons: a longer scarf and a hooded mask.'),
    ('owner_pilgrim', 'fe052d36cc1b', 'Ember Pilgrim', 'Peregrino da Brasa',
     'A red-robed pilgrim under a brown hood. Addons: a burning torch and a flame-lit hood.'),
    ('owner_warden', '5bb777d25673', 'Grove Warden', 'Guardião do Bosque',
     'A green-cloaked warden of the woods. Addons: a pale bark cloak and a leaf crown.'),
)
KEYS = tuple(o[0] for o in OUTFITS)
HEADER = ['key', 'src', 'new', 'disp_x', 'disp_y', 'stand_x', 'stand_y', 'short_x', 'short_y', 'idle', 'walk', 'colours',
          'removed', 'both_diff', 'both_diff_m', 'mount_lift', 'enclosed_grey']


# ---------------------------------------------------------------- table and sums

def rows(path=TABLE):
    import csv
    if not os.path.exists(path):
        return []
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def read_sums(path=SUMS):
    return W.read_sums(path)


def table_text(rs):
    out = [','.join(HEADER)]
    for r in rs:
        out.append(','.join(str(r[h]) for h in HEADER))
    return '\n'.join(out) + '\n'


def sums_text(sums):
    head = ('# gen_owner_outfits.py (O1026): sha256 of every new outfit (group shapes and every sprite slot, '
            'gen_wst_outfits.spec_digest), by the src of its sheet\n')
    return head + ''.join('%s %s\n' % (k, sums[k]) for k in sorted(sums))


def problems(table=None, sums=None, first=FIRST_NEW):
    """the table names OUTFITS in order from outfit 3773 with its sheet sum, sane numbers, and the sums name the same sheets"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    out = []
    if not t:
        return ['art_import/owner_outfits.csv is missing or empty']
    if list(t[0].keys()) != HEADER:
        return ['art_import/owner_outfits.csv: the header is %s, wanted %s' % (list(t[0].keys()), HEADER)]
    if [r['key'] for r in t] != list(KEYS):
        out.append('art_import/owner_outfits.csv: the keys are not OUTFITS, in their order')
    by = {o[0]: o[1] for o in OUTFITS}
    for i, r in enumerate(t):
        if r['src'] != by.get(r['key']):
            out.append('%s: src %s, OUTFITS gives %s' % (r['key'], r['src'], by.get(r['key'])))
        if r['new'] != str(first + i):
            out.append('%s: outfit %s, the row at line %d is %d' % (r['key'], r['new'], i, first + i))
        if int(r['disp_x']) < 0 or int(r['disp_y']) < 0:
            out.append('%s: a negative displacement' % r['key'])
        if int(r['idle']) < 2 or int(r['walk']) < 2:
            out.append('%s: idle %s / walk %s distinct pictures, an outfit moves (O533)' % (r['key'], r['idle'], r['walk']))
        if r['src'] not in s:
            out.append('%s: src %s has no line in owner_outfits.sums' % (r['key'], r['src']))
    extra = set(s) - {r['src'] for r in t}
    if extra:
        out.append('owner_outfits.sums names sheets the table does not: %s' % sorted(extra))
    return out


# ---------------------------------------------------------------- the cut

def sha12(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()[:12]


def find_sheets(dirs):
    """{src: path} of every png under the folders"""
    out = {}
    for d in dirs:
        for name in sorted(os.listdir(d)):
            if name.lower().endswith('.png'):
                p = os.path.join(d, name)
                out.setdefault(sha12(p), p)
    return out


def row_of(mount, addon, d):
    return mount * 16 + addon * 4 + d


def cut(path, sheet=None):
    """(cells, report): cells[mount, addon, direction, group, phase] = 64 x 64 RGBA (alpha 0 / 255) at 1x. Refuses a sheet of
    another size or with a 2 x 2 block that is not one colour."""
    import numpy as np
    from PIL import Image
    g = SHEET if sheet is None else sheet
    a = np.asarray(Image.open(path).convert('RGBA'))
    if a.shape[:2] != (g['h'], g['w']):
        raise SystemExit('%s: %dx%d, a sheet is %dx%d' % (path, a.shape[1], a.shape[0], g['w'], g['h']))
    s, p = g['scale'], g['pitch']
    body = a[g['y0']:g['y0'] + g['rows'] * p, g['x0']:g['x0'] + g['cols'] * p]
    H, Wd = body.shape[:2]
    q = body.reshape(H // s, s, Wd // s, s, 4)
    bad = int((q != q[:, :1, :, :1]).any(axis=(1, 3, 4)).sum())
    if bad:
        raise SystemExit('%s: %d blocks of %d x %d are not one colour: not drawn at %dx' % (path, bad, s, s, s))
    one = body[::s, ::s].copy()
    bg = (one[..., :3] == np.array(BG, np.uint8)).all(axis=2)
    one[..., 3] = np.where(bg, 0, 255).astype(np.uint8)
    one[bg] = 0
    c = p // s
    if c != CANVAS:
        raise SystemExit('a cell is %d px at 1x, an outfit canvas %d' % (c, CANVAS))
    cells = np.zeros((2, 4, 4, 2, PHASES, c, c, 4), np.uint8)
    for m in range(2):
        for ad in range(4):
            for d in range(4):
                r = row_of(m, ad, d)
                for col in range(g['cols']):
                    gr, ph = divmod(col, PHASES)
                    cells[m, ad, d, gr, ph] = one[r * c:(r + 1) * c, col * c:(col + 1) * c]
    rep = {'crossing': crossing(one[..., 3] > 0, c), 'enclosed_grey': enclosed(cells)}
    return cells, rep


def _label(mask):
    """8-connected labels of a boolean mask (numpy only)"""
    import numpy as np
    H, Wd = mask.shape
    lab = np.zeros((H, Wd), np.int64)
    idx = np.flatnonzero(mask.ravel())
    lab.ravel()[idx] = idx + 1
    while True:
        p = np.pad(lab, 1)
        best = lab.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                n = p[1 + dy:1 + dy + H, 1 + dx:1 + dx + Wd]
                best = np.where(mask & (n > 0), np.minimum(best, np.where(n > 0, n, best)), best)
        # a label is the flat index + 1 of a pixel of the same part: take that pixel's label until none changes (the
        # labels still end at the smallest index of each part, in a few rounds instead of one a pixel of its length)
        flat = best.ravel()
        on = flat > 0
        while True:
            hop = flat[flat[on] - 1]
            if (hop == flat[on]).all():
                break
            flat[on] = hop
        if (best == lab).all():
            return lab
        lab = best


def crossing(mask, c):
    """the number of 8-connected parts of the art that lie in more than one cell"""
    import numpy as np
    lab = _label(mask)
    ys, xs = np.nonzero(mask)
    ids = lab[ys, xs]
    cell = (ys // c) * 10000 + xs // c
    n = 0
    order = np.argsort(ids, kind='stable')
    ids, cell = ids[order], cell[order]
    starts = np.flatnonzero(np.r_[True, ids[1:] != ids[:-1]])
    for a, b in zip(starts, np.r_[starts[1:], len(ids)]):
        if (cell[a:b] != cell[a]).any():
            n += 1
    return n


def enclosed(cells):
    """grey pixels of a frame that the frame's own grey border does not reach (holes between limbs, or art drawn in the grey)"""
    import numpy as np
    tot = 0
    flat = cells.reshape(-1, CANVAS, CANVAS, 4)
    for f in flat:
        g = f[..., 3] == 0
        seen = np.zeros_like(g)
        seen[0, :], seen[-1, :], seen[:, 0], seen[:, -1] = g[0, :], g[-1, :], g[:, 0], g[:, -1]
        while True:
            p = np.pad(seen, 1)
            grow = g & (seen | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:])
            if (grow == seen).all():
                break
            seen = grow
        tot += int((g & ~seen).sum())
    return tot


def addon_layers(cells):
    """(patterns[mount, y, direction, group, phase] (y 0 plain, 1 addon 1 over it, 2 addon 2 over it), stats)"""
    import numpy as np
    base = cells[:, 0]
    pats = np.zeros((2, 3) + cells.shape[2:], np.uint8)
    pats[:, 0] = base
    removed = 0
    for y in (1, 2):
        row = cells[:, y]
        on = row[..., 3] > 0
        diff = on & ((base[..., 3] == 0) | (row != base).any(axis=-1))
        pats[:, y] = np.where(diff[..., None], row, 0)
        removed += int(((base[..., 3] > 0) & ~on).sum())
    both = []
    for m in range(2):
        comp = pats[m, 0].copy()
        for y in (1, 2):
            on = pats[m, y][..., 3] > 0
            comp[on] = pats[m, y][on]
        want = cells[m, 3]
        drawn = (comp[..., 3] > 0) | (want[..., 3] > 0)
        differ = drawn & (comp != want).any(axis=-1)
        both.append(float(differ.sum()) / max(1, int(drawn.sum())))
    return pats, {'removed': removed, 'both_diff': both[0], 'both_diff_m': both[1]}


def feet(alpha, disp=(0, 0)):
    """(x, y) of the feet in tile pixels (gen_outfit_anchors.measure 'feet'), or None"""
    from gen_outfit_anchors import measure as anchor_measure
    m = anchor_measure(alpha, -(CANVAS - 32) - disp[0], -(CANVAS - 32) - disp[1], False, 'feet')
    return None if m is None else (m[0], m[1])


def standing(cells, mount=0):
    """the median feet point of the four directions (idle phase 0, no addon) and the spread"""
    pts = [feet(cells[mount, 0, d, 0, 0, ..., 3]) for d in range(4)]
    pts = [p for p in pts if p is not None]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (statistics.median(xs), statistics.median(ys)), [p[1] for p in pts]


def placement(cells):
    """((disp x, disp y), (short x, short y), standing point after) by the O585 rule, displacement only"""
    from gen_outfit_centre import TARGET
    (sx, sy), _ys = standing(cells)
    want = (int(round(sx - TARGET[0])), int(round(sy - TARGET[1])))
    disp = (max(0, want[0]), max(0, want[1]))
    short = (disp[0] - want[0], disp[1] - want[1])
    return disp, short, (sx - disp[0], sy - disp[1])


def distinct(frames):
    return len({f.tobytes() for f in frames})


def measure(key, src, path, new):
    """(table row, specs) of one sheet"""
    import numpy as np
    cells, rep = cut(path)
    if sha12(path) != src:
        raise SystemExit('%s: sha %s, the row wants %s' % (path, sha12(path), src))
    pats, st = addon_layers(cells)
    disp, short, after = placement(cells)
    _p, foot = standing(cells, 0)
    _p, mnt = standing(cells, 1)
    lift = statistics.median([a - b for a, b in zip(foot, mnt)]) if len(foot) == len(mnt) == 4 else 0
    walk = distinct([cells[0, 0, 2, 1, ph] for ph in range(PHASES)])
    idle = distinct([cells[0, 0, 2, 0, ph] for ph in range(PHASES)])
    on = cells[..., 3] > 0
    colours = len(np.unique(cells[..., :3][on].reshape(-1, 3), axis=0))
    r = {'key': key, 'src': src, 'new': new, 'disp_x': disp[0], 'disp_y': disp[1], 'stand_x': '%.1f' % after[0],
         'stand_y': '%.1f' % after[1], 'short_x': short[0], 'short_y': short[1], 'idle': idle, 'walk': walk,
         'colours': colours, 'removed': st['removed'], 'both_diff': '%.4f' % st['both_diff'],
         'both_diff_m': '%.4f' % st['both_diff_m'], 'mount_lift': '%g' % lift, 'enclosed_grey': rep['enclosed_grey']}
    if rep['crossing']:
        raise SystemExit('%s: %d parts of the art cross a cell edge: the cell origin is wrong' % (path, rep['crossing']))
    return r, specs_of(pats, disp)


def specs_of(pats, disp=(0, 0)):
    """[(Group, tiles)] idle then walk, tiles in the dat slot order (phase, mount, addon, direction, layer, tile y, tile x)"""
    from import_outfits import Group
    from gen_effects import tiles_of
    out = []
    for gtype, ms in ((0, IDLE_MS), (1, WALK_MS)):
        g = Group()
        g.gtype, g.w, g.h, g.exact, g.layers, g.px, g.py, g.pz, g.phases = gtype, 2, 2, 64, 1, 4, 3, 2, PHASES
        g.anim = (0, 0, 0, tuple([ms, ms] * PHASES))
        tiles = []
        for ph in range(PHASES):
            for z in range(2):
                for y in range(3):
                    for d in range(4):
                        t = tiles_of(pats[z, y, d, gtype, ph], 2, 2)
                        for hh in range(2):
                            for ww in range(2):
                                tiles.append(t[(ww, hh)])
        g.sprites = tuple(range(len(tiles)))
        out.append((g, tiles))
    return out


def flags_of(r):
    """(flag bytes, the flags as datspr reads them): the displacement"""
    from import_art_things import outfit_flags
    dx, dy = int(r['disp_x']), int(r['disp_y'])
    return outfit_flags({'key': r['key'], 'flags': 'displacement:%d:%d' % (dx, dy)}), {'displacement': (dx, dy)}


def measured(src_dirs, first=FIRST_NEW, outfits=OUTFITS):
    """[(row, specs)] of every sheet of OUTFITS, from the folders"""
    found = find_sheets(src_dirs)
    out = []
    for i, (key, src, *_r) in enumerate(outfits):
        if src not in found:
            raise SystemExit('no sheet with sha %s (%s) under %s' % (src, key, ', '.join(src_dirs)))
        out.append(measure(key, src, found[src], first + i))
    return out


def src_problems(src_dirs, table=None, sums=None):
    """the sheets cut again give the table's rows and the sums' digests"""
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    out = []
    by = {r['key']: r for r in t}
    for r, specs in measured(src_dirs):
        old = by.get(r['key'], {})
        for h in HEADER:
            if str(old.get(h)) != str(r[h]):
                out.append('%s: %s is %s in the table, the sheet gives %s' % (r['key'], h, old.get(h), r[h]))
        if s.get(r['src']) != W.spec_digest(specs):
            out.append('%s: the cut is not the one of owner_outfits.sums' % r['key'])
    return out


# ---------------------------------------------------------------- the server's ids file

def ids_text(table=None):
    t = rows() if table is None else table
    by = {r['key']: r for r in t}
    lines = ['-- chaos_owner_outfits_ids.lua: generated by client/tools/sprites/gen_owner_outfits.py ids (O1026), do not edit by hand.',
             '-- The six owner outfits of client pair 122 (outfits 3773-3778): one look for both sexes, both addons. Read by',
             '-- data/lib/chaos_owner_outfits.lua (the gate and the store) and server/tools/install_outfits.py (one entry per line).',
             'local M = {}', '', 'M.PAIR = %d' % PAIR, '', 'M.outfits = {']
    body = []
    for key, src, name, name_pt, desc in OUTFITS:
        r = by.get(key)
        look = int(r['new']) if r else 0
        body.append('\t{key = "%s", name = "%s", male = %d, female = %d, cost = %d, category = "Outfits", desc = "%s", namePt = "%s"}'
                    % (key, name, look, look, COST, desc, name_pt))
    lines.append(',\n'.join(body))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


def write_ids(check=False, path=IDS):
    text = ids_text()
    old = open(path, encoding='utf-8').read() if os.path.exists(path) else None
    if old == text:
        return []
    if check:
        return ['server/data/lib/chaos_owner_outfits_ids.lua is not up to date (run gen_owner_outfits.py ids)']
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return []


# ---------------------------------------------------------------- build and live

def build(dat, spr, out_dir, src_dirs, table=None, sums=None, first=FIRST_NEW, log=print, outfits=OUTFITS):
    """a pair with first - 1 outfits in -> OUT_DIR with one outfit per row (gen_wst_outfits.build: append, verify, check_pair)"""
    from datspr import Dat
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    if os.path.exists(out_dir):
        raise SystemExit('%s exists: remove it or name another folder' % out_dir)
    n = len(Dat(dat).outfits)
    if n != first - 1:
        raise SystemExit('refused: the input pair has %d outfits, this step needs %d (pair %d, or pair %d after '
                         'gen_spellcraft4_fx.py build)' % (n, first - 1, PAIR_BEFORE, PAIR_BEFORE))
    ms = measured(src_dirs, first, outfits)
    by = {}
    for (r, specs), want in zip(ms, t):
        if s.get(r['src']) != W.spec_digest(specs) or any(str(want.get(h)) != str(r[h]) for h in HEADER):
            raise SystemExit('refused: the sheet of %s does not cut to the committed table and sums' % r['key'])
        by[str(r['new'])] = specs
    return W.build(dat, spr, out_dir, None, table=t, first=first, log=log,
                   specs_of=lambda r: by[str(r['new'])], flags_of=flags_of)


def pair_assets():
    sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
    import client_pair
    return client_pair.PAIR_ASSETS


def live(dat, spr, table=None, sums=None, first=FIRST_NEW, log=print, assets=None):
    """every outfit at its id with the digest of the sums, its displacement, 2x2, one layer, 3 addon and 2 mount patterns. A pair
    whose outfits end before `first` passes as pending while client_pair.PAIR_ASSETS is under PAIR."""
    from datspr import Dat, Spr
    from import_outfits import parse_body
    t = rows() if table is None else table
    s = read_sums() if sums is None else sums
    d = Dat(dat)
    n = len(d.outfits)
    last = int(t[-1]['new'])
    if n < last:
        a = pair_assets() if assets is None else assets
        if a < PAIR and n <= first - 1:
            log('live: pending, the pair has %d outfits and PAIR_ASSETS is %d (the owner outfits come with pair %d)' % (n, a, PAIR))
            return []
        return ['the pair has %d outfits, the owner outfits end at %d' % (n, last)]
    sp = Spr(spr)
    out = []
    for r in t:
        nid = int(r['new'])
        if W.digest(d, sp, nid) != s.get(r['src']):
            out.append('outfit %d (%s): the pictures are not the ones of owner_outfits.sums' % (nid, r['key']))
        tm = d.outfit(nid)
        if dict(tm.flags) != flags_of(r)[1]:
            out.append('outfit %d (%s): flags %s, the table gives %s' % (nid, r['key'], dict(tm.flags), flags_of(r)[1]))
        gs = parse_body(d, tm)
        if [(g.w, g.h, g.layers, g.px, g.py, g.pz, g.phases) for g in gs] != [(2, 2, 1, 4, 3, 2, PHASES)] * 2:
            out.append('outfit %d (%s): not 2x2, one layer, 4 x 3 x 2 patterns, 8 phases in two groups' % (nid, r['key']))
    log('live: %d outfits %d to %d checked, %d problems' % (len(t), first, last, len(out)))
    return out


# ---------------------------------------------------------------- preview (never committed)

SCALE_LOOK = 2073                   # a class look of ours (2x2) next to them for size


def frames_of(d, sp, look):
    """{(group, direction, addons, mount): [RGBA 64 x 64 per phase]} of a 2x2 look; addons 0..3 composited as the client does"""
    import numpy as np
    from import_outfits import frame, parse_body
    out = {}
    gs = parse_body(d, d.outfit(look))
    for gi, g in enumerate(gs[:2]):
        for z in range(g.pz):
            for ad in range(4):
                for x in range(4):
                    lst = []
                    for ph in range(g.phases):
                        im = frame(g, sp, x, 0, z, ph).copy()
                        for y in (1, 2):
                            if ad & y and y < g.py:
                                o = frame(g, sp, x, y, z, ph)
                                on = o[..., 3] > 0
                                im[on] = o[on]
                        lst.append(np.ascontiguousarray(im))
                    out[(gi, x, ad, z)] = lst
    return out, gs


def preview(out_mp4, dat_path, spr_path, sheet_png=None, table=None, log=print):
    """OUT.mp4: each outfit at true size (x2) on a grass ground (item 4526), rows north / east / south / west, addons 0 then 1+2,
    idle 4 s then walk 4 s; a class look stands last for size. sheet_png: one still, every outfit x direction x (plain, 1+2,
    mounted)"""
    import shutil
    from PIL import Image, ImageDraw, ImageFont
    from datspr import Dat, Spr, render_thing
    t = rows() if table is None else table
    d, sp = Dat(dat_path), Spr(spr_path)
    font = ImageFont.load_default()
    ground = render_thing(d.items[4526 - 100], sp).convert('RGB')
    looks = [(int(r['new']), r['key']) for r in t] + [(SCALE_LOOK, 'class look')]
    data = []
    for nid, key in looks:
        fr, gs = frames_of(d, sp, nid)
        disp = d.outfit(nid).flags
        disp = dict(disp).get('displacement', (0, 0))
        disp = tuple(v - 65536 if v > 32767 else v for v in disp)
        data.append((nid, key, fr, gs, disp))
    cell, X0, LAB = 96, 48, 30

    def draw(kind, ms, ad, z, cols=None):
        Wd, Hd = X0 + cell * len(data), LAB + cell * 4
        im = Image.new('RGB', (Wd + Wd % 2, Hd + Hd % 2), (24, 24, 28))
        dr = ImageDraw.Draw(im)
        for y in range(LAB, Hd - 31, 32):
            for x in range(X0, Wd - 31, 32):
                im.paste(ground, (x, y))
        for c, (nid, key, fr, gs, disp) in enumerate(data):
            dr.text((X0 + c * cell + 2, 16), '%d %s' % (nid, key.replace('owner_', '')), font=font, fill=(235, 235, 235))
        for row in range(4):
            dr.text((2, LAB + row * cell + cell // 2 - 6), DIRS[row][:5], font=font, fill=(200, 200, 210))
            for c, (nid, key, fr, gs, disp) in enumerate(data):
                g = gs[kind] if kind < len(gs) else gs[0]
                lst = fr[(kind if kind < len(gs) else 0, row, ad, min(z, g.pz - 1))]
                durs = g.anim[3] if g.anim else (100, 100)
                a = lst[(ms // max(1, durs[0])) % len(lst)]
                img = Image.fromarray(a, 'RGBA')
                tx, ty = X0 + c * cell + cell - 48, LAB + row * cell + cell - 40
                im.paste(img, (tx - 32 - disp[0], ty - 32 - disp[1]), img)
        return im

    tmp = tempfile.mkdtemp(prefix='o1024prev')
    fps, count = 15, 0
    for part, (ad, z) in enumerate(((0, 0), (3, 0), (3, 1))):
        for tt in range(fps * 8):
            ms = tt * 1000 // fps
            im = draw(0 if ms < 4000 else 1, ms, ad, z)
            dr = ImageDraw.Draw(im)
            dr.text((2, 3), ('plain', 'addons', 'mounted')[part], font=font, fill=(255, 220, 120))
            im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
            im.save(os.path.join(tmp, 'f%05d.png' % count))
            count += 1
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(tmp, 'f%05d.png'),
                           '-c:v', 'libx264', '-crf', '28', '-an', '-pix_fmt', 'yuv420p', out_mp4])
    shutil.rmtree(tmp, ignore_errors=True)
    if sheet_png:
        parts = [draw(0, 0, 0, 0), draw(0, 0, 3, 0), draw(0, 0, 3, 1), draw(1, 300, 0, 0)]
        sh = Image.new('RGB', (parts[0].width * 2, sum(p.height for p in parts) * 2), (0, 0, 0))
        y = 0
        for label, p in zip(('idle, no addon', 'idle, addons 1+2', 'mounted pattern, addons 1+2', 'walk, no addon'), parts):
            ImageDraw.Draw(p).text((2, 3), label, font=font, fill=(255, 220, 120))
            p = p.resize((p.width * 2, p.height * 2), Image.NEAREST)
            sh.paste(p, (0, y))
            y += p.height
        sh.save(sheet_png)
    log('preview: %s, %d frames%s' % (out_mp4, count, (', ' + sheet_png) if sheet_png else ''))
    return out_mp4


# ---------------------------------------------------------------- command line

def srcs_of(a):
    out = []
    while '--src' in a:
        out.append(W.opt(a, '--src'))
    return out


def main(argv):
    a = list(argv)
    cmd = a.pop(0) if a else ''
    srcs = srcs_of(a)
    if cmd == 'check':
        p = problems() + write_ids(check=True)
        if srcs and not p:
            p += src_problems(srcs)
        for line in p:
            print('PROBLEM', line)
        print('owner_outfits: %d rows, %d problems%s' % (len(rows()), len(p), '' if srcs else ' (sheets not cut: no --src)'))
        return 1 if p else 0
    if cmd == 'table' and srcs:
        ms = measured(srcs)
        rs = [r for r, _s in ms]
        print(table_text(rs), end='')
        if '--write' in a:
            open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rs))
            open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text({r['src']: W.spec_digest(s) for r, s in ms}))
            print('wrote %s and %s' % (TABLE, SUMS))
        return 0
    if cmd == 'ids':
        p = write_ids(check='--check' in a)
        for line in p:
            print('PROBLEM', line)
        return 1 if p else 0
    if cmd == 'build' and len(a) == 3 and srcs:
        p = problems()
        if p:
            print('\n'.join(p))
            return 1
        ids = build(a[0], a[1], a[2], srcs)
        p = live(os.path.join(a[2], 'Tibia.dat'), os.path.join(a[2], 'Tibia.spr'), assets=PAIR)
        for line in p:
            print('PROBLEM', line)
        print('built %d outfits %d to %d' % (len(ids), ids[0], ids[-1]))
        return 1 if p else 0
    if cmd == 'live' and len(a) == 2:
        p = live(*a)
        for line in p:
            print('PROBLEM', line)
        return 1 if p else 0
    if cmd == 'preview' and len(a) >= 1:
        dat, spr, sheet = W.opt(a, '--dat'), W.opt(a, '--spr'), W.opt(a, '--sheet')
        if not (dat and spr and len(a) == 1):
            print(__doc__)
            return 2
        preview(a[0], dat, spr, sheet)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
