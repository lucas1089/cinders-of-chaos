-- questguide_config.lua: numbers of the quest guide wisp (O890; questguide.lua, questguide_core.lua; client game_questguide;
-- server/README.md "Quest guide wisp (O890)").
return {
	enabled = true,
	-- how often the target of every client that asked is looked at again (a message goes out only when it changed)
	checkMs = 2000,
	-- the hello / set of a client at most this often (ChaosRateLimit)
	setMs = 1000,
	-- the sources in the order they are asked; the first with a place wins:
	--   mainquest  the open step of the main quest (O551): its `where` (a place, an NPC, the hunting mark of its monsters)
	--   quests     the first quest goal of the map markers (O410: tales, the spell quest)
	--   campaign   the open step of the campaign act quest (phase 2): the quest giver, the act entry on the foot path (O974)
	--              while the character stands in the act before, the zone of a kill / reach step, the act boss
	--   caravan    the next place on the road of a caravan cargo (O1353), before everything: the character chose it
	order = {"caravan", "campaign", "mainquest", "quests"},
	-- the longest name sent with a target (letters, longer is cut)
	nameMax = 60,
	-- the staff group from which the guide never sends (the staff walk no quest)
	staffGroup = 4,
}
