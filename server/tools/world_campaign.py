#!/usr/bin/env python3
"""Campaign mode of the world generator (O962, new map phase 1; server/README.md "Campaign world (new map phase 1)").

world_gen.py hands a spec with a `campaign` field to build_campaign() here; a spec without it never reaches this file,
so every O855 / O860 world keeps its bytes. The campaign spec (schema: tools/areaplan/world/schema.json `campaign`,
example tools/areaplan/world/examples/campaign_world.json) names continents, each an ordered list of acts, each act an
ordered list of zones and at most one city:

  * a zone is one compiled area plan: name, level band, biome (a preference list of our catalogue, first one the client
    pair has wins), size, floors (1-3), an optional boss and a minutes estimate. Its camp (the start, a protection zone)
    lies on the side it is entered from; the boss room lies at the far end (the exit side on one floor, a side room of
    the deepest floor on more). Monsters of our pool by the band and the biome's words (world_gen.pick_monsters);
  * zones link on foot in order: zone k to zone k + 1, the last zone of an act to the first of the next act (the same
    continent), by the generator's link caves (a hole in one zone, a cave one floor down, a ladder up into the next);
  * a gate stands between two acts: the hole of that link carries an action id of GATE_ACTION_BLOCK, or, when the next
    act lies on the next continent, a portal with the action id in the boss zone leads to the next continent's first
    temple. The gates are data (manifest and <id>-campaign.json): the server locks them later, no Lua here;
  * a city (temple, depot, shops, houses round a plaza, a teleport room) per act that names one: a small one is the
    O855 city plan, a large one (houses over SMALL_CITY_HOUSES) a core of quarters round the plaza plus district plans of
    up to 40 houses (the planner's building limit), joined by portals of the teleport room and their exit portals;
  * the teleport room of a city leads to the first zone of every act it serves (an act without a city is served by the
    last city before it on the continent); every zone's exit portal leads back to it. The start of every zone is the
    waypoint record for later city portals to visited zones;
  * a boss with no monster file yet is a placeholder: its spot in the boss room is in the data and the report
    (missing_bosses), no spawn line. A boss of our pool gets the plan's boss spawn.

The world lies at x and y CAMPAIGN_MIN or more: every instance grid (Tower, siege, arena, rifts, the area planner's
content blocks, the generated dungeons) and the live map (x 30700-34600) lie below it. Needs luajit and numpy.
"""
import copy
import re
import json
import math
import os
import random

import area_plan_compile as PC
import area_plan_core as C
import world_gen as WG

CAMPAIGN_MIN = 36000          # every tile at x and y >= this: above every instance grid and the live map
CAMPAIGN_MAX = 65000
GATE_ACTION_BLOCK = (47110, 47129)   # one action id per gate between two acts (server/README.md "Campaign world")
SMALL_CITY_HOUSES = 12        # up to this many houses: the O855 city plan; more: a core and districts
QUARTER_SIZE = 30             # a quarter zone of a large city or a district: 30 x 30
QUARTER_HOUSES = 4            # houses a quarter holds (five do not fit a 30 x 30 quarter every seed)
CORE_HOUSES = 7 * QUARTER_HOUSES      # a large city's core: seven quarters round the plaza (temple, depot, shops on it)
DISTRICT_HOUSES = 8 * QUARTER_HOUSES  # one district plan: eight quarters round its plaza (planner limit 40 buildings)
DISTRICT_SIZE = 130           # a district plan's box (phase 2: 200 left wide rock between its quarters)
STREET_WIDTH = 3              # streets of a large city: plaza to quarter and quarter to neighbouring quarter
TPROOM_SIZE = [19, 11]        # the teleport room of a campaign city: room for a portal per zone copy it serves
PLAYERS_PER_COPY = 50         # default players one copy of a zone is made for (the server's cap per copy, later)
COPY_MARGIN = 20              # tiles round an act's zone boxes that its view frames may take
COPY_GAP = 24                 # tiles between two stacked copy blocks
ARENA_MIN = (20, 20)          # an act boss's arena: at least this many tiles each way (phase 2)
DENSITY_LOW = 3.2             # monsters a 100 walkable tiles off the camp under this: the zone's packs grow (phase 2;
DENSITY_PASSES = 3            # at most this many growth passes
DENSITY_GOAL = 3.9            # audit_hunts.py SPARSE 3.0, PACKED 6.0) to about this
STEP_CEILING = 1.9            # a zone's monsters below this x the level of the zone before (the danger step is 2.0)
ZONE_DIV, ZONE_MAX = 3, 44    # a hunt zone of a campaign zone: a third of its box each way, at most 44 (phase 2: a quarter
                              # read as thin blobs in a big box)
DENSE_BIOMES = ('swamp', 'lava', 'sky', 'hell')   # biomes dressed dense (area_plan_decor.py DECOR 1.5)
DUNGEON_FRAME = 2             # tiles of earth a dungeon zone keeps behind its walls on the surface (phase 2)
LAND_REACH = (5, 11)          # the continent's land: this many tiles round its areas, the coast wandering between
COAST_WATER = 4               # then a band of water (earth) or lava (hell) this wide; past it the void (phase 2)
TERRAIN_DECOR = 0.09          # share of land tiles that take a piece of their area's own decoration
ARENA_KIT = {'earth': ('marble_pillar', 'coal_basin'), 'sky': ('broken_pillars', 'big_coal_basin'),
             'hell': ('skull_pillar', 'lava_holes')}    # an act boss's arena: a ring of pillars and four fires (phase 2)
EMBERS = {'sky': (('coal_basin', 'big_coal_basin'), 110, 6)}   # fires in the hunt zones of a theme: group names, one a
                                                               # this many walkable tiles, this far apart (a burning sky)
LOOK_POLISH = ('HANGING_CUT', 'LONE_PROP')   # audit_plan_look.py codes a zone's look pass takes away (phase 2)
# the fixed grids below CAMPAIGN_MIN, for the report and the test (x1, y1, x2, y2; docs/MAP_GUIDE.md, server/README.md)
INSTANCE_GRIDS = [
    ('tower', 2000, 2000, 2999, 2999), ('siege', 5100, 5100, 5999, 5999), ('arena', 6000, 6000, 6999, 6999),
    ('slots', 12288, 12288, 13823, 13823), ('content', 14336, 14336, 17663, 16383), ('content_east', 17800, 14336, 18691, 15359),
    ('rifts', 20480, 20480, 24575, 24575), ('areagen_dungeons', 24576, 24576, 25599, 25599), ('live_map', 30700, 30900, 34600, 33850)]
OPP = {'n': 's', 's': 'n', 'e': 'w', 'w': 'e'}
CORNERS = {'n': ('northeast', 'northwest'), 's': ('southeast', 'southwest'), 'e': ('northeast', 'southeast'),
           'w': ('northwest', 'southwest')}


# ================================================================================================= spec
def campaign_errors(spec):
    """the checks the schema cannot make: unique ids, bands, sizes, the place above the instance grids"""
    out = []
    camp = spec['campaign']
    if spec.get('continents'):
        out.append('world: a campaign spec names its continents under "campaign", not "continents"')
    ox, oy = spec.get('origin', [CAMPAIGN_MIN, CAMPAIGN_MIN])
    if ox < CAMPAIGN_MIN or oy < CAMPAIGN_MIN:
        out.append('world.origin: a campaign world lies at x and y %d or more (instance grids and the live map lie below)'
                   % CAMPAIGN_MIN)
    seen = set()
    for ci, cont in enumerate(camp['continents']):
        p = 'campaign.continents[%d]' % ci
        for key in [cont['id']]:
            if key in seen:
                out.append('%s: the id %s is used twice' % (p, key))
            seen.add(key)
        if not cont['acts'][0].get('city'):
            out.append('%s.acts[0]: the first act of a continent needs a city (its temple is the town)' % p)
        for ai, act in enumerate(cont['acts']):
            pa = '%s.acts[%d]' % (p, ai)
            if act['id'] in seen:
                out.append('%s: the id %s is used twice' % (pa, act['id']))
            seen.add(act['id'])
            if act.get('city'):
                if act['city']['id'] in seen:
                    out.append('%s.city: the id %s is used twice' % (pa, act['city']['id']))
                seen.add(act['city']['id'])
            ncop = {zone_copies(spec, act, z) for z in act['zones']}
            if len(ncop) > 1:
                out.append('%s: every zone of an act has the same copies (a copy of the act is one layer): %s'
                           % (pa, sorted(ncop)))
            for zi, z in enumerate(act['zones']):
                pz = '%s.zones[%d]' % (pa, zi)
                if z['id'] in seen:
                    out.append('%s: the id %s is used twice' % (pz, z['id']))
                seen.add(z['id'])
                if z['level'][0] > z['level'][1]:
                    out.append('%s.level: the band %d-%d is upside down' % (pz, z['level'][0], z['level'][1]))
                if z.get('waterfalls') and not z.get('plateaus'):
                    out.append('%s.waterfalls: needs plateaus' % pz)
    return out


def city_specs(spec):
    for cont in spec['campaign']['continents']:
        for act in cont['acts']:
            if act.get('city'):
                yield cont, act, act['city']


def districts_of(city):
    """[houses of each district plan] of a large city ([] for a small one)"""
    n = city.get('houses', 4)
    if n <= SMALL_CITY_HOUSES:
        return []
    rest = n - min(n, CORE_HOUSES)
    return [min(DISTRICT_HOUSES, rest - k * DISTRICT_HOUSES) for k in range(int(math.ceil(rest / float(DISTRICT_HOUSES))))]


def missing_bosses(spec):
    mons = C.monsters()
    return [z['boss'] for cont in spec['campaign']['continents'] for act in cont['acts'] for z in act['zones']
            if z.get('boss') and z['boss'].lower() not in mons]


def act_defaults(spec):
    """{act id: (copies, spawns per player)} by the act's place in the whole campaign (owner 2026-12-11, launch with 400
    players at once on every early spawn): the prologue and act I 8 copies and a spawn block per 2 players, act II 4,
    later acts 2, the last act 1 (the endgame), a spawn block per 4 players after act I"""
    acts = [a for c in spec['campaign']['continents'] for a in c['acts']]
    out = {}
    for i, a in enumerate(acts):
        copies = 8 if i <= 1 else 4 if i == 2 else 1 if i == len(acts) - 1 else 2
        out[a['id']] = (copies, 0.5 if i <= 1 else 0.25)
    return out


def zone_copies(spec, act, z):
    return z.get('copies', act_defaults(spec)[act['id']][0])


def zone_density(spec, act, z):
    """(players per copy, spawn blocks a copy must hold at least)"""
    players = z.get('players', PLAYERS_PER_COPY)
    per = z.get('spawns_per_player', act_defaults(spec)[act['id']][1])
    return players, int(math.ceil(players * per))


# ================================================================================================= layout
def continent_layout(cont, x0, y0, gap, row_w):
    """the city band (the cities and their districts, left to right) and below it the zones in snake rows: zone k + 1
    beside zone k in a row, under it where a row turns, so every chain link is short. -> {key: box}, rect"""
    coast = cont.get('coast', 24)
    raw = {}
    x = 0
    band = [(c['id'], tuple(c['size'])) for act in cont['acts'] if act.get('city') for c in [act['city']]]
    band_full = []
    for act in cont['acts']:
        c = act.get('city')
        if not c:
            continue
        band_full.append((c['id'], tuple(c['size'])))
        for k, _n in enumerate(districts_of(c)):
            band_full.append(('%s_d%d' % (c['id'], k + 1), (DISTRICT_SIZE, DISTRICT_SIZE)))
    band = band_full
    bh = max(h for _k, (_w, h) in band)
    for key, (w, h) in band:
        raw[key] = (x, (bh - h) // 2, x + w - 1, (bh - h) // 2 + h - 1)
        x += w + gap
    zones = [z for act in cont['acts'] for z in act['zones']]
    rows, cur, cw = [], [], 0
    for z in zones:
        w = z['size'][0]
        if cur and cw + gap + w > row_w:
            rows.append(cur)
            cur, cw = [], 0
        cw += (gap if cur else 0) + w
        cur.append(z)
    if cur:
        rows.append(cur)
    y = bh + 2 * gap
    left, right = 0, None
    for r, row in enumerate(rows):
        rh = max(z['size'][1] for z in row)
        widths = [z['size'][0] for z in row]
        total = sum(widths) + gap * (len(row) - 1)
        if r % 2 == 0:
            xs = left if right is None or r == 0 else left
            pos = []
            for w in widths:
                pos.append(xs)
                xs += w + gap
        else:
            xe = right
            pos = []
            for w in widths:
                pos.append(xe - w + 1)
                xe -= w + gap
        for z, px in zip(row, pos):
            w, h = z['size']
            raw[z['id']] = (px, y + (rh - h) // 2, px + w - 1, y + (rh - h) // 2 + h - 1)
        xs_all = [raw[z['id']][0] for z in row]
        xe_all = [raw[z['id']][2] for z in row]
        left, right = min(xs_all), max(xe_all)
        if r % 2 == 0:
            right = raw[row[-1]['id']][2]
        else:
            left = raw[row[-1]['id']][0]
        y += rh + gap
        _ = total
    mx = min(b[0] for b in raw.values())
    my = min(b[1] for b in raw.values())
    dx, dy = x0 + coast - mx, y0 + coast - my
    boxes = {k: (b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy) for k, b in raw.items()}
    rect = (x0, y0, max(b[2] for b in boxes.values()) + coast, max(b[3] for b in boxes.values()) + coast)
    return dict(boxes=boxes, rect=rect, coast=coast, rows=[[z['id'] for z in row] for row in rows])


def side_toward(a, b):
    """the compass side of box a that faces box b"""
    ca, cb = WG.box_center(a), WG.box_center(b)
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    if abs(dx) >= abs(dy):
        return 'e' if dx > 0 else 'w'
    return 's' if dy > 0 else 'n'


def world_layout(spec):
    camp = spec['campaign']
    gap, row_w = camp.get('gap', 24), camp.get('row_width', 800)
    ox, oy = spec.get('origin', [40000, 40000])
    sea = spec.get('sea', 40)
    out, x = [], ox
    for cont in camp['continents']:
        lay = continent_layout(cont, x, oy, gap, row_w)
        copy_layout(spec, cont, lay)
        out.append(lay)
        x = max(lay['rect'][2], lay['span'][2]) + 1 + sea
    return out


def copy_layout(spec, cont, lay):
    """the copies (layers) of each act stacked under the continent, left aligned: copy i of an act is its layer 0 moved
    by one offset. -> lay['copies'] {(act id, i): (dx, dy, block)}, lay['span'] (the continent with its copies)"""
    x1, y1, x2, y2 = lay['rect']
    y = y2 + 1 + COPY_GAP
    lay['copies'] = {}
    span = list(lay['rect'])
    for act in cont['acts']:
        n = zone_copies(spec, act, act['zones'][0])
        bs = [lay['boxes'][z['id']] for z in act['zones']]
        bx1 = min(b[0] for b in bs) - COPY_MARGIN
        by1 = min(b[1] for b in bs) - COPY_MARGIN
        bx2 = max(b[2] for b in bs) + COPY_MARGIN
        by2 = max(b[3] for b in bs) + COPY_MARGIN
        for i in range(1, n):
            dx, dy = x1 + lay['coast'] - bx1, y - by1
            block = (bx1 + dx, by1 + dy, bx2 + dx, by2 + dy)
            lay['copies'][(act['id'], i)] = (dx, dy, block)
            span = [min(span[0], block[0]), min(span[1], block[1]), max(span[2], block[2]), max(span[3], block[3])]
            y = block[3] + 1 + COPY_GAP
    lay['span'] = tuple(span)


def layout_errors(spec):
    """every box above CAMPAIGN_MIN and below CAMPAIGN_MAX, off every instance grid (checked without compiling)"""
    out = []
    for cont, lay in zip(spec['campaign']['continents'], world_layout(spec)):
        x1, y1, x2, y2 = lay['span']
        if x1 < CAMPAIGN_MIN or y1 < CAMPAIGN_MIN or x2 > CAMPAIGN_MAX or y2 > CAMPAIGN_MAX:
            out.append('continent %s: its rectangle with the copies %s leaves x / y %d-%d' % (cont['id'], lay['span'], CAMPAIGN_MIN,
                                                                           CAMPAIGN_MAX))
        for name, gx1, gy1, gx2, gy2 in INSTANCE_GRIDS:
            if x1 <= gx2 and gx1 <= x2 and y1 <= gy2 and gy1 <= y2:
                out.append('continent %s overlaps the %s grid' % (cont['id'], name))
        blocks = [b for _dx, _dy, b in lay['copies'].values()] + [lay['rect']]
        for i, a in enumerate(blocks):
            for b in blocks[i + 1:]:
                if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                    out.append('continent %s: two copy blocks overlap %s %s' % (cont['id'], a, b))
    return out


# ================================================================================================= plans
def pick_biome(prefs, cat, theme, kind_default):
    """the first biome of the list that the catalogue (of the client pair) has; else the theme's stock one and a gap"""
    for b in prefs:
        if b in cat['biomes']:
            return b, ([] if b == prefs[0] else ['%s: biome %s needs a later client pair; %s stands in' % (kind_default, prefs[0], b)])
    stock = [b for b in theme['hunts'] if b in cat['biomes']]
    b = stock[0] if stock else 'cave'
    return b, ['%s: none of the biomes %s at this client pair; %s stands in' % (kind_default, ', '.join(prefs), b)]


def big_city_plan(city, cid, box, z, biome, seed, houses, shops, district=False):
    """a large city's core (the plaza with temple, depot and shops, the teleport room north of it, eight quarters round
    it) or one district (a plaza and eight quarters of houses)"""
    W, H = city['size'] if not district else (DISTRICT_SIZE, DISTRICT_SIZE)
    q = QUARTER_SIZE
    px, py = (W - 40) // 2, (H - 40) // 2
    zones = [dict(id='plaza', floor=1, shape='room', size=[40, 40], at=[px, py], role='camp', pz=True, ragged=True)]
    paths = []
    bl = []
    if not district:
        tw, th = TPROOM_SIZE
        zones.append(dict(id='tproom', floor=1, shape='room', size=[tw, th], at=[(W - tw) // 2, py - th - 8], role='camp',
                          pz=True))
        paths.append({'from': 'plaza', 'to': 'tproom', 'width': 3, 'style': 'corridor'})
        bl += [dict(id='temple', kind='temple', zone='plaza'), dict(id='depot', kind='depot', zone='plaza')]
        bl += [dict(id='shop_%d' % (i + 1), kind='shop', zone='plaza') for i in range(shops)]
    xs = [8, (W - q) // 2, W - q - 8]
    ys = [8, (H - q) // 2, H - q - 8]
    spots = [(x, y) for y in ys for x in xs if not (x == xs[1] and y in (ys[0], ys[1]))] if not district else \
        [(x, y) for y in ys for x in xs if not (x == xs[1] and y == ys[1])]
    nq = int(math.ceil(houses / float(QUARTER_HOUSES)))
    for k in range(nq):
        x, y = spots[k]
        zid = 'quarter_%d' % (k + 1)
        zones.append(dict(id=zid, floor=1, shape='room', size=[q, q], at=[x, y], role='camp', pz=True, ragged=True))
        paths.append({'from': 'plaza', 'to': zid, 'width': STREET_WIDTH, 'style': 'corridor'})
    for i in range(houses):
        bl.append(dict(id='house_%d' % (i + 1), kind='house', zone='quarter_%d' % (i // QUARTER_HOUSES + 1)))
    return dict(schema=C.SCHEMA_ID, id=cid, name=city['name'] if not district else '%s District' % city['name'],
                biome=biome, size=[W, H], floors=1, level=[8, 40], seed=seed, repair_reach=True,
                origin=dict(x=box[0], y=box[1], z=z), decoration='normal', light='bright', zones=zones, paths=paths,
                buildings=bl, entry=dict(zone='plaza'), exit=dict(zone='plaza'))


def zone_decoration(biome):
    """phase 2: the open biomes whose floor reads as one sheet (bog water, lava, ember, the sky's marble) dress dense"""
    return 'dense' if biome.startswith(DENSE_BIOMES) else 'normal'


def zone_plan(cz, box, z, biome, kind, seed, monsters, entry, exit_, exit_to, theme, rng, boss_monster, spawn_target=0, band=None,
              div=ZONE_DIV):
    """one campaign zone: the camp (pz, the start) on the entry side, hunt zones on the other sides (and the middle and
    two far corners when it is large), the boss room at the far end; deeper floors in the middle by stairs"""
    W, H = cz['size']
    F = cz.get('floors', 1)
    zw, zh = max(9, min(ZONE_MAX if div == ZONE_DIV else 40, W // div)), max(8, min(ZONE_MAX if div == ZONE_DIV else 40, H // div))
    zones = [dict(id='camp', floor=1, shape='room', size='small', place=WG.PLACE[entry], role='camp', pz=True)]
    paths, conns, spawns, bl = [], [], [], []
    boss = cz.get('boss')
    # deeper floors keep off the entry and exit rims (a quarter of the zone each): the link caves come in one floor
    # down under holes near those rims, so a deep floor there would stand in their way
    mx, my = max(18, W // 4), max(18, H // 4)
    ax1 = mx if 'w' in (entry, exit_) else 3
    ax2 = W - mx if 'e' in (entry, exit_) else W - 3
    ay1 = my if 'n' in (entry, exit_) else 3
    ay2 = H - my if 's' in (entry, exit_) else H - 3
    aw, ah = ax2 - ax1, ay2 - ay1
    cx, cy = (ax1 + ax2) // 2, (ay1 + ay2) // 2

    def side_room(d, rw, rh):
        rw, rh = min(rw, aw // 3 - 4 if d in 'ew' else aw - 4), min(rh, ah // 3 - 4 if d in 'ns' else ah - 4)
        rw, rh = max(8, rw), max(8, rh)
        x = {'w': ax1, 'e': ax2 - rw}.get(d, cx - rw // 2)
        y = {'n': ay1, 's': ay2 - rh}.get(d, cy - rh // 2)
        return [rw, rh], [x, y]

    free = [d for d in 'nsew' if d not in (entry, exit_)]
    bside = free[0] if free else 'n'
    # the boss room goes on the deepest floor when a side room there holds the arena (ARENA_MIN), else on floor 1
    bsz_, _bat = side_room(bside, min(40, zw + 4), min(40, zh + 4))
    boss_deep = bool(boss) and F >= 2 and bsz_[0] >= ARENA_MIN[0] and bsz_[1] >= ARENA_MIN[1]
    for d in [d for d in 'nesw' if d != entry]:
        if d == exit_ and boss and not boss_deep:
            zones.append(dict(id='boss', floor=1, shape='room' if kind == 'dungeon' else 'arena',
                              size=[min(40, max(ARENA_MIN[0], zw + 4)), min(40, max(ARENA_MIN[1], zh + 4))],
                              place=WG.PLACE[d], role='boss'))
            paths.append({'from': 'camp', 'to': 'boss', 'width': 3})
        else:
            zones.append(dict(id='f1_' + d, floor=1, size=[zw, zh], place=WG.PLACE[d], ragged=True))
            paths.append({'from': 'camp', 'to': 'f1_' + d, 'width': 3})
    if F >= 2 or cz.get('ruins') or (W >= 90 and H >= 90):
        cw_, ch_ = (min(40, W // 3), min(40, H // 3)) if cz.get('ruins') else (
            (zw, zh) if div != ZONE_DIV else (max(9, zw * 2 // 3), max(8, zh * 2 // 3)))
        zones.append(dict(id='f1_c', floor=1, size=[cw_, ch_], place='center', ragged=True,
                          shape='room' if cz.get('ruins') else None))
        if zones[-1]['shape'] is None:
            del zones[-1]['shape']
        paths.append({'from': 'camp', 'to': 'f1_c', 'width': 3})
        if cz.get('ruins'):
            bl = [dict(id='ruin_%d' % (i + 1), kind='house', zone='f1_c', pz=False) for i in range(cz['ruins'])]
    if W >= 140 and H >= 140:
        for k, place in enumerate(CORNERS[exit_]):
            zid = 'f1_x%d' % (k + 1)
            zones.append(dict(id=zid, floor=1, size=[max(9, zw - 6), max(8, zh - 6)], place=place, ragged=True))
            # a boss room has one way in: a far corner then hangs off the hunt zone of its other side
            other = next(d for d, nm in (('n', 'north'), ('s', 'south'), ('e', 'east'), ('w', 'west'))
                         if nm in place and d != exit_)
            src = 'f1_' + exit_ if not (boss and not boss_deep) else ('f1_' + other if other != entry else 'camp')
            paths.append({'from': src, 'to': zid, 'width': 3})
    for k in range(2, F + 1):
        dw, dh = max(10, min(40, aw // 3)), max(10, min(40, ah // 3))   # the middle third: side rooms keep 3 tiles off
        zones.append(dict(id='deep_%d' % k, floor=k, size=[dw, dh], at=[cx - dw // 2, cy - dh // 2], ragged=True))
        conns.append({'type': 'stairs', 'from': 'f1_c' if k == 2 else 'deep_%d' % (k - 1), 'to': 'deep_%d' % k})
        # a wing off the middle on a free side: one middle room alone is a boxy, mirrored floor
        wing = 'deep_%d_w' % k
        wf = [d for d in free if not (boss_deep and k == F and d == bside)] or free or ['s']
        sz, at = side_room(wf[rng.randrange(len(wf))], max(9, zw - 4), max(8, zh - 4))
        zones.append(dict(id=wing, floor=k, size=sz, at=at, ragged=True))
        paths.append({'from': 'deep_%d' % k, 'to': wing, 'width': 3})
    if boss_deep:
        sz, at = side_room(bside, min(40, zw + 4), min(40, zh + 4))
        zones.append(dict(id='boss', floor=F, shape='room' if kind == 'dungeon' else 'arena', size=sz, at=at, role='boss'))
        paths.append({'from': 'deep_%d' % F, 'to': 'boss', 'width': 3})
    hunt_zones = [z_['id'] for z_ in zones if z_['id'] not in ('camp', 'boss')]
    # a spawn block is one pack of 2: the copy's spawn target spread over its hunt zones
    want = 2 * int(math.ceil(spawn_target / float(len(hunt_zones)))) if spawn_target else 0
    for i, zid in enumerate(hunt_zones):
        zz = next(z_ for z_ in zones if z_['id'] == zid)
        sw, sh = zz['size'] if isinstance(zz['size'], list) else (zw, zh)
        per = max(2, (sw * sh) // 45, want)
        spawns.append(dict(zone=zid, monster=monsters[i % len(monsters)], count=per, pack=2 if per >= 4 else 1,
                           respawn=90, spread=True))
    if boss:
        spawns.append(dict(zone='boss', monster=monsters[-1], count=2, respawn=300))
    plan = dict(schema=C.SCHEMA_ID, id=cz['id'], name=cz['name'], biome=biome, size=[W, H], floors=F, roof=False,
                decoration=cz.get('decoration') or zone_decoration(biome),
                level=list(band or cz['level']), seed=seed, repair_reach=True, origin=dict(x=box[0], y=box[1], z=z), zones=zones,
                paths=paths, spawns=spawns, entry=dict(zone='camp'),
                exit=dict(zone='camp', to=dict(x=exit_to[0], y=exit_to[1], z=exit_to[2])))
    if boss_monster:
        plan['boss'] = dict(zone='boss', monster=boss_monster, respawn=3600, title=boss)
    if conns:
        plan['connections'] = conns
    if bl:
        plan['buildings'] = bl
        plan['ruin'] = 55
    if kind != 'dungeon':
        fz = [z_['id'] for z_ in zones if z_['floor'] == 1 and z_['id'].startswith('f1_') and z_['id'] != 'f1_c']
        if cz.get('water') and fz:
            plan['water'] = dict(lakes=[dict(zone=fz[rng.randrange(len(fz))], radius=[2, 3])])
        if cz.get('plateaus') and fz and zw >= 14 and zh >= 14:
            plan['plateaus'] = dict(count=1, size=[8, min(12, min(zw, zh) - 4)], height=1, ramps=1,
                                    zones=[fz[rng.randrange(len(fz))]])
            if cz.get('waterfalls'):
                plan['waterfalls'] = dict(count=1)
    return plan


# ================================================================================================= terrain (phase 2)
def _near(own, k, r):
    x, y, z = k
    return any((x + dx, y + dy, z) in own for dy in range(-r, r + 1) for dx in range(-r, r + 1))


def _grid_dist(occ, cap):
    """chessboard distance (up to cap + 1) of every cell of a boolean grid to its nearest true cell"""
    import numpy as np
    dist = np.where(occ, 0, cap + 1).astype(np.int16)
    cur = occ.copy()
    for d in range(1, cap + 1):
        nxt = cur.copy()
        nxt[1:, :] |= cur[:-1, :]
        nxt[:-1, :] |= cur[1:, :]
        nxt[:, 1:] |= nxt[:, :-1].copy()
        nxt[:, :-1] |= nxt[:, 1:].copy()
        dist[nxt & ~cur] = d
        cur = nxt
    return dist


def terrain_sources(areas, ci, z0, cfg, dungeon):
    """per outdoor area of the continent (no dungeon zone): its box on z0, the ground ids of its main walkable family and
    the decoration pieces standing on its walkable ground. A city gives its frame ground (the plain land round a town)"""
    fam_of = {}
    for name, d in cfg['families'].items():
        for row in d.get('grounds', []):
            if isinstance(row[0], int):
                fam_of.setdefault(row[0], name)
    import area_plan_decor as D
    decor_ids = {i for g in D.kits()['groups'].values() for i in g['ids']}
    out = []
    for a in areas:
        if a['cont'] != ci or a['kind'] not in ('zone', 'city', 'district') or a.get('copy_of') or dungeon(a):
            continue
        res = a['res']
        keys = [k for k in res['walk'] if k[2] == z0 and k in res['tiles']]
        if not keys:
            continue
        xs, ys = [k[0] for k in keys], [k[1] for k in keys]
        if a['kind'] == 'zone':
            count = {}
            for k in keys:
                gid = res['tiles'][k]['ground']
                count[gid] = count.get(gid, 0) + 1
            main = max(count, key=lambda i: (count[i], -i))
            fam = fam_of.get(main)
            grounds = sorted(i for i in count if (fam_of.get(i) == fam if fam else i == main)) or [main]
            decor = sorted({it[0] for k in keys for it in res['tiles'][k]['items'] if it[0] in decor_ids})
        else:
            grounds, decor = [res['manifest']['frame']['ground']], []
        out.append((min(xs), min(ys), max(xs), max(ys), grounds, decor))
    return out


def lay_terrain(tiles, owner, areas, ci, rec, city_ai, fallback, seed, client_pair, dungeon):
    """the land of a continent (phase 2): a coast LAND_REACH tiles round its areas (the surface tiles and frames), the
    ground of the nearest outdoor area's own floor (grass round a forest, bog round a marsh, marble round the sky) with a
    share of its decoration, then COAST_WATER tiles of water (earth) or lava (hell); past it nothing (the sky continent's
    islands float in the void). Seams wander by noise; the border pieces come after (Surface.borders). -> land tiles"""
    import numpy as np
    x1, y1, x2, y2 = rec['layout']['rect']
    z0 = rec['z']
    pad = LAND_REACH[1] + COAST_WATER + 2
    gx1, gy1 = x1 - pad, y1 - pad
    W, H = x2 - x1 + 1 + 2 * pad, y2 - y1 + 1 + 2 * pad
    occ = np.zeros((H, W), dtype=bool)
    for (x, y, z) in tiles:
        if z == z0 and gx1 <= x < gx1 + W and gy1 <= y < gy1 + H:
            occ[y - gy1, x - gx1] = True
    cap = LAND_REACH[1] + COAST_WATER
    dist = _grid_dist(occ, cap)
    cfg = WG.audit_cfg(client_pair)
    srcs = terrain_sources(areas, ci, z0, cfg, dungeon)
    theme = rec.get('theme')
    sea = {'earth': (cfg.get('water') or {}).get('families', {}).get('water_deep', {}).get('grounds', [[None]])[0][0],
           'hell': cfg['families'].get('lava', {}).get('grounds', [[None]])[0][0]}.get(theme)
    nz = WG._wave(WG.sub_seed(seed, rec['id'] + ':terrain'))
    wv = WG._wave(WG.sub_seed(seed, rec['id'] + ':seam'))
    lo, hi = LAND_REACH
    land = 0
    ys, xs = np.nonzero((dist > 0) & (dist <= cap))
    for yy, xx in zip(ys.tolist(), xs.tolist()):
        x, y = xx + gx1, yy + gy1
        k = (x, y, z0)
        if k in tiles:
            continue
        d = int(dist[yy, xx])
        reach = lo + (hi - lo) * min(1.0, max(0.0, 0.5 + nz(x, y) / 6.0))
        if d <= reach:
            best, bd = None, None
            for bx1, by1, bx2, by2, grounds, decor in srcs:
                dx, dy = max(bx1 - x, 0, x - bx2), max(by1 - y, 0, y - by2)
                dd = math.sqrt(dx * dx + dy * dy) + WG.BLEND_NOISE * wv(x, y)
                if bd is None or dd < bd:
                    best, bd = (grounds, decor), dd
            h = (x * 7919 + y * 104729) & 0xffff
            if best:
                grounds, decor = best
                t = dict(ground=grounds[h % len(grounds)], items=[], flags=0)
                if decor and (h % 1000) < TERRAIN_DECOR * 1000 and d >= 2:
                    t['items'].append((decor[(h // 7) % len(decor)], {}))
            else:
                t = dict(ground=fallback, items=[], flags=0)
        elif sea and d <= reach + COAST_WATER:
            t = dict(ground=sea, items=[], flags=0)
        else:
            continue
        tiles[k] = t
        owner[k] = city_ai
        land += 1
    return land


# ================================================================================================= polish (phase 2)
def spawn_entries(res):
    """one (x, y, z, name) per monster of the zone's spawns, at the tile spawn_xml puts it on"""
    out = []
    for s in res['spawns'] + ([res['boss']] if res.get('boss') else []):
        used = 0
        for dx, dy in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            if used >= s['count']:
                break
            if (s['x'] + dx, s['y'] + dy, s['z']) in res['walk']:
                out.append((s['x'] + dx, s['y'] + dy, s['z'], s['monster']))
                used += 1
    return out


def hunt_density(res, boss_name=None):
    """monsters a 100 walkable tiles off the protection zone, the boss left out (audit_hunts.py per100)"""
    tiles = sum(1 for t in res['walk'] if not (res['tiles'].get(t, {}).get('flags', 0) & PC.FLAG_PZ))
    n = sum(1 for e in spawn_entries(res) if not boss_name or e[3].lower() != boss_name.lower())
    return 100.0 * n / tiles if tiles else 0.0


def denser(plan, factor):
    """the plan with every pack spawn (not the boss room's) grown by factor"""
    p = copy.deepcopy(plan)
    for s in p['spawns']:
        if s['zone'] != 'boss':
            s['count'] = max(s['count'], int(math.ceil(s['count'] * factor)))
            s['pack'] = 2 if s['count'] >= 4 else 1
    return p


def look_polish(plan, res):
    """the zone's look pass: a hung piece whose wall run is cut and a block alone on the floor (audit_plan_look.py
    HANGING_CUT, LONE_PROP) come off their tile. -> pieces taken"""
    import audit_plan_look as AL
    gone = 0
    for code, x, y, z, text in AL.look_findings(plan, res):
        if code not in LOOK_POLISH or not text.startswith('id '):
            continue
        t = res['tiles'].get((x, y, z))
        iid = int(text.split()[1])
        if not t:
            continue
        keep = [it for it in t['items'] if it[0] != iid]
        gone += len(t['items']) - len(keep)
        t['items'] = keep
    return gone



def _open_tiles(res, keep_off):
    """walkable tiles off the protection zone whose eight neighbours are walkable and that keep off the given tiles"""
    walk, tiles = res['walk'], res['tiles']
    out = set()
    for t in walk:
        x, y, z = t
        if t in keep_off or (tiles.get(t, {}).get('flags', 0) & PC.FLAG_PZ) or not tiles.get(t):
            continue
        if any(it for it in tiles[t]['items']):
            continue
        if all((x + dx, y + dy, z) in walk for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            out.add(t)
    return out


def _keep_off(res, r=1):
    out = set()
    for x, y, z, _n in spawn_entries(res):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                out.add((x + dx, y + dy, z))
    b = res.get('boss')
    if b:
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                out.add((b['x'] + dx, b['y'] + dy, b['z']))
    return out


def _one_region(walk_floor, gone):
    """is the floor's walkable set, less `gone`, still one 4-connected region?"""
    left = set(walk_floor) - set(gone)
    if not left:
        return True
    start = next(iter(left))
    seen, todo = {start}, [start]
    while todo:
        x, y, z = todo.pop()
        for n in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z)):
            if n in left and n not in seen:
                seen.add(n)
                todo.append(n)
    return len(seen) == len(left)


def _place(res, picks):
    for t, iid in picks:
        res['tiles'][t]['items'].append((iid, {}))
        res['walk'].discard(t)


def _regions_ok(res, picks):
    """the pieces cut no floor of the area apart (each floor's walkable ground stays as connected as before)"""
    gone = {t for t, _i in picks}
    for z in {t[2] for t in gone}:
        fl = {t for t in res['walk'] if t[2] == z}
        before = _one_region(fl, ())
        if before and not _one_region(fl, gone):
            return False
        if not before:
            # a floor of several parts (stairs join them): no piece may close a 4-neighbour gap
            for (x, y, zz) in gone:
                ns = [(x + 1, y, zz), (x - 1, y, zz), (x, y + 1, zz), (x, y - 1, zz)]
                if sum(1 for n in ns if n in fl and n not in gone) < 4:
                    return False
    return True


def arena_polish(res, theme):
    """an act boss's room as an arena (phase 2): a ring of eight pillars and four fires round its middle, on open ground
    off the boss and the spawns, never closing a way. -> pieces placed"""
    import area_plan_decor as D
    r = res['zrect'].get('boss')
    kit = ARENA_KIT.get(theme)
    if not r or not kit:
        return 0
    groups = D.kits()['groups']
    if kit[0] not in groups or kit[1] not in groups:
        return 0
    x1, y1, x2, y2, z = r
    room = [t for t in res['walk'] if t[2] == z and x1 <= t[0] <= x2 and y1 <= t[1] <= y2]
    if len(room) < ARENA_MIN[0] * ARENA_MIN[1] // 2:
        return 0
    cx = sum(t[0] for t in room) / float(len(room))
    cy = sum(t[1] for t in room) / float(len(room))
    rad = min(x2 - x1, y2 - y1) / 2.0
    cand = _open_tiles(res, _keep_off(res)) & set(room)
    picks, used = [], set()
    rings = [(0.5, 8, 0.0, kit[0]), (0.78, 4, math.pi / 4, kit[1])]
    for frac, n, off, gname in rings:
        ids = groups[gname]['ids']
        for i in range(n):
            a = off + 2 * math.pi * i / n
            px, py = cx + frac * rad * math.cos(a), cy + frac * rad * math.sin(a)
            near = sorted((t for t in cand if t not in used and abs(t[0] - px) <= 3 and abs(t[1] - py) <= 3
                           and all(max(abs(t[0] - u[0]), abs(t[1] - u[1])) >= 3 for u in used)),
                          key=lambda t: ((t[0] - px) ** 2 + (t[1] - py) ** 2, t))
            if near:
                used.add(near[0])
                picks.append((near[0], ids[(near[0][0] * 7 + near[0][1]) % len(ids)]))
    if not picks or not _regions_ok(res, picks):
        return 0
    _place(res, picks)
    # a pillar alone on the floor reads as a stray block (audit_plan_look.py LONE_PROP): candles at its foot
    cids = groups.get('candles', {}).get('ids') or []
    pil = set(groups[kit[0]]['ids'])
    for t, iid in picks:
        if iid not in pil or not cids:
            continue
        for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1)):
            n = (t[0] + dx, t[1] + dy, t[2])
            if n in res['walk'] and res['tiles'].get(n) and not res['tiles'][n]['items']:
                res['tiles'][n]['items'].append((cids[(n[0] + n[1]) % len(cids)], {}))
                break
    return len(picks)


def embers(res, theme, seed):
    """fires in the hunt zones of a theme (EMBERS: the sky burns, phase 2), on open ground off the spawns. -> placed"""
    import area_plan_decor as D
    spec_ = EMBERS.get(theme)
    if not spec_:
        return 0
    names, per, gap = spec_
    groups = D.kits()['groups']
    ids = [i for n in names if n in groups for i in groups[n]['ids']]
    if not ids:
        return 0
    boss = res['zrect'].get('boss')
    cand = sorted(t for t in _open_tiles(res, _keep_off(res, 2))
                  if not (boss and t[2] == boss[4] and boss[0] - 2 <= t[0] <= boss[2] + 2 and boss[1] - 2 <= t[1] <= boss[3] + 2))
    rng = random.Random(seed)
    rng.shuffle(cand)
    want = len(res['walk']) // per
    picks, used = [], []
    for t in cand:
        if len(picks) >= want:
            break
        if any(u[2] == t[2] and max(abs(u[0] - t[0]), abs(u[1] - t[1])) < gap for u in used):
            continue
        used.append(t)
        picks.append((t, ids[rng.randrange(len(ids))]))
    if picks and not _regions_ok(res, picks):
        return 0
    _place(res, picks)
    return len(picks)


def play_band(lo, hi):
    """The band the planner takes: its lowest tier is 8, a band spans 5 levels at least."""
    return [max(lo, 8), max(hi, lo + 5, 13)]


def zone_tries():
    """plan changes tried in turn when a zone does not compile cleanly: water off, then plateaus, then the ruins"""
    def drop(*keys):
        return lambda p: {k: v for k, v in p.items() if k not in keys}
    return (drop('water'), drop('water', 'waterfalls', 'plateaus'),
            drop('water', 'waterfalls', 'plateaus', 'buildings', 'ruin'))


# ================================================================================================= build
def build_campaign(spec, seed=None, profile=None, client_pair=None, items_xml=None, log=print, progress=None):
    step = progress or (lambda *_a: None)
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
    errs = layout_errors(spec)
    if errs:
        raise WG.WorldError('the campaign layout has errors:\n' + '\n'.join(errs))
    feat = {k: False for k in WG.FEATURES}
    feat['blend'] = bool((spec.get('features') or {}).get('blend', True)) if spec.get('features') is not False else False
    cat = C.catalogue(client_pair=client_pair)
    kit = WG.D.kits()
    brush = kit['brushes']
    ci_ = cat['items']
    ids = (ci_['hole'], ci_['ladder'], ci_['portal'], brush['stairs_up'], brush['stairs_up_west'], brush['stairs_down_ground'])
    HOLE, LADDER, PORTAL = ids[0], ids[1], ids[2]
    WG.SPECIAL.clear()
    WG.SPECIAL.update(ids)
    mons = C.monsters()
    qa, gaps = [], []
    E = lambda m: qa.append(('ERROR', m))
    W = lambda m: qa.append(('WARN', m))
    areas, conts = [], []
    layouts = world_layout(spec)
    camp = spec['campaign']
    nconts = len(camp['continents'])
    occupied = set()
    gates, zones_out, cities_out = [], [], []
    town = 0
    for ci, cont in enumerate(camp['continents']):
        theme = WG.THEMES[cont['theme']]
        z0 = cont.get('z', 7)
        lay = layouts[ci]
        boxes = lay['boxes']
        rec = dict(id=cont['id'], name=cont['name'], theme=cont['theme'], z=z0, layout=dict(rect=lay['rect'], coast=lay['coast']),
                   cities=[], zones=[], links=[], gaps=[], joints=[])
        conts.append(rec)
        # ---- the cities (and districts)
        for act in cont['acts']:
            city = act.get('city')
            if not city:
                continue
            town += 1
            crng = random.Random(WG.sub_seed(spec['_seed'], city['id']))
            cb, g = pick_biome(city.get('biome', [theme['city']]), cat, theme, city['id'])
            rec['gaps'] += g
            houses = city.get('houses', 4)
            shops = city.get('shops', 2)
            step(ci, nconts, 'city', 1, 1, city['id'])
            if houses <= SMALL_CITY_HOUSES:
                fake = dict(id=city['id'], name=city['name'], city=dict(size=city['size'], name=city['name'],
                                                                        **{k: city[k] for k in ('plaza', 'shops', 'houses') if k in city}))
                plan = WG.city_plan(fake, boxes[city['id']], z0, cb, WG.sub_seed(spec['_seed'], city['id'] + ':city'), {})
                for zz in plan['zones']:
                    if zz['id'] == 'tproom':
                        zz['size'] = list(TPROOM_SIZE)
            else:
                plan = big_city_plan(city, '%s_city' % city['id'], boxes[city['id']], z0, cb,
                                     WG.sub_seed(spec['_seed'], city['id'] + ':city'), min(houses, CORE_HOUSES), shops)
            cplan, cres = WG.compile_or_fail(plan, client_pair, log)
            areas.append(dict(id=cplan['id'], kind='city', cont=ci, res=cres, plan=cplan))
            occupied |= set(cres['tiles'])
            tp = cres['zrect']['tproom']
            landing = ((tp[0] + tp[2]) // 2, (tp[1] + tp[3]) // 2, tp[4])
            if landing not in cres['walk']:
                raise WG.WorldError('%s: the teleport room has no walkable middle' % cplan['id'])
            crec = dict(id=city['id'], area=cplan['id'], name=city['name'], act=act['id'], cont=ci, town=town,
                        landing=landing, districts=[], serves=[], wandering_paths=bool(city.get('wandering_paths')), npcs=[])
            for k, n in enumerate(districts_of(city)):
                did = '%s_d%d' % (city['id'], k + 1)
                step(ci, nconts, 'district', k + 1, len(districts_of(city)), did)
                dplan = big_city_plan(city, did, boxes[did], z0, cb, WG.sub_seed(spec['_seed'], did), n, 0, district=True)
                dplan['exit'] = dict(zone='plaza', to=dict(x=landing[0], y=landing[1], z=landing[2]))
                dplan, dres = WG.compile_or_fail(dplan, client_pair, log)
                areas.append(dict(id=did, kind='district', cont=ci, res=dres, plan=dplan))
                occupied |= set(dres['tiles'])
                crec['districts'].append(dict(id=did, arrival=list(dres['arrival'])))
            rec['cities'].append(crec)
            _ = crng
        # ---- the zones, in order
        allz = [(act, z) for act in cont['acts'] for z in act['zones']]
        hub = None
        hub_of = {}
        for act in cont['acts']:
            if act.get('city'):
                hub = next(c for c in rec['cities'] if c['id'] == act['city']['id'])
            hub_of[act['id']] = hub
            hub['serves'].append(act['id'])
        zres = {}
        taken = set()
        prev_med = 0
        for k, (act, cz) in enumerate(allz):
            box = boxes[cz['id']]
            prev_box = boxes[allz[k - 1][1]['id']] if k else None
            next_box = boxes[allz[k + 1][1]['id']] if k + 1 < len(allz) else None
            exit_ = side_toward(box, next_box) if next_box else (OPP[side_toward(box, prev_box)] if prev_box else 'e')
            entry = side_toward(box, prev_box) if prev_box else OPP[exit_]
            if entry == exit_:
                entry = OPP[exit_]
            zrng = random.Random(WG.sub_seed(spec['_seed'], 'zone:' + cz['id']))
            zb, g = pick_biome(cz['biome'], cat, theme, cz['id'])
            rec['gaps'] += g
            kind = cat['biomes'][zb]['kind']
            lo, hi = cz['level']
            band = play_band(lo, hi)
            words = cz.get('words') or theme['words']
            # phase 2: monsters inside the band first, and none twice the level of the zone before (a `danger` step of
            # audit_hunt_transitions.py)
            ceil_ = int(STEP_CEILING * max(prev_med, 8)) if prev_med else None
            mlist = WG.pick_monsters(band, words, zrng, k=2 if cz['size'][0] < 100 else 3, taken=taken, in_band=True,
                                     ceiling=ceil_)
            taken.update(mlist)
            lv_ = sorted((mons.get(n.lower()) or {}).get('level') or 0 for n in mlist)
            prev_med = lv_[len(lv_) // 2] if lv_ else prev_med
            boss = cz.get('boss')
            boss_m = mons[boss.lower()]['name'] if boss and boss.lower() in mons else None
            hub = hub_of[act['id']]
            players, target = zone_density(spec, act, cz)
            step(ci, nconts, 'zone', k + 1, len(allz), cz['id'])
            # phase 2: hunt zones a third of the box; a box they do not fit takes the quarter of phase 1
            # a dungeon (hall, crypt, vault) keeps the quarter rooms: its thirds leave long empty halls (audit sparse)
            for div in ((4,) if kind == 'dungeon' else (ZONE_DIV, 4)):
                st_ = zrng.getstate()
                plan = zone_plan(cz, box, z0, zb, kind, WG.sub_seed(spec['_seed'], cz['id']), mlist, entry, exit_,
                                 hub['landing'], theme, zrng, boss_m, spawn_target=target, band=band, div=div)
                try:
                    plan, res = WG.compile_or_fail(plan, client_pair, log, zone_tries())
                    break
                except WG.WorldError:
                    if div == 4:
                        raise
                    zrng.setstate(st_)
            dens = hunt_density(res, boss_m)
            for _grow in range(DENSITY_PASSES):
                if not 0 < dens < DENSITY_LOW:
                    break
                # the packs grow toward DENSITY_GOAL, again while a big floor leaves them short; the plan that
                # changed nothing else compiles the same way
                try:
                    p2, r2 = WG.compile_or_fail(denser(plan, DENSITY_GOAL / dens), client_pair, log)
                    d2 = hunt_density(r2, boss_m)
                    if d2 <= dens:
                        break
                    plan, res, dens = p2, r2, d2
                except WG.WorldError as e:
                    W('zone %s: the denser packs did not compile (%s)' % (cz['id'], str(e)[:120]))
                    break
            polish = dict(look=look_polish(plan, res), arena=arena_polish(res, cont['theme']) if boss_m else 0,
                          embers=embers(res, cont['theme'], WG.sub_seed(spec['_seed'], cz['id'] + ':embers')))
            areas.append(dict(id=plan['id'], kind='zone', cont=ci, res=res, plan=plan))
            clash = occupied & set(res['tiles'])
            if clash:
                E('zone %s shares %d tile(s) with an area before it' % (cz['id'], len(clash)))
            occupied |= set(res['tiles'])
            zres[cz['id']] = res
            bossrec = None
            if boss:
                r = res['zrect'].get('boss')
                at = None
                if res.get('boss'):
                    at = (res['boss']['x'], res['boss']['y'], res['boss']['z'])
                elif r:
                    c = ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2, r[4])
                    near = sorted((t for t in res['walk'] if t[2] == r[4] and r[0] <= t[0] <= r[2] and r[1] <= t[1] <= r[3]),
                                  key=lambda t: (abs(t[0] - c[0]) + abs(t[1] - c[1]), t[1], t[0]))
                    at = near[0] if near else None
                if at is None:
                    E('zone %s: the boss room has no walkable tile' % cz['id'])
                bossrec = dict(name=boss, at=list(at) if at else None, missing=boss_m is None,
                               room=list(r) if r else None, spawn=boss_m is not None)
            zr = dict(id=cz['id'], name=cz['name'], act=act['id'], act_name=act['name'], cont=cont['id'],
                      level=list(cz['level']), biome=zb, kind=kind, size=list(cz['size']), floors=plan['floors'],
                      minutes=cz.get('minutes'), box=list(box), start=list(res['arrival']), monsters=sorted(set(mlist)),
                      boss=bossrec, hub=hub['id'], entry=entry, exit=exit_,
                      features=sorted(k_ for k_ in ('water', 'plateaus', 'waterfalls', 'buildings') if plan.get(k_)),
                      players_per_copy=players, spawn_target=target, spawns_per_copy=len(res['spawns']), polish=polish,
                      monsters_per_copy=sum(s_['count'] for s_ in res['spawns']), copies=[])
            if len(res['spawns']) < target:
                (E if target >= players / 2.0 else W)('zone %s: %d spawn blocks for %d players a copy (target %d)' % (
                    cz['id'], len(res['spawns']), players, target))
            rec['zones'].append(zr)
            zones_out.append(zr)
        # ---- the chain: zone k to zone k + 1 on foot, a gate on the link between two acts
        for k in range(len(allz) - 1):
            (act_a, za), (act_b, zb_) = allz[k], allz[k + 1]
            ra, rb = zres[za['id']], zres[zb_['id']]
            pid = '%s_link_%s' % (cont['id'], zb_['id'])[:40]
            lb, g = pick_biome([WG.THEMES[cont['theme']]['link']], cat, theme, pid)
            ca = WG.joint_candidates(ra, z0, WG.box_center(boxes[zb_['id']]))
            cb_ = WG.joint_candidates(rb, z0, WG.box_center(boxes[za['id']]))
            # a hole over a deeper floor of its own zone would put the cave into it: keep the holes whose cave floor is
            # clear round them (a multi-floor zone keeps its link near its rim)
            def clear_below(t, r=9):
                return not any((t[0] + ddx, t[1] + ddy, z0 + 1) in occupied for ddx in range(-r, r + 1) for ddy in range(-r, r + 1))
            ca = [t for t in ca if clear_below(t)] if za.get('floors', 1) > 1 else ca
            cb_ = [t for t in cb_ if clear_below(t)] if zb_.get('floors', 1) > 1 else cb_
            if not ca or not cb_:
                raise WG.WorldError('link %s: no tile for a hole' % pid)
            band = play_band(*(za['level'] if za['level'][0] <= zb_['level'][0] else zb_['level']))
            got, why = None, []
            step(ci, nconts, 'link', k + 1, len(allz) - 1, pid)
            for tri, (ia, ib) in enumerate(((0, 0), (6, 6), (20, 20), (45, 45), (90, 90), (150, 150))):
                if ia >= len(ca) or ib >= len(cb_):
                    continue
                lplan = WG.link_plan(dict(name=cont['name']), pid, ca[ia], cb_[ib], z0 + 1, lb,
                                     WG.sub_seed(spec['_seed'], pid) + tri, band)
                if lplan['size'][0] > 200 or lplan['size'][1] > 200:
                    why.append('try %d: the cave would be %dx%d' % (tri, lplan['size'][0], lplan['size'][1]))
                    continue
                try:
                    lp, lres = WG.compile_or_fail(lplan, client_pair, log)
                except WG.WorldError as e:
                    why.append('try %d: %s' % (tri, str(e)[:160]))
                    continue
                hit = occupied & set(lres['tiles'])
                if hit:
                    who = sorted({a_['id'] for a_ in areas for t_ in list(hit)[:50] if t_ in a_['res']['tiles']})
                    why.append('try %d: the cave meets %d tile(s) of %s' % (tri, len(hit), ', '.join(who)))
                    continue
                ends = []
                for hres_, cands_ in ((ra, ca[ia:]), (rb, cb_[ib:])):
                    e = None
                    for t in cands_[:400]:
                        bt = (t[0], t[1], t[2] + 1)
                        if bt in lres['walk'] and WG.free(lres['tiles'], bt) and (bt[0], bt[1] + 1, bt[2]) in lres['walk'] \
                                and bt not in WG.spawn_tiles(lres):
                            e = (t, bt)
                            break
                    ends.append(e)
                if all(ends):
                    got = (lp, lres, ends)
                    break
                why.append('try %d: no hole over the cave' % tri)
            if got is None:
                raise WG.WorldError('link %s: no cave between %s and %s fits (%s)' % (pid, za['id'], zb_['id'], '; '.join(why)))
            lp, lres, ends = got
            areas.append(dict(id=pid, kind='link', cont=ci, res=lres, plan=lp))
            occupied |= set(lres['tiles'])
            aid = None
            if act_a['id'] != act_b['id']:
                aid = GATE_ACTION_BLOCK[0] + len(gates)
                if aid > GATE_ACTION_BLOCK[1]:
                    raise WG.WorldError('more gates than the block %d-%d holds' % GATE_ACTION_BLOCK)
                gates.append(dict(id='%s_to_%s' % (act_a['id'], act_b['id']), kind='hole', aid=aid, at=list(ends[0][0]),
                                  from_act=act_a['id'], to_act=act_b['id'], zone=za['id'], next_zone=zb_['id'],
                                  boss=za.get('boss'), cont=cont['id'], to=list(ends[0][1])))
            rec['joints'].append((ends[0][0], ends[0][1], aid))
            rec['joints'].append((ends[1][0], ends[1][1], None))
            rec['links'].append(dict(id=pid, zones=[za['id'], zb_['id']], biome=lb, z=z0 + 1, gate=aid,
                                     holes=[list(e[0]) for e in ends], ladders=[list(e[1]) for e in ends], act=act_a['id']
                                     if act_a['id'] == act_b['id'] else None))
        # ---- the copies (layers): every zone of an act and the links inside it, moved by the act's copy offset
        by_area = {a['id']: a for a in areas}
        zrec = {z['id']: z for z in rec['zones']}
        for act in cont['acts']:
            n = zone_copies(spec, act, act['zones'][0])
            inner = [l for l in rec['links'] if l['act'] == act['id']]
            for z in act['zones']:
                zr = zrec[z['id']]
                b = zr['boss']
                zr['copies'].append(dict(copy=0, area=z['id'], dx=0, dy=0, origin=list(zres[z['id']]['origin']),
                                         box=zr['box'], start=zr['start'], entry=zr['start'], cap=zr['players_per_copy'],
                                         spawns=zr['spawns_per_copy'], boss_at=b['at'] if b else None))
            for i in range(1, n):
                dx, dy, block = lay['copies'][(act['id'], i)]
                step(ci, nconts, 'copy', i, n - 1, '%s_c%d' % (act['id'], i))
                for src_id in [z['id'] for z in act['zones']] + [l['id'] for l in inner]:
                    src = by_area[src_id]
                    res = WG.shift_result(src['res'], dx, dy)
                    res['tiles'] = copy.deepcopy(res['tiles'])
                    res['frame'] = copy.deepcopy(res['frame'])
                    cid = '%s_c%d' % (src_id, i)
                    outside = [t for t in list(res['tiles']) + list(res['frame'])
                               if not (block[0] <= t[0] <= block[2] and block[1] <= t[1] <= block[3])]
                    if outside:
                        E('copy %s: %d tile(s) outside its block %s' % (cid, len(outside), block))
                    clash = occupied & set(res['tiles'])
                    if clash:
                        E('copy %s shares %d tile(s) with another area' % (cid, len(clash)))
                    occupied |= set(res['tiles'])
                    areas.append(dict(id=cid, kind=src['kind'], cont=ci, res=res, plan=dict(src['plan'], id=cid),
                                      copy_of=src_id, copy=i, offset=(dx, dy)))
                    if src['kind'] == 'zone':
                        zr = zrec[src_id]
                        b = zr['boss']
                        zr['copies'].append(dict(copy=i, area=cid, dx=dx, dy=dy, origin=list(res['origin']),
                                                 box=[zr['box'][0] + dx, zr['box'][1] + dy, zr['box'][2] + dx, zr['box'][3] + dy],
                                                 start=list(res['arrival']), entry=list(res['arrival']),
                                                 cap=zr['players_per_copy'], spawns=len(res['spawns']),
                                                 boss_at=[b['at'][0] + dx, b['at'][1] + dy, b['at'][2]] if b and b['at'] else None))
                for l in inner:
                    for h_, l_ in zip(l['holes'], l['ladders']):
                        rec['joints'].append(((h_[0] + dx, h_[1] + dy, h_[2]), (l_[0] + dx, l_[1] + dy, l_[2]), None))
        for zr in rec['zones']:
            zr['capacity'] = sum(c_['cap'] for c_ in zr['copies'])
    # ================================================================================== merge
    step(nconts, nconts, 'merge', 1, 1, spec['id'])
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
    dungeon = lambda ar: (cat['biomes'].get(ar['plan'].get('biome')) or {}).get('kind') == 'dungeon'
    for ai, ar in enumerate(areas):
        own = ar['res']['tiles']
        trim = dungeon(ar) and ar['kind'] == 'zone'
        for k, t in sorted(ar['res']['frame'].items()):
            # phase 2: a dungeon zone's earth frame keeps DUNGEON_FRAME tiles behind its walls on the surface; the
            # continent's terrain takes the rest (it was a wide earth sheet round the halls, crypts and vaults)
            if trim and k[2] == ar['res']['origin'][2] and not _near(own, k, DUNGEON_FRAME):
                continue
            if k not in tiles:
                tiles[k] = t
                owner[k] = ai
    land = 0
    for ci, rec in enumerate(conts):
        city = next(a for a in areas if a['id'] == rec['cities'][0]['area'])
        g = city['res']['manifest']['frame']['ground']
        z0 = rec['z']
        city_ai = areas.index(city)
        if spec.get('land', 'fill') == 'fill':
            land += lay_terrain(tiles, owner, areas, ci, rec, city_ai, g, spec['_seed'], client_pair, dungeon)
        rec['land_ground'] = g
    if feat['blend']:
        surf = WG.Surface(tiles, walk, areas, client_pair)
        surf.borders(conts, every=True)
    # ================================================================================== joints, portals, houses
    for rec in conts:
        for hole, ladder, aid in rec['joints']:
            tiles[hole]['items'].append((HOLE, {'aid': aid} if aid else {}))
            tiles[ladder]['items'].append((LADDER, {}))
    by_id = {a['id']: a for a in areas}
    portals = []
    for ci, rec in enumerate(conts):
        for crec in rec['cities']:
            cres = by_id[crec['area']]['res']
            tp = cres['zrect']['tproom']
            land_ = crec['landing']
            spots = [t for t in sorted(cres['walk']) if t[2] == tp[4] and tp[0] <= t[0] <= tp[2] and tp[1] <= t[1] <= tp[3]
                     and WG.plain(tiles, t) and max(abs(t[0] - land_[0]), abs(t[1] - land_[1])) >= 2]
            spots.sort(key=lambda t: (abs(t[1] - tp[1]), t[0]))
            targets = []
            for act_id in crec['serves']:
                first = next(z for z in rec['zones'] if z['act'] == act_id)
                for cp in first['copies']:
                    targets.append(('zone', cp['area'], tuple(cp['start'])))
            targets += [('district', d['id'], tuple(d['arrival'])) for d in crec['districts']]
            placed = []
            for kind, name, dest in targets:
                t = next((s for s in spots if all(max(abs(s[0] - p[0]), abs(s[1] - p[1])) >= 2 for p in placed)
                          and PC._simple(walk, s)), None)
                if t is None:
                    E('%s: the teleport room has no free tile for the portal to %s' % (crec['area'], name))
                    continue
                placed.append(t)
                tiles[t]['items'].append((PORTAL, {'tele': dest}))
                portals.append(dict(cont=rec['id'], city=crec['id'], kind=kind, at=list(t), to=list(dest), target=name))
            crec['tp_portals'] = [p for p in portals if p.get('city') == crec['id']]
    towns = []
    for ci, rec in enumerate(conts):
        for crec in rec['cities']:
            cres = by_id[crec['area']]['res']
            temple = next(r for r in cres['buildings'] if r['kind'] == 'temple')
            inner = [t for t in temple['foot'] if t in walk and t not in temple['walls'] and t not in temple['door']
                     and WG.plain(tiles, t) and t != temple['npc']]
            door = temple['door'][0]
            inner.sort(key=lambda t: (max(abs(t[0] - door[0]), abs(t[1] - door[1])), t[1], t[0]))
            if len(inner) < 4:
                raise WG.WorldError('%s: the temple has no room inside' % crec['area'])
            crec['temple'] = inner[1]
            crec['temple_inner'] = inner
            towns.append((crec['town'], crec['name'], crec['temple']))
        rec['temple'] = rec['cities'][0]['temple']
    # the NPCs of every city (phase 2): the priest in the temple, the banker in the depot, a shopkeeper per shop (O860
    # NPC files of the generated world), and on the plaza the spots of our own NPCs that the server places at startup
    # (campaign_core.lua K.npcPlan): the Apothecary, the Gambler, the Loot Buyer, the Material Broker, the act's quest
    # giver, and in the city that asks for it the Guia das Sendas (system Sendas Errantes, owner 2026-12-11)
    world_npcs = place_city_npcs(spec, conts, by_id, tiles, walk, E)
    # travel: the gate portal at the end of a continent's last act leads to the next continent's first temple; a portal
    # in each later first temple goes back to the previous continent's (the way home is never locked)
    travel = []
    for ci, rec in enumerate(conts):
        if ci + 1 < len(conts):
            last = rec['zones'][-1]
            res = zres_of(areas, last['id'])
            toward = tuple(last['boss']['at']) if last.get('boss') and last['boss']['at'] else None
            cands = [t for t in WG.joint_candidates(res, rec['z'] if not toward else toward[2],
                                                    toward[:2] if toward else WG.box_center(tuple(last['box'])))
                     if WG.plain(tiles, t) and PC._simple(walk, t)]
            if not cands:
                E('%s: no free tile for the gate portal to %s' % (last['id'], conts[ci + 1]['id']))
            else:
                t = cands[0]
                aid = GATE_ACTION_BLOCK[0] + len(gates)
                if aid > GATE_ACTION_BLOCK[1]:
                    raise WG.WorldError('more gates than the block %d-%d holds' % GATE_ACTION_BLOCK)
                nxt = conts[ci + 1]
                tiles[t]['items'].append((PORTAL, {'tele': nxt['temple'], 'aid': aid}))
                first_act = camp['continents'][ci + 1]['acts'][0]['id']
                gates.append(dict(id='%s_to_%s' % (last['act'], first_act), kind='portal', aid=aid, at=list(t),
                                  from_act=last['act'], to_act=first_act, zone=last['id'],
                                  next_zone=nxt['zones'][0]['id'], boss=(last.get('boss') or {}).get('name'),
                                  cont=rec['id'], to=list(nxt['temple'])))
                travel.append(dict(cont=rec['id'], kind='gate', at=list(t), to=list(nxt['temple']), target=nxt['id']))
        if ci:
            crec = rec['cities'][0]
            far = [t for t in reversed(crec['temple_inner']) if t != crec['temple'] and PC._simple(walk, t)
                   and max(abs(t[0] - crec['temple'][0]), abs(t[1] - crec['temple'][1])) >= 2]
            if not far:
                E('%s: no free tile in the temple for the way back' % crec['area'])
            else:
                prev = conts[ci - 1]
                tiles[far[0]]['items'].append((PORTAL, {'tele': prev['temple']}))
                travel.append(dict(cont=rec['id'], kind='return', at=list(far[0]), to=list(prev['temple']),
                                   target=prev['id']))
    # houses
    houses, house_of, doors = [], {}, {}
    beds = WG.bed_pair(items_xml)
    hid = 0
    rent = spec.get('house_rent', 25)
    for ci, rec in enumerate(conts):
        for crec in rec['cities']:
            crec['houses'] = 0
            for area_id in [crec['area']] + [d['id'] for d in crec['districts']]:
                cres = by_id[area_id]['res']
                for r in cres['buildings']:
                    if r['kind'] != 'house':
                        continue
                    hid += 1
                    crec['houses'] += 1
                    ht = sorted(t for t in r['foot'] if t not in r['walls'])
                    for t in ht:
                        house_of[t] = hid
                    for t in r['door']:
                        for iid, _a in tiles[t]['items']:
                            if iid in r['door_ids']:
                                doors[(t, iid)] = hid if hid < 256 else 255
                    inside = [t for t in ht if t in walk and WG.plain(tiles, t) and t not in r['door'] and t not in r['inside']]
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
                    houses.append(dict(id=hid, name='%s, House %d' % (crec['name'], hid), entry=tuple(r['outside'][0]),
                                       rent=rent * len(ht), town=crec['town'], size=len(ht), building=r['id'], tiles=len(ht),
                                       door=[list(t) for t in r['door']], area=area_id,
                                       bed_spot=[list(t) for t in spot] if spot else None, bed=bed))
    if hid > 255:
        E('%d houses: a door id is one byte (at most 255)' % hid)
    if not beds:
        gaps.append('beds: our tables know no engine bed; each house lists its bed spot (give --items-xml of the base '
                    'server to place the stock bed pair)')
    # ================================================================================== QA
    edges_all = WG.map_edges(tiles, walk, ids)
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
        rec['reach'] = dict(walkable=len(mine), reached=len(mine) - len(miss), unreached=len(miss), foreign=len(other))
        if miss:
            E('%s: %d walkable tile(s) not reached from the temple (first %s)' % (rec['id'], len(miss), sorted(miss)[0]))
        if other:
            E('%s: %d tile(s) of another continent reached without the travel portals' % (rec['id'], len(other)))
        # the chain on foot: each zone's start reached from the previous zone's start without a portal
        rec['chain'] = []
        for k in range(len(rec['zones']) - 1):
            a, b = rec['zones'][k], rec['zones'][k + 1]
            fd = C.tile_reach(walk, tuple(a['start']), (), foot)
            okk = tuple(b['start']) in fd
            rec['chain'].append(dict(zones=[a['id'], b['id']], on_foot=okk))
            if not okk:
                E('%s: zone %s is not reached on foot from %s' % (rec['id'], b['id'], a['id']))
            if any(cont_of.get(t) != ci for t in fd):
                E('%s: zone %s reaches another continent on foot' % (rec['id'], a['id']))
        # every copy: each walkable tile of it reached on foot from its own entry
        for zr in rec['zones']:
            for cp in zr['copies']:
                fd = C.tile_reach(walk, tuple(cp['entry']), (), foot)
                aw = by_id[cp['area']]['res']['walk'] & walk
                lost = aw - set(fd)
                cp['reached'] = not lost
                if lost:
                    E('copy %s: %d walkable tile(s) not reached on foot from its entry' % (cp['area'], len(lost)))
    if len(conts) > 1:
        dist = C.tile_reach(walk, conts[0]['temple'], (), edges_all)
        for rec in conts[1:]:
            if rec['temple'] not in dist:
                E('the temple of %s is not reached from %s over the gates' % (rec['id'], conts[0]['id']))
    for p in portals:
        if tuple(p['to']) not in walk:
            E('portal at %s lands on a tile nobody can stand on %s' % (p['at'], p['to']))
    for gt in gates:
        t = tiles.get(tuple(gt['at']))
        if not t or not any(a.get('aid') == gt['aid'] for _i, a in t['items']):
            E('gate %s at %s lost its action id %d' % (gt['id'], gt['at'], gt['aid']))
    low = [k for k in tiles if k[0] < CAMPAIGN_MIN or k[1] < CAMPAIGN_MIN]
    if low:
        E('%d tile(s) below x / y %d (first %s): an instance grid may lie there' % (len(low), CAMPAIGN_MIN, sorted(low)[0]))
    for rec in conts:
        for crec in rec['cities']:
            cities_out.append(dict(id=crec['id'], name=crec['name'], cont=rec['id'], act=crec['act'], town=crec['town'],
                                   temple=list(crec['temple']), landing=list(crec['landing']), area=crec['area'],
                                   districts=crec['districts'], serves=crec['serves'], houses=crec['houses'],
                                   tp_portals=crec['tp_portals'], npcs=crec['npcs']))
    waypoints = [dict(zone=z['id'], name=z['name'], act=z['act'], cont=z['cont'], at=z['start'], hub=z['hub'])
                 for z in zones_out]
    acts = []
    for cont in camp['continents']:
        for act in cont['acts']:
            zs = [z for z in zones_out if z['act'] == act['id']]
            acts.append(dict(id=act['id'], name=act['name'], cont=cont['id'], city=(act.get('city') or {}).get('id'),
                             zones=[z['id'] for z in zs], level=[min(z['level'][0] for z in zs), max(z['level'][1] for z in zs)],
                             minutes=sum(z['minutes'] or 0 for z in zs)))
    npcs_out = [dict(n, city=c['id'], cont=c['cont']) for c in cities_out for n in c['npcs']]
    campaign = dict(acts=acts, zones=zones_out, gates=gates, cities=cities_out, waypoints=waypoints, npcs=npcs_out,
                    hunt_teleport_room=False, places=campaign_places(cities_out, zones_out, tiles, walk),
                    missing_bosses=missing_bosses(spec), gate_block=list(GATE_ACTION_BLOCK), min_xy=CAMPAIGN_MIN)
    door_ids = set().union(*[r['door_ids'] for a in areas for r in a['res']['buildings']] or [set()])
    return dict(spec=spec, tiles=tiles, walk=walk, owner=owner, areas=areas, conts=conts, houses=houses, house_of=house_of,
                doors=doors, towns=towns, portals=portals, travel=travel, qa=qa, gaps=gaps, ids=ids, land=land,
                client_pair=client_pair, features=feat, npcs=world_npcs, campaign=campaign, door_ids=door_ids)


# ================================================================================================= NPCs
# our own NPCs of every city (data/npc/<name>.xml of the repository): kind, NPC file name. The server places them at the
# spots of the campaign data (campaign.lua, K.npcPlan); one that already stands near (the per-temple placements of
# item_prices.lua, professions.lua) is left alone
CITY_NPCS = (('apothecary', 'Veyra the Apothecary'), ('gambler', 'Mordecai Ashwager'), ('loot_buyer', 'Loot Buyer'),
             ('broker', 'Material Broker'), ('quest', 'Warden Ysolde'))
PATHWARDEN = 'Pathwarden'   # the Guia das Sendas of data/npc/Pathwarden.xml (wandering_paths.lua places it)
NPC_GAP = 3                 # tiles between two NPC spots of a plaza (and from a portal or a building's NPC spot)


_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos')


def _config_rows(name, pattern):
    """[(place name, number)] of the resolver calls of a config whose entry carries the number (regex group 2)"""
    try:
        text = open(os.path.join(_SCRIPTS, name), encoding='utf-8').read()
    except OSError:
        return []
    return [(m.group(1), int(m.group(2))) for m in re.finditer(pattern, text)]


def campaign_places(cities, zones, tiles, walk):
    """the rooms of the world places table (O969 "Rooms the world needs") the campaign gives, by place name: the
    Descent and raid portals and the Christmas tree on the first city's plaza (a clear 3 x 3), the gathering grounds by
    their tier's character level and the rumour grounds by their level, each a point off the camp in the zone whose band
    holds the level (the nearest band else). The rest stay NEEDS rows (server/README.md "Campaign phase 2")"""
    used = []

    def plain(t):
        tile = tiles.get(t)
        return bool(t in walk and tile and WG.plain(tiles, t))

    def clear(t, r=1):
        return all(plain((t[0] + dx, t[1] + dy, t[2])) for dx in range(-r, r + 1) for dy in range(-r, r + 1))

    def far(t, d):
        return all(max(abs(t[0] - u[0]), abs(t[1] - u[1])) >= d or t[2] != u[2] for u in used)

    def ring(c, rmax, ok):
        for r in range(2, rmax + 1):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) == r:
                        t = (c[0] + dx, c[1] + dy, c[2])
                        if ok(t):
                            used.append(t)
                            return [t[0], t[1], t[2]]
        return None

    out = {}
    if cities and cities[0].get('temple'):
        tp = tuple(cities[0]['temple'])
        for name in ('portal.descent.main', 'portal.raid.main', 'xmas.tree'):
            p = ring(tp, 24, lambda t: clear(t) and far(t, 4))
            if p:
                out[name] = p

    def zone_of(level):
        inside = [z for z in zones if z['level'][0] <= level <= z['level'][1]]
        if inside:
            return inside[0]
        return min(zones, key=lambda z: min(abs(z['level'][0] - level), abs(z['level'][1] - level))) if zones else None

    def point(level):
        z = zone_of(level)
        if not z:
            return None
        x1, y1, x2, y2 = z['box']
        st = z['start']
        c = ((x1 + x2) // 2, (y1 + y2) // 2, st[2])

        def ok(t):
            tile = tiles.get(t)
            return (x1 <= t[0] <= x2 and y1 <= t[1] <= y2 and t in walk and tile is not None
                    and not tile.get('flags', 0) & PC.FLAG_PZ and clear(t) and far(t, 10))
        return ring(c, max(x2 - x1, y2 - y1), ok)

    tiers = [8, 40, 100, 250, 500]   # professions_config.lua C.tiers charLevel
    for name, tier in _config_rows('professions_config.lua', r'place\("(gather\.[a-z_]+)",[^)]*?tier = (\d+)'):
        p = point(tiers[min(max(tier, 1), len(tiers)) - 1])
        if p:
            out[name] = {'center': {'x': p[0], 'y': p[1], 'z': p[2]}}
    for name, level in _config_rows('rumours_config.lua', r'place\("(rumour\.[a-z_]+)",[^)]*?level = (\d+)'):
        p = point(level)
        if p:
            out[name] = {'point': {'x': p[0], 'y': p[1], 'z': p[2]}}
    return out


def place_city_npcs(spec, conts, by_id, tiles, walk, E):
    """the NPCs of the campaign cities -> the generated NPC records (files and spawn lines of the world, O860 roles
    temple / banker / shop; never a travel NPC: travel is the temples' portals). The plaza spots of our own NPCs go to
    crec['npcs']"""
    taken = set(C.npcs())
    used = set()
    out = []

    def name_for(base, city):
        n, k = base, 2
        while n.lower() in taken:
            n = '%s of %s' % (base, city) if k == 2 else '%s of %s %d' % (base, city, k)
            k += 1
        taken.add(n.lower())
        return n

    def spot(cands):
        for t in cands:
            if t and tuple(t) in walk and tuple(t) not in used and WG.plain(tiles, tuple(t)) and PC._simple(walk, tuple(t)):
                return tuple(t)
        return None

    for rec, cont in zip(conts, spec['campaign']['continents']):
        names = dict(WG.NPC_NAMES[rec['theme']], **(cont.get('npcs') or {}))
        shops = names['shop'] if isinstance(names['shop'], list) else [names['shop']]
        for crec in rec['cities']:
            cres = by_id[crec['area']]['res']
            acts = [a for a in cont['acts'] if a['id'] in crec['serves']]
            lo = min(z['level'][0] for a in acts for z in a['zones'])

            def add(role, base, at, **data):
                if at is None:
                    E('%s: no free tile for the %s NPC' % (crec['area'], role))
                    return
                used.add(at)
                job, greet, bye = WG.npc_words(role, dict(name=crec['name']), '')
                out.append(dict(role=role, name=name_for(base, crec['name']), cont=rec['id'], continent=crec['name'],
                                city=crec['id'], at=list(at), look=WG.NPC_LOOKS[role], colours=list(WG.NPC_COLOURS[rec['theme']]),
                                job=job, greet=greet, farewell=bye, **data))

            def inside(r):
                return sorted((t for t in r['foot'] if t not in r['walls'] and t not in r['door']), key=lambda t: (t[1], t[0]))
            for r in cres['buildings']:
                if r['kind'] == 'temple':
                    add('temple', names['temple'], spot([r['npc']] + [t for t in inside(r) if t not in crec['temple_inner'][:2]]))
            si = 0
            for r in cres['buildings']:
                if r['kind'] == 'shop':
                    kind = 'general' if si % 2 == 0 else 'potions'
                    add('shop', shops[si % len(shops)], spot([r['npc']] + inside(r)), goods=WG.shop_goods(kind, lo), shop=kind)
                    si += 1
            for r in cres['buildings']:
                if r['kind'] == 'depot':
                    add('banker', names['banker'], spot([r['npc']] + inside(r)))
            # the plaza: our own NPCs, nearest the middle first, NPC_GAP tiles apart and from every portal and NPC
            pz = cres['zrect']['plaza']
            mid = ((pz[0] + pz[2]) // 2, (pz[1] + pz[3]) // 2)
            busy = [tuple(r['npc']) for r in cres['buildings'] if r.get('npc')] + [tuple(p['at']) for p in crec['tp_portals']] \
                + [tuple(n['at']) for n in out if n['city'] == crec['id']]
            free_ = [t for t in sorted(cres['walk']) if t[2] == pz[4] and pz[0] + 2 <= t[0] <= pz[2] - 2
                     and pz[1] + 2 <= t[1] <= pz[3] - 2 and WG.plain(tiles, t) and PC._simple(walk, t)]
            free_.sort(key=lambda t: (abs(t[0] - mid[0]) + abs(t[1] - mid[1]), t[1], t[0]))
            kinds = ([('wandering_paths', PATHWARDEN)] if crec['wandering_paths'] else []) + list(CITY_NPCS)
            for kind, npc in kinds:
                at = next((t for t in free_ if t not in used and
                           all(max(abs(t[0] - b[0]), abs(t[1] - b[1])) >= NPC_GAP for b in busy)), None)
                if at is None:
                    E('%s: no free plaza tile for the %s NPC' % (crec['area'], npc))
                    continue
                used.add(at)
                busy.append(at)
                n = dict(kind=kind, npc=npc, name=npc, at=list(at))
                if kind == 'wandering_paths':
                    n.update(name='Guia das Sendas', system='Sendas Errantes')
                if kind == 'quest':
                    n['acts'] = list(crec['serves'])
                crec['npcs'].append(n)
    return out


def zres_of(areas, area_id):
    return next(a['res'] for a in areas if a['id'] == area_id)


# ================================================================================================= output
def campaign_data(world):
    """<id>-campaign.json: what the server reads later (gates, boss rooms, waypoints, the act order)"""
    spec = world['spec']
    return dict(schema='chaos-campaign/1', id=spec['id'], name=spec['name'], seed=spec['_seed'],
                client_pair=world.get('client_pair'), **world['campaign'])


def manifest_of(world):
    spec = world['spec']
    conts = [dict(id=rec['id'], name=rec['name'], theme=rec['theme'], z=rec['z'], rect=list(rec['layout']['rect']),
                  temple=list(rec['temple']), cities=[c['id'] for c in rec['cities']], zones=[z['id'] for z in rec['zones']],
                  links=rec['links'], chain=rec.get('chain'), reach=rec.get('reach'), art_gaps=sorted(set(rec['gaps'])),
                  land_ground=rec.get('land_ground')) for rec in world['conts']]
    areas = [dict(id=a['id'], kind=a['kind'], continent=world['conts'][a['cont']]['id'], biome=a['plan']['biome'],
                  origin=list(a['res']['origin']), size=a['plan']['size'], floors=a['plan']['floors'], level=a['plan']['level'],
                  tiles=len(a['res']['tiles']), walkable=len(a['res']['walk']),
                  warnings=[m for l, m in a['res']['qa'] if l == 'WARN'][:6]) for a in world['areas']]
    return dict(schema=WG.SCHEMA_ID, mode='campaign', id=spec['id'], name=spec['name'], seed=spec['_seed'],
                continents=conts, areas=areas, campaign=world['campaign'],
                houses=[dict(h, entry=list(h['entry'])) for h in world['houses']],
                towns=[dict(id=t[0], name=t[1], temple=list(t[2])) for t in world['towns']],
                travel=world['travel'], portals=world['portals'], tiles=len(world['tiles']), walkable=len(world['walk']),
                land_tiles=world['land'], gaps=world['gaps'], qa=[dict(level=l, message=m) for l, m in world['qa']],
                features=world.get('features'), client_pair=world.get('client_pair'),
                npcs=[{k: v for k, v in n.items() if k not in ('job', 'greet', 'farewell')} for n in world.get('npcs', [])])


def notes_text(world):
    cam = world['campaign']
    L = ['%s (%s), seed %d, campaign mode' % (world['spec']['name'], world['spec']['id'], world['spec']['_seed']), '']
    for rec in world['conts']:
        L.append('== %s (%s), surface floor %d, rectangle %s' % (rec['name'], rec['theme'], rec['z'], rec['layout']['rect']))
        for c in [c for c in cam['cities'] if c['cont'] == rec['id']]:
            L.append('city %s "%s" town %d, temple %s, portal room %s, %d houses, serves %s' % (
                c['id'], c['name'], c['town'], ','.join(map(str, c['temple'])), ','.join(map(str, c['landing'])),
                c['houses'], ', '.join(c['serves'])))
            cres = next(a for a in world['areas'] if a['id'] == c['area'])['res']
            for r in cres['buildings']:
                if r['npc']:
                    L.append('  NPC spot %s %s: %d,%d,%d' % (r['id'], r['kind'], r['npc'][0], r['npc'][1], r['npc'][2]))
            for n in c['npcs']:
                L.append('  NPC spot %s (%s, data/npc/%s.xml): %d,%d,%d (placed by the server at startup)' % (
                    n['name'], n['kind'], n['npc'], n['at'][0], n['at'][1], n['at'][2]))
            for n in [n for n in world.get('npcs', []) if n.get('city') == c['id']]:
                L.append('  NPC %s (%s, generated file): %d,%d,%d' % (n['name'], n['role'], n['at'][0], n['at'][1], n['at'][2]))
            for p in c['tp_portals']:
                L.append('  teleport %s -> %s %s' % (','.join(map(str, p['at'])), p['target'], ','.join(map(str, p['to']))))
        for z in [z for z in cam['zones'] if z['cont'] == rec['id']]:
            b = z['boss']
            L.append('zone %s "%s" (act %s) %s level %d-%d, %d floor(s), %s min, start %s, monsters: %s%s' % (
                z['id'], z['name'], z['act'], z['biome'], z['level'][0], z['level'][1], z['floors'], z['minutes'],
                ','.join(map(str, z['start'])), ', '.join(z['monsters']),
                ('; boss %s at %s%s' % (b['name'], ','.join(map(str, b['at'])) if b['at'] else '?',
                                         ' (no monster file yet: placeholder)' if b['missing'] else '')) if b else ''))
        for l in rec['links']:
            L.append('link %s (%s, floor %d): holes %s, ladders %s%s' % (
                l['id'], ' - '.join(l['zones']), l['z'], ' '.join(','.join(map(str, t)) for t in l['holes']),
                ' '.join(','.join(map(str, t)) for t in l['ladders']), ', gate action id %d' % l['gate'] if l['gate'] else ''))
        for gp in sorted(set(rec['gaps'])):
            L.append('art gap: ' + gp)
        L.append('')
    for g in cam['gates']:
        L.append('gate %s (%s) action id %d at %s, after %s (boss %s)' % (g['id'], g['kind'], g['aid'],
                                                                         ','.join(map(str, g['at'])), g['zone'], g['boss']))
    for t in world['travel']:
        L.append('travel %s %s -> %s %s' % (t['kind'], ','.join(map(str, t['at'])), t['target'], ','.join(map(str, t['to']))))
    if cam['missing_bosses']:
        L.append('missing boss monsters: ' + ', '.join(cam['missing_bosses']))
    for h in world['houses']:
        L.append('house %d "%s" %d tiles, entry %d,%d,%d' % (h['id'], h['name'], h['size'], h['entry'][0], h['entry'][1],
                                                            h['entry'][2]))
    for gp in world['gaps']:
        L.append('gap: ' + gp)
    return '\n'.join(L) + '\n'


def print_summary(world, log=print):
    cam = world['campaign']
    for rec in world['conts']:
        log('%s (%s): cities %s, %d zones, %d links, reach %s' % (
            rec['id'], rec['theme'], ', '.join(c['id'] for c in rec['cities']), len(rec['zones']), len(rec['links']),
            rec.get('reach')))
        for z in rec['zones']:
            log('  %-26s %-16s level %4d-%-4d floors %d %s' % (z['id'], z['biome'], z['level'][0], z['level'][1], z['floors'],
                                                              ', '.join(z['monsters'])))
    log('%d tiles, %d walkable, %d houses, %d gates, %d land tiles' % (len(world['tiles']), len(world['walk']),
                                                                     len(world['houses']), len(cam['gates']), world['land']))
    if cam['missing_bosses']:
        log('missing boss monsters: ' + ', '.join(cam['missing_bosses']))
    for l, m in world['qa']:
        log('%s %s' % (l, m))


def write_campaign(world, out_dir):
    path = os.path.join(out_dir, world['spec']['id'] + '-campaign.json')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(json.dumps(campaign_data(world), indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    return path
