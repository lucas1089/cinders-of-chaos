-- Realm War Frontier (O864 phase 2, docs/GUERRA_DOS_REINOS.md section 6 "A Fronteira"): the 9 hunt zones of the strip
-- between Sky and Hell, levels 1500-2500. Plain table, loaded with
--     ChaosRealmFrontierConfig = dofile("data/scripts/chaos/realmwar_frontier_config.lua")
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- Each zone is one area planner plan (server/tools/areaplan/realm_frontier/plans/<id>.json) compiled twice from one
-- layout and one seed (server/tools/realm_frontier.py build): once in the sky skin, once in the hell skin. A skin is the
-- approved realm theme of areagen_config.lua `realms` (sky_heaven, hell_pit: their grounds, borders, decoration ids and
-- weights) with the numbers of `structure` below, so both skins draw the same cells: the walkable tiles, the floor
-- changes, the blocking pieces and the spawn points stay; only ground, border and decoration ids change.
-- The install step realmfrontier (server/tools/install_realm_frontier.py) places the side that owns each zone and swaps
-- a zone at the weekly restart when its owner changed. It does nothing while realmwar_config.lua `enabled` is false.
ChaosRealmFrontierConfig = {
	-- the client pair of the realm pieces (areagen_config.lua realms.pair, client_pair.PAIR_LIBRARY_REALMS)
	pair = 98,

	-- the two skins: the realm theme each one starts from
	skins = {sky = "sky_heaven", hell = "hell_pit"},

	-- the numbers both skins share (the theme's own ids and weights stay). Each theme keeps its 8 patch families in
	-- order; patch k of the sky and patch k of hell take the share and radius of row k. The pool family is the theme's
	-- rock (a hole to the void in the sky, a lava pool in hell). Decoration clusters keep each theme's items.
	structure = {
		rimWidth = 2,
		patches = {
			{share = 0.06, radius = {2, 4}}, {share = 0.04, radius = {2, 3}}, {share = 0.04, radius = {2, 3}},
			{share = 0.04, radius = {2, 4}}, {share = 0.03, radius = {1, 3}}, {share = 0.03, radius = {2, 3}},
			{share = 0.02, radius = {1, 2}}, {share = 0.02, radius = {1, 2}}
		},
		pools = {{share = 0.025, radius = {1, 3}}},
		decor = {share = 0.07, clusters = {{per1000 = 4, size = {3, 5}, radius = 1}, {per1000 = 3, size = {2, 4}, radius = 1}}},
		obstacles = {share = 0.01},
		-- lights and props: the generator blocks the cell of each one, but some pieces walk in the game (the wisp, the
		-- halo, the hell flames, the orb, the gate glow). So the rows are given here, in the same order of walking and
		-- blocking pieces with the same weights on each side: the k-th light of a zone walks in both versions or in neither
		-- (same total, the walking rows first). The demon seal (a flat prop) lies among hell's scattered pieces.
		lights = {per100 = 2, spacing = 7, rows = {
			sky = {{49420, 6}, {49357, 2}, {49359, 2}},
			hell = {{49491, 3}, {49492, 2}, {49495, 1}, {49490, 2}, {49470, 1}, {49471, 1}}
		}},
		props = {per100 = 1.5, spacing = 5, rows = {
			sky = {{49408, 2}, {49409, 2}, {49411, 1}, {49407, 1}, {49410, 1}, {49412, 1}, {49413, 1}, {49414, 1}, {49395, 1},
				{49396, 1}, {49397, 1}, {49398, 1}, {49399, 1}, {49400, 1}, {49401, 1}},
			hell = {{49468, 4}, {49483, 7}, {49484, 6}}
		}},
		scatterAdd = {hell = {{49496, 1}}}
	},

	-- the casts: monsters of each side by level band (existing monsters of level 1500-2500: the bounty pool and the
	-- hunt monsters above level 2000 of O763). A zone's spawns take the cast of its band; the two sides never share a
	-- monster. Equal weights: the k-th spawn of a zone draws the same row number in both versions where the lists match.
	bands = {
		{id = "b1500", level = {1500, 1700}},
		{id = "b1700", level = {1700, 1900}},
		{id = "b1900", level = {1900, 2100}},
		{id = "b2100", level = {2100, 2300}},
		{id = "b2300", level = {2300, 2500}}
	},
	casts = {
		sky = {
			b1500 = {"Ashveil Hierarch", "Hollowhorn", "Oathbroken Colossus"},
			b1700 = {"Siege Behemoth", "Ironmask Warbreaker", "Gnarlback"},
			b1900 = {"Gnarlback", "Rimehide Mauler", "Sorrowmere Weeper"},
			b2100 = {"Rimehide Mauler", "Sorrowmere Weeper", "Rimewrath Lancer"},
			b2300 = {"Gravelight Warden", "Ashfall Penitent"}
		},
		hell = {
			b1500 = {"Cinderskull Reaver", "Bloodantler Fiend", "Cinderhorn Juggernaut"},
			b1700 = {"Cinderhorn Juggernaut", "Wraithbone Stalker", "Gnawbone Swarm"},
			b1900 = {"Mirecoil Wyrm", "Pyrewing Tyrant", "Pyre Stork"},
			b2100 = {"Bogwake Mourner", "Soot Hangman"},
			b2300 = {"Soot Hangman", "Emberlode Behemoth", "Ossuary Matriarch", "Umbral Devourer"}
		}
	},

	-- spawn numbers of every zone (areagen_core.lua spawns(): per 100 hunt tiles, packs)
	spawns = {density = 4.0, minDistance = 6, packChance = 55, packMin = 2, packMax = 3, safeRadius = 8, spawntime = 75},

	-- the 9 zones, west (nearest the Sky) to east (nearest Hell); `centre` is the middle zone of the design (the boss
	-- zone of section 8). Origins: a free strip of the planner's world box (x 14340-15400, y 16200-16299, floor 7),
	-- 112 tiles apart; the install refuses a zone whose box meets tiles of the map.
	zones = {
		{id = "broken_bridge", name = "The Broken Bridge", namePt = "Ponte Partida", band = "b1500"},
		{id = "ashen_stair", name = "The Ashen Stair", namePt = "Escada de Cinzas", band = "b1500"},
		{id = "pale_gate", name = "The Pale Gate", namePt = "Portão Pálido", band = "b1700"},
		{id = "weeping_field", name = "The Weeping Field", namePt = "Campo do Pranto", band = "b1700"},
		{id = "sundered_heart", name = "The Sundered Heart", namePt = "Coração Partido", band = "b1900", centre = true},
		{id = "ember_choir", name = "The Ember Choir", namePt = "Coro das Brasas", band = "b1900"},
		{id = "fallen_halo", name = "The Fallen Halo", namePt = "Auréola Caída", band = "b2100"},
		{id = "scorched_vigil", name = "The Scorched Vigil", namePt = "Vigília Queimada", band = "b2100"},
		{id = "last_threshold", name = "The Last Threshold", namePt = "Último Limiar", band = "b2300"}
	},

	-- the zone owner state the server writes (the data folder, read by install_realm_frontier.py):
	--   {"zones": {"<id>": "sky" | "hell" | "neutral", ...}}
	-- neutral (and a zone the file does not name) keeps the version already on the map; a zone not on the map yet gets
	-- `firstSide`.
	stateFile = "chaos_realmwar_frontier.json",
	firstSide = "sky",

	-- the way in (owner decision 1 of the design: a new continent linked to the temples by teleports). Each zone's
	-- arrival is in the manifest (server/tools/areaplan/realm_frontier/manifest.json); a row names the temple side it
	-- starts from. Every zone has its own exit portal (areagen aid exit: back to the player's temple).
	-- Placing (O864 phase 6): a row may carry `at = {sky = {x, y, z}, hell = {x, y, z}}`, the temple tile of each side it
	-- starts from (OWNER: a free tile in the temple; none is set yet). The install step realmfrontier lays the teleport
	-- `item` there with the row's arrival as its destination, through the map write guard, only when it runs: the step
	-- runs only with realmwar_config.lua enabled = true and pair 98, so nothing is placed while the war is off. A row
	-- without its tile is logged and skipped. `placed` stays false: the manifest never claims a teleport the map lacks.
	teleports = {
		placed = false,
		item = 1387, -- the magic forcefield (hunt_teleports_config.lua items.portal)
		rows = {
			{zone = "broken_bridge", from = "sky"}, {zone = "ashen_stair", from = "sky"}, {zone = "pale_gate", from = "sky"},
			{zone = "weeping_field", from = "sky"}, {zone = "sundered_heart", from = "both"},
			{zone = "ember_choir", from = "hell"}, {zone = "fallen_halo", from = "hell"}, {zone = "scorched_vigil", from = "hell"},
			{zone = "last_threshold", from = "hell"}
		}
	}
}
return ChaosRealmFrontierConfig
