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
TURN = 2.0                  # radians an act turns off the one before (O974: acts to every side, not one line)
SPREAD_HEAD = 0.2           # the zones of an act: this share of the act's heading, the rest away from its middle
SPREAD_NOISE = 1.0          # and this much noise (radians): branches to all sides (O974; O972: 0.55 and 0.6)
OPEN_REACH = (14, 30)       # land this far round an area, the edge wandering by two noises (O972: 18-30)
CLOSE = 14                  # and every gap between two areas of a grid narrower than twice this filled (a closing; O1110: 30 made round lumps of the
                            # land, 14 leaves its gulfs and necks)
COAST_WATER = 4             # then this band of water / lava (the void on the Sky)
SEA = (4, 9)                # O976: the sea wanders 4-9 tiles wide by noise, its outer edge rounded (no steps)
SEA_ROUND = 2               # the sea mask is opened and closed by a disk this wide: an organic outer edge
RIDGE = 2                   # a land tile within this of another act's land is ridge (both sides: about 5 tiles)
# O980: the coast (owner 2026-12-11: "more sand on the coasts, a rounded, organic edge, the sand itself wider")
BEACH = (2, 4)              # a band of the coast kind's ground this wide along the sea, by a slow noise
COAST_WIGGLE = 1.8          # the land's reach on the Earth moves this much by a quick noise (bays and capes of a few tiles)
COAST_RUN = 6               # no straight run of coast longer than this (world_faults `coast_run`)
COAST_WARP = 6.0            # the boundary between two coast kinds wanders this much
# the coast kind by the biome of the nearest zone (its first word): earth round the swamps, snow round the snow; sand for
# the rest (the owner's wide sand). O1216 (owner 2026-12-28): "as titles perto da água devem ser de praia": the coast of
# the mountain, the caves and the crypts was flagstone with a rock shore, a grey pavement at the water; it is sand too
COAST_OF = (('earth', ('swamp', 'bog', 'marsh', 'mud', 'fen')),
            ('snow', ('snow', 'ice', 'frost', 'glacier', 'tundra')))
MARGIN = OPEN_REACH[1] + COAST_WATER + 4
CONT_SEP = 2 * (OPEN_REACH[1] + COAST_WATER) + 10   # two continents' areas (not the shared link area) this far apart
LINK_CLEAR = 100   # O1052: a link area keeps this far from every box but its anchor (a cave way of a zone needs the room)
FAR_STEP, FAR_TRIES = 8, 20  # O1052: a box that fits nowhere at its gap tries 8, 16 .. 160 tiles further out
CORRIDOR = 14               # O1083: on the way from a box to the one it grew from, a box of another act is this much further off
LINK_SIZE = (60, 52)        # a link area between two continents (the great stair, the descent, a pass)
LINK_FLOOR = (34, 26)       # its room on each floor
COPY_GAP = 24
COPY_COLUMNS = 4             # a copy stands under its act or up to this many blocks further east (O1110)
LAND_DENSITY = 1.8          # monsters a 100 walkable land tiles (the profile: half a hunt's median)
LAND_PACK = 2
LAND_SPAWN_GAP = 7
PZ_KEEP = 12                # no land spawn this near a protection zone tile
ROAD_KEEP = 2               # nor this near a road or a gate passage
NOISE_GAIN = 0.87           # brings noise_field to the spread of the waves it was before O1110 (a deviation of 0.46)
GROVES = 0.62               # noise over this: a grove of the theme's blockers
SPRINKLE = 0.0              # share of open land with a walkable sprinkle (O974 0.10; O976: dress_land, the zone's kit)
SCATTER = 0.0               # share of the scatter lattice with a lone blocker (O974 0.20; O976: dress_land)
SIDE_PATHS = (12, 36)       # length of a side path off a road (it ends in the land)
LAND_KIT = {
    'earth': (('boulders', 'bushes', 'thorn_bushes', 'dead_trees', 'ferns'), ('grass_tufts', 'flowers', 'pebbles')),
    'sky': (('broken_pillars', 'stone_pillars', 'rubble', 'jagged_white'), ('debris_grey', 'cracks', 'pebbles')),
    'hell': (('rock_spikes', 'red_stalagmites', 'ruddy_rocks', 'sulphur_stones', 'bone_heap'),
             ('ashes', 'debris_red', 'sulphur_small', 'small_bones')),
}
# O976: the gargoyle statues are drawn in two layers and the client draws an item's first layer only: the head and
# the wings (a fifth of the picture, measured on pair 118) were missing, the cut-off statue of the owner's crop. The
# campaign world puts a one-layer statue of the same size in their place (world_faults `cut_decor` counts any left)
LAYERED_SWAP = {1452: 1450, 1453: 1444, 1454: 1450, 1455: 1444}
STAIR_LIKE = {1514, 3766, 3792}   # pillar pieces drawn as a diagonal flight: they read as stairs in a grove (O974)
PASS_HALF = 2               # an act passage is 2 x PASS_HALF + 1 tiles wide across the ridge (O974: open, no gate)
PASS_POCKET, PASS_TRIES = 400, 2000   # O1083: an act passage joins land of this many tiles or more; crossings looked at
PASS_CLEAR = 4              # no grove tree this near either end of an act passage (O974)
ACT_SIGN = 1438             # a street sign at the entry of every act: campaign.lua writes its level band on it (O974)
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


def box_far(box, x, y):
    """the square distance of a point to a box (the metric of lay_land's labels: a land tile goes to its nearest area)"""
    return max(box[0] - x, x - box[2], box[1] - y, y - box[3], 0)


def way_samples(a, b):
    """points 4 tiles apart on the line between the centres of two boxes"""
    ax, ay, bx, by = (a[0] + a[2]) / 2.0, (a[1] + a[3]) / 2.0, (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
    n = max(1, int(max(abs(bx - ax), abs(by - ay)) / 4.0))
    return [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n + 1)]


def cut_ways(boxes, meta, anchor, order):
    """O1083: the ways of the layout's tree another act's land cuts: [(box, the box it grew from, the box in between)].
    A land tile belongs to the act of its nearest area, so where a box of a third act is nearer to the line between two
    boxes than their own acts are, the ridge of that act closes the land between them, and an act in two parts stays in
    two parts in each of its copies (the Reaches of 34 zones: chapter III behind the land bridge of chapter I)"""
    out = []
    for k in order:
        a = anchor.get(k)
        if not a or not set(meta[a]['grids']) & set(meta[k]['grids']):
            continue
        own = {meta[a]['act'], meta[k]['act']}
        grids = set(meta[a]['grids']) & set(meta[k]['grids'])
        near = [boxes[o] for o in order if meta[o]['act'] in own and grids & set(meta[o]['grids'])]
        far = [(o, boxes[o]) for o in order if meta[o]['act'] not in own and grids & set(meta[o]['grids'])]
        hit = next((o for x, y in way_samples(boxes[a], boxes[k])
                    for o, b in far if box_far(b, x, y) < min(box_far(n, x, y) for n in near) + CORRIDOR), None)
        if hit:
            out.append((k, a, hit))
    return out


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
        if m_new.get('kind') == 'link' and k != m_new.get('anchor'):
            return LINK_CLEAR
        if mk['act'] == m_new['act']:
            return MIN_SAME
        return ACT_SEP

    def fits(box, key_new, m_new):
        return all(sep(box, boxes[k]) >= need(k, key_new, m_new) for k in order)

    ways = []           # O1083: per way of the tree: (its acts, its grids, [(x, y, how far its own acts' boxes are)])

    def own_far(acts, grids, pts, more=()):
        near = [boxes[o] for o in order if meta[o]['act'] in acts and grids & set(meta[o]['grids'])] + list(more)
        return [(x, y, min(box_far(n, x, y) for n in near)) for x, y in pts]

    def way_of(akey, box, m_new):
        acts, grids = {meta[akey]['act'], m_new['act']}, set(meta[akey]['grids']) & set(m_new['grids'])
        return acts, grids, own_far(acts, grids, way_samples(boxes[akey], box), (box,)) if grids else []

    def uncut(akey, box, m_new):
        """no act's land lies between the new box and its anchor, and the new box cuts no way of another act"""
        for acts, grids, pts in ways:
            if m_new['act'] not in acts and grids & set(m_new['grids']) \
                    and any(box_far(box, x, y) < d + CORRIDOR for x, y, d in pts):
                return False
        acts, grids, pts = way_of(akey, box, m_new)
        far = [boxes[o] for o in order if meta[o]['act'] not in acts and grids & set(meta[o]['grids'])]
        return not any(box_far(b, x, y) < d + CORRIDOR for x, y, d in pts for b in far)

    def place(akey, w, h, angle, gap, key_new, m_new, whole=True):
        a = boxes[akey]
        cx, cy = (a[0] + a[2]) / 2.0, (a[1] + a[3]) / 2.0
        offs = [0.0]
        for s in range(1, 10):
            offs += [0.35 * s, -0.35 * s]
        # O1052: when no angle fits at the gap, the box moves out by FAR_STEP tiles at a time (up to FAR_TRIES times),
        # the open land between growing; a layout that fitted before keeps every box
        for extra in [0] + [FAR_STEP * k for k in range(1, FAR_TRIES + 1)]:
            for o in offs:
                th = angle + o
                ux, uy = math.cos(th), math.sin(th)
                t = 0.0
                while t < 2000:
                    bx, by = int(round(cx + ux * t - w / 2.0)), int(round(cy + uy * t - h / 2.0))
                    box = (bx, by, bx + w - 1, by + h - 1)
                    if sep(a, box) >= gap + extra:
                        break
                    t += 1.0
                if fits(box, key_new, m_new) and (not whole or uncut(akey, box, m_new)):
                    ways.append(way_of(akey, box, m_new))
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
            m_new['anchor'] = prev_last
            meta[lk] = m_new
            box = place(prev_last, LINK_SIZE[0], LINK_SIZE[1], heading + rng.gauss(0, 0.3), ACT_SEP + rng.randint(0, 4),
                        lk, m_new) or place(prev_last, LINK_SIZE[0], LINK_SIZE[1], heading, ACT_SEP, lk, m_new, False)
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
                # O974 (owner 2026-12-11 "the map is too linear"): each act turns off the one before by about the golden
                # angle, so the acts wind round the continent to every side instead of one corridor west to east
                if act_keys.get('_acts'):
                    heading += TURN * (1 if rng.random() < 0.5 else -1) + rng.gauss(0, 0.3)
                act_keys['_acts'] = True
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
                angle = (SPREAD_HEAD * heading + (1 - SPREAD_HEAD) * away) + rng.gauss(0, SPREAD_NOISE)
                gap = rng.randint(*OPEN_GAP)
            box = None
            # a way another act cuts only where nothing else fits (cut_ways names it, world_campaign.layout_errors)
            for akey, whole in [(k, True) for k in cands] + [(k, False) for k in cands]:
                box = place(akey, w, h, angle, gap, key, m_new, whole)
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
    """the instances of each act south of everything that shares their columns, under the act itself or up to COPY_COLUMNS
    blocks further east (O1110: the lowest y wins, then the nearest; larger zones stacked in one column would leave the
    map): {(act, i): (dx, dy, block)}"""
    occupied = [c['rect'] for c in lay['conts']]
    out = {}
    for act_id in lay['act_order']:
        n = copies_of(act_id)
        if n <= 1:
            continue
        r = act_region_box(lay, act_id)
        w, h = r[2] - r[0] + 1, r[3] - r[1] + 1
        for i in range(1, n):
            y, x = min((max([lay['conts'][0]['rect'][3]] + [o[3] for o in occupied if o[0] <= x_ + w - 1 and x_ <= o[2]]) + 1 + COPY_GAP, x_)
                       for x_ in (r[0] + k * (w + COPY_GAP) for k in range(COPY_COLUMNS + 1)))
            block = (x, y, x + w - 1, y + h - 1)
            out[(act_id, i)] = (x - r[0], y - r[1], block)
            occupied.append(block)
    return out


# ================================================================================================= noise
def noise_field(seed, xs, ys, scale=1.0):
    """smooth noise in about -1..1 over the grid of xs (columns) and ys (rows), numpy. O1110: five layers of random
    values on a lattice of the world, smoothly joined; before, five waves of which the first was the strongest, so the
    groves of a whole continent stood in parallel slanted stripes"""
    import numpy as np
    r = random.Random(seed)
    out = np.zeros((len(ys), len(xs)))

    def value(ix, iy, salt):        # one number in -1..1 per lattice point, by its place
        h = (ix.astype(np.uint64) * np.uint64(0x9E3779B185EBCA87)) ^ (iy.astype(np.uint64) * np.uint64(0xC2B2AE3D27D4EB4F)) \
            ^ np.uint64(salt)
        h = (h ^ (h >> np.uint64(33))) * np.uint64(0xFF51AFD7ED558CCD)
        h = (h ^ (h >> np.uint64(33))) * np.uint64(0xC4CEB9FE1A85EC53)
        return ((h ^ (h >> np.uint64(33))) >> np.uint64(12)).astype(np.float64) / float(1 << 51) - 1.0
    for k in range(5):
        cell = max(2.0, 34.0 / (scale * 1.6 ** k))
        salt = r.getrandbits(63)
        # each layer lies turned by its own angle, so no layer shows its lattice's rows
        a = r.random() * 6.283
        ca, sa = math.cos(a) / cell, math.sin(a) / cell
        X, Y = np.meshgrid(xs.astype(np.float64), ys.astype(np.float64))
        u, v = X * ca - Y * sa, X * sa + Y * ca
        iu, iv = np.floor(u), np.floor(v)
        fu, fv = u - iu, v - iv
        fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
        iu, iv = iu.astype(np.int64), iv.astype(np.int64)
        top = value(iu, iv, salt) * (1 - fu) + value(iu + 1, iv, salt) * fu
        low = value(iu, iv + 1, salt) * (1 - fu) + value(iu + 1, iv + 1, salt) * fu
        out += math.pow(0.6, k) * (top * (1 - fv) + low * fv)
    return out * NOISE_GAIN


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
    # a bytearray walk (a numpy element read is slow in a Python loop): 1 a free cell not reached yet, 0 else
    todo = bytearray(flat.astype(np.uint8).tobytes())
    q = deque()
    for idx in np.flatnonzero(flat).tolist():
        r, c = divmod(idx, W)
        if r == 0 or c == 0 or r == H - 1 or c == W - 1:
            todo[idx] = 0
            q.append(idx)
    pop, push = q.popleft, q.append
    while q:
        i = pop()
        r, c = divmod(i, W)
        if r > 0 and todo[i - W]:
            todo[i - W] = 0
            push(i - W)
        if r < H - 1 and todo[i + W]:
            todo[i + W] = 0
            push(i + W)
        if c > 0 and todo[i - 1]:
            todo[i - 1] = 0
            push(i - 1)
        if c < W - 1 and todo[i + 1]:
            todo[i + 1] = 0
            push(i + 1)
    return np.frombuffer(bytes(todo), dtype=np.uint8).astype(bool).reshape(H, W)


def disk(mask, r):
    """mask grown by a disk of radius r (round, not the square of dilate)"""
    if r <= 0:
        return mask.copy()
    return edt(mask, int(math.ceil(r))) <= r


def spread_labels(cur, want, steps):
    """O976: the labels (>= 0) of cur grown step by step (8 neighbours) into the unlabelled cells of want"""
    import numpy as np
    cur = cur.copy()
    H, W = cur.shape
    for _ in range(steps):
        need = want & (cur < 0)
        if not need.any():
            break
        new = cur.copy()
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            sh = np.full_like(cur, -1)
            sh[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)] = \
                cur[max(0, -dy):H + min(0, -dy), max(0, -dx):W + min(0, -dx)]
            m = need & (new < 0) & (sh >= 0)
            new[m] = sh[m]
        cur = new
    return cur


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


HILL_ROCK = 101             # the planner's rock (areaplan_build.lua): inside a dungeon's box it takes the hill (O976)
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


def coast_kind_of(biome):
    """O980: the coast kind of a zone's biome (COAST_OF; sand when nothing matches)"""
    b = (biome or '').lower()
    for kind, words in COAST_OF:
        if any(w in b for w in words):
            return kind
    return 'sand'


def _n4(mask):
    """how many of the 4 neighbours of every cell are True (outside the grid counts False)"""
    import numpy as np
    m = mask.astype(np.int8)
    out = np.zeros(mask.shape, dtype=np.int8)
    out[1:, :] += m[:-1, :]
    out[:-1, :] += m[1:, :]
    out[:, 1:] += m[:, :-1]
    out[:, :-1] += m[:, 1:]
    return out


def coast_runs(solid, sea, limit):
    """O980: the straight runs of a coast longer than limit: [(side, row or column, start, end)] where side is the
    direction from the sea cell to the solid cell ('n', 's', 'w', 'e'); a run is the cells of one row (column) next
    to each other that all meet the solid on that side"""
    import numpy as np
    H, W = solid.shape
    out = []
    for side, (dy, dx) in (('n', (-1, 0)), ('s', (1, 0)), ('w', (0, -1)), ('e', (0, 1))):
        nb = np.zeros_like(solid)
        nb[max(0, -dy):H + min(0, -dy), max(0, -dx):W + min(0, -dx)] = \
            solid[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)]
        edge = sea & nb
        lines = edge if dy else edge.T
        for i in range(lines.shape[0]):
            row = lines[i]
            if row.sum() <= limit:
                continue
            j, n = 0, len(row)
            while j < n:
                if not row[j]:
                    j += 1
                    continue
                k = j
                while k < n and row[k]:
                    k += 1
                if k - j > limit:
                    out.append((side, i, j, k))
                j = k
    return out


def coast_outline(land, fixed, inner, seed, rounds=10):
    """O980: the land of the Earth made a rounded coast before the sea is laid round it: a land cell with 3 or 4
    sides on the sea goes, a sea cell with 3 or 4 sides on the solid (land and what is fixed) becomes land (no square
    notch or spike), and a straight run of coast longer than COAST_RUN takes a step of one tile at a seeded point
    (land added on the sea side or taken from it), until none is left. fixed (the areas, the hills, tiles laid before)
    never changes -> the new land mask"""
    land = land.copy()
    r = random.Random(seed)
    for _ in range(rounds):
        changed = False
        for _i in range(4):
            solid = land | fixed
            n4 = _n4(solid)
            grow = ~solid & inner & (n4 >= 3)
            cut = land & (n4 <= 1)
            if not grow.any() and not cut.any():
                break
            land |= grow
            land &= ~cut
            changed = True
        solid = land | fixed
        runs = coast_runs(solid, ~solid & inner, COAST_RUN)
        for side, i, a, b in runs:
            n = b - a
            cut_at = a + n // 2 + r.randint(-1, 1) if n > 3 else a + 1
            cut_at = max(a + 2, min(b - 2, cut_at))
            seg = range(cut_at, b) if r.random() < 0.5 else range(a, cut_at)
            dy, dx = {'n': (-1, 0), 's': (1, 0), 'w': (0, -1), 'e': (0, 1)}[side]
            add = r.random() < 0.5
            for j in seg:
                y, x = (i, j) if dy else (j, i)
                if not add and land[y + dy, x + dx] and not fixed[y + dy, x + dx]:
                    land[y + dy, x + dx] = False          # the solid side steps back
                elif inner[y, x]:
                    land[y, x] = True                     # the sea side becomes land
            changed = True
        if not changed:
            break
    return land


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
    cap = max(max(OPEN_REACH[1], CLOSE) + COAST_WATER + 1, MARGIN - 1)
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
    if theme == 'earth':
        # O980: a quick third noise: the coast wanders by bays and capes of a few tiles, no long straight cut
        nw_ = noise_field(WG.sub_seed(seed, 'coast-wiggle-%d' % grid.ci), xs, ys, 7.0)
        reach = reach + COAST_WIGGLE * nw_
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
    inner = np.zeros((H, W), dtype=bool)
    inner[2:H - 2, 2:W - 2] = True
    if theme == 'earth':
        # O980: no square notch, no spike, no long straight run on the coast of the sea
        land = coast_outline(land, occ | has | inside, inner, WG.sub_seed(seed, 'coast-outline-%d' % grid.ci))
        land |= enclosed(~(land | occ | has | inside))
        cur = spread_labels(cur, land, 64)                   # the land the outline added takes its neighbours' label
        land &= cur >= 0
    # O976: the sea is 4-9 tiles wide by a noise round the land, rounded by an opening and a closing: an organic
    # outer edge, no steps into the black. It stays two tiles inside the grid; the middle of a long land band can lie
    # past the BFS reach of the labels, so the sea there takes the label of the land beside it
    shore_d = edt(land | occ, SEA[1] + SEA_ROUND + 1)
    ns_ = noise_field(WG.sub_seed(seed, 'sea-%d' % grid.ci), xs, ys, 1.3)
    nr_ = noise_field(WG.sub_seed(seed, 'sea-rough-%d' % grid.ci), xs, ys, 4.0)   # quick: no long straight runs
    sea_w = SEA[0] + (SEA[1] - SEA[0]) * np.clip(0.5 + 0.6 * ns_ + 0.4 * nr_, 0.0, 1.0)
    sea = (shore_d <= sea_w) & inner
    sea = ~disk(~disk(sea, SEA_ROUND), SEA_ROUND)            # closing: no notch
    sea = disk(~disk(~sea, SEA_ROUND), SEA_ROUND)            # opening: no spike
    sea |= disk(land | occ, COAST_WATER)                     # never thinner than the old coast
    sea &= inner
    cur = spread_labels(cur, sea & ~land & ~occ & ~has & ~inside, SEA[1] + SEA_ROUND + 2)
    coast = sea & ~land & ~occ & ~has & ~inside & (cur >= 0)
    land &= cur >= 0   # a spot no act's label reaches belongs to no act (seed 965 stopped on one)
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
    # O980: the coast band of the Earth: BEACH tiles of land along the sea by a slow noise, its kind by the biome of
    # the nearest zone (a warped box distance: the kind changes along the coast in long stretches)
    band = np.zeros((H, W), dtype=bool)
    band_kind = np.full((H, W), -1, dtype=np.int8)
    kinds = sorted(WG.coast_art())
    if theme == 'earth' and kinds:
        dsea = edt(coast, BEACH[1] + 2)
        nb_ = noise_field(WG.sub_seed(seed, 'beach-width-%d' % grid.ci), xs, ys, 1.6)
        bw = BEACH[0] + (BEACH[1] - BEACH[0]) * np.clip(0.5 + 0.75 * nb_, 0.0, 1.0)
        band = land & (dsea <= bw + 0.01)
        if band.any():
            X_, Y_ = np.meshgrid(xs, ys)
            warp = noise_field(WG.sub_seed(seed, 'coast-kind-%d' % grid.ci), xs, ys, 0.9) * COAST_WARP
            best = np.full((H, W), 1e9)
            for ai, _act_id in grid_areas:
                ar = areas[ai]
                if ar['kind'] != 'zone':
                    continue
                pts = [k for k in ar['res']['tiles'] if k[2] == z0]
                if not pts:
                    continue
                bx1, by1 = min(k[0] for k in pts), min(k[1] for k in pts)
                bx2, by2 = max(k[0] for k in pts), max(k[1] for k in pts)
                ddx = np.maximum(np.maximum(bx1 - X_, 0), X_ - bx2)
                ddy = np.maximum(np.maximum(by1 - Y_, 0), Y_ - by2)
                dd = np.sqrt(ddx * ddx + ddy * ddy) + warp
                m = band & (dd < best)
                best[m] = dd[m]
                band_kind[m] = kinds.index(coast_kind_of(ar['plan'].get('biome')))
            band_kind[band & (band_kind < 0)] = kinds.index('sand') if 'sand' in kinds else 0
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
    pebbles = [i for i in (groups.get('pebbles') or {}).get('ids', [])]
    gn = noise_field(WG.sub_seed(seed, 'land-groves-%d' % grid.ci), xs, ys, 2.2)
    fam = cfg['families']
    # O974: the Sky's ridge, coast and hills are the void as a ground (the kit void from its pair on), not missing tiles:
    # the floors meet it with their void lip instead of a staircase cut into black
    void = sky_void_ground(fam)
    ridge_ground = {'earth': fam['mountain']['grounds'][0][0], 'hell': fam['lava']['grounds'][0][0], 'sky': void}.get(theme)
    sea = {'earth': ((cfg.get('water') or {}).get('families', {}).get('water_deep', {}).get('grounds', [[None]])[0][0]),
           'hell': fam['lava']['grounds'][0][0], 'sky': void}.get(theme)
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
        if band[r_, c_]:
            kind = kinds[int(band_kind[r_, c_])]
            t['ground'] = WG.coast_art()[kind]['ground']
            t['beach'] = kind                        # O980: the coast band (no grove, no sprinkle on it)
            if kind == 'rock' and pebbles and (h >> 5) % 7 == 0:
                t['items'].append((pebbles[(h >> 8) % len(pebbles)], {}))   # a rocky coast: loose stones on it
        elif gn[r_, c_] > GROVES and dist[r_, c_] >= 2 and blockers and (h % 5) != 0 and k not in no_grove:
            t['items'].append((blockers[(h // 3) % len(blockers)], {}))
            free = False
            blocked.add((r_, c_))
        elif blockers and dist[r_, c_] >= 2 and (x + 2 * y) % 5 == 0 and ((h >> 4) % 1000) < SCATTER * 1000 \
                and k not in no_grove:
            # O974: lone bushes, rocks and trees over the open land too (bare fields read unfinished)
            t['items'].append((blockers[(h // 11) % len(blockers)], {}))
            free = False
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
    hill_ground = fam['mountain']['grounds'][0][0] if theme in ('earth', 'hell') else void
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
        faces, ends = hill_faces(cells, client_pair) if theme != 'sky' else ({}, {})
        rocks = [i for g in ('boulders', 'ruddy_rocks' if theme == 'hell' else 'boulders') if g in groups
                 for i in groups[g]['ids']] if theme != 'sky' else []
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
    # O976: the planner's rock inside a dungeon's box on the surface (the red earth between its rooms) is the hill too:
    # before, the hill's mountain met it with a plain stepped cut round the rooms
    n_rock = 0
    if hill_ground is not None:
        for ai, _act_id in grid_areas:
            if outdoor(areas[ai]) or areas[ai]['kind'] != 'zone':
                continue
            res = areas[ai]['res']
            for k in list(res['tiles']) + list(res['frame']):
                t = tiles.get(k)
                if k[2] == z0 and t is not None and t.get('ground') == HILL_ROCK and not t['items'] and k not in walk:
                    t['ground'] = hill_ground
                    n_rock += 1
    if sea is not None:
        yy, xx = np.nonzero(coast)
        for r_, c_ in zip(yy.tolist(), xx.tolist()):
            k = (c_ + x1, r_ + y1, z0)
            tiles[k] = dict(ground=sea, items=[], flags=0)
            if theme == 'earth':
                tiles[k]['sea'] = 1                  # O980: the sea of a continent (its coast checked by world_faults)
            owner[k] = land_ai[int(lab[r_, c_])]
            soft.add(k)
            n_coast += 1
    grid.ridge_ground = ridge_ground
    return dict(land=n_land, ridge=n_ridge, coast=n_coast, hill=n_hill, rock=n_rock, beach=int(band.sum()))


def shore_names(n, e, s, w, ne, nw, se, sw):
    """the shore piece names of one water tile from which of its 8 neighbours are land: areagen_core.lua
    A.shorePieces (O739) in Python (O976)"""
    k = int(n) + int(e) + int(s) + int(w)
    name = None
    if k == 4:
        name = 'in_nsew'
    elif k == 3:
        name = 'in_nse' if not w else 'in_new' if not s else 'in_nsw' if not e else 'in_sew'
    elif k == 2:
        name = 'in_ns' if (n and s) else 'in_ew' if (e and w) else 'in_' + ('n' if n else 's') + ('e' if e else 'w')
    elif k == 1:
        name = 'n' if n else 'e' if e else 's' if s else 'w'
    out = [name] if name else []
    if ne and not n and not e:
        out.append('ne')
    if nw and not n and not w:
        out.append('nw')
    if se and not s and not e:
        out.append('se')
    if sw and not s and not w:
        out.append('sw')
    return out


def shore_sets(cfg):
    """-> (shore {name: id}, the water grounds that take a shore (deep, ford), every water ground (bridge too))"""
    W = cfg.get('water') or {}
    fams = W.get('families') or {}
    shore = {k: v for k, v in (W.get('shore') or {}).items() if isinstance(v, int)}
    take, every = set(), set()
    for name, d in fams.items():
        ids = {row[0] for row in d.get('grounds', []) if isinstance(row[0], int)}
        every |= ids
        if name != (W.get('fams') or {}).get('bridge', 'water_bridge'):
            take |= ids
    return shore, take, every


def shore_want(tiles, k, every, shore):
    """the shore ids a water tile k should carry (its land neighbours: a tile whose ground is no water)"""
    def land(dx, dy):
        t = tiles.get((k[0] + dx, k[1] + dy, k[2]))
        return t is not None and bool(t.get('ground')) and t['ground'] not in every
    names = shore_names(land(0, -1), land(1, 0), land(0, 1), land(-1, 0), land(1, -1), land(-1, -1), land(1, 1),
                        land(-1, 1))
    return [shore[n] for n in names if n in shore]


def shore_kind(tiles, k):
    """O980: the coast kind a water tile's shore takes: the most of its 8 neighbours' coast bands (a mountain counts
    rock), ties in COAST_KINDS order; None when no neighbour is a coast band or the mountain (a lake of a zone: sand)"""
    count = {}
    for dx, dy in D8:
        t = tiles.get((k[0] + dx, k[1] + dy, k[2]))
        if not t:
            continue
        kind = t.get('beach') or ('rock' if t.get('ground') == MOUNTAIN else None)
        if kind:
            count[kind] = count.get(kind, 0) + 1
    if not count:
        return None
    order = list(WG.COAST_KINDS)
    return max(count, key=lambda c: (count[c], -order.index(c) if c in order else -99))


def shore_ids_all(cfg):
    """every shore piece id: the O739 set of cfg and the sets of every coast kind (O980)"""
    shore, _take, _every = shore_sets(cfg)
    out = set(shore.values())
    for d in WG.coast_art().values():
        out |= set(d['shore'].values())
    return out


def border_pieces_all(client_pair):
    """every ground border piece of our Lua tables, in the light and the dark look: a piece drawn for one ground and one
    side is never loose decoration. The land's dressing copied those of swamp, acid and lava zones onto bare dirt (28,800
    slivers of the campaign world lay on tiles of no such ground)"""
    out = set()
    for dark in (False, True):
        for piece in C.materials(True, dark, client_pair)['pieces'].values():
            out |= {v for v in piece.values() if isinstance(v, int)}
    return out


def band_kind_of(tiles, k):
    """O1216: the coast kind a new beach tile takes: shore_kind, but the rock coast only beside a rock beach. A mountain
    beside it counts rock for the water's edge alone: it gave a grey pavement at the sea (owner 2026-12-28)"""
    kind = shore_kind(tiles, k)
    if kind != 'rock':
        return kind
    near = [(tiles.get((k[0] + dx, k[1] + dy, k[2])) or {}).get('beach') for dx, dy in D8]
    if 'rock' in near:
        return kind
    return next((c for c in WG.COAST_KINDS if c in near), 'sand')


def shore_set_of(tiles, k, shore):
    """the shore set {name: id} of water tile k: its coast kind's (O980), else the O739 sand set of cfg"""
    kind = shore_kind(tiles, k) if tiles[k].get('sea') or any(
        (tiles.get((k[0] + dx, k[1] + dy, k[2])) or {}).get('beach') for dx, dy in D8) else None
    d = WG.coast_art().get(kind) if kind else None
    return d['shore'] if d else shore


def coast_mend(tiles, walk, floors, sea_ground, rounds=12, keep=()):
    """O980: the coast of the sea mended after the copies and the last seal (a copy's block cuts through the sea, a
    ridge meets it, the noise leaves a step): a coast band tile with no tile beside it goes to the sea; then, until
    nothing changes, a sea tile with 3 or 4 sides on land becomes land, a coast band or mountain tile with 3 or 4
    sides on the sea becomes sea, and a straight run of coast over COAST_RUN tiles takes a one-tile step out into the
    sea from a seeded middle. New land is the coast band of its neighbours (shore_kind), the mountain where none is
    or where the new land would touch a missing tile. O1110: a spike or a step may leave the band one tile wide: the
    walkable tile beside the sea and the one behind it take the band's ground (`keep`: the roads, as they are) -> the
    changed tiles"""
    art = WG.coast_art()
    water = {sea_ground}
    changed = set()
    D4_ = ((0, -1), (1, 0), (0, 1), (-1, 0))

    def is_sea(q):
        t = tiles.get(q)
        return t is not None and t.get('sea') and t.get('ground') in water

    def solid(q):
        t = tiles.get(q)
        return t is not None and bool(t.get('ground')) and not (t.get('ground') in water or t.get('sea'))

    def to_sea(q):
        t = tiles[q]
        tiles[q] = dict(ground=sea_ground, items=[], flags=t.get('flags', 0), sea=1)
        walk.discard(q)
        changed.add(q)

    def to_land(q):
        kind = shore_kind(tiles, q)
        t = tiles[q]
        edge = any((q[0] + dx, q[1] + dy, q[2]) not in tiles for dx, dy in D8)   # a walkable tile never meets the black
        if edge:
            kind = None
        if kind in art and kind != 'rock' or (kind == 'rock' and any(
                (tiles.get((q[0] + dx, q[1] + dy, q[2])) or {}).get('beach') == 'rock' for dx, dy in D8)):
            tiles[q] = dict(ground=art[kind]['ground'], items=[], flags=t.get('flags', 0), beach=kind)
            walk.add(q)
        else:
            tiles[q] = dict(ground=MOUNTAIN, items=[], flags=t.get('flags', 0))
            walk.discard(q)
        changed.add(q)
    for k in sorted(k for k, t in tiles.items() if k[2] in floors and t.get('beach')):
        if any((k[0] + dx, k[1] + dy, k[2]) not in tiles for dx, dy in D8) and any(
                is_sea((k[0] + dx, k[1] + dy, k[2])) for dx, dy in D8):
            to_sea(k)
    # only a sea tile with a solid side can do anything here (O1083: every round read the whole map before, minutes on
    # the campaign world): `seas` and the coast tiles among them are kept up as the tiles change
    seas = {k for k, t in tiles.items() if t.get('sea') and k[2] in floors and t.get('ground') in water}

    def coastal(k):
        return any(solid((k[0] + dx, k[1] + dy, k[2])) for dx, dy in D4_)
    coast = {k for k in seas if coastal(k)}

    def touched(q):
        """q changed between sea and land: the coast tiles round it again"""
        if q[2] in floors and is_sea(q):
            seas.add(q)
        else:
            seas.discard(q)
        for dx, dy in D4_ + ((0, 0),):
            s = (q[0] + dx, q[1] + dy, q[2])
            if s in seas and coastal(s):
                coast.add(s)
            else:
                coast.discard(s)
    for _ in range(rounds):
        if not seas:
            break
        moved = False
        for k in sorted(coast):     # a tile that becomes coast in this pass has one solid side: no notch yet
            if sum(1 for dx, dy in D4_ if solid((k[0] + dx, k[1] + dy, k[2]))) >= 3:
                to_land(k)
                touched(k)
                moved = True
        spikes = set()
        for k in coast:
            for dx, dy in D4_:
                q = (k[0] + dx, k[1] + dy, k[2])
                t = tiles.get(q)
                # O1110: another continent's ridge on the same floor (hell's lava in the earth's sea) is a spike too
                if t is not None and (t.get('beach') or t.get('ground') == MOUNTAIN or (
                        solid(q) and q not in walk and not t.get('items'))) and \
                        sum(1 for ex, ey in D4_ if (q[0] + ex, q[1] + ey, q[2]) in seas) >= 3:
                    spikes.add(q)
        for q in sorted(spikes):
            to_sea(q)
            touched(q)
            moved = True
        for dx, dy in D4_:
            along = (1, 0) if dy else (0, 1)
            heap = sorted(coast)
            seen = set(heap)
            while heap:
                k = heapq.heappop(heap)
                if k not in seas or not solid((k[0] + dx, k[1] + dy, k[2])):
                    continue
                prev = (k[0] - along[0], k[1] - along[1], k[2])
                if prev in seas and solid((prev[0] + dx, prev[1] + dy, prev[2])):
                    continue
                run, q = [], k
                while q in seas and solid((q[0] + dx, q[1] + dy, q[2])):
                    run.append(q)
                    q = (q[0] + along[0], q[1] + along[1], q[2])
                if len(run) <= COAST_RUN:
                    continue
                h = (k[0] * 7919 + k[1] * 104729) & 0xffff
                cut = len(run) // 2 + (h % 3) - 1
                part = run[cut:] if h & 8 else run[:cut]
                for q in part:
                    if is_sea(q):
                        to_land(q)
                        touched(q)
                        for ex, ey in D4_:      # a tile further on in the pass may be coast now
                            s = (q[0] + ex, q[1] + ey, q[2])
                            if s > k and s in coast and s not in seen:
                                seen.add(s)
                                heapq.heappush(heap, s)
                moved = True
        if not moved:
            break
    band = {d['ground'] for d in art.values()}
    for k in sorted(coast):
        for dx, dy in D4_:
            q = (k[0] + dx, k[1] + dy, k[2])
            if not solid(q):
                continue
            for b in (q, (q[0] + dx, q[1] + dy, q[2])):
                if b not in walk or not solid(b) or b in keep:
                    break
                if tiles[b]['ground'] not in band:
                    kind = band_kind_of(tiles, b)
                    if kind not in art:
                        break
                    tiles[b] = dict(tiles[b], ground=art[kind]['ground'], beach=kind)
                    changed.add(b)
    return changed


def lay_shores(tiles, floors, cfg, only=None):
    """O976: the shore pieces of the O739 rule on every water tile (deep or ford) of the given floors that meets
    land, the coast of the sea included (before, the sea met the land with a plain cut). O980: the set of the tile's
    coast kind (sand, rock, earth, snow; shore_kind) where it meets a coast band or the mountain. only: those tiles
    alone -> water tiles changed"""
    shore, take, every = shore_sets(cfg)
    if not shore:
        return 0
    ids = shore_ids_all(cfg)
    n = 0
    for k in sorted(tiles if only is None else only):
        if k[2] not in floors:
            continue
        t = tiles[k]
        if t.get('ground') not in take:
            continue
        want = shore_want(tiles, k, every, shore_set_of(tiles, k, shore))
        have = [i for i, _a in t['items'] if i in ids]
        if have == want:
            continue
        t['items'] = [(i, {}) for i in want] + [it for it in t['items'] if it[0] not in ids]
        n += 1
    return n


MOUNTAIN = 919   # O976: the mountain ground draws one tile up and left: its south-east neighbour draws its square


def mountain_edge(surf):
    """the edge pieces of the mountain (the gravel of its rule) {name: id}"""
    rule = surf.rules.get(surf.fam.get(MOUNTAIN)) or {}
    return surf.pieces.get(rule.get('*')) or {}


def mountain_cut(tiles, k, edge_ids):
    """True when the mountain tile k shows the black: the tile south-east of it is no mountain and carries no mountain
    edge piece (the piece draws the mountain's corner up and left of it, as the mountain does)"""
    t = tiles.get((k[0] + 1, k[1] + 1, k[2]))
    if t is None:
        return True
    return t.get('ground') != MOUNTAIN and not any(i in edge_ids for i, _a in t['items'])


def mountain_want(tiles, q, ps):
    """O980: the mountain edge pieces {id} tile q should carry, when it draws a mountain's square: q is no mountain and
    a mountain lies north, west or north-west of it (the 2 x 2 piece of q draws those three squares); the names by the
    border rule over its 8 neighbours. Empty when q draws no mountain square"""
    import map_tile_rules as MR

    def mt(dx, dy):
        return (tiles.get((q[0] + dx, q[1] + dy, q[2])) or {}).get('ground') == MOUNTAIN
    t = tiles.get(q)
    if t is None or t.get('ground') == MOUNTAIN or not (mt(0, -1) or mt(-1, 0) or mt(-1, -1)):
        return set()
    names = MR.border_pieces(mt(0, -1), mt(1, 0), mt(0, 1), mt(-1, 0), mt(1, -1), mt(-1, -1), mt(1, 1), mt(-1, 1))
    return {ps[n] for n in names if n in ps}


def cover_mountain(surf, tiles, floors):
    """O976: the mountain round a dungeon's frame and its walls (the hill, O974) showed a black row above every wall:
    the frame tiles take no border, so nothing drew the mountain's square. O980: a mountain square is drawn by the
    pieces of the three tiles east, south and south-east of it (a 2 x 2 piece draws up and left); O976 gave only the
    south-east one its pieces, and where a dungeon wall's corner met the gravel a small black triangle stayed (the
    wall tile east or south of the mountain carried no piece). Every tile that draws a mountain square (mountain_want)
    takes the pieces of the border rule it lacks, walls and water included -> tiles changed"""
    ps = mountain_edge(surf)
    if not ps:
        return 0
    todo = set()
    for k, t in tiles.items():
        if k[2] in floors and t.get('ground') == MOUNTAIN:
            for dx, dy in ((1, 0), (0, 1), (1, 1)):
                q = (k[0] + dx, k[1] + dy, k[2])
                if q in tiles:
                    todo.add(q)
    n = 0
    for q in sorted(todo):
        t = tiles[q]
        have = {i for i, _a in t['items']}
        add = sorted(mountain_want(tiles, q, ps) - have)
        if add:
            t['items'] = [(i, {}) for i in add] + t['items']
            n += 1
    return n


def sky_void_ground(fam):
    """the ground of the Sky's void: the kit void where the families hold it (pair 104 on), else the O857 void"""
    for name in ('kit_void', 'sky_void'):
        rows = (fam.get(name) or {}).get('grounds') or []
        if rows and isinstance(rows[0][0], int):
            return rows[0][0]
    return None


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


CAVE_TRIES = 30         # O1110: places round a hunt's rim tried for its cave after the first five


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
    every = (inner, outer)
    inner = [t for t in inner if clear_below(t)]
    outer = [t for t in outer if clear_below(t)]
    c = WG.box_center((bx1, by1, bx2, by2))
    outer.sort(key=lambda t: (max(abs(t[0] - c[0]) - (bx2 - bx1) // 2, abs(t[1] - c[1]) - (by2 - by1) // 2), t))
    lb = 'cave'
    if 'cave' not in cat['biomes']:
        lb = WG.THEMES[theme]['link']
    pid = ('%s_way' % area['id'])[:40]
    picks = [(outer[ia], min(inner, key=lambda t: ((t[0] - outer[ia][0]) ** 2 + (t[1] - outer[ia][1]) ** 2, t))
              if ib == 0 else inner[ib])
             for ia, ib in ((0, 0), (5, 3), (15, 10), (40, 25), (80, 60)) if ia < len(outer) and ib < len(inner)]
    # O1110: a large hunt has floors below most of its box and the five tries all met them: then the places round the
    # whole rim, each with the nearest place inside, the shortest caves first; off the floor below by 6 tiles then
    near_in, near_out = ([t for t in ts if clear_below(t, 6)] for ts in every)
    if near_in and near_out:
        more = {}
        for a in near_out:
            b = min(near_in, key=lambda t: ((t[0] - a[0]) ** 2 + (t[1] - a[1]) ** 2, t))
            d = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
            cell = (a[0] // 12, a[1] // 12)
            if cell not in more or (d, a) < more[cell][:2]:
                more[cell] = (d, a, b)
        picks += [(a, b) for _d, a, b in sorted(more.values())[:CAVE_TRIES]]
    for tri, (a, b) in enumerate(picks):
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
def act_passage(tiles, walk, owner, grid, a_idx, b_idx, near, land_ai, land_b=None):
    """the open passage across the ridge between act a's land and act b's (owner 2026-12-11: no gate, no seal, every
    act open on foot), with the sign of act b's entry -> dict(at, frm, to, tiles, way, sign) or None"""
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
    found = []      # (the nearest crossing first)
    pocket, open_ = set(), set()

    def cut_off(ks):
        """O1083: the walkable tiles of ks that lie in a pocket of fewer than PASS_POCKET tiles (the hill of the Faceless
        Throne closed one round 24 tiles, the passage to the Reaches began there and no one could reach them)"""
        for s in ks:
            if s in pocket or s in open_:
                continue
            seen, st = {s}, [s]
            while st and len(seen) < PASS_POCKET:
                x, y, z = st.pop()
                for dx, dy in D8:
                    q = (x + dx, y + dy, z)
                    if q in walk and q not in seen:
                        seen.add(q)
                        st.append(q)
            (pocket if len(seen) < PASS_POCKET else open_).update(seen)
        return pocket
    for r_, c_ in order[:PASS_TRIES]:
        cx, cy = c_ + grid.x1, r_ + grid.y1
        starts = [(cx + dx, cy + dy, z0) for dx in range(-8, 9) for dy in range(-8, 9)
                  if grid.kind_at(cx + dx, cy + dy) == 2 and grid.label_at(cx + dx, cy + dy) == a_idx
                  and (cx + dx, cy + dy, z0) in walk]
        goal = {(cx + dx, cy + dy, z0) for dx in range(-8, 9) for dy in range(-8, 9)
                if grid.kind_at(cx + dx, cy + dy) == 2 and grid.label_at(cx + dx, cy + dy) == b_idx
                and (cx + dx, cy + dy, z0) in walk}
        starts = [k for k in starts if k not in cut_off(starts)]
        goal -= cut_off(goal)
        if not starts or not goal:
            continue

        def passable(k):
            return grid.kind_at(k[0], k[1]) == 3 and abs(k[0] - cx) <= 9 and abs(k[1] - cy) <= 9
        way = bfs_path(sorted(starts), goal, passable, 30)
        if not way or len(way) < 4:
            continue
        mid = way[1:-1]
        found.append((len(found), way))
        break
    if not found:
        return None
    _n, way = min(found)
    mid = way[1:-1]
    gi = len(mid) // 2
    g = mid[gi]
    ground = tiles[way[0]]['ground']
    cut, b_side = [], set(way[gi + 2:])
    for i, k in enumerate(mid):
        cut.append(k)
        p, q = way[i], way[i + 2]
        sd = (1, 0) if p[0] == q[0] else (0, 1)
        for s in range(-PASS_HALF, PASS_HALF + 1):
            s2 = (k[0] + sd[0] * s, k[1] + sd[1] * s, z0)
            if s and grid.kind_at(s2[0], s2[1]) == 3 and s2 not in cut:
                cut.append(s2)
                if i > gi:
                    b_side.add(s2)
    for k in cut:
        tiles[k] = dict(ground=ground, items=[], flags=0)
        owner[k] = land_b if (k in b_side and land_b is not None) else land_ai
        grid.kind[k[1] - grid.y1, k[0] - grid.x1] = 5
        walk.add(k)
    # a clearing at both ends: no grove tree of the land stands within PASS_CLEAR of the passage's ends
    grove = getattr(grid, 'grove', set())
    for end in (way[0], way[-1]):
        for dx in range(-PASS_CLEAR, PASS_CLEAR + 1):
            for dy in range(-PASS_CLEAR, PASS_CLEAR + 1):
                k = (end[0] + dx, end[1] + dy, z0)
                if dx * dx + dy * dy <= PASS_CLEAR * PASS_CLEAR and k in grove and k not in walk and k in tiles \
                        and grid.kind_at(k[0], k[1]) == 2 and grid.label_at(k[0], k[1]) == grid.label_at(end[0], end[1]):
                    tiles[k]['items'] = []
                    walk.add(k)
                    grove.discard(k)
    # the sign of act b's entry: on its land within 4 tiles of the passage's end, every tile round it walkable
    sign, wend, on_way = None, way[-1], set(way) | set(cut)

    def stands(k, whole):
        """k can carry the sign: whole = every tile round it is walkable; else the walkable ones round it stay joined
        without it, so the sign closes no way"""
        if not (k in walk and k not in on_way and grid.kind_at(k[0], k[1]) == 2 and grid.label_at(k[0], k[1]) == b_idx
                and not tiles[k]['items']):
            return False
        ring = {(k[0] + dx, k[1] + dy) for dx, dy in D8 if (k[0] + dx, k[1] + dy, z0) in walk}
        if whole or not ring:
            return len(ring) == 8
        st = [min(ring)]
        seen = set(st)
        while st:
            x, y = st.pop()
            for dx, dy in D8:
                q = (x + dx, y + dy)
                if q in ring and q not in seen:
                    seen.add(q)
                    st.append(q)
        return len(seen) == len(ring)
    # O1194: where the land is narrow at the passage's end, no tile had eight free ones round it and the entry got no sign
    for reach, whole in ((4, True), (6, False)):
        near0 = sorted(((dx, dy) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)
                        if 4 <= dx * dx + dy * dy <= reach * reach), key=lambda d: (d[0] * d[0] + d[1] * d[1], d))
        sign = next((k for k in ((wend[0] + dx, wend[1] + dy, z0) for dx, dy in near0) if stands(k, whole)), None)
        if sign:
            tiles[sign]['items'].append((ACT_SIGN, {}))
            walk.discard(sign)
            break
    return dict(at=g, frm=way[gi], to=way[gi + 2], tiles=cut, way=way, sign=sign)


# ================================================================================================= roads
ROAD_BEND = 7.0             # a road step costs up to this much more where the bend noise is high: roads curve (O976)
ROAD_SWING = (0.18, 0.34)   # a long road passes a point off its straight line by this share of its length (O976)
ROAD_SWING_MIN = 24         # roads this long or longer swing
ROAD_WIDTH = (1, 3)         # a road is 1-3 tiles wide along its length, by a slow wave (O976; O972: 2 everywhere)


def road_noise(grid, seed):
    """the bend field of one grid (0..1): a road avoids its high ground, so it winds between them (O976)"""
    import numpy as np
    f = getattr(grid, 'bend', None)
    if f is None:
        xs, ys = np.arange(grid.x1, grid.x1 + grid.W), np.arange(grid.y1, grid.y1 + grid.H)
        f = np.clip(0.5 + 0.5 * noise_field(WG.sub_seed(seed, 'road-bend-%d' % grid.ci), xs, ys, 1.8), 0.0, 1.0)
        grid.bend = f
    return f


def road_way(walk, grid, a, b, act_idx, road, limit=2400, bend=None):
    """A* over the act's open land (4-way) from a to b; road tiles cost less (roads merge); with `bend` (a field of
    road_noise) a step costs more on its high ground, so the road winds (O976) -> [tiles] or None"""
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
            if bend is not None and nb not in road and grid.inside(nb[0], nb[1]):
                c += bend[nb[1] - grid.y1, nb[0] - grid.x1] * ROAD_BEND
            if c < dist.get(nb, 1 << 30):
                dist[nb] = c
                prev[nb] = t
                heapq.heappush(heap, (c + h(nb), c, nb))
    return None


def lay_roads(surf, tiles, walk, grid, act_idx, nodes, grounds, rng, sides, seed=None):
    """roads of one act on its land: the shortest tree over the nodes (openings, gate ends), then `sides` side paths
    that end in the land -> dict(tiles, roads, sides). With a seed (O976) the roads bend: a long one passes a point off
    its straight line, the steps avoid the high ground of a noise field, and the width wanders 1-3 tiles"""
    road = set()
    nodes = sorted(set(nodes))
    if len(nodes) < 2:
        return dict(tiles=0, roads=0, sides=0, road=road)
    bend = road_noise(grid, seed) if seed is not None else None
    joined = [nodes[0]]
    rest = nodes[1:]
    roads = 0
    spine = []

    def ok_land(k):
        return k in walk and grid.kind_at(k[0], k[1]) == 2 and grid.label_at(k[0], k[1]) == act_idx

    def swing_point(u, v):
        """a land tile off the line u - v by a share of its length, or None"""
        dx, dy = v[0] - u[0], v[1] - u[1]
        n = math.hypot(dx, dy)
        if n < ROAD_SWING_MIN:
            return None
        px, py = -dy / n, dx / n
        side = 1 if rng.random() < 0.5 else -1
        for share in (rng.uniform(*ROAD_SWING), ROAD_SWING[0], ROAD_SWING[0] / 2):
            t = rng.uniform(0.35, 0.65)
            for sgn in (side, -side):
                mx = int(round(u[0] + dx * t + px * n * share * sgn))
                my = int(round(u[1] + dy * t + py * n * share * sgn))
                for r in range(0, 4):
                    for ox in range(-r, r + 1):
                        for oy in (-r, r) if abs(ox) != r else range(-r, r + 1):
                            k = (mx + ox, my + oy, u[2])
                            if ok_land(k):
                                return k
        return None
    while rest:
        best = min(((u, v) for u in joined for v in rest),
                   key=lambda uv: (abs(uv[0][0] - uv[1][0]) + abs(uv[0][1] - uv[1][1]), uv))
        rest.remove(best[1])
        joined.append(best[1])
        way = None
        if bend is not None:
            m = swing_point(best[0], best[1])
            if m is not None:
                w1 = road_way(walk, grid, best[0], m, act_idx, road, bend=bend)
                w2 = road_way(walk, grid, m, best[1], act_idx, road, bend=bend) if w1 else None
                if w1 and w2:
                    way = w1 + w2[1:]
            if way is None:
                way = road_way(walk, grid, best[0], best[1], act_idx, road, bend=bend)
        if not way:
            way = road_way(walk, grid, best[0], best[1], act_idx, road)
        if not way:
            continue
        roads += 1
        spine.append(way)
        if bend is None:
            for i, k in enumerate(way):
                road.add(k)
                if i + 1 < len(way):
                    n = way[i + 1]
                    s2 = (k[0] + (1 if n[0] == k[0] else 0), k[1] + (1 if n[1] == k[1] else 0), k[2])
                    if s2 in walk and grid.kind_at(s2[0], s2[1]) == 2 and grid.label_at(s2[0], s2[1]) == act_idx:
                        road.add(s2)
        else:
            ph, fr = rng.random() * 6.283, 0.06 + rng.random() * 0.08
            for i, k in enumerate(way):
                road.add(k)
                a_ = way[max(0, i - 2)]
                b_ = way[min(len(way) - 1, i + 2)]
                vx, vy = b_[0] - a_[0], b_[1] - a_[1]
                # across the walk: the other axis of the local heading (both when it runs diagonal)
                across = [(0, 1)] if abs(vx) > abs(vy) else [(1, 0)] if abs(vy) > abs(vx) else [(1, 0), (0, 1)]
                w = int(round(2 + math.sin(i * fr + ph) * 1.2))
                w = max(ROAD_WIDTH[0], min(ROAD_WIDTH[1], w))
                offs = {1: (), 2: (1,), 3: (-1, 1)}[w]
                for ax, ay in across:
                    for o in offs:
                        s2 = (k[0] + ax * o, k[1] + ay * o, k[2])
                        if ok_land(s2):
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


# ================================================================================================= dressing
DRESS_WALK = (0.06, 0.20)   # O976: share of open land tiles with a walkable piece of the nearest zone's decoration
DRESS_BLOCK = (0.015, 0.06) # and with a lone blocking piece (rocks, plants, props), never two side by side
DRESS_LIGHT = 11            # dark biomes: a light piece at least in every cell of this many tiles a side
DRESS_SAME = 3              # never the same piece twice this near (Chebyshev): no repeated single prop
DRESS_MIN_IDS = 4           # a zone with fewer distinct pieces than this borrows the theme's land kit
DARK_THEMES = ('hell',)
DARK_KINDS = ('cave', 'dungeon')
LIGHT_FALLBACK = {'hell': ('coal_basin', 'lava_holes'), 'sky': ('big_coal_basin',), 'earth': ('coal_basin',)}


def dress_kit(area, z0, exclude, surf_fam):
    """the decoration a zone itself carries on its surface floor, as weights: walkable pieces on its walkable tiles
    and blocking ones on the tiles beside them, items with attributes, walls, borders, grounds and one-offs left out
    -> dict(walk {id: n}, block {id: n}, rate_walk, rate_block)"""
    res = area['res']
    walk = res['walk']
    pz = res.get('pz') or set()
    skip = set()
    for r in res.get('buildings') or ():
        skip.update(r['foot'])
        skip.update(r.get('outside') or ())
    for key in ('chests', 'teleports', 'links'):
        for c in res.get(key) or ():
            at = c.get('at') if isinstance(c, dict) else None
            if at:
                skip.add(tuple(at[:3]))
    wc, bc = {}, {}
    nw = 0
    for k, t in res['tiles'].items():
        if k[2] != z0 or k in skip or k in pz:
            continue
        on = k in walk
        if on:
            nw += 1
        elif not any((k[0] + dx, k[1] + dy, k[2]) in walk for dx, dy in D4):
            continue
        for i, a in t['items']:
            if a or i in exclude or i in surf_fam:
                continue
            c = wc if on else bc
            c[i] = c.get(i, 0) + 1
    wc = {i: n for i, n in wc.items() if n >= 2}
    bc = {i: n for i, n in bc.items() if n >= 2}
    nw = max(nw, 1)
    return dict(walk=wc, block=bc, rate_walk=sum(wc.values()) / float(nw), rate_block=sum(bc.values()) / float(nw))


def _weighted(rng, counts, avoid):
    ids = sorted(i for i in counts if i not in avoid)
    if not ids:
        return None
    tot = sum(counts[i] for i in ids)
    r = rng.random() * tot
    for i in ids:
        r -= counts[i]
        if r <= 0:
            return i
    return ids[-1]


def dress_land(tiles, walk, grid, areas, act_zones, theme, seed, exclude, surf_fam, keep, road):
    """O976: the land between the zones takes the decoration kit of its nearest zone (same act first) at that zone's
    density: walkable pieces, lone blocking pieces that never touch another blocker (the land stays joined), a light in
    every DRESS_LIGHT cell of a dark biome; never the same piece twice within DRESS_SAME tiles.
    act_zones {act index: [(area index, dark)]} -> dict(walk, block, light)"""
    import area_plan_decor as D
    z0 = grid.z
    groups = D.kits()['groups']
    lights = {i for g in groups.values() if g.get('light') for i in g['ids']}
    blk, spr = LAND_KIT.get(theme, LAND_KIT['earth'])
    theme_block = {i: 2 for g in blk if g in groups for i in groups[g]['ids'] if i not in STAIR_LIKE}
    theme_walk = {i: 2 for g in spr if g in groups for i in groups[g]['ids']}
    fall_light = [i for g in LIGHT_FALLBACK.get(theme, ()) if g in groups for i in groups[g]['ids']]
    kits = {}
    for L, zs in act_zones.items():
        for ai, dark in zs:
            if ai in kits:
                continue
            kit = dress_kit(areas[ai], z0, exclude, surf_fam)
            if len(kit['walk']) < DRESS_MIN_IDS:
                for i, n in theme_walk.items():
                    kit['walk'].setdefault(i, n)
            if len(kit['block']) < DRESS_MIN_IDS:
                for i, n in theme_block.items():
                    kit['block'].setdefault(i, n)
            kit['lights'] = {i: n for i, n in list(kit['walk'].items()) + list(kit['block'].items()) if i in lights}
            if dark and not kit['lights']:
                kit['lights'] = {i: 1 for i in fall_light}
            kit['dark'] = dark
            box = None
            keys = [k for k in areas[ai]['res']['walk'] if k[2] == z0]
            if keys:
                box = (min(k[0] for k in keys), min(k[1] for k in keys), max(k[0] for k in keys), max(k[1] for k in keys))
            kit['box'] = box
            kits[ai] = kit
    every = [ai for ai in kits if kits[ai]['box']]
    if not every:
        return dict(walk=0, block=0, light=0)

    def nearest(x, y, L):
        pool = [ai for ai, _d in act_zones.get(L, ()) if kits.get(ai, {}).get('box')] or every
        best, bd = None, 1e18
        for ai in pool:
            b = kits[ai]['box']
            dx = max(b[0] - x, 0, x - b[2])
            dy = max(b[1] - y, 0, y - b[3])
            d = dx * dx + dy * dy
            if d < bd or (d == bd and ai < best):
                best, bd = ai, d
        return best
    placed = {}            # (x, y) -> id
    blocked = set()

    def near_same(x, y, i, r):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if placed.get((x + dx, y + dy)) == i:
                    return True
        return False

    def free(k):
        t = tiles.get(k)
        return (t is not None and k in walk and k not in road and k not in keep and grid.kind_at(k[0], k[1]) == 2
                and all(i in exclude for i, _a in t['items']))
    import numpy as np
    ys_, xs_ = np.nonzero(grid.kind == 2)
    cand = sorted((int(c) + grid.x1, int(r) + grid.y1) for r, c in zip(ys_.tolist(), xs_.tolist()))
    rng = random.Random(WG.sub_seed(seed, 'dress-%d' % grid.ci))
    n_walk = n_block = n_light = 0
    near_road = set()
    for k in road:
        if k[2] == z0:
            for dx, dy in D8:
                near_road.add((k[0] + dx, k[1] + dy))
    # the lights of the dark biomes first: one in every DRESS_LIGHT cell, on a blocking spot (a basin, a crystal)
    cells = {}
    for (x, y) in cand:
        cells.setdefault((x // DRESS_LIGHT, y // DRESS_LIGHT), []).append((x, y))
    for cell in sorted(cells):
        spots = cells[cell]
        x, y = spots[len(spots) // 2]
        L = grid.label_at(x, y)
        ai = nearest(x, y, L)
        kit = kits[ai]
        if not kit['dark'] or not kit['lights']:
            continue
        for _try in range(6):
            x, y = spots[rng.randrange(len(spots))]
            k = (x, y, z0)
            if (x, y) in near_road or not free(k) or not all((x + dx, y + dy, z0) in walk and (x + dx, y + dy) not in blocked
                                                               for dx, dy in D8):
                continue
            i = _weighted(rng, kit['lights'], ())
            tiles[k]['items'].append((i, {}))
            walk.discard(k)
            blocked.add((x, y))
            placed[(x, y)] = i
            n_light += 1
            break
    for (x, y) in cand:
        k = (x, y, z0)
        if (x, y) in placed or not free(k):
            continue
        L = grid.label_at(x, y)
        ai = nearest(x, y, L)
        kit = kits[ai]
        h = ((x * 73856093) ^ (y * 19349663) ^ (seed or 0)) & 0xffffff
        pb = min(DRESS_BLOCK[1], max(DRESS_BLOCK[0], kit['rate_block']))
        pw = min(DRESS_WALK[1], max(DRESS_WALK[0], kit['rate_walk']))
        u = (h % 10007) / 10007.0
        if u < pb and (x, y) not in near_road and kit['block'] \
                and all((x + dx, y + dy, z0) in walk and (x + dx, y + dy) not in blocked for dx, dy in D8):
            avoid = {placed[(x + dx, y + dy)] for dx in range(-DRESS_SAME, DRESS_SAME + 1)
                     for dy in range(-DRESS_SAME, DRESS_SAME + 1) if (x + dx, y + dy) in placed}
            i = _weighted(rng, kit['block'], avoid)
            if i is not None:
                tiles[k]['items'].append((i, {}))
                walk.discard(k)
                blocked.add((x, y))
                placed[(x, y)] = i
                n_block += 1
                continue
        if u < pb + pw and kit['walk']:
            avoid = {placed[(x + dx, y + dy)] for dx in range(-DRESS_SAME, DRESS_SAME + 1)
                     for dy in range(-DRESS_SAME, DRESS_SAME + 1) if (x + dx, y + dy) in placed}
            i = _weighted(rng, kit['walk'], avoid)
            if i is not None:
                tiles[k]['items'].append((i, {}))
                placed[(x, y)] = i
                n_walk += 1
    return dict(walk=n_walk, block=n_block, light=n_light)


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
