-- Cinders Forge, the calendar of events (O1087): when each event of the server runs, asked of the server's own scripts. Run from server/.
-- Arguments: from, to (unix time), the launch ("-" as the config says, or "YYYY-MM-DD HH:MM" to look at another date).
-- Output, tab separated: KIND START END NAME DETAIL XP LOOT (0: no bonus; END 0: a moment) | off KIND (switched off) | launch TEXT
local from, to, launch = tonumber(arg[1]), tonumber(arg[2]), arg[3] or "-"
local P = "data/scripts/chaos/"
local function lua(name) return dofile(P .. name .. ".lua") end
lua("timezone_core")
lua("launch_core")
if launch ~= "-" then
	local now, c = ChaosLaunch.config(), {}
	for k, v in pairs(now) do c[k] = v end
	c.launch = launch
	ChaosLaunch.override = c
end
local T, L, H, D = ChaosTimezone, ChaosLaunch, 3600, 86400
local function row(kind, s, e, name, detail, xp, loot)
	if s < to and (e > from or (e == s and s >= from)) then
		print(table.concat({kind, string.format("%d", s), string.format("%d", e), name or "", detail or "", xp or 0, loot or 0}, "\t"))
	end
end
local function off(kind) print("off\t" .. kind) end
-- the local midnight of the day of t, and the days from the first to the last asked
local function midnight(t)
	local d = T.date("*t", t)
	return T.time({year = d.year, month = d.month, day = d.day, hour = 0, min = 0, sec = 0})
end
local function days(fn)
	for t = midnight(from - 2 * D), to, D do fn(t, T.date("*t", t + H)) end
end
-- the stretches of days in a row where inside(noon) holds
local function stretches(inside, fn)
	local s
	for t = midnight(from - 40 * D), to + 40 * D, D do
		local now = inside(t + 12 * H)
		if now and not s then s = t elseif s and not now then fn(s, t) s = nil end
	end
	if s then fn(s, to + 40 * D) end
end
print("launch\t" .. tostring(ChaosLaunch.config().launch))
local open = L.isOpen()
-- the unix time of the launch day moved by some days
local function stamp(shift) return T.time((function(p) p.min = 0 p.sec = 0 return p end)(L.parts(shift))) end
local start = not open and stamp(0) or nil

lua("chaos_constants")
for _, e in ipairs(Chaos.events.list) do
	local b = e.bonus or {}
	local function on(noon)
		local d = T.date("*t", noon)
		for _, w in ipairs(e.weekdays or {}) do if w == d.wday then return true end end
		for _, m in ipairs(e.monthdays or {}) do if m == d.day then return true end end
		return false
	end
	stretches(on, function(s, f) row("day", s, f, e.name, e.id, b.xp, b.loot) end)
end
local wb = Chaos.worldBoss
if wb.enabled then
	days(function(t)
		for h = 0, 23 do
			if (h - (wb.offsetHours or 0)) % wb.intervalHours == 0 then row("worldboss", t + h * H, t + h * H + wb.fightMinutes * 60) end
		end
	end)
else off("worldboss") end

lua("weekend_core")
local w = lua("weekend_config")
if w.enabled then
	local z = T.gameOffset()
	for t = from - 14 * D, to, 7 * D do
		local k = ChaosWeekendCore.window(w, t, z)
		local s = k.nextStart
		if s then
			local in_ = ChaosWeekendCore.window(w, s + 60, z)
			local th = in_.theme or {}
			row("weekend", s, in_.endsAt, th.name, in_.themeKey, th.xp, th.loot)
			local h = w.highlight
			if h and h.enabled then
				local at = midnight(s + ((h.weekday - w.schedule.start.weekday) % 7) * D) + h.hour * H + h.minute * 60
				row("highlight", at, at + wb.fightMinutes * 60, h.kind)
			end
		end
	end
else off("weekend") end

lua("minievents_core")
local m = lua("minievents_config")
if m.enabled then
	local M = ChaosMiniEventsCore
	for d = M.day(m, from) - 1, M.day(m, to) do
		for _, e in ipairs(M.dayEvents(m, d)) do row("mini", e.at, e.endsAt, e.name, e.kind) end
	end
else off("mini") end

lua("invasion_core")
local v = lua("invasion_config")
if v.enabled then
	for _, s in ipairs(ChaosInvasionCore.scheduledStarts(v, from - D, to)) do row("invasion", s.at, s.at + v.timeLimitMinutes * 60) end
	days(function(t)
		local r = ChaosInvasionCore.randomStart(v, t + H)
		if r then row("surprise", r.at, r.at + v.timeLimitMinutes * 60) end
	end)
else off("invasion") end

lua("siege_core")
local g = lua("siege_config")
if g.enabled then
	days(function(t, d)
		if d.wday == g.weekday then row("siege", t + g.hour * H + g.minute * 60, t + g.hour * H + (g.minute + g.matchMinutes) * 60) end
	end)
else off("siege") end

lua("carnaval_core") lua("easter_event_core") lua("aniversario_core") lua("harvest_event_core") lua("xmas_decor_core")
local c, e, a, h, x, xe = lua("carnaval_config"), lua("easter_event_config"), lua("aniversario_config"), lua("harvest_event_config"), lua("xmas_decor_config"), lua("xmas_event_config")
local y1, y2 = T.date("*t", from).year - 1, T.date("*t", to).year
for y = y1, y2 do
	if c.enabled then
		local s, f = ChaosCarnavalCore.windowOf(c, y)
		row("carnaval", s, f)
		for t = midnight(s), f, D do
			local p = ChaosCarnavalCore.paradeAt(c, t + H)
			if p >= s and p < f then row("parade", p, p + c.parade.slackSeconds) end
		end
	end
	if e.enabled then
		local s, f = ChaosEasterEventCore.windowOf(e, y)
		row("easter", s, f + 1)
		for t = midnight(s), f, D do
			local at = t + e.boss.hour * H + e.boss.minute * 60
			row("egg", at, at + e.boss.stayMinutes * 60)
		end
	end
end
if not c.enabled then off("carnaval") end
if not e.enabled then off("easter") end
if h.enabled then stretches(function(t) return ChaosHarvestCore.inWindow(h, t) end, function(s, f) row("harvest", s, f) end) else off("harvest") end
if xe.enabled then stretches(function(t) return ChaosXmasDecorCore.inWindow(x, t) end, function(s, f) row("xmas", s, f) end) else off("xmas") end

if start then
	row("launch", start, start)
	for _, k in ipairs({"wipe", "founderEnd"}) do
		local s = stamp(L.offset(k))
		row(k, s, s)
	end
	if a.enabled then
		local seen = {} -- before the first one, two years answer with the same window
		for y = y1, y2 do
			local k = ChaosAniversarioCore.window(a, nil, T.time({year = y, month = 1, day = 9, hour = 12, min = 0, sec = 0}))
			if k and not seen[k.startsAt] then
				seen[k.startsAt] = true
				row("anniversary", k.startsAt, k.endsAt, tostring(k.year), "", a.buff.xp, a.buff.loot)
				local at = k.startsAt + a.boss.hour * H + a.boss.minute * 60
				row("birthdayboss", at, at + wb.fightMinutes * 60)
			end
		end
	end
	local function cycle(kind, len)
		for n = math.max(0, math.floor((from - start) / len)), math.floor((to - start) / len) do row(kind, start + n * len, start + (n + 1) * len, tostring(n + 1)) end
	end
	cycle("pvp", lua("battleground_config").season.weeks * 7 * D)
	cycle("tower", Chaos.tower.seasonLengthDays * D)
end
if not a.enabled then off("anniversary") end
lua("season_core")
for _, s in ipairs(lua("season_config").seasons) do
	local b, f = ChaosSeason.times(s)
	if b and f then row("season", b, f, s.name) end -- its bonus is of season characters only, who take no part in the world's bonuses
end
