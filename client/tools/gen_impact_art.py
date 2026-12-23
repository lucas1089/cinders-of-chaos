#!/usr/bin/env python3
"""Sparks of a hit (O1093; client/MANIFEST.md "Weight of a hit", module game_hitimpact).

Three strips drawn by code from shards of light, hard pixels only (alpha 0, 144 or 255, no blur), white with a grey rim: the module
tints them with the colour of the damage. No reference art, nothing third-party.

images/ in game_hitimpact:
  hit.png    5 frames x 8 headings of 64 x 64: a hot flash at the point of contact and six shards thrown on along the blow
  crit.png   7 frames x 8 headings of 80 x 80: a bigger flash, a broken shock ring and fourteen shards
  kill.png   8 frames of 96 x 96: a flash, a shock ring and twenty shards all round, embers falling at the end
Headings go clockwise from north, as HitImpactLogic.heading counts them.

python3 -I client/tools/gen_impact_art.py            # write the pictures into the module
python3 -I client/tools/gen_impact_art.py --check    # the committed pictures are what the script draws (exit 1 if not)
python3 -I client/tools/gen_impact_art.py --out DIR  # somewhere else
Needs numpy and Pillow (CI uses the fx venv)."""
import argparse
import math
import os
import random
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'overlay', 'modules', 'game_hitimpact', 'images')
# name -> frame size, frames, headings (impact_logic.lua ART holds the same numbers; impact_test.lua reads the files)
SHEETS = {'hit': (64, 5, 8), 'crit': (80, 7, 8), 'kill': (96, 8, 1)}
CORE, RIM, DIM = 255, 196, 132     # the greys: the tint turns them into a hot core, the body and a darker rim


class Canvas:
    def __init__(self, size):
        self.n = size
        self.v = np.zeros((size, size), np.int32)     # grey
        self.a = np.zeros((size, size), np.int32)     # alpha

    def dot(self, x, y, grey, alpha=255):
        x, y = int(math.floor(x)), int(math.floor(y))
        if 0 <= x < self.n and 0 <= y < self.n and (alpha, grey) > (self.a[y, x], self.v[y, x]):
            self.a[y, x], self.v[y, x] = alpha, grey

    def shard(self, x, y, ang, length, width, alpha=255):
        """a sliver of light: pointed at both ends, thickest a third from its head, hot along the middle"""
        if length < 1:
            return
        c, s = math.cos(ang), math.sin(ang)
        r = int(length + width + 2)
        for py in range(int(y) - r, int(y) + r + 1):
            for px in range(int(x) - r, int(x) + r + 1):
                dx, dy = px + 0.5 - x, py + 0.5 - y
                along, across = dx * c + dy * s, abs(-dx * s + dy * c)
                u = along / length                      # 0 at the tail, 1 at the head
                if not 0 <= u <= 1:
                    continue
                half = width / 2 * (u / 0.7 if u < 0.7 else (1 - u) / 0.3)
                if across <= max(half, 0.5):
                    self.dot(px, py, CORE if across <= half * 0.45 or half < 0.8 else RIM if across <= half * 0.8 else DIM, alpha)

    def star(self, x, y, r, turn, rng, points=9, alpha=255):
        """the flash at the point of contact: uneven rays round a small hot middle, the longest ones across the blow"""
        for i in range(points):
            a = turn + (i + rng.uniform(-0.28, 0.28)) / points * 2 * math.pi
            across = abs(math.sin(a - turn))
            ray = r * (0.42 + 0.5 * across + rng.uniform(-0.1, 0.12))
            self.shard(x, y, a, ray, max(1.8, r * rng.uniform(0.15, 0.25)), alpha)
        q = max(1.0, r * 0.2)
        for py in range(int(y - q) - 1, int(y + q) + 2):
            for px in range(int(x - q) - 1, int(x + q) + 2):
                if math.hypot(px + 0.5 - x, py + 0.5 - y) <= q:
                    self.dot(px, py, CORE, alpha)

    def ring(self, x, y, r, width, alpha=255, arc=None, squash=0.8, broken=0.0):
        """a shock ring; arc = (angle, half opening) leaves only a crescent along the blow; broken = the share of it that is gone"""
        for py in range(self.n):
            for px in range(self.n):
                dx, dy = px + 0.5 - x, (py + 0.5 - y) / squash
                d, thick = math.hypot(dx, dy), width
                if arc:
                    off = abs((math.atan2(dy, dx) - arc[0] + math.pi) % (2 * math.pi) - math.pi)
                    if off > arc[1]:
                        continue
                    thick = width * math.cos(off / arc[1] * math.pi / 2)
                if broken:
                    a = math.atan2(dy, dx)
                    if 0.5 + 0.3 * math.sin(a * 7 + 1.3) + 0.2 * math.sin(a * 11 + 0.4) < broken:
                        continue
                if abs(d - r) <= max(thick / 2, 0.5):
                    self.dot(px, py, RIM if d > r else DIM, alpha)

    def rgba(self):
        out = np.zeros((self.n, self.n, 4), np.uint8)
        on = self.a > 0
        out[on, 0] = out[on, 1] = out[on, 2] = self.v[on]
        out[..., 3] = self.a
        return out


def ease(u):
    return 1 - (1 - min(max(u, 0), 1)) ** 3


def shards(rng, count, spread, reach):
    """(angle off the blow, how far it flies, length, width, when it dies) of each shard, the angles spread evenly"""
    out = []
    for i in range(count):
        off = (i + 0.5) / count * 2 - 1 + rng.uniform(-0.6, 0.6) / count
        out.append((off * spread, reach * rng.uniform(0.62, 1.0) * (1 - 0.3 * abs(off) if spread < 3 else 1),
                    rng.uniform(0.75, 1.0), rng.choice((2.0, 2.6, 3.4)), rng.uniform(0.72, 1.0)))
    return out


def fly(c, x, y, ang, parts, u, long, drop=0.0):
    for off, reach, ln, width, life in parts:
        t = u / life
        if t >= 1:
            continue
        a = ang + off
        head = reach * ease(t)
        length = long * ln * (1 - t) ** 0.8 + 1.5
        tail = max(head - length, 0)
        c.shard(x + math.cos(a) * tail, y + math.sin(a) * tail + drop * t * t, a, head - tail, width * (1 - 0.55 * t) + 0.4, 255 if t < 0.72 else 144)


def frame(kind, i, row):
    size, frames, rows = SHEETS[kind]
    u = i / (frames - 1) * 0.92 + 0.04
    c, m = Canvas(size), size / 2
    ang = math.pi * 2 * row / 8 - math.pi / 2          # clockwise from north, y down
    rng = random.Random('%s-1093' % kind)              # the same shards in every heading, turned
    if kind == 'hit':
        back = 5
        x, y = m - math.cos(ang) * back, m - math.sin(ang) * back
        if i < 3:
            c.star(x, y, (17, 13, 6)[i], ang, rng, alpha=(255, 255, 144)[i])
        fly(c, x, y, ang, shards(rng, 6, 0.95, 30), u, 15)
    elif kind == 'crit':
        x, y = m - math.cos(ang) * 7, m - math.sin(ang) * 7
        if i < 4:
            c.star(x, y, (31, 25, 15, 7)[i], ang, rng, 11, alpha=(255, 255, 255, 144)[i])
        if 1 <= i < 6:
            c.ring(x, y, 9 + 25 * ease((i - 0.4) / 5), (6, 5, 4, 3, 2)[i - 1], 255 if i < 4 else 144, (ang, 1.5), 1.0, (0, 0, 0.25, 0.5, 0.72)[i - 1])
        fly(c, x, y, ang, shards(rng, 14, 1.25, 41), u, 22)
    else:
        if i < 4:
            c.star(m, m, (36, 29, 17, 8)[i], 0.4, rng, 13, alpha=(255, 255, 255, 144)[i])
        if 1 <= i < 7:
            c.ring(m, m, 8 + 37 * ease((i - 0.5) / 6), (8, 7, 5, 4, 3, 2)[i - 1], 255 if i < 5 else 144, broken=(0, 0, 0.2, 0.42, 0.62, 0.8)[i - 1])
        fly(c, m, m, 0, shards(rng, 20, math.pi, 44), u, 22, drop=7)
    return c.rgba()


def sheet(kind):
    size, frames, rows = SHEETS[kind]
    out = np.zeros((size * rows, size * frames, 4), np.uint8)
    for row in range(rows):
        for i in range(frames):
            out[row * size:(row + 1) * size, i * size:(i + 1) * size] = frame(kind, i, row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--out', default=OUT)
    args = ap.parse_args()
    bad = 0
    for kind in SHEETS:
        px, path = sheet(kind), os.path.join(args.out, kind + '.png')
        if args.check:
            same = os.path.isfile(path) and np.array_equal(np.asarray(Image.open(path).convert('RGBA')), px)
            if not same:
                bad += 1
                print('FAIL %s is not what gen_impact_art.py draws' % path)
        else:
            os.makedirs(args.out, exist_ok=True)
            Image.fromarray(px, 'RGBA').save(path, optimize=True)
    if args.check and not bad:
        print('impact art: %d strips up to date' % len(SHEETS))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
