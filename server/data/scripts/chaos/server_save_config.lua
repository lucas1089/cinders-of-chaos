-- Server save countdown with walk lock (O889; server_save.lua, server_save_core.lua; client game_savewatch; server/README.md
-- "Server save countdown (O889)"). Plain table, no engine calls (tests/server_save_test.lua reads it). Lua 5.1 / 5.3.
return {
	enabled = true,
	-- ChaosOpcodes.serverSave (chaos_constants.lua)
	opcode = 175,
	-- the base server's daily save warning (data/globalevents "Server Save", Game.broadcastMessage every minute from
	-- serverSaveNotifyDuration down to 1): a broadcast that matches one of these patterns starts or moves the countdown.
	-- The capture is the number of minutes.
	patterns = {"[Ss]erver is saving game in (%d+)", "[Ss]erver will save in (%d+)"},
	-- the stock save runs one minute after its "1 minute" warning; a pattern's minutes are taken as the time left
	-- a warning that also matches one of these is the hourly autosave (data/globalevents/scripts/save.lua, "you can
	-- continue playing"): it saves in small steps and never closes the server, so it gets no countdown, no lock and no
	-- overlay (the stock broadcast still goes out). Before this a live autosave held every character for 40 s in combat.
	keepPlayingPatterns = {"continue playing"},
	-- the daily save (serversave.lua) counts down and locks only when it closes the server (config.lua
	-- serverSaveShutdown or serverSaveClose); a daily save that leaves the server open is treated like the autosave
	-- the walk lock: this many seconds before the save every online character stands still (its speed held at 0 by
	-- changeSpeed, restored by the same amount) and takes no damage (ChaosServerSaveCore.immune). The client shows "The
	-- server is saving" over the game. Owner 2026-12-18: 10 + 15 s held still in a hunt was too long; now 4 + 5 s.
	lockSeconds = 4,
	-- a save that did not close the server (a refused stop, a save later than the warnings said): the lock and the
	-- shield end this many seconds after the save time, and the client's overlay closes. Lua timers run in the
	-- dispatcher with the save, so this one never runs in the middle of it; with a shutdown the server is gone first
	releaseSeconds = 5,
	-- the stop file of the packages and of chaos-ctl.sh (stop_request.lua): its grace time is told the same way, with
	-- this kind ("stop": the client says "The server is restarting")
	stopKind = "stop"
}
