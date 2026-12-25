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
  engine_path(walkable, start, goal, max_target, search) -> the steps the engine's own search (Map::getPathMatching) finds
                                       from start to within max_target of goal, or None: the same node limits (O991)
  legs(path, walkable, doors)       -> the waypoints of `path` with every leg one the engine's search finds (O991)

Legs the engine finds (O991): the live run 48937350021 planned 14069 routes and walked them, yet 90 of 143 targets failed
with "no path" in 3 to 24 s. The engine's search stops after 100 closed nodes when it is given no search distance
(`while (fpp.maxSearchDist != 0 || closedNodes < 100)`), and the helper's getPathTo passed 0: on open ground the cost of a
straight step is 10 and of a diagonal 25, so the search closes every tile within a Manhattan distance of the goal before it,
2 d^2 tiles, and a waypoint 10 tiles away (181 tiles) was never reached. The helper passes a search distance now
(tester_helper_core.lua H.searchDist, the nodes limit is then 512 made), and the legs are cut where this module's copy of the
engine search finds each one (ENGINE_SEARCH mirrors H.searchDist).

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
ENGINE_NODES = 512     # the engine's AStarNodes MAX_NODES (map.h): nodes made in one search
ENGINE_CLOSED = 100    # closed nodes after which a search with no search distance gives up (map.cpp getPathMatching)
ENGINE_SEARCH = (8, 12)  # the helper's search distance: max(the leg's distance + 8, 12) (tester_helper_core.lua H.searchDist)
LEG_NODES = 400        # O1011: a leg of `legs` must be found within this many nodes, a margin under the engine's ENGINE_NODES (live run
                       # 49163868206: the leg 42012,40867 -> 42020,40858 needed all 512 nodes here and the engine gave up there, twice)
MAX_NODES = 600000     # A* nodes before a route gives up (a whole continent is about 400000 walkable tiles)
D8 = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
FLAG_BLOCK_SOLID, FLAG_BLOCK_PATH, FLAG_FLOOR_DOWN = 1, 4, 1 << 8
GROUP_GROUND, GROUP_TELEPORT = 1, 7
LADDER_IDS = (1386, 3678, 5543, 8599, 10035, 13010, 22845, 22846)   # H.FLOOR.ladder (use -> up)
GRATE_IDS = (430, 8580)                                             # H.FLOOR.grate (use -> down)
SQUEEZE_PENALTY = 40   # extra A* cost for a diagonal squeeze between two blocked cardinal tiles


def floor_change_kind(sid, flags, xml_floorchange, xml_down):
    """'down', 'up', or None for item id `sid` matching TFS floor changes (never ItemDB name guesses like lava hole 389/8575)."""
    if (flags & FLAG_FLOOR_DOWN) or sid in xml_down or sid in GRATE_IDS:
        return 'down'
    if xml_floorchange or sid in LADDER_IDS:
        return 'up'
    return None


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
        self.density = {}

    def prefer_quiet_roads(self, spawns):
        """Story only. Static spawn locations, never the live locations of monsters.
        Use sparse rows of bytes rather than a dictionary entry for every tile."""
        rows = {}
        for x, y, z in spawns:
            for j in range(y - 5, y + 6):
                for i in range(x - 5, x + 6):
                    key = (i // 256, j, z)
                    if key not in rows:
                        rows[key] = bytearray(256)
                    row = rows[key]
                    row[i % 256] = min(4, row[i % 256] + 1)
        self.density = rows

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
        from itemdb import C, ItemDB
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
        down_ids = np.zeros(65536, bool)
        if xml_down:
            down_ids[np.fromiter(xml_down, np.int64)] = True
        for sid in GRATE_IDS:
            down_ids[sid] = True
        up_ids = np.zeros(65536, bool)
        for sid in LADDER_IDS:
            up_ids[sid] = True
        # down: otb FLAG_FLOOR_DOWN, items.xml floorchange "down" (e.g. hole 8972), or sewer grates
        down_item = (((fl & FLAG_FLOOR_DOWN) > 0) | down_ids[items]).astype(np.int64)
        # up: items.xml floorchange (non-down) or action ladders; never ItemDB name regex (e.g. solid lava hole 389/8575)
        change_item = ((down_item > 0) | db.floorchange[items] | up_ids[items]).astype(np.int64)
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

    def route(self, start, goal, near=1, avoid=None):
        """A* from start (a walkable tile, or one beside the walkable tiles: the bot may stand on a floor change) to a walkable
        tile on goal's floor within max(near, 1) of goal (the goal itself when it is walkable and near is 0); -> the tiles in
        order, or None. O1007: `avoid`, tiles the walk found taken in game (a creature, an NPC, an item the map file does not
        hold) are not walked"""
        start, goal = tuple(start), tuple(goal)
        reach = max(1, near)
        avoid = set(avoid or ())
        # Keep short approaches and patrols direct. On longer journeys
        # prefer a detour over pulling several groups. No tile is banned.
        density = self.density if cheb(start, goal) >= 10 * LEG else None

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
            nxt = [q for q in nxt if (self.walkable(q) or q in self.doors) and q not in avoid]
            nxt += self.jumps.get(p, ())
            for q in nxt:
                nd = d + 1
                if q[2] == z and q[0] != x and q[1] != y:
                    c1, c2 = (q[0], y, z), (x, q[1], z)
                    if not (self.walkable(c1) or c1 in self.doors) and not (self.walkable(c2) or c2 in self.doors):
                        nd += SQUEEZE_PENALTY
                if density:
                    row = density.get((q[0] // 256, q[1], q[2]))
                    if row:
                        # Allow a step of detour per nearby spawn (capped at four).
                        # A shorter road through a camp can cost the whole mana reserve.
                        nd += row[q[0] % 256]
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


def search_dist(a, b):
    """the search distance the helper gives getPathTo for a walk from a to b (H.searchDist of tester_helper_core.lua)"""
    return max(cheb(a, b) + ENGINE_SEARCH[0], ENGINE_SEARCH[1])


# the engine's neighbour order: from the start all eight, else five by the step from the parent (map.cpp dirNeighbors)
_ALL = ((-1, 0), (0, 1), (1, 0), (0, -1), (-1, -1), (1, -1), (1, 1), (-1, 1))
_DIRN = {0: ((-1, 0), (0, 1), (1, 0), (1, 1), (-1, 1)), 1: ((-1, 0), (0, 1), (0, -1), (-1, -1), (-1, 1)),
         2: ((-1, 0), (1, 0), (0, -1), (-1, -1), (1, -1)), 3: ((0, 1), (1, 0), (0, -1), (1, -1), (1, 1)),
         4: ((1, 0), (0, -1), (-1, -1), (1, -1), (1, 1)), 5: ((-1, 0), (0, -1), (-1, -1), (1, -1), (-1, 1)),
         6: ((0, 1), (1, 0), (1, -1), (1, 1), (-1, 1)), 7: ((-1, 0), (0, 1), (-1, -1), (1, 1), (-1, 1))}


def _dir_of(ox, oy):
    """the engine's DIRECTION_* of the offset parent - node (N 0, E 1, S 2, W 3, SW 4, SE 5, NW 6, NE 7)"""
    if oy == 0:
        return 3 if ox == -1 else 1
    if ox == 0:
        return 0 if oy == -1 else 2
    if oy == -1:
        return 6 if ox == -1 else 7
    return 4 if ox == -1 else 5


def engine_path(walkable, start, goal, max_target=1, search=0, min_target=0, nodes_max=ENGINE_NODES):
    """Map::getPathMatching of the engine for a player with fullPathSearch (clear sight taken as given): Dijkstra by f (10 a
    straight step, 25 a diagonal; creatures and fields left out), the lowest f and then the oldest node first, ENGINE_NODES
    nodes made at most (`nodes_max`), and with search 0 no more than ENGINE_CLOSED closed nodes. -> [(x, y, z) ...] from start
    (excluded) to the end tile, [] when start is already in range, None when the engine finds nothing"""
    sx, sy, z = start
    gx, gy = goal[0], goal[1]
    if goal[2] != z:
        return None

    def match(x, y):
        if abs(x - gx) > max_target or abs(y - gy) > max_target:
            return False
        d = max(abs(x - gx), abs(y - gy))
        return min_target <= d <= max_target
    nodes = [[sx, sy, 0, -1, True]]   # x, y, f, parent, open
    table = {(sx, sy): 0}
    closed = 0
    found = None
    heap = [(0, 0)]
    while search != 0 or closed < ENGINE_CLOSED:
        n = None
        while heap:
            f, i = heapq.heappop(heap)
            if nodes[i][4] and nodes[i][2] == f:
                n = i
                break
        if n is None:
            if found is not None:
                break
            return None
        x, y, f, par, _o = nodes[n]
        if match(x, y):
            found = n
            break
        if par < 0:
            nb = _ALL
        else:
            nb = _DIRN[_dir_of(nodes[par][0] - x, nodes[par][1] - y)]
        stop = False
        for dx, dy in nb:
            px, py = x + dx, y + dy
            if search and (abs(px - sx) > search or abs(py - sy) > search):
                continue
            j = table.get((px, py))
            if j is None and not walkable((px, py, z)):
                continue
            nf = f + (25 if dx and dy else 10)
            if j is not None:
                if nodes[j][2] <= nf:
                    continue
                nodes[j][2], nodes[j][3] = nf, n
                if not nodes[j][4]:
                    nodes[j][4] = True
                    closed -= 1
                heapq.heappush(heap, (nf, j))
            else:
                if len(nodes) >= nodes_max:
                    stop = True
                    break
                table[(px, py)] = len(nodes)
                nodes.append([px, py, nf, n, True])
                heapq.heappush(heap, (nf, len(nodes) - 1))
        if stop:
            if found is not None:
                break
            return None
        nodes[n][4] = False
        closed += 1
    if found is None:
        return None
    out = []
    i = found
    while nodes[i][3] >= 0:
        out.append((nodes[i][0], nodes[i][1], z))
        i = nodes[i][3]
    out.reverse()
    return out


def legs(path, walkable, doors=(), leg=LEG, avoid=()):
    """the waypoints of `path` (as waypoints()) with each leg on a floor one the engine's search finds from the waypoint
    before it, by the helper's search distance: the farthest tile of the path within `leg` that engine_path reaches (to within
    one tile, as `path toward` asks), else a nearer one; a step of one tile always goes. O1007: `avoid`, tiles found taken in
    game: the engine's search leaves creatures out, so a leg whose engine path crosses one is cut shorter. O1011: found within LEG_NODES
    nodes, not the engine's last one (a leg at the limit failed live where the search here just found it)"""
    avoid = set(avoid or ())

    def finds(a, b):
        p = engine_path(walkable, a, b, 1, search_dist(a, b), nodes_max=LEG_NODES)
        return p is not None and not (avoid and any(t in avoid for t in p))
    if not path:
        return []
    out = []
    i, n = 0, len(path)
    while i < n - 1:
        a, b = path[i], path[i + 1]
        if b[2] != a[2] or b in doors:
            if not out or out[-1] != a:
                out.append(a)
            out.append(b)
            i += 1
            continue
        j = i + 1
        while j < n - 1 and j - i < leg and path[j + 1][2] == a[2] and path[j + 1] not in doors:
            j += 1
        while j > i + 1 and not finds(a, path[j]):
            j -= 1
        out.append(path[j])
        i = j
    if not out or out[-1] != path[-1]:
        out.append(path[-1])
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
