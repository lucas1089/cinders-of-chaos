-- Boss trophies (O932, owner 2026-12-08 "troféus de casa com fusão"): trophy items of the bosses the hideout already shows
-- as trophies (hideout_config.lua decorations with a `trophy` field), in three grades. Every number lives here. Plain table,
-- no engine calls (read by tests/trophies_test.lua, tools/install_trophies.py and tools/trophies_model.py).
-- Rules: trophies_core.lua; engine glue: trophies.lua; client: the Trophies tab of the Hideout window (game_trophies).
-- server/README.md "Boss trophies (O932)", docs/TROFEUS.md. Lua 5.1 / LuaJIT and 5.3.
--
-- What existed: the hideout's trophy decorations, unlocked by the character's own kills of the boss (achievement stats),
-- cosmetic only, their look text naming the boss and the kills. This adds no second trophy system: the same bosses, the
-- same stats, the same decoration. New:
--   drop      a boss kill that counts in the boss's stat may give a Bronze trophy item (the first kill always does).
--   fuse      three plain copies of one grade (item_fusion_core.lua ChaosItemFusion.take: never a copy with work on it)
--             and the gold of the grade make one of the next grade: Bronze -> Silver -> Gold. The base fusion window
--             (opcode 67, item_fusion_config.lua) keeps refusing them: they are not on its allowlist, they fuse here.
--   dedicate  a trophy item given to the hideout raises the grade its decoration shows ("A Gold trophy of ..."); the
--             grade is an achievement stat ("trophygrade_" .. stat, the highest kept), so a visitor reads it offline too.
-- Cosmetic only, as the hideout (hideout_config.lua: "no buffs, no stats, no drops" for the room). Nothing an NPC buys.
--
-- Items: server id = firstItem + (boss - 1) x #grades + (grade - 1), 60301 - 60342; copies of the stock look of the
-- decoration (`stockId`, a server id of the base item set) made by tools/install_trophies.py (install step `trophies`).
-- Never reorder `bosses`: the ids follow it. A new boss goes at the end.
return {
	-- OFF until the owner sees it in the client
	enabled = false,
	opcode = 182, -- ChaosOpcodes.trophies (chaos_constants.lua)

	-- player storages 7103370 - 7103379 (server/README.md "Storage keys"): +0 trophies won, +1 fusions made,
	-- +2 trophies dedicated; +3..9 free
	storage = {base = 7103370, won = 0, fused = 1, dedicated = 2, last = 7103379},

	firstItem = 60301,
	gradeStat = "trophygrade_", -- achievement stat of the dedicated grade: gradeStat .. the boss's stat
	grades = {"Bronze", "Silver", "Gold"},

	-- a kill that counts in the boss's stat: the first one always drops, later ones at `chance`
	drop = {first = true, chance = 0.25},

	-- three of one grade and the gold of the grade make one of the next (index: the grade fused from)
	fuse = {copies = 3, gold = {50000, 250000}},
	sink = "trophies", -- metrics_config.lua goldSinks

	-- key: the hideout decoration (hideout_config.lua); stat and boss as there; stockId: the look the items copy
	bosses = {
		{key = "trophy_ulthar", stat = "raid_ulthar", boss = "Gravewarden Ulthar", stockId = 1450},
		{key = "trophy_morwen", stat = "raid_morwen", boss = "Morwen the Ash-Sister", stockId = 3739},
		{key = "trophy_colossus", stat = "raid_colossus", boss = "the Marrow Colossus", stockId = 11253},
		{key = "trophy_hexmaw", stat = "raid_hexmaw", boss = "Vhoss the Hexmaw", stockId = 3802},
		{key = "trophy_sovereign", stat = "raid_sovereign", boss = "Varkhul the Ashen Sovereign", stockId = 1445},
		{key = "trophy_bloodmoon", stat = "ascended_bloodmoon", boss = "Ascended Sangrith", stockId = 8633},
		{key = "trophy_hollow", stat = "ascended_hollow", boss = "Ascended Morvane", stockId = 11826},
		{key = "trophy_storm", stat = "ascended_storm", boss = "Ascended Thalcyra", stockId = 9784},
		{key = "trophy_cinderheart", stat = "cinder_kills", boss = "Ysgrath the Cinderheart", stockId = 1484},
		{key = "trophy_kaelgor", stat = "wb_kaelgor", boss = "Kaelgor the Infernal Warlord", stockId = 1882},
		{key = "trophy_skaldra", stat = "wb_skaldra", boss = "Skaldra the Rime Queen", stockId = 1894},
		{key = "trophy_rotmother", stat = "wb_rotmother", boss = "The Rotmother", stockId = 1888},
		{key = "trophy_nyxareth", stat = "wb_nyxareth", boss = "Nyxareth the Void Archon", stockId = 1896},
		{key = "trophy_vharok", stat = "wb_vharok", boss = "Vharok the Blood Colossus", stockId = 1898}
	},

	-- messages (English; pt-BR in i18n_strings.lua)
	messages = {
		disabled = "Trophies are closed.",
		dropped = "You won a trophy: %s.",
		noCopies = "You need %d plain copies of %s.",
		gold = "Not enough gold (%d needed).",
		top = "%s is already Gold.",
		fused = "You fused three trophies into %s (%d gold).",
		noItem = "You carry no %s.",
		noHideout = "Unlock this trophy in your hideout first.",
		lower = "Your hideout already shows a %s trophy of %s.",
		dedicated = "Your hideout's trophy of %s is now %s.",
		bag = "No room in your backpack for the trophy.",
		busy = "One moment."
	}
}
