-- story_items_config.lua: every number of O875 "Items with story" (server/README.md "Items with story (O875)").
-- Rules: story_items_core.lua (pure, tests/story_items_test.lua), engine: story_items.lua.
-- Three parts:
--   * the rule uniques: twelve uniques whose power changes a rule of play. Their numbers are entries of
--     unique_passives_config.lua (families healburn .. chillfire, so the one-per-family and five-at-once limits, the tooltip
--     line, the Codex text and tools/unique_passives_model.lua --check hold them like every other unique power). Here: the
--     caps that hold for all of them, the pt-BR item names and nothing else.
--   * the rare names: a rare item gets a two-word name, seeded by the item, in English and pt-BR (`rareNames`).
--   * the market median: the tooltip of a tradeable item shows the market's median price of the last days (`market`).
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible. Data only.

ChaosStoryItemsConfig = {
	-- caps of the rule uniques (on top of each family's own cooldown)
	rules = {
		procPerSec = 10, -- rule strikes of one character a second, all families together (a bucket of procPerSec)
		frostTargets = 6, -- monsters one frost pulse hits at most, over all tiles
		fightMs = 5000, -- "while you fight": a hit dealt or taken this long ago
		tickMs = 500, -- the clock of the frost trail, the barrier fade and the minion check
		delayMaxPct = 60, -- delayed damage waiting on a character: at most this % of the maximum health; more is taken at once
		barrierHardCap = 30, -- the overheal barrier never holds more than this % of the maximum health, whatever an entry says
		minionBurstMax = 4, -- minion bursts a second of one character, whatever the cooldown says
		echoKeep = 4, -- echo strikes waiting at once
	},

	-- the pt-BR names of the rule uniques (the English name is the item's own, chaos_items.xml)
	names = {
		[23535] = "Mortalha da Pira Piedosa",
		[26132] = "Passadas do Rastro de Geada",
		[26184] = "Turíbulo da Legião Oca",
		[13877] = "Anel da Sede Invertida",
		[23537] = "Couraça do Transbordo",
		[9933] = "Passos do Duas Vezes Contado",
		[23554] = "Amuleto dos Mortos em Chamas",
		[24261] = "Elmo da Segunda Cova",
		[11329] = "Pingente do Coração-Cálice",
		[9928] = "Grevas da Ferida Paciente",
		[27286] = "Grevas do Juramento",
		[10309] = "Anel da Pira Congelada",
	},

	-- rare names: prefix + suffix in English ("Gloom Reaver"), suffix + prefix agreeing in gender in pt-BR ("Ceifador
	-- Sombrio"). The seed is the item's signature (its id, rarity, item level and modifiers): the same item keeps its name,
	-- an orb that changes it gives a new one.
	rareNames = {
		rarities = {rare = true}, -- ChaosRarity keys that get a name
		prefixes = {
			{en = "Gloom", m = "Sombrio", f = "Sombria"}, {en = "Ash", m = "Cinzento", f = "Cinzenta"},
			{en = "Blood", m = "Sangrento", f = "Sangrenta"}, {en = "Grave", m = "Tumular", f = "Tumular"},
			{en = "Dread", m = "Temível", f = "Temível"}, {en = "Hollow", m = "Oco", f = "Oca"},
			{en = "Rot", m = "Pútrido", f = "Pútrida"}, {en = "Cinder", m = "Abrasado", f = "Abrasada"},
			{en = "Storm", m = "Tempestuoso", f = "Tempestuosa"}, {en = "Bone", m = "Ósseo", f = "Óssea"},
			{en = "Night", m = "Noturno", f = "Noturna"}, {en = "Hex", m = "Maldito", f = "Maldita"},
			{en = "Doom", m = "Funesto", f = "Funesta"}, {en = "Pale", m = "Pálido", f = "Pálida"},
			{en = "Iron", m = "Férreo", f = "Férrea"}, {en = "Wraith", m = "Espectral", f = "Espectral"},
			{en = "Frost", m = "Gélido", f = "Gélida"}, {en = "Void", m = "Vazio", f = "Vazia"},
			{en = "Thorn", m = "Espinhoso", f = "Espinhosa"}, {en = "Shade", m = "Umbrio", f = "Umbria"},
			{en = "Carrion", m = "Carniceiro", f = "Carniceira"}, {en = "Ember", m = "Ardente", f = "Ardente"},
			{en = "Bleak", m = "Desolado", f = "Desolada"}, {en = "Grim", m = "Sinistro", f = "Sinistra"},
		},
		suffixes = {
			{en = "Reaver", pt = "Ceifador", g = "m"}, {en = "Bite", pt = "Mordida", g = "f"},
			{en = "Shroud", pt = "Mortalha", g = "f"}, {en = "Grasp", pt = "Garra", g = "f"},
			{en = "Ward", pt = "Guarda", g = "f"}, {en = "Song", pt = "Canção", g = "f"},
			{en = "Mark", pt = "Marca", g = "f"}, {en = "Fang", pt = "Presa", g = "f"},
			{en = "Veil", pt = "Véu", g = "m"}, {en = "Brand", pt = "Ferrete", g = "m"},
			{en = "Coil", pt = "Espiral", g = "f"}, {en = "Crown", pt = "Coroa", g = "f"},
			{en = "Spire", pt = "Agulha", g = "f"}, {en = "Howl", pt = "Uivo", g = "m"},
			{en = "Wake", pt = "Esteira", g = "f"}, {en = "Hide", pt = "Couro", g = "m"},
			{en = "Knell", pt = "Dobre", g = "m"}, {en = "Vow", pt = "Voto", g = "m"},
			{en = "Scar", pt = "Cicatriz", g = "f"}, {en = "Thirst", pt = "Sede", g = "f"},
			{en = "Gaze", pt = "Olhar", g = "m"}, {en = "Edge", pt = "Gume", g = "m"},
			{en = "Ruin", pt = "Ruína", g = "f"}, {en = "Mantle", pt = "Manto", g = "m"},
		},
	},

	-- the market median in the tooltip (market_history.lua stats, cached there cacheSeconds)
	market = {
		currency = "gold", -- the median of gold sales; Chaos Coin sales never mix in
		minSales = 3, -- sales of the last statsDays needed before a median shows
		maxPrice = 2000000000, -- a stats row above this is ignored (a broken row never reaches the client)
	},
}

return ChaosStoryItemsConfig
