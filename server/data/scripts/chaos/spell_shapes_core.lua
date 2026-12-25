-- spell_shapes_core.lua: the shared shapes of the new spells of every class (O982, docs/NOVAS_MAGIAS.md 3, lot 0). Pure rules: the
-- tiles and the times of a shape, no engine call. The cast (data/spells/chaos/_attackkit.lua A.castShape) asks S.timeline for the
-- steps and deals each one at its time; tests/spell_shapes_test.lua runs both, the cast on a fake engine.
--
-- A spec of a new spell (new_spells_<line>_config.lua) is an attack kit spec (attack_kit_core.lua: pMin.. bMax, scale, school,
-- power, ctype, range, fx, vfx, shot) whose `shape` is one of S.SHAPES, with the fields of its shape:
--   chain    jumps (targets after the first, 1-8), jumpRadius (tiles, 1-6), falloff (each jump x this, 0.3-1)
--   zone     radius (0-4), pulses (2-12), pulseMs (300-3000), at = "target" | "self"; the first pulse at once
--   delayed  radius (0-4), delayMs (500-3000), at = "target" | "self"; warnFx on the tiles at once, the blast after delayMs
--   cross    arm (1-6), diagonal (true: an X, false: a +), at = "target" | "self"; the centre once
--   rain     radius (1-5), drops (2-20), dropMs (100-1000), at = "target" | "self"; one random tile a drop, each tile once while
--            the disc has fresh tiles
--   dash     length (1-6), leap (true: jumps over what blocks, lands on the last free tile; false: stops before it), width (0-1:
--            the tiles beside the path too); the caster moves, the path is hit
--   bend     length (2-10), from the caster toward the target and turning to keep on it every step (a beam that bends)
--   phased   phases = {{atMs, ring | radius, mult}, ...} (2-6 phases, times rising, ring = the tiles at that Chebyshev distance,
--            radius = the disc); a phased ultimate
--   drawn    frames = {{atMs, rows, mult, warn}, ...} (1-12 frames, times rising): an area drawn tile by tile, one frame a time
--            (O1079, the spell editor of the Forge writes it). rows are texts of one length, north on top: "#" a tile, "." none,
--            "o" the centre (at) not hit, "O" the centre hit; one centre a frame, at most 15 x 15 with the centre at most 7 tiles
--            from every edge. at = "target" | "self"; turn (true): drawn as if the caster faced north, turned to where the cast goes.
--            warn (true): the frame only shows warnFx / nswarn, no damage
-- Every step a timeline gives is {atMs, tiles = {{x, y}, ...}, mult, warn}: deal lo..hi x mult to every enemy on the tiles at atMs
-- (warn: only the warning effect, no damage). The chain is the one shape decided by the creatures: S.chainOrder.
-- Plain Lua 5.1 / LuaJIT / 5.3.

ChaosSpellShapes = ChaosSpellShapes or {}
local S = ChaosSpellShapes

local abs, max, min, floor = math.abs, math.max, math.min, math.floor

S.SHAPES = {chain = true, zone = true, delayed = true, cross = true, rain = true, dash = true, bend = true, phased = true, drawn = true}
-- the engine's direction steps (NORTH 0, EAST 1, SOUTH 2, WEST 3, SOUTHWEST 4, SOUTHEAST 5, NORTHWEST 6, NORTHEAST 7), the same as
-- ChaosAttackKitCore.STEP
S.STEP = {[0] = {0, -1}, [1] = {1, 0}, [2] = {0, 1}, [3] = {-1, 0}, [4] = {-1, 1}, [5] = {1, 1}, [6] = {-1, -1}, [7] = {1, -1}}

-- the bounds of every field (inclusive); S.validate holds a spec to them
S.BOUNDS = {
	jumps = {1, 8}, jumpRadius = {1, 6}, falloff = {0.3, 1}, radius = {0, 5}, pulses = {2, 12}, pulseMs = {300, 3000},
	delayMs = {500, 3000}, arm = {1, 6}, drops = {2, 20}, dropMs = {100, 1000}, length = {1, 10}, width = {0, 1},
}
-- the longest a shape may run (ms): a step later than this is refused, so a spell never outlives its cooldown rung by much
S.MAX_MS = 6000

-- ------------------------------------------------------------------------------------------------------ helpers
-- the offsets of a disc, the engine's circle rule (radius 1 keeps the 3x3 square, the corners cut from radius 2)
function S.disc(cx, cy, radius)
	local out = {}
	for dy = -radius, radius do
		for dx = -radius, radius do
			if dx * dx + dy * dy <= radius * radius + radius then
				out[#out + 1] = {cx + dx, cy + dy}
			end
		end
	end
	return out
end

-- the tiles at exactly Chebyshev distance `r` (r 0: the centre)
function S.ring(cx, cy, r)
	if r == 0 then
		return {{cx, cy}}
	end
	local out = {}
	for dy = -r, r do
		for dx = -r, r do
			if max(abs(dx), abs(dy)) == r then
				out[#out + 1] = {cx + dx, cy + dy}
			end
		end
	end
	return out
end

-- the direction (a S.STEP key) from one tile to another, the rule of ChaosAttackKitCore.dirTo
function S.dirTo(from, to)
	local dx, dy = to.x - from.x, to.y - from.y
	if dx == 0 and dy == 0 then
		return 2
	end
	local sx = dx > 0 and 1 or (dx < 0 and -1 or 0)
	local sy = dy > 0 and 1 or (dy < 0 and -1 or 0)
	if abs(dx) >= 2 * abs(dy) then
		sy = 0
	elseif abs(dy) >= 2 * abs(dx) then
		sx = 0
	end
	for dir, s in pairs(S.STEP) do
		if s[1] == sx and s[2] == sy then
			return dir
		end
	end
	return 2
end

local function key(t)
	return t[1] .. ":" .. t[2]
end

function S.tileSet(tiles)
	local set = {}
	for _, t in ipairs(tiles) do
		set[key(t)] = true
	end
	return set
end

-- the middle tile of a list of tiles: the mean, rounded half up (the disc of a zone gives its centre); {} gives nil (O1060)
function S.centre(tiles)
	if #tiles == 0 then
		return nil
	end
	local sx, sy = 0, 0
	for _, t in ipairs(tiles) do
		sx, sy = sx + t[1], sy + t[2]
	end
	return {floor(sx / #tiles + 0.5), floor(sy / #tiles + 0.5)}
end

-- ------------------------------------------------------------------------------------------------------- shapes
-- a + (diagonal false) or an X (true) with arms of `arm` tiles round a centre, the centre once
function S.cross(cx, cy, arm, diagonal)
	local out = {{cx, cy}}
	local dirs = diagonal and {4, 5, 6, 7} or {0, 1, 2, 3}
	for _, d in ipairs(dirs) do
		local s = S.STEP[d]
		for i = 1, arm do
			out[#out + 1] = {cx + s[1] * i, cy + s[2] * i}
		end
	end
	return out
end

-- `drops` tiles of the disc of `radius`, one a drop; rng(n) gives a whole number 1..n (math.random in the game, a fixed list in
-- the tests). A tile falls once while the disc has fresh tiles, then the disc is used again.
function S.rain(cx, cy, radius, drops, rng)
	local all = S.disc(cx, cy, radius)
	local pool, out = {}, {}
	for i = 1, drops do
		if #pool == 0 then
			for j = 1, #all do
				pool[j] = all[j]
			end
		end
		local k = rng(#pool)
		k = min(max(floor(k), 1), #pool)
		out[i] = pool[k]
		table.remove(pool, k)
	end
	return out
end

-- The path of a dash from the caster toward `dir`: blocked(x, y) is true where the caster may not stand (a wall, a creature, a
-- protection zone). A dash stops before the first blocked tile and that tile is hit too (the charge ends against the monster in its
-- way; `stop` already ended it before a wall); a leap goes over it and lands on the last free tile of its length.
-- Returns tiles through the landing or the selected target if farther (width 1 includes the neighbours), the
-- landing {x, y} or nil when the caster does not move (a dash into a blocked first tile still hits that tile), and {} when nothing
-- is passed or hit.
function S.dash(cx, cy, dir, length, leap, blocked, width, stop, target)
	local s = S.STEP[dir] or S.STEP[2]
	local land, bump, reach
	local steps = {}
	for i = 1, length do
		local x, y = cx + s[1] * i, cy + s[2] * i
		if stop and stop(x, y) then
			break
		end
		local blockedHere = blocked(x, y)
		if blockedHere then
			if not leap then
				bump = {x, y}
				break
			end
		else
			land = {x, y}
		end
		steps[#steps + 1] = {x, y}
		-- A leap may reach its target beyond the last legal landing, even in a full lane.
		-- Only tiles actually traversed before stop() qualify.
		if not blockedHere or (target and target.x == x and target.y == y) then
			reach = i
		end
	end
	if not reach and not bump then
		return {}, nil
	end
	local path = {}
	for i = 1, reach or 0 do
		path[i] = steps[i]
	end
	if bump then
		path[#path + 1] = bump
	end
	if (width or 0) >= 1 and (dir or 2) <= 3 then
		-- the tiles beside a straight path (a diagonal dash keeps its one tile width)
		local side = (dir == 0 or dir == 2) and S.STEP[1] or S.STEP[0]
		local n = #path
		for i = 1, n do
			local t = path[i]
			path[#path + 1] = {t[1] + side[1], t[2] + side[2]}
			path[#path + 1] = {t[1] - side[1], t[2] - side[2]}
		end
	end
	return path, land
end

-- a beam of `length` tiles from the caster that turns toward the target every step (past the target it keeps its last heading)
function S.bend(from, to, length)
	local out = {}
	local x, y = from.x, from.y
	local dir = S.dirTo(from, to)
	local reached = false
	for _ = 1, length do
		if x == to.x and y == to.y then
			reached = true
		end
		if not reached then
			dir = S.dirTo({x = x, y = y}, to)
		end
		local s = S.STEP[dir]
		x, y = x + s[1], y + s[2]
		out[#out + 1] = {x, y}
	end
	return out
end

-- Match Missile::setPath in the client. Round up so damage never precedes arrival.
function S.flightMs(a, b)
	local length = math.sqrt((b.x - a.x) ^ 2 + (b.y - a.y) ^ 2)
	return math.ceil(150 * math.sqrt(math.max(1, length)))
end

-- The chain: from the first target, `jumps` more jumps, each to the nearest enemy within jumpRadius of the last one hit (Chebyshev,
-- the same floor) that is not hit yet, ties by the lower id. `list` is {{id, x, y, z}, ...} of the enemies round. Returns
-- {{id, mult}, ...} in hit order: the first target x 1, each jump x falloff more.
function S.chainOrder(first, list, jumps, jumpRadius, falloff)
	local out = {{first.id, 1}}
	local hit = {[first.id] = true}
	local last, mult = first, 1
	for _ = 1, jumps do
		local best, bestD
		for _, c in ipairs(list) do
			if not hit[c.id] and c.z == last.z then
				local d = max(abs(c.x - last.x), abs(c.y - last.y))
				if d <= jumpRadius and (not best or d < bestD or (d == bestD and c.id < best.id)) then
					best, bestD = c, d
				end
			end
		end
		if not best then
			break
		end
		mult = mult * falloff
		out[#out + 1] = {best.id, mult}
		hit[best.id] = true
		last = best
	end
	return out
end

-- the offsets {{dx, dy}, ...} a drawn frame hits from its centre, in reading order; nil and why when it is not sound (O1079)
S.DRAWN_REACH = 7
S.DRAWN_FRAMES = 12
function S.drawn(rows)
	if type(rows) ~= "table" or #rows < 1 or #rows > 2 * S.DRAWN_REACH + 1 then
		return nil, "a frame has 1-" .. (2 * S.DRAWN_REACH + 1) .. " rows"
	end
	local cx, cy
	for y, row in ipairs(rows) do
		if type(row) ~= "string" or #row ~= #rows[1] or #row < 1 or row:find("[^#%.oO]") then
			return nil, "row " .. y .. " must be a text of # . o O as long as the first"
		end
		for x = 1, #row do
			if row:sub(x, x):lower() == "o" then
				if cx then
					return nil, "a frame has one centre"
				end
				cx, cy = x, y
			end
		end
	end
	if not cx then
		return nil, "a frame needs its centre (o or O)"
	end
	local out = {}
	for y, row in ipairs(rows) do
		for x = 1, #row do
			local c = row:sub(x, x)
			if max(abs(x - cx), abs(y - cy)) > S.DRAWN_REACH then
				return nil, "a frame reaches at most " .. S.DRAWN_REACH .. " tiles from its centre"
			end
			if c == "#" or c == "O" then
				out[#out + 1] = {x - cx, y - cy}
			end
		end
	end
	return out
end

-- an offset drawn facing north turned to `dir`; a diagonal cast takes the side it leans to, north or south
function S.turned(dx, dy, dir)
	local s = S.STEP[dir] or S.STEP[2]
	if s[2] < 0 then
		return dx, dy
	elseif s[2] > 0 then
		return -dx, -dy
	elseif s[1] > 0 then
		return -dy, dx
	end
	return dy, -dx
end

-- ---------------------------------------------------------------------------------------------------- timeline
-- the steps of a shape: o = {origin = {x, y, z} (the caster), target = {x, y, z} or nil, dir (a S.STEP key), rng, blocked}.
-- The chain gives no tile steps (S.chainOrder decides it); the dash gives one step at once, its `land` the tile the caster moves to.
function S.timeline(spec, o)
	local shape = spec.shape
	local c = (spec.at == "self" or not o.target) and o.origin or o.target
	local steps = {}
	if shape == "zone" then
		local tiles = S.disc(c.x, c.y, spec.radius)
		for i = 1, spec.pulses do
			steps[i] = {atMs = (i - 1) * spec.pulseMs, tiles = tiles, mult = 1}
		end
	elseif shape == "delayed" then
		local tiles = S.disc(c.x, c.y, spec.radius)
		steps[1] = {atMs = 0, tiles = tiles, mult = 0, warn = true}
		steps[2] = {atMs = spec.delayMs, tiles = tiles, mult = 1}
	elseif shape == "cross" then
		steps[1] = {atMs = 0, tiles = S.cross(c.x, c.y, spec.arm, spec.diagonal), mult = 1}
	elseif shape == "rain" then
		for i, t in ipairs(S.rain(c.x, c.y, spec.radius, spec.drops, o.rng or function() return 1 end)) do
			steps[i] = {atMs = (i - 1) * spec.dropMs, tiles = {t}, mult = 1}
		end
	elseif shape == "dash" then
		local path, land = S.dash(o.origin.x, o.origin.y, o.dir or 2, spec.length, spec.leap, o.blocked or function() return false end,
			spec.width, o.stop, o.target and o.target.z == o.origin.z and o.target or nil)
		if #path > 0 then
			steps[1] = {atMs = 0, tiles = path, mult = 1, land = land}
		end
	elseif shape == "bend" then
		steps[1] = {atMs = 0, tiles = S.bend(o.origin, o.target or c, spec.length), mult = 1}
	elseif shape == "phased" then
		for i, ph in ipairs(spec.phases) do
			local tiles = ph.ring and S.ring(c.x, c.y, ph.ring) or S.disc(c.x, c.y, ph.radius or 0)
			steps[i] = {atMs = ph.atMs, tiles = tiles, mult = ph.mult or 1}
		end
	elseif shape == "drawn" then
		for _, fr in ipairs(spec.frames) do
			local tiles = {}
			for i, t in ipairs(S.drawn(fr.rows) or {}) do
				local dx, dy = t[1], t[2]
				if spec.turn then
					dx, dy = S.turned(dx, dy, o.dir or 2)
				end
				tiles[i] = {c.x + dx, c.y + dy}
			end
			if #tiles > 0 then
				steps[#steps + 1] = {atMs = fr.atMs, tiles = tiles, mult = fr.warn and 0 or fr.mult or 1, warn = fr.warn}
			end
		end
	end
	return steps
end

-- the damage of one cast on one target standing still on the centre, as a multiple of one hit (the models' `dmg` factor): the
-- pulses a tile at the centre takes, the chain's first target, the rain's drops expected on the centre tile
function S.hitsOnCentre(spec)
	local shape = spec.shape
	if shape == "zone" then
		return spec.pulses
	elseif shape == "rain" then
		local n = #S.disc(0, 0, spec.radius)
		return spec.drops / n
	elseif shape == "phased" then
		local sum = 0
		for _, ph in ipairs(spec.phases) do
			if (ph.ring == 0) or (ph.ring == nil) then
				sum = sum + (ph.mult or 1)
			end
		end
		return sum
	elseif shape == "drawn" then
		local sum = 0
		for _, fr in ipairs(spec.frames) do
			for _, t in ipairs(not fr.warn and S.drawn(fr.rows) or {}) do
				if t[1] == 0 and t[2] == 0 then
					sum = sum + (fr.mult or 1)
				end
			end
		end
		return sum
	end
	return 1
end

-- ------------------------------------------------------------------------------------------------------ validation
local function inBounds(spec, field, bad, keyName)
	local b = S.BOUNDS[field]
	local v = spec[field]
	if type(v) ~= "number" or v < b[1] or v > b[2] then
		bad[#bad + 1] = keyName .. ": " .. field .. " must be " .. b[1] .. "-" .. b[2] .. " (" .. tostring(v) .. ")"
	end
end

-- the problems of a spec's shape fields (an empty list when it is sound)
function S.validate(spec, keyName)
	keyName = keyName or tostring(spec.key or spec.name)
	local bad = {}
	local shape = spec.shape
	if not S.SHAPES[shape] then
		return {keyName .. ": shape " .. tostring(shape) .. " is not a shape of spell_shapes_core.lua"}
	end
	local need = ({
		chain = {"jumps", "jumpRadius", "falloff"}, zone = {"radius", "pulses", "pulseMs"}, delayed = {"radius", "delayMs"},
		cross = {"arm"}, rain = {"radius", "drops", "dropMs"}, dash = {"length"}, bend = {"length"}, phased = {}, drawn = {},
	})[shape]
	for _, f in ipairs(need) do
		inBounds(spec, f, bad, keyName)
	end
	if spec.at and spec.at ~= "target" and spec.at ~= "self" then
		bad[#bad + 1] = keyName .. ": at must be target or self"
	end
	if shape == "delayed" and not spec.warnFx then
		bad[#bad + 1] = keyName .. ": a delayed blast needs warnFx (the warning on its tiles)"
	end
	if shape == "dash" and spec.width ~= nil then
		inBounds(spec, "width", bad, keyName)
	end
	if shape == "bend" and (spec.length or 0) < 2 then
		bad[#bad + 1] = keyName .. ": a bending beam is at least 2 tiles"
	end
	if shape == "phased" then
		local ph = spec.phases
		if type(ph) ~= "table" or #ph < 2 or #ph > 6 then
			bad[#bad + 1] = keyName .. ": phases must list 2-6 phases"
		else
			local last = -1
			for i, p in ipairs(ph) do
				if type(p.atMs) ~= "number" or p.atMs <= last then
					bad[#bad + 1] = keyName .. ": phase " .. i .. " atMs must rise"
				end
				last = p.atMs or last
				if (p.ring == nil) == (p.radius == nil) then
					bad[#bad + 1] = keyName .. ": phase " .. i .. " names a ring or a radius"
				end
				if (p.ring or p.radius or 0) > 5 or (p.ring or p.radius or 0) < 0 then
					bad[#bad + 1] = keyName .. ": phase " .. i .. " ring / radius 0-5"
				end
				if p.mult ~= nil and (p.mult <= 0 or p.mult > 3) then
					bad[#bad + 1] = keyName .. ": phase " .. i .. " mult above 0, at most 3"
				end
			end
		end
	end
	if shape == "drawn" then
		local fs = spec.frames
		if type(fs) ~= "table" or #fs < 1 or #fs > S.DRAWN_FRAMES then
			bad[#bad + 1] = keyName .. ": frames must list 1-" .. S.DRAWN_FRAMES .. " frames"
		else
			local last, hits = -1, 0
			for i, fr in ipairs(fs) do
				local tiles, why = S.drawn(fr.rows)
				if not tiles then
					bad[#bad + 1] = keyName .. ": frame " .. i .. ": " .. why
				elseif #tiles == 0 then
					bad[#bad + 1] = keyName .. ": frame " .. i .. " has no tile"
				elseif not fr.warn then
					hits = hits + 1
				end
				if type(fr.atMs) ~= "number" or fr.atMs <= last then
					bad[#bad + 1] = keyName .. ": frame " .. i .. " atMs must rise"
				end
				last = type(fr.atMs) == "number" and fr.atMs or last
				if fr.mult ~= nil and (type(fr.mult) ~= "number" or fr.mult <= 0 or fr.mult > 3) then
					bad[#bad + 1] = keyName .. ": frame " .. i .. " mult above 0, at most 3"
				end
				if fr.warn and not spec.warnFx then
					bad[#bad + 1] = keyName .. ": frame " .. i .. " warns and the spell has no warnFx"
				end
			end
			if hits == 0 then
				bad[#bad + 1] = keyName .. ": no frame deals damage"
			end
		end
	end
	local last = 0
	if shape == "zone" and spec.pulses and spec.pulseMs then
		last = (spec.pulses - 1) * spec.pulseMs
	elseif shape == "rain" and spec.drops and spec.dropMs then
		last = (spec.drops - 1) * spec.dropMs
	elseif shape == "delayed" then
		last = spec.delayMs or 0
	elseif shape == "phased" and type(spec.phases) == "table" and #spec.phases > 0 then
		last = spec.phases[#spec.phases].atMs or 0
	elseif shape == "drawn" and type(spec.frames) == "table" and #spec.frames > 0 then
		last = spec.frames[#spec.frames].atMs or 0
	end
	if last > S.MAX_MS then
		bad[#bad + 1] = keyName .. ": runs " .. last .. " ms, at most " .. S.MAX_MS
	end
	table.sort(bad)
	return bad
end

return S
