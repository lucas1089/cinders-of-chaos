-- Sendas Errantes / Wandering Paths (O964, owner design 2026-12-11; wandering_paths.lua, wandering_paths_core.lua; client
-- game_wanderingpaths; server/README.md "Sendas Errantes (O964)"): every number. Plain table, loaded with
--     ChaosWanderingPathsConfig = dofile("data/scripts/chaos/wandering_paths_config.lua")
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible. No engine calls.
--
-- The Pathwarden ("Guia das Sendas" in pt-BR) rolls a path: a random endgame hunt (hunt level 400+) within
-- `window` of the character's level, with 1-3 modifiers. The modifiers are the 25 of the waystones
-- (waystone_mods_config.lua) and 9 of the rifts adapted to an open hunt: Swarm, Teeming, Warbands, Single Brood
-- (prefixes), Frayed Wards, Waning Veil (suffixes; Waning: the path closes sooner) and the boons Gilded Trail, Sealed
-- Coffer and Echoing Spoils (no side, shown in gold on the HUD; only from a roll or the dearest gold option, never free).
-- Twin Guardians, Wrathful Guardian and Fragile stay out (an open hunt has no guardian and no shared lives).
-- Every modifier is copied by key from rift_config.lua mods, as waystone_mods_config.lua does, so it does here what it
-- does in a rift or a waystone map (rift_core.lua R.effects, R.monsterHit, R.monsterTaken).
local rift = dofile("data/scripts/chaos/rift_config.lua")

local PREFIX = {"vitality", "brutality", "haste", "elites", "reflection", "warding", "keen", "ironhide", "festering",
	"spiteglass", "emberbrand", "frostbrand", "stormbrand", "cinder", "breach", "dread",
	-- rift-only, adapted to an open hunt
	"swarm", "teeming", "warband", "brood"}
local SUFFIX = {"withering", "parched", "blight", "searing", "flaying", "sapping", "scorched", "rimefloor", "veilstorm",
	-- rift-only, adapted to an open hunt
	"frayed", "waning"}
local BOON = {"gilded", "coffer", "echo"}
-- texts that name the rift (an open hunt has no guardian and no rift)
local TEXT = {
	dread = "Magic, rare and legendary monsters have +%d%% health and damage",
	waning = "The path closes %d%% sooner",
	swarm = "Each kill: %d x 25%% chance of one more monster",
	teeming = "+%d%% chance of a new pack at a kill",
	warband = "%d%% chance a kill calls a rare warband",
	brood = "The monsters that come are of the hunt's strongest kind",
	gilded = "%d%% chance of a fleeing Treasure Goblin",
	coffer = "%d%% chance of a guarded coffer"
}

local function copy(t)
	local out = {}
	for k, v in pairs(t) do
		out[k] = type(v) == "table" and copy(v) or v
	end
	return out
end

local mods = {}
for _, list in ipairs({{PREFIX, "prefix"}, {SUFFIX, "suffix"}, {BOON, nil}}) do
	for _, key in ipairs(list[1]) do
		for _, m in ipairs(rift.mods) do
			if m.key == key then
				local d = copy(m)
				d.side = list[2]
				d.text = TEXT[key] or d.text
				if not list[2] then
					d.boon = true
				end
				mods[#mods + 1] = d
			end
		end
	end
end

-- world places (O969, data/lib/chaos_place.lua; server/README.md "World places (phase 3)"): place("name", old) is the
-- generated world's position of that place when one is installed, else the old value itself
local place = ChaosPlace and ChaosPlace.place
if not place then
	for _, f in ipairs({"data/lib/chaos_place.lua", "server/data/lib/chaos_place.lua"}) do
		local ok, P = pcall(dofile, f)
		if ok and type(P) == "table" and P.place then
			place = P.place
			break
		end
	end
	place = place or function(_, p) return p end
end
return {
	-- OFF on live (owner 2026-12-11 "teste elas primeiro"): the guide is not placed, every request answers "The paths are closed
	-- for now." The live tester run turns it on in its server copy only (tools/ci/live_switches.py `wanderingpaths`,
	-- .github/workflows/live-testers.yml switch_on) and plays it with the closed check `wandering_paths` of tester_checks.py
	enabled = false,

	-- extended opcode (ChaosOpcodes.wanderingPaths in chaos_constants.lua; README "Opcode collision check"), client
	-- game_wanderingpaths. JSON {action, data}.
	opcode = 100,
	-- player storages 7101010 - 7101019 (Chaos.storage.wanderingPaths): +0 the os.time the active path ends (0 none),
	-- +1 the seed of the offered path, +2 the os.time the offer lapses, +3 the level it was rolled at, +4 the gold options
	-- bought (bits: 1 raise, 2 one more modifier, 4 harder tier), +5 the rerolls bought, +6 1 while the offer was entered,
	-- +7 paths walked, +8 .. +9 free
	storage = {base = 7101010, last = 7101019, active = 7101010, seed = 7101011, offerUntil = 7101012, level = 7101013,
		bits = 7101014, rerolls = 7101015, entered = 7101016, walked = 7101017},

	-- the gold sink name of metrics_config.lua goldSinks (Chaos.pay)
	sink = "wandering_paths",

	-- the NPC. On a generated campaign world (data/world/chaos_world.json, then <id>-campaign.json or the manifest's
	-- campaign) the spot of `npcs` kind `campaignKind` (the plaza of Ostenvale); on the base map ChaosNpcPlace finds a free
	-- tile within `radius` of `hubAnchor` (the carpet walk between the two rows of stalls of Cinderhold's hub, next to the
	-- endgame NPCs of npc_booths_config.lua). Files installed by server/tools/install_wandering_paths.py.
	npc = {name = "Pathwarden", campaignKind = "wandering_paths", hubAnchor = place("npc.wandering_paths", {x = 31648, y = 32233, z = 7}), radius = 3,
		talkRange = 4},

	-- who may roll: the character level; the hunts: a hunt level (the middle of its band) of at least minHuntLevel
	minLevel = 400,
	minHuntLevel = 400,
	-- the hunt's level within this share of the character's level (-15% .. +15%); widened by widenStep a side, up to
	-- widenMax times, when no hunt is in it; the nearest hunt otherwise
	window = {0.85, 1.15},
	widenStep = 0.05, widenMax = 4,

	-- the path: minutes it lasts (Waning cuts it), minutes an offer stays before the Pathwarden rolls a new one, seconds a
	-- member may be out of the hunt (a Town Portal, a teleport) before the path ends for that member
	minutes = 30,
	offerMinutes = 20,
	leaveSeconds = 20,
	-- the hunt's area: the hunt's own box when the data has one (campaign zones), else this many tiles round its arrival
	-- tile on its floor and `floors` floors up and down
	area = {radius = 60, floors = 2},
	-- O971: a hunt is offered only when its area holds at least minSpawns monsters of the map's spawn file whose monster
	-- type is loaded (P.spawnCounts at startup; the console names every hunt left out). spawnFile nil: the map's own,
	-- data/world/<mapName>-spawn.xml. No spawn file read: no hunt is offered
	minSpawns = 10,
	spawnFile = nil,
	tickMs = 1000,

	-- party: the leader rolls and pays; members of the leader's party within joinRange tiles of the leader, of at least
	-- minLevel and in no other path join when the leader enters
	joinRange = 6,

	-- the modifier tier of a path (I-V windows of modTiers, as a waystone tier): 1 + (level - tierFrom) / perTier, 1..maxTier
	tierFrom = 400, perTier = 150, maxTier = 15,
	-- how many modifiers a roll gives {count, weight}; at most maxMods with the gold option, prefix / suffix room
	modCount = {{1, 50}, {2, 35}, {3, 15}},
	maxMods = 4,
	room = {prefix = 3, suffix = 2, boon = 1},

	mods = mods,

	-- caps of the summed bonuses (percent). Lower than a waystone's (120 / 110 / 80): a path is an open hunt with the
	-- hunt's own corpse gold, so the quantity bonus is a gold faucet (tools/wandering_paths_model.py holds it under the
	-- gold faucets limit). Echoing Spoils counts inside the quantity cap. No raise by tier IV / V.
	bonusCap = {quantity = 25, rarity = 60, experience = 50},
	modTiers = {names = rift.modTiers.names, window = rift.modTiers.window},

	-- gold options before entering (a gold sink), priced in minutes of hunt_gold_config.lua `hunting` at the
	-- character's level (rounded to `round`). Dearer = harder = more reward (tools/wandering_paths_model.py --check):
	--   raise   the hunt band shifts up by `shift` of the level (a new hunt in it; modifiers kept)
	--   addmod  one more modifier (never a boon), up to maxMods
	--   harder  every modifier's value x valueMult (at most capMult x the top of its range; `skip` keys keep theirs:
	--           Waning would close the path at once) and a boon roll of boonChance percent: the dearest option, the
	--           only bought way to a boon
	--   reroll  a new path (hunt and modifiers; bought options kept); x `grow` each time, at most `max` an offer
	options = {
		raise = {minutes = 7, shift = 0.05, bit = 1},
		addmod = {minutes = 11, bit = 2},
		harder = {minutes = 16, valueMult = 2, capMult = 2, capTop = {blight = true, scorched = true, rimefloor = true, veilstorm = true}, skip = {waning = true}, boonChance = 100, bit = 4},
		reroll = {minutes = 3, grow = 1.5, max = 5}
	},
	round = 100,

	-- the open hunt's version of the rift-only modifiers. A kill of a path member in the area may call more monsters
	-- (copies of the slain kind; Single Brood: of the hunt's strongest kind seen this path), at most maxAlive alive a path:
	--   swarm    each point is perPoint percent of one more (5 points: 1 + 25% of a second)
	--   teeming  value percent chance of a new pack of packSize
	--   warband  value percent chance of a rare warband of warbandSize (ChaosApplyTier "rare")
	extras = {perPoint = 25, packSize = 2, warbandSize = 2, maxAlive = 30, spread = 2, delayMs = 600},
	-- the boons: the goblin and the coffer come once a path at most, after a kill count rolled in atKills
	gilded = {atKills = {40, 160}},
	-- Sealed Coffer: a coffer (the rift's item) on a free tile next to the killer, with goldMinutes of the curve at the
	-- path's level in coins, and a guard of `guards` magic monsters of the slain kind
	coffer = {atKills = {60, 220}, goldMinutes = 8, itemId = 32312, fallbackId = 12664, guards = 3},

	-- the effects' own numbers (rift_config.lua blocks, the same as a waystone's)
	brands = rift.brands,
	keen = rift.keen,
	festering = rift.festering,
	cinder = rift.cinder,
	breach = {count = 2, delayMs = 800, spread = 2, maxAlive = 30},
	ground = rift.ground,
	veilstorm = rift.veilstorm,
	-- Elites: the chance a monster that meets a path member comes as magic (else rare)
	elites = {base = 8, rareShare = 30,
		-- O979, the elite mix of the hit budget (P.eliteMix): the rank damage of a magic and a rare monster (monster_tiers.lua
		-- ChaosTiers magic / rare damage; tests/wandering_paths_test.lua holds them equal), the hunt's own share of ranked
		-- monsters (monster_tiers.lua spawnChance 600 + 150 + 25 of 10000) and their mean rank damage
		rankDamage = {magic = 1.30, rare = 1.50}, natural = 0.0775, naturalDamage = 1.35},
	-- one hit of a path's monster (its elites too) on a member of that path takes at most `share` x the member's pool: a source
	-- "paths" of ChaosHitCap (hitcap_core.lua, the events of rift.lua RF.capLast). The hunt cap (hunt_hitcap_config.lua) leaves
	-- the elite ranks and unpaced monsters out, and a path multiplies the hits (Brutality, Dread, harder): live tester run of
	-- 2026-12-11, a level 1000 Mystic with 8,092 health died to one hit of 10,311 (127 %) of a path's Elite Ice Dragon. 0.60:
	-- the share of the rift guardian, the Nemesis and the hunt cap
	hitCap = {enabled = true, share = 0.60},
	-- O979 (live run 6, 2026-12-11): a level 984-1000 Mystic died three times in a path at 1.0-1.2 x its level: 27 hits for
	-- 155 % in 5 s, a capped hit of 60 % (90 % before the cap). The damage modifiers multiply (Brutality, brands, Keen Fangs,
	-- hexes, Festering), Dread hits every elite of an open hunt and Elites makes more of them, and Blighted Mending cuts the
	-- healing: the worst stack pressed 4.7 x the plain hunt (harder 7.6 x). `pressure`: the most a path's pack hits against a
	-- member's healing, over the plain hunt (P.pressure); above it the monsters' damage multiplier is cut to fit. The model holds
	-- the median class alive in the worst plain stack (wandering_paths_model.py --check, the survival table)
	hitBudget = {pressure = 1.5}
}
