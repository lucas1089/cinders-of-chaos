#!/usr/bin/env python3
"""The pictures of the two rotten places of gen_rot_realms.py (O1170), the land of rot and the blighted crypt: grounds, edges, walls and
decoration drawn by code with the tools of realms_grounds.py (128 x 128 px pictures that wrap, cut in 4 x 4 tiles, loops of G.PHASES) and
realms_solids.py (solids in the game's own view). No art file is read.
"""
import math

import numpy as np

import realms_grounds as G
import realms_solids as S
from realms_solids import Part, arc, ball, box, both, curve, cut, draw, moved, post, ring, rod, rough

N, T, X, Y = G.N, G.T, G.X, G.Y
TAU = 2 * math.pi

MEAT = G.ramp('1b080d', '290c13', '371019', '45151e', '531b24', '63242b', '7a3335')
BLOOD = G.ramp('32020a', '4c040c', '66060f', '800a13', '9b111a', 'b92326', 'da4a40', 'f58a6c')
ASH = G.ramp('121317', '1c1e23', '282a30', '36383f', '474950', '5c5e64', '777878')
ROCK = G.ramp('0e0f16', '191b25', '272a37', '383c4c', '4e5366', '6b7085', '9297a8', 'bcc0c9')
ROOT = G.ramp('110a10', '1f141c', '30212b', '44323b', '5c484e', '7a6666', '9f8c84')
GORE = G.ramp('200509', '3c0a10', '5e1118', '84191f', 'ab2a29', 'cf4b3a', 'ec8361')
SORE = G.ramp('4a0f0a', '7d1c0e', 'b53415', 'e25a22', 'fa8a3c', 'ffbd72', 'ffe9b8')
SLATE = G.ramp('070b0a', '0d1412', '141e1a', '1d2a24', '28382f', '37493c', '4c604c', '6b8062')
ACID = G.ramp('0a2404', '124008', '1c620b', '2f8a10', '4fb518', '7cdc26', 'b4f547', 'eaffa0')
MOSS = G.ramp('07120b', '0b1e11', '102d18', '173f20', '20542a', '2e6d34', '478a41')
VINE = G.ramp('04100f', '081f1c', '0d322b', '14493a', '1f6447', '35845a', '62ab74')
PETAL = G.ramp('220a10', '3f141d', '62222a', '85383a', 'a8584d', 'c98468', 'e6b592')
BLOOM = G.ramp('3a0612', '680c1e', '99152b', 'c62a3b', 'e5545a', 'f78f86', 'ffd0be')
THORN = G.ramp('5b2a34', '8a4a50', 'b87a76', 'dcaea0', 'f4dccb')
S.RAMPS.update(rock=ROCK, root=ROOT, gore=GORE, sore=SORE, slate=SLATE, acid=ACID, moss=MOSS, vine=VINE, petal=PETAL, bloom=BLOOM, thorn=THORN, meat=MEAT, blood=BLOOD)
S.INK.update(rock='08090e', root='0a0509', gore='130206', sore='2c0605', slate='040706', acid='082003', moss='040a06', vine='020908', petal='14050a', bloom='240409',
             thorn='33141c', meat='0e0406', blood='200106')


# ----------------------------------------------------------------------------------------------------------------- grounds
def meat(t=0):
    """trodden dead meat: dark and flat, with thin creases"""
    v = .47 + .09 * G.smooth(7101, 6, 3) + .05 * G.smooth(7102, 32, 1) + G.clumps(7103) * .045
    out = G.pick(MEAT, v)
    for seed, g, keep in ((7104, 5, .60), (7105, 8, .30)):
        _f, gap, a, b, _x, _y = G.cells(seed, g, .47, warp=9.0)
        zone = G.smooth(seed + 9, 5) > -.12
        line = (gap < 1.15) & (G.pair_hash(a, b, 3) < keep) & zone
        G.lay(out, np.roll(np.roll(line, 1, 0), 1, 1) & ~line, MEAT[5])
        G.lay(out, line, MEAT[0])
    return out


def blood(t=0):
    """a deep red sea with slow ripples"""
    bend = .55 * G.smooth(7201, 4) + .16 * G.flow(7203, 8, t)
    row = Y * 9 / N + bend
    v = .52 + .05 * G.smooth(7205, 5) + .07 * G.smooth(7204, 11) + .060 * np.sin(TAU * (row + .5 * np.sin(TAU * (X * 4 / N) + 3 * G.smooth(7206, 4)) * .35)) + .10 * G.flow(7208, 16, t) + .07 * G.smooth(7209, 32, 1)
    out = G.pick(BLOOD[:6], v)
    crest = (v > .70) & (G.smooth(7210, 8) + .5 * G.flow(7211, 8, t) > .28)
    G.lay(out, crest, BLOOD[6])
    G.lay(out, crest & ~np.roll(crest, 1, 0) & (G.flow(7213, 8, t) > .35), BLOOD[7])
    return out


def ash(t=0):
    """bare grey rock with short cracks"""
    f1, gap, a, b, dx, dy = G.cells(7301, 6, .45, warp=7.0)
    tone = G.rng(7302).uniform(-.05, .06, 36)[a]
    grain = np.sin((X * .8 + Y * 2.1) * TAU / 32 + 2.6 * G.smooth(7303, 8)) * .035
    v = .47 + tone + .09 * G.smooth(7304, 6, 3) + grain + G.clumps(7305) * .05
    out = G.pick(ASH, v)
    line = (gap < 1.2) & (G.pair_hash(a, b, 4) < .55)
    G.lay(out, np.roll(np.roll(line, 1, 0), 1, 1) & ~line, ASH[5])
    G.lay(out, line, ASH[0])
    return out


def _net(seed, g, t, sway):
    """a Voronoi net whose seeds swing in place: distance to the seed, twice the way to the edge, the seed's number"""
    r = G.rng(seed)
    s = N / g
    pts = np.array([((i + .5 + (.25 if j % 2 else -.25) + r.uniform(-.17, .17)) * s, (j + .5 + r.uniform(-.17, .17)) * s) for j in range(g) for i in range(g)])
    ph = r.uniform(0, TAU, len(pts))
    pts = pts + sway * np.stack([np.cos(ph + TAU * t / G.PHASES), np.sin(ph + TAU * t / G.PHASES)], 1)
    dx = (X[..., None] - pts[:, 0] + N / 2) % N - N / 2
    dy = (Y[..., None] - pts[:, 1] + N / 2) % N - N / 2
    d = np.hypot(dx, dy)
    o = np.argsort(d, -1, kind='stable')[..., :2]
    q = np.take_along_axis(d, o, -1)
    vx, vy = (np.take_along_axis(k, o, -1) for k in (dx, dy))
    return q[..., 0], (q[..., 1] ** 2 - q[..., 0] ** 2) / np.maximum(np.hypot(vx[..., 0] - vx[..., 1], vy[..., 0] - vy[..., 1]), 1e-6), o[..., 0]


def acid(t=0):
    """thick acid: a skin of small bubbles with bright seams"""
    f1, gap, a = _net(7401, 14, t, .9)
    deep = .055 * G.smooth(7402, 5) + .06 * G.smooth(7406, 9) + .07 * G.flow(7403, 4, t)
    r = G.rng(7405)
    v = .34 + deep + r.uniform(-.06, .06, 196)[a] + .018 * f1
    v = np.where(gap < 1.7, .64 + deep * 1.5, np.where(gap < 3.0, v + .10, v))
    out = G.pick(ACID, v)
    ph = r.uniform(0, 1, 196)[a]
    spark = (f1 < 1.1) & (r.uniform(0, 1, 196)[a] < .22) & (G.wave(ph, t) > .1)
    G.lay(out, spark, ACID[7])
    return out


def flags(t=0):
    """the crypt's square slabs, a tile each, worn and cracked"""
    u, v0 = X % T, Y % T
    k = (Y // T) * 4 + X // T
    r = G.rng(7501)
    v = .33 + r.uniform(-.055, .055, 16)[k] + .05 * G.smooth(7502, 8, 3) + G.clumps(7503) * .04
    out = G.pick(SLATE, v)
    _f, gap, a, b, _x, _y = G.cells(7504, 6, .47, warp=8.0)
    crack = (gap < 1.1) & (G.pair_hash(a, b, 2) < .34)
    G.lay(out, np.roll(np.roll(crack, 1, 0), 1, 1) & ~crack, SLATE[4])
    G.lay(out, crack, SLATE[0])
    G.lay(out, (u == 1) | (v0 == 1), G.pick(SLATE, v + .10))
    G.lay(out, (u == 31) | (v0 == 31), G.pick(SLATE, v - .10))
    G.lay(out, (u == 0) | (v0 == 0), SLATE[0])
    chip = ((u < 4) | (u > 28)) & ((v0 < 4) | (v0 > 28)) & (G.smooth(7506, 32, 1) > .45)
    G.lay(out, chip, SLATE[1])
    return out


def cobble(t=0):
    """broken paving round the pools: many-sided stones"""
    f1, gap, a, b, dx, dy = G.cells(7601, 11, .45, warp=1.5)
    h = np.minimum(gap, 3.4)
    v = .40 + G.rng(7602).uniform(-.08, .09, 121)[a] + G.slope(h) * .045 + .05 * G.smooth(7603, 8) + G.clumps(7604) * .04
    v = np.where(gap < 1.5, .04, np.where(gap < 2.5, np.minimum(v, .24), v))
    return G.pick(SLATE, v)


def moss(t=0):
    """a mat of dark leaves"""
    r = G.rng(7701)
    v = np.full((N, N), .12)
    for _ in range(620):
        x, y, a, ln = r.uniform(0, N), r.uniform(0, N), r.uniform(0, TAU), r.uniform(3, 6)
        dx, dy = (X - x + N / 2) % N - N / 2, (Y - y + N / 2) % N - N / 2
        p, q = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        m = (np.abs(p) < ln) & (np.abs(q) < 1.9 * (1 - (p / ln) ** 2) + .2)
        lit = r.uniform(.28, .56)
        v[m] = (lit + np.where(np.abs(q) < .5, .14, 0) - .10 * (dx + dy) / ln)[m]
    return G.pick(MOSS, v + .10 * G.smooth(7702, 4))


GROUNDS = {'meat': meat, 'blood': blood, 'ash': ash, 'acid': acid, 'flags': flags, 'cobble': cobble, 'moss': moss}

# family -> seed, mean depth, amplitude, puff (realms_grounds.EDGES)
G.EDGES.update(meat=(7801, 12, 5.0, 0), ash=(7811, 12, 4.0, 0), acid=(7821, 10, 4.5, 0), moss=(7831, 12, 6.0, 0), cobble=(7841, 11, 4.5, 0))


def border(fam, piece, pic, t=0):
    """RGBA 128 x 128: the ground's own picture in the piece's shape, its rim worked"""
    m = G.edge_mask(fam, piece)
    out = np.dstack([pic, np.where(m, 255, 0).astype(np.uint8)])
    rgb = out[..., :3]
    near = lambda n: ~G.inside_tiles(m, 0, -n) | ~G.inside_tiles(m, 0, n) | ~G.inside_tiles(m, -n, 0) | ~G.inside_tiles(m, n, 0)
    low = lambda n: ~G.inside_tiles(m, 0, n) | ~G.inside_tiles(m, n, 0)
    rim, band = m & near(1), m & near(2)
    if fam == 'meat':                                                   # a crust of clotted earth, embers of raw meat in it
        G.lay(rgb, m & near(3), G.pick(G.ramp('1c0a0b', '2d120f', '401a13'), .5 + .45 * G.smooth(7802, 32, 1)))
        G.lay(rgb, band & (G.smooth(7803, 16) > .30), GORE[4])
        G.lay(rgb, rim, G.ramp('0f0506')[0])
        G.lay(rgb, rim & (G.smooth(7804, 16) > .55), SORE[2])
    elif fam == 'ash':
        G.lay(rgb, m & low(3), G.pick(ASH, .24 + .10 * G.smooth(7812, 16)))
        G.lay(rgb, band & ~low(2), ASH[5])
        G.lay(rgb, rim, ASH[0])
    elif fam == 'acid':                                                 # the floor eaten away round it
        G.lay(rgb, m & near(3), G.pick(ACID, .60 + .22 * G.flow(7822, 8, t)))
        G.lay(rgb, band, ACID[1])
        G.lay(rgb, rim, SLATE[0])
    elif fam == 'moss':
        G.lay(rgb, band, G.pick(MOSS, .20 + .2 * G.smooth(7832, 32, 1)))
        G.lay(rgb, rim, MOSS[0])
    else:
        G.lay(rgb, band, SLATE[1])
        G.lay(rgb, rim, SLATE[0])
    out[~m] = 0
    return out


def pool_face(piece):
    """the crypt floor's side over an acid pool: worn courses, green light from below (realms_grounds.face in this place's stone)"""
    keep = G.MARBLE, G.GOLD
    G.MARBLE = G.ramp('0a0f0c', '141d16', '1d2a1f', '28392a', '354a34', '45603f', '5b7a4b')
    G.GOLD = G.ramp('0a0f0c', '1b261f', '2c3b30', '3d4f3f', '52674f', '6b8062', '8a9c7a')
    try:
        a = G.face(piece)
    finally:
        G.MARBLE, G.GOLD = keep
    return a


# ----------------------------------------------------------------------------------------------------------------- acid runnels on the floor, a tile each
RILLS = {'h': 'we', 'v': 'ns', 'nw': 'nw', 'ne': 'ne', 'sw': 'sw', 'se': 'se'}


def rill(kind, t):
    """a thin stream of acid from side to side of a tile; the ends of all kinds meet at the middle of a side"""
    v, u = np.mgrid[0:T, 0:T] + .5
    ends = {'w': (0, 16), 'e': (32, 16), 'n': (16, 0), 's': (16, 32)}
    a, b = (np.array(ends[c], float) for c in RILLS[kind])
    r = G.rng(7900 + len(kind) * 7 + ord(kind[0]) + ord(kind[-1]))
    best, along = np.full((T, T), 99.0), np.zeros((T, T))
    mid = (a + b) / 2 * .45 + np.array([16, 16]) * .55
    side = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a)
    wob = r.uniform(-2.4, 2.4, 3)
    for k in range(65):
        q = k / 64
        p = (1 - q) ** 2 * a + 2 * q * (1 - q) * (2 * mid - (a + b) / 2) + q * q * b
        p = p + side * sum(wob[i] * math.sin(math.pi * (i + 1) * q) for i in range(3)) * .8
        d = np.hypot(u - p[0], v - p[1]) - (.7 * math.sin(q * math.pi * 5) * math.sin(q * math.pi))
        m = d < best
        best[m], along[m] = d[m], q
    img = np.zeros((T, T, 4), np.uint8)
    img[best < 5.4] = (*SLATE[0], 255)
    img[(best < 5.4) & (best > 3.6) & (u + v < np.roll(u + v, 3, 0) + 0)] = (*SLATE[1], 255)
    core = best < 3.8
    img[core, :3] = G.pick(ACID, .62 - .10 * best + .20 * np.sin(TAU * (along * 2 - t / G.PHASES)))[core]
    return img


# ----------------------------------------------------------------------------------------------------------------- walls
def _lumps(seed, g, squash=1.0):
    """boulders: a net of points in space that wraps every 128 px of the map: (way to the seed, gap to the next, number)"""
    r = np.random.RandomState(seed)
    n = 128 // g
    pts = np.array([((i + r.uniform(.12, .88)) * 128 / n, (j + r.uniform(.12, .88)) * 128 / n, (k + r.uniform(.15, .85)) * g) for i in range(n) for j in range(n) for k in range(-1, 5)])

    def f(x, y, z):
        d = (((x[..., None] - pts[:, 0] + 64) % 128 - 64) ** 2 + ((y[..., None] - pts[:, 1] + 64) % 128 - 64) ** 2 + ((z[..., None] - pts[:, 2]) * squash) ** 2)
        o = np.argpartition(d, 1, -1)[..., :2]
        q = np.sqrt(np.take_along_axis(d, o, -1))
        first = q[..., 0] <= q[..., 1]
        return np.where(first, q[..., 0], q[..., 1]), np.abs(q[..., 1] - q[..., 0]), np.where(first, o[..., 0], o[..., 1])
    return f


def rock_wall(shape, t, col, row, gore=0.0):
    """a cliff of heaped boulders; gore: the share of them that is raw meat"""
    ox, oy = col * 32 - 32, row * 32 - 32
    net = _lumps(8101, 13, .8)
    core = box(34, 64, 34, 64, 0, 27, 3) if shape != 'pole' else box(33, 64, 33, 64, 0, 31, 4)
    if shape == 'h':
        core = box(20, 78, 34, 64, 0, 27, 3)
    elif shape == 'v':
        core = box(34, 64, 20, 78, 0, 27, 3)
    last = {}

    def skin(x, y, z):
        c = core(x, y, z)
        near = c < 6
        out = c - 0.0
        if near.any():
            d, gap, _n = net(x[near] + ox, y[near] + oy, z[near])
            out = out.astype(float)
            out[near] = c[near] - 3.6 * np.clip(1 - (d / 10.5) ** 2, 0, 1) - .5 * np.minimum(gap, 2) + 1.2
        return out * .75

    def paint(x, y, z, tone):
        d, gap, num = net(x + ox, y + oy, z)
        last['num'] = num
        q = tone + ((num * 37) % 11 - 5) * .014 + .05 * np.sin(x * .9 + z * 1.4 + num) - np.where(z < 5, .10, 0)
        return np.where(gap < 1.1, .05, np.where(gap < 2.2, q - .16, q))

    def marks(img, xx, yy, z, hit):
        if not gore:
            return
        on = hit >= 0
        _d, gap, num = net(xx[on] + ox, yy[on] + oy, z[on])
        red = (num * 53) % 100 < gore * 100
        val = img[on][:, :3].astype(int).sum(1) / 560
        px = img[on]
        px[red, :3] = G.pick(GORE[:6], np.clip(val[red] * .80 + .05, 0, .999))
        img[on] = px
    clip = both(skin, box(32, 72, 32, 72, -1, 60)) if shape != 'pole' else skin
    return draw([Part(clip, 'rock', paint=paint, shine=.10, tone=.03)], 64, 64, 46, marks=marks, seed=8110, run=True)


def root_wall(shape, t, col, row):
    """a low hedge of twisted roots and sinew with thorns of bone"""
    p = []
    r0 = np.random.RandomState(8200)
    ph = r0.uniform(0, TAU, (7, 3))
    arms = {'h': 'h', 'v': 'v', 'corner': 'hv', 'pole': 'hv'}[shape]
    for arm in arms:
        base = (col if arm == 'h' else row) * 32
        lo, hi = (30, 66) if shape in 'hv' else (46, 66)
        for k in range(7):
            pts = []
            for s in np.linspace(lo, hi, 10):
                w = (s + base) * TAU / 128
                off = 48 + 4.6 * math.sin(w * (2 + k % 3) + ph[k, 0]) + 1.6 * math.sin(w * 9 + ph[k, 1])
                zz = 3.4 + 2.0 * (k % 5) + 2.2 * math.sin(w * (3 + k % 2) + ph[k, 2])
                pts.append((s, off, max(zz, 1.6)) if arm == 'h' else (off, s, max(zz, 1.6)))
            sinew = k in (2, 5)
            p.append(Part(curve(pts, 1.7 if sinew else 2.6 - .1 * k), 'gore' if sinew else 'root', tone=.02 + .02 * (k % 3), shine=.25 if sinew else 0,
                          paint=lambda x, y, z, q, kk=k: q + .07 * np.sin((x + y) * 1.9 + kk) - np.where(z < 2, .1, 0)))
        r = np.random.RandomState(8210 + col + row * 4 + (50 if arm == 'v' else 0))
        for _ in range(3):
            s, side = r.uniform(lo + 4, hi - 5), r.choice([-1, 1])
            a, b = (s, 48 + side * 4, 9), (s + r.uniform(-3, 3), 48 + side * 10, 14 + r.uniform(0, 5))
            if arm == 'v':
                a, b = (a[1], a[0], a[2]), (b[1], b[0], b[2])
            p.append(Part(rod(a, b, 1.5, .3), 'bone', tone=.05))
    if shape == 'pole':
        for k in range(6):
            a = TAU * k / 6
            p.append(Part(curve([(48 + 10 * math.cos(a), 48 + 10 * math.sin(a), 1), (48 + 5 * math.cos(a + .6), 48 + 5 * math.sin(a + .6), 9),
                                 (48 + 4 * math.cos(a + 1.5), 48 + 4 * math.sin(a + 1.5), 18), (48 + 8 * math.cos(a + 2), 48 + 8 * math.sin(a + 2), 25)], 2.8, .6), 'gore' if k == 4 else 'root', tone=.02 * k))
    clip = box(32, 64.01, 0, 99, -9, 99) if shape == 'h' else box(0, 99, 32, 64.01, -9, 99) if shape == 'v' else None
    if clip:
        p = [Part(both(q.f, clip), q.mat, q.tone, q.paint, q.glow, q.shine) for q in p]
    return draw(p, 64, 64, 34, seed=8220, run=shape in 'hv')


def crypt_wall(shape, t, col, row):
    """dark dressed stone under a carved band"""
    ox, oy = col * 32, row * 32

    def paint(x, y, z, tone):
        south = y > 63.4
        a = np.where(south, x - 32 + ox, y - 32 + oy)
        k = (z // 8).astype(int)
        q = (a + k * 11) % 21.333
        side = z < 29.6
        joint = (q < 1) | (z % 8 < 1)
        lit = ~joint & ((q < 2) | (z % 8 >= 7))
        num = ((a + k * 11) // 21.333 + k * 5).astype(int)
        t_ = tone + ((num * 37) % 7 - 3) * .018 + .035 * np.sin(a * .7 + z * 1.3)
        frieze = side & (z > 21)
        curl = np.sin(a * TAU / 10.667) * 2.0 + 25.3
        t_ = np.where(frieze, tone - .02 + np.where(np.abs(z - curl) < 1.0, .20, np.where(np.abs(z - curl) < 2.0, -.16, 0)), np.where(side & joint, t_ - .22, np.where(side & lit, t_ + .07, t_)))
        u, v = (x - 32 + ox), (y - 32 + oy)
        p, w = (v % 32, u % 32) if shape == 'h' else (u % 32, v % 32)
        cut_ = ((w % 16 < 1) if shape in 'hv' else (u < -99)) | (np.abs(p - 5) < .8) | (np.abs(p - 26) < .8)
        crown = tone - .34 + .07 * np.sin(u * .9 + 2 * np.sin(v * .5)) * np.sin(v * .8) + ((w // 16 * 5 + (p > 5) * 3) % 4 - 1.5) * .025
        return np.where(~side, np.where(cut_, crown - .16, crown), t_)
    parts = [Part(box(32, 64, 32, 64, 0, 30), 'slate', paint=paint, tone=.03), Part(box(32, 65, 32, 65, 29, 31.5), 'slate', tone=.0, paint=paint),
             Part(box(32, 64.8, 32, 64.8, 19.6, 21.2), 'slate', tone=.10), Part(box(32, 65, 32, 65, 0, 3), 'slate', tone=-.04)]
    if shape == 'pole':
        parts += [Part(box(33, 63, 33, 63, 31, 35, 1), 'slate', tone=.10), Part(post(48, 48, 35, 44, 11, 1.0, sides=4), 'slate', tone=.06)]
    return draw(parts, 64, 64, 56, seed=8300, run=True)


WALLS = {'rock': rock_wall, 'gorerock': lambda *a: rock_wall(*a, gore=.42), 'root': root_wall, 'crypt': crypt_wall}


# ----------------------------------------------------------------------------------------------------------------- the land of rot: decoration
def beat(t, k=0.0):
    return math.sin(TAU * (t / G.PHASES + k))


def grown(parts, k, w, h, big_w, big_h):
    """the parts of a w x h px canvas k times as large on a big_w x big_h one, their south-east corner kept"""
    at = lambda x, y, z: (w - (big_w - x) / k, h - (big_h - y) / k, z / k)
    return [Part(lambda x, y, z, f=p.f: f(*at(x, y, z)) * k, p.mat, p.tone, p.paint and (lambda x, y, z, q, g=p.paint: g(*at(x, y, z), q)), p.glow, p.shine) for p in parts]


def boil(x, y, z, r, t, k=0.0, mat='sore'):
    """a swollen sore that beats: [parts]"""
    b = r * (1 + .06 * beat(t, k))
    return [Part(ball(x, y, z, r * 1.28, 1, 1, .62), 'gore', tone=-.08), Part(ball(x, y, z + r * .45, b, 1, 1, .95), mat, tone=.04 + .05 * beat(t, k), shine=.5)]


def rib_cage(t):
    """a bent spine with its ribs, a live heart where the breast was"""
    p, n = [], 8
    path = [(26 + 5.6 * k, 38 + 1.0 * k + .42 * (k - 4) ** 2 * .55, 14 + 15 * math.sin(math.pi * (k + 1.2) / (n + 2))) for k in range(n)]
    for k, (x, y, z) in enumerate(path):
        p.append(Part(ball(x, y, z, 3.0 - .1 * k), 'bone', tone=.05))
        p.append(Part(rod((x, y, z), (x - .6, y - 1.5, z + 5), 1.1, .4), 'bone', tone=.06))
        w = 12 * math.sin(math.pi * (k + 1.6) / (n + 2.4))
        for s in (-1, 1):
            p.append(Part(curve([(x, y, z), (x + 1.5, y + s * w * .8, z - 1), (x + 3, y + s * w, z * .55), (x + 3.4, y + s * w * .8, 1)], 1.35, .7), 'bone', tone=.0 if s > 0 else -.10))
    p.append(Part(curve(path, 1.8), 'gore', tone=-.05))
    p += boil(66, 50, 6, 6.4, t)
    p.append(Part(rough(ball(48, 50, -1, 20, 1.2, .7, .16), 1.0, 9101), 'gore', tone=-.18))
    return draw(grown(p, 1.4, 96, 64, 128, 96), 128, 96, 66)


def boils(t, small=False):
    p = [Part(rough(ball(48, 50, -1, 10 if small else 15, 1, .9, .2), 1.0, 9201), 'gore', tone=-.14)]
    spots = ((47, 48, 3.8, .35), (54, 52, 2.6, .75), (43, 55, 2.2, .05)) if small else ((43, 45, 6.6, 0), (55, 48, 6.0, .33), (46, 57, 5.6, .66))
    for x, y, r, k in spots:
        p += boil(x, y, 0, r, t, k)
        p.append(Part(both(ball(x + .5, y + .6, r * .45, r * 1.04, 1, 1, .95), box(x - 1.2, x + 1.2, y - 9, y + 9, 0, 40)), 'gore', tone=-.12) if not small else Part(ball(x, y, r * 1.2, .8), 'sore', tone=.4))
    return draw(p, 64, 64, 24) if small else draw(grown(p, 1.4, 64, 64, 96, 96), 96, 96, 34)


def husk(t):
    """the split shell of something that crawled here, sores inside"""
    p = [Part(rough(ball(50, 50, 6, 19, 1.35, .72, .55), .8, 9301, 9), 'gore', tone=-.10, shine=.35,
              paint=lambda x, y, z, q: np.where(np.sin((x - y * .3) * .62) > .82, q - .22, q) + .05 * np.sin(x * .5 + y * .9)),
         Part(rough(ball(27, 46, 6, 8.5, 1, 1, .8), .6, 9302), 'gore', tone=.06, shine=.35)]
    p = [Part(cut(p[0].f, ball(54, 57, 17, 9, 1.5, .8, .8)), p[0].mat, p[0].tone, p[0].paint, False, .35), p[1],
         Part(ball(54, 54, 8, 8, 1.4, .8, .5), 'sore', tone=-.22 + .06 * beat(t), glow=True, paint=lambda x, y, z, q: q * .5 + .20 + .10 * np.sin(x * .8) * np.sin(y * .9))]
    for k in range(5):
        x = 32 + k * 9
        for s in (-1, 1):
            p.append(Part(curve([(x, 50 + s * 9, 5), (x + 2, 50 + s * 16, 9), (x + 5 - 2 * k, 50 + s * 21, 1)], 1.5, .5), 'gore', tone=-.05))
    p += [Part(curve([(21, 48, 7), (14, 53, 9), (15, 59, 5)], 1.7, .4), 'bone'), Part(curve([(22, 41, 7), (14, 40, 10), (10, 45, 7)], 1.7, .4), 'bone')]
    p += boil(25, 45, 12, 3.4, t, .2) + boil(72, 47, 10, 3.0, t, .6)
    return draw(grown(p, 1.45, 96, 70, 128, 96), 128, 96, 46)


def wide_maw(t):
    """lips as long as a man that part and close"""
    o = .5 + .5 * beat(t)
    cx, cy, n = 47, 41, 22
    p = [Part(rough(ball(cx, cy, -2, 24, 1.12, .62, .16), .8, 9401), 'root', tone=-.02), Part(ball(cx, cy, 1.0, 17, 1.12, .34 + .16 * o, .12), 'gore', tone=-.62)]
    wide, tall = 19.5, 7.5 + 4.5 * o
    lip = [(cx + wide * math.cos(TAU * k / n), cy + tall * math.sin(TAU * k / n), 2.2) for k in range(n + 1)]
    p.append(Part(curve(lip, 2.7), 'gore', tone=.12, shine=.5))
    for k in range(18):
        a = TAU * (k + .5) / 18
        if abs(math.sin(a)) < .25:
            continue
        x, y = cx + (wide - 2) * math.cos(a), cy + (tall - 2) * math.sin(a)
        p.append(Part(rod((x, y, 4), (x, y - math.copysign(3.6 + 1.2 * (k % 2), math.sin(a)), 6.6), 1.35, .3), 'bone', tone=.14))
    return draw(grown(p, 1.3, 96, 64, 128, 96), 128, 96, 28)


def small_maw(t):
    o = .5 + .5 * beat(t, .3)
    cx, cy, n = 48, 49, 14
    lip = [(cx + 8.5 * math.cos(TAU * k / n), cy + (1.8 + 1.8 * o) * math.sin(TAU * k / n), 1.0) for k in range(n + 1)]
    p = [Part(ball(cx, cy, 0, 8, 1, .5, .1), 'gore', tone=-.6), Part(curve(lip, 1.8), 'gore', tone=.10, shine=.4)]
    p += [Part(rod((cx + s * 3.0, cy - 1.8 - o, 2), (cx + s * 3.0, cy + .2, 3.4), .9, .3), 'bone', tone=.12) for s in (-1.4, 0, 1.4)]
    return draw(p, 64, 64, 14)


def gullet(t):
    """a round throat in the ground with a ring of teeth"""
    o = .5 + .5 * beat(t)
    c = (47, 47)
    p = [Part(rough(cut(ball(*c, 0, 25, 1, 1, .34), ball(*c, 6, 13, 1, 1, 1.6)), 1.1, 9501), 'root', tone=.02),
         Part(ring(*c, 5.6, 14.5, 3.2), 'gore', tone=.10, shine=.45), Part(ball(*c, -5, 14, 1, 1, .3), 'gore', tone=-.62)]
    for k in range(14):
        a = TAU * k / 14
        ca, sa = math.cos(a), math.sin(a)
        r1 = 12.5 - 6.0 * (1 - .55 * o)
        p.append(Part(rod((c[0] + 13.4 * ca, c[1] + 13.4 * sa, 5.5), (c[0] + r1 * ca, c[1] + r1 * sa, 9.0 + 1.5 * o), 1.7, .3), 'bone', tone=.10))
    return draw(moved(p, 24, 24), 96, 96, 26)


def eye_stalk(t):
    s = 2.4 * beat(t)
    top = (49 + s, 47, 27)
    p = [Part(rough(ball(48, 50, 0, 8, 1, 1, .4), .8, 9601), 'gore', tone=-.10), Part(curve([(48, 50, 1), (45, 52, 9), (50 + s * .5, 50, 17), top], 3.6, 2.2), 'gore', tone=.02, shine=.3)]
    x, y, z = top
    p += [Part(ball(x, y, z + 5, 6.8), 'bone', tone=.18, shine=.4, paint=lambda a, b, c, q: q + .05 * np.sin(a * 2 + c * 3)),
          Part(ball(x + 2.0, y + 3.3, z + 7.2, 3.7), 'sore', tone=.02), Part(ball(x + 2.9, y + 5.0, z + 8.4, 2.2), 'gore', tone=-.8)]
    p += [Part(curve([(x - 5, y + 2, z + 2), (x - 6.6, y + 1, z + 7), (x - 3, y, z + 11.5)], 1.3, .5), 'gore', tone=.05), Part(curve([(x + 5, y - 2, z + 1), (x + 7, y - 3, z + 6)], 1.2, .4), 'gore', tone=.05)]
    return draw(p, 64, 64, 48)


def dead_tree(t, seed=1):
    """a leafless trunk, sores and sinew in its forks"""
    r = np.random.RandomState(9700 + seed)
    p = [Part(curve([(96, 98, 0), (97, 97, 14), (94, 98, 28), (96, 96, 40)], 6.0, 3.8), 'root', tone=.02, paint=lambda x, y, z, q: q + .09 * np.sin(np.arctan2(y - 97, x - 96) * 6 + z * .22))]
    for k in range(6):
        a = TAU * k / 6 + .3
        p.append(Part(curve([(96 + 4 * math.cos(a), 97 + 4 * math.sin(a), 5), (96 + 11 * math.cos(a), 97 + 11 * math.sin(a), 2), (96 + 17 * math.cos(a + .3), 97 + 17 * math.sin(a + .3), .6)], 2.8, .7), 'root', tone=-.02))
    for k in range(8):
        a, z0 = TAU * k / 8 + r.uniform(-.3, .3), r.uniform(20, 38)
        ln, up = r.uniform(16, 28), r.uniform(10, 24)
        q0 = np.array([96, 97, z0])
        q1 = q0 + [ln * .5 * math.cos(a), ln * .5 * math.sin(a), up * .6]
        q2 = q0 + [ln * math.cos(a + .25), ln * math.sin(a + .25), up]
        p.append(Part(curve([q0, q1, q2], 2.4, .6), 'root', tone=.04))
        for s in (-1, 1):
            b = a + s * r.uniform(.6, 1.1)
            p.append(Part(rod(q1, q1 + [9 * math.cos(b), 9 * math.sin(b), r.uniform(4, 10)], 1.2, .3), 'root', tone=.06))
    p += boil(98, 101, 30, 3.2, 0) + boil(94, 101, 13, 2.8, 0, .4)
    p.append(Part(curve([(99, 101, 1), (100, 102, 10), (97, 102, 20), (99, 100, 31)], 1.4, .9), 'gore', tone=.05, shine=.3))
    return draw(grown(p, 1.2, 128, 128, 160, 160), 160, 160, 88)


def sore_rock(t):
    p = [Part(rough(ball(47, 48, 5, 13, 1.05, .9, .95), 1.6, 9801, 9), 'rock', tone=-.03), Part(rough(ball(57, 55, 2, 7), 1.2, 9802), 'rock', tone=-.02)]
    for x, y, z, r, k in ((52, 57, 9, 3.4, 0), (45, 55, 16, 2.8, .4), (58, 58, 6, 2.5, .7), (41, 52, 6, 2.2, .2)):
        p += boil(x, y, z, r, t, k)
    return draw(p, 64, 64, 34)


def boulder(t):
    p = [Part(rough(ball(47, 48, 6, 14, 1, .95, .92), 1.4, 9811, 10), 'rock', tone=.04, shine=.1), Part(rough(ball(60, 57, 1, 4), .8, 9812), 'rock'), Part(rough(ball(38, 60, 1, 3), .6, 9813), 'rock')]
    return draw(p, 64, 64, 36)


def drops(kind):
    """drops of matter on the ground, a tile"""
    def f(t):
        img = np.zeros((T, T, 4), np.uint8)
        v, u = np.mgrid[0:T, 0:T] + .5
        r = G.rng(9820 + kind)
        for k in range((5, 9, 4)[kind]):
            x, y, a, s = r.uniform(5, 26), r.uniform(5, 26), r.uniform(.5, 1.0), (2.1, 1.2, 3.0)[kind] * r.uniform(.7, 1.1)
            p, q = (u - x) * math.cos(a) + (v - y) * math.sin(a), -(u - x) * math.sin(a) + (v - y) * math.cos(a)
            body = (p / (s * 1.9)) ** 2 + (q / s) ** 2 < 1
            tail = (p < 0) & (p > -s * 3.4) & (np.abs(q) < s * .8 * (1 + p / (s * 3.4)))
            on = body | tail
            img[np.roll(np.roll(on, 1, 0), 1, 1) & ~on] = (*MEAT[0], 255)
            img[on] = (*SORE[2], 255)
            img[body & (p > 0)] = (*SORE[3], 255)
            img[body & ((p - s * .5) ** 2 + (q + s * .3) ** 2 < (s * .5) ** 2)] = (*SORE[5], 255)
        return img
    return f


def knot(t):
    """a knot of black roots that grope at the air"""
    p = [Part(rough(ball(48, 50, 1, 9, 1, 1, .6), 1.2, 9831), 'root', tone=-.10)]
    for k in range(9):
        a = TAU * k / 9
        s = 2.2 * beat(t, k * .23)
        p.append(Part(curve([(48 + 4 * math.cos(a), 50 + 4 * math.sin(a), 2), (48 + 10 * math.cos(a), 50 + 10 * math.sin(a), 6), (48 + 11 * math.cos(a + .5) + s, 50 + 11 * math.sin(a + .5), 13 + (k % 3) * 4),
                             (48 + 7 * math.cos(a + 1) + s * 1.6, 50 + 7 * math.sin(a + 1), 17 + (k % 3) * 5)], 2.3, .4), 'gore' if k % 4 == 1 else 'root', tone=.03))
    return draw(p, 64, 64, 36)


def tusks(t):
    """three long teeth of something under the ground"""
    p = [Part(rough(ball(48, 50, -1, 14, 1.2, .9, .3), 1.2, 9841), 'gore', tone=-.10, shine=.2)]
    for k in range(3):
        x, y = 37 + k * 10, 54 - k * 4
        p.append(Part(curve([(x, y, 0), (x + 1, y + 1, 12), (x + 5, y + 4, 22 - 2 * k), (x + 11, y + 8, 28 - 3 * k)], 3.2, .5), 'bone', tone=.03, paint=lambda a, b, c, q: q - .22 * (c < 5)))
    return draw(p, 64, 64, 36)


def cave_maw(t):
    """a cliff that is a mouth: fangs above and below, a tongue of raw meat out on the ground"""
    net = _lumps(8101, 13, .8)
    core = cut(box(20, 144, 78, 112, 0, 58, 12), ball(82, 116, 14, 32, 1.25, .75, .72))

    def skin(x, y, z):
        c = core(x, y, z)
        out = c.astype(float).copy()
        near = c < 6
        if near.any():
            d, gap, _n = net(x[near], y[near], z[near] % 52)
            out[near] = c[near] - 3.8 * np.clip(1 - (d / 10.5) ** 2, 0, 1) + 1.0
        return out * .72

    def paint(x, y, z, q):
        d, gap, num = net(x, y, z % 52)
        q = q + ((num * 37) % 11 - 5) * .014
        q = np.where(gap < 1.1, .05, np.where(gap < 2.2, q - .16, q))
        inside = ((x - 82) / 40) ** 2 + ((z - 14) / 23) ** 2 < 1.05
        return np.where(inside & (y < 111), .02, q)
    p = [Part(skin, 'rock', paint=paint, tone=.03, shine=.1)]
    gum = [(82 + 39 * math.cos(a), 111, max(14 + 22.5 * math.sin(a), 1)) for a in np.linspace(-.35, math.pi + .35, 18)]
    p.append(Part(curve(gum, 3.4), 'gore', tone=.02, shine=.35))
    for k in range(11):
        a = math.pi * (k + .5) / 11
        x, z = 82 + 37 * math.cos(a), 14 + 21 * math.sin(a)
        ln = (17 if k % 2 else 12) * (.75 + .35 * math.sin(a))
        p.append(Part(curve([(x, 112, z), (x - 1.5 * math.cos(a), 116, z - ln * .6), (x - 5 * math.cos(a), 115, max(z - ln, 1))], 3.0, .5), 'bone', tone=.08))
    for k in range(6):
        x = 56 + k * 10.5
        p.append(Part(rod((x, 117 + (k % 2) * 2, 0), (x + 1, 118, 10 + 4 * (k % 2)), 2.8, .5), 'bone', tone=.04))
    lick = 1.5 * beat(t)
    for k, dy in enumerate((0, 7, -7)):
        p.append(Part(curve([(80 + dy, 98, 5), (82 + dy * 1.1, 116, 4.5 + lick * .4), (86 + dy * 1.4 + lick, 130, 2.6), (84 + dy * 2 + lick, 143 - abs(dy), 1.2)], 6.6 - .2 * abs(dy), 2.2), 'gore', tone=.02 - .03 * k, shine=.45,
                      paint=lambda x, y, z, q: q + .06 * np.sin(y * .8 + TAU * t / G.PHASES)))
    return draw(p, 160, 160, 74)


def fall(mat):
    """a sheet of blood or acid that runs down the south side of a wall; laid on the floor tile south-east of the wall's, or the next
    wall would cover it"""
    ramp = BLOOD if mat == 'blood' else ACID

    def f(t):
        h, w = 96, 96
        img = np.zeros((h, w, 4), np.uint8)
        v, u = np.mgrid[0:h, 0:w] + .5
        r = G.rng(9900)
        ny = G.smooth(9901, 16)[:h, :w]
        # the face hangs from (32.., 32) at the wall's top down and right, one for one, to the floor line at y 64, then a splash
        d = v - 32                                     # way down the face
        a = u - d                                      # place along the wall, 0..32
        half = 12.5 - 1.6 * np.sin(d * .23) + 1.4 * ny
        run = (d >= 0) & (d < 33) & (np.abs(a - 16) < half)
        stripe = np.sin(a * 1.55 + 1.2 * np.sin(d * .17)) * .16
        flow = np.sin(TAU * (d / 16.5 - t / G.PHASES) + a * .55 + 2 * np.sin(a * .9)) * .17
        img[run, :3] = G.pick(ramp[1:], .52 + stripe + flow)[run]
        img[run, 3] = 255
        edge = run & (np.abs(a - 16) > half - 1.4)
        img[edge, :3] = ramp[0 if mat == 'blood' else 1]
        cx, cy = 16 + 33 + 1, 66
        q = np.hypot((u - cx) / 1.9, (v - cy)) + 1.1 * np.sin(np.arctan2(v - cy, u - cx) * 5 + 1)
        pool = q < 8.6
        img[pool, :3] = G.pick(ramp[1:], .46 + .20 * np.sin(q * 1.5 - TAU * t / G.PHASES) + .1 * ny)[pool]
        img[pool, 3] = 255
        img[pool & (q > 7.4), :3] = ramp[0]
        for k in range(8):
            z = (t / G.PHASES + k / 8) % 1
            x, y = cx + (k - 3.5) * 3.6, cy - 1 - 22 * z * (1 - z) - r.uniform(0, 2)
            m = np.hypot(u - x, v - y) < 1.5 * (1 - .5 * z)
            img[m] = (*ramp[6], 255)
        return img
    return f


# ----------------------------------------------------------------------------------------------------------------- the blighted crypt: decoration
def column(t, high=62, seed=1):
    """a round pillar broken off high up"""
    r = np.random.RandomState(9950 + seed)
    a, b = r.uniform(0, TAU, 2)
    c = 112
    top = lambda x, y, z: z - high - 3.4 * np.sin(x * .55 + a) - 2.6 * np.sin(y * .7 + b)

    def paint(x, y, z, q):
        ang = np.arctan2(y - c, x - c)
        k = (z // 13).astype(int)
        seam = (z % 13 < 1) | (((ang + k * .5) % (TAU / 6)) * 10 < 1)
        return np.where(z > high - 5, q - .10, np.where(seam, q - .20, q + ((k * 5 + ((ang + k * .5) // (TAU / 6)).astype(int) * 3) % 5 - 2) * .02))
    p = [Part(box(c - 14, c + 14, c - 14, c + 14, 0, 4, 1), 'slate', tone=.02), Part(ring(c, c, 5.5, 10.2, 2.2), 'slate', tone=.08),
         Part(both(post(c, c, 4, high + 8, 10.2, 9.6), top), 'slate', paint=paint, tone=.17)]
    for _ in range(4):
        x, y, s = c + r.uniform(6, 14) * r.choice([-1, 1]), c + r.uniform(10, 15), r.uniform(1.6, 3.2)
        p.append(Part(rough(box(x - s, x + s, y - s, y + s, 0, s * 1.4, .6), .6, seed), 'slate', tone=.04))
    return draw(p, 128, 128, high + 14)


def stump(t):
    return column(t, 20, 3)[64:, 64:]


def rubble(t):
    r = np.random.RandomState(9961)
    p = []
    for k in range(9):
        a, d, s = r.uniform(0, TAU), r.uniform(0, 12), r.uniform(2, 5)
        x, y = 48 + d * math.cos(a), 49 + d * math.sin(a)
        p.append(Part(rough(box(x - s, x + s, y - s * .8, y + s * .8, 0, s * 1.5, .8), .7, 9962 + k), 'slate', tone=.05 + .02 * (k % 3)))
    return draw(p, 64, 64, 20)


def leaves(cx, cy, n, r, mat='moss', z=1.5, turn=0.0):
    out = []
    for k in range(n):
        a = TAU * k / n + turn
        ca, sa = math.cos(a), math.sin(a)
        m, e = (cx + r * .55 * ca, cy + r * .55 * sa, z + 2.2), (cx + r * ca, cy + r * sa, z - .8)
        out += [Part(rod((cx, cy, z), m, 1.2, 2.0), mat, tone=.05), Part(rod(m, e, 2.0, .3), mat, tone=.02)]
    return out


def leaf(a, b, c, r):
    """a broad petal from a over b to its point c"""
    a, b, c = (np.asarray(q, float) for q in (a, b, c))
    f, g = rod(a, b, r * .55, r), rod(b, c, r, .3)
    return lambda x, y, z: np.minimum(f(x, y, z), g(x, y, z))


def eye_flower(cx, cy, z, s, t, k=0.0, petals=9, open_=1.0):
    """a flower of leathery petals with a live eye that looks at you: [parts]"""
    p = []
    look = 1.0 * beat(t, k)
    n = np.array([.42, .50, .76])                                       # it faces the player
    u = np.array([.77, -.64, 0])
    w = np.cross(n, u)
    c = np.array([cx, cy, z], float)
    for i in range(petals):
        a = TAU * i / petals + .08 * beat(t, k + .2)
        d = u * math.cos(a) + w * math.sin(a)
        p.append(Part(leaf(c + d * 3 * s, c + d * 7.0 * s + n * 1.4 * s * open_, c + d * 13.2 * s - n * 1.6 * s, 3.5 * s), 'petal', tone=.05 if i % 2 else -.08,
                      paint=lambda x, y, zz, q, dd=d, e=np.cross(n, d): np.where(np.abs((x - c[0]) * e[0] + (y - c[1]) * e[1] + (zz - c[2]) * e[2]) < .7 * s, q + .14, q)))
    p.append(Part(ball(*(c + n * .6 * s), 5.6 * s), 'root', tone=-.16))
    p.append(Part(ball(*(c + n * 2.4 * s), 4.7 * s), 'acid', glow=True, paint=lambda x, y, zz, q: .42 + q * .55))
    e = c + n * 6.4 * s + u * look * s
    p.append(Part(rod(e - w * 2.6 * s, e + w * 2.6 * s, 1.0 * s), 'acid', tone=-1, glow=True, paint=lambda x, y, zz, q: q * 0))
    return p


def bloom(t):
    p = leaves(48, 51, 7, 15) + [Part(curve([(48, 51, 1), (46, 51, 8), (48, 50, 13)], 2.2), 'vine')]
    return draw(grown(p + eye_flower(48, 50, 14, 1.18, t), 1.35, 64, 64, 96, 96), 96, 96, 60)


def bloom_small(t):
    p = leaves(48, 52, 6, 10, turn=.4) + [Part(rod((48, 52, 1), (48, 51, 8), 1.4), 'vine')]
    return draw(p + eye_flower(48, 51, 8, .78, t, .3, 7), 64, 64, 32)


def blooms(t):
    p = leaves(42, 46, 5, 8) + leaves(54, 56, 6, 9, turn=.5) + eye_flower(42, 46, 6, .58, t, .1, 7) + eye_flower(54, 55, 7, .66, t, .6, 7)
    return draw(p, 64, 64, 28)


def bud(t):
    s = 1.2 * beat(t)
    p = leaves(48, 53, 6, 12, turn=.2) + [Part(curve([(48, 53, 1), (45, 52, 6), (47, 50, 11)], 1.9), 'vine')]
    c = np.array([47, 50, 12.0])
    tip = c + [s, 1, 19]
    p.append(Part(curve([c, (c + tip) / 2 + [0, 0, -1], tip], 6.2, .8), 'petal', tone=.02, paint=lambda x, y, z, q: q + .12 * np.sin(np.arctan2(y - 50, x - 47) * 5 + z * .2)))
    p.append(Part(curve([tip + [-1, 1, -8], tip + [0, 1.6, -1]], 1.0, .5), 'acid', glow=True, paint=lambda x, y, z, q: q * 0 + .75))
    return draw(grown(p, 1.25, 64, 64, 96, 96), 96, 96, 50)


def thorny(pts, r0, r1, seed, step=2, mat='vine'):
    """a vine through points with thorns: [parts]"""
    p = [Part(curve(pts, r0, r1), mat, tone=.02, shine=.25, paint=lambda x, y, z, q: q + .13 * np.sin((x + y) * .55 + z * .8))]
    r = np.random.RandomState(seed)
    n = len(pts)
    for i in range(1, n - 1, step):
        a, b, c = (np.array(pts[j], float) for j in (i - 1, i, i + 1))
        along = (c - a) / max(np.linalg.norm(c - a), 1e-6)
        d = np.cross(along, r.uniform(-1, 1, 3) + [.6, .6, .5])
        d = d / max(np.linalg.norm(d), 1e-6)
        if d @ np.array([1, 1, 1]) < 0:
            d = -d
        rad = r0 + (r1 - r0) * i / n
        p.append(Part(rod(b + d * rad * .7, b + d * (rad + 3.0 + rad * .75), 1.0 + rad * .2, .25), 'thorn', tone=.08))
    return p


def snap_head(c, n, s, t, k=0.0, petals=9):
    """a flower that is a mouth: a crown of red petals, two rows of teeth over an acid throat"""
    c, n = np.array(c, float), np.array(n, float) / np.linalg.norm(n)
    u = np.cross(n, [0, 0, 1.0])
    u = u / max(np.linalg.norm(u), 1e-6)
    w = np.cross(n, u)
    o = .55 + .45 * beat(t, k)
    p = []
    for i in range(petals):
        a = TAU * i / petals
        d = u * math.cos(a) + w * math.sin(a)
        p.append(Part(leaf(c + d * 5 * s, c + d * 10.5 * s + n * 2 * s, c + d * 17 * s - n * 1.5 * s, 4.6 * s), 'bloom', tone=.02 if i % 2 else -.10, shine=.2,
                      paint=lambda x, y, z, q, dd=d: q + .06 * np.sin((x * dd[0] + y * dd[1] + z * dd[2]) * 1.6)))
    p.append(Part(ball(*c, 7.6 * s), 'bloom', tone=-.22))
    lip = [c + n * 4.6 * s + (u * math.cos(a) * 8.2 + w * math.sin(a) * (4.8 + 2.6 * o)) * s for a in np.linspace(0, TAU, 17)]
    p.append(Part(curve(lip, 1.7 * s), 'bloom', tone=.12, shine=.3))
    p.append(Part(ball(*(c + n * 2.4 * s), 6.0 * s), 'acid', glow=True, paint=lambda x, y, z, q: .16 + .5 * q))
    for i in range(12):
        a = TAU * (i + .5) / 12
        if abs(math.sin(a)) < .3:
            continue
        d = u * math.cos(a) * 7.6 + w * math.sin(a) * (4.4 + 2.4 * o)
        tip = u * math.cos(a) * 7.0 + w * math.sin(a) * (.6 + 2.6 * o)
        p.append(Part(rod(c + d * s + n * 5.4 * s, c + tip * s + n * 7.0 * s, 1.15 * s, .3), 'bone', tone=.24))
    return p


def snapper(t):
    """a thorny stem with a hungry flower"""
    s = 3.0 * beat(t)
    pts = [(80, 82, 0), (74, 82, 9), (71 + s * .3, 80, 20), (76 + s * .7, 78, 31), (84 + s, 79, 36)]
    p = leaves(80, 82, 7, 14) + thorny(pts, 4.0, 2.6, 9971, 1)
    return draw(grown(p + snap_head((87 + s, 83, 36), (.55, .75, .35), .82, t), 1.3, 96, 96, 128, 128), 128, 128, 80)


def acid_stud(t):
    """a stone post with a ball of acid"""
    g = .10 * beat(t)
    p = [Part(box(42, 56, 42, 56, 0, 4, 1), 'slate', tone=.05), Part(post(49, 49, 3, 12, 4.6, 4.0), 'slate', tone=.02), Part(ring(49, 49, 12.5, 4.6, 1.4), 'slate', tone=.14),
         Part(ball(49, 49, 17, 5.4), 'acid', glow=True, paint=lambda x, y, z, q: q * .75 + .30 + g + .06 * np.sin(x * 1.4 + z * 1.2 + TAU * t / G.PHASES))]
    return draw(p, 64, 64, 32)


def outfall(t):
    """a round drain in a wall, acid pouring from it; laid like fall()"""
    img = fall('acid')(t)
    h, w = img.shape[:2]
    v, u = np.mgrid[0:h, 0:w] + .5
    d = v - 32
    a = u - d
    img[(d < 14) & (img[..., 3] > 0)] = 0
    slim = (np.abs(a - 16) > 7.4) & (d >= 0) & (d < 33) & (v < 60)
    img[slim] = 0
    hole = ((a - 16) / 11.0) ** 2 + ((d - 12) / 7.6) ** 2
    for lim, c in ((1.42, SLATE[0]), (1.30, SLATE[5]), (1.12, SLATE[3]), (1.0, G.ramp('020402')[0])):
        img[(hole < lim) & (d >= 0)] = (*c, 255)
    lit = (hole < 1.0) & (d > 13.5) & (np.abs(a - 16) < 8)
    img[lit] = np.dstack([G.pick(ACID, .62 + .22 * np.sin(TAU * (d / 9 - t / G.PHASES) + a)), np.full((h, w), 255, np.uint8)])[lit]
    return img


def matron(t):
    """the mother of the crypt's flowers: a thorny plant wound round a fallen tower, three mouths and a closed bud"""
    s = beat(t)
    c = 196
    hgt = 104

    def paint(x, y, z, q):
        ang = np.arctan2(y - c, x - c)
        k = (z // 9).astype(int)
        cell = TAU / 11
        a = (ang + k * cell / 2) % TAU
        seam = (z % 9 < 1.1) | ((a % cell) * 24 < 1.2)
        band = (z % 45 > 40)
        q = q + ((k * 5 + (a // cell).astype(int) * 3) % 7 - 3) * .016
        return np.where(seam, q - .18, np.where(band, q + .07, q)) - np.where(z > hgt - 12, .06, 0)
    top = lambda x, y, z: z - hgt - 7 * np.sin(np.arctan2(y - c, x - c) * 3 + .6) - 3 * np.sin(np.arctan2(y - c, x - c) * 7)
    tower = both(cut(post(c, c, 0, hgt + 14, 27, 25), post(c, c, 30, hgt + 40, 20.5)), top)
    p = [Part(tower, 'slate', paint=paint, tone=.24), Part(ring(c, c, 40, 26.6, 2.6), 'slate', tone=.12), Part(ring(c, c, 3, 28, 4), 'slate', tone=.04),
         Part(post(c, c, 0, 40, 20.4), 'acid', glow=True, paint=lambda x, y, z, q: .55 + .10 * np.sin(x * .7) * np.sin(y * .7))]
    # acid that runs out of the breach and down the stones
    for k, a0 in enumerate((.35, 1.25)):
        pts = [(c + 26.8 * math.cos(a0 + .05 * math.sin(z * .2)), c + 26.8 * math.sin(a0 + .05 * math.sin(z * .2)), z) for z in np.linspace(66 - 14 * k, 1, 9)]
        p.append(Part(curve(pts, 2.4, 4.0), 'acid', glow=True, paint=lambda x, y, z, q: .56 + .20 * np.sin(z * .55 + TAU * t / G.PHASES)))
    # the great stem: once and a half round the tower, then up and over the rim
    coil = [(c + (33 + 2 * math.sin(a * 2)) * math.cos(a), c + (33 + 2 * math.sin(a * 2)) * math.sin(a), 7 + 9.5 * (a + 2.4)) for a in np.linspace(-2.4, 4.7, 30)]
    p += thorny(coil, 7.2, 5.4, 9981, 2)
    end = np.array(coil[-1])
    up = [end, end + [-6, -8, 14], end + [2, -10, 28], end + [20 + 2 * s, 0, 34], end + [30 + 3 * s, 14, 30]]
    p += thorny(up, 5.4, 3.4, 9982, 1)
    p += snap_head(up[-1] + np.array([3, 5, 0]), (.5, .8, .3), 1.15, t, 0)
    b0 = np.array([c - 12, c + 26, 74.0])
    arm = [b0, b0 + [-10, 8, 12], b0 + [-14, 18, 18 + s], b0 + [-8 + 2 * s, 27, 14]]
    p += thorny(arm, 5.0, 3.2, 9983, 1) + snap_head(arm[-1] + np.array([1, 5, 0]), (.45, .85, .3), 1.05, t, .33)
    b1 = np.array([c - 30, c + 10, 30.0])
    arm = [b1, b1 + [-14, 8, 16], b1 + [-24, 20, 14 - s], b1 + [-22 - s, 32, 3]]
    p += thorny(arm, 4.6, 2.8, 9984, 1)
    tip = np.array(arm[-1])
    for k in range(6):                                                                   # the closed bud
        a = TAU * k / 6
        d = np.array([math.cos(a), .3 * math.sin(a), math.sin(a)])
        p.append(Part(curve([tip, tip + d * 7 + [0, 7, 0], tip + d * 2.4 + [0, 17, 0]], 3.4, .6), 'bloom', tone=.06 if k % 2 else -.06, shine=.2))
    b2 = np.array([c + 30, c - 6, 88.0])
    arm = [b2, b2 + [10, 2, 10], b2 + [18, 12, 6 + s], b2 + [20 + s, 22, -4]]
    p += thorny(arm, 4.2, 2.8, 9985, 1) + snap_head(arm[-1] + np.array([1, 4, 0]), (.6, .75, .25), .88, t, .66, 8)
    r = np.random.RandomState(9986)
    for k in range(11):
        a, d, z = r.uniform(0, TAU), r.uniform(34, 48), r.uniform(3, 7)
        x, y = c + d * math.cos(a), c + d * math.sin(a)
        p.append(Part(rough(box(x - z, x + z, y - z * .8, y + z * .8, 0, z * 1.4, 1), .9, 9990 + k), 'slate', tone=.05))
    return draw(p, 256, 256, 150, seed=9999)


# key -> (function, canvas in tiles, moves, kind, light, name, pt-BR name)
DECOR = {
    'rl_ribs': (rib_cage, 4, 3, True, 'solid', (3, 193), 'rib cage with a live heart', 'costelas com coração vivo'),
    'rl_boils': (boils, 3, 3, True, 'solid', (3, 193), 'swollen sores', 'feridas inchadas'),
    'rl_boils_small': (lambda t: boils(t, True), 2, 2, True, 'decor', (2, 193), 'small sores', 'feridas pequenas'),
    'rl_husk': (husk, 4, 3, True, 'solid', (3, 193), 'split husk', 'carcaça rachada'),
    'rl_maw_wide': (wide_maw, 4, 3, True, 'decor', None, 'mouth in the ground', 'boca no chão'),
    'rl_maw_small': (small_maw, 2, 2, True, 'decor', None, 'small mouth in the ground', 'boca pequena no chão'),
    'rl_gullet': (gullet, 3, 3, True, 'solid', None, 'toothed gullet', 'goela dentada'),
    'rl_eye': (eye_stalk, 2, 2, True, 'solid', None, 'watching stalk', 'talo vigia'),
    'rl_tree': (dead_tree, 5, 5, False, 'tall', None, 'sinew tree', 'árvore de tendões'),
    'rl_tree_bent': (lambda t: dead_tree(t, 5), 5, 5, False, 'tall', None, 'bent sinew tree', 'árvore de tendões torta'),
    'rl_sore_rock': (sore_rock, 2, 2, True, 'solid', (3, 193), 'rock with sores', 'pedra com feridas'),
    'rl_boulder': (boulder, 2, 2, False, 'solid', None, 'grey boulder', 'pedregulho cinza'),
    'rl_drops_a': (drops(0), 1, 1, False, 'decor', None, 'drops of rot', 'gotas de podridão'),
    'rl_drops_b': (drops(1), 1, 1, False, 'decor', None, 'spray of rot', 'respingos de podridão'),
    'rl_drops_c': (drops(2), 1, 1, False, 'decor', None, 'large drops of rot', 'gotas grandes de podridão'),
    'rl_knot': (knot, 2, 2, True, 'solid', None, 'groping roots', 'raízes que tateiam'),
    'rl_tusks': (tusks, 2, 2, False, 'solid', None, 'tusks from below', 'presas saídas do chão'),
    'rl_cave': (cave_maw, 5, 5, True, 'tall', None, 'cliff maw', 'bocarra do penhasco'),
    'rl_fall': (fall('blood'), 3, 3, True, 'solid', None, 'blood fall', 'cascata de sangue'),
    'tc_column': (column, 4, 4, False, 'tall', None, 'broken crypt pillar', 'pilar quebrado da cripta'),
    'tc_column_low': (lambda t: column(t, 40, 2), 4, 4, False, 'tall', None, 'low broken crypt pillar', 'pilar baixo quebrado da cripta'),
    'tc_stump': (stump, 2, 2, False, 'solid', None, 'pillar stump', 'toco de pilar'),
    'tc_rubble': (rubble, 2, 2, False, 'solid', None, 'crypt rubble', 'entulho da cripta'),
    'tc_bloom': (bloom, 3, 3, True, 'solid', (3, 30), 'watching bloom', 'flor vigilante'),
    'tc_bloom_small': (bloom_small, 2, 2, True, 'decor', (2, 30), 'small watching bloom', 'flor vigilante pequena'),
    'tc_blooms': (blooms, 2, 2, True, 'decor', (2, 30), 'pair of watching blooms', 'par de flores vigilantes'),
    'tc_bud': (bud, 3, 3, True, 'solid', (2, 30), 'closed watching bloom', 'flor vigilante fechada'),
    'tc_snapper': (snapper, 4, 4, True, 'solid', (3, 30), 'snapping flower', 'flor mordedora'),
    'tc_stud': (acid_stud, 2, 2, True, 'solid', (5, 30), 'acid lantern', 'lanterna de ácido'),
    'tc_outfall': (outfall, 3, 3, True, 'solid', (5, 30), 'acid drain', 'dreno de ácido'),
    'tc_fall': (fall('acid'), 3, 3, True, 'solid', (6, 30), 'acid fall', 'cascata de ácido'),
    'tc_matron': (matron, 8, 8, True, 'tall', (7, 30), 'blight matron', 'matrona da praga'),
}
