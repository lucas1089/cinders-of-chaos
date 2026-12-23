-- The beta switch: pure logic. Engine file: beta.lua; numbers: beta_config.lua (Chaos.beta); tests: tests/beta_test.lua;
-- overview: server/README.md "Beta starter coins".
--
-- While the beta is on, an account gets cfg.starterCoins Chaos Coins once, at the first login of a new character.
-- Chaos Coins belong to the account (chaos_shop_coins), so the grant is per account: a row in chaos_beta_grants
-- (primary key account_id). Its `state`:
--   pending   the account is owed the coins (B.claimSql, INSERT IGNORE): paid now, or at the next login of any character
--   paid      the coins went in: ChaosCoinBuckets.claimCreditSql changes the state and the balance in one statement
--   legacy    a row from before the states (the column's default): never paid again by itself, whether its credit worked
--             is not known (server/README.md "Beta starter coins" says how to look)
-- Season characters get the same account grant; what they may buy is season_config.lua `store`.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

ChaosBetaCore = ChaosBetaCore or {}
local B = ChaosBetaCore

B.TABLE = "chaos_beta_grants"
B.KIND_STARTER = "starter"

B.SCHEMA = "CREATE TABLE IF NOT EXISTS `chaos_beta_grants` (`account_id` int(11) NOT NULL, " ..
	"`kind` varchar(16) NOT NULL DEFAULT 'starter', `coins` int(11) NOT NULL DEFAULT 0, " ..
	"`player_id` int(11) NOT NULL DEFAULT 0, `granted_at` bigint(20) NOT NULL DEFAULT 0, " ..
	"`state` varchar(8) NOT NULL DEFAULT 'legacy', `credit_ref` varchar(48) NOT NULL DEFAULT '', " ..
	"PRIMARY KEY (`account_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8"
-- a table from before the states: its rows become 'legacy'
B.MIGRATE = "ALTER TABLE `chaos_beta_grants` ADD COLUMN IF NOT EXISTS `state` varchar(8) NOT NULL DEFAULT 'legacy', " ..
	"ADD COLUMN IF NOT EXISTS `credit_ref` varchar(48) NOT NULL DEFAULT ''"

-- the beta is on?
function B.enabled(cfg)
	return type(cfg) == "table" and cfg.enabled == true
end

-- the starter grant in coins (0 = none)
function B.starterCoins(cfg)
	if not B.enabled(cfg) then
		return 0
	end
	local n = math.floor(tonumber(cfg.starterCoins) or 0)
	return n > 0 and n or 0
end

-- try the grant at this login? lastLoginSaved = the character's last login before this one (0 = first login); retry = the
-- grant of its first login failed (beta.lua's mark on the character)
function B.dueAtLogin(cfg, lastLoginSaved, retry)
	if B.starterCoins(cfg) <= 0 then
		return false
	end
	if retry then
		return true
	end
	if cfg.firstLoginOnly ~= false and (tonumber(lastLoginSaved) or 0) > 0 then
		return false
	end
	return true
end

-- ---------------------------------------------------------------- beta testers (beta_tester.lua)
B.TESTERS = "chaos_beta_testers"

B.TESTERS_SCHEMA = "CREATE TABLE IF NOT EXISTS `chaos_beta_testers` (`account_id` int(11) NOT NULL, " ..
	"`first_at` bigint(20) NOT NULL DEFAULT 0, `player_id` int(11) NOT NULL DEFAULT 0, " ..
	"PRIMARY KEY (`account_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8"

-- "YYYY-MM-DD HH:MM" (server local time) -> unix time, nil when it is not that
function B.parseTime(text)
	local y, mo, d, h, mi = tostring(text or ""):match("^(%d%d%d%d)-(%d%d)-(%d%d) (%d%d):(%d%d)$")
	if not y then
		return nil
	end
	return ChaosTimezone.time({year = tonumber(y), month = tonumber(mo), day = tonumber(d), hour = tonumber(h), min = tonumber(mi), sec = 0})
end

-- is `now` inside one of the tester windows (both ends included)?
function B.inTesterWindow(cfg, now)
	local t = type(cfg) == "table" and cfg.tester
	if type(t) ~= "table" or type(t.windows) ~= "table" then
		return false
	end
	now = tonumber(now) or 0
	for _, w in ipairs(t.windows) do
		local from, to = B.parseTime(w.from), B.parseTime(w.to)
		if from and to and now >= from and now <= to then
			return true
		end
	end
	return false
end

-- the title of a recorded tester: nil while the beta is still on (the thank-you comes at launch) or when not recorded
function B.testerTitle(cfg, isTester)
	local t = type(cfg) == "table" and cfg.tester
	if B.enabled(cfg) or not isTester or type(t) ~= "table" or type(t.title) ~= "table" then
		return nil
	end
	return {key = t.title.key, text = t.title.text, color = t.title.color, at = 0}
end

local function id(n)
	n = math.floor(tonumber(n) or 0)
	return n > 0 and n or nil
end

-- the claim: makes the account's pending row if it has none (nil for a bad account)
function B.claimSql(accountId, playerId, coins, now)
	accountId = id(accountId)
	if not accountId then
		return nil
	end
	return string.format("INSERT IGNORE INTO `%s` (`account_id`, `kind`, `coins`, `player_id`, `granted_at`, `state`) " ..
		"VALUES (%d, '%s', %d, %d, %d, 'pending')", B.TABLE, accountId, B.KIND_STARTER, math.max(0, math.floor(tonumber(coins) or 0)),
		id(playerId) or 0, math.floor(tonumber(now) or 0))
end

-- records the account as a beta tester (once; the first login in a window wins)
function B.testerSql(accountId, playerId, now)
	accountId = id(accountId)
	if not accountId then
		return nil
	end
	return string.format("INSERT IGNORE INTO `%s` (`account_id`, `first_at`, `player_id`) VALUES (%d, %d, %d)",
		B.TESTERS, accountId, math.floor(tonumber(now) or 0), id(playerId) or 0)
end

-- the account's row. lock = the read after the credit: FOR UPDATE is never answered from the rows the login worker read
-- before (src-patch 0031), so it sees what the database holds now
function B.grantedSql(accountId, lock)
	accountId = id(accountId)
	if not accountId then
		return nil
	end
	return string.format("SELECT `coins`, `state`, `credit_ref` FROM `%s` WHERE `account_id` = %d LIMIT 1%s", B.TABLE, accountId,
		lock and " FOR UPDATE" or "")
end
B.GRANTED_COLUMNS = {{"coins", "n"}, {"state", "s"}, {"credit_ref", "s"}}

function B.isPending(row)
	return row ~= nil and row.state == "pending"
end

-- how a row reads in the admin panel (Beta coins: view)
function B.stateText(row)
	if not row then
		return "not granted"
	elseif row.state == "paid" then
		return "granted " .. row.coins
	elseif row.state == "pending" then
		return "owed " .. row.coins .. " (paid at the next login of the account)"
	end
	return "granted " .. row.coins .. " by an older version (the credit was not checked)"
end

return B
