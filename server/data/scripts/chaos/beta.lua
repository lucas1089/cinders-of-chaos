-- The beta switch (Chaos.beta, beta_config.lua): beta starter coins. While the beta is on, an account gets
-- Chaos.beta.starterCoins Chaos Coins once, at the first login of a new character, so testers can try the store.
-- A grant that failed is tried again at the next login of the account; the coins and the grant's state change in one
-- statement, so a crash or an unclear answer never gives them twice.
-- Pure logic: beta_core.lua (tests/beta_test.lua, beta_grant_test.lua, tools/beta_grant_db_test.py); overview: server/README.md "Beta starter coins".
-- Turn the switch off at launch (docs/LAUNCH.md); the wipe removes the coins (docs/BETA.md section 9).
-- Assumed engine API (TFS 1.4): Player:getLastLoginSaved, getAccountId, getGuid, sendTextMessage; db.query.
-- Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosBetaCore then
	dofile("data/scripts/chaos/beta_core.lua")
end

Chaos.beta = dofile("data/scripts/chaos/beta_config.lua")
local cfg = Chaos.beta
local B = ChaosBetaCore
ChaosBeta = ChaosBeta or {}
local Beta = ChaosBeta
-- after /reload scripts over an older version the constants have no betaRetry yet (chaos_constants.lua returns at once)
local RETRY = Chaos.storage.betaRetry or 7103420 -- 1 on a character whose first login could not give the coins

local function log(text)
	print("[Chaos beta] " .. text)
end

-- also in server/sql/chaos_beta.sql
db.query(B.SCHEMA)
db.query(B.MIGRATE)

local function grantRow(accountId, lock)
	local sql = B.grantedSql(accountId, lock)
	return sql and Chaos.select(sql, B.GRANTED_COLUMNS)[1]
end

-- the account's grant: true and the coins when this call gave them; false, "failed" when they are still owed; false when
-- there is nothing to give (beta off, the account had them). Every statement can run again, by anyone, at any time:
--   1. the pending row (INSERT IGNORE)   2. a balance row of 0 when the account has none
--   3. coins and state 'paid' in one statement, only while the row is pending
-- The answers of db.query are not trusted (an error can come after the write): the row read at the end decides. A
-- transaction would not do: the engine reconnects by itself, and what follows a lost BEGIN runs outside of it.
local attempts = 0
function Beta.grantStarter(player)
	local coins = B.starterCoins(cfg)
	if coins <= 0 or not player then
		return false
	end
	if not ChaosShop or not ChaosCoinBuckets then
		log("the store is not loaded: no starter coins")
		return false, "failed"
	end
	local accountId = player:getAccountId()
	local claim = B.claimSql(accountId, player:getGuid(), coins, os.time())
	if not claim then
		return false
	end
	local row = grantRow(accountId)
	if row and not B.isPending(row) then
		return false -- the account had its grant
	end
	attempts = attempts + 1
	local ref = string.format("%d-%d-%d", player:getGuid(), os.time(), attempts)
	local T = Chaos.tables.shopCoins
	db.query(claim)
	db.query(ChaosCoinBuckets.creditSql(T, accountId, 0, "earned"))
	db.query(ChaosCoinBuckets.claimCreditSql(T, B.TABLE, accountId, ref)) -- free starter coins are earned (O919)
	row = grantRow(accountId, true)
	if row and row.state == "paid" then
		if row.credit_ref == ref then
			log(string.format("account %d: %d starter coins (character %s)", accountId, row.coins, player:getName()))
			return true, row.coins
		end
		return false -- another login gave them meanwhile
	end
	if row and not B.isPending(row) then
		return false
	end
	log(string.format("account %d: the starter coins could not be given; tried again at its next login", accountId))
	return false, "failed"
end

-- the message to the player (later than the login lines)
function Beta.tell(pid, coins)
	local p = Player(pid)
	if p then
		p:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(p, "Beta: your account received %d Chaos Coins to try the store. They are beta test coins: they and everything bought with them are wiped at launch.", coins))
	end
end

local login = CreatureEvent("ChaosBetaLogin")
-- the grant runs at once (a character that logs out within the message delay keeps nothing pending); the message later.
-- Tried at a character's first login, at every login of a character whose first one failed (RETRY, saved with the
-- character's last login), and at any login of an account with a pending row.
function login.onLogin(player)
	if B.starterCoins(cfg) <= 0 then
		return true
	end
	local marked = player:getStorageValue(RETRY) == 1
	local row = grantRow(player:getAccountId())
	if B.isPending(row) or B.dueAtLogin(cfg, player:getLastLoginSaved(), marked) then
		local ok, given, info = pcall(Beta.grantStarter, player)
		if not ok then
			log(tostring(given))
		end
		if not ok or info == "failed" then
			player:setStorageValue(RETRY, 1)
			return true
		elseif given then
			addEvent(Beta.tell, cfg.delayMs or 3000, player:getId(), info)
		end
	end
	if marked then
		player:setStorageValue(RETRY, -1)
	end
	return true
end
login:type("login")
login:register()

return Beta
