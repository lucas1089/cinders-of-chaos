#!/usr/bin/env python3
"""The owner's five elemental chests in the game (pair 122): idle items in the pair and their opening for game_chestshow.

usage: python3 -I gen_elemental_chests.py check              the table, the sums, the open strips and the pictures agree
       python3 -I gen_elemental_chests.py table [--write]     the table, the sums and the open strips (written with --write)
       python3 -I gen_elemental_chests.py build DAT SPR OUT   the five chests appended after the O1032 chest looks (48484)
       python3 -I gen_elemental_chests.py live DAT SPR        the pair holds them (pending while PAIR_ASSETS is under 122)
       python3 -I gen_elemental_chests.py preview OUT.mp4     the idle loop and the opening of the five, 5x (ffmpeg; never committed)

The art (owner 2026-12-17, "Pode mandar os baús pro modelo de imagem, são nossos"): art_import/elemental_chests/KEY_closed.png is
the owner's own 64 x 64 chest; KEY_open1..3.png the lid lifted a little, half open and fully open, drawn by Google's Gemini image
model from that picture alone and our words (art_import/elemental_chests_words.csv: key, item, source, the prompt as sent), cut
from its 2 x 2 sheet to 64 x 64 (16 px blocks, magenta and its pink fringe keyed out, lone specks dropped) and set on the closed
chest's foot. No other art went in.

What the code adds (no picture of it is drawn by hand): the idle loop of the closed chest, 12 phases of 100 ms in the pair: the
accent pixels (saturation over 0.45, value over 0.55: crystals, gems, coins, flames) pulse 0.84..1.16 over the loop and a few
particles of the chest's element float by (void sparks and frost flakes, gold glints, shadow motes, embers: THEMES). The opening
for game_chestshow, a strip of OPEN_FRAMES frames of 64 x 128 (the chest on rows 60..123) at 100 ms (client/overlay/modules/game_chestshow/images/open_KEY.png):
the three open frames, the open chest with particles rising out of it for 1.2 s, then the lid back down (open2, open1). Alpha 0,
144 (the faint tail of a particle) or 255.

Where they go (owner 2026-12-17, "no lugar dos que a gente já usa"): server/tools/install_reward_chest.py from client_pair
.PAIR_CHEST_LOOKS = 122 gives the quest chest 32311 the verdant chest, the Sealed Coffer 32312 the frost chest, the rift chest
32313 the void chest and the Descent's own chest 32314 the ember chest; install_cursed_chest.py gives the Cursed Chest 32281 the
shadow chest. Each is 2 x 2 (64 px) like the Sealed Coffer: the art draws up and left of the chest's tile.

Ids: five items appended after the two chest looks of O1032 (48483, 48484), client 48485-48489, in ROWS order. Flags as the
reward chest 38758: container, not walkable, not moveable, elevation 4, usable. Needs numpy and Pillow (the fx venv of CI).
"""
import colorsys
import csv
import hashlib
import io
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
PICS = os.path.join(ART, 'elemental_chests')
SPEC = os.path.join(ART, 'elemental_chests.csv')
SUMS = os.path.join(ART, 'elemental_chests.sums')
WORDS = os.path.join(ART, 'elemental_chests_words.csv')
OPEN_DIR = os.path.join(ROOT, 'client', 'overlay', 'modules', 'game_chestshow', 'images')

PAIR = 122                   # client_pair.PAIR_CHEST_LOOKS
EXPECT_ITEMS = 48484         # pair 121 and the two chest looks of gen_chest_looks.py
FIRST = 48485
PX = 64
PHASES = 12
MS = 100
OPEN_LOOP = 12
OPEN_FRAMES = 3 + OPEN_LOOP + 2
FLAGS = 'container notwalkable notmoveable elevation:4 usable'
FIELDS = ['key', 'element', 'client_id', 'server_ids', 'name', 'flags']

ROWS = [
    dict(key='void', element='void', client_id=FIRST, server_ids='32313', name='void crystal chest'),
    dict(key='frost', element='frost', client_id=FIRST + 1, server_ids='32312', name='frost chest'),
    dict(key='verdant', element='nature', client_id=FIRST + 2, server_ids='32311', name='verdant treasure chest'),
    dict(key='shadow', element='shadow', client_id=FIRST + 3, server_ids='32281', name='shadow chest'),
    dict(key='ember', element='fire', client_id=FIRST + 4, server_ids='32314', name='ember chest'),
]

# particles: (how they move, two colours); 'rise' up from the lid line, 'fall' from above, 'glint' a cross that flashes, 'sway'
THEMES = {
    'void': ('rise', ((200, 150, 255), (120, 200, 255))),
    'frost': ('fall', ((235, 250, 255), (170, 220, 255))),
    'verdant': ('glint', ((255, 230, 120), (90, 230, 190))),
    'shadow': ('sway', ((150, 80, 220), (90, 40, 140))),
    'ember': ('rise', ((255, 200, 80), (255, 110, 30))),
}
SEAM = 34                    # the lid line of the closed chests (row of the 64 px picture)


# ------------------------------------------------------------------------------------------------------------- the art
def load(key, part):
    a = np.asarray(Image.open(os.path.join(PICS, '%s_%s.png' % (key, part))).convert('RGBA')).copy()
    a[a[..., 3] < 128] = 0
    a[a[..., 3] >= 128, 3] = 255
    return a


def accent(a):
    rgb = a[..., :3].astype(np.float64) / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-9), 0)
    return (a[..., 3] == 255) & (sat > 0.45) & (mx > 0.55)


def pulse(a, mask, k):
    out = a.copy()
    rgb = out[..., :3].astype(np.float64)
    rgb[mask] = np.clip(rgb[mask] * k, 0, 255)
    out[..., :3] = rgb.astype(np.uint8)
    return out


def seed(key, what):
    return int(hashlib.sha256(('%s/%s' % (key, what)).encode()).hexdigest()[:8], 16)


def particles(key, f, n, open_):
    """the particle layer of frame f of an n frame loop: RGBA, alpha 0 / 144 / 255"""
    out = np.zeros((PX, PX, 4), np.uint8)
    rnd = random.Random(seed(key, 'open' if open_ else 'idle'))
    move, cols = THEMES[key]
    cnt = 16 if open_ else 7
    for i in range(cnt):
        x0, y0 = rnd.randint(22, 50) if open_ else rnd.randint(8, 58), rnd.randint(14, 56)
        ph = (f / n + i / cnt) % 1.0
        c = cols[i % 2]
        if open_:
            x, y = x0 + int(round(2 * math.sin(ph * 6.283 + i))), int(36 - ph * 34)
        elif move == 'fall':
            x, y = x0, int(6 + ph * 52)
        elif move == 'glint':
            if abs(ph - 0.5) > 0.12:
                continue
            x, y = x0, y0
        elif move == 'sway':
            x, y = x0 + int(round(3 * math.sin(ph * 12.566 + i))), int(40 - ph * 30)
        else:
            x, y = x0 + int(round(2 * math.sin(ph * 6.283 + i))), int(40 - ph * 34)
        a = 255 if ph < 0.6 else 144
        dots = [(0, 0, a)]
        if move == 'glint' or (open_ and i % 4 == 0):
            dots += [(1, 0, 144), (-1, 0, 144), (0, 1, 144), (0, -1, 144)]
        for dx, dy, aa in dots:
            xx, yy = x + dx, y + dy
            if 0 <= xx < PX and 0 <= yy < PX and out[yy, xx, 3] == 0:
                out[yy, xx] = c + (aa,)
    return out


def over(base, top):
    """top over base; the particle layer only fills where the chest has no pixel"""
    out = base.copy()
    m = (top[..., 3] > 0) & (base[..., 3] == 0)
    out[m] = top[m]
    return out


def idle_frames(key):
    closed = load(key, 'closed')
    mask = accent(closed)
    return [over(pulse(closed, mask, 1.0 + 0.16 * math.sin(f / PHASES * 6.283)), particles(key, f, PHASES, False))
            for f in range(PHASES)]


def open_frames(key):
    fr = [load(key, 'open%d' % i) for i in (1, 2, 3)]
    full = fr[2]
    mask = accent(full)
    loop = [over(pulse(full, mask, 1.0 + 0.16 * math.sin(f / OPEN_LOOP * 6.283)), particles(key, f, OPEN_LOOP, True))
            for f in range(OPEN_LOOP)]
    return [tall(f) for f in fr + loop + [fr[1], fr[0]]]


def strip(frames):
    return np.concatenate(frames, axis=1)


OPEN_H, OPEN_TOP = 128, 60   # game_chestshow's 64 x 128 frame (ChestShowLogic.ART): the tile centre at (32, 108), so the 2 x 2
                             # chest (its centre the tile's top left corner) sits on rows 60..123 once the widget is moved half a
                             # tile left (ChestShowLogic.openBox); the rows above are room for the particles


def tall(f):
    out = np.zeros((OPEN_H, PX, 4), np.uint8)
    out[OPEN_TOP:OPEN_TOP + PX] = f
    return out


def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()[:16]


def png_bytes(a):
    buf = io.BytesIO()
    Image.fromarray(a, 'RGBA').save(buf, format='PNG', optimize=True)
    return buf.getvalue()


def draw_all():
    return {r['key']: (strip(idle_frames(r['key'])), strip(open_frames(r['key']))) for r in ROWS}


# ------------------------------------------------------------------------------------------------------------- the files
def spec_text():
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(FIELDS)
    for r in ROWS:
        w.writerow([r[k] if k != 'flags' else FLAGS for k in FIELDS])
    return out.getvalue()


def sums_text(arts):
    return ''.join('%s  %s idle\n%s  %s open\n' % (digest(i), k, digest(o), k) for k, (i, o) in arts.items())


def things_text():
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in ROWS:
        w.writerow(['chest_' + r['key'], 'item', 'container', r['name'], 'elemental_chests/' + r['key'], 0, 0, 2, 2, 1, PHASES,
                    FLAGS, 'new', '', 'ms=%d|family=elemental_chests' % MS])
    return out.getvalue()


def open_path(key):
    return os.path.join(OPEN_DIR, 'open_%s.png' % key)


def problems(key, idle, opn):
    out = []
    if idle.shape != (PX, PX * PHASES, 4):
        out.append('idle strip %s' % (idle.shape,))
    if opn.shape != (OPEN_H, PX * OPEN_FRAMES, 4):
        out.append('open strip %s' % (opn.shape,))
    for name, a in (('idle', idle), ('open', opn)):
        if set(np.unique(a[..., 3]).tolist()) - {0, 144, 255}:
            out.append('%s: alpha is not 0 / 144 / 255' % name)
        if (a[a[..., 3] == 0][:, :3] != 0).any():
            out.append('%s: colour under transparent pixels' % name)
    frames = [idle[:, i * PX:(i + 1) * PX] for i in range(PHASES)]
    if len({digest(f) for f in frames}) < PHASES // 2:
        out.append('the idle loop hardly moves')
    closed = load(key, 'closed')
    ys = np.nonzero(closed[..., 3])[0]
    for i in (1, 2, 3):
        o = load(key, 'open%d' % i)
        oy = np.nonzero(o[..., 3])[0]
        if not len(oy) or oy.max() != ys.max():
            out.append('open%d does not stand on the closed chest\'s foot' % i)
    return out


def words_problems():
    if not os.path.exists(WORDS):
        return ['no %s' % os.path.relpath(WORDS, ROOT)]
    rows = list(csv.DictReader(open(WORDS, newline='', encoding='utf-8')))
    if [r.get('key') for r in rows] != [r['key'] for r in ROWS]:
        return ['the words csv names other keys than ROWS']
    return ['%s: no prompt' % r['key'] for r in rows if len(r.get('prompt') or '') < 200]


def check(quiet=False):
    say = (lambda *a: None) if quiet else print
    errs = []
    if (open(SPEC, encoding='utf-8').read() if os.path.exists(SPEC) else '') != spec_text():
        errs.append('art_import/elemental_chests.csv is not the table of the script (run gen_elemental_chests.py table --write)')
    errs += words_problems()
    arts = draw_all()
    if any(digest(arts[k][0]) != digest(v[0]) or digest(arts[k][1]) != digest(v[1]) for k, v in draw_all().items()):
        errs.append('two draws differ')
    for r in ROWS:
        idle, opn = arts[r['key']]
        errs += ['%s: %s' % (r['key'], e) for e in problems(r['key'], idle, opn)]
        p = open_path(r['key'])
        if not os.path.exists(p) or not np.array_equal(np.asarray(Image.open(p).convert('RGBA')), opn):
            errs.append('game_chestshow/images/open_%s.png is not the drawing (run gen_elemental_chests.py table --write)' % r['key'])
    if (open(SUMS, encoding='utf-8').read() if os.path.exists(SUMS) else '') != sums_text(arts):
        errs.append('art_import/elemental_chests.sums is stale (run gen_elemental_chests.py table --write)')
    if [r['client_id'] for r in ROWS] != list(range(FIRST, FIRST + len(ROWS))):
        errs.append('client ids are not %d.. in order' % FIRST)
    for e in errs:
        print('FAIL', e)
    say('elemental chests: %d chests, %s' % (len(ROWS), 'OK' if not errs else '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(write):
    if not write:
        sys.stdout.write(spec_text())
        return 0
    arts = draw_all()
    os.makedirs(OPEN_DIR, exist_ok=True)
    for k, (_i, o) in arts.items():
        open(open_path(k), 'wb').write(png_bytes(o))
    open(SPEC, 'w', encoding='utf-8', newline='').write(spec_text())
    open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(arts))
    print('wrote', os.path.relpath(SPEC, ROOT), os.path.relpath(SUMS, ROOT), 'and the open strips in',
          os.path.relpath(OPEN_DIR, ROOT))
    return 0


def preview(out):
    arts = draw_all()
    S = 5
    n = PHASES * 2 + OPEN_FRAMES + 8
    frames = []
    for t in range(n):
        cv = np.zeros((PX * S + 16, len(ROWS) * (PX * S + 8) + 8, 3), np.uint8)
        cv[...] = (34, 30, 36)
        for j, r in enumerate(ROWS):
            idle, opn = arts[r['key']]
            if t < PHASES * 2:
                f = idle[:, (t % PHASES) * PX:(t % PHASES + 1) * PX]
            elif t < PHASES * 2 + OPEN_FRAMES:
                i = t - PHASES * 2
                f = opn[OPEN_TOP:OPEN_TOP + PX, i * PX:(i + 1) * PX]
            else:
                i = (t - PHASES * 2 - OPEN_FRAMES) % PHASES
                f = idle[:, i * PX:(i + 1) * PX]
            big = np.kron(f, np.ones((S, S, 1), np.uint8)).astype(np.int32)
            x = 8 + j * (PX * S + 8)
            reg = cv[8:8 + PX * S, x:x + PX * S].astype(np.int32)
            al = big[..., 3:4]
            cv[8:8 + PX * S, x:x + PX * S] = ((big[..., :3] * al + reg * (255 - al)) // 255).astype(np.uint8)
        frames.append(cv)
    tmp = tempfile.mkdtemp(prefix='chests_')
    try:
        for i, f in enumerate(frames):
            Image.fromarray(f).save(os.path.join(tmp, '%04d.png' % i))
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', str(1000 // MS), '-i', os.path.join(tmp, '%04d.png'),
                        '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-pix_fmt', 'yuv420p', '-movflags', 'faststart', out],
                       check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('wrote', out)
    return 0


# ------------------------------------------------------------------------------------------------------------- pair
def build(dat, spr, out_dir, first=FIRST, expect=EXPECT_ITEMS):
    """the chests appended as new 2 x 2 items of 12 phases (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    if os.path.abspath(os.path.dirname(os.path.abspath(dat))) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    if check(quiet=True):
        sys.exit('refused: `check` fails (the table, the sums or the pictures are not current)')
    arts = draw_all()
    work = tempfile.mkdtemp(prefix='elemental_chests_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'elemental_chests'))
        for r in ROWS:
            Image.fromarray(arts[r['key']][0], 'RGBA').save(os.path.join(work, 'elemental_chests', r['key'] + '.png'))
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
    print('elemental chests: %d items %d..%d appended%s' % (len(ROWS), first, first + len(ROWS) - 1,
                                                            '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def live(dat, spr, first=FIRST, log=print, assets=None):
    """the pair holds every chest at its id: one 2 x 2 item of 12 phases, the dat flags and the pixels of the idle loop; [] =
    fine. Pending (no problem) while client_pair.PAIR_ASSETS is under PAIR and the pair has no item of this step yet."""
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
        log('live: pending, the pair has no item %d and PAIR_ASSETS is %d (the elemental chests come with pair %d)'
            % (first, a, PAIR))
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
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, 2, 2, 1, 1, 1, PHASES):
            bad.append('%s: item %d is not one 2x2 item of %d phases' % (r['key'], cid, PHASES))
            continue
        if b''.join(bytes([b]) + v for b, v in t.flags) != want:
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, FLAGS))
        got = G.pair_frames(s, g, 2, 2, PHASES)
        idle = arts[r['key']][0]
        for f in range(PHASES):
            if not np.array_equal(iat.decoded(got[f]), iat.decoded(idle[:, f * PX:(f + 1) * PX])):
                bad.append('%s: item %d phase %d differs from the drawing' % (r['key'], cid, f))
                break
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
    if cmd == 'preview' and len(a) == 2:
        return preview(a[1])
    if cmd == 'build' and len(a) == 4:
        return build(a[1], a[2], a[3])
    if cmd == 'live' and len(a) == 3:
        bad = live(a[1], a[2])
        for b in bad:
            print('FAIL', b)
        print('elemental chests live: %d chests, %s' % (len(ROWS), 'OK' if not bad else '%d problems' % len(bad)))
        return 1 if bad else 0
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
