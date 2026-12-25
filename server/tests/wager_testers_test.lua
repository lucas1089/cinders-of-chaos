-- O816: the server side of the tester bots that use the roulettes and the Gambler (server/README.md "Bots use the roulettes and the Gambler
-- (O816)"): the helper's `!tester wager` parser, the wide lever scan a slice at a time, the nearest lever, the spin record and its list
-- (tools/tester_helper_core.lua), and the engine file's wrap of the roulettes' reward (tools/tester_helper.lua): testers only, the original
-- reward for everyone else, wrapped again after a reload of prizes.lua.
-- Run from server/: luajit tests/wager_testers_test.lua && lua5.3 tests/wager_testers_test.lua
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
check(H.COMMANDS.wager, "wager is a registered command")
eq(H.parseCommand("wager state #1"), "wager", "the dispatcher knows the word")
local q = H.parseWager(nil)
check(q and q.what == "state", "no word is state")
q = H.parseWager("PATH 18562")
check(q and q.what == "path" and q.aid == 18562, "path to the boss lever (any case)")
q = H.parseWager("go 18566")
check(q and q.what == "go" and q.aid == 18566, "go next to the second crystal lever")
q = H.parseWager("piece 2463")
check(q and q.what == "piece" and q.id == 2463, "a piece read back")
for _, bad in ipairs({"path", "path 1", "go 18567", "piece 99", "piece 70000", "piece 1.5", "spin 18562", "state x", "path 18562 x"}) do
	local r, usage = H.parseWager(bad)
	check(r == nil and usage == "usage: wager [state | path AID | go AID | piece ID]", "refused: " .. bad)
end
-- every roulette of the configs has its lever action id here (prizes.lua finds a config by the script's actionId)
for _, name in ipairs({"boss_roulette_config", "roulette_exercise_config", "roulette_premium_config", "roulette_crystal_config"}) do
	local cfg = dofile("data/scripts/chaos/" .. name .. ".lua")
	for _, aid in ipairs(cfg.actionIds) do
		eq(H.ROULETTE_AIDS[aid], cfg.title, name .. ": action id " .. aid)
	end
end

-- ------------------------------------------------------------------ the wide scan, a slice at a time
local lever = {[9 * 1000 + 12] = {{aid = 18562, id = 9825, clientId = 9826, stackpos = 2}}, [3 * 1000 + 4] = {{aid = 38820, id = 1, clientId = 2, stackpos = 1}}}
local seen = 0
local function itemsAt(x, y, z)
	seen = seen + 1
	if z ~= 7 then
		return nil
	end
	return lever[x * 1000 + y]
end
local s = H.wagerScanStart({x = 10, y = 10, z = 7}, {radius = 3, floors = 1, perTick = 5})
eq(s.zlo, 6, "the scan starts a floor up")
eq(s.zhi, 8, "and ends a floor down")
local found, ticks = {}, 0
while not H.wagerScanStep(s, 5, itemsAt, found) do
	ticks = ticks + 1
	check(ticks < 100, "the scan ends")
	if ticks >= 100 then
		break
	end
end
eq(s.tiles, 7 * 7 * 3, "every tile of the box on three floors read once")
eq(seen, 7 * 7 * 3, "and nothing twice")
check(found[18562] and found[18562].pos.x == 9 and found[18562].pos.y == 12 and found[18562].pos.z == 7 and found[18562].title == "boss",
	"the boss lever found where it lies")
check(found[38820] == nil, "a crafting table is no lever")
eq(H.wagerScanStart({x = 5, y = 5, z = 0}, {radius = 1, floors = 3}).zlo, 0, "never above floor 0")

-- ------------------------------------------------------------------ the nearest lever
local levers = {
	[18562] = {aid = 18562, title = "boss", pos = {x = 100, y = 100, z = 7}},
	[18563] = {aid = 18563, title = "exercise", pos = {x = 103, y = 100, z = 6}},
	[18564] = {aid = 18564, title = "premium", pos = {x = 140, y = 100, z = 7}},
}
local n = H.nearestLever(levers, {x = 102, y = 100, z = 7})
check(n and n.aid == 18562 and n.d == 2, "its own floor first")
n.pos = nil
check(levers[18562].pos ~= nil, "the answer is a copy")
n = H.nearestLever({[18563] = levers[18563]}, {x = 102, y = 100, z = 7})
check(n and n.aid == 18563 and n.d == nil, "another floor: no distance")
eq(H.nearestLever({}, {x = 1, y = 1, z = 7}), nil, "no lever known")

-- ------------------------------------------------------------------ the spin record
eq(H.coinValue({{id = 2160, n = 3}, {id = 2152, n = 25}, {id = 2148, n = 7}, {id = 29851, n = 2}}), 32507, "the coins among the gives")
local gives = {}
for i = 1, 12 do
	gives[i] = {id = 2148, n = 1, where = "backpack"}
end
local rec = H.spinRecord({t = 5, aid = 18562, title = "boss", shown = {id = 2160, count = 2}, kind = "gold", level = 300, ok = 1,
	gives = gives, money0 = 10, money1 = 20, held0 = 4, held1 = 5})
eq(#rec.gives, H.WAGER_GIVES, "the gives cut to the record's size")
eq(rec.gold, H.WAGER_GIVES, "their gold")
check(rec.ok == true and rec.shown.id == 2160 and rec.shown.count == 2 and rec.kind == "gold", "the record keeps what was shown")
rec = H.spinRecord({aid = 18564, shown = "x", ok = nil})
check(rec.shown == nil and rec.ok == false and #rec.gives == 0, "no item shown, no reward")
local list = {}
for i = 1, 5 do
	H.pushSpin(list, {t = i}, 3)
end
check(#list == 3 and list[1].t == 3 and list[3].t == 5, "the oldest records go")

-- ------------------------------------------------------------------ the engine file
local helper = source("tools/tester_helper.lua")
local v = tonumber(helper:match("\nHELPER_VERSION = (%d+)"))
check(v and v >= 53, "the helper is version 53 or later (O816)")
check(helper:find("if not (player and eligible(player)) then\n\t\t\treturn origReward(playerId, config, position, label, drawn)", 1, true) ~= nil,
	"the wrap records a tester's spin only: everyone else gets the reward as it is")
-- the roulette hands over the prize it drew (roulette_belt.lua): the wrap passes it on, or every tester spin would pay nothing
check(helper:find("T.rewardWrap = function(playerId, config, position, label, drawn)", 1, true) ~= nil, "the wrap takes the draw")
check(select(2, helper:gsub("origReward, playerId, config, position, label, drawn%)", "")) == 1
	and select(2, helper:gsub("origReward%(playerId, config, position, label, drawn%)", "")) == 1, "and passes it on, for everyone")
check(helper:find("P.rouletteReward == T.rewardWrap", 1, true) ~= nil, "wrapped once, again after a reload of prizes.lua")
check(helper:find("function commands.wager(player, arg)", 1, true) ~= nil, "the command")
check(helper:find('tell(player, "wager", {v = HELPER_VERSION,', 1, true) ~= nil, "the state names the helper version (the report says it)")
check(helper:find('TEST ONLY: " .. player:getName() .. " put next to the "', 1, true) ~= nil, "the `go` step is logged as TEST ONLY")
local prizes = source("data/scripts/chaos/prizes.lua")
check(prizes:find("P.give(player", 1, true) ~= nil, "prizes.lua gives through the table (the wrap of give sees the gold)")

print(string.format("wager_testers_test: %d checks, %d failures", count, failures))
os.exit(failures == 0 and 0 or 1)
