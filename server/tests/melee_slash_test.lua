-- Run from the server/ folder: luajit tests/melee_slash_test.lua (and lua5.3; CI runs both)
-- The melee slashes (O878, client pair 101): data/lib/chaos_slash_fx.lua and the generated chaos_slash_fx_ids.lua (below
-- pair 101 nothing is sent; the block 8317.. dense; every slash and thrust has its 4 headings), the rules of
-- melee_slash_core.lua (pick by crit, daze, element, vocation line, family; ice keeps its effect; heading; the rate book;
-- the set rotation) and the glue melee_slash.lua on a mocked engine.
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

local sent = {}
local PosMeta = {}
PosMeta.__index = PosMeta
function PosMeta:sendMagicEffect(id, who)
	sent[#sent + 1] = {x = self.x, y = self.y, z = self.z, id = id, who = who}
end
function Position(x, y, z)
	return setmetatable({x = x, y = y, z = z}, PosMeta)
end

-- ------------------------------------------------------------------------------------------------ the door and the ids
local C = dofile("data/lib/chaos_slash_fx.lua")
eq(C.PAIR, 101, "the gate is pair 101")
eq(C.parsePair("chaosClientPair = 101 -- x"), 101, "the pair is read")
eq(C.parsePair("a = 1\nchaosClientPair = 100\n"), 100, "on a later line")

dofile("data/lib/chaos_slash_fx_ids.lua")
local I = ChaosSlashFxIds
eq(I.pair, 101, "the ids file names pair 101")
eq(I.first, 8317, "the block starts after effect 8316 of pair 100")
local ids, count = {}, 0
for name, e in pairs(I.effects) do
	count = count + 1
	ok(not ids[e.id], "id " .. e.id .. " once")
	ids[e.id] = name
	eq(e.dx, 1, name .. ": dx")
	eq(e.dy, 1, name .. ": dy")
	ok(e.ms > 0, name .. ": play time")
	ok(e.el == "physical" or e.el == "fire" or e.el == "energy" or e.el == "earth" or e.el == "holy" or e.el == "death",
		name .. ": element tag")
	ok(name:sub(1, 3) == "sl_", name .. ": prefix")
end
eq(count, I.count, "count")
for id = I.first, I.first + I.count - 1 do
	ok(ids[id], "id " .. id .. " is used")
end
for name in pairs(I.effects) do
	local base = name:match("^(.+)_n$")
	if base then
		for _, d in ipairs({"n", "e", "s", "w"}) do
			ok(I.effects[base .. "_" .. d], base .. ": heading " .. d)
		end
	end
end

C.ON = false
eq(C.at(Position(100, 100, 7), "sl_steel_crater"), false, "below pair 101 nothing is sent")
eq(C.headed(Position(100, 100, 7), "sl_steel_cleave", "e"), false, "nor by heading")
eq(#sent, 0, "no effect went out")
eq(C.entry("sl_steel_crater"), nil, "no entry with the gate off")
C.ON = true
local e = C.entry("sl_steel_crater")
ok(e, "an entry with the gate on")
eq(C.at(Position(100, 100, 7), "sl_steel_crater"), true, "sent")
eq(sent[1].id, e.id, "its id")
eq(sent[1].x, 101, "x at the send offset")
eq(sent[1].y, 101, "y at the send offset")
eq(C.nameFor("sl_steel_cleave", "n"), "sl_steel_cleave_n", "a slash by its heading")
eq(C.nameFor("sl_steel_crater", "n"), "sl_steel_crater", "a slam has no heading")
eq(C.nameFor("sl_steel_cleave", "x"), "sl_steel_cleave_e", "an unknown heading: east, the pack's own")
eq(C.nameFor("sl_nothing", "e"), nil, "an unknown name")
eq(C.headed(Position(10, 10, 7), "sl_steel_cleave", "w"), true, "sent by heading")
eq(sent[2].id, I.effects.sl_steel_cleave_w.id, "the west heading went out")
eq(C.to("p", {x = 1, y = 2, z = 3}, "sl_steel_crater"), true, "to one player")
eq(sent[3].who, "p", "only that player")
eq(C.at(nil, "sl_steel_crater"), false, "no position, nothing")

-- ------------------------------------------------------------------------------------------------ the rules
local Core = dofile("data/scripts/chaos/melee_slash_core.lua")
local cfg = Core.config
for _, name in ipairs(Core.names(cfg)) do
	ok(C.nameFor(name, "e"), "the config name " .. name .. " is an effect of the ids file")
end
eq(Core.heading(5, 5, 6, 5), "e", "east")
eq(Core.heading(5, 5, 4, 5), "w", "west")
eq(Core.heading(5, 5, 5, 4), "n", "north")
eq(Core.heading(5, 5, 5, 6), "s", "south")
eq(Core.heading(5, 5, 6, 6), "e", "a diagonal: east or west")
eq(Core.heading(5, 5, 4, 4), "w", "north-west: west")
eq(Core.heading(5, 5, 5, 5), "e", "one tile: east")
eq(Core.element("physical", nil), "physical", "a plain hit")
eq(Core.element("physical", "fire"), "fire", "the element part first")
eq(Core.element("death", nil), "death", "a non-physical primary")

local function pick(ctx)
	return (Core.pick(cfg, ctx))
end
eq(pick({family = "sword", element = "physical", turn = 0}), "sl_steel_drawcut", "a sword: the first of its set")
eq(pick({family = "sword", element = "physical", turn = 1}), "sl_steel_cleave", "then the second")
eq(pick({family = "sword", element = "physical", turn = 3}), "sl_steel_drawcut", "the set turns round")
eq(pick({family = "axe", element = "physical", turn = 0}), "sl_steel_whirl", "an axe")
eq(pick({family = "club", element = "physical"}), "sl_steel_crater", "a club")
eq(pick({family = "club", element = "physical", daze = true}), "sl_gale_boulder", "a club that dazed")
eq(pick({family = "sword", element = "physical", daze = true}), "sl_steel_drawcut", "only a club dazes")
eq(pick({family = "sword", element = "fire"}), "sl_flame_arc", "a fire hit")
eq(pick({family = "sword", element = "fire", crit = true}), "sl_flame_burst", "a fire crit")
eq(pick({family = "axe", element = "death", turn = 2}), "sl_void_cleave", "a death hit")
eq(pick({family = "sword", element = "earth"}), "sl_venom_lash", "earth and poison")
eq(pick({family = "sword", element = "energy", turn = 1}), "sl_astral_thrust", "energy")
eq(pick({family = "sword", element = "ice"}), nil, "ice keeps its effect of before")
eq(select(2, Core.pick(cfg, {family = "sword", element = "ice"})), "keep", "the reason is keep")
eq(pick({family = "sword", element = "physical", vocId = 23}), "sl_holy_slash", "the Templar line cuts with holy light")
eq(pick({family = "sword", element = "physical", vocId = 24, crit = true}), "sl_holy_cross", "a Templar crit")
eq(pick({family = "axe", element = "physical", vocId = 14}), "sl_blood_rend", "a Berserker bleeds")
eq(pick({family = "fist", element = "physical", vocId = 17}), "sl_gale_crescent", "a Monk's fists")
eq(pick({family = "sword", element = "physical", vocId = 13, turn = 1}), "sl_gale_flurry", "a Samurai")
eq(pick({family = "sword", element = "physical", vocId = 4}), "sl_steel_drawcut", "a Warrior: the family")
eq(pick({family = "sword", element = "holy", vocId = 4}), "sl_holy_slash", "a holy hit of anyone")
eq(pick({family = "club", element = "physical", vocId = 14, daze = true}), "sl_gale_boulder", "the daze before the line")
eq(pick({family = "fist", element = "physical"}), "sl_steel_xcut", "fists of another class")
eq(pick({family = "bow", element = "physical"}), nil, "no set for anything else")
local off = {enabled = false}
eq((Core.pick(off, {family = "sword"})), nil, "switched off")
ok(Core.covers(cfg, "fire") and Core.covers(cfg, "holy"), "a fire or holy slash replaces the element sprite")
ok(not Core.covers(cfg, "ice") and not Core.covers(cfg, "physical") and not Core.covers(cfg, nil), "ice keeps it")

local st = Core.newState()
ok(Core.allow(st, cfg, 1, 1000), "the first slash")
ok(not Core.allow(st, cfg, 1, 1000 + cfg.minGapMs - 1), "not again within the gap")
ok(Core.allow(st, cfg, 2, 1001), "another attacker")
ok(Core.allow(st, cfg, 1, 1000 + cfg.minGapMs), "after the gap")
eq(Core.nextTurn(st, 1), 0, "the first turn")
eq(Core.nextTurn(st, 1), 1, "counted up")
eq(Core.sweep(st, cfg, 5000), 0, "nothing to forget yet")
eq(Core.sweep(st, cfg, 5000 + cfg.forgetMs + 10000), 2, "both attackers forgotten")
ok(st.turn[1] == nil and st.last[1] == nil, "their turns too")
ok(cfg.minGapMs >= 200, "the gap holds back a fast attacker")

-- ------------------------------------------------------------------------------------------------ the glue
COMBAT_NONE, COMBAT_PHYSICALDAMAGE, COMBAT_FIREDAMAGE, COMBAT_ICEDAMAGE = 0, 1, 8, 512
COMBAT_ENERGYDAMAGE, COMBAT_EARTHDAMAGE, COMBAT_DEATHDAMAGE, COMBAT_HOLYDAMAGE = 2, 4, 1024, 2048
local clock = 100000
local M = dofile("data/scripts/chaos/melee_slash.lua")
M.now = function() return clock end
local function creature(id, x, y, voc)
	return {
		getId = function() return id end,
		getPosition = function() return Position(x, y, 7) end,
		getVocation = function() return {getId = function() return voc end} end
	}
end
local player = creature(500, 10, 10, 4)
local monster = creature(900, 11, 10)
sent = {}
C.ON = false
eq(M.on(), false, "the glue is off below pair 101")
eq(M.hit(player, monster, "sword", -50, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE), false, "no slash below 101")
eq(M.covers(COMBAT_FIREDAMAGE), false, "the element sprite stays below 101")
C.ON = true
eq(M.hit(player, monster, "sword", -50, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE), true, "a sword hit sends a slash")
eq(sent[1].id, I.effects.sl_steel_drawcut_e.id, "the east heading of the first sword slash")
eq(sent[1].x, 12, "on the target at the send offset")
eq(M.hit(player, monster, "sword", -50, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE), false, "held by the gap")
clock = clock + cfg.minGapMs
local north = creature(901, 10, 9)
eq(M.hit(player, north, "sword", -50, COMBAT_PHYSICALDAMAGE, -10, COMBAT_FIREDAMAGE), true, "a fire sword")
eq(sent[2].id, I.effects.sl_flame_sweep_n.id, "its second fire slash, turned north")
clock = clock + cfg.minGapMs
eq(M.hit(player, monster, "sword", -50, COMBAT_PHYSICALDAMAGE, -10, COMBAT_FIREDAMAGE, true), true, "a fire crit")
eq(sent[3].id, I.effects.sl_flame_burst.id, "the burst")
clock = clock + cfg.minGapMs
eq(M.hit(player, monster, "sword", -50, COMBAT_PHYSICALDAMAGE, -10, COMBAT_ICEDAMAGE), false, "an ice sword keeps its effect")
ChaosWeaponFamiliesGlue = {lastDaze = 900}
eq(M.hit(player, monster, "club", -50, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE), true, "a club that dazed")
eq(sent[4].id, I.effects.sl_gale_boulder.id, "the boulder")
ChaosWeaponFamiliesGlue = nil
clock = clock + cfg.minGapMs
eq(M.hit(player, monster, "sword", 0, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE), false, "a hit of nothing")
eq(M.covers(COMBAT_HOLYDAMAGE), true, "a holy slash replaces the element sprite")
eq(M.covers(COMBAT_ICEDAMAGE), false, "ice keeps it")
eq(#sent, 4, "four slashes went out")

print("melee_slash_test: " .. n .. " checks OK")
