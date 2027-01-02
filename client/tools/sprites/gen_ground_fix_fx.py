#!/usr/bin/env python3
"""Two ground effects redrawn for client pair 127 from the pixels pair 126 already holds (owner 2026-12-26).

    python3 -I gen_ground_fix_fx.py build DAT SPR OUT_DIR [--write]   # pair 126 -> pair with two more effects
    python3 -I gen_ground_fix_fx.py live DAT SPR                      # the pair holds them (pending below pair 127)
    python3 -I gen_ground_fix_fx.py check                             # CI, no pair: table, sums, ids file, tags
    python3 -I gen_ground_fix_fx.py ids [--check]                     # server/data/lib/chaos_ground_fix_fx_ids.lua, the tags

  Plague Pit (366)       effect 10438 drew a half-tile puddle for a 3 x 3 damage. The new one is one pool over the 3 x 3:
                         copies of each phase's puddle joined into one see-through body with a solid rim, its bubbles
                         kept. Same times.
  Caltrop Scatter (339)  effect 10440 drew 1 px spikes that vanish on a dark floor. A bigger, lighter caltrop with a dark
                         outline, drawn in this file, stands where each spike was. Same times.
No art is read from outside the pair and none is sent anywhere. The old ids stay in the pair, so a server below 127 sends
them as before (server/data/lib/chaos_mega5_fx.lua). Needs numpy and Pillow. Deterministic.
"""
import argparse
import csv
import hashlib
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'ground_fix_fx.csv')
SUMS = os.path.join(ART, 'ground_fix_fx.sums')
LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_ground_fix_fx_ids.lua')
TAGS = os.path.join(ROOT, 'server', 'data', 'spells', 'spell_fx_elements.csv')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

PAIR = 127
SIZE = 96                                       # 3 x 3 tiles
FIELDS = ['id', 'name', 'target', 'source', 'w', 'h', 'phases', 'durs', 'dx', 'dy', 'element']
# (name, the new spell's effect name, the effect of the input pair it is made from, element tag, how)
PLAN = [
    ('gf_pool_poison_3x3', 'nsf_necromancer_plague_pit', 10438, 'earth', 'pool'),
    ('gf_caltrops_bold', 'nsf_thief_caltrops', 10440, 'physical', 'spikes'),
]
# where the puddle copies stand on the 96 px canvas: (x, y, mirrored). Uneven on purpose, so the rim is not a square
COPIES = [(x + jx, y + jy, m) for y, jy, row in ((17, 0, 0), (33, 1, 1), (48, -1, 2), (63, 1, 3), (78, -1, 4))
          for i, (x, jx) in enumerate(((17, 1), (33, -1), (48, 1), (63, -1), (79, 0)))
          for m in [(i + row) % 2 == 1] if (row, i) not in ((0, 0), (0, 4), (4, 0), (4, 4))]
# the caltrop, drawn here: one spike up, three legs; outline, light, steel and shade
CALTROP = ('.....ooo.....', '....ohhmo....', '....ohhmo....', '....ohmmo....', '....ohmmo....', '...ohhmmmo...', '..ohhmdmddo..',
           '.ohmmdooddmo.', 'ohmmdo.oddmdo', 'ommoo...oomdo', '.oo.......oo.')
INK = {'o': (16, 12, 20, 255), 'h': (240, 244, 250, 255), 'm': (166, 176, 194, 255), 'd': (100, 108, 128, 255)}
FADE_FROM = 45                                  # the first phase of the pool's end
GLOW = 144                                      # the pool is ground: the one glow level, so what stands in it shows through


def phases_of(dat, spr, eid):
    """[RGBA array] of every phase of an effect, on its own canvas"""
    import numpy as np
    from datspr import sprite_index
    t = dat.effects[eid - 1]
    out = []
    for ph in range(t.phases):
        c = np.zeros((t.h * 32, t.w * 32, 4), np.uint8)
        for h in range(t.h):
            for w in range(t.w):
                a = spr.sprite(t.sprites[sprite_index(t, 0, 0, 0, 0, ph, w, h)])
                if a is not None:
                    y, x = (t.h - 1 - h) * 32, (t.w - 1 - w) * 32
                    c[y:y + 32, x:x + 32] = a
        out.append(c)
    return out, [t.anim[3][2 * k] for k in range(t.phases)]


def bright(a):
    """the pixels of a puddle that are bubbles and glints, not its body"""
    return (a[..., 3] > 0) & (a[..., :3].astype(int).sum(-1) > 260)


def pool(frame):
    """one pool over the 3 x 3 out of copies of this phase's puddle"""
    import numpy as np
    out = np.zeros((SIZE, SIZE, 4), np.uint8)
    ys, xs = np.nonzero(frame[..., 3])
    if not len(ys):
        return out
    blob = frame[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = blob.shape[:2]
    body = blob[(blob[..., 3] > 0) & ~bright(blob)]
    if not len(body):
        body = blob[blob[..., 3] > 0]
    colours, n = np.unique(body, axis=0, return_counts=True)
    order = np.argsort(n)[::-1]
    fill = colours[order[0]]
    mask = np.zeros((SIZE, SIZE), bool)
    glints = []
    for k, (cx, cy, mirror) in enumerate(COPIES):
        b = blob[:, ::-1] if mirror else blob
        y, x = cy - h // 2, cx - w // 2
        y0, x0, y1, x1 = max(y, 1), max(x, 1), min(y + h, SIZE - 1), min(x + w, SIZE - 1)
        part = b[y0 - y:y1 - y, x0 - x:x1 - x]
        mask[y0:y1, x0:x1] |= part[..., 3] > 0
        if k % 3 == 0:                          # a third of the copies give their bubbles: the pool boils, without noise
            glints.append((y0, x0, y1, x1, part))
    lift = lambda k: [min(255, int(c) * k // 100) for c in fill[:3]]
    fill, rim = np.array(lift(130) + [GLOW], np.uint8), np.array(lift(230) + [255], np.uint8)
    out[mask] = fill
    inner = mask.copy()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        inner &= np.roll(mask, (dy, dx), (0, 1))
    out[mask & ~inner] = rim
    for y0, x0, y1, x1, part in glints:
        m = bright(part) & inner[y0:y1, x0:x1]
        out[y0:y1, x0:x1][m] = part[m]
    return out


def fade_out(frames):
    """the end of the pool: from FADE_FROM on, the last whole pool with its holes closed, no rim and no bubbles, fading to nothing.
    The puddle of 10438 breaks up there, and copies of its pieces read as a yellow grid (owner 2026-12-29)"""
    import numpy as np
    last = frames[FADE_FROM - 1]
    open_ = np.pad(last[..., 3] == 0, 1, constant_values=True)
    outside = next(c for c in components(open_) if (0, 0) in c)
    mask = np.ones(open_.shape, bool)
    for p in outside:
        mask[p] = False
    mask = mask[1:-1, 1:-1]
    colours, n = np.unique(last[last[..., 3] == GLOW][:, :3], axis=0, return_counts=True)
    body = colours[np.argmax(n)]
    steps = len(frames) - FADE_FROM
    for k in range(steps):
        out = np.zeros_like(last)
        alpha = GLOW * (steps - 1 - k) // steps
        if alpha:
            out[mask] = [*body, alpha]
        frames[FADE_FROM + k] = out
    return frames


def components(mask):
    seen, out = set(), []
    for p in zip(*mask.nonzero()):
        if p in seen:
            continue
        seen.add(p)
        todo, comp = [p], []
        while todo:
            y, x = todo.pop()
            comp.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (y + dy, x + dx)
                    if 0 <= q[0] < mask.shape[0] and 0 <= q[1] < mask.shape[1] and mask[q] and q not in seen:
                        seen.add(q)
                        todo.append(q)
        out.append(comp)
    return out


def caltrop(out, y, x, mirror):
    """stamp one caltrop centred on (y, x)"""
    for j, row in enumerate(CALTROP):
        for i, c in enumerate(row[::-1] if mirror else row):
            Y, X = y - len(CALTROP) // 2 + j, x - len(row) // 2 + i
            if c != '.' and 0 <= Y < SIZE and 0 <= X < SIZE:
                out[Y, X] = INK[c]


def spikes(frame):
    """a caltrop of our own drawing where each small spike of the phase is; the opening burst keeps its pixels, lighter"""
    import numpy as np
    out = np.zeros((SIZE, SIZE, 4), np.uint8)
    at = []
    for comp in sorted(components(frame[..., 3] > 0), key=min):
        ys, xs = [p[0] for p in comp], [p[1] for p in comp]
        if len(comp) > 40:
            for y, x in comp:
                out[y, x] = [(int(c) + s) // 2 for c, s in zip(frame[y, x][:3], INK['h'])] + [255]
            continue
        y, x = (min(ys) + max(ys)) // 2, (min(xs) + max(xs)) // 2
        if all(abs(y - b) > 7 or abs(x - a) > 7 for b, a in at):
            at.append((y, x))
    for y, x in at:
        caltrop(out, y, x, (y + x) % 2 == 1)
    return out


def draw(dat, spr):
    """[(row, [phase arrays])] of the plan, made from this pair"""
    out = []
    for name, target, source, element, how in PLAN:
        frames, durs = phases_of(dat, spr, source)
        made = [(pool if how == 'pool' else spikes)(f) for f in frames]
        if how == 'pool':
            made = fade_out(made)
        out.append(({'id': str(len(dat.effects) + 1 + len(out)), 'name': name, 'target': target, 'source': str(source),
                     'w': '3', 'h': '3', 'phases': str(len(made)), 'durs': ';'.join(map(str, durs)), 'dx': '1', 'dy': '1',
                     'element': element}, made))
    return out


def digest(frames):
    return hashlib.sha256(b''.join(f.tobytes() for f in frames)).hexdigest()


def read_spec():
    with open(SPEC, newline='') as f:
        return list(csv.DictReader(f))


def read_sums():
    with open(SUMS) as f:
        return dict((n, d) for d, n in (line.split() for line in f if line.strip()))


def spec_text(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def lua_text(rows):
    L = ['-- GENERATED by client/tools/sprites/gen_ground_fix_fx.py from art_import/ground_fix_fx.csv. Do not edit by hand.',
         '-- Plague Pit and Caltrop Scatter redrawn for client pair %d (owner 2026-12-26). Read only through' % PAIR,
         '-- data/lib/chaos_mega5_fx.lua, which answers these rows only while config.lua chaosClientPair is %d or more.' % PAIR,
         'ChaosGroundFixFxIds = {', '\tpair = %d,' % PAIR, '\teffects = {']
    for r in rows:
        L.append('\t\t%s = {id = %s, dx = %s, dy = %s, ms = %d, el = "%s", fx = "%s", once = true, centre = true},' % (
            r['target'], r['id'], r['dx'], r['dy'], sum(map(int, r['durs'].split(';'))), r['element'], r['name']))
    return '\n'.join(L + ['\t},', '}']) + '\n'


def tags_text(rows, text):
    lines = text.splitlines()
    names = {r['name'] for r in rows}
    keep = [l for l in lines if l.split(',')[1:2] != [] and l.split(',')[1] not in names]
    mine = ['%s,%s,%s' % (r['id'], r['name'], r['element']) for r in rows]
    return '\n'.join(keep[:1] + sorted(keep[1:] + mine, key=lambda l: int(l.split(',')[0]))) + '\n'  # later pairs have ids after these


def write(path, text, check):
    old = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else ''
    if old.replace('\r\n', '\n') == text:
        return 0
    if check:
        print('%s is not current' % os.path.relpath(path, ROOT))
        return 1
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return 0


def ids(check):
    rows = read_spec()
    tags = open(TAGS, encoding='utf-8').read()
    return write(LUA, lua_text(rows), check) | write(TAGS, tags_text(rows, tags), check)


def check():
    rows = read_spec()
    errs = []
    if [(r['name'], r['target'], int(r['source'])) for r in rows] != [p[:3] for p in PLAN]:
        errs.append('the table is not the plan')
    if sorted(read_sums()) != sorted(r['name'] for r in rows):
        errs.append('the sums do not list the table names')
    for r in rows:
        if len(r['durs'].split(';')) != int(r['phases']):
            errs.append('%s: one duration a phase' % r['name'])
    for e in errs:
        print(e)
    bad = ids(True)
    print('ground fix fx: %d effects, %s' % (len(rows), 'OK' if not errs and not bad else 'PROBLEMS'))
    return 1 if errs or bad else 0


def live(dat_path, spr_path):
    import client_pair
    from datspr import Dat, Spr
    dat, spr = Dat(dat_path), Spr(spr_path)
    rows = read_spec()
    if len(dat.effects) < int(rows[0]['id']) and client_pair.PAIR_ASSETS < PAIR:
        print('ground fix fx live: pending (pair %d is not built)' % PAIR)
        return 0
    sums, errs = read_sums(), []
    for r in rows:
        if len(dat.effects) < int(r['id']):
            errs.append('%s: the pair has no effect %s' % (r['name'], r['id']))
        elif digest(phases_of(dat, spr, int(r['id']))[0]) != sums[r['name']]:
            errs.append('%s: pixels differ from the sum' % r['name'])
    for e in errs:
        print(e)
    print('ground fix fx live: %s' % ('OK' if not errs else '%d problem(s)' % len(errs)))
    return 1 if errs else 0


def build(dat_path, spr_path, out, keep):
    from datspr import Dat, Spr
    from PIL import Image
    import numpy as np
    made = draw(Dat(dat_path), Spr(spr_path))
    strips = os.path.join(os.path.abspath(out), 'strips')
    os.makedirs(strips, exist_ok=True)
    spec = os.path.join(strips, 'import.csv')
    with open(spec, 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua', 'blank'])
        for r, frames in made:
            png = os.path.join(strips, r['name'] + '.png')
            Image.fromarray(np.concatenate(frames, axis=1)).save(png)
            w.writerow(['', 'effect', r['name'], png, 3, 3, r['phases'], 100, 1, 1, 'area', 'soft', r['durs'], '', ''])
    rows = [r for r, _f in made]
    texts = {SPEC: spec_text(rows), SUMS: ''.join('%s  %s\n' % (digest(f), r['name']) for r, f in made)}
    for p, t in texts.items():
        if write(p, t, not keep):
            sys.exit('this pair does not give the committed table (run with --write after a wanted change)')
    cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat_path, '--ours-spr', spr_path,
           '--out-dir', out, '--spec', spec, '--keep-donor-names', '--wide-missiles', '--expect-first-effect', rows[0]['id']]
    if subprocess.run(cmd).returncode:
        sys.exit('import_fx_art.py failed')
    for f in ('chaos_vfx_art.lua', 'vfx_art_catalog.csv'):                  # this step's ids come from the table
        if os.path.exists(os.path.join(out, f)):
            os.remove(os.path.join(out, f))
    return live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('build')
    p.add_argument('dat')
    p.add_argument('spr')
    p.add_argument('out')
    p.add_argument('--write', action='store_true')
    p = sub.add_parser('live')
    p.add_argument('dat')
    p.add_argument('spr')
    sub.add_parser('check')
    p = sub.add_parser('ids')
    p.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)
    if a.cmd == 'build':
        return build(a.dat, a.spr, a.out, a.write)
    if a.cmd == 'live':
        return live(a.dat, a.spr)
    if a.cmd == 'check':
        return check()
    return ids(a.check)


if __name__ == '__main__':
    sys.exit(main())
