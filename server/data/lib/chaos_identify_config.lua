-- Unidentified items (O1176; data/lib/chaos_identify.lua, data/scripts/chaos/identify.lua; server/README.md "Unidentified
-- items (O1176)"). Owner 2026-12-26: "vamos fazer os itens acima de raros virem não identificados. eles podem ser identificados
-- usando um scroll of identify comprados nos npcs ou com um infinite scroll comprado na store".
-- tools/install_identify.py reads `items` (one item a line). Plain data. Lua 5.1 / LuaJIT and Lua 5.3.
return {
	enabled = true,
	-- the first rank that drops unidentified (ChaosRarity.rank: 4 Rare, 5 Legendary, 6 Divine, 7 Unique)
	minRank = 5,
	-- scroll: used up, sold by Veyra (apothecary_config.lua has the price). infinite: the store's, never used up, bound.
	-- sourceId: the stock item whose node (look, flags) the new item copies
	items = {
		scroll = {id = 60421, sourceId = 12466, weight = 50, article = "a", name = "scroll of identify", plural = "scrolls of identify", description = "Use it to identify the items in your backpack, the best first: one scroll an item. With it on one item, it identifies that item."},
		infinite = {id = 60422, sourceId = 50722, weight = 50, article = "an", name = "infinite scroll of identify", plural = "infinite scrolls of identify", description = "Store item: never used up, cannot be traded, sold or dropped. Use it to identify every item in your backpack at once."}
	},
	-- the first unidentified drop of a character comes with this many scrolls and one line of help
	firstScrolls = 3,
	-- player storage (store services range 7100100 - 7100159): infinite = 1 the character bought the infinite scroll,
	-- first = 1 the first drop was explained
	storage = {infinite = 7100153, first = 7100154},
	attr = {owner = "chaos_identify_owner", storebound = "chaos_storebound", lock = "chaos_locked"},
	bindLock = 2 -- bound like the Everfull Ration (store_food_config.lua bindLock)
}
