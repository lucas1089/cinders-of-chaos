#!/usr/bin/env python3
"""Tests of area_import.py and of the imported hunts of server/tools/areaplan/plans/ (docs/MAP_GUIDE.md "Imported hunts").

Run: python3 -I server/tools/area_import_test.py. Needs numpy for the synthetic spawn checks.
Checks, on the committed plans and chunks (no source map needed):
  - every imported plan validates, compiles twice to the same bytes, the OTBM is the planner's own format
  - the arrival is a free ground tile, the exit forcefield (action id 47951) is within 3 tiles, no other action id,
    teleport or unique id, only ids of the base items range (up to 29926: the source maps' own custom ids never ship)
  - the spawn file holds exactly the monsters of the plan, on walkable-looking ground tiles (a tile of the chunk
    with a ground), outside 10 tiles of the arrival, every monster of a known monster file, its level band inside 1-2500
  - the boxes keep 10 tiles from every other plan on the same floor or one floor away (O791 wings: two floors apart
    the client draws nothing of the other area), and the level bands look like the monsters
    (the monster files' own names)
  - spawn_points / share_out / central_tile on a synthetic area
  - every committed hunt chunk, plan and compiled file keeps its bytes (held sha256; a hunt plan has no kind field)
  - room mode (O790) on synthetic source maps and fake item tables: a room with protection zone, no-logout and a PvP
    tile and four teleports (one inside the cut, three outside: refused naming the one with no row while two are
    mapped, extracted once all three are); the flags kept (PvP dropped), the destinations rewritten, no spawn, no exit;
    a room cut with a house tile refused; validate catches a room with spawns or an exit; the compiled room placed on
    a synthetic world map passes the map write guard and a fault on a far tile is refused
  - O791: items.xml teleports (type "teleport", a self-closing item before one is not one; fromid / toid); a teleport
    of items.xml type with otb group 0 (the magic forcefield of the donated map) and a pickupable item go from a hunt
    cut; a room's teleport row with "to": null removes it (stats teleports_removed); "pz" rectangles are the exact
    protection zone; the room's "boss" block: plan, validate, spawn file and manifest; refused on the protection zone
    or out of reach; the committed imported rooms (areaplan/import_rooms/) validate and compile to the same bytes
  - O791 arena (area_import_arena.py, owner 2026-11-28 "aumenta a sala do Ormathulak"): the committed Molten Altar is what
    its arena spec gives (build --check: overlay chunk and plan byte for byte), the donor's cut keeps its bytes, the room
    fills its box, the overlay replaces the cut's east wall (doors of floor), every wall piece is map_tile_rules.wall_piece
    of its neighbours (the cut's walls counted), every border piece on a lava tile is map_tile_rules.border_pieces of the
    rock round it, the boss in the middle of the arena on bare floor, 450-700 walkable tiles of fighting floor; on a
    synthetic cut: the build, the merge in compile, validate on a missing overlay chunk, the refusals (an id on neither
    list, a boss off the floor, a door off the ring, an arena that reaches into the cut), a second build writes the same
  - O791 wings (area_import_arena.py, the four small hunts grown to a normal hunt size): each committed .wings gives the
    committed overlay chunk and plan byte for byte, the donors' cuts keep their bytes (held sha256), only blocking cut
    tiles of a takeover rectangle are replaced, the walkable area joined to the arrival is 2-3.2 x the cut's and a full
    sweep is 45-300 s, 4.2-4.6 monsters per 100 walkable tiles, every spawn point on the joined area and none within 2
    tiles of a clear point (the lair portal), the camp is the cut's, every border piece of the wings is border_pieces of
    its neighbours' grounds and every wall piece wall_piece of its neighbours, ids on the spec's lists; refusals (a wing
    box over the cut, a wing no walkable cut tile faces) and determinism on the Emberwell spec
"""
import glob, hashlib, json, os, re, struct, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import area_import as A
import area_plan_compile as PC

FAILED = []


def check(cond, msg):
    if not cond:
        FAILED.append(msg)
        print('FAIL: ' + msg)


def plans():
    out = {}
    for p in sorted(glob.glob(os.path.join(HERE, 'areaplan', 'plans', '*.json'))):
        d = json.load(open(p, encoding='utf-8'))
        if A.is_import(d):
            out[d['id']] = (p, d)
    return out


def monster_names():
    names = set()
    for p in glob.glob(os.path.join(SERVER, 'data', 'monster', '**', '*.xml'), recursive=True):
        m = re.search(r'<monster[^>]*\bname="([^"]+)"', open(p, encoding='latin-1').read(800))
        if m:
            names.add(m.group(1).lower())
    pool = open(os.path.join(SERVER, 'data', 'scripts', 'chaos', 'bounty_pool.lua'), encoding='utf-8').read()
    names |= {m.lower() for m in re.findall(r'\{name = "([^"]+)", level = ', pool)}
    return names


def boxes():
    out = []
    for d in ('plans', 'chronicle', 'rooms', 'annexes', 'events', 'import_rooms'):
        for p in glob.glob(os.path.join(HERE, 'areaplan', d, '*.json')):
            plan = json.load(open(p, encoding='utf-8'))
            o = plan.get('origin')
            if not o or 'size' not in plan:
                continue
            f = max(1, int(plan.get('floors', 1) or 1))
            z = o.get('z', 7)
            # the floors a plan may use: up or down from its origin floor by its floor count (either way, to be safe)
            out.append((plan['id'], o['x'], o['y'], o['x'] + plan['size'][0] - 1, o['y'] + plan['size'][1] - 1, z - f + 1, z + f - 1))
    return out


def near_floor(a_lo, a_hi, b_lo, b_hi):
    """two floor ranges within one floor of each other (a stair or a hole shows the next floor; two floors apart
    nothing of the other area is drawn: above ground the client draws no floor below, under ground the floor above is
    hidden by the floor between)"""
    return a_lo - 1 <= b_hi and b_lo - 1 <= a_hi


# the committed hunts (O335) before room mode (O790): chunk files, plans and the files `compile` writes
HELD = {
    'imports/brickhold_depths.otbm.xz': '9be70be6b651ad90cfa3298ead80c89905fc9791a6ca966182dfcfc54b2956dc',
    'imports/cinderbrick_halls.otbm.xz': 'b805fcf5c670ac1422329d71c4a748c30ca13b39004a259f7c5feb1df4ebc3d3',
    'imports/dunereach_isle.otbm.xz': 'b7fc2b1beb1e6afd3dd85a9623a0bd01cb1df0d4f59bd593af75421fabbeb1cb',
    'imports/rimewind_isle.otbm.xz': 'ee99c97ce54d1624b4b18e968e27b82c7d5a0a4a9e4742c93e25ba02af63d5ee',
    'plans/brickhold_depths.json': 'f9e746003d51024f844b527e5a2a60f839ffa696cf48b166b9c2a240fc8334bb',
    'plans/cinderbrick_halls.json': 'f161274987a806d9d527226497adad047c0415265cea23ef3af72cf7c15f6d71',
    'plans/dunereach_isle.json': '3dd8113f871d21701ff7b34163c90629e03bf72d3280215f4d4079cb94b2d889',
    'plans/rimewind_isle.json': 'fb6ec29e3a2ddc17f1e8b5f982dd60a6639ffb9e83a4109b755a9e53b470f1e4',
}
HELD_COMPILED = {
    'brickhold_depths-spawn.xml': 'b3fe8265d9d4f646500c186c90ca112a10957c953177fddbde4e29f8bda77112',
    'brickhold_depths.json': '1c0b90a9554c9db4501bcfdf6596e7f82fc367447709a697779623fe7b803fbb',
    'brickhold_depths.otbm': '06603af05a89670e64e8858af882efa7852bfd1a411e45fad2fef09bdd94fce1',
    'cinderbrick_halls-spawn.xml': '3050548c12cb37ed774c07404d7a1691271b91effc1bfdfacd9a7bbe5d92affb',
    'cinderbrick_halls.json': 'ae93ef9ad1fd6acd167903e4ba816f65a4e0a765adf23b0cc1b31afe5bc501d9',
    'cinderbrick_halls.otbm': '6cb1470a30b33b78189cab9ddc8d4e5effeeccc8d4ec4125738f63baad24b826',
    'dunereach_isle-spawn.xml': '229e92559d4c9726fe05667614c9a6f251f8e0b0f6a1014459c58c3370167afa',
    'dunereach_isle.json': '19664324737d0697428c5b78d0f3106b70e06ea1de6e565e66311aab151ab490',
    'dunereach_isle.otbm': '83b12b401e6f79c8f8346edb070bf7ac4be98a07de13d137133cf636e56fe4e3',
    'rimewind_isle-spawn.xml': '85aea52a5eb6d89c93c9fb92955f5ccd8c4f9874fe1ae1d54b7823fa52b95944',
    'rimewind_isle.json': 'cc1466487dd610a5324010bb3f502e8da8d842916a6e97faac80340607d2177a',
    'rimewind_isle.otbm': '407e1ea3929823956d01841a49d9570d80225686310abbffbc13b835b8662205',
}


CUT_SHA = 'dbde72669c00e7f056a556b6b842ab1bc2005ed0922e29cc8a1366bca59c403e'   # the donor's cut of the Molten Altar (O791): the arena never touches it (its gates lead to the moved Emberwell camp)


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def held_hunts(imp):
    for rel, want in sorted(HELD.items()):
        check(sha(os.path.join(HERE, 'areaplan', rel)) == want, 'O790: %s keeps its bytes' % rel)
    out = tempfile.mkdtemp()
    for pid, (path, plan) in imp.items():
        check('kind' not in plan and A.kind_of(plan) == 'hunt', '%s: a hunt plan has no kind field (the default)' % pid)
        A.compile_plan(path, out)
    for name, want in sorted(HELD_COMPILED.items()):
        p = os.path.join(out, name)
        check(os.path.isfile(p) and sha(p) == want, 'O790: compiled %s keeps its bytes' % name)


# ------------------------------------------------------------------------------------------------ room mode (O790)
GROUND, WALL, DECOR, TELE = 100, 200, 300, 1387
N_IDS = 2000


def fake_tables():
    """(db, it, analyze, itemdb) as extract reads them, for four ids: a walkable ground, a wall, a decoration and a
    teleport (otb group 7)"""
    import numpy as np
    classes = ['none', 'ground', 'border', 'wall', 'nature', 'furniture', 'floorchg', 'door', 'light', 'top', 'splash', 'other']
    C = {c: i for i, c in enumerate(classes)}
    known = np.zeros(N_IDS, bool)
    group = np.zeros(N_IDS, np.int64)
    cls = np.zeros(N_IDS, np.int64)
    for sid, g, c in ((GROUND, 1, 'ground'), (WALL, 0, 'wall'), (DECOR, 0, 'furniture'), (TELE, A.TELE_GROUP, 'other')):
        known[sid], group[sid], cls[sid] = True, g, C[c]
    db = types.SimpleNamespace(known=known, group=group, cls=cls, name=[''] * N_IDS)
    is_wall = np.zeros(N_IDS, bool)
    is_wall[WALL] = True
    block = is_wall.copy()
    it = types.SimpleNamespace(block=block, gcat=np.zeros(N_IDS, np.int64), is_wall=is_wall)
    analyze = types.SimpleNamespace(G={'water': 5, 'lava': 6})
    itemdb = types.SimpleNamespace(C=C)
    return db, it, analyze, itemdb


def source_otbm(tiles):
    """a synthetic source map: tiles {(x, y, z): {'ground', 'items': [(id, attrs)], 'flags', 'house'}}; a tile with a
    house id is written as a house tile node (14)"""
    import areagen_export as AX
    root = AX.Node(0, struct.pack('<IHHII', 2, AX.MAP_W, AX.MAP_H, AX.ITEMS_MAJOR, AX.ITEMS_MINOR))
    md = root.add(AX.Node(2, AX._str_attr(1, 'synthetic source')))
    cur_key, cur = None, None
    for k in sorted(tiles, key=lambda t: (t[2], t[1] & 0xFF00, t[0] & 0xFF00, t[1], t[0])):
        t = tiles[k]
        akey = (k[0] & 0xFF00, k[1] & 0xFF00, k[2])
        if akey != cur_key:
            cur_key = akey
            cur = md.add(AX.Node(4, struct.pack('<HHB', akey[0], akey[1], akey[2])))
        payload = bytes([k[0] & 0xFF, k[1] & 0xFF])
        if t.get('house'):
            payload += struct.pack('<I', t['house'])
        if t.get('flags'):
            payload += bytes([3]) + struct.pack('<I', t['flags'])
        payload += bytes([9]) + struct.pack('<H', t['ground'])
        node = cur.add(AX.Node(14 if t.get('house') else 5, payload))
        for iid, attrs in t.get('items', []):
            p = struct.pack('<H', iid)
            if attrs.get('tele'):
                p += bytes([8]) + struct.pack('<HHB', *attrs['tele'])
            node.add(AX.Node(6, p))
    md.add(AX.Node(12))
    out = bytearray(b'\x00\x00\x00\x00')
    root.write(out)
    return bytes(out)


RX0, RY0, RX1, RY1, RZ = 1000, 2000, 1019, 2014, 7
ROOM_ORIGIN = {'x': 5100, 'y': 5200, 'z': 7}
TELES = {(1003, 2003): (1015, 2010, 7),      # inside the cut: moves with it
         (1004, 2003): (500, 500, 7),        # outside: mapped
         (1005, 2003): (600, 600, 6),        # outside, another floor: mapped
         (1006, 2003): (700, 700, 7)}        # outside: refused until mapped


def room_source(house_at=None):
    tiles = {}
    for x in range(RX0 - 3, RX1 + 4):
        for y in range(RY0 - 3, RY1 + 4):
            edge = x in (RX0, RX1) or y in (RY0, RY1)
            t = dict(ground=GROUND, items=[(WALL, {})] if edge else [], flags=0)
            if RX0 + 5 <= x <= RX0 + 10 and RY0 + 5 <= y <= RY0 + 9:
                t['flags'] = 1                              # protection zone
            if (x, y) in ((RX0 + 2, RY0 + 10), (RX0 + 3, RY0 + 10)):
                t['flags'] = 1 | 8                          # protection zone and no-logout
            if (x, y) == (RX0 + 12, RY0 + 12):
                t['flags'] = 16                             # a PvP tile: not kept
            if (x, y) in TELES:
                t['items'] = [(TELE, {'tele': TELES[(x, y)]})]
            if (x, y) == (RX0 + 14, RY0 + 4):
                t['items'] = [(DECOR, {})]
            tiles[(x, y, RZ)] = t
    tiles[(RX1 + 2, RY0, RZ)]['house'] = 9                  # a house tile outside the cut does not matter
    if house_at:
        tiles[house_at + (RZ,)]['house'] = 4
    return tiles


def room_spec(rows):
    return dict(id='synthetic_room', name='Synthetic Room', biome='temple', kind='room', source={'map': 'synthetic'},
                z=RZ, rect=[RX0, RY0, RX1, RY1], origin=dict(ROOM_ORIGIN), arrival=[RX0 + 7, RY0 + 7],
                teleports=[{'from': list(a), 'to': list(b)} for a, b in rows])


def run_room(tmp, src_tiles, spec):
    src = os.path.join(tmp, 'source.otbm')
    open(src, 'wb').write(source_otbm(src_tiles))
    sp = os.path.join(tmp, 'room.spec')
    json.dump(spec, open(sp, 'w', encoding='utf-8'))
    plans_dir, chunks = os.path.join(tmp, 'plans'), os.path.join(tmp, 'imports')
    logs = []
    try:
        plan = A.extract(sp, src, tmp, out_plans=plans_dir, out_chunks=chunks, log=logs.append, tables=fake_tables())
        return plan, None, logs, os.path.join(plans_dir, spec['id'] + '.json')
    except A.ImportError_ as e:
        return None, str(e), logs, None


def ours(x, y):
    return (x - RX0 + ROOM_ORIGIN['x'], y - RY0 + ROOM_ORIGIN['y'], ROOM_ORIGIN['z'])


def room_checks():
    import map_write_guard as G
    two = [((500, 500, 7), (32010, 31020, 7)), ((600, 600, 6), (32040, 31050, 6))]
    # three teleports outside, two mapped: refused, the unmapped one named
    plan, err, _l, _p = run_room(tempfile.mkdtemp(), room_source(), room_spec(two))
    check(plan is None and err and '700,700,7' in err and '500,500,7' not in err and '1 teleport destination' in err,
          'room: an unmapped teleport destination is refused and named (%s)' % err)
    # all three mapped: extracted
    tmp = tempfile.mkdtemp()
    rows = two + [((700, 700, 7), (32070, 31080, 7))]
    plan, err, logs, plan_path = run_room(tmp, room_source(), room_spec(rows))
    check(plan is not None, 'room: extracted with every destination mapped (%s)' % err)
    if plan is None:
        return
    check(plan['kind'] == 'room' and plan['spawns'] == [] and 'exit' not in plan and 'mix' not in plan, 'room: no spawn, no exit, no mix')
    check(A.validate(plan, plan_path) == [], 'room: the plan validates (%s)' % A.validate(plan, plan_path))
    rep = {tuple(t['at']): t for t in plan['teleports']}
    check(len(rep) == 4, 'room: four teleports reported (%d)' % len(rep))
    want = {ours(1003, 2003): (ours(1015, 2010), 'inside'), ours(1004, 2003): ((32010, 31020, 7), 'mapped'),
            ours(1005, 2003): ((32040, 31050, 6), 'mapped'), ours(1006, 2003): ((32070, 31080, 7), 'mapped')}
    for at, (to, how) in want.items():
        r = rep.get(at)
        check(r is not None and tuple(r['to']) == to and r['how'] == how, 'room: teleport at %s -> %s (%s): %s' % (at, to, how, r))
    check(sum('teleport at' in l for l in logs) == 4, 'room: each teleport destination is on the log')
    out = os.path.join(tmp, 'out')
    man = A.compile_plan(plan_path, out)
    check(man['exit'] is None and man['spawns'] == 0 and man['kind'] == 'room', 'room: the manifest has no exit and no spawn')
    check(re.search(r'<monster', open(os.path.join(out, 'synthetic_room-spawn.xml')).read()) is None, 'room: an empty spawn file')
    data = open(os.path.join(out, 'synthetic_room.otbm'), 'rb').read()
    _h, tiles, problems = PC.read_otbm_full(data)
    check(not problems, 'room: planner OTBM (%s)' % problems[:1])
    check(len(tiles) == (RX1 - RX0 + 1) * (RY1 - RY0 + 1), 'room: the whole rectangle stays (%d tiles)' % len(tiles))
    pz = {p for p, t in tiles.items() if t['flags'] & 1}
    check(pz == {ours(x, y) for x in range(RX0 + 5, RX0 + 11) for y in range(RY0 + 5, RY0 + 10)} | {ours(RX0 + 2, RY0 + 10), ours(RX0 + 3, RY0 + 10)},
          'room: the protection zone tiles of the source stay (%d)' % len(pz))
    check({p for p, t in tiles.items() if t['flags'] & 8} == {ours(RX0 + 2, RY0 + 10), ours(RX0 + 3, RY0 + 10)}, 'room: the no-logout tiles stay')
    check(all(t['flags'] & ~(1 | 8) == 0 for t in tiles.values()), 'room: no other tile flag (the PvP tile lost its flag)')
    got = {p: a['tele'] for p, t in tiles.items() for i, a in t['items'] if a.get('tele') and i == TELE}
    check(got == {at: to for at, (to, _h2) in want.items()}, 'room: the teleports carry their rewritten destinations (%s)' % got)
    check(plan['stats']['pz'] == len(pz) and plan['stats']['teleports'] == 4, 'room: the stats count flags and teleports')
    # validate: a room with spawns or an exit, a teleport named inside that leads out
    bad = dict(plan, spawns=[{'monster': 'x', 'points': []}], exit={'aid': A.EXIT_AID, 'at': plan['arrival']})
    errs = A.validate(bad)
    check(any('no spawns' in e for e in errs) and any('no exit' in e for e in errs), 'room: validate refuses spawns and an exit (%s)' % errs)
    bad = dict(plan, teleports=[dict(plan['teleports'][0], to=[1, 1, 7], how='inside')])
    check(any('named inside' in e for e in A.validate(bad)), 'room: validate refuses an inside teleport that leads out')
    check(A.validate(dict(plan, kind='plaza')) != [], 'room: an unknown kind is refused')
    # a house tile in the cut: refused
    plan2, err2, _l, _p = run_room(tempfile.mkdtemp(), room_source(house_at=(RX0 + 8, RY0 + 3)), room_spec(rows))
    check(plan2 is None and err2 and 'house' in err2 and '%d,%d,%d' % (RX0 + 8, RY0 + 3, RZ) in err2,
          'room: a cut with a house tile is refused, the tile named (%s)' % err2)
    # the compiled room placed on a synthetic world: the guard passes it and refuses a fault on a far tile
    world = {(x, y, 7): dict(ground=GROUND, items=[], flags=0) for x in range(4990, 5010) for y in range(5190, 5210)}
    world[(6500, 6500, 7)] = dict(ground=GROUND, items=[(DECOR, {})], flags=0)
    old = os.path.join(tmp, 'world.otbm')
    open(old, 'wb').write(PC.otbm_bytes('w', 'w', 'synthetic world', world, 'w-spawn.xml', 'w-house.xml'))
    placed = dict(world)
    placed.update(tiles)
    new = os.path.join(tmp, 'world.new.otbm')
    open(new, 'wb').write(PC.otbm_bytes('w', 'w', 'synthetic world', placed, 'w-spawn.xml', 'w-house.xml'))
    try:
        G.check(old, new, add=set(tiles))
        ok = True
    except G.GuardError as e:
        ok = False
        print(e)
    check(ok, 'room: the guard passes the room placed on the world')
    faulty = dict(placed)
    faulty[(6500, 6500, 7)] = dict(ground=GROUND, items=[], flags=0)
    open(new, 'wb').write(PC.otbm_bytes('w', 'w', 'synthetic world', faulty, 'w-spawn.xml', 'w-house.xml'))
    try:
        G.check(old, new, add=set(tiles))
        msg = None
    except G.GuardError as e:
        msg = str(e)
    check(msg is not None and '6500,6500,7' in msg, 'room: the guard refuses a fault on a far tile (%s)' % msg)


XML_TELE, PICKUP = 1500, 1600


def o791_tables():
    """fake_tables plus a teleport of items.xml type only (otb group 0, as the donated map's magic forcefield) and a
    pickupable decoration (otb flag 32)"""
    import numpy as np
    db, it, analyze, itemdb = fake_tables()
    for sid in (XML_TELE, PICKUP):
        db.known[sid], db.group[sid], db.cls[sid] = True, 0, itemdb.C['furniture']
    db.flags = np.zeros(N_IDS, np.int64)
    db.flags[PICKUP] = A.FLAG_PICKUP
    db.xml_teleports = {XML_TELE}
    return db, it, analyze, itemdb


def o791_checks():
    tmp = tempfile.mkdtemp()
    xml = os.path.join(tmp, 'items.xml')
    open(xml, 'w').write('<items>\n<item id="10" name="ladder" />\n<item id="11" name="field">\n'
                         '\t<attribute key="type" value="teleport" />\n</item>\n<item id="12" name="door">\n'
                         '\t<attribute key="type" value="door" />\n</item>\n<item fromid="20" toid="22" name="gates">\n'
                         '\t<attribute key="type" value="teleport" />\n</item>\n</items>\n')
    check(A.xml_teleports(xml) == {11, 20, 21, 22}, 'O791: items.xml teleports, a self-closing item before one is not one (%s)'
          % sorted(A.xml_teleports(xml)))
    # a hunt cut: the items.xml teleport and the pickupable go
    src = room_source()
    src[(RX0 + 4, RY0 + 6, RZ)]['items'] = [(XML_TELE, {'tele': (1, 1, 7)})]
    src[(RX0 + 5, RY0 + 6, RZ)]['items'] = [(PICKUP, {})]
    src[(RX0 + 6, RY0 + 6, RZ)]['items'] = [(DECOR, {})]
    db, it, analyze, itemdb = o791_tables()
    spec = dict(room_spec([]), rect=[RX0, RY0, RX1, RY1])
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'map'))
    import otbm
    sp = os.path.join(tmp, 'hunt_source.otbm')
    open(sp, 'wb').write(source_otbm(src))
    tiles, _walk = A.convert(otbm.load_map(sp), spec, db, it, analyze, itemdb)
    ids = {i for t in tiles.values() for i, _a in t['items']}
    check(XML_TELE not in ids and TELE not in ids and PICKUP not in ids and DECOR in ids,
          'O791: a hunt cut drops the items.xml teleport, the otb teleport and the pickupable item, keeps the decoration (%s)' % sorted(ids))
    # a room: removed teleports, the exact protection zone, the boss
    rows = [((500, 500, 7), (32010, 31020, 7)), ((600, 600, 6), None), ((700, 700, 7), None)]
    spec = room_spec([])
    spec['teleports'] = [{'from': list(a), 'to': list(b) if b else None} for a, b in rows]
    spec['pz'] = [[RX0 + 6, RY0 + 6, RX0 + 8, RY0 + 8]]
    spec['boss'] = {'monster': 'Ormathulak', 'at': [RX0 + 14, RY0 + 10], 'respawn': 14400}
    plan, err, logs, plan_path = run_room(tmp, room_source(), spec)
    check(plan is not None, 'O791: the room extracts (%s)' % err)
    if plan is None:
        return
    check(plan['stats'].get('teleports_removed') == 2 and len(plan['teleports']) == 2, 'O791: two teleports removed, two kept (%s)' % plan['stats'])
    check(sum('removed' in l for l in logs) == 2, 'O791: each removed teleport is on the log')
    check(plan['boss'] == {'monster': 'Ormathulak', 'at': list(ours(RX0 + 14, RY0 + 10)), 'respawn': 14400}, 'O791: the plan\'s boss block (%s)' % plan.get('boss'))
    check(A.validate(plan, plan_path) == [], 'O791: the room with a boss validates (%s)' % A.validate(plan, plan_path))
    out = os.path.join(tmp, 'out791')
    man = A.compile_plan(plan_path, out)
    sx = open(os.path.join(out, 'synthetic_room-spawn.xml')).read()
    check(sx.count('<monster ') == 1 and 'name="Ormathulak"' in sx and 'spawntime="14400"' in sx
          and 'centerx="%d" centery="%d" centerz="%d"' % ours(RX0 + 14, RY0 + 10) in sx, 'O791: the spawn file holds the boss')
    check(man['boss'] == {'monster': 'Ormathulak', 'at': list(ours(RX0 + 14, RY0 + 10)), 'spawntime': 14400} and man['spawns'] == 1,
          'O791: the manifest names the boss (%s)' % man['boss'])
    _h, tiles, _p = PC.read_otbm_full(open(os.path.join(out, 'synthetic_room.otbm'), 'rb').read())
    pz = {p for p, t in tiles.items() if t['flags'] & A.TF_PZ}
    check(pz == {ours(x, y) for x in range(RX0 + 6, RX0 + 9) for y in range(RY0 + 6, RY0 + 9)}, 'O791: the pz rectangles are the protection zone (%d)' % len(pz))
    check(all(t['flags'] & ~A.TF_PZ == 0 for t in tiles.values()), 'O791: with pz rectangles no other source flag stays')
    got = {p: a['tele'] for p, t in tiles.items() for i, a in t['items'] if a.get('tele')}
    check(set(got.values()) == {ours(1015, 2010), (32010, 31020, 7)}, 'O791: the removed teleports are gone from the tiles (%s)' % got)
    # validate: a boss on the arrival, outside the box, without a respawn
    for bad, word in ((dict(plan['boss'], at=plan['arrival']), 'arrival'), (dict(plan['boss'], at=[1, 1, 7]), 'outside'),
                      (dict(plan['boss'], respawn=5), 'respawn')):
        check(any(word in e for e in A.validate(dict(plan, boss=bad))), 'O791: validate refuses a boss %s' % word)
    # the boss on the protection zone: refused
    spec['boss'] = {'monster': 'Ormathulak', 'at': [RX0 + 7, RY0 + 7], 'respawn': 14400}
    p2, err2, _l, _p = run_room(tempfile.mkdtemp(), room_source(), spec)
    check(p2 is None and err2 and 'protection zone' in err2, 'O791: a boss on the protection zone is refused (%s)' % err2)
    # the committed imported rooms
    for path in sorted(glob.glob(os.path.join(HERE, 'areaplan', 'import_rooms', '*.json'))):
        rp = json.load(open(path, encoding='utf-8'))
        check(A.is_import(rp) and A.kind_of(rp) == 'room' and A.validate(rp, path) == [], '%s: an imported room that validates' % rp['id'])
        a, b = tempfile.mkdtemp(), tempfile.mkdtemp()
        A.compile_plan(path, a)
        A.compile_plan(path, b)
        for name in sorted(os.listdir(a)):
            check(open(os.path.join(a, name), 'rb').read() == open(os.path.join(b, name), 'rb').read(), '%s: %s compiles to the same bytes' % (rp['id'], name))
        _h, rt, problems = PC.read_otbm_full(open(os.path.join(a, rp['id'] + '.otbm'), 'rb').read())
        check(not problems and all(not at.get('aid') and not at.get('uid') for t in rt.values() for _i, at in t['items']),
              '%s: planner OTBM, no action or unique id' % rp['id'])
        ids = [t['ground'] for t in rt.values()] + [i for t in rt.values() for i, _a in t['items']]
        check(max(ids) <= 29926, '%s: only ids of the base items range (max %d)' % (rp['id'], max(ids)))


def arena_spec_small():
    """an arena of 5 x 3 east of a synthetic cut of 6 x 5 (hall walls 50, floor 10, lava 20)"""
    return dict(room='syn_altar', chunk='syn_altar_arena.otbm.xz', box=[100, 98, 113, 106], takeover_x=105, interior=[106, 100],
                rows=['..r..', '.r~r.', '.....'], doors=[[105, 101]], boss=[108, 102], floor=[[10, 1], [11, 1]], rock=[[30, 1]],
                lava=[[20, 1]], walls=dict(pole=51, horizontal=52, vertical=53, corner=54), wall_ids=[50, 51, 52, 53, 54],
                border=dict(n=61, e=62, s=63, w=64, cnw=65, cne=66, csw=67, cse=68, dnw=69, dne=70, dsw=71, dse=72),
                props=dict(o=[80], c=[81]), blocking=[20, 50, 51, 52, 53, 54, 80, 81],
                walkable=[10, 11, 30, 1387] + list(range(61, 73)), seed='syn')


def arena_checks():
    import area_import_arena as AA
    import map_tile_rules as MR
    # the committed Molten Altar
    spec_path = os.path.join(HERE, 'areaplan', 'imports', 'molten_altar.arena')
    ok, plan, overlay = AA.build(spec_path, check=True, log=lambda s: None)
    check(ok, 'O791 arena: the committed overlay chunk and plan are what molten_altar.arena gives (area_import_arena.py build --check)')
    check(sha(os.path.join(HERE, 'areaplan', 'imports', 'molten_altar.otbm.xz')) == '%s' % CUT_SHA, 'O791 arena: the donor\'s cut keeps its bytes')
    spec = json.load(open(spec_path, encoding='utf-8'))
    path = os.path.join(HERE, 'areaplan', 'import_rooms', 'molten_altar.json')
    _h, tiles, problems = PC.read_otbm_full(A.merged_chunk(plan, path))
    cut = AA.read_tiles(os.path.join(HERE, 'areaplan', 'imports', plan['chunk']))
    w, h = plan['size']
    o = plan['origin']
    check(not problems and len(tiles) == w * h == plan['stats']['tiles'], 'O791 arena: the room fills its box %s (%d tiles)' % (plan['size'], len(tiles)))
    check(all((x, y, o['z']) in tiles for x in range(o['x'], o['x'] + w) for y in range(o['y'], o['y'] + h)), 'O791 arena: no hole in the box')
    check(set(cut) - set(overlay) <= set(tiles) and all(tiles[p] == cut[p] for p in set(cut) - set(overlay)),
          'O791 arena: every cut tile west of the arena stays as the donor drew it')
    wall_ids = set(spec['wall_ids'])
    for d in spec['doors']:
        t = tiles[(d[0], d[1], o['z'])]
        check(t['ground'] in [g for g, _w in spec['floor']] and not t['items'], 'O791 arena: the door %s is bare floor' % d)

    def wall(x, y):
        t = tiles.get((x, y, o['z']))
        return t is not None and any(i in wall_ids for i, _a in t['items'])
    inv = {v: k for k, v in spec['walls'].items()}
    bad = [p for p, t in overlay.items() for i, _a in t['items'] if i in inv
           and inv[i] != MR.wall_piece(wall(p[0], p[1] - 1), wall(p[0] + 1, p[1]), wall(p[0], p[1] + 1), wall(p[0] - 1, p[1]))]
    check(not bad, 'O791 arena: every wall piece of the overlay is wall_piece of its neighbours (%s)' % bad[:3])
    rock = {g for g, _w in spec['rock']}
    binv = {v: k for k, v in spec['border'].items()}

    def rk(x, y):
        t = tiles.get((x, y, o['z']))
        return t is not None and t['ground'] in rock
    bad = []
    for (x, y, z), t in overlay.items():
        got = sorted(binv[i] for i, _a in t['items'] if i in binv)
        want = sorted(MR.border_pieces(rk(x, y - 1), rk(x + 1, y), rk(x, y + 1), rk(x - 1, y), rk(x + 1, y - 1), rk(x - 1, y - 1),
                                       rk(x + 1, y + 1), rk(x - 1, y + 1))) if t['ground'] in {g for g, _w in spec['lava']} else []
        if got != want:
            bad.append((x, y))
    check(not bad, 'O791 arena: every border piece is border_pieces of the rock round its lava tile (%s)' % bad[:3])
    a = plan['overlay']['arena']
    bp = tuple(plan['boss']['at'])
    check(450 <= a['walkable'] <= 700 and a['near_boss'] >= 100, 'O791 arena: 450-700 walkable tiles of fighting floor, 100 near the boss (%s)' % a)
    check(2 * bp[0] == a['box'][0] + a['box'][2] and 2 * bp[1] == a['box'][1] + a['box'][3] and tiles[bp]['items'] == [],
          'O791 arena: the boss on bare floor in the middle of the arena %s' % (bp,))
    check(plan['stats']['joined'] == plan['stats']['walkable'] and plan['stats']['pz'] == 21, 'O791 arena: every walkable tile joined, the antechamber as it was')
    # a synthetic cut
    tmp = tempfile.mkdtemp()
    rooms, chunks = os.path.join(tmp, 'areaplan', 'import_rooms'), os.path.join(tmp, 'areaplan', 'imports')
    os.makedirs(rooms)
    os.makedirs(chunks)
    z = 7
    cut = {}
    for x in range(100, 106):
        for y in range(99, 104):
            edge = x in (100, 105) or y in (99, 103)
            cut[(x, y, z)] = dict(ground=20 if edge else 10, items=[(50, {})] if edge else [], flags=1 if (x, y) == (101, 101) else 0)
    import lzma
    with lzma.open(os.path.join(chunks, 'syn_altar.otbm.xz'), 'wb') as f:
        f.write(PC.otbm_bytes('Syn', 'syn_altar', 'cut', cut, 's.xml', 'h.xml'))
    base = dict(schema=A.SCHEMA, kind='room', id='syn_altar', name='Syn Altar', biome='lava', size=[6, 5], floors=1,
                origin=dict(x=100, y=99, z=z), arrival=[101, 101, z], entry={'zone': 'imported'}, zones=[], chunk='syn_altar.otbm.xz',
                source=dict(map='synthetic', z=z, rect=[0, 0, 5, 4]), spawns=[], teleports=[], notes='',
                stats=dict(tiles=30, walkable=12, joined=12, pz=1, nologout=0, teleports=0),
                boss=dict(monster='Ormathulak', at=[103, 101, z], respawn=14400), level=[620, 720])
    pp = os.path.join(rooms, 'syn_altar.json')
    open(pp, 'w').write(json.dumps(base, indent=1) + '\n')
    sp = os.path.join(chunks, 'syn_altar.arena')
    sspec = arena_spec_small()
    open(sp, 'w').write(json.dumps(sspec))
    ok, sp_plan, sov = AA.build(sp, plans=rooms, chunks=chunks, log=lambda s: None)
    check(ok and sp_plan['size'] == [14, 9] and sp_plan['origin']['y'] == 98 and sp_plan['boss']['at'] == [108, 102, z],
          'arena (synthetic): the box grows to the spec, the boss moves (%s %s)' % (sp_plan['size'], sp_plan['boss']))
    check(A.validate(sp_plan, pp) == [], 'arena (synthetic): the plan validates (%s)' % A.validate(sp_plan, pp))
    out = os.path.join(tmp, 'out')
    A.compile_plan(pp, out)
    _h, st, _p = PC.read_otbm_full(open(os.path.join(out, 'syn_altar.otbm'), 'rb').read())
    check(len(st) == 14 * 9 and st[(105, 101, z)]['items'] == [] and st[(105, 101, z)]['ground'] in (10, 11),
          'arena (synthetic): compile lays the overlay over the cut, the door is floor (%d tiles)' % len(st))
    check(st[(101, 101, z)] == cut[(101, 101, z)] and st[(100, 101, z)] == cut[(100, 101, z)], 'arena (synthetic): the cut west of takeover_x stays')
    check([i for i, _a in st[(105, 99, z)]['items']] == [52] and [i for i, _a in st[(105, 103, z)]['items']] == [54],
          'arena (synthetic): where the hall walls meet the arena wall (%s %s)' % (st[(105, 99, z)], st[(105, 103, z)]))
    check([i for i, _a in st[(105, 100, z)]['items']] == [53] and [i for i, _a in st[(111, 99, z)]['items']] == [52]
          and [i for i, _a in st[(111, 103, z)]['items']] == [54], 'arena (synthetic): walls by wall_piece')
    got = sorted(i for i, _a in st[(108, 101, z)]['items'])
    check(got == sorted(spec_pieces(MR, sspec, ['n', 'e', 'w'])), 'arena (synthetic): the pool\'s border pieces (%s)' % got)
    check(sp_plan['stats']['walkable'] == sp_plan['stats']['joined'] == 12 + 1 + 14 and sp_plan['overlay']['arena']['walkable'] == 14,
          'arena (synthetic): the walkable counts (%s, %s)' % (sp_plan['stats'], sp_plan['overlay']['arena']))
    before = (open(pp, 'rb').read(), open(os.path.join(chunks, 'syn_altar_arena.otbm.xz'), 'rb').read())
    ok2, _p2, _o2 = AA.build(sp, plans=rooms, chunks=chunks, check=True, log=lambda s: None)
    AA.build(sp, plans=rooms, chunks=chunks, log=lambda s: None)
    check(ok2 and before == (open(pp, 'rb').read(), open(os.path.join(chunks, 'syn_altar_arena.otbm.xz'), 'rb').read()),
          'arena (synthetic): a second build gives the same bytes, --check passes')
    # refusals
    for change, word in ((dict(walkable=[10, 11, 1387]), 'neither'), (dict(boss=[107, 101]), 'bare floor'),
                         (dict(doors=[[108, 102]]), 'ring'), (dict(takeover_x=107), 'touch the cut')):
        bad_spec = dict(sspec, **change)
        open(sp, 'w').write(json.dumps(bad_spec))
        try:
            AA.build(sp, plans=rooms, chunks=chunks, log=lambda s: None)
            err = None
        except AA.ArenaError as e:
            err = str(e)
        check(err is not None and word in err, 'arena (synthetic): refused: %s (%s)' % (word, err))
    os.remove(os.path.join(chunks, 'syn_altar_arena.otbm.xz'))
    check(any('overlay chunk' in e for e in A.validate(sp_plan, pp)), 'arena (synthetic): validate names a missing overlay chunk')
    check(any('overlay' in e for e in A.validate(dict(sp_plan, overlay={'chunk': 'syn_altar.otbm.xz'}))), 'arena (synthetic): the overlay is a chunk of its own')


# ------------------------------------------------------------------------------------------------ O791 wings of the hunts
# the donors' cuts of the four hunts that grew by wings (O791 follow-up): the wings never touch them (Sinkmire, Emberwell
# and Hushvault moved by whole tiles to keep 10 tiles from the other areas: the same tiles at the new place)
WINGS_CUT_SHA = {
    'emberwell_grotto.otbm.xz': '133ab178013e1209c5579d0dbc6b6b8fb0415f9fffdf0bc443691b9744535d47',
    'fernshadow_isle.otbm.xz': 'c4f482774c928f48b745d78c3e4f727f6af2668dca6d61fd4bcf44585059f7e2',
    'hushvault_crypts.otbm.xz': 'd328d3cb8378281c732524ca26366b4a89158990ce09f981d1ef2bb6cb79c670',
    'sinkmire_rings.otbm.xz': '6d4fc7393a5a7bb7748c6f9070bc60e38eb2e63702e881fd50062bc88c8a4388',
}
WINGS_SWEEP = 45     # audit_hunts.py MIN_SWEEP: a full sweep under 45 s is `small`
WINGS_TPS = {        # tiles a second at the hunt's level (audit_hunts.py: the progression model's walk speed)
    'emberwell_grotto': 7.14, 'sinkmire_rings': 8.33, 'hushvault_crypts': 9.09, 'fernshadow_isle': 10.0,
}


def wings_checks():
    import area_import_arena as AA
    import map_tile_rules as MR
    specs = sorted(glob.glob(os.path.join(HERE, 'areaplan', 'imports', '*.wings')))
    check(len(specs) == 4, 'O791 wings: four hunts grow by wings (%d)' % len(specs))
    for name, want in sorted(WINGS_CUT_SHA.items()):
        check(sha(os.path.join(HERE, 'areaplan', 'imports', name)) == want, 'O791 wings: the donor\'s cut %s keeps its bytes' % name)
    for sp in specs:
        spec = json.load(open(sp, encoding='utf-8'))
        hid = spec['hunt']
        ok, plan, overlay = AA.build_wings(sp, check=True, log=lambda s: None)
        check(ok, 'O791 wings: %s: the committed overlay chunk and plan are what %s gives (build --check)' % (hid, os.path.basename(sp)))
        hspec = json.load(open(os.path.join(HERE, 'areaplan', 'imports', hid + '.spec'), encoding='utf-8'))
        check(hspec.get('wings') == os.path.basename(sp), 'O791 wings: %s: the extract spec names its wings (a new extract builds them again)' % hid)
        path = os.path.join(HERE, 'areaplan', 'plans', hid + '.json')
        cut = AA.read_tiles(os.path.join(HERE, 'areaplan', 'imports', plan['chunk']))
        _h, tiles, problems = PC.read_otbm_full(A.merged_chunk(plan, path))
        check(not problems, '%s: the merged chunk is a planner OTBM' % hid)
        z = plan['origin']['z']
        # the cut stays, but the takeover rectangles (blocking cut tiles only)
        took = {(x, y, z) for r in spec.get('takeover', []) for x in range(r[0], r[2] + 1) for y in range(r[1], r[3] + 1)}
        walk_cut = AA.walkable_set(spec, cut)
        replaced = set(cut) & set(overlay)
        check(replaced <= took and not (replaced & walk_cut), 'O791 wings: %s: the overlay replaces only blocking cut tiles of its takeover (%d)' % (hid, len(replaced)))
        check(all(tiles[p] == cut[p] for p in set(cut) - set(overlay)), 'O791 wings: %s: every other cut tile stays as the donor drew it' % hid)
        # size: the walkable area joined to the arrival 2-3.2 x the cut's, a full sweep of 45 s or more
        st, ov = plan['stats'], plan['overlay']
        walk = AA.walkable_set(spec, tiles)
        region = A.joined(walk, tuple(plan['arrival']))
        check(st['walkable'] == len(region), 'O791 wings: %s: stats walkable is the joined region (%d / %d)' % (hid, st['walkable'], len(region)))
        check(2.0 * ov['cut_walkable'] <= st['walkable'] <= 3.2 * ov['cut_walkable'],
              'O791 wings: %s: walkable %d is 2-3.2 x the cut\'s %d' % (hid, st['walkable'], ov['cut_walkable']))
        sweep = st['walkable'] / 8.0 / WINGS_TPS[hid]
        check(WINGS_SWEEP <= sweep <= 300, 'O791 wings: %s: a full sweep of %.0f s is inside 45-300 s' % (hid, sweep))
        check(4.2 <= st['per100'] <= 4.6 and st['monsters'] == sum(s['count'] for s in plan['spawns']),
              'O791 wings: %s: the mix at 4.4 per 100 over the new area (%s)' % (hid, st['per100']))
        check(sum(w['walkable'] for w in ov['wings']) + ov['cut_walkable'] <= st['walkable'] + 10 * len(spec.get('takeover', [])) + 50,
              'O791 wings: %s: the wings\' walkable adds up (%s)' % (hid, ov['wings']))
        pts = [(p[0], p[1], z) for s in plan['spawns'] for p in s['points']]
        check(all(p in region for p in pts), 'O791 wings: %s: every spawn point on the joined area' % hid)
        for c in spec.get('clear', []):
            check(all(max(abs(p[0] - c[0]), abs(p[1] - c[1])) > 2 for p in pts), 'O791 wings: %s: no spawn point within 2 tiles of %s' % (hid, c))
        check(tiles[tuple(plan['arrival'])] == cut[tuple(plan['arrival'])] and tiles[tuple(plan['exit']['at'])] == cut[tuple(plan['exit']['at'])],
              'O791 wings: %s: the camp, arrival and exit portal are the cut\'s' % hid)
        check(not any(a.get('aid') or a.get('tele') or a.get('uid') for t in overlay.values() for _i, a in t['items']),
              'O791 wings: %s: no action id, teleport or unique id in the wings' % hid)
        # pieces by the rules, on our own tiles: mass and liquid borders from the neighbours' grounds, walls by wall_piece
        mass = {g for g, _w in spec['mass']['ground']} | set(spec['cut']['mass'])
        liq = {g for g, _w in spec.get('liquid', {}).get('ground', [])} | set(spec['cut']['liquid'])
        other = set(spec['cut'].get('other', []))
        land_ids = {g for g, _w in spec['floor']} | {g for g, _w in spec.get('room_floor', [])} | \
            {g for p in spec.get('patches', []) for g, _w in p['ground']}

        def gr(x, y):
            t = tiles.get((x, y, z))
            return None if t is None else t['ground']

        def nbs(x, y, test):
            return [test(gr(x + dx, y + dy)) for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (-1, -1), (1, 1), (-1, 1))]

        def is_land(g):
            return g is not None and g not in mass and g not in liq and g not in other
        bad = []
        minv = {v: k for k, v in spec['mass']['border'].items()}
        linv = {v: k for k, v in spec.get('liquid', {}).get('border', {}).items()}
        lon = spec.get('liquid', {}).get('on', 'land')
        wall_ids = set(spec.get('walls', {}).values())
        for (x, y, _z), t in overlay.items():
            ids = [i for i, _a in t['items']]
            if wall_ids & set(ids):
                continue    # a wall tile takes no border piece (the wall stands on the room floor)
            got = sorted(minv[i] for i in ids if i in minv)
            want = sorted(MR.border_pieces(*nbs(x, y, lambda g: g in mass))) if t['ground'] in land_ids else []
            if got != want:
                bad.append(('mass', x, y, got, want))
            if linv:
                got = sorted(linv[i] for i in ids if i in linv)
                if lon == 'land':
                    want = sorted(MR.border_pieces(*nbs(x, y, lambda g: g in liq))) if t['ground'] in land_ids else []
                else:
                    want = sorted(MR.border_pieces(*nbs(x, y, is_land))) if t['ground'] in liq else []
                if got != want:
                    bad.append(('liquid', x, y, got, want))
        check(not bad, 'O791 wings: %s: every border piece of the wings is border_pieces of its neighbours (%s)' % (hid, bad[:3]))
        if spec.get('walls'):
            winv = {v: k for k, v in spec['walls'].items()}

            def wl(x, y):
                t = tiles.get((x, y, z))
                return t is not None and any(i in winv for i, _a in t['items'])
            bad = [p for p, t in overlay.items() for i, _a in t['items'] if i in winv
                   and winv[i] != MR.wall_piece(wl(p[0], p[1] - 1), wl(p[0] + 1, p[1]), wl(p[0], p[1] + 1), wl(p[0] - 1, p[1]))]
            check(not bad, 'O791 wings: %s: every wall piece is wall_piece of its neighbours (%s)' % (hid, bad[:3]))
            check(ov['wings'][0]['rooms'] >= 4, 'O791 wings: %s: crypt rooms (%d)' % (hid, ov['wings'][0]['rooms']))
        # ids: only the base range, every id on the spec's lists
        ids = {t['ground'] for t in overlay.values()} | {i for t in overlay.values() for i, _a in t['items']}
        check(max(ids) <= 29926 and ids <= set(spec['blocking']) | set(spec['walkable']), 'O791 wings: %s: ids of the base range on the lists' % hid)
    # refusals on the Emberwell spec: a wing box over the cut, a wing that no walkable cut tile faces
    sp = os.path.join(HERE, 'areaplan', 'imports', 'emberwell_grotto.wings')
    spec = json.load(open(sp, encoding='utf-8'))
    plan = json.load(open(os.path.join(HERE, 'areaplan', 'plans', 'emberwell_grotto.json'), encoding='utf-8'))
    plan.pop('overlay', None)
    cut = AA.read_tiles(os.path.join(HERE, 'areaplan', 'imports', plan['chunk']))
    for box, word in (([18880, 14390, 18920, 14430], 'overlaps the cut box'), ([18750, 14200, 18820, 14300], 'no walkable tile')):
        bad_spec = dict(spec, wings=[dict(spec['wings'][0], box=box)])
        try:
            AA.Wings(bad_spec, plan, cut).generate()
            err = None
        except AA.ArenaError as e:
            err = str(e)
        check(err is not None and word in err, 'O791 wings: refused: %s (%s)' % (word, err))
    # the same spec twice gives the same tiles (the seed and the place pick every choice)
    w1, w2 = AA.Wings(spec, plan, cut), AA.Wings(spec, plan, cut)
    w1.generate()
    w2.generate()
    check(w1.tiles() == w2.tiles(), 'O791 wings: deterministic')


def spec_pieces(MR, spec, sides):
    """the border ids of a lava tile whose rock neighbours are `sides`"""
    f = {k: k in sides for k in ('n', 'e', 's', 'w', 'ne', 'nw', 'se', 'sw')}
    return [spec['border'][k] for k in MR.border_pieces(f['n'], f['e'], f['s'], f['w'], f['ne'], f['nw'], f['se'], f['sw'])]


def main():
    imp = plans()
    held_hunts(imp)
    room_checks()
    o791_checks()
    arena_checks()
    wings_checks()
    check(len(imp) >= 4, 'at least four imported plans (%d)' % len(imp))
    known = monster_names()
    others = boxes()
    for pid, (path, plan) in imp.items():
        check(A.validate(plan, path) == [], '%s: validates' % pid)
        a, b = tempfile.mkdtemp(), tempfile.mkdtemp()
        A.compile_plan(path, a)
        A.compile_plan(path, b)
        for name in sorted(os.listdir(a)):
            check(open(os.path.join(a, name), 'rb').read() == open(os.path.join(b, name), 'rb').read(), '%s: %s compiles to the same bytes' % (pid, name))
        _h, tiles, problems = PC.read_otbm_full(open(os.path.join(a, pid + '.otbm'), 'rb').read())
        check(not problems, '%s: planner OTBM (%s)' % (pid, problems[:1]))
        ar = tuple(plan['arrival'])
        check(ar in tiles and tiles[ar]['items'] == [], '%s: the arrival is a free tile' % pid)
        exits = [(p, i, at) for p, t in tiles.items() for i, at in t['items'] if at.get('aid')]
        check(len(exits) == 1 and exits[0][2]['aid'] == A.EXIT_AID and exits[0][1] == A.PORTAL_ID, '%s: one exit forcefield, no other action id' % pid)
        if exits:
            check(max(abs(exits[0][0][0] - ar[0]), abs(exits[0][0][1] - ar[1])) <= 3 and list(exits[0][0]) == plan['exit']['at'],
                  '%s: the exit is beside the arrival and named in the plan' % pid)
        ids = [t['ground'] for t in tiles.values()] + [i for t in tiles.values() for i, _a in t['items']]
        check(max(ids) <= 29926, '%s: only ids of the base items range (max %d)' % (pid, max(ids)))
        check(all(not a.get('tele') and not a.get('uid') for t in tiles.values() for _i, a in t['items']), '%s: no teleport, no unique id' % pid)
        check(len(tiles) > 5000, '%s: %d tiles' % (pid, len(tiles)))
        xml = open(os.path.join(a, pid + '-spawn.xml'), encoding='utf-8').read()
        mons = re.findall(r'<monster name="([^"]+)" x="(-?\d+)" y="(-?\d+)" z="(\d+)" spawntime="(\d+)"', xml)
        check(len(mons) == sum(s['count'] for s in plan['spawns']), '%s: the spawn file holds every monster of the plan' % pid)
        for s in plan['spawns']:
            check(s['monster'].lower() in known, '%s: %s is a monster of the server' % (pid, s['monster']))
            for p in s['points']:
                at = (p[0], p[1], plan['origin']['z'])
                check(at in tiles and max(abs(p[0] - ar[0]), abs(p[1] - ar[1])) > A.SAFE, '%s: spawn point %s on a tile, outside the camp' % (pid, at))
                for dx, dy in p[2]:
                    check((p[0] + dx, p[1] + dy, at[2]) in tiles, '%s: pack monster on a tile' % pid)
        check(plan['stats']['monsters'] / float(plan['stats']['walkable']) * 100 < 8, '%s: under 8 monsters per 100 walkable tiles' % pid)
        o, sz = plan['origin'], plan['size']
        xs = [p[0] for p in tiles]
        ys = [p[1] for p in tiles]
        check(min(xs) == o['x'] and min(ys) == o['y'] and max(xs) - min(xs) + 1 == sz[0] and max(ys) - min(ys) + 1 == sz[1],
              '%s: origin and size are the box of the tiles' % pid)
        for oid, x0, y0, x1, y1, z0, z1 in others:
            if oid == pid or not near_floor(o['z'], o['z'], z0, z1):
                continue
            gap = (o['x'] - 10 > x1 or o['x'] + sz[0] - 1 + 10 < x0 or o['y'] - 10 > y1 or o['y'] + sz[1] - 1 + 10 < y0)
            check(gap, '%s: 10 tiles from %s' % (pid, oid))
    # synthetic: a 40 x 40 walkable square
    sq = {(x, y, 7) for x in range(40) for y in range(40)}
    c = A.central_tile(sq)
    check(abs(c[0] - 20) <= 1 and abs(c[1] - 20) <= 1, 'central_tile: the middle of a square (%s)' % (c,))
    pts = A.spawn_points(sq, c, 4.5)
    check(len(pts) == int(round(1600 * 4.5 / 100.0 / 3)), 'spawn_points: the density asked (%d points)' % len(pts))
    check(all(max(abs(p[0] - c[0]), abs(p[1] - c[1])) > A.SAFE for p in pts), 'spawn_points: outside the camp')
    check(all(max(abs(p[0] - q[0]), abs(p[1] - q[1])) >= A.SPAWN_GAP for i, p in enumerate(pts) for q in pts[:i]), 'spawn_points: the gap between points')
    check(A.spawn_points(sq, c, 4.5) == pts, 'spawn_points: deterministic')
    parts = A.share_out(pts, [{'monster': 'a', 'weight': 3}, {'monster': 'b', 'weight': 1}])
    check(sum(len(v) for v in parts.values()) == len(pts) and all(parts[i] for i in parts), 'share_out: every point goes to a monster, each monster has a region')
    check(A.share_out([], [{'monster': 'a'}, {'monster': 'b'}]) == {0: [], 1: []}, 'share_out: a cut with no spawn point gives empty regions (O790)')
    print('area_import_test: %s' % ('ok' if not FAILED else '%d failed' % len(FAILED)))
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
