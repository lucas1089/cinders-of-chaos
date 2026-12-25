#!/usr/bin/env python3
"""House item store check (O953 B): rows of `tile_store` that the installed map no longer has a house tile for.

The engine keeps the items lying in houses in `tile_store`, one row per house tile: the house id and a blob that starts with
the tile position (x u16, y u16, z u8) and the number of items (u32), then the items as the engine saves them. After a map
swap a row can point at a house that is gone, a tile that is no house tile any more, or a tile that now belongs to another
house. The engine then drops those items at its start (or lays them on another player's house tile) and the first save
deletes the row: the items are lost and nobody is told. Run this after a new map is in place and BEFORE the first start on
it; `chaos-ctl.sh house-store-check` (admin app: Comandos > Ações rápidas > Mapa e conteúdo > Itens das casas).

usage: python3 -I server/tools/house_store_check.py SERVER_DIR [--env-file F] [--db NAME] [--map FILE] [--houses FILE]
                                                      [--items ITEMS.otb] [--status FILE] [--limit N]
                                                      [--rescue [--write]]

Read only by default: the report. One key=value block, then one line per orphan row:
  house_store=clean|orphans|rescue-plan|rescued|refused   rows=N  orphans=N  orphan_items=N  owners=N
  ORPHAN KIND house=ID "name" owner=NAME(GUID) tile=x,y,z items=N (top=N) [rescue: ...]
Kinds: HOUSE_GONE (the house id is neither on the map nor in the house file), TILE_GONE (no house tile at the position),
OTHER_HOUSE (the tile belongs to house N on the map now), UNREADABLE (the blob is too short for its own header).
The counts and the time go to --status (default SERVER_DIR/data/chaos_house_store_check.json); launch_check.py reads it
(check house_store: WARN with orphans, or when the map is newer than the last run).

--rescue plans moving the items of each orphan row into its owner's mailbox (player_inboxitems: the owner finds them in
the inbox at the next login, containers with their contents). Only a row whose items all read (the attribute table
below), whose house had an owner that exists, and that holds nothing an owner cannot carry is moved. Per top-level item
(items.otb flags): a pickupable item moves with its contents; an item that cannot be moved (a door, a bed, a fixed chest)
stays with the map and only its contents move; a movable item that cannot be picked up (furniture) leaves the whole row
for a person. --rescue --write does it with the game server stopped (refused while it runs or someone is online), in ONE
transaction: per row the DELETE of exactly that row (house id and the same bytes) first, then its items inserted only
when that DELETE took the row (ROW_COUNT() = 1), so an item is never placed twice and a row never goes without its items
placed. A failure rolls the whole transaction back. The tool then reads the mailbox rows back and says how many landed.

Database: the env file of chaos-ctl.sh (CHAOS_DB_*, default /etc/chaos/chaos.env) through the mysql client, the password
in a 0600 option file only (launch_wipe.py's access). Map: config.lua mapName under data/world, its -house.xml, items.otb
under data/items (numpy). Exit: 0 clean / done, 1 orphans found (report) or a refusal, 3 setup or database error.
Test: house_store_check_test.py (fakes for the database, the map and the item flags).
"""
import argparse
import json
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, os.path.join(SERVER, 'deploy'))
import launch_wipe as LW  # noqa: E402  (env file, the mysql client, the running-server check)

STATUS_NAME = 'chaos_house_store_check.json'
FLAG_PICKUPABLE = 1 << 5     # items.otb flags
FLAG_MOVEABLE = 1 << 6
ATTR_CONTAINER_ITEMS = 23
ATTR_CUSTOM = 34
# Item::readAttr of the base engine: attribute id -> fixed size in bytes, or 'str' (u16 length + bytes). An id that is not
# here stops the reading of that row (UNREADABLE items: reported, never moved).
ATTR_SIZES = {
    4: 2, 5: 2, 6: 'str', 7: 'str', 8: 5, 10: 2, 12: 1, 14: 1, 15: 1, 16: 4, 17: 1, 18: 4, 19: 'str', 20: 4, 21: 4,
    22: 2, 24: 'str', 25: 'str', 26: 'str', 27: 4, 28: 4, 29: 4, 30: 4, 31: 4, 32: 1, 33: 1, 35: 4, 36: 2, 37: 1, 38: 4,
    39: 1, 40: 15, 41: 1, 42: 4, 43: 2,
}
CUSTOM_SIZES = {0: 0, 2: 8, 3: 8, 4: 1}   # custom attribute value types; 1 is a string
MAX_DEPTH = 32
MAX_CHILDREN = 100000
KINDS = ('HOUSE_GONE', 'TILE_GONE', 'OTHER_HOUSE', 'UNREADABLE')


class ReadError(Exception):
    pass


# ---------------------------------------------------------------- the blob

def read_header(blob):
    """-> ((x, y, z), top-level item count, offset of the first item); ReadError when the blob is too short"""
    if len(blob) < 9:
        raise ReadError('blob of %d bytes' % len(blob))
    x, y, z, n = struct.unpack_from('<HHBI', blob, 0)
    return (x, y, z), n, 9


def _read_item(b, p, depth):
    if depth > MAX_DEPTH:
        raise ReadError('containers nested too deep')
    if p + 2 > len(b):
        raise ReadError('item id past the end')
    iid = struct.unpack_from('<H', b, p)[0]
    p += 2
    start = p
    while True:
        if p >= len(b):
            raise ReadError('attributes of item %d past the end' % iid)
        a = b[p]
        p += 1
        if a == 0:
            return {'id': iid, 'attrs': b[start:p - 1], 'children': [], 'count': _count(b[start:p - 1])}, p
        if a == ATTR_CONTAINER_ITEMS:
            if p + 4 > len(b):
                raise ReadError('container size past the end')
            n = struct.unpack_from('<I', b, p)[0]
            attrs = b[start:p - 1]
            p += 4
            if n > MAX_CHILDREN:
                raise ReadError('container of %d items' % n)
            kids = []
            for _ in range(n):
                k, p = _read_item(b, p, depth + 1)
                kids.append(k)
            if p >= len(b) or b[p] != 0:
                raise ReadError('no end after the contents of item %d' % iid)
            return {'id': iid, 'attrs': attrs, 'children': kids, 'count': _count(attrs)}, p + 1
        if a == ATTR_CUSTOM:
            if p + 8 > len(b):
                raise ReadError('custom attributes past the end')
            n = struct.unpack_from('<Q', b, p)[0]
            p += 8
            if n > 10000:
                raise ReadError('%d custom attributes' % n)
            for _ in range(n):
                p = _skip_str(b, p)
                if p >= len(b):
                    raise ReadError('custom attribute type past the end')
                t = b[p]
                p += 1
                if t == 1:
                    p = _skip_str(b, p)
                elif t in CUSTOM_SIZES:
                    p += CUSTOM_SIZES[t]
                else:
                    raise ReadError('custom attribute type %d' % t)
            continue
        size = ATTR_SIZES.get(a)
        if size is None:
            raise ReadError('unknown attribute %d of item %d' % (a, iid))
        p = _skip_str(b, p) if size == 'str' else p + size
        if p > len(b):
            raise ReadError('attribute %d of item %d past the end' % (a, iid))


def _skip_str(b, p):
    if p + 2 > len(b):
        raise ReadError('string length past the end')
    n = struct.unpack_from('<H', b, p)[0]
    if p + 2 + n > len(b):
        raise ReadError('string past the end')
    return p + 2 + n


def _count(attrs):
    """the count attribute (15) of an attribute run, else 1 (the engine reads the attributes again at the load)"""
    p = 0
    while p < len(attrs):
        a = attrs[p]
        p += 1
        if a == 15 and p < len(attrs):
            return max(1, attrs[p])
        size = ATTR_SIZES.get(a)
        if a == ATTR_CUSTOM or size is None:
            return 1
        if size == 'str':
            if p + 2 > len(attrs):
                return 1
            p += 2 + struct.unpack_from('<H', attrs, p)[0]
        else:
            p += size
    return 1


def read_items(blob):
    """-> the top-level items of a tile row (each {'id', 'attrs', 'children', 'count'}); ReadError unless the whole blob reads"""
    _pos, n, p = read_header(blob)
    if n > MAX_CHILDREN:
        raise ReadError('%d items on one tile' % n)
    items = []
    for _ in range(n):
        it, p = _read_item(blob, p, 0)
        items.append(it)
    if p != len(blob):
        raise ReadError('%d bytes left after the items' % (len(blob) - p))
    return items


def total(items):
    return sum(1 + total(i['children']) for i in items)


# ---------------------------------------------------------------- the rows against the map

def classify(house_id, pos, house_at, map_houses, xml_houses):
    """-> (kind or None, detail). house_at(pos) -> house id of the map tile, 0 for a plain tile, None for no tile"""
    if house_id not in map_houses and house_id not in xml_houses:
        return 'HOUSE_GONE', 'house %d is not on the map' % house_id
    h = house_at(pos)
    if h is None:
        return 'TILE_GONE', 'no tile at the position'
    if h == 0:
        return 'TILE_GONE', 'not a house tile any more'
    if h != house_id:
        return 'OTHER_HOUSE', 'the tile is house %d now' % h
    return None, ''


def plan_rescue(items, flags):
    """-> (items to place, reason the row stays or ''). flags(id) -> items.otb flags or None for an unknown id"""
    out = []
    for it in items:
        f = flags(it['id'])
        if f is None:
            return [], 'item %d is not in items.otb' % it['id']
        if f & FLAG_PICKUPABLE:
            out.append(it)
        elif f & FLAG_MOVEABLE:
            return [], 'item %d is furniture (movable, cannot be carried): by hand' % it['id']
        else:
            out.extend(it['children'])      # the map keeps the fixed item; its contents go
    if not out:
        return [], 'nothing to move (fixed items of the map only)'
    return out, ''


def inbox_rows(items, player_id, next_sid):
    """-> ([(player_id, sid, pid, itemtype, count, attrs bytes)], next sid). Top-level pid 0 (the inbox), children the
    sid of their container (the layout the engine saves player_inboxitems in)"""
    rows = []

    def add(it, pid):
        nonlocal next_sid
        sid = next_sid
        next_sid += 1
        rows.append((player_id, sid, pid, it['id'], it['count'], it['attrs']))
        for k in it['children']:
            add(k, sid)

    for it in items:
        add(it, 0)
    return rows, next_sid


def analyse(rows, houses_db, house_at, map_houses, xml_houses, flags=None, players=None, max_sid=None):
    """rows: [(house_id, blob)]; houses_db {id: (owner, name)}; players {guid: name}; max_sid {guid: sid}
    -> list of orphan dicts, each with kind, house, owner, pos, top, items, readable, and (with flags) the rescue plan"""
    players = players or {}
    max_sid = dict(max_sid or {})
    out = []
    for house_id, blob in rows:
        try:
            pos, top, _p = read_header(blob)
        except ReadError as err:
            out.append(dict(kind='UNREADABLE', detail=str(err), house=house_id, blob=blob, pos=None, top=0, items=None,
                            owner=houses_db.get(house_id, (0, ''))[0], name=houses_db.get(house_id, (0, ''))[1],
                            rescue=None, why='the row does not read'))
            continue
        kind, detail = classify(house_id, pos, house_at, map_houses, xml_houses)
        if kind is None:
            continue
        owner, name = houses_db.get(house_id, (0, ''))
        o = dict(kind=kind, detail=detail, house=house_id, blob=blob, pos=pos, top=top, owner=owner, name=name,
                 items=None, rescue=None, why='')
        try:
            items = read_items(blob)
            o['items'] = total(items)
        except ReadError as err:
            items = None
            o['why'] = 'items do not read (%s)' % err
        if flags is not None and items is not None:
            if not owner:
                o['why'] = 'the house had no owner'
            elif owner not in players:
                o['why'] = 'the owner %d is no character any more' % owner
            else:
                place, why = plan_rescue(items, flags)
                if why:
                    o['why'] = why
                else:
                    start = max(max_sid.get(owner, 0), 100) + 1
                    o['rescue'], max_sid[owner] = inbox_rows(place, owner, start)
                    max_sid[owner] -= 1
        out.append(o)
    return out


# ---------------------------------------------------------------- SQL

def hexs(b):
    return b.hex().upper()


def rescue_script(orphans):
    """one transaction: per rescued row the DELETE of exactly that row, then its items only when the DELETE took it"""
    lines = ['SET SESSION sql_safe_updates = 0;', 'SET SESSION innodb_lock_wait_timeout = 120;', 'START TRANSACTION;']
    for o in orphans:
        if not o.get('rescue'):
            continue
        lines.append("DELETE FROM `tile_store` WHERE `house_id` = %d AND `data` = UNHEX('%s') LIMIT 1;"
                     % (o['house'], hexs(o['blob'])))
        lines.append('SET @chaos_hs_ok := ROW_COUNT();')
        sel = ' UNION ALL '.join("SELECT %d AS `p`, %d AS `s`, %d AS `q`, %d AS `t`, %d AS `c`, UNHEX('%s') AS `a`"
                                 % (p, s, pid, t, c, hexs(a))
                                 for p, s, pid, t, c, a in o['rescue'])
        lines.append('INSERT INTO `player_inboxitems` (`player_id`, `sid`, `pid`, `itemtype`, `count`, `attributes`) '
                     'SELECT * FROM (%s) AS `r` WHERE @chaos_hs_ok = 1;' % sel)
    lines.append('COMMIT;')
    return '\n'.join(lines) + '\n'


def check_sql(orphans):
    """per planned row (its index in `orphans`): how many of its mailbox rows are there now"""
    parts = []
    for i, o in enumerate(orphans):
        if o.get('rescue'):
            sids = [r[1] for r in o['rescue']]
            parts.append("SELECT %d, COUNT(*) FROM `player_inboxitems` WHERE `player_id` = %d AND `sid` BETWEEN %d AND %d"
                         % (i, o['owner'], min(sids), max(sids)))
    return ' UNION ALL '.join(parts)


# ---------------------------------------------------------------- reading the database and the map

def read_db(runner):
    rows = [(int(h), bytes.fromhex(d or '')) for h, d in runner.query(
        'SELECT `house_id`, HEX(`data`) FROM `tile_store` ORDER BY `house_id`')]
    houses = {int(i): (int(o or 0), n or '') for i, o, n in runner.query('SELECT `id`, `owner`, `name` FROM `houses`')}
    owners = sorted({o for o, _n in houses.values() if o})
    players, max_sid = {}, {}
    if owners:
        ids = ', '.join(str(o) for o in owners)
        players = {int(i): n for i, n in runner.query('SELECT `id`, `name` FROM `players` WHERE `id` IN (%s)' % ids)}
        max_sid = {int(p): int(s or 0) for p, s in runner.query(
            'SELECT `player_id`, MAX(`sid`) FROM `player_inboxitems` WHERE `player_id` IN (%s) GROUP BY `player_id`' % ids)}
    return rows, houses, players, max_sid


def load_map(map_file):
    """-> (house_at(pos), set of house ids on the map) from the OTBM house tiles"""
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))
    import numpy as np
    import otbm
    m = otbm.load_otbm(map_file)
    t = m.tiles
    key = (t['z'].astype(np.int64) << 32) | (t['y'].astype(np.int64) << 16) | t['x'].astype(np.int64)
    order = np.argsort(key)
    key, house = key[order], t['house'][order].astype(np.int64)
    ids = {int(h) for h in np.unique(house) if h > 0}

    def house_at(pos):
        k = (pos[2] << 32) | (pos[1] << 16) | pos[0]
        i = int(np.searchsorted(key, k))
        if i >= len(key) or key[i] != k:
            return None
        return int(house[i])
    return house_at, ids


def load_flags(otb):
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))
    from itemdb import ItemDB
    db = ItemDB(otb)

    def flags(iid):
        return int(db.flags[iid]) if 0 <= iid < len(db.known) and db.known[iid] else None
    return flags


def server_paths(server_dir, args):
    sys.path.insert(0, HERE)
    import patch_base_houses
    ddir = os.path.join(server_dir, 'data') if os.path.isdir(os.path.join(server_dir, 'data')) else server_dir
    map_file = args.map
    if not map_file:
        world = os.path.join(ddir, 'world')
        cfg = os.path.join(os.path.dirname(os.path.abspath(ddir)), 'config.lua')
        if os.path.isfile(cfg):
            m = re.search(r'^\s*mapName\s*=\s*"([^"]+)"', open(cfg, encoding='utf-8', errors='replace').read(), re.M)
            if m and os.path.isfile(os.path.join(world, m.group(1) + '.otbm')):
                map_file = os.path.join(world, m.group(1) + '.otbm')
        if not map_file and os.path.isdir(world):
            maps = sorted(n for n in os.listdir(world) if n.endswith('.otbm'))
            if len(maps) == 1:
                map_file = os.path.join(world, maps[0])
    houses = args.houses or patch_base_houses.house_file(ddir)
    otb = args.items or os.path.join(ddir, 'items', 'items.otb')
    status = args.status or os.path.join(ddir, STATUS_NAME)
    return map_file, houses, otb, status


def read_xml_houses(path):
    if not path or not os.path.isfile(path):
        return set()
    text = open(path, encoding='utf-8', errors='replace').read()
    return {int(x) for x in re.findall(r'<house\b[^>]*\bhouseid="(\d+)"', text)}


# ---------------------------------------------------------------- report

def owner_text(o, players):
    if not o['owner']:
        return 'none'
    return '%s(%d)' % (players.get(o['owner'], '?'), o['owner'])


def report_lines(orphans, nrows, players, limit, mode):
    items = sum(o['items'] or o['top'] for o in orphans)
    owners = len({o['owner'] for o in orphans if o['owner']})
    lines = ['house_store=%s' % mode, 'rows=%d' % nrows, 'orphans=%d' % len(orphans), 'orphan_items=%d' % items,
             'owners=%d' % owners]
    for k in KINDS:
        lines.append('%s=%d' % (k.lower(), sum(1 for o in orphans if o['kind'] == k)))
    for o in orphans[:limit]:
        tile = '%d,%d,%d' % o['pos'] if o['pos'] else '?'
        cnt = '%d (top=%d)' % (o['items'], o['top']) if o['items'] is not None else '? (top=%d)' % o['top']
        tail = ''
        if o.get('rescue'):
            tail = ' rescue: %d item(s) to the mailbox' % len(o['rescue'])
        elif o.get('why'):
            tail = ' stays: %s' % o['why']
        lines.append('ORPHAN %s house=%d "%s" owner=%s tile=%s items=%s: %s.%s' % (
            o['kind'], o['house'], o['name'].replace('"', "'"), owner_text(o, players), tile, cnt, o['detail'], tail))
    if len(orphans) > limit:
        lines.append('... %d more (--limit)' % (len(orphans) - limit))
    return lines


def write_status(path, orphans, nrows, map_file, now, rescued=0):
    data = {'time': int(now), 'rows': nrows, 'orphans': len(orphans),
            'orphanItems': sum(o['items'] or o['top'] for o in orphans), 'rescued': rescued,
            'map': map_file or '', 'mapMtime': int(os.path.getmtime(map_file)) if map_file and os.path.isfile(map_file) else 0,
            'kinds': {k: sum(1 for o in orphans if o['kind'] == k) for k in KINDS}}
    tmp = path + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, sort_keys=True)
            f.write('\n')
        os.replace(tmp, path)
    except OSError as err:
        return 'cannot write %s: %s' % (path, err)
    return ''


# ---------------------------------------------------------------- main

def make_parser():
    p = argparse.ArgumentParser(description='House item store check (O953): tile_store rows the map lost. Read only '
                                'unless --rescue --write.')
    p.add_argument('server', help='the installed server folder')
    p.add_argument('--env-file', default='')
    p.add_argument('--db', default='')
    p.add_argument('--map', default='')
    p.add_argument('--houses', default='')
    p.add_argument('--items', default='')
    p.add_argument('--status', default='')
    p.add_argument('--limit', type=int, default=50)
    p.add_argument('--rescue', action='store_true')
    p.add_argument('--write', action='store_true')
    return p


def say(line):
    print(line, flush=True)


def main(argv=None, runner=None, world=None, flags=None, server_check=None, environ=None, now=None):
    args = make_parser().parse_args(argv)
    environ = os.environ if environ is None else environ
    now = time.time() if now is None else now
    if args.write and not args.rescue:
        say('house_store=refused')
        say('reason=--write goes with --rescue')
        return 1
    map_file, houses_file, otb, status = server_paths(args.server, args)
    env_path = args.env_file or environ.get('CHAOS_ENV') or LW.DEFAULT_ENV
    try:
        with open(env_path, encoding='utf-8') as f:
            env = LW.parse_env(f.read())
    except OSError as err:
        if runner is None:
            say('house_store=refused')
            say('reason=cannot read %s: %s' % (env_path, err))
            return 3
        env = {}
    if environ.get('CHAOS_MYSQL'):
        env.setdefault('CHAOS_MYSQL', environ['CHAOS_MYSQL'])
    dbname = args.db or env.get('CHAOS_DB_NAME') or 'chaos'
    if not LW.IDENT.match(dbname):
        say('house_store=refused')
        say('reason=bad database name')
        return 3
    try:
        if world is None:
            if not map_file or not os.path.isfile(map_file):
                say('house_store=refused')
                say('reason=no world map (config.lua mapName under data/world, or --map)')
                return 3
            house_at, map_houses = load_map(map_file)
        else:
            house_at, map_houses = world
        xml_houses = read_xml_houses(houses_file)
        if args.rescue and flags is None:
            if not os.path.isfile(otb):
                say('house_store=refused')
                say('reason=--rescue needs items.otb (%s)' % otb)
                return 3
            flags = load_flags(otb)
        if runner is None:
            runner = LW.Mysql(env, dbname)
        rows, houses_db, players, max_sid = read_db(runner)
        orphans = analyse(rows, houses_db, house_at, map_houses, xml_houses, flags if args.rescue else None,
                          players, max_sid)
        plan = [o for o in orphans if o.get('rescue')]
        if not args.write:
            mode = 'clean' if not orphans else ('rescue-plan' if args.rescue else 'orphans')
            for line in report_lines(orphans, len(rows), players, args.limit, mode):
                say(line)
            if args.rescue:
                say('rescue_rows=%d' % len(plan))
                say('rescue_items=%d' % sum(len(o['rescue']) for o in plan))
            warn = write_status(status, orphans, len(rows), map_file, now)
            if warn:
                sys.stderr.write('house_store_check: warning: %s\n' % warn)
            return 1 if orphans else 0
        # --rescue --write
        unit = env.get('CHAOS_UNIT') or environ.get('CHAOS_UNIT') or 'chaos-server'
        root = env.get('CHAOS_ROOT') or environ.get('CHAOS_ROOT') or '/opt/chaos'
        pidfile = env.get('CHAOS_PID_FILE') or environ.get('CHAOS_PID_FILE') or os.path.join(root, 'run', 'server.pid')
        running = (server_check or (lambda: LW.detect_server(unit, pidfile)))()
        online = runner.query('SELECT COUNT(*) FROM `players_online`')
        online = int(online[0][0]) if online and online[0] else 0
        if running or online:
            say('house_store=refused')
            say('reason=the game server runs (%s) or players are online (%d): stop it first, nothing changed'
                % ('; '.join(running) or 'no', online))
            return 1
        if not plan:
            for line in report_lines(orphans, len(rows), players, args.limit, 'clean' if not orphans else 'orphans'):
                say(line)
            say('rescue_rows=0')
            write_status(status, orphans, len(rows), map_file, now)
            return 1 if orphans else 0
        errs = runner.script(rescue_script(plan))
        if errs:
            say('house_store=refused')
            say('reason=the rescue failed and was rolled back, nothing changed: %s' % errs[0])
            return 3
        landed = {int(h): int(n) for h, n in runner.query(check_sql(plan))}
        moved = [o for i, o in enumerate(plan) if landed.get(i, 0) >= len(o['rescue'])]
        left = [o for o in orphans if o not in moved]
        for line in report_lines(left, len(rows) - len(moved), players, args.limit, 'rescued'):
            say(line)
        say('rescue_rows=%d' % len(moved))
        say('rescue_items=%d' % sum(len(o['rescue']) for o in moved))
        if len(moved) != len(plan):
            say('rescue_skipped=%d (the row was no longer there; nothing placed for it)' % (len(plan) - len(moved)))
        write_status(status, left, len(rows) - len(moved), map_file, now, rescued=len(moved))
        return 1 if left else 0
    except LW.DbError as err:
        say('house_store=refused')
        say('reason=database error: %s' % err)
        return 3


if __name__ == '__main__':
    sys.exit(main())
