-- Run from the server/ folder: luajit tests/magic_fx_test.lua (and lua5.3; CI runs both)
-- Thirteen effects of a free magic effect pack (O908, client pair 108, data/lib/chaos_magic_fx.lua and the generated
-- chaos_magic_fx_ids.lua): below pair 108 nothing is sent; with the gate an effect goes out at its send offset; the ids are
-- the block 9268.. dense; the numbers held equal to client_pair.py.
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

local C = dofile("data/lib/chaos_magic_fx.lua")
eq(ChaosMagicFx, C, "the lib registers itself")
eq(C.PAIR, 108, "the gate is pair 108")
ok(slurp("tools/client_pair.py"):find("\nPAIR_FREE_PACKS = 108 ", 1, true), "client_pair.py PAIR_FREE_PACKS is C.PAIR")
eq(C.parsePair("chaosClientPair = 108 -- x"), 108, "the pair is read")
eq(C.parsePair("a = 1\nchaosClientPair = 107\n"), 107, "on a later line")
eq(C.parsePair("nothing"), nil, "no key")

dofile("data/lib/chaos_magic_fx_ids.lua")
local I = ChaosMagicFxIds
eq(I.pair, 108, "the ids file names pair 108")
eq(I.first, 9268, "the effects start after effect 9267 of pair 107")
local TAG = {any = true, fire = true, ice = true, energy = true, earth = true, holy = true, death = true}
local ids, count, any, loops = {}, 0, nil, 0
for name, e in pairs(I.effects) do
	count = count + 1
	ok(not ids[e.id], "effect id " .. e.id .. " once")
	ids[e.id] = name
	ok(name:match("^mx_"), name .. ": prefix")
	ok(e.dx >= 0 and e.dy >= 0 and e.dx < 6 and e.dy < 6 and e.ms > 0, name .. ": offset and play time")
	ok(TAG[e.el], name .. ": element tag")
	ok(type(e.loop) == "boolean", name .. ": loop flag")
	loops = loops + (e.loop and 1 or 0)
	any = any or name
end
eq(count, I.count, "effect count")
eq(count, 13, "thirteen effects")
eq(loops, 6, "the flame loop, the four fire walls and the spiral loop")
for id = I.first, I.first + I.count - 1 do
	ok(ids[id], "effect id " .. id .. " is used")
end
for i = 1, 4 do
	local w = I.effects["mx_firewall_" .. i]
	ok(w and w.dx0 == 0 and w.dy0 == 0 and w.dx == 1 and w.dy == 0, "fire wall " .. i .. " on its target tile before, a tile right with its art at the feet (O917)")
end

-- gate off: nothing
C.ON = false
eq(C.at(Position(100, 100, 7), any), false, "below pair 108 nothing is sent")
eq(#sent, 0, "nothing went out")
eq(C.entry(any), nil, "no entry with the gate off")
eq(#C.byElement("fire"), 0, "no names with the gate off")

-- gate on
C.ON = true
C.FEET = false
local e = C.entry("mx_explosion")
ok(e, "an entry with the gate on")
eq(C.at(Position(100, 100, 7), "mx_explosion"), true, "sent")
eq(sent[1].id, e.id, "its id")
eq(sent[1].x, 100 + e.dx0, "x at the send offset (below pair 116)")
eq(sent[1].y, 100 + e.dy0, "y at the send offset (below pair 116)")
eq(sent[1].z, 7, "the floor kept")
eq(C.to("p", {x = 1, y = 2, z = 3}, "mx_midas"), true, "to one player")
eq(sent[2].who, "p", "only that player")
eq(C.at(Position(1, 1, 7), "no_such_effect"), false, "an unknown name sends nothing")
eq(C.at(nil, any), false, "no position, nothing")
eq(C.at({x = "a", y = 1, z = 7}, any), false, "a bad position, nothing")
local fire = C.byElement("fire")
eq(#fire, 8, "eight fire effects")
eq(fire[1], "mx_explosion", "sorted")
eq(C.byElement("energy")[2], "mx_lightning_strike", "the two lightnings")


-- O917: from pair 116 the lib sends at the target tile and data/lib/chaos_fx_send_offsets.lua adds dx, dy (gated at 116);
-- below it the lib adds the old offset dx0, dy0 itself
eq(C.FEET_PAIR, 116, "the feet form is pair 116")
ok(slurp("tools/client_pair.py"):find("\nPAIR_FX_FEET = 116 ", 1, true), "client_pair.py PAIR_FX_FEET is C.FEET_PAIR")
eq(I.feetPair, 116, "the ids file names the feet pair")
C.FEET = false
sent = {}
C.at(Position(100, 100, 7), "mx_firewall_1")
local m = I.effects["mx_firewall_1"]
eq(sent[1].x, 100 + m.dx0, "below pair 116: x at the old offset")
eq(sent[1].y, 100 + m.dy0, "below pair 116: y at the old offset")
C.FEET = true
sent = {}
C.at(Position(100, 100, 7), "mx_firewall_1")
eq(sent[1].x, 100, "from pair 116: sent at the target tile")
eq(sent[1].y, 100, "from pair 116: the offset is the send offset table's")
local SO = dofile("data/lib/chaos_fx_send_offsets.lua") or ChaosFxSendOffset
SO = ChaosFxSendOffset
for name, e in pairs(I.effects) do
	ok(type(e.dx0) == "number" and type(e.dy0) == "number", name .. ": the old offset")
	local row = SO[e.id]
	if e.dx == 0 and e.dy == 0 then
		eq(row, nil, name .. ": no send offset row")
	else
		ok(row and row[1] == e.dx and row[2] == e.dy, name .. ": its send offset row is dx, dy")
		eq(ChaosFxSendOffsetFrom[e.id], 116, name .. ": the row waits for pair 116")
	end
end

print("magic_fx_test: " .. n .. " checks OK")
