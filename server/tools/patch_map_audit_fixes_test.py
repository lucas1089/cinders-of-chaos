#!/usr/bin/env python3
"""Unit test of patch_map_audit_fixes.py on a synthetic map (run: python3 -I server/tools/patch_map_audit_fixes_test.py).
A sign with a text added on a wall, blockers taken off a house tile, a door with an attribute swapped on a house tile, a lamp
on an open floor, a tile with an inline ground and a position byte that needs escaping; the second run changes nothing;
every refusal leaves the map as it was; the map write guard refuses a writer that also touches a far tile (O512)."""
import contextlib
import io
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools', 'map'))
import map_guard_testkit as K  # noqa: E402
import patch_map_audit_fixes as P  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


FLOOR, GRASS, WALL, BLOCKER, LAMP, SIGN, DOOR_C, DOOR_O, STAIRS = 100, 101, 200, 300, 1480, 5359, 5515, 5516, 459
KINDS = P.Kinds([FLOOR, GRASS, STAIRS], [WALL, BLOCKER, LAMP, SIGN, DOOR_C], [DOOR_C, DOOR_O, STAIRS],
                {SIGN: 'sign', LAMP: 'street lamp', BLOCKER: 'nothing special', DOOR_O: 'open door', DOOR_C: 'closed door'})
Z = 7
X0, Y0 = 1000, 1000
DOOR_ATTR = bytes([14, 7])                  # a door id attribute: kept by the swap


def make_tiles():
    t = {}
    for x in range(X0, X0 + 12):
        for y in range(Y0, Y0 + 8):
            t[(x, y, Z)] = [K.item(FLOOR)]
    t[(X0 + 2, Y0, Z)] = [K.item(FLOOR), K.item(WALL)]                                   # the wall a sign hangs on
    t[(X0 + 4, Y0 + 2, Z)] = K.tile_node((X0 + 4, Y0 + 2, Z), [K.item(FLOOR), K.item(BLOCKER), K.item(BLOCKER), K.item(777)],
                                         flags=1, house=42)                               # blockers on a house tile
    t[(X0 + 5, Y0 + 2, Z)] = K.tile_node((X0 + 5, Y0 + 2, Z), [K.item(FLOOR), K.item(DOOR_C, DOOR_ATTR)], flags=1, house=42)
    t[(X0 + 7, Y0 + 4, Z)] = [K.item(GRASS)]                                              # a lamp on open grass
    # an inline ground (A_ITEM in the tile itself) at x 0xFE (escaped in the position)
    t[(0x3FE, Y0 + 5, Z)] = K.node(bytes([5, 0xFE, (Y0 + 5) & 0xFF]) + bytes([9]) + struct.pack('<H', FLOOR))
    for x in (0x3FD, 0x3FE, 0x3FF):
        for y in (Y0 + 4, Y0 + 6):
            t[(x, y, Z)] = [K.item(FLOOR)]
    t[(0x3FD, Y0 + 5, Z)] = [K.item(FLOOR)]
    t[(0x3FF, Y0 + 5, Z)] = [K.item(FLOOR)]
    # a one-tile-wide corridor at y 1010: a lamp in it would cut the way
    for x in range(X0, X0 + 6):
        t[(x, Y0 + 10, Z)] = [K.item(FLOOR)]
        t[(x, Y0 + 9, Z)] = [K.item(FLOOR), K.item(WALL)]
        t[(x, Y0 + 11, Z)] = [K.item(FLOOR), K.item(WALL)]
    t[(X0 + 8, Y0 + 6, Z)] = [K.item(FLOOR), K.item(BLOCKER, bytes([4]) + struct.pack('<H', 1234))]   # a blocker with an action id
    t[(X0 + 9, Y0 + 6, Z)] = [K.item(FLOOR), K.item(DOOR_C), K.item(DOOR_C)]
    return t


GOOD = '''# notes
x,y,z,action,item,with,text,why
1002,1000,7,add,5359,200,"Osric, curios",a sign
1004,1002,7,remove,300,,,blockers
1005,1002,7,swap,5516,5515,,a door
1007,1004,7,add,1480,101,,a lamp
1022,1005,7,add,1480,100,,a lamp on an inline ground
'''


def setup(root, rows=GOOD, spawn=None):
    data = os.path.join(root, 'data')
    os.makedirs(os.path.join(data, 'world'), exist_ok=True)
    mp = os.path.join(data, 'world', 'w.otbm')
    open(mp, 'wb').write(K.build(make_tiles()))
    rp = os.path.join(root, 'rows.csv')
    open(rp, 'w', encoding='utf-8').write(rows)
    if spawn:
        open(os.path.join(data, 'world', 'w-spawn.xml'), 'w').write(spawn)
    return data, mp, rp


def quiet(*_a):
    pass


def tile_raw(path, pos):
    d = open(path, 'rb').read()
    s, e = P.tile_spans(d, [pos])[pos]
    return d[s:e + 1]


def kids(path, pos):
    head, ks, _t = P.split_tile(tile_raw(path, pos))
    return head, [(P.kid_id(k), P.kid_payload(k)[0][3:]) for k in ks]


root = tempfile.mkdtemp(prefix='auditfix_')
try:
    # ---- the good rows, twice
    data, mp, rp = setup(os.path.join(root, 'good'))
    before = open(mp, 'rb').read()
    lines = []
    res = P.run(data, map_path=mp, rows_path=rp, kinds=KINDS, log=lines.append)
    check(res == dict(done=5, kept=0), 'five rows done: %s' % res)
    check(os.path.exists(mp + '.bak') and open(mp + '.bak', 'rb').read() == before, 'the old map is kept as .bak')
    check(not os.path.exists(mp + '.tmp'), 'no .tmp left')
    check(any('map write guard' in l and '5 rewritten' in l for l in lines), 'the guard ran: %s' % lines[-3:])
    _h, ks = kids(mp, (X0 + 2, Y0, Z))
    check(ks == [(FLOOR, b''), (WALL, b''), (SIGN, bytes([6]) + struct.pack('<H', 13) + b'Osric, curios')],
          'the sign on top with its text: %s' % ks)
    head, ks = kids(mp, (X0 + 4, Y0 + 2, Z))
    check(ks == [(FLOOR, b''), (777, b'')], 'both blockers gone, the rest kept: %s' % ks)
    check(head == K.tile_node((X0 + 4, Y0 + 2, Z), flags=1, house=42)[:-1], 'house id and flags kept')
    _h, ks = kids(mp, (X0 + 5, Y0 + 2, Z))
    check(ks == [(FLOOR, b''), (DOOR_O, DOOR_ATTR)], 'the door swapped with its attribute: %s' % ks)
    _h, ks = kids(mp, (0x3FE, Y0 + 5, Z))
    check(ks == [(LAMP, b'')], 'a lamp on the inline ground: %s' % ks)
    check(P.inline_ground(_h) == FLOOR, 'the inline ground stays')
    after = open(mp, 'rb').read()
    res = P.run(data, map_path=mp, rows_path=rp, kinds=KINDS, log=quiet)
    check(res == dict(done=0, kept=5), 'second run: all kept: %s' % res)
    check(open(mp, 'rb').read() == after, 'second run: the map is the same bytes')

    # ---- dry run and --out
    data, mp, rp = setup(os.path.join(root, 'dry'))
    before = open(mp, 'rb').read()
    res = P.run(data, dry=True, map_path=mp, rows_path=rp, kinds=KINDS, log=quiet)
    check(res['done'] == 5 and open(mp, 'rb').read() == before and not os.path.exists(mp + '.bak'), 'dry run writes nothing')
    out = os.path.join(root, 'dry', 'out.otbm')
    P.run(data, map_path=mp, out=out, rows_path=rp, kinds=KINDS, log=quiet)
    check(open(mp, 'rb').read() == before and os.path.isfile(out), '--out leaves the map and writes the new one')

    # ---- refusals: nothing written
    head = 'x,y,z,action,item,with,text,why\n'
    cases = [
        ('no wall', '1003,1000,7,add,5359,200,,no wall here\n', 'holds no 200'),
        ('attribute', '1008,1006,7,remove,300,,,with an action id\n', 'carries attributes'),
        ('two doors', '1009,1006,7,swap,5516,5515,,two of them\n', 'holds 2 of 5515'),
        ('walk cut', '1002,1010,7,add,1480,100,,in the corridor\n', 'the way past it is cut'),
        ('no tile', '1500,1500,7,add,1480,100,,nowhere\n', 'no tile'),
        ('banned', '1001,1001,7,add,459,100,,stairs from nowhere\n', 'door, teleport or floor change'),
        ('spawn', '1001,1003,7,add,1480,100,,a spawn here\n', "creature's place"),
        ('ground', '1022,1005,7,remove,100,,,the inline ground\n', "own ground"),
    ]
    spawn = '<spawns><spawn centerx="1001" centery="1003" centerz="7" radius="1"></spawn></spawns>'
    for name, row, want in cases:
        data, mp, rp = setup(os.path.join(root, 'r_' + name.replace(' ', '_')), head + row, spawn=spawn)
        before = open(mp, 'rb').read()
        try:
            P.run(data, map_path=mp, rows_path=rp, kinds=KINDS, log=quiet)
            check(False, '%s: refused' % name)
        except P.AuditFixError as e:
            check(want in str(e), '%s: says why (%s): %s' % (name, want, e))
        check(open(mp, 'rb').read() == before and not os.path.exists(mp + '.tmp'), '%s: the map is as it was' % name)

    # ---- bad rows
    bad = [
        ('1002,1000,7,remove,300,,a text,why\n', 'only an add'),
        ('1002,1000,7,add,5359,200,"Café 中",why\n', 'Latin-1'),
        ('1002,1000,7,add,5359,200,,\n', 'say why'),
        ('1002,1000,7,move,5359,200,,why\n', 'is not one of'),
        ('1002,1000,7,add,5359,,,why\n', 'names `with`'),
        ('1002,1000,7,add,5359,200,%s,why\n' % ('x' * 201), 'over 200'),
        ('1002,1000,7,add,5359,200,,why\n1002,1000,7,add,5359,200,,why\n', 'named twice'),
    ]
    for row, want in bad:
        rp = os.path.join(root, 'bad.csv')
        open(rp, 'w', encoding='utf-8').write(head + row)
        try:
            P.read_rows(rp)
            check(False, 'bad row refused: %r' % row)
        except P.AuditFixError as e:
            check(want in str(e), 'bad row says %s: %s' % (want, e))

    # ---- the committed rows read
    rows = P.read_rows()
    check(len(rows) >= 10 and all(r['why'] for r in rows), 'the committed rows read: %d' % len(rows))

    # ---- O512: the guard refuses a writer that also touches a far tile
    data, mp, rp = setup(os.path.join(root, 'fault'))
    before = open(mp, 'rb').read()
    skip = {(X0 + 2, Y0, Z), (X0 + 4, Y0 + 2, Z), (X0 + 5, Y0 + 2, Z), (X0 + 7, Y0 + 4, Z), (0x3FE, Y0 + 5, Z)}
    state, undo = K.inject_far_item(P, 'splice', skip=skip)
    try:
        P.run(data, map_path=mp, rows_path=rp, kinds=KINDS, log=quiet)
        check(False, 'a far change is refused')
    except P.AuditFixError as e:
        check('far' in state and ('%d,%d,%d' % state['far']) in str(e), 'the guard names the far tile: %s' % str(e)[:200])
    finally:
        undo()
    check(open(mp, 'rb').read() == before, 'guard: the map is as it was')
    check(os.path.exists(mp + '.tmp'), 'guard: the .tmp stays for inspection')

    # ---- main: usage and a refusal exit 1
    with contextlib.redirect_stdout(io.StringIO()):
        check(P.main([]) == 1, 'no folder: usage, exit 1')
        check(P.main([os.path.join(root, 'none')]) == 1, 'no map: exit 1')
finally:
    shutil.rmtree(root)

if fails:
    print('patch_map_audit_fixes_test: %d failure(s)' % fails)
    sys.exit(1)
print('patch_map_audit_fixes_test: ok')
