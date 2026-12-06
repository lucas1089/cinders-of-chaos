-- Currency merge, the pure rules (O871; numbers: currency_merge_config.lua, engine: currency_merge.lua, tests:
-- server/tests/currency_merge_test.lua, overview: server/README.md "Endgame atlas and currencies (O871)"). No engine calls.
--   M.row(cfg, key)                 -> the merge row when it is live (cfg.enabled and row.enabled), else nil
--   M.convert(amount, rate)         -> whole tokens an old balance becomes (rounded down, never negative)
--   M.price(cfg, key, old)          -> the price in the new currency (rate x old, rounded up; the old price when not live)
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

function M.convert(amount, rate)
	amount, rate = num(amount), num(rate)
	if not amount or not rate or amount <= 0 or rate <= 0 then
		return 0
	end
	-- a small epsilon so 0.3 x 10 is 3, not 2.9999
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
		if type(r.from) ~= "table" then
			p[#p + 1] = w .. ": from"
		end
		if r.enabled then
			if r.phase ~= 1 then
				p[#p + 1] = w .. ": only a phase 1 merge is live (the others are the plan)"
			end
			local f = r.from or {}
			if not (ident(f.table) and ident(f.id) and ident(f.column)) then
				p[#p + 1] = w .. ": a live merge moves a per character column (from.table, from.id, from.column)"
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
	local mig, f = cfg.table, row.from
	local kind = row.key
	local rate = string.format("%.6f", row.rate)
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
	add("note", string.format("INSERT IGNORE INTO `%s` (`player_id`, `kind`, `old_amount`, `new_amount`, `state`, `at`) " ..
		"SELECT `%s`, '%s', `%s`, FLOOR(`%s` * %s + 0.000001), 0, %d FROM `%s` WHERE `%s` > 0",
		mig, f.id, kind, f.column, f.column, rate, now, f.table, f.column))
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
	add("clear", string.format("UPDATE `%s` s JOIN `%s` m ON m.`player_id` = s.`%s` SET " ..
		"s.`%s` = IF(s.`%s` > m.`old_amount`, s.`%s` - m.`old_amount`, 0), m.`state` = 2 WHERE m.`kind` = '%s' AND m.`state` = 1",
		f.table, mig, f.id, f.column, f.column, f.column, kind))
	return steps
end

return M
