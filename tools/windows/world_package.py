#!/usr/bin/env python3
"""Finalize a packaged server folder after install_all.py installs a generated world.

Used by tools/windows/prepare_server.sh (and .github/workflows/windows-package.yml):
  python3 -I tools/windows/world_package.py finalize SERVER_DIR

Actions when data/world/chaos_world.json names config.lua's mapName:
  1. Reads the world's first city/town (id, name, temple x/y/z) from <id>-campaign.json (or <id>.json towns).
  2. Updates the packaged copy SERVER_DIR/sql-setup/*-test_accounts.sql so the local test characters spawn at that
     temple instead of the base map's Cinderhold (2, 32369, 32241, 7). The repo's tools/windows/test_accounts.sql is
     never touched.
  3. Removes the unused previous_map .otbm (and its -spawn.xml / -house.xml) and SERVER_DIR/world-backups/ so
     data/world/ holds exactly one .otbm file (required by open-map-editor.bat and the MapFiles/MapEditor packages).

Exit status: 0 done, 1 refused/error, 2 usage. Standard library only.
"""
import json
import os
import re
import shutil
import sys

PLAIN_ID = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.-]*$')
MAPNAME = re.compile(r'^\s*mapName\s*=\s*"([^"]*)"', re.M)
BASE_SPAWN = re.compile(r'\b2, 32369, 32241, 7, 0\b')
MARKER_NAME = 'chaos_world.json'


class PackageWorldError(Exception):
    pass


def _read_json(path):
    if not os.path.isfile(path):
        return None
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _pos(val):
    if isinstance(val, (list, tuple)) and len(val) == 3 and all(isinstance(c, int) and not isinstance(c, bool) for c in val):
        return tuple(val)
    if isinstance(val, dict) and all(isinstance(val.get(k), int) and not isinstance(val.get(k), bool) for k in 'xyz'):
        return val['x'], val['y'], val['z']
    return None


def map_name(server_dir):
    cfg = os.path.join(server_dir, 'config.lua')
    if not os.path.isfile(cfg):
        raise PackageWorldError('config.lua missing in %s' % server_dir)
    with open(cfg, encoding='latin-1') as f:
        m = MAPNAME.search(f.read())
    if not m:
        raise PackageWorldError('config.lua has no plain mapName = "..." line')
    return m.group(1)


def first_town(manifest, campaign=None):
    """Return (town_id, name, (x, y, z)) for the world's starting temple."""
    if isinstance(campaign, dict):
        for city in campaign.get('cities') or []:
            if not isinstance(city, dict):
                continue
            tid = city.get('town')
            at = _pos(city.get('temple'))
            if isinstance(tid, int) and not isinstance(tid, bool) and tid > 0 and at:
                return tid, str(city.get('name') or ''), at
    if isinstance(manifest, dict):
        for town in manifest.get('towns') or []:
            if not isinstance(town, dict):
                continue
            tid = town.get('id')
            at = _pos(town.get('temple'))
            if isinstance(tid, int) and not isinstance(tid, bool) and tid > 0 and at:
                return tid, str(town.get('name') or ''), at
    raise PackageWorldError('world manifest has no town with a valid id and temple')


def update_test_accounts(server_dir, town_id, town_name, temple):
    sql_dir = os.path.join(server_dir, 'sql-setup')
    if not os.path.isdir(sql_dir):
        raise PackageWorldError('sql-setup/ missing in %s' % server_dir)
    matches = sorted(f for f in os.listdir(sql_dir) if f.endswith('-test_accounts.sql'))
    if len(matches) != 1:
        raise PackageWorldError('expected one *-test_accounts.sql in sql-setup/, found %d' % len(matches))
    path = os.path.join(sql_dir, matches[0])
    with open(path, encoding='utf-8') as f:
        text = f.read()
    x, y, z = temple
    repl = '%d, %d, %d, %d, 0' % (town_id, x, y, z)
    new_text, count = BASE_SPAWN.subn(repl, text)
    if count != 2:
        raise PackageWorldError('%s: expected 2 base spawn rows to update, found %d' % (matches[0], count))
    note = '-- Packaged for generated world town %d (%s): temple %d, %d, %d.\n' % (
        town_id, town_name or 'unnamed', x, y, z
    )
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(note + new_text)
    return path


def cleanup_previous_map(server_dir, active_id, prev_id):
    wdir = os.path.join(server_dir, 'data', 'world')
    removed = []
    if isinstance(prev_id, str) and prev_id != active_id and PLAIN_ID.match(prev_id):
        for suffix in ('.otbm', '-spawn.xml', '-house.xml'):
            cand = os.path.join(wdir, prev_id + suffix)
            if os.path.isfile(cand):
                os.remove(cand)
                removed.append(prev_id + suffix)
    bak = os.path.join(server_dir, 'world-backups')
    if os.path.isdir(bak):
        shutil.rmtree(bak)
        removed.append('world-backups/')
    otbms = sorted(f for f in os.listdir(wdir) if f.endswith('.otbm'))
    if otbms != [active_id + '.otbm']:
        raise PackageWorldError('data/world/ must hold only %s.otbm, found %s' % (active_id, otbms))
    return removed


def finalize(server_dir):
    wdir = os.path.join(server_dir, 'data', 'world')
    marker = _read_json(os.path.join(wdir, MARKER_NAME))
    if not marker or not str(marker.get('schema', '')).startswith('chaos-world-install/'):
        raise PackageWorldError('no generated world marker %s in %s' % (MARKER_NAME, wdir))
    wid = marker.get('world')
    if not isinstance(wid, str) or not PLAIN_ID.match(wid):
        raise PackageWorldError('invalid world id in %s: %r' % (MARKER_NAME, wid))
    cur = map_name(server_dir)
    if cur != wid:
        raise PackageWorldError('config.lua mapName is %r, marker expects %r' % (cur, wid))
    manifest = _read_json(os.path.join(wdir, wid + '.json'))
    if not isinstance(manifest, dict):
        raise PackageWorldError('missing world manifest %s.json' % wid)
    campaign = _read_json(os.path.join(wdir, wid + '-campaign.json'))
    if campaign is None and isinstance(manifest.get('campaign'), dict):
        campaign = manifest['campaign']
    town_id, town_name, temple = first_town(manifest, campaign)
    sql_path = update_test_accounts(server_dir, town_id, town_name, temple)
    removed = cleanup_previous_map(server_dir, wid, marker.get('previous_map'))
    return {
        'world': wid,
        'town_id': town_id,
        'town_name': town_name,
        'temple': temple,
        'sql_file': os.path.basename(sql_path),
        'removed': removed,
    }


def main(argv):
    if len(argv) != 2 or argv[0] != 'finalize':
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        res = finalize(argv[1])
    except PackageWorldError as e:
        print('ERROR: %s' % e, file=sys.stderr)
        return 1
    x, y, z = res['temple']
    print('world=%s town=%d temple=%d,%d,%d sql=%s removed=%s' % (
        res['world'], res['town_id'], x, y, z, res['sql_file'],
        ','.join(res['removed']) if res['removed'] else 'none',
    ))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
