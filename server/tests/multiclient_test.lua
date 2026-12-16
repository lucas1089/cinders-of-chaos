-- Run from the server/ folder: luajit tests/multiclient_test.lua (and lua5.3; CI runs both). Mock engine API.
-- multiclient.lua and multiclient_core.lua: the per-IP login limit, the masked and throttled console lines, the staff
-- allowance /ipallow (an online character's name in, 4 characters, no multi-client blocks, still no attack between the
-- characters of the IP, kept in chaos_ip_allow across restarts, ends on its own, revoke), and the spells' check in
-- data/spells/chaos/_common.lua.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local checks, fails = 0, 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		io.stderr:write("FAIL " .. (m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b) .. "\n")
	end
end

-- ---------------------------------------------------------------- multiclient_core.lua
dofile("data/scripts/chaos/multiclient_core.lua")
local K = ChaosMultiClientCore
local IP = K.ipNumber("189.40.7.33")
local FULL = "189.40.7.33"
eq(K.ipString(IP), FULL, "round trip")
eq(IP % 256, 189, "first octet in the lowest byte, as Player:getIp()")
eq(K.ipNumber("256.1.1.1"), nil, "octet out of range")
eq(K.ipNumber("0.0.0.0"), nil, "no connection")
eq(K.ipNumber("1.2.3"), nil, "three octets")
local masked = K.maskIp(IP, "salt")
eq(masked:match("^189%.40%.x%.x#%x%x%x%x%x%x$") ~= nil, true, "two octets and a hash: " .. masked)
eq(masked:find("7.33", 1, true), nil, "the last octets are not printed")
eq(K.maskIp(IP, "salt"), masked, "stable for counting")
eq(K.maskIp(K.ipNumber("189.40.7.34"), "salt") ~= masked, true, "a neighbour counts apart")
eq(K.maskIp(IP, "other") ~= masked, true, "the salt changes the hash")
eq(K.maskIp(0, "salt"), "none", "no IP")
eq(K.ipId(IP, "salt"), masked:match("#(%x+)$"), "the id is the hash of the mask")
local cfg = {maxPerIp = 2, allowMaxPerIp = 4, allowMaxHours = 720}
eq(K.loginLimit(0, 100, cfg), 2, "no allowance")
eq(K.loginLimit(101, 100, cfg), 4, "allowed")
eq(K.loginLimit(100, 100, cfg), 2, "ends at its time")
local a = K.parse(" Ana Lima , 48, family of four ", cfg)
eq(a and a.cmd, "grant", "grant")
eq(a and a.who, "Ana Lima", "a character name with a space")
eq(a and a.hours, 48, "hours")
eq(a and a.reason, "family of four", "reason")
eq(K.parse("Ana, 2, " .. string.rep("x", 200), cfg).reason, string.rep("x", 120), "reason cut to 120")
eq(select(2, K.parse("Ana, 2", cfg)), "reason", "a reason is required")
eq(select(2, K.parse("Ana, 2,  ", cfg)), "reason", "a blank reason is no reason")
eq(select(2, K.parse("Ana, 0, x", cfg)), "hours", "at least an hour")
eq(select(2, K.parse("Ana, 721, x", cfg)), "hours", "at most allowMaxHours")
eq(select(2, K.parse("Ana, 1.5, x", cfg)), "hours", "whole hours")
eq(select(2, K.parse("Ana", cfg)), "usage", "hours required")
eq(K.parse("LIST", cfg).cmd, "list", "list")
eq(K.parse("revoke Ana", cfg).who, "Ana", "revoke")
eq(select(2, K.parse("revoke", cfg)), "usage", "revoke needs a target")
-- the throttle: one line per key and window, the next one reports the dropped ones
local st = {}
eq(K.throttle(st, "a", 0, 60), true, "first line passes")
eq(K.throttle(st, "a", 30, 60), false, "inside the minute: dropped")
eq(K.throttle(st, "a", 59, 60), false, "still inside")
eq(K.throttle(st, "b", 59, 60), true, "another key passes")
local pass, dropped = K.throttle(st, "a", 60, 60)
eq(pass, true, "after the minute")
eq(dropped, 2, "the dropped count")
K.throttle(st, "a", 61, 60)
K.prune(st, 200, 60)
eq(st.b, nil, "a quiet entry is pruned")
eq(st.a ~= nil, true, "an entry with dropped lines waits for its report")
K.prune(st, 61 + 3600, 60)
eq(st.a, nil, "an hour at most")

-- ---------------------------------------------------------------- multiclient.lua against a mock engine
local events, talks = {}, {}
local function object(name, store)
	local o = {}
	return setmetatable(o, {__index = function(_, k)
		if k == "register" then return function() if name then store[name] = o end return true end end
		return function() return true end
	end})
end
CreatureEvent = function(name) return object(name, events) end
GlobalEvent = function(name) return object(name, events) end
TalkAction = function(words) return object(words, talks) end
EventCallback = object(nil, events)
result = {getNumber = function() return 0 end, getString = function() return "" end, free = function() end}
ItemType = function() return {getId = function() return 0 end} end

-- the database: chaos_ip_allow and server_config
local rows, config, dbDown = {}, {}, false
db = {escapeString = function(s) return "'" .. tostring(s):gsub("'", "''") .. "'" end, storeQuery = function() return nil end}
db.query = function(q)
	if dbDown then return false end
	if q:find("^CREATE TABLE") then return true end
	local ip, untilTime, by, reason = q:match("VALUES %((%d+), (%d+), '(.-)', '(.-)', %d+%)")
	if q:find("^INSERT INTO `chaos_ip_allow`") and ip then
		rows[tonumber(ip)] = {until_time = tonumber(untilTime), by_name = by, reason = reason}
		return true
	end
	local before = q:match("^DELETE FROM `chaos_ip_allow` WHERE `until_time` <= (%d+)")
	if before then
		for k, r in pairs(rows) do if r.until_time <= tonumber(before) then rows[k] = nil end end
		return true
	end
	local gone = q:match("^DELETE FROM `chaos_ip_allow` WHERE `ip` = (%d+)")
	if gone then rows[tonumber(gone)] = nil return true end
	local salt = q:match("^INSERT IGNORE INTO `server_config`.-VALUES %('chaos_mc_salt', '(.-)'%)")
	if salt then config.chaos_mc_salt = config.chaos_mc_salt or salt return true end
	error("unexpected query: " .. q)
end

local clock = 1800000000
os.time = function() return clock end
Chaos = nil
dofile("data/scripts/chaos/chaos_constants.lua")
Chaos.t = function(_, text, ...) return select("#", ...) > 0 and text:format(...) or text end
Chaos.select = function(q)
	if dbDown then return {} end
	if q:find("`server_config`", 1, true) then
		return config.chaos_mc_salt and {{value = config.chaos_mc_salt}} or {}
	end
	local out = {}
	for ip, r in pairs(rows) do out[#out + 1] = {ip = ip, until_time = r.until_time, by_name = r.by_name, reason = r.reason} end
	return out
end
local mc = Chaos.multiClient
eq(mc.maxPerIp, 2, "two characters per IP")
eq(mc.allowMaxPerIp, 4, "four with an allowance")
eq(mc.allowMaxHours, 720, "thirty days at most")

local online, storages = {}, {}
local function newPlayer(name, ip, group)
	local p = {name = name, ip = ip, group = group or 1, storage = {}, popups = {}, msgs = {}, id = #storages + 1}
	storages[#storages + 1] = p
	function p:getName() return self.name end
	function p:getId() return self.id end
	function p:getAccountId() return 500 + self.id end
	function p:getIp() return self.ip end
	function p:isPlayer() return true end
	function p:getGroup()
		local g = self.group
		return {getId = function() return g end, getAccess = function() return g >= 4 end}
	end
	function p:getStorageValue(k) return self.storage[k] or -1 end
	function p:setStorageValue(k, v) self.storage[k] = v end
	function p:popupFYI(t) self.popups[#self.popups + 1] = t end
	function p:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
	function p:sendCancelMessage(t) self.msgs[#self.msgs + 1] = t end
	function p:getMaster() return nil end
	function p:getLevel() return 100 end
	function p:getParty() return nil end
	function p:hasSecureMode() return false end
	function p:getPosition() return {x = 1, y = 1, z = 7} end
	function p:getHealth() return 100 end
	function p:getPlayer() return self end
	return p
end
Game = {
	getPlayers = function() return online end,
	getStorageValue = function() return -1 end,
	getWorldType = function() return -7 end, -- never WORLD_TYPE_NO_PVP
}
Player = function(name)
	for _, p in ipairs(online) do if p.name == name then return p end end
end

local lines = {}
local realPrint = print
print = function(line) lines[#lines + 1] = tostring(line) end
local function linesWith(word)
	local out = {}
	for _, l in ipairs(lines) do if l:find(word, 1, true) then out[#out + 1] = l end end
	return out
end
local function noAddress()
	for _, l in ipairs(lines) do
		if l:find(FULL, 1, true) or l:find("7.33", 1, true) then return false end
	end
	return true
end

local function load()
	events, talks = {}, {}
	dofile("data/scripts/chaos/multiclient.lua")
	events.ChaosMultiClientStartup.onStartup()
end
load()
eq(config.chaos_mc_salt ~= nil, true, "a salt is kept in server_config")
local salt = config.chaos_mc_salt
local M = K.maskIp(IP, salt)
local ID = "#" .. K.ipId(IP, salt)

local function login(p)
	local ok = events.ChaosMultiClientLogin.onLogin(p)
	if ok then online[#online + 1] = p end
	return ok
end
local function logout(p)
	for i, o in ipairs(online) do if o == p then table.remove(online, i) return end end
end
local function say(p, param)
	return talks["/ipallow"].onSay(p, "/ipallow", param)
end
local function hit(attacker, target)
	return EventCallback.onTargetCombat(attacker, target)
end

-- the limit and the masked lines
local family = {}
for i = 1, 5 do family[i] = newPlayer("Kin" .. i, IP) end
eq(login(family[1]), true, "first character")
eq(#linesWith("multi_client"), 0, "alone is not a multi-client")
eq(login(family[2]), true, "second character")
eq(Chaos.isMultiClient(family[2]), true, "two from one IP are multi-clients")
eq(linesWith("multi_client")[1], "[ChaosMC] multi_client reason=login ip=" .. M .. " account=502 online=2 allowed=0 dropped=0",
	"a masked multi-client line with the account")
eq(login(family[3]), false, "the third is refused")
local refused = linesWith("login_refused")
eq(#refused, 1, "one line per refused login")
eq(refused[1], "[ChaosMC] login_refused reason=limit ip=" .. M .. " account=503 online=2 allowed=0 dropped=0", "masked refusal")
eq(refused[1]:find("Kin", 1, true), nil, "no character name")
eq(family[3].popups[1], "Only 2 characters from the same connection can be online at once.", "popup")
-- the same IP hammering the login: one line a minute, then the count
for _ = 1, 5 do login(family[3]) end
eq(#linesWith("login_refused"), 1, "the repeats inside the minute are dropped")
eq(#family[3].popups, 6, "every refused login still gets its popup")
clock = clock + 60
login(family[3])
eq(linesWith("login_refused")[2], "[ChaosMC] login_refused reason=limit ip=" .. M .. " account=503 online=2 allowed=0 dropped=5",
	"the next line reports the dropped ones")
-- a refusal from another IP is its own line
local other = newPlayer("Stranger", K.ipNumber("189.40.9.1"))
local otherKin = newPlayer("Stranger2", K.ipNumber("189.40.9.1"))
local otherThird = newPlayer("Stranger3", K.ipNumber("189.40.9.1"))
login(other); login(otherKin)
eq(login(otherThird), false, "another full IP refuses too")
eq(#linesWith("login_refused"), 3, "another IP is not throttled by the first")

-- PvP while a multi-client: refused, a masked line
local plain = newPlayer("Plain", K.ipNumber("10.0.0.9"), 1)
online[#online + 1] = plain
eq(hit(family[1], plain), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "a multi-client cannot attack players")
eq(family[1].msgs[#family[1].msgs], mc.msgPvp, "the multi-client message")
eq(linesWith("reason=pvp")[1], "[ChaosMC] refused reason=pvp ip=" .. M .. " account=501 online=2 allowed=0 dropped=0", "pvp line")
eq(hit(plain, other), RETURNVALUE_NOERROR, "players of different IPs fight")

-- staff only (a minute later: the lines below are not throttled by the ones above)
clock = clock + 60
eq(say(plain, "Kin1, 24, please"), true, "a player's words are said as chat")
eq(next(rows), nil, "nothing allowed by a player")
local tutor = newPlayer("Tutor", K.ipNumber("10.0.0.10"), 3)
eq(say(tutor, "Kin1, 24, please"), true, "a tutor cannot either")
eq(next(rows), nil, "nothing allowed by a tutor")
local gm = newPlayer("GM Ada", K.ipNumber("10.0.0.11"), 4)
online[#online + 1] = gm
eq(say(gm, "Kin1, 0, x"), false, "staff words are swallowed")
eq(gm.msgs[#gm.msgs], "Hours must be a whole number from 1 to 720.", "hours checked")
eq(say(gm, "Kin1, 2"), false, "no reason")
eq(gm.msgs[#gm.msgs], "Give a reason: the next staff member reads it in the list.", "reason required")
eq(say(gm, "Nobody Here, 2, x"), false, "unknown target")
eq(gm.msgs[#gm.msgs], "Not an online character or an #id from /ipallow list: Nobody Here", "names the target")
eq(say(gm, FULL .. ", 2, typed address"), false, "a typed address")
eq(next(rows), nil, "a typed address allows nothing: names only")
eq(linesWith("[Chaos staff]")[#linesWith("[Chaos staff]")], "[Chaos staff] GM Ada (group 4) /ipallow <address>, 2, typed address -> ok",
	"the audit line hides a typed address")

-- the allowance: 4 characters, no multi-client blocks, the spells' storage
eq(say(gm, "Kin1, 48, family of four"), false, "grant by an online character's name")
eq(rows[IP] and rows[IP].until_time, clock + 48 * 3600, "durable row with its end")
eq(rows[IP] and rows[IP].by_name, "GM Ada", "who allowed it")
eq(rows[IP] and rows[IP].reason, "family of four", "why")
eq(gm.msgs[#gm.msgs], ID .. ", the connection of Kin1, may have 4 characters online for 48 h (until " ..
	Chaos.date("%Y-%m-%d %H:%M", clock + 48 * 3600) .. ").", "the reply names the id, not the address")
eq(family[1]:getStorageValue(mc.allowStorage), clock + 48 * 3600, "online characters carry the end")
eq(Chaos.isMultiClient(family[1]), false, "no longer a multi-client")
eq(Chaos.isMultiClient(other), true, "a different IP is not allowed")
eq(login(otherThird), false, "a different IP keeps its limit of 2")
eq(login(family[3]), true, "the third is accepted")
eq(login(family[4]), true, "the fourth is accepted")
eq(family[4]:getStorageValue(mc.allowStorage), clock + 48 * 3600, "set at login")
eq(login(family[5]), false, "the fifth is refused")
eq(linesWith("login_refused")[5], "[ChaosMC] login_refused reason=limit ip=" .. M .. " account=505 online=4 allowed=1 dropped=0",
	"allowed refusal")
eq(family[5].popups[1], "Only 4 characters from the same connection can be online at once.", "popup names the allowed limit")
eq(#linesWith("multi_client"), 2, "no multi-client line while allowed (the other line is the other IP)")
eq(#linesWith("ip_allow"), 1, "one console line for the grant")
eq(linesWith("ip_allow")[1], "[ChaosMC] ip_allow ip=" .. M .. " hours=48 by=GM Ada", "the grant line is masked")
-- PvP: the family still cannot attack itself, others are fine
eq(hit(family[1], family[2]), RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER, "the allowed family cannot attack one another")
eq(family[1].msgs[#family[1].msgs], mc.msgSameIp, "the same-connection message")
eq(hit(family[1], plain), RETURNVALUE_NOERROR, "an allowed character may attack another player")
eq(hit(plain, family[3]), RETURNVALUE_NOERROR, "and be attacked")
eq(Chaos.mcAttackRefusal(family[1], family[2]), mc.msgSameIp, "the zones' check refuses the family too")
eq(Chaos.mcAttackRefusal(family[1], plain), nil, "and lets the rest through")

-- the spells' check in the other Lua state reads the storage
ChaosSpell = nil
Tile = function() return {hasFlag = function() return false end} end
configManager = {getNumber = function() return 0 end}
configKeys = {PROTECTION_LEVEL = 1}
local okCommon = pcall(dofile, "data/spells/chaos/_common.lua")
eq(okCommon, true, "_common.lua loads")
if okCommon then
	ChaosSpell.pvpOptInAllows = function() return true end
	eq(ChaosSpell.canAttack(family[1], family[2]), false, "an allowed family cannot hit one another with spells")
	eq(ChaosSpell.canAttack(family[1], plain), true, "an allowed character's spells hit other players")
	eq(ChaosSpell.canAttack(other, plain), false, "a multi-client of another IP cannot")
end

-- a restart keeps it
Chaos.ipAllow = {}
load()
eq(Chaos.mcAllowedUntil(IP), clock + 48 * 3600, "loaded from chaos_ip_allow after a restart")
eq(config.chaos_mc_salt, salt, "the same salt after a restart")
eq(login(family[5]), false, "still four after the restart")

-- list: the id and the mask, never the address
local seen = #gm.msgs
eq(say(gm, "list"), false, "list")
eq(gm.msgs[seen + 1], ID .. " (" .. M .. "): 48.0 h left, by GM Ada (family of four)", "list line")

-- it ends on its own
clock = clock + 48 * 3600
eq(Chaos.mcAllowedUntil(IP), 0, "ended")
eq(Chaos.isMultiClient(family[1]), true, "multi-client again at the end")
if okCommon then
	eq(ChaosSpell.canAttack(family[1], plain), false, "the spells block again at the end")
end
logout(family[4]); logout(family[3])
eq(login(family[3]), false, "back to two")
load()
eq(rows[IP], nil, "expired row deleted at startup")

-- revoke, by name and by the list's id
eq(say(gm, "Kin1, 2, again"), false, "grant again")
eq(Chaos.isMultiClient(family[1]), false, "allowed")
eq(say(gm, "revoke Kin2"), false, "revoke by a character of the IP")
eq(gm.msgs[#gm.msgs], ID .. " is back to 2 characters.", "revoke reply")
eq(rows[IP], nil, "row deleted")
eq(Chaos.mcAllowedUntil(IP), 0, "cache cleared")
eq(family[1]:getStorageValue(mc.allowStorage), 0, "online storage cleared")
eq(Chaos.isMultiClient(family[1]), true, "multi-client after the revoke")
eq(say(gm, "revoke Kin1"), false, "revoke twice")
eq(gm.msgs[#gm.msgs], ID .. " had no allowance.", "nothing to revoke")
eq(say(gm, "Kin1, 2, again"), false, "grant a third time")
logout(family[1]); logout(family[2])
eq(say(gm, "revoke " .. ID), false, "revoke by the id when nobody of the IP is online")
eq(gm.msgs[#gm.msgs], ID .. " is back to 2 characters.", "revoked by the id")
eq(say(gm, "revoke " .. ID), false, "the id of nothing")
eq(gm.msgs[#gm.msgs], "Not an online character or an #id from /ipallow list: " .. ID, "an id only names a running allowance")
eq(#linesWith("ip_revoke"), 3, "a console line per revoke")

-- the database refuses: nothing changes in memory
login(family[1])
dbDown = true
eq(say(gm, "Kin1, 2, x"), false, "grant with the database down")
eq(gm.msgs[#gm.msgs], "The database refused the change. Nothing was allowed.", "refused grant")
eq(Chaos.mcAllowedUntil(IP), 0, "no allowance in memory")
dbDown = false

-- staff stay outside the limit and the blocks
local gm2 = newPlayer("GM Bea", IP, 4)
login(family[2])
eq(login(gm2), true, "a gamemaster logs in on a full IP")
eq(Chaos.isMultiClient(gm2), false, "a gamemaster is never a multi-client")
eq(hit(gm2, family[1]), RETURNVALUE_NOERROR, "nor refused an attack")

-- the dungeon, Tower and rift refusals use the same lines
Chaos.mcReport(family[1], "dungeon")
eq(linesWith("reason=dungeon")[1], "[ChaosMC] refused reason=dungeon ip=" .. M .. " account=501 online=3 allowed=0 dropped=0",
	"a dungeon refusal line")
eq(noAddress(), true, "no console line has the address")

print = realPrint
if fails > 0 then
	print(string.format("multiclient_test: %d checks, %d failures", checks, fails))
	os.exit(1)
end
print(string.format("multiclient_test: %d checks passed", checks))
