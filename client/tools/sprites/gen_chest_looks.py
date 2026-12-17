#!/usr/bin/env python3
"""Chest looks of their own for the quest and event chests (O1032, owner 2026-12-16 "Mude os baús em si"; joins client pair 122).
Redrawn by an image model from our own code-drawn chests (owner 2026-12-16 "Os baús novos ficaram péssimos. Faça os sprites deles
com o método novo"): the method of O948 (CLAUDE.md "Redraws with Gemini").

    python3 -I gen_chest_looks.py check                    # table, sums, words, the pictures made again from the raw cuts, the rules, the craft bar
    python3 -I gen_chest_looks.py table [--write]          # print (or write) art_import/chest_looks.csv, .sums and the pictures
    python3 -I gen_chest_looks.py cut MODEL.png KEY        # a model picture (magenta, 2048 px) -> art_import/chest_looks/raw/KEY.png
    python3 -I gen_chest_looks.py sheet OUT.png [--pair DIR]   # the chests at 1x and 4x beside the stock reward chest (never committed)
    python3 -I gen_chest_looks.py build DAT SPR OUT_DIR    # a pair whose items end at 48482 + the chests appended
    python3 -I gen_chest_looks.py live DAT SPR             # the pair holds every chest at its id, pixel for pixel

Before this pair the quest chests of the map, the planned areas, the rift chest and the Descent's chest all wore the one reward
chest (client 38758, server 32311: an open chest of coins), and the Sealed Coffer the big gold chest of pair 45 (client 38657).
In the chest presence preview a quest chest and an event chest looked the same. Two closed chests of our own now:

  quest   gilded quest chest: dark plum wood planks, gold corner bands, a gold strap over the barrel lid, a gold lock plate with a
          ruby sun sigil
  event   rune-bound event chest: blue-black iron plates, blackened iron bands, cyan runes on the front and the right end, a cyan
          seam under the lid, a cyan crystal lock

The Cursed Chest keeps its own look (client 38642 of pair 53, a bone and violet chest): it never shared the reward chest.

How they are made. The first form of O1032 was drawn by code (a ray-marched box); those two pictures are kept as the references,
art_import/chest_looks/ref/KEY.png (32 x 32, ours). Each reference went to Google's Gemini image model (gemini-3-pro-image,
generateContent, response IMAGE, 1:1, 2K) scaled 32x on flat magenta #FF00FF (one art pixel a 32 px block of a 1024 px picture),
with a prompt in our words (art_import/chest_looks_words.csv: key, item, source, the prompt as sent): the same 32 x 32 grid,
canvas and placement, the oblique top-down view (the front faces the viewer, the lid top and the right end show), a closed chest
with a strong silhouette, a dark low-key body and the accent on the edges. No other art went in. Three quest and three event
pictures came back; the picks were the plum quest chest with the right end shown and the barrel lidded iron chest with runes on
two faces (the others: a brown front-on chest, a chest showing its left end, a flat lidded iron chest with a key fringe column, an
iron chest whose runes read as letters). `cut` finds the model's block grid (64 px blocks of the 2048 px answer) from its colour
edges, keys magenta and its pink fringe out and takes the median of the middle of each block: art_import/chest_looks/raw/KEY.png.
The art pass by code makes the picture from the raw cut: alpha 0 / 255, standing on the tile foot (row 31), loose specks
(craft_fix.despeck), enclosed pinholes of up to 4 px filled, a colour used once merged into its nearest 4-neighbour within 20
luma. craft_check container passes both. One phase (the light over an unopened chest is game_chestshow's code layer). The script
reads only our committed pictures and sends nothing anywhere (the request was made by hand with the environment's credential).

2026-12-17: the owner's five elemental chests (gen_elemental_chests.py, items 48485-48489 right after these two) take the place
of these looks on the server (install_reward_chest.py CHEST_LOOKS); the two stay in the pair, unused.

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
         words='dark plum wood planks, gold corner bands and a gold strap over the barrel lid, gold lock plate with a ruby sun sigil'),
    dict(key='chest_event_runes', kind='event', client_id=FIRST + 1, server_ids='32312 32313', name='rune-bound event chest',
         words='blue-black iron plates, blackened iron bands, cyan runes on the front and the right end, cyan seam, cyan crystal lock'),
]

# ------------------------------------------------------------------------------------------------------------- the art
RAW = os.path.join(PICS, 'raw')
REF = os.path.join(PICS, 'ref')
WORDS = os.path.join(ART, 'chest_looks_words.csv')
WORDS_HEADER = ['key', 'item', 'source', 'prompt']
MODEL_PX = 2048              # the model's answer: 2048 x 2048, 32 blocks of 64 px
LONE_LUMA = 20.0


def key_mask(rgb):
    """magenta and its pink / purple fringe: red and blue both well over green"""
    r, g, b = [rgb[..., i].astype(int) for i in range(3)]
    return (r - g > 90) & (b - g > 90) & (np.abs(r - b) < 110)


def grid(rgb, n=CELL):
    """(block, phase) of the model's pixel grid: the block size near size / n and the phase whose block edges meet most colour
    edges"""
    g = rgb.astype(int)
    ex = (np.abs(np.diff(g, axis=1)).sum(-1) > 40).sum(0)
    ey = (np.abs(np.diff(g, axis=0)).sum(-1) > 40).sum(1)
    size = rgb.shape[1]
    best = None
    for b10 in range(int(size / n * 8.75), int(size / n * 11.25) + 1):
        b = b10 / 10
        for ph in range(int(b)):
            xs = (ph + b * np.arange(1, n)).round().astype(int) - 1
            xs = xs[(xs >= 0) & (xs < len(ex)) & (xs < len(ey))]
            sc = int(ex[xs].sum() + ey[xs].sum())
            if best is None or sc > best[0]:
                best = (sc, b, ph)
    return best[1], best[2]


def cut(rgb, n=CELL):
    """a model picture -> an n x n RGBA picture: one sample per block (the median of its middle 40%), magenta keyed out"""
    b, ph = grid(rgb, n)
    m = ~key_mask(rgb)
    out = np.zeros((n, n, 4), np.uint8)
    for j in range(n):
        for i in range(n):
            y0, x0 = ph + j * b, ph + i * b
            ys, xs = slice(int(y0 + b * .3), int(y0 + b * .7)), slice(int(x0 + b * .3), int(x0 + b * .7))
            cm = m[ys, xs]
            if cm.size == 0 or cm.mean() < 0.5:
                continue
            px = rgb[ys, xs][cm].reshape(-1, 3)
            out[j, i, :3] = np.median(px, 0).round()
            out[j, i, 3] = 255
    return out


def luma(c):
    c = np.asarray(c, np.float64)
    return c[..., 0] * 0.299 + c[..., 1] * 0.587 + c[..., 2] * 0.114


def fill_pinholes(a, most=4):
    """a transparent hole of up to `most` px that touches no canvas edge takes the median of its solid 4-neighbours"""
    a = a.copy()
    hole = a[..., 3] == 0
    seen = np.zeros_like(hole)
    H, W = hole.shape
    for y0 in range(H):
        for x0 in range(W):
            if not hole[y0, x0] or seen[y0, x0]:
                continue
            comp, stack, edge = [], [(y0, x0)], False
            seen[y0, x0] = True
            while stack:
                y, x = stack.pop()
                comp.append((y, x))
                edge |= y in (0, H - 1) or x in (0, W - 1)
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < H and 0 <= xx < W and hole[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        stack.append((yy, xx))
            if edge or len(comp) > most:
                continue
            for y, x in comp:
                nb = [a[y + dy, x + dx, :3] for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if 0 <= y + dy < H and 0 <= x + dx < W and a[y + dy, x + dx, 3] == 255]
                a[y, x, :3] = np.median(np.array(nb), 0).round() if nb else 0
                a[y, x, 3] = 255
    return a


def merge_lone(a, t=LONE_LUMA):
    """a colour used by one pixel only takes the colour of its nearest 4-neighbour in luma when that is within t"""
    a = a.copy()
    sol = a[..., 3] == 255
    cols, inv, cnt = np.unique(a[sol][:, :3], axis=0, return_inverse=True, return_counts=True)
    ys, xs = np.nonzero(sol)
    H, W = sol.shape
    for k in np.flatnonzero(cnt[inv.reshape(-1)] == 1):
        y, x = ys[k], xs[k]
        L = luma(a[y, x, :3])
        nb = [(abs(luma(a[y + dy, x + dx, :3]) - L), tuple(a[y + dy, x + dx, :3])) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))
              if 0 <= y + dy < H and 0 <= x + dx < W and a[y + dy, x + dx, 3] == 255]
        if nb:
            dl, c = min(nb)
            if dl <= t:
                a[y, x, :3] = c
    return a


def art_pass(raw):
    """the picture of the item from its raw cut"""
    a = np.asarray(raw, np.uint8).copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    ys = np.nonzero(a[..., 3])[0]
    a = np.roll(a, CELL - 1 - int(ys.max()), 0)        # stand on the tile foot
    a = F.despeck(a)
    a = fill_pinholes(a)
    a = merge_lone(a)
    a[a[..., 3] == 0] = 0
    return a


def raw(key):
    return np.asarray(Image.open(os.path.join(RAW, key + '.png')).convert('RGBA'))


def draw_all():
    return {r['key']: art_pass(raw(r['key'])) for r in ROWS}


def words_problems(path=None):
    """art_import/chest_looks_words.csv: one row per chest in ROWS order, its item name, its committed reference picture and the
    prompt as it was sent"""
    path = WORDS if path is None else path
    if not os.path.exists(path):
        return ['art_import/chest_looks_words.csv is missing']
    with open(path, newline='', encoding='utf-8') as f:
        rd = csv.DictReader(f)
        head, ws = rd.fieldnames, list(rd)
    if head != WORDS_HEADER:
        return ['art_import/chest_looks_words.csv: the header is %s, wanted %s' % (head, WORDS_HEADER)]
    out = []
    if [w['key'] for w in ws] != [r['key'] for r in ROWS]:
        out.append('art_import/chest_looks_words.csv: the keys are not ROWS, in their order')
    names = {r['key']: r['name'] for r in ROWS}
    for w in ws:
        if w['item'] != names.get(w['key']):
            out.append('%s: words for %s, ROWS names %s' % (w['key'], w['item'], names.get(w['key'])))
        if w['source'] != 'chest_looks/ref/%s.png' % w['key'] or not os.path.isfile(os.path.join(ART, w['source'])):
            out.append('%s: the source is not the committed reference chest_looks/ref/%s.png' % (w['key'], w['key']))
        if len((w['prompt'] or '').split()) < 40 or '#FF00FF' not in w['prompt']:
            out.append('%s: the prompt is missing, too short or names no magenta background' % w['key'])
    return out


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
    errs += words_problems()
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
    if cmd == 'cut' and len(a) == 3:
        keys = [r['key'] for r in ROWS]
        if a[2] not in keys:
            sys.exit('KEY is one of %s' % ', '.join(keys))
        rgb = np.asarray(Image.open(a[1]).convert('RGB'))
        os.makedirs(RAW, exist_ok=True)
        Image.fromarray(cut(rgb), 'RGBA').save(os.path.join(RAW, a[2] + '.png'), optimize=True)
        print('wrote', os.path.relpath(os.path.join(RAW, a[2] + '.png'), ROOT), 'block %.1f phase %d' % grid(rgb))
        return 0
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
