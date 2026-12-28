#!/usr/bin/env python3
"""The paved square north of a campaign city's plaza (O1216): bays side by side with walls between them.

Owner 2026-12-28, on the picture of the first square: "organize mais bonito, não deixe tudo espalhado desse jeito. coloque
umas decorações, ou então um do lado do outro, mas separando com paredes, tudo certinho".

Everything stands in a row of bays: a back wall, side walls, a floor of its own, a hanging on the back wall. The first
city has three rows, west and east of an avenue of lamps: the crafting tables and the portals of the systems (two rows
each), then the roulettes, one lane each. The other cities have the two rows of crafting tables.

plan(room, main) is pure geometry; lay() puts it on the tiles; faults() holds a built world to the same plan. The walls,
floors and hangings come from the planner's brushes and decoration kits. Standard library only.
"""
import map_tile_rules as MR

WIDE = 3            # free tiles between two side walls (a table or a portal is drawn over 3 x 3 tiles, up and left)
DEEP = 3            # rows of a bay before its back wall in the first city
SIZE = (19, 11)     # the square of a city
MAIN = (40, 22)     # and of the first one: 17 tiles of bays, an avenue of 2, 21 tiles of bays
TIER = 7            # rows from one back wall to the next in the first city
EAST = 19           # the east bays' first column
PORTALS = (('chronicle_cinderscar_breach', 'chronicle_ossuary_stair', 'worldboss', 'harvest', 'siege'),
           ('hideout', 'guildhall', 'memorial', 'descent', 'raid'))      # the far row opens for a while, the near one always stands
# kind of bay -> (floor family, group of the hanging, its row in the group)
LOOK = dict(portal=('tiles', 'tapestry_h', 5), craft=('marble', 'tapestry_h', 3), roulette=('tiles', 'tapestry_h', 4),
            store=('marble', 'tapestry_h', 3))
WALL = dict(sky='sky', hell='darkstone')      # the wall brush by the continent's theme, else BRICK
BRICK = 'k_brick'
TORCH, LAMP, POST, STATUE, STORE = 'torch_h', 'big_coal_basin', 'bushes', 'statues', ('crates', 'barrels')


def plan(room, main, rolls=()):
    """the square's layout in room (x1, y1, x2, y2, z), None when it does not fit. rolls: [(action id, strip length)].
    -> dict(walls: {tile}, floor: {tile: bay kind}, hang: {tile: bay kind}, torch: {tile}, lamps, posts, statues, store: [tile],
    tables: [tile], portals: {key: tile}, rolls: {action id: (lever, [strip])}, landing: tile)"""
    ox, oy, x2, y2, z = room
    w, h = MAIN if main else SIZE
    if x2 - ox + 1 < w or y2 - oy + 1 < h:
        return None
    out = dict(walls=set(), floor={}, hang={}, torch=set(), lamps=[], posts=[], statues=[], store=[], tables=[], portals={}, rolls={})

    def at(x, y):
        return ox + x, oy + y, z

    def row(x, y, kind, n, deep, wide=WIDE):
        """n bays from the wall at x, y to the east -> the first free column of each"""
        end = x + n * (wide + 1)
        out['walls'] |= {at(i, y) for i in range(x, end + 1)}
        out['walls'] |= {at(x + k * (wide + 1), y + j) for k in range(n + 1) for j in range(1, deep + 1)}
        firsts = [x + 1 + k * (wide + 1) for k in range(n)]
        for f in firsts:
            out['floor'].update({at(f + i, y + j): kind for i in range(wide) for j in range(1, deep + 1)})
            out['hang'][at(f + wide // 2, y)] = kind
            if wide > WIDE:
                out['torch'] |= {at(f + i, y) for i in range(1, wide - 1, 4) if abs(i - wide // 2) > 1}
        return firsts

    if main:
        for j, keys in enumerate(PORTALS):
            y = j * TIER
            for k, f in zip(keys, row(EAST, y, 'portal', len(keys), DEEP)):
                out['portals'][k] = at(f + 2, y + DEEP)
            bays = row(0, y, 'craft', 4, DEEP)
            for f in bays[:4 - j]:
                out['tables'].append(at(f + 2, y + 2))
            for f in bays[4 - j:]:
                out['store'] += [at(f, y + 1), at(f + 1, y + 1), at(f + 2, y + 1), at(f, y + 2)]
                out['floor'].update({t: 'store' for t in out['floor'] if t[0] in range(ox + f, ox + f + 3) and oy + y < t[1] <= oy + y + DEEP})
            front = y + DEEP + 1
            out['lamps'] += [at(16, front), at(EAST, front)]
            out['posts'] += [at(0, front + 1), at(w - 1, front + 1)]
        y = 2 * TIER
        left = sorted(rolls, key=lambda r: (-r[1], r[0]))
        lanes = [(0, y, 1, 15), (EAST, y, 1, 19), (0, y + 3, 1, 15), (EAST, y + 3, 2, 9)]
        for x, yy, n, wide in lanes:
            for f in row(x, yy, 'roulette', n, 1, wide):
                if not left:
                    continue
                aid, length = left.pop(0)
                s = f + (wide - length - 1) // 2
                out['rolls'][aid] = (at(s, yy + 1), [at(s + 1 + i, yy + 1) for i in range(length)])
        if left:
            return None
        out['statues'] += [at(x, y + 6) for x in (1, 14, w - 19, w - 2)]
        out['landing'] = at(17, y - 2)
    else:
        for f in row(1, 0, 'craft', 4, 2) + row(3, 5, 'craft', 3, 2):
            out['tables'].append(at(f + 2, 2 if len(out['tables']) < 4 else 7))
        out['lamps'] += [at(1, 3), at(18, 3), at(3, 8), at(16, 8)]
        out['landing'] = at(9, 9)
    return out


def landing(room, main):
    """where a traveller arrives on the square, off every bay; None when the square does not fit"""
    p = plan(room, main)
    return p and p['landing']


def art(theme, client_pair):
    """(wall brush {piece: ids}, {bay kind: floor id}, {bay kind: hanging}, {'torch', 'lamp', 'post', 'statue': id, 'store': ids})"""
    import area_plan_core as C
    import area_plan_decor as D
    m, groups = C.materials(client_pair=client_pair), D.kits()['groups']
    floors = {k: m['families'][fam]['grounds'][0] for k, (fam, _g, _n) in LOOK.items()}
    floors = {k: (g[0] if isinstance(g, (list, tuple)) else g) for k, g in floors.items()}
    return (m['walls'][WALL.get(theme, BRICK)], floors, {k: groups[g]['ids'][n] for k, (_f, g, n) in LOOK.items()},
            dict(torch=groups[TORCH]['ids'][0], lamp=groups[LAMP]['ids'][0], post=groups[POST]['ids'][1], statue=groups[STATUE]['ids'][1],
                 store=[groups[g]['ids'][0] for g in STORE]))


def pieces(p, theme, client_pair):
    """{tile: (floor id or None, [item, ...], blocks)} of a plan: everything but the tables, the levers and the portals"""
    brush, floors, hangs, props = art(theme, client_pair)
    out = {t: (floors[k], [], False) for t, k in p['floor'].items()}
    for x, y, z in p['walls']:
        n, e, s, w = ((x + dx, y + dy, z) in p['walls'] for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)))
        out[(x, y, z)] = (None, [brush[MR.wall_piece(n, e, s, w)][0]], True)
    for t, k in p['hang'].items():
        out[t][1].append(hangs[k])
    for t in p['torch']:
        out[t][1].append(props['torch'])
    for kind in ('lamp', 'post', 'statue'):
        for t in p[kind + 's']:
            out[t] = (None, [props[kind]], True)
    for i, t in enumerate(p['store']):
        out[t] = (out[t][0], [props['store'][i % 2]], True)
    return out


def lay(p, tiles, walk, theme, client_pair, border=()):
    """put the walls, floors and decoration of a plan on the tiles; the edge pieces (`border`) stay under a wall, not on a
    floor of its own. -> the tiles it laid"""
    got = pieces(p, theme, client_pair)
    for t, (ground, items, blocks) in got.items():
        tile = tiles[t]
        if ground:
            tile['ground'] = ground
        tile['items'] = ([] if ground else [it for it in tile['items'] if it[0] in border]) + [(i, {}) for i in items]
        if blocks:
            walk.discard(t)
    return set(got)


def reached(p, walk):
    """[message]: the tile before every table and portal and beside every lever is reached on foot from the arrival"""
    seen, line = {p['landing']}, [p['landing']]
    for x, y, z in line:
        for q in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z)):
            if q in walk and q not in seen:
                seen.add(q)
                line.append(q)
    want = [('table', t) for t in p['tables']] + [('portal %s' % k, t) for k, t in sorted(p['portals'].items())] \
        + [('roulette %d' % a, lever) for a, (lever, _s) in sorted(p['rolls'].items())]
    return ['the %s at %s is not reached from the arrival' % (what, t) for what, t in want
            if (t[0], t[1] + 1, t[2]) not in seen]


def faults(p, tiles, walk, theme, client_pair, allowed, border=()):
    """[message]: every tile of the plan holds what the plan lays, and nothing else stands on the square. allowed:
    {tile: {item id}}: the tables with their left pieces and the levers"""
    out = reached(p, walk)
    got = pieces(p, theme, client_pair)
    x1, y1 = min(t[0] for t in got), min(t[1] for t in got)
    x2, y2, z = max(t[0] for t in got), max(t[1] for t in got), p['landing'][2]
    for t in ((x, y, z) for y in range(y1, y2 + 1) for x in range(x1, x2 + 1)):
        ground, items, blocks = got.get(t, (None, [], False))
        tile = tiles.get(t) or dict(ground=0, items=())
        have = [i for i, _a in tile['items'] if i not in border and i not in allowed.get(t, ())]
        if have != items:
            out.append('the square holds %s at %s, planned %s' % (have, t, items))
        if ground and tile['ground'] != ground:
            out.append('the floor at %s is %d, planned %d' % (t, tile['ground'], ground))
        if blocks == (t in walk) and t not in allowed:
            out.append('the tile %s %s' % (t, 'is open where a wall or a prop stands' if blocks else 'is closed'))
    return out
