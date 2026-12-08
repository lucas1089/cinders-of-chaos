-- The Soul Album (O930, owner 2026-12-08 "Álbum de monstros com almas"): a page of the Bestiary. Every number lives here.
-- Plain table, no engine calls (read by tests/soulalbum_test.lua and tools/soulalbum_model.py). Lua 5.1 / LuaJIT and 5.3.
-- Rules: soulalbum_core.lua; engine glue: soulalbum.lua (hooks in bestiary.lua); client: the Album tab of game_bestiary.
-- server/README.md "Soul Album (O930)", docs/ALBUM_DE_ALMAS.md.
--
-- It extends the Bestiary, it is not a second collection: the pages are the Bestiary's own families (bestiary_config.lua
-- `categories`) cut by its own difficulty bands (`difficulties`), the slots are Bestiary entries, a soul drops only from a
-- monster the character has Discovered, and the dust also takes the duplicate cards of the Deck of Cards (cards_config.lua
-- `deck`, O570).
--
--   soul      a kill credited by the Bestiary (the killer, the most damage, party members in range) may give the monster's
--             soul: on average `perStage` souls in the kills of the entry's Mastered stage (its third threshold, which already
--             carries the pace goal and the few-spawns cut of the Bestiary), so one per (Mastered kills / perStage) kills,
--             never fewer than `minKills` kills a soul
--   page      one family x one difficulty band: the first `slots` monsters of that family and band that spawn on the map,
--             by level (a band with fewer than `minSlots` such monsters has no page). Bosses and "Other" have no pages.
--   filled    a page with a soul of every slot: +`perPage` % damage against every monster of the family, at most
--             `maxPerFamily` % a family (tools/soulalbum_model.py holds it with the Bestiary's own completion bonus under
--             `maxTotal`), and the titles
--   dust      Soul Dust (a counter, not an item): a duplicate soul gives `soulRecycle`, a duplicate card of the Deck of Cards
--             its row of `cardRecycle` (the last copy of a card is never taken, Legendary cards are never taken). A missing
--             soul of a page costs `soulPrice` dust of its band, only for a monster the character has Studied (`buyStage`)
return {
	-- OFF until the owner sees it in the client (the client module game_soulalbum ships with the next client release)
	enabled = false,
	opcode = 179, -- ChaosOpcodes.soulAlbum (chaos_constants.lua); the client is the Album tab of game_bestiary

	-- player storages 7103350 - 7103359 (server/README.md "Storage keys"): +0 Soul Dust, +1 pages filled (the titles and the
	-- achievements read it), +2 the highest title tier announced; +3..9 free
	storage = {base = 7103350, dust = 0, pages = 1, titleSeen = 2, last = 7103359},

	table = "chaos_soul_album", -- souls per character and monster (server/sql/chaos_soul_album.sql; also created at startup)

	-- ------------------------------------------------------------------ souls
	soul = {perStage = 1, minKills = 10, maxCopies = 99},

	-- ------------------------------------------------------------------ pages
	page = {slots = 8, minSlots = 3, skipCats = {bosses = true, other = true}},

	-- ------------------------------------------------------------------ the bonus of a filled page
	bonus = {perPage = 1, maxPerFamily = 2, maxTotal = 5},

	-- ------------------------------------------------------------------ Soul Dust
	-- prices by the band of the soul's page; a duplicate soul gives soulRecycle, so no soul is ever worth buying back
	dust = {
		soulRecycle = 1,
		buyStage = 2,
		soulPrice = {harmless = 4, easy = 4, medium = 5, hard = 5, challenging = 6, deadly = 6},
		-- duplicate cards by the rarity word of cards_config.lua deck.rarities (the copies above one)
		cardRecycle = {Common = 1, Rare = 2, Epic = 3, Mythic = 5, Legendary = 0},
		max = 999999
	},

	-- ------------------------------------------------------------------ titles (by pages filled)
	titles = {
		{pages = 1, key = "soulalbum:1", text = "Soulbinder"},
		{pages = 10, key = "soulalbum:10", text = "Soul Archivist"},
		{pages = 40, key = "soulalbum:40", text = "Keeper of Souls"}
	},

	-- the client asks a page at a time; the album list is short (one row a page)
	limits = {recycleBatch = 500},

	-- messages (English; pt-BR in i18n_strings.lua)
	messages = {
		soul = "Soul Album: the soul of %s joins your album.",
		dupe = "Soul Album: another soul of %s (%d held).",
		filled = "Soul Album: the page %s is complete. +%d%% damage against %s.",
		title = "Soul Album: you earned the title %s.",
		bought = "Soul Album: the soul of %s for %d Soul Dust.",
		recycled = "Soul Album: %d Soul Dust from duplicates.",
		disabled = "The Soul Album is closed.",
		noPage = "That monster has no album page.",
		notStudied = "Study this monster in the Bestiary first (stage Studied).",
		owned = "You already hold this soul.",
		noDust = "Not enough Soul Dust.",
		nothing = "There are no duplicates to recycle.",
		busy = "One moment."
	}
}
