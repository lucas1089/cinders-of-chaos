-- Currency merge (O871; docs/ENDGAME_ATLAS.md section 3, server/README.md "Endgame atlas and currencies (O871)"): which old
-- currency became which new one, at what rate, and the one-time move of the old balances. Loaded with
--     ChaosCurrencyMergeConfig = dofile("data/scripts/chaos/currency_merge_config.lua")
-- Rules: currency_merge_core.lua; the startup migration: currency_merge.lua; tests: server/tests/currency_merge_test.lua.
-- Plain data, no engine calls. Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- Owner 2026-12-05: fewer currencies. The target is three: gold, Conquest Tokens (the one currency earned by play) and the
-- Pact Marks (paid, cosmetics only). A merge row with enabled = true is live: the system that paid the old currency pays
-- Conquest Tokens instead (rate x the old amount), its vendor charges Conquest Tokens (rate x the old price, rounded up) and
-- the startup migration moves every old balance once. A row with enabled = false is the plan only (docs/ENDGAME_ATLAS.md):
-- nothing reads it yet. Phase 1 moved the Sepulchre Marks, phase 2 the Trial Tokens and the Candlemarks, phase 4 the Honor and
-- the banked Marches embers (owner 2026-12-09 "faça o recomendado nessas decisões").
return {
	enabled = true,
	-- one row per character and merge: the old balance, the tokens it became and the step it reached (0 noted, 1 credited,
	-- 2 old balance cleared). The primary key (player_id, kind) stops a second migration of the same kind.
	table = "chaos_currency_migration",

	merges = {
		-- the raid vendor's Sepulchre Marks (raid_config.lua loot marks and vendor prices, chaos_raid_players.marks). A raid
		-- boss paid 20 marks and 15 Conquest Tokens (conquest_config.lua boss_sepulchre): the effort behind one of each is the
		-- same, so 1:1 and the vendor keeps its numbers. The raid pays them through the Conquest source raid_marks.
		{key = "sepulchre_marks", name = "Sepulchre Marks", into = "conquest", rate = 1, enabled = true, phase = 1,
			conquestSource = "raid_marks", logSource = "migrate_raid",
			from = {table = "chaos_raid_players", id = "player_id", column = "marks"}},

		-- phase 2: the Trial Tokens (trials_config.lua switch, the player storage trials_config.lua storage.tokens), 1 = 10 Conquest
		-- Tokens: a repeat clear pays 6 Conquest Tokens (boss_trial) and gave one Trial Token, so 10 is about one and a half
		-- repeats. A repeat clear pays through the Conquest source trial_tokens; a node switch costs the merge's price (10).
		{key = "trial_tokens", name = "Trial Tokens", into = "conquest", rate = 10, enabled = true, phase = 2,
			conquestSource = "trial_tokens", logSource = "migrate_trial",
			from = {storage = 7101760}},
		-- phase 2 (owner 2026-12-09 "Aprovo Candlemarks"): the Candlemarks (candlemarks_config.lua, an account balance), 1 = 2 tokens
		-- (half an hour online, idle or not, stays far below half an hour of play). An account balance has no character: the
		-- migration gives it to the account's highest level character that is not being deleted (the account form of `from`,
		-- currency_merge_core.lua). The earning pays the Conquest source candlemarks (2 every 30 minutes, to the earning character)
		-- and Osric's shop charges 2 x its old prices in tokens (candlemarks.lua).
		{key = "candlemarks", name = "Candlemarks", into = "conquest", rate = 2, enabled = true, phase = 2,
			conquestSource = "candlemarks", logSource = "migrate_candle",
			from = {table = "chaos_candlemarks", account = "account_id", column = "balance"}},

		-- phase 4 (owner 2026-12-09, the recommendation of docs/ENDGAME_ATLAS.md 3.2): the battleground's Honor (battleground_config.lua
		-- honor, chaos_pvp_players.honor), 20 Honor = 1 token. The PvP vendor's 3000 Honor cosmetics cost 150 tokens, the same as the
		-- other cosmetics bought with tokens; a match pays honor / 20 tokens through the Conquest source honor (battleground.lua), the
		-- season end's honor its tokens to the character (no daily cap, once a season). round "up": a balance under 20 Honor is one
		-- token, never nothing
		{key = "honor", name = "Honor", into = "conquest", rate = 0.05, round = "up", enabled = true, phase = 4,
			conquestSource = "honor", logSource = "migrate_honor",
			from = {table = "chaos_pvp_players", id = "player_id", column = "honor"}},
		-- phase 4: the Scorched Marches' embers stay the run currency (carried, dropped as a pile on a defeat: the zone's risk), but
		-- what is banked at a safe exit becomes tokens at 20 embers = 1 (the rate of the Honor, so the Marches' 3000 ember cosmetics
		-- cost 150 tokens too) through the Conquest source marches (pvpzone.lua); the vendor charges tokens. What the daily cap does
		-- not take waits in the banked column for the next exit. The banked balances of before move once here
		{key = "marches_embers", name = "Marches embers", into = "conquest", rate = 0.05, round = "up", enabled = true, phase = 4,
			conquestSource = "marches", logSource = "migrate_marches",
			from = {table = "chaos_pvpzone_players", id = "player_id", column = "banked"}}
	}
}
