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

-- the shorter hold (owner 2026-12-18: 10 + 15 s held still in a hunt was too long): 3-5 s of lock, release 5 s after
check(cfg.lockSeconds >= 3 and cfg.lockSeconds <= 5, "lock 3-5 s before the save (" .. cfg.lockSeconds .. ")")
eq(cfg.releaseSeconds, 5, "release 5 s after the save time")
check(cfg.lockSeconds + cfg.releaseSeconds <= 10, "held at most 10 s in all")
-- no damage while held (owner 2026-12-18: a held character was hit for 25 s and could die), and never once released
local PHYS, FIRE, HEAL = 1, 8, 128
eq(K.immune(-220, cd, cd.lockAt), true, "immune from the lock")
eq(K.immune(-220, cd, cd.releaseAt - 1), true, "until the release time")
eq(K.immune(-220, cd, cd.lockAt - 1), false, "not before the lock")
eq(K.immune(-220, cd, cd.releaseAt), false, "never from the release time on, even with the lock entry left")
eq(K.immune(nil, cd, cd.lockAt), false, "not held: not immune")
eq(K.immune(0, cd, cd.lockAt), true, "held at speed 0 (delta 0): immune too")
eq(K.immune(-220, nil, cd.lockAt), false, "no countdown: not immune")
local p1, t1, p2, t2 = K.shield(true, 300, PHYS, 40, FIRE, HEAL)
eq(p1, 0, "immune: no primary damage"); eq(p2, 0, "nor secondary"); eq(t1, PHYS, "types kept"); eq(t2, FIRE, "both")
p1, t1, p2 = K.shield(true, 500, HEAL, 0, 0, HEAL)
eq(p1, 500, "immune: healing still heals")
p1, t1, p2 = K.shield(false, 300, PHYS, 40, FIRE, HEAL)
eq(p1, 300, "not immune: the hit as it was"); eq(p2, 40, "its second part too")

-- ---------------------------------------------------------------- engine glue
local registry, sent, events, said = {}, {}, {}, {}
local clock = 5000
local realTime = os.time
os.time = function() return clock end
COMBAT_HEALING = HEAL
CreatureEvent = function(name)
	local e = {name = name}
	function e:type() end
	function e:register() registry[name] = self end
	return e
end
local function player(id, speed)
	local p = {id = id, speed = speed, events = {}, order = {}, conds = {}}
	function p:getId() return self.id end
	function p:getSpeed() return self.speed end
	function p:changeSpeed(d) self.speed = self.speed + d end
	function p:registerEvent(n)
		if self.events[n] then return false end
		self.events[n] = true
		self.order[#self.order + 1] = n
		return true
	end
	function p:unregisterEvent(n)
		self.events[n] = nil
		for i = #self.order, 1, -1 do if self.order[i] == n then table.remove(self.order, i) end end
	end
	function p:addCondition(c) self.conds[c.type .. "/" .. c.id .. "/" .. c.sub] = c.ticks end
	function p:removeCondition(t, id, sub) self.conds[t .. "/" .. id .. "/" .. sub] = nil end
	function p:pacified() return self.conds[CONDITION_PACIFIED .. "/" .. CONDITIONID_DEFAULT .. "/" .. K.PACIFY_SUBID] end
	function p:getMaster() return nil end
	return p
end
-- a summon of master
local function summon(id, master)
	return {getId = function() return id end, getMaster = function() return master end}
end
CONDITION_PACIFIED, CONDITIONID_DEFAULT, CONDITION_PARAM_SUBID = 17, 0, 99
Condition = function(t, id)
	local c = {type = t, id = id, sub = 0, ticks = 0}
	function c:setParameter(k, v) if k == CONDITION_PARAM_SUBID then self.sub = v end end
	function c:setTicks(ms) self.ticks = ms end
	return c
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
local hit, hitMana = registry.ChaosServerSaveShield.onHealthChange, registry.ChaosServerSaveShieldMana.onManaChange
check(a.events.ChaosServerSaveShield and a.events.ChaosServerSaveShieldMana, "the lock puts the shield on a character online before")
p1, t1, p2 = hit(a, nil, 300, PHYS, 40, FIRE, 0)
eq(p1, 0, "held: a takes no damage"); eq(p2, 0, "nor its element part")
eq((hitMana(b, nil, 90, PHYS, 0, 0, 0)), 0, "held: no mana loss either")
eq((hit(a, nil, 250, HEAL, 0, 0, 0)), 250, "held: a heal still heals")
-- a held attacker deals nothing (reviewer 2026-12-18: 9 s of free damage while immune); the engine's pacify stops its attacks
local free = player(9, 200) -- a character not held (staff, a login the lock missed)
eq((hit(free, a, 300, PHYS, 40, FIRE, 0)), 0, "a held attacker: no damage to a target outside the lock")
eq((hitMana(free, a, 90, PHYS, 0, 0, 0)), 0, "nor mana")
eq((hit(free, summon(50, a), 120, PHYS, 0, 0, 0)), 0, "nor its summon")
eq((hit(free, summon(51, free), 120, PHYS, 0, 0, 0)), 120, "a free character's summon hits as before")
eq((hit(free, a, 200, HEAL, 0, 0, 0)), 200, "a held healer still heals")
eq((hit(free, nil, 300, PHYS, 0, 0, 0)), 300, "no attacker, target free: the hit lands")
check(a:pacified() and a:pacified() > 0 and a:pacified() <= (cfg.lockSeconds + cfg.releaseSeconds) * 1000, "held: pacified to the release time at most")
eq(a.order[#a.order], "ChaosServerSaveShieldMana", "the shield is last in the event list (no event after it adds to 0)")
eq(a.order[#a.order - 1], "ChaosServerSaveShield", "both shields")
-- a player logs in during the lock
local c = player(3, 150)
online[3] = c
registry.ChaosServerSaveLogin.onLogin(c)
eq(c.speed, 0, "login during the lock: held too"); eq(sent[#sent].action, "locked", "and told")
check(c.events.ChaosServerSaveShield and c.events.ChaosServerSaveShieldMana, "the shield registered at login")
eq((hit(c, nil, 300, PHYS, 0, 0, 0)), 0, "login during the lock: no damage")
-- no shutdown came: the release gives the speed back exactly
clock = clock + cfg.lockSeconds + cfg.releaseSeconds
events[4].fn()
eq(a.speed, 220, "a gets its speed back"); eq(b.speed, 310, "b too"); eq(c.speed, 150, "c too")
eq(sent[#sent].action, "clear", "clear told"); eq(X.cd, nil, "countdown over")
eq((hit(a, nil, 300, PHYS, 0, 0, 0)), 300, "released: a takes damage again"); eq((hit(c, nil, 300, PHYS, 0, 0, 0)), 300, "c too")
eq((hitMana(b, nil, 90, PHYS, 0, 0, 0)), 90, "released: mana loss again")
eq(X.isImmune(a), false, "released: not immune")
eq(a:pacified(), nil, "released: no pacify left"); eq(c:pacified(), nil, "c neither")
eq((hit(free, a, 300, PHYS, 0, 0, 0)), 300, "released: a hits again")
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

-- the shield always ends: a release that never ran (a lost timer), a logout in the lock, a new countdown
X.announce(60, "save")
clock = clock + 60 - cfg.lockSeconds
X.lock()
eq(X.isImmune(a), true, "held again in a new lock")
clock = clock + cfg.lockSeconds + cfg.releaseSeconds
check(X.locked[a:getId()] ~= nil, "the release timer did not run: the lock entry is still there")
eq((hit(a, nil, 300, PHYS, 0, 0, 0)), 300, "past the release time the hit lands all the same")
X.announce(120, "save")
eq((hit(a, nil, 300, PHYS, 0, 0, 0)), 300, "a new countdown before its lock: not immune with an old entry")
clock = clock + 120 - cfg.lockSeconds
X.lock()
registry.ChaosServerSaveLogout.onLogout(b)
eq(X.isImmune(b), false, "a logout in the lock ends the shield")
eq(b:pacified(), nil, "and the pacify (saved with the character otherwise)")X.release()
eq(X.isImmune(a), false, "release: no shield left")
eq(a:pacified(), nil, "release: no pacify left")
-- a pacify saved by a crash in the lock goes at the next login outside a lock
local back = player(10, 180)
back.conds[CONDITION_PACIFIED .. "/" .. CONDITIONID_DEFAULT .. "/" .. K.PACIFY_SUBID] = 4000
registry.ChaosServerSaveLogin.onLogin(back)
eq(back:pacified(), nil, "a login outside the lock takes a left pacify off")
eq(K.pacifyMs(nil, 0), 0, "no countdown: no pacify")
local pc = K.countdown(cfg, 0, 60, "save")
eq(K.pacifyMs(pc, pc.lockAt), (cfg.lockSeconds + cfg.releaseSeconds) * 1000, "pacify from the lock to the release")
eq(K.pacifyMs(pc, pc.lockAt - 1), 0, "none before the lock"); eq(K.pacifyMs(pc, pc.releaseAt), 0, "none from the release")eq(a.speed, 220, "and a walks at its own speed")

os.time = realTime
print(string.format("server_save_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
