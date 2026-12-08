-- The clock zone guard (O439): pure logic. Engine file: timezone.lua; numbers: timezone_config.lua; tests: tests/timezone_test.lua;
-- overview: server/README.md "Timezone guard (O439)".
--
-- Every Lua schedule reads the game clock below (Brasilia wall time from the UTC clock and timezone_config.lua), so the
-- events run at the Brasilia hour whatever the machine zone. The engine's own clock does not: the 06:00 save
-- (config.lua globalServerSaveTime) and the times of the engine's logs follow the machine zone. At the start the
-- server prints one line with the local time and the UTC offset, and a loud warning line when the offset is not the
-- expected one. It never stops the server: a wrong zone is the owner's to fix (chaos-ctl.sh timezone set, then a restart).
-- The offset comes from os.time and os.date("!*t"); a clock can be injected ({time = fn, date = fn}) so the tests need no
-- real zone. Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosTimezone = ChaosTimezone or {}
local T = ChaosTimezone

-- ===================================================================== the game clock (Brasilia wall time)
-- Every schedule, daily reset and time the game shows reads the game zone of timezone_config.lua (Brasilia, UTC-3, no daylight
-- saving), never the machine's own zone: the UTC clock plus the fixed offset. T.date is os.date and T.time is os.time with
-- the fields read as Brasilia wall time; on a machine already set to Brasilia both give what os.date / os.time give.
-- The engine's own clock (config.lua globalServerSaveTime, the 06:00 save) stays on the machine zone: C++, not ours.
-- server/README.md "Game clock on Brasilia time (O439)"; tests/game_clock_test.lua.
local floor = math.floor

-- days since 1970-01-01 of a civil date (proleptic Gregorian) and back; weekend_core.lua uses the same pair
function T.daysFromCivil(y, m, d)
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

function T.civilFromDays(z)
	z = z + 719468
	local era = floor(z / 146097)
	local doe = z - era * 146097
	local yoe = floor((doe - floor(doe / 1460) + floor(doe / 36524) - floor(doe / 146096)) / 365)
	local y = yoe + era * 400
	local doy = doe - (365 * yoe + floor(yoe / 4) - floor(yoe / 100))
	local mp = floor((5 * doy + 2) / 153)
	local d = doy - floor((153 * mp + 2) / 5) + 1
	local m = mp < 10 and mp + 3 or mp - 9
	if m <= 2 then
		y = y + 1
	end
	return y, m, d
end

local function loadConfig()
	for _, path in ipairs({"data/scripts/chaos/timezone_config.lua", "server/data/scripts/chaos/timezone_config.lua"}) do
		local ok, cfg = pcall(dofile, path)
		if ok and type(cfg) == "table" then
			return cfg
		end
	end
	return nil
end

-- minutes east of UTC of the game clock: timezone_config.lua offsetMinutes (read once), -180 when it cannot be read.
-- T.wallMinutes set by hand (a test) wins.
function T.gameOffsetMinutes()
	if type(T.wallMinutes) == "number" then
		return T.wallMinutes
	end
	if T.gameCfg == nil then
		T.gameCfg = loadConfig() or false
	end
	local m = T.gameCfg and tonumber(T.gameCfg.offsetMinutes)
	return m or -180
end

-- seconds east of UTC of the game clock
function T.gameOffset()
	return floor(T.gameOffsetMinutes() * 60)
end

-- os.date on the game clock: "*t" and every format give Brasilia wall time; a "!" format stays UTC as os.date has it
function T.date(fmt, t)
	fmt = fmt or "%c"
	t = t or os.time()
	if type(fmt) == "string" and fmt:sub(1, 1) == "!" then
		return os.date(fmt, t)
	end
	return os.date("!" .. fmt, floor(t) + T.gameOffset())
end

-- os.time on the game clock: the fields are Brasilia wall time (hour 12, min 0, sec 0 when left out, like os.time; days,
-- months, hours out of range roll over like os.time); no table: the current unix time
function T.time(f)
	if f == nil then
		return os.time()
	end
	local y, mo, d = tonumber(f.year), tonumber(f.month), tonumber(f.day)
	if not y or not mo or not d then
		error("ChaosTimezone.time: field 'year', 'month' or 'day' missing", 2)
	end
	local h = f.hour == nil and 12 or tonumber(f.hour) or 12
	local mi, s = tonumber(f.min) or 0, tonumber(f.sec) or 0
	mo = floor(mo)
	y = floor(y) + floor((mo - 1) / 12)
	mo = (mo - 1) % 12 + 1
	local days = T.daysFromCivil(y, mo, 1) + floor(d) - 1
	return days * 86400 + floor(h) * 3600 + floor(mi) * 60 + floor(s) - T.gameOffset()
end

-- YYYYMMDD of the game day of t
function T.dayKey(t)
	return tonumber(T.date("%Y%m%d", t))
end

local function realClock()
	return {time = os.time, date = os.date}
end

-- minutes east of UTC at `now` (default: the clock's time), or nil when the clock cannot tell. The local fields read back
-- as local time give `now`; the UTC fields read back as local time give `now - offset`; the difference is the offset. The
-- UTC fields take the local daylight saving flag so that both reads use the same rule.
function T.offsetMinutes(now, clock)
	clock = clock or realClock()
	local ok, minutes = pcall(function()
		local t = now or clock.time()
		local l = clock.date("*t", t)
		local u = clock.date("!*t", t)
		if type(l) ~= "table" or type(u) ~= "table" then
			return nil
		end
		u.isdst = l.isdst
		local diff = clock.time(l) - clock.time(u)
		return math.floor(diff / 60 + 0.5)
	end)
	if ok and type(minutes) == "number" then
		return minutes
	end
	return nil
end

-- "UTC-03:00", "UTC+00:00", "UTC+05:30"; "UTC?" for nil
function T.label(minutes)
	if type(minutes) ~= "number" then
		return "UTC?"
	end
	local sign = minutes < 0 and "-" or "+"
	local m = math.abs(minutes)
	return string.format("UTC%s%02d:%02d", sign, math.floor(m / 60), m % 60)
end

-- true when the offset is the expected one (a missing config or offset: false)
function T.isExpected(cfg, minutes)
	return type(cfg) == "table" and type(minutes) == "number" and minutes == cfg.offsetMinutes
end

-- what the server prints at the start: {ok = bool, lines = {text, ...}}. Never raises.
function T.startup(cfg, now, clock)
	clock = clock or realClock()
	local okCfg = type(cfg) == "table" and type(cfg.offsetMinutes) == "number"
	local zone = okCfg and cfg.zone or "?"
	local minutes = T.offsetMinutes(now, clock)
	local okTime, stamp = pcall(clock.date, "%Y-%m-%d %H:%M:%S", now or clock.time())
	if not okTime then
		stamp = "?"
	end
	local expected = okCfg and T.label(cfg.offsetMinutes) or "UTC?"
	local lines = {
		string.format(">> Timezone: local time %s, %s (expected %s, %s)", stamp, T.label(minutes), zone, expected)
	}
	local ok = T.isExpected(cfg, minutes)
	if not ok then
		lines[#lines + 1] = string.format(
			">> TIMEZONE WARNING: this machine is at %s, the game needs %s (%s). The event schedules keep Brasilia time anyway, but " ..
			"the engine's 06:00 save and its log times use the machine zone and will run at the wrong hour. " ..
			"Fix: chaos-ctl.sh timezone set (admin app: Comandos > Acoes rapidas > Saude e espaco), then restart the game server.",
			T.label(minutes), expected, zone)
	end
	return {ok = ok, lines = lines}
end
