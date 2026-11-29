#!/usr/bin/env python3
"""Imported hunt areas: free community maps cut into hunts of our world (docs/MAP_GUIDE.md "Imported hunts").

An imported area is a plan of server/tools/areaplan/plans/ with schema "chaos-area-import/1" instead of the generator's
plan: its tiles are not generated, they are a cut of a community map, kept in git as a small chunk
(server/tools/areaplan/imports/<id>.otbm.xz, the planner's own OTBM format) with the spawns decided at extraction.
install_content_areas.py places it like every other plan (origin, teleport slot by level band, spawns, places file).

usage: python3 -I server/tools/area_import.py extract SPEC.json SOURCE.otbm ASSETS_DIR [--out-plans DIR] [--out-chunks DIR] [--dry-run]
       python3 -I server/tools/area_import.py compile PLAN.json OUT_DIR       (what the installer and CI run)
       python3 -I server/tools/area_import.py validate PLAN.json
       python3 -I server/tools/area_import.py preview PLAN.json ASSETS_DIR OUT.png [--scale N]

extract  developer step, needs the source map (never in git), numpy, scipy and the items of the installed server in
         ASSETS_DIR (items.otb, items.xml, Tibia.dat, optional Tibia.spr for preview). The spec
         (server/tools/areaplan/imports/<id>.spec) holds: id, name, biome, level, source rectangle on one floor
         (the walkable cave plus a 10 tile frame of the map's own rock or sea), the arrival tile, the origin on our map and
         the monster mix. It writes the plan and the chunk. Deterministic: the same inputs, the same bytes.
         What the cut does to the tiles:
           - only ground, border, wall and decoration items of known ids stay (groups none and ground). Unknown ids,
             containers, doors, keys, signs, fields, fluids, teleports and every action or unique id go;
           - floor changes (stairs, holes, ladders) go: a stair that was the ground becomes the commonest walkable ground
             around it, so the cut area has no way down that leads nowhere;
           - protection zone, house and other tile flags go; the tile keeps its place with an offset (dx, dy) and floor z.
         Spawns: farthest-point spawn points over the walkable tiles joined to the arrival, outside 10 tiles of it,
         packs of 3 (one point = one pack), density `per100` monsters per 100 walkable tiles (docs/MAP_GUIDE.md
         "Hunting areas"), the mix shared out to the points by region (a monster holds a region, as in the planned hunts).
         Rooms (O790): a spec with "kind": "room" cuts a portal room, temple wing, depot or plaza instead of a hunt
         (the default "kind" is "hunt"; a hunt plan carries no kind field, so the committed hunts keep their bytes):
           - no spawns, no exit portal, no camp and no monster mix; the whole rectangle stays (no trim to the walkable
             set joined to the arrival: a room may be reached by its own teleports);
           - the protection zone and no-logout flags of each source tile stay (every other flag goes);
           - a teleport item (otb group 7) with a destination stays. A destination inside the rectangle on the cut
             floor moves with the cut (it must land on a tile of the cut); a destination outside is rewritten through
             the spec's "teleports" table ([{"from": [x, y, z] source, "to": [x, y, z] our map}]); an unmapped one
             stops the extract with the list of every unmapped destination. Each teleport is reported in the plan's
             "teleports" list (at, src, to, how inside / mapped) and on the log;
           - a cut that holds a house tile is refused (with the house tiles named).
         O791 (both kinds): a teleport is an item of otb group 7 or of items.xml type "teleport" (the magic forcefield
         1387 is the second); a hunt drops every teleport, a room keeps only the ones it rewrites. A pickupable item
         (otb flag 32: a weapon on a showcase table, a ring, a rune) goes too, so nothing on the cut can be carried off.
         A room spec may also have:
           - a "teleports" row with "to": null: the teleports of that source destination are taken off (logged, counted
             in the plan's stats as teleports_removed);
           - "pz": [[x1, y1, x2, y2], ...] source rectangles: the protection zone is exactly these tiles and every source
             flag goes (a boss lair keeps a safe ledge, not the whole room of the source);
           - "boss": {"monster", "at": [x, y] source, "respawn"}: the room's one map spawn (a boss lair, bosslair_config.lua),
             on a walkable tile outside the protection zone. The plan gets "boss": {"monster", "at": [x, y, z] ours, "respawn"}.
compile  writes OUT_DIR/<id>.otbm, <id>.json (the manifest install_content_areas.py reads) and <id>-spawn.xml.
         A room's spawn file holds only its boss (empty without one) and its manifest has no exit and its teleports.
         A room plan with an "overlay" block (O791, area_import_arena.py) compiles to the cut with our own tiles of the
         overlay chunk laid over it; a room spec with "arena": "<file>" runs that build after its extract.
         Rooms are placed by install_import_rooms.py (install_all.py step importrooms) from server/tools/areaplan/import_rooms/.
Python 3 standard library for compile and validate.
"""
import json, lzma, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SCHEMA = 'chaos-area-import/1'
CHUNKS = os.path.join(HERE, 'areaplan', 'imports')
PLANS = os.path.join(HERE, 'areaplan', 'plans')
FRAME = 10          # tiles of the source map kept around the walkable area (the client sees 9 x 7 tiles beyond a player)
KEEP_GROUPS = (0, 1)
SPAWN_GAP = 5       # spawn points at least this far apart (Chebyshev), as gen_spawn_density.py
SAFE = 10           # no spawn this close to the arrival
PORTAL_ID = 1387    # the magic forcefield, hunt_teleports_config.lua items.portal
EXIT_AID = 47951    # areagen_config.lua aid.exit
TELE_GROUP = 7      # otb group of a teleport (tools/map/itemdb.py)
TF_PZ, TF_NOLOGOUT = 1, 8   # tile flags a room keeps (tools/map/otbm.py)
FLAG_PICKUP = 1 << 5        # otb item flag: pickupable (O791: such an item never stays on a cut)
ROOM_FLAGS = TF_PZ | TF_NOLOGOUT
KINDS = ('hunt', 'room')
FLOORNAME =re.compile(r'\b(hole|ramp|stairs?|staircase|ladder|trapdoor|pitfall|grate|rope spot)\b', re.I)


class ImportError_(Exception):
    pass


def is_import(plan):
    return isinstance(plan, dict) and plan.get('schema') == SCHEMA


def kind_of(plan):
    """'hunt' (the default: a plan without the field) or 'room' (O790)"""
    return plan.get('kind', 'hunt')


def chunk_path(plan, plan_path, name=None):
    return os.path.join(os.path.dirname(os.path.abspath(plan_path)), '..', 'imports', name or plan['chunk'])


def merged_chunk(plan, plan_path):
    """the area's OTBM bytes: the cut's chunk, or (a room's arena or a hunt's wings: an "overlay" block, area_import_arena.py)
    the cut with the overlay's tiles laid over it, a tile of the overlay replacing the cut's tile on the same place"""
    data = read_chunk(chunk_path(plan, plan_path))
    ov = plan.get('overlay')
    if not ov:
        return data
    import area_plan_compile as PC
    _h, tiles, problems = PC.read_otbm_full(data)
    _h2, over, problems2 = PC.read_otbm_full(read_chunk(chunk_path(plan, plan_path, ov['chunk'])))
    if problems or problems2:
        raise ImportError_('%s: a chunk is not a planner OTBM: %s' % (plan['id'], (problems + problems2)[0]))
    tiles.update(over)
    o = plan['origin']
    what = 'our arena' if kind_of(plan) == 'room' else 'our wings'
    return PC.otbm_bytes(plan['name'], plan['id'], 'imported cut at %d,%d,%d with %s' % (o['x'], o['y'], o['z'], what), tiles,
                         plan['id'] + '-spawn.xml', plan['id'] + '-house.xml')


# ------------------------------------------------------------------------------------------------ validate / compile
def validate(plan, plan_path=None):
    """list of error strings"""
    errs = []
    kind = kind_of(plan)
    if kind not in KINDS:
        return ['kind must be one of %s, not %r' % (', '.join(KINDS), kind)]
    need = ('id', 'name', 'biome', 'size', 'floors', 'origin', 'arrival', 'chunk', 'source')
    need += ('level', 'spawns') if kind == 'hunt' else ('teleports',)
    for k in need:
        if k not in plan:
            errs.append('missing %s' % k)
    if errs:
        return errs
    if kind == 'room':
        return validate_room(plan, plan_path)
    o, sz = plan['origin'], plan['size']
    lv = plan['level']
    if not (isinstance(lv, list) and len(lv) == 2 and 1 <= lv[0] <= lv[1] <= 2500):
        errs.append('level must be [lo, hi] inside 1-2500')
    ar = plan['arrival']
    if not (o['x'] <= ar[0] < o['x'] + sz[0] and o['y'] <= ar[1] < o['y'] + sz[1] and ar[2] == o['z']):
        errs.append('the arrival is outside the box')
    for s in plan['spawns']:
        for p in s.get('points', []):
            if not (o['x'] <= p[0] < o['x'] + sz[0] and o['y'] <= p[1] < o['y'] + sz[1]):
                errs.append('%s: a spawn point is outside the box' % s.get('monster'))
                break
        if s.get('count') != len(s.get('points', [])) * s.get('pack', 1) and s.get('count') != sum(1 + len(p[2]) for p in s.get('points', [])):
            errs.append('%s: count is not the monsters of its points' % s.get('monster'))
    ov = plan.get('overlay')
    if ov is not None and not (isinstance(ov, dict) and isinstance(ov.get('chunk'), str) and ov['chunk'].endswith('.otbm.xz')
                               and ov['chunk'] != plan['chunk']):
        errs.append('the overlay names no chunk of its own (<id>_wings.otbm.xz)')
        ov = None
    if plan_path:
        cp = chunk_path(plan, plan_path)
        if not os.path.isfile(cp):
            errs.append('chunk %s is missing' % plan['chunk'])
        if ov and not os.path.isfile(chunk_path(plan, plan_path, ov['chunk'])):
            errs.append('overlay chunk %s is missing' % ov['chunk'])
    return errs


def in_box(plan, p):
    o, sz = plan['origin'], plan['size']
    return o['x'] <= p[0] < o['x'] + sz[0] and o['y'] <= p[1] < o['y'] + sz[1] and p[2] == o['z']


def validate_room(plan, plan_path=None):
    """the room checks (O790): no spawns, no exit, the arrival and every teleport tile in the box, every destination
    named, an inside one in the box"""
    errs = []
    if plan.get('spawns'):
        errs.append('a room has no spawns')
    if plan.get('exit'):
        errs.append('a room has no exit portal')
    if not (isinstance(plan['arrival'], list) and len(plan['arrival']) == 3 and in_box(plan, plan['arrival'])):
        errs.append('the arrival is outside the box')
    for t in plan['teleports']:
        at, to = t.get('at'), t.get('to')
        if not (isinstance(at, list) and len(at) == 3 and in_box(plan, at)):
            errs.append('a teleport at %s is outside the box' % (at,))
        if not (isinstance(to, list) and len(to) == 3 and all(isinstance(v, int) and v >= 0 for v in to)):
            errs.append('the teleport at %s has no destination' % (at,))
        elif t.get('how') not in ('inside', 'mapped'):
            errs.append('the teleport at %s: how must be inside or mapped' % (at,))
        elif t['how'] == 'inside' and not in_box(plan, to):
            errs.append('the teleport at %s leads outside the box but is named inside' % (at,))
    b = plan.get('boss')
    if b is not None:
        if not (isinstance(b, dict) and isinstance(b.get('monster'), str) and b['monster']):
            errs.append('the boss has no monster')
        elif not (isinstance(b.get('at'), list) and len(b['at']) == 3 and in_box(plan, b['at'])):
            errs.append('the boss %s stands outside the box' % b['monster'])
        elif not (isinstance(b.get('respawn'), int) and b['respawn'] >= 60):
            errs.append('the boss %s has no respawn time (60 s or more)' % b['monster'])
        elif list(b['at']) == list(plan['arrival']):
            errs.append('the boss %s stands on the arrival' % b['monster'])
    ov = plan.get('overlay')
    if ov is not None and not (isinstance(ov, dict) and isinstance(ov.get('chunk'), str) and ov['chunk'].endswith('.otbm.xz')
                               and ov['chunk'] != plan['chunk']):
        errs.append('the overlay names no chunk of its own (<id>_arena.otbm.xz)')
        ov = None
    if plan_path:
        cp = chunk_path(plan, plan_path)
        if not os.path.isfile(cp):
            errs.append('chunk %s is missing' % plan['chunk'])
        if ov and not os.path.isfile(chunk_path(plan, plan_path, ov['chunk'])):
            errs.append('overlay chunk %s is missing' % ov['chunk'])
    return errs


def read_chunk(path):
    with lzma.open(path, 'rb') as f:
        return f.read()


def spawn_xml(plan):
    lines = ['<?xml version="1.0"?>', '<spawns>']
    z = plan['origin']['z']
    b = plan.get('boss')
    if b:  # a room's boss (O791): its one spawn
        lines.append('\t<spawn centerx="%d" centery="%d" centerz="%d" radius="1">' % tuple(b['at']))
        lines.append('\t\t<monster name="%s" x="0" y="0" z="%d" spawntime="%d" />' % (b['monster'], b['at'][2], b['respawn']))
        lines.append('\t</spawn>')
    for s in plan['spawns']:
        for p in s['points']:
            lines.append('\t<spawn centerx="%d" centery="%d" centerz="%d" radius="1">' % (p[0], p[1], z))
            for dx, dy in [(0, 0)] + [tuple(d) for d in p[2]]:
                lines.append('\t\t<monster name="%s" x="%d" y="%d" z="%d" spawntime="%d" />' % (s['monster'], dx, dy, z, s['respawn']))
            lines.append('\t</spawn>')
    lines.append('</spawns>')
    return '\n'.join(lines) + '\n'


def compile_plan(plan_path, out_dir):
    plan = json.load(open(plan_path, encoding='utf-8'))
    errs = validate(plan, plan_path)
    if errs:
        raise ImportError_('%s: %s' % (plan.get('id'), '; '.join(errs)))
    os.makedirs(out_dir, exist_ok=True)
    pid = plan['id']
    data = merged_chunk(plan, plan_path)
    with open(os.path.join(out_dir, pid + '.otbm'), 'wb') as f:
        f.write(data)
    with open(os.path.join(out_dir, pid + '-spawn.xml'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(spawn_xml(plan))
    o = plan['origin']
    if kind_of(plan) == 'room':
        man = dict(id=pid, name=plan['name'], biome=plan['biome'], schema=SCHEMA, kind='room', floors=1, size=plan['size'],
                   origin=[o['x'], o['y'], o['z']], arrival=plan['arrival'],
                   boss=dict(monster=plan['boss']['monster'], at=plan['boss']['at'], spawntime=plan['boss']['respawn']) if plan.get('boss') else None,
                   chests=[], stubs=[],
                   teleports=[dict(at=t['at'], to=t['to']) for t in plan['teleports']], npcs=[], links=[], exit=None,
                   dark=False, spawns=1 if plan.get('boss') else 0, frame=None, qa=[], plan_issues=[])
        with open(os.path.join(out_dir, pid + '.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(man, f, indent=1, sort_keys=True)
            f.write('\n')
        return man
    man = dict(id=pid, name=plan['name'], biome=plan['biome'], schema=SCHEMA, floors=1, size=plan['size'],
               origin=[o['x'], o['y'], o['z']], arrival=plan['arrival'], boss=None, chests=[], stubs=[],
               teleports=[], npcs=[], links=[], exit=dict(plan['exit'], to=None), dark=False, spawns=sum(len(s['points']) for s in plan['spawns']),
               frame=None, qa=[], plan_issues=[])
    with open(os.path.join(out_dir, pid + '.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(man, f, indent=1, sort_keys=True)
        f.write('\n')
    return man


# ------------------------------------------------------------------------------------------------ extract
def _tables(assets):
    root = os.path.join(HERE, '..', '..', 'tools', 'map')
    sys.path.insert(0, root)
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'client', 'tools', 'sprites'))
    import itemdb, analyze
    dat = os.path.join(assets, 'Tibia.dat')
    db = itemdb.ItemDB(os.path.join(assets, 'items.otb'), os.path.join(assets, 'items.xml'), dat if os.path.isfile(dat) else None)
    db.xml_teleports = xml_teleports(os.path.join(assets, 'items.xml'))
    return db, analyze.ItemTables(db), analyze, itemdb


def xml_teleports(path):
    """the item ids of type "teleport" in items.xml (the engine takes a teleport from there; the otb group is not always
    7: the magic forcefield 1387 is group 0); a self-closing item before one is not one (O791). The shared reader
    items_xml.py (O793) does the reading for every map tool"""
    import items_xml
    return items_xml.teleport_ids(path)


def teleport_ids(db):
    """the teleport item ids of the item tables: otb group 7 and items.xml type teleport (O791)"""
    import numpy as np
    ids = {int(s) for s in np.flatnonzero(np.asarray(db.group) == TELE_GROUP) if db.known[int(s)]}
    return ids | set(getattr(db, 'xml_teleports', ()) or ())


def pickupable(db, sid):
    flags = getattr(db, 'flags', None)
    return flags is not None and bool(int(flags[sid]) & FLAG_PICKUP)


def convert(m, spec, db, it, analyze, itemdb, room=None):
    """{(x, y, z): {'ground', 'items': [(id, {})], 'flags': 0}} of the cut, on our map, and the walkable set.
    room (O790): {'flags': {(x, y): source tile flags}, 'tele': {(x, y): [(item id, our destination)]}}: the room
    keeps the ROOM_FLAGS of each tile and its teleports with their rewritten destinations; with 'pz' (O791, a set of
    source (x, y)) the protection zone is exactly those tiles and no source flag stays. Teleports and pickupable items
    never stay as plain items (O791)"""
    x0, y0, x1, y1 = spec['rect']
    z = spec['z']
    ox, oy, oz = spec['origin']['x'], spec['origin']['y'], spec['origin']['z']
    C = itemdb.C
    src = {}
    for i in m.rect(x0, y0, x1, y1, z):
        x, y = int(m.tiles['x'][i]), int(m.tiles['y'][i])
        src[(x, y)] = [int(v) for v in m.stack(i)]
    blocked_ground = {}

    def way(sid):
        return db.cls[sid] == C['floorchg'] or FLOORNAME.search(db.name[sid] or '') is not None

    tele_ids = teleport_ids(db)

    def keep(sid):
        return (bool(db.known[sid]) and int(db.group[sid]) in KEEP_GROUPS and not way(sid) and db.cls[sid] != C['door']
                and sid not in tele_ids and not pickupable(db, sid))

    def is_walk_ground(g):
        return not it.block[g] and int(it.gcat[g]) not in (analyze.G['water'], analyze.G['lava'])

    tiles = {}
    for (x, y), st in src.items():
        g = next((s for s in st if db.known[s] and db.cls[s] == C['ground'] and not way(s)), None)
        rest = [s for s in st if s != g and keep(s) and db.cls[s] != C['ground']]
        tiles[(x, y)] = [g, rest]
    # a ground lost with a floor change (a stair is the ground): the commonest walkable ground around it
    for (x, y), (g, rest) in sorted(tiles.items()):
        if g is None and src[(x, y)]:
            around = {}
            for wide in (1, 2):
                for dx in range(-wide, wide + 1):
                    for dy in range(-wide, wide + 1):
                        t = tiles.get((x + dx, y + dy))
                        if t and t[0] is not None and is_walk_ground(t[0]):
                            around[t[0]] = around.get(t[0], 0) + 1
                if around:
                    break
            if around:
                tiles[(x, y)][0] = sorted(around.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    out = {}
    for (x, y), (g, rest) in tiles.items():
        if g is None:
            continue
        items = [(s, {}) for s in rest]
        flags = 0
        if room is not None and room.get('pz') is not None:
            flags = TF_PZ if (x, y) in room['pz'] else 0
            items += [(s, {'tele': d}) for s, d in room['tele'].get((x, y), [])]
        elif room is not None:
            flags = room['flags'].get((x, y), 0) & ROOM_FLAGS
            items += [(s, {'tele': d}) for s, d in room['tele'].get((x, y), [])]
        out[(x - x0 + ox, y - y0 + oy, oz)] = dict(ground=g, items=items, flags=flags)
    walk = set()
    for p, t in out.items():
        if not is_walk_ground(t['ground']):
            continue
        if any(it.block[s] or it.is_wall[s] for s, _a in t['items']):
            continue
        walk.add(p)
    return out, walk


def joined(walk, start):
    seen, todo = {start}, [start]
    while todo:
        x, y, z = todo.pop()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (x + dx, y + dy, z)
                if q in walk and q not in seen:
                    seen.add(q)
                    todo.append(q)
    return seen


def central_tile(walk, free=None):
    """the tile nearest the middle of the largest walkable set whose 3 x 3 square is walkable too (and, with `free`, a
    tile with nothing on it)"""
    left, best = set(walk), set()
    while left:
        comp = joined(left, min(left))
        left -= comp
        if len(comp) > len(best):
            best = comp
    cx = sum(p[0] for p in best) / float(len(best))
    cy = sum(p[1] for p in best) / float(len(best))
    ok = [p for p in best if (free is None or p in free) and all((p[0] + dx, p[1] + dy, p[2]) in best for dx in (-1, 0, 1) for dy in (-1, 0, 1))]
    return min(ok or sorted(best), key=lambda p: ((p[0] - cx) ** 2 + (p[1] - cy) ** 2, p))


def spawn_points(region, arrival, per100, pack=3):
    """farthest-point spawn points: [(x, y, [(dx, dy), ...])] covering per100 monsters per 100 walkable tiles"""
    import numpy as np
    pts = sorted(p for p in region if max(abs(p[0] - arrival[0]), abs(p[1] - arrival[1])) > SAFE)
    want = int(round(len(region) * per100 / 100.0 / pack))
    arr = np.array([(p[0], p[1]) for p in pts], np.int64)
    dist = np.full(len(pts), 10 ** 9, np.int64)
    chosen = []
    # a point with at least two free neighbours for the pack, the far side of the area first by x then y on ties
    nb = set(region)
    ok = [k for k, p in enumerate(pts) if sum((p[0] + dx, p[1] + dy, p[2]) in nb for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1))) >= 2]
    if not ok:
        return []
    first = ok[0]
    cur = first
    while len(chosen) < want:
        chosen.append(cur)
        d = np.maximum(np.abs(arr[:, 0] - arr[cur, 0]), np.abs(arr[:, 1] - arr[cur, 1]))
        dist = np.minimum(dist, d)
        cand = [k for k in ok if dist[k] >= SPAWN_GAP]
        if not cand:
            break
        cur = max(cand, key=lambda k: (int(dist[k]), -pts[k][0], -pts[k][1]))
    out = []
    for k in chosen:
        p = pts[k]
        offs = []
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            if len(offs) >= pack - 1:
                break
            if (p[0] + dx, p[1] + dy, p[2]) in nb:
                offs.append((dx, dy))
        out.append((p[0], p[1], offs))
    return out


def share_out(points, mix):
    """regions: farthest-point centres, one per mix entry (heaviest first); each point goes to the nearest centre.
    A monster of the mix holds one region of the hunt. Returns {monster index: [points]}"""
    import numpy as np
    k = len(mix)
    if not points:
        return {i: [] for i in range(k)}
    xy = np.array([(p[0], p[1]) for p in points], np.int64)
    centres = [0]
    while len(centres) < min(k, len(points)):
        d = np.min([np.maximum(np.abs(xy[:, 0] - xy[c, 0]), np.abs(xy[:, 1] - xy[c, 1])) for c in centres], axis=0)
        centres.append(int(np.argmax(d)))
    out = {i: [] for i in range(k)}
    order = sorted(range(len(centres)), key=lambda i: (-xy[centres[i], 0] - xy[centres[i], 1], i))
    # the heaviest monster of the mix takes the centre that holds the most points
    held = {c: 0 for c in range(len(centres))}
    near = []
    for p in range(len(points)):
        c = min(range(len(centres)), key=lambda c: (max(abs(xy[p, 0] - xy[centres[c], 0]), abs(xy[p, 1] - xy[centres[c], 1])), c))
        near.append(c)
        held[c] += 1
    ranked = sorted(held, key=lambda c: (-held[c], c))
    heavy = sorted(range(k), key=lambda i: (-mix[i].get('weight', 1), i))
    owner = {c: heavy[r] for r, c in enumerate(ranked)}
    for p, c in zip(points, near):
        out[owner[c]].append(p)
    return out


def encode_chunk(spec, tiles):
    import area_plan_compile as PC
    o = spec['origin']
    data = PC.otbm_bytes(spec['name'], spec['id'], 'imported cut at %d,%d,%d' % (o['x'], o['y'], o['z']), tiles,
                         spec['id'] + '-spawn.xml', spec['id'] + '-house.xml')
    return data


def room_source(m, spec, db, otbm):
    """the room facts of the source cut (O790): ({(x, y): flags}, {(x, y): [(item id, source destination)]}, house
    tiles [(x, y, house id)]) of the rectangle on its floor"""
    import numpy as np
    x0, y0, x1, y1 = spec['rect']
    z = spec['z']
    flags, houses, idx = {}, [], {}
    for i in m.rect(x0, y0, x1, y1, z):
        i = int(i)
        x, y = int(m.tiles['x'][i]), int(m.tiles['y'][i])
        idx[i] = (x, y)
        flags[(x, y)] = int(m.tiles['flags'][i])
        if int(m.tiles['house'][i]):
            houses.append((x, y, int(m.tiles['house'][i])))
    tele_ids = sorted(teleport_ids(db))
    tele = {}
    for ti, iid, dest in (otbm.teleports(m, tele_ids) if tele_ids else []):
        if int(ti) in idx:
            tele.setdefault(idx[int(ti)], []).append((int(iid), tuple(int(v) for v in dest)))
    return flags, tele, sorted(houses)


def room_teleports(spec, tele, log=print):
    """rewrite every teleport destination of the room (O790): inside the rectangle on the cut floor it moves with the
    cut, outside it goes through spec['teleports'] (old -> new); returns ({(x, y): [(item id, our dest)]}, report) or
    raises ImportError_ naming every unmapped destination"""
    x0, y0, x1, y1 = spec['rect']
    z = spec['z']
    o = spec['origin']
    table = {}
    for row in spec.get('teleports', []):
        a, b = row.get('from'), row.get('to')
        if not (isinstance(a, list) and len(a) == 3 and (b is None or isinstance(b, list) and len(b) == 3)):
            raise ImportError_('%s: a teleports row needs "from" [x, y, z] and "to" [x, y, z] or null: %r' % (spec['id'], row))
        table[tuple(a)] = tuple(b) if b is not None else None
    out, report, missing, used = {}, [], [], set()
    removed = 0
    for (x, y) in sorted(tele):
        for iid, d in tele[(x, y)]:
            at = [x - x0 + o['x'], y - y0 + o['y'], o['z']]
            if x0 <= d[0] <= x1 and y0 <= d[1] <= y1 and d[2] == z:
                to, how = (d[0] - x0 + o['x'], d[1] - y0 + o['y'], o['z']), 'inside'
            elif d in table and table[d] is None:  # O791: the teleport goes
                used.add(d)
                removed += 1
                log('%s: teleport at %d,%d,%d removed (source destination %d,%d,%d)' % (spec['id'], at[0], at[1], at[2], d[0], d[1], d[2]))
                continue
            elif d in table:
                to, how = table[d], 'mapped'
                used.add(d)
            else:
                missing.append('teleport %d at source %d,%d,%d -> %d,%d,%d' % (iid, x, y, z, d[0], d[1], d[2]))
                continue
            out.setdefault((x, y), []).append((iid, to))
            report.append(dict(at=at, src=list(d), to=list(to), how=how))
            log('%s: teleport at %d,%d,%d -> %d,%d,%d (%s, source destination %d,%d,%d)'
                % (spec['id'], at[0], at[1], at[2], to[0], to[1], to[2], how, d[0], d[1], d[2]))
    if missing:
        raise ImportError_('%s: %d teleport destination(s) outside the cut with no row in the spec\'s "teleports" table: %s'
                           % (spec['id'], len(missing), '; '.join(missing)))
    for d in sorted(set(table) - used):
        log('%s: teleports row %s names no teleport of the cut' % (spec['id'], list(d)))
    return out, report, removed


def extract_room(spec, m, db, it, analyze, itemdb, otbm, out_plans, out_chunks, dry, log):
    """the room cut (O790): flags and teleports kept, no spawn, no exit, no trim; refused with a house tile"""
    flags, tele, houses = room_source(m, spec, db, otbm)
    if houses:
        raise ImportError_('%s: the cut holds %d house tile(s); a room keeps houses out: %s%s'
                           % (spec['id'], len(houses), ', '.join('%d,%d,%d (house %d)' % (x, y, spec['z'], h) for x, y, h in houses[:20]),
                              ' ...' if len(houses) > 20 else ''))
    tele_ours, report, removed = room_teleports(spec, tele, log)
    pz = None
    if spec.get('pz') is not None:  # O791: the exact protection zone, source rectangles
        pz = set()
        for r in spec['pz']:
            if not (isinstance(r, list) and len(r) == 4):
                raise ImportError_('%s: a pz row is [x1, y1, x2, y2]: %r' % (spec['id'], r))
            pz |= {(x, y) for x in range(r[0], r[2] + 1) for y in range(r[1], r[3] + 1)}
    tiles, walk = convert(m, spec, db, it, analyze, itemdb, room=dict(flags=flags, tele=tele_ours, pz=pz))
    if not tiles:
        raise ImportError_('%s: the cut holds no tile' % spec['id'])
    o = spec['origin']
    x0, y0 = spec['rect'][0], spec['rect'][1]
    if spec.get('arrival'):
        sx, sy = spec['arrival']
        arrival = (sx - x0 + o['x'], sy - y0 + o['y'], o['z'])
    else:
        arrival = central_tile(walk, {p for p in walk if not tiles[p]['items']})
    if arrival not in walk:
        raise ImportError_('%s: the arrival %s is not a walkable tile' % (spec['id'], arrival))
    for r in report:
        if r['how'] == 'inside' and tuple(r['to']) not in tiles:
            raise ImportError_('%s: the teleport at %s leads to %s, a place of the cut with no tile' % (spec['id'], r['at'], r['to']))
    xs = [p[0] for p in tiles]
    ys = [p[1] for p in tiles]
    size = [max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]
    o = dict(o, x=min(xs), y=min(ys))
    region = joined(walk, arrival)
    boss = None
    if spec.get('boss'):
        b = spec['boss']
        at = (b['at'][0] - x0 + o['x'], b['at'][1] - y0 + o['y'], o['z'])
        if at not in walk or tiles[at]['flags'] & TF_PZ:
            raise ImportError_('%s: the boss %s stands on %s, not a walkable tile out of the protection zone' % (spec['id'], b['monster'], at))
        if at not in region:
            raise ImportError_('%s: the boss %s stands on %s, out of reach of the arrival' % (spec['id'], b['monster'], at))
        boss = dict(monster=b['monster'], at=list(at), respawn=int(b['respawn']))
    plan = dict(schema=SCHEMA, kind='room', id=spec['id'], name=spec['name'], biome=spec['biome'], size=size, floors=1,
                origin=o, arrival=list(arrival), entry={'zone': 'imported'}, zones=[], chunk=spec['id'] + '.otbm.xz',
                source=dict(spec['source'], z=spec['z'], rect=spec['rect']), spawns=[], teleports=report,
                notes=spec.get('notes', ''),
                stats=dict(tiles=len(tiles), walkable=len(walk), joined=len(region),
                           pz=sum(1 for t in tiles.values() if t['flags'] & TF_PZ),
                           nologout=sum(1 for t in tiles.values() if t['flags'] & TF_NOLOGOUT), teleports=len(report)))
    if removed:
        plan['stats']['teleports_removed'] = removed
    if boss:
        plan['boss'] = boss
    if spec.get('level'):
        plan['level'] = spec['level']
    log('%s: room, %d tiles, %d walkable (%d joined to the arrival), %d protection zone, %d no-logout, %d teleport(s)'
        % (spec['id'], len(tiles), len(walk), len(region), plan['stats']['pz'], plan['stats']['nologout'], len(report)))
    if dry:
        return plan
    data = encode_chunk(spec, tiles)
    os.makedirs(out_chunks, exist_ok=True)
    with lzma.open(os.path.join(out_chunks, plan['chunk']), 'wb', preset=6) as f:
        f.write(data)
    os.makedirs(out_plans, exist_ok=True)
    with open(os.path.join(out_plans, spec['id'] + '.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(plan, f, indent=1, sort_keys=False)
        f.write('\n')
    if spec.get('arena'):  # our own arena beside the cut (area_import_arena.py): its overlay and the plan's box, boss, stats
        import area_import_arena
        _ok, plan, _ov = area_import_arena.build(os.path.join(CHUNKS, spec['arena']), plans=out_plans, chunks=out_chunks, log=log)
    return plan


def extract(spec_path, source, assets, out_plans=PLANS, out_chunks=CHUNKS, dry=False, log=print, tables=None):
    """tables: (db, it, analyze, itemdb) in place of the ones read from ASSETS_DIR (the tests' fakes)"""
    spec = json.load(open(spec_path, encoding='utf-8'))
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'map'))
    import otbm
    db, it, analyze, itemdb = tables or _tables(assets)
    m = otbm.load_map(source)
    kind = spec.get('kind', 'hunt')
    if kind not in KINDS:
        raise ImportError_('%s: kind must be one of %s, not %r' % (spec['id'], ', '.join(KINDS), kind))
    if kind == 'room':
        return extract_room(spec, m, db, it, analyze, itemdb, otbm, out_plans, out_chunks, dry, log)
    tiles, walk = convert(m, spec, db, it, analyze, itemdb)
    o = spec['origin']
    x0, y0, x1, y1 = spec['rect']
    if spec.get('arrival'):
        sx, sy = spec['arrival']
        arrival = (sx - x0 + o['x'], sy - y0 + o['y'], o['z'])
    else:
        arrival = central_tile(walk, {p for p in walk if not tiles[p]['items']})
    if arrival not in walk:
        raise ImportError_('%s: the arrival %s is not a walkable tile' % (spec['id'], arrival))
    region = joined(walk, arrival)
    # only the walkable set joined to the arrival and a frame of FRAME tiles around it stay: pockets the player cannot
    # reach and the rest of the cut go (the player sees at most 9 x 7 tiles beyond the area)
    near = set()
    for (x, y, z) in region:
        for dx in range(-FRAME, FRAME + 1):
            for dy in range(-FRAME, FRAME + 1):
                near.add((x + dx, y + dy, z))
    tiles = {p: t for p, t in tiles.items() if p in near}
    walk = {p for p in walk if p in tiles}
    # the way back: a forcefield with the exit action id on a free walkable tile 2 tiles from the arrival (areagen_config.lua
    # aid.exit; the installed hunt teleports lead it to the hall, as the planned hunts' camp portal) and a protection
    # zone of 7 x 7 tiles around the arrival, the camp
    ring = sorted(p for p in region if max(abs(p[0] - arrival[0]), abs(p[1] - arrival[1])) == 2 and not tiles[p]['items'])
    if not ring:
        raise ImportError_('%s: no free tile for the exit portal near the arrival' % spec['id'])
    exit_at = ring[len(ring) // 2]
    tiles[exit_at]['items'].append((PORTAL_ID, {'aid': EXIT_AID}))
    for p in region:
        if max(abs(p[0] - arrival[0]), abs(p[1] - arrival[1])) <= 3:
            tiles[p]['flags'] = 1
    xs = [p[0] for p in tiles]
    ys = [p[1] for p in tiles]
    pts = spawn_points(region, arrival, spec.get('per100', 4.4), spec.get('pack', 3))
    parts = share_out(pts, spec['mix'])
    spawns = []
    for i, mx in enumerate(spec['mix']):
        ps = parts[i]
        if not ps:
            continue
        spawns.append(dict(monster=mx['monster'], count=sum(1 + len(p[2]) for p in ps), pack=spec.get('pack', 3),
                           respawn=mx['respawn'], zone='imported', points=[[p[0], p[1], [list(d) for d in p[2]]] for p in ps]))
    size = [max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]
    o = dict(o, x=min(xs), y=min(ys))
    plan = dict(schema=SCHEMA, id=spec['id'], name=spec['name'], biome=spec['biome'], size=size, floors=1, level=spec['level'],
                origin=o, arrival=list(arrival), entry={'zone': 'imported'}, exit={'aid': EXIT_AID, 'at': list(exit_at)}, zones=[], chunk=spec['id'] + '.otbm.xz',
                source=dict(spec['source'], z=spec['z'], rect=spec['rect']), spawns=spawns, notes=spec.get('notes', ''),
                stats=dict(tiles=len(tiles), walkable=len(region), monsters=sum(s['count'] for s in spawns),
                           spawn_points=len(pts), per100=round(100.0 * sum(s['count'] for s in spawns) / max(1, len(region)), 2)))
    log('%s: %d tiles, %d walkable joined to the arrival (%d walkable in the cut), %d spawn points, %d monsters, %.2f per 100'
        % (spec['id'], len(tiles), len(region), len(walk), len(pts), plan['stats']['monsters'], plan['stats']['per100']))
    if dry:
        return plan
    data = encode_chunk(spec, tiles)
    os.makedirs(out_chunks, exist_ok=True)
    with lzma.open(os.path.join(out_chunks, plan['chunk']), 'wb', preset=6) as f:
        f.write(data)
    with open(os.path.join(out_plans, spec['id'] + '.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(plan, f, indent=1, sort_keys=False)
        f.write('\n')
    if spec.get('wings'):  # our own wings beside the cut (area_import_arena.py): the overlay and the plan's box, spawns, stats
        import area_import_arena
        _ok, plan, _ov = area_import_arena.build_wings(os.path.join(CHUNKS, spec['wings']), plans=out_plans, chunks=out_chunks, log=log)
    return plan


def preview(plan_path, assets, out_png, scale=12):
    """the area as the client draws it with the spawn points marked (needs the sprite pair in ASSETS_DIR)"""
    import tempfile
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'map'))
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'client', 'tools', 'sprites'))
    import otbm, render
    from datspr import Spr
    from PIL import ImageDraw
    plan = json.load(open(plan_path, encoding='utf-8'))
    db, it, analyze, itemdb = _tables(assets)
    tmp = tempfile.mkdtemp()
    compile_plan(plan_path, tmp)
    m = otbm.load_map(os.path.join(tmp, plan['id'] + '.otbm'))
    spr = Spr(os.path.join(assets, 'Tibia.spr'))
    o, sz = plan['origin'], plan['size']
    img, miss = render.render(m, db, spr, o['x'], o['y'], o['x'] + sz[0] - 1, o['y'] + sz[1] - 1, o['z'])
    d = ImageDraw.Draw(img)
    for s in plan['spawns']:
        for p in s['points']:
            cx, cy = (p[0] - o['x']) * 32 + 16, (p[1] - o['y']) * 32 + 16
            d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], outline=(255, 40, 40), width=3)
    a = plan['arrival']
    cx, cy = (a[0] - o['x']) * 32 + 16, (a[1] - o['y']) * 32 + 16
    d.rectangle([cx - 14, cy - 14, cx + 14, cy + 14], outline=(40, 255, 40), width=4)
    w = sz[0] * scale
    img = img.resize((w, int(img.height * w / img.width)))
    img.save(out_png)
    return out_png, miss


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, args = argv[0], argv[1:]
    try:
        if cmd == 'compile':
            man = compile_plan(args[0], args[1])
            print(os.path.join(args[1], man['id'] + '.otbm'))
            return 0
        if cmd == 'validate':
            plan = json.load(open(args[0], encoding='utf-8'))
            errs = validate(plan, args[0])
            for e in errs:
                print(e)
            print('%d error(s), 0 warning(s)' % len(errs))
            return 1 if errs else 0
        if cmd == 'extract':
            dry = '--dry-run' in args
            args = [a for a in args if a != '--dry-run']
            kw = {}
            for flag, key in (('--out-plans', 'out_plans'), ('--out-chunks', 'out_chunks')):
                if flag in args:
                    k = args.index(flag)
                    kw[key] = args[k + 1]
                    del args[k:k + 2]
            extract(args[0], args[1], args[2], dry=dry, **kw)
            return 0
        if cmd == 'preview':
            scale = int(args[args.index('--scale') + 1]) if '--scale' in args else 12
            print(*preview(args[0], args[1], args[2], scale))
            return 0
    except (ImportError_, OSError, ValueError) as e:
        print(e)
        return 1
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
