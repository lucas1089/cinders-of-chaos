#!/usr/bin/env python3
"""The route on foot over the installed map for the whole-world walk (O988; server/README.md "Whole-world walk of the campaign
map (O985)", "Routes of the world walk (O988)"; tests: tester_worldroute_test.py).

The live campaign walk of O985 (run 48904183289) failed 104 of 143 targets with "no path" in 0 to 9 seconds: `!tester path
toward` takes legs of 14 tiles on the straight line to the goal, and the engine's own path search gives up after 512 nodes.
On the campaign world the straight line runs into a city wall, a river or the edge of a zone box at once, and the walk ended
there, while the world generator's own reach (world_campaign.py) reaches every walkable tile from the first temple. Here the
bot plans its way on the map the server runs (data/world/<id>.otbm, with items.otb and items.xml for the item flags), A* over
the walkable tiles and the floor changes, and walks it in legs of LEG tiles through those waypoints by `path toward` (a leg is
well inside the engine's search).

  Router.load(server_dir, world_id) -> a Router, or None (no numpy, no map, no items.otb)
  router.route(start, goal, near)   -> [(x, y, z), ...] the tiles from start to within `near` of goal, or None (no way on the map)
  waypoints(path, leg)              -> the tiles a bot walks to in turn: every `leg` tiles on a floor, the tile before each floor
                                       change and the first one after it, the last tile
  Router.from_grid(walk, changes)   -> a Router of a plain set of walkable tiles and floor changes (the tests)

Walkable: a ground, no item that blocks a creature or the path finder (otb flags 1 and 4), no floor change, no teleport, no
house tile (a stranger may not enter). A floor change tile (a hole, a stair, a ladder, a rope spot) joins the walkable tiles
next to it with the walkable tiles within one tile of the same x, y one floor down (down: the otb flag or items.xml
floorchange down) or up (any other). numpy and tools/map/otbm.py read the map; without numpy the walk keeps the plain legs.
"""
import heapq
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAP_TOOLS = os.path.join(HERE, '..', '..', 'tools', 'map')

LEG = 10               # tiles between two waypoints on a floor (the helper's `path toward` walks a goal within 16 in one leg)
MAX_NODES = 600000     # A* nodes before a route gives up (a whole continent is about 400000 walkable tiles)
D8 = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
FLAG_BLOCK_SOLID, FLAG_BLOCK_PATH, FLAG_FLOOR_DOWN = 1, 4, 1 << 8
GROUP_GROUND, GROUP_TELEPORT = 1, 7


def xml_floor_down(path):
    """the item ids items.xml gives floorchange down"""
    import re
    with open(path, encoding='latin-1') as f:
        text = f.read()
    out = set()
    for m in re.finditer(r'<item\b([^>]*?)(/?)>', text):
        if m.group(2):
            continue
        end = text.find('</item>', m.end())
        if not re.search(r'key="floorchange"\s+value="down"', text[m.end():end]):
            continue
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        if 'id' in a:
            out.add(int(a['id']))
        elif 'fromid' in a and 'toid' in a:
            out.update(range(int(a['fromid']), int(a['toid']) + 1))
    return {i for i in out if 0 <= i < 65536}


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


class Router:
    def __init__(self, walkable, jumps, doors=None):
        self.walkable = walkable   # (x, y, z) -> bool
        self.jumps = jumps         # (x, y, z) -> [(x, y, z) landing] : from a walkable tile beside a floor change
        self.doors = doors or {}   # (x, y, z) -> (client id, stack position) of a closed door a person opens by use
        self.nodes = 0

    @classmethod
    def from_grid(cls, walk, changes=(), doors=None):
        """walk: set of (x, y, z); changes: [((x, y, z), 'down' | 'up')]; doors: {(x, y, z): (client id, stack position)}"""
        walk = set(walk)
        return cls(walk.__contains__, _jumps(walk.__contains__, changes), doors)

    def door(self, p):
        """(client id, stack position) of the closed door at p, or None"""
        return self.doors.get(tuple(p))

    @classmethod
    def load(cls, server_dir, world_id, log=None):
        try:
            return cls._load(server_dir, world_id)
        except Exception as e:   # the walk then keeps its plain legs; the reason goes to the run's console
            if log:
                log('world walk routes: no map routes (%s: %s)' % (type(e).__name__, str(e)[:120]))
            return None

    @classmethod
    def _load(cls, server_dir, world_id):
        import numpy as np
        if MAP_TOOLS not in sys.path:
            sys.path.insert(0, MAP_TOOLS)
        import otbm
        from itemdb import ItemDB
        data = os.path.join(server_dir, 'data')
        otb = os.path.join(data, 'items', 'items.otb')
        xml = os.path.join(data, 'items', 'items.xml')
        path = os.path.join(data, 'world', world_id + '.otbm')
        if not (os.path.isfile(otb) and os.path.isfile(path)):
            raise OSError('no items.otb or %s' % path)
        db = ItemDB(otb, xml if os.path.isfile(xml) else None)
        tele_ids = set()
        if os.path.isfile(xml):
            sys.path.insert(0, HERE)
            import items_xml
            tele_ids = set(items_xml.teleport_ids(xml))
        xml_down = xml_floor_down(xml) if os.path.isfile(xml) else set()
        m = otbm.load_otbm(path)
        t = m.tiles
        n = len(t['x'])
        items = m.items.astype(np.int64)
        fl = db.flags[items]
        block_item = ((fl & (FLAG_BLOCK_SOLID | FLAG_BLOCK_PATH)) > 0).astype(np.int64)
        tele_item = ((db.group[items] == GROUP_TELEPORT) | np.isin(items, np.fromiter(tele_ids or {0}, np.int64))).astype(np.int64)
        from itemdb import C
        down_ids = np.zeros(65536, bool)
        if xml_down:
            down_ids[np.fromiter(xml_down, np.int64)] = True
        # down: the otb flag, or items.xml floorchange "down" (the campaign caves' large hole 8972 has only the latter)
        down_item = (((fl & FLAG_FLOOR_DOWN) > 0) | down_ids[items]).astype(np.int64)
        change_item = ((down_item > 0) | db.floorchange[items] | (db.cls[items] == C['floorchg'])).astype(np.int64)
        cnt = t['cnt'].astype(np.int64)
        off = t['off'].astype(np.int64)
        has = cnt > 0
        idx = np.flatnonzero(has)

        def any_of(arr):
            """per tile: does any item of its stack have the property"""
            out = np.zeros(n, bool)
            if len(idx):
                csum = np.concatenate([[0], np.cumsum(arr)])
                out[idx] = (csum[off[idx] + cnt[idx]] - csum[off[idx]]) > 0
            return out

        ground_ok = np.zeros(n, bool)
        ground_ok[idx] = db.group[items[off[idx]]] == GROUP_GROUND
        blocked = any_of(block_item)
        tele = any_of(tele_item)
        change = any_of(change_item)
        down = any_of(down_item)
        house = t['house'] > 0
        walk = ground_ok & ~blocked & ~tele & ~change & ~house
        # a closed door (O988: the temple doors of the campaign cities are closed doors; the engine's path search and `path toward`
        # never lead through one, a person opens it): passable on a route, the bot uses it there. A locked door or a house door is not
        lockword = np.array(['lock' in (nm or '').lower() or 'key' in (nm or '').lower() for nm in db.name], bool)
        door_item = ((db.cls[items] == C['door']) & ((fl & FLAG_BLOCK_SOLID) > 0) & ~lockword[items]).astype(np.int64)
        door_t = any_of(door_item) & ground_ok & ~tele & ~change & ~house
        other_block = any_of(block_item * (1 - door_item))
        door_t &= ~other_block
        xs, ys, zs = t['x'].astype(np.int64), t['y'].astype(np.int64), t['z'].astype(np.int64)
        grids = {}
        for z in np.unique(zs):
            sel = zs == z
            x0, x1, y0, y1 = int(xs[sel].min()), int(xs[sel].max()), int(ys[sel].min()), int(ys[sel].max())
            w = x1 - x0 + 1
            g = np.zeros((y1 - y0 + 1) * w, np.uint8)
            ws = sel & walk
            g[(ys[ws] - y0) * w + (xs[ws] - x0)] = 1
            grids[int(z)] = (x0, y0, w, y1 - y0 + 1, g.tobytes())

        def walkable(p, grids=grids):
            gr = grids.get(p[2])
            if gr is None:
                return False
            x0, y0, w, h, g = gr
            x, y = p[0] - x0, p[1] - y0
            return 0 <= x < w and 0 <= y < h and g[y * w + x] == 1

        cs = np.flatnonzero(change & ground_ok)
        changes = [((int(xs[i]), int(ys[i]), int(zs[i])), 'down' if down[i] else 'up') for i in cs]
        doors = {}
        for i in np.flatnonzero(door_t):
            st = [int(v) for v in m.stack(int(i))]
            k = next(j for j, v in enumerate(st) if door_item[int(off[i]) + j])
            # the client's stack position: the ground, the always-on-top items, then the others (the door alone on its ground: 1)
            sp = 1 + sum(1 for v in st[1:] if int(db.order[v]) > 0) if int(db.order[st[k]]) == 0 else 1 + sum(
                1 for v in st[1:k] if int(db.order[v]) > 0)
            doors[(int(xs[i]), int(ys[i]), int(zs[i]))] = (int(db.cid[st[k]]), sp)
        return cls(walkable, _jumps(walkable, changes), doors)

    def route(self, start, goal, near=1):
        """A* from start (a walkable tile, or one beside the walkable tiles: the bot may stand on a floor change) to a walkable
        tile on goal's floor within max(near, 1) of goal (the goal itself when it is walkable and near is 0); -> the tiles in
        order, or None"""
        start, goal = tuple(start), tuple(goal)
        reach = max(1, near)

        def done(p):
            return p[2] == goal[2] and cheb(p, goal) <= reach

        sources = [start] if self.walkable(start) else [(start[0] + dx, start[1] + dy, start[2]) for dx, dy in D8
                                                        if self.walkable((start[0] + dx, start[1] + dy, start[2]))]
        if not sources:
            return None
        came = {}
        g = {}
        heap = []
        for s in sources:
            g[s] = 0 if s == start else 1
            came[s] = None
            heapq.heappush(heap, (g[s] + _h(s, goal), g[s], s))
        nodes = 0
        while heap:
            _f, d, p = heapq.heappop(heap)
            if d > g.get(p, 1 << 60):
                continue
            if done(p):
                self.nodes = nodes
                out = [p]
                while came[out[-1]] is not None:
                    out.append(came[out[-1]])
                out.reverse()
                return out
            nodes += 1
            if nodes > MAX_NODES:
                break
            x, y, z = p
            nxt = [(x + dx, y + dy, z) for dx, dy in D8]
            nxt = [q for q in nxt if self.walkable(q) or q in self.doors]
            nxt += self.jumps.get(p, ())
            for q in nxt:
                nd = d + 1
                if nd < g.get(q, 1 << 60):
                    g[q] = nd
                    came[q] = p
                    heapq.heappush(heap, (nd + _h(q, goal), nd, q))
        self.nodes = nodes
        return None


def _h(p, goal):
    return cheb(p, goal) + 10 * abs(p[2] - goal[2])


def _jumps(walkable, changes):
    """{walkable tile beside a floor change: [landings]}"""
    out = {}
    for (x, y, z), how in changes:
        zz = z + 1 if how == 'down' else z - 1
        land = [(x + dx, y + dy, zz) for dx, dy in ((0, 0),) + D8 if walkable((x + dx, y + dy, zz))]
        if not land:
            continue
        for dx, dy in D8:
            b = (x + dx, y + dy, z)
            if walkable(b):
                lst = out.setdefault(b, [])
                lst.extend(q for q in land if q not in lst)
    return out


def waypoints(path, leg=LEG, doors=()):
    """the tiles of `path` a bot walks to in turn: every `leg` tiles on a floor, the tile before a floor change and the first
    after it, the tile before a door and the door, and the last tile"""
    if not path:
        return []
    out = []
    since = 0
    for i in range(1, len(path)):
        a, b = path[i - 1], path[i]
        since += 1
        if a[2] != b[2] or b in doors:
            if not out or out[-1] != a:
                out.append(a)
            out.append(b)
            since = 0
        elif since >= leg:
            out.append(b)
            since = 0
    if not out or out[-1] != path[-1]:
        out.append(path[-1])
    return out
