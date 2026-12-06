#!/usr/bin/env python3
"""Art of the quest guide wisp (client/MANIFEST.md "game_questguide", O890), drawn here from plain geometry: no source
image, nothing third-party. The style rules of docs/SPRITE_STYLE.md and docs/SPRITE_CRAFT.md (O887): hard alpha (0, 144 for
the glow ring only, 255), 100 ms phases, light from the top left, a short ramp that turns hue (light warm, shadow red),
a selective dark rim on the bottom right only, clusters rather than noise.

  wisp.png          8 phases of 24 x 24 side by side (192 x 24): an ember spirit, a flame body with a swaying tip, two
                    dark eyes that blink once a loop, two sparks that rise and fade; the module plays a phase per 100 ms
  arrow_<dir>.png   16 x 16 edge arrows for the eight compass directions (n ne e se s sw w nw)
  floor_up.png      9 x 9 gold triangles: the target is a floor up / down
  floor_down.png

Usage: python3 -I client/tools/gen_questguide_art.py [--check]   (Pillow; writes into overlay/data/images/chaos/questguide/)
  --check: the committed pictures have the pixels the generator draws (exit 1 when not); nothing is written.
"""
import math
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'overlay', 'data', 'images', 'chaos', 'questguide')

FRAMES = 8          # questguide_core.lua C.FRAMES
SIZE = 24           # C.WISP
ARROW = 16          # C.ARROW
GLOW = 144          # the one soft alpha level

# the ramp, light to shadow: warm white -> gold -> orange -> ember red; rim and eyes a dark red-brown
CORE = (255, 244, 186)
INNER = (255, 200, 72)
MID = (238, 122, 30)
EDGE = (176, 50, 26)
RIM = (74, 20, 16)
EYE = (52, 12, 8)
GLOW_COL = (240, 120, 30)
SPARK = (255, 214, 96)
GOLD = (246, 207, 114)
GOLD_DARK = (120, 78, 24)


def wisp_inside(x, y, phase):
    """the flame body: a round belly at (12, 15) radius 5.5 and a tip up to y 3 that sways with the phase"""
    cx, cy, r, tip = 12.0, 15.0, 5.5, 3.0
    if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
        return True
    if tip <= y <= cy:
        k = (y - tip) / (cy - tip)            # 0 at the tip, 1 at the belly's middle
        sway = 1.6 * math.sin(phase * 2 * math.pi / FRAMES) * (1 - k)
        half = r * (k ** 1.4)
        return abs(x - (cx + sway)) <= half
    return False


def draw_wisp(phase):
    img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    px = img.load()
    body = {(x, y) for y in range(SIZE) for x in range(SIZE) if wisp_inside(x + 0.5, y + 0.5, phase)}
    lx, ly = 10.5, 12.5                       # the light sits top left of the belly's middle
    for (x, y) in body:
        d = math.hypot(x + 0.5 - lx, y + 0.5 - ly) / 7.5
        col = CORE if d < 0.32 else INNER if d < 0.58 else MID if d < 0.85 else EDGE
        # selective rim: an outside neighbour to the right or below, on the shadow side only
        if ((x + 1, y) not in body or (x, y + 1) not in body) and (x + y) > 24:
            col = RIM
        px[x, y] = col + (255,)
    # the glow ring: one pixel round the body at the soft level
    for y in range(SIZE):
        for x in range(SIZE):
            if (x, y) in body:
                continue
            if any((x + dx, y + dy) in body for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = GLOW_COL + (GLOW,)
    # eyes, closed (one row lower, one pixel) on phase 5
    for ex in (10, 14):
        if phase == 5:
            px[ex, 16] = EYE + (255,)
        else:
            px[ex, 15] = EYE + (255,)
            px[ex, 16] = EYE + (255,)
    # two sparks rising from the belly, the top two steps at the soft level
    for i, sx in enumerate((6, 18)):
        step = (phase + i * 4) % FRAMES
        sy = 21 - step * 2
        if 0 <= sy < SIZE:
            a = GLOW if step >= FRAMES - 2 else 255
            if px[sx, sy][3] == 0:
                px[sx, sy] = SPARK + (a,)
    return img


def wisp_strip():
    strip = Image.new('RGBA', (SIZE * FRAMES, SIZE), (0, 0, 0, 0))
    for p in range(FRAMES):
        strip.alpha_composite(draw_wisp(p), (p * SIZE, 0))
    return strip


DIRS = {'n': (0, -1), 'ne': (1, -1), 'e': (1, 0), 'se': (1, 1), 's': (0, 1), 'sw': (-1, 1), 'w': (-1, 0), 'nw': (-1, -1)}


def inside_poly(pt, poly):
    x, y = pt
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def draw_arrow(name):
    ux, uy = DIRS[name]
    n = math.hypot(ux, uy)
    ux, uy = ux / n, uy / n
    vx, vy = -uy, ux
    c = (ARROW / 2, ARROW / 2)
    tip = (c[0] + 7 * ux, c[1] + 7 * uy)
    left = (c[0] - 5 * ux + 6 * vx, c[1] - 5 * uy + 6 * vy)
    notch = (c[0] - 1.5 * ux, c[1] - 1.5 * uy)
    right = (c[0] - 5 * ux - 6 * vx, c[1] - 5 * uy - 6 * vy)
    poly = [tip, left, notch, right]
    img = Image.new('RGBA', (ARROW, ARROW), (0, 0, 0, 0))
    px = img.load()
    cells = {(x, y) for y in range(ARROW) for x in range(ARROW) if inside_poly((x + 0.5, y + 0.5), poly)}
    for (x, y) in cells:
        # light from the top left: the share of the cell toward it picks the band
        lit = ((c[0] - (x + 0.5)) + (c[1] - (y + 0.5))) / ARROW
        col = INNER if lit > 0.12 else MID if lit > -0.12 else EDGE
        edge_out = [(x + dx, y + dy) not in cells for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1))]
        if edge_out[0] or edge_out[1]:
            col = RIM if (x + y) >= ARROW - 1 else col
        px[x, y] = col + (255,)
    for y in range(ARROW):
        for x in range(ARROW):
            if (x, y) not in cells and any((x + dx, y + dy) in cells for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = GLOW_COL + (GLOW,)
    return img


def draw_floor(up):
    img = Image.new('RGBA', (9, 9), (0, 0, 0, 0))
    px = img.load()
    for row in range(5):
        y = (2 + row) if up else (6 - row)
        for x in range(4 - row, 5 + row):
            dark = x == 4 + row or row == 4
            px[x, y] = (GOLD_DARK if dark else GOLD) + (255,)
    return img


def pictures():
    out = {'wisp.png': wisp_strip(), 'floor_up.png': draw_floor(True), 'floor_down.png': draw_floor(False)}
    for name in DIRS:
        out['arrow_%s.png' % name] = draw_arrow(name)
    return out


def check_alpha(img):
    return set(img.tobytes()[3::4]) <= {0, GLOW, 255}


def main(argv):
    made = pictures()
    bad = [name for name, img in made.items() if not check_alpha(img)]
    if bad:
        print('gen_questguide_art: soft alpha in', bad)
        return 1
    if '--check' in argv:
        problems = []
        for name, img in sorted(made.items()):
            path = os.path.join(OUT, name)
            if not os.path.exists(path):
                problems.append('missing ' + name)
                continue
            have = Image.open(path).convert('RGBA')
            if have.size != img.size or have.tobytes() != img.tobytes():
                problems.append('stale ' + name)
        for p in problems:
            print('gen_questguide_art --check:', p)
        if problems:
            return 1
        print('gen_questguide_art --check: %d images up to date' % len(made))
        return 0
    os.makedirs(OUT, exist_ok=True)
    for name, img in sorted(made.items()):
        img.save(os.path.join(OUT, name))
    print('gen_questguide_art: wrote %d images to %s' % (len(made), OUT))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
