-- Cinders Anniversary (O925; pt-BR "Aniversário de Cinders"): one week a year from the return of the launch day. The
-- engine side is aniversario.lua, the pure part aniversario_core.lua; tests/aniversario_test.lua; client game_aniversario;
-- server/README.md "Cinders Anniversary (O925)", docs/ANIVERSARIO.md. Every number of the event is here.
-- Returned as a table. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- The date: launch_config.lua `launch` (ChaosLaunch). The window opens at 00:00 Brasilia time (the game clock, ChaosTimezone) of the
-- day and month of the launch, every year after the launch year, and lasts `days` days. The year number (1st, 2nd, ...) is
-- that year minus the launch year. While `launch` is "open" there is no date: the event never runs by itself (only /aniversario
-- on, which then counts as year 1).
local C = {}

C.enabled = true -- false: nothing runs, whatever the date or the forced state
C.opcode = 148 -- ChaosOpcodes.aniversario (the NPC script runs in its own Lua state and reads it here)

C.days = 7 -- the window: the anniversary day and the six days after it
-- the clock: nil = the game clock (timezone_config.lua through ChaosTimezone, Brasilia, O439); a number of hours east of UTC
-- pins another zone (tests only)
C.utcOffsetHours = nil

-- The owner's override of the yearly day: {month = 6, day = 14} holds the event on that day and month instead of the launch's
-- (the year number still counts from the launch year). nil: the launch day. A 29 February launch runs on 28 February in a
-- year without it.
C.dateOverride = nil

C.staffGroup = 4 -- /aniversario status
C.switchGroup = 5 -- /aniversario on | off | auto (the economy group, like /harvest)

-- player storages 7103290 - 7103299 (server/README.md "Storage keys"): +0 the Brasilia day (yyyymmdd) of the character's
-- last gift, +1 candle tokens held, +2 the anniversary year the tokens were earned in, +3 the year of the anniversary
-- boss's title, +4 os.time that title ends; +7..+9 free. GLOBAL storages in the same block: +5 the forced state (0 the date
-- decides, 1 open, 2 shut), +6 the Brasilia day the anniversary boss was called
C.storage = {giftDay = 7103290, tokens = 7103291, tokenYear = 7103292, titleYear = 7103293, titleUntil = 7103294}
C.globalStorage = {force = 7103295, bossDay = 7103296}
C.keptAs = {force = "chaos_event_aniversario", bossDay = "chaos_event_aniversario_boss"} -- their server_config rows (Chaos.keepValue)

-- the server-wide buff while the window is open (season characters too: a birthday is for everybody). xp: EventCallback
-- onGainExperience at xpIndex, before the experience cap (xpcap_config.lua index 85); loot: loot_config.lua rateMult asks
-- ChaosAniversario.lootMult (under its maxRate)
C.buff = {xp = 1.25, loot = 1.15}
C.xpIndex = 56 -- right after the Weekend Ritual (55); both multiply, the cap still holds

-- the daily gift at the Celebrant beside Cinderhold's temple: once a Brasilia day a character, at most accountPerDay
-- characters of one account (table chaos_aniversario_gifts). orbs: {item, count, chance in percent}. On the anniversary
-- day itself (the window's first day) the `big` gift instead.
C.table = "chaos_aniversario_gifts"
C.accountPerDay = 2
C.gift = {
	minLevel = 8,
	tokens = 10,
	orbs = {
		{item = 29851, count = 2, chance = 100}, -- Orb of Awakening
		{item = 29856, count = 1, chance = 25} -- Orb of Upheaval
	},
	big = {
		tokens = 30,
		orbs = {
			{item = 29851, count = 5, chance = 100}, -- Orb of Awakening
			{item = 29856, count = 1, chance = 100}, -- Orb of Upheaval
			{item = 32251, count = 1, chance = 50} -- Orb of Tempering
		}
	}
}

-- the Celebrant: an NPC placed beside the temple of `town` while the window is open (the first free tile of `offsets`), gone
-- when it shuts. The gift and the shop need the character within `reach` tiles of it (the window is game_aniversario).
C.npc = {name = "Celebrant Ilwen", town = 2, reach = 4,
	offsets = {{3, 1}, {-3, 1}, {3, -1}, {-3, -1}, {2, 2}, {-2, 2}, {4, 0}, {-4, 0}}}

-- the year's commemorative cosmetic (cosmetics_config.lua, source "event"): bought with candle tokens at the Celebrant,
-- account-wide, on sale only in the window of its own year. A year past the list sells nothing (add a row: an existing
-- look of the pair, no new art).
C.cosmetics = {
	[1] = "anniv_candle_1",
	[2] = "anniv_candle_2",
	[3] = "anniv_candle_3",
	[4] = "anniv_candle_4",
	[5] = "anniv_candle_5"
}
C.cosmeticPrice = 80 -- 6 plain gifts and the big one make 90 tokens: one character buys it in the week

-- the other candle token offers (no gold: the tokens are not a gold faucet). items = {{id, count}, ...}
C.shop = {
	{key = "awakening", price = 10, items = {{29851, 3}}, name = "3 Orbs of Awakening"},
	{key = "upheaval", price = 20, items = {{29856, 1}}, name = "Orb of Upheaval"},
	{key = "whetstones", price = 15, items = {{32256, 2}}, name = "2 Whetstones"}
}

-- tokens left when the window shuts turn into gold in the bank at the next login (or at once for a character online):
-- tokenGoldMinutes minutes of the hunt gold curve (hunt_gold_config.lua `hunting`) of the character's level per token,
-- whole coins. tools/gold_faucets_model.lua holds it under the faucet limit.
C.tokenGoldMinutes = 0.1

-- the anniversary boss: on the anniversary day at hour:minute (Brasilia), the world boss arena (worldboss.lua) with a
-- stronger boss (healthMult x its health), richer rewards (rewardMult x the item counts: orbs and the like; goldMult x the
-- bank gold, 1: the plain world boss already pays 1.45 x the hunt curve at its entry level, tools/gold_faucets_model.lua
-- holds the sum under 1.5), candle tokens
-- for every rewarded player and the commemorative title (`title`, held while titleDays after the fight). A start that fails
-- (a world boss is already running) is tried every tick until graceMinutes after the hour.
C.boss = {hour = 20, minute = 0, graceMinutes = 30, warnMinutes = {30, 10}, healthMult = 1.5, rewardMult = 1.5, goldMult = 1,
	tokens = 15, title = "Anniversary Slayer", titleDays = 30}

-- the Memória board: the first character made on the server, the highest level and the guild of the year (the highest sum
-- of its members' levels); testers (storage, "Tester Xxx" names, tester guilds) and staff never show. Read again every
-- refreshSeconds while the window is open.
C.memoria = {refreshSeconds = 600} -- the client names the three rows (game_aniversario: First Ember, Flame of the Year, Guild of the Year)

C.tickSeconds = 60

-- the client calendar (ChaosEvents.dynamic) while open
C.calendar = {name = "Cinders Anniversary",
	description = "A week of experience +25%, loot +15%, a daily gift at the Celebrant and the anniversary boss."}

-- every message, in English; pt-BR in i18n_strings.lua (tests/i18n_test.lua checks)
C.messages = {
	opened = "Cinders turns %d! The Anniversary week has begun: +25%% experience, +15%% loot and a daily gift at the Celebrant beside Cinderhold's temple.",
	closed = "The Cinders Anniversary is over. Thank you for another year!",
	shut = "The Cinders Anniversary is not open now.",
	testers = "The Cinders Anniversary is the players' event: the testers stay out of it.",
	far = "Talk to the Celebrant beside Cinderhold's temple.",
	lowLevel = "Come back at level %d for a gift.",
	already = "You took today's gift already. A new one waits tomorrow.",
	accountCap = "Your account took its %d gifts today. A new one waits tomorrow.",
	gift = "Your anniversary gift: %d candle tokens.",
	giftBig = "The anniversary day gift: %d candle tokens!",
	giftOrb = "The gift holds %d %s too.",
	tokens = "You need %d candle tokens; you hold %d.",
	owned = "Your account owns %s already.",
	noCosmetic = "There is no candle to buy this year.",
	bought = "You trade %d candle tokens for %s.",
	failed = "That did not work. Your tokens are kept.",
	converted = "The anniversary is over: your %d candle tokens became %d gold in the bank.",
	bossWarn = "The anniversary boss comes in %d minutes!",
	bossStart = "The anniversary boss is here: stronger than ever, and richer.",
	bossTokens = "Anniversary boss: %d candle tokens.",
	bossTitle = "You earned the title %s for %d days.",
	login = "The Cinders Anniversary runs: experience +25%, loot +15%. The Celebrant waits beside Cinderhold's temple."
}

return C
