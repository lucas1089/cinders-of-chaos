-- Fight board (O928): numbers of the live damage ranking (fightboard.lua, fightboard_core.lua, client game_fightboard).
return {
	enabled = true,
	intervalMs = 1000, -- at most one board a second to a fighter
	quietMs = 10000,   -- a board that did not change is sent again after this long (a client that reloaded keeps it)
	top = 8,           -- rows of the top dealers (the viewer's own line comes on top of them)
	-- the fights that show a board; a key set to false turns one off
	fights = {worldboss = true, guildboss = true, raid = true},
}
