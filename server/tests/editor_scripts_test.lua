-- Run from the server/ folder: luajit tests/editor_scripts_test.lua (CI: LuaJIT, Lua 5.3 and Lua 5.1, the map editor's
-- Lua). The map editor's script pack (tools/editor_scripts/, O381; docs/MAP_GUIDE.md "Generator in the map editor"):
-- the entry scripts run against a stand-in of the editor's Lua runner (tools/editor_scripts/dme_mock.lua: relative
-- paths from the script's folder, the dme table, the run limits). generate_area.lua: tiles written for several biomes,
-- every id in the area's allowed set, inside the area's box, the same seed the same map, another seed another map,
-- the refusals (size over 100,000 tiles, unknown biome); the level band's monster pick. paint_plan.lua on a small
-- plan file: tiles and frame, one floor, the floor split over the tile limit, a missing plan.
-- O789: tools/editor_scripts/cinders_noise.lua (value noise and fractal field, the same numbers in the three
-- interpreters: held sums; range, lattice, smoothness, cave smoothing, reach) and noise_terrain.lua (each preset writes
-- only its band grounds, the same seed the same ground, smoothing cuts specks, custom bands, the refusals).
local checks, fails = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. tostring(what))
	end
end
local function eq(a, b, what)
	ok(a == b, (what or "check") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

local mock = dofile("tools/editor_scripts/dme_mock.lua")
local GEN = "tools/editor_scripts/generate_area.lua"
local PAINT = "tools/editor_scripts/paint_plan.lua"

local function gen(params, seed)
	params.spawnFile = false
	params.monsters = params.monsters or {{"Rat", 3}, {"Cave Rat", 2}}
	params.bossMonster = params.bossMonster or "Rat"
	return mock.run(GEN, {seed = seed or 7, params = params})
end

-- a text over the whole buffer (same buffer = same text)
local function signature(tiles)
	local keys = {}
	for k in pairs(tiles) do
		keys[#keys + 1] = k
	end
	table.sort(keys)
	local parts = {}
	for _, k in ipairs(keys) do
		local t = tiles[k]
		local s = {k, t.ground and t.ground.id or 0}
		for _, it in ipairs(t.items) do
			s[#s + 1] = it.id
		end
		parts[#parts + 1] = table.concat(s, " ")
	end
	return table.concat(parts, "\n")
end

-- ====================================================================== generate_area.lua
for _, case in ipairs({
	{biome = "cave", width = 48, height = 40, floors = 2},
	{biome = "crypt", width = 60, height = 50, floors = 1},
	{biome = "vault", width = 50, height = 44, floors = 1},
	{biome = "waste", width = 48, height = 40, floors = 1},
	{biome = "marsh", width = 48, height = 40, floors = 1},
	{biome = "lava", width = 48, height = 40, floors = 1},
	{biome = "forest", width = 40, height = 36, floors = 1},
	{biome = "ice", width = 40, height = 36, floors = 1, decoration = "dense", light = "dark"},
	{biome = "catacomb", width = 48, height = 40, floors = 2, boss = false},
}) do
	local tag = case.biome
	local res = gen(case)
	ok(res.ok, tag .. ": runs (" .. tostring(res.error) .. ")")
	if res.ok then
		local v = res.value
		ok(res.count > case.width * case.height * case.floors / 5, tag .. ": a real area (" .. res.count .. " tiles)")
		eq(res.count, v.tiles, tag .. ": every model tile written once")
		eq(#v.model.tiles, v.tiles, tag .. ": the model's tiles")
		local o = v.def.origin
		local bad, outside, noGround = 0, 0, 0
		for _, t in pairs(res.tiles) do
			if t.x < o.x or t.y < o.y or t.x >= o.x + case.width or t.y >= o.y + case.height or t.z < o.z
				or t.z > o.z + case.floors - 1 then
				outside = outside + 1
			end
			if not t.ground then
				noGround = noGround + 1
			elseif not v.allowed[t.ground.id] then
				bad = bad + 1
			end
			for _, it in ipairs(t.items) do
				if not v.allowed[it.id] then
					bad = bad + 1
				end
			end
		end
		eq(bad, 0, tag .. ": ids outside the area's allowed set")
		eq(outside, 0, tag .. ": tiles outside the area's box")
		eq(noGround, 0, tag .. ": tiles without ground")
		ok(#res.log >= 5 and res.log[1]:find(case.biome, 1, true) ~= nil, tag .. ": the log names the biome")
		-- the same seed: the same buffer; another seed: another one
		local again = gen(case)
		eq(signature(again.tiles), signature(res.tiles), tag .. ": the same seed gives the same tiles")
		local other = gen(case, 8)
		ok(other.ok and signature(other.tiles) ~= signature(res.tiles), tag .. ": another seed gives other tiles")
	end
end

-- the seed parameter wins over the editor window's seed
do
	local a = gen({biome = "cave", width = 40, height = 40, seed = 99}, 1)
	local b = gen({biome = "cave", width = 40, height = 40, seed = 99}, 2)
	ok(a.ok and b.ok and signature(a.tiles) == signature(b.tiles), "seed = 99 ignores the window's seed")
	eq(a.value and a.value.def.seed, 99, "the area's seed")
end

-- refusals: clear messages, nothing written
do
	local r = gen({biome = "cave", width = 400, height = 300, floors = 1})
	ok(not r.ok and r.error:find("100000", 1, true) ~= nil and r.count == 0, "400 x 300 is refused before writing: "
		.. tostring(r.error))
	r = gen({biome = "cave", width = 200, height = 200, floors = 3})
	ok(not r.ok and r.error:find("floors one by one", 1, true) ~= nil, "120,000 tiles over 3 floors is refused")
	r = gen({biome = "moon", width = 40, height = 40})
	ok(not r.ok and r.error:find("unknown biome moon", 1, true) ~= nil and r.error:find("crypt", 1, true) ~= nil,
		"an unknown biome names the biomes")
	r = gen({biome = "cave", width = 20, height = 40})
	ok(not r.ok and r.error:find("32-400", 1, true) ~= nil, "a too small area is refused")
end

-- the level band's monsters (monsters.lua rows {name, level, boss})
do
	local E = dofile("tools/editor_scripts/cinders_editor.lua")
	local rows = {{"Ash Rat", 120, false}, {"Bone Hound", 160, false}, {"Far Wyrm", 900, false}, {"Grave King", 210, true},
		{"Old King", 2000, true}, {"Cinder Bat", 150, false}}
	local mons, boss = E.pickMonsters(rows, 100, 200)
	eq(#mons, 3, "three monsters near 100-200")
	eq(mons[1][1], "Cinder Bat", "the nearest to the middle first")
	eq(mons[1][2], 3, "with the highest weight")
	eq(boss, "Grave King", "the boss of the band")
	local again = E.pickMonsters(rows, 100, 200)
	eq(again[2][1], mons[2][1], "the same pick again")
	local none = E.pickMonsters(rows, 5000, 5100)
	eq(#none, 0, "no monster far above every level")
	-- a run with a monster table instead of names
	local r = mock.run(GEN, {seed = 3, params = {biome = "cave", width = 40, height = 40, spawnFile = false,
		monsterTable = rows, level = {100, 200}}})
	ok(r.ok, "a run with the monster table: " .. tostring(r.error))
	local seen = {}
	for _, s in ipairs(r.value and r.value.model.spawns or {}) do
		seen[s.monster] = true
	end
	ok(seen["Cinder Bat"] or seen["Bone Hound"] or seen["Ash Rat"], "the spawns use the band's monsters")
	ok(not seen["Far Wyrm"], "no monster outside the band")
end

-- ====================================================================== paint_plan.lua
local base = os.tmpname()
local dir = base .. "_"
local function writeFile(path, text)
	local f = assert(io.open(path, "w"))
	f:write(text)
	f:close()
end
writeFile(dir .. "fixture.lua", [=[
return {
	id = "fixture", name = "Fixture Hollow", biome = "cave", level = {10, 20},
	origin = {x = 500, y = 600, z = 8}, floors = {8, 9},
	tiles = [[
500 600 8 101 1484
501 600 8 101
502 600 8 101 2229 2230
500 601 9 351
501 601 9 351 1386
]],
	frame = [[
499 600 8 101
503 600 8 101
]],
	notes = [[
Monsters (1):
  Rat 501 600 8
]],
}
]=])
writeFile(dir .. "index.lua", 'return {{id = "fixture", name = "Fixture Hollow", tiles = 5, frame = 2, floors = {8, 9}}}\n')

do
	local r = mock.run(PAINT, {params = {plan = "fixture", plansDir = dir}})
	ok(r.ok, "paint: runs (" .. tostring(r.error) .. ")")
	eq(r.count, 7, "paint: tiles and frame")
	eq(r.items, 7 + 4, "paint: grounds and items")
	local t = r.tiles["502:600:8"]
	ok(t and t.ground.id == 101 and #t.items == 2 and t.items[2].id == 2230, "paint: the stack in order")
	eq(r.value and r.value.corner[1], 499, "paint: the corner x (frame included)")
	eq(r.value and r.value.corner[3], 9, "paint: the corner floor is the deepest")
	local said = table.concat(r.log, "\n")
	ok(said:find("Destination X 499, Y 600, floor 9", 1, true) ~= nil, "paint: the log names its own place")
	ok(said:find("Rat 501 600 8", 1, true) ~= nil, "paint: the notes in the log")

	r = mock.run(PAINT, {params = {plan = "fixture", plansDir = dir, frame = false}})
	eq(r.count, 5, "paint: without the frame")
	r = mock.run(PAINT, {params = {plan = "fixture", plansDir = dir, floor = 9}})
	eq(r.count, 2, "paint: one floor")
	-- over the limit: refused with the floors, one floor at a time goes through
	r = mock.run(PAINT, {params = {plan = "fixture", plansDir = dir, limitTiles = 5}})
	ok(not r.ok and r.error:find("set floor", 1, true) ~= nil and r.error:find("z 8: 5 tiles", 1, true) ~= nil
		and r.count == 0, "paint: a plan over the limit names its floors: " .. tostring(r.error))
	r = mock.run(PAINT, {params = {plan = "fixture", plansDir = dir, limitTiles = 5, floor = 8}})
	ok(r.ok and r.count == 5, "paint: one floor under the limit")
	r = mock.run(PAINT, {params = {plan = "fixture", plansDir = dir, floor = 3}})
	ok(not r.ok and r.error:find("its floors: 8, 9", 1, true) ~= nil, "paint: a floor the plan does not have")
	r = mock.run(PAINT, {params = {plan = "missing", plansDir = dir}})
	ok(not r.ok and r.error:find("the plans: fixture", 1, true) ~= nil, "paint: a missing plan lists the plans")
	r = mock.run(PAINT, {params = {plan = false, plansDir = dir}})
	ok(not r.ok and r.error:find("set plan", 1, true) ~= nil, "paint: no plan named")
end
os.remove(dir .. "fixture.lua")
os.remove(dir .. "index.lua")
os.remove(base)

-- ====================================================================== cinders_noise.lua, noise_terrain.lua (O789)
do
	local N = dofile("tools/editor_scripts/cinders_noise.lua")
	-- the same numbers in LuaJIT, Lua 5.3 and Lua 5.1 (held sums: no float rounding, no integer wrap)
	local f = N.field(42, {scale = 5, octaves = 3})
	local s, lo, hi = 0, 1, 0
	for y = 1, 20 do
		for x = 1, 20 do
			local v = f(x * 3 - 7, y * 2 + 1)
			s = s + math.floor(v * 1000000)
			lo, hi = math.min(lo, v), math.max(hi, v)
		end
	end
	eq(string.format("%d", s), "196633324", "noise: the held sum of a field")
	eq(N.seedBase(42), 637689987, "noise: the seed base")
	eq(N.seedBase(-3), 1010363845, "noise: a negative seed folds")
	ok(lo >= 0 and hi < 1 and hi - lo > 0.3, "noise: values in 0..1 with a spread (" .. lo .. " .. " .. hi .. ")")
	ok(math.abs(N.value(N.seedBase(5), 3, 4) - N.lattice(N.seedBase(5), 3, 4)) < 1e-12, "noise: lattice points exact")
	-- smooth: neighbours differ little at a wide scale
	local g, jump = N.grid(9, 30, 30, {scale = 20, octaves = 1}), 0
	for y = 1, 30 do
		for x = 2, 30 do
			jump = math.max(jump, math.abs(g[y][x] - g[y][x - 1]))
		end
	end
	ok(jump < 0.15, "noise: smooth at scale 20 (largest step " .. jump .. ")")
	local other = N.field(43, {scale = 5, octaves = 3})
	ok(other(4, 4) ~= f(4, 4), "noise: another seed, another field")
	-- the cave smoother: the border stays solid, a lone open cell closes, a lone solid cell opens
	local solid = {}
	for y = 1, 7 do
		solid[y] = {}
		for x = 1, 7 do
			solid[y][x] = x == 1 or y == 1 or x == 7 or y == 7
		end
	end
	solid[4][4] = true
	N.smoothCave(solid, 7, 7, 1)
	ok(not solid[4][4] and solid[1][4] and solid[7][7], "noise: smoothCave opens a lone rock, keeps the border")
	local _, n = N.reach(solid, 7, 7, 4, 4)
	ok(n > 0, "noise: reach counts the open cells (" .. n .. ")")

	local NOISE = "tools/editor_scripts/noise_terrain.lua"
	local cfg = dofile("data/scripts/chaos/areagen_config.lua")
	for _, preset in ipairs({"cave", "lava", "highland", "mire"}) do
		local r = mock.run(NOISE, {seed = 7, params = {preset = preset, width = 40, height = 30}})
		ok(r.ok, "noise " .. preset .. ": runs (" .. tostring(r.error) .. ")")
		if r.ok then
			eq(r.count, 1200, "noise " .. preset .. ": every tile written once")
			local allowed = {}
			for _, band in ipairs(dofile("tools/editor_scripts/cinders_editor.lua").NOISE_PRESETS[preset].bands) do
				for _, gr in ipairs(cfg.families[band[2]].grounds) do
					allowed[gr[1]] = true
				end
			end
			local bad = 0
			for _, t in pairs(r.tiles) do
				if not (t.ground and allowed[t.ground.id]) or #t.items > 0 or t.z ~= 7 then
					bad = bad + 1
				end
			end
			eq(bad, 0, "noise " .. preset .. ": only the grounds of its bands, on floor 7")
			ok(r.value.walkable > 120 and r.value.region > 60, "noise " .. preset .. ": walkable ground ("
				.. r.value.walkable .. ", region " .. r.value.region .. ")")
		end
	end
	local a = mock.run(NOISE, {seed = 7, params = {preset = "cave", width = 40, height = 30}})
	local b = mock.run(NOISE, {seed = 7, params = {preset = "cave", width = 40, height = 30}})
	local c = mock.run(NOISE, {seed = 8, params = {preset = "cave", width = 40, height = 30}})
	eq(signature(a.tiles), signature(b.tiles), "noise: the same seed, the same ground")
	ok(signature(a.tiles) ~= signature(c.tiles), "noise: another seed, another ground")
	local t = 0
	for _, tile in pairs(a.tiles) do
		t = t + tile.ground.id * ((tile.x - 999) + 41 * (tile.y - 999))
	end
	eq(string.format("%d", t), "431976488", "noise: the held cave of seed 7")
	-- smoothing cleans the cave: fewer specks (an open or solid tile whose 4 neighbours are all the other kind)
	local caveIds = {}
	for _, gr in ipairs(cfg.families.cave.grounds) do
		caveIds[gr[1]] = true
	end
	local function specks(tiles)
		local n = 0
		for _, t in pairs(tiles) do
			local open, other, sides = caveIds[t.ground.id], 0, 0
			for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
				local q = tiles[(t.x + d[1]) .. ":" .. (t.y + d[2]) .. ":" .. t.z]
				if q then
					sides = sides + 1
					if (caveIds[q.ground.id] and true or false) ~= (open and true or false) then
						other = other + 1
					end
				end
			end
			if sides == 4 and other == 4 then
				n = n + 1
			end
		end
		return n
	end
	local raw = mock.run(NOISE, {seed = 7, params = {preset = "cave", width = 40, height = 30, smooth = 0}})
	ok(specks(a.tiles) < specks(raw.tiles) or specks(raw.tiles) == 0, "noise: smoothing removes specks ("
		.. specks(raw.tiles) .. " -> " .. specks(a.tiles) .. ")")
	local custom = mock.run(NOISE, {seed = 3, params = {preset = "cave", width = 20, height = 20,
		bands = {{0.4, "rockfloor"}, {1, "mountain"}}, smooth = 0, floor = 9}})
	ok(custom.ok and custom.value.counts.rockfloor and custom.value.counts.mountain, "noise: bands of the caller")
	local r = mock.run(NOISE, {params = {preset = "nope"}})
	ok(not r.ok and r.error:find("the presets: cave", 1, true) ~= nil, "noise: an unknown preset lists the presets")
	r = mock.run(NOISE, {params = {preset = "cave", width = 400, height = 300}})
	ok(not r.ok and r.error:find("8-316", 1, true) ~= nil and r.count == 0, "noise: too large refused")
	r = mock.run(NOISE, {params = {preset = "cave", bands = {{0.5, "ash"}, {1, "earth"}}}})
	ok(not r.ok and r.error:find("dark tile set", 1, true) ~= nil, "noise: a dark set family refused")
	r = mock.run(NOISE, {params = {preset = "cave", bands = {{0.5, "nosuch"}}}})
	ok(not r.ok and r.error:find("unknown ground family", 1, true) ~= nil, "noise: an unknown family refused")

	-- the cave options of the hunt generator (O884): automata, ground2, room sizes, floors above and below
	local earthIds = {}
	for _, gr in ipairs(cfg.families.earth.grounds) do
		earthIds[gr[1]] = true
	end
	local ca = mock.run(NOISE, {seed = 11, params = {preset = "cave", width = 48, height = 40, algorithm = "automata",
		fill = 0.45}})
	ok(ca.ok, "cave options: automata runs (" .. tostring(ca.error) .. ")")
	local border, open = 0, 0
	for _, t in pairs(ca.tiles) do
		if (t.x == 1000 or t.y == 1000 or t.x == 1047 or t.y == 1039) and earthIds[t.ground.id] then
			border = border + 1
		end
		if caveIds[t.ground.id] then
			open = open + 1
		end
	end
	eq(border, 2 * 48 + 2 * 40 - 4, "cave options: the automata's border is solid")
	ok(open > 300 and open < 1500, "cave options: an open cave (" .. open .. " tiles)")
	local thick = mock.run(NOISE, {seed = 11, params = {preset = "cave", width = 48, height = 40, algorithm = "automata",
		fill = 0.6}})
	ok(thick.value.walkable < ca.value.walkable, "cave options: a higher fill, less cave (" .. thick.value.walkable
		.. " < " .. ca.value.walkable .. ")")
	local ca2 = mock.run(NOISE, {seed = 11, params = {preset = "cave", width = 48, height = 40, algorithm = "automata"}})
	eq(signature(ca.tiles), signature(ca2.tiles), "cave options: the same seed, the same automata cave")
	local g2 = mock.run(NOISE, {seed = 11, params = {preset = "cave", width = 48, height = 40, algorithm = "automata",
		ground2 = "mud", ground2Chance = 15}})
	local mudIds, mud = {}, 0
	for _, gr in ipairs(cfg.families.mud.grounds) do
		mudIds[gr[1]] = true
	end
	for _, t in pairs(g2.tiles) do
		if mudIds[t.ground.id] then
			mud = mud + 1
		end
	end
	ok(g2.ok and mud > 0.08 * open and mud < 0.24 * open, "cave options: about 15% of the open tiles take ground2 ("
		.. mud .. " of " .. open .. ")")
	local rooms = mock.run(NOISE, {seed = 11, params = {preset = "cave", width = 48, height = 40, algorithm = "automata",
		minRoom = 30}})
	ok(rooms.ok and rooms.value.filledRooms > 0, "cave options: small rooms filled (" .. tostring(rooms.value and
		rooms.value.filledRooms) .. ")")
	ok(rooms.value.walkable < ca.value.walkable, "cave options: fewer open tiles after the filling")
	local huge = mock.run(NOISE, {seed = 11, params = {preset = "cave", width = 48, height = 40, algorithm = "automata",
		minRoom = 5000}})
	ok(huge.ok and huge.value.region > 0 and huge.value.walkable == huge.value.region,
		"cave options: when every room would go, the largest stays")
	local floors = mock.run(NOISE, {seed = 11, params = {preset = "cave", width = 20, height = 20, floorsAbove = 1,
		floorsBelow = 2}})
	local perZ = {}
	for _, t in pairs(floors.tiles) do
		perZ[t.z] = (perZ[t.z] or 0) + 1
	end
	ok(floors.ok and perZ[6] == 400 and perZ[7] == 400 and perZ[8] == 400 and perZ[9] == 400 and floors.value.floors == 4,
		"cave options: floors above and below written")
	r = mock.run(NOISE, {params = {preset = "cave", algorithm = "automata", fill = 0.9}})
	ok(not r.ok and r.error:find("fill must be", 1, true) ~= nil, "cave options: fill out of range refused")
	r = mock.run(NOISE, {params = {preset = "cave", minRoom = 50, maxRoom = 10}})
	ok(not r.ok and r.error:find("maxRoom", 1, true) ~= nil, "cave options: maxRoom under minRoom refused")
	r = mock.run(NOISE, {params = {preset = "cave", floor = 0, floorsAbove = 1}})
	ok(not r.ok and r.error:find("floors above and below", 1, true) ~= nil, "cave options: no floor over 0")

	-- a seed per layer (O884 follow-up, "Regenerate checked"): groundSeed and floorsSeed equal to seed are the cave of
	-- one seed; another groundSeed keeps the shape, another floorsSeed keeps the floor of the area
	local function layerOf(tiles, z, what)
		local out = {}
		for _, t in pairs(tiles) do
			if t.z == z then
				out[#out + 1] = string.format("%d:%d:%s", t.x, t.y, what(t))
			end
		end
		table.sort(out)
		return table.concat(out, ",")
	end
	local function idOf(t)
		return tostring(t.ground.id)
	end
	local function openOf(t)
		return earthIds[t.ground.id] and "s" or "o"
	end
	local base = {preset = "cave", width = 24, height = 24, algorithm = "automata", floorsAbove = 1, ground2 = "mud",
		ground2Chance = 20}
	local function with(extra)
		local q = {}
		for k, v in pairs(base) do
			q[k] = v
		end
		for k, v in pairs(extra) do
			q[k] = v
		end
		return q
	end
	local one = mock.run(NOISE, {seed = 21, params = with({})})
	local same = mock.run(NOISE, {seed = 21, params = with({groundSeed = 21, floorsSeed = 21})})
	ok(one.ok and same.ok and signature(one.tiles) == signature(same.tiles),
		"layer seeds: equal to seed, the same cave")
	local ground = mock.run(NOISE, {seed = 21, params = with({groundSeed = 9001})})
	ok(ground.ok and layerOf(ground.tiles, 7, openOf) == layerOf(one.tiles, 7, openOf)
		and layerOf(ground.tiles, 7, idOf) ~= layerOf(one.tiles, 7, idOf),
		"layer seeds: another groundSeed keeps the shape, new grounds")
	local floorsOnly = mock.run(NOISE, {seed = 21, params = with({floorsSeed = 9002})})
	ok(floorsOnly.ok and layerOf(floorsOnly.tiles, 7, idOf) == layerOf(one.tiles, 7, idOf)
		and layerOf(floorsOnly.tiles, 6, openOf) ~= layerOf(one.tiles, 6, openOf),
		"layer seeds: another floorsSeed keeps the floor of the area, a new floor above")

	-- a mask (O884 walls and borders review): a diamond of a 30 x 30 box; nothing outside is written, the mask's edge
	-- is solid on every floor (the cave's walls close at the polygon's edge), the open cave lies inside
	local rows, onMask = {}, {}
	for y = 1, 30 do
		local row = {}
		for x = 1, 30 do
			local on = math.abs(x - 15.5) + math.abs(y - 15.5) <= 14
			row[x] = on and "1" or "0"
			onMask[x .. ":" .. y] = on
		end
		rows[y] = table.concat(row)
	end
	local function maskEdge(x, y)
		return onMask[x .. ":" .. y] and (x == 1 or y == 1 or x == 30 or y == 30 or not onMask[(x - 1) .. ":" .. y]
			or not onMask[(x + 1) .. ":" .. y] or not onMask[x .. ":" .. (y - 1)] or not onMask[x .. ":" .. (y + 1)])
	end
	for _, alg in ipairs({"automata", "noise"}) do
		local m = mock.run(NOISE, {seed = 13, params = {preset = "cave", width = 30, height = 30, algorithm = alg,
			floorsBelow = 1, mask = rows}})
		ok(m.ok, "mask " .. alg .. ": runs (" .. tostring(m.error) .. ")")
		local outside, edgeOpen, inside, written = 0, 0, 0, 0
		for _, t in pairs(m.tiles) do
			local x, y = t.x - 999, t.y - 999
			written = written + 1
			if not onMask[x .. ":" .. y] then
				outside = outside + 1
			elseif maskEdge(x, y) and not earthIds[t.ground.id] then
				edgeOpen = edgeOpen + 1
			elseif caveIds[t.ground.id] then
				inside = inside + 1
			end
		end
		local n = 0
		for _, on in pairs(onMask) do
			n = n + (on and 1 or 0)
		end
		eq(outside, 0, "mask " .. alg .. ": nothing written outside the mask")
		eq(written, 2 * n, "mask " .. alg .. ": every mask tile written on both floors")
		eq(edgeOpen, 0, "mask " .. alg .. ": the mask's edge is solid on every floor")
		ok(inside > 0 and m.value.masked == n, "mask " .. alg .. ": an open cave inside (" .. inside .. ")")
	end
	r = mock.run(NOISE, {params = {preset = "cave", width = 30, height = 30, mask = {"01"}}})
	ok(not r.ok and r.error:find("mask must be", 1, true) ~= nil, "mask: wrong rows refused")
	local empty = {}
	for y = 1, 30 do
		empty[y] = string.rep("0", 30)
	end
	r = mock.run(NOISE, {params = {preset = "cave", width = 30, height = 30, mask = empty}})
	ok(not r.ok and r.error:find("no tile", 1, true) ~= nil, "mask: an empty mask refused")
end

print(string.format("editor_scripts: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
