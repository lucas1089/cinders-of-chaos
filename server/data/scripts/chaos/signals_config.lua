-- Numbers of the player signals: who is typing, and the marks a party puts on the map (signals.lua, signals_core.lua;
-- client game_typing and game_mapmarkers). server/README.md "Typing sign and party marks (O1117)". Lua 5.1 / LuaJIT and 5.3.
return {
	typing = {
		enabled = true,
		rangeX = 8, -- players this many tiles away see it: the shown part of the map (15 x 11) and one tile more
		rangeY = 6,
		onMs = 1500, -- "still typing" at most this often (the client repeats it every 3 s)
		maxMs = 8000 -- without a repeat the server forgets it after this long; the client hides it after 6 s on its own
	},
	ping = {
		enabled = true,
		gapMs = 400, -- two marks of one player are at least this far apart
		burst = 4, -- and at most this many
		burstMs = 8000 -- in this long
	}
}
