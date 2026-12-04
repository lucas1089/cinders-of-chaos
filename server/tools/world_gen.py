#!/usr/bin/env python3
"""World generator: a whole world map from one spec (O855; server/README.md "World generator (O855)", docs/MAP_GUIDE.md).

usage: python3 -I server/tools/world_gen.py SPEC.json --out DIR [--seed N] [--profile P.json] [--client-pair N]
                                            [--items-xml ITEMS.xml] [--no-audit] [--quiet] [--progress]

A world spec (tools/areaplan/world/schema.json, example tools/areaplan/world/examples/three_realms.json) names the
continents. Each continent is a land mass of its own, laid out on a grid of slots and separated from the next one by
open sea (void):
  * one city (an area plan of the planner, O515 buildings): a temple, a depot, shops and houses round a protection-zone
    plaza, and a teleport room (a pz zone) whose portals lead to every hunt of the continent and to the sewer;
  * a sewer under the city (its own plan one floor down), joined to the plaza by a hole and a ladder;
  * N hunts, each a compiled area plan (caves, plateaus O744, water O739, lava by the theme's biomes), with a level band
    that rises with the distance from the city and monsters of our pool for that band (area_plan_core.monsters, theme
    words first);
  * a hunt graph (connected, every hunt degree 1-3) whose edges are walked on foot: each edge is a cave one floor below
    the two hunts (a compiled plan of the theme's link biome), entered by a hole in one hunt and left by a ladder up into
    the other. Hunts of two continents are never joined;
  * a travel portal pair in every temple: the one way from one continent to the next.
Then the land: the rest of the continent's outline (seeded noise) on the surface floor is the city's rock.

Outputs in --out: <id>.otbm (house tiles with their house ids, the house doors' door ids, one town per continent with
its temple), <id>-spawn.xml, <id>-house.xml, <id>.json (manifest: continents, areas, hunt graph, links, portals, QA),
<id>-notes.txt (NPC spots, quest spots, teleport targets, links, art gaps). The same spec and seed give the same bytes.

QA (printed, in the manifest, exit 1 on an ERROR): every area compiles without a QA error; no two areas share a tile;
every walkable tile of a continent is reached from its temple (holes, ladders, stairs and portals of the map itself);
nothing of another continent is reached without the travel portals; the hunts of a continent reach each other on foot;
the map tile audit (audit_map_tiles.py rules, the generator's own item table as in audit_map_plans.py) and the house
audit (audit_houses.py) find nothing. Needs luajit (the area generator) and numpy (the audits).

--progress (O856, the map editor's File > New world): one line "PROGRESS cont=C/N stage=S k=K/M id=AREA" before each
area compiles (stages city, sewer, hunt, link), then merge, write and audit; the world is the same with or without it.

Beds: our tables know no engine bed. With --items-xml (the base server's items.xml) the stock bed pair (type bed,
partnerDirection south and its foot) goes in every house; without it the bed spot of each house is in the notes.
"""
import copy
import json
import math
import os
import random
import re
import struct
import sys
import tempfile
import xml.etree.ElementTree as ET
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import area_plan_decor as D  # noqa: E402
import areagen_export as AX  # noqa: E402

WORLD_DIR = os.path.join(HERE, 'areaplan', 'world')
SCHEMA_PATH = os.path.join(WORLD_DIR, 'schema.json')
PROFILE_DIR = os.path.join(HERE, 'areaplan', 'world_profiles')
SCHEMA_ID = 'chaos-world/1'

ATTR_HOUSEDOOR = 14          # OTBM item attribute: the door id of a house door (u8)
T_HOUSETILE, T_TOWNS, T_TOWN = 14, 12, 13

# ---- the themes: biomes of our catalogue (areaplan_build.lua catalogue) and the words that pick themed monsters
THEMES = {
    'earth': dict(city='forest', hunts=['forest', 'cave', 'swamp', 'crypt', 'marsh', 'catacomb_earth'],
                  sewer='catacomb_earth', link='cave', water=0.5, plateaus=0.35,
                  words=['wolf', 'bear', 'troll', 'orc', 'spider', 'bandit', 'goblin', 'boar', 'snake', 'beetle', 'rot',
                         'bog', 'swamp', 'root', 'thorn', 'stone', 'crocodile', 'were']),
    # the ruined heaven (owner 2026-12-04): pale marble and gold, rot, blood, war. No sky art yet: the O857 pair draws
    # it (families sky_marble, sky_rot, sky_blood, sky_cloud, sky_ash, sky_void); until then the stock white marble
    # white marble (407) of the halls, the pale snow field as the city's cloud ground and the existing halls, vaults and ice stand in (see `art` and the notes)
    'sky': dict(city='ice', hunts=['hall', 'vault', 'ice', 'abyss', 'sanctum', 'crypt'], sewer='crypt', link='hall',
                water=0.25, plateaus=0.3,
                words=['seraph', 'celestial', 'fallen', 'wraith', 'gargoyle', 'storm', 'wind', 'spirit', 'ghost', 'holy',
                       'wing', 'gold', 'marble', 'blood', 'ash', 'rot', 'banshee', 'angel'],
                art=dict(pair=97, biome='sky_ruin', families=['sky_marble', 'sky_rot', 'sky_blood', 'sky_cloud', 'sky_ash',
                                                              'sky_void'],
                         fallback_ground=407)),
    'hell': dict(city='waste', hunts=['lava', 'waste', 'cave', 'abyss', 'catacomb'], sewer='catacomb', link='lava',
                 water=0.0, plateaus=0.35,
                 words=['fire', 'demon', 'hell', 'ash', 'ember', 'lava', 'imp', 'brim', 'infernal', 'blaze', 'cinder',
                        'magma', 'burn', 'flay', 'pyr', 'skeleton', 'bone']),
}

DIRS = {'n': (0, -1), 'e': (1, 0), 's': (0, 1), 'w': (-1, 0)}
PLACE = {'n': 'north', 'e': 'east', 's': 'south', 'w': 'west'}


class WorldError(Exception):
    pass


# ================================================================================================= spec and profile
def load_schema():
    return json.load(open(SCHEMA_PATH, encoding='utf-8'))


def spec_errors(spec):
    out = ['%s: %s' % (p, m) for p, m in C.schema_errors(spec, load_schema(), 'world')]
    if out:
        return out
    ids = [c['id'] for c in spec['continents']]
    if len(set(ids)) != len(ids):
        out.append('world.continents: two continents share an id')
    for i, c in enumerate(spec['continents']):
        lo, hi = c['hunts']['level']
        if lo >= hi:
            out.append('world.continents[%d].hunts.level: the band %d-%d is upside down' % (i, lo, hi))
        cw, ch = c['city']['size']
        pw, ph = c['city'].get('plaza', [min(40, cw - 16), min(40, ch - 26)])
        if pw > cw - 12 or ph > ch - 22:
            out.append('world.continents[%d].city.plaza: %dx%d does not fit a %dx%d city with its teleport room'
                       % (i, pw, ph, cw, ch))
    return out


def _dig(d, *paths):
    """the first number found along any of the key paths (a learner's profile names its keys its own way)"""
    for path in paths:
        v = d
        for k in path:
            v = v.get(k) if isinstance(v, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return v
        if isinstance(v, dict):
            for k in ('median', 'p50', 'mean', 'value'):
                if isinstance(v.get(k), (int, float)):
                    return v[k]
    return None


def profile_knobs(profile):
    """the few numbers the generator takes from a world profile (O854 learner, server/tools/areaplan/world_profiles);
    every key is optional, a missing one keeps the built-in default"""
    if not profile:
        return {}
    k = {}
    v = _dig(profile, ('hunt', 'size'), ('hunts', 'size'), ('hunt_size',))
    if v and 30 <= v <= 200:
        k['hunt_size'] = int(v)
    v = _dig(profile, ('hunt', 'degree'), ('hunts', 'degree'), ('degree',), ('graph', 'degree'))
    if v and 1 <= v <= 3:
        k['loops'] = max(0.0, min(0.8, (v - 1.6) / 1.4 + 0.2))
    v = _dig(profile, ('hunt', 'corridor'), ('hunts', 'corridor_width'), ('corridor', 'width'), ('corridor_width',))
    if v and 1 <= v <= 6:
        k['corridor'] = int(round(v))
    v = _dig(profile, ('streets', 'width'), ('street', 'width'), ('street_width',))
    if v and 2 <= v <= 6:
        k['street'] = int(round(v))
    v = _dig(profile, ('links', 'spacing'), ('link', 'spacing'), ('link_spacing',))
    if v and 4 <= v <= 60:
        k['gap'] = int(v)
    v = _dig(profile, ('houses', 'size'), ('house', 'size'), ('house_size',))
    if v and 13 <= v <= 180:
        k['house_side'] = max(6, min(9, int(round(math.sqrt(v))) + 2))
    return k


def sub_seed(seed, key):
    return (zlib.crc32(key.encode()) ^ (seed * 2654435761)) % 1999999999 + 1


# ================================================================================================= layout
def continent_layout(spec, cont, idx, x0, y0, knobs):
    """the grid of slots: the city in the middle, the hunts grown out from it (connected without the city)"""
    n = cont['hunts']['count']
    cols = int(math.ceil(math.sqrt(n + 1)))
    rows = int(math.ceil((n + 1) / float(cols)))
    if cols * rows - 1 < n:
        rows += 1
    hw, hh = cont['hunts']['size']
    if knobs.get('hunt_size') and 'size' not in cont['hunts'].get('_given', ()):
        pass
    cw, ch = cont['city']['size']
    gap = cont['hunts'].get('gap', knobs.get('gap', 16))
    pw, ph = max(hw, cw) + gap, max(hh, ch) + gap
    coast = cont.get('coast', 24)
    city = (cols // 2, rows // 2)
    rng = random.Random(sub_seed(spec['_seed'], cont['id'] + ':grid'))
    adj = lambda s: [(s[0] + dx, s[1] + dy) for dx, dy in DIRS.values()
                     if 0 <= s[0] + dx < cols and 0 <= s[1] + dy < rows and (s[0] + dx, s[1] + dy) != city]
    md = lambda s: abs(s[0] - city[0]) + abs(s[1] - city[1])
    first = sorted(adj(city), key=lambda s: (md(s), rng.random()))[0]
    chosen = [first]
    while len(chosen) < n:
        front = sorted({f for s in chosen for f in adj(s) if f not in chosen}, key=lambda s: (md(s), rng.random()))
        if not front:
            raise WorldError('continent %s: %d hunts do not fit its grid' % (cont['id'], n))
        chosen.append(front[0])

    def box(slot, w, h):
        bx = x0 + coast + slot[0] * pw + (pw - w) // 2
        by = y0 + coast + slot[1] * ph + (ph - h) // 2
        return (bx, by, bx + w - 1, by + h - 1)
    return dict(cols=cols, rows=rows, city=city, slots=chosen, pitch=(pw, ph), coast=coast,
                rect=(x0, y0, x0 + 2 * coast + cols * pw - 1, y0 + 2 * coast + rows * ph - 1),
                city_box=box(city, cw, ch), hunt_boxes=[box(s, hw, hh) for s in chosen])


def hunt_graph(slots, rng, loops):
    """edges between grid neighbours: a spanning tree (degree at most 3) plus extra edges (cycles) by `loops`"""
    n = len(slots)
    index = {s: i for i, s in enumerate(slots)}
    nb = {i: [index[(s[0] + dx, s[1] + dy)] for dx, dy in DIRS.values() if (s[0] + dx, s[1] + dy) in index]
          for i, s in enumerate(slots)}
    deg = [0] * n
    edges = set()
    inside = {0}
    while len(inside) < n:
        cand = sorted((a, b) for a in inside for b in nb[a] if b not in inside and deg[a] < 3)
        if not cand:
            raise WorldError('no spanning tree of degree 3 or less over the hunt grid')
        a, b = cand[rng.randrange(len(cand))]
        edges.add((min(a, b), max(a, b)))
        deg[a] += 1
        deg[b] += 1
        inside.add(b)
    rest = sorted({(min(a, b), max(a, b)) for a in nb for b in nb[a]} - edges)
    rng.shuffle(rest)
    for a, b in rest:
        if deg[a] < 3 and deg[b] < 3 and rng.random() < loops:
            edges.add((a, b))
            deg[a] += 1
            deg[b] += 1
    return sorted(edges), deg


def graph_dist(n, edges, root=0):
    adj = {i: [] for i in range(n)}
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    dist, q = {root: 0}, [root]
    while q:
        a = q.pop(0)
        for b in adj[a]:
            if b not in dist:
                dist[b] = dist[a] + 1
                q.append(b)
    return dist


def level_bands(lo, hi, n):
    """n bands rising from lo to hi (geometric), each inside one tier or two neighbouring ones"""
    tiers = C.tiers()
    out = []
    for r in range(n):
        a = int(round(lo * (hi / float(lo)) ** (r / float(n))))
        b = int(round(lo * (hi / float(lo)) ** ((r + 1) / float(n))))
        b = max(b, a + 5)
        while len(C.tier_window(a, b)[0]) > 2:
            b -= max(1, (b - a) // 8)
        out.append([max(tiers[0][0], a), b])
    return out


def pick_monsters(band, words, rng, k=2, taken=()):
    _t, plo, phi = C.tier_window(*band)
    # a titled name ("X the Y") is a named foe of some content (a boss of a pinnacle or a quest), not a pack monster
    pool = [m for m in C.monsters().values() if m['level'] and not m['boss'] and plo <= m['level'] <= phi
            and not re.search(r'\bthe\b', m['name'], re.I)]
    mid = (band[0] + band[1]) / 2.0
    themed = lambda m: any(w in m['name'].lower() for w in words)
    pool.sort(key=lambda m: (m['name'] in taken, not themed(m), abs(m['level'] - mid), m['name']))
    top = pool[:max(k, 6)]
    if len(top) < k:
        raise WorldError('band %d-%d: fewer than %d monsters in our pool' % (band[0], band[1], k))
    return [m['name'] for m in rng.sample(top, k)]


# ================================================================================================= plans
def biome_for(theme, cont, cat, client_pair, kind, rng):
    """the biome of a city, hunt, sewer or link of a continent; the theme's art gate (the Sky's O857 pair) first"""
    art = cont.get('art', theme.get('art'))
    gaps = []
    if art:
        if client_pair is not None and client_pair >= art['pair'] and art['biome'] in cat['biomes']:
            return art['biome'], gaps
        gaps.append('the %s theme art (biome %s, families %s) needs client pair %d and the areagen families; the '
                    'stock grounds stand in (ground %s)' % (cont['theme'], art['biome'], ', '.join(art['families']),
                                                           art['pair'], art.get('fallback_ground')))
    if kind == 'hunt':
        names = cont['hunts'].get('biomes') or theme['hunts']
        return names[rng.randrange(len(names))], gaps
    return cont.get(kind, {}).get('biome') if isinstance(cont.get(kind), dict) and cont[kind].get('biome') else \
        (cont.get('link_biome') if kind == 'link' and cont.get('link_biome') else theme[kind]), gaps


PLAZA_HOLDS = 6        # buildings a 40 x 40 plaza takes (the village example holds 7 on 40 x 34; a ragged plaza less)
QUARTER_HOLDS = 4      # houses of one residential quarter
QUARTER_PLACES = ('east', 'west', 'southeast', 'southwest')


def city_plan(cont, box, z, biome, seed, knobs):
    """the plaza (temple, depot, shops, the first houses), the residential quarters (the other houses, QUARTER_HOLDS
    each) and the teleport room north of the plaza, all protection zones joined by streets"""
    cw, ch = cont['city']['size']
    pw, ph = cont['city'].get('plaza', [min(40, cw - 16), min(40, ch - 26)])
    shops, houses = cont['city'].get('shops', 2), cont['city'].get('houses', 4)
    side = knobs.get('house_side')
    street = knobs.get('street', 3)
    bl = [dict(id='temple', kind='temple', zone='plaza'), dict(id='depot', kind='depot', zone='plaza')]
    bl += [dict(id='shop_%d' % (i + 1), kind='shop', zone='plaza') for i in range(shops)]
    in_plaza = max(0, min(houses, PLAZA_HOLDS - len(bl)))
    nq = int(math.ceil((houses - in_plaza) / float(QUARTER_HOLDS)))
    zones = [dict(id='plaza', floor=1, shape='room', size=[pw, ph], place='center' if nq else 'south', role='camp', pz=True,
                  ragged=True),
             dict(id='tproom', floor=1, shape='room', size=[13, 9], place='north', role='camp', pz=True)]
    paths = [{'from': 'plaza', 'to': 'tproom', 'width': street, 'style': 'corridor'}]
    for q in range(nq):
        zones.append(dict(id='quarter_%d' % (q + 1), floor=1, shape='room', size=[30, 26], place=QUARTER_PLACES[q],
                          role='camp', pz=True, ragged=True))
        paths.append({'from': 'plaza', 'to': 'quarter_%d' % (q + 1), 'width': street, 'style': 'corridor'})
    for i in range(houses):
        zone = 'plaza' if i < in_plaza else 'quarter_%d' % ((i - in_plaza) // QUARTER_HOLDS + 1)
        h = dict(id='house_%d' % (i + 1), kind='house', zone=zone)
        if side:
            h['size'] = [side, side]
        bl.append(h)
    return dict(schema=C.SCHEMA_ID, id='%s_city' % cont['id'], name=cont['city'].get('name', cont['name'] + ' City'),
                biome=biome, size=[cw, ch], floors=1, level=[8, 40], seed=seed, repair_reach=True,
                origin=dict(x=box[0], y=box[1], z=z), decoration='normal', light='bright', zones=zones, paths=paths,
                buildings=bl, entry=dict(zone='plaza'), exit=dict(zone='plaza'))


def sewer_plan(cont, origin, biome, seed, band, monsters):
    w, h = cont.get('sewer', {}).get('size', [48, 36])
    zones = [dict(id='grate', floor=1, shape='room', size=[7, 7], at=[w // 2 - 3, h // 2 - 3], role='camp'),
             dict(id='west_drain', floor=1, size='medium' if w >= 48 else 'small', place='west'),
             dict(id='east_drain', floor=1, size='medium' if w >= 48 else 'small', place='east')]
    return dict(schema=C.SCHEMA_ID, id='%s_sewer' % cont['id'], name=cont['name'] + ' Sewer', biome=biome, size=[w, h],
                floors=1, level=band, seed=seed, repair_reach=True, origin=origin, zones=zones,
                paths=[{'from': 'grate', 'to': 'west_drain', 'width': 3, 'style': 'tunnel'},
                       {'from': 'grate', 'to': 'east_drain', 'width': 3, 'style': 'tunnel'}],
                spawns=[dict(zone='west_drain', monster=monsters[0], count=3, respawn=90),
                        dict(zone='east_drain', monster=monsters[1], count=3, respawn=90)],
                entry=dict(zone='grate'))


def hunt_plan(cont, k, box, z, biome, seed, band, monsters, links, exit_to, theme, rng, knobs, features=True, kind='cave'):
    """one hunt: a camp in the middle (the teleport lands there), a zone at each compass side (the link sides always),
    paths from the camp; floors 2: the deep floor holds the link zones, reached by stairs"""
    W, H = cont['hunts']['size']
    F = cont['hunts'].get('floors', 1)
    zw, zh = max(9, min(40, W // 4)), max(8, min(40, H // 4))
    width = knobs.get('corridor', 3)
    zones = [dict(id='camp', floor=1, shape='room', size='small', place='center', role='camp', pz=True)]
    paths, conns, spawns = [], [], []
    top_dirs = ['n', 'e', 's', 'w'] if F == 1 else [d for d in 'nesw' if d not in links][:2] or ['n']
    for d in top_dirs:
        zones.append(dict(id='f1_' + d, floor=1, size=[zw, zh], place=PLACE[d], ragged=True))
        paths.append({'from': 'camp', 'to': 'f1_' + d, 'width': width})
    if F == 2:
        zones.append(dict(id='deep', floor=2, size=[zw, zh], place='center'))
        conns.append({'type': 'stairs', 'from': 'f1_' + top_dirs[0], 'to': 'deep'})
        for d in sorted(set(links) | {'s'} if len(links) < 2 else set(links)):
            zones.append(dict(id='f2_' + d, floor=2, size=[zw, zh], place=PLACE[d], ragged=True))
            paths.append({'from': 'deep', 'to': 'f2_' + d, 'width': width})
    hunt_zones = [z_['id'] for z_ in zones if z_['id'] != 'camp']
    per = max(2, (zw * zh) // 45)
    for i, zid in enumerate(hunt_zones):
        spawns.append(dict(zone=zid, monster=monsters[i % len(monsters)], count=per, pack=2 if per >= 4 else 1,
                           respawn=90, spread=True))
    plan = dict(schema=C.SCHEMA_ID, id='%s_hunt_%02d' % (cont['id'], k + 1),
                name='%s Hunt %d' % (cont['name'], k + 1), biome=biome, size=[W, H], floors=F, level=band,
                seed=seed, repair_reach=True, origin=dict(x=box[0], y=box[1], z=z), zones=zones, paths=paths,
                spawns=spawns, entry=dict(zone='camp'), exit=dict(zone='camp', to=dict(x=exit_to[0], y=exit_to[1], z=exit_to[2])))
    if conns:
        plan['connections'] = conns
    if features:
        fz = [z_ for z_ in zones if z_['floor'] == 1 and z_['id'] != 'camp']
        if rng.random() < cont['hunts'].get('water', theme['water']) and fz and kind != 'dungeon':
            plan['water'] = dict(lakes=[dict(zone=fz[rng.randrange(len(fz))]['id'], radius=[2, 3])])
        if rng.random() < cont['hunts'].get('plateaus', theme['plateaus']) and zw >= 14 and zh >= 14 and kind != 'dungeon':
            pz_ = fz[rng.randrange(len(fz))]['id']
            plan['plateaus'] = dict(count=1, size=[8, min(12, min(zw, zh) - 4)], height=1, ramps=1, zones=[pz_])
    return plan


def link_plan(cont, pid, a, b, z, biome, seed, band):
    """the cave of one hunt graph edge, one floor below the hunts: an end room under the hole of each hunt"""
    x0 = min(a[0], b[0]) - 8
    y0 = min(a[1], b[1]) - 8
    W = max(24, abs(a[0] - b[0]) + 17)
    H = max(24, abs(a[1] - b[1]) + 17)
    za = [a[0] - x0 - 3, a[1] - y0 - 3]
    zb = [b[0] - x0 - 3, b[1] - y0 - 3]
    return dict(schema=C.SCHEMA_ID, id=pid, name='%s Passage' % cont['name'], biome=biome, size=[W, H], floors=1,
                level=band, seed=seed, repair_reach=True, origin=dict(x=x0, y=y0, z=z),
                zones=[dict(id='end_a', floor=1, shape='room', size='small', at=za, role='passage'),
                       dict(id='end_b', floor=1, shape='room', size='small', at=zb, role='passage')],
                paths=[{'from': 'end_a', 'to': 'end_b', 'width': 3, 'style': 'tunnel'}], entry=dict(zone='end_a'))


def shift_result(res, dx, dy):
    """the compiled area moved by dx, dy: every position of the parts the world reads (a teleport destination only when
    it lies in the area: the exit portal already names a world tile)"""
    inside = set(res['tiles']) | set(res['frame'])

    def sh(t):
        return (t[0] + dx, t[1] + dy, t[2])

    def deep(v):
        if isinstance(v, (tuple, list)) and len(v) == 3 and all(isinstance(q, int) for q in v) and tuple(v) in inside:
            return sh(v)
        if isinstance(v, dict):
            return {deep(k): deep(x) for k, x in v.items()}
        if isinstance(v, set):
            return {deep(x) for x in v}
        if isinstance(v, list):
            return [deep(x) for x in v]
        if isinstance(v, tuple):
            return tuple(deep(x) for x in v)
        return v
    out = dict(res)
    out['tiles'] = {sh(k): dict(t, items=[(i, dict(a, tele=sh(a['tele'])) if a.get('tele') and tuple(a['tele']) in inside else a)
                                         for i, a in t['items']]) for k, t in res['tiles'].items()}
    out['frame'] = {sh(k): t for k, t in res['frame'].items()}
    for key in ('walk', 'pz', 'footprint'):
        out[key] = {sh(t) for t in res[key]}
    out['arrival'] = sh(res['arrival'])
    out['origin'] = sh(res['origin'])
    out['spawns'] = [dict(s, x=s['x'] + dx, y=s['y'] + dy) for s in res['spawns']]
    out['npcs'] = [dict(n, x=n['x'] + dx, y=n['y'] + dy) for n in res['npcs']]
    out['boss'] = dict(res['boss'], x=res['boss']['x'] + dx, y=res['boss']['y'] + dy) if res['boss'] else None
    out['exit'] = deep(res['exit'])
    out['links'] = deep(res['links'])
    out['teleports'] = deep(res['teleports'])
    out['zrect'] = {z: (r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy, r[4]) for z, r in res['zrect'].items()}
    out['buildings'] = []
    for r in res['buildings']:
        r2 = {k: deep(v) for k, v in r.items()}
        r2['rect'] = (r['rect'][0] + dx, r['rect'][1] + dy, r['rect'][2] + dx, r['rect'][3] + dy, r['rect'][4])
        out['buildings'].append(r2)
    out['spawn_xml'] = PC.spawn_xml(out['spawns'], out['boss'], out['npcs'], out['walk'])
    return out


SEED_TRIES = 6
_audit_tables = {}


def area_audit(res):
    """the map tile audit over one compiled area with its frame (as audit_map_plans.py runs it): ['CODE x,y,z', ...];
    a seed whose area the audit faults is not taken"""
    import audit_map_plans as AMP
    import audit_map_tiles as A
    import otbm
    if 'cfg' not in _audit_tables:
        _audit_tables['cfg'] = A.read_lua_return_table(A.AREAGEN_CONFIG)
        _audit_tables['tables'] = A.load_tables()
    cfg = _audit_tables['cfg']
    tiles = dict(res['frame'])
    tiles.update(res['tiles'])
    portal = cfg['items']['portal']
    data = PC.otbm_bytes('audit', 'audit', 'audit', tiles, 'x-spawn.xml', 'x-house.xml')
    with tempfile.TemporaryDirectory(prefix='world_gen_') as tmp:
        path = os.path.join(tmp, 'a.otbm')
        with open(path, 'wb') as f:
            f.write(data)
        m = otbm.load_otbm(path)
    found = otbm.teleports(m, {portal})
    m._raw = None
    w = A.World(m, AMP.TableDB(tiles, cfg, D.kits(), portal), doors=(), teles={portal}, roofs=(), tables=_audit_tables['tables'])
    f = A.audit(w, teles_found=found)
    # BLOCKED_TELEPORT is left to the world audit: the exit portal of an area lands in another area (the teleport room)
    return [(c, r[:3], r[3]) for c in A.CODES if c != 'BLOCKED_TELEPORT' for r in f.rows(c)]


def drop_orphans(res, found):
    """remove the border pieces the audit calls orphans (a building's floor stamped over the higher ground they edged:
    the audit's own fix, fix-border); -> how many"""
    n = 0
    for code, pos, ids_text in found:
        t = res['tiles'].get(tuple(pos)) or res['frame'].get(tuple(pos))
        pid = int(ids_text.split(',')[0])
        if code == 'ORPHAN_BORDER' and t:
            before = len(t['items'])
            t['items'] = [it for it in t['items'] if it[0] != pid]
            n += before - len(t['items'])
    return n
COMPILE_AT = (14400, 14400)     # the planner compiles inside its content block; the world moves the result to its place


def compile_or_fail(plan, client_pair, log, tries=()):
    """compile the plan (its origin a world tile: compiled at COMPILE_AT, then moved); on a QA error retry with each
    plan change of `tries` (a function plan -> plan or None), then with up to SEED_TRIES other seeds (the outline and
    building checks of the planner hold a seed or refuse it; the next seed is as deterministic)"""
    last, fails = None, []
    last_try = tries[-1] if tries else (lambda p: p)
    reseed = tuple((lambda p, k=k: dict(p if k % 2 else last_try(p), seed=(p['seed'] + 7919 * k) % 1999999999 + 1))
                   for k in range(1, SEED_TRIES + 1))
    for change in (None,) + tuple(tries) + reseed:
        p = plan if change is None else change(copy.deepcopy(plan))
        if p is None:
            continue
        o = p['origin']
        q = dict(p, origin=dict(x=COMPILE_AT[0], y=COMPILE_AT[1], z=o['z']))
        try:
            res = PC.compile_plan(q, client_pair=client_pair)
        except PC.CompileError as e:
            last = str(e).splitlines()[:4]
            fails.append(last)
            continue
        errs = PC.qa_errors(res)
        if not errs:
            found = area_audit(res)
            for _round in range(3):
                if not found or any(c != 'ORPHAN_BORDER' for c, _p, _i in found) or not drop_orphans(res, found):
                    break
                found = area_audit(res)
            errs = ['%s %d,%d,%d' % ((c,) + tuple(pos)) for c, pos, _i in found[:3]]
        if not errs:
            return p, shift_result(res, o['x'] - COMPILE_AT[0], o['y'] - COMPILE_AT[1])
        last = errs[:4]
        fails.append(last)
    raise WorldError('area %s does not compile cleanly in %d tries: %s' % (
        plan['id'], len(fails), ' | '.join('; '.join(map(str, f[:2])) for f in fails)))


# ================================================================================================= tile helpers
def plain(tiles, t):
    return t in tiles and not tiles[t]['items']


SPECIAL = set()     # the floor changes and the portal (filled by build_world): no hole or ladder goes on or next to one


def free(tiles, t):
    """a tile with nothing special on it (walkable decoration such as a tuft may stay under a hole or a ladder)"""
    return t in tiles and not any(i in SPECIAL for i, _a in tiles[t]['items']) and tiles[t]['ground'] not in SPECIAL


def open_spot(res, t, ring=1):
    """t and every tile within `ring` are walkable and hold nothing special"""
    walk, tiles = res['walk'], res['tiles']
    for dx in range(-ring, ring + 1):
        for dy in range(-ring, ring + 1):
            n = (t[0] + dx, t[1] + dy, t[2])
            if n not in walk or not free(tiles, n):
                return False
    return True


def spawn_tiles(res):
    return {(s['x'], s['y'], s['z']) for s in res['spawns']}


def avoid_set(res):
    """the tiles a hole keeps off (and their neighbours): the arrival, the spawn points, the exit portal, the links"""
    out = {tuple(res['arrival'])}
    for s in res['spawns']:
        out.add((s['x'], s['y'], s['z']))
    if res.get('exit'):
        out.add(tuple(res['exit']['at']))
    for l in res['links']:
        out.update(tuple(t) for t in (l['hole'], l['landing'], l['up'], l.get('stair')) if t)
    return out


def joint_candidates(res, z, toward, used=()):
    """tiles of an area where a hole fits: bare, every neighbour bare and walkable, off the pz, spawns and specials,
    nearest `toward` first"""
    av = avoid_set(res) | set(used)
    out = []
    for t in res['walk']:
        if t[2] != z or t in res['pz'] or not open_spot(res, t):
            continue
        if any(max(abs(t[0] - a[0]), abs(t[1] - a[1])) <= 1 and a[2] == t[2] for a in av):
            continue
        out.append(t)
    out.sort(key=lambda t: ((t[0] - toward[0]) ** 2 + (t[1] - toward[1]) ** 2, t[1], t[0]))
    return out


def box_center(b):
    return ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)


def noise(seed):
    r = random.Random(seed)
    ph = [r.random() * 6.283 for _ in range(4)]
    fr = [0.031 + r.random() * 0.02, 0.083 + r.random() * 0.04]
    return lambda s: 0.5 + 0.3 * math.sin(s * fr[0] + ph[0]) + 0.2 * math.sin(s * fr[1] + ph[1])


# ================================================================================================= edges of the map
def map_edges(tiles, walk, ids):
    """the floor changes and portals of the tiles, as (from, to): what a player steps or is moved through"""
    hole, ladder, portal, up_n, up_w, down_g = ids
    edges = []
    for k in sorted(tiles):
        t = tiles[k]
        x, y, z = k
        if t['ground'] == down_g:
            below = tiles.get((x, y, z + 1))
            bi = {i for i, _a in below['items']} if below else set()
            edges.append((k, (x, y + 1, z + 1) if up_n in bi else (x + 1, y, z + 1) if up_w in bi else (x, y, z + 1)))
        for iid, a in t['items']:
            if iid == portal and a.get('tele'):
                edges.append((k, tuple(a['tele'])))
            elif iid == hole:
                edges.append((k, (x, y, z + 1)))
            elif iid == ladder:
                for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (-1, 1), (1, 1), (-1, -1), (1, -1)):
                    if (x + dx, y + dy, z - 1) in walk:
                        edges.append((k, (x + dx, y + dy, z - 1)))
                        break
            elif iid == up_n:
                edges.append((k, (x, y - 1, z - 1)))
            elif iid == up_w:
                edges.append((k, (x - 1, y, z - 1)))
    return edges


# ================================================================================================= OTBM
def world_otbm(tiles, house_of, doors, towns, desc, spawn_name, house_name):
    """tiles {(x, y, z): dict(ground, items [(id, attrs)], flags)}; house_of {tile: house id}; doors {(tile, item id): door
    id}; towns [(id, name, (x, y, z))]"""
    root = AX.Node(0, struct.pack('<IHHII', 2, AX.MAP_W, AX.MAP_H, AX.ITEMS_MAJOR, AX.ITEMS_MINOR))
    md = root.add(AX.Node(2, AX._str_attr(1, desc) + AX._str_attr(11, spawn_name) + AX._str_attr(13, house_name)))
    keys = sorted(tiles, key=lambda t: (t[2], t[1] & 0xFF00, t[0] & 0xFF00, t[1], t[0]))
    cur_key, cur = None, None
    for k in keys:
        t = tiles[k]
        akey = (k[0] & 0xFF00, k[1] & 0xFF00, k[2])
        if akey != cur_key:
            cur_key = akey
            cur = md.add(AX.Node(4, struct.pack('<HHB', akey[0], akey[1], akey[2])))
        payload = bytes([k[0] & 0xFF, k[1] & 0xFF])
        kind = 5
        if k in house_of:
            kind = T_HOUSETILE
            payload += struct.pack('<I', house_of[k])
        if t['flags']:
            payload += bytes([PC.ATTR_TILE_FLAGS]) + struct.pack('<I', t['flags'])
        payload += bytes([PC.ATTR_ITEM]) + struct.pack('<H', t['ground'])
        node = cur.add(AX.Node(kind, payload))
        for iid, attrs in t['items']:
            p = struct.pack('<H', iid)
            if attrs.get('aid'):
                p += bytes([PC.ATTR_ACTION]) + struct.pack('<H', attrs['aid'])
            if attrs.get('uid'):
                p += bytes([PC.ATTR_UNIQUE]) + struct.pack('<H', attrs['uid'])
            if attrs.get('tele'):
                x, y, z = attrs['tele']
                p += bytes([PC.ATTR_TELE]) + struct.pack('<HHB', x, y, z)
            if (k, iid) in doors:
                p += bytes([ATTR_HOUSEDOOR, doors[(k, iid)]])
            node.add(AX.Node(6, p))
    tn = md.add(AX.Node(T_TOWNS))
    for tid, name, (x, y, z) in towns:
        b = name.encode('latin-1', 'replace')
        tn.add(AX.Node(T_TOWN, struct.pack('<IH', tid, len(b)) + b + struct.pack('<HHB', x, y, z)))
    md.add(AX.Node(15))
    out = bytearray(b'\x00\x00\x00\x00')
    root.write(out)
    return bytes(out)


def house_xml(houses):
    lines = ['<?xml version="1.0"?>', '<houses>']
    for h in houses:
        lines.append('\t<house name="%s" houseid="%d" entryx="%d" entryy="%d" entryz="%d" rent="%d" townid="%d" size="%d" />'
                     % (h['name'], h['id'], h['entry'][0], h['entry'][1], h['entry'][2], h['rent'], h['town'], h['size']))
    lines.append('</houses>')
    return '\n'.join(lines) + '\n'


def merged_spawns(texts):
    lines = ['<?xml version="1.0"?>', '<spawns>']
    for t in texts:
        lines += [l for l in t.splitlines() if l.strip() and not l.startswith('<?xml') and l.strip() not in ('<spawns>', '</spawns>')]
    lines.append('</spawns>')
    return '\n'.join(lines) + '\n'


def bed_pair(items_xml):
    """(head, foot) of the first stock bed of an items.xml: a type bed with partnerDirection south and the next id a bed
    with partnerDirection north; None without one"""
    if not items_xml or not os.path.isfile(items_xml):
        return None
    import items_xml as IX
    text = IX._text(items_xml)
    beds = {}
    for m in IX.ENTRY.finditer(text):
        body = m.group(2)
        if not re.search(r'key="type"\s+value="bed"', body):
            continue
        a = dict(IX.ATTR.findall(m.group(1)))
        pd = re.search(r'key="partnerDirection"\s+value="(\w+)"', body)
        if 'id' in a and pd:
            beds[int(a['id'])] = pd.group(1).lower()
    for i in sorted(beds):
        if beds[i] in ('south', '2') and beds.get(i + 1) in ('north', '0'):
            return (i, i + 1)
    return None


# ================================================================================================= the world
def build_world(spec, seed=None, profile=None, client_pair=None, items_xml=None, log=print, progress=None):
    """progress (O856, the editor's New world dialog): called as progress(cont, conts, stage, k, n, area_id) before each area
    compiles (stage city, sewer, hunt or link) and again with stage merge; it changes nothing of the world"""
    step = progress or (lambda *_a: None)
    errs = spec_errors(spec)
    if errs:
        raise WorldError('the world spec has errors:\n' + '\n'.join(errs))
    spec = copy.deepcopy(spec)
    spec['_seed'] = seed if seed is not None else spec.get('seed', 1)
    if client_pair is None:
        client_pair = spec.get('client_pair')
        if client_pair is None:
            try:
                import client_pair as CP
                client_pair = CP.PAIR_ASSETS
            except ImportError:
                client_pair = None
    knobs = profile_knobs(profile)
    cat = C.catalogue()
    cfg_items = cat['items']
    kit = D.kits()
    brush = kit['brushes']
    ids = (cfg_items['hole'], cfg_items['ladder'], cfg_items['portal'], brush['stairs_up'], brush['stairs_up_west'],
           brush['stairs_down_ground'])
    HOLE, LADDER, PORTAL = ids[0], ids[1], ids[2]
    SPECIAL.clear()
    SPECIAL.update(ids)
    sea = spec.get('sea', 40)
    ox, oy = spec.get('origin', [1000, 1000])
    qa, gaps, notes = [], [], []
    E = lambda m: qa.append(('ERROR', m))
    Wn = lambda m: qa.append(('WARN', m))
    areas = []        # dict(id, kind, cont, res, plan)
    conts = []
    x_at = ox
    for ci, cont in enumerate(spec['continents']):
        theme = THEMES[cont['theme']]
        z0 = cont.get('z', 7)
        lay = continent_layout(spec, cont, ci, x_at, oy, knobs)
        x_at = lay['rect'][2] + 1 + sea
        rng = random.Random(sub_seed(spec['_seed'], cont['id']))
        rec = dict(id=cont['id'], name=cont['name'], theme=cont['theme'], z=z0, town=ci + 1, layout=lay, hunts=[],
                   links=[], gaps=[])
        conts.append(rec)
        # ---- the city
        cb, g = biome_for(theme, cont, cat, client_pair, 'city', rng)
        rec['gaps'] += g
        step(ci, len(spec['continents']), 'city', 1, 1, cont['id'] + '_city')
        cplan, cres = compile_or_fail(city_plan(cont, lay['city_box'], z0, cb, sub_seed(spec['_seed'], cont['id'] + ':city'),
                                                knobs), client_pair, log)
        areas.append(dict(id=cplan['id'], kind='city', cont=ci, res=cres, plan=cplan))
        rec['city'] = cplan['id']
        tp = cres['zrect']['tproom']
        landing = ((tp[0] + tp[2]) // 2, (tp[1] + tp[3]) // 2, tp[4])
        if landing not in cres['walk']:
            raise WorldError('%s: the teleport room has no walkable middle' % cplan['id'])
        rec['landing'] = landing
        # ---- the sewer under the plaza
        cands = joint_candidates(cres, z0, box_center(lay['city_box']),
                                 used=set(cres['footprint']) - cres['walk'] | {t for r in cres['buildings']
                                                                              for t in r['outside'] + r['reach']})
        tpr = cres['zrect']['tproom']
        cands = [t for t in cands if not any(t in r['foot'] for r in cres['buildings'])
                 and not (tpr[0] - 2 <= t[0] <= tpr[2] + 2 and tpr[1] - 2 <= t[1] <= tpr[3] + 2)]
        if not cands:
            raise WorldError('%s: no tile of the plaza takes the sewer grate' % cplan['id'])
        grate = cands[len(cands) // 3]
        sb, g = biome_for(theme, cont, cat, client_pair, 'sewer', rng)
        sw, sh = cont.get('sewer', {}).get('size', [48, 36])
        cx, cy = (sw // 2 - 3 + 1 + sw // 2 - 3 + 7) // 2, (sh // 2 - 3 + 1 + sh // 2 - 3 + 7) // 2
        sorigin = dict(x=grate[0] - cx + 1, y=grate[1] - cy + 1, z=z0 + 1)
        band0 = [8, 30]
        mons0 = pick_monsters(band0, ['rat', 'sewer', 'slime', 'bug', 'snake', 'goblin'], rng)
        step(ci, len(spec['continents']), 'sewer', 1, 1, cont['id'] + '_sewer')
        splan, sres = compile_or_fail(sewer_plan(cont, sorigin, sb, sub_seed(spec['_seed'], cont['id'] + ':sewer'), band0,
                                                 mons0), client_pair, log,
                                      tries=(lambda p: dict(p, spawns=[]),))
        areas.append(dict(id=splan['id'], kind='sewer', cont=ci, res=sres, plan=splan))
        below = (grate[0], grate[1], z0 + 1)
        if below not in sres['walk'] or not free(sres['tiles'], below):
            raise WorldError('%s: the sewer grate %s has no bare walkable tile under it' % (splan['id'], grate))
        rec['grate'] = dict(hole=grate, ladder=below, city=cplan['id'], sewer=splan['id'])
        rec['joints'] = [(cres, grate, sres, below)]
        # ---- the hunts
        n = cont['hunts']['count']
        F = cont['hunts'].get('floors', 1)
        edges, deg = hunt_graph(lay['slots'], random.Random(sub_seed(spec['_seed'], cont['id'] + ':graph')),
                                cont['hunts'].get('loops', knobs.get('loops', 0.3)))
        dist = graph_dist(n, edges)
        md = lambda i: abs(lay['slots'][i][0] - lay['city'][0]) + abs(lay['slots'][i][1] - lay['city'][1])
        order = sorted(range(n), key=lambda i: (dist[i] + md(i), i))
        bands = level_bands(cont['hunts']['level'][0], cont['hunts']['level'][1], n)
        band_of = {i: bands[r] for r, i in enumerate(order)}
        dirs_of = {i: [] for i in range(n)}
        for a, b in edges:
            sa, sb_ = lay['slots'][a], lay['slots'][b]
            d = next(k for k, v in DIRS.items() if v == (sb_[0] - sa[0], sb_[1] - sa[1]))
            dirs_of[a].append(d)
            dirs_of[b].append({'n': 's', 's': 'n', 'e': 'w', 'w': 'e'}[d])
        hres = {}
        taken = set()
        for i in range(n):
            hrng = random.Random(sub_seed(spec['_seed'], '%s:hunt:%d' % (cont['id'], i)))
            hb, g = biome_for(theme, cont, cat, client_pair, 'hunt', hrng)
            rec['gaps'] += g
            mons = pick_monsters(band_of[i], cont['hunts'].get('words', theme['words']), hrng,
                                 k=2 if cont['hunts']['size'][0] < 70 else 3, taken=taken)
            taken.update(mons)
            plan = hunt_plan(cont, i, lay['hunt_boxes'][i], z0, hb, sub_seed(spec['_seed'], '%s:h%d' % (cont['id'], i)),
                             band_of[i], mons, dirs_of[i], landing, theme, hrng, knobs,
                             kind=cat['biomes'][hb]['kind'])
            tries = (lambda p: dict({k: v for k, v in p.items() if k != 'water'}),
                     lambda p: dict({k: v for k, v in p.items() if k not in ('water', 'plateaus')}))
            step(ci, len(spec['continents']), 'hunt', i + 1, n, plan['id'])
            plan, res = compile_or_fail(plan, client_pair, log, tries)
            areas.append(dict(id=plan['id'], kind='hunt', cont=ci, res=res, plan=plan))
            hres[i] = res
            mlist = sorted({s['monster'] for s in plan['spawns']})
            rec['hunts'].append(dict(id=plan['id'], name=plan['name'], biome=plan['biome'], level=plan['level'],
                                     monsters=mlist, box=list(lay['hunt_boxes'][i]), slot=list(lay['slots'][i]),
                                     arrival=list(res['arrival']), degree=deg[i], links=sorted(dirs_of[i]),
                                     water=bool(plan.get('water')), plateaus=bool(plan.get('plateaus')), floors=plan['floors']))
        rec['edges'] = edges
        # ---- the links: a cave one floor under the hunts' deepest floor, a hole down from one, a ladder up into the other
        used = {i: set() for i in range(n)}
        zl = z0 + F - 1
        for ei, (a, b) in enumerate(edges):
            ca = joint_candidates(hres[a], zl, box_center(lay['hunt_boxes'][b]), used[a])
            cb_ = joint_candidates(hres[b], zl, box_center(lay['hunt_boxes'][a]), used[b])
            if not ca or not cb_:
                raise WorldError('link %s-%s: no tile for a hole' % (rec['hunts'][a]['id'], rec['hunts'][b]['id']))
            lb, g = biome_for(theme, cont, cat, client_pair, 'link', rng)
            pid = '%s_link_%02d_%02d' % (cont['id'], a + 1, b + 1)
            low = band_of[a] if band_of[a][0] <= band_of[b][0] else band_of[b]
            step(ci, len(spec['continents']), 'link', ei + 1, len(edges), pid)
            lp, lres = compile_or_fail(link_plan(cont, pid, ca[0], cb_[0], zl + 1, lb, sub_seed(spec['_seed'], pid), low),
                                       client_pair, log)
            areas.append(dict(id=pid, kind='link', cont=ci, res=lres, plan=lp))
            ends = []
            for hi_, cands_ in ((a, ca), (b, cb_)):
                got = None
                for t in cands_[:400]:
                    bt = (t[0], t[1], t[2] + 1)
                    if bt in lres['walk'] and free(lres['tiles'], bt) and (bt[0], bt[1] + 1, bt[2]) in lres['walk'] \
                            and bt not in spawn_tiles(lres):
                        got = (t, bt)
                        break
                if not got:
                    raise WorldError('link %s: no hole of %s lies over its cave' % (pid, rec['hunts'][hi_]['id']))
                used[hi_].add(got[0])
                ends.append(got)
                rec['joints'].append((hres[hi_], got[0], lres, got[1]))
            rec['links'].append(dict(id=pid, hunts=[rec['hunts'][a]['id'], rec['hunts'][b]['id']], biome=lb,
                                     z=zl + 1, holes=[list(e[0]) for e in ends], ladders=[list(e[1]) for e in ends]))
    # ================================================================================== merge
    step(len(spec['continents']), len(spec['continents']), 'merge', 1, 1, spec['id'])
    tiles, owner, walk = {}, {}, set()
    collide = []
    for ai, ar in enumerate(areas):
        for k, t in ar['res']['tiles'].items():
            if k in tiles:
                collide.append((k, areas[owner[k]]['id'], ar['id']))
                continue
            tiles[k] = t
            owner[k] = ai
        walk |= ar['res']['walk']
    for k, a1, a2 in collide[:10]:
        E('areas %s and %s share tile %s' % (a1, a2, k))
    if collide:
        E('%d tile(s) shared by two areas' % len(collide))
    for ai, ar in enumerate(areas):
        for k, t in sorted(ar['res']['frame'].items()):
            if k not in tiles:
                tiles[k] = t
                owner[k] = ai
    # the land of each continent: the noise outline on its surface floor, the city's rock where nothing else lies
    land = 0
    for ci, rec in enumerate(conts):
        city = next(a for a in areas if a['id'] == rec['city'])
        g = city['res']['manifest']['frame']['ground']
        x1, y1, x2, y2 = rec['layout']['rect']
        coast = rec['layout']['coast']
        nz = noise(sub_seed(spec['_seed'], rec['id'] + ':coast'))
        z0 = rec['z']
        city_ai = areas.index(city)
        if spec.get('land', 'fill') == 'fill':
            for y in range(y1, y2 + 1):
                for x in range(x1, x2 + 1):
                    d = min(x - x1, x2 - x, y - y1, y2 - y)
                    s = (x - x1) + (y - y1) if min(x - x1, x2 - x) > min(y - y1, y2 - y) else (y - y1) * 3 + (x - x1)
                    if d < coast * (0.15 + 0.7 * nz(s)):
                        continue
                    k = (x, y, z0)
                    if k not in tiles:
                        tiles[k] = dict(ground=g, items=[], flags=0)
                        owner[k] = city_ai
                        land += 1
        rec['land_ground'] = g
    # ================================================================================== joints, portals, houses
    for rec in conts:
        for ures, hole, lres, ladder in rec['joints']:
            tiles[hole]['items'].append((HOLE, {}))
            tiles[ladder]['items'].append((LADDER, {}))
    portals = []
    for ci, rec in enumerate(conts):
        city = next(a for a in areas if a['id'] == rec['city'])
        cres = city['res']
        tp = cres['zrect']['tproom']
        land_ = rec['landing']
        spots = [t for t in sorted(cres['walk']) if t[2] == tp[4] and tp[0] <= t[0] <= tp[2] and tp[1] <= t[1] <= tp[3]
                 and plain(tiles, t) and max(abs(t[0] - land_[0]), abs(t[1] - land_[1])) >= 2]
        spots.sort(key=lambda t: (abs(t[1] - tp[1]), t[0]))       # the far (north) wall first
        targets = [(h['id'], tuple(h['arrival'])) for h in rec['hunts']] + \
            [(rec['grate']['sewer'], tuple(next(a for a in areas if a['id'] == rec['grate']['sewer'])['res']['arrival']))]
        placed = []
        for name, dest in targets:
            t = next((s for s in spots if all(max(abs(s[0] - p[0]), abs(s[1] - p[1])) >= 2 for p in placed)
                      and PC._simple(walk, s)), None)
            if t is None:
                E('%s: the teleport room has no free tile for the portal to %s' % (rec['city'], name))
                continue
            placed.append(t)
            tiles[t]['items'].append((PORTAL, {'tele': dest}))
            portals.append(dict(cont=rec['id'], kind='hunt' if 'hunt' in name else 'sewer', at=list(t), to=list(dest), target=name))
        rec['tp_portals'] = [p for p in portals if p['cont'] == rec['id']]
    # temples, towns, travel portals
    towns = []
    for ci, rec in enumerate(conts):
        cres = next(a for a in areas if a['id'] == rec['city'])['res']
        temple = next(r for r in cres['buildings'] if r['kind'] == 'temple')
        inner = [t for t in temple['foot'] if t in walk and t not in temple['walls'] and t not in temple['door']
                 and plain(tiles, t) and t != temple['npc']]
        door = temple['door'][0]
        inner.sort(key=lambda t: (max(abs(t[0] - door[0]), abs(t[1] - door[1])), t[1], t[0]))
        if len(inner) < 4:
            raise WorldError('%s: the temple has no room inside' % rec['city'])
        rec['temple'] = inner[1]
        rec['temple_inner'] = inner
        towns.append((ci + 1, rec['name'], rec['temple']))
    travel = []
    for ci, rec in enumerate(conts):
        far = [t for t in reversed(rec['temple_inner']) if t != rec['temple'] and PC._simple(walk, t)
               and max(abs(t[0] - rec['temple'][0]), abs(t[1] - rec['temple'][1])) >= 2]
        nxt = [conts[(ci + 1) % len(conts)], conts[(ci - 1) % len(conts)]] if len(conts) > 1 else []
        placed = []
        for other in {o['id']: o for o in nxt if o is not rec}.values():
            t = next((s for s in far if all(max(abs(s[0] - p[0]), abs(s[1] - p[1])) >= 2 for p in placed)), None)
            if t is None:
                E('%s: no free tile in the temple for the travel portal to %s' % (rec['city'], other['id']))
                continue
            placed.append(t)
            tiles[t]['items'].append((PORTAL, {'tele': other['temple']}))
            travel.append(dict(cont=rec['id'], at=list(t), to=list(other['temple']), target=other['id']))
        npc_spot = next((s for s in far if s not in placed and all(max(abs(s[0] - p[0]), abs(s[1] - p[1])) >= 2 for p in placed)), None)
        rec['travel_npc'] = list(npc_spot) if npc_spot else None
    # houses
    houses, house_of, doors = [], {}, {}
    beds = bed_pair(items_xml)
    hid = 0
    rent = spec.get('house_rent', 25)
    for ci, rec in enumerate(conts):
        cres = next(a for a in areas if a['id'] == rec['city'])['res']
        for r in cres['buildings']:
            if r['kind'] != 'house':
                continue
            hid += 1
            ht = sorted(t for t in r['foot'] if t not in r['walls'])
            for t in ht:
                house_of[t] = hid
            for t in r['door']:
                for iid, _a in tiles[t]['items']:
                    if iid in r['door_ids']:
                        doors[(t, iid)] = hid if hid < 256 else 255
            inside = [t for t in ht if t in walk and plain(tiles, t) and t not in r['door'] and t not in r['inside']]
            spot = None
            for t in inside:
                s = (t[0], t[1] + 1, t[2])
                if s in inside and not any(max(abs(t[0] - d[0]), abs(t[1] - d[1])) <= 1 or
                                           max(abs(s[0] - d[0]), abs(s[1] - d[1])) <= 1 for d in r['door'] + r['inside']):
                    spot = (t, s)
                    break
            bed = None
            if spot and beds:
                tiles[spot[0]]['items'].append((beds[0], {}))
                tiles[spot[1]]['items'].append((beds[1], {}))
                walk.discard(spot[0])
                walk.discard(spot[1])
                bed = [beds[0], beds[1]]
            houses.append(dict(id=hid, name='%s, House %d' % (rec['name'], hid), entry=tuple(r['outside'][0]), rent=rent * len(ht),
                               town=ci + 1, size=len(ht), building=r['id'], tiles=len(ht), door=[list(t) for t in r['door']],
                               bed_spot=[list(t) for t in spot] if spot else None, bed=bed))
    if not beds:
        gaps.append('beds: our tables know no engine bed; each house lists its bed spot (give --items-xml of the base '
                    'server to place the stock bed pair)')
    # ================================================================================== QA: reach and separation
    edges_all = map_edges(tiles, walk, ids)
    travel_from = {tuple(t['at']) for t in travel}
    world_portals = travel_from | {tuple(p['at']) for p in portals} | \
        {tuple(a['res']['exit']['at']) for a in areas if a['res'].get('exit')}
    cont_of = {k: areas[ai]['cont'] for k, ai in owner.items()}
    no_travel = [e for e in edges_all if e[0] not in travel_from]
    foot = [e for e in edges_all if e[0] not in world_portals]
    for ci, rec in enumerate(conts):
        dist = C.tile_reach(walk, rec['temple'], (), no_travel)
        mine = {k for k in walk if cont_of.get(k) == ci}
        miss = mine - set(dist)
        other = [k for k in dist if cont_of.get(k) != ci]
        rec['reach'] = dict(walkable=len(mine), reached=len(mine) - len(miss), unreached=len(miss),
                            foreign=len(other))
        if miss:
            E('%s: %d walkable tile(s) not reached from the temple (first %s)' % (rec['id'], len(miss), sorted(miss)[0]))
        if other:
            E('%s: %d tile(s) of another continent reached without the travel portals' % (rec['id'], len(other)))
        # the hunts on foot: every hunt arrival from the first one, over the map's own floor changes (no portal)
        if rec['hunts']:
            fd = C.tile_reach(walk, tuple(rec['hunts'][0]['arrival']), (), foot)
            lost = [h['id'] for h in rec['hunts'] if tuple(h['arrival']) not in fd]
            rec['foot_connected'] = not lost
            if lost:
                E('%s: hunts not reached on foot from %s: %s' % (rec['id'], rec['hunts'][0]['id'], ', '.join(lost)))
            if any(cont_of.get(k) != ci for k in fd):
                E('%s: the hunts reach another continent on foot' % rec['id'])
            for h in rec['hunts']:
                if not 1 <= h['degree'] <= 3:
                    E('%s: degree %d (1-3)' % (h['id'], h['degree']))
    if len(conts) > 1:
        dist = C.tile_reach(walk, conts[0]['temple'], (), edges_all)
        for rec in conts[1:]:
            if rec['temple'] not in dist:
                E('the temple of %s is not reached from %s over the travel portals' % (rec['id'], conts[0]['id']))
    for p in portals:
        if tuple(p['to']) not in walk:
            E('portal at %s lands on a tile nobody can stand on %s' % (p['at'], p['to']))
    world = dict(spec=spec, tiles=tiles, walk=walk, owner=owner, areas=areas, conts=conts, houses=houses, house_of=house_of,
                 doors=doors, towns=towns, portals=portals, travel=travel, qa=qa, gaps=gaps, ids=ids, land=land,
                 door_ids=set().union(*[r['door_ids'] for a in areas for r in a['res']['buildings']] or [set()]))
    return world


# ================================================================================================= audits
def audit_world(world, otbm_path, houses_path, log=print):
    """the map tile audit and the house audit over the written files -> {code: count}"""
    import audit_houses as AH
    import audit_map_plans as AMP
    import audit_map_tiles as A
    import otbm
    cfg = A.read_lua_return_table(A.AREAGEN_CONFIG)
    portal = world['ids'][2]
    db = AMP.TableDB(world['tiles'], cfg, D.kits(), portal)
    m = otbm.load_otbm(otbm_path)
    found = otbm.teleports(m, {portal})
    m._raw = None
    w = A.World(m, db, doors=world['door_ids'], teles={portal}, roofs=(), tables=A.load_tables())
    f = A.audit(w, teles_found=found)
    out = {c: f.count(c) for c in A.CODES if f.count(c)}
    for c in out:
        for x, y, z, t in list(f.rows(c))[:5]:
            log('  map audit %s %d,%d,%d ids=%s' % (c, x, y, z, t))
    hf, meta = AH.audit(w, AH.read_houses(houses_path))
    for h, codes in sorted(hf.items()):
        for code, detail in codes:
            out['HOUSE_' + code] = out.get('HOUSE_' + code, 0) + 1
            log('  house audit %s house=%d %s' % (code, h, detail))
    out_towns = m.towns
    return out, out_towns


# ================================================================================================= output
def manifest_of(world):
    spec = world['spec']
    conts = []
    for rec in world['conts']:
        conts.append(dict(id=rec['id'], name=rec['name'], theme=rec['theme'], z=rec['z'], town=rec['town'],
                          rect=list(rec['layout']['rect']), city=rec['city'], temple=list(rec['temple']),
                          landing=list(rec['landing']), sewer=rec['grate'], hunts=rec['hunts'],
                          graph=[[rec['hunts'][a]['id'], rec['hunts'][b]['id']] for a, b in rec['edges']],
                          links=rec['links'], tp_portals=rec['tp_portals'], travel_npc=rec['travel_npc'],
                          reach=rec.get('reach'), foot_connected=rec.get('foot_connected'), art_gaps=sorted(set(rec['gaps'])),
                          land_ground=rec['land_ground']))
    areas = [dict(id=a['id'], kind=a['kind'], continent=world['conts'][a['cont']]['id'], biome=a['plan']['biome'],
                  origin=list(a['res']['origin']), size=a['plan']['size'], floors=a['plan']['floors'], level=a['plan']['level'],
                  tiles=len(a['res']['tiles']), walkable=len(a['res']['walk']),
                  warnings=[m for l, m in a['res']['qa'] if l == 'WARN'][:6]) for a in world['areas']]
    return dict(schema=SCHEMA_ID, id=spec['id'], name=spec['name'], seed=spec['_seed'], continents=conts, areas=areas,
                houses=[dict(h, entry=list(h['entry'])) for h in world['houses']],
                towns=[dict(id=t[0], name=t[1], temple=list(t[2])) for t in world['towns']],
                travel=world['travel'], tiles=len(world['tiles']), walkable=len(world['walk']), land_tiles=world['land'],
                gaps=world['gaps'], qa=[dict(level=l, message=m) for l, m in world['qa']])


def notes_text(world):
    L = ['%s (%s), seed %d' % (world['spec']['name'], world['spec']['id'], world['spec']['_seed']), '']
    for rec in world['conts']:
        cres = next(a for a in world['areas'] if a['id'] == rec['city'])['res']
        L.append('== %s (%s), town %d, surface floor %d' % (rec['name'], rec['theme'], rec['town'], rec['z']))
        L.append('temple position %d,%d,%d' % rec['temple'])
        L.append('travel NPC spot (in the temple): %s' % (','.join(map(str, rec['travel_npc'])) if rec['travel_npc'] else 'none'))
        for t in world['travel']:
            if t['cont'] == rec['id']:
                L.append('travel portal %s -> %s temple %s' % (','.join(map(str, t['at'])), t['target'], ','.join(map(str, t['to']))))
        for r in cres['buildings']:
            if r['npc']:
                role = {'temple': 'priest (blessings, the town)', 'depot': 'depot clerk and banker', 'shop': 'shopkeeper',
                        'house': 'house broker'}.get(r['kind'], r['kind'])
                L.append('NPC spot %s %s: %d,%d,%d' % (r['id'], role, r['npc'][0], r['npc'][1], r['npc'][2]))
        L.append('teleport room landing %d,%d,%d (the hunts\' exit portals send players here)' % rec['landing'])
        for p in rec['tp_portals']:
            L.append('teleport %s -> %s %s' % (','.join(map(str, p['at'])), p['target'], ','.join(map(str, p['to']))))
        g = rec['grate']
        L.append('sewer grate (hole) %s, ladder %s' % (','.join(map(str, g['hole'])), ','.join(map(str, g['ladder']))))
        for h in rec['hunts']:
            hres = next(a for a in world['areas'] if a['id'] == h['id'])['res']
            far = max((z_ for z_ in hres['zrect'] if z_ != 'camp'), key=lambda z_: (hres['manifest']['stats']['zone_steps'].get(z_, 0), z_))
            r = hres['zrect'][far]
            L.append('hunt %s "%s" %s level %d-%d, monsters: %s; links %s; quest spot (deepest zone %s) %d,%d,%d'
                     % (h['id'], h['name'], h['biome'], h['level'][0], h['level'][1], ', '.join(h['monsters']),
                        ''.join(h['links']), far, (r[0] + r[2]) // 2, (r[1] + r[3]) // 2, r[4]))
        for l in rec['links']:
            L.append('link %s (%s, floor %d): holes %s, ladders %s' % (l['id'], ' - '.join(l['hunts']), l['z'],
                                                                      ' '.join(','.join(map(str, t)) for t in l['holes']),
                                                                      ' '.join(','.join(map(str, t)) for t in l['ladders'])))
        for gp in sorted(set(rec['gaps'])):
            L.append('art gap: ' + gp)
        L.append('')
    for h in world['houses']:
        L.append('house %d "%s" %d tiles, entry %d,%d,%d, bed %s' % (h['id'], h['name'], h['size'], h['entry'][0], h['entry'][1],
                                                                   h['entry'][2], 'placed' if h['bed'] else
                                                                   ('spot ' + ' '.join(','.join(map(str, t)) for t in h['bed_spot'])
                                                                    if h['bed_spot'] else 'no spot')))
    for gp in world['gaps']:
        L.append('gap: ' + gp)
    return '\n'.join(L) + '\n'


def write_world(world, out_dir, audit=True, log=print, progress=None):
    step = progress or (lambda *_a: None)
    n = len(world['conts'])
    step(n, n, 'write', 1, 1, world['spec']['id'])
    os.makedirs(out_dir, exist_ok=True)
    wid = world['spec']['id']
    spawn_name, house_name = wid + '-spawn.xml', wid + '-house.xml'
    data = world_otbm(world['tiles'], world['house_of'], world['doors'], world['towns'],
                      'Cinders of Chaos generated world: %s (seed %d)' % (world['spec']['name'], world['spec']['_seed']),
                      spawn_name, house_name)
    paths = {}
    paths['otbm'] = os.path.join(out_dir, wid + '.otbm')
    with open(paths['otbm'], 'wb') as f:
        f.write(data)
    paths['spawn'] = os.path.join(out_dir, spawn_name)
    with open(paths['spawn'], 'w') as f:
        f.write(merged_spawns(a['res']['spawn_xml'] for a in world['areas']))
    paths['house'] = os.path.join(out_dir, house_name)
    with open(paths['house'], 'w') as f:
        f.write(house_xml(world['houses']))
    ET.parse(paths['house'])
    if audit:
        step(n, n, 'audit', 1, 1, world['spec']['id'])
        found, towns = audit_world(world, paths['otbm'], paths['house'], log)
        world['audit'] = found
        for c, n in sorted(found.items()):
            world['qa'].append(('ERROR', 'audit %s: %d finding(s)' % (c, n)))
        if [(t[0], t[1], tuple(t[2])) for t in towns] != [(t[0], t[1], tuple(t[2])) for t in world['towns']]:
            world['qa'].append(('ERROR', 'the towns read back differ from the ones written'))
    man = manifest_of(world)
    if audit:
        man['audit'] = world['audit']
    paths['manifest'] = os.path.join(out_dir, wid + '.json')
    with open(paths['manifest'], 'w') as f:
        f.write(json.dumps(man, indent=1, sort_keys=True) + '\n')
    paths['notes'] = os.path.join(out_dir, wid + '-notes.txt')
    with open(paths['notes'], 'w') as f:
        f.write(notes_text(world))
    return paths, data


def print_summary(world, log=print):
    for rec in world['conts']:
        log('%s (%s): city %s, temple %s, %d hunts, %d links, reach %s' % (
            rec['id'], rec['theme'], rec['city'], rec['temple'], len(rec['hunts']), len(rec['links']), rec.get('reach')))
        for h in rec['hunts']:
            log('  %s %-16s level %4d-%-4d degree %d links %-4s %s' % (h['id'], h['biome'], h['level'][0], h['level'][1],
                                                                     h['degree'], ''.join(h['links']), ', '.join(h['monsters'])))
    log('%d tiles, %d walkable, %d houses, %d land tiles' % (len(world['tiles']), len(world['walk']), len(world['houses']),
                                                           world['land']))
    for l, m in world['qa']:
        log('%s %s' % (l, m))


def main(argv):
    opts, pos, i = {}, [], 0
    flags = ('--no-audit', '--quiet', '--progress')
    while i < len(argv):
        a = argv[i]
        if a in flags:
            opts[a] = True
            i += 1
        elif a.startswith('--'):
            if i + 1 >= len(argv):
                print('%s needs a value' % a)
                return 1
            opts[a] = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1 or '--out' not in opts:
        print(__doc__.split('\n\n')[0] + '\n' + __doc__.split('\n\n')[1])
        return 1
    log = (lambda *_a: None) if opts.get('--quiet') else print
    spec = json.load(open(pos[0], encoding='utf-8'))
    profile = None
    if opts.get('--profile'):
        profile = json.load(open(opts['--profile'], encoding='utf-8'))
    progress = None
    if opts.get('--progress'):
        def progress(cont, conts, stage, k, n, area):
            print('PROGRESS cont=%d/%d stage=%s k=%d/%d id=%s' % (cont, conts, stage, k, n, area), flush=True)
    try:
        world = build_world(spec, seed=int(opts['--seed']) if '--seed' in opts else None, profile=profile,
                            client_pair=int(opts['--client-pair']) if '--client-pair' in opts else None,
                            items_xml=opts.get('--items-xml'), log=log, progress=progress)
    except WorldError as e:
        print('ERROR %s' % e)
        return 1
    paths, _data = write_world(world, opts['--out'], audit=not opts.get('--no-audit'), log=log, progress=progress)
    print_summary(world, log)
    for k in sorted(paths):
        print('wrote %s' % paths[k])
    return 1 if any(l == 'ERROR' for l, _m in world['qa']) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
