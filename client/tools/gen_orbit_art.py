#!/usr/bin/env python3
"""Orbiting auras of game_cosmeticfx (O927): small pixel sprites that circle the character (server cosmetics_config.lua
kind "orbit", `orbits` names the art keys). Cosmetic only: a picture, no power.

Every design is drawn here from pixel patterns with a fixed rule (no reference art, nothing third-party, no random draw):
  images/orbits/<art>_back.png    64 px x FRAMES, one row of square frames: the sprites on the far half of the orbit
  images/orbits/<art>_front.png   64 px x FRAMES: the sprites on the near half
  images/orbits/<art>.png         64 x 64: frame 0 of both halves together (the Cosmetics window's list picture)
The client draws the back strip as a creature bottom widget (under the outfit) and the front strip as a top widget (over
it, Creature:addTopWidget; an engine without it draws both under the outfit), on one timer, the frame picked by image-clip.
So a sprite passes behind the body and comes round in front of it.

The orbit is an ellipse round the character's waist (ORBIT: centre, radii), the near half lower on the screen. The N sprites of a
design are alike and evenly spaced, so a loop turns the ring by 1 / N of a turn and closes without a jump; FRAMES phases a
loop at the design's frame time (DESIGNS ms). Alpha is 0, 144 or 255 only: the body of a sprite 255, its glow, trail and
spark pixels 144 (docs/SPRITE_STYLE.md). A far sprite is drawn in its darker colours.

client/overlay/modules/game_cosmeticfx/cosmeticfxlogic.lua CF.ORBITS keeps the same keys, frame count and frame times
(cosmeticfxlogic_test.lua reads the strips against them).

python3 -I client/tools/gen_orbit_art.py              # write the strips into the module
python3 -I client/tools/gen_orbit_art.py --check      # the committed strips have the pixels this draws (exit 1 if not)
python3 -I client/tools/gen_orbit_art.py --preview OUT.mp4 [--dat D --spr S]
    # an H.264 video (yuv420p, faststart) of every design round a character on a floor, never committed (ffmpeg); with a
    # client pair the character and the floor are its sprites, else a plain stand-in figure

Only numpy and Pillow (PNG read and write); the pixels are set by numpy, so the strips do not depend on Pillow's drawing.
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'overlay', 'modules', 'game_cosmeticfx', 'images', 'orbits')
PX = 64                 # one frame is 64 x 64: two tiles of 32 px, the character's tile centre in its middle
FRAMES = 24             # phases of one loop
ORBIT = (25.0, 26.0, 18.0, 6.5)   # centre x, centre y, radius x, radius y: round the body, which the engine draws 8 px up
#                                    and left of its tile (the tile centre is the frame's middle, 32, 32)
BOB = 1.5               # px up and down of each sprite over its turn
ALPHA_SOFT = 144
ALPHA_SOLID = 255

# art key -> (shape, count, frame ms, colours)  colours: body, light, dark (outline / far), glow
DESIGNS = {
    'ember': ('ember', 4, 100, ((255, 140, 40), (255, 230, 120), (150, 40, 10), (255, 110, 30))),
    'skull': ('skull', 3, 110, ((226, 214, 190), (255, 250, 236), (70, 56, 48), (170, 230, 120))),
    'wisp': ('wisp', 3, 100, ((150, 230, 255), (240, 255, 255), (40, 90, 150), (110, 200, 255))),
    'blade': ('blade', 3, 90, ((190, 200, 214), (255, 255, 255), (70, 76, 92), (230, 70, 60))),
    'rune': ('rune', 4, 120, ((176, 110, 255), (236, 210, 255), (70, 30, 130), (150, 80, 255))),
    'frost': ('frost', 4, 110, ((150, 214, 255), (250, 255, 255), (40, 90, 170), (170, 230, 255))),
    'venom': ('venom', 4, 100, ((110, 220, 70), (210, 255, 150), (30, 90, 20), (120, 230, 60))),
    'star': ('star', 5, 100, ((255, 210, 80), (255, 250, 210), (170, 110, 20), (255, 220, 110))),
}
ORDER = list(DESIGNS)

# pixel patterns, centred on their middle cell: '#' body, '+' light, 'o' dark, '.' nothing
SHAPES = {
    'ember': ['..#..', '.#+#.', '#+++#', '.#+#.', '..#..'],
    'skull': ['.###.', '#####', '#o#o#', '##+##', '.#.#.'],
    'wisp': ['.+#+.', '+###+', '.+#+.'],
    'rune': [['#.#', '###', '#.#', '.#.', '.#.'], ['###', '..#', '.#.', '#..', '###'],
             ['#.#', '#.#', '###', '..#', '..#'], ['.#.', '#+#', '.#.', '#.#', '.#.']],
    'frost': ['..#..', '.#+#.', '#+++#', '.#+#.', '..#..'],
    'venom': ['..#..', '.###.', '##+##', '#####', '.###.'],
    'star': ['..#..', '.#+#.', '#+++#', '.#+#.', '..#..'],
}


def blank(n):
    """FRAMES empty RGBA frames as one array (frame, y, x, channel)"""
    return np.zeros((n, PX, PX, 4), np.uint8)


def put(img, x, y, rgb, alpha):
    """one pixel; a body pixel (255) always wins, a soft one only lands on an empty pixel"""
    x, y = int(round(x)), int(round(y))
    if not (0 <= x < PX and 0 <= y < PX):
        return
    if alpha == ALPHA_SOLID or img[y, x, 3] == 0:
        img[y, x, :3] = rgb
        img[y, x, 3] = alpha


def stamp(img, pattern, cx, cy, cols, far):
    body, light, dark, _ = cols
    if far:
        body, light = shade(body, 0.62), shade(light, 0.7)
    h, w = len(pattern), len(pattern[0])
    ox, oy = int(round(cx)) - w // 2, int(round(cy)) - h // 2
    for j, row in enumerate(pattern):
        for i, ch in enumerate(row):
            if ch == '#':
                put(img, ox + i, oy + j, body, ALPHA_SOLID)
            elif ch == '+':
                put(img, ox + i, oy + j, light, ALPHA_SOLID)
            elif ch == 'o':
                put(img, ox + i, oy + j, dark, ALPHA_SOLID)


def halo(img, pattern, cx, cy, rgb):
    """a one pixel glow (144) round the pattern's painted cells"""
    h, w = len(pattern), len(pattern[0])
    ox, oy = int(round(cx)) - w // 2, int(round(cy)) - h // 2
    for j, row in enumerate(pattern):
        for i, ch in enumerate(row):
            if ch != '.':
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    put(img, ox + i + dx, oy + j + dy, rgb, ALPHA_SOFT)


def shade(rgb, k):
    return tuple(int(round(c * k)) for c in rgb)


def beat(u, count, m):
    """0..1, a function of the slot phase u that repeats every `count` slots (m whole): sprite k at the end of the loop is
    in the state sprite k + 1 was in at its start, so the strip closes; m / count turns of the beat a loop"""
    return 0.5 + 0.5 * math.cos(2 * math.pi * m * u / count)


def tick(u, count, steps):
    """a whole step 0..steps-1 of the slot phase, `steps` a slot, shifted between sprites, repeating every `count` slots"""
    return int(math.floor(steps * u * (count + 1) / count)) % steps


def position(u, count):
    """(x, y, depth) at slot phase u = k + f / FRAMES (sprite k, frame f): the ring turns 1 / count of a turn a loop, so
    sprite k ends where sprite k + 1 began; depth > 0 is the near half (lower on the screen)"""
    cx, cy, rx, ry = ORBIT
    t = 2 * math.pi * u / count
    bob = BOB * math.sin(2 * math.pi * 2 * u)
    return cx + rx * math.cos(t), cy + ry * math.sin(t) - bob, math.sin(t)


def draw_sprite(img, shape, u, count, cols, x, y, depth):
    far = depth < 0
    glow = shade(cols[3], 0.7) if far else cols[3]
    back = 1.0 / FRAMES  # one frame of slot phase
    if shape == 'ember':
        pat = SHAPES['ember']
        if beat(u, count, 4 * count + 1) > 0.35:
            halo(img, pat, x, y, glow)
        stamp(img, pat, x, y, cols, far)
        # two sparks behind it on the orbit (144), rising a little
        for lag, rise in ((1.2, 1), (2.4, 2)):
            px_, py_, _ = position(u - lag * back * 2, count)
            put(img, px_, py_ - rise - 2, glow, ALPHA_SOFT)
    elif shape == 'skull':
        stamp(img, SHAPES['skull'], x, y, cols, far)
        # the eyes glow on a beat (a green spark in each socket)
        if beat(u, count, 3 * count + 1) > 0.5:
            ox, oy = int(round(x)) - 2, int(round(y)) - 2
            put(img, ox + 1, oy + 2, glow, ALPHA_SOLID)
            put(img, ox + 3, oy + 2, glow, ALPHA_SOLID)
    elif shape == 'wisp':
        # a tail of three soft pixels behind along the orbit, waving
        for i in range(1, 4):
            px_, py_, _ = position(u - i * back * 2, count)
            put(img, px_, py_ - math.sin(2 * math.pi * (3 * u + i / 3)), glow, ALPHA_SOFT)
        if beat(u, count, 2 * count + 1) > 0.5:
            halo(img, SHAPES['wisp'], x, y, glow)
        stamp(img, SHAPES['wisp'], x, y, cols, far)
    elif shape == 'blade':
        # a short blade that spins in place: 7 px along its turning angle, a bright tip, a red guard
        a = 2 * math.pi * (2 * count + 1) * u / count
        dx, dy = math.cos(a), math.sin(a) * 0.7
        body, light, dark, guard = cols
        if far:
            body, light, guard = shade(body, 0.62), shade(light, 0.7), shade(guard, 0.7)
        for i in range(-3, 4):
            put(img, x + dx * i, y + dy * i, light if i == 3 else body, ALPHA_SOLID)
            put(img, x + dx * i - dy * 0.6, y + dy * i + dx * 0.6, dark if far else body, ALPHA_SOLID)
        put(img, x - dx * 4, y - dy * 4, guard, ALPHA_SOLID)
        put(img, x - dx * 4 - dy, y - dy * 4 + dx, guard, ALPHA_SOLID)
        put(img, x - dx * 4 + dy, y - dy * 4 - dx, guard, ALPHA_SOLID)
        # the flash of the edge (144) beside the blade
        put(img, x + dx * 1 - dy, y + dy * 1 + dx, light, ALPHA_SOFT)
    elif shape == 'rune':
        glyph = SHAPES['rune'][int(math.floor(2 * u)) % 4]
        if beat(u, count, 4 * count + 1) > 0.3:
            halo(img, glyph, x, y, glow)
        stamp(img, glyph, x, y, cols, far)
    elif shape == 'frost':
        stamp(img, SHAPES['frost'], x, y, cols, far)
        # a twinkle on the tip, and a flake falling under the shard
        if beat(u, count, 3 * count + 1) > 0.6:
            put(img, x, y - 3, cols[1], ALPHA_SOLID)
            put(img, x, y - 4, glow, ALPHA_SOFT)
            put(img, x - 3, y, glow, ALPHA_SOFT)
            put(img, x + 3, y, glow, ALPHA_SOFT)
        put(img, x + 1, y + 3 + tick(u, count, 4), glow, ALPHA_SOFT)
    elif shape == 'venom':
        pat = SHAPES['venom']
        if beat(u, count, 2 * count + 1) > 0.5:
            halo(img, pat, x, y, glow)
        stamp(img, pat, x, y, cols, far)
        # a drip under it
        drip = tick(u, count, 6)
        if drip < 4:
            put(img, x, y + 3 + drip, glow, ALPHA_SOFT)
    elif shape == 'star':
        big = beat(u, count, 3 * count + 1) > 0.5
        pat = SHAPES['star'] if big else ['.#.', '#+#', '.#.']
        if big:
            halo(img, pat, x, y, glow)
        stamp(img, pat, x, y, cols, far)


def draw(art):
    """-> (back, front) arrays of FRAMES frames"""
    shape, count, _, cols = DESIGNS[art]
    back, front = blank(FRAMES), blank(FRAMES)
    for f in range(FRAMES):
        # far sprites into the back strip, near ones into the front strip, each in depth order
        sprites = []
        for k in range(count):
            u = (k + f / FRAMES) % count  # the same phase gives the same pixels, whichever sprite it is
            sprites.append(position(u, count) + (u,))
        for x, y, depth, u in sorted(sprites, key=lambda s: s[2]):
            draw_sprite(back[f] if depth < 0 else front[f], shape, u, count, cols, x, y, depth)
    return back, front


def frame_at(art, u_shift):
    """the whole picture (back and front) one slot phase step on: frame FRAMES is frame 0 again (tests)"""
    shape, count, _, cols = DESIGNS[art]
    img = blank(1)[0]
    sprites = [position((k + u_shift) % count, count) + ((k + u_shift) % count,) for k in range(count)]
    for x, y, depth, u in sorted(sprites, key=lambda s: s[2]):
        draw_sprite(img, shape, u, count, cols, x, y, depth)
    return img


def strip(frames):
    return np.concatenate(list(frames), axis=1)


def icon(back, front):
    img = back[0].copy()
    m = front[0][..., 3] > 0
    img[m] = front[0][m]
    return img


def images():
    """{file name: RGBA array}"""
    out = {}
    for art in ORDER:
        back, front = draw(art)
        out[art + '_back.png'] = strip(back)
        out[art + '_front.png'] = strip(front)
        out[art + '.png'] = icon(back, front)
    return out


def check(made):
    bad = []
    for name, arr in made.items():
        path = os.path.join(OUT, name)
        if not os.path.exists(path):
            bad.append('missing ' + name)
            continue
        have = np.asarray(Image.open(path).convert('RGBA'))
        if have.shape != arr.shape or not np.array_equal(have, arr):
            bad.append('differs: ' + name)
    extra = sorted(set(os.listdir(OUT)) - set(made)) if os.path.isdir(OUT) else []
    bad += ['not drawn by this script: ' + e for e in extra]
    return bad


# ---------------------------------------------------------------- preview video (never committed)
def stand_in():
    """a plain figure 32 x 32 (head, body, legs) when no client pair is given"""
    a = np.zeros((32, 32, 4), np.uint8)
    a[6:12, 13:19] = (214, 170, 130, 255)
    a[12:22, 11:21] = (90, 60, 120, 255)
    a[22:30, 12:15] = (60, 50, 70, 255)
    a[22:30, 17:20] = (60, 50, 70, 255)
    return Image.fromarray(a, 'RGBA')


def pair_sprites(dat_path, spr_path):
    sys.path.insert(0, os.path.join(HERE, 'sprites'))
    import datspr  # noqa: E402
    dat, spr = datspr.Dat(dat_path), datspr.Spr(spr_path)
    body = coloured_outfit(datspr, dat, spr, 128) or stand_in()
    floor = None
    for gid in (4515, 4526, 106, 351, 410):
        t = dat.items[gid - 100] if hasattr(dat, 'items') and 0 <= gid - 100 < len(dat.items) else None
        if t is not None and t.w == 1 and t.h == 1:
            floor = datspr.render_thing(t, spr)
            if np.asarray(floor)[..., 3].mean() > 200:
                break
            floor = None
    return body, floor


def coloured_outfit(datspr, dat, spr, look):
    """the south standing picture of an outfit with its colour template filled (head, body, legs, feet)"""
    t = dat.outfit(look)
    if t is None:
        return None
    base = np.asarray(datspr.render_thing(t, spr)).astype(float)
    if t.layers < 2:
        return Image.fromarray(base.astype(np.uint8), 'RGBA')
    x = 2 if t.px >= 4 else 0
    mask = np.zeros_like(base)
    for hh in range(t.h):
        for ww in range(t.w):
            a = spr.sprite(t.sprites[datspr.sprite_index(t, x, 0, 0, 1, 0, ww, hh)])
            if a is not None:
                oy, ox = (t.h - 1 - hh) * 32, (t.w - 1 - ww) * 32
                mask[oy:oy + 32, ox:ox + 32] = a
    tint = {(255, 255, 0): (150, 110, 70), (255, 0, 0): (120, 40, 40), (0, 255, 0): (60, 60, 90), (0, 0, 255): (70, 50, 40)}
    out = base.copy()
    for key, col in tint.items():
        m = (mask[..., 3] > 0) & np.all(np.abs(mask[..., :3] - key) < 40, axis=-1)
        out[m, :3] = base[m, :3] * np.array(col) / 255.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA')


def preview(path, dat_path=None, spr_path=None):
    if not shutil.which('ffmpeg'):
        print('gen_orbit_art --preview: ffmpeg not found')
        return 1
    body, floor = (pair_sprites(dat_path, spr_path) if dat_path and spr_path else (stand_in(), None))
    if floor is None:
        f = np.zeros((32, 32, 4), np.uint8)
        f[..., :3] = (52, 46, 40)
        f[..., 3] = 255
        f[::8, :, :3] = (44, 38, 33)
        f[:, ::8, :3] = (44, 38, 33)
        floor = Image.fromarray(f, 'RGBA')
    scale, cols = 3, 4
    rows = (len(ORDER) + cols - 1) // cols
    cell = 96
    W, H = cols * cell * scale, rows * cell * scale
    strips = {a: draw(a) for a in ORDER}
    total_ms, step = 6000, 25
    tmp = tempfile.mkdtemp(prefix='orbit_preview_')
    try:
        n = 0
        for t in range(0, total_ms, step * 2):
            frame = Image.new('RGBA', (cols * cell, rows * cell), (20, 18, 16, 255))
            for i, art in enumerate(ORDER):
                ox, oy = (i % cols) * cell, (i // cols) * cell
                for ty in range(3):
                    for tx in range(3):
                        frame.alpha_composite(floor, (ox + tx * 32, oy + ty * 32))
                back, front = strips[art]
                fi = (t // DESIGNS[art][2]) % FRAMES
                # the character stands on the middle tile; outfits are drawn up and to the left of their tile by 8 px
                tile = (ox + 32, oy + 32)
                frame.alpha_composite(Image.fromarray(back[fi], 'RGBA'), (tile[0] - 16, tile[1] - 16))
                bw, bh = body.size
                frame.alpha_composite(body, (tile[0] + 32 - bw - 8, tile[1] + 32 - bh - 8))
                frame.alpha_composite(Image.fromarray(front[fi], 'RGBA'), (tile[0] - 16, tile[1] - 16))
            frame = frame.convert('RGB').resize((W, H), Image.NEAREST)
            frame.save(os.path.join(tmp, 'f%05d.png' % n))
            n += 1
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(1000 // (step * 2)), '-i', os.path.join(tmp, 'f%05d.png'),
               '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-movflags', '+faststart', path]
        subprocess.run(cmd, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('gen_orbit_art --preview: wrote %s (%d bytes)' % (path, os.path.getsize(path)))
    return 0


def main(argv):
    made = images()
    if '--check' in argv:
        bad = check(made)
        for b in bad:
            print('gen_orbit_art --check:', b)
        if bad:
            return 1
        print('gen_orbit_art --check: %d pictures up to date' % len(made))
        return 0
    if '--preview' in argv:
        arg = lambda k: argv[argv.index(k) + 1] if k in argv else None  # noqa: E731
        return preview(arg('--preview'), arg('--dat'), arg('--spr'))
    os.makedirs(OUT, exist_ok=True)
    for name, arr in made.items():
        Image.fromarray(arr, 'RGBA').save(os.path.join(OUT, name), optimize=True)
    print('gen_orbit_art: wrote %d pictures to %s' % (len(made), os.path.normpath(OUT)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
