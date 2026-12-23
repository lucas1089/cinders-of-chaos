-- Run from the server/ folder: luajit tests/beta_tester_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- Beta testers (beta_tester.lua, beta_core.lua, beta_config.lua tester): the windows, the record, the title that shows
-- only once the beta switch is off, and the SQL file. Engine mocked, the table in memory.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

local checks, fails = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. tostring(what))
	end
end
local function eq(a, b, what)
	ok(a == b, (what or "check") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function readFile(path)
	local f = io.open(path, "r")
	if not f then
		return ""
	end
	local s = f:read("*a")
	f:close()
	return s
end
local function at(y, mo, d, h, mi)
	return ChaosTimezone.time({year = y, month = mo, day = d, hour = h, min = mi or 0, sec = 0})
end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/beta_core.lua")
local B = ChaosBetaCore
local cfg = dofile("data/scripts/chaos/beta_config.lua")

-- ====================================================================== core
eq(B.parseTime("2026-10-31 15:00"), at(2026, 10, 31, 15), "parse")
eq(B.parseTime("31/10/2026"), nil, "bad date")
eq(B.parseTime(nil), nil, "no date")
eq(#cfg.tester.windows, 3, "two beta weekends and the open beta (29/01 - 28/02/2027)")
ok(not B.inTesterWindow(cfg, at(2026, 10, 30, 20)), "Friday staff smoke test: not a tester window")
ok(not B.inTesterWindow(cfg, at(2026, 10, 31, 14, 59)), "a minute before weekend 1")
ok(B.inTesterWindow(cfg, at(2026, 10, 31, 15)), "weekend 1 opens")
ok(B.inTesterWindow(cfg, at(2026, 11, 1, 23)), "weekend 1 closes")
ok(not B.inTesterWindow(cfg, at(2026, 11, 1, 23, 1)), "after weekend 1")
ok(not B.inTesterWindow(cfg, at(2026, 11, 4, 12)), "between the weekends")
ok(B.inTesterWindow(cfg, at(2026, 11, 7, 15)), "weekend 2 opens")
ok(B.inTesterWindow(cfg, at(2026, 11, 8, 22)), "weekend 2")
ok(not B.inTesterWindow(cfg, at(2026, 11, 20, 15)), "launch: no window")
-- the open beta (owner 2026-12-22): Fri 29/01/2027 14:00 to Sun 28/02/2027 23:00 Brasilia, both ends included. The unix
-- times are written out (17:00 UTC and 02:00 UTC of 1 March), so a wrong clock offset fails here too
local OPENS, ENDS = 1801242000, 1803866400
eq(B.parseTime(cfg.tester.windows[3].from), OPENS, "open beta: opens 29/01/2027 17:00 UTC")
eq(B.parseTime(cfg.tester.windows[3].to), ENDS, "open beta: ends 01/03/2027 02:00 UTC")
eq(at(2027, 1, 29, 14), OPENS, "open beta: 14:00 in Brasilia")
eq(at(2027, 2, 28, 23), ENDS, "open beta: 23:00 in Brasilia")
ok(not B.inTesterWindow(cfg, OPENS - 1), "open beta: a second before the opening")
ok(B.inTesterWindow(cfg, OPENS), "open beta: the opening second counts")
ok(B.inTesterWindow(cfg, at(2027, 2, 21, 23, 1)), "open beta: the week after 21/02 counts")
ok(B.inTesterWindow(cfg, ENDS - 1), "open beta: a second before the end")
ok(B.inTesterWindow(cfg, ENDS), "open beta: the closing second counts")
ok(not B.inTesterWindow(cfg, ENDS + 1), "open beta: a second after the end")
ok(not B.inTesterWindow({}, at(2026, 11, 1, 12)), "no tester config")
eq(B.testerSql(7, 12, 99), "INSERT IGNORE INTO `chaos_beta_testers` (`account_id`, `first_at`, `player_id`) VALUES (7, 99, 12)", "sql")
eq(B.testerSql(0, 12, 99), nil, "no account")
eq(B.testerSql("7 OR 1=1", 12, 99), nil, "not a number")
local off = {enabled = false, tester = cfg.tester}
local on = {enabled = true, tester = cfg.tester}
eq(B.testerTitle(off, true).text, "Beta Tester", "title at launch")
eq(B.testerTitle(off, true).key, "betatester", "title key")
eq(B.testerTitle(off, false), nil, "not a tester: no title")
eq(B.testerTitle(on, true), nil, "the beta is still on: no title yet")
ok(#cfg.tester.title.text <= 24, "a title fits the plate (24 characters)")
ok(cfg.tester.title.color:match("^#%x%x%x%x%x%x$") ~= nil, "title color")

-- the SQL file and the engine's CREATE agree; the wipe keeps the table (docs/BETA.md section 9)
local sql = readFile("sql/chaos_beta_testers.sql")
ok(sql:find("CREATE TABLE IF NOT EXISTS `chaos_beta_testers`", 1, true) ~= nil, "sql file")
ok(B.TESTERS_SCHEMA:find("PRIMARY KEY (`account_id`)", 1, true) ~= nil and sql:find("PRIMARY KEY (`account_id`)", 1, true) ~= nil, "one row per account")
-- the keep rule lives in the wipe tool's table policy (O438); docs/BETA.md says the same in words
local policy = readFile("deploy/launch_wipe_tables.json")
ok(policy:find('"chaos_beta_testers":%s*{%s*"action":%s*"keep"') ~= nil, "the wipe policy keeps the table")
local betaDoc = readFile("../docs/BETA.md")
ok(betaDoc:find("`chaos_beta_testers` fica, para o título \"Beta Tester\"", 1, true) ~= nil, "docs/BETA.md keeps the table at the wipe")
ok(betaDoc:find("contagem de `chaos_beta_testers` igual", 1, true) ~= nil, "docs/BETA.md: the wipe check counts the testers")

-- ====================================================================== engine
local rows, cursor, nextId = {}, {}, 0
db = {
	escapeString = function(s) return "'" .. tostring(s) .. "'" end,
	query = function(q)
		if q:find("CREATE TABLE", 1, true) then
			return true
		end
		local acc, first, pid = q:match("VALUES %((%d+), (%d+), (%d+)%)")
		if q:find("INSERT IGNORE INTO `chaos_beta_testers`", 1, true) and acc then
			acc = tonumber(acc)
			rows[acc] = rows[acc] or {first = tonumber(first), player = tonumber(pid)}
			return true
		end
		error("unexpected query " .. q)
	end,
	storeQuery = function(q)
		local acc = q:match("`account_id` = (%d+)")
		if not (q:find("chaos_beta_testers", 1, true) and acc) then
			error("unexpected query " .. q)
		end
		if not rows[tonumber(acc)] then
			return false
		end
		nextId = nextId + 1
		cursor[nextId] = {rows = {{n = 1}}, i = 1}
		return nextId
	end
}
result = {
	getNumber = function(id, col) return tonumber(cursor[id].rows[cursor[id].i][col]) or 0 end,
	getString = function(id, col) return tostring(cursor[id].rows[cursor[id].i][col] or "") end,
	next = function(id) cursor[id].i = cursor[id].i + 1; return cursor[id].rows[cursor[id].i] ~= nil end,
	free = function(id) cursor[id] = nil end
}
local events = {}
function CreatureEvent(name)
	local o = {name = name}
	function o:type(t) o.t = t end
	function o:register() events[name] = o end
	return o
end
local registered = {}
ChaosTitles = {register = function(source, fn) registered[source] = fn end}
local function newPlayer(id, account)
	local p = {}
	function p:getId() return id end
	function p:getGuid() return id - 1000 end
	function p:getAccountId() return account end
	return p
end
local realPrint = print
print = function() end

dofile("data/scripts/chaos/beta_tester.lua")
local T = ChaosBetaTester
ok(events.ChaosBetaTesterLogin ~= nil and events.ChaosBetaTesterLogin.t == "login", "login event")
ok(registered.betatester ~= nil, "title source registered")

local a, b = newPlayer(1001, 7), newPlayer(1002, 8)
-- outside a window: nothing recorded
ok(not T.record(a, at(2026, 10, 30, 20)), "smoke test night: not recorded")
eq(rows[7], nil, "no row")
-- inside: recorded once
ok(T.record(a, at(2026, 10, 31, 16)), "weekend 1: recorded")
eq(rows[7] and rows[7].first, at(2026, 10, 31, 16), "first login time")
eq(rows[7] and rows[7].player, 1, "with the character")
T.record(a, at(2026, 11, 7, 16))
eq(rows[7].first, at(2026, 10, 31, 16), "the first login stays")
-- the open beta: the login of the exact edges is recorded, the one a second outside is not
local early, first, last, late = newPlayer(1011, 21), newPlayer(1012, 22), newPlayer(1013, 23), newPlayer(1014, 24)
ok(not T.record(early, OPENS - 1) and rows[21] == nil, "open beta: a login a second early is not recorded")
ok(T.record(first, OPENS) and rows[22].first == OPENS, "open beta: a login at the opening is recorded")
ok(T.record(last, ENDS) and rows[23].first == ENDS, "open beta: a login at the end is recorded")
ok(not T.record(late, ENDS + 1) and rows[24] == nil, "open beta: a login a second late is not recorded")
-- the beta is on: no title yet. At launch (switch off) the tester has it and another account does not.
local plain = registered.betatester
eq(plain(a), nil, "beta on: no title")
T.config.enabled = false -- launch
eq(plain(a).text, "Beta Tester", "launch: the recorded account has the title")
eq(plain(b), nil, "launch: an account that never logged in does not")
T.config.enabled = true
-- the login event records and survives an error
events.ChaosBetaTesterLogin.onLogin(b)
print = realPrint
ok(true, "login event runs")

print(string.format("beta_tester_test: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
