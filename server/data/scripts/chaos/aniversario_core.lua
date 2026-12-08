-- Cinders Anniversary, the pure part (O925; aniversario.lua is the engine side, numbers in aniversario_config.lua, the date
-- in launch_config.lua through launch_core.lua; server/README.md "Cinders Anniversary (O925)"). No engine calls:
-- tests/aniversario_test.lua runs it under LuaJIT and Lua 5.3; tools/gold_faucets_model.lua reads the token gold.
--   A.brasilia(t, cfg)               {day = days since 1970, year, month, day of month, hour, min} of t on the game clock (Brasilia)
--   A.dayKey(t, cfg)                 yyyymmdd of t in Brasilia
--   A.anniversaryDay(cfg, launchCfg) {month, day} of the yearly day (dateOverride first, else the launch's), launch year; nil while open
--   A.window(cfg, launchCfg, t)      {open, year, startDay, endDay, startsAt, endsAt, isAnniversaryDay}: the window that holds t
--                                    (open), else the next one (open = false); nil while the launch is open (no date)
--   A.forceOf(text)                  "on" / "off" / "auto" -> the stored state (1, 2, 0), or nil
--   A.state(cfg, launchCfg, t, force) {open, year, endsAt, isAnniversaryDay}: the switch, then the forced state, else the window
--   A.ordinal(n, lang)               "1st" / "2nd" / "3rd" / "11th" (en), "1º" (pt-BR)
--   A.canGift(cfg, level, charDay, today, accountTaken)  true, or false and the reason ("level", "already", "account")
--   A.rollGift(cfg, big, rng)        {tokens, big, orbs = {{item, count}}}; rng(a, b) like math.random
--   A.cosmeticOf(cfg, year)          the cosmetics_config.lua key of the year's candle, or nil
--   A.offer(cfg, key, year)          the offer of a key ("cosmetic" = the year's candle), or nil
--   A.offers(cfg, year)              the shop rows: the year's candle first (when there is one), then cfg.shop
--   A.buyCheck(offer, tokens, owned) true, or false and the reason ("owned", "tokens")
--   A.tokensNow(cfg, held, tokenYear, year)  the tokens a character holds in the open window of `year` (0 from another year)
--   A.leftover(cfg, held, tokenYear, state)  tokens to turn into gold now: those of a year whose window is not open
--   A.tokenGold(cfg, tokens, level, hunting) the gold of leftover tokens (tokenGoldMinutes x the curve a token, whole coins)
--   A.bossDue(cfg, st, t, doneDay)   "warn" with the minutes, "start", or nil: the anniversary boss on the anniversary day
--   A.memoria(rows, isTesterName)    {first, level, guild} from the database rows, testers and staff left out
--   A.payload(cfg, st, info)         the client's state {on, y, end, left, wait, gift, big, tok, cos, own, price, offers, mem, near}
--   A.dynamicEntry(cfg, st)          the runtime event entry of events_schedule.lua while open
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not ChaosLaunch then
	local ok = pcall(dofile, "data/scripts/chaos/launch_core.lua")
	if not ok then
		dofile("server/data/scripts/chaos/launch_core.lua")
	end
end

if not (ChaosTimezone and ChaosTimezone.gameOffset) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

ChaosAniversarioCore = ChaosAniversarioCore or {}
local A = ChaosAniversarioCore
local L = ChaosLaunch

local floor = math.floor

-- seconds east of UTC: the game clock (timezone_config.lua through ChaosTimezone, Brasilia), or cfg.utcOffsetHours (tests)
local function offsetSeconds(cfg)
	if cfg and tonumber(cfg.utcOffsetHours) then
		return floor(tonumber(cfg.utcOffsetHours) * 3600)
	end
	return ChaosTimezone.gameOffset()
end

function A.brasilia(t, cfg)
	local s = floor(t) + offsetSeconds(cfg)
	local day = floor(s / 86400)
	local rest = s - day * 86400
	local y, m, d = L.civilFromDays(day)
	return {day = day, year = y, month = m, mday = d, hour = floor(rest / 3600), min = floor((rest % 3600) / 60)}
end

function A.dayKey(t, cfg)
	local b = A.brasilia(t, cfg)
	return b.year * 10000 + b.month * 100 + b.mday
end

local function isLeap(y)
	return (y % 4 == 0 and y % 100 ~= 0) or y % 400 == 0
end

function A.anniversaryDay(cfg, launchCfg)
	local y, m, d = L.parse((launchCfg or L.config()).launch)
	if not y then
		return nil
	end
	local o = cfg.dateOverride
	if type(o) == "table" and tonumber(o.month) and tonumber(o.day) then
		local om, od = floor(tonumber(o.month)), floor(tonumber(o.day))
		if om >= 1 and om <= 12 and od >= 1 and od <= 31 then
			m, d = om, od
		end
	end
	return {month = m, day = d, launchYear = y}
end

-- the first day (days since 1970) of the anniversary in year `y`; a day past the month's end moves back to its last day
local function startOf(ad, y)
	local d = ad.day
	if ad.month == 2 and d > 28 then
		d = isLeap(y) and 29 or 28
	end
	local last = ({31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31})[ad.month]
	if ad.month == 2 and isLeap(y) then
		last = 29
	end
	return L.daysFromCivil(y, ad.month, math.min(d, last))
end

function A.window(cfg, launchCfg, t)
	local ad = A.anniversaryDay(cfg, launchCfg)
	if not ad then
		return nil
	end
	local b = A.brasilia(t, cfg)
	local days = cfg.days or 7
	local off = offsetSeconds(cfg)
	local function make(y, open)
		local s = startOf(ad, y)
		return {open = open, year = y - ad.launchYear, startDay = s, endDay = s + days - 1,
			startsAt = s * 86400 - off, endsAt = (s + days) * 86400 - off, isAnniversaryDay = open and b.day == s}
	end
	for _, y in ipairs({b.year - 1, b.year}) do
		if y > ad.launchYear then
			local s = startOf(ad, y)
			if b.day >= s and b.day <= s + days - 1 then
				return make(y, true)
			end
		end
	end
	local y = math.max(b.year, ad.launchYear + 1)
	if startOf(ad, y) + days - 1 < b.day then
		y = y + 1
	end
	return make(y, false)
end

function A.forceOf(text)
	text = tostring(text or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
	if text == "on" or text == "open" then
		return 1
	elseif text == "off" or text == "shut" or text == "close" then
		return 2
	elseif text == "auto" or text == "date" then
		return 0
	end
	return nil
end

function A.state(cfg, launchCfg, t, force)
	if not cfg.enabled then
		return {open = false, year = 0}
	end
	local w = A.window(cfg, launchCfg, t)
	if force == 2 then
		return {open = false, year = w and w.year or 0, forced = true}
	end
	if force == 1 then
		if w and w.open then
			return {open = true, year = w.year, endsAt = w.endsAt, isAnniversaryDay = w.isAnniversaryDay, forced = true}
		end
		-- forced open outside the window: the year of the next window (year 1 while the launch is open), today counts as the day
		local b = A.brasilia(t, cfg)
		return {open = true, year = w and math.max(1, w.year) or 1, endsAt = (b.day + 1) * 86400 - offsetSeconds(cfg),
			isAnniversaryDay = true, forced = true}
	end
	if w and w.open then
		return {open = true, year = w.year, endsAt = w.endsAt, isAnniversaryDay = w.isAnniversaryDay}
	end
	return {open = false, year = w and w.year or 0, startsAt = w and w.startsAt or nil}
end

function A.ordinal(n, lang)
	n = floor(tonumber(n) or 0)
	if lang == "pt-BR" then
		return n .. "º"
	end
	local suffix = "th"
	local h = n % 100
	if h < 11 or h > 13 then
		local d = n % 10
		suffix = d == 1 and "st" or (d == 2 and "nd" or (d == 3 and "rd" or "th"))
	end
	return n .. suffix
end

function A.canGift(cfg, level, charDay, today, accountTaken)
	if (level or 0) < (cfg.gift.minLevel or 1) then
		return false, "level"
	end
	if charDay == today then
		return false, "already"
	end
	if (accountTaken or 0) >= (cfg.accountPerDay or 1) then
		return false, "account"
	end
	return true
end

function A.rollGift(cfg, big, rng)
	local g = big and cfg.gift.big or cfg.gift
	local out = {tokens = g.tokens or 0, big = big == true, orbs = {}}
	for _, o in ipairs(g.orbs or {}) do
		if (o.chance or 100) >= 100 or rng(1, 10000) <= (o.chance or 0) * 100 then
			out.orbs[#out.orbs + 1] = {item = o.item, count = o.count or 1}
		end
	end
	return out
end

function A.cosmeticOf(cfg, year)
	return (cfg.cosmetics or {})[tonumber(year) or -1]
end

function A.offers(cfg, year)
	local out = {}
	local key = A.cosmeticOf(cfg, year)
	if key then
		out[#out + 1] = {key = "cosmetic", kind = "cosmetic", cosmetic = key, price = cfg.cosmeticPrice}
	end
	for _, o in ipairs(cfg.shop or {}) do
		out[#out + 1] = {key = o.key, kind = "items", items = o.items, price = o.price, name = o.name}
	end
	return out
end

function A.offer(cfg, key, year)
	for _, o in ipairs(A.offers(cfg, year)) do
		if o.key == key then
			return o
		end
	end
	return nil
end

function A.buyCheck(offer, tokens, owned)
	if offer.kind == "cosmetic" and owned then
		return false, "owned"
	end
	if (tokens or 0) < offer.price then
		return false, "tokens"
	end
	return true
end

local function count(v)
	v = tonumber(v) or 0
	return v > 0 and floor(v) or 0
end

function A.tokensNow(cfg, held, tokenYear, year)
	if tonumber(tokenYear) ~= tonumber(year) then
		return 0
	end
	return count(held)
end

function A.leftover(cfg, held, tokenYear, st)
	held = count(held)
	if held == 0 then
		return 0
	end
	if st and st.open and tonumber(tokenYear) == tonumber(st.year) then
		return 0
	end
	return held
end

local function lerp(points, x)
	if x <= points[1][1] then
		return points[1][2]
	end
	for i = 2, #points do
		local a, b = points[i - 1], points[i]
		if x <= b[1] then
			return a[2] + (b[2] - a[2]) * (x - a[1]) / (b[1] - a[1])
		end
	end
	return points[#points][2]
end
A.lerp = lerp

function A.tokenGold(cfg, tokens, level, hunting)
	return floor(count(tokens) * (cfg.tokenGoldMinutes or 0) / 60 * lerp(hunting, level or 1) + 0.5)
end

-- the anniversary boss: only on the anniversary day; "warn" at the warnMinutes before the hour (once per minute mark the
-- tick passes), "start" from the hour until graceMinutes after it, nil once called (doneDay = today) or on other days
function A.bossDue(cfg, st, t, doneDay)
	if not (st and st.open and st.isAnniversaryDay) then
		return nil
	end
	local b = A.brasilia(t, cfg)
	local today = b.year * 10000 + b.month * 100 + b.mday
	if doneDay == today then
		return nil
	end
	local now = b.hour * 60 + b.min
	local at = cfg.boss.hour * 60 + cfg.boss.minute
	if now >= at and now <= at + (cfg.boss.graceMinutes or 0) then
		return "start", today
	end
	for _, w in ipairs(cfg.boss.warnMinutes or {}) do
		if now == at - w then
			return "warn", w
		end
	end
	return nil
end

-- rows = {first = {{name, group, tester}}, level = {{name, level, group, tester}}, guild = {{name, total, anyTester}}}, each
-- in the order the database gave (first by id, level by level, guild by total); the first row that is a player wins
function A.memoria(rows, isTesterName, guildPrefix)
	rows = rows or {}
	local function player(r)
		return r and not r.tester and (tonumber(r.group) or 1) <= 1 and not (isTesterName and isTesterName(r.name))
	end
	local out = {}
	for _, r in ipairs(rows.first or {}) do
		if player(r) then
			out.first = {name = r.name}
			break
		end
	end
	for _, r in ipairs(rows.level or {}) do
		if player(r) then
			out.level = {name = r.name, level = floor(tonumber(r.level) or 0)}
			break
		end
	end
	for _, r in ipairs(rows.guild or {}) do
		local prefixed = guildPrefix and type(r.name) == "string" and r.name:sub(1, #guildPrefix) == guildPrefix
		if not r.anyTester and not prefixed then
			out.guild = {name = r.name, total = floor(tonumber(r.total) or 0)}
			break
		end
	end
	return out
end

-- info = {today, now, giftDay, tokens, owned, near, memoria}; left = seconds to the end (the client counts down from it)
function A.payload(cfg, st, info)
	info = info or {}
	if not (st and st.open) then
		local wait = (info.now and st and st.startsAt) and math.max(0, floor(st.startsAt - info.now)) or nil
		return {on = false, y = st and st.year or 0, start = st and st.startsAt or nil, wait = wait}
	end
	local key = A.cosmeticOf(cfg, st.year)
	local offers = {}
	for _, o in ipairs(A.offers(cfg, st.year)) do
		offers[#offers + 1] = {k = o.key, p = o.price, n = o.name}
	end
	local mem = info.memoria or {}
	local left = (info.now and st.endsAt) and math.max(0, floor(st.endsAt - info.now)) or nil
	return {on = true, y = st.year, ["end"] = st.endsAt, left = left, gift = info.giftDay ~= info.today, big = st.isAnniversaryDay == true,
		tok = count(info.tokens), cos = key, own = info.owned == true, price = cfg.cosmeticPrice, offers = offers,
		near = info.near == true,
		mem = {first = mem.first and mem.first.name or nil, lvl = mem.level and mem.level.name or nil,
			lv = mem.level and mem.level.level or nil, guild = mem.guild and mem.guild.name or nil},
		bossAt = string.format("%02d:%02d", cfg.boss.hour, cfg.boss.minute)}
end

function A.dynamicEntry(cfg, st)
	if not (st and st.open) then
		return nil
	end
	return {id = "aniversario", name = cfg.calendar.name, description = cfg.calendar.description, untilTime = st.endsAt}
end

return A
