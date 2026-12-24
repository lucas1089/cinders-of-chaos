#!/usr/bin/env python3
"""The grounds, edges and bridges of the two realms of gen_two_realms.py (O1121), drawn by code: no art file is read.

Every ground is one picture of 128 x 128 px that wraps, cut into 4 x 4 tiles: the client picks the tile by the place on the map
(patterns [4, 4]), so a floor repeats every fourth tile and no seam shows. A border piece and a bridge have the same 4 x 4 patterns and
take their pixels from the same picture, so an edge runs on from its ground without a join. All loops have PHASES pictures and close.
"""
import math

import numpy as np

T, P = 32, 4
N = T * P
PHASES = 8
LIP = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')   # the planner's border piece order
Y, X = np.mgrid[0:N, 0:N]


def ramp(*hexes):
    return np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in hexes], np.uint8)


# dark to light; the shadows cool or deep, the lights warm
BASALT = ramp('0c090d', '141015', '1c161b', '251d21', '2f2527', '3b2f2e', '4a3b37')
EMBER = ramp('3a0c0c', '6a140b', '9c260c', 'cf4410', 'f0761a', 'fbb03a', 'ffe58a')
CRUST = ramp('100708', '190b0a', '24110d', '331811', '4a2115')
FLESH = ramp('1c040a', '32070f', '4c0d16', '6b151c', '8c2324', 'ab3a31', 'c95b47', 'e88f70')
VEIN = ramp('3a1238', '5b1e54', '7f2f6c', 'a84a86')
SOUL = ramp('050d14', '08151f', '0c1f2c', '12303f', '1c4757', '2f6b7a', '5fa2ab', 'bfe6e2')
IRON = ramp('0d0c10', '1a181d', '29262c', '3b373d', '524c50', '6e6665', '948a83')
STAR = ramp('070a1e', '0b1029', '101837', '172246', '20305c', '2c4278')
SPARK = ramp('5d78b8', '9db6e6', 'ffffff')
MARBLE = ramp('8f8fae', 'a7a8c3', 'bcbed3', 'cdcfdf', 'dadce8', 'e6e7ef', 'f3f3f6')
GOLD = ramp('4a2208', '7a4210', 'ab6a17', 'd4962a', 'eebd4a', 'fde08a', 'fff6cf')
CLOUD = ramp('7f95c4', '9db1da', 'b7c8e8', 'cddaf1', 'dfe8f7', 'eef3fb', 'ffffff')
PLANK = ramp('1f1210', '38211a', '543326', '714936', '8f624a', 'ad8063')
PRISM = ramp('d4475a', 'ea8344', 'f2cc58', '69c26e', '4aa9dc', '5b69cf', '9a62c4')


def rng(seed):
    return np.random.RandomState(seed)


def smooth(seed, cells, octaves=2, n=N):
    """periodic value noise, about -1..1"""
    out, w, tot = np.zeros((n, n)), 1.0, 0.0
    r = rng(seed)
    for _ in range(octaves):
        g = r.uniform(-1, 1, (cells, cells))
        k = np.arange(n) * cells / n
        i = k.astype(int)
        f = k - i
        f = f * f * (3 - 2 * f)
        j = (i + 1) % cells
        a = g[i][:, i] * (1 - f) + g[i][:, j] * f
        b = g[j][:, i] * (1 - f) + g[j][:, j] * f
        out += w * (a * (1 - f[:, None]) + b * f[:, None])
        tot += w
        w *= .5
        cells *= 2
    return out / tot * 1.6


def flow(seed, cells, t, octaves=2):
    """noise that moves and comes back after PHASES pictures"""
    a = 2 * math.pi * t / PHASES
    return smooth(seed, cells, octaves) * math.cos(a) + smooth(seed + 1, cells, octaves) * math.sin(a)


def wave(phase, t):
    return np.sin(2 * np.pi * (t / PHASES + phase))


def cells(seed, g, jitter=.42, warp=0, squash=1.0):
    """a wrapping Voronoi net of g x g cells: distance to the nearest seed, twice the distance to the cell's edge, the
    numbers of the two nearest seeds, the vector to the seed"""
    r = rng(seed)
    s = N / g
    pts = np.array([((i + .5 + r.uniform(-jitter, jitter)) * s, (j + .5 + r.uniform(-jitter, jitter)) * s) for j in range(g) for i in range(g)])
    x, y = X.astype(float), Y.astype(float)
    if warp:
        x = x + warp * smooth(seed + 7, 8)
        y = y + warp * smooth(seed + 8, 8)
    dx = (x[..., None] - pts[:, 0] + N / 2) % N - N / 2
    dy = ((y[..., None] - pts[:, 1] + N / 2) % N - N / 2) * squash
    d = np.hypot(dx, dy)
    o = np.argsort(d, axis=-1, kind='stable')
    a, b = o[..., 0], o[..., 1]
    tk = np.take_along_axis
    f1, f2 = tk(d, a[..., None], -1)[..., 0], tk(d, b[..., None], -1)[..., 0]
    ax, ay, bx, by = (tk(q, k[..., None], -1)[..., 0] for k in (a, b) for q in (dx, dy))
    edge = (f2 * f2 - f1 * f1) / np.maximum(np.hypot(ax - bx, ay - by), 1e-6)        # twice the way to the line between the two
    return f1, edge, a, b, ax, ay


def pick(cols, v):
    """v 0..1 -> a colour of the ramp"""
    return cols[np.clip((np.asarray(v) * len(cols)).astype(int), 0, len(cols) - 1)]


def lay(img, mask, cols):
    img[mask] = cols[mask] if cols.shape == img.shape else cols


def slope(h):
    """light from the top left on a height field that wraps: about -1..1"""
    return ((h - np.roll(h, 1, 1)) + (h - np.roll(h, 1, 0))) - ((h - np.roll(h, -1, 1)) + (h - np.roll(h, -1, 0)))


def pair_hash(a, b, seed):
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    return ((lo * 7919 + hi * 104729 + seed * 611953) % 1009) / 1009


def clumps(seed):
    """2 px clumps of -1, 0 or 1"""
    r = rng(seed)
    a = r.choice([-1, 0, 0, 0, 0, 1], (N // 2, N // 2)).repeat(2, 0).repeat(2, 1)
    b = r.choice([-1, 0, 0, 0, 0, 0, 0, 1], (N, N))
    return np.where(b != 0, b, a)


# ----------------------------------------------------------------------------------------------------------------- the abyss
def basalt(t=0, hot=False):
    """broken basalt slabs; hot: the joints between many of them glow"""
    f1, gap, a, b, dx, dy = cells(1101, 9, .46, warp=2.0)
    r = rng(1102)
    tone = r.uniform(-.09, .11, 81)[a]
    big = smooth(1103, 4) * .05
    h = np.minimum(gap, 3.2)
    v = .40 + tone + big + slope(h) * .055 + clumps(1104) * .055
    v = np.where(gap < 1.5, .10, np.where(gap < 2.4, np.minimum(v, .27), v))
    out = pick(BASALT, v)
    net = pair_hash(a, b, 5)
    zone = smooth(1106, 4, 1)
    lit = (gap < 1.7) & ((net < .62) & (zone > -.35) if hot else (net < .34) & (zone > .80))
    glow = (.56 if hot else .30) + (.24 if hot else .10) * zone + .16 * wave(net * 2 + smooth(1107, 4) * .5, t)
    lay(out, lit, pick(EMBER, glow))
    if hot:                                  # the stone beside a hot joint takes its colour
        near = ~lit & (np.roll(lit, 1, 0) | np.roll(lit, 1, 1) | np.roll(lit, -1, 0) | np.roll(lit, -1, 1))
        lay(out, near, pick(ramp('240d0e', '3a130f', '521a10'), glow))
    return out


def magma(t=0):
    """plates of dead crust adrift on slow lava"""
    f1, gap, a, b, dx, dy = cells(1201, 6, .40, warp=5.0)
    wide = 8.6 + 4.2 * smooth(1203, 4) + 1.1 * flow(1205, 8, t)
    r = rng(1204)
    plate = (gap > wide) & (r.uniform(0, 1, 36)[a] < .84)
    heat = .52 + .21 * flow(1207, 8, t) + .10 * smooth(1210, 16) - .03 * np.clip(6 - gap, 0, 6)
    out = pick(EMBER[1:6], heat)
    d = gap - wide
    crust = .30 + .26 * smooth(1211, 16) + .12 * r.uniform(-1, 1, 36)[a] + clumps(1212) * .09
    lay(out, plate, pick(CRUST, crust))
    lay(out, plate & (d < 2.6), pick(ramp('4a1a0e', '331210'), d / 2.6))
    ring = ~plate & (np.roll(plate, 1, 0) | np.roll(plate, -1, 0) | np.roll(plate, 1, 1) | np.roll(plate, -1, 1))
    lay(out, ring, pick(EMBER[4:], .45 + .45 * wave(smooth(1213, 4), t)))
    for k in range(7):                       # bubbles rise and burst
        cx, cy, st = r.randint(0, N), r.randint(0, N), r.randint(0, PHASES)
        q = np.hypot((X - cx + N / 2) % N - N / 2, (Y - cy + N / 2) % N - N / 2)
        age = (t - st) % PHASES
        if age < 4:
            rad = (1.2, 2.2, 3.1, 3.4)[age]
            lay(out, ~plate & (q <= rad), EMBER[3 if age < 3 else 2])
            lay(out, ~plate & (np.abs(q - rad) < .6), EMBER[6])
    return out


def flesh(t=0):
    """swollen meat with veins that beat"""
    f1, gap, a, b, dx, dy = cells(1301, 7, .44, warp=4.0)
    r = rng(1302)
    size = 11.0
    dome = np.clip(1 - (f1 / size) ** 2, 0, 1)
    beat = .5 + .5 * math.sin(2 * math.pi * t / PHASES)
    ang = r.uniform(0, math.pi, 49)[a]
    fibre = np.sin((dx * np.cos(ang) + dy * np.sin(ang)) * 1.5 + 2.2 * smooth(1303, 16))
    lit = (-dx - dy) / size
    v = .36 + .17 * lit + .16 * dome + .055 * fibre + .05 * smooth(1304, 16) + r.uniform(-.05, .05, 49)[a] + .02 * beat * dome
    v = np.where(gap < 1.2, .02, np.where(gap < 2.6, np.minimum(v, .20), v))
    out = pick(FLESH, v)
    wet = (np.hypot(dx + 3.6, dy + 4.0) < 1.7) & (r.uniform(0, 1, 49)[a] < .75)
    lay(out, wet, FLESH[7])
    _e, vein, ea, eb, _x, _y = cells(1306, 4, .45, warp=11.0)
    line = (vein < 1.7) & (pair_hash(ea, eb, 3) < .55) & (smooth(1309, 4) > -.35)
    run = wave(smooth(1308, 4) * .8, t)
    lay(out, line, pick(VEIN, .42 + .34 * run))
    lay(out, line & np.roll(~line, 1, 0) & (run > .2), VEIN[3])
    return out


def souls(t=0):
    """black ice over the drowned: pale cracks on top, faces that drift below"""
    f1, gap, a, b, dx, dy = cells(1401, 5, .44, warp=2.5)
    r = rng(1402)
    v = .20 + r.uniform(-.07, .10, 25)[a] + .10 * smooth(1403, 8) + .05 * flow(1404, 4, t) + clumps(1406) * .03
    out = pick(SOUL[:6], v)
    for k in range(5):
        cx, cy = (r.uniform(0, N) for _ in range(2))
        turn, st = r.uniform(0, 2 * math.pi), r.uniform(0, 1)
        w = 2 * math.pi * (t / PHASES + st)
        x = (X - cx - 3 * math.cos(w) + N / 2) % N - N / 2
        y = (Y - cy - 3 * math.sin(w) + N / 2) % N - N / 2
        u, q = x * math.cos(turn) + y * math.sin(turn), -x * math.sin(turn) + y * math.cos(turn)
        q = q + 1.6 * np.sin(u * .38 + w)
        body = (u > 0) & (u < 21) & (np.abs(q) < 4.0 * (1 - u / 21) + .4)
        head = np.hypot(u + 2.5, q) < 4.3
        arm = (np.abs(np.abs(q) - (u - 3) * .9) < .9) & (u > 3) & (u < 10)
        fade = .52 + .10 * math.sin(w)
        lay(out, body | arm, pick(SOUL, np.where(u < 11, fade, fade - .14)))
        lay(out, head, pick(SOUL, np.where(-x - y > 1, fade + .20, fade + .08)))
        lay(out, (np.hypot(u + 3.2, np.abs(q) - 1.7) < 1.1) | (np.hypot(u + .2, q) < 1.1), SOUL[1])
    crack = (gap < 1.0) & (pair_hash(a, b, 9) < .86)
    lay(out, crack, pick(SOUL[4:], .30 + .36 * smooth(1407, 8) + .22 * wave(smooth(1408, 4), t)))
    under = ~crack & np.roll(np.roll(crack, 1, 0), 1, 1)
    lay(out, under, SOUL[0])
    return out


def grate(t=0):
    """an iron grate over a furnace"""
    r = rng(1501)
    u, v = X % T, Y % T
    out = pick(IRON, np.full((N, N), .16))
    hole = np.zeros((N, N), bool)
    for j in range(3):
        for i in range(3):
            x0, y0 = 4 + i * 9, 4 + j * 9
            m = (u >= x0) & (u < x0 + 6) & (v >= y0) & (v < y0 + 6)
            hole |= m
    hx, hy = (X // T) * 3 + np.clip((u - 4) // 9, 0, 2), (Y // T) * 3 + np.clip((v - 4) // 9, 0, 2)
    base, ph = r.uniform(.12, .95, (12, 12))[hy, hx], r.uniform(0, 1, (12, 12))[hy, hx]
    heat = base + .16 * wave(ph, t) + .10 * smooth(1503, 32, 1)
    bar = .52 + clumps(1504) * .06
    out = pick(IRON, bar)
    edge = (u < 2) | (v < 2) | (u > 29) | (v > 29)
    lay(out, edge, pick(IRON, .40 + clumps(1505) * .05))
    lay(out, (u == 0) | (v == 0), IRON[5])
    lay(out, (u == 31) | (v == 31), IRON[0])
    lay(out, hole, pick(EMBER[:6], heat))
    top = hole & (~np.roll(hole, 1, 0) | ~np.roll(hole, 1, 1))
    lay(out, top, ramp('1a0a0c')[0])                                 # the bar's shadow in the hole
    lit = ~hole & (np.roll(hole, 1, 0) | np.roll(hole, 1, 1)) & ~edge
    lay(out, lit, IRON[5])
    rivet = ((u == 2) | (u == 29)) & ((v == 2) | (v == 15) | (v == 29)) | ((v == 2) | (v == 29)) & (u == 15)
    lay(out, rivet, IRON[6])
    return out


# ----------------------------------------------------------------------------------------------------------------- the astral heaven
def stars(t=0):
    """deep night below the marble: slow bands of light and stars that twinkle"""
    band = smooth(2101, 4, 3) + .22 * np.sin(2 * np.pi * (X + Y) / N * 1.0)
    g = rng(2102).uniform(-1, 1, (N // 2, N // 2)).repeat(2, 0).repeat(2, 1)
    fine = rng(2103).uniform(-1, 1, (N, N))
    out = pick(STAR, .40 + .20 * band + .05 * g + .045 * fine)
    r = rng(2104)
    for k in range(150):
        x, y, p = r.randint(0, N), r.randint(0, N), r.uniform()
        s = .62 + .38 * math.sin(2 * math.pi * (t / PHASES + p))
        if k < 118:
            out[y, x] = SPARK[0 if s < .55 else 1]
        elif k < 142:
            out[y, x] = SPARK[1 if s < .5 else 2]
        else:
            out[y, x] = SPARK[2]
            arm = 2 if s > .75 else 1 if s > .35 else 0
            for d in range(1, arm + 1):
                for ax, ay in ((d, 0), (-d, 0), (0, d), (0, -d)):
                    out[(y + ay) % N, (x + ax) % N] = SPARK[1 if d < 2 else 0]
    return out


def slabs(seed):
    """the marble's slabs: 128 x 128 px cut in rectangles, a number for each pixel"""
    r = rng(seed)
    lab = np.zeros((N, N), int)
    todo, done = [(x, y, 64, 64) for y in (0, 64) for x in (0, 64)], []
    while todo:
        x, y, w, h = todo.pop()
        if w <= 24 and h <= 24 or max(w, h) <= 34 and r.uniform() < .45:
            done.append((x, y, w, h))
        elif w >= h:
            c = int(r.choice([k for k in range(16, w - 15, 4)] or [w // 2]))
            todo += [(x, y, c, h), (x + c, y, w - c, h)]
        else:
            c = int(r.choice([k for k in range(16, h - 15, 4)] or [h // 2]))
            todo += [(x, y, w, c), (x, y + c, w, h - c)]
    for k, (x, y, w, h) in enumerate(done):
        lab[y:y + h, x:x + w] = k
    return lab, len(done)


def marble(t=0):
    """pale marble slabs with grey veins and a gold stud where four squares meet"""
    lab, n = slabs(2203)
    r = rng(2202)
    tone = r.choice([-.11, -.05, 0, .03, .06], n)[lab]
    shift = r.randint(0, N, (n, 2))
    vein_f = np.abs(smooth(2204, 4, 3))[(Y + shift[lab][..., 0]) % N, (X + shift[lab][..., 1]) % N]
    soft = smooth(2205, 8)[(Y + shift[lab][..., 1]) % N, (X + shift[lab][..., 0]) % N]
    v = .72 + tone + .07 * soft + clumps(2206) * .028
    out = pick(MARBLE, v)
    lay(out, (vein_f < .030) & (soft > -.25), MARBLE[2])
    lay(out, (vein_f < .012) & (soft > .1), MARBLE[1])
    joint = (lab != np.roll(lab, -1, 0)) | (lab != np.roll(lab, -1, 1))
    lit = ~joint & (np.roll(joint, 1, 0) | np.roll(joint, 1, 1))
    lay(out, lit, MARBLE[6])
    lay(out, joint, MARBLE[1])
    dark = ~joint & ~lit & (np.roll(joint, -1, 0) | np.roll(joint, -1, 1))
    lay(out, dark, pick(MARBLE, v - .16))
    x, y = (X + 1 + 32) % 64 - 32, (Y + 1 + 32) % 64 - 32
    q = np.abs(x) + np.abs(y)
    lay(out, q <= 5, MARBLE[0])
    lay(out, q <= 4, GOLD[2])
    lay(out, (q <= 4) & (x + y <= 0), GOLD[4])
    lay(out, (q <= 2) & (x + y < 0), GOLD[5])
    return out


def cloud(t=0):
    """a floor of heaped cloud"""
    r = rng(2301)
    h = np.full((N, N), .30)
    v = np.full((N, N), .10)
    items = sorted(((r.uniform(0, N), r.uniform(0, N), r.uniform(6, 14)) for _ in range(150)), key=lambda q: (q[1] * .35 - q[2]))
    r.shuffle(items)
    for x, y, rad in items:
        dx, dy = (X - x + N / 2) % N - N / 2, (Y - y + N / 2) % N - N / 2
        q = np.hypot(dx, dy) / rad
        m = q < 1
        lit = .70 - .23 * (dx + dy) / rad + .10 * np.sqrt(np.clip(1 - q * q, 0, 1))
        lit = np.where(q > .88, lit - .10, lit)
        v[m] = lit[m]
        h[m] = q[m]
    v = v + .05 * smooth(2303, 16) + .03 * clumps(2304)
    return pick(CLOUD, v * .98)


# ----------------------------------------------------------------------------------------------------------------- borders
def profile(seed, mean, amp, puff=0):
    """how deep an edge reaches over its neighbour along 128 px, wrapping"""
    r = rng(seed)
    k = np.arange(N)
    if puff:                                  # a row of round heads
        out, x = np.zeros(N), 0.0
        while x < N - 5:
            rad = min(r.uniform(5, 9), (N - x) / 2 + 1)
            c = x + rad
            d = (k - c + N / 2) % N - N / 2
            out = np.maximum(out, np.where(np.abs(d) < rad + 1.5, mean - rad + r.uniform(-1, 2) + np.sqrt(np.clip((rad + 1.5) ** 2 - d * d, 0, None)), 0))
            x += rad * 1.55
        return np.maximum(out, mean - 6)
    f = sum(math.pow(.62, i) * np.sin(2 * np.pi * (k * c / N + r.uniform())) for i, c in enumerate((3, 5, 9, 14, 23)))
    return mean + amp * f / 1.6


def lip_mask(seed, piece, mean, amp, puff=0):
    """128 x 128: the shape of one border piece at every place of the 4 x 4 pattern"""
    pr = {s: profile(seed + i, mean, amp, puff) for i, s in enumerate('nesw')}
    u, v = X % T + .5, Y % T + .5
    dist = {'n': v, 's': T - v, 'w': u, 'e': T - u}
    reach = {'n': pr['n'][X], 's': pr['s'][X], 'w': pr['w'][Y], 'e': pr['e'][Y]}
    if len(piece) == 1:
        return dist[piece] < reach[piece]
    a, b = piece[1], piece[2]
    if piece[0] == 'c':                       # only the diagonal neighbour: a round end where the two edges meet
        ra = pr[a][(X // T * T + (0 if b == 'w' else T - 1))]
        rb = pr[b][(Y // T * T + (0 if a == 'n' else T - 1))]
        ang = np.arctan2(dist[a], dist[b])
        rough = 1 + (.10 * np.sin(ang * 5 + seed) if not puff else .06 * np.sin(ang * 7))
        return (dist[a] / ra) ** 2 + (dist[b] / rb) ** 2 < rough
    m = (dist[a] < reach[a]) | (dist[b] < reach[b])
    da, db = dist[a] - reach[a], dist[b] - reach[b]
    return m | ((da >= 0) & (db >= 0) & (np.hypot(np.clip(6 - da, 0, 6), np.clip(6 - db, 0, 6)) > 6))


def tidy(m):
    """no lone pixel and no pinhole inside a tile"""
    out = m.copy()
    for _ in range(3):
        for ty in range(P):
            for tx in range(P):
                s = np.s_[ty * T:ty * T + T, tx * T:tx * T + T]
                q = np.pad(out[s], 1, mode='edge').astype(int)
                n4 = q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]
                out[s] = np.where(n4 <= 1, False, np.where(n4 >= 3, True, out[s]))
    return out


def inside_tiles(m, dx, dy):
    """the mask moved inside each tile; what lies past the tile's edge counts as covered"""
    out = np.ones_like(m)
    for ty in range(P):
        for tx in range(P):
            s = np.s_[ty * T:ty * T + T, tx * T:tx * T + T]
            q = np.pad(m[s], 3, mode='edge')
            out[s] = q[3 + dy:3 + dy + T, 3 + dx:3 + dx + T]
    return out


EDGES = {   # family -> seed, mean depth, amplitude, puff
    'magma': (3101, 11, 5.0, 0), 'flesh': (3201, 11, 4.5, 0), 'souls': (3301, 10, 4.0, 0), 'cloud': (3401, 15, 0, 1)}
_masks = {}


def edge_mask(fam, piece):
    if (fam, piece) not in _masks:
        _masks[fam, piece] = tidy(lip_mask(EDGES[fam][0], piece, *EDGES[fam][1:]))
    return _masks[fam, piece]


def border(fam, piece, pic, t=0):
    """RGBA 128 x 128: the family's own picture inside the piece's shape, its rim worked"""
    m = edge_mask(fam, piece)
    out = np.dstack([pic, np.where(m, 255, 0).astype(np.uint8)])
    up, left = ~inside_tiles(m, 0, -1), ~inside_tiles(m, -1, 0)
    down, right = ~inside_tiles(m, 0, 1), ~inside_tiles(m, 1, 0)
    rim = m & (up | left | down | right)
    far = m & ~rim & (~inside_tiles(m, 0, -2) | ~inside_tiles(m, 0, 2) | ~inside_tiles(m, -2, 0) | ~inside_tiles(m, 2, 0))
    rgb = out[..., :3]
    if fam == 'magma':
        lay(rgb, rim, pick(ramp('5a1a0e', '7e200c', 'b8390f'), .5 + .4 * smooth(3110, 8)))
        lay(rgb, far, pick(EMBER[4:], .40 + .40 * wave(smooth(3111, 4), t)))
    elif fam == 'flesh':
        lay(rgb, rim, FLESH[1])
        lay(rgb, far & (down | right | ~(up | left)), pick(FLESH, .45 + .16 * smooth(3210, 16)))
        lay(rgb, m & ~rim & (~inside_tiles(m, -2, 0) | ~inside_tiles(m, 0, -2)), pick(FLESH, .72 + .14 * smooth(3211, 16)))
    elif fam == 'souls':
        lay(rgb, rim, SOUL[0])
        lay(rgb, far, pick(SOUL, .56 + .2 * smooth(3310, 16) + .08 * wave(smooth(3311, 4), t)))
    else:
        low = m & (~inside_tiles(m, 0, 3) | ~inside_tiles(m, 3, 0))
        lay(rgb, low, CLOUD[2])
        lay(rgb, m & (~inside_tiles(m, 0, 2) | ~inside_tiles(m, 2, 0)), CLOUD[1])
        lay(rgb, rim & (up | left), CLOUD[5])
        lay(rgb, rim & (down | right), CLOUD[0])
    out[~m] = 0
    return out


# ----------------------------------------------------------------------------------------------------------------- the marble's edge over the void
FACE = LIP + ('n_end', 'w_end')     # the planner's 12 places of a border, and the start of the two hanging faces for a hand-made map
FACE_D = 21


def face(piece):
    """RGBA 128 x 128 laid on a void tile: what the marble floor beside it shows there. A floor to the north or west hangs its face into the
    tile, down and to the right, as the height of everything in the game does: a gold lip and the marble courses. A floor to the south or east
    shows only its rim"""
    u, v = X % T, Y % T
    s_tex, e_tex = np.zeros((N, N, 3), np.uint8), np.zeros((N, N, 3), np.uint8)
    # a point of the south face hangs v below the edge and v to the right of its place on the edge: `along` is that place
    for tex, d, along, dim in ((s_tex, v, (X - v) % N, .0), (e_tex, u, (Y - u) % N, .20)):
        row = np.clip((d - 5) // 6, 0, 9)
        q = (along + row * 8) % 16
        val = .56 - dim + .05 * smooth(3502, 16) + clumps(3503) * .03 - .035 * row
        tex[:] = pick(MARBLE, val)
        lay(tex, ((d - 5) % 6 == 5) | (q == 0), MARBLE[1 if not dim else 0])
        lay(tex, ((d - 5) % 6 == 0) & (q != 0), pick(MARBLE, val + .16))
        rope = (along + d) % 6
        lay(tex, d < 5, GOLD[np.array([1, 2, 4, 4, 3, 2] if dim else [2, 3, 5, 5, 4, 3])][rope])
        lay(tex, d == 0, GOLD[3 if dim else 4])
        lay(tex, d == 4, GOLD[1])
        lay(tex, d == 5, MARBLE[0])
    drop = FACE_D - 4 + np.where((X // 4 + Y // 4) % 2 == 0, 1, 0) + (smooth(3505, 32, 1) * 2.2).astype(int)
    S, E = v < drop, u < drop
    out = np.zeros((N, N, 4), np.uint8)
    m, tex = np.zeros((N, N), bool), s_tex
    base = piece.replace('_end', '')
    north, west = 'n' in base[-2:] if base != 'cnw' else False, 'w' in base[-2:] if base != 'cnw' else False
    if base in ('cne', 'csw', 'cse'):
        north = west = False
    if base == 'cnw':                         # only the north west: the faces of that floor's corner spill in
        m, tex = (S & (u < v)) | (E & (v <= u)), np.where((u < v)[..., None], s_tex, e_tex)
    elif north and west:                      # a hollow corner: the south face right of the diagonal, the east face below it
        m, tex = S | E, np.where((v < u)[..., None], s_tex, e_tex)
    elif north:
        m = S & (u >= v) if piece.endswith('_end') else S
    elif west:
        m, tex = (E & (v >= u) if piece.endswith('_end') else E), e_tex
    out[..., :3] = tex
    if base == 'dnw':
        lay(out[..., :3], m & (u == v), GOLD[1])
    if base == 'cnw':
        lay(out[..., :3], m & (np.abs(u - v) < 1), MARBLE[0])
    below, right = v - (T - 3), u - (T - 3)
    rim_s, rim_e = below >= 0, right >= 0
    rim = {'s': rim_s, 'e': rim_e, 'dse': rim_s | rim_e, 'dne': rim_e, 'dsw': rim_s, 'cse': rim_s & rim_e, 'csw': rim_s & (u < 3), 'cne': rim_e & (v < 3)}.get(base)
    if rim is not None:
        far = np.where(rim_s & (base not in ('dne', 'cne')) & ~(rim_e & (right > below) & (base == 'dse')), below, right)
        far = np.minimum(below, right) if base == 'cse' else far
        rgb = out[..., :3]
        lay(rgb, rim, pick(GOLD, np.where(far == 0, .05, np.where(far == 1, .62, .42))))
        m = m | rim
    out[..., 3] = np.where(m, 255, 0)
    out[~m] = 0
    return out


# ----------------------------------------------------------------------------------------------------------------- bridges
def chain(img, along, across, at, t=0):
    """iron links along a line `across == at`"""
    q = along % 8
    d = across - at
    link = (np.abs(d) <= 1) & (q < 6) | (np.abs(d) <= 2) & (q > 0) & (q < 5)
    hole = (d == 0) & (q > 1) & (q < 4)
    lay(img, link, pick(IRON, np.where(d < 0, .78, np.where(d == 0, .58, .34))))
    lay(img, hole, IRON[0])
    lay(img, (np.abs(d) <= 0) & (q >= 5), IRON[4])


def bridge(kind, axis, under):
    """a walkable tile: the bridge over the picture of what lies below it. axis h: it runs west to east"""
    img = under.copy()
    a, c = (X, Y % T) if axis == 'h' else (Y, X % T)
    if kind == 'chain':
        k = a // 5
        r = rng(4101)
        short, tone = r.randint(0, 3, 64)[k % 64], r.uniform(-.13, .13, 64)[k % 64]
        plank = (a % 5 < 4) & (c >= 5 + short) & (c < 27 - r.randint(0, 3, 64)[k % 64])
        gone = r.uniform(0, 1, 64)[k % 64] < .07
        val = .62 + tone + .08 * smooth(4103, 16) + np.where(a % 5 == 0, .14, 0) - np.where(a % 5 == 3, .20, 0)
        lay(img, (a % 5 < 4) & (c >= 27) & (c < 30) & ~gone, PLANK[0])
        lay(img, plank & ~gone, pick(PLANK, val))
        lay(img, plank & ~gone & ((c == 9) | (c == 22)) & (a % 5 == 1), PLANK[0])
        chain(img, a, c, 4)
        chain(img, a, c, 26)
    elif kind == 'ivory':
        k = a // 8
        r = rng(4201)
        deck = (c >= 6) & (c < 24)
        val = .84 + r.uniform(-.09, .06, 16)[k % 16] + .05 * smooth(4202, 16)
        lay(img, deck, pick(MARBLE, val))
        lay(img, deck & ((a % 8 == 7) | (c == 14) & (a % 8 < 7)), MARBLE[2])
        lay(img, deck & (c == 6), MARBLE[2])
        for lo, side in ((3, False), (24, True)):
            d = c - lo
            q = (a + d) % 4
            lay(img, (d >= 0) & (d < 4), GOLD[np.array([2, 4, 5, 3])][q])
            lay(img, d == 0, GOLD[4])
            lay(img, d == 3, GOLD[1])
        lay(img, (c >= 28) & (c < 31), GOLD[2 if axis == 'h' else 1])
        lay(img, c == 30, GOLD[0])
    return img


def rainbow(axis, under, t=0):
    """seven bands of light with a shine that runs along them"""
    img = under.copy()
    a, c = (X, Y % T) if axis == 'h' else (Y, X % T)
    band = (c - 2) // 4
    on = (c >= 2) & (c < 30)
    col = PRISM[np.clip(band, 0, 6)].astype(float)
    shine = ((a + c - t * 16 // PHASES) % 16 < 3)
    light = np.where(shine, .46, np.where((c - 2) % 4 == 0, .18, 0))[..., None]
    col = col * (1 - light) + 255 * light
    star = under.max(axis=2) > 150
    lay(img, on, col.astype(np.uint8))
    lay(img, on & star, np.full(3, 255, np.uint8))
    lay(img, (c == 1) | (c == 30), STAR[5])
    return img


def broken(img, axis, under):
    """the bridge's last tile: the deck breaks off half way"""
    a = Y % T if axis == 'v' else X % T
    c = X % T if axis == 'v' else Y % T
    r = rng(4301)
    end = 13 + np.repeat(r.randint(0, 9, 11), 3)[c % 32] + (c % 3 == 1)
    out = img.copy()
    gone = a >= end
    out[gone] = under[gone]
    lay(out, ~gone & (a >= end - 1) & (c >= 3) & (c < 31), MARBLE[0])
    for k in range(9):
        x, y = r.randint(5, 26), r.randint(20, 31)
        crumb = (np.abs(c - x) + np.abs(a - y) <= (1 if k % 3 else 2)) & gone
        lay(out, crumb, MARBLE[3 + k % 3])
    return out


GROUNDS = {'basalt': basalt, 'basalt_hot': lambda t=0: basalt(t, True), 'magma': magma, 'flesh': flesh, 'souls': souls, 'grate': grate,
           'stars': stars, 'marble': marble, 'cloud': cloud}
