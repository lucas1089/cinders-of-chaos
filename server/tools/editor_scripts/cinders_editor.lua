-- Our area generator and area plans inside the map editor (docs/MAP_GUIDE.md "Generator in the map editor", O381).
-- The editor runs Lua 5.1 scripts (Tools > Lua Scripts, "Custom Lua script") and gives them one API table, dme:
--   dme.setGround(pos, serverId), dme.addItem(pos, serverId, count), dme.clearTile(pos), dme.getTile(pos), dme.log(text)
-- pos = {x, y, z}. Ids are server ids (items.otb). Relative paths (dofile, io.open) start at the script's folder.
-- The editor moves the result: the smallest x / y and the largest z of the written tiles land on the window's
-- Destination X / Y / floor. Limits of one run: 100,000 tiles, 500,000 items, 1,024 items on a tile, 120 seconds.
-- It cannot write creatures, spawns, action ids, teleport targets or tile flags (protection zone): the log and a
-- text file list those.
--
-- The script pack (mapeditor\cinders\ in the Windows package) mirrors the server folder, so the same paths work
-- here and in server/ (tests/editor_scripts_test.lua):
--   generate_area.lua, paint_plan.lua      the entry scripts (parameters at the top)
--   tools/editor_scripts/cinders_editor.lua this file
--   tools/areaplan_build.lua               the planner's biomes (library use: AREAPLAN_LIB)
--   data/...                               areagen_core / areagen_config and the tables areaplan_build.lua reads
--   monsters.lua, plans/                   made by tools/gen_editor_scripts.py (monster levels, compiled plans)
-- Lua 5.1 / LuaJIT / Lua 5.3: no goto, no integer division, no bit operators.

local M = {}

M.LIMIT_TILES = 100000
M.LIMIT_ITEMS = 500000
M.LIMIT_STACK = 1024
M.LOG_LINES = 400 -- the editor keeps about 32 KiB of log

local floor = math.floor

local logged = 0
local function say(text)
	logged = logged + 1
	if logged > M.LOG_LINES then
		return
	end
	if logged == M.LOG_LINES then
		text = "(more lines left out: the editor keeps about 32 KiB of log)"
	end
	if dme and dme.log then
		dme.log(text)
	else
		print(text)
	end
end
M.say = say

local function fail(text)
	error(text, 0)
end

local function readFile(path)
	local f = io.open(path, "r")
	if not f then
		return nil
	end
	local s = f:read("*a")
	f:close()
	return s
end

-- ChaosThemeArt.PAIR24 (data/lib/chaos_theme_art.lua): the pair 24 grounds only while it is on (area_plan_core.py)
function M.pair24Switch()
	local s = readFile("data/lib/chaos_theme_art.lua")
	if not s then
		return false
	end
	return ("\n" .. s .. "\n"):find("\nM%.PAIR24%s*=%s*true[^%w_]") ~= nil
end

-- the planner's tables (tools/areaplan_build.lua in library mode)
function M.loadPlanner(pair24, dark)
	AREAPLAN_LIB = {pair24 = pair24, dark = dark}
	local ok, lib = pcall(dofile, "tools/areaplan_build.lua")
	AREAPLAN_LIB = nil
	if not ok then
		fail("cannot load the area generator: " .. tostring(lib))
	end
	return lib
end

local function copy(v)
	if type(v) ~= "table" then
		return v
	end
	local out = {}
	for k, x in pairs(v) do
		out[k] = copy(x)
	end
	return out
end

local function sortedKeys(t)
	local keys = {}
	for k in pairs(t) do
		keys[#keys + 1] = k
	end
	table.sort(keys)
	return keys
end

-- ------------------------------------------------------------------ writing tiles
-- tiles = {{x, y, z, ground, items = {id, ...}}, ...}: checks the limits first, then writes every tile
function M.write(tiles)
	local items = 0
	for _, t in ipairs(tiles) do
		local n = #t.items
		if n + 1 > M.LIMIT_STACK then
			fail(string.format("the tile %d, %d, %d holds %d items (the editor takes %d)", t.x, t.y, t.z, n + 1, M.LIMIT_STACK))
		end
		items = items + n + (t.ground and 1 or 0)
	end
	if #tiles > M.LIMIT_TILES then
		fail(string.format("%d tiles: the editor writes at most %d in one run", #tiles, M.LIMIT_TILES))
	end
	if items > M.LIMIT_ITEMS then
		fail(string.format("%d items: the editor writes at most %d in one run", items, M.LIMIT_ITEMS))
	end
	for _, t in ipairs(tiles) do
		local pos = {x = t.x, y = t.y, z = t.z}
		if t.ground then
			dme.setGround(pos, t.ground)
		else
			dme.clearTile(pos)
		end
		for _, id in ipairs(t.items) do
			dme.addItem(pos, id, 1)
		end
	end
	return #tiles, items
end

-- the corner the editor moves to its Destination: smallest x / y, largest z
function M.corner(tiles)
	local x, y, z = 65535, 65535, 0
	for _, t in ipairs(tiles) do
		if t.x < x then
			x = t.x
		end
		if t.y < y then
			y = t.y
		end
		if t.z > z then
			z = t.z
		end
	end
	return x, y, z
end

local function rel(cx, cy, cz, p)
	return string.format("+%d, +%d, floor %+d", p.x - cx, p.y - cy, p.z - cz)
end

-- ------------------------------------------------------------------ monsters of a level band
-- rows {name, level, boss}: up to 5 monsters nearest the middle of the band (within 25% of it), the boss nearest
-- the top; the same rows always give the same pick
function M.pickMonsters(rows, lo, hi)
	local mid = (lo + hi) / 2
	local slack = math.max(25, floor((hi - lo) / 2 + hi * 0.25))
	local mons, bosses = {}, {}
	for _, r in ipairs(rows) do
		local lv = tonumber(r.level or r[2])
		local name = r.name or r[1]
		local boss = r.boss
		if boss == nil then
			boss = r[3]
		end
		if lv and name then
			if boss then
				if lv >= lo - slack and lv <= hi + slack then
					bosses[#bosses + 1] = {name = name, d = math.abs(lv - hi)}
				end
			elseif lv >= lo - slack and lv <= hi + slack then
				mons[#mons + 1] = {name = name, d = math.abs(lv - mid)}
			end
		end
	end
	local function order(a, b)
		if a.d ~= b.d then
			return a.d < b.d
		end
		return a.name < b.name
	end
	table.sort(mons, order)
	table.sort(bosses, order)
	local weights = {3, 3, 2, 2, 1}
	local out = {}
	for k = 1, math.min(5, #mons) do
		out[k] = {mons[k].name, weights[k]}
	end
	return out, bosses[1] and bosses[1].name or nil
end

-- ------------------------------------------------------------------ a new area
-- P: biome, width, height, floors, seed, level = {lo, hi}, decoration, light, boss, origin = {x, y, z}, dark, name,
--    monsters (names or {name, weight}; nil: picked from monsters.lua by level), monsterTable (rows, for tests),
--    spawnFile (path of the spawn list; false: none)
function M.generate(P)
	logged = 0
	local pair24 = P.pair24
	if pair24 == nil then
		pair24 = M.pair24Switch()
	end
	local L = M.loadPlanner(pair24, P.dark)
	local A, cfg = L.A, L.cfg
	local biome = P.biome or "cave"
	local b = L.biomes[biome]
	if not b then
		fail("unknown biome " .. tostring(biome) .. "; the biomes: " .. table.concat(sortedKeys(L.biomes), ", "))
	end
	local w, h, n = floor(tonumber(P.width) or 0), floor(tonumber(P.height) or 0), floor(tonumber(P.floors) or 1)
	if w < 32 or h < 32 or w > 400 or h > 400 then
		fail(string.format("width and height must be 32-400 (got %d x %d)", w, h))
	end
	if n < 1 or n > 4 then
		fail("floors must be 1-4")
	end
	if w * h * n > M.LIMIT_TILES then
		fail(string.format("%d x %d x %d floors = %d tiles: the editor writes at most %d in one run. Make it smaller or"
			.. " generate the floors one by one (floors = 1, then another seed or origin z).", w, h, n, w * h * n, M.LIMIT_TILES))
	end
	local seed = floor(tonumber(P.seed or DME_SEED) or 1)
	local lv = P.level or {100, 200}
	local lo, hi = floor(tonumber(lv[1]) or 1), floor(tonumber(lv[2] or lv[1]) or 1)
	if hi < lo then
		lo, hi = hi, lo
	end
	local o = P.origin or {}
	local origin = {x = floor(tonumber(o.x) or 1000), y = floor(tonumber(o.y) or 1000), z = floor(tonumber(o.z) or b.z)}
	if origin.z < 0 or origin.z + n - 1 > 15 or origin.x + w > 65535 or origin.y + h > 65535 then
		fail("the area does not fit the map at that origin")
	end

	-- the layout and spawn rules of the first configured area of the same kind (areagen_config.lua areas)
	local base
	for _, a in ipairs(cfg.areas) do
		if a.kind == b.kind and not base then
			base = a
		end
	end
	local layout = copy(base and base.layout or {})
	if b.kind == "dungeon" then
		local area = w * h
		local rlo = math.max(3, floor(area / 650))
		layout.rooms = {rlo, math.max(rlo + 1, floor(area / 550))}
		layout.room = math.min(w, h) >= 100 and {7, 12} or {6, 8}
		layout.bossRoom = P.boss ~= false and 9 or nil
	end

	local rows = P.monsters
	local bossName = P.bossMonster
	if not rows then
		local tbl = P.monsterTable
		if not tbl then
			local ok, t = pcall(dofile, "monsters.lua")
			tbl = ok and t or nil
		end
		if not tbl then
			fail("no monster table (monsters.lua, made by gen_editor_scripts.py): give monsters = {...} instead")
		end
		local picked, boss = M.pickMonsters(tbl, lo, hi)
		rows = picked
		bossName = bossName or boss
	end
	local mons = {}
	for _, r in ipairs(rows) do
		if type(r) == "table" then
			mons[#mons + 1] = {r[1], r[2] or 1}
		else
			mons[#mons + 1] = {r, 1}
		end
	end
	local sp = copy(base and base.spawns or {density = 4.5, minDistance = 6, safeRadius = 10, spawntime = 75})
	sp.level = {lo, hi}
	sp.monsters = mons
	sp.band = nil
	if #mons == 0 then
		sp.density = 0
	end

	local def = {id = "editor", name = P.name or ("Generated " .. biome), origin = origin, size = {w, h}, floors = n,
		seed = seed, layout = layout, arrival = {8, 8}, exit = {0, -1}, spawns = sp,
		linksPerFloor = n > 1 and (b.kind == "dungeon" and 1 or 2) or nil}
	if P.boss ~= false and bossName then
		def.boss = {monster = bossName, name = bossName, level = hi}
		if b.kind ~= "dungeon" then
			def.boss.radius = 6
		end
	end
	local theme = L.planTheme(biome, L.decoration[P.decoration or "normal"] or 1, L.light[P.light or b.light] or 1)
	def.kind = b.kind
	def.theme = "plan_editor"
	cfg.themes[def.theme] = theme

	local m = A.generate(cfg, def, L.opts)
	local tiles = {}
	for _, t in ipairs(m.tiles) do
		tiles[#tiles + 1] = {x = t.x, y = t.y, z = t.z, ground = t.ground, items = t.items}
	end
	local nt, ni = M.write(tiles)
	local cx, cy, cz = M.corner(tiles)

	say(string.format("%s: biome %s (%s), %d x %d, %d floor(s), seed %d, monsters of level %d-%d", def.name, biome,
		b.kind, w, h, n, seed, lo, hi))
	say(string.format("%d tiles, %d items, checksum %d", nt, ni, A.checksum(m)))
	say("Positions below: from the Destination X / Y; floor 0 = the Destination floor (the deepest floor of the area).")
	for _, f in ipairs(m.floors) do
		say(string.format("floor %+d: %d walkable tiles, %d monsters", f.z - cz, f.walkable or 0, f.monsters or 0))
	end
	for _, p in ipairs(A.validate(cfg, m, L.opts)) do
		say("check: " .. p)
	end
	if m.arrival then
		say("arrival (the entry point): " .. rel(cx, cy, cz, m.arrival))
	end
	if m.exit then
		say("exit portal (set its teleport target by hand): " .. rel(cx, cy, cz, m.exit))
	end
	for _, l in ipairs(m.links or {}) do
		say("hole " .. rel(cx, cy, cz, l.hole) .. " -> ladder " .. rel(cx, cy, cz, l.ladder))
	end
	-- spawns: the editor cannot place creatures; the list goes to the log and to a file next to the script
	local lines = {}
	for _, s in ipairs(m.spawns or {}) do
		lines[#lines + 1] = string.format("%s x%d (level %d, respawn %d s) at %s", s.monster, s.count or 1, s.level or hi,
			s.spawntime or 0, rel(cx, cy, cz, s))
	end
	if m.boss then
		lines[#lines + 1] = string.format("BOSS %s (level %d) at %s", m.boss.monster, m.boss.level or hi, rel(cx, cy, cz, m.boss))
	end
	say(string.format("%d spawn points (the editor cannot place creatures: add them with the creature palette):", #lines))
	for k = 1, math.min(#lines, 40) do
		say("  " .. lines[k])
	end
	local file = P.spawnFile
	if file == nil then
		file = "generated_spawns.txt"
	end
	if file then
		local f = io.open(file, "w")
		if f then
			f:write(def.name, ", seed ", seed, "\n")
			f:write("Positions from the Destination X / Y; floor 0 = the Destination floor.\n")
			f:write(table.concat(lines, "\n"), "\n")
			f:close()
			if #lines > 40 then
				say(string.format("  ... and %d more: all of them in %s next to this script", #lines - 40, file))
			end
		end
	end
	return {tiles = nt, items = ni, checksum = A.checksum(m), model = m, def = def, allowed = A.allowedIds(cfg, def, L.opts)}
end

-- ------------------------------------------------------------------ noise terrain (O789)
-- P: preset (cave, lava, highland, mire), width, height, floor, seed, scale, octaves, smooth, bands = {{upTo, family},
--    ...} (families of areagen_config.lua; the last band is the solid one the cave smoothing works on)
-- The cave options of O884 (all off by default, so a run without them is the same ground as before):
--    algorithm = "noise" (the noise field picks solid and open) or "automata" (cellular automata: each tile starts
--      solid with the chance `fill`, then the cave smoothing; smooth 0 means 4 passes here)
--    fill = 0.30-0.70 (automata only, default 0.45)
--    ground2 = a family, ground2Chance = 0-100: that share of the open tiles takes the second ground
--    minRoom, maxRoom = tiles (0 = off): an open region smaller than minRoom or larger than maxRoom is filled solid;
--      when that would leave no open region, the largest one stays
--    floorsAbove, floorsBelow = 0-2: more floors over (z - 1 ...) and under (z + 1 ...) with their own seeds; no
--      stairs between them (link them with Stairs, teleports, hole and ladder, or Link hunts)
--    groundSeed, floorsSeed = a seed per layer for "Regenerate checked (Refazer marcados)" of the editor (O884
--      follow-up): groundSeed draws the grounds and the second ground of every floor, floorsSeed the shapes of the
--      floors above and below; without them both follow `seed`, so the cave of one seed stays what it was
M.NOISE_PRESETS = {
	cave = {bands = {{0.5, "cave"}, {1, "earth"}}, scale = 7, smooth = 4},
	lava = {bands = {{0.3, "lava"}, {0.38, "cracks"}, {1, "rockfloor"}}, scale = 12, smooth = 0},
	highland = {bands = {{0.5, "rockfloor"}, {0.66, "basalt"}, {1, "mountain"}}, scale = 16, smooth = 0},
	mire = {bands = {{0.42, "mud"}, {1, "cave"}}, scale = 9, smooth = 0},
}

local function familyOf(cfg, name, what)
	local fam = cfg.families[name]
	if not fam then
		fail(what .. ": unknown ground family " .. tostring(name) .. "; the families: "
			.. table.concat(sortedKeys(cfg.families), ", "))
	end
	local total = 0
	for _, g in ipairs(fam.grounds) do
		if type(g[1]) ~= "number" then
			fail(what .. ": the family " .. name .. " names the dark tile set (not in the editor's items)")
		end
		total = total + g[2]
	end
	return {name = name, grounds = fam.grounds, total = total, walk = fam.walk ~= false}
end

local function pickGround(fam, r)
	r = r * fam.total
	for _, g in ipairs(fam.grounds) do
		if r < g[2] then
			return g[1]
		end
		r = r - g[2]
	end
	return fam.grounds[1][1]
end

-- open regions out of minRoom..maxRoom become the solid band; the largest stays when none would. Returns how many.
local function fillRooms(N, band, w, h, solidBand, minRoom, maxRoom)
	local solid = {}
	for y = 1, h do
		solid[y] = {}
		for x = 1, w do
			solid[y][x] = band[y][x] == solidBand
		end
	end
	local seen, rooms = {}, {}
	for y = 1, h do
		for x = 1, w do
			if not solid[y][x] and not seen[x .. ":" .. y] then
				local got, n = N.reach(solid, w, h, x, y)
				for key in pairs(got) do
					seen[key] = true
				end
				rooms[#rooms + 1] = {cells = got, n = n}
			end
		end
	end
	local keep, largest = 0, nil
	for _, room in ipairs(rooms) do
		room.keep = room.n >= minRoom and (maxRoom == 0 or room.n <= maxRoom)
		if room.keep then
			keep = keep + 1
		end
		if not largest or room.n > largest.n then
			largest = room
		end
	end
	if keep == 0 and largest then
		largest.keep = true
	end
	local filled = 0
	for _, room in ipairs(rooms) do
		if not room.keep then
			filled = filled + 1
			for key in pairs(room.cells) do
				local cx, cy = key:match("^(%d+):(%d+)$")
				band[tonumber(cy)][tonumber(cx)] = solidBand
			end
		end
	end
	return filled
end

function M.noiseTerrain(P)
	logged = 0
	local N = dofile("tools/editor_scripts/cinders_noise.lua")
	local cfg = P.config or dofile("data/scripts/chaos/areagen_config.lua")
	local presetName = P.preset or "cave"
	local preset = M.NOISE_PRESETS[presetName]
	if not preset then
		fail("unknown preset " .. tostring(presetName) .. "; the presets: " .. table.concat(sortedKeys(M.NOISE_PRESETS), ", "))
	end
	local w, h = floor(tonumber(P.width) or 0), floor(tonumber(P.height) or 0)
	if w < 8 or h < 8 or w > 316 or h > 316 then
		fail(string.format("width and height must be 8-316 (got %d x %d)", w, h))
	end
	local above, below = floor(tonumber(P.floorsAbove) or 0), floor(tonumber(P.floorsBelow) or 0)
	if above < 0 or above > 2 or below < 0 or below > 2 then
		fail("floorsAbove and floorsBelow must be 0-2")
	end
	local floorsN = 1 + above + below
	if w * h * floorsN > M.LIMIT_TILES then
		fail(string.format("%d x %d x %d floor(s) = %d tiles: the editor writes at most %d in one run", w, h, floorsN,
			w * h * floorsN, M.LIMIT_TILES))
	end
	local z = floor(tonumber(P.floor) or 7)
	if z < 0 or z > 15 or z - above < 0 or z + below > 15 then
		fail("floor must be 0-15 with its floors above and below")
	end
	local seed = floor(tonumber(P.seed or DME_SEED) or 1)
	local groundSeed = P.groundSeed and floor(tonumber(P.groundSeed) or seed) or nil
	local floorsSeed = floor(tonumber(P.floorsSeed or seed) or seed)
	local bands = P.bands or preset.bands
	local scale = tonumber(P.scale) or preset.scale
	local smoothPasses = floor(tonumber(P.smooth) or preset.smooth or 0)
	if smoothPasses < 0 or smoothPasses > 6 then
		fail("smooth must be 0-6")
	end
	local algorithm = P.algorithm or "noise"
	if algorithm ~= "noise" and algorithm ~= "automata" then
		fail("algorithm must be \"noise\" or \"automata\"")
	end
	local fill = tonumber(P.fill) or 0.45
	if fill < 0.3 or fill > 0.7 then
		fail("fill must be 0.30-0.70")
	end
	if algorithm == "automata" and smoothPasses == 0 then
		smoothPasses = 4
	end
	local minRoom, maxRoom = floor(tonumber(P.minRoom) or 0), floor(tonumber(P.maxRoom) or 0)
	if minRoom < 0 or maxRoom < 0 or (maxRoom > 0 and maxRoom < minRoom) then
		fail("minRoom and maxRoom must be 0 or more, maxRoom not under minRoom")
	end
	local chance2 = tonumber(P.ground2Chance) or 0
	if chance2 < 0 or chance2 > 100 then
		fail("ground2Chance must be 0-100")
	end
	if type(bands) ~= "table" or #bands < 1 then
		fail("bands must list at least one {upTo, family}")
	end
	local fams = {}
	for k, band in ipairs(bands) do
		fams[k] = familyOf(cfg, band[2], "band " .. k)
		fams[k].upTo = tonumber(band[1]) or 1
	end
	fams[#fams].upTo = 1
	local second = (P.ground2 and chance2 > 0) and familyOf(cfg, P.ground2, "ground2") or nil
	if algorithm == "automata" and #fams < 2 then
		fail("automata needs two bands at least (open and solid)")
	end

	-- a mask of the tiles to write (O884 walls and borders review: a cave in a hunt zone or a selection): rows of
	-- "0" / "1", height rows of width characters. Outside it nothing is written; a mask tile on its edge (a 4-neighbour
	-- outside the mask or the box) is solid, so the cave's walls close at the polygon's edge, as at the box's.
	local mask
	if P.mask ~= nil then
		if type(P.mask) ~= "table" or #P.mask ~= h then
			fail(string.format("mask must be %d rows of %d characters", h, w))
		end
		mask = {}
		local any = false
		for y = 1, h do
			local row = P.mask[y]
			if type(row) ~= "string" or #row ~= w or row:find("[^01]") then
				fail(string.format("mask row %d must be %d characters of 0 and 1", y, w))
			end
			mask[y] = {}
			for x = 1, w do
				mask[y][x] = row:sub(x, x) == "1"
				any = any or mask[y][x]
			end
		end
		if not any then
			fail("the mask has no tile")
		end
	end
	local function inMask(x, y)
		return not mask or (y >= 1 and y <= h and x >= 1 and x <= w and mask[y][x])
	end
	-- an inner tile: in the mask, not on its edge or the box's
	local function inner(x, y)
		return x > 1 and y > 1 and x < w and y < h and inMask(x, y) and inMask(x - 1, y) and inMask(x + 1, y)
			and inMask(x, y - 1) and inMask(x, y + 1)
	end
	local masked = 0

	local ox, oy = 1000, 1000
	local tiles, count, walkable, region = {}, {}, 0, 0
	local filledRooms = 0
	-- the floor of the area first, then the floors above, then below
	-- off: the layer's place in the seed sequence; the grounds draw from groundSeed + off when it is given
	local layers = {{z = z, seed = seed, off = 0}}
	for k = 1, above do
		layers[#layers + 1] = {z = z - k, seed = floorsSeed + 7919 * k, off = 7919 * k}
	end
	for k = 1, below do
		layers[#layers + 1] = {z = z + k, seed = floorsSeed + 7919 * (above + k), off = 7919 * (above + k)}
	end
	for li, layer in ipairs(layers) do
		local lseed = layer.seed
		local field = N.field(lseed, {scale = scale, octaves = P.octaves or 4, persistence = 0.5})
		local band = {}
		for y = 1, h do
			band[y] = {}
			for x = 1, w do
				local v = field(x, y)
				local k = 1
				while k < #fams and v >= fams[k].upTo do
					k = k + 1
				end
				band[y][x] = k
			end
		end
		-- the cave smoothing: the last band is solid, the rest open; open cells keep their band. Automata start
		-- from random solid cells (the border solid) instead of the noise's last band.
		if smoothPasses > 0 and #fams > 1 then
			local solid = {}
			local startBase = N.seedBase(lseed + 31337)
			for y = 1, h do
				solid[y] = {}
				for x = 1, w do
					if algorithm == "automata" then
						solid[y][x] = x == 1 or y == 1 or x == w or y == h or N.lattice(startBase, x, y) < fill
					else
						solid[y][x] = band[y][x] == #fams
					end
					if mask and not inner(x, y) then
						solid[y][x] = true
					end
				end
			end
			N.smoothCave(solid, w, h, smoothPasses)
			for y = 1, h do
				for x = 1, w do
					if solid[y][x] then
						band[y][x] = #fams
					elseif band[y][x] == #fams then
						band[y][x] = #fams - 1
					end
				end
			end
		end
		-- the mask's edge and outside stay solid after the smoothing (and with no smoothing)
		if mask and #fams > 1 then
			for y = 1, h do
				for x = 1, w do
					if not inner(x, y) then
						band[y][x] = #fams
					end
				end
			end
		end
		if (minRoom > 0 or maxRoom > 0) and #fams > 1 then
			filledRooms = filledRooms + fillRooms(N, band, w, h, #fams, minRoom, maxRoom)
		end

		-- the ground of each tile by the family weights, drawn from a second lattice (the same seed, the same tiles)
		local gseed = groundSeed and (groundSeed + layer.off) or lseed
		local pickBase = N.seedBase(gseed + 104729)
		local secondBase = N.seedBase(gseed + 15485863)
		local blocked = {}
		for y = 1, h do
			blocked[y] = {}
			for x = 1, w do
				local fam = fams[band[y][x]]
				if second and band[y][x] < #fams and N.lattice(secondBase, y + 7717, x + 3089) * 100 < chance2 then
					fam = second
				end
				local id = pickGround(fam, N.lattice(pickBase, x, y))
				blocked[y][x] = not fam.walk or not inMask(x, y)
				if inMask(x, y) then
					tiles[#tiles + 1] = {x = ox + x - 1, y = oy + y - 1, z = layer.z, ground = id, items = {}}
					count[fam.name] = (count[fam.name] or 0) + 1
					if fam.walk and li == 1 then
						walkable = walkable + 1
					end
					if li == 1 then
						masked = masked + 1
					end
				end
			end
		end
		-- the largest walkable region (4-neighbour steps) of the floor of the area
		if li == 1 then
			local seen = {}
			for y = 1, h do
				for x = 1, w do
					if not blocked[y][x] and not seen[x .. ":" .. y] then
						local got, n = N.reach(blocked, w, h, x, y)
						for key in pairs(got) do
							seen[key] = true
						end
						if n > region then
							region = n
						end
					end
				end
			end
		end
	end

	local nt, ni = M.write(tiles)
	say(string.format("noise terrain: preset %s, %d x %d on floor %d, seed %d, scale %s, %d smoothing pass(es)",
		presetName, w, h, z, seed, tostring(scale), smoothPasses))
	if algorithm == "automata" or second or minRoom > 0 or maxRoom > 0 or floorsN > 1 then
		say(string.format("  cave options: %s%s, room sizes %d-%s (%d filled), %d floor(s) above, %d below", algorithm,
			algorithm == "automata" and string.format(" fill %.2f", fill) or "", minRoom,
			maxRoom > 0 and tostring(maxRoom) or "any", filledRooms, above, below))
	end
	if mask then
		say(string.format("  mask: %d of %d tiles per floor, the edge solid", masked, w * h))
	end
	for k, fam in ipairs(fams) do
		say(string.format("  %s up to %.2f: %d tiles%s", fam.name, k == #fams and 1 or fam.upTo, count[fam.name] or 0,
			fam.walk and "" or " (not walkable)"))
	end
	if second then
		say(string.format("  %s (ground2, %d%%): %d tiles", second.name, chance2, count[second.name] or 0))
	end
	say(string.format("%d tiles, %d walkable; the largest walkable region %d tiles", nt, walkable, region))
	say("Select the area and use Edit > Border Options > Borderize Selection for the border pieces.")
	return {tiles = nt, items = ni, walkable = walkable, region = region, counts = count, corner = {ox, oy, z},
		filledRooms = filledRooms, floors = floorsN, masked = mask and masked or nil}
end

-- ------------------------------------------------------------------ a compiled plan
-- the data file of one plan (gen_editor_scripts.py): {id, name, biome, origin, size, floors, level, tiles = "rows",
-- frame = "rows", notes = "text"}; a row: x y z ground item item ...
local function rowsOf(text, out, onlyZ)
	for line in (text or ""):gmatch("[^\n]+") do
		local v = {}
		for num in line:gmatch("%d+") do
			v[#v + 1] = tonumber(num)
		end
		if #v >= 4 and (not onlyZ or v[3] == onlyZ) then
			local items = {}
			for k = 5, #v do
				items[#items + 1] = v[k]
			end
			out[#out + 1] = {x = v[1], y = v[2], z = v[3], ground = v[4] > 0 and v[4] or nil, items = items}
		end
	end
	return out
end
M.rowsOf = rowsOf

local function plansList(dir)
	local ok, index = pcall(dofile, dir .. "index.lua")
	if not ok or type(index) ~= "table" then
		return "(no plans/index.lua)"
	end
	local names = {}
	for _, e in ipairs(index) do
		names[#names + 1] = e.id
	end
	return table.concat(names, ", ")
end

-- P: plan (id), floor (a z; nil: every floor), frame (true: the view frame of bare rock around it), plansDir,
--    limitTiles (tests)
function M.paint(P)
	logged = 0
	local dir = P.plansDir or "plans/"
	if not P.plan or P.plan == "" then
		fail("set plan = \"<id>\" at the top of the script; the plans: " .. plansList(dir))
	end
	local ok, data = pcall(dofile, dir .. P.plan .. ".lua")
	if not ok or type(data) ~= "table" then
		fail("no compiled plan " .. tostring(P.plan) .. "; the plans: " .. plansList(dir))
	end
	-- tiles per floor first: a plan too big for one run is painted floor by floor
	local all = rowsOf(data.tiles, {})
	if P.frame ~= false then
		rowsOf(data.frame, all)
	end
	local perZ, zs = {}, {}
	for _, t in ipairs(all) do
		if not perZ[t.z] then
			perZ[t.z] = 0
			zs[#zs + 1] = t.z
		end
		perZ[t.z] = perZ[t.z] + 1
	end
	table.sort(zs)
	local tiles = all
	if P.floor then
		tiles = {}
		for _, t in ipairs(all) do
			if t.z == P.floor then
				tiles[#tiles + 1] = t
			end
		end
		if #tiles == 0 then
			local list = {}
			for _, z in ipairs(zs) do
				list[#list + 1] = tostring(z)
			end
			fail(string.format("%s has no tiles on floor %d; its floors: %s", data.id, P.floor, table.concat(list, ", ")))
		end
	end
	local limit = P.limitTiles or M.LIMIT_TILES
	if #tiles > limit then
		local list = {}
		for _, z in ipairs(zs) do
			list[#list + 1] = string.format("z %d: %d tiles", z, perZ[z])
		end
		local hint = P.floor and "set frame = false" or "set floor = <z> and paint one floor per run"
		fail(string.format("%s has %d tiles (%s), the editor writes at most %d in one run: %s", data.id, #tiles,
			table.concat(list, ", "), limit, hint))
	end
	local nt, ni = M.write(tiles)
	local cx, cy, cz = M.corner(tiles)
	say(string.format("%s (%s): %d tiles, %d items%s%s", data.name or data.id, data.id, nt, ni,
		P.floor and (" on floor " .. P.floor) or "", P.frame ~= false and ", with the view frame" or ""))
	if data.origin then
		say(string.format("At its place on the server map: Destination X %d, Y %d, floor %d.", cx, cy, cz))
	end
	say("Not written (the editor's scripts cannot): spawns, NPCs, action ids of chests and portals, teleport targets,"
		.. " protection zones. The list: plans\\" .. data.id .. "-notes.txt")
	local k = 0
	for line in (data.notes or ""):gmatch("[^\n]+") do
		k = k + 1
		if k > 30 then
			say("  ... (the rest in the notes file)")
			break
		end
		say("  " .. line)
	end
	return {tiles = nt, items = ni, corner = {cx, cy, cz}, floors = zs}
end

return M
