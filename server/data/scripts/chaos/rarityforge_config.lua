-- The Rarity Forge (O931, owner 2026-12-08 "caminho de upgrade de raridade"): a page of the Crafting window. Every number
-- lives here. Plain table, no engine calls (read by tests/rarityforge_test.lua and tools/rarityforge_model.py).
-- Rules: rarityforge_core.lua; engine glue: rarityforge.lua; client: the Rarity page of game_crafting (game_rarityforge).
-- server/README.md "Rarity Forge (O931)", docs/FORJA_DE_RARIDADE.md. Lua 5.1 / LuaJIT and 5.3.
--
-- It is the gold and essence road beside the Conquest refinement (conquest_config.lua `refine`, tokens): the same checks
-- (conquest_core.lua K.refineCheck: gear with a rarity, no unique, not ruined, not corrupted) and the same step
-- (ChaosConquest.raiseRarity: every modifier kept, one new one that fits), so the two roads give one result. On top of
-- the refinement it opens the last step, Legendary -> Divine, which no road gave but luck (an Orb of Fate):
--
--   steps     one rarity up a step, from the item's place (Common 1 .. Legendary 5). Gold = gold x (1 + item level /
--             ilvlDiv), never under npcFloor x what an NPC pays more for the item after the step (data/lib/
--             chaos_item_prices.lua: a step never pays back at a Loot Buyer), paid with Chaos.pay (coins, then the bank),
--             gold sink "rarityforge". Essences of the deterministic crafting (O870, chaos_craftlayer_config.lua): `count`
--             of tier `tier`, any family (the family the character holds most of goes first).
--   chance    the steps up to Legendary are certain. The Divine step (`divine`) succeeds with `chance`; a failure keeps the
--             item as it was and spends the gold and essences. Each failure counts in the chase pity (chase_pity_config.lua
--             source "divine", O753): the chance grows with the misses and the n-th attempt is certain. The window shows
--             the chance of the next attempt and the attempts left to the certain one.
return {
	-- OFF until the owner sees it in the client (the page ships with the next client release)
	enabled = false,
	opcode = 180, -- ChaosOpcodes.rarityForge (chaos_constants.lua)

	-- player storages 7103360 - 7103369 (server/README.md "Storage keys"): +0 steps made, +1 Divine steps won; +2..9 free
	storage = {base = 7103360, steps = 0, divine = 1, last = 7103369},

	minLevel = 100, -- the character level the forge opens at (the first essences drop from level 100 monsters)
	ilvlDiv = 100, -- gold x (1 + item level / ilvlDiv): an item level 150 piece pays 2.5x
	npcFloor = 1.25, -- the gold of a step is at least this x the NPC sale gain of the step
	sink = "rarityforge", -- metrics_config.lua goldSinks

	-- by the item's place before the step: 1 Common -> Uncommon .. 5 Legendary -> Divine
	-- tier: 1 Faint, 2 Lucid, 3 Vivid, 4 Searing (chaos_craftlayer_config.lua essences.tiers)
	steps = {
		{gold = 10000, tier = 1, count = 1},
		{gold = 30000, tier = 1, count = 2},
		{gold = 100000, tier = 2, count = 2},
		{gold = 300000, tier = 3, count = 2},
		{gold = 600000, tier = 4, count = 1}
	},

	-- the Divine step: a chance a try and the chase pity's source key (its n is sized by tools/chase_pity_model.lua)
	divine = {chance = 0.10, pity = "divine"},

	-- messages (English; pt-BR in i18n_strings.lua)
	messages = {
		disabled = "The Rarity Forge is closed.",
		level = "The Rarity Forge opens at level %d.",
		noItem = "Nothing to forge in that slot.",
		changed = "The item in that slot changed. Look at its price and try again.",
		gold = "Not enough gold (%d needed).",
		essences = "Not enough %s essences (%d needed).",
		up = "%s is now %s (%d gold, %d %s essences).",
		divineWon = "Divine! %s is now %s (%d gold, %d %s essences).",
		divineLost = "The Divine step failed: %s stays %s. Next chance %d%%, certain in %d tries.",
		busy = "One moment."
	}
}
