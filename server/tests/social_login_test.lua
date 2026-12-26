-- Run from the server/ folder: luajit tests/social_login_test.lua (and lua5.3; CI runs both)
-- The token of a login with Google or Discord (O1169, social_login.lua) on a small table that follows the engine's own SQL
-- (src-patch 0099: an entry is taken while game_until has not passed, and moves it on by 30 minutes).
local n = 0
local function eq(a, b, what)
	n = n + 1
	if a ~= b then error(what .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

local rows = {} -- chaos_login_tokens
Chaos = {select = function(q)
	local acc, from = q:match("WHERE `account_id` = (%d+) AND `used_at` > 0 AND `game_until` >= (%d+) ORDER BY `game_until` DESC, `id` DESC LIMIT 1$")
	assert(acc, q)
	local best
	for _, r in ipairs(rows) do
		if r.account == tonumber(acc) and r.used > 0 and r.till >= tonumber(from) and (not best or r.till > best.till or r.till == best.till and r.id > best.id) then best = r end
	end
	return best and {{id = best.id, used_at = best.used}} or {}
end}
db = {query = function(q)
	local till, id = q:match("^UPDATE `chaos_login_tokens` SET `game_until` = (%d+) WHERE `id` = (%d+) AND `used_at` > 0$")
	assert(till, q)
	rows[tonumber(id)].till = tonumber(till)
	return true
end}
local ev = {}
local function event(name) ev[name] = {register = function() end, interval = function() end, type = function() end}; return ev[name] end
CreatureEvent, GlobalEvent = event, event
local now, real = 1800000000, os.time
os.time = function() return now end
local online = {}
Player = function(guid) return online[guid] end

local function load() dofile("data/scripts/chaos/social_login.lua") end
load()
local M = ChaosSocialLogin
local function player(guid, account)
	return {registerEvent = function() end, getGuid = function() return guid end, getAccountId = function() return account end}
end
local function signIn(account)
	rows[#rows + 1] = {id = #rows + 1, account = account, used = now, till = now + 1800}
	return rows[#rows]
end
-- the engine's game entry: refused, or the window moved on and the character in the game
local function enter(guid, account, token)
	if token and token.till < now then return false end
	if token then token.till = now + 1800 end
	online[guid] = player(guid, account)
	eq(ev.ChaosSocialLoginEnter.onLogin(online[guid]), true, "the login goes on")
	return true
end
local function leave(guid)
	eq(ev.ChaosSocialLoginLeave.onLogout(online[guid]), true, "the logout goes on")
	online[guid] = nil
end
local function play(seconds)
	for _ = 1, seconds / M.PASS do
		now = now + M.PASS
		eq(ev.ChaosSocialLoginPass.onThink(), true, "the pass goes on")
	end
end

-- a long session, then another character
local t = signIn(7)
eq(enter(1, 7, t), true, "the first entry")
play(3 * 3600)
leave(1)
now = now + 1790
eq(enter(2, 7, t), true, "three hours of play and half an hour in the list: another character enters")
-- 30 minutes after the character left it is over
leave(2)
now = now + 1801
eq(enter(1, 7, t), false, "after 30 minutes out of the game the token is over")

-- the server stops with no logout: the last pass still covers the player
t = signIn(7)
enter(1, 7, t); play(2 * 3600)
ChaosSocialLogin, online = nil, {} -- a new process
now = now + 20 * 60
load(); M = ChaosSocialLogin
eq(enter(1, 7, t), true, "20 minutes after a crash the token still enters")

-- a script reload keeps who came in with what
load(); eq(ChaosSocialLogin.rows[1] ~= nil, true, "kept over a reload")
play(3600); leave(1); now = now + 1700
eq(enter(1, 7, t), true, "and the window goes on")

-- never more than 12 hours after the sign-in, not by playing on and not by an entry every few minutes
play(12 * 3600)
eq(t.till, t.used + 12 * 3600, "playing on stops at 12 hours")
leave(1); eq(enter(1, 7, t), false, "over after 12 hours")
t = signIn(8)
local entries = 0
while enter(3, 8, t) and entries < 1000 do leave(3); now = now + 1500; entries = entries + 1 end
eq(now - t.used <= 12 * 3600 + 1500, true, "an entry every 25 minutes ends too (" .. entries .. ")")
online = {}

-- a password login moves no token, another account's token stays as it is
local other = signIn(9)
now = now + 600
local before = other.till
enter(4, 10); play(1800); leave(4)
eq(other.till, before, "another account's token stays")
now = now + 100
enter(5, 9); play(900); leave(5)
eq(other.till, before, "a password login of the same account moves nothing")
eq(ChaosSocialLogin.rows[5], nil, "and keeps nothing")
t = signIn(9); enter(5, 9, t); leave(5)
eq(ChaosSocialLogin.rows[5].id, t.id, "the row of one who left is still there")
play(M.PASS); eq(next(ChaosSocialLogin.rows), nil, "and go with the next pass")

-- the client counts the same numbers
local f = assert(io.open("../client/overlay/modules/client_chaos_charselect/charselect.lua")); local s = f:read("*a"); f:close()
eq(s:find("SOCIAL_WINDOW = " .. M.WINDOW .. " - 30", 1, true) ~= nil and s:find(string.format("SOCIAL_MOST = %d * 3600 - 120", M.MOST / 3600), 1, true) ~= nil, true, "client and server windows agree")
f = assert(io.open("src-patches/0099-oauth-login-token.patch")); s = f:read("*a"); f:close()
eq(s:find("GAME_WINDOW = " .. M.WINDOW .. ";", 1, true) ~= nil, true, "the engine's window")
os.time = real
print("social_login_test: " .. n .. " checks OK")
