#!/usr/bin/env python3
"""Art of the Realm War particle layer (O864, client/MANIFEST.md "Realm War (O864)", docs/GUERRA_DOS_REINOS.md section 6):
six seamless 256 x 256 tiles drawn here from plain geometry (no source picture, nothing third-party). The module game_realmwar
scrolls each tile as a repeated image over the game window while the player stands in a Frontier zone, the same way
game_chaosweather draws its ambient specks: a few textured rectangles, no particle system, no engine change.

  ember_far / ember_near / ember_dense        Hell leans the zone: hot sparks with a glow ring and a short tail (they rise)
  feather_far / feather_near / feather_dense  Heaven leans the zone: small pale feathers and gold light flecks (they fall)

Every pixel is alpha 0, 144 or 255 (the body 255, the glow 144) from a short palette per side, so the specks read as pixel
art at 1x and never as a smooth blur. A tier of the bar shows one more layer (realmwarlogic.lua TIER_AT); the layers are
never faded to a half opacity. COUNTS is the cap of the effect: realmwarlogic.lua L.ART names the same numbers and its test
reads them here. Positions come from a fixed pseudo random sequence, keep a minimum distance and wrap around the tile edges,
so the tile repeats with no seam.

Usage: python3 -I client/tools/gen_realmwar_art.py [--check]   (Pillow; writes overlay/modules/game_realmwar/images/)
  --check: the committed pictures have the pixels the generator draws (exit 1 when not); nothing is written.
"""
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'overlay', 'modules', 'game_realmwar', 'images')
SIZE = 256           # realmwarlogic.lua L.TILE
ALPHAS = (0, 144, 255)

# name, kind, specks per tile, size (1 small, 2 large), min distance between specks
LAYERS = [
    ('ember_far', 'ember', 10, 1, 56),
    ('ember_near', 'ember', 6, 2, 72),
    ('ember_dense', 'ember', 8, 1, 60),
    ('feather_far', 'feather', 6, 1, 70),
    ('feather_near', 'feather', 4, 2, 84),
    ('feather_dense', 'feather', 6, 1, 70),
]
COUNTS = {name: count for name, _kind, count, _size, _dist in LAYERS}

# short palettes: body (alpha 255) and glow (alpha 144)
EMBER_CORE = (255, 232, 150)
EMBER_BODY = (255, 150, 52)
EMBER_GLOW = (232, 84, 30)
EMBER_TAIL = (176, 52, 26)
FEATHER_QUILL = (236, 226, 196)
FEATHER_VANE = (250, 246, 232)
FEATHER_TIP = (214, 186, 110)
LIGHT_CORE = (255, 236, 150)
LIGHT_GLOW = (242, 200, 90)


class Lcg:
    def __init__(self, seed):
        self.state = seed & 0xFFFFFFFF

    def next(self, n):
        self.state = (self.state * 1664525 + 1013904223) & 0xFFFFFFFF
        return (self.state >> 8) % n


def put(px, x, y, color, alpha):
    x, y = x % SIZE, y % SIZE
    if alpha > px[x, y][3]:
        px[x, y] = (color[0], color[1], color[2], alpha)


def spots(rng, count, min_dist):
    heads, guard = [], 0
    while len(heads) < count and guard < 20000:
        guard += 1
        x, y = rng.next(SIZE), rng.next(SIZE)
        ok = True
        for hx, hy in heads:
            dx, dy = abs(x - hx), abs(y - hy)
            dx, dy = min(dx, SIZE - dx), min(dy, SIZE - dy)
            if dx * dx + dy * dy < min_dist * min_dist:
                ok = False
                break
        if ok:
            heads.append((x, y))
    return heads


def ember(px, rng, x, y, size):
    # core (size x size) hot white-yellow, an orange body ring, a red glow ring at 144, a tail under it (the spark rises)
    for dy in range(size):
        for dx in range(size):
            put(px, x + dx, y + dy, EMBER_CORE, 255)
    for dy in range(-1, size + 1):
        for dx in range(-1, size + 1):
            edge = dx in (-1, size) or dy in (-1, size)
            corner = dx in (-1, size) and dy in (-1, size)
            if edge and not corner:
                put(px, x + dx, y + dy, EMBER_BODY if size > 1 else EMBER_GLOW, 255 if size > 1 else 144)
    if size > 1:
        for dy in range(-2, size + 2):
            for dx in range(-2, size + 2):
                ring = dx in (-2, size + 1) or dy in (-2, size + 1)
                corner = dx in (-2, size + 1) and dy in (-2, size + 1)
                if ring and not corner:
                    put(px, x + dx, y + dy, EMBER_GLOW, 144)
    tail = 2 + rng.next(3) + size
    lean = rng.next(3) - 1
    for i in range(1, tail + 1):
        tx = x + (size - 1) // 2 + (lean if i > tail // 2 else 0)
        put(px, tx, y + size + i, EMBER_TAIL, 144)


def feather(px, rng, x, y, size):
    # a pale feather: a quill of 5-8 px leaning one way, vanes at 144 on both sides, a gold tip
    length = 5 + rng.next(2) + 2 * (size - 1)
    lean = 1 if rng.next(2) else -1
    for i in range(length):
        qx = x + (i * lean) // 3
        qy = y + i
        put(px, qx, qy, FEATHER_QUILL, 255)
        if 0 < i < length - 1:
            put(px, qx - 1, qy, FEATHER_VANE, 144)
            put(px, qx + 1, qy, FEATHER_VANE, 144)
            if size > 1 and 1 < i < length - 2:
                put(px, qx - 2, qy + 1, FEATHER_VANE, 144)
                put(px, qx + 2, qy + 1, FEATHER_VANE, 144)
    put(px, x, y - 1, FEATHER_TIP, 255)


def light(px, x, y, size):
    # a gold light fleck: a body pixel (or 2 x 2) with a plus of glow
    for dy in range(size):
        for dx in range(size):
            put(px, x + dx, y + dy, LIGHT_CORE, 255)
    for dx, dy in ((-1, 0), (size, 0), (0, -1), (0, size)):
        put(px, x + dx, y + dy, LIGHT_GLOW, 144)
        if size > 1:
            put(px, x + dx + (1 if dy else 0), y + dy + (1 if dx else 0), LIGHT_GLOW, 144)


def draw(kind, count, size, min_dist, seed):
    rng = Lcg(seed)
    img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    px = img.load()
    for i, (x, y) in enumerate(spots(rng, count, min_dist)):
        if kind == 'ember':
            ember(px, rng, x, y, size)
        elif i % 3 == 2:
            light(px, x, y, size)
        else:
            feather(px, rng, x, y, size)
    return img


def images():
    return {name: draw(kind, count, size, dist, 8640 + 53 * i)
            for i, (name, kind, count, size, dist) in enumerate(LAYERS)}


def problems(made):
    """the house rules of the art: size, alpha levels only, the speck count reached"""
    out = []
    for name, img in made.items():
        if img.size != (SIZE, SIZE):
            out.append('%s: size %s' % (name, img.size))
        alphas = set(img.getchannel('A').tobytes())
        if not alphas <= set(ALPHAS):
            out.append('%s: alpha levels %s (only %s)' % (name, sorted(alphas - set(ALPHAS)), ALPHAS))
    return out


def main(argv):
    made = images()
    bad = problems(made)
    if '--check' in argv:
        for name, img in made.items():
            path = os.path.join(OUT, name + '.png')
            if not os.path.isfile(path):
                bad.append(name + ': missing')
                continue
            have = Image.open(path).convert('RGBA')
            if have.size != img.size or have.tobytes() != img.tobytes():
                bad.append(name + ': differs from the generator')
        for b in bad:
            print('gen_realmwar_art --check:', b)
        if bad:
            return 1
        print('gen_realmwar_art --check: %d images up to date' % len(made))
        return 0
    if bad:
        for b in bad:
            print('gen_realmwar_art:', b)
        return 1
    os.makedirs(OUT, exist_ok=True)
    for name, img in made.items():
        img.save(os.path.join(OUT, name + '.png'), optimize=True)
        print('wrote', name + '.png')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
