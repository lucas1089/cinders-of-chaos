-- new_spell_fx_test.lua: the door of the effects and missiles of the new spells (O982 lot 0, data/lib/chaos_new_spell_fx.lua):
-- the pair gate, named effects at their offsets, missiles through the 16-bit rule of O737, the fallbacks merged at startup, and the
-- generated ids file against its blocks. Run from server/: luajit tests/new_spell_fx_test.lua
package.path = "./?.lua;" .. package.path

local checks = 0
local function ok(cond, msg)
	checks = checks + 1
	if not cond then error(msg, 2) end
end
local function eq(a, b, msg)
	checks = checks + 1
	if a ~= b then error(msg .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

ChaosNewSpellFxIds = nil
dofile("data/lib/chaos_new_spell_fx_ids.lua")
local I = ChaosNewSpellFxIds
ChaosNewSpells = nil
dofile("data/scripts/chaos/new_spells_config.lua")
local N = ChaosNewSpells
eq(I.pair, N.PAIR, "the ids file is of pair 121")
local function lineOf(blocks, id)
	for _, line in ipairs(N.LINE_ORDER) do
		local b = N.lines[line][blocks]
		if id >= b[1] and id <= b[2] then return line end
	end
end
for name, e in pairs(I.effects) do
	ok(name:find("^nsf_"), "effect name " .. name)
	eq(lineOf("fx", e.id), e.line, name .. ": in its line's effect block")
end
for name, m in pairs(I.missiles) do
	ok(name:find("^nsf_"), "missile name " .. name)
	eq(lineOf("missiles", m.id), m.line, name .. ": in its line's missile block")
	ok(type(m.fb) == "number" and m.fb >= 1 and m.fb <= 255, name .. ": a one-byte fallback")
end

-- the door on a synthetic table
local C = dofile("data/lib/chaos_new_spell_fx.lua")
eq(C.parsePair("x = 1\nchaosClientPair = 121 -- pair\n"), 121, "parsePair")
eq(C.parsePair("chaosClientPair = 120"), 120, "parsePair first line")
eq(C.parsePair("nothing"), nil, "parsePair none")
ChaosNewSpellFxIds = {pair = 121,
	effects = {nsf_test_burst = {id = 9309, dx = 1, dy = 1, ms = 100, el = "fire", line = "Warrior"}},
	missiles = {nsf_test_orb = {id = 364, fb = 4, el = "fire", line = "Warrior"}}}
local sent = {}
function Position(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function(self, id, who) sent[#sent + 1] = {id = id, x = self.x, who = who} end}
end
local from = {x = 1, y = 1, z = 7, sendDistanceEffect = function(self, to, id) sent[#sent + 1] = {shot = id} end}

C.ON = false
ok(not C.at({x = 100, y = 100, z = 7}, "nsf_test_burst"), "below pair 121 nothing is sent")
ok(not C.shoot(from, {x = 2, y = 2, z = 7}, "nsf_test_orb"), "below pair 121 no missile")
eq(#sent, 0, "nothing sent")
C.ON = true
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_burst"), "an effect")
ok(sent[1].id == 9309 and sent[1].x == 101, "at its send offset")
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_burst", 42) and sent[2].who == 42, "only for one player")
ok(not C.at({x = 100, y = 100, z = 7}, "nsf_nothing"), "an unknown name")
ok(not C.at(nil, "nsf_test_burst"), "no position")
ChaosWideMissiles = {FALLBACK = {[300] = 9}, id = function(id, fb) return id > 255 and fb or id end}
ok(C.shoot(from, {x = 2, y = 2, z = 7}, "nsf_test_orb"), "a missile")
eq(sent[3].shot, 4, "a client without 16-bit missiles sees the fallback")
ChaosWideMissiles.id = function(id) return id end
C.shoot(from, {x = 2, y = 2, z = 7}, "nsf_test_orb")
eq(sent[4].shot, 364, "a wide client sees the id")
local set = {}
Game = {setMissileFallback = function(id, fb) set[id] = fb end}
eq(C.register(), 1, "one fallback merged")
eq(ChaosWideMissiles.FALLBACK[364], 4, "into the O737 table")
eq(set[364], 4, "and the engine")
ChaosWideMissiles.FALLBACK[364] = 7
C.register()
eq(ChaosWideMissiles.FALLBACK[364], 7, "a row already there wins")

print("new_spell_fx_test: " .. checks .. " checks ok")
