#!/usr/bin/env python3
"""The look of the campaign world on small hand-made tiles (O1216): the roulettes in one court, the Christmas tree hiding
nobody, what shows through a floor, the rock beside an opened way, no flagstone coast. No world is built here."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import area_plan_compile as PC  # noqa: E402
import world_campaign as WC  # noqa: E402
import world_continent as WCN  # noqa: E402
import world_extras as WE  # noqa: E402
import world_gen as WG  # noqa: E402

PAIR = 116
FAILS = []
COUNT = [0]


def ok(cond, what):
    COUNT[0] += 1
    if not cond:
        FAILS.append(what)
        print('FAIL: ' + what[:400])


def floor(x1, y1, x2, y2, z=7, ground=36378):
    return {(x, y, z): dict(ground=ground, items=[], flags=PC.FLAG_PZ) for x in range(x1, x2 + 1) for y in range(y1, y2 + 1)}


ROWS = [(aid, n) for aid, (_i, n) in sorted(WC.ROULETTE_ITEMS.items())]


def court_ok(court, what):
    """five roulettes with their lengths, straight, no tile twice, within COURT_MAX"""
    ok(sorted(court) == [a for a, _n in ROWS], what + ': all five')
    cells = [q for lever, strip in court.values() for q in [lever] + strip]
    ok(len(cells) == len(set(cells)), what + ': no tile twice')
    for aid, n in ROWS:
        lever, strip = court.get(aid, ((0, 0, 0), []))
        line = [lever] + strip
        ok(len(strip) == n and (len({q[0] for q in line}) == 1 or len({q[1] for q in line}) == 1),
           what + ': %d is a straight line of %d from its lever' % (aid, n))
    size = sorted((max(q[0] for q in cells) - min(q[0] for q in cells) + 1, max(q[1] for q in cells) - min(q[1] for q in cells) + 1)) \
        if cells else (99, 99)
    ok(size[1] <= WC.COURT_MAX[0] and size[0] <= WC.COURT_MAX[1], what + ': together, %s' % (size,))


def test_court():
    # the paved square north of the plaza: 19 x 11 with its edge, the arrival in its middle
    t = floor(0, 0, 18, 10)
    room = (0, 0, 18, 10, 7)
    c = WC.roulette_court(ROWS, room, lambda q: q in t, lambda q: t[q]['ground'], (9, 5), keep=[(9, 5, 7)])
    court_ok(c, 'the square')
    ok((9, 5, 7) not in {q for lever, st in c.values() for q in [lever] + st}, 'the arrival stays free')
    # standing upright where the room is narrow, and none where nothing fits
    t = floor(0, 0, 10, 18)
    court_ok(WC.roulette_court(ROWS, (0, 0, 10, 18, 7), lambda q: q in t, lambda q: t[q]['ground'], (5, 9)), 'a narrow room')
    t = floor(0, 0, 9, 9)
    ok(WC.roulette_court(ROWS, (0, 0, 9, 9, 7), lambda q: q in t, lambda q: t[q]['ground'], (5, 5)) == {}, 'no room, no court')


def city(tele=()):
    """a city as the build has it: the square, a plaza with a depot and a house, no lamp -> (conts, by_id, tiles, walk)"""
    tiles = floor(0, 0, 18, 10)
    tiles.update(floor(0, 20, 39, 59))
    walk = set(tiles)
    depot = dict(id='depot', kind='depot', foot=sorted(floor(28, 24, 36, 30)), door=[(32, 30, 7)], outside=[(32, 31, 7)], walls=[], npc=None)
    house = dict(id='house_1', kind='house', foot=sorted(floor(2, 40, 12, 56)), door=[(12, 48, 7)], outside=[(13, 48, 7)], walls=[], npc=None)
    # the inside of a house is walkable floor of the protection zone too: the roulette of the photo stood there
    res = dict(tiles=dict(tiles), walk=set(walk), buildings=[depot, house], zrect=dict(tproom=(0, 0, 18, 10, 7), plaza=(0, 20, 39, 59, 7)))
    tiles[(30, 26, 7)]['items'].append((sorted(WC.LOCKER_TO_DEPOT)[0], {}))
    walk.discard((30, 26, 7))
    crec = dict(id='c', area='a', town=1, temple=(20, 26, 7), landing=(9, 5, 7), tp_portals=[dict(at=list(p)) for p in tele],
                npcs=[dict(kind='quest', at=[20, 38, 7])], waypoint=(24, 34, 7))
    return [dict(cities=[crec])], {'a': dict(id='a', kind='city', res=res)}, tiles, walk


def test_city_objects():
    for name, tele in (('no quarter', ()), ('a quarter', [(3, 3, 7)])):
        conts, by_id, tiles, walk = city(tele)
        errors = []
        objects, places = WC.place_city_objects(conts, by_id, tiles, walk, [], errors.append)
        ok(not errors, name + ': every object placed: %s' % errors)
        feet = WC.building_feet(by_id['a']['res'])
        laid = WC.object_tiles([o for o in objects if o['kind'] != 'depot_locker'])
        ok(not laid & feet, name + ': no object and no strip in a building: %s' % sorted(laid & feet)[:4])
        court = {int(k.split('.')[1]): ((p['lever']['x'], p['lever']['y'], 7), [(q['x'], q['y'], 7) for q in p['strip']])
                 for k, p in places.items() if k.startswith('roulette.')}
        court_ok(court, name)
        ok((min(q[1] for lever, st in court.values() for q in st) < 11) == (not tele), name + ': the square, or the plaza where the square has portals')
        world = dict(tiles=tiles, walk=walk, areas=[by_id['a']], npcs=[], campaign=dict(cities=[conts[0]['cities'][0]], objects=objects, places=places))
        ok(WC.object_faults(world) == [], name + ': object_faults agrees: %s' % WC.object_faults(world)[:3])
        # the faults of the photos are seen: a lever in a house, a bent strip, one roulette far off
        aid = ROWS[0][0]
        key = 'roulette.%d' % aid
        was = places[key]
        bent = dict(was, strip=was['strip'][:-1] + [dict(was['strip'][-1], y=was['strip'][-1]['y'] + 1, x=was['strip'][-2]['x'])])
        far = dict(was, strip=[dict(q, x=q['x'] + 60) for q in was['strip']])
        inside = dict(was, strip=[dict(x=x, y=50, z=7) for x in range(3, 3 + len(was['strip']))])
        for bad, word in ((bent, 'no straight line'), (far, 'scattered'), (inside, 'into a building')):
            places[key] = bad
            ok(any(word in m for m in WC.object_faults(world)), name + ': object_faults sees "%s"' % word)
        places[key] = was


def test_tree():
    ok((10, 10, 7) in WC.tree_cover((10, 10, 7)) and (6, 6, 7) in WC.tree_cover((10, 10, 7)) and (12, 12, 7) not in WC.tree_cover((10, 10, 7)),
       'the tree is drawn up and to the left of its place')
    conts, by_id, tiles, walk = city()
    crec = conts[0]['cities'][0]
    npcs = [dict(name='n', city='c', at=[17, 36, 7])]
    objects, _p = WC.place_city_objects(conts, by_id, tiles, walk, npcs, lambda m: ok(False, m))
    shown = WC.plaza_shown([crec], [by_id['a']], npcs)
    ok({(17, 36, 7), (20, 38, 7), (24, 34, 7), (32, 30, 7)} <= shown, 'plaza_shown: NPCs, the seal, a door')
    keep = WC.object_tiles(objects)
    zones = [dict(id='z', level=[1, 9999], box=(0, 20, 39, 59), start=(20, 30, 7))]
    places = WC.campaign_places([crec], zones, tiles, walk, keep=keep, shown=shown)
    tree = places.get('xmas.tree')
    ok(tree is not None, 'the tree has a place')
    ok(tree and not WC.tree_cover(tree) & (shown | keep | {tuple(places[k]) for k in ('portal.raid.main', 'portal.descent.main', 'brazier.main')}),
       'the tree hides no NPC, object, seal, door or portal')
    world = dict(tiles=tiles, walk=walk, areas=[by_id['a']], npcs=npcs, campaign=dict(cities=[crec], objects=objects, places=dict(_p, **places)))
    ok(WC.object_faults(world) == [], 'object_faults: a good tree: %s' % WC.object_faults(world)[:3])
    world['campaign']['places']['xmas.tree'] = [19, 38, 7]      # as in the photo: the NPC behind the tree
    ok(any('tree' in m for m in WC.object_faults(world)), 'object_faults sees the NPC behind the tree')


def test_sent_map_portal():
    # O1145: a sent map's portal goes to the first free place from the arrival, never on a strip where the prizes roll
    conts, by_id, tiles, walk = city()
    objects, _p = WC.place_city_objects(conts, by_id, tiles, walk, [], lambda m: ok(False, m))
    walk |= {(9, y, 7) for y in range(11, 20)}      # the way from the square to the plaza
    tiles.update({(9, y, 7): dict(ground=36378, items=[], flags=PC.FLAG_PZ) for y in range(11, 20)})
    world = dict(tiles=tiles, walk=walk, house_of={}, campaign=dict(objects=objects))
    at = WE.portal_spot(world, dict(conts[0]['cities'][0], name='C'), [])
    ok(min(max(abs(at[0] - q[0]), abs(at[1] - q[1])) for q in WC.object_tiles(objects)) > 2, 'the portal of a sent map off the roulettes: %s' % (at,))


def test_floors():
    ok([WC.last_seen(z) for z in (3, 7, 8, 13, 14, 15)] == [7, 7, 10, 15, 15, 15], 'the deepest floor seen')
    t = floor(5, 5, 5, 5, 8)
    ok(not WC.shows_through(t, (6, 6, 7)) and not WC.shows_through(t, (4, 4, 7)), 'nothing underground shows on the surface')
    t = floor(5, 5, 5, 5, 7)
    ok(WC.shows_through(t, (6, 6, 6)) and WC.shows_through(t, (7, 7, 5)) and not WC.shows_through(t, (4, 4, 6)), 'a floor below is drawn down and right')
    t = floor(5, 5, 5, 5, 11)
    ok(WC.shows_through(t, (7, 7, 9)) and not WC.shows_through(t, (8, 8, 8)), 'two floors underground, not three')


def surface():
    """the photo of the mountain by the pavement: floor all round a square of mountain, every edge laid"""
    m = {(x, y, 7): dict(ground=3152, items=[], flags=0) for x in range(12) for y in range(12)}
    for x in range(4, 8):
        for y in range(4, 8):
            m[(x, y, 7)]['ground'] = WCN.MOUNTAIN
    walk = {k for k, t in m.items() if t['ground'] != WCN.MOUNTAIN}
    s = WG.Surface(m, walk, [], PAIR, stock=True)
    for k in sorted(m):
        s.lay(k)
    return m, walk, s


def test_opened():
    m, walk, s = surface()
    WCN.cover_mountain(s, m, {7})
    f0 = WC.world_faults(m, walk, s, {7})
    ok(not f0['mountain_cut'][0] and not f0['mountain_gap'][0], 'the mountain starts whole: %s' % {k: v for k, v in f0.items() if v[0]})
    block = {i for (x, y, z), t in m.items() if t['ground'] != WCN.MOUNTAIN for i, _a in t['items']}
    blocked = {k for k in walk if any(i in block for i, _a in m[k]['items'])}
    walk -= blocked
    # a way opened as reopen_blocked does: the pieces of two tiles taken off, the mountain left beside them
    q = {(8, 5, 7), (8, 6, 7)}
    for k in q:
        m[k]['items'] = []
        walk.add(k)
    f1 = WC.world_faults(m, walk, s, {7})
    ok(f1['mountain_cut'][0] + f1['mountain_gap'][0] > 0, 'the cut and the black square of the photo are faults')
    turned = WC.open_cleared(s, m, walk, q, blocked, block)
    f2 = WC.world_faults(m, walk, s, {7})
    ok(turned and turned <= {(x, y, 7) for x in range(4, 8) for y in range(4, 8)}, 'rock beside the way turned to floor: %s' % sorted(turned))
    ok(not f2['mountain_cut'][0] and not f2['mountain_gap'][0], 'the edge laid round it, no cut and no black: %s' % {k: v for k, v in f2.items() if v[0]})
    ok(q <= walk and any(t['ground'] == WCN.MOUNTAIN for t in m.values()), 'the way stays open, the mountain stays')
    ok(WC.open_cleared(s, m, walk, set(), blocked, block) == set(), 'nothing opened, nothing turned')


def test_coast():
    kinds = {b: WCN.coast_kind_of(b) for b in ('cave', 'crypt', 'mountain', 'forest', 'desert')}
    ok(set(kinds.values()) == {'sand'}, 'the water of a land zone has a beach, no stone pavement: %s' % kinds)


for f in (test_court, test_city_objects, test_tree, test_sent_map_portal, test_floors, test_opened, test_coast):
    f()
print('campaign_look_test: %d checks, %d failure(s)' % (COUNT[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
