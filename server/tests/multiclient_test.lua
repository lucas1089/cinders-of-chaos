-- Run from the server/ folder: luajit tests/multiclient_test.lua (and lua5.3; CI runs both). Mock engine API.
-- multiclient.lua and multiclient_core.lua: the per-IP login limit, the masked and throttled console lines, the staff
-- allowance /ipallow (an online character's name in, 4 characters, no multi-client blocks, still no attack between the
-- characters of the IP, kept in chaos_ip_allow under a salted SHA-1 and never the address, the salt from the environment
-- only, ends on its own, revoke), the allowed_group line, and the spells' check in data/spells/chaos/_common.lua.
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
-- SHA-1 (FIPS 180 vectors and the block edges)
eq(K.sha1(""), "da39a3ee5e6b4b0d3255bfef95601890afd80709", "sha1 empty")
eq(K.sha1("abc"), "a9993e364706816aba3e25717850c26c9cd0d89d", "sha1 abc")
eq(K.sha1("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"), "84983e441c3bd26ebaae4aa1f95129e5e54670f1",
	"sha1 two blocks")
eq(K.sha1(string.rep("a", 1000)), "291e9a6c66994949b57ba5e650361e98fc36b1ba", "sha1 1000 a")
eq(K.sha1(string.rep("a", 55)), "c1c8bbdc22796e28c0e15163d20899b65621d65a", "sha1 55 bytes: one block")
eq(K.sha1(string.rep("a", 56)), "c2db330f6083854c99d4b5bfb6e8f29f201be699", "sha1 56 bytes: two blocks")
local SALT = string.rep("5a17", 16)
local KEY = K.ipKey(IP, SALT)
eq(KEY, K.sha1(SALT .. "|" .. FULL), "the key is the SHA-1 of salt|address")
eq(#KEY, 40, "40 hex digits")
eq(K.ipKey(IP, "other") ~= KEY, true, "the salt changes the key")
eq(K.ipKey(0, SALT), nil, "no key without a connection")
eq(K.keyId(KEY), KEY:sub(1, 6), "the id is the key's first 6 digits")
local masked = K.maskIp(IP, SALT)
eq(masked, "189.40.x.x#" .. KEY:sub(1, 6), "two octets and the id")
eq(masked:find("7.33", 1, true), nil, "the last octets are not printed")
eq(K.maskIp(K.ipNumber("189.40.7.34"), SALT) ~= masked, true, "a neighbour counts apart")
eq(K.maskIp(0, SALT), "none", "no IP")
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

-- the environment: the salt
local envSalt = SALT
local realGetenv = os.getenv
os.getenv = function(k) if k == "CHAOS_MC_SALT" then return envSalt end return realGetenv(k) end

-- the database: chaos_ip_allow, and every statement kept to look for an address
local rows, dbDown, queries = {}, false, {}
db = {escapeString = function(s) return "'" .. tostring(s):gsub("'", "''") .. "'" end, storeQuery = function() return nil end}
db.query = function(q)
	queries[#queries + 1] = q
	if dbDown then return false end
	if q:find("^CREATE TABLE") then return true end
	local key, untilTime, by, reason = q:match("VALUES %('(%x+)', (%d+), '(.-)', '(.-)', %d+%)")
	if q:find("^INSERT INTO `chaos_ip_allow`") and key then
		rows[key] = {until_time = tonumber(untilTime), by_name = by, reason = reason}
		return true
	end
	local before = q:match("^DELETE FROM `chaos_ip_allow` WHERE `until_time` <= (%d+)$")
	if before then
		for k, r in pairs(rows) do if r.until_time <= tonumber(before) then rows[k] = nil end end
		return true
	end
	local old, upto = q:match("^DELETE FROM `chaos_ip_allow` WHERE `ip_hash` = '(%x+)' AND `until_time` <= (%d+)$")
	if old then
		if rows[old] and rows[old].until_time <= tonumber(upto) then rows[old] = nil end
		return true
	end
	local gone = q:match("^DELETE FROM `chaos_ip_allow` WHERE `ip_hash` = '(%x+)'$")
	if gone then rows[gone] = nil return true end
	error("unexpected query: " .. q)
end

local clock = 1800000000
os.time = function() return clock end
Chaos = nil
dofile("data/scripts/chaos/chaos_constants.lua")
Chaos.t = function(_, text, ...) return select("#", ...) > 0 and text:format(...) or text end
Chaos.select = function(q)
	if dbDown then return {} end
	local out = {}
	for key, r in pairs(rows) do out[#out + 1] = {ip_hash = key, until_time = r.until_time, by_name = r.by_name, reason = r.reason} end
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
local function noAddress(list)
	for _, l in ipairs(list) do
		if l:find(FULL, 1, true) or l:find("7.33", 1, true) or l:find(tostring(IP), 1, true) then return false end
	end
	return true
end

-- a restart: the module and the salt are read again
local function restart()
	events, talks = {}, {}
	Chaos.mcSalt, Chaos.mcSaltDurable, Chaos.ipAllow = nil, nil, {}
	dofile("data/scripts/chaos/multiclient.lua")
	events.ChaosMultiClientStartup.onStartup()
end
restart()
eq(Chaos.mcSalt, SALT, "the salt comes from CHAOS_MC_SALT")
eq(Chaos.mcSaltDurable, true, "a durable salt")
eq(#linesWith("CHAOS_MC_SALT"), 0, "no warning with the salt set")
eq(Chaos.mcIpKey(IP), KEY, "the key of an address")
local M = K.maskIp(IP, SALT)
local ID = "#" .. KEY:sub(1, 6)

local function login(p)
	local ok = events.ChaosMultiClientLogin.onLogin(p)
	if ok then online[#online + 1] = p end
	return ok
end
local function logout(p)
	for i, o in ipairs(online) do
		if o == p then
			events.ChaosMultiClientLogout.onLogout(p)
			table.remove(online, i)
			return
		end
	end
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
eq(Chaos.mcIpCached(IP), true, "a refused login with the others of its address online keeps the key cached")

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
eq(rows[KEY] and rows[KEY].until_time, clock + 48 * 3600, "durable row under the key")
eq(rows[KEY] and rows[KEY].by_name, "GM Ada", "who allowed it")
eq(rows[KEY] and rows[KEY].reason, "family of four", "why")
eq(rows[IP], nil, "no row under the address")
eq(noAddress(queries), true, "no statement to the database carries the address")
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

-- 3 or more of an allowed connection in one instance: a line, no block
Chaos.mcGroupNote({family[1], family[2], plain}, "dungeon")
eq(#linesWith("allowed_group"), 0, "two of the connection: no line")
Chaos.mcGroupNote({family[1], family[2], family[3], plain}, "tower")
eq(linesWith("allowed_group")[1], "[ChaosMC] allowed_group ip=" .. M .. " count=3 where=tower dropped=0", "three: a line")
Chaos.mcGroupNote({other, otherKin, other}, "rift")
eq(#linesWith("allowed_group"), 1, "a connection without an allowance: no line")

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

-- a restart keeps it: the same salt from the environment gives the same key
restart()
eq(Chaos.mcAllowedUntil(IP), clock + 48 * 3600, "loaded from chaos_ip_allow after a restart")
eq(login(family[5]), false, "still four after the restart")

-- list: the id, never the address
local seen = #gm.msgs
eq(say(gm, "list"), false, "list")
eq(gm.msgs[seen + 1], ID .. ": 4 online, 48.0 h left, by GM Ada (family of four)", "list line")
eq(gm.msgs[seen + 1]:find("189", 1, true), nil, "no octet in the list")

-- it ends on its own; the row goes at the next login of the connection, before any restart
clock = clock + 48 * 3600
eq(Chaos.mcAllowedUntil(IP), 0, "ended")
eq(Chaos.isMultiClient(family[1]), true, "multi-client again at the end")
if okCommon then
	eq(ChaosSpell.canAttack(family[1], plain), false, "the spells block again at the end")
end
eq(rows[KEY] ~= nil, true, "the row waits for its next use")
logout(family[4]); logout(family[3])
eq(login(family[3]), false, "back to two")
eq(rows[KEY], nil, "the expired row deleted at the login")
eq(Chaos.ipAllow[KEY], nil, "and from memory")
-- the list deletes the expired rows it meets
eq(say(gm, "Kin1, 1, short"), false, "a one-hour allowance")
clock = clock + 3600
eq(say(gm, "list"), false, "list after its end")
eq(gm.msgs[#gm.msgs], "No connection is allowed.", "nothing listed")
eq(rows[KEY], nil, "the expired row deleted by the list")

-- revoke, by name and by the list's id
eq(say(gm, "Kin1, 2, again"), false, "grant again")
eq(Chaos.isMultiClient(family[1]), false, "allowed")
eq(say(gm, "revoke Kin2"), false, "revoke by a character of the IP")
eq(gm.msgs[#gm.msgs], ID .. " is back to 2 characters.", "revoke reply")
eq(rows[KEY], nil, "row deleted")
eq(Chaos.mcAllowedUntil(IP), 0, "cache cleared")
eq(family[1]:getStorageValue(mc.allowStorage), 0, "online storage cleared")
eq(Chaos.isMultiClient(family[1]), true, "multi-client after the revoke")
eq(say(gm, "revoke Kin1"), false, "revoke twice")
eq(gm.msgs[#gm.msgs], ID .. " had no allowance.", "nothing to revoke")
eq(say(gm, "Kin1, 2, again"), false, "grant a third time")
logout(family[1]); logout(family[2])
eq(Chaos.mcIpCached(IP), false, "the last logout of the address takes it out of the cache")
eq(say(gm, "revoke " .. ID), false, "revoke by the id when nobody of the IP is online")
eq(Chaos.mcIpCached(IP), false, "a revoke by the id needs no address")
eq(gm.msgs[#gm.msgs], ID .. " is back to 2 characters.", "revoked by the id")
eq(say(gm, "revoke " .. ID), false, "the id of nothing")
eq(gm.msgs[#gm.msgs], "Not an online character or an #id from /ipallow list: " .. ID, "an id only names a running allowance")
eq(#linesWith("ip_revoke"), 3, "a console line per revoke")
eq(linesWith("ip_revoke")[1], "[ChaosMC] ip_revoke ip=" .. ID .. " by=GM Ada", "the revoke line names the id")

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
eq(noAddress(lines), true, "no console line has the address")
eq(noAddress(queries), true, "no database statement has the address")

-- a refused login that leaves nobody of its address online takes it out of the cache (limit 0 here, to have one)
local lone = newPlayer("Lone", K.ipNumber("172.16.0.5"))
mc.maxPerIp = 0
eq(login(lone), false, "refused with nobody of its address online")
mc.maxPerIp = 2
eq(#linesWith("172.16.x.x#"), 1, "its masked line was printed")
eq(Chaos.mcIpCached(lone.ip), false, "and its address left the cache at once")

-- the engine drops characters without a logout event (a crash of the client, a kick): the minute sweep forgets them
eq(Chaos.mcIpCached(IP), true, "cached while characters of it are online")
Chaos.mcIpKey(plain.ip)
local kept = online
online = {plain}
events.ChaosMultiClientSweep.onThink()
eq(Chaos.mcIpCached(IP), false, "the sweep forgets an address with nobody online")
eq(Chaos.mcIpCached(plain.ip), true, "and keeps the ones still online")
online = kept

-- no salt in the environment: a random one for the run, said once, and the allowances end at the restart
envSalt = nil
restart()
eq(Chaos.mcSaltDurable, false, "no durable salt")
eq(#Chaos.mcSalt >= 32, true, "a random salt for the run")
eq(Chaos.mcSalt ~= SALT, true, "not the old one")
eq(#linesWith("CHAOS_MC_SALT is not set"), 1, "said once in the console")
events, talks = {}, {}
dofile("data/scripts/chaos/multiclient.lua") -- a /reload scripts keeps the run's salt and says nothing more
eq(#linesWith("CHAOS_MC_SALT is not set"), 1, "not again on a reload")
eq(say(gm, "Kin1, 2, without salt"), false, "a grant still works")
eq(gm.msgs[#gm.msgs]:find("CHAOS_MC_SALT is not set: it ends at the next restart.", 1, true) ~= nil, true,
	"the reply says it ends at the restart")
envSalt = "short"
restart()
eq(#linesWith("CHAOS_MC_SALT is too short"), 1, "a short salt is refused")
eq(Chaos.mcAllowedUntil(IP), 0, "the allowance of the old salt does not match the new one")

print = realPrint
os.getenv = realGetenv
if fails > 0 then
	print(string.format("multiclient_test: %d checks, %d failures", checks, fails))
	os.exit(1)
end
print(string.format("multiclient_test: %d checks passed", checks))
