-- The hunts made whole in the Forge (O1086, tools/forge "Nova caçada"): the tale of each. The hunt itself is a zone of the campaign world
-- (tools/areaplan/world/examples/campaign_world.json), its loot stands in forge_loot_config.lua. Plain data, no engine calls. Written whole
-- by the Forge, lowest slot first. The rules and the tale made of a row: forge_hunts_core.lua, read by tales_config.lua.
-- server/README.md "Forge hunts (O1086)".
--
--   key      the tale's key
--   slot     its place in the tales' storages, from `slots.first` on; never used again, also when the hunt goes
--   zone     the zone's id in the campaign world
--   zoneName what the zone is called there
--   level    who may take it; inside the zone's band. top: the level its experience stops growing at
--   kill     how many of which monsters; lord: the foe at the end, its own name and the monster it is made of
--   rewards  xpLevels, gold, rep, held to `curve` {level, gold, share of a level of experience, reputation} (what the tales of the
--            Archivist pay) by `over`
return {
	slots = {first = 40, last = 89},
	used = 40, -- the last slot ever given
	over = 1.25,
	curve = {
		{8, 2000, 1, 100}, {20, 6000, 0.8, 200}, {40, 15000, 0.75, 300}, {70, 35000, 0.7, 400}, {100, 50000, 0.6, 450}, {160, 100000, 0.6, 550},
		{200, 150000, 0.5, 600}, {340, 250000, 0.5, 700}, {500, 400000, 0.5, 800}, {800, 1000000, 0.4, 1100}, {1000, 2200000, 0.3, 1400},
		{1300, 3000000, 0.3, 1600}, {1600, 4000000, 0.3, 1800}, {2000, 5000000, 0.25, 2000}, {2500, 5000000, 0.25, 2000}
	},
	hunts = {
		{key = "what_the_mine_woke", slot = 40, zone = "minas_rachadas", zoneName = "Minas Rachadas", level = 24, top = 62, faction = "compact",
			name = {en = "What the Mine Woke",
				pt = "O que a mina acordou"},
			story = {en = "The miners of Varn dug too deep, and the stone rose against them. Now the Cracked Mines walk on their own. Break the clay guardians and the living stone, and bring down what is left at the bottom.",
				pt = "Os mineiros de Varn cavaram fundo demais e a pedra se levantou contra eles. Agora as Minas Rachadas andam sozinhas. Quebre os guardiões de barro e a pedra viva, e derrube o que ficou no fundo."},
			kill = {count = 60, monsters = {"Dwarf Geomancer", "Clay Guardian", "Earth Elemental", "Enraged Crystal Golem", "Massive Earth Elemental"}}, lord = {name = "Old Splitstone", monster = "Enraged Crystal Golem"},
			rewards = {xpLevels = 0.75, gold = 8000, rep = 200},
			outro = {en = "The mountain sleeps again. The miners will not go down yet, but they are singing once more.",
				pt = "A montanha voltou a dormir. Os mineiros ainda não querem descer, mas já voltaram a cantar."}}
	}
}
