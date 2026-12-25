-- map_mechs_core.lua: the rules of the mechanisms of a sent map (O1147). Pure: no engine call. Config: map_mechs_config.lua; engine glue:
-- map_mechs.lua; tests: tests/map_mechs_test.lua. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- The data (data/lib/chaos_map_mechs.lua, written by tools/install_world.py from the world's manifest):
--   {id = world, maps = {{id, slot, level, mechs = {mechanism ...}}}}   a mechanism has n (its number in the map), k (its kind) and
--   lever    at, id (the item that is used; chest, door and passage have it too)
--   wall     tiles = {{x, y, z, item id} ...}, levers = {n ...}, ordered, secs      the levers open it for `secs` seconds
--   chest    at, i (0-11), u (its mark), level, gold, items = {{id, count} ...}      once per character
--   door     at, inside, outside, need = {item = {id, count}, take} | {chest = n} | {level = n}
--   passage  at, to                                                                  using the thing at `at` leads to `to`
--   trap     tiles, pct, element, secs
--   ambush   tiles, m = {{name, count} ...}, r, secs

ChaosMapMechsCore = ChaosMapMechsCore or {}
local K = ChaosMapMechsCore

function K.key(p)
	return (p.x or p[1]) .. "," .. (p.y or p[2]) .. "," .. (p.z or p[3])
end

-- {use = {[key] = m}, step = {[key] = m}, walls = {m ...}, byLever = {[map id][n] = {wall ...}}}; nil when the data is of another world
function K.index(data, mapName)
	if type(data) ~= "table" or type(data.maps) ~= "table" or data.id ~= mapName then
		return nil
	end
	local idx = {use = {}, step = {}, walls = {}, count = 0}
	for _, map in ipairs(data.maps) do
		local byN = {}
		for _, m in ipairs(map.mechs or {}) do
			m.map = map
			byN[m.n] = m
			idx.count = idx.count + 1
			if m.k == "trap" or m.k == "ambush" then
				for _, t in ipairs(m.tiles) do
					idx.step[K.key(t)] = m
				end
			elseif m.k == "wall" then
				idx.walls[#idx.walls + 1] = m
			else
				idx.use[K.key(m.at)] = m
			end
		end
		for _, m in ipairs(map.mechs or {}) do
			for _, n in ipairs(m.levers or {}) do
				local lever = byN[n]
				if lever then
					lever.walls = lever.walls or {}
					lever.walls[#lever.walls + 1] = m
				end
			end
			if m.need and m.need.chest then
				m.need.of = byN[m.need.chest]
			end
		end
	end
	return idx
end

-- a lever of `wall` pulled. state = {down = {n ...}, open}; -> "open", "wait", "wrong" (the order: every lever is up again) or "already"
function K.pull(state, wall, n)
	if state.open then
		return "already"
	end
	state.down = state.down or {}
	for _, d in ipairs(state.down) do
		if d == n then
			return "wait"
		end
	end
	if wall.ordered and wall.levers[#state.down + 1] ~= n then
		state.down = {}
		return "wrong"
	end
	state.down[#state.down + 1] = n
	if #state.down < #wall.levers then
		return "wait"
	end
	state.open, state.down = true, {}
	return "open"
end

function K.storage(cfg, chest)
	local s = cfg.storage
	local slot, i = tonumber(chest.map.slot) or -1, tonumber(chest.i) or -1
	if slot < 0 or slot >= s.maps or i < 0 or i >= s.perMap then
		return nil
	end
	return s.base + slot * s.perMap + i
end

-- the chest was opened by a character whose storage holds `value`: the mark tells this chest from one that had its place before
function K.taken(chest, value)
	return value == chest.u
end

-- which side of a door the player stands on: "inside" or "outside", nil when neither side is next to them
function K.side(door, pos)
	local function far(t)
		if t[3] ~= pos.z then
			return 99
		end
		return math.max(math.abs(t[1] - pos.x), math.abs(t[2] - pos.y)) + (math.abs(t[1] - pos.x) + math.abs(t[2] - pos.y)) / 10
	end
	local a, b = far(door.inside), far(door.outside)
	if math.min(a, b) >= 2 or a == b then
		return nil
	end
	return a < b and "inside" or "outside"
end

-- may the character go in? have = {level, count(item id), value(storage key)} -> true, or false and the message key with its arguments
function K.mayEnter(cfg, door, have)
	local need = door.need or {}
	if need.level and have.level < need.level then
		return false, "needLevel", need.level
	end
	if need.item and have.count(need.item[1]) < need.item[2] then
		return false, "needItem", need.item[2], need.item[1]
	end
	if need.chest then
		local key = need.of and K.storage(cfg, need.of)
		if not key or not K.taken(need.of, have.value(key)) then
			return false, "needChest"
		end
	end
	return true
end

-- the damage of a trap: a share of the full health, at most `most` of what is left. A trap hurts and never kills
function K.trapDamage(trap, health, maxHealth, most)
	return math.floor(math.max(0, math.min(maxHealth * trap.pct / 100, health * most)))
end

-- ready once every `secs` for a key (a character on a trap, or the whole ambush)
function K.ready(at, key, now, secs)
	if at[key] and now < at[key] then
		return false
	end
	at[key] = now + secs
	return true
end

-- the offsets round a tile, nearest first
function K.ring(r)
	local out = {}
	for dx = -r, r do
		for dy = -r, r do
			if dx ~= 0 or dy ~= 0 then
				out[#out + 1] = {dx, dy}
			end
		end
	end
	table.sort(out, function(a, b)
		local da, db = math.max(math.abs(a[1]), math.abs(a[2])), math.max(math.abs(b[1]), math.abs(b[2]))
		if da ~= db then
			return da < db
		end
		if a[1] ~= b[1] then
			return a[1] < b[1]
		end
		return a[2] < b[2]
	end)
	return out
end

return K
