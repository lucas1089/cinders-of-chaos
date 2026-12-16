-- realmwar_config.lua: every number of the Realm War (O864, docs/GUERRA_DOS_REINOS.md; realmwar.lua, realmwar_core.lua;
-- server/README.md "Realm War (O864)"). Plain table, loaded with dofile. No engine calls (server/tests/realmwar_test.lua
-- and server/tools/realm_war_model.py read it). Lua 5.1 / LuaJIT and Lua 5.3.
--
-- OWNER: the owner said "deixe tudo pronto, mas ainda não coloque no live". `enabled` stays false until the owner
-- switches it on: then the window, the hooks, the NPC and the bosses do nothing. Every line marked OWNER below is a
-- proposal of the design (section 14) that waits for the owner's decision.

local UPHEAVAL, AWAKENING = 29856, 29851 -- cheap orbs (pinnacle_config.lua orbs.chaos, mainquest_config.lua)

-- the zones of the Frontier: the Frontier worker's file (O864 phase 2) holds them; this list only numbers them
local F = ChaosRealmFrontierConfig or dofile("data/scripts/chaos/realmwar_frontier_config.lua")
local boxes = {
	broken_bridge = {14340, 16200, 14459, 16287, 7, 7},
	ashen_stair = {14490, 16200, 14601, 16291, 7, 8},
	pale_gate = {14640, 16200, 14763, 16289, 7, 7},
	weeping_field = {14790, 16200, 14917, 16295, 7, 7},
	sundered_heart = {14940, 16200, 15069, 16297, 7, 7},
	ember_choir = {15090, 16200, 15207, 16293, 7, 8},
	fallen_halo = {15240, 16200, 15365, 16291, 7, 7},
	scorched_vigil = {15390, 16200, 15511, 16295, 7, 7},
	last_threshold = {15540, 16200, 15669, 16297, 7, 8}
}
-- the realm boss stands on the centre zone's spawn point nearest the zone's middle (the same in both skins; held by the test)
local bossAt = {sundered_heart = {15005, 16250, 7}}
local bandLevel = {}
for _, b in ipairs(F.bands) do
	bandLevel[b.id] = b.level
end
local zones, zoneTexts = {}, {}
for i, z in ipairs(F.zones) do
	local lvl = bandLevel[z.band] or {1500, 2500}
	zones[i] = {id = i, key = z.id, name = z.name, lvl = {lvl[1], lvl[2]}, boss = z.centre and true or nil, box = boxes[z.id],
		bossAt = bossAt[z.id]}
	zoneTexts[z.name] = z.namePt
end

return {
	enabled = false, -- OWNER: off until the owner turns the war on
	opcode = 158, -- ChaosOpcodes.realmWar (client game_realmwar)
	requestMs = 400, -- per player, between two window requests
	staffGroup = 4, -- /realmwar
	-- player storages (chaos_constants.lua Chaos.storage.realmWar): +0 week key last synced, +1 supported zone,
	-- +2 multi-client flag of the last gain
	storage = 7103210,
	tables = {side = "chaos_realmwar_side", points = "chaos_realmwar_points", zones = "chaos_realmwar_zones",
		weeks = "chaos_realmwar_weeks"},

	-- ================================================================== who takes part
	minLevel = 1500, -- OWNER: design section 4 proposes 1500 (question 2)
	accountWide = true, -- OWNER: one side for every character of the account (question 3); false = per character
	seasonCharactersOwnSide = true, -- a season character (ChaosSeason realm > 0) picks its own side, kept per realm
	testersCount = false, -- tester bots never count in the public score, the active count or a top list

	-- OWNER: the names (question 5). English is the key; pt-BR in `ptBR` below
	names = {war = "Realm War", frontier = "Frontier", field = "Frontier Field"},
	sides = {
		sky = {name = "Heaven", sign = 1, boss = "Fallen Seraph", color = "#f2d16b"},
		hell = {name = "Hell", sign = -1, boss = "Lord of the Pit", color = "#d9442b"}
	},
	sideOrder = {"sky", "hell"},

	-- side change: once per war season, paid in Conquest Tokens when it applies at the week turn (Monday 06:00). The
	-- points of the running week stay with the old side
	change = {tokens = 300, perSeason = 1},

	-- ================================================================== the week (Brasilia time: the server clock, O439)
	dayHour = 6, -- the war day and week start at this hour; the week on Monday (the bounty board and factions rule)
	freezeHours = 8, -- the score freezes this many hours before the week turn: Sunday 22:00
	-- war seasons: blocks of `seasonWeeks` weeks counted from the Monday `epoch` (YYYYMMDD, a Monday)
	epoch = 20261207,
	seasonWeeks = 12,

	-- ================================================================== the Frontier (design section 6)
	-- The 9 zones (id 1..9 in the order of realmwar_frontier_config.lua, west to east) are built below from that file:
	-- key, name, namePt, level band, centre (the realm boss zone). Not written twice here. box = {x1, y1, x2, y2, zFrom,
	-- zTo}: the zone's place on the map (`boxes`, held equal to server/tools/areaplan/realm_frontier/manifest.json by
	-- realm_war_model_test.py); a kill inside it is a Frontier kill. The zones are on the map only after the install step
	-- realmfrontier (Realm War on); before that no kill falls inside a box.
	zones = zones,
	defaultSupport = 5, -- the zone the points from outside the Frontier go to until the player picks one (the centre)
	boxes = boxes,

	-- the control bar: -100 (Hell) .. +100 (Heaven), 0 the first week. During the week it moves by the week's zone
	-- points of the two sides, each divided by its active players (the score's size correction, x the loser bonus):
	--   move = gain x (sky - hell) / max(sky + hell, ref), at most maxWeek a week
	-- ref is the zone points of an even week (2 x a typical player's week / 9 zones; realm_war_model.py holds it).
	-- The zone flips when the bar passes +-flipAt; back only when it crosses -+flipAt (hysteresis)
	bar = {min = -100, max = 100, flipAt = 60, gain = 250, maxWeek = 80, ref = 1940, nearFlip = 50},

	-- ================================================================== points (design section 7)
	-- Every point goes through ChaosRealmWarCore.gain. kill: per Frontier monster by tier (elite = rare, legendary,
	-- boss). The content sources pay lo .. hi by the content's own level (linear from `from` to `to`, flat beyond).
	-- The design proposed 20-80 for every content; the model (section 12) asks that an hour of each pays about the same,
	-- so each range follows how long a run of that content takes (realm_war_model.py --check holds it)
	points = {
		kill = {normal = 1, magic = 1, rare = 5, legendary = 5, boss = 5},
		-- design 20-80: rift tier 10-15 (a run 5-9 minutes); greater tier 1-47 above 15 (20 minutes); Ember Descent
		-- depth 1-12 (20 minutes); waystone tier XVI-XXV (10-16 minutes)
		rift = {lo = 60, hi = 130, from = 10, to = 15},
		greater = {lo = 280, hi = 400, from = 1, to = 47},
		descent = {lo = 80, hi = 300, from = 1, to = 12},
		waystone = {lo = 140, hi = 220, from = 16, to = 25},
		pinnacle = 150,
		invasion = 60, -- x the player's share of the defence (0..1)
		realmBoss = 400, -- each of the first `boss.fullShares` participants; more share 400 x fullShares
		contract = 120,
		field = 200 -- a Frontier Field win
	},
	minContentLevel = 1500, -- a content source counts only for characters at the war level
	-- daily falloff of the activity points per character and war day (contracts and field wins are exempt)
	daily = {bands = {{upTo = 1200, mult = 1.0}, {upTo = 2400, mult = 0.5}, {mult = 0.2}}},
	weekCap = 9000, -- per character and week, every source together (contracts and field wins are outside it)
	fieldWinsPerWeek = 3, -- Frontier Field wins that count per character and week
	multiClientPoints = false, -- a multi-client character earns contract points only (factions rule)
	loserBonus = 0.10, -- the side that lost last week scores x(1 + this) the next week; never stacks

	-- ================================================================== weekly contracts (3 a week, per character)
	-- deterministic by (character, week, slot); zone points, no falloff
	contracts = {
		perWeek = 3,
		kinds = {{"kill", 50}, {"source", 35}, {"boss", 15}},
		kill = {count = {250, 400}, step = 10},
		source = {count = {3, 6}, list = {"rift", "greater", "descent", "waystone"}},
		boss = {count = 1}
	},

	-- ================================================================== realm bosses (design section 8)
	-- The boss of the side that is LOSING the zone (the bar's other sign) stands in each zone with `boss = true`. The
	-- winning side must kill it to keep its lead: while it lives, the zone gets `holdPerHour` points an hour for the
	-- boss's side (into the bar only, not the score). Respawn every respawnHours after a kill. Fight size: a pinnacle
	-- boss for five (realm_war_model.py checks the health against pinnacle_config.lua).
	-- The third boss (owner 2026-12-05 "coloca o anjo como terceiro boss da guerra"): while the zone's bar is within
	-- `chaos.within` of 0 (no side leads by more), the Chaos Angel, half Heaven half Hell, stands instead of either side's
	-- boss. It holds the zone for no one (no hold points); its kill pays every participant for their own side, so a tied
	-- zone is decided by who kills it.
	boss = {
		respawnHours = 6, holdPerHour = 60, fullShares = 5, level = 2000,
		monsters = {sky = "Fallen Seraph", hell = "Lord of the Pit", chaos = "Chaos Angel"},
		chaos = {within = 10},
		-- where it stands: the zone's bossAt (above, a spawn point of the zone in both skins), else the box's centre
	},

	-- ================================================================== rewards (design section 9)
	-- qualify = the weekly points a character needs for a chest. The winner's buff lasts the next week. Chest gold is
	-- goldHours x the hunting gold an hour of the character's level (hunt_gold_config.lua); tokens are Conquest Tokens
	-- (ChaosConquest.grantGuid); orbs are cheap ones.
	rewards = {
		qualify = 800,
		buff = {xp = 0.05, loot = 0.05}, -- OWNER: +5% experience and loot (question 4)
		victory = {tokens = 60, goldHours = 1.0, orbs = {{UPHEAVAL, 3}, {AWAKENING, 2}}},
		consolation = {tokens = 30, goldHours = 0.5, orbs = {{UPHEAVAL, 1}, {AWAKENING, 1}}},
		-- season: title and wings of the side that won most weeks, for who qualified at least half the weeks; a frame by
		-- the share of weeks qualified, for both sides
		season = {
			titleShare = 0.5,
			titles = {sky = "Herald of Heaven", hell = "Herald of Hell"},
			wings = {sky = "sky", hell = "hell"}, -- the side whose wings the season gives (exclusives below)
			frames = {{share = 0.75, key = "gold"}, {share = 0.5, key = "silver"}, {share = 0.25, key = "bronze"}},
			-- O864 phase 5, existing art only (no new sprite): the wings are exclusives of exclusives_config.lua with source
			-- "realmwar" (wings.xml ids 129 / 130 on the pair 33 looks 2402 Dawn Seraph and 2396 Burning Chain), unlocked for the
			-- account at the season's end; the portrait frame is a name plate frame of nameplate_core.lua N.FRAMES worn with a
			-- season title (ChaosTitles source "realmwar"): the side's title when earned, else the frame's own title
			exclusives = {sky = "rw_wings_heaven", hell = "rw_wings_hell"},
			plates = {gold = "gold", silver = "ashen", bronze = "copper"},
			frameTitles = {gold = "Frontier Champion", silver = "Frontier Veteran", bronze = "Frontier Recruit"},
			colors = {sky = "#f2d16b", hell = "#d9442b"}
		},
		topSize = 10
	},

	-- ================================================================== the Frontier Field (design section 10)
	-- a battleground match counts as a Frontier Field match when it is at least minSize a team and each team is all of
	-- one war side (battleground.lua finish calls ChaosRealmWar.onFieldMatch)
	-- The Field queue (O864 phase 6): Adventure > Battleground, mode "field" (battleground.lua join with mode "field", or the
	-- Realm War window's `field` action): only characters of the war level with a side, matched `size` against `size` by
	-- side (battleground_core.lua K.findFieldMatches; whole parties of one side, oldest first). The match itself is the
	-- battleground's: the PvP heal rule and the half rule of the spell upgrades as it already applies them
	field = {minSize = 10, size = 10},

	-- ================================================================== the side NPC
	-- towns = the town ids whose temple gets the NPC (OWNER: design section 4 puts one in each realm temple; the realms are
	-- not on the live map yet, so the main city's temple until the Frontier is placed)
	npc = {name = "Herald of the Frontier", range = 6, towns = {1}, offsets = {{6, -2}, {-6, 2}, {6, 2}, {-6, -2}}},

	-- ================================================================== the client
	barsSeconds = 300, -- the particle layer's bar push to players in a Frontier zone or with the window open
	flushSeconds = 60,

	-- ================================================================== the model (realm_war_model.py; inputs only)
	-- Documented inputs of section 12. The rest comes from the files they name (gold_faucets_balance_config.lua:
	-- huntKills, rift, descent, invasion; pinnacle_config.lua: the boss health).
	model = {
		levels = {1500, 2000, 2500},
		eliteShare = 0.05, -- rare + legendary share of a hunt's kills (monster_tiers.lua rates at the top)
		frontierKills = 0.9, -- a Frontier zone against a hunt's kills an hour (walk between packs, the zone's size)
		riftTier = 15, riftRunSeconds = 370, riftAround = 180, -- greater_rift_model.py: the tier 15 clear at 1500
		waystoneSeconds = {{1500, 900}, {2000, 780}, {2500, 720}}, -- waystone_endgame_balance_config.lua clearSeconds band + 180 around
		waystoneTier = {{1500, 18}, {2000, 22}, {2500, 25}},
		pinnacleSeconds = 600, -- the 420 s solo fight and 180 s around (pinnacle_balance_config.lua), the fragments ignored: an upper bound
		invasionShare = 0.5, -- a typical defender's share
		fieldSeconds = 1200, -- a Frontier Field match (battleground_config.lua) and the queue
		fieldWinRate = 0.5,
		bossFightSeconds = 300, -- a realm boss for five (pinnacle size)
		maxRatio = 1.5, -- no source above this x the mean of the others
		typicalHoursWeek = 10, -- a typical war player's week; split in 7 equal days
		typicalSplit = 0.6, -- the leading side's share of a contested zone's points in a typical week
		weekMove = {30, 70}, -- a typical week moves a zone this many bar points
		nightShare = 1 / 7, -- one night of one side alone must not flip a zone
		sim = {players = 100, weeks = 600, seed = 864, splits = {0.3, 0.4, 0.5, 0.6, 0.7}, small = {0.35, 0.65},
			active = 0.85, hoursSigma = 0.6},
		chestGoldShare = 0.15, -- the victory chest gold at most this share of a typical week's hunting gold
		chestTokensDays = 0.5 -- the victory chest tokens at most this x the rift_clear daily token cap
	},

	-- ================================================================== pt-BR texts (merged into ChaosI18n at load)
	ptBR = (function(t)
		for en, pt in pairs(zoneTexts) do
			t[en] = t[en] or pt
		end
		return t
	end)({
		["Realm War"] = "Guerra dos Reinos",
		["The Frontier is quiet for now."] = "A Fronteira está quieta por enquanto.",
		-- the Herald of the Frontier (its XML lines and its answer, realmwar_herald.lua; O1037)
		["Heaven or Hell, |PLAYERNAME|? The Frontier burns either way. Ask me about the {war} or a {side}."] =
			"Céu ou Inferno, |PLAYERNAME|? A Fronteira queima de um jeito ou de outro. Pergunte sobre a {guerra} ou um {lado}.",
		["The Frontier waits, |PLAYERNAME|."] = "A Fronteira espera, |PLAYERNAME|.",
		["Choose before the Frontier chooses for you."] = "Escolha antes que a Fronteira escolha por você.",
		["Every hunt, every rift, every fallen boss counts for your side. Choose it in the war window."] =
			"Toda caçada, toda Rift, todo chefe derrotado conta para o seu lado. Escolha-o na janela da guerra.",
		["Frontier"] = "Fronteira",
		["Frontier Field"] = "Campo da Fronteira",
		["Heaven"] = "Céu",
		["Hell"] = "Inferno",
		["Fallen Seraph"] = "Serafim Caído",
		["Lord of the Pit"] = "Senhor do Poço",
		["Chaos Angel"] = "Anjo do Caos",
		["Herald of Heaven"] = "Arauto do Céu",
		["Herald of Hell"] = "Arauto do Inferno",
		["The Realm War opens at level %d."] = "A Guerra dos Reinos abre no nível %d.",
		["You fight for %s."] = "Você luta pelo %s.",
		["Your account already fights for %s."] = "Sua conta já luta pelo %s.",
		["Confirm the change of side."] = "Confirme a troca de lado.",
		["You change sides once a season."] = "Você troca de lado uma vez por temporada.",
		["A side change costs %d Conquest Tokens."] = "A troca de lado custa %d Conquest Tokens.",
		["You join %s at the next week turn (Monday 06:00) for %d Conquest Tokens."] =
			"Você passa para o %s na virada da semana (segunda às 06:00) por %d Conquest Tokens.",
		["The side change was cancelled."] = "A troca de lado foi cancelada.",
		["Your side change failed: %d Conquest Tokens were missing."] =
			"Sua troca de lado falhou: faltaram %d Conquest Tokens.",
		["You now fight for %s (%d Conquest Tokens)."] = "Agora você luta pelo %s (%d Conquest Tokens).",
		["Choose a side first."] = "Escolha um lado primeiro.",
		["Your points from outside the Frontier go to %s."] = "Seus pontos de fora da Fronteira vão para %s.",
		["Nothing to claim."] = "Nada para resgatar.",
		["Realm War chest: %s."] = "Baú da Guerra dos Reinos: %s.",
		["%d Conquest Tokens"] = "%d Conquest Tokens",
		["%s gold"] = "%s de ouro",
		["Slay %d monsters in %s"] = "Mate %d monstros em %s",
		["Finish %d %s for %s"] = "Conclua %d %s para %s",
		["Take part in a realm boss kill in %s"] = "Participe da morte de um chefe de reino em %s",
		["rifts"] = "rifts",
		["Greater Rifts"] = "Greater Rifts",
		["Ember Descents"] = "Ember Descents",
		["waystones of tier XVI or more"] = "waystones de tier XVI ou mais",
		["Realm War contract done: +%d points for %s."] = "Contrato da Guerra dos Reinos concluído: +%d pontos para %s.",
		["%s is one step from %s."] = "%s está a um passo do %s.",
		["%s now belongs to %s."] = "%s agora pertence ao %s.",
		["%s rose in %s."] = "%s surgiu em %s.",
		["%s fell in %s: +%d points for %s."] = "%s caiu em %s: +%d pontos para %s.",
		["%s wins the week of the Realm War."] = "O %s vence a semana da Guerra dos Reinos.",
		["The week of the Realm War ends in a draw."] = "A semana da Guerra dos Reinos termina empatada.",
		["the level"] = "o nível",
		["once a season"] = "uma vez por temporada",
		["not enough Conquest Tokens"] = "Conquest Tokens insuficientes",
		["no side yet"] = "ainda sem lado",
		["Frontier Champion"] = "Campeão da Fronteira",
		["Frontier Veteran"] = "Veterano da Fronteira",
		["Frontier Recruit"] = "Recruta da Fronteira",
		["Realm War season: %s unlocked for your account."] = "Temporada da Guerra dos Reinos: %s liberado para sua conta."
	}),
	-- the zone owner file of the Frontier swap (realmwar_frontier_config.lua stateFile): written at the week turn
	frontierStateFile = F.stateFile
}
