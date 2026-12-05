-- Run from the server/ folder: luajit tests/altar_test.lua (or lua5.3; CI runs both)
-- Altar of Embers (O874, altar_core.lua, altar_config.lua, altar.lua): the config, the opcode and storages of
-- chaos_constants.lua, the season gate (season_config.lua `mechanic = "altar"`, enabled = false), the 13-week cadence, the
-- spawn roll, the draw of two deals, gold and coins, the pack (pick, health, deaths, time), the orb roll, no chase drop,
-- the gold faucet row, the client name keys; then altar.lua on a mocked engine: a kill lights the ember, the touch sends
-- the offer, the pick empowers the monsters near it and the last of them pays.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/altar_config.lua")
dofile("data/scripts/chaos/altar_core.lua")
local A = ChaosAltarCore
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting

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

-- a fixed sequence of rolls, then a fallback
local function seq(list, fallback)
	local i = 0
	return function(a, b)
		i = i + 1
		local v = list[i]
		if v == nil then
			return fallback and fallback(a, b) or a
		end
		return v
	end
end
-- a small deterministic generator (the same in both interpreters)
local function lcg(seed)
	local s = seed
	return function(a, b)
		s = (s * 16807) % 2147483647
		return a + s % (b - a + 1)
	end
end

-- ---------------------------------------------------------------- config and constants
local problems = A.validate(cfg)
eq(#problems, 0, "config problems (" .. table.concat(problems, "; ") .. ")")
eq(cfg.enabled, false, "ships off (live unaffected until the owner turns it on)")
eq(cfg.mechanic, "altar", "mechanic key")
eq(ChaosOpcodes.altar, 161, "opcode in chaos_constants.lua")
eq(cfg.opcode, ChaosOpcodes.altar, "config opcode")
for name, op in pairs(ChaosOpcodes) do
	if name ~= "altar" then
		check(op ~= 161, "opcode 161 also used by " .. name)
	end
end
-- the reference server's opcodes and the base client's ExtendedIds (server/README.md "Opcode collision check")
for _, op in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246}) do
	check(op ~= 161, "161 is a reserved opcode " .. op)
end
eq(Chaos.storage.altar, cfg.storage.base, "storage block")
eq(cfg.storage.base, 7103220, "storage base")
eq(cfg.storage.last, 7103229, "storage last")
for name, v in pairs(Chaos.storage) do
	if name ~= "altar" and type(v) == "number" then
		check(v < 7103220 or v > 7103229, "storage block 7103220-7103229 also used by " .. name)
	end
end
-- the README's storage table names the block
local readme = io.open("README.md"):read("*a")
check(readme:find("| 7103220 - 7103229 | Altar of Embers", 1, true) ~= nil, "README storage row")
check(readme:find("Altar of Embers (O874)", 1, true) ~= nil, "README section")

-- ---------------------------------------------------------------- the season gate and the cadence
local seasonCfg = dofile("data/scripts/chaos/season_config.lua")
local s1 = seasonCfg.seasons[1]
eq(s1.mechanic, "altar", "Season 1 names the altar")
eq(s1.lengthDays, cfg.seasonWeeks * 7, "13-week cadence = lengthDays")
eq(A.activeFor(cfg, s1, s1.id), false, "off while enabled = false")
local on = {}
for k, v in pairs(cfg) do on[k] = v end
on.enabled = true
eq(A.activeFor(on, s1, s1.id), true, "on: a season character of the running season")
eq(A.activeFor(on, s1, 0), false, "on: a standard character")
eq(A.activeFor(on, s1, s1.id + 1), false, "on: a character of another season")
eq(A.activeFor(on, nil, s1.id), false, "on: no season running")
eq(A.activeFor(on, {id = 1, mechanic = "other"}, 1), false, "on: a season with another mechanic")
eq(A.activeFor(on, {id = 1}, 1), false, "on: a season without a mechanic")

-- ---------------------------------------------------------------- the spawn roll
local base = {level = 100, monsterHealth = 500, now = 100000, last = -1}
local function with(t)
	local k = {}
	for a, b in pairs(base) do k[a] = b end
	for a, b in pairs(t) do k[a] = b end
	return k
end
eq(A.rollSpawn(cfg, base, seq({1})), true, "a hit lights it")
eq(A.rollSpawn(cfg, base, seq({2})), false, "a miss")
eq(A.rollSpawn(cfg, with({summon = true}), seq({1})), false, "not for a summon")
eq(A.rollSpawn(cfg, with({boss = true}), seq({1})), false, "not for a boss")
eq(A.rollSpawn(cfg, with({instance = true}), seq({1})), false, "not in an instance")
eq(A.rollSpawn(cfg, with({level = 10}), seq({1})), false, "under the level")
eq(A.rollSpawn(cfg, with({monsterHealth = 10}), seq({1})), false, "not for a critter")
eq(A.rollSpawn(cfg, with({last = 100000 - 60}), seq({1})), false, "cooldown")
eq(A.rollSpawn(cfg, with({last = 100000 - cfg.spawn.cooldownSeconds}), seq({1})), true, "cooldown over")
local hits = 0
local r = lcg(7)
for _ = 1, 200000 do
	if A.rollSpawn(cfg, base, r) then hits = hits + 1 end
end
check(math.abs(hits / 200000 - 1 / cfg.spawn.oneIn) < 0.0006, "spawn share about 1 in oneIn (" .. hits .. ")")

-- ---------------------------------------------------------------- the draw
local seen = {}
r = lcg(11)
for _ = 1, 20000 do
	local d = A.draw(cfg, r)
	eq(#d, cfg.offer.count, "two deals")
	check(d[1].key ~= d[2].key, "never the same deal twice")
	for _, c in ipairs(d) do seen[c.key] = (seen[c.key] or 0) + 1 end
end
for _, c in ipairs(cfg.choices) do
	check((seen[c.key] or 0) > 0, "deal drawn at times: " .. c.key)
end
check(seen.tithe > seen.smolder, "weights: tithe more often than smolder")
local d1, d2 = A.draw(cfg, lcg(3)), A.draw(cfg, lcg(3))
eq(d1[1].key .. d1[2].key, d2[1].key .. d2[2].key, "the same rolls draw the same deals")

-- ---------------------------------------------------------------- gold and coins
local tithe, hoard = A.choiceByKey(cfg, "tithe"), A.choiceByKey(cfg, "hoard")
eq(A.gold(tithe, 100, HUNT), math.floor(164000 * tithe.reward.minutes / 60), "tithe gold at 100")
eq(A.gold(hoard, 300, HUNT), math.floor(619000 * hoard.reward.minutes / 60), "hoard gold at 300")
eq(A.gold(A.choiceByKey(cfg, "kindle"), 300, HUNT), 0, "a rare deal pays no gold")
eq(A.curve(HUNT, 1), HUNT[1][2], "curve flat below")
eq(A.curve(HUNT, 9999), HUNT[#HUNT][2], "curve flat above")
local function coinSum(list)
	local s = 0
	for _, c in ipairs(list) do
		local w = c.id == 2160 and 10000 or (c.id == 2152 and 100 or 1)
		check(c.count >= 1 and c.count <= 100, "stack of 1-100")
		s = s + w * c.count
	end
	return s
end
for _, g in ipairs({0, 1, 99, 100, 12345, 1999999, 3500000}) do
	eq(coinSum(A.coins(g)), g, "coins sum to " .. g)
end

-- ---------------------------------------------------------------- the offer and the pick
local offer = A.offerPayload(cfg, {tithe, A.choiceByKey(cfg, "orbfire")}, 300, HUNT)
eq(#offer.c, 2, "payload two deals")
eq(offer.s, cfg.offer.seconds, "payload seconds")
eq(offer.c[1].k, "tithe", "payload key")
eq(offer.c[1].kind, "gold", "payload kind")
eq(offer.c[1].n, A.gold(tithe, 300, HUNT), "payload gold")
eq(offer.c[2].ch, 250, "payload orb chance")
eq(offer.c[2].m, 10, "payload orb minutes")
local pending = {keys = {"tithe", "orbfire"}, expires = 200}
eq(A.pickValid(pending, "tithe", 150), true, "pick an offered deal")
eq(select(2, A.pickValid(pending, "hoard", 150)), "unknown", "a deal not offered")
eq(select(2, A.pickValid(pending, "tithe", 201)), "expired", "too late")
eq(select(2, A.pickValid(nil, "tithe", 150)), "none", "no offer")

-- ---------------------------------------------------------------- the pack
eq(A.pickPack(cfg, {{id = 1, dist = 1}}), nil, "one monster: cold")
eq(A.pickPack(cfg, {{id = 1, dist = 1}, {id = 2, dist = 9}}), nil, "the second too far: cold")
local cands = {}
for i = 1, 12 do cands[#cands + 1] = {id = 100 + i, dist = (i % 5) + 1} end
local ids = A.pickPack(cfg, cands)
eq(#ids, cfg.offer.packMax, "at most packMax")
local nm, nh = A.empowered(1000, 500, 30)
eq(nm, 1300, "max +30%")
eq(nh, 650, "the same share of health")
nm, nh = A.empowered(1000, 1000, 60)
eq(nm .. "/" .. nh, "1600/1600", "full health stays full")
local pack = A.newPack(cfg, 77, tithe, {1, 2, 3}, 1000, 300)
eq(pack.count, 3, "pack of three")
eq(A.packDeath(pack, 9, 1001), nil, "not of the pack")
eq(A.packDeath(pack, 1, 1001), "wait", "first dies")
eq(A.packDeath(pack, 1, 1001), nil, "the same monster twice")
eq(A.packDeath(pack, 2, 1002), "wait", "second dies")
eq(A.packDeath(pack, 3, 1003), "pay", "the last pays")
pack = A.newPack(cfg, 77, tithe, {1, 2}, 1000, 300)
A.packDeath(pack, 1, 1001)
eq(A.packDeath(pack, 2, 1000 + cfg.offer.packSeconds + 1), "lost", "too late: lost")

-- ---------------------------------------------------------------- the orb roll
eq(A.orbRoll(2000, 250, 1000, seq({250})), true, "orb hit")
eq(A.orbRoll(2000, 250, 1000, seq({251})), false, "orb miss")
eq(A.orbRoll(2000, 250, 2001, seq({1})), false, "the deal ran out")
eq(A.orbRoll(-1, -1, 1000, seq({1})), false, "no deal (storages unset)")
for _, k in ipairs(cfg.orbKeys) do
	check(({transmutation = true, alchemy = true, chaos = true})[k], "cheap orb only: " .. k)
end

-- ---------------------------------------------------------------- the kindle deal: rarity and item level
dofile("data/lib/chaos_rarity.lua")
dofile("data/lib/chaos_item_mods.lua")
local RA, IM = ChaosRarity, ChaosItemMods
local rareRow
for _, row in ipairs(RA.list) do
	if row.name == "Rare" then rareRow = row end
end
check(rareRow ~= nil, "chaos_rarity.lua has a rarity named Rare")
eq(cfg.rarity, nil, "no literal rarity id in the config")
eq(A.rarityId(cfg, RA), rareRow and rareRow.id, "the kindle item is the rarity named Rare")
eq(RA.byId[A.rarityId(cfg, RA)].key, "rare", "its key is rare")
check(A.rarityId(cfg, RA) ~= 3, "not stored id 3 (Magic)")
eq(A.rarityId(cfg, nil), nil, "no rarity table: no id")
-- the item level: a normal drop of a level 750 monster of the normal tier (loot.lua L.dropLevel: sourceLevel of the
-- monster's level and its own tier) is 101; the item's rarity is no monster tier (+4 would make it 105)
eq(IM.sourceLevel(A.itemLevelSource(750, "normal")), IM.sourceLevel({monsterLevel = 750, tier = "normal"}),
	"item level source = a normal drop's")
eq(IM.sourceLevel(A.itemLevelSource(750, "normal")), 101, "level 750, normal tier: item level 101")
eq(IM.sourceLevel(A.itemLevelSource(750, "magic")), IM.sourceLevel({monsterLevel = 750, tier = "magic"}),
	"a magic tier monster keeps its own tier bonus")
eq(IM.sourceLevel(A.itemLevelSource(750)), 101, "no tier: normal")
bad = {}
for k, v in pairs(cfg) do bad[k] = v end
bad.rarity = 4
check(#A.validate(bad) > 0, "validate refuses a literal rarity id")

-- ---------------------------------------------------------------- no chase drop (chase pity unmoved)
for _, c in ipairs(cfg.choices) do
	for _, k in ipairs(cfg.chaseKinds) do
		check(c.reward.kind ~= k, "deal " .. c.key .. " is no chase drop")
	end
end
local bad = {}
for k, v in pairs(cfg) do bad[k] = v end
bad.choices = {tithe, hoard, {key = "x", weight = 1, hp = 10, reward = {kind = "unique"}}}
check(#A.validate(bad) > 0, "validate refuses a unique reward")
bad.choices = cfg.choices
bad.chaseFree = false
check(#A.validate(bad) > 0, "validate wants chaseFree")
bad.chaseFree = true
bad.seasonWeeks = 12
check(#A.validate(bad) > 0, "validate holds the 13 weeks")

-- ---------------------------------------------------------------- the gold faucet (tools/gold_faucets_model.lua)
ChaosGoldFaucetsLib = true
local GF = dofile("tools/gold_faucets_model.lua")
local BC = dofile("data/scripts/chaos/gold_faucets_balance_config.lua")
local altarRows = 0
for _, row in ipairs(GF.build()) do
	if row.name:find("Altar of Embers", 1, true) then
		altarRows = altarRows + 1
		check(row.ratio <= BC.limit + 1e-9, "altar gold at level " .. row.level .. " within the limit (" .. row.ratio .. ")")
	end
end
check(altarRows >= 5, "the altar is a faucet of the model (" .. altarRows .. " rows)")
check(A.altarsPerHour(cfg, 100000) <= 3600 / cfg.spawn.cooldownSeconds + 1e-9, "the cooldown holds the altars an hour")

-- ---------------------------------------------------------------- the client's name keys (game_altar altarlogic.lua)
local f = io.open("../client/overlay/modules/game_altar/altarlogic.lua")
check(f ~= nil, "client logic file")
if f then
	local text = f:read("*a")
	f:close()
	for _, c in ipairs(cfg.choices) do
		check(text:find(c.key .. " = ", 1, true) ~= nil, "client names the deal " .. c.key)
	end
	check(text:find("OPCODE = 161", 1, true) ~= nil, "client opcode 161")
end

-- ---------------------------------------------------------------- altar.lua on a mocked engine
local sent, msgs, stor, effects = {}, {}, {}, 0
local creatures = {}
local function newMonster(id, x, y, maxh)
	local m = {id = id, pos = {x = x, y = y, z = 7}, maxh = maxh, hp = maxh}
	function m:getId() return self.id end
	function m:getMonster() return self end
	function m:getMaster() return nil end
	function m:getHealth() return self.hp end
	function m:getMaxHealth() return self.maxh end
	function m:setMaxHealth(v) self.maxh = v end
	function m:setHealth(v) self.hp = v end
	function m:getPosition()
		local p = {x = self.pos.x, y = self.pos.y, z = self.pos.z}
		function p:sendMagicEffect() effects = effects + 1 end
		return p
	end
	function m:getType() return {isBoss = function() return false end, getLoot = function() return {} end} end
	function m:getMonsterLevel() return 100 end
	creatures[id] = m
	return m
end
local player = {id = 5000, guid = 42, level = 300}
function player:getId() return self.id end
function player:getGuid() return self.guid end
function player:getLevel() return self.level end
function player:getStorageValue(k) return stor[k] or -1 end
function player:setStorageValue(k, v) stor[k] = v end
function player:sendTextMessage(_, text) msgs[#msgs + 1] = text end
function player:getPosition() return {x = 100, y = 100, z = 7} end
creatures[player.id] = player
local function newCorpse(x, y)
	local c = {items = {}, pos = {x = x, y = y, z = 7}}
	function c:getCorpseOwner() return player.id end
	function c:getPosition() return self.pos end
	function c:addItem(id, cnt) self.items[#self.items + 1] = {id = id, count = cnt or 1}; return true end
	function c:addItemEx() return 0 end
	return c
end

local callbacks, events = {}, {}
EventCallback = setmetatable({}, {__newindex = function(t, k, v) rawset(t, k, v) end})
function EventCallback:register() callbacks[#callbacks + 1] = rawget(EventCallback, "onDropLoot") end
local function event(name)
	local e = {name = name}
	function e:type() end
	function e:register() events[name] = self end
	function e:interval() end
	return e
end
CreatureEvent, GlobalEvent = event, event
Game = {getSpectators = function(pos, _, _, rx)
	local out = {}
	for _, c in pairs(creatures) do
		if c.getMonster and c.pos.z == pos.z and math.abs(c.pos.x - pos.x) <= rx and math.abs(c.pos.y - pos.y) <= rx then
			out[#out + 1] = c
		end
	end
	return out
end}
Monster = function(id) return creatures[id] end
Player = function(id) return id == player.id and player or nil end
ItemType = function() return {getName = function() return "orb" end} end
Chaos.t = function(_, text, ...) if select("#", ...) > 0 then return string.format(text, ...) end return text end
Chaos.send = function(_, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} end
Chaos.decode = function(b) return b end
Chaos.inAnyInstance = function() return nil end
local drops = {}
ChaosPickups = {blocked = function() return nil end, drop = function(spec) drops[#drops + 1] = spec; return {uid = 1} end}
ChaosSeason = {current = function() return {id = 1, mechanic = "altar"} end, realmOf = function() return 1 end}
ChaosCrafting = {orbByKey = {transmutation = {id = 29851, name = "Orb of Awakening"}, alchemy = {id = 24691, name = "Orb of Gilding"},
	chaos = {id = 29856, name = "Orb of Upheaval"}}}
local realDofile = dofile
dofile = function(p)
	local t = realDofile(p)
	if p == "data/scripts/chaos/altar_config.lua" then
		t.enabled = true -- the glue test runs the system as if it were switched on
	end
	return t
end
realDofile("data/scripts/chaos/altar.lua")
dofile = realDofile
local X = ChaosAltar
local onDrop = callbacks[1]
check(type(onDrop) == "function", "onDropLoot registered")

-- a kill: the roll hits (math.random rigged), the ember lands
local realRandom = math.random
math.random = function(a, b) return a end
local m0 = newMonster(1, 100, 101, 500)
onDrop(m0, newCorpse(100, 101))
creatures[1] = nil
eq(#drops, 1, "a kill lights an altar")
eq(drops[1].itemKey, "ember", "the ember pickup")
eq(drops[1].ownerId, player.id, "owner only")
check(stor[cfg.storage.base] ~= nil, "cooldown stored")
-- a second kill right away: cooldown
onDrop(newMonster(2, 100, 102, 500), newCorpse(100, 102))
creatures[2] = nil
eq(#drops, 1, "cooldown: no second altar")

-- the touch with nobody near: cold
local entry = {x = 100, y = 100, z = 7}
eq(drops[1].onTake(player, entry), false, "cold: the ember stays")
-- monsters arrive
for i = 1, 3 do newMonster(10 + i, 100 + i, 100, 1000) end
eq(drops[1].onTake(player, entry), true, "the touch takes the ember")
local last = sent[#sent]
eq(last.action, "offer", "offer sent")
eq(last.op, 161, "on opcode 161")
eq(#last.data.c, 2, "two deals offered")
-- pick the gold deal if offered, else the first
local key = last.data.c[1].k
for _, c in ipairs(last.data.c) do if c.kind == "gold" then key = c.k end end
X.pending[player.id].keys[1] = "tithe"
key = "tithe"
events.ChaosAltarExtended.onExtendedOpcode(player, 161, {action = "pick", data = {k = key}})
eq(sent[#sent].action, "close", "the window closes")
eq(creatures[11].maxh, 1300, "pack monster +30% health")
eq(creatures[13].maxh, 1300, "every pack monster")
eq(X.pending[player.id], nil, "the offer is used")
-- the pack dies: the last corpse pays the gold
local corpses = {}
for i = 1, 3 do
	corpses[i] = newCorpse(100 + i, 100)
	local m = creatures[10 + i]
	creatures[10 + i] = nil
	onDrop(m, corpses[i])
end
eq(#corpses[1].items, 0, "the first corpse pays nothing")
eq(coinSum(corpses[3].items), A.gold(tithe, 300, HUNT), "the last corpse holds the gold")
eq(next(X.packs), nil, "the pack is done")
-- a pick nobody offered is refused
events.ChaosAltarExtended.onExtendedOpcode(player, 161, {action = "pick", data = {k = "hoard"}})
eq(sent[#sent].action, "close", "no offer: close")
-- the orb deal: storages and a drop on the next kill
for i = 1, 2 do newMonster(20 + i, 100 + i, 100, 1000) end
X.pending[player.id] = {keys = {"orbfire"}, pos = {x = 100, y = 100, z = 7}, expires = os.time() + 30}
events.ChaosAltarExtended.onExtendedOpcode(player, 161, {action = "pick", data = {k = "orbfire"}})
check((stor[cfg.storage.base + cfg.storage.orbUntil] or 0) > os.time(), "orb roll running")
eq(stor[cfg.storage.base + cfg.storage.orbChance], 250, "orb chance stored")
local oc = newCorpse(150, 150)
onDrop(newMonster(30, 150, 150, 500), oc)
eq(#oc.items, 1, "the orb roll drops an orb (rigged roll)")
eq(oc.items[1].id, 29851, "a cheap orb")
-- the kindle deal: the Rare item of the last monster, at the item level of a normal drop of that monster
local created = {}
ChaosRarity, ChaosItemMods = RA, IM
ChaosTierOf = function() return "normal" end
local dropArgs
ChaosLoot = {isGearId = function(id) return id == 2400 end,
	monsterLevel = function() return 750 end,
	dropLevel = function(m, o, tier)
		dropArgs = {m = m, o = o, tier = tier}
		return IM.sourceLevel({monsterLevel = 750, tier = tier})
	end}
ChaosCrafting.createItem = function(id, rarity, ilvl)
	created[#created + 1] = {id = id, rarity = rarity, ilvl = ilvl}
	return {}
end
local function gearMonster(id, x)
	local m = newMonster(id, x, 100, 1000)
	function m:getType() return {isBoss = function() return false end, getLoot = function() return {{itemId = 2400}} end} end
	function m:getMonsterLevel() return 0 end -- a base monster has no level of its own (loot.lua reads its hunting level)
	return m
end
local function kindleRun(firstId)
	for i = 1, 2 do gearMonster(firstId + i, 100 + i) end
	X.pending[player.id] = {keys = {"kindle"}, pos = {x = 100, y = 100, z = 7}, expires = os.time() + 30}
	events.ChaosAltarExtended.onExtendedOpcode(player, 161, {action = "pick", data = {k = "kindle"}})
	for i = 1, 2 do
		local m = creatures[firstId + i]
		creatures[firstId + i] = nil
		onDrop(m, newCorpse(100 + i, 100))
	end
end
kindleRun(40)
eq(#created, 1, "kindle: one item created")
eq(created[1] and created[1].rarity, rareRow.id, "kindle: the item is Rare (not Magic)")
eq(created[1] and created[1].ilvl, 101, "kindle: item level of a normal drop of the monster (101 at level 750)")
eq(dropArgs and dropArgs.tier, "normal", "kindle: the monster's own tier, not the item's rarity")
eq(dropArgs and dropArgs.o, player, "kindle: the owner's context (rift, waystone) counts")
-- without the loot layer's dropLevel: the same rule by hand from the loot layer's monster level
ChaosLoot.dropLevel = nil
kindleRun(50)
eq(#created, 2, "kindle fallback: one item created")
eq(created[2] and created[2].ilvl, 101, "kindle fallback: item level 101 at level 750")
eq(created[2] and created[2].rarity, rareRow.id, "kindle fallback: Rare")

-- the switch off: nothing
ChaosAltarConfig.enabled = false
local before = #drops
stor[cfg.storage.base] = -1
onDrop(newMonster(31, 160, 160, 500), newCorpse(160, 160))
eq(#drops, before, "off: no altar")
math.random = realRandom

print(string.format("altar_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
