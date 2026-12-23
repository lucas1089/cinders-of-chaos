-- Loot handed out in the Forge (O1084, tools/forge "Saque em massa"): which monster drops which item of ours. Plain data, no engine
-- calls. Written whole by the Forge, one line a monster, lowest level first. The rules and the gold: forge_loot_core.lua; the startup:
-- forge_loot.lua (MonsterType:addLoot, no monster file changes). server/README.md "Forge loot (O1084)".
--
--   monster  as in its monster file or the base data
--   level    its hunting level; bounty_pool.lua goes first when the monster is there
--   boss     true: counted per kill, not per hour
--   items    {{id, chance per 100000, most a drop, "gear" for a weapon or armour}, ...}; the price is in data/items/item_price_rules.csv
--   maxShare the most all of a monster's rows may add to the hunting gold of its level (hunt_gold_config.lua), in percent
return {
	enabled = true,
	maxShare = 5,
	maxItems = 6, -- rows a monster
	minChance = 20,
	rows = {
	}
}
