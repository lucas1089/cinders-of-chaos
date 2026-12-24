#!/usr/bin/env python3
"""The walls and decoration of the two realms of gen_two_realms.py (O1121): solids drawn by code in the game's own view.

A point (x, y, z) of an object is drawn at the pixel (x - z, y - z): height goes up and to the left, one pixel for one, so a wall one floor
high (32) shifts by one tile. A shape is a signed distance; every pixel walks down its line of sight to the first shape it meets, takes
the colour ramp of that shape and a tone from the way the surface faces the light at the top left. Units are pixels; the ground of an
object's last tile ends at (w, h) of the canvas.
"""
import math

import numpy as np

import realms_grounds as G

BONE = G.ramp('2b1f18', '574534', '877257', 'b39f7c', 'd6c6a1', 'efe5c8')
RUST = G.ramp('1c0f0e', '3a1c17', '5d2c20', '84442c', 'a9623d')
OBSID = G.ramp('08070d', '100e19', '1a1728', '272239', '39324f', '5a4f75', '8f82ad')
WHITE = G.ramp('77779a', '9697b4', 'b4b5cc', 'cfd0df', 'e4e5ec', 'f4f4f6', 'ffffff')
SKY = G.ramp('1a4f96', '2c7fd0', '55b0ee', '93d6fa', 'd5f3ff', 'ffffff')
SPAWN = G.ramp('4a1430', '7d2850', 'ad4672', 'd4709a', 'f0a6c0', 'ffdbe6')
EMBERS = G.ramp('9c260c', 'cf4410', 'f0761a', 'fbb03a', 'ffe58a')
LEAF = G.ramp('16301f', '265038', '3d7a50', '66a56a', 'a0cf8c')
INK = {'bone': '1a120f', 'rust': '120909', 'iron': '08080b', 'obsid': '050409', 'white': '4f4f70', 'gold': '3a1a08', 'sky': '123a70',
       'spawn': '2c0a1c', 'flesh': '14030a', 'ember': '4a1008', 'plank': '150b0a', 'leaf': '0d1f16', 'cloud': '6b80b0'}
RAMPS = {'bone': BONE, 'rust': RUST, 'iron': G.IRON, 'obsid': OBSID, 'white': WHITE, 'gold': G.GOLD, 'sky': SKY, 'spawn': SPAWN,
         'flesh': G.FLESH, 'ember': EMBERS, 'plank': G.PLANK, 'leaf': LEAF, 'cloud': G.CLOUD}
LIGHT = np.array([-.62, -.42, .66])          # toward the light
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def _n(v):
    return np.sqrt(np.maximum(v, 0))


# ----------------------------------------------------------------------------------------------------------------- shapes: f(x, y, z)
def box(x0, x1, y0, y1, z0, z1, r=0.0):
    cx, cy, cz, hx, hy, hz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, (x1 - x0) / 2 - r, (y1 - y0) / 2 - r, (z1 - z0) / 2 - r

    def f(x, y, z):
        a, b, c = np.abs(x - cx) - hx, np.abs(y - cy) - hy, np.abs(z - cz) - hz
        return _n(np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2 + np.maximum(c, 0) ** 2) + np.minimum(np.maximum(a, np.maximum(b, c)), 0) - r
    return f


def ball(cx, cy, cz, r, sx=1.0, sy=1.0, sz=1.0):
    k = min(sx, sy, sz)

    def f(x, y, z):
        return (_n(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2 + ((z - cz) / sz) ** 2) - r) * k
    return f


def rod(a, b, ra, rb=None):
    """a bar with round ends from a to b, its radius going from ra to rb"""
    a, b = np.array(a, float), np.array(b, float)
    rb = ra if rb is None else rb
    d = b - a
    dd = max(float(d @ d), 1e-6)

    def f(x, y, z):
        px, py, pz = x - a[0], y - a[1], z - a[2]
        t = np.clip((px * d[0] + py * d[1] + pz * d[2]) / dd, 0, 1)
        return _n((px - d[0] * t) ** 2 + (py - d[1] * t) ** 2 + (pz - d[2] * t) ** 2) - (ra + (rb - ra) * t)
    return f


def curve(pts, ra, rb=None):
    """a bent bar through points"""
    rb = ra if rb is None else rb
    n = len(pts) - 1
    parts = [rod(pts[i], pts[i + 1], ra + (rb - ra) * i / n, ra + (rb - ra) * (i + 1) / n) for i in range(n)]
    return lambda x, y, z: np.minimum.reduce([p(x, y, z) for p in parts])


def arc(c, u, v, ru, rv, a0, a1, n=8):
    """points of an arc round c in the plane of the vectors u and v (angles in degrees)"""
    c, u, v = (np.array(q, float) for q in (c, u, v))
    return [tuple(c + u * ru * math.cos(math.radians(a0 + (a1 - a0) * k / n)) + v * rv * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


def post(cx, cy, z0, z1, r0, r1=None, sides=0, flute=0.0):
    """an upright cylinder or cone; sides: a prism; flute: the depth of the grooves of a column"""
    r1 = r0 if r1 is None else r1

    def f(x, y, z):
        dx, dy = x - cx, y - cy
        q = _n(dx * dx + dy * dy)
        if sides or flute:
            ang = np.arctan2(dy, dx)
            if sides:
                step = 2 * math.pi / sides
                q = q * np.cos((ang + step / 2) % step - step / 2) / math.cos(step / 2) * 1.0
            if flute:
                q = q + flute * (.5 + .5 * np.cos(ang * 10))
        rad = r0 + (r1 - r0) * np.clip((z - z0) / max(z1 - z0, 1e-6), 0, 1)
        a, b = (q - rad) * .9, np.maximum(z0 - z, z - z1)
        return np.minimum(np.maximum(a, b), 0) + _n(np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2)
    return f


def ring(cx, cy, cz, r, w, axis='z', sx=1.0):
    def f(x, y, z):
        a, b, c = {'z': (x - cx, y - cy, z - cz), 'y': (x - cx, z - cz, y - cy), 'x': (y - cy, z - cz, x - cx)}[axis]
        return _n((_n((a / sx) ** 2 + b * b) - r) ** 2 + c * c) - w
    return f


def cut(f, g):
    return lambda x, y, z: np.maximum(f(x, y, z), -g(x, y, z))


def both(f, g):
    return lambda x, y, z: np.maximum(f(x, y, z), g(x, y, z))


def rough(f, amp, seed, size=6.0):
    """the shape with a lumpy skin"""
    r = np.random.RandomState(seed)
    w = r.uniform(.6, 1.6, (6, 3)) * r.choice([-1, 1], (6, 3)) * 2 * math.pi / size / 2.2
    p = r.uniform(0, 2 * math.pi, 6)

    def g(x, y, z):
        return f(x, y, z) + amp * sum(np.sin(x * w[i, 0] + y * w[i, 1] + z * w[i, 2] + p[i]) for i in range(6)) / 6 * 1.8
    return g


# ----------------------------------------------------------------------------------------------------------------- drawing
class Part:
    """one shape: its ramp, a tone shift, a paint(x, y, z, tone) -> tone or None, glow: it is its own light"""

    def __init__(self, f, mat, tone=0.0, paint=None, glow=False, shine=0.0):
        self.f, self.mat, self.tone, self.paint, self.glow, self.shine = f, mat, tone, paint, glow, shine


def moved(parts, dx, dy):
    """the parts pushed along the ground, for a wider canvas"""
    def sh(g, n):
        return (lambda x, y, z: g(x - dx, y - dy, z)) if n == 3 else (lambda x, y, z, q: g(x - dx, y - dy, z, q))
    return [Part(sh(p.f, 3), p.mat, p.tone, p.paint and sh(p.paint, 4), p.glow, p.shine) for p in parts]


def draw(parts, w=64, h=64, top=70, outline=True, dither=.03, seed=1, marks=None, run=False):
    """RGBA of the parts on a canvas of w x h px; run: a wall that goes on to the west and to the north, no dark line there"""
    v, u = np.mgrid[0:h, 0:w]
    u, v = u + .5, v + .5
    z = np.full((h, w), float(top))
    hit = np.full((h, w), -1)
    live = np.ones((h, w), bool)
    k3 = 1 / math.sqrt(3)
    for _ in range(260):
        if not live.any():
            break
        x, y = u[live] + z[live], v[live] + z[live]
        d = np.stack([p.f(x, y, z[live]) for p in parts])
        i = d.argmin(0)
        m = d.min(0)
        got = m < .12
        idx = np.nonzero(live)
        hit[idx[0][got], idx[1][got]] = i[got]
        step = np.maximum(m * k3 * .8, .08)
        nz = z[live] - np.where(got, 0, step)
        z[live] = nz
        dead = got | (nz < -.2)
        live[idx[0][dead], idx[1][dead]] = False
    out = np.zeros((h, w, 4), np.uint8)
    noise = np.random.RandomState(seed).uniform(-1, 1, (h // 2 + 1, w // 2 + 1)).repeat(2, 0).repeat(2, 1)[:h, :w]
    X, Y = u + z, v + z
    tone = np.zeros((h, w))
    for n, p in enumerate(parts):
        m = hit == n
        if not m.any():
            continue
        x, y, zz = X[m], Y[m], z[m]
        e = .6
        g = np.stack([p.f(x + e, y, zz) - p.f(x - e, y, zz), p.f(x, y + e, zz) - p.f(x, y - e, zz), p.f(x, y, zz + e) - p.f(x, y, zz - e)])
        g = g / np.maximum(np.sqrt((g * g).sum(0)), 1e-6)
        lam = (g * LIGHT[:, None]).sum(0)
        t = .47 + .42 * lam + p.tone + dither * noise[m]
        if p.shine:
            t = t + p.shine * np.clip(lam - .82, 0, 1) * 5
        if p.paint:
            t = p.paint(x, y, zz, t)
        tone[m] = t
        out[m, :3] = G.pick(RAMPS[p.mat], np.clip(t, 0, .999))
        out[m, 3] = 255
    on = hit >= 0
    # a dark line where one part ends in front of another that lies well behind it, and round the whole
    zi = np.where(on, z, -99)
    q = np.pad(on, 1)
    if outline:
        rim = on & ~(q[:-2, 1:-1] & q[2:, 1:-1] & q[1:-1, :-2] & q[1:-1, 2:])
        if run:
            rim &= (X > 33.4) & (Y > 33.4)
        for ax, sh in ((0, 1), (1, 1)):
            behind = on & (np.roll(zi, sh, ax) - zi > 5) & np.roll(on, sh, ax)
            tone_shadow = behind & ~rim
            for n, p in enumerate(parts):
                s = tone_shadow & (hit == n)
                if s.any() and not p.glow:
                    out[s, :3] = G.pick(RAMPS[p.mat], np.clip(tone[s] - .22, 0, .999))
        for n, p in enumerate(parts):
            s = rim & (hit == n)
            if s.any() and not p.glow:
                out[s, :3] = G.ramp(INK[p.mat])[0]
    if marks:
        marks(out, X, Y, z, hit)
    return out


def flame(cx, cy, z, h, r, t, seed, blue=False):
    """[parts] of a flame of h px at (cx, cy, z): three tongues that sway and close their loop"""
    out = []
    for k in range(3):
        a = 2 * math.pi * (t / G.PHASES + k / 3 + seed * .17)
        sway, tall = 1.5 * math.sin(a), h * (.72 + .28 * math.cos(a + k)) * (1 if k == 0 else .66)
        x, y = cx + (0, -r * .6, r * .6)[k], cy + (0, .5, -.5)[k]
        pts = [(x, y, z), (x + sway * .4, y, z + tall * .45), (x + sway, y, z + tall)]
        out.append(Part(curve(pts, r * (1 if k == 0 else .7), .3), 'sky' if blue else 'ember', paint=lambda x, y, zz, t_, z0=z, hh=h: .98 - .62 * np.clip((zz - z0) / hh, 0, 1), glow=True))
    return out


# ----------------------------------------------------------------------------------------------------------------- walls: a tile wide, a floor high
def _facets(seed, g, period, axis):
    """cracked glass on a wall: a wrapping net along the wall; (tone of the facet, distance to its edge)"""
    r = np.random.RandomState(seed)
    n = period // g
    g = period / n
    rows = range(n) if axis == 'z' else range(-1, 7)
    pts = np.array([((i + r.uniform(.1, .9)) * g, (j + r.uniform(.1, .9)) * g) for j in rows for i in range(n)])
    tone = r.uniform(-.24, .20, len(pts))

    def f(a, b):
        # sheared planes: the facets lean
        if axis != 'z':
            a = a + b * .5
        dx = (a[..., None] - pts[:, 0] + period / 2) % period - period / 2
        dy = b[..., None] - pts[:, 1]
        if axis == 'z':
            dy = (dy + period / 2) % period - period / 2
        d = np.hypot(dx * 1.25, dy * .8)
        o = np.argsort(d, axis=-1, kind='stable')[..., :2]
        q = np.take_along_axis(d, o, -1)
        return tone[o[..., 0]], q[..., 1] - q[..., 0], (o.min(-1) * 31 + o.max(-1) * 17) % 97 / 97
    return f


def obsidian_wall(shape, t, col, row):
    """black glass with fire in its cracks; col, row: the place in the 4 x 4 pattern"""
    ox, oy = col * 32, row * 32
    fa, fb, fc = _facets(5101, 11, 128, 'x'), _facets(5102, 11, 128, 'y'), _facets(5103, 12, 128, 'z')
    rx = np.random.RandomState(5104).uniform(-1, 1, 128)
    rx = (rx + np.roll(rx, 1) + np.roll(rx, 2)) / 1.8

    def paint(x, y, z, tone):
        south, east = y > 63.0, x > 63.0
        a, b, c = fa(x - 32 + ox, z), fb(y - 32 + oy, z), fc((x - 32 + ox) % 128, (y - 32 + oy) % 128)
        f = [np.where(z > 31, c[k], np.where(south, a[k], b[k])) for k in range(3)]
        out = tone + f[0] - np.where(z > 31, .16, .06)
        out = np.where((f[1] > 1.0) & (f[1] < 2.2), out + .27, out)
        return out

    def marks(img, X, Y, z, hit):
        x, y = X, Y
        on = hit >= 0
        south = (y > 63.0) & (z < 31)
        a, b, c = fa(x - 32 + ox, z), fb(y - 32 + oy, z), fc((x - 32 + ox) % 128, (y - 32 + oy) % 128)
        gap = np.where(z > 31, c[1], np.where(south, a[1], b[1]))
        num = np.where(z > 31, c[2], np.where(south, a[2], b[2]))
        crack = on & (gap < 1.0)
        img[crack, :3] = OBSID[0]
        hot = crack & (num < .42)
        heat = .30 + .40 * num / .42 + .20 * G.wave(num * 3, t) - .010 * np.clip(z, 0, 32)
        img[hot, :3] = G.pick(G.EMBER[1:], heat[hot])
    top = 32
    parts = [Part(box(32, 64, 32, 64, 0, top), 'obsid', paint=paint, shine=.1)]
    if shape == 'pole':
        parts += [Part(post(48, 48, 30, 44, 11, 1, sides=5), 'obsid', shine=.2, paint=lambda x, y, z, q: q + .05)]
    r = np.random.RandomState(5200 + col + row * 4)
    if shape in ('h', 'corner', 'v'):
        for k in range(2):
            p = r.uniform(38, 58)
            x, y = (p, r.uniform(40, 56)) if shape != 'v' else (r.uniform(40, 56), p)
            parts.append(Part(post(x, y, 30, 34 + r.uniform(1, 6), r.uniform(4, 6), .8, sides=5), 'obsid', shine=.2, tone=.04))
    return draw(parts, 64, 64, 48, marks=marks, seed=5300, run=True)


def rib_wall(shape, t, col, row):
    """raw flesh held by ribs"""
    beat = .02 * math.sin(2 * math.pi * t / G.PHASES)
    ox, oy = col * 32 - 32, row * 32 - 32
    f0 = box(32, 64, 32, 64, 0, 30, 0)

    def skin(x, y, z):
        gx, gy = (x + ox) * math.pi / 16, (y + oy) * math.pi / 16
        return f0(x, y, z) + .8 * np.sin(gx * 2 + z * .35) * np.sin(gy * 3 + z * .5) + .5 * np.sin(gx * 5 + gy * 4 - z * .4)

    def paint(x, y, z, tone):
        gx, gy = (x + ox) * math.pi / 16, (y + oy) * math.pi / 16
        string = np.sin(gx * 6 + z * .8 + 1.5 * np.sin(gy * 2)) * .06 + np.sin(gy * 7 - z * .6) * .05
        return tone - .10 + string + beat - np.where(z < 3, .14, 0)
    parts = [Part(skin, 'flesh', paint=paint, shine=.12)]
    bone = []
    along_x, along_y = shape in ('h', 'corner', 'pole'), shape in ('v', 'corner', 'pole')
    if along_x:
        for k in range(4):
            x = 36 + k * 8
            bone.append(curve([(x, 40, 31.5), (x, 54, 32.4), (x, 62, 30), (x, 65, 24), (x + .4, 65.2, 12), (x + .8, 64.6, 3)], 1.7, 1.0))
    if along_y:
        for k in range(4):
            y = 36 + k * 8
            bone.append(curve([(40, y, 31.5), (54, y, 32.4), (62, y, 30), (65, y, 24), (65.2, y + .4, 12), (64.6, y + .8, 3)], 1.7, 1.0))
    if along_x:
        bone.append(rod((32, 40, 31.5), (64, 40, 31.5), 2.2))
    if along_y:
        bone.append(rod((40, 32, 31.5), (40, 64, 31.5), 2.2))
    for f in bone:
        parts.append(Part(f, 'bone', tone=-.02))
    if shape == 'pole':
        parts.append(Part(ball(48, 48, 36, 8, 1, 1, .9), 'bone', tone=.02))
        parts += [Part(ball(51.6, 55.0, 37, 2.2), 'flesh', tone=-.6), Part(ball(55.4, 51.4, 37, 2.2), 'flesh', tone=-.6)]
    return draw(parts, 64, 64, 48, seed=5400, run=True)


def astral_wall(shape, t, col, row):
    """white marble with a gold crown"""
    ox, oy = col * 32, row * 32

    def paint(x, y, z, tone):
        south = y > 63.4
        a = np.where(south, x - 32 + ox, y - 32 + oy)
        k = (z // 10).astype(int)
        joint = ((a + k * 8) % 16 < 1) | (z % 10 < 1)
        edge = ((a + k * 8) % 16 >= 1) & ((a + k * 8) % 16 < 2) | (z % 10 >= 9)
        t_ = tone + ((a + k * 8) // 16 * 37 % 5 - 2) * .018
        side = z < 29.5
        u, v = (x - 32) % 32, (y - 32) % 32
        p, q = (v, u) if shape == 'h' else (u, v)
        inlay = (np.abs(p - 15) < 1.1) if shape in 'hv' else (np.abs(np.abs(u - 15) + np.abs(v - 15) - 8) < 1.1)
        seam = (q < 1) if shape in 'hv' else (u < 0)
        t_ = np.where(~side & (p > 3) & (p < 28), t_ - .15, t_)
        t_ = np.where(~side & (inlay | seam), t_ - .24, t_)
        return np.where(side & joint, t_ - .26, np.where(side & edge, t_ + .09, t_))
    parts = [Part(box(32, 64, 32, 64, 0, 30), 'white', paint=paint, tone=.04)]
    trim = lambda x, y, z, q: q + .12 * np.sign(np.sin((x + y) * math.pi / 2))
    parts.append(Part(box(32, 64.8, 32, 64.8, 26, 29), 'gold', paint=trim, tone=.05))
    parts.append(Part(box(32, 64.6, 32, 64.6, 0, 3), 'white', tone=-.06))
    if shape == 'pole':
        parts.append(Part(box(34, 62, 34, 62, 30, 34, 1), 'white', tone=.06))
        parts.append(Part(ball(48, 48, 41, 7.5), 'gold', shine=.3))
    return draw(parts, 64, 64, 56, seed=5500, run=True)


WALLS = {'obsidian': obsidian_wall, 'rib': rib_wall, 'astral': astral_wall}


# ----------------------------------------------------------------------------------------------------------------- the abyss: decoration
def skull(cx, cy, z, s=1.0, turn=0.0):
    """a skull that looks to the south east of the picture"""
    ca, sa = math.cos(turn), math.sin(turn)

    def at(a, b):                              # a to its front, b to its side
        fx, fy = .55, .84
        fx, fy = fx * ca - fy * sa, fx * sa + fy * ca
        return cx + (fx * a - fy * b) * s, cy + (fy * a + fx * b) * s
    p = [Part(ball(cx, cy, z + 5 * s, 5.6 * s, 1, 1, .92), 'bone', tone=.02)]
    jx, jy = at(3.6, 0)
    p.append(Part(ball(jx, jy, z + 2.2 * s, 3.3 * s, 1, 1, .8), 'bone', tone=-.02))
    for side in (-2.1, 2.1):
        ex, ey = at(4.9, side)
        p.append(Part(ball(ex, ey, z + 5.4 * s, 1.75 * s), 'bone', tone=-1))
    nx, ny = at(6.3, 0)
    p.append(Part(ball(nx, ny, z + 3.0 * s, .9 * s), 'bone', tone=-1))
    return p


def skull_one(t):
    return draw(skull(50, 52, 0, 1.0) + [Part(rod((40, 58, 1.4), (47, 61, 1.4), 1.1), 'bone'), Part(ball(39.6, 57.6, 1.5, 1.8), 'bone')], 64, 64, 30)


def skull_heap(t):
    p = skull(42, 50, 0, 1.0, .5) + skull(54, 48, 0, .95, -.3) + skull(49, 57, 0, 1.0, .1) + skull(49, 51, 7, 1.0, .2)
    p += [Part(rod((36, 57, 1.4), (44, 62, 1.4), 1.2), 'bone'), Part(rod((58, 56, 1.4), (61, 49, 2.4), 1.2), 'bone')]
    return draw(p, 64, 64, 40)


def spikes(t, rusty=0):
    p = []
    r = np.random.RandomState(6100 + rusty)
    for j in range(2):
        for i in range(2):
            x, y = 40 + i * 14 + r.uniform(-1, 1), 41 + j * 14 + r.uniform(-1, 1)
            hgt = r.uniform(13, 18)
            p.append(Part(post(x, y, 0, 1.6, 4.4), 'iron', tone=-.10))
            p.append(Part(post(x, y, 1, hgt, 2.8, .3, sides=4), 'rust' if (i + j + rusty) % 2 else 'iron', tone=.05,
                          paint=lambda x, y, z, q, hh=hgt: np.where(z > hh * .72, q + .18, q)))
    return draw(p, 64, 64, 30)


def claw_marks(t):
    """three cuts torn in the floor, embers at the bottom"""
    img = np.zeros((32, 32, 4), np.uint8)
    v, u = np.mgrid[0:32, 0:32]
    for k, (x, y, n) in enumerate(((5, 9, 17), (10, 5, 21), (17, 4, 16))):
        d, a = ((u - x) - (v - y) * .72), (v - y)
        wide = 2.6 * np.sin(np.clip(a / n, 0, 1) * math.pi) + .3
        on = (a >= 0) & (a <= n) & (np.abs(d) < wide)
        img[on] = (*G.BASALT[0], 255)
        lip = on & (d < -wide + 1.1)
        img[lip, :3] = G.BASALT[5]
        core = on & (np.abs(d) < wide - 1.4)
        img[core, :3] = G.pick(G.EMBER, .30 + .16 * math.sin(2 * math.pi * (t / G.PHASES + k / 3)) + .10 * np.sin(a[core] * .8))
    return img


def gibbet(t):
    """a gallows of chain with a hanging cage, embers in it"""
    sw = 1.6 * math.sin(2 * math.pi * t / G.PHASES)
    bx, by, top = 84, 82, 58
    p = [Part(box(76, 92, 74, 90, 0, 3, 1), 'iron', tone=-.06), Part(rod((bx, by, 3), (bx, by, top), 2.2), 'iron'),
         Part(rod((bx, by, top - 4), (bx - 26, by, top - 4), 1.9), 'iron', tone=.05), Part(rod((bx, by, 38), (bx - 14, by, top - 5), 1.3), 'iron'),
         Part(post(bx, by, top, top + 8, 2.4, .3, sides=4), 'iron', tone=.1)]
    cx, cy, cz = bx - 24 + sw, by, 22
    for k in range(4):
        p.append(Part(ring(bx - 24 + sw * (3 - k) / 4, cy, 40 + k * 4, 1.7, .7, 'y' if k % 2 else 'x'), 'iron', tone=.08))
    p.append(Part(ring(cx, cy, cz - 7, 6.4, 1.0), 'iron', tone=.02))
    p.append(Part(ring(cx, cy, cz + 3, 6.8, .9), 'iron', tone=.02))
    for k in range(8):
        a = 2 * math.pi * k / 8
        p.append(Part(curve([(cx + 6.4 * math.cos(a), cy + 6.4 * math.sin(a), cz - 7), (cx + 6.8 * math.cos(a), cy + 6.8 * math.sin(a), cz + 3),
                             (cx + 4 * math.cos(a), cy + 4 * math.sin(a), cz + 11), (cx, cy, cz + 14)], .75), 'iron', tone=.02))
    p += [Part(ball(cx, cy, cz - 4.5, 4.4, 1, 1, .7), 'ember', glow=True,
               paint=lambda x, y, z, q: .30 + .20 * np.sin(x * 1.3 + y * 1.7) + .16 * math.sin(2 * math.pi * t / G.PHASES))]
    p += skull(cx + .5, cy + .5, cz - 3, .72)
    return draw(p, 96, 96, 72)


def brazier_abyss(t):
    p = [Part(post(48, 48, 0, 2.5, 7), 'iron', tone=-.05), Part(post(48, 48, 2, 14, 2.2), 'iron'), Part(post(48, 48, 13, 20, 4, 9), 'iron'),
         Part(ring(48, 48, 20, 8.8, 1.3), 'iron', tone=.1)]
    p += [Part(post(48 + 8.6 * math.cos(a), 48 + 8.6 * math.sin(a), 19, 27, 1.6, .2), 'bone') for a in (0, math.pi / 2, math.pi, 1.5 * math.pi)]
    p += [Part(ball(48, 48, 18, 7, 1, 1, .5), 'ember', glow=True, paint=lambda x, y, z, q: .35 + .25 * np.sin(x * 1.9) * np.sin(y * 1.7))]
    return draw(p + flame(48, 48, 20, 19, 4.2, t, 1), 64, 64, 48)


def anvil(t):
    p = [Part(box(39, 57, 41, 55, 0, 4, 1), 'iron', tone=-.08), Part(box(43, 53, 44, 52, 3, 10, 1), 'iron', tone=-.04),
         Part(box(37, 58, 41, 55, 10, 16, 1), 'iron', tone=.06), Part(rod((58, 48, 13), (66, 48, 13.5), 3.2, .6), 'iron', tone=.05),
         Part(rod((42, 50, 18), (54, 44, 18), 1.3), 'plank'), Part(box(38, 44, 46, 54, 16.2, 21, .6), 'iron', tone=.12)]
    heat = .5 + .3 * math.sin(2 * math.pi * t / G.PHASES)
    p.append(Part(box(50, 56, 46, 49, 16, 17.6), 'ember', glow=True, paint=lambda x, y, z, q: heat + .1 * np.sin(x * 2)))
    return draw(p, 64, 64, 34)


def egg_cluster(t):
    beat = 1 + .05 * math.sin(2 * math.pi * t / G.PHASES)
    p = [Part(rough(ball(48, 50, 0, 13, 1, .85, .28), 1.2, 6201), 'flesh', tone=-.12)]
    for x, y, r, k in ((43, 46, 5.2, 0), (53, 45, 4.6, .3), (48, 54, 5.8, .6), (57, 53, 3.8, .1), (39, 54, 3.8, .8)):
        b = r * (1 + .06 * math.sin(2 * math.pi * (t / G.PHASES + k)))
        p.append(Part(ball(x, y, r * .8, b, .92, .92, 1.15), 'spawn', shine=.5, paint=lambda x_, y_, z_, q, cx=x, cy=y, rr=r: q - .16 * (np.hypot(x_ - cx - 1, y_ - cy - 1) < rr * .5)))
    del beat
    return draw(p, 64, 64, 26)


def maw(t):
    """a mouth in the floor that opens and shuts"""
    o = .62 + .38 * math.sin(2 * math.pi * t / G.PHASES)
    p = [Part(rough(cut(ball(46, 47, 0, 15, 1, 1, .42), ball(46, 47, 5, 8 + 1.5 * o, 1, 1, 1.6)), 1.0, 6301), 'flesh', tone=.02, shine=.2),
         Part(ball(46, 47, -4, 11, 1, 1, .4), 'flesh', tone=-.5)]
    for k in range(10):
        a = 2 * math.pi * k / 10
        ca, sa = math.cos(a), math.sin(a)
        r0, r1 = 10.2, 10.2 - 5.2 * (1 - o * .75)
        p.append(Part(rod((46 + r0 * ca, 47 + r0 * sa, 4), (46 + r1 * ca, 47 + r1 * sa, 9.5 + o * 1.5), 1.7, .3), 'bone', tone=.08))
    return draw(p, 64, 64, 26)


def bone_idol(t):
    """a totem of vertebrae and horns with burning eyes"""
    p = [Part(box(39, 59, 41, 59, 0, 4, 1), 'obsid', tone=.04), Part(box(42, 56, 43, 56, 4, 7, 1), 'obsid', tone=.08)]
    for k in range(4):
        p.append(Part(post(49, 50, 7 + k * 4.4, 10.6 + k * 4.4, 4.2 - k * .3), 'bone', tone=-.02 if k % 2 else -.10))
        p.append(Part(rod((43, 50, 9 + k * 4.4), (55, 50, 9 + k * 4.4), 1.2), 'bone', tone=-.05))
    p += skull(49, 50, 25, 1.25, 0)
    for s in (-1, 1):
        p.append(Part(curve([(49 + s * 5 * .84, 50 - s * 5 * .55, 34), (49 + s * 11 * .84, 50 - s * 11 * .55, 37), (49 + s * 13 * .84, 50 - s * 13 * .55, 45)], 2.0, .4), 'bone', tone=-.06))
    glow = .6 + .3 * math.sin(2 * math.pi * t / G.PHASES)
    for side in (-2.6, 2.6):
        ex, ey = 49 + .55 * 7.9 - .84 * side, 50 + .84 * 7.9 + .55 * side
        p.append(Part(ball(ex, ey, 31.7, 1.5), 'ember', glow=True, paint=lambda x, y, z, q: q * 0 + glow))
    return draw(p, 64, 64, 60)


def hell_gate(t):
    """the lord's jaw over a passage: two tusks and a horned skull from tile to tile; stands on the last tile, reaches one to the west"""
    p = []
    for x in (36, 92):
        p.append(Part(rough(box(x - 5, x + 5, 74, 88, 0, 9, 2), .8, 6401), 'obsid', tone=.04))
        inward = 1 if x < 60 else -1
        p.append(Part(curve([(x, 81, 6), (x - inward * 2, 81, 18), (x + inward * 1, 81, 29), (x + inward * 8, 81, 36)], 5, 3), 'bone', tone=-.10))
    cx, cy, cz = 64, 82, 40
    p.append(Part(rough(ball(cx, cy, cz + 3, 13, 1.35, .8, .9), .7, 6402, 9), 'bone', tone=.06))
    p.append(Part(rough(box(cx - 11, cx + 11, cy - 2, cy + 11, cz - 9, cz + 1, 3), .5, 6403), 'bone', tone=.10))
    for s in (-1, 1):
        p.append(Part(ball(cx + s * 7, cy + 10, cz + 4, 3.8, 1.2, 1, .8), 'bone', tone=-1))
        glow = .62 + .3 * math.sin(2 * math.pi * (t / G.PHASES + .15 * s))
        p.append(Part(ball(cx + s * 7, cy + 12, cz + 4, 2.2, 1.2, 1, .8), 'ember', glow=True, paint=lambda x, y, z, q, g=glow: q * .3 + g))
        p.append(Part(curve([(cx + s * 13, cy, cz + 9), (cx + s * 24, cy, cz + 11), (cx + s * 29, cy, cz + 20), (cx + s * 26, cy, cz + 28)], 4.2, .6), 'bone', tone=.0,
                      paint=lambda x, y, z, q: q + .10 * np.sign(np.sin((x + z) * 1.5))))
        p.append(Part(rod((cx + s * 2.2, cy + 12, cz - 1), (cx + s * 1.6, cy + 12.4, cz + 2.6), 1.0), 'bone', tone=-1))
    for k in range(7):
        x = cx - 9 + k * 3
        p.append(Part(post(x, cy + 9.5, cz - 14 - (3 if k in (0, 6) else 0), cz - 8, .3, 1.8), 'bone', tone=.10))
    return draw(moved(p, 32, 0), 160, 96, 80)


def lava_vent(t):
    """a small cone that spits"""
    p = [Part(rough(cut(post(48, 49, 0, 13, 15, 6), post(48, 49, 6, 20, 3.4, 5)), 1.3, 6501), 'obsid', tone=.0),
         Part(ball(48, 49, 9, 4.6, 1, 1, .5), 'ember', glow=True, paint=lambda x, y, z, q: .65 + .25 * math.sin(2 * math.pi * t / G.PHASES) + q * 0)]
    for k in range(4):
        q = ((t / G.PHASES + k / 4) % 1)
        a = 2 * math.pi * k / 4 + .6
        r = 11 * q
        z = 11 + 46 * q * (1 - q) * 1.3
        p.append(Part(ball(48 + r * math.cos(a), 49 + r * math.sin(a), z, 1.9 * (1 - .5 * q)), 'ember', glow=True, paint=lambda x, y, zz, w, qq=q: w * 0 + .95 - .75 * qq))
    for a in (.4, 2.3, 4.1):
        p.append(Part(curve([(48 + 5 * math.cos(a), 49 + 5 * math.sin(a), 13), (48 + 10 * math.cos(a), 49 + 10 * math.sin(a), 6.5), (48 + 15 * math.cos(a + .2), 49 + 15 * math.sin(a + .2), .4)], 1.5, 2.0),
                      'ember', glow=True, paint=lambda x, y, z, q: .22 + .035 * z + .14 * np.sin(z * .9 + 2 * math.pi * t / G.PHASES)))
    return draw(p, 64, 64, 40)


def rib_arch(t):
    """the ribs of something large that died here"""
    p = [Part(rod((14, 40, 2), (84, 58, 2), 3.0, 2.0), 'bone', tone=-.12)]
    for k in range(5):
        x, y = 22 + k * 13, 42 + k * 3.4
        hgt = (24, 30, 32, 28, 20)[k]
        for s in (-1, 1):
            p.append(Part(curve([(x, y, 3), (x + s * 3, y + s * 13, hgt * .45), (x + s * 2, y + s * 13, hgt * .8), (x, y + s * 5, hgt)], 2.1, .7), 'bone', tone=-.03))
    return draw(p, 96, 64, 46)


# ----------------------------------------------------------------------------------------------------------------- the astral heaven: decoration
def column(t):
    p = [Part(box(36, 60, 36, 60, 0, 4, 1), 'white', tone=.02), Part(ring(48, 48, 5.5, 7.6, 1.8), 'gold', shine=.2),
         Part(post(48, 48, 4, 44, 7.4, 6.4, flute=1.1), 'white', tone=-.02), Part(ring(48, 48, 43.5, 6.6, 1.7), 'gold', shine=.2),
         Part(box(38, 58, 38, 58, 45, 50, 1), 'white', tone=.08)]
    return draw(moved(p, 32, 32), 96, 96, 60)


def broken_column(t):
    cap = lambda x, y, z: z - 15 - 3.0 * np.sin(x * .8) - 2.0 * np.sin(y * 1.1)
    p = [Part(box(36, 60, 36, 60, 0, 4, 1), 'white', tone=.02), Part(ring(48, 48, 5.5, 7.6, 1.8), 'gold', shine=.2),
         Part(both(post(48, 48, 4, 24, 7.4, flute=1.1), cap), 'white', tone=-.02), Part(rough(ball(60, 58, 1, 3), .6, 1), 'white'), Part(rough(ball(38, 61, 1, 2.2), .5, 2), 'white')]
    return draw(p, 64, 64, 36)


def throne(t):
    """the seat of dawn: three steps, a high back with wings of gold, a pane of light"""
    p = []
    for k, m in enumerate((0, 6, 12)):
        p.append(Part(box(40 + m, 94 - m * .55, 44 + m * .4, 94 - m, k * 4, k * 4 + 4, 1), 'white', tone=.03 * k))
    x0, x1, y0, y1, z0 = 55, 79, 54, 76, 12
    p += [Part(box(x0, x1, y0, y1, z0, z0 + 8, 1), 'white', tone=-.05), Part(box(x0 + 2, x1 - 2, y0 + 4, y1 + .6, z0 + 8, z0 + 10.5, 1), 'sky', tone=.05),
          Part(box(x0, x1, y0 - 2, y0 + 4, z0, z0 + 34, 1), 'white', tone=.02),
          Part(box(x0 - 2, x0 + 2.5, y0 + 2, y1 + 1, z0, z0 + 15, 1), 'gold', shine=.2), Part(box(x1 - 2.5, x1 + 2, y0 + 2, y1 + 1, z0, z0 + 15, 1), 'gold', shine=.2)]
    glow = .10 * math.sin(2 * math.pi * t / G.PHASES)
    p.append(Part(box(x0 + 4, x1 - 4, y0 + 3.6, y0 + 4.8, z0 + 12, z0 + 30), 'sky', glow=True, paint=lambda x, y, z, q: .52 + glow + .22 * (((x + z * 1.0 - t * 24 / G.PHASES) % 24) < 5) + .008 * (z - 20)))
    cx, cy, cz = (x0 + x1) / 2, y0 + 1, z0 + 36
    p.append(Part(ring(cx, cy, cz + 4, 5.4, 1.5, 'y'), 'gold', shine=.3, tone=.08))
    for s in (-1, 1):
        for k in range(8):
            a = math.radians(20 + k * 12)
            ln = 25 - abs(k - 4) * 1.5
            bx, bz = cx + s * 9, z0 + 25 + k * .9
            p.append(Part(rod((bx, cy - 1 - k * .35, bz), (bx + s * ln * math.cos(a), cy - 1 - k * .35, bz + ln * math.sin(a)), 2.5, 1.0), 'gold', tone=.10 - .035 * (k % 3), shine=.1))
    return draw(moved(p, 32, 32), 128, 128, 84)


def lectern(t):
    p = [Part(post(50, 52, 0, 3, 7.5), 'white', tone=.02), Part(post(50, 52, 2, 16, 2.0), 'gold', shine=.2), Part(ring(50, 52, 9, 2.4, 1.2), 'gold', tone=.1)]
    tilt = lambda y: 18 - (y - 52) * .45

    def slab(x0, x1, y0, y1, lift, thick):
        return lambda x, y, z: box(x0, x1, y0, y1, -thick, 0)(x, y, (z - tilt(y) - lift)) * .85
    p += [Part(slab(39, 61, 45, 59, 0, 2), 'gold', shine=.1), Part(slab(40.5, 49.7, 46, 58, 2, 2), 'white', tone=.12), Part(slab(50.3, 59.5, 46, 58, 2, 2), 'white', tone=.12)]
    turn = (t / G.PHASES)

    def paint(x, y, z, q):
        line = ((y.astype(int) % 3) == 0) & (np.abs(x - 50) > 2) & (np.abs(x - 50) < 8)
        return np.where(line, q - .22, q)
    p[-1].paint = p[-2].paint = paint
    p.append(Part(slab(49.2, 50.8, 45, 61, 2.6, 2), 'sky', tone=.1))
    p.append(Part(ball(50 + 7 * math.cos(2 * math.pi * turn), 52 + 5 * math.sin(2 * math.pi * turn), 30 + 1.5 * math.sin(4 * math.pi * turn), 1.7), 'sky', glow=True, paint=lambda x, y, z, q: q * 0 + .95))
    return draw(p, 64, 64, 40)


def bench(t, axis='h'):
    def sw(f):
        return f if axis == 'h' else (lambda x, y, z: f(y, x, z))
    p = [Part(sw(box(33, 63, 42, 56, 8, 12, 1.5)), 'white', tone=.05)]
    for x in (38, 58):
        p.append(Part(sw(box(x - 2, x + 2, 44, 54, 0, 8, 1)), 'gold', tone=-.02, shine=.1))
    p.append(Part(sw(box(34, 62, 55, 56.6, 8.5, 10.5)), 'gold', tone=.06))
    return draw(p, 64, 64, 24)


def fountain(t):
    """water that rises from a marble bowl"""
    cx, cy = 62, 62
    p = [Part(post(cx, cy, 0, 5, 27), 'white', tone=-.03), Part(cut(post(cx, cy, 4, 12, 24, 26), post(cx, cy, 8, 20, 22)), 'white', tone=.02),
         Part(ring(cx, cy, 12, 24.2, 2.0), 'gold', shine=.2, tone=.05)]
    ph = 2 * math.pi * t / G.PHASES

    def water(x, y, z, q):
        d = np.hypot(x - cx, y - cy)
        a = np.arctan2(y - cy, x - cx)
        return .50 + .17 * np.sin(d * .95 - ph * 1.0 * 1) + .08 * np.sin(a * 5 + d * .5 + ph) - .10 * (d > 19) + .12 * (d < 9)
    p.append(Part(post(cx, cy, 6, 9.6, 22.4), 'sky', glow=True, paint=water))
    p += [Part(post(cx, cy, 8, 24, 3.4, 2.4), 'white'), Part(cut(post(cx, cy, 23, 28, 4, 9.5), post(cx, cy, 26.5, 36, 8.2)), 'white', tone=.05), Part(ring(cx, cy, 28, 9.0, 1.2), 'gold', shine=.2),
          Part(post(cx, cy, 25, 27.4, 8.4), 'sky', glow=True, paint=lambda x, y, z, q: .70 + .15 * np.sin(np.hypot(x - cx, y - cy) * 1.3 - ph))]
    p.append(Part(post(cx, cy, 27, 37 + 2 * math.sin(ph), 1.8, .7), 'sky', glow=True, paint=lambda x, y, z, q: .75 + .2 * np.sin(z * .9 - ph * 1)))
    for k in range(8):
        a = 2 * math.pi * k / 8
        ca, sa = math.cos(a), math.sin(a)
        pts = [(cx + 9.2 * ca, cy + 9.2 * sa, 28.4), (cx + 12.0 * ca, cy + 12.0 * sa, 25), (cx + 13.4 * ca, cy + 13.4 * sa, 17), (cx + 14.0 * ca, cy + 14.0 * sa, 9)]
        p.append(Part(curve(pts, 1.1, .8), 'sky', glow=True, paint=lambda x, y, z, q, kk=k: .66 + .30 * np.sin(z * .8 + ph + kk)))
    return draw(p, 96, 96, 52)


def harp(t):
    """a harp no one plays; its strings answer the light"""
    y = 52
    p = [Part(box(34, 62, 45, 59, 0, 4, 1.2), 'white', tone=.02), Part(rod((38, y, 4), (37, y, 34), 2.2, 1.9), 'gold', shine=.2),
         Part(curve([(37, y, 34), (43, y, 38), (50, y, 34), (57, y, 35), (61, y, 31)], 2.2, 2.0), 'gold', shine=.2, tone=.06),
         Part(curve([(40, y, 5), (50, y, 11), (58, y, 20), (61, y, 31)], 3.0, 2.0), 'gold', tone=-.03, shine=.1), Part(ball(37, y, 37, 2.8), 'gold', shine=.3)]
    for k in range(5):
        x = 42 + k * 3.6
        lo = 6.8 + (x - 40) * .55 + max(0, x - 50) * .45
        hi = 36.5 - (1.5 if 1 < k < 4 else 0)
        shine = .72 + .24 * math.cos(2 * math.pi * (t / G.PHASES - k / 5))
        p.append(Part(rod((x, y, lo), (x, y, hi), .55), 'gold', glow=True, paint=lambda a, b, c, q, v=shine: q * 0 + v))
    return draw(p, 64, 64, 48)


def star_brazier(t):
    p = [Part(post(48, 48, 0, 3, 7), 'white'), Part(post(48, 48, 2, 17, 2.0), 'gold', shine=.2), Part(ring(48, 48, 10, 2.6, 1.2), 'gold', tone=.1),
         Part(post(48, 48, 16, 22, 3.4, 8), 'gold', shine=.2), Part(ring(48, 48, 22, 7.8, 1.2), 'gold', tone=.12)]
    return draw(p + flame(48, 48, 21, 18, 4.0, t, 2, blue=True), 64, 64, 48)


def angel(t):
    """a praying angel of marble with gold wing tips"""
    cx, cy = 80, 82
    p = [Part(box(68, 93, 70, 94, 0, 6, 1), 'white', tone=-.02), Part(box(67.4, 93.6, 69.4, 94.6, 5, 7), 'gold', tone=.02)]
    b = 7
    p += [Part(post(cx, cy, b, b + 22, 8, 4.6, flute=1.4), 'white', tone=-.01), Part(ball(cx, cy, b + 24, 5.6, 1.05, .8, 1.1), 'white', tone=.03),
          Part(ball(cx, cy + .5, b + 34, 4.0), 'white', tone=.06), Part(ball(cx, cy - 1.6, b + 34.5, 4.4), 'white', tone=-.08),
          Part(ring(cx, cy - 1, b + 41, 4.2, .9), 'gold', shine=.3, tone=.12)]
    for s in (-1, 1):
        p.append(Part(curve([(cx + s * 5, cy, b + 26), (cx + s * 6, cy + 4, b + 21), (cx + s * 1, cy + 7, b + 24)], 1.9, 1.3), 'white', tone=.05))
        for k in range(7):
            a = math.radians(-34 + k * 18)
            ln = 13 + k * 2.4
            x0, z0 = cx + s * 3, b + 24 + k * .5
            tip = (x0 + s * ln * math.cos(a), cy - 5 - k * .3, z0 + ln * math.sin(a))
            p.append(Part(rod((x0, cy - 4, z0), tip, 2.3, 1.2), 'white', tone=.05 - .04 * (k % 2)))
            p.append(Part(rod(tuple(.25 * np.array((x0, cy - 4, z0)) + .75 * np.array(tip)), tip, 1.8, 1.1), 'gold', tone=.05))
    return draw(p, 96, 96, 72)


def crystal(t):
    """a shard of sky that floats over its base"""
    ph = 2 * math.pi * t / G.PHASES
    z = 15 + 1.6 * math.sin(ph)
    p = [Part(post(48, 48, 0, 3, 8, 7, sides=6), 'white'), Part(ring(48, 48, 3.4, 5.4, 1.1), 'gold', shine=.2),
         Part(post(48, 48, z - 7, z, .4, 6, sides=5), 'sky', tone=-.12, shine=.3), Part(post(48, 48, z, z + 16, 6, .4, sides=5), 'sky', tone=.12, shine=.4)]
    for k in range(3):
        a = ph + 2 * math.pi * k / 3
        p.append(Part(ball(48 + 10 * math.cos(a), 48 + 10 * math.sin(a), z + 2 + 2 * math.sin(a * 1 + k), 1.4), 'sky', glow=True, paint=lambda x, y, zz, q: q * 0 + .9))
    return draw(p, 64, 64, 48)


def lily_urn(t):
    p = [Part(post(48, 50, 0, 3, 6), 'white'), Part(ball(48, 50, 9, 8, 1, 1, .95), 'white', tone=.02), Part(ring(48, 50, 9, 7.8, .9), 'gold', shine=.2), Part(cut(post(48, 50, 14, 19, 5, 7), post(48, 50, 17, 24, 5.4)), 'white', tone=.04)]
    for k in range(6):
        a = 2 * math.pi * k / 6 + .3
        x, y, z = 48 + 8 * math.cos(a), 50 + 8 * math.sin(a), 26 + 4 * math.sin(k * 2.1)
        p.append(Part(curve([(48, 50, 17), (48 + 4 * math.cos(a), 50 + 4 * math.sin(a), 23), (x, y, z)], 1.0), 'leaf'))
        if k % 2 == 0:
            for j in range(4):
                b = 2 * math.pi * j / 4 + a
                p.append(Part(rod((x, y, z), (x + 3.6 * math.cos(b), y + 3.6 * math.sin(b), z + 2.6), 1.5, .7), 'white', tone=.10))
            p.append(Part(ball(x, y, z + 2.2, 1.2), 'gold', tone=.2))
        else:
            p.append(Part(rod((48 + 3 * math.cos(a), 50 + 3 * math.sin(a), 19), (x * 1.0, y, z - 6), 2.2, .6), 'leaf', tone=.08))
    return draw(p, 64, 64, 46)


def dawn_gate(t):
    """an arch of gold and marble over a passage; stands on the last tile, reaches one to the west"""
    p = []
    for x in (37, 91):
        p += [Part(box(x - 6, x + 6, 75, 87, 0, 5, 1), 'white'), Part(post(x, 81, 4, 38, 4.4, flute=.8), 'white', tone=-.02), Part(ring(x, 81, 6, 4.6, 1.3), 'gold', shine=.2),
              Part(ring(x, 81, 37, 4.6, 1.3), 'gold', shine=.2), Part(box(x - 5.5, x + 5.5, 75.5, 86.5, 38, 42, 1), 'white', tone=.06)]
    p.append(Part(curve(arc((64, 81, 42), (1, 0, 0), (0, 0, 1), 27, 15, 0, 180, 14), 3.4), 'white', tone=.04))
    p.append(Part(curve(arc((64, 84.2, 42), (1, 0, 0), (0, 0, 1), 27, 15, 0, 180, 14), 1.3), 'gold', shine=.2, tone=.06))
    ph = 2 * math.pi * t / G.PHASES
    p.append(Part(ball(64, 82, 60, 4.6 + .4 * math.sin(ph)), 'sky', glow=True, paint=lambda x, y, z, q: q * .3 + .62 + .14 * math.sin(ph)))
    for k in range(8):
        a = 2 * math.pi * k / 8 + math.pi / 8
        p.append(Part(rod((64 + 6 * math.cos(a), 82, 60 + 6 * math.sin(a)), (64 + (12 if k % 2 else 9.5) * math.cos(a), 82, 60 + (12 if k % 2 else 9.5) * math.sin(a)), 1.4, .4), 'gold', shine=.2, tone=.1))
    return draw(moved(p, 32, 0), 160, 96, 84)


def bridge_posts(axis, mat):
    """the two posts that hold a bridge's rails at its end"""
    p = []
    for y in (36, 59):
        c = (48, y) if axis == 'h' else (y, 48)
        if mat == 'iron':
            p += [Part(post(*c, 0, 3, 4), 'iron', tone=-.08), Part(post(*c, 2, 15, 2.5, 2.0), 'iron'), Part(post(*c, 15, 22, 2.8, .3, sides=4), 'rust', tone=.08), Part(ring(*c, 8, 2.8, 1.0), 'iron', tone=.12)]
        else:
            p += [Part(box(c[0] - 4, c[0] + 4, c[1] - 4, c[1] + 4, 0, 3, 1), 'white'), Part(post(*c, 2, 14, 2.8, 2.4), 'white', tone=.04), Part(ring(*c, 13.5, 2.6, 1.0), 'gold', shine=.2), Part(post(*c, 14, 22, 3.0, .4), 'gold', shine=.2, tone=.06)]
    return draw(p, 64, 64, 28)


def feathers(t):
    p = []
    for x, y, a, ln in ((40, 44, .5, 13), (54, 50, 2.4, 12), (45, 57, 3.6, 10)):
        ca, sa = math.cos(a), math.sin(a)
        p.append(Part(rod((x - ca * ln / 2, y - sa * ln / 2, 1), (x + ca * ln / 2, y + sa * ln / 2, 1.6), 2.4, .8), 'white', tone=.05,
                      paint=lambda q, w, z, tn, cx=x, cy=y, c=ca, s=sa: np.where(np.abs(-(q - cx) * s + (w - cy) * c) < .5, tn - .24, tn)))
        p.append(Part(rod((x + ca * ln / 2, y + sa * ln / 2, 1.4), (x + ca * (ln / 2 + 4), y + sa * (ln / 2 + 4), 1.2), .6), 'gold'))
    return draw(p, 64, 64, 8)


# key -> (function, canvas in tiles, moves, kind, light, name, pt-BR name)
DECOR = {
    'ab_skull': (skull_one, 2, 2, False, 'decor', None, 'charred skull', 'crânio carbonizado'),
    'ab_skull_heap': (skull_heap, 2, 2, False, 'solid', None, 'heap of charred skulls', 'monte de crânios carbonizados'),
    'ab_spikes': (spikes, 2, 2, False, 'solid', None, 'iron spikes', 'espinhos de ferro'),
    'ab_spikes_rust': (lambda t: spikes(t, 1), 2, 2, False, 'solid', None, 'rusted spikes', 'espinhos enferrujados'),
    'ab_claws': (claw_marks, 1, 1, True, 'decor', None, 'smouldering claw marks', 'marcas de garra em brasa'),
    'ab_gibbet': (gibbet, 3, 3, True, 'tall', (4, 193), 'hanging cage', 'gaiola pendurada'),
    'ab_brazier': (brazier_abyss, 2, 2, True, 'solid', (7, 193), 'bone brazier', 'braseiro de osso'),
    'ab_anvil': (anvil, 2, 2, True, 'solid', (2, 193), 'torturer\'s anvil', 'bigorna do carrasco'),
    'ab_eggs': (egg_cluster, 2, 2, True, 'solid', None, 'pulsing eggs', 'ovos pulsantes'),
    'ab_maw': (maw, 2, 2, True, 'decor', None, 'hungry maw', 'bocarra faminta'),
    'ab_idol': (bone_idol, 2, 2, True, 'solid', (4, 193), 'bone idol', 'ídolo de ossos'),
    'ab_vent': (lava_vent, 2, 2, True, 'solid', (6, 193), 'spitting vent', 'respiradouro de lava'),
    'ab_ribs': (rib_arch, 3, 2, False, 'solid', None, 'ribs of a giant', 'costelas de um gigante'),
    'ab_posts_h': (lambda t: bridge_posts('h', 'iron'), 2, 2, False, 'decor', None, 'chain bridge posts', 'postes da ponte de correntes'),
    'ab_posts_v': (lambda t: bridge_posts('v', 'iron'), 2, 2, False, 'decor', None, 'standing chain bridge posts', 'postes da ponte de correntes em pé'),
    'ab_gate': (hell_gate, 5, 3, True, 'top', (5, 193), 'jaw gate', 'portão da mandíbula'),
    'as_column': (column, 3, 3, False, 'tall', None, 'astral column', 'coluna astral'),
    'as_column_broken': (broken_column, 2, 2, False, 'solid', None, 'broken astral column', 'coluna astral quebrada'),
    'as_throne': (throne, 4, 4, True, 'tall', (5, 17), 'throne of dawn', 'trono da aurora'),
    'as_lectern': (lectern, 2, 2, True, 'solid', (3, 17), 'lectern of the heavens', 'púlpito dos céus'),
    'as_bench_h': (lambda t: bench(t, 'h'), 2, 2, False, 'solid', None, 'marble bench', 'banco de mármore'),
    'as_bench_v': (lambda t: bench(t, 'v'), 2, 2, False, 'solid', None, 'long marble bench', 'banco de mármore comprido'),
    'as_fountain': (fountain, 3, 3, True, 'solid', (4, 17), 'fountain of light', 'fonte de luz'),
    'as_harp': (harp, 2, 2, True, 'solid', (2, 17), 'golden harp', 'harpa dourada'),
    'as_brazier': (star_brazier, 2, 2, True, 'solid', (7, 17), 'starfire brazier', 'braseiro de fogo estelar'),
    'as_angel': (angel, 3, 3, False, 'tall', None, 'praying angel', 'anjo em oração'),
    'as_crystal': (crystal, 2, 2, True, 'solid', (5, 17), 'floating sky shard', 'fragmento de céu flutuante'),
    'as_lilies': (lily_urn, 2, 2, False, 'solid', None, 'urn of lilies', 'urna de lírios'),
    'as_posts_h': (lambda t: bridge_posts('h', 'white'), 2, 2, False, 'decor', None, 'ivory bridge posts', 'postes da ponte de marfim'),
    'as_posts_v': (lambda t: bridge_posts('v', 'white'), 2, 2, False, 'decor', None, 'standing ivory bridge posts', 'postes da ponte de marfim em pé'),
    'as_gate': (dawn_gate, 5, 3, True, 'top', (6, 17), 'gate of dawn', 'portão da aurora'),
    'as_feathers': (feathers, 2, 2, False, 'decor', None, 'white feathers', 'penas brancas'),
}
