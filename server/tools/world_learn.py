#!/usr/bin/env python3
"""Learn how a whole world map is built (O854; server/README.md "World learner (O854)").

    python3 -I server/tools/world_learn.py MAP.otbm --items ITEMS_DIR [--spawns SPAWN.xml] [--houses HOUSE.xml]
                                           [--monsters DATA_DIR | LEVELS.csv] --out PROFILE.json

ITEMS_DIR holds items.otb and items.xml. --spawns and --houses default to the files the map header names, next to the
map. --monsters gives the monster levels: a server data folder (monster/monsters.xml, the level estimate of
gen_bounty_pool.py) or a CSV with the columns name,level. Without it the hunts have no level band.

The map is read once into flat arrays (tools/map/otbm.py: x, y, z, flags, house and the item stack of each tile) and
every measure runs on them in numpy; the region classes are per chunk of 32 x 32 tiles of one floor. No Python object
per tile is kept (Python loops only over links, hunts, houses, cities and temples).

The profile (schema chaos-world-profile/1, keys in server/tools/areaplan/world_profiles/README.md) holds statistics
only: shares, histograms and percentiles. Never a position, a coordinate or a tile layout; `problems()` refuses a
profile with a position field or a nested list. The sections:
  regions  every chunk gets a region class by the rules of CHUNK_RULES (ground kinds by item name, walls, trees,
           houses, protection zone, the temple, the floor); shares per floor and per land mass (surface clusters)
  floors   ground per floor, what lies under each surface class, how many floors stack under a column
  links    stairs, ramps, ladders, holes, rope spots, grates and teleports: counts per km2 (a million ground tiles),
           spacing, the region classes they join, the floors they join
  hunts    clusters of walkable tiles within HUNT_R of a monster, joined across floors by links: area, floors,
           corridor widths, rooms, loops, dead ends, entrances, packs, distance from the temple, the hunt graph, levels
  cities   houses grouped into cities: house sizes, houses per street, street widths, temple size, depots, footprint,
           distance from the temple to the first hunt
  terrain  water, mountain, lava, swamp and forest: blob sizes, widths, shore and edge pieces
  ids      per region class the ground families and the ground, wall, nature and edge ids by share
Learn from our own maps only (our world map, a compiled plan), never from an imported or third-party map.
Python 3 and numpy.
"""
import argparse
import csv
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

SCHEMA = 'chaos-world-profile/1'
CHUNK = 32
SURFACE = 7
MILLION = 1000000.0

HUNT_R = 5              # a hunt: walkable tiles within this of a monster (audit_hunts REGION_R is 6 round a whole pack)
HUNT_MIN_MONSTERS = 3
HUNT_MIN_TILES = 30
HUNT_GAP_CELL = 8       # hunts whose tiles lie in neighbouring 8 x 8 cells of a floor are neighbours in the hunt graph
PACK_GAP = 2            # monsters this close on a floor are one pack
ROOM_WIDTH = 4          # a hunt tile whose shorter walkable run is 4+ is room, else corridor
CITY_GAP = 40           # houses this close (centre to centre) are one city
TEMPLE_CAP = 4000
STREET_CAP = 64
MIN_CONTINENT = 16      # surface clusters of 16+ chunks are land masses, smaller ones islands
TOP_IDS = 24

GROUND_KINDS = ('none', 'plain', 'cave', 'road', 'built', 'water_deep', 'water_shallow', 'lava', 'swamp', 'sewer',
                'mountain')
GK = {k: i for i, k in enumerate(GROUND_KINDS)}
# ground kind by the items.xml name, first match; water is deep when it blocks, else shallow; no match: plain
GROUND_NAME_RULES = (
    ('lava', r'\b(lava|magma)\b'),
    ('sewer', r'\b(sewer|drain)'),
    ('swamp', r'\b(swamp|bog|marsh|mud|slime)\b'),
    ('water', r'\b(water|sea|ocean|lake|river)\b'),
    ('mountain', r'\b(mountain|rock face|cliff)\b'),
    ('road', r'\b(road|street|cobbles?|cobblestones?|paving|pavement|path)\b'),
    ('cave', r'\b(cave|muddy|earth|rocky|rock soil)\b'),
    ('built', r'\b(floor|tiles?|marble|wooden|wood|planks?|parquet|carpet|flagstones?|bricks?)\b'),
    ('plain', r'.'),
)
TREE = re.compile(r'\b(trees?|palm|pine|fir|oak|willow|birch|cypress|conifer)\b', re.I)
MOUNTAIN_WALL = re.compile(r'\b(mountain|cliff|rock face|rocks?)\b', re.I)
DEPOT = re.compile(r'\b(depot|locker)\b', re.I)
COUNTER = re.compile(r'\bcounter\b', re.I)

# item bits
B_BLOCK, B_WALL, B_TREE, B_NATURE, B_BORDER, B_DOOR, B_FLOORCHG, B_LIGHT, B_FURN, B_DEPOT, B_COUNTER, B_MWALL = \
    (1 << i for i in range(12))

REGION_CLASSES = ('city', 'house_block', 'temple', 'road', 'forest', 'plain', 'water_shallow', 'water_deep', 'swamp',
                  'sewer', 'lava', 'mountain', 'cave', 'dungeon', 'void')
# chunk rules, first match: (class, floors, minimum shares, maximum shares). Shares are of the chunk's ground tiles,
# but `area` (ground tiles / 1024). floors: any, surface (z <= 7: the ground and the floors above it), under (z > 7).
# Features: house, pz (protection zone outside houses), temple, wall, tree, mountain (ground or rock wall), built,
# road, lava, water (deep and shallow), water_deep, water_shallow, wet (swamp, sewer, shallow water), sewer, swamp.
CHUNK_RULES = (
    ('void', 'any', {}, {'area': 0.05}),
    ('temple', 'any', {'temple': 0.02}, {}),
    ('house_block', 'any', {'house': 0.30}, {}),
    ('city', 'surface', {'house': 0.05}, {}),
    ('city', 'surface', {'pz': 0.25}, {}),
    ('lava', 'any', {'lava': 0.20}, {}),
    ('water_deep', 'any', {'water_deep': 0.50}, {}),
    ('sewer', 'under', {'sewer': 0.05}, {}),
    ('sewer', 'under', {'wet': 0.10, 'built': 0.20}, {}),
    ('swamp', 'any', {'swamp': 0.20}, {}),
    ('water_shallow', 'any', {'water_shallow': 0.30}, {}),
    ('mountain', 'any', {'mountain': 0.35}, {}),
    ('road', 'surface', {'road': 0.15}, {}),
    ('forest', 'surface', {'tree': 0.08}, {}),
    ('dungeon', 'any', {'built': 0.30, 'wall': 0.08}, {}),
    ('dungeon', 'under', {'built': 0.40}, {}),
    ('cave', 'under', {}, {}),
    ('plain', 'any', {}, {}),
)
FORBIDDEN = ('positions', 'position', 'pos', 'coords', 'coordinates', 'tiles', 'layout', 'cells', 'map', 'rows', 'grid',
             'x', 'y', 'origin', 'box')
SECTIONS = ('regions', 'floors', 'links', 'hunts', 'cities', 'terrain', 'ids')

SIZE_EDGES = (1, 8, 32, 128, 512, 2048, 8192, 32768)
HUNT_AREA_EDGES = (30, 100, 200, 400, 800, 1600, 3200, 6400)
ROOM_EDGES = (1, 16, 32, 64, 128, 256, 512)
DIST_EDGES = (0, 25, 50, 100, 200, 400, 800, 1600)
SPACING_EDGES = (0, 4, 8, 16, 32, 64, 128, 256)
LEVEL_EDGES = (1, 25, 50, 100, 150, 200, 300, 400, 600, 800, 1000, 1500, 2000, 2500)
HOUSE_EDGES = (1, 13, 25, 50, 100, 180)
CITY_HOUSE_EDGES = (1, 5, 10, 25, 50, 100, 200)
FOOT_EDGES = (0, 1024, 4096, 16384, 65536, 262144)


class LearnError(Exception):
    pass


# ------------------------------------------------------------------------------------------------ small helpers
def rnd(v, d=4):
    return round(float(v), d)


def shares(counts, digits=4, top=None):
    """{key: share} sorted by key; with top, the top keys by count and the rest summed as `_rest`"""
    total = float(sum(counts.values()))
    if not total:
        return {}
    items = sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))
    if top is not None and len(items) > top:
        rest = sum(v for _k, v in items[top:])
        items = items[:top] + [('_rest', rest)]
    return {str(k): round(v / total, digits) for k, v in sorted(items, key=lambda kv: str(kv[0]))}


def count_hist(values, cap):
    out = {}
    for v in values:
        v = int(v)
        k = str(v) if v < cap else '%d+' % cap
        out[k] = out.get(k, 0) + 1
    return shares(out)


def bucket(v, edges):
    for i in range(len(edges) - 1):
        if v < edges[i + 1]:
            return '%d-%d' % (edges[i], edges[i + 1])
    return '%d+' % edges[-1]


def bucket_hist(values, edges):
    out = {}
    for v in values:
        k = bucket(v, edges)
        out[k] = out.get(k, 0) + 1
    return shares(out)


def stats(values):
    if not len(values):
        return dict(n=0)
    a = np.asarray(values, np.float64)
    return dict(n=int(len(a)), min=rnd(a.min(), 2), p25=rnd(np.percentile(a, 25), 2), median=rnd(np.median(a), 2),
                p75=rnd(np.percentile(a, 75), 2), max=rnd(a.max(), 2), mean=rnd(a.mean(), 2))


def tkey(x, y, z):
    return (np.asarray(z, np.int64) << 32) | (np.asarray(y, np.int64) << 16) | np.asarray(x, np.int64)


def unkey(k):
    k = np.asarray(k, np.int64)
    return k & 0xFFFF, (k >> 16) & 0xFFFF, k >> 32


def lookup(sorted_keys, q):
    """index of each key of q in sorted_keys, -1 when absent"""
    q = np.asarray(q, np.int64)
    if not len(sorted_keys):
        return np.full(len(q), -1, np.int64)
    i = np.searchsorted(sorted_keys, q)
    i2 = np.minimum(i, len(sorted_keys) - 1)
    return np.where(sorted_keys[i2] == q, i2, -1)


def _cc(n, a, b):
    """connected components of n nodes and the edges (a, b): a root label per node (hook and compress)"""
    lab = np.arange(n, dtype=np.int64)
    if not len(a):
        return lab
    while True:
        la, lb = lab[a], lab[b]
        m = np.minimum(la, lb)
        new = lab.copy()
        np.minimum.at(new, la, m)
        np.minimum.at(new, lb, m)
        while True:
            nn = new[new]
            if np.array_equal(nn, new):
                break
            new = nn
        if np.array_equal(new, lab):
            return lab
        lab = new


def runs(keys_sorted):
    """(run id, run length) of each key of sorted tile keys: a run is consecutive x on one row"""
    n = len(keys_sorted)
    if not n:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    start = np.ones(n, bool)
    start[1:] = keys_sorted[1:] != keys_sorted[:-1] + 1
    rid = np.cumsum(start) - 1
    ln = np.bincount(rid)
    return rid, ln[rid]


def widths(keys):
    """per tile key (any order, unique) the shorter of its east-west and north-south runs within the set"""
    keys = np.asarray(keys, np.int64)
    if not len(keys):
        return np.zeros(0, np.int64)
    o = np.argsort(keys)
    _r, ew = runs(keys[o])
    x, y, z = unkey(keys)
    t = (z << 32) | (x << 16) | y
    o2 = np.argsort(t)
    _r2, ns = runs(t[o2])
    w1 = np.empty(len(keys), np.int64)
    w1[o] = ew
    w2 = np.empty(len(keys), np.int64)
    w2[o2] = ns
    return np.minimum(w1, w2)


def label(keys, conn=8):
    """component label (0..k-1) of each tile key (any order, unique) by 4- or 8-neighbour steps on its floor"""
    keys = np.asarray(keys, np.int64)
    n = len(keys)
    if not n:
        return np.zeros(0, np.int64)
    o = np.argsort(keys)
    ks = keys[o]
    rid, _ln = runs(ks)
    nr = int(rid[-1]) + 1
    first = np.flatnonzero(np.r_[True, rid[1:] != rid[:-1]])
    last = np.r_[first[1:] - 1, n - 1]
    x0 = ks[first] & 0xFFFF
    x1 = ks[last] & 0xFFFF
    row = ks[first] >> 16                      # z << 16 | y
    ext = 1 if conn == 8 else 0
    S = np.int64(1 << 17)
    K1 = row * S + x1
    K0 = row * S + x0
    lo = np.searchsorted(K1, (row - 1) * S + (x0 - ext), 'left')
    hi = np.searchsorted(K0, (row - 1) * S + (x1 + ext), 'right')
    cnt = np.maximum(hi - lo, 0)
    a = np.repeat(np.arange(nr), cnt)
    if len(a):
        off = np.arange(len(a)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        b = np.repeat(lo, cnt) + off
        same = (row[b] == row[a] - 1)
        a, b = a[same], b[same]
    else:
        b = a
    lab = _cc(nr, a, b)
    _u, comp = np.unique(lab, return_inverse=True)
    out = np.empty(n, np.int64)
    out[o] = comp.reshape(-1)[rid]
    return out


# ------------------------------------------------------------------------------------------------ items
class Items:
    """per item id: ground kind (GK), bits (B_*), the name; from items.otb and items.xml"""

    def __init__(self, items_dir):
        from itemdb import ItemDB, C
        otb, xml = os.path.join(items_dir, 'items.otb'), os.path.join(items_dir, 'items.xml')
        if not os.path.isfile(otb):
            raise LearnError('no items.otb in %s' % items_dir)
        self.otb, self.xml = otb, xml if os.path.isfile(xml) else None
        db = ItemDB(otb, self.xml)
        self.db = db
        N = 65536
        self.gk = np.zeros(N, np.uint8)
        self.bits = np.zeros(N, np.uint32)
        self.name = db.name
        rules = [(k, re.compile(r, re.I)) for k, r in GROUND_NAME_RULES]
        for sid in np.flatnonzero(db.known):
            sid = int(sid)
            nm = db.name[sid] or ''
            cls = int(db.cls[sid])
            b = B_BLOCK if int(db.flags[sid]) & 1 else 0
            if cls == C['ground']:
                kind = next(k for k, rx in rules if rx.search(nm or '?'))
                if kind == 'water':
                    kind = 'water_deep' if b else 'water_shallow'
                self.gk[sid] = GK[kind]
            elif cls == C['border']:
                b |= B_BORDER
            elif cls == C['wall']:
                b |= B_WALL
                if MOUNTAIN_WALL.search(nm):
                    b |= B_MWALL
            elif cls == C['nature']:
                b |= B_NATURE
                if TREE.search(nm) and b & B_BLOCK:
                    b |= B_TREE
            elif cls == C['door']:
                b |= B_DOOR
            elif cls == C['floorchg']:
                b |= B_FLOORCHG
            elif cls == C['furniture']:
                b |= B_FURN
            if db.light[sid]:
                b |= B_LIGHT
            if DEPOT.search(nm):
                b |= B_DEPOT
            if COUNTER.search(nm):
                b |= B_COUNTER
            self.bits[sid] = b

    def teleport_ids(self):
        import items_xml as IX
        return {int(i) for i in np.flatnonzero(self.db.group == 7)} | IX.teleport_ids(self.xml)


# ------------------------------------------------------------------------------------------------ the world
class World:
    """the map as arrays: per tile ground kind, bits, walkable; sorted keys for lookups"""

    def __init__(self, m, items):
        self.m, self.it = m, items
        t = m.tiles
        n = len(m)
        if not n:
            raise LearnError('the map has no tile')
        self.x = t['x'].astype(np.int64)
        self.y = t['y'].astype(np.int64)
        self.z = t['z'].astype(np.int64)
        self.house = t['house']
        self.pz = (t['flags'] & 1) > 0
        cnt = t['cnt'].astype(np.int64)
        off = t['off'].astype(np.int64)
        has = cnt > 0
        nitems = len(m.items)
        first = m.items[np.minimum(off, max(nitems - 1, 0))].astype(np.int64) if nitems else np.zeros(n, np.int64)
        isground = has & (items.db.group[first] == 1) if nitems else has
        self.ground = np.where(isground, first, 0)
        self.gk = np.where(isground, items.gk[self.ground], 0).astype(np.uint8)
        ib = items.bits[m.items.astype(np.int64)] if nitems else np.zeros(0, np.uint32)
        bits = np.zeros(n, np.uint32)
        if nitems:
            red = np.bitwise_or.reduceat(ib, np.minimum(off, nitems - 1))
            bits = np.where(has, red, 0).astype(np.uint32)
        self.bits = bits
        self.has_ground = isground
        self.walk = isground & ((self.bits & B_BLOCK) == 0)
        self.key = m.key
        self.skey, self.order = m.skey, m.order
        self.owner = np.repeat(np.arange(n, dtype=np.int32), cnt)

    def index(self, keys):
        i = lookup(self.skey, keys)
        return np.where(i >= 0, self.order[np.maximum(i, 0)], -1) if len(i) else i

    def walk_at(self, keys):
        i = self.index(keys)
        return (i >= 0) & self.walk[np.maximum(i, 0)]



# ------------------------------------------------------------------------------------------------ regions
def chunk_features(w, temple_mask):
    """(chunk keys, {feature: counts per chunk}, chunk index per tile)"""
    ck = (w.z << 32) | ((w.y // CHUNK) << 16) | (w.x // CHUNK)
    keys, inv = np.unique(ck, return_inverse=True)
    inv = inv.reshape(-1)
    nc = len(keys)
    g = w.has_ground

    def c(mask):
        return np.bincount(inv, weights=(mask & g).astype(np.float64), minlength=nc)
    gk = w.gk
    f = dict(
        n=c(np.ones(len(g), bool)), house=c(w.house > 0), pz=c(w.pz & (w.house == 0)), temple=c(temple_mask),
        wall=c((w.bits & B_WALL) > 0), tree=c((w.bits & B_TREE) > 0),
        mountain=c((gk == GK['mountain']) | ((w.bits & B_MWALL) > 0)), built=c(gk == GK['built']),
        road=c(gk == GK['road']), lava=c(gk == GK['lava']), water_deep=c(gk == GK['water_deep']),
        water=c((gk == GK['water_deep']) | (gk == GK['water_shallow'])), water_shallow=c(gk == GK['water_shallow']),
        wet=c((gk == GK['swamp']) | (gk == GK['sewer']) | (gk == GK['water_shallow'])), sewer=c(gk == GK['sewer']),
        swamp=c(gk == GK['swamp']))
    return keys, f, inv


def classify_chunks(keys, f):
    """region class index (into REGION_CLASSES) per chunk by CHUNK_RULES"""
    nc = len(keys)
    z = keys >> 32
    n = f['n']
    sh = {k: np.where(n > 0, v / np.maximum(n, 1), 0.0) for k, v in f.items() if k != 'n'}
    sh['area'] = n / float(CHUNK * CHUNK)
    out = np.full(nc, -1, np.int64)
    for cls, floors, mins, maxs in CHUNK_RULES:
        m = out < 0
        if floors == 'surface':
            m &= z <= SURFACE
        elif floors == 'under':
            m &= z > SURFACE
        for k, v in mins.items():
            m &= sh[k] >= v
        for k, v in maxs.items():
            m &= sh[k] < v
        out[m] = REGION_CLASSES.index(cls)
    return out


def chunk_clusters(keys, cls):
    """surface land masses: 4-neighbour groups of the floor 7 chunks that are not void or deep water"""
    z = keys >> 32
    sel = (z == SURFACE) & (cls != REGION_CLASSES.index('void')) & (cls != REGION_CLASSES.index('water_deep'))
    cx, cy = keys[sel] & 0xFFFF, (keys[sel] >> 16) & 0xFFFF
    lab = label(tkey(cx, cy, np.zeros(len(cx), np.int64)), conn=4)
    groups = []
    for g in range(int(lab.max()) + 1 if len(lab) else 0):
        c = cls[sel][lab == g]
        groups.append(dict(chunks=int(len(c)), classes=shares({REGION_CLASSES[int(k)]: int((c == k).sum()) for k in np.unique(c)})))
    groups.sort(key=lambda d: (-d['chunks'], json.dumps(d['classes'], sort_keys=True)))
    big = [g for g in groups if g['chunks'] >= MIN_CONTINENT]
    return dict(count=len(big), islands=len(groups) - len(big), sizes=bucket_hist([g['chunks'] for g in groups], (1, 4, 16, 64, 256, 1024)),
                largest=big[:8])


def floor_section(w, keys, cls):
    z = keys >> 32
    ground_by_z, walk_by_z = {}, {}
    for zz in np.unique(w.z[w.has_ground]):
        sel = w.z == zz
        ground_by_z[str(int(zz))] = int((w.has_ground & sel).sum())
        walk_by_z[str(int(zz))] = int((w.walk & sel).sum())
    total_g = float(sum(ground_by_z.values())) or 1.0
    void = REGION_CLASSES.index('void')
    col = (keys & 0xFFFFFFFF)          # chunk column (cy << 16 | cx)
    surf = {int(c): int(k) for c, k, zz in zip(col, cls, z) if zz == SURFACE and k != void}
    under, depth, above = {}, {}, {}
    for c, k, zz in zip(col.tolist(), cls.tolist(), z.tolist()):
        if k == void or c not in surf:
            continue
        if zz > SURFACE:
            s = REGION_CLASSES[surf[c]]
            under.setdefault(s, {})
            under[s][REGION_CLASSES[k]] = under[s].get(REGION_CLASSES[k], 0) + 1
            depth[c] = depth.get(c, 0) + 1
        elif zz < SURFACE:
            above[c] = above.get(c, 0) + 1
    return dict(
        content={k: rnd(v / total_g) for k, v in ground_by_z.items()},
        walkable={k: rnd(walk_by_z[k] / max(1, v)) for k, v in ground_by_z.items()},
        under_surface={s: shares(v) for s, v in sorted(under.items())},
        stack_depth=count_hist([depth.get(c, 0) for c in surf], 5),
        floors_above=count_hist([above.get(c, 0) for c in surf], 4))


# ------------------------------------------------------------------------------------------------ temples, links
def temples(w):
    """[(town temple key, tile indices of the protection zone round it)]"""
    out = []
    for _tid, _name, (tx, ty, tz) in sorted(w.m.towns):
        start = int(tkey(tx, ty, tz))
        seen, todo = {start}, [start]
        got = []
        while todo and len(got) < TEMPLE_CAP:
            k = todo.pop()
            i = w.index(np.array([k]))[0]
            if i < 0 or not w.walk[i] or not w.pz[i] or w.house[i]:
                continue
            got.append(int(i))
            for d in (1, -1, 1 << 16, -(1 << 16)):
                q = k + d
                if q not in seen:
                    seen.add(q)
                    todo.append(q)
        out.append((start, got))
    return out


def find_links(w, items):
    """[dict(kind, src key, land key)] of every live floor change and teleport, and the count of dead floor changes"""
    import otbm
    import check_dead_holes as CD
    kinds = CD.Kinds.from_files(items.otb, items.xml)
    out, dead = [], 0
    for p, ids, r in CD.changes(kinds, CD.MapWorld(w.m), CD.positions_with_changes(w.m, kinds)):
        if r['dead']:
            dead += 1
            continue
        kind = kinds.label(ids[0])
        if kind == 'roof':
            continue
        out.append(dict(kind=kind, dir=r['dir'], src=int(tkey(*p)), land=int(tkey(*r['land']))))
    for ti, _iid, dest in otbm.teleports(w.m, items.teleport_ids()):
        if tuple(dest) == (0, 0, 0):
            continue
        out.append(dict(kind='teleport', dir='teleport', src=int(w.key[ti]), land=int(tkey(*dest))))
    out.sort(key=lambda d: (d['src'], d['land'], d['kind']))
    return out, dead


def link_section(w, links, dead, chunk_class_of):
    total_ground = float(w.has_ground.sum()) or 1.0
    counts = {}
    for l in links:
        counts[l['kind']] = counts.get(l['kind'], 0) + 1
    joins, joins_kind, vertical, tele_range, tele_cross = {}, {}, {}, [], 0
    for l in links:
        a, b = chunk_class_of(l['src']), chunk_class_of(l['land'])
        j = '%s>%s' % (a, b)
        joins[j] = joins.get(j, 0) + 1
        jk = joins_kind.setdefault(l['kind'], {})
        jk[j] = jk.get(j, 0) + 1
        za, zb = l['src'] >> 32, l['land'] >> 32
        v = '%d>%d' % (za, zb)
        vertical[v] = vertical.get(v, 0) + 1
        if l['kind'] == 'teleport':
            sx, sy, _ = unkey(l['src'])
            lx, ly, _ = unkey(l['land'])
            tele_range.append(max(abs(int(sx) - int(lx)), abs(int(sy) - int(ly))))
            tele_cross += int(za != zb)
    # spacing: the nearest other link on the same floor
    spacing = []
    if links:
        src = np.array([l['src'] for l in links], np.int64)
        sx, sy, sz = unkey(src)
        for zz in np.unique(sz):
            idx = np.flatnonzero(sz == zz)
            if len(idx) < 2:
                continue
            for s in range(0, len(idx), 512):
                part = idx[s:s + 512]
                d = np.maximum(np.abs(sx[part, None] - sx[None, idx]), np.abs(sy[part, None] - sy[None, idx]))
                d[d == 0] = 1 << 30
                spacing.extend(d.min(axis=1).tolist())
    ntele = counts.get('teleport', 0)
    return dict(
        count=dict(sorted(counts.items())), dead=dead,
        per_km2={k: rnd(v / (total_ground / MILLION), 2) for k, v in sorted(counts.items())},
        spacing=bucket_hist(spacing, SPACING_EDGES), spacing_stats=stats(spacing),
        joins=shares(joins), joins_by_kind={k: shares(v) for k, v in sorted(joins_kind.items())},
        vertical=shares(vertical),
        teleport_range=bucket_hist(tele_range, DIST_EDGES), teleport_cross_floor=rnd(tele_cross / max(1, ntele)))


# ------------------------------------------------------------------------------------------------ hunts
def read_levels(path):
    """{lower name: level} from a CSV (name,level) or a server data folder"""
    if not path:
        return {}
    if os.path.isdir(path):
        import gen_bounty_pool as B
        return {k.lower(): int(B.estimate_level(m)) for k, m in B.load_monsters(path).items()}
    out = {}
    with open(path, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            try:
                out[r['name'].strip().lower()] = int(float(r['level']))
            except (KeyError, ValueError, AttributeError):
                continue
    return out


def read_spawns(path):
    import hall_order as HO
    if not path or not os.path.isfile(path):
        return []
    return HO.spawn_points(open(path, encoding='latin-1').read())


def find_hunts(w, spawns, links):
    """(hunt label per covered tile, covered keys sorted, monster arrays, hunt of each monster)"""
    pts = [p for p in spawns if 0 <= p[2] <= 15]
    if not pts:
        return None
    mx = np.array([p[0] for p in pts], np.int64)
    my = np.array([p[1] for p in pts], np.int64)
    mz = np.array([p[2] for p in pts], np.int64)
    r = np.arange(-HUNT_R, HUNT_R + 1)
    dx, dy = np.meshgrid(r, r)
    dx, dy = dx.reshape(-1), dy.reshape(-1)
    cov = []
    for s in range(0, len(pts), 4096):
        kx = (mx[s:s + 4096, None] + dx[None, :]).reshape(-1)
        ky = (my[s:s + 4096, None] + dy[None, :]).reshape(-1)
        kz = np.repeat(mz[s:s + 4096], len(dx))
        k = np.unique(tkey(np.maximum(kx, 0), np.maximum(ky, 0), kz))
        cov.append(k[w.walk_at(k)])
    ck = np.unique(np.concatenate(cov)) if cov else np.zeros(0, np.int64)
    if not len(ck):
        return None
    lab = label(ck, conn=8)
    # join floor components by links whose two ends both lie in covered tiles
    a, b = [], []
    for l in links:
        ia, ib = lookup(ck, [l['src']])[0], -1
        land = l['land']
        for d in (0, 1, -1, 1 << 16, -(1 << 16)):
            ib = lookup(ck, [land + d])[0]
            if ib >= 0:
                break
        if ia < 0:   # a stair foot is often a tile nobody stands on long: look round it
            for d in (1, -1, 1 << 16, -(1 << 16)):
                ia = lookup(ck, [l['src'] + d])[0]
                if ia >= 0:
                    break
        if l['kind'] != 'teleport' and ia >= 0 and ib >= 0 and lab[ia] != lab[ib]:
            a.append(lab[ia])
            b.append(lab[ib])
    nl = int(lab.max()) + 1
    root = _cc(nl, np.array(a, np.int64), np.array(b, np.int64))
    _u, hl = np.unique(root[lab], return_inverse=True)
    hl = hl.reshape(-1)
    mi = lookup(ck, tkey(mx, my, mz))
    mh = np.where(mi >= 0, hl[np.maximum(mi, 0)], -1)
    # keep hunts with enough monsters and tiles
    nh = int(hl.max()) + 1
    mons = np.bincount(mh[mh >= 0], minlength=nh)
    area = np.bincount(hl, minlength=nh)
    keep = (mons >= HUNT_MIN_MONSTERS) & (area >= HUNT_MIN_TILES)
    newid = np.full(nh, -1, np.int64)
    newid[keep] = np.arange(int(keep.sum()))
    hl2 = newid[hl]
    sel = hl2 >= 0
    names = [p[3] for p in pts]
    return dict(keys=ck[sel], hunt=hl2[sel], mx=mx, my=my, mz=mz, mh=np.where(mh >= 0, newid[np.maximum(mh, 0)], -1),
                names=names, n=int(keep.sum()))


def hunt_shape(keys):
    """(widths, room sizes, loops, dead ends) of one hunt's tiles"""
    wd = widths(keys)
    room = wd >= ROOM_WIDTH
    rooms_l = label(keys[room], conn=4) if room.any() else np.zeros(0, np.int64)
    cor_l = label(keys[~room], conn=4) if (~room).any() else np.zeros(0, np.int64)
    nr = int(rooms_l.max()) + 1 if len(rooms_l) else 0
    nc = int(cor_l.max()) + 1 if len(cor_l) else 0
    node = np.empty(len(keys), np.int64)
    node[room] = rooms_l
    node[~room] = nr + cor_l
    o = np.argsort(keys)
    sk = keys[o]
    edges = set()
    for d in (1, 1 << 16):
        j = lookup(sk, keys + d)
        ok = j >= 0
        na = node[ok]
        nb = node[o[j[ok]]]
        diff = na != nb
        for u, v in zip(na[diff].tolist(), nb[diff].tolist()):
            edges.add((min(u, v), max(u, v)))
    V = nr + nc
    ea = np.array([e[0] for e in edges], np.int64)
    eb = np.array([e[1] for e in edges], np.int64)
    comp = len(np.unique(_cc(V, ea, eb))) if V else 0
    loops = max(0, len(edges) - V + comp)
    deg = np.bincount(np.r_[ea, eb], minlength=V) if V else np.zeros(0, np.int64)
    dead = int((deg == 1).sum()) if V > 1 else 0
    rsizes = np.bincount(rooms_l).tolist() if nr else []
    return wd, rsizes, loops, dead


def packs(x, y):
    """sizes of the packs: monsters within PACK_GAP of each other (a chain)"""
    n = len(x)
    if not n:
        return []
    d = np.maximum(np.abs(x[:, None] - x[None, :]), np.abs(y[:, None] - y[None, :])) if n <= 3000 else None
    if d is None:
        return [1] * n
    a, b = np.nonzero(np.triu(d <= PACK_GAP, 1))
    lab = _cc(n, a, b)
    return np.unique(lab, return_counts=True)[1].tolist()


def hunt_section(w, hunts, links, levels, temple_keys, chunk_class_of):
    if not hunts or not hunts['n']:
        return dict(count=0), None
    keys, hl, nh = hunts['keys'], hunts['hunt'], hunts['n']
    hx, hy, hz = unkey(keys)
    order = np.argsort(hl, kind='stable')
    bounds = np.searchsorted(hl[order], np.arange(nh + 1))
    # temple distance per hunt: nearest temple (any floor), to the nearest hunt tile
    tdist = np.full(nh, -1, np.int64)
    if temple_keys:
        best = np.full(len(keys), 1 << 30, np.int64)
        for tk in temple_keys:
            tx, ty, _tz = unkey(tk)
            best = np.minimum(best, np.maximum(np.abs(hx - int(tx)), np.abs(hy - int(ty))))
        tdist = np.full(nh, 1 << 30, np.int64)
        np.minimum.at(tdist, hl, best)
    # links: entrances and the hunt graph
    sk = keys
    def hunt_of(k):
        i = lookup(sk, [k])[0]
        return int(hl[i]) if i >= 0 else -1
    ents = np.zeros(nh, np.int64)
    pairs = set()
    for l in links:
        a, b = hunt_of(l['src']), hunt_of(l['land'])
        if a < 0:
            for d in (1, -1, 1 << 16, -(1 << 16)):
                a = hunt_of(l['src'] + d)
                if a >= 0:
                    break
        if a == b:
            continue
        if a >= 0:
            ents[a] += 1
        if b >= 0:
            ents[b] += 1
        if a >= 0 and b >= 0:
            pairs.add((min(a, b), max(a, b)))
    # hunts in neighbouring cells of a floor
    cell = (hz << 32) | ((hy // HUNT_GAP_CELL) << 16) | (hx // HUNT_GAP_CELL)
    cu = np.unique(np.stack([cell, hl], 1), axis=0)
    by_cell = {}
    for c, h in cu.tolist():
        by_cell.setdefault(c, set()).add(h)
    for c, hs in by_cell.items():
        for dy_ in (-1, 0, 1):
            for dx_ in (-1, 0, 1):
                for h2 in by_cell.get(c + (dy_ << 16) + dx_, ()):
                    for h in hs:
                        if h != h2:
                            pairs.add((min(h, h2), max(h, h2)))
    degree = np.zeros(nh, np.int64)
    for a, b in pairs:
        degree[a] += 1
        degree[b] += 1
    mh = hunts['mh']
    area, nfloors, mons_per100, levels_h, spread, wd_all, rooms_all, loops_all, dead_all = [], [], [], [], [], [], [], [], []
    walk_ent, pack_all, floors_z, classes, rooms_n = [], [], {}, {}, []
    for h in range(nh):
        idx = order[bounds[h]:bounds[h + 1]]
        k = keys[idx]
        area.append(len(k))
        zs = np.unique(hz[idx])
        nfloors.append(len(zs))
        for zz in zs.tolist():
            floors_z[str(zz)] = floors_z.get(str(zz), 0) + 1
        mi = np.flatnonzero(mh == h)
        mons_per100.append(100.0 * len(mi) / max(1, len(k)))
        for zz in zs.tolist():
            sel = mi[hunts['mz'][mi] == zz]
            pack_all.extend(packs(hunts['mx'][sel], hunts['my'][sel]))
        if levels:
            lv = [levels.get(hunts['names'][int(i)].lower(), 0) for i in mi]
            lv = [v for v in lv if v > 0]
            if lv:
                levels_h.append(float(np.median(lv)))
                spread.append(max(lv) / max(1, min(lv)))
            else:
                levels_h.append(0.0)
        wd, rs, lp, de = hunt_shape(k)
        wd_all.extend(wd.tolist())
        rooms_all.extend(rs)
        rooms_n.append(len(rs))
        loops_all.append(lp)
        dead_all.append(de)
        # walk entrances: groups of walkable tiles outside the hunt that touch it
        out = []
        for d in (1, -1, 1 << 16, -(1 << 16)):
            q = k + d
            q = q[lookup(sk, q) < 0]
            out.append(q[w.walk_at(q)])
        out = np.unique(np.concatenate(out))
        walk_ent.append(int(label(out).max()) + 1 if len(out) else 0)
        # region classes under the hunt
        ccount = {}
        for c in (chunk_class_of(int(v)) for v in k[::max(1, len(k) // 64)]):
            ccount[c] = ccount.get(c, 0) + 1
        for c, v in ccount.items():
            classes[c] = classes.get(c, 0) + v
    out = dict(
        count=nh, area=bucket_hist(area, HUNT_AREA_EDGES), area_stats=stats(area), floors=count_hist(nfloors, 4),
        by_floor={k: rnd(v / nh) for k, v in sorted(floors_z.items())},
        corridor_width=count_hist(wd_all, 7), room_size=bucket_hist(rooms_all, ROOM_EDGES),
        rooms_per_hunt=stats(rooms_n),
        loops=count_hist(loops_all, 5), dead_ends=count_hist(dead_all, 6),
        entrances=dict(links=count_hist(ents.tolist(), 5), walk=count_hist(walk_ent, 5)),
        monsters_per100=stats(mons_per100), pack_size=count_hist(pack_all, 5),
        graph_degree=count_hist(degree.tolist(), 5), classes=shares(classes))
    if temple_keys:
        out['temple_distance'] = bucket_hist(tdist.tolist(), DIST_EDGES)
    if levels:
        known = [v for v in levels_h if v > 0]
        out['level_band'] = bucket_hist(known, LEVEL_EDGES)
        out['level_spread'] = stats(spread)
        if temple_keys:
            byd = {}
            for v, d in zip(levels_h, tdist.tolist()):
                if v > 0:
                    byd.setdefault(bucket(d, DIST_EDGES), []).append(v)
            out['level_by_distance'] = {k: rnd(np.median(v), 1) for k, v in sorted(byd.items())}
    return out, (keys, hl)


# ------------------------------------------------------------------------------------------------ cities
def read_houses(path):
    import audit_houses as AH
    if not path or not os.path.isfile(path):
        return {}
    return AH.read_houses(path)


def street_runs(w, k):
    """(east-west run, north-south run, the longer run's id) of walkable non-house tiles through tile key k"""
    res = []
    for d in (1, 1 << 16):
        n, lo = 1, k
        for sgn in (1, -1):
            q = k + sgn * d
            for _step in range(STREET_CAP):
                i = w.index(np.array([q]))[0]
                if i < 0 or not w.walk[i] or w.house[i]:
                    break
                n += 1
                if sgn < 0:
                    lo = q
                q += sgn * d
        res.append((n, lo))
    (ew, ew_lo), (ns, ns_lo) = res
    rid = ('ew', ew_lo) if ew >= ns else ('ns', ns_lo)
    return ew, ns, rid


def city_section(w, house_xml, temple_list, hunt_tiles):
    sel = np.flatnonzero(w.house > 0)
    if not len(sel):
        return dict(count=0)
    hid = w.house[sel]
    hu, inv = np.unique(hid, return_inverse=True)
    inv = inv.reshape(-1)
    nh = len(hu)
    size = np.bincount(inv, minlength=nh)
    cx = np.bincount(inv, weights=w.x[sel].astype(np.float64), minlength=nh) / size
    cy = np.bincount(inv, weights=w.y[sel].astype(np.float64), minlength=nh) / size
    cz = np.zeros(nh, np.int64)
    np.maximum.at(cz, inv, w.z[sel])
    hz_pairs = np.unique(inv.astype(np.int64) * 16 + w.z[sel])
    floors = np.bincount(hz_pairs // 16, minlength=nh).tolist()
    # cities: houses within CITY_GAP (a chain)
    cells = {}
    for i, (gx, gy) in enumerate(zip((cx // CITY_GAP).astype(int).tolist(), (cy // CITY_GAP).astype(int).tolist())):
        cells.setdefault((gx, gy), []).append(i)
    a, b = [], []
    for (gx, gy), mine in cells.items():
        for ddx in (-1, 0, 1):
            for ddy in (-1, 0, 1):
                for j in cells.get((gx + ddx, gy + ddy), ()):
                    for i in mine:
                        if i < j and max(abs(cx[i] - cx[j]), abs(cy[i] - cy[j])) <= CITY_GAP:
                            a.append(i)
                            b.append(j)
    a, b = np.array(a, np.int64), np.array(b, np.int64)
    clab = np.unique(_cc(nh, a, b), return_inverse=True)[1].reshape(-1)
    ncity = int(clab.max()) + 1
    # entries: houses.xml entry, else a street tile next to a door of the house
    entries = {}
    for i, h in enumerate(hu.tolist()):
        e = house_xml.get(h, {}).get('entry')
        if e and e != (0, 0, 0):
            entries[i] = int(tkey(*e))
    door = sel[(w.bits[sel] & B_DOOR) > 0]
    for t in door.tolist():
        i = int(np.searchsorted(hu, w.house[t]))
        if i in entries:
            continue
        for dd in (1, -1, 1 << 16, -(1 << 16)):
            q = int(w.key[t]) + dd
            j = w.index(np.array([q]))[0]
            if j >= 0 and w.walk[j] and not w.house[j]:
                entries[i] = q
                break
    street_w, per_street = [], {}
    for i, k in sorted(entries.items()):
        ew, ns, rid = street_runs(w, k)
        street_w.append(min(ew, ns))
        per_street[rid] = per_street.get(rid, 0) + 1
    # temples to cities, depots and counters
    houses_per_city = np.bincount(clab, minlength=ncity)
    foot, depots, counters, tsize, first_hunt = [], [], [], [], []
    hx = hy = None
    if hunt_tiles is not None:
        hx, hy, _hz = unkey(hunt_tiles[0])
    dep_t = np.flatnonzero((w.bits & B_DEPOT) > 0)
    cnt_t = np.flatnonzero((w.bits & B_COUNTER) > 0)
    for c in range(ncity):
        m = clab == c
        hm = np.isin(inv, np.flatnonzero(m))
        xs, ys = w.x[sel][hm], w.y[sel][hm]
        bx0, bx1, by0, by1 = xs.min() - 8, xs.max() + 8, ys.min() - 8, ys.max() + 8
        foot.append(int((bx1 - bx0 + 1) * (by1 - by0 + 1)))
        inbox = lambda t: (w.x[t] >= bx0) & (w.x[t] <= bx1) & (w.y[t] >= by0) & (w.y[t] <= by1)  # noqa: E731
        depots.append(int(inbox(dep_t).sum()) if len(dep_t) else 0)
        counters.append(int(inbox(cnt_t).sum()) if len(cnt_t) else 0)
        for tk, got in temple_list:
            tx, ty, _tz = unkey(tk)
            if bx0 - CITY_GAP <= tx <= bx1 + CITY_GAP and by0 - CITY_GAP <= ty <= by1 + CITY_GAP:
                tsize.append(len(got))
                if hx is not None and len(hx):
                    first_hunt.append(int(np.maximum(np.abs(hx - int(tx)), np.abs(hy - int(ty))).min()))
    return dict(
        count=ncity, houses_per_city=bucket_hist(houses_per_city.tolist(), CITY_HOUSE_EDGES),
        house_size=bucket_hist(size.tolist(), HOUSE_EDGES), house_size_stats=stats(size.tolist()),
        house_floors=count_hist(floors, 3), houses_per_street=count_hist(list(per_street.values()), 8),
        street_width=count_hist(street_w, 6), temple_size=stats(tsize), depots_per_city=stats(depots),
        counters_per_city=stats(counters), footprint=bucket_hist(foot, FOOT_EDGES), footprint_stats=stats(foot),
        first_hunt_distance=stats(first_hunt))


# ------------------------------------------------------------------------------------------------ terrain
def blob_stats(w, mask, edge_mask=None):
    """blob sizes of the tiles in mask (8-neighbour, per floor); with edge_mask, the share of the walkable ground tiles
    next to a blob that carry an edge piece"""
    k = w.key[mask]
    out = dict(tile_count=int(len(k)))
    if not len(k):
        return out
    lab = label(k)
    sizes = np.bincount(lab)
    out['blob_size'] = bucket_hist(sizes.tolist(), SIZE_EDGES)
    out['blob_stats'] = stats(sizes.tolist())
    if edge_mask is not None:
        sk = np.sort(k)
        nb = np.unique(np.concatenate([k + d for d in (1, -1, 1 << 16, -(1 << 16))]))
        nb = nb[lookup(sk, nb) < 0]
        i = w.index(nb)
        i = i[i >= 0]
        i = i[w.walk[i]]
        out['edge_tiles'] = int(len(i))
        out['edge_piece_share'] = rnd(((w.bits[i] & B_BORDER) > 0).mean()) if len(i) else 0.0
    return out


def terrain_section(w, chunk_inv, cls):
    gk = w.gk
    water = (gk == GK['water_deep']) | (gk == GK['water_shallow'])
    wsec = blob_stats(w, water, True)
    if wsec['tile_count']:
        k = w.key[water]
        wd = widths(k)
        wsec['width'] = count_hist(wd.tolist(), 12)
        wsec['shallow_share'] = rnd((gk[water] == GK['water_shallow']).mean())
        lab = label(k)
        o = np.lexsort((wd, lab))
        size = np.bincount(lab)
        start = np.cumsum(size) - size
        med = wd[o][start + size // 2]          # the median width of each blob
        big = size >= 20
        wsec['river_share'] = rnd(((med <= 5) & big).sum() / max(1, int(big.sum())))
    mount = (gk == GK['mountain']) | ((w.bits & B_MWALL) > 0)
    lava = gk == GK['lava']
    swamp = (gk == GK['swamp']) | (gk == GK['sewer'])
    trees = np.flatnonzero((w.bits & B_TREE) > 0)
    forest = dict(trees=int(len(trees)))
    if len(trees):
        # trees within 3 tiles join one forest: groups on a 3 x 3 cell grid
        ck = tkey(w.x[trees] // 3, w.y[trees] // 3, w.z[trees])
        cu, cinv = np.unique(ck, return_inverse=True)
        lab = label(cu)[cinv.reshape(-1)]
        sizes = np.bincount(lab)
        forest['blob_size'] = bucket_hist(sizes.tolist(), SIZE_EDGES)
        forest['blob_stats'] = stats(sizes.tolist())
        per = {}
        tcls = cls[chunk_inv[trees]]
        gcls = cls[chunk_inv[w.has_ground & (w.z <= SURFACE)]]
        for c in np.unique(tcls).tolist():
            per[REGION_CLASSES[c]] = rnd(100.0 * (tcls == c).sum() / max(1, (gcls == c).sum()), 2)
        forest['trees_per100'] = per
    return dict(water=wsec, mountain=blob_stats(w, mount, True), lava=blob_stats(w, lava, True),
                swamp=blob_stats(w, swamp), forest=forest)


# ------------------------------------------------------------------------------------------------ ids
def id_section(w, items, chunk_inv, cls):
    """per region class: ground families (items.xml names) and the ground, wall, nature and edge ids by share"""
    tcls = cls[chunk_inv]
    out = {}
    icls = tcls[w.owner]
    ids = w.m.items.astype(np.int64)
    ib = items.bits[ids]
    first = np.zeros(len(ids), bool)
    nz = w.m.tiles['cnt'] > 0
    first[w.m.tiles['off'][nz].astype(np.int64)] = True
    isg = first & (items.db.group[ids] == 1)
    per = {}
    for key, sel in (('grounds', isg), ('walls', (ib & B_WALL) > 0), ('nature', (ib & B_NATURE) > 0),
                     ('edges', (ib & B_BORDER) > 0)):
        u, n = np.unique(icls[sel].astype(np.int64) * 65536 + ids[sel], return_counts=True)
        for k, v in zip(u.tolist(), n.tolist()):
            per.setdefault(k // 65536, {}).setdefault(key, {})[k % 65536] = v
    for c in sorted(per):
        name = REGION_CLASSES[c]
        if name == 'void':
            continue
        got = per[c]
        sec = {key: shares(v, top=TOP_IDS) for key, v in got.items()}
        fam = {}
        for i, v in got.get('grounds', {}).items():
            f = (items.name[i] or '#%d' % i).lower()
            fam[f] = fam.get(f, 0) + v
        if fam:
            sec['families'] = shares(fam, top=TOP_IDS)
        out[name] = sec
    return out


# ------------------------------------------------------------------------------------------------ learn
def learn(m, items, spawns=(), house_xml=None, levels=None, name='world', log=lambda *_: None):
    w = World(m, items)
    log('tiles %d, ground %d, walkable %d' % (len(m), int(w.has_ground.sum()), int(w.walk.sum())))
    tl = temples(w)
    tmask = np.zeros(len(m), bool)
    for _k, got in tl:
        tmask[got] = True
    ckeys, feats, cinv = chunk_features(w, tmask)
    cls = classify_chunks(ckeys, feats)

    def chunk_class_of(k):
        x, y, z = unkey(k)
        ck = (int(z) << 32) | ((int(y) // CHUNK) << 16) | (int(x) // CHUNK)
        i = lookup(ckeys, [ck])[0]
        return REGION_CLASSES[int(cls[i])] if i >= 0 else 'void'
    per_floor = {}
    for zz in np.unique(ckeys >> 32).tolist():
        c = cls[(ckeys >> 32) == zz]
        c = c[c != REGION_CLASSES.index('void')]
        if len(c):
            per_floor[str(zz)] = shares({REGION_CLASSES[int(k)]: int((c == k).sum()) for k in np.unique(c)})
    nonvoid = cls[cls != REGION_CLASSES.index('void')]
    regions = dict(classes=list(REGION_CLASSES), chunk=CHUNK,
                   shares=shares({REGION_CLASSES[int(k)]: int((nonvoid == k).sum()) for k in np.unique(nonvoid)}),
                   per_floor=per_floor, land=chunk_clusters(ckeys, cls))
    log('regions: %s' % ', '.join('%s %.2f' % kv for kv in sorted(regions['shares'].items(), key=lambda kv: -kv[1])[:8]))
    links, dead = find_links(w, items)
    log('links: %d live, %d dead' % (len(links), dead))
    hunts = find_hunts(w, spawns, links)
    temple_keys = [k for k, _g in tl]
    hsec, htiles = hunt_section(w, hunts, links, levels or {}, temple_keys, chunk_class_of)
    log('hunts: %d' % hsec['count'])
    prof = dict(
        schema=SCHEMA, key=name,
        source=dict(name=name, ground_tiles=int(w.has_ground.sum()), walkable=int(w.walk.sum()),
                    floors=int(len(np.unique(w.z[w.has_ground]))), chunks=int((cls != REGION_CLASSES.index('void')).sum()),
                    towns=len(tl), monsters=len(spawns), levels=bool(levels)),
        regions=regions, floors=floor_section(w, ckeys, cls),
        links=link_section(w, links, dead, chunk_class_of), hunts=hsec,
        cities=city_section(w, house_xml or {}, tl, htiles), terrain=terrain_section(w, cinv, cls),
        ids=id_section(w, items, cinv, cls))
    if hsec['count']:
        prof['floors']['hunt_floors'] = hsec['floors']
    return prof


# ------------------------------------------------------------------------------------------------ the copy guard
def problems(prof):
    """[text] of what makes a profile unusable or unsafe: schema, sections, a position field, a nested list"""
    out = []
    if not isinstance(prof, dict):
        return ['not an object']
    if prof.get('schema') != SCHEMA:
        out.append('schema is not %s' % SCHEMA)
    for s in SECTIONS:
        if not isinstance(prof.get(s), dict):
            out.append('section %s missing' % s)

    def walk(v, path):
        if isinstance(v, dict):
            for k, x in v.items():
                if str(k).lower() in FORBIDDEN:
                    out.append('%s.%s: a position or layout field' % (path, k))
                walk(x, '%s.%s' % (path, k))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                if isinstance(x, list):
                    out.append('%s[%d]: a nested list (a layout)' % (path, i))
                walk(x, '%s[%d]' % (path, i))
        elif isinstance(v, float) and v != v:
            out.append('%s: not a number' % path)
    walk(prof, 'profile')
    return out


def dumps(prof):
    return json.dumps(prof, indent=1, sort_keys=True) + '\n'


def main(argv=None, out=sys.stdout):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('map', help='the world map (OTBM)')
    ap.add_argument('--items', required=True, help='folder with items.otb and items.xml')
    ap.add_argument('--spawns', help='spawn file (default: the one the map header names)')
    ap.add_argument('--houses', help='house file (default: the one the map header names)')
    ap.add_argument('--monsters', help='monster levels: a server data folder or a CSV name,level')
    ap.add_argument('--name', help='profile key (default: the map file name)')
    ap.add_argument('--out', required=True, help='write the profile here')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args(argv)
    p = (lambda *_: None) if a.quiet else (lambda s='': print(s, file=out))
    if not os.path.isfile(a.map):
        print('refused: no map %s' % a.map, file=out)
        return 2
    try:
        import otbm
        items = Items(a.items)
        m = otbm.load_map(a.map)
        here = os.path.dirname(os.path.abspath(a.map))
        spawn_path = a.spawns or (os.path.join(here, m.header['spawnfile']) if m.header.get('spawnfile') else None)
        house_path = a.houses or (os.path.join(here, m.header['housefile']) if m.header.get('housefile') else None)
        spawns = read_spawns(spawn_path)
        houses = read_houses(house_path)
        levels = read_levels(a.monsters)
        key = a.name or os.path.splitext(os.path.basename(a.map))[0].lower().replace('-', '_')
        prof = learn(m, items, spawns, houses, levels, key, log=p)
    except LearnError as e:
        print('refused: %s' % e, file=out)
        return 2
    bad = problems(prof)
    if bad:
        print('refused: the profile breaks the copy guard: %s' % '; '.join(bad[:5]), file=out)
        return 2
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write(dumps(prof))
    p('wrote %s (%d hunts, %d cities, %d links)' % (a.out, prof['hunts']['count'], prof['cities']['count'],
                                                  sum(prof['links']['count'].values())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
