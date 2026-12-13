-- Run from the server/ folder: luajit tests/spellcraft4_fx_test.lua (and lua5.3; CI runs both)
-- The picked spell effects and projectiles of the fourth volume of a purchased 32 px spell effect set (O1002, client pair 122,
-- data/lib/chaos_spellcraft4_fx.lua and the generated chaos_spellcraft4_fx_ids.lua): below pair 122 nothing is sent; with the
-- gate an effect goes out at its send offset and a projectile as its 16-bit id where the engine takes it, else as its
-- one-byte fallback; the effect ids are the block 9757.. dense (after effect 9756 of pair 121), the missiles 420.. dense
-- (after missile 419); every heading set has 8 names; the numbers held equal to client_pair.py.
local n = 0
local function eq(a, b, m)
	n = n + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end
local function ok(v, m)
	n = n + 1
	if not v then
		error(m or "not true", 2)
	end
end
local function slurp(path)
	local f = assert(io.open(path, "r"), path)
	local text = f:read("*a")
	f:close()
	return text
end

local sent = {}
local PosMeta = {}
PosMeta.__index = PosMeta
function PosMeta:sendMagicEffect(id, who)
	sent[#sent + 1] = {x = self.x, y = self.y, z = self.z, id = id, who = who}
end
function PosMeta:sendDistanceEffect(to, id)
	sent[#sent + 1] = {x = self.x, y = self.y, z = self.z, tx = to.x, ty = to.y, id = id, shot = true}
end
function Position(x, y, z)
	return setmetatable({x = x, y = y, z = z}, PosMeta)
end

Game = nil
local C = dofile("data/lib/chaos_spellcraft4_fx.lua")
eq(ChaosSpellcraft4Fx, C, "the lib registers itself")
eq(C.PAIR, 122, "the gate is pair 122")
ok(slurp("tools/client_pair.py"):find("\nPAIR_SPELLCRAFT4 = 122 ", 1, true), "client_pair.py PAIR_SPELLCRAFT4 is C.PAIR")
eq(C.parsePair("chaosClientPair = 122 -- x"), 122, "the pair is read")
eq(C.parsePair("a = 1\nchaosClientPair = 105\n"), 105, "on a later line")
eq(C.parsePair("nothing"), nil, "no key")

dofile("data/lib/chaos_spellcraft4_fx_ids.lua")
local I = ChaosSpellcraft4FxIds
eq(I.pair, 122, "the ids file names pair 122")
eq(I.first, 9757, "the effects start after effect 9756 of pair 121")
eq(I.missileFirst, 420, "the missiles start after missile 419 of pair 121")
local TAG = {any = true, physical = true, fire = true, ice = true, energy = true, earth = true, holy = true, death = true,
	arcane = true}
local ids, count, any = {}, 0, nil
for name, e in pairs(I.effects) do
	count = count + 1
	ok(not ids[e.id], "effect id " .. e.id .. " once")
	ids[e.id] = name
	ok(name:match("^sc4_"), name .. ": prefix")
	ok(e.dx >= 0 and e.dy >= 0 and e.ms > 0, name .. ": offset and play time")
	ok(TAG[e.el], name .. ": element tag")
	any = any or name
end
eq(count, I.count, "effect count")
for id = I.first, I.first + I.count - 1 do
	ok(ids[id], "effect id " .. id .. " is used")
end
local heads = 0
for name in pairs(I.effects) do
	local base = name:match("^(.+)_n$")
	if base then
		heads = heads + 1
		for _, d in ipairs(C.DIRS) do
			ok(I.effects[base .. "_" .. d], base .. ": heading " .. d)
		end
	end
end
ok(heads > 0, "directional effects are in")
local mids, mcount, shot = {}, 0, nil
for name, m in pairs(I.missiles) do
	mcount = mcount + 1
	ok(not mids[m.id], "missile id " .. m.id .. " once")
	mids[m.id] = name
	ok(m.id >= 420 and m.id <= 65535, name .. ": a 16-bit missile id")
	ok(m.fb >= 1 and m.fb <= 255 and m.fb ~= 254, name .. ": a one-byte fallback")
	ok(m.dx >= 0 and m.dy >= 0 and m.ms > 0, name .. ": offset and loop time")
	ok(TAG[m.el], name .. ": element tag")
	shot = shot or name
end
eq(mcount, I.missileCount, "missile count")
for id = I.missileFirst, I.missileFirst + I.missileCount - 1 do
	ok(mids[id], "missile id " .. id .. " is used")
end

-- gate off: nothing
C.ON = false
eq(C.at(Position(100, 100, 7), any), false, "below pair 122 nothing is sent")
eq(C.shoot(Position(1, 1, 7), Position(5, 5, 7), shot), false, "no projectile below pair 122")
eq(#sent, 0, "nothing went out")
eq(C.entry(any), nil, "no entry with the gate off")

-- gate on
C.ON = true
local e = C.entry(any)
ok(e, "an entry with the gate on")
eq(C.at(Position(100, 100, 7), any), true, "sent")
eq(sent[1].id, e.id, "its id")
eq(sent[1].x, 100 + e.dx, "x at the send offset")
eq(sent[1].y, 100 + e.dy, "y at the send offset")
eq(C.to("p", {x = 1, y = 2, z = 3}, any), true, "to one player")
eq(sent[2].who, "p", "only that player")
eq(C.at(Position(1, 1, 7), "no_such_effect"), false, "an unknown name sends nothing")
eq(C.at(nil, any), false, "no position, nothing")
local base
for name in pairs(I.effects) do
	base = base or name:match("^(.+)_ne$")
end
eq(C.nameFor(base, "sw"), base .. "_sw", "a heading picks its effect")
eq(C.nameFor(base, "up"), base .. "_s", "an unknown heading falls back to south")
eq(C.headed(Position(10, 10, 7), base, "e"), true, "headed sends")
eq(sent[#sent].id, I.effects[base .. "_e"].id, "the east heading's id")

-- projectiles: the wide id where the engine and the client pair take it, else the fallback between the plain positions
local m = C.missile(shot)
local W = ChaosWideMissiles or dofile("data/lib/chaos_wide_missiles.lua")
W.recorded = 122
Game = {setMissileFallback = function() return true end}
local k = #sent
eq(C.shoot(Position(10, 10, 7), Position(14, 12, 7), shot), true, "a projectile goes out")
eq(sent[k + 1].shot, true, "as a distance effect")
eq(sent[k + 1].id, m.id, "its 16-bit id")
eq(sent[k + 1].x, 10 + m.dx, "from at the send offset")
eq(sent[k + 1].tx, 14 + m.dx, "to at the send offset")
Game = {}
eq(C.shoot(Position(10, 10, 7), Position(14, 12, 7), shot), true, "without the engine patch")
eq(sent[k + 2].id, m.fb, "the one-byte fallback")
eq(sent[k + 2].x, 10, "between the plain positions")
eq(C.shoot(Position(1, 1, 7), Position(2, 2, 7), "no_such_missile"), false, "an unknown name sends nothing")
eq(W.FALLBACK[m.id], m.fb, "the engine's fallback row is the same")
Game = nil

print("spellcraft4_fx_test: " .. n .. " checks OK")
