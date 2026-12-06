-- Deterministic crafting (O870, owner 2026-12-05): every number of the essences, the socket runes and the Recipe Cube.
-- Plain table, loaded with  ChaosCraftLayerConfig = dofile("data/lib/chaos_craftlayer_config.lua")  by
-- data/scripts/chaos/craftcube_core.lua, data/lib/chaos_gems.lua (the runes sit in the gem sockets) and read by
-- server/tools/install_craftlayer.py (regular expressions: keep one item per line). server/README.md
-- "Deterministic crafting (O870)". Lua 5.1 / LuaJIT and 5.3.
--
-- Item ids: block 60001..60099 is reserved for this layer (far above the stock ids and the pair items, whose server ids are
-- the client id + 4000 and end at 50031 with pair 100). Each id is a new items.otb node, a copy of a stock node (its look
-- and flags; the client needs no new sprite). Essences: `sourceIds`, one per tier, a full-size stock crystal, gem, vial or
-- orb in the family's colour (flame red, frost blue, storm violet, venom green, vigor crimson / pink, fury orange); the
-- tiers read apart by shape: a small shard, a large shard, a giant cut gem, an orb (vigor: blood drops, a vial, a cut gem,
-- a heart). Runes: `sourceId`, a distinct stone, glyph or emblem per rune, never a stock spell rune's sprite (players
-- would take it for a spell rune). No source is the source or look of another system (install_craftlayer_test.py checks
-- it against every sourceId / clientId / stock / look field of server/data and server/tools). An id whose node is missing
-- on a server (ItemType(id):getId() == 0) never drops (craftcube_core.lua K.installed).

return {
	firstEssence = 60001, -- id = firstEssence + (family - 1) x #tiers + (tier - 1): 60001..60024
	firstRune = 60031, -- id = firstRune + (rune - 1): 60031..60038

	-- the level the cube opens at (the Crafting Bench's, data/lib/chaos_crafting.lua minLevel)
	minLevel = 20,

	-- ------------------------------------------------------------------ essences
	-- An essence rerolls a piece of gear into the essence's rarity (Magic or Rare) with ONE guaranteed modifier of its family at
	-- `modTier`, never above the best tier the item level allows (ChaosItemMods.maxTierFor); the rest random as a drop
	-- (ChaosCrafting.rollAffixes). The family's modifier is the first of `mods` the item's kind may roll (ChaosItemMods.allowed).
	-- Refused: uniques, corrupted or ruined items, a bound modifier, an item of a higher rarity than the essence gives.
	-- `gold`: the cube's price of an imbue by tier (a gold sink). Drops: `minLevel` .. `maxLevel` of the monster (loot.lua
	-- ctx.orbLevel, the orb gate's level), one tier per band.
	essences = {
		tiers = {
			{name = "Faint", rarity = 3, modTier = 3, gold = 1000, minLevel = 100, maxLevel = 449},
			{name = "Lucid", rarity = 3, modTier = 5, gold = 3000, minLevel = 450, maxLevel = 949},
			{name = "Vivid", rarity = 4, modTier = 6, gold = 8000, minLevel = 950, maxLevel = 1549},
			{name = "Searing", rarity = 4, modTier = 7, gold = 20000, minLevel = 1550, maxLevel = 99999}
		},
		families = {
			{key = "flame", name = "Flame", sourceIds = {29513, 29519, 27187, 29601}, mods = {"ignitechance", "fireres"}},
			{key = "frost", name = "Frost", sourceIds = {29509, 29515, 27185, 29605}, mods = {"chillchance", "coldres"}},
			{key = "storm", name = "Storm", sourceIds = {29512, 29518, 27290, 29603}, mods = {"shockchance", "lightningres"}},
			{key = "venom", name = "Venom", sourceIds = {29510, 29516, 27186, 29600}, mods = {"poisonchance", "chaosres"}},
			{key = "vigor", name = "Vigor", sourceIds = {27179, 27713, 27375, 27172}, mods = {"maxlife", "lifeleechw", "lifeleech"}},
			{key = "fury", name = "Fury", sourceIds = {29508, 29514, 27291, 29602}, mods = {"attackspeed", "gearspeed", "bossdamage", "movespeed", "dodge"}}
		},
		-- loot chance per kill (per 10000) of one essence (a random family at the band's tier), by monster tier; x the loot layer's
		-- rate, item find and pack factor (loot.lua step 3d, like the gems)
		drop = {normal = 2, magic = 6, rare = 12, legendary = 120, boss = 200}
	},

	-- ------------------------------------------------------------------ socket runes
	-- A socket rune sits in a gem socket (data/lib/chaos_gems.lua: the same sockets, totals and caps as the gems) with ONE fixed
	-- effect in every kind of gear (weapon, armour, jewellery), chosen by the player by the rune. Values below a Polished gem.
	-- Runes do not combine. Taking one out unharmed costs `removeCost` gold (bank first); shattering it is free.
	runes = {
		removeCost = 25000,
		minLevel = 150, -- drops from monsters of this level and up
		drop = {normal = 1, magic = 3, rare = 6, legendary = 60, boss = 100},
		list = {
			{key = "vigor", name = "Rune of Vigor", sourceId = 29581, effect = "maxhealth", value = 60},
			{key = "insight", name = "Rune of Insight", sourceId = 23754, effect = "maxmana", value = 45},
			{key = "haste", name = "Rune of Haste", sourceId = 29925, effect = "movespeed", value = 1},
			{key = "cinders", name = "Rune of Cinders", sourceId = 29923, effect = "res_fire", value = 3},
			{key = "rime", name = "Rune of Rime", sourceId = 27712, effect = "res_ice", value = 3},
			{key = "storms", name = "Rune of Storms", sourceId = 29921, effect = "res_energy", value = 3},
			{key = "dusk", name = "Rune of Dusk", sourceId = 26798, effect = "res_death", value = 3},
			{key = "wrath", name = "Rune of Wrath", sourceId = 29926, effect = "dmg_physical", value = 2}
		}
	},

	-- ------------------------------------------------------------------ Recipe Cube
	-- One recipe matches the items put in the cube (1 to 3 slots) and the player's choice. Every result stays inside the
	-- rarity and modifier limits of today (the same building blocks as the orbs); `gold` is paid on success (bank first).
	--   imbue        1 gear + 1 essence: the essence's reroll (gold by the essence tier)
	--   essence      3 essences of one family and tier: one of the next tier (the top tier does not combine)
	--   element      3 Rare items of one gear kind + a chosen element: the first one again as a Rare with that element's
	--                modifier at `modTier` (capped by the item level); item level = the lowest of the three
	--   unique       3 copies of one unique: one copy with `sockets` sockets (a unique has one; its fixed numbers are made
	--                again from today's spec)
	--   packtier     3 pack items (client pair 100) of one gear kind and loot tier: one random pack item of the next tier
	--                (hunt -> chest -> boss) of that kind, its level at most `levelMult` x the highest of the three; plain,
	--                item level the lowest of the three
	--   packset      3 pieces of one pack set: a piece of that set none of the three is
	recipes = {
		{key = "imbue", slots = 2},
		{key = "essence", slots = 3, gold = 0},
		{key = "element", slots = 3, gold = 10000, modTier = 4, elements = {"flame", "frost", "storm", "venom"}},
		{key = "unique", slots = 3, gold = 100000, sockets = 2},
		{key = "packtier", slots = 3, gold = {chest = 5000, boss = 20000}, levelMult = 1.3},
		-- the four sets of the "sets" category of client/tools/sprites/art_import/item_packs.csv (server ids)
		{key = "packset", slots = 3, gold = 15000, sets = {
			{key = "apothecary", ids = {50016, 50017, 50018, 50019}},
			{key = "arena", ids = {50020, 50021, 50022, 50023}},
			{key = "candle", ids = {50024, 50025, 50026, 50027}},
			{key = "nomad", ids = {50028, 50029, 50030, 50031}}}}
	},

	-- ms between two crafts of one character, and the backpack walk of the window (items listed, at most)
	cooldownMs = 400,
	maxListed = 64
}
