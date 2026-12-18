#!/usr/bin/env python3
"""Tests of patch_base_tile_guards.py on copies of the three base global events (the base text of the scripts' lines).

The patched scripts run under LuaJIT and Lua 5.3 (each found on PATH; a missing one is skipped, in CI both are required) against a mocked engine:
with no tile at the positions (a generated world) the event ends without an error, with the tiles (the base map) it
transforms and removes the same items as before (Yasir: loads the town part and makes the NPC only on the base map). The base text with no tile fails, as in the server log.
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch_base_tile_guards as P  # noqa: E402

FLOWER = '''local flowerPosition = Position(32024, 32830, 4)

local function decayFlower()
\tlocal item = Tile(flowerPosition):getItemById(5659)
\tif item then
\t\titem:transform(5687)
\tend
end

local function bloom()
\tif math.random(7) ~= 1 then
\t\taddEvent(bloom, 60 * 60 * 1000)
\t\treturn
\tend

\tlocal item = Tile(flowerPosition):getItemById(5687)
\tif item then
\t\titem:transform(5659)
\t\tflowerPosition:sendMagicEffect(CONST_ME_MAGIC_RED)
\tend

\tlocal bloomHours = math.random(2, 6)
\taddEvent(decayFlower, bloomHours * 60 * 60 * 1000)
\taddEvent(bloom, bloomHours * 60 * 60 * 1000)
end

function onStartup()
\tbloom()
\treturn true
end'''

YASIR = '''local config = {
\t-- Carlin
\t[1] = {
\t\tremoveItems = {
\t\t\t{position = Position(32393, 31814, 6), itemId = 9491},
\t\t\t{position = Position(32393, 31815, 6), itemId = 9491}
\t\t},
\t\tfromPosition = Position(32397, 31806, 7),
\t\ttoPosition = Position(32403, 31824, 7),
\t\tmapName = 'carlin',
\t\tyasirPosition = Position(32400, 31815, 6)
\t}
}

local yasirEnabled = true
local yasirChance = 90

local function spawnYasir(position)
\tlocal npc = Game.createNpc('Grimgan', position)
\tif npc then
\t\tnpc:setMasterPos(position)
\tend
end

function onStartup(interval)
\tif yasirEnabled then
\t\tmath.randomseed(os.time())
\t\tif math.random(100) <= yasirChance then
\t\t\tlocal randTown = config[math.random(#config)]
\t\t\titerateArea(
\t\t\t\tfunction(position)
\t\t\t\t\tlocal tile = Tile(position)
\t\t\t\t\tif tile then
\t\t\t\t\t\tlocal ground = tile:getGround()
\t\t\t\t\t\tif ground then
\t\t\t\t\t\t\tground:remove()
\t\t\t\t\t\tend
\t\t\t\t\tend
\t\t\t\tend,
\t\t\t\trandTown.fromPosition,
\t\t\t\trandTown.toPosition
\t\t\t)

\t\t\tif randTown.removeItems then
\t\t\t\tlocal item
\t\t\t\tfor i = 1, #randTown.removeItems do
\t\t\t\t\titem = Tile(randTown.removeItems[i].position):getItemById(randTown.removeItems[i].itemId)
\t\t\t\t\tif item then
\t\t\t\t\t\titem:remove()
\t\t\t\t\tend
\t\t\t\tend
\t\t\tend

\t\t\tGame.loadMap('data/world/yasir/' .. randTown.mapName .. '.otbm')
\t\t\tprint('Grimgan spawned in ' .. randTown.mapName)
\t\t\taddEvent(spawnYasir, 5000, randTown.yasirPosition)
\t\t\t
\t\tend
\tend
end
'''

SPYHOLES = '''local positions = {
\tPosition(33385, 31139, 8),
\tPosition(33385, 31134, 8)
}

function onThink(interval, lastExecution)
\tif math.random(100) < 50 then
\t\treturn true
\tend

\tlocal item
\tfor i = 1, #positions do
\t\titem = Tile(positions[i]):getThing(1)
\t\tif item and isInArray({12213, 12214}, item.itemid) then
\t\t\titem:transform(item.itemid == 12213 and 12214 or 12213)
\t\tend
\tend

\treturn true
end'''

BASE = {
    'globalevents/scripts/others/griffinclawFlower.lua': FLOWER,
    'globalevents/scripts/worldchanges/yasir.lua': YASIR,
    'globalevents/scripts/wrath of the emperor quest/spyHoles.lua': SPYHOLES,
}

# the mocked engine: TILES maps "x,y,z" to {id, ...}; LOG gets one line per transform or remove
ENGINE = r'''
LOG = {}
local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
local function newItem(t, i)
	local it = {itemid = t[i]}
	function it:transform(id) LOG[#LOG + 1] = "transform " .. self.itemid .. ">" .. id; t[i] = id; self.itemid = id end
	function it:remove() LOG[#LOG + 1] = "remove " .. self.itemid; table.remove(t, i) end
	return it
end
local PositionMT = {__index = {sendMagicEffect = function() LOG[#LOG + 1] = "effect" end}}
function Position(x, y, z) return setmetatable({x = x, y = y, z = z}, PositionMT) end
function Tile(p)
	local t = TILES[key(p)]
	if not t then return nil end
	return {
		getItemById = function(_, id) for i = 1, #t do if t[i] == id then return newItem(t, i) end end end,
		getThing = function(_, n) if t[n + 1] then return newItem(t, n + 1) end end,
		getGround = function() return nil end,
	}
end
CONST_ME_MAGIC_RED = 1
function addEvent(f, d, ...) if select('#', ...) > 0 then f(...) end end -- spawnYasir now; bloom and decay never
function isInArray(a, v) for i = 1, #a do if a[i] == v then return true end end return false end
function iterateArea(f, a, b) f(a) end
Game = {loadMap = function() LOG[#LOG + 1] = "loadMap" end, createNpc = function() LOG[#LOG + 1] = "npc" end}
function print() end
'''

CASES = {
    # (script, random value, mocked tiles, entry, log on the base map)
    'flower': ('globalevents/scripts/others/griffinclawFlower.lua', 1, '["32024,32830,4"] = {5687}', 'onStartup()',
               'transform 5687>5659,effect'),
    # no tile at yasirPosition (its boat may come only with the town part): Yasir still comes on the base map
    'yasir': ('globalevents/scripts/worldchanges/yasir.lua', 1,
              '["32393,31814,6"] = {9491}, ["32393,31815,6"] = {1, 9491}', 'onStartup(0)',
              'remove 9491,remove 9491,loadMap,npc'),
    'spyholes': ('globalevents/scripts/wrath of the emperor quest/spyHoles.lua', 60,
                 '["33385,31139,8"] = {100, 12213}, ["33385,31134,8"] = {100, 12214}', 'onThink(5000, 0)',
                 'transform 12213>12214,transform 12214>12213'),
}


def interpreters():
    return [i for i in ('luajit', 'lua5.3') if shutil.which(i)]


def run_lua(lua, path, rnd, tiles, entry):
    """(exit code, output) of the script's entry under the mocked engine"""
    with tempfile.NamedTemporaryFile('w', suffix='.lua', delete=False) as f:
        f.write(ENGINE)
        f.write('TILES = {%s}\nmath.random = function() return %d end\nmath.randomseed = function() end\n' % (tiles, rnd))
        f.write('dofile(%r)\nlocal r = %s\n' % (path.replace('\\', '/'), entry))
        f.write('io.write(table.concat(LOG, ","))\n')
        name = f.name
    try:
        p = subprocess.run([lua, name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        return p.returncode, p.stdout
    finally:
        os.unlink(name)


class TileGuards(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = self.tmp.name
        for rel, text in BASE.items():
            path = self.path(rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', newline='') as f:
                f.write(text)

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, rel):
        return os.path.join(self.data, *rel.split('/'))

    def read(self, rel):
        with open(self.path(rel), newline='') as f:
            return f.read()

    def run_main(self, argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = P.main(argv)
        return code, out.getvalue()

    def test_patch_idempotent(self):
        code, out = self.run_main([self.data])
        self.assertEqual(code, 0)
        self.assertIn('tile guards: 3 file(s) changed', out)
        once = {rel: self.read(rel) for rel in BASE}
        for rel, text in once.items():
            self.assertTrue(text.startswith(P.MARKER + '\n'), rel)
            self.assertNotIn('Tile(flowerPosition):', text)
            self.assertNotIn('Tile(positions[i]):', text)
            self.assertNotIn('Tile(randTown.removeItems[i].position):', text)
        code, out = self.run_main([self.data])
        self.assertIn('nothing to change', out)
        self.assertEqual({rel: self.read(rel) for rel in BASE}, once)

    def test_dry_run_writes_nothing(self):
        code, out = self.run_main([self.data, '--dry-run'])
        self.assertEqual(code, 0)
        self.assertIn('would change', out)
        for rel, text in BASE.items():
            self.assertEqual(self.read(rel), text)

    def test_crlf_kept(self):
        rel = 'globalevents/scripts/wrath of the emperor quest/spyHoles.lua'
        with open(self.path(rel), 'w', newline='') as f:
            f.write(SPYHOLES.replace('\n', '\r\n'))
        self.run_main([self.data])
        text = self.read(rel)
        self.assertNotIn('\n', text.replace('\r\n', ''))
        self.assertIn('item = tile and tile:getThing(1)\r\n', text)

    def test_unknown_code_refused_nothing_written(self):
        rel = 'globalevents/scripts/worldchanges/yasir.lua'
        with open(self.path(rel), 'w') as f:
            f.write('-- someone else\n')
        code, out = self.run_main([self.data])
        self.assertEqual(code, 1)
        self.assertIn('REFUSED', out)
        flower = 'globalevents/scripts/others/griffinclawFlower.lua'
        self.assertEqual(self.read(flower), FLOWER)

    def test_missing_file_skipped(self):
        os.unlink(self.path('globalevents/scripts/others/griffinclawFlower.lua'))
        code, out = self.run_main([self.data])
        self.assertEqual(code, 0)
        self.assertIn('not found (skipped)', out)
        self.assertIn('2 file(s) changed', out)

    def test_usage(self):
        self.assertEqual(self.run_main([])[0], 1)

    def test_scripts_under_lua(self):
        luas = interpreters()
        if len(luas) < 2 and os.environ.get('CI'):
            self.fail('CI needs luajit and lua5.3 on PATH, found %s' % luas)
        if not luas:
            self.skipTest('no luajit or lua5.3 on PATH')
        for lua in luas:
            for name, (rel, rnd, tiles, entry, want) in CASES.items():
                with self.subTest(lua=lua, script=name, state='base text, no tile'):
                    code, out = run_lua(lua, self.path(rel), rnd, '', entry)
                    self.assertNotEqual(code, 0, out)
                    self.assertIn('attempt to index', out)
        self.run_main([self.data])
        for lua in luas:
            for name, (rel, rnd, tiles, entry, want) in CASES.items():
                with self.subTest(lua=lua, script=name, state='guarded, no tile'):
                    self.assertEqual(run_lua(lua, self.path(rel), rnd, '', entry), (0, ''))
                with self.subTest(lua=lua, script=name, state='guarded, base map'):
                    self.assertEqual(run_lua(lua, self.path(rel), rnd, tiles, entry), (0, want))


if __name__ == '__main__':
    unittest.main()
