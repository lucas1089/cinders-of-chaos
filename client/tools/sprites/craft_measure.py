#!/usr/bin/env python3
"""Sweep of the owner's sprite library for the craft bar (O887; docs/SPRITE_CRAFT.md).

    python3 -I craft_measure.py run --src DIR ... --out STATS.jsonl [--cap N] [--jobs N] [--vols 001,002]
    python3 -I craft_measure.py bar --stats STATS.jsonl [--write]      # -> craft_bar.json (bands per kind)

`run` walks every thing of every volume: the dat is parsed as data (each thing in the first flag-table format whose parse lets the
next things parse, with a resync over a damaged stretch, like gen_library_realms.walk), every thing gives a metadata row (kind,
size, patterns, phases, durations, loop mode, groups, displacement, light, border runs), and the things of a volume with sprites
are measured by craft_check.measure (frame 0 south, layer 0, and every phase up to 16), at most --cap a kind and volume, chosen by
a seeded shuffle; equal pictures are measured once. The volumes are the stems of the --src folders as in gen_library_realms.py
(`<stem>.dat` and `<stem>.sprz`, the sprz may lie in another folder; the stem without -NNN is volume 001). Nothing in the folders
is run. The stats file holds volume and thing numbers: it stays on the measuring machine (a scratch folder), never in git.

`bar` turns the stats into craft_bar.json: per kind the count, the 10th / 50th / 90th percentile of every number, and the checked
bands (CHECKS below: lo = p10, hi = p90, one side only where the other is no fault). craft_bar.json holds numbers only: no volume
name, no thing id, no picture. Needs numpy and, for the sprites, zstandard.
"""
import argparse
import collections
import hashlib
import json
import os
import random
import re
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import craft_check as CC  # noqa: E402
from datspr import TABLES, _DATA, DEFAULT_EXTRA  # noqa: E402

FORMATS = [(t, a, u, g) for t in ('new', 'old') for a in (True, False) for u in (True, False) for g in (False, True)]
MAX_PHASES = 16
RESYNC = 300000

# numbers each kind is held to: metric -> sides ('lo', 'hi' or both); the band is the library's p10..p90
COMMON = {'colour_density': 'lohi', 'ramp_main': 'lo', 'hue_turn': 'lo', 'rim_dark': 'lohi', 'outline_black': 'hi',
          'noise': 'lohi', 'dither': 'hi', 'cluster': 'lohi', 'lone': 'hi', 'flat_runs': 'hi', 'specks': 'hi',
          'lit_x': 'hi', 'luma_p95': 'lo', 'sat_mean': 'lohi'}
CHECKS = {
    'ground': {'colour_density': 'lohi', 'ramp_main': 'lo', 'noise': 'lohi', 'dither': 'hi', 'cluster': 'lohi',
               'lone': 'hi', 'flat_runs': 'hi', 'seam': 'hi', 'sat_mean': 'lohi', 'luma_p95': 'lo', 'hue_turn': 'lo'},
    'liquid': {'colour_density': 'lohi', 'noise': 'lohi', 'dither': 'hi', 'seam': 'hi', 'phases': 'lohi', 'ms': 'lohi',
               'change': 'lohi', 'sat_mean': 'lohi'},
    'border': {'colour_density': 'lohi', 'noise': 'lohi', 'dither': 'hi', 'transparent': 'lohi', 'rim_dark': 'hi',
               'semi_share': 'hi', 'cluster': 'lohi'},
    'wall': dict(COMMON, art_h='lo', margin_r='hi', margin_b='hi'),
    'decor_small': dict(COMMON),
    'decor_large': dict(COMMON, art_h='lo', margin_r='hi', margin_b='hi', lean='lohi'),
    'decor_multi': dict(COMMON, margin_r='hi', margin_b='hi'),
    'hangable': dict(COMMON),
    'item': dict(COMMON, art_h='lo', art_w='lo'),
    'wear': dict(COMMON, art_h='lo', art_w='lo'),
    'container': dict(COMMON, art_h='lo'),
    'light': dict(COMMON, phases='lohi', ms='lohi', change='lohi'),
    'outfit_1': dict(COMMON, lean='lohi', margin_r='hi', margin_b='hi'),
    'outfit_2': dict(COMMON, lean='lohi', margin_r='hi', margin_b='hi', art_h='lo'),
    'outfit_3': dict(COMMON, lean='lohi', art_h='lo'),
    'outfit_4': dict(COMMON, art_h='lo'),
    'effect': {'colour_density': 'lohi', 'dither': 'hi', 'phases': 'lohi', 'ms': 'lohi',
               'change': 'lohi', 'fade_last': 'hi', 'tail_dither': 'hi', 'specks': 'hi', 'noise': 'lohi'},
    'missile': {'colour_density': 'lohi', 'art_h': 'lohi', 'art_w': 'lohi', 'dither': 'hi', 'semi_share': 'lohi',
                'rim_dark': 'lohi', 'noise': 'lohi'},
}
WHY = 'p10..p90 of the library things of this kind (craft_measure.py); docs/SPRITE_CRAFT.md'
STOCK_WHY = ('p10..p90 of the stock effects / missiles of the live pair (the library holds none; craft_measure.py stock); '
             'docs/SPRITE_CRAFT.md')
STOCK_EFFECTS = 371     # the stock effects and missiles of the pair (client/MANIFEST.md, fix_stipple guards)
STOCK_MISSILES = 115


# ------------------------------------------------------------------------------------------------------------------ the dat
def tab_of(name):
    tab, kinds = dict(TABLES[name]), dict(_DATA)
    for b, k in DEFAULT_EXTRA.items():
        tab[b] = 'x%d' % b
        kinds['x%d' % b] = k
    return tab, kinds


TABS = {t: tab_of(t) for t in ('new', 'old')}


class Bad(Exception):
    pass


def parse_thing(d, pos, fmt):
    """(end, flags, groups); a group: (w, h, layers, px, py, pz, phases, sprite ids, animator (async, loop, start) or None,
    durations or None). Flags as datspr names, values kept (market: (category, trade, show))"""
    tab, kinds = TABS[fmt[0]]
    anim, u32, grp = fmt[1], fmt[2], fmt[3]
    flags = {}
    n = len(d)
    try:
        while True:
            if pos >= n:
                raise Bad('eof')
            b = d[pos]
            pos += 1
            if b == 0xFF:
                break
            nm = tab.get(b)
            if nm is None:
                raise Bad('flag')
            k = kinds.get(nm)
            if k is None:
                flags[nm] = True
            elif k == 'u16':
                flags[nm] = struct.unpack_from('<H', d, pos)[0]
                pos += 2
            elif k == 'u16x2':
                flags[nm] = struct.unpack_from('<HH', d, pos)
                pos += 4
            elif k[0] == 'b':
                pos += int(k[1:])
                flags[nm] = True
            elif k == 'c16':
                pos += 1 + 16 * d[pos]
                flags[nm] = True
            elif k == 'market':
                c_, tr, sh, ln = struct.unpack_from('<HHHH', d, pos)
                pos += 8
                if ln > 200:
                    raise Bad('market')
                pos += ln + 4
                flags[nm] = (c_, tr, sh)
        ng = 1
        if grp:
            ng = d[pos]
            pos += 1
            if not 1 <= ng <= 3:
                raise Bad('groups')
        groups = []
        for _g in range(ng):
            if grp:
                pos += 1
            w, h = d[pos], d[pos + 1]
            pos += 2
            if not (1 <= w <= 64 and 1 <= h <= 64):
                raise Bad('size')
            if w > 1 or h > 1:
                pos += 1
            L, px, py, pz, ph = d[pos:pos + 5]
            pos += 5
            if not (1 <= L <= 8 and 1 <= px <= 32 and 1 <= py <= 32 and 1 <= pz <= 16 and 1 <= ph <= 255):
                raise Bad('dims')
            an = durs = None
            if anim and ph > 1:
                an = (d[pos], struct.unpack_from('<i', d, pos + 1)[0], struct.unpack_from('<b', d, pos + 5)[0])
                pos += 6
                durs = struct.unpack_from('<' + 'II' * ph, d, pos)
                pos += 8 * ph
            ns = w * h * L * px * py * pz * ph
            if ns > 400000:
                raise Bad('sprites')
            if u32:
                sp = struct.unpack_from('<%dI' % ns, d, pos)
                pos += 4 * ns
            else:
                sp = struct.unpack_from('<%dH' % ns, d, pos)
                pos += 2 * ns
            groups.append((w, h, L, px, py, pz, ph, sp, an, durs))
    except (struct.error, IndexError, ValueError) as e:
        raise Bad(str(e))
    if pos > n:
        raise Bad('eof')
    return pos, flags, groups


def walk_all(d, look=2):
    """[(cat, id, flags, groups)] of every thing of a dat, resyncing over a stretch that does not parse"""
    _sig, ni, no, ne, nm = struct.unpack_from('<IHHHH', d, 0)
    seq = [('i', 100 + i) for i in range(ni - 99)] + [('o', 1 + i) for i in range(no)] + \
          [('e', 1 + i) for i in range(ne)] + [('m', 1 + i) for i in range(nm)]
    order = list(FORMATS)

    def ok_from(p, k, depth):
        if k >= len(seq):
            return p == len(d)
        if depth == 0:
            return True
        for f in order:
            try:
                q = parse_thing(d, p, f)[0]
            except Bad:
                continue
            if ok_from(q, k + 1, depth - 1):
                return True
        return False
    out = []
    pos = 12
    k = 0
    while k < len(seq):
        cat, tid = seq[k]
        hit = None
        for f in order:
            try:
                q, fl, gr = parse_thing(d, pos, f)
            except Bad:
                continue
            if ok_from(q, k + 1, look):
                hit = (q, fl, gr, f)
                break
        if hit is None:
            for p2 in range(pos + 1, min(len(d), pos + RESYNC)):
                for f in order[:4]:
                    try:
                        q, fl, gr = parse_thing(d, p2, f)
                    except Bad:
                        continue
                    if ok_from(q, k + 1, 5):
                        hit = (q, fl, gr, f)
                        break
                if hit:
                    break
            if hit is None:
                break
        q, fl, gr, f = hit
        out.append((cat, tid, fl, gr))
        pos = q
        if order[0] != f:
            order.remove(f)
            order.insert(0, f)
        k += 1
    return out


# ----------------------------------------------------------------------------------------------------------- the volumes
def volumes(srcs):
    """{volume: (dat path, sprz path or None)}"""
    dats, sprz = {}, {}
    for d in srcs:
        for name in sorted(os.listdir(d)):
            stem, ext = os.path.splitext(name)
            if not stem.startswith('Tibia'):
                continue
            m = re.search(r'-(\d{3})$', stem)
            v = m.group(1) if m else '001'
            p = os.path.join(d, name)
            if os.path.getsize(p) < 32:
                continue
            if ext == '.dat':
                dats.setdefault(v, p)
            elif ext == '.sprz':
                sprz.setdefault(v, p)
    return {v: (dats[v], sprz.get(v)) for v in sorted(dats)}


def picture(sprz, g, x, y, p, layer=0):
    w, h, L, px, py, pz, ph, sp = g[:8]
    img = np.zeros((h * 32, w * 32, 4), np.uint8)
    for hh in range(h):
        for ww in range(w):
            i = (((((p * pz) * py + y) * px + x) * L + layer) * h + hh) * w + ww
            if i >= len(sp) or not sp[i]:
                continue
            a = sprz.sprite(sp[i])
            y0, x0 = (h - 1 - hh) * 32, (w - 1 - ww) * 32
            sub = img[y0:y0 + 32, x0:x0 + 32]
            m = a[..., 3] > 0
            sub[m] = a[m]
    return img


def meta_row(cat, flags, groups):
    g = groups[0]
    w, h, L, px, py, pz, ph = g[:7]
    r = {'cat': cat, 'w': w, 'h': h, 'layers': L, 'px': px, 'py': py, 'pz': pz, 'ph': ph, 'ngroups': len(groups)}
    if g[9]:
        r['ms'] = int(np.median(g[9][0::2]))
        r['ms_var'] = int(any(a != b for a, b in zip(g[9][0::2], g[9][1::2])))
    if g[8]:
        r['loop'] = g[8][1]
    if cat == 'o' and len(groups) > 1:
        r['idle_ph'], r['walk_ph'] = groups[0][6], groups[1][6]
        if groups[1][9]:
            r['walk_ms'] = int(np.median(groups[1][9][0::2]))
    if 'displacement' in flags:
        r['disp'] = list(flags['displacement'])
    if 'light' in flags and isinstance(flags['light'], tuple):
        r['light'] = list(flags['light'])
    for f in ('ground', 'clip', 'bottom', 'top', 'notwalkable', 'blockpath', 'pickupable', 'hangable', 'animateAlways',
              'fullground', 'container', 'cloth', 'elevation', 'translucent', 'lying'):
        if f in flags:
            r[f] = flags[f] if isinstance(flags[f], int) and not isinstance(flags[f], bool) else 1
    return r


def run_volume(args):
    v, dat, sprz_path, cap, seed = args
    with open(dat, 'rb') as f:
        d = f.read()
    things = walk_all(d)
    sprz = None
    if sprz_path:
        import gen_library_realms as GL
        sprz = GL.Sprz(sprz_path)
    rows = []
    clip_run, runs = 0, []
    pick = collections.defaultdict(list)
    for cat, tid, flags, groups in things:
        mr = meta_row(cat, flags, groups)
        kind = CC.classify(cat, flags, mr['w'], mr['h'], mr['ph'])
        mr['kind'] = kind
        rows.append({'vol': v, 'id': tid, 'meta': mr})
        if cat == 'i' and 'clip' in flags and 'ground' not in flags:
            clip_run += 1
        elif clip_run:
            runs.append(clip_run)
            clip_run = 0
        if sprz is not None:
            pick[kind].append(len(rows) - 1)
    if clip_run:
        runs.append(clip_run)
    rng = random.Random('%s-%d' % (v, seed))
    seen = set()
    if sprz is not None:
        bythe = {(c, t): (fl, gr) for c, t, fl, gr in things}
        for kind, idx in pick.items():
            rng.shuffle(idx)
            done = 0
            for i in idx:
                if done >= cap:
                    break
                row = rows[i]
                cat = row['meta']['cat']
                fl, gr = bythe[(cat, row['id'])]
                g = gr[0]
                x0 = 2 if (cat == 'o' and g[3] >= 4) else 0
                try:
                    frames = [picture(sprz, g, x0, 0, p) for p in range(min(g[6], MAX_PHASES))]
                except Exception:
                    continue
                if int((frames[0][..., 3] > 0).sum()) < 8:
                    continue
                hsh = hashlib.sha1(frames[0].tobytes()).hexdigest()[:16]
                if hsh in seen:
                    continue
                seen.add(hsh)
                ms = list(g[9][0::2][:len(frames)]) if g[9] else None
                variants = None
                if kind in ('ground', 'liquid') and g[3] * g[4] > 1:
                    variants = [picture(sprz, g, x, y, 0) for y in range(min(g[4], 4)) for x in range(min(g[3], 4))]
                res = CC.measure(frames, kind, ms, variants)
                if res is None:
                    continue
                mkind = 'decor_small' if (kind == 'decor_large' and res['art_h'] < 24) else kind
                if cat == 'o' and len(gr) > 1:
                    walk = [picture(sprz, gr[1], x0, 0, p) for p in range(min(gr[1][6], MAX_PHASES))]
                    sm = CC.seq_metrics(walk, list(gr[1][9][0::2][:len(walk)]) if gr[1][9] else None)
                    res.update({'walk_' + k: val for k, val in sm.items()})
                if cat == 'o':
                    # four standing directions: the lean of south and east
                    if g[3] >= 4:
                        res['lean_e'] = CC.r3(CC.lean(picture(sprz, g, 1, 0, 0)))
                row['m'] = res
                row['hash'] = hsh
                row['mkind'] = mkind
                done += 1
    return v, rows, runs


def cmd_run(a):
    vols = volumes(a.src)
    if a.vols:
        want = set(a.vols.split(','))
        vols = {v: p for v, p in vols.items() if v in want}
    jobs = [(v, dat, sp, a.cap, a.seed) for v, (dat, sp) in vols.items()]
    # largest first so the pool stays busy
    jobs.sort(key=lambda j: -(os.path.getsize(j[2]) if j[2] else os.path.getsize(j[1]) // 50))
    seen = set()
    n_meta = n_meas = 0
    with open(a.out, 'w') as out:
        if a.jobs > 1:
            import multiprocessing as mp
            with mp.Pool(a.jobs) as pool:
                it = pool.imap_unordered(run_volume, jobs)
                for v, rows, runs in it:
                    n_meta, n_meas = write_rows(out, v, rows, runs, seen, n_meta, n_meas)
        else:
            for j in jobs:
                v, rows, runs = run_volume(j)
                n_meta, n_meas = write_rows(out, v, rows, runs, seen, n_meta, n_meas)
    print('volumes %d things %d measured %d -> %s' % (len(jobs), n_meta, n_meas, a.out))
    return 0


def write_rows(out, v, rows, runs, seen, n_meta, n_meas):
    k = 0
    for r in rows:
        if 'm' in r:
            if r['hash'] in seen:
                r.pop('m')
                r['dup'] = 1
            else:
                seen.add(r['hash'])
                k += 1
        out.write(json.dumps(r, separators=(',', ':')) + '\n')
    out.write(json.dumps({'vol': v, 'border_runs': runs}) + '\n')
    out.flush()
    print('volume %s: %d things, %d measured' % (v, len(rows), k), flush=True)
    return n_meta + len(rows), n_meas + k


def cmd_stock(a):
    """the stock effects and missiles of a pair as reference rows (the library has no effects or missiles)"""
    import datspr
    dat, spr = datspr.Dat(a.dat), datspr.Spr(a.spr)
    n = 0
    with open(a.out, 'w') as out:
        for cat, count in (('e', a.effects), ('m', a.missiles)):
            for tid in range(1, count + 1):
                frames, ms, _v, flags, w, h = CC.pair_thing(dat, spr, cat, tid, MAX_PHASES)
                res = CC.measure(frames, None, ms)
                kind = CC.classify(cat, flags, w, h, len(frames))
                t = (dat.effects if cat == 'e' else dat.missiles)[tid - 1]
                anim = t.groups[0][9]
                mt = {'cat': cat, 'kind': kind, 'w': w, 'h': h, 'ph': len(frames), 'px': t.px, 'py': t.py}
                if anim:
                    mt['ms'] = int(np.median(anim[3][0::2]))
                    mt['loop'] = anim[1]
                row = {'vol': 'stock', 'id': tid, 'meta': mt}
                if res is not None:
                    row.update(m=res, mkind=kind, hash='stock-%s%d' % (cat, tid))
                    n += 1
                out.write(json.dumps(row, separators=(',', ':')) + '\n')
    print('stock effects %d, missiles %d, measured %d -> %s' % (a.effects, a.missiles, n, a.out))
    return 0


# ---------------------------------------------------------------------------------------------------------------- the bar
def pct(vals):
    a = np.array(vals, dtype=np.float64)
    return {'p10': round(float(np.percentile(a, 10)), 3), 'p50': round(float(np.percentile(a, 50)), 3),
            'p90': round(float(np.percentile(a, 90)), 3), 'n': int(len(a))}


def aggregate(paths):
    """{kind: {metric: [values]}}, {kind: {meta: [values]}}, border runs, volumes, things, {kind: sources}"""
    m = collections.defaultdict(lambda: collections.defaultdict(list))
    st = collections.defaultdict(lambda: collections.defaultdict(list))
    meta = collections.defaultdict(lambda: collections.defaultdict(list))
    runs, vols, things = [], set(), 0
    srcs = collections.defaultdict(set)
    for path in paths:
        f = open(path)
        for line in f:
            r = json.loads(line)
            if r['vol'] != 'stock':
                vols.add(r['vol'])
            if 'border_runs' in r:
                runs += r['border_runs']
                continue
            things += 1
            mt = r['meta']
            kind = r.get('mkind') or mt['kind']
            if mt['kind'] == 'decor_large' and 'm' in r:
                kind = 'decor_large' if r['m'].get('art_h', 0) >= 24 else 'decor_small'
            for key in ('w', 'h', 'ph', 'layers', 'px', 'py', 'ms', 'loop', 'idle_ph', 'walk_ph', 'walk_ms', 'ms_var'):
                if key in mt:
                    meta[kind][key].append(mt[key])
            if 'disp' in mt:
                meta[kind]['disp_x'].append(mt['disp'][0])
                meta[kind]['disp_y'].append(mt['disp'][1])
            if 'light' in mt:
                meta[kind]['light_level'].append(mt['light'][0])
            srcs[kind].add('stock' if r['vol'] == 'stock' else 'library')
            if 'm' in r:
                style = CC.style_of(r['m'])
                for key, val in r['m'].items():
                    if val is not None:
                        m[kind][key].append(val)
                        st[(kind, style)][key].append(val)
        f.close()
    return m, st, meta, runs, vols, things, srcs


def bands(kind, metrics, why):
    """{metric: {lo, hi, why}} of the checked numbers of a kind from its percentiles"""
    out = {}
    for key, sides in sorted(CHECKS.get(kind, {}).items()):
        p = metrics.get(key)
        if not p or p['n'] < 40:
            continue
        band = {}
        if 'lo' in sides:
            band['lo'] = p['p10']
        if 'hi' in sides:
            band['hi'] = p['p90']
        out[key] = band
    return out


def cmd_bar(a):
    m, st, meta, runs, vols, things, srcs = aggregate(a.stats)
    bar = {'about': 'Craft bar of the sprite library (O887): per kind the 10th / 50th / 90th percentile of every measured number, '
                    'and the bands craft_check.py holds. Numbers only. Made by craft_measure.py bar; docs/SPRITE_CRAFT.md.',
           'volumes': len(vols), 'things': things, 'kinds': {}}
    for kind in CC.KINDS:
        e = {'n': len(m[kind].get('px', [])), 'things': len(meta[kind].get('w', [])), 'metrics': {}, 'meta': {}, 'check': {},
             'source': STOCK_WHY if srcs[kind] == {'stock'} else 'the sprite library'}
        for key, vals in sorted(m[kind].items()):
            if len(vals) >= 20:
                e['metrics'][key] = pct(vals)
        for key, vals in sorted(meta[kind].items()):
            if len(vals) >= 20:
                mp = pct(vals)
                if key in ('ph', 'loop', 'idle_ph', 'walk_ph', 'w', 'h', 'px', 'py', 'layers'):
                    c = collections.Counter(vals)
                    mp['top'] = [[int(k), round(n / len(vals), 3)] for k, n in c.most_common(5)]
                e['meta'][key] = mp
        why = WHY if e['source'] == 'the sprite library' else STOCK_WHY
        e['why'] = why
        e['check'] = bands(kind, e['metrics'], why)
        e['styles'] = {}
        for style in CC.STYLES:
            vals = st[(kind, style)]
            n = len(vals.get('px', []))
            if n < 40:
                continue
            ms = {key: pct(v) for key, v in vals.items() if len(v) >= 20}
            e['styles'][style] = {'n': n, 'check': bands(kind, ms, why),
                                  'p50': {key: ms[key]['p50'] for key in sorted(ms) if key in CHECKS.get(kind, {})}}
        bar['kinds'][kind] = e
    rc = collections.Counter(runs)
    bar['border_runs'] = {'runs': len(runs), 'top': [[int(k), round(n / max(1, len(runs)), 3)] for k, n in rc.most_common(8)]}
    text = json.dumps(bar, indent=1, sort_keys=True) + '\n'
    if a.write:
        with open(CC.BAR, 'w') as f:
            f.write(text)
        print('wrote %s (%d kinds, %d volumes, %d things)' % (CC.BAR, len(bar['kinds']), len(vols), things))
    else:
        sys.stdout.write(text)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('run')
    p.add_argument('--src', action='append', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--cap', type=int, default=300)
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--seed', type=int, default=887)
    p.add_argument('--vols')
    p = sub.add_parser('stock')
    p.add_argument('dat')
    p.add_argument('spr')
    p.add_argument('--out', required=True)
    p.add_argument('--effects', type=int, default=STOCK_EFFECTS)
    p.add_argument('--missiles', type=int, default=STOCK_MISSILES)
    p = sub.add_parser('bar')
    p.add_argument('--stats', action='append', required=True)
    p.add_argument('--write', action='store_true')
    a = ap.parse_args(argv)
    return {'run': cmd_run, 'stock': cmd_stock, 'bar': cmd_bar}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
