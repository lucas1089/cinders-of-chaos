"""Test of check_world_coords.py (run: python3 -I tools/ci/check_world_coords_test.py): the readers on small texts, the
classes, the world bounds, the stale inventory, the grid rows against their source lines, the world places (O969: resolver calls
and old-map blocks off the inventory, their reasons held), and the default mode passing."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_world_coords as CW  # noqa: E402

fails = 0


def ok(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


def xyz(rows):
    return [(r[1], r[2], r[3]) for r in rows]


# ---- Lua: keyed tables, Position(), bare triples; offsets and non-positions left out
lua = '''local a = {x = 32365, y = 32245, z = 7} -- temple
local b = {x=2000,y=2000,z=7}
local c = Position(31000, 31500, 6)
local d = {31010, 31020, 8}
local off = {x = 3, y = 4, z = 0}
local big = {x = 32000, y = 32000, z = 99}
local items = {31000, 31001, 31002, 31003}
local e = {x = 14400,
	y = 14560, z = 9}
local flat = {x = 32100, y = 32200}
'''
got = CW.coords_in_text(lua, '.lua')
ok(xyz(got) == [(32365, 32245, 7), (2000, 2000, 7), (31000, 31500, 6), (31010, 31020, 8), (14400, 14560, 9), (32100, 32200, None)],
   'Lua coordinates: %r' % got)
ok([r[0] for r in got] == [1, 2, 3, 4, 8, 10], 'Lua line numbers: %r' % [r[0] for r in got])

# ---- JSON: keyed objects and arrays over several lines
js = '{\n "origin": {"x": 14800, "y": 14800, "z": 7},\n "to": [\n  31500,\n  32000,\n  7\n ],\n "size": [96, 76]\n}\n'
got = CW.coords_in_text(js, '.json')
ok(xyz(got) == [(14800, 14800, 7), (31500, 32000, 7)] and [r[0] for r in got] == [2, 3], 'JSON coordinates: %r' % got)

# ---- XML: prefixed attribute trios in one tag
xml = ('<spawns>\n<spawn centerx="32000" centery="32100" centerz="7" radius="3">\n<monster name="Rat" x="1" y="2" z="7" />\n'
       '</spawn>\n<house name="A" houseid="1" entryx="32010" entryy="32020" entryz="7" />\n</spawns>\n')
got = CW.coords_in_text(xml, '.xml')
ok(xyz(got) == [(32000, 32100, 7), (32010, 32020, 7)] and [r[0] for r in got] == [2, 5], 'XML coordinates: %r' % got)

# ---- CSV: column trios with a prefix, a cell "x,y,z", comments
csv_text = '# note\ncenterx,centery,centerz,x,y,z,monster\n32000,32001,7,3,4,7,Rat\n32100,32101,8,2,2,8,Bat\n'
got = CW.coords_in_text(csv_text, '.csv')
ok(xyz(got) == [(32000, 32001, 7), (32100, 32101, 8)] and [r[0] for r in got] == [3, 4], 'CSV coordinates: %r' % got)
got = CW.coords_in_text('id,at,to\n1,"31000,31001,7","31002,31003,7"\n', '.csv')
ok(xyz(got) == [(31000, 31001, 7), (31002, 31003, 7)], 'CSV cells holding x,y,z: %r' % got)

# ---- classes
ok(CW.classify(2005, 2005) == 'grid:tower' and CW.classify(20500, 20500) == 'grid:rifts', 'grid classes')
ok(CW.classify(14400, 14400) == 'grid:areagen' and CW.classify(16000, 15600) == 'grid:content', 'areagen before content')
ok(CW.classify(24600, 24600) == 'grid:deepareas' and CW.classify(6010, 6010) == 'grid:arena', 'deep areas, arena')
ok(CW.classify(32000, 32000) == 'base' and CW.classify(1500, 1500) == 'other', 'base and other')
ok(not CW.grid_drift(), 'every grid row names a source line that is there: %r' % CW.grid_drift())

# ---- world places (O969): resolver calls and old-map blocks leave the inventory
wp = """local place = ChaosPlace and ChaosPlace.place -- place("name", old) is the world's position
local a = place("boss.rat", {key = "rat", pos = {x = 32010, y = 32020, z = 7}})
local b = Chaos.place("temple.main", {x = 32030, y = 32040, z = 7})
-- world-places: old-map-only mapfixes {
local c = {x = 32050, y = 32060, z = 7}
-- world-places: }
local d = {x = 32070, y = 32080, z = 7}
"""
calls = CW.place_calls(wp)
ok([m.group(1) for m in calls] == ['boss.rat', 'temple.main'], 'a call inside a comment is left out: %r' % [m.group(1) for m in calls])
sp = CW.spans_of(wp)
kinds = [(k, l) for _a, _b, k, l in sp]
ok(kinds == [('resolved', 'boss.rat'), ('resolved', 'temple.main'), ('oldmap', 'mapfixes')], 'the spans: %r' % kinds)
inside = []
for pos, _ln, x, _y, _z in CW.coords_at(wp, '.lua'):
    hit = [t for t in sp if t[0] <= pos < t[1]]
    inside.append((x, min(hit, key=lambda t: t[1] - t[0])[2] if hit else None))
ok(inside == [(32010, 'resolved'), (32030, 'resolved'), (32050, 'oldmap'), (32070, None)], 'each coordinate in its span: %r' % inside)
open_sp = CW.spans_of('-- world-places: old-map-only mapfixes {\nlocal c = {x = 32050, y = 32060, z = 7}\n')
ok(open_sp and open_sp[-1][3].endswith('(no end marker)'), 'an unclosed block is named: %r' % open_sp)
steps = {'mapfixes'}
ok(CW.reason_problem('mapfixes', steps) is None, 'an old-map step holds')
ok(CW.reason_problem('lategame', steps) is None, 'the extra step lategame holds')
ok('not in install_all.py' in (CW.reason_problem('nosuchstep', steps) or ''), 'an unknown step fails')
ok(CW.reason_problem('guard:cityportals_core.lua', steps) is None, 'a guard file that is there holds')
ok('missing' in (CW.reason_problem('guard:no_such_file.lua', steps) or ''), 'a guard file that is not there fails')
ok(CW.reason_problem('runtime:hunt_teleports.lua', steps) is None, 'a runtime file that asks oldMap() holds')
ok('never asks' in (CW.reason_problem('runtime:cityportals_config.lua', steps) or ''), 'a runtime file without oldMap() fails')
ok('unknown reason kind' in (CW.reason_problem('maybe:poi.lua', steps) or ''), 'an unknown reason kind fails')
ok('end marker' in (CW.reason_problem('mapfixes (no end marker)', steps) or ''), 'an unclosed block fails')
ok(CW.old_map_steps() >= {'mapfixes', 'spawns'}, 'install_all.py OLD_MAP_STEPS read: %r' % sorted(CW.old_map_steps())[:5])

# ---- the world bounds
rows = [('a.lua', 1, 2005, 2005, 7, 'grid:tower'), ('a.lua', 2, 32000, 32000, 7, 'base'), ('b.lua', 3, 1500, 1500, 7, 'other')]
ok(xyz(CW.outside(rows, [(31000, 31000, 33000, 33000)])) == [(3, 1500, 1500)], 'outside the world: the other one only')
ok(CW.outside(rows, [(1000, 1000, 1999, 1999), (31000, 31000, 33000, 33000)]) == [], 'inside the two boxes: none')

tmp = tempfile.mkdtemp(prefix='check_world_coords_')
man = dict(schema='chaos-world/1', id='w', continents=[dict(id='a', rect=[1000, 1000, 1400, 1300, 7]),
                                                      dict(id='b', rect=[1500, 1000, 1900, 1300])])
json.dump(man, open(os.path.join(tmp, 'w.json'), 'w'))
ok(CW.world_boxes(tmp) == [(1000, 1000, 1400, 1300), (1500, 1000, 1900, 1300)], 'the manifest rectangles: %r' % CW.world_boxes(tmp))
sys.path.insert(0, os.path.join(CW.SERVER, 'tools'))
import audit_map_synth as S  # noqa: E402
mdir = os.path.join(tmp, 'maponly')
os.makedirs(mdir)
S.write_map(os.path.join(mdir, 'm.otbm'), {(31000, 31005, 7): dict(items=[1]), (31040, 31002, 6): dict(items=[1])})
ok(CW.world_boxes(mdir) == [(31000, 31002, 31040, 31005)], 'no manifest: the tile box of the map: %r' % CW.world_boxes(mdir))
bfile = os.path.join(tmp, 'bounds.json')
json.dump({'boxes': [[30000, 30000, 35000, 35000]]}, open(bfile, 'w'))
ok(CW.bounds_file(bfile) == [(30000, 30000, 35000, 35000)], 'a bounds file')

# ---- the real repository: default mode passes, the committed inventory is current, a far world fails
def run(*args):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'check_world_coords.py')] + list(args),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


rc, out = run()
ok(rc == 0 and 'coordinate(s) in' in out and 'base' in out, 'the default mode passes and reports: %s' % out[:300])
rc, out = run('--check', '--quiet')
ok(rc == 0, 'the committed inventory is current: %s' % out[:300])
rc, out = run('--bounds', bfile, '--quiet')
ok(rc == 1 and 'neither in an instance grid nor inside the world' in out, 'a world box that misses some positions fails: %s' % out[:300])
json.dump({'boxes': [[0, 0, 65535, 65535]]}, open(bfile, 'w'))
rc, out = run('--bounds', bfile, '--quiet')
ok(rc == 0, 'a world over the whole map holds every position: %s' % out[:300])
rows = CW.scan()
inv = CW.inventory_text(rows)
shifted = CW.inventory_text([(r[0], r[1] + 3) + r[2:] for r in rows])
ok(CW.no_lines(inv) == CW.no_lines(shifted), 'a moved line alone is not stale')
ok(CW.no_lines(inv) != CW.no_lines(CW.inventory_text(rows[1:])), 'a coordinate less is stale')
ok(len(rows) > 500 and all(r[5] in ('base', 'other') or r[5].startswith('grid:') for r in rows), 'the scan: %d rows' % len(rows))
rows_all = CW.scan_all()
moved = [r for r in rows_all if r[5] in ('resolved', 'oldmap')]
ok(len([r for r in moved if r[5] == 'resolved']) >= 150, 'the moved configs resolve: %d' % len([r for r in moved if r[5] == 'resolved']))
ok(len(rows) + len(moved) >= len({r[:6] for r in rows_all}), 'the inventory shrinks by the moved rows: %d left, %d moved' % (len(rows), len(moved)))
res = {r[0] for r in moved if r[5] == 'resolved'}
ok({'server/data/scripts/chaos/bossspawns_config.lua', 'server/data/scripts/chaos/waystone_tiers_config.lua',
    'server/data/scripts/chaos/invasion_config.lua'} <= res, 'the highest-value configs are moved: %r' % sorted(res))
left = [r for r in rows if r[0] in res and not r[5].startswith('grid:')]
ok(not left, 'no old-map coordinate of a moved config is left outside place() or a block (instance grids stay): %r' % left[:3])
ok(CW.resolve_problems(rows_all) == [], 'every reason and place name holds: %r' % CW.resolve_problems(rows_all)[:3])
ok(not any('_test.' in r[0] or '/tests/' in r[0] for r in rows), 'no test file is scanned')
ok(CW.inventory_text(rows).splitlines()[0] == 'path,line,x,y,z,class', 'the inventory header')

import shutil  # noqa: E402
shutil.rmtree(tmp, ignore_errors=True)
print('check_world_coords_test: %s' % ('OK' if not fails else '%d FAIL(S)' % fails))
sys.exit(1 if fails else 0)
