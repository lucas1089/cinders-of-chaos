#!/usr/bin/env python3
"""The look of the campaign world on small hand-made tiles (O1216): the square with a bay for every table and portal, the hall of the roulettes, the Christmas tree hiding
nobody, what shows through a floor, the rock beside an opened way, no flagstone coast. No world is built here."""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import area_plan_compile as PC  # noqa: E402
import campaign_square as SQ  # noqa: E402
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


def test_square():
    """O1216 (owner 2026-12-28: "organize mais bonito ... um do lado do outro, mas separando com paredes, tudo certinho")"""
    for name, main, size in (('the first city', True, SQ.MAIN), ('another city', False, SQ.SIZE)):
        room = (0, 0, size[0] - 1, size[1] - 1, 7)
        p = SQ.plan(room, main)
        ok(len(p['tables']) == 7 and len(p['portals']) == (10 if main else 0) and not p['rolls'] and bool(p['gate']) == main,
           name + ': a place for everything')
        doors = list(p['portals'].values()) + [t for t in (p['gate'],) if t]
        solid = [q for k in ('lamps', 'posts', 'statues', 'tables') for q in p[k]] + sorted(p['walls'])
        used = solid + doors + [p['landing']]
        ok(len(used) == len(set(used)), name + ': no tile twice')
        ok(set(used) | set(p['floor']) <= WC.rect_tiles(room), name + ': all of it on the square')
        ok(SQ.reached(p, WC.rect_tiles(room) - set(solid)) == [], name + ': reached on foot: %s' % SQ.reached(p, WC.rect_tiles(room) - set(solid))[:3])

        def bay(t):
            """the floor of the bay a tile lies in, walled off from the next"""
            seen, line = {t}, [t]
            for x, y, z in line:
                for q in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z)):
                    if q in p['floor'] and q not in seen:
                        seen.add(q)
                        line.append(q)
            return frozenset(seen)
        bays = [bay(t) for t in p['tables'] + doors]
        ok(len(set(bays)) == len(bays), name + ': a bay each')
        # owner 2026-12-28: "eles não estão centralizados nas salinhas deles, tem que ir 1sqm pra cima e pra esquerda"
        ok(all((min(q[0] for q in bay(t)) + 1, min(q[1] for q in bay(t)) + 1) == t[:2] and WC.portal_art(t) <= bay(t) | p['walls'] for t in doors),
           name + ': a portal stands in the middle of its bay')
        for b in set(bays):
            x1, x2, y1 = min(q[0] for q in b), max(q[0] for q in b), min(q[1] for q in b)
            ok(all((x, y1 - 1, 7) in p['walls'] for x in range(x1 - 1, x2 + 2)) and all((x, y, 7) in p['walls'] for x in (x1 - 1, x2 + 1)
               for y in {q[1] for q in b}), name + ': walls behind and on both sides')
            ok(sum((x, y1 - 1, 7) in p['hang'] for x in range(x1, x2 + 1)) == 1, name + ': a hanging on its back wall')
    ok(SQ.plan((0, 0, 17, 10, 7), False) is None and SQ.plan((0, 0, SQ.MAIN[0] - 2, 21, 7), True) is None, 'no room, no square')
    for theme in ('earth', 'sky', 'hell'):
        walls = SQ.art(theme, PAIR)[0]
        ok(set(walls) >= {'horizontal', 'vertical', 'corner', 'pole'}, theme + ': a whole wall brush')


def test_prizes():
    """what a roulette shows is what it drops: every id and count from its own pool, every kind of prize among the first"""
    scripts = os.path.join(HERE, '..', 'data', 'scripts', 'chaos')
    shown = SQ.prizes()
    ok(sorted(shown) == sorted(WC.ROULETTE_ITEMS), 'prizes for all five roulettes: %s' % sorted(shown))
    held = {}
    for name in SQ.POOLS:
        with open(os.path.join(scripts, name), encoding='utf-8') as fh:
            text = fh.read()
        pool = {int(m.group(1)): (int(m.group(2) or 1), re.search(r'kind = "(\w+)"', m.group(0)).group(1))
                for m in re.finditer(r'\{id = (\d+),[^\n]*?(?:count = \{\d+, (\d+)\})?[^\n]*?kind = "\w+"\}', text)}
        for aid in re.search(r'actionIds = \{([\d, ]+)\}', text).group(1).split(','):
            held[int(aid)] = pool
    for aid, rows in sorted(shown.items()):
        pool = held[aid]
        ok(len(rows) >= WC.ROULETTE_ITEMS[aid][1] and len({i for i, _n in rows}) == len(rows), '%d: enough prizes, none twice' % aid)
        ok(all(i in pool for i, _n in rows), '%d: every prize on show is in its pool: %s' % (aid, [i for i, _n in rows if i not in pool][:4]))
        kinds = {k for _n, k in pool.values()}
        ok({pool[i][1] for i, _n in rows[:len(kinds)] if i in pool} == kinds, '%d: one prize of every kind first' % aid)


def test_hall():
    """O1216 (owner 2026-12-28: "faça uma sala com elas, com exemplo do que elas dropam mostrado atrás delas")"""
    shown = SQ.prizes()
    p = SQ.hall(0, 0, 8, ROWS, shown)
    ok(p and sorted(p['rolls']) == sorted(WC.ROULETTE_ITEMS), 'the five roulettes in the hall')
    strips = [q for _l, st in p['rolls'].values() for q in st]
    solid = [q for k in ('lamps', 'posts', 'statues') for q in p[k]] + sorted(p['walls']) + sorted(p['shown']) + [lv for lv, _s in p['rolls'].values()]
    used = solid + strips + [p['gate'], p['landing']]
    ok(len(used) == len(set(used)) and set(used) | set(p['floor']) == WC.rect_tiles((0, 0, SQ.HALL[0] - 1, SQ.HALL[1] - 1, 8)), 'no tile twice, none past the walls')
    ok(SQ.reached(p, set(p['floor']) - set(solid)) == [], 'every lever and the way back reached on foot')
    for aid, n in ROWS:
        lever, strip = p['rolls'][aid]
        ok(sorted(strip + [lever]) == [(strip[0][0] + i, lever[1], 8) for i in range(n + 1)] and strip == sorted(strip) and strip[n // 2 - 1][0] + 1 == lever[0], '%d is a straight line of %d, the lever in its middle' % (aid, n))
        # owner 2026-12-28: "coloque as roletas no meio", "alavanca aqui", "coloque ela na parte mais escura"
        (x1, y, _z), x2 = strip[0], strip[-1][0]
        free = {(i, j, 8) for i in range(x1 - 1, x2 + 2) for j in range(y - 1, y + 2)} - {lever}
        side = next(k for k in range(1, 9) if (x1 - k, y, 8) in p['walls'])
        ok(free <= set(p['floor']) - set(solid) and (x2 + side, y, 8) in p['walls'],
           '%d stands in the middle of its bay, a free tile all round' % aid)
        ok(all(p['shown'].get((x, y - 2, z)) in shown[aid] for x, y, z in strip), '%d: a prize of its own behind every tile of its strip' % aid)
    # roulette_belt.lua clears every item with the action id of the show a tile round a strip
    ok(not any((x + i, y + j, z) in p['shown'] for x, y, z in strips for i in (-1, 0, 1) for j in (-1, 0, 1)), 'no spin sweeps a prize off a counter')
    ok(SQ.hall(0, 0, 8, ROWS[:4], shown) is None and SQ.hall(0, 0, 8, ROWS, {}) is None, 'no hall without its roulettes or prizes')


def test_portal_on_the_map():
    """a portal of any look counts as a way, and a pile on show keeps its count in the map file"""
    t = floor(1, 1, 3, 1)
    t[(1, 1, 7)]['items'] = [(SQ.GATE, dict(aid=SQ.GATE_AID, tele=(3, 1, 7)))]
    t[(2, 1, 7)]['items'] = [(2160, dict(aid=SQ.SHOWN_AID, count=25))]
    ok(((1, 1, 7), (3, 1, 7)) in WG.map_edges(t, set(t), (1, 2, 1387, 3, 4, 5)), 'the golden portal is a way')
    data = WG.world_otbm(t, {}, {}, [], 'x', 's', 'h')
    ok(struct.pack('<HBHBB', 2160, PC.ATTR_ACTION, SQ.SHOWN_AID, WG.ATTR_COUNT, 25) in data, 'the pile and its action id')
    ok(struct.pack('<HBHBHHB', SQ.GATE, PC.ATTR_ACTION, SQ.GATE_AID, PC.ATTR_TELE, 3, 1, 7) in data, 'the portal and its goal')


ROOM = (0, 0, WC.TPROOM_MAIN[0] - 1, WC.TPROOM_MAIN[1] - 1, 7)
LANDING = SQ.landing(ROOM, True)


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
        ok(WC.object_faults(world) == [], name + ': object_faults agrees: %s' % WC.object_faults(world)[:3])
        # the faults of the photos are seen: a lever in a house, a bent strip
        aid = ROWS[0][0]
        key = 'roulette.%d' % aid
        was = places[key]
        bent = dict(was, strip=was['strip'][:-1] + [dict(was['strip'][-1], y=was['strip'][-1]['y'] + 1, x=was['strip'][-2]['x'])])
        inside = dict(was, strip=[dict(x=x, y=50, z=7) for x in range(3, 3 + len(was['strip']))])
        for bad, word in ((bent, 'no straight line'), (inside, 'into a building')):
            places[key] = bad
            ok(any(word in m for m in WC.object_faults(world)), name + ': object_faults sees "%s"' % word)
        places[key] = was
        # the hall: under the square, prizes nobody takes, a portal each way
        hall = WC.hall_plan(res['hall_at'])
        gate, back = (tuple(places['portal.roulettes'][k][c] for c in 'xyz') for k in ('gate', 'back'))
        ok(gate == WC.square_plan(res, True)['gate'] and back == hall['gate'] and back[2] == gate[2] + 1, name + ': the portals of the hall')
        for t, to, a in ((gate, hall['landing'], SQ.GATE_AID), (back, (gate[0], gate[1] + 1, gate[2]), SQ.BACK_AID)):
            ok((SQ.GATE, dict(aid=a, tele=to)) in world['tiles'][t]['items'] and to in world['walk'], name + ': %s leads to %s' % (t, to))
        t = sorted(hall['shown'])[0]
        items = world['tiles'][t]['items']
        for change, word in (([items[0], (items[1][0], {})], 'can be taken'), (items[:1], 'the square holds')):
            world['tiles'][t]['items'] = change
            ok(any(word in m for m in WC.object_faults(world)), name + ': object_faults sees "%s"' % word)
        world['tiles'][t]['items'] = items
        world['tiles'][gate]['items'], was = [(SQ.GATE, dict(tele=(1, 1, 7)))], world['tiles'][gate]['items']
        ok(any('does not lead' in m for m in WC.object_faults(world)), name + ': object_faults sees a portal to nowhere')
        world['tiles'][gate]['items'] = was
        # another room under the city: the hall goes beside it, off its view
        spot = WC.hall_spot(res, {(20, 5, 8): {}})
        ok(spot and not (spot[0] - WC.HALL_CLEAR <= 20 < spot[0] + SQ.HALL[0] + WC.HALL_CLEAR and
                         spot[1] - WC.HALL_CLEAR <= 5 < spot[1] + SQ.HALL[1] + WC.HALL_CLEAR), name + ': off another room: %s' % (spot,))


def test_portal_court():
    """O1216: the portals of the systems in one place, tidy, off the ways, none over another"""
    errors = []
    world, conts, objects, places = lay(errors)
    spots = {k: (p['x'], p['y'], p['z']) for k, p in places['portal.court']['spots'].items()}
    want = [k for r in SQ.PORTALS for k in r]
    ok(sorted(spots) == sorted(want), 'a tile for every portal: %s' % sorted(spots))
    ok(len({t[1] for t in spots.values()}) == len(SQ.PORTALS), 'the portals stand in rows')
    art = [q for t in spots.values() for q in WC.portal_art(t)]
    ok(len(art) == len(set(art)), 'no portal is drawn over another')
    ok(not set(art) & (WC.object_tiles(objects) | {LANDING}), 'the court, the roulettes, the tables and the arrival apart')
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


def test_craft():
    """O1216: the tables together, a bay each, each whole (owner 2026-12-28: "sprite quebrada"); what breaks the square is seen"""
    errors = []
    world, conts, objects, _places = lay(errors)
    res, tiles, walk = world['areas'][0]['res'], world['tiles'], world['walk']
    p = WC.square_plan(res, True)
    tables = {tuple(o['at']): o['item'] for o in objects if o['kind'] == 'crafting'}
    ok(set(tables) == set(p['tables']) and len(tables) == 7, 'the seven tables in their bays')
    for t, item in tables.items():
        left = [i for i, _a in tiles[(t[0] - 2, t[1], t[2])]['items']]
        ok((WC.CRAFT_PARTS.get(item) in left) if item in WC.CRAFT_PARTS else not left, 'table %d has its left piece' % item)
    ok(WC.CRAFT_PARTS == {29607: 29608, 29611: 29608, 29613: 29614}, 'the three tables of two pieces')
    crec = conts[0]['cities'][0]

    def faults():
        return WC.square_faults(crec, res, tiles, walk, PAIR, True)

    def bad(word, t, **change):
        was = dict(tiles[t])
        tiles[t].update(change)
        got = faults()
        ok(any(word in m for m in got), 'square_faults sees "%s": %s' % (word, got[:2]))
        tiles[t].update(was)
    t = next(t for t, i in sorted(tables.items()) if i in WC.CRAFT_PARTS)
    bad('lacks its left piece', (t[0] - 2, t[1], t[2]), items=[])
    bad('no crafting table', t, items=[])
    bad('the square holds [2700]', LANDING, items=[(2700, {})])
    bad('the square holds []', sorted(p['walls'])[3], items=[])
    bad('the floor at', sorted(p['floor'])[0], ground=4526)
    gap = (LANDING[0], LANDING[1] + 2, 7)
    shut = {(LANDING[0] + i, y, 7) for i in (0, 1) for y in (6, 13)} | {(x, 13, 7) for x in range(40)}
    shut &= walk
    walk -= shut
    ok(any('is not reached' in m for m in faults()), 'square_faults sees a way that is shut')
    walk |= shut
    ok(gap in walk and faults() == [], 'the square is whole again: %s' % faults()[:2])
    # no room: a rock on a tile of the plan is an error, not half a square
    errors = []
    conts, by_id, tiles, walk = city()
    walk.discard(sorted(p['walls'])[0])
    WC.place_city_objects(conts, by_id, tiles, walk, [], errors.append, PAIR)
    ok(any('no room for the square' in m for m in errors), 'a square with a rock in it is refused: %s' % errors[:2])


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
    ok(tuple(at) not in WC.square_tiles(world['areas'][0]['res']), 'and off the whole square: %s' % (at,))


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


def test_opened_between_floors():
    """a thin wall of rock between two floors that have no edge with each other: the way opened beside it joins them"""
    m = {(x, y, 7): dict(ground=3152, items=[], flags=0) for x in range(30) for y in range(12)}
    s = WG.Surface(m, set(m), [], PAIR, stock=True)
    f = s.family((0, 0, 7))
    other = next(g for g in s.families if s.walkable.get(g, True) and not s.bordered(f, g) and isinstance(s.families[g]['grounds'][0][0], int))
    for (x, y, _z), t in m.items():
        t['ground'] = WCN.MOUNTAIN if x == 20 else s.families[other]['grounds'][0][0] if x > 20 else 3152
    walk = {k for k, t in m.items() if t['ground'] != WCN.MOUNTAIN}
    s = WG.Surface(m, walk, [], PAIR, stock=True)
    for k in sorted(m):
        s.lay(k)
    WCN.cover_mountain(s, m, {7})
    block = {i for k in walk for i, _a in m[k]['items']}
    blocked = {k for k in walk if any(i in block for i, _a in m[k]['items'])}
    walk -= blocked
    ok(not WC.world_faults(m, walk, s, {7})['unbordered'][0], 'the rock parts the two floors')
    q = {(19, 5, 7), (19, 6, 7)}
    for k in q:
        m[k]['items'] = []
    walk |= q
    turned = WC.open_cleared(s, m, walk, q, blocked, block)
    got = WC.world_faults(m, walk, s, {7})
    ok(turned and not got['unbordered'][0], 'no floor meets another without an edge: %s' % (got['unbordered'],))
    ok(q <= walk, 'the way stays open')


def test_coast():
    kinds = {b: WCN.coast_kind_of(b) for b in ('cave', 'crypt', 'mountain', 'forest', 'desert')}
    ok(set(kinds.values()) == {'sand'}, 'the water of a land zone has a beach, no stone pavement: %s' % kinds)
    # O1216: the mend widened a thin beach beside a mountain with the rock coast, a grey pavement at the water (photo 14)
    deep = WCN.shore_sets(WG.audit_cfg(116))[1]
    sea = sorted(deep)[0]
    art = WG.coast_art()
    m, walk = {}, set()
    for x in range(-2, 10):
        for y in range(-2, 12):
            wet, hill = y < 3 + (x // 3) % 2, x >= 5
            m[(x, y, 7)] = dict(ground=sea if wet else WCN.MOUNTAIN if hill else 351, items=[], flags=0)
            if wet:
                m[(x, y, 7)]['sea'] = 1
            elif not hill:
                walk.add((x, y, 7))
    WCN.coast_mend(m, walk, {7}, sea)
    laid = {t['beach'] for t in m.values() if t.get('beach')}
    ok(laid == {'sand'} and not any(t['ground'] == art['rock']['ground'] for t in m.values()),
       'a beach made beside a mountain is sand: %s' % laid)


def test_underground():
    """a cave's rock was nine tiles wide: a wide window showed the black past it"""
    m = {(x, y, 8): dict(ground=351 if 4 <= x <= 8 and 4 <= y <= 8 else WC.ROCK_FILL, items=[], flags=0)
         for x in range(-4, 17) for y in range(-4, 17)}
    walk = {(x, y, 8) for x in range(4, 9) for y in range(4, 9)}
    ok(WC.seen_floors(walk, {7}) == {7, 8} and WC.seen_floors({(0, 0, 7)}, {7}) == {7}, 'the floors under the ground are read too')
    ok(WC.seen_floors({(0, 0, 7), (0, 0, 6)}, {5, 7}) == {5, 6, 7}, 'a dungeon under the sky (floor 6) is read too')
    s = WG.Surface(m, walk, [], 116, stock=True)
    before = WC.world_faults(m, walk, s, {7}, view=True)['view_black'][0]
    new = WC.fill_view_black(s, m, walk, {}, [], [], WC.seen_floors(walk, {7}), None)
    ok(before and len(new) == before and {m[k]['ground'] for k in new} == {WC.ROCK_FILL}, 'the black round the cave is rock: %d of %d' % (len(new), before))
    ok(not WC.world_faults(m, walk, s, {7}, view=True)['view_black'][0], 'no black left round the cave')


for f in (test_underground, test_square, test_prizes, test_hall, test_portal_on_the_map, test_city_objects, test_portal_court, test_craft, test_districts, test_tree, test_sent_map_portal, test_floors, test_opened, test_opened_between_floors, test_coast):
    f()
print('campaign_look_test: %d checks, %d failure(s)' % (COUNT[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
