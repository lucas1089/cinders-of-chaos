-- Run from the server/ folder: luajit tests/beta_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The beta switch (data/scripts/chaos/beta_core.lua, beta_config.lua): the starter coins are on only in the beta, due
-- at a character's first login, the claim SQL. Then beta.lua against a mocked engine with an in-memory table: the
-- first character of an account gets the coins once, a second character and a restart get nothing, beta off = nothing,
-- the message comes later in the player's language. Failures, crashes and races: tests/beta_grant_test.lua (simulated),
-- tools/beta_grant_db_test.py (a real MariaDB).
local checks, fails = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. tostring(what))
	end
end
local function eq(a, b, what)
	ok(a == b, (what or "check") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function readFile(path)
	local f = io.open(path, "r")
	if not f then
		return ""
	end
	local s = f:read("*a")
	f:close()
	return s
end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/beta_core.lua")
local B = ChaosBetaCore
local cfg = dofile("data/scripts/chaos/beta_config.lua")

-- ====================================================================== core and config
eq(cfg.enabled, true, "the beta is on for now (off at launch)")
eq(cfg.starterCoins, 500, "500 starter coins")
eq(B.TABLE, Chaos.tables.betaGrants, "table name in chaos_constants.lua")
eq(B.starterCoins(cfg), 500, "starter coins")
eq(B.starterCoins({enabled = false, starterCoins = 500}), 0, "beta off: none")
eq(B.starterCoins({enabled = true, starterCoins = 0}), 0, "zero: none")
eq(B.starterCoins({enabled = true, starterCoins = -5}), 0, "negative: none")
eq(B.starterCoins(nil), 0, "no config")
ok(B.dueAtLogin(cfg, 0), "first login: due")
ok(not B.dueAtLogin(cfg, 1700000000), "later login: not due")
ok(B.dueAtLogin({enabled = true, starterCoins = 10, firstLoginOnly = false}, 1700000000), "any login when firstLoginOnly is off")
ok(not B.dueAtLogin({enabled = false, starterCoins = 500}, 0), "beta off: not due")
ok(B.dueAtLogin(cfg, 1700000000, true), "later login of a character whose first grant failed: due")
ok(not B.dueAtLogin({enabled = false, starterCoins = 500}, 0, true), "beta off: a failed grant is not due either")
eq(B.claimSql(7, 12, 500, 99),
	"INSERT IGNORE INTO `chaos_beta_grants` (`account_id`, `kind`, `coins`, `player_id`, `granted_at`, `state`) VALUES (7, 'starter', 500, 12, 99, 'pending')",
	"claim sql")
eq(B.claimSql(0, 12, 500, 99), nil, "no account")
eq(B.claimSql("7 OR 1=1", 12, 500, 99), nil, "not a number")
eq(B.grantedSql(7), "SELECT `coins`, `state`, `credit_ref` FROM `chaos_beta_grants` WHERE `account_id` = 7 LIMIT 1", "granted sql")
eq(B.grantedSql(7, true), B.grantedSql(7) .. " FOR UPDATE", "granted sql after the credit")
ok(B.isPending({state = "pending"}), "pending row")
ok(not B.isPending({state = "paid"}) and not B.isPending({state = "legacy"}) and not B.isPending(nil), "paid, old and no row: not pending")
eq(B.stateText(nil), "not granted", "panel: no row")
eq(B.stateText({state = "paid", coins = 500}), "granted 500", "panel: paid")
ok(B.stateText({state = "pending", coins = 500}):find("owed 500", 1, true), "panel: pending")
ok(B.stateText({state = "legacy", coins = 5000}):find("older version", 1, true), "panel: an old row says so")

-- the SQL file has the same table as the engine's CREATE
local sql = readFile("sql/chaos_beta.sql")
ok(sql:find("CREATE TABLE IF NOT EXISTS `chaos_beta_grants`", 1, true) ~= nil, "sql file")
ok(sql:find("PRIMARY KEY (`account_id`)", 1, true) ~= nil and B.SCHEMA:find("PRIMARY KEY (`account_id`)", 1, true) ~= nil,
	"one row per account")
for _, col in ipairs({"`state` varchar(8) NOT NULL DEFAULT 'legacy'", "`credit_ref` varchar(48) NOT NULL DEFAULT ''"}) do
	ok(B.SCHEMA:find(col, 1, true) and B.MIGRATE:find("ADD COLUMN IF NOT EXISTS " .. col, 1, true), "beta.lua: " .. col)
	ok(sql:find("  " .. col, 1, true) and sql:find("ADD COLUMN IF NOT EXISTS " .. col, 1, true), "sql file: " .. col)
end
-- the credit: coins and state in one statement, only for a pending row
dofile("data/scripts/chaos/coin_buckets_core.lua")
eq(ChaosCoinBuckets.claimCreditSql("c", "g", 7, "1-2-3'"), "UPDATE `c` JOIN `g` ON `g`.`account_id` = `c`.`account_id` SET " ..
	"`c`.`pass` = LEAST(`c`.`pass`, GREATEST(0, `c`.`coins` - LEAST(`c`.`bought`, `c`.`coins`))), " ..
	"`c`.`bought` = LEAST(`c`.`bought`, `c`.`coins`), `c`.`coins` = `c`.`coins` + `g`.`coins`, `g`.`state` = 'paid', " ..
	"`g`.`credit_ref` = '1-2-3' WHERE `g`.`account_id` = 7 AND `g`.`state` = 'pending'", "credit sql")
-- the pt-BR text exists
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
local key = readFile("data/scripts/chaos/beta.lua"):match('Chaos%.t%(p, "([^"]+)"')
ok(key ~= nil and pt[key] ~= nil, "pt-BR message")

-- ====================================================================== engine
local Mock = dofile("tests/fixtures/coin_sql_mock.lua")
local grants, bank = {}, {coins = {}}
local coins = bank.coins
local cursor, nextId = {}, 0
db = {
	escapeString = function(s) return "'" .. tostring(s) .. "'" end,
	query = function(q)
		if q:find("CREATE TABLE", 1, true) or q:find("ALTER TABLE", 1, true) then
			return true
		end
		local acc, kind, n, pid, at, state = q:match("^INSERT IGNORE INTO `chaos_beta_grants` .* VALUES %((%d+), '(%a+)', (%d+), (%d+), (%d+), '(%a+)'%)$")
		if acc then
			acc = tonumber(acc)
			grants[acc] = grants[acc] or {kind = kind, coins = tonumber(n), player = tonumber(pid), at = tonumber(at), state = state, credit_ref = ""}
			return true
		end
		local ref, paid = q:match("^UPDATE `chaos_shop_coins` JOIN `chaos_beta_grants` .*`credit_ref` = '([^']*)' WHERE `chaos_beta_grants`%.`account_id` = (%d+) " ..
			"AND `chaos_beta_grants`%.`state` = 'pending'$")
		if ref then
			local g = grants[tonumber(paid)]
			if g and g.state == "pending" and coins[tonumber(paid)] then
				coins[tonumber(paid)] = coins[tonumber(paid)] + g.coins
				g.state, g.credit_ref = "paid", ref
			end
			return true
		end
		if Mock.apply(bank, q) then
			return true
		end
		error("unexpected query " .. q)
	end,
	storeQuery = function(q)
		local acc = q:match("FROM `chaos_beta_grants` WHERE `account_id` = (%d+)")
		if not acc then
			error("unexpected query " .. q)
		end
		local row = grants[tonumber(acc)]
		if not row then
			return false
		end
		nextId = nextId + 1
		cursor[nextId] = {rows = {row}, i = 1}
		return nextId
	end
}
result = {
	getNumber = function(id, col) return tonumber(cursor[id].rows[cursor[id].i][col]) or 0 end,
	getString = function(id, col) return tostring(cursor[id].rows[cursor[id].i][col] or "") end,
	next = function(id) cursor[id].i = cursor[id].i + 1; return cursor[id].rows[cursor[id].i] ~= nil end,
	free = function(id) cursor[id] = nil end
}
ChaosShop = {} -- the store is loaded
MESSAGE_EVENT_ADVANCE = 19
local events, timers = {}, {}
function CreatureEvent(name)
	local o = {name = name}
	function o:type(t) o.t = t end
	function o:register() events[name] = o end
	return o
end
function addEvent(fn, ms, ...)
	timers[#timers + 1] = {fn = fn, ms = ms, args = {...}}
end
local players = {}
local function newPlayer(id, account, lastLogin, lang)
	local p = {id = id, account = account, last = lastLogin or 0, msgs = {}, storage = {}}
	function p:getId() return self.id end
	function p:getGuid() return self.id - 1000 end
	function p:getName() return "Tester" .. self.id end
	function p:getAccountId() return self.account end
	function p:getLastLoginSaved() return self.last end
	function p:getStorageValue(k) return self.storage[k] or -1 end
	function p:setStorageValue(k, v) self.storage[k] = v end
	function p:sendTextMessage(kind, text) self.msgs[#self.msgs + 1] = {kind, text} end
	players[id] = p
	if lang then
		Chaos.setLang(p, lang)
	end
	return p
end
function Player(id) return players[id] end
local function runTimers()
	local t = timers
	timers = {}
	local unpackArgs = table.unpack or unpack
	for _, e in ipairs(t) do e.fn(unpackArgs(e.args)) end
end
local function login(p)
	return events.ChaosBetaLogin.onLogin(p)
end
local realPrint = print
print = function() end -- the engine's log lines

dofile("data/scripts/chaos/beta.lua")
ok(events.ChaosBetaLogin ~= nil and events.ChaosBetaLogin.t == "login", "login event")
eq(Chaos.beta.enabled, true, "Chaos.beta is the switch")
eq(Chaos.beta.starterCoins, 500, "Chaos.beta.starterCoins")

-- the first character of account 7: 500 coins and the message, later
local first = newPlayer(1001, 7, 0)
ok(login(first), "login allowed")
eq(coins[7], 500, "first character: 500 coins to the account")
eq(grants[7] and grants[7].coins, 500, "grant recorded")
eq(grants[7] and grants[7].player, 1, "with the character")
eq(#first.msgs, 0, "message not yet")
eq(#timers, 1, "message later")
eq(timers[1].ms, cfg.delayMs, "after the delay")
runTimers()
eq(#first.msgs, 1, "one message")
eq(first.msgs[1][1], MESSAGE_EVENT_ADVANCE, "a visible message")
ok(first.msgs[1][2]:find("500 Chaos Coins", 1, true) and first.msgs[1][2]:find("wiped at launch", 1, true), "English text")

-- the same character again: no first login, nothing
first.last = 1700000000
login(first)
runTimers()
eq(coins[7], 500, "relog: no more coins")
eq(#first.msgs, 1, "relog: no message")

-- a second (new) character of the same account: no grant (alts cannot farm)
local alt = newPlayer(1002, 7, 0)
login(alt)
runTimers()
eq(coins[7], 500, "second character: no more coins")
eq(#alt.msgs, 0, "second character: no message")

-- a restart: the module loads again, the grants table stays
ChaosBeta = nil
dofile("data/scripts/chaos/beta.lua")
local alt2 = newPlayer(1003, 7, 0)
login(alt2)
runTimers()
eq(coins[7], 500, "after a restart: still once")
ok(not ChaosBeta.grantStarter(alt2), "direct call: already granted")
eq(coins[7], 500, "direct call gave nothing")

-- another account, a pt-BR player
local br = newPlayer(1004, 8, 0, "pt-BR")
login(br)
runTimers()
eq(coins[8], 500, "second account: its own grant")
ok(br.msgs[1] and br.msgs[1][2]:find("moedas de teste do beta", 1, true), "pt-BR message")

-- a character made before the beta switch: its login is not first, so nothing; the account gets it with a new one
local old = newPlayer(1005, 9, 1690000000)
login(old)
eq(coins[9], nil, "old character: nothing")
eq(grants[9], nil, "old character: no grant row")
login(newPlayer(1006, 9, 0))
eq(coins[9], 500, "new character of that account: the grant")

-- beta off: nothing at all
Chaos.beta.enabled = false
local off = newPlayer(1007, 10, 0)
login(off)
runTimers()
eq(coins[10], nil, "beta off: no coins")
eq(grants[10], nil, "beta off: no grant row")
eq(#off.msgs, 0, "beta off: no message")
Chaos.beta.enabled = true

-- the store not loaded: nothing recorded, so the grant comes later, to the same character too
local saved = ChaosShop
ChaosShop = nil
local early = newPlayer(1008, 11, 0)
login(early)
eq(grants[11], nil, "no store: no grant row")
eq(early:getStorageValue(Chaos.storage.betaRetry), 1, "no store: the character is marked")
ChaosShop = saved
early.last = 1700000000
login(early)
eq(coins[11], 500, "store back: the grant at the next login")
eq(early:getStorageValue(Chaos.storage.betaRetry), -1, "and the mark is gone")

print = realPrint
print(string.format("beta_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
