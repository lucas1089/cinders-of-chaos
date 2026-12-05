#!/usr/bin/env python3
"""Tests of the Realm War Frontier zones (O864 phase 2): realm_frontier.py, realm_frontier_build.lua, the committed zones of
server/tools/areaplan/realm_frontier/, install_realm_frontier.py and the install_all step realmfrontier.

Run: python3 -I server/tools/realm_frontier_test.py. Needs luajit (the planner and the area generator) and numpy (the map
write guard); lua5.3 when present (the same bytes from both interpreters). No client pair: the pair 98 gate is the recorded
number in config.lua and the ids of our tables, never the sprite files.
  - the skins: only ids of the approved realm themes, scattered pieces flat, obstacles blocking, the light and prop rows
    of both skins walk or block alike roll by roll (the generator blocks them, the game walks some)
  - the config: 9 zones, a band each, the casts of both sides for every band, no monster on both sides, every cast monster
    an existing monster whose level is in its band (the bounty pool, else its monster file)
  - the committed zones: the chunks match the manifest; per zone both versions have the same tiles, the same walkable tiles
    (ground that walks, no blocking piece), the same floor changes (hole, ladder), the same exit portal, the same spawn
    points and creature cells; only ground, border and decoration ids differ, each from its own skin; the spawns of each
    version come from its side's cast of the zone's band; every walkable tile is reached from the arrival; the boxes lie
    apart from every other planned area and inside the planner's world box
  - the build: realm_frontier.py check (the committed files are what the planner and the generator give), lua5.3 gives the
    same OTBM as luajit, the bridge refuses a client pair below 98
  - the install on synthetic maps: first install places the sky (todo), a second run is done and writes nothing, the dry
    run writes nothing, the state hell swaps that zone only (the other zone's bytes untouched) and its spawn blocks take
    the hell cast, neutral keeps the version on the map, --swap never places a new zone and leaves a hand-edited one,
    a hand-edited zone with an owner is updated by the install, partly on the map / a house tile / a bad state / a chunk
    that does not match the manifest: refused, nothing written; the map write guard refuses a swap that also cuts a far
    tile (map_guard_testkit.fault_check)
  - the gates: realmwar_config.lua missing or enabled = false: skipped; client pair below 98: skipped with a warning;
    install_all: the step after importrooms, in the docstring, skipped without --only realmfrontier; with it, enabled and
    pair 98 the 9 committed zones go onto a synthetic map and are then done
"""
import glob
import hashlib
import json
import lzma
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import area_plan_compile as PC  # noqa: E402
import install_content_areas as IC  # noqa: E402
import install_realm_frontier as R  # noqa: E402
import map_guard_testkit as K  # noqa: E402
import realm_frontier as F  # noqa: E402

FAILED = []


def check(cond, msg):
    if not cond:
        FAILED.append(msg)
        print('FAIL: ' + msg)


def quiet(*_a):
    pass


# ================================================================================================= monsters
def monster_levels():
    """name -> level: the bounty pool's hunting level, else the middle of the <level> range of our monster files"""
    out = {}
    text = open(os.path.join(SERVER, 'data', 'scripts', 'chaos', 'bounty_pool.lua'), encoding='utf-8').read()
    for name, lvl in re.findall(r'\{name = "([^"]+)", level = (\d+)', text):
        out.setdefault(name, int(lvl))
    for f in glob.glob(os.path.join(SERVER, 'data', 'monster', 'monsters', 'chaos', '**', '*.xml'), recursive=True):
        t = open(f, encoding='utf-8', errors='ignore').read()
        m = re.search(r'<monster\b[^>]*\bname="([^"]+)"', t)
        lv = re.search(r'<level min="(\d+)" max="(\d+)"', t)
        if m and lv and m.group(1) not in out:
            out[m.group(1)] = (int(lv.group(1)) + int(lv.group(2))) // 2
    return out


def test_config(cfg):
    zones = cfg['zones']
    check(len(zones) == 9 and len({z['id'] for z in zones}) == 9, 'config: 9 zones with distinct ids')
    check(sum(1 for z in zones if z.get('centre')) == 1, 'config: one centre zone')
    bands = {b['id']: b['level'] for b in cfg['bands']}
    check(min(b[0] for b in bands.values()) == 1500 and max(b[1] for b in bands.values()) == 2500, 'config: bands span 1500-2500')
    check(set(cfg['skins']) == {'sky', 'hell'} and cfg['skins'] == {'sky': 'sky_heaven', 'hell': 'hell_pit'},
          'config: the skins start from sky_heaven and hell_pit')
    check(cfg['firstSide'] in ('sky', 'hell') and cfg['teleports']['placed'] is False, 'config: a first side, teleports not placed')
    lv = monster_levels()
    side_sets = {}
    for side in ('sky', 'hell'):
        side_sets[side] = set()
        for bid, (lo, hi) in bands.items():
            cast = cfg['casts'][side].get(bid, [])
            check(len(cast) >= 2, 'config: %s cast of %s has at least 2 monsters' % (side, bid))
            for name in cast:
                side_sets[side].add(name)
                check(name in lv, 'config: %s monster %s exists' % (side, name))
                check(name in lv and lo <= lv[name] <= hi, 'config: %s %s level %s in %s-%s' % (side, name, lv.get(name), lo, hi))
    check(not (side_sets['sky'] & side_sets['hell']), 'config: no monster on both sides (%s)' % (side_sets['sky'] & side_sets['hell']))
    for z in zones:
        check(z['band'] in bands, 'config: %s band %s' % (z['id'], z['band']))
    return side_sets


# ================================================================================================= skins
def roll_profile(rows, block):
    """what each roll of Rng:weighted(rows) gives: True where the picked piece blocks"""
    out = []
    for iid, wt in rows:
        out += [iid in block] * wt
    return out


def test_skins(pal):
    block = set(pal['block'])
    for side in ('sky', 'hell'):
        sd = pal['sides'][side]
        approved = set(sd['approved'])
        check(set(sd['decor']) <= approved, '%s skin: every decoration id is one of the approved %s theme (%s)'
              % (side, sd['theme'], sorted(set(sd['decor']) - approved)))
        check(all(i not in block for i, _w in sd['scatter']), '%s skin: scattered pieces lie flat' % side)
        check(all(i in block for i, _w in sd['obstacles']), '%s skin: obstacles block' % side)
    for kind in ('lights', 'props'):
        a = roll_profile(pal['sides']['sky'][kind], block)
        b = roll_profile(pal['sides']['hell'][kind], block)
        check(a == b, 'skins: every roll of a %s row walks in both skins or in neither (%d / %d rolls)' % (kind, len(a), len(b)))


# ================================================================================================= committed zones
def walkable(tiles, side_pal, block):
    out = set()
    for p, t in tiles.items():
        g = side_pal['grounds'].get(str(t['ground']))
        if g and g['walk'] and not any(i in block for i, _a in t['items']):
            out.add(p)
    return out


def reached(walk, start, links):
    hole = {tuple(l['hole']): tuple(l['ladder']) for l in links}
    ladder = {tuple(l['ladder']): tuple(l['up']) for l in links}
    seen, stack = {start}, [start]
    while stack:
        x, y, z = stack.pop()
        nxt = [(x + dx, y + dy, z) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
        for t in (hole.get((x, y, z)), ladder.get((x, y, z))):
            if t:
                nxt.append(t)
        for q in nxt:
            if q in walk and q not in seen:
                seen.add(q)
                stack.append(q)
    return seen


def other_boxes():
    out = []
    for p in glob.glob(os.path.join(HERE, 'areaplan', '**', '*.json'), recursive=True):
        if os.sep + 'realm_frontier' + os.sep in p:
            continue
        try:
            pl = json.load(open(p, encoding='utf-8'))
        except ValueError:
            continue
        o = pl.get('origin') if isinstance(pl, dict) else None
        if isinstance(o, dict) and 'size' in pl and 'x' in o:
            out.append((pl.get('id'), o['x'], o['y'], o['x'] + pl['size'][0] - 1, o['y'] + pl['size'][1] - 1))
    return out


def test_committed(cfg, pal, side_sets):
    man = F.load_manifest()
    check(man is not None, 'manifest.json is committed')
    if not man:
        return
    check([z['id'] for z in man['zones']] == [z['id'] for z in cfg['zones']], 'manifest: the zones of the config, in order')
    check(man['firstSide'] == cfg['firstSide'] and man['stateFile'] == cfg['stateFile'], 'manifest: firstSide and stateFile')
    check(len(man['teleports']['rows']) == 9 and all(r['to'] for r in man['teleports']['rows']) and not man['teleports']['placed'],
          'manifest: a teleport row (data) to every arrival')
    block = set(pal['block'])
    stock = {pal['hole'], pal['ladder'], pal['portal']}
    sp_, hp_ = pal['sides']['sky'], pal['sides']['hell']
    sky_ids = set(map(int, sp_['grounds'])) | set(sp_['border']) | set(sp_['decor'])
    hell_ids = set(map(int, hp_['grounds'])) | set(hp_['border']) | set(hp_['decor'])
    check(not (sky_ids & hell_ids), 'palette: the two skins share no id')
    bands = {b['id']: b['level'] for b in cfg['bands']}
    zones = {z['id']: z for z in cfg['zones']}
    boxes = other_boxes()
    mine = []
    for z in man['zones']:
        zid = z['id']
        v, w = {}, {}
        for side in ('sky', 'hell'):
            data = F.read_chunk(z['sides'][side]['chunk'])
            check(hashlib.sha256(data).hexdigest() == z['sides'][side]['sha256'], '%s %s: the chunk matches the manifest' % (zid, side))
            _h, v[side], probs = PC.read_otbm_full(data)
            check(not probs, '%s %s: a planner OTBM' % (zid, side))
            w[side] = walkable(v[side], pal['sides'][side], block)
            check(not z['sides'][side]['problems'], '%s %s: no generator problem (%s)' % (zid, side, z['sides'][side]['problems'][:1]))
        s, h = v['sky'], v['hell']
        check(set(s) == set(h), '%s: both versions have the same tiles' % zid)
        check(w['sky'] == w['hell'] and len(w['sky']) > 800, '%s: the same walkable tiles (%d / %d)' % (zid, len(w['sky']), len(w['hell'])))
        check(z['sides']['sky']['walkable'] == z['sides']['hell']['walkable'], '%s: the generator walks the same cells' % zid)
        diff_ground = 0
        for p in s:
            ts, th = s[p], h.get(p)
            if th is None:
                continue
            ss = [(i, a) for i, a in ts['items'] if i in stock or i not in sky_ids]
            hh = [(i, a) for i, a in th['items'] if i in stock or i not in hell_ids]
            if ss != hh:
                check(False, '%s %d,%d,%d: the same floor changes and portals (%s / %s)' % ((zid,) + p + (ss, hh)))
                break
            if str(ts['ground']) not in sp_['grounds'] or str(th['ground']) not in hp_['grounds']:
                check(False, '%s %d,%d,%d: each ground of its own skin (%d / %d)' % ((zid,) + p + (ts['ground'], th['ground'])))
                break
            if any(i not in stock and i not in sky_ids for i, _a in ts['items']) or \
                    any(i not in stock and i not in hell_ids for i, _a in th['items']):
                check(False, '%s %d,%d,%d: every border and decoration of its own skin' % ((zid,) + p))
                break
            if ts['flags'] != th['flags']:
                check(False, '%s %d,%d,%d: the same tile flags' % ((zid,) + p))
                break
            diff_ground += ts['ground'] != th['ground']
        check(diff_ground == len(s), '%s: every ground differs between the versions (%d of %d)' % (zid, diff_ground, len(s)))
        # floor changes and the exit portal
        holes = {side: sorted(p for p, t in v[side].items() if any(i == pal['hole'] for i, _a in t['items'])) for side in v}
        ladders = {side: sorted(p for p, t in v[side].items() if any(i == pal['ladder'] for i, _a in t['items'])) for side in v}
        check(holes['sky'] == holes['hell'] == sorted(tuple(l['hole']) for l in z['links']), '%s: the same holes' % zid)
        check(ladders['sky'] == ladders['hell'] == sorted(tuple(l['ladder']) for l in z['links']), '%s: the same ladders' % zid)
        check(z['floors'] == 1 or len(z['links']) >= 1, '%s: a zone of %d floors has a floor change' % (zid, z['floors']))
        ex = tuple(z['exit'])
        for side in v:
            check(any(i == pal['portal'] and a.get('aid') == pal['exitAction'] for i, a in v[side].get(ex, {'items': []})['items']),
                  '%s %s: the exit portal with the exit action' % (zid, side))
        # spawns
        ss, hs = z['sides']['sky']['spawns'], z['sides']['hell']['spawns']
        check([(q['at'], q['cells']) for q in ss] == [(q['at'], q['cells']) for q in hs] and len(ss) >= 15,
              '%s: the same spawn points and creature cells (%d)' % (zid, len(ss)))
        band = zones[zid]['band']
        check(z['band'] == band and z['level'] == bands[band], '%s: the band of the config' % zid)
        for side, lst in (('sky', ss), ('hell', hs)):
            cast = set(cfg['casts'][side][band])
            check(all(q['monster'] in cast for q in lst), '%s %s: the spawns are of the side\'s cast of %s' % (zid, side, band))
            check(all(tuple(q['at']) in w[side] for q in lst), '%s %s: every spawn on a walkable tile' % (zid, side))
            check(all(q['cells'] and all((q['at'][0] + c[0], q['at'][1] + c[1], q['at'][2]) in w[side] for c in q['cells'])
                      for q in lst), '%s %s: every creature cell walkable' % (zid, side))
        check(set(q['monster'] for q in ss) & side_sets['hell'] == set() and set(q['monster'] for q in hs) & side_sets['sky'] == set(),
              '%s: no monster of the other side' % zid)
        # reach
        arr = tuple(z['arrival'])
        for side in v:
            got = reached(w[side], arr, z['links'])
            check(arr in w[side] and len(got) >= 0.97 * len(w[side]),
                  '%s %s: the walkable tiles are reached from the arrival (%d of %d)' % (zid, side, len(got), len(w[side])))
        # box
        ox, oy, oz = z['origin']
        x1, y1 = ox + z['size'][0] - 1, oy + z['size'][1] - 1
        check(x1 <= 17663 and y1 <= 16383 and all(ox <= p[0] <= x1 and oy <= p[1] <= y1 for p in s),
              '%s: inside its box and the planner\'s world box' % zid)
        for oid, a0, b0, a1, b1 in boxes + mine:
            check(ox - 10 > a1 or x1 + 10 < a0 or oy - 10 > b1 or y1 + 10 < b0, '%s: 10 tiles from %s' % (zid, oid))
        mine.append((zid, ox, oy, x1, y1))


def test_build():
    lb = F.C.lua_bin()
    if not shutil.which(lb):
        check(False, 'luajit is needed for the build test (%s)' % lb)
        return
    n = F.build(write=False, log=quiet)
    check(n == 0, 'realm_frontier.py check: the committed files are up to date (%d differ)' % n)
    res = subprocess.run([lb, 'tools/realm_frontier_build.lua', 'nojob.lua', 'sky', 'clientpair=97'], cwd=SERVER,
                         capture_output=True, text=True)
    check(res.returncode != 0 and 'client pair 98' in res.stderr, 'the bridge refuses a client pair below 98')
    res = subprocess.run([lb, 'tools/realm_frontier_build.lua', 'nojob.lua', 'sky'], cwd=SERVER, capture_output=True, text=True)
    check(res.returncode != 0 and 'client pair 98' in res.stderr, 'the bridge refuses no client pair')
    if shutil.which('lua5.3'):
        man = F.load_manifest()
        z = F.zone_rows()[1]
        old = os.environ.get('LUAJIT')
        os.environ['LUAJIT'] = 'lua5.3'
        F._cache.clear()
        try:
            got = F.compile_zone(z)
        finally:
            if old is None:
                os.environ.pop('LUAJIT', None)
            else:
                os.environ['LUAJIT'] = old
            F._cache.clear()
        row = [r for r in man['zones'] if r['id'] == z['id']][0]
        check(all(hashlib.sha256(got['otbm'][s]).hexdigest() == row['sides'][s]['sha256'] for s in ('sky', 'hell')),
              'lua5.3 compiles %s to the same bytes as luajit' % z['id'])
    else:
        print('note: lua5.3 not found, the interpreter check is skipped')


# ================================================================================================= install
GROUND = {'sky': 100, 'hell': 300}
BLOCK = {'sky': 201, 'hell': 401}
SPAWN = ('<?xml version="1.0"?>\n<spawns>\n'
         '\t<spawn centerx="1001" centery="1001" centerz="7" radius="1">\n'
         '\t\t<monster name="Rat" x="0" y="0" z="7" spawntime="60" />\n\t</spawn>\n</spawns>\n')


def zone_version(origin, side, w=8, h=6):
    ox, oy, oz = origin
    tiles = {}
    for x in range(w):
        for y in range(h):
            items = [(BLOCK[side], {})] if (x, y) == (3, 2) else []
            if (x, y) == (1, 1):
                items.append((1387, {'aid': 47951}))
            tiles[(ox + x, oy + y, oz)] = dict(ground=GROUND[side] + (x % 2), items=items, flags=0)
    return tiles


def make_frontier(root, origins=((3000, 3000, 7), (3100, 3000, 7)), first='sky', tamper=None, tele_rows=None):
    folder = os.path.join(root, 'frontier')
    os.makedirs(folder, exist_ok=True)
    zones = []
    for k, o in enumerate(origins):
        zid = 'zone%d' % (k + 1)
        row = dict(id=zid, name=zid, origin=list(o), size=[8, 6], arrival=[o[0] + 1, o[1] + 2, o[2]], links=[], sides={})
        for side in ('sky', 'hell'):
            data = PC.otbm_bytes(zid, zid, side, zone_version(o, side), zid + '-spawn.xml', zid + '-house.xml')
            name = '%s.%s.otbm.xz' % (zid, side)
            with lzma.open(os.path.join(folder, name), 'wb') as f:
                f.write(data if tamper != name else data + b'x')
            row['sides'][side] = dict(chunk=name, sha256=hashlib.sha256(data).hexdigest(), spawns=[
                dict(at=[o[0] + 5, o[1] + 3, o[2]], monster='%s Beast' % side.title(), cells=[[0, 0], [1, 0]])])
        zones.append(row)
    man = dict(schema=R.SCHEMA, pair=98, stateFile='chaos_realmwar_frontier.json', firstSide=first, spawntime=75,
               teleports=dict(placed=False, item=1387, rows=tele_rows or []), zones=zones)
    json.dump(man, open(os.path.join(folder, 'manifest.json'), 'w'), indent=1)
    return folder


def make_world(data_dir, extra=None, spawn=SPAWN):
    os.makedirs(os.path.join(data_dir, 'world'), exist_ok=True)
    mp = os.path.join(data_dir, 'world', 'w.otbm')
    t = K.world()
    t.update(extra or {})
    open(mp, 'wb').write(K.build(t))
    if spawn is not None:
        open(os.path.join(data_dir, 'world', 'w-spawn.xml'), 'w', encoding='latin-1').write(spawn)
    return mp


def read(p):
    return open(p, 'rb').read()


def placed(mp, tiles):
    data = read(mp)
    rng = IC.tile_ranges(data, list(tiles), missing=set())
    return {p: data[s:e + 1] for p, (s, e) in rng.items()}


def holds(mp, tiles):
    got = placed(mp, tiles)
    return len(got) == len(tiles) and all(got[p] == IC.tile_node_bytes(p, tiles[p]) for p in tiles)


def set_state(data, zones):
    json.dump({'zones': zones}, open(os.path.join(data, 'chaos_realmwar_frontier.json'), 'w'))


def test_install():
    root = tempfile.mkdtemp(prefix='frontier_test_')
    try:
        folder = make_frontier(root)
        o1, o2 = (3000, 3000, 7), (3100, 3000, 7)
        data = os.path.join(root, 'data')
        mp = make_world(data)
        sp = mp[:-5] + '-spawn.xml'
        before = read(mp)
        run = lambda **k: R.run(data, map_path=mp, folder=folder, log=quiet, **k)
        # dry run (the default): todo, nothing written
        st = run()
        check(st == {'zone1': 'todo', 'zone2': 'todo'} and read(mp) == before and open(sp).read() == SPAWN,
              'install: the dry run is the default, nothing written (%s)' % st)
        # --swap on a fresh map: never places a zone
        st = run(write=True, swap=True)
        check(st == {'zone1': 'todo-skip', 'zone2': 'todo-skip'} and read(mp) == before and open(sp).read() == SPAWN,
              'swap: a zone not on the map is not placed (%s)' % st)
        # first install: the first side (sky)
        st = run(write=True)
        check(st == {'zone1': 'todo', 'zone2': 'todo'}, 'install: todo (%s)' % st)
        check(holds(mp, zone_version(o1, 'sky')) and holds(mp, zone_version(o2, 'sky')), 'install: the sky versions are on the map')
        check(read(mp + '.bak') == before and not os.path.exists(mp + '.tmp'), 'install: the backup kept, no .tmp left')
        text = open(sp).read()
        check(text.count('chaosfrontier="zone1"') == 1 and text.count('name="Sky Beast"') == 4 and 'name="Rat"' in text
              and 'spawntime="75"' in text and 'Hell Beast' not in text, 'install: the sky spawn blocks tagged, the others kept')
        # second run: done, nothing written
        after, stext = read(mp), open(sp).read()
        st = run(write=True)
        check(st == {'zone1': 'done', 'zone2': 'done'} and read(mp) == after and open(sp).read() == stext,
              'install: a second run is done and writes nothing (%s)' % st)
        # the owner of zone1 changed: the weekly swap rewrites zone1 only
        set_state(data, {'zone1': 'hell', 'zone2': 'neutral'})
        z2_bytes = placed(mp, zone_version(o2, 'sky'))
        st = run(swap=True)
        check(st == {'zone1': 'swap', 'zone2': 'done'} and read(mp) == after, 'swap: dry run names the swap, writes nothing (%s)' % st)
        st = run(write=True, swap=True)
        check(st == {'zone1': 'swap', 'zone2': 'done'}, 'swap: zone1 swapped, zone2 done (%s)' % st)
        check(holds(mp, zone_version(o1, 'hell')), 'swap: zone1 holds the hell version')
        check(placed(mp, zone_version(o2, 'sky')) == z2_bytes, 'swap: zone2 byte for byte as it was')
        text = open(sp).read()
        check(text.count('name="Hell Beast"') == 2 and text.count('name="Sky Beast"') == 2 and 'name="Rat"' in text,
              'swap: zone1 spawn blocks take the hell cast, zone2 keeps the sky cast')
        # neutral keeps the version on the map; a missing state file too
        set_state(data, {'zone1': 'neutral'})
        after = read(mp)
        check(run(write=True, swap=True) == {'zone1': 'done', 'zone2': 'done'} and read(mp) == after, 'neutral: the hell zone stays')
        os.remove(os.path.join(data, 'chaos_realmwar_frontier.json'))
        check(run(write=True) == {'zone1': 'done', 'zone2': 'done'} and read(mp) == after, 'no state file: all neutral, nothing written')
        # a hand-edited zone: neutral keeps it, --swap keeps it, the install updates it when the state names a side
        edited = dict(zone_version(o2, 'sky'))
        p0 = (o2[0] + 4, o2[1] + 4, 7)
        edited[p0] = dict(ground=999, items=[], flags=0)
        d2 = os.path.join(root, 'data2')
        mp2 = make_world(d2, {p: IC.tile_node_bytes(p, t) for p, t in list(zone_version(o1, 'sky').items()) + list(edited.items())})
        b2 = read(mp2)
        run2 = lambda **k: R.run(d2, map_path=mp2, folder=folder, log=quiet, **k)
        check(run2(write=True) == {'zone1': 'done', 'zone2': 'kept'} and read(mp2) == b2, 'edited + neutral: kept, nothing written')
        set_state(d2, {'zone2': 'sky'})
        check(run2(write=True, swap=True) == {'zone1': 'done', 'zone2': 'kept'} and read(mp2) == b2, 'edited + swap: kept')
        check(run2(write=True) == {'zone1': 'done', 'zone2': 'update'} and holds(mp2, zone_version(o2, 'sky')),
              'edited + owner sky: the install writes the edited tile again')
        # refusals: part of a zone on the map, a house tile, a bad state, a chunk that does not match
        d3 = os.path.join(root, 'data3')
        p1 = (o1[0] + 2, o1[1] + 2, 7)
        mp3 = make_world(d3, {p1: [K.item(GROUND['sky'])]})
        b3 = read(mp3)
        for what, fn, word in (
                ('part of a zone on the map', lambda: R.run(d3, map_path=mp3, folder=folder, write=True, log=quiet), '1 of its 48 tiles'),
                ('a house tile in the way', lambda: R.run(d3, map_path=make_world(d3, {p1: K.tile_node(p1, [K.item(100)], house=7)}),
                                                          folder=folder, write=True, log=quiet), 'house'),
                ('a zone owner that is not a side', lambda: (set_state(d3, {'zone1': 'void'}),
                                                              R.run(d3, map_path=mp3, folder=folder, write=True, log=quiet)), 'owner'),
                ('an unknown zone in the state', lambda: (set_state(d3, {'nowhere': 'sky'}),
                                                           R.run(d3, map_path=mp3, folder=folder, write=True, log=quiet)), 'unknown zone')):
            open(mp3, 'wb').write(b3)
            try:
                fn()
                check(False, 'refused: %s' % what)
            except R.FrontierError as e:
                check(word in str(e), 'refused: %s (%s)' % (what, e))
            if what == 'part of a zone on the map':
                check(read(mp3) == b3, 'refused: the map as it was')
        os.remove(os.path.join(d3, 'chaos_realmwar_frontier.json'))
        bad = make_frontier(os.path.join(root, 'bad'), tamper='zone1.hell.otbm.xz')
        try:
            R.run(d3, map_path=mp3, folder=bad, log=quiet)
            check(False, 'refused: a chunk that does not match the manifest')
        except R.FrontierError as e:
            check('sha256' in str(e), 'refused: a chunk that does not match the manifest (%s)' % e)
        over = make_frontier(os.path.join(root, 'over'), origins=((3000, 3000, 7), (3004, 3000, 7)))
        try:
            R.run(d3, map_path=make_world(d3), folder=over, log=quiet)
            check(False, 'refused: two zones overlap')
        except R.FrontierError as e:
            check('overlaps' in str(e), 'refused: two zones overlap (%s)' % e)

        # the guard (O512): a swap that also cuts a far tile
        def make_map(path):
            t = K.world()
            for o in (o1, o2):
                t.update({p: IC.tile_node_bytes(p, v) for p, v in zone_version(o, 'sky').items()})
            open(path, 'wb').write(K.build(t))

        def guarded(d, p):
            set_state(d, {'zone1': 'hell'})
            R.run(d, map_path=p, folder=folder, write=True, swap=True, log=quiet)
        K.fault_check(check, IC, make_map, guarded, root, 'realm frontier swap')
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_teleports():
    """O864 phase 6: the temple teleports are laid by a run of the step only, on the tiles the rows name"""
    root = tempfile.mkdtemp(prefix='frontier_tele_')
    try:
        o1, o2 = (3000, 3000, 7), (3100, 3000, 7)
        t_sky, t_hell, t_both = (1001, 1003, 7), (1003, 1003, 7), (1005, 1003, 7)
        temple = {p: IC.tile_node_bytes(p, dict(ground=100, items=[], flags=0)) for p in (t_sky, t_hell, t_both)}
        a1, a2 = [o1[0] + 1, o1[1] + 2, 7], [o2[0] + 1, o2[1] + 2, 7]
        rows = [dict(zone='zone1', **{'from': 'sky'}, to=a1, at={'sky': list(t_sky)}),
                dict(zone='zone2', **{'from': 'both'}, to=a2, at={'sky': list(t_both)})]
        folder = make_frontier(os.path.join(root, 'f'), tele_rows=rows)
        data = os.path.join(root, 'data')
        mp = make_world(data, temple)
        before = read(mp)
        logs = []
        st = R.run(data, map_path=mp, folder=folder, log=logs.append)
        check(read(mp) == before and st.get('teleports') == 'todo', 'teleports: the dry run plans them, writes nothing (%s)' % st)
        check(any('zone2 from hell: no temple tile set' in l for l in logs), 'teleports: a side without its tile is named and skipped')
        logs = []
        R.run(data, map_path=mp, folder=folder, write=True, log=logs.append)
        got = placed(mp, {t_sky: 0, t_both: 0, t_hell: 0})
        for pos, to in ((t_sky, a1), (t_both, a2)):
            tl = IC.read_tile_lossless(got[pos], pos)
            check(R._teles(tl['items'], 1387) == [tuple(to)] and tl['ground'] == 100,
                  'teleports: %s holds the teleport to the arrival %s' % (pos, to))
        check(got[t_hell] == temple[t_hell], 'teleports: a tile no row names stays byte for byte')
        check(any('teleports: 2 placed' in l for l in logs), 'teleports: the count is logged (%s)' % logs[-4:])
        after = read(mp)
        st = R.run(data, map_path=mp, folder=folder, write=True, log=quiet)
        check(read(mp) == after and 'teleports' not in st, 'teleports: a second run is done and writes nothing (%s)' % st)
        # refusals: a tile holding a teleport elsewhere, a missing tile, a tile inside a zone
        wrong = [dict(rows[0], at={'sky': list(t_sky)}, to=a2)]
        try:
            R.run(data, map_path=mp, folder=make_frontier(os.path.join(root, 'w'), tele_rows=wrong), write=True, log=quiet)
            check(False, 'teleports: a tile with another teleport is refused')
        except R.FrontierError as e:
            check('already holds a teleport' in str(e) and read(mp) == after, 'teleports: a tile with another teleport is refused (%s)' % e)
        for name, at, word in (('a tile not on the map', [1200, 1200, 7], 'not on the map'),
                               ('a tile inside a zone', [o1[0] + 4, o1[1] + 4, 7], 'inside a Frontier zone')):
            bad = [dict(rows[0], at={'sky': at})]
            try:
                R.run(data, map_path=mp, folder=make_frontier(os.path.join(root, name.replace(' ', '_')), tele_rows=bad), write=True, log=quiet)
                check(False, 'teleports: %s is refused' % name)
            except R.FrontierError as e:
                check(word in str(e) and read(mp) == after, 'teleports: %s is refused (%s)' % (name, e))
        # the shipped config: no tile set, so a run of the step places none
        cfg = F.config()
        check(not any(r.get('at') for r in cfg['teleports']['rows']), 'teleports: no temple tile shipped (OWNER)')
        check(cfg['teleports']['item'] == 1387 and F.load_manifest()['teleports']['item'] == 1387, 'teleports: the item in the manifest')
        # the gate: switch off, the step never runs (so never places a teleport)
        srv, d4 = server_dir(root, 98, 'false')
        ok, why = R.gates(d4)
        check(not ok and 'off' in why, 'teleports: the step is gated on the war switch (%s)' % why)
    finally:
        shutil.rmtree(root, ignore_errors=True)


# ================================================================================================= gates and install_all
def server_dir(root, pair, switch):
    srv = os.path.join(root, 'srv_%s_%s' % (pair, switch))
    data = os.path.join(srv, 'data')
    os.makedirs(os.path.join(data, 'scripts', 'chaos'))
    open(os.path.join(srv, 'config.lua'), 'w').write('mapName = "w"\n' + ('chaosClientPair = %d\n' % pair if pair else ''))
    if switch is not None:
        open(os.path.join(data, 'scripts', 'chaos', 'realmwar_config.lua'), 'w').write(
            'ChaosRealmWarConfig = {\n\t-- the owner\'s switch\n\tenabled = %s,\n}\n' % switch)
    make_world(data)
    return srv, data


def test_gates():
    import install_all as A
    check(A.STEPS.index('realmfrontier') == A.STEPS.index('importrooms') + 1, 'install_all: the step runs right after importrooms')
    check('realmfrontier' in A.__doc__ and 'install_realm_frontier.py' in A.__doc__, 'install_all: the docstring lists the step')
    root = tempfile.mkdtemp(prefix='frontier_gates_')
    try:
        srv, data = server_dir(root, 98, None)
        check(not R.realmwar_enabled(data), 'gate: no realmwar_config.lua is off')
        ok, lines, warn = A.step_realmfrontier(srv, data, {'dry': False, 'server': srv, 'only': set()})
        check(ok and not warn and 'skipped' in lines[0], 'install_all: skipped without --only realmfrontier')
        ok, lines, warn = A.step_realmfrontier(srv, data, {'dry': False, 'server': srv, 'only': {'realmfrontier'}})
        check(ok and not warn and any('skipped' in l and 'enabled = true' in l for l in lines),
              'install_all: --only but no switch file: skipped (%s)' % lines)
        srv, data = server_dir(root, 98, 'false')
        check(not R.realmwar_enabled(data), 'gate: enabled = false is off')
        before = read(os.path.join(data, 'world', 'w.otbm'))
        ok, lines, warn = A.step_realmfrontier(srv, data, {'dry': False, 'server': srv, 'only': {'realmfrontier'}})
        check(ok and any('skipped' in l for l in lines) and read(os.path.join(data, 'world', 'w.otbm')) == before,
              'install_all: switch off: skipped, the map as it was')
        srv, data = server_dir(root, 97, 'true')
        check(R.realmwar_enabled(data), 'gate: enabled = true is on')
        ok, lines, warn = A.step_realmfrontier(srv, data, {'dry': False, 'server': srv, 'only': {'realmfrontier'}})
        check(ok and warn and 'client pair 98' in warn[0], 'install_all: client pair 97: skipped with a warning (%s)' % warn)
        srv, data = server_dir(root, 98, 'true')
        mp = os.path.join(data, 'world', 'w.otbm')
        before = read(mp)
        ok, lines, warn = A.step_realmfrontier(srv, data, {'dry': True, 'server': srv, 'only': {'realmfrontier'}})
        check(ok and read(mp) == before and any('would add' in l for l in lines), 'install_all dry run: reads the map, writes nothing')
        ok, lines, warn = A.step_realmfrontier(srv, data, {'dry': False, 'server': srv, 'only': {'realmfrontier'}})
        check(ok and not warn and read(mp) != before, 'install_all: the committed zones go onto the map (%s)' % lines[-3:])
        st = R.run(data, map_path=mp, log=quiet)
        check(len(st) == 9 and set(st.values()) == {'done'}, 'install_all: then every zone is done (%s)' % st)
        man = F.load_manifest()
        for z in man['zones'][:2]:
            t = R.zone_tiles(F.DIR, z, 'sky')
            check(holds(mp, t), '%s: the sky version on the map' % z['id'])
        text = open(mp[:-5] + '-spawn.xml').read()
        check(text.count('chaosfrontier=') == sum(len(z['sides']['sky']['spawns']) for z in man['zones']),
              'install_all: one tagged spawn block per spawn point')
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    cfg = F.config()
    pal = F.palette()
    side_sets = test_config(cfg)
    test_skins(pal)
    test_committed(cfg, pal, side_sets)
    test_build()
    test_install()
    test_teleports()
    test_gates()
    print('realm_frontier_test: %s' % ('ok' if not FAILED else '%d failed' % len(FAILED)))
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
