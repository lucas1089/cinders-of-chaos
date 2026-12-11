#!/usr/bin/env python3
"""Install a world made by tools/world_gen.py in place of the base map (new map plan, phase 1; server/README.md
"Installing a generated world (new map phase 1)").

usage: python3 -I server/tools/install_world.py SERVER_DIR --world DIR [--dry-run] [--quiet]
       python3 -I server/tools/install_world.py SERVER_DIR --revert [--dry-run]
       python3 -I server/tools/install_world.py SERVER_DIR --status

SERVER_DIR is the server folder (config.lua and data/). DIR is the output folder of world_gen.py: <id>.otbm,
<id>-spawn.xml, <id>-house.xml, <id>.json (the manifest), and when the world has them the NPC files (npc/*.xml,
npc/scripts/*.lua) and the quest script (scripts/chaos_world/*.lua).

What it does, in order (nothing is written before every check passed):
  1. checks, each a refusal: one manifest (schema chaos-world/...) with a plain id and the three files of that id; no QA
     ERROR in the manifest; the map parses to the end with the map write guard's own scanner (identifier, balanced
     nodes, no stray bytes, no tile twice); the map's header names <id>-spawn.xml and <id>-house.xml (the engine loads
     the spawn and house files the header names); both XML files parse; no tile of the world lies in an instance grid
     (tools/ci/check_world_coords.py GRIDS: the Tower, the arena, the rifts, the area generator's blocks ... are built
     at run time where the map has no tile); the map tile audit (audit_map_tiles.py) and the house audit
     (audit_houses.py) find nothing, run with the server's own data/items/items.otb and items.xml and no known list
     (a generated world has no excuse). Without an items.otb in the server the audits of the manifest stand in (the
     ones world_gen.py ran with its own item table; a world written with --no-audit is then refused) and a WARNING says
     so. The id may not be the name of a map this tool did not install (the base map is never overwritten).
  2. copies: data/world/<id>.otbm, <id>-spawn.xml, <id>-house.xml, <id>.json; data/npc/*.xml, data/npc/scripts/*.lua;
     data/scripts/chaos_world/*.lua. A file already there with the same bytes is left alone; one with other bytes is
     moved to the backup first. Each copy goes through <file>.tmp and os.replace, then its sha256 is compared with the
     source.
  3. config.lua: mapName = "<id>" (the line is changed in place; config.lua goes to the backup first). The engine reads
     the spawn and house file names from the map's header, so mapName is the only config key.
  4. the marker data/world/chaos_world.json: the world id, its name and seed, the map's sha256, the files, and the map
     name before the first install (previous_map). install_all.py reads it: while config.lua's mapName is the world of
     the marker, the steps that patch the base map's positions are skipped with a WARNING each (install_all.py
     OLD_MAP_STEPS).
Backups: SERVER_DIR/world-backups/<YYYYmmdd-HHMMSS>/ with the replaced files at their paths under SERVER_DIR. The old base
map is not touched at all: it stays in data/world under its own name, and --revert sets mapName back to it.

Map write guard (O512): the guard holds a tool that rewrites some tiles of the live map and proves no other tile moved.
This tool never rewrites a map in place. The world's map is a new file under the world's own name; the base map's file
keeps every byte. When data/world/<id>.otbm already exists with other bytes (a new build of the same world), every
tile may differ by design and a splice proof means nothing: the old file goes to the backup and the new one must parse
with the guard's scanner and carry the source's sha256 byte for byte.

Idempotent: a second run with the same world changes nothing and says so. --dry-run runs every check and prints what
would change. --revert: mapName back to the marker's previous_map (its map must still be in data/world), the marker
removed; the world's files stay. --status prints world=ID map=NAME (world= is empty when no world is installed).
Exit status 0 done (or nothing to do), 1 refused or failed, 2 usage. Python 3 and numpy. Test: install_world_test.py.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'ci'))

MARKER = 'chaos_world.json'
MARKER_SCHEMA = 'chaos-world-install/1'
BACKUP_DIR = 'world-backups'
PLAIN_ID = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]*')
MAPNAME = re.compile(r'^(\s*mapName\s*=\s*)"([^"]*)"', re.M)
SHOW = 20


class WorldError(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------ the world folder
def find_world(world_dir):
    """{id, manifest, files: {key: path}, copies: [(source path, path under SERVER_DIR)]}"""
    if not os.path.isdir(world_dir):
        raise WorldError('%s is not a folder' % world_dir)
    mans = []
    for fn in sorted(os.listdir(world_dir)):
        if fn.endswith('.json'):
            try:
                d = json.load(open(os.path.join(world_dir, fn), encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(d, dict) and str(d.get('schema', '')).startswith('chaos-world/'):
                mans.append((fn, d))
    if len(mans) != 1:
        raise WorldError('%s: %d world manifests (a <id>.json of world_gen.py); want exactly one' % (world_dir, len(mans)))
    fn, man = mans[0]
    wid = man.get('id')
    if not isinstance(wid, str) or not PLAIN_ID.fullmatch(wid) or fn != wid + '.json':
        raise WorldError('%s: the manifest id %r is not a plain name matching the file name' % (fn, wid))
    files = {'otbm': wid + '.otbm', 'spawn': wid + '-spawn.xml', 'house': wid + '-house.xml', 'manifest': fn}
    paths = {}
    for key, name in files.items():
        p = os.path.join(world_dir, name)
        if not os.path.isfile(p):
            raise WorldError('%s: %s is missing' % (world_dir, name))
        paths[key] = p
    copies = [(paths[k], os.path.join('data', 'world', files[k])) for k in ('otbm', 'spawn', 'house', 'manifest')]
    for sub, dest, ext in (('npc', ('data', 'npc'), '.xml'), (os.path.join('npc', 'scripts'), ('data', 'npc', 'scripts'), '.lua'),
                           (os.path.join('scripts', 'chaos_world'), ('data', 'scripts', 'chaos_world'), '.lua')):
        folder = os.path.join(world_dir, sub)
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                p = os.path.join(folder, name)
                if os.path.isfile(p) and name.endswith(ext):
                    copies.append((p, os.path.join(*dest, name)))
    return dict(id=wid, manifest=man, files=paths, copies=copies)


# ------------------------------------------------------------------------------------------------ checks
def check_manifest(man):
    errors = [q.get('message', '?') for q in man.get('qa') or [] if isinstance(q, dict) and q.get('level') == 'ERROR']
    return ['manifest QA ERROR: %s' % e for e in errors[:SHOW]] + (
        ['... %d more QA errors' % (len(errors) - SHOW)] if len(errors) > SHOW else [])


def check_map(world):
    """(refusals, tile keys) of the map file"""
    import map_master as M
    import map_write_guard as G
    out = []
    try:
        sc = G.scan(world['files']['otbm'])
    except G.GuardError as e:
        return ['map does not parse: %s' % e], None
    keys = sc.keys
    if len(keys) and len(set(int(k) for k in keys)) != len(keys):
        out.append('map holds a tile twice')
    if not len(keys):
        out.append('map has no tile')
    try:
        names = M.file_names(M.header_of(world['files']['otbm']))
    except M.MasterError as e:
        return out + ['map header: %s' % e], keys
    for k in ('spawn', 'house'):
        want = os.path.basename(world['files'][k])
        if names.get(k) != want:
            out.append('the map header names the %s file %r, not %r' % (k, names.get(k), want))
    for k in ('spawn', 'house'):
        try:
            ET.parse(world['files'][k])
        except ET.ParseError as e:
            out.append('%s does not parse: %s' % (os.path.basename(world['files'][k]), e))
    return out, keys


def grid_overlap(keys):
    """[(grid name, tile count)] of the instance grids the world's tiles fall into"""
    import numpy as np
    import check_world_coords as CW
    if keys is None or not len(keys):
        return []
    k = np.asarray(keys, np.uint64)
    x = (k & np.uint64(0xFFFF)).astype(np.int64)
    y = ((k >> np.uint64(16)) & np.uint64(0xFFFF)).astype(np.int64)
    out = []
    for name, x1, y1, x2, y2, _src, _pin in CW.GRIDS:
        n = int(((x >= x1) & (x <= x2) & (y >= y1) & (y <= y2)).sum())
        if n:
            out.append((name, n, (x1, y1, x2, y2)))
    return out


def run_audits(server, world, log):
    """(findings {code: count}, used): the audits with the server's items.otb; used False when it has none"""
    import audit_houses as AH
    import audit_map_tiles as A
    otb = os.path.join(server, 'data', 'items', 'items.otb')
    xml = os.path.join(server, 'data', 'items', 'items.xml')
    if not os.path.isfile(otb):
        return {}, False
    w, found = A.load_world(world['files']['otbm'], otb, xml, log=lambda *_a: None)
    f = A.audit(w, teles_found=found)
    out = {}
    for c in A.CODES:
        n = f.count(c)
        if n:
            out[c] = n
            for x, y, z, t in list(f.rows(c))[:5]:
                log('  map audit %s %d,%d,%d ids=%s' % (c, x, y, z, t))
    hf, _meta = AH.audit(w, AH.read_houses(world['files']['house']))
    for h, codes in sorted(hf.items()):
        for code, detail in codes:
            out['HOUSE_' + code] = out.get('HOUSE_' + code, 0) + 1
            log('  house audit %s house=%d %s' % (code, h, detail))
    return out, True


# ------------------------------------------------------------------------------------------------ the server folder
def read_config(server):
    cfg = os.path.join(server, 'config.lua')
    if not os.path.isfile(cfg):
        raise WorldError('no config.lua in %s' % server)
    return cfg, open(cfg, encoding='utf-8', errors='surrogateescape', newline='').read()


def map_name(text):
    m = MAPNAME.search(text)
    return m.group(2) if m else None


def set_map_name(text, name):
    m = MAPNAME.search(text)
    if not m:
        raise WorldError('config.lua: no plain mapName = "..." line')
    return text[:m.start()] + m.group(1) + '"%s"' % name + text[m.end():]


def read_marker(server):
    p = os.path.join(server, 'data', 'world', MARKER)
    try:
        d = json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and d.get('schema') == MARKER_SCHEMA else None


def installed_world(server):
    """the marker when config.lua's mapName is the world it names, else None (install_all.py asks this)"""
    m = read_marker(server)
    if not m:
        return None
    try:
        _cfg, text = read_config(server)
    except WorldError:
        return None
    return m if map_name(text) == m.get('world') else None


def marker_text(world, prev, digest):
    man = world['manifest']
    d = dict(schema=MARKER_SCHEMA, world=world['id'], name=man.get('name'), seed=man.get('seed'), map_sha256=digest,
             previous_map=prev, files=sorted(rel.replace(os.sep, '/') for _s, rel in world['copies']))
    return json.dumps(d, indent=1, sort_keys=True) + '\n'


def write_file(src_bytes_path, dest, digest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + '.tmp'
    shutil.copyfile(src_bytes_path, tmp)
    if sha256(tmp) != digest:
        os.remove(tmp)
        raise WorldError('%s: the copy does not carry the source sha256' % dest)
    os.replace(tmp, dest)


def backup(server, stamp, rel):
    dest = os.path.join(server, BACKUP_DIR, stamp, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(os.path.join(server, rel), dest)
    return dest


# ------------------------------------------------------------------------------------------------ install
def install(server, world_dir, dry=False, log=print, stamp=None):
    """-> (exit code, lines). Every check first; nothing is written on a refusal"""
    server = os.path.abspath(server)
    lines, warns = [], []
    try:
        world = find_world(world_dir)
        cfg, text = read_config(server)
    except WorldError as e:
        return 1, ['REFUSED %s' % e]
    wid = world['id']
    cur = map_name(text)
    if cur is None:
        return 1, ['REFUSED config.lua: no plain mapName = "..." line']
    marker = read_marker(server)
    ours = marker is not None and marker.get('world') == wid
    if cur == wid and not ours:
        return 1, ['REFUSED %s is the name of the installed map, which this tool did not install: the base map is never '
                   'overwritten (give the world another id)' % wid]
    refusals = check_manifest(world['manifest'])
    more, keys = check_map(world)
    refusals += more
    for name, n, box in grid_overlap(keys):
        refusals.append('%d tile(s) of the world lie in the instance grid %s (x %d-%d, y %d-%d): move the world (spec origin)'
                        % (n, name, box[0], box[2], box[1], box[3]))
    if not refusals:
        found, used = run_audits(server, world, lines.append)
        if used:
            lines.append('audits run with the server\'s items.otb: %s' % (', '.join('%s %d' % kv for kv in sorted(found.items()))
                                                                       or 'clean'))
            for c, n in sorted(found.items()):
                refusals.append('audit %s: %d finding(s)' % (c, n))
        else:
            rec = world['manifest'].get('audit')
            if not isinstance(rec, dict):
                refusals.append('the server has no data/items/items.otb and the manifest holds no audit (world_gen.py '
                                '--no-audit): the world cannot be checked')
            else:
                warns.append('no data/items/items.otb in the server: the audits of the manifest stand in (world_gen.py '
                             'ran them with its own item table)')
                for c, n in sorted(rec.items()):
                    refusals.append('audit %s: %d finding(s) (manifest)' % (c, n))
    if refusals:
        return 1, lines + ['REFUSED %s' % r for r in refusals]

    # the plan
    digest = {src: sha256(src) for src, _rel in world['copies']}
    plan = []
    for src, rel in world['copies']:
        dest = os.path.join(server, rel)
        if os.path.isfile(dest):
            plan.append(('same' if sha256(dest) == digest[src] else 'replace', src, rel))
        else:
            plan.append(('new', src, rel))
    # the map before the first world install: kept from the marker (also when another world was installed before)
    prev = marker.get('previous_map') if marker and marker.get('previous_map') else cur
    if prev == wid:
        prev = None
    new_text = set_map_name(text, wid)
    new_marker = marker_text(world, prev, digest[world['files']['otbm']])
    mpath = os.path.join(server, 'data', 'world', MARKER)
    old_marker = open(mpath, encoding='utf-8').read() if os.path.isfile(mpath) else None
    todo = [p for p in plan if p[0] != 'same']
    for kind, _src, rel in todo:
        lines.append('%s %s%s' % ('would write' if dry else 'write', rel, ' (other bytes there: backed up first)' if kind == 'replace' else ''))
    if new_text != text:
        lines.append('%s config.lua mapName "%s" -> "%s"' % ('would set' if dry else 'set', cur, wid))
    if new_marker != old_marker:
        lines.append('%s data/world/%s' % ('would write' if dry else 'write', MARKER))
    if not todo and new_text == text and new_marker == old_marker:
        return 0, lines + ['world %s is installed already: nothing to do' % wid] + ['WARNING: ' + w for w in warns]
    if dry:
        return 0, lines + ['dry run: nothing written'] + ['WARNING: ' + w for w in warns]

    stamp = stamp or time.strftime('%Y%m%d-%H%M%S')
    backed = []
    try:
        for kind, src, rel in todo:
            if kind == 'replace':
                backed.append(backup(server, stamp, rel))
            write_file(src, os.path.join(server, rel), digest[src])
        if new_text != text:
            backed.append(backup(server, stamp, 'config.lua'))
            tmp = cfg + '.tmp'
            with open(tmp, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new_text)
            os.replace(tmp, cfg)
        if new_marker != old_marker:
            with open(mpath + '.tmp', 'w', encoding='utf-8') as f:
                f.write(new_marker)
            os.replace(mpath + '.tmp', mpath)
    except (OSError, WorldError) as e:
        return 1, lines + ['FAILED %s' % e]
    if backed:
        lines.append('backup=%s' % os.path.join(server, BACKUP_DIR, stamp))
    lines.append('world %s installed (map %s, %d file(s) written); restart the server' % (wid, wid, len(todo)))
    return 0, lines + ['WARNING: ' + w for w in warns]


def revert(server, dry=False, stamp=None):
    server = os.path.abspath(server)
    m = read_marker(server)
    if not m:
        return 1, ['REFUSED no world installed (no data/world/%s)' % MARKER]
    prev = m.get('previous_map')
    if not prev or not os.path.isfile(os.path.join(server, 'data', 'world', prev + '.otbm')):
        return 1, ['REFUSED the map before the world (%r) is not in data/world' % prev]
    try:
        cfg, text = read_config(server)
        new_text = set_map_name(text, prev)
    except WorldError as e:
        return 1, ['REFUSED %s' % e]
    lines = ['%s config.lua mapName "%s" -> "%s"; the marker removed; the world\'s files stay'
             % ('would set' if dry else 'set', map_name(text), prev)]
    if dry:
        return 0, lines + ['dry run: nothing written']
    stamp = stamp or time.strftime('%Y%m%d-%H%M%S')
    if new_text != text:
        backup(server, stamp, 'config.lua')
        with open(cfg + '.tmp', 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(new_text)
        os.replace(cfg + '.tmp', cfg)
    os.remove(os.path.join(server, 'data', 'world', MARKER))
    return 0, lines + ['backup=%s' % os.path.join(server, BACKUP_DIR, stamp)]


def main(argv):
    opts, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a in ('--dry-run', '--quiet', '--revert', '--status'):
            opts[a] = True
        elif a == '--world':
            if i + 1 >= len(argv):
                print('--world needs a value')
                return 2
            opts[a] = argv[i + 1]
            i += 1
        elif a in ('-h', '--help'):
            print(__doc__)
            return 0
        elif a.startswith('-'):
            print('unknown option %s (see --help)' % a)
            return 2
        else:
            pos.append(a)
        i += 1
    if len(pos) != 1 or sum(bool(opts.get(k)) for k in ('--world', '--revert', '--status')) != 1:
        print(__doc__.split('\n\n')[1])
        return 2
    server = pos[0]
    if opts.get('--status'):
        m = installed_world(server)
        try:
            name = map_name(read_config(server)[1])
        except WorldError as e:
            print('REFUSED %s' % e)
            return 1
        print('world=%s map=%s' % (m['world'] if m else '', name or ''))
        return 0
    if opts.get('--revert'):
        rc, lines = revert(server, dry=bool(opts.get('--dry-run')))
    else:
        rc, lines = install(server, opts['--world'], dry=bool(opts.get('--dry-run')))
    for line in lines:
        if not opts.get('--quiet') or line.startswith(('REFUSED', 'FAILED', 'WARNING', 'world ', 'backup=')):
            print(line)
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
