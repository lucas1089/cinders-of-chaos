#!/usr/bin/env python3
"""Art of the ambient particles (client/MANIFEST.md "Ambient particles (O226)"): six seamless 512 x 512 tiles of sparse
specks, drawn here from plain geometry (no source images, nothing third-party). The module game_chaosweather scrolls each
tile slowly across the game window as a repeated image (one widget per layer), so the particles are a few textured
rectangles the engine already batches, with no particle system, no per-speck Lua and no engine change.

  ember_far.png  / ember_near.png   warm orange sparks with a bright core and a short faint trail (hot, burnt land)
  mote_far.png   / mote_near.png    pale green-yellow soft glows (fireflies and motes in forest and swamp)
  dust_far.png   / dust_near.png    faint warm grey specks (caves)

Map atmosphere (O895, game_visualfx atmos_logic.lua particles; chaosambient_logic.lua ATMOS_LAYERS), eight more tiles:
  firefly_far.png / firefly_near.png  warm yellow-green glows with a bright core that twinkle (jungle, swamp)
  snow_far.png   / snow_near.png    white flakes, each with a dark blue-grey shadow one or two pixels down and right, so the
                                    snow reads over white ground (review 2026-12-06)
  pale_far.png   / pale_near.png    pale grey-green motes (crypt, sky, and a few in every dark biome)
  gold_far.png   / gold_near.png    warm gold motes (heaven)
Their counts are the prototype's per view times the dark rule's partsKeep, spread over the about 3.7 tiles a game window
covers (chaosambient_logic.lua names the same numbers in ATMOS_ART). The new layers come after the first six, so the seeds
and the pixels of the first six do not move.

O456: the ember and dust specks were 1 to 3 pixels at 0.2 to 0.5 alpha and could not be seen on grass; they are now a bright round
core with a glow of 4 and 6 px (embers) and soft pale discs of 3.6 and 5.4 px radius (dust), at the same counts.
Owner 2026-11-26 ("4 aumenta"; a client showed about 20 dust pixels in a 340 x 210 px cave view): 2.5x the specks and 1.6x the
radius of every layer, the minimum distance / 1.58 so they still spread evenly. The cost does not move: the specks are pixels
of the same six tiles, drawn by the same two rectangles per tile.
The count of specks per tile is the cap of the effect: COUNTS below (ember 30 + 12, mote 22 + 10, dust 40 + 15 per tile, so a
kind shows at most 42 / 32 / 55 specks for each 512 x 512 pixels of the game window). chaosambient_logic.lua L.ART names the
same numbers and its test compares them with this file. Positions come from a fixed pseudo random sequence, keep a minimum
distance from each other and wrap around the tile edges, so the tile repeats with no seam.

Usage: python3 client/tools/gen_ambient_art.py [--check]   (Pillow; writes into overlay/modules/game_chaosweather/images/)
  --check: the committed pictures have the pixels the generator draws (exit 1 when not); nothing is written.
"""
import math
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'overlay', 'modules', 'game_chaosweather', 'images')
SIZE = 512         # chaosambient_logic.lua L.TILE is the same number
# name, kind, specks per tile, radius in pixels (the glow reaches this far), peak alpha range, colour, min distance
LAYERS = [
    ('ember_far', 'ember', 30, 6.7, (185, 235), (255, 140, 50), 44),
    ('ember_near', 'ember', 12, 10.2, (215, 255), (255, 170, 70), 70),
    ('mote_far', 'mote', 22, 6.7, (95, 140), (190, 235, 120), 50),
    ('mote_near', 'mote', 10, 11.2, (130, 185), (210, 245, 140), 76),
    ('dust_far', 'dust', 40, 5.8, (120, 170), (238, 226, 202), 38),
    ('dust_near', 'dust', 15, 8.6, (150, 205), (245, 234, 210), 63),
    ('firefly_far', 'firefly', 5, 6.4, (170, 220), (226, 240, 120), 120),
    ('firefly_near', 'firefly', 3, 9.6, (200, 250), (236, 248, 140), 160),
    ('snow_far', 'snow', 18, 2.6, (200, 240), (244, 248, 255), 70),
    ('snow_near', 'snow', 10, 3.8, (225, 255), (250, 252, 255), 96),
    ('pale_far', 'mote', 7, 5.2, (90, 130), (199, 214, 168), 110),
    ('pale_near', 'mote', 4, 7.8, (120, 165), (210, 224, 182), 150),
    ('gold_far', 'mote', 7, 5.2, (110, 150), (255, 214, 120), 110),
    ('gold_near', 'mote', 4, 7.8, (140, 185), (255, 224, 140), 150),
]
SNOW_SHADOW = (22, 28, 40)   # the shadow under a flake: dark blue-grey, so a flake reads on snow and on ice
COUNTS = {name: count for name, _kind, count, _r, _a, _c, _d in LAYERS}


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


def draw(kind, count, radius, alpha, color, min_dist, seed):
    rng = Lcg(seed)
    heads = []
    guard = 0
    while len(heads) < count and guard < 10000:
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
    img = Image.new('RGBA', (SIZE, SIZE), (color[0], color[1], color[2], 0))
    px = img.load()
    reach = int(math.ceil(radius)) + 1
    for hx, hy in heads:
        peak = alpha[0] + rng.next(alpha[1] - alpha[0] + 1)
        if kind == 'snow':
            # the shadow first, one pixel down and right far, two near; the flake drawn after covers it where it is brighter
            off = 1 if radius < 3 else 2
            for dy in range(-reach, reach + 1):
                for dx in range(-reach, reach + 1):
                    d = math.hypot(dx, dy)
                    if d <= radius:
                        a = int(200 * (1.0 - d / (radius + 0.5)) + 0.5)
                        if a > 0:
                            put(px, hx + dx + off, hy + dy + off, SNOW_SHADOW, a)
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                d = math.hypot(dx, dy)
                if d > radius:
                    continue
                # a soft round speck: full in the middle, falling to nothing at the radius (squared falloff)
                if kind == 'snow':
                    # a flake: a nearly solid disc with a soft rim
                    a = int(peak * min(1.0, 1.6 * (1.0 - d / (radius + 0.5))) + 0.5)
                    if a > 0:
                        x, y = (hx + dx) % SIZE, (hy + dy) % SIZE
                        old = px[x, y]
                        if old[3] == 0 or old[:3] == SNOW_SHADOW or a > old[3]:
                            px[x, y] = (color[0], color[1], color[2], max(a, old[3]) if old[:3] == SNOW_SHADOW else a)
                    continue
                a = int(peak * (1.0 - d / radius) ** 1.5 + 0.5) if kind != 'dust' else int(peak * (1.0 - d / (radius + 0.5)) + 0.5)
                if a > 0:
                    put(px, hx + dx, hy + dy, color, a)
        if kind == 'firefly':
            # a bright pale core of one pixel far, a disc of radius 1 near: the light of the firefly in its glow
            core = 0 if radius < 8 else 1
            for dy in range(-core, core + 1):
                for dx in range(-core, core + 1):
                    if math.hypot(dx, dy) <= core + 0.3:
                        put(px, hx + dx, hy + dy, (250, 255, 205), 255)
        if kind == 'ember':
            # a bright round core (a disc of radius 1 far, 2 near) and a three to six pixel tail under it (the spark rises, the
            # tail trails below; O456: the specks were 1 to 3 pixels and nearly invisible on grass, so core, glow and tail grew)
            core = max(1, int(radius / 3.0))
            for dy in range(-core, core + 1):
                for dx in range(-core, core + 1):
                    if math.hypot(dx, dy) <= core + 0.3:
                        put(px, hx + dx, hy + dy, (255, 238, 180), min(255, peak + 20))
            tail = 3 + rng.next(4)
            for i in range(core + 1, core + tail + 1):
                a = int(peak * 0.6 * (1.0 - (i - core) / (tail + 1.0)))
                for dx in range(-(core - 1), core):
                    put(px, hx + dx, hy + i, color, a)
    return img


def images():
    return {name: draw(kind, count, radius, alpha, color, dist, 5000 + 41 * i)
            for i, (name, kind, count, radius, alpha, color, dist) in enumerate(LAYERS)}


def main(argv):
    made = images()
    if '--check' in argv:
        bad = []
        for name, img in made.items():
            path = os.path.join(OUT, name + '.png')
            if not os.path.isfile(path):
                bad.append(name + ': missing')
                continue
            have = Image.open(path).convert('RGBA')
            if have.size != img.size or have.tobytes() != img.tobytes():
                bad.append(name + ': differs from the generator')
        for b in bad:
            print('gen_ambient_art --check:', b)
        if bad:
            return 1
        print('gen_ambient_art --check: %d images up to date' % len(made))
        return 0
    os.makedirs(OUT, exist_ok=True)
    for name, img in made.items():
        img.save(os.path.join(OUT, name + '.png'), optimize=True)
        print('wrote', name + '.png')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
