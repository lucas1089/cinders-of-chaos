-- season_powers_config.lua: the seasonal powers (O873 item 10). Pure data; rules in season_powers_core.lua, engine glue
-- in season_powers.lua. Design: server/README.md "Build diversity (O873)", phase 3.
--
-- Each season carries a few powers. Every power favours an element or spells that few builds play, for that season's
-- characters only, so a season pulls play toward what the last one left behind. Computed, not measured:
-- season_powers_model.py --check holds every target underplayed (an element in the lower half of the named rotations'
-- spells, a spell no named rotation of its class uses), every bonus at most `cap`, and every class's best set with all
-- of a season's powers at most `classCap` above its best set without them (levels 500 and 1000, mean of 1 and 5 targets).
--
-- ON since the owner's decision of 2026-12-09 ("faça o recomendado"): the season 1 list below is approved as it is.
-- With enabled = false no power applies anywhere. A power works on monsters only, never on a hit against a player
-- (season_powers.lua): pvp_model.py holds PvP without the powers.

ChaosSeasonPowersConfig = {
	enabled = true,

	cap = 10, -- the largest bonus of one power, in percent
	classCap = 8, -- the largest gain of a class's best set with all of a season's powers, in percent
	maxPowers = 3, -- powers a season carries at most

	-- seasons by id (season_config.lua). One row per power, one line each (season_powers_model.py reads them):
	--   key: stable id; kind: "element" (target = an element of the spell data) or "spells" (spells = spell ids);
	--   bonus: percent on the damage of season characters' attack spells that match; name / text: English and pt-BR.
	seasons = {
		[1] = {
			{key = "stormcall", kind = "element", target = "energy", bonus = 6, name = "Stormcall", name_pt = "Chamado da Tempestade", text = "Season characters' energy spells deal 6% more damage.", text_pt = "As magias de energia dos personagens da temporada causam 6% a mais de dano."},
			{key = "kindled_ash", kind = "element", target = "fire", bonus = 6, name = "Kindled Ash", name_pt = "Cinza Acesa", text = "Season characters' fire spells deal 6% more damage.", text_pt = "As magias de fogo dos personagens da temporada causam 6% a mais de dano."},
			{key = "forgotten_arts", kind = "spells", spells = {61, 106, 121, 80, 185, 64}, bonus = 10, name = "Forgotten Arts", name_pt = "Artes Esquecidas", text = "Season characters' Bonebreaker, Marrow Bolt, Hallowed Cut, Last Breath, Corpse Explosion and Sundering Palm deal 10% more damage.", text_pt = "Bonebreaker, Marrow Bolt, Hallowed Cut, Last Breath, Corpse Explosion e Sundering Palm dos personagens da temporada causam 10% a mais de dano."},
		},
	},
}

return ChaosSeasonPowersConfig
