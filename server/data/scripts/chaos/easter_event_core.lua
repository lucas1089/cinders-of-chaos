-- Ember Easter, the pure part (O924; easter_event.lua is the engine side, numbers in easter_event_config.lua; server/README.md
-- "Ember Easter (O924)"). No engine calls: tests/easter_event_test.lua runs it under LuaJIT and Lua 5.3;
-- tools/gold_faucets_model.lua reads the gift and left-over gold.
--   E.civilDays(y, m, d)             days since 1970-01-01 of a calendar date (no time zone involved)
--   E.localParts(cfg, t)             {year, month, day, hour, min} of time t on the game clock (Brasilia, timezone_core.lua
--                                    ChaosTimezone.gameOffsetMinutes; cfg.utcOffsetMinutes set by hand wins, for a test)
--   E.dayKey(cfg, t)                 yyyymmdd of time t on that clock
--   E.windowOf(cfg, year)            start and end time (inclusive) of the year's window: Easter - daysBefore 00:00 to
--                                    Easter + daysAfter 23:59:59, local
--   E.inWindow(cfg, t)               t inside its year's window
--   E.forceOf(text)                  "on" / "off" / "auto" -> 1, 2, 0, or nil
--   E.isOpen(cfg, t, force)          enabled, then the forced state, else the window
--   E.lastEndedYear(cfg, t)          the year of the last window that ended before t (this year or the one before)
--   E.lerp(points, x)                linear between {x, y} points, flat beyond (the hunt gold curve)
--   E.dropChance(cfg, poolLevel)     percent chance of an ember egg from a kill at that pool level
--   E.dropRoll(cfg, info, roll)      true when a kill drops an egg (info {level, poolLevel, summon, boss, count, sameDay});
--                                    else false and the reason; roll: 1..1000000
--   E.todaySpots(cfg, day)           the hidden egg spots of a day: {{id, town, dx, dy}}; id = the spot's index in the list
--   E.canFind(cfg, level, findDay, findCount, today, takenBy)  true, or false and "level" / "taken" / "cap"
--   E.giftGold(cfg, level, hunting)  the bank gold of a hidden egg's gift
--   E.rollGift(cfg, level, hunting, rng)  {eggs, gold, orbs = {{item, count}}}
--   E.bossBand(cfg, level)           the boss band that holds a level, or nil
--   E.bossClock(cfg, t, doneDay)     "announce" / "spawn" / nil at time t (doneDay: the day the boss came already)
--   E.pickBand(cfg, rng)             a boss band (index, band)
--   E.huntsOf(band, hunts)           the hunts (ChaosHuntTeleports.ports rows {i, n, l = {lo, hi}, a}) overlapping a band
--   E.offer(cfg, key)                the shop offer of a key, or nil
--   E.buyCheck(offer, eggs, owned)   true, or false and "eggs" / "owned"
--   E.rollBox(cfg, rng, owns)        one basket outcome: {kind, items | eggs | cosmetic}; owns(key) -> owned
--   E.leftoverGold(cfg, eggs, level, hunting)  the bank gold of left-over eggs
--   E.state(cfg, s)                  the client's window state from the server's facts (opcode action "state")
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not ChaosEaster then
	dofile("data/lib/chaos_easter.lua")
end
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

ChaosEasterEventCore = ChaosEasterEventCore or {}
local E = ChaosEasterEventCore

local floor = math.floor

-- days from civil (Howard Hinnant's algorithm): exact for every Gregorian date, independent of the host's time zone
function E.civilDays(y, m, d)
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

-- seconds east of UTC of the game clock (ChaosTimezone, timezone_config.lua offsetMinutes)
local function offsetSeconds(cfg)
	if type(cfg.utcOffsetMinutes) == "number" then
		return cfg.utcOffsetMinutes * 60
	end
	return ChaosTimezone.gameOffset()
end

function E.localParts(cfg, t)
	local d = os.date("!*t", floor(t + offsetSeconds(cfg)))
	return {year = d.year, month = d.month, day = d.day, hour = d.hour, min = d.min}
end

function E.dayKey(cfg, t)
	local p = E.localParts(cfg, t)
	return p.year * 10000 + p.month * 100 + p.day
end

function E.windowOf(cfg, year)
	local m, d = ChaosEaster.date(year)
	local easter = E.civilDays(year, m, d) * 86400 - offsetSeconds(cfg) -- local midnight of Easter Sunday, in UTC
	local w = cfg.window or {}
	return easter - (w.daysBefore or 7) * 86400, easter + ((w.daysAfter or 7) + 1) * 86400 - 1
end

function E.inWindow(cfg, t)
	local s, e = E.windowOf(cfg, E.localParts(cfg, t).year)
	return t >= s and t <= e
end

function E.forceOf(text)
	text = tostring(text or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
	if text == "on" or text == "open" or text == "ligar" then
		return 1
	elseif text == "off" or text == "shut" or text == "close" or text == "desligar" then
		return 2
	elseif text == "auto" or text == "window" then
		return 0
	end
	return nil
end

function E.isOpen(cfg, t, force)
	if not cfg.enabled then
		return false
	end
	if force == 1 then
		return true
	elseif force == 2 then
		return false
	end
	return E.inWindow(cfg, t)
end

function E.lastEndedYear(cfg, t)
	local y = E.localParts(cfg, t).year
	local _, e = E.windowOf(cfg, y)
	if t > e then
		return y
	end
	return y - 1
end

function E.lerp(points, x)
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

function E.dropChance(cfg, poolLevel)
	poolLevel = tonumber(poolLevel) or 0
	local bands = cfg.drop.bands
	for _, b in ipairs(bands) do
		if poolLevel <= b.to then
			return b.chance
		end
	end
	return bands[#bands].chance
end

function E.dropRoll(cfg, info, roll)
	local d = cfg.drop
	if info.summon or info.boss then
		return false, "summon or boss"
	end
	if (tonumber(info.poolLevel) or 0) <= 0 then
		return false, "no hunt monster"
	end
	if (info.level or 0) < (d.minLevel or 1) then
		return false, "level"
	end
	if info.sameDay and (info.count or 0) >= d.dailyCap then
		return false, "cap"
	end
	if roll > floor(E.dropChance(cfg, info.poolLevel) * 10000 + 0.5) then
		return false, "miss"
	end
	return true
end

function E.todaySpots(cfg, day)
	local out = {}
	local id = 0
	local turn = floor(E.civilDays(floor(day / 10000), floor(day / 100) % 100, day % 100))
	for _, town in ipairs(cfg.hunt.towns) do
		local n = #town.spots
		local take = math.min(cfg.hunt.perTown or n, n)
		for k = 0, take - 1 do
			local i = ((turn * take + k) % n) + 1
			out[#out + 1] = {id = id + i, town = town.town, dx = town.spots[i][1], dy = town.spots[i][2]}
		end
		id = id + n
	end
	return out
end

function E.canFind(cfg, level, findDay, findCount, today, takenBy)
	if (level or 0) < (cfg.hunt.minLevel or 1) then
		return false, "level"
	end
	if takenBy then
		return false, "taken"
	end
	if findDay == today and (findCount or 0) >= (cfg.hunt.perDay or 1) then
		return false, "cap"
	end
	return true
end

function E.giftGold(cfg, level, hunting)
	return floor(E.lerp(hunting, level) * (cfg.hunt.gift.goldHours or 0) + 0.5)
end

function E.rollGift(cfg, level, hunting, rng)
	local g = cfg.hunt.gift
	local out = {eggs = g.eggs or 0, gold = E.giftGold(cfg, level, hunting), orbs = {}}
	for _, o in ipairs(g.orbs or {}) do
		if (o.chance or 100) >= 100 or rng(1, 10000) <= (o.chance or 0) * 100 then
			out.orbs[#out.orbs + 1] = {item = o.item, count = o.count or 1}
		end
	end
	return out
end

function E.bossBand(cfg, level)
	level = tonumber(level) or 0
	for i, b in ipairs(cfg.boss.bands) do
		if level >= b.from and level <= b.to then
			return b, i
		end
	end
	return nil
end

function E.bossClock(cfg, t, doneDay)
	local p = E.localParts(cfg, t)
	local today = p.year * 10000 + p.month * 100 + p.day
	if doneDay == today then
		return nil
	end
	local b = cfg.boss
	local now = p.hour * 60 + p.min
	local at = b.hour * 60 + b.minute
	if now >= at and now < at + (b.stayMinutes or 30) then
		return "spawn"
	elseif now >= at - (b.announceMinutes or 10) and now < at then
		return "announce"
	end
	return nil
end

function E.pickBand(cfg, rng)
	local i = rng(1, #cfg.boss.bands)
	return i, cfg.boss.bands[i]
end

function E.huntsOf(band, hunts)
	local out = {}
	for _, h in ipairs(hunts or {}) do
		local l = h.l
		if type(l) == "table" and type(h.a) == "table" and l[1] <= band.to and (l[2] == 0 or l[2] >= band.from) then
			out[#out + 1] = h
		end
	end
	return out
end

function E.offer(cfg, key)
	for _, o in ipairs(cfg.shop or {}) do
		if o.key == key then
			return o
		end
	end
	return nil
end

function E.buyCheck(offer, eggs, owned)
	if offer.kind == "cosmetic" and owned then
		return false, "owned"
	end
	if (eggs or 0) < offer.price then
		return false, "eggs"
	end
	return true
end

function E.rollBox(cfg, rng, owns)
	local sum = 0
	for _, b in ipairs(cfg.box) do
		sum = sum + b.weight
	end
	local r = rng(1, sum)
	local pick
	for _, b in ipairs(cfg.box) do
		r = r - b.weight
		if r <= 0 then
			pick = b
			break
		end
	end
	pick = pick or cfg.box[#cfg.box]
	if pick.kind == "items" then
		return {kind = "items", items = pick.items}
	elseif pick.kind == "eggs" then
		return {kind = "eggs", eggs = pick.eggs}
	end
	local free = {}
	for _, o in ipairs(cfg.shop) do
		if o.kind == "cosmetic" and not owns(o.cosmetic) then
			free[#free + 1] = o
		end
	end
	if #free == 0 then
		return {kind = "eggs", eggs = cfg.boxFallbackEggs or 0}
	end
	local o = free[rng(1, #free)]
	return {kind = "cosmetic", cosmetic = o.cosmetic, offer = o}
end

function E.leftoverGold(cfg, eggs, level, hunting)
	return floor((eggs or 0) * E.lerp(hunting, level) * (cfg.leftover.goldHours or 0) + 0.5)
end

-- the window for the client: short keys (opcode payloads stay small). s: {t, eggs, dropCount, findCount, open, boss =
-- {at, name, from, to} or nil, owned = {key = true}}
function E.state(cfg, s)
	local y = E.localParts(cfg, s.t).year
	local from, to = E.windowOf(cfg, y)
	if s.t > to then
		from, to = E.windowOf(cfg, y + 1)
	end
	local a, b = E.localParts(cfg, from), E.localParts(cfg, to)
	local offers = {}
	for _, o in ipairs(cfg.shop) do
		offers[#offers + 1] = {k = o.key, p = o.price, o = (o.kind == "cosmetic" and s.owned and s.owned[o.cosmetic]) and 1 or 0,
			id = o.items and o.items[1][1] or 0, c = o.items and o.items[1][2] or 0}
	end
	local out = {
		o = s.open and 1 or 0,
		w = {a.day, a.month, b.day, b.month, a.year},
		e = s.eggs or 0,
		d = s.dropCount or 0, dm = cfg.drop.dailyCap,
		f = s.findCount or 0, fm = cfg.hunt.perDay,
		h = cfg.boss.hour, mi = cfg.boss.minute,
		of = offers
	}
	if s.boss then
		out.b = {n = s.boss.name, l1 = s.boss.from, l2 = s.boss.to, st = s.boss.stage}
	end
	return out
end

return E
