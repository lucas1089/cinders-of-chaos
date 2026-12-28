#!/usr/bin/env python3
"""The crafting tables of the campaign cities are whole (O1241): a table drawn by two items gets both, on small hand-made
tiles. No world is built here."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import area_plan_compile as PC  # noqa: E402
import world_campaign as WC  # noqa: E402

Z = 7
# read from the base map (action ids 38823 to 38825 on floor 4): the table and the item two tiles west of it
BASE = {29607: 29608, 29611: 29608, 29613: 29614}
FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL: ' + what[:400])


def city(plants=()):
    """one city, its plaza bare but for `plants` -> (conts, by_id, tiles, walk)"""
    tiles = {(x, y, Z): dict(ground=36378, items=[], flags=PC.FLAG_PZ) for x in range(50) for y in range(50)}
    walk = set(tiles)
    for t in plants:
        tiles[t]['items'].append((2785, {}))
    depot = dict(id='depot', kind='depot', foot=[(x, y, Z) for x in range(28, 37) for y in range(4, 11)], door=[(32, 10, Z)],
                 outside=[(32, 11, Z)], walls=[], npc=None)
    tiles[(30, 6, Z)]['items'].append((sorted(WC.LOCKER_TO_DEPOT)[0], {}))
    walk.discard((30, 6, Z))
    res = dict(tiles=dict(tiles), walk=set(walk), buildings=[depot], zrect=dict(plaza=(0, 0, 49, 49, Z), tproom=(0, 0, 49, 49, Z)))
    crec = dict(id='c', area='a', town=1, temple=(25, 8, Z), landing=(25, 12, Z), tp_portals=[], npcs=[], waypoint=(22, 14, Z))
    return [dict(cities=[crec])], {'a': dict(id='a', kind='city', res=res)}, tiles, walk


def build(plants=()):
    conts, by_id, tiles, walk = city(plants)
    errors = []
    objects, places = WC.place_city_objects(conts, by_id, tiles, walk, [], errors.append)
    ok(not errors, 'every object placed: %s' % errors)
    world = dict(tiles=tiles, walk=walk, areas=[by_id['a']], npcs=[],
                 campaign=dict(cities=conts[0]['cities'], objects=objects, places=places))
    return world, [o for o in objects if o['kind'] == 'crafting']


def craft_faults(world):
    return [m for m in WC.object_faults(world) if 'crafting table' in m]


def test_whole(name, plants=()):
    world, tables = build(plants)
    tiles, walk = world['tiles'], world['walk']
    ok(sorted(o['item'] for o in tables) == sorted(WC.CRAFT_ITEMS.values()), name + ': the seven tables')
    for o in tables:
        x, y, z = o['at']
        if o['item'] not in BASE:
            ok('parts' not in o, name + ': %d is one item' % o['item'])
            continue
        west = (x - 2, y, z)
        ok([i for i, _a in tiles[west]['items']] == [BASE[o['item']]], name + ': %d has its other half' % o['item'])
        ok(west in walk, name + ': the other half of %d blocks nothing' % o['item'])
        ok(west in WC.object_tiles([o]), name + ': nothing else may take the tile of the other half of %d' % o['item'])
        ok(not any(tiles[q]['items'] for q in ((x - 1, y, z), (x - 2, y - 1, z), (x - 1, y - 1, z), (x, y - 1, z))),
           name + ': nothing is drawn over %d' % o['item'])
    ok(craft_faults(world) == [], name + ': object_faults agrees: %s' % craft_faults(world)[:3])
    return world, tables


def test_faults():
    world, tables = test_whole('a bare plaza')
    for o in tables:
        if o['item'] not in BASE:
            continue
        x, y, z = o['at']
        half, beside = world['tiles'][(x - 2, y, z)], world['tiles'][(x - 1, y, z)]
        was, half['items'] = half['items'], []
        ok(any('is cut' in m for m in craft_faults(world)), 'object_faults sees the cut %d' % o['item'])
        half['items'] = was
        beside['items'].append((2785, {}))
        ok(any('drawn over' in m for m in craft_faults(world)), 'object_faults sees the plant over %d' % o['item'])
        beside['items'].pop()


ok({k: [(v, -2, 0)] for k, v in BASE.items()} == WC.CRAFT_PARTS, 'CRAFT_PARTS is what the base map lays')
test_faults()
test_whole('a plaza with plants', [(x, y, Z) for x in range(1, 49, 7) for y in range(1, 49, 5) if y > 14])
print('campaign_craft_tables_test: %s' % ('%d FAILED' % len(FAILS) if FAILS else 'ok'))
sys.exit(1 if FAILS else 0)
