-- Session recap on reconnect (O889; session_recap.lua, session_recap_core.lua; client game_recap; server/README.md "Session
-- recap (O889)"). Plain table, no engine calls (tests/session_recap_test.lua reads it). Lua 5.1 / LuaJIT and Lua 5.3.
return {
	enabled = true,
	-- ChaosOpcodes.sessionRecap (chaos_constants.lua)
	opcode = 177,
	-- the table (Chaos.tables.sessionRecap; server/sql/chaos_session_recap.sql, also made at startup when missing)
	table = "chaos_session_recap",
	-- a session is kept for the recap when the hunt tracker (hunt.lua) counted at least this long, and some experience,
	-- a kill or loot; a short visit to the depot is no session
	minSeconds = 120,
	-- a recap older than this (days) is not shown any more
	maxAgeDays = 14,
	-- the window opens only when the character was away at least this long (seconds): a quick relog shows nothing
	minAwaySeconds = 60,
	-- notes of things that happened while away (the market sales of the login delivery, market.lua); at most this many
	maxNotes = 4,
	-- a note waits this long (seconds) for the client's hello after the login
	noteSeconds = 120
}
