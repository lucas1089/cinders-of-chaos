#!/usr/bin/env python3
"""Place the Realm War Frontier zones into the world map (O864 phase 2, docs/GUERRA_DOS_REINOS.md section 6).

usage: python3 -I server/tools/install_realm_frontier.py DATA_DIR [--write] [--swap] [--map FILE] [--state FILE] [--dir DIR]

The 9 zones of server/tools/areaplan/realm_frontier/ (manifest.json and the chunks <id>.sky.otbm.xz / <id>.hell.otbm.xz,
built by realm_frontier.py) each come in two versions with the same layout. The zone owner state the server writes
(DATA_DIR/<manifest stateFile>, default chaos_realmwar_frontier.json: {"zones": {"<id>": "sky" | "hell" | "neutral"}})
picks the version: sky or hell places that side; neutral, or a zone the file does not name, keeps the version already on
the map, and a zone not on the map yet gets the manifest's firstSide (sky). A missing state file is all neutral.

Each zone is in one of these states:
  todo     none of its tiles is on the map: the wanted version is placed (not with --swap)
  done     the map holds the wanted version byte for byte: nothing to do
  swap     the map holds the other version: the tiles that differ are written again (the owner changed)
  update   every tile is on the map but it is neither version byte for byte (edited by hand) and the state names a side:
           the tiles that differ from that side are written again (not with --swap: the weekly swap leaves it, logged)
  kept     edited by hand and neutral: left as it is (logged)
  refused  only some of its tiles are on the map, a house tile is in the way, two zones overlap or a chunk does not match
           the manifest: nothing is written for any zone
--swap is the weekly restart: only zones whose owner changed (state swap) are written. Each zone's spawn blocks in the
map's spawn file are tagged chaosfrontier="<id>" and hold the cast of the version on the map; every other block stays.
The map is written through install_content_areas.write_map, so map_write_guard.py proves before os.replace that only the
zone tiles differ (O512); the first write keeps <map>.otbm.bak. Dry run by default: without --write it reads the map and
writes nothing. Idempotent: a second run finds every zone done and writes nothing.

Gates of the command line (the Python run() has none): realmwar_config.lua `enabled = true` in DATA_DIR/scripts/chaos (a
missing file is off) and the recorded client pair at least client_pair.PAIR_LIBRARY_REALMS (98); else it says why and
exits 0 with nothing done. The teleport rows of the manifest (temples to the zones' arrivals) are data only: nothing
places them. Step `realmfrontier` of install_all.py: only with --only realmfrontier. Exit 0 on success, 1 on a refusal.
"""
import hashlib
import json
import lzma
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'map'))

import client_pair  # noqa: E402
import install_content_areas as I  # noqa: E402

DIR = os.path.join(HERE, 'areaplan', 'realm_frontier')
SCHEMA = 'chaos-realm-frontier/1'
SIDES = ('sky', 'hell')
TAG = 'chaosfrontier'
SWITCH = os.path.join('scripts', 'chaos', 'realmwar_config.lua')
SWITCH_RE = re.compile(r'^\s*enabled\s*=\s*(true|false)\b', re.M)


class FrontierError(I.InstallError):
    """a refusal; an InstallError, so the map write guard's refusal and this one read the same to a caller"""


# ------------------------------------------------------------------------------------------------ inputs
def realmwar_enabled(data_dir):
    """True only when DATA_DIR/scripts/chaos/realmwar_config.lua says `enabled = true` (its first enabled line);
    a missing or unreadable file is off"""
    path = os.path.join(data_dir, SWITCH)
    try:
        text = open(path, encoding='utf-8', errors='surrogateescape').read()
    except OSError:
        return False
    m = SWITCH_RE.search(text)
    return bool(m and m.group(1) == 'true')


def load_manifest(folder=DIR):
    path = os.path.join(folder, 'manifest.json')
    if not os.path.isfile(path):
        raise FrontierError('no manifest.json in %s (run realm_frontier.py build --write)' % folder)
    m = json.load(open(path, encoding='utf-8'))
    if m.get('schema') != SCHEMA:
        raise FrontierError('%s: schema %s, want %s' % (path, m.get('schema'), SCHEMA))
    if m.get('firstSide') not in SIDES:
        raise FrontierError('%s: firstSide %r is not sky or hell' % (path, m.get('firstSide')))
    return m


def zone_tiles(folder, zone, side):
    """{pos: tile} of one version, its OTBM held to the manifest's sha256"""
    import area_plan_compile as PC
    s = zone['sides'][side]
    with lzma.open(os.path.join(folder, s['chunk']), 'rb') as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != s['sha256']:
        raise FrontierError('%s: %s does not match the manifest (sha256); run realm_frontier.py build --write' % (zone['id'], s['chunk']))
    _h, tiles, problems = PC.read_otbm_full(data)
    if problems:
        raise FrontierError('%s: %s is not a planner OTBM: %s' % (zone['id'], s['chunk'], problems[0]))
    return tiles


def load_state(path, zone_ids):
    """{id: 'sky' | 'hell' | 'neutral'} for every zone; a missing file is all neutral"""
    out = {z: 'neutral' for z in zone_ids}
    if not path or not os.path.isfile(path):
        return out
    try:
        st = json.load(open(path, encoding='utf-8'))
    except ValueError as e:
        raise FrontierError('%s is not JSON: %s' % (path, e))
    zones = st.get('zones') if isinstance(st, dict) else None
    if not isinstance(zones, dict):
        raise FrontierError('%s has no "zones" object' % path)
    for zid, side in zones.items():
        if zid not in out:
            raise FrontierError('%s names an unknown zone %r' % (path, zid))
        if side not in SIDES + ('neutral',):
            raise FrontierError('%s: zone %s has owner %r (sky, hell or neutral)' % (path, zid, side))
        out[zid] = side
    return out


# ------------------------------------------------------------------------------------------------ states
def zone_state(data, zid, versions):
    """('todo' | 'sky' | 'hell' | 'mixed', ranges); raises FrontierError when part of the zone is on the map or a house
    tile is in the way. versions = {side: {pos: tile}} (both sides cover the same positions)"""
    pos = list(versions['sky'])
    houses, missing = set(), set()
    ranges = I.tile_ranges(data, pos, houses=houses, missing=missing)
    if houses:
        raise FrontierError('%s: %d house tile(s) in the way (first %d,%d,%d); move its origin' % ((zid, len(houses)) + sorted(houses)[0]))
    ranges = {p: ranges[p] for p in pos if p in ranges}
    if len(missing) == len(pos):
        return 'todo', ranges
    if missing:
        have = sorted(set(pos) - missing)
        raise FrontierError('%s: %d of its %d tiles land on tiles the map has (first %d,%d,%d); move its origin, or restore the '
                            'map from <map>.otbm.bak and install again' % ((zid, len(have), len(pos)) + have[0]))
    for side in SIDES:
        t = versions[side]
        if all(data[s:e + 1] == I.tile_node_bytes(p, t[p]) for p, (s, e) in ranges.items()):
            return side, ranges
    return 'mixed', ranges


def plan_zone(data, zid, versions, owner, first, swap):
    """(action, side to lay or None, tiles to write again) for one zone"""
    have, ranges = zone_state(data, zid, versions)
    want = owner if owner in SIDES else (have if have in SIDES else (first if have == 'todo' else None))
    if have == 'todo':
        return ('todo', want, sorted(versions[want])) if not swap else ('todo-skip', None, [])
    if have == want:
        return 'done', want, []
    if want is None:
        return 'kept', None, []
    if have == 'mixed' and swap:
        return 'kept', None, []
    t = versions[want]
    diff = [p for p, (s, e) in ranges.items() if data[s:e + 1] != I.tile_node_bytes(p, t[p])]
    return ('swap' if have in SIDES else 'update'), want, sorted(diff)


# ------------------------------------------------------------------------------------------------ spawns
def zone_blocks(zid, zone, side, spawntime):
    out = []
    for sp in zone['sides'][side]['spawns']:
        x, y, z = sp['at']
        lines = ['\t<spawn centerx="%d" centery="%d" centerz="%d" radius="1" %s="%s">\n' % (x, y, z, TAG, zid)]
        for dx, dy in sp['cells']:
            lines.append('\t\t<monster name="%s" x="%d" y="%d" z="%d" spawntime="%d" />\n' % (sp['monster'], dx, dy, z, spawntime))
        lines.append('\t</spawn>\n')
        out.append(''.join(lines))
    return out


def merge_spawns(text, wanted):
    """the spawn file with exactly the wanted blocks of each zone id of `wanted` ({id: [block]}); every other block stays.
    Returns (text, notes)"""
    notes, have = [], {}
    for b in I.SPAWN_RE.findall(text):
        m = re.search(r'\b%s="([^"]+)"' % TAG, b)
        if m:
            have.setdefault(m.group(1), []).append(b)
    add = []
    for zid in sorted(wanted):
        old = have.get(zid, [])
        if sorted(old) == sorted(wanted[zid]):
            continue
        for b in old:
            text = text.replace(b, '', 1)
        add.extend(wanted[zid])
        notes.append('%s: %d spawn block(s) %s' % (zid, len(wanted[zid]), 'written again' if old else 'added'))
    if add:
        cut = text.rfind('</spawns>')
        if cut < 0:
            raise FrontierError('the spawn file has no </spawns>')
        text = text[:cut] + ''.join(add) + text[cut:]
    return text, notes


# ------------------------------------------------------------------------------------------------ run
def default_map(data_dir):
    import patch_base_towns
    return patch_base_towns.map_path(data_dir)


def run(data_dir, write=False, swap=False, map_path=None, folder=DIR, state_path=None, log=print):
    """returns {id: action}; raises FrontierError on a refusal (nothing written then)"""
    man = load_manifest(folder)
    if map_path is None:
        map_path = default_map(data_dir)
    if not map_path or not os.path.isfile(map_path):
        raise FrontierError('no world map in %s/world' % data_dir)
    if state_path is None:
        state_path = os.path.join(data_dir, man['stateFile'])
    zones = man['zones']
    owners = load_state(state_path, [z['id'] for z in zones])
    data = open(map_path, 'rb').read()
    if data[:2] == b'\x1f\x8b':
        raise FrontierError('the world map is compressed; unpack it first')
    actions, new_tiles, remove, wanted, claimed = {}, {}, [], {}, set()
    for zone in zones:
        zid = zone['id']
        versions = {side: zone_tiles(folder, zone, side) for side in SIDES}
        if set(versions['sky']) != set(versions['hell']):
            raise FrontierError('%s: the two versions cover different tiles' % zid)
        if claimed & set(versions['sky']):
            raise FrontierError('%s overlaps another zone' % zid)
        claimed |= set(versions['sky'])
        action, side, tiles = plan_zone(data, zid, versions, owners[zid], man['firstSide'], swap)
        actions[zid] = action
        if action in ('todo', 'swap', 'update'):
            new_tiles.update({p: versions[side][p] for p in tiles})
            if action != 'todo':
                remove.extend(tiles)
        if side:
            wanted[zid] = zone_blocks(zid, zone, side, man['spawntime'])
        log('%s: %s%s (owner %s%s)' % (zid, action, ' ' + side if side else '', owners[zid],
                                       ', %d tile(s) to write' % len(tiles) if tiles else ''))
        if action == 'kept':
            log('WARNING: %s: the map holds neither version byte for byte (edited by hand?); left as it is' % zid)
    del data
    if new_tiles and write:
        bak = map_path + '.bak'
        if not os.path.exists(bak):
            shutil.copyfile(map_path, bak)
            log('backup %s' % bak)
        tmp_map = map_path + '.tmp'
        I.write_map(map_path, tmp_map, remove, new_tiles, log=log)  # the guard refuses: the map stays, the .tmp too
        os.replace(tmp_map, map_path)
        log('map: %d tile(s) added, %d replaced' % (len(new_tiles) - len(remove), len(remove)))
    elif new_tiles:
        log('map: would add %d tile(s), replace %d (dry run: --write writes)' % (len(new_tiles) - len(remove), len(remove)))
    sp = I.spawn_path(map_path)
    if sp:
        text = open(sp, encoding='latin-1').read()
        new, notes = merge_spawns(text, wanted)
        for n in notes:
            log('spawns: ' + n)
        if new != text:
            if write:
                with open(sp + '.tmp', 'w', encoding='latin-1', newline='') as f:
                    f.write(new)
                os.replace(sp + '.tmp', sp)
            log('spawns: %s %s' % ('written' if write else 'would write', sp))
    else:
        log('spawns: no spawn file next to the map; skipped')
    tp = man.get('teleports', {})
    if not tp.get('placed'):
        log('teleports: %d row(s) in the manifest, not placed (data only)' % len(tp.get('rows', [])))
    return actions


def gates(data_dir):
    """(ok, message) of the command line's gates: the realm war switch, then the client pair"""
    if not realmwar_enabled(data_dir):
        return False, 'realmfrontier: skipped, %s does not say enabled = true (the Realm War is off)' % os.path.join(data_dir, SWITCH)
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_LIBRARY_REALMS, 'realmfrontier')
    return ok, why


def main(argv):
    opts, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a in ('--write', '--swap'):
            opts[a[2:]] = True
        elif a in ('--map', '--state', '--dir'):
            if i + 1 >= len(argv):
                print('%s needs a value' % a)
                return 1
            opts[a[2:]] = argv[i + 1]
            i += 1
        elif a.startswith('-'):
            print(__doc__)
            return 1
        else:
            pos.append(a)
        i += 1
    if len(pos) != 1:
        print(__doc__)
        return 1
    ok, why = gates(pos[0])
    print(why)
    if not ok:
        return 0
    try:
        run(pos[0], write=opts.get('write', False), swap=opts.get('swap', False), map_path=opts.get('map'),
            folder=opts.get('dir', DIR), state_path=opts.get('state'))
    except I.InstallError as e:
        print('refused: %s' % e)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
