-- The clock zone the game needs (O439): data only. Read by timezone.lua (the startup line) and tests/timezone_test.lua.
-- The launch is at 15:00 Brasilia time (UTC-3); its date is the one value of launch_config.lua (on hold, O463). Every Lua
-- schedule (weekend, Founder Pack, seasons, events, daily and weekly resets) reads the game clock of timezone_core.lua
-- (ChaosTimezone.date / .time: the UTC clock plus offsetMinutes), so they keep Brasilia time on a VPS left in UTC. The
-- engine's 06:00 save (config.lua globalServerSaveTime) still reads the machine's LOCAL time: keep the machine zone right too.
-- The deploy side keeps its own copy: server/tools/chaos_timezone.py (DEFAULT_ZONE, DEFAULT_OFFSET_MIN, and an optional
-- CHAOS_TIMEZONE in /etc/chaos/chaos.env). The two must agree: server/tools/chaos_health_test.py compares them.
-- Check and fix: `chaos-ctl.sh timezone` / `timezone set`, admin app Comandos > Acoes rapidas > Saude e espaco.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
return {
	zone = "America/Sao_Paulo",
	offsetMinutes = -180 -- minutes east of UTC; Brazil has had no daylight saving time since 2019
}
