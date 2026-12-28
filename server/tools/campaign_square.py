#!/usr/bin/env python3
"""The paved square north of a campaign city's plaza (O1216): bays side by side with walls between them.

Owner 2026-12-28, on the picture of the first square: "organize mais bonito, não deixe tudo espalhado desse jeito. coloque
umas decorações, ou então um do lado do outro, mas separando com paredes, tudo certinho".

Everything stands in a row of bays: a back wall, side walls, a floor of its own, a hanging on the back wall. The first
city has three rows, west and east of an avenue of lamps: the crafting tables and the portals of the systems (two rows
each). The other cities have the two rows of crafting tables.

The roulettes have a hall of their own under that square (owner 2026-12-28: "coloque um tp para uma área de roletas, e lá
faça uma sala com elas, com exemplo do que elas dropam mostrado atrás delas"): a bay each, a counter with real prizes of
its pool behind its strip, one portal in and one back.

plan(room, main) and hall(x, y, z, rolls, shown) are pure geometry; lay() puts a plan on the tiles; faults() holds a
built world to the same plan. The walls, floors and hangings come from the planner's brushes and decoration kits.
Standard library only.
"""
import os
import re

import map_tile_rules as MR

WIDE = 3            # free tiles between two side walls (a table or a portal is drawn over 3 x 3 tiles, up and left)
DEEP = 3            # rows of a bay before its back wall in the first city
SIZE = (19, 11)     # the square of a city
MAIN = (40, 15)     # and of the first one: 17 tiles of bays, an avenue of 2, 21 tiles of bays
TIER = 7            # rows from one back wall to the next in the first city
EAST = 19           # the east bays' first column
PORTALS = (('chronicle_cinderscar_breach', 'chronicle_ossuary_stair', 'worldboss', 'harvest', 'siege'),
           ('hideout', 'guildhall', 'memorial', 'descent', 'raid'))      # the far row opens for a while, the near one always stands
GATE = 29634        # the portal to the hall of the roulettes and the one back: the royal golden gate of the client pair
GATE_AID = 47861    # cityportals_config.lua `fixed`: the labels and the look texts of both
BACK_AID = 47862
SHOWN_AID = 47860   # roulette_belt.lua R.AID: nobody moves, uses or trades an item that carries it
CASE = 1617         # the counter the prizes lie on (building_families.json)
HALL = (39, 18)     # the hall: the two short strips beside the longest, the two others below them
POOLS = ('boss_roulette_config.lua', 'roulette_exercise_config.lua', 'roulette_premium_config.lua', 'roulette_crystal_config.lua')
# kind of bay -> (floor family, group of the hanging, its row in the group)
LOOK = dict(portal=('tiles', 'tapestry_h', 5), craft=('marble', 'tapestry_h', 3), roulette=('tiles', 'tapestry_h', 4),
            hall=('marble', 'tapestry_h', 4))
WALL = dict(sky='sky', hell='darkstone')      # the wall brush by the continent's theme, else BRICK
BRICK = 'k_brick'
TORCH, LAMP, POST, STATUE = 'torch_h', 'big_coal_basin', 'bushes', 'statues'


def _blank():
    return dict(walls=set(), floor={}, hang={}, torch=set(), lamps=[], posts=[], statues=[], tables=[], portals={}, gate=None,
                rolls={}, shown={}, landing=None)


def _row(out, at, x, y, kind, n, deep, wide=WIDE):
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


def plan(room, main):
    """the square's layout in room (x1, y1, x2, y2, z), None when it does not fit.
    -> dict(walls: {tile}, floor: {tile: bay kind}, hang: {tile: bay kind}, torch: {tile}, lamps, posts, statues: [tile],
    tables: [tile], portals: {key: tile}, gate: the tile of the portal to the hall of the roulettes or None, rolls: {action
    id: (lever, [strip])}, shown: {tile: (item id, count)}, landing: tile)"""
    ox, oy, x2, y2, z = room
    w, h = MAIN if main else SIZE
    if x2 - ox + 1 < w or y2 - oy + 1 < h:
        return None
    out = _blank()

    def at(x, y):
        return ox + x, oy + y, z

    if main:
        for j, keys in enumerate(PORTALS):
            y = j * TIER
            for k, f in zip(keys, _row(out, at, EAST, y, 'portal', len(keys), DEEP)):
                out['portals'][k] = at(f + 1, y + 2)      # owner 2026-12-28: one tile up and one to the left of the bay's corner
            bays = _row(out, at, 0, y, 'craft', 4, DEEP)
            for f in bays[:4 - j]:
                out['tables'].append(at(f + 2, y + 2))
            front = y + DEEP + 1
            out['lamps'] += [at(16, front), at(EAST, front)]
            if not j:
                out['posts'] += [at(0, front + 1), at(w - 1, front + 1)]
        # the bay beside the avenue the seven tables leave free: the way to the roulettes
        f, y = bays[3], TIER
        out['gate'] = at(f + 1, y + 2)
        out['floor'].update({at(f + i, y + j): 'portal' for i in range(WIDE) for j in range(1, DEEP + 1)})
        out['hang'][at(f + 1, y)] = 'portal'
        out['statues'] += [at(x, h - 2) for x in (1, 14, w - 19, w - 2)]
        out['landing'] = at(17, h - 3)
    else:
        for f in _row(out, at, 1, 0, 'craft', 4, 2) + _row(out, at, 3, 5, 'craft', 3, 2):
            out['tables'].append(at(f + 2, 2 if len(out['tables']) < 4 else 7))
        out['lamps'] += [at(1, 3), at(18, 3), at(3, 8), at(16, 8)]
        out['landing'] = at(9, 9)
    return out


def prizes(scripts=None):
    """{action id: [(item id, count)]}: what a roulette shows, from the pool of its config: one prize of every kind in turn,
    in the pool's order, no item twice"""
    scripts = scripts or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos')
    out = {}
    for name in POOLS:
        text = open(os.path.join(scripts, name), encoding='utf-8').read()
        kinds, seen, rows = {}, set(), []
        for item, most, kind in re.findall(r'\{id = (\d+), name = "[^"]*", count = \{\d+, (\d+)\}, chance = \d+, kind = "(\w+)"\}', text):
            kinds.setdefault(kind, []).append((int(item), int(most)))
        while any(kinds.values()):
            for v in kinds.values():
                while v and v[0][0] in seen:
                    v.pop(0)
                if v:
                    seen.add(v[0][0])
                    rows.append(v.pop(0))
        aids = re.search(r'actionIds = \{([\d, ]+)\}', text)
        out.update({int(a): rows for a in aids.group(1).split(',')})
    return out


def hall(ox, oy, z, rolls, shown):
    """the hall of the roulettes with its corner at ox, oy. rolls: [(action id, strip length)]; shown: prizes().
    -> a plan like plan()'s, None when the roulettes do not fit. A bay from its back wall down: the counter with the prizes,
    a free row, the dark band of the strip with the lever in its middle (owner 2026-12-28: "coloque as roletas no meio",
    "alavanca aqui", "coloque ela na parte mais escura"), a free row. The items run over the band and pass the lever by. The free row stays: a spin clears every item with SHOWN_AID a tile round its strip"""
    w, h = HALL
    out = _blank()

    def at(x, y):
        return ox + x, oy + y, z

    out['floor'] = {at(x, y): 'hall' for x in range(w) for y in range(h)}
    rows = sorted(rolls, key=lambda r: (-r[1], r[0]))
    if len(rows) != 5:
        return None
    big, two, small = rows[0], rows[1:3], rows[3:]
    for (aid, length), x, y, wide in [(small[0], 0, 0, 9), (big, 10, 0, 17), (small[1], 28, 0, 9), (two[0], 0, 7, 15), (two[1], 22, 7, 15)]:
        if length + 3 > wide or length % 2 or not shown.get(aid):
            return None
        f = _row(out, at, x, y, 'roulette', 1, 4, wide)[0]
        band = [at(f + (wide - length - 1) // 2 + i, y + 3) for i in range(length + 1)]
        lever = band.pop(length // 2)
        out['rolls'][aid] = (lever, band)
        out['floor'].update({t: 'hall' for t in band + [lever]})      # the strip shows on the bay's floor
        n = min(len(shown[aid]), wide)
        n -= (wide - n) % 2      # as many free tiles west of the prizes as east of them
        for i, row in enumerate(shown[aid][:n]):
            out['shown'][at(f + (wide - n) // 2 + i, y + 1)] = row
    out['walls'] |= {at(x, y) for x in range(w) for y in (0, h - 1)} | {at(x, y) for x in (0, w - 1) for y in range(h)}
    out['statues'] += [at(x, h - 2) for x in (1, 14, w - 15, w - 2)]
    out['lamps'] += [at(10, 5), at(28, 5), at(16, 12), at(22, 12)]      # where a bay's wall ends, off every counter
    out['gate'] = at(w // 2 + 1, h - 3)
    out['landing'] = at(w // 2, h - 7)
    for t in out['walls']:
        out['floor'].pop(t, None)
    return out


def landing(room, main):
    """where a traveller arrives on the square, off every bay; None when the square does not fit"""
    p = plan(room, main)
    return p and p['landing']


def art(theme, client_pair):
    """(wall brush {piece: ids}, {bay kind: floor id}, {bay kind: hanging}, {'torch', 'lamp', 'post', 'statue': id})"""
    import area_plan_core as C
    import area_plan_decor as D
    m, groups = C.materials(client_pair=client_pair), D.kits()['groups']
    floors = {k: m['families'][fam]['grounds'][0] for k, (fam, _g, _n) in LOOK.items()}
    floors = {k: (g[0] if isinstance(g, (list, tuple)) else g) for k, g in floors.items()}
    return (m['walls'][WALL.get(theme, BRICK)], floors, {k: groups[g]['ids'][n] for k, (_f, g, n) in LOOK.items()},
            dict(torch=groups[TORCH]['ids'][0], lamp=groups[LAMP]['ids'][0], post=groups[POST]['ids'][1], statue=groups[STATUE]['ids'][1]))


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
            out[t] = (out.get(t, (None,))[0], [props[kind]], True)
    for t, (item, _count) in p['shown'].items():
        out[t] = (floors['roulette'], [CASE, item], True)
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
        if t in p['shown']:
            tile['items'][-1] = (items[-1], dict(aid=SHOWN_AID, count=p['shown'][t][1]))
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
        + [('roulette %d' % a, lever) for a, (lever, _s) in sorted(p['rolls'].items())] \
        + [('gate', t) for t in (p['gate'],) if t]
    return ['the %s at %s is not reached from the arrival' % (what, t) for what, t in want
            if (t[0], t[1] + 1, t[2]) not in seen]


def faults(p, tiles, walk, theme, client_pair, allowed, border=()):
    """[message]: every tile of the plan holds what the plan lays, and nothing else stands on the square. allowed:
    {tile: {item id}}: the tables with their left pieces, the levers and the gate"""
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
        if t in p['shown'] and tile['items'][-1:] != [(items[-1], dict(aid=SHOWN_AID, count=p['shown'][t][1]))]:
            out.append('the prize on show at %s can be taken' % (t,))
        if blocks == (t in walk) and t not in allowed:
            out.append('the tile %s %s' % (t, 'is open where a wall or a prop stands' if blocks else 'is closed'))
    return out
