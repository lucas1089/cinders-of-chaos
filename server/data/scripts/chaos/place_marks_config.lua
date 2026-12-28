-- Place labels and interaction marks (O889; place_marks.lua, place_marks_core.lua; client game_placemarks; server/README.md
-- "Place labels and marks (O889)"). The client draws the place names over hunt teleports and portals itself, and a
-- small mark over NPCs (by what they do) and usable objects (depot, mailbox, forge, roulette ...). This file holds what a
-- person edits. The roulettes and the crafting tables are found on the map by action id (`find`, install step placemarks). Plain table, no engine calls (tests/place_marks_test.lua reads it). Lua 5.1 / LuaJIT and Lua 5.3.
return {
	enabled = true,
	-- ChaosOpcodes.placeMarks (chaos_constants.lua; README "Opcode collision check")
	opcode = 129,

	-- where the labels come from: the hunt teleports of the hall, their ways back, the floor and quest labels
	-- (hunt_teleports.lua), the city portals (cityportals.lua) and the fixed tile labels (tile_labels.lua). A player
	-- whose client draws the labels gets none of the old orange server texts of these sources.
	sources = {hunts = true, portals = true, tiles = true, campaign = true, found = true},
	-- `campaign`: the waypoint stones, the portals and the ways back of the campaign map (campaign.lua, O1197); `found`: the
	-- name over an object of `find` (`foundLabels`)
	-- at most this many labels in one list (the hall has about 150 teleports; the list goes out once per login)
	maxLabels = 800,
	-- the list is built again at most this often (ms): a hideout or guild hall portal placed later is in the next one
	cacheMs = 15000,

	-- the kinds of marks the client knows (an image each, client game_placemarks placemarkslogic.lua KINDS)
	kinds = {"shop", "quest", "travel", "bank", "service", "depot", "mailbox", "forge", "roulette"},

	-- NPCs by name (exact, case does not matter). The Chaos NPCs of data/npc; a base NPC is named by `npcWords`.
	npcs = {
		["Loot Buyer"] = "shop", ["Material Broker"] = "shop", ["Veyra the Apothecary"] = "shop",
		["Wandering Merchant"] = "shop", ["Osric the Chandler"] = "shop", ["Iselde Varrow"] = "shop",
		["Widow Hessa"] = "shop", ["Mordecai Ashwager"] = "shop",
		["Cantor Velith"] = "shop", ["Elder Bramwyn"] = "shop", ["Forgemaster Brannoc"] = "shop",
		-- Ysolde is a quartermaster too, but she gives the main quest and the acts' Oath in every campaign city: the scroll
		["Warden Ysolde"] = "quest",
		["Archivist Odrenna"] = "quest", ["Ascendant Oracle"] = "quest", ["Keeper of Trials"] = "quest",
		["Keeper of the Pinnacle"] = "quest", ["Archivist Maelis"] = "quest",
		["Cassian Auric"] = "bank",
		["Tavish Coldhand"] = "service", ["Vessa Hollowmark"] = "service", ["Halvard Deedkeeper"] = "service",
		["Pell Ashmere"] = "service", ["Dorrin Alewright"] = "service", ["Herald of the Frontier"] = "service"
	},
	-- a whole word of an NPC's name that names its kind (the base NPCs: "Captain Haba" sails, "Banker Kael" banks).
	-- Lower case; the first word found wins.
	npcWords = {
		{"captain", "travel"}, {"ferryman", "travel"}, {"boatman", "travel"}, {"carpet", "travel"},
		{"banker", "bank"}, {"bank", "bank"},
		{"merchant", "shop"}, {"trader", "shop"}, {"smith", "shop"}, {"shopkeeper", "shop"}, {"vendor", "shop"}
	},

	-- usable objects by server item id. The depot lockers come from depot_config.lua lockerIds and the mailboxes from
	-- season_config.lua iso.mailboxIds (place_marks_core.lua K.objectIds adds them); list more here.
	objects = {
		-- depot = {}, mailbox = {}, forge = {}, roulette = {}
	},
	-- objects at fixed tiles: {kind = "roulette", pos = {x = 0, y = 0, z = 7}}. Hand rows only for a place `find` cannot
	-- see; other scripts add their own with ChaosPlaceMarks.point(kind, pos).
	points = {},

	-- objects found on the map by action id (owner 2026-12-06 "faça o recomendado": from data, never by hand). The
	-- install step `placemarks` (tools/gen_place_marks.py) reads the world map and writes the tile of every item with one
	-- of these action ids to data/lib/chaos_place_marks_found.lua; place_marks.lua reads that file. An id not on the map
	-- gets no mark and is named in the install output and the server log. One line per kind, ids on that line:
	--  roulette: the levers of the base roulettes (boss_roulette_config.lua and roulette_*_config.lua actionIds)
	--  forge: the base crafting tables (data/scripts/customs/crafting/1crafting_mod.lua categoryAIDs: herbalist,
	--         woodcutting, mining, general crafting, jewelsmith, armorsmith, weaponsmith)
	find = {
		roulette = {18562, 18563, 18564, 18565, 18566},
		forge = {38820, 38821, 38822, 38823, 38824, 38825, 38826},
	},
	-- the text over an object of `find`, by action id (O1197: a bare lever read as decoration)
	foundLabels = {
		[18562] = {en = "Boss Roulette", pt = "Roleta dos Chefes"},
		[18563] = {en = "Exercise Roulette", pt = "Roleta de Treino"},
		[18564] = {en = "Premium Roulette", pt = "Roleta Premium"},
		[18565] = {en = "Crystal Roulette", pt = "Roleta de Cristal"},
		[18566] = {en = "Crystal Roulette", pt = "Roleta de Cristal"},
	},
	-- at most this many marks of one action id (a roulette copied into a second town keeps both; the campaign world
	-- has seven cities, each with its crafting tables, O987)
	findMax = 8,
	-- the file the install step writes (relative to the server folder)
	foundFile = "data/lib/chaos_place_marks_found.lua"
}
