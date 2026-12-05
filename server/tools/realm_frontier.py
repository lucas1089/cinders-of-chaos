#!/usr/bin/env python3
"""Realm War Frontier zones (O864 phase 2, docs/GUERRA_DOS_REINOS.md section 6): build and check the committed chunks.

usage: python3 -I server/tools/realm_frontier.py build [--write] [ZONE ...]
       python3 -I server/tools/realm_frontier.py check

Each zone is an area planner plan of server/tools/areaplan/realm_frontier/plans/<id>.json (schema chaos-area-plan/1,
validated with the planner's catalogue of client pair 98). The planner lays it out once (area_plan_core.layout: zones,
paths, ladders); the area generator compiles that layout twice with the same seed through tools/realm_frontier_build.lua:
the sky skin and the hell skin (realmwar_frontier_config.lua `skins` and `structure`). Both skins spend the same random
numbers, so both versions have the same walkable tiles, floor changes, blocking pieces and spawn points; only ground,
border and decoration ids differ, and the spawns take each side's cast of the zone's level band.

Output, in server/tools/areaplan/realm_frontier/: <id>.sky.otbm.xz and <id>.hell.otbm.xz (planner OTBM chunks, the exit
portal with the areagen exit action) and manifest.json (schema chaos-realm-frontier/1: per zone the origin, size, arrival,
exit, floor changes, and per side the chunk, the sha256 of its OTBM, the generator checksum, tile counts and the spawns).
build without --write prints what would change; check rebuilds every zone and exits 1 when a committed file drifts.
Needs luajit (LUAJIT=... to choose) and the planner's Python modules.
"""
import hashlib
import json
import lzma
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402

DIR = os.path.join(HERE, 'areaplan', 'realm_frontier')
PLANS = os.path.join(DIR, 'plans')
MANIFEST = os.path.join(DIR, 'manifest.json')
SCHEMA = 'chaos-realm-frontier/1'
SIDES = ('sky', 'hell')
PAIR = 98
NEIGHBOURS = ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))


class FrontierError(Exception):
    pass


def lua(*args):
    res = subprocess.run([C.lua_bin(), 'tools/realm_frontier_build.lua'] + list(args), cwd=SERVER, capture_output=True, text=True)
    if res.returncode != 0:
        raise FrontierError('realm_frontier_build.lua %s failed: %s' % (args[0], res.stderr.strip()[-600:]))
    return res.stdout


_cache = {}


def config():
    """realmwar_frontier_config.lua as a dict"""
    if 'cfg' not in _cache:
        _cache['cfg'] = json.loads(lua('config'))
    return _cache['cfg']


def palette():
    """the ids of both skins (grounds with family and walk, border and decoration ids, blocking ids, stock link items)"""
    if 'pal' not in _cache:
        _cache['pal'] = json.loads(lua('palette'))
    return _cache['pal']


def zone_rows(cfg=None):
    cfg = cfg or config()
    return cfg['zones']


def band_of(cfg, zone):
    for b in cfg['bands']:
        if b['id'] == zone['band']:
            return b
    raise FrontierError('%s: unknown band %s' % (zone['id'], zone['band']))


def load_plan(zid):
    path = os.path.join(PLANS, zid + '.json')
    if not os.path.isfile(path):
        raise FrontierError('%s: no plan %s' % (zid, path))
    return json.load(open(path, encoding='utf-8'))


def job_def(plan, cfg, zone, side):
    """the generator def of the plan's layout with the side's spawns"""
    cat = C.catalogue(False, False, PAIR)
    errs = C.errors(C.validate(plan, cat))
    if errs:
        raise FrontierError('%s: the plan has errors: %s' % (plan['id'], '; '.join(str(e) for e in errs)))
    try:
        lay = C.layout(plan, cat)
    except C.LayoutError as e:
        raise FrontierError('%s: %s' % (plan['id'], e))
    d = PC.job_def(plan, cat, lay)
    d['noExit'] = False
    d['exit'] = [0, -1]
    band = band_of(cfg, zone)
    sp = dict(cfg['spawns'])
    sp['level'] = list(band['level'])
    sp['monsters'] = [[name, 1] for name in cfg['casts'][side][band['id']]]
    d['spawns'] = sp
    return d


def run_side(d, side):
    """the bridge's lines for one side -> dict(tiles, walk, links, arrival, exit, spawns, problems, checksum)"""
    fd, path = tempfile.mkstemp(prefix='frontier_', suffix='.lua')
    try:
        with os.fdopen(fd, 'w') as f:
            f.write('return ' + PC.lua_value(dict(def_=d)).replace('def_ =', '["def"] =') + '\n')
        out = lua(path, side, 'clientpair=%d' % PAIR)
    finally:
        os.unlink(path)
    tiles, walk, links, spawns, problems = {}, set(), [], [], []
    arrival = exit_ = checksum = None
    for line in out.splitlines():
        if not line:
            continue
        k, rest = line[0], line[2:]
        if k == 'T':
            p = [int(v) for v in rest.split(' ')]
            pos = tuple(p[0:3])
            tiles[pos] = dict(ground=p[4], items=p[5:])
            if p[3]:
                walk.add(pos)
        elif k == 'L':
            p = [int(v) for v in rest.split(' ')]
            links.append(dict(hole=p[0:3], ladder=p[3:6], up=p[6:9]))
        elif k == 'R':
            p = [int(v) for v in rest.split(' ')]
            arrival, exit_ = p[0:3], p[3:6]
        elif k == 'S':
            p = rest.split(' ', 4)
            spawns.append(dict(at=[int(p[0]), int(p[1]), int(p[2])], count=int(p[3]), monster=p[4]))
        elif k == 'X':
            problems.append(rest)
        elif k == 'C':
            checksum = int(rest)
    return dict(tiles=tiles, walk=walk, links=links, arrival=arrival, exit=exit_, spawns=spawns, problems=problems,
                checksum=checksum)


def spawn_cells(sp, walk):
    """the offsets of a spawn's creatures: the centre and its neighbours that the generator walks (area_plan_compile)"""
    x, y, z = sp['at']
    used = []
    for dx, dy in NEIGHBOURS:
        if len(used) >= sp['count']:
            break
        if (x + dx, y + dy, z) in walk:
            used.append([dx, dy])
    return used


def otbm_tiles(res, pal):
    """{pos: tile} in the planner OTBM form; the exit portal carries the areagen exit action"""
    out = {}
    ex = tuple(res['exit'])
    for pos, t in res['tiles'].items():
        items = []
        for iid in t['items']:
            attrs = {'aid': pal['exitAction']} if (pos == ex and iid == pal['portal']) else {}
            items.append((iid, attrs))
        out[pos] = dict(ground=t['ground'], items=items, flags=0)
    return out


def compile_zone(zone, cfg=None):
    """{'entry': manifest row, 'otbm': {side: bytes}, 'raw': {side: run result}}"""
    cfg = cfg or config()
    pal = palette()
    plan = load_plan(zone['id'])
    if plan['id'] != zone['id']:
        raise FrontierError('%s: the plan names id %s' % (zone['id'], plan['id']))
    band = band_of(cfg, zone)
    if list(plan.get('level', [])) != list(band['level']):
        raise FrontierError('%s: plan level %s is not the band %s' % (zone['id'], plan.get('level'), band['level']))
    o = plan['origin']
    entry = dict(id=zone['id'], name=zone['name'], namePt=zone['namePt'], band=band['id'], level=list(band['level']),
                 origin=[o['x'], o['y'], o['z']], size=list(plan['size']), floors=plan['floors'], seed=plan['seed'],
                 plan='plans/%s.json' % zone['id'], sides={})
    otbm, raw = {}, {}
    for side in SIDES:
        res = run_side(job_def(plan, cfg, zone, side), side)
        bad = [p for p in res['problems'] if 'not in the palette' in p or 'arrival' in p or 'cannot be reached' in p]
        if bad:
            raise FrontierError('%s %s: %s' % (zone['id'], side, bad[0]))
        tiles = otbm_tiles(res, pal)
        data = PC.otbm_bytes(zone['name'], zone['id'], 'realm frontier, %s side' % side, tiles, zone['id'] + '-spawn.xml',
                             zone['id'] + '-house.xml')
        otbm[side], raw[side] = data, res
        entry['arrival'], entry['exit'] = res['arrival'], res['exit']
        entry['links'] = res['links']
        entry['sides'][side] = dict(chunk='%s.%s.otbm.xz' % (zone['id'], side), sha256=hashlib.sha256(data).hexdigest(),
                                    checksum=res['checksum'], tiles=len(tiles), walkable=len(res['walk']),
                                    problems=res['problems'],
                                    spawns=[dict(at=s['at'], monster=s['monster'], cells=spawn_cells(s, res['walk']))
                                            for s in res['spawns']])
    a, b = raw['sky'], raw['hell']
    if a['walk'] != b['walk'] or set(a['tiles']) != set(b['tiles']) or a['links'] != b['links'] \
            or [s['at'] for s in a['spawns']] != [s['at'] for s in b['spawns']]:
        raise FrontierError('%s: the two skins drew different layouts' % zone['id'])
    return dict(entry=entry, otbm=otbm, raw=raw)


def xz(data):
    return lzma.compress(data, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=9)


def read_chunk(name, folder=DIR):
    with lzma.open(os.path.join(folder, name), 'rb') as f:
        return f.read()


def load_manifest(path=MANIFEST):
    if not os.path.isfile(path):
        return None
    m = json.load(open(path, encoding='utf-8'))
    if m.get('schema') != SCHEMA:
        raise FrontierError('%s: schema %s, want %s' % (path, m.get('schema'), SCHEMA))
    return m


def manifest_text(zones, cfg=None):
    cfg = cfg or config()
    arrivals = {z['id']: z.get('arrival') for z in zones}
    rows = [dict(r, to=arrivals.get(r['zone'])) for r in cfg['teleports']['rows']]
    m = dict(schema=SCHEMA, pair=PAIR, note='Generated by server/tools/realm_frontier.py build --write. Do not edit.',
             stateFile=cfg['stateFile'], firstSide=cfg['firstSide'], spawntime=cfg['spawns']['spawntime'],
             teleports=dict(placed=cfg['teleports']['placed'], item=cfg['teleports'].get('item'), rows=rows), zones=zones)
    return json.dumps(m, indent=1, sort_keys=True) + '\n'


def build(write=False, only=None, log=print):
    """returns the number of files that differ from the committed ones (written with write=True)"""
    cfg = config()
    old = load_manifest() or dict(zones=[])
    old_rows = {z['id']: z for z in old['zones']}
    rows, changed = [], 0
    for zone in zone_rows(cfg):
        if only and zone['id'] not in only:
            if zone['id'] in old_rows:
                rows.append(old_rows[zone['id']])
            continue
        res = compile_zone(zone, cfg)
        rows.append(res['entry'])
        for side in SIDES:
            name = res['entry']['sides'][side]['chunk']
            path = os.path.join(DIR, name)
            have = read_chunk(name) if os.path.isfile(path) else None
            if have != res['otbm'][side]:
                changed += 1
                log('%s: %s' % (name, 'written' if write else 'differs'))
                if write:
                    with open(path + '.tmp', 'wb') as f:
                        f.write(xz(res['otbm'][side]))
                    os.replace(path + '.tmp', path)
        e = res['entry']
        log('%s: %d tiles, %d walkable, %d floor change(s), %d spawn point(s)' % (
            e['id'], e['sides']['sky']['tiles'], e['sides']['sky']['walkable'], len(e['links']), len(e['sides']['sky']['spawns'])))
    text = manifest_text(rows, cfg)
    have = open(MANIFEST, encoding='utf-8').read() if os.path.isfile(MANIFEST) else None
    if have != text:
        changed += 1
        log('manifest.json: %s' % ('written' if write else 'differs'))
        if write:
            with open(MANIFEST + '.tmp', 'w', encoding='utf-8', newline='') as f:
                f.write(text)
            os.replace(MANIFEST + '.tmp', MANIFEST)
    return changed


def main(argv):
    if not argv or argv[0] not in ('build', 'check'):
        print(__doc__)
        return 2
    try:
        if argv[0] == 'check':
            n = build(write=False)
            print('realm frontier: %s' % ('up to date' if n == 0 else '%d file(s) differ; run build --write' % n))
            return 1 if n else 0
        write = '--write' in argv[1:]
        only = [a for a in argv[1:] if not a.startswith('--')]
        n = build(write=write, only=only or None)
        print('realm frontier: %d file(s) %s' % (n, 'written' if write else 'would change'))
        return 0
    except FrontierError as e:
        print('refused: %s' % e)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
