-- Seeded 2D noise for the map editor's Lua scripts (O789; docs/MAP_GUIDE.md "Generator in the map editor").
-- Value noise on an integer lattice with smooth steps, fractal sums of octaves and a cave smoother (cellular steps).
-- Pure Lua, the same numbers in the editor's Lua 5.1, LuaJIT and Lua 5.3: every product stays below 2^53 (no float
-- rounding, no 64-bit integer wrap), no bit operators, no math.random (scripts keep their own random stream).
--   local N = dofile("tools/editor_scripts/cinders_noise.lua")
--   local f = N.field(seed, {scale = 14, octaves = 4, persistence = 0.5})
--   local h = f(x, y)                -- 0 <= h < 1, smooth over about `scale` tiles
--   local grid = N.grid(seed, w, h, opts)   -- grid[y][x] for 1 <= x <= w, 1 <= y <= h
--   N.smoothCave(solid, w, h, passes)       -- solid[y][x] booleans: 5 of 9 rule, the border stays solid
local M = {}

local floor = math.floor
local MOD = 2147483647 -- 2^31 - 1, the Park-Miller modulus

-- one Park-Miller step after adding v: n and v below MOD, the product below 2^47
local function mix(n, v)
	n = (n + v % MOD) % MOD
	n = (n * 48271) % MOD
	n = (n * 48271) % MOD
	return n
end

-- the seed as a lattice start (any number: negatives and fractions fold into 1..MOD-1)
function M.seedBase(seed)
	local s = floor(tonumber(seed) or 1) % MOD
	if s == 0 then
		s = 1
	end
	return mix(s, 12345)
end

-- the lattice value of the integer point (ix, iy): 0 <= v < 1
function M.lattice(base, ix, iy)
	return mix(mix(base, ix), iy) / MOD
end

local function smooth(t)
	return t * t * (3 - 2 * t)
end

-- value noise at (x, y) in lattice units: 0 <= v < 1
function M.value(base, x, y)
	local ix, iy = floor(x), floor(y)
	local fx, fy = smooth(x - ix), smooth(y - iy)
	local a = M.lattice(base, ix, iy)
	local b = M.lattice(base, ix + 1, iy)
	local c = M.lattice(base, ix, iy + 1)
	local d = M.lattice(base, ix + 1, iy + 1)
	local top = a + (b - a) * fx
	local bottom = c + (d - c) * fx
	return top + (bottom - top) * fy
end

-- a fractal field: opts.scale (tiles per lattice cell of the first octave, default 12), opts.octaves (1-8, default 4),
-- opts.persistence (weight of each next octave, default 0.5), opts.lacunarity (frequency step, default 2)
function M.field(seed, opts)
	opts = opts or {}
	local scale = tonumber(opts.scale) or 12
	if scale < 1 then
		scale = 1
	end
	local octaves = floor(tonumber(opts.octaves) or 4)
	if octaves < 1 then
		octaves = 1
	elseif octaves > 8 then
		octaves = 8
	end
	local persistence = tonumber(opts.persistence) or 0.5
	local lacunarity = tonumber(opts.lacunarity) or 2
	local bases, total, amp = {}, 0, 1
	for o = 1, octaves do
		bases[o] = M.seedBase((tonumber(seed) or 1) + o * 7919)
		total = total + amp
		amp = amp * persistence
	end
	return function(x, y)
		local sum, a, freq = 0, 1, 1 / scale
		for o = 1, octaves do
			-- each octave is shifted so the lattice points of the octaves do not line up
			sum = sum + a * M.value(bases[o], x * freq + o * 17.31, y * freq + o * 9.73)
			a = a * persistence
			freq = freq * lacunarity
		end
		local v = sum / total
		if v >= 1 then
			v = 0.999999
		end
		return v
	end
end

-- grid[y][x] of the field for 1 <= x <= w, 1 <= y <= h (x, y as given: the caller adds its own offset)
function M.grid(seed, w, h, opts)
	local f = M.field(seed, opts)
	local g = {}
	for y = 1, h do
		local row = {}
		for x = 1, w do
			row[x] = f(x, y)
		end
		g[y] = row
	end
	return g
end

-- cellular cave smoothing: a cell becomes solid with 5 or more solid cells among itself and its 8 neighbours,
-- open otherwise; cells outside the grid count as solid, the outer ring stays solid. Changes `solid` in place.
function M.smoothCave(solid, w, h, passes)
	for _ = 1, floor(tonumber(passes) or 0) do
		local nextRows = {}
		for y = 1, h do
			local row = {}
			for x = 1, w do
				if x == 1 or y == 1 or x == w or y == h then
					row[x] = true
				else
					local n = 0
					for dy = -1, 1 do
						local r = solid[y + dy]
						for dx = -1, 1 do
							if r[x + dx] then
								n = n + 1
							end
						end
					end
					row[x] = n >= 5
				end
			end
			nextRows[y] = row
		end
		for y = 1, h do
			solid[y] = nextRows[y]
		end
	end
	return solid
end

-- the open cells reached from (sx, sy) by 4-neighbour steps: a set "x:y" -> true and its size
function M.reach(solid, w, h, sx, sy)
	local seen, n = {}, 0
	if sx < 1 or sy < 1 or sx > w or sy > h or solid[sy][sx] then
		return seen, 0
	end
	local stack = {{sx, sy}}
	seen[sx .. ":" .. sy] = true
	while #stack > 0 do
		local p = table.remove(stack)
		n = n + 1
		local x, y = p[1], p[2]
		local steps = {{x + 1, y}, {x - 1, y}, {x, y + 1}, {x, y - 1}}
		for i = 1, 4 do
			local qx, qy = steps[i][1], steps[i][2]
			local key = qx .. ":" .. qy
			if qx >= 1 and qy >= 1 and qx <= w and qy <= h and not solid[qy][qx] and not seen[key] then
				seen[key] = true
				stack[#stack + 1] = {qx, qy}
			end
		end
	end
	return seen, n
end

return M
