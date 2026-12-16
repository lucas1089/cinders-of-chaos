#!/usr/bin/env python3
"""Chest looks of their own for the quest and event chests, drawn by code (O1032, owner 2026-12-16 "Mude os baús em si"; joins
client pair 122).

    python3 -I gen_chest_looks.py check                    # table, sums, pictures, the chests hold the rules and the craft bar
    python3 -I gen_chest_looks.py table [--write]          # print (or write) art_import/chest_looks.csv, .sums and the pictures
    python3 -I gen_chest_looks.py sheet OUT.png            # the chests at 1x and 4x beside the stock reward chest (never committed)
    python3 -I gen_chest_looks.py build DAT SPR OUT_DIR    # a pair whose items end at 48482 + the chests appended
    python3 -I gen_chest_looks.py live DAT SPR             # the pair holds every chest at its id, pixel for pixel

Before this pair the quest chests of the map, the planned areas, the rift chest and the Descent's chest all wore the one reward
chest (client 38758, server 32311: an open chest of coins), and the Sealed Coffer the big gold chest of pair 45 (client 38657).
In the chest presence preview a quest chest and an event chest looked the same. Two closed chests of our own now:

  quest   gilded quest chest: dark plum wood in planks, gold corner bands, a gold strap over the lid, a gold lock plate with a
          sun sigil
  event   rune-bound event chest: blue-black iron plates, blackened iron bands with rivets, cyan runes on the front, a cyan seam
          under the lid, a cyan crystal lock

The Cursed Chest keeps its own look (client 38642 of pair 53, a bone and violet chest): it never shared the reward chest.

How they are drawn: one solid (a box with a barrel lid, width 24, depth 8, body 16, lid 5 px) is ray marched in the game's
oblique view (a height of h px leans h / 4 px up and left, the depth goes straight up; the O728 rule, k 0.25), so the front, the
curved lid and the right end show. Each pixel takes its material (wood, band, plate, sigil, rune) from where the ray met the
solid and its shade from a light at the top left: ramps of 5 shades that turn cool toward the shadow and warm toward the light,
grain in clumps of 2-3 px, a 1 px near-black outline, darker inner lines on the seams. Alpha 0 / 255, one phase (the light over
an unopened chest is game_chestshow's overlay). No art file is read, nothing is sent to any service.

Ids: two items appended after the 48,482 items of pair 121 (no other pending pair 122 step appends items: O1002 adds effects and
missiles, O1026 outfits, O1028 rewrites outfits in place), client 48483 (quest) and 48484 (event). The server keeps its reward
chest ids (server/tools/install_reward_chest.py, step `rewardchest`): from client_pair.PAIR_CHEST_LOOKS = 122 the node 32311 (every
quest chest on the map, of the planned areas and the base) wears 48483, the coffer 32312 and a new event reward chest 32313 (the
rift chest and the Descent's) wear 48484; below 122 every node keeps the look it has today. Flags as the reward chest 38758:
container, not walkable, not moveable, elevation 4, usable. Needs numpy and Pillow (the fx venv of CI).
"""
import csv
import hashlib
import io
import math
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import craft_fix as F  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'chest_looks.csv')
SUMS = os.path.join(ART, 'chest_looks.sums')
PICS = os.path.join(ART, 'chest_looks')

PAIR = 122                   # client_pair.PAIR_CHEST_LOOKS
EXPECT_ITEMS = 48482         # the items of pair 121 (and of every pending pair 122 step before this one)
FIRST = 48483
CELL = 32
FLAGS = 'container notwalkable notmoveable elevation:4 usable'   # the flags of the reward chest 38758
FIELDS = ['key', 'kind', 'client_id', 'server_ids', 'name', 'words', 'flags']
STOCK = 38758                # the reward chest every quest and event chest wore before

ROWS = [
    dict(key='chest_quest_gilded', kind='quest', client_id=FIRST, server_ids='32311', name='gilded quest chest',
         words='dark plum wood planks, gold corner bands and a gold strap over the barrel lid, gold lock plate with a sun sigil'),
    dict(key='chest_event_runes', kind='event', client_id=FIRST + 1, server_ids='32312 32313', name='rune-bound event chest',
         words='blue-black iron plates, blackened iron bands with rivets, cyan runes on the front, cyan seam, cyan crystal lock'),
]

# ------------------------------------------------------------------------------------------------------------- geometry
K = 0.10                    # the lean: h px of height move h / 10 px left (chests stand front on, as the reward chest)
W, D, HB, HL = 25.0, 6.0, 15.0, 7.0
X0, GY = 4.5, 31.0          # the front left foot of the chest on the canvas; the ground line (the outline takes row 31)


def top(z):
    """the height of the lid at depth z (a half ellipse over the body, front to back)"""
    c = D / 2
    u = np.clip((z - c) / c, -1, 1)
    return HB + HL * np.sqrt(np.clip(1 - u * u, 0, 1))


def march():
    """per pixel: hit (bool), face (0 front, 1 lid, 2 right end), x, y, z of the point met"""
    hit = np.zeros((CELL, CELL), bool)
    face = np.full((CELL, CELL), -1, np.int8)
    P = np.zeros((CELL, CELL, 3), np.float32)
    ts = np.arange(0.0, D + 1e-6, 0.02)
    for sy in range(CELL):
        for sx in range(CELL):
            prev = None
            for t in ts:
                z = t
                y = GY - (sy + 0.5) - z
                x = (sx + 0.5) - X0 + K * y
                inside = 0 <= x <= W and 0 <= y <= float(top(z))
                if inside:
                    hit[sy, sx] = True
                    if prev is None:
                        face[sy, sx] = 0
                    elif prev[0] > W:
                        face[sy, sx] = 2
                    else:
                        face[sy, sx] = 1 if y > HB - 0.01 else 0
                    P[sy, sx] = (x, y, z)
                    break
                prev = (x, y, z)
    return hit, face, P


HIT, FACE, PT = march()
LIGHT = np.array([-0.62, 0.66, -0.42], np.float32)
LIGHT /= np.linalg.norm(LIGHT)


def normals():
    n = np.zeros((CELL, CELL, 3), np.float32)
    n[FACE == 0] = (0, 0, -1)
    n[FACE == 2] = (1, 0, 0)
    lid = FACE == 1
    c = D / 2
    y, z = PT[..., 1], PT[..., 2]
    ny, nz = np.maximum(y - HB, 0) / (HL * HL), (z - c) / (c * c)
    m = np.sqrt(ny * ny + nz * nz) + 1e-6
    n[lid, 1] = (ny / m)[lid]
    n[lid, 2] = (nz / m)[lid]
    return n


NORM = normals()
LAMB = np.clip((NORM * LIGHT).sum(-1), -1, 1)


def hash01(x, y, key):
    h = (x * 374761393 + y * 668265263 + key * 2246822519) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def clump_noise(key):
    """value noise in 2-3 px clumps, -1..1"""
    out = np.zeros((CELL, CELL), np.float32)
    for sy in range(CELL):
        for sx in range(CELL):
            out[sy, sx] = hash01((sx + (sy // 2) % 3) // 3, sy // 2, key) * 2 - 1
    return out


def hexes(*hs):
    return [tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in hs]


PAL = {
    'quest': dict(
        wood=hexes('#1d0e16', '#311822', '#4b2526', '#69382c', '#8a5236'),
        band=hexes('#3b1d0c', '#7a4313', '#b9781e', '#e8b136', '#ffe486'),
        plate=hexes('#2a1407', '#55300f', '#8f5a18', '#c98d28', '#f2c450'),
        accent=hexes('#ff9a2a', '#ffd25a', '#fff4c4'),
        gem=(214, 36, 58),
        seam=(18, 7, 10)),
    'event': dict(
        wood=hexes('#0d1120', '#1a2338', '#2a3854', '#3f5578', '#5d779e'),
        band=hexes('#08090f', '#141824', '#252b3d', '#3b4459', '#5f6a85'),
        plate=hexes('#080a12', '#141a28', '#232c41', '#384560', '#5a6a8c'),
        accent=hexes('#1593c8', '#45d9ff', '#c4f6ff'),
        gem=(196, 246, 255),
        seam=(6, 8, 14)),
}
OUTLINE = (9, 6, 10)


def shade_index(lamb, n, bias=0.0):
    """5 shades: the light term and a clump of grain, 0 (dark) .. 4"""
    v = (lamb * 0.5 + 0.5) * 3.6 + 0.4 + bias + n * 0.55
    return int(np.clip(np.floor(v), 0, 4))


# ------------------------------------------------------------------------------------------------------------- materials
def material(kind, sx, sy):
    """(material, extra shade) of a hit pixel; materials: wood, band, plate, accent0..2, gem, seam"""
    f = FACE[sy, sx]
    x, y, z = PT[sy, sx]
    mid = W / 2
    lid = f == 1
    band = x < 2.2 or x > W - 2.2 or abs(x - mid) < 1.7
    if f == 2:                                   # the right end: wood framed by its band
        band = z < 1.4 or z > D - 1.4 or y < 1.6 or (y > HB - 1.8 and y < HB + 0.3) or float(top(z)) - y < 1.4
    if f == 0 and (y < 1.7 or HB - 2.0 < y):     # the base band and the rim under the lid
        band = True
    plate = f == 0 and abs(x - mid) < 3.4 and HB - 7.2 < y < HB - 1.6
    if lid:
        c = D / 2
        ang = math.atan2(max(y - HB, 0) / HL, (z - c) / c)
        if ang > math.pi - 0.42:                 # the lid's front lip
            band = True
    if plate:
        u, v = x - mid, (HB - 4.4) - y           # plate centre at (0, 0); v grows downward
        if kind == 'quest':
            r = math.hypot(u, v * 1.15)
            if r < 0.8:
                return 'gem', 0
            if r < 1.7 or (abs(u) < 0.6 and abs(v) < 2.6) or (abs(v) < 0.6 and abs(u) < 2.6):
                return 'accent1', 0
            if abs(abs(u) - abs(v)) < 0.5 and r < 2.6:
                return 'accent0', 0
        else:
            if abs(u) + abs(v) * 0.75 < 1.3:
                return 'accent2', 0
            if abs(u) + abs(v) * 0.75 < 2.3:
                return 'accent1', 0
        return 'plate', 0
    if kind == 'event' and f == 0 and not band and 2.0 < y < HB - 2.0:
        # runes on the two front panels: short strokes on a 2 px grid, fixed by position
        for cx in (mid - 5.6, mid + 5.6):
            u, v = x - cx, y - (HB / 2 - 0.4)
            if abs(u) < 2.4 and abs(v) < 3.6:
                gu, gv = int(math.floor(u + 2.4)), int(math.floor(v + 3.6))
                vert = gu == 2 and gv in (1, 2, 3, 4, 5)
                hori = gv in (1, 5) and gu in (1, 2, 3) or (gv == 3 and gu in (0, 1) if cx < mid else gv == 3 and gu in (3, 4))
                if vert or hori:
                    return ('accent1' if (gu + gv) % 3 else 'accent2'), 0
    if kind == 'event' and f == 0 and HB - 2.6 < y < HB - 1.6 and not abs(x - mid) < 1.7:
        return 'accent0', 0                      # the cyan seam under the lid
    if band:
        # rivets where the bands cross
        if not lid and f == 0 and (abs(y - 0.9) < 0.6 or abs(y - (HB - 1.0)) < 0.6) and \
                (abs(x - 1.1) < 0.6 or abs(x - (W - 1.1)) < 0.6):
            return 'band', 1
        return 'band', 0
    # plank seams: dark lines in the wood
    if f == 0 and any(abs(y - s) < 0.5 for s in (5.5, 10.5)):
        return 'seam', 0
    if lid:
        c = D / 2
        ang = math.atan2(max(y - HB, 0) / HL, (z - c) / c)
        if any(abs(ang - a) < 0.1 for a in (1.35, 2.1)):
            return 'seam', 0
    return 'wood', 0


def draw(kind):
    P = PAL[kind]
    noise = clump_noise(17 if kind == 'quest' else 29)
    mats = np.full((CELL, CELL), '', object)
    idx = np.zeros((CELL, CELL), np.int8)
    for sy in range(CELL):
        for sx in range(CELL):
            if not HIT[sy, sx]:
                continue
            mat, bias = material(kind, sx, sy)
            mats[sy, sx] = mat
            if mat in ('wood', 'band', 'plate'):
                x, y, z = PT[sy, sx]
                lamb = float(LAMB[sy, sx])
                n = float(noise[sy, sx]) * (1.5 if mat == 'wood' else 0.8)
                if mat == 'wood' and hash01((sx + sy * 5) // 3, sy, 53) < 0.16:
                    bias -= 1.0                                      # a grain stroke of 2-3 px along the plank
                if mat == 'wood' and FACE[sy, sx] == 0:
                    plank = 0 if y < 5.5 else 1 if y < 10.5 else 2
                    bias += (hash01(plank, 3, 41) - 0.5) * 0.9      # each plank a little lighter or darker
                    bias += 0.5 * (y / HB) - 0.35                    # occlusion: the foot of the body is darker
                if FACE[sy, sx] == 1:
                    bias += 0.25 + 0.6 * (y - HB) / HL - 0.3         # the crown of the lid catches more light
                idx[sy, sx] = shade_index(lamb, n, bias)
    # bevels: a band or plate pixel under another material catches the light, one over it falls in shadow
    out_idx = idx.copy()
    for sy in range(CELL):
        for sx in range(CELL):
            m = mats[sy, sx]
            if m not in ('band', 'plate'):
                continue
            up = mats[sy - 1, sx] if sy > 0 else ''
            dn = mats[sy + 1, sx] if sy + 1 < CELL else ''
            lf = mats[sy, sx - 1] if sx > 0 else ''
            if up != m or lf != m:
                out_idx[sy, sx] = min(4, idx[sy, sx] + 1)
            elif dn != m:
                out_idx[sy, sx] = max(0, idx[sy, sx] - 1)
    a = np.zeros((CELL, CELL, 4), np.uint8)
    for sy in range(CELL):
        for sx in range(CELL):
            m = mats[sy, sx]
            if not m:
                continue
            if m.startswith('accent'):
                col = P['accent'][int(m[-1])]
            elif m in ('seam', 'gem'):
                col = P[m]
            else:
                col = P[m][int(out_idx[sy, sx])]
            a[sy, sx, :3] = col
            a[sy, sx, 3] = 255
    # the seam between the lid and the body, and the line round the right end: inner dark lines
    for sy in range(CELL):
        for sx in range(CELL):
            if HIT[sy, sx] and FACE[sy, sx] == 1 and sy + 1 < CELL and HIT[sy + 1, sx] and FACE[sy + 1, sx] == 0:
                a[sy + 1, sx, :3] = P['seam']
            if HIT[sy, sx] and FACE[sy, sx] == 2 and sx - 1 >= 0 and HIT[sy, sx - 1] and FACE[sy, sx - 1] != 2:
                a[sy, sx, :3] = P['seam']
    # a 1 px near-black outline round the solid (outside it; the solid never touches the canvas edge)
    m = a[..., 3] > 0
    ring = np.zeros_like(m)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ring |= np.roll(np.roll(m, dy, 0), dx, 1)
    ring &= ~m
    a[ring, :3] = OUTLINE
    a[ring, 3] = 255
    a = F.despeck(a)
    return a


def draw_all():
    return {r['key']: draw(r['kind']) for r in ROWS}


# ------------------------------------------------------------------------------------------------------------- files
def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes() + repr(a.shape).encode()).hexdigest()


def spec_text():
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(FIELDS)
    for r in ROWS:
        w.writerow([r[k] if k != 'flags' else FLAGS for k in FIELDS])
    return out.getvalue()


def sums_text(arts):
    return ''.join('%s  %s\n' % (digest(arts[r['key']]), r['key']) for r in ROWS)


def png_bytes(a):
    buf = io.BytesIO()
    Image.fromarray(a, 'RGBA').save(buf, format='PNG', optimize=True)
    return buf.getvalue()


def things_text():
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in ROWS:
        w.writerow([r['key'], 'item', 'container', r['name'], 'chest_looks/%s' % r['key'], 0, 0, 1, 1, 1, 1, FLAGS, 'new', '',
                    'family=chest_looks|kind=%s' % r['kind']])
    return out.getvalue()


# ------------------------------------------------------------------------------------------------------------- the bar
def problems(r, a):
    out = []
    if a.shape != (CELL, CELL, 4):
        return ['size %s' % (a.shape,)]
    al = a[..., 3]
    if set(np.unique(al).tolist()) - {0, 255}:
        out.append('alpha is not 0/255')
    if (a[al == 0][:, :3] != 0).any():
        out.append('colour under transparent pixels')
    ys, xs = np.nonzero(al)
    w, h = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    if not (26 <= w <= 31 and 23 <= h <= 31):
        out.append('art %dx%d, want about 29x27' % (w, h))
    if ys.max() != CELL - 1:
        out.append('the chest does not stand on the tile foot (bottom row %d)' % ys.max())
    off = F.rows_off([a], 'container')
    if len(off) > 3:
        out.append('craft bar: %d rows off (%s)' % (len(off), ', '.join(m for m, *_ in off)))
    return out


def check(quiet=False):
    say = (lambda *a: None) if quiet else print
    errs = []
    if (open(SPEC, encoding='utf-8').read() if os.path.exists(SPEC) else '') != spec_text():
        errs.append('art_import/chest_looks.csv is not the table of the script (run gen_chest_looks.py table --write)')
    arts = draw_all()
    if any(digest(arts[k]) != digest(v) for k, v in draw_all().items()):
        errs.append('two draws differ')
    for r in ROWS:
        errs += ['%s: %s' % (r['key'], e) for e in problems(r, arts[r['key']])]
        p = os.path.join(PICS, r['key'] + '.png')
        if not os.path.exists(p) or not np.array_equal(np.asarray(Image.open(p).convert('RGBA')), arts[r['key']]):
            errs.append('art_import/chest_looks/%s.png is not the drawing (run gen_chest_looks.py table --write)' % r['key'])
    if (open(SUMS, encoding='utf-8').read() if os.path.exists(SUMS) else '') != sums_text(arts):
        errs.append('art_import/chest_looks.sums is stale (run gen_chest_looks.py table --write)')
    if len({digest(a) for a in arts.values()}) != len(arts):
        errs.append('two chests are the same picture')
    if [r['client_id'] for r in ROWS] != list(range(FIRST, FIRST + len(ROWS))):
        errs.append('client ids are not %d.. in order' % FIRST)
    for e in errs:
        print('FAIL', e)
    say('chest looks: %d chests, %s' % (len(ROWS), 'OK' if not errs else '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(write):
    if not write:
        sys.stdout.write(spec_text())
        return 0
    arts = draw_all()
    os.makedirs(PICS, exist_ok=True)
    for r in ROWS:
        open(os.path.join(PICS, r['key'] + '.png'), 'wb').write(png_bytes(arts[r['key']]))
    open(SPEC, 'w', encoding='utf-8', newline='').write(spec_text())
    open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(arts))
    print('wrote', os.path.relpath(SPEC, ROOT), os.path.relpath(SUMS, ROOT), 'and the pictures in', os.path.relpath(PICS, ROOT))
    return 0


def cmd_sheet(out, pair=None):
    """the chests at 1x and 4x next to the stock reward chest and the Cursed Chest on a floor of the pair (when given)"""
    arts = draw_all()
    pics = [arts[r['key']] for r in ROWS]
    floor = None
    if pair:
        from datspr import Dat, Spr, render_thing
        d, s = Dat(os.path.join(pair, 'Tibia.dat')), Spr(os.path.join(pair, 'Tibia.spr'))
        pics = [np.asarray(render_thing(d.items[STOCK - 100], s).convert('RGBA'))] + pics + \
            [np.asarray(render_thing(d.items[38642 - 100], s).convert('RGBA'))]
        floor = np.asarray(render_thing(d.items[410 - 100], s).convert('RGBA'))[:32, :32]
    n = len(pics)
    one = np.zeros((32, n * 32 + (n - 1) * 8, 4), np.uint8)
    one[..., 3] = 255
    one[..., :3] = (24, 22, 20)
    for i, p in enumerate(pics):
        x = i * 40
        if floor is not None:
            one[:, x:x + 32] = floor
        al = p[..., 3:4].astype(np.int32)
        reg = one[:, x:x + 32, :3].astype(np.int32)
        one[:, x:x + 32, :3] = ((p[..., :3] * al + reg * (255 - al)) // 255).astype(np.uint8)
    big = np.kron(one, np.ones((4, 4, 1), np.uint8))
    pad = np.zeros((big.shape[0] + 40, big.shape[1], 4), np.uint8)
    pad[..., 3] = 255
    pad[..., :3] = (24, 22, 20)
    pad[:big.shape[0]] = big
    pad[big.shape[0] + 4:big.shape[0] + 36, :one.shape[1]] = one
    Image.fromarray(pad, 'RGBA').convert('RGB').save(out)
    print('wrote', out)
    return 0


# ------------------------------------------------------------------------------------------------------------- pair
def build(dat, spr, out_dir, first=FIRST, expect=EXPECT_ITEMS):
    """the chests appended as new items (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    if os.path.abspath(os.path.dirname(os.path.abspath(dat))) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    if check(quiet=True):
        sys.exit('refused: `check` fails (the table, the sums or the pictures are not current)')
    arts = draw_all()
    work = tempfile.mkdtemp(prefix='chest_looks_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'chest_looks'))
        for r in ROWS:
            Image.fromarray(arts[r['key']], 'RGBA').save(os.path.join(work, 'chest_looks', r['key'] + '.png'))
        things = os.path.join(work, 'things.csv')
        open(things, 'w', newline='').write(things_text())
        argv = ['import_art_things.py', '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out_dir, '--things', things,
                '--first-item', str(first), '--expect-items', str(expect), '--server-offset', '4000']
        old_argv = sys.argv
        sys.argv = argv
        try:
            iat.main()
        finally:
            sys.argv = old_argv
            iat._atlas.clear()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    bad = live(os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr'), first, assets=PAIR)
    for b in bad:
        print('FAIL', b)
    print('chest looks: %d items %d..%d appended%s' % (len(ROWS), first, first + len(ROWS) - 1, '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def live(dat, spr, first=FIRST, log=print, assets=None):
    """the pair holds every chest at its id: one 1x1 picture, the dat flags and the pixels of the drawing; [] = fine. Pending (no
    problem) while client_pair.PAIR_ASSETS is under PAIR and the pair has no item of this step yet."""
    import import_art_things as iat
    import import_donor_things as idt
    import gen_ruined_heaven as G
    from datspr import Dat, Spr
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import client_pair
    a = client_pair.PAIR_ASSETS if assets is None else assets
    d, s = Dat(dat), Spr(spr)
    items = {t.id: t for t in idt.parse_dat(d.data, idt.OUR_KINDS)['item']}
    if a < PAIR and first not in items:
        log('live: pending, the pair has no item %d and PAIR_ASSETS is %d (the chest looks come with pair %d)' % (first, a, PAIR))
        return []
    arts = draw_all()
    want = iat.item_flags(dict(flags=FLAGS), None)
    bad = []
    for k, r in enumerate(ROWS):
        cid = first + k
        t = items.get(cid)
        if t is None:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        g = t.groups[0]
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, 1, 1, 1, 1, 1, 1):
            bad.append('%s: item %d is not one 1x1 picture' % (r['key'], cid))
            continue
        if b''.join(bytes([b]) + v for b, v in t.flags) != want:
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, FLAGS))
        got = G.pair_frames(s, g, 1, 1, 1)[0]
        if not np.array_equal(iat.decoded(got), iat.decoded(arts[r['key']])):
            bad.append('%s: item %d differs from the drawing' % (r['key'], cid))
    return bad


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a:
        print(__doc__)
        return 1
    cmd = a[0]
    if cmd == 'check' and len(a) == 1:
        return check()
    if cmd == 'table':
        return cmd_table('--write' in a)
    if cmd == 'sheet' and len(a) in (2, 4):
        return cmd_sheet(a[1], a[3] if len(a) == 4 and a[2] == '--pair' else None)
    if cmd == 'build' and len(a) == 4:
        return build(a[1], a[2], a[3])
    if cmd == 'live' and len(a) == 3:
        bad = live(a[1], a[2])
        for b in bad:
            print('FAIL', b)
        print('chest looks live: %d chests, %s' % (len(ROWS), 'OK' if not bad else '%d problems' % len(bad)))
        return 1 if bad else 0
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
