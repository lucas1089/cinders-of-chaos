#!/usr/bin/env python3
"""Plan the rows of the seasonal Christmas decor of Cinderhold (O792 follow-up, owner 2026-11-28: "Pode decorar mais a cidade.").

usage: python3 -I server/tools/plan_xmas_decor.py DATA_DIR [--map FILE] [--write] [--seed N] [--quiet]

Reads the installed world map (DATA_DIR/world, or --map FILE: an .otbm or a tools/map/otbm.py .npz cache), items.otb, items.xml and
the spawn file, the item table of the pack (client/tools/sprites/art_import/xmas_decor.csv: family, footprint, orientation, lit) and
data/lib/chaos_xmas_decor_ids.lua, and lays the decor out in themed groups (server/README.md "Christmas decor (O792)"):
  wall lines   every wall run of a street (tiles of one side in a row, the street in front) gets one design along its length: lit
               strings as light lines, garlands with a wreath every fourth tile, or wreaths and lit motifs taking turns;
               a wall that already carries a lamp, a torch or a sign is left alone
  groups       floor pieces in clusters by place and theme: a tree square (a big tree, presents round it, lit posts), a present
               market (stalls, carts, presents), a snow yard, a light garden, a garland fence line, a parlour of indoor pieces
               inside the temple, the depot and the shops (protection zone floor under a roof), a gate welcome at the town
               gates (where the spawn file puts a guard: lamp posts, braziers, signposts) and a little group at NPC fronts
  arches       walk-under arches across the way at the gates, the teleport hall, the temple, the depot and the market
Every piece is taken least-used design first, so the city shows as many of the 500 designs as it can. On top of the rules of
check_xmas_decor.py (every placed row is checked with check_rows, and the whole table again at the end) the planner keeps three
of its own: a blocking piece leaves at least 3 free tiles of street on its open side, stands 2 tiles off a door, a teleport,
a floor change and an NPC's place, and never next to a service object (a locker, a counter, a mailbox, a sign).
Without --write it prints the numbers only; --write replaces the `C.rows` block of data/scripts/chaos/xmas_decor_config.lua (one row
a line, grouped by zone). The same map and seed give the same rows. Python 3 and numpy. Test: tools/plan_xmas_decor_test.py
(a stand-in map).
"""
import csv
import os
import random
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

import check_xmas_decor as X  # noqa: E402

TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'xmas_decor.csv')
SEED = 792
Z = 7
BOX = (32290, 32170, 32450, 32320)          # Cinderhold (the test holds every row inside it)
WALL_BUDGET = 590
FLOOR_BUDGET = 590
ARCH_BUDGET = 16
FREE_AHEAD = 3                              # free tiles of street a blocking piece leaves on its open side
KEEP_OFF = 2                                # a blocking piece stays this far (Chebyshev) from doors, teleports, stairs and NPCs
CLUSTER_GAP = 5                             # group centres at least this far apart (Chebyshev)
CLUSTER_REACH = 3                           # the pieces of a group within this of its centre
SERVICE_RE = re.compile(r'locker|depot|mailbox|counter|desk|sign|board|lever|switch|letter|chest|crate|altar|shrine|'
                        r'book|oven|anvil|forge|bank|scale', re.I)
WALL_ITEM_RE = re.compile(r'lamp|torch|sign|banner|tapestry|picture|painting|mirror|shield|trophy|bearer|head|candle|'
                          r'flag|clock|map|wreath', re.I)
STEPS4 = ((0, -1), (0, 1), (-1, 0), (1, 0))   # north, south, west, east
DIR = {(0, -1): 'n', (0, 1): 's', (-1, 0): 'w', (1, 0): 'e'}

# the places of the city, first match wins (the `gates` zone is every tile within GATE_REACH of a guard of the spawn file)
ZONES = (
    ('temple', (32350, 32236, 32388, 32258)),
    ('hall', (32360, 32224, 32388, 32235)),
    ('depot', (32336, 32214, 32362, 32240)),
    ('market', (32300, 32244, 32426, 32256)),
    ('fountains', (32300, 32176, 32372, 32196)),
    ('north', (32300, 32197, 32426, 32223)),
    ('west', (32290, 32224, 32349, 32320)),
    ('east', (32389, 32224, 32450, 32320)),
    ('south', (32350, 32257, 32388, 32320)),
    ('outer', BOX),
)
GATE_REACH = 7
GRAND_ZONES = ('fountains', 'temple', 'market', 'hall')
# groups per round: the busy places get more
WEIGHT = {'temple': 3, 'depot': 2, 'hall': 2, 'market': 3, 'gates': 2, 'fountains': 2, 'north': 2, 'west': 2, 'east': 2,
          'south': 1, 'outer': 1}
THEMES = {
    'temple': ('tree_square', 'light_garden', 'present_market'),
    'hall': ('tree_square', 'light_garden'),
    'depot': ('present_market', 'tree_square'),
    'market': ('present_market', 'present_market', 'tree_square'),
    'fountains': ('tree_square', 'snow_yard', 'light_garden'),
    'gates': ('gate',),
    'north': ('snow_yard', 'fence_line', 'tree_square', 'light_garden', 'present_market'),
    'west': ('tree_square', 'snow_yard', 'fence_line', 'light_garden', 'present_market'),
    'east': ('light_garden', 'tree_square', 'snow_yard', 'fence_line', 'present_market'),
    'south': ('snow_yard', 'tree_square', 'fence_line'),
    'outer': ('snow_yard', 'fence_line', 'light_garden'),
}
# arches: the place, the point to look round (the guards add theirs)
ARCH_SPOTS = (('hall', 32372, 32228), ('temple', 32369, 32252), ('depot', 32349, 32226), ('market', 32335, 32250),
              ('market', 32395, 32250), ('fountains', 32336, 32190))
GATE_KEYS = re.compile(r'lamp_post|torch_post|stone_pillar|waystone|signpost|bell_post|noticeboard|brazier|fire_barrel|'
                       r'snow_lantern|lantern_watch|ice_obelisk|lights_lantern_tree_post|lights_starburst_pole')


class PlanError(Exception):
    pass


def read_table(path=TABLE):
    """{key: dict(design, family, orientation, lit)} of the pack table"""
    out = {}
    with open(path, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            out[r['key']] = dict(design=r['design'], family=r['family'], orientation=r['orientation'], lit=r['phases'] != '1')
    if not out:
        raise PlanError('%s: no rows' % os.path.basename(path))
    return out


class Pools:
    """the keys of the pack by use: wall pieces per side, floor pieces by family and footprint"""

    def __init__(self, ids, table):
        self.ids, self.table = ids, table

        def keys(pred):
            return sorted(k for k, it in ids.items() if k in table and pred(it, table[k], k))

        self.wall = {}
        for s in ('h', 'v'):
            self.wall[s] = dict(
                lights=keys(lambda it, t, k: it['kind'] == 'wall' and it['side'] == s and t['family'] == 'lights'),
                garland=keys(lambda it, t, k: it['kind'] == 'wall' and it['side'] == s and t['family'] == 'garlands'),
                wreath=keys(lambda it, t, k: it['kind'] == 'wall' and it['side'] == s and t['family'] == 'wreaths' and not it['lit']),
                motif=keys(lambda it, t, k: it['kind'] == 'wall' and it['side'] == s and t['family'] == 'wreaths' and it['lit']))
        self.arch = keys(lambda it, t, k: it['kind'] == 'arch')

        def solid(fam, size, orient='', lit=None):
            return keys(lambda it, t, k: it['kind'] == 'solid' and t['family'] in fam and (it['fw'], it['fh']) in size
                        and t['orientation'] == orient and (lit is None or it['lit'] == lit))
        one, two, big = ((1, 1),), ((2, 1),), ((2, 2),)
        self.p = dict(
            tree1=solid(('trees',), one), tree2=solid(('trees',), two), treebig=solid(('trees',), big),
            treegrand=solid(('trees',), ((3, 3),)),
            gift1=solid(('gifts',), one), gift2=solid(('gifts',), two + ((2, 2),)),
            indoor1=solid(('indoor',), one), indoor2=solid(('indoor',), two + ((2, 2),)),
            market1=solid(('market',), one), market2=solid(('market',), two), stall=solid(('market',), ((2, 2),)),
            north1=solid(('market',), one, 's'), north2=solid(('market',), two, 's'),
            snow1=[k for k in solid(('snow',), one) if not GATE_KEYS.search(k)], snow2=solid(('snow',), two + ((2, 2),)),
            gate1=[k for k in solid(('snow', 'lights'), one) if GATE_KEYS.search(k)],
            light1=[k for k in solid(('lights',), one) if not GATE_KEYS.search(k)], light2=solid(('lights',), two + ((2, 2),)),
            fence_h=solid(('garlands', 'lights'), one, 'h'), fence_v=solid(('garlands', 'lights'), one, 'v'))
        for name, ks in self.p.items():
            if not ks:
                raise PlanError('no pieces for the pool %s' % name)


# a group: the anchor slot first (pools tried in order), then the other slots round it
RECIPES = {
    'tree_square': (('treebig', 'tree2'), ('gift1',), ('gift1',), ('light1',), ('gift2', 'gift1'), ('tree1',), ('indoor1',),
                    ('gift1',)),
    'present_market': (('stall', 'market2'), ('gift1',), ('market1',), ('indoor1',), ('market2', 'market1'), ('gift2', 'gift1'),
                       ('market1',), ('north1', 'indoor1')),
    'snow_yard': (('snow2',), ('snow1',), ('tree1',), ('snow1',), ('gift1',), ('snow1',), ('fence_h', 'fence_v')),
    'light_garden': (('light2', 'light1'), ('light1',), ('fence_h', 'fence_v'), ('tree1',), ('light1',), ('fence_h', 'fence_v'),
                     ('indoor1',)),
    'grand': (('gift1',), ('gift2', 'gift1'), ('light1',), ('gift1',), ('tree1',), ('light1',), ('gift1',), ('snow1',),
              ('gift1',), ('indoor1',)),
    'parlour': (('indoor2', 'north2'), ('indoor1',), ('indoor1',), ('tree1',), ('gift1',), ('indoor1',), ('north1', 'indoor1'),
                ('indoor1',)),
    'gate': (('gate1',), ('gate1',), ('tree1',), ('gift1',), ('snow1',)),
    'npc_front': (('tree1',), ('gift1',), ('indoor1',), ('market1',), ('gift1',)),
}


class Planner:
    def __init__(self, world, kinds, spots, npcs, guards, ids, table, keep, named, names=None, service=None,
                 box=BOX, seed=SEED, budgets=(WALL_BUDGET, FLOOR_BUDGET, ARCH_BUDGET), zones=ZONES, arch_spots=ARCH_SPOTS):
        self.w, self.k, self.spots, self.ids, self.table = world, kinds, set(spots), ids, table
        self.npcs, self.guards = set(npcs), list(guards)
        self.keep, self.named = list(keep), set(named)
        self.names = names or {}
        self.service_ids = set(service or ())
        self.box, self.zones, self.arch_spots = box, zones, arch_spots
        self.rnd = random.Random(seed)
        self.wall_budget, self.floor_budget, self.arch_budget = budgets
        self.pools = Pools(ids, table)
        self.rows = []
        self.at = {}            # (x, y, z) -> row of a floor piece's footprint tile
        self.walls_used = set()
        self.used = {}          # design -> count
        self.counts = dict(wall=0, floor=0, arch=0)
        self.tiles = [(x, y, Z) for y in range(box[1], box[3] + 1) for x in range(box[0], box[2] + 1)
                      if self.w.stack((x, y, Z)) is not None]
        self.banned_near = set()
        for p in self.tiles:
            if any(i in self.k.banned for i in self.w.stack(p)):
                self.banned_near.add(p)

    # ---------------------------------------------------------------- map reads
    def stack(self, p):
        return self.w.stack(p)

    def walkable(self, p):
        st = self.stack(p)
        return st is not None and X.walkable(st, self.k) and not self.w.house(p)

    def blocked_map(self, p):
        st = self.stack(p)
        return st is None or not X.walkable(st, self.k)

    def service(self, p):
        st = self.stack(p) or []
        return any(i in self.service_ids for i in st)

    def zone(self, p):
        for g in self.guards:
            if max(abs(g[0] - p[0]), abs(g[1] - p[1])) <= GATE_REACH and g[2] == p[2]:
                return 'gates'
        for name, (x1, y1, x2, y2) in self.zones:
            if x1 <= p[0] <= x2 and y1 <= p[1] <= y2:
                return name
        return 'outer'

    def indoor(self, p):
        """protection zone floor: the temple, the depot, the shops"""
        return bool(self.w.flags(p) & 1)

    # ---------------------------------------------------------------- picking
    def pick(self, pool, avoid=()):
        keys = [k for k in pool if self.table[k]['design'] not in avoid] or list(pool)
        least = min(self.used.get(self.table[k]['design'], 0) for k in keys)
        best = [k for k in keys if self.used.get(self.table[k]['design'], 0) == least]
        return best[self.rnd.randrange(len(best))]

    def take(self, key):
        d = self.table[key]['design']
        self.used[d] = self.used.get(d, 0) + 1

    # ---------------------------------------------------------------- checks
    def near_rows(self, p, r=14):
        return [q for q in self.rows if abs(q['pos'][0] - p[0]) <= r and abs(q['pos'][1] - p[1]) <= r]

    def passes(self, row):
        return not X.check_rows(self.w, self.k, self.spots, self.near_rows(row['pos']) + [row], self.ids, self.keep,
                                self.named)

    def extra_floor(self, fp, it):
        """the planner's own rules for a floor piece (None = fine)"""
        fps = set(fp)
        for q in fp:
            if q in self.at:
                return 'taken'
            for dx in range(-KEEP_OFF, KEEP_OFF + 1):
                for dy in range(-KEEP_OFF, KEEP_OFF + 1):
                    n = (q[0] + dx, q[1] + dy, q[2])
                    if n in self.banned_near or (n in self.npcs and it['kind'] == 'solid'):
                        return 'near a door, teleport, stair or NPC'
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    n = (q[0] + dx, q[1] + dy, q[2])
                    if n not in fps and self.service(n):
                        return 'next to a service object'
        if it['kind'] != 'solid':
            return None
        touched = set()
        for q in fp:
            for d in STEPS4:
                n = (q[0] + d[0], q[1] + d[1], q[2])
                if n not in fps and self.blocked_map(n) and not self.service(n):
                    touched.add(d)
        if not touched:
            return 'not against the map'
        for d in touched:
            a = (-d[0], -d[1])
            # the far edge of the footprint in the open direction a
            edge = [q for q in fp if (q[0] + a[0], q[1] + a[1], q[2]) not in fps]
            for q in edge:
                free = 0
                n = q
                for _ in range(FREE_AHEAD):
                    n = (n[0] + a[0], n[1] + a[1], n[2])
                    r = self.at.get(n)
                    if not self.walkable(n) or (r is not None and self.ids[r['key']]['kind'] == 'solid'):
                        break
                    free += 1
                if free < FREE_AHEAD:
                    return 'the street in front gets narrow'
        return None

    def touch(self, fp):
        fps = set(fp)
        out = set()
        for q in fp:
            for d in STEPS4:
                n = (q[0] + d[0], q[1] + d[1], q[2])
                if n not in fps and self.blocked_map(n) and not self.service(n):
                    out.add(DIR[d])
        return out

    def orient_ok(self, key, fp):
        o = self.table[key]['orientation']
        if not o:
            return True
        t = self.touch(fp)
        if o == 'h':
            return bool(t & {'n', 's'})
        if o == 'v':
            return bool(t & {'w', 'e'})
        if o == 's':   # against a north wall: every tile of the top row has a wall north of it
            top = min(q[1] for q in fp)
            return all(self.blocked_map((q[0], q[1] - 1, q[2])) and not self.service((q[0], q[1] - 1, q[2]))
                       for q in fp if q[1] == top)
        return False

    def add(self, pos, key, zone, kind):
        it = self.ids[key]
        row = dict(pos=pos, key=key, zone=zone, line=0)
        if not all(self.inside(q) for q in X.footprint(pos, it)):
            return False
        if kind == 'wall':
            if pos in self.walls_used:
                return False
        else:
            fp = X.footprint(pos, it)
            if self.extra_floor(fp, it) or not self.orient_ok(key, fp):
                return False
        if not self.passes(row):
            return False
        self.rows.append(row)
        self.take(key)
        if kind == 'wall':
            self.walls_used.add(pos)
        else:
            for q in X.footprint(pos, it):
                self.at[q] = row
        self.counts[kind] += 1
        return True

    def try_pool(self, pools, tile, zone, avoid=()):
        """place one piece of the first pool that fits with its footprint over `tile` (south-east positions tried round it)"""
        for pool in pools:
            for _ in range(3):
                key = self.pick(self.pools.p[pool], avoid)
                it = self.ids[key]
                spots = [(tile[0] + dx, tile[1] + dy, tile[2]) for dy in range(it['fh']) for dx in range(it['fw'])]
                for pos in spots:
                    if self.add(pos, key, zone, 'floor'):
                        return key
                avoid = tuple(avoid) + (self.table[key]['design'],)
        return None

    # ---------------------------------------------------------------- wall lines
    def wall_tile_ok(self, p, side):
        st = self.stack(p)
        if not any(i in self.k.walls[side] for i in st) or self.w.house(p):
            return False
        front = (p[0], p[1] + 1, p[2]) if side == 'h' else (p[0] + 1, p[1], p[2])
        if not self.walkable(front):
            return False
        for i in st:
            if i in self.k.grounds or i in self.k.walls['h'] or i in self.k.walls['v']:
                continue
            if WALL_ITEM_RE.search(self.names.get(i, '')):
                return False
        return True

    def wall_runs(self):
        runs = []
        for side in ('h', 'v'):
            ok = {p for p in self.tiles if self.wall_tile_ok(p, side)}
            seen = set()
            for p in sorted(ok, key=lambda q: (q[1], q[0]) if side == 'h' else (q[0], q[1])):
                if p in seen:
                    continue
                run = []
                q = p
                while q in ok:
                    run.append(q)
                    seen.add(q)
                    q = (q[0] + 1, q[1], q[2]) if side == 'h' else (q[0], q[1] + 1, q[2])
                runs.append((side, run))
        return runs

    def lay_wall_run(self, side, run, zone, style):
        P = self.pools.wall[side]
        placed = 0
        seg = 6
        for start in range(0, len(run), seg):
            part = run[start:start + seg]
            if style == 'lights':
                main = self.pick(P['lights'])
                for p in part:
                    if self.counts['wall'] >= self.wall_budget:
                        return placed
                    placed += self.add(p, main, zone, 'wall') or (self.add(p, self.pick(P['lights']), zone, 'wall'))
            elif style == 'garland':
                main, wreath = self.pick(P['garland']), self.pick(P['wreath'])
                for n, p in enumerate(part):
                    if self.counts['wall'] >= self.wall_budget:
                        return placed
                    placed += self.add(p, wreath if n % 4 == 3 else main, zone, 'wall')
            else:   # motif: wreaths and lit motifs taking turns
                a, b = self.pick(P['motif']), self.pick(P['wreath'])
                for n, p in enumerate(part):
                    if self.counts['wall'] >= self.wall_budget:
                        return placed
                    placed += self.add(p, a if n % 2 == 0 else b, zone, 'wall')
        return placed

    def plan_walls(self):
        runs = self.wall_runs()
        by_zone = {}
        for side, run in runs:
            by_zone.setdefault(self.zone(run[len(run) // 2]), []).append((side, run))
        for z in by_zone:
            # long runs first: they read as lines along the street
            by_zone[z].sort(key=lambda r: (-len(r[1]), r[1][0][1], r[1][0][0]))
        order = sorted(by_zone, key=lambda z: -WEIGHT.get(z, 1))
        styles = ('lights', 'garland', 'lights', 'motif')
        n = 0
        while self.counts['wall'] < self.wall_budget and any(by_zone.values()):
            for z in order:
                for _ in range(WEIGHT.get(z, 1)):
                    if not by_zone[z] or self.counts['wall'] >= self.wall_budget:
                        break
                    side, run = by_zone[z].pop(0)
                    if len(run) < 2:
                        continue
                    self.lay_wall_run(side, run, z, styles[n % len(styles)])
                    n += 1
        # single wall tiles last: a wreath each
        for side, run in runs:
            if len(run) == 1 and self.counts['wall'] < self.wall_budget:
                self.add(run[0], self.pick(self.pools.wall[side]['wreath']), self.zone(run[0]), 'wall')

    # ---------------------------------------------------------------- floor groups
    def anchor_ok(self, p):
        if not self.walkable(p) or p in self.spots or p in self.at:
            return False
        if X.free_floor(self.w, p, self.k):
            return False
        return bool(self.touch([p]))

    def lay_group(self, centre, zone, theme):
        if theme == 'fence_line':
            return self.lay_fence(centre, zone)
        recipe = RECIPES[theme]
        placed = []
        if theme != 'grand':
            key = self.try_pool(recipe[0], centre, zone)
            if not key:
                return 0
            placed.append(key)
        else:
            recipe = ((),) + recipe
        near = [q for q in self.tiles if q not in self.at and max(abs(q[0] - centre[0]), abs(q[1] - centre[1])) <= CLUSTER_REACH
                and self.anchor_ok(q)]
        near.sort(key=lambda q: (abs(q[0] - centre[0]) + abs(q[1] - centre[1]), q[1], q[0]))
        slots = list(recipe[1:])
        for q in near:
            if not slots or self.counts['floor'] >= self.floor_budget:
                break
            if q in self.at:
                continue
            got = self.try_pool(slots[0], q, zone)
            if got:
                placed.append(got)
                slots.pop(0)
        return len(placed)

    def lay_fence(self, start, zone):
        """a garland or lit fence along the wall the start tile touches: one design, 3 to 6 tiles, a lit post at each end"""
        t = self.touch([start])
        if t & {'n', 's'}:
            step, pool = (1, 0), 'fence_h'
        elif t & {'w', 'e'}:
            step, pool = (0, 1), 'fence_v'
        else:
            return 0
        line = [start]
        q = start
        while len(line) < 6:
            q = (q[0] + step[0], q[1] + step[1], q[2])
            if not self.anchor_ok(q) or not (self.touch([q]) & t):
                break
            line.append(q)
        if len(line) < 3:
            return 0
        key = self.pick(self.pools.p[pool])
        n = 0
        for i, q in enumerate(line):
            if i in (0, len(line) - 1):
                n += bool(self.try_pool(('light1', 'gate1'), q, zone))
            else:
                n += self.add(q, key, zone, 'floor') or bool(self.add(q, self.pick(self.pools.p[pool]), zone, 'floor'))
        return n

    def plan_floor(self):
        cand = {}
        for p in self.tiles:
            if self.anchor_ok(p):
                cand.setdefault(self.zone(p), []).append(p)
        for z in cand:
            self.rnd.shuffle(cand[z])
        centres = self.centres
        # NPC fronts and the gates first: a group a few tiles from each NPC and guard
        for npc in sorted(self.npcs | set(self.guards)):
            if self.counts['floor'] >= self.floor_budget or not self.inside(npc):
                continue
            z = self.zone(npc)
            near = sorted((q for q in cand.get(z, ()) if 2 < max(abs(q[0] - npc[0]), abs(q[1] - npc[1])) <= 5),
                          key=lambda q: (abs(q[0] - npc[0]) + abs(q[1] - npc[1]), q[1], q[0]))
            for q in near:
                if all(max(abs(q[0] - c[0]), abs(q[1] - c[1])) >= CLUSTER_GAP for c in centres):
                    theme = 'gate' if z == 'gates' else ('parlour' if self.indoor(q) else 'npc_front')
                    if self.lay_group(q, z, theme):
                        centres.append(q)
                        break
        order = sorted(cand, key=lambda z: (-WEIGHT.get(z, 1), z))
        turn = {z: 0 for z in order}
        while self.counts['floor'] < self.floor_budget and any(cand.values()):
            for z in order:
                for _ in range(WEIGHT.get(z, 1)):
                    while cand[z] and self.counts['floor'] < self.floor_budget:
                        q = cand[z].pop()
                        if q in self.at or not all(max(abs(q[0] - c[0]), abs(q[1] - c[1])) >= CLUSTER_GAP for c in centres):
                            continue
                        if self.indoor(q):
                            theme = 'parlour'
                        else:
                            themes = THEMES.get(z, THEMES['outer'])
                            theme = themes[turn[z] % len(themes)]
                        if self.lay_group(q, z, theme):
                            centres.append(q)
                            turn[z] += 1
                            break

    # ---------------------------------------------------------------- arches
    def plan_arches(self):
        spots = [(z, x, y) for z, x, y in self.arch_spots] + [('gates', g[0], g[1]) for g in sorted(self.guards)]
        for zone, cx, cy in spots:
            if self.counts['arch'] >= self.arch_budget:
                break
            best = []
            for dy in range(-6, 7):
                for dx in range(-6, 7):
                    p = (cx + dx, cy + dy, Z)
                    if not self.inside(p):
                        continue
                    left, right = (p[0] - 2, p[1], Z), (p[0] + 1, p[1], Z)
                    gap = self.blocked_map(left) + self.blocked_map(right)
                    best.append((-gap, abs(dx) + abs(dy), p))
            best.sort()
            for _g, _d, p in best:
                if self.add_arch(p, zone if zone != 'gates' else self.zone(p)):
                    break

    def add_arch(self, p, zone):
        for _ in range(3):
            key = self.pick(self.pools.arch)
            it = self.ids[key]
            fp = X.footprint(p, it)
            if all(self.walkable(q) and q not in self.at for q in fp) and self.add(p, key, zone, 'arch'):
                return True
        return False

    def inside(self, p):
        return self.box[0] <= p[0] <= self.box[2] and self.box[1] <= p[1] <= self.box[3] and p[2] == Z

    # ---------------------------------------------------------------- run
    def plan_grand(self):
        """the big town trees: each 3 x 3 tree where the most open square round it is, presents and lights round it"""
        for key in self.pools.p['treegrand']:
            it = self.ids[key]
            best = []
            for p in self.tiles:
                if self.zone(p) not in GRAND_ZONES:
                    continue
                fp = X.footprint(p, it)
                if any(not self.walkable(q) or q in self.at for q in fp) or self.extra_floor(fp, it):
                    continue
                cx, cy = p[0] - 1, p[1] - 1
                room = sum(self.walkable((cx + dx, cy + dy, Z)) for dx in range(-5, 6) for dy in range(-5, 6))
                best.append((-room, p[1], p[0], p))
            best.sort()
            for _r, _y, _x, p in best[:40]:
                if self.add(p, key, self.zone(p), 'floor'):
                    self.lay_group((p[0] - 1, p[1] + 1, Z), self.zone(p), 'grand')
                    self.centres.append((p[0] - 1, p[1] - 1, Z))
                    break

    def plan(self):
        self.centres = []
        self.plan_grand()
        self.plan_arches()
        self.plan_floor()
        self.plan_walls()
        bad = X.check_rows(self.w, self.k, self.spots, self.rows, self.ids, self.keep, self.named)
        while bad:   # should not happen: each row was checked with its neighbours; drop what the whole table refuses
            tags = {b.split(':')[0] for b in bad}
            self.rows = [r for r in self.rows if '%d,%d,%d %s' % (r['pos'] + (r['key'],)) not in tags]
            bad = X.check_rows(self.w, self.k, self.spots, self.rows, self.ids, self.keep, self.named)
        order = [z for z, _b in self.zones] + ['gates']
        self.rows.sort(key=lambda r: (order.index(r['zone']) if r['zone'] in order else 99, r['pos'][1], r['pos'][0]))
        return self.rows


# -------------------------------------------------------------------- data
def item_names(data_dir):
    out = {}
    path = os.path.join(data_dir, 'items', 'items.xml')
    if not os.path.isfile(path):
        return out
    txt = open(path, encoding='latin-1').read()
    for m in re.finditer(r'<item\s+([^>]*)>', txt):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        if 'name' not in a:
            continue
        try:
            if 'id' in a:
                out[int(a['id'])] = a['name']
            elif 'fromid' in a:
                for i in range(int(a['fromid']), int(a['toid']) + 1):
                    out[i] = a['name']
        except ValueError:
            pass
    return out


def npcs_of(spawn_path, box=BOX):
    """([(x, y, z)] of every NPC in the box, [(x, y, z)] of the guards among them: the town gates)"""
    npcs, guards = [], []
    if not os.path.isfile(spawn_path):
        return npcs, guards
    for sp in ET.parse(spawn_path).getroot().iter('spawn'):
        try:
            cx, cy, cz = int(sp.get('centerx')), int(sp.get('centery')), int(sp.get('centerz'))
        except (TypeError, ValueError):
            continue
        for c in sp:
            if c.tag != 'npc':
                continue
            try:
                p = (cx + int(c.get('x')), cy + int(c.get('y')), int(c.get('z', cz)))
            except (TypeError, ValueError):
                continue
            if p[2] != Z or not (box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]):
                continue
            npcs.append(p)
            if 'guard' in (c.get('name') or '').lower():
                guards.append(p)
    return sorted(npcs), sorted(guards)


def load(data_dir, map_path=None):
    import otbm
    import install_content_areas as IC
    import patch_decor_flames_map as F
    if map_path is None:
        import patch_base_towns
        map_path = patch_base_towns.map_path(data_dir)
    if not map_path or not os.path.isfile(map_path):
        raise PlanError('no world map in %s/world' % data_dir)
    m = otbm.load_map(map_path)
    world = IC.World(m)
    kinds = X.Kinds.from_data(data_dir)
    names = item_names(data_dir)
    spawn_map = map_path if map_path.endswith('.otbm') else os.path.join(data_dir, 'world', 'realmap_exodus.otbm')
    spots = F.spawn_spots(data_dir, spawn_map)
    base = os.path.splitext(os.path.basename(spawn_map))[0]
    npcs, guards = npcs_of(os.path.join(os.path.dirname(spawn_map), base + '-spawn.xml'))
    service = {i for i, n in names.items() if i in kinds.solid and SERVICE_RE.search(n)}
    return world, kinds, spots, npcs, guards, names, service


def rows_text(rows):
    out, cur = [], None
    for r in rows:
        if r['zone'] != cur:
            cur = r['zone']
            out.append('\t-- %s' % cur)
        out.append('\t{%d, %d, %d, "%s", "%s"},' % (r['pos'] + (r['key'], r['zone'])))
    return '\n'.join(out)


def write_rows(rows, path=X.ROWS):
    text = open(path, encoding='utf-8').read()
    m = re.search(r'\nC\.rows\s*=\s*\{\n(.*?)\n\}', text, re.S)
    if not m:
        raise PlanError('%s: no C.rows = { ... } block' % os.path.basename(path))
    new = text[:m.start(1)] + rows_text(rows) + text[m.end(1):]
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new)


def summary(rows, ids, table):
    from collections import Counter
    kinds = Counter(ids[r['key']]['kind'] for r in rows)
    lines = ['rows %d: %d wall pieces, %d floor pieces, %d arches, %d lit' % (
        len(rows), kinds['wall'], kinds['solid'], kinds['arch'], sum(ids[r['key']]['lit'] for r in rows))]
    lines.append('designs %d of %d, keys %d of %d' % (len({table[r['key']]['design'] for r in rows}),
                                                      len({t['design'] for t in table.values()}),
                                                      len({r['key'] for r in rows}), len(table)))
    lines.append('zones ' + ', '.join('%s %d' % kv for kv in sorted(Counter(r['zone'] for r in rows).items())))
    lines.append('families ' + ', '.join('%s %d' % kv for kv in sorted(Counter(table[r['key']]['family'] for r in rows).items())))
    return lines


def main(argv):
    opts, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a in ('--write', '--quiet'):
            opts[a] = True
        elif a in ('--map', '--seed'):
            if i + 1 >= len(argv):
                print('%s needs a value' % a)
                return 1
            opts[a] = argv[i + 1]
            i += 1
        elif a in ('-h', '--help'):
            print(__doc__)
            return 0
        elif a.startswith('-'):
            print('unknown option %s' % a)
            return 1
        else:
            pos.append(a)
        i += 1
    if len(pos) != 1:
        print(__doc__)
        return 1
    try:
        seed = int(opts.get('--seed', SEED))
        world, kinds, spots, npcs, guards, names, service = load(pos[0], opts.get('--map'))
        ids, table = X.read_ids(), read_table()
        pl = Planner(world, kinds, spots, npcs, guards, ids, table, X.read_keep(), X.script_spots(), names, service, seed=seed)
        rows = pl.plan()
    except (PlanError, X.DecorError, ValueError) as e:
        print('refused: %s' % e)
        return 1
    for ln in summary(rows, ids, table):
        print(ln)
    if opts.get('--write'):
        write_rows(rows)
        print('wrote %d rows to %s' % (len(rows), os.path.relpath(X.ROWS, ROOT)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
