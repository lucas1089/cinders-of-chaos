-- TEST ONLY: never shipped. The pure part of the Forge's robots (forge_bots.lua; tools/forge/README.md "Testar com robôs (O1148)").
-- Where a robot goes next, how much its blow must be, what the report counts. No engine calls: the caller gives `free(x, y, z)`.
ForgeBotsCore = {}
local B = ForgeBotsCore

B.CELL = 6 -- squares of a cell of the map the robots tick off
B.MAX_NODES = 60000 -- squares one search looks at
B.DIRS = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}}
B.REST = 12 -- seconds out of the fight after a death
B.TRACK = 6000 -- squares of the trail the report keeps

function B.key(x, y, z)
	return x + y * 65536 + z * 4294967296
end

function B.at(k)
	local z = math.floor(k / 4294967296)
	k = k - z * 4294967296
	local y = math.floor(k / 65536)
	return {x = k - y * 65536, y = y, z = z}
end

function B.cell(x, y, z)
	return B.key(math.floor(x / B.CELL), math.floor(y / B.CELL), z)
end

function B.dist(a, b)
	if a.z ~= b.z then
		return 9999
	end
	return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- the way on foot from `from` to the nearest square that `goal(key, x, y, z)` accepts: a list of squares, first step first, or nil.
-- free(x, y, z) -> true, or "change" for a square that takes the walker to another floor or place; jumps[key] = key it leads to (as learnt);
-- a "change" square nobody has taken yet ends the way (it may be the goal). uses[key] = key: beside or on it, using it leads there (a ladder).
-- Returns the way, how many squares were seen, the set of squares seen, and true when it stopped at `most` with more to look at
function B.way(from, free, goal, jumps, uses, most)
	local start = B.key(from.x, from.y, from.z)
	local back, queue, head, seen = {[start] = 0}, {start}, 1, 1
	most = most or B.MAX_NODES
	local found
	while queue[head] and not found and seen < most do
		local k = queue[head]
		head = head + 1
		local p = B.at(k)
		local function add(n)
			if not back[n] then
				back[n] = k
				seen = seen + 1
				queue[#queue + 1] = n
				local q = B.at(n)
				if not found and goal(n, q.x, q.y, q.z) then
					found = n
				end
			end
		end
		if jumps[k] and k ~= start then
			add(jumps[k])
		elseif k == start or free(p.x, p.y, p.z) ~= "change" then
			if uses[k] then
				add(uses[k])
			end
			for _, d in ipairs(B.DIRS) do
				local x, y = p.x + d[1], p.y + d[2]
				if free(x, y, p.z) then
					add(B.key(x, y, p.z))
				end
			end
		end
	end
	if not found then
		return nil, seen, back, queue[head] ~= nil
	end
	local way, k = {}, found
	while k ~= start do
		table.insert(way, 1, B.at(k))
		k = back[k]
	end
	return way, seen, back, false
end

-- milliseconds of a step (the engine's formula, protocol 10.98)
function B.stepMs(speed, ground)
	local calc = 1
	if speed > -261.29 * 2 then
		calc = math.max(1, math.floor(857.36 * math.log(speed / 2 + 261.29) - 4795.01 + 0.5))
	end
	return math.max(50, math.ceil(math.floor(1000 * (ground or 150) / calc) / 50) * 50)
end

-- the amount to send so that `want` arrives: `rate` is what arrived of the last blows on that kind of monster (its armour, the
-- game's own multipliers); a blow that did nothing says nothing about the rate
function B.blow(want, rate)
	return math.max(1, math.floor(want / math.max(0.05, math.min(20, rate or 1)) + 0.5))
end

function B.learn(rate, sent, arrived)
	if sent <= 0 or arrived <= 0 then
		return rate or 1
	end
	local now = arrived / sent
	return rate and (rate * 0.5 + now * 0.5) or now
end

-- the counters of a run
function B.newReport()
	return {kills = {}, deaths = {}, stuck = {}, trail = {}, trails = 0}
end

function B.killed(r, name, seconds)
	local k = r.kills[name] or {n = 0, secs = 0}
	k.n, k.secs = k.n + 1, k.secs + math.max(0, seconds)
	r.kills[name] = k
end

function B.step(r, p)
	local k = B.key(p.x, p.y, p.z)
	if not r.trail[k] then
		if r.trails >= B.TRACK then
			return
		end
		r.trails = r.trails + 1
	end
	r.trail[k] = (r.trail[k] or 0) + 1
end

function B.stuck(r, p, why)
	local k = B.key(p.x, p.y, p.z)
	local s = r.stuck[k] or {x = p.x, y = p.y, z = p.z, n = 0, why = why}
	s.n = s.n + 1
	r.stuck[k] = s
	return s.n
end

function B.plain(r)
	local out = {kills = {}, deaths = r.deaths, stuck = {}, trail = {}}
	for name, k in pairs(r.kills) do
		out.kills[#out.kills + 1] = {name = name, n = k.n, secs = math.floor(k.secs / k.n * 10 + 0.5) / 10}
	end
	table.sort(out.kills, function(a, b)
		if a.n ~= b.n then
			return a.n > b.n
		end
		return a.name < b.name
	end)
	for _, s in pairs(r.stuck) do
		if s.n >= 3 then
			out.stuck[#out.stuck + 1] = s
		end
	end
	table.sort(out.stuck, function(a, b)
		if a.n ~= b.n then
			return a.n > b.n
		end
		return B.key(a.x, a.y, a.z) < B.key(b.x, b.y, b.z)
	end)
	for k, n in pairs(r.trail) do
		local p = B.at(k)
		out.trail[#out.trail + 1] = {p.x, p.y, p.z, n}
	end
	return out
end

return B
