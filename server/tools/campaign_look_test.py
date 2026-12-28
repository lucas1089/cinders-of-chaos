#!/usr/bin/env python3
"""The look of the campaign world on small hand-made tiles (O1216): the roulettes in one court, the Christmas tree hiding
nobody, the portal court and the crafting area, what shows through a floor, the rock beside an opened way, no flagstone coast. No world is built here."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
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


ROOM = (0, 0, WC.TPROOM_MAIN[0] - 1, WC.TPROOM_MAIN[1] - 1, 7)
LANDING = ((ROOM[0] + ROOM[2]) // 2 + 1, (ROOM[1] + ROOM[3]) // 2, 7)


def city(room=ROOM):
    """a city as the build has it: the square, a plaza with a depot and a house, no lamp -> (conts, by_id, tiles, walk)"""
    tiles = floor(*room[:4])
    tiles.update(floor(0, 30, 39, 69))
    walk = set(tiles)
    depot = dict(id='depot', kind='depot', foot=sorted(floor(28, 34, 36, 40)), door=[(32, 40, 7)], outside=[(32, 41, 7)], walls=[], npc=None)
    house = dict(id='house_1', kind='house', foot=sorted(floor(2, 50, 12, 66)), door=[(12, 58, 7)], outside=[(13, 58, 7)], walls=[], npc=None)
    # the inside of a house is walkable floor of the protection zone too: the roulette of the photo stood there
    res = dict(tiles=dict(tiles), walk=set(walk), buildings=[depot, house], zrect=dict(tproom=room, plaza=(0, 30, 39, 69, 7)))
    tiles[(30, 36, 7)]['items'].append((sorted(WC.LOCKER_TO_DEPOT)[0], {}))
    walk.discard((30, 36, 7))
    crec = dict(id='c', cont='k', area='a', town=1, temple=(20, 36, 7), landing=LANDING, tp_portals=[],
                npcs=[dict(kind='quest', at=[20, 48, 7])], waypoint=(24, 44, 7))
    return [dict(id='k', theme='earth', cities=[crec])], {'a': dict(id='a', kind='city', res=res)}, tiles, walk


def lay(errors, npcs=()):
    """place_city_objects on the hand-made city -> (world, conts, objects, places)"""
    conts, by_id, tiles, walk = city()
    objects, places = WC.place_city_objects(conts, by_id, tiles, walk, list(npcs), errors.append, PAIR)
    world = dict(tiles=tiles, walk=walk, areas=[by_id['a']], npcs=list(npcs), conts=conts, client_pair=PAIR,
                 campaign=dict(cities=[conts[0]['cities'][0]], objects=objects, places=places))
    return world, conts, objects, places


def test_city_objects():
    for name in ('the first city',):
        errors = []
        world, conts, objects, places = lay(errors)
        res = world['areas'][0]['res']
        ok(not errors, name + ': every object placed: %s' % errors)
        feet = WC.building_feet(res)
        laid = WC.object_tiles([o for o in objects if o['kind'] != 'depot_locker'])
        ok(not laid & feet, name + ': no object and no strip in a building: %s' % sorted(laid & feet)[:4])
        court = {int(k.split('.')[1]): ((p['lever']['x'], p['lever']['y'], 7), [(q['x'], q['y'], 7) for q in p['strip']])
                 for k, p in places.items() if k.startswith('roulette.')}
        court_ok(court, name)
        ok(all(q[1] < WC.ROULETTE_ROWS for lever, st in court.values() for q in [lever] + st), name + ': on the square')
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


def test_portal_court():
    """O1216: the portals of the systems in one place, tidy, off the ways, none over another"""
    errors = []
    world, conts, objects, places = lay(errors)
    spots = {k: (p['x'], p['y'], p['z']) for k, p in places['portal.court']['spots'].items()}
    want = [k for r in WC.COURT_ROWS for k in r]
    ok(sorted(spots) == sorted(want), 'a tile for every portal: %s' % sorted(spots))
    ok(len({t[1] for t in spots.values()}) == len(WC.COURT_ROWS), 'the portals stand in rows')
    art = [q for t in spots.values() for q in WC.portal_art(t)]
    ok(len(art) == len(set(art)), 'no portal is drawn over another')
    ok(not set(art) & (WC.object_tiles(objects) | WC.rect_tiles(world['areas'][0]['res']['craft']) | {LANDING}),
       'the court, the roulettes, the tables and the arrival apart')
    ok(places['portal.descent.main'] == list(spots['descent']) and places['portal.raid.main'] == list(spots['raid']), 'the old places name the court')
    # the runtime has a look for each of them and for nothing else, no look twice
    with open(os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'cityportals_config.lua'), encoding='utf-8') as fh:
        looks = dict(re.findall(r'(\w+) = (\d+)', re.search(r'looks = \{(.*?)\n\t\t\}', fh.read(), re.S).group(1)))
    ok(sorted(looks) == sorted(want) and len(set(looks.values())) == len(want), 'a look of its own a portal: %s' % sorted(set(looks) ^ set(want)))
    was = dict(places['portal.court']['spots'])
    places['portal.court']['spots'] = {k: v for k, v in was.items() if k != 'siege'}
    ok(any('no tile for siege' in m for m in WC.object_faults(world)), 'a portal with no tile is a fault')
    places['portal.court']['spots'] = dict(was, siege=dict(was['harvest'], x=was['harvest']['x'] + 1))
    ok(any('drawn over' in m for m in WC.object_faults(world)), 'a portal over another is a fault')
    ok(WC.portal_court((0, 0, 18, 10, 7), lambda t: True, lambda t: True) == {}, 'no court on a small square')


def test_craft():
    """O1216: the tables together on their paved area, each whole (owner 2026-12-28: "sprite quebrada")"""
    errors = []
    world, conts, objects, _places = lay(errors)
    res, tiles = world['areas'][0]['res'], world['tiles']
    tables = {tuple(o['at']): o['item'] for o in objects if o['kind'] == 'crafting'}
    ok(set(tables) == set(WC.craft_spots(res['craft'], len(tables))) and len(tables) == 7, 'the seven tables in their rows')
    for t, item in tables.items():
        left = [i for i, _a in tiles[(t[0] - 2, t[1], t[2])]['items']]
        ok((WC.CRAFT_PARTS.get(item) in left) if item in WC.CRAFT_PARTS else not left, 'table %d has its left piece' % item)
    ok(WC.CRAFT_PARTS == {29607: 29608, 29611: 29608, 29613: 29614}, 'the three tables of two pieces')
    crec = conts[0]['cities'][0]

    def bad(word, change, undo):
        change()
        got = WC.craft_faults(crec, res, tiles, PAIR)
        ok(any(word in m for m in got), 'craft_faults sees "%s": %s' % (word, got[:2]))
        undo()
    t = next(t for t, i in sorted(tables.items()) if i in WC.CRAFT_PARTS)
    left = tiles[(t[0] - 2, t[1], t[2])]
    piece = left['items']
    bad('lacks its left piece', lambda: left.update(items=[]), lambda: left.update(items=piece))
    x1, y1, _x2, _y2, z = res['craft']
    free = tiles[(x1 + 1, y1, z)]
    bad('stands in the crafting area', lambda: free.update(items=[(2700, {})]), lambda: free.update(items=[]))
    bad('is not paved', lambda: free.update(ground=4526), lambda: free.update(ground=36378))
    ok(WC.craft_faults(crec, res, tiles, PAIR) == [], 'the area is whole again')
    # the square of another city holds it too, round its arrival
    w, h = WC.TPROOM_SIZE
    rect = WC.craft_rect((0, 0, w - 1, h - 1, 7))
    ok(rect and ((w - 1) // 2, (h - 1) // 2, 7) not in set(WC.craft_spots(rect, 7)), 'the tables fit the square of a city: %s' % (rect,))


def test_districts():
    """O1216: no portal leads to a quarter, so a way on foot has to"""
    c = dict(id='c', landing=(0, 0, 7), districts=[dict(id='d', arrival=[5, 0, 7])])
    ok(WC.district_faults(c, {(x, 0, 7) for x in range(6)}) == [], 'a quarter reached on foot')
    ok(len(WC.district_faults(c, {(x, 0, 7) for x in range(6) if x != 3})) == 1, 'a quarter cut off is a fault')


def test_tree():
    ok((10, 10, 7) in WC.tree_cover((10, 10, 7)) and (6, 6, 7) in WC.tree_cover((10, 10, 7)) and (12, 12, 7) not in WC.tree_cover((10, 10, 7)),
       'the tree is drawn up and to the left of its place')
    npcs = [dict(name='n', city='c', at=[17, 46, 7])]
    errors = []
    world, conts, objects, _p = lay(errors, npcs)
    ok(not errors, 'every object placed: %s' % errors)
    crec, tiles, walk = conts[0]['cities'][0], world['tiles'], world['walk']
    shown = WC.plaza_shown([crec], world['areas'], npcs)
    ok({(17, 46, 7), (20, 48, 7), (24, 44, 7), (32, 40, 7)} <= shown, 'plaza_shown: NPCs, the seal, a door')
    keep = WC.object_tiles(objects) | WC.court_tiles(_p)
    zones = [dict(id='z', level=[1, 9999], box=(0, 30, 39, 69), start=(20, 40, 7))]
    places = WC.campaign_places([crec], zones, tiles, walk, keep=keep, shown=shown)
    tree = places.get('xmas.tree')
    ok(tree is not None, 'the tree has a place')
    ok(tree and not WC.tree_cover(tree) & (shown | keep | {tuple(places['brazier.main'])}),
       'the tree hides no NPC, object, seal, door or portal')
    world['campaign']['places'] = dict(_p, **places)
    ok(WC.object_faults(world) == [], 'object_faults: a good tree: %s' % WC.object_faults(world)[:3])
    world['campaign']['places']['xmas.tree'] = [19, 48, 7]      # as in the photo: the NPC behind the tree
    ok(any('tree' in m for m in WC.object_faults(world)), 'object_faults sees the NPC behind the tree')


def test_sent_map_portal():
    # O1145: a sent map's portal goes to the first free place from the arrival, never on a strip where the prizes roll
    world, conts, objects, places = lay([])
    walk, tiles, x = world['walk'], world['tiles'], LANDING[0]
    walk |= {(x, y, 7) for y in range(ROOM[3] + 1, 30)}      # the way from the square to the plaza
    tiles.update({(x, y, 7): dict(ground=36378, items=[], flags=PC.FLAG_PZ) for y in range(ROOM[3] + 1, 30)})
    world['house_of'] = {}
    at = WE.portal_spot(world, dict(conts[0]['cities'][0], name='C'), [])
    ok(min(max(abs(at[0] - q[0]), abs(at[1] - q[1])) for q in WC.object_tiles(objects)) > 2, 'the portal of a sent map off the roulettes: %s' % (at,))
    ok(not WC.portal_art(tuple(at)) & WC.court_tiles(places), 'and off the portal court: %s' % (at,))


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


def test_underground():
    """a cave's rock was nine tiles wide: a wide window showed the black past it"""
    m = {(x, y, 8): dict(ground=351 if 4 <= x <= 8 and 4 <= y <= 8 else WC.ROCK_FILL, items=[], flags=0)
         for x in range(-4, 17) for y in range(-4, 17)}
    walk = {(x, y, 8) for x in range(4, 9) for y in range(4, 9)}
    ok(WC.seen_floors(walk, {7}) == {7, 8} and WC.seen_floors({(0, 0, 7)}, {7}) == {7}, 'the floors under the ground are read too')
    s = WG.Surface(m, walk, [], 116, stock=True)
    before = WC.world_faults(m, walk, s, {7}, view=True)['view_black'][0]
    new = WC.fill_view_black(s, m, walk, {}, [], [], WC.seen_floors(walk, {7}), None)
    ok(before and len(new) == before and {m[k]['ground'] for k in new} == {WC.ROCK_FILL}, 'the black round the cave is rock: %d of %d' % (len(new), before))
    ok(not WC.world_faults(m, walk, s, {7}, view=True)['view_black'][0], 'no black left round the cave')


for f in (test_underground, test_court, test_city_objects, test_portal_court, test_craft, test_districts, test_tree, test_sent_map_portal, test_floors, test_opened, test_coast):
    f()
print('campaign_look_test: %d checks, %d failure(s)' % (COUNT[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
