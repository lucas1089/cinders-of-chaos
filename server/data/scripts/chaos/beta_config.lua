-- The beta switch (beta.lua, beta_core.lua). Returned as a table, loaded as Chaos.beta (and by tests/beta_test.lua).
-- See server/README.md "Beta starter coins", docs/BETA.md section 4 and docs/LAUNCH.md "Before the launch".
-- Data only. Lua 5.1 / LuaJIT and Lua 5.3 compatible.
--
-- TURN OFF AT LAUNCH: set enabled = false on the launch server (docs/LAUNCH.md). The beta coins and every purchase
-- made with them are wiped with the beta (docs/BETA.md section 9 truncates chaos_shop_coins and chaos_beta_grants).
return {
	enabled = true, -- the open beta is on; false at launch
	-- B9 (docs/BETA.md section 4): false keeps Pix and PayPal off in the game (no Donate tab) while the beta is on;
	-- the website hides Donate when no method has a provider in /etc/chaos/payments.env. Comes back with enabled = false
	payments = false,
	-- O1254 (owner 2026-12-28): the whole world map shows as explored on every player's minimap and map window while the
	-- beta is on (revealmap.lua, client game_revealmap). Only the picture: a waypoint still has to be found to travel to it.
	-- false, or enabled = false at launch, gives every client its own explored map back at its next login
	revealMap = true,
	-- Chaos Coins given once per ACCOUNT, at the first login of a new character of that account (not per character,
	-- so alts cannot farm them). The grant is recorded in chaos_beta_grants, so a restart never gives them again.
	-- 500: owner decision 2026-12-22 for the January beta (it was 5000)
	starterCoins = 500,
	-- true: only a character's first login grants (a character made before this switch was on does not); the
	-- account still gets the coins once, with its next new character
	firstLoginOnly = true,
	delayMs = 3000, -- after login, so the message comes after the welcome lines
	-- The beta tester thank-you (owner decision 2026-10-29; beta_tester.lua). An account that logs in inside a window is
	-- recorded in chaos_beta_testers, a table the wipe keeps (docs/BETA.md section 9). When the beta switch is off
	-- (launch), those accounts hold the cosmetic name plate title below. Times: server local time, "YYYY-MM-DD HH:MM".
	tester = {
		windows = {
			{from = "2026-10-31 15:00", to = "2026-11-01 23:00"}, -- beta weekend 1
			{from = "2026-11-07 15:00", to = "2026-11-08 23:00"}, -- beta weekend 2
			{from = "2027-01-29 14:00", to = "2027-02-28 23:00"} -- open beta (owner 2026-12-22: opens Fri 29/01/2027 14:00, ends Sun 28/02/2027 23:00)
		},
		title = {key = "betatester", text = "Beta Tester", color = "#7fd6a8"}
	}
}
