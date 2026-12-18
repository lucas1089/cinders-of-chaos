-- Run from the server/ folder: luajit tests/server_save_test.lua (and lua5.3; CI runs both)
-- Server save countdown with walk lock (O889; server_save_core.lua, server_save.lua, server_save_config.lua): the config,
-- the save warning read from the base broadcast, the countdown (save, lock, release), the speed change that holds a
-- character still and gives it back exactly, the broadcast wrapper (text goes out as before), login during the lock, the
-- stop file's announcement (stop_request.lua).
local failures, checks = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		io.write("FAIL " .. label .. "\n")
	end
end
local function eq(a, b, label)
	check(a == b, tostring(label) .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/scripts/chaos/server_save_core.lua")
local K = ChaosServerSaveCore
local cfg = dofile("data/scripts/chaos/server_save_config.lua")

eq(#K.validate(cfg), 0, "the shipped config is valid")
check(#K.validate({patterns = {"no capture"}, lockSeconds = 99, releaseSeconds = 1}) >= 3, "a bad config")

-- the stock texts (data/globalevents/scripts/serversave.lua of the base): two spaces before "minute(s)" there
eq(K.minutesOf(cfg, "Server is saving game in 5  minute(s). Please logout."), 5, "5 minutes")
eq(K.minutesOf(cfg, "Server is saving game in 1  minute(s). Please logout."), 1, "1 minute")
eq(K.minutesOf(cfg, "server is saving game in 3 minutes"), 3, "lower case")
eq(K.minutesOf(cfg, "Welcome to the server!"), nil, "another broadcast")
eq(K.minutesOf(cfg, "Server is saving game in 999 minute(s)"), nil, "an odd number")
eq(K.minutesOf(cfg, nil), nil, "no text")

local cd = K.countdown(cfg, 1000, 300, "save")
eq(cd.saveAt, 1300, "save at"); eq(cd.lockAt, 1300 - cfg.lockSeconds, "lock before the save")
eq(cd.releaseAt, 1300 + cfg.releaseSeconds, "release after"); eq(cd.kind, "save", "kind")
eq(K.phase(cd, 1000), "count", "counting"); eq(K.phase(cd, cd.lockAt), "lock", "locked"); eq(K.phase(cd, cd.releaseAt), "over", "over")
local m = K.message(cfg, cd, 1100)
eq(m["in"], 200, "seconds left"); eq(m.lock, cfg.lockSeconds, "lock length"); eq(K.message(cfg, cd, cd.releaseAt), nil, "over: nothing")
local short = K.countdown(cfg, 0, 3, "stop")
eq(short.lockAt, 0, "a short stop locks at once"); eq(short.kind, "stop", "stop kind")
eq(K.countdown(cfg, 0, -5).saveAt, 0, "negative seconds: now")
eq(K.lockDelta(220), -220, "the delta holds still"); eq(K.lockDelta(0), 0, "no speed: nothing"); eq(K.lockDelta(nil), 0, "no number")

-- ---------------------------------------------------------------- engine glue
local registry, sent, events, said = {}, {}, {}, {}
local clock = 5000
local realTime = os.time
os.time = function() return clock end
CreatureEvent = function(name)
	local e = {name = name}
	function e:type() end
	function e:register() registry[name] = self end
	return e
end
local function player(id, speed)
	local p = {id = id, speed = speed, events = {}}
	function p:getId() return self.id end
	function p:getSpeed() return self.speed end
	function p:changeSpeed(d) self.speed = self.speed + d end
	function p:registerEvent(n) self.events[n] = true end
	return p
end
local a, b = player(1, 220), player(2, 310)
local online = {a, b}
Game = {getPlayers = function() return online end, broadcastMessage = function(text, kind) said[#said + 1] = text return true end}
addEvent = function(fn, ms) events[#events + 1] = {fn = fn, ms = ms} return #events end
local stopped = {}
stopEvent = function(id) stopped[id] = true end
ChaosOpcodes = {serverSave = 175}
Chaos = {send = function(p, op, action, data) sent[#sent + 1] = {p = p, op = op, action = action, data = data} end}
dofile("data/scripts/chaos/server_save.lua")
local X = ChaosServerSave

local res = Game.broadcastMessage("Server is saving game in 5  minute(s). Please logout.", 18)
eq(res, true, "the wrapper returns what the engine returned"); eq(said[1], "Server is saving game in 5  minute(s). Please logout.", "text goes out as before")
eq(#sent, 2, "every client told"); eq(sent[1].action, "save", "save"); eq(sent[1].data["in"], 300, "300 s"); eq(sent[1].op, 175, "on 175")
eq(#events, 2, "lock and release timed"); eq(events[1].ms, (300 - cfg.lockSeconds) * 1000, "lock at the right time")
Game.broadcastMessage("Server is saving game in 4  minute(s). Please logout.", 18)
check(stopped[1] and stopped[2], "the next warning moves the timers"); eq(sent[#sent].data["in"], 240, "240 s")
Game.broadcastMessage("A boss appeared", 18)
eq(#sent, 4, "another broadcast changes nothing")

-- the lock
clock = clock + 240 - cfg.lockSeconds
events[3].fn()
eq(a.speed, 0, "a stands still"); eq(b.speed, 0, "b stands still"); eq(sent[#sent].action, "locked", "locked told")
events[3].fn()
eq(a.speed, 0, "a second lock changes nothing")
-- a player logs in during the lock
local c = player(3, 150)
online[3] = c
registry.ChaosServerSaveLogin.onLogin(c)
eq(c.speed, 0, "login during the lock: held too"); eq(sent[#sent].action, "locked", "and told")
-- no shutdown came: the release gives the speed back exactly
clock = clock + cfg.lockSeconds + cfg.releaseSeconds
events[4].fn()
eq(a.speed, 220, "a gets its speed back"); eq(b.speed, 310, "b too"); eq(c.speed, 150, "c too")
eq(sent[#sent].action, "clear", "clear told"); eq(X.cd, nil, "countdown over")
registry.ChaosServerSaveLogin.onLogin(player(4, 100))
eq(sent[#sent].action, "clear", "a login after: nothing sent")

-- the stop file: its grace time is a countdown of kind stop
X.announce(3, "stop")
eq(sent[#sent].data.kind, "stop", "stop kind sent"); eq(sent[#sent].data["in"], 3, "3 s")
local logoutP = player(5, 200)
X.locked[5] = -200
registry.ChaosServerSaveLogout.onLogout(logoutP)
eq(X.locked[5], nil, "logout forgets the lock")
X.config.enabled = false
eq(X.announce(60, "save"), nil, "switched off: nothing")
X.config.enabled = true

-- the hourly autosave keeps the server open: no countdown, nobody held (a live autosave held characters 40 s in combat)
X.release()
local autosave = {"Server is saving game in 5 minutes, you can continue playing.",
	"Server is saving game in 3 minutes, you can continue playing.", "Server is saving game in one minute, you can continue playing."}
eq(K.keepsPlaying(cfg, autosave[1], nil), true, "the autosave text keeps playing")
eq(K.keepsPlaying(cfg, "Server is saving game in 5  minute(s). Please logout.", nil), false, "the daily save, closing unknown")
eq(K.keepsPlaying(cfg, "Server is saving game in 5  minute(s). Please logout.", false), true, "a daily save that stays open")
eq(K.keepsPlaying(cfg, "Server is saving game in 5  minute(s). Please logout.", true), false, "a daily save that closes")
eq(#K.validate({patterns = cfg.patterns, keepPlayingPatterns = "x", lockSeconds = 10, releaseSeconds = 30}), 1, "a bad keep list")
local before, beforeEvents = #sent, #events
for _, text in ipairs(autosave) do
	eq(Game.broadcastMessage(text, 18), true, "the autosave broadcast still goes out")
end
eq(said[#said], autosave[3], "its text unchanged")
eq(#sent, before, "autosave: no client told"); eq(#events, beforeEvents, "autosave: no lock timed"); eq(X.cd, nil, "autosave: no countdown")
eq(a.speed, 220, "autosave: a keeps walking")
-- the daily save on a server that stays open (serverSaveShutdown and serverSaveClose false)
local bools = {}
configKeys = {SERVER_SAVE_SHUTDOWN = "shutdown", SERVER_SAVE_CLOSE = "close"}
configManager = {getBoolean = function(key) return bools[key] == true end}
Game.broadcastMessage("Server is saving game in 5  minute(s). Please logout.", 18)
eq(#sent, before, "open daily save: no client told"); eq(X.cd, nil, "open daily save: no countdown")
bools.shutdown = true
Game.broadcastMessage("Server is saving game in 5  minute(s). Please logout.", 18)
eq(sent[#sent].action, "save", "a daily save that shuts down counts down"); eq(sent[#sent].data["in"], 300, "its 300 s")
Game.broadcastMessage(autosave[1], 18)
eq(sent[#sent].data["in"], 300, "an autosave during it moves nothing")
X.release()
configKeys, configManager = nil, nil

os.time = realTime
print(string.format("server_save_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
