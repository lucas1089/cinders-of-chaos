#!/usr/bin/env python3
"""Test of pixel_grid.py (O781): python3 -I client/tools/sprites/pixel_grid_test.py

On synthetic pictures drawn here (nothing is anyone's art): an exact nearest upscale found and undone byte for byte, a
native sprite left alone, a painted render (blocks of 4 and of 6 with noise, a shifted grid, a soft rim and a flat
backdrop) brought back to its art pixels, the key colour and the flat backdrop keyed from the border, an enclosed hole of
the backdrop keyed while a near colour stays, specks dropped, the palette clamp and the theme snap, hard alpha, same bytes twice, the
CLI; typical drops (blocks of 3, 4 and 6 on #ff00ff, blur, noise, JPEG, no alpha) and a blurred render with soft alpha:
the scale and phase found, the silhouette back, the colour error under a bound and under the block median's, a small
accent kept under a tight colour cap. Needs numpy and Pillow (the fx venv of CI)."""
import contextlib
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import pixel_grid as G  # noqa: E402

DARK = (24, 16, 20)
COLS = [(170, 60, 40), (220, 140, 60), (90, 110, 150), (240, 220, 150)]


def sprite(n=32):
    """a shield of four flat colours with a dark rim, hard alpha, in an n x n cell"""
    a = np.zeros((n, n, 4), np.uint8)
    yy, xx = np.mgrid[0:n, 0:n]
    c = (n - 1) / 2.0
    inside = (np.abs(xx - c) < n * 0.36) & (yy > n * 0.12) & (yy < n * 0.88 - np.abs(xx - c) * 0.5)
    a[inside, 3] = 255
    for i, col in enumerate(COLS):
        part = inside & ((xx // 6 + yy // 7) % 4 == i)
        a[part, :3] = col
    edge = inside & ~(np.roll(inside, 1, 0) & np.roll(inside, -1, 0) & np.roll(inside, 1, 1) & np.roll(inside, -1, 1))
    a[edge, :3] = DARK
    return a


def upscale(a, s):
    return a.repeat(s, 0).repeat(s, 1)


def painted(a, s, dy, dx, noise=3, backdrop=(200, 60, 190), seed=7):
    """an s x s painted render: backdrop, grid shifted by (dy, dx), noisy blocks, half the rim pixels soft"""
    big = upscale(a, s).astype(int)
    h, w = big.shape[:2]
    out = np.zeros((h, w, 4), int)
    out[..., :3] = backdrop
    out[..., 3] = 255
    on = big[..., 3] > 0
    out[on] = big[on]
    rng = np.random.default_rng(seed)
    out[..., :3] += rng.integers(-noise, noise + 1, (h, w, 3))
    out = np.roll(out, (dy, dx), (0, 1))
    return out.clip(0, 255).astype(np.uint8)


def drop(a, s, dy, dx, blur=0.7, noise=4.0, quality=85, seed=11):
    """a typical AI drop: the art at s x s on a flat #ff00ff backdrop, the grid shifted by (dy, dx), a Gaussian blur,
    noise, then a JPEG round trip; no alpha."""
    from PIL import ImageFilter
    big = upscale(a, s).astype(float)
    al = big[..., 3:] / 255.0
    rgb = big[..., :3] * al + np.array(G.KEY, float) * (1 - al)
    rgb = np.pad(rgb, ((dy, s), (dx, s), (0, 0)), mode='constant')
    rgb[:dy] = G.KEY
    rgb[:, :dx] = G.KEY
    rgb[dy + big.shape[0]:] = G.KEY
    rgb[:, dx + big.shape[1]:] = G.KEY
    im = Image.fromarray(rgb.astype(np.uint8), 'RGB').filter(ImageFilter.GaussianBlur(blur))
    f = np.array(im).astype(float) + np.random.default_rng(seed).normal(0, noise, rgb.shape)
    buf = io.BytesIO()
    Image.fromarray(f.clip(0, 255).astype(np.uint8), 'RGB').save(buf, 'JPEG', quality=quality)
    buf.seek(0)
    return np.array(Image.open(buf).convert('RGBA'))


def rich_sprite():
    """the shield with twelve colours: two shades of every part colour, a light and a dark rim"""
    a = sprite(40)
    yy, xx = np.mgrid[0:40, 0:40]
    on = a[..., 3] > 0
    shade = on & (xx > 20) & ~np.all(a[..., :3] == DARK, -1)
    a[shade, :3] = (a[shade, :3] * 0.7).astype(np.uint8)
    rim = on & np.all(a[..., :3] == DARK, -1) & (yy < 12)
    a[rim, :3] = (120, 90, 80)
    return a


def wrong_share(out, ref):
    """(shape wrong, colour wrong) as a share of the art pixels at the best whole-pixel offset (colour wrong: the sum of
    the channel differences over 30)"""
    vis = ref[..., 3] > 0
    best = None
    h, w = ref.shape[:2]
    for oy in range(-2, 3):
        for ox in range(-2, 3):
            mv = np.zeros_like(ref)
            ys0, xs0 = max(0, oy), max(0, ox)
            ys1, xs1 = min(h, out.shape[0] + oy), min(w, out.shape[1] + ox)
            mv[ys0:ys1, xs0:xs1] = out[ys0 - oy:ys1 - oy, xs0 - ox:xs1 - ox]
            on = mv[..., 3] > 0
            shape = int((vis != on).sum())
            col = int((vis & on & (np.abs(mv[..., :3].astype(int) - ref[..., :3].astype(int)).sum(-1) > 30)).sum())
            if best is None or shape + col < sum(best):
                best = (shape, col)
    return best[0] / vis.sum(), best[1] / vis.sum()


def check_drop(s, dy, dx, bound):
    """a blur of 0.7 px reaches the core of a small block, so the colour bound grows as the block shrinks; the vote
    beats the plain block median (colours 0) on every scale"""
    a = rich_sprite()
    pic = drop(a, s, dy, dx)
    out, facts = G.clean(pic)
    assert facts['scale'] == s, facts
    assert facts['phase'] == (dy, dx), facts
    assert facts['backdrop'] != 'none' and facts['colour'] == 'vote', facts
    shape, colour = wrong_share(out, a)
    assert shape <= 0.01, (s, shape)
    assert colour <= bound, (s, colour)
    med, _ = G.clean(pic, colours=0)
    assert colour < wrong_share(med, a)[1] or colour == 0, (s, colour)
    assert set(np.unique(out[..., 3]).tolist()) <= {0, 255}
    out2, _ = G.clean(pic)
    assert out.tobytes() == out2.tobytes(), 'same drop, same bytes'
    return shape, colour


def test_jpeg_drop_3():
    check_drop(3, 1, 2, 0.20)


def test_jpeg_drop_4():
    check_drop(4, 2, 1, 0.10)


def test_jpeg_drop_6():
    check_drop(6, 4, 3, 0.01)


def test_blurred_alpha():
    """a blurred render with soft alpha and no backdrop: the scale, the silhouette and the colours back"""
    from PIL import ImageFilter
    a = rich_sprite()
    big = np.pad(upscale(a, 4), ((1, 3), (2, 2), (0, 0)))
    pic = np.array(Image.fromarray(big, 'RGBA').filter(ImageFilter.GaussianBlur(0.5)))
    out, facts = G.clean(pic)
    assert facts['scale'] == 4 and facts['colour'] == 'vote', facts
    shape, colour = wrong_share(out, a)
    assert shape <= 0.01 and colour <= 0.02, (shape, colour)


def test_vote_keeps_small_accents():
    """k-means over-split and merged: a small accent far from the rest keeps its own colour under a tight cap"""
    a = sprite(32)
    a[14:16, 14:16, :3] = (40, 230, 230)          # a small cyan eye
    pic = drop(a, 4, 1, 1)
    out, _ = G.clean(pic, colours=6)
    on = out[..., 3] > 0
    d = np.abs(out[..., :3].astype(int) - np.array([40, 230, 230])).sum(-1)
    assert (on & (d <= 60)).sum() >= 4, 'the accent keeps its colour'
    near = np.abs(out[..., :3].astype(int) - np.array(G.KEY)).sum(-1) < 150
    assert not (on & near).any(), 'no blend of the backdrop left on the rim'


def test_exact_upscale():
    a = sprite()
    big = upscale(a, 8)
    assert G.exact_scale(big) == 8
    s, dy, dx, how = G.find_grid(big)
    assert (s, dy, dx, how) == (8, 0, 0, 'exact upscale')
    out = G.depixel(big, s)
    assert np.array_equal(out, a)


def test_native_left_alone():
    a = sprite()
    s, _dy, _dx, how = G.find_grid(a)
    assert s == 1 and how == 'native'
    out, facts = G.clean(a, colours=0)
    assert np.array_equal(out, a), 'a native sprite comes back as it went in'
    assert facts['scale'] == 1


def check_painted(s, dy, dx):
    a = sprite()
    pic = painted(a, s, dy, dx)
    out, facts = G.clean(pic, colours=0)
    assert facts['scale'] == s, facts
    assert facts['phase'] == (dy, dx), facts
    assert facts['how'] == 'painted render', facts
    hh, ww = out.shape[:2]
    ref = a[:hh, :ww]
    assert np.array_equal(out[..., 3] > 0, ref[..., 3] > 0), 'the silhouette of every art pixel is back'
    on = ref[..., 3] > 0
    diff = np.abs(out[on, :3].astype(int) - ref[on, :3].astype(int)).max()
    assert diff <= 3, diff


def test_painted_render_4():
    check_painted(4, 2, 1)


def test_painted_render_6():
    check_painted(6, 3, 5)


def test_key_and_backdrop():
    a = np.zeros((20, 20, 4), np.uint8)
    a[...] = (90, 200, 90, 255)               # flat backdrop
    a[5:15, 5:15] = (40, 40, 140, 255)       # a box
    a[9, 9] = (90, 200, 90, 255)             # an enclosed hole the colour of the backdrop
    a[12, 12] = (90, 160, 70, 255)           # an enclosed green that is not the backdrop (diff 60 > tol / 2)
    a[6, 6] = (255, 0, 255, 255)             # the exact key inside the box
    out, col = G.key_out(a)
    assert col == (90, 200, 90), col
    assert out[0, 0, 3] == 0 and out[19, 19, 3] == 0
    assert out[9, 9, 3] == 0, 'an enclosed hole of the backdrop goes'
    assert out[12, 12, 3] == 255, 'an enclosed colour near the backdrop stays'
    assert out[6, 6, 3] == 0, 'the exact key goes anywhere'
    assert out[10, 10, 3] == 255
    clear = np.zeros((20, 20, 4), np.uint8)
    clear[5:15, 5:15] = (40, 40, 140, 255)
    assert G.key_out(clear)[1] is None, 'a transparent border has no backdrop'


def test_despeckle():
    a = np.zeros((16, 16, 4), np.uint8)
    a[2, 2] = (200, 200, 200, 255)                       # lone pixel
    a[6, 6] = a[6, 7] = (200, 200, 200, 255)             # two-pixel speck
    a[10, 10] = a[10, 11] = a[11, 10] = (200, 200, 200, 255)   # three: kept
    out = G.despeckle(a)
    assert out[2, 2, 3] == 0 and out[6, 6, 3] == 0 and out[6, 7, 3] == 0
    assert out[10, 10, 3] == 255 and out[11, 10, 3] == 255


def test_palette_and_theme():
    rng = np.random.default_rng(3)
    a = np.zeros((32, 32, 4), np.uint8)
    a[4:28, 4:28, :3] = rng.integers(0, 255, (24, 24, 3))
    a[4:28, 4:28, 3] = 255
    out = G.palette(a, colours=12)
    assert len(np.unique(out[out[..., 3] > 0][:, :3], axis=0)) <= 12
    themed = G.palette(a, theme='cinderwrought')
    pal = {tuple(int(v) for v in c) for c in G.theme_palette('cinderwrought')}
    got = {tuple(int(v) for v in c) for c in themed[themed[..., 3] > 0][:, :3]}
    assert got <= pal, 'every colour is a theme colour'


def test_hard_alpha_and_bytes():
    pic = painted(sprite(), 4, 1, 3)
    soft = pic.copy()
    soft[::3, ::5, 3] = 150
    out1, _ = G.clean(soft)
    out2, _ = G.clean(soft)
    assert set(np.unique(out1[..., 3]).tolist()) <= {0, 255}
    assert not out1[out1[..., 3] == 0, :3].any(), 'a transparent pixel carries no colour'
    assert out1.tobytes() == out2.tobytes()


def test_cli():
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, 'in.png')
        dst = os.path.join(d, 'out.png')
        Image.fromarray(painted(sprite(), 4, 0, 2), 'RGBA').save(src)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assert G.main(['scale', src]) == 0
            assert G.main(['clean', src, dst, '--colours', '16']) == 0
        assert 'scale 4' in buf.getvalue()
        out = np.array(Image.open(dst))
        assert out.shape[:2] == (31, 31) or out.shape[:2] == (32, 31) or out.shape[0] in (31, 32)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                G.main(['--help'])
            except SystemExit as e:
                assert e.code == 0


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
    print('pixel_grid_test: %d tests OK' % len(tests))


if __name__ == '__main__':
    main()
