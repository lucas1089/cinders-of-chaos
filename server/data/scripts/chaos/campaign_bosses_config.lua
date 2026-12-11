-- The act bosses of the campaign (O966; server/README.md "Act bosses of the campaign (O966)"). Plain data, no engine calls
-- (tests/campaign_bosses_test.lua reads it). Lua 5.1 / LuaJIT and Lua 5.3.
--   name     the monster's name: the boss of its zone in areaplan/world/examples/campaign_world.json (the campaign gate keys on it)
--   file     under data/monster/monsters/chaos/campaign_bosses/
--   act      0 = the prologue, 1-6 the acts
--   zone     the zone of the campaign the boss rules
--   level    the top of the zone's band: the file's <level min max> and the level H of the spell ranks is read at
--   look     the stand-in outfit of the file (a worn boss look, no hunt monster's; monster_campaign_looks.csv waits for the art pass)
-- The health, attacks and loot are the files (tools/tune_monsters.py CAMPAIGN_BAND); the fight's telegraphs are the profiles of
-- boss_mechanics_config.lua; the kill time is tools/boss_length_model.py CAMPAIGN_BOSSES (150 s alone at the level).
return {
	bosses = {
		{name = "O Carniçal do Poço", file = "o_carnical_do_poco.xml", act = 0, zone = "Poço de Brenmoor", level = 15, look = 18},
		{name = "Grael", file = "grael.xml", act = 1, zone = "Fortaleza do Dízimo", level = 80, look = 1497},
		{name = "Velkara", file = "velkara.xml", act = 2, zone = "Catedral de Ostenvale", level = 180, look = 1534},
		{name = "Ithrael", file = "ithrael.xml", act = 3, zone = "Casas dos Servos", level = 240, look = 1538},
		{name = "Malchior", file = "malchior.xml", act = 4, zone = "Salão do Coro", level = 300, look = 1537},
		{name = "Thraxas", file = "thraxas.xml", act = 5, zone = "Fundo das Fornalhas", level = 365, look = 1536},
		{name = "Caelith", file = "caelith.xml", act = 6, zone = "Trono sem Rosto", level = 400, look = 2126}
	}
}
