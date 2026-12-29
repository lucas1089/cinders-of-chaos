-- Loot filter, loot channel and loot rays: tunables (lootfilter.lua re-reads this file on /reload scripts).
-- The engine also loads this file as a script because it lives under data/scripts; it only returns a table.
ChaosLootFilterConfig = {
	-- EventCallback.onDropLoot indexes (lower runs first). Existing: 0 stock loot + "Loot of" text, 1 Chaos loot layer,
	-- 2.6 gold to the bank (autoloot.lua), 2.7 store pouches (pouches.lua), 3 base autoloot list. Ours go between them; O869 (the lean
	-- loot chain, server/README.md "Lean loot chain (O869)"): the filter decides every item once, at the snapshot.
	snapshotIndex = 2.5, -- snapshot of the corpse, one action per item (lootfilter_core.lua F.decide): "sell" sold now, "hide" /
	                     -- "show" / "explode" held back from the auto steps until finishIndex
	pickupIndex = 3.5,   -- autoloot: every "loot" item the pouches and the list did not take goes into the backpack (no room: it stays)
	finishIndex = 4.5,   -- put the held items back, send the loot row, the rare-drop lines, start the rays

	-- O1309 (owner 2026-12-29): once a character, at the first corpse of its own that keeps something it can take, chat and toast say
	-- where the loot is and where to choose what is picked up. After the explosion (98), so what is left then stays
	hint = {
		enabled = true,
		index = 99,
		storage = 7100508, -- 1 = said, 2 = the character had saved its loot filter before: never
		bossRange = {x = 9, y = 7} -- a boss this near on the same floor: not now, at the next corpse
	},

	-- rule counters and sounds (player storages inside the loot filter's reserved 7100500 - 7100509)
	soundStorage = 7100501,    -- sound per rule, volume, mute, hunt tracker flag (lootfilter_core.lua F.packSound)
	totalStorageBase = 7100502, -- + rule index - 1 (F.RULES order: unique, power, rarity, tier, orb): drops counted in total
	routeStorage = 7100507,     -- O869: the action of every item row (lootfilter_core.lua F.packRoutes); unset = F.ROUTE_DEFAULTS

	-- loot channel
	historySize = 50,         -- kills remembered per character (older ones are dropped and greyed on the client)
	reach = {x = 7, y = 5},    -- click-to-loot: same floor and within this many squares of the corpse (the visible screen)
	sweepMs = 1000,            -- one timer for rays and decay checks while anything is tracked
	decayCheckEvery = 5,       -- check each tracked corpse for decay every N sweeps (a 1/N share of them per sweep)
	corpseAttribute = "lf_kill", -- custom attribute set on the corpse (kill id), so the corpse can be found again

	-- loot beams: the client draws a light pillar over a corpse while an item it may glow for is still inside
	-- (client game_lootbeams; the colour, the player's loot filter, height and intensity are the client's).
	-- Sent as "beam" on this opcode to the players allowed to loot the corpse (the owner and the party at the kill).
	beams = true,
	-- O677 (owner 2026-11-19): only Legendary, Divine, set pieces and uniques beam; Common .. Rare and orbs never do
	-- (lootfilter_core.lua F.beamCandidate: F.BEAM_MIN_RARITY 5 is the floor of beamMinRarity)
	beamMinRarity = 5,       -- items from this base rarity may beam (the client's loot filter then decides)
	beamUniques = true,

	-- loot rays (the old beam: a map effect resent every second, drawn over the creatures and the next tiles).
	-- Off since the loot beams: rayEffects = true sends them again (for a client without game_lootbeams).
	rayEffects = false,
	rayUniques = true,       -- uniques (ChaosUniqueItems, custom attribute chaos_unique) get the gold/orange ray
	rayMinRarity = 5,        -- stored rarity id from which items get a ray (5 = Legendary, 10 = Divine)
	rayIntervalMs = 1000,    -- the beam effect is 900 ms long; resent this often while the item is in the corpse
	rayDurationS = 60,       -- stop after this long even if the item is still there
	rayVisibleTo = "looters", -- "looters": the corpse owner and party members (the players allowed to loot it); "all": everyone
	rayUniqueEffect = "loot_ray_unique",
	rayBands = { -- rarity id -> effect name (server/data/lib/chaos_fx.lua); the highest band <= rarity wins
		{from = 5, effect = "loot_ray_legendary"}, -- Legendary: gold
		{from = 10, effect = "loot_ray_divine"}    -- Divine: white-blue (loot_ray_mythic and loot_ray_cosmic stay in chaos_fx.lua, unused)
	},

	-- item categories (equipment = rarity gear or anything worn/wielded; see lootfilter.lua itemInfo)
	coinIds = {2148, 2152, 2160, 28872, 28873},
	orbIds = {29856, 29857},   -- plus every currency entry of ChaosLootConfig and any item named "... Orb" / "Orb of ..."
	supplyWords = {"potion", "rune", "flask", "spear", "star", "food", "meat", "ham", "fish", "bread", "cheese", "mushroom"}
}
return ChaosLootFilterConfig
