#!/usr/bin/env python3
"""python3 -I server/tools/gen_place_marks_test.py : gen_place_marks.py and otbm.action_items on a synthetic map (O889).

The roulette levers and crafting tables of place_marks_config.lua `find` are found by action id: a lever whose action id
comes after other attributes (a text, a unique id), a lever with an action id byte pattern inside another item's text that
is no action id, an item inside a container (not a map object), a lever copied into a second town (both kept, at most
findMax), an action id no item carries (no row, a WARNING line). The written file is current on a second run, a dry run
writes nothing, a bad config or a missing map exit 2. The real config: every roulette action id of the roulette configs
and every crafting table action id of the tester helper is in `find`, and the generated file parses as the Lua the
server reads (luajit, when present). No base server needed (numpy for otbm.py)."""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(SERVER), 'tools', 'map'))
import gen_place_marks as G  # noqa: E402
import map_guard_testkit as K  # noqa: E402
import otbm  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def aid(a):
    return bytes([4]) + struct.pack('<H', a)


GRASS, LEVER, TABLE, BAG, SIGN = 106, 9825, 1617, 1987, 1815
CONFIG = '''return {
	kinds = {"roulette", "forge"},
	find = {
		roulette = {18562, 18563, 18565},
		forge = {38820, 38826}, -- crafting tables
	},
	findMax = 2,
}
'''


def tiles():
    t = {(x, y, 7): [K.item(GRASS)] for y in range(100, 110) for x in range(100, 110)}
    t[(101, 101, 7)] = [K.item(GRASS), K.item(LEVER, aid(18562))]
    # the action id after a text and a unique id
    t[(103, 101, 7)] = [K.item(GRASS), K.item(LEVER, K.text_attr(6, b'spin') + bytes([5]) + struct.pack('<H', 9000) + aid(18563))]
    # the bytes of 18565 inside a sign's text: no action id
    t[(105, 101, 7)] = [K.item(GRASS), K.item(SIGN, K.text_attr(6, b'x' + aid(18565) + b'y'))]
    # a crafting table action id on an item inside a bag: not a map object
    t[(107, 101, 7)] = [K.item(GRASS), K.item(BAG, b'', K.item(TABLE, aid(38826)))]
    # the forge table, three copies of 38820 (findMax 2 keeps the first two by floor, y, x)
    t[(104, 105, 7)] = [K.item(GRASS), K.item(TABLE, aid(38820))]
    t[(102, 106, 7)] = [K.item(GRASS), K.item(TABLE, aid(38820))]
    t[(101, 108, 7)] = [K.item(GRASS), K.item(TABLE, aid(38820))]
    t[(108, 108, 6)] = [K.item(GRASS), K.item(LEVER, aid(18562))]  # the boss lever copied one floor up
    return t


root = tempfile.mkdtemp(prefix='place_marks_test_')
try:
    data = os.path.join(root, 'data')
    os.makedirs(os.path.join(data, 'world'))
    open(os.path.join(root, 'config.lua'), 'w').write('mapName = "test"\n')
    mp = os.path.join(data, 'world', 'test.otbm')
    open(mp, 'wb').write(K.build(tiles()))
    cfgp = os.path.join(root, 'place_marks_config.lua')
    open(cfgp, 'w').write(CONFIG)

    # action_items on its own
    m = otbm.load_otbm(mp)
    hits = otbm.action_items(m, [18562, 18563, 18565, 38820, 38826])
    pos = sorted((int(m.tiles['x'][ti]), int(m.tiles['y'][ti]), int(m.tiles['z'][ti]), iid, a) for ti, iid, a in hits)
    check((101, 101, 7, LEVER, 18562) in pos, 'a plain lever')
    check((103, 101, 7, LEVER, 18563) in pos, 'a lever with its action id after a text and a unique id')
    check(not any(p[4] == 18565 for p in pos), 'the bytes in a text are no action id')
    check(not any(p[4] == 38826 for p in pos), 'an item inside a bag is not found')
    check(sum(1 for p in pos if p[4] == 38820) == 3, 'three forge tables')
    check(otbm.action_items(m, []) == [], 'no ids: nothing')

    find, mx = G.read_config(CONFIG)
    check(find == {'roulette': [18562, 18563, 18565], 'forge': [38820, 38826]} and mx == 2, 'config read: %r %r' % (find, mx))
    rows, missing = G.find_rows(m, find, mx)
    check(rows == [('roulette', 18562, 108, 108, 6), ('roulette', 18562, 101, 101, 7), ('roulette', 18563, 103, 101, 7),
                   ('forge', 38820, 104, 105, 7), ('forge', 38820, 102, 106, 7)], 'rows %r' % rows)
    check(missing == [('roulette', 18565), ('forge', 38826)], 'missing %r' % missing)

    # the run: writes, then current; the warnings name what is missing
    out = os.path.join(data, 'lib', 'chaos_place_marks_found.lua')
    lines = []
    check(G.run(data, config=cfgp, dry=True, log=lines.append) == 0 and not os.path.exists(out), 'dry run writes nothing')
    lines = []
    check(G.run(data, config=cfgp, log=lines.append) == 0 and os.path.isfile(out), 'the run writes the file')
    check(sum(1 for l in lines if l.startswith('WARNING: no roulette mark: action id 18565')) == 1, 'warning for 18565')
    check(sum(1 for l in lines if l.startswith('WARNING: no forge mark: action id 38826')) == 1, 'warning for 38826')
    check(any('2 forge, 3 roulette' in l for l in lines), 'summary %r' % lines)
    text = open(out).read()
    check('{kind = "roulette", aid = 18563, x = 103, y = 101, z = 7},' in text, 'a row in the file')
    check('missing = {18565, 38826}' in text, 'missing in the file')
    mtime = os.path.getmtime(out)
    lines = []
    check(G.run(data, config=cfgp, log=lines.append) == 0 and any('current' in l for l in lines), 'second run: current')
    check(os.path.getmtime(out) == mtime, 'second run writes nothing')
    # bad config, no map
    bad = os.path.join(root, 'bad.lua')
    open(bad, 'w').write('return {find = {\n\troulette = {18562, 18562},\n},\n}\n')
    check(G.run(data, config=bad, log=lambda *_: None) == 2, 'an id twice: exit 2')
    open(bad, 'w').write('return {}\n')
    check(G.run(data, config=bad, log=lambda *_: None) == 2, 'no find: exit 2')
    check(G.run(os.path.join(root, 'nothing'), config=cfgp, log=lambda *_: None) == 2, 'no map: exit 2')
    # the command line, with --map and --out
    out2 = os.path.join(root, 'found.lua')
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'gen_place_marks.py'), data, '--map', mp, '--config', cfgp,
                        '--out', out2], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    check(r.returncode == 0 and os.path.isfile(out2), 'command line: %s' % r.stdout)

    # the Lua the server reads: K.foundPoints of the real core takes the file
    lua = testskip.which('luajit', 'lua5.3')
    if lua:
        script = ('dofile("data/scripts/chaos/place_marks_core.lua")\n'
                  'local cfg = {kinds = {"roulette", "forge"}, find = {roulette = {18562, 18563, 18565}, forge = {38820, 38826}},'
                  ' findMax = 2}\n'
                  'local pts, logs = ChaosPlaceMarksCore.foundPoints(cfg, dofile(%r))\n'
                  'print(#pts, #logs, pts[1].kind, pts[1].pos.z)\n' % out)
        r = subprocess.run([lua, '-e', script], cwd=SERVER, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True)
        check(r.stdout.split() == ['5', '2', 'roulette', '6'], 'the core reads the file: %r' % r.stdout)
finally:
    shutil.rmtree(root, ignore_errors=True)

# the real config against the systems it names
real = open(G.CONFIG, encoding='utf-8').read()
find, mx = G.read_config(real)
roulette = set()
for name in ('boss_roulette_config.lua', 'roulette_exercise_config.lua', 'roulette_premium_config.lua',
             'roulette_crystal_config.lua'):
    import re
    t = open(os.path.join(SERVER, 'data', 'scripts', 'chaos', name), encoding='utf-8').read()
    roulette.update(int(x) for x in re.findall(r'\d+', re.search(r'actionIds = \{([^}]*)\}', t).group(1)))
check(set(find.get('roulette', [])) == roulette, 'find.roulette = the roulette configs actionIds %r' % sorted(roulette))
helper = open(os.path.join(HERE, 'tester_helper_core.lua'), encoding='utf-8').read()
craft = re.search(r'H\.CRAFT_AIDS = \{(.*?)\}\n', helper, re.S).group(1)
check(set(find.get('forge', [])) == {int(x) for x in re.findall(r'\[(\d+)\]', craft)}, 'find.forge = the crafting table action ids')
check(mx >= 1, 'findMax')

if failed:
    print('gen_place_marks: %d check(s) failed' % failed)
    sys.exit(1)
print('gen_place_marks: all checks passed')
