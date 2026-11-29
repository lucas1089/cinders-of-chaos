#!/usr/bin/env python3
"""An arena of our own tiles beside an imported room, and wings of our own tiles beside an imported hunt (O791,
server/README.md "Imported hunts and rooms of the donated map (O791)").

usage: python3 -I server/tools/area_import_arena.py build ARENA_OR_WINGS_SPEC [--plans DIR] [--chunks DIR] [--check]
       python3 -I server/tools/area_import_arena.py show ARENA_OR_WINGS_SPEC [--plans DIR] [--chunks DIR]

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
Wings of a hunt (O791 follow-up): the same build and show take a wings spec (server/tools/areaplan/imports/<hunt>.wings,
JSON) for an imported hunt that is too small for the hunt audit. It draws wings of our own tiles beside the cut
(<hunt>_wings.otbm.xz: caves, crypt rooms, island or swamp ground), joined to the cut where its walkable tiles meet
the cut's box, and rewrites the hunt plan's box, spawns (the mix at `per100` over the whole walkable area joined to the
arrival), stats and "overlay" block (per wing: box, walkable, rooms). The wings spec holds hunt, chunk, seed, frame,
outside (M rock or L water round the wings), wings [{id, box, target, radius, rooms: crypt, corridor, core, loops}],
cut {mass, liquid} (the cut's grounds by class), floor, patches [{ground, over, border, share, radius}], room_floor,
walls, mass {ground, border, on}, liquid {ground, border, on, pools}, decor {slot: {items, share, gap}}, sizes,
clear (places no spawn point comes within 2 tiles of), per100, pack, mix, blocking, walkable. See the comment block
"wings of a hunt" below for the classes and the border rule. --check as for an arena.
Python 3 standard library (numpy for the spawn points). Test: area_import_test.py (the committed arena and wings, a
synthetic arena).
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


# ------------------------------------------------------------------------------------------------ wings of a hunt (O791 follow-up)
# A cut hunt that is too small for the hunt audit (`small`: a full sweep under 45 s) grows by wings of our own tiles laid
# beside the cut: <hunt>.wings (JSON, server/tools/areaplan/imports/) names the wings, the ground families, border pieces,
# walls and decoration; this script draws them into <hunt>_wings.otbm.xz and rewrites the hunt plan's box, spawns, stats
# and "overlay" block. The donor's chunk never changes.
#
# Classes of a place: F floor (the floor family), P patch (a family over or under the floor), R room floor (rooms of a
# crypt), W wall (on room floor, the wall brush), M mass (mountain or earth: blocking ground), L liquid (water or lava).
# A border piece lies on the lower ground of a pair: `mass.on` and `liquid.on` say on which ("land" for mountain over
# floor and water over floor, "liquid" for floor over lava). The cut's tiles count as neighbours by their ground
# (`cut.mass`, `cut.liquid`, every other ground is land); a new tile beside a cut tile never takes a class that would
# need a piece on the cut's tile (a new tile beside the cut's floor is floor, beside its lava lava), so every cut tile
# keeps its bytes.
CLS_LAND = ('F', 'P', 'R')
D8W = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))   # the ring, clockwise from north


def wing_rng(seed, *parts):
    import random
    return random.Random(int(hashlib.sha256((':'.join([str(seed)] + [str(p) for p in parts])).encode()).hexdigest()[:16], 16))


def hpick(seed, x, y, layer, n):
    """a stable number 0..n-1 of the seed, the place and the layer"""
    return int(hashlib.sha256(('%s:%d:%d:%s' % (seed, x, y, layer)).encode()).hexdigest()[:12], 16) % n


def disc(cx, cy, r):
    ri = int(r + 1)
    return [(cx + dx, cy + dy) for dx in range(-ri, ri + 1) for dy in range(-ri, ri + 1) if dx * dx + dy * dy <= (r + 0.5) ** 2]


def blob(rng, cx, cy, r):
    """a noisy round room: eight radii between 0.75 r and 1.25 r, the tile's radius by its angle"""
    import math
    radii = [r * (0.75 + 0.5 * rng.random()) for _k in range(8)]
    ri = int(r * 1.25 + 1)
    out = []
    for dx in range(-ri, ri + 1):
        for dy in range(-ri, ri + 1):
            a = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0 * 8
            k = int(a)
            f = a - k
            rr = radii[k % 8] * (1 - f) + radii[(k + 1) % 8] * f
            if dx * dx + dy * dy <= rr * rr:
                out.append((cx + dx, cy + dy))
    return out


def straight(rng, a, b):
    """a crypt passage from a to b: along one axis, then the other (which first by the rng)"""
    (x, y), out = a, [tuple(a)]
    order = ('x', 'y') if rng.random() < 0.5 else ('y', 'x')
    for ax in order:
        while (x if ax == 'x' else y) != (b[0] if ax == 'x' else b[1]):
            if ax == 'x':
                x += 1 if b[0] > x else -1
            else:
                y += 1 if b[1] > y else -1
            out.append((x, y))
    return out


def corridor(rng, a, b, wobble=0.3):
    """a wandering line of places from a to b: each step goes toward b, now and then one tile aside"""
    x, y = a
    out = [(x, y)]
    guard = 0
    while (x, y) != tuple(b) and guard < 2000:
        guard += 1
        dx = (b[0] > x) - (b[0] < x)
        dy = (b[1] > y) - (b[1] < y)
        if rng.random() < wobble:
            if dx and dy:
                if rng.random() < 0.5:
                    dx = 0
                else:
                    dy = 0
            elif dx:
                dy = rng.choice((-1, 1))
            else:
                dx = rng.choice((-1, 1))
        x, y = x + dx, y + dy
        out.append((x, y))
    return out


class WingsError(ArenaError):
    pass


class Wings(object):
    """the wings of one hunt: generate() fills self.cls {(x, y): class} and self.rooms; tiles() gives the overlay"""

    def __init__(self, spec, plan, cut):
        self.spec, self.plan, self.cut = spec, plan, cut
        self.z = plan['origin']['z']
        xs = [p[0] for p in cut]
        ys = [p[1] for p in cut]
        self.cbox = (min(xs), min(ys), max(xs), max(ys))
        self.seed = spec['seed']
        self.frame = spec.get('frame', 8)
        cm, cl, co = set(spec['cut']['mass']), set(spec['cut']['liquid']), set(spec['cut'].get('other', []))
        self.ccls = {}
        for (x, y, _z), t in cut.items():   # X: a blocking ground of the cut of another family (no piece either way)
            g = t['ground']
            self.ccls[(x, y)] = 'M' if g in cm else ('L' if g in cl else ('X' if g in co else 'F'))
        self.blocking = set(spec['blocking'])
        self.cwalk = {(x, y) for (x, y, _z), t in cut.items()
                      if t['ground'] not in self.blocking and not any(i in self.blocking for i, _a in t['items'])}
        self.cls = {}
        self.rooms = []
        # `takeover`: rectangles [x1, y1, x2, y2] of the cut whose blocking tiles (rock, borders) the overlay replaces by
        # our floor, to join a walkable pocket of the cut to the part the arrival reaches (the chunk keeps its bytes:
        # the overlay lays its tile over the cut's, as the Molten Altar arena takes over the cut's east wall)
        self.takeover = set()
        for r in spec.get('takeover', []):
            for x in range(r[0], r[2] + 1):
                for y in range(r[1], r[3] + 1):
                    if (x, y, self.z) in cut and (x, y) not in self.cwalk:
                        self.takeover.add((x, y))
        for p in self.takeover:
            del self.ccls[p]
            self.cls[p] = 'F'
        self.mass_on = spec['mass'].get('on', 'land')
        self.liq_on = spec.get('liquid', {}).get('on', 'land')
        self.default = spec.get('outside', 'M')    # the class of the frame round the wings (M rock, L sea)

    # ---- classes
    def in_cut_box(self, x, y):
        b = self.cbox
        return b[0] <= x <= b[2] and b[1] <= y <= b[3]

    def c(self, x, y):
        if (x, y) in self.cls:
            return self.cls[(x, y)]
        return self.ccls.get((x, y))

    def over(self, upper, lower):
        """True when a tile of class `upper` lays a border piece on a neighbour of class `lower`"""
        if lower in CLS_LAND:
            return (upper == 'M' and self.mass_on == 'land') or (upper == 'L' and self.liq_on == 'land')
        if lower == 'L':
            return upper in CLS_LAND and self.liq_on == 'liquid'
        return False

    def effective(self, x, y):
        """a land tile with no blocking border piece (a piece of an upper neighbour): walkable before decoration"""
        k = self.c(x, y)
        if k not in CLS_LAND:
            return False
        for dx, dy in D8W:
            n = self.c(x + dx, y + dy)
            if n is not None and self.over(n, k) and self.piece_blocks(n):
                return False
        return True

    def piece_blocks(self, upper):
        return upper in ('M', 'L')

    # ---- generation
    def entries(self, box):
        """runs of cut walkable tiles on the edge of the cut box that face the wing box: [[(x, y) of the outside tile]]"""
        x1, y1, x2, y2 = box
        b = self.cbox
        out = []
        for side, (dx, dy) in (('w', (-1, 0)), ('e', (1, 0)), ('n', (0, -1)), ('s', (0, 1))):
            if side in 'we':
                ex = b[0] if side == 'w' else b[2]
                line = [(ex, y) for y in range(b[1], b[3] + 1)]
            else:
                ey = b[1] if side == 'n' else b[3]
                line = [(x, ey) for x in range(b[0], b[2] + 1)]
            run = []
            for p in line + [None]:
                q = (p[0] + dx, p[1] + dy) if p else None
                if p and p in self.cwalk and x1 <= q[0] <= x2 and y1 <= q[1] <= y2:
                    run.append(q)
                elif run:
                    out.append(run)
                    run = []
        return out

    def inner(self, box):
        """the wing box less the frame on every side that does not touch the cut box"""
        x1, y1, x2, y2 = box
        b, f = self.cbox, self.frame
        return (x1 + (1 if x1 == b[2] + 1 else f), y1 + (1 if y1 == b[3] + 1 else f),
                x2 - (1 if x2 == b[0] - 1 else f), y2 - (1 if y2 == b[1] - 1 else f))

    def generate(self):
        for w in self.spec['wings']:
            self.wing(w)
        self.frame_and_closure()
        self.force_beside_cut()
        for w in self.spec['wings']:
            self.walls(w)
        self.pools()
        self.patches()

    def wing(self, w):
        box = w['box']
        if any(self.in_cut_box(x, y) for x in (box[0], box[2]) for y in (box[1], box[3])) or \
                (box[0] <= self.cbox[2] and box[2] >= self.cbox[0] and box[1] <= self.cbox[3] and box[3] >= self.cbox[1]):
            raise WingsError('wing %s: its box %s overlaps the cut box %s' % (w['id'], box, self.cbox))
        runs = self.entries(box)
        if not runs:
            raise WingsError('wing %s: no walkable tile of the cut faces its box' % w['id'])
        rng = wing_rng(self.seed, w['id'])
        ix1, iy1, ix2, iy2 = self.inner(box)
        crypt = w.get('rooms') == 'crypt'
        shell = w.get('corridor', 2.0)
        core = w.get('core', 1.0)
        mask, cores, rooms = set(), set(), []
        nodes = []
        for run in runs:
            for p in run:
                mask.add(p)
            mid = run[len(run) // 2]
            nodes.append(mid)

        def inside(p, m=0):
            return ix1 + m <= p[0] <= ix2 - m and iy1 + m <= p[1] <= iy2 - m

        def stamp_path(a, b):
            for p in (straight(rng, a, b) if crypt else corridor(rng, a, b, w.get('wobble', 0.35))):
                for q in disc(p[0], p[1], shell):
                    if (inside(q) or self.near_run(q, runs)) and not self.in_cut_box(*q):
                        mask.add(q)
                for q in disc(p[0], p[1], core):
                    if (inside(q) or self.near_run(q, runs)) and not self.in_cut_box(*q):
                        cores.add(q)

        def eff_count():
            return sum(1 for p in mask if all((p[0] + dx, p[1] + dy) in mask or (p[0] + dx, p[1] + dy) in self.cwalk for dx, dy in D8W)) \
                if not crypt else sum(1 for r in rooms for _p in r['interior']) + len(cores)

        target = w['target']
        rmin, rmax = w.get('radius', [4, 8])
        tries = 0
        centres = []
        while eff_count() < target and tries < 400:
            tries += 1
            if crypt:
                rw, rh = rng.randint(*w.get('room_w', [7, 12])), rng.randint(*w.get('room_h', [6, 9]))
                cands = []
                for _k in range(40):
                    cx = rng.randint(ix1 + rw // 2 + 2, ix2 - rw // 2 - 2) if ix2 - ix1 > rw + 4 else None
                    cy = rng.randint(iy1 + rh // 2 + 2, iy2 - rh // 2 - 2) if iy2 - iy1 > rh + 4 else None
                    if cx is None or cy is None:
                        break
                    rect = (cx - rw // 2, cy - rh // 2, cx - rw // 2 + rw - 1, cy - rh // 2 + rh - 1)
                    if any(not (rect[2] + 4 < r['rect'][0] or rect[0] - 4 > r['rect'][2] or rect[3] + 4 < r['rect'][1]
                                or rect[1] - 4 > r['rect'][3]) for r in rooms):
                        continue
                    d = min(max(abs(cx - n[0]), abs(cy - n[1])) for n in nodes)
                    cands.append((d, cx, cy, rect))
                if not cands:
                    continue
                cands.sort()
                d, cx, cy, rect = cands[min(len(cands) - 1, rng.randint(0, 3))]
                near = min(nodes, key=lambda n: (max(abs(cx - n[0]), abs(cy - n[1])), n))
                stamp_path(near, (cx, cy))
                interior = [(x, y) for x in range(rect[0], rect[2] + 1) for y in range(rect[1], rect[3] + 1)]
                rooms.append(dict(rect=rect, interior=interior, centre=(cx, cy)))
                for p in interior:
                    mask.add(p)
                nodes.append((cx, cy))
            else:
                r = rng.uniform(rmin, rmax)
                cands = []
                for _k in range(40):
                    m = int(r * 1.25) + 1
                    if ix2 - ix1 <= 2 * m or iy2 - iy1 <= 2 * m:
                        break
                    cx, cy = rng.randint(ix1 + m, ix2 - m), rng.randint(iy1 + m, iy2 - m)
                    if any(max(abs(cx - a), abs(cy - b)) < (r + rb) * 0.8 for a, b, rb in centres):
                        continue
                    d = min(max(abs(cx - n[0]), abs(cy - n[1])) for n in nodes)
                    cands.append((d, cx, cy))
                if not cands:
                    continue
                cands.sort()
                d, cx, cy = cands[min(len(cands) - 1, rng.randint(0, 3))]
                near = min(nodes, key=lambda n: (max(abs(cx - n[0]), abs(cy - n[1])), n))
                stamp_path(near, (cx, cy))
                for q in blob(rng, cx, cy, r):
                    if inside(q):
                        mask.add(q)
                centres.append((cx, cy, r))
                nodes.append((cx, cy))
        # every entry run joined to the wing, and a few loops (a hunt is walked round, not to a dead end and back)
        for k in range(1, len(runs)):
            a = nodes[k]
            b = min(nodes[len(runs):] or nodes[:1], key=lambda n: (max(abs(a[0] - n[0]), abs(a[1] - n[1])), n))
            stamp_path(a, b)
        rest = nodes[len(runs):]
        for k in range(min(w.get('loops', 2), max(0, len(rest) - 2))):
            a = rest[rng.randrange(len(rest))]
            far = sorted((n for n in rest if n != a), key=lambda n: (max(abs(a[0] - n[0]), abs(a[1] - n[1])), n))
            if len(far) >= 2:
                stamp_path(a, far[1])
        if not crypt:  # smooth: fill pinholes, drop spurs
            for _k in range(2):
                add = {(x + dx, y + dy) for (x, y) in mask for dx, dy in D8W
                       if inside((x + dx, y + dy)) and (x + dx, y + dy) not in mask
                       and sum((x + dx + ex, y + dy + ey) in mask for ex, ey in D8W) >= 6}
                mask |= add
                drop = {p for p in mask if inside(p, 0) and not self.near_run(p, runs)
                        and sum((p[0] + ex, p[1] + ey) in mask for ex, ey in D8W) <= 2}
                mask -= drop
        for p in mask:
            self.cls[p] = 'F'
        for r in rooms:
            for p in r['interior']:
                self.cls[p] = 'R'
        w['_runs'] = runs
        w['_cores'] = cores
        self.rooms.extend((w['id'], r) for r in rooms)
        w['_mask'] = mask

    def near_run(self, q, runs):
        """the corridor may leave the inner box only next to the cut (the frame band it crosses to reach an entry)"""
        return any(max(abs(q[0] - p[0]), abs(q[1] - p[1])) <= 3 for run in runs for p in run)

    def frame_and_closure(self):
        """the default class (rock or sea) on every empty place within the frame of a wing's floor or of a walkable
        tile of the cut (an open edge of the cut that no wing takes, a void inside the cut's box that the wings now
        bring into sight): the player sees no void. A place that holds a cut tile is never touched"""
        f = self.frame
        seeds = sorted(set(self.cls) | self.cwalk)
        for (sx, sy) in seeds:
            for dx in range(-f, f + 1):
                for dy in range(-f, f + 1):
                    q = (sx + dx, sy + dy)
                    if q not in self.cls and q not in self.ccls:
                        self.cls[q] = self.default
        for _k in range(3):  # a void place between two frames shows as a black hole: fill it
            holes = sorted({(x + dx, y + dy) for (x, y) in self.cls for dx, dy in D8W[::2]
                            if (x + dx, y + dy) not in self.cls and (x + dx, y + dy) not in self.ccls
                            and sum((x + dx + ex, y + dy + ey) in self.cls or (x + dx + ex, y + dy + ey) in self.ccls
                                    for ex, ey in D8W[::2]) >= 3})
            for q in holes:
                self.cls[q] = self.default

    def force_beside_cut(self):
        """a new tile beside a cut tile never needs a border piece laid on the cut's tile"""
        for (x, y) in sorted(self.cls):
            k = self.cls[(x, y)]
            for dx, dy in D8W:
                n = self.ccls.get((x + dx, y + dy))
                if n is None:
                    continue
                if self.over(k, n):
                    self.cls[(x, y)] = 'F' if n in CLS_LAND else 'L'
                    break

    def walls(self, w):
        """crypt rooms: the ring round each room is wall, but where a corridor's core crosses it (the doorway)"""
        cores = w.get('_cores', set())
        for wid, r in self.rooms:
            if wid != w['id']:
                continue
            x1, y1, x2, y2 = r['rect']
            ring = [(x, y) for x in range(x1 - 1, x2 + 2) for y in (y1 - 1, y2 + 1)] + \
                   [(x, y) for y in range(y1, y2 + 1) for x in (x1 - 1, x2 + 1)]
            for p in ring:
                if self.cls.get(p) == 'R':
                    continue
                if p in cores and not ((p[0] in (x1 - 1, x2 + 1)) and (p[1] in (y1 - 1, y2 + 1))):
                    self.cls[p] = 'F'
                else:
                    self.cls[p] = 'W'

    def region(self, extra_block=()):
        """effective walkable places (new and cut) joined to the arrival"""
        ar = tuple(self.plan['arrival'][:2])
        seen, todo = {ar}, [ar]
        block = set(extra_block)
        while todo:
            x, y = todo.pop()
            for dx, dy in D8W:
                q = (x + dx, y + dy)
                if q in seen or q in block:
                    continue
                if q in self.cls:
                    ok = self.effective(*q)
                elif q in self.cwalk:
                    ok = True
                else:
                    ok = False
                if ok:
                    seen.add(q)
                    todo.append(q)
        return seen

    def pools(self):
        """pools of liquid inside wide floor (spec liquid.pools): never where they would cut a way"""
        lq = self.spec.get('liquid', {})
        pp = lq.get('pools')
        if not pp:
            return
        for w in self.spec['wings']:
            rng = wing_rng(self.seed, w['id'], 'pools')
            mask = [p for p in sorted(w['_mask']) if self.cls.get(p) == 'F']
            want = int(len(mask) * pp['share'])
            got = 0
            tries = 0
            while got < want and tries < 200 and mask:
                tries += 1
                cx, cy = mask[rng.randrange(len(mask))]
                r = rng.uniform(*pp['radius'])
                spot = disc(cx, cy, r)
                room = disc(cx, cy, r + 3)
                if not all(self.cls.get(q) == 'F' for q in room):
                    continue
                before = len(self.region())
                old = {q: self.cls[q] for q in spot}
                for q in spot:
                    self.cls[q] = 'L'
                after = self.region()
                lost = before - len(after)
                ring = {(q[0] + dx, q[1] + dy) for q in spot for dx, dy in D8W} - set(spot)
                if lost > len(spot) + len(ring) or not all(q in after for q in ring if self.effective(*q)):
                    for q, k in old.items():
                        self.cls[q] = k
                    continue
                got += len(spot)

    def patches(self):
        for pi, pt in enumerate(self.spec.get('patches', [])):
            for w in self.spec['wings']:
                rng = wing_rng(self.seed, w['id'], 'patch', pi)
                mask = [p for p in sorted(w['_mask']) if self.cls.get(p) == 'F']
                want = int(len(mask) * pt['share'])
                got, tries = 0, 0
                while got < want and tries < 400 and mask:
                    tries += 1
                    cx, cy = mask[rng.randrange(len(mask))]
                    for q in blob(rng, cx, cy, rng.uniform(*pt['radius'])):
                        if self.cls.get(q) == 'F' and all(self.ccls.get((q[0] + dx, q[1] + dy)) is None for dx, dy in D8W):
                            self.cls[q] = 'P%d' % pi if pi else 'P'
                            got += 1

    # ---- tiles
    def tiles(self):
        spec = self.spec
        seed = self.seed
        z = self.z
        wall_ids = spec.get('walls')
        out = {}
        decor = self.decorate()
        pts = spec.get('patches', [])
        for (x, y), k in sorted(self.cls.items()):
            items = []
            kind = k[0]
            if kind == 'F':
                g = pick(spec['floor'], seed, x, y, 'floor')
            elif kind == 'P':
                pt = pts[int(k[1:]) if len(k) > 1 else 0]
                g = pick(pt['ground'], seed, x, y, 'patch')
            elif kind in ('R', 'W'):
                g = pick(spec['room_floor'], seed, x, y, 'room')
            elif kind == 'M':
                g = pick(spec['mass']['ground'], seed, x, y, 'mass')
            else:
                g = pick(spec['liquid']['ground'], seed, x, y, 'liquid')
            if kind in CLS_LAND:
                # a patch over the floor lays its pieces on the floor round it; a patch under the floor takes the floor's
                for pi, pt in enumerate(pts):
                    key = 'P%d' % pi if pi else 'P'
                    if pt.get('over') and kind == 'F':
                        nb = self.nb(x, y, lambda n: n == key)
                    elif not pt.get('over') and k == key:
                        nb = self.nb(x, y, lambda n: n == 'F' or n == 'cutland')
                    else:
                        continue
                    items += [pt['border'][p] for p in MR.border_pieces(*nb)]
                if self.liq_on == 'land':
                    items += [spec['liquid']['border'][p] for p in MR.border_pieces(*self.nb(x, y, lambda n: n == 'L'))]
                if self.mass_on == 'land':
                    items += [spec['mass']['border'][p] for p in MR.border_pieces(*self.nb(x, y, lambda n: n == 'M'))]
            if kind == 'L' and self.liq_on == 'liquid':
                items += [spec['liquid']['border'][p] for p in MR.border_pieces(*self.nb(x, y, lambda n: n == 'cutland' or n[0] in 'FPR'))]
            if kind == 'W':
                def wl(px, py):
                    return self.cls.get((px, py)) == 'W'
                items.append(wall_ids[MR.wall_piece(wl(x, y - 1), wl(x + 1, y), wl(x, y + 1), wl(x - 1, y))])
            items += decor.get((x, y), [])
            out[(x, y, z)] = dict(ground=g, items=[(i, {}) for i in items], flags=0)
        return out

    def nb(self, x, y, test):
        """(n, e, s, w, ne, nw, se, sw) of `test` on the neighbours' classes (a cut land tile is 'cutland' or its class)"""
        def k(dx, dy):
            q = (x + dx, y + dy)
            if q in self.cls:
                c = self.cls[q]
                return test(c)
            c = self.ccls.get(q)
            if c is None:
                return False
            return test(c) if c != 'F' else (test('cutland') or test('F'))
        return (k(0, -1), k(1, 0), k(0, 1), k(-1, 0), k(1, -1), k(-1, -1), k(1, 1), k(-1, 1))

    def decorate(self):
        """{(x, y): [item ids]}: scatter on the floor, blocking pieces by the walls and in the open, lights; a blocking
        piece only where the walkable ring round it stays one piece (it never cuts a way) and 2 tiles from another"""
        spec = self.spec.get('decor', {})
        seed = self.seed
        eff = {p for p, k in self.cls.items() if self.effective(*p)}
        out = {}
        blocked = set()
        sizes = {int(i): int(s) for i, s in self.spec.get('sizes', {}).items()}
        clear = [tuple(c) for c in self.spec.get('clear', [])]

        def free_ring(p):
            ring = [((p[0] + dx, p[1] + dy) in eff or ((p[0] + dx, p[1] + dy) not in self.cls and (p[0] + dx, p[1] + dy) in self.cwalk))
                    and (p[0] + dx, p[1] + dy) not in blocked for dx, dy in D8W]
            if not any(ring):
                return False
            ups = sum(1 for k in range(8) if ring[k] and not ring[k - 1])
            return ups <= 1

        def fits(p, iid):
            if sizes.get(iid, 1) < 2:
                return True
            return all(self.cls.get((p[0] + dx, p[1] + dy), 'x')[0] in CLS_LAND for dx, dy in ((-1, 0), (0, -1), (-1, -1)))

        def near_block(p, r):
            return any((p[0] + dx, p[1] + dy) in blocked for dx in range(-r, r + 1) for dy in range(-r, r + 1))

        def chosen(rows, p, layer):
            total = sum(wt for _i, wt in rows)
            h = hpick(seed, p[0], p[1], layer, total)
            for i, wt in rows:
                if h < wt:
                    return i
                h -= wt
            return rows[-1][0]

        def kept_clear(p):
            return p in self.takeover or any(max(abs(p[0] - c[0]), abs(p[1] - c[1])) <= 2 for c in clear)

        order = sorted(eff)
        for slot in ('light', 'open', 'wall_side', 'room_side', 'floor', 'room_floor'):
            rows = spec.get(slot)
            if not rows:
                continue
            items, share = rows['items'], rows['share']
            block = slot in ('light', 'open', 'wall_side', 'room_side')
            gap = rows.get('gap', 2)
            for p in order:
                if p in out or p in blocked or kept_clear(p):
                    continue
                room = self.cls[p] == 'R'
                if slot in ('room_side', 'room_floor') and not room:
                    continue
                if slot in ('floor', 'wall_side', 'open', 'light') and room and ('room_floor' in spec or 'room_side' in spec):
                    if slot in ('floor', 'wall_side'):
                        continue
                side = any((p[0] + dx, p[1] + dy) not in eff and (p[0] + dx, p[1] + dy) not in self.cwalk
                           for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)))
                if slot in ('wall_side', 'room_side') and not side:
                    continue
                if slot in ('open', 'light') and any((p[0] + dx, p[1] + dy) not in eff for dx, dy in D8W):
                    continue
                if hpick(seed, p[0], p[1], slot, 10000) >= share * 10000:
                    continue
                iid = chosen(items, p, slot + 'id')
                if not fits(p, iid):
                    continue
                if block:
                    if near_block(p, gap) or not free_ring(p):
                        continue
                    blocked.add(p)
                out[p] = [iid]
        self._decor_blocked = blocked
        return out


def wings_plan(plan, spec, spec_name, cut, overlay, wings):
    """the hunt plan with its new box, regenerated spawns (the mix at `per100` over the walkable tiles joined to the
    arrival), stats and overlay block"""
    tiles = merged(cut, overlay)
    walk = walkable_set(spec, tiles)
    z = plan['origin']['z']
    ar = tuple(plan['arrival'])
    if ar not in walk:
        raise WingsError('the arrival %s is not walkable' % (ar,))
    region = AI.joined(walk, ar)
    clear = [tuple(c) for c in spec.get('clear', [])]
    pool = {p for p in region if not any(max(abs(p[0] - c[0]), abs(p[1] - c[1])) <= 2 for c in clear)}
    pts = AI.spawn_points(pool, ar, spec['per100'] * len(region) / float(max(1, len(pool))), spec.get('pack', 3))
    parts = AI.share_out(pts, spec['mix'])
    spawns = []
    for i, mx in enumerate(spec['mix']):
        ps = parts[i]
        if not ps:
            continue
        spawns.append(dict(monster=mx['monster'], count=sum(1 + len(p[2]) for p in ps), pack=spec.get('pack', 3),
                           respawn=mx['respawn'], zone='imported', points=[[p[0], p[1], [list(d) for d in p[2]]] for p in ps]))
    xs = [p[0] for p in tiles]
    ys = [p[1] for p in tiles]
    new = copy.deepcopy(plan)
    new['size'] = [max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]
    new['origin'] = dict(plan['origin'], x=min(xs), y=min(ys))
    new['spawns'] = spawns
    cut_walk = AI.joined(walkable_set(spec, cut), ar)
    mons = sum(s['count'] for s in spawns)
    new['stats'] = dict(tiles=len(tiles), walkable=len(region), monsters=mons, spawn_points=len(pts),
                        per100=round(100.0 * mons / max(1, len(region)), 2))
    per = []
    for w in spec['wings']:
        x1, y1, x2, y2 = w['box']
        per.append(dict(id=w['id'], box=w['box'], walkable=sum(1 for p in region if x1 <= p[0] <= x2 and y1 <= p[1] <= y2),
                        rooms=sum(1 for wid, _r in wings.rooms if wid == w['id'])))
    new['overlay'] = dict(chunk=spec['chunk'], spec=spec_name, tiles=len(overlay), cut_walkable=len(cut_walk), wings=per)
    return new


def build_wings(spec_path, plans=AI.PLANS, chunks=CHUNKS, check=False, log=print):
    """returns (ok, plan, overlay tiles) of a .wings spec (see the block comment above)"""
    spec = json.load(open(spec_path, encoding='utf-8'))
    hspec = os.path.join(os.path.dirname(os.path.abspath(spec_path)), spec['hunt'] + '.spec')
    if os.path.isfile(hspec):  # the mix, density and pack of the hunt's extract spec, unless the wings spec names its own
        for k, v in json.load(open(hspec, encoding='utf-8')).items():
            if k in ('mix', 'per100', 'pack'):
                spec.setdefault(k, v)
    spec.setdefault('pack', 3)
    plan_path = os.path.join(plans, spec['hunt'] + '.json')
    plan = json.load(open(plan_path, encoding='utf-8'))
    base = copy.deepcopy(plan)
    base.pop('overlay', None)
    cut = read_tiles(os.path.join(chunks, plan['chunk']))
    w = Wings(spec, base, cut)
    w.generate()
    overlay = w.tiles()
    new = wings_plan(base, spec, os.path.basename(spec_path), cut, overlay, w)
    import area_plan_compile as PC
    data = PC.otbm_bytes(plan['name'], plan['id'], 'our wings beside the imported cut', overlay,
                         plan['id'] + '-spawn.xml', plan['id'] + '-house.xml')
    chunk = os.path.join(chunks, spec['chunk'])
    log('%s: %d overlay tiles; walkable %d -> %d (%s); %d monsters on %d points (%.2f per 100); box %s at %d,%d,%d'
        % (spec['hunt'], len(overlay), new['overlay']['cut_walkable'], new['stats']['walkable'],
           ', '.join('%s +%d' % (x['id'], x['walkable']) for x in new['overlay']['wings']), new['stats']['monsters'],
           new['stats']['spawn_points'], new['stats']['per100'], new['size'], new['origin']['x'], new['origin']['y'], new['origin']['z']))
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


def show_wings(plan_path, spec, log=print):
    """the hunt with its wings in characters: . walkable, , walkable with an item, ~ liquid, # blocking, A arrival,
    T exit portal, s spawn point, P protection zone"""
    plan = json.load(open(plan_path, encoding='utf-8'))
    import area_plan_compile as PC
    _h, tiles, _p = PC.read_otbm_full(AI.merged_chunk(plan, plan_path))
    walk = walkable_set(spec, tiles)
    liquid = {g for g, _w in spec.get('liquid', {}).get('ground', [])} | set(spec['cut']['liquid'])
    spawn = {(p[0], p[1]) for s in plan['spawns'] for p in s['points']}
    o, (w, h) = plan['origin'], plan['size']
    for y in range(o['y'], o['y'] + h):
        row = ''
        for x in range(o['x'], o['x'] + w):
            p = (x, y, o['z'])
            t = tiles.get(p)
            ids = [i for i, _a in t['items']] if t else []
            if t is None:
                row += ' '
            elif list(p) == plan['arrival']:
                row += 'A'
            elif AI.PORTAL_ID in ids:
                row += 'T'
            elif (x, y) in spawn:
                row += 's'
            elif p in walk:
                row += 'P' if t['flags'] & AI.TF_PZ else (',' if ids else '.')
            elif t['ground'] in liquid:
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
        spec = json.load(open(args[0], encoding='utf-8'))
        if cmd == 'show':
            if 'hunt' in spec:
                show_wings(os.path.join(kw.get('plans', AI.PLANS), spec['hunt'] + '.json'), spec)
            else:
                show(os.path.join(kw.get('plans', ROOMS), spec['room'] + '.json'), spec)
            return 0
        if 'hunt' in spec:  # the wings of a hunt
            ok, _new, _ov = build_wings(args[0], check=check, **kw)
            return 0 if ok else 1
        ok, _new, _ov = build(args[0], check=check, **kw)
        return 0 if ok else 1
    except (ArenaError, AI.ImportError_, OSError, ValueError, KeyError) as e:
        print('refused: %s' % e)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
