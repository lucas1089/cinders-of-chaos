-- Area generator, pure logic (no engine calls; tests/areagen_test.lua). Builds a tile model of a hunting area or a
-- dungeon from a seed: the layout (cave, rooms and corridors, open waste), several floors joined by holes and ladders,
-- ground variation, borders picked per neighbour pattern like the map editor's auto-border, walls, decoration, lights,
-- spawns, a boss room, the arrival and the exit. One seed always gives the same model in LuaJIT and Lua 5.3.
-- areagen.lua builds the model with Game.createTile at startup; server/tools/areagen_export.py writes it as an OTBM
-- piece for the map editor and renders previews. Numbers and palettes: areagen_config.lua. server/README.md
-- "Generated areas", docs/MAP_GUIDE.md "Generated areas".
--
--   ChaosAreaGenCore.rng(seed) / hash(text)          seeded generator (Park-Miller), r:int(a, b), r:chance(pct)
--   ChaosAreaGenCore.generate(cfg, def, opts)         the tile model of one area (opts.dark: use the dark tile set)
--                                                     (opts.clientPair: the client pair, for the sky themes of O857
--                                                     and the crypt kit of O886; from pair 107 the void lips of
--                                                     O906 edge the sky floors over the void)
--   ChaosAreaGenCore.borderPieces(n, e, s, w, ne, nw, se, sw)   border piece names for one tile (see below)
--   ChaosAreaGenCore.wallPiece(n, e, s, w)            wall piece type for one wall tile
--   ChaosAreaGenCore.shorePieces(n, e, s, w, ne, nw, se, sw)    shore piece names for one water tile (O739, def.water)
--   ChaosAreaGenCore.levelScale(native, target)       health / damage / experience multipliers for a target level
--   ChaosAreaGenCore.validate(cfg, model)             problems of a model (connectivity, items, spawns, links)
--   ChaosAreaGenCore.allowedIds(cfg, def, opts)       every item id the area may use
--   ChaosAreaGenCore.checksum(model)                  one number over every tile, item and spawn
--
-- The model (absolute map positions):
--   {name, kind, origin, w, h, floors = {{z, walkable = n}}, tiles = {{x, y, z, ground, items = {id, ...}}},
--    arrival = pos, exit = pos (the exit portal), links = {{hole = pos, ladder = pos, up = pos}},
--    spawns = {{x, y, z, monster, level, count, spawntime}}, boss = spawn or nil, bossRoom = {x1, y1, x2, y2, z},
--    stats = {walkable, monsters, density, lights, deco, floors = {...}}}
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible: integer maths only, no 5.3-only syntax.

ChaosAreaGenCore = ChaosAreaGenCore or {}
local A = ChaosAreaGenCore
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- opts.tick (A.generate): called now and then in the long loops (never inside a sort), so a caller running the
-- generator in a coroutine can yield there and spread one big layout over many short game loop tasks (rift.lua).
-- It never draws a random number, so a model is the same with or without it.
local tickFn
local function T()
	if tickFn then
		tickFn()
	end
end
local tickCount = 0
-- (every 1024 steps of a hot loop)
local function T2048()
	tickCount = tickCount + 1
	if tickCount >= 1024 then
		tickCount = 0
		T()
	end
end

-- ====================================================================== random
local MOD, MULT = 2147483647, 48271
local Rng = {}
Rng.__index = Rng

function Rng:next()
	self.s = (self.s * MULT) % MOD
	return self.s
end

function Rng:int(a, b)
	if b <= a then
		return a
	end
	return a + self:next() % (b - a + 1)
end

-- true with pct percent (fractions allowed)
function Rng:chance(pct)
	if (pct or 0) <= 0 then
		return false
	end
	return self:next() % 100000 < floor(pct * 1000 + 0.5)
end

-- rows = {{value, weight}, ...}
function Rng:weighted(rows)
	local total = 0
	for _, row in ipairs(rows) do
		total = total + max(0, row[2])
	end
	if total <= 0 then
		return nil
	end
	local roll = self:int(1, total)
	for _, row in ipairs(rows) do
		roll = roll - max(0, row[2])
		if roll <= 0 then
			return row[1]
		end
	end
	return rows[#rows][1]
end

function Rng:shuffle(list)
	for i = #list, 2, -1 do
		local j = self:int(1, i)
		list[i], list[j] = list[j], list[i]
	end
	return list
end

function A.rng(seed)
	local s = floor(tonumber(seed) or 1) % MOD
	if s <= 0 then
		s = s + MOD - 1
	end
	local r = setmetatable({s = s}, Rng)
	r:next()
	return r
end

-- a seed from a string (same in every interpreter)
function A.hash(text)
	local h = 5381
	text = tostring(text)
	for i = 1, #text do
		h = (h * 33 + text:byte(i)) % MOD
	end
	return h
end

-- ====================================================================== grids
-- a floor is w x h cells, index i = (y - 1) * w + x (1-based local coordinates)
local D8 = {{0, -1}, {1, -1}, {1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}} -- clockwise from north
local D4 = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}}

local VOID, ROCK, OPEN, WALL = 0, 1, 2, 3

local function newGrid(w, h, v)
	local g = {}
	for i = 1, w * h do
		g[i] = v
	end
	return g
end

local function inside(F, x, y)
	return x >= 1 and y >= 1 and x <= F.w and y <= F.h
end

local function idx(F, x, y)
	return (y - 1) * F.w + x
end

local function xy(F, i)
	local y = floor((i - 1) / F.w) + 1
	return i - (y - 1) * F.w, y
end

-- flood fill (8 neighbours) over cells where pass(i) is true; returns a set {i = true} and its size
local function flood(F, start, pass)
	local seen, n, stack = {[start] = true}, 1, {start}
	while #stack > 0 do
		T2048()
		local i = table.remove(stack)
		local x, y = xy(F, i)
		for _, d in ipairs(D8) do
			local nx, ny = x + d[1], y + d[2]
			if inside(F, nx, ny) then
				local j = idx(F, nx, ny)
				if not seen[j] and pass(j) then
					seen[j] = true
					n = n + 1
					stack[#stack + 1] = j
				end
			end
		end
	end
	return seen, n
end

-- the regions of `pass` cells (8 neighbours), largest first
local function regions(F, pass)
	local done, out = {}, {}
	for i = 1, F.w * F.h do
		T2048()
		if not done[i] and pass(i) then
			local set, n = flood(F, i, pass)
			for j in pairs(set) do
				done[j] = true
			end
			out[#out + 1] = {set = set, n = n, first = i}
		end
	end
	table.sort(out, function(a, b)
		if a.n ~= b.n then
			return a.n > b.n
		end
		return a.first < b.first
	end)
	return out
end

-- breadth-first distances (8 neighbours) from `from` over pass(i) cells
local function distances(F, from, pass)
	local dist, queue, head = {[from] = 0}, {from}, 1
	while head <= #queue do
		T2048()
		local i = queue[head]
		head = head + 1
		local x, y = xy(F, i)
		for _, d in ipairs(D8) do
			local nx, ny = x + d[1], y + d[2]
			if inside(F, nx, ny) then
				local j = idx(F, nx, ny)
				if dist[j] == nil and pass(j) then
					dist[j] = dist[i] + 1
					queue[#queue + 1] = j
				end
			end
		end
	end
	return dist
end

-- one shortest path from `from` to `to` (list of cells, both ends), or nil
local function pathBetween(F, from, to, pass)
	local dist = distances(F, to, pass)
	if dist[from] == nil then
		return nil
	end
	local out, i = {from}, from
	while i ~= to do
		local x, y = xy(F, i)
		local best
		for _, d in ipairs(D8) do
			local nx, ny = x + d[1], y + d[2]
			if inside(F, nx, ny) then
				local j = idx(F, nx, ny)
				if dist[j] ~= nil and dist[j] == dist[i] - 1 and (not best or j < best) then
					best = j
				end
			end
		end
		i = best
		out[#out + 1] = i
	end
	return out
end

-- the shortest link (4 neighbours, so the carved way reads as a passage) from a cell of `from` to a cell of `to`
-- (sets {i = true}) over the cells at least `margin` from the grid border and outside every boss room of `rooms`
-- (one cell around it too: a link never makes a second way into the boss room); the cells of the link, the `from`
-- cell first and the `to` cell last, or nil. Deterministic: sources in index order, neighbours in D4 order (O738).
function A.linkPath(F, from, to, margin, rooms)
	margin = margin or 3
	local function boss(x, y)
		for _, q in ipairs(rooms or {}) do
			if q.kind == "boss" and x >= q.x1 - 1 and x <= q.x2 + 1 and y >= q.y1 - 1 and y <= q.y2 + 1 then
				return true
			end
		end
		return false
	end
	local srcs = {}
	for i in pairs(from) do
		srcs[#srcs + 1] = i
	end
	table.sort(srcs)
	local prev, queue, head = {}, {}, 1
	for _, i in ipairs(srcs) do
		prev[i] = false
		queue[#queue + 1] = i
	end
	while head <= #queue do
		T2048()
		local i = queue[head]
		head = head + 1
		if to[i] then
			local out = {}
			while i do
				table.insert(out, 1, i)
				i = prev[i]
			end
			return out
		end
		local x, y = xy(F, i)
		for _, d in ipairs(D4) do
			local nx, ny = x + d[1], y + d[2]
			if nx > margin and ny > margin and nx <= F.w - margin and ny <= F.h - margin then
				local j = idx(F, nx, ny)
				if prev[j] == nil and (to[j] or not boss(nx, ny)) then
					prev[j] = i
					queue[#queue + 1] = j
				end
			end
		end
	end
	return nil
end

-- carve a disc of radius r (open cells), kept inside the margin
local function carveDisc(F, cx, cy, r, margin)
	margin = margin or 2
	for dy = -r, r do
		for dx = -r, r do
			if dx * dx + dy * dy <= r * r + r then
				local x, y = cx + dx, cy + dy
				if x > margin and y > margin and x <= F.w - margin and y <= F.h - margin then
					F.open[idx(F, x, y)] = true
				end
			end
		end
	end
end

local function carveRect(F, x1, y1, x2, y2)
	for y = y1, y2 do
		for x = x1, x2 do
			if inside(F, x, y) then
				F.open[idx(F, x, y)] = true
			end
		end
	end
end

-- a winding tunnel from (x, y) to (tx, ty): steps toward the target, sometimes aside
-- wild: the radius swells and narrows by one tile and the route strays more, for ragged open-air trails
local function tunnel(F, r, x, y, tx, ty, radius, wild, rim)
	local guard = 0
	-- rim: keep the wandering this far from the grid border (a clamp at the border would leave a flat edge)
	local lox, loy = min(rim or 3, tx, x), min(rim or 3, ty, y)
	local hix, hiy = max(F.w - (rim or 3) + 1, tx, x), max(F.h - (rim or 3) + 1, ty, y)
	while (x ~= tx or y ~= ty) and guard < 4 * (F.w + F.h) do
		guard = guard + 1
		carveDisc(F, x, y, wild and max(1, radius + r:int(-1, 1)) or radius)
		local dx, dy = tx - x, ty - y
		if r:chance(wild and 40 or 25) then
			local d = D4[r:int(1, 4)]
			x, y = x + d[1], y + d[2]
		elseif abs(dx) > abs(dy) or (abs(dx) == abs(dy) and r:chance(50)) then
			x = x + (dx > 0 and 1 or -1)
		else
			y = y + (dy > 0 and 1 or -1)
		end
		x = min(max(x, lox), hix)
		y = min(max(y, loy), hiy)
	end
	carveDisc(F, tx, ty, radius)
end

-- ====================================================================== layouts
-- every layout sets F.open (the walkable design) and F.rooms; required points (arrival, links, boss) are open and joined

-- ruined chambers of a mixed layout: p.rooms = {min, max} rectangles of p.room = {min, max} sides, p.gap apart and
-- away from the required points; carved into F.open (the cave's join pass links them), listed in F.rooms / F.roomIdx
local function mixedRooms(F, r, p, required)
	local w, h = F.w, F.h
	local want = r:int(p.rooms[1], p.rooms[2])
	local rooms = F.rooms
	F.roomIdx = F.roomIdx or {}
	local gap = p.gap or 3
	for _ = 1, want * 8 do
		if #rooms >= want then
			break
		end
		T()
		local rw, rh = r:int(p.room[1], p.room[2]), r:int(p.room[1], p.room[2])
		local x1, y1 = r:int(5, w - rw - 4), r:int(5, h - rh - 4)
		local x2, y2 = x1 + rw - 1, y1 + rh - 1
		local fits = true
		for _, q in ipairs(rooms) do
			if x1 - gap <= q.x2 and x2 + gap >= q.x1 and y1 - gap <= q.y2 and y2 + gap >= q.y1 then
				fits = false
			end
		end
		for _, q in ipairs(required) do
			local m = (q.r or 2) + gap
			if q.x >= x1 - m and q.x <= x2 + m and q.y >= y1 - m and q.y <= y2 + m then
				fits = false
			end
		end
		if fits then
			local q = {x1 = x1, y1 = y1, x2 = x2, y2 = y2, cx = floor((x1 + x2) / 2), cy = floor((y1 + y2) / 2), kind = "hunt"}
			rooms[#rooms + 1] = q
			for y = y1, y2 do
				for x = x1, x2 do
					-- the corners cut, so a chamber does not read as a pasted box
					if not ((x == x1 or x == x2) and (y == y1 or y == y2)) then
						F.open[idx(F, x, y)] = true
						F.roomIdx[idx(F, x, y)] = #rooms
					end
				end
			end
		end
	end
end

-- cellular automata cave (also the open waste with a lower fill)
-- the cellular automaton on grid G (w, h): rock = true; border cells stay rock
local function automaton(G, r, p)
	local w, h = G.w, G.h
	local rock = newGrid(w, h, true)
	for y = 4, h - 3 do
		for x = 4, w - 3 do
			rock[idx(G, x, y)] = r:int(1, 1000) <= p.fill * 1000
		end
	end
	local function count(g, x, y, rad)
		local n = 0
		for dy = -rad, rad do
			for dx = -rad, rad do
				local nx, ny = x + dx, y + dy
				if not inside(G, nx, ny) or g[idx(G, nx, ny)] then
					n = n + 1
				end
			end
		end
		return n
	end
	for step = 1, p.steps do
		local nextG = {}
		for y = 1, h do
			T()
			for x = 1, w do
				local i = idx(G, x, y)
				if x < 4 or y < 4 or x > w - 3 or y > h - 3 then
					nextG[i] = true
				else
					local r1 = count(rock, x, y, 1)
					if step <= p.steps - 2 then
						nextG[i] = r1 >= 5 or count(rock, x, y, 2) <= (p.spread or 2)
					else
						nextG[i] = r1 >= 5
					end
				end
			end
		end
		rock = nextG
	end
	return rock, count
end

local function caveLayout(F, r, p, required)
	local w, h = F.w, F.h
	local rock
	local s = p.scale or 1
	if s <= 1 then
		rock = automaton(F, r, p)
	else
		-- p.scale: the automaton on a grid s times coarser, scaled up and smoothed (p.smooth passes): the chambers
		-- and passages of a big layout come out s times wider instead of a fine maze
		local G = {w = floor((w + s - 1) / s), h = floor((h + s - 1) / s)}
		local coarse = automaton(G, r, p)
		rock = newGrid(w, h, true)
		for y = 1, h do
			for x = 1, w do
				rock[idx(F, x, y)] = coarse[idx(G, floor((x - 1) / s) + 1, floor((y - 1) / s) + 1)]
			end
		end
		for _ = 1, p.smooth or 1 do
			local nextG = {}
			for y = 1, h do
				T()
				for x = 1, w do
					local i = idx(F, x, y)
					if x < 4 or y < 4 or x > w - 3 or y > h - 3 then
						nextG[i] = true
					else
						local n = 0
						for dy = -1, 1 do
							for dx = -1, 1 do
								if rock[idx(F, x + dx, y + dy)] then
									n = n + 1
								end
							end
						end
						nextG[i] = n >= 5
					end
				end
			end
			rock = nextG
		end
	end
	F.open = {}
	for i = 1, w * h do
		F.open[i] = not rock[i] or nil
	end
	-- the boss chamber and the required points
	for _, q in ipairs(required) do
		carveDisc(F, q.x, q.y, q.r or 2, 3)
	end
	-- mixed layouts (p.rooms): ruined chambers cut into the cave, joined to it like any other pocket below
	F.rooms = {}
	if p.rooms then
		mixedRooms(F, r, p, required)
	end
	-- drop small pockets, join the rest to the largest
	local regs = regions(F, function(i) return F.open[i] end)
	local keep = {}
	for k, reg in ipairs(regs) do
		local needed = false
		for _, q in ipairs(required) do
			if reg.set[idx(F, q.x, q.y)] then
				needed = true
			end
		end
		for _, q in ipairs(F.rooms) do
			if reg.set[idx(F, q.cx, q.cy)] then
				needed = true
			end
		end
		if k == 1 or needed or reg.n >= (p.minRegion or 40) then
			keep[#keep + 1] = reg
		else
			for i in pairs(reg.set) do
				F.open[i] = nil
			end
		end
	end
	for k = 2, #keep do
		T()
		-- the nearest pair of cells (sampled) between this region and the open set so far
		local a = keep[k]
		local best, bi, bj = nil, nil, nil
		local mainCells = {}
		for i in pairs(keep[1].set) do
			mainCells[#mainCells + 1] = i
		end
		table.sort(mainCells)
		local own = {}
		for i in pairs(a.set) do
			own[#own + 1] = i
		end
		table.sort(own)
		local stepA = max(1, floor(#own / 60))
		local stepB = max(1, floor(#mainCells / 400))
		for s = 1, #own, stepA do
			T()
			local ax, ay = xy(F, own[s])
			for t = 1, #mainCells, stepB do
				local bx, by = xy(F, mainCells[t])
				local d = abs(ax - bx) + abs(ay - by)
				if not best or d < best then
					best, bi, bj = d, own[s], mainCells[t]
				end
			end
		end
		local ax, ay = xy(F, bi)
		local bx, by = xy(F, bj)
		tunnel(F, r, ax, ay, bx, by, p.tunnelRadius or 1)
		for i in pairs(a.set) do
			keep[1].set[i] = true
		end
	end
	-- single rock specks inside the open area open up (only adds walkable cells)
	for y = 4, h - 3 do
		T()
		for x = 4, w - 3 do
			local i = idx(F, x, y)
			if not F.open[i] then
				local n = 0
				for _, d in ipairs(D8) do
					if F.open[idx(F, x + d[1], y + d[2])] then
						n = n + 1
					end
				end
				if n >= 7 then
					F.open[i] = true
				end
			end
		end
	end
end

-- rooms joined by corridors (a spanning tree plus a few loops); the first room is the arrival room
local function roomsLayout(F, r, p, required, bossWanted)
	local w, h = F.w, F.h
	F.open = {}
	local rooms = {}
	local function overlaps(x1, y1, x2, y2)
		for _, q in ipairs(rooms) do
			if x1 - p.gap <= q.x2 and x2 + p.gap >= q.x1 and y1 - p.gap <= q.y2 and y2 + p.gap >= q.y1 then
				return true
			end
		end
		return false
	end
	-- a room of rw x rh; with an anchor the room covers the anchor (and the cell south of it) or is not placed
	local function place(rw, rh, kind, ax, ay)
		for t = 1, 400 do
			local x1, y1
			if ax then
				x1 = min(max(ax - r:int(1, rw - 2), 4), w - rw - 3)
				y1 = min(max(ay - r:int(1, rh - 3), 4), h - rh - 3)
			else
				x1 = r:int(4, w - rw - 3)
				y1 = r:int(4, h - rh - 3)
			end
			local x2, y2 = x1 + rw - 1, y1 + rh - 1
			local covers = not ax or (ax >= x1 and ax <= x2 and ay >= y1 and ay + 1 <= y2)
			if covers and not overlaps(x1, y1, x2, y2) then
				local q = {x1 = x1, y1 = y1, x2 = x2, y2 = y2, cx = floor((x1 + x2) / 2), cy = floor((y1 + y2) / 2), kind = kind}
				rooms[#rooms + 1] = q
				return q
			end
			if ax and t > 200 then
				-- give up the anchor's room; the anchor gets a corridor of its own below
				return nil
			end
		end
		return nil
	end
	-- the arrival room in the north-west, the boss room far from it, the required points get rooms of their own
	place(r:int(p.room[1], p.room[2]), r:int(p.room[1], p.room[2]), "arrival", required[1].x, required[1].y)
	if bossWanted then
		local bx, by = w - floor(p.bossRoom / 2) - 6, h - floor(p.bossRoom / 2) - 6
		if p.bossAnchor then
			bx, by = p.bossAnchor[1], p.bossAnchor[2]
		end
		place(p.bossRoom, p.bossRoom, "boss", bx, by)
	end
	for k = 2, #required do
		local q = required[k]
		if not q.boss then
			place(r:int(p.room[1], p.room[1] + 2), r:int(p.room[1], p.room[1] + 2), "link", q.x, q.y)
		end
	end
	local want = r:int(p.rooms[1], p.rooms[2])
	local tries = 0
	while #rooms < want and tries < want * 6 do
		tries = tries + 1
		T()
		place(r:int(p.room[1], p.room[2]), r:int(p.room[1], p.room[2]), "hunt")
	end
	F.roomIdx = {}
	for k, q in ipairs(rooms) do
		carveRect(F, q.x1, q.y1, q.x2, q.y2)
		for y = q.y1, q.y2 do
			for x = q.x1, q.x2 do
				F.roomIdx[idx(F, x, y)] = k
			end
		end
	end
	-- spanning tree (Prim) over the room centres, then loops
	local inTree, edges = {[1] = true}, {}
	local function dist(a, b)
		return abs(a.cx - b.cx) + abs(a.cy - b.cy)
	end
	for _ = 2, #rooms do
		T()
		local bestD, ba, bb
		for a = 1, #rooms do
			if inTree[a] then
				for b = 1, #rooms do
					if not inTree[b] then
						local d = dist(rooms[a], rooms[b])
						if not bestD or d < bestD then
							bestD, ba, bb = d, a, b
						end
					end
				end
			end
		end
		if not bb then
			break
		end
		inTree[bb] = true
		edges[#edges + 1] = {ba, bb}
	end
	-- loops: extra corridors between rooms that are close on the map but far apart in the tree (3+ hops), so a
	-- party can run a circuit (the guide asks every hunt for one)
	local loops = r:int(p.loops[1], p.loops[2])
	local adj = {}
	for _, e in ipairs(edges) do
		adj[e[1]] = adj[e[1]] or {}
		adj[e[2]] = adj[e[2]] or {}
		adj[e[1]][#adj[e[1]] + 1] = e[2]
		adj[e[2]][#adj[e[2]] + 1] = e[1]
	end
	local function hops(a, b)
		local seen, queue, head = {[a] = 0}, {a}, 1
		while head <= #queue do
			local c = queue[head]
			head = head + 1
			for _, n in ipairs(adj[c] or {}) do
				if seen[n] == nil then
					seen[n] = seen[c] + 1
					queue[#queue + 1] = n
				end
			end
		end
		return seen[b] or 99
	end
	local pairs_ = {}
	for a = 1, #rooms do
		T()
		for b = a + 1, #rooms do
			if hops(a, b) >= 3 then
				pairs_[#pairs_ + 1] = {a, b, dist(rooms[a], rooms[b])}
			end
		end
	end
	table.sort(pairs_, function(x, y)
		if x[3] ~= y[3] then
			return x[3] < y[3]
		end
		return x[1] * 1000 + x[2] < y[1] * 1000 + y[2]
	end)
	local used = {}
	for _, pr in ipairs(pairs_) do
		if loops <= 0 then
			break
		end
		if not used[pr[1]] and not used[pr[2]] and hops(pr[1], pr[2]) >= 3 and r:chance(70) then
			edges[#edges + 1] = {pr[1], pr[2]}
			adj[pr[1]][#adj[pr[1]] + 1] = pr[2]
			adj[pr[2]][#adj[pr[2]] + 1] = pr[1]
			used[pr[1]], used[pr[2]] = true, true
			loops = loops - 1
		end
	end
	local half = floor((p.corridor - 1) / 2)
	F.corridor = {}
	local function hseg(y, x1, x2)
		for x = min(x1, x2), max(x1, x2) do
			for k = -half, p.corridor - 1 - half do
				local i = idx(F, x, y + k)
				if not F.open[i] then
					F.corridor[i] = true
				end
				F.open[i] = true
			end
		end
	end
	local function vseg(x, y1, y2)
		for y = min(y1, y2), max(y1, y2) do
			for k = -half, p.corridor - 1 - half do
				local i = idx(F, x + k, y)
				if not F.open[i] then
					F.corridor[i] = true
				end
				F.open[i] = true
			end
		end
	end
	-- an L: horizontal then vertical or the other way round
	local function corridorL(ax, ay, bx, by)
		if r:chance(50) then
			hseg(ay, ax, bx)
			vseg(bx, ay, by)
		else
			vseg(ax, ay, by)
			hseg(by, ax, bx)
		end
	end
	for _, e in ipairs(edges) do
		T()
		local a, b = rooms[e[1]], rooms[e[2]]
		corridorL(a.cx, a.cy, b.cx, b.cy)
	end
	-- a required point outside every room gets a corridor to the nearest room
	for _, q in ipairs(required) do
		local inRoom = false
		for _, room in ipairs(rooms) do
			if q.x >= room.x1 and q.x <= room.x2 and q.y >= room.y1 and q.y + 1 <= room.y2 then
				inRoom = true
			end
		end
		if not inRoom and #rooms > 0 then
			local best, bd
			for _, room in ipairs(rooms) do
				local d = abs(room.cx - q.x) + abs(room.cy - q.y)
				if not bd or d < bd then
					best, bd = room, d
				end
			end
			carveRect(F, q.x - 1, q.y - 1, q.x + 1, q.y + 2)
			corridorL(q.x, q.y, best.cx, best.cy)
		end
	end
	F.rooms = rooms
end

-- ====================================================================== pieces
-- Border pieces of one tile from which of its 8 neighbours belong to the higher ground. Names follow the map editor:
-- n, e, s, w = that side only; cnw, cne, csw, cse = that corner only (outer corner); dnw, dne, dsw, dse = the two
-- sides and the corner between them (inner corner). The pieces were checked against the live map
-- (tools/map/derive_borders.py edges): the piece is named after the side where the higher ground lies.
function A.borderPieces(n, e, s, w, ne, nw, se, sw)
	local out, used = {}, {}
	local function pair(name, a, b)
		out[#out + 1] = name
		used[a], used[b] = true, true
	end
	if n and w then
		pair("dnw", "n", "w")
	end
	if n and e and not used.n then
		pair("dne", "n", "e")
	end
	if s and e and not used.e then
		pair("dse", "s", "e")
	end
	if s and w and not used.s and not used.w then
		pair("dsw", "s", "w")
	end
	for _, side in ipairs({{"n", n}, {"e", e}, {"s", s}, {"w", w}}) do
		if side[2] and not used[side[1]] then
			out[#out + 1] = side[1]
			used[side[1]] = true
		end
	end
	if nw and not used.n and not used.w then
		out[#out + 1] = "cnw"
	end
	if ne and not used.n and not used.e then
		out[#out + 1] = "cne"
	end
	if sw and not used.s and not used.w then
		out[#out + 1] = "csw"
	end
	if se and not used.s and not used.e then
		out[#out + 1] = "cse"
	end
	return out
end

-- The wall piece of one wall tile from which of its 4 neighbours are walls too. Measured on the live map
-- (tools/map/derive_borders.py walls, stone and ruin walls): a run east-west is horizontal, north-south vertical, the
-- north-west corner of a room (walls east and south) a pole, the south-east corner (walls north and west) the corner
-- piece, the south-west corner (north and east) vertical, the north-east corner (south and west) horizontal.
function A.wallPiece(n, e, s, w)
	local h, v = e or w, n or s
	if not h and not v then
		return "pole"
	end
	if n and w then
		return "corner"
	end
	if h and v then
		if e and s and not n and not w then
			return "pole"
		end
		if n and e and not w then
			return "vertical"
		end
		if s and w and not n then
			return "horizontal"
		end
		return "corner"
	end
	return h and "horizontal" or "vertical"
end

-- multipliers that make a monster of level `native` behave like one of level `target` (the engine's own level
-- formulas: health x(1 + 0.0074 L), damage x(1 + 0.0015 L), experience x0.03 L; config.lua monsterBonus*)
function A.levelScale(native, target, k)
	k = k or {}
	local hp, dmg = k.health or 0.0074, k.damage or 0.0015
	native = max(1, native or 1)
	target = max(1, target or native)
	return {
		health = (1 + hp * target) / (1 + hp * native),
		damage = (1 + dmg * target) / (1 + dmg * native),
		experience = target / native
	}
end

-- ====================================================================== palette helpers
local function resolve(theme, opts, kind)
	-- the theme with its dark overrides when the dark tile set is installed; a theme used by several layout kinds
	-- (the rift themes) may hold byKind[kind] overrides, and so may its dark part
	local byKind = theme.byKind and kind and theme.byKind[kind]
	local dark = opts and opts.dark and theme.dark
	local darkKind = dark and dark.byKind and kind and dark.byKind[kind]
	if not (dark or byKind) then
		return theme
	end
	local out = {}
	for _, src in ipairs({theme, byKind or {}, dark or {}, darkKind or {}}) do
		for k, v in pairs(src) do
			out[k] = v
		end
	end
	return out
end

-- an id or a dark tile name -> id
local function idOf(cfg, opts, v)
	if type(v) == "number" then
		return v
	end
	local ids = (opts and opts.darkIds) or cfg.darkIds or {}
	return ids[v]
end

local function weightedIds(cfg, opts, rows)
	local out = {}
	for _, row in ipairs(rows or {}) do
		local id = idOf(cfg, opts, row[1])
		if id then
			out[#out + 1] = {id, row[2]}
		end
	end
	return out
end

-- ====================================================================== generation
local function point(F, i, z)
	local x, y = xy(F, i)
	return {x = x, y = y, z = z}
end

local function absPos(model, F, x, y)
	return {x = model.origin.x + x - 1, y = model.origin.y + y - 1, z = F.z}
end

-- the floors' link anchors: a hole on floor k at (x, y) with the climb arrival (x, y + 1), a ladder on floor k + 1
local function pickLinks(r, def, w, h)
	local links = {}
	if def.links then
		-- def.links = {{floor = k, x, y}, ...}: the link anchors given (the area planner, tools/area_planner.py); no draw
		for _, l in ipairs(def.links) do
			links[#links + 1] = {floor = l.floor, x = l.x, y = l.y}
		end
		return links
	end
	local per = def.linksPerFloor or 1
	for k = 1, (def.floors or 1) - 1 do
		for j = 1, per do
			local x, y
			-- spread: the first link of a floor in the far half, the second elsewhere
			local tries = 0
			repeat
				tries = tries + 1
				if (k + j) % 2 == 0 then
					x, y = r:int(floor(w / 2), w - 10), r:int(10, h - 11)
				else
					x, y = r:int(10, floor(w / 2)), r:int(floor(h / 2), h - 11)
				end
				-- def.linkAvoid = {{x, y, r}, ...}: no link within r cells of these points (the rifts' arena); only
				-- drawn again when the def asks for it
				local near = false
				for _, q in ipairs(def.linkAvoid or {}) do
					if abs(x - q[1]) <= q[3] and abs(y - q[2]) <= q[3] then
						near = true
					end
				end
			until not near or tries >= 30
			links[#links + 1] = {floor = k, x = x, y = y}
		end
	end
	return links
end

-- mark rings (Chebyshev radius) around a point
local function ring(F, x, y, rad, set)
	for dy = -rad, rad do
		for dx = -rad, rad do
			if inside(F, x + dx, y + dy) then
				set[idx(F, x + dx, y + dy)] = true
			end
		end
	end
end

-- removing cell i keeps its walkable neighbours joined (they form one group around it): a "simple point"
local function simple(F, i)
	local x, y = xy(F, i)
	local ringW = {}
	for k, d in ipairs(D8) do
		local nx, ny = x + d[1], y + d[2]
		ringW[k] = inside(F, nx, ny) and F.walk[idx(F, nx, ny)] or false
	end
	-- count groups of walkable ring cells; two ring cells touch when they are 8-neighbours of each other
	local groups, seen = 0, {}
	for k = 1, 8 do
		if ringW[k] and not seen[k] then
			groups = groups + 1
			local stack = {k}
			seen[k] = true
			while #stack > 0 do
				local a = table.remove(stack)
				local ax, ay = D8[a][1], D8[a][2]
				for b = 1, 8 do
					if ringW[b] and not seen[b] then
						local bx, by = D8[b][1], D8[b][2]
						if abs(ax - bx) <= 1 and abs(ay - by) <= 1 then
							seen[b] = true
							stack[#stack + 1] = b
						end
					end
				end
			end
		end
	end
	return groups <= 1
end

local function blockCell(F, i)
	F.walk[i] = nil
	F.blocked[i] = true
end

-- an irregular blob around (cx, cy): one disc of radius rad and 1-3 smaller lobes beside it, with a rough rim;
-- calls fn(i) once for each cell
local function blob(F, r, cx, cy, rad, fn)
	local lobes = {{cx, cy, rad}}
	for _ = 1, r:int(1, 3) do
		local d = D8[r:int(1, 8)]
		local off = r:int(1, max(1, rad))
		lobes[#lobes + 1] = {cx + d[1] * off, cy + d[2] * off, max(1, rad - r:int(0, 1))}
	end
	local seen = {}
	for _, lb in ipairs(lobes) do
		local lr = lb[3]
		for dy = -lr - 1, lr + 1 do
			for dx = -lr - 1, lr + 1 do
				local x, y = lb[1] + dx, lb[2] + dy
				if inside(F, x, y) then
					local i = idx(F, x, y)
					if not seen[i] and dx * dx + dy * dy <= lr * lr + r:int(0, lr) then
						seen[i] = true
						fn(i)
					end
				end
			end
		end
	end
end

-- an asymmetric outline for a zone rectangle (owner rule, docs/MAP_GUIDE.md "Asymmetric areas"): 3-6 overlapping
-- lobes of different sizes and stretch, each next to the one before, off the centre, with a different reach per
-- direction and a rough rim, then smoothed; never a disc, a box or a mirror image. Integer maths only, so the
-- same seed gives the same cells in LuaJIT and Lua 5.3. calls mark(x, y) for each cell kept; (cx, cy) is always in
local function lobeOutline(F, r, x1, y1, x2, y2, cx, cy, mark)
	local w, h = x2 - x1 + 1, y2 - y1 + 1
	local m = min(w, h)
	local count = max(3, min(6, floor(w * h / 70) + 2))
	local lobes = {}
	local px, py = cx + r:int(-floor(w / 8), floor(w / 8)), cy + r:int(-floor(h / 8), floor(h / 8))
	local first = max(2, floor(m * r:int(26, 40) / 100))
	local rad = first
	for k = 1, count do
		-- stretched, but never past the rectangle: a lobe cut by the rectangle's side would leave a straight edge
		local ax = max(2, min(floor(rad * r:int(75, 125) / 100), floor((min(px - x1, x2 - px) - 2) * 100 / 130)))
		local ay = max(2, min(floor(rad * r:int(75, 125) / 100), floor((min(py - y1, y2 - py) - 2) * 100 / 130)))
		local reach = {}
		for o = 1, 8 do
			reach[o] = r:int(78, 124)
		end
		lobes[k] = {x = px, y = py, ax = ax, ay = ay, reach = reach}
		-- the next lobe: another size (0.5-1.1 of the first), shifted by 0.6-1.2 of the radii in a free direction
		local d = D8[r:int(1, 8)]
		rad = max(2, floor(first * r:int(50, 110) / 100))
		px = min(x2 - 4, max(x1 + 4, px + d[1] * floor((ax + rad) * r:int(60, 120) / 100)))
		py = min(y2 - 4, max(y1 + 4, py + d[2] * floor((ay + rad) * r:int(60, 120) / 100)))
	end
	local inLobe = {}
	for _, lb in ipairs(lobes) do
		for dy = -lb.ay - 3, lb.ay + 3 do
			for dx = -lb.ax - 3, lb.ax + 3 do
				local x, y = lb.x + dx, lb.y + dy
				if x >= x1 and x <= x2 and y >= y1 and y <= y2 and inside(F, x, y) then
					local ax, ay = dx < 0 and -dx or dx, dy < 0 and -dy or dy
					local o = (dx >= 0 and 1 or 3) + (dy >= 0 and 0 or 4) + (ax >= ay and 0 or 1)
					local fx, fy = lb.ax * lb.reach[o] / 100, lb.ay * lb.reach[o] / 100
					local rim = r:int(-100, 100) / 100
					local ex, ey = fx + rim, fy + rim
					if ex > 0 and ey > 0 and dx * dx / (ex * ex) + dy * dy / (ey * ey) <= 1 then
						inLobe[idx(F, x, y)] = true
					end
				end
			end
		end
	end
	inLobe[idx(F, cx, cy)] = true
	-- smooth: drop cells with 1 or fewer of their 4 sides in, add cells with 3 or 4 in; twice
	for _ = 1, 2 do
		local nxt = {}
		for y = y1, y2 do
			for x = x1, x2 do
				if inside(F, x, y) then
					local n = 0
					for _, d in ipairs(D4) do
						if inLobe[idx(F, x + d[1], y + d[2])] then
							n = n + 1
						end
					end
					local i = idx(F, x, y)
					if inLobe[i] then
						nxt[i] = n >= 2 or nil
					else
						nxt[i] = n >= 3 or nil
					end
				end
			end
		end
		nxt[idx(F, cx, cy)] = true
		inLobe = nxt
	end
	-- keep the part joined to the centre
	local keep, stack = {}, {idx(F, cx, cy)}
	keep[stack[1]] = true
	while #stack > 0 do
		local i = table.remove(stack)
		local x, y = xy(F, i)
		for _, d in ipairs(D4) do
			if inside(F, x + d[1], y + d[2]) then
				local j = idx(F, x + d[1], y + d[2])
				if inLobe[j] and not keep[j] then
					keep[j] = true
					stack[#stack + 1] = j
				end
			end
		end
	end
	for y = y1, y2 do
		for x = x1, x2 do
			if inside(F, x, y) and keep[idx(F, x, y)] then
				mark(x, y)
			end
		end
	end
end

-- O1110: the rock slivers of 1-2 cells between open cells become open (off the boss room, whose door stays one)
local function openSlivers(F)
	local grown, more = {}, {}
	for i in pairs(F.open) do
		local x, y = xy(F, i)
		for dy = -1, 1 do
			for dx = -1, 1 do
				if inside(F, x + dx, y + dy) then
					grown[idx(F, x + dx, y + dy)] = true
				end
			end
		end
	end
	for i in pairs(grown) do
		if not F.open[i] then
			local x, y = xy(F, i)
			local all = x >= 3 and y >= 3 and x <= F.w - 2 and y <= F.h - 2
			for _, d in ipairs(D8) do
				all = all and inside(F, x + d[1], y + d[2]) and grown[idx(F, x + d[1], y + d[2])] or false
			end
			for _, rm in ipairs(F.rooms) do
				if rm.kind == "boss" and x >= rm.x1 - 2 and x <= rm.x2 + 2 and y >= rm.y1 - 2 and y <= rm.y2 + 2 then
					all = false
				end
			end
			if all then
				more[#more + 1] = i
			end
		end
	end
	for _, i in ipairs(more) do
		F.open[i], F.corridor[i] = true, true
	end
end

-- break the straight runs of the outline: where one side of the walkable design runs straight for more than maxRun
-- cells, a 3-cell-wide bump pushes out 2 cells every 6-7 cells (the floor closes 1-2 cell notches, so smaller ones vanish) (never next to a boss room, never into the rim). Three
-- passes, so the bumps' own sides stay short too. Owner rule "Asymmetric areas" (docs/MAP_GUIDE.md).
local function breakRuns(F, r, maxRun, keepPoints)
	local lo_x, lo_y, hi_x, hi_y = 3, 3, F.w - 2, F.h - 2
	local function nearKept(x, y)
		for _, q in ipairs(keepPoints) do
			if abs(q[1] - x) <= 3 and abs(q[2] - y) <= 3 then
				return true
			end
		end
		return false
	end
	local function nearBoss(x, y)
		for _, rm in ipairs(F.rooms) do
			if rm.kind == "boss" and x >= rm.x1 - 2 and x <= rm.x2 + 2 and y >= rm.y1 - 2 and y <= rm.y2 + 2 then
				return true
			end
		end
		return false
	end
	for _ = 1, 6 do
		local add, remove = {}, {}
		-- the walkable cells as the floor will have them: the design grown by one cell, then every cell with all 8
		-- neighbours in it (that closes notches of 1-2 cells, so the runs are measured on the closed shape)
		local grown, cl = {}, {}
		for i in pairs(F.open) do
			local x, y = xy(F, i)
			for dy = -1, 1 do
				for dx = -1, 1 do
					if inside(F, x + dx, y + dy) then
						grown[idx(F, x + dx, y + dy)] = true
					end
				end
			end
		end
		for i in pairs(grown) do
			local x, y = xy(F, i)
			local all = true
			for _, d in ipairs(D8) do
				if not (inside(F, x + d[1], y + d[2]) and grown[idx(F, x + d[1], y + d[2])]) then
					all = false
					break
				end
			end
			if all then
				cl[i] = true
			end
		end
		for _, d in ipairs(D4) do
			local dx, dy = d[1], d[2]
			local ax, ay = dy ~= 0 and 1 or 0, dy ~= 0 and 0 or 1   -- along the edge
			local function edge(x, y)
				return inside(F, x, y) and cl[idx(F, x, y)] and not (inside(F, x + dx, y + dy) and cl[idx(F, x + dx, y + dy)])
			end
			for y = 1, F.h do
				for x = 1, F.w do
					if edge(x, y) and not edge(x - ax, y - ay) then
						local n = 0
						while edge(x + n * ax, y + n * ay) do
							n = n + 1
						end
						if n > maxRun then
							local pos = r:int(1, 3)
							while pos + 3 <= n - 1 do
								local group, okay = {}, true
								for k = 0, 2 do
									for e = 1, 2 do
										local sx, sy = x + (pos + k) * ax, y + (pos + k) * ay
										local tx, ty = sx + dx * e, sy + dy * e
										if tx >= lo_x and tx <= hi_x and ty >= lo_y and ty <= hi_y and not nearBoss(tx, ty) then
											group[#group + 1] = {idx(F, tx, ty), idx(F, sx, sy)}
										else
											okay = false
										end
									end
								end
								if okay then
									for _, g in ipairs(group) do
										add[#add + 1] = g
									end
								else
									-- no room outward (the rim): a notch 2 deep into the edge instead, where the floor is 4+ deep and
									-- no kept point is near
									local cut, fine = {}, true
									for k = 0, 2 do
										local sx, sy = x + (pos + k) * ax, y + (pos + k) * ay
										for e = 0, 3 do
											local tx, ty = sx - dx * e, sy - dy * e
											if not (inside(F, tx, ty) and cl[idx(F, tx, ty)]) or nearKept(tx, ty) then
												fine = false
											end
											if e < 2 then
												cut[#cut + 1] = idx(F, tx, ty)
											end
										end
									end
									if fine then
										for _, c in ipairs(cut) do
											remove[#remove + 1] = c
										end
									end
								end
								pos = pos + r:int(6, 7)
							end
						end
					end
				end
			end
		end
		if #add == 0 and #remove == 0 then
			break
		end
		for _, i in ipairs(remove) do
			F.open[i], F.corridor[i], F.roomIdx[i] = nil, nil, nil
		end
		for _, a in ipairs(add) do
			F.open[a[1]] = true
			if F.corridor[a[2]] then
				F.corridor[a[1]] = true
			end
			if F.roomIdx[a[2]] and not F.roomIdx[a[1]] then
				F.roomIdx[a[1]] = F.roomIdx[a[2]]
			end
		end
	end
end

-- a planned layout (the area planner, tools/area_planner.py): the zones, paths and spots of one floor are given, in
-- local cells. p.zones = {{x1, y1, x2, y2, shape = "room" | "cave" | "arena", kind = "hunt" | "boss" | ..., ragged}},
-- p.paths = {{width = n, style = "corridor" | "tunnel" | "wild", points = {{x, y}, ...}}}, p.spots = {{x, y, r}} (landings
-- under a hole). Zones become F.rooms (room floors, paths kept free, spawn caps); corridor cells F.corridor.
local function plannedLayout(F, r, p, required)
	F.open, F.rooms, F.roomIdx, F.corridor = {}, {}, {}, {}
	local function mark(k, i)
		F.open[i] = true
		F.roomIdx[i] = k
	end
	for k, z in ipairs(p.zones or {}) do
		T()
		local x1, y1, x2, y2 = z.x1, z.y1, z.x2, z.y2
		local cx, cy = floor((x1 + x2) / 2), floor((y1 + y2) / 2)
		local function inZone(x, y)
			return x >= x1 and x <= x2 and y >= y1 and y <= y2 and inside(F, x, y)
		end
		if z.shape == "cave" then
			-- blobs along the long side, kept inside the zone; the centre always open
			local w, h = x2 - x1 + 1, y2 - y1 + 1
			local rad = max(1, floor((min(w, h) - 1) / 2) - 1)
			local n = max(1, floor(max(w, h) / max(2, 2 * rad)) + 1)
			for j = 0, n - 1 do
				local bx, by
				if w >= h then
					bx, by = x1 + rad + floor(j * max(0, w - 1 - 2 * rad) / max(1, n - 1)), cy
				else
					bx, by = cx, y1 + rad + floor(j * max(0, h - 1 - 2 * rad) / max(1, n - 1))
				end
				blob(F, r, bx, by, rad, function(i)
					local x, y = xy(F, i)
					if inZone(x, y) then
						mark(k, i)
					end
				end)
			end
			for dy = -1, 1 do
				for dx = -1, 1 do
					if inZone(cx + dx, cy + dy) then
						mark(k, idx(F, cx + dx, cy + dy))
					end
				end
			end
		elseif z.shape == "lobes" then
			lobeOutline(F, r, x1, y1, x2, y2, cx, cy, function(x, y)
				mark(k, idx(F, x, y))
			end)
		elseif z.shape == "arena" then
			local rad = floor((min(x2 - x1, y2 - y1)) / 2)
			for y = y1, y2 do
				for x = x1, x2 do
					local dx, dy = x - cx, y - cy
					if inZone(x, y) and dx * dx + dy * dy <= rad * rad + rad then
						mark(k, idx(F, x, y))
					end
				end
			end
		else
			for y = y1, y2 do
				for x = x1, x2 do
					if inZone(x, y) then
						mark(k, idx(F, x, y))
					end
				end
			end
		end
		if z.ragged then
			-- ragged sides: each side bites in by a depth that wanders 0-4 tiles along it (paths carve after this)
			local deep = min(4, floor(min(x2 - x1, y2 - y1) / 6))
			local function bite(n, cut)
				local d = r:int(0, deep)
				for j = 0, n - 1 do
					d = min(deep, max(0, d + r:int(-1, 1)))
					for e = 0, d - 1 do
						local i = cut(j, e)
						if i and F.roomIdx[i] == k then
							F.open[i], F.roomIdx[i] = nil, nil
						end
					end
				end
			end
			local function at(x, y)
				return inZone(x, y) and idx(F, x, y) or nil
			end
			bite(x2 - x1 + 1, function(j, e) return at(x1 + j, y1 + e) end)
			bite(x2 - x1 + 1, function(j, e) return at(x1 + j, y2 - e) end)
			bite(y2 - y1 + 1, function(j, e) return at(x1 + e, y1 + j) end)
			bite(y2 - y1 + 1, function(j, e) return at(x2 - e, y1 + j) end)
		end
		F.rooms[k] = {x1 = x1, y1 = y1, x2 = x2, y2 = y2, cx = cx, cy = cy, kind = z.kind or "hunt"}
	end
	F.pathCell = {} -- every cell a path opens (islands, O1054: the bridges keep the paths' own cells)
	local function open(i)
		if not F.open[i] then
			F.corridor[i] = true
		end
		F.open[i] = true
		F.pathCell[i] = true
	end
	for _, pa in ipairs(p.paths or {}) do
		T()
		local wd = max(1, pa.width or 3)
		local half = floor((wd - 1) / 2)
		local pts = pa.points or {}
		if p.meander and (pa.style == "tunnel" or pa.style == "wild") then
			-- asymmetric trails: a waypoint every 4-6 tiles, pushed 2-3 tiles to one side or the other (never 0), so no
			-- side of the trail runs straight for more than a few tiles (the ends stay where the plan put them)
			local out, off = {pts[1]}, 0
			for j = 1, #pts - 1 do
				local ax, ay, bx, by = pts[j][1], pts[j][2], pts[j + 1][1], pts[j + 1][2]
				local len = max(abs(bx - ax), abs(by - ay))
				local vertical = abs(by - ay) >= abs(bx - ax)
				local t = r:int(4, 6)
				while t < len - 3 do
					local k = t / len
					local x, y = floor(ax + (bx - ax) * k + 0.5), floor(ay + (by - ay) * k + 0.5)
					local step = r:int(2, 3) * (r:chance(50) and 1 or -1)
					if off * step > 0 and abs(off + step) > 4 then
						step = -step
					end
					off = off + step
					if vertical then
						x = x + off
					else
						y = y + off
					end
					out[#out + 1] = {min(max(x, 7), F.w - 6), min(max(y, 7), F.h - 6)}
					t = t + r:int(4, 6)
				end
				off = 0
				out[#out + 1] = pts[j + 1]
			end
			pts = out
		end
		for j = 1, #pts - 1 do
			local ax, ay, bx, by = pts[j][1], pts[j][2], pts[j + 1][1], pts[j + 1][2]
			if pa.style == "tunnel" or pa.style == "wild" then
				local before = {}
				for i in pairs(F.open) do
					before[i] = true
				end
				tunnel(F, r, ax, ay, bx, by, half, pa.style == "wild", p.meander and 8 or nil)
				for i in pairs(F.open) do
					if not before[i] then
						F.corridor[i] = true
						F.pathCell[i] = true
					end
				end
			else
				-- straight runs (horizontal, then vertical when the points are not in line)
				for x = min(ax, bx), max(ax, bx) do
					for d = -half, wd - 1 - half do
						if inside(F, x, ay + d) then
							open(idx(F, x, ay + d))
						end
					end
				end
				for y = min(ay, by), max(ay, by) do
					for d = -half, wd - 1 - half do
						if inside(F, bx + d, y) then
							open(idx(F, bx + d, y))
						end
					end
				end
			end
		end
	end
	for _, s in ipairs(p.spots or {}) do
		carveDisc(F, s[1], s[2], s[3] or 1, 3)
	end
	for _, q in ipairs(required) do
		carveDisc(F, q.x, q.y, min(q.r or 1, 1), 3)
	end
	if p.meander then
		local keep = {}
		for _, q in ipairs(required) do
			keep[#keep + 1] = {q.x, q.y}
		end
		for _, sp in ipairs(p.spots or {}) do
			keep[#keep + 1] = {sp[1], sp[2]}
		end
		for _, rm in ipairs(F.rooms) do
			keep[#keep + 1] = {rm.cx, rm.cy}
		end
		for _, pa in ipairs(p.paths or {}) do
			for _, q in ipairs(pa.points or {}) do
				keep[#keep + 1] = {q[1], q[2]}
			end
		end
		breakRuns(F, r, 3, keep)
		if p.slivers then
			-- O1110 (plan field slivers): rock of one or two tiles between two ways is opened, so what is left between
			-- them is a wall of its own; the runs breakRuns measured on the closed shape are then the floor's own
			openSlivers(F)
			breakRuns(F, r, 3, keep)
		end
	end
end

-- the generator of one floor
local function buildFloor(cfg, def, theme, opts, r, F, required, bossWanted)
	local lay = def.layout or {}
	if lay.plan then
		plannedLayout(F, r, lay.plan[F.k] or {}, required)
	elseif def.kind == "dungeon" then
		roomsLayout(F, r, lay, required, bossWanted)
	else
		caveLayout(F, r, lay, required)
	end
	-- islands (O1054, def.water.sea): on the sea's floor every cell the design left closed opens, so the zones stand
	-- as islands in one open floor that the water pass floods (F.sea: the cells to flood; the paths become bridges)
	local sea = def.water and def.water.sea
	if sea and (sea.floor or 1) == F.k and F.roomIdx then
		-- the land: the zones' cells and a round coast of cfg.water.sea.grow cells round them (a lobed outline fills
		-- only part of its zone's box)
		local g = (cfg.water.sea or {}).grow or 0
		local land = {}
		for i in pairs(F.roomIdx) do
			local x, y = xy(F, i)
			for dy = -g, g do
				for dx = -g, g do
					local lx, ly = x + dx, y + dy
					-- two cells of sea stay at the grid's edge (the edge pieces of a coast lie on the sea inside it)
					if dx * dx + dy * dy <= g * g and lx > 2 and ly > 2 and lx < F.w - 1 and ly < F.h - 1 then
						land[idx(F, lx, ly)] = true
					end
				end
			end
		end
		-- no straight coast: a run of more than cfg.water.sea.straight coast cells on one side gets a bump of one
		-- cell somewhere along it (never on a path cell), so the islands read grown
		local maxRun = (cfg.water.sea or {}).straight or 5
		local skip = {}
		local function isPath(i)
			return F.pathCell and F.pathCell[i]
		end
		-- a cell of sea with fewer than two sea sides turns to land in the water pass: do it here first, so the
		-- coast is checked as it will stand
		local function fillSlivers()
			local changed = true
			while changed do
				changed = false
				for y = 3, F.h - 2 do
					for x = 3, F.w - 2 do
						local i = idx(F, x, y)
						if not land[i] and not isPath(i) then
							local n = 0
							for _, d in ipairs(D4) do
								if not land[idx(F, x + d[1], y + d[2])] then
									n = n + 1
								end
							end
							if n < 2 then
								land[i], changed = true, true
							end
						end
					end
				end
			end
		end
		for _ = 1, 600 do
			fillSlivers()
			local hit
			for _, d in ipairs(D4) do
				local px, py = d[2] ~= 0 and 1 or 0, d[1] ~= 0 and 1 or 0
				local function edge(x, y)
					if not inside(F, x, y) or not land[idx(F, x, y)] then
						return false
					end
					local nx, ny = x + d[1], y + d[2]
					return inside(F, nx, ny) and not land[idx(F, nx, ny)] and not isPath(idx(F, nx, ny))
				end
				for y = 1, F.h do
					for x = 1, F.w do
						if not hit and edge(x, y) and not edge(x - px, y - py) and not skip[idx(F, x, y) * 4 + (d[1] + 1) * 2 + d[2] + 1] then
							local n = 0
							while edge(x + n * px, y + n * py) do
								n = n + 1
							end
							if n > maxRun then
								hit = {x = x, y = y, d = d, px = px, py = py, n = n}
							end
						end
					end
				end
				if hit then
					break
				end
			end
			if not hit then
				break
			end
			local done = false
			for _ = 1, 6 do
				local k = r:int(1, hit.n - 2)
				local ox, oy = hit.x + k * hit.px + hit.d[1], hit.y + k * hit.py + hit.d[2]
				local o = idx(F, ox, oy)
				if not isPath(o) and ox > 2 and oy > 2 and ox < F.w - 1 and oy < F.h - 1 then
					land[o] = true
					done = true
					break
				end
				-- at the grid's sea margin: bite two cells in instead (one cell of sea between land would come back as
				-- land: a water cell keeps two water sides), never a path cell or near a required point
				local cx, cy = ox - hit.d[1], oy - hit.d[2]
				local ok = k + 1 <= hit.n - 1
				for t = 0, 1 do
					local bx, by = cx + t * hit.px, cy + t * hit.py
					if isPath(idx(F, bx, by)) then
						ok = false
					end
					for _, q in ipairs(required) do
						if max(abs(q.x - bx), abs(q.y - by)) <= (q.r or 1) + 1 then
							ok = false
						end
					end
				end
				if ok then
					land[idx(F, cx, cy)], land[idx(F, cx + hit.px, cy + hit.py)] = nil, nil
					done = true
					break
				end
			end
			if not done then
				skip[idx(F, hit.x, hit.y) * 4 + (hit.d[1] + 1) * 2 + hit.d[2] + 1] = true
			end
		end
		F.sea, F.seaLand = {}, land
		for i = 1, F.w * F.h do
			if not land[i] and not (F.pathCell and F.pathCell[i]) then
				F.sea[i] = true
			end
			F.open[i] = true
		end
	end
	-- classify() turns the design (F.open) into cells and walkable tiles; run again after a reachability repair
	local function classify()
		-- cells: OPEN = the 8-neighbourhood of the design; rock (or walls in a dungeon) around it
		F.cell = newGrid(F.w, F.h, VOID)
		for i = 1, F.w * F.h do
			T2048()
			if F.open[i] then
				F.cell[i] = OPEN
			end
		end
		local function nearOpen(x, y, rad)
			for dy = -rad, rad do
				for dx = -rad, rad do
					local nx, ny = x + dx, y + dy
					if inside(F, nx, ny) and F.open[idx(F, nx, ny)] then
						return true
					end
				end
			end
			return false
		end
		if def.kind == "dungeon" then
			for y = 1, F.h do
				T()
				for x = 1, F.w do
					local i = idx(F, x, y)
					if F.cell[i] == VOID and nearOpen(x, y, 1) then
						F.cell[i] = WALL
					end
				end
			end
		else
			-- the floor reaches one cell past the design (those cells carry the rock edge pieces); rock rim behind it
			local grow = {}
			for y = 1, F.h do
				T()
				for x = 1, F.w do
					local i = idx(F, x, y)
					if F.cell[i] == VOID and nearOpen(x, y, 1) then
						grow[#grow + 1] = i
					end
				end
			end
			for _, i in ipairs(grow) do
				F.cell[i] = OPEN
			end
			-- rock within rimWidth of the floor, and every enclosed rock island whole (no holes of void inside the area);
			-- deep rock that reaches the grid border stays void (nothing is built there)
			local rim = theme.rimWidth or 2
			local deep = {}
			for y = 1, F.h do
				T()
				for x = 1, F.w do
					local i = idx(F, x, y)
					if F.cell[i] == VOID then
						if nearOpen(x, y, 1 + rim) then
							F.cell[i] = ROCK
						else
							deep[i] = true
						end
					end
				end
			end
			local outside = {}
			for y = 1, F.h do
				T()
				for x = 1, F.w do
					local i = idx(F, x, y)
					if deep[i] and not outside[i] and (x == 1 or y == 1 or x == F.w or y == F.h) then
						for j in pairs(flood(F, i, function(k) return deep[k] end)) do
							outside[j] = true
						end
					end
				end
			end
			for i in pairs(deep) do
				if not outside[i] then
					F.cell[i] = ROCK
				end
			end
		end
		-- walkable: open cells with no rock or wall around them (the edge cells carry blocking pieces)
		F.walk, F.blocked = {}, {}
		for y = 1, F.h do
			T()
			for x = 1, F.w do
				local i = idx(F, x, y)
				if F.cell[i] == OPEN then
					local ok = true
					for _, d in ipairs(D8) do
						local nx, ny = x + d[1], y + d[2]
						local c = inside(F, nx, ny) and F.cell[idx(F, nx, ny)] or VOID
						if c ~= OPEN and def.kind ~= "dungeon" then
							ok = false
						end
					end
					if ok then
						F.walk[i] = true
					end
				end
			end
		end
	end
	local function mainRegion()
		-- keep the region of the first required point; anything walkable elsewhere is closed with rock (a planned layout
		-- keeps every region that holds a zone or a required point: zones may be joined by a teleport only)
		local main = flood(F, idx(F, required[1].x, required[1].y), function(i) return F.walk[i] end)
		if lay.plan then
			local anchors = {}
			for _, q in ipairs(F.rooms or {}) do
				anchors[#anchors + 1] = idx(F, q.cx, q.cy)
			end
			for _, q in ipairs(required) do
				anchors[#anchors + 1] = idx(F, q.x, q.y)
			end
			for _, a in ipairs(anchors) do
				if F.walk[a] and not main[a] then
					for i in pairs(flood(F, a, function(j) return F.walk[j] end)) do
						main[i] = true
					end
				end
			end
		end
		return main
	end
	classify()
	local main = mainRegion()
	-- pockets: walkable regions cut off from the main region (O738); closed with rock below, or joined to the main
	-- region by the shortest carved link first when the plan asks for it (def.repairReach)
	local pockets = regions(F, function(i) return F.walk[i] and not main[i] end)
	local rs = {walk = 0, cut = 0, pockets = #pockets, repaired = 0, carved = 0, left = 0}
	for _ in pairs(F.walk) do
		rs.walk = rs.walk + 1
	end
	for _, q in ipairs(pockets) do
		rs.cut = rs.cut + q.n
	end
	rs.left = rs.cut
	if def.repairReach and #pockets > 0 then
		local rc = cfg.reachRepair or {}
		local carved = 0
		for _, q in ipairs(pockets) do
			if q.n >= (rc.minPocket or 4) then
				local path = A.linkPath(F, q.set, main, rc.margin or 3, F.rooms)
				if path then
					for _, i in ipairs(path) do
						if not F.open[i] then
							F.open[i] = true
							carved = carved + 1
						end
					end
				end
			end
		end
		if carved > 0 then
			classify()
			main = mainRegion()
			rs.carved, rs.left = carved, 0
			for _, q in ipairs(pockets) do
				if main[q.first] then
					rs.repaired = rs.repaired + 1
				else
					rs.left = rs.left + q.n
				end
			end
		end
	end
	F.reach = rs
	for i in pairs(F.walk) do
		if not main[i] then
			F.walk[i] = nil
			F.blocked[i] = true
		end
	end
end

-- outer corners of a shape (a cell with two perpendicular sides in the shape and the cell between them too) are
-- cut with chance pct, so blobs read round instead of boxy; is(i) tells the shape, cut(i) removes a cell
local function chamfer(F, r, cells, is, cut, pct)
	for _, i in ipairs(cells) do
		if is(i) then
			local x, y = xy(F, i)
			local s = {}
			for k, d in ipairs(D4) do
				s[k] = is(idx(F, x + d[1], y + d[2]))
			end
			local n = (s[1] and 1 or 0) + (s[2] and 1 or 0) + (s[3] and 1 or 0) + (s[4] and 1 or 0)
			if n == 2 and not (s[1] and s[3]) and not (s[2] and s[4]) and r:chance(pct) then
				cut(i)
			end
		end
	end
end

-- the water table of a def: cfg.water, or for a def.water.skin (O1054: "chasm", "lava") cfg.water[skin] read over
-- cfg.water (its own families, kinds, lip and shore; every other number the water's)
local function waterOf(cfg, def)
	local W = cfg.water
	local skin = def and def.water and def.water.skin
	if skin and type(W[skin]) == "table" and W[skin].fams then
		if getmetatable(W[skin]) == nil then
			setmetatable(W[skin], {__index = W})
		end
		return W[skin]
	end
	return W
end

-- veins (O1054, def.veins only): thin winding lines of a walkable crack family over the base floor, from pool to pool
-- (the owner's reference volcano hunts: lava cracks tie the pools together and point the way). The pools of one floor
-- are joined along the shortest tree of their centres, an edge at most def.veins.reach cells long; each vein is the
-- cheapest way between the two pools' halos over cells of the base floor (never on a pool, its ring of one cell, a
-- patch or a reserved cell), the cost of a cell 1 plus a coarse noise, so the line winds. def.veins.width 1 or 2. The
-- family: def.veins.family, else theme.vein, else the first patch family of the theme named in VEIN_FAMS; none: no vein.
local VEIN_FAMS = {"cracks", "hell_crack"}
local function veinPass(cfg, def, theme, r, F, reserved, base, opts)
	local V = def.veins
	local fam = V.family or theme.vein
	if not fam then
		for _, want in ipairs(VEIN_FAMS) do
			for _, pt in ipairs(theme.patches or {}) do
				if not fam and pt.family == want then
					fam = want
				end
			end
		end
	end
	if not fam or not cfg.families[fam] then
		return 0
	end
	local reach, width = V.reach or 40, V.width or 1
	-- the pools of this floor, by flood fill, in cell order
	local poolOf, pools = {}, {}
	for i = 1, F.w * F.h do
		T2048()
		if F.pool[i] and not poolOf[i] then
			local k = #pools + 1
			local cells, stack = {}, {i}
			poolOf[i] = k
			while #stack > 0 do
				local c = table.remove(stack)
				cells[#cells + 1] = c
				local x, y = xy(F, c)
				for _, d in ipairs(D4) do
					local nx, ny = x + d[1], y + d[2]
					if inside(F, nx, ny) then
						local j = idx(F, nx, ny)
						if F.pool[j] and not poolOf[j] then
							poolOf[j] = k
							stack[#stack + 1] = j
						end
					end
				end
			end
			local sx, sy = 0, 0
			for _, c in ipairs(cells) do
				local x, y = xy(F, c)
				sx, sy = sx + x, sy + y
			end
			pools[k] = {cells = cells, x = sx / #cells, y = sy / #cells}
		end
	end
	if #pools < 2 then
		return 0
	end
	-- the shortest tree of the pool centres (Kruskal, ties by index): pools closer than 6 cells count as one group with
	-- no vein between them; a vein joins two groups at most `reach` cells apart
	local pairs_ = {}
	for a = 1, #pools do
		for b = a + 1, #pools do
			local dx, dy = pools[a].x - pools[b].x, pools[a].y - pools[b].y
			pairs_[#pairs_ + 1] = {dx * dx + dy * dy, a, b}
		end
	end
	table.sort(pairs_, function(p, q)
		if p[1] ~= q[1] then
			return p[1] < q[1]
		end
		if p[2] ~= q[2] then
			return p[2] < q[2]
		end
		return p[3] < q[3]
	end)
	local up = {}
	local function find(a)
		while up[a] do
			a = up[a]
		end
		return a
	end
	local edges = {}
	for _, pq in ipairs(pairs_) do
		local ga, gb = find(pq[2]), find(pq[3])
		if ga ~= gb and pq[1] <= reach * reach then
			if pq[1] >= 36 then
				edges[#edges + 1] = {pq[2], pq[3], ga, gb}
			else
				up[gb] = ga
			end
		end
	end
	-- cells a vein may take: walkable base floor, off pools and their ring, off patches and reserved cells
	local function nearPool(i)
		local x, y = xy(F, i)
		for _, d in ipairs(D8) do
			local nx, ny = x + d[1], y + d[2]
			if inside(F, nx, ny) and F.pool[idx(F, nx, ny)] then
				return true
			end
		end
		return false
	end
	local function free(i)
		return F.walk[i] and F.fam[i] == base and not reserved[i] and not F.pool[i] and not nearPool(i)
	end
	-- the coarse noise of the cost: one value per 4 x 4 block, the same for every vein of the floor
	local noise = {}
	local function cost(i)
		local x, y = xy(F, i)
		local k = floor((x - 1) / 4) * 4096 + floor((y - 1) / 4)
		if not noise[k] then
			noise[k] = r:int(0, 6)
		end
		return 1 + noise[k]
	end
	-- the halo of a pool: the free cells two steps from it
	local function halo(k)
		local out, seen = {}, {}
		for _, c in ipairs(pools[k].cells) do
			local x, y = xy(F, c)
			for dy = -2, 2 do
				for dx = -2, 2 do
					local nx, ny = x + dx, y + dy
					if inside(F, nx, ny) then
						local j = idx(F, nx, ny)
						if not seen[j] and free(j) then
							seen[j] = true
							out[#out + 1] = j
						end
					end
				end
			end
		end
		table.sort(out)
		return out, seen
	end
	local made = 0
	for _, e in ipairs(edges) do
		if find(e[1]) ~= find(e[2]) then
			local src = halo(e[1])
			local _, goal = halo(e[2])
			-- Dial's algorithm over small integer costs (deterministic: the buckets are filled in cell order)
			local dist, prev, buckets = {}, {}, {}
			for _, i in ipairs(src) do
				dist[i] = 0
				prev[i] = false
				buckets[0] = buckets[0] or {}
				table.insert(buckets[0], i)
			end
			local found, d, maxd = nil, 0, reach * 12
			while not found and d <= maxd do
				local b = buckets[d]
				local h = 1
				while b and h <= #b and not found do
					T2048()
					local i = b[h]
					h = h + 1
					if dist[i] == d then
						if goal[i] then
							found = i
						else
							local x, y = xy(F, i)
							for _, dd in ipairs(D4) do
								local nx, ny = x + dd[1], y + dd[2]
								if inside(F, nx, ny) then
									local j = idx(F, nx, ny)
									if F.walk[j] and not F.pool[j] and not reserved[j] then
										-- over a patch or by a pool the line goes under the other ground (dearer, not painted)
										local nd = d + cost(j) + (free(j) and 0 or 4)
										if not dist[j] or nd < dist[j] then
											dist[j] = nd
											prev[j] = i
											buckets[nd] = buckets[nd] or {}
											table.insert(buckets[nd], j)
										end
									end
								end
							end
						end
					end
				end
				d = d + 1
			end
			if found then
				local i = found
				while i do
					local x, y = xy(F, i)
					if free(i) then
						F.fam[i] = fam
						F.ground[i] = r:weighted(weightedIds(cfg, opts, cfg.families[fam].grounds))
						made = made + 1
					end
					if width >= 2 then
						-- the second cell beside the line, on the side the line turns away from (east or south)
						local j = idx(F, x + 1, y)
						if inside(F, x + 1, y) and free(j) then
							F.fam[j] = fam
							F.ground[j] = r:weighted(weightedIds(cfg, opts, cfg.families[fam].grounds))
						end
					end
					i = prev[i]
				end
				up[find(e[2])] = find(e[1])
			end
		end
	end
	F.veins = (F.veins or 0) + made
	return made
end

-- tone patches (O1054, def.tones only; docs/MAP_GUIDE.md "Large tone patches"): a few big organic blobs, 6-20 tiles
-- across, of the theme's own second grounds (theme.tones, else the families of theme.patches, in their order), laid
-- before the small patches so the variety of a floor comes from the blobs. def.tones.count tones (2-4, at most as many
-- as the list holds), together def.tones.share percent of the walkable cells (default 30), radius def.tones.size
-- (default 3-8). A blob is a chain of 3-5 lobes with a rough rim, smoothed by its neighbours, only on base floor that
-- is walkable and not reserved, never next to another family (the patch rule), so every edge is one the theme already
-- borders. Integer maths only; a stream of its own. Returns the cells painted.
local function tonePass(def, theme, r, F, reserved, base, walkList, otherNear)
	local T = def.tones
	local list, seen = {}, {}
	for _, f in ipairs(theme.tones or {}) do
		if not seen[f] and f ~= base then
			seen[f] = true
			list[#list + 1] = f
		end
	end
	if #list == 0 then
		for _, pt in ipairs(theme.patches or {}) do
			if not seen[pt.family] and pt.family ~= base then
				seen[pt.family] = true
				list[#list + 1] = pt.family
			end
		end
	end
	local n = min(T.count or 3, #list)
	local nWalk = #walkList
	if n == 0 or nWalk == 0 then
		return 0
	end
	local size = T.size or {3, 8}
	local lo, hi = size[1], size[2]
	local per = floor(nWalk * (T.share or 30) / (100 * n))
	local total = 0
	for k = 1, n do
		local fam = list[k]
		local painted, guard = 0, 0
		while painted < per and guard < 80 do
			guard = guard + 1
			T2048()
			local c = walkList[r:int(1, nWalk)]
			if F.fam[c] == base and not reserved[c] then
				local cx, cy = xy(F, c)
				local inB, cells = {}, {}
				for _ = 1, r:int(3, 5) do
					local lr = r:int(lo, hi)
					for dy = -lr - 1, lr + 1 do
						for dx = -lr - 1, lr + 1 do
							local x, y = cx + dx, cy + dy
							if inside(F, x, y) and dx * dx + dy * dy <= lr * lr + r:int(0, lr) then
								local i = idx(F, x, y)
								if not inB[i] then
									inB[i] = true
									cells[#cells + 1] = i
								end
							end
						end
					end
					local d = D8[r:int(1, 8)]
					local step = r:int(max(1, floor(lr / 2)), lr)
					cx, cy = cx + d[1] * step, cy + d[2] * step
				end
				-- smooth twice: a cell stays with 4 or more of its 8 neighbours in the blob (no spikes, no thin necks)
				for _ = 1, 2 do
					local drop = {}
					for _, i in ipairs(cells) do
						if inB[i] then
							local x, y = xy(F, i)
							local m = 0
							for _, d in ipairs(D8) do
								if inside(F, x + d[1], y + d[2]) and inB[idx(F, x + d[1], y + d[2])] then
									m = m + 1
								end
							end
							if m < 4 then
								drop[#drop + 1] = i
							end
						end
					end
					for _, i in ipairs(drop) do
						inB[i] = nil
					end
				end
				local got = {}
				for _, i in ipairs(cells) do
					if inB[i] and F.walk[i] and F.fam[i] == base and not reserved[i] and not otherNear(i, fam) then
						got[#got + 1] = i
					end
				end
				for _, i in ipairs(got) do
					F.fam[i] = fam
				end
				painted = painted + #got
				-- no straight edge: a side run over 5 cells gets a bump out (where the blob may grow) or a bite of two in
				local function isIn(i)
					return F.fam[i] == fam
				end
				local function canAdd(i)
					return F.walk[i] and F.fam[i] == base and not reserved[i] and not otherNear(i, fam)
				end
				for _ = 1, 40 do
					local fixed = false
					for _, d in ipairs(D4) do
						local ax, ay = d[2], d[1]   -- along the side
						if ax < 0 or ay < 0 then
							ax, ay = -ax, -ay
						end
						for _, i in ipairs(got) do
							local x, y = xy(F, i)
							local function side(px, py)
								return inside(F, px, py) and isIn(idx(F, px, py))
									and not (inside(F, px + d[1], py + d[2]) and isIn(idx(F, px + d[1], py + d[2])))
							end
							-- a run starts here when the cell before it along the side is not a side cell
							if side(x, y) and not side(x - ax, y - ay) then
								local len = 1
								while side(x + ax * len, y + ay * len) do
									len = len + 1
								end
								if len > 5 then
									local h = floor(len / 2)
									local mx, my = x + ax * h, y + ay * h
									local o = idx(F, mx + d[1], my + d[2])
									if inside(F, mx + d[1], my + d[2]) and canAdd(o) and r:chance(50) then
										F.fam[o] = fam
										got[#got + 1] = o
										painted = painted + 1
									else
										for t = 0, 1 do
											local bx, by = mx - d[1] * t, my - d[2] * t
											local b = idx(F, bx, by)
											if inside(F, bx, by) and isIn(b) then
												F.fam[b] = base
												painted = painted - 1
											end
										end
									end
									fixed = true
								end
							end
						end
					end
					if not fixed then
						break
					end
				end
				chamfer(F, r, got, function(i) return F.fam[i] == fam end, function(i)
					F.fam[i] = base
					painted = painted - 1
				end, 60)
			end
		end
		total = total + painted
	end
	F.tones = (F.tones or 0) + total
	return total
end

-- grounds, patches, pools: fills F.fam (family name per cell) and F.ground (id per cell)
local function paintGrounds(cfg, def, theme, opts, r, F, reserved)
	F.fam, F.ground, F.pool = {}, {}, {}
	local base = theme.floor
	local rooms = def.kind == "dungeon" and F.rooms or {}
	-- dungeon rooms each get a floor family of their own; corridors and walls the corridor floor
	local roomFam = {}
	if def.kind == "mixed" and theme.mixedFloors then
		rooms = F.rooms or {}
	end
	if def.kind == "dungeon" or (def.kind == "mixed" and theme.mixedFloors) then
		for k, q in ipairs(rooms) do
			local list = (def.kind == "mixed" and theme.mixedFloors) or theme.roomFloors or {base}
			local fam = list[r:int(1, #list)]
			if q.kind == "boss" and theme.bossFloor then
				fam = theme.bossFloor
			end
			for y = q.y1, q.y2 do
				for x = q.x1, q.x2 do
					roomFam[idx(F, x, y)] = fam
				end
			end
		end
	end
	for i = 1, F.w * F.h do
		T2048()
		local c = F.cell[i]
		if c == OPEN or c == WALL then
			F.fam[i] = roomFam[i] or base
		elseif c == ROCK then
			F.fam[i] = theme.rock
		end
	end
	if F.water then
		local W = waterOf(cfg, def)
		for i = 1, F.w * F.h do
			local kind = F.water[i]
			if kind then
				F.fam[i] = W.fams[kind]
			end
		end
	end
	for i in pairs(F.ridge or {}) do
		F.fam[i] = cfg.ridges.family
	end
	-- patches of a second walkable ground (blobs on walkable cells, never next to another patch family)
	local function otherNear(i, fam)
		local x, y = xy(F, i)
		for _, d in ipairs(D8) do
			local nx, ny = x + d[1], y + d[2]
			if inside(F, nx, ny) then
				local f = F.fam[idx(F, nx, ny)]
				if f and f ~= fam and f ~= base and f ~= theme.rock then
					return true
				end
				if F.pool[idx(F, nx, ny)] then
					return true
				end
			end
		end
		return false
	end
	local walkList = {}
	for i = 1, F.w * F.h do
		T2048()
		if F.walk[i] then
			walkList[#walkList + 1] = i
		end
	end
	local nWalk = #walkList
	if def.tones then
		tonePass(def, theme, A.rng((def.seed or 1) * 37 + F.w * 631 + F.h * 3 + (F.k or 0) * 11), F, reserved, base,
			walkList, otherNear)
	end
	for _, pt in ipairs(theme.patches or {}) do
		local target = floor(nWalk * pt.share)
		local painted, guard = 0, 0
		while painted < target and guard < (pt.tries or 200) and nWalk > 0 do
			guard = guard + 1
			T()
			local c = walkList[r:int(1, nWalk)]
			local cx, cy = xy(F, c)
			local rad = r:int(pt.radius[1], pt.radius[2])
			local cells = {}
			blob(F, r, cx, cy, rad, function(i)
				if F.walk[i] and F.fam[i] == base and not reserved[i] then
					cells[#cells + 1] = i
				end
			end)
			-- smooth: a cell stays when at least 2 of its 4 sides are in the blob (no single-cell spikes)
			local inBlob = {}
			for _, i in ipairs(cells) do
				inBlob[i] = true
			end
			for _, i in ipairs(cells) do
				local x, y = xy(F, i)
				local n = 0
				for _, d in ipairs(D4) do
					if inBlob[idx(F, x + d[1], y + d[2])] then
						n = n + 1
					end
				end
				if (n >= 2 or i == c) and not otherNear(i, pt.family) then
					F.fam[i] = pt.family
					painted = painted + 1
				end
			end
			chamfer(F, r, cells, function(i) return F.fam[i] == pt.family end, function(i)
				F.fam[i] = base
				painted = painted - 1
			end, 60)
		end
	end
	-- pools: blocking grounds (lava) inside the walkable area, cell by cell so the area stays joined
	local function unpool(i)
		F.pool[i] = nil
		F.blocked[i] = nil
		F.walk[i] = true
		F.fam[i] = base
	end
	for _, pl in ipairs(theme.pools or {}) do
		local target = floor(nWalk * pl.share)
		local made, guard = 0, 0
		while made < target and guard < (pl.tries or 300) and nWalk > 0 do
			guard = guard + 1
			T()
			local c = walkList[r:int(1, nWalk)]
			local cx, cy = xy(F, c)
			local rad = r:int(pl.radius[1], pl.radius[2])
			local cells, placed = {}, {}
			blob(F, r, cx, cy, rad, function(i)
				cells[#cells + 1] = i
			end)
			table.sort(cells, function(a, b)
				local ax, ay = xy(F, a)
				local bx, by = xy(F, b)
				local da = (ax - cx) * (ax - cx) + (ay - cy) * (ay - cy)
				local db = (bx - cx) * (bx - cx) + (by - cy) * (by - cy)
				if da ~= db then
					return da < db
				end
				return a < b
			end)
			for _, i in ipairs(cells) do
				local x, y = xy(F, i)
				local ok = F.walk[i] and F.fam[i] == base and not reserved[i] and not F.path[i]
				if ok then
					-- every neighbour walkable floor or pool (a pool never touches rock or a patch)
					for _, d in ipairs(D8) do
						local j = idx(F, x + d[1], y + d[2])
						if not (F.walk[j] or F.pool[j]) or (F.fam[j] ~= base and not F.pool[j]) or reserved[j] then
							ok = false
						end
					end
				end
				if ok and simple(F, i) then
					blockCell(F, i)
					F.pool[i] = true
					F.fam[i] = pl.family
					placed[#placed + 1] = i
				end
			end
			chamfer(F, r, placed, function(i) return F.pool[i] end, unpool, 70)
			-- no slivers: a pool cell needs two pool sides, a pool at least 4 cells (else the floor comes back)
			local changed = true
			while changed do
				changed = false
				for _, i in ipairs(placed) do
					if F.pool[i] then
						local x, y = xy(F, i)
						local n = 0
						for _, d in ipairs(D4) do
							if F.pool[idx(F, x + d[1], y + d[2])] then
								n = n + 1
							end
						end
						if n < 2 then
							unpool(i)
							changed = true
						end
					end
				end
			end
			local left = 0
			for _, i in ipairs(placed) do
				if F.pool[i] then
					left = left + 1
				end
			end
			if left < 4 then
				for _, i in ipairs(placed) do
					if F.pool[i] then
						unpool(i)
					end
				end
				left = 0
			end
			made = made + left
		end
	end
	-- ground ids: a weighted pick of the family's grounds (several ids per block, as the guide asks)
	for i = 1, F.w * F.h do
		T2048()
		local fam = F.fam[i]
		if fam then
			local fd = cfg.families[fam]
			F.ground[i] = r:weighted(weightedIds(cfg, opts, fd.grounds))
		end
	end
	if def.veins then
		-- after the ground picks, with a stream of its own: the rest of the floor keeps the tiles it has without veins
		veinPass(cfg, def, theme, A.rng((def.seed or 1) * 31 + F.w * 977 + F.h + (F.k or 0) * 7), F, reserved, base, opts)
	end
end

-- void lips (O906): at opts.clientPair >= cfg.voidlip.pair the rule of a sky floor `over` over a void (a family of
-- cfg.voidlip.under: the O857 void and the kit void of O885) is the floor's lip set of cfg.voidlip.borders; below that pair
-- nil and nothing of cfg.voidlip is read. cfg itself is never changed here, so one cfg serves an older pair afterwards
-- with its old bytes.
local function voidLip(cfg, opts, over, under)
	local V = cfg.voidlip
	if not (V and under and V.under[under] and (opts and opts.clientPair or 0) >= V.pair) then
		return nil
	end
	return V.borders[over]
end

-- the edge of a floor of hell at opts.clientPair >= cfg.realms.rim.pair: the crust set of cfg.realms.rim.borders in place
-- of the grey pieces of its own set; below that pair nil. cfg itself is never changed here
local function realmRim(cfg, opts, over)
	local R = cfg.realms and cfg.realms.rim
	if not (R and (opts and opts.clientPair or 0) >= R.pair) then
		return nil
	end
	return R.borders[over]
end

-- the pieces of a border set: cfg.pieces, a void lip set of cfg.voidlip (O906), or a set of cfg.nature (the rim of hell)
local function piecesOf(cfg, name)
	return cfg.pieces[name] or (cfg.voidlip and cfg.voidlip.pieces[name]) or (cfg.nature and cfg.nature.pieces[name])
end

-- borders over each tile from the higher families around it, then the wall pieces of a dungeon
local function paintBorders(cfg, def, theme, opts, F)
	F.items = {}
	for i = 1, F.w * F.h do
		T2048()
		F.items[i] = {}
	end
	local fams = cfg.families
	for y = 1, F.h do
		T()
		for x = 1, F.w do
			local i = idx(F, x, y)
			local f = F.fam[i]
			if f then
				local zf = fams[f].z
				local over = {}
				for _, d in ipairs(D8) do
					local nx, ny = x + d[1], y + d[2]
					local g = inside(F, nx, ny) and F.fam[idx(F, nx, ny)] or nil
					if g and g ~= f and fams[g].z > zf and not over[g] then
						local set = voidLip(cfg, opts, g, f) or realmRim(cfg, opts, g) or (cfg.borders[g] and (cfg.borders[g][f] or cfg.borders[g]["*"]))
						if set then
							over[g] = set
						end
					end
				end
				local list = {}
				for g, set in pairs(over) do
					list[#list + 1] = {g = g, set = set}
				end
				table.sort(list, function(a, b)
					return fams[a.g].z < fams[b.g].z
				end)
				for _, e in ipairs(list) do
					local function is(dx, dy)
						local nx, ny = x + dx, y + dy
						return inside(F, nx, ny) and F.fam[idx(F, nx, ny)] == e.g
					end
					local pieces = A.borderPieces(is(0, -1), is(1, 0), is(0, 1), is(-1, 0), is(1, -1), is(-1, -1), is(1, 1),
						is(-1, 1))
					local set = piecesOf(cfg, e.set)
					for _, name in ipairs(pieces) do
						local id = idOf(cfg, opts, set[name])
						if id then
							local list2 = F.items[i]
							list2[#list2 + 1] = id
						end
					end
				end
			end
		end
	end
	if def.kind == "dungeon" then
		local ws = cfg.walls[theme.wall]
		for y = 1, F.h do
			T()
			for x = 1, F.w do
				local i = idx(F, x, y)
				if F.cell[i] == WALL then
					local function isW(dx, dy)
						local nx, ny = x + dx, y + dy
						return inside(F, nx, ny) and F.cell[idx(F, nx, ny)] == WALL
					end
					local kind = A.wallPiece(isW(0, -1), isW(1, 0), isW(0, 1), isW(-1, 0))
					F.wallKind = F.wallKind or {}
					F.wallKind[i] = kind
				end
			end
		end
		F.wallSet = ws
	end
end

-- paths: the shortest walks from the arrival to the links, the boss and the rooms (kept free of obstacles)
local function markPaths(F, from, targets, fast)
	F.path = {}
	if fast then
		-- one breadth-first search from the entry and a walk back along it for each target (big layouts: the rifts)
		local parent, queue, head = {[from] = from}, {from}, 1
		while head <= #queue do
			T2048()
			local i = queue[head]
			head = head + 1
			local x, y = xy(F, i)
			for _, d in ipairs(D8) do
				local nx, ny = x + d[1], y + d[2]
				if inside(F, nx, ny) then
					local j = idx(F, nx, ny)
					if parent[j] == nil and F.walk[j] then
						parent[j] = i
						queue[#queue + 1] = j
					end
				end
			end
		end
		for _, t in ipairs(targets) do
			local i = parent[t] and t or nil
			while i and not F.path[i] do
				F.path[i] = true
				i = i ~= from and parent[i] or nil
			end
		end
		F.path[from] = true
		return
	end
	for _, t in ipairs(targets) do
		T()
		local p = pathBetween(F, from, t, function(i) return F.walk[i] end)
		for _, i in ipairs(p or {}) do
			F.path[i] = true
		end
	end
end

local function addItem(F, i, id)
	local list = F.items[i]
	list[#list + 1] = id
end

-- ---------------------------------------------------------------- decoration fit (areagen_config.lua `fit`, O428)
-- Only with def.decorFit. F.fit = {sizes = {[id] = {w, h}}, defaults, floor = {[i] = true} (the floor before any piece
-- blocks a tile), covered = {[i] = true} (floor a wall piece draws over), deco = {{i, id, w, h, kind}}}.
local function fitSizes(cfg, opts)
	local out = {}
	for key, wh in pairs((cfg.fit and cfg.fit.sizes) or {}) do
		local id = idOf(cfg, opts, key)
		if id then
			out[id] = wh
		end
	end
	return out
end

-- tfit: the theme's own `fit` (the crypt kit, O886): sizes by server id and `clear`, the free ring round a piece bigger
-- than one tile (it never stands against a wall or the room's edge)
local function fitStart(cfg, def, opts, F, tfit)
	local fit = {sizes = fitSizes(cfg, opts), defaults = (cfg.fit and cfg.fit.defaults) or {}, floor = {}, covered = {},
		deco = {}, wall = def.wallSize or 1, clear = tfit and tfit.clear or 0}
	for id, wh in pairs(tfit and tfit.sizes or {}) do
		fit.sizes[id] = wh
	end
	for i in pairs(F.walk) do
		fit.floor[i] = true
	end
	-- a wall piece of size S draws over the S-1 tiles to its west and north (and the ones between)
	for i in pairs(F.wallKind or {}) do
		local x, y = xy(F, i)
		for a = 0, fit.wall - 1 do
			for b = 0, fit.wall - 1 do
				if a + b > 0 and inside(F, x - a, y - b) then
					fit.covered[idx(F, x - a, y - b)] = true
				end
			end
		end
	end
	F.fit = fit
end

local function fitSize(F, id, cls)
	local wh = F.fit.sizes[id] or F.fit.defaults[cls] or {1, 1}
	return wh[1], wh[2]
end

-- the whole footprint of a w x h piece anchored at cell i is floor, not covered by a wall piece, and (but the anchor)
-- not taken by another piece; with F.fit.clear a piece bigger than one tile also keeps that many floor tiles round it
-- (no wall, no rock, nothing outside the room)
local function fitFootprint(F, i, w, h)
	local x, y = xy(F, i)
	local taken = F.hasDeco or {}
	for a = 0, w - 1 do
		for b = 0, h - 1 do
			local nx, ny = x - a, y - b
			if not inside(F, nx, ny) then
				return false
			end
			local j = idx(F, nx, ny)
			if not F.fit.floor[j] or F.fit.covered[j] or ((a > 0 or b > 0) and taken[j]) then
				return false
			end
		end
	end
	local c = F.fit.clear or 0
	if c > 0 and w * h > 1 then
		for a = -c, w - 1 + c do
			for b = -c, h - 1 + c do
				local nx, ny = x - a, y - b
				if not inside(F, nx, ny) or not F.fit.floor[idx(F, nx, ny)] then
					return false
				end
			end
		end
	end
	return true
end

-- one ground family under the footprint and around it: no border piece on the tiles, and every floor tile of the 8
-- neighbours of each has the family of the tile (no lone patch tile, no patch edge under a piece)
local function fitUniform(F, i, w, h)
	local x, y = xy(F, i)
	for a = 0, w - 1 do
		for b = 0, h - 1 do
			local j = idx(F, x - a, y - b)
			if #F.items[j] > 0 then
				return false
			end
			local fam = F.fam[j]
			for _, d in ipairs(D8) do
				local nx, ny = x - a + d[1], y - b + d[2]
				if inside(F, nx, ny) then
					local k = idx(F, nx, ny)
					if F.fit.floor[k] and F.fam[k] ~= fam then
						return false
					end
				end
			end
		end
	end
	return true
end

local function fitMark(F, i, id, w, h, kind)
	local x, y = xy(F, i)
	for a = 0, w - 1 do
		for b = 0, h - 1 do
			F.hasDeco[idx(F, x - a, y - b)] = true
		end
	end
	local d = F.fit.deco
	d[#d + 1] = {i = i, id = id, w = w, h = h, kind = kind}
end

-- decoration: clusters of walkable pieces, single pieces, blocking obstacles; never on paths or reserved cells
local function decorate(cfg, theme, opts, r, F, reserved, stats)
	local walkList = {}
	for i = 1, F.w * F.h do
		T2048()
		if F.walk[i] then
			walkList[#walkList + 1] = i
		end
	end
	local n = #walkList
	if n == 0 then
		return
	end
	local deco = theme.decor or {}
	local hasDeco = {}
	F.hasDeco = hasDeco
	local function free(i)
		return F.walk[i] and not reserved[i] and not F.path[i] and not hasDeco[i] and not (F.fit and F.fit.covered[i])
	end
	-- 1. clusters
	local clusters = deco.clusters or {}
	for _, cl in ipairs(clusters) do
		local count = floor(n * cl.per1000 / 1000)
		local rows = weightedIds(cfg, opts, cl.items)
		for _ = 1, count do
			T2048()
			local c = walkList[r:int(1, n)]
			local cx, cy = xy(F, c)
			local k = r:int(cl.size[1], cl.size[2])
			for _ = 1, k * 3 do
				if k <= 0 then
					break
				end
				local x, y = cx + r:int(-cl.radius, cl.radius), cy + r:int(-cl.radius, cl.radius)
				if inside(F, x, y) then
					local i = idx(F, x, y)
					if free(i) and #rows > 0 then
						local id = r:weighted(rows)
						addItem(F, i, id)
						hasDeco[i] = true
						if F.fit then
							fitMark(F, i, id, 1, 1, "decor")
						end
						stats.deco = stats.deco + 1
						k = k - 1
					end
				end
			end
		end
	end
	-- 2. single walkable pieces, spread evenly: one draw per 4x4 block cell list
	local rows = weightedIds(cfg, opts, deco.scatter)
	local share = deco.share or 0
	if #rows > 0 and share > 0 then
		for _, i in ipairs(walkList) do
			T2048()
			if free(i) and r:int(1, 10000) <= share * 10000 then
				local id = r:weighted(rows)
				local w, h = 1, 1
				if F.fit and (F.fit.clear or 0) > 0 then
					w, h = fitSize(F, id, "decor")
				end
				if w * h == 1 or fitFootprint(F, i, w, h) then
					addItem(F, i, id)
					hasDeco[i] = true
					if F.fit then
						fitMark(F, i, id, w, h, "decor")
					end
					stats.deco = stats.deco + 1
				end
			end
		end
	end
	-- 3. blocking obstacles (boulders, dead trees): off the paths, never next to another one, the area stays joined
	local obs = weightedIds(cfg, opts, theme.obstacles and theme.obstacles.items)
	local oshare = theme.obstacles and theme.obstacles.share or 0
	if #obs > 0 and oshare > 0 then
		local order = {}
		for k = 1, n do
			order[k] = walkList[k]
		end
		r:shuffle(order)
		local target = floor(n * oshare)
		local made = 0
		for _, i in ipairs(order) do
			if made >= target then
				break
			end
			T2048()
			if free(i) then
				local x, y = xy(F, i)
				local ok = true
				for _, d in ipairs(D8) do
					local j = idx(F, x + d[1], y + d[2])
					if not F.walk[j] or reserved[j] then
						ok = false
					end
				end
				local id, ow, oh
				if ok and F.fit then
					id = r:weighted(obs)
					ow, oh = fitSize(F, id, "obstacles")
					ok = fitFootprint(F, i, ow, oh)
				end
				if ok and simple(F, i) then
					id = id or r:weighted(obs)
					addItem(F, i, id)
					blockCell(F, i)
					hasDeco[i] = true
					if F.fit then
						fitMark(F, i, id, ow, oh, "obstacle")
					end
					stats.deco = stats.deco + 1
					made = made + 1
				end
			end
		end
	end
	F.hasDeco = hasDeco
end

-- cloud rafts moored at the edge (O885, theme.rafts = {per1000, spacing, items}): one item on a rock tile, its cells
-- (cfg.skykit.raftCells[id], W x H) the rock tiles W .. 1 west and H .. 1 north of it, none of them next to a walkable tile
-- (the floor's rim pieces stay seen), one of them within two tiles of the floor; spaced out
local function placeRafts(cfg, theme, opts, r, F, stats)
	local R = theme.rafts
	if not R then
		return
	end
	local rows = weightedIds(cfg, opts, R.items)
	local cells = cfg.skykit and cfg.skykit.raftCells or {}
	local nWalk = 0
	for i = 1, F.w * F.h do
		if F.walk[i] then
			nWalk = nWalk + 1
		end
	end
	local target = floor(nWalk * R.per1000 / 1000 + 0.5)
	if #rows == 0 or target == 0 then
		return
	end
	local function rockAt(x, y)
		return x >= 1 and y >= 1 and x <= F.w and y <= F.h and F.fam[idx(F, x, y)] == theme.rock
	end
	local function walkAt(x, y)
		return x >= 1 and y >= 1 and x <= F.w and y <= F.h and F.walk[idx(F, x, y)]
	end
	local cand = {}
	for i = 1, F.w * F.h do
		T2048()
		if F.fam[i] == theme.rock and not F.walk[i] then
			cand[#cand + 1] = i
		end
	end
	r:shuffle(cand)
	local placed, made = {}, 0
	for _, i in ipairs(cand) do
		if made >= target then
			break
		end
		T2048()
		local x, y = xy(F, i)
		local id = r:weighted(rows)
		local wh = cells[id] or {1, 1}
		local ok, near = true, false
		for _, p in ipairs(placed) do
			if abs(p[1] - x) < R.spacing and abs(p[2] - y) < R.spacing then
				ok = false
			end
		end
		for cy = y - wh[2], y - 1 do
			for cx = x - wh[1], x - 1 do
				if ok and not rockAt(cx, cy) then
					ok = false
				end
				for dy = -2, 2 do
					for dx = -2, 2 do
						if ok and walkAt(cx + dx, cy + dy) then
							if abs(dx) <= 1 and abs(dy) <= 1 then
								ok = false
							else
								near = true
							end
						end
					end
				end
			end
		end
		if ok and near then
			addItem(F, i, id)
			placed[#placed + 1] = {x, y}
			stats.deco = stats.deco + 1
			made = made + 1
		end
	end
end

-- pieces against the walls (a walkable cell next to the edge), spaced out: the lights, then the furniture (props);
-- in a dungeon never in a corridor (they would narrow it), only in the rooms
local function edgePieces(cfg, theme, opts, r, F, reserved, stats, L, statKey)
	local cls = statKey == "lights" and "lights" or "props"
	if not L then
		return
	end
	local rows = weightedIds(cfg, opts, L.items)
	if #rows == 0 then
		return
	end
	local cand, nWalk = {}, 0
	-- with F.fit.clear a big piece stands a free tile off the wall: a candidate is a tile with an edge within reach of
	-- the biggest footprint and its ring (the one-tile pieces still ask for the edge next to them, below)
	local reach = (F.fit and (F.fit.clear or 0) > 0) and (2 + F.fit.clear) or 0
	local function edgeAt(x, y)
		local j = idx(F, x, y)
		return not F.walk[j] and not F.pool[j]
	end
	for i = 1, F.w * F.h do
		T2048()
		if F.walk[i] then
			nWalk = nWalk + 1
			local x, y = xy(F, i)
			local edge = false
			for _, d in ipairs(D4) do
				if edgeAt(x + d[1], y + d[2]) then
					edge = true
				end
			end
			for a = -reach, reach do
				for b = -reach, reach do
					if not edge and inside(F, x + a, y + b) and edgeAt(x + a, y + b) then
						edge = true
					end
				end
			end
			if edge and not reserved[i] and not F.path[i] and not F.hasDeco[i] and not (F.corridor and F.corridor[i])
				and not (F.fit and F.fit.covered[i]) then
				cand[#cand + 1] = i
			end
		end
	end
	r:shuffle(cand)
	local target = floor(nWalk * L.per100 / 100 + 0.5)
	local placed = {}
	local made = 0
	for _, i in ipairs(cand) do
		if made >= target then
			break
		end
		T2048()
		local x, y = xy(F, i)
		local near = false
		for _, p in ipairs(placed) do
			if abs(p[1] - x) < L.spacing and abs(p[2] - y) < L.spacing then
				near = true
				break
			end
		end
		local id, w, h
		if not near and F.fit and F.walk[i] and not F.hasDeco[i] then
			-- the footprint is floor no wall piece draws over, on one ground family (areagen_config.lua `fit`)
			id = r:weighted(rows)
			w, h = fitSize(F, id, cls)
			if not (fitFootprint(F, i, w, h) and fitUniform(F, i, w, h)) then
				near = true
			elseif reach > 0 and w * h == 1 then
				local hug = false
				for _, d in ipairs(D4) do
					if edgeAt(x + d[1], y + d[2]) then
						hug = true
					end
				end
				near = not hug
			end
		end
		if not near and F.walk[i] and not F.hasDeco[i] and simple(F, i) then
			id = id or r:weighted(rows)
			addItem(F, i, id)
			if L.blocking ~= false then
				blockCell(F, i)
			end
			F.hasDeco[i] = true
			if F.fit then
				fitMark(F, i, id, w, h, cls == "lights" and "light" or "prop")
			end
			placed[#placed + 1] = {x, y}
			made = made + 1
		end
	end
	stats[statKey] = stats[statKey] + made
end

-- spawn points: Poisson-disc spread over the walkable cells away from the arrival, holes and ladders
local function spawns(cfg, def, r, F, safe, model, floorNo)
	local sp = def.spawns
	local cand = {}
	local hunt = 0
	for i = 1, F.w * F.h do
		T2048()
		if F.walk[i] and not safe[i] then
			hunt = hunt + 1
			cand[#cand + 1] = i
		end
	end
	r:shuffle(cand)
	-- in a dungeon the rooms fill first, the corridors only take what the rooms cannot hold
	if F.corridor then
		local rooms, halls = {}, {}
		for _, i in ipairs(cand) do
			if F.corridor[i] then
				halls[#halls + 1] = i
			else
				rooms[#rooms + 1] = i
			end
		end
		for _, i in ipairs(halls) do
			rooms[#rooms + 1] = i
		end
		cand = rooms
	end
	local target = floor(hunt * sp.density / 100 + 0.5)
	local out, monsters = {}, 0
	-- a cap per room (monsters per 100 walkable tiles), so no room is packed while another stays empty
	local roomCap, roomHas = {}, {}
	if F.roomIdx and sp.roomCap then
		local roomWalk = {}
		for _, i in ipairs(cand) do
			local k = F.roomIdx[i]
			if k then
				roomWalk[k] = (roomWalk[k] or 0) + 1
			end
		end
		for k, n in pairs(roomWalk) do
			roomCap[k] = max(1, floor(n * sp.roomCap / 100 + 0.5))
		end
	end
	local grid = {}
	local cell = sp.minDistance
	local function key(x, y)
		return floor(x / cell) * 4096 + floor(y / cell)
	end
	for _, i in ipairs(cand) do
		if monsters >= target then
			break
		end
		local x, y = xy(F, i)
		local ok = true
		local gx, gy = floor(x / cell), floor(y / cell)
		for ax = gx - 1, gx + 1 do
			for ay = gy - 1, gy + 1 do
				for _, q in ipairs(grid[ax * 4096 + ay] or {}) do
					local ddx, ddy = q[1] - x, q[2] - y
					if ddx * ddx + ddy * ddy < sp.minDistance * sp.minDistance then
						ok = false
					end
				end
			end
		end
		local room = F.roomIdx and F.roomIdx[i]
		if ok and room and roomCap[room] and (roomHas[room] or 0) >= roomCap[room] then
			ok = false
		end
		if ok then
			local k = key(x, y)
			grid[k] = grid[k] or {}
			grid[k][#grid[k] + 1] = {x, y}
			local count = r:chance(sp.packChance or 0) and r:int(sp.packMin or 2, sp.packMax or 2) or 1
			count = min(count, target - monsters)
			if room and roomCap[room] then
				count = max(1, min(count, roomCap[room] - (roomHas[room] or 0)))
				roomHas[room] = (roomHas[room] or 0) + count
			end
			local pos = absPos(model, F, x, y)
			out[#out + 1] = {x = pos.x, y = pos.y, z = pos.z, monster = r:weighted(sp.monsters),
				level = r:int(sp.level[1], sp.level[2]), count = count, spawntime = sp.spawntime, floor = floorNo}
			monsters = monsters + count
		end
	end
	return out, monsters, hunt
end

-- ====================================================================== water (O739)
-- Rivers, lakes, shores, bridges and fords, only for a def with `water` (off when absent: no draw, no change):
--   def.water = {rivers = {{course = "west-east" | "north-south", floor = k, width = {a, b}, at = pct}},
--                lakes = {{floor = k, x = cx, y = cy, radius = {a, b}}}, fords = n}
-- A river is a band of deep water that wanders from one edge of the grid to the other; a lake an irregular blob (a
-- disc and 1-3 lobes, rough rim). Water lies on walkable floor only, never within cfg.water.dry of a required point,
-- a zone centre or a reserved cell. Every land pocket the water cuts off (cfg.water.minLand+ tiles, or holding a
-- required point or a zone centre) gets a straight crossing over the shortest water run, a corridor end first: the
-- first crossing of a river a bridge (wooden planks), then fords (shallow walkable water) up to def.water.fords, then
-- bridges; smaller pockets drown. A river nobody had to cross still gets one bridge, and fords are added up to
-- def.water.fords (cfg.water.spacing apart). Crossing cells and the land around both ends are reserved (no
-- decoration) and safe (no spawn). Shore pieces (A.shorePieces) go on every water tile next to land.
-- F.water[i] = "deep" | "ford" | "bridge"; F.waterStats the numbers (model.water).
-- Islands (O1054): def.water.sea = {floor = k} floods that floor as one sea: the cells the design left closed open
-- first (buildFloor), then turn to deep water, the plan's paths off the zones to bridges (one crossing each run), and
-- an island no path reaches gets a straight crossing like any cut-off pocket. def.water.skin = "lava": a lava sea.

-- The shore pieces of one water tile from which of its 8 neighbours are land (the pack shores: pieces named after
-- the land sides, `in_` pieces for two or more sides, a corner piece for land on a diagonal whose sides are water)
function A.shorePieces(n, e, s, w, ne, nw, se, sw)
	local name
	local k = (n and 1 or 0) + (e and 1 or 0) + (s and 1 or 0) + (w and 1 or 0)
	if k == 4 then
		name = "in_nsew"
	elseif k == 3 then
		name = not w and "in_nse" or not s and "in_new" or not e and "in_nsw" or "in_sew"
	elseif k == 2 then
		name = (n and s) and "in_ns" or (e and w) and "in_ew" or ("in_" .. (n and "n" or "s") .. (e and "e" or "w"))
	elseif k == 1 then
		name = n and "n" or e and "e" or s and "s" or "w"
	end
	local out = {}
	if name then
		out[1] = name
	end
	if ne and not n and not e then
		out[#out + 1] = "ne"
	end
	if nw and not n and not w then
		out[#out + 1] = "nw"
	end
	if se and not s and not e then
		out[#out + 1] = "se"
	end
	if sw and not s and not w then
		out[#out + 1] = "sw"
	end
	return out
end

-- the water families of a def's water table, added to cfg.families on first use (a def without water never touches
-- cfg); a chasm's lip joins cfg.borders as the rule of every walkable family over the pit
local function waterFamilies(cfg, def)
	local W = waterOf(cfg, def)
	for name, d in pairs(W.families) do
		if not cfg.families[name] then
			cfg.families[name] = d
		end
	end
	if W.lip then
		local pit = W.fams.deep
		local names = {}
		for name, d in pairs(cfg.families) do
			if d.walk ~= false and name ~= W.fams.bridge then
				names[#names + 1] = name
			end
		end
		table.sort(names)
		for _, name in ipairs(names) do
			local B = cfg.borders[name]
			if W.like then
				-- a lava sea: the floor's own edge over lava, else its "*" edge (read without a rule), else the lip
				local set = B and B[W.like] or (not (B and B["*"]) and W.lip)
				if set and not (B and B[pit]) then
					cfg.borders[name] = B or {}
					cfg.borders[name][pit] = set
				end
			else
				cfg.borders[name] = B or {}
				if not cfg.borders[name][pit] then
					cfg.borders[name][pit] = W.lip
				end
			end
		end
	end
	return W
end

-- sky (O857): the ruined heaven of client pair 97 (cfg.sky). A def whose theme is one of cfg.sky.themes gets the sky
-- families, borders, pieces, walls and its theme added to cfg on first use; it needs opts.clientPair >= cfg.sky.pair
-- (the items are not in an older client). The realms of O863 (cfg.realms, pair 98): a def of one of cfg.realms.themes
-- gets the sky parts and then the realms parts (it lays the O857 void, faces, walls and decor too) and needs
-- opts.clientPair >= cfg.realms.pair. The library nature of O880 (cfg.nature, pair 103): a def of one of
-- cfg.nature.themes gets the nature parts alone (no sky part) and needs opts.clientPair >= cfg.nature.pair; the abyss and the
-- astral heaven of O1121 (cfg.tworealms, pair 123), the land of rot and the blighted crypt of O1170 (cfg.rotrealms, pair 125) the same way. A def of any
-- other theme never touches cfg.
-- The sky island kit of O885 (cfg.skykit, pair 104): a def of theme sky_isle gets the sky parts and the kit parts and needs
-- opts.clientPair >= cfg.skykit.pair; a def of sky_ruin or sky_heaven with opts.clientPair at least that pair also gets the
-- kit parts, and themeOf lays cfg.skykit.overlays[theme] over its theme (below the pair nothing of the kit is read).
local function mergeParts(cfg, P)
	for _, part in ipairs({"families", "borders", "pieces", "walls", "themes"}) do
		for name, d in pairs(P[part] or {}) do
			if not cfg[part][name] then
				cfg[part][name] = d
			end
		end
	end
end

-- the kit parts, and the kit's cloud rim as the edge of the O857 / O863 floors over the kit void (borderAdds: a rule a
-- floor lacks is added in a copy of its table, a rule it has is kept)
local function mergeKit(cfg, K)
	mergeParts(cfg, K)
	for over, adds in pairs(K.borderAdds or {}) do
		local cur = cfg.borders[over]
		if cur then
			local need = false
			for under in pairs(adds) do
				if not cur[under] then
					need = true
				end
			end
			if need then
				local t = {}
				for k, v in pairs(cur) do
					t[k] = v
				end
				for k, v in pairs(adds) do
					if not t[k] then
						t[k] = v
					end
				end
				cfg.borders[over] = t
			end
		end
	end
end

-- crypt kit (O886): the crypt kit of client pair 105 (cfg.cryptkit). A def of one of cfg.cryptkit.themes needs
-- opts.clientPair >= cfg.cryptkit.pair; a def of a theme of cfg.cryptkit.upgrade (the crypt hunts) takes the kit theme named
-- there only with that pair and keeps its own below it. The kit parts join cfg only then. Returns the theme to use.
local function cryptPart(cfg, def, opts)
	local C = cfg.cryptkit
	local theme = def and def.theme
	if not (C and theme) then
		return theme
	end
	local have = opts and opts.clientPair or 0
	local up = C.upgrade and C.upgrade[theme]
	if C.themes[theme] then
		assert(have >= C.pair, string.format("theme %s needs client pair %d (opts.clientPair %d)", theme, C.pair, have))
	elseif not (up and have >= C.pair) then
		return theme
	end
	mergeParts(cfg, C)
	return up or theme
end

-- does the def take the kit (O885)? asserts the pair for the kit's own themes
local function kitWanted(cfg, def, opts)
	local K = cfg.skykit
	local theme = def and def.theme
	if not (K and theme) then
		return false
	end
	local have = opts and opts.clientPair or 0
	if K.themes[theme] then
		assert(have >= K.pair, string.format("theme %s needs client pair %d (opts.clientPair %d)", theme, K.pair, have))
		return true
	end
	return K.overlays ~= nil and K.overlays[theme] ~= nil and have >= K.pair
end

local function skyPart(cfg, def, opts)
	local S, R, N = cfg.sky, cfg.realms, cfg.nature
	local theme = def and def.theme
	local K = cfg.skykit
	if kitWanted(cfg, def, opts) and K.themes[theme] then
		if S then
			mergeParts(cfg, S)
		end
		mergeKit(cfg, K)
		return
	end
	for _, P in ipairs({N or false, cfg.tworealms or false, cfg.rotrealms or false}) do      -- the sets that need no sky part (O880, O1121, O1170)
		if P and theme and P.themes[theme] then
			local have = opts and opts.clientPair or 0
			assert(have >= P.pair, string.format("theme %s needs client pair %d (opts.clientPair %d)", theme, P.pair, have))
			mergeParts(cfg, P)
			return
		end
	end
	local isSky = S and theme and S.themes[theme]
	local isRealm = R and theme and R.themes[theme]
	if not (isSky or isRealm) then
		return cryptPart(cfg, def, opts)
	end
	local have = opts and opts.clientPair or 0
	local need = isRealm and math.max(R.pair, S and S.pair or 0) or S.pair
	assert(have >= need, string.format("theme %s needs client pair %d (opts.clientPair %d)", theme, need, have))
	if S then
		mergeParts(cfg, S)
	end
	if isRealm then
		mergeParts(cfg, R)
	end
	if kitWanted(cfg, def, opts) then
		mergeKit(cfg, K)
	end
	return theme
end

-- the theme of a def: cfg.themes[def.theme], or at the kit's pair (O885) that theme with cfg.skykit.overlays[def.theme]
-- laid over it (a scalar replaces, addPatches / addObstacles / addProps / addLights join the end of the base lists); a
-- new table each time, the base theme is never changed. tname, when given, is the theme skyPart chose (O886: a crypt
-- hunt's crypt kit theme) and stands for def.theme
local function themeOf(cfg, def, opts, tname)
	tname = tname or def.theme
	local base = cfg.themes[tname]
	local K = cfg.skykit
	local ov = K and K.overlays and K.overlays[tname]
	if not (base and ov and (opts and opts.clientPair or 0) >= K.pair) then
		return base
	end
	local function join(a, b)
		local t = {}
		for _, x in ipairs(a or {}) do
			t[#t + 1] = x
		end
		for _, x in ipairs(b or {}) do
			t[#t + 1] = x
		end
		return t
	end
	local out = {}
	for k, v in pairs(base) do
		out[k] = v
	end
	for k, v in pairs(ov) do
		if k:sub(1, 3) ~= "add" then
			out[k] = v
		end
	end
	if ov.addPatches then
		out.patches = join(base.patches, ov.addPatches)
	end
	for _, f in ipairs({{"addObstacles", "obstacles"}, {"addProps", "props"}, {"addLights", "lights"}}) do
		if ov[f[1]] then
			local t = {}
			for k, v in pairs(base[f[2]] or {}) do
				t[k] = v
			end
			t.items = join(t.items, ov[f[1]])
			out[f[2]] = t
		end
	end
	return out
end

-- the cells of one river band, edge to edge
local function riverCells(F, r, q, W)
	local cells = {}
	local we = q.course ~= "north-south"
	local len, across = we and F.w or F.h, we and F.h or F.w
	local wr = q.width or W.river.width
	local lo, hi = wr[1], max(wr[1], wr[2])
	local at = q.at and floor(across * q.at / 100) or r:int(floor(across * 35 / 100), floor(across * 65 / 100) + 1)
	local amp = W.river.amplitude
	local c, v, wd, still = at, 0, r:int(lo, hi), 0
	for t = 1, len do
		T()
		if t > 1 then
			-- a smoothed random walk: the drift turns now and then and is pulled back inside the band around `at`;
			-- never more than W.river.straight tiles without a step (a long straight bank reads built, not grown)
			if r:chance(W.river.turn) then
				v = r:int(-1, 1)
			end
			still = still + 1
			if v == 0 and still >= W.river.straight then
				v = r:chance(50) and 1 or -1
			end
			if c - at >= amp then
				v = -1
			elseif at - c >= amp then
				v = 1
			end
			if v ~= 0 and (still >= W.river.straight or r:chance(W.river.step)) then
				c = c + v
				still = 0
			end
			if r:chance(W.river.widthChange) then
				wd = min(hi, max(lo, wd + r:int(-1, 1)))
			end
		end
		local a = c - floor((wd - 1) / 2)
		for s = a, a + wd - 1 do
			local x, y = t, s
			if not we then
				x, y = s, t
			end
			if inside(F, x, y) then
				cells[#cells + 1] = idx(F, x, y)
			end
		end
	end
	return cells
end

local function waterPass(cfg, def, F, r, reserved, safe)
	local W = waterFamilies(cfg, def)
	local wd = def.water
	local dry = {}
	for i in pairs(reserved) do
		dry[i] = true
	end
	local anchors = {}
	for _, q in ipairs(F.req or {}) do
		ring(F, q.x, q.y, (q.r or 1) + W.dry, dry)
		anchors[idx(F, q.x, q.y)] = true
	end
	for _, q in ipairs(F.rooms or {}) do
		ring(F, q.cx, q.cy, W.dry, dry)
		anchors[idx(F, q.cx, q.cy)] = true
	end
	-- the land regions before the water: only pieces of one region are joined again (a teleport joins the others)
	local pre = {}
	for k, g in ipairs(regions(F, function(i) return F.walk[i] end)) do
		for i in pairs(g.set) do
			pre[i] = k
		end
	end
	F.water, F.waterBody = {}, {}
	local st = {rivers = 0, lakes = 0, water = 0, bridges = 0, fords = 0, drowned = 0, crossings = {}}
	local bodies = {}
	local function wet(i, b)
		if F.walk[i] and not dry[i] and not F.water[i] then
			F.water[i] = "deep"
			F.waterBody[i] = b
			blockCell(F, i)
		end
	end
	for _, q in ipairs(wd.rivers or {}) do
		if (q.floor or 1) == F.k then
			bodies[#bodies + 1] = {kind = "river", bridges = 0}
			st.rivers = st.rivers + 1
			for _, i in ipairs(riverCells(F, r, q, W)) do
				wet(i, #bodies)
			end
		end
	end
	for _, q in ipairs(wd.lakes or {}) do
		if (q.floor or 1) == F.k then
			bodies[#bodies + 1] = {kind = "lake", bridges = 0}
			st.lakes = st.lakes + 1
			local rr = q.radius or W.lake.radius
			blob(F, r, q.x, q.y, r:int(rr[1], max(rr[1], rr[2])), function(i)
				wet(i, #bodies)
			end)
		end
	end
	-- the sea round island hunts (O1054, def.water.sea): every cell the design left closed is deep water (the grid's
	-- edge too); the plan's paths between the islands are bridges (their cells off the zones), the land of the zones,
	-- the required points and the dry cells stays
	local seaPaths = {}
	if wd.sea and F.sea then
		bodies[#bodies + 1] = {kind = "sea", bridges = 0}
		st.seas = 1
		local b = #bodies
		-- the sea keeps dry only the reserved cells and the required points' own discs (the dry squares of the
		-- rivers would leave square coasts round them)
		local keep = {}
		for i in pairs(reserved) do
			keep[i] = true
		end
		for _, q in ipairs(F.req or {}) do
			ring(F, q.x, q.y, 1, keep)
		end
		for i = 1, F.w * F.h do
			T2048()
			if F.sea[i] then
				if F.cell[i] == OPEN and not (F.walk[i] and keep[i]) then
					F.water[i], F.waterBody[i] = "deep", b
					blockCell(F, i)
				end
			elseif F.pathCell and F.pathCell[i] and not F.seaLand[i] and F.walk[i] and not keep[i] then
				F.water[i], F.waterBody[i] = "bridge", b
				seaPaths[i] = true
			end
		end
	end
	if #bodies == 0 then
		F.water, F.waterBody = nil, nil
		return st
	end
	-- no slivers: a water cell keeps two water sides (4 neighbours), else the floor comes back
	local changed = true
	while changed do
		changed = false
		for i = 1, F.w * F.h do
			T2048()
			if F.water[i] then
				local x, y = xy(F, i)
				local n = 0
				for _, d in ipairs(D4) do
					local nx, ny = x + d[1], y + d[2]
					if inside(F, nx, ny) and F.water[idx(F, nx, ny)] then
						n = n + 1
					end
				end
				if n < 2 then
					F.water[i], F.waterBody[i] = nil, nil
					F.walk[i], F.blocked[i] = true, nil
					changed = true
				end
			end
		end
	end
	local function isLand(i)
		return F.walk[i] and true or false
	end
	local function protect(i)
		local x, y = xy(F, i)
		ring(F, x, y, 1, reserved)
		ring(F, x, y, 1, safe)
	end
	-- the sea's path bridges: each run of them between two pieces of land is one crossing (reserved, no spawn)
	if next(seaPaths) then
		for _, g in ipairs(regions(F, function(i) return seaPaths[i] and F.water[i] == "bridge" end)) do
			local x1, y1, x2, y2 = F.w, F.h, 1, 1
			for i in pairs(g.set) do
				local x, y = xy(F, i)
				x1, y1, x2, y2 = min(x1, x), min(y1, y), max(x2, x), max(y2, y)
				protect(i)
			end
			local we = x2 - x1 >= y2 - y1
			local len, wide = we and x2 - x1 + 1 or y2 - y1 + 1, we and y2 - y1 + 1 or x2 - x1 + 1
			local mx, my = floor((x1 + x2) / 2), floor((y1 + y2) / 2)
			bodies[F.waterBody[g.first]].bridges = bodies[F.waterBody[g.first]].bridges + 1
			st.bridges = st.bridges + 1
			st.crossings[#st.crossings + 1] = {kind = "bridge", x = mx, y = my, length = len,
				width = min(wide, max(1, floor(g.n / max(1, len)))), body = F.waterBody[g.first], floor = F.k,
				dir = we and "we" or "ns"}
		end
	end
	-- straight runs of deep water with walkable land at both ends: {cells, a, b, dir, body}
	local function runs()
		local out = {}
		for i = 1, F.w * F.h do
			T2048()
			if F.water[i] == "deep" then
				local x, y = xy(F, i)
				for _, d in ipairs({{1, 0}, {0, 1}}) do
					local bx, by = x - d[1], y - d[2]
					if inside(F, bx, by) and isLand(idx(F, bx, by)) then
						local cells, cx, cy = {}, x, y
						while inside(F, cx, cy) and F.water[idx(F, cx, cy)] == "deep" and #cells <= W.maxRun do
							cells[#cells + 1] = idx(F, cx, cy)
							cx, cy = cx + d[1], cy + d[2]
						end
						if #cells <= W.maxRun and inside(F, cx, cy) and isLand(idx(F, cx, cy)) then
							out[#out + 1] = {cells = cells, a = idx(F, bx, by), b = idx(F, cx, cy), dir = d,
								body = F.waterBody[i]}
						end
					end
				end
			end
		end
		return out
	end
	local function build(run, kind)
		local width = kind == "bridge" and W.bridge.width or W.ford.width
		local o = run.dir[1] == 1 and {0, 1} or {1, 0}
		local offs = {0, 1, -1}
		for _, c in ipairs(run.cells) do
			local x, y = xy(F, c)
			for k = 1, width do
				local nx, ny = x + o[1] * offs[k], y + o[2] * offs[k]
				if inside(F, nx, ny) then
					local j = idx(F, nx, ny)
					if F.water[j] == "deep" then
						F.water[j] = kind
						F.walk[j], F.blocked[j] = true, nil
						protect(j)
					end
				end
			end
		end
		protect(run.a)
		protect(run.b)
		local body = bodies[run.body]
		if kind == "bridge" then
			body.bridges = body.bridges + 1
			st.bridges = st.bridges + 1
		else
			st.fords = st.fords + 1
		end
		local mx, my = xy(F, run.cells[floor((#run.cells + 1) / 2)])
		st.crossings[#st.crossings + 1] = {kind = kind, x = mx, y = my, length = #run.cells, width = width,
			body = run.body, floor = F.k, dir = run.dir[1] == 1 and "we" or "ns"}
	end
	local function kindFor(run)
		local body = bodies[run.body]
		if body.kind == "river" and body.bridges == 0 then
			return "bridge"
		end
		if st.fords < (wd.fords or 0) then
			return "ford"
		end
		return "bridge"
	end
	-- the best run of a list: the shortest, a corridor end first, a tie by the seed
	local function best(list)
		local top, score = {}, nil
		for _, run in ipairs(list) do
			local s = #run.cells * 10
			if not (F.corridor and (F.corridor[run.a] or F.corridor[run.b])) then
				s = s + W.corridorBonus
			end
			if not score or s < score then
				top, score = {run}, s
			elseif s == score then
				top[#top + 1] = run
			end
		end
		return top[1] and top[r:int(1, #top)] or nil
	end
	-- the region of before of a region now (its crossing cells have none)
	local function preOf(g)
		if pre[g.first] then
			return pre[g.first]
		end
		local p
		for i in pairs(g.set) do
			p = p or pre[i]
		end
		return p
	end
	-- join the cut-off pockets, one crossing at a time
	for _ = 1, 200 do
		local regs = regions(F, isLand)
		local regOf, joined = {}, {}
		for k, g in ipairs(regs) do
			for i in pairs(g.set) do
				regOf[i] = k
			end
		end
		-- per region of before: its main piece (the entry's, else the largest)
		local mainOf = {}
		local entry = F.req and F.req[1] and idx(F, F.req[1].x, F.req[1].y)
		if entry and regOf[entry] and pre[entry] then
			mainOf[pre[entry]] = regOf[entry]
		end
		for k, g in ipairs(regs) do
			local p = preOf(g)
			if p and not mainOf[p] then
				mainOf[p] = k
			end
		end
		for _, k in pairs(mainOf) do
			joined[k] = true
		end
		local need = {}
		for k, g in ipairs(regs) do
			if not joined[k] then
				local anchored = false
				for i in pairs(g.set) do
					if anchors[i] then
						anchored = true
					end
				end
				if anchored or g.n >= W.minLand then
					need[k] = true
				end
			end
		end
		local cand = {}
		for _, run in ipairs(runs()) do
			local ka, kb = regOf[run.a], regOf[run.b]
			if ka and kb and ka ~= kb and pre[run.a] == pre[run.b]
				and ((joined[ka] and need[kb]) or (joined[kb] and need[ka])) then
				cand[#cand + 1] = run
			end
		end
		local run = best(cand)
		if not run then
			-- nothing left to join: the small pockets beside the water drown
			for k, g in ipairs(regs) do
				if not joined[k] and not need[k] then
					local body
					for i in pairs(g.set) do
						local x, y = xy(F, i)
						for _, d in ipairs(D8) do
							local nx, ny = x + d[1], y + d[2]
							if inside(F, nx, ny) and F.waterBody[idx(F, nx, ny)] then
								body = body or F.waterBody[idx(F, nx, ny)]
							end
						end
					end
					if body then
						for i in pairs(g.set) do
							F.water[i], F.waterBody[i] = "deep", body
							blockCell(F, i)
							st.drowned = st.drowned + 1
						end
					end
				end
			end
			break
		end
		build(run, kindFor(run))
	end
	-- a river nobody had to cross gets its bridge; then fords up to def.water.fords, apart from the other crossings
	local function farFromCrossings(run)
		local x, y = xy(F, run.cells[floor((#run.cells + 1) / 2)])
		for _, c in ipairs(st.crossings) do
			if max(abs(c.x - x), abs(c.y - y)) < W.spacing then
				return false
			end
		end
		return true
	end
	local function extra(want)
		local cand = {}
		for _, run in ipairs(runs()) do
			if want(run) and farFromCrossings(run) then
				cand[#cand + 1] = run
			end
		end
		return best(cand)
	end
	for b, body in ipairs(bodies) do
		if body.kind == "river" and body.bridges == 0 then
			local run = extra(function(q) return q.body == b end)
			if run then
				build(run, "bridge")
			end
		end
	end
	while st.fords < (wd.fords or 0) do
		local run = extra(function() return true end)
		if not run then
			break
		end
		build(run, "ford")
	end
	for _, kind in pairs(F.water) do
		if kind == "deep" then
			st.water = st.water + 1
		end
	end
	return st
end

-- the shore pieces on every water tile (deep or ford) next to land (a tile of any family that is no water)
local function paintShores(cfg, def, F)
	local W = waterOf(cfg, def)
	if not W.shore then
		return
	end
	local function land(x, y)
		if not inside(F, x, y) then
			return false
		end
		local i = idx(F, x, y)
		return F.fam[i] ~= nil and not F.water[i]
	end
	for y = 1, F.h do
		T()
		for x = 1, F.w do
			local i = idx(F, x, y)
			local kind = F.water[i]
			if kind and kind ~= "bridge" then
				local pieces = A.shorePieces(land(x, y - 1), land(x + 1, y), land(x, y + 1), land(x - 1, y),
					land(x + 1, y - 1), land(x - 1, y - 1), land(x + 1, y + 1), land(x - 1, y + 1))
				local list = F.items[i]
				for _, name in ipairs(pieces) do
					list[#list + 1] = W.shore[name]
				end
			end
		end
	end
end

-- ====================================================================== ridges (O1054)
-- Winding ridges of the stock mountain, only for a def with `ridges` (off when absent: no draw, no change), from the
-- owner's reference canyon and ice hunts: one tile of rock with its rim splits a floor into terraces and the eye still
-- sees across. def.ridges = {count = n, length = {a, b}, gap = {a, b}, floor = k} (cfg.ridges gives what is missing;
-- floor: only that floor, default every floor). A ridge starts on a free cell and runs in one of the four directions,
-- stepping aside one tile at cfg.ridges.turn per cent (and after cfg.ridges.straight tiles without a step), so it winds as a staircase of whole tiles; it stops where the next
-- cell or one of its 8 neighbours is no free floor (rock, water, a reserved cell, cfg.ridges.clear of a required point,
-- a zone centre, the water or another ridge). Every `gap` tiles it is cut open for cfg.ridges.cut tiles (no piece of
-- rock under 3 tiles is kept). The rim lies on the 8 neighbours of each rock cell, so those are blocked too (their
-- ground stays the floor's). A ridge whose rock and rim would cut a walkable region in two is not laid. Own stream:
-- with ridges off nothing changes. F.ridge[i] = true on the rock cells; F.ridgeStats the numbers (model.ridges).
local function ridgePass(cfg, def, F, r, reserved)
	local R, rd = cfg.ridges, def.ridges
	local st = {ridges = 0, rock = 0, gaps = 0, refused = 0}
	if rd.floor and rd.floor ~= F.k then
		return st
	end
	local lenR, gapR = rd.length or R.length, rd.gap or R.gap
	local keep = {}
	for i in pairs(reserved) do
		keep[i] = true
	end
	for _, q in ipairs(F.req or {}) do
		ring(F, q.x, q.y, (q.r or 1) + R.clear, keep)
	end
	for _, q in ipairs(F.rooms or {}) do
		ring(F, q.cx, q.cy, R.clear, keep)
	end
	for i in pairs(F.water or {}) do
		local x, y = xy(F, i)
		ring(F, x, y, R.clear, keep)
	end
	local function free(i)
		if keep[i] or not F.walk[i] then
			return false
		end
		local x, y = xy(F, i)
		for _, d in ipairs(D8) do
			local nx, ny = x + d[1], y + d[2]
			if not inside(F, nx, ny) or not F.walk[idx(F, nx, ny)] then
				return false
			end
		end
		return true
	end
	local dirs = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}}
	F.ridge = F.ridge or {}
	local laid = 0
	for _ = 1, R.tries do
		if laid >= (rd.count or R.count) then
			break
		end
		T()
		-- the start: a free cell, drawn among the free cells left
		local starts = {}
		for c = 1, F.w * F.h do
			if free(c) then
				starts[#starts + 1] = c
			end
		end
		if #starts == 0 then
			break
		end
		local i = starts[r:int(1, #starts)]
		local d = dirs[r:int(1, 4)]
		local len = r:int(lenR[1], lenR[2])
		local side, sgn = (d[1] == 0) and {1, 0} or {0, 1}, r:int(0, 1) * 2 - 1
		if free(i) then
			local cells, x, y = {i}, xy(F, i)
			local seen, run = {[i] = true}, 0
			while #cells < len do
				local nx, ny
				run = run + 1
				if run > R.straight or r:int(1, 100) <= R.turn then
					run = 0
					if r:int(1, 100) <= 25 then
						sgn = -sgn
					end
					nx, ny = x + side[1] * sgn, y + side[2] * sgn
				else
					nx, ny = x + d[1], y + d[2]
				end
				local j = inside(F, nx, ny) and idx(F, nx, ny)
				if not j or seen[j] or not free(j) then
					break
				end
				cells[#cells + 1], seen[j], x, y = j, true, nx, ny
			end
			if #cells >= R.minLength then
				-- the cuts along the line, then no piece of rock under 3 tiles
				local cut, gaps = {}, 0
				local p = r:int(3, gapR[1])
				while p + R.cut - 1 <= #cells - 2 do
					for q = p, p + R.cut - 1 do
						cut[q] = true
					end
					gaps = gaps + 1
					p = p + R.cut + r:int(gapR[1], gapR[2])
				end
				if gaps == 0 then
					local m = floor((#cells - R.cut) / 2) + 1
					for q = m, m + R.cut - 1 do
						cut[q] = true
					end
					gaps = 1
				end
				local q = 1
				while q <= #cells do
					if cut[q] then
						q = q + 1
					else
						local e = q
						while e + 1 <= #cells and not cut[e + 1] do
							e = e + 1
						end
						if e - q + 1 < 3 then
							for t = q, e do
								cut[t] = true
							end
						end
						q = e + 1
					end
				end
				local rock, shut = {}, {}
				for t, c in ipairs(cells) do
					if not cut[t] then
						rock[#rock + 1] = c
						shut[c] = true
						local cx, cy = xy(F, c)
						for _, dd in ipairs(D8) do
							shut[idx(F, cx + dd[1], cy + dd[2])] = true
						end
					end
				end
				-- no walkable region cut in two by the rock and its rim
				local before = {}
				for k2, g in ipairs(regions(F, function(c) return F.walk[c] end)) do
					for c in pairs(g.set) do
						before[c] = k2
					end
				end
				local after = {}
				for k2, g in ipairs(regions(F, function(c) return F.walk[c] and not shut[c] end)) do
					for c in pairs(g.set) do
						after[c] = k2
					end
				end
				local split, seenAfter = false, {}
				for c, b in pairs(before) do
					local a = after[c]
					if a then
						if seenAfter[b] and seenAfter[b] ~= a then
							split = true
							break
						end
						seenAfter[b] = a
					end
				end
				-- no straight walkable edge along its rim longer than cfg.ridges.edge (a zigzag over two columns leaves
				-- one side of the rim straight; the asymmetric outline rule of docs/MAP_GUIDE.md)
				local straightRun = 0
				if not split and R.edge then
					local function open(c)
						return F.walk[c] and not shut[c]
					end
					for c in pairs(shut) do
						local cx, cy = xy(F, c)
						for _, d in ipairs(D4) do
							local wx, wy = cx - d[1], cy - d[2]
							local px, py = d[2] ~= 0 and 1 or 0, d[1] ~= 0 and 1 or 0
							local function edge(x, y)
								if not inside(F, x, y) or not open(idx(F, x, y)) then
									return false
								end
								local nx, ny = x + d[1], y + d[2]
								return not inside(F, nx, ny) or not open(idx(F, nx, ny))
							end
							if edge(wx, wy) then
								local a, b = 0, 0
								while edge(wx - (a + 1) * px, wy - (a + 1) * py) do
									a = a + 1
								end
								while edge(wx + (b + 1) * px, wy + (b + 1) * py) do
									b = b + 1
								end
								straightRun = max(straightRun, a + b + 1)
							end
						end
					end
				end
				if split or #rock == 0 or (R.edge and straightRun > R.edge) then
					st.refused = st.refused + 1
				else
					for c in pairs(shut) do
						blockCell(F, c)
					end
					for _, c in ipairs(rock) do
						F.ridge[c] = true
						local cx, cy = xy(F, c)
						ring(F, cx, cy, R.clear + 1, keep)
					end
					laid = laid + 1
					st.ridges, st.rock, st.gaps = st.ridges + 1, st.rock + #rock, st.gaps + gaps
				end
			end
		end
	end
	return st
end

local generate

-- def.fastPaths: one search for the paths kept free (big layouts); def.noExit: no exit portal (the rifts);
-- def.bossAt = {x, y}: the boss point (default the south-east corner); def.boss.clear: no decoration, patch or
-- obstacle within this many cells of the boss (an open arena); opts.tick: see T() above
function A.generate(cfg, def, opts)
	opts = opts or {}
	local prev = tickFn
	tickFn, tickCount = opts.tick, 0
	local ok, model = pcall(generate, cfg, def, opts)
	tickFn = prev
	if not ok then
		error(model, 0)
	end
	return model
end

-- the kit parts (O885) for a caller that builds its own theme (areaplan_build.lua): cfg gets them as skyPart would give them
-- to a def of sky_isle (the sky parts first); A.themeFor(cfg, name, opts) is the theme of that name with the kit overlay
-- of its pair (themeOf)
function A.mergeKit(cfg)
	if cfg.sky then
		mergeParts(cfg, cfg.sky)
	end
	mergeKit(cfg, cfg.skykit)
end

-- the rim of hell for a caller that reads cfg.borders and cfg.pieces itself (areaplan_build.lua from cfg.realms.rim.pair
-- on): every rule of the floor names the crust set, in a new table (the shared table of cfg.realms is never changed)
function A.mergeRealmRim(cfg)
	for over, set in pairs(cfg.realms.rim.borders) do
		cfg.pieces[set] = cfg.pieces[set] or cfg.nature.pieces[set]
		local t = {}
		for under in pairs(cfg.borders[over] or cfg.realms.borders[over]) do
			t[under] = set
		end
		cfg.borders[over] = t
	end
end

-- the void lips (O906) for a caller that reads cfg.borders and cfg.pieces itself (areaplan_build.lua at pair 107): the
-- lip sets join cfg.pieces and every rule of a floor over the void names its lip set, in a copy of the floor's border table
-- (the shared table of cfg.sky / cfg.realms is never changed); call it after A.mergeKit, so the kit void's rule is
-- there to replace. Only for a caller that runs at that pair.
function A.mergeVoidLip(cfg)
	local V = cfg.voidlip
	if not V then
		return
	end
	for name, d in pairs(V.pieces) do
		if not cfg.pieces[name] then
			cfg.pieces[name] = d
		end
	end
	for over, set in pairs(V.borders) do
		local cur = cfg.borders[over]
		local need = false
		for under in pairs(V.under) do
			if cur and cur[under] and cur[under] ~= set then
				need = true
			end
		end
		if need then
			local t = {}
			for k, v in pairs(cur) do
				t[k] = v
			end
			for under in pairs(V.under) do
				if t[under] then
					t[under] = set
				end
			end
			cfg.borders[over] = t
		end
	end
end

function A.themeFor(cfg, name, opts)
	return themeOf(cfg, {theme = name}, opts)
end

generate = function(cfg, def, opts)
	local tname = skyPart(cfg, def, opts) or def.theme
	local theme = resolve(themeOf(cfg, def, opts, tname), opts, def.kind)
	assert(theme, "unknown theme " .. tostring(tname))
	local seed = def.seed or A.hash(def.name)
	local r = A.rng(seed)
	local w, h = def.size[1], def.size[2]
	local model = {name = def.name, kind = def.kind, origin = def.origin, w = w, h = h, floors = {}, tiles = {},
		links = {}, spawns = {}, stats = {walkable = 0, monsters = 0, lights = 0, deco = 0, hunt = 0, floors = {}}}
	model.theme = tname   -- the theme laid (a crypt hunt takes the crypt kit theme from pair 105, O886)
	local nFloors = def.floors or 1
	local links = pickLinks(r, def, w, h)
	local arrival = {x = def.arrival and def.arrival[1] or 8, y = def.arrival and def.arrival[2] or 8}
	local bossFloor = def.boss and (def.boss.floor or nFloors) or nil
	local bossAt = def.bossAt and {x = def.bossAt[1], y = def.bossAt[2]} or {x = w - 12, y = h - 12}
	local Fs = {}
	for k = 1, nFloors do
		local F = {w = w, h = h, z = def.origin.z + k - 1, k = k}
		Fs[k] = F
		-- required points of this floor: its entry first (the arrival, or the ladder from the floor above)
		local req = {}
		if k == 1 then
			req[1] = {x = arrival.x, y = arrival.y, r = 3}
		end
		local planned = def.layout and def.layout.plan and def.layout.plan[k]
		if k > 1 and planned and planned.anchor then
			-- a planned floor reached by a teleport only has no ladder: its anchor (a zone centre) is its entry
			local hasLink = false
			for _, l in ipairs(links) do
				if l.floor == k - 1 then
					hasLink = true
				end
			end
			if not hasLink then
				req[1] = {x = planned.anchor[1], y = planned.anchor[2], r = 1}
			end
		end
		for _, l in ipairs(links) do
			if l.floor == k - 1 then
				req[#req + 1] = {x = l.x, y = l.y, r = 2}
			end
		end
		for _, l in ipairs(links) do
			if l.floor == k then
				req[#req + 1] = {x = l.x, y = l.y, r = 2}
			end
		end
		if bossFloor == k then
			req[#req + 1] = {x = bossAt.x, y = bossAt.y, r = def.kind == "dungeon" and 1 or (def.boss.radius or 6), boss = true}
		end
		local fr = A.rng(seed + k * 7919)
		buildFloor(cfg, def, theme, opts, fr, F, req, bossFloor == k)
		F.req = req
		if def.kind == "dungeon" and bossFloor == k then
			for _, q in ipairs(F.rooms) do
				if q.kind == "boss" then
					bossAt = {x = q.cx, y = q.cy}
					F.bossRoom = q
				end
			end
		elseif bossFloor == k then
			local rad = def.boss.radius or 6
			F.bossRoom = {x1 = bossAt.x - rad, y1 = bossAt.y - rad, x2 = bossAt.x + rad, y2 = bossAt.y + rad}
		end
	end
	-- the links: hole on floor k (and its climb arrival south of it), ladder below
	for _, l in ipairs(links) do
		local up, down = Fs[l.floor], Fs[l.floor + 1]
		local ok = up.walk[idx(up, l.x, l.y)] and up.walk[idx(up, l.x, l.y + 1)] and down.walk[idx(down, l.x, l.y)]
		if ok then
			model.links[#model.links + 1] = {hole = absPos(model, up, l.x, l.y), up = absPos(model, up, l.x, l.y + 1),
				ladder = absPos(model, down, l.x, l.y), lx = l.x, ly = l.y, floor = l.floor}
		end
	end
	for k, F in ipairs(Fs) do
		local fr = A.rng(seed + k * 104729)
		local reserved, safe = {}, {}
		local entry = F.req[1]
		if k == 1 then
			ring(F, arrival.x, arrival.y, 2, reserved)
			ring(F, arrival.x, arrival.y, def.spawns.safeRadius or 10, safe)
		end
		local targets = {}
		for _, l in ipairs(model.links) do
			if l.floor == k then
				ring(F, l.lx, l.ly, 1, reserved)
				ring(F, l.lx, l.ly + 1, 1, reserved)
				ring(F, l.lx, l.ly, 4, safe)
				targets[#targets + 1] = idx(F, l.lx, l.ly)
			elseif l.floor + 1 == k then
				ring(F, l.lx, l.ly, 1, reserved)
				ring(F, l.lx, l.ly, 4, safe)
				targets[#targets + 1] = idx(F, l.lx, l.ly)
			end
		end
		if F.bossRoom then
			ring(F, bossAt.x, bossAt.y, def.boss.clear or 1, reserved)
			targets[#targets + 1] = idx(F, bossAt.x, bossAt.y)
		end
		for _, q in ipairs(F.rooms or {}) do
			targets[#targets + 1] = idx(F, q.cx, q.cy)
		end
		if def.water then
			-- rivers, lakes, bridges and fords (O739): before the paths, so they cross the water where it is crossed
			F.waterStats = waterPass(cfg, def, F, A.rng(seed + k * 15485863), reserved, safe)
		end
		if def.ridges then
			-- winding ridges (O1054): after the water, before the paths, so the paths go through the cuts
			F.ridgeStats = ridgePass(cfg, def, F, A.rng(seed * 3 + k * 104729 + 17), reserved)
		end
		local from = idx(F, entry.x, entry.y)
		markPaths(F, from, targets, def.fastPaths)
		paintGrounds(cfg, def, theme, opts, fr, F, reserved)
		paintBorders(cfg, def, theme, opts, F)
		if F.water then
			paintShores(cfg, def, F)
		end
		local stats = model.stats
		if def.decorFit or theme.fit then
			fitStart(cfg, def, opts, F, theme.fit)
		end
		decorate(cfg, theme, opts, fr, F, reserved, stats)
		edgePieces(cfg, theme, opts, fr, F, reserved, stats, theme.lights, "lights")
		edgePieces(cfg, theme, opts, fr, F, reserved, stats, theme.props, "deco")
		placeRafts(cfg, theme, opts, fr, F, stats)
		-- links
		for _, l in ipairs(model.links) do
			if l.floor == k then
				addItem(F, idx(F, l.lx, l.ly), cfg.items.hole)
			elseif l.floor + 1 == k then
				addItem(F, idx(F, l.lx, l.ly), cfg.items.ladder)
			end
		end
		-- the exit portal next to the arrival
		if k == 1 then
			local ex = def.exit or {0, -1}
			model.arrival = absPos(model, F, arrival.x, arrival.y)
			if def.noExit then
				model.exit = model.arrival
			else
				model.exit = absPos(model, F, arrival.x + ex[1], arrival.y + ex[2])
				addItem(F, idx(F, arrival.x + ex[1], arrival.y + ex[2]), cfg.items.portal)
			end
		end
		-- spawns (the boss room only holds the boss)
		if F.bossRoom then
			local q = F.bossRoom
			for y = q.y1 - 1, q.y2 + 1 do
				for x = q.x1 - 1, q.x2 + 1 do
					if inside(F, x, y) then
						safe[idx(F, x, y)] = true
					end
				end
			end
		end
		local list, monsters, hunt = spawns(cfg, def, fr, F, safe, model, k)
		for _, s in ipairs(list) do
			model.spawns[#model.spawns + 1] = s
		end
		if F.bossRoom and def.boss then
			local b = def.boss
			local pos = absPos(model, F, bossAt.x, bossAt.y)
			model.boss = {x = pos.x, y = pos.y, z = pos.z, monster = b.monster, name = b.name, level = b.level, count = 1,
				spawntime = b.spawntime, healthMult = b.healthMult, damageMult = b.damageMult, boss = true, floor = k}
			local q = F.bossRoom
			local a1, a2 = absPos(model, F, q.x1, q.y1), absPos(model, F, q.x2, q.y2)
			model.bossRoom = {x1 = a1.x, y1 = a1.y, x2 = a2.x, y2 = a2.y, z = F.z}
		end
		-- the rooms of a dungeon layout (absolute), for the statistics
		for _, q in ipairs(F.rooms or {}) do
			local a1, a2 = absPos(model, F, q.x1, q.y1), absPos(model, F, q.x2, q.y2)
			model.rooms = model.rooms or {}
			model.rooms[#model.rooms + 1] = {x1 = a1.x, y1 = a1.y, x2 = a2.x, y2 = a2.y, z = F.z, kind = q.kind}
		end
		-- tiles
		local walkable = 0
		for y = 1, F.h do
			T()
			for x = 1, F.w do
				local i = idx(F, x, y)
				if F.walk[i] then
					walkable = walkable + 1
				end
				if F.fam[i] then
					local items = {}
					for _, id in ipairs(F.items[i]) do
						items[#items + 1] = id
					end
					if F.wallKind and F.wallKind[i] then
						-- the wall piece stands over the borders of its tile
						items[#items + 1] = fr:weighted(F.wallSet[F.wallKind[i]])
					end
					local pos = absPos(model, F, x, y)
					model.tiles[#model.tiles + 1] = {x = pos.x, y = pos.y, z = pos.z, ground = F.ground[i], items = items}
				end
			end
		end
		if F.fit then
			-- the footprint data of the decoration (absolute keys y * 65536 + x), for the tests and the validator
			local fm = model.fit or {floor = {}, covered = {}, deco = {}}
			model.fit = fm
			local function absSet(src)
				local set = {}
				for i in pairs(src) do
					local x, y = xy(F, i)
					set[(def.origin.y + y - 1) * 65536 + def.origin.x + x - 1] = true
				end
				return set
			end
			fm.floor[F.z], fm.covered[F.z] = absSet(F.fit.floor), absSet(F.fit.covered)
			for _, d in ipairs(F.fit.deco) do
				local x, y = xy(F, d.i)
				fm.deco[#fm.deco + 1] = {x = def.origin.x + x - 1, y = def.origin.y + y - 1, z = F.z, id = d.id, w = d.w,
					h = d.h, kind = d.kind}
			end
		end
		model.floors[k] = {z = F.z, walkable = walkable, hunt = hunt, monsters = monsters}
		model.stats.walkable = model.stats.walkable + walkable
		model.stats.hunt = model.stats.hunt + hunt
		model.stats.monsters = model.stats.monsters + monsters
		F.walkSet = F.walk
	end
	model.stats.density = model.stats.hunt > 0 and model.stats.monsters * 100 / model.stats.hunt or 0
	-- reachability per floor (O738): walkable design tiles, the ones cut off in pockets, pockets joined by a carved
	-- link (def.repairReach), carved cells, tiles still cut off (closed with rock)
	model.reach = {walk = 0, cut = 0, pockets = 0, repaired = 0, carved = 0, left = 0, floors = {}}
	for k, F in ipairs(Fs) do
		local rs = F.reach or {walk = 0, cut = 0, pockets = 0, repaired = 0, carved = 0, left = 0}
		model.reach.floors[k] = rs
		for _, f in ipairs({"walk", "cut", "pockets", "repaired", "carved", "left"}) do
			model.reach[f] = model.reach[f] + rs[f]
		end
	end
	-- water (O739, def.water only): rivers, lakes, deep water tiles, bridges, fords, drowned pockets, the crossings
	if def.water then
		local ws = {rivers = 0, lakes = 0, water = 0, bridges = 0, fords = 0, drowned = 0, crossings = {}}
		for _, F in ipairs(Fs) do
			local s = F.waterStats
			if s then
				for _, f in ipairs({"rivers", "lakes", "water", "bridges", "fords", "drowned"}) do
					ws[f] = ws[f] + s[f]
				end
				if s.seas then
					ws.seas = (ws.seas or 0) + s.seas -- islands (O1054): a floor flooded as the sea
				end
				for _, c in ipairs(s.crossings) do
					local pos = absPos(model, F, c.x, c.y)
					ws.crossings[#ws.crossings + 1] = {kind = c.kind, x = pos.x, y = pos.y, z = pos.z, length = c.length,
						width = c.width, dir = c.dir}
				end
			end
		end
		model.water = ws
	end
	-- ridges (O1054, def.ridges only): ridges laid, rock tiles, cuts, ridges refused (they would cut a region in two)
	if def.ridges then
		local rs = {ridges = 0, rock = 0, gaps = 0, refused = 0}
		for _, F in ipairs(Fs) do
			for f, v in pairs(F.ridgeStats or {}) do
				rs[f] = rs[f] + v
			end
		end
		model.ridges = rs
	end
	-- the walkable cells per floor (absolute keys) for the validator and the tests
	model.walk = {}
	for k, F in ipairs(Fs) do
		local set = {}
		for i in pairs(F.walk) do
			local x, y = xy(F, i)
			set[(def.origin.y + y - 1) * 65536 + def.origin.x + x - 1] = true
		end
		model.walk[F.z] = set
	end
	model.def = def
	return model
end

-- ====================================================================== checks
local function key(x, y)
	return y * 65536 + x
end

-- every item id the area may use (theme, families, borders, walls, links, portal)
function A.allowedIds(cfg, def, opts)
	local tname = skyPart(cfg, def, opts) or def.theme
	local theme = resolve(themeOf(cfg, def, opts, tname), opts, def.kind)
	local ok = {}
	local function addRows(rows)
		for _, row in ipairs(weightedIds(cfg, opts, rows)) do
			ok[row[1]] = true
		end
	end
	local fams = {theme.floor, theme.rock, theme.bossFloor}
	for _, f in ipairs(theme.roomFloors or {}) do
		fams[#fams + 1] = f
	end
	for _, f in ipairs(theme.mixedFloors or {}) do
		fams[#fams + 1] = f
	end
	for _, p in ipairs(theme.patches or {}) do
		fams[#fams + 1] = p.family
	end
	for _, p in ipairs(theme.pools or {}) do
		fams[#fams + 1] = p.family
	end
	local famSet = {}
	for _, f in pairs(fams) do
		if f then
			famSet[f] = true
			addRows(cfg.families[f].grounds)
		end
	end
	for over in pairs(famSet) do
		for under, set in pairs(cfg.borders[over] or {}) do
			if under == "*" or famSet[under] then
				for _, v in pairs(cfg.pieces[set]) do
					local id = idOf(cfg, opts, v)
					if id then
						ok[id] = true
					end
				end
			end
		end
		local rim = realmRim(cfg, opts, over)
		for _, v in pairs(rim and piecesOf(cfg, rim) or {}) do
			ok[v] = true
		end
		for under in pairs(cfg.voidlip and cfg.voidlip.under or {}) do
			local lip = famSet[under] and voidLip(cfg, opts, over, under)
			if lip then
				for _, v in pairs(cfg.voidlip.pieces[lip]) do
					local id = idOf(cfg, opts, v)
					if id then
						ok[id] = true
					end
				end
			end
		end
	end
	if theme.wall then
		for _, rows in pairs(cfg.walls[theme.wall]) do
			for _, row in ipairs(rows) do
				ok[row[1]] = true
			end
		end
	end
	local deco = theme.decor or {}
	for _, cl in ipairs(deco.clusters or {}) do
		addRows(cl.items)
	end
	addRows(deco.scatter)
	addRows(theme.obstacles and theme.obstacles.items)
	addRows(theme.lights and theme.lights.items)
	addRows(theme.props and theme.props.items)
	addRows(theme.rafts and theme.rafts.items)
	ok[cfg.items.hole], ok[cfg.items.ladder], ok[cfg.items.portal] = true, true, true
	if def.water then
		local W = waterFamilies(cfg, def)
		for _, kind in ipairs({"deep", "ford", "bridge"}) do
			addRows(cfg.families[W.fams[kind]].grounds)
		end
		for _, id in pairs(W.shore or {}) do
			ok[id] = true
		end
		for _, v in pairs(W.lip and cfg.pieces[W.lip] or {}) do
			ok[idOf(cfg, opts, v)] = true
		end
	end
	if def.ridges then
		local R = cfg.ridges
		addRows(cfg.families[R.family].grounds)
		for _, set in pairs(cfg.borders[R.family] or {}) do
			for _, v in pairs(cfg.pieces[set]) do
				ok[idOf(cfg, opts, v)] = true
			end
		end
	end
	return ok
end

local validate

-- problems of a model: [] when it is fine (opts.tick as in A.generate)
function A.validate(cfg, model, opts)
	local prev = tickFn
	tickFn, tickCount = opts and opts.tick, 0
	local ok, res = pcall(validate, cfg, model, opts)
	tickFn = prev
	if not ok then
		error(res, 0)
	end
	return res
end

validate = function(cfg, model, opts)
	local out = {}
	local def = model.def
	local allowed = A.allowedIds(cfg, def, opts)
	for _, t in ipairs(model.tiles) do
		T2048()
		if not t.ground or not allowed[t.ground] then
			out[#out + 1] = string.format("ground %s at %d,%d,%d is not in the palette", tostring(t.ground), t.x, t.y, t.z)
			break
		end
		for _, id in ipairs(t.items) do
			if not allowed[id] then
				out[#out + 1] = string.format("item %d at %d,%d,%d is not in the palette", id, t.x, t.y, t.z)
				break
			end
		end
	end
	-- connectivity over the floors: from the arrival through holes (down) and ladders (up), every walkable cell
	local walk = model.walk
	local seen, stack = {}, {}
	local function push(x, y, z)
		local s = seen[z]
		if not s then
			s = {}
			seen[z] = s
		end
		local k = key(x, y)
		if walk[z] and walk[z][k] and not s[k] then
			s[k] = true
			stack[#stack + 1] = {x, y, z}
		end
	end
	local holeAt, ladderAt = {}, {}
	for _, l in ipairs(model.links) do
		holeAt[l.hole.z .. ":" .. key(l.hole.x, l.hole.y)] = l
		ladderAt[l.ladder.z .. ":" .. key(l.ladder.x, l.ladder.y)] = l
	end
	push(model.arrival.x, model.arrival.y, model.arrival.z)
	if #stack == 0 then
		out[#out + 1] = "the arrival is not walkable"
	end
	while #stack > 0 do
		T2048()
		local c = table.remove(stack)
		local x, y, z = c[1], c[2], c[3]
		for _, d in ipairs(D8) do
			push(x + d[1], y + d[2], z)
		end
		local h = holeAt[z .. ":" .. key(x, y)]
		if h then
			push(h.ladder.x, h.ladder.y, h.ladder.z)
		end
		local l = ladderAt[z .. ":" .. key(x, y)]
		if l then
			push(l.up.x, l.up.y, l.up.z)
		end
	end
	local unreached = 0
	for z, set in pairs(walk) do
		for k in pairs(set) do
			T2048()
			if not (seen[z] and seen[z][k]) then
				unreached = unreached + 1
			end
		end
	end
	if unreached > 0 then
		out[#out + 1] = unreached .. " walkable tiles cannot be reached from the arrival"
	end
	-- links
	local wantLinks = def.links and #def.links or ((def.floors or 1) - 1) * (def.linksPerFloor or 1)
	if #model.links ~= wantLinks then
		out[#out + 1] = string.format("%d links, %d wanted", #model.links, wantLinks)
	end
	for _, l in ipairs(model.links) do
		if l.ladder.x ~= l.hole.x or l.ladder.y ~= l.hole.y or l.ladder.z ~= l.hole.z + 1 then
			out[#out + 1] = "a ladder is not under its hole"
		end
		if l.up.x ~= l.hole.x or l.up.y ~= l.hole.y + 1 or l.up.z ~= l.hole.z then
			out[#out + 1] = "the climb arrival is not south of the hole"
		end
		for _, p in ipairs({l.hole, l.up, l.ladder}) do
			if not (walk[p.z] and walk[p.z][key(p.x, p.y)]) then
				out[#out + 1] = string.format("link tile %d,%d,%d is not walkable", p.x, p.y, p.z)
			end
		end
	end
	-- spawns: walkable, not on a link or the arrival, spread, density inside the band
	local special = {}
	for _, l in ipairs(model.links) do
		special[l.hole.z .. ":" .. key(l.hole.x, l.hole.y)] = true
		special[l.ladder.z .. ":" .. key(l.ladder.x, l.ladder.y)] = true
	end
	special[model.exit.z .. ":" .. key(model.exit.x, model.exit.y)] = true
	local all = {}
	for _, s in ipairs(model.spawns) do
		all[#all + 1] = s
	end
	if model.boss then
		all[#all + 1] = model.boss
	end
	for _, s in ipairs(all) do
		if not (walk[s.z] and walk[s.z][key(s.x, s.y)]) then
			out[#out + 1] = string.format("spawn %d,%d,%d is not walkable", s.x, s.y, s.z)
		end
		if special[s.z .. ":" .. key(s.x, s.y)] then
			out[#out + 1] = string.format("spawn %d,%d,%d is on a hole, ladder or portal", s.x, s.y, s.z)
		end
		local d = max(abs(s.x - model.arrival.x), abs(s.y - model.arrival.y))
		if s.z == model.arrival.z and d < (def.spawns.safeRadius or 10) then
			out[#out + 1] = string.format("spawn %d,%d,%d is %d sqm from the arrival", s.x, s.y, s.z, d)
		end
	end
	local band = def.spawns.band
	local dens = model.stats.density
	if band and (dens < band[1] or dens > band[2]) then
		out[#out + 1] = string.format("density %.2f monsters per 100 tiles outside %.1f-%.1f", dens, band[1], band[2])
	end
	return out
end

-- one number over the model (tiles, items, spawns, links): the same in LuaJIT and Lua 5.3
-- waterfalls (O943): the sets of cfg.waterfalls (client pair 116, O942). A.waterfallsOn(cfg, opts) is that table with
-- opts.clientPair at least its pair, else nil (nothing of it is read below the pair). A.waterfallSet(W, biome, want) names
-- the set: `want` when W has it, else the biome's, else W.default. A.waterfallStack(W, set, heading, x, y, z, height,
-- withSource) lays one fall: x, y, z is the face tile of the bottom floor, the last tile of the width (heading "s": the
-- east one of `width` tiles in a row, the water falls south; "e": the south one of a column, it falls east), height the
-- floors it drops (W.heights), the top floor z - height. A floor above is drawn one tile up and left, so the fall of each
-- floor lies on the same x, y one floor up and the lips on the top floor one tile further along the width (they meet the
-- fall's picture). -> list of {x, y, z, id, part} in laying order: the pool grounds (part "pool", two rows out from the
-- face on the bottom floor), with withSource the stream grounds on the top floor behind the lip tiles (part "source"), the falls bottom up
-- ("fall"), the lips ("lip"), the foam ("foam"); or nil and the reason. The area planner (server/tools/area_plan_waterfall.py)
-- mirrors it (held equal by area_plan_waterfall_test.py), the map editor's core cinderswaterfall.h too.
function A.waterfallsOn(cfg, opts)
	local W = cfg.waterfalls
	if not (W and (opts and opts.clientPair or 0) >= W.pair) then
		return nil
	end
	return W
end

function A.waterfallSet(W, biome, want)
	if want and W.sets[want] then
		return want
	end
	local b = biome and W.biomes[biome]
	if b and W.sets[b] then
		return b
	end
	return W.default
end

function A.waterfallStack(W, set, heading, x, y, z, height, withSource)
	local S = W.sets[set]
	if not S then
		return nil, "no waterfall set " .. tostring(set)
	end
	local H = S[heading]
	if not H then
		return nil, string.format("the set %s has no heading %s", set, tostring(heading))
	end
	if height < W.heights[1] or height > W.heights[2] then
		return nil, string.format("height %d out of %d-%d", height, W.heights[1], W.heights[2])
	end
	local w = H.width
	-- (a, b): a runs along the width, b out from the face; "s": a = x, b = y; "e": a = y, b = x
	local function at(a, b, zz)
		if heading == "s" then
			return a, b, zz
		end
		return b, a, zz
	end
	local A0, B0 = x, y
	if heading == "e" then
		A0, B0 = y, x
	end
	local out = {}
	local function put(a, b, zz, id, part)
		local px, py, pz = at(a, b, zz)
		out[#out + 1] = {x = px, y = py, z = pz, id = id, part = part}
	end
	for db = 1, 2 do
		for i = 1, w do
			put(A0 - w + i, B0 + db, z, S.pool, "pool")
		end
	end
	local top = z - height
	if withSource then
		for i = 1, w do
			put(A0 - w + 1 + i, B0 - 1, top, S.pool, "source")
		end
	end
	for k = 0, height - 1 do
		if H.fall then
			put(A0, B0, z - k, H.fall, "fall")
		else
			for i = 1, w do
				put(A0 - w + i, B0, z - k, H.falls[i], "fall")
			end
		end
	end
	for i = 1, #H.lips do
		put(A0 - w + 1 + i, B0, top, H.lips[i], "lip")
	end
	if H.foam then
		put(A0, B0 + 2, z, H.foam, "foam")
	else
		for i = 1, w do
			put(A0 - w + i, B0 + 1, z, H.foams[i], "foam")
		end
	end
	return out
end

function A.checksum(model)
	local h = 7
	local function mix(v)
		h = (h * 31 + (v % 1000003)) % MOD
	end
	for _, t in ipairs(model.tiles) do
		mix(t.x)
		mix(t.y)
		mix(t.z)
		mix(t.ground or 0)
		for _, id in ipairs(t.items) do
			mix(id)
		end
	end
	for _, s in ipairs(model.spawns) do
		mix(s.x)
		mix(s.y)
		mix(s.level)
		mix(s.count)
		mix(A.hash(s.monster))
	end
	for _, l in ipairs(model.links) do
		mix(l.hole.x)
		mix(l.hole.y)
	end
	return h
end

return A
