#!/usr/bin/env python3
"""The shape of a campaign zone (O1110; server/README.md "Campaign zones: large and irregular (O1110)").

Before, a zone was a camp and one room on each other side of its box, joined through the middle by straight ways: on the
map every hunt read as a letter E or a trident in a square. Here a zone is a web: a spine wanders from the side the
zone is entered to its far end, one to three arms leave it, rooms of many sizes stand along both, and every room is
joined to its neighbours, some by more than one way (loops to hunt round). The boss room hangs off the far end by one
way. What the web does not cover stays rock, thicket or open land, so no two outlines are alike and none is a box.

Pure functions on tile rectangles (x, y, w, h), 0-based and local to the zone; deterministic by the random.Random given.
"""
import math

import area_plan_core as C

GAP = C.GAP + 2             # rooms stand at least this far apart: rock to see between two of them
EDGE = 4                    # and this far off the box
LOOPS = 0.6                 # share of the neighbour ways past the shortest tree that are kept
REACH = 0.21                # a room's middle lies within this share of the box's short side of the spine or an arm
WEBS, GOOD_WEBS = 40, 8      # webs drawn for a floor: the best of the first GOOD_WEBS, more while none joins up
ROOM_TILES = 1500           # box tiles a room of the web is made for
SIZES = {                   # room sides (low, high) of a small, a middle and a large room, by the kind of the biome
    'waste': (((14, 19), 3), ((20, 27), 4), ((28, 36), 2)),
    'cave': (((13, 18), 3), ((19, 25), 4), ((26, 34), 2)),
    'dungeon': (((9, 13), 3), ((14, 20), 4), ((21, 28), 2)),
}
STEP = 9                    # the middles of a built zone's rooms stand on every STEP-th row and column: two halls are then one
                            # line or far apart, never two lines with a sliver of wall between them


def middle(r):
    return r[0] + (r[2] - 1) // 2, r[1] + (r[3] - 1) // 2


def snap(r, box):
    """the room moved so its middle is on the lattice of STEP, still inside the box"""
    out = []
    for i in (0, 1):
        m = r[i] + (r[i + 2] - 1) // 2
        at = r[i] + int(round(m / float(STEP))) * STEP - m
        while at < box[i]:
            at += STEP
        while at + r[i + 2] > box[i + 2]:
            at -= STEP
        out.append(at)
    return (out[0], out[1], r[2], r[3])


def apart(a, b, gap=GAP):
    return a[0] + a[2] + gap <= b[0] or b[0] + b[2] + gap <= a[0] or a[1] + a[3] + gap <= b[1] or b[1] + b[3] + gap <= a[1]


def seg_dist(p, a, b):
    """the distance of a point to a segment"""
    vx, vy = b[0] - a[0], b[1] - a[1]
    n = float(vx * vx + vy * vy)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / n)) if n else 0.0
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def side_spot(rng, side, w, h, box, lat=(0.12, 0.88)):
    """a (w, h) room against one side of the box, anywhere along it"""
    x1, y1, x2, y2 = box
    t = rng.uniform(*lat)
    x = {'w': x1, 'e': x2 - w}.get(side, x1 + int(t * max(0, x2 - x1 - w)))
    y = {'n': y1, 's': y2 - h}.get(side, y1 + int(t * max(0, y2 - y1 - h)))
    return (x, y, w, h)


def spine(rng, start, end, box, arms):
    """the segments the rooms stand along: start to end over two or three bends, and `arms` arms that leave it"""
    x1, y1, x2, y2 = box
    dx, dy = end[0] - start[0], end[1] - start[1]
    n = math.hypot(dx, dy) or 1.0
    px, py = -dy / n, dx / n
    wide = min(x2 - x1, y2 - y1)
    pts = [start]
    sign = rng.choice((-1, 1))
    bends = rng.randint(2, 3)
    for i in range(1, bends + 1):
        t = (i + rng.uniform(-0.2, 0.2)) / (bends + 1.0)
        off = sign * wide * rng.uniform(0.12, 0.34)
        sign = -sign if rng.random() < 0.75 else sign
        pts.append((min(x2, max(x1, start[0] + dx * t + px * off)), min(y2, max(y1, start[1] + dy * t + py * off))))
    pts.append(end)
    segs = list(zip(pts, pts[1:]))
    side = rng.choice((-1, 1))
    for _ in range(arms):
        root = pts[rng.randint(1, len(pts) - 2)]
        a = math.atan2(dy, dx) + side * rng.uniform(0.8, 2.0)
        side = -side
        ln = wide * rng.uniform(0.35, 0.6)
        segs.append((root, (min(x2, max(x1, root[0] + math.cos(a) * ln)), min(y2, max(y1, root[1] + math.sin(a) * ln)))))
    return segs


def fill(rng, segs, box, taken, want, kind, reach):
    """rooms along the segments, off the ones taken: a large one is tried first, the small ones fill what is left"""
    x1, y1, x2, y2 = box
    rows = SIZES[kind]
    order = [k for k, (_r, n) in enumerate(rows) for _ in range(n)]
    sizes = sorted((order[i % len(order)] for i in range(want)), reverse=True)
    out = []
    for k in sizes:
        got = None
        for kk in range(k, -1, -1):
            lo, hi = rows[kk][0]
            for _ in range(60):
                w, h = rng.randint(lo, hi), rng.randint(lo, hi)
                if kind == 'dungeon' and kk and rng.random() < 0.45:      # a hall: long and narrow
                    w, h = (w, max(9, h // 2)) if rng.random() < 0.5 else (max(9, w // 2), h)
                a, b = segs[rng.randrange(len(segs))]
                t = rng.random()
                cx = a[0] + (b[0] - a[0]) * t + rng.uniform(-reach, reach)
                cy = a[1] + (b[1] - a[1]) * t + rng.uniform(-reach, reach)
                r = (int(cx - w / 2.0), int(cy - h / 2.0), w, h)
                if kind == 'dungeon':
                    r = snap(r, box)
                if r[0] < x1 or r[1] < y1 or r[0] + w > x2 or r[1] + h > y2:
                    continue
                if min(seg_dist(middle(r), *s) for s in segs) <= reach and all(apart(r, q) for q in taken + out):
                    got = r
                    break
            if got:
                break
        if got:
            out.append(got)
    return out


def crosses(a, b, room, direct, width=4):
    """does the way between two rooms' middles run through a third room (a corridor: do both its bends)"""
    ca, cb = middle(a), middle(b)
    ways = [[ca, cb]] if direct else [[ca, (cb[0], ca[1]), cb], [ca, (ca[0], cb[1]), cb]]
    m = width + (7 if direct else 2)        # a winding way leaves its line by a few tiles
    x1, y1, x2, y2 = room[0] - m, room[1] - m, room[0] + room[2] + m, room[1] + room[3] + m

    def hit(p, q):
        n = int(max(abs(q[0] - p[0]), abs(q[1] - p[1]))) or 1
        return any(x1 <= p[0] + (q[0] - p[0]) * i / n < x2 and y1 <= p[1] + (q[1] - p[1]) * i / n < y2 for i in range(n + 1))
    return all(any(hit(p, q) for p, q in zip(w, w[1:])) for w in ways)


def join(rng, rooms, boss=None, leaf=(), direct=True):
    """[(name, name)] ways between the rooms {name: rect}: the shortest tree, then LOOPS of the other neighbour ways
    (no room inside the circle over the two middles), none through the boss room, which hangs off its nearest room by
    one way; a `leaf` room gets the tree's ways only. None when the boss room cuts the rooms in two"""
    names = [n for n in rooms if n != boss]
    mid = {n: middle(r) for n, r in rooms.items()}
    d2 = lambda a, b: (mid[a][0] - mid[b][0]) ** 2 + (mid[a][1] - mid[b][1]) ** 2
    pairs = sorted((d2(a, b), a, b) for i, a in enumerate(names) for b in names[i + 1:])
    if boss:
        pairs = [p for p in pairs if not crosses(rooms[p[1]], rooms[p[2]], rooms[boss], direct)]
    up = {n: n for n in names}

    def root(n):
        while up[n] != n:
            n = up[n]
        return n
    out, more = [], []
    for d, a, b in pairs:
        ra, rb = root(a), root(b)
        if ra != rb:
            up[ra] = rb
            out.append((a, b))
        elif a not in leaf and b not in leaf and not any(d2(a, c) + d2(b, c) < d for c in names if c not in (a, b)):
            more.append((a, b))
    if len({root(n) for n in names}) > 1:
        return None
    out += [p for p in more if rng.random() < LOOPS]
    if boss:
        near = [n for n in names if n not in leaf] or names
        out.append((min(near, key=lambda n: (d2(n, boss), n)), boss))
    return out


def web(rng, box, kind, start, end, fixed, boss=None, leaf=(), arms=None, prefix='h'):
    """the rooms and ways of one floor. box (x1, y1, x2, y2) the room there is; start / end the points the spine
    joins; fixed {name: rect} rooms that stand already. -> ({name: rect} of all of them, [(name, name)])"""
    w, h = box[2] - box[0], box[3] - box[1]
    want = max(3, min(C.MAX_ZONES_PER_FLOOR - len(fixed), w * h // ROOM_TILES))
    reach = max(8.0, REACH * min(w, h))
    best = None
    for k in range(WEBS):
        n = arms if arms is not None else rng.randint(1, 3)
        segs = spine(rng, start, end, box, n)
        got = fill(rng, segs, box, list(fixed.values()), want, kind, reach)
        rooms = dict(fixed)
        rooms.update(('%s%d' % (prefix, i + 1), r) for i, r in enumerate(got))
        ways = join(rng, rooms, boss, leaf, kind != 'dungeon')
        if ways is None:
            continue
        # the web with the most room, and wide: its rooms' span against the box
        xs = [v for r in rooms.values() for v in (r[0], r[0] + r[2])]
        ys = [v for r in rooms.values() for v in (r[1], r[1] + r[3])]
        span = (max(xs) - min(xs)) * (max(ys) - min(ys)) / float(w * h)
        score = sum(r[2] * r[3] for r in got) * (0.5 + span)
        if best is None or score > best[0]:
            best = (score, rooms, ways)
        if k >= GOOD_WEBS - 1:
            break
    if best is None:
        raise C.LayoutError('no web of rooms fits in %dx%d round %s' % (w, h, ', '.join(sorted(fixed))))
    return best[1], best[2]
