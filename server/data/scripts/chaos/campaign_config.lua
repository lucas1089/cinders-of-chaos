-- Campaign gates, copies and waypoints (O965, new map phase 1 part C). Every number lives here. Plain table, no engine
-- calls (read by tests/campaign_test.lua and tests/campaign_engine_test.lua). Lua 5.1 / LuaJIT and 5.3.
-- Rules: campaign_core.lua; engine glue: campaign.lua; client: game_campaign (the waypoint window).
-- server/README.md "Campaign gates, copies and waypoints (O965)".
--
-- The data is the campaign world of tools/world_campaign.py (O962): tools/install_world.py (O963) writes it as
-- data/lib/chaos_campaign.lua next to data/world/<id>-campaign.json. While that file is missing, or names another map
-- than config.lua mapName (today's live map), every part of this system is inert: no event, no item, no answer.
--
--   gates      a hole or a portal of the gate block (action ids 47110-47129) between two acts lets a character through
--              only when the boss of the act before is recorded as killed by that character (the act bit of storage +0)
--   bosses     keyed on the boss name of the data (the monster files come later); a kill marks the act for every
--              character in the boss's damage map and for every party member of theirs inside the copy's boss room
--   copies     entering a zone (a city portal room portal or a waypoint) goes to the copy of the leader, else of the most
--              party members, else the least full copy with room under its cap (players counted inside each copy box)
--   waypoints  the first step into a zone's start area (startRadius tiles round the start of any copy) unlocks it; a
--              waypoint stone beside each city temple opens the window (opcode 131) and travels to the least full copy
--   skip       an account whose character killed the last act boss may start at any act's first zone from a waypoint
--              (owner 2026-12-11) and passes the act gates
return {
	enabled = true, -- the switch of the whole system; it also stays inert without a campaign file for the map
	opcode = 131, -- ChaosOpcodes.campaign (chaos_constants.lua)
	dataFile = "data/lib/chaos_campaign.lua", -- written by tools/install_world.py from <id>-campaign.json

	-- player storages 7101030 - 7101039 (server/README.md "Storage keys"): +0 act bosses killed (a bit per act, by the
	-- act's place in the data), +1 .. +3 waypoints unlocked (30 zones a key, by the zone's place in the data), +4 is 1
	-- once the character finished the last act (the account skip reads it on every character of the account); act quests
	-- (phase 2): +5 act bosses killed (a bit per act), +6 step of the current act's quest, +7 kills of its kill step; +8..9 free
	storage = {base = 7101030, acts = 0, waypoints = 1, waypointKeys = 3, bitsPerKey = 30, finished = 4, bosses = 5, step = 6,
		kills = 7, last = 7101039},

	-- action ids: the gate block of the generator (one per gate between two acts) and our own block 47130 - 47139
	gateBlock = {47110, 47129},
	-- O974 (owner 2026-12-11 "don't separate the terrains with portals/gates. Leave them all open."): off, every act and
	-- its zones open from the start; on, the act gates and the room portals ask for the act before as in O965
	sealed = false,
	aid = {portal = 47130, waypoint = 47131}, -- +2..+9 free

	-- the waypoint stone made at startup beside each city temple (a city record may name `waypoint` = {x, y, z})
	items = {waypoint = 1387}, -- magic forcefield, without destination (the step is handled here)
	stone = {minRange = 2, maxRange = 5},

	startRadius = 5, -- tiles round the start of a copy that unlock its zone's waypoint (same floor)
	useRange = 1, -- a "go" from the window is taken within this many tiles of a waypoint stone
	watchMs = 2000, -- how often the start areas are watched
	roomMargin = 3, -- tiles round a copy's boss room that still count as "in the room" for the party credit
	accountCacheSec = 300, -- how long the account skip answer of the database is kept
	staffGroup = 4, -- /campanha

	effects = {go = 11, refuse = 3}, -- CONST_ME_TELEPORT, CONST_ME_POFF

	-- the NPCs of our own files on the city spots of the data (phase 2; tools/world_campaign.py CITY_NPCS): placed
	-- delayMs after the startup (after the per-temple placements: apothecary 4300, gamble 3000, item prices, professions),
	-- skipped where an NPC of the same name already stands within `radius` tiles. The priest, banker and shopkeepers of a
	-- city are NPC files of the generated world (data/npc/, spawned by the world's spawn file)
	-- O1030: shopRadius = tiles round the city's temple searched for an NPC its own system placed that belongs behind
	-- the counter of its stall in the market (data `shops`); a large city's market lies up to about 70 tiles off
	npcs = {kinds = {"apothecary", "gambler", "loot_buyer", "broker", "quest"}, delayMs = 9000, radius = 40, shopRadius = 90},

	-- act quests (phase 2): every act is a chapter of the Oath (mainquest_config.lua chapters, by the act's place; acts
	-- past the seventh take `endgame`). Steps from the data (campaign_core.lua K.questSteps): speak with the act's quest
	-- giver (stand within talkRange of her spot), slay `kills` monsters in each hunt zone but the last, reach the last
	-- zone, defeat the act boss. The act bit (the gate after the act) is set when the last step is done; with quests off
	-- the boss kill sets it. On a campaign map the old main quest rests (mainquest_config.lua campaign.replaced)
	quests = {
		enabled = true,
		chapters = {"cinderborn", "forge", "many", "ascension", "deep", "ruin", "unsworn"},
		endgame = "beyond",
		kills = 30,
		talkRange = 3,
		killNote = 10 -- a kill step says its count every killNote kills
	},

	-- instances (phase 2, owner 2026-12-11): the copies of an act are instances that open and close by demand. Copy 0
	-- is always open; the next opens when every open one holds openShare of its cap (cap = the players a copy is made
	-- for, 50 by default, a spawn block per 2 players at launch); an open one but the first that stays empty
	-- closeAfterSec closes and its monsters are cleared; a closed one spawns nothing. The picker (opcode 131 "inst") lists
	-- the open ones by crowd: low under lowShare of the cap, high from highShare. It is used within startRadius of a
	-- zone's start (the area's entrance: the step keeps the relative position) or at a city waypoint stone (the zone's
	-- start of that instance), never in a fight
	instances = {enabled = true, openShare = 0.8, closeAfterSec = 600, lowShare = 0.34, highShare = 0.75},

	-- messages (English; pt-BR in i18n_strings.lua)
	messages = {
		sealed = "The way is sealed: defeat %s to open it.",
		full = "Every copy of %s is full (%d players each). Try again in a moment.",
		travel = "You enter %s (copy %d of %d).",
		unlocked = "Waypoint unlocked: %s.",
		actDone = "%s is defeated: the next act is open to you.",
		finished = "You finished the campaign. Your other characters may start at any act from a city waypoint.",
		notNear = "Stand on a city waypoint to travel.",
		inFight = "You cannot travel during a fight.",
		closed = "That waypoint is not open to you.",
		busy = "One moment.",
		off = "There is no campaign on this map.",
		qChapter = "Chapter %d: %s. %s",
		qTalk = "Quest: speak with %s in %s.",
		qKill = "Quest: slay monsters in %s (%d of %d).",
		qReach = "Quest: reach %s.",
		qBoss = "Quest: defeat %s.",
		qBossDown = "%s is defeated. Finish the act's quest to open the way.",
		instGo = "You move to instance %d of %s.",
		instSame = "You are already in that instance.",
		instFull = "That instance is full. Pick another.",
		instClosed = "That instance has closed. Pick another.",
		instWhere = "Stand at a zone's entrance or a city waypoint to change instance.",
		instOpened = "Instance %d of %s opened."
	}
}
