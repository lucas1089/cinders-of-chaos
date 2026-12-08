-- The Ember Carnival, the pure part (O923; carnaval.lua is the engine side, numbers in carnaval_config.lua; server/README.md
-- "Ember Carnival (O923)"). No engine calls: tests/carnaval_test.lua runs it under LuaJIT and Lua 5.3, and
-- tools/gold_faucets_model.lua reads the gift and the expiry gold. Every clock is the game clock (Brasilia
-- wall time, ChaosTimezone.gameOffset of timezone_core.lua, UTC-3; cfg.utcOffsetMinutes overrides it in a test): the
-- dates are computed from civil days, never from the machine's zone.
--   K.daysFromCivil(y, m, d) / K.civilFromDays(n)   days since 1970-01-01 and back (proleptic Gregorian)
--   K.tuesday(year)               y, m, d of Carnival Tuesday: Easter Sunday (ChaosEaster.date) minus 47 days
--   K.windowOf(cfg, year)         start and end unix time of that year's window (Friday 00:00 to Ash Wednesday 14:00 local)
--   K.localTime(cfg, t)           os.date("!*t") of t in the event's zone
--   K.season(cfg, t)              the local year of t (the season of confete earned at t)
--   K.inWindow(cfg, t)            t is inside its year's window
--   K.windowRange(cfg, t)         the window holding t, else the next one
--   K.forceOf(text)               "on" / "off" / "auto" -> 1, 2, 0, or nil
--   K.isOpen(cfg, t, force)       cfg.enabled, then the forced state, else the window
--   K.dayKey(cfg, t)              yyyymmdd of t in the zone
--   K.paradeAt(cfg, t)            the unix time of the parade on the local day of t
--   K.nextParade(cfg, t, untilT)  the next parade start at or after t (not after untilT), or nil
--   K.paradeDue(cfg, t, lastDay)  the parade of today should start now (and has not run today): true and today's key
--   K.paradeWarn(cfg, t)          t is in the warnMinutes before today's parade
--   K.route(cfg, origin, walkable)  the tiles of the parade from a temple: waypoints joined tile by tile, unwalkable skipped
--   K.columnAt(cfg, route, step)  the tile of each reveler of the column at a step (nil while not out yet)
--   K.winners(cfg, seen, steps, nearEnd)  the players that followed far enough and stand at the end
--   K.canGift(cfg, level, charDay, today)  true, or false and the reason ("level", "already")
--   K.lerp(points, x) / K.giftGold(cfg, level, hunting) / K.expiryGold(cfg, count, level, hunting)
--   K.shouldExpire(cfg, count, season, t, open)  leftover confete of a season whose window has ended
--   K.bandOf(cfg, level)          the index of the hunt band holding a pool level, or nil
--   K.mayReplace(cfg, state, info, roll)  a natural respawn becomes a reveler: the band index, or nil and the reason
--   K.cellOf(cfg, pos)            the key of the spawn cell of a position
--   K.sharers(cfg, damageMap)     the creature ids with at least confete.minShare of the damage
--   K.offer(cfg, key) / K.buyCheck(offer, confete, owned)
--   K.state(cfg, t, open, info)   the client's state message (opcode cfg.opcode, action "state")
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not ChaosEaster then
	dofile("data/lib/chaos_easter.lua")
end

ChaosCarnavalCore = ChaosCarnavalCore or {}
local K = ChaosCarnavalCore

local floor, ceil, abs = math.floor, math.ceil, math.abs

-- ------------------------------------------------------------------ the calendar
-- Howard Hinnant's days_from_civil: exact for every Gregorian date, no zone involved
function K.daysFromCivil(y, m, d)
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

function K.civilFromDays(z)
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

function K.tuesday(year)
	local em, ed = ChaosEaster.date(year)
	return K.civilFromDays(K.daysFromCivil(year, em, ed) - 47)
end

local function offset(cfg)
	if cfg.utcOffsetMinutes then
		return cfg.utcOffsetMinutes * 60
	end
	if ChaosTimezone and ChaosTimezone.gameOffset then
		return ChaosTimezone.gameOffset()
	end
	return -180 * 60
end
K.offset = offset

-- the unix time of a local clock time `days` days after the local date y-m-d
local function at(cfg, y, m, d, days, hour, minute)
	return (K.daysFromCivil(y, m, d) + (days or 0)) * 86400 + (hour or 0) * 3600 + (minute or 0) * 60 - offset(cfg)
end

function K.windowOf(cfg, year)
	local y, m, d = K.tuesday(year)
	local w = cfg.window
	return at(cfg, y, m, d, w.startDays, w.startHour, 0), at(cfg, y, m, d, w.endDays, w.endHour, 0)
end

function K.localTime(cfg, t)
	return os.date("!*t", floor(t + offset(cfg)))
end

function K.season(cfg, t)
	return K.localTime(cfg, t).year
end

function K.inWindow(cfg, t)
	local s, e = K.windowOf(cfg, K.season(cfg, t))
	return t >= s and t < e
end

function K.windowRange(cfg, t)
	local year = K.season(cfg, t)
	local s, e = K.windowOf(cfg, year)
	if t < e then
		return s, e
	end
	return K.windowOf(cfg, year + 1)
end

function K.forceOf(text)
	text = tostring(text or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
	if text == "on" or text == "open" then
		return 1
	elseif text == "off" or text == "shut" or text == "close" then
		return 2
	elseif text == "auto" or text == "window" then
		return 0
	end
	return nil
end

function K.isOpen(cfg, t, force)
	if not cfg.enabled then
		return false
	end
	if force == 1 then
		return true
	elseif force == 2 then
		return false
	end
	return K.inWindow(cfg, t)
end

function K.dayKey(cfg, t)
	local d = K.localTime(cfg, t)
	return d.year * 10000 + d.month * 100 + d.day
end

-- ------------------------------------------------------------------ the parade clock
function K.paradeAt(cfg, t)
	local d = K.localTime(cfg, t)
	return at(cfg, d.year, d.month, d.day, 0, cfg.parade.hour, cfg.parade.minute or 0)
end

function K.nextParade(cfg, t, untilT)
	local p = K.paradeAt(cfg, t)
	if p < t then
		p = p + 86400
	end
	if untilT and p > untilT then
		return nil
	end
	return p
end

function K.paradeDue(cfg, t, lastDay)
	local p = K.paradeAt(cfg, t)
	local today = K.dayKey(cfg, t)
	if t >= p and t < p + (cfg.parade.slackSeconds or 600) and lastDay ~= today then
		return true, today
	end
	return false, today
end

-- the warning: true while t is in the warnMinutes before today's parade (the engine warns once a day)
function K.paradeWarn(cfg, t)
	local w = (cfg.parade.warnMinutes or 0) * 60
	if w <= 0 then
		return false
	end
	local p = K.paradeAt(cfg, t)
	return t >= p - w and t < p
end

-- ------------------------------------------------------------------ the parade route
local function sign(n)
	return n > 0 and 1 or (n < 0 and -1 or 0)
end

-- origin: the temple {x, y, z}; walkable(x, y, z) -> true when a reveler may stand there
function K.route(cfg, origin, walkable)
	local out, seen = {}, {}
	local function add(x, y)
		local key = x .. ":" .. y
		if walkable(x, y, origin.z) then
			out[#out + 1] = {x = x, y = y, z = origin.z}
		end
		seen[key] = true
	end
	local wp = cfg.parade.waypoints or {}
	if #wp == 0 then
		return out
	end
	local x, y = origin.x + wp[1][1], origin.y + wp[1][2]
	add(x, y)
	for i = 2, #wp do
		local tx, ty = origin.x + wp[i][1], origin.y + wp[i][2]
		-- along x first, then along y: tile by tile, no diagonal step
		while x ~= tx do
			x = x + sign(tx - x)
			add(x, y)
		end
		while y ~= ty do
			y = y + sign(ty - y)
			add(x, y)
		end
	end
	return out
end

-- the head stands on route[step]; reveler i trails it by (i - 1) * (gap + 1) tiles
function K.columnAt(cfg, route, step)
	local out = {}
	local size, gap = cfg.parade.size or 1, cfg.parade.gap or 1
	for i = 1, size do
		local s = step - (i - 1) * (gap + 1)
		out[i] = (s >= 1 and s <= #route) and route[s] or nil
	end
	return out
end

function K.near(a, b, radius)
	return a.z == b.z and abs(a.x - b.x) <= radius and abs(a.y - b.y) <= radius
end

-- seen: player id -> steps near the head; steps: the route's length; nearEnd: player id -> true at the end tile
function K.winners(cfg, seen, steps, nearEnd)
	local need = math.max(1, ceil(steps * (cfg.parade.followShare or 0.6)))
	local out = {}
	for id, n in pairs(seen or {}) do
		if n >= need and nearEnd[id] then
			out[#out + 1] = id
		end
	end
	table.sort(out)
	return out, need
end

function K.canGift(cfg, level, charDay, today)
	if (level or 0) < (cfg.parade.minLevel or 1) then
		return false, "level"
	end
	if charDay == today then
		return false, "already"
	end
	return true
end

-- ------------------------------------------------------------------ gold
function K.lerp(points, x)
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

function K.giftGold(cfg, level, hunting)
	return floor(K.lerp(hunting, level) * (cfg.gift.goldHours or 0) + 0.5)
end

function K.expiryGold(cfg, count, level, hunting)
	if (count or 0) <= 0 then
		return 0
	end
	return floor(count * K.lerp(hunting, level) * (cfg.expiry.goldPerConfeteHours or 0) + 0.5)
end

-- the confete of `season` is due to turn into gold: some is held, that season's window has ended, and it is not the
-- season running now (confete of a gamemaster's forced opening after the window turns when the opening ends; confete of
-- an opening before the window waits for the window's end)
function K.shouldExpire(cfg, count, season, t, open)
	if (count or 0) <= 0 then
		return false
	end
	season = tonumber(season) or 0
	if open and season == K.season(cfg, t) then
		return false
	end
	if season <= 0 then
		return not open
	end
	local _, e = K.windowOf(cfg, season)
	return t >= e
end

-- ------------------------------------------------------------------ the revelers
function K.bandOf(cfg, level)
	level = tonumber(level) or 0
	for i, b in ipairs(cfg.bands or {}) do
		if level >= b.from and level <= b.to then
			return i
		end
	end
	return nil
end

function K.cellOf(cfg, pos)
	local c = (cfg.spawn and cfg.spawn.cell) or 64
	return floor(pos.x / c) .. ":" .. floor(pos.y / c) .. ":" .. pos.z
end

-- info: {natural, startup, summon, boss, reveler, poolLevel, pos}; state: {alive, cells}; roll: 1 hits
function K.mayReplace(cfg, state, info, roll)
	local s = cfg.spawn or {}
	if not info.natural or info.startup then
		return nil, "not natural"
	end
	if info.summon or info.boss then
		return nil, "summon or boss"
	end
	if info.reveler then
		return nil, "reveler"
	end
	if (tonumber(info.poolLevel) or 0) < (s.minLevel or 1) then
		return nil, "no pool level"
	end
	local band = K.bandOf(cfg, info.poolLevel)
	if not band then
		return nil, "no band"
	end
	if (state.alive or 0) >= (s.maxAlive or 0) then
		return nil, "max alive"
	end
	if ((state.cells or {})[K.cellOf(cfg, info.pos)] or 0) >= (s.perCell or 1) then
		return nil, "cell"
	end
	if roll ~= 1 then
		return nil, "miss"
	end
	return band
end

-- damageMap: creature id -> {total = n} (Creature:getDamageMap)
function K.sharers(cfg, damageMap)
	local sum = 0
	for _, v in pairs(damageMap or {}) do
		sum = sum + math.max(0, tonumber(type(v) == "table" and v.total or v) or 0)
	end
	local out = {}
	if sum <= 0 then
		return out
	end
	for id, v in pairs(damageMap) do
		local d = math.max(0, tonumber(type(v) == "table" and v.total or v) or 0)
		if d / sum >= (cfg.confete.minShare or 0) then
			out[#out + 1] = id
		end
	end
	table.sort(out)
	return out
end

-- ------------------------------------------------------------------ the shop
function K.offer(cfg, key)
	for _, o in ipairs(cfg.shop or {}) do
		if o.key == key then
			return o
		end
	end
	return nil
end

function K.buyCheck(offer, confete, owned)
	if offer.kind == "cosmetic" and owned then
		return false, "owned"
	end
	if (confete or 0) < offer.price then
		return false, "confete"
	end
	return true
end

-- the client's state. info: {confete, fireworks, giftTaken, near, owned = {key = true}}
function K.state(cfg, t, open, info)
	info = info or {}
	local s, e = K.windowRange(cfg, t)
	local shop = {}
	for _, o in ipairs(cfg.shop or {}) do
		local row = {k = o.key, p = o.price, kind = o.kind}
		if o.kind == "items" and o.items[1] then
			row.id, row.c = o.items[1][1], o.items[1][2]
		elseif o.kind == "fireworks" then
			row.c = o.charges
		end
		if info.owned and info.owned[o.key] then
			row.own = true
		end
		shop[#shop + 1] = row
	end
	return {open = open == true, from = s, to = e, now = t, c = info.confete or 0, f = info.fireworks or 0,
		next = open and K.nextParade(cfg, t, e) or nil, gift = info.giftTaken == true, near = info.near == true,
		h = cfg.parade.hour, m = cfg.parade.minute or 0, shop = shop}
end

return K
