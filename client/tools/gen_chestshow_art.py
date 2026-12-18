#!/usr/bin/env python3
"""Art of the chest presence (O1032, module game_chestshow; client/MANIFEST.md "Chest presence (O1032)").

Quest chests, event chests (the rift and Descent chest, the Sealed Coffer) and the Cursed Chest get a light of their own over
the map while the viewer has not opened them yet, and a short burst when they open. Everything is drawn here from shapes and noise
with a fixed seed: no reference art, nothing third-party. A strip is one row of frames of 64 x 128 px (two tiles wide, four high),
left to right. The foot of the light is at (32, 112) of a frame, 4 px below the centre of the chest's tile (the same point the
loot beams of game_lootbeams use, so lootbeamslogic's box rule places both).

Owner 2026-12-16: "O efeito amarelo você pode usar igual o do cursed só mudando a cor. Pode tirar os feixes de luz." So every
kind wears the Cursed Chest's effect in its own colours (gen_aura_art.SMOKE: violet, gold, cyan) and no strip has a light column.
The floor smoke under the chest is game_chestaura's (gen_aura_art.chest_smoke: cursed_smoke, quest_smoke, event_smoke, drawn
under the item); these strips draw over the map, so they keep off the chest:

  idle_quest.png    24 frames  gold smoke rising from behind the chest and swaying, hard gold motes
  idle_event.png    24 frames  the same in cyan
  idle_cursed.png   24 frames  the same in violet, red motes
  burst_quest.png   12 frames  the opening: a flash on the lid, a puff of smoke, sparks that fly out and fall, a shock ring on
  burst_event.png              the floor; in the kind's colours (no column)
  burst_cursed.png

The soft smoke is straight alpha; the motes and sparks are hard pixels with alpha 255 and a 144 rim, so they read as pixel art
at 1x. The module plays the idle loop at 100 ms a frame (2.4 s, the 12 x 200 ms of the floor smoke), the burst at 60 ms a frame
(720 ms); chestshow_logic.lua holds the same counts (chestshow_test.lua reads the files against them).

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
import tempfile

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
IDLE, BURST = 24, 12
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


# ---------------------------------------------------------------- the idle loop: the Cursed Chest's smoke in the kind's colours
# The owner (2026-12-16): "O efeito amarelo você pode usar igual o do cursed só mudando a cor. Pode tirar os feixes de luz." Every
# kind wears the Cursed Chest's effect, only its colours changed (owner 2026-12-16): the floor smoke is game_chestaura's
# (gen_aura_art.chest_smoke: cursed_smoke, quest_smoke, event_smoke, drawn under the chest), the taller smoke and the hard motes
# here, in the same colours (gen_aura_art.SMOKE). No light column, no star, no ring.
sys.path.insert(0, HERE)
import gen_aura_art as _aura  # noqa: E402

SMOKE = _aura.SMOKE


def soft_blob(x0, y0, rx, ry, color, a):
    out = np.zeros((H, W, 4), np.float32)
    out[..., :3] = np.array(color, np.float32) / 255.0
    out[..., 3] = np.clip(a * np.exp(-(((X - x0) / rx) ** 2 + ((Y - y0) / ry) ** 2)), 0, 1)
    return out


def over(dst, src):
    sa, da = src[..., 3:4], dst[..., 3:4]
    oa = sa + da * (1 - sa)
    dst[..., :3] = (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    dst[..., 3:4] = oa


def to_u8(F_):
    a = np.clip(F_, 0, 1)
    a[..., 3] *= smooth(0.0, 10.0, np.minimum(X, W - X)) * smooth(0.0, 10.0, np.minimum(Y, H - Y))  # the soft smoke fades before the frame edge
    a[a[..., 3] < 0.006] = 0
    return np.clip(np.rint(a * 255.0), 0, 255).astype(np.uint8)


def idle_frame(kind, f, rng_seed):
    P, S = PAL[kind], SMOKE[kind]
    p = f / IDLE
    F_ = np.zeros((H, W, 4), np.float32)
    rng = random.Random(rng_seed)
    # the taller smoke of the cursed light: blobs that rise from the chest and sway, kept off the chest itself
    for k in range(6):
        ph = rng.random()
        q = (p + ph) % 1.0
        x0 = FOOT_X + rng.uniform(-15, 15) + 4 * math.sin(2 * math.pi * (q * 1.0 + ph))
        y0 = FOOT_Y - 4 - q * 74
        rad = 5 + q * 7
        col = tuple(int(S['lo'][i] + (S['hi'][i] - S['lo'][i]) * 0.4 * q) for i in range(3))
        b = soft_blob(x0, y0, rad * 1.2, rad * 1.4, col, 0.42 * math.sin(math.pi * q) ** 1.2)
        b[..., 3] *= MASK
        over(F_, b)
    img = to_u8(F_)
    # the hard motes, rising (a loop: each mote's height is a phase of the loop)
    core, rim = rgb(P['mote']), rgb(P['rim'])
    for k in range(16):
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
    return img


# ---------------------------------------------------------------- the opening burst: no light column
def burst_frame(kind, f, rng_seed):
    P, S = PAL[kind], SMOKE[kind]
    t = (f + 0.5) / BURST
    C, Hh = rgb(P['color']), rgb(P['hot'])
    E = np.zeros((H, W, 3), np.float32)
    # the flash on the lid
    fl = math.exp(-((t - 0.08) / 0.14) ** 2)
    add(E, blob(FOOT_X, LID_Y, 8 + 12 * t, 6 + 8 * t) * 4.0 * fl, Hh)
    add(E, blob(FOOT_X, LID_Y, 22, 14) * 1.4 * fl, C)
    # the shock ring on the floor
    sr = 6 + 26 * smooth(0.0, 0.7, t)
    add(E, ring(FOOT_X, FOOT_Y, sr, sr * 0.36, width=0.9, glow=2.2) * (1 - smooth(0.3, 0.95, t)) * 1.3, C)
    light = finish(E).astype(np.float32) / 255.0
    # a puff of the kind's smoke out of the lid, widening and fading
    F_ = np.zeros((H, W, 4), np.float32)
    rng = random.Random(rng_seed)
    for k in range(10):
        ang = rng.uniform(-math.pi, 0)
        dist = rng.uniform(6, 20) * smooth(0.0, 0.8, t)
        x0 = FOOT_X + math.cos(ang) * dist * 1.3
        y0 = LID_Y - 2 + math.sin(ang) * dist - 10 * t
        rad = 4 + 7 * t
        col = tuple(int(S['lo'][i] + (S['hi'][i] - S['lo'][i]) * (0.6 - 0.4 * t)) for i in range(3))
        over(F_, soft_blob(x0, y0, rad, rad * 0.9, col, 0.6 * (1 - smooth(0.35, 1.0, t)) * smooth(0.0, 0.12, t)))
    over(F_, light)
    img = to_u8(F_)
    # sparks: out of the lid, up and out, then down
    core, rim = rgb(P['mote']), rgb(P['rim'])
    for k in range(26):
        ang = rng.uniform(-math.pi * 0.95, -math.pi * 0.05)
        v = rng.uniform(90, 190)
        g = 300.0
        life_k = rng.uniform(0.6, 1.0)
        if t > life_k:
            continue
        s_ = t * BURST * BURST_MS / 1000.0
        x = FOOT_X + math.cos(ang) * v * s_
        y = LID_Y + math.sin(ang) * v * s_ + 0.5 * g * s_ * s_
        if not (6 <= x < W - 7 and 6 <= y < H - 7):    # gone before the frame edge: no spark is cut in half
            continue
        mote(img, x, y, core, rim, big=(k % 2 == 0 and t < 0.6))
        tx = x - math.cos(ang) * 2
        ty = y - (math.sin(ang) * v + g * s_) / max(v, 1) * 2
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
        if f.endswith('.png') and f not in names and not f.startswith('open_'):   # open_KEY.png: gen_elemental_chests.py
            bad.append(f + ' (not drawn by the generator)')
    if bad:
        print('chest presence strips out of date: ' + ', '.join(bad))
        return 1
    print('chest presence strips ok (%d)' % len(names))
    return 0


# ---------------------------------------------------------------- preview on the real sprites (never committed)
def preview(outdir, pair):
    """before / after on a floor of the pair: the reward chest every quest and event chest wore with the light of before (the
    committed strips of git HEAD~ when there, else none), then the gilded quest chest, the rune-bound event chest (both drawn by
    sprites/gen_chest_looks.py, items of pair 122) and the Cursed Chest with the new smoke; idle, then each opens in turn. 4x
    nearest with a 1x row under it; an MP4 and two stills (needs Tibia.dat / Tibia.spr and ffmpeg)."""
    sys.path.insert(0, os.path.join(HERE, 'sprites'))
    from datspr import Dat, Spr, render_thing
    import gen_chest_looks as CL
    d, s = Dat(os.path.join(pair, 'Tibia.dat')), Spr(os.path.join(pair, 'Tibia.spr'))
    os.makedirs(outdir, exist_ok=True)
    strips = dict(all_strips())
    looks = CL.draw_all()

    def item(i):
        return render_thing(d.items[i - 100], s)

    def fr(arr, i, n, w=W):
        return Image.fromarray(arr[:, (i % n) * w:(i % n + 1) * w], 'RGBA')

    old = {}
    for name in ('idle_quest.png', 'burst_quest.png'):
        try:
            raw = subprocess.run(['git', '-C', HERE, 'show', 'HEAD:client/overlay/modules/game_chestshow/images/' + name],
                                 capture_output=True, check=True).stdout
            import io as _io
            old[name] = np.asarray(Image.open(_io.BytesIO(raw)).convert('RGBA'))
        except Exception:  # noqa: BLE001
            pass
    sigil = Image.open(os.path.join(AURA, 'reward_sigil.png')).convert('RGBA') if os.path.exists(os.path.join(AURA, 'reward_sigil.png')) else None
    tile = item(410).crop((0, 0, 32, 32))
    CASES = [('antes', None, Image.fromarray(np.asarray(item(CL.STOCK).convert('RGBA')))),
             ('quest', 'quest', Image.fromarray(looks['chest_quest_gilded'], 'RGBA')),
             ('event', 'event', Image.fromarray(looks['chest_event_runes'], 'RGBA')),
             ('cursed', 'cursed', item(38642).convert('RGBA'))]
    TW, TH = 3, 5
    IDLE_N = 48
    SLOT = BURST + 10

    def cell(case, i):
        label, kind, chest = case
        im = Image.new('RGBA', (TW * 32, TH * 32))
        for x in range(TW):
            for y in range(TH):
                im.paste(tile, (x * 32, y * 32))
        cx, cy = 32, 3 * 32
        j = CASES.index(case)
        k = i - IDLE_N
        opening = None
        opened = False
        if k >= 0:
            slot, at = divmod(k, SLOT)
            if slot == j and at < BURST:
                opening = at
            opened = slot > j or (slot == j and at >= BURST)
        if kind is None:
            if sigil is not None and not opened:
                n = sigil.height
                a = sigil.crop((((i // 2) % (sigil.width // n)) * n, 0, ((i // 2) % (sigil.width // n) + 1) * n, n))
                im.alpha_composite(a, (cx + 16 - n // 2, cy + 16 - n // 2))
            im.alpha_composite(chest, (cx + 32 - chest.width, cy + 32 - chest.height))
            key = 'burst_quest.png' if opening is not None else 'idle_quest.png'
            if key in old and (opening is not None or not opened):
                arr = old[key]
                o = fr(arr, opening if opening is not None else i, arr.shape[1] // 64)
                im.alpha_composite(o, (cx + 16 - 32, cy + 20 - 112))
            return im
        if not opened:  # game_chestaura's floor smoke under the chest, 12 frames of 200 ms
            fl = Image.open(os.path.join(AURA, '%s_smoke.png' % kind)).convert('RGBA')
            k2 = (i // 2) % (fl.width // 64)
            im.alpha_composite(fl.crop((k2 * 64, 0, k2 * 64 + 64, 64)), (cx + 16 - 32, cy + 16 - 32))
        im.alpha_composite(chest, (cx + 32 - chest.width, cy + 32 - chest.height))
        if opening is not None:
            o = fr(strips['burst_%s.png' % kind], opening, BURST)
        elif not opened:
            o = fr(strips['idle_%s.png' % kind], i, IDLE)
        else:
            return im
        big = Image.new('RGBA', (im.width, im.height + 64))
        big.alpha_composite(im, (0, 64))
        big.alpha_composite(o, (cx + 16 - 32, 64 + cy + 20 - 112))
        return big.crop((0, 64, im.width, im.height + 64))

    frames_dir = tempfile.mkdtemp(prefix='chestshow_', dir=outdir)
    total = IDLE_N + len(CASES) * SLOT + 10
    gap = 6
    for i in range(total):
        cells = [cell(c, i) for c in CASES]
        row = Image.new('RGBA', (len(cells) * (TW * 32 + gap), TH * 32), (12, 10, 9, 255))
        for j, c in enumerate(cells):
            row.alpha_composite(c, (j * (TW * 32 + gap), 0))
        Z = 4
        big = row.resize((row.width * Z, row.height * Z), Image.NEAREST)
        out = Image.new('RGB', (big.width, big.height + 18 + row.height + 8), (12, 10, 9))
        out.paste(big.convert('RGB'), (0, 18))
        out.paste(row.convert('RGB'), (0, 18 + big.height + 4))
        dr = ImageDraw.Draw(out)
        for j, c in enumerate(CASES):
            dr.text((j * (TW * 32 + gap) * Z + 4, 3), {'quest': 'quest 48483', 'event': 'event 48484', 'cursed': 'cursed 38642'}.get(c[0], c[0]) if c[1] else 'antes (reward chest 38758)', fill=(235, 225, 205))
        out.save(os.path.join(frames_dir, 'f%03d.png' % i))
        if i == 10:
            out.save(os.path.join(outdir, 'chests_v2_idle.png'))
        if i == IDLE_N + SLOT + 4:
            out.save(os.path.join(outdir, 'chests_v2_opening.png'))
    mp4 = os.path.join(outdir, 'chests_v2.mp4')
    if shutil.which('ffmpeg'):
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '10', '-i', os.path.join(frames_dir, 'f%03d.png'),
                        '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23', mp4],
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
