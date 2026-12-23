-- TEST ONLY (B11, tools/ci/beta_window_live.py): what the server itself sees around the beta tester window. The live
-- check copies this file into the server of the CI run (data/scripts/zz_beta_window_probe.lua); install_all.py never does.
-- It changes nothing in the game. Lines of data/beta_window_probe.jsonl, one JSON object each:
--   start  the server's clock, its Brasilia time, the machine's offset, the beta switch, the windows as unix times (as
--          beta_core.lua parses them) and what beta_core.lua answers at from - 1, from, to and to + 1 of the last window
--   login  account id, character id, creature id, the server's clock and Brasilia time at the login, and whether that is in a window
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

local FILE = "data/beta_window_probe.jsonl"

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosBetaCore then
	dofile("data/scripts/chaos/beta_core.lua")
end

-- the table beta_tester.lua reads, so the probe never sees another config than the game
local function config()
	return ChaosBetaTester and ChaosBetaTester.config or dofile("data/scripts/chaos/beta_config.lua")
end

local function flag(v)
	return v and "true" or "false"
end

local function write(line)
	local f, err = io.open(FILE, "a")
	if not f then
		print("[beta-window-probe] " .. tostring(err))
		return
	end
	f:write(line, "\n")
	f:close()
end

local function clock(now)
	return string.format('"now":%d,"local":"%s"', now, ChaosTimezone.date("%Y-%m-%d %H:%M:%S", now))
end

local function startLine(now)
	local cfg, B = config(), ChaosBetaCore
	local windows, edges = {}, {}
	for _, w in ipairs(cfg.tester.windows) do
		local from, to = B.parseTime(w.from), B.parseTime(w.to)
		windows[#windows + 1] = string.format("[%d,%d]", from, to)
		edges = {from - 1, from, to, to + 1}
	end
	for i, t in ipairs(edges) do
		edges[i] = flag(B.inTesterWindow(cfg, t))
	end
	return string.format('{"kind":"start",%s,"machine":%d,"beta":%s,"windows":[%s],"edges":[%s]}', clock(now),
		tonumber((ChaosTimezone.offsetMinutes(now))) or 9999, flag(B.enabled(cfg)), table.concat(windows, ","), table.concat(edges, ","))
end

local startup = GlobalEvent("ZzBetaWindowProbeStart")
function startup.onStartup()
	local ok, line = pcall(startLine, os.time())
	if ok then
		write(line)
	else
		print("[beta-window-probe] " .. tostring(line))
	end
	return true
end
startup:register()

local login = CreatureEvent("ZzBetaWindowProbeLogin")
function login.onLogin(player)
	local ok, err = pcall(function()
		local now = os.time()
		write(string.format('{"kind":"login","account":%d,"player":%d,"cid":%d,%s,"inside":%s}', player:getAccountId(), player:getGuid(),
			player:getId(), clock(now), flag(ChaosBetaCore.inTesterWindow(config(), now))))
	end)
	if not ok then
		print("[beta-window-probe] " .. tostring(err))
	end
	return true
end
login:type("login")
login:register()
