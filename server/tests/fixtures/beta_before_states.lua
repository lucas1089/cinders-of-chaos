-- A running server with the beta starter coins of before the states (beta.lua, beta_core.lua and coin_buckets_core.lua as on
-- main until 2026-12-22): loading this file leaves in memory what that code left, and makes its table. For the tests of
-- /reload scripts over it (tests/beta_grant_test.lua, tools/beta_grant_db_test.py). The functions the fix changed are the
-- old text; what the fix added is taken out again: B.MIGRATE, B.GRANTED_COLUMNS, B.isPending, B.stateText,
-- ChaosCoinBuckets.claimCreditSql and the storage key Chaos.storage.betaRetry.
-- Returns the files /reload scripts then loads, in the engine's order (sorted by path; of data/scripts/chaos, only those
-- the grant uses). chaos_constants.lua returns at once: Chaos exists.
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/beta_core.lua")
dofile("data/scripts/chaos/coin_buckets_core.lua")
Chaos.storage.betaRetry = nil
ChaosCoinBuckets.claimCreditSql = nil
local B = ChaosBetaCore
B.MIGRATE, B.GRANTED_COLUMNS, B.isPending, B.stateText = nil, nil, nil, nil

B.SCHEMA = "CREATE TABLE IF NOT EXISTS `chaos_beta_grants` (`account_id` int(11) NOT NULL, " ..
	"`kind` varchar(16) NOT NULL DEFAULT 'starter', `coins` int(11) NOT NULL DEFAULT 0, " ..
	"`player_id` int(11) NOT NULL DEFAULT 0, `granted_at` bigint(20) NOT NULL DEFAULT 0, " ..
	"PRIMARY KEY (`account_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8"

function B.dueAtLogin(cfg, lastLoginSaved)
	if B.starterCoins(cfg) <= 0 then
		return false
	end
	if cfg.firstLoginOnly ~= false and (tonumber(lastLoginSaved) or 0) > 0 then
		return false
	end
	return true
end

local function id(n)
	n = math.floor(tonumber(n) or 0)
	return n > 0 and n or nil
end

function B.claimSql(accountId, playerId, coins, now)
	accountId = id(accountId)
	if not accountId then
		return nil
	end
	return string.format("INSERT IGNORE INTO `%s` (`account_id`, `kind`, `coins`, `player_id`, `granted_at`) " ..
		"VALUES (%d, '%s', %d, %d, %d)", B.TABLE, accountId, B.KIND_STARTER, math.max(0, math.floor(tonumber(coins) or 0)),
		id(playerId) or 0, math.floor(tonumber(now) or 0))
end

function B.grantedSql(accountId)
	accountId = id(accountId)
	if not accountId then
		return nil
	end
	return string.format("SELECT `coins` FROM `%s` WHERE `account_id` = %d LIMIT 1", B.TABLE, accountId)
end

function B.claimed(rowCount)
	return tonumber(rowCount) == 1
end

-- ---------------------------------------------------------------- beta.lua
Chaos.beta = dofile("data/scripts/chaos/beta_config.lua")
local cfg = Chaos.beta
ChaosBeta = {}
local Beta = ChaosBeta

local function log(text)
	print("[Chaos beta] " .. text)
end

db.query(B.SCHEMA)

function Beta.grantStarter(player)
	local coins = B.starterCoins(cfg)
	if coins <= 0 or not player then
		return false
	end
	if not ChaosShop or not ChaosShop.addCoins then
		log("the store is not loaded: no starter coins")
		return false
	end
	local accountId = player:getAccountId()
	local sql = B.claimSql(accountId, player:getGuid(), coins, os.time())
	if not sql or not db.query(sql) then
		return false
	end
	local r = Chaos.select("SELECT ROW_COUNT() AS `n`", {{"n", "n"}})[1]
	if not B.claimed(r and r.n) then
		return false -- the account had its grant
	end
	ChaosShop.addCoins(accountId, coins, "earned") -- free starter coins are earned (O919)
	log(string.format("account %d: %d starter coins (character %s)", accountId, coins, player:getName()))
	return true
end

function Beta.tell(pid, coins)
	local p = Player(pid)
	if p then
		p:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(p, "Beta: your account received %d Chaos Coins to try the store. They are beta test coins: they and everything bought with them are wiped at launch.", coins))
	end
end

local login = CreatureEvent("ChaosBetaLogin")
function login.onLogin(player)
	if B.dueAtLogin(cfg, player:getLastLoginSaved()) then
		local ok, given = pcall(Beta.grantStarter, player)
		if not ok then
			log(tostring(given))
		elseif given then
			addEvent(Beta.tell, cfg.delayMs or 3000, player:getId(), B.starterCoins(cfg))
		end
	end
	return true
end
login:type("login")
login:register()

return {"admin/actions_chaos_currency.lua", "beta.lua", "beta_config.lua", "beta_core.lua", "chaos_constants.lua",
	"coin_buckets_core.lua"}
