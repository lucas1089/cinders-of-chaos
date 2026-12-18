-- Run from the server/ folder: luajit tests/game_clock_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The game clock on Brasilia time (O439, timezone_core.lua ChaosTimezone.date / .time / .dayKey): every schedule fires at
-- the Brasilia hour whatever the machine zone. The machine zone is faked: os.date without "!" and os.time with a table
-- read as a machine in UTC, in UTC+9 and in Brasilia itself (the same answers), and every expected time is written in
-- UTC by hand (Brasilia 20:00 = 23:00 UTC). Then a scan of the server Lua: no os.date without "!" and no os.time of a
-- table outside the named exceptions (the engine-bound ones), so a new schedule cannot read the machine zone again.
-- server/README.md "Game clock on Brasilia time (O439)".
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("game_clock_test", "find", "sort")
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

local realDate, realTime = os.date, os.time
local floor = math.floor

-- days since 1970-01-01 of a civil date, for the hand-written UTC times
local function daysFromCivil(y, m, d)
	if m <= 2 then
		y = y - 1
	end
	local era = floor(y / 400)
	local yoe = y - era * 400
	local mp = (m + 9) % 12
	local doy = floor((153 * mp + 2) / 5) + d - 1
	local doe = yoe * 365 + floor(yoe / 4) - floor(yoe / 100) + doy
	return era * 146097 + doe - 719468
end
-- unix time of a UTC wall time
local function utc(y, mo, d, h, mi)
	return daysFromCivil(y, mo, d) * 86400 + (h or 0) * 3600 + (mi or 0) * 60
end
local function utcHour(t)
	return realDate("!*t", t).hour
end

-- the fake machine zone, `zoneMin` minutes east of UTC: os.date / os.time answer as such a machine would
local zoneMin = 0
local function fakeZone(minutes)
	zoneMin = minutes
	os.date = function(fmt, t)
		fmt = fmt or "%c"
		t = t or realTime()
		if fmt:sub(1, 1) == "!" then
			return realDate(fmt, t)
		end
		local d = realDate("!" .. fmt, t + zoneMin * 60)
		return d
	end
	os.time = function(f)
		if f == nil then
			return realTime()
		end
		local mo = f.month
		local y = f.year + floor((mo - 1) / 12)
		mo = (mo - 1) % 12 + 1
		local h = f.hour == nil and 12 or f.hour
		return (daysFromCivil(y, mo, 1) + f.day - 1) * 86400 + h * 3600 + (f.min or 0) * 60 + (f.sec or 0) - zoneMin * 60
	end
end
fakeZone(0)

dofile("data/scripts/chaos/timezone_core.lua")
local T = ChaosTimezone
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/bounty_core.lua")
dofile("data/scripts/chaos/leaderboard_core.lua")
dofile("data/scripts/chaos/community_core.lua")
dofile("data/scripts/chaos/bossspawns_core.lua")
dofile("data/scripts/chaos/siege_core.lua")
dofile("data/scripts/chaos/invasion_core.lua")
dofile("data/scripts/chaos/weekend_core.lua")
dofile("data/scripts/chaos/harvest_event_core.lua")
dofile("data/scripts/chaos/minievents_core.lua")
dofile("data/scripts/chaos/xmas_decor_core.lua")
dofile("data/scripts/chaos/xmas_event_core.lua")
dofile("data/scripts/chaos/gamble_core.lua")
-- the calendar days of events_schedule.lua (an engine file: login and talk events stubbed)
function CreatureEvent() local o = {}; function o:register() end; function o:type() end; return o end
function TalkAction() local o = {}; function o:register() end; function o:separator() end; return o end
function GlobalEvent() local o = {}; function o:register() end; function o:interval() end; return o end
EventCallback = {register = function() end}
dofile("data/scripts/chaos/events_schedule.lua")
local B, LB, C, K, S, I = ChaosBounty, ChaosLeaderboard, ChaosCommunity or ChaosCommunityCore, ChaosBossSpawnsCore or ChaosBossSpawns,
	ChaosSiegeCore or ChaosSiege, ChaosInvasionCore or ChaosInvasion
local WK, HV, M, XD, XE, G, E = ChaosWeekendCore, ChaosHarvestCore, ChaosMiniEventsCore or ChaosMiniEvents, ChaosXmasDecorCore,
	ChaosXmasEventCore or ChaosXmasEvent, ChaosGambleCore or ChaosGamble, ChaosEvents
local tzCfg = dofile("data/scripts/chaos/timezone_config.lua")
local weekendCfg = dofile("data/scripts/chaos/weekend_config.lua")
local siegeCfg = dofile("data/scripts/chaos/siege_config.lua")
local gambleCfg = dofile("data/scripts/chaos/gamble_config.lua")
local miniCfg = dofile("data/scripts/chaos/minievents_config.lua")

eq(tzCfg.offsetMinutes, -180, "the game zone is Brasilia")
eq(T.gameOffsetMinutes(), -180, "the game clock reads timezone_config.lua")
for _, name in ipairs({"B", "LB", "C", "K", "S", "I", "WK", "HV", "M", "XD", "XE", "G", "E"}) do
	local v = ({B = B, LB = LB, C = C, K = K, S = S, I = I, WK = WK, HV = HV, M = M, XD = XD, XE = XE, G = G, E = E})[name]
	ok(type(v) == "table", "module " .. name .. " loaded")
end

-- 2026-12-11 is a Friday, 12-12 a Saturday, 12-14 a Monday
local function suite(label)
	local function L(what)
		return label .. ": " .. what
	end
	-- the helpers
	local t = utc(2026, 12, 9, 2, 30) -- 23:30 of 12-08 in Brasilia
	eq(T.date("%H:%M", t), "23:30", L("date reads Brasilia wall time"))
	eq(T.date("!%H:%M", t), "02:30", L("a ! format stays UTC"))
	eq(T.date("*t", t).day, 8, L("*t day of Brasilia"))
	eq(T.time({year = 2026, month = 12, day = 8, hour = 23, min = 30}), t, L("time reads the fields as Brasilia"))
	eq(T.time({year = 2026, month = 12, day = 0, hour = 12}), utc(2026, 11, 30, 15), L("a day 0 rolls back like os.time"))
	eq(T.time({year = 2026, month = 13, day = 1, hour = 0}), utc(2027, 1, 1, 3), L("month 13 rolls over"))
	eq(T.time({year = 2026, month = 12, day = 8}), utc(2026, 12, 8, 15), L("hour 12 by default"))
	eq(Chaos.dayKey(t), 20261208, L("Chaos.dayKey is the Brasilia day"))
	eq(Chaos.yesterdayKey(t), 20261207, L("Chaos.yesterdayKey"))
	-- daily resets at 06:00 (bounty board, leaderboards, community week): 06:00 Brasilia = 09:00 UTC
	local now = utc(2026, 12, 9, 8, 0) -- 05:00 Brasilia: still the day before
	eq(B.day(now, {rollHour = 6}), 20261208, L("bounty day before 06:00 Brasilia"))
	eq(B.day(utc(2026, 12, 9, 9, 0), {rollHour = 6}), 20261209, L("bounty day from 06:00 Brasilia"))
	eq(B.nextRoll(now, {rollHour = 6}), utc(2026, 12, 9, 9, 0), L("bounty board rolls at 06:00 Brasilia"))
	eq(LB.nextReset(utc(2026, 12, 9, 12), 6), utc(2026, 12, 14, 9, 0), L("weekly boards reset Monday 06:00 Brasilia"))
	eq(C.weekEnd(utc(2026, 12, 9, 12), 6), utc(2026, 12, 14, 9, 0), L("community week ends Monday 06:00 Brasilia"))
	eq(C.week(utc(2026, 12, 14, 8, 30), 6), 20261207, L("Monday 05:30 Brasilia is still last week"))
	-- the world boss and boss spawn hours (worldboss.lua W.nextStart, bossspawns_core.lua K.nextSlot): every 6 h
	local slot = K.nextSlot(utc(2026, 12, 9, 13, 10), 6, 0) -- 10:10 Brasilia
	eq(slot, utc(2026, 12, 9, 15, 0), L("next 6 h boss slot is 12:00 Brasilia"))
	local weekly = K.nextWeekly({{day = 7, hour = 21, min = 0}}, utc(2026, 12, 9, 12))
	eq(weekly, utc(2026, 12, 13, 0, 0), L("a Saturday 21:00 boss spawn is Sunday 00:00 UTC"))
	-- the guild siege: weekday 7 (Saturday) at 20:00 Brasilia
	eq(siegeCfg.weekday, 7, L("siege on Saturday"))
	local siege = S.nextStart(utc(2026, 12, 9, 12), siegeCfg)
	eq(siege, utc(2026, 12, 12, (siegeCfg.hour or 20) + 3, siegeCfg.minute or 0), L("siege starts at the Brasilia hour"))
	-- invasions: a Wednesday 19:30 schedule fires at 22:30 UTC
	local starts = I.scheduledStarts({schedule = {{weekdays = {4}, hour = 19, minute = 30}}}, utc(2026, 12, 7), utc(2026, 12, 14))
	eq(#starts, 1, L("one scheduled invasion in the week"))
	eq(starts[1] and starts[1].at, utc(2026, 12, 9, 22, 30), L("invasion Wednesday 19:30 Brasilia"))
	-- the weekend ritual: Friday 18:00 Brasilia = 21:00 UTC
	local off = WK.offset(weekendCfg, utc(2026, 12, 11, 20))
	eq(off, -10800, L("the weekend clock is Brasilia"))
	local before = WK.window(weekendCfg, utc(2026, 12, 11, 20, 59), off)
	local after = WK.window(weekendCfg, utc(2026, 12, 11, 21, 1), off)
	ok(not before.active, L("weekend not yet at 17:59 Brasilia"))
	ok(after.active, L("weekend open at 18:01 Brasilia"))
	eq(after.startsAt, utc(2026, 12, 11, 21, 0), L("weekend starts Friday 18:00 Brasilia"))
	-- the Gambler's refresh windows: 00:00, 04:00, ... Brasilia
	eq(G.offset(gambleCfg), -10800, L("the Gambler's clock is Brasilia"))
	-- the calendar days of events_schedule.lua: a Saturday event is not on at Friday 22:00 Brasilia
	ok(not E.runsOn({weekdays = {7}}, utc(2026, 12, 12, 1, 0)), L("Saturday event off at Friday 22:00 Brasilia"))
	ok(E.runsOn({weekdays = {7}}, utc(2026, 12, 12, 3, 0)), L("Saturday event on at Saturday 00:00 Brasilia"))
	-- the Haunted Harvest window by the Brasilia date
	local hcfg = {window = {from = {month = 10, day = 20}, to = {month = 10, day = 31}}}
	ok(HV.inWindow(hcfg, utc(2026, 11, 1, 2, 0)), L("harvest still open on 10-31 23:00 Brasilia"))
	ok(not HV.inWindow(hcfg, utc(2026, 11, 1, 3, 0)), L("harvest shut on 11-01 Brasilia"))
	-- the mini-events and Christmas share the same game clock
	eq(M.offset(miniCfg), -10800, L("mini-events on the game clock"))
	local day, sod = M.day(miniCfg, utc(2026, 12, 9, 2, 30))
	eq(day, daysFromCivil(2026, 12, 8), L("mini-event day is the Brasilia day"))
	eq(sod, (23 * 60 + 30) * 60, L("mini-event second of the Brasilia day"))
	local xcfg = {window = {fromMonth = 12, fromDay = 1, toMonth = 1, toDay = 6}}
	ok(not XD.inWindow(xcfg, utc(2026, 12, 1, 2, 0)), L("Christmas not before 12-01 Brasilia"))
	ok(XD.inWindow(xcfg, utc(2026, 12, 1, 3, 0)), L("Christmas from 12-01 00:00 Brasilia"))
	eq(XE.dayKey(utc(2026, 12, 25, 2, 0)), 20261224, L("Christmas gift day is the Brasilia day"))
end

suite("machine in UTC")
fakeZone(540)
suite("machine in UTC+9")
fakeZone(-180)
suite("machine in Brasilia")
os.date, os.time = realDate, realTime
suite("this machine")

-- the scan: no schedule reads the machine zone. Allowed: the zone guard itself and the engine-bound restart check.
local ALLOWED = {
	["data/scripts/chaos/timezone_core.lua"] = "the zone guard reads the machine zone on purpose; T.date passes a ! format",
	["data/scripts/chaos/discord.lua"] = "the restart check compares with config.lua globalServerSaveTime, read by the engine in the machine zone"
}
local function strip(line)
	-- drop a trailing comment (rough: the first -- outside a string)
	local q
	local i = 1
	while i <= #line do
		local c = line:sub(i, i)
		if q then
			if c == "\\" then
				i = i + 1
			elseif c == q then
				q = nil
			end
		elseif c == '"' or c == "'" then
			q = c
		elseif line:sub(i, i + 1) == "--" then
			return line:sub(1, i - 1)
		end
		i = i + 1
	end
	return line
end
local list = io.popen("find data/scripts/chaos data/lib data/npc/scripts data/spells -name '*.lua' | sort")
local scanned, bad = 0, {}
for path in list:lines() do
	scanned = scanned + 1
	local f = io.open(path, "r")
	local n = 0
	for line in f:lines() do
		n = n + 1
		local code = strip(line)
		local hit = false
		for pos in code:gmatch("()os%.date%(") do
			local before = pos > 1 and code:sub(pos - 1, pos - 1) or ""
			if not before:match("[%w_%.]") and not code:sub(pos + 8):match("^%s*[\"']!") then
				hit = true
			end
		end
		for pos in code:gmatch("()os%.time%(") do
			local before = pos > 1 and code:sub(pos - 1, pos - 1) or ""
			if not before:match("[%w_%.]") and not code:sub(pos + 8):match("^%s*%)") then
				hit = true
			end
		end
		if hit and not ALLOWED[path] then
			bad[#bad + 1] = path .. ":" .. n .. ": " .. line
		end
	end
	f:close()
end
list:close()
ok(scanned > 300, "the scan found the server Lua (" .. scanned .. " files)")
for _, b in ipairs(bad) do
	ok(false, "reads the machine zone (use ChaosTimezone.date / .time or Chaos.date / .time): " .. b)
end

print(string.format("game_clock_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
