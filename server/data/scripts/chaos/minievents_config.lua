-- Scheduled mini-events (O829): short world events at fixed Brasilia times through the day (minievents.lua engine glue,
-- minievents_core.lua pure logic, tests/minievents_test.lua; overview: server/README.md "Scheduled mini-events (O829)").
-- Every number of the system lives here. Plain data, loaded with dofile as Chaos.miniEventsConfig. Lua 5.1 / LuaJIT and
-- Lua 5.3. Item ids are SERVER ids. Places are existing hunts (professions_config.lua `areas`, by key), the existing PvP
-- place and, for three kinds (O1349), one small room built while the server runs (`arena`): the map file is never touched.
return {
	enabled = true, -- the automatic schedule (the staff command /minievent works either way)

	-- ======================================================================= when
	-- Brasilia time without daylight saving: the game clock of timezone_config.lua (UTC plus its offset, ChaosTimezone),
	-- so the slots do not move if the machine's zone is wrong, like every other schedule (O439). A number in
	-- utcOffsetHours would pin another offset for these slots only (tests); leave it out.
	-- the slots of a day (HH:MM, Brasilia): on the full hour, 08:00 to 00:00; quiet from 01:00 to 08:00.
	-- At least 1 hour from every other event (owner 2026-12-23): the world boss has 03 / 09 / 15 / 21:00, and 18:00 to 22:00
	-- belongs to the invasions, the weekend boss, the guild siege, the Ancestral Egg and the parade. A slot
	-- that still finds an invasion or a world boss running is skipped (announced), the next one runs as usual.
	slots = {"00:00", "08:00", "10:00", "12:00", "13:00", "14:00", "16:00", "17:00", "23:00"},
	-- the kinds in turn: slot i of Brasilia day d (days since 1970-01-01 there) runs rotation[(d x #slots + i - 1) % #rotation + 1].
	-- 9 slots and 8 kinds: the same hour sees every kind within 8 days, and every kind runs every day. While `arena` below is
	-- off its three kinds leave the rotation.
	rotation = {"emberrush", "survival", "champion", "safetiles", "gathering", "firerain", "ffa", "surge"},
	warnMinutes = {10, 1}, -- broadcast and toast this long before a start
	openSeconds = 60, -- from the start: the join window (spots announced; the swarm and the champions come at its end)
	rewardSeconds = 10, -- after the end: the rewards are counted and given, then the event is closed

	-- ======================================================================= who
	minLevel = 20, -- below: the toasts, no HUD, no reward
	-- anti-AFK: a participant must act (hit, kill, gather, a PvP hit) at least every afkSeconds; only the seconds it was
	-- active count, and it needs minActiveShare of the running time (at most minActiveSeconds) to be rewarded
	afkSeconds = 60,
	minActiveShare = 0.25,
	minActiveSeconds = 180,
	hitGapSeconds = 1, -- at most one counted hit a second per participant
	-- joining: the Join button of the event window (game_invasion, opcode 251 "minijoin"), walking into the event's place, or
	-- the first act that counts (a hit on an event goblin or champion, a gather of the race). No chat command: the owner rule
	-- (tests/no_player_talkactions_test.lua) leaves the players only !bless
	hudSeconds = 2, -- the HUD of the participants is refreshed this often
	hudTop = 3,

	-- ======================================================================= rewards
	-- Per character and Brasilia day at most dailyRewards rewarded events (player storage block below): never the best farm.
	-- gold to the bank = hunt_gold_config.lua `hunting` at the floor of the player's reward band x (base + pool x share)
	-- hours x the kind's goldMult, + top[rank] hours for the first three; the gold faucet model holds it under 1.5x the
	-- curve at every level (tools/gold_faucets_model.lua M.minievents). share: the player's score over all rewarded scores.
	dailyRewards = 3,
	goldHours = {base = 0.04, pool = 0.08, top = {0.04, 0.02, 0.01}},
	-- items of every rewarded player by band (the band of the player's level: the highest min not above it) and of the top 3
	rewardBands = {
		{min = 20, items = {{id = 29856, count = 1}}}, -- an Orb of Upheaval
		{min = 150, items = {{id = 29856, count = 2}}},
		{min = 500, items = {{id = 29856, count = 2}, {id = 29857, count = 1}}}, -- and an Orb of Fate
		{min = 1300, items = {{id = 29856, count = 3}, {id = 29857, count = 1}}}
	},
	topItems = {{{id = 29857, count = 1}}, {{id = 29856, count = 1}}, {}},
	passXp = 60, -- season pass source "minievent" (seasonpass_config.lua sources; daily cap there)

	-- ======================================================================= the hunts (Ember Rush, Champion Hunt)
	-- area: a key of professions_config.lua `areas` (centre and radius come from there); level: the level the goblins and
	-- the champion are scaled to; champion: an existing hunt monster of that place, made legendary (ChaosApplyTier).
	-- The Ember Rush takes one band in turn (the next one each time it runs), the Champion Hunt all of them at once.
	huntBands = {
		{area = "wolf_meadows", level = 30, champion = "Bear"},
		{area = "cyclops_crags", level = 80, champion = "Cyclops"},
		{area = "dragon_scar", level = 180, champion = "Dragon Lord"},
		{area = "behemoth_depths", level = 350, champion = "Behemoth"},
		{area = "infernal_rift", level = 700, champion = "Infernal Demon"}
	},

	-- ======================================================================= the kinds
	-- points: what an act is worth in the kind's score. minScore: the least score for a reward. goldMult: x the gold above.
	kinds = {
		emberrush = {name = "Ember Rush", minutes = 12, goldMult = 1.0, minScore = 10,
			text = "A swarm of treasure goblins pours into %s. Hit them, slay them: the hoard is shared by your part.",
			-- the swarm: count goblins (+ perPlayer for each participant, at most max), topped up every waveSeconds;
			-- an event goblin drops no hoard of its own (treasure_goblin.lua): the event pays by share at the end
			goblins = {count = 6, perPlayer = 1, max = 14, waveSeconds = 120, radius = 12},
			points = {hit = 1, kill = 10}},
		champion = {name = "Champion Hunt", minutes = 15, goldMult = 1.0, minScore = 1,
			text = "A marked champion stalks the hunt of every level band. The first party to slay one wins the top reward.",
			-- score: damage dealt to a champion, in thousandths of its maximum health (every tagger shares)
			points = {damage = 1000},
			first = {goldHours = 0.06, items = {{id = 29857, count = 1}}}}, -- the party that slays a champion first
		gathering = {name = "Gathering Race", minutes = 15, goldMult = 0.8, minScore = 3,
			text = "Gathering race: the most %s gathered in 15 minutes wins. Any node, any hunt.",
			-- the profession of the race in turn: the next one each time it runs (professions_config.lua keys)
			professions = {"delving", "wortcunning", "angling", "flaying"},
			points = {gather = 1}},
		ffa = {name = "Arena Free-for-all", minutes = 15, goldMult = 0.8, minScore = 10, minLevel = 150,
			text = "Free-for-all in %s: press Join in the event window, then every kill counts. No loss on death between the joined.",
			-- only inside these PvP places (blessings.lua ChaosBlessings.pvpPlace names); a player never gets PvP outside a
			-- PvP place: the event enables nothing, it counts and softens the fights the place already allows
			places = {"pvp zone"}, placeName = "the Scorched Marches",
			graceSeconds = 6, -- a knocked-out participant takes no hit from another participant this long
			points = {hit = 1, kill = 10}},
		surge = {name = "Profession Surge", minutes = 20, goldMult = 0, minScore = 0, reward = false,
			text = "Profession Surge: every gather gives double profession experience for 20 minutes.",
			profXp = 2.0},

		-- the three arena games (O1349; rules: miniarena_core.lua): only where a player stands decides, so a level 8 and a level
		-- 2000 character play on even terms. points: one a round. fullRounds: the gold grows with the rounds up to here.
		-- arena: pairs are {first round, round rampRounds and later}
		survival = {name = "Soot Swarm", minutes = 6, goldMult = 0.4, minScore = 3, minLevel = 8, fullRounds = 12,
			text = "Press Join for the arena: soot rats hunt you, more of them every round. One touch and you are out. Level and gear do not matter.",
			points = {round = 1},
			arena = {game = "survival", roundSeconds = 10, rampRounds = 12, count = {3, 14}, periodMs = {900, 420},
				stray = 0.2, -- this share of the steps goes anywhere
				bornMs = 1500}}, -- a new rat waits this long
		safetiles = {name = "Safe Ground", minutes = 6, goldMult = 0.35, minScore = 3, minLevel = 8, fullRounds = 18,
			text = "Press Join for the arena: stand on a green tile before the time ends. Fewer tiles every round. Level and gear do not matter.",
			points = {round = 1},
			arena = {game = "safetiles", rampRounds = 16, safe = {14, 1}, warnMs = {6000, 2800}, restMs = 1200}},
		firerain = {name = "Fire Rain", minutes = 6, goldMult = 0.4, minScore = 3, minLevel = 8, fullRounds = 12,
			text = "Press Join for the arena: leave the red tiles before they burn. More fire every round, and one hit is out. Level and gear do not matter.",
			points = {round = 1},
			-- share: of the floor in one burn; aim: the chance that a burn goes for the tile a player stands on
			arena = {game = "firerain", roundSeconds = 10, rampRounds = 12, share = {0.12, 0.35}, everyMs = {1500, 900},
				warnMs = {1700, 1000}, aim = 0.5}}
	},

	-- ======================================================================= the arena of the three games (O1349)
	-- one room made with Game.createTile at the first join after a start, on coordinates no map uses (the row `miniarena` of
	-- tools/ci/check_world_coords.py GRIDS keeps a generated world off it); a tile that is already there refuses the build
	arena = {
		enabled = true, -- false: the three kinds are out of the rotation and the room is never built
		origin = {x = 6400, y = 6400, z = 7}, -- the north-west wall corner
		w = 13, h = 11, -- the floor; from its middle the whole room is on the screen
		groundId = 407, wallId = "darkstone", -- black marble (stock) and the dark wall set
		chaser = "Soot Rat", -- data/npc: an NPC, so it drops, fights and counts nothing
		maxPlayers = 50,
		speed = 350, -- everybody walks at this speed inside: level, boots, mounts and haste change nothing
		stepMs = 360, -- one step at that speed (tests/miniarena_test.lua holds it to chaos_speed.lua)
		readyMs = 2000, -- from the closed door to the first round
		reactMs = 600, -- the time a player needs to see a mark
		tickMs = 200,
		offlineSeconds = 3 -- no connection for this long: out of the game and home
	},

	-- ======================================================================= engine
	-- player storages 7106620 - 7106629 (server/README.md "Storage keys"): +0 the Brasilia day of the counters, +1 events
	-- rewarded that day, +2 the key (day x 100 + slot) of the last event rewarded (never twice); +3..9 free
	storage = {day = 7106620, count = 7106621, last = 7106622},
	statusFile = "data/chaos_minievents.json", -- the next events and the running one for chaos-ctl.sh minievent-status
	staffGroup = 4 -- characters of this group or higher are never ranked
}
