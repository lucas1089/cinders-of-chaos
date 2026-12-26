-- map_mechs_config.lua: the mechanisms of the maps sent from the Forge (O1147, server/README.md "Mechanisms of a sent map (O1147)"; rules
-- map_mechs_core.lua, glue map_mechs.lua). What a mechanism is and where it stands comes with the installed world: data/lib/chaos_map_mechs.lua.
-- The limits of what the Forge may send are in tools/map_mechs.py. Plain table, loaded with dofile. Lua 5.1 / LuaJIT and Lua 5.3.
return {
	enabled = true,
	aid = {use = 47140, step = 47141}, -- 47142, 47143: dungeon_mechs_config.lua; 47144 .. 47149 free
	-- one player storage per chest: base + slot of the map (0-63) x perMap + place of the chest (0-11); the value is the chest's own mark
	storage = {base = 7103500, perMap = 12, maps = 64},
	lever = {left = 1945, right = 1946}, -- the look flips when the lever is one of these two; any other thing works with no flip
	startDelayMs = 3000,
	effects = {go = 11, refuse = 3, chest = 13, open = 3, ambush = 11},
	trap = {
		-- element of the trap -> {damage type of Creature:addHealth, magic effect}
		elements = {
			physical = {"physical", 1}, fire = {"fire", 16}, energy = {"energy", 12}, earth = {"earth", 9},
			ice = {"ice", 42}, holy = {"holy", 40}, death = {"death", 18}
		},
		most = 0.4 -- of the health the character has left: a trap never kills, a weakness to its element counted
	},
	ambush = {life = 600}, -- seconds a called monster stays when nobody kills it
	messages = {
		moved = "Something moved not far away.",
		wait = "The mechanism gives. Something still holds the way.",
		wrong = "The mechanism slips back. The order was wrong.",
		already = "The way is open already.",
		locked = "It is locked.",
		needItem = "It is locked. You need %dx %s.",
		needChest = "It is locked. What opens it is hidden in this place.",
		needLevel = "It is locked. It opens at level %d.",
		usedItem = "You used %dx %s.",
		blocked = "Something stands behind the door.",
		empty = "The chest is empty.",
		chestLevel = "The chest opens at level %d.",
		chest = "You found: %s.",
		gold = "%d gold",
		inbox = "What did not fit is in your inbox.",
		trap = "You stepped on a trap.",
		ambush = "It is an ambush.",
		fight = "You cannot do that during a fight."
	}
}
