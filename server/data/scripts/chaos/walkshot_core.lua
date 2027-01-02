-- Walking shots: the pure part (no engine calls). A shot travels tile by tile, so a player can see it come and step out
-- of its way. walkshot.lua draws it and deals the hits, boss_mechanics_core.lua uses the paths for the telegraph kind
-- "shot", tests/walkshot_test.lua runs it. Overview: server/README.md "Walking shots (O1352)".
--
-- A shot (S.new) starts on a tile it does not hit and takes one step at a time:
--   x, y        the start tile
--   dx, dy      the way: one of the eight directions, or any vector (towards a point): the tiles of the true line
--   length      the steps it takes at most (S.MAX_STEPS)
--   halfWidth   tiles it covers to each side of its middle (S.MAX_HALF); a side stops at a wall
--   bounce      how often it turns back off a wall, 0 = it ends there
--   pierce      it goes on after a hit; else the first step that hits somebody is its last
--   split       on its first hit it breaks into this many shots that fan out (S.MAX_SPLIT), splitLength steps each
--   homing      it turns towards the nearest target, at most an eighth of a circle a step; off unless asked for
-- A target is hit once by a shot, and once by all shots that share a `done` table.
-- Only whole numbers, so that the Forge's JavaScript copy takes the same tiles. Lua 5.1 / LuaJIT and Lua 5.3.

ChaosShotCore = ChaosShotCore or {}
local S = ChaosShotCore

local floor, abs, max, min = math.floor, math.abs, math.max, math.min

S.STEP_MS = 200 -- a step, unless the shot says otherwise
S.MIN_STEP_MS = 100
S.MAX_STEPS = 40
S.MAX_HALF = 6
S.MAX_BOUNCE = 3
S.MAX_SPLIT = 4
S.MAX_VOLLEY = 12 -- shots that leave together
-- the eight directions, clockwise from north
S.WAYS = {{0, -1}, {1, -1}, {1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}}

local function key(x, y)
	return x .. "," .. y
end

local function sign(v)
	return v > 0 and 1 or (v < 0 and -1 or 0)
end

local function whole(v, lo, hi, other)
	v = tonumber(v) or other
	return max(lo, min(hi, floor(v)))
end

function S.stepMs(ms)
	return whole(ms, S.MIN_STEP_MS, 2000, S.STEP_MS)
end

-- the index (1..8) of the direction nearest to a vector; nil for no vector
function S.wayOf(dx, dy)
	if dx == 0 and dy == 0 then
		return nil
	end
	local ax, ay = abs(dx), abs(dy)
	local sx, sy = sign(dx), sign(dy)
	if ax > 2 * ay then
		sy = 0
	elseif ay > 2 * ax then
		sx = 0
	end
	for i, w in ipairs(S.WAYS) do
		if w[1] == sx and w[2] == sy then
			return i
		end
	end
end

local function aim(s, dx, dy)
	s.dx, s.dy, s.ex, s.ey = dx, dy, 0, 0
end

function S.new(spec)
	local s = {x = spec.x, y = spec.y, z = spec.z, left = whole(spec.length, 0, S.MAX_STEPS, S.MAX_STEPS),
		half = whole(spec.halfWidth, 0, S.MAX_HALF, 0), bounce = whole(spec.bounce, 0, S.MAX_BOUNCE, 0),
		pierce = spec.pierce == true, split = whole(spec.split, 0, S.MAX_SPLIT, 0), splitLength = spec.splitLength,
		homing = spec.homing == true, done = spec.done or {}, steps = 0}
	aim(s, spec.dx or 0, spec.dy or 0)
	s.bar = {{x = s.x, y = s.y}}
	if (s.dx == 0 and s.dy == 0) or s.left == 0 then
		s.ended = "range"
	end
	return s
end

-- the next step of the line: one tile along the longer side, now and then one along the other
local function nextStep(s)
	local ax, ay = abs(s.dx), abs(s.dy)
	local m = max(ax, ay)
	local mx, my = 0, 0
	s.ex, s.ey = s.ex + ax, s.ey + ay
	if 2 * s.ex >= m then
		s.ex, mx = s.ex - m, sign(s.dx)
	end
	if 2 * s.ey >= m then
		s.ey, my = s.ey - m, sign(s.dy)
	end
	return mx, my
end

local function free(open, x, y, mx, my)
	if not open(x + mx, y + my) then
		return false
	end
	-- not through the gap between two walls that touch at a corner
	return mx == 0 or my == 0 or open(x + mx, y) or open(x, y + my)
end

-- the tiles a shot covers at x, y: its middle first, then outwards, a side ends at a wall
local function barAt(s, open)
	local bar = {{x = s.x, y = s.y}}
	local across = abs(s.dx) >= abs(s.dy)
	for side = -1, 1, 2 do
		for o = 1, s.half do
			local x, y = s.x + (across and 0 or side * o), s.y + (across and side * o or 0)
			if not open(x, y) then
				break
			end
			bar[#bar + 1] = {x = x, y = y}
		end
	end
	return bar
end

-- homing: an eighth of a circle at most towards the nearest of `targets` it has not hit yet
local function turn(s, targets)
	local best, far
	for _, t in ipairs(targets or {}) do
		local d = max(abs(t.x - s.x), abs(t.y - s.y))
		if d > 0 and not s.done[t.id] and (not far or d < far) then
			best, far = t, d
		end
	end
	local want = best and S.wayOf(best.x - s.x, best.y - s.y)
	if not want then
		return
	end
	local now = S.wayOf(s.dx, s.dy)
	local off = (want - now + 4) % 8 - 4
	local w = S.WAYS[(now - 1 + sign(off)) % 8 + 1]
	aim(s, w[1], w[2])
end

-- one step. open(x, y) -> bool is the floor, targets = {{id, x, y}, ...} is only read by a homing shot. Returns true
-- while it flies; s.bar are the tiles it covers now, s.ended says why it is over ("range" or "wall").
function S.advance(s, open, targets)
	if s.ended then
		return false
	end
	if s.left <= 0 then
		s.ended = "range"
		return false
	end
	if s.homing then
		turn(s, targets)
	end
	local mx, my = nextStep(s)
	if not free(open, s.x, s.y, mx, my) then
		if s.bounce <= 0 then
			s.ended = "wall"
			return false
		end
		s.bounce = s.bounce - 1
		local bx = mx ~= 0 and not open(s.x + mx, s.y)
		local by = my ~= 0 and not open(s.x, s.y + my)
		if not bx and not by then
			bx, by = true, true
		end
		aim(s, bx and -s.dx or s.dx, by and -s.dy or s.dy)
		mx, my = nextStep(s)
		if not free(open, s.x, s.y, mx, my) then
			s.ended = "wall"
			return false
		end
	end
	s.x, s.y = s.x + mx, s.y + my
	s.left, s.steps = s.left - 1, s.steps + 1
	s.bar = barAt(s, open)
	return true
end

-- the shot strikes where it is. at(x, y) -> the ids of the targets on a tile. Returns the ids hit now and the shots it
-- broke into; s.ended is "hit" when that was its last step.
function S.strike(s, at)
	local hits, pieces = {}, {}
	if s.ended then
		return hits, pieces
	end
	for _, t in ipairs(s.bar) do
		for _, id in ipairs(at(t.x, t.y) or {}) do
			if not s.done[id] then
				s.done[id] = true
				hits[#hits + 1] = id
			end
		end
	end
	if #hits == 0 then
		return hits, pieces
	end
	if s.split > 0 then
		local way, n = S.wayOf(s.dx, s.dy), s.split
		for i = 1, n do
			-- 2: one to each side; 3: also straight on; 4: two to each side
			local off = i - floor(n / 2) - 1
			if n % 2 == 0 and off >= 0 then
				off = off + 1
			end
			local w = S.WAYS[(way - 1 + off) % 8 + 1]
			pieces[i] = S.new({x = s.x, y = s.y, z = s.z, dx = w[1], dy = w[2], length = s.splitLength or s.left, done = s.done})
		end
		s.split, s.ended = 0, "hit"
	elseif not s.pierce then
		s.ended = "hit"
	end
	return hits, pieces
end

-- the whole way of a shot that hits nobody: {{x, y, bar}, ...}. A homing shot has no way known before.
function S.path(spec, open)
	local s, out = S.new(spec), {}
	s.homing = false
	while S.advance(s, open) do
		out[#out + 1] = {x = s.x, y = s.y, bar = s.bar}
	end
	return out, s.ended
end

-- the tiles of several shots: passes = key -> ms from the launch to the last time a shot strikes there (step n strikes at
-- n x stepMs), and the ms until the last one is over
function S.passes(specs, open, stepMs)
	local out, last = {}, 0
	stepMs = S.stepMs(stepMs)
	for _, spec in ipairs(specs) do
		for n, step in ipairs((S.path(spec, open))) do
			for _, t in ipairs(step.bar) do
				local k = key(t.x, t.y)
				out[k] = max(out[k] or 0, n * stepMs)
			end
			last = max(last, n * stepMs)
		end
	end
	return out, last
end

return S
