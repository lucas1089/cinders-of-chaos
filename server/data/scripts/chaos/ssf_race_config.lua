-- Self-Found race ladder (O876; ssf_race.lua, ssf_race_core.lua; tests/ssf_race_test.lua; server/README.md "Self-Found race
-- (O876)"). A character may choose at its first login to race Self-Found on the live realm, outside any season: no trade,
-- no market, no bazaar, no gold transfer, no mail, no Orb Exchange orders, a party only with other racers, and only its own
-- loot (the season Self-Found rules of season_modes_core.lua, applied without a season). Its levels go on a board of its own.
-- OFF by default: the owner turns it on (`enabled = true`) when the race opens.
-- Plain data, no engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
return {
	enabled = false,
	-- the question is asked once, at a login at or below this level, to a character that was never asked; the answer is final
	offerMaxLevel = 8,
	-- player storages 7103220 - 7103229 (server/README.md "Storage keys"): +0 the question was answered (1 yes, 2 no);
	-- +1 is 1 while the character races (a mirror of the table for scripts in another Lua state); +2 .. +9 free
	storage = {base = 7103220},
	modal = 7492, -- the first-login question (the two numbers below it are the Keeper of the Pinnacle's windows)
	table = "chaos_ssf_race", -- server/sql/chaos_ssf_race.sql: player_id, joined_at, left_at, best_level, best_at
	-- the weekly board of leaderboard_config.lua the racers' levels go to (mode "max", no reward), and the race ladder rows
	board = "ssf_race",
	ladderRows = 20,
	-- the group id from which a character is staff: never offered, never isolated
	staffGroup = 4,
	texts = {
		title = "Self-Found race",
		question = "Race Self-Found? You find everything yourself: no trade, no market, no bazaar, no gold transfer, no mail. " ..
			"Party only with other racers, and you loot only your own kills. Your levels go on the Self-Found race board. " ..
			"The choice is final.",
		yes = "Race",
		no = "No",
		joined = "You race Self-Found now. Good luck.",
		declined = "You play the standard game.",
		left = "You left the Self-Found race. You play the standard game now, for good.",
		racing = "You race Self-Found. Best level %d."
	},
	-- the staff command /ssfrace (English only, like the other staff commands)
	staffTexts = {
		left = "%s left the Self-Found race.",
		notRacing = "%s does not race Self-Found.",
		usage = "/ssfrace top | status NAME | leave NAME"
	}
}
