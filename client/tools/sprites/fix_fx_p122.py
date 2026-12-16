#!/usr/bin/env python3
"""The effect, missile and item art defects of the three pair 121 audits, fixed by rule in one step of pair 122
(ROADMAP O1034; client/MANIFEST.md "Effect and item fixes of pair 122 (O1034)").

python3 -I fix_fx_p122.py build DAT SPR OUT_DIR [--dry-run] [--write]   # the table on a copy of the pair
python3 -I fix_fx_p122.py live DAT SPR                                  # every row in its fixed form (pending below 122)
python3 -I fix_fx_p122.py check                                         # the table and sums agree, no pair needed
python3 -I fix_fx_p122.py measure DAT SPR [--after] [--out CSV]         # the audit numbers of every thing of the table

Why. Three audits of pair 121 (effects and missiles by use, item looks, NPC effects; numbers and contact sheets only) found
stock-id effects redrawn by the pack 36 import with a mesh, clipped art, a pink "blue", ends that stop at full size, art far
off the tile; our vfx effects with soft alpha; frame times out of the craft band (docs/SPRITE_CRAFT.md: effects 83-100 ms,
missiles 83 ms, item loops 100-150 ms); items whose loop jumps or holds one picture. The fixes are made from the pair alone:
no art is read from outside, viewed by a service or sent anywhere.

The table pair_fixes/fx_p122.csv (kind, id, op, args, reason): one row an op, rows of one thing in table order, each on the
result of the one before. The ops (group 0 unless named; every pattern, layer and phase):
  unstipple  fix_stipple.redraw at `stage=1|2` (O769 / O777: holes on the dither grid filled with the colour of their sides,
             the dim lattice dots of a fringe dropped); the stock ids the stipple stages left out (STOCK guard of O777).
  bridge     a dotted fringe or ring (art pixels with no art on a side, every second pixel) joined: a clear pixel between two
             such dots along a row or a column takes the colour of the left / upper one; the dots become a line.
  demesh     clean_pack_dither.mesh_mask (the pair 66 rule): the checker and lattice dots of a cut glow go.
  strays     isolated pixels (no 8-neighbour) darker than `luma` (default `median`: the frame's art median) go; a brighter one
             is a spark and stays (the O734 stray rule).
  quantise   soft alpha to the house levels: under `lo` 0, from `lo` to `hi` the glow level 144, at `hi` or over 255; the colour
             of every kept pixel stays (the core keeps its 255, a soft halo becomes the one glow level of O587).
  hue        pixels whose hue is in `from=A-B` (degrees) and saturation over `sat` move to the hue `to` (+ their offset from the
             middle of the range): the ramp's value and saturation stay, only the hue turns.
  shift      every frame moved by `dx`, `dy` whole pixels inside its canvas; refused when a pixel would leave the canvas.
  feather    the art on the canvas edge that the import cut: in the outer `width` rows / columns a pixel at 255 takes the glow
             level, the outermost row / column goes, so a cut line reads as a fade (no pixel is added).
  fade       `steps` phases appended after the last phase with art: the last picture at the glow level, then its core eroded
             by a tenth of the art's short side a step (at least 1 px) at the glow level, each at the last phase's time; an
             effect that stopped at full size ends.
  keep       the phases `keep=A-B,...` of `of=N` stay (their own times): a long hold of one picture is shortened.
  retime     every phase's time scaled so the median becomes `ms` (the row's `from` is the median it must find); ratios kept.
             With `floor` instead: every phase under `floor` ms is raised to it, longer ones stay (a hold before a glint).
  pingpong   phases 0..N-1 then N-2..1 (their own times): a loop whose last phase jumps back to the first closes.
  still      every phase shows the picture most phases hold, the phase count and the animator kept (the item wire): a
             loop that blips one picture.
  shimmer    the brightest third of every phase's art brightened by 1 + amp * (1 - cos) / 2 over the loop: a glint that shows.
Pixel ops count what they change; the row's `n` is that count and the build stops when it differs (so a table of another pair
cannot apply). Phase ops check `of`. Frame sizes, patterns, layers, flags and ids never change (only `keep`, `fade` and
`pingpong` change a phase count, never to 1: an animated item keeps its phase byte on the wire, the build refuses it); a
changed tile is a new sprite record after the pair's last, no record of the pair is rewritten, every other thing is byte for
byte (fix_pack_fx.verify).

pair_fixes/fx_p122.sums: the digest (fix_pack_fx.digest) of every thing of the table in pair 121 (`before`) and after the build.
The build refuses an input thing in neither form and an output that differs from the sums (--write writes the table counts
and the sums instead). `live`: every thing in its after form, or in its before form while client_pair.PAIR_ASSETS is older than
PAIR (pending). fixed_ids / forms give the other tools' live checks the things in their fixed form (fix_pack_fx.forms,
fix_stipple, fix_dissolve_tail, gen_gap_fx, gen_area_fx and the other FP users; gen_missile_fx by the retime rows;
gen_spell_vfx, gen_rune_potion_art and gen_item_packs skip the fixed ids, which this tool's own live holds).
The step runs last of pair 122, after fix_idle_breath.py; the two touch disjoint things (outfits there, effects, missiles and
items here), so either order builds: no md5 rule on either side. Deterministic: the same pair and table give the same bytes. Needs numpy.
"""
import argparse
import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import anim_fixes as AF  # noqa: E402
import fix_pack_fx as FP  # noqa: E402
import import_donor_things as idt  # noqa: E402

PAIR = 122                      # client_pair.PAIR_FX_FIXES
OLD = 121
TABLE = os.path.join(HERE, 'pair_fixes', 'fx_p122.csv')
SUMS = os.path.join(HERE, 'pair_fixes', 'fx_p122.sums')
COLS = ['kind', 'id', 'op', 'args', 'reason']
GLOW = 144
KINDS = ('effect', 'missile', 'item')


# ------------------------------------------------------------------------------------------------ helpers
def bounds(s):
    """'0-3,5' -> [0, 1, 2, 3, 5]"""
    out = []
    for part in s.split(','):
        a, _, b = part.partition('-')
        out += list(range(int(a), int(b or a) + 1))
    return out


def each_frame(store, ts, fn):
    """fn(img) -> (img, n) on every frame of group 0; returns the total n (AF.map_frames)"""
    return AF.map_frames(store, ts, fn)


def need_of(ts, a):
    g = ts.groups[0]
    if 'of' in a and g['phases'] != int(a['of']):
        raise SystemExit('%s %d: %d phases, the row wants %s' % (ts.cat, ts.id, g['phases'], a['of']))
    return g


def hsv(rgb):
    r, g, b = (rgb[..., i].astype(np.float64) / 255.0 for i in range(3))
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-9
    rr = m & (mx == r)
    gg = m & (mx == g) & ~rr
    bb = m & ~rr & ~gg
    h[rr] = ((g - b)[rr] / d[rr]) % 6
    h[gg] = (b - r)[gg] / d[gg] + 2
    h[bb] = (r - g)[bb] / d[bb] + 4
    s = np.where(mx > 1e-9, d / np.maximum(mx, 1e-9), 0)
    return h * 60.0, s, mx


def rgb_of(h, s, v):
    h = (h % 360.0) / 60.0
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    r = np.choose(i, [v, q, p, p, t, v])
    g = np.choose(i, [t, v, v, q, p, p])
    b = np.choose(i, [p, p, t, v, v, q])
    return np.clip(np.floor(np.stack([r, g, b], -1) * 255 + 0.5), 0, 255).astype(np.uint8)


def k4(on):
    q = np.pad(on, 1, constant_values=False)
    return q[:-2, 1:-1].astype(np.int8) + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]


def k8(on):
    q = np.pad(on, 1, constant_values=False).astype(np.int8)
    h, w = on.shape
    s = np.zeros(on.shape, np.int8)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            if dy != 1 or dx != 1:
                s += q[dy:dy + h, dx:dx + w]
    return s


def luma(rgb):
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


# ------------------------------------------------------------------------------------------------ ops (-> count changed)
def op_unstipple(store, ts, a):
    import fix_stipple
    st = int(a.get('stage', '1'))

    def fn(img):
        new, f, d = fix_stipple.redraw(img, st)
        return new, f + d
    return each_frame(store, ts, fn)


def bridge_plan(img):
    """(fill mask, source of the colour: 0 left / 1 up) of the gaps of a dotted line: a clear pixel between two dots (art
    pixels with no art on a side) along a row or a column"""
    on = img[..., 3] > 0
    dot = on & (k4(on) == 0)
    q = np.pad(dot, 1, constant_values=False)
    left, right, up, down = q[1:-1, :-2], q[1:-1, 2:], q[:-2, 1:-1], q[2:, 1:-1]
    row = ~on & left & right
    col = ~on & up & down & ~row
    return row, col


def op_bridge(store, ts, a):
    def fn(img):
        row, col = bridge_plan(img)
        n = int(row.sum() + col.sum())
        if not n:
            return img, 0
        ys, xs = np.nonzero(row)
        img[ys, xs] = img[ys, xs - 1]
        ys, xs = np.nonzero(col)
        img[ys, xs] = img[ys - 1, xs]
        return img, n
    return each_frame(store, ts, fn)


def op_demesh(store, ts, a):
    import clean_pack_dither as cpd

    def fn(img):
        m = cpd.mesh_mask(img)
        img[m] = 0
        return img, int(m.sum())
    return each_frame(store, ts, fn)


def op_strays(store, ts, a):
    def fn(img):
        on = img[..., 3] > 0
        lu = luma(img[..., :3].astype(np.float64))
        lm = float(np.median(lu[on])) if a.get('luma', 'median') == 'median' and on.any() else float(a.get('luma', 0))
        m = on & (k8(on) == 0) & (lu < lm)
        img[m] = 0
        return img, int(m.sum())
    return each_frame(store, ts, fn)


def op_quantise(store, ts, a):
    lo, hi = int(a.get('lo', 64)), int(a.get('hi', 200))

    def fn(img):
        al = img[..., 3]
        soft = (al > 0) & (al != GLOW) & (al != 255)
        n = int(soft.sum())
        if not n:
            return img, 0
        drop = soft & (al < lo)
        mid = soft & (al >= lo) & (al < hi)
        top = soft & (al >= hi)
        img[drop] = 0
        al[mid] = GLOW
        al[top] = 255
        return img, n
    return each_frame(store, ts, fn)


def op_hue(store, ts, a):
    h0, h1 = (float(v) for v in a['from'].split('-'))
    to, smin = float(a['to']), float(a.get('sat', 0.12))
    mid = (h0 + h1) / 2.0

    def fn(img):
        on = img[..., 3] > 0
        h, s, v = hsv(img)
        inr = ((h >= h0) & (h <= h1)) if h0 <= h1 else ((h >= h0) | (h <= h1))
        m = on & inr & (s >= smin)
        if not m.any():
            return img, 0
        off = ((h - mid + 180.0) % 360.0) - 180.0
        img[..., :3][m] = rgb_of(to + off, s, v)[m]
        return img, int(m.sum())
    return each_frame(store, ts, fn)


def op_shift(store, ts, a):
    dx, dy = int(a.get('dx', 0)), int(a.get('dy', 0))

    def fn(img):
        on = img[..., 3] > 0
        ys, xs = np.nonzero(on)
        if not len(xs):
            return img, 0
        h, w = on.shape
        if xs.min() + dx < 0 or xs.max() + dx >= w or ys.min() + dy < 0 or ys.max() + dy >= h:
            raise SystemExit('%s %d: shift %d,%d would cut art off the canvas' % (ts.cat, ts.id, dx, dy))
        out = np.zeros_like(img)
        out[ys + dy, xs + dx] = img[ys, xs]
        return out, int(len(xs))
    return each_frame(store, ts, fn)


def op_feather(store, ts, a):
    width = int(a.get('width', 2))
    sides = a.get('sides', 'nesw')

    def fn(img):
        al = img[..., 3]
        h, w = al.shape
        band = np.zeros((h, w), bool)
        outer = np.zeros((h, w), bool)
        if 'n' in sides:
            band[:width] = True
            outer[0] = True
        if 's' in sides:
            band[h - width:] = True
            outer[h - 1] = True
        if 'w' in sides:
            band[:, :width] = True
            outer[:, 0] = True
        if 'e' in sides:
            band[:, w - width:] = True
            outer[:, w - 1] = True
        cut = outer & (al > 0)
        soft = band & ~outer & (al == 255)
        n = int(cut.sum()) + int(soft.sum())
        img[cut] = 0
        al[soft] = GLOW
        return img, n
    return each_frame(store, ts, fn)


def last_art_phase(store, g):
    for p in range(g['phases'] - 1, -1, -1):
        if any(AF.frame(store, g, *k)[..., 3].any() for k in AF.phase_keys(g, p)):
            return p
    return 0


def erode_px(on):
    """pixels a fade step takes off the edge: a tenth of the art's short side, at least 1"""
    ys, xs = np.nonzero(on)
    if not len(ys):
        return 1
    return max(1, int(min(ys.max() - ys.min() + 1, xs.max() - xs.min() + 1) / 10))


def op_fade(store, ts, a):
    g = need_of(ts, a)
    n = int(a.get('steps', 2))
    src = last_art_phase(store, g)
    blk = AF.block(g)
    durs = AF.durations(g)
    d = durs[src] if g['anim'] else (100, 100)
    count = 0
    pics = [AF.frame(store, g, *k) for k in AF.phase_keys(g, src)]
    keys = AF.phase_keys(g, src)
    newd = list(durs)
    for step in range(1, n + 1):
        g['sprites'] = g['sprites'] + [0] * blk
        g['phases'] += 1
        newd.append(d)
        p = g['phases'] - 1
        for k, img in zip(keys, pics):
            f = img.copy()
            on = f[..., 3] > 0
            if step >= 2:
                core = on
                for _ in range((step - 1) * erode_px(on)):
                    core = core & (k4(core) == 4)
                f[on & ~core] = 0
                on = core
            f[..., 3][on] = np.minimum(f[..., 3][on], GLOW)
            count += int(on.sum())
            AF.put_frame(store, g, f, *(k[:4] + (p,)))
    head = g['anim'][0] if g['anim'] else (1, 0, 0)
    g['anim'] = (head, tuple(v for x in newd for v in x))
    ts.log.append(('0', 'fade', 'phase %d' % src, '%d phases appended' % n))
    return count


def op_keep(store, ts, a):
    g = need_of(ts, a)
    AF.set_phases(ts, g, bounds(a['keep']))
    return g['phases']


def op_retime(store, ts, a):
    if 'floor' in a:
        return op_floor(store, ts, a)
    target = float(a['ms'])
    n = 0
    for gi, g in enumerate(ts.groups):
        if not g['anim']:
            continue
        durs = AF.durations(g)
        med = float(np.median([x[1] for x in durs]))
        if gi == 0 and 'from' in a and int(round(med)) != int(a['from']):
            raise SystemExit('%s %d: median %d ms, the row wants %s' % (ts.cat, ts.id, med, a['from']))
        f = target / med
        nd = [(max(1, int(round(x[0] * f))), max(1, int(round(x[1] * f)))) for x in durs]
        g['anim'] = (g['anim'][0], tuple(v for x in nd for v in x))
        n += g['phases']
    ts.log.append(('*', 'retime', 'median', '%d ms' % target))
    return n


def op_floor(store, ts, a):
    """every phase under `floor` ms raised to it, the others kept (a long hold before a glint sweep stays)"""
    fl = int(a['floor'])
    n = 0
    for gi, g in enumerate(ts.groups):
        if not g['anim']:
            continue
        durs = AF.durations(g)
        if gi == 0 and 'from' in a and int(round(float(np.median([x[1] for x in durs])))) != int(a['from']):
            raise SystemExit('%s %d: median %s ms, the row wants %s' % (ts.cat, ts.id, np.median([x[1] for x in durs]), a['from']))
        nd = [(max(x[0], fl), max(x[1], fl)) for x in durs]
        n += sum(1 for x, y in zip(durs, nd) if x != y)
        g['anim'] = (g['anim'][0], tuple(v for x in nd for v in x))
    ts.log.append(('*', 'retime', 'floor', '%d ms' % fl))
    return n


def op_pingpong(store, ts, a):
    g = need_of(ts, a)
    n = g['phases']
    AF.set_phases(ts, g, list(range(n)) + list(range(n - 2, 0, -1)))
    return g['phases']


def op_still(store, ts, a):
    """every phase shows the picture most phases hold (its sprites); the phase count and the animator stay, so the server's phase byte of an
    animated item (FLAG_ANIMATION, check_item_wire.py) still has a reader"""
    g = need_of(ts, a)
    blk = AF.block(g)
    ph = [g['sprites'][p * blk:(p + 1) * blk] for p in range(g['phases'])]
    first = max(ph, key=lambda s: (ph.count(s), -ph.index(s)))       # the picture held longest (the first of a tie)
    n = sum(1 for s in ph if s != first)
    g['sprites'] = first * g['phases']
    ts.log.append(('0', 'still', 'phase 0', '%d phases' % g['phases']))
    return n


def op_shimmer(store, ts, a):
    amp = float(a.get('amp', 0.5))
    share = float(a.get('top', 0.34))
    g = ts.groups[0]
    n = g['phases']
    count = 0
    for k in AF.frames_of(g):
        p = k[4]
        img = AF.frame(store, g, *k)
        on = img[..., 3] > 0
        if not on.any():
            continue
        lu = luma(img[..., :3].astype(np.float64))
        cut = np.quantile(lu[on], 1 - share)
        m = on & (lu >= cut)
        fct = 1.0 + amp * (1.0 - np.cos(2 * np.pi * p / n)) / 2.0
        if fct == 1.0:
            continue
        img[..., :3][m] = np.clip(np.floor(img[..., :3][m].astype(np.float64) * fct + 0.5), 0, 255).astype(np.uint8)
        AF.put_frame(store, g, img, *k)
        count += int(m.sum())
    return count


OPS = {'unstipple': op_unstipple, 'bridge': op_bridge, 'demesh': op_demesh, 'strays': op_strays, 'quantise': op_quantise, 'hue': op_hue,
       'shift': op_shift, 'feather': op_feather, 'fade': op_fade, 'keep': op_keep, 'retime': op_retime,
       'pingpong': op_pingpong, 'still': op_still, 'shimmer': op_shimmer}


# ------------------------------------------------------------------------------------------------ table and sums
def read_table(path=TABLE):
    rows = []
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['kind'] not in KINDS:
                raise SystemExit('%s: kind %r' % (path, r['kind']))
            if r['op'] not in OPS:
                raise SystemExit('%s: unknown op %r' % (path, r['op']))
            r['id'] = int(r['id'])
            rows.append(r)
    return rows


def write_table(rows, path=TABLE):
    buf = io.StringIO()
    w = csv.DictWriter(buf, COLS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k: r[k] for k in COLS})
    open(path, 'w', encoding='utf-8', newline='').write(buf.getvalue())


def set_n(args, n):
    a = [p for p in args.split(';') if p.strip() and not p.strip().startswith('n=')]
    return ';'.join(a + ['n=%d' % n])


def read_sums(path=SUMS):
    return FP.read_sums(path)


def write_sums(rows, path=SUMS):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# kind id before after: sha256 (first 24 hex, fix_pack_fx.digest) of the thing in pair 121 and after '
                'fix_fx_p122.py build (O1034)\n')
        for (kind, i), (b, a) in sorted(rows.items()):
            f.write('%s %d %s %s\n' % (kind, i, b, a))


def keys_of(rows):
    return sorted({(r['kind'], r['id']) for r in rows})


# ------------------------------------------------------------------------------------------------ apply
def apply(rows, things, store, write=False, log=print):
    """the rows on the parsed things: {(kind, id): TS}; with `write` the rows' `n` are set to the counts"""
    edited = {}
    for r in rows:
        key = (r['kind'], r['id'])
        if key not in edited:
            t = FP.thing_of(things, *key)
            if t is None:
                raise SystemExit('%s %d is not in the pair' % key)
            edited[key] = AF.TS(t)
        ts = edited[key]
        a = AF.args_of(r['args'])
        n = OPS[r['op']](store, ts, a)
        if write:
            r['args'] = set_n(r['args'], n)
        elif 'n' in a and int(a['n']) != n:
            raise SystemExit('%s %d %s: changes %d, the row says %s' % (key[0], key[1], r['op'], n, a['n']))
        log('  %s %d %s %s: %d' % (key[0], key[1], r['op'], r['args'], n))
    return edited


def build(dat_path, spr_path, out_dir=None, dry_run=False, write=False, table=TABLE, sums_path=SUMS, log=print, want=None):
    """-> ({(kind, id): (before, after)}, things, store, edited)"""
    if out_dir and os.path.abspath(os.path.dirname(dat_path)) == os.path.abspath(out_dir):
        raise SystemExit('out-dir must differ from the input dir')
    rows = read_table(table)
    keys = keys_of(rows)
    d, spr, things = FP.load(dat_path, spr_path)
    store = AF.Store(spr)
    before = {}
    for k in keys:
        t = FP.thing_of(things, *k)
        if t is None:
            raise SystemExit('%s %d is not in the pair' % k)
        before[k] = FP.digest(store, AF.TS(t).groups)
    sums = read_sums(sums_path)
    if not write:
        bad = [k for k in keys if sums.get(k, (None,))[0] != before[k]]
        if bad and sums and all(sums.get(k, (None, None))[1] == before[k] for k in keys):
            log('every thing of the table is in its fixed form already: nothing to do')
            return {k: sums[k] for k in keys}, things, store, {}
        if bad:
            raise SystemExit('%d things are not in their pair %d form (first %s): not this pair' % (len(bad), OLD, bad[:3]))
    edited = apply(rows, things, store, write, log)
    for (kind, i), ts in edited.items():
        t = ts.orig
        if idt.entry_bytes(t.cat, t.flags, t.groups) != d[t.raw[0]:t.raw[1]]:
            raise SystemExit('%s %d: its entry does not round-trip; refusing' % (kind, i))
    for (kind, i), ts in edited.items():
        for go, gn in zip(ts.orig.groups, ts.groups):
            if go['phases'] > 1 and gn['phases'] < 2:
                raise SystemExit('%s %d: an animated thing would lose its animation (the item wire reads a phase byte); '
                                 'refusing' % (kind, i))
    got = {k: (before[k], FP.digest(store, edited[k].groups)) for k in keys}
    same = [k for k, (b, a) in got.items() if b == a]
    if same:
        raise SystemExit('%d things of the table do not change: %s' % (len(same), same[:5]))
    log('things changed: %d, new sprites: %d' % (len(edited), len(store.recs)))
    if write:
        idle = [r for r in rows if AF.args_of(r['args']).get('n') == '0']
        for r in idle:
            log('dropped (changes nothing): %s %d %s %s' % (r['kind'], r['id'], r['op'], r['args']))
        rows = [r for r in rows if r not in idle]
        write_table(rows, table)
        write_sums(got, sums_path)
        log('wrote %s and %s (%d things)' % (table, sums_path, len(got)))
    elif got != {k: sums.get(k) for k in keys}:
        bad = [k for k in keys if sums.get(k) != got[k]]
        raise SystemExit('%d things differ from %s (first %s): run with --write after a review' % (
            len(bad), os.path.basename(sums_path), bad[:3]))
    if dry_run or not out_dir:
        log('dry run: nothing written')
        return got, things, store, edited
    write_pair(d, spr, things, store, edited, out_dir, got, log)
    return got, things, store, edited


def write_pair(d, spr, things, store, edited, out_dir, got, log):
    import hashlib
    out_size = len(spr.m) + 4 * len(store.recs) + sum(len(r) for r in store.recs)
    os.makedirs(out_dir, exist_ok=True)
    st = os.statvfs(out_dir)
    if st.f_bavail * st.f_frsize < out_size + len(d) + (64 << 20):
        raise SystemExit('not enough disk space for the output pair (%s bytes)' % f'{out_size:,}')
    out = bytearray(d[:things['item'][0].raw[0]])
    for cat in AF.CATS:
        for t in things[cat]:
            ts = edited.get((cat, t.id))
            out += ts.entry() if ts else d[t.raw[0]:t.raw[1]]
    nd, ns = os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr')
    open(nd, 'wb').write(out)
    idt.write_spr(ns, spr.signature, spr.m, spr.count, store.recs)
    log('wrote %s (md5 %s), %s; %d sprite records appended' % (nd, hashlib.md5(out).hexdigest(), ns, len(store.recs)))
    FP.verify(d, bytes(out), things, edited, store, spr, ns, got, log, same_time=False)   # fade / keep / pingpong / retime change the time


# ------------------------------------------------------------------------------------------------ forms and live
_FORMS = {}


def forms(dat_path, spr_path, sums_path=SUMS):
    """{(kind, id): 'after' | 'before' | None} of every thing of the sums in this pair (cached by path and size)"""
    sums = read_sums(sums_path)
    key = (os.path.abspath(dat_path), os.path.getsize(dat_path), os.path.abspath(spr_path), os.path.getsize(spr_path),
           tuple(sorted(sums.items())))
    if key in _FORMS:
        return _FORMS[key]
    _d, spr, things = FP.load(dat_path, spr_path)
    store = AF.Store(spr)
    out = {}
    for k, (b, a) in sums.items():
        t = FP.thing_of(things, *k)
        try:
            got = FP.digest(store, AF.TS(t).groups) if t is not None else None
        except (KeyError, IndexError, ValueError):      # a sprite id past the pair's records: not this form
            got = None
        out[k] = 'after' if got == a else 'before' if got == b else None
    _FORMS[key] = out
    return out


def fixed_ids(dat_path, spr_path):
    """{(kind, id)} this pair holds in their O1034 fixed form: the other tools' live checks take that form as theirs"""
    if not os.path.exists(SUMS):
        return set()
    return {k for k, v in forms(dat_path, spr_path).items() if v == 'after'}


def fixed_items(dat_path, spr_path):
    """the client ids of the items in their fixed form"""
    return {i for k, i in fixed_ids(dat_path, spr_path) if k == 'item'}


def later(key, digests, sums=None):
    """the digests a thing may have in a pair: `digests` (the forms another tool takes as its own) and the O1034 fixed
    form of any of them. The other tools' live checks call it so the pair 122 form counts as theirs."""
    sums = read_sums() if sums is None else sums
    out = set(digests)
    b, a = sums.get(key, (None, None))
    if b in out:
        out.add(a)
    return out


def pair_assets():
    import recentre_effects as RC
    return RC.pair_assets()


def live(dat_path, spr_path, assets=None, sums_path=SUMS, log=print):
    assets = pair_assets() if assets is None else assets
    sums = read_sums(sums_path)
    if not sums:
        log('%s is missing or empty' % sums_path)
        return 1
    f = forms(dat_path, spr_path, sums_path)
    n = {'after': 0, 'before': 0, None: 0}
    bad = []
    for k, v in sorted(f.items()):
        n[v] += 1
        if v is None or (v == 'before' and assets >= PAIR):
            bad.append('%s %d: %s' % (k[0], k[1], 'neither form' if v is None else 'the pair %d form: the fix is due since pair %d'
                                      % (OLD, PAIR)))
    for b in bad:
        log(b)
    state = ('fixed' if n['after'] == len(f) else 'pending (pair %d, windows-assets has pair %d)' % (PAIR, assets)
             if not bad else 'NOT OK')
    log('fx fixes of pair 122: %d things, %d fixed, %d in the pair %d form, %d neither: %s' % (
        len(f), n['after'], n['before'], OLD, n[None], state))
    return 1 if bad else 0


def check(table=TABLE, sums_path=SUMS, log=print):
    """the table and the sums name the same things, every row's op is known and has its count"""
    rows = read_table(table)
    sums = read_sums(sums_path)
    bad = []
    if set(keys_of(rows)) != set(sums):
        bad.append('the table names %d things, the sums %d' % (len(keys_of(rows)), len(sums)))
    for r in rows:
        a = AF.args_of(r['args'])
        if 'n' not in a:
            bad.append('%s %d %s: no count n' % (r['kind'], r['id'], r['op']))
        if not r['reason'].strip():
            bad.append('%s %d %s: no reason' % (r['kind'], r['id'], r['op']))
    if sorted(k for k in sums if sums[k][0] == sums[k][1]):
        bad.append('a thing of the sums does not change')
    sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'server', 'tools'))
    import client_pair
    if getattr(client_pair, 'PAIR_FX_FIXES', None) != PAIR:
        bad.append('client_pair.PAIR_FX_FIXES is %s, the tool has pair %d' % (getattr(client_pair, 'PAIR_FX_FIXES', None), PAIR))
    for b in bad:
        log(b)
    log('fx_p122 table: %d rows, %d things: %s' % (len(rows), len(sums), 'NOT OK' if bad else 'ok'))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ measure (the audit numbers)
def frames_for(store, g, kind):
    x, y = (2, 1) if kind == 'missile' and g['px'] >= 3 and g['py'] >= 3 else (0, 0)
    return [AF.frame(store, g, x=x, y=y, phase=p) for p in range(g['phases'])]


def metrics(store, ts):
    """the audit numbers of a thing: mesh (max checker share of a frame of 30+ pixels), semi (alpha not 0/144/255 share),
    lone (isolated pixels a frame), edge (most hard pixels on one canvas side), fade (last area over peak), ms (median),
    closure (last-to-first change over the mean change), centre (art centre against the canvas centre at the peak)"""
    import craft_check as CC
    g = ts.groups[0]
    fr = frames_for(store, g, ts.cat)
    area, chk, semi, tot, lone, edge = [], 0.0, 0, 0, 0, 0
    cen = (0.0, 0.0)
    for f in fr:
        al = f[..., 3]
        on = al > 0
        n = int(on.sum())
        area.append(n)
        if not n:
            continue
        n4, n8 = k4(on), k8(on)
        nd = n8 - n4
        c = int(((on & (n4 == 0) & (nd >= 2)) | ((~on) & (n4 == 4) & (nd == 0))).sum())
        if n >= 30:
            chk = max(chk, c / n)
        v = al[on]
        semi += int(((v != GLOW) & (v != 255)).sum())
        tot += n
        lone += int((on & (n8 == 0)).sum())
        hard = al >= 200
        edge = max(edge, int(hard[0].sum()), int(hard[-1].sum()), int(hard[:, 0].sum()), int(hard[:, -1].sum()))
    nn = sum(1 for x in area if x)
    pk = int(np.argmax(area)) if area else 0
    if area and area[pk]:
        al = fr[pk][..., 3]
        ys, xs = np.nonzero(al > 0)
        w = al[al > 0].astype(float)
        H, W = al.shape
        cen = (float((xs * w).sum() / w.sum()) - (W - 16), float((ys * w).sum() / w.sum()) - (H - 16))
    durs = [x[1] for x in AF.durations(g)] if g['anim'] else [0]
    seq = CC.seq_metrics(fr, durs) if len(fr) > 1 else {}
    return {'phases': g['phases'], 'ms': float(np.median(durs)), 'mesh': round(chk, 3), 'semi': round(semi / max(1, tot), 3),
            'lone': round(lone / max(1, nn), 1), 'edge': edge, 'fade': round(area[-1] / max(1, max(area)), 3) if area else 0,
            'closure': seq.get('closure', ''), 'cx': round(cen[0], 1), 'cy': round(cen[1], 1)}


MCOLS = ['phases', 'ms', 'mesh', 'semi', 'lone', 'edge', 'fade', 'closure', 'cx', 'cy']


def measure(dat_path, spr_path, out=None, table=TABLE, log=print):
    """the numbers of every thing of the table before (this pair) and after the rows (in memory, nothing written)"""
    rows = read_table(table)
    keys = keys_of(rows)
    _d, spr, things = FP.load(dat_path, spr_path)
    store = AF.Store(spr)
    before = {k: metrics(store, AF.TS(FP.thing_of(things, *k))) for k in keys}
    edited = apply(rows, things, store, write=True, log=lambda *_: None)
    after = {k: metrics(store, edited[k]) for k in keys}
    lines = []
    for k in keys:
        b, a = before[k], after[k]
        ops = '+'.join(r['op'] for r in rows if (r['kind'], r['id']) == k)
        lines.append([k[0], k[1], ops] + ['%s>%s' % (b[c], a[c]) for c in MCOLS])
    if out:
        with open(out, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['kind', 'id', 'ops'] + MCOLS)
            w.writerows(lines)
    for ln in lines:
        log(' '.join(str(x) for x in ln))
    return before, after


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('dat')
    b.add_argument('spr')
    b.add_argument('out_dir', nargs='?')
    b.add_argument('--dry-run', action='store_true')
    b.add_argument('--write', action='store_true')
    for name in ('live', 'measure'):
        c = sub.add_parser(name)
        c.add_argument('dat')
        c.add_argument('spr')
        if name == 'measure':
            c.add_argument('--out')
    sub.add_parser('check')
    a = ap.parse_args(argv)
    if a.cmd == 'build':
        if not a.out_dir and not a.dry_run and not a.write:
            ap.error('build needs OUT_DIR, --dry-run or --write')
        build(a.dat, a.spr, a.out_dir, a.dry_run or not a.out_dir, a.write)
        return 0
    if a.cmd == 'live':
        return live(a.dat, a.spr)
    if a.cmd == 'measure':
        measure(a.dat, a.spr, a.out)
        return 0
    return check()


if __name__ == '__main__':
    sys.exit(main())
