#!/usr/bin/env python3
"""Tests of datspr.py's sprite decoder and zero_clear on a small synthetic spr (no pair needed; numpy).

python3 -I client/tools/sprites/datspr_test.py
"""
import os
import struct
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import datspr  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


def record(rgba, alpha):
    """the spr record of a 32x32 RGBA tile: colour key, size, then (transparent run, coloured run, pixels) pairs"""
    flat = rgba.reshape(1024, 4)
    on = flat[:, 3] > 0
    body, i = b'', 0
    while i < 1024:
        j = i
        while j < 1024 and not on[j]:
            j += 1
        k = j
        while k < 1024 and on[k]:
            k += 1
        if j == 1024:
            break
        px = flat[j:k] if alpha else flat[j:k, :3]
        body += struct.pack('<HH', j - i, k - j) + px.tobytes()
        i = k
    return b'\xff\x00\xff' + struct.pack('<H', len(body)) + body


def spr_file(tiles, alpha):
    """a u32-count spr with the tiles as sprites 1.. (an empty tile has offset 0)"""
    recs = [record(t, alpha) if (t[..., 3] > 0).any() else None for t in tiles]
    base = 8 + 4 * len(tiles)
    offs, body = [], b''
    for r in recs:
        offs.append(base + len(body) if r else 0)
        body += r or b''
    return struct.pack('<II', 0x5EED, len(tiles)) + struct.pack('<%dI' % len(tiles), *offs) + body


def want_tile(t, alpha):
    """what the decoder gives back: the coloured pixels, alpha 255 in a 3-byte spr, the rest zero"""
    out = np.zeros_like(t)
    on = t[..., 3] > 0
    out[on] = t[on]
    if not alpha:
        out[..., 3][on] = 255
    return out


rng = np.random.default_rng(253)
tiles = []
for k in range(40):
    t = rng.integers(0, 256, (32, 32, 4), dtype=np.uint8)
    t[..., 3][rng.random((32, 32)) < [0.0, 0.3, 0.8, 1.0][k % 4]] = 0
    if k % 5 == 1:
        t[..., 3] = 0
        t[31, 31, 3] = 9                        # one pixel at the end of the tile
    tiles.append(t)
with tempfile.TemporaryDirectory() as tmp:
    for alpha in (True, False):
        path = os.path.join(tmp, 'a%d.spr' % alpha)
        with open(path, 'wb') as f:
            f.write(spr_file(tiles, alpha))
        spr = datspr.Spr(path, alpha=alpha, u32count=True)
        check(spr.sprite(0) is None and spr.sprite(len(tiles) + 1) is None, 'ids outside the file: None')
        for sid, t in enumerate(tiles, 1):
            got = spr.sprite(sid)
            if not (t[..., 3] > 0).any():
                check(got is None, 'an empty tile is None: %d' % sid)
                continue
            check(got.shape == (32, 32, 4) and np.array_equal(got, want_tile(t, alpha)),
                  'sprite %d decodes as encoded (alpha %s)' % (sid, alpha))
        del spr, got                            # the offset table is a view of the mmap: dropping it closes the file

# zero_clear: the colour under alpha 0 zeroed, in place, on any RGBA array (a strided view takes the boolean index)
for shape in ((32, 32, 4), (5, 7, 3, 4), (1, 4)):
    a = rng.integers(0, 256, shape, dtype=np.uint8)
    a[..., 3][rng.random(shape[:-1]) < 0.5] = 0
    want = a.copy()
    want[want[..., 3] == 0] = 0
    b = a.copy()
    check(datspr.zero_clear(b) is b and np.array_equal(b, want), 'zero_clear %s' % (shape,))
wide = rng.integers(0, 256, (8, 16, 4), dtype=np.uint8)
wide[..., 3][:, ::3] = 0
view = wide[:, ::2]
want = view.copy()
want[want[..., 3] == 0] = 0
datspr.zero_clear(view)
check(np.array_equal(view, want) and np.array_equal(wide[:, ::2], want), 'zero_clear on a strided view, in place')

if fails:
    sys.exit('datspr_test: %d failed' % fails)
print('datspr_test: OK')
