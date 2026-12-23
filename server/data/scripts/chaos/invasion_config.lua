-- Invasions and world events (invasion.lua, worldevents.lua, pure logic invasion_core.lua). Returned as a table,
-- loaded as Chaos.invasionConfig. Plain data only: the Wandering Merchant NPC script reads it too (its own Lua state).
-- Server local time. See server/README.md "Invasions and world events". Lua 5.1 / LuaJIT compatible.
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
	enabled = true, -- the automatic schedule and the random daily invasion (the staff commands work either way)

	-- ======================================================================= when
	-- weekdays: 1 = Sunday .. 7 = Saturday (nil = every day). area / faction: a key below or "random"
	-- (the random pick depends only on the start time, so the warnings and the calendar name the real one).
	-- Owner 2026-12-23: events start on the full hour, at least 1 hour apart (tools/forge/calendar_test.py holds it for every
	-- event of the server). World boss 03/09/15/21:00; 18:00 is the Ancestral Egg's, 20:00 the parade's, Saturday 19:00 and
	-- 22:00 the weekend boss's and the guild siege's.
	schedule = {
		{weekdays = {4}, hour = 19, minute = 0, area = "random", faction = "random"}, -- Wednesday evening
		{weekdays = {1}, hour = 19, minute = 0, area = "random", faction = "random"} -- Sunday evening
	},
	-- one surprise invasion on `chance` percent of the days, on one of `hours`, never on
	-- `skipWeekdays` (Saturday: both hours are taken), at least minGapMinutes away from a scheduled one. Decided by the date alone,
	-- so a restart does not roll again. Not shown in the calendar; announced 30 / 10 / 1 minutes before like the others.
	random = {chance = 35, hours = {19, 22}, skipWeekdays = {7}, minGapMinutes = 60, salt = 7919},
	-- O393 (owner 2026-11-03): an automatic start (schedule or random) goes ahead only with at least minOnline players
	-- online of minLevel or more (else the horde turns back, announced) and cooldownMinutes after the last invasion
	-- ended (else it is skipped, and so are its warnings). The /invasion staff commands ignore both. Memory only: a
	-- restart forgets the last end.
	gate = {minOnline = 3, cooldownMinutes = 120},
	warnMinutes = {30, 10, 1},
	calendarName = "Invasion",
	calendarColors = {"#c8402a", "#6a1a10"},

	-- ======================================================================= the fight
	timeLimitMinutes = 20, -- from the start to the end of the last wave and the boss
	firstWaveSeconds = 30, -- the start announcement, then the first wave
	hudSeconds = 2, -- HUD refresh to every player online (minLevel)
	hudTop = 3, -- top contributors shown
	minLevel = 30, -- players below see the toasts but not the HUD, and get no reward
	templeRadius = 6, -- invaders never spawn within this many tiles of a temple (Game.getTowns)
	moveMs = 400, -- invader movement step check (each invader steps at most at its own speed)
	waves = {
		count = 5, -- the last one brings the boss
		base = 10, perWave = 4, -- monsters in wave i = (base + perWave x (i - 1)) x player factor
		packSize = {3, 5}, -- a pack arrives together at one edge point
		nextAtLeft = 0.25, -- the next wave comes when this fraction of the current one is left ...
		maxWaveSeconds = 150, -- ... or after this long
		edgeDepth = 3 -- spawn points: the outer 3 rows of the area border (only walkable tiles, never protection
		-- zones, houses, depots, teleports, floor changes or the area's `exclude` rectangles)
	},
	-- defenders online near the area (within playerRadius of it, level >= minLevel) make waves and boss bigger
	players = {perPlayer = 0.15, maxFactor = 3.0, radius = 30},
	-- percent chance per invader {base, + per wave}: wave 5 = magic 26%, rare 10%, legendary 4%
	tiers = {magic = {10, 4}, rare = {2, 2}, legendary = {0, 1}},
	-- invaders are brought to the area level: ratio = area level / monster level, health x ratio^hpExp, damage x
	-- ratio^dmgExp, experience x ratio^xpExp, each clamped [minMult, max*]. rosterLow/High: the faction's monsters
	-- within [0.35, 1.25] x area level are used (at least minTypes, the closest by level)
	-- online (O393): the area level is pulled towards the median level of the players online (minLevel and up) at the
	-- start: level = area x (1 - weight) + median x weight, at least area x minRatio, at most area x maxRatio. That
	-- level is used for the invaders, the boss and the rewards (I.effectiveLevel); weight 0 = the area level only.
	scaling = {hpExp = 1.0, dmgExp = 0.4, xpExp = 0.8, minMult = 0.5, maxHp = 10, maxDmg = 2.5, maxXp = 6,
		rosterLow = 0.35, rosterHigh = 1.25, minTypes = 3,
		online = {weight = 0.5, minRatio = 1.0, maxRatio = 2.0}},
	-- the boss: health = hpPerLevel x area level x player factor; damage scaled like the waves (boss level -> area
	-- level); it gets the legendary tier (modifiers and shader) and the client's boss frame
	boss = {hpPerLevel = 2500, minHealth = 40000, dmgExp = 0.6, minMult = 0.3, maxDmg = 2.5, xpMult = 3, tier = "legendary"},
	-- breach meter (percent): invaders within `radius` of the target point push it up, perInvader per second each
	-- (the boss counts bossWeight), at most maxPerSecond; it falls by decay per second while none is there. 100 = lost.
	breach = {radius = 2, perInvader = 0.25, bossWeight = 4, maxPerSecond = 1.5, decay = 0.25},
	-- the count follows the invaders that can still be fought (beta 2026-10-20: "10 left" after every invader in sight
	-- was slain, no victory, no reward). Every second (invasion_core.lua I.sweep):
	--   gone     the monster no longer exists (removed by another script, a despawn), or it has a master now (a summon,
	--            a tamed or convinced monster): it leaves the count, counted with the slain for the progress
	--   stray    it exists but cannot be reached: on another floor, more than `margin` sqm outside the area, or stuck
	--            (no target, no step) for `stuckSeconds` with no player hit for `idleSeconds`: it is called back to a
	--            free tile near the target (else it leaves the count as gone)
	-- rout: once the warlord is slain the horde breaks. Invaders still alive `routSeconds` later flee and the invasion
	-- is won (rewards as for a full clear); at the time limit a slain warlord is a victory too.
	stragglers = {margin = 8, stuckSeconds = 30, idleSeconds = 30, recallRadius = {2, 6}},
	rout = {seconds = 90},

	-- ======================================================================= rewards (a defended invasion)
	-- score = damage dealt to invaders x damage + healing done to other players inside the area x healing
	--         + kills x kill x the average invader health (so a kill is worth a quarter of a monster)
	--         + minutes present x presence x the average invader health (O393: a 20 minute defence = one invader)
	-- presence counts only while the player stands within presenceMargin tiles of the area and has dealt damage,
	-- healed or killed in the last activeSeconds (anti-AFK: standing there counts nothing). Not only the last hit:
	-- a kill credits both the last hit and the most damage, and the reward is split by share of the total score.
	-- a player needs minPercent % of the total invader health in score to be rewarded
	contribution = {damage = 1.0, healing = 0.6, kill = 0.25, presence = 0.05, activeSeconds = 60, presenceMargin = 10,
		minPercent = 0.2},
	rewards = {
		-- gold to the bank: area level x (goldBase + goldPool x share). O754: 200 / 8000 -> 60 / 200 (a lone defender at level
		-- 1000 earned 8.2M in 20 minutes); a lone defender stays under 1.5x the one gold curve at every level
		goldBase = 60, goldPool = 200,
		base = {{id = 29856, count = 1}}, -- every rewarded player: 1 Orb of Upheaval
		pool = {{id = 29856, count = 20}, {id = 29857, count = 6}}, -- split by share: Orbs of Upheaval, Orbs of Fate
		top = { -- extras for the top 3
			{{id = 29857, count = 3}, {id = 29855, count = 1}},
			{{id = 29857, count = 2}},
			{{id = 29857, count = 1}}
		},
		-- a unique through the Chaos loot layer: chance per 10000 = uniqueChance + share x uniqueShareBonus; first the
		-- loot layer's own roll for the boss (boss tier), else any unique (not boss-only) up to area level + levelSlack
		uniqueChance = 100, uniqueShareBonus = 600, uniqueLevelSlack = 20,
		liberationMult = 0.25, -- clearing an occupied area pays this share of gold and orbs (no unique)
		-- weekly Defender board (leaderboard_config.lua "defender"): base + share x sharePoints per invasion
		defender = {base = 10, sharePoints = 100},
		mcReward = false -- multi-client characters (Chaos.isMultiClient) fight but get no reward
	},
	-- a won invasion: +10% experience for an hour, everywhere ("server") or inside the area only ("area")
	victory = {minutes = 60, xp = 1.10, scope = "server"},
	-- a lost one: the invaders occupy the area. The survivors stop pushing and get hpMult more health, a garrison of
	-- `garrison` rare / legendary invaders joins them at the target; they leave after `minutes` or when all are slain
	-- (the area is liberated: everyone who fought them gets liberationMult of the rewards). While a town is occupied its
	-- NPC shops charge buyMult and pay sellMult (the base ShopModule asks ChaosInvasion.npcPriceFactor; install step
	-- occupiedprices). Hunting areas have no shops.
	occupation = {minutes = 30, garrison = 6, garrisonTiers = {rare = 70, legendary = 30}, hpMult = 1.5,
		buyMult = 1.25, sellMult = 0.75},

	-- ======================================================================= clash (O410): two hordes at once
	-- chance percent of the invasions bring a second horde of another faction (decided by the start time, so the
	-- warnings name both; a schedule entry with clash = true always does, clash = false never; /invasion start <area>
	-- <faction> clash forces one). The two come from opposite edges (invasion_core.lua I.clashEdges), each with
	-- sideShare of a normal wave and its own warlord, push to the same target and fight each other: every thinkMs each
	-- invader that does not fight a player takes the nearest enemy invader within `radius` (at most maxPairs a tick),
	-- walks to it and, within reach of its attack (melee next to it, a ranged attack within the attack's range: the
	-- monster's own attack list x its invasion damage scale x dmgMult; no attack in reach and next to it:
	-- fallbackShare of its max health), hits it, at most maxHitShare of the foe's max health per hit. A warlord is
	-- never brought below bossFloor of its health by the other horde: the players slay the warlords. A kill of the
	-- clash drops no loot unless a player hit that invader; the experience of an invader the clash wore down shrinks
	-- with the clash's share of its health (at least minXpShare). Rewards and the outcome are the same as for one
	-- horde; the faction reputation goes to the foes of the horde each defender fought most (factions.lua).
	-- A lost clash: the horde with more invaders left holds the area, the other one flees.
	-- rivals: faction key -> the keys it may meet (nil = any two). Effects per faction: clashHit / clashShot below.
	clash = {chance = 25, salt = 4421, sideShare = 0.6, thinkMs = 1000, radius = 6, maxPairs = 60, dmgMult = 1.0,
		maxHitShare = 0.12, fallbackShare = 0.03, bossFloor = 0.3, minXpShare = 0.1},

	-- ======================================================================= factions
	-- monsters: existing monster types with their hunting level (bounty_pool.lua estimates). bosses: an existing
	-- boss look, renamed (rename) when given; the one with the highest level not above the area level is used.
	-- clashHit / clashShot (O410): the magic effect on a foe hit in a clash and the missile of a ranged clash hit
	-- (engine constant names; unknown names fall back to CONST_ME_DRAWBLOOD / CONST_ANI_SMALLSTONE)
	factions = {
		orcs = {name = "Orc Warband", color = "#7fb04a", clashHit = "CONST_ME_DRAWBLOOD", clashShot = "CONST_ANI_SPEAR", monsters = {
			{name = "Orc", level = 8}, {name = "Orc Spearman", level = 10}, {name = "Orc Warrior", level = 11},
			{name = "Orc Shaman", level = 17}, {name = "Orc Rider", level = 17}, {name = "Orc Berserker", level = 22},
			{name = "Orc Marauder", level = 23}, {name = "Orc Leader", level = 26}, {name = "Orc Warlord", level = 41}
		}, bosses = {
			{name = "Orc Warlord", level = 41, rename = "Warchief Grashnak"}
		}},
		undead = {name = "Undead Legion", color = "#9ab0c8", clashHit = "CONST_ME_MORTAREA", clashShot = "CONST_ANI_DEATH", monsters = {
			{name = "Skeleton", level = 9}, {name = "Ghoul", level = 15}, {name = "Mummy", level = 20},
			{name = "Zombie", level = 27}, {name = "Vampire", level = 28}, {name = "Grave Guard", level = 35},
			{name = "Bonebeast", level = 39}, {name = "Necromancer", level = 39}, {name = "Lich", level = 48},
			{name = "Banshee", level = 48}, {name = "Vampire Bride", level = 52}, {name = "Betrayed Wraith", level = 95},
			{name = "Lost Soul", level = 101}, {name = "Grim Reaper", level = 119}, {name = "Skeleton Elite Warrior", level = 130},
			{name = "Undead Elite Gladiator", level = 133}, {name = "Undead Dragon", level = 139}, {name = "Blightwalker", level = 148}
		}, bosses = {
			{name = "Sanguidrake", level = 110, rename = "Sanguidrake the Unburied"},
			{name = "The Ashen Count", level = 200}
		}},
		demons = {name = "Infernal Host", color = "#e0603a", clashHit = "CONST_ME_FIREAREA", clashShot = "CONST_ANI_FIRE", monsters = {
			{name = "Fire Devil", level = 19}, {name = "Fire Elemental", level = 24}, {name = "Demon Skeleton", level = 25},
			{name = "Destroyer", level = 80}, {name = "Diabolic Imp", level = 86}, {name = "Defiler", level = 97},
			{name = "Hellfire Fighter", level = 100}, {name = "Dark Torturer", level = 122}, {name = "Hellhound", level = 132},
			{name = "Juggernaut", level = 284}
		}, bosses = {
			{name = "Morgashal", level = 150},
			{name = "Moloveth", level = 300}
		}},
		minotaurs = {name = "Minotaur Horde", color = "#c89a5a", clashHit = "CONST_ME_DRAWBLOOD", clashShot = "CONST_ANI_BOLT", monsters = {
			{name = "Minotaur", level = 11}, {name = "Minotaur Archer", level = 13}, {name = "Minotaur Guard", level = 20},
			{name = "Minotaur Mage", level = 20}, {name = "Hornsworn Warrior", level = 48}, {name = "Worm Priestess", level = 62},
			{name = "Minotaur Hunter", level = 66}, {name = "Minotaur Amazon", level = 75}, {name = "The Bovine Headsman", level = 78},
			{name = "Hornbrute", level = 82}
		}, bosses = {
			{name = "Ironbrow", level = 250, rename = "Ironbrow the Gorer"}
		}},
		-- the pack monsters (data/monster/monsters/chaos/goblins, wildwood; server/README.md "Pack items and monsters")
		goblins = {name = "Goblin Tribe", color = "#8fbf3f", clashHit = "CONST_ME_DRAWBLOOD", clashShot = "CONST_ANI_SMALLSTONE", monsters = {
			{name = "Goblin Grunt", level = 15}, {name = "Goblin Spearman", level = 18}, {name = "Goblin Archer", level = 18},
			{name = "Goblin Sneak", level = 20}, {name = "Goblin Bomber", level = 22}, {name = "Goblin Sapper", level = 22},
			{name = "Goblin Trapper", level = 24}, {name = "Goblin War-Drummer", level = 25}, {name = "Goblin Shaman", level = 28},
			{name = "Goblin Witch", level = 30}, {name = "Goblin Brute", level = 50}, {name = "Goblin Wolf Rider", level = 55},
			{name = "Hobgoblin Captain", level = 65}, {name = "Goblin Warlock", level = 70}
		}, bosses = {
			{name = "Goblin Chieftain", level = 80}
		}},
		wildwood = {name = "Wildwood Uprising", color = "#5fa860", clashHit = "CONST_ME_SMALLPLANTS", clashShot = "CONST_ANI_EARTH", monsters = {
			{name = "Forest Wolf", level = 10}, {name = "Shroomling", level = 12}, {name = "Gloomtusk Boar", level = 18},
			{name = "Blightwing Hornet", level = 20}, {name = "Morel Imp", level = 22}, {name = "Moss Slime", level = 22},
			{name = "Forest Pixie", level = 25}, {name = "Glowcap Cluster", level = 28}, {name = "Treant Sapling", level = 30},
			{name = "Inkcap Creeper", level = 32}, {name = "Myconid Shaman", level = 38}, {name = "Grove Dryad", level = 40},
			{name = "Dire Bear", level = 60}, {name = "Giant Thornback Toad", level = 65}, {name = "Owlbear", level = 70},
			{name = "Giant Forest Spider", level = 70}, {name = "Giant Stag Beetle", level = 75}, {name = "Snapjaw Flytrap", level = 80},
			{name = "Puffball Brute", level = 85}, {name = "Bracket Fungus Golem", level = 95}, {name = "Elk Guardian", level = 110},
			{name = "Mycelium Horror", level = 120}
		}, bosses = {
			{name = "Mushroom King", level = 100}, {name = "Ancient Treant", level = 140}
		}}
	},

	-- ======================================================================= areas
	-- key, name, kind ("town" / "hunt"), level (the area level the invaders are scaled to), the rectangle from/to on
	-- floor z, target (the point they push to: walkable, outside protection zones) and targetName, edges the waves
	-- come from (nil = all four), exclude = rectangles {x1, y1, x2, y2} where nothing spawns (temple surroundings),
	-- factions (nil = all), invasion = false / worldEvents = false to keep an area out of one of them,
	-- merchantSpots = fixed spots for the Wandering Merchant (else a random free tile of the area).
	-- The coordinates are for the real map (realmap): check them with `/invasion check <key>` on the live server.
	areas = {
		-- towns: the temple +- 45 tiles; the target is the first walkable tile outside the temple's protection zone
		place("invasion.cinderhold", {key = "cinderhold", name = "Cinderhold", kind = "town", level = 80, town = 2,
			from = {x = 32324, y = 32196}, to = {x = 32414, y = 32286}, z = 7,
			target = {x = 32365, y = 32245, z = 7}, targetName = "the temple steps"}),
		place("invasion.thornmere", {key = "thornmere", name = "Thornmere", kind = "town", level = 60, town = 4,
			from = {x = 32315, y = 31737}, to = {x = 32405, y = 31827}, z = 7,
			target = {x = 32355, y = 31782, z = 7}, targetName = "the temple steps"}),
		-- Mirewake: its streets are bridges over water, split into small pieces (no long walkable way from the border to
		-- the temple was found in the map file); enable it only after `/invasion check mirewake` on the live map
		place("invasion.mirewake", {key = "mirewake", name = "Mirewake", kind = "town", level = 120, town = 1, enabled = false,
			from = {x = 32912, y = 32031}, to = {x = 33002, y = 32121}, z = 7,
			target = {x = 32959, y = 32069, z = 7}, targetName = "the temple bridge", edges = {"south", "east"}}),
		-- hunting grounds
		place("invasion.cinderholdfields", {key = "cinderholdfields", name = "the Cinderhold fields", kind = "hunt", level = 150,
			from = {x = 32290, y = 32292}, to = {x = 32400, y = 32338}, z = 7,
			target = {x = 32345, y = 32315, z = 7}, targetName = "the old crossroads"}),
		place("invasion.thornmerewilds", {key = "thornmerewilds", name = "the Thornmere wilds", kind = "hunt", level = 100,
			from = {x = 32300, y = 31685}, to = {x = 32440, y = 31735}, z = 7,
			target = {x = 32370, y = 31710, z = 7}, targetName = "the hunters' camp"})
	},

	-- ======================================================================= small world events (worldevents.lua)
	worldEvents = {
		enabled = true,
		firstMinutes = {20, 60}, -- first one after a (re)start
		intervalMinutes = {120, 240}, -- gap between two events
		quietMinutes = 45, -- no world event within this of an invasion start
		storm = {weight = 40, minutes = 15, tierMult = 3.0, -- magic / rare / legendary spawn chance x3 in the area
			effectSeconds = 2, -- lightning around the players inside
			name = "Chaos Storm"},
		golden = {weight = 30, minutes = 30, lootMult = 1.25, name = "Golden Hour"}, -- loot_config.lua rateMult x1.25
		-- O399 (owner 2026-11-03): the merchant is resident, no longer one of the random world events. He always stands
		-- in a town area and moves to another one every moveHours (the stops are fixed by the clock: slot =
		-- floor(os.time() / (moveHours * 3600)), so a restart keeps the stop and its buy limit). perStop: what one
		-- character may buy of each item per stop (player storage storageBase + the item's place - 1, value = the slot
		-- + 1). He has no weight: the random roll holds only storm and golden (invasion_core.lua I.WORLD_EVENT_ROLL).
		merchant = {name = "Wandering Merchant", npc = "Wandering Merchant",
			resident = true, moveHours = 3, perStop = 1, storageBase = 7103070, -- 7103070 - 7103079, item places 1-10
			kinds = {"town"}, -- only in town areas
			-- what the NPC sells (gold): orbs and rare consumables. O399: about 2.5 times the old prices (they were far
			-- too cheap) and one of each per character and stop. seasonBlocked = true: not sold to season characters
			-- (season.lua realm > 0), e.g. the double experience potion does nothing for them
			seasonBlockedText = "Season characters gain nothing from a %s, so I will not sell you one.",
			items = {
				{id = 29856, price = 100000, name = "orb of upheaval"},
				{id = 29857, price = 300000, name = "orb of fate"},
				{id = 29855, price = 500000, name = "orb of grafting"},
				{id = 24691, price = 650000, name = "orb of gilding"}, -- owner 2026-10-14: above what gilding adds to a plain item's NPC price
				{id = 24697, price = 200000, name = "orb of unmaking"},
				{id = 28095, price = 900000, name = "double experience potion", seasonBlocked = true},
				{id = 26031, price = 2500, name = "supreme health potion"}
			}}
	}
}
