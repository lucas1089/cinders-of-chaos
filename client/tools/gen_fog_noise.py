#!/usr/bin/env python3
"""Fog noise of the map atmosphere (O895; client/MANIFEST.md "Map atmosphere (O895)"): one seamless 256 x 256 picture drawn
here from plain maths (no source images, nothing third-party). The map shader chaos_map_atmos.frag reads it as u_Tex1
(game_visualfx adds it with g_shaders.addTexture; the engine sets it smooth and repeated):

  red    value noise of four octaves (4, 8, 16, 32 cells across, weights 0.5, 0.25, 0.15, 0.10), smoothstep between the
         cells, stretched to 0..255: the first fog layer and the heat shimmer
  green  the same noise from other seeds: the second fog layer (and the streaks of the light shafts)
  blue   white noise, one value per texel: the film grain of the dark look
  alpha  255

Every octave wraps at the picture's edge, so the picture repeats with no seam both ways. The noise is the one of the O895
prototype (biomes.py tile_noise), at half its size: the shader samples it in world tiles (atmos_logic.lua, fog scale / 16
of the picture per tile), so the fog keeps the prototype's grain. A fixed pseudo random sequence, so the bytes never change.

Usage: python3 -I client/tools/gen_fog_noise.py [--check]   (Pillow; writes overlay/data/images/chaos_fog_noise.png)
  --check: the committed picture has the pixels the generator draws (exit 1 when not); nothing is written.
"""
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'overlay', 'data', 'images', 'chaos_fog_noise.png')
SIZE = 256
OCTAVES = [(4, 0.5), (8, 0.25), (16, 0.15), (32, 0.10)]


class Lcg:
    def __init__(self, seed):
        self.state = seed & 0xFFFFFFFF

    def unit(self):
        self.state = (self.state * 1664525 + 1013904223) & 0xFFFFFFFF
        return (self.state >> 8) / float(1 << 24)


def octave(cells, seed):
    """one tileable octave: a cells x cells lattice of random values, smoothstep between them, SIZE x SIZE floats"""
    rng = Lcg(seed)
    lat = [[rng.unit() for _ in range(cells)] for _ in range(cells)]
    idx, frac = [], []
    for i in range(SIZE):
        t = i * cells / float(SIZE)
        i0 = int(t)
        f = t - i0
        idx.append((i0 % cells, (i0 + 1) % cells))
        frac.append(f * f * (3.0 - 2.0 * f))
    out = []
    for y in range(SIZE):
        y0, y1 = idx[y]
        fy = frac[y]
        row0, row1 = lat[y0], lat[y1]
        line = []
        for x in range(SIZE):
            x0, x1 = idx[x]
            fx = frac[x]
            a = row0[x0] * (1 - fx) + row0[x1] * fx
            b = row1[x0] * (1 - fx) + row1[x1] * fx
            line.append(a * (1 - fy) + b * fy)
        out.append(line)
    return out


def fbm(seed):
    acc = [[0.0] * SIZE for _ in range(SIZE)]
    for k, (cells, w) in enumerate(OCTAVES):
        o = octave(cells, seed + 101 * k)
        for y in range(SIZE):
            ay, oy = acc[y], o[y]
            for x in range(SIZE):
                ay[x] += oy[x] * w
    lo = min(min(r) for r in acc)
    hi = max(max(r) for r in acc)
    span = (hi - lo) or 1.0
    return [[int((v - lo) / span * 255.0 + 0.5) for v in r] for r in acc]


def picture():
    red, green = fbm(895), fbm(1895)
    rng = Lcg(2895)
    img = Image.new('RGBA', (SIZE, SIZE))
    img.putdata([(red[y][x], green[y][x], int(rng.unit() * 256) & 255, 255) for y in range(SIZE) for x in range(SIZE)])
    return img


def main(argv):
    img = picture()
    if '--check' in argv:
        if not os.path.isfile(OUT):
            print('gen_fog_noise --check: %s missing' % OUT)
            return 1
        have = Image.open(OUT).convert('RGBA')
        if have.size != img.size or have.tobytes() != img.tobytes():
            print('gen_fog_noise --check: chaos_fog_noise.png differs from the generator')
            return 1
        print('gen_fog_noise --check: chaos_fog_noise.png up to date')
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT, optimize=True)
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
