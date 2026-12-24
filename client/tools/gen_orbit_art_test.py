#!/usr/bin/env python3
"""Tests of gen_orbit_art.py (O927, orbiting auras): 21 designs (8 first, 12 particle auras, the pages of O1119: many colours, dozens of
particles, the face clear), 16 to 24 phases, alpha 0 / 144 / 255 only, the loop
closes (one step past the last frame is the first frame), far sprites behind and near ones in front, every design moves,
the sprites stay inside the frame, the same pixels twice, the list picture is frame 0, and the Lua table of the client
(cosmeticfxlogic.lua CF.ORBITS) and the server's art keys (cosmetics_config.lua `orbits`) name the same designs.

python3 -I client/tools/gen_orbit_art_test.py   (numpy, Pillow)
"""
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_orbit_art as g  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


check(len(g.DESIGNS) == 21, 'the first eight, the twelve particle auras and the prize of the Tale of Cinderhold (%d)' % len(g.DESIGNS))
check(sum(1 for v in g.DESIGNS.values() if v[0] == 'fx') == 13 and set(g.FX) == {k for k, v in g.DESIGNS.items() if v[0] == 'fx'},
      'thirteen particle designs, each with its drawing function')
check(16 <= g.FRAMES <= 24, 'sixteen to twenty-four phases (%d)' % g.FRAMES)
made = g.images()
again = g.images()
check(sorted(made) == sorted(again) and all(np.array_equal(made[k], again[k]) for k in made), 'the same pixels twice')
for art in g.ORDER:
    shape, count, ms, cols = g.DESIGNS[art]
    check(2 <= count <= 6 and 80 <= ms <= 150, '%s: count and frame time' % art)
    back, front = made[art + '_back.png'], made[art + '_front.png']
    check(back.shape == (g.PX, g.PX * g.FRAMES, 4) and front.shape == back.shape, '%s: strip size' % art)
    for name, arr in ((art + '_back', back), (art + '_front', front), (art, made[art + '.png'])):
        alphas = set(np.unique(arr[..., 3]).tolist())
        check(alphas <= {0, 144, 255}, '%s: alpha only 0 / 144 / 255 (%s)' % (name, sorted(alphas)))
    # the loop closes: the ring one step on is the first frame
    check(np.array_equal(g.frame_at(art, 0.0), g.frame_at(art, 1.0)), '%s: the loop closes' % art)
    bk, fr = g.draw(art)
    # every frame paints something, and the frames are not all alike (it moves)
    whole = [np.maximum(bk[f][..., 3], fr[f][..., 3]) for f in range(g.FRAMES)]
    check(all(w.sum() > 0 for w in whole), '%s: every frame has paint' % art)
    check(len({w.tobytes() for w in whole}) >= g.FRAMES // 2, '%s: the frames differ' % art)
    # far sprites sit higher on the screen than near ones (the orbit's back half behind the body)
    ys, _ = np.nonzero(np.concatenate([b[..., 3] == 255 for b in bk]))
    yf, _ = np.nonzero(np.concatenate([f[..., 3] == 255 for f in fr]))
    check(len(ys) > 0 and len(yf) > 0, '%s: both halves have sprites' % art)
    if len(ys) and len(yf):
        check((ys % g.PX).mean() < (yf % g.PX).mean(), '%s: the back half above the front half' % art)
    # a clear border: nothing reaches the frame's edge (the engine would cut it)
    for f in range(g.FRAMES):
        w = whole[f]
        if max(w[0].max(), w[-1].max(), w[:, 0].max(), w[:, -1].max()) > 0:
            check(False, '%s frame %d touches the edge' % (art, f))
            break
    if shape == 'fx':
        # the particle designs (owner 2026-12-08): many colours, dozens of particles, the face left clear in front
        rgb = set()
        for arr in (back, front):
            m = arr[..., 3] > 0
            rgb |= {tuple(c) for c in arr[m][:, :3].tolist()}
        check(len(rgb) >= 10, '%s: ten or more colours (%d)' % (art, len(rgb)))
        check(min(int((w > 0).sum()) for w in whole) >= 40, '%s: dozens of painted pixels in every frame' % art)
        x0, y0, x1, y1 = g.FACE
        check(all(fr[f][y0:y1 + 1, x0:x1 + 1, 3].max() == 0 for f in range(g.FRAMES)), '%s: the face is not covered' % art)
        steps = [int((np.maximum(bk[f][..., 3], fr[f][..., 3]) != np.maximum(bk[(f + 1) % g.FRAMES][..., 3],
                                                                         fr[(f + 1) % g.FRAMES][..., 3])).sum())
                 for f in range(g.FRAMES)]
        check(min(steps) > 0, '%s: every frame moves, the last into the first too' % art)
    # the list picture is frame 0 of both halves
    icon = bk[0].copy()
    m = fr[0][..., 3] > 0
    icon[m] = fr[0][m]
    check(np.array_equal(icon, made[art + '.png']), '%s: list picture is frame 0' % art)

# the client's table and the server's art keys
logic = open(os.path.join(ROOT, 'client', 'overlay', 'modules', 'game_cosmeticfx', 'cosmeticfxlogic.lua'), encoding='utf-8').read()
block = re.search(r'CF\.ORBITS = \{(.*?)\n\}', logic, re.S)
check(block is not None, 'cosmeticfxlogic.lua has CF.ORBITS')
if block:
    rows = dict((k, int(ms)) for k, ms in re.findall(r"(\w+) = \{ ms = (\d+) \}", block.group(1)))
    check(rows == {k: v[2] for k, v in g.DESIGNS.items()}, 'CF.ORBITS keys and frame times = DESIGNS (%s)' % rows)
frames = re.search(r'CF\.ORBIT_FRAMES = (\d+)', logic)
check(frames is not None and int(frames.group(1)) == g.FRAMES, 'CF.ORBIT_FRAMES = FRAMES')
px = re.search(r'CF\.ORBIT_PX = (\d+)', logic)
check(px is not None and int(px.group(1)) == g.PX, 'CF.ORBIT_PX = PX')
cfg = open(os.path.join(ROOT, 'server', 'data', 'scripts', 'chaos', 'cosmetics_config.lua'), encoding='utf-8').read()
orbits = re.search(r'orbits = \{([^}]*)\}', cfg)
check(orbits is not None and re.findall(r'"(\w+)"', orbits.group(1)) == g.ORDER, 'cosmetics_config.lua orbits = ORDER')

# --check compares pixels with the committed files
check(g.check(made) == [], '--check is clean on the committed strips: %s' % g.check(made))

if fails:
    print('gen_orbit_art_test: %d failures' % fails)
    sys.exit(1)
print('gen_orbit_art_test: ok')
