-- ChaosWrapChain (data/scripts/chaos/wrapchain_core.lua): several scripts hook ChaosLeaderboard.record and the
-- achievement functions and install their hooks again every minute. Each hook must run once per call, also with a
-- wrapper of another kind on top (seasonpass.lua) and after a /reload of the wrapped script.
-- Run from server/: luajit tests/wrapchain_test.lua (and lua5.3).

local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("wrapchain_test", "ls")

local fails, checks = 0, 0
local function check(c, msg)
	checks = checks + 1
	if not c then
		fails = fails + 1
		print("FAIL " .. msg)
	end
end

dofile("data/scripts/chaos/wrapchain_core.lua")
local W = ChaosWrapChain

local LB = {calls = 0}
function LB.record(board, who, value)
	LB.calls = LB.calls + 1
	return {board = board, value = value}, "second"
end

local seen = {}
local function hook(flag, opts)
	return function()
		return W.wrap(LB, "record", flag, function(res, board)
			seen[flag] = (seen[flag] or 0) + 1
		end, nil, opts)
	end
end
local records, season, guild, mentor = hook("records"), hook("season"), hook("guild", {outer = true}), hook("mentor")

-- a foreign wrapper that wraps once by a flag (as seasonpass.lua)
local spSeen = 0
local function seasonpass()
	if not LB.spWrapped then
		LB.spWrapped = true
		local orig = LB.record
		LB.record = function(...)
			local a, b = orig(...)
			spSeen = spSeen + 1
			return a, b
		end
	end
end

-- load order, then the minute timers ten times, in a shuffled order
records(); season(); seasonpass(); guild(); mentor()
for i = 1, 10 do
	if i % 2 == 0 then
		mentor(); guild(); season(); records()
	else
		records(); season(); guild(); mentor()
	end
end
local e, s2 = LB.record("bounty", "x", 3)
check(e and e.value == 3 and s2 == "second", "both results through")
check(LB.calls == 1, "the original once")
for _, f in ipairs({"records", "season", "guild", "mentor"}) do
	check(seen[f] == 1, f .. " hook once per call (got " .. tostring(seen[f]) .. ")")
end
check(spSeen == 1, "the foreign wrapper once")
check(W.has(LB.record, "season") and not W.has(LB.record, "nobody"), "has")

-- a /reload of the leaderboard: a new function, every script hooks it again
LB.record = function(board, who, value) LB.calls = LB.calls + 1; return value end
LB.spWrapped = nil
seen, spSeen, LB.calls = {}, 0, 0
for _ = 1, 3 do
	records(); season(); seasonpass(); guild(); mentor()
end
check(LB.record("rift", "x", 7) == 7, "result after reload")
check(LB.calls == 1 and spSeen == 1, "original and foreign wrapper once after reload")
for _, f in ipairs({"records", "season", "guild", "mentor"}) do
	check(seen[f] == 1, f .. " once after reload (got " .. tostring(seen[f]) .. ")")
end

-- outer only: a nested call (the original calls record again) gives no guild hook for the inner call
local T = {}
local depthSeen = {}
function T.go(n)
	if n > 0 then
		T.go(n - 1)
	end
	return n
end
W.wrap(T, "go", "outer", function(res, n) depthSeen.outer = (depthSeen.outer or 0) + 1 end, nil, {outer = true})
W.wrap(T, "go", "all", function(res, n) depthSeen.all = (depthSeen.all or 0) + 1 end)
T.go(2)
check(depthSeen.outer == 1, "outer hook once for a nested call (got " .. tostring(depthSeen.outer) .. ")")
check(depthSeen.all == 3, "plain hook for every call (got " .. tostring(depthSeen.all) .. ")")

-- a failing hook and an error of the original
W.wrap(T, "go", "boom", function() error("boom") end, function() end)
check(T.go(0) == 0, "a failing hook never breaks the call")
local E = {}
function E.f() error("original failed", 0) end
W.wrap(E, "f", "x", function() end)
local ok, err = pcall(E.f)
check(not ok and err == "original failed", "the original's error passes through")
check(E.f ~= nil and pcall(function() return W.wrap(E, "f", "y", function() end) end), "hooks still added after an error")

-- before: runs before the original, guarded; the hook of a flag is replaced by the newest one
do
	local B, order = {}, {}
	function B.tick(id) order[#order + 1] = "run" .. id return id end
	W.wrap(B, "tick", "x", function() order[#order + 1] = "old" end, nil, {before = function(id) order[#order + 1] = "before" .. id end})
	W.wrap(B, "tick", "x", function(res) order[#order + 1] = "after" .. res[1] end, nil, {before = function(id) order[#order + 1] = "before" .. id end})
	W.wrap(B, "tick", "bad", function() end, function() end, {before = function() error("boom") end})
	check(B.tick(4) == 4 and table.concat(order, " ") == "before4 run4 after4", "before and after, the newest functions: " .. table.concat(order, " "))
	W.wrap(B, "tick", "double", function(res) res[1] = res[1] * 2 end)
	check(B.tick(4) == 8, "a hook may change the result")
end

-- refresh: every hooked function that was defined again gets its hooks back, once, without the hooking scripts
do
	local R, hits = {}, {a = 0, b = 0}
	R.go = function() return 1 end
	W.wrap(R, "go", "a", function() hits.a = hits.a + 1 end)
	W.wrap(R, "go", "b", function() hits.b = hits.b + 1 end)
	W.refresh() -- the tables above
	check(W.refresh() == 0, "nothing to do while the hooks are on top")
	R.go = function() return 2 end
	check(W.refresh() == 1 and W.refresh() == 0, "one function defined again")
	check(R.go() == 2 and hits.a == 1 and hits.b == 1, "both hooks run once on the new function")
	local gone = {f = function() end}
	W.wrap(gone, "f", "a", function() end)
	gone.f = nil
	check(W.refresh() == 0 and gone.f == nil, "a function that is gone stays gone")
end

-- holds: a plain wrapper of another script under the dispatchers is still there (season.lua and botreview.lua wrapped again on
-- top of each other every minute and a chat line was counted once more each time)
do
	local R, runs = {}, 0
	R.go = function() return 1 end
	W.wrap(R, "go", "a", function() end)
	local under = R.go
	local mine = function(...) runs = runs + 1 return under(...) end
	check(not W.holds(R.go, mine), "holds: not wrapped yet")
	R.go = mine
	check(W.holds(R.go, mine), "holds: on top")
	W.refresh()
	W.wrap(R, "go", "b", function() end)
	check(R.go ~= mine and W.holds(R.go, mine), "holds: under a dispatcher")
	R.go()
	check(runs == 1, "holds: runs once")
	R.go = function() return 3 end
	check(not W.holds(R.go, mine), "holds: gone after a reload")
	check(not W.holds(nil, mine), "holds: no function")
end

-- wrapchain.lua: the refresh at the end of every script load and once a minute
do
	local ev = {}
	GlobalEvent = function(name)
		return {interval = function(self, ms) self.ms = ms end, register = function(self) ev[name] = self end}
	end
	local R, hits = {}, 0
	R.go = function() return 1 end
	W.wrap(R, "go", "a", function() hits = hits + 1 end)
	R.go = function() return 2 end
	dofile("data/scripts/chaos/wrapchain.lua")
	check(R.go() == 2 and hits == 1, "loading wrapchain.lua puts the hooks back")
	R.go = function() return 3 end
	check(ev.ChaosWrapChainRefresh and ev.ChaosWrapChainRefresh.ms == 60000, "the minute timer")
	check(ev.ChaosWrapChainRefresh.onThink(60000) == true and R.go() == 3 and hits == 2, "the timer puts them back too")
end

-- the source: "already wrapped" is never a flag on the wrapped module's table (a script reload keeps the table and defines
-- the function again: the hook was lost until the restart and rifts, bounties and bosses gave no progress). A flag for a
-- function no script defines again is fine: name it here with the reason.
do
	local OWN = {
		["season.lua:transferWrapped"] = "Player.transferMoneyTo of the base's data/lib/core/player.lua",
		["server_save.lua:wrapped"] = "Game.broadcastMessage of the engine",
		["trophies.lua:hooked"] = "an entry of the list ChaosAchievements.progressHooks, which a reload keeps"
	}
	local used, bad, n = {}, {}, 0
	for _, path in ipairs(POSIX.files("ls data/scripts/chaos/*.lua data/spells/chaos/*.lua", "the scripts")) do
		n = n + 1
		local name = path:match("[^/]+$")
		for line in io.lines(path) do
			local flag = line:gsub("%-%-.*$", ""):match("[%w_%]]%.([%w_]+) = true%s*$")
			local low = flag and flag:lower() or ""
			if low:find("wrapped", 1, true) or low:find("hooked", 1, true) then
				local id = name .. ":" .. flag
				if OWN[id] then used[id] = true else bad[#bad + 1] = id end
			end
		end
	end
	check(n > 500, "the scripts were read (" .. n .. ")")
	check(#bad == 0, "a flag remembers a wrapped function: use ChaosWrapChain.wrap (" .. table.concat(bad, ", ") .. ")")
	for id in pairs(OWN) do
		check(used[id], "named exception still there: " .. id)
	end
end

print(string.format("wrapchain_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
