-- Currency merge, the pure rules (O871; numbers: currency_merge_config.lua, engine: currency_merge.lua, tests:
-- server/tests/currency_merge_test.lua, overview: server/README.md "Endgame atlas and currencies (O871)"). No engine calls.
--   M.row(cfg, key)                 -> the merge row when it is live (cfg.enabled and row.enabled), else nil
--   M.convert(amount, rate, up)     -> whole tokens an old balance becomes (rounded down, or up with `up`; never negative)
--   M.price(cfg, key, old)          -> the price in the new currency (rate x old, rounded up; the old price when not live)
--   M.source(row)                   -> where the old balance lives: a per character column, a player storage or an account column
--   M.validate(cfg)                 -> list of problems
--   M.steps(cfg, row, tables, now)  -> the migration of one row as SQL steps {stage, sql}, in order
-- The migration is one-time and idempotent: every step is one statement that only touches rows of the step before it, so a
-- crash between two steps stops at a known state and the next startup goes on from there without paying twice:
--   create  the bookkeeping table (CREATE TABLE IF NOT EXISTS)
--   note    INSERT IGNORE one row per character with an old balance: old amount, new amount, state 0 (the key stops a second
--           migration of the kind)
--   rows    a Conquest balance row for each of them (INSERT IGNORE, balance 0)
--   credit  one multi-table UPDATE: the tokens added and the row set to state 1, only rows in state 0
--   log     the Conquest log line, only rows in state 1 that have no such line yet
--   clear   one multi-table UPDATE: the old balance lowered by the amount moved and the row set to state 2, only rows in state 1
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.
ChaosCurrencyMergeCore = ChaosCurrencyMergeCore or {}
local M = ChaosCurrencyMergeCore

local floor, ceil = math.floor, math.ceil

M.STATES = {noted = 0, credited = 1, cleared = 2}
M.STAGES = {"create", "note", "rows", "credit", "log", "clear"}

local function num(v)
	v = tonumber(v)
	if v == nil or v ~= v or v == math.huge or v == -math.huge then
		return nil
	end
	return v
end

local function ident(s)
	return type(s) == "string" and s:match("^[%w_]+$") ~= nil
end

function M.row(cfg, key)
	if type(cfg) ~= "table" or not cfg.enabled then
		return nil
	end
	for _, r in ipairs(cfg.merges or {}) do
		if r.key == key then
			return r.enabled and r or nil
		end
	end
	return nil
end

function M.convert(amount, rate, up)
	amount, rate = num(amount), num(rate)
	if not amount or not rate or amount <= 0 or rate <= 0 then
		return 0
	end
	-- a small epsilon so 0.3 x 10 is 3, not 2.9999
	if up then
		return ceil(amount * rate - 1e-9)
	end
	return floor(amount * rate + 1e-9)
end

function M.price(cfg, key, old)
	old = num(old) or 0
	local r = M.row(cfg, key)
	if not r then
		return old
	end
	return ceil(old * r.rate - 1e-9)
end

-- where a merge's old balance lives, from row.from (nil when the form is not one of the three):
--   column   {table, id, column}         one row per character (the raid's marks)
--   storage  {storage = key}             the engine's player_storage row of that key (the Trial Tokens); read at startup, before
--                                        anyone logs in, so no character holds a cached value
--   account  {table, account, column}    one row per account (the Candlemarks): it goes to the account's highest level
--                                        character that is not being deleted (then the lowest id)
-- -> {kind, table, column, id, key, account}
M.STORAGE_MIN, M.STORAGE_MAX = 7100000, 7127999
function M.source(row)
	local f = type(row) == "table" and row.from
	if type(f) ~= "table" then
		return nil
	end
	if f.storage ~= nil then
		local key = num(f.storage)
		if not key or key ~= floor(key) or key < M.STORAGE_MIN or key > M.STORAGE_MAX then
			return nil
		end
		return {kind = "storage", table = "player_storage", id = "player_id", column = "value", key = key}
	end
	if f.account ~= nil then
		if ident(f.table) and ident(f.account) and ident(f.column) then
			return {kind = "account", table = f.table, account = f.account, column = f.column}
		end
		return nil
	end
	if ident(f.table) and ident(f.id) and ident(f.column) then
		return {kind = "column", table = f.table, id = f.id, column = f.column}
	end
	return nil
end

function M.validate(cfg)
	local p = {}
	if type(cfg) ~= "table" then
		return {"no config"}
	end
	if not ident(cfg.table) then
		p[#p + 1] = "table: a plain table name"
	end
	local keys = {}
	for i, r in ipairs(cfg.merges or {}) do
		local w = "merge " .. tostring(r.key or i)
		if not ident(r.key) or #r.key > 32 then
			p[#p + 1] = w .. ": key (letters, digits, _; at most 32)"
		elseif keys[r.key] then
			p[#p + 1] = w .. ": key used twice"
		end
		keys[r.key or ""] = true
		if r.into ~= "conquest" then
			p[#p + 1] = w .. ": into must be conquest (the one earned currency)"
		end
		local rate = num(r.rate)
		if not rate or rate <= 0 or rate > 1000 then
			p[#p + 1] = w .. ": rate 0..1000"
		end
		if r.round ~= nil and r.round ~= "up" then
			p[#p + 1] = w .. ": round is nil (down) or \"up\""
		end
		if type(r.from) ~= "table" then
			p[#p + 1] = w .. ": from"
		end
		if r.enabled then
			if r.phase ~= 1 and r.phase ~= 2 and r.phase ~= 4 then
				p[#p + 1] = w .. ": only a phase 1, 2 or 4 merge is live (the others are the plan)"
			end
			if r.ownerDecision then
				p[#p + 1] = w .. ": waits for the owner (ownerDecision), it cannot be live"
			end
			if not M.source(r) then
				p[#p + 1] = w .. ": a live merge moves a per character column (from.table, from.id, from.column), a player storage " ..
					"(from.storage, 7100000-7127999) or an account column (from.table, from.account, from.column)"
			end
			if not ident(r.logSource) or #r.logSource > 32 then
				p[#p + 1] = w .. ": logSource (the Conquest log's source, at most 32)"
			end
			if not ident(r.conquestSource) then
				p[#p + 1] = w .. ": conquestSource (the Conquest source that pays it now)"
			end
		end
	end
	return p
end

-- tables = {balance = "chaos_conquest", log = "chaos_conquest_log"} (conquest_config.lua tables)
function M.steps(cfg, row, tables, now)
	local mig, f = cfg.table, M.source(row)
	if not f then
		return {}
	end
	local kind = row.key
	local rate = string.format("%.6f", row.rate)
	-- the new amount of a balance: rounded down, or up for a row with round = "up" (a small rest is one token, never nothing)
	local function newOf(col)
		if row.round == "up" then
			return string.format("CEIL(%s * %s - 0.000001)", col, rate)
		end
		return string.format("FLOOR(%s * %s + 0.000001)", col, rate)
	end
	now = floor(num(now) or 0)
	local q = tables.balance
	local steps = {}
	local function add(stage, sql)
		steps[#steps + 1] = {stage = stage, sql = sql}
	end
	add("create", string.format("CREATE TABLE IF NOT EXISTS `%s` (`player_id` int(11) NOT NULL, `kind` varchar(32) NOT NULL, " ..
		"`old_amount` int(10) unsigned NOT NULL DEFAULT 0, `new_amount` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"`state` tinyint(3) unsigned NOT NULL DEFAULT 0, `at` int(10) unsigned NOT NULL DEFAULT 0, " ..
		"PRIMARY KEY (`player_id`, `kind`)) ENGINE=InnoDB DEFAULT CHARSET=utf8", mig))
	local noteHead = string.format("INSERT IGNORE INTO `%s` (`player_id`, `kind`, `old_amount`, `new_amount`, `state`, `at`) ", mig)
	if f.kind == "account" then
		-- the account's highest level character that is not being deleted (then the lowest id)
		add("note", noteHead .. string.format("SELECT p.`id`, '%s', s.`%s`, %s, 0, %d FROM `%s` s " ..
			"JOIN `players` p ON p.`id` = (SELECT p2.`id` FROM `players` p2 WHERE p2.`account_id` = s.`%s` AND p2.`deletion` = 0 " ..
			"ORDER BY p2.`level` DESC, p2.`id` ASC LIMIT 1) WHERE s.`%s` > 0",
			kind, f.column, newOf("s.`" .. f.column .. "`"), now, f.table, f.account, f.column))
	elseif f.kind == "storage" then
		add("note", noteHead .. string.format("SELECT `player_id`, '%s', `value`, %s, 0, %d " ..
			"FROM `player_storage` WHERE `key` = %d AND `value` > 0", kind, newOf("`value`"), now, f.key))
	else
		add("note", noteHead .. string.format("SELECT `%s`, '%s', `%s`, %s, 0, %d FROM `%s` WHERE `%s` > 0",
			f.id, kind, f.column, newOf("`" .. f.column .. "`"), now, f.table, f.column))
	end
	add("rows", string.format("INSERT IGNORE INTO `%s` (`player_id`, `balance`, `earned`, `spent`, `updated_at`) " ..
		"SELECT `player_id`, 0, 0, 0, %d FROM `%s` WHERE `kind` = '%s' AND `state` = 0", q, now, mig, kind))
	add("credit", string.format("UPDATE `%s` q JOIN `%s` m ON m.`player_id` = q.`player_id` SET " ..
		"q.`balance` = q.`balance` + m.`new_amount`, q.`earned` = q.`earned` + m.`new_amount`, q.`updated_at` = %d, " ..
		"m.`state` = 1 WHERE m.`kind` = '%s' AND m.`state` = 0", q, mig, now, kind))
	add("log", string.format("INSERT INTO `%s` (`player_id`, `source`, `amount`, `balance`, `detail`, `at`) " ..
		"SELECT m.`player_id`, '%s', m.`new_amount`, q.`balance`, '%s', %d FROM `%s` m JOIN `%s` q ON q.`player_id` = m.`player_id` " ..
		"WHERE m.`kind` = '%s' AND m.`state` = 1 AND NOT EXISTS (SELECT 1 FROM `%s` l WHERE l.`player_id` = m.`player_id` " ..
		"AND l.`source` = '%s')", tables.log, row.logSource, (row.name or kind):gsub("'", ""):sub(1, 60), now, mig, q, kind,
		tables.log, row.logSource))
	local lower = string.format("s.`%s` = IF(s.`%s` > m.`old_amount`, s.`%s` - m.`old_amount`, 0), m.`state` = 2",
		f.column, f.column, f.column)
	if f.kind == "account" then
		add("clear", string.format("UPDATE `%s` s JOIN `players` p ON p.`account_id` = s.`%s` JOIN `%s` m ON m.`player_id` = p.`id` " ..
			"SET %s WHERE m.`kind` = '%s' AND m.`state` = 1", f.table, f.account, mig, lower, kind))
	elseif f.kind == "storage" then
		add("clear", string.format("UPDATE `player_storage` s JOIN `%s` m ON m.`player_id` = s.`player_id` SET %s " ..
			"WHERE s.`key` = %d AND m.`kind` = '%s' AND m.`state` = 1", mig, lower, f.key, kind))
	else
		add("clear", string.format("UPDATE `%s` s JOIN `%s` m ON m.`player_id` = s.`%s` SET %s WHERE m.`kind` = '%s' AND m.`state` = 1",
			f.table, mig, f.id, lower, kind))
	end
	return steps
end

return M
