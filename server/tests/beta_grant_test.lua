-- Run from the server/ folder: luajit tests/beta_grant_test.lua (CI runs it with LuaJIT and Lua 5.3).
-- The beta starter coins never go missing and are never given twice (beta.lua). The real beta.lua, coin_buckets_core.lua and
-- the admin panel's beta_give run on a SIMULATED database (two tables in memory); the real MariaDB run of the same code is
-- server/tools/beta_grant_db_test.py. Every statement of a login is hit in turn by every fault:
--   fail          the statement is refused, nothing is written, db.query answers false
--   lost          the statement is written, but db.query answers false (an ambiguous answer)
--   crash_before  the server dies before the statement: nothing of the character is saved
--   crash_after   the server dies right after it
--   another login of the account, or the admin panel, runs between two statements
-- After each: a later login pays, the account has the coins exactly once, the line is shown only by the login that paid.
-- Then the same scenarios run on copies of the code with one guard taken out each: they must fail (MUTANTS below).
local realPrint, realDofile = print, dofile
local checks, fails = 0, 0
local unpackArgs = table.unpack or unpack
local compile = loadstring or load

local function readFile(path)
	local f = assert(io.open(path, "r"))
	local s = f:read("*a")
	f:close()
	return s
end

realDofile("data/scripts/chaos/chaos_constants.lua")
local Mock = realDofile("tests/fixtures/coin_sql_mock.lua")

-- ====================================================================== the simulated world
local W -- the world: grants, coins (what the disk holds), the fault, the statement counter
local mutate -- {file, from, to} of a mutant, nil for the real code

function dofile(path)
	if mutate and path:sub(-#mutate.file) == mutate.file then
		local src = readFile(path)
		local a, b = src:find(mutate.from, 1, true)
		assert(a, "the mutant's text is not in " .. mutate.file .. ": " .. mutate.from)
		return assert(compile(src:sub(1, a - 1) .. mutate.to .. src:sub(b + 1)))()
	end
	return realDofile(path)
end

local cursors, nextCursor = {}, 0

-- a write on the two tables; W.changed = ROW_COUNT()
local function apply(q)
	if q:find("^CREATE TABLE") or q:find("^ALTER TABLE") then
		return true
	end
	if q:find("^INSERT IGNORE INTO `chaos_beta_grants`") then
		local cols, vals = q:match("%((.-)%) VALUES %((.-)%)$")
		local names, row, i = {}, {state = "legacy", credit_ref = ""}, 0
		for c in cols:gmatch("`([%w_]+)`") do names[#names + 1] = c end
		for v in vals:gmatch("[^,%s]+") do
			i = i + 1
			row[names[i]] = tonumber(v) or v:match("^'(.*)'$")
		end
		W.changed = W.grants[row.account_id] and 0 or 1
		W.grants[row.account_id] = W.grants[row.account_id] or row
		return true
	end
	if q:find("^UPDATE `chaos_shop_coins` JOIN `chaos_beta_grants`") then -- coins and state in one statement
		local acc = tonumber(q:match("WHERE `chaos_beta_grants`%.`account_id` = (%d+)"))
		local row, ref = W.grants[acc], q:match("`credit_ref` = '([^']*)'")
		W.changed = 0
		local where = q:match(" WHERE .*$")
		if row and W.bank.coins[acc] and (not where:find("'pending'", 1, true) or row.state == "pending") then
			W.bank.coins[acc] = W.bank.coins[acc] + row.coins
			row.state, row.credit_ref = "paid", ref
			W.changed = 2
		end
		return true
	end
	if Mock.apply(W.bank, q) then
		W.changed = W.bank.rowCount
		return true
	end
	error("unexpected query " .. q)
end

local function rowsOf(q)
	if q:find("ROW_COUNT()", 1, true) then
		return {{n = W.changed}}
	end
	local acc = tonumber(q:match("FROM `chaos_beta_grants` WHERE `account_id` = (%d+)"))
	if acc then
		return {W.grants[acc]}
	end
	acc = tonumber(q:match("^SELECT `coins` FROM `chaos_shop_coins` WHERE `account_id` = (%d+)"))
	if acc then
		return {W.bank.coins[acc] and {coins = W.bank.coins[acc]} or nil}
	end
	error("unexpected query " .. q)
end

-- runs one statement with the fault of the world, if it is this statement's turn
local function statement(q, run, refused)
	if W.dead then
		error("CRASH")
	end
	if q:find("^CREATE TABLE") or q:find("^ALTER TABLE") then
		return run(q)
	end
	W.count = W.count + 1
	local f = W.fault
	if not f or f.at ~= W.count then
		return run(q)
	end
	W.fault = nil
	if f.kind == "fail" then
		return refused
	elseif f.kind == "lost" then
		run(q)
		return refused
	elseif f.kind == "crash_before" then
		W.dead = true
		error("CRASH")
	elseif f.kind == "crash_after" then
		run(q)
		W.dead = true
		error("CRASH")
	end
	f.run()
	return run(q)
end

db = {
	escapeString = function(s) return "'" .. tostring(s) .. "'" end,
	query = function(q) return statement(q, apply, false) end,
	storeQuery = function(q)
		return statement(q, function()
			local rows = rowsOf(q)
			if #rows == 0 then
				return false -- the engine answers false for an empty result too
			end
			nextCursor = nextCursor + 1
			cursors[nextCursor] = {rows = rows, i = 1}
			return nextCursor
		end, false)
	end
}
result = {
	getNumber = function(id, col) return tonumber(cursors[id].rows[cursors[id].i][col]) or 0 end,
	getString = function(id, col) return tostring(cursors[id].rows[cursors[id].i][col] or "") end,
	next = function(id) cursors[id].i = cursors[id].i + 1; return cursors[id].rows[cursors[id].i] ~= nil end,
	free = function(id) cursors[id] = nil end
}

MESSAGE_EVENT_ADVANCE = 19
local events, timers, online = {}, {}, {}
function CreatureEvent(name)
	local o = {}
	function o:type() end
	function o:register() events[name] = o end
	return o
end
function addEvent(fn, _, ...) timers[#timers + 1] = {fn = fn, args = {...}} end
function Player(id) return online[id] end
ChaosAdmin = {
	system = function(name, fn) local s = _G[name]; return s and s[fn] and s or nil, name .. " is missing" end,
	targetOnline = function(_, p) return p end,
	targetAny = function(_, p) return {name = p:getName(), account = p:getAccountId(), player = p} end
}

-- the server starts: every script is loaded again, only the database and the saved characters stay
local function boot()
	W.dead, timers, online = false, {}, {}
	ChaosBeta, ChaosBetaCore, ChaosCoinBuckets, ChaosAdminPending = nil, nil, nil, nil
	dofile("data/scripts/chaos/coin_buckets_core.lua")
	-- the credit door as shop.lua has it: the answer of db.query
	ChaosShop = {
		addCoins = function(acc, n, bucket) return db.query(ChaosCoinBuckets.creditSql("chaos_shop_coins", acc, n, bucket)) end,
		getCoins = function(acc) return W.bank.coins[acc] or 0 end
	}
	dofile("data/scripts/chaos/beta.lua")
	dofile("data/scripts/chaos/admin/actions_chaos_currency.lua")
end

local function world()
	W = {grants = {}, bank = {coins = {}, bought = {}, pass = {}, rolled = {}}, count = 0, changed = 0}
	boot()
end

local guids = 0
local function character(account, last)
	guids = guids + 1
	return {guid = guids, account = account, last = last or 0, storage = {}, msgs = 0}
end

local function enter(c)
	local live = {storage = {}}
	for k, v in pairs(c.storage) do live.storage[k] = v end
	function live:getId() return 1000 + c.guid end
	function live:getGuid() return c.guid end
	function live:getName() return "Tester" .. c.guid end
	function live:getAccountId() return c.account end
	function live:getLastLoginSaved() return c.last end
	function live:getStorageValue(k) return self.storage[k] or -1 end
	function live:setStorageValue(k, v) self.storage[k] = v ~= -1 and v or nil end
	function live:sendTextMessage() c.msgs = c.msgs + 1 end
	online[live:getId()] = live
	return live
end

local function runTimers()
	local t = timers
	timers = {}
	for _, e in ipairs(t) do e.fn(unpackArgs(e.args)) end
end

-- a whole login; the character is saved with its last login (one transaction in the engine) unless the server died
local function login(c)
	local live = enter(c)
	events.ChaosBetaLogin.onLogin(live)
	if W.dead then
		return
	end
	runTimers()
	c.last, c.storage = 1800000000, live.storage
end

local function panelGive(c)
	local p = enter(c)
	local given = ChaosAdminPending["chaos_currency.beta_give"].handler(p, {player = p})
	runTimers()
	return given
end

-- ====================================================================== the scenarios
local FAULTS = {"fail", "lost", "crash_before", "crash_after"}

-- how many statements a login of a new account makes
local function statementsOf(first)
	world()
	W.count = 0
	first()
	return W.count
end

-- runs every scenario; bad(what) is called for each broken promise
local function scenarios(bad)
	local function want(cond, what)
		checks = checks + 1
		if not cond then
			bad(what)
		end
	end
	local function coins(acc) return W.bank.coins[acc] or 0 end
	-- one login, watched: the line comes only from a login that raised the balance
	local function watched(c, what, act)
		local before, msgs = coins(c.account), c.msgs
		local ok, err = pcall(act or login, c)
		want(ok or tostring(err):find("CRASH", 1, true), what .. ": no script error: " .. tostring(err))
		local shown = c.msgs - msgs
		want(shown == 0 or (shown == 1 and coins(c.account) > before), what .. ": the line only with a credit")
		return shown
	end

	-- the normal case: 500 coins and one line; the relog, a new character and the panel give nothing more
	world()
	local a, alt = character(7), character(7)
	want(watched(a, "normal") == 1 and coins(7) == 500, "normal: 500 coins and the line")
	want(watched(a, "relog") == 0 and watched(alt, "second character") == 0, "normal: no second line")
	want(not panelGive(alt), "normal: the panel gives nothing more")
	want(coins(7) == 500, "normal: once")
	-- a character from before the switch still gets nothing by itself, its account does with a new one
	local old = character(8, 1690000000)
	want(watched(old, "old character") == 0 and coins(8) == 0 and W.grants[8] == nil, "old character: nothing")
	want(watched(character(8), "new one of it") == 1 and coins(8) == 500, "old character's account: with a new one")

	-- every fault at every statement of the first login, then the same character again, then a new one
	local n = statementsOf(function() login(character(1)) end)
	want(n > 0, "a login makes statements")
	for at = 1, n do
		for _, kind in ipairs(FAULTS) do
			local what = string.format("%s at statement %d", kind, at)
			world()
			local c = character(1)
			W.fault = {at = at, kind = kind}
			local lines = watched(c, what)
			if W.dead then
				boot()
			end
			W.fault = nil
			lines = lines + watched(c, what .. ", next login")
			want(coins(1) == 500, what .. ": paid by the next login of the character: " .. coins(1))
			lines = lines + watched(c, what .. ", relog") + watched(character(1), what .. ", new character")
			want(coins(1) == 500, what .. ": never twice: " .. coins(1))
			want(lines <= 1, what .. ": at most one line: " .. lines)
		end
	end

	-- the same fault on every write of a login (the database takes no write for a while): still paid later
	world()
	local c, realQuery = character(1), db.query
	db.query = function() return false end
	local lines = watched(c, "no write works") + watched(c, "no write works, again")
	db.query = realQuery
	want(lines == 0 and coins(1) == 0, "no write works: no coins, no line")
	boot()
	want(watched(c, "writes work again") == 1 and coins(1) == 500, "writes work again: the coins and the line")

	-- a credit that failed after the account's row was made: any character of the account gets it, an old one too
	for at = 1, n do
		world()
		W.fault = {at = at, kind = "crash_before"}
		pcall(login, character(1))
		boot()
		if W.grants[1] and coins(1) == 0 then
			watched(character(1, 1690000000), "an old character of the account")
			want(coins(1) == 500, "crash before statement " .. at .. ": an old character of the account gets the coins")
		end
	end

	-- two characters of the account, and the login against the panel: the other runs whole between two statements
	local pn = statementsOf(function() panelGive(character(1)) end)
	for _, r in ipairs({{"login / login", login, login, n}, {"login / panel", login, panelGive, n},
			{"panel / login", panelGive, login, pn}, {"panel / panel", panelGive, panelGive, pn}}) do
		for at = 1, r[4] do
			world()
			local x, y = character(1), character(1)
			W.fault = {at = at, kind = "other", run = function() r[3](y) end}
			local ok, err = pcall(r[2], x)
			local what = string.format("%s at statement %d", r[1], at)
			want(ok, what .. ": no script error: " .. tostring(err))
			want(coins(1) == 500, what .. ": once: " .. coins(1))
			want(x.msgs + y.msgs == 1, what .. ": one line: " .. (x.msgs + y.msgs))
		end
	end

	-- a row from before the states: never paid by itself, whatever the balance says; no line, also when a read fails
	for _, balance in ipairs({false, 0, 5000}) do
		for at = 0, n do
			world()
			W.grants[1] = {account_id = 1, kind = "starter", coins = 5000, player_id = 1, granted_at = 1, state = "legacy", credit_ref = ""}
			W.bank.coins[1] = balance or nil
			W.fault = at > 0 and {at = at, kind = "fail"} or nil
			local what = "old row, balance " .. tostring(balance) .. ", refused statement " .. at
			local shown = watched(character(1), what) + watched(character(1, 1690000000), what .. ", old character")
			want(shown == 0 and coins(1) == (balance or 0), what .. ": nothing: " .. coins(1))
			want(not panelGive(character(1)) and coins(1) == (balance or 0), what .. ": the panel gives nothing")
			want(W.grants[1].state == "legacy", what .. ": still marked as old")
		end
	end
end

print = function() end -- the engine's log lines
scenarios(function(what)
	fails = fails + 1
	realPrint("FAIL " .. what)
end)

-- ====================================================================== the guards: each one taken out must break a scenario
local MUTANTS = {
	{name = "the credit does not ask for a pending row", file = "coin_buckets_core.lua", from = " AND `%s`.`state` = 'pending'\"", to = "\""},
	{name = "the answer does not ask whose credit it was", file = "beta.lua", from = "row.credit_ref == ref", to = "true"},
	{name = "a failed grant leaves no mark on the character", file = "beta.lua", from = "player:setStorageValue(RETRY, 1)", to = ""},
	{name = "a pending row is not looked for at a later login", file = "beta.lua", from = "B.isPending(row) or ", to = ""}
}
for _, m in ipairs(MUTANTS) do
	mutate = m
	local broken = 0
	local kept = checks
	local ok, err = pcall(scenarios, function() broken = broken + 1 end)
	checks = kept + 1
	mutate = nil
	if not ok then
		fails = fails + 1
		realPrint("FAIL mutant '" .. m.name .. "' did not run: " .. tostring(err))
	elseif broken == 0 then
		fails = fails + 1
		realPrint("FAIL mutant '" .. m.name .. "': no scenario noticed")
	else
		realPrint(string.format("mutant '%s': %d broken promises, as it must", m.name, broken))
	end
end

print = realPrint
print(string.format("beta_grant_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
