-- Daily reward login streaks (daily.lua, daily_core.lua, client game_daily). Returned as a table, loaded as
-- Chaos.dailyStreak. The 7 daily items, the day 7 bonus and openOnLogin stay in Chaos.daily (chaos_constants.lua); the bank
-- gold and the earned coins of the reward wall (O929) are `wall` below.
-- See server/README.md "Daily reward and login streaks". Lua 5.1 / LuaJIT compatible.
return {
	-- the daily reward and the streak are per account (all characters share one claim a day); DB table, sql/chaos.sql
	table = "chaos_daily_account",

	-- grace: one charge per `graceEvery` claimed days of a streak, `graceMax` stored at most; a charge covers one
	-- missed day, and at most `graceMaxMissed` missed days in a row can be covered
	graceEvery = 7,
	graceMax = 2,
	graceMaxMissed = 1,

	-- milestones: paid together with the daily reward of the day the streak reaches `days` (all or nothing with it),
	-- every time a streak gets there. `title`: shown in the look text of every character of the account while its
	-- best streak ever is at least `days` (the highest one wins). `cosmetic` (O409): a cosmetics_config.lua key of
	-- source "daily" (days = the same), granted once per account the first time its best streak gets there (also to an
	-- account that got there before the cosmetic existed, when the daily window opens); the Wardrobe shows it. Server item ids: 29856 Orb of Upheaval, 29857 Orb of Fate,
	-- 29855 Orb of Grafting, 2160 crystal coin.
	milestones = {
		{days = 7, items = {{itemId = 29856, count = 2}, {itemId = 29857, count = 1}}, cosmetic = "loot_devoted"},
		{days = 14, items = {{itemId = 29856, count = 3}, {itemId = 29857, count = 2}}},
		{days = 30, items = {{itemId = 29856, count = 5}, {itemId = 29857, count = 3}, {itemId = 29855, count = 1}},
			title = "the Devoted"},
		{days = 60, items = {{itemId = 29856, count = 8}, {itemId = 29857, count = 5}, {itemId = 29855, count = 2}},
			cosmetic = "lvl_vigil"},
		{days = 100, items = {{itemId = 29856, count = 12}, {itemId = 29857, count = 8}, {itemId = 29855, count = 3},
			{itemId = 2160, count = 10}}, title = "the Relentless"},
		{days = 180, items = {{itemId = 29856, count = 20}, {itemId = 29857, count = 12}, {itemId = 29855, count = 5},
			{itemId = 2160, count = 25}}, title = "the Undying"}
	},

	-- the reward wall (O929): seven days that grow, day 7 the best. The wall day is its own count: it moves one day a
	-- claim, starts again after day 7 and falls back to day 1 on ANY missed Brasilia day (Chaos.dayKey), a grace charge
	-- too (grace keeps only the long streak, its milestones and titles). Each day pays its item of Chaos.daily.rewards,
	-- bank gold of `goldHours` hours of the one gold curve (hunt_gold_config.lua `hunting`, at the claiming character's
	-- level, whole coins) and `coins` Chaos Coins in the "earned" bucket (shop.lua addCoins, O919). Day 7 adds
	-- Chaos.daily.weekBonus. tools/gold_faucets_model.lua holds the best day against the curve (`daily` in
	-- gold_faucets_balance_config.lua), tools/store_model.lua the coins of a month (store_balance_config.lua `dailyWall`).
	wall = {
		goldHours = {0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.07},
		coins = {0, 0, 0, 0, 0, 0, 10}
	},

	-- login windows (ChaosLoginWindows in daily.lua): the order of the windows that open by themselves at login
	-- (low first) and how long to wait for the client to report one closed before the next is sent anyway
	loginOrder = {daily = 20},
	loginWindowMaxWaitMs = 90000
}
