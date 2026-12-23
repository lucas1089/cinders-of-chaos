-- Run from the server/ folder: luajit tests/forge_loot_test.lua (and lua5.3; CI runs both)
-- Loot handed out in the Forge (O1084; forge_loot_config.lua, forge_loot_core.lua, forge_loot.lua): the real list keeps the rules and the gold of
-- the hour, what a row may be, the sums, the client pair of a row, the startup on a mocked engine.
local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

local K = dofile("data/scripts/chaos/forge_loot_core.lua")
local cfg = dofile("data/scripts/chaos/forge_loot_config.lua")
local f = assert(io.open("tools/spawn_tuning.json"))
local ctx = K.context(f:read("*a"))
f:close()
local sell = dofile("data/scripts/chaos/sell_prices.lua")
local known = K.levels(dofile("data/scripts/chaos/bounty_pool.lua"), ctx.pace, ctx.paceCfg)

-- ---------------------------------------------------------------- the real list
for _, e in ipairs((K.faults(cfg, ctx, function(id) return sell[id] end, known))) do
	check(false, string.format("%s, item %s: %s %s", e[1], e[2], e[3], tostring(e[4] or "")))
end
check(cfg.maxShare <= 5, "a monster's new rows add at most 5% to its hour")

-- ---------------------------------------------------------------- the rules
local function codes(rows, price, levels)
	local got = {}
	for _, e in ipairs((K.faults({maxShare = 5, maxItems = 2, minChance = 20, rows = rows}, ctx, price or function() return 1 end, levels))) do
		got[#got + 1] = e[3]
	end
	return table.concat(got, " ")
end
local function one(it, more)
	local r = {monster = "Aa", level = 100, items = {it}}
	for k, v in pairs(more or {}) do
		r[k] = v
	end
	return {r}
end
eq(codes(one({50632, 1000, 1})), "", "a sound row")
eq(codes({one({50632, 1000})[1], one({50633, 1000}, {monster = "aa"})[1]}), "twice", "one monster twice, any case")
eq(codes(one({50632, 1000}, {level = false})), "level", "no level")
eq(codes(one({50632, 1000}, {level = false}), nil, {aa = {level = 100}}), "", "the pool's level goes first")
eq(codes(one({50632, 1000}, {items = {}})), "many", "a monster with nothing")
eq(codes(one({1, 1000}, {items = {{1, 1000}, {2, 1000}, {3, 1000}}})), "many", "over the most")
eq(codes(one({1, 1000}, {items = {{1, 1000}, {1, 1000}}})), "again", "one item twice")
eq(codes(one({1, 19})), "chance", "under the least chance")
eq(codes(one({1, 100001})), "chance", "over 100%")
eq(codes(one({1, 1000, 0})), "count", "none at a time")
eq(codes(one({1, 1000}), function() return nil end), "price", "nobody buys it")
eq(codes(one({1, 1000}), function() return 100000 end), "gold", "too much gold")

-- the sums: kills an hour x chance x count x price x what the corpse keeps
local p = K.pace(ctx, 100, false, false)
check(p.kills > 1000 and p.hour == 164000 and p.notable <= 1 and p.plain <= p.notable, "the pace of level 100")
check(math.abs(K.gold(p, 1000, 3, 50, 1000) - p.kills * 0.01 * 2 * 50 * p.notable) < 1e-6, "a rare row")
check(math.abs(K.gold(p, 1001, 1, 50, 1000) - p.kills * 0.01001 * 50 * p.plain) < 1e-6, "a common one is thinned as coins are")
eq(K.pace(ctx, 100, false, true).kills, 1, "a boss counts by the kill")
check(ctx.rarity > 1.7 and ctx.rarity < 1.9, "the average rarity roll of gear: " .. ctx.rarity)
check(K.worth(ctx, 100, 500, true) > 240 and K.worth(ctx, 100, 500, false) == 100, "gear sells with its roll")

-- ---------------------------------------------------------------- the client pair, the startup
local made = {enabled = true, rows = {{monster = "Aa", items = {{50632, 500, 2}, {51600, 700}, {2400, 30}}}}}
local pairList = {{50574, 50769, 108}, {51423, 51998, 113}}
eq(#K.rows(made, 113, pairList), 3, "every row at pair 113")
eq(#K.rows(made, 112, pairList), 2, "pair 113 waits")
eq(#K.rows(made, 0, pairList), 1, "only the stock item without a pair")
eq(K.rows(made, 113, pairList)[2][4], 1, "one at a time when the row does not say")
made.enabled = false
eq(#K.rows(made, 113, pairList), 0, "switched off")

local added, lines, start = {}, {}, nil
GlobalEvent = function() return {register = function(self) start = self.onStartup end} end
MonsterType = function(name)
	return name ~= "Nobody" and {addLoot = function(_, l) added[#added + 1] = {name, l.id, l.chance, l.most}; return true end} or nil
end
ItemType = function(id) return {getId = function() return id == 9 and 0 or id end} end
Loot = function()
	return {setId = function(s, v) s.id = v end, setChance = function(s, v) s.chance = v end, setMaxCount = function(s, v) s.most = v end}
end
ChaosItemPacks = {recorded = 113}
local real = print
print = function(t) lines[#lines + 1] = t end
dofile("data/scripts/chaos/forge_loot.lua")
eq(#ChaosForgeLoot.pairList(), 2, "both picture sets carry their pair")
local a, s = ChaosForgeLoot.addAll({{"Troll", 50632, 500, 2}, {"Nobody", 50632, 500, 1}, {"Troll", 9, 500, 1}, {"Rat", 9, 500, 1}})
local again = ChaosForgeLoot.addAll({{"Troll", 50632, 500, 2}})
print = real
eq(a .. " " .. s .. " " .. again, "1 3 0", "added, skipped, never twice")
eq(table.concat(added[1], " "), "Troll 50632 500 2", "the row on the monster type")
eq(#lines, 2, "a missing item is said once")
check(start and start() == true, "the startup")

if failures > 0 then
	print(failures .. " of " .. checks .. " checks failed")
	os.exit(1)
end
print("forge_loot_test: " .. checks .. " checks passed")
