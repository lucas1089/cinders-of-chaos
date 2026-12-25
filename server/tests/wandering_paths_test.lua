-- Run from the server/ folder: luajit tests/wandering_paths_test.lua (or lua5.3; CI runs both)
-- Wandering Paths / Sendas Errantes (O964, wandering_paths_core.lua, wandering_paths_config.lua, wandering_paths.lua):
-- the config (34 modifiers by key from the rifts, sides, boons, the three left out), the opcode, storages and README
-- rows, the client's keys, the hunts (places file, campaign zones), the level window, the build (deterministic, raise,
-- one more modifier, harder with a boon, rerolls), prices on the curve, the rewards and their caps, the extras, the boons,
-- the session (members, leaving the hunt, the end), the payloads, the gold row, the pt-BR texts; then wandering_paths.lua
-- on a mocked engine: the offer at the guide, a buy, the enter with a party member, the path's monsters, the hits, a
-- kill with its extras, the rewards, leaving by a Town Portal, a death, the clock.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/wandering_paths_config.lua")
dofile("data/scripts/chaos/wandering_paths_core.lua")
local P = ChaosWanderingPathsCore
local R = ChaosRiftCore
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
local rift = dofile("data/scripts/chaos/rift_config.lua")
local ways = dofile("data/scripts/chaos/waystone_mods_config.lua")

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function slurp(path)
	local f = io.open(path)
	if not f then return nil end
	local t = f:read("*a")
	f:close()
	return t
end

-- ---------------------------------------------------------------- config, opcode, storages
eq(#P.validate(cfg), 0, "the config passes P.validate: " .. table.concat(P.validate(cfg), "; "))
eq(#cfg.mods, 34, "34 modifiers")
local keys = {}
for _, m in ipairs(cfg.mods) do
	keys[m.key] = m
end
for _, m in ipairs(ways.mods) do
	check(keys[m.key] ~= nil, "every waystone modifier is a path modifier: " .. m.key)
end
for _, k in ipairs({"swarm", "teeming", "warband", "brood", "frayed", "waning", "gilded", "coffer", "echo"}) do
	check(keys[k] ~= nil, "the rift-only modifier " .. k)
end
for _, k in ipairs({"twin", "wrath", "fragile"}) do
	check(keys[k] == nil, k .. " stays out")
end
for _, k in ipairs({"gilded", "coffer", "echo"}) do
	check(keys[k].boon == true and keys[k].side == nil, k .. " is a boon")
end
eq(keys.frayed.side, "suffix", "Frayed Wards is a suffix")
eq(keys.swarm.side, "prefix", "Swarm is a prefix")
for _, m in ipairs(rift.mods) do
	if keys[m.key] then
		eq(keys[m.key].range[1], m.range[1], "range by key from the rift: " .. m.key)
	end
end
eq(ChaosOpcodes.wanderingPaths, 100, "opcode in chaos_constants.lua")
eq(cfg.opcode, ChaosOpcodes.wanderingPaths, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "wanderingPaths" then
		check(op ~= 100, "opcode 100 also used by " .. name)
	end
end
-- the reference server's opcodes and the base client's ExtendedIds (server/README.md "Opcode collision check")
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 100, "100 is a reserved opcode " .. op)
end
eq(Chaos.storage.wanderingPaths, cfg.storage.base, "storage block")
eq(cfg.storage.base, 7101010, "storage base")
eq(cfg.storage.last, 7101019, "storage last")
for name, v in pairs(Chaos.storage) do
	if name ~= "wanderingPaths" and type(v) == "number" then
		check(v < 7101010 or v > 7101019, "storage block 7101010-7101019 also used by " .. name)
	end
end
for k, v in pairs(cfg.storage) do
	check(v >= cfg.storage.base and v <= cfg.storage.last, "storage " .. k .. " inside the block")
end
local readme = slurp("README.md") or ""
check(readme:find("| 100 | `wanderingPaths`", 1, true) ~= nil, "README opcode row")
check(readme:find("| 7101010 - 7101019 | Sendas Errantes", 1, true) ~= nil, "README storage row")
check(readme:find("Sendas Errantes (O964)", 1, true) ~= nil, "README section")
local sinks = dofile("data/scripts/chaos/metrics_config.lua").goldSinks
local hasSink = false
for _, s in ipairs(sinks) do
	hasSink = hasSink or s == cfg.sink
end
check(hasSink, "metrics_config.lua goldSinks names " .. cfg.sink)
local logic = slurp("../client/overlay/modules/game_wanderingpaths/wanderingpathslogic.lua")
check(logic ~= nil, "client logic file")
if logic then
	check(logic:find("OPCODE = 100", 1, true) ~= nil, "client opcode 100")
	for _, m in ipairs(cfg.mods) do
		check(logic:find(m.key .. " = ", 1, true) ~= nil, "client names the modifier " .. m.key)
	end
	for _, k in ipairs({"raise", "addmod", "harder", "reroll"}) do
		check(logic:find(k .. " = ", 1, true) ~= nil, "client names the option " .. k)
	end
end
-- a broken config is refused
local broken = {opcode = 1, storage = {base = 1, last = 2}, mods = {{key = "twin"}}, options = {}}
check(#P.validate(broken) > 0, "a broken config is refused")

-- ---------------------------------------------------------------- hunts and the window
local places = {
	places = {
		{id = "low", name = "Low Hunt", level = {300, 340}, arrival = {x = 10, y = 10, z = 7}},
		{id = "a", name = "Ash Hollow", level = {950, 1050}, arrival = {x = 100, y = 100, z = 7}},
		{id = "b", name = "Bone Reach", level = {1100, 1200}, arrival = {x = 300, y = 300, z = 7}}
	},
	base = {{id = "c", name = "Cinder Deep", level = {1600, 1700}, dest = {x = 500, y = 500, z = 8}}}
}
local camp = {zones = {{id = "z1", name = "Ostenvale Wilds", level = {2000, 2100},
	copies = {{start = {600, 600, 7}, box = {590, 590, 650, 650, 6, 8}}}}}}
local hunts = P.hunts(cfg, places, camp)
eq(#hunts, 4, "the low hunt is left out")
eq(hunts[1].id, "a", "sorted by level")
eq(hunts[1].level, 1000, "the middle of the band")
eq(hunts[4].box ~= nil, true, "a campaign zone keeps its box")
-- O977: one area test for the server and the tester helper (P.inArea, P.areaTest), a box that always holds its arrival (X.enter
-- teleports there: an arrival outside its own box would end the path for "left" after leaveSeconds), the camp of a running path
do
	local ar = P.area(cfg, hunts[1])
	check(P.inArea(ar, hunts[1].at), "the area round an arrival holds it")
	check(P.inArea(ar, {x = 160, y = 40, z = 9}) and not P.inArea(ar, {x = 161, y = 100, z = 7})
		and not P.inArea(ar, {x = 100, y = 100, z = 10}), "radius 60 and two floors up and down, no more")
	local t7 = P.areaTest(ar, 7)
	check(t7(160, 100) and not t7(161, 100) and P.areaTest(ar, 10)(100, 100) == false, "areaTest is P.inArea on one floor")
	local zb = P.area(cfg, hunts[4])
	check(P.inArea(zb, hunts[4].at), "a campaign zone's box holds its start")
	local off = P.area(cfg, {at = {x = 700, y = 595, z = 9}, box = {x1 = 590, y1 = 590, x2 = 650, y2 = 650, z1 = 6, z2 = 8}})
	check(P.inArea(off, {x = 700, y = 595, z = 9}) and off.x1 == 590 and off.z1 == 6 and off.x2 == 700 and off.z2 == 9,
		"an arrival outside its zone's box: the box grows to hold it")
	local ss = P.newSession(cfg, {hunt = hunts[1], mods = {}, tier = 1}, 1, {}, 0)
	local c = P.camp(ss)
	check(c and c.x == 100 and c.y == 100 and c.z == 7 and P.inArea(ss.area, c), "the camp of a path is its arrival, in its area")
	eq(P.camp({path = {}}), nil, "no hunt, no camp")
	eq(P.camp(nil), nil, "no session, no camp")
end
local wlo, whi = P.window(cfg, 1000)
eq(wlo, 850, "window low")
eq(whi, 1150, "window high")
local rnd = P.lcg(7)
local seen = {}
for _ = 1, 50 do
	local h = P.pickHunt(cfg, hunts, 1000, 0, rnd)
	seen[h.id] = true
end
check(seen.a and seen.b and not seen.c, "hunts in the window only")
eq(P.pickHunt(cfg, hunts, 1400, 0, rnd).id ~= nil, true, "widened or nearest when none")
-- O971: only hunts whose area holds spawn monsters are offered. The spawn XML's monsters are offsets of their spawn's
-- centre; a monster type the server did not load does not count; a hunt with fewer than minSpawns is left out.
local function spawnXml(groups)
	local out = {'<?xml version="1.0"?>', "<spawns>"}
	for _, g in ipairs(groups) do
		out[#out + 1] = string.format('\t<spawn centerx="%d" centery="%d" centerz="%d" radius="3">', g[1], g[2], g[3])
		for i = 1, g[5] do
			out[#out + 1] = string.format('\t\t<monster name="%s" x="%d" y="%d" z="%d" spawntime="60" />', g[4], i % 3 - 1,
				math.floor(i / 3), g[3])
		end
		out[#out + 1] = "\t</spawn>"
	end
	out[#out + 1] = '\t<spawn centerx="10" centery="10" centerz="7" radius="1"><npc name="Guard" x="0" y="0" z="7" /></spawn>'
	out[#out + 1] = "</spawns>"
	return table.concat(out, "\n")
end
check(cfg.minSpawns and cfg.minSpawns >= 1, "minSpawns set")
-- the arrival of a planned hunt is its protection zone camp: no spawn within sight of it, the spawns 10-40 tiles in
-- (live run 2026-12-11: rimecrown_depths 26, lanternless_catacombs 31 tiles), still inside the area round the arrival
local xml = spawnXml({{126, 100, 7, "Ice Lich", 12}, {100, 135, 8, "Geode Seer", 4}, {300, 300, 7, "Nobody", 30},
	{301, 290, 7, "Rimecairn", 3}, {500, 500, 8, "Wyrm", 9}, {610, 610, 7, "Scaleborn", 11}, {900, 900, 7, "Ice Lich", 50}})
local known = function(name) return name ~= "Nobody" end
local sc = P.spawnCounts(cfg, hunts, xml, known)
eq(sc.a, 16, "Ash Hollow: the spawns 26 and 35 tiles from its arrival count, a floor below too")
eq(sc.b, 3, "Bone Reach: a monster type the server did not load does not count")
eq(sc.c, 9, "Cinder Deep: 9 spawn monsters")
eq(sc.z1, 11, "a campaign zone counts inside its box")
eq(P.spawnCounts(cfg, hunts, xml, nil).b, 33, "without a type check every name counts")
local kept, dropped = P.withSpawns(cfg, hunts, sc)
local keptIds = {}
for _, h in ipairs(kept) do keptIds[#keptIds + 1] = h.id end
eq(table.concat(keptIds, ","), "a,z1", "only hunts with minSpawns spawn monsters in their area are kept")
eq(#dropped, 2, "two hunts left out")
eq(kept[1].spawns, 16, "a kept hunt carries its count")
local none = P.withSpawns(cfg, hunts, nil)
eq(#none, 0, "no spawn file read: no hunt is verified, none is offered")
local rndS = P.lcg(11)
for _ = 1, 40 do
	local h = P.pickHunt(cfg, kept, 1100, 0, rndS)
	check(h.id ~= "b", "an empty hunt is never picked, even in the window")
end
eq(P.build(cfg, kept, 1150, 77, 0, 0).hunt.id ~= "b", true, "the path of level 1150 skips the empty Bone Reach")

eq(P.tierOf(cfg, 400), 1, "tier at 400")
eq(P.tierOf(cfg, 2500), 15, "tier capped")

-- ---------------------------------------------------------------- build, buy, prices
local a1 = P.build(cfg, hunts, 1000, 12345, 0, 0)
local a2 = P.build(cfg, hunts, 1000, 12345, 0, 0)
eq(a1.hunt.id, a2.hunt.id, "deterministic hunt")
eq(#a1.mods, #a2.mods, "deterministic count")
for i, m in ipairs(a1.mods) do
	eq(a2.mods[i].key .. a2.mods[i].value, m.key .. m.value, "deterministic modifier " .. i)
end
check(#a1.mods >= 1 and #a1.mods <= 3, "1-3 modifiers")
local counts = {}
for seed = 1, 400 do
	local p = P.build(cfg, hunts, 1000, seed, 0, 0)
	counts[#p.mods] = (counts[#p.mods] or 0) + 1
	check(P.countOf(cfg, p.mods, "prefix") <= cfg.room.prefix and P.countOf(cfg, p.mods, "suffix") <= cfg.room.suffix
		and P.countOf(cfg, p.mods, "boon") <= cfg.room.boon, "room per side, seed " .. seed)
	local k = {}
	for _, m in ipairs(p.mods) do
		check(not k[m.key], "no modifier twice, seed " .. seed)
		k[m.key] = true
	end
end
check((counts[1] or 0) > (counts[2] or 0) and (counts[2] or 0) > (counts[3] or 0), "1 more often than 2, 2 than 3")
check(P.canBuy(cfg, a1, "raise"), "raise may be bought")
local b1 = P.buy(cfg, hunts, a1, "addmod")
eq(#b1.mods, #a1.mods + 1, "one more modifier")
check(not P.canBuy(cfg, b1, "addmod"), "addmod only once")
local ok, why = P.canBuy(cfg, b1, "addmod")
eq(why, "bought", "the reason")
for _, m in ipairs(b1.mods) do
	if m.key ~= b1.mods[#b1.mods].key then
		check(true, "")
	end
end
do
	local full, missing = 0, 0
	for seed = 1, 400 do
		local offer = P.build(cfg, hunts, 450, seed, 3, 0)
		if #offer.mods == cfg.maxMods and P.countOf(cfg, offer.mods, "boon") == 0 then
			full = full + 1
			if P.canBuy(cfg, offer, "harder") then missing = missing + 1 end
		end
		local rolled = P.build(cfg, hunts, 450, seed, 7, 1)
		if #rolled.mods > cfg.maxMods or P.countOf(cfg, rolled.mods, "boon") ~= 1 then missing = missing + 1 end
	end
	check(full > 0, "exercise full offers without a boon")
	eq(missing, 0, "do not charge for a missing boon or lose it on a reroll")
end
local h1 = P.buy(cfg, hunts, a1, "harder")
local boons = P.countOf(cfg, h1.mods, "boon")
eq(boons, 1, "harder brings a boon (boonChance 100)")
for _, m in ipairs(a1.mods) do
	for _, m2 in ipairs(h1.mods) do
		if m2.key == m.key and not keys[m.key].boon and m.key ~= "waning" then
			check(m2.value >= m.value, "harder raises " .. m.key)
		end
	end
end
local r1 = P.buy(cfg, hunts, a1, "reroll")
eq(r1.rerolls, 1, "a reroll counted")
local diff = false
for seed = 1, 20 do
	local x, y = P.build(cfg, hunts, 1000, seed, 0, 0), P.build(cfg, hunts, 1000, seed, 0, 1)
	diff = diff or (x.mods[1].key ~= y.mods[1].key)
end
check(diff, "a reroll gives another path")
local maxed = {rerolls = cfg.options.reroll.max, bits = 0, mods = {}}
check(not P.canBuy(cfg, maxed, "reroll"), "rerolls capped")
local p400, p2500 = P.price(cfg, HUNT, "raise", 400), P.price(cfg, HUNT, "raise", 2500)
check(p2500 > p400, "prices grow with the level")
eq(p400 % cfg.round, 0, "rounded")
eq(P.price(cfg, HUNT, "raise", 1000), math.floor(1550000 * 7 / 60 / 100 + 0.5) * 100, "raise = 7 minutes of the curve")
check(P.price(cfg, HUNT, "reroll", 1000, 1) > P.price(cfg, HUNT, "reroll", 1000, 0), "a reroll grows")
check(P.price(cfg, HUNT, "raise", 1000) < P.price(cfg, HUNT, "addmod", 1000)
	and P.price(cfg, HUNT, "addmod", 1000) < P.price(cfg, HUNT, "harder", 1000), "raise < addmod < harder")

-- ---------------------------------------------------------------- effects and rewards
local fx = P.effects(cfg, {{key = "vitality", value = 40}, {key = "waning", value = 20}, {key = "swarm", value = 4}}, 5)
check(math.abs(fx.health - 1.4) < 1e-9, "Vitality 40")
eq(P.seconds(cfg, fx), 1440, "Waning 20 cuts 30 minutes to 24")
eq(P.extrasMean(cfg, fx), 1, "Swarm 4 = one more monster a kill on average")
local b = P.bonuses(cfg, {{key = "echo", value = 40}, {key = "vitality", value = 80}, {key = "brutality", value = 80}})
eq(b.quantity, cfg.bonusCap.quantity, "quantity capped (echo inside)")
local n0 = P.extras(cfg, P.effects(cfg, {}, 5), P.lcg(3))
eq(n0, 0, "no extras without the modifiers")
local wf = P.effects(cfg, {{key = "warband", value = 100}}, 5)
local nw, rare = P.extras(cfg, wf, P.lcg(3))
check(nw == cfg.extras.warbandSize and rare, "a warband is rare")
eq(P.boonAt(cfg, "gilded", 0, P.lcg(1)), nil, "no boon without its chance")
local at = P.boonAt(cfg, "gilded", 100, P.lcg(1))
check(at >= cfg.gilded.atKills[1] and at <= cfg.gilded.atKills[2], "the goblin's kill in atKills")
eq(P.eliteChance(cfg, 1), 0, "no elites without Elites")
check(P.cofferGold(cfg, HUNT, 1000) > 0, "coffer gold")
eq(P.modLine(cfg, {key = "waning", value = 20}):find("The path closes 20% sooner", 1, true), 1, "the open hunt's text")

-- ---------------------------------------------------------------- session
local path = P.build(cfg, hunts, 1000, 99, 0, 0)
local s = P.newSession(cfg, path, 1, {2}, 1000)
eq(P.memberCount(s), 2, "leader and member")
eq(P.memberTick(cfg, s, 2, false, 1001), "out", "outside: still in")
eq(P.leaveWarning(cfg, s.members[2].out, 1001), cfg.leaveSeconds, "O978: the warning starts at leaveSeconds")
eq(P.leaveWarning(cfg, s.members[2].out, 1006), cfg.leaveSeconds - 5, "O978: five seconds later")
eq(P.leaveWarning(cfg, s.members[2].out, 1000 + cfg.leaveSeconds), 1, "O978: the last second")
eq(P.leaveWarning(cfg, s.members[2].out, 1001 + cfg.leaveSeconds), nil, "O978: no warning once the time ran out")
eq(P.leaveWarning(cfg, nil, 1001), nil, "O978: no warning inside the area")
eq(P.leaveWarning(cfg, 1001, 990), cfg.leaveSeconds, "O978: a clock step back never shows more than leaveSeconds")
eq(P.leaveWarning({leaveSeconds = 5}, 100, 102), 3, "O978: leaveSeconds read from the config")
eq(cfg.leaveSeconds, 20, "O978: leaveSeconds stays 20 (owner)")
eq(P.memberTick(cfg, s, 2, false, 1001 + cfg.leaveSeconds), "left", "outside too long: out of the path")
eq(P.memberCount(s), 1, "one left")
eq(P.ended(s, 1002), nil, "still running")
eq(P.ended(s, s.endsAt), "time", "the clock")
P.removeMember(s, 1)
eq(P.ended(s, 1002), "empty", "nobody left")
local join = P.joiners(cfg, {x = 0, y = 0, z = 7}, {
	{id = 2, pos = {x = 3, y = 3, z = 7}, level = 900},
	{id = 3, pos = {x = 30, y = 3, z = 7}, level = 900},
	{id = 4, pos = {x = 1, y = 1, z = 7}, level = 100},
	{id = 5, pos = {x = 1, y = 1, z = 7}, level = 900, busy = true}})
eq(#join, 1, "only the near, high enough, free member joins")
local op = P.offerPayload(cfg, HUNT, path, 10 ^ 9, 2)
eq(#op.o, 4, "four options")
check(op.o[1].k == "raise" and op.o[1].ok, "raise offered")
check(op.min > 0 and op.h ~= "", "minutes and hunt")
local poor = P.offerPayload(cfg, HUNT, path, 0, 1)
eq(poor.o[1].why, "gold", "too poor")
local hud = P.hudPayload(cfg, P.newSession(cfg, path, 1, {}, 0), 10)
check(hud.left > 0 and hud.n == 1, "the HUD")
-- the gold row
local e = {seconds = 1800, ratio = 1, extras = 0.2, quantity = 20, gilded = 10, coffer = 0}
local g = P.goldRow({level = 1000, e = e, hunt = function() return 1000000 end, coin = 0.25, goblin = 100000, coffer = 0,
	around = 0, share = 0.5, price = 0})
check(math.abs(g.kills - 1.1 * 1.15) < 1e-9 and math.abs(g.own - 20000) < 1e-6, "P.goldRow")

-- ---------------------------------------------------------------- pt-BR
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
local engine = slurp("data/scripts/chaos/wandering_paths.lua") or ""
local texts = 0
for text in engine:gmatch('msg%(p[a-z]*, "([^"]+)"') do
	texts = texts + 1
	check(pt[text] ~= nil, "pt-BR for " .. text)
end
for text in engine:gmatch('fail%(player, "([^"]+)"') do
	texts = texts + 1
	check(pt[text] ~= nil, "pt-BR for " .. text)
end
for text in engine:gmatch('return "([^"]+%.)"') do
	texts = texts + 1
	check(pt[text] ~= nil, "pt-BR for " .. text)
end
check(texts >= 12, "the engine's texts found: " .. texts)
local npcxml = slurp("data/npc/Pathwarden.xml")
check(npcxml ~= nil, "the Pathwarden's NPC file")
for v in (npcxml or ""):gmatch('value="([^"]+)"') do
	check(pt[v] ~= nil, "pt-BR for the Pathwarden's line " .. v)
end
local npcscript = slurp("data/npc/scripts/wandering_paths_guide.lua") or ""
for v in npcscript:gmatch('t%(cid, "([^"]+)"') do
	check(pt[v] ~= nil, "pt-BR for the guide's line " .. v)
end

-- ---------------------------------------------------------------- wandering_paths.lua on a mocked engine
local sent, msgs, stor = {}, {}, {}
local creatures = {}
local nextId = 1000
local function Pos(x, y, z)
	local p = {x = x, y = y, z = z}
	function p:sendMagicEffect() end
	return p
end
Position = Pos
Tile = function(pos)
	return {getGround = function() return true end, hasFlag = function() return false end}
end
local function newMonster(name, pos, maxh)
	nextId = nextId + 1
	local m = {id = nextId, name = name, pos = {x = pos.x, y = pos.y, z = pos.z}, maxh = maxh or 1000, hp = maxh or 1000,
		events = {}, speed = 0}
	function m:getId() return self.id end
	function m:getName() return self.name end
	function m:isMonster() return true end
	function m:isPlayer() return false end
	function m:isNpc() return self.npc == true end
	function m:getMaster() return nil end
	function m:getHealth() return self.hp end
	function m:getMaxHealth() return self.maxh end
	function m:setMaxHealth(v) self.maxh = v end
	function m:setHealth(v) self.hp = v end
	function m:changeSpeed(v) self.speed = self.speed + v end
	function m:registerEvent(ev) self.events[ev] = true end
	function m:getPosition() return Pos(self.pos.x, self.pos.y, self.pos.z) end
	creatures[m.id] = m
	return m
end
local function newPlayer(id, level, pos)
	local p = {id = id, level = level, gold = 10 ^ 9, pos = {x = pos.x, y = pos.y, z = pos.z}, events = {}}
	function p:getId() return self.id end
	function p:getLevel() return self.level end
	function p:isPlayer() return true end
	function p:isMonster() return false end
	function p:isNpc() return false end
	function p:getMaster() return nil end
	function p:getStorageValue(k) return stor[self.id .. ":" .. k] or -1 end
	function p:setStorageValue(k, v) stor[self.id .. ":" .. k] = v end
	function p:sendTextMessage(_, text) msgs[#msgs + 1] = text end
	function p:getPosition() return Pos(self.pos.x, self.pos.y, self.pos.z) end
	function p:teleportTo(to) self.pos = {x = to.x, y = to.y, z = to.z} end
	function p:registerEvent(ev) self.events[ev] = true end
	function p:getParty() return self.party end
	function p:getMoney() return self.gold end
	function p:getCondition() return nil end
	function p:getMaxHealth() return 10000 end
	return p
end
local leader = newPlayer(5000, 1000, {x = 31648, y = 32233, z = 7})
local friend = newPlayer(5001, 980, {x = 31649, y = 32233, z = 7})
local party = {getLeader = function() return leader end, getMembers = function() return {friend} end}
leader.party, friend.party = party, party
local guide = newMonster("Pathwarden", {x = 31647, y = 32233, z = 7}, 100)
guide.npc = true
function guide:isMonster() return false end
local players = {[5000] = leader, [5001] = friend}
local events, timers = {}, {}
local function event(name)
	local ev = {name = name}
	function ev:type() end
	function ev:register() events[name] = self end
	function ev:interval() end
	return ev
end
CreatureEvent, GlobalEvent = event, event
local cbs = {}
EventCallback = setmetatable({}, {__newindex = function(t, k, v) rawset(t, k, v) end})
function EventCallback:register() cbs[#cbs + 1] = rawget(EventCallback, "onGainExperience") end
addEvent = function(fn, _, ...) fn(...) end
local pacedCalls = {}
ChaosPace = {apply = function(m, include)
	pacedCalls[#pacedCalls + 1] = {id = m:getId(), include = include, tagged = m.events.ChaosWanderingPathsDeath == true}
	return true
end}
Game = {
	getSpectators = function(pos, _, onlyPlayers, rx)
		local out = {}
		for _, pl in pairs(players) do
			if pl.pos.z == pos.z and math.abs(pl.pos.x - pos.x) <= rx and math.abs(pl.pos.y - pos.y) <= rx then
				out[#out + 1] = pl
			end
		end
		if onlyPlayers then
			return out
		end
		for _, c in pairs(creatures) do
			if c.pos.z == pos.z and math.abs(c.pos.x - pos.x) <= rx and math.abs(c.pos.y - pos.y) <= rx then
				out[#out + 1] = c
			end
		end
		return out
	end,
	createMonster = function(name, pos) return newMonster(name, pos, 1000) end,
	createItem = function() return nil end
}
Monster = function(id) local c = creatures[id]; return c and not c.npc and c or nil end
Player = function(id) return players[id] end
ItemType = function(id) return {getId = function() return id end} end
Chaos.t = function(_, text, ...) if select("#", ...) > 0 then return string.format(text, ...) end return text end
Chaos.send = function(pl, op, action, data) sent[#sent + 1] = {to = pl.id, op = op, action = action, data = data} end
Chaos.decode = function(buf) return buf end
local paid = {}
Chaos.pay = function(pl, amount, _, sink)
	if pl.gold < amount then return false end
	pl.gold = pl.gold - amount
	paid[#paid + 1] = {amount = amount, sink = sink}
	return true
end
ChaosPay = {total = function(pl) return pl.gold end}
ChaosTierOf = function() return "normal" end
ChaosPlayerDefence = {hooks = {capDelta = function() return 0 end}}
local realDofile = dofile
dofile = function(path)
	if path == "data/lib/chaos_hunt_places.lua" then
		return places
	end
	return realDofile(path)
end
realDofile("data/scripts/chaos/wandering_paths.lua")
local X = ChaosWanderingPaths
X.campaignRead, X.campaignData = true, nil
check(events.ChaosWanderingPathsExtended ~= nil and events.ChaosWanderingPathsThink ~= nil, "events registered")
check(type(cbs[1]) == "function", "the experience callback")
local function last(action, to)
	for i = #sent, 1, -1 do
		if sent[i].action == action and (not to or sent[i].to == to) then
			return sent[i]
		end
	end
end
local ext = events.ChaosWanderingPathsExtended
-- the hook of the player defence layer
events.ChaosWanderingPathsStartup.onStartup()
check(ChaosPlayerDefence.hooks._wanderingPaths, "Frayed Wards hooks capDelta")
-- the shipped switch is off (owner 2026-12-11 "teste elas primeiro"): the guide refuses everything; the live tester run turns it on in
-- its server copy only (tools/ci/live_switches.py `wanderingpaths`)
eq(ChaosWanderingPathsConfig.enabled, false, "Wandering Paths ship off")
sent = {}
ext.onExtendedOpcode(leader, 100, {action = "offer", data = {}})
check(last("error", 5000) ~= nil and last("error", 5000).data.msg == "The paths are closed for now." and last("offer", 5000) == nil,
	"switch off: the offer is refused as closed")
ext.onExtendedOpcode(leader, 100, {action = "enter", data = {}})
check(next(X.sessions) == nil, "switch off: no path opens")
ChaosWanderingPathsConfig.enabled = true
-- O971: the hunts checked against the spawn file at startup; the console names the ones left out
local spawnPath = os.tmpname()
local sf = io.open(spawnPath, "wb")
sf:write(spawnXml({{126, 100, 7, "Ice Lich", 12}, {320, 300, 7, "Ice Lich", 14}, {300, 300, 7, "Nobody", 30},
	{500, 500, 8, "Wyrm", 9}}))
sf:close()
MonsterType = function(name) if name ~= "Nobody" then return {} end end
ChaosWanderingPathsConfig.spawnFile = "/nonexistent/chaos-spawn.xml"
X.huntList = nil
local printed = {}
local realPrint = print
print = function(s) printed[#printed + 1] = tostring(s) end
events.ChaosWanderingPathsStartup.onStartup()
print = realPrint
eq(#X.huntList, 0, "no spawn file: no hunt offered")
check(table.concat(printed, "\n"):find("no spawn file", 1, true) ~= nil, "no spawn file: said at startup")
ChaosWanderingPathsConfig.spawnFile = spawnPath
X.huntList, printed = nil, {}
print = function(s) printed[#printed + 1] = tostring(s) end
events.ChaosWanderingPathsStartup.onStartup()
print = realPrint
os.remove(spawnPath)
eq(#X.huntList, 2, "two hunts hold spawn monsters")
check(table.concat(printed, "\n"):find("2 of 3 hunts hold monsters", 1, true) ~= nil, "the startup line: " .. table.concat(printed, " | "))
check(table.concat(printed, "\n"):find("left out: Cinder Deep (level 1650, 9 spawn monster(s)", 1, true) ~= nil,
	"the hunt left out is named")
-- far from the guide: refused
leader.pos = {x = 100, y = 100, z = 7}
ext.onExtendedOpcode(leader, 100, {action = "offer", data = {}})
check(last("error", 5000) ~= nil, "away from the guide: refused")
leader.pos = {x = 31648, y = 32233, z = 7}
-- a party member who is not the leader: refused
sent = {}
ext.onExtendedOpcode(friend, 100, {action = "offer", data = {}})
check(last("error", 5001) ~= nil and last("offer", 5001) == nil, "only the leader rolls")
sent = {}
ext.onExtendedOpcode(leader, 100, {action = "offer", data = {}})
local offer = last("offer", 5000)
check(offer ~= nil and offer.op == 100, "the offer on opcode 100")
eq(offer and offer.data.n, 2, "the party member would join")
local again = nil
ext.onExtendedOpcode(leader, 100, {action = "offer", data = {}})
again = last("offer", 5000)
eq(again.data.h, offer.data.h, "the same offer twice")
do
	local original = ChaosCampaign
	local before = leader.gold
	local chosen = X.offer(leader).hunt
	ChaosCampaign = {sealedAt = function(player, at) return player == friend or at.x == chosen.at.x end}
	local accessible = X.offer(leader).hunt
	check(accessible and accessible.id ~= chosen.id, "filter sealed arrivals before the roll")
	sent = {}
	ext.onExtendedOpcode(leader, 100, {action = "offer", data = {}})
	eq(last("offer", 5000).data.n, 1, "a member without access stays outside the path")
	ChaosCampaign.sealedAt = function() return true end
	ext.onExtendedOpcode(leader, 100, {action = "buy", data = {k = "raise"}})
	eq(leader.gold, before, "no eligible destination means no payment")
	ChaosCampaign = original
end
local before = leader.gold
ext.onExtendedOpcode(leader, 100, {action = "buy", data = {k = "addmod"}})
local bought = last("offer", 5000)
eq(#bought.data.m, #offer.data.m + 1, "one more modifier bought")
eq(leader.gold, before - P.price(cfg, HUNT, "addmod", 1000), "the price paid")
eq(paid[#paid].sink, "wandering_paths", "the gold sink")
ext.onExtendedOpcode(leader, 100, {action = "buy", data = {k = "addmod"}})
check(last("error", 5000) ~= nil, "not twice")
-- enter
local arrivals = {}
ChaosCampaign = {arrived = function(pl) arrivals[pl.id] = pl.pos.x end}
ext.onExtendedOpcode(leader, 100, {action = "enter", data = {}})
ChaosCampaign = nil
check(arrivals[5000] == leader.pos.x and arrivals[5001] == friend.pos.x, "O1134: the campaign hears of each arrival at the hunt")
local sid = X.memberOf[5000]
check(sid ~= nil and X.memberOf[5001] == sid, "leader and member walk the path")
local sess = X.sessions[sid]
eq(leader.pos.x, sess.path.hunt.at.x, "the leader at the hunt")
eq(friend.pos.x, sess.path.hunt.at.x, "the member at the hunt")
check(last("hud", 5001) ~= nil, "the member's HUD")
check(stor["5000:" .. cfg.storage.active] > 0, "the active storage")
-- force known modifiers for the glue checks
sess.fx = P.effects(cfg, {{key = "vitality", value = 50}, {key = "brutality", value = 50}, {key = "swarm", value = 4},
	{key = "frayed", value = 10}}, 5)
sess.bonus = {quantity = 20, rarity = 30, experience = 40}
local hp0 = sess.path.hunt.at
local mob = newMonster("Ash Ghoul", {x = hp0.x + 2, y = hp0.y, z = hp0.z}, 1000)
X.tick()
check(X.mon[mob.id] ~= nil, "a monster near a member is the path's")
eq(mob.maxh, 1500, "Vitality on its health")
local pd = X.playerHit(leader, mob, -100, COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE)
check(pd <= -150, "Brutality on its hit: " .. tostring(pd))
-- one hit is scaled, and rolls its critical hit and Festering Wounds, once: whatever part of it a mana shield takes
do
	dofile("data/scripts/chaos/manashield.lua")
	local engineHit = dofile("tests/lib/engine_hit.lua")
	local list = {events.ChaosManaShieldMana, events.ChaosWanderingPathsPlayerHit, events.ChaosWanderingPathsPlayerMana}
	local fx0, wounds, condition = sess.fx, 0, Condition
	sess.fx = P.effects(cfg, {{key = "brutality", value = 50}}, 5)
	sess.fx.fester = 100
	Condition = function() return {setParameter = function() end, addDamage = function() end} end
	CONDITION_POISON = CONDITION_POISON or 1
	leader.addCondition = function() wounds = wounds + 1 end
	local plain = engineHit(list, leader, mob, 1000)
	check(plain >= 1500 and wounds == 1, "no shield: Brutality and one Festering Wounds (" .. plain .. ", " .. wounds .. ")")
	for _, mana in ipairs({0, 1, 700, plain - 1, plain, 9000}) do
		wounds = 0
		local total, fromMana = engineHit(list, leader, mob, 1000, mana)
		eq(total, plain, "mana " .. mana .. ": the same hit, mana and health together")
		eq(fromMana, math.min(mana, plain), "mana " .. mana .. ": the mana part")
		eq(wounds, 1, "mana " .. mana .. ": Festering Wounds once")
	end
	sess.fx, Condition, leader.addCondition = fx0, condition, nil
end
-- the path's hit cap (live tester run 2026-12-11: one hit of a path's Elite Ice Dragon took 127 % of a level 1000 Mystic)
eq(ChaosHitCap.sources.paths ~= nil, true, "the paths are a source of ChaosHitCap")
eq(ChaosHitCap.shareOf(mob, leader), cfg.hitCap.share, "a path's monster on its member: capped at hitCap.share")
X.mon[mob.id].elite = true
eq(X.capShare(mob, leader), cfg.hitCap.share, "an elite of the path is capped too")
X.mon[mob.id].elite = nil
local stray = newMonster("Stray Rat", {x = hp0.x + 30, y = hp0.y + 30, z = hp0.z}, 100)
eq(X.capShare(stray, leader), nil, "a monster the path never tagged: not this source")
eq(X.capShare(mob, newPlayer(6001, 1000, {x = 1, y = 1, z = 7})), nil, "a character on no path: not this source")
local cub = newMonster("Ash Cub", {x = hp0.x + 1, y = hp0.y, z = hp0.z}, 100)
function cub:getMaster() return mob end
eq(X.capShare(cub, leader), cfg.hitCap.share, "the summon of a path's monster: capped as its master")
creatures[stray.id], creatures[cub.id] = nil, nil
eq(P.capShare(cfg, {sid = 3}, 4), nil, "core: another path's monster")
eq(P.capShare({hitCap = {enabled = false, share = 0.6}}, {sid = 3}, 3), nil, "core: cap off")
eq(P.capShare(cfg, {sid = 3}, 3), 0.60, "core: the share")
local h0 = ChaosHitCapCore.cut(X.capShare(mob, leader), -10311, 0, 8092, 0)
eq(h0, -math.floor(0.60 * 8092), "the 10,311 hit on 8,092 health is cut to 60 %")
eq(ChaosPlayerDefence.hooks.capDelta(leader), -10, "Frayed Wards lowers the caps")
eq(X.lootMult({player = leader, monster = mob}), 1.2, "quantity in the loot rate")
eq(X.rarityFind(mob, leader), 30, "rarity find")
eq(cbs[1](leader, mob, 1000, 1000), 1400, "experience")
local outsider = newPlayer(6000, 1000, {x = 1, y = 1, z = 7})
eq(X.lootMult({player = outsider, monster = mob}), 1, "no bonus outside a path")
-- a kill: Swarm 4 calls one more
local alive = 0
for _ in pairs(creatures) do alive = alive + 1 end
X.onDeath(mob)
creatures[mob.id] = nil
eq(sess.kills, 1, "the kill counted")
local after = 0
for _ in pairs(creatures) do after = after + 1 end
eq(after, alive, "one more came (the slain one gone)")
eq(sess.extrasAlive, 1, "the extra counted")
-- O1134: the extra gets the pace of the hunt's own monsters (loot, experience, health), as the model counts it, before the
-- path's own health goes on top; without it a called monster paid about 30 kills of the hunt
eq(#pacedCalls, 1, "the called monster is handed to the pace layer")
check(pacedCalls[1] and pacedCalls[1].include == true, "as a map spawn")
check(pacedCalls[1] and X.mon[pacedCalls[1].id] and X.mon[pacedCalls[1].id].extra, "it is the extra")
eq(pacedCalls[1] and pacedCalls[1].tagged, false, "before the path tags it")
-- a member leaves by a Town Portal: out of the area for leaveSeconds
friend.pos = {x = 31648, y = 32233, z = 7}
local realTime = os.time
local clock = realTime()
os.time = function() return clock end
sent = {}
X.tick()
eq(X.memberOf[5001], sid, "out a moment: still on the path")
local function countSent(action, to)
	local c = 0
	for _, m in ipairs(sent) do
		if m.action == action and m.to == to then c = c + 1 end
	end
	return c
end
-- O978: the countdown on screen, once a second at most
eq(last("warn", 5001) and last("warn", 5001).data.s, cfg.leaveSeconds, "O978: the warning with the seconds left")
eq(last("warn", 5001).data.msg, "You are leaving the path: 20 s to return", "O978: the warning text")
X.tick()
eq(countSent("warn", 5001), 1, "O978: no second warning in the same second")
clock = clock + 3
X.tick()
eq(last("warn", 5001).data.s, cfg.leaveSeconds - 3, "O978: the warning counts down")
eq(countSent("warn", 5001), 2, "O978: one more warning")
check(last("warn", 5000) == nil, "O978: no warning for the member inside")
-- back in the area: the warning clears; out again: the countdown starts over
local outPos = friend.pos
friend.pos = {x = leader.pos.x, y = leader.pos.y, z = leader.pos.z}
X.tick()
check(last("warn", 5001).data.s == nil, "O978: back inside clears the warning")
eq(countSent("warn", 5001), 3, "O978: one clear")
X.tick()
eq(countSent("warn", 5001), 3, "O978: no clear again")
friend.pos = outPos
clock = clock + 1
X.tick()
eq(last("warn", 5001).data.s, cfg.leaveSeconds, "O978: out again: the full time again")
clock = clock + cfg.leaveSeconds + 1
X.tick()
eq(X.memberOf[5001], nil, "out too long: left")
eq(last("end", 5001).data.why, "left", "told why")
-- a death ends the path for the leader and the path itself
events.ChaosWanderingPathsPlayerDeath.onDeath(leader)
eq(X.memberOf[5000], nil, "a death ends it")
eq(X.sessions[sid], nil, "an empty path closes")
eq(stor["5000:" .. cfg.storage.active], 0, "storage cleared")
local extraId
for id, st in pairs(X.mon) do
	if st.sid == sid then extraId = id end
end
eq(extraId, nil, "the path's monsters released")
-- a second path runs out of time
os.time = realTime
leader.pos = {x = 31648, y = 32233, z = 7}
ext.onExtendedOpcode(leader, 100, {action = "offer", data = {}})
leader.party, friend.party = nil, nil
ext.onExtendedOpcode(leader, 100, {action = "enter", data = {}})
local sid2 = X.memberOf[5000]
check(sid2 ~= nil and sid2 ~= sid, "a new path")
clock = os.time() + 3600
os.time = function() return clock end
X.tick()
eq(X.memberOf[5000], nil, "the clock ends it")
eq(last("end", 5000).data.why, "time", "told why")
os.time = realTime

-- O979 (live run 6): the hit budget, the harder caps and the hit stacks of the model
do
	local tiers = slurp("data/scripts/chaos/monster_tiers.lua") or ""
	local function tierNum(rank, field)
		return tonumber(tiers:match("\n%s*" .. rank .. "%s*=%s*{[^\n]-" .. field .. "%s*=%s*([%d%.]+)"))
	end
	local e = cfg.elites
	eq(e.rankDamage.magic, tierNum("magic", "damage"), "elites.rankDamage.magic is monster_tiers.lua's")
	eq(e.rankDamage.rare, tierNum("rare", "damage"), "elites.rankDamage.rare is monster_tiers.lua's")
	local sm, sr, sl = tiers:match("spawnChance%s*=%s*{%s*magic%s*=%s*(%d+),%s*rare%s*=%s*(%d+),%s*legendary%s*=%s*(%d+)")
	sm, sr, sl = tonumber(sm), tonumber(sr), tonumber(sl)
	check(sm and math.abs(e.natural - (sm + sr + sl) / 10000) < 1e-9, "elites.natural is the spawn chances of monster_tiers.lua")
	local nd = (sm * tierNum("magic", "damage") + sr * tierNum("rare", "damage") + sl * tierNum("legendary", "damage")) / (sm + sr + sl)
	check(math.abs(e.naturalDamage - nd) < 0.01, "elites.naturalDamage is their mean damage: " .. nd)
	-- the harder value: x2, at most 2 x the top of the range, the capTop keys at the top
	local function def(key) return R.modDef(cfg, key) end
	local blight, brut = def("blight"), def("brutality")
	eq(P.harderValue(cfg, blight, "blight", blight.range[2]), blight.range[2], "harder Blighted Mending stays at the top of its range")
	check(P.harderValue(cfg, brut, "brutality", brut.range[1]) == math.min(math.floor(brut.range[2] * 2), brut.range[1] * 2),
		"harder Brutality: x2 inside 2 x its top")
	check(P.harderValue(cfg, def("waning"), "waning", 7) == 7, "a skipped key keeps its value")
	-- no stack presses more than the budget; one press at it
	local worst = 0
	for _, tier in ipairs({1, 5, 10, 15}) do
		for _, harder in ipairs({false, true}) do
			for _, r in ipairs(P.hitStacks(cfg, tier, harder)) do
				worst = math.max(worst, r.pressure)
				check(r.pressure <= cfg.hitBudget.pressure + 1e-6, "tier " .. tier .. " stack " .. table.concat(r.mods, ", ")
					.. " presses " .. r.pressure)
				check(r.budget <= 1 + 1e-9 and r.budget > 0, "the budget only cuts")
				check(r.heal >= 0.3 - 1e-9, "a harder Blight keeps healing: " .. r.heal)
			end
		end
	end
	check(math.abs(worst - cfg.hitBudget.pressure) < 1e-6, "the worst stack is held at the budget: " .. worst)
	local plain = P.hitFactors(cfg, {}, 10)
	eq(plain.pressure, 1, "no modifier: the plain hunt")
	eq(plain.budget, 1, "no modifier: no cut")
	local fx = P.effects(cfg, {{key = "brutality", value = 120}, {key = "dread", value = 500}}, 15)
	check(fx.budget and fx.budget < 1, "Brutality 120 and Dread 500: the damage cut")
	check(math.abs(P.pressure(cfg, fx) - cfg.hitBudget.pressure) < 1e-6, "cut to the budget")
end

print(string.format("wandering_paths_test: %d checks, %d failures", count, failures))
os.exit(failures == 0 and 0 or 1)
