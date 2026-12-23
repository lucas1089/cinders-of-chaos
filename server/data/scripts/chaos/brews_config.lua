-- brews_config.lua: the 30 flasks of client pair 113 (O1104, server/README.md "Brews"; rules brews_core.lua, glue brews.lua).
-- Plain table, loaded with dofile. Lua 5.1 / LuaJIT and Lua 5.3. Edit here, then /reload scripts.
--
-- Nine kinds of brew in three grades and one empty flask per grade. One brew works at a time, for `minutes`. Drinking leaves the empty
-- flask; an empty flask used again is filled with a random brew of its grade for `refill` gold (a gold sink: about two minutes of
-- hunting gold at the grade's level, hunt_gold_config.lua). No NPC buys a flask, so there is no gold loop.
-- The bonuses are small on purpose: no balance model counts them (at most +3 magic levels or +5 skill at level 800 and up).
return {
	enabled = true,
	pair = 113, -- the client pair that draws the flasks (chaos_loot_icons2_ids.lua)
	minutes = 10,
	subId = 71110, -- condition sub id, also in data/lib/chaos_buffs.lua (buff bar row `brew`)
	-- by grade: the level to drink it, the gold to fill it again, the empty flask
	grades = {
		{level = 20, refill = 1500, empty = 51920},
		{level = 200, refill = 13000, empty = 51921},
		{level = 800, refill = 44000, empty = 51922}
	},
	-- per kind: the ids by grade, the bonus by grade and the engine parameters it goes to; text: %d is the bonus
	kinds = {
		{key = "heart", ids = {51895, 51894, 51893}, bonus = {3, 4, 5}, percent = true, text = "+%d%% maximum health",
			params = {"CONDITION_PARAM_STAT_MAXHITPOINTSPERCENT"}},
		{key = "azure", ids = {51896, 51898, 51897}, bonus = {3, 4, 5}, percent = true, text = "+%d%% maximum mana",
			params = {"CONDITION_PARAM_STAT_MAXMANAPOINTSPERCENT"}},
		{key = "swamp", ids = {51900, 51901, 51899}, bonus = {2, 4, 6}, text = "+%d shielding",
			params = {"CONDITION_PARAM_SKILL_SHIELD"}},
		{key = "night", ids = {51902, 51903, 51904}, bonus = {1, 2, 3}, text = "+%d magic level",
			params = {"CONDITION_PARAM_STAT_MAGICPOINTS"}},
		{key = "tide", ids = {51907, 51905, 51906}, bonus = {4, 12, 30}, text = "+%d mana every 3 seconds", regen = "mana"},
		{key = "smoke", ids = {51908, 51909, 51910}, bonus = {10, 20, 30}, text = "+%d speed", haste = true},
		{key = "sun", ids = {51912, 51913, 51911}, bonus = {2, 3, 5}, text = "+%d sword, axe, club and fist fighting",
			params = {"CONDITION_PARAM_SKILL_SWORD", "CONDITION_PARAM_SKILL_AXE", "CONDITION_PARAM_SKILL_CLUB",
				"CONDITION_PARAM_SKILL_FIST"}},
		{key = "earth", ids = {51914, 51915, 51916}, bonus = {2, 3, 5}, text = "+%d distance fighting",
			params = {"CONDITION_PARAM_SKILL_DISTANCE"}},
		{key = "leaf", ids = {51918, 51917, 51919}, bonus = {6, 20, 50}, text = "+%d health every 3 seconds", regen = "health"}
	},
	regenMs = 3000,
	-- drops: every hunt monster (bounty_pool.lua) of a grade's level or more carries `perMonster` brews of the highest such grade,
	-- each at `chance` per 100000, so about two brews an hour of hunting
	drop = {perMonster = 3, chance = 75}
}
