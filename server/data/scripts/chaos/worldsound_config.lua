-- World sounds (O888; worldsound.lua, worldsound_core.lua; client game_chaossound; server/README.md "World sounds (O888)"):
-- the words that sort items into sound kinds. Plain table, loaded with
--     ChaosWorldSoundConfig = dofile("data/scripts/chaos/worldsound_config.lua")
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
return {
	enabled = true,

	-- the item ids looked at, once, at the first login after a start (server ids; our items end below 50000)
	minId = 100,
	maxId = 52000,

	-- the login message goes this long after the login (the client module may not listen before)
	sendDelayMs = 1500,

	-- O891: also send the monster sound families (monstersound_families.lua) at login and on hello
	monsterSounds = true,

	-- a door name with one of these words is wood whatever else it says ("gate of expertise" is a wooden door)
	woodFirst = {"expertise", "quest", "wooden", "wood"},
	-- door materials by name, tried in this order (a door no word names is wood)
	doorOrder = {"curtain", "iron", "stone", "fence"},
	doorWords = {
		curtain = {"curtain", "fur", "bead", "drape"},
		iron = {"bar", "grate", "grating", "iron", "metal", "steel", "jail", "prison", "portcullis"},
		stone = {"stone", "marble", "rock", "granite", "slab", "sandstone"},
		fence = {"fence", "gate", "picket"},
	},

	leverWords = {"lever"},

	-- containers by name; a name with a word of notContainer is never one
	notContainer = {"bag", "backpack", "pouch", "quiver", "purse", "basket"},
	containerWords = {
		chest = {"chest", "trunk", "treasure"},
		crate = {"crate", "box"},
		drawer = {"drawer", "dresser", "wardrobe", "cupboard", "cabinet"},
		coffin = {"coffin", "sarcophagus", "casket"},
	},
}
