#!/usr/bin/env python3
"""Check the rows of the seasonal Christmas decor (O792, server/README.md "Christmas decor (O792)") against the installed world map.

usage: python3 -I server/tools/check_xmas_decor.py DATA_DIR [--map FILE] [--rows FILE] [--ids FILE] [--quiet]

The rows are data/scripts/chaos/xmas_decor_config.lua `rows` ({x, y, z, key, zone} each; one row per line), the items
data/lib/chaos_xmas_decor_ids.lua (client/tools/sprites/gen_xmas_decor.py ids: server id, canvas, footprint fw x fh, kind solid / arch /
wall, side h / v). The seasonal layer (data/scripts/chaos/xmas_decor.lua) puts each row's item on its tile while the window is open; the
map is never written. A row is refused when:
  any kind  the key is unknown; a footprint tile is missing, a house tile, or holds a door, a teleport or a floor change (stairs, ladders,
            holes); two rows share a tile (a wall row its wall tile, a floor row any footprint tile)
  wall      the tile has no wall of the row's side (h: an east-west wall, items.otb FLAG_HORIZONTAL, hook south; v: a north-south wall,
            FLAG_VERTICAL, hook east), or the tile in front of the face (south of an h wall, east of a v wall) is not walkable floor
  floor     (solid and arch) a footprint tile is not plain free floor (ground, nothing blocking), is a spawn centre or a creature's place,
            or has a door, a teleport or a floor change next to it (entries keep their approach)
  solid     no footprint tile stands against something of the map that already blocks (a wall, a pillar, a fountain: a 4-neighbour
            tile with a blocking item or no ground), or the decor cuts the walk: the walkable tiles round its footprint stop being joined
            through the box of 4 tiles round it, with every solid row of the table in the way
  keep      a footprint tile (a wall row: its wall tile or the tile in front of it) lies in a `keepClear` box of the config (the temple's
            portal gallery and teleport hall, where scripts put portals and stands at startup) or within one tile of a place a server
            script names (the x, y pairs of server/data Lua files: portals, lamps, quest spots; tests and the xmas files left out)
The footprint of an item is fw x fh tiles with the item on its south-east tile (x - fw + 1 .. x, y - fh + 1 .. y).
Exit 0 when every row passes, 1 when one is refused (each named; --quiet: the first five) or the files are bad. Read only. Install step `xmascheck` runs it
behind chaosClientPair >= 93 and reports refusals as a WARNING (the runtime layer checks the tile again before it places an item and
skips a row whose tile changed). Python 3 and numpy (tools/map/otbm.py). Test: tools/check_xmas_decor_test.py (a stand-in map).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

ROWS = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'xmas_decor_config.lua')
IDS = os.path.join(SERVER, 'data', 'lib', 'chaos_xmas_decor_ids.lua')
BOX = 4
STEPS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
AROUND = tuple((dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
FLAG_SOLID, FLAG_VERTICAL, FLAG_HORIZONTAL = 1, 1 << 17, 1 << 18
ROW_RE = re.compile(r'^\s*\{\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*"([a-z0-9_]+)"\s*,\s*"([a-z_]+)"\s*\}\s*,?\s*(--.*)?$')
KEEP_RE = re.compile(r'^\s*\{\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*"([^"]*)"\s*\}\s*,?\s*(--.*)?$')
SPOT_RE = re.compile(r'(?<!\d)(3\d{4})(?!\d)[^\d\n]{1,12}(3\d{4})(?!\d)(?:[^\d\n]{1,12}(\d{1,2})(?!\d))?')
ID_RE = re.compile(r'^\s*\["([a-z0-9_]+)"\]\s*=\s*\{(.*)\},?\s*$')


class DecorError(Exception):
    pass


class Kinds:
    """grounds (otb group 1), solid (FLAG_BLOCK_SOLID), banned (doors, teleports, floor changes), walls by side"""

    def __init__(self, grounds, solid, banned, walls_h, walls_v):
        self.grounds, self.solid, self.banned = set(grounds), set(solid), set(banned)
        self.walls = {'h': set(walls_h), 'v': set(walls_v)}

    @classmethod
    def from_data(cls, data_dir):
        import numpy as np
        import patch_decor_flames_map as F
        from itemdb import ItemDB
        k = F.Kinds.from_data(data_dir)
        db = ItemDB(os.path.join(data_dir, 'items', 'items.otb'))
        hz = (db.flags & FLAG_HORIZONTAL) != 0
        vt = (db.flags & FLAG_VERTICAL) != 0
        return cls(k.grounds, k.solid, k.banned, (int(i) for i in np.flatnonzero(hz)), (int(i) for i in np.flatnonzero(vt)))


def read_rows(path=ROWS):
    """[dict(pos, key, zone, line)] of the `rows` block of xmas_decor_config.lua"""
    text = open(path, encoding='utf-8').read()
    m = re.search(r'\nC\.rows\s*=\s*\{\n(.*?)\n\}', text, re.S)
    if not m:
        raise DecorError('%s: no C.rows = { ... } block' % os.path.basename(path))
    out = []
    for n, ln in enumerate(m.group(1).split('\n')):
        s = ln.strip()
        if not s or s.startswith('--'):
            continue
        r = ROW_RE.match(ln)
        if not r:
            raise DecorError('%s: rows line %d is not {x, y, z, "key", "zone"}: %s' % (os.path.basename(path), n + 1, s))
        out.append(dict(pos=(int(r.group(1)), int(r.group(2)), int(r.group(3))), key=r.group(4), zone=r.group(5), line=n + 1))
    return out


def read_keep(path=ROWS):
    """[(x1, y1, x2, y2, z, why)] of the `keepClear` block of xmas_decor_config.lua"""
    text = open(path, encoding='utf-8').read()
    m = re.search(r'\nC\.keepClear\s*=\s*\{\n(.*?)\n\}', text, re.S)
    if not m:
        raise DecorError('%s: no C.keepClear = { ... } block' % os.path.basename(path))
    out = []
    for ln in m.group(1).split('\n'):
        s = ln.strip()
        if not s or s.startswith('--'):
            continue
        r = KEEP_RE.match(ln)
        if not r:
            raise DecorError('%s: keepClear line is not {x1, y1, x2, y2, z, "why"}: %s' % (os.path.basename(path), s))
        out.append(tuple(int(r.group(k)) for k in range(1, 6)) + (r.group(6),))
    return out


def script_spots(data_dir=os.path.join(SERVER, 'data')):
    """{(x, y, z)} of the places server scripts name: x and y within 12 characters, z when a small number follows (else 7)"""
    out = set()
    for d, dirs, files in os.walk(data_dir):
        dirs[:] = [n for n in dirs if n not in ('tests', 'world')]
        for f in files:
            if not f.endswith('.lua') or 'xmas_decor' in f:
                continue
            for ln in open(os.path.join(d, f), encoding='utf-8', errors='replace'):
                for m in SPOT_RE.finditer(ln):
                    z = int(m.group(3)) if m.group(3) and int(m.group(3)) <= 15 else 7
                    out.add((int(m.group(1)), int(m.group(2)), z))
    return out


def kept(p, keep, spots):
    for x1, y1, x2, y2, z, why in keep:
        if p[2] == z and x1 <= p[0] <= x2 and y1 <= p[1] <= y2:
            return 'kept clear (%s)' % why
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if (p[0] + dx, p[1] + dy, p[2]) in spots:
                return 'next to a place a script names (%d,%d,%d)' % (p[0] + dx, p[1] + dy, p[2])
    return None


def read_ids(path=IDS):
    out = {}
    for ln in open(path, encoding='utf-8'):
        m = ID_RE.match(ln)
        if not m:
            continue
        d = dict(re.findall(r'(\w+)\s*=\s*("?[\w]+"?)', m.group(2)))
        out[m.group(1)] = dict(id=int(d['id']), w=int(d['w']), h=int(d['h']), fw=int(d['fw']), fh=int(d['fh']),
                               kind=d['kind'].strip('"'), side=d.get('side', '').strip('"'), lit=d.get('lit') == 'true')
    if not out:
        raise DecorError('%s: no items' % os.path.basename(path))
    return out


def footprint(pos, it):
    x, y, z = pos
    return [(x - dx, y - dy, z) for dy in range(it['fh']) for dx in range(it['fw'])]


def walkable(st, kinds):
    return bool(st) and st[0] in kinds.grounds and not any(i in kinds.solid for i in st)


def free_floor(world, p, kinds):
    st = world.stack(p)
    if st is None:
        return 'no tile'
    if world.house(p):
        return 'a house tile'
    if not st or st[0] not in kinds.grounds:
        return 'no ground'
    if any(i in kinds.banned for i in st):
        return 'a door, teleport or floor change'
    if any(i in kinds.solid for i in st):
        return 'a blocking item'
    return None


def against_wall(world, fp, kinds):
    """None when a footprint tile has a 4-neighbour of the map that already blocks (decor rows do not count), else why"""
    fps = set(fp)
    for p in fp:
        for dx, dy in STEPS4:
            q = (p[0] + dx, p[1] + dy, p[2])
            if q in fps:
                continue
            st = world.stack(q)
            if st is None or not walkable(st, kinds):
                return None
    return 'blocks open floor: not against a wall or another blocking thing of the map'


def walk_cut(world, fp, kinds, blocked):
    """why a solid footprint cuts the walk, or None: the walkable tiles round it stay joined through the box round it"""
    xs = [p[0] for p in fp]
    ys = [p[1] for p in fp]
    z = fp[0][2]
    box = {(x, y, z) for x in range(min(xs) - BOX, max(xs) + BOX + 1) for y in range(min(ys) - BOX, max(ys) + BOX + 1)}
    ok = {q for q in box if q not in blocked and walkable(world.stack(q) or [], kinds) and not world.house(q)}
    fps = set(fp)
    ends = sorted({(p[0] + dx, p[1] + dy, z) for p in fp for dx, dy in STEPS4} - fps & ok)
    if len(ends) < 2:
        return None if ends else 'no walkable tile next to it'
    seen, todo = {ends[0]}, [ends[0]]
    while todo:
        x, y, _z = todo.pop()
        for dx, dy in STEPS4:
            q = (x + dx, y + dy, z)
            if q in ok and q not in seen:
                seen.add(q)
                todo.append(q)
    lost = [q for q in ends if q not in seen]
    return ('the way past it is cut (%d,%d,%d)' % lost[0]) if lost else None


def check_rows(world, kinds, spots, rows, ids, keep=(), named=frozenset()):
    """[refusal text] of every row that cannot go on the map ([] = all pass); keep: keepClear boxes, named: script places"""
    bad = []
    used_wall, used_floor, blocked = {}, {}, set()
    for r in rows:
        it = ids.get(r['key'])
        if it and it['kind'] == 'solid':
            blocked.update(footprint(r['pos'], it))
    for r in rows:
        p, key = r['pos'], r['key']
        it = ids.get(key)
        tag = '%d,%d,%d %s' % (p + (key,))
        if it is None:
            bad.append('%s: unknown key' % tag)
            continue
        fp = footprint(p, it)
        why = None
        for q in fp:
            st = world.stack(q)
            if st is None:
                why = 'no tile at %d,%d,%d' % q
            elif world.house(q):
                why = 'a house tile at %d,%d,%d' % q
            elif any(i in kinds.banned for i in st):
                why = 'a door, teleport or floor change at %d,%d,%d' % q
            if why:
                break
        if not why and it['kind'] == 'wall':
            side = it['side']
            front = (p[0], p[1] + 1, p[2]) if side == 'h' else (p[0] + 1, p[1], p[2])
            why = kept(p, keep, named) or kept(front, keep, named)
        elif not why:
            for q in fp:
                why = kept(q, keep, named)
                if why:
                    break
        if not why and it['kind'] == 'wall':
            st = world.stack(p)
            side = it['side']
            front = (p[0], p[1] + 1, p[2]) if side == 'h' else (p[0] + 1, p[1], p[2])
            if not any(i in kinds.walls.get(side, ()) for i in st):
                why = 'no %s wall on the tile' % ('east-west' if side == 'h' else 'north-south')
            elif not walkable(world.stack(front) or [], kinds) or world.house(front):
                why = 'the tile in front of the wall (%d,%d,%d) is not walkable street' % front
            elif p in used_wall:
                why = 'the wall already carries %s' % used_wall[p]
            used_wall.setdefault(p, key)
        elif not why:
            for q in fp:
                w = free_floor(world, q, kinds)
                if w:
                    why = '%d,%d,%d: %s' % (q + (w,))
                    break
                if q in spots:
                    why = '%d,%d,%d: a spawn centre or a creature\'s place' % q
                    break
                if q in used_floor:
                    why = '%d,%d,%d is taken by %s' % (q + (used_floor[q],))
                    break
                near = [(q[0] + dx, q[1] + dy, q[2]) for dx, dy in AROUND]
                if any(any(i in kinds.banned for i in (world.stack(n) or [])) for n in near):
                    why = '%d,%d,%d: a door, teleport or floor change next to it' % q
                    break
            if not why and it['kind'] == 'solid':
                why = against_wall(world, fp, kinds) or walk_cut(world, fp, kinds, blocked)
            for q in fp:
                used_floor.setdefault(q, key)
        if why:
            bad.append('%s: %s' % (tag, why))
    return bad


def run(data_dir, map_path=None, rows_path=ROWS, ids_path=IDS, log=print):
    rows = read_rows(rows_path)
    ids = read_ids(ids_path)
    if map_path is None:
        import patch_base_towns
        map_path = patch_base_towns.map_path(data_dir)
    if not map_path or not os.path.isfile(map_path):
        raise DecorError('no world map in %s/world' % data_dir)
    import otbm
    import install_content_areas as IC
    import patch_decor_flames_map as F
    m = otbm.load_otbm(map_path)
    world = IC.World(m)
    kinds = Kinds.from_data(data_dir)
    bad = check_rows(world, kinds, F.spawn_spots(data_dir, map_path), rows, ids, read_keep(rows_path), script_spots())
    return rows, bad


def main(argv):
    opts, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a == '--quiet':
            opts[a] = True
        elif a in ('--map', '--rows', '--ids'):
            if i + 1 >= len(argv):
                print('%s needs a value' % a)
                return 1
            opts[a] = argv[i + 1]
            i += 1
        elif a in ('-h', '--help'):
            print(__doc__)
            return 0
        elif a.startswith('-'):
            print('unknown option %s' % a)
            return 1
        else:
            pos.append(a)
        i += 1
    if len(pos) != 1:
        print(__doc__)
        return 1
    try:
        rows, bad = run(pos[0], map_path=opts.get('--map'), rows_path=opts.get('--rows', ROWS), ids_path=opts.get('--ids', IDS))
    except DecorError as e:
        print('refused: %s' % e)
        return 1
    for b in (bad[:5] if opts.get('--quiet') else bad):
        print('REFUSED', b)
    print('xmas decor rows: %d, %d refused' % (len(rows), len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
