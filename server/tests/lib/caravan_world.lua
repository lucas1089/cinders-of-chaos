-- A small campaign for the caravan tests (O1353): four acts on foot one after the other, three cities. -> the index, the data
dofile("data/scripts/chaos/campaign_core.lua")
local function zone(id, act, x, lo, hi, boss)
	return {id = id, name = id, act = act, start = {x, 1000, 7}, level = {lo, hi}, boss = boss and {name = boss, at = {x, 1000, 7}} or nil,
		copies = {{copy = 0, box = {x - 20, 980, x + 20, 1020}, start = {x, 1000, 7}, cap = 50}}}
end
local data = {map = "t", world = "t", name = "t",
	acts = {{id = "a1", name = "A1", city = "one"}, {id = "a2", name = "A2"}, {id = "a3", name = "A3", city = "two"},
		{id = "a4", name = "A4", city = "three", post = true}},
	zones = {zone("z1", "a1", 1150, 1, 20), zone("z2", "a2", 1600, 40, 60), zone("z2b", "a2", 1700, 60, 80, "Gatekeeper"),
		zone("z3", "a3", 2150, 90, 120, "Doorward"), zone("z4", "a4", 3150, 400, 450)},
	cities = {{id = "one", name = "One", act = "a1", temple = {1000, 1000, 7}}, {id = "two", name = "Two", act = "a3", temple = {2000, 1000, 7}},
		{id = "three", name = "Three", act = "a4", temple = {3000, 1000, 7}}},
	entries = {{id = "e2", act = "a2", from_act = "a1", at = {1500, 1100, 7}}, {id = "e3", act = "a3", from_act = "a2", at = {1800, 1000, 7}},
		{id = "e4", act = "a4", from_act = "a3", at = {2500, 1000, 7}}},
	npcs = {{kind = "broker", npc = "Material Broker", at = {1010, 1005, 7}, city = "one"},
		{kind = "broker", npc = "Material Broker", at = {2010, 1005, 7}, city = "two"}}}
local idx, err = ChaosCampaignCore.index(data, dofile("data/scripts/chaos/campaign_config.lua"))
assert(idx, err)
return idx
