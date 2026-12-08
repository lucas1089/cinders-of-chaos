-- ashrite_config.lua: every number of the Ashen Rite (O922; pt-BR "Rito das Cinzas"), a hunt event: a ritual circle that a
-- hunt kill may leave on the ground. Rules: ashrite_core.lua (tests/ashrite_test.lua); engine glue: ashrite.lua; client:
-- game_ashrite (extended opcode ChaosOpcodes.ashRite = 132). Plain table, loaded with dofile. Lua 5.1 / LuaJIT and Lua 5.3
-- compatible. No engine calls. Design and reasons: docs/RITO_DAS_CINZAS.md; server/README.md "Ashen Rite (O922)".
--
-- The loop: a kill in a hunt may leave a circle of ash glyphs round a cold brazier. The killer uses the brazier: Ring 1 of
-- the rite starts. Monsters of the hunt's own kind pour in from the edge of the circle; the bar fills as they die. A ring
-- cleared bursts its spoils round the circle (the loot explosion of O669). Then a choice: stoke the rite to the next ring
-- (more monsters, faster, more Magic and Rare ones, a shorter clock, a bigger burst) or seal it and take the seal's bonus.
-- At the last ring the Ashborn rises from the guardian's seal: a Legendary monster of the hunt. Killed, the rite is sealed
-- and Vesk the Ash Tinker comes to the circle for 90 seconds with a few wares for gold. A death or the clock running out
-- ends the rite: the bursts already paid stay, the seal's bonus and the ring under way are lost.
--
-- Balance: the gold is held by tools/gold_faucets_model.lua (--check: at most 1.5x the hunt curve, with the rite's own
-- kills; input `ashrite` of gold_faucets_balance_config.lua) and the pressure of the rings by tools/ashrite_model.py
-- (--check: kill pace against the median clear rate, survival of the median class at each ring from survival_model.py,
-- the boss's length). No ring rolls a unique, a set piece or a pinnacle fragment of its own (`chaseFree`): the chase pity
-- sources do not move. The tiers of the rite's monsters roll their stock loot as any Magic or Rare monster does.
return {
	-- OFF until the owner switches it on: live is unaffected while this is false
	enabled = false,
	name = "Ashen Rite",

	-- extended opcode (chaos_constants.lua ChaosOpcodes.ashRite) and the player storage block 7103240 - 7103249
	-- (server/README.md "Storage keys"): +0 os.time of the last circle left for the character, +1 rites sealed (a count),
	-- +2 .. +9 free
	opcode = 132,
	storage = {base = 7103240, lastRite = 0, sealed = 1, last = 7103249},
	-- action id of the brazier at the circle's heart (server/README.md "Action ids"; 47953 - 47954 reserved, 47954 free)
	aid = 47953,
	brazierId = 1481, -- coal basin (stock); it blocks its tile, so nobody stands on the start

	-- the season hook: while a season whose season_config.lua entry says `mechanic = "ashrite"` runs, its characters find
	-- circles `seasonOneIn` instead of `spawn.oneIn` (the rest of the realm keeps the plain chance)
	season = {mechanic = "ashrite", oneIn = 2000},

	-- ------------------------------------------------------------------ the circle
	spawn = {
		oneIn = 4000, -- one hunt kill in this many leaves a circle (a hunter of 1200 kills an hour: one every 3.3 hours)
		cooldownSeconds = 1800, -- at most one circle per character every 30 minutes (2 an hour at most)
		minLevel = 50, -- the character's level
		minMonsterHealth = 40, -- critters never leave one
		maxAlive = 6, -- circles on the whole server at once (placed or running)
		ttlSeconds = 300, -- a circle nobody starts fades after this long
		radius = 4, -- the circle's radius in tiles (the brazier in the middle)
		walkShare = 60, -- percent of the circle's ring tiles that must be walkable ground, else no circle
		searchRadius = 2, -- the circle may sit this many tiles from the kill to find room
		testerClear = 30 -- a tester's circle only while no player stands within this many tiles (testers' rule, O650)
	},

	-- ------------------------------------------------------------------ the rings (depths)
	-- kills: monsters to slay; seconds: the clock of the ring; alive: monsters on the field at once; speed: percent more
	-- speed for every monster of the ring; magic / rare: percent of the spawns that come Magic / Rare (monster_tiers.lua
	-- ChaosApplyTier: their modifiers are the affixes the name bar shows); gold: minutes of the hunt curve in the ring's
	-- burst; essences / orbs: counts in the burst (essences of the character's band, crafting layer of O870; orbs `orbKeys`).
	-- The clock shrinks and the pressure grows ring by ring; the pay per minute grows with it (tools/ashrite_model.py).
	rings = {
		{kills = 15, seconds = 170, alive = 5, speed = 0, magic = 6, rare = 1, gold = 1.0, essences = 0, orbs = 1},
		{kills = 19, seconds = 160, alive = 6, speed = 10, magic = 10, rare = 2, gold = 1.5, essences = 0, orbs = 1},
		{kills = 22, seconds = 150, alive = 7, speed = 20, magic = 14, rare = 3, gold = 2.0, essences = 1, orbs = 2},
		{kills = 24, seconds = 140, alive = 8, speed = 30, magic = 19, rare = 4.5, gold = 2.5, essences = 1, orbs = 2},
		{kills = 26, seconds = 130, alive = 9, speed = 40, magic = 24, rare = 6, gold = 3.5, essences = 2, orbs = 3}
	},
	spawnPerTick = 3, -- at most this many monsters rise per tick
	tickMs = 1000,

	-- the seal: claimed at a choice or earned by slaying the Ashborn, it pays `goldPerRing` minutes of the curve per ring
	-- cleared, in one more burst. A rite that fails loses it.
	seal = {goldPerRing = 0.75},

	-- the choice after a cleared ring (not after the last): the starter has `seconds` to pick; no pick seals the rite
	choice = {seconds = 20},

	-- the Ashborn: after the last ring's kills, the strongest kind of the rite's pool rises at the guardian's seal (the
	-- north edge of the circle) as a Legendary monster (monster_tiers.lua: x7.98 health and its modifiers), x `healthMult`
	-- more health; the rite fails when it lives `seconds`. Its burst adds an Orb of Fate with `fateChance` percent.
	boss = {tier = "legendary", healthMult = 1.5, seconds = 150, essences = 1, orbs = 2, fateChance = 25, fateId = 29857},

	-- the party: members within `radius` tiles of the circle at the start (same floor, same tester side) join; each one
	-- after the first adds killsPer percent kills and alivePer monsters on the field (at most aliveMax), and goldPer
	-- percent of the solo gold to a burst (the burst is the party's: the loot explosion lets the party take it)
	party = {radius = 12, maxMembers = 5, killsPer = 50, alivePer = 2, aliveMax = 20, goldPer = 50},

	-- the rite's monsters: the hunt's own. Names seen within `seenRadius` tiles of the circle when it is left (and the
	-- slain monster's), kept when the bounty pool knows them within `band` percent of the character's level (or does not
	-- know them); with none left, the bounty pool's hunt monsters of that band (at most `fallback` of the nearest levels)
	pool = {seenRadius = 8, band = 25, fallback = 6, maxNames = 6},

	-- cheap crafting orbs only (data/lib/chaos_crafting.lua keys): Awakening, Gilding, Upheaval
	orbKeys = {"transmutation", "alchemy", "chaos"},
	chaseFree = true,
	chaseKinds = {"unique", "set", "fragment"},

	-- ------------------------------------------------------------------ Vesk the Ash Tinker (the pedlar)
	-- comes to a sealed circle (a claim or the Ashborn slain; never after a failure) for `seconds`, with `stock` offers
	-- drawn by weight among those of the character's level. Each offer once per character. Price: `minutes` of the hunt
	-- curve at the buyer's level, rounded up to `round` gold, at least `minPrice`. A gold sink: nothing he sells is gold.
	pedlar = {
		name = "Vesk the Ash Tinker", -- server/data/npc/<name>.xml (installed by tools/install_ashrite.py)
		seconds = 90,
		stock = 4,
		round = 100,
		minPrice = 500,
		reach = 8, -- tiles from Vesk a buyer must stand within
		offers = {
			{key = "essence", kind = "essence", count = 1, minutes = 8, weight = 30, minLevel = 100},
			{key = "essences", kind = "essence", count = 3, minutes = 20, weight = 10, minLevel = 100},
			{key = "upheaval", kind = "orb", orb = "chaos", count = 5, minutes = 6, weight = 30},
			{key = "gilding", kind = "orb", orb = "alchemy", count = 3, minutes = 5, weight = 20},
			{key = "awakening", kind = "orb", orb = "transmutation", count = 10, minutes = 4, weight = 20},
			{key = "fate", kind = "item", id = 29857, count = 1, minutes = 30, weight = 10},
			{key = "rune", kind = "rune", count = 1, minutes = 25, weight = 12, minLevel = 150}
		}
	},

	-- the effects of the circle (names of CONST_ME_* looked up in _G; a missing one falls back to the first)
	effects = {
		idle = {"CONST_ME_PURPLEENERGY", "CONST_ME_MAGIC_RED"},
		active = {"CONST_ME_HITBYFIRE", "CONST_ME_MAGIC_RED"},
		guardian = {"CONST_ME_MORTAREA", "CONST_ME_MAGIC_RED"},
		burst = {"CONST_ME_FIREAREA", "CONST_ME_HITBYFIRE"},
		rise = {"CONST_ME_TELEPORT", "CONST_ME_POFF"},
		glyphMs = 2000, -- the glyphs flare every this many ms
		glyphs = 12 -- glyph points round the ring
	},

	-- messages (Chaos.t keys, pt-BR in i18n_strings.lua)
	messages = {
		left = "Ash glyphs burn into the ground round a cold brazier: an Ashen Rite. Use the brazier to begin.",
		notYours = "This rite answers only to the one who woke it and their party.",
		started = "The Ashen Rite begins: Ring %d. Slay %d monsters in %d seconds.",
		ring = "Ring %d of the Ashen Rite: slay %d monsters in %d seconds.",
		cleared = "Ring %d cleared: the rite bursts its spoils.",
		boss = "The guardian's seal breaks: the Ashborn rises!",
		sealed = "The Ashen Rite is sealed. Vesk the Ash Tinker comes to the circle.",
		claimed = "You seal the rite and take its spoils.",
		failed = "The Ashen Rite collapses: the spoils of the ring under way are lost.",
		faded = "The ash glyphs fade.",
		pedlarGone = "Vesk the Ash Tinker packs up and leaves.",
		noGold = "You do not have enough gold.",
		bought = "You buy %s from Vesk.",
		summary = "The rite pays: %d rings, %d bursts of spoils, %d essences, %d orbs."
	}
}
