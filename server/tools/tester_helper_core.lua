-- TEST ONLY: never ship this file. It is not under server/data, so install_all.py never copies it.
-- Pure rules of the tester bots' helper (tester_helper.lua; server/README.md "Tester bots"; tests/tester_helper_test.lua).
-- chaos-ctl.sh testers start copies both files into data/scripts as zz_tester_helper.lua and zz_tester_helper_core.lua
-- and removes them at stop. The engine loads this one as a script too: it only sets a table.
--
--   H.eligible(name, storageValue)     the helper acts ONLY on a character that has BOTH the tester storage (= 1) and a
--                                       "Tester Xxx" name. Anything else (every real player) is never touched.
--   H.nearest(origin, list, range)     the nearest live, unowned monster on the same floor within range
--   H.directionTo(from, to)            the direction to face a target (0 north, 1 east, 2 south, 3 west)
--   H.parseCommand(param)              "!tester <command> [arg] [#N]" -> command, arg, N (unknown -> nil; N: the bot's command number, O579)
--   H.encode(kind, data)               one helper line: "[tester-helper] <kind> <json>" (the bot reads it)
--   H.hitAnomaly(hit)                  a hit taken or dealt far out of range for the level, or a one-shot from full
--   H.pushHit(list, now, hit)          remember a hit a tester took (the last 10 seconds)
--   H.deathRecord(list, now, d)        the death event: hits, damage and the biggest hit of the last 5 seconds, as % of max health
--   H.xpAnomaly(level, gained)         an experience gain that is negative or absurd for the level
--   H.itemAnomaly(item)                an item with an impossible count or stat
--   H.parsePlace(arg)                  "enter <kind> [N]" / "enter npc <name>" / "enter rift [tier]" -> a place, or nil
--   H.parseSpellQuest(arg)             "spellquest <sub> ..." -> {sub, quest, step, kills, fragments, n, boss} (state | reset | set Q STEP
--                                       [KILLS [FRAGMENTS]] | kill [N] [boss] | trial | leave | complete), or nil and the reason
--   H.pickMark(marks, kind, n)         the n-th map mark of a kind (data/chaos_poi.lua marks; wraps), and the count
--   H.placeCounts(marks)               {kind = count} of the marks the helper can bring a tester to
--   H.bagPlan(items, want, held)       the backpack clean-up: which top-level items to remove (every id not in `want`) and which
--                                       supplies to add (an id of `want` held under half of its number, up to the number)
--   H.targetKind(owner, target)       what a creature's target is, seen from `owner`: "none", "owner", "summon" (a summon of the
--                                       owner or of its party), "ally" (a party member), "monster" (wild), "player" (a stranger)
--   H.summonAnomalies(snap, now, seen) O86: the rules summon_targets_owner / summon_targets_ally / owner_targets_summon over a
--                                       snapshot {who, ownerTarget, summons = {{name, id, target}}}, once per 30 s per rule
--   H.closedGuards(rules)              O582: what the deployed testers_core.lua rules answer for a tester against a player and for
--                                       testers with the mode off, per closed system: {system = {mixed = refused, off = refused, together = allowed}}
--   H.parseRaid(arg)                   O588: "raid [state | path | portal | close]" -> the word (state when empty), or nil and the usage
--   H.pathDirections(path)             O588: a path of Creature:getPathTo cut to the directions 0-7 the bot can walk (at most H.RAID_PATH_MAX)
--   H.raidAnswer(probe, extra)         O588: the answer of `raid`: ChaosRaid.probe of the tester, cut down to what the bot reads (the
--                                       position, the entrance, the guide's goal and mode, the run's counts), `extra` merged in
--   H.parseDungeon(arg)                O589: "dungeon [state | path | close]" -> the word (state when empty), or nil and the usage
--   H.dungeonAnswer(probe, extra)      O589: the answer of `dungeon`: ChaosDungeons.probe of the tester cut down to what the bot reads
--   H.parseSiege(arg)                  O592: "siege [state | start | path | portal | close]" -> the word (state when empty), or nil and the usage
--   H.siegeAnswer(probe, extra)        O592: the answer of `siege`: ChaosSiege.probe of the tester cut down to what the bot reads
--   H.parseGuildBoss(arg)              O592: "guildboss [state | path | hall | close]" -> the word (state when empty), or nil and the usage
--   H.guildBossAnswer(probe, extra)    O592: the answer of `guildboss`: ChaosGuildBoss.probe of the tester cut down to what the bot reads
--   H.parseTower(arg)                  O595: "tower [state | path | close]" -> the word (state when empty), or nil and the usage
--   H.towerAnswer(probe, extra)        O595: the answer of `tower`: ChaosTowerRun.probe of the tester cut down to what the bot reads
--   H.parseTrial(arg)                  O595: "trial [state | path | close]" -> the word (state when empty), or nil and the usage
--   H.trialAnswer(probe, extra)        O595: the answer of `trial`: ChaosTrials.probe of the tester cut down to what the bot reads
--   H.parseDescent(arg)                O595: "descent [state | path | close | sigil]" -> the word, or nil and the usage
--   H.descentAnswer(probe, extra)      O595: the answer of `descent`: ChaosDescent.probe of the tester cut down to what the bot reads
--   H.parseRift(arg)                   O592: "rift [state | key | path | close]" -> {what, tier?}, or nil and the usage
--   H.riftAnswer(probe, extra)         O592: the answer of `rift`: ChaosRift.probe of the tester cut down to what the bot reads
--   H.parsePath(arg)                   O589: "path <kind> [N]" / "path npc <name>" / "path pos X Y Z" -> the destination, or nil and the usage
--   H.pathAnswer(from, dest, dirs, extra)  O589: the answer of `path`: the engine directions, the destination and the distance left
--   H.onlineLine(count, last, minute)  the console line "[tester-helper] testers online: N" when the count changed
--                                       since the last line, or every 5 minutes; nil otherwise
-- Lua 5.1 / LuaJIT and 5.3 compatible.

ChaosTesterHelperCore = ChaosTesterHelperCore or {}
local H = ChaosTesterHelperCore

H.STORAGE = 7102900 -- Chaos.storage.tester (chaos_constants.lua; the test checks they agree)
H.MARK = "[tester-helper]"
H.ANOMALY = "[tester-anomaly]"
H.COMMANDS = {town = true, purse = true, depot = true, summons = true, party = true, chest = true, shop = true, hunt = true, info = true, enter = true, places = true, bag = true, spellquest = true, waystone = true, riftrun = true, pet = true, unique = true, fists = true, blades = true, give = true, closed = true, raid = true, dungeon = true, path = true, siege = true, guildboss = true, rift = true, tower = true, descent = true, trial = true, ascended = true, omen = true, bounty = true, mainquest = true, nemesis = true, daily = true, chronicle = true, vael = true, goblin = true, invasion = true, journey = true, pvp = true, boss = true, pocket = true, wsmap = true, ascend = true, gather = true, pinnacle = true, gear = true, loadout = true, food = true, buffs = true, xp = true}

-- numbers of the anomaly rules (a hit is "absurd" far above anything the game should do; tune with the report)
H.limits = {
	takenOverMaxHealth = 3, -- a single hit taken larger than 3x the tester's max health
	dealtBase = 5000, -- a single hit dealt larger than dealtBase + dealtPerLevel * level
	dealtPerLevel = 400,
	xpPerLevel = 2000000, -- one experience gain larger than xpPerLevel * level (the cap rules allow far less)
	maxStack = 100,
	maxAttr = 10000000, -- a numeric item attribute beyond this is impossible
}

function H.eligible(name, storageValue)
	return type(name) == "string" and name:match("^Tester [A-Z][a-z][a-z]$") ~= nil and storageValue == 1
end

local function cheb(a, b)
	return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- list: {pos = {x, y, z}, health, owned (has a master), id}
function H.nearest(origin, list, range)
	local best, bestD
	for _, c in ipairs(list or {}) do
		if c.pos and c.pos.z == origin.z and not c.owned and (c.health or 0) > 0 then
			local d = cheb(origin, c.pos)
			if d <= range and (not bestD or d < bestD or (d == bestD and (c.id or 0) < (best.id or 0))) then
				best, bestD = c, d
			end
		end
	end
	return best, bestD
end

function H.directionTo(from, to)
	local dx, dy = to.x - from.x, to.y - from.y
	if math.abs(dx) > math.abs(dy) then
		return dx > 0 and 1 or 3
	end
	return dy > 0 and 2 or 0
end

function H.parseCommand(param)
	if type(param) ~= "string" then
		return nil
	end
	-- O579: the bots end a command with " #N" (N counts their commands): every answer of that command carries "seq": N, so an
	-- answer that arrives after its wait (a busy server) is never taken for the answer of the next command of the same kind
	local seq
	local body, n = param:match("^(.-)%s*#(%d+)%s*$")
	if body then
		param, seq = body, tonumber(n)
	end
	local cmd, arg = param:match("^%s*(%a+)%s*(.-)%s*$")
	cmd = cmd and cmd:lower()
	if not cmd or not H.COMMANDS[cmd] then
		return nil, nil, seq -- the answer "unknown command" still carries the number
	end
	return cmd, arg ~= "" and arg or nil, seq
end

-- !tester waystone <tier 1-15> [loot]: a waystone run of that tier on the game's own code; riftrun <layout | loot>
H.WAYSTONE_MAX = 15
function H.parseWaystone(arg)
	local tier, rest = tostring(arg or ""):match("^%s*(%d+)%s*(%a*)%s*$")
	tier = tonumber(tier)
	if not tier or tier < 1 or tier > H.WAYSTONE_MAX then
		return nil, "usage: waystone <1-15> [loot]"
	end
	if rest ~= "" and rest:lower() ~= "loot" then
		return nil, "usage: waystone <1-15> [loot]"
	end
	return {tier = tier, loot = rest ~= ""}
end

function H.parseRiftRun(arg)
	local what = tostring(arg or ""):match("^%s*(%a*)%s*$")
	if what == "" then
		what = "layout"
	end
	what = what and what:lower()
	if what ~= "layout" and what ~= "loot" then
		return nil, "usage: riftrun <layout | loot>"
	end
	return what
end

-- !tester raid [state | path | portal | close] (O588, closed test mode): the facts of the raid a tester sees, the path on foot to
-- the entrance, the step next to the portal when no path is found (the bot takes the last step itself) and the close of the
-- testers' own raid
function H.parseRaid(arg)
	local what = tostring(arg or ""):match("^%s*(%a*)%s*$")
	if what == "" then
		what = "state"
	end
	what = what and what:lower()
	if what ~= "state" and what ~= "path" and what ~= "portal" and what ~= "close" then
		return nil, "usage: raid [state | path | portal | close]"
	end
	return what
end

local function xyz(p)
	if type(p) ~= "table" then
		return nil
	end
	return {x = p.x, y = p.y, z = p.z}
end

-- the engine directions of a path (Creature:getPathTo) as the list the bot walks: numbers 0-7 only, at most H.RAID_PATH_MAX of them
H.RAID_PATH_MAX = 80
-- O823: the potion a bot drinks for `line` ("health" / "mana"): the Everfull flask of that line it carries with the highest tier its
-- level may drink, else the stock potion when it carries one, else nil. `everfull` = the config rows {id, line, tier, level},
-- `count(id)` the items it carries. The bot used the stock potion's client id whether or not it held one: the engine found no such
-- item in its bags and answered "Sorry, not possible." (9638 times after a mana potion in the run of 2026-11-30)
function H.pickPotion(line, everfull, count, level, stockId)
	local best
	for _, e in ipairs(type(everfull) == "table" and everfull or {}) do
		if type(e) == "table" and e.line == line and tonumber(e.id) and (tonumber(e.level) or 0) <= (tonumber(level) or 0)
			and (tonumber(count(e.id)) or 0) > 0 and (not best or (e.tier or 1) > (best.tier or 1)) then
			best = e
		end
	end
	if best then
		return best.id
	end
	-- stockId: one stock potion id, or a list of {id, level} strongest first (H.STOCK_POTIONS): the first the level drinks and the bag holds
	local stock = type(stockId) == "table" and stockId or {{stockId, 0}}
	for _, s in ipairs(stock) do
		if type(s) == "table" and tonumber(s[1]) and (tonumber(s[2]) or 0) <= (tonumber(level) or 0) and (tonumber(count(s[1])) or 0) > 0 then
			return s[1]
		end
	end
	return nil
end

-- Veyra's stock potions by line, strongest first, with the stock drink level (apothecary_config.lua C.potions): a story bot buys
-- the strongest its level drinks (tester_worldwalk.py POTION_TIERS) and drinks it before a weaker one it still carries
H.STOCK_POTIONS = {
	health = {{26031, 200}, {8473, 130}, {7591, 80}, {7588, 50}, {7618, 0}},
	mana = {{26029, 130}, {7590, 80}, {7589, 50}, {7620, 0}}
}

-- the story bots of the campaign (testers.py --worldwalk --only story: campaign-matrix.yml sets LT_ONLY, tools/ci/story_e2e.sh only
-- LT_STORY_ACT). They alone get the new character's kit, the potion order and the death record below; every other run keeps its rules
function H.storyWalk()
	local env = os.getenv
	if not env or env("LT_MODE") ~= "worldwalk" then
		return false
	end
	return env("LT_ONLY") == "story" or (env("LT_STORY_ACT") or "") ~= ""
end

-- O1307: what a story bot of Acts II to VI wears at its first login, one fixed set per act and class: the gear an ordinary player has at the end
-- of the act before. Each piece is the strongest one 740 kills an act (the mean of the nine Act I bots of run 52575354806) are expected to drop
-- at least once from the ordinary monsters of the acts before (monster files plus the rows of chaos_class_loot.lua and chaos_gear_sets.lua, no
-- boss), that the class may wear at the act's first level; of equals the commonest. Plain pieces, no modifier. The story itself pays orbs and
-- gold, no gear. A slot without a row had no piece to expect (boots in Acts II and III).
-- One piece is the Game Designer's pick: the body armour of the Act IV Warrior and Ranger. The rule gave the magic plate armor at 1.03 expected,
-- which about one player in three would still lack; they wear the knight armor (armor 12; 3.4 pieces of 12 or more are expected by then).
-- {slot, item id, level it asks for, item level, name} -- the monsters that drop it most, with the hunting level of the first
H.ACT_KITS = {
	[2] = {
		Warrior = {
			{"weapon", 15647, 48, 73, "drownkin squelcher"}, -- Werebear, Giant Spider, Werewolf (Act I), level 73
			{"offhand", 2510, 0, 70, "plate shield"}, -- Werewolf (Act I), level 70
			{"helmet", 2457, 0, 48, "steel helmet"}, -- Giant Spider (Act I), level 48
			{"armor", 24741, 0, 73, "fur armor"}, -- Werebear (Act I), level 73
			{"legs", 2647, 0, 48, "plate legs"} -- Giant Spider, Werewolf (Act I), level 48
		},
		Ranger = {
			{"weapon", 21690, 70, 73, "triple bolt crossbow"}, -- Werebear, Werewolf, Sludgebrass Bandit (Act I), level 73
			{"offhand", 27651, 50, 73, "thornhide quiver"}, -- Werebear, Giant Spider, Werewolf (Act I), level 73
			{"helmet", 2457, 0, 48, "steel helmet"}, -- Giant Spider (Act I), level 48
			{"armor", 24741, 0, 73, "fur armor"}, -- Werebear (Act I), level 73
			{"legs", 2647, 0, 48, "plate legs"} -- Giant Spider, Werewolf (Act I), level 48
		},
		Mystic = {
			{"weapon", 18411, 65, 73, "muck rod"}, -- Werebear, Werewolf, Sludgebrass Bandit (Act I), level 73
			{"offhand", 8902, 50, 73, "spellbook of mind control"}, -- Werebear, Giant Spider, Werewolf (Act I), level 73
			{"helmet", 2457, 0, 48, "steel helmet"}, -- Giant Spider (Act I), level 48
			{"armor", 24741, 0, 73, "fur armor"}, -- Werebear (Act I), level 73
			{"legs", 2647, 0, 48, "plate legs"} -- Giant Spider, Werewolf (Act I), level 48
		}
	},
	[3] = {
		Warrior = {
			{"weapon", 26759, 100, 158, "blightwoven sword"}, -- Grimeleech, Black Dragon, Demon Outcast (Act II), level 158
			{"offhand", 2520, 0, 158, "demon shield"}, -- Grimeleech, Demon Outcast (Act II), level 158
			{"helmet", 2475, 0, 125, "warrior helmet"}, -- Bone Warrior (Act II), level 125
			{"armor", 24741, 0, 73, "fur armor"}, -- Werebear (Act I), level 73
			{"legs", 2647, 0, 48, "plate legs"} -- Giant Spider, Werewolf (Act I), level 48
		},
		Ranger = {
			{"weapon", 8852, 100, 158, "the devileye"}, -- Grimeleech, Grim Reaper, Demon Outcast (Act II), level 158
			{"offhand", 27696, 120, 126, "splitwind quiver"}, -- Demon Outcast, Grimeleech, Grim Reaper (Act II), level 126
			{"helmet", 2475, 0, 125, "warrior helmet"}, -- Bone Warrior (Act II), level 125
			{"armor", 24741, 0, 73, "fur armor"}, -- Werebear (Act I), level 73
			{"legs", 2647, 0, 48, "plate legs"} -- Giant Spider, Werewolf (Act I), level 48
		},
		Mystic = {
			{"weapon", 26757, 100, 158, "venom rod"}, -- Grimeleech, Black Dragon, Grim Reaper (Act II), level 158
			{"offhand", 8918, 80, 158, "spellbook of dark mysteries"}, -- Grimeleech, Black Dragon, Demon Outcast (Act II), level 158
			{"helmet", 2475, 0, 125, "warrior helmet"}, -- Bone Warrior (Act II), level 125
			{"armor", 24741, 0, 73, "fur armor"}, -- Werebear (Act I), level 73
			{"legs", 7894, 40, 158, "magma legs"} -- Grimeleech, Werelioness (Act II), level 158
		}
	},
	[4] = {
		Warrior = {
			{"weapon", 28712, 220, 267, "candy axe"}, -- Seraphiel, Hellflayer, Guardian of Tales (Act III), level 267
			{"offhand", 25382, 0, 158, "rift shield"}, -- Grimeleech (Act II), level 158
			{"helmet", 2475, 0, 125, "warrior helmet"}, -- Bone Warrior (Act II), level 125
			{"armor", 2476, 0, 48, "knight armor"}, -- Giant Spider (Act I), level 48; the Game Designer's pick (above)
			{"legs", 2647, 0, 48, "plate legs"}, -- Giant Spider, Werewolf (Act I), level 48
			{"boots", 11240, 70, 200, "guardian boots"} -- Azure Guard (Act III), level 200
		},
		Ranger = {
			{"weapon", 8852, 100, 233, "the devileye"}, -- Hellflayer, Guardian of Tales (Act III), level 233
			{"offhand", 27686, 200, 267, "blightroot quiver"}, -- Seraphiel, Hellflayer, Brontosaurus (Act III), level 267
			{"helmet", 2475, 0, 125, "warrior helmet"}, -- Bone Warrior (Act II), level 125
			{"armor", 2476, 0, 48, "knight armor"}, -- Giant Spider (Act I), level 48; the Game Designer's pick (above)
			{"legs", 2647, 0, 48, "plate legs"}, -- Giant Spider, Werewolf (Act I), level 48
			{"boots", 11240, 70, 200, "guardian boots"} -- Azure Guard (Act III), level 200
		},
		Mystic = {
			{"weapon", 26757, 100, 217, "venom rod"}, -- Brontosaurus, Azure Guard, Shadowreaper (Act III), level 217
			{"offhand", 16112, 150, 267, "spellbook of ancient arcana"}, -- Seraphiel, Hellflayer, Guardian of Tales (Act III), level 267
			{"helmet", 2475, 0, 125, "warrior helmet"}, -- Bone Warrior (Act II), level 125
			{"armor", 2656, 0, 192, "blue robe"}, -- Giant Hornet (Act III), level 192
			{"legs", 7894, 40, 158, "magma legs"}, -- Grimeleech, Werelioness (Act II), level 158
			{"boots", 7886, 35, 267, "terra boots"} -- Seraphiel (Act III), level 267
		}
	},
	[5] = {
		Warrior = {
			{"weapon", 28102, 300, 343, "embersage sword"}, -- Rotten Corpse-grub, Krulmash, Elder Bloodjaw (Act IV), level 343
			{"offhand", 2514, 0, 343, "mastermind shield"}, -- Rotten Corpse-grub (Act IV), level 343
			{"helmet", 5741, 0, 343, "skull helmet"}, -- Rotten Corpse-grub (Act IV), level 343
			{"armor", 2472, 0, 200, "magic plate armor"}, -- Azure Guard, Hellflayer (Act III), level 200
			{"legs", 11304, 0, 267, "jadefen legs"}, -- Bonecleaver (Act IV), level 267
			{"boots", 2645, 0, 326, "steel boots"} -- Elder Bloodjaw (Act IV), level 326
		},
		Ranger = {
			{"weapon", 29479, 300, 343, "water pyrarch arbalest"}, -- Rotten Corpse-grub, Krulmash, Elder Bloodjaw (Act IV), level 343
			{"offhand", 27676, 250, 277, "bonewhisper quiver"}, -- Cursed Book, Sagittarius, Bonecleaver (Act IV), level 277
			{"helmet", 5741, 0, 343, "skull helmet"}, -- Rotten Corpse-grub (Act IV), level 343
			{"armor", 2472, 0, 200, "magic plate armor"}, -- Azure Guard, Hellflayer (Act III), level 200
			{"legs", 11304, 0, 267, "jadefen legs"}, -- Bonecleaver (Act IV), level 267
			{"boots", 2645, 0, 326, "steel boots"} -- Elder Bloodjaw (Act IV), level 326
		},
		Mystic = {
			{"weapon", 29489, 300, 343, "water pyrarch rod"}, -- Rotten Corpse-grub, Krulmash, Elder Bloodjaw (Act IV), level 343
			{"offhand", 22424, 250, 277, "umbral master spellbook"}, -- Cursed Book, Sagittarius, Bonecleaver (Act IV), level 277
			{"helmet", 5741, 0, 343, "skull helmet"}, -- Rotten Corpse-grub (Act IV), level 343
			{"armor", 7899, 50, 262, "magma coat"}, -- Burning Book (Act IV), level 262
			{"legs", 7894, 40, 158, "magma legs"}, -- Grimeleech, Werelioness (Act II), level 158
			{"boots", 2645, 0, 326, "steel boots"} -- Elder Bloodjaw (Act IV), level 326
		}
	},
	[6] = {
		Warrior = {
			{"weapon", 28373, 350, 436, "moist sword"}, -- Hellhunter Pyrarch, Infernal Phantom, Infernal Demon (Act V), level 436
			{"offhand", 2514, 0, 343, "mastermind shield"}, -- Rotten Corpse-grub (Act IV), level 343
			{"helmet", 5741, 0, 343, "skull helmet"}, -- Rotten Corpse-grub (Act IV), level 343
			{"armor", 2472, 0, 436, "magic plate armor"}, -- Hellhunter Pyrarch (Act V), level 436
			{"legs", 11304, 0, 267, "jadefen legs"}, -- Bonecleaver (Act IV), level 267
			{"boots", 2646, 0, 436, "golden boots"} -- Hellhunter Pyrarch (Act V), level 436
		},
		Ranger = {
			{"weapon", 28378, 350, 436, "moist crossbow"}, -- Hellhunter Pyrarch, Infernal Phantom, Infernal Demon (Act V), level 436
			{"offhand", 27695, 350, 436, "cinderflight quiver"}, -- Hellhunter Pyrarch, Infernal Phantom, Infernal Demon (Act V), level 436
			{"helmet", 5741, 0, 343, "skull helmet"}, -- Rotten Corpse-grub (Act IV), level 343
			{"armor", 2472, 0, 436, "magic plate armor"}, -- Hellhunter Pyrarch (Act V), level 436
			{"legs", 11304, 0, 267, "jadefen legs"}, -- Bonecleaver (Act IV), level 267
			{"boots", 2646, 0, 436, "golden boots"} -- Hellhunter Pyrarch (Act V), level 436
		},
		Mystic = {
			{"weapon", 28376, 350, 436, "moist wand"}, -- Hellhunter Pyrarch, Infernal Phantom, Infernal Demon (Act V), level 436
			{"offhand", 22424, 250, 277, "umbral master spellbook"}, -- Cursed Book (Act IV), level 277
			{"helmet", 5741, 0, 343, "skull helmet"}, -- Rotten Corpse-grub (Act IV), level 343
			{"armor", 7899, 50, 262, "magma coat"}, -- Burning Book (Act IV), level 262
			{"legs", 7896, 40, 313, "glacier kilt"}, -- Krulmash (Act V), level 313
			{"boots", 2646, 0, 436, "golden boots"} -- Hellhunter Pyrarch (Act V), level 436
		}
	}
}
H.ACT_KIT_LEVEL = {[2] = 80, [3] = 180, [4] = 240, [5] = 300, [6] = 365} -- the level the bots of the act start at (tester_worldwalk.py story_start)

-- the act whose set a bot of this run gets (LT_STORY_ACT 2 to 6 of the story walk), or nil: the prologue and Act I keep their start
function H.kitAct()
	local act = H.storyWalk() and tonumber(os.getenv("LT_STORY_ACT") or "")
	return act and H.ACT_KITS[act] and act or nil
end

-- nil when the class may wear the item at the level by the server's own rules (data/lib/chaos_equip_rules.lua; an id without a rule is free),
-- else the reason
function H.kitRefused(rules, id, class, level)
	local r = type(rules) == "table" and type(rules.rules) == "table" and rules.rules[id]
	if type(r) ~= "table" then
		return nil
	end
	if (tonumber(level) or 0) < (tonumber(r[1]) or 0) then
		return "asks for level " .. tostring(r[1])
	end
	local set = (tonumber(r[2]) or 0) > 0 and rules.sets and rules.sets[r[2]]
	if not set then
		return nil
	end
	for _, name in ipairs(set) do
		if name == class then
			return nil
		end
	end
	return "not for a " .. tostring(class)
end

-- O1308: a story bot that starts with nothing but what a player has (LT_OWN_GOLD=1): no test gold and no test potions
function H.ownGold()
	return H.storyWalk() and os.getenv("LT_OWN_GOLD") == "1"
end

-- O1343: a staged scenario before the boss of Act I (LT_STAGED, only with own gold): what the bot of run 52969945485 had there, or a full bag in its
-- place. The level, the gold and the bag stand in tester_worldwalk.py STAGED too (its test compares them). -> the row, or nil
H.STAGED = {
	poor = {level = 76, gold = 43, health = {7618, 96}, mana = {7620, 20}},
	stocked = {level = 76, gold = 43, health = {7618, 37}, mana = {7589, 113}},
	geared = {level = 76, gold = 43, health = {7618, 37}, mana = {7589, 113}, kit = 2}, -- stocked, in the set of ACT_KITS that stands for the end of Act I
}
function H.staged()
	return H.ownGold() and not os.getenv("GITHUB_ACTIONS") and os.getenv("LT_STORY_ACT") == "1" and H.STAGED[os.getenv("LT_STAGED") or ""] or nil
end

-- the plan of `campaign act 1` with every step before the boss done and the waypoints of the act's own zones open
function H.stagedPlan(idx, cfg)
	local plan, why = H.campaignActPlan(1, idx, cfg)
	local after = plan and H.campaignActPlan(2, idx, cfg)
	if not after then
		return nil, why or "no act after the first"
	end
	local seen = 0
	for _, act in ipairs(idx.acts) do
		if not act.post then
			seen = seen + 1
			if seen == 2 then -- the talk, a hunt for every zone but the last, the way into the last, the boss (campaign_core.lua K.questSteps)
				plan.step = #(act.zones or {}) + 2
			end
		end
	end
	plan.waypoints = after.waypoints
	return plan
end

-- O1340: a story bot with the capacity of a player (LT_REAL_CAP, a percent): it has only the potions it buys, so no command tops them up
function H.realCap()
	return H.storyWalk() and (os.getenv("LT_REAL_CAP") or "") ~= ""
end

-- O1311: what a story bot on its own gold may still ask of the helper: answers that read and change nothing. Every other command, one added later too, is
-- refused in the one place that runs them (talk.onSay), so none can give an item, a potion, gold or a teleport. Run 52664176438: `bag` gave 200 potions
H.OWN_GOLD_READS = {info = true, foes = true, xp = true, count = true, purse = true, path = true, tile = true, explore = true, found = true}

-- -> true (runs), or false and the reason. `started`: the bot has made its first kill. `town flee`: the last-resort flee, unless LT_OWN_FLEE=note
function H.ownGoldAllows(cmd, arg, started)
	local words = {}
	for w in tostring(arg or ""):lower():gmatch("%S+") do
		words[#words + 1] = w
	end
	if H.OWN_GOLD_READS[cmd] or cmd == "journey" and (H.parseJourney(arg) or {}).what == "state" or cmd == "campaign" and (words[1] or "state") == "state" then
		return true
	end
	if cmd == "campaign" and words[1] == "act" and not started then
		return true -- the start of the walk: it marks the acts before as done
	end
	if cmd == "town" and words[1] == "flee" and os.getenv("LT_OWN_FLEE") ~= "note" then
		return true
	end
	return false, "own gold: `" .. cmd .. (words[1] and " " .. words[1] or "") .. "` is refused, the bot plays with what a player has"
end

-- the kills a player surely has when the prologue ends: its two hunts of `quests.kills` (campaign_config.lua); the way there and the boss may add more, not counted
H.PROLOGUE_KILLS = 60

-- a story bot's potion: the stock potion it bought while one is left, then the kit's Everfull flask (tier 1 heals far less than a
-- potion of its level, and it never runs out)
function H.storyPotion(line, everfull, count, level, stockId)
	return H.pickPotion(line, {}, count, level, stockId) or H.pickPotion(line, everfull, count, level, nil)
end

H.NPC_TALK = 3 -- tiles within which the NPC library hears a greeting (NpcHandler.talkRadius): `path npc` across a counter (O823)
function H.pathDirections(path)
	local out = {}
	if type(path) ~= "table" then
		return out
	end
	for i = 1, math.min(#path, H.RAID_PATH_MAX) do
		local d = tonumber(path[i])
		if d and d >= 0 and d <= 7 and d == math.floor(d) then
			out[#out + 1] = d
		end
	end
	return out
end

-- the shortest way on foot from `from` {x, y} to a tile next to the first goal reached, as engine directions, or nil when none is in
-- reach within `most` tiles. open(x, y): the tile can be walked. isGoal(x, y): something to reach stands there. A diagonal counts as one
-- step and is taken only where neither of its two straight ways is free, as the engine's own path search does
local WALK_DIRS = {{0, 0, -1}, {1, 1, 0}, {2, 0, 1}, {3, -1, 0}, {4, -1, 1}, {5, 1, 1}, {6, -1, -1}, {7, 1, -1}}
H.WALK_MOST = 12000
function H.walkSearch(from, open, isGoal, most)
	local function key(x, y)
		return y * 65536 + x
	end
	local free = {}
	local function isOpen(x, y)
		local k = key(x, y)
		if free[k] == nil then
			free[k] = open(x, y) and true or false
		end
		return free[k]
	end
	local start = key(from.x, from.y)
	local came, queue, head = {[start] = {}}, {{from.x, from.y}}, 1
	while queue[head] and head <= (most or H.WALK_MOST) do
		local x, y = queue[head][1], queue[head][2]
		for dy = -1, 1 do
			for dx = -1, 1 do
				if isGoal(x + dx, y + dy) then
					local back, out, k = {}, {}, key(x, y)
					while came[k].from do
						back[#back + 1] = came[k].dir
						k = came[k].from
					end
					for i = #back, math.max(1, #back - H.RAID_PATH_MAX + 1), -1 do
						out[#out + 1] = back[i]
					end
					return out, {x = x + dx, y = y + dy}
				end
			end
		end
		for _, d in ipairs(WALK_DIRS) do
			local nx, ny = x + d[2], y + d[3]
			if not came[key(nx, ny)] and isOpen(nx, ny)
				and (d[1] < 4 or not (isOpen(nx, y) or isOpen(x, ny))) then
				came[key(nx, ny)] = {from = key(x, y), dir = d[1]}
				queue[#queue + 1] = {nx, ny}
			end
		end
		head = head + 1
	end
	return nil
end

function H.raidAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, minLevel = probe.minLevel, minPlayers = probe.minPlayers,
		maxPlayers = probe.maxPlayers, pos = xyz(probe.pos), pz = probe.pz and true or false, on = probe.on and true or false,
		enabled = probe.enabled ~= false, bosses = probe.bosses, portal = xyz(probe.portal)}
	local r = probe.run
	if type(r) == "table" then
		out.run = {id = r.id, slot = r.slot, side = r.side, players = r.players, killed = r.killed, trash = r.trash,
			cleared = r.cleared and true or false, kills = r.kills, endsIn = r.endsIn, fight = r.fight, phase = r.phase,
			trashLeft = r.trashLeft, monsters = r.monsters, bossHp = r.bossHp, fallen = r.fallen and true or false,
			final = xyz(r.final)}
	end
	local g = probe.guide
	if type(g) == "table" then
		out.guide = {mode = g.mode, goal = xyz(g.goal), why = g.why and tostring(g.why):sub(1, 60) or nil, idx = g.idx,
			where = g.where, wi = g.wi, area = g.area}
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester dungeon [state | path | close] (O589, closed test mode): the dungeons as a person sees them (the list with the level rule,
-- the queue, the kill counter, the nearest monster, the boss), the path on foot to the guide's goal inside a run, and the close of the
-- testers' own run
function H.parseDungeon(arg)
	local usage = "usage: dungeon [state | path | close | weekly | unlock ID N]"
	local what, id, d = tostring(arg or ""):match("^%s*(%a*)%s*(%d*)%s*(%d*)%s*$")
	if not what then
		return nil, usage
	end
	if what == "" then
		what = "state"
	end
	what = what:lower()
	if what == "unlock" then -- O651: the TEST ONLY unlocked difficulty of the bot's own progress
		if id == "" or d == "" then
			return nil, usage
		end
		return {what = "unlock", id = tonumber(id), difficulty = tonumber(d)}
	end
	if id ~= "" or (what ~= "state" and what ~= "path" and what ~= "close" and what ~= "weekly") then
		return nil, usage
	end
	return what
end

H.DUNGEON_LIST_MAX = 24
function H.dungeonAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, pos = xyz(probe.pos), on = probe.on and true or false,
		queued = probe.queued, maxDifficulty = probe.maxDifficulty, soloWait = probe.soloWait}
	if type(probe.list) == "table" then
		out.list = {}
		for i = 1, math.min(#probe.list, H.DUNGEON_LIST_MAX) do
			local d = probe.list[i]
			if type(d) == "table" then
				out.list[#out.list + 1] = {id = d.id, title = d.title and tostring(d.title):sub(1, 40) or nil, level = d.level,
					size = d.size, max = d.max, fixed = d.fixed, weekly = d.weekly}
			end
		end
	end
	local r = probe.run
	if type(r) == "table" then
		out.run = {id = r.id, dungeon = r.dungeon, title = r.title and tostring(r.title):sub(1, 40) or nil, side = r.side, size = r.size,
			members = r.members, difficulty = r.difficulty, percent = r.percent, total = r.total, left = r.left,
			unlocked = r.unlocked and true or false, ended = r.ended and true or false, deaths = r.deaths, bossHp = r.bossHp,
			endsIn = r.endsIn, scaled = r.scaled, bossScaled = r.bossScaled, weekly = r.weekly}
		if type(r.mech) == "table" then -- the mechanism on the way to the boss (O1173)
			out.run.mech = {kind = r.mech.kind, done = r.mech.done, need = r.mech.need, optional = r.mech.optional, gaveWay = r.mech.gaveWay}
		end
	end
	local g = probe.guide
	if type(g) == "table" then
		out.guide = {mode = g.mode, goal = xyz(g.goal), why = g.why and tostring(g.why):sub(1, 60) or nil, area = g.area,
			reach = g.reach, clientId = g.clientId, stack = g.stack} -- reach: of the walk; the other two: the use packet of a mechanism's piece
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester siege [state | start | path | portal | close] (O592, closed test mode): the guild siege as a person sees it, the TEST ONLY start of the
-- testers' own siege, the path on foot to the portal or the next goal inside, the step next to the portal when no path is found, the close
function H.parseSiege(arg)
	local what = tostring(arg or ""):match("^%s*(%a*)%s*$")
	if what == "" then
		what = "state"
	end
	what = what and what:lower()
	if what ~= "state" and what ~= "start" and what ~= "path" and what ~= "portal" and what ~= "close" then
		return nil, "usage: siege [state | start | path | portal | close]"
	end
	return what
end

local function team(t)
	if type(t) ~= "table" then
		return nil
	end
	return {name = t.name and tostring(t.name):sub(1, 40) or nil, score = t.score, kills = t.kills}
end

function H.siegeAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, minLevel = probe.minLevel, pos = xyz(probe.pos),
		on = probe.on and true or false, running = probe.running and true or false, phase = probe.phase, side = probe.side,
		guild = probe.guild and tostring(probe.guild):sub(1, 40) or nil, signed = probe.signed and true or false, left = probe.left,
		portal = xyz(probe.portal), enabled = probe.enabled ~= false, radius = probe.radius}
	if probe.inside then
		out.where, out.bracket, out.center, out.gate = probe.where, probe.bracket, xyz(probe.center), xyz(probe.gate)
		out.onPoint, out.downed, out.members = probe.onPoint and true or false, probe.downed and true or false, probe.members
		out.team = team(probe.team)
		out.holder, out.contested = probe.holder and tostring(probe.holder):sub(1, 40) or nil, probe.contested and true or false
		if type(probe.rivals) == "table" then
			out.rivals = {}
			for i = 1, math.min(#probe.rivals, 3) do
				out.rivals[#out.rivals + 1] = team(probe.rivals[i])
			end
		end
		if type(probe.you) == "table" then
			out.you = {points = probe.you.points, kills = probe.you.kills, deaths = probe.you.deaths}
		end
	end
	local g = probe.guide
	if type(g) == "table" then
		local r = type(g.reach) == "table" and {tonumber(g.reach[1]) or 0, tonumber(g.reach[2]) or 0} or nil
		out.guide = {mode = g.mode, goal = xyz(g.goal), reach = r, why = g.why and tostring(g.why):sub(1, 60) or nil, area = g.area}
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester guildboss [state | path | hall | close] (O592, closed test mode): the weekly guild boss as a person sees it, the path on foot to the
-- hall portal, the stone or the next goal inside the arena, the step into the hall when no path is found, the close of the testers' own run
function H.parseGuildBoss(arg)
	local what = tostring(arg or ""):match("^%s*(%a*)%s*$")
	if what == "" then
		what = "state"
	end
	what = what and what:lower()
	if what ~= "state" and what ~= "path" and what ~= "hall" and what ~= "close" then
		return nil, "usage: guildboss [state | path | hall | close]"
	end
	return what
end

function H.guildBossAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, minLevel = probe.minLevel, pos = xyz(probe.pos),
		on = probe.on and true or false, enabled = probe.enabled ~= false, guild = probe.guild and tostring(probe.guild):sub(1, 40) or nil,
		rank = probe.rank, side = probe.side, hasHall = probe.hasHall and true or false, inHall = probe.inHall and true or false,
		fuel = probe.fuel, need = probe.need, attempts = probe.attempts, maxAttempts = probe.maxAttempts, killed = probe.killed and true or false,
		running = probe.running and true or false, canSummon = probe.canSummon and true or false,
		reason = probe.reason and tostring(probe.reason):sub(1, 90) or nil, stone = xyz(probe.stone), minPlayers = probe.minPlayers}
	if type(probe.board) == "table" then
		out.board = {}
		for i = 1, math.min(#probe.board, 8) do
			out.board[#out.board + 1] = tostring(probe.board[i]):sub(1, 40)
		end
	end
	local r = probe.run
	if type(r) == "table" then
		out.run = {state = r.state, boss = r.boss, tester = r.tester and true or false, lives = r.lives, livesMax = r.livesMax, players = r.players,
			left = r.left, down = r.down and true or false, enraged = r.enraged and true or false, phase = r.phase, bossPos = xyz(r.bossPos),
			bossHp = r.bossHp, gate = xyz(r.gate)}
	end
	local g = probe.guide
	if type(g) == "table" then
		local reach = type(g.reach) == "table" and {tonumber(g.reach[1]) or 0, tonumber(g.reach[2]) or 0} or nil
		out.guide = {mode = g.mode, goal = xyz(g.goal), reach = reach, why = g.why and tostring(g.why):sub(1, 60) or nil, area = g.area}
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester rift [state | key [tier] | greater [g] | seal | fail | path | close] (O592; greater, seal and fail O671, TEST ONLY: a Greater Rift Key of g
-- (tier 15 + g), the bot's own run sealed by killing everything in it through the real death events, the bot's own run failed): a rift opened and walked like a person's. `key` puts a key of the tier (the highest the
-- level may open when none is named) into the backpack where the bot stands (it must be in a protection zone, as for a player); the bot
-- uses it itself; `state` is what the screen shows; `path` the way on foot to the guide's goal; `close` ends the bot's own run
function H.parseRift(arg)
	local usage = "usage: rift [state | key [tier] | greater [g] | seal | fail | path | close]"
	local what, rest = tostring(arg or ""):match("^%s*(%a*)%s*(%d*)%s*$")
	if not what then
		return nil, usage
	end
	if what == "" then
		what = "state"
	end
	what = what:lower()
	if what == "key" then
		local tier = tonumber(rest)
		if tier and (tier < 1 or tier > H.RIFT_MAX) then
			return nil, usage
		end
		return {what = "key", tier = tier}
	end
	if what == "greater" then   -- O671: a Greater Rift Key of g (1 = tier 16)
		local g = rest ~= "" and tonumber(rest) or 1
		if g < 1 or g > H.GREATER_MAX then
			return nil, usage
		end
		return {what = "greater", greater = g}
	end
	if rest ~= "" or (what ~= "state" and what ~= "path" and what ~= "close" and what ~= "seal" and what ~= "fail") then
		return nil, usage
	end
	return {what = what}
end

function H.riftAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, pos = xyz(probe.pos), pz = probe.pz and true or false,
		held = probe.held, keyClientId = probe.keyClientId, tier = probe.tier, keyShown = probe.keyShown}
	local r = probe.run
	if type(r) == "table" then
		out.run = {id = r.id, tier = r.tier, theme = r.theme and tostring(r.theme):sub(1, 30) or nil, kind = r.kind, state = r.state, boss = r.boss,
			killed = r.killed, total = r.total, bossAt = r.bossAt, left = r.left, lives = r.lives, players = r.players, floors = r.floors,
			entry = xyz(r.entry), bossPos = xyz(r.bossPos), monsters = r.monsters, bossHp = r.bossHp, links = r.links, greater = r.greater}
	end
	local g = probe.guide
	if type(g) == "table" then
		local reach = type(g.reach) == "table" and {tonumber(g.reach[1]) or 0, tonumber(g.reach[2]) or 0} or nil
		out.guide = {mode = g.mode, goal = xyz(g.goal), reach = reach, why = g.why and tostring(g.why):sub(1, 60) or nil, area = g.area, via = g.via}
		if type(g.use) == "table" then -- the ladder to use (O651): its tile, client id and place in the tile's stack
			out.guide.use = {x = g.use.x, y = g.use.y, z = g.use.z, clientId = g.use.clientId, stack = g.use.stack}
		end
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester tower [state | path | close] and !tester descent [state | path | close | sigil] (O595): the Infinity Tower and the Ember Descent as a
-- person sees them (the level rule, how a run is paid, the halls free, inside the floor or room, the monsters, the clock, who is in the run
-- and the guide), the path on foot to the guide's goal, the close of the bot's own run; `sigil` gives an Ember Sigil when the day's free
-- descent is used. The window's requests (enter, start, pick, ready, skip) are the bot's own
local function parseSolo(arg, system, words)
	local what = tostring(arg or ""):match("^%s*(%a*)%s*$")
	if what == "" then
		what = "state"
	end
	what = what and what:lower()
	if not (what and words[what]) then
		return nil, "usage: " .. system .. " [state | path | close" .. (words.sigil and " | sigil" or "") .. "]"
	end
	return what
end

function H.parseTower(arg)
	return parseSolo(arg, "tower", {state = true, path = true, close = true})
end

function H.parseDescent(arg)
	return parseSolo(arg, "descent", {state = true, path = true, close = true, sigil = true})
end

-- "trial [state | path | close | clear [N]]": `clear` (O685, TEST ONLY) sets the cleared tier of the family whose trial the bots cannot play
-- (a seals or marks stage); N is 0 to 3, the last tier by default. -> the word, and N for `clear`
function H.parseTrial(arg)
	local word, n = tostring(arg or ""):match("^%s*(clear)%s*(%d*)%s*$")
	if word then
		return "clear", n ~= "" and tonumber(n) or nil
	end
	return parseSolo(arg, "trial", {state = true, path = true, close = true})
end

local function soloGuide(g)
	if type(g) ~= "table" then
		return nil
	end
	local reach = type(g.reach) == "table" and {tonumber(g.reach[1]) or 0, tonumber(g.reach[2]) or 0} or nil
	return {mode = g.mode, goal = xyz(g.goal), reach = reach, why = g.why and tostring(g.why):sub(1, 60) or nil, area = g.area, skip = g.skip,
		offer = g.offer, card = g.card}
end

function H.towerAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, minLevel = probe.minLevel, pos = xyz(probe.pos), canEnter = probe.canEnter,
		free = probe.free, reserve = probe.reserve, bank = probe.bank, floorGold = probe.floorGold, inArena = probe.inArena and true or false}
	local r = probe.run
	if type(r) == "table" then
		out.run = {slot = r.slot, floor = r.floor, cleared = r.cleared, remaining = r.remaining, total = r.total, monsters = r.monsters,
			boss = r.boss and true or false, waiting = r.waiting and true or false, nextIn = r.nextIn, left = r.left, floorLeft = r.floorLeft,
			players = r.players, testers = r.testers, canSkip = r.canSkip and true or false, nextBoss = r.nextBoss and true or false}
	end
	out.guide = soloGuide(probe.guide)
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

function H.trialAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, minLevel = probe.minLevel, pos = xyz(probe.pos), pz = probe.pz and true or false,
		fight = probe.fight and true or false, free = probe.free, reserve = probe.reserve, bank = probe.bank, family = probe.family,
		familyName = probe.familyName and tostring(probe.familyName):sub(1, 40) or nil, cleared = probe.cleared, tier = probe.tier, maxTier = probe.maxTier,
		problem = probe.problem and tostring(probe.problem):sub(1, 90) or nil, puzzle = probe.puzzle and true or nil}
	if type(probe.picks) == "table" then -- O685: the held node of each pair
		out.picks = {tonumber(probe.picks[1]) or 0, tonumber(probe.picks[2]) or 0, tonumber(probe.picks[3]) or 0}
	end
	if type(probe.kinds) == "table" then
		out.kinds = {}
		for i = 1, math.min(#probe.kinds, 12) do
			out.kinds[#out.kinds + 1] = tostring(probe.kinds[i]):sub(1, 12)
		end
	end
	local r = probe.run
	if type(r) == "table" then
		out.run = {tier = r.tier, phase = r.phase, stage = r.stage, stageIdx = r.stageIdx, stages = r.stages, killed = r.killed, total = r.total,
			lives = r.lives, livesMax = r.livesMax, left = r.left, monsters = r.monsters, boss = r.boss, bossHp = r.bossHp, bossPos = xyz(r.bossPos),
			spell = r.spell and true or false}
	end
	out.guide = soloGuide(probe.guide)
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

function H.descentAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, minLevel = probe.minLevel, pos = xyz(probe.pos), pz = probe.pz and true or false,
		pay = probe.pay, payWhy = probe.payWhy and tostring(probe.payWhy):sub(1, 90) or nil, sigils = probe.sigils, free = probe.free,
		reserve = probe.reserve, bank = probe.bank, fight = probe.fight and true or false}
	local r = probe.run
	if type(r) == "table" then
		local offer = type(r.offer) == "table" and {id = r.offer.id, cards = r.offer.cards, curse = r.offer.curse and true or false, left = r.offer.left} or nil
		local boss = type(r.boss) == "table" and {pos = xyz(r.boss.pos), hp = r.boss.hp} or nil
		out.run = {id = r.id, slot = r.slot, room = r.room, rooms = r.rooms, kind = r.kind, state = r.state, depth = r.depth, wave = r.wave, waves = r.waves,
			monsters = r.monsters, alive = r.alive, left = r.left, weekly = r.weekly and true or false, players = r.players, testers = r.testers,
			embers = r.embers, offer = offer, ready = r.ready and true or false, boss = boss}
	end
	out.guide = soloGuide(probe.guide)
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester ascended [state | sigil [kind] | path | close] and !tester omen [state | key [kind] | path | close] (O599): the Ascended Omen
-- arenas and the Omen Key arenas as a person sees them. `sigil` / `key` is the TEST ONLY grant (a tester only, logged); `path` the way on
-- foot to the guide's goal inside; `close` the bot's own run. The sigil / key is used by the bot itself, like a hotkey.
local function parseGrant(arg, system, word)
	local usage = "usage: " .. system .. " [state | " .. word .. " [kind] | path | close]"
	local what, rest = tostring(arg or ""):match("^%s*(%a*)%s*(%a*)%s*$")
	if not what then
		return nil, usage
	end
	what = what == "" and "state" or what:lower()
	if what == word then
		return {what = word, kind = rest ~= "" and rest:lower() or nil}
	end
	if rest ~= "" or (what ~= "state" and what ~= "path" and what ~= "close") then
		return nil, usage
	end
	return {what = what}
end

function H.parseAscended(arg)
	return parseGrant(arg, "ascended", "sigil")
end

function H.parseOmen(arg)
	return parseGrant(arg, "omen", "key")
end

function H.ascendedAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, pos = xyz(probe.pos), pz = probe.pz and true or false,
		fight = probe.fight and true or false, free = probe.free, reserve = probe.reserve, enabled = probe.enabled ~= false,
		held = probe.held and true or false, sigilKind = probe.sigilKind, sigilClientId = probe.sigilClientId}
	if type(probe.kinds) == "table" then
		out.kinds = {}
		for i = 1, math.min(#probe.kinds, 6) do
			local k = probe.kinds[i]
			out.kinds[#out.kinds + 1] = {key = tostring(k.key):sub(1, 20), minLevel = k.minLevel}
		end
	end
	local r = probe.run
	if type(r) == "table" then
		out.run = {id = r.id, kind = r.kind, boss = r.boss, state = r.state, tester = r.tester and true or false, lives = r.lives,
			livesMax = r.livesMax, players = r.players, testers = r.testers, left = r.left, down = r.down and true or false, gateIn = r.gateIn,
			enraged = r.enraged and true or false, phase = r.phase, bossPos = xyz(r.bossPos), bossHp = r.bossHp, gate = xyz(r.gate), adds = r.adds}
	end
	out.guide = soloGuide(probe.guide)
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester pinnacle [state | set [boss] | path | close] (O678): the pinnacle bosses as a person sees them (ChaosPinnacle.probe)
function H.parsePinnacle(arg)
	return parseGrant(arg, "pinnacle", "set")
end

function H.pinnacleAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside, level = probe.level, pos = xyz(probe.pos), pz = probe.pz and true or false, fight = probe.fight and true or false,
		free = probe.free, reserve = probe.reserve, enabled = probe.enabled ~= false, focus = probe.focus}
	if type(probe.bosses) == "table" then
		out.bosses = {}
		for i = 1, math.min(#probe.bosses, 6) do
			local b = probe.bosses[i]
			out.bosses[#out.bosses + 1] = {key = tostring(b.key):sub(1, 20), minLevel = b.minLevel, ready = b.ready and true or false,
				open = b.open and true or false, kills = b.kills, have = type(b.have) == "table" and {b.have[1], b.have[2], b.have[3], b.have[4]} or nil}
		end
	end
	local r = probe.run
	if type(r) == "table" then
		out.run = {id = r.id, kind = r.kind, boss = r.boss, state = r.state, tester = true, players = r.players, testers = r.testers, size = r.size,
			falls = r.falls, left = r.left, bossPos = xyz(r.bossPos), bossHp = r.bossHp, bossHealth = r.bossHealth, bossMax = r.bossMax,
			sinceBoss = r.sinceBoss, gate = xyz(r.gate)}
	end
	out.guide = soloGuide(probe.guide)
	-- O683: the mark pending now (ms to the hit, its names, whether the bot stands on it) and the tally of the telegraphs so far (fired, exposed
	-- players, taken, per name): the bot's check reads the share of marks taken
	local d = probe.danger
	if type(d) == "table" then
		local labels = {}
		for i = 1, math.min(#(d.labels or {}), 3) do
			labels[i] = tostring(d.labels[i]):sub(1, 24)
		end
		out.danger = {left = d.left, labels = labels, count = d.count, here = d.here and true or false}
		if type(d.steps) == "table" then   -- O684: the way to the goal the server planned, (dx, dy) steps from the bot's tile, at most 12
			out.danger.steps = {}
			for i = 1, math.min(#d.steps, 12) do
				local st = d.steps[i]
				out.danger.steps[i] = {tonumber(st[1]) or 0, tonumber(st[2]) or 0}
			end
		end
	end
	local y = probe.tally
	if type(y) == "table" then
		out.tally = {fired = y.fired, exposed = y.exposed, taken = y.taken, by = {}}
		local n = 0
		for label, row in pairs(type(y.by) == "table" and y.by or {}) do
			n = n + 1
			if n <= 6 then
				out.tally.by[tostring(label):sub(1, 24)] = {fired = row.fired, exposed = row.exposed, taken = row.taken}
			end
		end
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester gear [state | set] (O681): the armour and the weapon of the equipment sets that fit the bot's class and level, as a person who farmed the
-- level's drops wears them. `state` reads (what is worn, what the plan would put on), `set` is the TEST ONLY grant (a tester only, logged): one
-- Rare piece of item level = the level for the helmet, armour, legs and the weapon slot, worn at once. O693: `extras` does the rest of the sets' list
-- (boots, amulet, ring, shield / spellbook / quiver, and the bow, crossbow, wand or rod of the archers and casters), `growth` the weapon touch, `orbs` the
-- bench results, `gems` the sockets and gems; all TEST ONLY like `set` (H.gearExtrasPlan, H.gemPlan, H.ORB_PLAN below).
function H.parseGear(arg)
	local usage = "usage: gear [state | set [rarity] | extras [rarity] | growth | orbs | gems [WORDS;WORDS]]"
	local what, rest = tostring(arg or ""):match("^%s*(%a*)%s*(.-)%s*$")
	if not what then
		return nil, usage
	end
	what = what == "" and "state" or what:lower()
	if what == "gems" then
		-- O693: the words of the spells the class plays (the rotation), `;` apart: their element picks the gem
		local words = {}
		if rest ~= "" then
			if #rest > 120 or not rest:match("^[%a; ]+$") then
				return nil, usage
			end
			for w in rest:gmatch("[^;]+") do
				w = w:match("^%s*(.-)%s*$")
				if w ~= "" then
					words[#words + 1] = w:lower()
				end
			end
		end
		return {what = "gems", words = words}
	end
	if what ~= "state" and what ~= "set" and what ~= "extras" and what ~= "growth" and what ~= "orbs" then
		return nil, usage
	end
	if rest ~= "" and not rest:match("^%d+$") then
		return nil, usage
	end
	local rarity = rest ~= "" and tonumber(rest) or nil
	if rarity and (what == "state" or what == "growth" or what == "orbs") then
		return nil, usage
	end
	-- O685: the stored rarity id of the pieces `set` makes (1 Common, 2 Uncommon, 3 Magic, 4 Rare, 5 Legendary, 10 Divine; data/lib/chaos_rarity.lua), default 3
	if rarity and not (rarity >= 1 and rarity <= 5 or rarity == 10) then
		return nil, usage
	end
	return {what = what, rarity = rarity}
end

H.GEAR_ARMOUR = {helmet = true, armor = true, legs = true}
H.GEAR_WEAPON = {sword = true, axe = true, club = true}

-- the power of a set weapon: attack plus the element damage (spell_scaling_config.lua weaponElement 1, O679), the stats of items.xml
function H.gearWeaponPower(stats)
	local power = 0
	stats = type(stats) == "table" and stats or {}
	for key, value in pairs(stats) do
		if type(value) == "number" and (key == "attack" or tostring(key):sub(1, 7) == "element") then
			power = power + value
		end
	end
	if type(stats.wandMin) == "number" and type(stats.wandMax) == "number" then
		power = power + (stats.wandMin + stats.wandMax) / 2 -- O693: a wand or rod hits for the middle of its range
	end
	return power
end

local function gearClassOk(piece, className)
	local list = piece.classes
	if type(list) ~= "table" or #list == 0 then
		return true
	end
	for _, c in ipairs(list) do
		if c == className then
			return true
		end
	end
	return false
end

-- pieces: the rows of chaos_gear_sets_items.lua (id, kind, fit, level, name, classes, stats). -> {helmet = row, armor = row, legs = row, weapon = row}:
-- per slot the piece of the highest level the character may wear (level <= `level`, class listed), the armour value (a weapon: its power) first,
-- the level, a one-handed weapon (the quicker attack) over a two-handed of the same power, then the lower id (a fixed answer)
function H.gearPlan(pieces, className, level)
	local best, score = {}, {}
	for _, p in ipairs(type(pieces) == "table" and pieces or {}) do
		if type(p) == "table" and tonumber(p.level) and p.level <= (tonumber(level) or 0) and gearClassOk(p, className) then
			local slot = H.GEAR_ARMOUR[p.kind] and p.kind or (H.GEAR_WEAPON[p.kind] and "weapon") or nil
			if slot then
				local stats = type(p.stats) == "table" and p.stats or {}
				local s = slot == "weapon" and H.gearWeaponPower(stats) or (tonumber(stats.armor) or 0)
				local row = {s, p.level, p.fit == "2" and 0 or 1, -(tonumber(p.id) or 0)}
				local old = score[slot]
				local better = false
				if not old then
					better = true
				else
					for i = 1, 4 do
						if row[i] ~= old[i] then
							better = row[i] > old[i]
							break
						end
					end
				end
				if better then
					best[slot], score[slot] = p, row
				end
			end
		end
	end
	return best
end

-- O695: every piece that fits the class and level, best first, per slot (the order H.gearPlan picks its best by): the pieces after the first are what
-- `gear set` tries when the best one cannot be made (an id the installed items do not have)
function H.gearRanked(pieces, className, level)
	local by = {}
	for _, p in ipairs(type(pieces) == "table" and pieces or {}) do
		if type(p) == "table" and tonumber(p.level) and p.level <= (tonumber(level) or 0) and gearClassOk(p, className) then
			local slot = H.GEAR_ARMOUR[p.kind] and p.kind or (H.GEAR_WEAPON[p.kind] and "weapon") or nil
			if slot then
				local stats = type(p.stats) == "table" and p.stats or {}
				local sc = slot == "weapon" and H.gearWeaponPower(stats) or (tonumber(stats.armor) or 0)
				by[slot] = by[slot] or {}
				by[slot][#by[slot] + 1] = {row = {sc, p.level, p.fit == "2" and 0 or 1, -(tonumber(p.id) or 0)}, p = p}
			end
		end
	end
	local out = {}
	for slot, list in pairs(by) do
		table.sort(list, function(a, b)
			for i = 1, 4 do
				if a.row[i] ~= b.row[i] then
					return a.row[i] > b.row[i]
				end
			end
			return false
		end)
		out[slot] = {}
		for i, e in ipairs(list) do
			out[slot][i] = e.p
		end
	end
	return out
end

-- ---------------------------------------------------------------- O693 the rest of the gear (TEST ONLY)
-- `gear extras`: what a character of the level wears besides the four pieces of `gear set`, from the same list of the equipment sets (and the archery
-- config's quivers). boots / amulet / ring: the piece of the highest armour the class may wear at the level. offhand: a shield or a spellbook (the
-- classes the sets list one for), else for an archer the quiver of the highest level <= the character's. ranged: the bow, crossbow, wand or rod of the
-- most power (a class the sets list one for), the weapon of a class whose `gear set` has none. weapon1h: for a class that wears a shield the best
-- one-handed melee weapon, because a shield does not go with a two-handed one.
H.GEAR_RANGED = {bow = true, crossbow = true, wand = true, rod = true}
H.GEAR_OFFHAND = {shield = true, spellbook = true}
H.GEAR_JEWEL = {boots = true, amulet = true, ring = true}

local function rowBetter(a, b)
	for i = 1, #a do
		if a[i] ~= b[i] then
			return a[i] > b[i]
		end
	end
	return false
end

local function stat(stats, key)
	return type(stats) == "table" and tonumber(stats[key]) or 0
end

-- pieces: the rows of chaos_gear_sets_items.lua; quivers: {[server id] = {level, implicit}} (chaos_archery_config.lua quivers) or nil
function H.gearExtrasPlan(pieces, className, level, quivers)
	level = tonumber(level) or 0
	local best, score = {}, {}
	local function offer(slot, p, row)
		if not score[slot] or rowBetter(row, score[slot]) then
			best[slot], score[slot] = p, row
		end
	end
	for _, p in ipairs(type(pieces) == "table" and pieces or {}) do
		if type(p) == "table" and tonumber(p.level) and p.level <= level and gearClassOk(p, className) then
			local id = -(tonumber(p.id) or 0)
			local kind = p.kind
			if H.GEAR_JEWEL[kind] then
				offer(kind, p, {stat(p.stats, "armor"), p.level, id})
			elseif H.GEAR_OFFHAND[kind] then
				offer("offhand", p, {stat(p.stats, "defense"), p.level, id})
			elseif H.GEAR_RANGED[kind] then
				offer("ranged", p, {H.gearWeaponPower(p.stats), p.level, id})
			elseif H.GEAR_WEAPON[kind] and p.fit ~= "2" then
				offer("weapon1h", p, {H.gearWeaponPower(p.stats), p.level, id})
			end
		end
	end
	if not best.offhand and best.ranged and (best.ranged.kind == "bow" or best.ranged.kind == "crossbow") and type(quivers) == "table" then
		local top, topLevel
		for id, q in pairs(quivers) do
			local lv = type(q) == "table" and tonumber(q[1]) or nil
			if lv and lv <= level and (not topLevel or lv > topLevel or (lv == topLevel and id < top)) then
				top, topLevel = id, lv
			end
		end
		if top then
			best.offhand = {id = top, kind = "quiver", level = topLevel, name = "quiver", fit = ""}
		end
	end
	if not (best.offhand and best.offhand.kind == "shield") then
		best.weapon1h = nil -- the one-handed weapon is only wanted next to a shield
	end
	return best
end

-- gems. The tier: the best quality a drop of the level can be (chaos_gems_config.lua drop.levelWeights: the last tier with a weight), which every
-- character above level 300 can also make by combining three into one. The type per socket, by the slot group of the item (chaos_gems.lua groupOf):
--   weapon  the gem of the class's element where one gives that element's damage on a weapon (fire ruby, ice sapphire, earth emerald, holy diamond);
--           else the first socket crit (amethyst) and the rest attack speed (topaz): the offensive themes of a weapon
--   armour  max health (the ruby): the one effect of the armour group every class wants against a boss hit
--   jewel   the gem of the class's element where it gives that damage on jewellery (death amethyst, energy topaz, physical onyx); else ice resistance
--           (the sapphire): the Malgrath fights of O685 took 136 of 304 big hits as ice
H.GEM_ELEMENTS = {"fire", "ice", "earth", "holy", "death", "energy", "physical"}
H.GEM_JEWEL_RES = "res_ice"

function H.gemTier(weights)
	local tier = 1
	for i, w in ipairs(type(weights) == "table" and weights or {}) do
		if (tonumber(w) or 0) > 0 then
			tier = i
		end
	end
	return tier
end

-- the element most of the class's attack spells have: `spells` = {{element = "fire"}, ...} (the rotation, or every attack spell the class casts)
function H.gemElement(spells)
	local count = {}
	for _, s in ipairs(type(spells) == "table" and spells or {}) do
		local e = type(s) == "table" and s.element
		if type(e) == "string" then
			e = e:lower()
			count[e] = (count[e] or 0) + 1
		end
	end
	local pick, most = nil, 0
	for _, e in ipairs(H.GEM_ELEMENTS) do
		if (count[e] or 0) > most then
			pick, most = e, count[e]
		end
	end
	return pick
end

local function typeWith(types, group, effect)
	for i, t in ipairs(type(types) == "table" and types or {}) do
		local g = t[group]
		if type(g) == "table" and g.effect == effect then
			return i
		end
	end
	return nil
end

-- -> a list of gem type indexes, one per socket (a type index of chaos_gems_config.lua types)
function H.gemPlan(types, group, element, sockets)
	local out = {}
	local pick1, pick2
	if group == "weapon" then
		pick1 = element and typeWith(types, "weapon", "dmg_" .. element)
		if not pick1 then
			pick1, pick2 = typeWith(types, "weapon", "crit"), typeWith(types, "weapon", "attackspeed")
		end
	elseif group == "armour" then
		pick1 = typeWith(types, "armour", "maxhealth")
	elseif group == "jewel" then
		pick1 = element and typeWith(types, "jewel", "dmg_" .. element) or nil
		pick1 = pick1 or typeWith(types, "jewel", H.GEM_JEWEL_RES)
	end
	for i = 1, tonumber(sockets) or 0 do
		out[i] = (i > 1 and pick2) or pick1
	end
	return out
end

-- the bench results of a geared character (`gear orbs`): not a perfect roll. Whetstones to this quality (the cap of every rarity under Divine; a
-- Divine piece can go to 30), one Orb of Tempering on every piece (new values inside the tiers), one Ember Orb (one modifier up one tier) on the
-- weapon and the armour. No Orb of Fate, Void or Ruin: those are gambles, and the piece keeps the modifiers its drop rolled.
H.ORB_PLAN = {quality = 20, tempering = 1, ember = {weapon = 1, armor = 1}}

-- the level 800 buff spells of the line spell quests (quest 2 of each line, spellquest_config.lua lines; numbers quest_buffs_config.lua)
H.BUFF_SPELLS = {"Ironbound Oath", "Unblinking Gaze", "Veil of Whispers", "Shroud of Knives", "Dirge of the Legion", "Lotus Stance", "Mantle of Dawn"}

function H.isBuffSpell(name)
	for _, n in ipairs(H.BUFF_SPELLS) do
		if n == name then
			return true
		end
	end
	return false
end

-- the answer of `gear`: the plan and what is worn, cut down (the worn: {slot name = {id, il}})
function H.gearAnswer(plan, worn, extra)
	local out = {plan = {}, worn = {}}
	for slot, p in pairs(type(plan) == "table" and plan or {}) do
		out.plan[slot] = {id = p.id, name = tostring(p.name or ""):sub(1, 40), level = p.level, fit = p.fit}
	end
	for slot, w in pairs(type(worn) == "table" and worn or {}) do
		out.worn[slot] = {id = w.id, il = w.il}
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- the omen answer is the rift's (the arena is a rift slot) with the omen kind of the run
function H.omenAnswer(probe, extra)
	local out = H.riftAnswer(probe, extra)
	if type(probe) == "table" and type(probe.run) == "table" then
		out.run = out.run or {}
		out.run.omen = probe.run.omen
	end
	return out
end

-- !tester bounty [state | where NAME | path] (O599): the bounty board as a person sees it and "where does monster X spawn". `state` lists the
-- contracts the bot holds and the ones a hunt mark lists (the smallest first); `where NAME` the hunt marks that list a monster and the nearest;
-- `path` the way on foot to the guide's goal (the monster in sight, else the hunt). The window's requests (accept, abandon) are the bot's own.
function H.parseBounty(arg)
	local usage = "usage: bounty [state | where NAME | path]"
	local what, rest = tostring(arg or ""):match("^%s*(%a*)%s*(.-)%s*$")
	if not what then
		return nil, usage
	end
	what = what == "" and "state" or what:lower()
	if what == "where" then
		if rest == "" or #rest > 40 or not rest:match("^[%a' %-]+$") then
			return nil, usage
		end
		return {what = "where", name = rest}
	end
	if rest ~= "" or (what ~= "state" and what ~= "path") then
		return nil, usage
	end
	return {what = what}
end

function H.bountyAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {level = probe.level, pos = xyz(probe.pos), day = probe.day, maxActive = probe.maxActive, target = probe.target, active = {}, candidates = {}}
	for i = 1, math.min(#(probe.active or {}), 8) do
		local a = probe.active[i]
		out.active[#out.active + 1] = {key = tostring(a.key):sub(1, 12), name = tostring(a.name):sub(1, 40), progress = a.progress, required = a.required, status = a.status}
	end
	for i = 1, math.min(#(probe.candidates or {}), 6) do
		local c = probe.candidates[i]
		out.candidates[#out.candidates + 1] = {key = tostring(c.key):sub(1, 12), name = tostring(c.name):sub(1, 40), count = c.count, level = c.level,
			distance = c.distance, mark = c.mark and {x = c.mark.x, y = c.mark.y, z = c.mark.z, n = tostring(c.mark.n):sub(1, 70)} or nil}
	end
	local w = probe.where
	if type(w) == "table" then
		out.where = {name = tostring(w.name):sub(1, 40), marks = w.marks, distance = w.distance,
			nearest = w.nearest and {x = w.nearest.x, y = w.nearest.y, z = w.nearest.z, n = tostring(w.nearest.n):sub(1, 70)} or nil}
	end
	out.guide = soloGuide(probe.guide)
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester mainquest [state] (O599): the main quest as a person sees it on the Next Goals tracker: the state, the open step, its first condition,
-- the progress and where to go (an NPC name or a position: the bot walks there with `path npc NAME` / `path pos X Y Z`), and what a bot can play
-- of it (`plan`: talk | visit | kill | skip with the reason)
function H.parseMainQuest(arg)
	local what = tostring(arg or ""):match("^%s*(%a*)%s*$")
	if what == "" then
		what = "state"
	end
	what = what and what:lower()
	if what ~= "state" then
		return nil, "usage: mainquest [state]"
	end
	return what
end

function H.mainQuestAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {enabled = probe.enabled ~= false, level = probe.level, pos = xyz(probe.pos), staff = probe.staff and true or false, state = probe.state,
		active = probe.active and true or false, done = probe.done and true or false, step = probe.step, steps = probe.steps,
		key = probe.key and tostring(probe.key):sub(1, 30) or nil, stepLevel = probe.stepLevel, running = probe.running, progress = probe.progress,
		target = probe.target, ready = probe.ready, conds = probe.conds}
	local c = probe.cond
	if type(c) == "table" then
		local mons = {}
		for i = 1, math.min(#(c.mons or {}), 4) do
			mons[i] = tostring(c.mons[i]):sub(1, 30)
		end
		out.cond = {kind = c.kind, mons = mons, target = c.target, label = c.label and tostring(c.label):sub(1, 40) or nil, radius = c.radius,
			pos = xyz(c.pos), bring = c.bring and tostring(c.bring):sub(1, 20) or nil, flag = c.flag and tostring(c.flag):sub(1, 20) or nil,
			stat = c.stat and tostring(c.stat):sub(1, 24) or nil}
	end
	local w = probe.where
	if type(w) == "table" then
		out.where = {k = w.k, name = w.name and tostring(w.name):sub(1, 40) or nil, label = w.label and tostring(w.label):sub(1, 40) or nil, pos = xyz(w.pos)}
	end
	local pl = probe.plan
	if type(pl) == "table" then
		out.plan = {action = pl.action, reason = pl.reason and tostring(pl.reason):sub(1, 90) or nil, label = pl.label and tostring(pl.label):sub(1, 40) or nil,
			target = pl.target, radius = pl.radius, flag = pl.flag and tostring(pl.flag):sub(1, 20) or nil, stat = pl.stat and tostring(pl.stat):sub(1, 24) or nil,
			cond = pl.cond}
		if type(pl.monsters) == "table" then
			out.plan.monsters = {}
			for i = 1, math.min(#pl.monsters, 4) do
				out.plan.monsters[i] = tostring(pl.monsters[i]):sub(1, 30)
			end
		end
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- O650: the Nemesis, the daily reward, the Chronicle, Vael Ashmourn, the treasure goblin and the invasions as a person sees them.
--   !tester nemesis [state | born | appear | path | close]     born / appear are the TEST ONLY grants (a tester only, logged)
--   !tester daily [state]            the account's daily (taken, slot, the value the window's `calim` sends, the reward and how many the bot holds)
--   !tester chronicle [state]        the season, the open chapter and its goals, `counted` and `testersListed` (the rule: a tester is in no book)
--   !tester vael [state | enter | path | close]   enter is the TEST ONLY door of the boss's spell trial (a tester from level 500, logged)
--   !tester goblin [state | spawn | path | close]  spawn is a treasure goblin of the bot's own (TEST ONLY, only while no player is near)
--   !tester invasion [state | path]  the running invasion, the invader nearest, `credited` (false for a tester) and the hits cancelled
-- The answers are the probes' tables cut down: scalars only (a text at most 90 characters), tables up to three levels, at most 12 rows a list.
local function parseWords(arg, system, words)
	local usage = "usage: " .. system .. " [state" .. (#words > 1 and (" | " .. table.concat(words, " | ", 2)) or "") .. "]"
	local what = tostring(arg or ""):match("^%s*(%a*)%s*$")
	if what == nil then
		return nil, usage
	end
	what = what == "" and "state" or what:lower()
	for _, w in ipairs(words) do
		if w == what then
			return what
		end
	end
	return nil, usage
end

function H.parseNemesis(arg)
	return parseWords(arg, "nemesis", {"state", "born", "appear", "path", "close"})
end

function H.parseDaily(arg)
	return parseWords(arg, "daily", {"state"})
end

function H.parseChronicle(arg)
	return parseWords(arg, "chronicle", {"state"})
end

function H.parseVael(arg)
	return parseWords(arg, "vael", {"state", "enter", "path", "close"})
end

function H.parseGoblin(arg)
	return parseWords(arg, "goblin", {"state", "spawn", "path", "close"})
end

-- !tester explode [state | run | join NAME] (O669; join O671): `join NAME` puts this tester on a free tile next to the tester NAME (the stranger of the
-- loot test stands beside the owner's loot); a name that is not a tester is refused by the engine side
function H.parseExplode(arg)
	local who = tostring(arg or ""):match("^%s*[jJ][oO][iI][nN]%s+(.-)%s*$")
	if who and who ~= "" then
		return "join", who
	end
	local what = parseWords(arg, "explode", {"state", "run", "set", "bag", "pouch", "rarity"})
	if not what then
		return nil, "usage: explode [state | run | set | bag | pouch | rarity | join NAME]"
	end
	return what
end

function H.parsePocket(arg)
	return parseWords(arg, "pocket", {"state", "path", "close"})
end

-- the pocket answer: the bosses the bot may open now (a charge left, the level), the ones with a boss passive point it does not hold first, then
-- by level, at most 8; inside the run and the guide as for the other boss arenas
H.POCKET_ROWS = 8
function H.pocketAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, pos = xyz(probe.pos), pz = probe.pz and true or false,
		fight = probe.fight and true or false, enabled = probe.enabled ~= false, free = probe.free, reserve = probe.reserve}
	if type(probe.points) == "table" then
		out.points = {got = probe.points.got, total = probe.points.total}
	end
	local usable = {}
	for _, b in ipairs(type(probe.bosses) == "table" and probe.bosses or {}) do
		if type(b) == "table" and b.ok and (tonumber(b.left) or 0) > 0 then
			usable[#usable + 1] = b
		end
	end
	-- O661: the boss's own level (`bl`, pocketboss.lua probe) against the bot's: a level 600 bot was sent into a level 2400 boss (the pockets of the
	-- raid category all open at 150) and was carried out by a lethal hit 10 s later. A boss at or under the bot's level first, the highest of them
	-- first (the fairest fight), then a point it lacks; a row with no `bl` (an old probe) sorts as before
	local lvl = tonumber(probe.level)
	local function over(e)
		return (lvl and tonumber(e.bl) and tonumber(e.bl) > lvl) and 1 or 0
	end
	table.sort(usable, function(a, b)
		if over(a) ~= over(b) then
			return over(a) < over(b)
		end
		local am = a.point and not a.point.got and 0 or 1
		local bm = b.point and not b.point.got and 0 or 1
		if am ~= bm then
			return am < bm
		end
		if tonumber(a.bl) and tonumber(b.bl) and a.bl ~= b.bl then
			return a.bl > b.bl
		end
		if (a.level or 0) ~= (b.level or 0) then
			return (a.level or 0) < (b.level or 0)
		end
		return tostring(a.key) < tostring(b.key)
	end)
	out.bosses = {}
	for i = 1, math.min(#usable, H.POCKET_ROWS) do
		local b = usable[i]
		out.bosses[#out.bosses + 1] = {key = tostring(b.key):sub(1, 40), name = tostring(b.name):sub(1, 40), category = b.category, level = b.level, bl = tonumber(b.bl),
			left = b.left, point = b.point and {id = b.point.id, got = b.point.got and true or false} or nil}
	end
	out.usable = #usable
	local r = probe.run
	if type(r) == "table" then
		out.run = {id = r.id, key = r.key and tostring(r.key):sub(1, 40) or nil, name = r.name and tostring(r.name):sub(1, 40) or nil,
			category = r.category, state = r.state, boss = r.boss, left = r.left, players = r.players, testers = r.testers, slot = r.slot,
			bossPos = xyz(r.bossPos), bossHp = r.bossHp, bossMax = r.bossMax, bossNow = r.bossNow, inArena = r.inArena and true or false, tester = r.tester and true or false}
	end
	out.guide = soloGuide(probe.guide)
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester wsmap [state | enter [tier] | path | close] (O651): a waystone map walked by a bot. `enter` is the TEST ONLY stand-in of the device's pads and
-- teleport (base code): a plain run of the tier on a free map and the bot on its arrival tile
H.WSMAP_MAX = 25   -- O671: the waystone tiers of O666 (XVI-XXV, the deep band) are maps a tester may open
function H.parseWsMap(arg)
	local usage = "usage: wsmap [state | enter [tier] | path | close]"
	local what, rest = tostring(arg or ""):match("^%s*(%a*)%s*(%d*)%s*$")
	if not what then
		return nil, usage
	end
	what = what == "" and "state" or what:lower()
	if what == "enter" then
		local tier = tonumber(rest)
		if tier and (tier < 1 or tier > H.WSMAP_MAX) then
			return nil, usage
		end
		return {what = "enter", tier = tier}
	end
	if rest ~= "" or (what ~= "state" and what ~= "path" and what ~= "close") then
		return nil, usage
	end
	return {what = what}
end

function H.wsmapAnswer(probe, extra)
	probe = type(probe) == "table" and probe or {}
	local out = {inside = probe.inside and true or false, level = probe.level, pos = xyz(probe.pos), minLevel = probe.minLevel, kills = probe.kills,
		arrivals = probe.arrivals, free = probe.free, freeTier = probe.freeTier, freeTierLevel = probe.freeTierLevel, why = probe.why and tostring(probe.why):sub(1, 70) or nil, inMap = probe.inMap,
		enabled = probe.enabled ~= false}
	local r = probe.run
	if type(r) == "table" then
		out.run = {map = r.map, tier = r.tier, tierLevel = r.tierLevel, since = r.since, left = r.left, players = r.players, monsters = r.monsters,
			monsterLevel = r.monsterLevel, nearest = xyz(r.nearest), nearestHp = r.nearestHp, active = r.active,
			boss = type(r.boss) == "table" and {pos = xyz(r.boss.pos), hp = r.boss.hp} or nil}
	end
	out.guide = soloGuide(probe.guide)
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

function H.parseInvasion(arg)
	return parseWords(arg, "invasion", {"state", "path"})
end

-- O652: PvP among the testers and the tester copies of the key bosses.
--   !tester pvp [state | path]       the PvP place the bot stands in, the foe (only a tester, only in a place the rules allow), the hits a rule
--                                    cancelled, the arena / battleground / Marches views and the testers in the season rows (0); path: on foot to the foe
--   !tester boss [state | spawn | path | close]   spawn is a copy of a key boss for the bot (TEST ONLY, only while no player is near and no lair is
--                                    near); state gives its telegraph marks, the safe tile (guide `dodge`), the kills, the boss points, `listed`
function H.parsePvp(arg)
	return parseWords(arg, "pvp", {"state", "path", "aim"})
end

-- "boss [state | spawn | path | close | back]" (back: O992) and, O981 b, "boss state NAME" / "boss spawn NAME" (a part of a boss's name: the copy of that boss, an
-- act boss too, testers_boss.lua B.pick). -> what, nil, name (nil when none) | nil, usage
function H.parseBoss(arg)
	local text = tostring(arg or "")
	local word, rest = text:match("^%s*(%a+)%s+(.-)%s*$")
	if word and rest ~= "" and (word:lower() == "state" or word:lower() == "spawn") then
		if #rest > 40 or not rest:match("^[%w%s',%-\128-\255]+$") then
			return nil, "usage: boss [state | spawn | path | close | back] [NAME]"
		end
		return word:lower(), nil, rest
	end
	local what, usage = parseWords(arg, "boss", {"state", "spawn", "path", "close", "back"})
	if not what then
		return nil, usage .. " [NAME]"
	end
	return what
end

-- O652: the foe a tester aims at inside a PvP place. `list`: {{pos = {x, y, z}, tester = bool, foe = bool, health = n, id = n}} of the players in
-- sight, `foe` the answer of ChaosTesters.pvpFoe (both testers, the switch on, one place, the place's own rule). Only a foe is ever picked, never a
-- player: a list with no foe gives nil. The nearest on the same floor within `range`, the lowest health first among equals.
function H.pvpTarget(origin, list, range)
	local best
	for _, c in ipairs(list or {}) do
		if c.tester == true and c.foe == true and c.pos and c.pos.z == origin.z and (c.health or 1) > 0 then
			local d = math.max(math.abs(c.pos.x - origin.x), math.abs(c.pos.y - origin.y))
			if d <= range and (not best or d < best.d or (d == best.d and (c.health or 0) < (best.c.health or 0))) then
				best = {c = c, d = d}
			end
		end
	end
	return best and best.c or nil
end

-- O655: the class ascension and the gathering as a person sees them.
--   !tester ascend [state | proof | path | close]   the Ascendant Oracle's quest (stage, proof, trial, the choices and the class lock); `proof` is the TEST ONLY
--                                                   credit of the Proof of Strength (a tester only, logged), `path` the way to the guardian inside the trial,
--                                                   `close` the end of the bot's own trial
--   !tester gather [state | path]                   the gathering tools the bot carries, the nearest node that is ready for it, the way on foot next to it
function H.parseAscend(arg)
	return parseWords(arg, "ascend", {"state", "proof", "path", "close"})
end

function H.parseGather(arg)
	return parseWords(arg, "gather", {"state", "path", "corpse", "water"})
end

-- O810: the base crafting tables as a person sees them (tester_craft.py, the bots' crafting and professions).
--   !tester craft [state | path] [CATEGORY]   the nearest crafting table (of CATEGORY when named) within CRAFT_REACH tiles on the bot's floor, its
--                                             category, client id and place in the tile's stack (the use packet), the seven crafting skills, the gold
--                                             carried and in the bank; `path` the way on foot next to it
--   !tester craft count ID                     how many of server item ID the bot carries (the product of a craft, read back)
-- The use of the table, the recipe list and the craft are the bot's own packets (extended opcode 91). Nothing is given or moved.
H.COMMANDS.craft = true
H.COMMANDS.foes = true -- O1053
H.CRAFT_REACH = 14
-- the action ids of the base crafting tables (data/scripts/customs/crafting/1crafting_mod.lua categoryAIDs) and the skill of each category
H.CRAFT_AIDS = {[38820] = "herbalist", [38821] = "woodcutting", [38822] = "mining", [38823] = "generalcrafting", [38824] = "jewelsmith",
	[38825] = "armorsmith", [38826] = "weaponsmith"}
H.CRAFT_SKILLS = {generalcrafting = 7, woodcutting = 8, mining = 9, herbalist = 10, armorsmith = 11, weaponsmith = 12, jewelsmith = 13}

function H.parseCraft(arg)
	local usage = "usage: craft [state | path] [category] | count ID"
	local words = {}
	for w in tostring(arg or ""):gmatch("%S+") do
		words[#words + 1] = w:lower()
	end
	if #words > 2 then
		return nil, usage
	end
	local what = words[1] or "state"
	if what == "count" then
		local id = tonumber(words[2])
		if not id or id < 100 or id > 65535 or id ~= math.floor(id) then
			return nil, usage
		end
		return {what = "count", id = id}
	end
	if H.CRAFT_SKILLS[what] and not words[2] then
		return {what = "state", cat = what}
	end
	if what ~= "state" and what ~= "path" then
		return nil, usage
	end
	local cat = words[2]
	if cat and not H.CRAFT_SKILLS[cat] then
		return nil, usage
	end
	return {what = what, cat = cat}
end

-- the nearest crafting table round `here` (a position) within `reach` tiles on its floor: {cat, aid, id, pos, stackpos, d} or nil.
-- itemsAt(x, y, z) -> a list of {aid, id, stackpos} of the items on that tile (the engine file reads the tile); cat: only that category
function H.craftScan(here, reach, itemsAt, cat)
	for d = 0, reach do
		for dx = -d, d do
			for dy = -d, d do
				if math.max(math.abs(dx), math.abs(dy)) == d then
					for _, it in ipairs(itemsAt(here.x + dx, here.y + dy, here.z) or {}) do
						local c = H.CRAFT_AIDS[it.aid]
						if c and (not cat or c == cat) then
							return {cat = c, aid = it.aid, id = it.id, clientId = it.clientId, stackpos = it.stackpos,
								pos = {x = here.x + dx, y = here.y + dy, z = here.z}, d = d}
						end
					end
				end
			end
		end
	end
	return nil
end

-- O816: the roulettes and the Gambler as a person who bets sees them (tester_wager.py, server/README.md "Bots use the roulettes and the Gambler
-- (O816)").
--   !tester wager [state]       the roulette levers known (a wide scan round the temple once, kept for the run), the nearest one, the tokens of each
--                               roulette the bot carries, its gold, `scan` while the scan runs, and the spins recorded since the last read (drained)
--   !tester wager path AID      the way on foot next to the lever of that roulette (its action id)
--   !tester wager go AID        TEST ONLY: the bot on a free tile next to that lever when no walk got there (the bot counts it as a fallback)
--   !tester wager piece ID      the item levels and rarities of the items of server id ID the bot carries (a Gambler piece read back)
-- A spin record is written by the helper's wrap of ChaosPrizes.rouletteReward for a tester only: the prize the server drew
-- (what the roulette showed on its winning tile), the gives of ChaosPrizes.give during the reward (what it gave), the gold and the items held before and after. The lever,
-- the token and the window are the bot's own packets; nothing is given or taken here.
H.COMMANDS.wager = true
H.ROULETTE_AIDS = {[18562] = "boss", [18563] = "exercise", [18564] = "premium", [18565] = "crystal", [18566] = "crystal"}
H.WAGER_SCAN = {radius = 120, floors = 3, perTick = 1500, tickMs = 50, retry = 600}
H.WAGER_KEEP = 30 -- spin records kept per bot until it reads them
H.WAGER_GIVES = 8 -- gives of one reward kept in its record
H.COIN_VALUE = {[2148] = 1, [2152] = 100, [2160] = 10000}

function H.parseWager(arg)
	local usage = "usage: wager [state | path AID | go AID | piece ID]"
	local words = {}
	for w in tostring(arg or ""):gmatch("%S+") do
		words[#words + 1] = w:lower()
	end
	local what = words[1] or "state"
	if what == "state" and #words <= 1 then
		return {what = "state"}
	end
	if #words ~= 2 then
		return nil, usage
	end
	local n = tonumber(words[2])
	if not n or n ~= math.floor(n) then
		return nil, usage
	end
	if (what == "path" or what == "go") and H.ROULETTE_AIDS[n] then
		return {what = what, aid = n}
	end
	if what == "piece" and n >= 100 and n <= 65535 then
		return {what = "piece", id = n}
	end
	return nil, usage
end

-- the wide scan, a slice at a time: state {cx, cy, r, zlo, zhi, x, y, z, done, tiles}; itemsAt(x, y, z) -> {{aid, id, clientId, stackpos}};
-- found[aid] = {aid, title, pos, clientId, stackpos} (the first lever of each action id). wagerScanStep returns true when the scan is through.
function H.wagerScanStart(center, cfg)
	cfg = cfg or H.WAGER_SCAN
	local zlo = math.max(0, center.z - cfg.floors)
	return {cx = center.x, cy = center.y, r = cfg.radius, zlo = zlo, zhi = math.min(15, center.z + cfg.floors),
		x = center.x - cfg.radius, y = center.y - cfg.radius, z = zlo, done = false, tiles = 0}
end

function H.wagerScanStep(s, n, itemsAt, found)
	while n > 0 and not s.done do
		for _, it in ipairs(itemsAt(s.x, s.y, s.z) or {}) do
			local title = H.ROULETTE_AIDS[it.aid]
			if title and not found[it.aid] then
				found[it.aid] = {aid = it.aid, title = title, pos = {x = s.x, y = s.y, z = s.z}, clientId = it.clientId, stackpos = it.stackpos}
			end
		end
		s.tiles, n = s.tiles + 1, n - 1
		s.x = s.x + 1
		if s.x > s.cx + s.r then
			s.x, s.y = s.cx - s.r, s.y + 1
			if s.y > s.cy + s.r then
				s.y, s.z = s.cy - s.r, s.z + 1
				if s.z > s.zhi then
					s.done = true
				end
			end
		end
	end
	return s.done
end

-- the nearest known lever to `here` (its own floor first, then the distance): a copy {aid, title, pos, clientId, stackpos, d (nil on another
-- floor)} or nil
function H.nearestLever(levers, here)
	local best, bk
	for _, l in pairs(levers or {}) do
		local p = l.pos
		local d = math.max(math.abs(p.x - here.x), math.abs(p.y - here.y))
		local k = (p.z == here.z and 0 or 100000) + d
		if not bk or k < bk or (k == bk and l.aid < best.aid) then
			best, bk = l, k
		end
	end
	if not best then
		return nil
	end
	local out = {}
	for k, v in pairs(best) do
		out[k] = v
	end
	out.d = best.pos.z == here.z and math.max(math.abs(best.pos.x - here.x), math.abs(best.pos.y - here.y)) or nil
	return out
end

-- the gold of the coins among the gives of a reward
function H.coinValue(gives)
	local g = 0
	for _, e in ipairs(gives or {}) do
		g = g + (H.COIN_VALUE[tonumber(e.id)] or 0) * (tonumber(e.n) or 0)
	end
	return g
end

-- one spin record from the values the engine file read: v = {aid, title, shown = {id, count} or nil, kind, level, ok (the reward's return), err (an
-- error of the reward), gives, money0, money1, held0, held1, t}
function H.spinRecord(v)
	local gives = {}
	for i, e in ipairs(v.gives or {}) do
		if i > H.WAGER_GIVES then
			break
		end
		gives[#gives + 1] = {id = tonumber(e.id), n = tonumber(e.n) or 1, where = e.where}
	end
	local shown = type(v.shown) == "table" and tonumber(v.shown.id) and {id = tonumber(v.shown.id), count = tonumber(v.shown.count) or 1} or nil
	return {t = v.t, aid = tonumber(v.aid), title = v.title, shown = shown, kind = v.kind, level = v.level, ok = v.ok and true or false,
		err = v.err, gives = gives, gold = H.coinValue(gives), money0 = v.money0, money1 = v.money1, held0 = v.held0, held1 = v.held1}
end

-- a record onto a bot's list, the oldest dropped past `keep`
function H.pushSpin(list, rec, keep)
	list[#list + 1] = rec
	while #list > (keep or H.WAGER_KEEP) do
		table.remove(list, 1)
	end
	return list
end

-- O657: the exercise dummy, the mount and the kill task as a person sees them.
--   !tester dummy [state | path | give | clear]   the exercise weapon the bot carries, the nearest training dummy, the skill the weapon trains and its tries;
--                                                 `give` is the TEST ONLY exercise weapon of the class (a tester only, logged), `clear` takes it again,
--                                                 `path` the way on foot next to the dummy
--   !tester mount [state | give | clear]          whether the bot is mounted, its speed, the mounts it owns; `give` is a TEST ONLY mount (a tester only, logged)
--                                                 with the first free one as the current mount, `clear` dismounts and takes it back
--   !tester task [state | where NAME | path]      the kill tasks of the Bestiary held (progress), the monster to hunt, the nearest living one, the hunt mark,
--                                                 the way on foot to the guide's goal (the parser is the bounty board's)
H.COMMANDS.dummy = true
H.COMMANDS.mount = true
H.COMMANDS.task = true

function H.parseDummy(arg)
	return parseWords(arg, "dummy", {"state", "path", "give", "clear"})
end

function H.parseMount(arg)
	return parseWords(arg, "mount", {"state", "give", "clear"})
end

function H.parseTask(arg)
	local what, usage = H.parseBounty(arg)
	if not what then
		return nil, (usage:gsub("^usage: bounty", "usage: task"))
	end
	return what
end

-- the cheapest mount of the store a free account may wear (shop_cosmetics.lua, generated from mounts.xml): {id, name} or nil
function H.pickMount(mounts)
	local best
	local list = type(mounts) == "table" and mounts or {}
	for _, m in ipairs(list) do
		if type(m) == "table" and tonumber(m.id) and not m.premium then
			local cost, bestCost = tonumber(m.cost) or 0, best and (tonumber(best.cost) or 0) or 0
			if not best or cost < bestCost or (cost == bestCost and m.id < best.id) then
				best = m
			end
		end
	end
	if not best then
		for _, m in ipairs(list) do
			if type(m) == "table" and tonumber(m.id) and (not best or m.id < best.id) then
				best = m
			end
		end
	end
	return best and {id = best.id, name = tostring(best.name or ""):sub(1, 30), clientid = tonumber(best.clientid)} or nil
end

-- a value cut down for a text line: scalars only, strings at most 90 characters, tables up to `depth` levels and 12 rows a list
local function cutValue(v, depth)
	local t = type(v)
	if t == "string" then
		return v:sub(1, 90)
	elseif t == "number" or t == "boolean" then
		return v
	elseif t == "table" and depth > 0 then
		local out = {}
		if #v > 0 then
			for i = 1, math.min(#v, 12) do
				local c = cutValue(v[i], depth - 1)
				if c ~= nil then
					out[#out + 1] = c
				end
			end
		else
			for k, c in pairs(v) do
				if type(k) == "string" and #k <= 24 then
					local cc = cutValue(c, depth - 1)
					if cc ~= nil then
						out[k] = cc
					end
				end
			end
		end
		return out
	end
	return nil
end
H.cutValue = cutValue

function H.cutAnswer(probe, extra)
	local out = {}
	if type(probe) == "table" then
		for k, v in pairs(probe) do
			if type(k) == "string" and k ~= "guide" then
				local c = cutValue(v, 3)
				if c ~= nil then
					out[k] = c
				end
			end
		end
		out.pos = xyz(probe.pos) or out.pos
		out.guide = soloGuide(probe.guide)
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- !tester path <place kind> [N] | npc <name> | pos X Y Z: the way on foot to a map mark, an NPC or a position, by the engine's own
-- pathfinding (O589). A kind is one of H.PLACE_KINDS that can be walked to (a rift key is no place).
function H.parsePath(arg)
	local usage = "usage: path <kind> [N] | npc <name> | pos X Y Z | toward X Y Z | near"
	if tostring(arg or ""):lower():match("^%s*near%s*$") then
		return {kind = "near"} -- O800: a short walk to a free tile round the bot (the wander of a person, not a blind step)
	end
	local toward = H.parseToward(arg)
	if toward then
		return toward -- O803: one leg of a long walk
	end
	local x, y, z = tostring(arg or ""):match("^%s*[Pp][Oo][Ss]%s+(%d+)%s+(%d+)%s+(%d+)%s*$")
	if x then
		x, y, z = tonumber(x), tonumber(y), tonumber(z)
		if x < 1 or y < 1 or x > 65535 or y > 65535 or z > 15 then
			return nil, usage
		end
		return {kind = "pos", x = x, y = y, z = z}
	end
	local place = H.parsePlace(arg)
	if not place or place.kind == "rift" then
		return nil, usage
	end
	return place
end

local function cheb(a, b)
	return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

function H.pathAnswer(from, dest, dirs, extra)
	local out = {pos = xyz(from), dest = xyz(dest), path = dirs or {}}
	if type(from) == "table" and type(dest) == "table" then
		out.dist = from.z == dest.z and cheb(from, dest) or nil
		out.floor = from.z ~= dest.z and (dest.z - from.z) or nil
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- ---------------------------------------------------------------- O840 the way to another floor
-- a goal on another floor: the nearest floor change toward it the map has. A stair or a hole is stepped on (the engine moves the walker);
-- a ladder is used (up), a sewer grate is used (down), a rope spot takes a rope used on it (up). The ids are the base server's own
-- (actions.xml other/teleport.lua, actions lib ropeSpots); the helper reads the live ropeSpots table when there is one.
H.FLOOR = {radius = 30, tries = 6, ropeTool = 2120,
	ladder = {[1386] = true, [3678] = true, [5543] = true, [8599] = true, [10035] = true, [13010] = true, [22845] = true, [22846] = true},
	grate = {[430] = true, [8580] = true},
	rope = {[384] = true, [418] = true, [8278] = true, [8592] = true, [13189] = true, [14435] = true, [14436] = true, [15635] = true,
		[19518] = true, [24621] = true, [24622] = true, [24623] = true, [24624] = true, [26019] = true}}

-- "up" (a lower z), "down" or nil (the same floor)
function H.floorWant(from, dest)
	if type(from) ~= "table" or type(dest) ~= "table" or from.z == dest.z then
		return nil
	end
	return dest.z < from.z and "up" or "down"
end

-- how a tile takes the walker the wanted way: "step" (a stair or a hole: info.change), "use" (a ladder up, a grate down), "rope" (a rope
-- spot, up, with a rope in the bag) or nil. info = {change = "up" | "down", use = item id, ground = ground id}
function H.floorWay(info, want, hasRope)
	if type(info) ~= "table" or not want then
		return nil
	end
	if info.change == want then
		return "step"
	end
	if want == "up" and info.use and H.FLOOR.ladder[info.use] then
		return "use"
	end
	if want == "down" and info.use and H.FLOOR.grate[info.use] then
		return "use"
	end
	if want == "up" and hasRope and info.ground and H.FLOOR.rope[info.ground] then
		return "rope"
	end
	return nil
end

-- the floor changes round `from` (radius tiles) that take the walker toward dest's floor, best first: the walk to it plus the way from it
-- to the goal (x, y), the nearer to the walker on a tie. tileAt(x, y, z) -> info or nil
function H.floorCandidates(tileAt, from, dest, radius, hasRope)
	local want, out = H.floorWant(from, dest), {}
	if not want then
		return out
	end
	radius = radius or H.FLOOR.radius
	for dx = -radius, radius do
		for dy = -radius, radius do
			local x, y = from.x + dx, from.y + dy
			local info = tileAt(x, y, from.z)
			local how = H.floorWay(info, want, hasRope)
			if how then
				local walk = math.max(math.abs(dx), math.abs(dy))
				out[#out + 1] = {x = x, y = y, z = from.z, how = how, change = want, info = info, walk = walk,
					score = walk + math.max(math.abs(dest.x - x), math.abs(dest.y - y))}
			end
		end
	end
	table.sort(out, function(a, b)
		if a.score ~= b.score then
			return a.score < b.score
		end
		if a.walk ~= b.walk then
			return a.walk < b.walk
		end
		if a.x ~= b.x then
			return a.x < b.x
		end
		return a.y < b.y
	end)
	return out
end

-- the engine directions (0 N, 1 E, 2 S, 3 W, 4 SW, 5 SE, 6 NW, 7 NE) and their steps
H.DIR_STEP = {[0] = {0, -1}, [1] = {1, 0}, [2] = {0, 1}, [3] = {-1, 0}, [4] = {-1, 1}, [5] = {1, 1}, [6] = {-1, -1}, [7] = {1, -1}}

-- where a walk of `dirs` from `from` ends
function H.pathEnd(from, dirs)
	local x, y = from.x, from.y
	for _, d in ipairs(dirs or {}) do
		local s = H.DIR_STEP[d]
		if s then
			x, y = x + s[1], y + s[2]
		end
	end
	return {x = x, y = y, z = from.z}
end

-- O977: every tile of a walk of `dirs` from `from` passes `inside` (x, y) -> true (a route box of H.routeInside). The engine's path search
-- knows no area: a path of the Wandering Paths walked by the bot must stay in the path's own area (the server ends a path for a member
-- out of it). -> true, or false and the first tile out
function H.pathStays(from, dirs, inside)
	if inside == nil then
		return true
	end
	local x, y = from.x, from.y
	for _, d in ipairs(dirs or {}) do
		local st = H.DIR_STEP[d]
		if st then
			x, y = x + st[1], y + st[2]
			if not H.routeInside(inside, x, y) then
				return false, {x = x, y = y, z = from.z}
			end
		end
	end
	return true
end

-- the one direction from a to the tile b next to it, nil when b is not next to a (or is a)
function H.dirTo(a, b)
	local dx, dy = b.x - a.x, b.y - a.y
	if math.abs(dx) > 1 or math.abs(dy) > 1 or (dx == 0 and dy == 0) then
		return nil
	end
	for d = 0, 7 do
		local s = H.DIR_STEP[d]
		if s[1] == dx and s[2] == dy then
			return d
		end
	end
	return nil
end

-- the `via` of a path answer: the floor change the walk ends at. A stair or a hole: the walk ends next to it and `last` is the step onto
-- it (the engine's path search never ends on a floor change); a ladder, a grate, a rope spot: the walk ends next to it, the bot uses it
function H.floorVia(c, walkEnd, extra)
	local via = {x = c.x, y = c.y, z = c.z, how = c.how, change = c.change}
	if c.how == "step" then
		via.last = H.dirTo(walkEnd, c)
	end
	for k, v in pairs(extra or {}) do
		via[k] = v
	end
	return via
end

-- the highest rift tier (1..maxTier) a character of `level` may open; tierMin(t) is the minLevel of tier t; nil: none
function H.riftTierFor(level, maxTier, tierMin)
	local best
	for t = 1, maxTier do
		if (tierMin(t) or math.huge) <= level then
			best = t
		end
	end
	return best
end

-- the places `!tester enter` brings a tester to: map mark kinds (poi_core.lua P.KINDS, guild halls left out: guilds
-- are out of scope), an NPC by name, and a rift (a key of the tier into the backpack, then the temple)
H.PLACE_KINDS = {temple = true, depot = true, craft = true, bank = true, bless = true, travel = true, shop = true,
	boss = true, hunt = true, npc = true, portal = true, dungeon = true}
H.RIFT_MAX = 15
H.GREATER_MAX = 99   -- O671: the biggest Greater Rift Key a tester is given (the engine's own cap is 984)

-- items = {{id, count}, ...} (the backpack's own slots); want = {[itemId] = number} (the supplies a tester keeps);
-- held = {[itemId] = number} (carried in all, nested bags too). Returns the indexes of `items` to remove and the
-- {id, count} to add, by id. A tester loots and never sells, so the bag fills; the potions are used up.
function H.bagPlan(items, want, held)
	local remove, add = {}, {}
	for i, it in ipairs(items or {}) do
		if not want[it.id] then
			remove[#remove + 1] = i
		end
	end
	for id, n in pairs(want or {}) do
		local have = (held or {})[id] or 0
		if have < n / 2 then
			add[#add + 1] = {id = id, count = n - have}
		end
	end
	table.sort(add, function(a, b) return a.id < b.id end)
	return remove, add
end

function H.parsePlace(arg)
	if type(arg) ~= "string" then
		return nil
	end
	local kind, rest = arg:match("^%s*(%a+)%s*(.-)%s*$")
	kind = kind and kind:lower()
	if kind == "rift" then
		local t = tonumber(rest) or 1
		t = math.floor(t)
		if t < 1 then t = 1 end
		if t > H.RIFT_MAX then t = H.RIFT_MAX end
		return {kind = "rift", tier = t}
	end
	if kind == "npc" then
		-- an NPC name: letters, spaces, apostrophes; never a player (the engine file checks isNpc)
		if rest == "" or #rest > 40 or not rest:match("^[%a][%a '%-]*$") then
			return nil
		end
		return {kind = "npc", name = rest}
	end
	if not kind or not H.PLACE_KINDS[kind] then
		return nil
	end
	local n = tonumber(rest)
	if rest ~= "" and (not n or n < 1 or n ~= math.floor(n)) then
		return nil
	end
	return {kind = kind, n = n}
end

-- the line spell quests (spellquest.lua): what the checks of tester_checks.py ask of the helper. Numbers are whole and bounded:
-- quest 1..9, step 0..3, counters up to 100000, a run of kills up to KILL_MAX
H.KILL_MAX = 60
function H.parseSpellQuest(arg)
	local words = {}
	for w in tostring(arg or ""):gmatch("%S+") do
		words[#words + 1] = w:lower()
	end
	local sub = words[1] or "state"
	local function int(i, lo, hi)
		local v = tonumber(words[i])
		if not v or v ~= math.floor(v) or v < lo or v > hi then
			return nil
		end
		return v
	end
	if sub == "state" or sub == "reset" or sub == "trial" or sub == "leave" or sub == "complete" then
		if #words > 1 then
			return nil, sub .. " takes no argument"
		end
		return {sub = sub}
	elseif sub == "set" then
		local quest, step = int(2, 1, 9), int(3, 0, 3)
		if not quest or not step then
			return nil, "set <quest> <step 0-3> [kills [fragments]]"
		end
		local out = {sub = sub, quest = quest, step = step}
		if words[4] then
			out.kills = int(4, 0, 100000)
			if not out.kills then
				return nil, "kills must be a whole number"
			end
		end
		if words[5] then
			out.fragments = int(5, 0, 100000)
			if not out.fragments then
				return nil, "fragments must be a whole number"
			end
		end
		return out
	elseif sub == "kill" then
		local boss = words[#words] == "boss"
		local nw = #words - (boss and 1 or 0)
		local n = 1
		if nw >= 2 then
			n = int(2, 1, H.KILL_MAX)
			if not n then
				return nil, "kill [1-" .. H.KILL_MAX .. "] [boss]"
			end
		end
		return {sub = sub, n = n, boss = boss}
	end
	return nil, "unknown spellquest command"
end

function H.pickMark(marks, kind, n)
	local list = {}
	for _, m in ipairs(marks or {}) do
		if m.k == kind and m.x and m.y and m.z then
			list[#list + 1] = m
		end
	end
	if #list == 0 then
		return nil, 0
	end
	return list[((n or 1) - 1) % #list + 1], #list
end

function H.placeCounts(marks)
	local out = {}
	for _, m in ipairs(marks or {}) do
		if H.PLACE_KINDS[m.k] and m.k ~= "npc" then
			out[m.k] = (out[m.k] or 0) + 1
		end
	end
	return out
end

-- a small JSON writer (the engine's json may be missing in the tests; no functions, no cycles)
local function enc(v)
	local t = type(v)
	if t == "number" then
		if v ~= v or v == math.huge or v == -math.huge then
			return "null"
		end
		return (math.floor(v) == v and math.abs(v) < 1e15) and string.format("%d", v) or string.format("%.4f", v)
	elseif t == "boolean" then
		return tostring(v)
	elseif t == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c)
			local map = {['"'] = '\\"', ['\\'] = '\\\\', ['\n'] = '\\n', ['\r'] = '\\r', ['\t'] = '\\t'}
			return map[c] or string.format("\\u%04x", c:byte())
		end) .. '"'
	elseif t == "table" then
		if #v > 0 or next(v) == nil then
			local out = {}
			for i = 1, #v do
				out[i] = enc(v[i])
			end
			return "[" .. table.concat(out, ",") .. "]"
		end
		local keys, vals = {}, {}
		for k, val in pairs(v) do
			keys[#keys + 1] = tostring(k)
			vals[tostring(k)] = val
		end
		table.sort(keys)
		local out = {}
		for _, k in ipairs(keys) do
			out[#out + 1] = enc(k) .. ":" .. enc(vals[k])
		end
		return "{" .. table.concat(out, ",") .. "}"
	end
	return "null"
end
H.json = enc

function H.encode(kind, data)
	return H.MARK .. " " .. kind .. " " .. enc(data or {})
end

-- hit: {kind = "taken" | "dealt", damage, health (before), maxHealth, level}
-- returns the rule name or nil
function H.hitAnomaly(hit)
	local L = H.limits
	local dmg = tonumber(hit.damage) or 0
	if dmg < 0 or dmg ~= dmg then
		return "negative damage"
	end
	if hit.kind == "taken" then
		local maxH = math.max(1, tonumber(hit.maxHealth) or 1)
		if dmg > L.takenOverMaxHealth * maxH then
			return "hit taken over " .. L.takenOverMaxHealth .. "x max health"
		end
		if (tonumber(hit.health) or 0) >= maxH and dmg >= maxH and maxH > 1 then
			return "one hit from full health"
		end
	elseif hit.kind == "dealt" then
		local level = math.max(1, tonumber(hit.level) or 1)
		if dmg > L.dealtBase + L.dealtPerLevel * level then
			return "hit dealt far above the level"
		end
	end
	return nil
end

-- the last hits a tester took, for its death record (the first live run, 2026-10-27: 2998 deaths and nobody could say whether one
-- hit or a pack did it). list: {{t, damage, by}}, newest last; the helper keeps one per tester.
H.HIT_WINDOW = 5 -- seconds a death record looks back

-- the size of one onHealthChange call. The engine passes damage as NEGATIVE numbers (healing positive; every other
-- onHealthChange script of the repo takes math.abs), so max(0, value) read every hit as 0: the first death records of
-- 2026-10-28 had hits > 0 but damage 0 and biggest 0. A healing part counts 0.
function H.damageOf(primary, primaryType, secondary, secondaryType)
	local function part(v, t)
		v = tonumber(v) or 0
		if t == COMBAT_HEALING or v ~= v then
			return 0
		end
		return math.abs(v)
	end
	return part(primary, primaryType) + part(secondary, secondaryType)
end
-- O695: the damage a tester dealt, counted per tester id: `boss` (what landed on the boss of its pinnacle fight), `other` (any other monster), and the hits.
-- A TEST ONLY tally the party fight's report reads (`!tester pinnacle state` answers `dealt`): the server's own number, after every event that scaled the hit
-- O697: `kind` (H.hitKind) splits the boss part: `summon` and `dot` hold what a summon of the tester and what a damage over time of its own did
-- (both are inside `boss` as well); a plain hit of the tester has no part of its own
function H.dealtAdd(tally, id, isBoss, damage, kind, src, parts)
	damage = tonumber(damage) or 0
	if type(tally) ~= "table" or id == nil or damage ~= damage or damage <= 0 then
		return false
	end
	local row = tally[id]
	if not row then
		row = {boss = 0, bossHits = 0, other = 0, otherHits = 0, summon = 0, dot = 0}
		tally[id] = row
	end
	if isBoss then
		row.boss = row.boss + math.floor(damage)
		row.bossHits = row.bossHits + 1
		if kind == "summon" or kind == "dot" then
			row[kind] = row[kind] + math.floor(damage)
		end
		-- O700: where the boss damage came from, by the hit's origin (`src`: spell, melee, ranged, dot, none, other) and by damage type (`parts`: {name = damage})
		if type(src) == "string" then
			row.src = row.src or {}
			row.src[src] = (row.src[src] or 0) + math.floor(damage)
			-- O706: and how many hits each origin made (the mean hit of an origin = damage / hits: autos against spells, the swing rate)
			row.srcN = row.srcN or {}
			row.srcN[src] = (row.srcN[src] or 0) + 1
		end
		if type(parts) == "table" then
			row.elem = row.elem or {}
			for name, v in pairs(parts) do
				if type(name) == "string" and tonumber(v) and v > 0 then
					row.elem[name] = (row.elem[name] or 0) + math.floor(v)
				end
			end
		end
	else
		row.other = row.other + math.floor(damage)
		row.otherHits = row.otherHits + 1
	end
	return true
end

-- O700: the origin of a hit as a name. c = {spell, melee, ranged, cond, none} the engine's ORIGIN_* values (a missing one never matches)
function H.originName(origin, c)
	c = type(c) == "table" and c or {}
	if origin ~= nil and origin == c.spell then
		return "spell"
	elseif origin ~= nil and origin == c.melee then
		return "melee"
	elseif origin ~= nil and origin == c.ranged then
		return "ranged"
	elseif origin ~= nil and origin == c.cond then
		return "dot"
	elseif origin == nil or origin == c.none then
		return "none"
	end
	return "other"
end

-- O700: the parts of one hit by damage type name: {holy = 120, fire = 40}; names = {[COMBAT_* value] = "holy" ...}; a healing part and an unknown type count nothing
function H.damageParts(primary, primaryType, secondary, secondaryType, names)
	local out = {}
	names = type(names) == "table" and names or {}
	local function add(v, t)
		v = tonumber(v) or 0
		local n = names[t]
		if n and v == v and v ~= 0 then
			out[n] = (out[n] or 0) + math.abs(v)
		end
	end
	add(primary, primaryType)
	add(secondary, secondaryType)
	return out
end

-- the row of one tester for the answer (a copy; zeros when nothing was dealt yet, so the report can tell "no damage" from an old helper)
function H.dealtRow(tally, id)
	local row = type(tally) == "table" and tally[id] or nil
	if not row then
		return {boss = 0, bossHits = 0, other = 0, otherHits = 0, summon = 0, dot = 0}
	end
	local function copy(t)
		if type(t) ~= "table" then
			return nil
		end
		local c = {}
		for k, v in pairs(t) do
			c[k] = v
		end
		return c
	end
	return {boss = row.boss, bossHits = row.bossHits, other = row.other, otherHits = row.otherHits, summon = row.summon or 0, dot = row.dot or 0,
		src = copy(row.src), srcN = copy(row.srcN), elem = copy(row.elem)}
end

-- O697 (O689 party video: the boss lost 10.13M health in 75 s, the tally of O695 counted 4.25M): where a hit on the boss came from.
-- f = {attacker = there is one, self = the attacker is the creature hit (a reflect), tester = the attacker, or the master of a summon, is a tester
-- player, summon = the attacker is a summon, dot = the hit's origin is a condition (damage over time)}.
--   none     no attacker (a script's hit, a tick whose owner is gone)       reflect  the boss hit itself
--   other    an attacker that is no tester (a monster, a person)             summon   a summon of a tester (counted for its master)
--   dot      a tester's own damage over time                                  player   a tester's hit
function H.hitKind(f)
	if type(f) ~= "table" or not f.attacker then
		return "none"
	end
	if f.self then
		return "reflect"
	end
	if not f.tester then
		return "other"
	end
	if f.summon then
		return "summon"
	end
	if f.dot then
		return "dot"
	end
	return "player"
end

-- O697: the ledger of one boss, kept by the LAST event of its chain (TesterHelperDealtLate) and the loop. `seen` is every hit's damage at that event (after
-- every other event of the chain, up to the health left), `lost` is what the boss's health really fell by between two looks at it, `healed` what it rose by.
-- lost - seen = what no event saw (a hit with no health event: ORIGIN_NONE, a script's addHealth) and what the chain changed after our event.
-- hp = the health at the last look (before the hit of the event, or the loop's read)
function H.ledgerNew(bossId)
	return {boss = bossId, hp = nil, lost = 0, healed = 0, seen = 0, hits = 0, own = 0, none = 0, reflect = 0, other = 0}
end

-- a look at the boss's health: the fall or the rise since the last look
function H.ledgerSample(L, hp)
	hp = tonumber(hp)
	if type(L) ~= "table" or not hp or hp ~= hp then
		return false
	end
	if L.hp then
		if hp < L.hp then
			L.lost = L.lost + (L.hp - hp)
		elseif hp > L.hp then
			L.healed = L.healed + (hp - L.hp)
		end
	end
	L.hp = hp
	return true
end

-- one hit seen at the last event; hp = the boss's health before it. Returns the damage that landed (at most the health left), 0 for nothing
function H.ledgerHit(L, hp, damage, kind)
	damage = tonumber(damage) or 0
	if type(L) ~= "table" or damage ~= damage or damage <= 0 or not tonumber(hp) then
		return 0
	end
	H.ledgerSample(L, hp)
	local landed = math.floor(math.min(damage, math.max(0, hp)))
	L.seen = L.seen + landed
	L.hits = L.hits + 1
	if kind == "none" or kind == "reflect" or kind == "other" then
		L[kind] = L[kind] + landed
	else
		L.own = L.own + landed
	end
	if landed >= hp then
		-- the lethal hit: the boss is gone and no look follows, so its fall is counted here
		L.lost = L.lost + hp
		L.hp = 0
	end
	return landed
end

-- the ledger for the answer: whole numbers only (the bot's report subtracts the baseline of earlier fights from numbers of a row, so it is a row of its own)
function H.ledgerRow(L)
	if type(L) ~= "table" then
		return nil
	end
	local function n(v)
		return math.floor(tonumber(v) or 0)
	end
	return {lost = n(L.lost), healed = n(L.healed), seen = n(L.seen), hits = n(L.hits), own = n(L.own), none = n(L.none), reflect = n(L.reflect), other = n(L.other)}
end

-- O695: true when `to` is on the floor of `from` and within `reach` tiles (a square: the engine's range of a spell)
function H.withinReach(from, to, reach)
	if type(from) ~= "table" or type(to) ~= "table" or from.z ~= to.z then
		return false
	end
	return math.max(math.abs(from.x - to.x), math.abs(from.y - to.y)) <= (tonumber(reach) or 0)
end

H.HIT_KEEP = 40

-- O970: the part of a hit that lands after the hit cap (hitcap_core.lua H.cut: share x pool, rounded down; a hit is only cut).
-- The helper's health event runs BEFORE the cap events (the hunt cap's login moves them last a second after the login, behind
-- every event registered at the login), so it saw the hit before the cap: the live run of 2026-12-11 logged magic queen hits of
-- 77% that landed at 60%. share: ChaosHitCap.shareOf (nil: no source caps it); pool: ChaosHitCapCore.pool
function H.landed(damage, share, pool)
	damage = tonumber(damage) or 0
	share, pool = tonumber(share), tonumber(pool)
	if damage ~= damage or damage <= 0 or not share or share <= 0 or not pool or pool <= 0 then
		return damage
	end
	return math.min(damage, math.floor(share * pool))
end

-- hit: {damage = what landed, raw = the hit before the cap (O970, optional), by, hp = the health before the hit (optional)}
function H.pushHit(list, now, hit)
	local dmg = math.max(0, tonumber(hit.damage) or 0)
	list[#list + 1] = {t = now, damage = dmg, raw = math.max(dmg, tonumber(hit.raw) or 0), by = hit.by, hp = hit.hp}
	while #list > H.HIT_KEEP or (list[1] and now - list[1].t > 2 * H.HIT_WINDOW) do
		table.remove(list, 1)
	end
end

-- the attackers of the last `window` seconds: {{who, hits, damage}}, the most damage first
function H.hitsBy(list, now, window)
	local sum, out = {}, {}
	for _, h in ipairs(list or {}) do
		if now - h.t <= (window or 2 * H.HIT_WINDOW) then
			local who = tostring(h.by or "?")
			if not sum[who] then
				sum[who] = {who, 0, 0}
				out[#out + 1] = sum[who]
			end
			sum[who][2], sum[who][3] = sum[who][2] + 1, sum[who][3] + h.damage
		end
	end
	table.sort(out, function(a, b) return a[3] > b[3] or (a[3] == b[3] and a[1] < b[1]) end)
	return out
end

-- d: {who, level, killer, maxHealth, secsOnline (seconds since the login)}; the record the console line carries: how many hits
-- in the last HIT_WINDOW seconds, their sum, the biggest one and the monster that dealt it, both as a percent of the maximum
function H.deathRecord(list, now, d)
	local hits, sum, big, bigBy, raw = 0, 0, 0, nil, 0
	for _, h in ipairs(list or {}) do
		if now - h.t <= H.HIT_WINDOW then
			hits = hits + 1
			sum = sum + h.damage
			if h.damage > big then
				big, bigBy = h.damage, h.by
			end
			raw = math.max(raw, tonumber(h.raw) or h.damage)
		end
	end
	local maxH = math.max(1, tonumber(d.maxHealth) or 1)
	local rec = {kind = "death", who = d.who, level = d.level, killer = d.killer or "?", t = now, maxHealth = maxH,
		hits = hits, damage = sum, damagePct = math.floor(100 * sum / maxH), biggest = big,
		biggestPct = math.floor(100 * big / maxH), biggestBy = bigBy or "?", secsOnline = d.secsOnline}
	if raw > big then -- O970: the cap cut a hit of the window; the biggest before the cap, so a report sees the cap at work
		rec.biggestRaw, rec.biggestRawPct = raw, math.floor(100 * raw / maxH)
	end
	return rec
end

-- the first monster of a hunt spot above the tester: levels = {{name, level}} (hunting levels of the monsters round the spot).
-- A tester set up before the safe-spawn fix keeps its old hunt spot, so "!tester hunt" checks the spot itself.
-- a margin over the level: a tester loses levels by dying, and its own spawn (setup: at or under the level) must stay its spot.
-- O800: 25 levels let a level 30 tester stay among monsters of level 55 (live run 2026-11-29: 159 deaths at level 30, killers
-- far over the tester). A careful player hunts at his level: a few levels lost by dying keep the spot, 25 do not
H.HOT_MARGIN = {share = 0.1, min = 8}

function H.hotSpot(level, monsters)
	local worst
	level = tonumber(level) or 0
	local limit = level + math.max(H.HOT_MARGIN.min, math.floor(level * H.HOT_MARGIN.share))
	for _, m in ipairs(monsters or {}) do
		if (tonumber(m[2]) or 0) > limit and (not worst or m[2] > worst[2]) then
			worst = m
		end
	end
	return worst
end

-- O800: a spot worth hunting: at least one wild monster round it and none above the hot limit of the level. A spot whose
-- monsters all died or never came is empty: the bot stood there 90 s with nothing to fight (live run 2026-11-29: 628 "no
-- experience in 90 s at the hunt spot"). -> "hot" (and the monster that made it hot), "empty" or "ok"
function H.spotState(level, monsters)
	local hot = H.hotSpot(level, monsters)
	if hot then
		return "hot", hot
	end
	if #(monsters or {}) == 0 then
		return "empty"
	end
	return "ok"
end

-- O802: the hunt spots where a monster far above a tester was seen or killed one, remembered for HOT_MEMORY seconds. The look
-- round a spot sees the living monsters only: a level 308 hunt monster (Lyrael, 85 testers dead in the 4 h run of 2026-11-29,
-- one hit of 376 on a level 30 tester with 369 health) that was dead or away at the look came back to the bots after it.
-- Cells of HOT_CELL tiles per floor; a spot reads its own cell and the eight round it. store: {[key] = {level, at}}
H.HOT_CELL = 16
H.HOT_MEMORY = 3600
local function hotKey(x, y, z)
	return string.format("%d:%d:%d", math.floor(x / H.HOT_CELL), math.floor(y / H.HOT_CELL), z)
end

function H.rememberHot(store, pos, level, now)
	level = tonumber(level) or 0
	if type(store) ~= "table" or type(pos) ~= "table" or not pos.x or level <= 0 then
		return
	end
	local k = hotKey(pos.x, pos.y, pos.z)
	local e = store[k]
	if not e or e.level < level or now - e.at > H.HOT_MEMORY then
		store[k] = {level = level, at = now}
	else
		e.at = now
	end
end

-- the highest level remembered round `pos` (within the memory), or nil
function H.recallHot(store, pos, now)
	if type(store) ~= "table" or type(pos) ~= "table" or not pos.x then
		return nil
	end
	local best
	for dx = -1, 1 do
		for dy = -1, 1 do
			local e = store[hotKey(pos.x + dx * H.HOT_CELL, pos.y + dy * H.HOT_CELL, pos.z)]
			if e and now - e.at <= H.HOT_MEMORY and (not best or e.level > best) then
				best = e.level
			end
		end
	end
	return best
end

-- true when a monster of the remembered level round `pos` is above the hot limit of `level` (the margin of H.hotSpot)
function H.rememberedHot(store, pos, level, now)
	local lv = H.recallHot(store, pos, now)
	return lv ~= nil and H.hotSpot(level, {{"remembered", lv}}) ~= nil, lv
end

-- `hunt [move | easier]` (O800): plain = the bot's spot (moved when it is hot or empty); move = another spot of its level (the
-- bot found nothing to fight there); easier = a spot of a lower band (the bot died or fled twice in a row: a careful player
-- steps down). -> "spot", "move", "easier" or nil
H.EASIER = {share = 0.15, min = 5}
function H.parseHunt(arg)
	local a = tostring(arg or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
	if a == "" then
		return "spot"
	end
	if a == "move" or a == "easier" or a == "here" or a == "where" then
		return a -- O803: here = the spot the bot walked to is its hunt spot (no teleport); where = the spot and how far it is (no teleport)
	end
	return nil
end

-- the level a tester looks for hunts at: its level, or for `easier` a lower one (never under 1)
function H.huntLevel(level, mode)
	level = tonumber(level) or 0
	if mode == "easier" then
		return math.max(1, level - math.max(H.EASIER.min, math.floor(level * H.EASIER.share)))
	end
	return level
end

-- the level band of a hunt mark ("Hunting: Penguin, Mammoth (level 1-20)" -> 1, 20), or nil
function H.huntBand(name)
	local lo, hi = tostring(name or ""):match("%(level (%d+)%-(%d+)%)")
	if lo then
		return tonumber(lo), tonumber(hi)
	end
	return nil
end

-- the hunt marks a tester of this level may be moved to when its own spot is too high (O580), best first: the ones whose
-- whole band is at or under the level (the rule of tester_core.safe_hunts: the highest tops, at least 0.8 x the highest
-- top, first, then the lower ones), else the lowest bands. `seed` turns the order of the equal ones, so a hundred bots
-- do not all stand on the first mark. marks = ChaosPoi.all rows {k, x, y, z, n}.
function H.huntCandidates(marks, level, seed)
	level = tonumber(level) or 0
	local fit, all = {}, {}
	for _, m in ipairs(marks or {}) do
		if m.k == "hunt" and m.x and m.y and m.z then
			local lo, hi = H.huntBand(m.n)
			if lo then
				all[#all + 1] = {mark = m, lo = lo, hi = hi}
				if hi <= level then
					fit[#fit + 1] = all[#all]
				end
			end
		end
	end
	local list = #fit > 0 and fit or all
	if #list == 0 then
		return {}
	end
	table.sort(list, function(a, b)
		if #fit > 0 then
			if a.hi ~= b.hi then
				return a.hi > b.hi
			end
		elseif a.hi ~= b.hi then
			return a.hi < b.hi
		end
		if a.mark.x ~= b.mark.x then
			return a.mark.x < b.mark.x
		end
		return a.mark.y < b.mark.y
	end)
	-- the best group (>= 0.8 x the highest top, or the lowest top) turned by the seed, then the rest in order
	local first = list[1].hi
	local group, rest = {}, {}
	for _, e in ipairs(list) do
		if (#fit > 0 and e.hi >= first * 0.8) or (#fit == 0 and e.hi == first) then
			group[#group + 1] = e.mark
		else
			rest[#rest + 1] = e.mark
		end
	end
	local out, n = {}, #group
	local turn = n > 0 and ((tonumber(seed) or 0) % n) or 0
	for i = 1, n do
		out[#out + 1] = group[(i - 1 + turn) % n + 1]
	end
	for _, m in ipairs(rest) do
		out[#out + 1] = m
	end
	return out
end

-- the two fist weapons a `!tester fists` probe wears (O580). A fist weapon has a level (items.xml: 8, 60, 150, 300 ...) and
-- the engine refuses it below that with RETURNVALUE_NOTENOUGHLEVEL (code 33): the live run of 2026-11-15 read "weapon hand
-- code 33, shield hand code 33" for the level 30 to 100 Monks and "0 / 33" for the ones between 150 and 299, because the
-- probe always took the level 150 and level 300 pair. items = ChaosFistWeapons.items ({[id] = {level, unique}}), fallback =
-- {id, id} when the table is missing. Returns {weapon hand id, shield hand id}: the highest plain (not unique) fist weapons
-- the level may wield, the same one twice when only one fits, the fallback when none does.
function H.fistPair(level, items, fallback)
	level = tonumber(level) or 0
	local fit = {}
	for id, it in pairs(items or {}) do
		if type(it) == "table" and not it.unique and (tonumber(it.level) or 0) <= level then
			fit[#fit + 1] = {id = id, level = tonumber(it.level) or 0}
		end
	end
	table.sort(fit, function(a, b)
		if a.level ~= b.level then
			return a.level > b.level
		end
		return a.id < b.id
	end)
	if #fit == 0 then
		return {fallback and fallback[1], fallback and fallback[2]}
	end
	return {fit[1].id, (fit[2] or fit[1]).id}
end

function H.xpAnomaly(level, gained)
	gained = tonumber(gained)
	if not gained or gained ~= gained then
		return "experience not a number"
	end
	if gained < 0 then
		return "negative experience gain"
	end
	if gained > H.limits.xpPerLevel * math.max(1, tonumber(level) or 1) then
		return "absurd experience gain"
	end
	return nil
end

-- item: {count, stackable, attrs = {name = number}}
function H.itemAnomaly(item)
	local count = tonumber(item.count) or 1
	if count < 1 or (item.stackable and count > H.limits.maxStack) then
		return "impossible count " .. count
	end
	for k, v in pairs(item.attrs or {}) do
		if type(v) == "number" and (v ~= v or v < -H.limits.maxAttr or v > H.limits.maxAttr) then
			return "impossible attribute " .. tostring(k) .. " = " .. enc(v)
		end
	end
	return nil
end

-- O86 (the Beastmaster wolf and its owner took each other for enemies; never reproduced): what a creature's target is,
-- seen from `owner`. Both are plain tables {id, isPlayer, isMonster, masterId, ownerId, partyLeaderId}; ownerId is the
-- player behind a summon. The test of the engine file builds them from creatures.
function H.targetKind(owner, target)
	if not target then
		return "none"
	end
	if target.id == owner.id then
		return "owner"
	end
	local side = target.isPlayer and target.id or target.ownerId
	if side then
		local ally = side == owner.id or (owner.partyLeaderId ~= nil and target.partyLeaderId == owner.partyLeaderId)
		if ally then
			return target.isPlayer and "ally" or "summon"
		end
		return target.isPlayer and "player" or "monster"
	end
	return "monster"
end

H.SUMMON_THROTTLE = 30 -- seconds between two lines of one rule for one tester
-- snap: {who, ownerTarget (a targetKind), summons = {{name, id, target (a targetKind)}}}; seen: {key = time}, kept by the
-- caller. Returns the list of {rule, who, summon, kind} that is new.
function H.summonAnomalies(snap, now, seen)
	local out = {}
	local function report(rule, summon, kind)
		local key = tostring(snap.who) .. "|" .. rule
		if seen and seen[key] and now - seen[key] < H.SUMMON_THROTTLE then
			return
		end
		if seen then
			seen[key] = now
		end
		out[#out + 1] = {rule = rule, who = snap.who, summon = summon and summon.name or nil, id = summon and summon.id or nil, kind = kind}
	end
	for _, sm in ipairs(snap.summons or {}) do
		if sm.target == "owner" then
			report("summon_targets_owner", sm, sm.target)
		elseif sm.target == "ally" or sm.target == "summon" then
			report("summon_targets_ally", sm, sm.target)
		end
	end
	if snap.ownerTarget == "summon" then
		report("owner_targets_summon", nil, snap.ownerTarget)
	end
	return out
end

-- once a minute the helper counts the testers in game; the server console gets a line when it changed (or every
-- ONLINE_EVERY minutes, so the log shows they are still there)
-- the live rules of the server (ChaosTestersCore) held to what closed test mode promises: a tester against a player is refused
-- (mode on), testers together are refused with the mode off and allowed with it on. `rules` = ChaosTestersCore
function H.closedGuards(rules)
	local out = {}
	if type(rules) ~= "table" or type(rules.sameSide) ~= "function" or type(rules.CLOSED_SYSTEMS) ~= "table" then
		return out
	end
	for system in pairs(rules.CLOSED_SYSTEMS) do
		out[system] = {
			mixed = not rules.sameSide(system, true, "tester", "player") and not rules.sameSide(system, true, "player", "tester"),
			off = not rules.sameSide(system, false, "tester", "tester"),
			together = rules.sameSide(system, true, "tester", "tester") and true or false}
	end
	return out
end

H.ONLINE_EVERY = 5
function H.onlineLine(count, last, minute)
	if count == last and (minute or 0) % H.ONLINE_EVERY ~= 0 then
		return nil
	end
	return string.format("%s testers online: %d", H.MARK, count)
end

-- ---------------------------------------------------------------- O584: keeping the drops like a player
-- The bag was wiped every 4 minutes, so no drop was ever sold, worn or compared. Now `!tester bag` only reports the backpack
-- (and tops the potions up); the bot sells at the Loot Buyer by the NPC trade window, wears a better piece by the move packet
-- and drops junk by the move packet. `!tester bag wipe` is the helper's last resort, counted as a failure in the report.
H.TRADERS = {"Material Broker", "Loot Buyer", "Wandering Merchant"}
H.EQUIP_MARGIN = 1 -- a piece must score this much more than the worn one
H.BAG_FULL = 0.7 -- the share of the backpack slots that sends a bot to sell
H.BAG_JAM = 0.9 -- a bag this full after the keeping counts as jammed (O802: the drops start at BAG_FULL now)
H.REPORT_MAX = 24 -- rows of the answer (a text message of the game is not a place for 60 items)

-- `shop <npc>`: a trader of the list only, any other name is no trader
function H.parseShop(arg)
	if type(arg) ~= "string" then
		return nil
	end
	local want = arg:lower():gsub("^%s+", ""):gsub("%s+$", "")
	for _, name in ipairs(H.TRADERS) do
		if name:lower() == want then
			return name
		end
	end
	return nil
end

-- `bag [wipe]`
function H.parseBag(arg)
	if arg == nil or arg == "" then
		return "report"
	end
	return tostring(arg):lower() == "wipe" and "wipe" or nil
end

-- row = {id, count, price, blocked, container, slot, score}; ctx = {want = {[id] = n}, currency = {[id] = true}}
-- kinds: supply (the potions), currency (coins), container (a bag), locked (the Loot Buyer refuses it: a unique, a locked
-- item), sell (the Loot Buyer buys it), junk (nothing buys it)
function H.itemKind(row, ctx)
	if (ctx.want or {})[row.id] then
		return "supply"
	end
	if (ctx.currency or {})[row.id] then
		return "currency"
	end
	if row.container then
		return "container"
	end
	if row.blocked then
		return "locked"
	end
	if (row.price or 0) > 0 then
		return "sell"
	end
	return "junk"
end

-- worn = {[slot] = score} (0 or nil: nothing worn); rows with `slot` and `score`. The row index of the piece that gains the
-- most over what is worn there, or nil. A piece the bot already tried and the server refused (`refused[id]`) is left out.
function H.betterPiece(worn, rows, refused)
	local best, gain = nil, H.EQUIP_MARGIN - 1
	for i, r in ipairs(rows or {}) do
		if r.slot and not (refused or {})[r.id] and r.kind ~= "supply" and r.kind ~= "currency" and r.kind ~= "container" then
			local g = (r.score or 0) - ((worn or {})[r.slot] or 0)
			if g > gain then
				best, gain = i, g
			end
		end
	end
	return best
end

-- the rows to drop when the bag has `size` slots and `used` are taken: at BAG_FULL or more (O802: was BAG_JAM), junk first,
-- the weakest and the smallest stack first, then (O802) the locked items the Loot Buyer refuses (a unique: a tester is no
-- collector), until the used share is under BAG_FULL - 0.1. Never a supply, coins, a bag or anything the Loot Buyer buys (that
-- is sold, not dropped). The 4 h run of 2026-11-29: a bag kept at 0.8 to 0.9 full ran out of room for the next kill within
-- 30 s (267 times) and a bag full of locked pieces was wiped 75 times. Returns row indexes.
function H.junkPlan(rows, used, size)
	local out = {}
	if size <= 0 or used / size < H.BAG_FULL then
		return out
	end
	local function order(list)
		table.sort(list, function(a, b)
			local ra, rb = rows[a], rows[b]
			if (ra.score or 0) ~= (rb.score or 0) then
				return (ra.score or 0) < (rb.score or 0)
			end
			if (ra.count or 1) ~= (rb.count or 1) then
				return (ra.count or 1) < (rb.count or 1)
			end
			return a < b
		end)
		return list
	end
	local junk, locked = {}, {}
	for i, r in ipairs(rows or {}) do
		if r.kind == "junk" then
			junk[#junk + 1] = i
		elseif r.kind == "locked" then
			locked[#locked + 1] = i
		end
	end
	order(junk)
	order(locked)
	for _, i in ipairs(locked) do
		junk[#junk + 1] = i
	end
	local left = used
	for _, i in ipairs(junk) do
		if left / size < H.BAG_FULL - 0.1 then
			break
		end
		out[#out + 1] = i
		left = left - 1
	end
	return out
end

-- the answer of `!tester bag`: rows (the backpack's own slots, each with its container index `i`), worn scores, size
-- {used, size, rows = [{i, id, cid, n, k, s, sc}], better = row index or nil, junk = [row index], sell = number of rows
-- the Loot Buyer buys, potions = {id = count}}
function H.bagReport(rows, worn, size, refused)
	local used = #rows
	local better = H.betterPiece(worn, rows, refused)
	local sells = 0
	for _, r in ipairs(rows) do
		if r.kind == "sell" then
			sells = sells + 1
		end
	end
	local out = {}
	for i, r in ipairs(rows) do
		if #out < H.REPORT_MAX or i == better then
			out[#out + 1] = {i = r.i, id = r.id, cid = r.clientId, n = r.count, k = r.kind, s = r.slot, sc = r.score, w = r.weight}
		end
	end
	local junk = {}
	for _, idx in ipairs(H.junkPlan(rows, used, size)) do
		junk[#junk + 1] = rows[idx].i
	end
	return {used = used, size = size, rows = out, better = better and rows[better].i or nil, junk = junk, sell = sells}
end


-- ---------------------------------------------------------------- O584: `!tester give <what>`: items for the crafting checks
-- item: a plain piece of the class kit (no rarity, an item level); orb <key> [n]: crafting orbs (ChaosCrafting.config.orbs keys,
-- also whetstone and sockets); gem: the smallest gem; rune: the first support rune; charm: a small charm; card: the first card.
-- The tester gets them in its own backpack. Never another character's.
H.GIVE_WHAT = {item = true, orb = true, gem = true, rune = true, charm = true, card = true}
H.GIVE_MAX = 20
function H.parseGive(arg)
	local what, rest = tostring(arg or ""):match("^%s*(%a+)%s*(.-)%s*$")
	what = what and what:lower()
	if not what or not H.GIVE_WHAT[what] then
		return nil
	end
	local key, n
	if what == "orb" then
		key, n = rest:match("^(%a+)%s*(%d*)$")
		if not key then
			return nil
		end
		key = key:lower()
	elseif rest ~= "" then
		n = rest:match("^(%d+)$")
		if not n then
			return nil
		end
	end
	n = tonumber(n) or 1
	return {what = what, key = key, n = math.max(1, math.min(H.GIVE_MAX, n))}
end

-- ---------------------------------------------------------------- O653: `!tester found`: what the bot's own drops can do
-- The bot reads its backpack and what it wears (no grant: everything in it was dropped, bought or won by the bot) so that it can spend its orbs,
-- gems, whetstones and runes (tester_checks.py craft_found) and wear a better piece (gear_chase). Rows (built by tester_helper.lua):
--   {i, id, cid, n, slot, score, orb = KEY, gem = true, rune = true, charm = true, card = true, set = KEY, unique = true, jewelry = true}
-- worn = {[slot] = {score, set, unique}}; state = {sets = {[set key] = worn pieces}, size = {[set key] = pieces of the set}}.
H.COMMANDS.found = true
H.CHASE_SET = 40      -- a piece of a set the bot wears already: each worn piece of the set is worth this much more
H.CHASE_SET_NEW = 10  -- the first piece of a set
H.CHASE_UNIQUE = 30   -- a unique is rare: chased over a plain piece of the same score
H.CHASE_JEWELRY = 50  -- a ring or a necklace for an empty slot
H.FOUND_MAX = 16      -- rows of each list of the answer

function H.parseFound(arg)
	local what = tostring(arg or ""):match("^%s*(%a*)%s*$")
	if what == nil then
		return nil, "usage: found"
	end
	what = what:lower()
	if what == "" or what == "state" then
		return "state"
	end
	return nil, "usage: found"
end

-- the score of a piece that knows sets: the plain gain over what is worn in its slot, plus a share of the set it would join, a unique, a jewel
-- for an empty slot. A set piece that is worn already in another slot of the same set counts the pieces worn; a full set adds nothing.
function H.chaseScore(row, worn, state)
	local w = (worn or {})[row.slot] or {}
	local gain = (row.score or 0) - (w.score or 0)
	local score = gain
	if row.set then
		local have = ((state or {}).sets or {})[row.set] or 0
		local size = ((state or {}).size or {})[row.set] or 99
		if w.set == row.set then
			have = have - 1 -- it replaces a piece of the same set: no gain from the set
		end
		if have < size then
			score = score + (have > 0 and H.CHASE_SET * have or H.CHASE_SET_NEW)
		end
	end
	if row.unique and not w.unique then
		score = score + H.CHASE_UNIQUE
	end
	if row.jewelry and (w.score or 0) == 0 then
		score = score + H.CHASE_JEWELRY
	end
	return score
end

-- the answer: orbs = {key = count}, drops (what can be crafted with: orb, gem, rune, charm, card), pieces (wearable, with `chase`),
-- `best` (the backpack slot of the piece that gains the most, or nil: it must beat the worn one by EQUIP_MARGIN)
function H.foundReport(rows, worn, state)
	local orbs, drops, pieces = {}, {}, {}
	local best, gain = nil, H.EQUIP_MARGIN - 1
	for _, r in ipairs(rows or {}) do
		if r.orb then
			orbs[r.orb] = (orbs[r.orb] or 0) + (r.n or 1)
		end
		local kind = r.orb and "orb" or (r.gem and "gem") or (r.rune and "rune") or (r.charm and "charm") or (r.card and "card") or nil
		if kind and #drops < H.FOUND_MAX then
			drops[#drops + 1] = {i = r.i, id = r.id, cid = r.cid, n = r.n, k = kind, key = r.orb}
		elseif r.slot and not kind and #pieces < H.FOUND_MAX then
			local c = H.chaseScore(r, worn, state)
			pieces[#pieces + 1] = {i = r.i, id = r.id, cid = r.cid, s = r.slot, sc = r.score, set = r.set, unique = r.unique and true or nil,
				jewelry = r.jewelry and true or nil, chase = c}
			if c > gain then
				best, gain = r.i, c
			end
		end
	end
	local out = {}
	for slot, w in pairs(worn or {}) do
		out[#out + 1] = {s = slot, id = w.id, sc = w.score, set = w.set, unique = w.unique and true or nil}
	end
	table.sort(out, function(a, b) return a.s < b.s end)
	return {orbs = orbs, drops = drops, pieces = pieces, best = best, worn = out, sets = (state or {}).sets or {}}
end

-- ---------------------------------------------------------------- O662 the weapon of the bot's own level
-- `!tester found` also answers `hands`: the weapons of the backpack and the weapon in each hand, so the bot can wear the one it bought at the
-- Gambler (the hands are not in BAG_SLOTS: the kit weapon stays there for the checks that never gear up). The helper reads, the bot wears.
-- rows: {i, id, cid, wt (weapon type), il (item level), sc (score), two (two-handed)}; worn: the same plus s (the slot).
H.HAND_WEAPON_TYPES = {[1] = true, [2] = true, [3] = true, [5] = true, [6] = true} -- sword, club, axe, distance, wand (4 is the shield, 7 the ammunition)
H.HAND_MAX = 8

function H.handReport(rows, worn)
	local bag = {}
	for _, r in ipairs(rows or {}) do
		if H.HAND_WEAPON_TYPES[r.wt] then
			bag[#bag + 1] = {i = r.i, id = r.id, cid = r.cid, wt = r.wt, il = r.il or 0, sc = r.sc or 0, two = r.two and true or nil, atk = r.atk}
		end
	end
	table.sort(bag, function(a, b)
		if a.sc ~= b.sc then
			return a.sc > b.sc
		end
		return a.i < b.i
	end)
	while #bag > H.HAND_MAX do
		table.remove(bag)
	end
	local out = {}
	for _, w in ipairs(worn or {}) do
		out[#out + 1] = {s = w.s, id = w.id, cid = w.cid, wt = w.wt, il = w.il or 0, sc = w.sc or 0, two = w.two and true or nil, atk = w.atk}
	end
	table.sort(out, function(a, b) return a.s < b.s end)
	return {bag = bag, worn = out}
end

-- ---------------------------------------------------------------- O654 the levelling journey on foot
-- `!tester journey [state | jump | hall] [keep ID] [skip ID,ID]`: what a person reads off the map and the hunt signs on the way from the
-- temple to the next hunt of the level: the hunt to go to (the teleport room's hunts, the window of progression_config.lua: hunts
-- whose middle level is within 0.8-1.1 x the level, widened by 0.05 a side until one fits), the temple's great teleport into the teleport
-- room (the gate), the stairs between its floors, the camp or town portal beside the bot, the depot locker and the nearest monster. The
-- walk, the steps onto the teleports, the fights and the trips are the bot's own; `jump` and `hall` are the helper's teleports that
-- the bot uses only as the counted fallback when the walk fails.
H.JOURNEY = {lo = 0.8, hi = 1.1, widen = 0.05, widenMax = 40, spread = 3, aim = 0.95, templeRadius = 24, sight = 15, crowd = 7}
-- world-places: old-map-only runtime:hunt_teleports.lua {
H.HALL = {x1 = 31590, x2 = 31705, y1 = 32225, y2 = 32290, z1 = 5, z2 = 7} -- the teleport room of Cinderhold, hunt_teleports_config.lua room
H.HALL_DOOR = {x = 31648, y = 32233, z = 7} -- where the temple's great teleport leads (temple_portals_config.lua: the hub of the market)
-- world-places: }
H.PORTAL_AID = 47810 -- townportal_config.lua aid.field: the town portal beside its caster
H.JOURNEY_WORDS = {state = true, jump = true, hall = true}

function H.parseJourney(arg)
	local usage = "usage: journey [state | jump | hall] [keep ID] [skip ID,ID] [near X Y Z]"
	local out = {what = "state", skip = {}}
	local want
	for tok in tostring(arg or ""):gmatch("%S+") do
		local low = tok:lower()
		if want == "keep" then
			if not tok:match("^[%w_%.%-]+$") or #tok > 48 then
				return nil, usage
			end
			out.keep, want = tok, nil
		elseif want == "skip" then
			local n = 0
			for id in tok:gmatch("[^,]+") do
				n = n + 1
				if not id:match("^[%w_%.%-]+$") or #id > 48 or n > 24 then
					return nil, usage
				end
				out.skip[id] = true
			end
			want = nil
		elseif want == "near" then
			-- O661: near X Y Z (three numbers, one word each): the hunt whose arrival is nearest to a place (the bounty walks)
			local n = tonumber(tok)
			if not n or n ~= n or math.abs(n) > 70000 then
				return nil, usage
			end
			out.nearList = out.nearList or {}
			out.nearList[#out.nearList + 1] = math.floor(n)
			if #out.nearList == 3 then
				out.near = {x = out.nearList[1], y = out.nearList[2], z = out.nearList[3]}
				out.nearList, want = nil, nil
			end
		elseif low == "near" and not out.near then
			want = "near"
		elseif low == "keep" or low == "skip" then
			want = low
		elseif H.JOURNEY_WORDS[low] then
			out.what = low
		else
			return nil, usage
		end
	end
	if want then
		return nil, usage
	end
	return out
end

-- the middle of a hunt's band (what the progression model calls its hunting level)
function H.journeyMid(entry)
	local l = type(entry) == "table" and entry.l or nil
	if type(l) ~= "table" or type(l[1]) ~= "number" then
		return nil
	end
	local hi = (type(l[2]) == "number" and l[2] > 0) and l[2] or l[1]
	return (l[1] + hi) / 2
end

local function journeyEntry(e, k)
	return {id = e.i, n = e.n, lo = e.l[1], hi = e.l[2], t = xyz(e.t), f = xyz(e.f), a = xyz(e.a), b = xyz(e.b), widen = k}
end

-- O661: the hunt of the teleport room whose arrival is nearest to `near` {x, y, z} among the ones the level may enter (the bounty walks: a contract's
-- hunt mark is a place of the map, the way there is the temple's teleport, the hall and that hunt's teleport). -> entry (stay = true), distance `d`
-- (tiles, the larger axis; a hunt on another floor counts 1000 more), or nil when no hunt has an arrival
function H.journeyNear(ports, level, near)
	if type(near) ~= "table" then
		return nil
	end
	local best, bd
	for _, e in ipairs(ports or {}) do
		if type(e) == "table" and type(e.i) == "string" and type(e.t) == "table" and type(e.a) == "table" and type(e.l) == "table"
			and type(e.l[1]) == "number" and e.l[1] <= (tonumber(level) or 0) then
			local d = math.max(math.abs(e.a.x - near.x), math.abs(e.a.y - near.y)) + (e.a.z ~= near.z and 1000 or 0)
			if not bd or d < bd or (d == bd and e.i < best.i) then
				best, bd = e, d
			end
		end
	end
	if not best then
		return nil
	end
	local out = journeyEntry(best, 0)
	out.stay, out.d = true, bd
	return out
end

-- the hunt a character of `level` goes to next: ports = ChaosHuntTeleports.ports() rows {i, n, l = {lo, hi}, t, f, a, b}; opts = {keep = id
-- (the hunt it is at: kept while it still fits), skip = {id = true} (hunts that hurt it), seed = number (turns the choice so a hundred
-- bots do not share one hunt)}. -> entry {id, n, lo, hi, t, f, a, b, widen, stay}, or nil when the room lists no hunt; `above` is set
-- when every hunt needs more than the level (the bot cannot go in: the lowest one is returned)
function H.journeyPick(ports, level, opts)
	opts = opts or {}
	level = tonumber(level) or 0
	local J = H.JOURNEY
	if opts.near then
		local e = H.journeyNear(ports, level, opts.near)
		if e then
			return e
		end
	end
	local function pool(useSkip)
		local list = {}
		for _, e in ipairs(ports or {}) do
			if type(e) == "table" and type(e.i) == "string" and type(e.t) == "table" and H.journeyMid(e)
				and not (useSkip and opts.skip and opts.skip[e.i]) then
				list[#list + 1] = e
			end
		end
		return list
	end
	for _, useSkip in ipairs({true, false}) do
		local list = pool(useSkip)
		for k = 0, J.widenMax do
			local lo, hi = (J.lo - J.widen * k) * level, (J.hi + J.widen * k) * level
			local fit = {}
			for _, e in ipairs(list) do
				local mid = H.journeyMid(e)
				if e.l[1] <= level and mid >= lo and mid <= hi then
					fit[#fit + 1] = e
				end
			end
			if #fit > 0 then
				for _, e in ipairs(fit) do
					if opts.keep and e.i == opts.keep then
						local out = journeyEntry(e, k)
						out.stay = true
						return out
					end
				end
				local aim = J.aim * level
				table.sort(fit, function(a, b)
					local da, db = math.abs(H.journeyMid(a) - aim), math.abs(H.journeyMid(b) - aim)
					if da ~= db then
						return da < db
					end
					return a.i < b.i
				end)
				local n = math.min(#fit, J.spread)
				return journeyEntry(fit[(math.floor(tonumber(opts.seed) or 0) % n) + 1], k)
			end
		end
		-- no hunt in the widest window: the highest band the level may enter, else the lowest of all (the bot cannot go in)
		local best, lowest
		for _, e in ipairs(list) do
			if e.l[1] <= level and (not best or e.l[1] > best.l[1] or (e.l[1] == best.l[1] and e.i < best.i)) then
				best = e
			end
			if not lowest or e.l[1] < lowest.l[1] or (e.l[1] == lowest.l[1] and e.i < lowest.i) then
				lowest = e
			end
		end
		if best or lowest then
			local out = journeyEntry(best or lowest, -1)
			out.above = best == nil or nil
			return out
		end
	end
	return nil
end

function H.journeyInHall(pos)
	local h = H.HALL
	return type(pos) == "table" and pos.x >= h.x1 and pos.x <= h.x2 and pos.y >= h.y1 and pos.y <= h.y2 and pos.z >= h.z1 and pos.z <= h.z2
end

-- where the bot is: the teleport room, the temple, or elsewhere (a hunt, a street)
function H.journeyZone(pos, temple)
	if H.journeyInHall(pos) then
		return "hall"
	end
	if type(pos) == "table" and type(temple) == "table" and pos.z == temple.z and cheb(pos, temple) <= H.JOURNEY.templeRadius then
		return "temple"
	end
	return "other"
end

-- the nearest tile round `around` (same floor, within `radius`) whose facts `pred` accepts: tileAt(x, y, z) -> {dest = {x, y, z} of a
-- teleport, change = "up" | "down" for a floor change, aid = action id of an item} or nil. -> {x, y, z, info}
function H.journeyFind(tileAt, around, radius, pred)
	local best, bestD
	for dx = -radius, radius do
		for dy = -radius, radius do
			local x, y, z = around.x + dx, around.y + dy, around.z
			local info = tileAt(x, y, z)
			if info and pred(info) then
				local d = math.max(math.abs(dx), math.abs(dy)) * 10 + math.min(math.abs(dx), math.abs(dy))
				if not bestD or d < bestD then
					best, bestD = {x = x, y = y, z = z, info = info}, d
				end
			end
		end
	end
	return best
end

-- the temple's teleport into the teleport room: a teleport whose destination is the hub of the market
function H.journeyIsGate(info)
	local d, door = info and info.dest, H.HALL_DOOR
	return type(d) == "table" and d.z == door.z and cheb(d, door) <= 6
end

function H.journeyIsStairs(info, want)
	return info and info.change ~= nil and (want == nil or info.change == want)
end

function H.journeyIsPortal(info)
	return info and info.aid == H.PORTAL_AID
end

-- the answer line: the probe cut down (scalars, short lists), the places as {x, y, z}
function H.journeyAnswer(probe, extra)
	local out = {}
	if type(probe) == "table" then
		for _, k in ipairs({"level", "zone", "pz", "stay", "above", "crowd", "hot", "monster"}) do
			local c = cutValue(probe[k], 3)
			if c ~= nil then
				out[k] = c
			end
		end
		out.pos = xyz(probe.pos)
		for _, k in ipairs({"gate", "portal", "spot"}) do
			out[k] = xyz(probe[k])
		end
		if type(probe.town) == "table" then
			out.town = {field = xyz(probe.town.field), back = xyz(probe.town.back)}
		end
		local l = probe.locker
		if type(l) == "table" then
			out.locker = {x = l.x, y = l.y, z = l.z, cid = l.cid, sp = l.sp, spot = xyz(l.spot)}
		end
		if type(probe.stairs) == "table" then
			out.stairs = {up = xyz(probe.stairs.up), down = xyz(probe.stairs.down)}
		end
		local p = probe.pick
		if type(p) == "table" then
			out.pick = {id = p.id, n = type(p.n) == "string" and p.n:sub(1, 40) or nil, lo = p.lo, hi = p.hi, t = xyz(p.t), f = xyz(p.f),
				a = xyz(p.a), b = xyz(p.b), widen = p.widen, d = p.d, z = p.t and p.t.z or nil}
		end
	end
	for k, v in pairs(extra or {}) do
		out[k] = v
	end
	return out
end

-- ---------------------------------------------------------------- O658 `!tester gold [to N]`: the gold of a bot that gears up
-- `gold` reads the bank balance and the gold in the backpack. `gold to N` is a TEST ONLY top-up of the BANK to N, the fallback of the gear-up
-- of tester_checks.py (a bot that cannot pay for the potions and the basic pieces it buys at the shops): at most GOLD_STEP a call and GOLD_CAP
-- for a bot until the helper is reloaded; the bot counts every grant in its report. Only a tester character gets it (the guard of every
-- command, `eligible`); a player's words are left alone.
H.COMMANDS.gold = true
H.COMMANDS.explode = true     -- O671: O669 and O666 added the commands and not these two words: the bots read "unknown command"
H.COMMANDS.wsendgame = true
H.GOLD_STEP = 3000000
H.GOLD_CAP = 16000000

function H.parseGold(arg)
	local usage = "usage: gold [to N]"
	local s = tostring(arg or "")
	if s:match("^%s*$") then
		return {}
	end
	local n = s:match("^%s*[Tt][Oo]%s+(%d+)%s*$")
	n = tonumber(n)
	if not n or n < 1 then
		return nil, usage
	end
	return {to = math.min(n, H.GOLD_CAP)}
end

-- ---------------------------------------------------------------- O686 phase 8 `!tester spellup` (TEST ONLY, the live pass of the spell upgrades)
-- state | log [clear] | h | forms | combos | mob | clear | rank SPELL RANK | seals [W [R [P]]]: the probe of the spell ranks, Forms, combos and awakening of the bot, a TEST ONLY
-- grant of a rank (0-20) or of Seals (0-999 each), the monster health factor H on two fresh copies of a monster nearby (switch off, then on),
-- and the log of the factors the hooks of ChaosPassiveDealt applied to the bot's hits. Only a tester character gets it (the guard of every command).
H.COMMANDS.spellup = true
H.SPELLUP_USAGE = "usage: spellup [state | log [clear] | h | forms | combos | lane [rat [ID]] | chi | mob [clear] | mana | health | hurt [PERCENT] | ally NAME | pack [N] | clear | rank SPELL RANK [PERCENT] | near SPELL | seals [N] | sig [clear] | fstat [clear] | pick SPELL F1 F2 | awk [SPELL] | class VOCATION | source waystone TIER [first] | source rift G [fail] | source pinnacle]"

function H.parseSpellup(arg)
	local s = tostring(arg or "")
	if s:match("^%s*$") then
		return {what = "state"}
	end
	local word, rest = s:match("^%s*(%a+)%s*(.-)%s*$")
	word = word and word:lower()
	if word == "lane" and (rest == "" or rest == "rat" or rest:match("^rat %d+$")) then -- F2: `rat ID` names the spell the Rat is for
		return {what = "lane", rat = rest ~= "", spell = tonumber(rest:match("^rat (%d+)$"))}
	elseif word == "chi" and rest == "" then -- F2, TEST ONLY: the Monk line's chi to the top
		return {what = "chi"}
	elseif word == "mob" and rest:lower() == "clear" then -- phase 8c: the Rats of the earlier `mob` removed
		return {what = "mob", clear = true}
	elseif word == "hurt" then -- phase 8d, TEST ONLY: health to PERCENT (default 50) of the maximum, so a heal or a leech has something to heal
		local p = rest == "" and 50 or tonumber(rest:match("^(%d+)$"))
		if not p or p < 1 or p > 99 then
			return nil, H.SPELLUP_USAGE
		end
		return {what = "hurt", pct = p}
	elseif word == "pack" then -- phase 8d, TEST ONLY: N monsters (default 6) of the kind that stands nearest, around the bot, the first one its target
		local n = rest == "" and 6 or tonumber(rest:match("^(%d+)$"))
		if not n or n < 1 or n > 12 then
			return nil, H.SPELLUP_USAGE
		end
		return {what = "pack", n = n}
	elseif word == "ally" then -- phase 8d, TEST ONLY: the bot stands beside the named player (the reflect of a heal needs an ally within 4 sqm)
		local nm = rest:match("^(%a[%w' ]*)$")
		if not nm then
			return nil, H.SPELLUP_USAGE
		end
		return {what = "ally", name = nm}
	elseif word == "state" or word == "h" or word == "clear" or word == "forms" or word == "combos" or word == "mob" or word == "mana" or word == "health" then
		if rest ~= "" then
			return nil, H.SPELLUP_USAGE
		end
		return {what = word}
	elseif word == "log" then
		if rest == "" then
			return {what = "log"}
		elseif rest:lower() == "clear" then
			return {what = "log", clear = true}
		end
		return nil, H.SPELLUP_USAGE
	elseif word == "rank" then
		local a, b, c = rest:match("^(%d+)%s+(%d+)%s*(%d*)$")
		a, b, c = tonumber(a), tonumber(b), tonumber(c)
		if not a or not b or a > 499 or b > 20 or (c and (c > 99 or b >= 20)) then
			return nil, H.SPELLUP_USAGE
		end
		return {what = "rank", spell = a, rank = b, pct = c} -- phase 8d: PERCENT of the way to the next rank (SP into the rank), for the window's bar
	elseif word == "sig" or word == "fstat" then -- phase 8b: the signature record, the Forms' gain record
		if rest == "" then
			return {what = word}
		elseif rest:lower() == "clear" then
			return {what = word, clear = true}
		end
		return nil, H.SPELLUP_USAGE
	elseif word == "pick" then -- phase 8b, TEST ONLY: the Form picks written straight into the spell's state (no price, no window)
		local a, b, c = rest:match("^(%d+)%s+(%d+)%s+(%d+)$")
		a, b, c = tonumber(a), tonumber(b), tonumber(c)
		if not a or a > 499 or b > 2 or c > 2 then
			return nil, H.SPELLUP_USAGE
		end
		return {what = "pick", spell = a, f1 = b, f2 = c}
	elseif word == "awk" then -- the awakened slots (or one spell): rank, Forms, awakened bit, known by class
		if rest == "" then
			return {what = "awk"}
		end
		local a = tonumber(rest:match("^(%d+)$"))
		if not a or a > 499 then
			return nil, H.SPELLUP_USAGE
		end
		return {what = "awk", spell = a}
	elseif word == "class" then -- phase 8b, TEST ONLY: the vocation changed on the game's own path (ChaosClasses.applyVocation)
		local a = tonumber(rest:match("^(%d+)$"))
		if a and a >= 1 and a <= 60 then
			return {what = "class", voc = a}
		end
		if rest:match("^%a[%a ]*$") then -- by name ("Warrior", "Iron Sage")
			return {what = "class", name = rest:lower()}
		end
		return nil, H.SPELLUP_USAGE
	elseif word == "source" then -- phase 8b, TEST ONLY: the Seal credit of a content, by the content's own credit function
		local kind, a, b = rest:match("^(%a+)%s*(%d*)%s*(%a*)$")
		kind = kind and kind:lower()
		a = tonumber(a)
		if kind == "waystone" and a and a >= 1 and a <= 25 and (b == "" or b:lower() == "first") then
			return {what = "source", kind = "waystone", tier = a, first = b ~= ""}
		elseif kind == "rift" and a and a >= 1 and a <= 60 and (b == "" or b:lower() == "fail") then
			return {what = "source", kind = "rift", g = a, fail = b ~= ""}
		elseif kind == "pinnacle" and not a and b == "" then
			return {what = "source", kind = "pinnacle"}
		end
		return nil, H.SPELLUP_USAGE
	elseif word == "near" then
		local a = rest:match("^(%d+)$")
		a = tonumber(a)
		if not a or a > 499 then
			return nil, H.SPELLUP_USAGE
		end
		return {what = "near", spell = a}
	elseif word == "seals" then
		local nums = {}
		for n in rest:gmatch("%S+") do
			if not n:match("^%d+$") or #nums >= 3 then
				return nil, H.SPELLUP_USAGE
			end
			nums[#nums + 1] = tonumber(n)
		end
		if #nums == 0 then
			return {what = "seals"}
		end
		-- O871 phase 2: one Seal counter; three numbers (the old W R P form) are summed
		return {what = "seals", count = math.min(9999, (nums[1] or 0) + (nums[2] or 0) + (nums[3] or 0))}
	end
	return nil, H.SPELLUP_USAGE
end

-- gold to add to the bank: -> give, reason (reason only when nothing is given for a rule)
function H.goldPlan(bank, want, given)
	bank, given = tonumber(bank) or 0, tonumber(given) or 0
	if want <= bank then
		return 0, nil
	end
	local left = H.GOLD_CAP - given
	if left <= 0 then
		return 0, "the grant limit of this bot is used up"
	end
	return math.min(want - bank, H.GOLD_STEP, left), nil
end

-- ---------------------------------------------------------------- O803 bots that walk and explore
-- `!tester path toward X Y Z`: a leg of a long walk (the engine's own path search gives up on far goals): a free tile about H.TOWARD.leg
-- tiles on the way to the goal, with a little side step so two walks to one goal do not trace the same line; `!tester explore`: the
-- places round the bot it has not seen (map marks, teleports and stairs, NPCs), `explore regions`: the map's places by region of
-- H.EXPLORE.region tiles (the bots share the world out by it); `!tester tile X Y Z`: what a tile is (a refused step, a landing).
-- Nothing here moves a character.
H.COMMANDS.explore = true
H.COMMANDS.tile = true
H.TOWARD = {leg = 14, near = 16, sides = {0, 3, -3, 6, -6}, shorter = {14, 10, 6}}
H.EXPLORE = {range = 60, rangeMax = 120, limit = 40, region = 64, regionsMax = 400, gates = 7, gatesMax = 12, npcs = 12,
	kinds = {temple = true, depot = true, craft = true, bank = true, bless = true, travel = true, shop = true, hunt = true, npc = true,
		portal = true, dungeon = true, quest = true, questgoal = true}} -- boss marks and guild halls are left out: a boss room is no walk

local function num3(arg, word)
	local x, y, z = tostring(arg or ""):match("^%s*" .. word .. "%s+(%d+)%s+(%d+)%s+(%d+)%s*$")
	if not x then
		return nil
	end
	x, y, z = tonumber(x), tonumber(y), tonumber(z)
	if x < 1 or y < 1 or x > 65535 or y > 65535 or z > 15 then
		return nil
	end
	return x, y, z
end

-- "toward X Y Z" (any case) -> {kind = "toward", x, y, z} or nil
function H.parseToward(arg)
	local x, y, z = num3(tostring(arg or ""):lower(), "toward")
	return x and {kind = "toward", x = x, y = y, z = z} or nil
end

-- O840 follow-up: a `toward` goal on another floor with no floor change in reach: the goal's x, y on the walker's floor (one more leg
-- there), while the goal is farther than `radius` (the floor change search reads that far round the walker); nil when it is nearer:
-- the search saw the ground round the goal already, there is no way up or down here
function H.towardFlat(from, dest, radius)
	if type(from) ~= "table" or type(dest) ~= "table" or from.z == dest.z then
		return nil
	end
	if math.max(math.abs(dest.x - from.x), math.abs(dest.y - from.y)) <= (radius or H.FLOOR.radius) then
		return nil
	end
	return {x = dest.x, y = dest.y, z = from.z}
end

-- O991 (helper v74): the search distance of the helper's Creature:getPathTo calls. With 0 the engine's search (Map::getPathMatching)
-- stops after 100 closed nodes: on open ground it closes every tile nearer the start than the goal by steps first (a straight step costs
-- 10, a diagonal 25), so a goal 8 or more tiles away was "no path" (live run 48937350021: 14069 map routes planned, the 10 tile legs of
-- 90 targets refused in 3 to 24 s). With a distance the engine searches a box that far round the walker, up to its 512 nodes: the leg's
-- distance and a margin for a detour, never under H.SEARCH.min (tester_worldroute.py search_dist mirrors it).
H.SEARCH = {pad = 8, min = 12}
function H.searchDist(from, to)
	if type(from) ~= "table" or type(to) ~= "table" then
		return H.SEARCH.min
	end
	local d = math.max(math.abs((tonumber(to.x) or 0) - (tonumber(from.x) or 0)), math.abs((tonumber(to.y) or 0) - (tonumber(from.y) or 0)))
	return math.max(d + H.SEARCH.pad, H.SEARCH.min)
end

-- the tiles to try as the end of one leg from `from` toward `dest` (same floor): along the line at H.TOWARD.shorter lengths, each with the
-- side steps of H.TOWARD.sides across the line; the side order is turned by `seed`. A goal within H.TOWARD.near is its own leg.
function H.towardCandidates(from, dest, seed)
	if type(from) ~= "table" or type(dest) ~= "table" or from.z ~= dest.z then
		return {}
	end
	local dx, dy = dest.x - from.x, dest.y - from.y
	local d = math.max(math.abs(dx), math.abs(dy))
	if d <= H.TOWARD.near then
		return {{x = dest.x, y = dest.y, z = dest.z}}
	end
	local len = math.sqrt(dx * dx + dy * dy)
	local ux, uy = dx / len, dy / len
	local side, out, seen = {0}, {}, {}
	local rest = {}
	for _, v in ipairs(H.TOWARD.sides) do
		if v ~= 0 then rest[#rest + 1] = v end
	end
	local turn = #rest > 0 and (math.floor(tonumber(seed) or 0) % #rest) or 0
	for i = 1, #rest do
		side[#side + 1] = rest[(i - 1 + turn) % #rest + 1] -- straight on first, then the sides in an order the seed turns
	end
	for _, l in ipairs(H.TOWARD.shorter) do
		for _, s in ipairs(side) do
			local x = math.floor(from.x + ux * l - uy * s + 0.5)
			local y = math.floor(from.y + uy * l + ux * s + 0.5)
			local k = x .. "," .. y
			if not seen[k] then
				seen[k] = true
				out[#out + 1] = {x = x, y = y, z = from.z}
			end
		end
	end
	return out
end

-- "explore [R]" | "explore regions" -> {what = "near", range} | {what = "regions"}; nil + usage
function H.parseExplore(arg)
	local usage = "usage: explore [RANGE] | regions"
	local a = tostring(arg or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
	if a == "" then
		return {what = "near", range = H.EXPLORE.range}
	end
	if a == "regions" then
		return {what = "regions"}
	end
	local r = tonumber(a)
	if r and r == math.floor(r) and r >= 1 then
		return {what = "near", range = math.min(r, H.EXPLORE.rangeMax)}
	end
	return nil, usage
end

-- "tile X Y Z" args -> x, y, z or nil + usage
function H.parseTile(arg)
	local x, y, z = num3("tile " .. tostring(arg or ""), "tile")
	if not x then
		return nil, "usage: tile X Y Z"
	end
	return {x = x, y = y, z = z}
end

-- the map marks round `pos` a bot may walk to: kinds of H.EXPLORE.kinds, the same floor or one up or down (a floor counts 50 tiles),
-- within `range`, nearest first, at most `limit`; {k, n (cut to 40), x, y, z, d}
function H.exploreMarks(marks, pos, range, limit)
	local out = {}
	if type(pos) ~= "table" then
		return out
	end
	range = tonumber(range) or H.EXPLORE.range
	for _, m in ipairs(marks or {}) do
		if type(m) == "table" and H.EXPLORE.kinds[m.k] and tonumber(m.x) and tonumber(m.y) and tonumber(m.z) and math.abs(m.z - pos.z) <= 1 then
			local d = math.max(math.abs(m.x - pos.x), math.abs(m.y - pos.y))
			if d <= range then
				out[#out + 1] = {k = m.k, n = tostring(m.n or ""):sub(1, 40), x = m.x, y = m.y, z = m.z, d = d + 50 * math.abs(m.z - pos.z)}
			end
		end
	end
	table.sort(out, function(a, b)
		if a.d ~= b.d then return a.d < b.d end
		if a.x ~= b.x then return a.x < b.x end
		return a.y < b.y
	end)
	for i = #out, (limit or H.EXPLORE.limit) + 1, -1 do
		out[i] = nil
	end
	return out
end

-- the key of the region of a position ("rx:ry:z", regions of `size` tiles)
function H.regionKey(p, size)
	size = size or H.EXPLORE.region
	return math.floor(p.x / size) .. ":" .. math.floor(p.y / size) .. ":" .. p.z
end

-- the map's places by region: [{key, x, y, z (the first place of the region), n (places in it)}], sorted by key, at most H.EXPLORE.regionsMax
function H.exploreRegions(marks, size)
	local by, out = {}, {}
	for _, m in ipairs(marks or {}) do
		if type(m) == "table" and H.EXPLORE.kinds[m.k] and tonumber(m.x) and tonumber(m.y) and tonumber(m.z) then
			local k = H.regionKey(m, size)
			local r = by[k]
			if not r then
				r = {key = k, x = m.x, y = m.y, z = m.z, n = 0}
				by[k] = r
				out[#out + 1] = r
			end
			r.n = r.n + 1
		end
	end
	table.sort(out, function(a, b) return a.key < b.key end)
	for i = #out, H.EXPLORE.regionsMax + 1, -1 do
		out[i] = nil
	end
	return out
end

-- ---------------------------------------------------------------- O806 `!tester npcs [list [PAGE] | wallet]` (the bots do quests and talk with NPCs)
-- list: every NPC on the map ({n, x, y, z}, by name, H.NPCS.page a page: the bots spread their talks over them by region); wallet: the
-- bot's own gold (bank and carried), experience, level, position and whether it stands on ground (a trip's and a quest reward's before and
-- after). Nothing here moves a character or gives anything.
H.COMMANDS.npcs = true
H.NPCS = {page = 60, max = 600}

function H.parseNpcs(arg)
	local usage = "usage: npcs [list [PAGE] | wallet]"
	local s = tostring(arg or ""):lower()
	if s:match("^%s*$") then
		return {what = "list", page = 1}
	end
	if s:match("^%s*wallet%s*$") then
		return {what = "wallet"}
	end
	local p = s:match("^%s*list%s*(%d*)%s*$")
	if p then
		p = tonumber(p) or 1
		if p < 1 then
			return nil, usage
		end
		return {what = "list", page = p}
	end
	return nil, usage
end

-- the NPCs of `list` ({name, x, y, z} or {n, ...}) once each (a name and a tile), sorted by name, names cut to 40, at most H.NPCS.max;
-- -> the page `page` of them, the page count and the total
function H.npcPage(list, page)
	local seen, all = {}, {}
	for _, c in ipairs(list or {}) do
		local name = type(c) == "table" and (c.n or c.name)
		if type(name) == "string" and name ~= "" and tonumber(c.x) and tonumber(c.y) and tonumber(c.z) then
			local key = name .. "@" .. c.x .. "," .. c.y .. "," .. c.z
			if not seen[key] and #all < H.NPCS.max then
				seen[key] = true
				all[#all + 1] = {n = name:sub(1, 40), x = c.x, y = c.y, z = c.z}
			end
		end
	end
	table.sort(all, function(a, b)
		if a.n ~= b.n then return a.n < b.n end
		if a.x ~= b.x then return a.x < b.x end
		return a.y < b.y
	end)
	local pages = math.max(1, math.ceil(#all / H.NPCS.page))
	page = math.max(1, math.floor(tonumber(page) or 1))
	local out = {}
	for i = (page - 1) * H.NPCS.page + 1, math.min(#all, page * H.NPCS.page) do
		out[#out + 1] = all[i]
	end
	return out, pages, #all
end

-- ---------------------------------------------------------------- O805 bots that use the market and trade with each other
-- `!tester count [ID ...]`: the gold the bot carries, its bank and how many of each item id it holds (read only: no potion top-up, unlike
-- `bag`). The bots read it before and after a trade window and a market buy: gold or an item that did not move, one that came twice.
H.COMMANDS.count = true
H.COUNT_MAX = 9   -- all five health tiers and four mana tiers in one snapshot
H.COUNT_USAGE = "usage: count [ID ...] (at most 9 item ids)"
function H.parseCount(arg)
	local ids, seen = {}, {}
	for w in tostring(arg or ""):gmatch("%S+") do
		local n = tonumber(w)
		if not n or n ~= math.floor(n) or n < 1 or n > 65535 then
			return nil, H.COUNT_USAGE
		end
		if not seen[n] then
			seen[n] = true
			ids[#ids + 1] = n
		end
	end
	if #ids > H.COUNT_MAX then
		return nil, H.COUNT_USAGE
	end
	return ids
end

-- ---------------------------------------------------------------- O807: `!tester house` (bots use the depot, the bank and houses)
-- mine | free [N] | look ID | leave: the facts of the bot's own house, the free houses of its town nearest first, one house (its entry, doors,
-- beds and whether the bot stands in it; never the name of another owner), and the TEST ONLY give-back of the bot's own house when its own
-- !leavehouse did not work (testers.py counts it). Nothing here buys a house or moves a character.
H.COMMANDS.house = true
H.HOUSE_FREE = 6       -- houses of `free` by default
H.HOUSE_FREE_MAX = 12
H.HOUSE_ITEMS = 20     -- movable items of the own house in the answer
H.HOUSE_USAGE = "usage: house [mine | free [N] | look ID | leave]"

function H.parseHouse(arg)
	local s = tostring(arg or "")
	if s:match("^%s*$") then
		return {what = "mine"}
	end
	local word, rest = s:match("^%s*(%a+)%s*(.-)%s*$")
	word = word and word:lower()
	if word == "mine" or word == "leave" then
		if rest ~= "" then
			return nil, H.HOUSE_USAGE
		end
		return {what = word}
	elseif word == "free" then
		local n = rest == "" and H.HOUSE_FREE or tonumber(rest:match("^(%d+)$"))
		if not n or n < 1 then
			return nil, H.HOUSE_USAGE
		end
		return {what = "free", n = math.min(n, H.HOUSE_FREE_MAX)}
	elseif word == "look" then
		local id = tonumber(rest:match("^(%d+)$") or "")
		if not id or id < 1 then
			return nil, H.HOUSE_USAGE
		end
		return {what = "look", id = id}
	end
	return nil, H.HOUSE_USAGE
end

-- the price of a house as the broker says it (service_npcs_core.lua K.price: tiles x the price of a tile)
function H.housePrice(tiles, perSqm)
	tiles, perSqm = tonumber(tiles) or 0, tonumber(perSqm) or 0
	if tiles < 1 or perSqm < 1 then
		return 0
	end
	return math.floor(tiles * perSqm)
end

-- rows {id, name, town, owner, entry = {x, y, z}, tiles}: the free ones (owner 0) of `town` (nil: any), nearest to `from` first (a floor counts
-- 50 tiles), at most n; {id, name, entry, tiles, price, d}
function H.freeHouses(rows, town, from, n, perSqm)
	local out = {}
	for _, h in ipairs(rows or {}) do
		local e = type(h) == "table" and h.entry
		if e and tonumber(e.x) and (tonumber(h.owner) or 0) == 0 and (town == nil or h.town == town) then
			local d = from and (math.max(math.abs(e.x - from.x), math.abs(e.y - from.y)) + 50 * math.abs(e.z - from.z)) or 0
			out[#out + 1] = {id = h.id, name = tostring(h.name or ""):sub(1, 60), entry = {x = e.x, y = e.y, z = e.z}, tiles = h.tiles,
				price = H.housePrice(h.tiles, perSqm), d = d}
		end
	end
	table.sort(out, function(a, b)
		if a.d ~= b.d then return a.d < b.d end
		return (a.id or 0) < (b.id or 0)
	end)
	while #out > (n or H.HOUSE_FREE) do
		out[#out] = nil
	end
	return out
end

-- the names of an access list text (one per line; "#" starts a comment, a "!" line is an exclusion the base keeps): at most 50
function H.houseGuests(text)
	local out = {}
	for line in (tostring(text or "") .. "\n"):gmatch("([^\n]*)\n") do
		line = line:gsub("\r", ""):match("^%s*(.-)%s*$")
		if line ~= "" and line:sub(1, 1) ~= "#" and #out < 50 then
			out[#out + 1] = line:sub(1, 40)
		end
	end
	return out
end

-- the free walkable tile of a house nearest its entry: tiles {x, y, z, free}; nil when none
function H.insideTile(tiles, entry)
	local best, bd
	for _, t in ipairs(tiles or {}) do
		if t.free and entry then
			local d = math.max(math.abs(t.x - entry.x), math.abs(t.y - entry.y)) + 50 * math.abs(t.z - entry.z)
			if not bd or d < bd then
				best, bd = {x = t.x, y = t.y, z = t.z}, d
			end
		end
	end
	return best
end

-- ---------------------------------------------------------------- O815 bots that use the Character Bazaar and auctions (v52)
-- `!tester auction expire offer ID | order ID`: TEST ONLY, closed test mode: the bot's own active offer (or buy order) of the testers' book
-- (realm 900000001) expires now, so the run sees the market's own sweep return the item (or the escrow) without waiting a day
H.COMMANDS.auction = true
H.AUCTION_USAGE = "usage: auction expire offer ID | auction expire order ID"
function H.parseAuction(arg)
	local what, kind, id = tostring(arg or ""):match("^%s*(%a+)%s+(%a+)%s+(%d+)%s*$")
	id = tonumber(id)
	if what ~= "expire" or (kind ~= "offer" and kind ~= "order") or not id or id < 1 or id > 2147483647 then
		return nil, H.AUCTION_USAGE
	end
	return {what = what, kind = kind, id = id}
end

-- ---------------------------------------------------------------- O864 phase 7 `!tester realmwar` (TEST ONLY, the Realm War)
-- state | source KIND LEVEL: the bot's war week as realmwar.lua holds it (side, points, the activity of the war day, the carry, the points under
-- the weekly cap) and, in the closed test mode only, one content source credited through ChaosRealmWar.onSource as the content itself calls it,
-- with the state before and after (tester_checks.py closed_realmwar holds the gain to realm_war_model.py). A tester's row has tester = 1: never in
-- the score, a board or the website. While realmwar_config.lua enabled = false the answer is {err = "realm war off"} and nothing runs.
H.COMMANDS.realmwar = true
H.REALMWAR_USAGE = "usage: realmwar [state | source rift|greater|descent|waystone|pinnacle|invasion LEVEL]"
H.REALMWAR_SOURCES = {rift = true, greater = true, descent = true, waystone = true, pinnacle = true, invasion = true}

function H.parseRealmwar(arg)
	local s = tostring(arg or ""):lower()
	if s:match("^%s*$") or s:match("^%s*state%s*$") then
		return {what = "state"}
	end
	local kind, level = s:match("^%s*source%s+(%a+)%s+([%d%.]+)%s*$")
	level = tonumber(level)
	if kind and H.REALMWAR_SOURCES[kind] and level and level >= 0 and level <= 3000 then
		return {what = "source", kind = kind, level = level}
	end
	return nil, H.REALMWAR_USAGE
end

-- ---------------------------------------------------------------- O964 `!tester paths` (helper v60, the Wandering Paths / Sendas Errantes)
-- state | path | mon | expire offer | expire path | hold | release: what tester_checks.py wandering_paths reads of the path system while the bot
-- plays it through its own window (opcode 100: offer, buy, enter, leave). `state` is the bot's offer storages, its gold, the config numbers the
-- check holds the prices to, the running path (the end against its length, the kills, the bonuses and the experience multiplier the real
-- callback gives) and the guide to the nearest monster of the path's area; `path` the engine's path to it; `mon` the monsters round the bot
-- with the path's health multiplier on each. TEST ONLY and closed test mode only: `expire offer` lapses the offer now, `expire path` ends the
-- running path at the next tick (the 20 and 30 minutes are not waited out), `hold` parks the bot's bank and carried gold (the "not enough
-- gold" refusal), `release` gives it back. While wandering_paths_config.lua enabled = false every answer is {err = "wandering paths off"}.
H.COMMANDS.altar = true
H.COMMANDS.paths = true
H.PATHS_USAGE = "usage: paths [state | path | mon | camp | ledger on | ledger off | expire offer | expire path | hold | release]"
H.PATHS_OFF = "wandering paths off"
H.PATHS_REACH = 4

function H.parsePaths(arg)
	local words = {}
	for w in tostring(arg or ""):lower():gmatch("%S+") do
		words[#words + 1] = w
	end
	local a, b = words[1] or "state", words[2]
	if #words <= 1 and (a == "state" or a == "path" or a == "mon" or a == "hold" or a == "release" or a == "camp") then
		return {what = a}
	end
	if a == "expire" and #words == 2 and (b == "offer" or b == "path") then
		return {what = "expire", kind = b}
	end
	if a == "ledger" and #words == 2 and (b == "on" or b == "off") then
		return {what = "ledger", kind = b}
	end
	return nil, H.PATHS_USAGE
end

-- O1134 (v91) `paths ledger on | off`: which script moved the bot's gold while the check hunted. The name of a move is the first file of the
-- call stack (nearest first) that is neither this helper nor the shared payment code
H.LEDGER_SKIP = {["zz_tester_helper"] = true, ["tester_helper"] = true, ["chaos_pay"] = true, ["chaos_constants"] = true}

function H.goldSource(stack)
	for _, src in ipairs(stack or {}) do
		local file = tostring(src):match("([%w_%-]+)%.lua$")
		if file and not H.LEDGER_SKIP[file] then
			return file
		end
	end
	return "engine"
end

-- one move of gold: {gain, loss, n, max (the largest gain)} per source
function H.ledgerAdd(led, source, delta)
	delta = tonumber(delta) or 0
	if delta == 0 then
		return
	end
	local r = led[source]
	if not r then
		r = {gain = 0, loss = 0, n = 0, max = 0}
		led[source] = r
	end
	r.n = r.n + 1
	if delta > 0 then
		r.gain, r.max = r.gain + delta, math.max(r.max, delta)
	else
		r.loss = r.loss - delta
	end
end

-- the ledger as rows, the largest move first: {{s, gain, loss, n, max}, ...}
function H.ledgerRows(led)
	local rows = {}
	for s, r in pairs(led or {}) do
		rows[#rows + 1] = {s = s, gain = r.gain, loss = r.loss, n = r.n, max = r.max}
	end
	table.sort(rows, function(a, b)
		local x, y = a.gain + a.loss, b.gain + b.loss
		if x ~= y then
			return x > y
		end
		return a.s < b.s
	end)
	return rows
end

-- the closed-only words: they change the bot's own path, offer or gold, or move the bot (O977 `camp`: the retreat to the path's arrival)
function H.pathsTestOnly(what)
	return what == "expire" or what == "hold" or what == "release" or what == "camp" or what == "ledger"
end

-- O985 (helper v68): `!tester campaign [state | seal | open | go X Y Z | act N]`, the campaign world for the whole-world walk (tester_worldwalk.py):
-- state = the running map, whether the campaign data is live, the bot's act bits and its "finished" mark; seal / open = the bot's "finished"
-- mark off / on (campaign_config.lua storage +4) and its act bits (+0) none / all (O1201: the later post-campaign acts ask for them), so the
-- walk sees a gate refuse and then let through; go = the TEST ONLY step to a free tile beside a place of the world (the start of a bot's
-- region); act N (v79, N = 0..6: Prologue..Act VI) = marks every act before N done (acts/bosses bits, prior waypoints unlocked, finished/step/kills
-- cleared) so a story bot starts at act N. seal, open, go and act only in the closed test mode
H.COMMANDS.campaign = true
H.CAMPAIGN_USAGE = "usage: campaign [state | seal | open | reach | go X Y Z | act N | guard on|off | clear]"
H.CAMPAIGN_OFF = "no campaign on this map"
H.CAMPAIGN_ACT_MAX = 6

function H.parseCampaign(arg)
	local words = {}
	for w in tostring(arg or ""):lower():gmatch("%S+") do
		words[#words + 1] = w
	end
	local a = words[1] or "state"
	if #words <= 1 and (a == "state" or a == "seal" or a == "open" or a == "reach" or a == "clear") then
		return {what = a}
	end
	if a == "go" and #words == 4 then
		local x, y, z = tonumber(words[2]), tonumber(words[3]), tonumber(words[4])
		if x and y and z and x == math.floor(x) and y == math.floor(y) and z == math.floor(z) and x >= 0 and y >= 0 and z >= 0 and z <= 15
			and x <= 65535 and y <= 65535 then
			return {what = "go", x = x, y = y, z = z}
		end
	end
	if a == "guard" and #words == 2 and (words[2] == "on" or words[2] == "off") then
		return {what = "guard", on = words[2] == "on"}
	end
	if a == "act" and #words == 2 and words[2]:match("^%d+$") then
		local n = tonumber(words[2])
		if n and n == math.floor(n) and n >= 0 and n <= H.CAMPAIGN_ACT_MAX then
			return {what = "act", act = math.floor(n)}
		end
	end
	return nil, H.CAMPAIGN_USAGE
end

function H.campaignTestOnly(what)
	return what ~= "state"
end

-- bitmask of every story act before N (0 = Prologue .. 6 = Act VI): bits 0 .. N-1 -> 2^N - 1 (plain arithmetic: Lua 5.1/LuaJIT and 5.3)
function H.campaignActMask(n)
	if type(n) ~= "number" or n ~= math.floor(n) or n < 0 or n > H.CAMPAIGN_ACT_MAX then
		return nil
	end
	return math.floor(2 ^ n) - 1
end

-- O1134 (helper v90): the act bits of a character of this level that played on: every act whose zones all end at or under it is
-- done, so the next chapter of the post-campaign is open. level 1000: the story and the chapters up to 1000
function H.campaignReach(level, idx)
	local mask = 0
	for _, act in ipairs(type(idx) == "table" and idx.acts or {}) do
		local top = 0
		for _, zone in ipairs(act.zones or {}) do
			top = math.max(top, tonumber(zone.level and zone.level[2]) or 0)
		end
		if top == 0 or top > level then
			break
		end
		mask = mask + 2 ^ ((tonumber(act.index) or 1) - 1)
	end
	return math.floor(mask)
end

-- O1201 (helper v96): every act bit of the world. `finished` alone opens the first post-campaign act only (campaign_core.lua K.actOpen:
-- each later one asks for the boss of the act before it), so `campaign open` writes this mask too
function H.campaignAllActs(idx)
	local mask = 0
	for _, act in ipairs(type(idx) == "table" and idx.acts or {}) do
		mask = mask + 2 ^ ((tonumber(act.index) or 1) - 1)
	end
	return math.floor(mask)
end

-- storages written by `!tester campaign act N` (TEST ONLY, closed test mode):
--   acts (+0), bosses (+5) = bits of every story act before N (0 .. N-1); finished (+4), step (+6), kills (+7) = 0;
--   waypoints (+1..+3) = zones of every story act before N unlocked when idx is present, every zone from act N onward cleared
function H.campaignActPlan(n, idx, cfg)
	local mask = H.campaignActMask(n)
	local st = type(cfg) == "table" and cfg.storage or nil
	if not (mask and st) then
		return nil, H.CAMPAIGN_USAGE
	end
	local wpKeys = tonumber(st.waypointKeys) or 3
	local per = tonumber(st.bitsPerKey) or 30
	local wp = {}
	for i = 0, wpKeys - 1 do
		wp[st.waypoints + i] = 0
	end
	if type(idx) == "table" and type(idx.acts) == "table" then
		local storyActs = {}
		for _, act in ipairs(idx.acts) do
			if not act.post then
				storyActs[#storyActs + 1] = act
			end
		end
		if #storyActs > 0 then
			if n >= #storyActs then
				return nil, "no such act"
			end
			mask = 0
			for i = 1, n do
				local act = storyActs[i]
				local bit = (tonumber(act.index) or i) - 1
				mask = math.floor(mask + 2 ^ bit)
				for _, zone in ipairs(act.zones or {}) do
					local zi = (tonumber(zone.index) or 0) - 1
					if zi >= 0 then
						local off = st.waypoints + math.floor(zi / per)
						local zbit = zi % per
						if wp[off] ~= nil and math.floor(wp[off] / (2 ^ zbit)) % 2 == 0 then
							wp[off] = math.floor(wp[off] + 2 ^ zbit)
						end
					end
				end
			end
		end
	end
	return {act = n, acts = mask, bosses = mask, finished = 0, step = 0, kills = 0, waypoints = wp}
end

-- O971 (helper v63): the monster of the path a person goes to. here = the bot's tile; list = {{pos}} the monsters (no summons) in the path's
-- area on every floor; sight = {x, y} the window round the bot. The nearest on the bot's floor in sight, else the nearest on its floor in
-- the whole area (v62 looked in the 8 x 6 window only: the arrival of a planned hunt is its protection zone camp with no spawn in that
-- window, so the bot stood 240 s in the camp and the check said "the hunt's spawn was empty"; live tester run 2026-12-11). -> monster
-- ({pos, far = true when out of sight} or nil), counts {area = all floors, floor = the bot's floor, sight}
function H.pathsNearest(here, list, sight)
	local sx, sy = (sight or {})[1] or 8, (sight or {})[2] or 6
	local counts = {area = 0, floor = 0, sight = 0}
	if type(here) ~= "table" then
		return nil, counts
	end
	local best, bestD, seen
	for _, m in ipairs(list or {}) do
		local p = type(m) == "table" and m.pos
		if type(p) == "table" and p.x and p.y and p.z then
			counts.area = counts.area + 1
			if p.z == here.z then
				counts.floor = counts.floor + 1
				local dx, dy = math.abs(p.x - here.x), math.abs(p.y - here.y)
				local inSight = dx <= sx and dy <= sy
				if inSight then
					counts.sight = counts.sight + 1
				end
				local d = math.max(dx, dy)
				-- in sight beats out of sight; then the nearer
				if not best or (inSight and not seen) or (inSight == seen and d < bestD) then
					best, bestD, seen = p, d, inSight
				end
			end
		end
	end
	if not best then
		return nil, counts
	end
	return {pos = {x = best.x, y = best.y, z = best.z}, far = not seen or nil}, counts
end

-- O973 (helper v64): the monsters of the path on the bot's floor in the order a person tries them when the way to the nearest one is not
-- found (in sight first, then the nearer), at most `max` (H.PATHS_TRIES). The engine's path search gives up on a far goal and on one behind a
-- wall: live tester run 2026-12-11 (third run), the guide named the nearest monster of the area, `paths path` found no way to it and the bot
-- stepped blind into the walls for 36 s ("There is not enough room." each step) until the check called it stuck, 0 kills. -> {{x, y, z}}
H.PATHS_TRIES = 6
function H.pathsCandidates(here, list, sight, max)
	local sx, sy = (sight or {})[1] or 8, (sight or {})[2] or 6
	local rows = {}
	if type(here) ~= "table" then
		return rows
	end
	for _, m in ipairs(list or {}) do
		local p = type(m) == "table" and m.pos
		if type(p) == "table" and p.x and p.y and p.z == here.z then
			local dx, dy = math.abs(p.x - here.x), math.abs(p.y - here.y)
			rows[#rows + 1] = {p = {x = p.x, y = p.y, z = p.z}, sight = (dx <= sx and dy <= sy) and 0 or 1, d = math.max(dx, dy),
				k = p.x * 100000 + p.y}
		end
	end
	table.sort(rows, function(a, b)
		if a.sight ~= b.sight then
			return a.sight < b.sight
		end
		if a.d ~= b.d then
			return a.d < b.d
		end
		return a.k < b.k
	end)
	local out = {}
	for i = 1, math.min(#rows, max or H.PATHS_TRIES) do
		out[i] = rows[i].p
	end
	return out
end

-- O975 (helper v65): the way a person who knows the map walks. The engine's Creature:getPathTo (Map::getPathMatching of the base engine) has
-- no heuristic and, with maxSearchDist 0 as the helper calls it, stops after 100 closed nodes (512 nodes at most with a distance): a goal
-- more than about 6 steps of walking away is "no path" whatever the map. Live tester run 2026-12-11 (fourth): Slagmourn Foundry's arrival is
-- its protection zone camp, closed by rock on the west; every one of its 233 spawn monsters is reached on foot, the nearest 36 steps away,
-- and `paths path` answered "no path (7 tried)" twice, the bot blocked at (14373, 14783) for 30 s. So the helper finds the route itself:
-- a breadth-first search over the tiles (8 neighbours, the walkable test the caller gives) from `from` to the first tile within `reach`
-- ({min, max} Chebyshev) of any of `goals` on its floor, inside `box` and at most `max` tiles; the engine then walks a short leg of it
-- (H.routeLegs). `box`: a function (x, y) -> true for a tile inside (O977: the path's own area test, wandering_paths_core.lua P.areaTest,
-- the one the server ends a path by), or {x1, y1, x2, y2}, or nil (no box). -> route {{x, y, z}, ...} (the first step first, {} when `from` is already in reach), the
-- goal it reaches; nil + why ("no goal on this floor", "no route", "route budget")
H.ROUTE = {max = 15000, legs = {8, 6, 4, 2, 1}}

-- a tile inside the route's box (a function, a table or nil: see H.routeFind)
function H.routeInside(box, x, y)
	if type(box) == "function" then
		return box(x, y) and true or false
	elseif type(box) == "table" then
		return x >= box.x1 and x <= box.x2 and y >= box.y1 and y <= box.y2
	end
	return true
end
local ROUTE_STEPS = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}, {1, -1}, {1, 1}, {-1, 1}, {-1, -1}}

function H.routeFind(from, goals, reach, walkable, box, max)
	if type(from) ~= "table" or not (from.x and from.y and from.z) or type(walkable) ~= "function" then
		return nil, "no tile"
	end
	local lo, hi = 0, 1
	if type(reach) == "table" then
		lo, hi = tonumber(reach[1]) or 0, tonumber(reach[2]) or 1
	end
	local W = 65536
	local hit, any = {}, false
	for _, g in ipairs(goals or {}) do
		if type(g) == "table" and g.x and g.y and g.z == from.z then
			any = true
			for dx = -hi, hi do
				for dy = -hi, hi do
					if math.max(math.abs(dx), math.abs(dy)) >= lo then
						local k = (g.x + dx) * W + (g.y + dy)
						hit[k] = hit[k] or g
					end
				end
			end
		end
	end
	if not any then
		return nil, "no goal on this floor"
	end
	local k0 = from.x * W + from.y
	if hit[k0] then
		return {}, {x = hit[k0].x, y = hit[k0].y, z = hit[k0].z}
	end
	max = tonumber(max) or H.ROUTE.max
	local prev, blocked = {[k0] = -1}, {}
	local qx, qy, head, n = {from.x}, {from.y}, 1, 1
	while head <= #qx do
		local x, y = qx[head], qy[head]
		head = head + 1
		for _, d in ipairs(ROUTE_STEPS) do
			local nx, ny = x + d[1], y + d[2]
			local k = nx * W + ny
			if prev[k] == nil and not blocked[k]
				and H.routeInside(box, nx, ny) then
				if walkable(nx, ny) then
					prev[k] = x * W + y
					qx[#qx + 1], qy[#qy + 1] = nx, ny
					n = n + 1
					if hit[k] then
						local route, c = {}, k
						while c ~= k0 do
							table.insert(route, 1, {x = math.floor(c / W), y = c % W, z = from.z})
							c = prev[c]
						end
						return route, {x = hit[k].x, y = hit[k].y, z = hit[k].z}
					end
					if n >= max then
						return nil, "route budget"
					end
				else
					blocked[k] = true
				end
			end
		end
	end
	return nil, "no route"
end

-- the route's points the engine walks to, farthest first (H.ROUTE.legs, never past the route's end): each one is within the engine's own
-- search budget. -> {index, ...}
function H.routeLegs(n)
	local out, seen = {}, {}
	for _, l in ipairs(H.ROUTE.legs) do
		local i = math.min(l, tonumber(n) or 0)
		if i >= 1 and not seen[i] then
			seen[i] = true
			out[#out + 1] = i
		end
	end
	return out
end

-- What a person does next on a path: a = {inside (a path runs and the bot is in its area), pos, monster = {pos} (the nearest monster of the
-- area), reach, entry = {pos} (v61: the path's arrival tile, given while a path runs and the bot is out of its area)}.
-- -> {mode = "wait" | "walk" | "fight", goal, reach, why, area}. Out of the area with a path running the bot walks back to the arrival
-- (the server ends the path for a member out of it for leaveSeconds: live tester run 2026-12-11)
function H.pathsGuide(a)
	a = type(a) == "table" and a or {}
	if not a.inside then
		if type(a.entry) == "table" and type(a.pos) == "table" and a.entry.x and a.pos.x then
			return {mode = "walk", goal = xyz(a.entry), reach = {0, 1}, area = "entry", why = "back into the path's area"}
		end
		return {mode = "wait", why = "not on a path"}
	end
	local m = a.monster
	if not (type(m) == "table" and type(m.pos) == "table" and type(a.pos) == "table") then
		local n = type(a.counts) == "table" and a.counts.area or nil
		return {mode = "wait", area = "spawn", why = n and n > 0 and string.format("no monster of the path on this floor (%d on other floors of its area)", n)
			or "no monster of the path in its area"}
	end
	local reach = tonumber(a.reach) or H.PATHS_REACH
	if m.pos.z == a.pos.z and math.max(math.abs(a.pos.x - m.pos.x), math.abs(a.pos.y - m.pos.y)) <= reach then
		return {mode = "fight", goal = xyz(m.pos), area = "pack", why = "in reach of a monster"}
	end
	return {mode = "walk", goal = xyz(m.pos), reach = {1, reach - 1}, area = "pack",
		why = m.far and "out of the camp to the nearest monster of the path's area" or "to the nearest monster of the path"}
end

-- ---------------------------------------------------------------- O986 `!tester optin` (helper v68, PvP by choice)
-- state | probe NAME | ask on|off | fight [SECONDS] | skull | clear | reset: what tester_checks.py closed_pvp_optin reads of the switch outside a
-- PvP place. The flips that wait 10 s are the bot's own (opcode 105 `set`, as the PvP button); `state` is the flag, the waiting change, the
-- cooldown, the place and the fight / skull facts; `probe NAME` asks the guard's rule (pvp_optin.lua X.guard, the onTargetCombat callback's
-- own function) both ways between the bot and another tester, never a hit; `ask on|off` is X.ask (the button's server path) with its key.
-- TEST ONLY, closed test mode only, logged: `fight` (the in-fight condition for 1-10 s), `skull` (a white skull, only on a bot without one),
-- `clear` (the condition and the helper's own skull off), `reset` (the flag off, no cooldown, no waiting change). While pvp_optin_config.lua
-- enabled = false every answer is {err = "pvp optin off"}.
H.COMMANDS.optin = true
H.OPTIN_USAGE = "usage: optin [state | probe NAME | ask on|off | fight [SECONDS] | skull | clear | reset]"
H.OPTIN_OFF = "pvp optin off"
H.OPTIN_FIGHT = {default = 4, max = 10}

function H.parseOptin(arg)
	local s = tostring(arg or "")
	local low = s:lower()
	if low:match("^%s*$") or low:match("^%s*state%s*$") then
		return {what = "state"}
	end
	for _, w in ipairs({"skull", "clear", "reset"}) do
		if low:match("^%s*" .. w .. "%s*$") then
			return {what = w}
		end
	end
	local want = low:match("^%s*ask%s+(%a+)%s*$")
	if want == "on" or want == "off" then
		return {what = "ask", want = want == "on"}
	end
	if low:match("^%s*fight%s*$") then
		return {what = "fight", secs = H.OPTIN_FIGHT.default}
	end
	local secs = tonumber(low:match("^%s*fight%s+(%d+)%s*$"))
	if secs and secs >= 1 and secs <= H.OPTIN_FIGHT.max then
		return {what = "fight", secs = secs}
	end
	local name = s:match("^%s*[Pp][Rr][Oo][Bb][Ee]%s+(.-)%s*$")
	if name and name ~= "" and #name <= 30 and name:match("^[%a][%a ']*$") then
		return {what = "probe", name = name}
	end
	return nil, H.OPTIN_USAGE
end

-- O1053: "!tester foes": what a player sees of the fight on his screen and knows of its monsters from the bestiary. Element names
-- of the engine's combat types (TFS 1.4 bit values) and the conditions a cure spell or potion takes off
H.ELEMENTS = {[1] = "physical", [2] = "energy", [4] = "earth", [8] = "fire", [32] = "lifedrain", [64] = "manadrain", [256] = "drown",
	[512] = "ice", [1024] = "holy", [2048] = "death"}
-- O1266: the character level the health potion `id` asks for (stock or Everfull), 0 for the plain one and an unknown one
H.HEALTH_POTION_LEVEL = {[7618] = 0, [7588] = 50, [7591] = 80, [8473] = 130, [26031] = 200}
function H.potionLevel(id, ever)
	for _, e in ipairs(ever or {}) do
		if e.id == id then
			return e.level or 0
		end
	end
	return H.HEALTH_POTION_LEVEL[id] or 0
end

H.FOE_CONDITIONS = {"poison", "fire", "energy", "bleeding", "paralyze", "drown", "freezing", "dazzled", "cursed"}
H.FOE_RANGE = 7

-- {element name = percent} of an engine element list ({[combat type] = percent}); unknown types and zeros left out
function H.foeResists(list)
	local out = {}
	for t, v in pairs(type(list) == "table" and list or {}) do
		local name = H.ELEMENTS[tonumber(t) or -1]
		local n = tonumber(v)
		if name and n and n ~= 0 then
			out[name] = n
		end
	end
	return out
end

-- one foe row: name, id, health percent, distance, position, resistances, whether it targets the asker
function H.foeRow(f, here, me)
	local d = math.max(math.abs(f.x - here.x), math.abs(f.y - here.y))
	return {name = f.name, id = f.id, hp = f.max > 0 and math.floor(100 * f.hp / f.max + 0.5) or 0, dist = d,
		x = f.x, y = f.y, z = f.z, res = H.foeResists(f.elements), onMe = f.target == me or nil, lvl = f.level, unseen = f.unseen or nil}
end

-- O1266: what a bot holds, from countOf(id) over the potion ids: {hp, mp, gold}
function H.stockRow(countOf, health, mana, gold)
	local function sum(ids)
		local n = 0
		for _, id in ipairs(ids) do
			n = n + (countOf(id) or 0)
		end
		return n
	end
	return {hp = sum(health), mp = sum(mana), gold = gold}
end

return H
