-- Run from the server/ folder: luajit tests/currency_merge_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- Currency merge (O871; currency_merge_core.lua, currency_merge_config.lua, currency_merge.lua; docs/ENDGAME_ATLAS.md section 3):
-- the config, the conversion and the merged price, the SQL steps of the one-time migration and their guards, the migration as a
-- state machine with a crash after every step (no balance paid twice, the old balance cleared once, one log line), and the
-- engine side on a mocked database (the steps in order, a failed step stops, a missing table is skipped, the cache dropped).
local fails, checks = 0, 0
local function check(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	check(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

dofile("data/scripts/chaos/currency_merge_core.lua")
local K = ChaosCurrencyMergeCore
local cfg = dofile("data/scripts/chaos/currency_merge_config.lua")
local cq = dofile("data/scripts/chaos/conquest_config.lua")

-- ---------------------------------------------------------------- the config
eq(#K.validate(cfg), 0, "the shipped config is valid: " .. table.concat(K.validate(cfg), "; "))
local raid = K.row(cfg, "sepulchre_marks")
check(raid ~= nil, "the Sepulchre Marks merge is live")
eq(raid.rate, 1, "1 mark = 1 token")
eq(K.row(cfg, "trial_tokens"), nil, "the Trial Tokens are the plan (phase 2), not live")
eq(K.row(cfg, "candlemarks"), nil, "the Candlemarks are the plan (phase 2), not live")
eq(K.row(cfg, "nothing"), nil, "an unknown key")
check(cq.sources[raid.conquestSource] ~= nil, "the Conquest source that pays the merged marks exists")
local raidCfg = dofile("data/scripts/chaos/raid_config.lua")
local week = 4 * raidCfg.loot.boss.marks + raidCfg.loot.final.marks
eq(cq.sources[raid.conquestSource].cap, K.convert(week, raid.rate), "the daily cap is a whole raid in one day")
check(cq.sources[raid.conquestSource].noCatchup == true, "the catch-up bonus does not raise the merged marks")
eq(raidCfg.tables.players, raid.from.table, "the old balance is the raid's players table")
for _, r in ipairs(cfg.merges) do
	if r.enabled then
		eq(r.phase, 1, r.key .. ": a live merge is phase 1")
	end
end
do
	local bad = {enabled = true, table = "x y", merges = {
		{key = "a", into = "gold", rate = 0, from = {}, enabled = true, phase = 2},
		{key = "a", into = "conquest", rate = 1, from = {table = "t", id = "i", column = "c"}, enabled = true, phase = 1,
			conquestSource = "s"}}}
	local p = table.concat(K.validate(bad), " | ")
	check(p:find("plain table name", 1, true) ~= nil, "a bad table name")
	check(p:find("into must be conquest", 1, true) ~= nil, "only into Conquest Tokens")
	check(p:find("rate 0..1000", 1, true) ~= nil, "a zero rate")
	check(p:find("only a phase 1", 1, true) ~= nil, "a live plan row")
	check(p:find("key used twice", 1, true) ~= nil, "a key twice")
	check(p:find("logSource", 1, true) ~= nil, "a live merge needs its log source")
	eq(K.validate(nil)[1], "no config", "no config")
end

-- ---------------------------------------------------------------- conversion and price
eq(K.convert(125, 1), 125, "125 marks")
eq(K.convert(7, 10), 70, "7 trial tokens at 10")
eq(K.convert(3, 0.1 * 10), 3, "no float drift")
eq(K.convert(5, 0.5), 2, "rounded down")
eq(K.convert(-4, 1), 0, "never negative")
eq(K.convert(nil, 1), 0, "nothing")
eq(K.convert(10, 0), 0, "no rate")
eq(K.price(cfg, "sepulchre_marks", 120), 120, "the vendor keeps its numbers at 1:1")
eq(K.price(cfg, "trial_tokens", 1), 1, "a plan row does not change a price")
do
	local c2 = {enabled = true, table = "t", merges = {{key = "k", rate = 1.5, enabled = true}}}
	eq(K.price(c2, "k", 3), 5, "rounded up (4.5 -> 5)")
	eq(K.convert(3, 1.5), 4, "rounded down (4.5 -> 4)")
	c2.enabled = false
	eq(K.price(c2, "k", 3), 3, "the switch off: the old price")
end

-- ---------------------------------------------------------------- the SQL steps
local steps = K.steps(cfg, raid, cq.tables, 1700000000)
eq(#steps, #K.STAGES, "one step per stage")
for i, s in ipairs(steps) do
	eq(s.stage, K.STAGES[i], "stage " .. i)
end
local sql = {}
for _, s in ipairs(steps) do
	sql[s.stage] = s.sql
end
local function has(stage, text)
	check(sql[stage]:find(text, 1, true) ~= nil, stage .. " has " .. text)
end
has("create", "CREATE TABLE IF NOT EXISTS `chaos_currency_migration`")
has("create", "PRIMARY KEY (`player_id`, `kind`)")
has("note", "INSERT IGNORE INTO `chaos_currency_migration`")
has("note", "FROM `chaos_raid_players` WHERE `marks` > 0")
has("note", "'sepulchre_marks'")
has("rows", "INSERT IGNORE INTO `chaos_conquest`")
has("rows", "`state` = 0")
has("credit", "q.`balance` = q.`balance` + m.`new_amount`")
has("credit", "m.`state` = 1 WHERE m.`kind` = 'sepulchre_marks' AND m.`state` = 0")
has("log", "INSERT INTO `chaos_conquest_log`")
has("log", "m.`state` = 1 AND NOT EXISTS")
has("log", "'migrate_raid'")
has("clear", "UPDATE `chaos_raid_players` s")
has("clear", "m.`state` = 2 WHERE m.`kind` = 'sepulchre_marks' AND m.`state` = 1")
has("clear", "IF(s.`marks` > m.`old_amount`, s.`marks` - m.`old_amount`, 0)")
for _, s in ipairs(steps) do
	check(not s.sql:find(";", 1, true), s.stage .. ": one statement")
end

-- ---------------------------------------------------------------- the migration as a state machine
-- each stage does what its SQL says (the guards checked above), on in-memory tables
local function world()
	return {src = {[1] = 125, [2] = 0, [3] = 40, [4] = 999}, mig = {}, bal = {[1] = 10, [3] = 0}, log = {}}
end
local function apply(w, stage, rate)
	if stage == "note" then
		for g, v in pairs(w.src) do
			if v > 0 and not w.mig[g] then
				w.mig[g] = {old = v, new = K.convert(v, rate), state = 0}
			end
		end
	elseif stage == "rows" then
		for g, m in pairs(w.mig) do
			if m.state == 0 and w.bal[g] == nil then
				w.bal[g] = 0
			end
		end
	elseif stage == "credit" then
		for g, m in pairs(w.mig) do
			if m.state == 0 and w.bal[g] ~= nil then
				w.bal[g] = w.bal[g] + m.new
				m.state = 1
			end
		end
	elseif stage == "log" then
		for g, m in pairs(w.mig) do
			local seen = false
			for _, l in ipairs(w.log) do
				if l.g == g then
					seen = true
				end
			end
			if m.state == 1 and not seen then
				w.log[#w.log + 1] = {g = g, n = m.new}
			end
		end
	elseif stage == "clear" then
		for g, m in pairs(w.mig) do
			if m.state == 1 then
				w.src[g] = w.src[g] > m.old and w.src[g] - m.old or 0
				m.state = 2
			end
		end
	end
end
local function run(w, upTo, rate)
	for i, stage in ipairs(K.STAGES) do
		if upTo and i > upTo then
			return
		end
		apply(w, stage, rate)
	end
end
local start = world()
for crashAfter = 0, #K.STAGES do
	local w = world()
	run(w, crashAfter, raid.rate) -- the server stops here
	run(w, nil, raid.rate) -- the next startup
	run(w, nil, raid.rate) -- and the one after
	local tag = "crash after step " .. crashAfter .. ": "
	eq(w.bal[1], start.bal[1] + 125, tag .. "character 1 paid once")
	eq(w.bal[3], 40, tag .. "character 3 paid once")
	eq(w.bal[4], 999, tag .. "character 4 gets a balance row")
	eq(w.bal[2], nil, tag .. "no balance, no row")
	for g = 1, 4 do
		eq(w.src[g], 0, tag .. "old balance " .. g .. " cleared")
	end
	eq(#w.log, 3, tag .. "one log line each")
end
do
	-- marks that appear after the move (a staff command) are never moved a second time: the key holds
	local w = world()
	run(w, nil, raid.rate)
	w.src[1] = 50
	run(w, nil, raid.rate)
	eq(w.bal[1], start.bal[1] + 125, "a second batch of the same kind is not paid")
	eq(w.src[1], 50, "and stays where it is")
end

-- ---------------------------------------------------------------- the engine on a mocked database
local queries, failAt, tables = {}, nil, {chaos_raid_players = true}
db = {
	query = function(q)
		queries[#queries + 1] = q
		if failAt and q:find(failAt, 1, true) then
			return false
		end
		return true
	end,
	escapeString = function(s) return "'" .. tostring(s):gsub("'", "''") .. "'" end
}
Chaos = {
	select = function(q)
		local name = q:match("table_name = '([%w_]+)'")
		if name then
			return {{n = tables[name] and 1 or 0}}
		end
		if q:find("SUM(`new_amount`)", 1, true) then
			return {{n = 2, t = 165}}
		end
		return {}
	end
}
local registered = {}
function GlobalEvent(name)
	local e = {name = name}
	function e:register()
		registered[name] = self
	end
	return e
end
ChaosConquest = {bal = {[7] = 5, [8] = 9}, createTables = function() queries[#queries + 1] = "conquest tables" end}
ChaosConquestConfig = cq
local printed = {}
local realPrint = print
print = function(s) printed[#printed + 1] = tostring(s) end
dofile("data/scripts/chaos/currency_merge.lua")
print = realPrint
local X = ChaosCurrencyMerge
check(registered.ChaosCurrencyMerge ~= nil, "the startup event is registered")
check(X.on("sepulchre_marks"), "on: the raid merge")
check(not X.on("trial_tokens"), "on: not a plan row")
eq(X.rate("sepulchre_marks"), 1, "rate")
eq(X.rate("candlemarks"), nil, "no rate for a plan row")
eq(X.price("sepulchre_marks", 160), 160, "price")
print = function(s) printed[#printed + 1] = tostring(s) end
check(registered.ChaosCurrencyMerge.onStartup() == true, "startup returns true")
print = realPrint
eq(queries[1], "conquest tables", "the Conquest tables first")
eq(#queries, 1 + #K.STAGES, "every step ran")
for i, stage in ipairs(K.STAGES) do
	check(queries[i + 1]:find(stage == "create" and "CREATE TABLE" or "", 1, true) ~= nil, "step " .. stage .. " in order")
end
check(queries[#queries]:find("UPDATE `chaos_raid_players` s", 1, true) ~= nil, "the clear is last")
eq(next(ChaosConquest.bal), nil, "the balance cache is dropped")
local said = table.concat(printed, "\n")
check(said:find("2 characters moved, 165 Conquest Tokens", 1, true) ~= nil, "the move is logged: " .. said)

queries, printed = {}, {}
failAt = "UPDATE `chaos_conquest` q"
print = function(s) printed[#printed + 1] = tostring(s) end
eq(X.migrate(), 0, "a failed step: no merge finished")
print = realPrint
eq(#queries, 1 + 4, "it stops at the failed credit step")
check(table.concat(printed, "\n"):find("step credit failed", 1, true) ~= nil, "the failure is logged")

queries, printed, failAt = {}, {}, nil
tables.chaos_raid_players = nil
print = function(s) printed[#printed + 1] = tostring(s) end
eq(X.migrate(), 0, "no raid table: nothing to move")
print = realPrint
eq(#queries, 1, "only the Conquest tables")
check(table.concat(printed, "\n"):find("nothing to move", 1, true) ~= nil, "a missing table is told")

print(string.format("currency_merge_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
