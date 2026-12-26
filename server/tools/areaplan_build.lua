-- The area planner's bridge to the area generator (server/tools/area_planner.py; docs/MAP_GUIDE.md "Area planner").
-- Run from the server/ folder with LuaJIT or Lua 5.3:
--     luajit tools/areaplan_build.lua catalogue [pair24] [dark]   the biomes, materials and items a plan may use (JSON)
--     luajit tools/areaplan_build.lua materials [pair24] [dark]   the wall brushes, ground families and doors (JSON; buildings)
--     luajit tools/areaplan_build.lua build JOB.lua [pair24] [dark] the tile model of one compiled plan (lines below)
-- Each mode also takes clientpair=N (O860: the client pair the area is drawn for). From the Sky's pair on
-- (areagen_config.lua sky.pair, 97) the sky families, borders, pieces, walls and the theme sky_ruin join cfg and the
-- biomes sky_ruin, sky_hall and sky_rift join the catalogue; without it, or with a lower pair, nothing changes.
-- From the library realms' pair on (areagen_config.lua realms.pair, 98, O863) the realms parts join too, and the biomes
-- sky_heaven, sky_heaven_hall, hell_pit, hell_pit_cave and hell_hall.
-- From the library nature's pair on (areagen_config.lua nature.pair, 103, O880) the nature parts join alone, and the
-- biomes swamp_bog, swamp_bog_cave, lava_field and lava_field_cave.
-- From the sky island kit's pair on (areagen_config.lua skykit.pair, 104, O885) the kit parts join (A.mergeKit), the
-- biomes sky_isle and sky_isle_cave, and the themes sky_ruin and sky_heaven come with the kit overlay (A.themeFor).
-- From the void lips' pair on (areagen_config.lua voidlip.pair, 107, O906) a sky floor over the void lays its lip set
-- (A.mergeVoidLip) in place of the O857 face.
--
-- A plan never holds an item id. Every id comes from our own tables, read here:
--   data/scripts/chaos/areagen_config.lua   families, border pieces, walls, themes, hole / ladder / portal
--   data/lib/chaos_dark_tiles.lua           the dark tile set (names -> ids; with "dark")
--   data/lib/chaos_theme_items.lua          the swamp, acid, lava and water grounds of pair 24 (with "pair24")
--   data/items/art_items.csv                the pack grounds, their border pieces and the trees (forest, ice)
--   data/scripts/chaos/rift_config.lua      the chest (chest.itemId)
-- A biome is one of our areagen themes, sometimes with other families of those tables (BIOMES below).
--
-- build prints the lines of tools/areagen_dump.lua (A, F, T, L, R, Q, X, C) and one last line
--   J {json}   allowed ids, the family of every ground id, the border rules and piece sets, the chest id, the view frame's ground
-- The job file is written by area_planner.py: return {def = {...}, biome = name, decor = mult, light = mult}.
dofile("data/scripts/chaos/areagen_core.lua")
dofile("data/lib/chaos_dark_tiles.lua")
local A = ChaosAreaGenCore
local cfg = dofile("data/scripts/chaos/areagen_config.lua")
local riftCfg = dofile("data/scripts/chaos/rift_config.lua")
local floor = math.floor

-- Library use (the map editor's script pack, tools/editor_scripts/cinders_editor.lua): set the global
-- AREAPLAN_LIB = {pair24 = bool, dark = bool} before dofile; the file then returns its tables (end of "biomes") and
-- prints nothing. The map editor runs Lua 5.1 without arg.
local lib = AREAPLAN_LIB
local mode = lib and "lib" or arg[1]
local flags = {}
if lib then
	flags.pair24 = lib.pair24 and true or nil
	flags.dark = lib.dark and true or nil
else
	for k = 2, #arg do
		flags[arg[k]] = true
		local cp = tostring(arg[k]):match("^clientpair=(%d+)$")
		if cp then
			flags.clientPair = tonumber(cp)
		end
	end
end
local dark = flags.dark or false
local pair24 = flags.pair24 or false
local opts = {dark = dark, darkIds = ChaosDarkTiles.ids, clientPair = flags.clientPair}

-- ------------------------------------------------------------------ our other tables
local function readFile(path)
	local f = io.open(path, "r")
	if not f then
		return nil
	end
	local s = f:read("*a")
	f:close()
	return s
end

-- data/items/art_items.csv: key -> {id, kind, piece, family}
local function csvFields(line)
	local out, cur, q, k = {}, {}, false, 1
	while k <= #line do
		local c = line:sub(k, k)
		if q then
			if c == '"' and line:sub(k + 1, k + 1) == '"' then
				cur[#cur + 1] = '"'
				k = k + 1
			elseif c == '"' then
				q = false
			else
				cur[#cur + 1] = c
			end
		elseif c == '"' then
			q = true
		elseif c == "," then
			out[#out + 1] = table.concat(cur)
			cur = {}
		else
			cur[#cur + 1] = c
		end
		k = k + 1
	end
	out[#out + 1] = table.concat(cur)
	return out
end

local pack = {}
do
	local text = readFile("data/items/art_items.csv") or ""
	local head
	for line in text:gmatch("[^\r\n]+") do
		local f = csvFields(line)
		if not head then
			head = {}
			for k, v in ipairs(f) do
				head[v] = k
			end
		else
			local extra = f[head.extra] or ""
			pack[f[head.key]] = {id = tonumber(f[head.server_id]), kind = f[head.kind], piece = extra:match("piece=([%w_]+)"),
				family = extra:match("family=([%w_]+)")}
		end
	end
end

local themeItems = {}
do
	local ok, t = pcall(dofile, "data/lib/chaos_theme_items.lua")
	themeItems = ok and t or {}
end

-- ------------------------------------------------------------------ extra families (ids from the tables above)
-- the 12 pieces of a border set in the generator's names from a table of our naming
local function piecesFrom(get)
	return {n = get("n"), e = get("e"), s = get("s"), w = get("w"),
		cnw = get("outer_nw"), cne = get("outer_ne"), csw = get("outer_sw"), cse = get("outer_se"),
		dnw = get("inner_nw"), dne = get("inner_ne"), dsw = get("inner_sw"), dse = get("inner_se")}
end

-- pair 24 grounds: swamp (walkable), acid, lava, water (blocking)
local P24 = {swamp = {z = 3100, walk = true}, acid = {z = 3200, walk = false}, lava = {z = 3300, walk = false},
	water = {z = 3400, walk = false}}
local function addPair24()
	for name, d in pairs(P24) do
		local g = themeItems.grounds and themeItems.grounds[name]
		if g and g.ground then
			local fam = "p24_" .. name
			cfg.families[fam] = {z = d.z, grounds = {{g.ground, 1}}, walk = d.walk}
			cfg.pieces[fam] = piecesFrom(function(p) return g[p] end)
			cfg.borders[fam] = {["*"] = fam}
		end
	end
end

-- pack grounds (key ground_<name>, pieces border_<name>_<n|nw|in_nw ...>)
local PACK = {loam = 3500, dense_grass = 3600, fresh_snow = 3600, dry_grass = 3620, meadow_grass = 3650,
	lush_grass = 3700}
local packPiece = {outer_nw = "nw", outer_ne = "ne", outer_sw = "sw", outer_se = "se", inner_nw = "in_nw",
	inner_ne = "in_ne", inner_sw = "in_sw", inner_se = "in_se"}
local function addPack()
	for name, z in pairs(PACK) do
		local g = pack["ground_" .. name]
		if g and g.id then
			local fam = "pk_" .. name
			cfg.families[fam] = {z = z, grounds = {{g.id, 1}}}
			cfg.pieces[fam] = piecesFrom(function(p)
				local e = pack["border_" .. name .. "_" .. (packPiece[p] or p)]
				return e and e.id
			end)
			cfg.borders[fam] = {["*"] = fam}
		end
	end
end
addPack()

-- stock grounds of the 10.98 pair with their border pieces (the planner's own catalogue; pieces named like the
-- generator's sets, checked on renders of each piece: n = the higher ground lies north, c.. = that corner only,
-- d.. = two sides and the corner). Snow over ice and rock, ice over rock, grass over dirt (docs/MAP_GUIDE.md rule 2).
local function set12(first)
	return {n = first, e = first + 1, s = first + 2, w = first + 3, cnw = first + 4, cne = first + 5, csw = first + 6,
		cse = first + 7, dnw = first + 8, dne = first + 9, dsw = first + 10, dse = first + 11}
end
local function addStock()
	local snow = {{670, 8}}
	for _, id in ipairs({6580, 6587, 6588, 6589, 6590, 6591, 6592, 6593, 6594, 6595, 6597, 6602, 6603, 6604, 6605, 6606,
		6607, 6608}) do
		snow[#snow + 1] = {id, 2}
	end
	for _, id in ipairs({6581, 6583, 6584, 6596, 6598, 6599, 6600, 6601}) do
		snow[#snow + 1] = {id, 1}
	end
	cfg.families.st_snow = {z = 3650, grounds = snow}
	cfg.families.st_ice = {z = 3550, grounds = {{671, 4}, {6683, 1}, {6684, 1}, {6685, 1}, {6686, 1}}}
	-- the light grass family (106 is a darker grass that does not blend with it)
	local grass = {{4526, 6}}
	for id = 4527, 4541 do
		grass[#grass + 1] = {id, 1}
	end
	cfg.families.st_grass = {z = 3600, grounds = grass}
	cfg.families.st_dirt = {z = 3450, grounds = {{103, 1}}}
	cfg.pieces.st_snow = set12(4737)
	cfg.pieces.st_ice = set12(6695)
	cfg.pieces.st_grass = set12(4542)
	cfg.borders.st_snow = {["*"] = "st_snow"}
	cfg.borders.st_ice = {["*"] = "st_ice"}
	cfg.borders.st_grass = {["*"] = "st_grass"}
	-- the towns' own tiles (a town building, as the Halls of Services of 2026-10-15 were): Cinderhold's temple floor (white
	-- marble) and its grey stone walls; pieces as the live map uses them (pole = the north-west corner, corner = the
	-- south-east one, see areagen_core.lua A.wallPiece)
	cfg.families.st_white_marble = {z = 1, grounds = {{406, 1}}, indoor = true}
	cfg.walls.st_stone = {horizontal = {{1050, 1}}, vertical = {{1049, 1}}, corner = {{1053, 1}}, pole = {{1051, 1}}}
	-- the planner's buildings (area_plan_buildings.py, server/README.md "Buildings in the planner (O515)"): the stock door
	-- items that open for everybody (a "closed door" with no "It is locked." text in items.xml, and its "open door"),
	-- one pair per wall direction: v stands in a wall that runs north-south (the west and east sides of a building), h in a
	-- wall that runs east-west. The ids are the stock door table's; which of the two pairs is drawn across and which
	-- along a wall is NOT verified on the pair (check-kits prints them for a look)
	cfg.doors = {wood = {v = {closed = 1210, open = 1211}, h = {closed = 1213, open = 1214}}}
end
addStock()

-- the harvest kit of pair 33 (data/lib/chaos_pack33_kit.lua, server/tools/install_pack33_items.py): five farmland
-- grounds and two crypt grounds of 9 variants, their border sets (the kit's N, E, S, W sides, its NE.. corner nubs as
-- c.. and its IN_NE.. pieces as d..: two sides and the corner) and the crypt brick walls. Used by the biomes harvest
-- and harvest_crypt (the Haunted Harvest, server/README.md "Haunted Harvest"); the ids exist in the game only while
-- ChaosHarvestArt.PAIR33 is on, so install_content_areas.py places those plans only then.
local kit = {}
do
	local ok, t = pcall(dofile, "data/lib/chaos_pack33_kit.lua")
	kit = ok and type(t) == "table" and t.items or {}
end
local function kitId(key)
	local e = kit[key]
	return e and e.id
end
local KIT_GROUNDS = {k_grass = {"autumn_grass", 3700}, k_grave = {"grave_grass", 3750}, k_soil = {"tilled_soil", 3420},
	k_stubble = {"corn_stubble", 3440}, k_mud = {"mud_road", 3400}, k_flag = {"crypt_flagstones", 1500},
	k_bone = {"bone_dust", 1550}}
local KIT_SETS = {k_grass_mud = "autumn_grass_on_mud_road", k_grass_soil = "autumn_grass_on_tilled_soil",
	k_grave_mud = "grave_grass_on_mud_road", k_bone_flag = "bone_dust_on_crypt_flagstones"}
local kitPiece = {outer_nw = "nw", outer_ne = "ne", outer_sw = "sw", outer_se = "se", inner_nw = "in_nw",
	inner_ne = "in_ne", inner_sw = "in_sw", inner_se = "in_se"}
local function addKit()
	for fam, d in pairs(KIT_GROUNDS) do
		local rows = {}
		for n = 1, 9 do
			local id = kitId(d[1] .. "_" .. n)
			if id then
				rows[#rows + 1] = {id, n == 1 and 6 or 1}
			end
		end
		if #rows > 0 then
			cfg.families[fam] = {z = d[2], grounds = rows, indoor = (fam == "k_flag" or fam == "k_bone") or nil}
		end
	end
	for set, prefix in pairs(KIT_SETS) do
		cfg.pieces[set] = piecesFrom(function(p)
			return kitId(prefix .. "_" .. (kitPiece[p] or p))
		end)
	end
	cfg.borders.k_grass = {k_mud = "k_grass_mud", ["*"] = "k_grass_soil"}
	cfg.borders.k_grave = {["*"] = "k_grave_mud"}
	cfg.borders.k_bone = {["*"] = "k_bone_flag"}
	local function w(h, broken)
		return {{kitId(h), 6}, {kitId(broken), 1}}
	end
	cfg.walls.k_brick = {horizontal = w("crypt_brick_h", "crypt_brick_broken_h"),
		vertical = w("crypt_brick_v", "crypt_brick_broken_v"), corner = {{kitId("crypt_brick_corner"), 1}},
		pole = {{kitId("crypt_brick_post"), 1}}}
end
if kitId("autumn_grass_1") then
	addKit()
end
-- "kit:a,b:3,c" stands for kit keys with weights (default 1)
local function kitRows(spec)
	local out = {}
	for part in spec:gmatch("[^,]+") do
		local key, wt = part:match("^([%w_]+):?(%d*)$")
		local id = kitId(key)
		assert(id, "unknown kit key " .. tostring(key))
		out[#out + 1] = {id, tonumber(wt) or 1}
	end
	return out
end

local function ids(list)
	local rows = {}
	for _, id in ipairs(list) do
		rows[#rows + 1] = {id, 1}
	end
	return rows
end

if pair24 then
	addPair24()
end

local function trees(families)
	local rows, want = {}, {}
	for _, f in ipairs(families) do
		want[f] = true
	end
	local keys = {}
	for key, e in pairs(pack) do
		if e.kind == "tree" and want[e.family] and e.id then
			keys[#keys + 1] = key
		end
	end
	table.sort(keys)
	for _, key in ipairs(keys) do
		rows[#rows + 1] = {pack[key].id, 1}
	end
	return rows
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

local function rowsOf(theme, key)
	local t = cfg.themes[theme]
	return copy(t[key] and t[key].items or t[key] or {})
end

-- ------------------------------------------------------------------ biomes
-- kind: the generator's layout kind (cave and waste: rock around the floor; dungeon: walls). theme: the areagen theme
-- it starts from. override: keys replaced in that theme (and dropped from its dark part). pair24: keys replaced when
-- the pair 24 switch is on (fallback otherwise). needs: what must be installed for the ids to exist.
local BIOMES = {
	cave = {kind = "cave", theme = "emberdeep", z = 9, light = "dim",
		desc = "earth cave: dirt walls, mud and lava-crack patches, small lava pools, glowing mushrooms"},
	lava = {kind = "cave", theme = "cinderfall", z = 10, light = "normal",
		desc = "lava cave: grey rock floor and basalt, lava cracks, lava pools, mountain walls",
		override = {pools = {{family = "lava", share = 0.05, radius = {2, 4}}}},
		pair24 = {pools = {{family = "lava", share = 0.04, radius = {2, 4}}, {family = "p24_lava", share = 0.015,
			radius = {2, 3}}}}},
	waste = {kind = "waste", theme = "cinderfall", z = 7, light = "normal",
		desc = "open waste under the sky: rock floor, basalt fields, lava cracks and pools, cliffs, dead trees"},
	swamp = {kind = "cave", theme = "emberdeep", z = 8, light = "dim",
		desc = "sunken swamp: cave floor with wide mud (pair 24: swamp ground, water and acid pools), swamp trees",
		override = {patches = {{family = "mud", share = 0.16, radius = {2, 4}}}, pools = {},
			obstacles = {share = 0.02, items = "trees:swamp,dead"},
			lights = {per100 = 2, spacing = 6, items = "ids:17750,17751,17749"}},
		pair24 = {patches = {{family = "p24_swamp", share = 0.14, radius = {2, 4}}, {family = "mud", share = 0.05,
			radius = {2, 3}}}, pools = {{family = "p24_water", share = 0.03, radius = {2, 3}},
			{family = "p24_acid", share = 0.008, radius = {1, 2}}}}},
	-- the open-air swamp (pair 24 swamp ground as the floor; stock grass and mud without pair 24)
	marsh = {kind = "waste", theme = "cinderfall", z = 7, light = "dim",
		desc = "open marsh under the sky: green swamp ground with grass and mud, water and acid pools, swamp trees, reeds",
		override = {floor = "st_grass", rock = "mountain",
			patches = {{family = "mud", share = 0.12, radius = {2, 4}}}, pools = {},
			obstacles = {share = 0.035, items = "trees:swamp,dead"},
			decor = {share = 0.12, scatter = "ids:6216,6217,6218,6219,10738,10739,3610,3611,3613,6226,6227",
				clusters = {{per1000 = 6, size = {3, 5}, radius = 2, items = "ids:6216,6217,6218,6219,6228"}}},
			lights = {per100 = 1, spacing = 8, items = "ids:17750,17751,17749"}},
		pair24 = {floor = "p24_swamp", patches = {{family = "st_grass", share = 0.10, radius = {2, 4}}, {family = "mud",
			share = 0.04, radius = {2, 3}}}, pools = {{family = "p24_water", share = 0.04, radius = {2, 4}},
			{family = "p24_acid", share = 0.01, radius = {1, 2}}}},
		-- the rock around the floor and the view frame become a thicket: the floor's ground under trees and bushes, all
		-- blocking, green ones only (ground: the theme's floor unless named)
		thicket = {items = {"ids:2700,2701,2702,2703,2707,2708,2712,2767,2785,36252"}}},
	crypt = {kind = "dungeon", theme = "ossuary", z = 9, light = "dim",
		desc = "crypt: rooms of slate, marble and flagstone in old stone walls, rubble, bones, coffins and shelves"},
	vault = {kind = "dungeon", theme = "vault", z = 9, light = "normal",
		desc = "vault: dark stone halls with flagstone, slate and tile rooms and a marble boss room"},
	catacomb = {kind = "dungeon", theme = "rift_crypt", z = 10, light = "dim",
		desc = "catacombs: crypt sand corridors, slate and flagstone rooms, ruin walls"},
	-- one floor for every room (owner 2026-11-14, Hollow Crypt: "chao errado"): the catacomb's room floors alternate slate,
	-- flagstone and slate, so a crypt of five rooms had two light grey rooms among dark ones; here every room is slate
	-- and only the boss room stays marble
	-- owner 2026-11-14 again: "tire esses floors e coloque uns normais. tipo de terra": the round crypt cobbles of the
	-- corridors and the slate of the rooms gave way to plain stock dirt (103) everywhere but the marble boss room
	catacomb_earth = {kind = "dungeon", theme = "rift_crypt", z = 10, light = "dim",
		desc = "catacombs of plain dirt: dirt corridors and rooms (marble boss room), ruin walls",
		override = {floor = "st_dirt", roomFloors = {"st_dirt"}, mixedFloors = {"st_dirt"}}},
	hall = {kind = "dungeon", theme = "rift_hall", z = 9, light = "normal",
		desc = "black marble halls in dark stone walls"},
	-- a town building (the Halls of Services of 2026-10-15 used it; none now): not a dungeon: no clutter, no pillars
	townhall = {kind = "dungeon", theme = "rift_hall", z = 7, light = "bright",
		desc = "town hall: white marble floor in grey stone walls, as the temples of the towns; no clutter",
		override = {floor = "st_white_marble", wall = "st_stone", roomFloors = {"st_white_marble"},
			bossFloor = "st_white_marble", mixedFloors = {"st_white_marble"}, patches = {}, pools = {},
			decor = {share = 0, scatter = {}, clusters = {}}, obstacles = {share = 0, items = {}},
			props = {per100 = 0, spacing = 3, items = {}}, lights = {per100 = 0, spacing = 6, items = "ids:1484"}}},
	abyss = {kind = "cave", theme = "rift_abyss", z = 11, light = "dark",
		desc = "eldritch waste or cave of rift floor"},
	sanctum = {kind = "cave", theme = "rift_sanctum", z = 9, light = "dim",
		desc = "blighted cave with mud and cracks (dark set: wet and mossy rock, moss, glowcaps)"},
	-- forest and ice of stock grounds (no install step needed); the pack versions need the packitems step
	forest = {kind = "waste", theme = "cinderfall", z = 7, light = "normal",
		desc = "forest glade: grass (16 stock ids) with dirt patches, trees, bushes and tufts, cliffs",
		override = {floor = "st_grass", rock = "mountain",
			patches = {{family = "st_dirt", share = 0.05, radius = {2, 3}}},
			pools = {}, obstacles = {share = 0.05, items = "ids:2700,2701,2702,2703,2704,2706,2707,2708,2711,2712,2722,2767,2785"},
			decor = {share = 0.12, scatter = "ids:6216,6217,6218,6219,10738,10739,3610,3611,3613,6226,6227",
				clusters = {{per1000 = 6, size = {3, 5}, radius = 2, items = "ids:6216,6217,6218,6219,6228"}}},
			lights = {per100 = 0.2, spacing = 12, items = "theme:cinderfall:lights"}}},
	ice = {kind = "waste", theme = "cinderfall", z = 7, light = "normal",
		desc = "snow field: 27 stock snow grounds with ice sheets and grey rock, snowy trees and stones, cliffs",
		override = {floor = "st_snow", rock = "mountain",
			patches = {{family = "st_ice", share = 0.09, radius = {2, 4}}, {family = "rockfloor", share = 0.03,
				radius = {1, 3}}},
			pools = {}, obstacles = {share = 0.025, items = "ids:2697,7020,7021,7022,2698,6999,7000,7002,6707,6708"},
			decor = {share = 0.07, scatter = "ids:6715,6716,6717,6718,7001,7003",
				clusters = {{per1000 = 4, size = {2, 4}, radius = 1, items = "ids:6715,6716,6717"}}},
			lights = {per100 = 0.3, spacing = 10, items = "theme:cinderfall:lights"}}},
	forest_pack = {kind = "waste", theme = "cinderfall", z = 7, light = "normal", needs = "pack items (install step packitems)",
		desc = "forest glade of the pack grounds: dense grass with lush and meadow grass and loam, pack trees, stones, cliffs",
		override = {floor = "pk_dense_grass", rock = "mountain",
			patches = {{family = "pk_lush_grass", share = 0.10, radius = {2, 4}}, {family = "pk_meadow_grass", share = 0.07,
				radius = {2, 4}}, {family = "pk_loam", share = 0.04, radius = {2, 3}}},
			pools = {}, obstacles = {share = 0.05, items = "trees:broadleaf,conifer,fruit"},
			lights = {per100 = 0.3, spacing = 10, items = "theme:cinderfall:lights"}}},
	-- the Haunted Harvest (pair 33 kit, server/README.md "Haunted Harvest"): a cursed farmland at night and its crypts
	harvest = {kind = "waste", theme = "cinderfall", z = 7, light = "dim",
		needs = "the pair 33 kit (install step pack33items; ChaosHarvestArt.PAIR33)",
		desc = "haunted farmland at night: autumn grass, tilled fields, corn stubble, mud roads and grave grass, corn, pumpkins, dead trees, scarecrows, tombstones, jack-o'-lanterns",
		override = {floor = "k_grass", rock = "mountain",
			patches = {{family = "k_soil", share = 0.10, radius = {3, 6}}, {family = "k_stubble", share = 0.07,
				radius = {3, 5}}, {family = "k_mud", share = 0.04, radius = {2, 3}}, {family = "k_grave", share = 0.04,
				radius = {2, 4}}},
			pools = {},
			obstacles = {share = 0.025, items = "kit:corn_tall:4,corn_clump:3,corn_single:2,corn_broken:2,dead_tree_small:2,birch_bare:2,hay_bale:2,hay_bale_stack:1,scarecrow:1,pumpkin_big:2,pumpkin_rotten:2,pumpkin_stack:1,tombstone_round:1,tombstone_cross:1,tombstone_cracked:1,wheelbarrow:1,apple_barrel:1,signpost_crooked:1"},
			decor = {share = 0.13, scatter = "kit:leaves_orange:4,leaves_red:4,straw_scatter:3,puddle_moon:1,bones_small:1,fog_patch_1:2,fog_patch_2:2,vine_decal_1:1,vine_decal_2:1,pumpkin_small:2",
				clusters = {{per1000 = 6, size = {3, 5}, radius = 2, items = "kit:leaves_orange:2,leaves_red:2,straw_scatter:2,pumpkin_small:1"},
					{per1000 = 3, size = {2, 4}, radius = 2, items = "kit:fog_patch_1:1,fog_patch_2:1,bones_small:1"}}},
			lights = {per100 = 1.4, spacing = 7, items = "kit:jack_lantern_grin:2,jack_lantern_scary:2,jack_lantern_cute:1,lantern_post:2"}}},
	harvest_crypt = {kind = "dungeon", theme = "rift_crypt", z = 8, light = "dark",
		needs = "the pair 33 kit (install step pack33items; ChaosHarvestArt.PAIR33)",
		desc = "the harvest catacombs: crypt flagstone halls with bone dust in crypt brick walls, urns, bones, skull niches",
		override = {floor = "k_flag", wall = "k_brick", roomFloors = {"k_flag", "k_flag", "k_bone"}, bossFloor = "k_bone",
			mixedFloors = {"k_flag", "k_bone"},
			patches = {{family = "k_bone", share = 0.06, radius = {2, 3}}}, pools = {},
			decor = {share = 0.12, scatter = "kit:bone_fragments:3,skull_rubble:2,puddle_crypt:1,candle_drips:2,rat_droppings:2,bones_small:2,cobweb_sheet:1",
				clusters = {{per1000 = 6, size = {3, 5}, radius = 1, items = "kit:bone_fragments:2,skull_rubble:2,bones_small:1"}}},
			obstacles = {share = 0.008, items = "kit:urn_large:2,urn_cluster:2,skull_pile:1,rat_skeleton_a:1,rat_skeleton_b:1"},
			lights = {per100 = 3.5, spacing = 5, items = "kit:skull_candle_niche:2,black_candles:2"},
			props = {per100 = 2, spacing = 3, items = "kit:urn_large:2,urn_cluster:2,skull_pile:1,hanging_chains:1,rat_skeleton_a:1"}}},
	ice_pack = {kind = "waste", theme = "cinderfall", z = 7, light = "normal", needs = "pack items (install step packitems)",
		desc = "snow field of the pack grounds: fresh snow with grey rock patches, frost trees and stones, cliffs",
		override = {floor = "pk_fresh_snow", rock = "mountain",
			patches = {{family = "rockfloor", share = 0.06, radius = {2, 4}}}, pools = {},
			obstacles = {share = 0.02, items = "trees:frost"},
			lights = {per100 = 0.3, spacing = 10, items = "theme:cinderfall:lights"}}}
}

-- the ruined heaven of the Sky continent (O857, O860): only from the client pair of cfg.sky on. Its parts join cfg here
-- (as areagen_core.lua skyPart does for a def of the theme); a lower pair or none leaves cfg and BIOMES as they were.
if cfg.sky and (flags.clientPair or 0) >= cfg.sky.pair then
	for _, part in ipairs({"families", "borders", "pieces", "walls", "themes"}) do
		for name, d in pairs(cfg.sky[part]) do
			if not cfg[part][name] then
				cfg[part][name] = d
			end
		end
	end
	local needs = "client pair " .. cfg.sky.pair .. " (install step ruinedheaven)"
	BIOMES.sky_ruin = {kind = "waste", theme = "sky_ruin", z = 7, light = "normal", needs = needs,
		desc = "ruined heaven under the sky: cracked sky marble over the void, blood, rot, ash and sickly cloud, broken pillars and angels"}
	BIOMES.sky_hall = {kind = "dungeon", theme = "sky_ruin", z = 8, light = "dim", needs = needs,
		desc = "fallen halls of heaven: marble rooms in bloodied marble walls, blood-soaked and rotting floors"}
	BIOMES.sky_rift = {kind = "cave", theme = "sky_ruin", z = 8, light = "dim", needs = needs,
		desc = "torn heaven: ash and cloud over cracked marble with the void all round",
		override = {patches = {{family = "sky_ash", share = 0.10, radius = {2, 4}}, {family = "sky_cloud", share = 0.08,
			radius = {2, 4}}, {family = "sky_blood", share = 0.04, radius = {2, 3}}}}}
end

-- the Sky and Hell of the owner's sprite library (O863): only from the client pair of cfg.realms on. The sky parts and the
-- realms parts join cfg here (as areagen_core.lua skyPart does for a def of a realms theme); a lower pair or none leaves
-- cfg and BIOMES as they were, so the catalogue of pair 97 keeps its biomes and bytes.
if cfg.realms and cfg.sky and (flags.clientPair or 0) >= math.max(cfg.realms.pair, cfg.sky.pair) then
	for _, P in ipairs({cfg.sky, cfg.realms}) do
		for _, part in ipairs({"families", "borders", "pieces", "walls", "themes"}) do
			for name, d in pairs(P[part] or {}) do
				if not cfg[part][name] then
					cfg[part][name] = d
				end
			end
		end
	end
	local needs = "client pair " .. cfg.realms.pair .. " (install steps ruinedheaven and libraryrealms)"
	BIOMES.sky_heaven = {kind = "waste", theme = "sky_heaven", z = 7, light = "bright", needs = needs,
		desc = "heaven over the void: misted marble, the temple's gold filigree, holy mosaic, cloud stone, columns and banners"}
	BIOMES.sky_heaven_hall = {kind = "dungeon", theme = "sky_heaven", z = 8, light = "normal", needs = needs,
		desc = "halls of heaven: marble rooms in the walls of heaven, gold and holy floors, fountains and reliefs"}
	BIOMES.hell_pit = {kind = "waste", theme = "hell_pit", z = 10, light = "dim", needs = needs,
		desc = "hell: lava cobble round a lava sea, cracked rock, bone, gore and thorns, dead trees, tombs and pyres"}
	BIOMES.hell_pit_cave = {kind = "cave", theme = "hell_pit", z = 11, light = "dim", needs = needs,
		desc = "hell's caverns: lava cobble and obsidian between lava, bones, skull piles, flames"}
	BIOMES.hell_hall = {kind = "dungeon", theme = "hell_pit", z = 11, light = "dim", needs = needs,
		desc = "hell's halls: dark stone rooms on lava cobble and obsidian, coffins, a blood altar and the demon seal"}
end

-- the swamp, water, lava and fire of the owner's sprite library (O880): only from the client pair of cfg.nature on. The
-- nature parts alone join cfg here (as areagen_core.lua skyPart does for a def of a nature theme); a lower pair or none
-- leaves cfg and BIOMES as they were.
if cfg.nature and (flags.clientPair or 0) >= cfg.nature.pair then
	for _, part in ipairs({"families", "borders", "pieces", "walls", "themes"}) do
		for name, d in pairs(cfg.nature[part] or {}) do
			if not cfg[part][name] then
				cfg[part][name] = d
			end
		end
	end
	local needs = "client pair " .. cfg.nature.pair .. " (install steps librarynature and naturewire)"
	BIOMES.swamp_bog = {kind = "waste", theme = "swamp_bog", z = 7, light = "dim", needs = needs,
		desc = "a bog round black water: moss with roots, sandy mud, slime, green water and lily pads, vines and braziers"}
	BIOMES.swamp_bog_cave = {kind = "cave", theme = "swamp_bog", z = 9, light = "dark", needs = needs,
		desc = "drowned caverns: bog and moss between black water, slime and bog water, flames on the banks"}
	BIOMES.lava_field = {kind = "waste", theme = "lava_field", z = 8, light = "dim", needs = needs,
		desc = "a lava field: ember crust round molten lava, magma crust, ash and ember rock, lava falls, braziers"}
	BIOMES.lava_field_cave = {kind = "cave", theme = "lava_field", z = 11, light = "dim", needs = needs,
		desc = "lava caverns: crust and cooled lava between lava, red lava pools, crust slabs and open flames"}
end

-- a set of realms drawn by code joins cfg only from its own client pair on, alone, like the nature parts; returns what its biomes need
local function joinRealms(set)
	if not set or (flags.clientPair or 0) < set.pair then
		return nil
	end
	for _, part in ipairs({"families", "borders", "pieces", "walls", "themes"}) do
		for name, d in pairs(set[part] or {}) do
			if not cfg[part][name] then
				cfg[part][name] = d
			end
		end
	end
	return "client pair " .. set.pair .. " (install step forgeobjects)"
end

-- the abyss and the astral heaven (O1121)
local needs = joinRealms(cfg.tworealms)
if needs then
	BIOMES.burning_abyss = {kind = "waste", theme = "burning_abyss", z = 10, light = "dim", needs = needs,
		desc = "the abyss: basalt round a sea of magma, living flesh with egg sacs, the ice of the drowned, spikes, ribs and braziers"}
	BIOMES.burning_abyss_cave = {kind = "cave", theme = "burning_abyss", z = 11, light = "dim", needs = needs,
		desc = "caverns of the abyss: basalt and embers between magma, flesh on the floor, gibbets and skulls"}
	BIOMES.burning_abyss_hall = {kind = "dungeon", theme = "burning_abyss", z = 11, light = "dim", needs = needs,
		desc = "halls of the abyss: rooms of basalt and furnace grate in walls of black glass, idols and vents"}
	BIOMES.astral_heaven = {kind = "waste", theme = "astral_heaven", z = 7, light = "bright", needs = needs,
		desc = "the astral heaven: marble islands over the starry night, heaped cloud, columns, angels and crystals"}
	BIOMES.astral_heaven_cave = {kind = "cave", theme = "astral_heaven", z = 8, light = "normal", needs = needs,
		desc = "broken islands of the astral heaven: marble and cloud with the night all round"}
	BIOMES.astral_heaven_hall = {kind = "dungeon", theme = "astral_heaven", z = 8, light = "normal", needs = needs,
		desc = "halls of the astral heaven: marble and cloud rooms in white walls with gold, fountains, thrones and harps"}
end

-- the land of rot and the blighted crypt (O1170)
needs = joinRealms(cfg.rotrealms)
if needs then
	BIOMES.rot_land = {kind = "waste", theme = "rot_land", z = 10, light = "dim", needs = needs,
		desc = "the land of rot: dead meat and grey rock by a sea of blood, rib cages with a heart, sores, mouths in the ground"}
	BIOMES.rot_land_cave = {kind = "cave", theme = "rot_land", z = 11, light = "dim", needs = needs,
		desc = "caverns of the land of rot: meat and grey rock between pools of blood, husks, tusks and eye stalks"}
	BIOMES.rot_land_hall = {kind = "dungeon", theme = "rot_land", z = 11, light = "dim", needs = needs,
		desc = "halls of the land of rot: rooms of meat and rock in walls of boulders"}
	BIOMES.blight_crypt = {kind = "waste", theme = "blight_crypt", z = 10, light = "dim", needs = needs,
		desc = "the blighted crypt: green slabs and paving round seething acid, leaf mats, watching blooms, acid lanterns"}
	BIOMES.blight_crypt_cave = {kind = "cave", theme = "blight_crypt", z = 11, light = "dim", needs = needs,
		desc = "sunken ways of the blighted crypt: slabs and leaf mats with acid all round"}
	BIOMES.blight_crypt_hall = {kind = "dungeon", theme = "blight_crypt", z = 11, light = "dim", needs = needs,
		desc = "halls of the blighted crypt: rooms of slabs and paving in carved walls, broken pillars, acid pools"}
end

-- the sky island kit (O885): only from the client pair of cfg.skykit on. The sky parts and the kit parts join cfg (as
-- areagen_core.lua skyPart does for a def of sky_isle), the O857 / O863 floors get the kit's cloud rim over the kit void,
-- and planTheme takes sky_ruin / sky_heaven with their kit overlay; a lower pair or none leaves cfg and BIOMES as they were.
if cfg.skykit and cfg.sky and (flags.clientPair or 0) >= cfg.skykit.pair then
	A.mergeKit(cfg)
	local needs = "client pair " .. cfg.skykit.pair .. " (install steps ruinedheaven, skykit and skykitwire)"
	BIOMES.sky_isle = {kind = "waste", theme = "sky_isle", z = 7, light = "normal", needs = needs,
		desc = "a sky isle of the ruined heaven: ashen marble terrace under a cloud rim, withered grass, dead olive floor, broken columns, toppled statues, burnt trees, cloud rafts at the edge"}
	BIOMES.sky_isle_cave = {kind = "cave", theme = "sky_isle", z = 8, light = "dim", needs = needs,
		desc = "the broken undercroft of a sky isle: marble and cloud between the dusk void, ruined steps and cracked statues"}
	BIOMES.sky_valley = {kind = "waste", theme = "sky_valley", z = 7, light = "normal", needs = needs,
		desc = "a sky isle of white marble with gold: heaven marble, temple filigree and radiant gold, gold rubble and piles, banners, the sun idol, the obelisk, reliefs and the halo, a touch of blood"}
end

-- the void lips (O906): from their pair on every sky floor over the void lays its own lip set (A.mergeVoidLip); below it
-- cfg keeps the O857 face, so every plan compiled for an older pair keeps its bytes
if cfg.voidlip and (flags.clientPair or 0) >= cfg.voidlip.pair then
	A.mergeVoidLip(cfg)
end

-- the rim of hell: from its pair on the lava cobble lays the crust edge, below it the plan keeps its bytes
if cfg.realms and cfg.realms.rim and (flags.clientPair or 0) >= cfg.realms.rim.pair then
	A.mergeRealmRim(cfg)
end

local LIGHT = {dark = 0.5, dim = 0.75, normal = 1.0, bright = 1.5}
local DECOR = {sparse = 0.6, normal = 1.0, dense = 1.4}

-- "trees:a,b" and "theme:name:key" stand for rows of our tables
local function rows(v)
	if type(v) ~= "string" then
		return v
	end
	local fams = v:match("^trees:(.+)$")
	if fams then
		local list = {}
		for f in fams:gmatch("[^,]+") do
			list[#list + 1] = f
		end
		return trees(list)
	end
	local list = v:match("^ids:([%d,]+)$")
	if list then
		local out = {}
		for id in list:gmatch("%d+") do
			out[#out + 1] = tonumber(id)
		end
		return ids(out)
	end
	local spec = v:match("^kit:(.+)$")
	if spec then
		return kitRows(spec)
	end
	local th, key = v:match("^theme:([%w_]+):([%w_]+)$")
	if th then
		return rowsOf(th, key)
	end
	error("unknown rows " .. v)
end

local function resolveOverride(o)
	local out = {}
	for k, v in pairs(o or {}) do
		v = copy(v)
		if type(v) == "table" and v.items then
			v.items = rows(v.items)
		end
		if type(v) == "table" and v.scatter then
			v.scatter = rows(v.scatter)
			for _, cl in ipairs(v.clusters or {}) do
				cl.items = rows(cl.items)
			end
		end
		out[k] = v
	end
	return out
end

-- the theme of one plan: the biome's theme, its overrides, the decoration and light multipliers
local function planTheme(biome, decorMult, lightMult)
	local b = BIOMES[biome]
	assert(b, "unknown biome " .. tostring(biome))
	local t = copy(A.themeFor(cfg, b.theme, opts))
	local over = resolveOverride(b.override)
	if pair24 and b.pair24 then
		for k, v in pairs(resolveOverride(b.pair24)) do
			over[k] = v
		end
	end
	for k, v in pairs(over) do
		t[k] = v
		if t.dark then
			t.dark[k] = nil
		end
		for _, part in pairs(t.byKind or {}) do
			part[k] = nil
		end
		for _, part in pairs(t.dark and t.dark.byKind or {}) do
			part[k] = nil
		end
	end
	local function scale(part)
		if part.decor then
			part.decor.share = (part.decor.share or 0) * decorMult
			for _, cl in ipairs(part.decor.clusters or {}) do
				cl.per1000 = cl.per1000 * decorMult
			end
		end
		if part.obstacles then
			part.obstacles.share = (part.obstacles.share or 0) * decorMult
		end
		if part.props then
			part.props.per100 = part.props.per100 * decorMult
		end
		if part.lights then
			part.lights.per100 = part.lights.per100 * lightMult
		end
	end
	scale(t)
	if t.dark then
		scale(t.dark)
		for _, part in pairs(t.dark.byKind or {}) do
			scale(part)
		end
	end
	for _, part in pairs(t.byKind or {}) do
		scale(part)
	end
	return t, b
end

-- ------------------------------------------------------------------ JSON
local function json(v)
	local tv = type(v)
	if tv == "nil" then
		return "null"
	elseif tv == "boolean" then
		return v and "true" or "false"
	elseif tv == "number" then
		if v == floor(v) then
			return string.format("%d", v)
		end
		return string.format("%.6g", v)
	elseif tv == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c)
			if c == '"' then
				return '\\"'
			elseif c == "\\" then
				return "\\\\"
			end
			return string.format("\\u%04x", c:byte())
		end) .. '"'
	end
	local n = #v
	local isList = n > 0 or next(v) == nil
	if isList then
		for k in pairs(v) do
			if type(k) ~= "number" then
				isList = false
			end
		end
	end
	local parts = {}
	if isList then
		for k = 1, n do
			parts[k] = json(v[k])
		end
		return "[" .. table.concat(parts, ",") .. "]"
	end
	local keys = {}
	for k in pairs(v) do
		keys[#keys + 1] = tostring(k)
	end
	table.sort(keys)
	for _, k in ipairs(keys) do
		local x = v[k]
		if x == nil then
			x = v[tonumber(k)]
		end
		parts[#parts + 1] = json(k) .. ":" .. json(x)
	end
	return "{" .. table.concat(parts, ",") .. "}"
end

local function idOf(v)
	if type(v) == "number" then
		return v
	end
	return dark and ChaosDarkTiles.ids[v] or nil
end

-- the families, border rules and piece ids a theme can use (for the planner's border and id checks)
local function materials(theme)
	local fams = {theme.floor, theme.rock, theme.bossFloor}
	for _, f in ipairs(theme.roomFloors or {}) do
		fams[#fams + 1] = f
	end
	for _, p in ipairs(theme.patches or {}) do
		fams[#fams + 1] = p.family
	end
	for _, p in ipairs(theme.pools or {}) do
		fams[#fams + 1] = p.family
	end
	local famOut, seen = {}, {}
	for _, f in pairs(fams) do
		if f and not seen[f] and cfg.families[f] then
			seen[f] = true
			local d = cfg.families[f]
			local ids = {}
			for _, row in ipairs(d.grounds) do
				ids[#ids + 1] = idOf(row[1])
			end
			famOut[f] = {z = d.z, walk = d.walk ~= false, grounds = ids}
		end
	end
	local borders, sets = {}, {}
	for over in pairs(famOut) do
		for under, set in pairs(cfg.borders[over] or {}) do
			if under == "*" or famOut[under] then
				borders[#borders + 1] = {over = over, under = under, set = set}
				if not sets[set] then
					local ids = {}
					for _, v in pairs(cfg.pieces[set]) do
						ids[#ids + 1] = idOf(v)
					end
					table.sort(ids)
					sets[set] = ids
				end
			end
		end
	end
	table.sort(borders, function(a, b)
		return a.over .. ":" .. a.under < b.over .. ":" .. b.under
	end)
	return famOut, borders, sets
end

if mode == "lib" then
	return {A = A, cfg = cfg, opts = opts, biomes = BIOMES, light = LIGHT, decoration = DECOR, planTheme = planTheme,
		materials = materials, idOf = idOf, pair24 = pair24, dark = dark}
end

-- ------------------------------------------------------------------ catalogue
if mode == "catalogue" then
	local biomes = {}
	for name, b in pairs(BIOMES) do
		local t = planTheme(name, 1, 1)
		local fams = materials(t)
		local list = {}
		for f in pairs(fams) do
			list[#list + 1] = f
		end
		table.sort(list)
		biomes[name] = {kind = b.kind, theme = b.theme, z = b.z, light = b.light, desc = b.desc, needs = b.needs,
			families = list, pair24 = b.pair24 ~= nil}
	end
	print(json({biomes = biomes, light = LIGHT, decoration = DECOR, pair24 = pair24, dark = dark,
		items = {hole = cfg.items.hole, ladder = cfg.items.ladder, portal = cfg.items.portal, chest = riftCfg.chest.itemId},
		exitAction = cfg.aid.exit}))
	return
end

-- ------------------------------------------------------------------ materials
-- the wall brushes, ground families and doors of our tables with their ids, for the planner's buildings (JSON). Families
-- whose ids are dark tile names (they exist only with "dark") are left out unless every id resolves.
if mode == "materials" then
	local walls, fams, doors = {}, {}, {}
	for name, brush in pairs(cfg.walls) do
		local w, whole = {}, true
		for kind, rws in pairs(brush) do
			w[kind] = {}
			for _, row in ipairs(rws) do
				if row[1] then
					w[kind][#w[kind] + 1] = idOf(row[1])
				else
					whole = false
				end
			end
			if #w[kind] == 0 then
				whole = false
			end
		end
		if whole then
			walls[name] = w
		end
	end
	for name, d in pairs(cfg.families) do
		local ids, whole = {}, true
		for _, row in ipairs(d.grounds) do
			local id = idOf(row[1])
			if id then
				ids[#ids + 1] = id
			else
				whole = false
			end
		end
		if whole and #ids > 0 then
			fams[name] = {z = d.z, walk = d.walk ~= false, indoor = d.indoor == true, grounds = ids}
		end
	end
	for name, d in pairs(cfg.doors or {}) do
		doors[name] = d
	end
	-- the border piece sets by piece name (O744: the plateaus' cliff edges) and the rule of each family over any lower one
	local pieces, over = {}, {}
	for name, set in pairs(cfg.pieces) do
		local p, whole = {}, true
		for k, v in pairs(set) do
			p[k] = idOf(v)
			whole = whole and p[k] ~= nil
		end
		if whole then
			pieces[name] = p
		end
	end
	for f, rule in pairs(cfg.borders) do
		if rule["*"] then
			over[f] = rule["*"]
		end
	end
	print(json({walls = walls, families = fams, doors = doors, pieces = pieces, over_any = over, pair24 = pair24, dark = dark}))
	return
end

-- ------------------------------------------------------------------ styleids
-- the ids the generator itself lays, by role, over every biome (JSON; the style profiles, area_plan_style.py, O743):
-- border pieces, flat scatter, blocking obstacles and props, lights, the thickets' trees and bushes
if mode == "styleids" then
	local out = {pieces = {}, rim = {}, flat = {}, block = {}, light = {}, water = {}}
	for name, d in pairs(cfg.water and cfg.water.families or {}) do
		local ids = {}
		for _, row in ipairs(d.grounds) do
			ids[#ids + 1] = idOf(row[1])
		end
		out.water[name] = {walk = d.walk ~= false, grounds = ids}
	end
	local seen = {pieces = {}, rim = {}, flat = {}, block = {}, light = {}}
	local function add(key, id)
		id = idOf(id)
		if id and not seen[key][id] then
			seen[key][id] = true
			out[key][#out[key] + 1] = id
		end
	end
	local function addRows(key, rws)
		for _, row in ipairs(rws or {}) do
			add(key, row[1])
		end
	end
	for _, set in pairs(cfg.pieces) do
		for _, v in pairs(set) do
			add("pieces", v)
		end
	end
	-- the edge pieces of a family nobody walks on (cliffs, rock rims) block the tile they lie on
	for over, unders in pairs(cfg.borders) do
		local d = cfg.families[over]
		if d and d.walk == false then
			for _, set in pairs(unders) do
				for _, v in pairs(cfg.pieces[set] or {}) do
					add("rim", v)
				end
			end
		end
	end
	for _, id in pairs(cfg.water and cfg.water.shore or {}) do
		add("pieces", id)
	end
	local names = {}
	for name in pairs(BIOMES) do
		names[#names + 1] = name
	end
	table.sort(names)
	for _, name in ipairs(names) do
		local t = planTheme(name, 1, 1)
		local parts = {t}
		if t.dark then
			parts[#parts + 1] = t.dark
		end
		for _, part in pairs(t.byKind or {}) do
			parts[#parts + 1] = part
		end
		for _, part in ipairs(parts) do
			if part.decor then
				addRows("flat", part.decor.scatter)
				for _, cl in ipairs(part.decor.clusters or {}) do
					addRows("flat", cl.items)
				end
			end
			addRows("block", part.obstacles and part.obstacles.items)
			addRows("block", part.props and part.props.items)
			addRows("light", part.lights and part.lights.items)
		end
		for _, spec in ipairs(BIOMES[name].thicket and BIOMES[name].thicket.items or {}) do
			addRows("block", rows(spec))
		end
	end
	for _, key in ipairs({"pieces", "rim", "flat", "block", "light"}) do
		table.sort(out[key])
	end
	print(json(out))
	return
end

-- ------------------------------------------------------------------ build
assert(mode == "build" and flags, "usage: areaplan_build.lua catalogue|materials|styleids|build JOB.lua [pair24] [dark]")
local job = dofile(arg[2])
local def = job.def
local biomeDef = BIOMES[job.biome]
assert(biomeDef, "unknown biome " .. tostring(job.biome))
local theme, b = planTheme(job.biome, DECOR[job.decoration or "normal"] or 1, LIGHT[job.light or biomeDef.light] or 1)
if job.style then
	-- a style profile (O743, area_plan_style.py): its floor, room floors, ground patches and wall brush replace the
	-- biome's. A family or brush our tables lack is left out, and so is a patch with no border rule against the floor.
	local st = job.style
	local function has(f)
		return f and cfg.families[f] ~= nil
	end
	local function borderOk(a, c)
		local ra, rc = cfg.borders[a] or {}, cfg.borders[c] or {}
		return ra[c] or ra["*"] or rc[a] or rc["*"]
	end
	local over = {}
	if has(st.floor) then
		over.floor = st.floor
	end
	local floorFam = over.floor or theme.floor
	if st.roomFloors then
		local list = {}
		for _, f in ipairs(st.roomFloors) do
			if has(f) then
				list[#list + 1] = f
			end
		end
		if #list > 0 then
			over.roomFloors = list
		end
	end
	if st.patches then
		local list = {}
		for _, p in ipairs(st.patches) do
			if has(p.family) and p.family ~= floorFam and borderOk(p.family, floorFam) then
				list[#list + 1] = {family = p.family, share = p.share, radius = {p.radius[1], p.radius[2]}}
			end
		end
		over.patches = list
	end
	if st.wall and cfg.walls[st.wall] and b.kind == "dungeon" then
		over.wall = st.wall
	end
	for k, v in pairs(over) do
		theme[k] = v
		if theme.dark then
			theme.dark[k] = nil
		end
		for _, part in pairs(theme.byKind or {}) do
			part[k] = nil
		end
		for _, part in pairs(theme.dark and theme.dark.byKind or {}) do
			part[k] = nil
		end
	end
end
def.kind = b.kind
def.theme = "plan_" .. def.id
cfg.themes[def.theme] = theme

local m = A.generate(cfg, def, opts)
local out = {}
local function put(s)
	out[#out + 1] = s
	if #out >= 2000 then
		io.write(table.concat(out, "\n"), "\n")
		out = {}
	end
end
put(string.format("A %s %s %d %d %d %d %d %d %s", def.id, def.kind, def.origin.x, def.origin.y, def.origin.z, m.w, m.h,
	def.floors or 1, def.name))
for _, f in ipairs(m.floors) do
	put(string.format("F %d %d %d %d", f.z, f.walkable, f.hunt, f.monsters))
end
for _, t in ipairs(m.tiles) do
	local wk = m.walk[t.z] and m.walk[t.z][t.y * 65536 + t.x] and 1 or 0
	put(string.format("T %d %d %d %d %d", t.x, t.y, t.z, wk, t.ground) .. (#t.items > 0 and (" " .. table.concat(t.items, " ")) or ""))
end
for _, l in ipairs(m.links) do
	put(string.format("L %d %d %d %d %d %d %d %d %d", l.hole.x, l.hole.y, l.hole.z, l.ladder.x, l.ladder.y, l.ladder.z,
		l.up.x, l.up.y, l.up.z))
end
put(string.format("R %d %d %d %d %d %d", m.arrival.x, m.arrival.y, m.arrival.z, m.exit.x, m.exit.y, m.exit.z))
for _, q in ipairs(m.rooms or {}) do
	put(string.format("Q %d %d %d %d %d", q.x1, q.y1, q.x2, q.y2, q.z))
end
for _, p in ipairs(A.validate(cfg, m, opts)) do
	put("X " .. p)
end
put("C " .. A.checksum(m))
local allowed = {}
for id in pairs(A.allowedIds(cfg, def, opts)) do
	allowed[#allowed + 1] = id
end
table.sort(allowed)
local fams, borders, sets = materials(theme)
local function addSet(set)
	if not sets[set] then
		local ids = {}
		for _, v in pairs(cfg.pieces[set]) do
			ids[#ids + 1] = idOf(v)
		end
		table.sort(ids)
		sets[set] = ids
	end
end
local function addFam(name)
	local d = cfg.families[name]
	local ids = {}
	for _, row in ipairs(d.grounds) do
		ids[#ids + 1] = idOf(row[1])
	end
	fams[name] = {z = d.z, walk = d.walk ~= false, grounds = ids}
end
if def.water then
	-- rivers, lakes, bridges and fords (O739): the water families (no border rule of their own) and the shore set; a
	-- chasm or a lava sea (O1054): the pit, the planks and the lip (or the own edge) of every floor over the pit
	local skin = def.water.skin
	local W = skin and type(cfg.water[skin]) == "table" and cfg.water[skin].fams and cfg.water[skin] or cfg.water
	local walkable = {}
	for name, d in pairs(fams) do
		if d.walk then
			walkable[#walkable + 1] = name
		end
	end
	table.sort(walkable)
	for _, kind in ipairs({"deep", "ford", "bridge"}) do
		addFam(W.fams[kind])
	end
	if W.shore then
		local ids = {}
		for _, id in pairs(W.shore) do
			ids[#ids + 1] = id
		end
		table.sort(ids)
		sets.water_shore = ids
	end
	if W.lip then
		local pit = W.fams.deep
		for _, over in ipairs(walkable) do
			local set = cfg.borders[over] and cfg.borders[over][pit]
			if set then
				borders[#borders + 1] = {over = over, under = pit, set = set}
				addSet(set)
			end
		end
	end
end
if def.ridges then
	-- winding ridges (O1054): the mountain and its rim over any floor
	local fam = cfg.ridges.family
	if not fams[fam] then
		addFam(fam)
		for under, set in pairs(cfg.borders[fam] or {}) do
			if under == "*" or fams[under] then
				borders[#borders + 1] = {over = fam, under = under, set = set}
				addSet(set)
			end
		end
	end
end
table.sort(borders, function(a, b)
	return a.over .. ":" .. a.under < b.over .. ":" .. b.under
end)
-- a biome's thicket (area_plan_compile.py): grounds and blocking items that replace the rock and fill the frame
local thicket
if biomeDef.thicket then
	local th = biomeDef.thicket
	local grounds, items = {}, {}
	for _, row in ipairs(cfg.families[th.ground or theme.floor].grounds) do
		grounds[#grounds + 1] = idOf(row[1])
	end
	for _, spec in ipairs(th.items) do
		for _, row in ipairs(rows(spec)) do
			items[#items + 1] = row[1]
		end
	end
	table.sort(items)
	thicket = {grounds = grounds, items = items}
end
-- the view frame's ground (area_plan_compile.py): bare rock past the rim; in a dungeon earth behind the walls
local frameFam = def.kind == "dungeon" and "earth" or theme.rock
if def.water and def.water.sea then
	-- islands (O1054): the sea runs on past the grid
	local skin = def.water.skin
	local W = skin and type(cfg.water[skin]) == "table" and cfg.water[skin].fams and cfg.water[skin] or cfg.water
	frameFam = W.fams.deep
end
local frameDef = frameFam and cfg.families[frameFam]
local frame = frameDef and {family = frameFam, ground = idOf(frameDef.grounds[1][1]), walk = frameDef.walk ~= false} or nil
put("J " .. json({allowed = allowed, families = fams, borders = borders, sets = sets, chest = riftCfg.chest.itemId,
	reach = m.reach, water = m.water, ridges = m.ridges,
	portal = cfg.items.portal, hole = cfg.items.hole, ladder = cfg.items.ladder, exitAction = cfg.aid.exit,
	kind = def.kind, theme = b.theme, frame = frame, thicket = thicket, walls = theme.wall and cfg.walls[theme.wall] and (function()
		local w = {}
		for kind, rws in pairs(cfg.walls[theme.wall]) do
			w[kind] = {}
			for _, row in ipairs(rws) do
				w[kind][#w[kind] + 1] = row[1]
			end
		end
		return w
	end)() or nil}))
io.write(table.concat(out, "\n"), "\n")
