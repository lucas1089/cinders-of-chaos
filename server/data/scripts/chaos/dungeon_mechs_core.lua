-- dungeon_mechs_core.lua: the rules of the mechanisms on the way to a generated dungeon's boss (O1173). Pure: no engine call. Config:
-- dungeon_mechs_config.lua; engine glue: dungeon_mechs.lua; tests: tests/dungeon_mechs_test.lua. Lua 5.1 / LuaJIT and Lua 5.3.

ChaosDungeonMechsCore = ChaosDungeonMechsCore or {}
local K = ChaosDungeonMechsCore

local function key(x, y)
	return y * 65536 + x
end

function K.key(p)
	return p.x .. "," .. p.y .. "," .. p.z
end

local function within(q, p, by)
	by = by or 0
	return p.z == q.z and p.x >= q.x1 - by and p.x <= q.x2 + by and p.y >= q.y1 - by and p.y <= q.y2 + by
end
K.within = within

-- the tiles of every floor of the model that a thing may take: walkable, bare, and every neighbour walkable and bare too, so what stands
-- there never closes a way
function K.bare(model)
	local free = {}
	for _, t in ipairs(model.tiles) do
		local walk = model.walk[t.z]
		if walk and walk[key(t.x, t.y)] and #(t.items or {}) == 0 then
			free[t.z] = free[t.z] or {}
			free[t.z][key(t.x, t.y)] = true
		end
	end
	return free
end

function K.open(free, p)
	local f = free[p.z]
	if not f then
		return false
	end
	for dy = -1, 1 do
		for dx = -1, 1 do
			if not f[key(p.x + dx, p.y + dy)] then
				return false
			end
		end
	end
	return true
end

-- one place a room, near its middle; never the arrival's room or the boss's
function K.places(model)
	local free, out = K.bare(model), {}
	for _, q in ipairs(model.rooms or {}) do
		local boss = model.bossRoom
		if not within(q, model.arrival, 1) and not (boss and boss.z == q.z and q.x1 <= boss.x2 and q.x2 >= boss.x1 and q.y1 <= boss.y2
			and q.y2 >= boss.y1) then
			local cx, cy, best, bestD = (q.x1 + q.x2) / 2, (q.y1 + q.y2) / 2, nil, nil
			for y = q.y1, q.y2 do
				for x = q.x1, q.x2 do
					local p = {x = x, y = y, z = q.z}
					local d = (x - cx) ^ 2 + (y - cy) ^ 2
					if (not bestD or d < bestD) and K.open(free, p) then
						best, bestD = p, d
					end
				end
			end
			if best then
				best.room = q
				out[#out + 1] = best
			end
		end
	end
	return out
end

-- n of the places in a new draw for each run, `gap` apart where that many are; nil when the map has fewer than n
function K.pick(places, n, gap, rand)
	if #places < n then
		return nil
	end
	local list = {}
	for i, p in ipairs(places) do
		list[i] = p
	end
	for i = #list, 2, -1 do
		local j = rand(1, i)
		list[i], list[j] = list[j], list[i]
	end
	local g = gap
	while true do
		local got = {}
		for _, p in ipairs(list) do
			local clear = true
			for _, o in ipairs(got) do
				if o.z == p.z and math.max(math.abs(o.x - p.x), math.abs(o.y - p.y)) < g then
					clear = false
				end
			end
			if clear then
				got[#got + 1] = p
				if #got == n then
					return got
				end
			end
		end
		g = g - 2
	end
end

-- how many rooms a mechanism takes: one a piece, the flame's source besides, and one room for all the skulls
function K.rooms(spec)
	return spec.kind == "echo" and 1 or spec.need + (spec.kind == "carry" and 1 or 0)
end

-- the skulls stand on the four corners of a place's bare 3 x 3: its middle and the four ways out stay free
function K.corners(p)
	local out = {}
	for i, d in ipairs({{-1, -1}, {1, -1}, {1, 1}, {-1, 1}}) do
		out[i] = {x = p.x + d[1], y = p.y + d[2], z = p.z, room = p.room}
	end
	return out
end

-- a tune of n notes over `skulls` skulls, never the same one twice in a row
function K.tune(n, skulls, rand)
	local out = {}
	for i = 1, n do
		local note = rand(1, i == 1 and skulls or skulls - 1)
		out[i] = i > 1 and note >= out[i - 1] and note + 1 or note
	end
	return out
end

function K.shuffled(n, rand)
	local out = {}
	for i = 1, n do
		out[i] = i
	end
	for i = n, 2, -1 do
		local j = rand(1, i)
		out[i], out[j] = out[j], out[i]
	end
	return out
end

-- lever i pulled while `done` of `order` are down: "next", "already" or "wrong"
function K.pull(order, done, i)
	if order[done + 1] == i then
		return "next"
	end
	for k = 1, done do
		if order[k] == i then
			return "already"
		end
	end
	return "wrong"
end

-- a second at a seal. at = seconds held so far; -> the new time, whether it breaks, and the waves that come now
function K.hold(spec, at, someone)
	local now = someone and math.min(spec.hold, at + 1) or math.max(0, at - spec.slip)
	local waves = {}
	for i, w in ipairs(spec.waves or {}) do
		if someone and now >= w.at * spec.hold then
			waves[#waves + 1] = i -- the caller keeps which one came already
		end
	end
	return now, now >= spec.hold, waves
end

-- the tiles that burn this round: every third diagonal, so a step aside is always enough
function K.burns(room, round)
	local out = {}
	for y = room.y1, room.y2 do
		for x = room.x1, room.x2 do
			if (x + y + round) % 3 == 0 then
				out[#out + 1] = {x = x, y = y, z = room.z}
			end
		end
	end
	return out
end

-- damage of a share of the full health, never more than `most` of what is left
function K.hurt(share, health, max, most)
	return math.max(0, math.min(math.floor(max * share), math.floor(health * most)))
end

-- a real step only: more pieces done than ever in this run (a wrong lever and the same one again is none). -> true when it was one
function K.advance(s, now)
	if s.done > (s.top or 0) then
		s.top, s.stepAt = s.done, now
		return true
	end
	return false
end

-- the same for a seal: held longer than ever (stepping in and out of it is none), and for a basin: more deaths than ever
function K.heldMore(s, spot, now)
	if spot.at > (spot.top or 0) then
		spot.top, s.stepAt = spot.at, now
		return true
	end
	return false
end

-- does the gate still hold? s = {need, done, optional, stepAt, standing}; killAt = when the kills were enough (before that, when their
-- percent last moved); all in ms. Somebody standing at a seal (standing) has the time of one whole hold more, once: a hold that goes on is
-- never cut, and stepping in and out gains nothing
function K.holds(cfg, s, now, killAt)
	if s.optional or s.done >= s.need then
		return false
	end
	local wait = cfg.yieldSeconds + (s.standing and s.spec and s.spec.hold and s.spec.hold + 2 or 0)
	return now - math.max(s.stepAt or 0, killAt or 0) < wait * 1000
end

-- the piece a person at `pos` goes for next (the testers' guide): {x, y, z, act = "use" | "stand" | "fight", id = the thing} or nil.
-- s = the run's state; o = {pos, flame = carries it, at(spot) = where its monster stands or nil, guarded(spot), guest(spot) = the nearest monster beside it}
function K.nextPiece(s, o)
	local kind = s.spec.kind
	if s.done >= s.need or s.asked then
		return nil
	end
	if kind == "levers" then
		local spot = s.spots[s.order[s.done + 1]]
		return {x = spot.x, y = spot.y, z = spot.z, act = "use", id = spot.id}
	elseif kind == "echo" then
		local spot = s.spots[s.tune[s.note + 1]]
		return {x = spot.x, y = spot.y, z = spot.z, act = "use", id = spot.id}
	elseif kind == "carry" and not o.flame then
		return {x = s.source.x, y = s.source.y, z = s.source.z, act = "use", id = s.source.id}
	end
	local best, bestD
	for _, spot in ipairs(s.spots) do
		if not spot.over then
			local at, act = spot, "use"
			if kind == "bearers" or kind == "totems" then
				at, act = o.at(spot), "fight"
			elseif kind == "seals" then
				act = "stand"
			elseif kind == "altars" and o.guarded(spot) then
				act = "fight"
			elseif kind == "feast" and o.guarded(spot) then
				at, act = o.guest(spot) or spot, "fight" -- to the guest itself: it may stand at the far side of the basin
			end
			if at then
				local d = math.max(math.abs(at.x - o.pos.x), math.abs(at.y - o.pos.y)) + (at.z ~= o.pos.z and 1000 or 0)
				-- a seal begun is finished before the next one: it slips back
				if kind == "seals" or kind == "feast" then
					d = d - (spot.at or 0) * 10 -- a basin begun is filled first too
				end
				if not bestD or d < bestD then
					best, bestD = {x = at.x, y = at.y, z = at.z, act = act, id = act == "use" and spot.id or nil,
						reach = act == "stand" and s.spec.radius or nil}, d
				end
			end
		end
	end
	if best then
		best.optional = s.optional
	end
	return best
end

-- the boss's health factor after `done` altars
function K.bossFactor(spec, done)
	return spec.kind == "altars" and 1 - math.min(spec.need, done) * spec.boss / 100 or 1
end

return K
