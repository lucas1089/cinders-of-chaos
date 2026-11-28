#!/usr/bin/env python3
"""Tests of install_import_rooms.py (O791, install step importrooms) on synthetic maps and a synthetic imported room.

Run: python3 -I server/tools/install_import_rooms_test.py. Needs numpy (the map write guard).
  - a room none of whose tiles is on the map is added (todo), its boss block goes into the spawn file tagged
    chaosroom="<id>", every other block stays; the map write guard passes it
  - a second run finds it done and writes nothing (map and spawn file byte for byte)
  - the plan changed (one tile): update, only that tile is written again, then done
  - only some of its tiles on the map: refused, nothing written; a house tile in the way: refused
  - --dry-run writes nothing; a file of the folder that is not an imported room is refused
  - the spawn merge: an old block of the room is replaced, a block of a room no longer in the folder is left
  - a writer that also cuts a far tile is refused by the guard, the map as it was (map_guard_testkit.fault_check)
  - the committed rooms of server/tools/areaplan/import_rooms/: each validates, has a boss, compiles, and lies apart
    from every other plan box
  - a room grown by an arena overlay (area_import_arena.py, O791 follow-up): on a map that holds the room as it was
    before the arena it is refused (only part of the bigger room is there), nothing written; on a fresh map it is added
    with the overlay's tiles over the cut's (the east wall opened), then done; the committed rooms fill their box
"""
import glob, json, lzma, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import area_import as AI  # noqa: E402
import area_plan_compile as PC  # noqa: E402
import install_content_areas as IC  # noqa: E402
import install_import_rooms as R  # noqa: E402
import map_guard_testkit as K  # noqa: E402

FAILED = []
GROUND, WALL, TELE = 100, 200, 1387
ORIGIN = (3000, 3000, 7)
SPAWN = ('<?xml version="1.0"?>\n<spawns>\n'
         '\t<spawn centerx="1001" centery="1001" centerz="7" radius="1">\n'
         '\t\t<monster name="Rat" x="0" y="0" z="7" spawntime="60" />\n\t</spawn>\n</spawns>\n')


def check(cond, msg):
    if not cond:
        FAILED.append(msg)
        print('FAIL: ' + msg)


def room_tiles(variant=0):
    ox, oy, oz = ORIGIN
    tiles = {}
    for x in range(8):
        for y in range(6):
            edge = x in (0, 7) or y in (0, 5)
            t = dict(ground=GROUND + (variant if (x, y) == (4, 3) else 0), items=[(WALL, {})] if edge else [], flags=0)
            if x == 1 and not edge:
                t['flags'] = 1  # the protection zone column
            tiles[(ox + x, oy + y, oz)] = t
    tiles[(ox + 6, oy + 2, oz)]['items'] = [(TELE, {'tele': (1002, 1002, 7)})]  # the way back
    return tiles


def make_room(root, rid='test_room', variant=0):
    """the plan and chunk of a synthetic imported room under root/areaplan/: returns the import_rooms folder"""
    rooms, chunks = os.path.join(root, 'areaplan', 'import_rooms'), os.path.join(root, 'areaplan', 'imports')
    os.makedirs(rooms, exist_ok=True)
    os.makedirs(chunks, exist_ok=True)
    ox, oy, oz = ORIGIN
    tiles = room_tiles(variant)
    with lzma.open(os.path.join(chunks, rid + '.otbm.xz'), 'wb') as f:
        f.write(PC.otbm_bytes('Test Room', rid, 'imported cut', tiles, rid + '-spawn.xml', rid + '-house.xml'))
    plan = dict(schema=AI.SCHEMA, kind='room', id=rid, name='Test Room', biome='lava', size=[8, 6], floors=1,
                origin=dict(x=ox, y=oy, z=oz), arrival=[ox + 1, oy + 2, oz], entry={'zone': 'imported'}, zones=[],
                chunk=rid + '.otbm.xz', source={'map': 'synthetic', 'z': 7, 'rect': [0, 0, 7, 5]}, spawns=[],
                teleports=[dict(at=[ox + 6, oy + 2, oz], src=[9, 9, 7], to=[1002, 1002, 7], how='mapped')],
                boss=dict(monster='Ormathulak', at=[ox + 4, oy + 3, oz], respawn=14400), level=[620, 720], notes='',
                stats=dict(tiles=48, walkable=24, joined=24, pz=4, nologout=0, teleports=1))
    json.dump(plan, open(os.path.join(rooms, rid + '.json'), 'w', encoding='utf-8'), indent=1)
    return rooms, tiles


def arena_spec(rid='test_room'):
    """an arena of 3 x 4 east of the synthetic room, its east wall opened at the room's middle row"""
    ox, oy, _oz = ORIGIN
    return dict(room=rid, chunk=rid + '_arena.otbm.xz', box=[ox, oy, ox + 12, oy + 5], takeover_x=ox + 7, interior=[ox + 8, oy + 1],
                rows=['...', '.~.', '...', '...'], doors=[[ox + 7, oy + 2]], boss=[ox + 9, oy + 3], floor=[[GROUND, 1]],
                rock=[[GROUND + 5, 1]], lava=[[GROUND + 6, 1]],
                walls=dict(pole=WALL + 1, horizontal=WALL + 2, vertical=WALL + 3, corner=WALL + 4),
                wall_ids=[WALL, WALL + 1, WALL + 2, WALL + 3, WALL + 4], border={k: 300 for k in
                ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dsw', 'dse')}, props={},
                blocking=[GROUND + 6, WALL, WALL + 1, WALL + 2, WALL + 3, WALL + 4], walkable=[GROUND, GROUND + 1, GROUND + 5, TELE, 300],
                seed='t')


def world_tiles(extra=None):
    t = K.world()
    for p, v in (extra or {}).items():
        t[p] = v
    return t


def make_world(data_dir, extra=None, spawn=SPAWN):
    os.makedirs(os.path.join(data_dir, 'world'), exist_ok=True)
    mp = os.path.join(data_dir, 'world', 'w.otbm')
    open(mp, 'wb').write(K.build(world_tiles(extra)))
    if spawn is not None:
        open(os.path.join(data_dir, 'world', 'w-spawn.xml'), 'w', encoding='latin-1').write(spawn)
    return mp


def read(p):
    return open(p, 'rb').read()


def placed_tiles(mp, tiles):
    data = read(mp)
    rng = IC.tile_ranges(data, list(tiles), missing=set())
    return {p: data[s:e + 1] for p, (s, e) in rng.items()}


def main():
    root = tempfile.mkdtemp(prefix='rooms_test_')
    quiet = []
    log = quiet.append
    try:
        rooms, tiles = make_room(root)
        data = os.path.join(root, 'data')
        mp = make_world(data)
        sp = mp[:-5] + '-spawn.xml'
        before = read(mp)
        # dry run: nothing written
        st = R.run(data, dry=True, map_path=mp, rooms_dir=rooms, log=log)
        check(st == {'test_room': 'todo'} and read(mp) == before and open(sp).read() == SPAWN, 'dry run: todo, nothing written (%s)' % st)
        # todo
        st = R.run(data, map_path=mp, rooms_dir=rooms, log=log)
        check(st == {'test_room': 'todo'}, 'first run: todo (%s)' % st)
        got = placed_tiles(mp, tiles)
        check(len(got) == len(tiles) and all(got[p] == IC.tile_node_bytes(p, tiles[p]) for p in tiles), 'the room\'s tiles are on the map as written')
        check(os.path.isfile(mp + '.bak') and read(mp + '.bak') == before, 'the first write keeps <map>.otbm.bak')
        text = open(sp).read()
        check('chaosroom="test_room"' in text and 'name="Ormathulak"' in text and 'spawntime="14400"' in text
              and 'centerx="3004" centery="3003" centerz="7"' in text, 'the boss block is in the spawn file, tagged')
        check('name="Rat"' in text, 'the other spawn blocks stay')
        check(not os.path.exists(mp + '.tmp'), 'no .tmp left')
        # done
        after, stext = read(mp), open(sp).read()
        st = R.run(data, map_path=mp, rooms_dir=rooms, log=log)
        check(st == {'test_room': 'done'} and read(mp) == after and open(sp).read() == stext, 'second run: done, nothing written (%s)' % st)
        # update: the plan changed one tile
        make_room(root, variant=1)
        st = R.run(data, map_path=mp, rooms_dir=rooms, log=log)
        check(st == {'test_room': 'update'}, 'a changed plan: update (%s)' % st)
        t2 = room_tiles(1)
        got = placed_tiles(mp, t2)
        check(all(got[p] == IC.tile_node_bytes(p, t2[p]) for p in t2), 'the changed tile is written again')
        check(R.run(data, map_path=mp, rooms_dir=rooms, log=log) == {'test_room': 'done'}, 'then done')
        make_room(root)
        # part of the room on the map: refused, nothing written
        d2 = os.path.join(root, 'data2')
        p0 = sorted(tiles)[5]
        mp2 = make_world(d2, {p0: [K.item(GROUND)]})
        b2 = read(mp2)
        try:
            R.run(d2, map_path=mp2, rooms_dir=rooms, log=log)
            check(False, 'a room partly on the map is refused')
        except R.RoomError as e:
            check('1 of its 48 tiles' in str(e) and '%d,%d,%d' % p0 in str(e), 'partly on the map: refused, the tile named (%s)' % e)
        check(read(mp2) == b2, 'refused: the map as it was')
        # a house tile in the way
        d3 = os.path.join(root, 'data3')
        mp3 = make_world(d3, {p0: K.tile_node(p0, [K.item(GROUND)], house=7)})
        try:
            R.run(d3, map_path=mp3, rooms_dir=rooms, log=log)
            check(False, 'a house tile in the way is refused')
        except R.RoomError as e:
            check('house' in str(e), 'a house tile in the way: refused (%s)' % e)
        # not an imported room in the folder
        bad = os.path.join(root, 'bad')
        os.makedirs(bad)
        json.dump({'id': 'x', 'origin': {'x': 1, 'y': 1, 'z': 7}}, open(os.path.join(bad, 'x.json'), 'w'))
        try:
            R.room_plans(bad)
            check(False, 'a plan that is not an imported room is refused')
        except R.RoomError as e:
            check('not an imported room' in str(e), 'not an imported room: refused (%s)' % e)
        # the spawn merge
        old_block = '\t<spawn centerx="1" centery="1" centerz="7" radius="1" chaosroom="test_room">\n\t\t<monster name="Rat" x="0" y="0" z="7" spawntime="60" />\n\t</spawn>\n'
        gone_block = old_block.replace('test_room', 'gone_room')
        txt = SPAWN.replace('</spawns>', old_block + gone_block + '</spawns>')
        new_block = '\t<spawn centerx="2" centery="2" centerz="7" radius="1" chaosroom="test_room">\n\t\t<monster name="Ormathulak" x="0" y="0" z="7" spawntime="14400" />\n\t</spawn>\n'
        out, notes = R.merge_spawns(txt, {'test_room': [new_block]})
        check(old_block not in out and new_block in out and gone_block in out and 'name="Rat"' in out.split('chaosroom')[0],
              'spawn merge: the room\'s old block replaced, a gone room\'s block left, the rest kept')
        check(any('gone_room' in n and 'left as they are' in n for n in notes), 'spawn merge: the gone room is logged (%s)' % notes)
        check(R.merge_spawns(out, {'test_room': [new_block]})[0] == out, 'spawn merge: a second merge changes nothing')
        # a room grown by an arena overlay: refused over the room as it was, added on a fresh map
        import area_import_arena as AA
        spec_p = os.path.join(root, 'areaplan', 'imports', 'test_room.arena')
        json.dump(arena_spec(), open(spec_p, 'w'))
        _ok, grown, overlay = AA.build(spec_p, plans=rooms, chunks=os.path.join(root, 'areaplan', 'imports'), log=log)
        check(grown['size'] == [13, 6] and grown['stats']['tiles'] == 78 and grown['boss']['at'][0] == ORIGIN[0] + 9,
              'arena: the room grows to 13 x 6, the boss moves into the arena (%s %s)' % (grown['size'], grown['boss']))
        b_old = read(mp)
        try:
            R.run(data, map_path=mp, rooms_dir=rooms, log=log)
            check(False, 'the grown room over the room as it was is refused')
        except R.RoomError as e:
            check('of its 78 tiles' in str(e), 'the grown room over the room as it was: refused, only part of it there (%s)' % e)
        check(read(mp) == b_old, 'refused: the map as it was')
        d4 = os.path.join(root, 'data4')
        mp4 = make_world(d4)
        check(R.run(d4, map_path=mp4, rooms_dir=rooms, log=log) == {'test_room': 'todo'}, 'the grown room on a fresh map: todo')
        out4 = tempfile.mkdtemp()
        try:
            gt, gxml = R.compiled_tiles(os.path.join(rooms, 'test_room.json'), out4)
        finally:
            shutil.rmtree(out4, ignore_errors=True)
        got = placed_tiles(mp4, gt)
        door = (ORIGIN[0] + 7, ORIGIN[1] + 2, ORIGIN[2])
        check(len(got) == 78 and all(got[p] == IC.tile_node_bytes(p, gt[p]) for p in gt) and gt[door]['items'] == []
              and all(gt[p] == overlay[p] for p in overlay), 'the grown room on the map: the overlay over the cut, the door open')
        check('centerx="%d"' % (ORIGIN[0] + 9) in gxml, 'the boss block at the arena')
        check(R.run(d4, map_path=mp4, rooms_dir=rooms, log=log) == {'test_room': 'done'}, 'the grown room: then done')
        os.remove(spec_p)
        make_room(root)
        os.remove(os.path.join(root, 'areaplan', 'imports', 'test_room_arena.otbm.xz'))
        # the guard (O512)
        K.fault_check(check, IC, lambda p: open(p, 'wb').write(K.build(world_tiles())),
                      lambda d, p: R.run(d, map_path=p, rooms_dir=rooms, log=log), root, 'import rooms')
    finally:
        shutil.rmtree(root, ignore_errors=True)
    # the committed rooms
    real = R.room_plans()
    check(len(real) >= 1, 'at least one committed imported room')
    boxes = []
    for d in ('plans', 'chronicle', 'rooms', 'annexes', 'events', 'import_rooms'):
        for p in glob.glob(os.path.join(HERE, 'areaplan', d, '*.json')):
            pl = json.load(open(p, encoding='utf-8'))
            o = pl.get('origin')
            if isinstance(o, dict) and 'size' in pl:
                boxes.append((pl['id'], o['x'], o['y'], o['x'] + pl['size'][0] - 1, o['y'] + pl['size'][1] - 1, o['z']))
    for pid, path, plan in real:
        check(plan.get('boss') and plan['boss'].get('monster'), '%s: the room has a boss' % pid)
        out = tempfile.mkdtemp()
        try:
            t, xml = R.compiled_tiles(path, out)
        finally:
            shutil.rmtree(out, ignore_errors=True)
        check(len(t) == plan['stats']['tiles'], '%s: compiles to its %d tiles' % (pid, plan['stats']['tiles']))
        if plan.get('overlay'):
            check(len(t) == plan['size'][0] * plan['size'][1], '%s: the room with its arena fills its box %s' % (pid, plan['size']))
        check(xml.count('<monster ') == 1 and 'name="%s"' % plan['boss']['monster'] in xml, '%s: the spawn file holds the boss only' % pid)
        o, sz = plan['origin'], plan['size']
        for oid, x0, y0, x1, y1, _z in boxes:
            if oid == pid:
                continue
            check(o['x'] - 10 > x1 or o['x'] + sz[0] - 1 + 10 < x0 or o['y'] - 10 > y1 or o['y'] + sz[1] - 1 + 10 < y0,
                  '%s: 10 tiles from %s' % (pid, oid))
    print('install_import_rooms_test: %s' % ('ok' if not FAILED else '%d failed' % len(FAILED)))
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
