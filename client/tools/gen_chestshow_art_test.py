#!/usr/bin/env python3
"""Tests of client/tools/gen_chestshow_art.py (O1032): the chest presence strips have their sizes and frame counts, keep off the
chest body, carry hard motes (alpha 255 with a 144 rim) over the soft light, differ by kind in hue, loop, burst and fade, and the
generator draws the same bytes twice.

python3 -I client/tools/gen_chestshow_art_test.py       (numpy and Pillow; the fx venv in CI)
"""
import colorsys
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import gen_chestshow_art as G  # noqa: E402

fails = 0
checks = 0


def ok(cond, what):
    global fails, checks
    checks += 1
    if not cond:
        print('FAIL ' + what)
        fails += 1


def frames(arr, n):
    return [arr[:, i * G.W:(i + 1) * G.W] for i in range(n)]


def mean_hue(fr):
    a = fr[..., 3].astype(np.float32)
    sel = a > 40
    rgb = fr[..., :3][sel].astype(np.float32).mean(axis=0) / 255.0
    return colorsys.rgb_to_hsv(*rgb)[0] * 360.0


def hue_gap(a, b):
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def main():
    strips = dict(G.all_strips())
    ok(sorted(strips) == sorted(['%s_%s.png' % (p, k) for p in ('idle', 'burst') for k in G.KINDS]), 'six strips')
    hues = {}
    for kind in G.KINDS:
        idle = strips['idle_%s.png' % kind]
        burst = strips['burst_%s.png' % kind]
        ok(idle.shape == (G.H, G.W * G.IDLE, 4), '%s idle size %s' % (kind, idle.shape))
        ok(burst.shape == (G.H, G.W * G.BURST, 4), '%s burst size %s' % (kind, burst.shape))
        ok(G.W == 64 and G.H == 128, 'frame 64 x 128')
        fi = frames(idle, G.IDLE)
        fb = frames(burst, G.BURST)
        # the chest body (26 x 24 round the tile centre) stays light in the idle loop
        x0, x1 = int(G.FOOT_X) - 11, int(G.FOOT_X) + 11
        y0, y1 = int(G.LID_Y) + 2, int(G.FOOT_Y) + 6
        body = np.stack([f[y0:y1, x0:x1, 3] for f in fi]).astype(np.float32)
        ok(body.mean() < 60, '%s idle keeps off the chest body (mean alpha %.1f)' % (kind, body.mean()))
        # hard motes: some pixels at 255 and a 144 rim
        alphas = set(np.unique(idle[..., 3]).tolist())
        ok(255 in alphas, '%s idle has hard pixels (255)' % kind)
        ok(144 in alphas, '%s idle has the 144 rim' % kind)
        ok(255 in set(np.unique(burst[..., 3]).tolist()), '%s burst sparks are hard (255)' % kind)
        # transparent pixels carry no colour
        for name, arr in (('idle', idle), ('burst', burst)):
            ok(not arr[arr[..., 3] == 0][..., :3].any(), '%s %s: alpha 0 pixels are black' % (kind, name))
        # nothing reaches the frame edges
        for name, arr in (('idle', idle), ('burst', burst)):
            for f in frames(arr, arr.shape[1] // G.W):
                edge = max(int(f[0, :, 3].max()), int(f[:, 0, 3].max()), int(f[:, -1, 3].max()), int(f[-1, :, 3].max()))
                if edge > 8:
                    ok(False, '%s %s touches the frame edge (%d)' % (kind, name, edge))
                    break
        # the idle moves and loops: neighbours differ, the last frame leads into the first
        diffs = [float(np.abs(fi[i].astype(np.int16) - fi[(i + 1) % G.IDLE].astype(np.int16)).mean()) for i in range(G.IDLE)]
        ok(min(diffs) > 0.05, '%s idle moves every frame (%.3f)' % (kind, min(diffs)))
        ok(diffs[-1] < 3 * (sum(diffs) / len(diffs)), '%s idle loop closes (%.3f)' % (kind, diffs[-1]))
        # the burst flares then fades to (nearly) nothing
        mass = [float(f[..., 3].astype(np.float32).sum()) for f in fb]
        peak = max(range(G.BURST), key=lambda i: mass[i])
        ok(peak <= (2 * G.BURST) // 3, '%s burst peaks in its first two thirds (frame %d)' % (kind, peak))
        ok(mass[0] > 0.2 * mass[peak], '%s burst starts bright (the lid flash)' % kind)
        ok(mass[-1] < 0.25 * mass[peak], '%s burst fades (%.0f of %.0f)' % (kind, mass[-1], mass[peak]))
        ok(mass[peak] > 1.3 * float(np.mean([f[..., 3].astype(np.float32).sum() for f in fi])),
           '%s burst is louder than the idle' % kind)
        hues[kind] = mean_hue(fi[0])
    ok(hue_gap(hues['quest'], 40) < 25, 'quest is gold (%.0f)' % hues['quest'])
    ok(hue_gap(hues['event'], 200) < 30, 'event is cyan / blue (%.0f)' % hues['event'])
    ok(hue_gap(hues['cursed'], 325) < 45, 'cursed is blood red / purple (%.0f)' % hues['cursed'])
    for a in G.KINDS:
        for b in G.KINDS:
            if a < b:
                ok(hue_gap(hues[a], hues[b]) > 40, '%s and %s differ in hue' % (a, b))
    # deterministic: the same bytes twice, and the written files pass --check's compare
    again = dict(G.all_strips())
    ok(all(np.array_equal(strips[n], again[n]) for n in strips), 'same pixels twice')
    tmp = tempfile.mkdtemp()
    try:
        G.write(tmp)
        for n, arr in strips.items():
            got = G.load(os.path.join(tmp, n))
            ok(got.shape == arr.shape and int(np.abs(got.astype(np.int16) - arr.astype(np.int16)).max()) <= G.TOL,
               '%s round trip' % n)
    finally:
        shutil.rmtree(tmp)
    print('gen_chestshow_art_test: %d checks, %d failures' % (checks, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
