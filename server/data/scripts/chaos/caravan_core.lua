-- Caravans (O1353): the pure rules, no engine call (tests/caravan_test.lua). Numbers: caravan_config.lua. `idx` is the index
-- of the campaign data (campaign_core.lua K.index). Lua 5.1 / LuaJIT and 5.3.
--   K.cityAt(cfg, idx, pos)                the number of the campaign city a place belongs to, or nil
--   K.road(idx, a, b)                      {tiles, stops, acts}: the road between two cities over the act passages, or nil
--   K.offers(cfg, idx, city, day)          the cargos of a city and day: {{to, size, tiles, secs, level}}, the same for everyone
--   K.pay(cfg, hunting, offer, level)      the gold of an offer at a level
--   K.refusal(cfg, offer, c)               why a character may not take it: a message key and its value, or nil
--   K.early(cfg, secs, elapsed)            an arrival no walk makes
--   K.jumped(cfg, from, to, seconds)       the way between two looks was no walk
--   K.lost(cfg, now, seen, startedAt)      away for too long
--   K.monsters(cfg, hunt, level)           the names an ambush may take
ChaosCaravanCore = ChaosCaravanCore or {}
local K = ChaosCaravanCore

local floor, max, min, abs = math.floor, math.max, math.min, math.abs

function K.dist(a, b)
	return max(abs(a.x - b.x), abs(a.y - b.y))
end

function K.cityAt(cfg, idx, pos)
	local best, at
	for i, c in ipairs(idx and idx.cities or {}) do
		local d = c.temple and K.dist(c.temple, pos)
		if d and d <= cfg.cityRange and abs(c.temple.z - pos.z) <= 2 and (not best or d < best) then
			best, at = d, i
		end
	end
	return at
end

-- the place a cargo is brought to: the broker of the city, else its temple
function K.place(idx, city)
	local c = idx.cities[city]
	for _, n in ipairs(idx.npcs or {}) do
		if n.kind == "broker" and n.city == c.id then
			return n.pos
		end
	end
	return c.temple
end

function K.road(idx, a, b)
	local from, to = idx.cities[a], idx.cities[b]
	local one, two = from and idx.actById[from.act], to and idx.actById[to.act]
	if a == b or not one or not two or not from.temple or not to.temple then
		return nil
	end
	local passage = {}
	for _, e in ipairs(idx.entries or {}) do
		passage[e.act] = e.at
	end
	local road = {tiles = 0, stops = {}, acts = {}}
	local step = two.index >= one.index and 1 or -1
	for i = one.index, two.index, step do
		road.acts[#road.acts + 1] = idx.acts[i]
		if i ~= two.index then
			-- the passage into act n is the entry of n, whatever way it is crossed
			local at = passage[idx.acts[step == 1 and i + 1 or i].id]
			if not at then
				return nil
			end
			road.stops[#road.stops + 1] = at
		end
	end
	local p = from.temple
	for _, s in ipairs(road.stops) do
		road.tiles = road.tiles + K.dist(p, s)
		p = s
	end
	road.tiles = road.tiles + K.dist(p, to.temple)
	road.stops[#road.stops + 1] = K.place(idx, b)
	return road
end

-- the lowest level a road is meant for: the first hunt of its hardest act
function K.roadLevel(road)
	local level = 1
	for _, act in ipairs(road.acts) do
		local low
		for _, z in ipairs(act.zones) do
			low = low and min(low, z.level[1]) or z.level[1]
		end
		level = max(level, low or 1)
	end
	return level
end

-- a number from three, the same in every Lua
local function mix(a, b, c)
	local h = 17
	for _, v in ipairs({a, b, c}) do
		h = (h * 31 + v) % 1000003
		h = (h * h + 7919) % 1000003 -- squared: a plain sum gives neighbours the same order every day
	end
	return h
end

function K.secs(cfg, tiles)
	return floor(tiles * cfg.wind / cfg.pace + 0.5)
end

function K.offers(cfg, idx, city, day)
	local out = {}
	for to = 1, #(idx and idx.cities or {}) do
		local road = K.road(idx, city, to)
		if road and road.tiles <= cfg.maxTiles then
			out[#out + 1] = {to = to, tiles = road.tiles, secs = K.secs(cfg, road.tiles), level = K.roadLevel(road),
				size = mix(day, city, to) % #cfg.sizes + 1, draw = mix(day + 7, to, city)}
		end
	end
	table.sort(out, function(a, b)
		if a.draw ~= b.draw then
			return a.draw < b.draw
		end
		return a.to < b.to
	end)
	while #out > cfg.offers do
		out[#out] = nil
	end
	table.sort(out, function(a, b) return a.to < b.to end)
	return out
end

-- the hunting gold an hour at a level: linear between the points, flat beyond
function K.curve(points, level)
	if level <= points[1][1] then
		return points[1][2]
	end
	for i = 2, #points do
		local a, b = points[i - 1], points[i]
		if level <= b[1] then
			return a[2] + (b[2] - a[2]) * (level - a[1]) / (b[1] - a[1])
		end
	end
	return points[#points][2]
end

function K.pay(cfg, hunting, offer, level)
	return max(10, floor(K.curve(hunting, level) * offer.secs / 3600 * cfg.sizes[offer.size].share / 10) * 10)
end

-- c: {level, paid, taken, open = fn(act) -> ok, boss}
function K.refusal(cfg, offer, acts, c)
	if c.paid >= cfg.paidPerDay then
		return "dayPaid", cfg.paidPerDay
	end
	if c.taken >= cfg.takenPerDay then
		return "dayTaken", cfg.takenPerDay
	end
	if c.level < offer.level then
		return "level", offer.level
	end
	for _, act in ipairs(acts) do
		local ok, boss = c.open(act)
		if not ok then
			return "sealed", boss or "?"
		end
	end
	return nil
end

function K.early(cfg, secs, elapsed)
	return elapsed < secs * cfg.minShare
end

function K.jumped(cfg, from, to, seconds)
	return abs(from.z - to.z) > cfg.floors or K.dist(from, to) > cfg.slack + cfg.speed * max(0, seconds)
end

function K.lost(cfg, now, seen, startedAt)
	return now - max(seen, startedAt or 0) > cfg.graceSec
end

-- the stop a walker goes to next: a passage it came near is behind it
function K.leg(cfg, road, leg, pos)
	leg = max(1, min(leg, #road.stops))
	if leg < #road.stops and K.dist(road.stops[leg], pos) <= cfg.legRange then
		leg = leg + 1
	end
	return leg
end

function K.monsters(cfg, hunt, level)
	local a, out = cfg.ambush, {}
	local function take(lo, hi)
		for _, m in ipairs(hunt) do
			-- health against experience keeps the odd ones out (a level 8 row with 20,000 health)
			if m.level >= lo and m.level <= hi and m.spawns >= a.minSpawns and m.exp > 0 and (m.look or 0) > 0
				and m.health <= max(200, m.exp * 10) then
				out[#out + 1] = m.name
			end
		end
	end
	take(level * a.level[1], level * a.level[2])
	if #out == 0 then -- a level above the last hunt monster: the strongest there are
		local top = 0
		for _, m in ipairs(hunt) do
			top = m.level <= level and max(top, m.level) or top
		end
		take(top * a.level[1], top)
	end
	return out
end

-- the offsets of the tiles round a character between two distances
function K.ring(lo, hi)
	local out = {}
	for dx = -hi, hi do
		for dy = -hi, hi do
			if max(abs(dx), abs(dy)) >= lo then
				out[#out + 1] = {dx, dy}
			end
		end
	end
	return out
end

return K
