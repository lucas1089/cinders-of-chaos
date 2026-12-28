#!/usr/bin/env python3
"""The whole world map as an explored client minimap (O1219, server/README.md "Map revealed in the beta (O1219)").

  python3 -I server/tools/gen_revealed_map.py SERVER_DIR --out DIR [--pointer FILE] [--force]
  python3 -I server/tools/gen_revealed_map.py --map FILE.otbm --items DIR --out DIR       (a map and an items folder given by hand)

SERVER_DIR has data/world/<mapName>.otbm (the mapName of config.lua) and data/items/items.otb + items.xml, so the file always
shows the world that is installed. Output, in --out: <first 32 hex of its sha256>.otmm, the version 2 minimap file of the
client (base patch 0197): every tile of the map as the client would have stored it after walking there (the flat colour, the
ground speed, walkable or not, and the client ids of the ground, ground border, decoration and top solid of the HD minimap).
--pointer FILE is the small JSON the game server reads (revealmap.lua): {"v": 1, "name", "sha256", "size", "tiles", "built",
"input"}. "input" is a digest of the map, the items, the colour table and this tool: with the same one and the file in place
nothing is made again (--force does it anyway). A file of an earlier world stays in --out for a day, for the clients that
are reading it.

The flat colours come from client/tools/minimap_hd/colours.txt (numbers only, gen_minimap_swatches.py colours): the sprite pair
is not on the server. The map is read in the clear by numpy (tools/map/otbm.py); no picture is made, Pillow is not needed.
Never committed: the world map is not in git and this file shows all of it.
"""
import argparse
import hashlib
import json
import os
import re
import struct
import sys
import time
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))
COLOURS = os.path.join(ROOT, 'client', 'tools', 'minimap_hd', 'colours.txt')

VERSION = 1
BLOCK = 64                          # MMBLOCK_SIZE
SIGNATURE, OTMM_VERSION, DESCRIPTION = 0x4D4D544F, 2, b'OTMM 2.0'
F_SEEN, F_NOT_PATHABLE, F_NOT_WALKABLE, F_EMPTY = 1, 2, 4, 8      # MinimapTileFlags (the engine stores the last three)
UNSEEN = 255
UNKNOWN_GROUND = 86                 # a ground newer than the colour table: dark grey, not a hole in the map
TILE = np.dtype([('flags', 'u1'), ('color', 'u1'), ('speed', 'u1'), ('ground', '<u2'), ('border', '<u2'), ('decor', '<u2'), ('solid', '<u2')])
MAX_FLOOR = 15
KEEP_OLD_S = 24 * 3600


class RevealError(Exception):
    pass


def read_colours(path=COLOURS):
    """client id -> minimap colour (0: none), from lines `first[-last] colour`"""
    out = np.zeros(65536, np.uint8)
    with open(path, encoding='utf-8') as f:
        for ln in f:
            ln = ln.split('#')[0].split()
            if not ln:
                continue
            a, _, b = ln[0].partition('-')
            out[int(a):int(b or a) + 1] = int(ln[1])
    return out


def last_of_tile(n, tile_of, sel, values):
    """per tile the value of its last selected item (0: none)"""
    out = np.zeros(n, values.dtype)
    idx, val = tile_of[sel][::-1], values[sel][::-1]
    u, first = np.unique(idx, return_index=True)
    out[u] = val[first]
    return out


def tiles_of(m, db, colours):
    """the TILE array of the map, one record a map tile (the rules of Minimap::updateTile and Tile::getMinimapColorByte)"""
    from gen_bot_map_tiles import recipes, roles_of
    role, cid = roles_of(db)
    n = len(m.tiles['x'])
    out = np.zeros(n, TILE)
    for name, arr in recipes(m, role, cid).items():
        out[name] = arr
    tile_of = np.repeat(np.arange(n, dtype=np.int64), m.tiles['cnt'].astype(np.int64))
    it = m.items
    isground = db.group[it] == 1
    fixed = isground | (db.order[it] > 0)                       # ground, border, bottom, top: what gives the flat colour
    col = colours[db.cid[it]]
    out['color'] = last_of_tile(n, tile_of, fixed & (col > 0), col)
    hasground = np.zeros(n, bool)
    hasground[tile_of[isground]] = True
    out['color'][(out['color'] == 0) & hasground] = UNKNOWN_GROUND
    out['color'][out['color'] == 0] = UNSEEN
    fl = db.flags[it]
    blocked = np.zeros(n, bool)
    blocked[tile_of[(fl & 1) > 0]] = True
    nopath = np.zeros(n, bool)
    nopath[tile_of[(fl & 4) > 0]] = True
    out['flags'] = F_SEEN | np.where(blocked | ~hasground, F_NOT_WALKABLE, 0) | np.where(nopath, F_NOT_PATHABLE, 0)
    speed = last_of_tile(n, tile_of, isground, db.speed[it].astype(np.uint16))
    out['speed'] = np.minimum((speed.astype(np.int64) + 9) // 10, 255)
    return out


def write_otmm(f, x, y, z, rec):
    """the version 2 file: header, then every 64 x 64 block that holds a tile, floor by floor -> number of blocks"""
    head = struct.pack('<IHHI', SIGNATURE, 0, OTMM_VERSION, 0) + struct.pack('<H', len(DESCRIPTION)) + DESCRIPTION
    f.write(head[:4] + struct.pack('<H', len(head)) + head[6:])
    x, y, z = x.astype(np.int64), y.astype(np.int64), z.astype(np.int64)
    key = (z << 40) | ((y // BLOCK) << 20) | (x // BLOCK)
    order = np.argsort(key, kind='stable')
    key = key[order]
    starts = np.flatnonzero(np.r_[True, key[1:] != key[:-1]]) if len(key) else np.zeros(0, np.int64)
    ends = np.r_[starts[1:], len(key)]
    empty = np.zeros(BLOCK * BLOCK, TILE)
    empty['color'], empty['speed'] = UNSEEN, 10                  # MinimapTile()
    for s0, s1 in zip(starts, ends):
        sel = order[s0:s1]
        blk = empty.copy()
        blk[(y[sel] % BLOCK) * BLOCK + x[sel] % BLOCK] = rec[sel]
        data = zlib.compress(blk.tobytes(), 9)
        f.write(struct.pack('<HHBH', int(x[sel[0]]) // BLOCK * BLOCK, int(y[sel[0]]) // BLOCK * BLOCK, int(z[sel[0]]), len(data)))
        f.write(data)
    f.write(struct.pack('<HHB', 65535, 65535, 255))              # the invalid position ends the file
    return len(starts)


def read_otmm(data):
    """{(x, y, z): TILE array of a block} of a version 2 file (the tests read back with the loader's rules)"""
    sig, start, ver, _ = struct.unpack_from('<IHHI', data, 0)
    if sig != SIGNATURE or ver != OTMM_VERSION:
        raise RevealError('not a version 2 minimap file')
    out, p = {}, start
    while True:
        x, y, z = struct.unpack_from('<HHB', data, p)
        p += 5
        if (x, y, z) == (65535, 65535, 255):
            return out
        ln, = struct.unpack_from('<H', data, p)
        out[(x, y, z)] = np.frombuffer(zlib.decompress(data[p + 2:p + 2 + ln]), TILE)
        p += 2 + ln


def digest(paths):
    h = hashlib.sha256()
    for p in paths:
        h.update(b'%d\n' % os.path.getsize(p))
        with open(p, 'rb') as f:
            for b in iter(lambda: f.read(1 << 20), b''):
                h.update(b)
    return h.hexdigest()


def read_pointer(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        if d.get('v') == VERSION and re.fullmatch(r'[0-9a-f]{32}\.otmm', d['name']) and re.fullmatch(r'[0-9a-f]{64}', d['sha256']):
            return d
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def clean_old(out, name, now):
    for n in os.listdir(out):
        p = os.path.join(out, n)
        if n != name and re.fullmatch(r'([0-9a-f]{32}\.otmm|\.new-\d+)', n) and now - os.path.getmtime(p) > KEEP_OLD_S:
            os.remove(p)


def build(mp, items, out, pointer=None, force=False, colours=COLOURS, now=None):
    """-> (pointer document, made: False when the file in place is of the same map and items)"""
    now = int(time.time() if now is None else now)
    otb, xml = os.path.join(items, 'items.otb'), os.path.join(items, 'items.xml')
    inp = digest([mp, otb, xml, colours, os.path.abspath(__file__)])
    old = read_pointer(pointer) if pointer else None
    if old and not force and old.get('input') == inp:
        have = os.path.join(out, old['name'])
        if os.path.isfile(have) and os.path.getsize(have) == old.get('size'):
            return old, False
    import otbm
    from itemdb import ItemDB
    m = otbm.load_otbm(mp)
    if not len(m.tiles['x']):
        raise RevealError('the map has no tile')
    if int(m.tiles['z'].max()) > MAX_FLOOR:
        raise RevealError('the map has a floor over %d' % MAX_FLOOR)
    rec = tiles_of(m, ItemDB(otb, xml), read_colours(colours))
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, '.new-%d' % os.getpid())
    try:
        with open(tmp, 'wb') as f:
            blocks = write_otmm(f, m.tiles['x'], m.tiles['y'], m.tiles['z'], rec)
        with open(tmp, 'rb') as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        doc = {'v': VERSION, 'name': sha[:32] + '.otmm', 'sha256': sha, 'size': os.path.getsize(tmp), 'tiles': len(rec),
               'blocks': blocks, 'built': now, 'input': inp}
        os.chmod(tmp, 0o644)
        os.replace(tmp, os.path.join(out, doc['name']))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    if old and old['name'] != doc['name'] and os.path.isfile(os.path.join(out, old['name'])):
        os.utime(os.path.join(out, old['name']), (now, now))     # its day of grace starts now
    if pointer:
        ptmp = pointer + '.tmp'
        with open(ptmp, 'w', encoding='utf-8') as f:
            json.dump(doc, f, separators=(',', ':'))
            f.write('\n')
        os.chmod(ptmp, 0o644)
        os.replace(ptmp, pointer)
    clean_old(out, doc['name'], now)
    return doc, True


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('server', nargs='?')
    ap.add_argument('--map')
    ap.add_argument('--items')
    ap.add_argument('--out', required=True)
    ap.add_argument('--pointer')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args(argv)
    if not a.server and not (a.map and a.items):
        ap.error('give SERVER_DIR, or --map and --items')
    from gen_bot_map_tiles import TileError, find_map
    try:
        doc, made = build(a.map or find_map(a.server), a.items or os.path.join(a.server, 'data', 'items'), a.out, a.pointer, a.force)
    except (RevealError, TileError, OSError) as e:
        print('gen_revealed_map: %s' % e, file=sys.stderr)
        return 1
    print('revealmap=%s' % ('built' if made else 'current'))
    print('file=%s' % doc['name'])
    print('size_mb=%.1f' % (doc['size'] / 1e6))
    print('tiles=%d' % doc['tiles'])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
