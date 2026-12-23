-- The act bosses of the campaign (O966; server/README.md "Act bosses of the campaign (O966)"). Plain data, no engine calls
-- (tests/campaign_bosses_test.lua reads it). Lua 5.1 / LuaJIT and Lua 5.3.
--   name     the monster's name: the boss of its zone in areaplan/world/examples/campaign_world.json (the campaign gate keys on it)
--   file     under data/monster/monsters/chaos/campaign_bosses/
--   act      0 = the prologue, 1-6 the acts, 8-11 the chapters II to V of the Reaches (7 is chapter I)
--   zone     the zone of the campaign the boss rules
--   level    the top of the zone's band: the file's <level min max> and the level H of the spell ranks is read at
--   look     the stand-in outfit of the file (a worn boss look, no hunt monster's; monster_campaign_looks.csv waits for the art pass)
-- The health, attacks and loot are the files (tools/tune_monsters.py CAMPAIGN_BAND); the fight's telegraphs are the profiles of
-- boss_mechanics_config.lua; the kill time is tools/boss_length_model.py CAMPAIGN_BOSSES (150 s alone at the level); the hits against the
-- median class and the hit cap are tools/campaign_boss_model.py (O989).
return {
	-- O989 (owner 2026-12-12 "Sim"): one hit of an act boss on a player takes at most `share` x the player's pool (hitcap_core.lua H.pool:
	-- the maximum health, plus the maximum mana under a mana shield; the health part also at most share x the maximum health, O983), a
	-- marked attack of its fight (boss_mechanics.lua's scripted hit of a share of the health) at most `telegraph`. The rule and the numbers
	-- are the pinnacle bosses' (O690, pinnacle_config.lua hitCap); the reasons and the limits: campaign_boss_balance_config.lua `hitCap`,
	-- the check tools/campaign_boss_model.py. Live run O981 c: Caelith hit a level 500 Mystic for 57% of its health in one hit.
	-- `enabled = false` switches the cap off (the other sources of ChaosHitCap stay).
	hitCap = {enabled = true, share = 0.40, telegraph = 0.60},

	bosses = {
		{name = "The Well Ghoul", file = "the_well_ghoul.xml", act = 0, zone = "Poço de Brenmoor", level = 15, look = 18},
		{name = "Grael", file = "grael.xml", act = 1, zone = "Fortaleza do Dízimo", level = 80, look = 1497},
		{name = "Velkara", file = "velkara.xml", act = 2, zone = "Catedral de Ostenvale", level = 180, look = 1534},
		{name = "Ithrael", file = "ithrael.xml", act = 3, zone = "Casas dos Servos", level = 240, look = 1538},
		{name = "Malchior", file = "malchior.xml", act = 4, zone = "Salão do Coro", level = 300, look = 1537},
		{name = "Thraxas", file = "thraxas.xml", act = 5, zone = "Fundo das Fornalhas", level = 365, look = 1536},
		{name = "Caelith", file = "caelith.xml", act = 6, zone = "Trono sem Rosto", level = 400, look = 2126},
		-- O1083: the chapter bosses of the Reaches (the post-campaign; chapter I is Vharzul, a lair boss of before). `post`: no act quest and
		-- no outfit of its own yet (no row of monster_campaign_looks.csv, no effect layer): the look is a worn boss look
		{name = "Orvhast the Moonless", file = "orvhast_the_moonless.xml", act = 8, zone = "Ilha do Vento Branco", level = 1000, look = 3211, post = true},
		{name = "Serravine the Shattered Pane", file = "serravine_the_shattered_pane.xml", act = 9, zone = "Serra dos Calafrios", level = 1500, look = 1175, post = true},
		{name = "Threnmaw the Endless", file = "threnmaw_the_endless.xml", act = 10, zone = "Cratera da Meia-Noite", level = 2000, look = 3223, post = true},
		{name = "Noctivar the Last Horizon", file = "noctivar_the_last_horizon.xml", act = 11, zone = "Goela Umbral", level = 2500, look = 3219, post = true}
	}
}
