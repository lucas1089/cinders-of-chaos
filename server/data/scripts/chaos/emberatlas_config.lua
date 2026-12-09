-- Ember Atlas settings (emberatlas.lua, emberatlas_core.lua; O871 phase 3, docs/ENDGAME_ATLAS.md section 2). Loaded with
--     ChaosEmberAtlasConfig = dofile("data/scripts/chaos/emberatlas_config.lua")
-- One tree over the five endgame regions (Rifts, the Waystone ladder, the Ember Descent, the Infinity Tower and the pocket
-- bosses): the regions and their site grids, the node graph (positions, links, costs, effects, the regions a node counts
-- in), the junction nodes between neighbour branches, the two keystones of every branch, the caps of the summed effects
-- and the respec prices. Lua 5.1 / LuaJIT and Lua 5.3 compatible. Overview: server/README.md "Ember Atlas (O871 phase 3)".
--
-- Ships OFF (enabled = false): no window, no menu card, no effect. The two old atlases (atlas.lua, waystone_atlas.lua)
-- stay as they are until the owner switches this on; their first completions are the points of the Rift and Waystone
-- regions here, so nothing earned is lost.
--
-- Node ids are stored in the database (chaos_ember_atlas.nodes): never renumber a node. A removed id drops out of an
-- allocation at the next load (the points come back for free, atlas_core.lua A.sanitize).

local cfg = {
	enabled = false,
	-- the opcode (chaos_constants.lua ChaosOpcodes.emberAtlas) and the table (Chaos.tables.emberAtlas, sql/chaos_ember_atlas.sql)
	opcode = 184,
	table = "chaos_ember_atlas",
	-- player storages 7103380 - 7103389 (Chaos.storage.emberAtlas): +0 is 1 once the character opened the atlas (the first
	-- open says every node is free to place), +1 is 1 once the free full reset was used; +2..9 free
	storage = 7103380,
	requestMs = 400, -- rate limit of the window's requests (ratelimit.lua)
	-- the window needs this level: the first rift tier's, like the Rift Atlas (atlas_config.lua minLevel)
	minLevel = 100,

	-- ------------------------------------------------------------------ the tree
	-- points per node of each kind. The sites give 226 points (rift 96 + waystone 75 + descent 20 + tower 20 + pocket 15),
	-- the tree costs 275, so nobody holds everything (docs/ENDGAME_ATLAS.md 2.2: about 290 points for about 360).
	costs = {start = 0, small = 2, notable = 4, junction = 5, keystone = 6},
	keystoneMax = 1, -- one keystone at a time, over the whole tree (each is a trade-off)
	startId = 1,
	-- the first full reset of a character is free (the doc's "aloca de novo sem custo" after the move to one tree)
	freeReset = 1,

	-- respec: as the Rift Atlas (atlas_config.lua respec): gold (carried first, then the bank) or one Orb of Upheaval a node
	respec = {gold = 250000, orbItem = 29856, orbCount = 1, orbName = "Orb of Upheaval", orbNamePt = "Orbe da Convulsão",
		resetShare = 0.8},

	-- the summed effects in one region are capped here, one cap a stat, so a full tree stays inside the economy of each
	-- region (docs/ENDGAME_ATLAS.md 6). Keystones come on top and are not capped.
	caps = {density = 25, elite = 40, time = 25, keyChance = 15, goldMult = 25, omenKey = 25, modReward = 20, embers = 30,
		boonChoice = 1, floorReward = 25, pause = 10, charges = 2, pocketLoot = 25},

	-- how a stat reads in a tooltip (value first; fractions keep two decimals): English, pt-BR
	statText = {
		density = {"+%s%% monster packs", "+%s%% de grupos de monstros"},
		elite = {"+%s%% magic, rare and legendary monsters", "+%s%% de monstros mágicos, raros e lendários"},
		time = {"+%s%% time", "+%s%% de tempo"},
		keyChance = {"+%s%% chance of the next key or waystone", "+%s%% de chance da próxima chave ou Pedra-Guia"},
		goldMult = {"+%s%% gold", "+%s%% de ouro"},
		omenKey = {"+%s%% chance of an Omen key", "+%s%% de chance de uma chave de Presságio"},
		modReward = {"+%s%% modifier reward bonuses", "+%s%% nos bônus de recompensa dos modificadores"},
		embers = {"+%s%% embers in the Descent", "+%s%% de brasas na Descida"},
		boonChoice = {"+%s boon to pick from", "+%s bênção para escolher"},
		floorReward = {"+%s%% floor rewards", "+%s%% nas recompensas de andar"},
		pause = {"+%s seconds between floors", "+%s segundos entre andares"},
		charges = {"+%s pocket charge a day", "+%s carga de bolsão por dia"},
		pocketLoot = {"+%s%% pocket boss loot", "+%s%% no saque dos chefes de bolsão"}
	},

	-- ------------------------------------------------------------------ the five regions, clockwise from the north
	-- key, names (English, pt-BR), the angle of the branch axis in degrees (0 east, 90 south: map y grows down), the
	-- colour of the client's art. A junction sits between every region and the next one.
	regions = {
		{key = "rift", name = "Rifts", pt = "Fendas", angle = -90, color = "#9a6ae8"},
		{key = "waystone", name = "Waystone Ladder", pt = "Escada das Pedras-Guia", angle = -18, color = "#5c93d9"},
		{key = "descent", name = "Descent", pt = "Descida", angle = 54, color = "#e8803a"},
		{key = "tower", name = "Tower", pt = "Torre", angle = 126, color = "#c8b890"},
		{key = "pocket", name = "Pockets", pt = "Bolsões", angle = 198, color = "#7fc86a"}
	},

	-- ------------------------------------------------------------------ the site grids (docs/ENDGAME_ATLAS.md 2.2)
	-- Points come only from first completions. Rift and Waystone keep the grids of their old atlases (96 and 75 points:
	-- atlas_core.lua A.earned, waystone_atlas_core.lua WC.earned). Descent, Tower and Pockets get grids of their own,
	-- read from the records those systems already keep (no new hook in their runs):
	--   descent  the best depth ever (chaos_descent_players.best_depth): one cell a depth 1..12, worth 1 (2 from depth
	--            `deepFrom`); a full clear (best_clear) is one more cell worth `clear`
	--   tower    the best floor of any tower season (chaos_tower_players.best_floor): one cell every `every` floors up to `top`
	--   pocket   the pocket bosses killed (chaos_pocketboss rows with kills > 0): one cell a distinct boss up to `bosses`,
	--            and one cell a total kill count of `kills`
	grids = {
		descent = {depths = 12, deepFrom = 9, point = 1, deep = 2, clear = 4}, -- 8 + 4 x 2 + 4 = 20
		tower = {every = 5, top = 100, point = 1}, -- 20
		pocket = {bosses = 10, kills = {10, 25, 50, 100, 250}, point = 1} -- 15
	},

	-- ------------------------------------------------------------------ keystones (two a branch, one held at a time)
	-- Each acts only in its own region. The fields are what the region's run reads while the atlas is on
	-- (emberatlas_core.lua E.riftMods, E.waystoneMods, E.descentLevers, E.towerLevers, E.pocketLevers; server/README.md
	-- "Ember Atlas (O871 phase 3)"); E.effects passes them on, a field that is also a stat on top of the capped sum.
	keystones = {
		lone_cinder = {region = "rift", oneLife = true, rewardMult = 60},
		omen_pull = {region = "rift", guardianMult = 2, omenKeyMult = 1.5},
		corrupted_ladder = {region = "waystone", extraMods = 2, rewardMult = 40},
		steady_climb = {region = "waystone", timeMult = 1.3, rewardMult = -20},
		ashen_bargain = {region = "descent", curseAlways = true, embersMult = 1.5},
		kindled_path = {region = "descent", boonChoice = 1, noMerchant = true},
		endless_stair = {region = "tower", noPause = true, floorRewardMult = 1.4},
		wardens_patience = {region = "tower", pauseAdd = 15, floorRewardMult = 0.85},
		lone_hunt = {region = "pocket", soloOnly = true, lootMult = 1.5},
		pack_hunt = {region = "pocket", partyOneCharge = true, lootMult = 0.7}
	},

	-- ------------------------------------------------------------------ Pinnacle fragments at the junctions (2.4)
	-- While the atlas is on, a Pinnacle boss's fragments drop only in the deep sites of the two regions of its junction
	-- (the junction nodes' `pinnacle` below; pinnacle.lua PN.grantClear asks emberatlas_core.lua E.pinnacleRoll instead of
	-- pinnacle_core.lua K.rollClear). A deep site is one clear of: a sealed rift of `rift.tier` or more, an Omen guardian, a
	-- waystone map of `waystone.tier` or more, a Descent run to depth `descent.depth` or more, a Tower run that cleared
	-- `tower.floor` or more, a pocket of a world boss. Per clear and character: `chance` percent of the region's own kind (kind
	-- 1 on the junction's first region, kind 2 on its second), `anyChance` percent of kind 3 or 4 (even odds). The boss is the
	-- focus when it sits at a junction of the region and the level opens it, else one such boss at random. The own kind keeps
	-- the 25 of pinnacle_config.lua fragments.sources; the any roll is 20, not 8: kinds 3 and 4 share it here (today kind 3 has a
	-- source of its own), and at 8 a set took 7-10 hours. tools/pinnacle_model.py --atlas / --check: a set in 3.3-4.3 hours of
	-- the deep sites with the chase pity (limits 2.5-7 of pinnacle_balance_config.lua), the roll 0.86 an hour (limit 1.5).
	pinnacle = {chance = 25, anyChance = 20,
		deep = {rift = {tier = 15}, omen = {}, waystone = {tier = 12}, descent = {depth = 9}, tower = {floor = 50},
			pocket = {category = "world"}}},

	-- ------------------------------------------------------------------ whole Omen keys (2.4)
	-- While the atlas is on, a sealed rift of omen.minTier or more and its rare / legendary monsters give a chance of a
	-- whole Omen Key instead of Omen Fragments: the chance is the fragments' expected count / omen.keyCost (rift_config.lua),
	-- so the keys an hour stay as before, x (1 + omenKey / 100) of the finisher's atlas and x omenKeyMult of the key user's
	-- keystone (Omen Pull). Fragments already held still bind keys and Greater Rift Keys.
	omenKeys = {enabled = true}
}

-- ------------------------------------------------------------------ geometry
local function rad(deg)
	return deg * math.pi / 180
end

-- local (u along the axis, v sideways: positive toward the next region clockwise) -> map x, y (rounded)
local function place(angle, u, v)
	local a = rad(angle)
	local x = u * math.cos(a) - v * math.sin(a)
	local y = u * math.sin(a) + v * math.cos(a)
	return math.floor(x + 0.5), math.floor(y + 0.5)
end

local function polar(angle, r)
	return place(angle, r, 0)
end

local ALL = {}
for _, r in ipairs(cfg.regions) do
	ALL[#ALL + 1] = r.key
end

-- ------------------------------------------------------------------ the centre (ids 1-11)
-- the start, a spoke toward every branch (2-6) and a notable between every two spokes (7-11): general nodes that count
-- in every region (docs/ENDGAME_ATLAS.md 2.3: more monsters, more elites, more time, more key chance)
cfg.nodes = {
	{id = 1, kind = "start", name = "Heart of Embers", pt = "Coração das Brasas", x = 0, y = 0, links = {}, stats = {},
		glyph = "start", regions = ALL,
		text = {"Where the five regions meet. First completions anywhere earn points.",
			"Onde as cinco regiões se encontram. Toda primeira conquista dá pontos."}}
}

local SPOKES = {
	{name = "Widening Tear", pt = "Fenda Crescente", stats = {{stat = "density", value = 3}}, glyph = "density"},
	{name = "Gazing Deep", pt = "Olhar Profundo", stats = {{stat = "elite", value = 4}}, glyph = "elite"},
	{name = "Lingering Veil", pt = "Véu Demorado", stats = {{stat = "time", value = 3}}, glyph = "time"},
	{name = "Keyfinder", pt = "Achador de Chaves", stats = {{stat = "keyChance", value = 2}}, glyph = "key"},
	{name = "Gilded Seal", pt = "Selo Dourado", stats = {{stat = "goldMult", value = 3}}, glyph = "gold"}
}
local CORE_NOTABLES = {
	{name = "Teeming Embers", pt = "Brasas Fervilhantes", stats = {{stat = "density", value = 5}, {stat = "elite", value = 4}}, glyph = "density"},
	{name = "Patient Flame", pt = "Chama Paciente", stats = {{stat = "time", value = 5}, {stat = "elite", value = 4}}, glyph = "time"},
	{name = "Keywright", pt = "Artesão de Chaves", stats = {{stat = "keyChance", value = 4}, {stat = "time", value = 2}}, glyph = "key"},
	{name = "Ember Hoard", pt = "Tesouro das Brasas", stats = {{stat = "goldMult", value = 6}, {stat = "keyChance", value = 2}}, glyph = "gold"},
	{name = "Restless Dark", pt = "Escuro Inquieto", stats = {{stat = "density", value = 4}, {stat = "goldMult", value = 4}}, glyph = "density"}
}
for i, r in ipairs(cfg.regions) do
	local s = SPOKES[i]
	local x, y = polar(r.angle, 120)
	cfg.nodes[#cfg.nodes + 1] = {id = 1 + i, name = s.name, pt = s.pt, x = x, y = y, links = {1}, stats = s.stats,
		glyph = s.glyph, regions = ALL}
end
for i, r in ipairs(cfg.regions) do
	local s = CORE_NOTABLES[i]
	local x, y = polar(r.angle + 36, 170)
	local nextSpoke = 1 + (i % #cfg.regions) + 1
	cfg.nodes[#cfg.nodes + 1] = {id = 6 + i, kind = "notable", name = s.name, pt = s.pt, x = x, y = y,
		links = {1 + i, nextSpoke}, stats = s.stats, glyph = s.glyph, regions = ALL}
end

-- ------------------------------------------------------------------ the branches (14 nodes each, ids base + 1..14)
-- shape (u, v): the gate 1 and the attunement 2 on the axis; an arm toward the previous region 3-5 (5 the notable the
-- junction on that side links to) and one toward the next region 6-8 (8 likewise); the trunk 9-12; the two keystones
-- 13 (previous side) and 14 (next side), both reached from the trunk's end and from their arm's notable.
local SHAPE = {
	{id = 1, at = {230, 0}}, {id = 2, kind = "notable", at = {310, 0}, links = {1}},
	{id = 3, at = {380, -70}, links = {2}}, {id = 4, at = {450, -110}, links = {3}},
	{id = 5, kind = "notable", at = {530, -130}, links = {4}},
	{id = 6, at = {380, 70}, links = {2}}, {id = 7, at = {450, 110}, links = {6}},
	{id = 8, kind = "notable", at = {530, 130}, links = {7}},
	{id = 9, at = {400, 0}, links = {2}}, {id = 10, at = {480, 0}, links = {9}},
	{id = 11, kind = "notable", at = {560, 0}, links = {10}}, {id = 12, at = {640, 0}, links = {11}},
	{id = 13, kind = "keystone", at = {720, -70}, links = {12, 5}}, {id = 14, kind = "keystone", at = {720, 70}, links = {12, 8}}
}

-- nodes = {[local id] = {name, pt, stats, glyph[, keystone, text]}}
local function branch(index, nodes)
	local r = cfg.regions[index]
	local base = index * 100
	for _, s in ipairs(SHAPE) do
		local d = nodes[s.id]
		local x, y = place(r.angle, s.at[1], s.at[2])
		local links = {}
		if s.id == 1 then
			links[1] = 1 + index -- the centre's spoke toward this branch
		end
		for _, l in ipairs(s.links or {}) do
			links[#links + 1] = base + l
		end
		cfg.nodes[#cfg.nodes + 1] = {id = base + s.id, kind = s.kind or "small", name = d[1], pt = d[2], x = x, y = y,
			links = links, stats = d.stats or {}, glyph = d.glyph or (s.kind == "keystone" and "keystone" or "density"),
			regions = {r.key}, keystone = d.keystone, text = d.text}
	end
end

local function st(stat, value)
	return {stat = stat, value = value}
end

-- Rifts: packs, elites, Omen keys
branch(1, {
	{"Rift Gate", "Portão da Fenda", stats = {st("density", 4)}, glyph = "density"},
	{"Rift Attunement", "Sintonia da Fenda", stats = {st("density", 5), st("elite", 5)}, glyph = "elite"},
	{"Abyssal Pull", "Atração Abissal", stats = {st("elite", 5)}, glyph = "elite"},
	{"Abyssal Pull", "Atração Abissal", stats = {st("elite", 5)}, glyph = "elite"},
	{"Seal Breaker", "Quebra-Selos", stats = {st("keyChance", 4), st("time", 4)}, glyph = "key"},
	{"Omen Sense", "Sentido do Presságio", stats = {st("omenKey", 5)}, glyph = "fragment"},
	{"Omen Sense", "Sentido do Presságio", stats = {st("omenKey", 5)}, glyph = "fragment"},
	{"Eye of the Omen", "Olho do Presságio", stats = {st("omenKey", 10), st("elite", 6)}, glyph = "fragment"},
	{"Widening Tear", "Fenda Crescente", stats = {st("density", 3)}, glyph = "density"},
	{"Lingering Dark", "Escuro Demorado", stats = {st("time", 3)}, glyph = "time"},
	{"Endless Tide", "Maré Sem Fim", stats = {st("density", 8), st("goldMult", 5)}, glyph = "density"},
	{"Keyfinder", "Achador de Chaves", stats = {st("keyChance", 3)}, glyph = "key"},
	{"Lone Cinder", "Cinza Solitária", keystone = "lone_cinder", glyph = "ks_ember",
		text = {"Your rifts have one shared life. Every finisher's chest +60% gold and item rolls.",
			"Suas Fendas têm uma vida compartilhada. O baú de quem termina tem +60% de ouro e de rolagens de item."}},
	{"Omen Pull", "Chamado do Presságio", keystone = "omen_pull", glyph = "ks_crown",
		text = {"Guardians of your rifts have +100% health and damage. Omen keys drop 50% more often.",
			"Os guardiões das suas Fendas têm +100% de vida e de dano. Chaves de Presságio caem 50% mais."}}
})

-- Waystone ladder: modifiers, new waystones, gold
branch(2, {
	{"Waystone Gate", "Portão das Pedras-Guia", stats = {st("modReward", 3)}, glyph = "reward"},
	{"Ladder Attunement", "Sintonia da Escada", stats = {st("modReward", 4), st("keyChance", 3)}, glyph = "reward"},
	{"Charted Strain", "Tensão Mapeada", stats = {st("modReward", 2)}, glyph = "reward"},
	{"Charted Strain", "Tensão Mapeada", stats = {st("modReward", 2)}, glyph = "reward"},
	{"Cartographer's Eye", "Olho do Cartógrafo", stats = {st("modReward", 5), st("density", 4)}, glyph = "reward"},
	{"Stone Finder", "Achador de Pedras", stats = {st("keyChance", 2)}, glyph = "key"},
	{"Stone Finder", "Achador de Pedras", stats = {st("keyChance", 2)}, glyph = "key"},
	{"Waymaker", "Abridor de Caminhos", stats = {st("keyChance", 4), st("elite", 6)}, glyph = "key"},
	{"Gilded Map", "Mapa Dourado", stats = {st("goldMult", 3)}, glyph = "gold"},
	{"Gilded Map", "Mapa Dourado", stats = {st("goldMult", 3)}, glyph = "gold"},
	{"Map Hoard", "Tesouro do Mapa", stats = {st("goldMult", 8), st("modReward", 3)}, glyph = "gold"},
	{"Lingering Veil", "Véu Demorado", stats = {st("time", 3)}, glyph = "time"},
	{"Corrupted Ladder", "Escada Corrompida", keystone = "corrupted_ladder", glyph = "ks_ascent",
		text = {"Your waystones roll 2 more modifiers. Map rewards +40%.",
			"Suas Pedras-Guia rolam 2 modificadores a mais. Recompensas do mapa +40%."}},
	{"Steady Climb", "Subida Firme", keystone = "steady_climb", glyph = "ks_hourglass",
		text = {"Your waystone maps last 30% longer. Map rewards -20%.",
			"Seus mapas de Pedra-Guia duram 30% a mais. Recompensas do mapa -20%."}}
})

-- Descent: embers, boons, time
branch(3, {
	{"Descent Gate", "Portão da Descida", stats = {st("embers", 4)}, glyph = "reward"},
	{"Descent Attunement", "Sintonia da Descida", stats = {st("embers", 6), st("time", 3)}, glyph = "reward"},
	{"Banked Coals", "Brasas Guardadas", stats = {st("embers", 4)}, glyph = "reward"},
	{"Banked Coals", "Brasas Guardadas", stats = {st("embers", 4)}, glyph = "reward"},
	{"Blessed Way", "Caminho Abençoado", stats = {st("boonChoice", 1)}, glyph = "life"},
	{"Deep Breath", "Fôlego Fundo", stats = {st("time", 3)}, glyph = "time"},
	{"Deep Breath", "Fôlego Fundo", stats = {st("time", 3)}, glyph = "time"},
	{"Long Descent", "Descida Longa", stats = {st("time", 6), st("embers", 5)}, glyph = "time"},
	{"Crowded Halls", "Salões Lotados", stats = {st("density", 3)}, glyph = "density"},
	{"Crowded Halls", "Salões Lotados", stats = {st("density", 3)}, glyph = "density"},
	{"Ember Vein", "Veio de Brasas", stats = {st("embers", 8), st("goldMult", 5)}, glyph = "gold"},
	{"Deep Elites", "Elites do Fundo", stats = {st("elite", 5)}, glyph = "elite"},
	{"Ashen Bargain", "Barganha de Cinzas", keystone = "ashen_bargain", glyph = "ks_ember",
		text = {"Every Descent room choice carries a curse. Embers +50%.",
			"Toda escolha de sala da Descida traz uma maldição. Brasas +50%."}},
	{"Kindled Path", "Caminho Aceso", keystone = "kindled_path", glyph = "ks_ascent",
		text = {"One more boon to pick from in every choice. No merchant room.",
			"Uma bênção a mais para escolher em cada escolha. Sem sala do mercador."}}
})

-- Tower: floor rewards, pauses, elites
branch(4, {
	{"Tower Gate", "Portão da Torre", stats = {st("floorReward", 3)}, glyph = "reward"},
	{"Tower Attunement", "Sintonia da Torre", stats = {st("floorReward", 4), st("pause", 2)}, glyph = "reward"},
	{"Breather", "Respiro", stats = {st("pause", 2)}, glyph = "time"},
	{"Breather", "Respiro", stats = {st("pause", 2)}, glyph = "time"},
	{"Steady Ascent", "Subida Constante", stats = {st("pause", 3), st("time", 4)}, glyph = "time"},
	{"Floor Spoils", "Espólios do Andar", stats = {st("floorReward", 3)}, glyph = "gold"},
	{"Floor Spoils", "Espólios do Andar", stats = {st("floorReward", 3)}, glyph = "gold"},
	{"Crowned Floors", "Andares Coroados", stats = {st("floorReward", 6), st("goldMult", 4)}, glyph = "gold"},
	{"Crowded Stair", "Escada Lotada", stats = {st("density", 3)}, glyph = "density"},
	{"Hardened Foes", "Inimigos Endurecidos", stats = {st("elite", 5)}, glyph = "elite"},
	{"Warden's Ire", "Ira do Guardião", stats = {st("elite", 8), st("floorReward", 4)}, glyph = "elite"},
	{"Keyfinder", "Achador de Chaves", stats = {st("keyChance", 3)}, glyph = "key"},
	{"Endless Stair", "Escada Sem Fim", keystone = "endless_stair", glyph = "ks_hourglass",
		text = {"No pause between Tower floors. Floor rewards +40%.",
			"Sem pausa entre os andares da Torre. Recompensas de andar +40%."}},
	{"Warden's Patience", "Paciência do Guardião", keystone = "wardens_patience", glyph = "ks_crown",
		text = {"15 more seconds between Tower floors. Floor rewards -15%.",
			"15 segundos a mais entre os andares da Torre. Recompensas de andar -15%."}}
})

-- Pockets: charges, loot
branch(5, {
	{"Pocket Gate", "Portão dos Bolsões", stats = {st("pocketLoot", 3)}, glyph = "reward"},
	{"Pocket Attunement", "Sintonia dos Bolsões", stats = {st("pocketLoot", 4), st("goldMult", 3)}, glyph = "reward"},
	{"Hunter's Cache", "Esconderijo do Caçador", stats = {st("pocketLoot", 3)}, glyph = "gold"},
	{"Hunter's Cache", "Esconderijo do Caçador", stats = {st("pocketLoot", 3)}, glyph = "gold"},
	{"Spare Charge", "Carga Reserva", stats = {st("charges", 1)}, glyph = "key"},
	{"Gilded Lair", "Covil Dourado", stats = {st("goldMult", 3)}, glyph = "gold"},
	{"Gilded Lair", "Covil Dourado", stats = {st("goldMult", 3)}, glyph = "gold"},
	{"Trophy Hunter", "Caçador de Troféus", stats = {st("pocketLoot", 6), st("goldMult", 4)}, glyph = "gold"},
	{"Patient Hunt", "Caça Paciente", stats = {st("time", 3)}, glyph = "time"},
	{"Patient Hunt", "Caça Paciente", stats = {st("time", 3)}, glyph = "time"},
	{"Second Charge", "Segunda Carga", stats = {st("charges", 1), st("pocketLoot", 3)}, glyph = "key"},
	{"Keyfinder", "Achador de Chaves", stats = {st("keyChance", 3)}, glyph = "key"},
	{"Lone Hunt", "Caçada Solitária", keystone = "lone_hunt", glyph = "ks_ember",
		text = {"Your pocket bosses are fought alone. Their loot +50%.",
			"Seus chefes de bolsão são enfrentados sozinho. O saque deles +50%."}},
	{"Pack Hunt", "Caçada em Bando", keystone = "pack_hunt", glyph = "ks_crown",
		text = {"Your party spends one charge for all. Pocket loot -30%.",
			"Seu grupo gasta uma carga só para todos. Saque do bolsão -30%."}}
})

-- ------------------------------------------------------------------ the junctions (ids 601-605)
-- Between a branch and the next one clockwise: linked from the next-side notable (8) of the one and the previous-side
-- notable (5) of the other, it counts in both regions (docs/ENDGAME_ATLAS.md 2.3). `pinnacle` names the Pinnacle boss
-- (pinnacle_config.lua bosses[].key) that sits at the junction (2.4): its fragments are to drop at the deep sites of the
-- two regions once the regions take the atlas (open work). The Pockets - Rifts junction has none: the Greater Rift is
-- at the deep end of the Rift branch.
local JUNCTIONS = {
	{name = "Shattered Crossing", pt = "Travessia Partida", stats = {st("elite", 6), st("keyChance", 3)}, glyph = "elite",
		pinnacle = "malgrath"},
	{name = "Ember Stair", pt = "Escada das Brasas", stats = {st("modReward", 4), st("time", 4)}, glyph = "time",
		pinnacle = "vhoss"},
	{name = "Ashen Landing", pt = "Patamar de Cinzas", stats = {st("density", 5), st("goldMult", 4)}, glyph = "density",
		pinnacle = "talath"},
	{name = "Warden's Gate", pt = "Portão do Guardião", stats = {st("elite", 6), st("goldMult", 4)}, glyph = "gold",
		pinnacle = "varkhul"},
	{name = "Hunter's Rift", pt = "Fenda do Caçador", stats = {st("density", 4), st("keyChance", 3)}, glyph = "key"}
}
for i, j in ipairs(JUNCTIONS) do
	local a = cfg.regions[i]
	local nextIndex = i % #cfg.regions + 1
	local b = cfg.regions[nextIndex]
	local x, y = polar(a.angle + 36, 560)
	cfg.nodes[#cfg.nodes + 1] = {id = 600 + i, kind = "junction", name = j.name, pt = j.pt, x = x, y = y,
		links = {i * 100 + 8, nextIndex * 100 + 5}, stats = j.stats, glyph = j.glyph, regions = {a.key, b.key},
		pinnacle = j.pinnacle}
end

return cfg
