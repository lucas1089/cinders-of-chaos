-- Store pouches: tunables (pouches.lua re-reads this file on /reload scripts; server/tools/install_pouches.py reads the
-- `kinds` block for items.otb / items.xml). The engine also loads this file as a script because it lives under
-- data/scripts; it only returns a table.
--
-- Five physical containers sold in the store (Convenience): each one collects its own kind of loot from the corpses
-- the character owns, while the character carries it. Rules: pouches_core.lua; engine glue: pouches.lua; README
-- "Store pouches".
ChaosPouchesConfig = {
	-- EventCallback.onDropLoot index: after the auto seller (2), the rift key drop (2) and the loot filter snapshot
	-- (2.5), before the base autoloot (3) and the Rarity Autoloot pickup (3.5)
	dropIndex = 2.7,

	-- player storages (chaos_constants.lua, store services range 7100100 - 7100159)
	storage = {
		lootRules = 7100107, -- the Loot Pouch rules, packed (pouches_core.lua P.packRules); unset = defaults
		legacyGrant = 7100108, -- 1 = the free Loot Pouch for a former Bottomless Loot Pouch owner was given
		regrant = 7100109 -- bits (1 loot, 2 orbs, 4 keys, 8 gems, 16 runes): a pouch lost with a dropped backpack, given back at login
	},
	legacyUnlock = 7100100, -- the retired Bottomless Loot Pouch unlock (Chaos.storage.shopLootPouch), read only

	-- custom attributes on every pouch
	attr = {
		owner = "chaos_pouch_owner", -- guid of the character it belongs to (only the owner's pouch collects)
		kind = "chaos_pouch", -- "loot" | "orbs" | "keys" | "gems" | "runes"
		storebound = "chaos_storebound", -- 1: a store item (trade, mail, ground, player market refuse it)
		lock = "chaos_locked" -- not 0: the item lock (engine patch 0009): NPCs do not buy it, trash refuses it, stock market too
	},
	-- the value of chaos_locked on a pouch. Every lock check of the server and the engine treats any value but 0 as
	-- locked, but the client draws only a player's own lock (1, the crafting bench's Lock button) grey (game_shaderfx
	-- shaderfxlogic.lua isLocked). 2 = bound like the Everfull potions: locked, drawn in its colours. Owner report
	-- 2026-10-22: with 1 the pouches showed grey in the backpack and the purse. Older pouches get it at login (PO.rebind).
	bindLock = 2,

	-- the items: new items.otb nodes (install_pouches.py), copies of the stock bag `sourceId` (group, flags) with their
	-- own look `clientId`: our pouch art in its theme palette (client/tools/sprites/gen_store_items_art.py, appended to
	-- pair 34 by import_art_things.py with art_import/store_items.csv; client MANIFEST.md "Store item looks").
	-- `oldClientId`: the earlier look (gen_pouch_art.py, art_import/pouches.csv, 33651-33653), replaced in place by
	-- install_pouches.py. install_pouches.py --stock-looks keeps the stock bag looks.
	-- capacity = containerSize in items.xml (slots, at most 255, or up to 1000 with engine src-patch 0081 paging); weight in 1/100 oz (the contents weigh as usual, except
	-- in a `weightless` one: engine src-patch 0038)
	kinds = {
		-- the Loot Bag (owner, 2026-10-13: "uma bag sem fundo que pode carregar todo o loot que o jogador recebe
		-- automaticamente"): every rule on by default (lootDefaults), 500 slots (owner 2026-10-29; over 250 the
		-- window is paged, engine src-patch 0081), takes no item a player moves in (pouches_core.lua P.lootBagRefusal) and weightless (Game.setWeightlessContainer, pouches.lua at startup), so its contents never
		-- count against the character's capacity. The Auto Seller sells what is in it (autosell.lua, every 30 s).
		loot = {id = 32081, sourceId = 11242, clientId = 38608, oldClientId = 33653,
			capacity = 500, weight = 100, title = "Loot Bag", article = "a",
			name = "loot bag", plural = "loot bags", weightless = true,
			-- O749 (owner 2026-11-24, "Híbrido"): only the basics; Legendary and up, sets, uniques and cards always fly
			-- (loot_explosion_config.lua alwaysExplode)
			-- O756: inside an instance nothing explodes, so the Loot Bag takes them there as before O749
			collects = "the basics of your kills' loot, as its rules pick (Loot Filter > Loot Bag)",
			description = "Store item: cannot be traded, sold or dropped. A bottomless bag: the basics of your kills' loot go " ..
				"into it while you carry it, its contents weigh nothing, and the Auto Seller sells what is in it. Legendary and " ..
				"better, set pieces and uniques fly to the ground until you save rules that take them; cards always fly. " ..
				"In an instance it takes them all."},
		orbs = {id = 32082, sourceId = 9775, clientId = 38609, oldClientId = 33651,
			capacity = 100, weight = 100, title = "Orbs Pouch", article = "an",
			name = "orbs pouch", plural = "orbs pouches",
			collects = "orbs, whetstones, rune shards and gems",
			description = "Store item: cannot be traded, sold or dropped. Collects orbs, whetstones, rune shards and " ..
				"gems from your kills while you carry it (no gems while you carry a Gem Pouch)."},
		keys = {id = 32083, sourceId = 7343, clientId = 38610, oldClientId = 33652,
			capacity = 100, weight = 100, title = "Rift Key Pouch", article = "a",
			name = "rift key pouch", plural = "rift key pouches",
			collects = "Rift Keys, Omen Keys and omen fragments",
			description = "Store item: cannot be traded, sold or dropped. Collects Rift Keys, Omen Keys and omen " ..
				"fragments from your kills while you carry it."},
		-- the Gem Pouch (tester feedback 2026-10-28: "uma bag so pra gema, que nao misturasse com orb"): only gems. While the
		-- character carries it the Orbs Pouch takes no gems (pouches_core.lua plan); without it the Orbs Pouch does.
		-- clientId 0 = the stock bag's own look (the jewelled backpack): no new sprite, install_pouches.py keeps the node's
		-- client id as the stock bag has it.
		gems = {id = 32095, sourceId = 5801, clientId = 0,
			capacity = 100, weight = 100, title = "Gem Pouch", article = "a",
			name = "gem pouch", plural = "gem pouches",
			collects = "gems",
			description = "Store item: cannot be traded, sold or dropped. Collects only gems from your kills while you " ..
				"carry it; the Orbs Pouch then leaves gems to it."},
		-- the Rune Bag (owner 2026-11-11: "Make a rune bag too, please. To be sold in the store."): every rune a player
		-- calls a rune, the 100 support runes (32101..32200, ChaosSupports.isRune) and the 36 magic runes of `runeIds`
		-- below; not the rune shard (Orbs Pouch), not the unscribed rune (a crafting material). 200 slots: 136 kinds and a
		-- second stack of the common ones. A copy of the stock blue backpack (2002, look 2869), no new sprite (clientId 0).
		-- A player may move runes in and out by hand (pouches_core.lua P.runeBagRefusal refuses anything else). A magic rune
		-- is used by hotkey, action bar and helper from a bag in the backpack or in the purse (O509, owner 2026-11-11: "The
		-- rune bag stays in the purse."; engine src-patch 0092, README "Using a rune from the bag"). The bag's id goes to the
		-- engine from pouches.lua (Game.setRuneBagContainer), no id in C++.
		runes = {id = 32096, sourceId = 2002, clientId = 0,
			capacity = 200, weight = 100, title = "Rune Bag", article = "a",
			name = "rune bag", plural = "rune bags",
			collects = "support runes and magic runes",
			description = "Store item: cannot be traded, sold or dropped. Collects support runes and magic runes from " ..
				"your kills while you carry it. Its magic runes work by hotkey, action bar and helper from the purse or the backpack."}
	},
	-- the specialist pouches, in priority order: an item of their kind (gems / orbs, rune shards, gems / Rift Keys, omen
	-- items / runes) always goes to the first CARRIED one that wants it (a gem to the Gem Pouch before the Orbs Pouch), first, before the Loot Pouch, whatever the Loot Pouch rules say. Full: the Loot Pouch takes it
	-- only with its "overflow" rule (default on), else the backpack, else it stays in the corpse (pouches_core.lua plan).
	-- "runes" is last: no item is wanted by it and another specialist (a rune is no orb, gem or key), so its place
	-- changes no routing; it keeps the order of the older kinds as it was.
	priority = {"gems", "orbs", "keys", "runes"},
	order = {"gems", "orbs", "keys", "runes", "loot"}, -- the order of the per-kill chat line

	-- Orbs Pouch: these ids, plus every currency entry of loot_config.lua and the loot filter's orbIds
	orbIds = {29851, 29852, 29853, 29854, 29855, 29856, 29857, 29858, 29859, -- the currency orbs
		24688, 24691, 24692, 24697, -- Erasure, Gilding, Sockets, Unmaking
		32251, 32252, 32253, 32254, 32255, 32256, 32258, 32259, 32260, -- orbs v2, the Whetstone, Ember, Crown and Void
		32051}, -- the rune shard (salvage)
	orbGems = true, -- gems (data/lib/chaos_gems.lua, 32001..32035) go to the Orbs Pouch too, unless a Gem Pouch is carried

	-- Rune Bag: the 36 magic rune items of the stock spells.xml (`<rune ... id=...>`; the same ids as
	-- data/lib/chaos_rune_supply.lua `runes`, tests/pouches_test.lua holds the two lists equal) plus every support rune
	-- (ChaosSupports.isRune, data/lib/chaos_supports.lua). Not the rune shard 32051 and not the unscribed rune 2260.
	runeIds = {2261, 2262, 2265, 2266, 2268, 2269, 2271, 2273, 2274, 2277, 2278, 2279, 2285, 2286, 2287, 2288, 2289, 2290,
		2291, 2292, 2293, 2295, 2301, 2302, 2303, 2304, 2305, 2308, 2310, 2311, 2313, 2315, 2316, 19392, 23722, 23723},

	-- Rift Key Pouch: the Rift Key (item + action id, rift_config.lua key) and the omen items (rift_config.lua omen)
	riftKey = {itemId = 10155, actionId = 47401},
	omenIds = {32071, 32072},

	-- Loot Bag rule defaults (a character that never opened the settings): everything ("todo o loot", 2026-10-13);
	-- minRarity 1 = gear of any rarity. overflow: take what a full Orbs / Rift Key Pouch passes on
	lootDefaults = {list = true, gold = true, uniques = true, gear = true, minRarity = 1, supplies = true, gems = true,
		other = true, overflow = true},
	coinIds = {2148, 2152, 2160, 28872, 28873},

	-- where a pouch (or a container holding one) may be moved: the character's own inventory, or these containers
	-- (depot lockers, depot chest, depot boxes, inbox, store inbox) anywhere up its parents
	depotIds = {2589, 2590, 2591, 2592, 2594, 14404, 26052, 25453, 25454, 25455, 25456, 25457, 25458, 25459, 25460,
		25461, 25462, 25463, 25464, 25465, 25466, 25467, 25468, 25469},

	-- Loot Bag order (owner 2026-10-17): rarest first, uniques above all. Sorted when loot enters the bag and when it is
	-- opened (no timer). maxMoves: item moves per sort at most (each is a container update for the client)
	sort = {enabled = true, maxMoves = 120},

	-- the purse = the engine's store inbox: the Loot Bag may not leave it (pouches.lua onMoveItem)
	purseIds = {26052},

	scanLimit = 60, -- containers looked through to find the carried pouches (inventory, breadth first)
	fullNoticeSeconds = 60, -- "your X Pouch is full" at most this often per pouch

	-- the per-kill loot line ("Looted: 10 gold coins, 2 dragon scales, [Rare] wyrmscale helmet."): at most `maxEntries`
	-- items, then "and N more"; rarity gear from `flagRarity` (3 = Rare) and uniques are wrapped in {} (the client's
	-- loot highlight, as the Chaos bonus loot line does)
	lootLine = {maxEntries = 5, flagRarity = 3}
}
return ChaosPouchesConfig
