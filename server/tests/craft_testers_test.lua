-- O810: the server side of the tester bots that craft and use professions (server/README.md "Bots craft and use professions (O810)"):
-- the helper's `!tester craft` parser and table scan (tools/tester_helper_core.lua), its engine command, and the rules that keep what the bots
-- make on tester characters: the Orb Exchange puts a tester's orders in the testers' own book (never matched with a player, never merged into
-- the standard book), the professions board ("Gatherers") is recorded through the leaderboard, which skips a tester.
-- Run from server/: luajit tests/craft_testers_test.lua && lua5.3 tests/craft_testers_test.lua
local count, failures = 0, 0
local function check(cond, what)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. tostring(what))
	end
end
local function eq(got, want, what)
	check(got == want, tostring(what) .. ": got " .. tostring(got) .. ", want " .. tostring(want))
end
local function source(path)
	local f = assert(io.open(path, "r"))
	local s = f:read("*a")
	f:close()
	return s
end

dofile("tools/tester_helper_core.lua")
local H = ChaosTesterHelperCore

-- ------------------------------------------------------------------ the parser
check(H.COMMANDS.craft, "craft is a registered command")
eq(H.parseCommand("craft state #1"), "craft", "the dispatcher knows the word")
local q = H.parseCraft(nil)
check(q and q.what == "state" and q.cat == nil, "no word is state, any table")
q = H.parseCraft("PATH mining")
check(q and q.what == "path" and q.cat == "mining", "path to a mining table (any case)")
q = H.parseCraft("herbalist")
check(q and q.what == "state" and q.cat == "herbalist", "a category alone is its state")
q = H.parseCraft("count 32351")
check(q and q.what == "count" and q.id == 32351, "count of an item id")
for _, bad in ipairs({"count", "count x", "count 99", "count 70000", "count 1.5", "path forge", "sell", "state mining extra"}) do
	local r, usage = H.parseCraft(bad)
	check(r == nil and usage == "usage: craft [state | path] [category] | count ID", "refused: " .. bad)
end

-- ------------------------------------------------------------------ the table scan: the nearest ring first, the category filter
local tiles = {
	["103:100:7"] = {{aid = 38822, id = 9001, clientId = 8001, stackpos = 1}},   -- mining, 3 tiles away
	["101:101:7"] = {{aid = 1000, id = 9002, clientId = 8002, stackpos = 1}},    -- a lever, not a table
	["100:98:7"] = {{aid = 38820, id = 9003, clientId = 8003, stackpos = 2}},    -- herbalist, 2 tiles away
	["100:101:8"] = {{aid = 38825, id = 9004, clientId = 8004, stackpos = 1}},   -- armorsmith on another floor
}
local function itemsAt(x, y, z)
	return tiles[x .. ":" .. y .. ":" .. z]
end
local here = {x = 100, y = 100, z = 7}
local t = H.craftScan(here, H.CRAFT_REACH, itemsAt)
check(t and t.cat == "herbalist" and t.d == 2 and t.clientId == 8003 and t.stackpos == 2 and t.pos.y == 98, "the nearest table: herbalist at 2")
t = H.craftScan(here, H.CRAFT_REACH, itemsAt, "mining")
check(t and t.cat == "mining" and t.d == 3 and t.aid == 38822, "a mining table asked for: the one at 3")
eq(H.craftScan(here, H.CRAFT_REACH, itemsAt, "armorsmith"), nil, "the armorsmith table is on another floor")
eq(H.craftScan(here, 1, itemsAt), nil, "nothing within 1 tile")
local seen = {}
for aid, cat in pairs(H.CRAFT_AIDS) do
	check(aid >= 38820 and aid <= 38826 and H.CRAFT_SKILLS[cat] ~= nil, "action id " .. aid .. " names a category with a skill")
	seen[cat] = true
end
local n = 0
for _ in pairs(seen) do n = n + 1 end
eq(n, 7, "seven categories, one action id each")
-- the action ids are the base script's (the fixture is the stock file)
local fx = source("tests/fixtures/base_crafting/1crafting_mod.lua")
for aid, cat in pairs(H.CRAFT_AIDS) do
	check(fx:find(cat .. " = " .. aid, 1, true) ~= nil, "the stock script gives " .. cat .. " the action id " .. aid)
end

-- ------------------------------------------------------------------ the engine command reads only
local helper = source("tools/tester_helper.lua")
local body = helper:match("\nfunction commands%.craft%(player, arg%)(.-)\nend\n") or ""
check(body ~= "", "commands.craft is in the helper")
check(body:find("H.parseCraft", 1, true) and body:find("H.craftScan", 1, true) and body:find("goalPath", 1, true), "it parses, scans and walks by the guide")
for _, w in ipairs({"addItem", "removeItem", "teleportTo", "addMoney", "removeMoney", "setStorageValue"}) do
	check(not body:find(w, 1, true), "the craft command never calls " .. w)
end

-- ------------------------------------------------------------------ what the bots make stays on tester characters
local ox = source("data/scripts/chaos/orbexchange.lua")
local realm = ox:match("\nlocal function realmOf%(player%)(.-)\nend\n") or ""
check(realm:find("Chaos.isTester(player)", 1, true) and realm:find("C.TESTER_REALM", 1, true), "Orb Exchange: a tester's orders are in the testers' book")
local oxc = source("data/scripts/chaos/orbexchange_core.lua")
check(oxc:find("C.TESTER_REALM = MC.TESTER_REALM", 1, true) ~= nil, "the testers' book is the market's TESTER_REALM")
local merge = ox:match("\nfunction X%.mergeEndedSeasons%(%)(.-)\nend\n") or ""
check(merge:find("C.mergeWhere(season)", 1, true) ~= nil and oxc:find("C.TESTER_REALM)", 1, true) ~= nil, "the merge of ended seasons leaves the testers' book alone")
dofile("data/scripts/chaos/market_core.lua")
local MC = ChaosMarketCore
eq(MC.realmOf(MC.TESTER_REALM, 0), MC.TESTER_REALM, "a tester order stays in the testers' book")
check(MC.realmClause(0, 0):find("<> " .. MC.TESTER_REALM, 1, true) ~= nil, "a player's book never shows the testers' orders")
eq(MC.realmClause(MC.TESTER_REALM, 0), "`realm` = " .. MC.TESTER_REALM, "a tester sees only the testers' book")
local prof = source("data/scripts/chaos/professions.lua")
check(prof:find("ChaosLeaderboard.record, cfg.board", 1, true) ~= nil, "the professions board is recorded through the leaderboard")
local lb = source("data/scripts/chaos/leaderboard.lua")
check(lb:find("Chaos.isTesterGuid(guid)", 1, true) ~= nil, "the leaderboard skips a tester (no Gatherer of the Week)")
local testers = source("data/scripts/chaos/testers.lua")
check(testers:find("onTradeRequest", 1, true) ~= nil and testers:find("mailRefusal", 1, true) ~= nil, "no trade and no mail between a tester and a player")
local market = source("data/scripts/chaos/market.lua")
check(market:find("Tester characters cannot trade on the market.", 1, true) ~= nil, "no market between a tester and a player")

print(string.format("craft_testers_test: %d checks, %d failures", count, failures))
os.exit(failures == 0 and 0 or 1)
