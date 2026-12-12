-- Run from the server/ folder: luajit tests/world_places_test.lua (and lua5.3; CI runs both)
-- World places (O969, data/lib/chaos_place.lua; server/README.md "World places (phase 3)"): the resolver with no world,
-- with a world of another map, with a world that names some places; every moved config the same table with no world as
-- with a plain identity resolver (the old map stays as it was), and on a world each place's entry takes the world's
-- value and nothing else changes; the old-map guards of npc_booths_core.lua and poi.lua.
local checks, failures = 0, 0
local function check(c, m)
	checks = checks + 1
	if not c then
		failures = failures + 1
		print("FAIL " .. m)
	end
end
local function eq(a, b, m)
	check(a == b, m .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- the first path where two values differ, or nil (functions compare by kind)
local function diff(a, b, path, seen)
	path, seen = path or "", seen or {}
	if type(a) ~= type(b) then
		return path
	end
	if type(a) == "function" then
		return nil
	end
	if type(a) ~= "table" then
		return a ~= b and path or nil
	end
	if seen[a] then
		return nil
	end
	seen[a] = true
	for k, v in pairs(a) do
		local r = diff(v, b[k], path .. "." .. tostring(k), seen)
		if r then
			return r
		end
	end
	for k in pairs(b) do
		if a[k] == nil then
			return path .. "." .. tostring(k)
		end
	end
	return nil
end

ChaosPlace = nil
local P = dofile("data/lib/chaos_place.lua")
eq(ChaosPlace, P, "the module is the global ChaosPlace")
eq(dofile("data/lib/chaos_place.lua"), P, "a second load keeps the module")
local W = {schema = P.SCHEMA, world = "cinders_world", places = {
	["temple.main"] = {x = 1100, y = 1200, z = 7},
	["boss.rat"] = {pos = {x = 1300, y = 1310, z = 8}},
	["gather.ore"] = {x = 1400, y = 1410, z = 9},
	["flag.number"] = 5}, poi = {version = "v1", marks = {{x = 1100, y = 1200, z = 7, kind = "temple"}}}}

-- ---------------------------------------------------------------- no world: the old value itself
P.setData(nil, "cinders")
check(P.oldMap() and not P.installed(), "no places file: the old map")
local old = {x = 32365, y = 32245, z = 7}
check(rawequal(P.place("temple.main", old), old), "no world: the very same table")
local triple = {32000, 32001, 7}
check(rawequal(P.place("gather.ore", triple), triple), "no world: a triple unchanged")
eq(P.get("temple.main"), nil, "no world: get is nil")
eq(#P.missing(), 0, "no world: nothing missing")
eq(P.asked()[1], "gather.ore", "the asked names are kept")
eq(P.poi(), nil, "no world: no map marks")

-- ---------------------------------------------------------------- a places file of another map is inert
check(not P.setData(W, "cinders"), "a world for another map is not installed")
check(rawequal(P.place("temple.main", old), old), "another map's world: the old value")
check(not P.setData({schema = "other/1", world = "cinders", places = {}}, "cinders"), "a wrong schema is inert")
check(not P.setData({schema = P.SCHEMA, world = "", places = {}}, ""), "an empty world name is inert")

-- ---------------------------------------------------------------- the running world
check(P.setData(W, "cinders_world"), "the world of the running map is installed")
check(P.installed() and not P.oldMap(), "installed")
local t = P.place("temple.main", old)
check(not rawequal(t, old), "a new table")
check(t.x == 1100 and t.y == 1200 and t.z == 7, "the world's temple")
check(old.x == 32365 and old.y == 32245, "the old table untouched")
local e = {key = "rat", name = "Rat", pos = {x = 32010, y = 32020, z = 7}}
local b = P.place("boss.rat", e)
check(b.key == "rat" and b.name == "Rat" and b.pos.x == 1300 and b.pos.z == 8, "an entry keeps its fields, the world's pos")
check(e.pos.x == 32010, "the old entry untouched")
check(not rawequal(b.pos, W.places["boss.rat"].pos), "the world's value is copied, not shared")
local g = P.place("gather.ore", triple)
check(g[1] == 1400 and g[2] == 1410 and g[3] == 9 and g.x == nil, "a triple stays a triple")
eq(P.place("flag.number", 3), 5, "a plain value is the world's")
local keep = {x = 32100, y = 32200, z = 7}
check(rawequal(P.place("nowhere.here", keep), keep), "a name the world lacks: the old value")
eq(P.missing()[1], "nowhere.here", "the missing name is recorded")
check(P.has("temple.main") and not P.has("nowhere.here"), "has")
eq(P.poi().version, "v1", "the world's map marks")

-- ---------------------------------------------------------------- the moved configs
local CONFIGS = {"bossspawns", "invasion", "guild", "professions", "rumours", "waystone_tiers", "descent", "raid", "goals",
	"xmas_event", "wandering_paths", "areagen", "tales"}
local function load(name)
	return dofile("data/scripts/chaos/" .. name .. "_config.lua")
end
-- the place names a config file writes itself (a config may load another one, goals reads tales)
local function ownNames(name)
	local f = assert(io.open("data/scripts/chaos/" .. name .. "_config.lua", "r"))
	local text = f:read("*a")
	f:close()
	local out = {}
	for line in text:gmatch("[^\n]+") do
		local code = line:gsub("%-%-.*$", "")
		for n in code:gmatch('place%(%s*"([^"]+)"') do
			out[n] = true
		end
	end
	return out
end
for _, name in ipairs(CONFIGS) do
	-- the baseline: a resolver that returns its argument (what the file was before the move)
	ChaosPlace = {place = function(_, p) return p end}
	local base = load(name)
	ChaosPlace = P
	P.setData(nil, "cinders")
	local none = load(name)
	eq(diff(base, none), nil, name .. ": no world, the same table as before the move")
	local asked = P.asked()
	check(#asked > 0, name .. ": names places")
	-- a world that names every place of the file with a marker value
	local places = {}
	for _, n in ipairs(asked) do
		places[n] = {placeMark = n}
	end
	P.setData({schema = P.SCHEMA, world = "w", places = places}, "w")
	local on = load(name)
	local found = {}
	local function strip(v, seen)
		if type(v) ~= "table" or seen[v] then
			return v
		end
		seen[v] = true
		if v.placeMark then
			found[v.placeMark] = true
			v.placeMark = nil
		end
		for _, x in pairs(v) do
			strip(x, seen)
		end
		return v
	end
	strip(on, {})
	local own = ownNames(name)
	for _, a in ipairs(asked) do
		if own[a] then
			check(found[a], name .. ": the world's value reaches " .. a)
		end
	end
	check(next(own) ~= nil, name .. ": writes place names of its own")
	eq(diff(base, on), nil, name .. ": on a world only the named places change")
	eq(#P.missing(), 0, name .. ": nothing missing")
end

-- a real shape: a boss spawn and a waystone arrival on a world
ChaosPlace = {place = function(_, p) return p end}
local bossBase = load("bossspawns")
ChaosPlace = P
local firstBoss
for k, v in pairs(bossBase) do
	if type(v) == "table" and type(v[1]) == "table" and v[1].key and v[1].pos then
		firstBoss = {list = k, key = v[1].key}
		break
	end
end
check(firstBoss ~= nil, "bossspawns: a list of spawn entries")
if firstBoss then
	P.setData({schema = P.SCHEMA, world = "w", places = {["boss." .. firstBoss.key] = {pos = {x = 1500, y = 1501, z = 7}}}}, "w")
	local on = load("bossspawns")
	local got = on[firstBoss.list][1]
	check(got.key == firstBoss.key and got.pos.x == 1500 and got.pos.y == 1501, "bossspawns: the boss stands at the world's spot")
end

-- ---------------------------------------------------------------- the old-map guards
P.setData(nil, "cinders")
dofile("data/scripts/chaos/npc_booths_core.lua")
local booths = ChaosNpcBoothsCore and ChaosNpcBoothsCore.booths(ChaosNpcBoothsCore.cfg())
check(type(booths) == "table" and next(booths) ~= nil, "the old map: the hub booths hold")
P.setData(W, "cinders_world")
booths = ChaosNpcBoothsCore and ChaosNpcBoothsCore.booths(ChaosNpcBoothsCore.cfg())
check(type(booths) == "table" and next(booths) == nil, "a world: no hub booths of the old map")

-- ---------------------------------------------------------------- O987: a roulette's strip (ChaosPlace.positions)
local strip0 = {{x = 32539, y = 32198, z = 7}, {x = 32540, y = 32198, z = 7}}
P.setData(nil, "cinders")
check(rawequal(P.positions("roulette.18562", "strip", strip0), strip0), "no world: the base strip itself")
local W2 = {schema = P.SCHEMA, world = "cinders_world", places = {["roulette.18562"] = {lever = {x = 1, y = 2, z = 7},
	strip = {{x = 5, y = 6, z = 7}, {x = 6, y = 6, z = 7}, {x = 6, y = 7, z = 7}}}}}
P.setData(W2, "cinders_world")
local st = P.positions("roulette.18562", "strip", strip0)
check(#st == 3 and st[1].x == 5 and st[3].y == 7 and st[3].z == 7, "a world: its strip, in order")
check(rawequal(P.positions("roulette.18563", "strip", strip0), strip0), "a world without the roulette: the base strip")
check(P.missing()[1] == "roulette.18563", "the roulette the world lacks is named")

P.setData(nil, "cinders")
print(string.format("world_places_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
