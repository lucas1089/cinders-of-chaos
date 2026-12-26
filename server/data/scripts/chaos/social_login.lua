-- Login with Google or Discord: how long the login token keeps opening the game (O1169, server/README.md "Login with Google
-- or Discord (O903)", "When the token is over"). The engine (src-patch 0099) takes a used token until `game_until` and moves
-- that on by 30 minutes at each game entry, never while the character plays: after a longer session a change of character
-- asked for the browser again, and a stolen token could be kept alive for ever by one entry every half hour.
-- Here: the token of an online character stays good, for 30 minutes after the character leaves (WINDOW), and never more
-- than 12 hours after the sign-in (MOST). A pass every 5 minutes covers a server that stops without a logout.
-- The client counts the same two numbers (client_chaos_charselect/charselect.lua): change both together.

ChaosSocialLogin = ChaosSocialLogin or {}
local M = ChaosSocialLogin
M.WINDOW = 1800
M.MOST = 12 * 3600
M.PASS = 5 * 60
M.rows = M.rows or {} -- [player guid] = {id = token row, used = the time of the sign-in}; kept over a script reload

local T = "chaos_login_tokens"

-- the time a token stops opening the game: seen now, signed in at `used`
function M.till(now, used)
	return math.min(now + M.WINDOW, used + M.MOST)
end

-- the token that let this account in: the engine has just moved exactly that row on to now + WINDOW. nil after a password
function M.find(accountId, now)
	return Chaos.select(string.format("SELECT `id`, `used_at` FROM `%s` WHERE `account_id` = %d AND `used_at` > 0 AND `game_until` >= %d " ..
		"ORDER BY `game_until` DESC, `id` DESC LIMIT 1", T, accountId, now + M.WINDOW - 60), {{"id", "n"}, {"used_at", "n"}})[1]
end

function M.stamp(row, now)
	return db.query(string.format("UPDATE `%s` SET `game_until` = %d WHERE `id` = %d AND `used_at` > 0", T, M.till(now, row.used), row.id))
end

function M.entered(guid, accountId, now)
	local r = M.find(accountId, now)
	M.rows[guid] = r and {id = r.id, used = r.used_at} or nil
	if r then
		M.stamp(M.rows[guid], now)
	end
end

function M.left(guid, now)
	if M.rows[guid] then
		M.stamp(M.rows[guid], now)
	end
end

-- online(guid): is the character in the game? The rows of those who left go
function M.pass(now, online)
	for guid, row in pairs(M.rows) do
		if online(guid) then
			M.stamp(row, now)
		else
			M.rows[guid] = nil
		end
	end
end

local login = CreatureEvent("ChaosSocialLoginEnter")
function login.onLogin(player)
	player:registerEvent("ChaosSocialLoginLeave")
	M.entered(player:getGuid(), player:getAccountId(), os.time())
	return true
end
login:register()

local logout = CreatureEvent("ChaosSocialLoginLeave")
function logout.onLogout(player)
	M.left(player:getGuid(), os.time())
	return true
end
logout:register()

local tick = GlobalEvent("ChaosSocialLoginPass")
function tick.onThink()
	M.pass(os.time(), function(guid) return Player(guid) ~= nil end)
	return true
end
tick:interval(M.PASS * 1000)
tick:register()
