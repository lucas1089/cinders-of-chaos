#!/usr/bin/env python3
"""Tests of the world learner (O854, server/README.md "World learner (O854)"): world_learn.py on a synthetic world
(audit_map_synth): a city with a temple, houses, streets, a depot and a sewer grate; a sewer under it; a forest, a deep
lake, a river and a pond, lava, a swamp, a mountain, a road; a surface hunt, a cave hunt over two floors (rooms, a corridor, a
dead end) reached by a hole and a ladder, a sewer hunt; a teleport from the cave to the surface hunt. Checks the region
classes, the floors, the links and the region classes they join, the hunts and the hunt graph, the city numbers, the
terrain, the ids; the copy guard (no coordinate anywhere in the profile, no position field, no nested list); the same
bytes twice; the shipped default profile passes the validator and has every key a learned profile has.

usage: python3 -I server/tools/world_learn_test.py
"""
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools', 'map'))

import audit_map_synth as S  # noqa: E402
import world_learn as L  # noqa: E402

checks = fails = 0


def ok(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print('FAIL ' + what)


OX, OY = 40000, 40960          # chunk aligned; far above every id and count of the test
ITEMS = {
    100: dict(name='grass', group=1), 101: dict(name='cobblestone road', group=1), 102: dict(name='wooden floor', group=1),
    103: dict(name='cave floor', group=1), 104: dict(name='water', group=1, flags=1), 105: dict(name='shallow water', group=1),
    106: dict(name='lava', group=1), 107: dict(name='mountain', group=1, flags=1), 108: dict(name='stone floor', group=1),
    109: dict(name='swamp', group=1),
    200: dict(name='stone wall', flags=1, order=2), 201: dict(name='tree', flags=1), 202: dict(name='grass edge', order=1),
    210: dict(name='wooden door', group=13), 220: dict(name='depot'),
    300: dict(name='hole', flags=1 << 8), 301: dict(name='ladder'), 302: dict(name='sewer grate'),
    310: dict(name='magic forcefield', group=7),
}
T = {}


def put(x, y, z, items, **kw):
    T[(OX + x, OY + y, z)] = dict(items=list(items), **kw)


def P(x, y, z):
    return (OX + x, OY + y, z)


# ---- the surface: grass everywhere, 5 x 4 chunks
for y in range(128):
    for x in range(160):
        put(x, y, 7, [100])
# chunk (0, 0): the city, roads y 13-15 and x 14-16, eight houses of 6 x 6 with a door
for x in range(32):
    for y in (13, 14, 15):
        put(x, y, 7, [101])
for y in range(32):
    for x in (14, 15, 16):
        put(x, y, 7, [101])
houses = []
hid = 0
for x0 in (1, 7, 18, 24):
    for y0, door_dy, entry_dy in ((7, 5, 1), (16, 0, -1)):
        hid += 1
        for dx in range(6):
            for dy in range(6):
                put(x0 + dx, y0 + dy, 7, [102], house=hid, flags=1)
        put(x0 + 2, y0 + door_dy, 7, [102, 210], house=hid, flags=1)
        houses.append(dict(id=hid, name='House %d' % hid, entry=P(x0 + 2, y0 + door_dy + entry_dy, 7)))
put(13, 9, 7, [100, 220])
put(15, 14, 7, [101, 302])                         # sewer grate on the crossing
# chunk (1, 0): the temple, a protection zone of stone floor round the town's temple
for x in range(40, 52):
    for y in range(8, 20):
        put(x, y, 7, [108], flags=1)
TEMPLE = P(45, 13, 7)
# chunk (2, 0): forest; an edge piece along the lake shore
for x in range(64, 96):
    for y in range(32):
        if (x + y) % 3 == 0:
            put(x, y, 7, [100, 201])
for y in range(32):
    put(95, y, 7, [100, 202])
# chunks (3, 0) and (4, 0): a deep lake; a river of shallow water 3 wide south of it
for x in range(96, 160):
    for y in range(32):
        put(x, y, 7, [104])
for x in (100, 101, 102):
    for y in range(32, 128):
        put(x, y, 7, [105])
# chunk (1, 2): a pond of shallow water
for x in range(36, 60):
    for y in range(68, 92):
        put(x, y, 7, [105])
# chunk (1, 1): a road 6 wide
for x in range(32, 64):
    for y in range(40, 46):
        put(x, y, 7, [101])
# chunk (0, 3): lava; chunk (2, 3): swamp; chunk (4, 3): mountain
for x in range(6, 26):
    for y in range(102, 122):
        put(x, y, 7, [106])
for x in range(66, 94):
    for y in range(98, 126):
        put(x, y, 7, [109])
for x in range(128, 160):
    for y in range(96, 128):
        put(x, y, 7, [107])
# ---- floor 8 under the city: the sewer, stone floor with a water channel, a ladder up
for x in range(2, 30):
    for y in range(12, 17):
        put(x, y, 8, [105 if y == 14 else 108])
put(3, 13, 8, [108, 301])
# ---- floor 8 under chunks (0, 1) and (1, 1): a cave of two rooms, a corridor and a dead end
cave = set()
for x in range(4, 14):
    for y in range(36, 46):
        cave.add((x, y))
for x in range(30, 40):
    for y in range(36, 46):
        cave.add((x, y))
for x in range(14, 30):
    for y in (40, 41):
        cave.add((x, y))
for x in (8, 9):
    for y in range(46, 56):
        cave.add((x, y))
for x, y in cave:
    put(x, y, 8, [103])
put(10, 40, 7, [100, 300])            # a hole from the plain into room one
put(5, 37, 8, [103, 301])             # a ladder back up
put(36, 44, 8, [103, 300])            # a hole from room two to the deeper cave
# ---- floor 9: the deeper cave, a teleport to the surface hunt
for x in range(26, 46):
    for y in range(36, 56):
        put(x, y, 9, [103])
T[P(44, 54, 9)] = dict(items=[103, (310, {'tele': P(80, 60, 7)})])

spawn = []
def mon(name, x, y, z):
    spawn.append('<spawn centerx="%d" centery="%d" centerz="%d" radius="2"><monster name="%s" x="0" y="0" z="%d" spawntime="60" /></spawn>'
                 % (OX + x, OY + y, z, name, z))
for x in (70, 76, 82, 88):            # the surface hunt
    for y in range(40, 92, 6):
        mon('Wolf', x, y, 7)
for x, y in ((6, 38), (9, 41), (12, 44), (32, 38), (35, 41), (38, 44), (21, 40), (8, 52)):
    mon('Orc', x, y, 8)
for x in (30, 36, 42):
    for y in (40, 46, 52):
        mon('Demon', x, y, 9)
for x in (5, 11, 17, 23):
    mon('Rat', x, 14, 8)

tmp = tempfile.mkdtemp(prefix='o854_')
try:
    S.write_items(tmp, ITEMS)
    MAP = os.path.join(tmp, 'world.otbm')
    S.write_map(MAP, T, 'world-house.xml', towns=[(1, 'Town', TEMPLE)], spawn_file='world-spawn.xml')
    S.write_houses(os.path.join(tmp, 'world-house.xml'), houses)
    with open(os.path.join(tmp, 'world-spawn.xml'), 'w') as f:
        f.write('<?xml version="1.0"?>\n<spawns>\n' + '\n'.join(spawn) + '\n</spawns>\n')
    LEVELS = os.path.join(tmp, 'levels.csv')
    with open(LEVELS, 'w') as f:
        f.write('name,level\nwolf,20\norc,60\ndemon,150\nrat,5\n')
    OUT = os.path.join(tmp, 'p.json')
    buf = io.StringIO()
    code = L.main([MAP, '--items', tmp, '--monsters', LEVELS, '--out', OUT], out=buf)
    ok(code == 0, 'learn: exit 0 (%s)' % buf.getvalue()[-400:])
    prof = json.load(open(OUT))
    text = open(OUT).read()

    # ---- regions
    f7 = prof['regions']['per_floor']['7']
    for c in ('city', 'temple', 'forest', 'water_deep', 'water_shallow', 'lava', 'mountain', 'swamp', 'road', 'plain'):
        ok(c in f7, 'regions: floor 7 has %s (%s)' % (c, sorted(f7)))
    f8 = prof['regions']['per_floor']['8']
    ok(set(f8) == {'cave', 'sewer'}, 'regions: floor 8 is cave and sewer: %s' % f8)
    ok(set(prof['regions']['per_floor']['9']) == {'cave'}, 'regions: floor 9 is cave')
    ok(abs(sum(prof['regions']['shares'].values()) - 1) < 0.01, 'regions: shares sum to 1')
    land = prof['regions']['land']
    ok(land['count'] == 1 and land['largest'][0]['chunks'] == 18, 'regions: one land mass of 18 chunks (%s)' % land)
    # ---- floors
    fl = prof['floors']
    ok(set(fl['content']) == {'7', '8', '9'} and fl['content']['7'] > 0.9, 'floors: content %s' % fl['content'])
    ok(fl['under_surface'].get('city') == {'sewer': 1.0}, 'floors: a sewer under the city: %s' % fl['under_surface'])
    ok('cave' in fl['under_surface'].get('plain', {}) and 'cave' in fl['under_surface'].get('road', {}),
       'floors: caves under the plain and the road: %s' % fl['under_surface'])
    ok(fl['stack_depth'].get('2', 0) > 0 and fl['stack_depth'].get('0', 0) > 0.5, 'floors: stack depth %s' % fl['stack_depth'])
    # ---- links
    lk = prof['links']
    ok(lk['count'] == {'grate': 1, 'hole': 2, 'ladder': 2, 'teleport': 1}, 'links: kinds %s' % lk['count'])
    ok(lk['dead'] == 0, 'links: none dead')
    for j in ('city>sewer', 'sewer>city', 'plain>cave', 'cave>plain', 'cave>cave'):
        ok(j in lk['joins'], 'links: %s in the joins (%s)' % (j, sorted(lk['joins'])))
    ok(lk['joins_by_kind']['grate'] == {'city>sewer': 1.0}, 'links: the grate joins the city and the sewer')
    ok(set(lk['vertical']) == {'7>8', '8>7', '8>9', '9>7'}, 'links: floors joined %s' % lk['vertical'])
    ok(lk['teleport_cross_floor'] == 1.0 and lk['per_km2']['hole'] > 0, 'links: the teleport crosses floors, per km2')
    ok(abs(sum(lk['spacing'].values()) - 1) < 0.01, 'links: spacing histogram')
    # ---- hunts
    h = prof['hunts']
    ok(h['count'] == 3, 'hunts: three (surface, cave over two floors, sewer): %d' % h['count'])
    ok(h['floors'] == {'1': round(2 / 3, 4), '2': round(1 / 3, 4)}, 'hunts: one hunt spans two floors: %s' % h['floors'])
    ok(h['graph_degree'] == {'0': round(1 / 3, 4), '1': round(2 / 3, 4)},
       'hunts: the teleport joins the cave hunt and the surface hunt, the sewer stands alone: %s' % h['graph_degree'])
    ok(set(h['level_band']) == {'1-25', '150-200'} and h['level_band']['1-25'] > 0.6,
       'hunts: level bands (wolves 20, rats 5, the cave: 8 orcs of 60 and 9 demons of 150): %s' % h['level_band'])
    ok(h['loops'].get('0') == 1.0, 'hunts: no loop: %s' % h['loops'])
    ok(any(k != '0' for k in h['dead_ends']), 'hunts: a dead end in the cave: %s' % h['dead_ends'])
    ok(h['corridor_width'].get('2', 0) > 0 and h['corridor_width'].get('7+', 0) > 0.5, 'hunts: corridor widths %s' % h['corridor_width'])
    ok('64-128' in h['room_size'], 'hunts: the 10 x 10 rooms: %s' % h['room_size'])
    ok(h['temple_distance'] == {'0-25': 1.0}, 'hunts: temple distance %s' % h['temple_distance'])
    ok(h['entrances']['links'].get('0', 0) < 1 and h['entrances']['walk'].get('1', 0) > 0,
       'hunts: entrances %s' % h['entrances'])
    ok(h['monsters_per100']['n'] == 3 and h['pack_size'] == {'1': 1.0}, 'hunts: density and packs')
    ok('level_by_distance' in h and 'cave' in h['classes'], 'hunts: level by distance, classes %s' % h['classes'])
    # ---- cities
    c = prof['cities']
    ok(c['count'] == 1 and c['houses_per_city'] == {'5-10': 1.0}, 'cities: one city of 8 houses: %s' % c['houses_per_city'])
    ok(c['house_size'] == {'25-50': 1.0} and c['house_size_stats']['median'] == 36, 'cities: houses of 36 tiles')
    ok(c['street_width'] == {'3': 1.0}, 'cities: streets 3 wide: %s' % c['street_width'])
    ok(c['houses_per_street'] == {'4': 1.0}, 'cities: four houses a street: %s' % c['houses_per_street'])
    ok(c['temple_size']['median'] == 144 and c['depots_per_city']['median'] == 1, 'cities: temple %s, depots %s' % (
        c['temple_size'], c['depots_per_city']))
    ok(c['first_hunt_distance']['n'] == 1 and c['first_hunt_distance']['median'] < 25, 'cities: the first hunt is near')
    # ---- terrain
    t = prof['terrain']
    ok(t['water']['width'].get('3', 0) > 0 and t['water']['width'].get('12+', 0) > 0.5, 'terrain: river 3 wide, a lake: %s' % t['water']['width'])
    ok(0.2 < t['water']['shallow_share'] < 0.4 and t['water']['edge_piece_share'] > 0, 'terrain: shallow share, shore pieces')
    ok(t['lava']['blob_stats']['max'] == 400 and t['mountain']['tile_count'] == 1024, 'terrain: lava and mountain blobs')
    ok(t['forest']['trees'] > 300 and t['forest']['trees_per100']['forest'] > 30, 'terrain: forest %s' % t['forest'].get('trees_per100'))
    # ---- ids
    ids = prof['ids']
    ok(ids['plain']['families'].get('grass', 0) > 0.8 and ids['lava']['grounds'].get('106', 0) > 0.3,
       'ids: grass families on the plain, lava ids: %s' % ids['plain']['families'])
    ok('201' in ids['forest']['nature'] and '202' in ids['forest']['edges'], 'ids: trees and edge pieces of the forest')
    # ---- copy guard
    ok(L.problems(prof) == [], 'copy guard: the profile passes: %s' % L.problems(prof)[:3])
    leaks = []

    def scan(v, path):
        if isinstance(v, dict):
            for k, x in v.items():
                try:
                    if int(str(k).split('-')[0].rstrip('+')) >= OX - 1000:
                        leaks.append(path + '.' + str(k))
                except ValueError:
                    pass
                scan(x, path + '.' + str(k))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                scan(x, '%s[%d]' % (path, i))
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and v >= OX - 1000:
            leaks.append('%s=%s' % (path, v))
    scan(prof, 'p')
    ok(not leaks, 'copy guard: no coordinate in the profile: %s' % leaks[:5])
    ok(str(OX) not in text and str(OY) not in text and str(OX + 45) not in text, 'copy guard: no coordinate text')
    ok(L.problems(dict(prof, hunts=dict(prof['hunts'], positions=[1]))) != [], 'copy guard: a position field is refused')
    ok(L.problems(dict(prof, links=dict(prof['links'], spacing=[[1, 2]]))) != [], 'copy guard: a nested list is refused')
    ok(L.problems(dict(prof, schema='x')) != [], 'validator: a wrong schema is refused')
    # ---- the same bytes twice; the header's spawn and house files by default
    OUT2 = os.path.join(tmp, 'q.json')
    ok(L.main([MAP, '--items', tmp, '--monsters', LEVELS, '--out', OUT2, '--quiet'], out=io.StringIO()) == 0
       and open(OUT2).read() == text, 'deterministic: the same bytes twice (spawns and houses from the header)')
    OUT3 = os.path.join(tmp, 'r.json')
    L.main([MAP, '--items', tmp, '--spawns', os.path.join(tmp, 'none.xml'), '--out', OUT3, '--quiet'], out=io.StringIO())
    p3 = json.load(open(OUT3))
    ok(p3['hunts'] == {'count': 0} and p3['cities']['count'] == 1, 'no spawn file: no hunt, the rest learned')
    buf = io.StringIO()
    ok(L.main([os.path.join(tmp, 'nope.otbm'), '--items', tmp, '--out', OUT3], out=buf) == 2 and 'refused' in buf.getvalue(),
       'a missing map is refused')
    buf = io.StringIO()
    ok(L.main([MAP, '--items', os.path.join(tmp, 'none'), '--out', OUT3], out=buf) == 2 and 'items.otb' in buf.getvalue(),
       'a missing items.otb is refused')
    # ---- the shipped default profile
    dpath = os.path.join(HERE, 'areaplan', 'world_profiles', 'default.json')
    d = json.load(open(dpath))
    ok(L.problems(d) == [], 'default profile: passes the validator: %s' % L.problems(d)[:3])

    def keyset(v, path=''):
        out = set()
        if isinstance(v, dict):
            for k, x in v.items():
                if path.count('.') < 2 and not k[0].isdigit() and '>' not in k and '-' not in k and '+' not in k:
                    out.add(path + '.' + k)
                    out |= keyset(x, path + '.' + k)
        return out
    skip = ('.ids.', '.regions.per_floor.', '.floors.under_surface.', '.links.joins_by_kind.', '.terrain.forest.trees_per100.',
            '.regions.shares.', '.hunts.classes.', '.links.count.', '.links.per_km2.', '.floors.content.', '.floors.walkable.',
            '.hunts.by_floor.', '.source.')
    want = {k for k in keyset(prof) if not any(k.startswith(s) or (k + '.').startswith(s) for s in skip)}
    have = keyset(d)
    ok(want <= have, 'default profile: has every key a learned profile has: missing %s' % sorted(want - have))
    ok(d['schema'] == L.SCHEMA and d['key'] == 'default', 'default profile: schema and key')
    ok(set(d['regions']['classes']) == set(L.REGION_CLASSES), 'default profile: the region classes')
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('world_learn_test: %d checks, %d failed' % (checks, fails))
sys.exit(1 if fails else 0)
