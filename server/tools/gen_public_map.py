#!/usr/bin/env python3
"""The public world map of the website (O1351, server/README.md "Public world map (O1351)"): map tiles and marker positions of the
installed campaign world, without what players should not see.

  python3 -I server/tools/gen_public_map.py SERVER_DIR --site DIR --pointer FILE [--force] [--dry-run]

The drawing is the staff bot map's (gen_bot_map_tiles.py); this tool only chooses what it draws: the tiles
inside the continents of the world's manifest (data/world/<map>.json `continents[].rect`). The copies of the hunts,
the instance areas, the fixed areas and the maps sent from the Forge stand outside them and are not drawn. The room of a boss the page
does not name is drawn like the rest of its hunt: a dark square in its place would only point at it.
The markers are the places of website/overlay/plugins/chaos/worldmap/worldmap_data.json (gen_worldmap_data.py) that this world has,
and nothing else: no other name or position of the world is written.

Output: the folder <site>/worldmap-<first 12 hex of the input's digest> (<floor>/<zoom>/<x>/<y>.png), and --pointer FILE, the JSON
the page reads from the server's data folder: {"v": 1, "url", the geometry of meta.json, "regions": {continent: [x1, y1, x2, y2, z]},
"places": {marker id: [x, y, z]}} (an NPC who stands in several cities: "<id>@<city>"). The digest covers the map, the continents,
the items, the swatches and the two tools: with the same one the tiles stay and only the pointer is written again.
Older worldmap-* folders go once the new pointer is in place. Nothing of it is committed.

First line: worldmap=built | current | off (the switch `enabled` of website/tools/worldmap_source.json; the tiles and the pointer are
deleted) | none (the installed map is no campaign world; the same). Exit 1 on a fault, with the map in use unchanged.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import gen_bot_map_tiles as G  # noqa: E402
import world_places as W  # noqa: E402

DATA = os.path.join(ROOT, 'website', 'overlay', 'plugins', 'chaos', 'worldmap', 'worldmap_data.json')
FOLDER_RE = re.compile(r'worldmap-[0-9a-f]{12}\Z')
NEW = '.worldmap-new.'


def read_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def regions_of(manifest):
    """{continent: [x1, y1, x2, y2, z]}"""
    out = {}
    for c in manifest.get('continents') or []:
        r = c.get('rect')
        if isinstance(r, list) and len(r) == 4:
            out[c['id']] = [int(v) for v in r] + [int(c.get('z', 7))]
    return out


def inside(t, box):
    return (t['x'] >= box[0]) & (t['x'] <= box[2]) & (t['y'] >= box[1]) & (t['y'] <= box[3])


def public_part(m, regions):
    """the map with the tiles the public may see only"""
    t = m.tiles
    keep = np.zeros(len(t['x']), bool)
    for r in regions.values():
        keep |= inside(t, r)
    return types.SimpleNamespace(tiles={k: v[keep] for k, v in t.items()}, items=m.items[np.repeat(keep, t['cnt'].astype(np.int64))], towns=[])


def places_of(data, manifest, campaign, regions):
    """{marker id: [x, y, z]} of the markers this world has, all of them on the drawn land"""
    names = W.derive(manifest, campaign)
    at = {}

    def put(ref, p):
        p = W.pos(p)
        if p and any(r[0] <= p['x'] <= r[2] and r[1] <= p['y'] <= r[3] for r in regions.values()):
            at[ref] = [p['x'], p['y'], p['z']]
    court = (names.get('portal.court') or {}).get('spots') or {}
    gates = {k.split('.', 1)[1]: v.get('gate') for k, v in names.items() if k.startswith('portal.') and isinstance(v, dict)}
    for row in data['places']:
        kind, ref = row['id'].split('.', 1)
        if kind == 'city':
            put(row['id'], names.get('temple.' + ref))
        elif kind == 'hunt':
            put(row['id'], names.get('zone.%s.start' % ref))
        elif kind == 'boss':
            put(row['id'], names.get('zone.%s.boss' % ref))
        elif kind == 'portal':
            put(row['id'], court.get(ref) or gates.get(ref))
        elif kind == 'npc':
            stands = [(n.get('npc'), n.get('city'), n.get('at')) for n in (campaign.get('shops') or []) + (campaign.get('npcs') or [])]
            for who, city, spot in stands:
                if who == row['npc'] and city:
                    put('%s@%s' % (row['id'], city), spot)
    return at


def digest(paths, rest):
    h = hashlib.sha256()
    for p in paths:
        with open(p, 'rb') as f:
            for part in iter(lambda: f.read(1 << 20), b''):
                h.update(part)
        h.update(b'\0')
    h.update(json.dumps(rest, sort_keys=True).encode())
    return h.hexdigest()[:12]


def clean(site, keep=None):
    for n in os.listdir(site):
        if (FOLDER_RE.match(n) and n != keep) or n.startswith(NEW):
            shutil.rmtree(os.path.join(site, n), ignore_errors=True)


def build(server, site, pointer, data, force=False, dry=False, swatches=G.DEFAULT_SWATCHES, levels=5, log=print):
    """-> (state, pointer document or None)"""
    try:
        mp = G.find_map(server)
        manifest, campaign = read_json(mp[:-5] + '.json'), read_json(mp[:-5] + '-campaign.json')
        regions = regions_of(manifest)
    except (G.TileError, FileNotFoundError):
        regions = {}
    state = 'off' if not data['enabled'] else None if regions else 'none'
    if state:
        if not dry:
            if os.path.exists(pointer):
                os.remove(pointer)
            clean(site)
        return state, None
    items = os.path.join(server, 'data', 'items')
    otb, xml = os.path.join(items, 'items.otb'), os.path.join(items, 'items.xml')
    art = [os.path.join(swatches, n) for n in sorted(os.listdir(swatches)) if os.path.isfile(os.path.join(swatches, n))]
    name = 'worldmap-' + digest([mp, otb, xml] + art + [G.__file__, os.path.abspath(__file__)], [regions, levels])
    folder = os.path.join(site, name)
    state = 'current'
    if dry or force or not os.path.isfile(os.path.join(folder, 'meta.json')):
        import otbm
        from itemdb import ItemDB
        m = public_part(otbm.load_otbm(mp), regions)
        if dry:
            return 'dry-run', G.build(m, ItemDB(otb, xml), G.Atlas(swatches), folder, levels, dry=True, log=log)
        tmp = tempfile.mkdtemp(prefix=NEW, dir=site)
        try:
            G.build(m, ItemDB(otb, xml), G.Atlas(swatches), tmp, levels, log=log)
            for d, _, files in os.walk(tmp):
                os.chmod(d, 0o755)
                for n in files:
                    os.chmod(os.path.join(d, n), 0o644)
            if os.path.isdir(folder):
                shutil.rmtree(folder)
            os.rename(tmp, folder)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        state = 'built'
    doc = read_json(os.path.join(folder, 'meta.json'))
    doc.update(url=name, regions=regions, places=places_of(data, manifest, campaign, regions))
    G.write_json(pointer, doc)
    clean(site, name)
    return state, doc


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('server')
    ap.add_argument('--site', required=True, help='the web root the folder of the tiles goes to')
    ap.add_argument('--pointer', required=True)
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--dry-run', action='store_true', help='count the tiles and the megabytes, write nothing')
    a = ap.parse_args(argv)
    lines = []
    try:
        state, doc = build(a.server, a.site, a.pointer, read_json(DATA), a.force, a.dry_run, log=lines.append)
    except (G.TileError, OSError, ValueError, KeyError, TypeError) as e:
        print('gen_public_map: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 1
    print('worldmap=%s' % state)
    for ln in lines:
        print(ln)
    if doc:
        print('floors=%d' % len(doc['floors']))
        print('estimate_mb=%.0f' % doc['estimate_mb'])
        if state != 'dry-run':
            print('folder=%s\nplaces=%d' % (doc['url'], len(doc['places'])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
