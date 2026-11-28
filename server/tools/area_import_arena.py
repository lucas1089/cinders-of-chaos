#!/usr/bin/env python3
"""An arena of our own tiles beside an imported room (O791, server/README.md "Imported rooms (O791)").

usage: python3 -I server/tools/area_import_arena.py build ARENA_SPEC [--plans DIR] [--chunks DIR] [--check]
       python3 -I server/tools/area_import_arena.py show ARENA_SPEC [--plans DIR] [--chunks DIR]

An imported room (area_import.py room mode) is a cut of a donated map, kept byte for byte in its chunk. When the cut is
too small for what it is used for (Ormathulak's Molten Altar: a portal hall with 90 walkable tiles), the room gets an
overlay: a second chunk of our own tiles (server/tools/areaplan/imports/<room>_arena.otbm.xz) drawn by this script from
an arena spec (server/tools/areaplan/imports/<room>.arena, JSON). area_import.py compile lays the overlay over the cut:
a tile of the overlay replaces the cut's tile on the same place. The donor's chunk never changes, so a new extract of
the cut keeps the two apart (extract runs this build again when the room spec names its arena).

The arena spec holds:
  room        the room id (server/tools/areaplan/import_rooms/<room>.json)
  chunk       the overlay chunk's file name (in areaplan/imports/)
  box         [x1, y1, x2, y2]: the room's new box on the cut's floor; every place of the box outside the cut, and every
              place of the cut from `takeover_x` east, is an overlay tile (a lava frame outside the arena walls)
  takeover_x  the first column of the cut the overlay takes over (the cut's east wall, which becomes the arena's west wall)
  interior    [x, y]: the north-west tile of the arena floor; `rows` start there, one character a tile:
                .  floor (the `floor` grounds)      r  rock rim (the `rock` grounds, walkable)
                ~  lava (the `lava` grounds)        o  a pillar on floor (`props.o`)        c  a coal basin on floor (`props.c`)
              The arena walls go round the rows on the outside ring, as the cut's own hall walls do: the north, east and
              west walls on lava, the south wall on floor (the cut's convention).
  doors       [[x, y], ...]: places of the ring that are floor instead of wall (the way from the cut into the arena)
  boss        [x, y]: the boss's new spawn point (a bare floor tile of the arena; the room plan's boss block moves there)
  floor, rock, lava   [[ground id, weight], ...]
  walls       {pole, horizontal, vertical, corner}: the wall ids of the cut's own wall family; the piece of each wall tile
              comes from its four neighbours by map_tile_rules.wall_piece (ChaosAreaGenCore.wallPiece), the cut's walls
              counted as neighbours; `wall_ids` lists every id of the family the cut uses
  border      the 12 border pieces drawn on a lava tile beside rock (areagen_config.lua `dark_rock`, rock floor over lava),
              chosen by map_tile_rules.border_pieces (ChaosAreaGenCore.borderPieces)
  props       {char: [item ids]}
  blocking    every id of the room (cut and overlay) a player cannot stand on; `walkable` every other id. The build
              refuses an id that is on neither list, so the plan's walkable counts stay true without items.otb
  seed        the seed of the ground variants (a hash of seed, place and layer: the same spec, the same bytes)

build    writes the overlay chunk and the room plan's box (origin, size), boss, stats (the whole room: tiles, walkable,
         joined to the arrival, protection zone) and its "overlay" block (chunk, spec, tiles, arena: interior box, floor,
         lava, pillars, basins, walkable tiles within 7 of the boss). --check writes nothing and exits 1 when the
         committed chunk or plan differ from what the spec gives (CI runs it).
show     prints the room as text (. floor, r rock rim, , floor with decoration, P protection zone, ~ lava, # blocking,
         T gate, B boss, A arrival).
Python 3 standard library. Test: area_import_test.py (the committed arena and a synthetic one).
"""
import copy
import hashlib
import json
import lzma
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import area_import as AI  # noqa: E402
import map_tile_rules as MR  # noqa: E402

ROOMS = os.path.join(HERE, 'areaplan', 'import_rooms')
CHUNKS = AI.CHUNKS
LEGEND = '.r~oc'
NEAR = 7        # the walkable tiles within this many tiles of the boss are counted in the plan (room to fight)


class ArenaError(Exception):
    pass


def pick(weights, seed, x, y, layer):
    """a weighted choice by a hash of the seed, the place and the layer"""
    total = sum(w for _i, w in weights)
    h = int(hashlib.sha256(('%s:%d:%d:%s' % (seed, x, y, layer)).encode()).hexdigest()[:12], 16) % total
    for i, w in weights:
        if h < w:
            return i
        h -= w
    return weights[-1][0]


def read_tiles(path):
    import area_plan_compile as PC
    _h, tiles, problems = PC.read_otbm_full(AI.read_chunk(path))
    if problems:
        raise ArenaError('%s: not a planner OTBM: %s' % (os.path.basename(path), problems[0]))
    return tiles


def layout(spec):
    """{(x, y): char} of the arena rows, the ring {(x, y)} round them, the doors {(x, y)}"""
    x0, y0 = spec['interior']
    rows = spec['rows']
    w = len(rows[0])
    if any(len(r) != w for r in rows):
        raise ArenaError('the arena rows differ in length')
    cells = {}
    for dy, r in enumerate(rows):
        for dx, c in enumerate(r):
            if c not in LEGEND:
                raise ArenaError('unknown arena character %r at row %d' % (c, dy))
            cells[(x0 + dx, y0 + dy)] = c
    x1, y1 = x0 + w - 1, y0 + len(rows) - 1
    ring = {(x, y) for x in range(x0 - 1, x1 + 2) for y in range(y0 - 1, y1 + 2)} - set(cells)
    doors = {tuple(d) for d in spec.get('doors', [])}
    if not doors <= ring:
        raise ArenaError('a door is not on the arena ring: %s' % sorted(doors - ring))
    return cells, ring, doors, (x0, y0, x1, y1)


def build_overlay(spec, cut):
    """the overlay tiles {(x, y, z): tile} of the arena spec over the cut's tiles"""
    z = next(iter(cut))[2]
    seed = spec['seed']
    walls = spec['walls']
    wall_ids = set(spec['wall_ids']) | set(walls.values())
    bx1, by1, bx2, by2 = spec['box']
    cells, ring, doors, _inner = layout(spec)
    cx = [p[0] for p in cut]
    cy = [p[1] for p in cut]
    cut_box = (min(cx), min(cy), max(cx), max(cy))
    tx = spec['takeover_x']

    def ours(x, y):
        return x >= tx or not (cut_box[0] <= x <= cut_box[2] and cut_box[1] <= y <= cut_box[3])

    places = [(x, y) for x in range(bx1, bx2 + 1) for y in range(by1, by2 + 1) if ours(x, y)]
    if not set(cells) | ring <= set(places):
        raise ArenaError('the arena and its walls leave the box or touch the cut west of takeover_x')
    wall_at = {p for p in ring if p not in doors}

    def is_wall(x, y):
        if (x, y) in wall_at:
            return True
        if ours(x, y):
            return False
        t = cut.get((x, y, z))
        return t is not None and any(i in wall_ids for i, _a in t['items'])

    def ground(kind, x, y):
        return pick(spec[kind], seed, x, y, kind)

    rock = {p for p, c in cells.items() if c == 'r'}
    out = {}
    south = max(p[1] for p in ring)
    for x, y in places:
        c = cells.get((x, y))
        items = []
        if (x, y) in wall_at:
            g = ground('floor' if y == south else 'lava', x, y)
            piece = MR.wall_piece(is_wall(x, y - 1), is_wall(x + 1, y), is_wall(x, y + 1), is_wall(x - 1, y))
            items = [walls[piece]]
        elif (x, y) in doors or c in ('.', 'o', 'c'):
            g = ground('floor', x, y)
            items = list(spec['props'].get(c, []))
        elif c == 'r':
            g = ground('rock', x, y)
        else:  # lava: the pools of the arena and the frame outside its walls
            g = ground('lava', x, y)
            nb = {k: (x + dx, y + dy) in rock for k, (dx, dy) in
                  (('n', (0, -1)), ('e', (1, 0)), ('s', (0, 1)), ('w', (-1, 0)),
                   ('ne', (1, -1)), ('nw', (-1, -1)), ('se', (1, 1)), ('sw', (-1, 1)))}
            items = [spec['border'][k] for k in MR.border_pieces(nb['n'], nb['e'], nb['s'], nb['w'], nb['ne'], nb['nw'], nb['se'], nb['sw'])]
        out[(x, y, z)] = dict(ground=g, items=[(i, {}) for i in items], flags=0)
    return out


def merged(cut, overlay):
    tiles = copy.deepcopy(cut)
    tiles.update(copy.deepcopy(overlay))
    return tiles


def walkable_set(spec, tiles):
    blocking, walk = set(spec['blocking']), set(spec['walkable'])
    unknown = set()
    out = set()
    for p, t in tiles.items():
        ids = [t['ground']] + [i for i, _a in t['items']]
        unknown |= {i for i in ids if i not in blocking and i not in walk}
        if not any(i in blocking for i in ids):
            out.add(p)
    if unknown:
        raise ArenaError('ids on neither the blocking nor the walkable list of the arena spec: %s' % sorted(unknown))
    return out


def plan_with_arena(plan, spec, spec_name, cut, overlay):
    """the room plan with its new box, boss, stats and overlay block"""
    tiles = merged(cut, overlay)
    walk = walkable_set(spec, tiles)
    z = plan['origin']['z']
    ar = tuple(plan['arrival'])
    boss = (spec['boss'][0], spec['boss'][1], z)
    cells, _ring, doors, inner = layout(spec)
    if ar not in walk:
        raise ArenaError('the arrival %s is not walkable' % (ar,))
    if boss not in walk or tiles[boss]['items'] or tiles[boss]['flags'] or cells.get(boss[:2]) != '.':
        raise ArenaError('the boss %s does not stand on a bare floor tile of the arena' % (boss,))
    region = AI.joined(walk, ar)
    if boss not in region:
        raise ArenaError('the boss %s is out of reach of the arrival' % (boss,))
    xs = [p[0] for p in tiles]
    ys = [p[1] for p in tiles]
    new = copy.deepcopy(plan)
    new['origin'] = dict(plan['origin'], x=min(xs), y=min(ys))
    new['size'] = [max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]
    if new['size'][0] * new['size'][1] != len(tiles):
        raise ArenaError('the room does not fill its box (%d tiles in %s)' % (len(tiles), new['size']))
    new['boss'] = dict(plan['boss'], at=list(boss))
    st = dict(plan['stats'])
    st.update(tiles=len(tiles), walkable=len(walk), joined=len(region),
              pz=sum(1 for t in tiles.values() if t['flags'] & AI.TF_PZ),
              nologout=sum(1 for t in tiles.values() if t['flags'] & AI.TF_NOLOGOUT))
    new['stats'] = st
    arena_walk = [(x, y, z) for (x, y) in cells if (x, y, z) in walk]
    new['overlay'] = dict(chunk=spec['chunk'], spec=spec_name, tiles=len(overlay),
                          arena=dict(box=list(inner), walkable=len(arena_walk),
                                     floor=sum(1 for c in cells.values() if c == '.'),
                                     rock=sum(1 for c in cells.values() if c == 'r'),
                                     lava=sum(1 for c in cells.values() if c == '~'),
                                     pillars=sum(1 for c in cells.values() if c == 'o'),
                                     basins=sum(1 for c in cells.values() if c == 'c'),
                                     doors=len(doors),
                                     near_boss=sum(1 for p in arena_walk if max(abs(p[0] - boss[0]), abs(p[1] - boss[1])) <= NEAR)))
    return new


def overlay_bytes(plan, tiles):
    import area_plan_compile as PC
    return PC.otbm_bytes(plan['name'], plan['id'], 'our arena beside the imported cut', tiles,
                         plan['id'] + '-spawn.xml', plan['id'] + '-house.xml')


def plan_text(plan):
    return json.dumps(plan, indent=1, sort_keys=False) + '\n'


def build(spec_path, plans=ROOMS, chunks=CHUNKS, check=False, log=print):
    """returns (plan, overlay tiles); check: True when the committed files are what the spec gives"""
    spec = json.load(open(spec_path, encoding='utf-8'))
    plan_path = os.path.join(plans, spec['room'] + '.json')
    plan = json.load(open(plan_path, encoding='utf-8'))
    cut = read_tiles(os.path.join(chunks, plan['chunk']))
    overlay = build_overlay(spec, cut)
    new = plan_with_arena(plan, spec, os.path.basename(spec_path), cut, overlay)
    data = overlay_bytes(plan, overlay)
    chunk = os.path.join(chunks, spec['chunk'])
    a = new['overlay']['arena']
    log('%s: arena %d walkable (%d floor, %d rock rim, %d lava, %d pillars, %d basins, %d within %d of the boss); room %d tiles, '
        '%d walkable, %d joined, %d protection zone, box %s at %d,%d,%d'
        % (spec['room'], a['walkable'], a['floor'], a['rock'], a['lava'], a['pillars'], a['basins'], a['near_boss'], NEAR,
           new['stats']['tiles'], new['stats']['walkable'], new['stats']['joined'], new['stats']['pz'], new['size'],
           new['origin']['x'], new['origin']['y'], new['origin']['z']))
    if check:
        ok = True
        if not os.path.isfile(chunk) or AI.read_chunk(chunk) != data:
            log('%s differs from what %s gives' % (spec['chunk'], os.path.basename(spec_path)))
            ok = False
        if open(plan_path, encoding='utf-8').read() != plan_text(new):
            log('%s differs from what %s gives' % (os.path.basename(plan_path), os.path.basename(spec_path)))
            ok = False
        return ok, new, overlay
    with lzma.open(chunk, 'wb', preset=6) as f:
        f.write(data)
    with open(plan_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(plan_text(new))
    return True, new, overlay


def show(plan_path, spec=None, log=print):
    plan = json.load(open(plan_path, encoding='utf-8'))
    import area_plan_compile as PC
    _h, tiles, _p = PC.read_otbm_full(AI.merged_chunk(plan, plan_path))
    if spec is None:
        spec = json.load(open(os.path.join(os.path.dirname(AI.chunk_path(plan, plan_path)), plan['overlay']['spec']), encoding='utf-8'))
    walk = walkable_set(spec, tiles)
    lava, blocking, rock = {g for g, _w in spec['lava']}, set(spec['blocking']), {g for g, _w in spec['rock']}
    o, (w, h) = plan['origin'], plan['size']
    boss = tuple(plan['boss']['at'])
    for y in range(o['y'], o['y'] + h):
        row = ''
        for x in range(o['x'], o['x'] + w):
            p = (x, y, o['z'])
            t = tiles.get(p)
            ids = [i for i, _a in t['items']] if t else []
            if t is None:
                row += ' '
            elif p == boss:
                row += 'B'
            elif list(p) == plan['arrival']:
                row += 'A'
            elif AI.PORTAL_ID in ids:
                row += 'T'
            elif p in walk:
                row += 'P' if t['flags'] & AI.TF_PZ else (',' if ids else ('r' if t['ground'] in rock else '.'))
            elif t['ground'] in lava and not any(i in blocking for i in ids):
                row += '~'
            else:
                row += '#'
        log('%d %s' % (y, row))


def main(argv):
    if len(argv) < 2 or argv[0] not in ('build', 'show'):
        print(__doc__)
        return 2
    cmd, args = argv[0], list(argv[1:])
    kw = {}
    for flag in ('--plans', '--chunks'):
        if flag in args:
            k = args.index(flag)
            kw[flag[2:]] = args[k + 1]
            del args[k:k + 2]
    check = '--check' in args
    args = [a for a in args if a != '--check']
    try:
        if cmd == 'show':
            spec = json.load(open(args[0], encoding='utf-8'))
            show(os.path.join(kw.get('plans', ROOMS), spec['room'] + '.json'), spec)
            return 0
        ok, _new, _ov = build(args[0], check=check, **kw)
        return 0 if ok else 1
    except (ArenaError, AI.ImportError_, OSError, ValueError, KeyError) as e:
        print('refused: %s' % e)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
