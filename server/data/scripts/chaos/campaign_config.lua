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
	-- on a map built since O1197 the city record names the middle of a 3 x 3 waypoint seal on the plaza instead; O1216: a
	-- step onto that middle tile opens the window, a "go" is taken anywhere on the seal and useRange round it
	stone = {minRange = 2, maxRange = 5, sealRange = 1},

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
		killNote = 10, -- a kill step says its count every killNote kills
		-- O1038: a kill counts for every party member of the killer that has the step: on the killer's floor within
		-- partyRange tiles, when it dealt damage or the party shares experience (mainquest_core.lua M.credited's rule)
		partyRange = 30,
		-- O1038 (owner audit 2026-12-16: the acts paid nothing on the campaign map, where the main quest rests): an act's
		-- reward when its quest is done, once per character (the act bit is set once). gold = `mins` minutes of hunting
		-- income (embercache_config.lua income, as the main quest's steps) at `level`, the act's last level; items: the
		-- cheap orbs and the Orb of Sockets of the main quest (Awakening 29851, Upheaval 29856, Fate 29857, Sockets 24692).
		-- The whole campaign, final included, stays under mainquest_config.lua reward.maxShareOfHunting (7%) of the ideal
		-- hunting gold from level 8 to the last act's level (tools/mainquest_model.lua --check holds it). Acts skipped by the
		-- account skip pay nothing. A row a place: the prologue, acts I-VI
		rewards = {
			{level = 15, mins = 10, items = {{29851, 1}}},
			{level = 80, mins = 10, items = {{29856, 2}}},
			{level = 180, mins = 10, items = {{29856, 3}, {29857, 1}}},
			{level = 240, mins = 8, items = {{29857, 1}}},
			{level = 300, mins = 8, items = {{24692, 1}, {29857, 1}}},
			{level = 365, mins = 8, items = {{29856, 4}}},
			{level = 400, mins = 4, items = {{29857, 1}}},
		},
		-- the last act's boss is the campaign's Vael (the main quest boss, mainquest_config.lua boss.reward): the same
		-- gold, orbs, Vigil reputation and the achievement Ember-Sworn (its title), on top of the last act's row
		final = {gold = 180000, items = {{29857, 2}, {24692, 1}}, repGain = 800, achievement = "mainquest_boss"},
		-- O1038: what the act's quest giver (Warden Ysolde in every campaign city) says to "quest" / "oath" / "missão"
		-- (data/npc/scripts/chaos_faction_npc.lua, the NPC's own Lua state: it reads the act mask of the storage): a line
		-- an act place, pt-BR in i18n_strings.lua. `done` after the last act
		talk = {
			"Brenmoor burns and the Oath needs hands. Clear the road and the well, and meet the Ember's first warden at the end of it.",
			"Varn's fields feed the Tithe Fortress. Thin their patrols, grow strong in the villages, then break the fortress gate.",
			"Ostenvale's dead do not rest. Walk its suburbs, go down into the Blackember catacombs and end what waits in the cathedral.",
			"The stair to the Firmament is broken, not closed. Climb it, keep to the gardens until you are ready, then find the servants' halls.",
			"The Citadel's choir still sings for something that should not hear it. Silence the walls, then the hall of the choir.",
			"The Wound opens on rivers of fire. Every step down is hotter than the last: go as deep as the furnaces and come back.",
			"The Lake of Fire, the inverted cathedral and the Faceless Throne. This is the last of the Oath. Go, and come back sworn.",
		},
		talkDone = "You carried the Oath through every act. What waits beyond it is in your quest log: the Oath goes on past level 500.",
		talkHint = "The quest tracker on your screen shows this step. Turn on \"Quest guide\" in the options and a light leads you there.",
		-- O1193 (a player on Discord, owner 2026-12-27): her greeting says where to go, what to do there and what the act pays, by
		-- the step the character is on (campaign_core.lua K.brief)
		brief = {
			kill = "%s: go to %s (level %d to %d) and slay %d monsters there. You have %d.",
			reach = "%s: go to %s (level %d to %d) and find its last room.",
			boss = "%s: defeat %s, the boss at the end of the act.",
			hold = "%s: reach level %d first. Hunt in %s.",
			holdNo = "%s: reach level %d first.",
			pay = "When the act is done you win %s gold and %s.",
			hello = "Hello, |PLAYERNAME|. ",
			menu = "Say {quest} for this again, {contracts} for paid hunts, {quartermaster} for the shop, or {lore} to hear who we are.",
		},
		-- O1038: after the last act the main quest's Chapter 8 "Beyond the Oath" (levels 525-2000, the endgame systems,
		-- no base map place) runs on the campaign map from this step (mainquest_config.lua campaign.resumeAt)
	},

	-- instances (phase 2, owner 2026-12-11): the copies of an act are instances that open and close by demand. Copy 0
	-- is always open; the next opens when every open one holds openShare of its cap (cap = the players a copy is made
	-- for, 50 by default, a spawn block per 2 players at launch); an open one but the first that stays empty
	-- closeAfterSec closes and its monsters are cleared; a closed one spawns nothing. The picker (opcode 131 "inst") lists
	-- the open ones by crowd: low under lowShare of the cap, high from highShare. It is used within startRadius of a
	-- zone's start (the area's entrance: the step keeps the relative position) or at a city waypoint stone (the zone's
	-- start of that instance), never in a fight
	instances = {enabled = true, openShare = 0.8, closeAfterSec = 600, lowShare = 0.34, highShare = 0.75},

	-- level bands (owner 2026-12-15, beta): a character below the band of the zone it stands in (campaign_world.json
	-- `level`) is told once a zone and a session: a toast of the ordinary queue (game_chaosnotify "levelhint", it waits
	-- under an open window) and a status line in the chat; a login more than sessionGapSec after the logout starts a new
	-- session, a reconnect within it does not. Nothing is refused
	levelHint = {enabled = true, sessionGapSec = 900},

	-- the quest giver by its pt-BR name inside a pt-BR step sentence (owner 2026-12-18: "Fale com a Guardiã Ysolde", the
	-- name of the Oath's texts); English keeps the NPC's name
	npcNames = {["Warden Ysolde"] = {pt = "a Guardiã Ysolde"}},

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
		city = "City", -- the heading over the way back to the city in the window of a hunt's waypoint (O1216)
		toCity = "You are back in %s.",
		busy = "One moment.",
		off = "There is no campaign on this map.",
		qChapter = "Chapter %d: %s. %s",
		qTalk = "Quest: speak with %s in %s (say \"quest\").",
		qKill = "Quest: slay monsters in %s (%d of %d).",
		qReach = "Quest: reach %s.",
		qBoss = "Quest: defeat %s.",
		guideStairs = "Stairs to %s", -- the quest guide's name of a target on another floor of a hunt (O1207)
		qHold = "Quest: reach level %d before %s. Hunt in %s meanwhile.",
		qHoldNo = "Quest: reach level %d before %s.",
		reward = "Act reward: %s gold to your bank.",
		rewardItem = "Act reward: %d x %s.",
		trackerTitle = "Campaign",
		levelHint = "%s: recommended level %d to %d",
		qBossDown = "%s is defeated. Finish the act's quest to open the way.",
		instGo = "You move to instance %d of %s.",
		instSame = "You are already in that instance.",
		instFull = "That instance is full. Pick another.",
		instClosed = "That instance has closed. Pick another.",
		instWhere = "Stand at a zone's entrance or a city waypoint to change instance.",
		instOpened = "Instance %d of %s opened."
	}
}
