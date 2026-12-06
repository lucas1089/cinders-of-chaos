-- Place labels and interaction marks (O889; place_marks.lua, place_marks_core.lua; client game_placemarks; server/README.md
-- "Place labels and marks (O889)"). The client draws the place names over hunt teleports and portals itself, and a
-- small mark over NPCs (by what they do) and usable objects (depot, mailbox, forge, roulette ...). This file holds what a
-- person edits. Plain table, no engine calls (tests/place_marks_test.lua reads it). Lua 5.1 / LuaJIT and Lua 5.3.
return {
	enabled = true,
	-- ChaosOpcodes.placeMarks (chaos_constants.lua; README "Opcode collision check")
	opcode = 129,

	-- where the labels come from: the hunt teleports of the hall, their ways back, the floor and quest labels
	-- (hunt_teleports.lua), the city portals (cityportals.lua) and the fixed tile labels (tile_labels.lua). A player
	-- whose client draws the labels gets none of the old orange server texts of these sources.
	sources = {hunts = true, portals = true, tiles = true},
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
		["Cantor Velith"] = "shop", ["Elder Bramwyn"] = "shop", ["Forgemaster Brannoc"] = "shop", ["Warden Ysolde"] = "shop",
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
	-- objects at fixed tiles (a roulette lever, a forge): {kind = "roulette", pos = {x = 0, y = 0, z = 7}}. Empty until the
	-- owner names the tiles; other scripts add their own with ChaosPlaceMarks.point(kind, pos).
	points = {}
}
