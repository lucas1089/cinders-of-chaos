-- Area generator (areagen.lua, areagen_core.lua; server/README.md "Generated areas", docs/MAP_GUIDE.md
-- "Generated areas"): every number, palette and area. Plain table, loaded with
--     ChaosAreaGenConfig = dofile("data/scripts/chaos/areagen_config.lua")
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- Item ids are server ids of the stock items (items.otb 3.57 of the live server) and, for the `dark` overrides, names
-- of our dark tile set (data/lib/chaos_dark_tiles.lua; used only when it is installed). Every id was checked against
-- the live items.otb and the live client pair with `server/tools/areagen_export.py check` (each id is known, has a
-- client sprite, and grounds are grounds, borders are borders). Border pieces and wall pieces were measured on the
-- live map with `tools/map/derive_borders.py` (the piece each neighbour pattern carries there).
-- world places (O969, data/lib/chaos_place.lua; server/README.md "World places (phase 3)"): place("name", old) is the
-- generated world's position of that place when one is installed, else the old value itself
local place = ChaosPlace and ChaosPlace.place
if not place then
	for _, f in ipairs({"data/lib/chaos_place.lua", "server/data/lib/chaos_place.lua"}) do
		local ok, P = pcall(dofile, f)
		if ok and type(P) == "table" and P.place then
			place = P.place
			break
		end
	end
	place = place or function(_, p) return p end
end
return {
	enabled = true,

	-- action ids of the two portals (free block 47950-47959)
	aid = {entrance = 47950, exit = 47951},

	-- the generated areas tick: respawns and the leash (seconds)
	tickSeconds = 2,
	-- a monster farther than this from its spawn point and out of a fight is walked back there
	leash = 14,
	-- respawn: like the engine, a dead point waits its spawntime and starts again while a player sees the spot; the
	-- dynamic respawn's percent (respawn_core.lua, respawn_config.lua) applies to the hunters near the point
	viewRange = {x = 9, y = 7},

	-- reach repair (O738, a def with repairReach): a walkable pocket of minPocket+ tiles cut off from the main region
	-- gets the shortest carved link (cells at least margin from the grid border) instead of rock
	reachRepair = {minPocket = 4, margin = 3},

	-- rivers, lakes, shores, bridges and fords (O739, a def with `water`; areagen_core.lua "water (O739)"). The
	-- families join cfg.families only when a def uses water. Deep water: the pack's deep lake water (blocking); a ford:
	-- the pack's shallow water over sand (walkable, speed 250); a bridge: the stock wooden floor of the tutorial
	-- island's dock (newplayer_config.lua look.dock). z: over every walkable floor (their borders never draw on the
	-- water), under the rock families (their edge pieces do). Shore: the pack's sand beach set (art_items.csv
	-- shore_sand_beach_*), laid on the water tile, named after the land sides (docs/MAP_GUIDE.md "Pack art").
	water = {
		families = {
			water_deep = {z = 9000, grounds = {{36456, 1}}, walk = false},
			water_ford = {z = 8990, grounds = {{36457, 1}}},
			water_bridge = {z = 9010, grounds = {{405, 1}}}
		},
		fams = {deep = "water_deep", ford = "water_ford", bridge = "water_bridge"}, -- the family of each water kind
		shore = {n = 36495, e = 36483, s = 36498, w = 36501, ne = 36496, nw = 36497, se = 36499, sw = 36500,
			in_ne = 36485, in_nw = 36491, in_se = 36492, in_sw = 36494, in_ns = 36487, in_ew = 36484,
			in_nse = 36488, in_new = 36486, in_nsw = 36490, in_sew = 36493, in_nsew = 36489},
		-- a river: width range (a plan may set its own), how far it wanders from its line, chances (%) per tile that
		-- the drift turns, that it moves one tile and that the width changes; at most `straight` tiles without a step
		river = {width = {3, 5}, amplitude = 5, turn = 20, step = 60, widthChange = 15, straight = 5},
		lake = {radius = {3, 5}},
		bridge = {width = 2}, ford = {width = 3},
		maxRun = 12, -- the longest straight water run a crossing spans
		minLand = 12, -- a cut-off land pocket smaller than this (and with no zone centre or required point) drowns
		spacing = 10, -- an extra crossing stands at least this far (Chebyshev) from the others
		dry = 2, -- no water within this many tiles of a zone centre, of a required point's ring and of reserved cells
		corridorBonus = 25, -- score added to a run with no end on a plan path (lower wins; 10 per water tile)
		sea = {grow = 2}, -- islands (O1054, def.water.sea): the coast reaches this many cells (round) past a zone's cells
		-- chasms (O1054, a def with water.skin = "chasm"): the same rivers and lakes as black pits. The pit: the stock
		-- "pitch black gap" (blocking), below every floor, so each walkable floor lays the `lip` set over it (the stock
		-- mountain rim, a rock edge round the dark); a crossing: plank bridges of the dock floor, never a ford. Every
		-- other number is the water's.
		chasm = {
			families = {
				water_chasm = {z = 0, grounds = {{9726, 1}}, walk = false},
				water_chasmbridge = {z = 9010, grounds = {{405, 1}}}
			},
			fams = {deep = "water_chasm", ford = "water_chasmbridge", bridge = "water_chasmbridge"},
			lip = "gravel",
			shore = false
		},
		-- a lava sea round island hunts (O1054, a def with water.skin = "lava"; plan field islands.sea = "lava"): the
		-- stock lava as a family of its own (water_lavasea, the lava's z and grounds: the lava pools of other areas keep
		-- their borders), bridges of the stock cobbled pavement, never a ford, no shore. Over the sea a floor lays its
		-- own edge over lava (`like`: the cave floor its edge over lava pools) or its "*" edge; a floor with neither the
		-- `lip` (the stock mountain rim).
		lava = {
			families = {
				water_lavasea = {z = 50, grounds = {{598, 7}, {599, 1}, {600, 1}, {601, 1}}, walk = false},
				water_lavabridge = {z = 9010, grounds = {{724, 1}}}
			},
			fams = {deep = "water_lavasea", ford = "water_lavabridge", bridge = "water_lavabridge"},
			like = "lava",
			lip = "gravel",
			shore = false
		}
	},

	-- ridges (O1054, a def with `ridges`; areagen_core.lua "ridges (O1054)"): winding lines of the stock mountain, one
	-- tile wide, over open walkable floor; the mountain rim (borders.mountain, blocking) lies on the tiles beside the
	-- line, so a ridge stands three tiles wide. A ridge is cut open every `gap` tiles (range) for `cut` tiles, and a ridge
	-- that would cut the floor in two is not laid. `length`: tiles of a ridge (range); `turn`: chance (%) per tile that
	-- it steps aside one tile, `straight`: tiles at most without a step; `clear`: tiles kept free round a required point, a zone centre, water and another ridge.
	-- `edge`: the longest straight walkable edge a ridge's rim may leave (the outline rule's limit); a ridge over it is not laid.
	ridges = {family = "mountain", count = 3, length = {14, 30}, gap = {8, 12}, cut = 4, turn = 30, straight = 4, clear = 3,
		minLength = 10, tries = 40, edge = 7},

	-- waterfalls (O943, server/README.md "Waterfalls (O943)"): the six waterfall sets of client pair 116 (O942; ids:
	-- data/lib/chaos_library_waterfalls_ids.lua, server id = client id + 4000). areagen_core.lua "waterfalls (O943)":
	-- A.waterfallsOn hands this table out only with opts.clientPair at least `pair`; below it nothing here is read. The
	-- area planner (server/tools/area_plan_waterfall.py, plan field `waterfalls`) and the map editor's Waterfall tool
	-- (mapeditor patch 0270, its data written by server/tools/gen_editor_brushes.py) read the same table.
	-- A set by heading (s: the water falls south, e: east): `width` tiles across; `fall` one item on the last tile of the
	-- width (its picture spans the width, the engine draws up and left), or `falls` one 1 x 1 item per tile; `lips` one
	-- item per lip tile on the top floor (none: the fall's picture holds its lip); `foam` one 2 x 2 item two tiles out
	-- (its picture spans the two rows of the pool), or `foams` one 1 x 1 item per tile of the first row out; `pool` the
	-- ground of the two rows under the foam and of the stream on the top behind the lips, `poolWalk` false: it blocks.
	-- `biomes`: the set of an area planner biome, `default` for the rest; `heights` the floors a fall drops.
	waterfalls = {
		pair = 116,
		default = "classic",
		heights = {1, 4},
		biomes = {
			ice = "glacial", ice_pack = "glacial",
			swamp = "swamp", marsh = "swamp", swamp_bog = "jade", swamp_bog_cave = "jade",
			cave = "nightglow", abyss = "nightglow", sky_isle = "nightglow", sky_isle_cave = "nightglow", sky_valley = "nightglow", sky_ruin = "nightglow",
			sky_hall = "nightglow", sky_rift = "nightglow", sky_heaven = "nightglow", sky_heaven_hall = "nightglow"
		},
		sets = {
			classic = {pool = 52428, poolWalk = true,
				s = {width = 2, fall = 52422, lips = {52424, 52424}, foam = 52426},
				e = {width = 2, fall = 52423, lips = {52425, 52425}, foam = 52427}},
			curtain = {pool = 52437, poolWalk = false,
				s = {width = 3, falls = {52432, 52433, 52434}, lips = {52429, 52430, 52431}, foams = {52435, 52436, 52435}}},
			glacial = {pool = 52428, poolWalk = true,
				s = {width = 2, fall = 52441, lips = {52438, 52439}, foam = 52444},
				e = {width = 2, fall = 52442, lips = {52439, 52440}, foam = 52443}},
			jade = {pool = 52449, poolWalk = false,
				s = {width = 2, fall = 52452, lips = {}, foam = 52450},
				e = {width = 2, fall = 52453, lips = {}, foam = 52451}},
			night = {pool = 52466, poolWalk = false,
				s = {width = 2, fall = 52460, lips = {52462, 52462}, foam = 52464},
				e = {width = 2, fall = 52461, lips = {52463, 52463}, foam = 52465}},
			nightglow = {pool = 52466, poolWalk = false,
				s = {width = 2, fall = 52467, lips = {52469, 52469}, foam = 52476},
				e = {width = 2, fall = 52468, lips = {52470, 52470}, foam = 52476}},
			swamp = {pool = 50129, poolWalk = false,
				s = {width = 2, fall = 52477, lips = {52479, 52479}, foam = 52481},
				e = {width = 2, fall = 52478, lips = {52480, 52480}, foam = 52482}}
		}
	},

	-- the Sky continent, a ruined heaven (O857, owner 2026-12-04 "um céu em ruínas ... onde o Céu perdeu"): the grounds,
	-- borders, void edge faces, decoration and walls of client pair 97 (client/tools/sprites/gen_ruined_heaven.py; ids:
	-- data/lib/chaos_ruined_heaven_ids.lua, server id = client id + 4000). areagen_core.lua "sky (O857)": the parts below
	-- join cfg only when a def asks for a theme of `themes` here, and only with opts.clientPair at least `pair`; a def of
	-- another theme never touches cfg, so every held plan keeps its bytes. z: the void under everything (the floors' faces
	-- hang on it), then cloud, marble, ash, rot and blood (the higher family draws its lip over the lower one).
	sky = {
		pair = 97,
		families = {
			sky_void = {z = 40, grounds = {{49279, 3}, {49280, 1}}, walk = false},
			sky_cloud = {z = 3100, grounds = {{49273, 2}, {49274, 2}, {49275, 1}}},
			-- six marble variants (O858: d, e, f appended at 49370-49372; O859: near clean a, d, f common, the marked b (a stone gone),
			-- c (struck and scorched) and e (old blood dragged) rare)
			sky_marble = {z = 3200, grounds = {{49264, 10}, {49265, 1}, {49266, 1}, {49370, 6}, {49371, 1}, {49372, 6}}},
			sky_ash = {z = 3300, grounds = {{49276, 2}, {49277, 2}, {49278, 1}}},
			sky_rot = {z = 3400, grounds = {{49267, 2}, {49268, 2}, {49269, 1}}},
			sky_blood = {z = 3500, grounds = {{49270, 1}, {49271, 2}, {49272, 2}}}
		},
		-- borders[over][under]: a floor's lip over a lower sky floor; over the void the broken edge of the floor hangs
		borders = {
			sky_cloud = {sky_void = "sky_void_face", ["*"] = "sky_cloud_lip"},
			sky_marble = {sky_void = "sky_void_face", ["*"] = "sky_marble_lip"},
			sky_ash = {sky_void = "sky_void_face", ["*"] = "sky_ash_lip"},
			sky_rot = {sky_void = "sky_void_face", ["*"] = "sky_rot_lip"},
			sky_blood = {sky_void = "sky_void_face", ["*"] = "sky_blood_lip"}
		},
		pieces = {
			sky_marble_lip = {n = 49281, e = 49282, s = 49283, w = 49284, cnw = 49285, cne = 49286, csw = 49287, cse = 49288,
				dnw = 49289, dne = 49290, dse = 49291, dsw = 49292},
			sky_rot_lip = {n = 49293, e = 49294, s = 49295, w = 49296, cnw = 49297, cne = 49298, csw = 49299, cse = 49300,
				dnw = 49301, dne = 49302, dse = 49303, dsw = 49304},
			sky_blood_lip = {n = 49305, e = 49306, s = 49307, w = 49308, cnw = 49309, cne = 49310, csw = 49311, cse = 49312,
				dnw = 49313, dne = 49314, dse = 49315, dsw = 49316},
			sky_cloud_lip = {n = 49317, e = 49318, s = 49319, w = 49320, cnw = 49321, cne = 49322, csw = 49323, cse = 49324,
				dnw = 49325, dne = 49326, dse = 49327, dsw = 49328},
			sky_ash_lip = {n = 49329, e = 49330, s = 49331, w = 49332, cnw = 49333, cne = 49334, csw = 49335, cse = 49336,
				dnw = 49337, dne = 49338, dse = 49339, dsw = 49340},
			-- the faces hang only south and east of a floor: a floor north (n, and dne with the east side) gives the south
			-- face, a floor west (w, and dsw with the south side) the east face, both the inner bend, only the north-west
			-- the outer corner; the other pieces stay empty (gen_ruined_heaven.py void_edge_piece)
			sky_void_face = {n = 49341, dne = 49342, w = 49344, dsw = 49345, dnw = 49347, cnw = 49348}
		},
		walls = {
			sky = {horizontal = {{49363, 3}, {49364, 2}}, vertical = {{49365, 1}}, corner = {{49366, 1}}, pole = {{49367, 1}}}
		},
		themes = {
			-- the ruined heaven (biome sky_ruin of the world generator): cracked sky marble over the void, blood-soaked and
			-- rotting gilded floors, ash and a grey sickly cloud in patches; feathers, blood, gold rubble, glass and chains
			-- on the floor, broken pillars, spears, a shattered bell and a headless angel in the way, a fallen giant angel, a
			-- collapsed arch and a burnt throne (O858), the broken halo and the burnt altar flicker
			sky_ruin = {
				floor = "sky_marble", rock = "sky_void", rimWidth = 2, wall = "sky",
				roomFloors = {"sky_marble", "sky_blood", "sky_rot"}, bossFloor = "sky_blood",
				patches = {
					{family = "sky_blood", share = 0.07, radius = {2, 3}},
					{family = "sky_rot", share = 0.05, radius = {2, 4}},
					{family = "sky_ash", share = 0.05, radius = {2, 3}},
					{family = "sky_cloud", share = 0.04, radius = {2, 4}}
				},
				decor = {
					share = 0.09,
					scatter = {{49352, 4}, {49355, 3}, {49356, 2}, {49353, 2}, {49361, 1}, {49362, 1}, {49354, 1}, {49377, 2}},
					clusters = {
						{per1000 = 5, size = {3, 5}, radius = 1, items = {{49352, 3}, {49355, 2}, {49354, 1}}},
						{per1000 = 4, size = {2, 4}, radius = 1, items = {{49353, 2}, {49361, 1}, {49362, 1}}}
					}
				},
				obstacles = {share = 0.008, items = {{49349, 3}, {49350, 2}, {49351, 1}, {49376, 2}, {49378, 1}}},
				lights = {per100 = 2, spacing = 7, items = {{49357, 3}, {49359, 1}}},
				props = {per100 = 2, spacing = 4, items = {{49358, 2}, {49360, 1}, {49373, 1}, {49374, 1}, {49375, 1}}}
			}
		}
	},

	-- the void lips of the sky floors (O906, owner 2026-12-06 "faça o recomendado"): client pair 107 draws a lip of 12 pieces
	-- (planner order) for every sky floor family where it meets the void (client/tools/sprites/gen_void_lip.py; ids:
	-- data/lib/chaos_void_lip_ids.lua, server id = client id + 4000). Each piece is the O857 face drawn in where the old
	-- void set had one, with the lip of the floor on top, so a `<set>_voidedge` set replaces the rule borders[over][under]
	-- whole. Since pair 104 the sky themes lie over the kit void of O885 (skykit.overlays), where these floors borrowed the
	-- kit's cloud rim (skykit.borderAdds): from pair 107 they lay their own lip over either void. areagen_core.lua "void
	-- lips (O906)": only with opts.clientPair at least `pair`; below it nothing here is read, cfg is never changed by it, so
	-- every held plan keeps its bytes. The nine heaven floors of O863 share the heaven set. The kit floors keep their rim.
	voidlip = {
		pair = 107,
		under = {sky_void = true, kit_void = true},
		borders = {
			sky_marble = "sky_marble_voidedge", sky_rot = "sky_rot_voidedge", sky_blood = "sky_blood_voidedge",
			sky_cloud = "sky_cloud_voidedge", sky_ash = "sky_ash_voidedge",
			heaven_cloud = "heaven_voidedge", heaven_temple = "heaven_voidedge", heaven_holy = "heaven_voidedge",
			heaven_light = "heaven_voidedge", heaven_blood = "heaven_voidedge", heaven_fissure = "heaven_voidedge",
			heaven_gold = "heaven_voidedge", heaven_marble = "heaven_voidedge", heaven_plaza = "heaven_voidedge"
		},
		pieces = {
			sky_marble_voidedge = {n = 50502, e = 50503, s = 50504, w = 50505, cnw = 50506, cne = 50507, csw = 50508,
				cse = 50509, dnw = 50510, dne = 50511, dse = 50512, dsw = 50513},
			sky_rot_voidedge = {n = 50514, e = 50515, s = 50516, w = 50517, cnw = 50518, cne = 50519, csw = 50520, cse = 50521,
				dnw = 50522, dne = 50523, dse = 50524, dsw = 50525},
			sky_blood_voidedge = {n = 50526, e = 50527, s = 50528, w = 50529, cnw = 50530, cne = 50531, csw = 50532,
				cse = 50533, dnw = 50534, dne = 50535, dse = 50536, dsw = 50537},
			sky_cloud_voidedge = {n = 50538, e = 50539, s = 50540, w = 50541, cnw = 50542, cne = 50543, csw = 50544,
				cse = 50545, dnw = 50546, dne = 50547, dse = 50548, dsw = 50549},
			sky_ash_voidedge = {n = 50550, e = 50551, s = 50552, w = 50553, cnw = 50554, cne = 50555, csw = 50556, cse = 50557,
				dnw = 50558, dne = 50559, dse = 50560, dsw = 50561},
			heaven_voidedge = {n = 50562, e = 50563, s = 50564, w = 50565, cnw = 50566, cne = 50567, csw = 50568, cse = 50569,
				dnw = 50570, dne = 50571, dse = 50572, dsw = 50573}
		}
	},

	-- the crypt kit of our own (O886): the grounds, borders, walls, decoration and lit pieces of client pair 105
	-- (client/tools/sprites/gen_crypt_kit.py; ids: data/lib/chaos_crypt_kit_ids.lua, server id = client id + 4000).
	-- areagen_core.lua "crypt kit (O886)": a def of a theme of `themes` here needs opts.clientPair at least `pair`; a def of
	-- a theme of `upgrade` (the crypt hunts of the catalogue) takes the kit theme named there only with opts.clientPair at
	-- least `pair`, below it keeps its own theme. The parts join cfg only then, so every held plan keeps its bytes.
	-- z: grave earth lowest, the cobble, the flagstones, the blood-soaked stone on top (the higher lays its lip over the
	-- lower); all of them under the stock rock and earth.
	cryptkit = {
		pair = 105,
		families = {
			crypt_bone = {z = 1505, grounds = {{50387, 3}, {50388, 2}, {50389, 2}, {50499, 2}, {50500, 2}, {50501, 2}}},
			crypt_cobble = {z = 1510, grounds = {{50390, 3}, {50391, 2}, {50392, 2}}},
			crypt_flag = {z = 1520, grounds = {{50393, 4}, {50394, 3}, {50395, 2}}},
			crypt_blood = {z = 1530, grounds = {{50396, 2}, {50397, 2}, {50398, 1}, {50496, 2}, {50497, 2}, {50498, 2}}}
		},
		borders = {
			crypt_bone = {["*"] = "crypt_bone_lip"},
			crypt_cobble = {["*"] = "crypt_cobble_lip"},
			crypt_flag = {["*"] = "crypt_flag_lip"},
			crypt_blood = {["*"] = "crypt_blood_lip"}
		},
		pieces = {
			crypt_bone_lip = {n = 50399, e = 50400, s = 50401, w = 50402, cnw = 50403, cne = 50404, csw = 50405, cse = 50406,
				dnw = 50407, dne = 50408, dse = 50409, dsw = 50410},
			crypt_cobble_lip = {n = 50411, e = 50412, s = 50413, w = 50414, cnw = 50415, cne = 50416, csw = 50417, cse = 50418,
				dnw = 50419, dne = 50420, dse = 50421, dsw = 50422},
			crypt_flag_lip = {n = 50423, e = 50424, s = 50425, w = 50426, cnw = 50427, cne = 50428, csw = 50429, cse = 50430,
				dnw = 50431, dne = 50432, dse = 50433, dsw = 50434},
			crypt_blood_lip = {n = 50435, e = 50436, s = 50437, w = 50438, cnw = 50439, cne = 50440, csw = 50441, cse = 50442,
				dnw = 50443, dne = 50444, dse = 50445, dsw = 50446}
		},
		walls = {
			-- plain stone with now and then a run of ossuary niches packed with skulls
			crypt_stone = {horizontal = {{50447, 4}, {50453, 1}}, vertical = {{50448, 4}, {50454, 1}}, corner = {{50449, 1}},
				pole = {{50450, 1}}},
			crypt_ossuary = {horizontal = {{50453, 1}}, vertical = {{50454, 1}}, corner = {{50455, 1}}, pole = {{50456, 1}}}
		},
		upgrade = {marrow = "crypt_kit", rift_crypt = "crypt_kit_rift"},
		themes = {
			-- the crypt (The Marrow Crypts and every dungeon of a crypt theme): flagstone halls under stone walls with
			-- ossuary runs, cobbled rooms, grave earth and blood in patches; bones, blood, sigils, chains and cobwebs on the
			-- floor, broken and fallen columns, gravestones, urns and skull piles in the way, the reaper statue, sarcophagi,
			-- the altar, the ossuary shelf, a coffin and the lectern as props, candles, a candelabrum and a brazier for light
			crypt_kit = {
				-- the pieces bigger than one tile (canvas w x h of data/lib/chaos_crypt_kit_ids.lua) are drawn up and to the
				-- left of their tile: the whole footprint is room floor and `clear` keeps one free tile round it (owner
				-- 2026-12-06: no sarcophagus or shelf drawn through a wall)
				fit = {clear = 1, sizes = {[50465] = {2, 2}, [50466] = {2, 2}, [50467] = {2, 2}, [50468] = {2, 2},
					[50469] = {2, 2}, [50470] = {2, 1}, [50471] = {1, 2}, [50472] = {2, 1}, [50483] = {2, 2}, [50491] = {1, 2}}},
				floor = "crypt_flag", wall = "crypt_stone", roomFloors = {"crypt_flag", "crypt_cobble", "crypt_flag", "crypt_bone"},
				bossFloor = "crypt_blood",
				patches = {
					{family = "crypt_bone", share = 0.06, radius = {2, 3}},
					{family = "crypt_cobble", share = 0.05, radius = {2, 4}},
					{family = "crypt_blood", share = 0.04, radius = {1, 3}}
				},
				decor = {
					share = 0.11,
					scatter = {{50477, 3}, {50478, 4}, {50479, 1}, {50480, 1}, {50481, 2}, {50482, 2}, {50484, 1}, {50485, 1},
						{50486, 1}, {50487, 1}, {50488, 1}, {50489, 1}, {50483, 1}},
					clusters = {
						{per1000 = 7, size = {3, 5}, radius = 1, items = {{50477, 3}, {50478, 3}, {50480, 1}}},
						{per1000 = 4, size = {2, 4}, radius = 1, items = {{50481, 2}, {50482, 2}, {50486, 1}}}
					}
				},
				obstacles = {share = 0.007, items = {{50471, 2}, {50472, 2}, {50473, 2}, {50474, 1}, {50476, 1}}},
				lights = {per100 = 4, spacing = 5, items = {{50490, 3}, {50491, 1}, {50492, 1}, {50495, 2}}},
				props = {per100 = 2.5, spacing = 3, items = {{50466, 2}, {50467, 1}, {50470, 2}, {50469, 1}, {50465, 1}, {50468, 1},
					{50475, 1}}}
			},
			-- the Ashen Crypt of the rifts: the same kit round a rim of grave earth, ossuary walls, mixed flagstone and cobble
			crypt_kit_rift = {
				fit = {clear = 1, sizes = {[50465] = {2, 2}, [50466] = {2, 2}, [50467] = {2, 2}, [50468] = {2, 2},
					[50469] = {2, 2}, [50470] = {2, 1}, [50471] = {1, 2}, [50472] = {2, 1}, [50483] = {2, 2}, [50491] = {1, 2}}},
				floor = "crypt_flag", rock = "crypt_bone", wall = "crypt_ossuary", rimWidth = 2,
				roomFloors = {"crypt_flag", "crypt_cobble", "crypt_flag"}, bossFloor = "crypt_blood",
				mixedFloors = {"crypt_flag", "crypt_cobble"},
				patches = {{family = "crypt_blood", share = 0.03, radius = {1, 3}}},
				decor = {
					share = 0.10,
					scatter = {{50477, 3}, {50478, 4}, {50479, 1}, {50480, 1}, {50481, 2}, {50482, 2}, {50484, 1}, {50486, 1},
						{50487, 1}},
					clusters = {{per1000 = 6, size = {3, 5}, radius = 1, items = {{50477, 3}, {50478, 3}, {50480, 1}}}}
				},
				obstacles = {share = 0.008, items = {{50471, 2}, {50472, 2}, {50473, 1}, {50476, 1}}},
				lights = {per100 = 3.5, spacing = 5, items = {{50490, 3}, {50492, 1}, {50495, 2}}},
				props = {per100 = 2, spacing = 3, items = {{50466, 2}, {50467, 1}, {50470, 2}, {50469, 1}, {50465, 1}}}
			}
		}
	},

	-- the Sky and Hell of the owner's sprite library (O863, owner 2026-12-04 "Aprovado", the area previews v7): the floors,
	-- the lava cobble edges and the decoration of client pair 98 (client/tools/sprites/gen_library_realms.py; ids:
	-- data/lib/chaos_library_realms_ids.lua, server id = client id + 4000). areagen_core.lua "sky (O857)" merges these
	-- parts only for a def of one of `themes` here and only with opts.clientPair at least `pair`; a realms theme also
	-- takes the O857 `sky` parts (the void, its faces, the walls, the pillars, feathers, the halo and the altar), so it
	-- needs both pairs. A def of any other theme, sky_ruin included, never touches these parts: every held plan keeps its
	-- bytes. z: the sky floors over the void of O857 (cloud low, the plaza stone high); in hell the lava lowest, the
	-- patches, the lava cobble over them (its edge lies on the lava and on the patches), the red obsidian on top.
	realms = {
		pair = 98,
		families = {
			heaven_cloud = {z = 3110, grounds = {{49394, 1}}},
			heaven_temple = {z = 3120, grounds = {{49382, 3}, {49383, 2}, {49384, 2}}},
			heaven_holy = {z = 3130, grounds = {{49385, 2}, {49386, 1}}},
			heaven_light = {z = 3140, grounds = {{49387, 2}, {49388, 1}, {49389, 1}}},
			heaven_blood = {z = 3150, grounds = {{49390, 2}, {49391, 1}}},
			heaven_fissure = {z = 3160, grounds = {{49392, 1}}},
			heaven_gold = {z = 3170, grounds = {{49393, 1}}},
			heaven_marble = {z = 3180, grounds = {{49379, 3}, {49380, 2}}},
			heaven_plaza = {z = 3190, grounds = {{49381, 1}}},
			hell_lava = {z = 30, grounds = {{49421, 1}}, walk = false},
			hell_crack = {z = 4010, grounds = {{49435, 1}}},
			hell_net = {z = 4020, grounds = {{49436, 1}}},
			hell_bone = {z = 4030, grounds = {{49438, 1}}},
			hell_gore = {z = 4040, grounds = {{49439, 1}}},
			hell_lotus = {z = 4050, grounds = {{49440, 1}}},
			hell_forge = {z = 4060, grounds = {{49441, 1}}},
			hell_thorn = {z = 4070, grounds = {{49442, 1}}},
			hell_base = {z = 4100, grounds = {{49422, 1}}},
			hell_obsidian = {z = 4200, grounds = {{49437, 1}}}
		},
		-- over the void every heaven floor hangs the broken face of O857; the lava cobble lays its edge over the lava
		-- and over the hell patches
		borders = {
			heaven_cloud = {sky_void = "sky_void_face"},
			heaven_temple = {sky_void = "sky_void_face"},
			heaven_holy = {sky_void = "sky_void_face"},
			heaven_light = {sky_void = "sky_void_face"},
			heaven_blood = {sky_void = "sky_void_face"},
			heaven_fissure = {sky_void = "sky_void_face"},
			heaven_gold = {sky_void = "sky_void_face"},
			heaven_marble = {sky_void = "sky_void_face"},
			heaven_plaza = {sky_void = "sky_void_face"},
			hell_base = {["*"] = "hell_base_edge"}
		},
		-- most pieces of hell_base_edge show grey rock, not the lava cobble: every lava pool and patch of hell stood in a
		-- grey frame. From client pair 103 the lava cobble lays the dark crust of the library nature (cfg.nature.pieces)
		-- instead; below it nothing here is read and every held plan keeps its bytes
		rim = {pair = 103, borders = {hell_base = "nat_crust_edge"}},
		pieces = {
			hell_base_edge = {n = 49423, e = 49424, s = 49425, w = 49426, cnw = 49427, cne = 49428, csw = 49429, cse = 49430,
				dnw = 49431, dne = 49432, dse = 49433, dsw = 49434}
		},
		walls = {},
		themes = {
			-- heaven (biomes sky_heaven, sky_heaven_hall): misted white marble over the void, the gold filigree of the
			-- temple, holy mosaic, radiant gold, cloud stone, gold plate and the plaza in patches, blood and a torn floor
			-- rare; feathers, cloud puffs and O857 feathers on the floor, fallen columns, marble blocks, gold piles and
			-- the O857 pillars in the way, banners, the sun idol, a fountain, an obelisk, angel reliefs, a gold disc and
			-- the ruined marble and ivory walls as props, the holy wisp, the halo and the altar for light
			sky_heaven = {
				floor = "heaven_marble", rock = "sky_void", rimWidth = 2, wall = "sky",
				roomFloors = {"heaven_marble", "heaven_temple", "heaven_holy"}, bossFloor = "heaven_light",
				patches = {
					{family = "heaven_temple", share = 0.07, radius = {2, 4}},
					{family = "heaven_light", share = 0.05, radius = {2, 3}},
					{family = "heaven_holy", share = 0.04, radius = {2, 3}},
					{family = "heaven_cloud", share = 0.05, radius = {2, 4}},
					{family = "heaven_gold", share = 0.03, radius = {1, 3}},
					{family = "heaven_plaza", share = 0.04, radius = {2, 3}},
					{family = "heaven_blood", share = 0.02, radius = {1, 2}},
					{family = "heaven_fissure", share = 0.02, radius = {1, 2}}
				},
				decor = {
					share = 0.07,
					scatter = {{49415, 3}, {49416, 3}, {49417, 2}, {49418, 2}, {49419, 1}, {49352, 3}, {49353, 1}},
					clusters = {
						{per1000 = 4, size = {3, 5}, radius = 1, items = {{49415, 2}, {49416, 2}, {49352, 2}}},
						{per1000 = 3, size = {2, 4}, radius = 1, items = {{49417, 1}, {49418, 1}, {49419, 1}}}
					}
				},
				obstacles = {share = 0.008, items = {{49402, 2}, {49403, 2}, {49404, 1}, {49405, 1}, {49406, 1}, {49349, 2},
					{49350, 1}}},
				lights = {per100 = 2, spacing = 7, items = {{49420, 3}, {49357, 1}, {49359, 1}}},
				props = {per100 = 2, spacing = 5, items = {{49408, 2}, {49409, 2}, {49411, 1}, {49407, 1}, {49410, 1}, {49412, 1},
					{49413, 1}, {49414, 1}, {49395, 1}, {49396, 1}, {49397, 1}, {49398, 1}, {49399, 1}, {49400, 1}, {49401, 1}}}
			},
			-- hell (biomes hell_pit, hell_pit_cave, hell_hall): lava cobble round a lava sea, cracked rock, the vein web,
			-- bone, gore, blood lotus, the forge grate, thorns and red obsidian in patches, lava pools; blood, vines and
			-- smoke on the floor, dead trees, rock spikes, boulders, bones, tombs, roots, caltrops, a dragon skeleton, a
			-- blood spire, a blood crystal, a thorn spike, a lava splash and skull piles in the way, flames, pyres, a
			-- tormented orb and a gate glow for light, a torture wheel, coffins, a blood altar and the demon seal as props
			hell_pit = {
				floor = "hell_base", rock = "hell_lava", rimWidth = 2, wall = "darkstone",
				roomFloors = {"hell_base", "hell_obsidian", "hell_bone"}, bossFloor = "hell_gore",
				patches = {
					{family = "hell_crack", share = 0.06, radius = {2, 4}},
					{family = "hell_net", share = 0.04, radius = {2, 3}},
					{family = "hell_bone", share = 0.04, radius = {2, 3}},
					{family = "hell_gore", share = 0.03, radius = {1, 3}},
					{family = "hell_lotus", share = 0.02, radius = {1, 2}},
					{family = "hell_forge", share = 0.02, radius = {1, 2}},
					{family = "hell_thorn", share = 0.03, radius = {2, 3}},
					{family = "hell_obsidian", share = 0.04, radius = {2, 4}}
				},
				pools = {{family = "hell_lava", share = 0.03, radius = {1, 3}}},
				decor = {
					share = 0.07,
					scatter = {{49485, 3}, {49486, 3}, {49487, 2}, {49488, 2}, {49489, 2}, {49493, 1}, {49494, 1}},
					clusters = {
						{per1000 = 5, size = {3, 5}, radius = 1, items = {{49485, 2}, {49486, 2}, {49487, 1}}},
						{per1000 = 3, size = {2, 3}, radius = 1, items = {{49488, 1}, {49489, 1}}}
					}
				},
				obstacles = {share = 0.012, items = {{49443, 2}, {49447, 2}, {49449, 2}, {49444, 1}, {49445, 1}, {49446, 1},
					{49448, 1}, {49450, 1}, {49451, 2}, {49452, 2}, {49453, 1}, {49454, 2}, {49455, 1}, {49456, 2}, {49457, 2},
					{49458, 2}, {49459, 1}, {49460, 1}, {49461, 1}, {49462, 1}, {49463, 1}, {49464, 1}, {49465, 1}, {49466, 1},
					{49467, 1}, {49469, 2}, {49472, 1}, {49473, 1}, {49474, 1}, {49475, 1}, {49476, 1}, {49477, 1}, {49478, 1},
					{49479, 1}, {49480, 1}, {49481, 1}, {49482, 2}}},
				lights = {per100 = 2.5, spacing = 6, items = {{49491, 3}, {49492, 2}, {49470, 1}, {49471, 1}, {49495, 1},
					{49490, 1}}},
				props = {per100 = 1.5, spacing = 5, items = {{49468, 1}, {49483, 2}, {49484, 1}, {49496, 1}}}
			}
		}
	},

	-- the swamp, water, lava and fire of client pair 103 chosen from the owner's sprite library (O880, owner 2026-12-06
	-- "Pode importar pântano, água, lava e tochas da biblioteca"; client/tools/sprites/gen_library_nature.py; ids:
	-- data/lib/chaos_library_nature_ids.lua, server id = client id + 4000). areagen_core.lua "sky (O857)" merges these
	-- parts alone (no sky part) only for a def of one of `themes` here and only with opts.clientPair at least `pair`; a def
	-- of any other theme never touches them: every held plan keeps its bytes. z: the deep water and the lava lowest (the
	-- floors lay their edge on them), the bog and the crusts in the middle, the patches over them (each lays its own edge
	-- on what lies under it), the boardwalk and the cooled lava without an edge on top.
	nature = {
		pair = 103,
		families = {
			nat_lava = {z = 40, grounds = {{50192, 3}, {50193, 3}, {50195, 3}, {50196, 3}, {50194, 2}, {50185, 2}, {50186, 1},
				{50187, 1}, {50188, 1}, {50189, 1}, {50190, 1}, {50191, 1}, {50197, 1}}, walk = false},
			nat_redlava = {z = 45, grounds = {{50198, 1}}, walk = false},
			nat_blackwater = {z = 50, grounds = {{50119, 3}, {50120, 2}, {50121, 2}, {50122, 2}, {50123, 1}, {50124, 1},
				{50125, 1}, {50126, 1}, {50127, 1}, {50128, 1}}, walk = false},
			nat_greenwater = {z = 55, grounds = {{50129, 2}, {50130, 2}, {50131, 1}, {50132, 1}, {50133, 1}}, walk = false},
			nat_deepwater = {z = 57, grounds = {{50136, 1}}, walk = false},
			nat_coldwater = {z = 58, grounds = {{50137, 2}, {50138, 1}}, walk = false},
			nat_bog = {z = 5100, grounds = {{50032, 1}}},
			nat_bogwater = {z = 5110, grounds = {{50090, 2}, {50091, 1}}},
			nat_mud = {z = 5120, grounds = {{50070, 2}, {50071, 2}, {50072, 1}, {50073, 1}, {50074, 1}, {50075, 1}, {50076, 1},
				{50077, 1}}},
			nat_slime = {z = 5130, grounds = {{50104, 2}, {50105, 1}, {50106, 2}}},
			nat_moss = {z = 5140, grounds = {{50045, 1}}},
			nat_boardwalk = {z = 5190, grounds = {{50139, 2}, {50140, 2}, {50141, 1}, {50142, 1}, {50143, 1}}},
			nat_crust = {z = 5200, grounds = {{50157, 1}}},
			nat_ember = {z = 5205, grounds = {{50184, 1}}},
			nat_magma = {z = 5210, grounds = {{50144, 1}}},
			nat_ash = {z = 5220, grounds = {{50170, 1}}},
			nat_cooled = {z = 5290, grounds = {{50183, 1}}}
		},
		-- every swamp floor lays its own edge on what lies under it (the moss its roots on the bog); in the lava field the
		-- crust, the magma crust and the ash lay theirs on the lava and on the lower crusts
		borders = {
			nat_bog = {["*"] = "nat_bog_edge"},
			nat_bogwater = {["*"] = "nat_bogwater_edge"},
			nat_mud = {["*"] = "nat_mud_edge"},
			nat_slime = {["*"] = "nat_slime_edge"},
			nat_moss = {nat_bog = "nat_moss_roots", ["*"] = "nat_moss_edge"},
			nat_crust = {["*"] = "nat_crust_edge"},
			nat_magma = {["*"] = "nat_magma_edge"},
			nat_ash = {["*"] = "nat_ash_edge"}
		},
		pieces = {
			nat_bog_edge = {n = 50033, e = 50034, s = 50035, w = 50036, cnw = 50037, cne = 50038, csw = 50039, cse = 50040,
				dnw = 50041, dne = 50042, dse = 50043, dsw = 50044},
			nat_moss_edge = {n = 50046, e = 50047, s = 50048, w = 50049, cnw = 50050, cne = 50051, csw = 50052, cse = 50053,
				dnw = 50054, dne = 50055, dse = 50056, dsw = 50057},
			nat_moss_roots = {n = 50058, e = 50059, s = 50060, w = 50061, cnw = 50062, cne = 50063, csw = 50064, cse = 50065,
				dnw = 50066, dne = 50067, dse = 50068, dsw = 50069},
			nat_mud_edge = {n = 50078, e = 50079, s = 50080, w = 50081, cnw = 50082, cne = 50083, csw = 50084, cse = 50085,
				dnw = 50086, dne = 50087, dse = 50088, dsw = 50089},
			nat_bogwater_edge = {n = 50092, e = 50093, s = 50094, w = 50095, cnw = 50096, cne = 50097, csw = 50098, cse = 50099,
				dnw = 50100, dne = 50101, dse = 50102, dsw = 50103},
			nat_slime_edge = {n = 50107, e = 50108, s = 50109, w = 50110, cnw = 50111, cne = 50112, csw = 50113, cse = 50114,
				dnw = 50115, dne = 50116, dse = 50117, dsw = 50118},
			nat_magma_edge = {n = 50145, e = 50146, s = 50147, w = 50148, cnw = 50149, cne = 50150, csw = 50151, cse = 50152,
				dnw = 50153, dne = 50154, dse = 50155, dsw = 50156},
			nat_crust_edge = {n = 50158, e = 50159, s = 50160, w = 50161, cnw = 50162, cne = 50163, csw = 50164, cse = 50165,
				dnw = 50166, dne = 50167, dse = 50168, dsw = 50169},
			nat_ash_edge = {n = 50171, e = 50172, s = 50173, w = 50174, cnw = 50175, cne = 50176, csw = 50177, cse = 50178,
				dnw = 50179, dne = 50180, dse = 50181, dsw = 50182}
		},
		walls = {},
		themes = {
			-- a bog (biomes swamp_bog, swamp_bog_cave): bog ground round black water, moss with roots, sandy mud, shallow
			-- bog water and slime in patches, green and deep water as pools; marsh bushes and stones on the floor, the
			-- hanging vine and rocks in the way, braziers and flames for light, dead wood as props, the boardwalk in the rooms
			swamp_bog = {
				floor = "nat_bog", rock = "nat_blackwater", rimWidth = 2, wall = "darkstone",
				roomFloors = {"nat_bog", "nat_moss", "nat_boardwalk"}, bossFloor = "nat_moss",
				patches = {
					{family = "nat_moss", share = 0.08, radius = {2, 4}},
					{family = "nat_mud", share = 0.06, radius = {2, 3}},
					{family = "nat_bogwater", share = 0.05, radius = {2, 3}},
					{family = "nat_slime", share = 0.03, radius = {1, 2}}
				},
				pools = {{family = "nat_greenwater", share = 0.03, radius = {1, 3}},
					{family = "nat_deepwater", share = 0.01, radius = {1, 2}}},
				decor = {
					share = 0.06,
					scatter = {{50135, 4}, {3610, 3}, {3611, 2}, {3612, 3}, {3613, 2}},
					clusters = {
						{per1000 = 5, size = {3, 5}, radius = 1, items = {{50135, 3}, {3610, 1}}}
					}
				},
				obstacles = {share = 0.01, items = {{50134, 3}, {1356, 1}, {1357, 1}, {1358, 1}}},
				lights = {per100 = 1.5, spacing = 7, items = {{50213, 2}, {50214, 1}, {50218, 2}, {50215, 1}}},
				props = {per100 = 1, spacing = 6, items = {{36182, 2}, {36238, 2}, {36190, 1}, {36166, 1}}}
			},
			-- a lava field (biomes lava_field, lava_field_cave): the ember crust round a lava sea, magma crust, ash and ember
			-- rock in patches, cooled lava in the rooms, red lava as pools; stones on the floor, lava falls, crust slabs and
			-- rocks in the way, braziers, flames and the fire pit for light, ash rocks as props (O1194: never the banners
			-- nat_banner_*, wall pieces that lay on the floor like towels and blocked the way)
			lava_field = {
				floor = "nat_crust", rock = "nat_redlava", rimWidth = 2, wall = "darkstone",
				roomFloors = {"nat_crust", "nat_cooled", "nat_ash"}, bossFloor = "nat_cooled",
				patches = {
					{family = "nat_magma", share = 0.07, radius = {2, 4}},
					{family = "nat_ash", share = 0.06, radius = {2, 4}},
					{family = "nat_ember", share = 0.04, radius = {1, 3}},
					{family = "nat_cooled", share = 0.03, radius = {1, 2}}
				},
				pools = {{family = "nat_redlava", share = 0.02, radius = {1, 2}}},
				decor = {
					share = 0.05,
					scatter = {{3610, 4}, {3611, 3}, {3612, 4}, {3613, 3}, {3614, 2}},
					clusters = {
						{per1000 = 4, size = {3, 5}, radius = 1, items = {{3610, 3}, {3611, 3}, {3613, 2}}}
					}
				},
				obstacles = {share = 0.012, items = {{50199, 1}, {50200, 1}, {50201, 1}, {50202, 1}, {50203, 1}, {50204, 1},
					{50205, 1}, {50206, 1}, {50207, 1}, {50208, 2}, {50209, 2}, {50210, 2}, {1356, 1}, {1358, 1}}},
				lights = {per100 = 2.5, spacing = 6, items = {{50211, 2}, {50212, 2}, {50216, 2}, {50217, 2}, {50215, 1}}},
				props = {per100 = 1, spacing = 6, items = {{9419, 3}, {9420, 3}, {1358, 1}}}
			}
		}
	},

	-- the abyss and the astral heaven of client pair 123 (O1121), drawn by code (client/tools/sprites/gen_two_realms.py) and
	-- installed as objects of the Forge (data/items/forge_objects.csv, step forgeobjects). areagen_core.lua skyPart merges
	-- these parts alone, only for a def of one of the two themes and only with opts.clientPair at least `pair`. z: the
	-- night under every floor, so the marble hangs its edge into it and the cloud heaps over both; the magma OVER the basalt
	-- and the grate (its glowing rim lies on the floor beside it), under the flesh and the soul ice, which grow over all.
	tworealms = {
		pair = 123,
		families = {
			as_stars = {z = 60, grounds = {{52546, 1}}, walk = false},
			as_marble = {z = 5400, grounds = {{52532, 1}}},
			as_cloud = {z = 5410, grounds = {{52533, 1}}},
			ab_floor = {z = 5420, grounds = {{52490, 1}}},
			ab_ember = {z = 5421, grounds = {{52491, 1}}},
			ab_grate = {z = 5422, grounds = {{52531, 1}}},
			ab_magma = {z = 5430, grounds = {{52492, 1}}, walk = false},
			ab_flesh = {z = 5440, grounds = {{52505, 1}}},
			ab_souls = {z = 5450, grounds = {{52518, 1}}}
		},
		borders = {
			as_marble = {as_stars = "as_marble_edge"},
			as_cloud = {["*"] = "as_cloud_edge"},
			ab_magma = {["*"] = "ab_magma_edge"},
			ab_flesh = {["*"] = "ab_flesh_edge"},
			ab_souls = {["*"] = "ab_souls_edge"}
		},
		pieces = {
			as_marble_edge = {n = 52547, e = 52548, s = 52549, w = 52550, cnw = 52551, cne = 52552, csw = 52553, cse = 52554,
				dnw = 52555, dne = 52556, dse = 52557, dsw = 52558},
			as_cloud_edge = {n = 52534, e = 52535, s = 52536, w = 52537, cnw = 52538, cne = 52539, csw = 52540, cse = 52541,
				dnw = 52542, dne = 52543, dse = 52544, dsw = 52545},
			ab_magma_edge = {n = 52493, e = 52494, s = 52495, w = 52496, cnw = 52497, cne = 52498, csw = 52499, cse = 52500,
				dnw = 52501, dne = 52502, dse = 52503, dsw = 52504},
			ab_flesh_edge = {n = 52506, e = 52507, s = 52508, w = 52509, cnw = 52510, cne = 52511, csw = 52512, cse = 52513,
				dnw = 52514, dne = 52515, dse = 52516, dsw = 52517},
			ab_souls_edge = {n = 52519, e = 52520, s = 52521, w = 52522, cnw = 52523, cne = 52524, csw = 52525, cse = 52526,
				dnw = 52527, dne = 52528, dse = 52529, dsw = 52530}
		},
		walls = {
			abyss_glass = {horizontal = {{52569, 1}}, vertical = {{52570, 1}}, corner = {{52571, 1}}, pole = {{52572, 1}}},
			abyss_rib = {horizontal = {{52573, 1}}, vertical = {{52574, 1}}, corner = {{52575, 1}}, pole = {{52576, 1}}},
			astral_marble = {horizontal = {{52577, 1}}, vertical = {{52578, 1}}, corner = {{52579, 1}}, pole = {{52580, 1}}}
		},
		themes = {
			-- the abyss (biomes burning_abyss, _cave, _hall): basalt round a sea of magma, embers in its cracks, living flesh
			-- with egg sacs and maws, the ice of the drowned; skulls and claws on the floor, spikes, ribs and gibbets in the way
			burning_abyss = {
				floor = "ab_floor", rock = "ab_magma", rimWidth = 2, wall = "abyss_glass",
				roomFloors = {"ab_floor", "ab_ember", "ab_grate"}, bossFloor = "ab_ember",
				patches = {
					{family = "ab_ember", share = 0.10, radius = {2, 4}},
					{family = "ab_flesh", share = 0.09, radius = {2, 5}},
					{family = "ab_souls", share = 0.05, radius = {2, 4}}
				},
				pools = {{family = "ab_magma", share = 0.04, radius = {1, 3}}},
				decor = {
					share = 0.03,
					scatter = {{52581, 4}, {52585, 3}, {52590, 1}},
					clusters = {
						{per1000 = 4, size = {2, 4}, radius = 1, items = {{52581, 3}, {52585, 1}}}
					}
				},
				obstacles = {share = 0.02, items = {{52583, 3}, {52584, 2}, {52582, 3}, {52589, 3}, {52593, 2}, {52586, 2}, {52588, 1}}},
				lights = {per100 = 1.6, spacing = 7, items = {{52587, 4}, {52592, 2}}},
				props = {per100 = 0.3, spacing = 12, items = {{52591, 2}, {52596, 1}}}
			},
			-- the astral heaven (biomes astral_heaven, _cave, _hall): marble islands over the starry night, clouds heaped on
			-- them; feathers on the floor, columns, angels, crystals and still water in the way
			astral_heaven = {
				floor = "as_marble", rock = "as_stars", rimWidth = 2, wall = "astral_marble",
				roomFloors = {"as_marble", "as_cloud"}, bossFloor = "as_marble",
				patches = {{family = "as_cloud", share = 0.14, radius = {2, 5}}},
				pools = {{family = "as_stars", share = 0.03, radius = {1, 3}}},
				decor = {
					share = 0.015,
					scatter = {{52612, 1}},
					clusters = {{per1000 = 1, size = {2, 3}, radius = 1, items = {{52612, 1}}}}
				},
				obstacles = {share = 0.015, items = {{52597, 4}, {52598, 3}, {52607, 3}, {52608, 2}, {52606, 2}, {52601, 1}, {52602, 1}, {52604, 1}}},
				lights = {per100 = 1.4, spacing = 7, items = {{52605, 1}}},
				props = {per100 = 0.3, spacing = 12, items = {{52603, 3}, {52600, 2}, {52599, 1}, {52611, 1}}}
			}
		}
	},

	-- the land of rot and the blighted crypt of client pair 125 (O1170), drawn by code (client/tools/sprites/gen_rot_realms.py)
	-- and installed as objects of the Forge, merged like `tworealms` above. z: the sea of blood under everything, the meat over
	-- the grey rock and both over the blood; the acid under the crypt's slabs and paving, which hang their stone edge over it,
	-- the leaf mat over all. The walls rot_flesh and rot_root and the acid's own rim (rot_acid_edge) are for the map editors.
	rotrealms = {
		pair = 125,
		families = {
			rl_blood = {z = 61, grounds = {{52639, 1}}, walk = false},
			rl_ash = {z = 5460, grounds = {{52626, 1}}},
			rl_meat = {z = 5461, grounds = {{52613, 1}}},
			tc_acid = {z = 62, grounds = {{52667, 1}}, walk = false},
			tc_flags = {z = 5470, grounds = {{52640, 1}}},
			tc_cobble = {z = 5471, grounds = {{52641, 1}}},
			tc_moss = {z = 5480, grounds = {{52654, 1}}}
		},
		borders = {
			rl_ash = {["*"] = "rot_ash_edge"},
			rl_meat = {["*"] = "rot_meat_edge"},
			tc_flags = {tc_acid = "rot_pool_edge"},
			tc_cobble = {tc_acid = "rot_pool_edge", ["*"] = "rot_cobble_edge"},
			tc_moss = {["*"] = "rot_moss_edge"}
		},
		pieces = {
			rot_ash_edge = {n = 52627, e = 52628, s = 52629, w = 52630, cnw = 52631, cne = 52632, csw = 52633, cse = 52634,
				dnw = 52635, dne = 52636, dse = 52637, dsw = 52638},
			rot_meat_edge = {n = 52614, e = 52615, s = 52616, w = 52617, cnw = 52618, cne = 52619, csw = 52620, cse = 52621,
				dnw = 52622, dne = 52623, dse = 52624, dsw = 52625},
			rot_pool_edge = {n = 52680, e = 52681, s = 52682, w = 52683, cnw = 52684, cne = 52685, csw = 52686, cse = 52687,
				dnw = 52688, dne = 52689, dse = 52690, dsw = 52691},
			rot_cobble_edge = {n = 52642, e = 52643, s = 52644, w = 52645, cnw = 52646, cne = 52647, csw = 52648, cse = 52649,
				dnw = 52650, dne = 52651, dse = 52652, dsw = 52653},
			rot_moss_edge = {n = 52655, e = 52656, s = 52657, w = 52658, cnw = 52659, cne = 52660, csw = 52661, cse = 52662,
				dnw = 52663, dne = 52664, dse = 52665, dsw = 52666},
			rot_acid_edge = {n = 52668, e = 52669, s = 52670, w = 52671, cnw = 52672, cne = 52673, csw = 52674, cse = 52675,
				dnw = 52676, dne = 52677, dse = 52678, dsw = 52679}
		},
		walls = {
			rot_rock = {horizontal = {{52700, 1}}, vertical = {{52701, 1}}, corner = {{52702, 1}}, pole = {{52703, 1}}},
			rot_flesh = {horizontal = {{52704, 1}}, vertical = {{52705, 1}}, corner = {{52706, 1}}, pole = {{52707, 1}}},
			rot_root = {horizontal = {{52708, 1}}, vertical = {{52709, 1}}, corner = {{52710, 1}}, pole = {{52711, 1}}},
			blight_crypt = {horizontal = {{52712, 1}}, vertical = {{52713, 1}}, corner = {{52714, 1}}, pole = {{52715, 1}}}
		},
		themes = {
			-- the land of rot (biomes rot_land, _cave, _hall): dead meat over grey rock by a sea of blood; drops of rot, sores and
			-- mouths on the ground, rib cages with a heart, husks, eye stalks, sinew trees and tusks in the way
			rot_land = {
				floor = "rl_meat", rock = "rl_blood", rimWidth = 2, wall = "rot_rock",
				roomFloors = {"rl_meat", "rl_ash"}, bossFloor = "rl_meat",
				patches = {{family = "rl_ash", share = 0.16, radius = {2, 5}}},
				pools = {{family = "rl_blood", share = 0.05, radius = {1, 3}}},
				decor = {
					share = 0.03,
					scatter = {{52728, 4}, {52729, 4}, {52730, 3}, {52718, 2}, {52721, 2}, {52720, 1}},
					clusters = {
						{per1000 = 4, size = {2, 4}, radius = 1, items = {{52728, 2}, {52729, 2}, {52718, 1}}}
					}
				},
				obstacles = {share = 0.022, items = {{52727, 3}, {52731, 3}, {52732, 3}, {52723, 2}, {52722, 1}, {52724, 1}, {52725, 1}}},
				lights = {per100 = 1.6, spacing = 6, items = {{52716, 2}, {52719, 2}, {52717, 2}, {52726, 3}}},
				props = {per100 = 0.5, spacing = 10, items = {{52716, 2}, {52719, 2}, {52722, 1}}}
			},
			-- the blighted crypt (biomes blight_crypt, _cave, _hall): green slabs and paving round pools of seething acid, mats of
			-- dark leaves, blooms that watch, acid lanterns, broken pillars; the blight matron stands alone
			blight_crypt = {
				floor = "tc_flags", rock = "tc_acid", rimWidth = 2, wall = "blight_crypt",
				roomFloors = {"tc_flags", "tc_cobble"}, bossFloor = "tc_cobble",
				patches = {
					{family = "tc_cobble", share = 0.18, radius = {3, 5}},
					{family = "tc_moss", share = 0.10, radius = {2, 4}}
				},
				pools = {{family = "tc_acid", share = 0.05, radius = {1, 3}}},
				decor = {
					share = 0.012,
					scatter = {{52740, 2}, {52741, 1}},
					clusters = {{per1000 = 2, size = {2, 3}, radius = 2, items = {{52740, 2}, {52741, 1}}}}
				},
				obstacles = {share = 0.018, items = {{52738, 4}, {52737, 3}, {52735, 2}, {52736, 2}, {52742, 2}}},
				lights = {per100 = 1.6, spacing = 6, items = {{52744, 4}, {52739, 3}, {52743, 1}}},
				props = {per100 = 0.4, spacing = 12, items = {{52735, 2}, {52743, 2}, {52747, 1}}}
			}
		}
	},

	-- the sky island kit of client pair 104 (O885), a purchased 32 px kit recoloured by code to the ruined heaven
	-- (client/tools/sprites/gen_sky_kit.py; ids: data/lib/chaos_sky_kit_ids.lua, server id = client id + 4000). The kit's
	-- own edges: the cloud rim over the dusk void and the withered grass and dead olive edges over any lower floor (19 piece
	-- sets, the planner's 12 here). areagen_core.lua "sky (O857)" merges these parts only for the theme sky_isle here, and
	-- for sky_ruin and sky_heaven only with opts.clientPair at least `pair`: then the theme is the O857 / O863 theme with
	-- the `overlays` entry laid over it (the kit void as the rock under a wider rim, the cloud rim as every floor's edge over
	-- it (`borderAdds`), the kit grounds as patches, the ruined kit props, a dock bell and cloud rafts at the edges). Below
	-- pair 104 neither cfg nor the themes change, so every held plan keeps its bytes. z: the kit void under the O857 void,
	-- the marble terrace, the cloud and the meander path low (the others lay their edges on them), the olive and the grass
	-- over every sky floor (their edges lie on the marble, the blood and the rot).
	skykit = {
		pair = 104,
		families = {
			kit_void = {z = 35, grounds = {{50237, 1}}, walk = false},
			kit_marble = {z = 3050, grounds = {{50232, 1}}},
			kit_cloud = {z = 3060, grounds = {{50236, 1}}},
			kit_goldpath = {z = 3070, grounds = {{50233, 1}}},
			kit_olive = {z = 3550, grounds = {{50235, 1}}},
			kit_grass = {z = 3560, grounds = {{50234, 1}}}
		},
		borders = {
			-- the cloud and the meander path have no edge of their own in the kit: lips of their own colour close them on the
			-- floors below (the O857 cloud and marble border shapes recoloured to the kit ground's ramp, gen_sky_kit.py SHAPED;
			-- every ground to ground contact carries a set, owner 2026-12-06)
			kit_marble = {kit_void = "kit_cloud_rim"},
			kit_cloud = {kit_void = "kit_cloud_rim", ["*"] = "kit_cloud_lip"},
			kit_goldpath = {kit_void = "kit_cloud_rim", ["*"] = "kit_goldpath_lip"},
			kit_olive = {kit_void = "kit_cloud_rim", ["*"] = "kit_olive_edge"},
			kit_grass = {kit_void = "kit_cloud_rim", ["*"] = "kit_grass_edge"}
		},
		-- the O857 and O863 floors over the kit void: the kit's cloud rim (added beside their own rules, never in place of one)
		borderAdds = {
			sky_cloud = {kit_void = "kit_cloud_rim"}, sky_marble = {kit_void = "kit_cloud_rim"},
			sky_ash = {kit_void = "kit_cloud_rim"}, sky_rot = {kit_void = "kit_cloud_rim"}, sky_blood = {kit_void = "kit_cloud_rim"},
			heaven_cloud = {kit_void = "kit_cloud_rim"}, heaven_temple = {kit_void = "kit_cloud_rim"},
			heaven_holy = {kit_void = "kit_cloud_rim"}, heaven_light = {kit_void = "kit_cloud_rim"},
			heaven_blood = {kit_void = "kit_cloud_rim"}, heaven_fissure = {kit_void = "kit_cloud_rim"},
			heaven_gold = {kit_void = "kit_cloud_rim"}, heaven_marble = {kit_void = "kit_cloud_rim"},
			heaven_plaza = {kit_void = "kit_cloud_rim"}
		},
		pieces = {
			kit_cloud_rim = {n = 50238, e = 50239, s = 50240, w = 50241, cnw = 50242, cne = 50243, csw = 50244, cse = 50245,
				dnw = 50246, dne = 50247, dse = 50248, dsw = 50249},
			kit_grass_edge = {n = 50257, e = 50258, s = 50259, w = 50260, cnw = 50261, cne = 50262, csw = 50263, cse = 50264,
				dnw = 50265, dne = 50266, dse = 50267, dsw = 50268},
			kit_olive_edge = {n = 50276, e = 50277, s = 50278, w = 50279, cnw = 50280, cne = 50281, csw = 50282, cse = 50283,
				dnw = 50284, dne = 50285, dse = 50286, dsw = 50287},
			kit_cloud_lip = {n = 50363, e = 50364, s = 50365, w = 50366, cnw = 50367, cne = 50368, csw = 50369, cse = 50370,
				dnw = 50371, dne = 50372, dse = 50373, dsw = 50374},
			kit_goldpath_lip = {n = 50375, e = 50376, s = 50377, w = 50378, cnw = 50379, cne = 50380, csw = 50381, cse = 50382,
				dnw = 50383, dne = 50384, dse = 50385, dsw = 50386}
		},
		walls = {},
		themes = {
			-- the sky isle (biome sky_isle): the ashen marble terrace over the dusk void under its cloud rim, withered grass,
			-- dead olive floor, the tarnished meander path and the cloud in patches; O857 feathers and blood on the floor,
			-- broken and snapped columns, toppled and cracked statues, burnt and withered trees and raised marble blocks in
			-- the way, lanterns and the altar for light, urns, the fountain, banners, ruined temple steps and a dock bell as
			-- props, cloud rafts moored at the edges
			sky_isle = {
				floor = "kit_marble", rock = "kit_void", rimWidth = 4, wall = "sky",
				roomFloors = {"kit_marble", "kit_goldpath", "kit_olive"}, bossFloor = "kit_goldpath",
				patches = {
					{family = "kit_grass", share = 0.10, radius = {2, 4}},
					{family = "kit_olive", share = 0.06, radius = {2, 3}},
					{family = "kit_goldpath", share = 0.03, radius = {1, 2}},
					{family = "kit_cloud", share = 0.03, radius = {1, 3}}
				},
				decor = {
					share = 0.05,
					scatter = {{49352, 3}, {49355, 2}, {49353, 1}, {49356, 1}},
					clusters = {{per1000 = 3, size = {2, 4}, radius = 1, items = {{49352, 2}, {49355, 1}}}}
				},
				obstacles = {share = 0.012, items = {{50316, 1}, {50317, 2}, {50349, 2}, {50350, 2}, {50351, 2}, {50352, 1},
					{50353, 1}, {50354, 1}, {50323, 1}, {50324, 1}, {50357, 1}, {50358, 1}, {50359, 1}, {50360, 1}, {50295, 1},
					{50309, 1}}},
				lights = {per100 = 1.5, spacing = 7, items = {{50326, 3}, {50315, 1}}},
				props = {per100 = 1.5, spacing = 6, items = {{50327, 2}, {50329, 1}, {50330, 1}, {50331, 1}, {50355, 1}, {50356, 1},
					{50328, 1}, {50346, 1}}},
				rafts = {per1000 = 4, spacing = 8, items = {{50361, 3}, {50362, 2}}}
			},
			-- the sky valley (owner 2026-12-17 "faz o céu com o kit ... um pouco de sangue e destruição"): the campaign's open
			-- sky. The kit's void, cloud rim, grass, gold path, columns, statues, trees, lanterns, urns and rafts over the
			-- white O857 marble, with a touch of blood, ash and ruin. A new theme: the plans of sky_isle keep their bytes.
			sky_valley = {
				-- owner 2026-12-17 "É pra usar os tiles brancos no céu. Juntamente com alguns doodads e decorações douradas":
				-- the white sky marble of O857 as the floor, the white heaven marble, the gold filigree of the temple and
				-- the radiant gold of O863 in patches and as room floors; gold rubble, gold piles, gold banners, the sun
				-- idol, the obelisk, the angel reliefs, the gold disc and the halo; kit columns and statues in the way,
				-- blood and ash kept as a touch
				floor = "sky_marble", rock = "kit_void", rimWidth = 4, wall = "sky",
				roomFloors = {"heaven_marble", "heaven_temple", "sky_marble"}, bossFloor = "heaven_gold",
				patches = {
					{family = "heaven_marble", share = 0.06, radius = {2, 4}},
					{family = "heaven_temple", share = 0.05, radius = {1, 3}},
					{family = "heaven_gold", share = 0.03, radius = {1, 2}},
					{family = "kit_cloud", share = 0.03, radius = {1, 3}},
					{family = "sky_blood", share = 0.01, radius = {1, 1}},
					{family = "sky_ash", share = 0.01, radius = {1, 2}}
				},
				decor = {
					share = 0.06,
					scatter = {{49353, 6}, {49352, 3}, {49415, 1}, {49416, 1}, {49355, 1}, {49377, 1}},
					clusters = {
						{per1000 = 6, size = {3, 5}, radius = 1, items = {{49353, 3}, {49415, 1}, {49416, 1}}},
						{per1000 = 2, size = {2, 3}, radius = 1, items = {{49355, 2}, {49377, 2}, {49354, 1}}}
					}
				},
				obstacles = {share = 0.008, items = {{49405, 3}, {49406, 3}, {50316, 2}, {50317, 1}, {50349, 1}, {49402, 2},
					{50353, 1}, {50354, 1}, {49349, 1}}},
				lights = {per100 = 2, spacing = 6, items = {{49357, 3}, {49420, 2}, {49411, 1}}},
				props = {per100 = 2, spacing = 5, items = {{49409, 3}, {49411, 2}, {49410, 2}, {49412, 2}, {49413, 2},
					{49414, 2}, {49408, 1}, {49407, 1}, {49373, 1}}},
				rafts = {per1000 = 3, spacing = 9, items = {{50361, 3}, {50362, 2}}}
			}
		},
		-- the cells of a cloud raft item (rafts: one item on the rock tile south-east of its cells)
		raftCells = {[50361] = {3, 2}, [50362] = {2, 2}},
		-- sky_ruin and sky_heaven at pair 104: scalars replace the base theme's, add* lists join the end of the base lists
		overlays = {
			sky_ruin = {
				rock = "kit_void", rimWidth = 4,
				addPatches = {
					{family = "kit_marble", share = 0.04, radius = {2, 3}},
					{family = "kit_olive", share = 0.03, radius = {1, 3}},
					{family = "kit_grass", share = 0.03, radius = {2, 3}},
					{family = "kit_cloud", share = 0.02, radius = {1, 2}}
				},
				addObstacles = {{50349, 2}, {50350, 2}, {50351, 2}, {50352, 1}, {50353, 1}, {50357, 1}, {50358, 1}, {50359, 1},
					{50360, 1}, {50295, 1}, {50309, 1}},
				addProps = {{50354, 1}, {50355, 1}, {50356, 1}, {50346, 1}},
				rafts = {per1000 = 3, spacing = 9, items = {{50361, 3}, {50362, 2}}}
			},
			sky_heaven = {
				rock = "kit_void", rimWidth = 4,
				addPatches = {
					{family = "kit_marble", share = 0.04, radius = {2, 3}},
					{family = "kit_grass", share = 0.04, radius = {2, 3}},
					{family = "kit_goldpath", share = 0.02, radius = {1, 2}}
				},
				addObstacles = {{50316, 1}, {50317, 1}, {50349, 2}, {50350, 1}, {50352, 1}, {50353, 1}, {50354, 1}, {50323, 1},
					{50324, 1}, {50325, 1}, {50360, 1}},
				addProps = {{50327, 1}, {50329, 1}, {50355, 1}, {50346, 1}},
				addLights = {{50326, 2}},
				rafts = {per1000 = 3, spacing = 9, items = {{50361, 3}, {50362, 2}}}
			}
		}
	},

	items = {
		hole = 8972, -- large hole (floor change down, an item over the ground)
		ladder = 1386, -- ladder (stock "other/teleport.lua" action: up to the tile south of the hole)
		portal = 1387 -- magic forcefield (type teleport); entrance and exit carry the action ids above
	},

	-- Decoration fit (O428, owner report 2026-11-06, "some errors in the rift map"). Only an area whose def sets
	-- `decorFit` (the rifts, rift_layout_core.lua) uses it; every other area comes out as before. The client draws a
	-- WxH item up and to the left of its tile (a 1x2 brazier rises one tile, a 2x2 rock covers the tile west, north and
	-- north-west) and a 2x2 wall piece the same way (def.wallSize): the wall south, east or south-east of a floor tile
	-- draws over it. So with decorFit a piece stands only where its whole footprint is floor that no wall piece draws
	-- over, and a light or prop only on a tile whose ground and 8 neighbours are one family (no border piece, no lone
	-- patch tile under it). `sizes` = {w, h} per id (a dark tile name or a server id; measured: client/tools/sprites/
	-- gen_dark_tiles.py obj() calls); an id not listed takes the `defaults` of its class: the stock lights and props are
	-- not measured here (no client pair in git), so a light counts as 1x2 and a prop as 2x2 (the safe side: such a piece
	-- stands one tile off the walls it would be drawn over); scatter pieces and obstacles count as 1x1 unless listed.
	fit = {
		defaults = {lights = {1, 2}, props = {2, 2}, decor = {1, 1}, obstacles = {1, 1}},
		sizes = {
			brazier = {1, 2}, standing_torch = {1, 2}, ruined_pillar = {1, 2}, broken_pillar = {1, 1},
			rock_outcrop = {2, 2}, dead_tree = {2, 2}, twisted_tree = {2, 2}, dark_boulder = {1, 1},
			dead_bush = {1, 1}, blood_crystals = {1, 1}, glowcap_purple = {1, 1}, glowcap_teal = {1, 1},
			bone_pile = {1, 1}, rubble = {1, 1}
		}
	},

	-- ground families: grounds with their weights and the z order (the higher family draws its border over the lower)
	families = {
		cave = {z = 200, grounds = {{351, 6}, {352, 1}, {353, 1}, {354, 1}, {355, 1}}},
		cracks = {z = 100, grounds = {{5815, 1}}},
		lava = {z = 50, grounds = {{598, 7}, {599, 1}, {600, 1}, {601, 1}}, walk = false},
		mud = {z = 1100, grounds = {{11561, 1}}},
		earth = {z = 10500, grounds = {{101, 150}, {5711, 1}, {5712, 1}, {5713, 1}, {5714, 1}, {5715, 1}, {5716, 1},
			{5717, 1}, {5718, 1}, {5719, 1}, {5720, 1}, {5721, 1}, {5722, 1}, {5723, 1}, {5724, 1}, {5725, 1}, {5726, 1}},
			walk = false},
		mountain = {z = 9900, grounds = {{919, 1}}, walk = false},
		rockfloor = {z = 2000, grounds = {{9068, 1}, {9069, 1}, {9070, 1}, {9071, 1}, {9072, 1}, {9073, 1}}},
		basalt = {z = 5700, grounds = {{17625, 1}, {17626, 1}, {17627, 1}, {17628, 1}}},
		slate = {z = 1, grounds = {{10766, 25}, {10767, 20}, {10768, 20}, {10769, 10}, {10770, 5}, {10771, 3},
			{10772, 25}, {10773, 25}, {10774, 25}}, indoor = true},
		marble = {z = 1, grounds = {{407, 1}}, indoor = true},
		tiles = {z = 1, grounds = {{414, 1}}, indoor = true},
		flagstone = {z = 1, grounds = {{3152, 25}, {3153, 25}, {3154, 5}, {3155, 5}, {3156, 3}, {3157, 1}}, indoor = true},
		-- dark tile set (names, ids from ChaosDarkTiles when installed)
		darkmoss = {z = 3000, grounds = {{"dark_moss", 1}}},
		ash = {z = 2500, grounds = {{"ash_soil", 7}, {"bone_earth", 3}}},
		-- the rift themes (rift_layout_core.lua): the old rift floors (rift floor, dark sandy and rutted stone, gilded
		-- stone) and two more dark grounds
		riftfloor = {z = 2100, grounds = {{25549, 6}, {25704, 1}, {25705, 1}, {25706, 1}, {25707, 1}, {25708, 1}, {25709, 1}}},
		-- one ground only (13189, listed twice with the old weights 3 and 2 so the seeded draws, and with them every
		-- layout, spawn and prop of the Marrow Crypts, the rifts and the placed plans, stay as they were): 12237 ("rutted
		-- stone floor") is a round-pebble patch tile of the stain family 12234-12237 that does not tile with 13189;
		-- laid by weight beside it the corridors read as two unrelated floors (owner report 2026-10-28, Hollow Crypt;
		-- README "Crypt floor (O288)")
		crypt = {z = 1500, grounds = {{13189, 3}, {13189, 2}}},
		gilded = {z = 1, grounds = {{415, 1}}, indoor = true},
		obsidian = {z = 2800, grounds = {{"obsidian_floor", 9}, {"magma_floor", 1}}},
		wetrock = {z = 2600, grounds = {{"wet_rock", 7}, {"mossy_rock", 3}}}
	},

	-- border pieces drawn over the lower family: borders[over][under] (or ["*"] for any lower family) = piece set
	borders = {
		earth = {["*"] = "dirt_wall"},
		mountain = {["*"] = "gravel"},
		cave = {lava = "cave_over_lava", cracks = "cave_edge"},
		mud = {cave = "mud"},
		rockfloor = {lava = "dark_rock", cracks = "dark_rock"},
		basalt = {rockfloor = "basalt_edge"},
		darkmoss = {["*"] = "dark_moss"},
		ash = {["*"] = "ash_soil"},
		obsidian = {["*"] = "obsidian_floor"},
		wetrock = {["*"] = "wet_rock"}
	},

	-- the 12 pieces of each set (n, e, s, w: that side; c..: that corner only; d..: two sides and the corner);
	-- measured on the live map, share of the winning piece in brackets
	pieces = {
		-- earth over cave floor (dirt walls, blocking; 56-86 %)
		dirt_wall = {n = 5632, e = 5637, s = 5638, w = 5631, cnw = 5635, cne = 5636, csw = 5634, cse = 5633,
			dnw = 5647, dne = 5651, dsw = 5650, dse = 5649},
		-- mountain over any walkable ground (blocking; 89-99 %)
		gravel = {n = 4471, e = 4468, s = 4469, w = 4472, cnw = 4475, cne = 4474, csw = 4473, cse = 4470,
			dnw = 4476, dne = 4478, dsw = 4477, dse = 4479},
		-- cave floor over lava pools (39-97 %)
		cave_over_lava = {n = 4808, e = 4809, s = 4810, w = 4811, cnw = 4812, cne = 4813, csw = 4814, cse = 4815,
			dnw = 4816, dne = 4817, dsw = 4818, dse = 4819},
		-- cave floor over small lava cracks (67-100 %)
		cave_edge = {n = 4796, e = 4797, s = 4798, w = 4799, cnw = 4800, cne = 4801, csw = 4802, cse = 4803,
			dnw = 4804, dne = 4805, dsw = 4806, dse = 4807},
		-- mud over cave floor (96-100 %)
		mud = {n = 11775, e = 11778, s = 11777, w = 11776, cnw = 11785, cne = 11786, csw = 11788, cse = 11787,
			dnw = 11789, dne = 11790, dsw = 11792, dse = 11791},
		-- rock floor over lava and lava cracks (43-100 %)
		dark_rock = {n = 7079, e = 7080, s = 7081, w = 7082, cnw = 7083, cne = 7084, csw = 7085, cse = 7086,
			dnw = 7087, dne = 7088, dsw = 7089, dse = 7090},
		-- basalt floor over rock floor (76-100 %)
		basalt_edge = {n = 17630, e = 17631, s = 17629, w = 17632, cnw = 17639, cne = 17640, csw = 17638, cse = 17637,
			dnw = 17635, dne = 17636, dsw = 17634, dse = 17633},
		-- dark tile set (chaos_dark_paint.lua pieces: outer = c.., inner = d..)
		dark_moss = {n = "dark_moss_border_n", e = "dark_moss_border_e", s = "dark_moss_border_s", w = "dark_moss_border_w",
			cnw = "dark_moss_border_outer_nw", cne = "dark_moss_border_outer_ne", csw = "dark_moss_border_outer_sw",
			cse = "dark_moss_border_outer_se", dnw = "dark_moss_border_inner_nw", dne = "dark_moss_border_inner_ne",
			dsw = "dark_moss_border_inner_sw", dse = "dark_moss_border_inner_se"},
		ash_soil = {n = "ash_soil_border_n", e = "ash_soil_border_e", s = "ash_soil_border_s", w = "ash_soil_border_w",
			cnw = "ash_soil_border_outer_nw", cne = "ash_soil_border_outer_ne", csw = "ash_soil_border_outer_sw",
			cse = "ash_soil_border_outer_se", dnw = "ash_soil_border_inner_nw", dne = "ash_soil_border_inner_ne",
			dsw = "ash_soil_border_inner_sw", dse = "ash_soil_border_inner_se"},
		obsidian_floor = {n = "obsidian_floor_border_n", e = "obsidian_floor_border_e", s = "obsidian_floor_border_s",
			w = "obsidian_floor_border_w", cnw = "obsidian_floor_border_outer_nw", cne = "obsidian_floor_border_outer_ne",
			csw = "obsidian_floor_border_outer_sw", cse = "obsidian_floor_border_outer_se",
			dnw = "obsidian_floor_border_inner_nw", dne = "obsidian_floor_border_inner_ne",
			dsw = "obsidian_floor_border_inner_sw", dse = "obsidian_floor_border_inner_se"},
		wet_rock = {n = "wet_rock_border_n", e = "wet_rock_border_e", s = "wet_rock_border_s", w = "wet_rock_border_w",
			cnw = "wet_rock_border_outer_nw", cne = "wet_rock_border_outer_ne", csw = "wet_rock_border_outer_sw",
			cse = "wet_rock_border_outer_se", dnw = "wet_rock_border_inner_nw", dne = "wet_rock_border_inner_ne",
			dsw = "wet_rock_border_inner_sw", dse = "wet_rock_border_inner_se"}
	},

	-- wall brushes (piece type -> weighted ids); the type per tile comes from A.wallPiece (measured on the live map)
	walls = {
		ruin = {horizontal = {{3362, 1}}, vertical = {{3361, 1}}, corner = {{3365, 1}}, pole = {{3363, 1}}},
		darkstone = {horizontal = {{25201, 1}, {25203, 1}}, vertical = {{25200, 1}, {25205, 1}}, corner = {{25204, 1}},
			pole = {{25202, 1}}}
	},

	themes = {
		-- a deep cave of dirt walls, mud and lava cracks, lava pools that glow
		emberdeep = {
			floor = "cave", rock = "earth", rimWidth = 2,
			patches = {
				{family = "mud", share = 0.05, radius = {2, 3}},
				{family = "cracks", share = 0.06, radius = {2, 4}}
			},
			pools = {{family = "lava", share = 0.025, radius = {1, 3}}},
			decor = {
				share = 0.10,
				scatter = {{3610, 4}, {3611, 3}, {3612, 4}, {3613, 3}, {3614, 2}, {3621, 3}, {3622, 2}, {3623, 2},
					{2229, 1}, {2230, 1}, {2231, 1}},
				clusters = {
					{per1000 = 6, size = {3, 6}, radius = 2, items = {{2792, 3}, {2793, 2}, {2794, 2}, {2797, 2}, {4182, 2},
						{4183, 1}}},
					{per1000 = 5, size = {3, 5}, radius = 1, items = {{3610, 3}, {3611, 3}, {3613, 2}, {3614, 2}}}
				}
			},
			obstacles = {share = 0.012, items = {{1356, 2}, {1357, 2}, {1358, 2}, {1359, 2}, {8361, 1}}},
			lights = {per100 = 2.5, spacing = 6, items = {{17586, 3}, {17750, 2}, {1484, 1}}},
			dark = {
				patches = {
					{family = "darkmoss", share = 0.06, radius = {2, 3}},
					{family = "cracks", share = 0.05, radius = {2, 4}}
				},
				decor = {
					share = 0.09,
					scatter = {{3610, 4}, {3612, 4}, {3621, 3}, {3613, 3}, {"rubble", 1}, {"bone_pile", 1}},
					clusters = {
						{per1000 = 6, size = {3, 6}, radius = 2, items = {{"glowcap_teal", 2}, {"glowcap_purple", 2},
							{2792, 2}, {2797, 1}}},
						{per1000 = 4, size = {3, 5}, radius = 1, items = {{3610, 3}, {3611, 3}, {"rubble", 1}}}
					}
				},
				obstacles = {share = 0.012, items = {{"dark_boulder", 3}, {"blood_crystals", 2}, {1356, 1}, {1358, 1}}},
				lights = {per100 = 2.5, spacing = 6, items = {{"standing_torch", 2}, {17586, 2}, {"brazier", 1}}}
			}
		},
		-- a sunken ruin: rooms of slate, marble and flagstone in old stone walls, rubble and bones
		ossuary = {
			floor = "slate", wall = "ruin", roomFloors = {"slate", "slate", "flagstone", "marble", "tiles"},
			bossFloor = "marble",
			decor = {
				share = 0.12,
				scatter = {{3653, 4}, {3654, 4}, {3655, 3}, {3656, 3}, {2229, 1}, {2230, 2}, {2231, 1}, {3102, 1},
					{3116, 1}},
				clusters = {
					{per1000 = 7, size = {3, 5}, radius = 1, items = {{3653, 3}, {3654, 3}, {3655, 2}, {3656, 2}}},
					{per1000 = 3, size = {2, 4}, radius = 1, items = {{2229, 2}, {2230, 3}, {2231, 2}}}
				}
			},
			obstacles = {share = 0.006, items = {{1356, 1}, {1358, 1}}},
			lights = {per100 = 4.5, spacing = 5, items = {{1484, 3}, {7059, 1}}},
			-- furniture against the room walls (guide: 0.012-0.036 per tile in dungeons)
			props = {per100 = 2.5, spacing = 3, items = {{1442, 2}, {1443, 2}, {22308, 2}, {22309, 2}, {22312, 1},
				{2034, 2}, {9419, 1}, {9420, 1}}},
			dark = {
				decor = {
					share = 0.09,
					scatter = {{3653, 3}, {3654, 3}, {"rubble", 1}, {"bone_pile", 2}, {2230, 1}},
					clusters = {
						{per1000 = 7, size = {3, 5}, radius = 1, items = {{3653, 3}, {3654, 3}, {"rubble", 1}}},
						{per1000 = 3, size = {2, 4}, radius = 1, items = {{"bone_pile", 2}, {2230, 2}, {2229, 1}}}
					}
				},
				obstacles = {share = 0.008, items = {{"broken_pillar", 2}, {"ruined_pillar", 1}}},
				lights = {per100 = 4.5, spacing = 5, items = {{"brazier", 2}, {1484, 1}, {7059, 1}}}
			}
		},
		-- an open waste of grey rock under the sky: basalt fields, lava cracks and pools, mountain cliffs, dead trees
		cinderfall = {
			floor = "rockfloor", rock = "mountain", rimWidth = 2,
			patches = {
				{family = "basalt", share = 0.10, radius = {3, 6}},
				{family = "cracks", share = 0.05, radius = {2, 4}}
			},
			pools = {{family = "lava", share = 0.03, radius = {2, 4}}},
			decor = {
				share = 0.08,
				scatter = {{3610, 4}, {3611, 3}, {3612, 4}, {3613, 3}, {3614, 2}, {3621, 3}, {3622, 2}, {3623, 2},
					{2230, 1}, {2231, 1}},
				clusters = {
					{per1000 = 5, size = {3, 6}, radius = 2, items = {{3610, 3}, {3611, 3}, {3613, 2}, {3621, 2}}}
				}
			},
			obstacles = {share = 0.02, items = {{2709, 2}, {2710, 2}, {2713, 1}, {2714, 1}, {2715, 1}, {2716, 1},
				{1356, 2}, {1357, 2}, {1358, 2}, {1359, 2}, {8361, 1}}},
			lights = {per100 = 2, spacing = 7, items = {{17787, 1}, {17586, 1}}},
			dark = {
				patches = {
					{family = "basalt", share = 0.08, radius = {3, 6}},
					{family = "ash", share = 0.06, radius = {2, 4}},
					{family = "cracks", share = 0.04, radius = {2, 4}}
				},
				obstacles = {share = 0.02, items = {{"dead_tree", 3}, {"twisted_tree", 3}, {"dark_boulder", 2},
					{"rock_outcrop", 1}, {1356, 1}, {1358, 1}}},
				lights = {per100 = 2, spacing = 7, items = {{"standing_torch", 1}, {17787, 1}}}
			}
		},
		-- the dungeon of the dungeon system: dark stone halls
		vault = {
			floor = "flagstone", wall = "darkstone", roomFloors = {"slate", "flagstone", "tiles"}, bossFloor = "marble",
			decor = {
				share = 0.11,
				scatter = {{3653, 3}, {3654, 3}, {3655, 2}, {3656, 2}, {2230, 1}, {2229, 1}, {3102, 1}, {3116, 1}},
				clusters = {
					{per1000 = 5, size = {3, 5}, radius = 1, items = {{3653, 2}, {3654, 2}, {3655, 2}}},
					{per1000 = 3, size = {2, 4}, radius = 1, items = {{3102, 2}, {3116, 2}, {2229, 1}, {2231, 1}}}
				}
			},
			lights = {per100 = 5, spacing = 5, items = {{1484, 2}, {7059, 1}}},
			props = {per100 = 3, spacing = 3, items = {{1442, 2}, {1443, 2}, {22308, 2}, {22309, 2}, {22312, 1}, {2034, 2},
				{9686, 1}, {9419, 1}, {9420, 1}}},
			dark = {
				lights = {per100 = 5, spacing = 5, items = {{"brazier", 2}, {1484, 1}}}
			}
		},

		-- ---------------------------------------------------------------- the generated dungeons 6-9 (2026-10-14)
		-- Only ids of the palettes above (checked with areagen_export.py check), so nothing new to check against the pair.
		-- The Marrow Crypts (1000): catacombs of dark sand and slate under dark stone walls, bones everywhere
		marrow = {
			floor = "crypt", wall = "darkstone", roomFloors = {"slate", "flagstone", "slate", "marble"}, bossFloor = "marble",
			decor = {
				share = 0.12,
				scatter = {{3653, 3}, {3654, 3}, {2229, 2}, {2230, 3}, {2231, 2}, {3102, 1}, {3116, 1}},
				clusters = {
					{per1000 = 7, size = {3, 5}, radius = 1, items = {{2229, 2}, {2230, 3}, {2231, 2}}},
					{per1000 = 4, size = {2, 4}, radius = 1, items = {{3653, 3}, {3654, 3}, {3655, 2}}}
				}
			},
			obstacles = {share = 0.006, items = {{1356, 1}, {1358, 1}}},
			lights = {per100 = 4.5, spacing = 5, items = {{1484, 2}, {7059, 1}}},
			props = {per100 = 2.5, spacing = 3, items = {{1442, 2}, {1443, 2}, {2034, 2}, {9419, 1}, {9420, 1}}},
			dark = {
				floor = "ash",
				patches = {{family = "darkmoss", share = 0.05, radius = {2, 3}}},
				decor = {
					share = 0.11,
					scatter = {{"bone_pile", 3}, {"rubble", 2}, {2230, 2}, {3653, 2}},
					clusters = {{per1000 = 7, size = {3, 5}, radius = 1, items = {{"bone_pile", 3}, {2229, 1}, {2231, 1}}}}
				},
				obstacles = {share = 0.008, items = {{"broken_pillar", 2}, {"ruined_pillar", 1}}},
				lights = {per100 = 4.5, spacing = 5, items = {{"brazier", 2}, {"standing_torch", 1}}}
			}
		},
		-- The Iron Crucible (1300): a forge cut into the rock: cave floor split by lava cracks and pools, iron halls
		crucible = {
			floor = "cave", wall = "darkstone", roomFloors = {"tiles", "slate", "tiles"}, bossFloor = "tiles",
			patches = {{family = "cracks", share = 0.08, radius = {2, 4}}},
			pools = {{family = "lava", share = 0.03, radius = {1, 3}}},
			decor = {
				share = 0.10,
				scatter = {{3610, 4}, {3611, 3}, {3612, 4}, {3613, 3}, {3621, 3}, {3622, 2}, {2230, 1}},
				clusters = {{per1000 = 6, size = {3, 5}, radius = 1, items = {{3610, 3}, {3611, 3}, {3613, 2}, {3614, 2}}}}
			},
			obstacles = {share = 0.01, items = {{1356, 2}, {1357, 2}, {1358, 2}, {1359, 2}, {8361, 1}}},
			lights = {per100 = 4.5, spacing = 5, items = {{1484, 2}, {7059, 1}}},
			props = {per100 = 2.5, spacing = 3, items = {{1442, 2}, {1443, 2}, {22308, 2}, {22309, 2}, {2034, 2}, {9686, 1}}},
			dark = {
				floor = "obsidian",
				patches = {{family = "ash", share = 0.05, radius = {2, 3}}},
				decor = {
					share = 0.09,
					scatter = {{"rubble", 4}, {3610, 3}, {3612, 3}, {3621, 2}},
					clusters = {{per1000 = 5, size = {3, 5}, radius = 1, items = {{"rubble", 2}, {3611, 2}, {3613, 2}}}}
				},
				obstacles = {share = 0.01, items = {{"dark_boulder", 3}, {"blood_crystals", 2}, {1356, 1}}},
				lights = {per100 = 4.5, spacing = 5, items = {{"brazier", 3}, {1484, 1}}}
			}
		},
		-- The Fallen Sanctum (1600): a drowned shrine: wet cave and mud passages, gilded and marble chapels in old walls
		sanctum = {
			floor = "cave", wall = "ruin", roomFloors = {"flagstone", "marble", "gilded", "flagstone"}, bossFloor = "gilded",
			patches = {{family = "mud", share = 0.08, radius = {2, 3}}},
			decor = {
				share = 0.11,
				scatter = {{3610, 3}, {3612, 3}, {3653, 2}, {3654, 2}, {2792, 2}, {2793, 1}, {2797, 1}, {2230, 1}},
				clusters = {{per1000 = 7, size = {3, 6}, radius = 2, items = {{2792, 3}, {2793, 2}, {2794, 2}, {2797, 2},
					{4182, 2}, {4183, 1}}}}
			},
			obstacles = {share = 0.006, items = {{1356, 1}, {1358, 1}}},
			lights = {per100 = 4.5, spacing = 5, items = {{1484, 2}, {7059, 1}}},
			props = {per100 = 2.5, spacing = 3, items = {{1442, 2}, {1443, 2}, {22308, 2}, {22309, 2}, {22312, 1},
				{9419, 1}, {9420, 1}}},
			dark = {
				floor = "wetrock",
				patches = {{family = "darkmoss", share = 0.08, radius = {2, 4}}},
				decor = {
					share = 0.10,
					scatter = {{"glowcap_teal", 2}, {"glowcap_purple", 2}, {"rubble", 2}, {3653, 2}, {3610, 2}},
					clusters = {{per1000 = 8, size = {3, 6}, radius = 2, items = {{"glowcap_teal", 3}, {"glowcap_purple", 3},
						{2792, 1}}}}
				},
				obstacles = {share = 0.008, items = {{"broken_pillar", 2}, {"ruined_pillar", 1}}},
				lights = {per100 = 4.5, spacing = 5, items = {{"brazier", 2}, {"standing_torch", 1}}}
			}
		},
		-- The Pyre Throne (2000): the burnt court of the wyrms: grey rock and basalt passages, lava, marble and gilded halls
		throne = {
			floor = "rockfloor", wall = "darkstone", roomFloors = {"marble", "marble", "gilded", "flagstone"},
			bossFloor = "gilded",
			patches = {
				{family = "basalt", share = 0.12, radius = {3, 5}},
				{family = "cracks", share = 0.04, radius = {2, 3}}
			},
			pools = {{family = "lava", share = 0.03, radius = {1, 3}}},
			decor = {
				share = 0.09,
				scatter = {{3610, 4}, {3611, 3}, {3612, 4}, {3613, 3}, {3621, 3}, {3622, 2}, {3623, 2}, {2230, 1}, {2231, 1}},
				clusters = {{per1000 = 5, size = {3, 6}, radius = 2, items = {{3610, 3}, {3611, 3}, {3613, 2}, {3621, 2}}}}
			},
			obstacles = {share = 0.008, items = {{1356, 2}, {1358, 2}, {8361, 1}}},
			lights = {per100 = 4.5, spacing = 5, items = {{1484, 2}, {7059, 1}}},
			props = {per100 = 2.5, spacing = 3, items = {{1442, 2}, {1443, 2}, {22308, 2}, {22309, 2}, {22312, 1}, {2034, 2},
				{9686, 1}}},
			dark = {
				floor = "obsidian",
				patches = {{family = "ash", share = 0.06, radius = {2, 4}}},
				decor = {
					share = 0.08,
					scatter = {{"rubble", 3}, {"bone_pile", 1}, {3610, 3}, {3612, 3}, {3621, 2}},
					clusters = {{per1000 = 5, size = {3, 6}, radius = 2, items = {{"glowcap_purple", 2}, {"rubble", 2},
						{3611, 2}}}}
				},
				obstacles = {share = 0.01, items = {{"blood_crystals", 3}, {"dark_boulder", 2}, {"broken_pillar", 1}}},
				lights = {per100 = 4.5, spacing = 5, items = {{"brazier", 3}, {"standing_torch", 1}}}
			}
		},

		-- ---------------------------------------------------------------- the generated dungeons 14-16 (O1203)
		-- Only ids of the palettes above. The Crowfoot Gaol (400): cell blocks of slate and worked stone, bones in the corners
		gaol = {
			floor = "slate", wall = "darkstone", roomFloors = {"flagstone", "slate", "tiles"}, bossFloor = "tiles",
			decor = {
				share = 0.11,
				scatter = {{3653, 3}, {3654, 3}, {2229, 1}, {2230, 3}, {2231, 2}, {3102, 1}, {3116, 1}},
				clusters = {{per1000 = 6, size = {3, 5}, radius = 1, items = {{2229, 2}, {2230, 3}, {3653, 2}}}}
			},
			obstacles = {share = 0.005, items = {{1356, 1}, {1358, 1}}},
			lights = {per100 = 4.5, spacing = 5, items = {{1484, 3}}},
			props = {per100 = 2.5, spacing = 3, items = {{9686, 3}, {2034, 2}, {9419, 1}, {9420, 1}, {1442, 1}, {1443, 1}}},
			dark = {
				decor = {
					share = 0.10,
					scatter = {{"bone_pile", 3}, {"rubble", 2}, {2230, 2}, {3653, 2}},
					clusters = {{per1000 = 6, size = {3, 5}, radius = 1, items = {{"bone_pile", 3}, {"rubble", 2}}}}
				},
				obstacles = {share = 0.007, items = {{"broken_pillar", 2}, {"ruined_pillar", 1}}},
				lights = {per100 = 4.5, spacing = 5, items = {{"standing_torch", 3}, {"brazier", 1}}}
			}
		},
		-- The Silkbound Barrow (700): burial rooms under a dead grove, wet earth and mould between old walls
		barrow = {
			floor = "cave", wall = "ruin", roomFloors = {"crypt", "slate", "crypt"}, bossFloor = "slate",
			patches = {{family = "mud", share = 0.12, radius = {2, 4}}},
			decor = {
				share = 0.13,
				scatter = {{3610, 3}, {3612, 3}, {3621, 2}, {2792, 2}, {2793, 2}, {2797, 2}, {2230, 2}, {2231, 1}},
				clusters = {{per1000 = 9, size = {3, 6}, radius = 2, items = {{2792, 3}, {2793, 2}, {2794, 2}, {2797, 2},
					{4182, 2}, {4183, 1}}}}
			},
			obstacles = {share = 0.008, items = {{1356, 2}, {1357, 1}, {1358, 2}, {1359, 1}}},
			lights = {per100 = 4, spacing = 5, items = {{17586, 3}, {17750, 2}}},
			props = {per100 = 1.5, spacing = 3, items = {{9419, 1}, {9420, 1}, {2034, 1}}},
			dark = {
				floor = "wetrock",
				patches = {{family = "darkmoss", share = 0.12, radius = {2, 4}}},
				decor = {
					share = 0.12,
					scatter = {{"glowcap_teal", 2}, {"glowcap_purple", 3}, {"bone_pile", 2}, {3610, 2}, {3612, 2}},
					clusters = {{per1000 = 9, size = {3, 6}, radius = 2, items = {{"glowcap_purple", 3}, {"glowcap_teal", 2},
						{2792, 1}}}}
				},
				obstacles = {share = 0.01, items = {{"dead_bush", 3}, {"dark_boulder", 2}}},
				lights = {per100 = 4, spacing = 5, items = {{17586, 2}, {"standing_torch", 1}}}
			}
		},
		-- The Waxen Masquerade (1150): the ballrooms of a house that never ended its last feast
		masquerade = {
			floor = "marble", wall = "darkstone", roomFloors = {"gilded", "marble", "tiles", "gilded"}, bossFloor = "gilded",
			decor = {
				share = 0.07,
				scatter = {{3653, 2}, {3654, 2}, {3655, 2}, {3656, 2}, {2230, 1}},
				clusters = {{per1000 = 4, size = {2, 4}, radius = 1, items = {{3653, 2}, {3655, 2}, {3656, 1}}}}
			},
			obstacles = {share = 0.004, items = {{1356, 1}, {1358, 1}}},
			lights = {per100 = 5.5, spacing = 4, items = {{1484, 3}, {7059, 1}}},
			props = {per100 = 3.5, spacing = 3, items = {{1442, 3}, {1443, 3}, {22308, 2}, {22309, 2}, {22312, 2}}},
			dark = {
				decor = {
					share = 0.07,
					scatter = {{3653, 2}, {3654, 2}, {"rubble", 1}, {"bone_pile", 1}},
					clusters = {{per1000 = 4, size = {2, 4}, radius = 1, items = {{3653, 2}, {"bone_pile", 1}}}}
				},
				obstacles = {share = 0.005, items = {{"broken_pillar", 1}, {"ruined_pillar", 1}}},
				lights = {per100 = 5.5, spacing = 4, items = {{"brazier", 3}, {1484, 1}}}
			}
		},

		-- ---------------------------------------------------------------- the rift themes (rift_layout_core.lua)
		-- One theme per rift theme of rift_config.lua; each serves every layout kind its rift theme rolls (a rock for
		-- caves, wastes and mixed layouts, walls and room floors for dungeons, room floors for the chambers of a mixed
		-- layout), byKind = overrides for one kind. Only ids of the palettes above, the old rift floors and the dark set.
		-- Abyssal Rift: an eldritch waste or cave of rift floor (dark set: obsidian and magma with ash, moss and lava)
		rift_abyss = {
			floor = "riftfloor", rock = "mountain", wall = "darkstone", roomFloors = {"marble"}, rimWidth = 2,
			decor = {
				share = 0.07,
				scatter = {{3610, 4}, {3611, 3}, {3612, 4}, {3613, 3}, {3621, 2}, {3622, 2}, {3623, 2}},
				clusters = {{per1000 = 4, size = {3, 5}, radius = 1, items = {{3610, 3}, {3611, 3}, {3613, 2}, {3614, 2}}}}
			},
			obstacles = {share = 0.012, items = {{1356, 2}, {1357, 2}, {1358, 2}, {1359, 2}, {8361, 1}}},
			lights = {per100 = 1.8, spacing = 7, items = {{17586, 2}, {17787, 1}}},
			dark = {
				floor = "obsidian",
				patches = {
					{family = "ash", share = 0.06, radius = {2, 4}},
					{family = "darkmoss", share = 0.03, radius = {2, 3}}
				},
				pools = {{family = "lava", share = 0.02, radius = {2, 3}}},
				decor = {
					share = 0.07,
					scatter = {{"rubble", 4}, {"bone_pile", 2}, {3610, 3}, {3612, 3}, {3621, 2}},
					clusters = {{per1000 = 5, size = {3, 6}, radius = 2, items = {{"glowcap_purple", 3}, {"rubble", 2},
						{3611, 2}}}}
				},
				obstacles = {share = 0.014, items = {{"blood_crystals", 3}, {"dark_boulder", 3}, {"rock_outcrop", 1}}},
				lights = {per100 = 1.8, spacing = 7, items = {{"standing_torch", 2}, {"brazier", 1}, {17586, 1}}}
			}
		},
		-- Obsidian Hall: a ruined complex of black marble halls in dark stone walls, or marble halls cut into rock
		rift_hall = {
			floor = "marble", rock = "mountain", wall = "darkstone", roomFloors = {"marble", "marble", "slate", "flagstone"},
			bossFloor = "tiles", mixedFloors = {"marble"}, rimWidth = 2,
			decor = {
				share = 0.09,
				scatter = {{3653, 3}, {3654, 3}, {3655, 2}, {3656, 2}, {2230, 1}, {2229, 1}},
				clusters = {{per1000 = 5, size = {3, 5}, radius = 1, items = {{3653, 2}, {3654, 2}, {3655, 2}}}}
			},
			obstacles = {share = 0.006, items = {{1356, 1}, {1358, 1}}},
			lights = {per100 = 4, spacing = 5, items = {{1484, 2}, {7059, 1}}},
			byKind = {
				dungeon = {props = {per100 = 2.5, spacing = 3, items = {{1442, 2}, {1443, 2}, {22308, 2}, {22309, 2},
					{2034, 2}, {9419, 1}, {9420, 1}}}},
				mixed = {floor = "rockfloor", lights = {per100 = 3, spacing = 6, items = {{1484, 2}, {7059, 1}}}}
			},
			dark = {
				decor = {
					share = 0.08,
					scatter = {{3653, 3}, {3654, 3}, {"rubble", 2}, {"bone_pile", 1}},
					clusters = {{per1000 = 5, size = {3, 5}, radius = 1, items = {{3653, 3}, {"rubble", 2}}}}
				},
				obstacles = {share = 0.008, items = {{"broken_pillar", 2}, {"ruined_pillar", 1}}},
				lights = {per100 = 4, spacing = 5, items = {{"brazier", 2}, {1484, 1}}},
				byKind = {
					mixed = {patches = {{family = "ash", share = 0.05, radius = {2, 3}}},
						lights = {per100 = 3, spacing = 6, items = {{"brazier", 2}, {"standing_torch", 1}}}}
				}
			}
		},
		-- Ashen Crypt: catacombs of slate and flagstone under dark sand (dark set: ash soil and bone earth, moss)
		rift_crypt = {
			floor = "crypt", rock = "earth", wall = "ruin", roomFloors = {"slate", "flagstone", "slate"}, bossFloor = "marble",
			mixedFloors = {"slate", "flagstone"}, rimWidth = 2,
			decor = {
				share = 0.10,
				scatter = {{3653, 3}, {3654, 3}, {2229, 1}, {2230, 2}, {2231, 1}, {3102, 1}},
				clusters = {{per1000 = 6, size = {3, 5}, radius = 1, items = {{2229, 2}, {2230, 3}, {2231, 2}}}}
			},
			obstacles = {share = 0.008, items = {{1356, 1}, {1358, 1}}},
			lights = {per100 = 3.5, spacing = 5, items = {{1484, 2}, {7059, 1}}},
			byKind = {
				dungeon = {props = {per100 = 2, spacing = 3, items = {{1442, 2}, {1443, 2}, {2034, 2}, {9419, 1}, {9420, 1}}}}
			},
			dark = {
				floor = "ash",
				patches = {{family = "darkmoss", share = 0.05, radius = {2, 3}}},
				decor = {
					share = 0.10,
					scatter = {{"bone_pile", 3}, {"rubble", 2}, {2230, 1}, {3653, 2}},
					clusters = {{per1000 = 6, size = {3, 5}, radius = 1, items = {{"bone_pile", 2}, {"glowcap_teal", 1},
						{2229, 1}}}}
				},
				obstacles = {share = 0.01, items = {{"dead_bush", 2}, {"broken_pillar", 2}, {"dark_boulder", 1}}},
				lights = {per100 = 3.5, spacing = 5, items = {{"standing_torch", 2}, {"brazier", 1}}}
			}
		},
		-- Forsaken Sanctum: a blighted cave system with gilded chambers (dark set: wet and mossy rock, moss, glowcaps)
		rift_sanctum = {
			floor = "cave", rock = "earth", wall = "ruin", roomFloors = {"flagstone"}, mixedFloors = {"flagstone", "slate"}, rimWidth = 2,
			patches = {
				{family = "mud", share = 0.06, radius = {2, 3}},
				{family = "cracks", share = 0.03, radius = {2, 3}}
			},
			decor = {
				share = 0.09,
				scatter = {{3610, 4}, {3611, 3}, {3612, 4}, {3613, 3}, {3621, 3}, {3622, 2}, {2230, 1}},
				clusters = {{per1000 = 7, size = {3, 6}, radius = 2, items = {{2792, 3}, {2793, 2}, {2794, 2}, {2797, 2},
					{4182, 2}, {4183, 1}}}}
			},
			obstacles = {share = 0.012, items = {{1356, 2}, {1357, 2}, {1358, 2}, {1359, 2}}},
			lights = {per100 = 2.5, spacing = 6, items = {{17586, 3}, {17750, 2}, {1484, 1}}},
			dark = {
				floor = "wetrock",
				patches = {
					{family = "darkmoss", share = 0.08, radius = {2, 4}},
					{family = "ash", share = 0.03, radius = {2, 3}}
				},
				decor = {
					share = 0.09,
					scatter = {{"glowcap_teal", 2}, {"glowcap_purple", 2}, {"rubble", 2}, {3610, 2}, {3612, 2}},
					clusters = {{per1000 = 8, size = {3, 6}, radius = 2, items = {{"glowcap_teal", 3}, {"glowcap_purple", 3},
						{2792, 1}}}}
				},
				obstacles = {share = 0.012, items = {{"dark_boulder", 3}, {"rock_outcrop", 1}, {1356, 1}, {1358, 1}}},
				lights = {per100 = 2.5, spacing = 6, items = {{"standing_torch", 2}, {17586, 1}}}
			}
		}
	},

	-- The areas. origin = top-left cell of the first floor (the map has no tiles at x/y 14336-15359; the other runtime
	-- areas use 2000-13824, server/README.md "Rifts"); floors go down (z + 1 each). entrance: the portal on the live map
	-- (chosen with the map data, docs/MAP_GUIDE.md "Generated areas"), back: where the exit portal puts players.
	-- spawns.density: monsters per 100 walkable tiles outside the arrival's safe radius (item 89: 2.7-4.4 in normal
	-- hunts; 2026-10-14 every hunt "big and full": 3.25 in all four, the base-map hunts are filled to 3.25-3.4 by
	-- tools/gen_spawn_density.py), band = the bounds the tests hold it to. Sizes were doubled on 2026-10-14 (walkable
	-- tiles x2.0-2.2); the boxes stay apart: emberdeep x 14400-14495 y 14400-14475, ossuary x 14560-14689 y 14400-14501,
	-- cinderfall x 14400-14544 y 14560-14675, vault x 14560-14675 y 14560-14655. level: the level the monsters are scaled to
	-- (areagen_core.lua A.levelScale); spawntime in seconds (120 like the 600-1000 band).
	-- Pack combat (pace.lua, 2026-10-14): the three open areas at 4.5 per 100 (band 4.0-5.0), 60% of the points a pack of
	-- up to 4, points 6+ sqm apart, 75 s respawn (the 600+ band of tools/spawn_tuning.json); their monsters are paced
	-- (pace_config.lua scaled curves at the point's level).
	areas = {
		{
			id = "emberdeep", name = "Emberdeep Hollows", kind = "cave", theme = "emberdeep", enabled = true, seed = 1001,
			origin = {x = 14400, y = 14400, z = 9}, size = {96, 76}, floors = 2, linksPerFloor = 2,
			layout = {fill = 0.47, steps = 5, spread = 2, minRegion = 40, tunnelRadius = 1},
			arrival = {8, 8}, exit = {0, -1}, minLevel = 1000,
			spawns = {density = 4.5, band = {4.0, 5.0}, minDistance = 6, packChance = 60, packMax = 4, safeRadius = 10,
				spawntime = 75, level = {1000, 1100},
				monsters = {{"Tundra Troll", 3}, {"Loricate Orger", 3}, {"Lady bug", 2}, {"Lacewing Moth", 2},
					{"Grindmaw the Mauler", 2}}},
			boss = {monster = "Grindmaw the Mauler", name = "The Emberdeep Maw", level = 1100, healthMult = 8,
				damageMult = 1.25, spawntime = 3600, radius = 6},
			entrance = place("areagen.emberdeep.entrance", {x = 33221, y = 33135, z = 8}), back = place("areagen.emberdeep.back", {x = 33221, y = 33136, z = 8})
		},
		{
			id = "ossuary", name = "Sunken Ossuary", kind = "dungeon", theme = "ossuary", enabled = true, seed = 2002,
			origin = {x = 14560, y = 14400, z = 9}, size = {130, 102}, floors = 2, linksPerFloor = 1,
			layout = {rooms = {20, 26}, room = {7, 12}, gap = 3, corridor = 3, loops = {2, 4}, bossRoom = 13},
			arrival = {9, 9}, exit = {0, -1}, minLevel = 1100,
			spawns = {density = 4.5, band = {4.0, 5.0}, minDistance = 6, packChance = 60, packMax = 4, safeRadius = 9, roomCap = 5,
				spawntime = 75, level = {1100, 1200},
				monsters = {{"Royal Man", 3}, {"Golden Lord", 3}, {"Dawn Strayer", 2}, {"Frost Maiden", 2},
					{"Dreamgorger", 2}}},
			boss = {monster = "Dawn Strayer", name = "The Ossuary Warden", level = 1200, healthMult = 8, damageMult = 1.25,
				spawntime = 3600},
			entrance = place("areagen.ossuary.entrance", {x = 34295, y = 31100, z = 13}), back = place("areagen.ossuary.back", {x = 34295, y = 31101, z = 13})
		},
		{
			id = "cinderfall", name = "Cinderfall Wastes", kind = "waste", theme = "cinderfall", enabled = true, seed = 3003,
			origin = {x = 14400, y = 14560, z = 7}, size = {145, 116}, floors = 1,
			layout = {fill = 0.36, steps = 4, spread = 1, minRegion = 60, tunnelRadius = 2},
			arrival = {9, 9}, exit = {0, -1}, minLevel = 1200,
			spawns = {density = 4.5, band = {4.0, 5.0}, minDistance = 6, packChance = 60, packMax = 4, safeRadius = 12,
				spawntime = 75, level = {1200, 1300},
				monsters = {{"Azure Dragon", 3}, {"Jungle Beasts", 3}, {"Blazebringer", 2}, {"Swamp Snapper", 2},
					{"Garack", 1}}},
			boss = {monster = "Azure Dragon", name = "Cinderwing", level = 1300, healthMult = 8, damageMult = 1.25,
				spawntime = 3600, radius = 7},
			entrance = place("areagen.cinderfall.entrance", {x = 31667, y = 31269, z = 7}), back = place("areagen.cinderfall.back", {x = 31667, y = 31270, z = 7})
		},
		-- ---------------------------------------------------------------- the leveling dungeons 11-13 (O1174, owner 2026-12-26)
		-- Levels 50, 100 and 300 had no dungeon of their own. Built and timed like the deep ones; the chest is for the levels the dungeon is
		-- played at (chest.upTo) and never above Epic (chest.maxRarity), so nobody farms orbs in a place he outgrew.
		{
			-- goblins that nest under an old inn and eat every light they find
			id = "cellars", name = "The Dim Cellars", kind = "dungeon", theme = "rift_hall", enabled = true, seed = 9001,
			origin = {x = 25344, y = 24576, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.0, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, health = 14, level = {50, 100},
				monsters = {{"Goblin Grunt", 3}, {"Goblin Spearman", 3}, {"Goblin Archer", 2}, {"Goblin Trapper", 2},
					{"Goblin Sneak", 2}}},
			boss = {monster = "Mogrim the Lampeater", name = "Mogrim the Lampeater", level = 150, healthMult = 5.07,
				damageMult = 1.4},
			dungeon = {id = 11, level = 50, party = 1, time = 900, title = "The Dim Cellars",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {103, 111, 119, 128, 136, 144},
				loot = {{id = 2160, count = 1}},
				chest = {gold = 300, upTo = 150, maxRarity = 4},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		{
			-- a cloister the mould took, with its abbess still in charge
			id = "cloister", name = "The Sporebound Cloister", kind = "dungeon", theme = "ossuary", enabled = true, seed = 9102,
			origin = {x = 25088, y = 24832, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.0, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, health = 15, level = {100, 150},
				monsters = {{"Shroomling", 2}, {"Morel Imp", 3}, {"Moss Slime", 3}, {"Treant Sapling", 2},
					{"Myconid Shaman", 2}}},
			boss = {monster = "Abbess Moldra the Overgrown", name = "Abbess Moldra the Overgrown", level = 200, healthMult = 5.1,
				damageMult = 1.4},
			dungeon = {id = 12, level = 100, party = 1, time = 900, title = "The Sporebound Cloister",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {101, 107, 113, 119, 125, 131},
				loot = {{id = 2160, count = 2}},
				chest = {gold = 800, upTo = 250, maxRarity = 4},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		{
			-- a priory whose hearths went cold on the night its prior hanged the last of the brothers
			id = "priory", name = "The Unlit Priory", kind = "dungeon", theme = "rift_crypt", enabled = true, seed = 9202,
			origin = {x = 25344, y = 24832, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.0, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {300, 350},
				monsters = {{"Gallows Fledgling", 3}, {"Barrow Haunt", 3}, {"Doomcrow Flock", 2}, {"Bogtusk Cleaver", 2}}},
			boss = {monster = "Prior Aldemar the Ashless", name = "Prior Aldemar the Ashless", level = 400, healthMult = 5.08,
				damageMult = 1.4},
			dungeon = {id = 13, level = 300, party = 1, time = 900, title = "The Unlit Priory",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {102, 106, 111, 116, 121, 125},
				loot = {{id = 2160, count = 6}},
				chest = {gold = 4000, upTo = 500, maxRarity = 4},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		{
			-- a run of the dungeon system (dungeons.lua): registered as base dungeon `dungeon.id` at startup, monsters
			-- spawned at the start of each run (no respawn), the boss in the boss room
			id = "vault", name = "The Hollow Vault", kind = "dungeon", theme = "vault", enabled = true, seed = 4004,
			origin = {x = 14560, y = 14560, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.75, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {800, 850},
				monsters = {{"Orclops Ravager", 3}, {"Shaper Matriarch", 3}, {"Grove Keeper", 2}, {"Blazebringer", 2},
					{"Garack", 2}}},
			-- 2026-10-14 (owner: "dungeons of 10-15 minutes"): a run of 15 minutes (was 40), the speed challenge 6 (was 16).
			-- Pack combat (pace.lua, the same day) and the owner's rule of at least 100 monsters per queue dungeon: 14-16
			-- rooms (104 x 84) and 103 monsters in packs of 6-7 (was 7-8 rooms, 18 in packs of 2-3), the trash on its own
			-- curve below (76-118% of the paced health): 9.5 minutes at difficulty 1, 13.7 at 6 (D.runSeconds). The boss:
			-- Garack's 14,800 x the engine level bonus (1 + 0.0074 x 900) x healthMult 2.88 = 327k, 2:30 alone at 2,180
			-- (was x10, 1.13M, 8:40); the
			-- difficulty multiplies it by bossHealth and the trash by trashHealth, not by the table's 100-1300%. The model:
			-- dungeons_difficulty.lua D.runSeconds, server/README.md "Solo kill times"
			-- O475 (2026-11-10): healthMult 2.88 -> 5.00 (and 2.91 -> 5.96, 2.88 -> 5.86, 2.83 -> 5.83, 2.87 -> 6.06 for the deep dungeons below; O982: the throne 6.06 -> 6.17):
			-- 150 s for the typical character of the balance round, D.dps(level + 25) = 3,993 at 850 ... (tools/boss_length_model.py
			-- --derive); the boss is 567k / 818k / 1.03M / 1.27M / 1.60M (was 327k / 399k / 507k / 615k / 760k)
			boss = {monster = "Garack", name = "Vault Keeper Ossrim", level = 900, healthMult = 5.00, damageMult = 1.4},
			dungeon = {id = 5, level = 800, party = 1, time = 900, title = "The Hollow Vault",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {76, 85, 93, 101, 109, 118},
				loot = {{id = 2160, count = 12}},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},

		-- ---------------------------------------------------------------- the generated dungeons 6-9 (2026-10-14)
		-- Owner request: four more queue dungeons for the levels after the Vault (1000, 1300, 1600, 2000), built like it, and
		-- (later the same day) every generated dungeon 10-15 minutes.
		-- They lie in their own empty block x/y 24576-25599 (the full map has no tile there, checked in the OTBM: the nearest
		-- tile is 5,315 sqm away; the rift slots use 20480-21503, the other runtime areas 2000-15359; server/README.md
		-- "Generated areas", docs/MAP_GUIDE.md "Content plans"): a 2 x 2 grid of 256 sqm cells, z 9.
		-- Sized by the run model (dungeons_difficulty.lua D.runSeconds, server/README.md "Solo kill times"): the monsters to
		-- the gate (85%) x their kill time alone (health x (1 + 0.0074 L) against the damage at L: 75 / 87 / 97 / 103 s in
		-- these bands) x trashHealth / 2.3 for packs, + the boss x bossHealth / damage, + 90 s of walking. Pack combat
		-- (pace.lua, the same day): the trash has the pace curve's health (x0.056-0.066 here), a pack of P dies in
		-- P / (1 + (P - 1) x 0.254) kill times alone and every pack to the gate adds 12 s of walking and pulling
		-- (D.model.aoeShare, walkPerPack). Owner rule: at least 100 monsters per queue dungeon. So the dungeons have 14-16
		-- rooms (104 x 84) and 102-104 monsters in 16-21 packs of 6-7; the trash curve of each (trashHealth, 46-129% of
		-- the paced health) and bosses of 2:30 alone (healthMult 2.83-2.91) give 9.5 minutes at difficulty 1 and 13.7 at
		-- 6, inside the limit of 15 minutes; the speed challenge 6 minutes (40%). The boss
		-- is a monster file of its own (its look, its loot table). chest: the boss chest every finisher gets at the end
		-- (areagen.lua AG.giveChest, numbers in dungeons_difficulty.lua D.chest: item level and rarity by difficulty).
		-- O754: chest gold 150,000 / 200,000 / 250,000 / 300,000 -> 15,000 each (x1 to x5 by difficulty): the run's corpses
		-- already pay about a hunt (difficulty 6: +400% coins), so the chest's gold stays a small extra and a difficulty 6 run
		-- under 1.5x the one gold curve (tools/gold_faucets_model.lua). The chest pays gear.
		{
			id = "marrow", name = "The Marrow Crypts", kind = "dungeon", theme = "marrow", enabled = true, seed = 5005,
			origin = {x = 24576, y = 24576, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.0, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {1000, 1050},
				monsters = {{"Scaleborn", 3}, {"Ice Lich", 3}, {"Spirit of Purity", 2}, {"Twisted Shaper", 2},
					{"Celestial Wyrm", 2}}},
			-- 15,000 x (1 + 0.0074 x 1100) x 2.91 = 399k: 2:30 at 2,660 (level 1025)
			boss = {monster = "Ossivane the Gravecage", name = "Ossivane the Gravecage", level = 1100, healthMult = 5.83,
				damageMult = 1.4},
			dungeon = {id = 6, level = 1000, party = 1, time = 900, title = "The Marrow Crypts",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {94, 101, 108, 115, 122, 129},
				loot = {{id = 2160, count = 15}},
				chest = {gold = 15000},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		{
			id = "crucible", name = "The Iron Crucible", kind = "dungeon", theme = "crucible", enabled = true, seed = 6006,
			origin = {x = 24832, y = 24576, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.0, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {1300, 1350},
				monsters = {{"Facetis", 3}, {"Thal", 3}, {"Silicron", 2}, {"Winterstride", 2}, {"Gloamfang Ravager", 2}}},
			-- 15,500 x (1 + 0.0074 x 1400) x 2.88 = 507k: 2:30 at 3,383 (level 1325)
			boss = {monster = "Forgewarden Kharzun", name = "Forgewarden Kharzun", level = 1400, healthMult = 5.71,
				damageMult = 1.4},
			dungeon = {id = 7, level = 1300, party = 1, time = 900, title = "The Iron Crucible",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {55, 61, 66, 72, 77, 83},
				loot = {{id = 2160, count = 20}},
				chest = {gold = 15000},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		{
			id = "sanctum", name = "The Fallen Sanctum", kind = "dungeon", theme = "sanctum", enabled = true, seed = 7007,
			origin = {x = 24576, y = 24832, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.75, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {1600, 1650},
				monsters = {{"Bloodantler Fiend", 3}, {"Cinderskull Reaver", 3}, {"Rimeshroud Revenant", 2},
					{"Cinderhorn Juggernaut", 2}, {"Wraithbone Stalker", 2}}},
			-- 16,000 x (1 + 0.0074 x 1700) x 2.83 = 615k: 2:30 at 4,106 (level 1625)
			boss = {monster = "Vaelith the Fallen Seraph", name = "Vaelith the Fallen Seraph", level = 1700, healthMult = 5.71,
				damageMult = 1.4},
			dungeon = {id = 8, level = 1600, party = 1, time = 900, title = "The Fallen Sanctum",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {46, 51, 56, 61, 66, 71},
				loot = {{id = 2160, count = 25}},
				chest = {gold = 15000},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		{
			id = "throne", name = "The Pyre Throne", kind = "dungeon", theme = "throne", enabled = true, seed = 8008,
			origin = {x = 24832, y = 24832, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.25, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {2000, 2050},
				monsters = {{"Pyrewing Tyrant", 3}, {"Mirecoil Wyrm", 3}, {"Wraithbone Stalker", 2},
					{"Cinderhorn Juggernaut", 2}, {"Bloodantler Fiend", 2}}},
			-- 16,000 x (1 + 0.0074 x 2100) x 2.87 = 760k: 2:30 at 5,070 (level 2025). Chained: speed 0, it never leaves
			-- its throne (its look has one facing)
			boss = {monster = "Azhkarrath the Chained Wyrm", name = "Azhkarrath the Chained Wyrm", level = 2100,
				healthMult = 6.17, damageMult = 1.4},
			dungeon = {id = 9, level = 2000, party = 1, time = 900, title = "The Pyre Throne",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {72, 78, 84, 89, 95, 101},
				loot = {{id = 2160, count = 30}},
				chest = {gold = 15000},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		-- ---------------------------------------------------------------- the dungeons 14-16 (O1203, owner 2026-12-28)
		-- Levels 400, 700 and 1150: the three gaps left between the others. The first two are leveling dungeons (chest.upTo, chest.maxRarity as
		-- above); the third pays like the deep ones.
		{
			-- a gaol whose keeper rode out for new prisoners and never noticed that he had died
			id = "gaol", name = "The Crowfoot Gaol", kind = "dungeon", theme = "gaol", enabled = true, seed = 9303,
			origin = {x = 24576, y = 25088, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.0, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {400, 450},
				monsters = {{"Gallows Raven", 3}, {"Gibbetwing", 3}, {"Barrow Haunt", 2}, {"Hexwhisker Cat", 2}}},
			boss = {monster = "Gaoler Karrow the Keyless", name = "Gaoler Karrow the Keyless", level = 500, healthMult = 5.0,
				damageMult = 1.4},
			dungeon = {id = 14, level = 400, party = 1, time = 900, title = "The Crowfoot Gaol",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {61, 66, 70, 75, 80, 85},
				loot = {{id = 2160, count = 7}},
				chest = {gold = 5500, upTo = 650, maxRarity = 4},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		{
			-- a burial mound where something spins shrouds for the living
			id = "barrow", name = "The Silkbound Barrow", kind = "dungeon", theme = "barrow", enabled = true, seed = 9406,
			origin = {x = 24832, y = 25088, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.0, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {700, 750},
				monsters = {{"Webbound Crawler", 3}, {"Shroud Brood", 3}, {"Thornveil Wraith", 2}, {"Gallows Oak", 2},
					{"Elite Spider", 2}}},
			boss = {monster = "Ysmera the Shroudmother", name = "Ysmera the Shroudmother", level = 800, healthMult = 4.87,
				damageMult = 1.4},
			dungeon = {id = 15, level = 700, party = 1, time = 900, title = "The Silkbound Barrow",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {52, 56, 59, 63, 67, 70},
				loot = {{id = 2160, count = 11}},
				chest = {gold = 10000, upTo = 1000, maxRarity = 4},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		},
		{
			-- a ball that must not end while its host still stands, and he is made of wax
			id = "masquerade", name = "The Waxen Masquerade", kind = "dungeon", theme = "masquerade", enabled = true, seed = 9501,
			origin = {x = 25088, y = 25088, z = 9}, size = {104, 84}, floors = 1,
			layout = {rooms = {14, 16}, room = {6, 8}, gap = 3, corridor = 3, loops = {1, 2}, bossRoom = 9},
			arrival = {8, 8}, exit = {0, -1},
			spawns = {density = 8.0, minDistance = 7, packChance = 100, packMin = 6, packMax = 7, safeRadius = 8, roomCap = 16,
				spawntime = 0, level = {1150, 1200},
				monsters = {{"Masque Dancer", 3}, {"Wax Penitent", 3}, {"Black Vixen", 2}, {"Gildguard Revenant", 2},
					{"Grave Lantern", 2}}},
			boss = {monster = "Cerevane the Waxen Host", name = "Cerevane the Waxen Host", level = 1250, healthMult = 5.8,
				damageMult = 1.4},
			dungeon = {id = 16, level = 1150, party = 1, time = 900, title = "The Waxen Masquerade",
				bossHealth = {100, 125, 150, 175, 200, 225}, trashHealth = {59, 63, 68, 72, 76, 80},
				loot = {{id = 2160, count = 17}},
				chest = {gold = 15000},
				challenges = {
					{key = "speed", title = "Speed Runner", points = 5, desc = "Finish in under 6 minutes.",
						maxMs = 6 * 60 * 1000},
					{key = "flawless", title = "Flawless", points = 10, desc = "Finish without anyone dying."}
				}}
		}
	}
}
