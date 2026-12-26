-- The Slaughtering Grounds (O1177): waves of monsters from four gates, a boss every ten waves, a rest every five where the
-- players stop with all the loot or go on under one of three curses. Every number of the mode lives here. Rules:
-- slaughter_core.lua; engine: slaughter.lua; client: game_slaughter (extended opcode ChaosOpcodes.slaughter); overview:
-- server/README.md "Slaughtering Grounds (O1177)".
-- Loaded with ChaosSlaughterConfig = dofile("data/scripts/chaos/slaughter_config.lua"). Lua 5.1 / LuaJIT and Lua 5.3.
return {
	enabled = true,

	minLevel = 100,
	maxPlayers = 4,
	partyRange = 12, -- party members farther than this from the leader stay out

	-- ------------------------------------------------------------------ the arena (built at runtime, like the tower's)
	arenaBase = {x = 2000, y = 2100, z = 7}, -- below the Infinity Tower's row; this part of the map has no tiles
	slotSpacing = 40,
	maxSlots = 16,
	inner = 21, -- odd: the gates are 10 tiles from the middle, inside the range in which the engine keeps a monster awake
	groundId = 413,
	walls = "darkstone",
	look = {themes = {"ember", "crypt", "stone", "dark"}, variants = 4, keepRadius = 3, cover = 4, lights = 8},

	limits = {warnAt = {300, 60, 10}, maxRuns = 16, waitlist = true},
	runTimeLimit = 3600, -- a whole run; at the end everyone still inside keeps all the loot

	-- ------------------------------------------------------------------ the waves
	startDelay = 5, -- seconds before wave 1
	nextDelay = 3, -- seconds between two waves
	waveTime = 120, -- seconds to clear a wave; out of time counts as a fall
	bossTime = 300,
	bossEvery = 10,
	restEvery = 5,
	restTime = 40, -- seconds to answer at a rest; no answer is a stop with all the loot
	perPlayer = 2, -- monsters for every player after the first
	minCount = 4, -- one a gate
	extraEvery = 5, extraMax = 6, -- one more monster every 5 waves, at most 6
	bossHelpers = 4, -- monsters beside a boss, one a gate
	bossPerPlayer = 0.7, -- boss health for every player after the first

	-- A wave is a floor of the Infinity Tower (infinitytower_balance_config.lua, validated by tools/tower_model.py): the
	-- floor whose level is the group's highest level x (start + step x n + accel x n^2), n = wave - 1. So wave 1 is easy,
	-- wave 10 is about the character's own level and wave 30 about twice it.
	level = {start = 0.70, step = 0.03, accel = 0.0006},
	-- on top of the floor, every wave adds this much health and damage (percent of wave 1), so a wave is harder than the
	-- one before also where two waves fall on one floor (levels 100 to 300)
	climb = {health = 1.5, damage = 1.0},
	-- below floor 10 the tower's boss is the one of level 300: its health and hits follow the floor's own curve instead
	bossFloorFrom = 10,

	-- ------------------------------------------------------------------ what a wave pays
	-- experience: a cleared wave pays xpShare of the leveling model's experience a minute (rift_core.lua
	-- R.expRatePerMinute) for the seconds it took, at most xpSeconds (a boss wave bossXpSeconds): never more than hunting
	-- before curses, and waiting pays nothing
	xpShare = 0.8,
	xpSeconds = 45,
	bossXpSeconds = 120,

	-- ------------------------------------------------------------------ the locked loot
	-- What the monsters drop goes into the player's locked bag, one corpse after the other round the group. Gear under
	-- `keepRarity` (stored ids of data/lib/chaos_rarity.lua: 3 Magic) and plain things an NPC buys are sold into the bag's
	-- gold. A stop gives keepStop of it, a fall keepFall.
	bag = {keepRarity = 3, maxEntries = 200},
	keepStop = 1.0,
	keepFall = 0.5,

	-- ------------------------------------------------------------------ the curses
	-- Every rest offers three different kinds, each of a rarity drawn by `weights` of the rest's number (the last row
	-- repeats). A curse stays for the run and adds up with the ones before. value: percent by rarity (common, uncommon,
	-- rare, legendary); xp / loot: percent added to the experience and to the loot.
	rarities = {"common", "uncommon", "rare", "legendary"},
	weights = {{60, 30, 9, 1}, {45, 35, 16, 4}, {32, 36, 24, 8}, {22, 34, 30, 14}},
	xp = {4, 7, 12, 18},
	loot = {6, 11, 19, 32},
	maxXp = 50, -- the most the curses of a run add, percent
	maxLoot = 80,
	-- gold (the coins and what is sold) grows by this share of the loot bonus only: stacks, gear and orbs by all of it. So
	-- a run's gold stays under 1.5 x hunting (tools/gold_faucets_model.lua --check)
	goldPart = 0.35,
	offerCount = 3,
	curses = {
		-- side: "monster" (they grow) or "player" (you weaken); favour: which reward counts half more, the other half less
		{key = "vigor", side = "monster", kind = "health", value = {10, 18, 30, 48}, favour = "loot"},
		{key = "fury", side = "monster", kind = "damage", value = {6, 11, 18, 28}, favour = "loot"},
		{key = "swiftness", side = "monster", kind = "speed", value = {10, 18, 28, 40}, favour = "xp"},
		{key = "horde", side = "monster", kind = "count", value = {12, 22, 35, 55}, favour = "loot"},
		{key = "elites", side = "monster", kind = "tier", value = {8, 14, 22, 35}, favour = "loot"},
		{key = "tyrant", side = "monster", kind = "boss", value = {15, 28, 45, 70}, favour = "loot"},
		{key = "frailty", side = "player", kind = "taken", value = {5, 9, 15, 24}, favour = "xp"},
		{key = "withering", side = "player", kind = "healing", value = {8, 14, 22, 34}, favour = "xp"},
		{key = "weakness", side = "player", kind = "dealt", value = {6, 10, 16, 25}, favour = "xp"}
	},
	-- the most one kind can add up to, percent (a player never heals or hits for nothing)
	kindCap = {healing = 60, dealt = 45, speed = 80, count = 120, tier = 80},

	-- ------------------------------------------------------------------ the ladders (the tower's 30 day season)
	-- wave: the highest cleared wave, ties by the shorter time; time: the shortest time to clear markWave
	markWave = 20,
	ladderRows = 25,

	-- ------------------------------------------------------------------ the testers beside the players (O595)
	tester = {reserve = 4}
}
