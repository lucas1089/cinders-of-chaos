-- chestshow_config.lua: the numbers of the chest presence (O1032; chestshow.lua, chestshow_core.lua; client game_chestshow;
-- server/README.md "Chest presence (O1032)"). Plain table: ChaosChestShowConfig = dofile("data/scripts/chaos/chestshow_config.lua").
return {
	enabled = true,
	thinkMs = 1000,        -- one pass over the online players a second
	view = {x = 9, y = 7}, -- the tiles each way from the player that are looked at (the client's view plus a tile)
	chunk = 8,             -- the map's static chests are read once per 8 x 8 block of a floor and kept (they do not move)
	maxChests = 16,        -- at most this many chests in one message, the nearest first
	openRadius = 2,        -- a quest chest that turns opened while the player stands this close plays the opening for them
	maxRows = 12,          -- items named in the reveal of an opening
	-- quest chests on the map: the reward chest look and the looks it replaced (patch_reward_chests.py), with the action ids
	-- of the base quest system (system.lua: the unique id is the storage key) or of the planned areas (one per area, the
	-- generated chests script names the storage of each chest: ChaosAreaChests)
	quest = {
		itemIds = {32311, 32310, 21584},
		systemAids = {2000, 2016, 2215, 10544, 12374, 12513, 26300, 27300, 28300},
		areaAids = {47960, 47999},
	},
	-- the sell value (gold) from which an item of a reveal counts as that rarity; gear with a rolled rarity and uniques
	-- keep their own (chestshow_core.lua K.rarity)
	rarity = {
		{value = 100000, key = "legendary"},
		{value = 20000, key = "rare"},
		{value = 5000, key = "magic"},
		{value = 500, key = "uncommon"},
	},
	-- the item rarity id of the loot (1 Common .. 5 Legendary, 10 Divine) -> the kit's rarity token
	rarityIds = {[1] = "common", [2] = "uncommon", [3] = "magic", [4] = "rare", [5] = "legendary", [10] = "divine"},
}
