-- Numbers and names of the points of interest (poi.lua, poi_core.lua; client game_mapmarkers). server/README.md
-- "Map markers". The marks of the map itself are generated at install (data/chaos_poi.lua, tools/gen_poi.py); what is
-- placed when the server starts (the Chaos NPCs, the portals next to the temples, the dungeons) is found here.
-- Lua 5.1 / LuaJIT and 5.3.
return {
	dataFile = "data/chaos_poi.lua",
	revealRange = 20, -- a discoverable mark is revealed when the character comes this close (squares, same floor)
	checkMs = 2000, -- how often the online characters are checked for reveals
	saveMs = 60000, -- the discoveries of a character are written at most this often (and at logout)
	firstScanMs = 20000, -- the runtime marks are looked for this long after the start (the systems place their NPCs and
	rescanMs = 300000, -- portals at startup) and again this often (an event portal comes and goes)
	templeRadius = 12, -- the runtime scan: NPCs and portals this close to a temple
	hubRadius = 1, -- the runtime scan also looks this close to each stall of the hub (npc_booths_config.lua; any Chaos NPC there)
	setMs = 500, -- a client's "set" at most this often
	staffGroup = 4, -- /poi (status | reset | all) for this group and up

	-- the Chaos NPCs (they stand next to temples): name (lower case) -> shown name
	npcs = {
		["material broker"] = "Material Broker (professions)",
		["mordecai ashwager"] = "Mordecai Ashwager, the Gambler",
		["keeper of trials"] = "Keeper of Trials (Vocation Trials)",
		["ascendant oracle"] = "Ascendant Oracle (ascension)",
		["warden ysolde"] = "Warden Ysolde (faction quartermaster)",
		["forgemaster brannoc"] = "Forgemaster Brannoc (faction quartermaster)",
		["cantor velith"] = "Cantor Velith (faction quartermaster)",
		["elder bramwyn"] = "Elder Bramwyn (faction quartermaster)",
		["wandering merchant"] = "Wandering Merchant",
		["archivist maelis"] = "Archivist Maelis (tales and lore)",
		["archivist odrenna"] = "Archivist Odrenna (line spell quests)"
	},

	-- O410: the quest givers among them: their mark is of kind "quest" (the quest marker and the Quests filter of
	-- game_mapmarkers), always shown like the other NPCs in town
	questNpcs = {
		["archivist maelis"] = true, -- the tales (tales.lua)
		["archivist odrenna"] = true, -- the line spell quests (spellquest.lua)
		["ascendant oracle"] = true, -- the ascension quest (ascension_quest.lua)
		["keeper of trials"] = true -- the Vocation Trials (trials.lua)
	},
	-- O410: the character's next quest steps (the quest sources: tales.lua, spellquest.lua) as "questgoal" marks, sent
	-- to a client that shows points of interest when they change, checked every questMs; at most questGoalMax marks,
	-- questHunts hunting areas per kill step
	questMs = 4000,
	questGoalMax = 12,
	questHunts = 2,
	-- O415: the marks over the NPCs' heads (action `npcmarks`, the quest sources `ChaosPoi.markSources`: tales.lua,
	-- spellquest.lua, ascension_quest.lua), checked every questMs and sent as a difference. gold "!" a quest this character
	-- can start now, gold "?" a step to turn in or report to this NPC, grey "!" a quest that waits for a level (`locked`,
	-- off by default); O1031: grey "?" a quest of this NPC in progress (`progress`, the systems send it always; also the
	-- campaign act quests of campaign.lua and the main quest of mainquest.lua). `max`: NPCs marked at once.
	-- `mobs`: the names of quest monsters sent at once (action `mobmarks`, `ChaosPoi.mobSources`)
	marks = {locked = false, max = 24, mobs = 120},

	-- the portals the systems put next to the temples, found by their action id, read from the owning system's config
	-- (config file + path) or from a global table (global path), so the numbers live in one place only
	portals = {
		{kind = "portal", name = "Hideout portal", config = "hideout_config.lua", path = {"aid", "enter"}},
		{kind = "guild", name = "Guild hall portal", config = "guild_config.lua", path = {"hall", "aid", "enter"}},
		{kind = "portal", name = "The Ember Descent", config = "descent_config.lua", path = {"aid", "portal"}},
		{kind = "portal", name = "The Ashen Sepulchre (raid)", config = "raid_config.lua", path = {"aid", "portal"}},
		{kind = "portal", name = "Ember Gate (Ascended Omens)", config = "uber_config.lua", path = {"portalActionId"}},
		{kind = "portal", name = "Guild siege portal", config = "siege_config.lua", path = {"aid", "enter"}},
		{kind = "boss", name = "World boss portal", global = {"Chaos", "worldBoss", "aid", "enter"}}
	},

	-- the dungeons of the base dungeon system (DUNGEON_SYSTEM) at their entry point, discovered like hunting areas
	dungeons = true
}
