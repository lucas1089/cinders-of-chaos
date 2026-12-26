-- Run from the server/ folder: luajit tests/item_packs_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- The item pack icons of client pair 100 in the game (O867, server/README.md "Pack items in loot and uniques (O867)"):
-- data/lib/chaos_item_packs.lua (the gate, the loot rows, the Cursed Chest pieces, the tools), the generated gear data and the
-- pack uniques of chaos_unique_items.lua behind the same gate in loot.lua.
local count, failures = 0, 0
local function check(cond, what)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. tostring(what))
	end
end

local P = dofile("data/lib/chaos_item_packs.lua")
local pool = dofile("data/scripts/chaos/bounty_pool.lua")
local G = dofile("data/lib/chaos_gear_sets.lua")

-- the gate
check(P.PAIR == 100, "the gate needs pair 100")
check(P.parsePair("x = 1\nchaosClientPair = 100 -- the pair\n") == 100 and P.parsePair("chaosClientPair = 99") == 99
	and P.parsePair("y = 2") == nil, "parsePair reads the config.lua line")
check(P.PAIR100 == false, "no config.lua here: the gate is shut")
check(P.pairAllows(nil) == true and P.pairAllows(100) == false, "pairAllows: nil always, 100 only behind the gate")

-- the data
local pieces = P.items.pieces
check(#pieces == 535 and P.items.first == 49497 and P.items.last == 50031, "535 pieces, ids 49497-50031")
local tiers, kinds = {}, {}
for i, p in ipairs(pieces) do
	check(p.id == 49496 + i, "pieces in id order: " .. p.key)
	tiers[p.tier] = (tiers[p.tier] or 0) + 1
	kinds[p.kind] = true
	check(p.level >= 8 and p.level <= 2500, "level in range: " .. p.key)
end
-- 44 pack uniques of O867 and 17 element build uniques of O873 item 5
check(tiers.unique == 61 and tiers.boss and tiers.chest and tiers.hunt, "four tiers, 61 uniques")
check(P.piece(49497).key == "alembic_staff" and P.isPack(50031) and not P.isPack(49496), "piece / isPack")
local wand = P.piece(49497)
check(wand.kind == "wand" and wand.stats.wandMin and wand.stats.wandMax > wand.stats.wandMin and #wand.classes == 6,
	"a staff is a wand of every caster")

-- loot rows
local monsters = P.huntMonsters(pool)
local bosses = P.bosses(pool, P.gearSetBosses(G))
check(#monsters > 500 and #bosses > 30, "hunt monsters and bosses read")
local rows = P.lootRows(monsters, bosses)
local perMon, ids, bossRows = {}, {}, 0
local isBoss = {}
for _, b in ipairs(bosses) do
	isBoss[b[1]] = true
end
for _, r in ipairs(rows) do
	local p = P.piece(r[2])
	check(p and (p.tier == "hunt" or p.tier == "boss"), "a row is a hunt or boss piece")
	check(r[3] >= P.config.minChance, "no row under minChance")
	if p.tier == "hunt" then
		perMon[r[1]] = (perMon[r[1]] or 0) + r[3]
	else
		bossRows = bossRows + 1
		check(isBoss[r[1]], "a boss piece drops from a boss: " .. r[1])
	end
	ids[r[2]] = true
end
for name, total in pairs(perMon) do
	check(total <= P.config.monsterChance, "a monster shares at most monsterChance: " .. name .. " " .. total)
end
local missing = 0
for _, p in ipairs(P.tier("hunt")) do
	if not ids[p.id] then
		missing = missing + 1
	end
end
check(missing == 0, "every hunt piece drops from some monster (" .. missing .. " do not)")
for _, p in ipairs(P.tier("boss")) do
	check(ids[p.id], "every boss piece drops from a boss: " .. p.key)
	check(#P.bossesFor(p, bosses) >= P.config.minBosses, "at least minBosses bosses: " .. p.key)
end
check(bossRows > 0, "boss rows")
local again = P.lootRows(monsters, bosses)
check(#again == #rows and again[1][1] == rows[1][1] and again[#again][2] == rows[#rows][2], "lootRows is deterministic")

-- the Cursed Chest
local function rnd1(a, b) return a end
check(P.rollChest(500, rnd1) == nil, "rollChest: nothing behind the shut gate")
P.PAIR100 = true
local list = P.chestPieces(500)
check(#list > 0, "chest pieces near level 500")
for _, p in ipairs(list) do
	check(p.tier == "chest" and p.level >= 500 / 1.2 - 1 and p.level <= 500 / 0.7 + 1, "a chest piece near the level: " .. p.key)
end
check(P.rollChest(500, rnd1) == list[1].id, "rollChest: a chest piece when the roll hits")
check(P.rollChest(500, function(a, b) return b end) == nil, "rollChest: nothing when the roll misses")

-- the tools
local tools = P.tools()
check(tools.rope and tools.shovel and tools.pick and tools.machete and tools.scythe and tools.crowbar, "the six stock tools")
for action in pairs(tools) do
	check(P.toolFunction[action], "a stock function for " .. action)
end

-- the pack uniques in loot.lua
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^ITEM_ATTRIBUTE_") then return k end
end})
Chaos = Chaos or {}
MAX_LOOTCHANCE = MAX_LOOTCHANCE or 100000
EventCallback = EventCallback or setmetatable({register = function() end}, {__newindex = rawset})
dofile("data/lib/chaos_item_mods.lua")
dofile("data/lib/chaos_unique_specs.lua")
dofile("data/lib/chaos_unique_items.lua")
dofile("data/scripts/chaos/loot.lua")
local L = ChaosLoot
local packUniques, forge = 0, {}
for _, e in ipairs(ChaosUniqueItems) do
	if e.forge or e.grounds then -- a unique of the Forge (O1156) or of the Slaughtering Grounds (O1177): any piece of the packs that is no pack unique, from the piece's pair on
		local p = P.piece(e.id)
		forge[e.id] = true
		check((e.pair == 100 or e.pair == 113) and ChaosUniqueSpecs[e.id] and #e.monsters >= 1, "forge unique: " .. e.name)
		check(not p or p.tier ~= "unique", "forge unique on a free piece: " .. e.name)
	elseif e.pair then
		packUniques = packUniques + 1
		local p = P.piece(e.id)
		check(e.pair == 100 and p and p.tier == "unique" and e.level == p.level and e.bossOnly, "pack unique on its piece: " .. e.name)
		check(ChaosUniqueSpecs[e.id], "pack unique has a spec: " .. e.name)
		check(#e.monsters >= 2, "pack unique has bosses: " .. e.name)
	end
end
check(packUniques == 61, "61 pack uniques (44 of O867, 17 element build uniques of O873)")
ChaosItemPacks = P
P.PAIR100 = false
local function countPack()
	local n = 0
	for _, e in ipairs(L.uniqueList()) do
		if P.isPack(e.id) and not forge[e.id] then
			n = n + 1
		end
	end
	return n
end
check(countPack() == 0, "below pair 100 no pack unique is in the drop list")
P.PAIR100 = true
check(countPack() == 61, "from pair 100 the 61 pack uniques drop")
P.PAIR100 = false

-- the staffs and armour of pair 113 (O1103): they share the chances the pack pieces already had, so no monster gives more gear
local function gearChance(list)
	local sum = {}
	for _, r in ipairs(list) do
		sum[r[1]] = (sum[r[1]] or 0) + r[3]
	end
	return sum
end
local before = gearChance(P.lootRows(monsters, bosses))
P.addPieces(dofile("data/lib/chaos_loot_icons2_gear.lua"))
check(#P.items.pieces == 535 + 178 and P.piece(51867).kind == "fist", "178 pieces join the packs")
local both = P.lootRows(monsters, bosses)
local dropped = {}
for _, r in ipairs(both) do
	dropped[r[2]] = true
end
for name, sum in pairs(gearChance(both)) do
	check(sum <= math.max(before[name] or 0, isBoss[name] and P.config.bossChance or P.config.monsterChance) + P.config.minChance,
		"no more gear than before: " .. name)
end
local chest = {}
for level = 8, 2500, 4 do
	for _, p in ipairs(P.chestPieces(level)) do
		chest[p.id] = true
	end
end
for _, p in ipairs(P.items.pieces) do
	check(p.tier == "unique" or dropped[p.id] or chest[p.id], "somebody gives " .. p.name)
end

print(string.format("item_packs_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
