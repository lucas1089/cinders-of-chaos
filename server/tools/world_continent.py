#!/usr/bin/env python3
"""One continuous landmass per continent for the campaign world (O972; server/README.md "Continuous campaign world (O972)").

world_campaign.build_campaign calls the parts here in turn. The old campaign (O962) laid each zone as a box in snake
rows, the gap between them coast and sea, joined by link caves under the ground and a portal between continents. Here:

  layout     the cities and zones of every continent grow as a chain from the first city: an item hangs off the one
             before it (a branch off an earlier one of its act by the profile's share of hunts with three neighbours or
             more), the gap between two areas of one act OPEN_GAP, between two acts ACT_SEP (room for the ridge);
             the continents follow on, joined by a link area (a great stair up, a descent down, a pass on one floor)
             that stands in the grids of both
  land       per continent (a grid on its surface floor): every tile within a noisy reach of an area is open land, the
             ground of the nearest outdoor area, groves of the theme's blockers, walkable sprinkles; each land tile
             takes the act of its nearest area; where two acts' lands meet a ridge (mountain on Terra, the void on the
             Sky, lava in Hell) parts them; past the land the coast (water, lava, the void)
  openings   every area opens onto its act's land on its surface floor by OPENINGS tiles wide ways cut through its rim
             (a dungeon: a hole on the land, a cave one floor down, a ladder up inside it)
  gates      between two acts one passage crosses the ridge: three tiles wide, one at the gate tile (a seal of the gate
             block 47110-47129 that campaign.lua opens when the act before is done) between two pillars
  roads      a road joins the openings and the gate ends of every act (the shortest tree), side paths branch off into
             the land and end there (wrong turns)
  spawns     the land is hunting land: packs of the nearest zone's monsters at LAND_DENSITY a 100 walkable tiles, off the
             roads, the protection zones and the gates
  copies     an instance is the whole act region (its zones, land, ridge, coast) moved by one offset; the cities, the
             districts and the link areas inside it become plain land in the copy, the gate passage ridge again

Needs numpy. The profile (areaplan/world_profiles/continent.json, learned from the old base map by world_learn.py, O854)
gives the branch share, the openings a hunt has, the open corridor width and the hunt density.
"""
import heapq
import math
import os
import random

import area_plan_compile as PC
import area_plan_core as C
import world_gen as WG

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(HERE, 'areaplan', 'world_profiles', 'continent.json')

OPEN_GAP = (8, 16)          # land between two neighbouring areas of one act
MIN_SAME = 6                # at least this between any two areas of one act
ACT_SEP = 14                # at least this between areas of two acts (both lands meet: the ridge between them)
OPEN_REACH = (14, 30)       # land this far round an area, the edge wandering by two noises (O972: 18-30)
CLOSE = 30                  # and every gap between two areas of a grid narrower than twice this filled (a closing)
COAST_WATER = 4             # then this band of water / lava (the void on the Sky)
RIDGE = 2                   # a land tile within this of another act's land is ridge (both sides: about 5 tiles)
MARGIN = OPEN_REACH[1] + COAST_WATER + 4
CONT_SEP = 2 * (OPEN_REACH[1] + COAST_WATER) + 10   # two continents' areas (not the shared link area) this far apart
LINK_SIZE = (60, 52)        # a link area between two continents (the great stair, the descent, a pass)
LINK_FLOOR = (34, 26)       # its room on each floor
COPY_GAP = 24
LAND_DENSITY = 1.8          # monsters a 100 walkable land tiles (the profile: half a hunt's median)
LAND_PACK = 2
LAND_SPAWN_GAP = 7
PZ_KEEP = 12                # no land spawn this near a protection zone tile
ROAD_KEEP = 2               # nor this near a road or a gate passage
GROVES = 0.62               # noise over this: a grove of the theme's blockers
SPRINKLE = 0.05             # share of open land with a walkable sprinkle
SIDE_PATHS = (12, 36)       # length of a side path off a road (it ends in the land)
LAND_KIT = {
    'earth': (('boulders', 'bushes', 'thorn_bushes', 'dead_trees', 'ferns'), ('grass_tufts', 'flowers', 'pebbles')),
    'sky': (('broken_pillars', 'stone_pillars', 'rubble', 'jagged_white'), ('debris_grey', 'cracks', 'pebbles')),
    'hell': (('rock_spikes', 'red_stalagmites', 'ruddy_rocks', 'sulphur_stones', 'bone_heap'),
             ('ashes', 'debris_red', 'sulphur_small', 'small_bones')),
}
STAIR_LIKE = {1514, 3766, 3792}   # pillar pieces drawn as a diagonal flight: they read as stairs in a grove (O974)
GATE_POSTS = {'earth': 'limestone_pillar', 'sky': 'marble_pillar', 'hell': 'skull_pillar'}   # O974: standing
GATE_ARCH = {'earth': (('PAIR_PACK_DECOR2', 50922),), 'sky': (('PAIR_PACK_DECOR2', 50922),),
             'hell': (('PAIR_LIBRARY_REALMS', 49490),)}   # O974: the ruined stone arch, the hell gate (3 x 2 pieces)
GATE_CLEAR = 4              # no grove tree this near either end of a gate passage (O974)
GATE_SIGN = 1438            # a street sign before every passage gate: campaign.lua writes the act it waits for on it
GATE_SEAL = 1387            # magic forcefield, no destination: the gate block action id rides on it (campaign.lua)
D4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
D8 = C.D8


# ================================================================================================= profile
def load_profile(path=PROFILE):
    import json
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _hist_median(h):
    """the bucket where the shares pass one half: '3' -> 3, '5+' -> 5"""
    acc = 0.0
    for k in sorted(h, key=lambda s: float(s.rstrip('+').split('-')[0])):
        acc += h[k]
        if acc >= 0.5:
            return float(k.rstrip('+').split('-')[0])
    return None


def continent_knobs(profile):
    """the numbers the continuous layout takes from a learned world profile (statistics only); defaults without one"""
    k = dict(branch=0.35, openings=3, path_width=5, land_density=LAND_DENSITY, teleport_share=0.0, source=None)
    if not profile:
        return k
    hunts = profile.get('hunts') or {}
    deg = hunts.get('graph_degree') or {}
    if deg:
        k['branch'] = round(sum(v for b, v in deg.items() if float(b.rstrip('+')) >= 3), 3)
    ent = (hunts.get('entrances') or {}).get('walk') or {}
    m = _hist_median(ent) if ent else None
    if m:
        k['openings'] = int(max(1, min(4, m)))
    cw = hunts.get('corridor_width') or {}
    if cw:
        wide = sum(v for b, v in cw.items() if float(b.rstrip('+')) >= 5)
        k['path_width'] = 5 if wide >= 0.5 else 4 if wide >= 0.3 else 3
    mp = (hunts.get('monsters_per100') or {}).get('median')
    if isinstance(mp, (int, float)) and mp > 0:
        k['land_density'] = round(max(1.0, min(2.5, mp / 2.0)), 2)
    links = (profile.get('links') or {}).get('count') or {}
    if links:
        k['teleport_share'] = round(links.get('teleport', 0) / float(max(1, sum(links.values()))), 4)
    k['source'] = (profile.get('source') or {}).get('name')
    return k


# ================================================================================================= layout
def items_of(cont, districts_of):
    """[(key, (w, h), act id, kind)] of one continent in play order: per act its city and districts, then its zones"""
    out = []
    for act in cont['acts']:
        c = act.get('city')
        if c:
            out.append((c['id'], tuple(c['size']), act['id'], 'city'))
            for k, _n in enumerate(districts_of(c)):
                out.append(('%s_d%d' % (c['id'], k + 1), None, act['id'], 'district'))
        for z in act['zones']:
            out.append((z['id'], tuple(z['size']), act['id'], 'zone'))
    return out


def sep(a, b):
    """the gap between two boxes (negative when they overlap)"""
    return max(b[0] - a[2], a[0] - b[2], b[1] - a[3], a[1] - b[3]) - 1


def link_floors(z_from, z_to):
    """(origin z, floors) of a link area from one continent's surface floor to the next one's"""
    return min(z_from, z_to), abs(z_from - z_to) + 1


def grow_layout(spec, districts_of, district_size, knobs):
    """-> dict(boxes, meta, anchor, order, conts, act_order): every box in world tiles"""
    camp = spec['campaign']
    rng = random.Random(WG.sub_seed(spec.get('_seed', spec.get('seed', 1)), 'continuous-layout'))
    boxes, meta, anchor, order = {}, {}, {}, []
    act_order = [a['id'] for c in camp['continents'] for a in c['acts']]
    act_cont = {a['id']: ci for ci, c in enumerate(camp['continents']) for a in c['acts']}

    def need(k, key_new, m_new):
        """the gap box k must keep to a new box"""
        mk = meta[k]
        shared = set(mk['grids']) & set(m_new['grids'])
        if not shared:
            return CONT_SEP
        if mk['act'] == m_new['act']:
            return MIN_SAME
        return ACT_SEP

    def fits(box, key_new, m_new):
        return all(sep(box, boxes[k]) >= need(k, key_new, m_new) for k in order)

    def place(akey, w, h, angle, gap, key_new, m_new):
        a = boxes[akey]
        cx, cy = (a[0] + a[2]) / 2.0, (a[1] + a[3]) / 2.0
        offs = [0.0]
        for s in range(1, 10):
            offs += [0.35 * s, -0.35 * s]
        for o in offs:
            th = angle + o
            ux, uy = math.cos(th), math.sin(th)
            t = 0.0
            while t < 2000:
                bx, by = int(round(cx + ux * t - w / 2.0)), int(round(cy + uy * t - h / 2.0))
                box = (bx, by, bx + w - 1, by + h - 1)
                if sep(a, box) >= gap:
                    break
                t += 1.0
            if fits(box, key_new, m_new):
                return box
        return None

    heading = 0.0
    prev_last = None    # the last zone of the act before (the gate stands between it and the next act)
    for ci, cont in enumerate(camp['continents']):
        z0 = cont.get('z', 7)
        items = items_of(cont, districts_of)
        start_key = None
        if ci:
            lk = 'link_%s' % cont['id']
            pz_, pzf = camp['continents'][ci - 1].get('z', 7), z0
            m_new = dict(cont=ci, act=cont['acts'][0]['id'], kind='link', grids=[ci - 1, ci], z_from=pz_, z_to=pzf)
            meta[lk] = m_new
            box = place(prev_last, LINK_SIZE[0], LINK_SIZE[1], heading + rng.gauss(0, 0.3), ACT_SEP + rng.randint(0, 4),
                        lk, m_new)
            if box is None:
                raise WG.WorldError('continuous layout: no room for the link area %s' % lk)
            boxes[lk] = box
            anchor[lk] = prev_last
            order.append(lk)
            start_key = lk
        act_keys = {}
        for key, size, act_id, kind in items:
            if size is None:
                size = (district_size, district_size)
            w, h = size
            m_new = dict(cont=ci, act=act_id, kind=kind, grids=[ci])
            meta[key] = m_new
            mine = act_keys.setdefault(act_id, [])
            if not order:
                boxes[key] = (0, 0, w - 1, h - 1)
                anchor[key] = None
                order.append(key)
                mine.append(key)
                continue
            if kind == 'district':
                cands = [mine[0]]
                angle, gap = rng.uniform(0, 2 * math.pi), rng.randint(MIN_SAME, MIN_SAME + 4)
            elif not mine:
                cands = [start_key] if (start_key and not act_keys.get('_started')) else [prev_last]
                act_keys['_started'] = True
                angle, gap = heading + rng.gauss(0, 0.5), (MIN_SAME + rng.randint(0, 4)) if cands[0] == start_key \
                    else ACT_SEP + rng.randint(0, 5)
                if cands[0] == start_key:
                    gap = rng.randint(*OPEN_GAP)
            else:
                body = [k for k in mine if meta[k]['kind'] != 'district']
                if rng.random() < knobs['branch'] and len(body) > 1:
                    first = body[rng.randrange(len(body) - 1)]
                else:
                    first = body[-1]
                cands = [first] + [k for k in reversed(body) if k != first]
                cx = sum((boxes[k][0] + boxes[k][2]) / 2.0 for k in body) / len(body)
                cy = sum((boxes[k][1] + boxes[k][3]) / 2.0 for k in body) / len(body)
                b0 = boxes[first]
                away = math.atan2((b0[1] + b0[3]) / 2.0 - cy, (b0[0] + b0[2]) / 2.0 - cx) if len(body) > 1 else heading
                angle = (0.55 * heading + 0.45 * away) + rng.gauss(0, 0.6)
                gap = rng.randint(*OPEN_GAP)
            box = None
            for akey in cands:
                box = place(akey, w, h, angle, gap, key, m_new)
                if box:
                    anchor[key] = akey
                    break
            if box is None:
                raise WG.WorldError('continuous layout: no room for %s' % key)
            boxes[key] = box
            order.append(key)
            mine.append(key)
            if kind == 'zone':
                prev_last = key
        heading += rng.gauss(0, 0.25)
    # shift: every box at least MARGIN inside the origin
    ox, oy = spec.get('origin', [40000, 40000])
    mx = min(b[0] for b in boxes.values())
    my = min(b[1] for b in boxes.values())
    dx, dy = ox + MARGIN - mx, oy + MARGIN - my
    boxes = {k: (b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy) for k, b in boxes.items()}
    conts = []
    for ci, cont in enumerate(camp['continents']):
        mine = [k for k in order if ci in meta[k]['grids']]
        bs = [boxes[k] for k in mine]
        rect = (min(b[0] for b in bs) - MARGIN, min(b[1] for b in bs) - MARGIN, max(b[2] for b in bs) + MARGIN,
                max(b[3] for b in bs) + MARGIN)
        conts.append(dict(id=cont['id'], z=cont.get('z', 7), rect=rect, keys=mine))
    return dict(boxes=boxes, meta=meta, anchor=anchor, order=order, conts=conts, act_order=act_order, act_cont=act_cont)


def act_region_box(lay, act_id):
    """the box of one act's region on its home grid: its boxes there with the land and coast round them"""
    ci = lay['act_cont'][act_id]
    bs = [lay['boxes'][k] for k in lay['order'] if lay['meta'][k]['act'] == act_id and ci in lay['meta'][k]['grids']]
    return (min(b[0] for b in bs) - MARGIN, min(b[1] for b in bs) - MARGIN, max(b[2] for b in bs) + MARGIN,
            max(b[3] for b in bs) + MARGIN)


def copy_blocks(lay, copies_of):
    """the instances of each act stacked south of everything that shares their columns: {(act, i): (dx, dy, block)}"""
    occupied = [c['rect'] for c in lay['conts']]
    out = {}
    for act_id in lay['act_order']:
        n = copies_of(act_id)
        if n <= 1:
            continue
        r = act_region_box(lay, act_id)
        w, h = r[2] - r[0] + 1, r[3] - r[1] + 1
        for i in range(1, n):
            x = r[0]
            y = max(o[3] for o in occupied if o[0] <= x + w - 1 and x <= o[2]) + 1 + COPY_GAP
            block = (x, y, x + w - 1, y + h - 1)
            out[(act_id, i)] = (x - r[0], y - r[1], block)
            occupied.append(block)
    return out


# ================================================================================================= noise
def noise_field(seed, xs, ys, scale=1.0):
    """smooth noise in about -1..1 over the grid of xs (columns) and ys (rows), numpy"""
    import numpy as np
    r = random.Random(seed)
    X, Y = np.meshgrid(xs.astype(np.float64), ys.astype(np.float64))
    out = np.zeros(X.shape)
    for k in range(5):
        f = (0.02 + r.random() * 0.05) * scale * (1.6 ** k)
        a = r.random() * 6.283
        ux, uy = math.cos(a), math.sin(a)
        out += math.pow(0.6, k) * np.sin((X * ux + Y * uy) * f + r.random() * 6.283)
    return out / 1.9


def edt(mask, cap):
    """the Euclidean distance of every cell to the nearest True cell of mask, exact up to cap (cap + 1 past it), numpy:
    a column pass then a row pass over the squared column distances (O974: a square dilation made boxy land)"""
    import numpy as np
    big = cap + 1
    g = np.where(mask, 0, big).astype(np.int32)
    for d in range(1, cap + 1):
        g[d:, :] = np.minimum(g[d:, :], np.where(mask[:-d, :], d, big))
        g[:-d, :] = np.minimum(g[:-d, :], np.where(mask[d:, :], d, big))
    g2 = g * g
    out = g2.copy()
    for d in range(1, cap + 1):
        out[:, d:] = np.minimum(out[:, d:], g2[:, :-d] + d * d)
        out[:, :-d] = np.minimum(out[:, :-d], g2[:, d:] + d * d)
    return np.sqrt(out)


def enclosed(free):
    """the cells of free that no 4-way walk over free cells joins to the grid's edge"""
    import numpy as np
    from collections import deque
    H, W = free.shape
    flat = free.ravel()
    seen = np.zeros(H * W, dtype=bool)
    q = deque()
    for idx in np.flatnonzero(flat).tolist():
        r, c = divmod(idx, W)
        if r == 0 or c == 0 or r == H - 1 or c == W - 1:
            seen[idx] = True
            q.append(idx)
    while q:
        i = q.popleft()
        r, c = divmod(i, W)
        for j, ok in ((i - W, r > 0), (i + W, r < H - 1), (i - 1, c > 0), (i + 1, c < W - 1)):
            if ok and flat[j] and not seen[j]:
                seen[j] = True
                q.append(j)
    return (flat & ~seen).reshape(H, W)


def disk(mask, r):
    """mask grown by a disk of radius r (round, not the square of dilate)"""
    if r <= 0:
        return mask.copy()
    return edt(mask, int(math.ceil(r))) <= r


def dilate(mask, r):
    out = mask.copy()
    for _ in range(r):
        n = out.copy()
        n[1:, :] |= out[:-1, :]
        n[:-1, :] |= out[1:, :]
        n[:, 1:] |= n[:, :-1].copy()
        n[:, :-1] |= n[:, 1:].copy()
        out = n
    return out


# ================================================================================================= land
class Grid(object):
    """one continent's surface floor: labels (act index per cell), distance to the nearest area, land and ridge masks"""

    def __init__(self, ci, z, rect):
        import numpy as np
        self.ci, self.z, self.rect = ci, z, rect
        self.x1, self.y1 = rect[0], rect[1]
        self.W, self.H = rect[2] - rect[0] + 1, rect[3] - rect[1] + 1
        self.lab = np.full((self.H, self.W), -1, dtype=np.int16)
        self.kind = np.zeros((self.H, self.W), dtype=np.int8)   # 0 none, 1 area, 2 land, 3 ridge, 4 coast, 5 passage

    def inside(self, x, y):
        return 0 <= x - self.x1 < self.W and 0 <= y - self.y1 < self.H

    def label_at(self, x, y):
        if not self.inside(x, y):
            return -1
        return int(self.lab[y - self.y1, x - self.x1])

    def kind_at(self, x, y):
        if not self.inside(x, y):
            return 0
        return int(self.kind[y - self.y1, x - self.x1])


def land_sources(areas, ai_list, z0, cfg):
    """per outdoor area: its box on z0 and the ground ids of its main walkable family (a city: its frame ground)"""
    fam_of = {}
    for name, d in cfg['families'].items():
        for row in d.get('grounds', []):
            if isinstance(row[0], int):
                fam_of.setdefault(row[0], name)
    out = []
    for ai in ai_list:
        a = areas[ai]
        res = a['res']
        keys = [k for k in res['walk'] if k[2] == z0 and k in res['tiles']]
        if not keys:
            continue
        xs, ys = [k[0] for k in keys], [k[1] for k in keys]
        if a['kind'] in ('city', 'district'):
            grounds = [res['manifest']['frame']['ground']]
        else:
            count = {}
            for k in keys:
                gid = res['tiles'][k]['ground']
                count[gid] = count.get(gid, 0) + 1
            main = max(count, key=lambda i: (count[i], -i))
            fam = fam_of.get(main)
            if fam is None or cfg['families'].get(fam, {}).get('walk') is False:
                continue
            grounds = sorted(i for i in count if fam_of.get(i) == fam) or [main]
        out.append((min(xs), min(ys), max(xs), max(ys), grounds))
    return out


HILL = (3, 9)               # a dungeon's hill: rock this far round its tiles, the reach wandering by noise (O974)
BRIDGE = (9, 15)            # land joins an area to the one it grew from: a band this wide (half width, by noise)


def bridges_of(lay, ci, act_index):
    """the bands of land of one grid: [(from xy, to xy, act index there, act index here)] along the layout's tree"""
    out = []
    for k in lay['order']:
        a = lay['anchor'].get(k)
        if not a or ci not in lay['meta'][k]['grids'] or ci not in lay['meta'][a]['grids']:
            continue
        b0, b1 = lay['boxes'][a], lay['boxes'][k]
        out.append(((b0[0] + b0[2]) / 2.0, (b0[1] + b0[3]) / 2.0, (b1[0] + b1[2]) / 2.0, (b1[1] + b1[3]) / 2.0,
                    act_index[lay['meta'][a]['act']], act_index[lay['meta'][k]['act']]))
    return out


def lay_land(grid, tiles, owner, walk, areas, grid_areas, act_index, theme, seed, cfg, land_ai, outdoor, bridges=(),
             soft=None, client_pair=None, no_grove=()):
    """the land, ridge and coast of one grid. grid_areas [(area index, act id)] of every area with tiles on grid.z;
    outdoor(area) tells which give their ground to the land; land_ai {act index: the area that owns its land tiles}.
    -> dict(land, ridge, coast)"""
    import numpy as np
    import area_plan_decor as D
    z0 = grid.z
    x1, y1, W, H = grid.x1, grid.y1, grid.W, grid.H
    soft = soft if soft is not None else set()   # the coast of a grid laid before on this floor: land may take it
    has = np.zeros((H, W), dtype=bool)
    for (x, y, z) in tiles:
        if z == z0 and 0 <= x - x1 < W and 0 <= y - y1 < H and (x, y, z) not in soft:
            has[y - y1, x - x1] = True
    lab = grid.lab
    for ai, act_id in grid_areas:
        res = areas[ai]['res']
        for (x, y, z) in list(res['tiles']) + list(res['frame']):
            if z == z0 and 0 <= x - x1 < W and 0 <= y - y1 < H:
                lab[y - y1, x - x1] = act_index[act_id]
    occ = lab >= 0
    grid.kind[occ] = 1
    cap = max(OPEN_REACH[1], CLOSE) + COAST_WATER + 1
    dist = np.where(occ, 0, cap + 1).astype(np.int16)
    cur = lab.copy()
    shifts = ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))
    for d in range(1, cap + 1):
        new = cur.copy()
        for dy, dx in shifts:
            sh = np.full_like(cur, -1)
            ys_ = slice(max(0, dy), H + min(0, dy))
            yd_ = slice(max(0, -dy), H + min(0, -dy))
            xs_ = slice(max(0, dx), W + min(0, dx))
            xd_ = slice(max(0, -dx), W + min(0, -dx))
            sh[ys_, xs_] = cur[yd_, xd_]
            m = (new < 0) & (sh >= 0)
            new[m] = sh[m]
        dist[(cur < 0) & (new >= 0)] = d
        cur = new
    # O974: the distance is Euclidean (the BFS steps above are a square metric: the land was a rounded box round the
    # boxes), and the shore wanders by two noises, a slow one and a quick one warping it into bays and capes
    dist = np.minimum(edt(occ, cap), cap + 1).astype(np.float64)
    xs, ys = np.arange(x1, x1 + W), np.arange(y1, y1 + H)
    nz = noise_field(WG.sub_seed(seed, 'land-reach-%d' % grid.ci), xs, ys)
    nq = noise_field(WG.sub_seed(seed, 'land-warp-%d' % grid.ci), xs, ys, 2.6)
    reach = OPEN_REACH[0] + (OPEN_REACH[1] - OPEN_REACH[0]) * np.clip(0.5 + nz * 0.6 + nq * 0.35, 0.0, 1.0)
    closed = ~disk(~(dist <= CLOSE), CLOSE)
    band = np.full((H, W), -1, dtype=np.int16)
    br = random.Random(WG.sub_seed(seed, 'bridges-%d' % grid.ci))
    for (ax, ay, bx, by, la, lb) in bridges:
        n = int(max(abs(bx - ax), abs(by - ay))) + 1
        ph, fr = br.random() * 6.283, 0.05 + br.random() * 0.06
        for i in range(n + 1):
            t = i / float(n)
            px, py = ax + (bx - ax) * t - x1, ay + (by - ay) * t - y1
            r = int(BRIDGE[0] + (BRIDGE[1] - BRIDGE[0]) * (0.5 + 0.5 * math.sin(i * fr + ph)))
            c0, c1 = int(px) - r, int(px) + r + 1
            r0, r1 = int(py) - r, int(py) + r + 1
            sub = band[max(0, r0):max(0, r1), max(0, c0):max(0, c1)]
            yy, xx = np.ogrid[max(0, r0):max(0, r1), max(0, c0):max(0, c1)]
            dsk = (yy - py) ** 2 + (xx - px) ** 2 <= r * r
            sub[dsk & (sub < 0)] = la if t < 0.5 else lb
    cur = np.where((cur < 0) & (band >= 0), band, cur)
    # an area that keeps its rock rim (a dungeon) lies under a hill: rock round its own tiles out to a wandering reach
    # (HILL), not its box (O974: the box read as a flat rock square)
    dmask = np.zeros((H, W), dtype=bool)
    for ai, _act_id in grid_areas:
        if not outdoor(areas[ai]) and areas[ai]['kind'] == 'zone':
            for (x, y, z) in list(areas[ai]['res']['tiles']) + list(areas[ai]['res']['frame']):
                if z == z0 and 0 <= x - x1 < W and 0 <= y - y1 < H:
                    dmask[y - y1, x - x1] = True
    if dmask.any():
        nh = noise_field(WG.sub_seed(seed, 'hill-%d' % grid.ci), xs, ys, 3.0)
        hr = HILL[0] + (HILL[1] - HILL[0]) * np.clip(0.5 + 0.7 * nh, 0.0, 1.0)
        inside = (edt(dmask, HILL[1]) <= hr) & ~has & ~occ
    else:
        inside = dmask
    land = (dist > 0) & ((dist <= reach) | closed | (band >= 0)) & ~has & ~inside
    # a pocket the land closes round (an opened rim or outline far from every tile left) is land too, never a hole
    land |= enclosed(~(land | occ | has | inside))
    coast = disk(land | occ, COAST_WATER) & ~land & ~occ & ~has & ~inside & (cur >= 0)
    # the ridge: land near the land (or an area) of another act
    labels = sorted(set(int(v) for v in np.unique(cur[land | occ]) if v >= 0))
    cover = np.zeros((H, W), dtype=np.int8)
    for L in labels:
        cover += dilate((cur == L) & (land | occ), RIDGE).astype(np.int8)
    # walkable ground of another continent on this floor (a grid laid before): a ridge keeps the two apart, so the
    # only way between them is the act gate
    foreign = np.zeros((H, W), dtype=bool)
    for k in walk:
        if k[2] == z0 and 0 <= k[0] - x1 < W and 0 <= k[1] - y1 < H and k in owner \
                and areas[owner[k]]['cont'] != grid.ci:
            foreign[k[1] - y1, k[0] - x1] = True
    ridge = (land & (cover >= 2)) | (inside & (cur >= 0)) | (land & dilate(foreign, RIDGE + 1))
    land &= ~ridge
    lab[:] = np.where(land | ridge | coast | occ, cur, -1)
    grid.kind[land] = 2
    grid.kind[ridge] = 3
    grid.kind[coast] = 4
    # grounds: the nearest outdoor area of the same act, else any, by box distance plus noise
    srcs_by = {}
    for ai, act_id in grid_areas:
        if outdoor(areas[ai]):
            for s in land_sources(areas, [ai], z0, cfg):
                srcs_by.setdefault(act_index[act_id], []).append(s)
    every = [s for v in srcs_by.values() for s in v]
    if not every:
        raise WG.WorldError('continent %d: no outdoor area gives the land its ground' % grid.ci)
    wv = noise_field(WG.sub_seed(seed, 'land-seam-%d' % grid.ci), xs, ys, 1.4) * 4.0
    X, Y = np.meshgrid(xs, ys)
    pick = {}
    for L in set(labels) | {-1}:
        srcs = srcs_by.get(L) or every
        best_d = np.full((H, W), 1e9)
        best_i = np.zeros((H, W), dtype=np.int16)
        for i, (bx1, by1, bx2, by2, _g) in enumerate(srcs):
            ddx = np.maximum(np.maximum(bx1 - X, 0), X - bx2)
            ddy = np.maximum(np.maximum(by1 - Y, 0), Y - by2)
            dd = np.sqrt(ddx * ddx + ddy * ddy) + wv
            m = dd < best_d
            best_d[m] = dd[m]
            best_i[m] = i
        pick[L] = (srcs, best_i)
    groups = D.kits()['groups']
    blk, spr = LAND_KIT.get(theme, LAND_KIT['earth'])
    blockers = [i for g in blk if g in groups for i in groups[g]['ids'] if i not in STAIR_LIKE]
    sprinkles = [i for g in spr if g in groups for i in groups[g]['ids']]
    gn = noise_field(WG.sub_seed(seed, 'land-groves-%d' % grid.ci), xs, ys, 2.2)
    fam = cfg['families']
    ridge_ground = {'earth': fam['mountain']['grounds'][0][0], 'hell': fam['lava']['grounds'][0][0]}.get(theme)
    sea = {'earth': ((cfg.get('water') or {}).get('families', {}).get('water_deep', {}).get('grounds', [[None]])[0][0]),
           'hell': fam['lava']['grounds'][0][0]}.get(theme)
    n_land = n_ridge = n_coast = 0
    blocked = set()
    yy, xx = np.nonzero(land)
    for r_, c_ in zip(yy.tolist(), xx.tolist()):
        x, y = c_ + x1, r_ + y1
        L = int(lab[r_, c_])
        srcs, bi = pick.get(L) or pick[-1]
        grounds = srcs[int(bi[r_, c_])][4]
        h = (x * 7919 + y * 104729) & 0xffff
        t = dict(ground=grounds[h % len(grounds)], items=[], flags=0)
        k = (x, y, z0)
        free = True
        if gn[r_, c_] > GROVES and dist[r_, c_] >= 2 and blockers and (h % 5) != 0 and k not in no_grove:
            t['items'].append((blockers[(h // 3) % len(blockers)], {}))
            free = False
            blocked.add((r_, c_))
        elif sprinkles and (h % 1000) < SPRINKLE * 1000:
            t['items'].append((sprinkles[(h // 7) % len(sprinkles)], {}))
        tiles[k] = t
        owner[k] = land_ai[L]
        soft.discard(k)
        if free:
            walk.add(k)
        n_land += 1
    join_groves(tiles, walk, land, lab, blocked, x1, y1, z0)
    grid.grove = {(c_ + x1, r_ + y1, z0) for r_, c_ in blocked}   # O974: a road may cut through a grove
    hill = inside & (cur >= 0)
    hill_ground = fam['mountain']['grounds'][0][0] if theme in ('earth', 'hell') else None
    if ridge_ground is not None:
        yy, xx = np.nonzero(ridge & ~hill)
        for r_, c_ in zip(yy.tolist(), xx.tolist()):
            k = (c_ + x1, r_ + y1, z0)
            tiles[k] = dict(ground=ridge_ground, items=[], flags=0)
            owner[k] = land_ai[int(lab[r_, c_])]
            soft.discard(k)
            n_ridge += 1
    n_hill = 0
    if hill_ground is not None:
        cells = {(int(c_) + x1, int(r_) + y1) for r_, c_ in zip(*np.nonzero(hill))}
        faces, ends = hill_faces(cells, client_pair)
        rocks = [i for g in ('boulders', 'ruddy_rocks' if theme == 'hell' else 'boulders') if g in groups
                 for i in groups[g]['ids']]
        for (x, y) in sorted(cells):
            k = (x, y, z0)
            items = []
            if (x, y) in faces:
                items.append((faces[(x, y)], {}))
            elif rocks and ((x * 7919 + y * 104729) >> 3) % 23 == 0:
                items.append((rocks[(x + y) % len(rocks)], {}))
            tiles[k] = dict(ground=hill_ground, items=items, flags=0)
            owner[k] = land_ai[int(lab[y - y1, x - x1])]
            soft.discard(k)
            n_hill += 1
        for (x, y), names in ends.items():
            t = tiles.get((x, y, z0))
            if t is not None and (x, y, z0) not in walk and (x, y) not in cells:
                t['items'] = t['items'] + [(i, {}) for i in names]
    grid.hill = hill
    if sea is not None:
        yy, xx = np.nonzero(coast)
        for r_, c_ in zip(yy.tolist(), xx.tolist()):
            k = (c_ + x1, r_ + y1, z0)
            tiles[k] = dict(ground=sea, items=[], flags=0)
            owner[k] = land_ai[int(lab[r_, c_])]
            soft.add(k)
            n_coast += 1
    grid.ridge_ground = ridge_ground
    return dict(land=n_land, ridge=n_ridge, coast=n_coast, hill=n_hill)


def hill_faces(cells, client_pair):
    """the cliff pieces of our own (O746, gen_cliff_art.py, stone) on a dungeon hill's south and east edges, where the
    client pair has them -> (faces {cell: id}, ends {cell next to the hill: [ids]}); none below client_pair.PAIR_CLIFF"""
    import area_plan_plateau as PL
    if not PL.art_on(None, client_pair):
        return {}, {}
    art = PL.cliff_art('stone')['face']
    f, e = PL.cliff_face_pieces(cells)
    return ({c: art[p] for c, p in f.items() if p in art},
            {c: [art[p] for p in ps if p in art] for c, ps in e.items()})


JOIN_MIN = 24               # a walkable land pocket of this many tiles or more is joined to its act's largest one


def join_groves(tiles, walk, land, lab, blocked, x1, y1, z0):
    """groves never cut an act's land in two: each walkable pocket of JOIN_MIN tiles or more is joined to the act's
    largest pocket by the shortest way over the act's land, the grove trees on it taken away -> trees taken"""
    from collections import deque
    import numpy as np
    H, W = land.shape
    N8 = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
    comp = {}
    sizes = []
    for r0, c0 in zip(*[a.tolist() for a in np.nonzero(land)]):
        if (r0, c0) in comp or (r0, c0) in blocked:
            continue
        i = len(sizes)
        comp[(r0, c0)] = i
        q, n = [(r0, c0)], 0
        while q:
            r, c = q.pop()
            n += 1
            for dr, dc in N8:
                rr, cc = r + dr, c + dc
                if 0 <= rr < H and 0 <= cc < W and land[rr, cc] and (rr, cc) not in comp and (rr, cc) not in blocked \
                        and lab[rr, cc] == lab[r0, c0]:
                    comp[(rr, cc)] = i
                    q.append((rr, cc))
        sizes.append((n, int(lab[r0, c0])))
    main = {}
    for i, (n, L) in enumerate(sizes):
        if L not in main or n > sizes[main[L]][0]:
            main[L] = i
    cells = {}
    for rc, i in comp.items():
        cells.setdefault(i, []).append(rc)
    taken = 0
    joined = {i: i == main[L] for i, (n, L) in enumerate(sizes)}
    for i in sorted(range(len(sizes)), key=lambda j: -sizes[j][0]):
        n, L = sizes[i]
        if joined[i] or n < JOIN_MIN:
            continue
        # breadth first from the pocket over the act's land to any joined pocket of the act
        prev = {rc: None for rc in cells[i]}
        dq = deque(cells[i])
        hit = None
        while dq and hit is None:
            r, c = dq.popleft()
            for dr, dc in N8:
                rr, cc = r + dr, c + dc
                if not (0 <= rr < H and 0 <= cc < W) or (rr, cc) in prev or not land[rr, cc] or lab[rr, cc] != L:
                    continue
                prev[(rr, cc)] = (r, c)
                j = comp.get((rr, cc))
                if j is not None and j != i and joined[j]:
                    hit = (rr, cc)
                    break
                dq.append((rr, cc))
        if hit is None:
            continue
        rc = prev[hit]
        while rc is not None:
            if rc in blocked:
                k = (rc[1] + x1, rc[0] + y1, z0)
                tiles[k]['items'] = []
                walk.add(k)
                blocked.discard(rc)
                taken += 1
            rc = prev[rc]
        joined[i] = True
    return taken


# ================================================================================================= open rims
RIM_KEEP = 0.15             # noise over this keeps a rim tile next to the walkable ground (rock outcrops, not a wall)


def open_rim(res, z0, seed, client_pair):
    """an outdoor area meets the land with open borders: its filler (the rock or thicket round its organic outline, the
    view frame) on the surface floor goes, the land takes its place; next to the walkable ground a ragged share stays
    (outcrops). The boss room keeps its rock, a lake or a plateau theirs. -> (removed tiles, walkable tiles beside them
    whose border pieces are laid again)"""
    if not WALL_IDS:
        WALL_IDS.update(_wall_ids(client_pair))
    walk = res['walk']
    fg = {}
    for k, t in res['frame'].items():
        if k[2] == z0:
            fg[t['ground']] = fg.get(t['ground'], 0) + 1
    if not fg:
        return set(), set()
    filler = {max(fg, key=lambda g: (fg[g], g))}
    above = {(k[0], k[1]) for k in res['tiles'] if k[2] < z0}
    boss = res['zrect'].get('boss')
    keep_box = (boss[0] - 3, boss[1] - 3, boss[2] + 3, boss[3] + 3) if boss and boss[4] == z0 else None
    nz = WG._wave(WG.sub_seed(seed, 'rim'))

    def cand(k):
        t = res['tiles'].get(k)
        if t is None or k in walk or t['ground'] not in filler or (k[0], k[1]) in above:
            return False
        if keep_box and keep_box[0] <= k[0] <= keep_box[2] and keep_box[1] <= k[1] <= keep_box[3]:
            return False
        return not any(i in WG.SPECIAL or i in WALL_IDS for i, _a in t['items'])
    from collections import deque
    starts = [k for k in res['tiles'] if k[2] == z0 and cand(k)
              and any((k[0] + dx, k[1] + dy, z0) not in res['tiles'] for dx, dy in D4)]
    seen = set(starts)
    q = deque(starts)
    while q:
        k = q.popleft()
        for dx, dy in D4:
            n = (k[0] + dx, k[1] + dy, z0)
            if n not in seen and cand(n):
                seen.add(n)
                q.append(n)
    gone = set()
    for k in seen:
        near = any((k[0] + dx, k[1] + dy, z0) in walk for dx, dy in D8)
        if near and nz(k[0], k[1]) > RIM_KEEP * 3:
            continue
        gone.add(k)
    for k in gone:
        del res['tiles'][k]
    for k in [k for k in res['frame'] if k[2] == z0]:
        del res['frame'][k]
    relay = {(k[0] + dx, k[1] + dy, z0) for k in gone for dx, dy in D8} & walk
    return gone, relay


OUTLINE_DEEP = (2, 13)      # an outdoor area's edge eats this far into its box from the box side, by noise (O974)
OUTLINE_KEEP = 3            # nothing this near a camp, a spawn, a building, a chest, a portal or a floor change goes


def organic_outline(res, z0, box, seed, client_pair):
    """O974: an outdoor area stops at an irregular edge, not its box. From each side of its box a noisy depth (two
    noises, slow bays and quick capes, OUTLINE_DEEP) is taken off its tiles on the surface floor: the rock, the thicket
    and the plain open ground there go (the land takes their place), what the area needs stays (OUTLINE_KEEP round its
    camp, spawns, buildings, boss room, chests, portals, floor changes, water and walls). -> (removed tiles, walkable
    tiles removed, tiles of the area round them whose border pieces are laid again)"""
    import numpy as np
    if not WALL_IDS:
        WALL_IDS.update(_wall_ids(client_pair))
    x1, y1, x2, y2 = box
    W, H = x2 - x1 + 1, y2 - y1 + 1
    xs, ys = np.arange(x1, x2 + 1), np.arange(y1, y2 + 1)
    n1 = noise_field(WG.sub_seed(seed, 'outline-a'), xs, ys, 1.6)
    n2 = noise_field(WG.sub_seed(seed, 'outline-b'), xs, ys, 4.0)
    cut = OUTLINE_DEEP[0] + (OUTLINE_DEEP[1] - OUTLINE_DEEP[0]) * np.clip(0.45 + 0.6 * n1 + 0.3 * n2, 0.0, 1.0)
    walk = res['walk']
    tiles = res['tiles']
    keep = set()

    def ring(k, r):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                keep.add((k[0] + dx, k[1] + dy, z0))
    for k in res.get('pz') or ():
        ring(k, OUTLINE_KEEP)
    for sp in res.get('spawns') or ():
        ring((sp['x'], sp['y']), OUTLINE_KEEP + 1)
    for r in res.get('buildings') or ():
        for k in list(r['foot']) + list(r.get('outside') or ()):
            ring(k, 1)
    for c in res.get('chests') or ():
        ring(tuple(c['at']), OUTLINE_KEEP)
    for t in res.get('teleports') or ():
        ring(tuple(t['at']) if isinstance(t, dict) else tuple(t[:3]), OUTLINE_KEEP)
    if res.get('exit'):
        ring(tuple(res['exit']['at']), OUTLINE_KEEP)
    ring(tuple(res['arrival']), OUTLINE_KEEP)
    for n in res.get('npcs') or ():
        if isinstance(n, dict) and 'x' in n:
            ring((n['x'], n['y']), OUTLINE_KEEP)
    for name, r in (res.get('zrect') or {}).items():
        if name == 'boss' or name.startswith('camp'):
            for x in range(r[0] - OUTLINE_KEEP, r[2] + OUTLINE_KEEP + 1):
                for y in range(r[1] - OUTLINE_KEEP, r[3] + OUTLINE_KEEP + 1):
                    keep.add((x, y, z0))
    other = {(k[0], k[1]) for k in tiles if k[2] != z0}
    fg = {}
    for k, t in tiles.items():
        if k[2] == z0 and k not in walk:
            fg[t['ground']] = fg.get(t['ground'], 0) + 1
    filler = max(fg, key=lambda g: (fg[g], g)) if fg else None
    walk_grounds = {tiles[k]['ground'] for k in walk if k[2] == z0}
    gone, cleared = set(), set()
    for k, t in list(tiles.items()):
        if k[2] != z0 or k in keep or (k[0], k[1]) in other:
            continue
        x, y = k[0], k[1]
        if not (x1 <= x <= x2 and y1 <= y <= y2):
            continue
        depth = min(x - x1, x2 - x, y - y1, y2 - y)
        if depth >= cut[y - y1, x - x1]:
            continue
        if t['ground'] in WG.SPECIAL or any(i in WG.SPECIAL or i in WALL_IDS for i, _a in t['items']):
            continue
        if k not in walk and t['ground'] != filler and t['ground'] not in walk_grounds:
            continue        # water, lava, a cliff: not plain rim
        gone.add(k)
    for k in gone:
        del tiles[k]
        if k in walk:
            walk.discard(k)
            cleared.add(k)
    relay = {(k[0] + dx, k[1] + dy, z0) for k in gone for dx, dy in D8} & walk
    return gone, cleared, relay


# ================================================================================================= ways in
def bfs_path(starts, goal, passable, limit):
    """the shortest 4-way path from any start to a goal tile over passable tiles (within limit steps) -> [tiles]"""
    from collections import deque
    prev = {s: None for s in starts}
    q = deque((s, 0) for s in starts)
    while q:
        t, d = q.popleft()
        if t in goal:
            out = []
            while t is not None:
                out.append(t)
                t = prev[t]
            return out[::-1]
        if d >= limit:
            continue
        for dx, dy in D4:
            n = (t[0] + dx, t[1] + dy, t[2])
            if n in prev:
                continue
            if n in goal or passable(n):
                prev[n] = t
                q.append((n, d + 1))
    return None


def spread_points(cands, n, rng, first_near=None):
    """n tiles of cands spread apart (farthest first), the first nearest first_near"""
    if not cands:
        return []
    cands = sorted(cands)
    if first_near:
        p0 = min(cands, key=lambda t: ((t[0] - first_near[0]) ** 2 + (t[1] - first_near[1]) ** 2, t))
    else:
        p0 = cands[rng.randrange(len(cands))]
    out = [p0]
    step = max(1, len(cands) // 1500)
    pool = cands[::step]
    while len(out) < n:
        best, bd = None, -1
        for t in pool:
            d = min(max(abs(t[0] - u[0]), abs(t[1] - u[1])) for u in out)
            if d > bd:
                best, bd = t, d
        if best is None or bd < 12:
            break
        out.append(best)
    return out


WALL_IDS = set()


def _wall_ids(client_pair):
    """the wall pieces of the planner's wall brushes: a way in never cuts through one"""
    out = set()

    def walk_(v):
        if isinstance(v, int):
            out.add(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk_(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk_(x)
    walk_(WG.audit_cfg(client_pair)['walls'])
    return out


def open_area(surf, tiles, walk, owner, area, ai, grid, act_idx, n, rng, width, entry_near):
    """cut n ways from the act's land into the area's walkable ground on the grid floor -> [(land tile, inner tile)]"""
    z0 = grid.z
    res = area['res']
    inner = {t for t in res['walk'] if t[2] == z0 and t in walk}
    if not inner:
        return []
    own = set(res['tiles']) | set(res['frame'])
    xs = [t[0] for t in own if t[2] == z0]
    ys = [t[1] for t in own if t[2] == z0]
    bx1, by1, bx2, by2 = min(xs), min(ys), max(xs), max(ys)
    cands = []
    for x in range(bx1 - 5, bx2 + 6):
        for y in range(by1 - 5, by2 + 6):
            k = (x, y, z0)
            if k in walk and k not in own and grid.kind_at(x, y) == 2 and grid.label_at(x, y) == act_idx:
                if any((x + dx, y + dy, z0) in own for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2)):
                    cands.append(k)
    picks = spread_points(cands, n, rng, entry_near)
    keep = set()
    for r in res.get('buildings') or ():
        keep.update(r['foot'])
        keep.update(r.get('outside') or ())
    if not WALL_IDS:
        WALL_IDS.update(_wall_ids(surf.client_pair))

    def passable(k):
        t = tiles.get(k)
        if t is None or k in keep or t['ground'] in WG.SPECIAL:
            return False
        if k not in own:
            if not (grid.kind_at(k[0], k[1]) == 2 and grid.label_at(k[0], k[1]) == act_idx):
                return False
        elif k in walk:
            return False
        return not any(i in WG.SPECIAL or i in WALL_IDS for i, _a in t['items'])
    made = []
    for p in picks:
        way = bfs_path([p], inner, passable, 40)
        if not way or len(way) < 2:
            continue
        cut = [k for k in way[1:-1] if k not in walk]
        grounds = [tiles[way[-1]]['ground']]
        extra = []
        for i in range(1, len(way) - 1):
            k = way[i]
            if k in walk:
                continue
            a, b = way[i - 1], way[i + 1]
            side = (1, 0) if a[0] == b[0] else (0, 1)
            for s in (1, -1)[:max(0, width - 1)] if width > 1 else ():
                s2 = (k[0] + side[0] * s, k[1] + side[1] * s, k[2])
                if s2 not in walk and passable(s2):
                    extra.append(s2)
        for k in cut + extra:
            if k not in walk:
                surf.carve(k, grounds)
        made.append((p, way[-1]))
    return made


def cave_way(tiles, walk, occupied, area, grid, act_idx, cont, z0, client_pair, log, seed, band, cat, theme, used):
    """a dungeon's way in: a hole on its act's land, a cave one floor down, a ladder up inside it. -> (area, joints) or None"""
    res = area['res']
    own_z1 = {t for t in occupied if t[2] == z0 + 1}
    inner = [t for t in WG.joint_candidates(res, z0, WG.box_center(_box(res, z0))) if t in walk]
    xs = [t[0] for t in res['tiles'] if t[2] == z0]
    ys = [t[1] for t in res['tiles'] if t[2] == z0]
    bx1, by1, bx2, by2 = min(xs), min(ys), max(xs), max(ys)
    land = dict(walk=walk, tiles=tiles, pz=set(), spawns=[], arrival=(0, 0, 0), exit=None, links=[])
    outer = []
    for x in range(bx1 - 16, bx2 + 17):
        for y in range(by1 - 16, by2 + 17):
            if grid.kind_at(x, y) == 2 and grid.label_at(x, y) == act_idx:
                k = (x, y, z0)
                if k in walk and WG.open_spot(land, k, 1) and k not in used and \
                        not (bx1 <= x <= bx2 and by1 <= y <= by2):
                    outer.append(k)

    def clear_below(t, r=9):
        return not any((t[0] + ddx, t[1] + ddy, z0 + 1) in own_z1 for ddx in range(-r, r + 1) for ddy in range(-r, r + 1))
    inner = [t for t in inner if clear_below(t)]
    outer = [t for t in outer if clear_below(t)]
    if not inner or not outer:
        return None
    c = WG.box_center((bx1, by1, bx2, by2))
    outer.sort(key=lambda t: (max(abs(t[0] - c[0]) - (bx2 - bx1) // 2, abs(t[1] - c[1]) - (by2 - by1) // 2), t))
    lb = 'cave'
    if 'cave' not in cat['biomes']:
        lb = WG.THEMES[theme]['link']
    pid = ('%s_way' % area['id'])[:40]
    for tri, (ia, ib) in enumerate(((0, 0), (5, 3), (15, 10), (40, 25), (80, 60))):
        if ia >= len(outer) or ib >= len(inner):
            continue
        a, b = outer[ia], min(inner, key=lambda t: ((t[0] - outer[ia][0]) ** 2 + (t[1] - outer[ia][1]) ** 2, t)) \
            if ib == 0 else inner[ib]
        lplan = WG.link_plan(dict(name=cont['name']), pid, a, b, z0 + 1, lb, WG.sub_seed(seed, pid) + tri, band)
        if lplan['size'][0] > 200 or lplan['size'][1] > 200:
            continue
        try:
            lp, lres = WG.compile_or_fail(lplan, client_pair, log)
        except WG.WorldError:
            continue
        if occupied & set(lres['tiles']):
            continue
        ends = []
        for t in (a, b):
            bt = (t[0], t[1], t[2] + 1)
            ok = bt in lres['walk'] and WG.free(lres['tiles'], bt) and (bt[0], bt[1] + 1, bt[2]) in lres['walk'] \
                and bt not in WG.spawn_tiles(lres)
            ends.append((t, bt) if ok else None)
        if all(ends):
            return dict(id=pid, plan=lp, res=lres, ends=ends)
    return None


def _box(res, z):
    xs = [t[0] for t in res['tiles'] if t[2] == z]
    ys = [t[1] for t in res['tiles'] if t[2] == z]
    return (min(xs), min(ys), max(xs), max(ys))


# ================================================================================================= gates
def gate_arch(theme, client_pair):
    """the arch over a passage gate (O974), 3 x 2 tiles from our art where the client pair holds it, else None"""
    import client_pair as CP
    for pair, iid in GATE_ARCH.get(theme, ()):
        if client_pair and client_pair >= getattr(CP, pair):
            return iid
    return None


def gate_passage(tiles, walk, owner, grid, a_idx, b_idx, near, theme, land_ai, land_b=None, client_pair=None):
    """the passage of one act gate across the ridge between act a's land and act b's: -> dict(at, frm, to, tiles) or None"""
    import area_plan_decor as D
    z0 = grid.z
    import numpy as np
    lab, kind = grid.lab, grid.kind
    a_land = (kind == 2) & (lab == a_idx)
    b_land = (kind == 2) & (lab == b_idx)
    near_a, near_b = dilate(a_land, RIDGE + 2), dilate(b_land, RIDGE + 2)
    cand = (kind == 3) & near_a & near_b
    ys, xs = np.nonzero(cand)
    if not len(ys):
        return None
    px, py = near[0] - grid.x1, near[1] - grid.y1
    order = sorted(zip(ys.tolist(), xs.tolist()), key=lambda rc: ((rc[1] - px) ** 2 + (rc[0] - py) ** 2, rc))
    found = []      # (crossing runs north-south: the arch spans it, then the nearest)
    for r_, c_ in order[:40]:
        cx, cy = c_ + grid.x1, r_ + grid.y1
        starts = [(cx + dx, cy + dy, z0) for dx in range(-8, 9) for dy in range(-8, 9)
                  if grid.kind_at(cx + dx, cy + dy) == 2 and grid.label_at(cx + dx, cy + dy) == a_idx
                  and (cx + dx, cy + dy, z0) in walk]
        goal = {(cx + dx, cy + dy, z0) for dx in range(-8, 9) for dy in range(-8, 9)
                if grid.kind_at(cx + dx, cy + dy) == 2 and grid.label_at(cx + dx, cy + dy) == b_idx
                and (cx + dx, cy + dy, z0) in walk}
        if not starts or not goal:
            continue

        def passable(k):
            return grid.kind_at(k[0], k[1]) == 3 and abs(k[0] - cx) <= 9 and abs(k[1] - cy) <= 9
        way = bfs_path(sorted(starts), goal, passable, 30)
        if not way or len(way) < 4:
            continue
        mid = way[1:-1]
        # the gate tile: the middle of the ridge part, flanked across the way by two posts
        gi = len(mid) // 2
        a_, b_ = way[gi], way[gi + 2]
        found.append((0 if a_[0] == b_[0] else 1, len(found), way))
        if found[-1][0] == 0 or len(found) >= 12:
            break
    if not found:
        return None
    _o, _n, way = min(found)
    mid = way[1:-1]
    gi = len(mid) // 2
    g = mid[gi]
    a_, b_ = way[gi], way[gi + 2]
    side = (1, 0) if a_[0] == b_[0] else (0, 1)
    posts = [(g[0] + side[0], g[1] + side[1], z0), (g[0] - side[0], g[1] - side[1], z0)]
    ground = tiles[way[0]]['ground']
    cut = []
    b_side = set(way[gi + 2:])
    for i, k in enumerate(mid):
        cut.append(k)
        if i == gi:
            continue
        p, q = way[i], way[i + 2]
        sd = (1, 0) if p[0] == q[0] else (0, 1)
        for s in (1, -1):
            s2 = (k[0] + sd[0] * s, k[1] + sd[1] * s, z0)
            if grid.kind_at(s2[0], s2[1]) == 3 and s2 not in posts:
                cut.append(s2)
                if i > gi:
                    b_side.add(s2)
    for k in cut + posts:
        tiles[k] = dict(ground=ground, items=[], flags=0)
        owner[k] = land_b if (k in b_side and land_b is not None) else land_ai
        grid.kind[k[1] - grid.y1, k[0] - grid.x1] = 5
    for k in cut:
        walk.add(k)
    # O974: a clearing at both ends: no grove tree of the land stands within GATE_CLEAR of the passage's ends
    grove = getattr(grid, 'grove', set())
    for end in (way[0], way[-1]):
        for dx in range(-GATE_CLEAR, GATE_CLEAR + 1):
            for dy in range(-GATE_CLEAR, GATE_CLEAR + 1):
                k = (end[0] + dx, end[1] + dy, z0)
                if dx * dx + dy * dy <= GATE_CLEAR * GATE_CLEAR and k in grove and k not in walk and k in tiles \
                        and grid.kind_at(k[0], k[1]) == 2 and grid.label_at(k[0], k[1]) == grid.label_at(end[0], end[1]):
                    tiles[k]['items'] = []
                    walk.add(k)
                    grove.discard(k)
    groups = D.kits()['groups']
    pg = groups.get(GATE_POSTS.get(theme, 'stone_pillars')) or groups['stone_pillars']
    arch = gate_arch(theme, client_pair) if side == (1, 0) else None
    post = next((i for i in pg['ids'] if i not in STAIR_LIKE), pg['ids'][0])
    for k in posts:
        tiles[k]['items'].append((post, {}))
        walk.discard(k)
    if arch:
        # the arch over the passage: a 3 x 2 piece on the east post is drawn over the gate and the west post
        tiles[posts[0]]['items'] = [(arch, {})]
    # the sign before the gate on the act's side: on the ridge rock beside the passage (no road carves it)
    sign = None
    toward_a = (way[gi][0] - g[0], way[gi][1] - g[1])
    for k in ((g[0] + 2 * side[0] + toward_a[0], g[1] + 2 * side[1] + toward_a[1], z0),
              (g[0] - 2 * side[0] + toward_a[0], g[1] - 2 * side[1] + toward_a[1], z0),
              (g[0] + 2 * side[0], g[1] + 2 * side[1], z0), (g[0] - 2 * side[0], g[1] - 2 * side[1], z0)):
        if k in tiles and k not in walk and grid.kind_at(k[0], k[1]) == 3 and not tiles[k]['items']:
            tiles[k]['items'].append((GATE_SIGN, {}))
            sign = k
            break
    if sign is None:
        # no rock beside it (the Sky's ridge is the void): on the land beside the passage's first tile
        w0, on_way = way[0], set(way)
        near0 = sorted(((dx, dy) for dx in range(-4, 5) for dy in range(-4, 5) if 4 <= dx * dx + dy * dy <= 16),
                       key=lambda d: (d[0] * d[0] + d[1] * d[1], d))
        for dx_, dy_ in near0:
            k = (w0[0] + dx_, w0[1] + dy_, z0)
            if k in walk and k not in on_way and grid.kind_at(k[0], k[1]) == 2 and grid.label_at(k[0], k[1]) == a_idx \
                    and sum(1 for dx, dy in D8 if (k[0] + dx, k[1] + dy, z0) in walk) == 8:
                tiles[k]['items'].append((GATE_SIGN, {}))
                walk.discard(k)
                sign = k
                break
    return dict(at=g, frm=way[gi], to=way[gi + 2], tiles=cut + posts, way=way, sign=sign, arch=arch)


# ================================================================================================= roads
def road_way(walk, grid, a, b, act_idx, road, limit=2400):
    """A* over the act's open land (4-way) from a to b; road tiles cost less (roads merge) -> [tiles] or None"""
    z0 = a[2]
    ok_kind = (2, 5)
    grove = getattr(grid, 'grove', ())

    def h(t):
        return abs(t[0] - b[0]) + abs(t[1] - b[1])
    dist = {a: 0}
    prev = {a: None}
    heap = [(h(a), 0, a)]
    n = 0
    while heap:
        _f, d, t = heapq.heappop(heap)
        if t == b:
            out = []
            while t is not None:
                out.append(t)
                t = prev[t]
            return out[::-1]
        if d > dist.get(t, 1 << 30):
            continue
        n += 1
        if n > limit * 60:
            return None
        for dx, dy in D4:
            nb = (t[0] + dx, t[1] + dy, z0)
            # O974: a grove tree of the act's land is no wall to a road (the road takes it away), only dearer: a
            # gate's end in a small clearing still meets the act's roads
            tree = nb not in walk and nb in grove
            if nb != b and ((nb not in walk and not tree) or grid.kind_at(nb[0], nb[1]) not in ok_kind
                            or grid.label_at(nb[0], nb[1]) not in (act_idx, -1)):
                continue
            c = d + (1 if nb in road else 8 if tree else 3)
            if c < dist.get(nb, 1 << 30):
                dist[nb] = c
                prev[nb] = t
                heapq.heappush(heap, (c + h(nb), c, nb))
    return None


def lay_roads(surf, tiles, walk, grid, act_idx, nodes, grounds, rng, sides):
    """roads of one act on its land: the shortest tree over the nodes (openings, gate ends), then `sides` side paths
    that end in the land -> dict(tiles, roads, sides)"""
    road = set()
    nodes = sorted(set(nodes))
    if len(nodes) < 2:
        return dict(tiles=0, roads=0, sides=0, road=road)
    joined = [nodes[0]]
    rest = nodes[1:]
    roads = 0
    while rest:
        best = min(((u, v) for u in joined for v in rest),
                   key=lambda uv: (abs(uv[0][0] - uv[1][0]) + abs(uv[0][1] - uv[1][1]), uv))
        rest.remove(best[1])
        joined.append(best[1])
        way = road_way(walk, grid, best[0], best[1], act_idx, road)
        if not way:
            continue
        roads += 1
        for i, k in enumerate(way):
            road.add(k)
            if i + 1 < len(way):
                n = way[i + 1]
                s2 = (k[0] + (1 if n[0] == k[0] else 0), k[1] + (1 if n[1] == k[1] else 0), k[2])
                if s2 in walk and grid.kind_at(s2[0], s2[1]) == 2 and grid.label_at(s2[0], s2[1]) == act_idx:
                    road.add(s2)
    done_sides = 0
    trunk = sorted(road)
    for _s in range(sides):
        if not trunk:
            break
        t = trunk[rng.randrange(len(trunk))]
        a = rng.uniform(0, 2 * math.pi)
        length = rng.randint(*SIDE_PATHS)
        cur, path = t, []
        for _i in range(length):
            a += rng.gauss(0, 0.35)
            dx, dy = (1 if math.cos(a) > 0.38 else -1 if math.cos(a) < -0.38 else 0,
                      1 if math.sin(a) > 0.38 else -1 if math.sin(a) < -0.38 else 0)
            steps = [(dx, 0), (0, dy)] if dx and dy else [(dx, dy)]
            moved = False
            for sx, sy in steps:
                nb = (cur[0] + sx, cur[1] + sy, cur[2])
                if (sx or sy) and nb in walk and grid.kind_at(nb[0], nb[1]) == 2 and grid.label_at(nb[0], nb[1]) == act_idx:
                    cur = nb
                    path.append(cur)
                    moved = True
            if not moved:
                break
        if len(path) >= 8:
            road.update(path)
            done_sides += 1
    for k in sorted(road):
        if grid.kind_at(k[0], k[1]) == 2:
            surf.carve(k, grounds)
    return dict(tiles=len(road), roads=roads, sides=done_sides, road=road)


# ================================================================================================= spawns
def land_spawns(walk, tiles, grid, act_idx, monsters_near, keep_off, density, rng, z0):
    """packs on the act's open land -> [spawn dicts]"""
    import numpy as np
    ys, xs = np.nonzero((grid.kind == 2) & (grid.lab == act_idx))
    cands = [(int(c) + grid.x1, int(r) + grid.y1, z0) for r, c in zip(ys.tolist(), xs.tolist())]
    cands = [k for k in cands if k in walk and k not in keep_off]
    n_walk = len(cands)
    want = int(n_walk * density / 100.0 / LAND_PACK)
    rng.shuffle(cands)
    cell = {}
    out = []
    for k in cands:
        if len(out) >= want:
            break
        cx, cy = k[0] // LAND_SPAWN_GAP, k[1] // LAND_SPAWN_GAP
        if any(max(abs(u[0] - k[0]), abs(u[1] - k[1])) < LAND_SPAWN_GAP
               for dx in (-1, 0, 1) for dy in (-1, 0, 1) for u in cell.get((cx + dx, cy + dy), ())):
            continue
        n_ok = sum(1 for dx, dy in D8 if (k[0] + dx, k[1] + dy, z0) in walk)
        if n_ok < 6:
            continue
        mon = monsters_near(k)
        if not mon:
            continue
        cell.setdefault((cx, cy), []).append(k)
        out.append(dict(x=k[0], y=k[1], z=z0, monster=mon, count=LAND_PACK, spawntime=90))
    return out, n_walk


def keep_off_set(tiles, walk, grid, extra, z0):
    """the tiles no land pack stands near: protection zones, roads and gate passages"""
    out = set()
    pz = [k for k in walk if k[2] == z0 and grid.inside(k[0], k[1]) and tiles.get(k, {}).get('flags', 0) & PC.FLAG_PZ]
    step = 3
    for k in pz[::step]:
        for dx in range(-PZ_KEEP, PZ_KEEP + 1, 2):
            for dy in range(-PZ_KEEP, PZ_KEEP + 1, 2):
                out.add((k[0] + dx, k[1] + dy, z0))
                out.add((k[0] + dx + 1, k[1] + dy, z0))
                out.add((k[0] + dx, k[1] + dy + 1, z0))
                out.add((k[0] + dx + 1, k[1] + dy + 1, z0))
    for k in extra:
        for dx in range(-ROAD_KEEP, ROAD_KEEP + 1):
            for dy in range(-ROAD_KEEP, ROAD_KEEP + 1):
                out.add((k[0] + dx, k[1] + dy, k[2]))
    return out


def land_res(walk_keys, spawns, box, z0):
    """a compiled-area look-alike for one act's land (its spawns go to the spawn file, its tiles are the world's)"""
    res = dict(tiles={}, frame={}, walk=set(walk_keys), spawns=spawns, boss=None, npcs=[], buildings=[], qa=[],
               origin=(box[0], box[1], z0), arrival=(box[0], box[1], z0), exit=None, links=[], teleports=[], chests=[],
               zrect={}, pz=set(), footprint=set(), manifest={})
    res['spawn_xml'] = PC.spawn_xml(spawns, None, [], res['walk'])
    return res


# ================================================================================================= copies
def copy_tile(t):
    return dict(t, items=[(i, {k: v for k, v in a.items() if k != 'aid'}) for i, a in t['items']])
