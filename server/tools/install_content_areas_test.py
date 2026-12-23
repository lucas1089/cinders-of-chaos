#!/usr/bin/env python3
"""python3 -I server/tools/install_content_areas_test.py : install_content_areas.py on a synthetic tiny world (a room
of one alcove module and an end with its temple teleport, a tiny compiled area): the dry run writes nothing; the
install grows the room by copying the module (no teleport in the copies), moves the end with its teleport
destination, places the area, adds its spawns and two display monsters per slot, writes the places file; a second run
changes nothing; a taken target tile, an area on map tiles and a changed plan are refused; a fixed area (the
chronicle folder) is placed at its origin with its spawns but gets no teleport and no places line; a fixed plan without
an origin is left out; two areas on one tile are refused. No base server needed."""
import glob, hashlib, json, os, re, shutil, struct, sys, tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools', 'map'))
import install_content_areas as T  # noqa: E402
import otbm  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


G, WALL, COUNTER, SIGN, PORTAL, STONE = 100, 200, 1642, 5360, 1387, 1421
Z = 6
ROWS = (9, 17)


def esc(b):
    return T._esc(b)


def otbm_file(tiles):
    root = b'\xFE' + esc(bytes([0]) + struct.pack('<IHHII', 2, 65000, 65000, 3, 57))
    md = b'\xFE' + esc(bytes([2]))
    towns = b'\xFE' + esc(bytes([12])) + b'\xFF'
    return b'\x00\x00\x00\x00' + root + md + T.tile_nodes(tiles) + towns + b'\xFF\xFF'


def tile(*ids, flags=1, tele=None):
    items = []
    for i in ids:
        items.append((i, {'tele': tele} if (i == PORTAL and tele) else {}))
    return dict(ground=None, items=items, flags=flags)


def room_tiles():
    """module columns 10..13 (gap, wall, teleport, wall; copied from column 14 on: teleports at 16 and 20), the end columns 14..15 with a temple teleport at 14,13"""
    t = {}
    for y in range(ROWS[0], ROWS[1] + 1):
        corridor = 12 <= y <= 14
        t[(10, y, Z)] = tile(G) if corridor else tile(G, WALL)
        for x in (11, 13):
            if y in (10, 16):
                t[(x, y, Z)] = tile(G, flags=0)  # the closed cells
            else:
                t[(x, y, Z)] = tile(G) if corridor else tile(G, WALL)
        col = {9: (G, COUNTER, SIGN), 10: (G, COUNTER), 11: (G, PORTAL, STONE), 15: (G, PORTAL, STONE), 16: (G, COUNTER),
               17: (G, COUNTER, SIGN)}.get(y, (G,))
        t[(12, y, Z)] = tile(*col)
    for y in range(11, 16):
        t[(14, y, Z)] = tile(G, PORTAL, tele=(500, 500, 7)) if y == 13 else tile(G, WALL)
    for y in range(12, 15):
        t[(15, y, Z)] = tile(G, WALL)
    return t


CFG = {
    'aid': 47930, 'items': {'portal': PORTAL, 'sign': SIGN}, 'displaySpawntime': 90,
    'room': {'z': Z, 'rows': list(ROWS), 'teleportRows': [11, 15], 'cellRows': [10, 16], 'signRows': [9, 17],
             'east': {'module': [10, 13], 'cap': [14, 15], 'modules': 2}, 'back': {'x': 11, 'y': 13, 'z': Z}},
    'plans': [{'id': 'tiny_hunt', 'monster': 'Bog Rat'}, {'id': 'other_hunt', 'monster': 'Bat'}],
}


def make_area(out, pid, origin, n=3, ground=G):
    os.makedirs(out, exist_ok=True)
    ox, oy, oz = origin
    tiles = {(ox + i, oy, oz): dict(ground=ground, items=[], flags=0) for i in range(n)}
    tiles[(ox + 1, oy, oz)]['items'] = [(PORTAL, {'aid': 47951})]
    open(os.path.join(out, pid + '.otbm'), 'wb').write(otbm_file(tiles))
    json.dump({'id': pid, 'name': pid.replace('_', ' ').title(), 'origin': list(origin), 'arrival': [ox, oy, oz],
               'exit': {'at': [ox + 1, oy, oz], 'aid': 47951, 'to': None}},
              open(os.path.join(out, pid + '.json'), 'w'))
    open(os.path.join(out, pid + '-spawn.xml'), 'w').write(
        '<?xml version="1.0"?>\n<spawns>\n\t<spawn centerx="%d" centery="%d" centerz="%d" radius="1">\n'
        '\t\t<monster name="Bog Rat" x="0" y="0" z="%d" spawntime="60" />\n\t</spawn>\n</spawns>\n' % (ox + 2, oy, oz, oz))


def setup(root, extra=None, drop=()):
    srv = os.path.join(root, 'srv')
    os.makedirs(os.path.join(srv, 'data', 'world'))
    os.makedirs(os.path.join(srv, 'data', 'scripts'))
    open(os.path.join(srv, 'config.lua'), 'w').write('mapName = "w"\n')
    world = room_tiles()
    world.update(extra or {})
    for p in drop:
        world.pop(p, None)
    open(os.path.join(srv, 'data', 'world', 'w.otbm'), 'wb').write(otbm_file(world))
    open(os.path.join(srv, 'data', 'world', 'w-spawn.xml'), 'w').write(
        '<?xml version="1.0"?>\n<spawns>\n\t<spawn centerx="11" centery="10" centerz="6" radius="1">\n'
        '\t\t<monster name="Hydra" x="0" y="0" z="6" spawntime="120" />\n\t</spawn>\n</spawns>\n')
    plans = os.path.join(root, 'plans')
    os.makedirs(plans)
    comp = {}
    for pid, origin in (('tiny_hunt', (1000, 1000, 7)), ('other_hunt', (1100, 1000, 8))):
        json.dump({'id': pid, 'name': pid, 'level': [300, 400] if pid == 'tiny_hunt' else [500, 600],
                   'origin': dict(zip('xyz', origin))}, open(os.path.join(plans, pid + '.json'), 'w'))
        comp[pid] = os.path.join(root, 'out', pid)
        make_area(comp[pid], pid, origin)
    return srv, plans, comp


def digest(srv):
    h = hashlib.sha1()
    for rel in ('data/world/w.otbm', 'data/world/w-spawn.xml', 'data/lib/chaos_hunt_places.lua'):
        p = os.path.join(srv, rel)
        h.update(open(p, 'rb').read() if os.path.exists(p) else b'-')
    return h.hexdigest()


def run(srv, plans, comp, **kw):
    log = []
    kw.setdefault('fixed_dirs', ())
    res = T.run(os.path.join(srv, 'data'), plans_dir=plans, config=CFG, compiled=comp, log=log.append, **kw)
    return res, log


BLOCK = {WALL, COUNTER}


def map_state(srv):
    """(stacks, teleport destinations, flags) of the synthetic world as written"""
    m = otbm.load_otbm(os.path.join(srv, 'data', 'world', 'w.otbm'))
    stacks, flags = {}, {}
    for i in range(len(m.tiles['x'])):
        p = (int(m.tiles['x'][i]), int(m.tiles['y'][i]), int(m.tiles['z'][i]))
        stacks[p] = [int(a) for a in m.stack(i)]
        flags[p] = int(m.tiles['flags'][i])
    tele = {(int(m.tiles['x'][i]), int(m.tiles['y'][i]), int(m.tiles['z'][i])): tuple(d) for i, _iid, d in otbm.teleports(m, [PORTAL])}
    return stacks, tele, flags


def reachable(stacks, start, z):
    """tiles of floor z a player reaches from start (a tile with a wall or a counter blocks)"""
    seen, todo = {start}, [start]
    while todo:
        x, y, _z = todo.pop()
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + d[0], y + d[1], z)
            if q in seen or q not in stacks or BLOCK & set(stacks[q]):
                continue
            seen.add(q)
            todo.append(q)
    return seen


def hall_order_checks(root):
    import hall_order as H
    # the band of the monsters around a destination: weighted 15th-85th percentile, to 5s
    # the band of the monsters around a destination: weighted 20th-80th percentile to 5s, and the median (its level)
    check(H.band([(42, 10), (73, 10), (124, 1)]) == (40, 75, 73), 'band %s' % (H.band([(42, 10), (73, 10), (124, 1)]),))
    check(H.band([(10, 8), (400, 1)])[2] == 10, 'one strong monster does not move the level')
    check(H.band([]) is None and H.band([(3, 1)]) == (1, 6, 3), 'band edge cases')
    pts = [(105, 100, 7, 'Rat')] * 6 + [(110, 100, 7, 'Dragon')] * 4 + [(300, 300, 7, 'Demon')] * 9
    got = H.hunt_band(pts, {'rat': 5, 'dragon': 42, 'demon': 124}, (100, 100, 7))
    check(got and got[3] == ['Rat', 'Dragon'] and got[0] == 5, 'monsters near the destination only: %s' % (got,))
    down = [(130, 100, 10, 'Demon')] * 9
    got = H.hunt_band(down, {'demon': 124}, (100, 100, 7))
    check(got and got[3] == ['Demon'] and got[2] == 124, 'a cave whose hunt is three floors down: %s' % (got,))
    check(H.hunt_band([], {}, (100, 100, 7)) is None, 'nothing spawns: no band')
    # a teleport tile read from the map and written back unchanged but for the teleport
    t = dict(flags=1, ground=G, items=[(PORTAL, {'tele': (700, 700, 7)}), (STONE, {})])
    raw = T.tile_nodes({(12, 11, Z): t})
    s = raw.index(b'\xFE', 1)  # the tile node inside its area node
    tile_raw = raw[s:-1]
    back = H.parse_tile(tile_raw, (12, 11, Z))
    check(back == t, 'tile parsed back: %s' % back)
    check(H.with_portal(back, PORTAL, None)['items'] == [(STONE, {})], 'teleport taken off')
    check(H.with_portal(back, PORTAL, (1, 2, 3))['items'][0] == (PORTAL, {'tele': (1, 2, 3)}), 'teleport put on')
    cfg = json.loads(json.dumps(CFG))
    cfg['hall'] = {'enabled': True, 'floors': [Z], 'x': [0, 40], 'endRow': 13, 'temple': [500, 500, 7], 'labels': [],
                   'closed': {'wall': WALL, 'decor': [STONE]}}
    # two base hunts on the module's teleports (12,11) and (12,15): one low, one high; the content hunts in between
    extra = {(12, 11, Z): tile(G, PORTAL, STONE, tele=(700, 700, 7)), (12, 15, Z): tile(G, PORTAL, STONE, tele=(710, 700, 7)),
             (30, 11, Z): tile(G, PORTAL, tele=(800, 800, 7)),
             # the hunts' own ways back, beside their arrival: in front of the teleport where the base server had it
             (701, 700, 7): tile(G, PORTAL, tele=(12, 12, Z)), (711, 701, 7): tile(G, PORTAL, tele=(12, 14, Z))}
    srv, plans, comp = setup(os.path.join(root, 'hallorder'), extra)
    csvp = os.path.join(root, 'hallorder', 'hall_hunts.csv')
    rows = [dict(id='base_6_12_11', z=Z, x=12, y=11, dest_x=700, dest_y=700, dest_z=7, name='Rat', lo=10, hi=40,
                 display='Hydra', spawntime=120, monsters='Rat'),
            dict(id='base_6_12_15', z=Z, x=12, y=15, dest_x=710, dest_y=700, dest_z=7, name='Dragon', lo=600, hi=700,
                 display='', spawntime=120, monsters='Dragon'),
            dict(id='base_6_30_11', z=Z, x=30, y=11, dest_x=800, dest_y=800, dest_z=7, kind='not a hunt', name='Hunt',
                 lo=1, hi=5, display='', spawntime=120, monsters='', note='a city')]
    H.write_csv(rows, csvp)
    check(H.read_csv(csvp)[0]['lo'] == 10, 'the CSV reads back')

    def go(**kw):
        return T.run(os.path.join(srv, 'data'), plans_dir=plans, config=cfg, compiled=comp, log=lambda s: None,
                     fixed_dirs=(), hall_csv=csvp, **kw)
    res = go()
    hall = res['hall']['assign']
    check(set(hall) == {'base_6_12_11', 'base_6_12_15', 'tiny_hunt', 'other_hunt'}, 'every hunt once, the city out: %s' % hall)
    seq = sorted(hall, key=lambda k: (hall[k][0], hall[k][1]))
    check(seq == ['base_6_12_11', 'tiny_hunt', 'other_hunt', 'base_6_12_15'], 'ascending along the corridor: %s' % seq)
    stacks, tele, flags = map_state(srv)
    check(tele.get((12, 11, Z)) == (700, 700, 7), 'the low base hunt keeps its teleport')
    check(tele.get((30, 11, Z)) == (800, 800, 7), 'a teleport that is not a hunt stays where it is')
    check(PORTAL not in stacks[(12, 15, Z)] and stacks[(12, 15, Z)] == [G, STONE], 'its old place is free for a content hunt: %s' % stacks[(12, 15, Z)])
    check(tele.get(hall['base_6_12_15']) == (710, 700, 7), 'the high base hunt moved with its destination: %s' % tele)
    moved = hall['base_6_12_15']
    check(tele.get((711, 701, 7)) == H.front_of(cfg['room'], moved) != (12, 14, Z) and tele.get((701, 700, 7)) == (12, 12, Z),
          'the moved hunt\'s way back leads in front of its new teleport, the other one\'s stays: %s' % tele)
    check(all(flags[p] == 1 for p in stacks if p[2] == Z and 12 <= p[1] <= 14), 'the corridor stays PZ')
    check(flags[(11, 10, Z)] == 0 and flags[(15, 10, Z)] == 0, 'the cells stay non-PZ')
    seen = reachable(stacks, (11, 13, Z), Z)
    check(all(tuple(p) in seen for p in hall.values()), 'every teleport reachable from the corridor')
    sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
    check('chaoshunt="base_6_12_11">\n\t\t<monster name="Hydra"' in sp and sp.count('name="Hydra"') == 2,
          'the base display monster follows its hunt (the old unmarked block taken over)')
    pl = open(os.path.join(srv, 'data', 'lib', 'chaos_hunt_places.lua')).read()
    check('hall = true' in pl and ('{id = "base_6_12_15", name = "Dragon", level = {%d, %d}' % (600 * H.base_level_mult(), 700 * H.base_level_mult())) in pl and 'floors = {' in pl,
          'places file: the base hunts (hunting levels: the CSV x baseLevelMult) and the floors')
    check(H.hunting_rows([{'lo': 5, 'hi': 10, 'level': 7, 'x': 3}], 3) == [{'lo': 15, 'hi': 30, 'level': 21, 'x': 3}], 'hunting_rows')
    free = [(x, y, Z) for x in (12, 16, 20) for y in (11, 15) if (x, y, Z) not in hall.values()]
    check(len(free) == 2 and all(stacks[p] == [G, WALL] for p in free),
          'the rooms no hunt takes are closed: a wall on the teleport tile, the ring off: %s' % [(p, stacks[p]) for p in free])
    check(all(WALL not in stacks[tuple(p)] for p in hall.values()), 'the rooms in use stay open')
    once = digest(srv)
    go()
    check(digest(srv) == once, 'hall order: a second run changes nothing')
    # --remove-hall: the base hunts back where they were, the content hunts in the wing
    res = go(hall_on=False)
    stacks, tele, flags = map_state(srv)
    check(tele.get((12, 11, Z)) == (700, 700, 7) and tele.get((12, 15, Z)) == (710, 700, 7), 'remove: base teleports back')
    check(tele.get((711, 701, 7)) == (12, 14, Z), 'remove: the way back leads to the old place again')
    check(PORTAL not in stacks[(16, 15, Z)], 'remove: the wing slot free again')
    check(all(WALL not in stacks[p] and STONE in stacks[p] for p in free), 'remove: the closed rooms open again: %s' % [stacks[p] for p in free])
    check(res['slots'] == {'tiny_hunt': (16, 11, Z), 'other_hunt': (16, 15, Z)}, 'remove: content hunts in the wing %s' % res['slots'])
    pl = open(os.path.join(srv, 'data', 'lib', 'chaos_hunt_places.lua')).read()
    check('hall = false' in pl, 'remove: places file says so')
    again = digest(srv)
    go(hall_on=False)
    check(digest(srv) == again, 'remove: a second run changes nothing')
    go()
    stacks, tele, _f = map_state(srv)
    check(tele.get(hall['base_6_12_15']) == (710, 700, 7) and PORTAL not in stacks[(12, 15, Z)], 'order again after a remove')
    # the order changes on a later install (beta report 2026-10-22: a hunt's level changed; seven ways back led in
    # front of another hunt's teleport): each way back follows its own hunt, by the arrival beside it
    rows[0] = dict(rows[0], lo=900, hi=950)
    H.write_csv(rows, csvp)
    res = go()
    hall = res['hall']['assign']
    seq = sorted(hall, key=lambda k: (hall[k][0], hall[k][1]))
    check(seq[-1] == 'base_6_12_11', 'reorder: the Rat hunt last now: %s' % seq)
    stacks, tele, _f = map_state(srv)
    check(tele.get((701, 700, 7)) == H.front_of(cfg['room'], hall['base_6_12_11'])
          and tele.get((711, 701, 7)) == H.front_of(cfg['room'], hall['base_6_12_15']),
          'reorder: each way back leads in front of its own hunt\'s teleport: %s' % tele)
    once = digest(srv)
    go()
    check(digest(srv) == once, 'reorder: a second run changes nothing')
    rows[0] = dict(rows[0], lo=10, hi=40)
    H.write_csv(rows, csvp)
    # too few slots: refused
    rows.append(dict(rows[0], id='base_6_99_11', x=99))
    H.write_csv(rows, csvp)
    try:
        go(dry=True)
        check(False, 'a base hunt off the hall refused')
    except (T.InstallError, H.HallError) as e:
        check('not a tile of the map' in str(e), 'refused: %s' % e)


QP1, QP2, REWARD, CHEST, BOOTH = 5023, 11796, 2160, 29327, 1500


def text_attr(text):
    b = text.encode('latin-1')
    return bytes([6]) + struct.pack('<H', len(b)) + b


def tile_at(srv, pos):
    """a tile of the written map, parsed with every attribute (hall_order.parse_tile)"""
    import hall_order as H
    path = os.path.join(srv, 'data', 'world', 'w.otbm')
    data = open(path, 'rb').read()
    s, e = T.tile_ranges(data, [pos])[pos]
    return H.parse_tile(data[s:e + 1], pos)


def lay0_rect(cfg, qrows):
    import hall_quests as HQ
    return HQ.layout_grid(dict(cfg['hall']['quests']), cfg['room'], qrows)['rect']


def tele_of(srv, pos):
    return map_state(srv)[1].get(pos)


def wing_ground_checks(root):
    """a wing of the ground floor copied from floor 6, whose outer wall stands on no ground and whose module lacks a
    tile where the old end stood: every tile of the wing gets a ground (no black, unmapped square), a base hunt's
    teleport goes after the ground, its way back follows it to the new floor; a second run changes nothing"""
    import hall_order as H
    cfg = json.loads(json.dumps(CFG))
    cfg['room']['wings'] = [{'z': 7, 'from': Z, 'sweep': True, 'east': {'modules': 1}}]
    cfg['hall'] = {'enabled': True, 'floors': [7, Z], 'levels': [{'z': 7, 'max': 450}, {'z': Z}], 'x': [0, 40],
                   'endRow': 13, 'temple': [500, 500, 7], 'labels': []}
    extra = {(10, 9, Z): dict(ground=None, items=[(WALL, {})], flags=1),  # floor 6's outer wall on no ground
             (12, 11, Z): tile(G, PORTAL, STONE, tele=(700, 700, 7)),
             (701, 700, 7): tile(G, PORTAL, tele=(12, 12, Z))}
    for y in range(ROWS[0] - 1, ROWS[1] + 2):  # the ground floor: its end (two columns) and the lawn east of it
        for x in range(14, 27):
            corridor = 12 <= y <= 14
            if x in (14, 15) and ROWS[0] <= y <= ROWS[1]:
                extra[(x, y, 7)] = tile(G) if corridor else tile(G, WALL)
            else:
                extra[(x, y, 7)] = tile(G, flags=0)
    srv, plans, comp = setup(os.path.join(root, 'wing'), extra, drop=[(11, 17, Z)])  # no module tile there
    csvp = os.path.join(root, 'wing', 'hall_hunts.csv')
    H.write_csv([dict(id='base_6_12_11', z=Z, x=12, y=11, dest_x=700, dest_y=700, dest_z=7, name='Rat', lo=10, hi=40,
                      level=20, display='Rat', spawntime=120, monsters='Rat')], csvp)

    def go(c=cfg, log=lambda s: None):
        return T.run(os.path.join(srv, 'data'), plans_dir=plans, config=c, compiled=comp, log=log,
                     fixed_dirs=(), hall_csv=csvp, kinds=({G}, set()))
    res = go()
    stacks, tele, _f = map_state(srv)
    box = [(x, y, 7) for x in range(14, 20) for y in range(ROWS[0], ROWS[1] + 1)]
    bad = [p for p in box if p not in stacks or not stacks[p] or stacks[p][0] != G]
    check(not bad, 'every tile of the ground floor\'s wing has a ground: %s' % [(p, stacks.get(p)) for p in bad])
    check(stacks.get((14, 9, 7)) == [G, WALL], 'the outer wall copied from floor 6 stands on ground: %s' % stacks.get((14, 9, 7)))
    check(stacks.get((15, 17, 7)) == [G], 'the old end tile without a copy over it is ground, not a hole: %s' % stacks.get((15, 17, 7)))
    at = res['hall']['assign']['base_6_12_11']
    check(at[2] == 7 and stacks[at][:2] == [G, PORTAL], 'the base hunt on the ground floor, its teleport after the ground: %s %s' % (at, stacks.get(at)))
    check(tele.get((701, 700, 7)) == H.front_of(cfg['room'], at), 'its way back leads to the new floor: %s' % (tele.get((701, 700, 7)),))
    once = digest(srv)
    go()
    check(digest(srv) == once, 'wing ground: a second run changes nothing')
    # the config raised the wing's modules since (2026-10-30, z 7: 8 to 9): its grown alcove is not lawn to sweep, the
    # wing grows on from its ends (the sweep check refused the alcove's teleport before)
    cfg2 = json.loads(json.dumps(cfg))
    cfg2['room']['wings'][0]['east']['modules'] = 2
    logs = []
    go(cfg2, logs.append)
    check(any('grown by east 1 modules already' in l for l in logs), 'wing regrow: %s' % logs[-6:])
    stacks, tele, _f = map_state(srv)
    check(tele.get((701, 700, 7)) == H.front_of(cfg['room'], at), 'wing regrow: the base hunt keeps its teleport')
    twice = digest(srv)
    go(cfg2)
    check(digest(srv) == twice, 'wing regrow: a second run changes nothing')


class DictWorld:
    """a World over {pos: tile} (room_layout / room_state reads)"""

    def __init__(self, tiles):
        self.t = tiles
        self.tele = {}

    def has(self, p):
        return p in self.t

    def stack(self, p):
        return [i for i, _a in self.t[p]['items']] if p in self.t else None

    def flags(self, p):
        return self.t[p]['flags'] if p in self.t else 0

    def house(self, p):
        return 0


def upper_wing_checks():
    """O375: a wing of an upper floor without `sweep` (z 5 above the grown floor 6): the alcoves come from floor 6, the
    end is the floor's own and moves out; it grows only where the map has no tile, else it is refused, nothing written"""
    up = Z - 1
    base = room_tiles()
    world = dict(base)
    for (x, y, z), t in base.items():
        if x in (14, 15):  # the upper floor has its own end (with its temple teleport)
            world[(x, y, up)] = json.loads(json.dumps(t))
    wing = {'z': up, 'from': Z, 'east': {'modules': 1}}
    lay = T.room_layout(DictWorld(world), CFG['room'], PORTAL, wing=wing)
    check(lay['z'] == up and all(p[2] == up for p in lay['tiles']), 'upper wing: every new tile on its own floor')
    check(sorted({p[0] for p in lay['module']}) == [14, 15, 16, 17], 'upper wing: one module of floor 6 copied: %s'
          % sorted({p[0] for p in lay['module']}))
    check({p[0] for p in lay['caps']} == {18, 19} and {p[0] for p in lay['old']} == {14, 15}, 'upper wing: its end moves out by 4')
    check([s['teleport'] for s in lay['slots']] == [(16, 11, up), (16, 15, up)], 'upper wing: two new slots %s' % lay['slots'])
    check(T.room_state(DictWorld(world), lay, PORTAL) == 'todo', 'upper wing: grows over empty floor')
    taken = dict(world)
    taken[(17, 13, up)] = tile(G)
    try:
        T.room_state(DictWorld(taken), lay, PORTAL)
        check(False, 'upper wing: a tile of the map where it would grow is refused')
    except T.InstallError as e:
        check('taken' in str(e) and 'nothing written' in str(e), 'upper wing refused: %s' % e)


def floor_rule_checks():
    """the owner's floors by level: z 7 for levels 1-500, z 6 for 501-1000, z 5 for the rest (hall.levels)"""
    import hall_order as H
    hall = {'floors': [7, 6, 5], 'levels': [{'z': 7, 'max': 500}, {'z': 6, 'max': 1000}, {'z': 5}]}
    got = [H.floor_for(hall, lv) for lv in (1, 60, 500, 501, 1000, 1001, 5000)]
    check(got == [7, 7, 7, 6, 6, 5, 5], 'floor of a level: %s' % got)
    check([H.floor_range_text(hall, z) for z in (7, 6, 5)] == ['1-500', '500-1000', '1000+'], 'floor ranges')
    check(H.floor_bands({}, [], hall) == [dict(z=7, level=[1, 500]), dict(z=6, level=[500, 1000]), dict(z=5, level=[1000, 0])],
          'floor bands with the rule: %s' % H.floor_bands({}, [], hall))
    hunts = [dict(id='low', lo=5, hi=10, level=8), dict(id='mid', lo=600, hi=700, level=650),
             dict(id='top', lo=1500, hi=1600, level=1550), dict(id='low2', lo=20, hi=30, level=25)]
    slots = [dict(teleport=(x, 11, z)) for z in (7, 6, 5) for x in (10, 14)]
    got = H.assign(hunts, slots, hall)
    check({k: v['teleport'] for k, v in got.items()} == {'low': (10, 11, 7), 'low2': (14, 11, 7), 'mid': (10, 11, 6),
                                                         'top': (10, 11, 5)}, 'hunts on the floor of their level, ascending: %s' % got)
    check(H.check_ascending(got, hunts, hall) == [], 'no ordering problem: %s' % H.check_ascending(got, hunts, hall))
    try:
        H.assign(hunts + [dict(id='low3', lo=1, hi=5, level=3)], [s for s in slots if s['teleport'][2] != 7] + slots[:1], hall)
        check(False, 'a floor with too few slots refused')
    except H.HallError as e:
        check('floor 7' in str(e) and 'grow' in str(e), 'refused, names the floor: %s' % e)


def capacity_checks():
    """every floor of the live hall has a slot for each hunt that belongs on it (hall.capacity, the base hunts of
    hall_hunts.csv and every plan of areaplan/plans by hall.levels): a new plan that overfills a floor fails here, not
    in the server's update (2026-10-24: the 38th hunt of floor 6 rolled an update back)"""
    import hall_order as H
    cfg = T.load_config()
    hall = cfg['hall']
    rows = H.hunts_of(H.hunting_rows(H.read_csv()))
    hunts = [dict(id=r['id'], lo=r['lo'], hi=r['hi'], level=r['level']) for r in rows]
    for f in sorted(glob.glob(os.path.join(HERE, 'areaplan', 'plans', '*.json'))):
        p = json.load(open(f))
        hunts.append(dict(id=p['id'], lo=p['level'][0], hi=p['level'][1], level=None))
    cap = {c['z']: c['slots'] for c in hall['capacity']}
    check(sorted(cap) == sorted(hall['floors']), 'hall.capacity names every floor: %s' % cap)
    for z in hall['floors']:
        n = sum(1 for h in hunts if H.floor_for(hall, H.level_of(h)) == z)
        check(n <= cap.get(z, 0), 'floor %d: %d hunts for %d slots: grow the room (room.east / west modules or '
              'room.wings) and raise hall.capacity' % (z, n, cap.get(z, 0)))


def quest_hall_checks(root):
    """the base quests leave the level-ordered floor: each alcove (teleport with destination and unique id, the sign with
    its text, the rewards on show with their attributes) moves tile for tile to the quest hall, the way back from the
    quest leads in front of the new alcove, the reward chests are gone; a second run changes nothing; --remove-hall
    puts the quests back"""
    import hall_order as H
    import hall_quests as Q
    QZ = 7  # the quests stand on the entry floor, the room's module on Z
    cfg = json.loads(json.dumps(CFG))
    cfg['items'] = {'portal': PORTAL, 'sign': SIGN, 'questPortals': [QP1, QP2]}
    cfg['hall'] = {'enabled': True, 'floors': [QZ, Z], 'levels': [{'z': QZ, 'max': 500}, {'z': Z}], 'x': [0, 60], 'endRow': 13, 'temple': [500, 500, 7], 'labels': [],
                   'quests': {'z': QZ, 'origin': {'x': 30, 'y': 20}, 'connector': {'x': 26}, 'step': 4,
                              'model': {'x': 12, 'z': Z},
                              'chests': [{'x': 36, 'y': 25, 'item': CHEST, 'uid': 34801, 'rows': [23, 25]}]}}
    q1, q2 = (700, 700, 7), (710, 700, 7)

    def t(*items, flags=0):
        return dict(ground=None, items=[(G, {})] + list(items), flags=flags)
    extra = {
        (12, 11, QZ): t((QP1, {'tele': q1, 'uid': 44001}), (STONE, {}), flags=1),
        (12, 15, QZ): t((QP2, {'tele': q2}), (STONE, {}), flags=1),
        (11, 10, QZ): t((REWARD, {'uid': 44002, 'raw': bytes([15, 3])})),
        (13, 10, QZ): t((REWARD + 1, {})),
        (11, 16, QZ): t((REWARD + 2, {'raw': bytes([15, 7])})),
        (13, 16, QZ): t((REWARD + 3, {})),
        (12, 9, QZ): t((COUNTER, {}), (SIGN, {'raw': text_attr('Quest A')})),
        # the counter between the two cells holds rewards too (the base hall: the beta showed them left behind)
        (12, 10, QZ): t((COUNTER, {}), (REWARD + 4, {}), flags=1),
        (12, 16, QZ): t((COUNTER, {}), (REWARD + 5, {}), flags=1),
        # the alcove's east divider: a wall (the quest hall's far end is closed with it)
        (14, 11, QZ): t((WALL, {}), flags=1),
        (12, 17, QZ): t((COUNTER, {}), (SIGN, {'raw': text_attr('Quest B')})),
        # the quest sites' way back, and a teleport nearby that is not one
        (701, 700, 7): t((PORTAL, {'tele': (12, 12, QZ)})),
        (711, 700, 7): t((PORTAL, {'tele': (12, 14, QZ)})),
        (702, 700, 7): t((PORTAL, {'tele': (5, 5, QZ)})),
        # the reward chest and its booth
        (36, 23, QZ): t((BOOTH, {})), (36, 24, QZ): t((BOOTH, {})), (36, 25, QZ): t((CHEST, {'uid': 34801})),
    }
    for x in range(10, 15):  # every tile of the old alcoves exists on the map
        for y in range(9, 18):
            extra.setdefault((x, y, QZ), t())
    for y in (12, 13, 14):  # the hall's corridor on the quest floor
        extra[(12, y, QZ)] = t(flags=1)
    for x in range(24, 41):  # the plaza's ground where the quest hall goes
        for y in range(19, 30):
            extra.setdefault((x, y, QZ), t())
    srv, plans, comp = setup(os.path.join(root, 'quests'), extra)
    csvp = os.path.join(root, 'quests', 'hall_hunts.csv')
    base = dict(spawntime=120, display='', monsters='', lo=0, hi=0, level=0)
    rows = [dict(base, id='base_7_12_11', z=QZ, x=12, y=11, dest_x=700, dest_y=700, dest_z=7, kind='quest', name='Quest A'),
            dict(base, id='base_7_12_15', z=QZ, x=12, y=15, dest_x=710, dest_y=700, dest_z=7, kind='quest', name='Quest B'),
            dict(base, id='base_6_12_11', z=Z, x=12, y=11, dest_x=900, dest_y=900, dest_z=7, name='Dragon', lo=600, hi=700, level=650, monsters='Dragon'),
            dict(base, id='base_6_12_15', z=Z, x=12, y=15, dest_x=910, dest_y=900, dest_z=7, name='Demon', lo=900, hi=1100, level=1000, monsters='Demon'),
            dict(base, id='low_cave', z='', x='', y='', dest_x=800, dest_y=800, dest_z=7, kind='hunt', name='Rat', lo=5, hi=10,
                 level=8, display='Hydra', monsters='Rat')]
    H.write_csv(rows, csvp)
    before = {p: tile_at(srv, p) for p in extra}

    def go(**kw):
        return T.run(os.path.join(srv, 'data'), plans_dir=plans, config=cfg, compiled=comp, log=lambda s: None,
                     fixed_dirs=(), hall_csv=csvp, **kw)
    res = go()
    qrows = H.quests_of(H.read_csv(csvp))
    lay = Q.layout(cfg['hall']['quests'], cfg['room'], qrows)
    al = {a['id']: a for a in lay['alcoves']}
    check(al['base_7_12_11']['new'] == (30, 22, QZ) and al['base_7_12_15']['new'] == (30, 26, QZ), 'quest hall: the north alcove above the corridor, the south one below: %s' % [a['new'] for a in lay['alcoves']])
    for a in lay['alcoves']:
        for old, new in a['tiles'].items():
            if old not in before:  # the map has no tile there: the quest hall has plain floor
                continue
            check(tile_at(srv, new) == before[old], 'alcove tile %s -> %s moved with every attribute: %s vs %s' % (old, new, tile_at(srv, new), before[old]))
    tele_tile = tile_at(srv, (30, 22, QZ))
    check(tele_tile['items'][1] == (QP1, {'tele': q1, 'uid': 44001}), 'the quest teleport keeps its destination and unique id')
    check(tile_at(srv, (29, 21, QZ))['items'][1] == (REWARD, {'uid': 44002, 'raw': bytes([15, 3])}), 'the reward on show keeps its unique id and count')
    check(tile_at(srv, (30, 20, QZ))['items'][-1][1].get('raw') == text_attr('Quest A'), 'the sign keeps its text')
    check(tile_at(srv, (30, 26, QZ))['items'][1] == (QP2, {'tele': q2}), 'the south quest teleport moved')
    # the old alcoves: no quest teleport, bare cells, blank signs
    hunt_at = res['hall']['assign']['low_cave']
    for old in (al['base_7_12_11']['old'], al['base_7_12_15']['old']):
        items = [i for i, _a in tile_at(srv, old)['items']]
        check(QP1 not in items and QP2 not in items, 'old quest teleport gone at %s' % (old,))
    check(tile_at(srv, hunt_at)['items'][:2] == [(G, {}), (PORTAL, {'tele': (800, 800, 7)})],
          'the new low-level hunt takes the first free slot %s, its teleport after the ground' % (hunt_at,))
    for c in ((11, 10, QZ), (13, 10, QZ), (11, 16, QZ), (13, 16, QZ)):
        check([i for i, _a in tile_at(srv, c)['items']] == [G] and tile_at(srv, c)['flags'] == 0,
              'old cell %s bare and without protection zone like the model alcove\'s (a display monster can stand there)' % (c,))
    for c in ((12, 10, QZ), (12, 16, QZ)):
        check([i for i, _a in tile_at(srv, c)['items']] == [G, COUNTER], 'old counter %s without its rewards: %s' % (c, tile_at(srv, c)))
    check([i for i, _a in tile_at(srv, (30, 21, QZ))['items']] == [G, COUNTER, REWARD + 4], 'the counter\'s rewards moved with it')
    # the corridor's far end is closed with the hall's wall
    ends = lay['endwall']
    check(ends == [(33, 23, QZ), (33, 24, QZ), (33, 25, QZ)] and all(WALL in [i for i, _a in tile_at(srv, p)['items']] for p in ends),
          'the quest corridor\'s far end closed by a wall: %s' % [tile_at(srv, p) for p in ends])
    sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
    check('centerx="11" centery="10" centerz="7" radius="1" chaoshunt="low_cave">\n\t\t<monster name="Hydra"' in sp,
          'the display monster of the hunt in the old alcove stands in its cell')
    for sg in ((12, 9, QZ), (12, 17, QZ)):
        check(all(a.get('raw', b'') == b'' for i, a in tile_at(srv, sg)['items'] if i == SIGN), 'old sign %s blank' % (sg,))
    # the way back from the quest sites
    tele = map_state(srv)[1]
    check(tele.get((701, 700, 7)) == (30, 23, QZ) and tele.get((711, 700, 7)) == (30, 25, QZ), 'way back leads in front of the new alcoves: %s' % tele)
    check(tele.get((702, 700, 7)) == (5, 5, QZ), 'a teleport that does not lead to the hall is left alone')
    # the chest and its booth are gone
    check(all([i for i, _a in tile_at(srv, (36, y, QZ))['items']] == [G] for y in (23, 24, 25)), 'chest and booth removed')
    # reachable, and the corridor keeps its protection zone
    stacks, tele, flags = map_state(srv)
    seen = reachable(stacks, (26, 24, QZ), QZ)
    check((30, 23, QZ) in seen and (30, 25, QZ) in seen, 'both new fronts reachable from the connector')
    check(all(flags[(x, y, QZ)] == 1 for x in range(26, 33) for y in (23, 24, 25)), 'quest corridor and connector are protection zone')
    pl = open(os.path.join(srv, 'data', 'lib', 'chaos_hunt_places.lua')).read()
    check('quests = {label = {x = 31, y = 24, z = 7}, entrance = {x = 26, y = 24, z = 7}, count = 2}' in pl,
          'places file: the quest labels')
    once = digest(srv)
    state_once = map_state(srv)
    snap_spawn = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
    go()
    check(digest(srv) == once, 'quest hall: a second run changes nothing')
    # --remove-hall: the quests where they were, with everything
    go(hall_on=False)
    for a in lay['alcoves']:
        for old in a['tiles']:
            if old not in before:
                continue
            check(tile_at(srv, old) == before[old], 'remove: alcove tile %s restored: %s vs %s' % (old, tile_at(srv, old), before[old]))
    tele = map_state(srv)[1]
    check(tele.get((701, 700, 7)) == (12, 12, QZ) and tele.get((711, 700, 7)) == (12, 14, QZ), 'remove: way back leads to the old fronts')
    check([i for i, _a in tile_at(srv, (30, 22, QZ))['items']] == [G], 'remove: the quest hall is floor again')
    again = digest(srv)
    go(hall_on=False)
    check(digest(srv) == again, 'remove: a second run changes nothing')
    go()
    check(map_state(srv) == state_once, 'order again after a remove: the same tiles, teleports and flags')
    sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
    check(sp.count('chaoshunt=') == snap_spawn.count('chaoshunt='), 'order again after a remove: the same display monsters')
    # a unique id or an action id where the quest hall would go is refused
    srv2, plans2, comp2 = setup(os.path.join(root, 'quests2'), {**extra, (31, 24, QZ): t((BOOTH, {'aid': 9999}))})
    try:
        T.run(os.path.join(srv2, 'data'), plans_dir=plans2, config=cfg, compiled=comp2, log=lambda s: None, fixed_dirs=(),
              hall_csv=csvp)
        check(False, 'an action id under the quest hall refused')
    except T.InstallError as e:
        check('action id' in str(e), 'refused: %s' % e)
    # a wing that sweeps open ground: only decoration may go (no action id, unique id, teleport, sign)
    m2 = os.path.join(srv2, 'data', 'world', 'w.otbm')
    T.check_swept(m2, {(36, 23, QZ), (30, 22, QZ)}, PORTAL, cfg['items'], lambda s: None)
    for pos in ((31, 24, QZ), (12, 9, QZ), (12, 11, QZ)):
        try:
            T.check_swept(m2, {pos}, PORTAL, cfg['items'], lambda s: None)
            check(False, 'a swept tile with an action id, sign or teleport refused: %s' % (pos,))
        except T.InstallError as e:
            check('nothing written' in str(e), 'swept %s refused: %s' % (pos, e))
    # the quests move on from the quest hall over the pond to two rows round a corridor of the plaza (owner,
    # 2026-10-20: "you can overwrite this green region"); the earlier hall is taken back to the map's backup; a
    # teleport of the plaza on the corridor is a stray of an older layout and goes (owner, 2026-10-22, "teleports
    # perdidos": three portals on the carpet, two on bare tiles); the carpet is restored under it
    plaza = {}
    for x in range(44, 57):
        for y in range(39, 51):
            plaza[(x, y, QZ)] = t(flags=1)
    plaza[(48, 44, QZ)] = t((PORTAL, {'tele': (321, 321, 7)}), flags=1)
    plaza[(49, 45, QZ)] = dict(ground=None, items=[(PORTAL, {'tele': (322, 322, 7)})], flags=0)  # no ground at all
    plaza[(52, 45, QZ)] = t((PORTAL, {'tele': (0, 0, 0)}), flags=1)  # no destination
    import hall_quests as HQ
    srv5, plans5, comp5 = setup(os.path.join(root, 'quests5'), {**extra, **plaza})
    T.run(os.path.join(srv5, 'data'), plans_dir=plans5, config=cfg, compiled=comp5, log=lambda s: None, fixed_dirs=(),
          hall_csv=csvp)
    first = map_state(srv5)
    cfg5 = json.loads(json.dumps(cfg))
    q5 = cfg5['hall']['quests']
    q5['previous'] = {'origin': q5.pop('origin'), 'connector': q5.pop('connector'), 'step': q5.pop('step'), 'fill': 28915}
    q5.update({'north': {'y': 40, 'x': [50]}, 'south': {'y': 46, 'x': [50]}, 'corridor': {'x': [47, 53], 'y': [43, 45]}})
    logs = []
    T.run(os.path.join(srv5, 'data'), plans_dir=plans5, config=cfg5, compiled=comp5, log=logs.append, fixed_dirs=(),
          hall_csv=csvp)
    stacks, tele, flags = map_state(srv5)
    check(tile_at(srv5, (50, 42, QZ))['items'][1] == (QP1, {'tele': q1, 'uid': 44001})
          and tile_at(srv5, (50, 46, QZ))['items'][1] == (QP2, {'tele': q2}), 'quests moved on to the plaza rows')
    check(not any(i in (QP1, QP2) for p in lay0_rect(cfg, qrows) for i, _a in (tile_at(srv5, p)['items'] if p in stacks else [])),
          'no quest teleport left in the earlier quest hall')
    check(tile_at(srv5, (49, 41, QZ))['items'][1] == (REWARD, {'uid': 44002, 'raw': bytes([15, 3])}), 'with their rewards')
    check(tele.get((701, 700, 7)) == (50, 43, QZ) and tele.get((711, 700, 7)) == (50, 45, QZ), 'ways back to the new fronts: %s' % tele)
    cor = [(x, y, QZ) for x in range(47, 54) for y in (43, 44, 45)]
    check(not any(p in tele for p in cor), 'no portal on the corridor rows: %s' % [p for p in cor if p in tele])
    check(all(stacks.get(p) and stacks[p][0] == G and PORTAL not in stacks[p] for p in cor),
          'every corridor tile has its ground and no portal: %s' % [(p, stacks.get(p)) for p in cor if PORTAL in (stacks.get(p) or ())])
    check(any('stray teleport' in l for l in logs), 'the install says it took the strays off: %s' % logs[-8:])
    qdest = {q1, q2}
    portals = [p for p, st_ in stacks.items() if p[2] == QZ and 44 <= p[0] <= 56 and 39 <= p[1] <= 50 and (QP1 in st_ or QP2 in st_ or PORTAL in st_)]
    dests = {p: [at.get('tele') for _i, at in tile_at(srv5, p)['items'] if at.get('tele')] for p in portals}
    check(portals and all(d and all(x in qdest for x in d) and stacks[p][0] == G for p, d in dests.items()),
          'every portal of the plaza has ground and a destination of the plan: %s' % dests)
    lay5 = HQ.layout_rows(dict(q5), cfg['room'], qrows)
    ed5 = type('E', (), {'get': staticmethod(lambda p: tile_at(srv5, p))})
    check(HQ.audit(ed5, lay5, {G}) == [], 'audit finds nothing: %s' % HQ.audit(ed5, lay5, {G}))
    lay0 = HQ.layout_grid(dict(cfg['hall']['quests']), cfg['room'], qrows)
    check(all(stacks.get(p) == [G] for p in lay0['rect'] if p in plaza or (24 <= p[0] <= 40 and 19 <= p[1] <= 29)),
          'the earlier quest hall back as the backup has it: %s' % [(p, stacks.get(p)) for p in lay0['rect'][:3]])
    check(all(flags[(x, y, QZ)] == 1 for x in range(47, 54) for y in (43, 44, 45)), 'the plaza corridor is protection zone')
    once = digest(srv5)
    T.run(os.path.join(srv5, 'data'), plans_dir=plans5, config=cfg5, compiled=comp5, log=lambda s: None, fixed_dirs=(),
          hall_csv=csvp)
    check(digest(srv5) == once, 'moved on: a second run changes nothing')
    check(first != stacks, 'moved on: the map changed')
    # an earlier install lost a quest (a hunt's teleport took its alcove, the sign blank, the rewards still there): the
    # alcove moves to the quest hall all the same, its teleport made again from the CSV and the sign named
    lost = dict(extra)
    lost[(12, 11, QZ)] = t((PORTAL, {'tele': (999, 999, 7)}), (STONE, {}), flags=1)
    lost[(12, 9, QZ)] = t((COUNTER, {}), (SIGN, {}))
    srv4, plans4, comp4 = setup(os.path.join(root, 'quests4'), lost)
    T.run(os.path.join(srv4, 'data'), plans_dir=plans4, config=cfg, compiled=comp4, log=lambda s: None, fixed_dirs=(),
          hall_csv=csvp)
    got = tile_at(srv4, (30, 22, QZ))['items']
    check(got[:2] == [(G, {}), (PORTAL, {'tele': q1})] and all(a.get('tele') in (None, q1) for _i, a in got),
          'a lost quest\'s teleport made again in the quest hall: %s' % got)
    sg = [a for i, a in tile_at(srv4, (30, 20, QZ))['items'] if i == SIGN]
    check(sg and sg[0].get('raw') == text_attr('Quest A'), 'its sign named again: %s' % sg)
    check([i for i, _a in tile_at(srv4, (29, 21, QZ))['items']] == [G, REWARD], 'its rewards on show in the quest hall')
    check(PORTAL not in [i for i, _a in tile_at(srv4, (12, 11, QZ))['items']] or
          tele_of(srv4, (12, 11, QZ)) != (999, 999, 7), 'the stray hunt teleport is gone from the old alcove')
    once = digest(srv4)
    T.run(os.path.join(srv4, 'data'), plans_dir=plans4, config=cfg, compiled=comp4, log=lambda s: None, fixed_dirs=(),
          hall_csv=csvp)
    check(digest(srv4) == once, 'lost quest: a second run changes nothing')
    ways_back_install_checks(root, extra, cfg, rows)
    # a chest with another unique id is not removed (not ours)
    srv3, plans3, comp3 = setup(os.path.join(root, 'quests3'), {**extra, (36, 25, QZ): t((CHEST, {'uid': 1}))})
    try:
        T.run(os.path.join(srv3, 'data'), plans_dir=plans3, config=cfg, compiled=comp3, log=lambda s: None, fixed_dirs=(),
              hall_csv=csvp)
        check(False, 'a chest with another unique id refused')
    except T.InstallError as e:
        check('unique id' in str(e), 'refused: %s' % e)


def csv_name_checks():
    """the monsters of tools/hall_hunts.csv (name, display, monsters) are named as the installed server names them:
    install step monsternames renames the base monsters before contentareas runs, so an old name has no monster and
    its room no display (owner 2026-10-21: four low-level rooms stood empty: their CSV rows had the old names)"""
    import csv as _csv
    import hashlib
    import hall_order as H
    names = os.path.join(HERE, '..', 'data', 'monster', 'base_monster_names.csv')
    old = {r['sha256'] for r in _csv.DictReader(open(names, encoding='utf-8')) if r['kind'] == 'monster'}
    for r in H.read_csv():
        for n in [r['name'], r.get('display') or ''] + (r.get('monsters') or '').split('|'):
            if n:
                check(hashlib.sha256(n.lower().encode('utf-8')).hexdigest() not in old,
                      '%s: %r is an old monster name (use its Chaos name)' % (r['id'], n))


def display_cell_checks():
    """beta 2026-10-22 ("wrong monster in the showcase"): two teleports sharing one counter had no free cell beside
    them, so the base Dragons stayed in the cells behind them; the corridor's end teleports had no cells at all"""
    import hall_order as H
    room = {'teleportRows': [32254, 32258], 'cellRows': [32253, 32259], 'back': {'x': 31648}}
    tiles = {(31636, 32259, 6): [1, 2], (31637, 32259, 6): [1], (31638, 32259, 6): [1, 1642],
             (31640, 32259, 6): [1, 2], (31668, 32255, 5): [1, 5589], (31668, 32257, 5): [1, 5595]}

    class W:
        def stack(self, p):
            return tiles.get(p)

        def flags(self, p):
            return 0
    w = W()
    got = H.display_cells(w, room, (31637, 32258, 6))
    check(got == [(31637, 32259, 6)], 'no free cell beside: the cell behind the teleport: %s' % got)
    got = H.display_cells(w, room, (31637, 32258, 6), known={(31638, 32259, 6)})
    check(got == [(31638, 32259, 6)], 'a tile a spawn stands a monster on is a cell: %s' % got)
    end = {(31668, 32255, 5), (31668, 32257, 5)}
    got = H.display_cells(w, room, (31667, 32256, 5), known=end, end_row=32256)
    check(got == [(31668, 32255, 5), (31668, 32257, 5)], 'end teleport: its outer cells: %s' % got)
    check(H.display_cells(w, room, (31667, 32256, 5), end_row=32256) == [], 'end teleport: only known cells')
    check(H.display_cells(w, room, (31667, 32256, 5), known=end) == [], 'no end row: no cells')
    check(H.pz_cells(w, room, (31667, 32256, 5), known=end, end_row=32256) == [], 'no PZ: nothing to take off')

    class PZ(W):
        def flags(self, p):
            return 1 if p in end or p == (31638, 32259, 6) else 0
    # live 2026-11-04: the end cells of z 5 are corridor PZ ("Couldn't spawn monster" at every start)
    w = PZ()
    check(H.display_cells(w, room, (31667, 32256, 5), known=end, end_row=32256) == [], 'a PZ end cell is no cell')
    got = H.pz_cells(w, room, (31667, 32256, 5), known=end, end_row=32256)
    check(got == [(31668, 32255, 5), (31668, 32257, 5)], 'PZ end cells listed for take over: %s' % got)
    got = H.display_cells(w, room, (31637, 32258, 6), known={(31638, 32259, 6)})
    check(got == [(31637, 32259, 6)], 'a known PZ cell is no cell: %s' % got)
    check(H.spare_cell(w, room, (31638, 32258, 6), known={(31638, 32259, 6)}) is None, 'a known PZ tile is no spare cell')
    check(T.spawned_tiles('<spawns>\n\t<spawn centerx="11" centery="11" centerz="6" radius="1">\n'
                          '\t\t<monster name="Warlock" x="0" y="-1" z="6" spawntime="120" />\n\t</spawn>\n</spawns>\n')
          == {(11, 10, 6)}, 'spawned tiles: the monster\'s tile')


def second_install_checks():
    """what made a second install change a clean base server (B6): each case is the state the first one leaves"""
    import hall_order as H
    import hall_quests as Q

    class W:
        tele = {}

        def __init__(self, tiles):
            self.t = tiles

        def has(self, p):
            return p in self.t

        def stack(self, p):
            return self.t[p][0] if p in self.t else None

        def flags(self, p):
            return self.t[p][1] if p in self.t else 0

    # the corridor's end: open cells of the base room, protection zone once the room has grown over them
    room = dict(teleportRows=[32254, 32258], cellRows=[32253, 32259], signRows=[32253, 32259], back={'x': 31648})
    pos, ends = (31667, 32256, 5), [(31668, 32255, 5), (31668, 32257, 5)]
    base = W({ends[0]: ([G, 1], 0), ends[1]: ([G], 0), pos: ([G], 1), (1, 1, 7): ([G], 0)})
    grown = {p: dict(flags=1, ground=G, items=[]) for p in ends}
    seen = T.GrownWorld(base, grown, cut=[(1, 1, 7)] + ends)
    check(H.display_cells(base, room, pos, known=ends, end_row=32256) == ends, 'before the room grows the ends are cells')
    check(H.display_cells(seen, room, pos, known=ends, end_row=32256) == [], 'the grown room is read: a PZ end is no cell')
    check(sorted(H.pz_cells(seen, room, pos, known=ends, end_row=32256)) == ends, 'the base monsters on them are taken off')
    check(seen.has(ends[0]) and seen.stack(ends[0]) == [G] and seen.flags(ends[0]) == 1, 'a grown tile is read as the new one')
    check(not seen.has((1, 1, 7)) and seen.stack((1, 1, 7)) is None and seen.flags((1, 1, 7)) == 0, 'a cut tile is gone')
    check(seen.has(pos) and seen.stack(pos) == [G] and seen.flags(pos) == 1, 'any other tile is the map\'s')

    # a plan's blocks a later step renamed are written again where they stood
    def blk(name, x, tag=''):
        return ('\t<spawn centerx="%d" centery="5" centerz="7" radius="1"%s>\n\t\t<monster name="%s" x="0" y="0" z="7" '
                'spawntime="60" />\n\t</spawn>\n' % (x, tag, name))
    plans = [('a', '<spawns>\n' + blk('Rat', 1) + blk('Bat', 2) + blk('Rat', 1) + '</spawns>\n'),
             ('b', '<spawns>\n' + blk('Elf', 3) + '</spawns>\n')]
    text, _ = T.update_spawns('<spawns>\n</spawns>\n', plans, {}, 120)
    later = text.replace('</spawns>', blk('Boss', 9, ' chaosroom="r"') + '</spawns>')
    swapped = later.replace('chaoscontent="a">\n\t\t<monster name="Rat"', 'chaoscontent="a" chaosapex="Rat">\n\t\t<monster name="Wyrm"')
    check(swapped.count('Wyrm') == 2, 'the fixture renames both')
    back, notes = T.update_spawns(swapped, plans, {}, 120)
    check(back == later, 'replaced blocks keep their place before the later step\'s: %s' % notes)
    check(T.update_spawns(back, plans, {}, 120) == (back, []), 'and then nothing changes')
    none, _ = T.update_spawns(swapped, [('a', '<spawns>\n</spawns>\n'), plans[1]], {}, 120)
    check('chaoscontent="a"' not in none and T.PLACE_MARK not in none and 'Boss' in none, 'a plan without monsters now loses its blocks')


def ways_back_rule_checks():
    """whose a way back is (hall_quests.ways_back), rule by rule: beside an arrival, the list of the base server's own ways
    back, the teleport that stands on the map behind the tile it leads to, the owners whose teleport is not on the map"""
    import hall_quests as Q
    # the base server had the hunt at 10 and a quest at 20; the hall order put the hunt at 20 and the quest at 30
    hunt = dict(id='h', dest=(900, 900, 9), fronts=((10, 10, 6), (20, 20, 7)), want=(20, 20, 7))
    quest = dict(id='q', dest=(520, 520, 7), fronts=((20, 20, 7), (30, 30, 7)), want=(30, 30, 7))
    fronts = {(10, 10, 6): (10, 9, 6), (20, 20, 7): (20, 19, 7), (30, 30, 7): (30, 29, 7), (40, 40, 7): (40, 39, 7)}
    base = {(10, 9, 6): hunt['dest'], (20, 19, 7): quest['dest']}
    laid = {(20, 19, 7): hunt['dest'], (30, 29, 7): quest['dest'], (40, 39, 7): (1, 1, 7)}  # at 40 a planned hunt, no owner
    at = (500, 500, 9)  # far from every arrival, nearer the quest's

    def whose(pos, to, hall, listed=None, owners=(hunt, quest)):
        found = Q.ways_back({**hall, pos: to}, owners, lambda p: p in hall, fronts=fronts, listed=listed or {})
        return [o['id'] for _p, _d, o in found]
    check(whose(at, (10, 10, 6), base) == ['h'], 'first install: the way back of the hunt that stands there')
    check(whose(at, (20, 20, 7), base) == ['q'], 'first install: the way back of the quest that stands there')
    check(whose(at, (20, 20, 7), laid) == ['h'], 'second install: it stays the hunt\'s, not the quest\'s that stood there')
    check(whose((521, 520, 7), (20, 20, 7), laid) == ['q'], 'beside an arrival it is that owner\'s')
    # the hall as an earlier run left it, the order of this run another one: the hunt goes on to 40
    moved = dict(hunt, fronts=((10, 10, 6), (40, 40, 7)), want=(40, 40, 7))
    check(whose(at, (20, 20, 7), laid, owners=(moved, quest)) == ['h'],
          'a new order: the way back goes on with its hunt, not to the quest that stood there on the base server')
    # damaged by an earlier run: it leads to the quest, to a planned hunt, to a slot of neither
    for to in ((30, 30, 7), (40, 40, 7), (20, 20, 7), (10, 10, 6)):
        check(whose(at, to, laid, listed={at: 'h'}) == ['h'], 'listed: its hunt\'s, leading to %s' % (to,))
        check(whose(at, to, laid, listed={at: 'h'}, owners=(moved, quest)) == ['h'], 'listed: also in a new order, %s' % (to,))
    check(whose(at, (5, 5, 7), laid, listed={at: 'h'}) == [], 'listed, but it leads elsewhere: a map edit, left alone')
    check(whose(at, (40, 40, 7), laid) == [], 'not listed, in front of a planned hunt: left alone')
    check(whose(at, (30, 30, 7), laid, listed={at: 'gone'}) == ['q'], 'listed for a hunt that is no more: as if not listed')
    # a hunt the CSV gave another destination stands on the map with its old one: found by its places
    check(whose(at, (10, 10, 6), {(10, 9, 6): (77, 77, 7), (20, 19, 7): quest['dest']}) == ['h'], 'a retargeted hunt keeps its way back')


def ways_back_list_checks():
    """tools/hall_ways_back.csv: the base server's own ways back, each with an id of hall_hunts.csv"""
    import hall_order as H
    rows = {r['id']: r for r in H.read_csv()}
    ways = H.read_ways()
    check(len(ways) == 58, 'the 58 ways back of the base map are listed: %d' % len(ways))
    check(set(ways.values()) <= set(rows), 'every id is in hall_hunts.csv: %s' % sorted(set(ways.values()) - set(rows)))
    check(ways.get((33458, 31723, 9)) == 'base_6_31666_32258', 'the way back of B6 is its hunt\'s: %s' % ways.get((33458, 31723, 9)))
    cfg = T.load_config()
    room, hall = cfg['room'], cfg['hall']
    r0, r1 = room['rows']
    inside = [p for p in ways if p[2] in hall['floors'] and hall['x'][0] <= p[0] <= hall['x'][1] and r0 <= p[1] <= r1]
    check(not inside, 'none stands in the hall: %s' % inside)
    # made from a map: outside the hall, in front of a teleport of the CSV; the corridor, a town and a teleport of the hall are none
    some = [rows['base_6_31666_32258'], rows['base_5_31629_32256']]
    f = [H.front_of(room, (r['x'], r['y'], r['z'])) for r in some]
    tele = {(100, 100, 7): f[0], (101, 100, 7): f[1], (102, 100, 7): (f[0][0], (r0 + r1) // 2, 7), (103, 100, 7): (32369, 32241, 7),
            (some[0]['x'], some[0]['y'], some[0]['z']): f[1]}
    got = H.find_ways(tele, some, room, hall)
    check(got == {(100, 100, 7): some[0]['id'], (101, 100, 7): some[1]['id']}, 'found on a map: %s' % got)
    d = tempfile.mkdtemp(prefix='hall_ways_')
    try:
        p = os.path.join(d, 'hall_ways_back.csv')
        H.write_ways(ways, p)
        check(open(p, 'rb').read() == open(H.WAYS_PATH, 'rb').read(), 'the committed list is what the tool writes')
        check(H.read_ways(os.path.join(d, 'none.csv')) == {}, 'no list: no way back is listed')
        with open(p, 'a', encoding='utf-8', newline='') as out:
            out.write('33458,31723,9,base_5_31629_32256\n')
        try:
            H.read_ways(p)
            check(False, 'a tile listed twice is refused')
        except H.HallError as e:
            check('33458,31723,9' in str(e), 'refused: %s' % e)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def lead_to(srv, pos, dest):
    """rewrite the destination of the teleport at pos on the written map (a map edit, or what an earlier install left)"""
    path = os.path.join(srv, 'data', 'world', 'w.otbm')
    data = open(path, 'rb').read()
    s, e = T.tile_ranges(data, [pos])[pos]
    old = b'\x08' + esc(struct.pack('<HHB', *tele_of(srv, pos)))
    node = data[s:e + 1]
    assert node.count(old) == 1, pos
    open(path, 'wb').write(data[:s] + node.replace(old, b'\x08' + esc(struct.pack('<HHB', *dest))) + data[e + 1:])
    assert tele_of(srv, pos) == dest


def ways_back_install_checks(root, extra, cfg, rows):
    """the whole step on a map: a new hall order keeps a far way back with its hunt, a map an earlier install damaged is
    put right by the next one, and after each the second run changes nothing. The Dragon hunt has a low level here, so it
    stands in an alcove the base server had a quest in (B6)"""
    import hall_order as H
    QZ = 7
    HUNT, ARRIVAL = 'base_6_12_11', (900, 900, 7)
    LISTED, FREE, EDITED, QUEST = (950, 900, 9), (960, 900, 9), (970, 900, 9), (760, 700, 9)
    world = dict(extra)
    for p, d in ((LISTED, (12, 12, Z)), (FREE, (12, 12, Z)), (EDITED, (5, 5, QZ)), (QUEST, (12, 12, QZ))):
        world[p] = dict(ground=None, items=[(G, {}), (PORTAL, {'tele': d})], flags=0)
    where = os.path.join(root, 'ways')
    srv, plans, comp = setup(where, world)
    csvp = os.path.join(where, 'hall_hunts.csv')
    H.write_ways({LISTED: HUNT, EDITED: HUNT, QUEST: 'base_7_12_11'}, os.path.join(where, 'hall_ways_back.csv'))

    def go(level, what):
        """the Dragon hunt at this level, installed twice; the tile in front of its teleport"""
        H.write_csv([dict(r, lo=level, hi=level, level=level) if r['id'] == HUNT else r for r in rows if r['id'] != 'low_cave'], csvp)
        res = []
        for _ in range(2):
            res.append(T.run(os.path.join(srv, 'data'), plans_dir=plans, config=cfg, compiled=comp, log=lambda s: None, fixed_dirs=(),
                             hall_csv=csvp))
            res.append(digest(srv))
        check(res[1] == res[3], '%s: a second run changes nothing' % what)
        at = res[0]['hall']['assign'][HUNT]
        check(tele_of(srv, at) == ARRIVAL, '%s: the hunt stands at %s' % (what, at))
        front = H.front_of(cfg['room'], at)
        got = {p: tele_of(srv, p) for p in (LISTED, FREE, EDITED, QUEST)}
        check(got == {LISTED: front, FREE: front, EDITED: (5, 5, QZ), QUEST: (30, 23, QZ)},
              '%s: each way back in front of its own teleport (the hunt\'s %s), the edited one left: %s' % (what, front, got))
        return front
    first = go(20, 'first order')
    second = go(450, 'new order')
    check({first, second} == {(12, 12, QZ), (12, 14, QZ)}, 'the hunt moved between the old alcoves of the quests: %s, %s' % (first, second))
    go(20, 'the first order again')
    # what an install before the fix left: the hunt's way back in front of the quest's alcove, of another hunt, of an old place
    for wrong in ((30, 23, QZ), (12, 14, QZ), (12, 12, Z)):
        lead_to(srv, LISTED, wrong)
        go(20, 'damaged, led to %s' % (wrong,))
    lead_to(srv, LISTED, (30, 25, QZ))
    go(450, 'damaged, and a new order')


def shared_cell_checks(root):
    """beta 2026-10-23 (a hunt with no showcase): two teleports with one free cell between them (z 6 31657 / 31659 on
    the base map: the cells beside the second one are a wall and the first one's) left the second hunt without a display
    monster. Its slot now takes the cell behind its teleport, a counter tile that the install opens; a slot that ends
    with no cell is said loudly (WARNING), and a monster the server does not have too"""
    import hall_order as H
    extra = {}
    for x in (2, 4):
        extra[(x, 11, Z)] = tile(G, PORTAL, STONE, tele=(700 + x, 700, 7))
        extra[(x, 9, Z)] = tile(G, COUNTER, SIGN)
    extra[(1, 10, Z)] = tile(G, WALL, flags=1)
    extra[(3, 10, Z)] = tile(G, flags=0)
    extra[(5, 10, Z)] = tile(G, WALL, flags=1)
    extra[(12, 11, Z)] = tile(G, PORTAL, STONE, tele=(710, 700, 7))
    extra[(12, 15, Z)] = tile(G, PORTAL, STONE, tele=(720, 700, 7))
    extra[(2, 10, Z)] = tile(G, COUNTER, flags=0)
    extra[(4, 10, Z)] = tile(G, COUNTER, flags=0)
    srv, plans, comp = setup(os.path.join(root, 'shared'), extra)
    csvp = os.path.join(root, 'shared', 'hall_hunts.csv')
    rows = [dict(id='base_6_2_11', z=Z, x=2, y=11, dest_x=702, dest_y=700, dest_z=7, name='Rat', lo=10, hi=40,
                 display='Rat', spawntime=120, monsters='Rat'),
            dict(id='base_6_4_11', z=Z, x=4, y=11, dest_x=704, dest_y=700, dest_z=7, name='Bat', lo=20, hi=50,
                 display='Bat', spawntime=120, monsters='Bat')]
    for x, y, lo in ((12, 11, 700), (12, 15, 800)):  # the module's own teleports (the wing's copies need them)
        rows.append(dict(id='base_6_%d_%d' % (x, y), z=Z, x=x, y=y, dest_x=700 + x * 0 + lo // 70, dest_y=700, dest_z=7,
                         name='Dragon', lo=lo, hi=lo + 90, display='', spawntime=120, monsters='Dragon'))
    H.write_csv(rows, csvp)
    cfg = json.loads(json.dumps(CFG))
    cfg['hall'] = {'enabled': True, 'floors': [Z], 'x': [0, 40], 'endRow': 13, 'temple': [500, 500, 7], 'labels': [],
                   'closed': {'wall': WALL, 'decor': [STONE]}}
    log = []
    kw = dict(plans_dir=plans, compiled=comp, log=log.append, fixed_dirs=(), hall_csv=csvp)
    # without the counter item in the config: the second hunt has no cell, and the install says so
    res = T.run(os.path.join(srv, 'data'), config=cfg, **kw)
    check(res['hall']['nodisplay'] == ['base_6_4_11'], 'no counter item: the hunt without a cell is listed: %s' % res['hall']['nodisplay'])
    check(any(l.startswith('hall: WARNING: base_6_4_11') and 'no display cell' in l for l in log), 'no cell: said loudly: %s' % log)
    sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
    check('chaoshunt="base_6_2_11"' in sp and 'chaoshunt="base_6_4_11"' not in sp, 'only the first hunt has display monsters')
    # with it: the counter behind the second teleport is opened and the monster stands there
    cfg['items']['counter'] = COUNTER
    del log[:]
    res = T.run(os.path.join(srv, 'data'), config=cfg, **kw)
    check(res['hall']['nodisplay'] == [], 'counter item: every hunt has a display: %s' % res['hall']['nodisplay'])
    check(not any('WARNING' in l for l in log), 'counter item: no warning: %s' % [l for l in log if 'WARNING' in l])
    stacks, _t, flags = map_state(srv)
    check(stacks[(4, 10, Z)] == [G] and flags[(4, 10, Z)] == 0, 'the counter behind the second teleport is off: %s' % stacks[(4, 10, Z)])
    check(stacks[(2, 10, Z)] == [G, COUNTER] and stacks[(3, 10, Z)] == [G], 'the first teleport\'s counter stays, the shared cell too')
    sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
    check('centerx="3" centery="10" centerz="6" radius="1" chaoshunt="base_6_2_11"' in sp
          and 'centerx="4" centery="10" centerz="6" radius="1" chaoshunt="base_6_4_11"' in sp, 'display monsters in both cells: %s' % sp)
    once = digest(srv)
    T.run(os.path.join(srv, 'data'), config=cfg, **kw)
    check(digest(srv) == once, 'shared cell: a second run changes nothing')
    # a display monster the server has no monster for: left out, and said (the base hunts and the planned ones)
    mdir = os.path.join(srv, 'data', 'monster')
    os.makedirs(mdir)
    open(os.path.join(mdir, 'monsters.xml'), 'w').write('<monsters>\n\t<monster name="Bog Rat" file="monsters/bog_rat.xml" />\n'
                                                       '\t<monster name="Rat" file="monsters/rat.xml" />\n</monsters>\n')
    del log[:]
    res = T.run(os.path.join(srv, 'data'), config=cfg, **kw)
    check(any('WARNING: base_6_4_11: no monster named Bat' in l for l in log), 'unknown base display monster: said loudly')
    check(any('WARNING: other_hunt: no monster named Bat' in l for l in log), 'unknown planned display monster: said loudly: %s' % log)
    check('other_hunt' not in res['hall']['displays'] and res['hall']['displays'].get('tiny_hunt') == 'Bog Rat',
          'the unknown one has no display, the known one keeps it: %s' % res['hall']['displays'])
    # install_all.py shows these lines as the step's warnings (its output otherwise cuts after 15 lines)
    import install_all as A
    ok, lines, warn = A.tool_result_warn((True, ['a', '    hall: WARNING: x: its slot has no display cell', 'b']))
    check(ok and lines == ['a', 'b'] and warn == ['x: its slot has no display cell'], 'WARNING lines become step warnings: %s' % warn)


def display_monster_checks():
    """every display monster of the hall exists on the installed server and shows something (beta 2026-10-22/23: rooms
    with an empty showcase): the base hunts' (tools/hall_hunts.csv) and the planned hunts' (hunt_teleports_config.lua)
    are a Chaos monster of this repository (XML or Lua) with a look that is no blank outfit of the pair and no
    `invisible` defense, or a base type (data/monster/base_monster_hashes.txt) under a name the monsternames step does not
    rename; a planned hunt hides its display only with `display = false`"""
    import csv as _csv
    import glob
    import hashlib
    import re
    import hall_order as H
    data = os.path.join(HERE, '..', 'data')
    hashes = set(open(os.path.join(data, 'monster', 'base_monster_hashes.txt')).read().split())
    rows = [r for r in _csv.DictReader(open(os.path.join(data, 'monster', 'base_monster_names.csv'), encoding='utf-8'))
            if r['kind'] == 'monster']
    old = {r['sha256'] for r in rows}
    renamed = {r['name'].lower() for r in rows}  # the Chaos names of renamed base types
    chaos = {}
    for p in glob.glob(os.path.join(data, 'monster', 'monsters', 'chaos', '**', '*.xml'), recursive=True):
        m = re.search(r'<monster\s[^>]*name="([^"]+)"', open(p, encoding='latin-1').read())
        if m:
            chaos[m.group(1).lower()] = p
    for p in glob.glob(os.path.join(data, 'monster', 'lua', 'chaos', '**', '*.lua'), recursive=True):
        for m in re.finditer(r'createMonsterType\(\s*"([^"]+)"', open(p, encoding='latin-1').read()):
            chaos[m.group(1).lower()] = p
    ci = open(os.path.join(HERE, '..', '..', 'tools', 'ci', 'check_content.py'), encoding='utf-8').read()
    blank = set()
    for part in re.search(r"PAIR_BLANK = \((.*?)\)\n", ci, re.S).group(1).replace("'", ' ').replace('\n', ' ').split():
        a, _, b = part.partition('-')
        blank.update(range(int(a), int(b or a) + 1))
    cfg = open(os.path.join(data, 'scripts', 'chaos', 'hunt_teleports_config.lua'), encoding='utf-8').read()
    plans = cfg[cfg.index('\tplans = {'):]
    names = [(r['id'], H.room_monster(r)) for r in H.read_csv() if r['kind'] == H.KIND_HUNT]
    hidden = re.findall(r'id = "(\w+)"[^}]*display = false', plans)
    check(not hidden, 'no planned hunt hides its showcase: %s' % hidden)
    ids = re.findall(r'\{id = "(\w+)", monster = "([^"]+)"', plans)
    check(len(ids) >= 58, 'the config lists the planned hunts: %d' % len(ids))
    names += ids
    for hid, m in names:
        l = m.lower()
        if l in chaos:
            text = open(chaos[l], encoding='latin-1').read()
            look = re.search(r'<look\s+type="(\d+)"|lookType\s*=\s*(\d+)', text)
            check(look is not None, '%s: %s has no look (it is invisible)' % (hid, m))
            if look:
                lt = int(look.group(1) or look.group(2))
                check(lt not in blank, '%s: %s look %d is a blank outfit of the pair' % (hid, m, lt))
            check(not H.is_invisible(chaos[l]), '%s: %s turns invisible' % (hid, m))
        elif l not in renamed:
            h = hashlib.sha256(l.encode('utf-8')).hexdigest()
            check(h in hashes, '%s: no monster named %s (not a Chaos monster, not a base type)' % (hid, m))
            check(h not in old, '%s: %s is an old base name the monsternames step renames' % (hid, m))
    standin = re.search(r'id = "wyrmspine_hollows", monster = "([^"]+)", standIn = true', plans)
    check(standin and standin.group(1) == 'Elder Wyrm', 'Wyrmspine Hollows shows the Elder Wyrm stand-in')


def write_frame(out, pid, positions, ground=919):
    frame = {p: dict(ground=ground, items=[], flags=0) for p in positions}
    open(os.path.join(out, pid + '-frame.otbm'), 'wb').write(otbm_file(frame))


def frame_checks(root):
    """the view frame (area_plan_compile.py): laid only where the map has no tile and no area goes, idempotent, also
    around an area placed before frames existed; a later area may take bare frame tiles of another"""
    wall = (1001, 1001, 7)
    srv, plans, comp = setup(os.path.join(root, 'vf'), extra={wall: tile(G, WALL)})
    res, _log = run(srv, plans, comp)
    check(res['frame'] == 0 and set(res['areas'].values()) == {'todo'}, 'frame: none without a frame file')
    placed = digest(srv)
    fr = [(999, 1000, 7), (1003, 1000, 7), (1004, 1000, 7), (1001, 999, 7), wall, (1101, 1000, 8)]
    write_frame(comp['tiny_hunt'], 'tiny_hunt', fr)
    write_frame(comp['other_hunt'], 'other_hunt', [(1099, 1000, 8), (999, 1000, 7)], ground=101)
    res, log = run(srv, plans, comp, dry=True)
    check(res['frame'] == 5 and digest(srv) == placed, 'frame, dry run: counted, nothing written (%s)' % res['frame'])
    res, log = run(srv, plans, comp)
    check(set(res['areas'].values()) == {'done'} and res['frame'] == 5, 'frame: added around placed areas %s' % res)
    check(any('view frames: 5 tile(s)' in l for l in log), 'frame: logged')
    m = otbm.load_otbm(os.path.join(srv, 'data', 'world', 'w.otbm'))
    st = lambda p: None if m.find(*p) < 0 else [int(a) for a in m.stack(m.find(*p))]
    check(st((1003, 1000, 7)) == [919] and st((1001, 999, 7)) == [919] and st((1099, 1000, 8)) == [101],
          'frame: bare rock on the empty spots')
    check(st(wall) == [G, WALL], 'frame: a map tile is never replaced')
    check(st((1101, 1000, 8)) == [G, PORTAL], 'frame: never on another area')
    check(st((999, 1000, 7)) == [101], 'frame: a spot of two frames once (the first area by id)')
    check(len(m.tiles['x']) == len(room_tiles()) + 1 - 8 + 9 * 8 + 8 + 6 + 5, 'frame: tile count %d' % len(m.tiles['x']))
    once = digest(srv)
    res, _log = run(srv, plans, comp)
    check(res['frame'] == 0 and digest(srv) == once, 'frame: a second run changes nothing')
    # a new area on the bare frame of another: placed, the frame tiles under it replaced
    json.dump({'id': 'late_hunt', 'name': 'late_hunt', 'level': [700, 800], 'origin': {'x': 1003, 'y': 1000, 'z': 7}},
              open(os.path.join(plans, 'late_hunt.json'), 'w'))
    comp['late_hunt'] = os.path.join(root, 'vf', 'out', 'late_hunt')
    make_area(comp['late_hunt'], 'late_hunt', (1003, 1000, 7))
    res, _log = run(srv, plans, comp)
    check(res['areas'].get('late_hunt') == 'todo', 'frame: a later area takes the bare frame tiles %s' % res['areas'])
    m = otbm.load_otbm(os.path.join(srv, 'data', 'world', 'w.otbm'))
    check([int(a) for a in m.stack(m.find(1004, 1000, 7))] == [G, PORTAL], 'frame: the later area\'s tile')
    res, _log = run(srv, plans, comp)
    check(res['areas'].get('late_hunt') == 'done' and res['frame'] == 0, 'frame: the later area then done')



def cache_checks():
    """the plan compile cache: hit, miss, key, damaged entry, prune, and that the key covers what a compile reads"""
    import subprocess
    root = tempfile.mkdtemp(prefix='chaos_plancache_test_')
    try:
        plan = os.path.join(T.PLANS_DIR, 'azuregate_reliquary.json')
        calls = []
        real = T.compile_plan

        def counting(path, out):
            calls.append(path)
            return real(path, out)
        T.compile_plan = counting
        try:
            cache = os.path.join(root, 'cache')
            used = set()
            out1 = T.compiled_area(plan, os.path.join(root, 'o1'), cache, used)
            check(len(calls) == 1 and out1.startswith(cache) and len(used) == 1, 'cache: a miss compiles and stores: %s' % out1)
            out2 = T.compiled_area(plan, os.path.join(root, 'o2'), cache, used)
            check(len(calls) == 1 and out2 == out1 and not os.path.exists(os.path.join(root, 'o2')),
                  'cache: the second run does not compile')
            # the cached output is the compile's output, byte for byte (the compile is deterministic)
            real(plan, os.path.join(root, 'direct'))
            same = sorted(os.listdir(os.path.join(root, 'direct'))) == sorted(n for n in os.listdir(out1) if n != T.CACHE_OK)
            same = same and all(open(os.path.join(root, 'direct', n), 'rb').read() == open(os.path.join(out1, n), 'rb').read()
                                for n in os.listdir(os.path.join(root, 'direct')))
            check(same, 'cache: the stored output equals a fresh compile')
            tiles, man, _f = T.read_area(out1, 'azuregate_reliquary')
            check(len(tiles) > 100 and man['id'] == 'azuregate_reliquary', 'cache: the entry reads as an area')
            # a damaged file: dropped and compiled again
            victim = os.path.join(out1, 'azuregate_reliquary.otbm')
            with open(victim, 'ab') as f:
                f.write(b'x')
            logs = []
            out3 = T.compiled_area(plan, os.path.join(root, 'o3'), cache, used, logs.append)
            check(len(calls) == 2 and out3 == out1 and T.cache_valid(out1) and logs, 'cache: a damaged entry is compiled again')
            # an entry without its list is no entry
            os.remove(os.path.join(out1, T.CACHE_OK))
            check(not T.cache_valid(out1), 'cache: no list, no entry')
            T.compiled_area(plan, os.path.join(root, 'o4'), cache, used)
            check(len(calls) == 3 and T.cache_valid(out1), 'cache: and compiled again')
            # another plan file (one value changed) has another key
            other = os.path.join(root, 'azuregate_reliquary.json')
            text = open(plan, encoding='utf-8').read()
            open(other, 'w', encoding='utf-8').write(text + ' ')
            check(T.plan_key(other) != T.plan_key(plan), 'cache: the key follows the plan file')
            check(T.plan_key(plan) == T.plan_key(plan), 'cache: the key is stable')
            # prune: an entry no plan used goes, a partial folder goes, a stranger stays
            os.makedirs(os.path.join(cache, 'f' * 64))
            os.makedirs(os.path.join(cache, 'a' * 64 + '.partial-1'))
            os.makedirs(os.path.join(cache, 'notes'))
            gone = T.cache_prune(cache, used)
            check(gone == 2 and os.path.isdir(out1) and os.path.isdir(os.path.join(cache, 'notes'))
                  and not os.path.exists(os.path.join(cache, 'f' * 64)), 'cache: prune removes unused entries only (%d)' % gone)
            # no cache folder: as before (compiled into the folder asked for)
            n = len(calls)
            out5 = T.compiled_area(plan, os.path.join(root, 'o5'), None)
            check(len(calls) == n + 1 and out5 == os.path.join(root, 'o5') and os.path.isdir(out5), 'cache: off compiles as before')
            # a cache folder that cannot be made: the compile output is used
            blocker = os.path.join(root, 'file')
            open(blocker, 'w').write('x')
            out6 = T.compiled_area(plan, os.path.join(root, 'o6'), os.path.join(blocker, 'sub'))
            check(out6 == os.path.join(root, 'o6') and os.path.isdir(out6), 'cache: an unusable folder falls back to the compile')
        finally:
            T.compile_plan = real

        # the fingerprint: any input file changes it, an unrelated file does not
        srv = os.path.join(root, 'srv')
        for rel, text in (('tools/area_planner.py', 'a'), ('tools/area_plan_core.py', 'b'), ('tools/areaplan_build.lua', 'c'),
                          ('data/items/chaos_items.xml', 'd'), ('data/monster/monsters/chaos/sub/m.xml', 'e'),
                          ('data/npc/Some One.xml', 'f'), ('data/lib/chaos_orbs_config.lua', 'g'), ('tools/unrelated.py', 'u'),
                          ('data/scripts/chaos/bank.lua', 'u')):
            os.makedirs(os.path.dirname(os.path.join(srv, rel)), exist_ok=True)
            open(os.path.join(srv, rel), 'w').write(text)
        T._fingerprint.clear()
        base = T.compile_fingerprint(srv)
        for rel in ('tools/area_planner.py', 'data/items/chaos_items.xml', 'data/monster/monsters/chaos/sub/m.xml',
                    'data/npc/Some One.xml', 'data/lib/chaos_orbs_config.lua', 'tools/areaplan_build.lua'):
            T._fingerprint.clear()
            open(os.path.join(srv, rel), 'a').write('!')
            check(T.compile_fingerprint(srv) != base, 'fingerprint follows %s' % rel)
            T._fingerprint.clear()
            with open(os.path.join(srv, rel), 'r+') as f:
                f.truncate(1)
            check(T.compile_fingerprint(srv) == base, 'fingerprint back for %s' % rel)
        for rel in ('tools/unrelated.py', 'data/scripts/chaos/bank.lua'):
            T._fingerprint.clear()
            open(os.path.join(srv, rel), 'a').write('!')
            check(T.compile_fingerprint(srv) == base, 'fingerprint ignores %s' % rel)
        T._fingerprint.clear()
        os.makedirs(os.path.join(srv, 'data/monster/monsters/chaos/new'))
        open(os.path.join(srv, 'data/monster/monsters/chaos/new/x.xml'), 'w').write('x')
        check(T.compile_fingerprint(srv) != base, 'fingerprint follows a new monster file')
        T._fingerprint.clear()

        # the inputs list covers every file a real compile opens (strace)
        strace = testskip.which('strace')
        if strace:
            trace = os.path.join(root, 'trace.txt')
            outd = os.path.join(root, 'traced')
            subprocess.run([strace, '-f', '-e', 'trace=openat,open', '-o', trace, sys.executable, '-I',
                            os.path.join(HERE, 'area_planner.py'), 'compile', plan, outd], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            covered = set()
            for pat in T.COMPILE_INPUTS:
                for p in glob.glob(os.path.join(T.SERVER, pat), recursive=True):
                    covered.add(os.path.realpath(p))
            opened, missed = 0, []
            for line in open(trace, encoding='utf-8', errors='replace'):
                m = re.search(r'open(?:at)?\((?:AT_FDCWD, )?"([^"]+)", [^)]*\)\s*=\s*(\d+)', line)
                if not m or 'O_RDONLY' not in line:
                    continue
                path = m.group(1)
                if not os.path.isabs(path):
                    path = os.path.join(T.SERVER, path)  # the generator runs with its working folder at server/
                path = os.path.realpath(path)
                if not path.startswith(T.SERVER + os.sep) or '__pycache__' in path or os.path.isdir(path):
                    continue
                if path == os.path.realpath(plan) or path.startswith(os.path.realpath(outd)):
                    continue
                opened += 1
                if path not in covered:
                    missed.append(os.path.relpath(path, T.SERVER))
            check(opened > 100, 'inputs: the trace saw the compile open files (%d)' % opened)
            check(not missed, 'inputs: files a compile reads that COMPILE_INPUTS does not cover: %s' % missed[:10])
    finally:
        shutil.rmtree(root, ignore_errors=True)


def map_cache_checks():
    """install_all.py asks for MAP_CACHE bytes of temporary room per byte of the map: the parsed map otbm.py keeps there stays under it on the
    densest shapes of a tile (the short ones cost the most: a tile is a fixed row, its items a few bytes in the map)"""
    import install_all
    old, worst = os.environ.get('CHAOS_OTBM_CACHE_DIR'), 0  # not a skip: put back at the end
    with tempfile.TemporaryDirectory() as root:
        for name, ground, items in (('ground only', 100, []), ('ground and an item', 100, [(200, {})]), ('ground and three', 100, [(200, {})] * 3),
                                    ('items without a ground', None, [(100, {}), (200, {})]), ('ground with an action id', 100, [(200, {'aid': 1})])):
            folder = os.path.join(root, name)
            os.mkdir(folder)
            path = os.path.join(root, name + '.otbm')
            open(path, 'wb').write(otbm_file({(1000 + x, 1000 + y, 7): {'ground': ground, 'items': items, 'flags': 0} for x in range(150) for y in range(150)}))
            os.environ['CHAOS_OTBM_CACHE_DIR'] = folder
            try:
                otbm.load_otbm(path)
            finally:
                os.environ.pop('CHAOS_OTBM_CACHE_DIR')
                if old is not None:
                    os.environ['CHAOS_OTBM_CACHE_DIR'] = old
            kept = sum(os.path.getsize(os.path.join(folder, n)) for n in os.listdir(folder))
            share = kept / os.path.getsize(path)
            worst = max(worst, share)
            check(0 < share <= install_all.MAP_CACHE, 'the parsed map of "%s" takes %.2f bytes per byte of the map, MAP_CACHE is %d'
                  % (name, share, install_all.MAP_CACHE))
    check(worst > install_all.MAP_CACHE / 2, 'the parsed map takes %.2f at most: MAP_CACHE asks for far too much' % worst)


def raw_items(path, pos):
    """the raw (escaped) bytes of each item node of the tile at pos of a map file, in order, and the tile's own payload"""
    data = open(path, 'rb').read()
    s, e = T.tile_ranges(data, [pos])[pos]
    raw = data[s:e + 1]
    items, depth, i, start, own = [], 0, 0, None, b''
    while i < len(raw):
        c = raw[i]
        if c == 0xFD:
            i += 2
            continue
        if c == 0xFE:
            depth += 1
            if depth == 2:
                start = i
        elif c == 0xFF:
            if depth == 2:
                items.append(raw[start:i + 1])
            depth -= 1
        i += 1
    first = raw.find(b'\xFE', 1)
    own = raw[:first if first > 0 else len(raw)]
    return items, own


def cap_attribute_checks(root):
    """O512: the end tiles the room moves keep every byte of their items, attributes we know (action id, unique id, text,
    description, count) and ones we do not (an unknown attribute, the items inside a container)"""
    text = bytes([6]) + struct.pack('<H', 11) + b'Ashgate sign' + bytes([7]) + struct.pack('<H', 4) + b'desc' + bytes([15, 3])
    unknown = bytes([99, 7, 8, 9])
    extra = {(14, 12, Z): dict(ground=None, items=[(G, {}), (WALL, {'aid': 48001, 'uid': 48002, 'raw': text + unknown})], flags=1),
             (14, 14, Z): dict(ground=None, items=[(G, {}), (WALL, {'kids': [1111, 2222]})], flags=1)}
    srv, plans, comp = setup(os.path.join(root, 'caps'), extra)
    mp = os.path.join(srv, 'data', 'world', 'w.otbm')
    before = {p: raw_items(mp, p) for p in extra}
    res, _log = run(srv, plans, comp)
    check(res['room'] == 'todo', 'caps: the room grew')
    for p in extra:
        q = (p[0] + 8, p[1], p[2])  # the end moves by 8 (2 modules of 4 columns)
        items, own = raw_items(mp, q)
        check(items == before[p][0], 'caps: the items of %s moved to %s byte for byte: %r != %r' % (p, q, items, before[p][0]))
        check(own == before[p][1] or own.replace(bytes([5, q[0] & 0xFF, q[1] & 0xFF]), bytes([5, p[0] & 0xFF, p[1] & 0xFF]), 1) == before[p][1],
              'caps: the tile flags kept')
    # a tile attribute we cannot read (a house id on a plain tile node): refused, never dropped
    srv, plans, comp = setup(os.path.join(root, 'caps2'))
    mp = os.path.join(srv, 'data', 'world', 'w.otbm')
    data = open(mp, 'rb').read()
    s0, e0 = T.tile_ranges(data, [(14, 12, Z)])[(14, 12, Z)]
    raw = data[s0:e0 + 1]
    odd = b'\xFE' + esc(bytes([5, 14, 12, 3, 1, 0, 0, 0, 77, 1, 2, 3, 4])) + raw[raw.find(b'\xFE', 1):]
    open(mp, 'wb').write(data[:s0] + odd + data[e0 + 1:])
    try:
        run(srv, plans, comp)
        check(False, 'caps: a tile attribute we cannot move is refused')
    except T.InstallError as err:
        check('byte for byte' in str(err) or 'cannot' in str(err), 'caps: refused with a reason: %s' % err)


def guard_checks(root):
    """O512: a writer that also cuts one far tile is stopped by the map write guard: the install refuses, the map, the
    spawn file and the places file are as they were, the .tmp stays"""
    import map_guard_testkit as K
    srv, plans, comp = setup(os.path.join(root, 'guard'))
    mp = os.path.join(srv, 'data', 'world', 'w.otbm')
    before = digest(srv)
    state, undo = K.inject_far_cut(T, mp)
    try:
        run(srv, plans, comp)
        check(False, 'guard: a writer that also cuts a far tile is refused')
    except T.InstallError as e:
        check('far' in state and '%d,%d,%d: tile removed outside' % state['far'] in str(e), 'guard: the far tile is named: %s' % str(e)[:200])
    finally:
        undo()
    check(digest(srv) == before, 'guard: map, spawns and places are as they were')
    check(os.path.exists(mp + '.tmp'), 'guard: the .tmp stays for inspection')
    os.remove(mp + '.tmp')
    res, _log = run(srv, plans, comp)
    check(res['room'] == 'todo' and not os.path.exists(mp + '.tmp'), 'guard: the same install without the fault goes through')


def write_area(out, pid, origin, tiles, frame=()):
    """a compiled area of the given {pos: tile} (ground only or with items) and view frame positions"""
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, pid + '.otbm'), 'wb').write(otbm_file(tiles))
    ox, oy, oz = origin
    json.dump({'id': pid, 'name': pid, 'origin': list(origin), 'arrival': [ox, oy, oz],
               'exit': {'at': [ox + 1, oy, oz], 'aid': 47952, 'to': None}}, open(os.path.join(out, pid + '.json'), 'w'))
    open(os.path.join(out, pid + '-spawn.xml'), 'w').write('<?xml version="1.0"?>\n<spawns>\n</spawns>\n')
    fp = os.path.join(out, pid + '-frame.otbm')
    if frame:
        write_frame(out, pid, frame)
    elif os.path.exists(fp):
        os.remove(fp)


SHAPE = (2000, 2000, 7)


def shape_tiles(lip=(2001, 2002), ground00=G, wide=False):
    """a 6 x 4 floor on z 7 and a two-tile plateau top on z 6 over it (the plateau's x list `lip`)"""
    t = {(x, y, 7): dict(ground=G, items=[], flags=0) for x in range(2000, 2006) for y in range(2000, 2004)}
    t[(2000, 2000, 7)]['ground'] = ground00
    t[(2001, 2000, 7)]['items'] = [(PORTAL, {'aid': 47952})]
    for x in lip:
        t[(x, 2001, 6)] = dict(ground=G, items=[], flags=0)
    if wide:
        t[(2006, 2000, 7)] = dict(ground=G, items=[], flags=0)
    return t


def shape_setup(root, size=(6, 4), extra=None):
    srv, plans, comp = setup(root, extra=extra)
    json.dump({'id': 'shape_hunt', 'name': 'shape_hunt', 'level': [900, 950], 'size': list(size),
               'origin': dict(zip('xyz', SHAPE))}, open(os.path.join(plans, 'shape_hunt.json'), 'w'))
    comp['shape_hunt'] = os.path.join(root, 'out', 'shape_hunt')
    write_area(comp['shape_hunt'], 'shape_hunt', SHAPE, shape_tiles(), frame=[(2000, 2000, 6), (2010, 2000, 6)])
    res, _log = run(srv, plans, comp)
    check(res['areas'].get('shape_hunt') == 'todo', 'reshape setup: placed %s' % res['areas'])
    return srv, plans, comp


def reshape_checks(root):
    """O907: an area placed by an earlier compile of another shape (O894 moved plateau lips: tiles on spots the map has
    none, tiles the plan has no more) is written again in place: the new spots added, the old ones and the old view
    frame of its box cleared, the new frame laid; a second run changes nothing. A plan that grew past its area, a box
    holding more than leftovers and a far tile cut by the writer are refused"""
    srv, plans, comp = shape_setup(os.path.join(root, 'shape'))
    mp = os.path.join(srv, 'data', 'world', 'w.otbm')
    placed = digest(srv)
    count0 = len(otbm.load_otbm(mp).tiles['x'])
    # the new compile: the plateau one tile east (2001 gone, 2003 new), one ground changed, the old lip spot is frame now
    write_area(comp['shape_hunt'], 'shape_hunt', SHAPE, shape_tiles(lip=(2002, 2003), ground00=101),
               frame=[(2001, 2001, 6), (2010, 2000, 6)])
    res, log = run(srv, plans, comp, dry=True)
    check(res['areas'].get('shape_hunt') == 'update' and digest(srv) == placed, 'reshape, dry run: update, nothing written %s' % res['areas'])
    res, log = run(srv, plans, comp)
    check(res['areas'] == {'tiny_hunt': 'done', 'other_hunt': 'done', 'shape_hunt': 'update'}, 'reshape: written again %s' % res['areas'])
    check(any('shape_hunt: 1 new spot(s), 2 tile(s) of the earlier compile cleared (1 of them view frame again)' in l for l in log),
          'reshape: logged\n' + '\n'.join(log))
    m = otbm.load_otbm(mp)
    st = lambda p: None if m.find(*p) < 0 else [int(a) for a in m.stack(m.find(*p))]
    check(st((2002, 2001, 6)) == [G] and st((2003, 2001, 6)) == [G], 'reshape: the new plateau tiles')
    check(st((2001, 2001, 6)) == [919], 'reshape: the old plateau spot is view frame now: %s' % st((2001, 2001, 6)))
    check(st((2000, 2000, 6)) is None, 'reshape: the old frame tile of the box cleared')
    check(st((2010, 2000, 6)) == [919], 'reshape: a frame tile outside the box kept')
    check(st((2000, 2000, 7)) == [101] and st((2001, 2000, 7)) == [G, PORTAL], 'reshape: the changed tile, the rest kept')
    check(st((1000, 1000, 7)) == [G] and st((1101, 1000, 8)) == [G, PORTAL], 'reshape: the other areas kept')
    check(len(m.tiles['x']) == count0, 'reshape: tile count (one added, one cleared) %d %d' % (len(m.tiles['x']), count0))
    once = digest(srv)
    res, log = run(srv, plans, comp)
    check(res['areas'].get('shape_hunt') == 'done' and digest(srv) == once, 'reshape: a second run changes nothing')
    check(any('shape_hunt: placed already' in l for l in log), 'reshape: second run placed already')
    # a plan that grew past the area it has on the map: refused, nothing written
    write_area(comp['shape_hunt'], 'shape_hunt', SHAPE, shape_tiles(lip=(2002, 2003), ground00=101, wide=True),
               frame=[(2001, 2001, 6), (2010, 2000, 6)])
    try:
        run(srv, plans, comp)
        check(False, 'reshape: a plan grown past its area is refused')
    except T.InstallError as e:
        check('grew past the area' in str(e) and '2006,2000,7' in str(e), 'reshape: the grown plan named: %s' % e)
    check(digest(srv) == once, 'reshape: the grown plan writes nothing')
    # the map write guard (O512): the same reshape with a writer that also cuts a far tile is refused
    import map_guard_testkit as K
    srv, plans, comp = shape_setup(os.path.join(root, 'shape_guard'))
    mp = os.path.join(srv, 'data', 'world', 'w.otbm')
    write_area(comp['shape_hunt'], 'shape_hunt', SHAPE, shape_tiles(lip=(2002, 2003)), frame=[(2010, 2000, 6)])
    before = digest(srv)
    state, undo = K.inject_far_cut(T, mp)
    try:
        run(srv, plans, comp)
        check(False, 'reshape guard: a far cut is refused')
    except T.InstallError as e:
        check('far' in state and '%d,%d,%d: tile removed outside' % state['far'] in str(e), 'reshape guard: the far tile named: %s' % str(e)[:200])
    finally:
        undo()
    check(digest(srv) == before, 'reshape guard: nothing written')
    if os.path.exists(mp + '.tmp'):
        os.remove(mp + '.tmp')
    res, _log = run(srv, plans, comp)
    check(res['areas'].get('shape_hunt') == 'update', 'reshape guard: the same install without the fault goes through')
    # a box that holds more than an earlier compile's leftovers (here 80 tiles of something else, plus the old lip and frame tile): refused
    other = {(x, y, 7): tile(G) for x in range(2010, 2030) for y in range(2005, 2009)}
    srv, plans, comp = shape_setup(os.path.join(root, 'shape_box'), size=(30, 10), extra=other)
    write_area(comp['shape_hunt'], 'shape_hunt', SHAPE, shape_tiles(lip=(2002, 2003)), frame=[(2010, 2000, 6)])
    before = digest(srv)
    try:
        run(srv, plans, comp)
        check(False, 'reshape: a box with 80 foreign tiles is refused')
    except T.InstallError as e:
        check('82 tile(s) of its box are no tile of the plan' in str(e), 'reshape: the foreign tiles named: %s' % e)
    check(digest(srv) == before, 'reshape: the foreign box writes nothing')


def pair_swap_checks():
    """an item of a later client pair (the camp's flame campfire 48561, pair 74) is laid as its stock stand-in below that pair"""
    fam = open(os.path.join(T.HERE, 'areaplan', 'building_families.json'), encoding='utf-8').read()
    check(48561 in T.PAIR_ITEMS and T.PAIR_ITEMS[48561] == (T.client_pair.PAIR_DECOR, 1428), 'pair items: 48561 -> 1428 below pair 74')
    check('"campfire": {"block": false, "ids": [48561]' in fam, 'pair items: the camp campfire is the flame campfire the table names')
    def tiles():
        return {(1, 1, 7): {'ground': 4515, 'items': [(48561, {'aid': 7}), (1740, {})], 'flags': 0}}
    for pair, want in ((None, 1428), (60, 1428), (73, 1428), (74, 48561), (83, 48561)):
        t = tiles()
        n = T.pair_swap(t, pair)
        check(t[(1, 1, 7)]['items'][0] == (want, {'aid': 7}) and t[(1, 1, 7)]['items'][1] == (1740, {}) and n == (want == 1428),
              'pair swap at pair %s: %s' % (pair, t[(1, 1, 7)]['items']))


def main():
    root = tempfile.mkdtemp(prefix='content_areas_test_')
    try:
        srv, plans, comp = setup(os.path.join(root, 'a'))
        before = digest(srv)
        res, _log = run(srv, plans, comp, dry=True)
        check(digest(srv) == before, 'dry run writes nothing')
        check(res['room'] == 'todo' and res['areas'] == {'tiny_hunt': 'todo', 'other_hunt': 'todo'}, 'dry run: all to do')
        res, log = run(srv, plans, comp)
        check(res['slots'] == {'tiny_hunt': (16, 11, Z), 'other_hunt': (16, 15, Z)}, 'slots: first copied alcove, north then south %s' % res['slots'])
        m = otbm.load_otbm(os.path.join(srv, 'data', 'world', 'w.otbm'))

        def stack(p):
            i = m.find(*p)
            return None if i < 0 else [int(a) for a in m.stack(i)]
        check(stack((16, 11, Z)) == [G, STONE], 'copied teleport tile without the teleport: %s' % stack((16, 11, Z)))
        check(stack((16, 9, Z)) == [G, COUNTER, SIGN], 'the sign counter copied')
        check(stack((20, 11, Z)) == [G, STONE], 'second module copied')
        check(stack((15, 10, Z)) == [G], 'the cell copied')
        check(m.tiles['flags'][m.find(15, 10, Z)] == 0 and m.tiles['flags'][m.find(14, 12, Z)] == 1, 'tile flags copied')
        check(stack((22, 13, Z)) == [G, PORTAL], 'the end moved by 8 with its teleport')
        tele = {(int(m.tiles['x'][i]), int(m.tiles['y'][i])): d for i, _iid, d in otbm.teleports(m, [PORTAL])}
        check(tele.get((22, 13)) == (500, 500, 7), 'the end teleport keeps its destination: %s' % tele)
        check(stack((14, 13, Z)) == [G], 'the old end tile replaced by the corridor copy')
        check(stack((1000, 1000, 7)) == [G] and stack((1101, 1000, 8)) == [G, PORTAL], 'areas placed')
        check(len(m.tiles['x']) == len(room_tiles()) - 8 + 9 * 8 + 8 + 6, 'tile count %d' % len(m.tiles['x']))
        sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
        check(sp.count('chaoshunt="tiny_hunt"') == 2 and sp.count('chaoshunt="other_hunt"') == 2, 'two display monsters each')
        check('centerx="15" centery="10" centerz="6" radius="1" chaoshunt="tiny_hunt"' in sp
              and 'centerx="17" centery="10"' in sp and 'name="Bog Rat" x="0" y="0" z="6" spawntime="90"' in sp,
              'display cells beside the teleport')
        check(sp.count('chaoscontent="tiny_hunt"') == 1 and 'name="Hydra"' in sp, 'area spawns added, old kept')
        pl = open(os.path.join(srv, 'data', 'lib', 'chaos_hunt_places.lua')).read()
        check('{id = "tiny_hunt", name = "Tiny Hunt", level = {300, 400}, teleport = {x = 16, y = 11, z = 6}, '
              'sign = {x = 16, y = 9, z = 6}, arrival = {x = 1000, y = 1000, z = 7}, exit = {x = 1001, y = 1000, z = 7}, '
              'monster = "Bog Rat", front = {x = 16, y = 12, z = 6}}' in pl,
              'places entry:\n' + pl)
        check('back = {x = 11, y = 13, z = 6}' in pl, 'back tile')
        once = digest(srv)
        res, _log = run(srv, plans, comp)
        check(digest(srv) == once, 'a second run changes nothing')
        check(res['room'] == 'done' and set(res['areas'].values()) == {'done'}, 'second run: all done')
        # a room grown before by 1 module, the config raised to 2 since: grows on from its ends (2026-10-25)
        cfg_one = json.loads(json.dumps(CFG))
        cfg_one['room']['east']['modules'] = 1
        srv2, plans2, comp2 = setup(os.path.join(root, 'grow'))
        T.run(os.path.join(srv2, 'data'), plans_dir=plans2, config=cfg_one, compiled=comp2, log=lambda s: None, fixed_dirs=())
        m1 = otbm.load_otbm(os.path.join(srv2, 'data', 'world', 'w.otbm'))
        check(m1.find(18, 13, Z) >= 0 and m1.find(22, 13, Z) < 0, 'one module: the end at 18')
        log2 = []
        res2 = T.run(os.path.join(srv2, 'data'), plans_dir=plans2, config=CFG, compiled=comp2, log=log2.append, fixed_dirs=())
        check(res2['room'] == 'todo' and any('grown by east 1 modules already' in l for l in log2), 'regrow: %s' % res2['room'])
        m2 = otbm.load_otbm(os.path.join(srv2, 'data', 'world', 'w.otbm'))

        def stack2(p):
            i = m2.find(*p)
            return None if i < 0 else [int(a) for a in m2.stack(i)]
        check(stack2((20, 11, Z)) == [G, STONE] and stack2((18, 13, Z)) == [G], 'regrow: second module where the end was')
        check(stack2((22, 13, Z)) == [G, PORTAL], 'regrow: the end moved on to 22: %s' % stack2((22, 13, Z)))
        tele2 = {(int(m2.tiles['x'][i]), int(m2.tiles['y'][i])): d for i, _iid, d in otbm.teleports(m2, [PORTAL])}
        check(tele2.get((22, 13)) == (500, 500, 7), 'regrow: the end teleport keeps its destination')
        check(len(m2.tiles['x']) == len(m.tiles['x']), 'regrow: same tile count as growing at once')
        once2 = digest(srv2)
        res2 = T.run(os.path.join(srv2, 'data'), plans_dir=plans2, config=CFG, compiled=comp2, log=lambda s: None, fixed_dirs=())
        check(res2['room'] == 'done' and digest(srv2) == once2, 'regrow: a second run changes nothing')
        make_area(comp['tiny_hunt'], 'tiny_hunt', (1000, 1000, 7), ground=101)
        # the same map as a map master (tools/map_master.py's marker): the area differs from its plan as if the owner
        # had edited it by hand; it is kept, nothing written
        mark = os.path.join(srv, 'data', 'world', 'w.otbm.master.json')
        open(mark, 'w').write('{"version": 1}\n')
        try:
            run(srv, plans, comp)
            check(False, 'map master: an area most of whose tiles differ is still refused')
        except T.InstallError as e:
            check('changed' in str(e), 'map master, all tiles changed: %s' % e)
        one = {(1000 + i, 1000, 7): dict(ground=G, items=[], flags=0) for i in range(3)}
        one[(1001, 1000, 7)]['items'] = [(PORTAL, {'aid': 47951})]
        one[(1000, 1000, 7)]['ground'] = 101
        open(os.path.join(comp['tiny_hunt'], 'tiny_hunt.otbm'), 'wb').write(otbm_file(one))
        open(mark, 'w').write('{"version": 1}\n')
        res, log = run(srv, plans, comp)
        check(res['areas'].get('tiny_hunt') == 'done' and digest(srv) == once, 'map master: an edited area is kept')
        check(any('tiny_hunt: placed before' not in l and 'tiny_hunt: placed already' in l and 'edited by hand' in l
                  for l in log), 'map master: logged')
        os.remove(mark)
        # no map master: a placed area whose plan changed (a new spawn list moves the decoration) is written again,
        # its spawn blocks too; the tile count stays, the other area and the old spawns are kept
        with open(os.path.join(comp['tiny_hunt'], 'tiny_hunt-spawn.xml'), 'w') as f:
            f.write('<?xml version="1.0"?>\n<spawns>\n'
                    '\t<spawn centerx="1002" centery="1000" centerz="7" radius="1">\n'
                    '\t\t<monster name="Bog Rat" x="0" y="0" z="7" spawntime="60" />\n\t</spawn>\n'
                    '\t<spawn centerx="1000" centery="1000" centerz="7" radius="1">\n'
                    '\t\t<monster name="Mire Leech" x="0" y="0" z="7" spawntime="60" />\n\t</spawn>\n</spawns>\n')
        res, _log = run(srv, plans, comp, dry=True)
        check(res['areas'].get('tiny_hunt') == 'update' and digest(srv) == once, 'changed plan, dry run: nothing written')
        res, log = run(srv, plans, comp)
        check(res['areas'] == {'tiny_hunt': 'update', 'other_hunt': 'done'}, 'changed plan: written again %s' % res['areas'])
        check(any('tiny_hunt: placed before, the plan changed' in l for l in log), 'changed plan: logged')
        m = otbm.load_otbm(os.path.join(srv, 'data', 'world', 'w.otbm'))
        i = m.find(1000, 1000, 7)
        check([int(a) for a in m.stack(i)] == [101], 'changed plan: the new tile')
        check([int(a) for a in m.stack(m.find(1001, 1000, 7))] == [G, PORTAL], 'changed plan: the exit kept')
        check(len(m.tiles['x']) == len(room_tiles()) - 8 + 9 * 8 + 8 + 6, 'changed plan: the tile count stays')
        sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
        check(sp.count('chaoscontent="tiny_hunt"') == 2 and 'name="Mire Leech"' in sp and 'name="Hydra"' in sp
              and sp.count('chaoscontent="other_hunt"') == 1, 'changed plan: its spawn blocks replaced:\n' + sp)
        twice = digest(srv)
        res, _log = run(srv, plans, comp)
        check(res['areas'].get('tiny_hunt') == 'done' and digest(srv) == twice, 'changed plan: a second run changes nothing')
        # a reorder (tiny_hunt's band now above other_hunt's) moves the display monsters; the config order is not used
        cfg2 = dict(CFG, plans=[CFG['plans'][1], CFG['plans'][0]])
        tj = os.path.join(plans, 'tiny_hunt.json')
        tplan = json.load(open(tj))
        tplan['level'] = [700, 800]
        json.dump(tplan, open(tj, 'w'))
        make_area(comp['tiny_hunt'], 'tiny_hunt', (1000, 1000, 7))
        T.run(os.path.join(srv, 'data'), plans_dir=plans, config=cfg2, compiled=comp, log=lambda s: None, fixed_dirs=())
        sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
        check('centerx="15" centery="10" centerz="6" radius="1" chaoshunt="other_hunt"' in sp
              and sp.count('chaoshunt=') == 4, 'reorder: display spawns follow the slots')

        # a target tile of the room taken
        srv, plans, comp = setup(os.path.join(root, 'b'), {(20, 12, Z): tile(G)})
        before = digest(srv)
        try:
            run(srv, plans, comp)
            check(False, 'taken room tile refused')
        except T.InstallError as e:
            check('taken' in str(e), 'taken: %s' % e)
        check(digest(srv) == before, 'nothing written')
        # an area on map tiles
        srv, plans, comp = setup(os.path.join(root, 'c'), {(1001, 1000, 7): tile(G)})
        try:
            run(srv, plans, comp)
            check(False, 'area on map tiles refused')
        except T.InstallError as e:
            check('land on tiles' in str(e), 'area clash: %s' % e)
        # a plan missing from the config: a teleport in its band's place (the highest here), its most frequent monster on display
        srv, plans, comp = setup(os.path.join(root, 'e'))
        json.dump({'id': 'late_hunt', 'name': 'late_hunt', 'level': [900, 1000], 'origin': {'x': 1200, 'y': 1000, 'z': 9},
                   'spawns': [{'monster': 'Bat', 'count': 2}, {'monster': 'Wyrm', 'count': 5}, {'monster': 'Bat', 'count': 2}]},
                  open(os.path.join(plans, 'late_hunt.json'), 'w'))
        comp['late_hunt'] = os.path.join(root, 'e', 'out', 'late_hunt')
        make_area(comp['late_hunt'], 'late_hunt', (1200, 1000, 9))
        res, log = run(srv, plans, comp)
        check(res['slots'].get('late_hunt') == (20, 11, Z), 'unlisted plan in the third slot: %s' % res['slots'])
        sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
        check('chaoshunt="late_hunt">\n\t\t<monster name="Wyrm"' in sp, 'its most frequent monster on display')
        check(any('late_hunt: not in the hunt teleports config' in l for l in log), 'logged')
        # more plans than slots
        cfg_small = json.loads(json.dumps(CFG))
        cfg_small['room']['east']['modules'] = 1
        srv, plans, comp2 = setup(os.path.join(root, 'f'))
        json.dump({'id': 'late_hunt', 'name': 'late_hunt', 'level': [900, 1000], 'origin': {'x': 1200, 'y': 1000, 'z': 9}},
                  open(os.path.join(plans, 'late_hunt.json'), 'w'))
        comp2['late_hunt'] = comp['late_hunt']
        try:
            T.run(os.path.join(srv, 'data'), plans_dir=plans, config=cfg_small, compiled=comp2, log=lambda s: None,
                  fixed_dirs=())
            check(False, 'too few slots refused')
        except T.InstallError as e:
            check('too few' in str(e), 'too few slots: %s' % e)
        # --only places one plan; the other gets no teleport
        srv, plans, comp = setup(os.path.join(root, 'd'))
        res, _log = run(srv, plans, comp, only=['other_hunt'])
        check(res['areas'] == {'tiny_hunt': 'skipped', 'other_hunt': 'todo'} and list(res['slots']) == ['other_hunt'],
              '--only: %s' % res)
        # fixed areas (the chronicle folder): placed at their origin with spawns, no teleport, no places line
        srv, plans, comp = setup(os.path.join(root, 'g'))
        fixed = os.path.join(root, 'g', 'fixed')
        os.makedirs(fixed)
        json.dump({'id': 'story_area', 'name': 'Story Area', 'level': [400, 500], 'origin': {'x': 1300, 'y': 1000, 'z': 7}},
                  open(os.path.join(fixed, 'story_area.json'), 'w'))
        json.dump({'id': 'no_origin', 'name': 'No Origin', 'level': [1, 50]}, open(os.path.join(fixed, 'no_origin.json'), 'w'))
        comp['story_area'] = os.path.join(root, 'g', 'out', 'story_area')
        make_area(comp['story_area'], 'story_area', (1300, 1000, 7))
        res, log = run(srv, plans, comp, fixed_dirs=(fixed,))
        check(res['areas'].get('story_area') == 'todo' and 'no_origin' not in res['areas'], 'fixed area placed: %s' % res['areas'])
        check('story_area' not in res['slots'] and len(res['slots']) == 2, 'no teleport for a fixed area: %s' % res['slots'])
        check(any('no_origin: no origin' in l for l in log), 'a fixed plan without an origin is logged')
        m = otbm.load_otbm(os.path.join(srv, 'data', 'world', 'w.otbm'))
        check(m.find(1300, 1000, 7) >= 0, 'the fixed area is on the map')
        sp = open(os.path.join(srv, 'data', 'world', 'w-spawn.xml')).read()
        check(sp.count('chaoscontent="story_area"') == 1 and 'chaoshunt="story_area"' not in sp, 'its spawns, no display')
        pl = open(os.path.join(srv, 'data', 'lib', 'chaos_hunt_places.lua')).read()
        check('story_area' not in pl, 'not in the places file')
        once = digest(srv)
        res, _log = run(srv, plans, comp, fixed_dirs=(fixed,))
        check(digest(srv) == once and res['areas']['story_area'] == 'done', 'fixed area: a second run changes nothing')
        # two areas on one tile
        srv, plans, comp = setup(os.path.join(root, 'h'))
        fixed = os.path.join(root, 'h', 'fixed')
        os.makedirs(fixed)
        json.dump({'id': 'story_area', 'name': 'Story Area', 'level': [400, 500], 'origin': {'x': 1001, 'y': 1000, 'z': 7}},
                  open(os.path.join(fixed, 'story_area.json'), 'w'))
        comp['story_area'] = os.path.join(root, 'h', 'out', 'story_area')
        make_area(comp['story_area'], 'story_area', (1001, 1000, 7))
        before = digest(srv)
        try:
            run(srv, plans, comp, fixed_dirs=(fixed,))
            check(False, 'overlapping areas refused')
        except T.InstallError as e:
            check('overlap' in str(e), 'overlap: %s' % e)
        check(digest(srv) == before, 'overlap: nothing written')

        # the hall order: the base hunts (a hall_hunts.csv) and the content hunts in one band order over every slot
        hall_order_checks(root)
        floor_rule_checks()
        capacity_checks()
        quest_hall_checks(root)
        wing_ground_checks(root)
        upper_wing_checks()
        shared_cell_checks(root)
        cap_attribute_checks(root)
        guard_checks(root)

        # the real hunts: ascending by band, every plan exactly once, and ascending along the corridor's slots
        real = T.plan_files(T.PLANS_DIR)
        order = T.plan_order(T.load_config(), real)
        ids = [p['id'] for p in order]
        check(sorted(ids) == sorted(real) and len(ids) == len(set(ids)), 'every hunt exactly once: %s' % ids)
        bands = [T.band_of(real, pid) for pid in ids]
        check(bands == sorted(bands), 'hunts ascending by band: %s' % list(zip(ids, bands)))
        # slots in corridor order (a west wing and an east wing, as the room has): west to east, north before south
        fake = [dict(teleport=(x, row, 6)) for x in (31686, 31614, 31670, 31610) for row in (32258, 32254)]
        fake.sort(key=lambda s: (s['teleport'][0], s['teleport'][1]))
        got = T.assign_slots(order[:len(fake)], fake, set(ids))
        seq = [got[pid]['teleport'] for pid in ids[:len(fake)]]
        check(seq == sorted(seq), 'lower bands west, higher east, north before south: %s' % seq)
        # a base display block whose monster stands off its centre (centre in the corridor, the monster one tile north
        # in the cell): taken over all the same, so no second monster on the cell ("Couldn't spawn" at startup)
        off = ('<?xml version="1.0"?>\n<spawns>\n\t<spawn centerx="11" centery="11" centerz="6" radius="1">\n'
               '\t\t<monster name="Warlock" x="0" y="-1" z="6" spawntime="120" />\n\t</spawn>\n</spawns>\n')
        new, notes = T.update_spawns(off, [], {'h': ('Hydra', [(11, 10, 6)])}, 120, takeover={(11, 10, 6)})
        check('Warlock' not in new and new.count('chaoshunt="h"') == 1, 'off-centre base display taken over: %s' % notes)
        new, notes = T.update_spawns(off, [], {'h': ('Hydra', [(11, 10, 6)])}, 120, takeover=())
        check('Warlock' in new and 'chaoshunt' not in new and any('already has a spawn' in n for n in notes),
              'an off-centre monster on a display cell is seen (no second monster on it): %s' % notes)
        # O713: a display block carries the direction toward its teleport: a north cell looks south (2), a south cell
        # north (0); the spawn file's default is north, so a block without it showed its back (and an old block without
        # the attribute is written again)
        two = '<?xml version="1.0"?>\n<spawns>\n</spawns>\n'
        dsp = {'n': ('Hydra', [(11, 32253, 6)]), 's': ('Hydra', [(11, 32259, 6)])}
        new, _ = T.update_spawns(two, [], dsp, 120, mid=32254 + 32258)
        n_blk = [b for b in T.SPAWN_RE.findall(new) if 'chaoshunt="n"' in b][0]
        s_blk = [b for b in T.SPAWN_RE.findall(new) if 'chaoshunt="s"' in b][0]
        check('direction="2"' in n_blk and 'direction="0"' in s_blk, 'display facing: north cell south, south cell north')
        old = new.replace(' direction="2"', '').replace(' direction="0"', '')
        fixed, notes = T.update_spawns(old, [], dsp, 120, mid=32254 + 32258)
        check(fixed.count('direction=') == 2 and 'direction="2"' in fixed, 'an old display block without direction is rewritten: %s' % notes)
        again, notes = T.update_spawns(fixed, [], dsp, 120, mid=32254 + 32258)
        check(again == fixed and not notes, 'display facing is idempotent')
        display_cell_checks()
        second_install_checks()
        ways_back_rule_checks()
        frame_checks(root)
        reshape_checks(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    ways_back_list_checks()
    map_cache_checks()
    csv_name_checks()
    display_monster_checks()
    cache_checks()
    pair_swap_checks()
    print('install_content_areas_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
