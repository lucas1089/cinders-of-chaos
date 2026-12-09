-- Tree jewels (O949, phase 3 of the passive tree expansion O945, owner 2026-12-09 "Pode fazer esse sistema"): the jewel
-- sockets of the passive tree (nodes with j = true in passivetree_data.lua, 942 - 981) take a jewel item. Every number
-- lives here. Plain table, no engine calls (read by tests/tree_jewels_test.lua, tools/install_tree_jewels.py,
-- tools/tree_jewels_numbers.lua and tools/tree_jewels_model.py).
-- Rules: tree_jewels_core.lua; engine glue: tree_jewels.lua; client: the socket menu of the passive tree window
-- (game_passivetree treejewels.lua). server/README.md "Tree jewels (O949)", docs/PASSIVE_TREE_EXPANSION.md fase 3.
-- Lua 5.1 / LuaJIT and 5.3.
--
-- A socket is a plain node: one point allocates it, it gives nothing by itself. A jewel set into an allocated socket of
-- the active preset adds its stats to the tree's bonuses (passivetree.lua getBonuses), under the same caps as the
-- nodes. At most `maxActive` jewels count at once (the lowest socket ids first): more filled sockets keep their jewel
-- but give nothing. A refund or a reset of the socket leaves the jewel in it, inactive; taking it out gives the item
-- back. No roll, no rarity: a jewel's stats follow its item id, so a build code names it with one byte.
--
-- Items: server id = firstItem + (kind - 1) x #grades + (grade - 1), 60401 - 60412; copies of the stock look `look`
-- (a server id of the pair 113 gem icons of install step looticons2, used by nothing else) made by
-- tools/install_tree_jewels.py (install step `treejewels`). Never reorder `kinds` or `grades`: the ids and the build
-- codes follow them. A new kind goes at the end.
return {
	enabled = true,
	opcode = 187, -- ChaosOpcodes.treeJewels (chaos_constants.lua)

	-- player storages 7103390 - 7103399 (server/README.md "Storage keys"): +0 boss kills since the last jewel (the pity
	-- count), +1 jewels found, +2 jewels set, +3 .. +8 the sockets (seven a key, four bits each: the jewel index, 0 empty),
	-- +9 free
	storage = {base = 7103390, misses = 0, found = 1, set = 2, sockets = 3, socketKeys = 6, last = 7103399},
	perKey = 7, -- sockets packed in one storage value (7 x 4 bits = 28 bits, under the sign bit)

	firstItem = 60401,
	maxActive = 3,
	grades = {
		{name = "Chipped", minLevel = 100},
		{name = "Flawless", minLevel = 700}
	},

	-- stats per grade (the keys of passivetree_stats_config.lua); look per grade (stock server id)
	kinds = {
		{key = "blood", name = "Blood Jewel", stats = {{vitality = 2}, {vitality = 3}}, look = {51748, 51746}},
		{key = "wrath", name = "Wrath Jewel", stats = {{strength = 2}, {strength = 3}}, look = {51757, 51763}},
		{key = "sage", name = "Sage Jewel", stats = {{intelligence = 2}, {intelligence = 3}}, look = {51759, 51765}},
		{key = "swift", name = "Swift Jewel", stats = {{dexterity = 1, attackSpeed = 1}, {dexterity = 2, attackSpeed = 1}},
			look = {51758, 51764}},
		{key = "ward", name = "Ward Jewel", stats = {{absorbAllElements = 1}, {absorbPhysical = 1, absorbAllElements = 1}},
			look = {51762, 51768}},
		{key = "well", name = "Wellspring Jewel", stats = {{spirit = 2}, {spirit = 3, incrementHealth = 1}},
			look = {51755, 51766}}
	},

	-- the loot owner of a kill of a monster of level minLevel or more may find a jewel: chance per 10000 by loot tier
	-- (loot.lua), times the loot owner's item find; the grade by the monster level (the highest whose minLevel it
	-- reaches); the kind at random. A boss kill counts in the pity: after pity.n - 1 boss kills without a jewel the next
	-- one gives one (chase_pity_core.lua, sized by tools/tree_jewels_model.py: n within maxShift of 1 / p)
	drop = {
		minLevel = 100,
		chance = {normal = 1, magic = 3, rare = 6, legendary = 40, boss = 400},
		maxChance = 2500 -- a roll never above 25%, whatever the item find
	},
	pity = {key = "jewel", p = 0.04, ramp = 0.25, n = 70, maxShift = 0.10},

	-- messages (English; pt-BR in i18n_strings.lua)
	messages = {
		dropped = "You found a %s.",
		bag = "No room for the jewel: free a slot in your backpack.",
		disabled = "Tree jewels are not open yet.",
		noSocket = "That node is not a jewel socket.",
		notAllocated = "Allocate the socket in your active preset first.",
		filled = "That socket already holds a jewel: take it out first.",
		empty = "That socket is empty.",
		noJewel = "You have no %s.",
		set = "%s set in the socket.",
		taken = "%s taken out of the socket.",
		over = "Only %d jewels count at once: this one rests until a socket frees."
	}
}
