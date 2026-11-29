#!/usr/bin/env python3
"""Place the imported rooms into the world map (O791, server/README.md "Imported rooms (O791)").

usage: python3 -I server/tools/install_import_rooms.py DATA_DIR [--dry-run] [--map FILE] [--rooms DIR]

An imported room is a plan of server/tools/areaplan/import_rooms/ with schema "chaos-area-import/1" and "kind": "room"
(tools/area_import.py, O790): a cut of a donated or free map, kept as a chunk in areaplan/imports/. Its tiles go to the
plan's origin as they are, its teleports with their rewritten destinations, its protection zone flags, and its boss (the
plan's "boss" block, O791) gets one spawn block in the map's spawn file, tagged chaosroom="<id>". There is no teleport
in the hall and no places file: the way in is the room's own business (a lair's portal, bosslair_config.lua). A room with an
arena overlay (area_import_arena.py) is placed as area_import.py compiles it: the cut with our tiles laid over it.

Each room is in one of four states:
  todo     none of its tiles is on the map: they are added
  done     every tile is on the map, byte for byte as the plan writes it: nothing to do
  update   every tile is on the map, some differ (the plan changed): those tiles are written again
  refused  only some of its tiles are on the map, or a house tile is in the way: nothing is written for any room
Idempotent: a second run finds every room done and its spawn block in place, and writes nothing. The map is written
through install_content_areas.write_map, so map_write_guard.py proves before os.replace that only the room's tiles
differ (O512); the first write keeps <map>.otbm.bak as install_content_areas.py does. The spawn file keeps every block
that is not tagged chaosroom; a tagged block of a room no longer in the folder is left as it is (logged).
--dry-run reads the map and writes nothing. --map names the map (default: the mapName of config.lua next to DATA_DIR,
else the only .otbm of DATA_DIR/world). --rooms names the plan folder (default tools/areaplan/import_rooms).
Exit 0 on success, 1 on a refusal. Python 3 and numpy (tools/map). Step `importrooms` of install_all.py.
"""
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'map'))

import area_import as AI  # noqa: E402
import install_content_areas as I  # noqa: E402

ROOMS_DIR = os.path.join(HERE, 'areaplan', 'import_rooms')
TAG = 'chaosroom'


class RoomError(I.InstallError):
    """a refusal; an InstallError, so the map write guard's refusal and this one read the same to a caller"""


def room_plans(rooms_dir=ROOMS_DIR):
    """[(id, path, plan)] of the imported rooms of the folder, sorted by id; anything else in it is refused"""
    out = []
    if not os.path.isdir(rooms_dir):
        return out
    for name in sorted(os.listdir(rooms_dir)):
        if not name.endswith('.json'):
            continue
        path = os.path.join(rooms_dir, name)
        plan = json.load(open(path, encoding='utf-8'))
        if not (AI.is_import(plan) and AI.kind_of(plan) == 'room'):
            raise RoomError('%s is not an imported room (schema %s, kind room)' % (name, AI.SCHEMA))
        errs = AI.validate(plan, path)
        if errs:
            raise RoomError('%s: %s' % (plan.get('id'), '; '.join(errs)))
        out.append((plan['id'], path, plan))
    return out


def compiled_tiles(path, out_dir):
    """the room compiled by area_import: (tiles {pos: tile}, spawn file text)"""
    import area_plan_compile as PC
    try:
        man = AI.compile_plan(path, out_dir)
    except AI.ImportError_ as e:
        raise RoomError(str(e))
    pid = man['id']
    _h, tiles, problems = PC.read_otbm_full(open(os.path.join(out_dir, pid + '.otbm'), 'rb').read())
    if problems:
        raise RoomError('%s: the compiled room is not a planner OTBM: %s' % (pid, problems[0]))
    return tiles, open(os.path.join(out_dir, pid + '-spawn.xml'), encoding='utf-8').read()


def room_state(data, pid, tiles):
    """('todo' | 'done' | 'update', tiles to remove first); raises RoomError when only part of the room is on the map
    or a house tile is in the way"""
    houses, missing = set(), set()
    ranges = I.tile_ranges(data, list(tiles), houses=houses, missing=missing)
    if houses:
        raise RoomError('%s: %d house tile(s) in the way (first %d,%d,%d); move its origin' % ((pid, len(houses)) + sorted(houses)[0]))
    if len(missing) == len(tiles):
        return 'todo', []
    if missing:
        have = sorted(set(tiles) - missing)
        raise RoomError('%s: %d of its %d tiles land on tiles the map has (first %d,%d,%d); move its origin, or restore the '
                        'map from <map>.otbm.bak and install again' % ((pid, len(have), len(tiles)) + have[0]))
    diff = [p for p, (s, e) in ranges.items() if data[s:e + 1] != I.tile_node_bytes(p, tiles[p])]
    if not diff:
        return 'done', []
    return 'update', sorted(diff)


def room_blocks(pid, spawn_text):
    """the room's spawn blocks tagged chaosroom="<id>" """
    return [re.sub(r'^(\t<spawn\b[^>]*?)>', r'\1 %s="%s">' % (TAG, pid), b, count=1) for b in I.SPAWN_RE.findall(spawn_text)]


def merge_spawns(text, wanted, log=print):
    """the spawn file with exactly the wanted blocks of each room id of `wanted` ({id: [block]}); every other block stays.
    Returns (text, notes)"""
    notes = []
    have = {}
    for b in I.SPAWN_RE.findall(text):
        m = re.search(r'\b%s="([^"]+)"' % TAG, b)
        if m:
            have.setdefault(m.group(1), []).append(b)
    for pid in sorted(set(have) - set(wanted)):
        notes.append('%s: %d spawn block(s) of a room not in the folder; left as they are' % (pid, len(have[pid])))
    add = []
    for pid in sorted(wanted):
        old = have.get(pid, [])
        if sorted(old) == sorted(wanted[pid]):
            continue
        for b in old:
            text = text.replace(b, '', 1)
        add.extend(wanted[pid])
        notes.append('%s: %d spawn block(s) %s' % (pid, len(wanted[pid]), 'written again' if old else 'added'))
    if add:
        cut = text.rfind('</spawns>')
        if cut < 0:
            raise RoomError('the spawn file has no </spawns>')
        text = text[:cut] + ''.join(add) + text[cut:]
    return text, notes


def default_map(data_dir):
    import patch_base_towns
    return patch_base_towns.map_path(data_dir)


def run(data_dir, dry=False, map_path=None, rooms_dir=ROOMS_DIR, log=print):
    """returns {id: state}; raises RoomError on a refusal (nothing written then)"""
    if map_path is None:
        map_path = default_map(data_dir)
    if not map_path or not os.path.isfile(map_path):
        raise RoomError('no world map in %s/world' % data_dir)
    rooms = room_plans(rooms_dir)
    if not rooms:
        log('no imported room in %s' % rooms_dir)
        return {}
    data = open(map_path, 'rb').read()
    if data[:2] == b'\x1f\x8b':
        raise RoomError('the world map is compressed; unpack it first')
    tmp = tempfile.mkdtemp(prefix='chaos_rooms_')
    try:
        states, new_tiles, remove, wanted = {}, {}, [], {}
        for pid, path, _plan in rooms:
            tiles, spawn_text = compiled_tiles(path, os.path.join(tmp, pid))
            if set(tiles) & set(new_tiles):
                raise RoomError('%s overlaps another imported room' % pid)
            state, gone = room_state(data, pid, tiles)
            states[pid] = state
            wanted[pid] = room_blocks(pid, spawn_text)
            if state == 'todo':
                new_tiles.update(tiles)
            elif state == 'update':
                new_tiles.update({p: tiles[p] for p in gone})
                remove.extend(gone)
            log('%s: %s (%d tiles%s)' % (pid, state, len(tiles), ', %d to write again' % len(gone) if gone else ''))
        del data
        if new_tiles and not dry:
            bak = map_path + '.bak'
            if not os.path.exists(bak):
                shutil.copyfile(map_path, bak)
                log('backup %s' % bak)
            tmp_map = map_path + '.tmp'
            I.write_map(map_path, tmp_map, remove, new_tiles, log=log)  # the guard refuses: the map stays, the .tmp too
            os.replace(tmp_map, map_path)
            log('map: %d tile(s) added, %d replaced' % (len(new_tiles) - len(remove), len(remove)))
        elif new_tiles:
            log('map: would add %d tile(s), replace %d' % (len(new_tiles) - len(remove), len(remove)))
        sp = I.spawn_path(map_path)
        if sp:
            text = open(sp, encoding='latin-1').read()
            new, notes = merge_spawns(text, wanted, log)
            for n in notes:
                log('spawns: ' + n)
            if new != text:
                if not dry:
                    with open(sp + '.tmp', 'w', encoding='latin-1', newline='') as f:
                        f.write(new)
                    os.replace(sp + '.tmp', sp)
                log('spawns: %s %s' % ('would write' if dry else 'written', sp))
        else:
            log('spawns: no spawn file next to the map; skipped')
        return states
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    opts, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a == '--dry-run':
            opts['dry'] = True
        elif a in ('--map', '--rooms'):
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
    try:
        run(pos[0], dry=opts.get('dry', False), map_path=opts.get('map'), rooms_dir=opts.get('rooms', ROOMS_DIR))
    except I.InstallError as e:
        print('refused: %s' % e)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
