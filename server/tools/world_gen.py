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

Campaign mode (O962): a spec with a `campaign` field (acts and zones in order, several cities, gates, zone copies) is
built by world_campaign.py instead and also writes <id>-campaign.json; a spec without it never reaches that file.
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
from xml.sax.saxutils import quoteattr

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import area_plan_decor as D  # noqa: E402
import areagen_export as AX  # noqa: E402
import map_tile_rules as MR  # noqa: E402

WORLD_DIR = os.path.join(HERE, 'areaplan', 'world')
SCHEMA_PATH = os.path.join(WORLD_DIR, 'schema.json')
PROFILE_DIR = os.path.join(HERE, 'areaplan', 'world_profiles')
SCHEMA_ID = 'chaos-world/1'

ATTR_HOUSEDOOR = 14          # OTBM item attribute: the door id of a house door (u8)
ATTR_COUNT = 15               # and the count of a pile (u8)
T_HOUSETILE, T_TOWNS, T_TOWN = 14, 12, 13

# ---- the themes: biomes of our catalogue (areaplan_build.lua catalogue) and the words that pick themed monsters
THEMES = {
    'earth': dict(city='forest', hunts=['forest', 'cave', 'swamp', 'crypt', 'marsh', 'catacomb_earth'],
                  sewer='catacomb_earth', link='cave', water=0.5, plateaus=0.35, hall='townhall', quest='crypt',
                  road='mud',
                  words=['wolf', 'bear', 'troll', 'orc', 'spider', 'bandit', 'goblin', 'boar', 'snake', 'beetle', 'rot',
                         'bog', 'swamp', 'root', 'thorn', 'stone', 'crocodile', 'were']),
    # the ruined heaven (owner 2026-12-04): pale marble and gold, rot, blood, war. No sky art yet: the O857 pair draws
    # it (families sky_marble, sky_rot, sky_blood, sky_cloud, sky_ash, sky_void); until then the stock white marble
    # white marble (407) of the halls, the pale snow field as the city's cloud ground and the existing halls, vaults and ice stand in (see `art` and the notes)
    'sky': dict(city='ice', hunts=['hall', 'vault', 'ice', 'abyss', 'sanctum', 'crypt'], sewer='crypt', link='hall',
                water=0.25, plateaus=0.3, hall='townhall', quest='vault', road='marble',
                words=['seraph', 'celestial', 'fallen', 'wraith', 'gargoyle', 'storm', 'wind', 'spirit', 'ghost', 'holy',
                       'wing', 'gold', 'marble', 'blood', 'ash', 'rot', 'banshee', 'angel'],
                art=[dict(pair=97, biome='sky_ruin', families=['sky_marble', 'sky_rot', 'sky_blood', 'sky_cloud', 'sky_ash',
                                                               'sky_void'],
                          fallback_ground=407,
                          # O860: the biomes of each part from the pair on (areaplan_build.lua clientpair=97)
                          city='sky_ruin', hunts=['sky_ruin', 'sky_hall', 'sky_rift'], sewer='sky_hall', link='sky_rift',
                          hall='sky_hall', quest='sky_hall', road='sky_marble'),
                     # O863: heaven of the owner's sprite library from pair 98 on (areaplan_build.lua clientpair=98); the
                     # ruined heaven stays among the hunts and the rift links
                     dict(pair=98, biome='sky_heaven', families=['heaven_marble', 'heaven_temple', 'heaven_holy',
                                                                  'heaven_light', 'heaven_cloud', 'heaven_gold', 'sky_void'],
                          fallback_ground=407,
                          city='sky_heaven', hunts=['sky_heaven', 'sky_heaven_hall', 'sky_ruin', 'sky_rift'],
                          sewer='sky_heaven_hall', link='sky_rift', hall='sky_heaven_hall', quest='sky_heaven_hall',
                          road='heaven_gold'),
                     # O885: from pair 104 the sky island kit; heaven and the ruined heaven take the kit through their
                     # themes (areaplan_build.lua clientpair=104: the cloud rim over the kit void, the kit grounds, the ruined
                     # props, cloud rafts) and the sky isle joins the hunts
                     dict(pair=104, biome='sky_heaven', families=['heaven_marble', 'heaven_temple', 'heaven_holy',
                                                                   'heaven_light', 'heaven_cloud', 'heaven_gold', 'kit_void',
                                                                   'kit_marble', 'kit_grass', 'kit_olive'],
                          fallback_ground=407,
                          city='sky_heaven', hunts=['sky_heaven', 'sky_heaven_hall', 'sky_ruin', 'sky_isle', 'sky_rift'],
                          sewer='sky_heaven_hall', link='sky_rift', hall='sky_heaven_hall', quest='sky_heaven_hall',
                          road='heaven_gold')]),
    'hell': dict(city='waste', hunts=['lava', 'waste', 'cave', 'abyss', 'catacomb'], sewer='catacomb', link='lava',
                 water=0.0, plateaus=0.35, hall='hall', quest='catacomb', road='rockfloor',
                 words=['fire', 'demon', 'hell', 'ash', 'ember', 'lava', 'imp', 'brim', 'infernal', 'blaze', 'cinder',
                        'magma', 'burn', 'flay', 'pyr', 'skeleton', 'bone'],
                 # O863: hell of the owner's sprite library from pair 98 on; below it no art and no note (gap=False)
                 art=[dict(pair=98, gap=False, biome='hell_pit', families=['hell_base', 'hell_lava', 'hell_crack', 'hell_bone',
                                                                           'hell_gore', 'hell_obsidian'],
                           city='hell_pit', hunts=['hell_pit', 'hell_pit_cave', 'hell_hall'], sewer='hell_hall',
                           link='hell_pit_cave', hall='hell_hall', quest='hell_hall', road='hell_obsidian')]),
}

# ---- phase 2 (O860): the NPCs, the quest of each continent, its NPC hall, the roads and the land between the areas
FEATURES = ('npcs', 'quests', 'npc_hall', 'roads', 'blend')
QUEST_ACTION_BLOCK = (47100, 47109)     # one action id per continent's quest chest (server/README.md "Storage keys")
QUEST_STORAGE_BLOCK = (7103200, 7103209)  # one player storage per continent's quest (server/README.md "Storage keys")
LUA_DIR = os.path.join(WORLD_DIR, 'lua')
# the NPCs of each theme, in our words: role -> name (shop: one per shop of the city)
NPC_NAMES = {
    'earth': dict(temple='Father Aldric Mossvale', shop=['Henna Rootbarrow', 'Tobin Saltmarsh', 'Wenna Burlap', 'Corwin Hedgecut'],
                  banker='Garrick Coinwell', travel='Captain Ilsa Wayfarer', tproom='Warden Osk Gatewright',
                  guide='Old Merrin Fieldsong', supplier='Pip Lanternby'),
    'sky': dict(temple='Sister Aurelle Ashwing', shop=['Cael Gildrot', 'Mira Palefeather', 'Ostia Haloworn', 'Benet Graywing'],
                banker='Seraphine Tallycoin', travel='Wingwarden Oriel', tproom='Keeper Lucan Brokenhalo',
                guide='Mourner Thessaly', supplier='Vellum Featherwright'),
    'hell': dict(temple='Pyre Priest Varkos', shop=['Grisha Cinderhand', 'Odo Sulphurtongue', 'Mags Charwick', 'Tull Embergut'],
                 banker='Orsk Goldbrand', travel='Ferryman Kael Ashwake', tproom='Gatekeeper Smolderjaw',
                 guide='Hollis the Scorched', supplier='Brimm Tinderhide'),
}
# the looks of each role and the colour sets of each theme (head, body, legs, feet). O1035 (owner 2026-12-16 "Pode trocar os
# looks dos NPCs", then "Alguns estão repetidos. Se assegure de não fazer 2 iguais"): player outfits that move while they stand
# (server/data/npc/npc_look_facts.csv), never a monster look, and no two NPCs of one world on one look and colours: npc_look()
# takes the first look and colour set of the role that no NPC placed before wears
NPC_LOOK_POOLS = {'temple': (1219, 1218, 1215, 1214), 'shop': (974, 973, 1221, 1220), 'banker': (1221, 1220, 1219, 1218),
                  'travel': (915, 916), 'tproom': (917, 918, 1213, 1217), 'guide': (973, 974, 1220, 915),
                  'supplier': (921, 922, 997, 998)}
NPC_LOOKS = {r: p[0] for r, p in NPC_LOOK_POOLS.items()}
# the 22 sets are pairwise apart for a player on every look of the pools (install_npc_looks.apart: the mask pixels of the
# parts whose colour moves; install_npc_looks_test.py holds it), so two NPCs on one look and two sets never look alike;
# a theme holds the sets of its body hue: green and brown earth, blue and pale sky, red and purple hell
NPC_COLOURS = {'earth': ((121, 99, 109, 101), (85, 119, 90, 90), (80, 40, 80, 18), (63, 82, 121, 17), (114, 78, 50, 93),
                         (132, 44, 110, 1)),
               'sky': ((16, 3, 120, 66), (8, 50, 104, 74), (71, 125, 5, 15), (118, 88, 106, 74), (107, 104, 9, 105),
                       (83, 122, 108, 24), (78, 47, 59, 29), (129, 85, 14, 50)),
               'hell': ((60, 33, 94, 121), (66, 111, 77, 107), (75, 109, 106, 30), (76, 96, 26, 6), (37, 131, 80, 59),
                        (90, 15, 75, 46), (94, 114, 92, 102), (92, 91, 16, 84))}


def npc_look(role, theme, taken):
    """(look, [head, body, legs, feet]) of a new NPC of `role`: the first pair of the role's looks and the theme's colour sets
    (then the other themes' sets) that is not in `taken` (a set of (look, (head, body, legs, feet)) of the NPCs placed
    before)"""
    sets = list(NPC_COLOURS.get(theme, NPC_COLOURS['earth']))
    sets += [c for t in sorted(NPC_COLOURS) for c in NPC_COLOURS[t] if c not in sets]
    pool = NPC_LOOK_POOLS[role]
    for c in sets:
        for lk in pool:
            if (lk, c) not in taken:
                return lk, list(c)
    raise ValueError('no free NPC look for %s: %d NPCs of the role on %d looks and %d colour sets' % (
        role, len(taken), len(pool), len(sets)))


# the quest of each theme: its name and reward (item names of our tables or the Apothecary's list, never ids)
QUESTS = {
    'earth': dict(name='The Rootbound Cache', reward=dict(gold=1500, experience=5000, items=[
        dict(name='health potion', count=10), dict(name='mana potion', count=10), dict(name='rope', count=1)],
        message='Under the roots lies what the old wardens hid: it is yours now.')),
    'sky': dict(name='The Fallen Reliquary', reward=dict(gold=8000, experience=60000, items=[
        dict(name='great health potion', count=10), dict(name='great mana potion', count=10)],
        message='The reliquary of a dead choir opens. Its last gift is yours.')),
    'hell': dict(name='The Brimstone Coffer', reward=dict(gold=20000, experience=250000, items=[
        dict(name='ultimate health potion', count=10), dict(name='ultimate mana potion', count=10)],
        message='The coffer cracks in the heat. What the damned hoarded is yours.')),
}
QUEST_TEXT_PT = {
    'The Rootbound Cache': 'Sob as raízes está o que os antigos guardiões esconderam: agora é seu.',
    'The Fallen Reliquary': 'O relicário de um coro morto se abre. Seu último presente é seu.',
    'The Brimstone Coffer': 'O cofre racha no calor. O que os condenados guardaram é seu.',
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
    if spec.get('campaign') is not None:      # O962: campaign mode (world_campaign.py)
        import world_campaign as WC
        return WC.campaign_errors(spec)
    if 'continents' not in spec:
        return ['world: missing "continents"']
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
        if c.get('quest', {}).get('reward'):
            try:
                world_reward(c['quest']['reward'])
            except WorldError as e:
                out.append('world.continents[%d].quest.reward: %s' % (i, e))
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


def pick_monsters(band, words, rng, k=2, taken=(), in_band=False, ceiling=None):
    """k monster names of the pool for a band. in_band: a monster inside the band (audit_hunt_bands.py slack 0.2) comes
    before a themed one outside it; ceiling: monsters above that level are left out while k remain (the campaign, phase 2)"""
    _t, plo, phi = C.tier_window(*band)
    # a titled name ("X the Y") is a named foe of some content (a boss of a pinnacle or a quest), not a pack monster
    pool = [m for m in C.monsters().values() if m['level'] and not m['boss'] and plo <= m['level'] <= phi
            and not re.search(r'\bthe\b', m['name'], re.I)]
    if ceiling:
        capped = [m for m in pool if m['level'] <= ceiling]
        if len(capped) >= k:
            pool = capped
    mid = (band[0] + band[1]) / 2.0
    themed = lambda m: any(w in m['name'].lower() for w in words)
    outside = (lambda m: not (band[0] * 0.8 <= m['level'] <= band[1] * 1.2)) if in_band else (lambda m: False)
    pool.sort(key=lambda m: (m['name'] in taken, outside(m), not themed(m), abs(m['level'] - mid), m['name']))
    top = pool[:max(k, 6)]
    if len(top) < k:
        raise WorldError('band %d-%d: fewer than %d monsters in our pool' % (band[0], band[1], k))
    return [m['name'] for m in rng.sample(top, k)]


# ================================================================================================= plans
def art_of(theme, cont, client_pair=None):
    """the theme's art gate with the continent's own `art` over it (O860: the biomes of each part from the theme). A theme's
    `art` may be a list of gates by pair (O863): the one of the highest pair at most client_pair, else the first that
    still reports its gap (gap=False: below its pair the theme has no art and says nothing)"""
    ta = theme.get('art')
    if isinstance(ta, list):
        have = -1 if client_pair is None else client_pair
        on = [a for a in ta if a['pair'] <= have]
        ta = max(on, key=lambda a: a['pair']) if on else next((a for a in ta if a.get('gap', True)), None)
    if not cont.get('art') and not ta:
        return None
    return dict(ta or {}, **(cont.get('art') or {}))


def art_on(theme, cont, cat, client_pair):
    art = art_of(theme, cont, client_pair)
    return bool(art and client_pair is not None and client_pair >= art['pair'] and art['biome'] in cat['biomes'])


def biome_for(theme, cont, cat, client_pair, kind, rng):
    """the biome of a city, hunt, sewer, link, NPC hall or quest room of a continent; the theme's art gate (the Sky's
    O857 pair) first: from that pair on each part takes the art biome named for it (O860)"""
    art = art_of(theme, cont, client_pair)
    gaps = []
    if art:
        if art_on(theme, cont, cat, client_pair):
            if kind == 'hunt':
                names = [b for b in art.get('hunts', [art['biome']]) if b in cat['biomes']] or [art['biome']]
                return names[rng.randrange(len(names))], gaps
            b = art.get(kind, art['biome'])
            return (b if b in cat['biomes'] else art['biome']), gaps
        gaps.append('the %s theme art (biome %s, families %s) needs client pair %d and the areagen families; the '
                    'stock grounds stand in (ground %s)' % (cont['theme'], art['biome'], ', '.join(art['families']),
                                                           art['pair'], art.get('fallback_ground')))
    if kind == 'hunt':
        names = cont['hunts'].get('biomes') or theme['hunts']
        return names[rng.randrange(len(names))], gaps
    if kind in ('hall', 'quest'):
        return theme[kind], gaps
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


HALL_SIZE = (28, 24)    # the planner's smallest plan is 24 x 24
QUEST_SIZE = (44, 26)


def hall_plan(cont, origin, biome, seed, exit_to):
    """the NPC hall of a continent (O860): one protection-zone hall reached from the teleport room, its exit portal back"""
    w, h = HALL_SIZE
    return dict(schema=C.SCHEMA_ID, id='%s_npc_hall' % cont['id'], name='%s Hall' % cont['name'], biome=biome, size=[w, h],
                floors=1, level=[8, 40], seed=seed, repair_reach=True, origin=origin, decoration='sparse', light='bright',
                zones=[dict(id='hall', floor=1, shape='room', size=[w - 10, h - 10], place='center', role='camp', pz=True)],
                entry=dict(zone='hall'), exit=dict(zone='hall', to=dict(x=exit_to[0], y=exit_to[1], z=exit_to[2])))


def quest_plan(cont, origin, biome, seed, band, monsters, exit_to, quest_key):
    """the quest room of a continent (O860): an entry room (the portal lands there), a guarded hall and the vault with
    the reward chest (its action id is set by the world: QUEST_ACTION_BLOCK)"""
    w, h = QUEST_SIZE
    return dict(schema=C.SCHEMA_ID, id='%s_quest' % cont['id'], name='%s Quest' % cont['name'], biome=biome, size=[w, h],
                floors=1, level=band, seed=seed, repair_reach=True, origin=origin,
                zones=[dict(id='entry', floor=1, shape='room', size=[7, 7], place='west', role='camp', pz=True),
                       dict(id='guard', floor=1, shape='room', size=[11, 9], place='center'),
                       dict(id='vault', floor=1, shape='room', size=[7, 7], place='east', role='treasure')],
                paths=[{'from': 'entry', 'to': 'guard', 'width': 2, 'style': 'corridor'},
                       {'from': 'guard', 'to': 'vault', 'width': 2, 'style': 'corridor'}],
                spawns=[dict(zone='guard', monster=monsters[0], count=2, respawn=300),
                        dict(zone='guard', monster=monsters[-1], count=2, respawn=300)],
                chests=[dict(zone='vault', quest=quest_key)],
                entry=dict(zone='entry'), exit=dict(zone='entry', to=dict(x=exit_to[0], y=exit_to[1], z=exit_to[2])))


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
    out['chests'] = deep(res.get('chests', []))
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


def audit_cfg(client_pair=None):
    """areagen_config.lua as the audits read it; from the Sky's pair on (O857, O860) with the sky families, borders,
    pieces, walls and themes in it (as areaplan_build.lua clientpair=97 adds them), and from the library realms' pair on
    (O863, clientpair=98) with the realms parts too, so their borders and walls are held"""
    import audit_map_tiles as A
    if 'cfg' not in _audit_tables:
        _audit_tables['cfg'] = A.read_lua_return_table(A.AREAGEN_CONFIG)
        _audit_tables['tables'] = A.load_tables()
    cfg = _audit_tables['cfg']
    parts = []
    for name in ('sky', 'realms', 'skykit'):
        P = cfg.get(name)
        if P and client_pair is not None and client_pair >= max(P['pair'], cfg['sky']['pair']):
            parts.append(name)
    if not parts:
        return cfg
    key = 'cfg_%s_%d' % ('_'.join(parts), client_pair)
    if key not in _audit_tables:
        c2 = copy.deepcopy(cfg)
        for name in parts:
            for part in ('families', 'borders', 'pieces', 'walls', 'themes'):
                for k, d in (cfg[name].get(part) or {}).items():
                    c2[part].setdefault(k, d)
            for over, adds in (cfg[name].get('borderAdds') or {}).items():   # O885: the kit's cloud rim over the kit void
                if over in c2['borders']:
                    c2['borders'][over] = dict(adds, **c2['borders'][over])
        rim = cfg['realms'].get('rim')   # the rim of hell: the lava cobble lays the crust set from its pair on
        if rim and client_pair >= rim['pair']:
            for over, name in rim['borders'].items():
                c2['pieces'].setdefault(name, cfg['nature']['pieces'][name])
                c2['borders'][over] = {under: name for under in c2['borders'][over]}
        _audit_tables[key] = c2
    return _audit_tables[key]


def area_audit(res, client_pair=None):
    """the map tile audit over one compiled area with its frame (as audit_map_plans.py runs it): ['CODE x,y,z', ...];
    a seed whose area the audit faults is not taken"""
    import audit_map_plans as AMP
    import audit_map_tiles as A
    import otbm
    cfg = audit_cfg(client_pair)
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


_compile_cache = {}
_source_digest = []


# the world and campaign layers, the tests and the tester bots: an edit there leaves every compiled plan as it was
DIGEST_SKIP = {'world_continent.py', 'world_campaign.py', 'campaign_shape.py', 'campaign_square.py', 'campaign_audit.py', 'world_places.py', 'install_world.py'}
DIGEST_SKIP_DIRS = {'areaplan/world', 'areaplan/world_profiles'}     # the world specs and profiles: they make plans, compile none


# the planner's inputs outside server/tools and data/lib (server/ relative; plan_cache_test.py traces a compile and
# finds each file it reads here): (folder, file name starts, file name ends, every folder below too)
DIGEST_DATA = (
    ('data/scripts/chaos', ('areagen', 'cryptkit', 'campaign', 'rift_config', 'bounty_'), ('.lua',), False),
    ('data/items', ('',), ('.csv', '.tsv', '.xml', '.json', '.lua'), False),  # art_items, base_item_names, chaos_items
    ('data/monster/monsters/chaos', ('',), ('.xml',), True),                   # the names and levels of the spawns
    ('data/npc', ('',), ('.xml', '.csv'), False),                              # the NPC names
    ('../client/tools/sprites/art_import', ('cliff_art',), ('.csv',), False),  # the cliff pieces (O746)
    ('.', ('config.lua',), ('config.lua',), False),                            # a live server's chaosClientPair
)


def digest_files():
    """every file the planner reads, server/ relative and sorted: the tools (but DIGEST_SKIP, the tests and the tester
    bots, the world specs of DIGEST_SKIP_DIRS) with their plans and tables, data/lib and DIGEST_DATA"""
    out = []
    for root in (HERE, os.path.join(SERVER, 'data', 'lib')):
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x != '__pycache__' and os.path.relpath(os.path.join(d, x), HERE).replace(os.sep, '/')
                       not in DIGEST_SKIP_DIRS]
            for fn in files:
                if d == HERE and (fn in DIGEST_SKIP or fn.endswith('_test.py') or fn.startswith('tester_')):
                    continue
                if fn.endswith(('.py', '.lua', '.json', '.csv', '.tsv', '.txt')):
                    out.append(os.path.relpath(os.path.join(d, fn), SERVER))
    for folder, starts, ends, deep in DIGEST_DATA:
        base = os.path.normpath(os.path.join(SERVER, folder))
        for d, dirs, files in os.walk(base) if os.path.isdir(base) else ():
            if not deep:
                dirs[:] = []
            out += [os.path.relpath(os.path.join(d, fn), SERVER) for fn in files if fn.startswith(starts) and fn.endswith(ends)]
    return sorted(set(p.replace(os.sep, '/') for p in out))


def runtime_tag():
    """the Python, numpy and Lua the planner runs on: a compile cached under one of them is not taken under another"""
    import subprocess
    try:
        import numpy
        np_v = numpy.__version__
    except ImportError:
        np_v = None
    try:
        lua_v = subprocess.run([C.lua_bin(), '-v'], capture_output=True, text=True, timeout=30)
        lua_v = (lua_v.stdout + lua_v.stderr).strip()
    except (OSError, subprocess.SubprocessError):
        lua_v = None
    return json.dumps([list(sys.version_info[:2]), np_v, C.lua_bin(), lua_v])


def source_digest():
    """one digest of every file the planner reads (digest_files) and of the runtime (runtime_tag): a cached compile is
    used only while all of them are the same (O974)"""
    if not _source_digest:
        import hashlib
        h = hashlib.sha256(runtime_tag().encode())
        for rel in digest_files():
            with open(os.path.join(SERVER, rel), 'rb') as f:
                data = f.read()
            h.update(b'%s\0%d\0' % (rel.encode(), len(data)))
            h.update(data)
        _source_digest.append(h.hexdigest())
    return _source_digest[0]


def _code_tag(co):
    """the bytecode, names and constants of a function's code, nested code included (no address in it, a set of
    constants in one order)"""
    return [co.co_code.hex(), list(co.co_names),
            [_code_tag(c) if hasattr(c, 'co_code') else repr(sorted(c, key=repr)) if isinstance(c, frozenset) else repr(c)
             for c in co.co_consts]]


def _cache_key(plan, client_pair, tries):
    """the digest of one compile: the plan, the client pair, the plan changes of tries (their code, defaults and the
    values they hold), the seed tries and the floor change ids (SPECIAL). Rule: a plan change takes its values from its
    closure or its defaults only; a module global it read would not be in the key (world_campaign.py is out of the digest)"""
    import hashlib
    tag = [(t.__qualname__, _code_tag(t.__code__), repr([c.cell_contents for c in (t.__closure__ or ())]),
            repr(t.__defaults__), repr(sorted((t.__kwdefaults__ or {}).items()))) for t in tries]
    blob = json.dumps([plan, client_pair, tag, SEED_TRIES, sorted(SPECIAL)], sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def compile_or_fail(plan, client_pair, log, tries=()):
    """compile the plan (its origin a world tile: compiled at COMPILE_AT, then moved); on a QA error retry with each
    plan change of `tries` (a function plan -> plan or None), then with up to SEED_TRIES other seeds (the outline and
    building checks of the planner hold a seed or refuse it; the next seed is as deterministic). The answer at
    COMPILE_AT is kept by the plan's digest: in memory, and on disk when CINDERS_PLAN_CACHE names a folder (O974;
    the digest takes the planner's sources, so an edit of any of them compiles again)"""
    import pickle
    o = plan['origin']
    key = _cache_key(dict(plan, origin=dict(x=0, y=0, z=o['z'])), client_pair, tries)
    folder = os.environ.get('CINDERS_PLAN_CACHE')
    path = os.path.join(folder, source_digest()[:16], key + '.pickle') if folder else None
    hit = _compile_cache.get(key)
    if hit is None and path and os.path.isfile(path):
        try:
            with open(path, 'rb') as f:
                hit = pickle.load(f)
        except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ImportError, ValueError):
            hit = None
        try:
            os.utime(path)      # used now: the campaign-audit job of CI keeps only the files its run used
        except OSError:
            pass
    if hit is not None:
        p0, res0 = pickle.loads(hit) if isinstance(hit, bytes) else hit
        _compile_cache[key] = hit if isinstance(hit, bytes) else pickle.dumps(hit, protocol=4)
        p0 = dict(p0, origin=dict(o))
        return p0, shift_result(res0, o['x'] - COMPILE_AT[0], o['y'] - COMPILE_AT[1])
    p, res0 = _compile_or_fail(plan, client_pair, log, tries)
    blob = pickle.dumps((p, res0), protocol=4)
    _compile_cache[key] = blob
    if path:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + '.%d.tmp' % os.getpid()
            with open(tmp, 'wb') as f:
                f.write(blob)
            os.replace(tmp, path)
        except OSError:
            pass
    return p, shift_result(res0, o['x'] - COMPILE_AT[0], o['y'] - COMPILE_AT[1])


def _try_compile(q, client_pair):
    """one candidate plan (origin at COMPILE_AT): -> (None, result) when it compiles cleanly, else (errors, None)"""
    try:
        res = PC.compile_plan(q, client_pair=client_pair)
    except PC.CompileError as e:
        return str(e).splitlines()[:4], None
    errs = PC.qa_errors(res)
    if not errs:
        found = area_audit(res, client_pair)
        for _round in range(3):
            if not found or any(c != 'ORPHAN_BORDER' for c, _p, _i in found) or not drop_orphans(res, found):
                break
            found = area_audit(res, client_pair)
        errs = ['%s %d,%d,%d' % ((c,) + tuple(pos)) for c, pos, _i in found[:3]]
    if not errs:
        return None, res
    return errs[:4], None


_pool = []


def compile_jobs():
    """how many candidate plans compile at once: CINDERS_PLAN_JOBS, else the processors (at most 4); 1 = one by one"""
    try:
        n = int(os.environ.get('CINDERS_PLAN_JOBS') or 0)
    except ValueError:
        n = 0
    return n if n > 0 else max(1, min(4, os.cpu_count() or 1))


def _executor():
    if not _pool:
        import concurrent.futures as CF
        import multiprocessing as MP
        try:
            ctx = MP.get_context('fork')
        except ValueError:
            return None
        _pool.append(CF.ProcessPoolExecutor(max_workers=compile_jobs(), mp_context=ctx))
    return _pool[0]


def close_executor():
    """the compile workers end (O1216: they kept about 1 GB while the campaign world was joined); the next compile starts new ones"""
    while _pool:
        _pool.pop().shutdown()


def _compile_or_fail(plan, client_pair, log, tries=()):
    """the compile itself: -> (plan as compiled, result at COMPILE_AT). The candidates (the plan, each change of tries,
    the other seeds) are tried in their order; with more than one job a window of them compiles at once and the first
    clean one in that order is taken, so the answer is the one a compile one by one gives (O974)"""
    fails = []
    last_try = tries[-1] if tries else (lambda p: p)
    reseed = tuple((lambda p, k=k: dict(p if k % 2 else last_try(p), seed=(p['seed'] + 7919 * k) % 1999999999 + 1))
                   for k in range(1, SEED_TRIES + 1))
    cands = []
    for change in (None,) + tuple(tries) + reseed:
        p = plan if change is None else change(copy.deepcopy(plan))
        if p is None:
            continue
        o = p['origin']
        cands.append((p, dict(p, origin=dict(x=COMPILE_AT[0], y=COMPILE_AT[1], z=o['z']))))
    jobs = compile_jobs()
    ex = _executor() if jobs > 1 else None
    i = 0
    while i < len(cands):
        window = cands[i:i + (jobs if ex else 1)]
        if ex:
            futs = [ex.submit(_try_compile, q, client_pair) for _p, q in window]
            outs = []
            for f in futs:
                outs.append(f.result())
                if outs[-1][0] is None:
                    break
            for f in futs[len(outs):]:
                f.cancel()
        else:
            outs = [_try_compile(window[0][1], client_pair)]
        for (p, _q), (errs, res) in zip(window, outs):
            if errs is None:
                return p, res
            fails.append(errs)
        i += len(window)
    raise WorldError('area %s does not compile cleanly in %d tries: %s' % (
        plan['id'], len(fails), ' | '.join('; '.join(map(str, f[:2])) for f in fails)))


# ================================================================================================= tile helpers
def house_movables():
    """{item id}: the stock pieces of building_families.json marked `moveable` (chairs, the table, lockers)"""
    import area_plan_buildings as B
    out = set()
    for f in B.families().values():
        if f.get('moveable'):
            out.update(list(f.get('ids', [])) + list(f.get('dirs', {}).values()) + list(f.get('h', [])) + list(f.get('v', [])))
    return out


def drop_house_movables(tiles, walk, house_tiles, movables=None):
    """a moveable item never stays on a house tile: the engine drops it at map load with a warning ("Moveable item with
    ID ... in house", run 50917783128). Takes them off `house_tiles`; a tile left empty is walkable -> the count"""
    movables = house_movables() if movables is None else movables
    n = 0
    for t in house_tiles:
        tile = tiles.get(t)
        if not tile:
            continue
        keep = [(i, a) for i, a in tile['items'] if i not in movables]
        if len(keep) != len(tile['items']):
            n += len(tile['items']) - len(keep)
            tile['items'] = keep
            if not keep:
                walk.add(t)
    return n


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
    moves = {hole, ladder, portal, up_n, up_w}
    # only the tiles that move a player, in the same order (sorting a whole campaign world took seconds a call)
    for k in sorted(k for k, t in tiles.items() if t['ground'] == down_g or any(i in moves or a.get('tele') for i, a in t['items'])):
        t = tiles[k]
        x, y, z = k
        if t['ground'] == down_g:
            below = tiles.get((x, y, z + 1))
            bi = {i for i, _a in below['items']} if below else set()
            edges.append((k, (x, y + 1, z + 1) if up_n in bi else (x + 1, y, z + 1) if up_w in bi else (x, y, z + 1)))
        for iid, a in t['items']:
            if a.get('tele'):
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
def town_name(name):
    """the town name the OTBM carries: plain ASCII (O988). The engine writes the map's town names into the database `towns`
    table as raw bytes; a latin-1 accent ("Bastião") is no valid UTF-8 and MySQL refused the INSERT. Accents folded away
    (NFKD, combining marks dropped), any other non-ASCII character becomes '?'"""
    import unicodedata
    s = unicodedata.normalize('NFKD', str(name))
    return ''.join(c for c in s if not unicodedata.combining(c)).encode('ascii', 'replace').decode('ascii')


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
            if attrs.get('text'):
                p += AX._str_attr(6, attrs['text'])
            if attrs.get('tele'):
                x, y, z = attrs['tele']
                p += bytes([PC.ATTR_TELE]) + struct.pack('<HHB', x, y, z)
            if attrs.get('count', 1) > 1:       # a pile on show (campaign_square.py)
                p += bytes([ATTR_COUNT, attrs['count']])
            if attrs.get('depot'):
                p += bytes([PC.ATTR_DEPOT]) + struct.pack('<H', attrs['depot'])
            if (k, iid) in doors:
                p += bytes([ATTR_HOUSEDOOR, doors[(k, iid)]])
            node.add(AX.Node(6, p))
    tn = md.add(AX.Node(T_TOWNS))
    for tid, name, (x, y, z) in towns:
        b = town_name(name).encode('ascii')
        tn.add(AX.Node(T_TOWN, struct.pack('<IH', tid, len(b)) + b + struct.pack('<HHB', x, y, z)))
    md.add(AX.Node(15))
    out = bytearray(b'\x00\x00\x00\x00')
    root.write(out)
    return bytes(out)


def house_xml(houses):
    lines = ['<?xml version="1.0"?>', '<houses>']
    for h in houses:
        lines.append('\t<house name=%s houseid="%d" entryx="%d" entryy="%d" entryz="%d" rent="%d" townid="%d" size="%d" />'
                     % (quoteattr(h['name']), h['id'], h['entry'][0], h['entry'][1], h['entry'][2], h['rent'], h['town'], h['size']))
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


# ================================================================================================= phase 2 (O860)
def features_of(spec):
    """{feature: bool}: every feature of FEATURES is on unless the spec's `features` turns it off (false: all off, the
    O855 world byte for byte)"""
    f = spec.get('features', {})
    if f is False:
        return {k: False for k in FEATURES}
    return {k: bool((f or {}).get(k, True)) for k in FEATURES}


def apothecary_goods():
    """{lower name: (id, name, price, level)} of the Apothecary's potions and basics (apothecary_config.lua): the prices
    every shop of a generated world sells at (the same as the hub's, so no gold loop)"""
    if 'goods' in _audit_tables:
        return _audit_tables['goods']
    text = open(os.path.join(SERVER, 'data', 'scripts', 'chaos', 'apothecary_config.lua'), encoding='utf-8').read()
    out = {}
    for m in re.finditer(r'\{id = (\d+), name = "([^"]+)", price = (\d+)(?:, level = (\d+))?\}', text):
        out.setdefault(m.group(2).lower(), (int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4) or 0)))
    _audit_tables['goods'] = out
    return out


def world_reward(reward):
    """a quest reward with item ids: {gold, experience, message, items: [(id, count, name)]}; an item name of our item
    tables (area_plan_core.reward_items) or of the Apothecary's goods, never an id"""
    items = []
    for it in (reward or {}).get('items', []):
        key = it['name'].lower()
        got = C.reward_items().get(key)
        if got is None and key in apothecary_goods():
            g = apothecary_goods()[key]
            got = (g[0], g[1])
        if got is None:
            raise WorldError('quest reward: no item "%s" in our item tables or the Apothecary\'s goods' % it['name'])
        items.append((got[0], it.get('count', 1), got[1]))
    r = reward or {}
    return dict(gold=r.get('gold', 0), experience=r.get('experience', 0), message=r.get('message', ''), items=items)


def quest_record(cont, ci, theme, plan, res, chest_item):
    """the quest of a continent: its chest takes the world's action id (QUEST_ACTION_BLOCK + continent index), one
    storage of QUEST_STORAGE_BLOCK, the reward of the spec or the theme"""
    q = dict(QUESTS[cont['theme']], **(cont.get('quest') or {}))
    aid = QUEST_ACTION_BLOCK[0] + ci
    storage = QUEST_STORAGE_BLOCK[0] + ci
    if aid > QUEST_ACTION_BLOCK[1] or storage > QUEST_STORAGE_BLOCK[1]:
        raise WorldError('continent %d: past the quest blocks' % ci)
    if not res.get('chests'):
        raise WorldError('%s: the quest room has no chest' % plan['id'])
    at = tuple(res['chests'][0]['at'])
    t = res['tiles'][at]
    t['items'] = [(i, dict(a, aid=aid) if i == chest_item else a) for i, a in t['items']]
    reward = world_reward(q.get('reward'))
    msg = reward['message']
    return dict(id=plan['id'], name=q['name'], key='%s_world_quest' % cont['id'], aid=aid, storage=storage, chest=list(at),
                chest_item=chest_item, arrival=list(res['arrival']), level=plan['level'],
                monsters=sorted({s_['monster'] for s_ in plan.get('spawns', [])}), reward=reward,
                message=dict(en=msg, pt=q.get('message_pt') or QUEST_TEXT_PT.get(q['name'], msg)))


def road_family(theme, cont, cat, client_pair):
    art = art_of(theme, cont, client_pair)
    if art and art_on(theme, cont, cat, client_pair) and art.get('road'):
        return art['road']
    return cont.get('road') or theme['road']


def _wave(seed):
    r = random.Random(seed)
    p = [r.random() * 6.283 for _ in range(3)]
    f = [0.12 + r.random() * 0.1, 0.12 + r.random() * 0.1, 0.07 + r.random() * 0.05]
    return lambda x, y: math.sin(x * f[0] + p[0]) + math.sin(y * f[1] + p[1]) + math.sin((x + y) * f[2] + p[2])


BLEND_NOISE = 4.0      # tiles: how far the seam between two areas' land wanders


def blend_picker(tiles, areas, ci, z0, rec, seed):
    """the land between the areas of a continent (O860): each land tile takes the ground (and the trees of a thicket)
    of the nearest area's view frame, the distances moved by a smooth noise of each area so the seams wind; the border
    pieces between two families are laid afterwards (Surface.borders)"""
    border = surface_border_ids()
    srcs = []
    for a in areas:
        if a['cont'] != ci:
            continue
        keys = [k for k in a['res']['tiles'] if k[2] == z0] + [k for k in a['res']['frame'] if k[2] == z0]
        if not keys:
            continue
        xs = [k[0] for k in keys]
        ys = [k[1] for k in keys]
        sample = sorted({(t['ground'], tuple(i for i, _a in t['items'])) for k, t in a['res']['frame'].items()
                         if k[2] == z0 and not any(i in border for i, _a in t['items'])})
        if not sample:
            sample = [(a['res']['manifest']['frame']['ground'], ())]
        srcs.append((min(xs), min(ys), max(xs), max(ys), sample, _wave(sub_seed(seed, a['id'] + ':blend'))))

    def pick(x, y):
        best, bd = None, None
        for x1, y1, x2, y2, sample, wv in srcs:
            dx = max(x1 - x, 0, x - x2)
            dy = max(y1 - y, 0, y - y2)
            d = math.sqrt(dx * dx + dy * dy) + BLEND_NOISE * wv(x, y)
            if bd is None or d < bd:
                best, bd = sample, d
        g, items = best[(x * 7919 + y * 104729) % len(best)]
        return dict(ground=g, items=[(i, {}) for i in items], flags=0)
    return pick if srcs else None


def surface_border_ids(client_pair=None):
    cfg = audit_cfg(client_pair)
    out = set()
    for set_ in cfg['pieces'].values():
        out.update(v for v in set_.values() if isinstance(v, int))
    return out


D4 = ((0, -1), (1, 0), (0, 1), (-1, 0))
# the stock grounds of areaplan_build.lua addStock: name -> (z, grounds, first id of its 12 edge pieces)
# the snow of areaplan_build.lua addStock, its variants too: a variant this side did not know laid no edge on the land
SNOW_GROUNDS = (670, 6580, 6581, 6583, 6584) + tuple(range(6587, 6609))
STOCK_FAMILIES = {'st_grass': (3600, tuple(range(4526, 4542)), 4542), 'st_snow': (3650, SNOW_GROUNDS, 4737),
                  'st_ice': (3550, (671, 6683, 6684, 6685, 6686), 6695), 'st_dirt': (3450, (103,), None)}
MR_PIECE_ORDER = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dsw', 'dse')
# O980: the coast kinds of a campaign world. Each a band of our own pack ground (art_items.csv ground_<name>, its 12
# border pieces border_<name>_*) along the sea and the shore set of the same pack on the water (shore_<set>_*):
# kind -> (ground key, shore set key, z of its family). The z sit round the stock grounds as the editor's (EDITOR_Z of
# gen_editor_brushes.py): every coast family lays its own edge ('*') on what is lower, the higher land its edge on it
COAST_KINDS = {'sand': ('fine_sand', 'sand_beach', 3050), 'rock': ('flagstone_floor', 'rock', 3300),
               'earth': ('loam', 'mud_bank', 3460), 'snow': ('fresh_snow', 'snow_bank', 3660)}
ART_PIECE = {'n': 'n', 'e': 'e', 's': 's', 'w': 'w', 'cnw': 'nw', 'cne': 'ne', 'csw': 'sw', 'cse': 'se',
             'dnw': 'in_nw', 'dne': 'in_ne', 'dse': 'in_se', 'dsw': 'in_sw'}
_COAST = {}


def coast_art():
    """O980: {kind: dict(family, ground, z, pieces {MR name: id}, shore {shore name: id})} from art_items.csv"""
    if _COAST:
        return _COAST
    import csv
    ids = {}
    with open(os.path.join(SERVER, 'data', 'items', 'art_items.csv'), encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            ids[r['key']] = int(r['server_id'])
    for kind, (g, sh, z) in COAST_KINDS.items():
        pieces = {mr: ids['border_%s_%s' % (g, a)] for mr, a in ART_PIECE.items() if 'border_%s_%s' % (g, a) in ids}
        pre = 'shore_%s_' % sh
        shore = {k[len(pre):]: v for k, v in ids.items() if k.startswith(pre)}
        if 'ground_' + g in ids and len(pieces) == 12 and len(shore) == 19:
            _COAST[kind] = dict(family='coast_' + kind, ground=ids['ground_' + g], z=z, pieces=pieces, shore=shore)
    return _COAST


class Surface:
    """the surface floor of every continent after the merge (O860): roads carved through the land, the frames and the
    rock rims of the areas, and the border pieces of the land, the frames and the roads"""

    def __init__(self, tiles, walk, areas, client_pair, stock=False):
        cfg = audit_cfg(client_pair)
        self.tiles, self.walk, self.areas, self.client_pair = tiles, walk, areas, client_pair
        self.fam, self.z, self.walkable = {}, {}, {}
        fams = dict(cfg['families'])
        rules = dict(cfg['borders'])
        pieces = dict(cfg['pieces'])
        still = set()       # the grounds of the nature set nobody walks on
        if stock:
            # O974: the stock grounds the planner adds in areaplan_build.lua (addStock): a hunt's light grass meets the
            # land with its own edge pieces, not a plain cut
            for name, (z_, grounds, first) in STOCK_FAMILIES.items():
                fams.setdefault(name, dict(z=z_, grounds=[[g, 1] for g in grounds]))
                if first:
                    pieces.setdefault(name, dict(zip(MR_PIECE_ORDER, range(first, first + 12))))
                    rules.setdefault(name, {'*': name})
            # O980: the coast bands of a campaign world (sand, rock, earth, grass, snow), each with its own edge
            for kind, d in coast_art().items():
                fams.setdefault(d['family'], dict(z=d['z'], grounds=[[d['ground'], 1]]))
                pieces.setdefault(d['family'], dict(d['pieces']))
                rules.setdefault(d['family'], {'*': d['family']})
            # O1101: the swamp and lava grounds of the nature set (O880) with their edges: a bog or an ember crust met the
            # land with a plain cut
            nat = cfg.get('nature') or {}
            if nat.get('families') and (client_pair or 0) >= nat['pair']:
                for name, d in nat['families'].items():
                    fams.setdefault(name, d)
                    if d.get('walk') is False:
                        still.add(name)
                for name, rule in nat['borders'].items():
                    rules.setdefault(name, dict(rule))
                for name, p_ in nat['pieces'].items():
                    pieces.setdefault(name, dict(p_))
                for name, rule in rules.items():        # the land's lava edge glows: it is for the lava of the set,
                    if '*' not in rule and rule.get('lava'):    # the still waters take the edge on the cracks (plain stones)
                        rules[name] = dict({n: rule['lava'] if n.endswith('lava') else rule.get('cracks', rule['lava'])
                                            for n in still}, **rule)
        water = set()
        for name, d in ((cfg.get('water') or {}).get('families') or {}).items():
            fams.setdefault(name, d)
            water.add(name)
        for name in sorted(fams):
            d = fams[name]
            self.z[name] = d.get('z', 0)
            self.walkable[name] = d.get('walk', True) is not False
            for row in d.get('grounds', []):
                if isinstance(row[0], int):
                    self.fam.setdefault(row[0], name)
        self.no_carve = water | still | {'lava'}
        self.water_fams, self.still = water, still
        self.shored = 0
        self.water_ids = {i for name in water for row in fams[name].get('grounds', []) for i in row[:1] if isinstance(i, int)}
        self.pieces = {n: {k: v for k, v in p.items() if isinstance(v, int)} for n, p in pieces.items()}
        self.border_ids = surface_border_ids(client_pair) | {i for p in self.pieces.values() for i in p.values()}
        self.rules = rules
        self.families = fams
        obstacles = set()
        for theme in cfg['themes'].values():
            for part in [theme] + ([theme['dark']] if isinstance(theme.get('dark'), dict) else []):
                for row in (part.get('obstacles') or {}).get('items', []) if isinstance(part.get('obstacles'), dict) else []:
                    if isinstance(row, (list, tuple)) and isinstance(row[0], int):
                        obstacles.add(row[0])
        text = open(os.path.join(SERVER, 'tools', 'areaplan_build.lua'), encoding='utf-8').read()
        for m in re.finditer(r'thicket = \{items = \{"ids:([0-9,]+)"', text):
            obstacles.update(int(v) for v in m.group(1).split(','))
        for m in re.finditer(r'obstacles = \{share = [0-9.]+, items = "ids:([0-9,]+)"', text):
            obstacles.update(int(v) for v in m.group(1).split(','))
        self.obstacles = obstacles
        self.core = set()
        for a in areas:
            self.core.update(a['res']['tiles'])
        self.road, self.carved = set(), set()
        self.both = False

    def family(self, k):
        t = self.tiles.get(k)
        return self.fam.get(t['ground']) if t else None

    def cost(self, k):
        """None: the road may not pass; else the step cost (land and frames 1, the rock of an area 4)"""
        if k in self.road:
            return 1
        t = self.tiles.get(k)
        if t is None or k in self.walk or (k[0], k[1], k[2] - 1) in self.walk or t['ground'] in SPECIAL:
            return None
        f = self.fam.get(t['ground'])
        if f in self.no_carve or (f is None and t['ground'] in self.water_ids):
            return None
        if any(i not in self.border_ids and i not in self.obstacles for i, _a in t['items']):
            return None
        return 4 if k in self.core else 1

    def path(self, src, goal, box):
        """the cheapest 4-way road from a tile of src to a tile of goal inside box: [tiles to carve], [] when they touch,
        None when no road fits"""
        import heapq
        x1, y1, x2, y2 = box
        edge = sorted(t for t in src if any((t[0] + dx, t[1] + dy, t[2]) not in self.walk for dx, dy in D4))
        dist = {t: 0 for t in edge}
        prev = {}
        heap = [(0, t) for t in edge]
        heapq.heapify(heap)
        while heap:
            d, t = heapq.heappop(heap)
            if d > dist.get(t, 1 << 30):
                continue
            for dx, dy in D4:
                n = (t[0] + dx, t[1] + dy, t[2])
                if not (x1 <= n[0] <= x2 and y1 <= n[1] <= y2) or n in src:
                    continue
                if n in goal:
                    out = []
                    while t not in src:
                        out.append(t)
                        t = prev[t]
                    return out[::-1]
                c = self.cost(n)
                if c is None:
                    continue
                if d + c < dist.get(n, 1 << 30):
                    dist[n] = d + c
                    prev[n] = t
                    heapq.heappush(heap, (d + c, n))
        return None

    def carve(self, k, grounds):
        t = self.tiles[k]
        t['ground'] = grounds[(k[0] * 7919 + k[1] * 104729) % len(grounds)]
        t['items'] = []
        t['flags'] = 0
        self.walk.add(k)
        self.road.add(k)
        if k in self.core:
            self.carved.add(k)

    def roads(self, ci, rec, fam, Wn):
        """the roads of one continent: from the city to every hunt next to it on the grid, and along every hunt graph
        edge; 2 tiles wide; a road that finds no way is a warning (the hunts stay joined by their caves)"""
        z0 = rec['z']
        lay = rec['layout']
        grounds = [row[0] for row in self.families[fam]['grounds'] if isinstance(row[0], int)]
        by_id = {a['id']: a for a in self.areas}
        cres = by_id[rec['city']]['res']
        bld = set()
        for r in cres['buildings']:
            bld.update(r['foot'])
            bld.update(r['outside'])
            bld.update(r['reach'])
        def rim(area_id):
            """the outer rim of an area on the surface floor: its tiles that are not walkable and touch the land"""
            at = by_id[area_id]['res']['tiles']
            return {t for t in at if t[2] == z0 and t not in self.walk
                    and any((t[0] + dx, t[1] + dy, t[2]) not in at for dx, dy in D4)}
        city = ('city', {t for t in cres['walk'] if t[2] == z0 and t not in bld}, lay['city_box'], rec['city'])
        hunts = [(h['id'], {t for t in by_id[h['id']]['res']['walk'] if t[2] == z0}, lay['hunt_boxes'][i], h['id'])
                 for i, h in enumerate(rec['hunts'])]
        pairs = [(city, hunts[i]) for i, sl in enumerate(lay['slots'])
                 if abs(sl[0] - lay['city'][0]) + abs(sl[1] - lay['city'][1]) == 1]
        pairs += [(hunts[a], hunts[b]) for a, b in rec['edges']]
        out = []
        for (_na, sa, ba, ida), (_nb, sb, bb, idb) in pairs:
            box = (min(ba[0], bb[0]) - 12, min(ba[1], bb[1]) - 12, max(ba[2], bb[2]) + 12, max(ba[3], bb[3]) + 12)
            # walkable to walkable first (the two areas joined on foot); a walled area (a cave hunt) is met at its rim;
            # two walled areas get no road (it would join nothing)
            way, joined = None, (True, True)
            for ja, jb in ((True, True), (True, False), (False, True)):
                fa = sa if ja else rim(ida)
                fb = sb if jb else rim(idb)
                if fa and fb:
                    way = self.path(fa, fb, box)
                if way is not None:
                    joined = (ja, jb)
                    break
            if way is None:
                if sa and sb and self.path(rim(ida), rim(idb), box) is None:
                    Wn('road %s - %s: no way through the land' % (ida, idb))
                else:
                    out.append(dict(between=[ida, idb], family=fam, tiles=0, joined=[False, False], path=[]))
                continue
            ends = (sa if joined[0] else set()) | (sb if joined[1] else set())
            cut = []
            for i, k in enumerate(way):
                cut.append(k)
                a = way[i - 1] if i else k
                b = way[i + 1] if i + 1 < len(way) else k
                side = (1, 0) if (a[0] == b[0] and a[1] != b[1]) else (0, 1)
                s2 = (k[0] + side[0], k[1] + side[1], k[2])
                if s2 not in ends and self.cost(s2) is not None:
                    cut.append(s2)
            for k in cut:
                if k not in self.road:
                    self.carve(k, grounds)
            out.append(dict(between=[ida, idb], family=fam, tiles=len(set(cut)), joined=list(joined),
                            path=[list(way[0]), list(way[-1])] if way else []))
        return out

    def edge(self, f, g):
        """the piece set an f tile carries next to a g tile: the higher family's edge on the lower tile by its rule;
        with `both` (a campaign world, O974) a higher family with no edge toward the lower one takes the lower
        family's edge on its own tile, so no two families meet with a plain cut where either has pieces"""
        zf, zg = self.z.get(f, 0), self.z.get(g, 0)
        if zg > zf:
            rule = self.rules.get(g) or {}
            return self.pieces.get(rule.get(f) or rule.get('*'))
        if self.both and zg < zf and f not in self.water_fams:   # O980: water never takes a land's edge
            mine = self.rules.get(f) or {}
            if self.pieces.get(mine.get(g) or mine.get('*')):
                return None
            rule = self.rules.get(g) or {}
            return self.pieces.get(rule.get(f) or rule.get('*'))
        return None

    def bordered(self, f, g):
        """True when two families meet with an edge one way or the other"""
        return bool(self.edge(f, g) or self.edge(g, f))

    def lay(self, k):
        """the border pieces of one land, frame or road tile: of every higher family round it, by its rule"""
        t = self.tiles[k]
        f = self.fam.get(t['ground'])
        if f is None:
            return
        keep = [(i, a) for i, a in t['items'] if i not in self.border_ids]
        hi = {}
        for dx, dy in C.D8:
            g = self.family((k[0] + dx, k[1] + dy, k[2]))
            if g and g != f and self.edge(f, g):
                hi.setdefault(g, set()).add((dx, dy))
        pieces, seen = [], set()
        for g in sorted(hi, key=lambda g_: (self.z[g_], g_)):
            ps = self.edge(f, g)
            on = hi[g]
            names = MR.border_pieces((0, -1) in on, (1, 0) in on, (0, 1) in on, (-1, 0) in on, (1, -1) in on,
                                     (-1, -1) in on, (1, 1) in on, (-1, 1) in on)
            for nm in names:
                i = ps.get(nm)
                if i is not None and i not in seen:
                    seen.add(i)
                    pieces.append((i, {}))
        t['items'] = pieces + keep

    def borders(self, conts, every):
        """lay the border pieces: of every land and frame tile of the surface floors (every, the blend) or only of the
        roads and the land and frame tiles round them"""
        todo = set(self.road)
        for k in self.road:
            for dx, dy in C.D8:
                n = (k[0] + dx, k[1] + dy, k[2])
                if n in self.tiles and n not in self.core:
                    todo.add(n)
        if every:
            zs = {rec['z'] for rec in conts}
            rects = [(rec['layout']['rect'], rec['z']) for rec in conts]
            for k in self.tiles:
                if k[2] in zs and k not in self.core and any(r[0] <= k[0] <= r[2] and r[1] <= k[1] <= r[3] and z == k[2]
                                                             for r, z in rects):
                    todo.add(k)
        for k in sorted(todo):
            self.lay(k)

    def sweep(self, client_pair, everywhere=False):
        """the border pieces of an area's own tiles round a carved rock tile that lost their ground (the audit's
        ORPHAN_BORDER, its own fix: the piece goes) -> how many are left; `everywhere` looks at every border piece
        of the map off the roads (a campaign that opened the rock rims of its areas)"""
        near = set()
        if everywhere:
            near = {k for k, t in self.tiles.items()
                    if k not in self.road and any(i in self.border_ids for i, _a in t['items'])}
        for k in self.carved:
            for dx, dy in C.D8:
                n = (k[0] + dx, k[1] + dy, k[2])
                if n in self.core and n not in self.road and any(i in self.border_ids for i, _a in self.tiles[n]['items']):
                    near.add(n)
        left = 0
        for _round in range(3):
            if not near:
                return 0
            # an orphan piece depends on its 8 neighbours only (map_tile_rules.PIECE_SIDES): the pieces and the ring
            # round them are enough, the whole map is not written out (O974)
            r = 1 if everywhere else 3
            sub = {}
            for k in near:
                for dx in range(-r, r + 1):
                    for dy in range(-r, r + 1):
                        n = (k[0] + dx, k[1] + dy, k[2])
                        if n in self.tiles:
                            sub[n] = self.tiles[n]
            found = [(c, tuple(p), i) for c, p, i in area_audit(dict(tiles=sub, frame={}), client_pair)
                     if c == 'ORPHAN_BORDER' and tuple(p) in near]
            if not found:
                return 0
            for _c, pos, ids_text in found:
                pid = int(ids_text.split(',')[0])
                t = self.tiles[pos]
                t['items'] = [it for it in t['items'] if it[0] != pid]
            left = len(found)
            near = {pos for _c, pos, _i in found}
        return left


# ---- NPCs
def _txt(en, pt):
    return dict(en=en, pt=pt)


def npc_words(role, rec, extra):
    """the job, greeting and farewell of a role, English and pt-BR"""
    c = rec['name']
    W = {
        'temple': (_txt('I keep the altar of %s. Ask me to {heal} you, or about the {town}.' % c,
                        'Eu guardo o altar de %s. Peça uma {cura}, ou pergunte sobre a {cidade}.' % c),
                   _txt('Hello, |PLAYERNAME|. I am the priest of %s. Say {heal} and I heal you, or {town} to hear about this place.' % c,
                        'Olá, |PLAYERNAME|. Eu sou o sacerdote de %s. Diga {cura} e eu curo você, ou {cidade} para saber deste lugar.' % c),
                   _txt('Walk in the light, |PLAYERNAME|.', 'Ande na luz, |PLAYERNAME|.')),
        'shop': (_txt('I sell what keeps you alive out there. Ask for a {trade}.',
                      'Vendo o que te mantém vivo lá fora. Peça uma {troca}.'),
                 _txt('Hello, |PLAYERNAME|. I sell potions and tools. Say {trade} to buy.',
                      'Olá, |PLAYERNAME|. Eu vendo poções e ferramentas. Diga {troca} para comprar.'),
                 _txt('Come back before the flasks run dry.', 'Volte antes que os frascos sequem.')),
        'banker': (_txt('I keep the gold of %s. Ask to {open} your account, or for your {balance}.' % c,
                        'Eu guardo o ouro de %s. Peça para {abrir} sua conta, ou seu {saldo}.' % c),
                   _txt('Hello, |PLAYERNAME|. I am the banker. Say {open} to deposit, withdraw or send gold.',
                        'Olá, |PLAYERNAME|. Eu sou o banqueiro. Diga {abrir} para depositar, sacar ou enviar ouro.'),
                   _txt('Your gold sleeps safe.', 'Seu ouro dorme seguro.')),
        'travel': (_txt('I carry souls from temple to temple. Name a land: %s.' % extra,
                        'Levo almas de templo em templo. Diga uma terra: %s.' % extra),
                   _txt('Greetings, |PLAYERNAME|. Where shall I take you? %s.' % extra,
                        'Saudações, |PLAYERNAME|. Para onde devo te levar? %s.' % extra),
                   _txt('Safe roads.', 'Boa viagem.')),
        'tproom': (_txt('I watch the portals of %s. Ask about the {hunts}, the {quest} or the {hall}.' % c,
                        'Eu vigio os portais de %s. Pergunte sobre as {caças}, a {missão} ou o {salão}.' % c),
                   _txt('Welcome, |PLAYERNAME|. Every portal here goes somewhere. Ask about the {hunts}.',
                        'Bem-vindo, |PLAYERNAME|. Cada portal aqui vai a algum lugar. Pergunte sobre as {caças}.'),
                   _txt('Mind which portal you take.', 'Cuidado com o portal que escolher.')),
        'guide': (_txt('I tell newcomers where things are: the {bank}, the {shops}, the {travel}, the {quest}, the {hunts}.',
                       'Conto aos recém-chegados onde as coisas ficam: o {banco}, as {lojas}, a {viagem}, a {missão}, as {caças}.'),
                  _txt('Welcome to %s, |PLAYERNAME|. Lost? Ask me about the {bank}, the {shops} or the {hunts}.' % c,
                       'Bem-vindo a %s, |PLAYERNAME|. Perdido? Pergunte sobre o {banco}, as {lojas} ou as {caças}.' % c),
                  _txt('May the roads be kind.', 'Que as estradas sejam gentis.')),
    }
    W['supplier'] = W['shop']
    return W[role]


def shop_goods(kind, level):
    """the shop_buyable rows of a shop: the Apothecary's potions up to the continent's lowest hunting level (at least the
    level-free ones), and its basics for the general shop"""
    goods = apothecary_goods()
    pots = [g for g in goods.values() if 'potion' in g[1] and g[3] <= max(0, level)]
    basics = [g for g in goods.values() if 'potion' not in g[1]]
    rows = pots + (basics if kind == 'general' else [])
    return [dict(name=g[1], id=g[0], price=g[2]) for g in sorted(rows, key=lambda g: (g[2], g[0]))]


def place_npcs(spec, conts, areas, tiles, walk, feat, travel, E):
    """the NPCs of every continent: the temple's priest, a shopkeeper per shop, the banker in the depot, the travel NPC in
    the temple (more than one continent), the keeper of the teleport room, and in the NPC hall a guide and a supplier.
    Names of the theme in our words (or the spec's), never one of our NPC lists; each stands on a bare walkable tile
    whose loss keeps its neighbours joined"""
    taken = set(C.npcs())
    by_id = {a['id']: a for a in areas}
    used = set()
    out = []

    def name_for(base, rec):
        n = base
        k = 2
        while n.lower() in taken:
            n = '%s of %s' % (base, rec['name']) if k == 2 else '%s of %s %d' % (base, rec['name'], k)
            k += 1
        taken.add(n.lower())
        return n

    def spot(cands):
        for t in cands:
            if t and tuple(t) in walk and tuple(t) not in used and plain(tiles, tuple(t)) and PC._simple(walk, tuple(t)):
                return tuple(t)
        return None

    for ci, rec in enumerate(conts):
        cont = spec['continents'][ci]
        names = dict(NPC_NAMES[rec['theme']], **(cont.get('npcs') or {}))
        shops = names['shop'] if isinstance(names['shop'], list) else [names['shop']]
        cres = by_id[rec['city']]['res']
        lo = min(h['level'][0] for h in rec['hunts'])
        dests = [dict(name=o['name'], id=o['id'], words=sorted({o['name'].lower(), o['id']}), x=o['temple'][0],
                      y=o['temple'][1], z=o['temple'][2]) for o in conts if o is not rec]

        def add(role, base, at, **data):
            if at is None:
                E('%s: no free tile for the %s NPC' % (rec['id'], role))
                return
            used.add(at)
            extra = ', '.join('{%s}' % d['name'] for d in dests)
            job, greet, bye = npc_words(role, rec, extra)
            look, colours = npc_look(role, rec['theme'], {(n['look'], tuple(n['colours'])) for n in out})
            out.append(dict(role=role, name=name_for(base, rec), cont=rec['id'], continent=rec['name'], at=list(at),
                            look=look, colours=colours, job=job, greet=greet,
                            farewell=bye, **data))

        def inside(r):
            return sorted((t for t in r['foot'] if t not in r['walls'] and t not in r['door']),
                          key=lambda t: (t[1], t[0]))
        for r in cres['buildings']:
            if r['kind'] == 'temple':
                add('temple', names['temple'], spot([r['npc']] + inside(r)))
        si = 0
        for r in cres['buildings']:
            if r['kind'] == 'shop':
                kind = 'general' if si % 2 == 0 else 'potions'
                add('shop', shops[si % len(shops)], spot([r['npc']] + inside(r)), goods=shop_goods(kind, lo))
                si += 1
        for r in cres['buildings']:
            if r['kind'] == 'depot':
                add('banker', names['banker'], spot([r['npc']] + inside(r)))
        if dests:
            add('travel', names['travel'], spot([rec['travel_npc']] + list(reversed(rec['temple_inner']))),
                destinations=dests, cost=spec.get('travel_cost', 0))
        tp = cres['zrect']['tproom']
        land_ = rec['landing']
        near_portal = {(p['at'][0] + dx, p['at'][1] + dy, p['at'][2]) for p in rec['tp_portals']
                       for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        cands = sorted((t for t in cres['walk'] if t[2] == tp[4] and tp[0] <= t[0] <= tp[2] and tp[1] <= t[1] <= tp[3]
                        and max(abs(t[0] - land_[0]), abs(t[1] - land_[1])) >= 2 and t not in near_portal),
                       key=lambda t: (-abs(t[1] - land_[1]), abs(t[0] - land_[0]), t[0], t[1]))
        hunts = [dict(name=h['name'], level=list(h['level'])) for h in rec['hunts']]
        add('tproom', names['tproom'], spot(cands), hunts=hunts,
            quest=rec['quest']['name'] if rec.get('quest') else None, hall=rec['hall']['name'] if rec.get('hall') else None)
        if rec.get('hall'):
            hres = by_id[rec['hall']['id']]['res']
            hz = hres['zrect']['hall']
            ex = tuple(hres['exit']['at']) if hres.get('exit') else None
            arr = tuple(hres['arrival'])
            bad = {(q[0] + dx, q[1] + dy, q[2]) for q in (ex, arr) if q for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
            c = ((hz[0] + hz[2]) // 2, (hz[1] + hz[3]) // 2)
            hc = sorted((t for t in hres['walk'] if t[2] == hz[4] and hz[0] <= t[0] <= hz[2] and hz[1] <= t[1] <= hz[3]
                         and t not in bad), key=lambda t: (t[1], abs(t[0] - c[0]), t[0]))
            add('guide', names['guide'], spot(hc))
            add('supplier', names['supplier'], spot([t for t in hc if max(abs(t[0] - out[-1]['at'][0]),
                                                                          abs(t[1] - out[-1]['at'][1])) >= 3]),
                goods=shop_goods('general', 0))
    return out


def npc_slug(name):
    return 'world_' + ''.join(c if c.isalnum() else '_' for c in name.lower()).strip('_')


def _xattr(v):
    return v.replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;')


def npc_xml(n, world_name):
    goods = n.get('goods')
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<!-- %s: the %s of %s in the generated world "%s" (server/tools/world_gen.py, O860). The talk is'
             % (n['name'], n['role'], n['continent'], world_name),
             '     data/npc/scripts/chaos_world_npc.lua; the greeting below is the English one, the script swaps it for the',
             '     player\'s language. -->',
             '<npc name="%s" script="%s.lua" walkinterval="0" floorchange="0">' % (_xattr(n['name']), npc_slug(n['name'])),
             '\t<health now="100" max="100" />',
             '\t<look type="%d" head="%d" body="%d" legs="%d" feet="%d" addons="0" />' % ((n['look'],) + tuple(n['colours'])),
             '\t<parameters>']
    if goods:
        lines.append('\t\t<parameter key="module_shop" value="1" />')
    lines += ['\t\t<parameter key="message_greet" value="%s" />' % _xattr(n['greet']['en']),
              '\t\t<parameter key="message_farewell" value="%s" />' % _xattr(n['farewell']['en']),
              '\t\t<parameter key="message_walkaway" value="%s" />' % _xattr(n['farewell']['en'])]
    if goods:
        lines.append('\t\t<parameter key="shop_buyable" value="%s" />'
                     % _xattr(';'.join('%s,%d,%d' % (g['name'], g['id'], g['price']) for g in goods)))
    lines += ['\t</parameters>', '</npc>']
    return '\n'.join(lines) + '\n'


def npc_script(n):
    data = {k: n[k] for k in ('role', 'name', 'continent', 'job', 'greet', 'farewell') if k in n}
    role = 'shop' if n['role'] == 'supplier' else n['role']
    data['role'] = role
    for k in ('destinations', 'cost', 'hunts', 'quest', 'hall'):
        if n.get(k) is not None:
            data[k] = n[k]
    return ('-- %s: the %s of %s (generated by server/tools/world_gen.py, O860). The talk is shared:\n'
            '-- chaos_world_npc.lua (server/tools/areaplan/world/lua/world_npc.lua), in this NPC\'s own Lua state.\n'
            'WORLD_NPC = %s\n'
            'dofile("data/npc/scripts/chaos_world_npc.lua")\n') % (n['name'], n['role'], n['continent'], PC.lua_value(data))


def npc_spawn_xml(npcs):
    return PC.spawn_xml([], None, [dict(name=n['name'], x=n['at'][0], y=n['at'][1], z=n['at'][2]) for n in npcs], set())


def quest_script(world):
    rows = {}
    for rec in world['conts']:
        q = rec.get('quest')
        if not q:
            continue
        r = q['reward']
        rows[q['aid']] = dict(name=q['name'], storage=q['storage'], gold=r['gold'], experience=r['experience'],
                              items=[dict(id=i, count=c) for i, c, _n in r['items']], message=q['message'])
    if not rows:
        return None
    text = open(os.path.join(LUA_DIR, 'world_quest.lua'), encoding='utf-8').read()
    head = '-- GENERATED by server/tools/world_gen.py (O860) for the world "%s" (%s, seed %d).\n' % (
        world['spec']['name'], world['spec']['id'], world['spec']['_seed'])
    return head + text.replace('local QUESTS = {} -- @QUESTS@', 'local QUESTS = ' + PC.lua_value(rows), 1)


# ================================================================================================= the world
def build_world(spec, seed=None, profile=None, client_pair=None, items_xml=None, log=print, progress=None):
    """progress (O856, the editor's New world dialog): called as progress(cont, conts, stage, k, n, area_id) before each area
    compiles (stage city, sewer, hunt or link) and again with stage merge; it changes nothing of the world"""
    step = progress or (lambda *_a: None)
    errs = spec_errors(spec)
    if errs:
        raise WorldError('the world spec has errors:\n' + '\n'.join(errs))
    if spec.get('campaign') is not None:      # O962: campaign mode; a spec without it never goes there
        import world_campaign as WC
        return WC.build_campaign(spec, seed=seed, profile=profile, client_pair=client_pair, items_xml=items_xml, log=log,
                                 progress=progress)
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
    feat = features_of(spec)
    cat = C.catalogue(client_pair=client_pair)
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
        under = [k for k in ('hall', 'quest') if feat[{'hall': 'npc_hall', 'quest': 'quests'}[k]]]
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
        step(ci, len(spec['continents']), 'sewer', 1, 1 + len(under), cont['id'] + '_sewer')
        splan, sres = compile_or_fail(sewer_plan(cont, sorigin, sb, sub_seed(spec['_seed'], cont['id'] + ':sewer'), band0,
                                                 mons0), client_pair, log,
                                      tries=(lambda p: dict(p, spawns=[]),))
        areas.append(dict(id=splan['id'], kind='sewer', cont=ci, res=sres, plan=splan))
        below = (grate[0], grate[1], z0 + 1)
        if below not in sres['walk'] or not free(sres['tiles'], below):
            raise WorldError('%s: the sewer grate %s has no bare walkable tile under it' % (splan['id'], grate))
        rec['grate'] = dict(hole=grate, ladder=below, city=cplan['id'], sewer=splan['id'])
        rec['joints'] = [(cres, grate, sres, below)]
        # ---- O860: the NPC hall and the quest room, one floor under everything else of the continent (the sewer and
        # the link caves lie above it), under the city; the teleport room's portals lead there, their exits back
        zu = z0 + cont['hunts'].get('floors', 1) + 1
        cbx = lay['city_box']
        rec['hall'] = rec['quest'] = None
        for k_, part in enumerate(under):
            prng = random.Random(sub_seed(spec['_seed'], '%s:%s' % (cont['id'], part)))
            pb, g = biome_for(theme, cont, cat, client_pair, part, prng)
            rec['gaps'] += g
            if part == 'hall':
                origin = dict(x=cbx[0] + 2, y=cbx[1] + 2, z=zu)
                pplan = hall_plan(cont, origin, pb, sub_seed(spec['_seed'], cont['id'] + ':hall'), landing)
                tries = ()
            else:
                origin = dict(x=cbx[0] + 2, y=cbx[1] + 2 + HALL_SIZE[1] + 16, z=zu)
                qband = level_bands(cont['hunts']['level'][0], cont['hunts']['level'][1], cont['hunts']['count'])[0]
                qmons = pick_monsters(qband, cont['hunts'].get('words', theme['words']), prng)
                pplan = quest_plan(cont, origin, pb, sub_seed(spec['_seed'], cont['id'] + ':quest'), qband, qmons, landing,
                                   '%s_world_quest' % cont['id'])
                tries = (lambda p: dict(p, spawns=[]),)
            step(ci, len(spec['continents']), 'sewer', 2 + k_, 1 + len(under), pplan['id'])
            pplan, pres_ = compile_or_fail(pplan, client_pair, log, tries)
            areas.append(dict(id=pplan['id'], kind=part, cont=ci, res=pres_, plan=pplan))
            if part == 'hall':
                rec['hall'] = dict(id=pplan['id'], name=pplan['name'], arrival=list(pres_['arrival']), biome=pplan['biome'])
            else:
                rec['quest'] = quest_record(cont, ci, theme, pplan, pres_, cat['items']['chest'])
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
                             kind=cat['biomes'][hb]['kind'], features=not art_on(theme, cont, cat, client_pair))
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
        pick = blend_picker(tiles, areas, ci, z0, rec, spec['_seed']) if feat['blend'] else None
        if spec.get('land', 'fill') == 'fill':
            for y in range(y1, y2 + 1):
                for x in range(x1, x2 + 1):
                    d = min(x - x1, x2 - x, y - y1, y2 - y)
                    s = (x - x1) + (y - y1) if min(x - x1, x2 - x) > min(y - y1, y2 - y) else (y - y1) * 3 + (x - x1)
                    if d < coast * (0.15 + 0.7 * nz(s)):
                        continue
                    k = (x, y, z0)
                    if k not in tiles:
                        tiles[k] = dict(ground=g, items=[], flags=0) if pick is None else pick(x, y)
                        owner[k] = city_ai
                        land += 1
        rec['land_ground'] = g
    # O860: the roads on the surface (city to its nearest hunts, hunt to hunt along the graph) and the borders of the land
    surf = Surface(tiles, walk, areas, client_pair)
    for ci, rec in enumerate(conts):
        rec['roads'] = []
        if feat['roads']:
            fam = road_family(THEMES[rec['theme']], spec['continents'][ci], cat, client_pair)
            rec['roads'] = surf.roads(ci, rec, fam, Wn)
    if feat['roads'] or feat['blend']:
        surf.borders(conts, every=feat['blend'])
        left = surf.sweep(client_pair)
        if left:
            Wn('surface: %d border piece(s) left without their ground after the roads' % left)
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
        kind_of = {h['id']: 'hunt' for h in rec['hunts']}
        kind_of[rec['grate']['sewer']] = 'sewer'
        for key, kind in (('quest', 'quest'), ('hall', 'npc_hall')):
            if rec.get(key):
                targets.append((rec[key]['id'], tuple(rec[key]['arrival'])))
                kind_of[rec[key]['id']] = kind
        placed = []
        for name, dest in targets:
            t = next((s for s in spots if all(max(abs(s[0] - p[0]), abs(s[1] - p[1])) >= 2 for p in placed)
                      and PC._simple(walk, s)), None)
            if t is None:
                E('%s: the teleport room has no free tile for the portal to %s' % (rec['city'], name))
                continue
            placed.append(t)
            tiles[t]['items'].append((PORTAL, {'tele': dest}))
            portals.append(dict(cont=rec['id'], kind=kind_of[name], at=list(t), to=list(dest), target=name))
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
        towns.append((ci + 1, town_name(rec['name']), rec['temple']))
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
    # O860: the NPCs of every city, the teleport room and the NPC hall
    npcs = place_npcs(spec, conts, areas, tiles, walk, feat, travel, E) if feat['npcs'] else []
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
    for rec in conts:
        q = rec.get('quest')
        if q and not any(i == q['chest_item'] and a.get('aid') == q['aid'] for i, a in tiles[tuple(q['chest'])]['items']):
            E('%s: the quest chest at %s lost its action id %d' % (rec['id'], q['chest'], q['aid']))
    world = dict(spec=spec, tiles=tiles, walk=walk, owner=owner, areas=areas, conts=conts, houses=houses, house_of=house_of,
                 doors=doors, towns=towns, portals=portals, travel=travel, qa=qa, gaps=gaps, ids=ids, land=land,
                 client_pair=client_pair, features=feat, npcs=npcs,
                 door_ids=set().union(*[r['door_ids'] for a in areas for r in a['res']['buildings']] or [set()]))
    return world


# ================================================================================================= audits
def audit_world(world, otbm_path, houses_path, log=print):
    """the map tile audit and the house audit over the written files -> {code: count}"""
    import audit_houses as AH
    import audit_map_plans as AMP
    import audit_map_tiles as A
    import otbm
    cfg = audit_cfg(world.get('client_pair'))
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
    if world.get('campaign'):
        import world_campaign as WC
        return WC.manifest_of(world)
    spec = world['spec']
    conts = []
    for rec in world['conts']:
        conts.append(dict(id=rec['id'], name=rec['name'], theme=rec['theme'], z=rec['z'], town=rec['town'],
                          rect=list(rec['layout']['rect']), city=rec['city'], temple=list(rec['temple']),
                          landing=list(rec['landing']), sewer=rec['grate'], hunts=rec['hunts'],
                          graph=[[rec['hunts'][a]['id'], rec['hunts'][b]['id']] for a, b in rec['edges']],
                          links=rec['links'], tp_portals=rec['tp_portals'], travel_npc=rec['travel_npc'],
                          reach=rec.get('reach'), foot_connected=rec.get('foot_connected'), art_gaps=sorted(set(rec['gaps'])),
                          land_ground=rec['land_ground'], quest=rec.get('quest'), hall=rec.get('hall'),
                          roads=rec.get('roads', [])))
    areas = [dict(id=a['id'], kind=a['kind'], continent=world['conts'][a['cont']]['id'], biome=a['plan']['biome'],
                  origin=list(a['res']['origin']), size=a['plan']['size'], floors=a['plan']['floors'], level=a['plan']['level'],
                  tiles=len(a['res']['tiles']), walkable=len(a['res']['walk']),
                  warnings=[m for l, m in a['res']['qa'] if l == 'WARN'][:6]) for a in world['areas']]
    return dict(schema=SCHEMA_ID, id=spec['id'], name=spec['name'], seed=spec['_seed'], continents=conts, areas=areas,
                houses=[dict(h, entry=list(h['entry'])) for h in world['houses']],
                towns=[dict(id=t[0], name=t[1], temple=list(t[2])) for t in world['towns']],
                travel=world['travel'], tiles=len(world['tiles']), walkable=len(world['walk']), land_tiles=world['land'],
                gaps=world['gaps'], qa=[dict(level=l, message=m) for l, m in world['qa']],
                features=world.get('features'), client_pair=world.get('client_pair'),
                npcs=[{k: v for k, v in n.items() if k not in ('job', 'greet', 'farewell')} for n in world.get('npcs', [])])


def notes_text(world):
    if world.get('campaign'):
        import world_campaign as WC
        return WC.notes_text(world)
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
        for n in world.get('npcs', []):
            if n['cont'] == rec['id']:
                L.append('NPC %s (%s) at %d,%d,%d' % (n['name'], n['role'], n['at'][0], n['at'][1], n['at'][2]))
        if rec.get('hall'):
            L.append('NPC hall %s, arrival %s' % (rec['hall']['id'], ','.join(map(str, rec['hall']['arrival']))))
        q = rec.get('quest')
        if q:
            L.append('quest "%s": chest %s, action id %d, storage %d, level %d-%d' % (
                q['name'], ','.join(map(str, q['chest'])), q['aid'], q['storage'], q['level'][0], q['level'][1]))
        for r in rec.get('roads', []):
            L.append('road %s - %s (%s, %d tiles)' % (r['between'][0], r['between'][1], r['family'], r['tiles']))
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
        texts = [a['res']['spawn_xml'] for a in world['areas']]
        if world.get('npcs'):
            texts.append(npc_spawn_xml(world['npcs']))
        f.write(merged_spawns(texts))
    paths['house'] = os.path.join(out_dir, house_name)
    with open(paths['house'], 'w') as f:
        f.write(house_xml(world['houses']))
    ET.parse(paths['house'])
    ET.parse(paths['spawn'])
    # O860: the NPC files (data/npc/ and data/npc/scripts/ of the server) and the quest script (data/scripts/)
    if world.get('npcs'):
        nd = os.path.join(out_dir, 'npc')
        os.makedirs(os.path.join(nd, 'scripts'), exist_ok=True)
        paths['npcs'] = []
        for npc in world['npcs']:
            xp = os.path.join(nd, npc['name'] + '.xml')
            with open(xp, 'w', encoding='utf-8') as f:
                f.write(npc_xml(npc, world['spec']['name']))
            ET.parse(xp)
            with open(os.path.join(nd, 'scripts', npc_slug(npc['name']) + '.lua'), 'w', encoding='utf-8') as f:
                f.write(npc_script(npc))
            paths['npcs'].append(xp)
        with open(os.path.join(LUA_DIR, 'world_npc.lua'), encoding='utf-8') as f:
            shared = f.read()
        paths['npc_lib'] = os.path.join(nd, 'scripts', 'chaos_world_npc.lua')
        with open(paths['npc_lib'], 'w', encoding='utf-8') as f:
            f.write(shared)
    qs = quest_script(world)
    if qs:
        qd = os.path.join(out_dir, 'scripts', 'chaos_world')
        os.makedirs(qd, exist_ok=True)
        paths['quests'] = os.path.join(qd, wid + '_quests.lua')
        with open(paths['quests'], 'w', encoding='utf-8') as f:
            f.write(qs)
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
    if world.get('campaign'):
        import world_campaign as WC
        paths['campaign'] = WC.write_campaign(world, out_dir)
    return paths, data


def print_summary(world, log=print):
    if world.get('campaign'):
        import world_campaign as WC
        return WC.print_summary(world, log)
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
    if world.get('campaign'):      # O1145: the maps the owner sent from the Forge
        import world_extras
        try:
            world_extras.join(world, paths, log=log)
        except world_extras.ExtraError as e:
            print('ERROR sent maps: %s' % e)
            return 1
        import world_fixed      # O1290: the Memorial's plaza, the Chronicle's areas, the Idle Hall
        try:
            world_fixed.join(world, paths, log=log)
        except world_fixed.FixedError as e:
            print('ERROR fixed areas: %s' % e)
            return 1
    print_summary(world, log)
    for k in sorted(paths):
        if isinstance(paths[k], list):
            print('wrote %d NPC files under %s' % (len(paths[k]), os.path.dirname(paths[k][0]) if paths[k] else '-'))
        else:
            print('wrote %s' % paths[k])
    return 1 if any(l == 'ERROR' for l, _m in world['qa']) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
