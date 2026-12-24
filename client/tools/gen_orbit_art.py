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
    # an H.264 video (yuv420p, faststart) of every design round a character on a dark floor, a grid with the store names,
    # each at 3x and 1x, never committed (ffmpeg); with a client pair the character and the floor are its sprites, else a
    # plain stand-in figure
python3 -I client/tools/gen_orbit_art.py --sheet OUT.png [--dat D --spr S]    # a contact sheet, every second frame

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
    # the particle designs (shape 'fx': drawn by FX[art] below; count = their main bodies; colours = the list accent)
    'prism': ('fx', 4, 90, ((255, 120, 220),)),
    'neon': ('fx', 4, 80, ((0, 255, 240),)),
    'halo': ('fx', 3, 100, ((255, 200, 50),)),
    'aurora': ('fx', 2, 100, ((60, 255, 150),)),
    'moon': ('fx', 5, 110, ((200, 220, 255),)),
    'comet': ('fx', 2, 90, ((60, 150, 255),)),
    'candy': ('fx', 4, 100, ((255, 90, 180),)),
    'twin': ('fx', 2, 90, ((235, 25, 70),)),
    'ashrune': ('fx', 4, 110, ((255, 130, 30),)),
    'galaxy': ('fx', 3, 100, ((160, 90, 255),)),
    'toxic': ('fx', 4, 100, ((100, 255, 60),)),
    'coins': ('fx', 6, 100, ((255, 200, 40),)),
    'ledger': ('fx', 5, 100, ((236, 214, 164),)),        # O1119: never sold, the prize of the Tale of Cinderhold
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


# ================================================================ the particle designs (O927 second set, owner 2026-12-08:
# "coisas bem chamativas, coloridas e diferentes; capriche nas partículas"). Bright many-colour palettes, dozens of particles
# each, every design its own motion. A design is a function of the loop phase t (0..1, frame f is t = f / FRAMES) that
# emits pixels (x, y, depth, colour, alpha) in a small 3D frame round the body: X across, H up from the waist, Z towards
# the viewer. Depth < 0 goes to the back strip, the rest to the front strip, each painted far to near. Every motion is a
# whole number of turns or beats a loop (or a life phase frac(n t + offset) with n whole), so frame FRAMES is frame 0.
# The front strip leaves the face clear (FACE): a sprite that passes there is behind the head.
TAU = 2 * math.pi
CX, CY, ZK = 25.0, 26.0, 0.36     # the waist point of the frame (ORBIT's centre) and the height of the depth axis on screen
FACE = (8, 10, 30, 21)            # x0, y0, x1, y1 of the head in the frame: a standing body's (x 20..28) and one leaning at the
#                                   game's angle (x 8..18), which an outfit of the pair does
EPS = 1e-7                        # a nudge of t, so a phase never sits on a step boundary (t = 0 and t = 1 round alike)


def frac(v):
    return v - math.floor(v)


def rnd(i, k=0):
    """a fixed number 0..1 per particle (no random draw: the same pixels every run)"""
    return frac(math.sin(i * 12.9898 + k * 78.233 + 0.5) * 43758.5453)


def hsv(h, s=1.0, v=1.0):
    """a colour of the wheel, snapped to 24 hues and steps of 0.1 (a short palette, no one-off shades)"""
    import colorsys
    h, s, v = math.floor(frac(h) * 24 + 0.5 + 1e-9) / 24, math.floor(s * 10 + 0.5) / 10, math.floor(v * 10 + 0.5) / 10
    r, g, b = colorsys.hsv_to_rgb(frac(h), s, v)
    return (int(r * 255 + 0.5), int(g * 255 + 0.5), int(b * 255 + 0.5))


def mix(a, b, k):
    """a blend of two colours in quarter steps (a short palette)"""
    k = math.floor(max(0.0, min(1.0, k)) * 4 + 0.5 + 1e-9) / 4
    return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))


def ramp(cols, k):
    """a colour along a list of colours, k 0..1"""
    k = max(0.0, min(0.9999, k)) * (len(cols) - 1)
    i = int(k)
    return mix(cols[i], cols[i + 1], k - i)


def proj(X, H, Z):
    return CX + X, CY - H + Z * ZK, Z


class Emit:
    def __init__(self):
        self.px = []

    def __call__(self, x, y, z, rgb, a=ALPHA_SOLID):
        self.px.append((z, x, y, rgb, a))

    def dot(self, x, y, z, col, size=1, light=None, rim=None, glow=None, a=ALPHA_SOLID):
        """size 1 a pixel, 2 a plus, 3 a round 13 px gem; light on the upper left, a selective dark rim on the lower right"""
        if size <= 1:
            self(x, y, z, col, a)
            offs = ((0, 0),)
        elif size == 2:
            offs = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
            for dx, dy in offs:
                self(x + dx, y + dy, z, (light or col) if (dx, dy) == (0, 0) else col, a)
        else:
            offs = [(dx, dy) for dy in range(-2, 3) for dx in range(-2, 3)
                    if (abs(dx) + abs(dy) <= 2 if size == 3 else not (abs(dx) == 2 and abs(dy) == 2))]
            for dx, dy in offs:
                c = col
                if dx + dy >= 2 and rim is not None:
                    c = rim
                elif dx + dy <= -1 and light is not None:
                    c = light
                self(x + dx, y + dy, z, c, a)
            if light is not None:
                self(x, y, z, (255, 255, 255), a)
        if glow is not None:
            r = {1: 1, 2: 2, 3: 3, 4: 4}[min(size, 4)]
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if abs(dx) + abs(dy) == r or (size >= 4 and abs(dx) == 3 and abs(dy) <= 1) \
                            or (size >= 4 and abs(dy) == 3 and abs(dx) <= 1):
                        self(x + dx, y + dy, z - 0.01, glow, ALPHA_SOFT)

    def twinkle(self, x, y, z, col, arm=1, core=(255, 255, 255)):
        """a star of four arms: the core and the first pixel of each arm solid, the rest soft"""
        self(x, y, z, core)
        for d in range(1, arm + 1):
            a = ALPHA_SOLID if d == 1 else ALPHA_SOFT
            for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):
                self(x + dx, y + dy, z, col, a)

    def line(self, x0, y0, x1, y1, z, col, a=ALPHA_SOLID):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            k = i / n
            self(x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, z, col, a)


def paint(E):
    """-> (back, front) RGBA frames of the emitted pixels, painted far to near"""
    back, front = blank(1)[0], blank(1)[0]
    for z, x, y, rgb, a in sorted(E.px, key=lambda p: p[0]):
        xi, yi = int(math.floor(x + 0.5)), int(math.floor(y + 0.5))
        if not (1 <= xi <= PX - 2 and 1 <= yi <= PX - 2):
            continue   # a clear border: the engine would cut a sprite at the frame's edge
        if z >= 0:
            if FACE[0] <= xi <= FACE[2] and FACE[1] <= yi <= FACE[3]:
                continue
            put(front, xi, yi, rgb, a)
        else:
            put(back, xi, yi, rgb, a)
    return back, front


def burst_q(t, start, length):
    """0..1 inside the loop's one burst window, else None"""
    q = (t - start) / length
    return q if 0 <= q < 1 else None


# ---------------------------------------------------------------- 1. Prism Rings: two rings turning against each other
def fx_prism(t, E):
    rings = ((4, 19.0, -3.0, 1, 0.0), (3, 11.0, 6.0, -1, 0.5))   # count, radius, height, turns a loop, hue start
    shard = [(dx, dy) for dy in range(-3, 4) for dx in range(-2, 3) if abs(dx) / 2.5 + abs(dy) / 3.5 <= 1.0]
    for ri, (n, R, H0, turn, h0) in enumerate(rings):
        for k in range(n):
            def pos(s, k=k, n=n, R=R, H0=H0, turn=turn):
                a = TAU * (turn * s + k / n)
                return proj(R * math.cos(a), H0 + 1.5 * math.sin(TAU * 2 * s + k), R * math.sin(a))
            hue = h0 + k / n + t
            for j in range(9, 0, -1):     # the trail: solid then soft, each step a little further round the hue
                x, y, z = pos(t - j * 0.011 * (1 if turn > 0 else 1))
                c = hsv(hue - j * 0.05, 0.75, 1.0)
                if j <= 2:
                    E.dot(x, y, z, c, 2)
                elif j <= 5:
                    E(x, y, z, c)
                elif j <= 8:
                    E(x, y, z, c, ALPHA_SOFT)
            x, y, z = pos(t)
            for dx, dy in shard:          # a prism shard: the colours of the rainbow from its tip to its foot
                c = hsv(hue + (dy + 3) * 0.08, 0.85, 1.0)
                if (dx + 1, dy) not in shard or (dx, dy + 1) not in shard:
                    c = hsv(hue + 0.3, 1.0, 0.5)   # the selective rim: the lower right edge
                if dx == -1 and -2 <= dy <= 0 or (dx, dy) == (0, -1):
                    c = (255, 255, 255)
                E(x + dx, y + dy, z + 0.02, c)
            for dx, dy in ((0, -4), (0, 4), (-3, 0), (3, 0), (-2, -2), (2, 2)):
                E(x + dx, y + dy, z, hsv(hue + 0.5, 0.6, 1.0), ALPHA_SOFT)
    for i in range(44):                   # glitter shed by the outer ring: a hop and a fall, twinkling first
        p = frac(2 * t + rnd(i) + EPS)
        a = TAU * (rnd(i, 1) + (t - p / 2))
        R = 19.0 * (1 + 0.3 * p)
        x, y, z = proj(R * math.cos(a), -3 + 7 * p - 24 * p * p, R * math.sin(a))
        c = hsv(rnd(i, 3) + 2 * t, 0.55, 1.0)
        if p < 0.2:
            E.twinkle(x, y, z, c)
        elif p < 0.6:
            E.dot(x, y, z, c, 2 if i % 5 == 0 else 1)
        elif p < 0.9:
            E(x, y, z, c, ALPHA_SOFT)
    q = burst_q(t, 0.55, 0.25)            # once a loop the rings throw a rainbow fan in front
    if q is not None:
        ox, oy, oz = proj(0, -4, 19)
        for j in range(16):
            b = TAU * j / 16
            d = 2 + 15 * q
            c = hsv(j / 16 + t, 0.8, 1.0)
            E(ox + d * math.cos(b), oy + d * math.sin(b) * 0.55 + 6 * q * q, oz + 1, c, ALPHA_SOLID if q < 0.5 else ALPHA_SOFT)
            if q < 0.5:
                E(ox + (d - 1.5) * math.cos(b), oy + (d - 1.5) * math.sin(b) * 0.55, oz + 1, (255, 255, 255), ALPHA_SOFT)
        if q < 0.35:
            E.twinkle(ox, oy, oz + 1.1, hsv(t, 0.3, 1.0), arm=3)


# ---------------------------------------------------------------- 2. Neon Storm: a tilted ring of bolts with arcs between
NEON = ((0, 255, 240), (255, 40, 220), (0, 255, 240), (255, 40, 220))


def fx_neon(t, E):
    R = 18.0

    def ring(a, r=R):
        X, Z = r * math.cos(a), r * math.sin(a)
        return proj(X, 0.45 * X - 1, Z)

    def bolt(k, s):
        return TAU * (s + k / 4)
    for k in range(4):                     # arcs along the ring to the next bolt, flickering
        if frac(6 * t + k * 0.37 + EPS) < 0.45:
            a0, a1 = bolt(k, t), bolt(k, t) + TAU / 4
            for j in range(1, 14):
                a = a0 + (a1 - a0) * j / 14
                jag = 2.2 * math.sin(TAU * (j * 0.73 + 4 * t + k * 0.31))
                x, y, z = ring(a, R + jag)
                c = (255, 255, 255) if j % 3 == 0 else mix(NEON[k], NEON[(k + 1) % 4], j / 14)
                E(x, y, z, c)
    for k in range(4):                     # the bolts: a white-hot head and a streak
        for j in range(7, 0, -1):
            x, y, z = ring(bolt(k, t - j * 0.012))
            if j <= 2:
                E.dot(x, y, z, NEON[k], 2)
            else:
                E(x, y, z, NEON[k], ALPHA_SOLID if j <= 4 else ALPHA_SOFT)
        x, y, z = ring(bolt(k, t))
        E.dot(x, y, z + 0.02, NEON[k], 2, light=(255, 255, 255), glow=mix(NEON[k], (255, 255, 255), 0.3))
    for i in range(56):                    # sparks that leap off the bolts and fall
        k = i % 4
        p = frac(3 * t + rnd(i) + EPS)
        s0 = t - p / 3
        a = bolt(k, s0)
        x0, H0, Z0 = R * math.cos(a), 0.45 * R * math.cos(a) - 1, R * math.sin(a)
        sp = 5 + 9 * rnd(i, 1)
        X = x0 + math.cos(a) * sp * p + (rnd(i, 2) - 0.5) * 6 * p
        Z = Z0 + math.sin(a) * sp * p
        H = H0 + (5 + 6 * rnd(i, 3)) * p - 26 * p * p
        x, y, z = proj(X, H, Z)
        if p < 0.2:
            E(x, y, z, (255, 255, 255))
        elif p < 0.4 and i % 3 == 0:
            E(x, y, z, (220, 255, 60))             # a lime and a violet spark among the neon
        elif p < 0.4 and i % 3 == 1:
            E(x, y, z, (150, 90, 255))
        elif p < 0.55:
            E(x, y, z, NEON[(k + i // 4) % 4])
        elif p < 0.85:
            E(x, y, z, NEON[(k + 1) % 4], ALPHA_SOFT)
    q = burst_q(t, 0.3, 0.2)               # once a loop the whole ring flashes
    if q is not None:
        for j in range(60):
            a = TAU * j / 60
            x, y, z = ring(a, R + 3 * q)
            c = NEON[j % 2] if j % 5 else (255, 255, 255)
            E(x, y, z - 0.01, c, ALPHA_SOLID if q < 0.45 and j % 2 == 0 else ALPHA_SOFT)


# ---------------------------------------------------------------- 3. Seraph Halo: a ring over the head, feathers falling
HALO = (19.0, 6.0, 8.0, 0.3)   # centre x, centre y, radius, depth height


def fx_halo(t, E):
    hx, hy, R, zk = HALO
    gold, light, deep, violet, vlight = (255, 200, 50), (255, 248, 190), (170, 100, 10), (170, 80, 255), (235, 200, 255)
    sweep = TAU * 2 * t
    for j in range(44):                    # the halo: gold with a white sheen sweeping round it, a dark lip under the front
        a = TAU * j / 44
        X, Z = R * math.cos(a), R * math.sin(a)
        d = abs(frac((a - sweep) / TAU + 0.5) - 0.5) * TAU
        c = (255, 255, 255) if d < 0.35 else light if d < 0.8 else gold
        E(hx + X, hy + Z * zk, Z, c)
        if Z > 2:
            E(hx + X, hy + Z * zk + 1, Z - 0.01, deep)
        E(hx + X, hy + Z * zk - 1, Z - 0.01, mix(gold, violet, 0.5), ALPHA_SOFT)
    for k in range(3):                     # three gems on the halo, violet shifting to rose and sky over the loop
        a = TAU * (t + k / 3)
        X, Z = R * math.cos(a), R * math.sin(a)
        gem = hsv(0.76 + 0.12 * math.sin(TAU * (t + k / 3)), 0.6, 1.0)
        E.dot(hx + X, hy + Z * zk, Z + 0.02, gem, 2, light=vlight, glow=mix(gem, (255, 255, 255), 0.5))
    for i in range(10):                    # feathers drift down round the body, swaying
        p = frac(t + i / 10 + 0.05 * rnd(i) + EPS)
        if p < 0.04:
            continue
        a = TAU * rnd(i, 1) + 0.9 * p
        Rf = 12 + 4 * rnd(i, 2)
        sw = 3 * math.sin(TAU * 2 * p + i)
        X, Z = Rf * math.cos(a) + sw, Rf * math.sin(a)
        x, y, z = proj(X, 17 - 31 * p, Z)
        tilt = 1 if math.cos(TAU * 2 * p + i) > 0 else -1
        al = ALPHA_SOLID if p < 0.8 else ALPHA_SOFT
        cols = ((255, 255, 255), (255, 255, 255), vlight if i % 2 else (255, 230, 150), violet if i % 2 else gold)
        for m, c in enumerate(cols):
            E(x + tilt * (m - 1.5), y + (m - 1.5), z, c, al)
        E(x + tilt * (-0.5) + 1, y - 0.5, z, (220, 220, 255), ALPHA_SOFT)
    for i in range(22):                    # gold and violet glitter rising off the halo
        p = frac(2 * t + rnd(i, 4) + EPS)
        a = TAU * rnd(i, 5) + TAU * t
        X, Z = (R + 1) * math.cos(a), (R + 1) * math.sin(a)
        x, y = hx + X + 1.5 * math.sin(TAU * p + i), hy + Z * zk - 4.5 * p
        c = (gold, violet, (255, 255, 255), (255, 140, 220))[i % 4]
        if p < 0.2:
            E.twinkle(x, y, Z, c)
        elif p < 0.7:
            E(x, y, Z, c)
        else:
            E(x, y, Z, c, ALPHA_SOFT)
    q = burst_q(t, 0.5, 0.18)              # once a loop the halo blazes: rays out of the ring
    if q is not None:
        for j in range(12):
            a = TAU * j / 12 + 0.2
            X, Z = math.cos(a), math.sin(a)
            for d in range(int(1 + 5 * q)):
                r = R + 1.5 + d
                c = (255, 255, 255) if d == 0 else (gold if j % 2 else violet)
                E(hx + X * r, hy + Z * r * zk - d * 0.4, Z * r, c, ALPHA_SOLID if q < 0.5 and d < 3 else ALPHA_SOFT)


# ---------------------------------------------------------------- 4. Aurora Helix: two strands winding up and down
AURORA = (((60, 255, 150), (60, 230, 255), (255, 90, 200)), ((150, 255, 90), (170, 110, 255), (255, 140, 230)))


def fx_aurora(t, E):
    N, R = 9, 13.0
    for s in (0, 1):
        for j in range(N):
            def mote(tt, j=j, s=s):
                ph = tt + j / N
                a = TAU * 2 * ph + s * math.pi
                hk = 0.5 - 0.5 * math.cos(TAU * ph)
                return proj(R * math.cos(a), -12 + 27 * hk, R * math.sin(a)), hk
            for m in (4, 3, 2, 1):
                (x, y, z), hk = mote(t - m * 0.012)
                E(x, y, z, ramp(AURORA[s], hk), ALPHA_SOLID if m <= 2 else ALPHA_SOFT)
            (x, y, z), hk = mote(t)
            c = ramp(AURORA[s], hk)
            E.dot(x, y, z + 0.02, c, 2, light=(255, 255, 255) if j % 3 == 0 else mix(c, (255, 255, 255), 0.6),
                  glow=mix(c, (255, 255, 255), 0.3))
    for i in range(34):                    # aurora dust drifting up through the strands
        p = frac(t + rnd(i) + EPS)
        X = (rnd(i, 1) - 0.5) * 36 + 2 * math.sin(TAU * 2 * p + i)
        Z = (rnd(i, 2) - 0.5) * 30
        x, y, z = proj(X, -14 + 32 * p, Z)
        c = ramp(AURORA[i % 2], frac(p + t))
        if i % 3 == 0 and p < 0.75:
            E(x, y, z, c)
        elif p < 0.9:
            E(x, y, z, c, ALPHA_SOFT)
    q = burst_q(t, 0.7, 0.22)              # once a loop a ring of light bursts out at the waist
    if q is not None:
        for j in range(22):
            b = TAU * j / 22
            r = 6 + 17 * q
            x, y, z = proj(r * math.cos(b), 1 - 3 * q * q, r * math.sin(b))
            c = AURORA[j % 2][2 if j % 4 < 2 else 0]
            E(x, y, z, c, ALPHA_SOLID if q < 0.5 else ALPHA_SOFT)
            if q < 0.6:
                x2, y2, z2 = proj((r - 2) * math.cos(b), 1, (r - 2) * math.sin(b))
                E(x2, y2, z2, (255, 255, 255), ALPHA_SOFT)


# ---------------------------------------------------------------- 5. Breathing Moons: a ring that breathes in and out
STARDUST = ((255, 255, 255), (170, 200, 255), (200, 160, 255), (255, 230, 150), (255, 170, 220), (140, 255, 240))
CRESCENT = ['..####.', '.###...', '###....', '###....', '###....', '.###...', '..####.']


def fx_moon(t, E):
    br = 0.5 - 0.5 * math.cos(TAU * t)
    R, H = 10 + 9 * br, 1 + 2 * br
    for i in range(44):                    # stars in a shell that breathes with the ring, twinkling
        a = TAU * rnd(i)
        r = R * (0.75 + 0.65 * rnd(i, 1))
        x, y, z = proj(r * math.cos(a), H + (rnd(i, 2) - 0.5) * 16, r * math.sin(a))
        tw = 0.5 + 0.5 * math.sin(TAU * (2 * t + rnd(i, 3)))
        c = STARDUST[i % len(STARDUST)]
        if tw > 0.88:
            E.twinkle(x, y, z, c, arm=2 if i % 4 == 0 else 1)
        elif tw > 0.5:
            E(x, y, z, c)
        elif tw > 0.22:
            E(x, y, z, c, ALPHA_SOFT)
    body, light, rim = (200, 220, 255), (255, 255, 255), (120, 80, 220)
    for k in range(5):                     # five crescents, the hollow facing out
        a = TAU * (k + t) / 5
        x, y, z = proj(R * math.cos(a), H, R * math.sin(a))
        flip = math.cos(a) < 0
        hue = frac(0.55 + 0.25 * math.sin(TAU * t))
        tint = hsv(hue, 0.35, 1.0)
        for j, row in enumerate(CRESCENT):
            for i2, ch in enumerate(row):
                if ch != '#':
                    continue
                dx = (3 - i2) if flip else (i2 - 3)
                edge = i2 == len(row.rstrip('.')) - 1
                c = light if (i2 <= 1 and 1 <= j <= 4) else (rim if (j >= 5 or (edge and j >= 3)) else mix(body, tint, 0.55))
                E(x + dx, y + j - 3, z + 0.02, c)
        for dx, dy in ((-4, 0), (0, -4), (0, 4), (-3, -3), (-3, 3)):
            E(x + (-dx if flip else dx), y + dy, z, hsv(hue, 0.5, 1.0), ALPHA_SOFT)
        if br > 0.6:
            E.twinkle(x + (-1 if flip else 1), y, z + 0.03, tint, arm=2 if br > 0.85 else 1)
    q = burst_q(t, 0.45, 0.3)              # at the full breath a ring of moonlight rolls outwards
    if q is not None:
        for j in range(56):
            a = TAU * j / 56
            r = R + 2 + 9 * q
            x, y, z = proj(r * math.cos(a), H, r * math.sin(a))
            c = hsv(0.6 + 0.3 * j / 56, 0.45, 1.0)
            E(x, y, z - 0.01, c, ALPHA_SOLID if q < 0.4 and j % 3 == 0 else ALPHA_SOFT)


# ---------------------------------------------------------------- 6. Bluefire Comet: a comet whose fire turns to blue flame
FIRE = ((255, 255, 235), (255, 240, 110), (255, 170, 40), (255, 80, 30), (230, 30, 90), (120, 90, 255), (60, 150, 255),
        (60, 230, 255))


def fx_comet(t, E):
    def cpos(s):
        a = TAU * 2 * s + 0.3
        X = 19 * math.cos(a)
        return proj(X, -1 + 0.22 * X + 1.5 * math.sin(TAU * 4 * s), 19 * math.sin(a))

    def bpos(s):
        a = -TAU * 3 * s + 2.0
        X = 11 * math.cos(a)
        return proj(X, 5 - 0.15 * X, 11 * math.sin(a))
    for j in range(20, 0, -1):             # the tail: fire into blue flame, solid, then soft, then gone
        x, y, z = cpos(t - j * 0.0075)
        c = ramp(FIRE[1:], j / 20)
        if j <= 7:
            E.dot(x, y, z, c, 2)
        elif j <= 13:
            E(x, y, z, c)
            E(x, y + 1, z, ramp(FIRE[1:], j / 20 + 0.08))
        elif j <= 18:
            E(x, y, z, c, ALPHA_SOFT)
            E(x, y + 1, z, c, ALPHA_SOFT)
    x, y, z = cpos(t)
    E.dot(x, y, z + 0.05, FIRE[1], 4, light=FIRE[0], rim=FIRE[3], glow=FIRE[2])
    for j in range(8, 0, -1):              # a small blue comet the other way round
        x, y, z = bpos(t - j * 0.006)
        E(x, y, z, ramp(FIRE[5:], j / 8), ALPHA_SOLID if j <= 4 else ALPHA_SOFT)
    x, y, z = bpos(t)
    E.dot(x, y, z + 0.03, FIRE[7], 2, light=(255, 255, 255), glow=FIRE[6])
    for i in range(50):                    # embers shed from the tail, falling and cooling to blue
        p = frac(4 * t + rnd(i) + EPS)
        x0, y0, z0 = cpos(t - p / 4 - 0.01)
        x = x0 + (rnd(i, 1) - 0.5) * 8 * p
        y = y0 + (rnd(i, 2) - 0.3) * 4 * p + 14 * p * p
        c = ramp(FIRE[1:], p)
        if p < 0.12 and i % 4 == 0:
            E.twinkle(x, y, z0 - 0.01, c)
        elif p < 0.6:
            E(x, y, z0 - 0.01, c)
        elif p < 0.9:
            E(x, y, z0 - 0.01, c, ALPHA_SOFT)
    q = burst_q(t, 0.1, 0.25)              # once a loop the comet bursts as it passes in front
    if q is not None:
        ox, oy, oz = cpos(0.1)
        for j in range(18):
            b = TAU * j / 18
            d = 2 + 13 * q
            c = ramp(FIRE, q * 0.7 + (j % 3) * 0.1)
            E(ox + d * math.cos(b), oy + d * math.sin(b) * 0.6 + 10 * q * q, oz + 1, c,
              ALPHA_SOLID if q < 0.55 else ALPHA_SOFT)
        if q < 0.3:
            E.twinkle(ox, oy, oz + 1.1, FIRE[1], arm=3)


# ---------------------------------------------------------------- 7. Candy Swarm: dozens of jittering motes and wrapped sweets
CANDY = ((255, 90, 180), (90, 255, 190), (255, 240, 90), (100, 200, 255), (200, 140, 255), (255, 160, 80))


def fx_candy(t, E):
    for i in range(54):                    # the swarm: each mote its own speed, radius and height, a pixel of jitter
        w = (1, 2, -1, -2, 1, 3)[i % 6]
        r = 8 + 13 * rnd(i, 1)
        a = TAU * (w * t + rnd(i))
        H = -11 + 25 * rnd(i, 2) + 2 * math.sin(TAU * 3 * t + i)
        x, y, z = proj(r * math.cos(a), H, r * math.sin(a))
        x += round(math.sin(TAU * (7 * t + rnd(i, 3))))
        y += round(math.sin(TAU * (5 * t + rnd(i, 4))))
        b = frac(3 * t + rnd(i, 5) + EPS)
        c = CANDY[(i + int(6 * t + EPS)) % len(CANDY)]
        if b < 0.12:
            E.dot(x, y, z, c, 2, light=(255, 255, 255))
        elif b < 0.75:
            E(x, y, z, c)
        else:
            E(x, y, z, c, ALPHA_SOFT)
    for k in range(4):                     # four wrapped sweets, the wrapper twisting
        a = TAU * (t + k / 4)
        x, y, z = proj(17 * math.cos(a), -1 + 2 * math.sin(TAU * 2 * t + k), 17 * math.sin(a))
        c, c2 = CANDY[k], mix(CANDY[(k + 2) % len(CANDY)], (255, 255, 255), 0.3 + 0.3 * math.sin(TAU * (t + k / 4)))
        flat = math.cos(TAU * 2 * t + k * 1.3) > 0
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                E(x + dx, y + dy, z + 0.02, c2 if (dx + dy) % 2 == 0 and dx != dy else c)
        E(x - 1, y - 1, z + 0.03, (255, 255, 255))
        E(x + 1, y + 1, z + 0.03, mix(c, (40, 20, 60), 0.5))
        wings = ((-2, -1), (-2, 0), (-2, 1), (-3, 0), (2, -1), (2, 0), (2, 1), (3, 0)) if flat else \
            ((-1, -2), (0, -2), (1, -2), (0, -3), (-1, 2), (0, 2), (1, 2), (0, 3))
        for dx, dy in wings:
            E(x + dx, y + dy, z + 0.02, c2)
    q = burst_q(t, 0.35, 0.35)             # once a loop a fountain of confetti
    if q is not None:
        ox, oy, oz = proj(0, -3, 17)
        for j in range(26):
            vx = (rnd(j, 6) - 0.5) * 34
            vy = -18 - 12 * rnd(j, 7)
            x, y = ox + vx * q, oy + vy * q + 40 * q * q
            c = CANDY[j % len(CANDY)]
            al = ALPHA_SOLID if q < 0.65 else ALPHA_SOFT
            if (j + int(q * 8)) % 2:
                E(x, y, oz + 1, c, al)
                E(x + 1, y, oz + 1, c, al)
            else:
                E(x, y, oz + 1, c, al)
                E(x, y + 1, oz + 1, c, al)


# ---------------------------------------------------------------- 8. Twin Spirits: a crimson and an azure spirit chasing
CRIMSON = ((235, 25, 70), (255, 160, 185), (110, 0, 35))
AZURE = ((40, 170, 255), (210, 245, 255), (10, 50, 150))


def fx_twin(t, E):
    def spirit(s, which):
        aA = TAU * 2 * s + 0.5 * math.sin(TAU * s)
        if which == 0:
            a, r, H = aA, 17 + 2 * math.sin(TAU * 2 * s), 2 + 4 * math.sin(TAU * 3 * s)
        else:
            a, r, H = aA - (0.95 + 0.85 * math.cos(TAU * s)), 15 + 2 * math.cos(TAU * 2 * s), 2 - 4 * math.sin(TAU * 3 * s)
        return proj(r * math.cos(a), H, r * math.sin(a))
    for which, (col, light, rim) in ((0, CRIMSON), (1, AZURE)):
        for j in range(14, 0, -1):         # ribbon trails
            x, y, z = spirit(t - j * 0.006, which)
            c = mix(col, (150, 60, 255), j / 16)
            if j <= 6:
                E.dot(x, y, z, c, 2)
            elif j <= 10:
                E(x, y, z, c)
            elif j <= 13:
                E(x, y, z, c, ALPHA_SOFT)
        for m in range(10):                # motes that follow each spirit, circling its path
            lag = 0.01 + 0.012 * m
            x0, y0, z0 = spirit(t - lag, which)
            b = TAU * (4 * t + m / 10 + which * 0.5)
            x, y = x0 + 3 * math.cos(b), y0 + 2 * math.sin(b)
            E(x, y, z0, light if m % 3 == 0 else col, ALPHA_SOLID if m < 6 else ALPHA_SOFT)
        x, y, z = spirit(t, which)
        E.dot(x, y, z + 0.05, col, 3, light=light, rim=rim, glow=light)
    for i in range(22):                    # blood drops from the crimson spirit
        p = frac(2 * t + rnd(i) + EPS)
        x0, y0, z0 = spirit(t - p / 2, 0)
        x, y = x0 + (rnd(i, 1) - 0.5) * 3, y0 + 2 + 20 * p * p
        if p < 0.75:
            E(x, y, z0 - 0.01, CRIMSON[0])
            E(x, y - 1, z0 - 0.01, CRIMSON[1] if p < 0.3 else CRIMSON[0])
        elif p < 0.95:
            E(x, y, z0 - 0.01, CRIMSON[2], ALPHA_SOFT)
    for i in range(24):                    # sparks that spiral off the azure spirit
        p = frac(3 * t + rnd(i, 2) + EPS)
        x0, y0, z0 = spirit(t - p / 3, 1)
        b = TAU * (rnd(i, 3) + 1.5 * p)
        d = 1.5 + 7 * p
        x, y = x0 + d * math.cos(b), y0 + d * math.sin(b) * 0.6 - 3 * p
        c = AZURE[1] if p < 0.25 else AZURE[0]
        E(x, y, z0 - 0.01, c, ALPHA_SOLID if p < 0.6 else ALPHA_SOFT)
    q = burst_q(t, 0.46, 0.26)             # once a loop they collide
    if q is not None:
        (ax, ay, az), (bx, by, bz) = spirit(0.5, 0), spirit(0.5, 1)
        ox, oy, oz = (ax + bx) / 2, (ay + by) / 2, max(az, bz)
        for j in range(26):
            b = TAU * j / 26 + 0.1
            d = 2 + (12 + 5 * rnd(j, 8)) * q
            c = (CRIMSON[0], AZURE[0], (190, 80, 255), (255, 255, 255))[j % 4]
            E(ox + d * math.cos(b), oy + d * math.sin(b) * 0.6 + 7 * q * q, oz + 1, c, ALPHA_SOLID if q < 0.5 else ALPHA_SOFT)
        if q < 0.3:
            E.twinkle(ox, oy, oz + 1.1, (200, 130, 255), arm=3)


# ---------------------------------------------------------------- 9. Ashen Rite Runes: runes that flip as they circle
GLYPHS = (['#...#', '##.##', '.###.', '..#..', '..#..'], ['#####', '..#..', '.###.', '..#..', '#####'],
          ['.###.', '#...#', '#.#.#', '#...#', '.###.'], ['#....', '###..', '..#..', '..###', '....#'])
EMBER = ((255, 230, 120), (255, 120, 30), (200, 40, 20), (120, 110, 110))


def fx_ashrune(t, E):
    front = ((255, 130, 30), (255, 225, 110), (150, 25, 10))
    back = ((175, 80, 255), (235, 190, 255), (70, 20, 130))
    for k in range(4):
        a = TAU * (t + k / 4)
        x, y, z = proj(17 * math.cos(a), 1 + 1.5 * math.sin(TAU * 2 * t + k), 17 * math.sin(a))
        w = math.cos(TAU * (2 * t + k / 4))
        body, light, rim = front if w >= 0 else back
        if abs(w) < 0.25:                  # edge on: a bright line
            for dy in range(-2, 3):
                E(x, y + dy, z + 0.02, (255, 250, 220) if dy else (255, 255, 255))
            for dy in (-3, 3):
                E(x, y + dy, z, light, ALPHA_SOFT)
            continue
        g = GLYPHS[k]
        stone = (46, 30, 40) if w >= 0 else (40, 24, 66)
        half = int(math.floor(3 * abs(w) + 0.5))
        for c in range(-half, half + 1):   # whole columns of the squeezed tablet: each samples its column of the glyph
            i2 = int(math.floor(c / abs(w) * (1 if w >= 0 else -1) + 0.5)) + 3     # 0..6 across the tablet, mirrored behind
            i2 = max(0, min(6, i2))
            for j in range(-3, 4):         # the tablet: a dark stone 7 x 7 with cut corners, its lower right edge darker
                if abs(c) == half and abs(j) == 3:
                    continue
                edge = c == half or j == 3
                E(x + c, y + j, z + 0.01, mix(stone, (10, 6, 12), 0.5) if edge else stone)
                gx = i2 - 1                # the glyph is 5 x 5 in the middle of the tablet
                if 0 <= gx <= 4 and -2 <= j <= 2 and g[j + 2][gx] == '#':
                    E(x + c, y + j, z + 0.02, light if j <= -1 else (body if j < 2 else rim))
        for dx, dy in ((-4 * abs(w), 0), (4 * abs(w), 0), (0, -4), (0, 4)):
            E(x + dx, y + dy, z, body, ALPHA_SOFT)
    for i in range(40):                    # embers of the Rite rising and turning to ash
        p = frac(2 * t + rnd(i) + EPS)
        a = TAU * rnd(i, 1) + TAU * (t - p / 2)
        x, y, z = proj(17 * math.cos(a) + 2 * math.sin(TAU * 2 * p + i), 1 + 17 * p, 17 * math.sin(a))
        c = EMBER[min(3, int(p * 4))]     # four steps: white-hot, ember, red, ash
        if p < 0.55:
            E.dot(x, y, z, c, 2 if (p < 0.12 and i % 3 == 0) else 1)
        elif p < 0.9:
            E(x, y, z, c, ALPHA_SOFT)
    q = burst_q(t, 0.6, 0.25)              # once a loop the sigil burns on the ground
    if q is not None:
        al = ALPHA_SOLID if q < 0.5 else ALPHA_SOFT
        for j in range(52):
            a = TAU * j / 52
            x, y, z = proj(14 * math.cos(a), -12, 14 * math.sin(a))
            E(x, y, z, EMBER[0] if j % 4 == 0 else EMBER[1], al)
        for j in range(6):
            a = TAU * (j / 6 + t)
            for r in range(7, 14):
                x, y, z = proj(r * math.cos(a), -12, r * math.sin(a))
                E(x, y, z, back[0] if r % 2 else EMBER[1], al)


# ---------------------------------------------------------------- 10. Galaxy Spiral: arms of stars streaming inwards
GALAXY = ((255, 245, 200), (255, 110, 220), (160, 90, 255), (70, 140, 255))


def gproj(X, H, Z):
    """the galaxy's disc is tipped more towards the viewer than the waist rings, so its spiral shows"""
    return CX + X, CY + 1 - H + Z * 0.55, Z


def fx_galaxy(t, E):
    proj = gproj
    for i in range(40):                    # nebula dust turning with the disc
        a = TAU * (rnd(i) - t)
        r = 9 + 13 * rnd(i, 1)
        x, y, z = proj(r * math.cos(a), 2 * math.sin(a + 1), r * math.sin(a))
        E(x, y, z - 0.01, (GALAXY[1], GALAXY[3], GALAXY[2])[i % 3], ALPHA_SOFT)
    for arm in range(3):                   # three arms, each star sliding in to the core as the disc turns
        for j in range(16):
            s = frac(j / 16 - t + EPS)
            r = 7 + 15 * s
            a = TAU * (arm / 3 + 0.6 * s - t)
            x, y, z = proj(r * math.cos(a), 2 * math.sin(a + 1), r * math.sin(a))
            c = ramp(GALAXY, s)
            al = ALPHA_SOFT if (s > 0.88 or s < 0.06) else ALPHA_SOLID
            if frac(3 * t + rnd(arm * 16 + j) + EPS) < 0.16 and al == ALPHA_SOLID:
                E.twinkle(x, y, z, c)
            elif s < 0.3 and al == ALPHA_SOLID:
                E.dot(x, y, z, c, 2, light=(255, 255, 255))
            else:
                E(x, y, z, c, al)
    for k in range(3):                     # three bright stars round the outside, the other way
        a = TAU * (t + k / 3)
        x, y, z = proj(23 * math.cos(a), 3 * math.sin(a), 20 * math.sin(a))
        E.dot(x, y, z + 0.05, (200, 240, 255), 3, light=(255, 255, 255), rim=(60, 90, 220), glow=(120, 200, 255))
    q = burst_q(t, 0.4, 0.3)               # once a loop a star goes supernova at the edge
    if q is not None:
        ox, oy, oz = proj(-16, 4, 8)
        arm = int(1 + 5 * (1 - abs(2 * q - 1)))
        E.twinkle(ox, oy, oz + 1, ramp(GALAXY, q), arm=arm)
        for j in range(14):
            b = TAU * j / 14
            d = 3 + 10 * q
            E(ox + d * math.cos(b), oy + d * math.sin(b) * 0.7, oz + 1, ramp(GALAXY, q + j % 2 * 0.2),
              ALPHA_SOLID if q < 0.5 else ALPHA_SOFT)


# ---------------------------------------------------------------- 11. Toxic Bubbles: bubbles rise from the feet and pop
TOXIC = ((100, 255, 60), (180, 60, 255), (220, 255, 40), (255, 40, 200))
RING2 = [(dx, dy) for dx in range(-2, 3) for dy in range(-2, 3) if 1.5 <= math.hypot(dx, dy) < 2.5]
RING3 = [(dx, dy) for dx in range(-3, 4) for dy in range(-3, 4) if 2.5 <= math.hypot(dx, dy) < 3.5]


def bubble(E, x, y, z, c, r):
    rim = mix(c, (20, 10, 40), 0.45)
    ring = RING3 if r >= 3 else RING2 if r == 2 else ((1, 0), (-1, 0), (0, 1), (0, -1))
    for dx, dy in ring:
        E(x + dx, y + dy, z, rim if dx + dy > 1 else c)
    if r >= 2:
        for dx in range(-r + 1, r):
            for dy in range(-r + 1, r):
                if math.hypot(dx, dy) < r - 0.5:
                    E(x + dx, y + dy, z - 0.005, c, ALPHA_SOFT)
        E(x - 1, y - 1, z + 0.005, (255, 255, 255))
    else:
        E(x, y, z, (255, 255, 255), ALPHA_SOFT)


def fx_toxic(t, E):
    for i in range(22):                    # mist on the ground turning round the feet
        a = TAU * (rnd(i) + t)
        r = 8 + 10 * rnd(i, 1)
        x, y, z = proj(r * math.cos(a), -12 + 2 * rnd(i, 2), r * math.sin(a))
        E(x, y, z, TOXIC[i % 2], ALPHA_SOFT)
    for i in range(16):                    # bubbles rise, grow and pop in a splash
        p = frac(t + i / 16 + 0.03 * rnd(i) + EPS)
        a = TAU * (rnd(i, 1) + 0.15 * p)
        Rb = 12 + 6 * rnd(i, 2)
        X = Rb * math.cos(a) + 1.5 * math.sin(TAU * 3 * p + i)
        x, y, z = proj(X, -12 + 28 * p, Rb * math.sin(a))
        c = mix(TOXIC[i % 4], TOXIC[(i + 1) % 4], 0.6 * p)   # the bubble's colour turns as it rises
        if p < 0.3:
            bubble(E, x, y, z, c, 1)
        elif p < 0.85:
            bubble(E, x, y, z, c, 2)
        else:
            q = (p - 0.85) / 0.15
            for j in range(6):
                b = TAU * j / 6 + i
                d = 2 + 4 * q
                E(x + d * math.cos(b), y + d * math.sin(b) + 3 * q * q, z, c, ALPHA_SOLID if q < 0.5 else ALPHA_SOFT)
    for i in range(24):                    # small droplets that spit up off the mist and fall back
        p = frac(2 * t + rnd(i, 3) + EPS)
        a = TAU * rnd(i, 4) + TAU * t
        r = 9 + 9 * rnd(i, 5)
        x, y, z = proj(r * math.cos(a), -11 + 14 * p - 14 * p * p, r * math.sin(a))
        E(x, y, z, TOXIC[(i + 2) % 4], ALPHA_SOLID if p < 0.6 else ALPHA_SOFT)
    t = frac(t)
    if t < 0.8:                            # once a loop a big bubble rises on the right and bursts
        p = t / 0.8
        x, y, z = proj(17 + 1.5 * math.sin(TAU * 2 * p), -12 + 30 * p, 4)
        bubble(E, x, y, z, TOXIC[1 if t < 0.4 else 3], 3)
    else:
        q = (t - 0.8) / 0.2
        ox, oy, oz = proj(17, 18, 4)
        for j in range(16):
            b = TAU * j / 16
            d = 3 + 10 * q
            E(ox + d * math.cos(b), oy + d * math.sin(b) * 0.7 + 12 * q * q, oz, TOXIC[j % 4],
              ALPHA_SOLID if q < 0.55 else ALPHA_SOFT)


# ---------------------------------------------------------------- 12. Gold Fountain: coins and gems juggled round the body
GOLD = ((255, 200, 40), (255, 250, 190), (150, 90, 10))
GEMS = (((255, 40, 80), (255, 190, 200), (120, 0, 30)), ((40, 230, 120), (200, 255, 220), (0, 100, 40)),
        ((60, 120, 255), (200, 220, 255), (10, 30, 130)))


def fx_coins(t, E):
    def hop(u, i, n, base):
        a = TAU * i / n + math.pi * u + base
        p = frac(u)
        return proj(16 * math.cos(a), -9 + 23 * 4 * p * (1 - p), 16 * math.sin(a)), p
    for i in range(6):                     # six coins on hops round the body, spinning
        u = 2 * t + i / 6 + EPS
        (x, y, z), p = hop(u, i, 6, 0.0)
        for m in (3, 2, 1):
            (tx, ty, tz), _ = hop(u - m * 0.03, i, 6, 0.0)
            E(tx, ty, tz, GOLD[1] if m == 1 else GOLD[0], ALPHA_SOFT)
        w = abs(math.cos(TAU * 3 * u))
        if w > 0.6:
            E.dot(x, y, z + 0.02, GOLD[0], 4, light=GOLD[1], rim=GOLD[2])
            E(x, y, z + 0.03, GOLD[2])    # the stamp of the coin
        elif w > 0.25:
            for dy in range(-2, 3):
                E(x, y + dy, z + 0.02, GOLD[0] if abs(dy) < 2 else GOLD[2])
                if abs(dy) < 2:
                    E(x + 1, y + dy, z + 0.02, GOLD[2] if dy > 0 else GOLD[1])
        else:
            for dy in range(-2, 3):
                E(x, y + dy, z + 0.02, GOLD[1])
        if p < 0.12:                       # the glint where it leaves the ground
            (lx, ly, lz), _ = hop(u - p, i, 6, 0.0)
            for dx, dy in ((2, 0), (-2, 0), (0, -1)):
                E(lx + dx, ly + dy, lz, GOLD[1])
    for g in range(3):                     # three gems on the other hops
        u = 2 * t + g / 3 + 0.08 + EPS
        (x, y, z), p = hop(u, g, 3, 1.0)
        col, light, rim = GEMS[g]
        for m in (2, 1):
            (tx, ty, tz), _ = hop(u - m * 0.03, g, 3, 1.0)
            E(tx, ty, tz, col, ALPHA_SOFT)
        E.dot(x, y, z + 0.02, col, 3, light=light, rim=rim)
    for i in range(24):                    # glitter hanging in the air
        p = frac(3 * t + rnd(i) + EPS)
        a = TAU * (rnd(i, 1) + t)
        r = 10 + 10 * rnd(i, 2)
        x, y, z = proj(r * math.cos(a), -8 + 22 * rnd(i, 3) - 4 * p, r * math.sin(a))
        c = (GOLD[1], GOLD[0], GEMS[i % 3][0])[i % 3]
        if p < 0.12:
            E.twinkle(x, y, z, c)
        elif p < 0.45:
            E(x, y, z, c)
        elif p < 0.7:
            E(x, y, z, c, ALPHA_SOFT)
    q = burst_q(t, 0.2, 0.32)              # once a loop the jackpot: a fountain of glints in front
    if q is not None:
        ox, oy, oz = proj(0, -10, 15)
        for j in range(24):
            vx = (rnd(j, 6) - 0.5) * 30
            vy = -26 - 10 * rnd(j, 7)
            x, y = ox + vx * q, oy + vy * q + 44 * q * q
            c = (GOLD[0], GOLD[1], GEMS[j % 3][0], (255, 255, 255))[j % 4]
            if j % 5 == 0 and q < 0.5:
                E.twinkle(x, y, oz + 1, c)
            else:
                E(x, y, oz + 1, c, ALPHA_SOLID if q < 0.6 else ALPHA_SOFT)


# ---------------------------------------------------------------- 13. The Ten Pages: the torn ledger of Cinderhold (O1119)
PAGE = ((255, 246, 214), (236, 214, 164), (176, 138, 88), (92, 58, 34))      # lit paper, paper, its shade, the burnt rim
INK = (70, 44, 52)


def fx_ledger(t, E):
    """ten torn pages in two rings turning against each other, their corners burning, ash rising; once a loop the lost ink
    lights up gold and the city's fire runs round the ground"""
    lit = burst_q(t, 0.5, 0.375)
    for k in range(10):
        low = k < 5                        # five pages low and wide, five higher and closer, turning the other way
        turn = (t + (k % 5) / 5) if low else (-t + (k % 5) / 5 + 0.1)
        r = 19 if low else 14
        a = TAU * turn
        x, y, z = proj(r * math.cos(a), (-7 if low else 9) + 1.6 * math.sin(TAU * 2 * t + k * 1.3), r * math.sin(a))
        w = math.cos(TAU * (t + k * 0.17))         # the page flutters: edge on to full face and back
        half = max(0, int(math.floor(2 * abs(w) + 0.5)))
        lean = 1 if math.sin(TAU * (t + k * 0.17)) > 0 else -1
        far = z < 0
        for j in range(-3, 4):
            sx = lean if j <= -2 else 0            # the top curls over
            for c in range(-half, half + 1):
                if k % 3 == 0 and j == 3 and c == half and half:
                    continue                       # a corner is gone
                rim = j == 3 or c == half and half > 0
                col = PAGE[3] if rim and j >= 2 else PAGE[2] if rim or far else PAGE[0] if j == -3 or c == -half else PAGE[1]
                E(x + c + sx, y + j, z + 0.01, col)
            if half and j in (-1, 1):              # two lines of writing; gold while the ledger remembers
                gold = lit is not None and lit < 0.8
                for c in range(-half + 1, half):
                    E(x + c + sx, y + j, z + 0.02, (255, 196, 60) if gold else INK)
        if lit is not None and lit < 0.8:          # a soft gold rim on the lit pages
            for j in range(-3, 4):
                for e in (-half - 1, half + 1):
                    E(x + e, y + j, z - 0.01, (255, 176, 50), ALPHA_SOFT)
        f = int(math.floor(frac(3 * t + k * 0.3 + EPS) * 4))   # the burning corner
        E(x + half, y + 3, z + 0.03, EMBER[min(1, f % 2)])
        E(x + half, y + 2 - f % 2, z + 0.03, EMBER[1])
        E(x + half + 1, y + 3, z, EMBER[2], ALPHA_SOFT)
    for i in range(34):                            # ash and embers off the pages, rising
        p = frac(2 * t + rnd(i) + EPS)
        a = TAU * rnd(i, 1) + TAU * (t + p / 4)
        r = 18 - 5 * p
        x, y, z = proj(r * math.cos(a), -8 + 26 * p, r * math.sin(a))
        c = EMBER[min(3, int(p * 4))]
        if p < 0.5:
            E.dot(x, y, z, c, 2 if (p < 0.12 and i % 4 == 0) else 1)
        elif p < 0.85:
            E(x, y, z, PAGE[2] if i % 3 == 0 else c, ALPHA_SOFT)
    if lit is not None:                            # the first fire of the city, round the ground
        for j in range(60):
            if j / 60 > lit * 2:
                continue
            a = TAU * (j / 60 + 0.25)
            x, y, z = proj(16 * math.cos(a), -13, 16 * math.sin(a))
            E(x, y, z, EMBER[0] if j % 3 == 0 else (255, 176, 50), ALPHA_SOLID if lit < 0.75 else ALPHA_SOFT)
            if j % 5 == 0 and lit < 0.75:
                E(x, y - 1, z, EMBER[1])
                E(x, y - 2, z, EMBER[1], ALPHA_SOFT)


FX = {'prism': fx_prism, 'neon': fx_neon, 'halo': fx_halo, 'aurora': fx_aurora, 'moon': fx_moon, 'comet': fx_comet,
      'candy': fx_candy, 'twin': fx_twin, 'ashrune': fx_ashrune, 'galaxy': fx_galaxy, 'toxic': fx_toxic, 'coins': fx_coins,
      'ledger': fx_ledger}


def fx_frame(art, t):
    E = Emit()
    FX[art](t + EPS, E)
    return paint(E)


def draw(art):
    """-> (back, front) arrays of FRAMES frames"""
    shape, count, _, cols = DESIGNS[art]
    back, front = blank(FRAMES), blank(FRAMES)
    if shape == 'fx':
        for f in range(FRAMES):
            back[f], front[f] = fx_frame(art, f / FRAMES)
        return back, front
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
    if shape == 'fx':
        # a loop of the particle designs is t 0..1: one step past the last frame is t = 1, drawn without wrapping it
        b, fr = fx_frame(art, u_shift)
        m = fr[..., 3] > 0
        b[m] = fr[m]
        return b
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


def names():
    """art key -> store name, read from the server's cosmetics_config.lua (labels of the preview only)"""
    path = os.path.join(HERE, '..', '..', 'server', 'data', 'scripts', 'chaos', 'cosmetics_config.lua')
    out = {}
    try:
        import re
        text = open(path, encoding='utf-8').read()
        for art, name in re.findall(r'kind = "orbit"[^\n]*art = "(\w+)",\s*\n[^\n]*name = "([^"]+)"', text):
            out[art] = name
    except OSError:
        pass
    return out


def scene(body, floor, back, front):
    """a 96 x 96 picture: 3 x 3 floor tiles, the character on the middle one, the orbit's two halves round it"""
    img = Image.new('RGBA', (96, 96), (0, 0, 0, 255))
    for ty in range(3):
        for tx in range(3):
            img.alpha_composite(floor, (tx * 32, ty * 32))
    # the frame's middle is the tile centre (48, 48); outfits are drawn up and to the left of their tile by 8 px
    img.alpha_composite(Image.fromarray(back, 'RGBA'), (16, 16))
    bw, bh = body.size
    img.alpha_composite(body, (64 - bw - 8, 64 - bh - 8))
    img.alpha_composite(Image.fromarray(front, 'RGBA'), (16, 16))
    return img


def preview_inputs(dat_path, spr_path):
    body = pair_sprites(dat_path, spr_path)[0] if dat_path and spr_path else stand_in()
    # a dark stone floor of flags 16 px wide (the colours read as they would in a crypt)
    f = np.zeros((32, 32, 4), np.uint8)
    f[..., :3] = (36, 32, 34)
    f[..., 3] = 255
    f[::16, :, :3] = (24, 21, 23)
    f[:, ::16, :3] = (24, 21, 23)
    f[8:16:7, 4:12, :3] = (42, 38, 40)
    return body, Image.fromarray(f, 'RGBA')


def font(size):
    from PIL import ImageFont
    for path in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def preview(path, dat_path=None, spr_path=None):
    """every design in a grid: each cell the orbit's area at 3x, the whole scene at 1x beside it, the store name under it"""
    if not shutil.which('ffmpeg'):
        print('gen_orbit_art --preview: ffmpeg not found')
        return 1
    from PIL import ImageDraw
    body, floor = preview_inputs(dat_path, spr_path)
    label = names()
    cols = 4
    rows = (len(ORDER) + cols - 1) // cols
    cw, ch = 240 + 8 + 96 + 12, 240 + 30
    W, H = cols * cw + 12, rows * ch + 12
    W, H = W + W % 2, H + H % 2
    strips = {a: draw(a) for a in ORDER}
    fnt = font(17)
    step, total_ms = 40, 8000
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
           '-framerate', str(1000 // step), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-pix_fmt', 'yuv420p',
           '-crf', '24', '-movflags', '+faststart', path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for t in range(0, total_ms, step):
        frame = Image.new('RGB', (W, H), (10, 9, 12))
        d = ImageDraw.Draw(frame)
        for i, art in enumerate(ORDER):
            ox, oy = 12 + (i % cols) * cw, 12 + (i // cols) * ch
            back, front = strips[art]
            fi = (t // DESIGNS[art][2]) % FRAMES
            img = scene(body, floor, back[fi], front[fi])
            frame.paste(img.crop((8, 8, 88, 88)).resize((240, 240), Image.NEAREST).convert('RGB'), (ox, oy))
            frame.paste(img.convert('RGB'), (ox + 248, oy + 72))
            d.text((ox + 248, oy + 52), '1x', fill=(150, 150, 160), font=font(14))
            d.text((ox + 4, oy + 4), '3x', fill=(150, 150, 160), font=font(14))
            d.text((ox, oy + 244), '%s  (%s)' % (label.get(art, art), art), fill=(235, 230, 220), font=fnt)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        return 1
    print('gen_orbit_art --preview: wrote %s (%d bytes)' % (path, os.path.getsize(path)))
    return 0


def sheet(path, dat_path=None, spr_path=None, every=2, scale=2):
    """a contact sheet: one row a design, every `every`-th frame of its loop at `scale` x, the name at the left"""
    from PIL import ImageDraw
    body, floor = preview_inputs(dat_path, spr_path)
    label = names()
    n = FRAMES // every
    side = 96 * scale
    lw = 190
    W, H = lw + n * (side + 4), len(ORDER) * (side + 6) + 6
    out = Image.new('RGB', (W, H), (10, 9, 12))
    d = ImageDraw.Draw(out)
    fnt = font(15)
    for r, art in enumerate(ORDER):
        back, front = draw(art)
        y = 6 + r * (side + 6)
        d.text((8, y + side // 2 - 18), label.get(art, art), fill=(235, 230, 220), font=fnt)
        d.text((8, y + side // 2 + 2), '%s, %d ms' % (art, DESIGNS[art][2]), fill=(150, 150, 160), font=fnt)
        for k in range(n):
            img = scene(body, floor, back[k * every], front[k * every])
            out.paste(img.resize((side, side), Image.NEAREST).convert('RGB'), (lw + k * (side + 4), y))
    out.save(path, optimize=True)
    print('gen_orbit_art --sheet: wrote %s' % path)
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
    if '--sheet' in argv:
        arg = lambda k: argv[argv.index(k) + 1] if k in argv else None  # noqa: E731
        return sheet(arg('--sheet'), arg('--dat'), arg('--spr'))
    os.makedirs(OUT, exist_ok=True)
    for name, arr in made.items():
        Image.fromarray(arr, 'RGBA').save(os.path.join(OUT, name), optimize=True)
    print('gen_orbit_art: wrote %d pictures to %s' % (len(made), os.path.normpath(OUT)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
