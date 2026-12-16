#!/usr/bin/env python3
"""Art of the chest presence (O1032, module game_chestshow; client/MANIFEST.md "Chest presence (O1032)").

Quest chests, event chests (the rift chest, the Sealed Coffer) and the Cursed Chest get a light of their own over the map while
the viewer has not opened them yet, and a short burst when they open. Everything is drawn here from shapes and noise with a
fixed seed: no reference art, nothing third-party. A strip is one row of frames of 64 x 128 px (two tiles wide, four high), left
to right. The foot of the light, the middle of its floor ring, is at (32, 112) of a frame, 4 px below the centre of the chest's
tile (the same point the loot beams of game_lootbeams use, so lootbeamslogic's box rule places both).

  idle_quest.png    16 frames  gold: a hollow floor ring with a travelling glint, a soft column that rises from the lid, a gold
                               star on top that breathes, motes rising, two twinkles
  idle_event.png    16 frames  cyan and blue: the same column, two thin rings that climb it and fade, cold motes
  idle_cursed.png   16 frames  blood red and violet: a red column with a violet fringe, violet smoke rising and swaying, embers
  burst_quest.png   12 frames  the opening: a flash on the lid, a light column that shoots up and fades, sparks that fly out and
  burst_event.png              fall, a shock ring on the floor; in the kind's colours
  burst_cursed.png

The soft light is energy turned into straight alpha (like the loot beams); the motes, embers and sparks are hard pixels with
alpha 255 and a 144 rim, so they read as pixel art at 1x. The middle of the chest (the 26 x 24 px of the item) is kept light:
the column starts at the lid, the ring lies round the chest's foot, so the chest stays seen.
The module plays the idle loop at 100 ms a frame (1.6 s), the burst at 60 ms a frame (720 ms); chestshow_logic.lua holds the
same counts (chestshow_test.lua reads the files against them).

python3 -I client/tools/gen_chestshow_art.py                 # write the strips into the module
python3 -I client/tools/gen_chestshow_art.py --check         # the committed strips are what the generator draws (exit 1 if not)
python3 -I client/tools/gen_chestshow_art.py --out DIR       # write them somewhere else
python3 -I client/tools/gen_chestshow_art.py --preview DIR --pair PAIR_DIR   # before / after pictures and an MP4 on the real
                                                             # sprites (needs Tibia.dat / Tibia.spr and ffmpeg; never committed)

numpy and Pillow are needed (CI runs the check in the fx venv). The check compares decoded pixels with a tolerance of TOL.
"""
import math
import os
import random
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(os.path.dirname(HERE), 'overlay', 'modules', 'game_chestshow')
OUT = os.path.join(MODULE, 'images')
AURA = os.path.join(os.path.dirname(HERE), 'overlay', 'modules', 'game_chestaura', 'images', 'chest')
SEED = 20261216
W, H = 64, 128
FOOT_X, FOOT_Y = 32.0, 112.0
LID_Y = 96.0          # the top of a one-tile chest in the frame (tile centre 108, the chest about 24 px high)
IDLE, BURST = 16, 12
IDLE_MS, BURST_MS = 100, 60
TOL = 4
KINDS = ('quest', 'event', 'cursed')

PAL = {
    'quest': dict(color='#ffb627', deep='#c8641a', hot='#fff1b8', mote='#ffe58a', rim='#b8701c'),
    'event': dict(color='#3fd3ff', deep='#2a5bd9', hot='#d8f8ff', mote='#9ff0ff', rim='#2a6fb8'),
    'cursed': dict(color='#e0283c', deep='#7a1fa8', hot='#ffb0bc', mote='#ff5a5a', rim='#6a1890'),
}

Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
X, Y = X + 0.5, Y + 0.5


def rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def smooth(e0, e1, v):
    t = np.clip((v - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def gauss(v, s):
    return np.exp(-(v / s) ** 2)


def add(E, field, color):
    E += field[..., None] * color


def blob(x0, y0, rx, ry=None):
    ry = ry or rx
    return np.exp(-(((X - x0) / rx) ** 2 + ((Y - y0) / ry) ** 2))


def ring(cx, cy, rx, ry, width=0.9, glow=2.6, arc=None):
    r = np.sqrt(((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2)
    d = np.abs(r - 1.0) * (rx + ry) / 2
    f = gauss(d, width) * 0.9 + gauss(d, glow) * 0.25
    if arc is not None:
        ang, half, gain = arc
        da = np.angle(np.exp(1j * (np.arctan2((Y - cy) / ry, (X - cx) / rx) - ang)))
        f = f * (0.55 + gain * np.exp(-(da / half) ** 2))
    return f


def chest_mask():
    """1 outside the chest body, low on it: the light keeps off the item"""
    body = smooth(11.0, 14.0, np.abs(X - FOOT_X)) + smooth(0.0, 3.0, np.maximum(LID_Y - 2 - Y, Y - (FOOT_Y + 8)))
    return np.clip(0.06 + body, 0.0, 1.0)


MASK = chest_mask()


def finish(E):
    edge = smooth(0.5, 5, X) * smooth(0.5, 5, W - X) * smooth(0.5, 6, Y) * smooth(0.5, 4, H - Y)
    E = E * edge[..., None]
    m = E.max(axis=2)
    a = 1.0 - np.exp(-1.4 * m)
    hue = E / np.maximum(m, 1e-6)[..., None]
    white = (np.clip((m - 0.9) / 1.5, 0, 1) ** 1.2 * 0.7)[..., None]
    col = hue * (1 - white) + white
    a = np.where(a < 0.006, 0.0, a)
    out = np.zeros((H, W, 4), np.float32)
    out[..., :3] = col
    out[..., 3] = a
    out[a == 0] = 0
    return np.clip(np.rint(out * 255.0), 0, 255).astype(np.uint8)


def put_px(img, x, y, color, alpha):
    """a hard pixel over the soft light (straight alpha, 'over')"""
    x, y = int(round(x)), int(round(y))
    if not (0 <= x < W and 0 <= y < H):
        return
    a = alpha / 255.0
    da = img[y, x, 3] / 255.0
    oa = a + da * (1 - a)
    if oa <= 0:
        return
    src = np.array(color, np.float32)
    dst = img[y, x, :3].astype(np.float32)
    img[y, x, :3] = np.clip(np.rint((src * a + dst * da * (1 - a)) / oa), 0, 255).astype(np.uint8)
    img[y, x, 3] = int(round(oa * 255))


def mote(img, x, y, core, rim, big=False):
    """a 1 px (or 2 x 2) mote with a 144 rim cross"""
    c = tuple(int(v * 255) for v in core)
    r = tuple(int(v * 255) for v in rim)
    pts = [(0, 0)] if not big else [(0, 0), (1, 0), (0, 1), (1, 1)]
    rims = set()
    for dx, dy in pts:
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (dx + ox, dy + oy)
            if q not in pts:
                rims.add(q)
    for dx, dy in sorted(rims):
        put_px(img, x + dx, y + dy, r, 144)
    for dx, dy in pts:
        put_px(img, x + dx, y + dy, c, 255)


# ---------------------------------------------------------------- the idle loop
def column(E, P, p, gain=1.0, top=10.0):
    C, D, Hh = rgb(P['color']), rgb(P['deep']), rgb(P['hot'])
    t = np.clip((LID_Y - Y) / (LID_Y - top), -1, 2)
    env = np.where(t < 0, 0.0, np.clip(1 - t, 0, 1) ** 1.25) * smooth(-0.05, 0.08, t)
    widen = 1 + 0.5 * np.clip(t, 0, 1)
    shimmer = 1 + 0.28 * np.sin(2 * math.pi * (1.4 * t - p))
    xs = X - FOOT_X
    add(E, env * shimmer * gauss(xs, 2.6 * widen) * 1.05 * gain, C)
    add(E, env * shimmer * gauss(xs, 9.0 * widen) * 0.55 * gain, D)
    add(E, env * shimmer * gauss(xs, 0.8 * widen) * 0.9 * gain, Hh)


def floor_ring(E, P, p, ring_on=True):
    C, D = rgb(P['color']), rgb(P['deep'])
    breath = 0.85 + 0.15 * math.sin(2 * math.pi * p)
    if ring_on:
        add(E, ring(FOOT_X, FOOT_Y, 19.5, 7.0, arc=(2 * math.pi * p, 0.7, 1.6)) * 0.85 * MASK, C)
    # a soft pool of light round the chest, low and wide, that breathes with the loop
    add(E, blob(FOOT_X, FOOT_Y - 6, 22, 14) * 0.6 * breath * MASK, D)
    add(E, blob(FOOT_X, FOOT_Y + 1, 18, 6) * 0.55 * breath * MASK, C)


def idle_frame(kind, f, rng_seed):
    P = PAL[kind]
    p = f / IDLE
    E = np.zeros((H, W, 3), np.float32)
    floor_ring(E, P, p, ring_on=(kind != 'quest'))
    column(E, P, p, gain=0.9 if kind == 'cursed' else 1.0)
    rng = random.Random(rng_seed)
    if kind == 'quest':
        # a gold star over the column that breathes
        b = 0.75 + 0.25 * math.sin(2 * math.pi * p)
        sx, sy = FOOT_X, 26.0
        star = (gauss(X - sx, 0.9) * gauss(Y - sy, 9.0 * b) + gauss(Y - sy, 0.9) * gauss(X - sx, 9.0 * b)) * 1.1 \
            + blob(sx, sy, 4.5 * b) * 1.0
        add(E, star, rgb(P['hot']))
        add(E, blob(sx, sy, 9.0) * 0.25 * b, rgb(P['color']))
    elif kind == 'event':
        for k in range(2):
            q = (p + k * 0.5) % 1.0
            cy = LID_Y - 4 - q * 64
            rx = 13 - q * 6
            add(E, ring(FOOT_X, cy, rx, rx * 0.36, width=0.7, glow=1.8) * (1 - q) ** 1.4 * 0.9 * MASK, rgb(P['color']))
    else:
        # violet smoke: blobs that rise and sway, looping
        for k in range(6):
            ph = rng.random()
            q = (p + ph) % 1.0
            x0 = FOOT_X + rng.uniform(-9, 9) + 4 * math.sin(2 * math.pi * (q * 1.0 + ph))
            y0 = FOOT_Y - 4 - q * 74
            rad = 5 + q * 7
            add(E, blob(x0, y0, rad * 1.2, rad * 1.4) * 0.75 * math.sin(math.pi * q) ** 1.2 * MASK, rgb(P['deep']))
    img = finish(E)
    # the hard motes, rising (a loop: each mote's height is a phase of the loop)
    core, rim = rgb(P['mote']), rgb(P['rim'])
    n = 14 if kind != 'cursed' else 16
    for k in range(n):
        ph = rng.random()
        spd = rng.choice((1, 1, 2))
        q = (p * spd + ph) % 1.0
        x = FOOT_X + rng.uniform(-14, 14) + 1.6 * math.sin(2 * math.pi * (q * 1.5 + ph))
        y = FOOT_Y + 2 - q * 84
        if abs(x - FOOT_X) < 11 and LID_Y - 2 < y < FOOT_Y + 8:
            continue  # never on the chest itself
        if q > 0.92:
            continue
        mote(img, x, y, core, rim, big=(k % 4 == 0))
    # twinkles: a short plus that lights two frames in sixteen
    for k in range(3):
        tx, ty = FOOT_X + rng.choice((-1, 1)) * rng.uniform(12, 20), rng.uniform(40, 80)
        on = (f + k * 5) % IDLE
        if on in (0, 1):
            arm = 2 if on == 0 else 1
            hot = tuple(int(v * 255) for v in rgb(P['hot']))
            for d in range(-arm, arm + 1):
                put_px(img, tx + d, ty, hot, 255 if d == 0 else 144)
                put_px(img, tx, ty + d, hot, 255 if d == 0 else 144)
    return img


# ---------------------------------------------------------------- the opening burst
def burst_frame(kind, f, rng_seed):
    P = PAL[kind]
    t = (f + 0.5) / BURST
    C, D, Hh = rgb(P['color']), rgb(P['deep']), rgb(P['hot'])
    E = np.zeros((H, W, 3), np.float32)
    # the flash on the lid
    fl = math.exp(-((t - 0.08) / 0.14) ** 2)
    add(E, blob(FOOT_X, LID_Y, 8 + 12 * t, 6 + 8 * t) * 4.0 * fl, Hh)
    add(E, blob(FOOT_X, LID_Y, 22, 14) * 1.4 * fl, C)
    # the column shooting up
    reach = 10 + (LID_Y - 10) * (1 - smooth(0.0, 0.35, t))      # its top: from the lid to the frame top
    life = smooth(0.0, 0.12, t) * (1 - smooth(0.45, 1.0, t))
    tt = np.clip((LID_Y - Y) / (LID_Y - 6), 0, 1)
    front = smooth(-6, 6, Y - reach)
    env = np.where(Y < LID_Y + 2, 1.0, 0.0) * front * (1 - tt * 0.55) * life
    xs = X - FOOT_X
    w = 1 + 1.6 * smooth(0.25, 1.0, t)
    add(E, env * gauss(xs, 4.2 * w) * 2.4, C)
    add(E, env * gauss(xs, 1.2 * w) * 2.2, Hh)
    add(E, env * gauss(xs, 11.0 * w) * 0.8, D)
    # the shock ring on the floor
    sr = 6 + 26 * smooth(0.0, 0.7, t)
    add(E, ring(FOOT_X, FOOT_Y, sr, sr * 0.36, width=0.9, glow=2.2) * (1 - smooth(0.3, 0.95, t)) * 1.3, C)
    img = finish(E)
    # sparks: out of the lid, up and out, then down
    rng = random.Random(rng_seed)
    core, rim = rgb(P['mote']), rgb(P['rim'])
    for k in range(26):
        ang = rng.uniform(-math.pi * 0.95, -math.pi * 0.05)
        v = rng.uniform(90, 190)
        g = 300.0
        life_k = rng.uniform(0.6, 1.0)
        if t > life_k:
            continue
        s = t * BURST * BURST_MS / 1000.0
        x = FOOT_X + math.cos(ang) * v * s
        y = LID_Y + math.sin(ang) * v * s + 0.5 * g * s * s
        if not (3 <= x < W - 4 and 3 <= y < H - 4):    # gone before the frame edge: no spark is cut in half
            continue
        mote(img, x, y, core, rim, big=(k % 2 == 0 and t < 0.6))
        # a one-pixel trail behind it
        tx = x - math.cos(ang) * 2
        ty = y - (math.sin(ang) * v + g * s) / max(v, 1) * 2
        put_px(img, tx, ty, tuple(int(c * 255) for c in rim), 144)
    return img


def strip(frames):
    return np.concatenate(frames, axis=1)


def all_strips():
    out = []
    for i, kind in enumerate(KINDS):
        seed = SEED + 101 * i
        out.append(('idle_%s.png' % kind, strip([idle_frame(kind, f, seed) for f in range(IDLE)])))
        out.append(('burst_%s.png' % kind, strip([burst_frame(kind, f, seed + 7) for f in range(BURST)])))
    return out


def load(path):
    return np.asarray(Image.open(path).convert('RGBA'))


def write(outdir):
    os.makedirs(outdir, exist_ok=True)
    for name, arr in all_strips():
        Image.fromarray(arr, 'RGBA').save(os.path.join(outdir, name), optimize=True)
    print('chest presence strips written to %s' % outdir)
    return 0


def check():
    bad = []
    names = set()
    for name, arr in all_strips():
        names.add(name)
        path = os.path.join(OUT, name)
        if not os.path.exists(path):
            bad.append(name + ' (missing)')
        else:
            got = load(path)
            if got.shape != arr.shape or np.abs(got.astype(np.int16) - arr.astype(np.int16)).max() > TOL:
                bad.append(name + ' (differs)')
    for f in sorted(os.listdir(OUT)) if os.path.isdir(OUT) else []:
        if f.endswith('.png') and f not in names:
            bad.append(f + ' (not drawn by the generator)')
    if bad:
        print('chest presence strips out of date: ' + ', '.join(bad))
        return 1
    print('chest presence strips ok (%d)' % len(names))
    return 0


# ---------------------------------------------------------------- preview on the real sprites (never committed)
def preview(outdir, pair):
    sys.path.insert(0, os.path.join(HERE, 'sprites'))
    from datspr import Dat, Spr, render_thing
    d, s = Dat(os.path.join(pair, 'Tibia.dat')), Spr(os.path.join(pair, 'Tibia.spr'))
    os.makedirs(outdir, exist_ok=True)
    Z = 2
    strips = dict(all_strips())

    def item(i, phase=0):
        return render_thing(d.items[i - 100], s, phase=phase)

    def fr(name, i, n):
        a = strips[name]
        return Image.fromarray(a[:, (i % n) * W:(i % n + 1) * W], 'RGBA')

    def aura(name, i):
        path = os.path.join(AURA, name + '.png')
        if not os.path.exists(path):
            return None
        im = Image.open(path).convert('RGBA')
        n = im.height
        k = im.width // n
        return im.crop(((i % k) * n, 0, (i % k + 1) * n, n))

    floor_id = 410
    tile = item(floor_id).crop((0, 0, 32, 32))
    # (kind, chest client id, 2 x 2?, the aura strip of game_chestaura under it today)
    CASES = [('quest', 38758, False, 'reward_sigil', 'Baú da Quest', True), ('event', 38758, False, 'reward_sigil', 'Baú do Evento', False),
             ('cursed', 38642, False, 'cursed_smoke', 'Baú Amaldiçoado', True)]
    TW, TH = 3, 5

    def cell(kind, cid, big, aname, after, i, opening=None, keep=True):
        im = Image.new('RGBA', (TW * 32, TH * 32))
        for x in range(TW):
            for y in range(TH):
                im.paste(tile, (x * 32, y * 32))
        cx, cy = 1 * 32, 3 * 32  # the chest's tile (top left)
        a = aura(aname, i // 2) if (keep or not after) else None
        off = -16 if big else 0
        if a is not None:
            im.alpha_composite(a, (cx + 16 - a.width // 2 + off, cy + 16 - a.height // 2 + off))
        chest = item(cid)
        im.alpha_composite(chest, (cx + 32 - chest.width + (0 if not big else 0), cy + 32 - chest.height))
        if after:
            name = 'burst_%s.png' % kind if opening is not None else 'idle_%s.png' % kind
            o = fr(name, opening if opening is not None else i, BURST if opening is not None else IDLE)
            im.alpha_composite(o, (cx + 16 - 32 + off, cy + 20 - 112 + off))
        return im

    def label(im, text, sub=None):
        dr = ImageDraw.Draw(im)
        dr.rectangle((0, 0, im.width, 12), fill=(0, 0, 0, 210))
        dr.text((3, 0), text, fill=(255, 255, 255, 255))
        return im

    frames_dir = os.path.join(outdir, 'frames')
    os.makedirs(frames_dir, exist_ok=True)
    total = 48 + 3 * (BURST + 8)
    for i in range(total):
        row = Image.new('RGBA', (len(CASES) * 2 * TW * 32 + 10, TH * 32 + 14), (12, 10, 9, 255))
        for j, (kind, cid, big, aname, text, keep) in enumerate(CASES):
            opening = None
            if i >= 48:
                k = i - 48
                slot = k // (BURST + 8)
                if slot == j and k % (BURST + 8) < BURST:
                    opening = k % (BURST + 8)
            b = cell(kind, cid, big, aname, False, i)
            a = cell(kind, cid, big, aname, True, i, opening, keep)
            x0 = j * 2 * TW * 32 + (j * 5)
            row.alpha_composite(b, (x0, 14))
            row.alpha_composite(a, (x0 + TW * 32, 14))
            dr = ImageDraw.Draw(row)
            dr.text((x0 + 2, 1), 'antes', fill=(180, 170, 150, 255))
            dr.text((x0 + TW * 32 + 2, 1), 'depois: ' + kind, fill=(240, 228, 208, 255))
        big = row.resize((row.width * Z, row.height * Z), Image.NEAREST).convert('RGB')
        big.save(os.path.join(frames_dir, 'f%03d.png' % i))
        if i == 5:
            big.save(os.path.join(outdir, 'chests_before_after.png'))
        if i == 48 + 3:
            big.save(os.path.join(outdir, 'chests_opening.png'))
    mp4 = os.path.join(outdir, 'chests_preview.mp4')
    if shutil.which('ffmpeg'):
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '10', '-i', os.path.join(frames_dir, 'f%03d.png'),
                        '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', mp4],
                       check=True)
    shutil.rmtree(frames_dir)
    print('preview in %s' % outdir)
    return 0


def main(argv):
    args = argv[1:]
    if '--preview' in args:
        pair = args[args.index('--pair') + 1] if '--pair' in args else '/var/tmp/p121'
        return preview(args[args.index('--preview') + 1], pair)
    if '--check' in args:
        return check()
    out = args[args.index('--out') + 1] if '--out' in args else OUT
    return write(out)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
