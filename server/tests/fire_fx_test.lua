-- Run from the server/ folder: luajit tests/fire_fx_test.lua (and lua5.3; CI runs both)
-- Seventeen fire, blast and lightning effects of two purchased effect packs (O914, client pair 113, data/lib/chaos_fire_fx.lua
-- and the generated chaos_fire_fx_ids.lua): below pair 113 nothing is sent; with the gate an effect goes out at its send
-- offset; the ids are the block 9292.. dense; the numbers held equal to client_pair.py.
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
function Position(x, y, z)
	return setmetatable({x = x, y = y, z = z}, PosMeta)
end

local C = dofile("data/lib/chaos_fire_fx.lua")
eq(ChaosFireFx, C, "the lib registers itself")
eq(C.PAIR, 113, "the gate is pair 113")
ok(slurp("tools/client_pair.py"):find("\nPAIR_FIRE_LOOT = 113 ", 1, true), "client_pair.py PAIR_FIRE_LOOT is C.PAIR")
eq(C.parsePair("chaosClientPair = 113 -- x"), 113, "the pair is read")
eq(C.parsePair("a = 1\nchaosClientPair = 112\n"), 112, "on a later line")
eq(C.parsePair("nothing"), nil, "no key")

dofile("data/lib/chaos_fire_fx_ids.lua")
local I = ChaosFireFxIds
eq(I.pair, 113, "the ids file names pair 113")
eq(I.first, 9292, "the effects start after effect 9291 of pair 112")
local ids, count, loops = {}, 0, 0
local ELS = {fire = true, earth = true, energy = true, physical = true}
for name, e in pairs(I.effects) do
	count = count + 1
	ok(not ids[e.id], "effect id " .. e.id .. " once")
	ids[e.id] = name
	ok(name:match("^fb_"), name .. ": prefix")
	ok(e.dx >= 0 and e.dy >= 0 and e.dx < 4 and e.dy < 4 and e.ms > 0, name .. ": offset inside 4 x 4 tiles, play time")
	ok(ELS[e.el], name .. ": element tag " .. tostring(e.el))
	ok(type(e.loop) == "boolean", name .. ": loop flag")
	ok(e.ms % 100 == 0, name .. ": 100 ms a phase")
	loops = loops + (e.loop and 1 or 0)
end
eq(count, I.count, "effect count")
eq(count, 17, "seventeen effects")
eq(loops, 2, "the fire shield and the small fire loop")
for id = I.first, I.first + I.count - 1 do
	ok(ids[id], "effect id " .. id .. " is used")
end
for _, k in ipairs({"fb_fire_pillar", "fb_fire_shield", "fb_fire_flower", "fb_magma_geyser", "fb_lava_puddle", "fb_small_fire",
		"fb_fire_hurricane", "fb_phoenix", "fb_poison_burst", "fb_energy_ring", "fb_boss_blast", "fb_sky_strike"}) do
	ok(I.effects[k], "the asked effect " .. k)
end
eq(I.effects.fb_poison_burst.el, "earth", "gas is poison")
eq(I.effects.fb_energy_ring.el, "energy", "the blue circle is energy")

-- gate off: nothing
C.ON = false
eq(C.at(Position(100, 100, 7), "fb_phoenix"), false, "below pair 113 nothing is sent")
eq(#sent, 0, "nothing went out")
eq(C.entry("fb_phoenix"), nil, "no entry with the gate off")
eq(#C.byElement("fire"), 0, "no names with the gate off")

-- gate on
C.ON = true
local e = C.entry("fb_phoenix")
ok(e, "an entry with the gate on")
eq(C.at(Position(100, 100, 7), "fb_phoenix"), true, "sent")
eq(sent[1].id, e.id, "its id")
eq(sent[1].x, 100, "x at the target: the send offset table adds dx")
eq(sent[1].y, 100, "y at the target: the send offset table adds dy")
eq(sent[1].z, 7, "the floor kept")
eq(C.to("p", {x = 1, y = 2, z = 3}, "fb_sky_strike"), true, "to one player")
eq(sent[2].who, "p", "only that player")
eq(C.at(Position(1, 1, 7), "no_such_effect"), false, "an unknown name sends nothing")
eq(C.at(nil, "fb_phoenix"), false, "no position, nothing")
eq(C.at({x = "a", y = 1, z = 7}, "fb_phoenix"), false, "a bad position, nothing")
-- the send offsets are rows of the shared table, gated at pair 113, so a send at the target lands on it
dofile("data/lib/chaos_fx_send_offsets.lua")
for name, fx in pairs(I.effects) do
	local o = ChaosFxSendOffset[fx.id]
	if fx.dx == 0 and fx.dy == 0 then
		eq(o, nil, name .. ": no offset row")
	else
		ok(o and o[1] == fx.dx and o[2] == fx.dy, name .. ": the offset table row is its dx, dy")
		eq(ChaosFxSendOffsetFrom[fx.id], 113, name .. ": held until pair 113")
	end
end
local E = C.byElement("energy")
eq(#E, 3, "three energy effects")
eq(E[1], "fb_energy_burst", "sorted")

print("fire_fx_test: " .. n .. " checks OK")
