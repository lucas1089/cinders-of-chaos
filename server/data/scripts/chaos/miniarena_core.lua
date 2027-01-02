-- The small arena of three scheduled mini-events (O1349): the pure part, no engine call. Glue: miniarena.lua; numbers:
-- minievents_config.lua `arena` and kinds[*].arena; tests: tests/miniarena_test.lua; overview: server/README.md "Scheduled
-- mini-events (O829)", Arena games.
-- A game is a table that step() moves on. Only where a player stands decides: no level, no gear, no damage.
--   survival   chasers walk after the players; more of them and faster every round; a chaser on a player's tile is a touch
--   safetiles  a few tiles are safe each round, fewer every round; who stands elsewhere when the time ends is out
--   firerain   marked tiles burn after a moment; more tiles, more often, less warning every round
-- Positions in here are {x, y} inside the room: 1 .. w, 1 .. h. The random source is handed in (rng(a, b), both included).
-- Lua 5.1 / LuaJIT and Lua 5.3.

ChaosMiniArenaCore = ChaosMiniArenaCore or {}
local A = ChaosMiniArenaCore

local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- ===================================================================== the room
-- ar.origin is the north-west wall corner: the floor is origin + 1 .. origin + w
function A.toRoom(ar, pos)
	if not pos or pos.z ~= ar.origin.z then
		return nil
	end
	local x, y = pos.x - ar.origin.x, pos.y - ar.origin.y
	if x < 1 or y < 1 or x > ar.w or y > ar.h then
		return nil
	end
	return x, y
end

function A.toMap(ar, x, y)
	return {x = ar.origin.x + x, y = ar.origin.y + y, z = ar.origin.z}
end

-- the room with its walls
function A.inBox(ar, pos)
	return pos ~= nil and pos.z == ar.origin.z and pos.x >= ar.origin.x and pos.y >= ar.origin.y
		and pos.x <= ar.origin.x + ar.w + 1 and pos.y <= ar.origin.y + ar.h + 1
end

-- every tile of the box: {x, y, z, wall}
function A.footprint(ar)
	local out = {}
	for y = 0, ar.h + 1 do
		for x = 0, ar.w + 1 do
			local t = A.toMap(ar, x, y)
			t.wall = x == 0 or y == 0 or x == ar.w + 1 or y == ar.h + 1
			out[#out + 1] = t
		end
	end
	return out
end

-- where the n-th player arrives: rings round the middle
function A.arrival(ar, n)
	local cx, cy = floor((ar.w + 1) / 2), floor((ar.h + 1) / 2)
	local list = {{x = cx, y = cy}}
	for r = 1, 3 do
		for y = cy - r, cy + r do
			for x = cx - r, cx + r do
				if max(abs(x - cx), abs(y - cy)) == r and x >= 1 and y >= 1 and x <= ar.w and y <= ar.h then
					list[#list + 1] = {x = x, y = y}
				end
			end
		end
	end
	return list[(n - 1) % #list + 1]
end

-- ===================================================================== the ramp
-- 0 in the first round, 1 from round rampRounds on
function A.ramp(g, round)
	local n = max(2, g.rampRounds or 12)
	return min(1, max(0, (round - 1) / (n - 1)))
end

local function line(pair, p)
	return pair[1] + (pair[2] - pair[1]) * p
end

-- the numbers of a round
function A.round(g, round)
	local p = A.ramp(g, round)
	if g.game == "survival" then
		return {count = floor(line(g.count, p) + 0.5), periodMs = floor(line(g.periodMs, p)), ms = g.roundSeconds * 1000}
	elseif g.game == "safetiles" then
		local a, b = g.safe[1], g.safe[2]
		local warn = floor(line(g.warnMs, p))
		-- a falling curve: the many tiles go first, one by one at the end
		return {safe = max(1, floor(a * (b / a) ^ p + 0.5)), warnMs = warn, ms = warn + g.restMs}
	end
	return {share = line(g.share, p), everyMs = floor(line(g.everyMs, p)), warnMs = floor(line(g.warnMs, p)), ms = g.roundSeconds * 1000}
end

-- seconds from the first round to the end of round n
function A.secondsTo(g, n)
	local ms = 0
	for r = 1, n do
		ms = ms + A.round(g, r).ms
	end
	return ms / 1000
end

-- ===================================================================== helpers
local function key(x, y)
	return x * 100 + y
end
A.key = key

local function dist(a, b)
	return abs(a.x - b.x) + abs(a.y - b.y)
end

-- a list of every tile in a random order
local function shuffled(ar, rng)
	local list = {}
	for y = 1, ar.h do
		for x = 1, ar.w do
			list[#list + 1] = {x = x, y = y}
		end
	end
	for i = #list, 2, -1 do
		local j = rng(1, i)
		list[i], list[j] = list[j], list[i]
	end
	return list
end

-- players: guid -> {x, y}; the worst walk of a player to the nearest of `tiles`
local function worstWalk(tiles, players)
	local worst = 0
	for _, p in pairs(players) do
		local best = math.huge
		for _, t in ipairs(tiles) do
			best = min(best, dist(p, t))
		end
		worst = max(worst, best)
	end
	return worst
end
A.worstWalk = worstWalk

-- the safe tiles of a round: random, and drawn again until every player can walk to one in time (the best draw otherwise)
function A.safeTiles(ar, n, warnMs, players, rng)
	local reach = floor((warnMs - ar.reactMs) / ar.stepMs)
	local best, bestWalk
	for _ = 1, 30 do
		local list, pick = shuffled(ar, rng), {}
		for i = 1, min(n, #list) do
			pick[i] = list[i]
		end
		local walk = worstWalk(pick, players)
		if walk <= reach then
			return pick
		end
		if not best or walk < bestWalk then
			best, bestWalk = pick, walk
		end
	end
	return best
end

-- the tiles of a burn: some under the players themselves, the rest anywhere; every player keeps its own tile or one beside
-- it free (of the burns already on their way too, when there is one). busy: key -> true
function A.burnTiles(ar, g, share, players, busy, rng)
	local keep, pick, have = {}, {}, {}
	for _, p in pairs(players) do
		local own, beside, late = key(p.x, p.y), {}, {}
		for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
			local x, y = p.x + d[1], p.y + d[2]
			if x >= 1 and y >= 1 and x <= ar.w and y <= ar.h then
				local list = busy[key(x, y)] and late or beside
				list[#list + 1] = key(x, y)
			end
		end
		local from = #beside > 0 and beside or late
		if rng(1, 100) <= g.aim * 100 then
			keep[from[rng(1, #from)]] = true
			if not have[own] then
				have[own] = true
				pick[#pick + 1] = {x = p.x, y = p.y}
			end
		else
			keep[own] = true
		end
	end
	local out = {}
	for _, t in ipairs(pick) do -- another player's way out wins over an aimed tile
		if not keep[key(t.x, t.y)] then
			out[#out + 1] = t
		end
	end
	local want = floor(ar.w * ar.h * share + 0.5)
	for _, t in ipairs(shuffled(ar, rng)) do
		if #out >= want then
			break
		end
		local k = key(t.x, t.y)
		if not keep[k] and not have[k] then
			out[#out + 1] = t
		end
	end
	return out
end

-- a border tile far from every player for a new chaser
function A.spawnTile(ar, players, taken, rng)
	local best, bestD
	for _, t in ipairs(shuffled(ar, rng)) do
		if (t.x == 1 or t.y == 1 or t.x == ar.w or t.y == ar.h) and not taken[key(t.x, t.y)] then
			local d = math.huge
			for _, p in pairs(players) do
				d = min(d, dist(p, t))
			end
			if d >= 6 then
				return t
			end
			if not best or d > bestD then
				best, bestD = t, d
			end
		end
	end
	return best
end

-- one step of a chaser toward the nearest player, straight steps only, now and then a random one; never onto another chaser
function A.chase(ar, g, c, players, taken, rng)
	local target, bestD
	for guid, p in pairs(players) do
		local d = dist(c, p)
		if not target or d < bestD or (d == bestD and guid < target) then
			target, bestD = guid, d
		end
	end
	local tries = {}
	local p = target and players[target]
	if p and not (bestD > 1 and rng(1, 100) <= g.stray * 100) then
		local dx, dy = p.x - c.x, p.y - c.y
		local h, v = {dx > 0 and 1 or -1, 0}, {0, dy > 0 and 1 or -1}
		if abs(dx) >= abs(dy) then
			tries = dy ~= 0 and {h, v} or {h}
		else
			tries = dx ~= 0 and {v, h} or {v}
		end
	else
		local d = ({{1, 0}, {-1, 0}, {0, 1}, {0, -1}})[rng(1, 4)]
		tries = {d}
	end
	for _, d in ipairs(tries) do
		local x, y = c.x + d[1], c.y + d[2]
		if x >= 1 and y >= 1 and x <= ar.w and y <= ar.h and not taken[key(x, y)] then
			return x, y
		end
	end
	return nil
end

-- ===================================================================== the game
-- the first round comes after readyMs. solo: one player from the start, the game goes on until it is out
function A.new(ar, g, now, players)
	local n = 0
	for _ in pairs(players) do
		n = n + 1
	end
	return {ar = ar, g = g, round = 0, startAt = now, roundEnd = now + ar.readyMs, chasers = {}, burns = {}, seq = 0, outs = 0, solo = n <= 1}
end

-- moves the game on to `now` (ms). players: guid -> {x, y} of those still in. Returns a list of what happened, in order:
--   {do_ = "scored"}                          a round ended: everyone still in gets it
--   {do_ = "round", round}                    a round began
--   {do_ = "spawn", id, x, y}                 a chaser came
--   {do_ = "move", id, x, y}                  a chaser walked
--   {do_ = "mark", id, tiles, ms, safe}       floor marks (safe: these tiles save; else these burn)
--   {do_ = "strike", id, tiles, safe}         the marks' time ended
--   {do_ = "out", guid}                       a player is out
--   {do_ = "win", guid}                       the last one standing: the round counts for it
--   {do_ = "over"}                            the game ended
function A.step(s, now, players, rng)
	local ev, alive = {}, {}
	local g, ar = s.g, s.ar
	local function add(e)
		ev[#ev + 1] = e
	end
	for guid, p in pairs(players) do
		alive[guid] = p
	end
	local function out(guid)
		alive[guid] = nil
		s.outs = s.outs + 1
		add({do_ = "out", guid = guid})
	end
	if s.over then
		return ev
	end

	-- what strikes now comes before the round's end: the last strike of a round belongs to it
	for i = 1, #s.burns do
		local b = s.burns[i]
		if b and not b.done and now >= b.at then
			b.done = true
			add({do_ = "strike", id = b.id, tiles = b.tiles, safe = b.safe})
			for guid, p in pairs(players) do
				if alive[guid] and (b.set[key(p.x, p.y)] == true) ~= b.safe then
					out(guid)
				end
			end
		end
	end
	for i = #s.burns, 1, -1 do
		if s.burns[i].done then
			table.remove(s.burns, i)
		end
	end
	for _, c in ipairs(s.chasers) do -- a player that came onto a chaser's tile
		for guid, p in pairs(players) do
			if alive[guid] and p.x == c.x and p.y == c.y then
				out(guid)
			end
		end
	end

	local function left()
		local n, last = 0, nil
		for guid in pairs(alive) do
			n, last = n + 1, guid
		end
		return n, last
	end
	local function ended()
		local n, last = left()
		if n == 0 or (n == 1 and not s.solo and s.outs > 0) then -- the others only left: it goes on alone
			if last then
				add({do_ = "win", guid = last})
			end
			s.over = true
			add({do_ = "over"})
			return true
		end
		return false
	end
	if ended() then
		return ev
	end

	if now >= s.roundEnd then
		if s.round > 0 then
			add({do_ = "scored"})
		end
		s.round = s.round + 1
		s.now = A.round(g, s.round)
		s.roundEnd = now + s.now.ms
		add({do_ = "round", round = s.round})
		if g.game == "safetiles" then
			s.seq = s.seq + 1
			local tiles, set = A.safeTiles(ar, s.now.safe, s.now.warnMs, alive, rng), {}
			for _, t in ipairs(tiles) do
				set[key(t.x, t.y)] = true
			end
			s.burns[#s.burns + 1] = {id = s.seq, tiles = tiles, set = set, at = now + s.now.warnMs, safe = true}
			add({do_ = "mark", id = s.seq, tiles = tiles, ms = s.now.warnMs, safe = true})
		end
	end

	if s.round == 0 then
		return ev
	end
	if g.game == "firerain" and now >= (s.nextBurn or 0) then
		s.nextBurn = now + s.now.everyMs
		s.seq = s.seq + 1
		local busy, set = {}, {}
		for _, b in ipairs(s.burns) do
			for k in pairs(b.set) do
				busy[k] = true
			end
		end
		local tiles = A.burnTiles(ar, g, s.now.share, alive, busy, rng)
		for _, t in ipairs(tiles) do
			set[key(t.x, t.y)] = true
		end
		s.burns[#s.burns + 1] = {id = s.seq, tiles = tiles, set = set, at = now + s.now.warnMs, safe = false}
		add({do_ = "mark", id = s.seq, tiles = tiles, ms = s.now.warnMs, safe = false})
	elseif g.game == "survival" then
		local taken = {}
		for _, c in ipairs(s.chasers) do
			taken[key(c.x, c.y)] = true
		end
		if now >= (s.nextMove or 0) then
			s.nextMove = now + s.now.periodMs
			for _, c in ipairs(s.chasers) do
				if now >= c.wakeAt then
					local x, y = A.chase(ar, g, c, alive, taken, rng)
					if x then
						taken[key(c.x, c.y)] = nil
						c.x, c.y = x, y
						taken[key(x, y)] = true
						add({do_ = "move", id = c.id, x = x, y = y})
						for guid, p in pairs(players) do
							if alive[guid] and p.x == x and p.y == y then
								out(guid)
							end
						end
					end
				end
			end
			if ended() then
				return ev
			end
		end
		while #s.chasers < s.now.count do
			local t = A.spawnTile(ar, alive, taken, rng)
			if not t then
				break
			end
			s.seq = s.seq + 1
			s.chasers[#s.chasers + 1] = {id = s.seq, x = t.x, y = t.y, wakeAt = now + g.bornMs}
			taken[key(t.x, t.y)] = true
			add({do_ = "spawn", id = s.seq, x = t.x, y = t.y})
		end
	end
	return ev
end

-- ===================================================================== speed
-- what to add to a walk speed so everybody walks at `want`
function A.speedDelta(now, want)
	return floor(want) - floor(tonumber(now) or 0)
end

return A
