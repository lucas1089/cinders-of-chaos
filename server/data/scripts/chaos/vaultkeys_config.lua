-- vaultkeys_config.lua: the 14 keys of client pairs 108 and 113 (O1104, server/README.md "Vault keys"; rules vaultkeys_core.lua, glue
-- vaultkeys.lua and cursedchest.lua). Plain table, loaded with dofile. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- A key is used beside an unsealed Cursed Chest, the fight already won: it opens the player's own share and adds the key's bonus to it.
-- One key a share. A lost fight costs no key. No NPC buys a key.
--   gold    minutes of hunting gold on top (cursedchest_config.lua loot.goldMinutes is 3)
--   piece   one more piece of gear of this element (the item packs, near the chest's level); "any" is every element
--   tier    the least tier of that piece (cursedchest_config.lua loot.itemTiers)
--   orbs    more crafting orbs; upheaval more Orbs of Upheaval; unique x on the chance of a unique item
-- level: the least level of the monsters that carry it.
return {
	enabled = true,
	pair = 113,
	radius = 3, -- tiles from the chest
	-- every hunt monster (bounty_pool.lua) carries one key, `chance` per 100000: about one key an hour of hunting, against 4 to 5 chests
	drop = {chance = 100},
	keys = {
		{id = 51923, level = 8, gold = 2, text = "the gold of 2 more minutes of hunting"},
		{id = 51925, level = 60, gold = 3, text = "the gold of 3 more minutes of hunting"},
		{id = 51928, level = 200, gold = 4, text = "the gold of 4 more minutes of hunting"},
		{id = 51929, level = 600, gold = 6, text = "the gold of 6 more minutes of hunting"},
		{id = 51924, level = 40, piece = "fire", text = "a piece of fire gear"},
		{id = 51927, level = 40, piece = "ice", text = "a piece of ice gear"},
		{id = 51930, level = 40, piece = "energy", text = "a piece of energy gear"},
		{id = 51931, level = 40, piece = "earth", text = "a piece of earth gear"},
		{id = 51932, level = 40, piece = "holy", text = "a piece of holy gear"},
		{id = 51589, level = 40, piece = "death", text = "a piece of death gear"},
		{id = 50706, level = 30, orbs = 2, text = "two more crafting orbs"},
		{id = 51621, level = 150, upheaval = 1, text = "one more Orb of Upheaval"},
		{id = 50707, level = 200, unique = 2, text = "twice the chance of a unique item"},
		{id = 51926, level = 400, piece = "any", tier = "legendary", text = "a piece of gear of the best kind"}
	}
}
