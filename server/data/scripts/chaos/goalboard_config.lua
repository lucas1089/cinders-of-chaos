-- Goal Board (O876; goalboard.lua, goalboard_core.lua, client game_goalboard; server/README.md "Goal Board (O876)"): every number
-- and text. Plain data, no engine calls (tests/goalboard_test.lua reads it). Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- The board shows the character's next 3-5 concrete goals, worked out from what the character holds now: the next system
-- the level unlocks, the pinnacle fragments of the open bosses (and an Uber sigil), the Greater Rift best tier and the next,
-- the highest waystone tier cleared and the next, the item set pieces still missing for the next set bonus, the level cap.
-- A goal is never invented: a source that has no data (a system off, a character below it) gives no row.
local function T(en, pt)
	return {en = en, pt = pt}
end

return {
	enabled = true,
	opcode = 128, -- ChaosOpcodes.goalBoard (chaos_constants.lua; server/README.md "Opcode collision check")
	min = 3, -- rows shown at least when that many sources have one (fewer exist: fewer rows, never a filler)
	max = 5, -- rows at most
	requestMs = 1500, -- `open` / `refresh` per player (ChaosRateLimit)
	levelCap = 2500, -- the player's level cap (O672)

	-- the weight of a source in the order: a higher weight comes first among goals of the same closeness. The score of a goal is
	-- weight + 40 x progress (0..1): a goal nearly done climbs over a heavier one that has barely started.
	weights = {pinnacle = 60, uber = 70, greater = 50, waystone = 45, sets = 40, unlock = 55, level = 20},

	-- where a row's button goes: the English entry of the client's top menu (client_chaos_topbar ChaosTopBar.run)
	where = {pinnacle = "Rifts", uber = "Rifts", greater = "Rifts", waystone = "Waystone Atlas", sets = "Inventory",
		unlock = "Next Goals", level = "Next Goals"},

	-- texts: {en, pt} pairs, %s / %d filled by the core in that order
	texts = {
		title = T("Goal Board", "Quadro de metas"),
		none = T("No goal to show yet: level up and the board fills.", "Nenhuma meta ainda: suba de nível e o quadro se enche."),
		unlock = T("Reach level %d: %s", "Alcance o nível %d: %s"),
		unlockWhy = T("%d levels to go.", "Faltam %d níveis."),
		pinnacle = T("Fragments of %s: %d of 4 kinds", "Fragmentos de %s: %d de 4 tipos"),
		pinnacleWhy = T("Missing: %s.", "Faltam: %s."),
		pinnacleReady = T("Open %s at the Keeper of the Pinnacle", "Abra %s no Guardião do Pináculo"),
		pinnacleReadyWhy = T("You hold a whole set.", "Você tem um conjunto inteiro."),
		pinnacleNext = T("Reach level %d: %s opens", "Alcance o nível %d: %s abre"),
		pinnacleNextWhy = T("The first pinnacle boss opens with fragments from the top content.",
			"O primeiro chefe do Pináculo abre com fragmentos do conteúdo de topo."),
		uber = T("Face Uber %s", "Enfrente %s Uber"),
		uberWhy = T("You hold %d Uber sigil(s) of it.", "Você tem %d selo(s) Uber dele."),
		greater = T("Seal Greater Rift tier %d", "Sele a Grande Fenda nível %d"),
		greaterWhy = T("Your best this season: tier %d.", "Seu melhor nesta temporada: nível %d."),
		greaterFirst = T("Seal your first Greater Rift (tier %d)", "Sele sua primeira Grande Fenda (nível %d)"),
		greaterFirstWhy = T("A sealed rift of tier 15 opens the Greater Rift.", "Uma fenda de nível 15 selada abre a Grande Fenda."),
		waystone = T("Clear a waystone map of tier %d", "Complete um mapa de pedra-guia do nível %d"),
		waystoneWhy = T("Highest tier cleared: %d of %d.", "Maior nível completado: %d de %d."),
		waystoneFirst = T("Clear your first waystone map", "Complete seu primeiro mapa de pedra-guia"),
		waystoneFirstWhy = T("Waystone maps open at level %d.", "Os mapas de pedra-guia abrem no nível %d."),
		sets = T("%s: %d of %d pieces", "%s: %d de %d peças"),
		setsWhy = T("%d more for the next bonus.", "Mais %d para o próximo bônus."),
		level = T("Reach level %d", "Alcance o nível %d"),
		levelWhy = T("The cap is level %d.", "O limite é o nível %d."),
		kinds = {T("kind 1", "tipo 1"), T("kind 2", "tipo 2"), T("kind 3", "tipo 3"), T("the keystone", "a pedra-chave")}
	},

	-- the waystone maps: tiers cleared from the waystone atlas (waystone_atlas_config.lua tiers), opened at this level
	waystone = {tiers = 15, fromLevel = 1100},
	-- the next level milestone (only when nothing else fills the board): the next multiple of `step` under the cap
	level = {step = 100}
}
