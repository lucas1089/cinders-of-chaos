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
  * every continent is one continuous landmass (O972, world_continent.py): the cities and zones grow as a chain with
    branches from the first city, open hunting land between them, a ridge between two acts' lands; every area opens
    onto its act's land (a dungeon by a hole, a cave one floor down and a ladder), roads join the openings, side paths
    end in the land. No portal between two hunts;
  * an open passage crosses the ridge between two acts, a sign with the next act's level band at its end (O974,
    owner 2026-12-11: no gate, no seal, every act open on foot from the start; the quest guide and the level bands
    give the order); the continents meet on foot by a link area (the great stair up to the Sky, the descent to Hell);
  * a city (temple, depot, shops, houses round a plaza, a teleport room) per act that names one: a small one is the
    O855 city plan, a large one (houses over SMALL_CITY_HOUSES) a core of quarters round the plaza plus district plans of
    up to 40 houses (the planner's building limit), on the land round the core and by portals of the teleport room;
  * the waypoint seal of a city opens the first zone of every act it serves (an act without a city is served by the last
    city before it on the continent) and every zone already visited, any copy of it; the seal at the start of every copy
    leads back to the city (O1216: no portal per copy in the teleport room, no exit portal beside a seal). The teleport
    room holds the ways to the quarters of a large city;
  * a boss with no monster file yet is a placeholder: its spot in the boss room is in the data and the report
    (missing_bosses), no spawn line. A boss of our pool gets the plan's boss spawn.

The world lies at x and y CAMPAIGN_MIN or more: every instance grid (Tower, siege, arena, rifts, the area planner's
content blocks, the generated dungeons) and the live map (x 30700-34600) lie below it. Needs luajit and numpy.
"""
import copy
import re
import gc
import itertools
import json
import math
import os
import random
import xml.etree.ElementTree as ET

import area_plan_compile as PC
import area_plan_core as C
import campaign_shape as CS
import world_continent as WCN
import world_gen as WG

CAMPAIGN_MIN = 36000          # every tile at x and y >= this: above every instance grid and the live map
CAMPAIGN_MAX = 65000
GATE_ACTION_BLOCK = (47110, 47129)   # the action ids of the old act gates (O972); no gate is made since O974
SMALL_CITY_HOUSES = 12        # up to this many houses: the O855 city plan; more: a core and districts
QUARTER_SIZE = 32             # a quarter zone of a large city or a district: 32 x 32 (O1110: 30)
QUARTER_HOUSES = 4            # houses a quarter holds (five do not fit a quarter every seed)
CORE_HOUSES = 7 * QUARTER_HOUSES      # a large city's core: seven quarters round the plaza (temple, depot, shops on it)
DISTRICT_HOUSES = 8 * QUARTER_HOUSES  # one district plan: eight quarters round its plaza (planner limit 40 buildings)
DISTRICT_SIZE = 150           # a district plan's box (phase 2: 200 left wide rock between its quarters; O1110: 130 left no
                              # room to move a quarter)
QUARTER_KEEP, QUARTER_MOVE = 7, 10   # O1110: a quarter leaves its place in the grid by up to QUARTER_MOVE tiles each way, the
                              # quarters and the plaza at least QUARTER_KEEP apart: streets bend, no town is a chessboard
STREET_WIDTH = 3              # streets of a large city: plaza to quarter and quarter to neighbouring quarter
# O1216: the paved square north of a city's plaza holds its crafting tables; the first city's also the roulettes (its west
# half, the tables under them) and the portal court (its east half)
TPROOM_SIZE = [19, 11]
TPROOM_MAIN = [40, 22]
PLAYERS_PER_COPY = 50         # default players one copy of a zone is made for (the server's cap per copy, later)
LAST_COPIES = 3               # the last story act (the endgame): 150 players a zone at once, 1 copy of 50 refused the 51st
POST_COPIES = 3               # O1052: copies of a post-campaign act (150 players a zone at once; instances open by demand)
COPY_GAP = 24                 # tiles between two stacked copy blocks
ARENA_MIN = (20, 20)          # an act boss's arena: at least this many tiles each way (phase 2)
BOSS_RESPAWN = 300            # s: an act boss is a quest step every player of a copy kills; 3600 (27 min at the
                              # dynamic floor of respawn_config.lua) queued a beta full of players for hours
SPAWN_ROW_MAX = 60             # monsters of one spawn row (areaplan/schema.json spawns.count maximum)
DENSITY_LOW = 3.2             # monsters a 100 walkable tiles off the camp under this: the zone's packs grow (phase 2;
DENSITY_PASSES = 3            # at most this many growth passes
DENSITY_GOAL = 3.9            # audit_hunts.py SPARSE 3.0, PACKED 6.0) to about this
LANDING_CLEAR = 7             # O1187: no monster of a zone stands this close (either axis) to where a stair sets a player
                              # down: half the client's screen of 15 x 11 (area_plan_core.SCREEN), so no arrival is met
STEP_CEILING = 1.9            # a zone's monsters below this x the level of the zone before (the danger step is 2.0)
ZONE_MAX = 30                 # the middle room, the arena and the ruins' square of a campaign zone: at most this many tiles
RUINS_SIDE = 38               # the ruins' square of a zone
HIGH_SIDE = (30, 38)          # the plateau's room, for one floor up and for two
ZONE_WEBS = 4                 # webs of rooms tried for a zone before its plan is refused (O1110)
DENSE_BIOMES = ('swamp', 'lava', 'sky', 'hell')   # biomes dressed dense (area_plan_decor.py DECOR 1.5)
DUNGEON_FRAME = 2             # tiles of earth a dungeon zone keeps behind its walls on the surface (phase 2)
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
    # O1052: the acts of the post-campaign come after every act of the campaign
    flat = [a for c in camp['continents'] for a in c['acts']]
    first_post = next((i for i, a in enumerate(flat) if a.get('post')), None)
    if first_post is not None:
        if first_post == 0:
            out.append('campaign: the first act is a post-campaign act')
        late = [a['id'] for a in flat[first_post:] if not a.get('post')]
        if late:
            out.append('campaign: act(s) %s come after a post-campaign act' % ', '.join(late))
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
                if z.get('monsters') and len(set(m.lower() for m in z['monsters'])) != len(z['monsters']):
                    out.append('%s.monsters: a monster named twice' % pz)
                if {m.lower() for m in z.get('retired') or ()} & {m.lower() for m in z.get('monsters') or ()}:
                    out.append('%s.retired: a monster the zone still names' % pz)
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
    later acts 2, the last act LAST_COPIES (the endgame), a spawn block per 4 players after act I"""
    every = [a for c in spec['campaign']['continents'] for a in c['acts']]
    acts = [a for a in every if not a.get('post')]
    out = {}
    for i, a in enumerate(acts):
        copies = 8 if i <= 1 else 4 if i == 2 else LAST_COPIES if i == len(acts) - 1 else 2
        out[a['id']] = (copies, 0.5 if i <= 1 else 0.25)
    # O1052: an act of the post-campaign (The Reaches) is played by every character past level 400 for a long time:
    # POST_COPIES copies, a spawn block per 4 players
    for a in every:
        if a.get('post'):
            out[a['id']] = (POST_COPIES, 0.25)
    return out


def zone_copies(spec, act, z):
    return z.get('copies', act_defaults(spec)[act['id']][0])


def zone_density(spec, act, z):
    """(players per copy, spawn blocks a copy must hold at least)"""
    players = z.get('players', PLAYERS_PER_COPY)
    per = z.get('spawns_per_player', act_defaults(spec)[act['id']][1])
    return players, int(math.ceil(players * per))


# ================================================================================================= layout
def side_toward(a, b):
    """the compass side of box a that faces box b"""
    ca, cb = WG.box_center(a), WG.box_center(b)
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    if abs(dx) >= abs(dy):
        return 'e' if dx > 0 else 'w'
    return 's' if dy > 0 else 'n'


def layout_errors(spec, knobs=None):
    """every box above CAMPAIGN_MIN and below CAMPAIGN_MAX, off every instance grid, the copy blocks apart (checked
    without compiling: the continuous layout of world_continent.py)"""
    out = []
    knobs = knobs or WCN.continent_knobs(WCN.load_profile())
    sp = dict(spec, _seed=spec.get('_seed', spec.get('seed', 1)))
    try:
        lay = WCN.grow_layout(sp, districts_of, DISTRICT_SIZE, knobs)
    except WG.WorldError as e:
        return [str(e)]
    for k, a, b in WCN.cut_ways(lay['boxes'], lay['meta'], lay['anchor'], lay['order']):
        out.append('the land between %s and %s is cut by %s of another act' % (a, k, b))
    acts = {a['id']: a for c in spec['campaign']['continents'] for a in c['acts']}
    blocks = WCN.copy_blocks(lay, lambda a: zone_copies(spec, acts[a], acts[a]['zones'][0]))
    rects = [('continent %s' % c['id'], c['rect']) for c in lay['conts']]
    rects += [('copy %s_%d' % k, b) for k, (_dx, _dy, b) in sorted(blocks.items())]
    for name, (x1, y1, x2, y2) in rects:
        if x1 < CAMPAIGN_MIN or y1 < CAMPAIGN_MIN or x2 > CAMPAIGN_MAX or y2 > CAMPAIGN_MAX:
            out.append('%s: its rectangle %s leaves x / y %d-%d' % (name, (x1, y1, x2, y2), CAMPAIGN_MIN, CAMPAIGN_MAX))
        for gname, gx1, gy1, gx2, gy2 in INSTANCE_GRIDS:
            if x1 <= gx2 and gx1 <= x2 and y1 <= gy2 and gy1 <= y2:
                out.append('%s overlaps the %s grid' % (name, gname))
    bl = [b for _dx, _dy, b in blocks.values()]
    for i, a in enumerate(bl):
        for b in bl[i + 1:] + [c['rect'] for c in lay['conts']]:
            if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                out.append('two copy blocks overlap %s %s' % (a, b))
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
    qr = random.Random(WG.sub_seed(seed, 'quarters'))
    move = [max(0, min(QUARTER_MOVE, ((d - 16 - 2 * q - 40) // 2 - QUARTER_KEEP) // 2)) for d in (W, H)]
    for k in range(nq):
        x, y = spots[k]
        x = min(W - q - 5, max(5, x + qr.randint(-move[0], move[0])))
        y = min(H - q - 5, max(5, y + qr.randint(-move[1], move[1])))
        zid = 'quarter_%d' % (k + 1)
        zones.append(dict(id=zid, floor=1, shape='room', size=[q, q], at=[x, y], role='camp', pz=True, ragged=True))
        paths.append({'from': 'plaza', 'to': zid, 'width': STREET_WIDTH, 'style': 'corridor'})
    for i in range(houses):
        bl.append(dict(id='house_%d' % (i + 1), kind='house', zone='quarter_%d' % (i // QUARTER_HOUSES + 1)))
    return dict(schema=C.SCHEMA_ID, id=cid, name=city['name'] if not district else '%s District' % city['name'],
                biome=biome, size=[W, H], floors=1, level=[8, 40], seed=seed, repair_reach=True,
                origin=dict(x=box[0], y=box[1], z=z), decoration='normal', light='bright', zones=zones, paths=paths,
                buildings=bl, entry=dict(zone='plaza'), exit=dict(zone='plaza'))


# ================================================================================================= trade stalls (O1030)
# Owner 2026-12-16: every trading or service NPC of a campaign city stands in a shop of its own: walls, a roof, a door
# to the street, a counter between the keeper and the customers, a sign with its name at the door. The stalls stand
# together in the city's market (a protection zone next to the teleport room of a large city, beside the plaza of a
# small one). Rows: (NPC = data/npc/<name>.xml, where: "all" = a stall in every city, "level" = one stall, in the last
# city in play order whose level (the first zone of the act it opens) is at most the NPC's start level, the lowest
# level of the content it gives (tools/npc_levels.lua reads it from the configs: the tales' Archivist at 8 stands in the
# first city, the Keeper of the Pinnacle at 1800 in the last), trade (areaplan/prefabs/stall_<trade>.json), sign item
# (a stock shop sign of the base items.xml, `sign`, allowDistRead, its icon), sign words pt-BR, English, config).
# The world maps every NPC to its own city here, not to the base map's town ids: the runtime placers ask the stall by
# the NPC's name (npc_place.lua, npc_booths.lua), so an NPC of base town 2 or 11 stands where its content starts.
# Not here: the Herald of the Frontier (realmwar_config.lua enabled = false), the seasonal event NPCs (Ovidia and the
# others stand a few weeks a year).
SHOP_NPCS = (
    ('Veyra the Apothecary', 'all', 'potions', 5332, 'Botica de Veyra', "Veyra's Apothecary", 'campaign'),
    ('Mordecai Ashwager', 'all', 'tavern', 5358, 'Casa de Apostas de Mordecai', "Mordecai's Gaming House", 'campaign'),
    ('Loot Buyer', 'all', 'trade', 5352, 'Comprador de Espólios', 'Loot Buyer', 'item_prices_config.lua'),
    ('Material Broker', 'all', 'trade', 5354, 'Corretor de Materiais', 'Material Broker', 'professions_config.lua'),
    ('Warden Ysolde', 'all', 'arms', 5340, 'Posto da Guardiã Ysolde', "Warden Ysolde's Post", 'campaign'),
    ('Osric the Chandler', 'all', 'lore', 5360, 'Velas de Osric', "Osric's Candles", 'candlemarks_config.lua'),
    ('Wandering Merchant', 'all', 'trade', 5346, 'Banca do Mercador Errante', "Wandering Merchant's Stand",
     'invasion_config.lua'),
    ('Keeper of the Pinnacle', 'level', 'arms', 5350, 'Guardião do Pináculo', 'Keeper of the Pinnacle', 'pinnacle_config.lua'),
    ('Forgemaster Brannoc', 'level', 'arms', 5356, 'Forja de Brannoc', "Brannoc's Forge", 'factions_config.lua'),
    ('Elder Bramwyn', 'level', 'lore', 5336, 'Cabana do Ancião Bramwyn', "Elder Bramwyn's Lodge", 'factions_config.lua'),
    ('Cantor Velith', 'level', 'lore', 5338, 'Coro Velado de Velith', "Velith's Veiled Choir", 'factions_config.lua'),
    ('Iselde Varrow', 'level', 'trade', 5346, 'Câmbio da Conquista', 'Conquest Exchange', 'conquest_config.lua'),
    ('Archivist Maelis', 'level', 'lore', 5334, 'Arquivo dos Contos', 'Archive of Tales', 'tales_config.lua'),
    ('Ascendant Oracle', 'level', 'lore', 5338, 'Oráculo da Ascensão', 'Oracle of Ascension', 'ascension_quest_config.lua'),
    ('Archivist Odrenna', 'level', 'lore', 5344, 'Arquivo de Magias', 'Spell Archive', 'spellquest_config.lua'),
    ('Keeper of Trials', 'level', 'arms', 5348, 'Salão das Provações', 'Hall of Trials', 'trials_config.lua'),
    ('Tavish Coldhand', 'level', 'bank', 5354, 'Guarda-Volumes de Tavish', "Tavish's Stash", 'service_npcs_config.lua'),
    ('Vessa Hollowmark', 'level', 'arms', 5348, 'Caçada aos Chefes', 'Boss Hunts', 'service_npcs_config.lua'),
    ('Cassian Auric', 'level', 'bank', 5350, 'Banco de Cassian', "Cassian's Bank", 'service_npcs_config.lua'),
    ('Halvard Deedkeeper', 'level', 'bank', 5334, 'Escrituras de Casas', 'House Deeds', 'service_npcs_config.lua'),
    ('Pell Ashmere', 'level', 'lore', 5360, 'Serviços de Pell', "Pell's Services", 'service_npcs_config.lua'),
    ('Dorrin Alewright', 'level', 'tavern', 5342, 'Boatos e Cerveja', 'Rumours and Ale', 'service_npcs_config.lua'),
)
SHOP_PATHWARDEN = ('Pathwarden', 'wandering_paths', 'lore', 5334, 'Guia das Sendas Errantes', 'Wandering Paths Guide',
                   'wandering_paths_config.lua')
# O1194 (a player on Discord, owner 2026-12-27: "tons of NPC names", "thrown to the right"): the first city shows a new character only
# what it needs. MENU_NPCS: the menu opens the same window (Bank, Boss Spawns, Supply Stash, House, Services), or it is
# talk only (Dorrin): they stand from the second city on. FIRST_PLAZA: the stalls of the first levels stand on the first city's
# plaza beside the temple, the rest (content from level 15 to the second city) in its market
# npc -> (the menu's entry, the first city that may hold it: 1 the second, where the houses are; 2 the third, so the second city's
# market does not take the whole crowd)
MENU_NPCS = {'Halvard Deedkeeper': ('House', 1), 'Cassian Auric': ('Bank', 1), 'Vessa Hollowmark': ('Boss Spawns', 2),
             'Tavish Coldhand': ('Supply Stash', 2), 'Pell Ashmere': ('Services', 2), 'Dorrin Alewright': ('', 2)}
FIRST_PLAZA = ('Veyra the Apothecary', 'Loot Buyer', 'Archivist Maelis', 'Warden Ysolde')
STALL_SIZE = [6, 6]           # stall_*.json: a 4 x 4 room (back row, keeper, counter, the customers' row)
POST_SIZE = [7, 6]             # post_*.json: the house of an NPC who stands in the yard before it (add_posts)
STALL_DOOR = 's'              # the door and its sign on the south wall: the south and east walls show under the roof
# NPCs that stand on an open post of the market square, not in a stall: npc -> reason. A stall's 1-tile door funnels a
# crowd (run 50917783128: 13 testers at the main quest giver on day 1, "far" / "no path" behind each other)
OPEN_POSTS = {'Warden Ysolde': 'the main quest giver of every act: every new character talks to her on day 1'}
POST_RING = 2       # an open post keeps every tile this far round it (chebyshev) walkable and free: its talk tiles
SIGN_IDS = frozenset(r[3] for r in SHOP_NPCS + (SHOP_PATHWARDEN,))
_NPC_LEVELS = None


def npc_levels():
    """{NPC name: (start level, source)} of tools/npc_levels.lua (the configs' content levels)"""
    global _NPC_LEVELS
    if _NPC_LEVELS is None:
        import subprocess
        server = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        out = subprocess.run([C.lua_bin(), os.path.join('tools', 'npc_levels.lua')], cwd=server, check=True,
                             capture_output=True, text=True).stdout
        _NPC_LEVELS = {}
        for line in out.splitlines():
            name, lv, src = line.split('\t')
            _NPC_LEVELS[name] = (int(lv), src)
    return _NPC_LEVELS


def city_levels(spec):
    """[(city id, level)] in play order: a city's level is the first zone level of the act it opens"""
    out = []
    for cont in spec['campaign']['continents']:
        for act in cont['acts']:
            if act.get('city') and act.get('zones'):
                out.append((act['city']['id'], min(z['level'][0] for z in act['zones'])))
    return out


def npc_home(levels, start):
    """the index of the city that holds an NPC of start level `start`: the last in play order at most that level"""
    home = 0
    for i, (_cid, lv) in enumerate(levels):
        if lv <= start:
            home = i
    return home


def shop_home(levels, npc, start):
    """the city of a "level" NPC: npc_home, an NPC of MENU_NPCS never in the first city (O1194)"""
    home = npc_home(levels, start)
    return max(home, min(MENU_NPCS[npc][1], len(levels) - 1)) if npc in MENU_NPCS else home


def stall_id(npc):
    return 'stall_' + re.sub(r'[^a-z0-9]+', '_', npc.lower()).strip('_')


def city_shop_rows(levels, ci, wandering_paths=False):
    """the SHOP_NPCS rows of the campaign city levels[ci] (levels: city_levels), the Pathwarden first where the city
    has the Sendas"""
    rows = [SHOP_PATHWARDEN] if wandering_paths else []
    lv = npc_levels()
    return rows + [r for r in SHOP_NPCS if r[1] == 'all' or
                   (r[1] == 'level' and shop_home(levels, r[0], lv.get(r[0], (1, ''))[0]) == ci)]


def sign_text(row):
    """the words on a stall's sign: pt-BR, then English"""
    return '%s\n%s' % (row[4], row[5])


def add_market(plan, rows, big, first=False):
    """the market zone of a city plan and a stall per row (O1030). A large city's market lies north of its teleport
    room (big_city_plan keeps that slot free of quarters), a small one's beside its plaza on a side no quarter takes.
    first: the first city, whose FIRST_PLAZA stalls stand on the plaza (O1194)"""
    if first and not big:
        for r in rows:
            if r[0] in FIRST_PLAZA and r[0] not in OPEN_POSTS:
                plan['buildings'].append(dict(id=stall_id(r[0]), kind='shop', prefab='stall_' + r[2], zone='plaza',
                                              size=list(STALL_SIZE), door=STALL_DOOR))
        rows = market_rows(rows, True)
    if not rows:
        return plan
    byid = {z['id']: z for z in plan['zones']}
    if big:
        pz, tp = byid['plaza'], byid['tproom']
        top = 4
        h = min(40, tp['at'][1] - C.GAP - top)
        plan['zones'].append(dict(id='market', floor=1, shape='room', size=[40, h], at=[pz['at'][0], top], role='camp', pz=True))
        plan['paths'].append({'from': 'tproom', 'to': 'market', 'width': STREET_WIDTH, 'style': 'corridor'})
    else:
        # O1030: a market holds up to MARKET_ROWS stalls; more go into a second one below it. The markets stand on the
        # west strip of the area (fit_markets keeps it free: the plaza stands in the middle of the width, the
        # quarters take the east side first), at fixed tiles: a compass place fell on the plaza in some seeds
        W, H = plan['size']
        parts = market_parts(rows)
        sizes = [market_size(len(p)) for p in parts]
        tall = sum(h for _w, h in sizes) + C.GAP * (len(parts) - 1)
        y = max(C.MARGIN_LO, (H - tall) // 2)
        for m, part in enumerate(parts):
            mid = 'market' if m == 0 else 'market_%d' % (m + 1)
            plan['zones'].append(dict(id=mid, floor=1, shape='room', size=sizes[m], at=[C.MARGIN_LO, y], role='camp',
                                      pz=True))
            y += sizes[m][1] + C.GAP
            plan['paths'].append({'from': 'plaza', 'to': mid, 'width': 3, 'style': 'corridor'})
            for r in part:
                if r[0] in OPEN_POSTS:
                    continue
                plan['buildings'].append(dict(id=stall_id(r[0]), kind='shop', prefab='stall_' + r[2], zone=mid,
                                              size=list(STALL_SIZE), door=STALL_DOOR))
        return plan
    for r in rows:
        if r[0] in OPEN_POSTS:
            continue
        plan['buildings'].append(dict(id=stall_id(r[0]), kind='shop', prefab='stall_' + r[2], zone='market',
                                      size=list(STALL_SIZE), door=STALL_DOOR))
    return plan


def market_rows(rows, first):
    """the rows that take a place in a city's market: in the first city not the FIRST_PLAZA ones (O1194), nowhere an
    OPEN_POSTS one (its house stands on the plaza, add_posts)"""
    return [r for r in rows if not (first and r[0] in FIRST_PLAZA) and r[0] not in OPEN_POSTS]


def post_id(npc):
    return 'post_' + re.sub(r'[^a-z0-9]+', '_', npc.lower()).strip('_')


def add_posts(plan, rows):
    """O1216 (owner 2026-12-28, "npc no meio do nada. faça uma casa ou algo do tipo pra ela"): the house of every OPEN_POSTS
    NPC on the plaza, right after the temple and the depot, so it gets the room its yard needs. The NPC stands in the yard
    (open_post): seen from the street, two free tiles on every side, no door to funnel a crowd"""
    at = 1 + max((i for i, b in enumerate(plan['buildings']) if b['kind'] in ('temple', 'depot')), default=-1)
    for r in rows:
        if r[0] in OPEN_POSTS:
            plan['buildings'].insert(at, dict(id=post_id(r[0]), kind='shop', prefab='post_' + r[2], zone='plaza',
                                              size=list(POST_SIZE), door=STALL_DOOR))
    return plan


def clear_market(res, client_pair):
    """O1030: a market is a square, not a thicket. Every tile of a market zone outside the stalls drops its trees,
    bushes, stones and the rest of its decoration; the ground and its border pieces stay, the tile is walkable.
    -> the walkable tiles round the cleared ones (their border pieces are laid again)"""
    if not WCN.WALL_IDS:
        WCN.WALL_IDS.update(WCN._wall_ids(client_pair))
    keep = set(WG.SPECIAL) | set(WCN.WALL_IDS)
    for piece in WG.audit_cfg(client_pair)['pieces'].values():
        keep.update(v for v in piece.values() if isinstance(v, int))
    foot = set()
    for b in res['buildings']:
        foot.update(tuple(k) for k in b.get('foot') or ())
    cleared = set()
    for zid, r in res['zrect'].items():
        if zid != 'market' and not zid.startswith('market_'):
            continue
        for x in range(r[0], r[2] + 1):
            for y in range(r[1], r[3] + 1):
                k = (x, y, r[4])
                t = res['tiles'].get(k)
                if t is None or k in foot:
                    continue
                items = [(i, a) for i, a in t['items'] if i in keep]
                if len(items) != len(t['items']):
                    t['items'] = items
                    cleared.add(k)
                if not items or all(i not in WCN.WALL_IDS and i not in WG.SPECIAL for i, _a in items):
                    res['walk'].add(k)
    return {(k[0] + dx, k[1] + dy, k[2]) for k in cleared for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & res['walk']


# the paving of a campaign city (owner 2026-12-23, "Make the visuals look better"): the buildings stood loose on the grass
# with no street between them. continent theme -> (ground family, lamp group): each family lays an edge of its own
CITY_STREETS = {'earth': ('coast_rock', 'coal_basin'), 'sky': ('coast_rock', 'coal_basin'), 'hell': ('nat_ash', 'coal_basin')}
SQUARE_SIZES = ((13, 9), (11, 9), (11, 7), (9, 7), (7, 9), (7, 7), (7, 5), (5, 7), (5, 5))
SQUARE_OFF = 9          # tiles the square's middle may lie off the plaza's

STREET_TURN = 3         # a turn costs this many steps: a street runs straight, then turns once


def street_grounds(theme, client_pair):
    """(the ground ids, the lamp ids) of the streets of a city of this continent theme, or (None, None) below their pair"""
    import area_plan_decor as D
    fam, lamp = CITY_STREETS.get(theme, CITY_STREETS['earth'])
    if fam.startswith('coast_'):
        art = WG.coast_art().get(fam[6:])
        grounds = [art['ground']] if art else None
    else:
        cfg = WG.audit_cfg(client_pair)
        d = cfg['families'].get(fam)
        if d is None and client_pair and client_pair >= cfg['nature']['pair']:
            d = cfg['nature']['families'].get(fam)
        grounds = [row[0] for row in d['grounds'] if isinstance(row[0], int)] if d else None
    return grounds, (D.kits()['groups'].get(lamp) or {}).get('ids')


def theme_decor(client_pair):
    """the ids of every decoration row of the area themes (scatter, clusters, obstacles, lights, props), trees included"""
    cfg = WG.audit_cfg(client_pair)
    out = set()

    def rows(v):
        if isinstance(v, dict):
            for q in v.values():
                rows(q)
        elif isinstance(v, (list, tuple)):
            if len(v) == 2 and all(isinstance(q, int) for q in v):
                out.add(v[0])
            else:
                for q in v:
                    rows(q)
    for th in list(cfg['themes'].values()) + list(cfg['nature']['themes'].values()):
        for part in (th, th.get('dark')):
            for key in ('decor', 'obstacles', 'lights', 'props'):
                if isinstance(part, dict) and isinstance(part.get(key), dict):
                    for k in ('scatter', 'items', 'clusters'):
                        rows([c.get('items') for c in part[key][k]] if k == 'clusters' and part[key].get(k)
                             else part[key].get(k))
    text = open(os.path.join(C.SERVER, 'tools', 'areaplan_build.lua'), encoding='utf-8').read()
    for m in re.finditer(r'"ids:([0-9,]+)"', text):
        out.update(int(v) for v in m.group(1).split(','))
    return out - set(WCN.WALL_IDS) - set(WG.SPECIAL)


# O1216 (owner 2026-12-28, "deixe todas as tables juntas, numa área de craft"): the crafting tables of a city stand
# together on the paved square north of the plaza, off the streets. A table is drawn over 3 x 2 tiles at most, up and left of
# its tile (CRAFT_PARTS): tables 4 tiles apart, rows 4 apart, a free tile between two tables, two free rows before each row
CRAFT_COLS = (4, 3, 7)      # tables in a row, best first


def craft_size(cols, n):
    """(width, height) of the paved rectangle for n tables, cols in a row"""
    return 4 * cols + 1, 4 * -(-n // cols)


def craft_spots(rect, n):
    """the tiles of n tables in the rectangle (x1, y1, x2, y2, z), row by row, a short row in the middle"""
    x1, y1, x2, _y2, z = rect
    cols = (x2 - x1) // 4
    out = []
    for i in range(n):
        row, k = divmod(i, cols)
        short = cols - min(cols, n - row * cols)
        out.append((x1 + 3 + short * 2 + 4 * k, y1 + 2 + 4 * row, z))
    return out


def rect_tiles(rect, grow=0):
    x1, y1, x2, y2, z = rect
    return {(x, y, z) for x in range(x1 - grow, x2 + grow + 1) for y in range(y1 - grow, y2 + grow + 1)}


def craft_lamps(rect):
    """a lamp at each corner of the crafting area"""
    x1, y1, x2, y2, z = rect
    return [(x, y, z) for y in (y1, y2) for x in (x1, x2)]


def craft_rect(region):
    """the crafting area in the middle of a region (x1, y1, x2, y2, z), the first of CRAFT_COLS that fits; None without one"""
    x1, y1, x2, y2, z = region
    for cols in CRAFT_COLS:
        w, h = craft_size(cols, len(CRAFT_ITEMS))
        if w <= x2 - x1 + 1 and h <= y2 - y1 + 1:
            x, y = x1 + (x2 - x1 + 1 - w) // 2, y1 + (y2 - y1 + 1 - h) // 2
            return x, y, x + w - 1, y + h - 1, z
    return None


def pave_city(res, theme, client_pair):
    """streets for a compiled city or district: a paved square in the middle of the plaza with a lamp at each corner, the
    teleport room paved whole, and a street from the door of every building, from the teleport room, every market and
    quarter to the square (each joins the nearest street already laid). A street takes only tiles that are walkable or
    hold nothing but decoration: no building, rock, water, object or tile with an attribute. Its decoration goes, and a
    tree right beside it too. -> dict(tiles, square, lamps, relay): the walkable tiles whose border pieces are laid again"""
    import heapq
    grounds, lamps = street_grounds(theme, client_pair)
    out = dict(tiles=set(), square=None, lamps=[], relay=set())
    if not grounds:
        return out
    if not WCN.WALL_IDS:
        WCN.WALL_IDS.update(WCN._wall_ids(client_pair))
    decor, tiles, walk = market_decor(client_pair) | theme_decor(client_pair), res['tiles'], res['walk']
    border = WCN.border_pieces_all(client_pair) | WG.surface_border_ids(client_pair)
    floor = {tiles[k]['ground'] for k in walk}      # rock and water never stand under a walkable tile
    foot = set()
    for b in res['buildings']:
        foot.update(tuple(k) for k in b.get('foot') or ())

    def can(k):
        t = tiles.get(k)
        if t is None or k in foot or t['ground'] not in floor or t['ground'] in WG.SPECIAL:
            return False
        return all((i in decor or i in border) and not a for i, a in t['items'])
    ok = {k for k in tiles if can(k)}
    by_foot = {(k[0] + dx, k[1] + dy, k[2]) for k in foot for dx, dy in C.D8}
    street = set()
    yard = {tuple(q) for b in res['buildings'] for q in b.get('yard') or ()}
    # no lamp on the step before a door or right beside it: a house's entry is that tile
    entry = {(q[0] + dx, q[1] + dy, q[2]) for b in res['buildings'] for q in b.get('outside') or ()
             for dx in (-1, 0, 1) for dy in (-1, 0, 1)} | yard
    pl = res['zrect']['plaza']
    mx, my, z = (pl[0] + pl[2]) // 2, (pl[1] + pl[3]) // 2, pl[4]
    for w, h in SQUARE_SIZES:
        spots = sorted((abs(x + w // 2 - mx) + abs(y + h // 2 - my), x, y)
                       for x in range(pl[0], pl[2] - w + 2) for y in range(pl[1], pl[3] - h + 2))
        for _d, x, y in spots:
            if _d > SQUARE_OFF:
                break
            area = {(x + i, y + j, z) for i in range(w) for j in range(h)}
            if area <= ok - yard:
                out['square'] = (x, y, x + w - 1, y + h - 1, z)
                corner = {(cx, cy, z) for cx in (x, x + w - 1) for cy in (y, y + h - 1)} - entry
                street |= area - corner
                if lamps:
                    ok -= corner        # no street runs over a lamp
                break
        if street:
            break
    doors = [(b['id'], sorted(tuple(q) for q in b['outside'])) for b in sorted(res['buildings'], key=lambda b: b['id'])
             if b.get('outside')]
    if not street:
        street |= {q for i, qs in doors if i == 'temple' for q in qs if q in ok}
    if 'tproom' in res['zrect']:
        r = res['zrect']['tproom']
        street |= {(x, y, r[4]) for x in range(r[0], r[2] + 1) for y in range(r[1], r[3] + 1)} & ok
    street |= yard & ok          # O1216: a quest giver's yard is paved whole
    goals = []
    for zid, r in sorted(res['zrect'].items()):
        if zid == 'tproom' or zid.startswith(('quarter_', 'market')):
            c = ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)
            near = min((k for k in ok if r[0] <= k[0] <= r[2] and r[1] <= k[1] <= r[3] and k[2] == r[4]),
                       key=lambda k: (abs(k[0] - c[0]) + abs(k[1] - c[1]), k), default=None)
            if near:
                goals.append((0 if zid == 'tproom' else 1, zid, [near], 1))
    goals += [(2, i, [q for q in qs if q in ok], 0) for i, qs in doors]
    core = set(street)
    if out['square']:
        s = out['square']
        core = {k for k in street if s[0] <= k[0] <= s[2] and s[1] <= k[1] <= s[3]}

    def way(src, target):
        """the straightest walk from src to a tile of target over the tiles a street may take, or None"""
        heap = [(0, k, -1) for k in sorted(src)]
        dist, prev = {(k, -1): 0 for k in src}, {}
        while heap:
            d, k, by = heapq.heappop(heap)
            if d > dist.get((k, by), 1 << 30):
                continue
            if k in target:
                path, at = [], (k, by)
                while at is not None:
                    path.append(at[0])
                    at = prev.get(at)
                return path[::-1]
            for i, (dx, dy) in enumerate(WG.D4):
                n = (k[0] + dx, k[1] + dy, k[2])
                if n not in ok:
                    continue
                c = d + 1 + (STREET_TURN if by != -1 and by != i else 0) + (2 if n in by_foot else 0) \
                    + (0 if n in walk else 1)
                if c < dist.get((n, i), 1 << 30):
                    dist[(n, i)] = c
                    prev[(n, i)] = (k, by)
                    heapq.heappush(heap, (c, n, i))
        return None
    order = sorted(goals, key=lambda g: (g[0], min((abs(q[0] - mx) + abs(q[1] - my) for q in g[2]), default=0), g[1]))
    for rank, _id, src, wide in order:
        got = way(src, core) if src else None
        if not got:
            continue
        new = set(got)
        for k in got:      # 3 tiles wide to a quarter, a market and the teleport room, 2 to a door
            for dx, dy in (((1, 0), (-1, 0), (0, 1), (0, -1)) if wide else ((1, 0), (0, 1))):
                q = (k[0] + dx, k[1] + dy, k[2])
                if q in ok:
                    new.add(q)
        street |= new
        core |= new
    if out['square'] and lamps:
        s = out['square']
        for k in ((s[0], s[1], z), (s[2], s[1], z), (s[0], s[3], z), (s[2], s[3], z)):
            if k not in entry:
                out['lamps'].append((k, lamps[0]))
    flag = tiles[min(core)]['flags'] if core else 0
    for k in sorted(street | {k for k, _i in out['lamps']}):
        t = tiles[k]
        t['ground'], t['items'] = grounds[(k[0] * 7919 + k[1] * 104729) % len(grounds)], []
        if k not in walk:
            t['flags'] = flag
            if flag & 1 and 'pz' in res:
                res['pz'].add(k)
            walk.add(k)
    for k, i in out['lamps']:
        tiles[k]['items'] = [(i, {})]
        walk.discard(k)
    side = {(k[0] + dx, k[1] + dy, k[2]) for k in street for dx, dy in C.D8} - street
    for k in sorted(side):
        t = tiles.get(k)
        if t is None or k in walk or k not in ok or k in {q for q, _i in out['lamps']}:
            continue
        t['items'] = [(i, a) for i, a in t['items'] if i in border]
        t['flags'] = flag
        if flag & 1 and 'pz' in res:
            res['pz'].add(k)
        walk.add(k)
    out['tiles'] = street
    out['relay'] = {(k[0] + dx, k[1] + dy, k[2]) for k in street | side for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & walk
    return out


MARKET_ROWS = 10        # stalls a small city's market holds (36 x 36); more make a second market


def market_parts(rows):
    """the stalls of a small city split into markets of at most MARKET_ROWS, as even as they go"""
    n = max(1, -(-len(rows) // MARKET_ROWS))
    k = -(-len(rows) // n)
    return [rows[i:i + k] for i in range(0, len(rows), k)]


def market_size(n):
    """the market zone of a small city for n stalls (a 6 x 6 stall and its gap of 2 a cell; the sizes the planner's
    placement filled in tries: 8 stalls in 28 x 30, 12 in 36 x 36; 18 in 40 x 40 only in some seeds: market_parts)"""
    return [28, 30] if n <= 8 else [36, 36]


def fit_markets(spec):
    """a small city grows wide enough for its market beside the plaza: the plaza stands in the middle of the width,
    so a side holds the zone gap, the market and the margin (a large city keeps its size: its market takes the slot
    north of the teleport room)"""
    levels = city_levels(spec)
    ci = -1
    for cont in spec['campaign']['continents']:
        for act in cont['acts']:
            city = act.get('city')
            if not city:
                continue
            ci += 1
            if city.get('houses', 4) > SMALL_CITY_HOUSES:
                continue
            parts = market_parts(market_rows(city_shop_rows(levels, ci, bool(city.get('wandering_paths'))), ci == 0))
            mw, mh = market_size(max(len(p) for p in parts))
            pw, ph = city.get('plaza', [40, 40])
            w, h = city['size']
            tall = max(ph, mh) if len(parts) == 1 else 2 * mh + C.GAP    # a second market below the first
            city['size'] = [max(w, pw + 2 * (C.GAP + mw + MARKET_MARGIN)), max(h, tall + 2 * MARKET_MARGIN)]


MARKET_MARGIN = 8       # tiles a side of a small city's market for the edge (area_plan_core MARGIN_LO 4) and slack


def stall_sign_tile(rec):
    """the wall tile beside a stall's door that carries its sign: west of the door, else east of it"""
    d = tuple(rec['door'][0])
    walls = {tuple(t) for t in rec['walls']}
    for dx in (-1, 1):
        t = (d[0] + dx, d[1], d[2])
        if t in walls and (t[0] + dx, t[1], t[2]) in walls:
            return t
    return None


def zone_decoration(biome):
    """phase 2: the open biomes whose floor reads as one sheet (bog water, lava, ember, the sky's marble) dress dense"""
    return 'dense' if biome.startswith(DENSE_BIOMES) else 'normal'


def zone_plan(cz, box, z, biome, kind, seed, monsters, entry, exit_, exit_to, theme, rng, boss_monster, spawn_target=0, band=None):
    """one campaign zone (O1110: a web of rooms, campaign_shape.py): the camp (pz, the start) on the entry side, hunt
    rooms along a winding spine and its arms, the boss room at the far end; deeper floors in the middle by stairs"""
    W, H = cz['size']
    F = cz.get('floors', 1)
    boss = cz.get('boss')
    form = kind if kind in CS.SIZES else 'waste'
    style = {} if form == 'dungeon' else dict(direct=True)
    width = 3 if form == 'dungeon' else 4
    zones, paths, conns, spawns, bl = [], [], [], [], []
    # deeper floors keep off the entry and exit rims (a quarter of the zone each): the link caves come in one floor
    # down under holes near those rims, so a deep floor there would stand in their way
    mx, my = max(18, W // 4), max(18, H // 4)
    ax1 = mx if 'w' in (entry, exit_) else CS.EDGE
    ax2 = W - mx if 'e' in (entry, exit_) else W - CS.EDGE
    ay1 = my if 'n' in (entry, exit_) else CS.EDGE
    ay2 = H - my if 's' in (entry, exit_) else H - CS.EDGE
    aw, ah = ax2 - ax1, ay2 - ay1
    cx, cy = (ax1 + ax2) // 2, (ay1 + ay2) // 2
    free = [d for d in 'nsew' if d not in (entry, exit_)]
    bside = free[rng.randrange(len(free))]
    arena = min(ZONE_MAX, max(ARENA_MIN[0], min(W, H) // 4))
    # the boss room goes on the deepest floor when it fits there beside the stairs' room, else on floor 1
    dw, dh = max(12, min(ZONE_MAX, aw // 4)), max(12, min(ZONE_MAX, ah // 4))
    span, own = (ah, dh) if bside in 'ns' else (aw, dw)
    boss_deep = bool(boss) and F >= 2 and (span - own) // 2 >= ARENA_MIN[0] + CS.GAP and min(aw, ah) >= ARENA_MIN[0] + 4
    if boss_deep:
        arena = min(arena, (span - own) // 2 - CS.GAP)

    leaf = ('camp', 'f1_c', 'f1_h') if cz.get('ruins') else ('camp', 'f1_h')

    def floor_of(f, area, start, end, fixed, bossroom, prefix, arms=None):
        if form == 'dungeon':
            fixed = {zid: CS.snap(r, area) for zid, r in fixed.items()}
        rooms, ways = CS.web(rng, area, form, start, end, fixed, bossroom, leaf, arms, prefix)
        for zid, r in rooms.items():
            row = dict(id=zid, floor=f, size=[r[2], r[3]], at=[r[0], r[1]])
            if zid == 'camp':
                row.update(shape='room', role='camp', pz=True)
            elif zid == 'boss':
                row.update(shape='arena', role='boss')
            else:
                row['ragged'] = True
                if zid == 'f1_h' or zid == 'f1_c' and cz.get('ruins'):
                    row['shape'] = 'room'
            zones.append(row)
        paths.extend(dict({'from': a, 'to': b, 'width': width}, **style) for a, b in ways)

    full = (CS.EDGE, CS.EDGE, W - CS.EDGE, H - CS.EDGE)
    camp = CS.side_spot(rng, entry, 9, 9, full, (0.2, 0.8))
    fixed = dict(camp=camp)
    if boss and not boss_deep:
        fixed['boss'] = CS.side_spot(rng, exit_, arena, arena, full)
        end = CS.middle(fixed['boss'])
    else:
        end = CS.middle(CS.side_spot(rng, exit_, 14, 14, full))
    if F >= 2 or cz.get('ruins'):
        cw, ch = (RUINS_SIDE, RUINS_SIDE) if cz.get('ruins') else (dw, dh)
        fixed['f1_c'] = (cx - cw // 2, cy - ch // 2, cw, ch)
    high = form != 'dungeon' and cz.get('plateaus')
    if high:
        # the plateau's own room, whole and at the end of a way: a lip and its ramps need the floor to themselves
        side = HIGH_SIDE[1 if high == 2 else 0]
        for _ in range(200):
            r = (rng.randint(full[0], full[2] - side), rng.randint(full[1], full[3] - side), side, side)
            if all(CS.apart(r, q) for q in fixed.values()):
                fixed['f1_h'] = r
                break
    if cz.get('ruins'):
        bl = [dict(id='ruin_%d' % (i + 1), kind='house', zone='f1_c', pz=False) for i in range(cz['ruins'])]
    fixed_1 = fixed
    floor_of(1, full, CS.middle(camp), end, fixed, 'boss' if boss and not boss_deep else None, 'f1_')
    inner = (ax1, ay1, ax2, ay2)
    for k in range(2, F + 1):
        name = 'deep_%d' % k
        fixed = {name: (cx - dw // 2, cy - dh // 2, dw, dh)}
        last = boss_deep and k == F
        way = bside if last else free[rng.randrange(len(free))]
        if last:
            fixed['boss'] = CS.side_spot(rng, bside, arena, arena, inner)
        end = CS.middle(fixed['boss'] if last else CS.side_spot(rng, way, 14, 14, inner))
        start = CS.middle(CS.side_spot(rng, OPP[way], 14, 14, inner))
        conns.append({'type': 'stairs', 'from': 'f1_c' if k == 2 else 'deep_%d' % (k - 1), 'to': name})
        floor_of(k, inner, start, end, fixed, 'boss' if last else None, name + '_')
    hunt_zones = [z_ for z_ in zones if z_['id'] not in ('camp', 'boss')]
    # a spawn block is one pack of 2: the copy's spawn target spread over its hunt rooms
    want = 2 * int(math.ceil(spawn_target / float(len(hunt_zones)))) if spawn_target else 0
    for i, zz in enumerate(hunt_zones):
        per = max(2, (zz['size'][0] * zz['size'][1]) // 45, want)
        spawns.append(dict(zone=zz['id'], monster=monsters[i % len(monsters)], count=per, pack=2 if per >= 4 else 1,
                           respawn=90, spread=True))
    if boss:
        spawns.append(dict(zone='boss', monster=monsters[-1], count=2, respawn=300))
    plan = dict(schema=C.SCHEMA_ID, id=cz['id'], name=cz['name'], biome=biome, size=[W, H], floors=F, roof=False,
                decoration=cz.get('decoration') or zone_decoration(biome),
                level=list(band or cz['level']), seed=seed, repair_reach=True, slivers=True,
                origin=dict(x=box[0], y=box[1], z=z), zones=zones, paths=paths, spawns=spawns, entry=dict(zone='camp'),
                exit=dict(zone='camp', to=dict(x=exit_to[0], y=exit_to[1], z=exit_to[2])))
    if boss_monster:
        plan['boss'] = dict(zone='boss', monster=boss_monster, respawn=BOSS_RESPAWN, title=boss)
    if conns:
        plan['connections'] = conns
    if bl:
        plan['buildings'] = bl
        plan['ruin'] = 55
    if kind != 'dungeon':
        if 'f1_h' in fixed_1:
            # O974: `plateaus: 2` raises two floors (a second tier), so a zone climbs as well as goes down
            hi_ = 2 if high == 2 else 1
            lo_ = 17 if hi_ == 2 else 8
            plan['plateaus'] = dict(count=1, size=[lo_, lo_ + 4], height=hi_, ramps=1, zones=['f1_h'])
            if cz.get('waterfalls'):
                plan['waterfalls'] = dict(count=1)
        # the lakes in the two largest rooms of floor 1, off the stairs' room and the plateau
        big = sorted((z_ for z_ in hunt_zones if z_['floor'] == 1 and z_['id'] not in ('f1_c', 'f1_h')),
                     key=lambda z_: (-min(z_['size']), z_['id']))
        if cz.get('water') and big:
            plan['water'] = dict(lakes=[dict(zone=z_['id'], radius=[2, 3]) for z_ in big[:2]])
    return plan


# ================================================================================================= terrain (phase 2)
def _near(own, k, r):
    x, y, z = k
    return any((x + dx, y + dy, z) in own for dy in range(-r, r + 1) for dx in range(-r, r + 1))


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


def landings_of(res):
    """the tiles the stairs, holes and ladders between the floors of an area set a player down on"""
    return sorted({tuple(b) for l in res.get('links') or () for _a, b in l['edges']})


def near_landing(t, landings, r=LANDING_CLEAR):
    return any(t[2] == q[2] and max(abs(t[0] - q[0]), abs(t[1] - q[1])) <= r for q in landings)


def landing_crowd(res):
    """[(monster, tile, landing)] of the monsters inside LANDING_CLEAR of a landing, the boss left out (its room is its own)"""
    ends = landings_of(res)
    return [(e[3], e[:3], q) for e in spawn_entries(dict(res, boss=None)) for q in ends if near_landing(e[:3], [q])]


def clear_landings(res):
    """O1187: the packs round the landings of the stairs go to the open ground of the same floor that is farthest from every
    other pack, so a player who comes down or up has a screen of peace and the zone keeps its monsters. A floor with no
    such ground keeps the pack where it was and the audit says so. -> packs moved"""
    ends = landings_of(res)
    if not ends:
        return 0
    near = ((0, 0),) + tuple(C.D8)
    pz = {t for t in res['walk'] if res['tiles'].get(t, {}).get('flags', 0) & PC.FLAG_PZ}
    held = {tuple(res['arrival'])} | {tuple(t) for l in res['links'] for e in l['edges'] for t in e}
    room = res['zrect'].get('boss')

    def stands(x, y, z):
        return [t for t in ((x + dx, y + dy, z) for dx, dy in near) if t in res['walk']]

    def crowds(s):
        return any(near_landing(e[:3], ends) for e in spawn_entries(dict(res, spawns=[s], boss=None)))

    def free(t):
        # a whole pack fits, off the landings, the camp, the entry and the boss room
        return t not in held and len(stands(*t)) == 9 and not any(near_landing(q, ends) or q in pz for q in stands(*t)) and \
            not (t[2] == res['arrival'][2] and max(abs(t[0] - res['arrival'][0]), abs(t[1] - res['arrival'][1])) < 4) and \
            not (room and t[2] == room[4] and room[0] <= t[0] <= room[2] and room[1] <= t[1] <= room[3])
    go = [s for s in res['spawns'] if crowds(s)]
    if not go:
        return 0
    stay = [(s['x'], s['y'], s['z']) for s in res['spawns'] if not crowds(s)]
    if res.get('boss'):
        stay.append((res['boss']['x'], res['boss']['y'], res['boss']['z']))
    gap = {}
    for t in sorted(t for t in res['walk'] if t[2] in {s['z'] for s in go}):
        if free(t):
            gap[t] = min([(t[0] - q[0]) ** 2 + (t[1] - q[1]) ** 2 for q in stay if q[2] == t[2]] or [1 << 30])
    moved = 0
    for s in go:
        spots = [t for t in gap if t[2] == s['z'] and gap[t] >= 4]
        if not spots:
            continue
        at = max(spots, key=lambda t: (gap[t], -t[1], -t[0]))
        s['x'], s['y'] = at[0], at[1]
        moved += 1
        for t in gap:
            if t[2] == at[2]:
                gap[t] = min(gap[t], (t[0] - at[0]) ** 2 + (t[1] - at[1]) ** 2)
    res['spawn_xml'] = PC.spawn_xml(res['spawns'], res.get('boss'), res.get('npcs') or [], res['walk'])
    return moved


def denser(plan, factor):
    """the plan with every pack spawn (not the boss room's) grown by factor"""
    p = copy.deepcopy(plan)
    rows = []
    for s in p['spawns']:
        if s['zone'] != 'boss':
            s['count'] = max(s['count'], int(math.ceil(s['count'] * factor)))
            s['pack'] = 2 if s['count'] >= 4 else 1
        while s['count'] > SPAWN_ROW_MAX:                   # a big hall's row past the plan's limit goes on in a second one
            rows.append(dict(s, count=SPAWN_ROW_MAX))
            s = dict(s, count=s['count'] - SPAWN_ROW_MAX)
        rows.append(s)
    p['spawns'] = rows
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
def link_area_plan(key, name, box, z_from, z_to, biome, seed, band):
    """the area that joins two continents on foot (O972): a room on each floor between the surface floor of the one before
    and the next one's, the floors joined by stairs; on one floor a pass. -> plan"""
    z0, floors = WCN.link_floors(z_from, z_to)
    W, H = box[2] - box[0] + 1, box[3] - box[1] + 1
    fw, fh = WCN.LINK_FLOOR
    zones, conns, paths = [], [], []
    # the halls step across the box floor by floor (the climb is a walk from one side to the other), each with a wing
    # north or south of it: one hall alone reads as a box
    for f in range(1, floors + 1):
        t = (f - 1) / float(max(1, floors - 1))
        x = int(round(3 + t * (W - fw - 6))) if floors > 1 else (W - fw) // 2
        y = (H - fh) // 2
        zones.append(dict(id='floor_%d' % f, floor=f, size=[fw, fh], at=[x, y], ragged=True, role='passage'))
        ww, wh = max(10, fw // 2), max(5, (H - fh) // 2 - 6)
        wy = 3 if f % 2 else H - 3 - wh     # 3 tiles off the hall, inside the usable 3..H-4
        zones.append(dict(id='wing_%d' % f, floor=f, size=[ww, wh], at=[x + (fw - ww) // 2 + (4 if f % 2 else -4), wy],
                          ragged=True))
        paths.append({'from': 'floor_%d' % f, 'to': 'wing_%d' % f, 'width': 3})
        if f > 1:
            conns.append({'type': 'stairs', 'from': 'floor_%d' % (f - 1), 'to': 'floor_%d' % f})
    plan = dict(schema=C.SCHEMA_ID, id=key, name=name, biome=biome, size=[W, H], floors=floors, level=band, seed=seed,
                repair_reach=True, origin=dict(x=box[0], y=box[1], z=z0), decoration='normal', zones=zones, paths=paths,
                entry=dict(zone='floor_1'))
    if conns:
        plan['connections'] = conns
    return plan


def act_sign_text(act):
    """the pt-BR words on the sign at an act's entry (O974, owner 2026-12-11: every act open, the sign only informs):
    the act and its level band"""
    lo = min(z['level'][0] for z in act['zones'])
    hi = max(z['level'][1] for z in act['zones'])
    return '%s: nível %d-%d' % (act['name'], lo, hi)


LINK_NAMES = {'up': ('A Grande Escadaria', 'the great stair up'), 'down': ('A Descida', 'the descent'),
              'pass': ('O Passo', 'the pass')}


def _with_single_job(special_ids, fn):
    """run one campaign area compile task in a worker (or serially): keep WG.SPECIAL current and avoid nested pools"""
    WG.SPECIAL.clear()
    WG.SPECIAL.update(special_ids)
    old = os.environ.get('CINDERS_PLAN_JOBS')
    os.environ['CINDERS_PLAN_JOBS'] = '1'
    try:
        return fn()
    finally:
        if old is None:
            os.environ.pop('CINDERS_PLAN_JOBS', None)
        else:
            os.environ['CINDERS_PLAN_JOBS'] = old


def _compile_link_task(plan, client_pair, special_ids):
    return _with_single_job(special_ids, lambda: WG.compile_or_fail(plan, client_pair, None))


def _compile_city_task(plan, z0, box, seed, client_pair, special_ids, theme='earth'):
    def run():
        cplan, cres = WG.compile_or_fail(plan, client_pair, None)
        mrelay = clear_market(cres, client_pair)
        mrelay |= pave_city(cres, theme, client_pair)['relay']
        _g, relay = WCN.open_rim(cres, z0, WG.sub_seed(seed, cplan['id']), client_pair)
        _g, cleared, relay2 = WCN.organic_outline(cres, z0, box, WG.sub_seed(seed, cplan['id']), client_pair)
        return cplan, cres, relay | relay2 | mrelay, cleared
    return _with_single_job(special_ids, run)


def _compile_district_task(dplan, did, z0, box, seed, client_pair, special_ids, theme='earth'):
    def run():
        p, dres = WG.compile_or_fail(dplan, client_pair, None)
        prelay = pave_city(dres, theme, client_pair)['relay']
        _g, relay = WCN.open_rim(dres, z0, WG.sub_seed(seed, did), client_pair)
        _g, cleared, relay2 = WCN.organic_outline(dres, z0, box, WG.sub_seed(seed, did), client_pair)
        return p, dres, relay | relay2 | prelay, cleared
    return _with_single_job(special_ids, run)


def _compile_zone_task(cz, box, z0, zb, kind, seed, mlist, entry, exit_, landing, theme, cont_theme,
                       zrng_state, boss_m, target, band, client_pair, special_ids):
    def run():
        zrng = random.Random()
        zrng.setstate(zrng_state)
        for again in range(ZONE_WEBS):
            plan = zone_plan(cz, box, z0, zb, kind, WG.sub_seed(seed, cz['id'] + (':%d' % again if again else '')), mlist,
                             entry, exit_, landing, theme, zrng, boss_m, spawn_target=target, band=band)
            try:
                plan, res = WG.compile_or_fail(plan, client_pair, None, zone_tries())
                break
            except WG.WorldError:
                if again == ZONE_WEBS - 1:
                    raise
        warns = []
        dens = hunt_density(res, boss_m)
        for _grow in range(DENSITY_PASSES):
            if not 0 < dens < DENSITY_LOW:
                break
            try:
                p2, r2 = WG.compile_or_fail(denser(plan, DENSITY_GOAL / dens), client_pair, None)
                d2 = hunt_density(r2, boss_m)
                if d2 <= dens:
                    break
                plan, res, dens = p2, r2, d2
            except WG.WorldError as e:
                warns.append('zone %s: the denser packs did not compile (%s)' % (cz['id'], str(e)[:120]))
                break
        clear_landings(res)
        polish = dict(look=look_polish(plan, res), arena=arena_polish(res, cont_theme) if boss_m else 0,
                      embers=embers(res, cont_theme, WG.sub_seed(seed, cz['id'] + ':embers')))
        relay, cleared = set(), set()
        if kind != 'dungeon':
            _g, relay = WCN.open_rim(res, z0, WG.sub_seed(seed, cz['id']), client_pair)
            _g, cleared, relay2 = WCN.organic_outline(res, z0, box, WG.sub_seed(seed, cz['id']), client_pair)
            relay |= relay2
        return plan, res, polish, relay, cleared, warns
    return _with_single_job(special_ids, run)


def _run_batch(ex, items, step):
    """run [(key, weight, step_args, fn, args)] in parallel on ex (largest first) or serially; -> {key: result}"""
    if not items:
        return {}
    if ex is None:
        out = {}
        for key, _w, sa, fn, args in items:
            step(*sa)
            out[key] = fn(*args)
        return out
    import concurrent.futures as CF
    out = {}
    futs = {}
    for key, _w, sa, fn, args in sorted(items, key=lambda x: -x[1]):
        futs[ex.submit(fn, *args)] = (key, sa)
    try:
        for f in CF.as_completed(futs):
            key, sa = futs[f]
            out[key] = f.result()
            step(*sa)
    except Exception:
        for g in futs:
            g.cancel()
        raise
    return out


def build_campaign(*args, **kw):
    """_build_campaign with the cyclic garbage collector off (O1083): the world is millions of small dicts and lists that
    all stay, and each full collection walked every one of them; reference counts free what the build drops"""
    was = gc.isenabled()
    gc.disable()
    try:
        return _build_campaign(*args, **kw)
    finally:
        if was:
            gc.enable()


def _build_campaign(spec, seed=None, profile=None, client_pair=None, items_xml=None, log=print, progress=None):
    """the campaign world (O962) as one continuous landmass per continent (O972): see world_continent.py"""
    import numpy as np
    step = progress or (lambda *_a: None)
    spec = copy.deepcopy(spec)
    spec['_seed'] = seed if seed is not None else spec.get('seed', 1)
    fit_markets(spec)
    if client_pair is None:
        client_pair = spec.get('client_pair')
        if client_pair is None:
            try:
                import client_pair as CP
                client_pair = CP.PAIR_ASSETS
            except ImportError:
                client_pair = None
    knobs = WCN.continent_knobs(WCN.load_profile())
    errs = layout_errors(spec, knobs)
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
    cfg = WG.audit_cfg(client_pair)
    mons = C.monsters()
    qa, gaps = [], []
    E = lambda m: qa.append(('ERROR', m))
    W = lambda m: qa.append(('WARN', m))
    camp = spec['campaign']
    act_by_id = {a['id']: a for c in camp['continents'] for a in c['acts']}
    copies_of = lambda a: zone_copies(spec, act_by_id[a], act_by_id[a]['zones'][0])
    lay = WCN.grow_layout(spec, districts_of, DISTRICT_SIZE, knobs)
    blocks = WCN.copy_blocks(lay, copies_of)
    boxes = lay['boxes']
    act_order = lay['act_order']
    act_index = {a: i for i, a in enumerate(act_order)}
    act_cont = lay['act_cont']
    areas, conts = [], []
    nconts = len(camp['continents'])
    occupied = set()
    entries, zones_out, cities_out, stairs_out = [], [], [], []
    town = 0


    def add_area(a):
        areas.append(a)
        clash = occupied & set(a['res']['tiles'])
        if clash:
            E('area %s shares %d tile(s) with an area before it' % (a['id'], len(clash)))
        occupied.update(a['res']['tiles'])
        return len(areas) - 1

    special_ids = tuple(ids)
    if WG.compile_jobs() > 1:
        if not WCN.WALL_IDS:
            WCN.WALL_IDS.update(WCN._wall_ids(client_pair))
        import audit_plan_look as _AL  # noqa: F401
        ex = WG._executor()
    else:
        ex = None
    clevels = city_levels(spec)

    # ---- phase 1: prepare and compile all links and cities across continents (parallel when compile_jobs() > 1)
    link_specs = {}
    city_specs = {}
    batch1 = []
    for ci, cont in enumerate(camp['continents']):
        theme = WG.THEMES[cont['theme']]
        z0 = cont.get('z', 7)
        lc = lay['conts'][ci]
        rec = dict(id=cont['id'], name=cont['name'], theme=cont['theme'], z=z0, layout=dict(rect=lc['rect']),
                   cities=[], zones=[], links=[], gaps=[], joints=[], openings=[], roads=[])
        conts.append(rec)
        if ci:
            lk = 'link_%s' % cont['id']
            m = lay['meta'][lk]
            way = 'up' if m['z_to'] < m['z_from'] else 'down' if m['z_to'] > m['z_from'] else 'pass'
            lb, g = pick_biome(['cave'], cat, theme, lk)
            rec['gaps'] += g
            first = cont['acts'][0]['zones'][0]
            plan = link_area_plan(lk, LINK_NAMES[way][0], boxes[lk], m['z_from'], m['z_to'], lb,
                                  WG.sub_seed(spec['_seed'], lk), play_band(*first['level']))
            bx = boxes[lk]
            w = (bx[2] - bx[0] + 1) * (bx[3] - bx[1] + 1) * plan['floors']
            link_specs[ci] = dict(lk=lk, m=m, way=way, act=cont['acts'][0]['id'])
            batch1.append((('link', ci), w, (ci, nconts, 'link', 1, 1, lk),
                           _compile_link_task, (plan, client_pair, special_ids)))
        cspecs = []
        for act in cont['acts']:
            city = act.get('city')
            if not city:
                continue
            town += 1
            cb, g = pick_biome(city.get('biome', [theme['city']]), cat, theme, city['id'])
            rec['gaps'] += g
            houses = city.get('houses', 4)
            shops = city.get('shops', 2)
            if houses <= SMALL_CITY_HOUSES:
                fake = dict(id=city['id'], name=city['name'], city=dict(size=city['size'], name=city['name'],
                                                                        **{k: city[k] for k in ('plaza', 'shops', 'houses') if k in city}))
                plan = WG.city_plan(fake, boxes[city['id']], z0, cb, WG.sub_seed(spec['_seed'], city['id'] + ':city'), {})
                for zz in plan['zones']:
                    if zz['id'] == 'tproom':
                        zz['size'] = list(TPROOM_MAIN if town == 1 else TPROOM_SIZE)
            else:
                plan = big_city_plan(city, '%s_city' % city['id'], boxes[city['id']], z0, cb,
                                     WG.sub_seed(spec['_seed'], city['id'] + ':city'), min(houses, CORE_HOUSES), shops)
            crows = city_shop_rows(clevels, town - 1, bool(city.get('wandering_paths')))
            add_market(plan, crows, houses > SMALL_CITY_HOUSES, first=town == 1)
            add_posts(plan, crows)
            bx = boxes[city['id']]
            w = (bx[2] - bx[0] + 1) * (bx[3] - bx[1] + 1)
            cspecs.append(dict(act=act, city=city, cb=cb, town=town))
            batch1.append((('city', ci, city['id']), w, (ci, nconts, 'city', 1, 1, city['id']),
                           _compile_city_task, (plan, z0, bx, spec['_seed'], client_pair, special_ids, cont['theme'])))
        city_specs[ci] = cspecs

    res1 = _run_batch(ex, batch1, step)

    # ---- phase 2: validate city landings, then prepare and compile all districts and zones across continents
    district_specs = {}
    zone_specs = {}
    batch2 = []
    for ci, cont in enumerate(camp['continents']):
        theme = WG.THEMES[cont['theme']]
        z0 = cont.get('z', 7)
        rec = conts[ci]
        for cinfo in city_specs[ci]:
            act, city, cb, ctown = cinfo['act'], cinfo['city'], cinfo['cb'], cinfo['town']
            cplan, cres, _relay, _cleared = res1[('city', ci, city['id'])]
            tp = cres['zrect']['tproom']
            landing = ((tp[0] + tp[2]) // 2, (tp[1] + tp[3]) // 2, tp[4])
            if landing not in cres['walk']:
                raise WG.WorldError('%s: the teleport room has no walkable middle' % cplan['id'])
            crec = dict(id=city['id'], area=cplan['id'], name=city['name'], act=act['id'], cont=ci, town=ctown,
                        landing=landing, districts=[], serves=[], wandering_paths=bool(city.get('wandering_paths')), npcs=[])
            rec['cities'].append(crec)
            cinfo['crec'] = crec
            dlist = districts_of(city)
            dspecs = []
            for k, n in enumerate(dlist):
                did = '%s_d%d' % (city['id'], k + 1)
                dplan = big_city_plan(city, did, boxes[did], z0, cb, WG.sub_seed(spec['_seed'], did), n, 0, district=True)
                dplan['exit'] = dict(zone='plaza', to=dict(x=landing[0], y=landing[1], z=landing[2]))
                bx = boxes[did]
                w = (bx[2] - bx[0] + 1) * (bx[3] - bx[1] + 1)
                dspecs.append(dict(k=k, did=did))
                batch2.append((('district', ci, city['id'], k), w, (ci, nconts, 'district', k + 1, len(dlist), did),
                               _compile_district_task, (dplan, did, z0, bx, spec['_seed'], client_pair, special_ids, cont['theme'])))
            district_specs[(ci, city['id'])] = dspecs
        allz = [(act, z) for act in cont['acts'] for z in act['zones']]
        hub = None
        hub_of = {}
        for act in cont['acts']:
            if act.get('city'):
                hub = next(c for c in rec['cities'] if c['id'] == act['city']['id'])
            hub_of[act['id']] = hub
            hub['serves'].append(act['id'])
        taken = set()
        prev_med = 0
        zspecs = []
        for k, (act, cz) in enumerate(allz):
            box = boxes[cz['id']]
            prev_box = boxes[lay['anchor'][cz['id']]] if lay['anchor'].get(cz['id']) else None
            next_box = boxes[allz[k + 1][1]['id']] if k + 1 < len(allz) else None
            exit_ = side_toward(box, next_box) if next_box else (OPP[side_toward(box, prev_box)] if prev_box else 'e')
            entry = side_toward(box, prev_box) if prev_box else OPP[exit_]
            if entry == exit_:
                exit_ = next(d for d in ('e', 's', 'n', 'w') if d != entry)
            zrng = random.Random(WG.sub_seed(spec['_seed'], 'zone:' + cz['id']))
            zb, g = pick_biome(cz['biome'], cat, theme, cz['id'])
            rec['gaps'] += g
            kind = cat['biomes'][zb]['kind']
            lo, hi = cz['level']
            band = play_band(lo, hi)
            words = cz.get('words') or theme['words']
            ceil_ = int(STEP_CEILING * max(prev_med, 8)) if prev_med else None
            zerrs = []
            if cz.get('monsters'):
                # O1052: the monsters of an old hunt by name (spec field monsters), each a monster of the pool
                mlist = [mons[m.lower()]['name'] for m in cz['monsters'] if m.lower() in mons]
                for m in cz['monsters']:
                    if m.lower() not in mons:
                        zerrs.append('zone %s: no monster file for %s' % (cz['id'], m))
                if not mlist:
                    raise WG.WorldError('zone %s: none of its monsters has a monster file' % cz['id'])
            else:
                mlist = WG.pick_monsters(band, words, zrng, k=2 if cz['size'][0] < 100 else 3, taken=taken, in_band=True,
                                         ceiling=ceil_)
            taken.update(mlist)
            taken.update(mons[m.lower()]['name'] for m in cz.get('retired') or () if m.lower() in mons)   # O1141: swapped out here, drawn nowhere later
            lv_ = sorted((mons.get(n.lower()) or {}).get('level') or 0 for n in mlist)
            prev_med = lv_[len(lv_) // 2] if lv_ else prev_med
            boss = cz.get('boss')
            boss_m = mons[boss.lower()]['name'] if boss and boss.lower() in mons else None
            hub = hub_of[act['id']]
            players, target = zone_density(spec, act, cz)
            w = (box[2] - box[0] + 1) * (box[3] - box[1] + 1) * cz.get('floors', 1)
            zspecs.append(dict(k=k, act=act, cz=cz, box=box, zb=zb, kind=kind, mlist=mlist, entry=entry, exit_=exit_,
                               boss=boss, boss_m=boss_m, hub=hub, players=players, target=target, errs=zerrs))
            batch2.append((('zone', ci, k), w, (ci, nconts, 'zone', k + 1, len(allz), cz['id']),
                           _compile_zone_task,
                           (cz, box, z0, zb, kind, spec['_seed'], mlist, entry, exit_, hub['landing'], theme,
                            cont['theme'], zrng.getstate(), boss_m, target, band, client_pair, special_ids)))
        zone_specs[ci] = zspecs

    res2 = _run_batch(ex, batch2, step)

    # ---- assemble areas, cities, zones and QA messages in exact continent / act / zone order (deterministic)
    for ci, cont in enumerate(camp['continents']):
        rec = conts[ci]
        if ci:
            ls = link_specs[ci]
            lk, m, way = ls['lk'], ls['m'], ls['way']
            lp, lres = res1[('link', ci)]
            add_area(dict(id=lk, key=lk, kind='link', cont=ci, act=ls['act'], res=lres, plan=lp))
            stairs_out.append(dict(id=lk, kind=way, name=LINK_NAMES[way][0], box=list(boxes[lk]), floors=lp['floors'],
                                   z=[m['z_from'], m['z_to']], from_cont=camp['continents'][ci - 1]['id'], to_cont=cont['id'],
                                   act=ls['act']))
        for cinfo in city_specs[ci]:
            act, city, crec = cinfo['act'], cinfo['city'], cinfo['crec']
            cplan, cres, crelay, ccleared = res1[('city', ci, city['id'])]
            add_area(dict(id=cplan['id'], key=city['id'], kind='city', cont=ci, act=act['id'], res=cres, plan=cplan,
                          relay=crelay, cleared=ccleared))
            for dinfo in district_specs[(ci, city['id'])]:
                did = dinfo['did']
                dplan, dres, drelay, dcleared = res2[('district', ci, city['id'], dinfo['k'])]
                add_area(dict(id=did, key=did, kind='district', cont=ci, act=act['id'], res=dres, plan=dplan,
                              relay=drelay, cleared=dcleared))
                crec['districts'].append(dict(id=did, arrival=list(dres['arrival'])))
        for zinfo in zone_specs[ci]:
            act, cz, box = zinfo['act'], zinfo['cz'], zinfo['box']
            zb, kind, mlist = zinfo['zb'], zinfo['kind'], zinfo['mlist']
            entry, exit_, boss, boss_m = zinfo['entry'], zinfo['exit_'], zinfo['boss'], zinfo['boss_m']
            hub, players, target = zinfo['hub'], zinfo['players'], zinfo['target']
            for em in zinfo['errs']:
                E(em)
            plan, res, polish, relay, cleared, warns = res2[('zone', ci, zinfo['k'])]
            for wm in warns:
                W(wm)
            add_area(dict(id=plan['id'], key=cz['id'], kind='zone', cont=ci, act=act['id'], res=res, plan=plan,
                          relay=relay, cleared=cleared))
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
            zr = dict(id=cz['id'], name=cz['name'], src=cz.get('from'), act=act['id'], act_name=act['name'], cont=cont['id'],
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
    zrec = {z['id']: z for z in zones_out}
    # ================================================================================== merge
    step(nconts, nconts, 'merge', 1, 1, spec['id'])
    tiles, owner, walk = {}, {}, set()
    for ai, ar in enumerate(areas):
        for k, t in ar['res']['tiles'].items():
            if k not in tiles:
                tiles[k] = t
                owner[k] = ai
        walk |= ar['res']['walk']
    dungeon = lambda ar: (cat['biomes'].get(ar['plan'].get('biome')) or {}).get('kind') == 'dungeon'
    for ai, ar in enumerate(areas):
        own = ar['res']['tiles']
        trim = dungeon(ar) and ar['kind'] == 'zone'
        for k, t in sorted(ar['res']['frame'].items()):
            if trim and k[2] == ar['res']['origin'][2] and not _near(own, k, DUNGEON_FRAME):
                continue
            if k not in tiles:
                tiles[k] = t
                owner[k] = ai
    # ================================================================================== the land of every continent
    land_ai = {}
    for act_id in act_order:
        ci = act_cont[act_id]
        z0 = conts[ci]['z']
        r = WCN.act_region_box(lay, act_id)
        res = WCN.land_res(set(), [], r, z0)
        areas.append(dict(id='land_%s' % act_id, key=None, kind='land', cont=ci, act=act_id, res=res,
                          plan=dict(id='land_%s' % act_id, biome='land', size=[r[2] - r[0] + 1, r[3] - r[1] + 1], floors=1,
                                    level=list(play_band(*act_by_id[act_id]['zones'][0]['level'])))))
        land_ai[act_index[act_id]] = len(areas) - 1
    grids = []
    soft = set()
    land = 0
    key_ai = {a['key']: i for i, a in enumerate(areas) if a.get('key')}
    for ci, rec in enumerate(conts):
        lc = lay['conts'][ci]
        grid = WCN.Grid(ci, rec['z'], lc['rect'])
        grids.append(grid)
        ga = [(key_ai[k], lay['meta'][k]['act']) for k in lc['keys'] if k in key_ai]
        step(ci, nconts, 'land', 1, 1, rec['id'])
        stats = WCN.lay_land(grid, tiles, owner, walk, areas, ga, act_index, rec['theme'], spec['_seed'], cfg,
                             land_ai, lambda a: a['kind'] == 'zone' and not dungeon(a),
                             WCN.bridges_of(lay, ci, act_index), soft, client_pair=client_pair,
                             no_grove=set().union(*[a.get('cleared') or set() for a in areas]))
        rec['land'] = stats
        land += stats['land']
        city = next(a for a in areas if a['id'] == rec['cities'][0]['area'])
        rec['land_ground'] = city['res']['manifest']['frame']['ground']
    surf = WG.Surface(tiles, walk, areas, client_pair, stock=True)
    surf.both = True     # O974: two families with an edge either way never meet with a plain cut
    # ================================================================================== ways in, act passages, roads
    width = 3
    nodes = {}          # (grid, act index) -> [land tiles the roads join]
    caves = []
    opened = set()
    for ci, rec in enumerate(conts):
        grid = grids[ci]
        for k in lay['conts'][ci]['keys']:
            ai = key_ai.get(k)
            if ai is None or (k, grid.z) in opened:
                continue
            opened.add((k, grid.z))
            ar = areas[ai]
            if not any(t[2] == grid.z for t in ar['res']['walk']):
                continue
            a_idx = act_index[lay['meta'][k]['act']]
            n = knobs['openings'] if ar['kind'] == 'zone' else 2 if ar['kind'] == 'city' else 1
            made = []
            if not (ar['kind'] == 'zone' and dungeon(ar)):
                near = tuple(ar['res']['arrival']) if ar['kind'] == 'zone' else None
                orng = random.Random(WG.sub_seed(spec['_seed'], 'open:%s:%d' % (k, ci)))
                made = WCN.open_area(surf, tiles, walk, owner, ar, ai, grid, a_idx, n, orng, width, near)
            for land_t, inner in made:
                nodes.setdefault((ci, a_idx), []).append(land_t)
                rec['openings'].append(dict(area=ar['id'], land=list(land_t), inner=list(inner)))
            if not made:
                if ar['kind'] != 'zone':
                    E('%s: no way in from the land on floor %d' % (ar['id'], grid.z))
                    continue
                zr = zrec[k]
                cv = WCN.cave_way(tiles, walk, occupied, ar, grid, a_idx, conts[ci], grid.z, client_pair, log,
                                  spec['_seed'], play_band(*zr['level']), cat, rec['theme'],
                                  {tuple(j[0]) for j in rec['joints']})
                if cv is None:
                    E('%s: no way in from the land (no opening, no cave)' % ar['id'])
                    continue
                cai = add_area(dict(id=cv['id'], key=None, kind='way', cont=ci, act=lay['meta'][k]['act'], res=cv['res'],
                                    plan=cv['plan'], zone=k))
                for kk, t in cv['res']['tiles'].items():
                    if kk not in tiles:
                        tiles[kk] = t
                        owner[kk] = cai
                for kk, t in cv['res']['frame'].items():
                    if kk not in tiles:
                        tiles[kk] = t
                        owner[kk] = cai
                walk |= cv['res']['walk']
                surf.core.update(cv['res']['tiles'])
                for e in cv['ends']:
                    rec['joints'].append((e[0], e[1], None))
                rec['links'].append(dict(id=cv['id'], kind='cave', zones=[k], z=grid.z + 1, gate=None,
                                         holes=[list(e[0]) for e in cv['ends']], ladders=[list(e[1]) for e in cv['ends']],
                                         act=lay['meta'][k]['act']))
                caves.append(cv['id'])
                nodes.setdefault((ci, a_idx), []).append(cv['ends'][0][0])
    for i in range(len(act_order) - 1):
        a, b = act_order[i], act_order[i + 1]
        ca, cb = act_cont[a], act_cont[b]
        grid = grids[ca]
        last = act_by_id[a]['zones'][-1]['id']
        nxt = act_by_id[b]['zones'][0]['id']
        near = WG.box_center(boxes[last])
        gp = WCN.act_passage(tiles, walk, owner, grid, act_index[a], act_index[b], near, land_ai[act_index[a]],
                             land_ai.get(act_index[b]))
        if gp is None:
            E('act %s -> %s: no passage across the ridge' % (a, b))
            continue
        entries.append(dict(id='%s_to_%s' % (a, b), act=b, from_act=a, at=list(gp['way'][-1]), cont=conts[ca]['id'],
                            zone=nxt, tiles=[list(t) for t in gp['tiles']],
                            sign=list(gp['sign']) if gp['sign'] else None, sign_id=WCN.ACT_SIGN if gp['sign'] else None,
                            text=act_sign_text(act_by_id[b])))
        if gp['sign'] is None:
            W('act %s -> %s: no tile for the sign of its entry' % (a, b))
        nodes.setdefault((ca, act_index[a]), []).append(gp['way'][0])
        nodes.setdefault((ca, act_index[b]), []).append(gp['way'][-1])
    for (ci, a_idx), ns in sorted(nodes.items()):
        rec = conts[ci]
        act_id = act_order[a_idx]
        fam = WG.road_family(WG.THEMES[rec['theme']], camp['continents'][ci], cat, client_pair)
        if rec['theme'] == 'sky' and (surf.rules.get(fam) or {}).get('*') is None and 'kit_goldpath' in surf.families:
            fam = 'kit_goldpath'   # O974: the sky's gold road had no edge on the marble: the kit's path has its lip
        grounds = [row[0] for row in surf.families[fam]['grounds'] if isinstance(row[0], int)]
        rrng = random.Random(WG.sub_seed(spec['_seed'], 'roads:%s:%d' % (act_id, ci)))
        sides = 2 + len(act_by_id[act_id]['zones'])
        got = WCN.lay_roads(surf, tiles, walk, grids[ci], a_idx, ns, grounds, rrng, sides, seed=spec['_seed'])
        rec['roads'].append(dict(act=act_id, family=fam, tiles=got['tiles'], roads=got['roads'], sides=got['sides'],
                                 nodes=len(set(ns))))
    # O976: the land takes the decoration kit of its nearest zone (walkable pieces, lone blockers, lights in the dark)
    dress_ex = (set(surf.border_ids) | WCN.border_pieces_all(client_pair) | WCN.shore_ids_all(cfg) | WCN._wall_ids(client_pair) | WCN.STAIR_LIKE | set(ids)
                | {WCN.ACT_SIGN})
    dress_keep = {k for k, t in tiles.items() if t.get('beach')}   # O980: the coast band stays bare
    for rec in conts:
        for o in rec['openings']:
            dress_keep.add(tuple(o['land']))
            dress_keep.add(tuple(o['inner']))
    for g in entries:
        dress_keep.update(tuple(t) for t in g['tiles'])
        if g.get('sign'):
            dress_keep.add(tuple(g['sign']))
    for rec in conts:
        for hole, ladder, _aid in rec['joints']:
            for q in (hole, ladder):
                for dx, dy in C.D8 + ((0, 0),):
                    dress_keep.add((q[0] + dx, q[1] + dy, q[2]))
    for ci, rec in enumerate(conts):
        grid = grids[ci]
        act_zones = {}
        for ai, ar in enumerate(areas):
            if ar['kind'] != 'zone' or ar.get('cont') != ci or dungeon(ar) or ar.get('copy_of'):
                continue
            if not any(t[2] == grid.z for t in ar['res']['walk']):
                continue
            b = cat['biomes'].get(ar['plan'].get('biome')) or {}
            dark = rec['theme'] in WCN.DARK_THEMES or b.get('kind') in WCN.DARK_KINDS
            act_zones.setdefault(act_index[ar['act']], []).append((ai, dark))
        rec['dress'] = WCN.dress_land(tiles, walk, grid, areas, act_zones, rec['theme'], spec['_seed'], dress_ex,
                                      set(surf.fam), dress_keep, surf.road)
    floors = {rec['z'] for rec in conts}
    bfoot = set()
    for a in areas:
        for r in a['res'].get('buildings') or ():
            bfoot.update(r['foot'])
    sealed = seal_world(tiles, walk, owner, conts, grids, floors)
    if sealed:
        W('%d tile(s) of rock or void laid where the floor met nothing' % len(sealed))
    painted = join_floors(surf, tiles, walk, floors, bfoot)
    if painted:
        W('%d floor tile(s) took the family round them or a strip of earth (no edge either way)' % len(painted))
    if True:     # the land is laid in every campaign world: its border pieces always
        surf.borders(conts, every=True)
        for k in sorted(redo_round(tiles, sealed | painted)):
            surf.lay(k)
        for ar in areas:
            for k in sorted(ar.get('relay') or ()):
                if k in tiles:
                    surf.lay(k)
        # O974: where an area's own ground meets the land the area's tile takes the land's border pieces too (the land
        # tile took the area's above): the seam has an edge both ways
        lands = set(land_ai.values())
        seam = set()
        for k, ai in owner.items():
            if ai in lands and k in walk:
                for dx, dy in C.D8:
                    q = (k[0] + dx, k[1] + dy, k[2])
                    oq = owner.get(q)
                    if oq is not None and oq not in lands and (q in walk or surf.family(q) in surf.still) \
                            and areas[oq]['kind'] in ('zone', 'city', 'district'):
                        seam.add(q)
        for k in sorted(seam):
            surf.lay(k)
        left = surf.sweep(client_pair, everywhere=True)
        if left:
            W('%d orphan border piece(s) left round the ways in' % left)
    # ================================================================================== joints, temples, NPCs, houses
    for rec in conts:
        for hole, ladder, aid in rec['joints']:
            tiles[hole]['items'].append((HOLE, {'aid': aid} if aid else {}))
            tiles[ladder]['items'].append((LADDER, {}))
    by_id = {a['id']: a for a in areas}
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
            towns.append((crec['town'], WG.town_name(crec['name']), crec['temple']))   # O988: ASCII in the OTBM (the database towns table)
        rec['temple'] = rec['cities'][0]['temple']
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
                    WG.drop_house_movables(tiles, walk, ht)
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
    # ================================================================================== the land closed off, its packs
    blockers = {}
    import area_plan_decor as D
    groups = D.kits()['groups']
    for th, (blk, _spr) in WCN.LAND_KIT.items():
        blockers[th] = [i for g_ in blk if g_ in groups for i in groups[g_]['ids'] if i not in WCN.STAIR_LIKE]
    land_set = set(land_ai.values())

    def close_off(starts, edges_, among):
        """walkable land tiles of `among` that no start reaches on foot become a grove (a pocket behind trees)"""
        dist = {}
        for s in starts:
            if s not in dist:
                C.tile_reach(walk, s, (), edges_, seen=dist)   # a copy's walk stops where an earlier one went
        n = 0
        for k in sorted(among):
            if k in walk and k not in dist and k in owner and areas[owner[k]]['kind'] == 'land':
                th = conts[areas[owner[k]]['cont']]['theme']
                b_ = blockers.get(th) or blockers['earth']
                tiles[k]['items'].append((b_[(k[0] * 7 + k[1] * 13) % len(b_)], {}))
                walk.discard(k)
                n += 1
        return n
    edges0 = WG.map_edges(tiles, walk, ids)
    land_keys = [k for k, ai in owner.items() if ai in land_set]
    closed = close_off([conts[0]['temple']], edges0, land_keys)
    if closed:
        W('%d land tile(s) no one reached were closed by groves' % closed)
    keep = set()
    for rec in conts:
        for o in rec['openings']:
            keep.add(tuple(o['land']))
    for g in entries:
        keep.update(tuple(t) for t in g['tiles'])
    road_all = set(surf.road)
    land_spawns = 0
    for act_id in act_order:
        ci = act_cont[act_id]
        grid = grids[ci]
        a_idx = act_index[act_id]
        zs = [zrec[z['id']] for z in act_by_id[act_id]['zones']]
        mrng = random.Random(WG.sub_seed(spec['_seed'], 'landspawn:' + act_id))

        def monsters_near(k, zs=zs):
            best = min(zs, key=lambda z: (max(z['box'][0] - k[0], 0, k[0] - z['box'][2]) +
                                          max(z['box'][1] - k[1], 0, k[1] - z['box'][3]), z['id']))
            ms = best['monsters']
            return ms[(k[0] * 31 + k[1] * 17) % len(ms)] if ms else None
        off = WCN.keep_off_set(tiles, walk, grid, road_all | keep, grid.z)
        sp, n_walk = WCN.land_spawns(walk, tiles, grid, a_idx, monsters_near, off, knobs['land_density'], mrng, grid.z)
        lar = areas[land_ai[a_idx]]
        lw = {k for k in walk if owner.get(k) == land_ai[a_idx]}
        lar['res'].update(WCN.land_res(lw, sp, WCN.act_region_box(lay, act_id), grid.z))
        land_spawns += len(sp)
    # ================================================================================== the copies: an act's region moved
    portals = []
    copy_off = {}
    for act_id in act_order:
        n = copies_of(act_id)
        ci = act_cont[act_id]
        rec = conts[ci]
        grid = grids[ci]
        a_idx = act_index[act_id]
        mine = [i for i, a in enumerate(areas) if a.get('act') == act_id and a['kind'] in ('zone', 'way', 'land')
                and not a.get('copy_of')]
        src = set()
        for i in mine:
            if areas[i]['kind'] != 'land':
                src.update(k for k in areas[i]['res']['tiles'] if k in tiles)
                src.update(k for k in areas[i]['res']['frame'] if owner.get(k) == i)
        ys, xs = np.nonzero((grid.lab == a_idx) & (grid.kind >= 1))
        to_ridge = set()
        rbox = WCN.act_region_box(lay, act_id)
        for r_, c_ in zip(ys.tolist(), xs.tolist()):
            k = (c_ + grid.x1, r_ + grid.y1, grid.z)
            if k not in tiles or k in src or not (rbox[0] <= k[0] <= rbox[2] and rbox[1] <= k[1] <= rbox[3]):
                continue    # land past the region (a band towards the next act) stays out of the copies
            kind = int(grid.kind[r_, c_])
            if kind in (2, 3, 4) and owner.get(k) in land_set:
                src.add(k)
            else:
                to_ridge.add(k)     # a city, a district, a link area, an act passage: closed in the copies
        for z in act_by_id[act_id]['zones']:
            zr = zrec[z['id']]
            b = zr['boss']
            zres_ = areas[key_ai[z['id']]]['res']
            zr['copies'].append(dict(copy=0, area=z['id'], dx=0, dy=0, origin=list(zres_['origin']), box=zr['box'],
                                     start=zr['start'], entry=zr['start'], cap=zr['players_per_copy'],
                                     spawns=zr['spawns_per_copy'], boss_at=b['at'] if b else None))
        for i in range(1, n):
            dx, dy, block = blocks[(act_id, i)]
            copy_off[(act_id, i)] = (dx, dy)
            step(ci, nconts, 'copy', i, n - 1, '%s_c%d' % (act_id, i))
            rid = grid.ridge_ground
            amap = {}
            for src_i in mine:
                sa = areas[src_i]
                cid = '%s_c%d' % (sa['id'], i)
                if sa['kind'] == 'land':
                    inb = (lambda x, y: rbox[0] <= x <= rbox[2] and rbox[1] <= y <= rbox[3])
                    res = WCN.land_res({(k[0] + dx, k[1] + dy, k[2]) for k in sa['res']['walk'] if inb(k[0], k[1])},
                                       [dict(s, x=s['x'] + dx, y=s['y'] + dy) for s in sa['res']['spawns'] if inb(s['x'], s['y'])],
                                       block, sa['res']['origin'][2])
                else:
                    res = WG.shift_result(sa['res'], dx, dy)
                areas.append(dict(id=cid, key=None, kind=sa['kind'], cont=ci, act=act_id, res=res,
                                  plan=dict(sa['plan'], id=cid), copy_of=sa['id'], copy=i, offset=(dx, dy)))
                amap[src_i] = len(areas) - 1
            for k in src:
                nk = (k[0] + dx, k[1] + dy, k[2])
                if nk in tiles:
                    E('copy %s_c%d: tile %s taken twice' % (act_id, i, nk))
                    continue
                tiles[nk] = WCN.copy_tile(tiles[k])
                # land of another act's region that the act's grid label gave it: the copy's own land
                owner[nk] = amap.get(owner[k]) if owner[k] in amap else amap[land_ai[a_idx]]
                if k in walk:
                    walk.add(nk)
            if rid is not None:
                # O980: the coast band reaches the region box's edge, where the copy ends: the rock closes it there
                cut = {(k[0] + ddx, k[1] + ddy, k[2]) for k in src if k in walk for ddx, ddy in C.D8}
                cut = {q for q in cut if q not in src and q not in to_ridge}
                for k in sorted(to_ridge | cut):
                    nk = (k[0] + dx, k[1] + dy, k[2])
                    if nk not in tiles:
                        tiles[nk] = dict(ground=rid, items=[], flags=0)
                        owner[nk] = amap[land_ai[a_idx]]
                # the border pieces round what closed
                ring = set()
                for k in to_ridge | cut:
                    for ddx, ddy in C.D8:
                        q = (k[0] + dx + ddx, k[1] + dy + ddy, k[2])
                        if q in tiles and (q[0] - dx, q[1] - dy, q[2]) in src:
                            ring.add(q)
                for q in sorted(ring):
                    surf.lay(q)
            for src_i, nai in amap.items():
                res = areas[nai]['res']
                if areas[src_i]['kind'] != 'land':
                    res['tiles'] = {k: tiles[k] for k in res['tiles'] if k in tiles}
                    res['frame'] = {k: tiles[k] for k in res['frame'] if k in tiles}
                outside = [t for t in list(res['tiles']) + list(res['frame']) + list(res['walk'])
                           if not (block[0] <= t[0] <= block[2] and block[1] <= t[1] <= block[3])]
                if outside:
                    E('copy %s: %d tile(s) outside its block %s' % (areas[nai]['id'], len(outside), block))
                sa = areas[src_i]
                if sa['kind'] == 'zone':
                    zr = zrec[sa['id']]
                    b = zr['boss']
                    zr['copies'].append(dict(copy=i, area=areas[nai]['id'], dx=dx, dy=dy, origin=list(res['origin']),
                                             box=[zr['box'][0] + dx, zr['box'][1] + dy, zr['box'][2] + dx, zr['box'][3] + dy],
                                             start=list(res['arrival']), entry=list(res['arrival']),
                                             cap=zr['players_per_copy'], spawns=len(res['spawns']),
                                             boss_at=[b['at'][0] + dx, b['at'][1] + dy, b['at'][2]] if b and b['at'] else None))
            for l in [l for l in rec['links'] if l.get('act') == act_id]:
                for h_, l_ in zip(l['holes'], l['ladders']):
                    hk, lk_ = (h_[0] + dx, h_[1] + dy, h_[2]), (l_[0] + dx, l_[1] + dy, l_[2])
                    rec['joints'].append((hk, lk_, None))
    for zr in zones_out:
        zr['capacity'] = sum(c_['cap'] for c_ in zr['copies'])
    # land closed off inside the copies (a city or a link area that closed may leave land behind it)
    copy_land = [k for k, ai in owner.items() if areas[ai].get('copy_of') and areas[ai]['kind'] == 'land']
    if copy_land:
        edges1 = WG.map_edges(tiles, walk, ids)
        starts = [tuple(c['entry']) for z in zones_out for c in z['copies'] if c['copy']]
        closed = close_off(starts, edges1, copy_land)
        if closed:
            W('%d land tile(s) of the copies no one reached were closed by groves' % closed)
    # a blocking prop the opened rim left alone (its rock round it gone) goes: the look audit's LONE_PROP
    import audit_plan_look as LK
    lone = 0
    for a in areas:
        if a['kind'] != 'zone':
            continue
        for code, x, y, z, text in LK.look_findings(a['plan'], a['res']):
            if code == 'LONE_PROP':
                pid = int(text.split()[1])
                for t in {id(q): q for q in (tiles.get((x, y, z)), a['res']['tiles'].get((x, y, z))) if q}.values():
                    t['items'] = [it for it in t['items'] if it[0] != pid]
                lone += 1
    if lone:
        W('%d lone prop(s) on the opened rims taken away' % lone)
    if any(areas[ai].get('copy_of') for ai in set(owner.values())):
        left = surf.sweep(client_pair, everywhere=True)
        if left:
            W('%d orphan border piece(s) left in the copies' % left)
    drop_area_exits(conts, {a['id']: a for a in areas}, tiles)
    # O1216 (owner 2026-12-28, "coloque os tps somente na cidade principal"): no teleport to a hunt, a copy or a quarter in a
    # city: the waypoint opens every hunt (campaign.lua X.enter, X.pickInstance), the quarters are reached on foot
    # (district_faults). The portals of the systems stand in the first city's court (portal_court)
    for rec in conts:
        for crec in rec['cities']:
            crec['tp_portals'] = []
    world_npcs = place_city_npcs(spec, conts, by_id, tiles, walk, E)
    seals = place_waypoints(conts, by_id, tiles, walk, world_npcs, E)
    bfoot.update(tuple(p) for rec in conts for crec in rec['cities'] for p in crec.get('post_floor') or ())
    world_objects, object_places = place_city_objects(conts, by_id, tiles, walk, world_npcs, E, client_pair)
    world_objects = seals + world_objects
    for rec in conts:
        for hole, ladder, aid in rec['joints']:
            if not any(i == HOLE for i, _a in tiles[hole]['items']):
                tiles[hole]['items'].append((HOLE, {}))
                tiles[ladder]['items'].append((LADDER, {}))
    # O974: a pillar piece drawn as a diagonal flight reads as stairs where there is none: it goes everywhere
    # O976: a statue drawn in two layers shows cut off (the client draws the first): a one-layer statue instead
    for t in tiles.values():
        if any(i in WCN.STAIR_LIKE for i, _a in t['items']):
            t['items'] = [it for it in t['items'] if it[0] not in WCN.STAIR_LIKE]
        if any(i in WCN.LAYERED_SWAP for i, _a in t['items']):
            t['items'] = [(WCN.LAYERED_SWAP.get(i, i), a) for i, a in t['items']]
    # ================================================================================== QA
    by_id = {a['id']: a for a in areas}
    for a in areas:
        for r in a['res'].get('buildings') or ():
            bfoot.update(r['foot'])
    sealed, painted, laid = mend_world(surf, tiles, walk, owner, conts, grids, floors, bfoot)
    if sealed or painted or laid:
        W('last pass: %d tile(s) sealed, %d repainted, %d given their edge pieces' % (len(sealed), len(painted), laid))
    gravel = set(v for v in ((cfg.get('pieces') or {}).get('gravel') or {}).values() if isinstance(v, int))
    ways = {tuple(t) for g in entries for t in g['tiles']} | {tuple(g['at']) for g in entries}
    ways |= {tuple(o[k]) for rec in conts for o in rec['openings'] for k in ('land', 'inner')}
    ways |= {tuple(cp['entry']) for rec in conts for zr in rec['zones'] for cp in zr['copies']}      # O1110
    ways |= {tuple(zr['start']) for rec in conts for zr in rec['zones']}
    # O1110: a hunt cut off on foot looked reached through its city's teleport and was never joined: the join asks for the
    # way on foot, so each block of copies (reached by a portal alone) starts from the entry of its first hunt
    world_portals = {tuple(p['at']) for p in portals} | {tuple(a['res']['exit']['at']) for a in areas if a['res'].get('exit')}
    firsts = {}
    for rec in conts:
        for zr in rec['zones']:
            for cp in zr['copies']:
                if cp['copy']:
                    firsts.setdefault((zr['act'], cp['copy']), tuple(cp['entry']))
    dropped, cleared = reopen_blocked(tiles, walk, block_pieces(client_pair), [conts[0]['temple']] + sorted(firsts.values()),
                                      ids, soft=gravel, keep=ways, portals=world_portals)
    turned = open_cleared(surf, tiles, walk, cleared, dropped, block_pieces(client_pair))
    opened = redo_round(tiles, turned)
    if turned:
        WCN.lay_shores(tiles, floors, cfg, only=opened)
        W('%d rock tile(s) beside the opened ways turned to floor, the edge laid round them' % len(turned))
    if dropped or cleared:   # O988: a blocking piece on a walkable tile: not walkable, or its piece off where it cut a way
        W('blocking pieces: %d tile(s) no longer counted walkable, %d cleared of their piece to keep a way open (first %s)' % (
            len(dropped), len(cleared), ', '.join('%d,%d,%d' % k for k in sorted(cleared)[:3]) or '-'))
    faults = world_faults(tiles, walk, surf, floors, bfoot, rects=[(rec['layout']['rect'], rec['z']) for rec in conts],
                          view=True)
    for kind in FAULTS:
        n, at = faults[kind]
        if n:
            E('map fault %s: %d tile(s), first at %s' % (kind, n, ', '.join('%d,%d,%d' % tuple(p) for p in at[:3])))
    edges_all = WG.map_edges(tiles, walk, ids)
    cont_of = {k: areas[ai]['cont'] for k, ai in owner.items()}
    foot = [e for e in edges_all if e[0] not in world_portals]
    # O974: nothing sealed: one reach on foot from the first temple over every continent (the link areas join them)
    dist_all = C.tile_reach(walk, conts[0]['temple'], (), edges_all)
    for t in sorted(firsts.values()):   # O1216: a block of copies is entered by the waypoint, at the entry of its first hunt
        dist_all = C.tile_reach(walk, t, (), edges_all, seen=dist_all)
    moved, gone, off = ground_spawns(areas, tiles, walk, dist_all, ways)
    if moved or gone:
        W('%d pack(s) moved off tiles the last passes closed, %d dropped' % (moved, gone))
    if off:
        E('%d monster(s) spawn on a tile nobody can stand on (first %s at %d,%d,%d)' % ((len(off), off[0][0]) + tuple(off[0][1])))
    land_spawns = sum(len(areas[i]['res']['spawns']) for i in land_set)
    for rec in conts:
        for zr in rec['zones']:
            for cp in zr['copies']:
                cp['spawns'] = len(by_id[cp['area']]['res']['spawns'])
            zr['spawns_per_copy'] = min(cp['spawns'] for cp in zr['copies'])
            zr['monsters_per_copy'] = min(sum(s_['count'] for s_ in by_id[cp['area']]['res']['spawns']) for cp in zr['copies'])
    # the reach on foot of the zone starts and copy entries: two tiles that reach each other reach the same tiles, so
    # one walk forward and one backward serve every entry of a part (the copies of one block, the main land)
    parts = []

    def foot_reach(e):
        for fwd, bwd in reversed(parts):
            if e in fwd and e in bwd:
                return fwd
        fwd = C.tile_reach(walk, e, (), foot)
        parts.append((fwd, C.tile_reach_back(walk, e, foot)))
        return fwd
    leaks = {}
    for ci, rec in enumerate(conts):
        mine = {k for k in walk if cont_of.get(k) == ci}
        miss = {k for k in mine if k not in dist_all}
        rec['reach'] = dict(walkable=len(mine), reached=len(mine) - len(miss), unreached=len(miss), foreign=0)
        if miss:
            E('%s: %d walkable tile(s) not reached on foot from the first temple (first %s)' % (
                rec['id'], len(miss), sorted(miss)[0]))
        rec['chain'] = []
        for k in range(len(rec['zones']) - 1):
            a, b = rec['zones'][k], rec['zones'][k + 1]
            okk = tuple(b['start']) in foot_reach(tuple(a['start']))
            rec['chain'].append(dict(zones=[a['id'], b['id']], on_foot=okk))
            if not okk:
                E('%s: zone %s is not reached on foot from %s' % (rec['id'], b['id'], a['id']))
        for zr in rec['zones']:
            for cp in zr['copies']:
                fd = foot_reach(tuple(cp['entry']))
                aw = by_id[cp['area']]['res']['walk'] & walk
                lost = {t for t in aw if t not in fd}
                cp['reached'] = not lost
                if lost:
                    E('copy %s: %d walkable tile(s) not reached on foot from its entry' % (cp['area'], len(lost)))
                if cp['copy']:
                    b_ = tuple(blocks[(zr['act'], cp['copy'])][2])
                    if (id(fd), b_) not in leaks:
                        leaks[(id(fd), b_)] = sum(1 for t in fd if not (b_[0] <= t[0] <= b_[2] and b_[1] <= t[1] <= b_[3]))
                    if leaks[(id(fd), b_)]:
                        E('copy %s: %d tile(s) outside its block reached on foot' % (cp['area'], leaks[(id(fd), b_)]))
    # the whole road on foot: the first zone to the last boss
    first_z, last_z = zones_out[0], zones_out[-1]
    end = tuple(last_z['boss']['at']) if last_z.get('boss') and last_z['boss'].get('at') else tuple(last_z['start'])
    on_foot = end in dist_all or end in foot_reach(tuple(first_z['start']))
    if not on_foot:
        E('the last boss %s is not reached on foot from %s' % (end, first_z['id']))
    for g in entries:
        if tuple(g['at']) not in dist_all:
            E('act entry %s: its tile %s is not reached on foot' % (g['id'], g['at']))
    for p in portals:
        if tuple(p['to']) not in walk:
            E('portal at %s lands on a tile nobody can stand on %s' % (p['at'], p['to']))
    low = [k for k in tiles if k[0] < CAMPAIGN_MIN or k[1] < CAMPAIGN_MIN]
    if low:
        E('%d tile(s) below x / y %d (first %s): an instance grid may lie there' % (len(low), CAMPAIGN_MIN, sorted(low)[0]))
    for rec in conts:
        for crec in rec['cities']:
            cities_out.append(dict(id=crec['id'], name=crec['name'], cont=rec['id'], act=crec['act'], town=crec['town'],
                                   temple=list(crec['temple']), landing=list(crec['landing']), area=crec['area'],
                                   waypoint=list(crec['waypoint']) if crec.get('waypoint') else None,
                                   districts=crec['districts'], serves=crec['serves'], houses=crec['houses'],
                                   tp_portals=crec['tp_portals'], npcs=crec['npcs'], shops=crec.get('shops', [])))
    post_acts = {a['id'] for c in camp['continents'] for a in c['acts'] if a.get('post')}
    waypoints = [dict(zone=z['id'], name=z['name'], act=z['act'], cont=z['cont'], at=z['start'], hub=z['hub'],
                      **({'post': True} if z['act'] in post_acts else {}))
                 for z in zones_out]
    acts = []
    for cont in camp['continents']:
        for act in cont['acts']:
            zs = [z for z in zones_out if z['act'] == act['id']]
            acts.append(dict(id=act['id'], name=act['name'], cont=cont['id'], city=(act.get('city') or {}).get('id'),
                             zones=[z['id'] for z in zs], level=[min(z['level'][0] for z in zs), max(z['level'][1] for z in zs)],
                             minutes=sum(z['minutes'] or 0 for z in zs), **({'post': True} if act.get('post') else {})))
    npcs_out = [dict(n, city=c['id'], cont=c['cont']) for c in cities_out for n in c['npcs']]
    shops_out = [dict(sh, city=c['id'], town=c['town']) for c in cities_out for sh in c['shops']]
    walk_land = sum(len(areas[i]['res']['walk']) for i in land_set)
    continuous = dict(profile=knobs.get('source'), branch=knobs['branch'], openings=knobs['openings'],
                      land_density=knobs['land_density'], land_tiles=land, land_walkable=walk_land, land_spawns=land_spawns,
                      caves=len(caves), on_foot=on_foot, sealed=False,
                      roads=sum(r['tiles'] for rec in conts for r in rec['roads']))
    world_objects = world_objects + place_zone_waypoints(zones_out, tiles, walk, E)
    campaign = dict(acts=acts, zones=zones_out, gates=[],
                    entries=[{k: v for k, v in g.items() if k != 'tiles'} for g in entries],
                    cities=cities_out, waypoints=waypoints, npcs=npcs_out, shops=shops_out, hunt_teleport_room=False,
                    places=dict(campaign_places(cities_out, zones_out, tiles, walk, keep=object_tiles(world_objects) | court_tiles(object_places),
                                                shown=plaza_shown(cities_out, areas, world_npcs)),
                                **object_places), objects=world_objects, stairs=stairs_out, continuous=continuous,
                    exits=exit_rows(areas, tiles),
                    missing_bosses=missing_bosses(spec), gate_block=list(GATE_ACTION_BLOCK), min_xy=CAMPAIGN_MIN)
    for m in object_faults(dict(campaign=campaign, tiles=tiles, walk=walk, areas=areas, npcs=world_npcs, conts=conts, client_pair=client_pair)):
        E('city objects: %s' % m)
    door_ids = set().union(*[r['door_ids'] for a in areas for r in a['res']['buildings']] or [set()])
    return dict(spec=spec, tiles=tiles, walk=walk, owner=owner, areas=areas, conts=conts, houses=houses, house_of=house_of, opened_round=opened,
                doors=doors, towns=towns, portals=portals, travel=[], qa=qa, gaps=gaps, ids=ids, land=land,
                client_pair=client_pair, features=feat, npcs=world_npcs, campaign=campaign, door_ids=door_ids,
                faults={k: v[0] for k, v in faults.items()})


EXIT_AID = 47951        # areagen_config.lua aid.exit


def drop_area_exits(conts, by_id, tiles):
    """O1197: the exit portal of a city's own area led to the town's temple a few steps away and said nothing: it goes. O1216
    (owner 2026-12-28, "waypoint duplicado"): so does the exit portal of every copy of every hunt, which stood beside the
    waypoint seal and led to the city; the seal's window has the city in it (campaign_core.lua K.cityRow). A
    district's exit goes with the portal to it: the way between them is on foot (district_faults)"""
    n = 0
    gone = [crec['area'] for rec in conts for crec in rec['cities']]
    gone += [cp['area'] for rec in conts for zr in rec['zones'] for cp in zr['copies']]
    gone += [d['id'] for rec in conts for crec in rec['cities'] for d in crec['districts']]
    for area in gone:
        res = by_id[area]['res']
        ex = res.get('exit')
        if not ex:
            continue
        at = tuple(ex['at'])
        for t in {id(q): q for q in (tiles.get(at), res['tiles'].get(at)) if q}.values():
            # a city's own portal has the exit's action id and no goal; a copy's lost the id (world_continent.py copy_tile)
            # and has a goal
            keep = [it for it in t['items'] if not it[1].get('tele') and it[1].get('aid') != EXIT_AID]
            n += len(keep) != len(t['items'])
            t['items'] = keep
        res['exit'] = None
    return n


WAYPOINT_SEAL = 36985   # our waypoint seal (owner_decor.csv): 3 x 3, walkable, drawn up and left of its tile
SEAL_DOOR = 2           # tiles a seal keeps off a door
SEAL_NPC = 4            # tiles between the middle of a seal and an NPC at least
SEAL_START = 5          # tiles between a hunt's start and its seal at most (campaign_config.lua startRadius)


def seal_tiles(crec):
    """the 3 x 3 tiles of a city's waypoint seal, [] without one"""
    w = crec.get('waypoint')
    return [(w[0] + dx, w[1] + dy, w[2]) for dy in (-1, 0, 1) for dx in (-1, 0, 1)] if w else []


def place_waypoints(conts, by_id, tiles, walk, world_npcs, E):
    """O1197 (owner 2026-12-27: "Deixe um waypoint. Use um sprite bem óbvio"): one waypoint seal on the plaza of every city, the
    free 3 x 3 nearest to the plaza's middle, off the doors, off the talk ring of every NPC and off the tiles the servers' placers use round the temple. The
    middle goes to crec['waypoint'] (campaign.lua makes the nine tiles open the travel window) -> the city object rows"""
    out = []
    for rec in conts:
        for crec in rec['cities']:
            cres = by_id[crec['area']]['res']
            pz = cres['zrect']['plaza']
            z = pz[4]
            mx, my = (pz[0] + pz[2]) / 2, (pz[1] + pz[3]) / 2
            temple = crec['temple']
            doors = [d for r in cres['buildings'] for d in list(r['door']) + list(r.get('outside') or ()) if d[2] == z]
            npcs = [tuple(n['at']) for n in crec['npcs']] + [tuple(n['at']) for n in world_npcs if n.get('city') == crec['id']]

            def fits(c):
                if any(_cheb(c, n) < SEAL_NPC for n in npcs):
                    return False
                for t in seal_tiles(dict(waypoint=c)):
                    tile = tiles.get(t)
                    if t not in walk or not tile or tile['items'] or not tile.get('flags', 0) & PC.FLAG_PZ:
                        return False
                    if max(abs(t[0] - temple[0]), abs(t[1] - temple[1])) < TEMPLE_CLEAR:
                        return False
                    if any(max(abs(t[0] - d[0]), abs(t[1] - d[1])) < SEAL_DOOR for d in doors):
                        return False
                return True
            spots = [(x, y, z) for y in range(pz[1] + 2, pz[3] - 1) for x in range(pz[0] + 2, pz[2] - 1)]
            spots.sort(key=lambda c: (abs(c[0] - mx) + abs(c[1] - my), c[1], c[0]))
            got = next((c for c in spots if fits(c)), None)
            if got is None:
                E('%s: no free 3 x 3 on the plaza for the waypoint' % crec['area'])
                continue
            crec['waypoint'] = got
            at = (got[0] + 1, got[1] + 1, z)
            tiles[at]['items'].append((WAYPOINT_SEAL, {}))
            out.append(dict(city=crec['id'], kind='waypoint', item=WAYPOINT_SEAL, aid=0, at=list(at),
                            strip=[list(t) for t in seal_tiles(crec)]))
    return out


def zone_seal_spot(start, tiles, walk):
    """the middle of the seal beside a start: the nearest free 3 x 3, else (a start under leaves and pebbles) the walkable one with the
    least loose decoration, which the seal covers; never a tile with an id, a floor change or a portal. None without one"""
    ring = sorted(((dx, dy) for dx in range(-SEAL_START, SEAL_START + 1) for dy in range(-SEAL_START, SEAL_START + 1)
                   if max(abs(dx), abs(dy)) >= 2), key=lambda d: (max(abs(d[0]), abs(d[1])), abs(d[0]) + abs(d[1]), d[1], d[0]))
    best = None
    for dx, dy in ring:
        c = (start[0] + dx, start[1] + dy, start[2])
        nine = seal_tiles(dict(waypoint=c))
        if not all(t in walk and WG.free(tiles, t) and not any(a for _i, a in tiles[t]['items']) for t in nine):
            continue
        loose = sum(len(tiles[t]['items']) for t in nine)
        if best is None or loose < best[0]:
            best = (loose, c)
        if not loose:
            break
    return best and best[1]


def place_zone_waypoints(zones, tiles, walk, E):
    """O1197 (owner 2026-12-27: "Todos os waypoints serão com ele"): the same seal at the start of every copy of every hunt, the free
    3 x 3 nearest to the start and beside it (an arrival does not land on it), inside the start area that unlocks the
    waypoint. The middle goes to the copy's record -> the object rows"""
    out = []
    for z in zones:
        for cp in z['copies']:
            got = zone_seal_spot(cp['start'], tiles, walk)
            if got is None:
                E('%s: no free 3 x 3 beside the start for the waypoint' % cp['area'])
                continue
            cp['waypoint'] = list(got)
            at = (got[0] + 1, got[1] + 1, got[2])
            tiles[at]['items'].append((WAYPOINT_SEAL, {}))
            out.append(dict(city=None, zone=z['id'], copy=cp['copy'], kind='waypoint', item=WAYPOINT_SEAL, aid=0, at=list(at),
                            strip=[list(t) for t in seal_tiles(dict(waypoint=got))]))
    return out


def exit_rows(areas, tiles):
    """O1197: the exit portals left in the world, for the text over them (campaign.lua placeLabels)"""
    return sorted(list(e['at']) for e in (a['res'].get('exit') for a in areas)
                  if e and any(a.get('aid') == e['aid'] for _i, a in (tiles.get(tuple(e['at'])) or {'items': ()})['items']))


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


ROCK_FILL = 101     # the planner's rock (areaplan_build.lua): the fill round a hunt under the land


SEA_FLOOR, UNDER_SEEN = 7, 2     # the client draws down to the surface from above it, and two floors down underground


def last_seen(z):
    """the deepest floor a player on floor z sees"""
    return SEA_FLOOR if z <= SEA_FLOOR else min(15, z + UNDER_SEEN)


def shows_through(tiles, q):
    """O1216 (owner 2026-12-28, "pontos pretos dentro do mapa"): a floor below shows where q has no tile. The client draws
    a tile n floors down n tiles down and right (the tile over (x, y, z) is (x + 1, y + 1, z - 1)), and from the surface
    nothing underground at all: a cave under a hole of the surface left it black and counted as shown before"""
    return any((q[0] - n, q[1] - n, q[2] + n) in tiles for n in range(1, last_seen(q[2]) - q[2] + 1))


def seal_world(tiles, walk, owner, conts, grids, floors):
    """O974: no floor ends in the black: the pockets with no tile inside a continent take its rock (the void in the
    sky), and every tile round a walkable one of a continent floor that has nothing under it either takes the rock of
    that floor (a zone copy off the continent shows its land ring, not the black) -> the new tiles"""
    import numpy as np
    rock = {rec['z']: grids[ci].ridge_ground for ci, rec in enumerate(conts)}
    new = set()

    def put(k, g, near):
        tiles[k] = dict(ground=g, items=[], flags=0)
        if near in owner:
            owner[k] = owner[near]
        new.add(k)
    for ci, rec in enumerate(conts):
        x1, y1, x2, y2 = rec['layout']['rect']
        z0, g = rec['z'], rock[rec['z']]
        if not g:
            continue
        free = np.ones((y2 - y1 + 1, x2 - x1 + 1), dtype=bool)
        for k in tiles:
            if k[2] == z0 and x1 <= k[0] <= x2 and y1 <= k[1] <= y2:
                free[k[1] - y1, k[0] - x1] = False
        hole = WCN.enclosed(free)
        for r, c in zip(*np.nonzero(hole)):
            k = (int(c) + x1, int(r) + y1, z0)
            near = next(((k[0] + dx, k[1] + dy, z0) for dx, dy in C.D8 if (k[0] + dx, k[1] + dy, z0) in owner), None)
            put(k, g, near)
    rects = [(rec['layout']['rect'], rec['z']) for rec in conts]

    def rock_at(k):
        for (x1, y1, x2, y2), z in rects:
            if x1 <= k[0] <= x2 and y1 <= k[1] <= y2:
                if z == k[2]:
                    return rock[z]
                inside = True
                break
        else:
            inside = False
        return ROCK_FILL if inside or k[2] not in rock else rock[k[2]]
    for k in sorted(walk):
        g = rock_at(k)
        if not g:
            continue
        for dx, dy in C.D8:
            q = (k[0] + dx, k[1] + dy, k[2])
            if q in tiles:
                continue
            if shows_through(tiles, q):
                continue     # a floor below shows through: an open edge, not the black
            put(q, g, k)
    return new


ROAD_EARTH = 'coast_earth'      # the bare earth of the coast art: its edge lies over any floor


def road_over_rock(surf, tiles, reach=2):
    """O1083: the mud road has no edge with the rock and rift floors of the late acts. unify_floors gave a small road the
    floor round it; a road of more than its cap stayed with a plain cut on both sides (14,829 tiles of the Reaches). The
    road tiles within `reach` of a floor their family has no edge with take the bare earth, whose edge lies over any
    floor (the mud's too) -> the tiles changed"""
    if ROAD_EARTH not in surf.families:
        return set()
    grounds = [row[0] for row in surf.families[ROAD_EARTH]['grounds'] if isinstance(row[0], int)]
    clash, out = {}, set()
    for k in sorted(surf.road):
        if k not in tiles or k not in surf.walk:
            continue
        f = surf.family(k)
        if f is None or f == ROAD_EARTH or not surf.bordered(f, ROAD_EARTH):
            continue
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                q = (k[0] + dx, k[1] + dy, k[2])
                h = surf.family(q) if q in surf.walk else None
                if h is None or h == f or not surf.walkable.get(h, True):
                    continue
                if (f, h) not in clash:
                    clash[(f, h)] = not surf.bordered(f, h) and surf.bordered(ROAD_EARTH, h)
                if clash[(f, h)]:
                    out.add(k)
                    break
            if k in out:
                break
    for k in out:
        tiles[k]['ground'] = grounds[(k[0] * 7919 + k[1] * 104729) % len(grounds)]
        tiles[k]['items'] = [it for it in tiles[k]['items'] if it[0] not in surf.border_ids]
    return out


def earth_seams(surf, tiles, walk, floors, skip):
    """O1083: where two floors over the cap of unify_floors meet with no edge either way, the seam's tiles of the lower
    family take the bare earth: a strip one tile wide with an edge on both sides -> the tiles changed"""
    if ROAD_EARTH not in surf.families:
        return set()
    grounds = [row[0] for row in surf.families[ROAD_EARTH]['grounds'] if isinstance(row[0], int)]
    plain, out = {}, set()
    for k in walk:
        if k[2] not in floors or k in skip:
            continue
        f = surf.family(k)
        if f is None or not surf.walkable.get(f, True):
            continue
        for dx, dy in C.D8:
            q = (k[0] + dx, k[1] + dy, k[2])
            if q not in walk or q in skip:
                continue
            h = surf.family(q)
            if h is None or h == f:
                continue
            if (f, h) not in plain:
                plain[(f, h)] = (surf.walkable.get(h, True) and (surf.z.get(f, 0), f) < (surf.z.get(h, 0), h)
                                 and not surf.bordered(f, h) and surf.bordered(ROAD_EARTH, f) and surf.bordered(ROAD_EARTH, h))
            if plain[(f, h)]:
                out.add(k)
                break
    for k in out:
        tiles[k]['ground'] = grounds[(k[0] * 7919 + k[1] * 104729) % len(grounds)]
        tiles[k]['items'] = [it for it in tiles[k]['items'] if it[0] not in surf.border_ids]
    return out


def join_floors(surf, tiles, walk, floors, skip):
    """O1083: every plain cut between two walkable floors closed: the small patches first with the roads left out (a patch
    that took the rock beside a road pulled the whole road into the rock after it), then the roads, the patches again,
    and a strip of earth between two big floors -> the tiles changed"""
    out = unify_floors(surf, tiles, walk, floors, set(skip) | surf.road)
    out |= road_over_rock(surf, tiles)
    out |= unify_floors(surf, tiles, walk, floors, skip)
    return out | earth_seams(surf, tiles, walk, floors, skip)


def unify_floors(surf, tiles, walk, floors, skip, cap=2500):
    """O974: two walkable families that meet with no edge either way (no rule, or the same height): the smaller patch
    (a component of one family, buildings left alone) takes the ground of the biggest such neighbour, smallest first,
    until none is left or only patches over cap tiles remain -> the repainted tiles"""
    fam_of = {}
    for k in walk:
        if k[2] in floors and k not in skip:
            f = surf.family(k)
            if f is not None and surf.walkable.get(f, True):
                fam_of[k] = f
    comp, members, cfam = {}, [], []
    for k in sorted(fam_of):
        if k in comp:
            continue
        f, i = fam_of[k], len(members)
        comp[k] = i
        stack, got = [k], []
        while stack:
            t = stack.pop()
            got.append(t)
            for dx, dy in WG.D4:
                q = (t[0] + dx, t[1] + dy, t[2])
                if q not in comp and fam_of.get(q) == f:
                    comp[q] = i
                    stack.append(q)
        members.append(got)
        cfam.append(f)
    adj = [set() for _ in members]
    for k, i in comp.items():
        for dx, dy in C.D8:
            j = comp.get((k[0] + dx, k[1] + dy, k[2]))
            if j is not None and j != i:
                adj[i].add(j)
    parent = list(range(len(members)))
    size = [len(m) for m in members]

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    fam_now = list(cfam)
    for _round in range(12):
        moved = False
        for i in sorted(range(len(members)), key=lambda i_: (size[i_], i_)):
            if find(i) != i or size[i] > cap:
                continue
            nb = {find(j) for j in adj[i]} - {i}
            bad = [j for j in nb if fam_now[j] != fam_now[i] and not surf.bordered(fam_now[i], fam_now[j])]
            if not bad:
                continue
            tgt = max(bad, key=lambda j: (size[j], -j))
            parent[i] = tgt
            size[tgt] += size[i]
            adj[tgt] |= adj[i]
            moved = True
        if not moved:
            break
    out = set()
    for i, m in enumerate(members):
        r = find(i)
        f = fam_now[r]
        if f == cfam[i]:
            continue
        grounds = [row[0] for row in surf.families[f]['grounds'] if isinstance(row[0], int)]
        for k in m:
            t = tiles[k]
            t['ground'] = grounds[(k[0] * 7919 + k[1] * 104729) % len(grounds)]
            t['items'] = [it for it in t['items'] if it[0] not in surf.border_ids]
            out.add(k)
    return out


def redo_round(tiles, ks):
    """the tiles whose border pieces change when ks changed ground: ks and their 8 neighbours"""
    out = set()
    for k in ks:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (k[0] + dx, k[1] + dy, k[2])
                if q in tiles:
                    out.add(q)
    return out


def block_pieces(client_pair):
    """O988: the item ids that block a creature on a tile the build counts walkable: the dirt walls and the mountain's
    gravel edge of areagen_config.lua `pieces` (both "blocking" there) and the planner's wall pieces"""
    cfg = WG.audit_cfg(client_pair)
    out = set(WCN._wall_ids(client_pair))
    for name in ('dirt_wall', 'gravel'):
        out.update(v for v in ((cfg.get('pieces') or {}).get(name) or {}).values() if isinstance(v, int))
    return {i for i in out if i >= 100}   # the wall tables also hold counts and weights


STAIR_TOP = 411   # the ground at the top of the stone stairs (area_plan_plateau.py)
POCKET = 64   # O988: a walkable part this small cut off by blocking pieces is dropped (ground nobody stands on), not joined


SPAWN_MOVE = 6     # tiles a pack may move when the last passes took its place


def ground_spawns(areas, tiles, walk, reached, ways=()):
    """the last passes close tiles after the packs were laid: every pack back on tiles of its own area someone can walk to, the
    spawn text made again. A pack moves to the nearest place with as many free tiles as it had, else the one with the most; one
    with no place goes. The boss keeps its place -> (packs moved, packs dropped, [(name, tile) of monsters still off the ground])"""
    near = ((0, 0),) + tuple(C.D8)
    ring = sorted(((x, y) for x in range(-SPAWN_MOVE, SPAWN_MOVE + 1) for y in range(-SPAWN_MOVE, SPAWN_MOVE + 1)),
                  key=lambda q: (max(abs(q[0]), abs(q[1])), abs(q[0]) + abs(q[1]), q))
    ways = set(ways)
    moved, dropped, off = 0, 0, []
    for a in areas:
        res = a['res']
        if not res.get('spawns') and not res.get('boss'):
            continue
        good = {t for t in res['walk'] if t in walk and t in reached}
        ends = landings_of(res) if a['kind'] == 'zone' else []

        def stands(s, on):
            spots = [t for t in ((s['x'] + dx, s['y'] + dy, s['z']) for dx, dy in near) if t in on]
            return spots if (s['x'], s['y'], s['z']) in on else []
        taken = {t for s in res['spawns'] for t in stands(s, good)[:s['count']]}
        out = []
        for s in res['spawns']:
            want = min(s['count'], len(stands(s, res['walk'])) or 1)
            if len(stands(s, good)) >= want:
                out.append(s)
                continue
            mine = set(stands(s, good)[:s['count']])
            best, most = None, 0
            for dx, dy in ring:
                t = (s['x'] + dx, s['y'] + dy, s['z'])
                if t not in good or t in ways or t in taken - mine or tiles[t]['flags'] & PC.FLAG_PZ:
                    continue
                if near_landing(t, ends, LANDING_CLEAR + 1):    # O1187: the pack's other monsters stand a tile round it
                    continue
                q = dict(s, x=t[0], y=t[1])
                n = sum(1 for u in stands(q, good) if u not in taken or u in mine)
                if n > most:
                    best, most = q, n
                if n >= want:
                    break
            taken -= mine
            if best is None:
                dropped += 1
                continue
            moved += (best['x'], best['y']) != (s['x'], s['y'])
            best['count'] = min(s['count'], len(stands(best, good)))
            taken.update(stands(best, good)[:best['count']])
            out.append(best)
        res['spawns'] = out
        res['spawn_xml'] = PC.spawn_xml(out, res.get('boss'), res.get('npcs') or [], good)
        for sp in ET.fromstring(res['spawn_xml']):
            for m in sp.findall('monster'):
                t = (int(sp.get('centerx')) + int(m.get('x')), int(sp.get('centery')) + int(m.get('y')), int(m.get('z')))
                if t not in walk:
                    off.append((m.get('name'), t))
        b = res.get('boss')
        if b and not stands(b, good):
            off.append((b['monster'], (b['x'], b['y'], b['z'])))
    return moved, dropped, off


def reopen_blocked(tiles, walk, block_ids, starts, ids, soft=(), keep=(), portals=()):
    """O988: the live walk of run 48904183289 found the link cave of the Great Staircase walled off from the land: the
    last pass laid a dirt wall or a gravel edge on a tile the build still counted walkable. Every such tile leaves the
    walkable set. A part that is then cut off from the starts (the first temple: one reach over every continent, O974)
    of POCKET tiles or fewer leaves it too; a bigger one is joined again by taking the pieces off the fewest blocked
    tiles between (a breadth-first walk over them, first over the tiles without a `soft` piece, the mountain's gravel
    edge, whose removal shows the black under the mountain). A tile of `keep` (the ways the build laid on purpose) keeps
    walkable and loses its piece. `portals`: the teleport tiles, no way on foot (O1110). -> (dropped, cleared) tile sets"""
    from collections import deque
    blocked = {k for k in walk if any(i in block_ids for i, _a in tiles[k]['items'])} if block_ids else set()
    if not blocked:
        return set(), set()
    # O1110: a tile that changes the floor and the tile it leads to are ways too (a gravel edge on the foot of a hill's
    # stairs cut the whole top off: the join below walks one floor only)
    keep = set(keep) | {k for e in WG.map_edges(tiles, walk, ids) if e[0] not in portals for k in e}
    must = blocked & keep        # a way the build laid (an act passage, an opening, a stair): its piece comes off
    blocked -= must
    walk -= blocked
    edges = [e for e in WG.map_edges(tiles, walk, ids) if e[0] not in portals]
    reached = set()
    for st in starts:
        if tuple(st) in walk and tuple(st) not in reached:
            reached.update(C.tile_reach(walk, tuple(st), (), edges))
    lost = walk - reached
    pockets = set()
    rest = set(lost)
    while rest:
        comp = set(C.tile_reach(rest, next(iter(rest)), (), edges))
        rest -= comp
        if len(comp) <= POCKET and not comp & must:     # O1110: a kept way is joined, never left as a pocket of one tile
            pockets |= comp
    lost -= pockets
    walk -= pockets
    cleared = set(must)

    def nb(k):
        return [(k[0] + dx, k[1] + dy, k[2]) for dx, dy in C.D8]
    # the walk between may pass a dropped pocket too (gravel, a pocket, gravel): those tiles are walked over, not cleared
    for allowed in ({k for k in blocked if not any(i in soft for i, _a in tiles[k]['items'])} | pockets, blocked | pockets):
        if not lost:
            break
        par = {}
        q = deque()
        for b in sorted(allowed):
            if any(n in reached for n in nb(b)):
                par[b] = None
                q.append(b)
        while q and lost:
            b = q.popleft()
            hit = next((n for n in nb(b) if n in lost), None)
            if hit is not None:
                p = b
                while p is not None and p not in cleared:
                    cleared.add(p)
                    p = par[p]
                comp = set(C.tile_reach(lost, hit, (), edges))
                lost -= comp
                reached |= comp
                for t in comp:
                    for n in nb(t):
                        if n in allowed and n not in par:
                            par[n] = None
                            q.append(n)
            for n in nb(b):
                if n in allowed and n not in par:
                    par[n] = b
                    q.append(n)
    for k in cleared:
        tiles[k]['items'] = [it for it in tiles[k]['items'] if it[0] not in block_ids]
    walk |= cleared
    cleared -= pockets
    return (blocked | pockets) - walk, cleared


def open_cleared(surf, tiles, walk, cleared, dropped, block_ids):
    """O1216 (owner 2026-12-28, "falhas em bordas, pontos pretos dentro do mapa"): reopen_blocked took the gravel edge off
    a tile and left the mountain beside it: its edge is what draws the mountain, so the mountain ended in a straight cut
    and showed a black square. The rock beside a cleared tile (a ground whose edge blocks: the mountain, a cave's rock)
    becomes the floor of that tile, and the edge is laid round it, one tile further off -> the tiles that changed ground"""
    turned = set()
    for q in sorted(cleared):
        g, f = tiles[q]['ground'], surf.family(q)
        if f is None or not surf.walkable.get(f, True):
            continue
        for dx, dy in C.D8:
            n = (q[0] + dx, q[1] + dy, q[2])
            h = surf.family(n)
            if h is None or n in walk or surf.walkable.get(h, True):
                continue
            if not set((surf.edge(f, h) or {}).values()) & block_ids:
                continue
            tiles[n]['ground'] = g
            tiles[n]['items'] = []
            if tiles[q].get('beach'):
                tiles[n]['beach'] = tiles[q]['beach']
            turned.add(n)
    if not turned:
        return turned
    ps = WCN.mountain_edge(surf)
    for k in sorted(redo_round(tiles, turned)):
        was = list(tiles[k]['items'])
        surf.lay(k)
        lack = sorted(WCN.mountain_want(tiles, k, ps) - {i for i, _a in tiles[k]['items']})
        tiles[k]['items'] = [(i, {}) for i in lack] + tiles[k]['items']
        if k in walk and any(i in block_ids for i, _a in tiles[k]['items']):
            old = {i for i, _a in was}      # a way stays a way: no blocking piece it did not carry
            tiles[k]['items'] = [it for it in tiles[k]['items'] if it[0] not in block_ids or it[0] in old]
    # a tile that lost its edge, or the rock's place with none, is floor again where a way touches it
    todo = [k for k in sorted(redo_round(tiles, turned)) if (k in turned or k in dropped) and k not in walk
            and not any(i in block_ids for i, _a in tiles[k]['items'])]
    more = True
    while more:
        more = False
        for k in list(todo):
            if any((k[0] + dx, k[1] + dy, k[2]) in walk for dx, dy in C.D8):
                walk.add(k)
                todo.remove(k)
                more = True
    return turned


def mend_world(surf, tiles, walk, owner, conts, grids, floors, skip):
    """O974: the last pass before the QA, after the copies: seal, unify and lay again, then lay every tile whose edge
    pieces are missing -> (sealed, painted, laid)"""
    sealed = seal_world(tiles, walk, owner, conts, grids, floors)
    painted = unify_floors(surf, tiles, walk, floors, skip) | earth_seams(surf, tiles, walk, floors, skip)
    for k in sorted(redo_round(tiles, sealed | painted)):
        surf.lay(k)
    laid = 0
    todo = None
    for _round in range(2):
        # lay changes the items of the tile it lays and nothing else, and a tile's `no_piece` reads its own items only
        # (the grounds round it): after the first round only the tiles it laid can change
        f = world_faults(tiles, walk, surf, floors, skip, keep=1 << 30, edges_only=True, only=todo)
        todo = [tuple(p) for p in f['no_piece'][1]]
        if not todo:
            break
        for k in todo:
            surf.lay(k)
        laid += len(todo)
    # O976: the sand shore of the O739 rule on every water tile that meets land, the sea's coast too; the mountain's
    # square drawn where a frame or a wall stood south-east of it
    # O980: the coast mended (no square notch, no long straight run, no band against the black) and laid again
    cfg = WG.audit_cfg(surf.client_pair)
    deep = ((cfg.get('water') or {}).get('families', {}).get('water_deep', {}).get('grounds') or [[None]])[0][0]
    # O1063: the sea ends 4-9 tiles off the coast, inside the client's view: the black beyond it is filled before the
    # mend (the coast where the new sea meets the rock is mended with the rest), and again after it (a new beach tile
    # of the mend sees a little further)
    viewed, surf.coast_mended = set(), set()
    for _round in range(4):
        more = fill_view_black(surf, tiles, walk, owner, conts, grids, seen_floors(walk, floors), deep, prior=viewed)
        if _round and not more:
            break
        viewed |= more
        mended = WCN.coast_mend(tiles, walk, floors, deep, keep=surf.road) if deep else set()
        surf.coast_mended |= mended
        for k in sorted(redo_round(tiles, mended | more)):
            surf.lay(k)
    patched = seal_land_black(surf, tiles, owner, conts, grids, deep) | viewed
    patched |= fill_view_black(surf, tiles, walk, owner, conts, grids, seen_floors(walk, floors), deep, prior=viewed)
    for k in sorted(redo_round(tiles, patched)):
        surf.lay(k)
    surf.shored = WCN.lay_shores(tiles, floors, cfg)
    surf.covered = WCN.cover_mountain(surf, tiles, floors)
    return sealed | patched, painted, laid


def seal_land_black(surf, tiles, owner, conts, grids, deep):
    """O1030: the coast mend can leave a notch of the black beside the land (a small test world with wider cities
    showed two beside a mountain tile): a tile with nothing and no floor below showing, next to land of a continent
    floor inside its rectangle (the world_faults `land_black` rule), takes the sea of that floor (deep water on earth,
    the ridge on the others: lava in hell, the void in the sky) -> the new tiles"""
    rects = {}
    for ci, rec in enumerate(conts):
        rects.setdefault(rec['z'], []).append((rec['layout']['rect'],
                                               deep if rec.get('theme') == 'earth' else grids[ci].ridge_ground))

    def sea_at(k):
        return next((g for r, g in rects.get(k[2], ()) if r[0] <= k[0] <= r[2] and r[1] <= k[1] <= r[3]), None)
    sea_fams = {'lava'} | {f for f in surf.families if 'void' in f}
    cfg = WG.audit_cfg(surf.client_pair)
    _shore, _take, every = WCN.shore_sets(cfg)
    sea_fams |= {surf.fam.get(g) for g in every}

    def shows_below(q):
        return shows_through(tiles, q)
    new = set()
    for k in sorted(tiles):
        g = tiles[k].get('ground')
        if not g or surf.fam.get(g) in sea_fams:
            continue
        sg = sea_at(k)
        if not sg:
            continue
        for dx, dy in C.D8:
            q = (k[0] + dx, k[1] + dy, k[2])
            if q in tiles or q in new or shows_below(q):
                continue
            tiles[q] = dict(ground=sg, items=[], flags=0, sea=1)
            if k in owner:
                owner[q] = owner[k]
            new.add(q)
    return new


# O1063: how far round the player the client draws. O1216 (owner 2026-12-28, "pontos pretos pra preencher"): the engine
# sends 14 tiles across and 10 up and down (Map::maxClientViewportX / Y) and one row more on the far sides, and a wide
# game window shows them; the 8 x 6 of before is the smallest window. One tile more than that: a mountain square is drawn
# by the tile south-east of it, so the last row of a fill stays black
VIEW_X, VIEW_Y = 16, 12


def seen_floors(walk, floors):
    """the floors whose black is filled: the continents' own and, O1216 (owner 2026-12-28, "ainda há muitos titles pretos
    espalhados pelo mapa"), every floor under the ground a player walks: a cave's rock was nine tiles wide and a wide window
    showed the black past it"""
    return set(floors) | {z for z in {k[2] for k in walk} if z > 7}


def view_black(tiles, walk, floors, view=(VIEW_X, VIEW_Y)):
    """O1063: the black a player sees: every position of the given floors with no tile and no floor below showing
    through (shows_through), within `view`
    (across, up and down) of a walkable tile of its floor -> sorted [(x, y, z)]"""
    import numpy as np
    vx, vy = view
    def coords(ks, n):      # O1083: one array straight from the keys (lists of millions of tuples took 20 s a call)
        a = np.fromiter(itertools.chain.from_iterable(ks), dtype=np.int64, count=3 * n).reshape(n, 3)
        return {int(z): a[a[:, 2] == z] for z in np.unique(a[:, 2])}
    by_z = coords(tiles, len(tiles))
    on = [k for k in walk if k[2] in floors and k in tiles]
    walk_z = coords(on, len(on))
    out = []
    for z in sorted(walk_z):
        w = walk_z[z]
        x0, y0 = int(w[:, 0].min()) - vx, int(w[:, 1].min()) - vy
        x1, y1 = int(w[:, 0].max()) + vx, int(w[:, 1].max()) + vy
        H, W = y1 - y0 + 1, x1 - x0 + 1
        occ = np.zeros((H, W), dtype=bool)
        for z2 in range(z, last_seen(z) + 1):
            if z2 not in by_z:
                continue
            a = by_z[z2]
            xs, ys = a[:, 0] + z2 - z, a[:, 1] + z2 - z
            m = (xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1)
            occ[ys[m] - y0, xs[m] - x0] = True
        # the view of every walkable tile: a box sum of the walkable cells (an integral image)
        wm = np.zeros((H + 1, W + 1), dtype=np.int32)
        np.add.at(wm, (w[:, 1] - y0 + 1, w[:, 0] - x0 + 1), 1)
        ii = wm.cumsum(0).cumsum(1)
        r = np.arange(H)
        c = np.arange(W)
        ra, rb = np.clip(r - vy, 0, H), np.clip(r + vy + 1, 0, H)
        ca, cb = np.clip(c - vx, 0, W), np.clip(c + vx + 1, 0, W)
        seen = (ii[rb][:, cb] - ii[ra][:, cb] - ii[rb][:, ca] + ii[ra][:, ca]) > 0
        for rr, cc in zip(*np.nonzero(seen & ~occ)):
            out.append((int(cc) + x0, int(rr) + y0, z))
    return sorted(out)


def fill_view_black(surf, tiles, walk, owner, conts, grids, floors, deep, prior=()):
    """O1063: the owner's crop of Campos de Varn (2026-12-21): the sea of a continent is 4-9 tiles wide (world_continent
    SEA), so from the coast the player saw the black past it, in steps where the region box cut it. Every position of
    view_black takes the ground of the nearest tile, by a walk out from the tiles round it (the sea first at a tie):
    the sea goes on as deep water (its `sea` mark too), lava and the void as themselves, anything else (the land, a
    ridge, a frame) as the rock of that floor (seal_world's rule: the continent's ridge, the planner's rock off it).
    Then the line where the two walks met is smoothed over the new tiles and `prior` (the tiles an earlier round
    filled) -> the tiles laid"""
    black = view_black(tiles, walk, floors)
    if not black:
        return set()
    cfg = WG.audit_cfg(surf.client_pair)
    _shore, _take, water = WCN.shore_sets(cfg)
    flat = {'lava'} | {f for f in surf.families if 'void' in f}
    rects = [(rec['layout']['rect'], rec['z'], grids[ci].ridge_ground) for ci, rec in enumerate(conts)]

    def rock_at(k):
        # the ridge of the nearest continent of the floor (a copy's block lies off its continent's rectangle; two
        # continents may share a floor: the hell's lava is no rock of the earth)
        best = None
        for (x1, y1, x2, y2), z, g in rects:
            if z != k[2] or not g:
                continue
            d = max(x1 - k[0], k[0] - x2, 0) + max(y1 - k[1], k[1] - y2, 0)
            if best is None or d < best[0]:
                best = (d, g)
        return best[1] if best else ROCK_FILL

    def fill_of(s):
        t = tiles[s]
        g = t.get('ground')
        if g in water:
            return 0, (deep or g), bool(t.get('sea'))
        if surf.fam.get(g) in flat:
            return 0, g, False
        return 1, None, False
    todo = set(black)
    got = {}
    was = {}
    for k in prior:
        if k in tiles and tiles[k].get('ground') and k not in walk:
            rank, _g, _sea = fill_of(k)
            got[k] = (tiles[k]['ground'], bool(tiles[k].get('sea')), None, rank)
            was[k] = got[k][:3] + (0 if got[k][0] in water else 1,)
    front = []
    for k in black:
        best = None
        for dx, dy in C.D8:
            s = (k[0] + dx, k[1] + dy, k[2])
            if s in tiles and tiles[s].get('ground'):
                rank, g, sea = fill_of(s)
                cand = (rank, s, g if g else rock_at(k), sea)
                if best is None or cand[:2] < best[:2]:
                    best = cand
        if best:
            front.append((best[0], k, best[2], best[3], best[1]))
    while front:
        front.sort()
        nxt = {}
        for rank, k, g, sea, src in front:
            if k in got:
                continue
            got[k] = (g, sea, src, rank)
            for dx, dy in C.D8:
                q = (k[0] + dx, k[1] + dy, k[2])
                if q in todo and q not in got:
                    cand = (rank, q, g if rank == 0 else rock_at(q), sea, src)
                    if q not in nxt or cand[0] < nxt[q][0]:
                        nxt[q] = cand
        front = list(nxt.values())
    # O1083: a black position with only see-through ones round it (a floor below shows there) has no tile to walk out
    # from: the nearest tile in the player's view gives it its ground
    for k in black:
        if k in got:
            continue
        for r in range(2, VIEW_X + VIEW_Y):
            near = [(k[0] + dx, k[1] + dy, k[2]) for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                    if max(abs(dx), abs(dy)) == r]
            near = [(fill_of(q), q) for q in near if q in tiles and tiles[q].get('ground')]
            if near:
                (rank, g, sea), src = min(near, key=lambda n_: (n_[0][0], n_[1]))
                got[k] = (g if g else rock_at(k), sea, src, rank)
                break
    # the line where the sea's walk met the rock's: a new tile with 3 or 4 sides (or 5 of its 8 round it) of the other
    # kind (water or not, as world_faults `coast_notch` reads it) takes it, until none is left: no thin line of rock in
    # the sea, no notch
    D4_ = ((0, -1), (1, 0), (0, 1), (-1, 0))
    for k, (g, sea, src, _rank) in list(got.items()):
        got[k] = (g, sea, src, 0 if g in water else 1)

    def kind(q):
        if q in got:
            return got[q][3]
        t = tiles.get(q)
        return None if t is None or not t.get('ground') else (0 if t['ground'] in water else 1)

    def ground_of(q):
        return got[q][:2] if q in got else (tiles[q]['ground'], bool(tiles[q].get('sea')))
    for _round in range(12):
        flip = []
        for k in sorted(got):
            mine = got[k][3]
            n4 = sum(1 for dx, dy in D4_ if kind((k[0] + dx, k[1] + dy, k[2])) == 1 - mine)
            n8 = sum(1 for dx, dy in C.D8 if kind((k[0] + dx, k[1] + dy, k[2])) == 1 - mine)
            if n4 >= 3 or n8 >= 5:
                flip.append(k)
        if not flip:
            break
        for k in flip:
            src, want = got[k][2], 1 - got[k][3]
            q = next(q for q in ((k[0] + dx, k[1] + dy, k[2]) for dx, dy in D4_ + C.D8) if kind(q) == want)
            gq, seaq = ground_of(q)
            if want == 0:
                got[k] = (gq, seaq, src, 0)
            else:
                got[k] = (gq if surf.fam.get(gq) in flat else rock_at(k), False, src, 1)
    new = set()
    for k in sorted(got):
        if was.get(k) == got[k]:
            continue
        g, sea, src, _rank = got[k]
        tiles[k] = dict(ground=g, items=[], flags=0)
        if sea:
            tiles[k]['sea'] = 1
        if src in owner:
            owner[k] = owner[src]
        new.add(k)
    return new


def world_faults(tiles, walk, surf, floors, skip=(), keep=8, rects=None, edges_only=False, only=None, view=False):
    """O974: the map faults of a campaign world that CI fails on, counted on the given floors: a tile with no ground,
    a walkable floor next to no tile (cut off against the black), two walkable families that meet with no edge either
    way (buildings left out: a house floor meets the street at its door), a contact whose edge pieces the tile does
    not carry, a pillar piece drawn as a flight of stairs, a ground id used as an item.
    O976: a water tile that meets land without its shore pieces (`no_shore`); with `rects` [((x1, y1, x2, y2), z)] of
    the continents, any tile of the land, ridge or hill (not the sea: water, lava, the void) inside them next to no
    tile with no floor below showing (`land_black`: the land ends in the black, not in its sea); a walkable floor next
    to the sea (lava, the void, a coast of another family) with an edge rule whose pieces it does not carry
    (`no_piece`, the sea is not walkable); a decoration item drawn in two layers of which the client draws only the
    first (`cut_decor`: the gargoyle statues of WCN.LAYERED_SWAP showed without their heads, the owner's crop); a
    mountain tile whose south-east neighbour draws nothing of it (`mountain_cut`: the mountain ground draws one tile up
    and left, a black row above the walls of a dungeon under its hill).
    O980: a tile east, south or south-east of the mountain without the edge pieces the border rule gives it
    (`mountain_gap`: the small black triangles where a dungeon wall's corner met the gravel); the coast of the sea
    (coast_faults: `coast_notch`, `coast_run`, `coast_thin`)
    O1063: with `view`, a position with no tile and no floor below showing in a player's view of a walkable tile
    (`view_black`, view_black: the black past the sea the owner's crop of Campos de Varn showed)
    edges_only (O1030, the last pass's rounds that only ask for `no_piece`): the walkable edge checks alone
    (`void_edge`, `unbordered`, `no_piece`); the rest stays at 0, and the pass runs in a fraction of the time
    only (with edges_only): those tiles alone are looked at (the tiles the round before laid again)
    -> {kind: [count, [up to keep positions]]}"""
    out = {k: [0, []] for k in FAULTS}
    shore, _take, every = WCN.shore_sets(WG.audit_cfg(surf.client_pair))
    shore_ids = WCN.shore_ids_all(WG.audit_cfg(surf.client_pair)) if shore else set()
    m_pieces = WCN.mountain_edge(surf)
    coast_grounds = {d['ground'] for d in WG.coast_art().values()}
    road_grounds = {tiles[k]['ground'] for k in surf.road if k in tiles}
    take = _take
    m_edge = set(WCN.mountain_edge(surf).values())
    sea_fams = {'lava'} | {f for f in surf.families if 'void' in f} | {surf.fam.get(g) for g in every}
    rect_z = {}
    for (x1, y1, x2, y2), z in (rects or ()):
        rect_z.setdefault(z, []).append((x1, y1, x2, y2))

    def in_rect(k):
        return any(r[0] <= k[0] <= r[2] and r[1] <= k[1] <= r[3] for r in rect_z.get(k[2], ()))

    def shows_below(q):
        return shows_through(tiles, q)

    def add(kind, k):
        row = out[kind]
        row[0] += 1
        if len(row[1]) < keep:
            row[1].append(list(k))
    grounds = set(surf.fam)
    layered = set(WCN.LAYERED_SWAP)
    fam_get, stiles_get, walkable_get = surf.fam.get, surf.tiles.get, surf.walkable.get
    BAD, UNSET = object(), object()
    # (f, h) -> the piece ids an f tile carries one of next to an h tile (None: no rule; BAD: no edge either way)
    sea_need, land_need = {}, {}

    def piece_ids(ps):
        return frozenset(ps.values()) if ps else None
    # edges_only asks nothing of a tile off the walk that has its ground
    if edges_only:
        pool = tiles.items() if only is None else ((k, tiles[k]) for k in set(only) if k in tiles)
        order = sorted(k for k, t in pool if k[2] in floors and (k in walk or not t.get('ground')))
    else:
        order = sorted(tiles)
    for k in order:
        if k[2] not in floors:
            continue
        t = tiles[k]
        g = t.get('ground')
        if not g:
            add('no_ground', k)
            continue
        ids = {i for i, _a in t['items']}
        if edges_only:
            if k not in walk:
                continue
        elif ids & WCN.STAIR_LIKE:
            add('stair_like', k)
        if not edges_only and any(i in grounds and i != g for i in ids):
            add('ground_item', k)
        if not edges_only and g in take and shore_ids:
            want = WCN.shore_want(tiles, k, every, WCN.shore_set_of(tiles, k, shore))
            if set(want) - ids:
                add('no_shore', k)
        if not edges_only and rect_z and surf.fam.get(g) not in sea_fams and k[2] in rect_z and in_rect(k):
            if any((k[0] + dx, k[1] + dy, k[2]) not in tiles and not shows_below((k[0] + dx, k[1] + dy, k[2]))
                   for dx, dy in C.D8):
                add('land_black', k)
        if not edges_only and ids & layered:
            add('cut_decor', k)
        if not edges_only and g == WCN.MOUNTAIN and WCN.mountain_cut(tiles, k, m_edge) and (k[0] + 1, k[1] + 1, k[2]) in tiles:
            add('mountain_cut', k)
        if not edges_only and m_pieces and WCN.mountain_want(tiles, k, m_pieces) - ids:
            add('mountain_gap', k)
        if k not in walk:
            continue
        x, y, z = k
        nbs = ((x, y - 1, z), (x + 1, y - 1, z), (x + 1, y, z), (x + 1, y + 1, z), (x, y + 1, z), (x - 1, y + 1, z),
               (x - 1, y, z), (x - 1, y - 1, z))    # C.D8
        for q in nbs:
            # O1110: the top of a stair at a hill's edge has no floor beside it, the floor below shows there
            if q not in tiles and not (g == STAIR_TOP and shows_below(q)):
                add('void_edge', k)
                break
        f = fam_get(g)
        if f is None or not walkable_get(f, True) or k in skip:
            continue
        bad = missing = False
        for q in nbs:
            if q in skip:
                continue
            tq = stiles_get(q)
            h = fam_get(tq['ground']) if tq else None     # surf.family(q)
            if q not in walk:
                # O976: the sea (lava, the void) is not walkable; a floor meeting it carries its edge where one exists
                ps = sea_need.get((f, h), UNSET)
                if ps is UNSET:
                    ps = sea_need[(f, h)] = piece_ids(surf.edge(f, h)) \
                        if h in sea_fams and h != f and h not in surf.water_fams else None
                if ps and not ids & ps:
                    missing = True
                continue
            if h is None or h == f or not walkable_get(h, True):
                continue
            ps = land_need.get((f, h), UNSET)
            if ps is UNSET:
                ps = land_need[(f, h)] = piece_ids(surf.edge(f, h)) if surf.bordered(f, h) else BAD
            if ps is BAD:
                bad = True      # unbordered, whatever else the tile misses
                break
            if ps and not ids & ps:
                missing = True
        if bad:
            add('unbordered', k)
        elif missing:
            add('no_piece', k)
    if not edges_only:
        coast_faults(tiles, floors, every, coast_grounds | road_grounds, surf, add)
    if not edges_only and view:
        for k in view_black(tiles, walk, seen_floors(walk, floors)):
            add('view_black', k)
    return out


def coast_faults(tiles, floors, water, fine, surf, add):
    """O980: the coast of the sea (water tiles marked `sea` by world_continent.lay_land) against the owner's coast
    rule: `coast_notch` a sea tile with 3 or 4 sides on land, or a land tile with 3 or 4 sides on the sea (a square
    notch or spike); `coast_run` a straight run of coast longer than WCN.COAST_RUN tiles (counted once, at its first
    tile); `coast_thin` a walkable tile beside the sea, or the tile behind it, whose ground is not a coast band (or a
    road): the band narrower than 2. fine: the ground ids a coast band may hold"""
    sea = {k for k, t in tiles.items() if k[2] in floors and t.get('sea') and t.get('ground') in water}
    if not sea:
        return

    def solid(q):
        t = tiles.get(q)
        return t is not None and bool(t.get('ground')) and t['ground'] not in water

    def soft_floor(q):
        t = tiles.get(q)
        if t is None or not t.get('ground') or t['ground'] in water or t['ground'] in fine:
            return False
        f = surf.fam.get(t['ground'])
        return f is not None and surf.walkable.get(f, True) and q in surf.walk
    D4_ = ((0, -1), (1, 0), (0, 1), (-1, 0))
    landside = set()
    for k in sorted(sea):
        sides = [(dx, dy) for dx, dy in D4_ if solid((k[0] + dx, k[1] + dy, k[2]))]
        if len(sides) >= 3:
            add('coast_notch', k)
        for dx, dy in sides:
            q = (k[0] + dx, k[1] + dy, k[2])
            landside.add(q)
            if soft_floor(q) or (tiles[q]['ground'] in fine and soft_floor((q[0] + dx, q[1] + dy, q[2]))):
                add('coast_thin', q)
    for q in sorted(landside):
        if sum(1 for dx, dy in D4_ if (q[0] + dx, q[1] + dy, q[2]) in sea) >= 3:
            add('coast_notch', q)
    for dx, dy in D4_:
        along = (1, 0) if dy else (0, 1)
        for k in sorted(sea):
            if not solid((k[0] + dx, k[1] + dy, k[2])):
                continue
            prev = (k[0] - along[0], k[1] - along[1], k[2])
            if prev in sea and solid((prev[0] + dx, prev[1] + dy, prev[2])):
                continue
            n, q = 0, k
            while q in sea and solid((q[0] + dx, q[1] + dy, q[2])):
                n += 1
                q = (q[0] + along[0], q[1] + along[1], q[2])
            if n > WCN.COAST_RUN:
                add('coast_run', k)


FAULTS = ('no_ground', 'void_edge', 'unbordered', 'no_piece', 'stair_like', 'ground_item', 'no_shore', 'land_black',
          'cut_decor', 'mountain_cut', 'mountain_gap', 'coast_notch', 'coast_run', 'coast_thin', 'view_black')


def tale_levels():
    """Match a visit or elite only to the minimum level of its own tale."""
    levels = dict(_config_rows('tales_config.lua', r'\{key = "([a-z0-9_]+)", slot = \d+, minLevel = (\d+)'))
    try:
        with open(os.path.join(_SCRIPTS, 'tales_config.lua'), encoding='utf-8') as f:
            rows = re.findall(r'place\("(tale\.([a-z0-9_]+)\.(?:visit|elite))"', f.read())
    except OSError:
        return []
    return [(name, levels[key]) for name, key in rows if key in levels]


def forge_hunts():
    """[(place name of the lord's spot, zone id)] of the hunts made in the Forge (forge_hunts_config.lua, O1086): each names its zone"""
    try:
        with open(os.path.join(_SCRIPTS, 'forge_hunts_config.lua'), encoding='utf-8') as f:
            rows = re.findall(r'\{key = "([a-z0-9_]+)", slot = \d+, zone = "([a-z0-9_]+)"', f.read())
    except OSError:
        return []
    return [('tale.%s.elite' % key, zone) for key, zone in rows]


# O1216 (owner 2026-12-28, "coisas atrás da árvore"): the Christmas tree is drawn 6 x 6 tiles, up and left of the tile
# its item lies on (one right and one below the middle the place names, xmas_event_config.lua): from the middle, the
# tiles TREE_COVER[0] .. TREE_COVER[1] both ways are behind it
TREE_COVER = (-4, 1)
TREE_REACH = 32     # tiles from the temple the tree may stand


def tree_cover(t):
    """the tiles the Christmas tree is drawn over when its place names t"""
    a, b = TREE_COVER
    return {(t[0] + dx, t[1] + dy, t[2]) for dx in range(a, b + 1) for dy in range(a, b + 1)}


def plaza_shown(cities, areas, npcs):
    """the tiles of the first city no big piece may hide: its NPCs, its waypoint seal, its portals, the buildings with
    their doors and the ways in"""
    if not cities:
        return set()
    c = cities[0]
    res = next(a['res'] for a in areas if a['id'] == c['area'])
    out = building_feet(res) | set(seal_tiles(c)) | {tuple(p['at']) for p in c.get('tp_portals') or ()}
    out |= {tuple(n['at']) for n in c.get('npcs') or ()} | {tuple(n['at']) for n in npcs if n.get('city') == c['id']}
    out |= {tuple(d) for r in res['buildings'] for d in list(r['door']) + list(r.get('outside') or ())}
    out |= craft_tiles(res) | {tuple(q) for r in res['buildings'] for q in r.get('yard') or ()}
    return out | {tuple(c[k]) for k in ('temple', 'landing') if c.get(k)}


def campaign_places(cities, zones, tiles, walk, keep=(), shown=()):
    """the rooms of the world places table (O969 "Rooms the world needs") the campaign gives, by place name: the
    Descent and raid portals, the Christmas tree and the Great Brazier (community_config.lua, O987) on the first city's
    plaza (a clear 3 x 3, never a tile of `keep`: the city objects and their roulette strips; the tree where it hides
    none of these, none of `shown` and no other place), the gathering grounds by
    their tier's character level and the rumour grounds by their level, each a point off the camp in the zone whose band
    holds the level (the nearest band else). The rest stay NEEDS rows (server/README.md "Campaign phase 2")"""
    used = []

    def plain(t):
        tile = tiles.get(t)
        return bool(t in walk and tile and WG.plain(tiles, t) and t not in keep)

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
        for name in ('brazier.main',):       # O1216: the Descent and raid portals stand in the portal court
            p = ring(tp, 24, lambda t: clear(t) and far(t, 4) and t not in shown)
            if p:
                out[name] = p
        hidden = set(keep) | set(shown) | set(used)
        for name in ('xmas.tree',):
            p = ring(tp, TREE_REACH, lambda t: clear(t) and far(t, 4) and not tree_cover(t) & hidden)
            if p:
                out[name] = p

    def zone_of(level):
        inside = [z for z in zones if z['level'][0] <= level <= z['level'][1]]
        if inside:
            return inside[0]
        return min(zones, key=lambda z: min(abs(z['level'][0] - level), abs(z['level'][1] - level))) if zones else None

    def point(level, z=None):
        z = z or zone_of(level)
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
    # Leave post-campaign elites out of low-level hunts. Add tale markers
    # last so gathering, rumours and city objects keep their existing spots.
    for name, level in tale_levels():
        zone = zone_of(level)
        if not zone or not zone['level'][0] <= level <= zone['level'][1]:
            continue
        p = point(level)
        if p:
            out[name] = {'pos': dict(zip('xyz', p)), 'campaignZone': zone['name']}
    for name, zid in forge_hunts():
        zone = next((z for z in zones if z['id'] == zid), None)
        p = point(None, zone) if zone else None
        if p:
            out[name] = {'pos': dict(zip('xyz', p)), 'campaignZone': zone['name']}
    return out


def post_ring(at, ring=POST_RING):
    """the tiles round an open post (chebyshev 1..ring), in a fixed order"""
    return [(at[0] + dx, at[1] + dy, at[2]) for dy in range(-ring, ring + 1) for dx in range(-ring, ring + 1) if dx or dy]


def open_post(cres, tiles, walk, used, house):
    """the spot of an OPEN_POSTS NPC: the tile in the yard of its house (add_posts) in line with the door, else the one
    nearest to it, whose POST_RING ring is walkable, empty and off every building -> the tile or None"""
    if not house or not house.get('yard'):
        return None
    foot = building_feet(cres)
    yard = [tuple(q) for q in house['yard']]
    dx, dy, _z = house['door'][0]
    want = (dx, dy + POST_RING + 1)
    for t in sorted(yard, key=lambda t: (abs(t[0] - want[0]) + abs(t[1] - want[1]), t[1], t[0])):
        if all(q in walk and WG.plain(tiles, q) and q not in foot for q in [t] + post_ring(t)) and \
                all(_cheb(t, u) >= NPC_GAP for u in used):
            return t
    return None


def place_city_npcs(spec, conts, by_id, tiles, walk, E):
    """the NPCs of the campaign cities -> the generated NPC records (files and spawn lines of the world, O860 roles
    temple / banker / shop; never a travel NPC: travel is the temples' portals). The plaza spots of our own NPCs go to
    crec['npcs']"""
    taken = set(C.npcs())
    used = set()
    out = []
    wild = wild_grounds(spec.get('client_pair'))
    slab = C.materials(client_pair=spec.get('client_pair'))['families']['flagstone']['grounds'][0]   # the stalls' floor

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
                look, colours = WG.npc_look(role, rec['theme'], {(n['look'], tuple(n['colours'])) for n in out})
                out.append(dict(role=role, name=name_for(base, crec['name']), cont=rec['id'], continent=crec['name'],
                                city=crec['id'], at=list(at), look=look, colours=colours,
                                job=job, greet=greet, farewell=bye, **data))

            def inside(r):
                return sorted((t for t in r['foot'] if t not in r['walls'] and t not in r['door']), key=lambda t: (t[1], t[0]))
            for r in cres['buildings']:
                if r['kind'] == 'temple':
                    add('temple', names['temple'], spot([r['npc']] + [t for t in inside(r) if t not in crec['temple_inner'][:2]]))
            si = 0
            for r in cres['buildings']:
                if r['kind'] == 'shop' and not r['id'].startswith(('stall_', 'post_')):
                    kind = 'general' if si % 2 == 0 else 'potions'
                    add('shop', shops[si % len(shops)], spot([r['npc']] + inside(r)), goods=WG.shop_goods(kind, lo), shop=kind)
                    si += 1
            for r in cres['buildings']:
                if r['kind'] == 'depot':
                    add('banker', names['banker'], spot([r['npc']] + inside(r)))
            # O1030: our own NPCs, each behind the counter of its stall in the market, its sign at the door
            stalls = {r['id']: r for r in cres['buildings'] if r['id'].startswith('stall_')}
            kind_of = {npc: kind for kind, npc in CITY_NPCS}
            crec['shops'] = []
            for row in city_shop_rows(city_levels(spec), crec['town'] - 1, crec['wandering_paths']):
                npc = row[0]
                if npc in OPEN_POSTS:
                    house = next((r for r in cres['buildings'] if r['id'] == post_id(npc)), None)
                    at = open_post(cres, tiles, walk, used, house)
                    if at is None:
                        E('%s: no open post before a house for the NPC %s' % (crec['area'], npc))
                        continue
                    used.add(at)
                    if tiles[at]['ground'] in wild:
                        # never on wild ground (O1030): a slab of the stalls' floor under her, a building tile for the
                        # floor faults (an indoor floor carries no edge)
                        tiles[at]['ground'] = slab
                        crec.setdefault('post_floor', []).append(list(at))
                    sign = stall_sign_tile(house) if house else None
                    if sign is None:
                        E('%s: the house of %s has no wall beside its door for the sign' % (crec['area'], npc))
                    else:
                        tiles[sign]['items'].append((row[3], {}))
                    shop = dict(npc=npc, trade=row[2], stall=None, post=True, house=post_id(npc), at=list(at),
                                talk=[list(t) for t in post_ring(at)], door=None, outside=None, sign=list(sign) if sign else None,
                                sign_id=row[3], text=sign_text(row), placer=row[6])
                else:
                    r = stalls.get(stall_id(npc))
                    at = tuple(r['npc']) if r and r.get('npc') else None
                    if at is None or at in used:
                        E('%s: no stall for the NPC %s' % (crec['area'], npc))
                        continue
                    used.add(at)
                    sign = stall_sign_tile(r)
                    if sign is None:
                        E('%s: the stall of %s has no wall beside its door for the sign' % (crec['area'], npc))
                    else:
                        tiles[sign]['items'].append((row[3], {}))
                    shop = dict(npc=npc, trade=row[2], stall=r['id'], at=list(at), talk=sorted(list(t) for t in r['reach']),
                                door=list(r['door'][0]), outside=list(r['outside'][0]), sign=list(sign) if sign else None,
                                sign_id=row[3], text=sign_text(row), placer=row[6])
                crec['shops'].append(shop)
                kind = 'wandering_paths' if npc == PATHWARDEN else kind_of.get(npc)
                if kind is None:
                    continue
                n = dict(kind=kind, npc=npc, name=npc, at=list(at))
                if kind == 'wandering_paths':
                    n.update(name='Guia das Sendas', system='Sendas Errantes')
                if kind == 'quest':
                    n['acts'] = list(crec['serves'])
                crec['npcs'].append(n)
    return out


# ================================================================================================= city objects (O987)
# The map objects the systems find on the map by item id or action id, laid in every campaign city (the base map had
# them; a generated world had none before O987: no roulette lever, crafting table, depot locker, mailbox or exercise
# dummy). Rows: (kind, where, [(item id, action id or 0)], count). `where`: "city" = every city, "main" = the first city
# (temple.main) only. Read by place_city_objects() and object_faults() (campaign_audit.py `objects`).
#   depot_locker  the depot's locker row: the stock lockers 1732-1735 the planner lays become the depot lockers
#                 2589-2592 (items.xml type "depot", same turn), each with the depot id of the city's town (the engine's
#                 depot chest and inbox: mail, the market, house moves; depot.lua moves an old depot into the stash)
#   mailbox       2593 (season_config.lua iso.mailboxIds), on the plaza by the depot door
#   crafting      the base crafting tables (1crafting_mod.lua categoryAIDs; place_marks_config.lua `find` forge): one
#                 table a category, the item the base map wore for it, together on the paved square north of the plaza
#                 (craft_rect, craft_spots; O1216)
#   dummy         plain exercise dummies 27750 (exercise_config.lua dummies.plain) on the plaza, a protection zone
#                 (exercise_training.lua trains only from one)
#   roulette      the five base roulettes (boss_roulette_config.lua and roulette_*_config.lua actionIds;
#                 place_marks_config.lua `find` roulette): the lever (the base map's item, its `left` state) with the
#                 action id, and its strip of tiles (the base script's roulettePositions, the same length) in the world
#                 places as roulette.<action id> = {lever = pos, strip = {pos, ...}} (patch_roulette.py makes the base
#                 scripts read it); one set, in the main city
LOCKER_TO_DEPOT = {1732: 2589, 1733: 2590, 1734: 2591, 1735: 2592}
MAILBOX = 2593
DUMMY = 27750
DUMMIES = 4
CRAFT_ITEMS = {38820: 26739, 38821: 26620, 38822: 26439, 38823: 29607, 38824: 29613, 38825: 29611, 38826: 29617}
CRAFT_PARTS = {29607: 29608, 29611: 29608, 29613: 29614}    # O1216: the left piece of a table drawn in two, 2 tiles west
ROULETTE_ITEMS = {18562: (9825, 14), 18563: (9825, 12), 18564: (9825, 12), 18565: (1945, 5), 18566: (1945, 5)}
TEMPLE_CLEAR = 5    # a roulette strip keeps this far from the temple tile (the runtime placers' offsets)
ROULETTE_TRIES = 120  # lever spots tried for the straightest strip
OBJECT_GAP = 2      # tiles between two placed objects (a walkable tile always between them)
COURT_MAX = (15, 9)  # the roulette court is no larger, either way round
ROULETTE_ROWS = 12  # O1216: rows of the first city's square north of its plaza for the roulettes, the tables below them
COURT_STEP = 2      # O1216: rows of the roulette court this far apart (a free row to walk between two strips)


def _find_aids(kind):
    """the action ids of place_marks_config.lua `find` for a kind (one source with gen_place_marks.py)"""
    try:
        text = open(os.path.join(_SCRIPTS, 'place_marks_config.lua'), encoding='utf-8').read()
    except OSError:
        return []
    m = re.search(r'^[ \t]*%s[ \t]*=[ \t]*\{([\d,\s]*)\}' % kind, text, re.M)
    return [int(x) for x in re.findall(r'\d+', m.group(1))] if m else []


def required_objects():
    """[(kind, where, [(item, aid)], count)]: what every city (or the main city) holds"""
    craft = [(CRAFT_ITEMS[a], a) for a in _find_aids('forge') if a in CRAFT_ITEMS]
    roul = [(ROULETTE_ITEMS[a][0], a) for a in _find_aids('roulette') if a in ROULETTE_ITEMS]
    return [('depot_locker', 'city', [(i, 0) for i in sorted(set(LOCKER_TO_DEPOT.values()))], 1),
            ('mailbox', 'city', [(MAILBOX, 0)], 1),
            ('crafting', 'city', craft, 1),
            ('dummy', 'city', [(DUMMY, 0)], DUMMIES),
            ('roulette', 'main', roul, 1)]


def building_feet(res):
    """the tiles of every building of an area, walls and all"""
    return {tuple(t) for r in res['buildings'] for t in r['foot']}


def craft_tiles(res):
    """the crafting area of a city with the tile round it"""
    return rect_tiles(res['craft'], 1) if res.get('craft') else set()


def craft_faults(city, res, tiles, client_pair, theme='earth'):
    """[message] of the crafting area (O1216): the tables in their rows on paved ground, nothing else on it but its lamps"""
    rect = res.get('craft')
    if not rect:
        return ['%s: no crafting area' % city['id']]
    aids = [a for _k, _w, pairs, _n in required_objects() if _k == 'crafting' for _i, a in pairs]
    spots, out = set(craft_spots(rect, len(aids))), []
    grounds, lamps = street_grounds(theme, client_pair)
    border = WCN.border_pieces_all(client_pair) | WG.surface_border_ids(client_pair)
    for t in sorted(rect_tiles(rect)):
        tile = tiles.get(t) or dict(ground=0, items=())
        if grounds and tile['ground'] not in grounds:
            out.append('%s: the crafting area is not paved at %s' % (city['id'], t))
        for i, a in tile['items']:
            if a.get('aid') in aids and t not in spots:
                out.append('%s: the crafting table %d at %s is out of its row' % (city['id'], a['aid'], t))
            elif i in CRAFT_PARTS.values():
                right = (tiles.get((t[0] + 2, t[1], t[2])) or {}).get('items') or ()
                if not any(CRAFT_PARTS.get(j) == i for j, _a in right):
                    out.append('%s: the piece %d at %s has no crafting table' % (city['id'], i, t))
            elif a.get('aid') not in aids and not (i in (lamps or ()) and t in craft_lamps(rect)) and i not in border:
                out.append('%s: item %d stands in the crafting area at %s' % (city['id'], i, t))
        if t in spots and not any(a.get('aid') in aids for _i, a in tile['items']):
            out.append('%s: the crafting area has no table at %s' % (city['id'], t))
        for i, _a in tile['items']:
            left = (tiles.get((t[0] - 2, t[1], t[2])) or {}).get('items') or ()
            if i in CRAFT_PARTS and not any(j == CRAFT_PARTS[i] for j, _b in left):
                out.append('%s: the crafting table %d at %s lacks its left piece %d' % (city['id'], i, t, CRAFT_PARTS[i]))
    return out


def court_layouts(rows):
    """O1216: the ways the roulettes stand together, best first: [{action id: (lever, [strip tile, ...])}] at 0, 0. Rows
    COURT_STEP apart, the levers in one line and every strip straight from its lever; the two short ones share a row when
    five rows do not fit; then the same turned (the levers side by side, the strips down)"""
    rows = sorted(rows, key=lambda r: (-r[1], r[0]))

    def lay(groups):
        out = {}
        for y, g in enumerate(groups):
            x = 0
            for aid, n in g:
                out[aid] = ((x, y * COURT_STEP), [(x + 1 + k, y * COURT_STEP) for k in range(n)])
                x += n + 2
        return out
    flat = [lay([[r] for r in rows])]
    if len(rows) > 2 and rows[-1][1] + rows[-2][1] + 2 <= rows[0][1]:
        flat.append(lay([[r] for r in rows[:-2]] + [rows[-2:]]))
    return flat + [{a: ((l[1], l[0]), [(q[1], q[0]) for q in st]) for a, (l, st) in f.items()} for f in flat]


def roulette_court(rows, pz, free, ground, anchor, keep=()):
    """O1216 (owner 2026-12-28, "roletas desorganizadas"): one court for all the roulettes, rows: [(action id, strip length)]
    -> {action id: (lever, strip)}, {} where no layout of court_layouts() fits. The whole rectangle and the tiles round the
    levers are free plaza tiles (`free`); of the spots of a layout the one on the most even floor (the fewest tiles of
    another ground than the court's commonest), then the nearest to `anchor`. No lever and no strip on a tile of `keep`"""
    z = pz[4]
    keep = {(t[0], t[1]) for t in keep}
    ok = {(x, y) for x in range(pz[0] + 1, pz[2]) for y in range(pz[1] + 1, pz[3]) if free((x, y, z))}
    for lay in court_layouts(rows):
        cells = {q for l, st in lay.values() for q in [l] + st}
        w, h = max(q[0] for q in cells) + 1, max(q[1] for q in cells) + 1
        best = None
        for y in range(pz[1] + 1, pz[3] - h + 1):
            for x in range(pz[0] + 1, pz[2] - w + 1):
                if (x, y) not in ok or not all((x + dx, y + dy) in ok for dy in range(h) for dx in range(w)):
                    continue
                if any((x + q[0], y + q[1]) in keep for q in cells):
                    continue
                count = {}
                for dy in range(h):
                    for dx in range(w):
                        g = ground((x + dx, y + dy, z))
                        count[g] = count.get(g, 0) + 1
                off = w * h - max(count.values())
                far = abs(2 * x + w - 1 - 2 * anchor[0]) + abs(2 * y + h - 1 - 2 * anchor[1])
                if best is None or (off, far, y, x) < best:
                    best = (off, far, y, x)
        if best:
            _off, _far, y, x = best
            return {a: ((x + l[0], y + l[1], z), [(x + q[0], y + q[1], z) for q in st]) for a, (l, st) in lay.items()}
    return {}


# O1216 (owner 2026-12-28, "coloque os tps somente na cidade principal. organizando e trocando o sprite de tp pra cada
# coisa"): the portals of the systems (cityportals_config.lua `court`: one look each) stand in the first city only, in two
# rows on the paved square north of its plaza, east of the middle where the street comes in. The ones that always stand
# are the near row; the far row holds those that open for a while (story areas, events).
COURT_ROWS = (('chronicle_cinderscar_breach', 'chronicle_ossuary_stair', 'worldboss', 'harvest', 'siege'),
              ('hideout', 'guildhall', 'memorial', 'descent', 'raid'))
COURT_GAP = (4, 5)      # tiles from portal to portal: along a row, from row to row (the art covers 3 x 3, up and left)


def portal_art(t):
    """the tiles a portal of the court is drawn over (3 x 3 art, its own tile the lower right one)"""
    return {(t[0] - dx, t[1] - dy, t[2]) for dx in range(3) for dy in range(3)}


def portal_court(room, free, open_):
    """{portal: tile} of COURT_ROWS in the east half of the room (x1, y1, x2, y2, z), {} where it does not fit: every tile
    of each portal and of the row before it (where a player steps from) is free, its art over `open_` tiles (the edge of
    the paving may lie under it); the block of rows stands in the
    middle of the room's height, against the middle of the east half"""
    x1, y1, x2, y2, z = room
    mid = (x1 + x2) // 2
    n = max(len(r) for r in COURT_ROWS)
    w, h = COURT_GAP[0] * (n - 1) + 3, COURT_GAP[1] * (len(COURT_ROWS) - 1) + 4
    best = None
    for x in range(mid + 1, x2 - w + 2):
        for y in range(y1, y2 - h + 2):
            out = {k: (x + 2 + i * COURT_GAP[0], y + 2 + j * COURT_GAP[1], z)
                   for j, r in enumerate(COURT_ROWS) for i, k in enumerate(r)}
            need = set(out.values()) | {(t[0] + dx, t[1] + 1, z) for t in out.values() for dx in (-1, 0)}
            if all(free(q) for q in need) and all(open_(q) for t in out.values() for q in portal_art(t)):
                far = (abs(2 * x + w - 1 - (mid + 1 + x2)), abs(2 * y + h - 1 - (y1 + y2)), y, x)
                if best is None or far < best[0]:
                    best = (far, out)
    return best[1] if best else {}


def court_tiles(places):
    """the tiles of the portal court of the world places, its art with them"""
    spots = (places.get('portal.court') or {}).get('spots') or {}
    return set().union(set(), *[portal_art((p['x'], p['y'], p['z'])) for p in spots.values()])


def place_city_objects(conts, by_id, tiles, walk, world_npcs, E, client_pair=None):
    """lay the objects of required_objects() in every city: the depot lockers in the depot, the rest on the plaza's
    free tiles (a protection zone; a blocking object only where its eight neighbours are walkable and free, OBJECT_GAP
    from another object, NPC_GAP from an NPC, a portal, the landing and a door, so no way is ever closed) -> (objects
    [{city, kind, item, aid, at}], places {name: value}). Deterministic: candidates in a fixed order"""
    objects, places = [], {}
    req = {k: (where, pairs, n) for k, where, pairs, n in required_objects()}
    first = True
    for rec in conts:
        for crec in rec['cities']:
            cres = by_id[crec['area']]['res']
            town = crec['town']
            for r in cres['buildings']:
                if r['kind'] != 'depot':
                    continue
                for t in sorted(r['foot']):
                    tile = tiles.get(t)
                    if not tile:
                        continue
                    new = []
                    for i, a in tile['items']:
                        if i in LOCKER_TO_DEPOT:
                            i, a = LOCKER_TO_DEPOT[i], dict(a, depot=town)
                            objects.append(dict(city=crec['id'], kind='depot_locker', item=i, aid=0, depot=town, at=list(t)))
                        new.append((i, a))
                    tile['items'] = new
            pz = cres['zrect']['plaza']
            z = pz[4]
            busy = [tuple(p['at']) for p in crec['tp_portals']] + [tuple(crec['landing']), tuple(crec['temple'])] \
                + [tuple(n['at']) for n in crec['npcs']] + [tuple(n['at']) for n in world_npcs if n.get('city') == crec['id']]
            doors = [tuple(d) for r in cres['buildings'] for d in list(r['door']) + list(r.get('outside') or ())]
            busy = [b for b in busy + seal_tiles(crec) if b[2] == z]
            indoors = building_feet(cres) | {tuple(q) for r in cres['buildings'] for q in r.get('yard') or ()}
            # O1216: the plaza's rectangle runs over the buildings round it
            placed = []

            def free_tile(t):
                tile = tiles.get(t)
                return bool(t in walk and tile and not tile['items'] and tile.get('flags', 0) & PC.FLAG_PZ and t not in indoors)

            def fits(t, gap=OBJECT_GAP):
                if not (pz[0] + 1 <= t[0] <= pz[2] - 1 and pz[1] + 1 <= t[1] <= pz[3] - 1):
                    return False
                if not free_tile(t) or not all((t[0] + dx, t[1] + dy, z) in walk for dx, dy in C.D8):
                    return False
                if any(max(abs(t[0] - b[0]), abs(t[1] - b[1])) < NPC_GAP for b in busy):
                    return False
                if any(max(abs(t[0] - d[0]), abs(t[1] - d[1])) < 2 for d in doors if d[2] == z):
                    return False
                return all(max(abs(t[0] - p[0]), abs(t[1] - p[1])) >= gap for p in placed)

            def on_strip(s):
                """a strip tile: free and walkable in the plaza, off the NPCs, doors and the other objects"""
                return (pz[0] + 1 <= s[0] <= pz[2] - 1 and pz[1] + 1 <= s[1] <= pz[3] - 1 and free_tile(s)
                        and max(abs(s[0] - tp_[0]), abs(s[1] - tp_[1])) >= TEMPLE_CLEAR
                        and all(max(abs(s[0] - b[0]), abs(s[1] - b[1])) >= 2 for b in busy + doors + placed))

            def strip_path(lever, n, budget=4000):
                """n strip tiles in a row of side by side tiles (straight where it can, turning round what stands in
                the way) starting next to the lever, or None"""
                seen = [0]

                def ok(q, path):
                    return q != lever and q not in path and on_strip(q)

                def walk_on(path, d):
                    if len(path) == n:
                        return list(path)
                    seen[0] += 1
                    if seen[0] > budget:
                        return None
                    h = path[-1]
                    for nd in (d, (d[1], d[0]), (-d[1], -d[0])):
                        q = (h[0] + nd[0], h[1] + nd[1], z)
                        if ok(q, path):
                            path.append(q)
                            r = walk_on(path, nd)
                            if r:
                                return r
                            path.pop()
                    return None
                for dx, dy in C.D8:
                    s0 = (lever[0] + dx, lever[1] + dy, z)
                    if not ok(s0, ()):
                        continue
                    for d in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                        seen[0] = 0
                        r = walk_on([s0], d)
                        if r:
                            return r
                return None
            _g, lamps = street_grounds(rec['theme'], client_pair)

            def cands(anchor):
                ts = [(x, y, z) for x in range(pz[0] + 1, pz[2]) for y in range(pz[1] + 1, pz[3])]
                ts.sort(key=lambda t: (max(abs(t[0] - anchor[0]), abs(t[1] - anchor[1])), t[1], t[0]))
                return ts

            def put(kind, item, aid, t, **extra):
                attrs = dict(aid=aid) if aid else {}
                tiles[t]['items'].append((item, attrs))
                walk.discard(t)
                placed.append(t)
                objects.append(dict(city=crec['id'], kind=kind, item=item, aid=aid, at=list(t), **extra))

            depot = next((r for r in cres['buildings'] if r['kind'] == 'depot'), None)
            corners = [(pz[0], pz[1]), (pz[2], pz[1]), (pz[0], pz[3]), (pz[2], pz[3])]
            # the dummies: a corner beside the plaza corner farthest from the temple
            tp_ = crec['temple']
            corner = max(corners, key=lambda c: (abs(c[0] - tp_[0]) + abs(c[1] - tp_[1]), c[1], c[0]))
            other = (pz[0] + pz[2] - corner[0], corner[1])
            anchor = (pz[0] + pz[2] - other[0], pz[1] + pz[3] - other[1], z)
            # the roulettes of the main city stand together (roulette_court): in the paved square north of the plaza, which has
            # no portal left where the city has no quarter (its middle, the landing, stays free); else on the plaza
            court = {}
            room = cres['zrect']['tproom']
            mid = (room[0] + room[2]) // 2
            # the crafting tables: the middle of the square, in the first city its south-west quarter
            tables = req['crafting'][1]
            cres['craft'] = area = craft_rect((room[0], room[1] + ROULETTE_ROWS, mid, room[3], z) if first else room)
            spots = craft_spots(area, len(tables)) if area else []
            if not spots or not all(free_tile(q) for t in spots for q in (t, (t[0] - 2, t[1], z))):
                E('%s: no room for the crafting area on the square north of the plaza' % crec['area'])
            else:
                for (item, aid), t in zip(tables, spots):
                    put('crafting', item, aid, t)
                    if item in CRAFT_PARTS:
                        tiles[(t[0] - 2, t[1], z)]['items'].append((CRAFT_PARTS[item], {}))
                for t in craft_lamps(area):
                    if lamps and free_tile(t):
                        put('craft_lamp', lamps[0], 0, t)
            if first:
                rows = [(aid, ROULETTE_ITEMS[aid][1]) for _i, aid in req['roulette'][1]]
                west = (room[0], room[1], mid, room[1] + ROULETTE_ROWS - 1, z)      # the portal court: the east half
                court = roulette_court(rows, west, free_tile, lambda t: tiles[t]['ground'],
                                       ((room[0] + mid) / 2, room[1] + ROULETTE_ROWS / 2), keep=[crec['landing']])
                court = court or roulette_court(rows, pz, on_strip, lambda t: tiles[t]['ground'], anchor)
            for lever, strip in court.values():
                placed += [lever] + strip
            if first:
                taken_ = set(placed) | set(busy)
                spots = portal_court(room, lambda t: free_tile(t) and t not in taken_,
                                     lambda t: t in walk and t not in taken_ and t not in indoors)
                if not spots:
                    E('%s: no room for the portal court north of the plaza' % crec['area'])
                else:
                    places['portal.court'] = dict(spots={k: dict(zip('xyz', t)) for k, t in sorted(spots.items())})
                    for k in ('descent', 'raid'):
                        places['portal.%s.main' % k] = list(spots[k])
            # the mailbox by the depot door
            if depot and depot['door']:
                d = tuple(depot['door'][0])
                t = next((t for t in cands(d) if fits(t)), None)
                if t is None:
                    E('%s: no free plaza tile for the mailbox' % crec['area'])
                else:
                    put('mailbox', MAILBOX, 0, t)
            # the exercise dummies: the corner opposite the forge (in the protection zone)
            for k in range(DUMMIES):
                t = next((t for t in cands((other[0], other[1], z)) if fits(t)), None)
                if t is None:
                    E('%s: no free plaza tile for exercise dummy %d' % (crec['area'], k + 1))
                    break
                put('dummy', DUMMY, 0, t)
            # a roulette the court has no room for: a lever of its own and a strip beside it (walkable: the prizes roll on
            # it), OBJECT_GAP + 1 from the next, round the fourth corner of the plaza
            if first:
                for item, aid in req['roulette'][1]:
                    n = ROULETTE_ITEMS[aid][1]
                    if aid in court:
                        t, strip = court[aid]
                        put('roulette', item, aid, t, strip=[list(s) for s in strip])
                        places['roulette.%d' % aid] = dict(lever=dict(x=t[0], y=t[1], z=z),
                                                           strip=[dict(x=s[0], y=s[1], z=z) for s in strip])
                        continue
                    got = None
                    # the straightest strip of the first ROULETTE_TRIES levers that fit, then the nearest
                    tried = 0
                    for t in cands(anchor):
                        if tried >= ROULETTE_TRIES:
                            break
                        if fits(t, OBJECT_GAP + 1):
                            strip = strip_path(t, n)
                            if strip:
                                tried += 1
                                turns = sum(1 for k in range(1, n - 1) if (strip[k][0] - strip[k - 1][0], strip[k][1] - strip[k - 1][1])
                                            != (strip[k + 1][0] - strip[k][0], strip[k + 1][1] - strip[k][1]))
                                if got is None or turns < got[2]:
                                    got = (t, strip, turns)
                                if turns == 0:
                                    break
                    if not got:
                        E('%s: no free plaza line for the roulette %d (%d tiles)' % (crec['area'], aid, n))
                        continue
                    t, strip, _turns = got
                    put('roulette', item, aid, t, strip=[list(s) for s in strip])
                    placed.extend(strip)
                    places['roulette.%d' % aid] = dict(lever=dict(x=t[0], y=t[1], z=z),
                                                       strip=[dict(x=s[0], y=s[1], z=z) for s in strip])
            first = False
    return objects, places


def object_tiles(objects):
    """the tiles the city objects hold, their strips with them (no other spot of the world places goes there)"""
    out = set()
    for o in objects:
        out.add(tuple(o['at']))
        out.update(tuple(t) for t in o.get('strip') or ())
    return out


def court_faults(city, res, places, tiles, walk, objects=()):
    """[message] of the portal court (O1216): every portal of COURT_ROWS on a free walkable tile of the square north of the
    first city's plaza, none drawn over another, an object, a building, the seal or a portal of the city"""
    spots = (places.get('portal.court') or {}).get('spots') or {}
    out = ['%s: the portal court has no tile for %s' % (city['id'], k) for r in COURT_ROWS for k in r if k not in spots]
    x1, y1, x2, y2, z = res['zrect']['tproom']
    busy = building_feet(res) | set(objects) | set(seal_tiles(city)) | {tuple(p['at']) for p in city.get('tp_portals') or ()}
    art = {}
    for k, p in sorted(spots.items()):
        t = (p['x'], p['y'], p['z'])
        if not (x1 <= t[0] <= x2 and y1 <= t[1] <= y2 and t[2] == z):
            out.append('%s: the portal %s at %s stands off the square' % (city['id'], k, t))
        if t not in walk or not WG.plain(tiles, t):
            out.append('%s: the portal %s at %s has no free tile' % (city['id'], k, t))
        over = portal_art(t) & (busy | set(art))
        if over:
            out.append('%s: the portal %s at %s is drawn over %s' % (city['id'], k, t, sorted(over)[:3]))
        art.update({q: k for q in portal_art(t)})
    return out


def district_faults(city, walk):
    """[message] of the quarters of a city no walk from its middle reaches (O1216: no portal leads to them)"""
    want = {tuple(d['arrival']): d['id'] for d in city.get('districts') or ()}
    if not want:
        return []
    todo = [tuple(city['landing'])]
    seen = set(todo)
    while todo and want.keys() - seen:
        x, y, z = todo.pop()
        for dx, dy in C.D8:
            q = (x + dx, y + dy, z)
            if q in walk and q not in seen:
                seen.add(q)
                todo.append(q)
    return ['%s: no way on foot to the quarter %s' % (city['id'], i) for t, i in sorted(want.items()) if t not in seen]


def object_faults(world):
    """[message]: every object of required_objects() in every city it belongs to (in the city's area, the item with its
    action id, the count), each with a walkable tile beside it and none in a building; the roulettes' strips in the world
    places, straight, the roulettes together (O1216); the Christmas tree hiding no NPC, object, seal, portal or door"""
    out = []
    cam = world['campaign']
    tiles, walk = world['tiles'], world['walk']
    by_id = {a['id']: a for a in world['areas']}
    cities = cam.get('cities') or []
    places = cam.get('places') or {}
    for ci, c in enumerate(cities):
        res = by_id[c['area']]['res']
        out.extend(craft_faults(c, res, tiles, world.get('client_pair'), next(
            (k['theme'] for k in world.get('conts') or () if k['id'] == c.get('cont')), 'earth')))
        out.extend(district_faults(c, walk))
        own = set(res['tiles'])
        feet = building_feet(res)
        courts = []
        have = {}
        for t in own:
            tile = tiles.get(t)
            for i, a in (tile or {}).get('items') or ():
                have.setdefault((i, a.get('aid') or 0), []).append((t, a))
        for kind, where, pairs, n in required_objects():
            if where == 'main' and ci:
                continue
            if kind == 'depot_locker':
                got = [(t, a) for (i, _x), v in have.items() if i in LOCKER_TO_DEPOT.values() for t, a in v]
                if not got:
                    out.append('%s: no depot locker' % c['id'])
                elif any(a.get('depot') != c['town'] for _t, a in got):
                    out.append('%s: a depot locker without the depot id %d' % (c['id'], c['town']))
                continue
            for item, aid in pairs:
                got = [t for t, _a in have.get((item, aid), ())]
                if len(got) < n:
                    out.append('%s: %s %d%s: %d of %d' % (c['id'], kind, item, ' (action id %d)' % aid if aid else '',
                                                          len(got), n))
                for t in got:
                    if not any((t[0] + dx, t[1] + dy, t[2]) in walk for dx, dy in C.D8):
                        out.append('%s: %s %d at %s has no walkable tile beside it' % (c['id'], kind, item, t))
                    if t in feet:
                        out.append('%s: %s %d at %s stands in a building' % (c['id'], kind, item, t))
                if kind == 'roulette':
                    p = places.get('roulette.%d' % aid)
                    lever = p.get('lever') if isinstance(p, dict) else None
                    if not lever or len(p.get('strip') or ()) != ROULETTE_ITEMS[aid][1] or \
                            (lever['x'], lever['y'], lever['z']) not in got:
                        out.append('%s: the roulette %d has no lever and strip in the world places' % (c['id'], aid))
                        continue
                    strip = [(q['x'], q['y'], q['z']) for q in p['strip']]
                    if feet & set(strip):
                        out.append('%s: the strip of the roulette %d runs into a building' % (c['id'], aid))
                    if len({q[0] for q in strip}) > 1 and len({q[1] for q in strip}) > 1:
                        out.append('%s: the strip of the roulette %d is no straight line' % (c['id'], aid))
                    courts.append((lever['x'], lever['y'], strip))
        # O1216: the roulettes stand together, their strips side by side
        if courts:
            xs = [q[0] for _x, _y, st in courts for q in st] + [x for x, _y, _s in courts]
            ys = [q[1] for _x, _y, st in courts for q in st] + [y for _x, y, _s in courts]
            size = sorted((max(xs) - min(xs) + 1, max(ys) - min(ys) + 1))
            if size[1] > COURT_MAX[0] or size[0] > COURT_MAX[1]:
                out.append('%s: the roulettes lie scattered over %d x %d tiles' % (c['id'], size[1], size[0]))
    if cities:
        out.extend(court_faults(cities[0], by_id[cities[0]['area']]['res'], places, tiles, walk, object_tiles(cam.get('objects') or ())))
    tree = places.get('xmas.tree')
    if tree and cities:
        behind = tree_cover(tree) & (plaza_shown(cities, world['areas'], world.get('npcs') or ())
                                     | object_tiles(cam.get('objects') or ())
                                     | {tuple(places[n]) for n in ('brazier.main',) if n in places} | court_tiles(places))
        if behind:
            out.append('%s: the Christmas tree at %s hides %s' % (cities[0]['id'], tuple(tree), sorted(behind)[:3]))
    return out


# O1030: the trade stalls of the campaign cities (shop_faults, campaign_audit.py `shops`). An NPC stands on the floor of a
# building that is not a house; one that stays outside is named here with the reason, and even then never on wild
# ground. Rows: npc name -> reason. Empty: every NPC of the campaign has its building.
OUTDOOR_NPCS = dict(OPEN_POSTS)
WILD_WORDS = ('grass', 'moss', 'bog', 'mud', 'stubble', 'meadow', 'loam', 'soil', 'earth', 'dirt', 'olive', 'thorn')
TALK_RANGE = 3      # an NPC hears a player this far (chebyshev tiles)


def wild_grounds(client_pair=None):
    """{ground id}: the grounds of the families named by WILD_WORDS (grass, bush and forest floors)"""
    fams = C.materials(client_pair=client_pair)['families']
    return {g for name, f in fams.items() if any(w in name for w in WILD_WORDS) for g in f['grounds']}


def _cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1])) if a[2] == b[2] else 99


def market_decor(client_pair):
    """the decoration ids a market square may not hold (O1030): the planner's decoration kits, less walls and border
    pieces"""
    import area_plan_decor as D
    keep = set(WCN.WALL_IDS) | set(WG.SPECIAL)
    for piece in WG.audit_cfg(client_pair)['pieces'].values():
        keep.update(v for v in piece.values() if isinstance(v, int))
    return set(D.all_ids()) - keep


POST_OPEN = 20      # walkable, free talk tiles an open post keeps round it at least (of the 24 of its ring)


def post_faults(cid, sh, tiles, walk, reach, floor_of):
    """[message]: an OPEN_POSTS NPC stands outside every building, POST_OPEN of its ring tiles free, walkable and reached
    on foot from the temple, its talk tiles in talk range: no 1-tile funnel to the quest giver"""
    out, at = [], tuple(sh['at'])
    if at in floor_of:
        out.append('%s: %s stands at %s inside a building, not on an open post' % (cid, sh['npc'], at))
    free = [q for q in post_ring(at) if q in walk and q in reach and WG.plain(tiles, q)]
    if len(free) < POST_OPEN:
        out.append('%s: the post of %s at %s has %d free tiles round it (at least %d): a funnel' % (
            cid, sh['npc'], at, len(free), POST_OPEN))
    if any(_cheb(at, tuple(t)) > TALK_RANGE for t in sh['talk']) or not sh['talk']:
        out.append('%s: the talk tiles of %s are out of talk range' % (cid, sh['npc']))
    return out


def shop_faults(world):
    """[message]: every stall of campaign.shops holds its keeper inside (a building of the city that is not a house), a
    counter tile between the keeper and each talk tile, the talk tiles in talk range and reached on foot from the
    temple, the sign item beside the door with its pt-BR and English text; every NPC of a city stands on a building
    floor or in OUTDOOR_NPCS, never on wild ground"""
    out = []
    cam = world['campaign']
    tiles, walk = world['tiles'], world['walk']
    by_id = {a['id']: a for a in world['areas']}
    wild = wild_grounds(world.get('client_pair'))
    decor = market_decor(world.get('client_pair'))
    for c in cam.get('cities') or []:
        res = by_id[c['area']]['res']
        blds = [r for r in res['buildings'] if r['kind'] != 'house' and not r.get('open')]
        floor_of = {}
        for r in blds:
            for t in r['interior']:
                floor_of[tuple(t)] = r
        temple = tuple(c['temple'])
        own = set(res['tiles'])
        reach = C.tile_reach({t for t in walk if t in own}, temple)
        stalls = {r['id']: r for r in res['buildings'] if r['id'].startswith('stall_')}
        for sh in c.get('shops') or []:
            at, r = tuple(sh['at']), stalls.get(sh['stall'])
            if sh.get('post'):
                out.extend(post_faults(c['id'], sh, tiles, walk, reach, floor_of))
                continue
            if r is None:
                out.append('%s: %s has no stall %s' % (c['id'], sh['npc'], sh['stall']))
                continue
            if floor_of.get(at) is not r:
                out.append('%s: %s stands at %s, not inside its stall' % (c['id'], sh['npc'], at))
            counters = {tuple(f['at']) for f in r['features'] if f['what'].split()[0] == 'counter' and f['block']}
            talk = [tuple(t) for t in sh['talk']]
            if not talk:
                out.append('%s: %s has no talk tile' % (c['id'], sh['npc']))
            for t in talk:
                if _cheb(at, t) > TALK_RANGE:
                    out.append('%s: the talk tile %s of %s is out of talk range' % (c['id'], t, sh['npc']))
                if _cheb(at, t) < 2 or not any(_cheb(k, at) == 1 and _cheb(k, t) == 1 for k in counters):
                    out.append('%s: no counter between %s and the talk tile %s' % (c['id'], sh['npc'], t))
                if t not in reach:
                    out.append('%s: the talk tile %s of %s is not reached on foot from the temple' % (c['id'], t, sh['npc']))
            sign = tuple(sh['sign']) if sh.get('sign') else None
            door = tuple(sh['door'])
            text = (sh.get('text') or '').split('\n')
            if sign is None or _cheb(sign, door) != 1 or \
                    sh['sign_id'] not in [i for i, _a in (tiles.get(sign) or {}).get('items') or ()]:
                out.append('%s: the stall of %s has no sign beside its door' % (c['id'], sh['npc']))
            elif len(text) != 2 or not all(x.strip() for x in text):
                out.append('%s: the sign of %s has no pt-BR and English text' % (c['id'], sh['npc']))
        foot = set()
        for r in res['buildings']:
            foot.update(tuple(k) for k in r.get('foot') or ())
        for zid, zr in sorted(res['zrect'].items()):
            if zid != 'market' and not zid.startswith('market_'):
                continue
            left = [k for k in ((x, y, zr[4]) for x in range(zr[0], zr[2] + 1) for y in range(zr[1], zr[3] + 1))
                    if k not in foot and k in tiles and any(i in decor for i, _a in tiles[k]['items'])]
            if left:
                out.append('%s: the %s holds decoration outside its stalls at %d tiles, first %s'
                           % (c['id'], zid, len(left), left[0]))
        npcs = [(n['name'], tuple(n['at'])) for n in c.get('npcs') or []] + \
               [(n['name'], tuple(n['at'])) for n in world.get('npcs') or [] if n.get('city') == c['id']]
        for name, at in npcs:
            if at not in walk:
                out.append('%s: %s stands at %s on a tile no one can walk' % (c['id'], name, at))
            ground = (tiles.get(at) or {}).get('ground')
            if at not in floor_of and name not in OUTDOOR_NPCS:
                out.append('%s: %s stands at %s outside a building' % (c['id'], name, at))
            if ground in wild:
                out.append('%s: %s stands at %s on wild ground %s' % (c['id'], name, at, ground))
    return out


def city_level_of(cam, c):
    """a campaign city's level: the lowest zone level of the acts it serves"""
    acts = set(c.get('serves') or ())
    lv = [z['level'][0] for z in cam.get('zones') or () if z['act'] in acts]
    return min(lv) if lv else 1


def npc_level_faults(world, levels=None):
    """[message]: every NPC tools/npc_levels.lua reads from a quest, tale, faction or service config stands on the
    world (a stall of campaign.shops), in a city whose level is at most the NPC's start level (O1030)"""
    cam = world['campaign']
    levels = npc_levels() if levels is None else levels
    lv_of = {c['id']: city_level_of(cam, c) for c in cam.get('cities') or ()}
    order = sorted(set(lv_of.values()))       # O1194: an NPC the menu covers stands in a later city
    levels = {n: (max(s, order[min(MENU_NPCS[n][1], len(order) - 1)]) if order and n in MENU_NPCS else s, src)
              for n, (s, src) in levels.items()}
    where = {}
    for c in cam.get('cities') or ():
        for sh in c.get('shops') or ():
            where.setdefault(sh['npc'], []).append(c['id'])
    out = []
    for name, (start, src) in sorted(levels.items()):
        cities = where.get(name)
        if not cities:
            out.append('%s (%s, level %d) stands in no city of the world' % (name, src, start))
        elif min(lv_of[c] for c in cities) > start:
            out.append('%s (%s) starts at level %d, but its nearest city %s opens at level %d' % (
                name, src, start, min(cities, key=lambda c: lv_of[c]), min(lv_of[c] for c in cities)))
    return out

def tale_targets():
    """[(tale, level, zone, "hunt" / "boss" / "-", [monster])] of tools/tale_targets.lua (tales_campaign_config.lua, O1119)"""
    import subprocess
    server = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([C.lua_bin(), os.path.join('tools', 'tale_targets.lua')], cwd=server, check=True,
                         capture_output=True, text=True, encoding='utf-8').stdout
    rows = [line.split('\t') for line in out.splitlines()]
    return [(k, int(lv), zone, kind, [m for m in names.split('|') if m]) for k, lv, zone, kind, names in rows]


def tale_faults(world, targets=None):
    """[message]: the tales of the campaign (O1119) name what the world has: the row's zone, a hunt for every monster, one of
    them no more than a fifth above the tale's level, and the zone's own boss"""
    zones = world['campaign'].get('zones') or ()
    by_name = {z['name']: z for z in zones}
    low = {}
    for z in zones:
        for m in z.get('monsters') or ():
            low[m.lower()] = min(low.get(m.lower(), 1 << 30), z['level'][0])
    out = []
    for key, level, zone, kind, names in tale_targets() if targets is None else targets:
        if zone not in by_name:
            out.append('%s: no zone "%s" on the world' % (key, zone))
        elif kind == 'boss':
            boss = (by_name[zone].get('boss') or {}).get('name')
            if [boss] != names:
                out.append('%s: %s is not the boss of %s (%s)' % (key, names[0], zone, boss))
        elif kind == 'hunt':
            gone = [m for m in names if m.lower() not in low]
            if gone:
                out.append('%s: no hunt holds %s' % (key, ', '.join(gone)))
            elif min(low[m.lower()] for m in names) > level * 1.2:
                out.append('%s: a tale of level %d, but its monsters start at %d' % (key, level, min(low[m.lower()] for m in names)))
    return out


def zres_of(areas, area_id):
    return next(a['res'] for a in areas if a['id'] == area_id)


# ================================================================================================= output
def campaign_data(world):
    """<id>-campaign.json: what the server reads later (act entries, boss rooms, waypoints, the act order)"""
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
            for sh in c.get('shops') or []:
                L.append('  stall %s (%s) of %s: keeper %s, talk %s, sign %s "%s"' % (
                    sh['stall'], sh['trade'], sh['npc'], ','.join(map(str, sh['at'])), ','.join(map(str, sh['talk'][0])),
                    ','.join(map(str, sh['sign'])) if sh['sign'] else 'none', sh['text'].replace('\n', ' / ')))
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
            L.append('cave %s (%s, floor %d): holes %s, ladders %s' % (
                l['id'], ' - '.join(l['zones']), l['z'], ' '.join(','.join(map(str, t)) for t in l['holes']),
                ' '.join(','.join(map(str, t)) for t in l['ladders'])))
        for o in rec['openings']:
            L.append('way in %s from the land at %s' % (o.get('area', '?'), ','.join(map(str, o['land']))))
        for r in rec['roads']:
            L.append('roads of %s: %d tiles, %d roads, %d side paths (%s)' % (r['act'], r['tiles'], r['roads'], r['sides'],
                                                                           r['family']))
        for gp in sorted(set(rec['gaps'])):
            L.append('art gap: ' + gp)
        L.append('')
    for st in cam.get('stairs') or ():
        L.append('%s "%s" (%s): %s -> %s, floors %d-%d, box %s' % (st['id'], st['name'], st['kind'], st['from_cont'],
                                                                  st['to_cont'], min(st['z']), max(st['z']), st['box']))
    for g in cam.get('entries') or ():
        L.append('act entry %s at %s, sign %s: %s' % (g['id'], ','.join(map(str, g['at'])),
                                                      ','.join(map(str, g['sign'])) if g['sign'] else '-', g['text']))
    cs = cam.get('continuous') or {}
    if cs:
        L.append('land: %d tiles, %d walkable, %d spawns on it, %d road tiles, on foot %s' % (
            cs.get('land_tiles', 0), cs.get('land_walkable', 0), cs.get('land_spawns', 0), cs.get('roads', 0),
            cs.get('on_foot')))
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
        log('%s (%s): cities %s, %d zones, %d ways in, %d caves, reach %s' % (
            rec['id'], rec['theme'], ', '.join(c['id'] for c in rec['cities']), len(rec['zones']), len(rec['openings']),
            len(rec['links']), rec.get('reach')))
        for z in rec['zones']:
            log('  %-26s %-16s level %4d-%-4d floors %d %s' % (z['id'], z['biome'], z['level'][0], z['level'][1], z['floors'],
                                                              ', '.join(z['monsters'])))
    log('%d tiles, %d walkable, %d houses, %d act entries, %d land tiles, %d stairs between continents' % (
        len(world['tiles']), len(world['walk']), len(world['houses']), len(cam['entries']), world['land'],
        len(cam.get('stairs') or ())))
    if cam['missing_bosses']:
        log('missing boss monsters: ' + ', '.join(cam['missing_bosses']))
    for l, m in world['qa']:
        log('%s %s' % (l, m))


def write_campaign(world, out_dir):
    path = os.path.join(out_dir, world['spec']['id'] + '-campaign.json')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(json.dumps(campaign_data(world), indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    return path
