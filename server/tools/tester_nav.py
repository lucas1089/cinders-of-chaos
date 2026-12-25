#!/usr/bin/env python3
"""Tester bot navigation from the map itself (server/README.md "Bots find their way on the map (O1053)").

The bots walk the engine's path (`!tester path`), and the helper picks the floor change nearest to the goal. That greedy pick
fails on long trips: a hole that leads into a dead pocket, a ladder behind a closed door, a teleport room. A good player knows the
map. This module gives the bot that knowledge, from the same files the server reads:

  NavMap      every tile a creature can stand on, cut into connected regions (8 ways, per floor), and every way between floors:
              stairs, ramps, holes, pitfalls, trapdoors (step), ladders and sewer grates (use), rope spots (rope) and teleports with a destination. The floor change rules are check_dead_holes.py's (the engine's).
              Closed doors are walkable at a cost (a person opens them). Cached in one file keyed by the map's size and time.
  plan()      the cheapest way from A to B over the ways between regions (Dijkstra; the leg inside a region is the straight
              distance, a lower bound), never through a blacklisted way. astar() walks one leg tile by tile.
  Blacklist   a way the bot tried and that did not move it is left out for 10 minutes; then the plan is made again.
  door_steps  the door cascade when a step is refused: the door on the next tile, a usable blocker there, a closed door beside
              the bot, the nearest closed door on the path within 15 tiles.
  anchors     where a bot stands to talk to an NPC: up to 6 free tiles within 3 of it, same floor, no floor change, in line of
              sight; Reservations spread the bots over them (soft, 20 s).
  noise       a bot's own small cost on each tile (0..7 tenths, from its seed): two bots of one route walk side by side lanes,
              not in lockstep; patrol_start starts a loop at a bot's own waypoint.
  Route CSV   route,seq,kind,x,y,z,arg rows (kinds walk, hunt, portal, door, npc, use, wait); validate() checks every row on
              the map and every leg with plan().
  Valves      30 s a waypoint, 5 min a route, 15 min a whole trip: past one the bot gives the leg up (stuck), counted in NavStats.
  gate()      the offline regression gate: a list of (start, goal, expect) cases planned on the map; tester_nav_test.py runs it on
              a synthetic map in CI, `gate MAP --items DIR --cases CSV` on the installed map.

usage: python3 -I server/tools/tester_nav.py build MAP.otbm --items DIR [--cache FILE] [--mem-mb N]
       python3 -I server/tools/tester_nav.py plan MAP.otbm --items DIR X,Y,Z X,Y,Z
       python3 -I server/tools/tester_nav.py gate MAP.otbm --items DIR --cases CASES.csv
       python3 -I server/tools/tester_nav.py routes ROUTES.csv [MAP.otbm --items DIR]
Written for this project from scratch. Python 3 standard library; numpy only to read an OTBM.
"""
import array, csv, gzip, hashlib, heapq, json, math, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))
import check_dead_holes as CD  # noqa: E402

NEIGH8 = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
DIAG = 1.41
DOOR_COST = 4.0         # a closed door on the way: the open, the step (a person walks round one when the way round is short)
PORTAL_COST = {'step': 2.0, 'use': 3.0, 'rope': 4.0, 'teleport': 1.0}
NOISE_MAX = 7           # a bot's cost on a tile: 0..7 tenths of a step
BLACKLIST_TTL = 600.0   # seconds a way that did not move the bot is left out
ANCHOR_N, ANCHOR_R = 6, 3
RESERVE_TTL = 20.0
DOOR_RADIUS = 15
VALVES = {'waypoint': 30.0, 'route': 300.0, 'travel': 900.0}
ROUTE_KINDS = ('walk', 'hunt', 'portal', 'door', 'npc', 'use', 'wait')
OTB_USEABLE, OTB_MOVEABLE = 1 << 4, 1 << 6
CACHE_VERSION = 2       # 2: a floor is a list of blocks (split_blocks)


def octile(a, b):
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return max(dx, dy) + (DIAG - 1.0) * min(dx, dy)


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def tile_noise(seed, x, y, z):
    """0..NOISE_MAX: the bot's own cost on a tile, the same every run for one seed"""
    h = hashlib.blake2b(b'%d:%d:%d:%d' % (seed, x, y, z), digest_size=2).digest()
    return (h[0] | h[1] << 8) % (NOISE_MAX + 1)


def lane(index):
    """-1, 0 or 1: the side of the way a bot keeps (bots 0, 1, 2 of a group take three lanes)"""
    return (index % 3) - 1


def patrol_start(n, seed):
    """the waypoint a bot starts a loop of n waypoints at"""
    return 0 if n <= 0 else int(hashlib.blake2b(b'patrol:%d' % seed, digest_size=4).hexdigest(), 16) % n


# ------------------------------------------------------------------------------------------------ what an item is
class NavKinds(CD.Kinds):
    """check_dead_holes.Kinds plus the doors (items.xml type door) and the blockers a person can use or push"""

    def __init__(self, ground, block, fc, names, doors=(), usable=(), teleports=()):
        super().__init__(ground, block, fc, names)
        self.doors, self.usable, self.teleports = set(doors), set(usable), set(teleports)

    @classmethod
    def from_files(cls, otb, xml=None):
        import numpy as np
        from itemdb import ItemDB
        import items_xml as IX
        base = CD.Kinds.from_files(otb, xml)
        db = ItemDB(otb, xml)
        usable = {int(i) for i in np.flatnonzero((db.flags & (OTB_USEABLE | OTB_MOVEABLE)) & (db.flags & CD.FLAG_BLOCK))}
        tps = {int(i) for i in np.flatnonzero(db.group == 7)} | IX.teleport_ids(xml)
        return cls(base.ground, base.block, base.fc, base.names, IX.door_ids(xml), usable, tps)

    def closed_door(self, ids):
        return any(s in self.doors and s in self.block for s in ids)


# ------------------------------------------------------------------------------------------------ the map
class Portal:
    __slots__ = ('pid', 'kind', 'pos', 'land', 'item', 'label', 'entries')

    def __init__(self, pid, kind, pos, land, item, label, entries):
        self.pid, self.kind, self.pos, self.land, self.item, self.label = pid, kind, tuple(pos), tuple(land), item, label
        self.entries = [tuple(e) for e in entries]

    def row(self):
        return [self.pid, self.kind, list(self.pos), list(self.land), self.item, self.label, [list(e) for e in self.entries]]


class Floor:
    """one floor's region labels: 0 = no standing there, else the region number; doors marked apart"""
    __slots__ = ('x0', 'y0', 'w', 'h', 'lab', 'door')

    def __init__(self, x0, y0, w, h):
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        self.lab = array.array('i', [0]) * (w * h)   # no transient bytes of the same size beside it
        self.door = set()

    def idx(self, x, y):
        x, y = x - self.x0, y - self.y0
        return y * self.w + x if 0 <= x < self.w and 0 <= y < self.h else -1


BLOCK_GAP = 16          # tiles of nothing that cut a floor in two blocks (2 or more: 8-way neighbours never reach across)
GRID = 64               # the cell of the block index


def _cuts(ps, axis, gap):
    """ps cut where the sorted coordinate `axis` jumps by more than gap"""
    ps = sorted(ps, key=lambda p: p[axis])
    out, cur = [], [ps[0]]
    for a, b in zip(ps, ps[1:]):
        if b[axis] - a[axis] > gap:
            out.append(cur)
            cur = []
        cur.append(b)
    out.append(cur)
    return out


def split_blocks(ps, gap=BLOCK_GAP):
    """the points of one floor in groups whose boxes hold no empty band wider than gap, cut along x and y until none is left. One dense
    box over the base world's floors (the content areas at x 14340-18972, the world at 31500-33800) took 9.3 GB (live run 50864702823)"""
    todo, out = ([list(ps)] if ps else []), []
    while todo:
        g = todo.pop()
        parts = _cuts(g, 0, gap)
        if len(parts) == 1:
            parts = _cuts(g, 1, gap)
        if len(parts) == 1:
            out.append(g)
        else:
            todo.extend(parts)
    return out


def _cuts_idx(sel, coord, gap):
    """_cuts over index arrays: sel sorted by coord (stable, as sorted()), cut where it jumps by more than gap"""
    import numpy as np
    o = sel[np.argsort(coord[sel], kind='stable')]
    return np.split(o, np.flatnonzero(np.diff(coord[o]) > gap) + 1)


def split_blocks_idx(xs, ys, gap=BLOCK_GAP):
    """split_blocks over the coordinate arrays of one floor: [index arrays], the same groups in the same order"""
    import numpy as np
    todo, out = ([np.arange(len(xs))] if len(xs) else []), []
    while todo:
        g = todo.pop()
        parts = _cuts_idx(g, xs, gap)
        if len(parts) == 1:
            parts = _cuts_idx(g, ys, gap)
        if len(parts) == 1:
            out.append(g)
        else:
            todo.extend(parts)
    return out


class NavMap:
    def __init__(self):
        self.floors, self.portals, self.by_comp, self.comps, self.grid = {}, [], {}, 0, {}

    def _index(self):
        """(z, x // GRID, y // GRID) -> the blocks over that cell"""
        self.grid = {}
        for z, fs in self.floors.items():
            for f in fs:
                for gx in range(f.x0 // GRID, (f.x0 + f.w - 1) // GRID + 1):
                    for gy in range(f.y0 // GRID, (f.y0 + f.h - 1) // GRID + 1):
                        self.grid.setdefault((z, gx, gy), []).append(f)

    def block(self, p):
        """the block of floor p[2] whose box holds p, else None"""
        for f in self.grid.get((p[2], p[0] // GRID, p[1] // GRID), ()):
            if f.idx(p[0], p[1]) >= 0:
                return f
        return None

    # -------------------------------------------------- build
    @classmethod
    def build(cls, kinds, world, positions, teleports=()):
        """positions: every tile position of the map; teleports: [(pos, item, dest)]"""
        nav = cls()
        stand, fc_tiles, doors = set(), {}, set()
        for p in positions:
            ids = world.tile(*p)
            if not ids or ids[0] not in kinds.ground:
                continue
            vals, act = CD.tile_fc(kinds, ids)
            tp = any(s in kinds.teleports for s in ids)
            if vals or act or tp:
                fc_tiles[p] = ids
            if kinds.closed_door(ids):
                doors.add(p)
                continue
            if any(s in kinds.block for s in ids):
                continue
            if (vals and not act) or tp:
                continue   # a step or a teleport tile is a way, not a place to stand
            stand.add(p)
        by_z = {}
        for p in stand | doors:
            by_z.setdefault(p[2], []).append(p)
        for z, zps in by_z.items():
            nav.floors[z] = []
            for ps in split_blocks(zps):
                xs, ys = [p[0] for p in ps], [p[1] for p in ps]
                f = Floor(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
                f.door = {(p[0], p[1]) for p in ps if p in doors}
                for p in ps:
                    f.lab[f.idx(p[0], p[1])] = -1
                nav.floors[z].append(f)
        nav._index()
        nav._label()
        nav._portals(kinds, world, fc_tiles, teleports)
        return nav

    @classmethod
    def from_map(cls, kinds, m, teleports=()):
        """build() over the arrays of an otbm.Map (tiles, items): the same blocks, regions and ways, with no Python object per tile. The
        base world (18.2 M tiles) through build() held a tuple, an id list and set entries per tile and ended in a MemoryError under its
        4860 MB cap (live run 50880851331)"""
        import numpy as np
        nav = cls()
        items, t = m.items, m.tiles
        cnt = t['cnt']
        nt = len(cnt)
        present = np.flatnonzero(np.bincount(items, minlength=1)) if len(items) else np.zeros(0, np.int64)
        size = int(present[-1]) + 1 if len(present) else 1
        owner = np.repeat(np.arange(nt, dtype=np.int32), cnt.astype(np.int64))   # the items array is in tile order

        def any_of(ids):
            lut = np.zeros(size, bool)
            ids = [i for i in ids if 0 <= i < size]
            lut[ids] = True
            out = np.zeros(nt, bool)
            out[owner[lut[items]]] = True
            return out
        has = cnt > 0
        ground = np.zeros(nt, bool)
        gl = np.zeros(size, bool)
        gl[[i for i in kinds.ground if 0 <= i < size]] = True
        ground[has] = gl[items[t['off'][has].astype(np.int64)]]
        del gl, has
        pids = [int(i) for i in present]
        vals = any_of([i for i in pids if kinds.fc.get(i)])
        act = any_of([i for i in pids if kinds.action(i)])
        tp = any_of(kinds.teleports)
        door = ground & any_of(kinds.doors & kinds.block)
        fc = ground & (vals | act | tp)
        stand = ground & ~door & ~any_of(kinds.block) & ~((vals & ~act) | tp)   # build(): a door first, then a blocker, then a way
        del owner, vals, act, tp, ground
        fc_tiles = {}
        for i in np.flatnonzero(fc).tolist():
            fc_tiles[(int(t['x'][i]), int(t['y'][i]), int(t['z'][i]))] = [int(s) for s in m.stack(i)]
        del fc
        keep = stand | door
        del stand
        for z in np.unique(t['z'][keep]).tolist():
            sel = np.flatnonzero(keep & (t['z'] == z))
            xs, ys, dz = t['x'][sel].astype(np.int32), t['y'][sel].astype(np.int32), door[sel]
            del sel
            nav.floors[z] = []
            for g in split_blocks_idx(xs, ys):
                gx, gy = xs[g], ys[g]
                x0, y0 = int(gx.min()), int(gy.min())
                f = Floor(x0, y0, int(gx.max()) - x0 + 1, int(gy.max()) - y0 + 1)
                gd = dz[g]
                f.door = set(zip(gx[gd].tolist(), gy[gd].tolist()))
                np.frombuffer(f.lab, np.int32)[(gy - y0) * f.w + (gx - x0)] = -1
                nav.floors[z].append(f)
        del keep, door
        nav._index()
        nav._label()
        nav._portals(kinds, CD.MapWorld(m), fc_tiles, teleports)
        return nav

    def _label(self):
        n = 0
        for f in (f for z in sorted(self.floors) for f in self.floors[z]):
            lab, w, h = f.lab, f.w, f.h
            for start in range(len(lab)):
                if lab[start] != -1:
                    continue
                n += 1
                lab[start] = n
                stack = [start]
                while stack:
                    i = stack.pop()
                    x, y = i % w, i // w
                    for dx, dy in NEIGH8:
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < w and 0 <= ny < h:
                            j = ny * w + nx
                            if lab[j] == -1:
                                lab[j] = n
                                stack.append(j)
        self.comps = n

    def _portals(self, kinds, world, fc_tiles, teleports):
        out = []
        for p in sorted(fc_tiles):
            ids = fc_tiles[p]
            r = CD.check_tile(kinds, world, p)
            if r is None or r['dead']:
                continue
            vals, act = CD.tile_fc(kinds, ids)
            fcs = [s for s in ids if kinds.fc.get(s) or kinds.action(s)]
            label = kinds.label(fcs[0]) if fcs else 'other'
            if act and not vals:
                kind = 'rope' if label == 'rope' else 'use'
                entries = [q for q in [p] + [(p[0] + dx, p[1] + dy, p[2]) for dx, dy in NEIGH8] if self.comp(q)]
            else:
                kind = 'step'
                entries = [q for q in [(p[0] + dx, p[1] + dy, p[2]) for dx, dy in NEIGH8] if self.comp(q)]
            if entries and self.comp(r['land']):
                out.append(Portal(len(out), kind, p, r['land'], fcs[0] if fcs else 0, label, entries))
        for p, item, dest in teleports:
            p, dest = tuple(p), tuple(dest)
            if dest == (0, 0, 0):
                continue
            land = dest if self.comp(dest) else next((q for q in CD.around9(dest) if self.comp(q)), None)
            entries = [q for q in [(p[0] + dx, p[1] + dy, p[2]) for dx, dy in NEIGH8] if self.comp(q)]
            if land and entries:
                out.append(Portal(len(out), 'teleport', p, land, item, 'teleport', entries))
        self.portals = out
        self.by_comp = {}
        for pt in out:
            for c in {self.comp(e) for e in pt.entries}:
                self.by_comp.setdefault(c, []).append(pt.pid)

    # -------------------------------------------------- read
    def comp(self, p):
        f = self.block(p)
        if f is None:
            return 0
        i = f.idx(p[0], p[1])
        return f.lab[i] if i >= 0 and f.lab[i] > 0 else 0

    def walkable(self, p):
        return self.comp(p) > 0

    def is_door(self, p):
        f = self.block(p)
        return bool(f) and (p[0], p[1]) in f.door

    def step_cost(self, a, b, seed=None):
        c = DIAG if a[0] != b[0] and a[1] != b[1] else 1.0
        if self.is_door(b):
            c += DOOR_COST
        if seed is not None:
            c += tile_noise(seed, *b) / 10.0
        return c

    def near_walkable(self, p, r=2):
        """p when a bot can stand there, else the nearest such tile within r (the spot of an NPC, a marked place)"""
        if self.walkable(p):
            return tuple(p)
        best = None
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                q = (p[0] + dx, p[1] + dy, p[2])
                if self.walkable(q) and (best is None or octile(p, q) < octile(p, best)):
                    best = q
        return best

    # -------------------------------------------------- cache
    def save(self, path, key):
        meta = {'v': CACHE_VERSION, 'key': key, 'comps': self.comps, 'portals': [p.row() for p in self.portals],
                'floors': {str(z): [[f.x0, f.y0, f.w, f.h, sorted(f.door)] for f in fs] for z, fs in self.floors.items()}}
        tmp = '%s.%d.tmp' % (path, os.getpid())   # a child build and a run never share the half-written file
        with gzip.open(tmp, 'wb') as out:
            head = json.dumps(meta).encode()
            out.write(b'%d\n' % len(head) + head)
            for z in sorted(self.floors):
                for fl in self.floors[z]:
                    out.write(fl.lab.tobytes())
        os.replace(tmp, path)

    @classmethod
    def load(cls, path, key):
        """the cached map, or None when the file is missing, old or of another map"""
        try:
            with gzip.open(path, 'rb') as f:
                n = int(f.readline())
                meta = json.loads(f.read(n))
                if meta.get('v') != CACHE_VERSION or meta.get('key') != key:
                    return None
                nav = cls()
                for z in sorted(meta['floors'], key=int):
                    nav.floors[int(z)] = []
                    for x0, y0, w, h, door in meta['floors'][z]:
                        fl = Floor(x0, y0, w, h)
                        fl.lab = array.array('i')
                        fl.lab.frombytes(f.read(4 * w * h))
                        fl.door = {tuple(d) for d in door}
                        nav.floors[int(z)].append(fl)
        except (OSError, ValueError, KeyError, EOFError):
            return None
        nav._index()
        nav.comps = meta['comps']
        nav.portals = [Portal(*r) for r in meta['portals']]
        for pt in nav.portals:
            for c in {nav.comp(e) for e in pt.entries}:
                nav.by_comp.setdefault(c, []).append(pt.pid)
        return nav


def map_key(*paths):
    """what the cache is keyed by: the size and time of the map and the item files"""
    out = []
    for p in paths:
        try:
            st = os.stat(p)
            out.append([os.path.basename(p), st.st_size, st.st_mtime_ns])
        except OSError:
            out.append([os.path.basename(p or ''), 0, 0])
    return out


def from_otbm(map_path, items_dir, cache=None):
    """NavMap of an installed map (items.otb and items.xml in items_dir), from the cache when it is current"""
    otb, xml = os.path.join(items_dir, 'items.otb'), os.path.join(items_dir, 'items.xml')
    key = map_key(map_path, otb, xml)
    cache = cache or map_path + '.nav.gz'
    nav = NavMap.load(cache, key)
    if nav is not None:
        return nav
    import otbm
    m = otbm.load_otbm(map_path)
    kinds = NavKinds.from_files(otb, xml)
    tps = []
    for ti, iid, dest in otbm.teleports(m, kinds.teleports):
        tps.append(((int(m.tiles['x'][ti]), int(m.tiles['y'][ti]), int(m.tiles['z'][ti])), iid, tuple(int(v) for v in dest)))
    otbm.drop_raw(m)   # the raw node stream (about 2 GB on the base world) is no longer read
    nav = NavMap.from_map(kinds, m, tps)
    del m
    try:
        nav.save(cache, key)
    except OSError:
        pass
    return nav


# The base world (18.2 M tiles) needs about 8 GB of Python objects to build. On a 16 GB CI runner beside tfs that was the kernel's
# OOM kill of the whole run (live run 50864702823: testers.py and tfs killed after 3 min, the job's report lost). So the run builds the map
# in a child process whose data is held under a share of the free memory: past it the child ends in a MemoryError and the bots walk as before.
NAV_MEM_SHARE = 0.5     # share of MemAvailable the child build may take
NAV_MEM_MIN_MB = 512


def mem_available_mb(path='/proc/meminfo'):
    """MemAvailable in MB, None when the system has no /proc/meminfo"""
    try:
        with open(path) as f:
            for line in f:
                if line.startswith('MemAvailable:'):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def nav_cap_mb(avail_mb):
    """the address space cap of the child build, None when the free memory is not known"""
    return max(NAV_MEM_MIN_MB, int(avail_mb * NAV_MEM_SHARE)) if avail_mb else None


def set_mem_cap(mb):
    """the process's data (heap and private maps, RLIMIT_DATA: not the address space numpy and the libraries reserve) capped at mb MB, never
    above a hard limit already set: an allocation past it is a MemoryError, not the kernel's OOM kill. On Linux the process also gets a
    SIGTERM when its parent ends, so an early end of testers.py leaves no child building on"""
    import resource
    b = int(mb) << 20
    hard = resource.getrlimit(resource.RLIMIT_DATA)[1]
    if hard != resource.RLIM_INFINITY:
        b = min(b, hard)
    resource.setrlimit(resource.RLIMIT_DATA, (b, hard))
    try:
        import ctypes, signal
        ctypes.CDLL(None, use_errno=True).prctl(1, int(signal.SIGTERM))   # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        pass


def build_capped(map_path, items_dir, cache):
    """from_otbm in a child process capped at nav_cap_mb (tester_nav.py build --mem-mb), the result read from the cache it writes;
    in this process when the free memory is not known (no /proc/meminfo). RuntimeError when the child built no map"""
    import subprocess
    key = map_key(map_path, os.path.join(items_dir, 'items.otb'), os.path.join(items_dir, 'items.xml'))
    nav = NavMap.load(cache, key)
    if nav is not None:
        return nav
    cap = nav_cap_mb(mem_available_mb())
    if cap is None:
        return from_otbm(map_path, items_dir, cache)
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')   # no thread buffers inside the cap
    p = subprocess.run([sys.executable, '-I', os.path.abspath(__file__), 'build', map_path, '--items', items_dir, '--cache', cache,
                        '--mem-mb', str(cap)], env=env, capture_output=True, text=True)
    nav = NavMap.load(cache, key)
    if nav is None:
        lines = (p.stdout + p.stderr).strip().splitlines()
        if p.returncode == 0:
            raise RuntimeError('the map was built but its cache %s could not be written' % cache)
        raise RuntimeError('the map build stopped under its %d MB cap (exit %d: %s)' % (cap, p.returncode, lines[-1][:80] if lines else ''))
    return nav


# ------------------------------------------------------------------------------------------------ plans
class Blacklist:
    """ways that did not move the bot: left out for ttl seconds"""

    def __init__(self, ttl=BLACKLIST_TTL):
        self.ttl, self.until = ttl, {}

    def mark(self, pid, now):
        self.until[pid] = now + self.ttl

    def active(self, now):
        for k in [k for k, t in self.until.items() if t <= now]:
            del self.until[k]
        return set(self.until)


def plan(nav, start, goal, avoid=(), max_portals=24):
    """[('walk', pos) | ('portal', Portal)] from start to goal, or None. The walk legs end at a portal's entry tile next to it;
    the last walk ends at the goal. Cost: straight distance inside a region (a lower bound), PORTAL_COST a way"""
    start, goal = tuple(start), tuple(goal)
    cs, cg = nav.comp(start), nav.comp(goal)
    if not cs or not cg:
        return None
    if cs == cg:
        return [('walk', goal)]
    avoid = set(avoid)
    best = {start: 0.0}
    prev = {}
    heap = [(0.0, 0, start, 0)]
    seq = 1
    while heap:
        cost, _, pos, hops = heapq.heappop(heap)
        if cost > best.get(pos, math.inf):
            continue
        c = nav.comp(pos)
        if c == cg:
            legs = [('walk', goal)]
            while pos in prev:
                pos, pt = prev[pos]
                legs.append(('portal', pt))
                legs.append(('walk', min((e for e in pt.entries if nav.comp(e) == nav.comp(pos)), key=lambda e: octile(pos, e))))
            return legs[::-1]
        if hops >= max_portals:
            continue
        for pid in nav.by_comp.get(c, ()):
            if pid in avoid:
                continue
            pt = nav.portals[pid]
            entry = min((e for e in pt.entries if nav.comp(e) == c), key=lambda e: octile(pos, e))
            nc = cost + octile(pos, entry) + PORTAL_COST.get(pt.kind, 3.0)
            land = pt.land
            if nav.comp(land) == cg:
                nc_goal = nc + octile(land, goal)
            else:
                nc_goal = nc
            if nc_goal < best.get(land, math.inf):
                best[land] = nc_goal if nav.comp(land) == cg else nc
                prev[land] = (pos, pt)
                heapq.heappush(heap, (best[land], seq, land, hops + 1))
                seq += 1
    return None


def plan_cost(legs, start):
    if legs is None:
        return None
    cost, pos = 0.0, tuple(start)
    for kind, x in legs:
        if kind == 'walk':
            cost += octile(pos, x)
            pos = x
        else:
            cost += PORTAL_COST.get(x.kind, 3.0)
            pos = x.land
    return cost


def astar(nav, start, goal, seed=None, limit=200000):
    """[pos ...] from start to goal (both included) inside one region, 8 ways, doors at a cost; None when there is none"""
    start, goal = tuple(start), tuple(goal)
    if start[2] != goal[2] or not nav.walkable(start) or not nav.walkable(goal) or nav.comp(start) != nav.comp(goal):
        return None
    z = start[2]
    g = {start: 0.0}
    prev = {}
    heap = [(octile(start, goal), 0, start)]
    seq, seen = 1, 0
    while heap:
        _, _, p = heapq.heappop(heap)
        if p == goal:
            out = [p]
            while p in prev:
                p = prev[p]
                out.append(p)
            return out[::-1]
        seen += 1
        if seen > limit:
            return None
        for dx, dy in NEIGH8:
            q = (p[0] + dx, p[1] + dy, z)
            if not nav.walkable(q):
                continue
            if dx and dy and not (nav.walkable((p[0] + dx, p[1], z)) or nav.walkable((p[0], p[1] + dy, z))):
                continue   # no squeeze between two walls
            ng = g[p] + nav.step_cost(p, q, seed)
            if ng < g.get(q, math.inf):
                g[q] = ng
                prev[q] = p
                heapq.heappush(heap, (ng + octile(q, goal), seq, q))
                seq += 1
    return None


def steps_of(path):
    """(dx, dy) steps of a tile path"""
    return [(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:])]


# ------------------------------------------------------------------------------------------------ doors and NPCs
def door_steps(nav, pos, path, radius=DOOR_RADIUS):
    """the door cascade after a refused step: [('door' | 'use' | 'walk_door', pos)] in the order a person tries them"""
    pos = tuple(pos)
    out = []
    nxt = tuple(path[0]) if path else None
    if nxt and nav.is_door(nxt):
        out.append(('door', nxt))
    elif nxt:
        out.append(('use', nxt))
    for dx, dy in NEIGH8:
        q = (pos[0] + dx, pos[1] + dy, pos[2])
        if nav.is_door(q) and ('door', q) not in out:
            out.append(('door', q))
    for p in path or ():
        p = tuple(p)
        if cheb(pos, p) > radius:
            break
        if nav.is_door(p) and cheb(pos, p) > 1:
            out.append(('walk_door', p))
            break
    return out


def line_clear(nav, a, b):
    """True when no tile on the straight line between a and b (ends left out) is one nobody stands on"""
    x0, y0, x1, y1 = a[0], a[1], b[0], b[1]
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while (x0, y0) != (x1, y1):
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy
        if (x0, y0) != (x1, y1) and not nav.walkable((x0, y0, a[2])):
            return False
    return True


def anchors(nav, npc, origin=None, n=ANCHOR_N, r=ANCHOR_R):
    """the tiles a bot stands on to talk to the NPC at npc, nearest to origin (or to the NPC) first"""
    npc = tuple(npc)
    ref = tuple(origin) if origin else npc
    got = []
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            q = (npc[0] + dx, npc[1] + dy, npc[2])
            if (dx or dy) and nav.walkable(q) and not nav.is_door(q) and line_clear(nav, q, npc):
                got.append(q)
    if origin and nav.comp(ref):
        got = [q for q in got if nav.comp(q) == nav.comp(ref)] or got
    got.sort(key=lambda q: (octile(ref, q), cheb(q, npc), q))
    return got[:n]


class Reservations:
    """soft holds on anchor tiles: a bot takes a tile no other bot holds when there is one"""

    def __init__(self, ttl=RESERVE_TTL):
        self.ttl, self.held = ttl, {}

    def pick(self, bot, tiles, now):
        free = [t for t in tiles if not self._taken(t, now, bot)]
        t = (free or list(tiles) or [None])[0]
        if t is not None:
            self.held[t] = (bot, now + self.ttl)
        return t

    def _taken(self, t, now, bot):
        h = self.held.get(t)
        return bool(h) and h[0] != bot and h[1] > now

    def release(self, bot):
        for t in [t for t, h in self.held.items() if h[0] == bot]:
            del self.held[t]


# ------------------------------------------------------------------------------------------------ routes
def load_routes(path):
    """{route: [row]} of a route CSV; row: dict(seq, kind, pos, arg, line)"""
    out = {}
    with open(path, newline='', encoding='utf-8') as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            try:
                pos = (int(row['x']), int(row['y']), int(row['z']))
                seq = int(row['seq'])
            except (KeyError, TypeError, ValueError):
                pos, seq = None, None
            out.setdefault((row.get('route') or '').strip(), []).append(
                dict(seq=seq, kind=(row.get('kind') or '').strip(), pos=pos, arg=(row.get('arg') or '').strip(), line=n))
    for rows in out.values():
        rows.sort(key=lambda r: (r['seq'] is None, r['seq'] or 0))
    return out


def validate(routes, nav=None):
    """[problem text] of the routes: names, sequence, kinds, positions; with a map every position and every leg"""
    out = []
    for name, rows in sorted(routes.items()):
        if not name or not re.match(r'^[a-z0-9_]+$', name):
            out.append('line %d: route name %r: lowercase letters, digits and _' % (rows[0]['line'], name))
        seqs = [r['seq'] for r in rows]
        if None in seqs or len(set(seqs)) != len(seqs):
            out.append('%s: seq missing or repeated' % name)
        prev = None
        for r in rows:
            where = '%s line %d' % (name, r['line'])
            if r['kind'] not in ROUTE_KINDS:
                out.append('%s: kind %r is none of %s' % (where, r['kind'], ', '.join(ROUTE_KINDS)))
                continue
            if r['pos'] is None:
                out.append('%s: no position' % where)
                continue
            if r['kind'] == 'wait' and not r['arg'].isdigit():
                out.append('%s: wait needs seconds in arg' % where)
            if r['kind'] == 'npc' and not r['arg']:
                out.append('%s: npc needs the NPC name in arg' % where)
            if nav is None:
                continue
            p = r['pos']
            if r['kind'] in ('walk', 'hunt', 'wait') and not nav.walkable(p):
                out.append('%s: %s,%s,%s is no tile a bot stands on' % ((where,) + p))
                continue
            if r['kind'] == 'portal' and not any(cheb(pt.pos, p) <= 1 and pt.pos[2] == p[2] for pt in nav.portals):
                out.append('%s: no way between floors at %s,%s,%s' % ((where,) + p))
                continue
            if r['kind'] == 'door' and not nav.is_door(p):
                out.append('%s: no closed door at %s,%s,%s' % ((where,) + p))
                continue
            if r['kind'] == 'npc' and not anchors(nav, p):
                out.append('%s: no free tile beside the NPC at %s,%s,%s' % ((where,) + p))
                continue
            here = nav.near_walkable(p) if r['kind'] in ('portal', 'door', 'npc', 'use') else p
            if prev is not None and here is not None and plan(nav, prev, here) is None:
                out.append('%s: no way from %s,%s,%s' % ((where,) + prev))
            if here is not None:
                prev = next((pt.land for pt in nav.portals if cheb(pt.pos, p) <= 1 and pt.pos[2] == p[2]), here) \
                    if r['kind'] == 'portal' else here
    return out


# ------------------------------------------------------------------------------------------------ the bot's side
class Valve:
    """a time limit on a part of a walk: over() once the part took longer than its limit"""

    def __init__(self, limit, now):
        self.limit, self.t0 = limit, now

    def over(self, now):
        return now - self.t0 > self.limit

    def reset(self, now):
        self.t0 = now


class NavStats:
    """the navigation counters of a bot: the live map and the report read them"""
    KEYS = ('plans', 'replans', 'no_plan', 'legs', 'portals', 'portal_fail', 'blacklisted', 'doors', 'anchors',
            'stuck_waypoint', 'stuck_route', 'stuck_travel')

    def __init__(self):
        self.n = {k: 0 for k in self.KEYS}
        self.beat = None

    def add(self, key, k=1):
        self.n[key] = self.n.get(key, 0) + k

    def heartbeat(self, now, goal=None, leg=None):
        self.beat = {'t': now, 'goal': goal, 'leg': leg}
        return dict(self.beat, nav=dict(self.n))

    def merge(self, other):
        for k, v in other.n.items():
            self.n[k] = self.n.get(k, 0) + v


class Trip:
    """one trip of a bot over a plan: the next leg, the valves, the blacklist and the replans.
    next_leg() -> ('walk', pos) | ('portal', Portal) | None (arrived) | ('stuck', why)"""

    def __init__(self, nav, start, goal, blacklist, stats, now, seed=None):
        self.nav, self.goal, self.bl, self.stats, self.seed = nav, tuple(goal), blacklist, stats, seed
        self.travel = Valve(VALVES['travel'], now)
        self.route = Valve(VALVES['route'], now)
        self.wp = Valve(VALVES['waypoint'], now)
        self.legs = None
        self.pending = None
        self.replan(start, now, first=True)

    def replan(self, pos, now, first=False):
        self.legs = plan(self.nav, pos, self.goal, self.bl.active(now))
        self.stats.add('plans' if first else 'replans')
        if self.legs is None:
            self.stats.add('no_plan')
        self.route.reset(now)
        self.wp.reset(now)

    def next_leg(self, pos, now):
        pos = tuple(pos)
        if self.travel.over(now):
            self.stats.add('stuck_travel')
            return ('stuck', 'travel')
        if self.route.over(now):
            self.stats.add('stuck_route')
            self.replan(pos, now)
        if self.pending is not None:
            kind, x = self.pending
            if kind == 'portal' and self.nav.comp(pos) != self.nav.comp(x.land):
                self.bl.mark(x.pid, now)
                self.stats.add('portal_fail')
                self.stats.add('blacklisted')
                self.replan(pos, now)
            self.pending = None
        if self.legs is None:
            return ('stuck', 'no way')
        # walk_to_plain finishes within one tile. Do not keep requesting
        # the final leg from beside its goal, or accept it across a wall.
        while self.legs and self.legs[0][0] == 'walk':
            dest = self.legs[0][1]
            if pos[2] != dest[2] or cheb(pos, dest) > 1:
                break
            if dest == self.goal and pos != dest and self.nav.comp(pos) != self.nav.comp(dest):
                break
            self.legs.pop(0)
            self.wp.reset(now)
        if not self.legs:
            return None
        if self.wp.over(now):
            self.stats.add('stuck_waypoint')
            self.replan(pos, now)
            if self.legs is None:
                return ('stuck', 'waypoint')
        leg = self.legs[0]
        if leg[0] == 'portal':
            self.legs.pop(0)
            self.pending = leg
            self.stats.add('portals')
            self.wp.reset(now)
        self.stats.add('legs')
        return leg


# ------------------------------------------------------------------------------------------------ the run's map
class NavHub:
    """the run's one NavMap, read in a thread at the start (a minute for a large map, then the cache): nav is None until it is
    ready, and the bots walk as before meanwhile. Reservations of NPC tiles are the run's; each bot keeps its own Blacklist"""

    def __init__(self):
        self.nav, self.why, self.res, self.stats = None, 'not started', Reservations(), NavStats()

    def start(self, server_dir, map_name, cache_dir, log=print):
        import threading
        if not server_dir or not map_name:
            self.why = 'no server folder or map name'
            return None
        data = os.path.join(server_dir, 'data')
        path = os.path.join(data, 'world', map_name if map_name.endswith('.otbm') else map_name + '.otbm')
        items = os.path.join(data, 'items')
        if not os.path.isfile(path) or not os.path.isfile(os.path.join(items, 'items.otb')):
            self.why = 'no map or items.otb'
            return None
        cache = os.path.join(cache_dir or os.path.dirname(path), os.path.basename(path) + '.nav.gz')

        def work():
            t0 = time.time()
            self.why = 'reading the map'
            try:
                self.nav = build_capped(path, items, cache)
                self.why = 'ready'
                log('bot map (O1053): %d regions, %d ways between floors (%.0f s)' % (self.nav.comps, len(self.nav.portals),
                                                                                 time.time() - t0))
            except Exception as e:   # numpy missing, a map the reader does not know: the bots walk as before
                self.why = '%s: %s' % (type(e).__name__, str(e)[:100])
                log('bot map (O1053): off (%s)' % self.why)
        th = threading.Thread(target=work, name='tester-nav', daemon=True)
        th.start()
        return th


# ------------------------------------------------------------------------------------------------ the gate
def gate(nav, cases):
    """[failure text] of the cases: (name, start, goal, expect 'reach' | 'none', max cost or None)"""
    out = []
    for name, start, goal, expect, max_cost in cases:
        legs = plan(nav, start, goal)
        if expect == 'none':
            if legs is not None:
                out.append('%s: a way was found where none should be' % name)
            continue
        if legs is None:
            out.append('%s: no way from %s to %s' % (name, start, goal))
            continue
        cost = plan_cost(legs, start)
        if max_cost is not None and cost > max_cost:
            out.append('%s: costs %.1f, more than %.1f' % (name, cost, max_cost))
        pos = tuple(start)
        for kind, x in legs:
            if kind == 'walk':
                if astar(nav, pos, x) is None:
                    out.append('%s: the leg %s -> %s has no tile path' % (name, pos, x))
                    break
                pos = x
            else:
                pos = x.land
    return out


def read_cases(path):
    out = []
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            out.append((row['name'], tuple(int(v) for v in row['start'].split(',')), tuple(int(v) for v in row['goal'].split(',')),
                        row.get('expect') or 'reach', float(row['max_cost']) if row.get('max_cost') else None))
    return out


def main(argv):
    if len(argv) < 2 or argv[0] not in ('build', 'plan', 'gate', 'routes'):
        print(__doc__.split('usage:')[1].split('Written')[0].strip())
        return 2
    cmd, rest = argv[0], argv[1:]

    def opt(name):
        if name in rest:
            i = rest.index(name)
            v = rest[i + 1]
            del rest[i:i + 2]
            return v
        return None
    items, cache, cases = opt('--items'), opt('--cache'), opt('--cases')
    mem = opt('--mem-mb')
    if mem:
        set_mem_cap(mem)
    if cmd == 'routes':
        routes = load_routes(rest[0])
        nav = from_otbm(rest[1], items) if len(rest) > 1 and items else None
        probs = validate(routes, nav)
        for p in probs:
            print(p)
        print('%d route(s), %d problem(s)' % (len(routes), len(probs)))
        return 1 if probs else 0
    if not items:
        print('--items DIR is needed')
        return 2
    t0 = time.time()
    nav = from_otbm(rest[0], items, cache)
    print('regions %d, ways %d (%.1f s)' % (nav.comps, len(nav.portals), time.time() - t0))
    if cmd == 'plan':
        a, b = (tuple(int(v) for v in s.split(',')) for s in rest[1:3])
        legs = plan(nav, a, b)
        if legs is None:
            print('no way')
            return 1
        for kind, x in legs:
            print(kind, x if kind == 'walk' else '%s %s at %s -> %s' % (x.kind, x.label, x.pos, x.land))
        return 0
    if cmd == 'gate':
        fails = gate(nav, read_cases(cases))
        for f in fails:
            print('FAIL', f)
        print('%d failure(s)' % len(fails))
        return 1 if fails else 0
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
