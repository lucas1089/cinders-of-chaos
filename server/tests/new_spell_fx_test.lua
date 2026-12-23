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
C.PACK = false -- the code art first; the purchased art of O993 below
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

-- O993: the purchased art of the generated pack table wins over the code art; a heading set by the cast's direction
ChaosNewSpellPackIds = nil
dofile("data/lib/chaos_new_spell_pack_ids.lua")
local W = ChaosNewSpellPackIds
eq(W.pair, 121, "the pack table is of pair 121")
local tags = {}
for line in io.lines("data/spells/spell_fx_elements.csv") do
	local id, el = line:match("^(%d+),[^,]*,(%a+)$")
	if id then tags[tonumber(id)] = el end
end
local real = {}
dofile("data/lib/chaos_new_spell_fx_ids.lua")
for k, v in pairs(ChaosNewSpellFxIds.effects) do real[k] = v end
-- O1039: a hand row of new_spell_pack_overrides.csv may name the spell's element where the code art drew another; the table's
-- element column (new_spell_pack_fx.csv, 11th field) is the one the pick holds
local pickEl = {}
do
	local f = assert(io.open("data/spells/new_spell_pack_fx.csv", "r"))
	local first = true
	for line in f:lines() do
		if not first then
			local fields, i = {}, 1
			for v in line:gmatch("([^,]*),") do
				fields[i] = v
				i = i + 1
				if i > 11 then break end
			end
			pickEl[fields[1]] = fields[11]
		end
		first = false
	end
	f:close()
end
local function elOf(name)
	return pickEl[name] or real[name].el
end
local used = {}
local function packOk(name, e, want)
	ok(e.id >= 5442 and e.id <= 9267, name .. ": a purchased effect id of pair 82 / 106")
	ok(tags[e.id] == want or tags[e.id] == "any", name .. ": tagged " .. tostring(tags[e.id]) .. ", the spell is " .. want)
	ok(not used[e.id], name .. ": effect " .. e.id .. " taken once")
	used[e.id] = true
end
local n = 0
for name, e in pairs(W.effects) do
	ok(real[name], name .. ": a name of the code art")
	packOk(name, e, elOf(name))
	n = n + 1
end
for name, set in pairs(W.heads) do
	ok(W.effects[name], name .. ": a heading set has its plain alt")
	for _, d in ipairs({"n", "ne", "e", "se", "s", "sw", "w", "nw"}) do
		ok(set[d], name .. ": heading " .. d)
		packOk(name .. "_" .. d, set[d], elOf(name))
	end
end
for name, m in pairs(W.missiles) do
	if name == "nsf_templar_spear" then -- the one original missile (owner 2026-12-22): one byte, so no fallback and no send offset
		ok(m.id == 28 and m.fb == nil and m.dx == nil and m.dy == nil, name .. ": the ethereal spear as it is")
	else
		ok(m.id >= 256 and m.id <= 363 and m.fb >= 1 and m.fb <= 255, name .. ": a missile of pair 106 with a fallback")
	end
end
eq(n, 216, "every effect name of the code art is mapped")

ChaosWideMissiles = {FALLBACK = {}, id = function(id, fb) return id end}
ChaosNewSpellFxIds = nil
ChaosNewSpellPackIds = {pair = 121,
	effects = {nsf_test_burst = {id = 6000, dx = 0, dy = 0, ms = 100, el = "fire", src = "x"},
		nsf_test_cone = {id = 6001, dx = 0, dy = 0, ms = 100, el = "fire", src = "y"}},
	heads = {nsf_test_cone = {src = "z", n = {id = 6100, dx = 2, dy = 0}, e = {id = 6102, dx = 5, dy = 2},
		ne = {id = 6101, dx = 0, dy = 0}, se = {id = 6103, dx = 0, dy = 0}, s = {id = 6104, dx = 0, dy = 0},
		sw = {id = 6105, dx = 0, dy = 0}, w = {id = 6106, dx = 0, dy = 0}, nw = {id = 6107, dx = 0, dy = 0}}},
	missiles = {nsf_test_orb = {id = 300, fb = 4, el = "fire", src = "o"}}}
C.PACK = true
sent = {}
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_burst") and sent[1].id == 6000, "a mapped name sends the purchased effect")
ok(C.headed("nsf_test_cone") and not C.headed("nsf_test_burst"), "headed")
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_cone", nil, 1) and sent[2].id == 6102 and sent[2].x == 105, "east heading")
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_cone", nil, 7) and sent[3].id == 6101, "north-east heading")
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_cone") and sent[4].id == 6001, "no heading: the plain alt")
ok(C.shoot(from, {x = 2, y = 2, z = 7}, "nsf_test_orb") and sent[5].shot == 300, "a mapped missile")
-- a missile row with a send offset, on an engine without src-patch 0107: the plain line, as it was before the patch
eq(W.missiles.nsf_warrior_anvil.id, 338, "Anvil Toss sends the boulder")
eq(W.missiles.nsf_necromancer_bone_throw.id, 299, "Skeletal Volley sends the skulls and bones")
eq(W.missiles.nsf_necromancer_bone_throw.dx .. "," .. W.missiles.nsf_necromancer_bone_throw.dy, "1,1", "at the offset of its art")
do
	local plainPosition, flown = Position, nil
	function Position(x, y, z)
		return {x = x, y = y, z = z, sendDistanceEffect = function(self, to, id) flown = {self.x, self.y, to.x, to.y, id} end}
	end
	ChaosNewSpellPackIds.missiles.nsf_test_wide = {id = 301, dx = 1, dy = 1, fb = 4, el = "fire", src = "w"}
	ok(C.shoot(Position(1, 1, 7), Position(5, 3, 7), "nsf_test_wide"), "a missile with an offset")
	eq(table.concat(flown, ","), "1,1,5,3,301", "is not moved, and no error")
	ok(C.shoot(Position(1, 1, 7), Position(5, 3, 7), "nsf_test_orb"), "a missile without an offset")
	eq(table.concat(flown, ","), "1,1,5,3,300", "on the plain line")
	local wideId = ChaosWideMissiles.id
	ChaosWideMissiles.id = function(id, fb) return id > 255 and fb or id end
	C.shoot(Position(1, 1, 7), Position(5, 3, 7), "nsf_test_wide")
	eq(table.concat(flown, ","), "1,1,5,3,4", "the fallback is not moved")
	ChaosWideMissiles.id = wideId
	Position = plainPosition
end
-- two observers of one cast on an engine without src-patch 0107, as src-patch 0094 serves them: `wide` asked for 16-bit missile
-- ids, `narrow` gets one byte, the fallback the engine holds at that moment or nothing. The offset belongs to the art of 299, so only `wide` may see a moved line
do
	local plainPosition, plainGame, fallback = Position, Game, {}
	local wide, narrow = {}, {}
	Game = {setMissileFallback = function(id, fb)
		fallback[id] = fb and fb > 0 and fb or nil
		return true
	end}
	function Position(x, y, z)
		return {x = x, y = y, z = z, sendDistanceEffect = function(self, to, id)
			local line = self.x .. "," .. self.y .. "," .. to.x .. "," .. to.y .. ","
			if id ~= C.BLANK then -- a blank missile draws nothing
				wide[#wide + 1] = line .. id
			end
			local byte = id <= 255 and id or fallback[id]
			if byte then
				narrow[#narrow + 1] = line .. byte
			end
		end}
	end
	local function cast(fx, fy, tx, ty, name)
		wide, narrow = {}, {}
		ok(C.shoot(Position(fx, fy, 7), Position(tx, ty, 7), name), name .. ": sent")
		return table.concat(wide, " "), table.concat(narrow, " ")
	end
	ChaosNewSpellPackIds.missiles.nsf_necromancer_bone_throw = W.missiles.nsf_necromancer_bone_throw
	C.register()
	local w, n = cast(100, 200, 100, 199, "nsf_necromancer_bone_throw")
	eq(w, "101,201,101,200,299", "16-bit client: 299 once, at the offset of its art")
	eq(n, "100,200,100,199,36", "one-byte client: the bone once, on the plain line")
	eq(fallback[299], 36, "the fallback of 299 is back after the cast")
	w, n = cast(100, 200, 105, 203, "nsf_necromancer_bone_throw")
	eq(w .. " " .. n, "101,201,106,204,299 100,200,105,203,36", "a second cast, another heading")
	w, n = cast(65534, 200, 65530, 200, "nsf_necromancer_bone_throw")
	eq(w .. " " .. n, "65534,200,65530,200,299 65534,200,65530,200,36", "at the end of the map both ends stay, the line keeps its heading")
	w, n = cast(1, 1, 5, 3, "nsf_test_orb")
	eq(w .. " " .. n, "1,1,5,3,300 1,1,5,3,4", "a missile without an offset: one send for both")
	-- the five figures of the decision sheet (owner 2026-12-22) as the door sends them
	ChaosNewSpellPackIds.missiles.nsf_templar_spear = W.missiles.nsf_templar_spear
	C.register()
	w, n = cast(100, 200, 105, 203, "nsf_templar_spear")
	eq(w .. " " .. n, "100,200,105,203,28 100,200,105,203,28", "Hallowed Spear: the ethereal spear on its line, once, for both clients")
	local at
	function Position(x, y, z)
		return {x = x, y = y, z = z, sendMagicEffect = function(self, id) at = (self.x - 100) .. "," .. (self.y - 200) .. "," .. id end}
	end
	for name, want in pairs({nsf_thief_focus = "0,0,8303", nsf_monk_still_mind = "1,1,8012", nsf_monk_flowing_mantra = "1,1,7991",
		nsf_thief_bind = "1,1,7944"}) do
		ChaosNewSpellPackIds.effects[name] = W.effects[name]
		ok(C.at(Position(100, 200, 7), name) and at == want, name .. ": sent as " .. want .. ", got " .. tostring(at))
	end
	Position, Game = plainPosition, plainGame
end
-- src-patch 0107: position:sendMissileArt takes the offset of the art and the fallback of the send, and the engine chooses per client. The
-- mock below follows its rules (the real functions are compiled and run by tools/missile_art_patch_test.py). Two observers of
-- each shot: `wide` draws 16-bit ids, `narrow` gets one byte. The 23 projectiles whose art is 3 x 3 fly on their own line for the
-- client that draws them; every other missile of every new spell goes out exactly as before
do
	local plainPosition, plainGame, plainPack, plainCode = Position, Game, ChaosNewSpellPackIds, ChaosNewSpellFxIds
	local fallback, wide, narrow, sends, sets = {}, {}, {}, 0, 0
	local newEngine = true
	Game = {setMissileFallback = function(id, fb)
		sets = sets + 1
		fallback[id] = fb and fb > 0 and fb or nil
		return true
	end}
	local function line(a, b, d)
		return (a.x + d) .. "," .. (a.y + d) .. "," .. (b.x + d) .. "," .. (b.y + d) .. ","
	end
	local function plain(self, to, id)
		sends = sends + 1
		if id ~= C.BLANK then
			wide[#wide + 1] = line(self, to, 0) .. id
		end
		local byte = id <= 255 and id or fallback[id]
		if byte then
			narrow[#narrow + 1] = line(self, to, 0) .. byte
		end
	end
	local function art(self, to, id, dx, dy, fb)
		sends = sends + 1
		ok(dx == dy, "every offset of the table is the same both ways")
		local far = math.max(self.x, self.y, to.x, to.y) + dx > 65534
		wide[#wide + 1] = line(self, to, far and 0 or dx) .. id
		local byte = id <= 255 and id or fb or fallback[id]
		if byte then
			narrow[#narrow + 1] = line(self, to, (far or id > 255) and 0 or dx) .. byte
		end
	end
	function Position(x, y, z)
		return {x = x, y = y, z = z, sendDistanceEffect = plain, sendMissileArt = newEngine and art or nil}
	end
	local function cast(fx, fy, tx, ty, name)
		wide, narrow, sends = {}, {}, 0
		ok(C.shoot(Position(fx, fy, 7), Position(tx, ty, 7), name), name .. ": sent")
		return table.concat(wide, " "), table.concat(narrow, " ")
	end
	-- the size of the art of each missile, from the catalog of its set
	local size = {}
	for _, file in ipairs({"spellcraft3_fx_catalog.csv", "spellcraft4_fx_catalog.csv"}) do
		for l in io.lines("data/spells/" .. file) do
			local id, wh = l:match("^missile,(%d+),[^,]*,[^,]*,[^,]*,[^,]*,(%d+x%d+),")
			if id then size[tonumber(id)] = wh end
		end
	end
	ChaosNewSpellPackIds, ChaosNewSpellFxIds, ChaosSpellcraft4SpellIds = W, nil, nil
	dofile("data/lib/chaos_new_spell_fx_ids.lua")
	C.ON, C.ON4, C.PACK = true, false, true
	C.register()
	local STEP = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}, {-1, 1}, {1, 1}, {-1, -1}, {1, -1}} -- N E S W SW SE NW NE
	-- casters, but also the enemy a chain leaves, a minion, a trap: the door only sees positions
	local ORIGIN = {{100, 200}, {1024, 1024}, {32000, 31}}
	local function each(fn)
		for _, o in ipairs(ORIGIN) do
			for _, s in ipairs(STEP) do
				for _, far in ipairs({1, 2, 7}) do
					fn(o[1], o[2], o[1] + s[1] * far, o[2] + s[2] * far)
				end
			end
		end
	end
	local movedNames, all = {}, 0
	for name in pairs(ChaosNewSpellFxIds.missiles) do
		all = all + 1
		local m = C.missile(name)
		local d = size[m.id] == "3x3" and 1 or 0
		if d == 1 then movedNames[#movedNames + 1] = m.id end
		sets = 0
		each(function(fx, fy, tx, ty)
			local w, n = cast(fx, fy, tx, ty, name)
			eq(w, line({x = fx, y = fy}, {x = tx, y = ty}, d) .. m.id, name .. ": the client that draws it")
			eq(n, line({x = fx, y = fy}, {x = tx, y = ty}, 0) .. (m.fb or m.id), name .. ": the client that gets the fallback")
			eq(sends, 1, name .. ": one send")
		end)
		eq(sets, 0, name .. ": the table of fallbacks is not touched")
		eq((m.dx or 0) .. "," .. (m.dy or 0), d .. "," .. d, name .. ": the row has the offset of a " .. tostring(size[m.id]) .. " art")
		-- an end off the map: both stay
		for _, e in ipairs({{65534, 200, 65530, 200}, {65530, 200, 65534, 200}, {200, 65534, 200, 65530}, {200, 65530, 200, 65534}}) do
			local w = cast(e[1], e[2], e[3], e[4], name)
			eq(w, table.concat(e, ",") .. "," .. m.id, name .. ": at the end of the map the line stays")
		end
	end
	table.sort(movedNames)
	eq(all, 24, "every missile name of the new spells")
	eq(table.concat(movedNames, " "), "269 274 276 277 279 282 283 294 295 299 300 301 302 318 329 330 331 339 340 341 349 353",
		"21 of the study and the 299 of Skeletal Volley; not the 338 of Anvil Toss, 2 x 2, nor the 28 of Hallowed Spear")

	-- the same table on the engine without the patch: 299 by its two sends, everything else on the plain line in one
	newEngine = false
	for name in pairs(ChaosNewSpellFxIds.missiles) do
		local m = C.missile(name)
		local two = m.id == 299
		each(function(fx, fy, tx, ty)
			local w, n = cast(fx, fy, tx, ty, name)
			eq(w, line({x = fx, y = fy}, {x = tx, y = ty}, two and 1 or 0) .. m.id, name .. ": old engine, 16-bit client")
			eq(n, line({x = fx, y = fy}, {x = tx, y = ty}, 0) .. (m.fb or m.id), name .. ": old engine, one-byte client")
			eq(sends, two and 2 or 1, name .. ": old engine, sends")
		end)
		eq(fallback[m.id], m.fb, name .. ": old engine, the fallback is in place after the cast")
	end
	newEngine = true

	-- the offset goes with the figure that is sent, not with the name of the spell: pair 122 gives Static Orb the 1 x 1 443
	C.ON4 = true
	C.register()
	local w, n = cast(100, 200, 105, 203, "nsf_mystic_static_orb")
	eq(w .. " " .. n, "100,200,105,203,443 100,200,105,203,5", "pair 122: Static Orb on the plain line")
	eq(size[443], "1x1", "as its art asks")
	w = cast(100, 200, 105, 203, "nsf_warrior_shield")
	eq(w, "101,201,106,204,330", "pair 122: a name that keeps its figure keeps its offset")
	C.ON4 = false
	-- the switch of the purchased art off: the code art, one tile, no offset
	C.PACK = false
	for name, m in pairs(ChaosNewSpellFxIds.missiles) do
		w, n = cast(100, 200, 105, 203, name)
		eq(w .. " " .. n, "100,200,105,203," .. m.id .. " 100,200,105,203," .. m.fb, name .. ": the code art as before")
	end
	C.PACK = true
	-- a server that may not send wide ids: the fallback for everybody, not moved
	local wideId = ChaosWideMissiles.id
	ChaosWideMissiles.id = function(id, fb) return id > 255 and fb or id end
	w, n = cast(100, 200, 105, 203, "nsf_warrior_shield")
	eq(w .. " " .. n, "100,200,105,203,36 100,200,105,203,36", "no wide ids: the fallback on the plain line")
	ChaosWideMissiles.id = wideId
	-- below pair 121 the door sends nothing: the spell draws its own shot
	C.ON = false
	wide = {}
	for name in pairs(ChaosNewSpellFxIds.missiles) do
		ok(not C.shoot(Position(100, 200, 7), Position(105, 203, 7), name), name .. ": below pair 121")
	end
	eq(#wide, 0, "below pair 121 nothing is sent")
	C.ON = true
	Position, Game, ChaosNewSpellPackIds, ChaosNewSpellFxIds = plainPosition, plainGame, plainPack, plainCode
end
-- the blank missile that carries the one-byte fallback is no missile of ours
for _, set in ipairs({I.missiles, W.missiles}) do
	for name, m in pairs(set) do
		ok(m.id ~= C.BLANK, name .. ": not the blank missile")
	end
end
C.ON = false
ok(not C.at({x = 100, y = 100, z = 7}, "nsf_test_burst") and not C.headed("nsf_test_cone"), "the gate holds the purchased art too")
C.ON = true
C.PACK = false
ChaosNewSpellFxIds = {pair = 121, effects = {nsf_test_burst = {id = 9309, dx = 0, dy = 0, ms = 100, el = "fire"}}, missiles = {}}
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_burst") and sent[6].id == 9309, "the switch off: the code art again")

-- O1002: the Vol. 4 table of pair 122 wins over the O993 pick, only while the pair 122 gate is on
ChaosSpellcraft4SpellIds = nil
dofile("data/lib/chaos_spellcraft4_spell_ids.lua")
local V = ChaosSpellcraft4SpellIds
eq(V.pair, 122, "the Vol. 4 table is of pair 122")
local used4, n4 = {}, 0
local function sc4Ok(name, e, want)
	ok(e.id >= 9757 and e.id <= 10437, name .. ": a Vol. 4 effect id of pair 122")
	ok(tags[e.id] == want or tags[e.id] == "any", name .. ": tagged " .. tostring(tags[e.id]) .. ", the spell is " .. want)
	ok(not used4[e.id], name .. ": effect " .. e.id .. " taken once")
	used4[e.id] = true
end
for name, e in pairs(V.effects) do
	ok(real[name] and W.effects[name] and not W.heads[name], name .. ": a plain effect name of the O993 table")
	sc4Ok(name, e, real[name].el)
	n4 = n4 + 1
end
for name, set in pairs(V.heads) do
	ok(W.heads[name], name .. ": a heading set of the O993 table (its plain alt stays)")
	for _, d in ipairs({"n", "ne", "e", "se", "s", "sw", "w", "nw"}) do
		sc4Ok(name .. "_" .. d, set[d], real[name].el)
	end
	n4 = n4 + 1
end
for name, m in pairs(V.missiles) do
	ok(W.missiles[name], name .. ": a missile name of the O993 table")
	ok(m.id >= 420 and m.id <= 446 and m.fb >= 1 and m.fb <= 255, name .. ": a missile of pair 122 with a fallback")
	n4 = n4 + 1
end
ok(n4 > 0, "some names take a Vol. 4 effect")

ChaosWideMissiles = {FALLBACK = {}, id = function(id, fb) return id end}
ChaosSpellcraft4SpellIds = {pair = 122,
	effects = {nsf_test_burst = {id = 9800, dx = 1, dy = 1, ms = 100, el = "fire", src = "a"}},
	heads = {nsf_test_cone = {src = "b", n = {id = 10200, dx = 2, dy = 0}, e = {id = 10202, dx = 3, dy = 1},
		ne = {id = 10201, dx = 0, dy = 0}, se = {id = 10203, dx = 0, dy = 0}, s = {id = 10204, dx = 0, dy = 0},
		sw = {id = 10205, dx = 0, dy = 0}, w = {id = 10206, dx = 0, dy = 0}, nw = {id = 10207, dx = 0, dy = 0}}},
	missiles = {nsf_test_orb = {id = 430, fb = 5, el = "fire", src = "c"}}}
C.PACK = true
C.ON = true
C.ON4 = false
sent = {}
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_burst") and sent[1].id == 6000, "below pair 122: the O993 pick")
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_cone", nil, 1) and sent[2].id == 6102, "below pair 122: the O993 heading")
ok(C.shoot(from, {x = 2, y = 2, z = 7}, "nsf_test_orb") and sent[3].shot == 300, "below pair 122: the O993 missile")
eq(C.fallbacks()[430], nil, "below pair 122: no Vol. 4 fallback")
C.ON4 = true
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_burst") and sent[4].id == 9800 and sent[4].x == 101, "pair 122: the Vol. 4 effect")
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_cone", nil, 1) and sent[5].id == 10202 and sent[5].x == 103, "pair 122: east heading")
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_cone") and sent[6].id == 6001, "pair 122, no heading: the O993 plain alt")
ok(C.headed("nsf_test_cone"), "pair 122: still headed")
ok(C.shoot(from, {x = 2, y = 2, z = 7}, "nsf_test_orb") and sent[7].shot == 430, "pair 122: the Vol. 4 missile")
eq(C.fallbacks()[430], 5, "pair 122: its fallback")
C.SC4 = false
ok(C.at({x = 100, y = 100, z = 7}, "nsf_test_burst") and sent[8].id == 6000, "the switch off: the O993 pick again")
C.SC4 = true
C.ON = false
ok(not C.at({x = 100, y = 100, z = 7}, "nsf_test_burst"), "below pair 121 nothing at all")
C.ON = true

-- gate F2: the figures client/tools/sprites/new_spell_craft.py measures are the ids in the text of the pack table, so on pair 121 the
-- door sends exactly those: every name, without a direction and in the eight, to everyone and to one player; every missile
do
	ChaosNewSpellPackIds, ChaosNewSpellFxIds, ChaosWideMissiles = nil, nil, {FALLBACK = {}, id = function(id) return id end}
	local D = dofile("data/lib/chaos_new_spell_fx.lua")
	D.ON, D.ON4 = true, false
	local rows, part, set = {effects = {}, heads = {}, missiles = {}}, nil, nil
	for line in io.lines("data/lib/chaos_new_spell_pack_ids.lua") do
		part = line:match("^\t(%a+) = {$") or part
		local name = line:match("^\t\t(nsf_[%w_]+) = {")
		if name and part == "heads" then
			set = {}
			rows.heads[name] = set
		end
		local id, rest = line:match("{id = (%d+)(.*)")
		if id then
			local e = {id = tonumber(id), dx = tonumber(rest:match("dx = (%-?%d+)") or 0), dy = tonumber(rest:match("dy = (%-?%d+)") or 0)}
			if part == "heads" then
				set[line:match("^%s*(%a+) = {")] = e
			else
				rows[part][name] = e
			end
		end
	end
	local plainPosition, plainGame, got = Position, Game, nil
	function Position(x, y, z)
		return {x = x, y = y, z = z,
			sendMagicEffect = function(self, id, who) got[#got + 1] = id .. " " .. self.x .. "," .. self.y .. " " .. tostring(who) end,
			sendDistanceEffect = function(self, to, id)
				if id ~= D.BLANK then
					got[#got + 1] = id .. " " .. self.x .. "," .. self.y .. " " .. to.x .. "," .. to.y
				end
			end,
			-- src-patch 0107: the engine moves both ends by the offset of the art
			sendMissileArt = function(self, to, id, dx, dy)
				got[#got + 1] = id .. " " .. (self.x + dx) .. "," .. (self.y + dy) .. " " .. (to.x + dx) .. "," .. (to.y + dy)
			end}
	end
	local names, sends = {}, 0
	for name in pairs(rows.effects) do names[name] = true end
	for name in pairs(rows.heads) do names[name] = true end
	for name in pairs(names) do
		for dir = -1, 7 do
			local e = dir >= 0 and rows.heads[name] and rows.heads[name][D.HEADING[dir]] or rows.effects[name]
			ok(e, name .. ": a plain figure for a caller without a direction")
			for _, who in ipairs({false, 42}) do
				got = {}
				D.at(Position(100, 100, 7), name, who or nil, dir >= 0 and dir or nil)
				eq(table.concat(got, " | "), e.id .. " " .. (100 + e.dx) .. "," .. (100 + e.dy) .. " " .. tostring(who or nil),
					name .. " heading " .. dir .. ": the measured figure is sent")
				sends = sends + 1
			end
		end
	end
	for _, game in ipairs({{}, {setMissileFallback = function() return true end}}) do
		Game = game
		for name, m in pairs(rows.missiles) do
			got = {}
			D.shoot(Position(100, 100, 7), Position(104, 98, 7), name)
			eq(table.concat(got, " | "), m.id .. " " .. (100 + m.dx) .. "," .. (100 + m.dy) .. " " .. (104 + m.dx) .. "," .. (98 + m.dy),
				name .. ": the measured missile is sent")
			sends = sends + 1
		end
	end
	ok(sends > 3000, "the whole table: " .. sends .. " sends")
	Position, Game = plainPosition, plainGame
end

print("new_spell_fx_test: " .. checks .. " checks ok")
