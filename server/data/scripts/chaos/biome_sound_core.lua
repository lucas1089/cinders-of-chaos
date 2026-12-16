-- Sky and shore found from the map itself (O891 follow-up, owner 2026-12-06 "faça o recomendado"; server/README.md
-- "Monster sounds and biome ambience (O891)"). The pure part: weather.lua is the engine side (it reads the tiles round a
-- player), weather_config.lua `soundscape.detect` the numbers; tests/biome_sound_test.lua on synthetic tile grids.
-- No hand-listed coordinates: a place is sky because its ground is sky art, a shore because water lies near.
--   sky    the grounds and borders of the sky art (ruined heaven sky_*, library realms heaven_*, sky island kit kit_*: the
--          generated id files of data/lib, read by family prefix). Sky when at least `sky.enter` of the 3 x 3 tiles round
--          the player have a sky ground; once sky, it stays while at least `sky.leave` have one.
--   hell   the same for the hell art (library realms hell_*, O1036): `hell.enter` / `hell.leave` of the 3 x 3; it wins over sky
--   shore  a land tile with water within `shore.enter` tiles (the water grounds of client game_visualfx L.LIQUID, in
--          server ids, and the sand beach shore pieces); once shore, it stays while water is within `shore.leave` tiles.
--          Only on the floors minZ..maxZ (the surface): a lake in a cave keeps the cave's sound.
-- Hysteresis twice over: the wider leave numbers above, and a new kind must be seen `confirmTicks` checks in a row
-- before it replaces the old one (a forced check, the login or the client's hello, takes it at once).
-- tileIds(x, y, z) -> a list of server item ids on the tile (the ground first) or nil when there is no tile.
-- Lua 5.1 / LuaJIT and Lua 5.3.
ChaosBiomeSound = ChaosBiomeSound or {}
local B = ChaosBiomeSound

local function addRange(set, r)
	if type(r) == "number" then
		set[r] = true
	elseif type(r) == "table" and tonumber(r[1]) then
		local lo, hi = tonumber(r[1]), tonumber(r[2] or r[1])
		for id = lo, hi do
			set[id] = true
		end
	end
end

local function startsWithAny(s, prefixes)
	if type(s) ~= "string" then
		return false
	end
	for _, p in ipairs(prefixes or {}) do
		if s:sub(1, #p) == p then
			return true
		end
	end
	return false
end

-- The id sets of a detect config. libs = list of the loaded id modules ({items = {key = {id, group, family}}}); a
-- missing module is skipped. -> {sky = set, hell = set, water = set}
local function artSet(s, libs)
	local set, groups = {}, {}
	if type(s) ~= "table" then
		return set
	end
	for _, g in ipairs(s.groups or {"ground", "border"}) do
		groups[g] = true
	end
	for _, lib in ipairs(libs or {}) do
		for _, it in pairs(type(lib) == "table" and type(lib.items) == "table" and lib.items or {}) do
			if type(it) == "table" and tonumber(it.id) and groups[it.group] and startsWithAny(it.family, s.families) then
				set[tonumber(it.id)] = true
			end
		end
	end
	for _, r in ipairs(s.ids or {}) do
		addRange(set, r)
	end
	return set
end

function B.idSets(detect, libs)
	local water = {}
	detect = type(detect) == "table" and detect or {}
	local sky, hell = artSet(detect.sky, libs), artSet(detect.hell, libs)
	local sh = type(detect.shore) == "table" and detect.shore or {}
	for _, r in ipairs(sh.water or {}) do
		addRange(water, r)
	end
	for _, r in ipairs(sh.pieces or {}) do
		addRange(water, r)
	end
	return {sky = sky, hell = hell, water = water}
end

local function count(t)
	local n = 0
	for _ in pairs(t or {}) do
		n = n + 1
	end
	return n
end

function B.sizes(sets)
	return count(sets and sets.sky), count(sets and sets.water), count(sets and sets.hell)
end

-- the problems of a detect config (empty list = fine)
function B.validate(detect)
	local out = {}
	if type(detect) ~= "table" then
		return {"detect is not a table"}
	end
	local s, sh = detect.sky or {}, detect.shore or {}
	local function num(v, lo, hi)
		v = tonumber(v)
		return v and v == math.floor(v) and v >= lo and v <= hi
	end
	if not num(s.enter, 1, 9) or not num(s.leave, 1, 9) or s.leave > s.enter then
		out[#out + 1] = "sky: enter and leave are 1-9 tiles of the 3 x 3, leave <= enter"
	end
	if type(s.families) ~= "table" or #s.families == 0 then
		out[#out + 1] = "sky: families (prefixes) missing"
	end
	local h = detect.hell
	if h ~= nil and (type(h) ~= "table" or not num(h.enter, 1, 9) or not num(h.leave, 1, 9) or h.leave > h.enter or
		type(h.families) ~= "table" or #h.families == 0) then
		out[#out + 1] = "hell: enter and leave 1-9 tiles of the 3 x 3, leave <= enter, families"
	end
	if not num(sh.enter, 1, 8) or not num(sh.leave, 1, 8) or sh.leave < sh.enter then
		out[#out + 1] = "shore: enter and leave are 1-8 tiles, leave >= enter"
	end
	if not num(sh.minZ or 0, 0, 15) or not num(sh.maxZ or 15, 0, 15) then
		out[#out + 1] = "shore: minZ / maxZ 0-15"
	end
	if not num(detect.confirmTicks or 1, 1, 20) then
		out[#out + 1] = "confirmTicks 1-20"
	end
	return out
end

local function groundOf(tileIds, x, y, z)
	local ids = tileIds(x, y, z)
	return type(ids) == "table" and ids or nil
end

-- how many tiles of the 3 x 3 round pos have a ground of the set (default the sky; the first id of the tile)
function B.skyCount(sets, pos, tileIds, set)
	set = set or sets.sky
	local n = 0
	for dy = -1, 1 do
		for dx = -1, 1 do
			local ids = groundOf(tileIds, pos.x + dx, pos.y + dy, pos.z)
			if ids and ids[1] and set[ids[1]] then
				n = n + 1
			end
		end
	end
	return n
end

local function isWater(sets, ids)
	if not ids then
		return false
	end
	for _, id in ipairs(ids) do
		if sets.water[id] then
			return true
		end
	end
	return false
end

-- the nearest water within r tiles (Chebyshev rings, nearest first), or nil
function B.waterWithin(sets, pos, tileIds, r)
	for d = 1, r do
		for dy = -d, d do
			local step = (dy == -d or dy == d) and 1 or 2 * d
			for dx = -d, d, step do
				if isWater(sets, groundOf(tileIds, pos.x + dx, pos.y + dy, pos.z)) then
					return d
				end
			end
		end
	end
	return nil
end

-- what the tiles say now: "hell", "sky", "shore" or nil. prev = the kind the player has now (its leave numbers apply)
function B.detect(sets, detect, pos, tileIds, prev)
	if type(sets) ~= "table" or type(detect) ~= "table" or type(pos) ~= "table" or not pos.z or type(tileIds) ~= "function" then
		return nil
	end
	local h = detect.hell or {}
	if sets.hell and next(sets.hell) then
		local need = prev == "hell" and (h.leave or 1) or (h.enter or 3)
		if B.skyCount(sets, pos, tileIds, sets.hell) >= need then
			return "hell"
		end
	end
	local s = detect.sky or {}
	if next(sets.sky) then
		local need = prev == "sky" and (s.leave or 1) or (s.enter or 3)
		if B.skyCount(sets, pos, tileIds) >= need then
			return "sky"
		end
	end
	local sh = detect.shore or {}
	if next(sets.water) and pos.z >= (sh.minZ or 0) and pos.z <= (sh.maxZ or 15) then
		local here = groundOf(tileIds, pos.x, pos.y, pos.z)
		if here and not isWater(sets, here) then
			local r = prev == "shore" and (sh.leave or 5) or (sh.enter or 3)
			if B.waterWithin(sets, pos, tileIds, r) then
				return "shore"
			end
		end
	end
	return nil
end

-- the steady kind: mem = {kind, cand, n} of one player (made here when nil). A new reading must hold `confirm` checks in
-- a row; force takes it at once. -> the kind (or nil), mem
function B.settle(mem, reading, confirm, force)
	mem = mem or {}
	confirm = math.max(1, tonumber(confirm) or 1)
	if force or mem.seen == nil then
		mem.kind, mem.cand, mem.n, mem.seen = reading, nil, 0, true
		return mem.kind, mem
	end
	if reading == mem.kind then
		mem.cand, mem.n = nil, 0
		return mem.kind, mem
	end
	if reading == mem.cand then
		mem.n = mem.n + 1
	else
		mem.cand, mem.n = reading, 1
	end
	if mem.n >= confirm then
		mem.kind, mem.cand, mem.n = reading, nil, 0
	end
	return mem.kind, mem
end

-- one check of one player: the reading against its own kind, then the settle. mems = id -> mem
function B.step(mems, id, sets, detect, pos, tileIds, force)
	local mem = mems[id]
	local reading = B.detect(sets, detect, pos, tileIds, mem and mem.kind)
	local kind
	kind, mems[id] = B.settle(mem, reading, detect and detect.confirmTicks, force)
	return kind
end

function B.forget(mems, id)
	mems[id] = nil
end

return B
