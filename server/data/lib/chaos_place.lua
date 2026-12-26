-- World places (new map plan phase 3, O969; server/README.md "World places (phase 3)"): one resolver for every map
-- position a config holds. A config writes
--     temple = place("temple.main", {x = X, y = Y, z = Z})
-- and gets the position of the generated world when one is installed and names that place, else its own old value,
-- unchanged (the very same table: the old map stays byte for byte what it was).
--
-- The world's places come from data/lib/chaos_world_places.lua, written by server/tools/install_world.py from the
-- world's manifest and campaign data (server/tools/world_places.py). The file is inert unless its `world` is the map
-- config.lua mapName names (the campaign data's rule, campaign_core.lua K.forMap): a reverted world keeps its file and
-- the server is back on the old positions.
--
-- Loaded with  ChaosPlace = dofile("data/lib/chaos_place.lua")  (idempotent; the state survives a second load).
-- Chaos.place is this module's place (chaos_constants.lua). A config that may load before Chaos uses the prelude
--     local place = ChaosPlace and ChaosPlace.place
--     ...  (see any moved config: it falls back to function(_, p) return p end when the file cannot be read)
--
--   ChaosPlace.place(name, old)  the world's value merged into a shallow copy of old (a numeric triple {x, y, z} stays a
--                                triple), or old itself (no world, or the world lacks the name: the name is recorded)
--   ChaosPlace.get(name)         the world's raw value, or nil
--   ChaosPlace.positions(name, field, old)  O987: a list of positions a base script holds (a roulette's strip): the
--                                world place's `field` list ({x, y, z} tables) as Position objects when a world names
--                                it, else old itself (patch_roulette.py writes the call into the base roulettes)
--   ChaosPlace.has(name)         a world is installed and names the place
--   ChaosPlace.installed()       a generated world is the running map (its places file matches mapName)
--   ChaosPlace.oldMap()          not installed: the base map's positions hold
--   ChaosPlace.poi()             the world's map marks ({version, marks} as data/chaos_poi.lua), or nil
--   ChaosPlace.marks(file)       the marks of the running map: the world's, else those of data/chaos_poi.lua (or `file`), or nil
--   ChaosPlace.missing()         the names asked while a world is installed that it does not hold, sorted
--   ChaosPlace.asked()           every name asked since the load, sorted
--   ChaosPlace.setData(d, map)   tests: d the places table (nil: none), map the running map's name; reload() reads again
-- No engine call but configManager.getString(configKeys.MAP_NAME) when it exists (else config.lua's mapName line, else
-- no map: the old positions). Lua 5.1 / LuaJIT and Lua 5.3.

local M = rawget(_G, "ChaosPlace") or {}
ChaosPlace = M

M.SCHEMA = "chaos-world-places/1"
M.dataFiles = M.dataFiles or {"data/lib/chaos_world_places.lua", "server/data/lib/chaos_world_places.lua"}
M._asked = M._asked or {}
M._missing = M._missing or {}

local function readMapName()
	if type(configManager) == "table" and type(configKeys) == "table" and configKeys.MAP_NAME ~= nil then
		local ok, v = pcall(configManager.getString, configKeys.MAP_NAME)
		if ok and type(v) == "string" then
			return v
		end
	end
	if type(io) == "table" and io.open then
		local f = io.open("config.lua", "r")
		if f then
			local text = f:read("*a") or ""
			f:close()
			for line in text:gmatch("[^\n]+") do
				local v = line:match('^%s*mapName%s*=%s*"([^"]*)"')
				if v then
					return v
				end
			end
		end
	end
	return nil
end

local function readData()
	if not dofile then
		return nil
	end
	for _, f in ipairs(M.dataFiles) do
		local ok, d = pcall(dofile, f)
		if ok and type(d) == "table" then
			return d
		end
	end
	return nil
end

-- the places table when it is for the running map, else false
local function valid(d, map)
	return type(d) == "table" and d.schema == M.SCHEMA and type(d.world) == "string" and d.world ~= ""
		and d.world == map and type(d.places) == "table"
end

function M.reload()
	local d = readData()
	M._world = valid(d, readMapName()) and d or false
	return M._world
end

function M.setData(d, map)
	M._world = valid(d, map) and d or false
	M._asked, M._missing = {}, {}
	return M._world ~= false
end

local function world()
	if M._world == nil then
		M.reload()
	end
	return M._world
end

function M.installed()
	return world() ~= false
end

function M.oldMap()
	return world() == false
end

function M.get(name)
	local w = world()
	if not w then
		return nil
	end
	return w.places[name]
end

-- the world's map marks in the format of data/chaos_poi.lua ({version, marks}), or nil (poi.lua on a world)
function M.poi()
	local w = world()
	return w and type(w.poi) == "table" and w.poi or nil
end

-- the map marks ({{k, x, y, z, n}}) of the running map: the world's own, else those of data/chaos_poi.lua (`file`), or nil.
-- Every reader of the marks asks here (O1168): on a world that file still holds the base map's
function M.marks(file)
	if world() then
		local p = M.poi()
		return p and type(p.marks) == "table" and p.marks or {}
	end
	local ok, d = pcall(dofile, file or "data/chaos_poi.lua")
	return ok and type(d) == "table" and type(d.marks) == "table" and d.marks or nil
end

function M.has(name)
	return M.get(name) ~= nil
end

local function deep(v)
	if type(v) ~= "table" then
		return v
	end
	local out = {}
	for k, x in pairs(v) do
		out[k] = deep(x)
	end
	return out
end

function M.place(name, old)
	M._asked[name] = true
	local w = world()
	if not w then
		return old
	end
	local v = w.places[name]
	if v == nil then
		M._missing[name] = true
		return old
	end
	if type(v) ~= "table" then
		return v
	end
	if type(old) == "table" and type(old[1]) == "number" and v.x then
		return {v.x, v.y, v.z or old[3]}
	end
	local out = {}
	if type(old) == "table" then
		for k, x in pairs(old) do
			out[k] = x
		end
	end
	for k, x in pairs(v) do
		out[k] = deep(x)
	end
	return out
end

function M.positions(name, field, old)
	M._asked[name] = true
	local v = M.get(name)
	local list = type(v) == "table" and (field and v[field] or v) or nil
	if type(list) ~= "table" or #list == 0 then
		if world() then
			M._missing[name] = true
		end
		return old
	end
	local out = {}
	for i, p in ipairs(list) do
		local x, y, z = p.x or p[1], p.y or p[2], p.z or p[3]
		out[i] = Position and Position(x, y, z) or {x = x, y = y, z = z}
	end
	return out
end

local function sortedKeys(t)
	local out = {}
	for k in pairs(t) do
		out[#out + 1] = k
	end
	table.sort(out)
	return out
end

function M.missing()
	return sortedKeys(M._missing)
end

function M.asked()
	return sortedKeys(M._asked)
end

return M
