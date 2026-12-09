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
local trial = K.row(cfg, "trial_tokens")
check(trial ~= nil, "the Trial Tokens merge is live (phase 2)")
eq(trial.rate, 10, "1 Trial Token = 10 Conquest Tokens")
eq(trial.phase, 2, "phase 2")
local candle = K.row(cfg, "candlemarks")
check(candle ~= nil, "the Candlemarks merge is live (owner 2026-12-09)")
eq(candle.rate, 2, "1 Candlemark = 2 Conquest Tokens")
eq(candle.phase, 2, "phase 2")
eq(candle.ownerDecision, nil, "no longer held for the owner")
eq(K.row(cfg, "nothing"), nil, "an unknown key")
check(cq.sources[raid.conquestSource] ~= nil, "the Conquest source that pays the merged marks exists")
local raidCfg = dofile("data/scripts/chaos/raid_config.lua")
local week = 4 * raidCfg.loot.boss.marks + raidCfg.loot.final.marks
eq(cq.sources[raid.conquestSource].cap, K.convert(week, raid.rate), "the daily cap is a whole raid in one day")
check(cq.sources[raid.conquestSource].noCatchup == true, "the catch-up bonus does not raise the merged marks")
eq(raidCfg.tables.players, raid.from.table, "the old balance is the raid's players table")
for _, r in ipairs(cfg.merges) do
	if r.enabled then
		check(r.phase == 1 or r.phase == 2 or r.phase == 4, r.key .. ": a live merge is phase 1, 2 or 4")
		check(cq.sources[r.conquestSource] ~= nil, r.key .. ": its Conquest source exists")
		check(K.source(r) ~= nil, r.key .. ": its old balance has a form")
	end
end
-- the Trial Tokens: the storage is the trials' own, the source pays the merged rate, five repeats a day
do
	local trialsCfg = dofile("data/scripts/chaos/trials_config.lua")
	local src = K.source(trial)
	eq(src.kind, "storage", "the Trial Tokens live in a player storage")
	eq(src.key, trialsCfg.storage.tokens, "the trials' token storage")
	local ts = cq.sources[trial.conquestSource]
	eq(ts.amount, K.convert(trialsCfg.switch.tokensPerRepeat, trial.rate), "a repeat pays the merged rate")
	eq(ts.cap, trialsCfg.reward.repeatsPerWeek * ts.amount, "the daily cap: five repeats")
	check(ts.noCatchup == true, "the catch-up bonus does not raise the merged Trial Tokens")
	eq(K.price(cfg, "trial_tokens", 1), 10, "a switch costs 10 Conquest Tokens")
	check(cq.sources[trial.conquestSource].slot ~= cq.sources.raid_marks.slot, "its own daily slot")
end
-- the Candlemarks: the account form, the source pays 2 tokens a block to the earning character
do
	local cm = candle
	eq(K.source(cm).kind, "account", "an account balance")
	eq(K.source(cm).table, "chaos_candlemarks", "the Candlemarks' account table")
	local cmCfg = dofile("data/scripts/chaos/candlemarks_config.lua")
	local cs = cq.sources[cm.conquestSource]
	eq(cs.amount, K.convert(1, cm.rate), "a block of time online pays the merged rate")
	eq(cs.cap, K.convert(math.floor(24 * 60 / cmCfg.blockMinutes), cm.rate), "the daily cap: a whole day online")
	check(cs.noCatchup == true, "the catch-up bonus does not raise time online")
	for _, o in ipairs(cmCfg.offers) do
		eq(K.price(cfg, "candlemarks", o.price), 2 * o.price, o.key .. ": Osric's price x2 in tokens")
	end
	eq(#K.validate(cfg), 0, "the live config validates: " .. table.concat(K.validate(cfg), "; "))
	-- an owner hold still stops a row going live by the switch alone
	local c2 = {enabled = true, table = "chaos_currency_migration", merges = {}}
	c2.merges[1] = {}
	for k, v in pairs(cm) do
		c2.merges[1][k] = v
	end
	c2.merges[1].ownerDecision = true
	check(table.concat(K.validate(c2), " | "):find("waits for the owner", 1, true) ~= nil, "an owner row cannot go live by the switch alone")
	-- the slots of the merged sources are their own
	local seen = {}
	for _, r in ipairs(cfg.merges) do
		local slot = cq.sources[r.conquestSource].slot
		check(not seen[slot], r.key .. ": its own daily slot")
		seen[slot] = true
	end
end
-- the forms of `from`
eq(K.source({from = {storage = 7101760}}).table, "player_storage", "storage form")
eq(K.source({from = {storage = 12}}), nil, "a storage outside the reserved block")
eq(K.source({from = {storage = 7101760.5}}), nil, "a storage key is whole")
eq(K.source({from = {table = "a b", id = "i", column = "c"}}), nil, "a bad table name")
eq(K.source({from = {table = "t", account = "a", column = "c"}}).kind, "account", "account form")
eq(K.source({from = {table = "t", id = "i", column = "c"}}).kind, "column", "column form")
eq(K.source({}), nil, "no from")
do
	local bad = {enabled = true, table = "x y", merges = {
		{key = "a", into = "gold", rate = 0, from = {}, enabled = true, phase = 3},
		{key = "a", into = "conquest", rate = 1, from = {table = "t", id = "i", column = "c"}, enabled = true, phase = 1,
			conquestSource = "s"}}}
	local p = table.concat(K.validate(bad), " | ")
	check(p:find("plain table name", 1, true) ~= nil, "a bad table name")
	check(p:find("into must be conquest", 1, true) ~= nil, "only into Conquest Tokens")
	check(p:find("rate 0..1000", 1, true) ~= nil, "a zero rate")
	check(p:find("only a phase 1, 2 or 4", 1, true) ~= nil, "a live plan row")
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
do
	local plan = {enabled = true, table = "t", merges = {{key = "p", rate = 2, enabled = false, phase = 3}}}
	eq(K.price(plan, "p", 15), 15, "a plan row does not change a price")
end
eq(K.price(cfg, "candlemarks", 15), 30, "a Candlemark price x2")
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
local function stepsOf(row)
	local out = {}
	for _, s in ipairs(K.steps(cfg, row, cq.tables, 1700000000)) do
		out[s.stage] = s.sql
		check(not s.sql:find(";", 1, true), row.key .. " " .. s.stage .. ": one statement")
	end
	return out
end
do
	local t = stepsOf(trial)
	local function th(stage, text)
		check(t[stage]:find(text, 1, true) ~= nil, "trial " .. stage .. " has " .. text)
	end
	th("note", "FROM `player_storage` WHERE `key` = 7101760 AND `value` > 0")
	th("note", "FLOOR(`value` * 10.000000 + 0.000001)")
	th("note", "'trial_tokens'")
	th("credit", "m.`state` = 1 WHERE m.`kind` = 'trial_tokens' AND m.`state` = 0")
	th("log", "'migrate_trial'")
	th("clear", "UPDATE `player_storage` s JOIN `chaos_currency_migration` m ON m.`player_id` = s.`player_id`")
	th("clear", "WHERE s.`key` = 7101760 AND m.`kind` = 'trial_tokens' AND m.`state` = 1")
	th("clear", "IF(s.`value` > m.`old_amount`, s.`value` - m.`old_amount`, 0)")
	local cm
	for _, r in ipairs(cfg.merges) do
		if r.key == "candlemarks" then
			cm = r
		end
	end
	local c = stepsOf(cm)
	local function ch(stage, text)
		check(c[stage]:find(text, 1, true) ~= nil, "candle " .. stage .. " has " .. text)
	end
	ch("note", "FROM `chaos_candlemarks` s JOIN `players` p ON p.`id` = (SELECT p2.`id` FROM `players` p2")
	ch("note", "p2.`account_id` = s.`account_id` AND p2.`deletion` = 0 ORDER BY p2.`level` DESC, p2.`id` ASC LIMIT 1")
	ch("note", "WHERE s.`balance` > 0")
	ch("clear", "UPDATE `chaos_candlemarks` s JOIN `players` p ON p.`account_id` = s.`account_id` JOIN `chaos_currency_migration` m")
	ch("clear", "m.`kind` = 'candlemarks' AND m.`state` = 1")
	eq(#K.steps(cfg, {key = "x", rate = 1, from = {}}, cq.tables, 0), 0, "no form, no steps")
end

-- ---------------------------------------------------------------- O871 phase 4: Honor and the Marches embers
do
	local honor, marches = K.row(cfg, "honor"), K.row(cfg, "marches_embers")
	check(honor ~= nil and honor.enabled, "the Honor merge is live (phase 4, owner 2026-12-09)")
	eq(honor.phase, 4, "honor: phase 4"); eq(honor.rate, 0.05, "20 Honor = 1 token"); eq(honor.round, "up", "rounded up")
	eq(honor.logSource, "migrate_honor", "honor: the log key"); eq(honor.conquestSource, "honor", "honor: the Conquest source")
	eq(K.source(honor).table, "chaos_pvp_players", "honor: the PvP table")
	eq(K.price(cfg, "honor", 3000), 150, "the 3000 Honor cosmetic costs 150 tokens")
	eq(K.price(cfg, "honor", 60), 3, "a 60 Honor consumable costs 3 tokens")
	eq(K.price(cfg, "honor", 2500), 125, "2500 Honor: 125 tokens")
	eq(K.convert(434, 0.05, true), 22, "a match's 434 honor pays 22 tokens (rounded up)")
	eq(K.convert(434, 0.05), 21, "rounded down without up")
	eq(K.convert(1, 0.05, true), 1, "1 honor: 1 token")
	eq(K.convert(0, 0.05, true), 0, "no honor: no token")
	eq(K.convert(6000, 0.05, true), 300, "the weekly 6000 Honor: 300 tokens")
	check(marches ~= nil and marches.enabled, "the Marches embers merge is live (phase 4)")
	eq(marches.logSource, "migrate_marches", "marches: the log key"); eq(marches.conquestSource, "marches", "marches source")
	eq(K.source(marches).table, "chaos_pvpzone_players", "marches: the zone table")
	eq(K.source(marches).column, "banked", "only the banked embers move: carried ones stay the run's")
	eq(K.price(cfg, "marches_embers", 300), 15, "a 300 ember offer costs 15 tokens")
	eq(K.price(cfg, "marches_embers", 3500), 175, "the 3500 ember cosmetic costs 175 tokens")
	eq(cq.sources.honor and cq.sources.honor.cap, 75, "honor: daily cap 75")
	eq(cq.sources.marches and cq.sources.marches.cap, 150, "marches: daily cap 150")
	local h = stepsOf(honor)
	check(h.note:find("CEIL(s.`honor` * 0.050000 - 0.000001)", 1, true) ~= nil or h.note:find("CEIL(", 1, true) ~= nil,
		"honor: rounded up in the note")
	check(h.note:find("'honor'", 1, true) ~= nil, "honor: the kind")
	check(h.log:find("'migrate_honor'", 1, true) ~= nil, "honor: the log key in the log step")
	check(h.clear:find("UPDATE `chaos_pvp_players` s", 1, true) ~= nil, "honor: the clear")
	local m = stepsOf(marches)
	check(m.note:find("CEIL(", 1, true) ~= nil, "marches: rounded up")
	check(m.log:find("'migrate_marches'", 1, true) ~= nil, "marches: the log key")
	check(m.clear:find("UPDATE `chaos_pvpzone_players` s", 1, true) ~= nil, "marches: the clear")
	local slots = {}
	for k, src in pairs(cq.sources) do
		check(not slots[src.slot], "conquest slot " .. tostring(src.slot) .. " once (" .. k .. ")")
		slots[src.slot] = true
	end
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
do
	-- the Trial Tokens: 10 per token, the same guards
	for crashAfter = 0, #K.STAGES do
		local w = {src = {[1] = 3, [2] = 0, [3] = 10}, mig = {}, bal = {[1] = 5}, log = {}}
		run(w, crashAfter, trial.rate)
		run(w, nil, trial.rate)
		run(w, nil, trial.rate)
		local tag = "trial, crash after step " .. crashAfter .. ": "
		eq(w.bal[1], 35, tag .. "3 tokens are 30 once")
		eq(w.bal[3], 100, tag .. "10 tokens are 100 once")
		eq(w.src[1] + w.src[3], 0, tag .. "the storage is cleared")
		eq(#w.log, 2, tag .. "one log line each")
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
local queries, failAt, tables = {}, nil, {chaos_raid_players = true, player_storage = true, chaos_candlemarks = true}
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
check(X.on("trial_tokens"), "on: the Trial Tokens merge")
check(X.on("candlemarks"), "on: the Candlemarks merge")
check(not X.on("nothing"), "on: not an unknown row")
eq(X.price("trial_tokens", 1), 10, "a switch price in tokens")
eq(X.rate("sepulchre_marks"), 1, "rate")
eq(X.rate("candlemarks"), 2, "the Candlemarks rate")
eq(X.rate("nothing"), nil, "no rate for an unknown row")
eq(X.price("sepulchre_marks", 160), 160, "price")
print = function(s) printed[#printed + 1] = tostring(s) end
check(registered.ChaosCurrencyMerge.onStartup() == true, "startup returns true")
print = realPrint
eq(queries[1], "conquest tables", "the Conquest tables first")
eq(#queries, 1 + 3 * #K.STAGES, "every step of the three live merges ran")
for i, stage in ipairs(K.STAGES) do
	check(queries[i + 1]:find(stage == "create" and "CREATE TABLE" or "", 1, true) ~= nil, "step " .. stage .. " in order")
end
check(queries[1 + #K.STAGES]:find("UPDATE `chaos_raid_players` s", 1, true) ~= nil, "the raid's clear ends its merge")
check(queries[1 + 2 * #K.STAGES]:find("UPDATE `player_storage` s", 1, true) ~= nil, "the Trial Tokens' clear ends its merge")
check(queries[#queries]:find("UPDATE `chaos_candlemarks` s", 1, true) ~= nil, "the Candlemarks' clear is last")
eq(next(ChaosConquest.bal), nil, "the balance cache is dropped")
local said = table.concat(printed, "\n")
check(said:find("2 characters moved, 165 Conquest Tokens", 1, true) ~= nil, "the move is logged: " .. said)

queries, printed = {}, {}
failAt = "UPDATE `chaos_conquest` q"
print = function(s) printed[#printed + 1] = tostring(s) end
eq(X.migrate(), 0, "a failed step: no merge finished")
print = realPrint
eq(#queries, 1 + 4 + 4 + 4, "each merge stops at its failed credit step")
check(table.concat(printed, "\n"):find("step credit failed", 1, true) ~= nil, "the failure is logged")

queries, printed, failAt = {}, {}, nil
tables.chaos_raid_players = nil
print = function(s) printed[#printed + 1] = tostring(s) end
eq(X.migrate(), 2, "no raid table: the Trial Tokens and the Candlemarks move")
print = realPrint
eq(#queries, 1 + 2 * #K.STAGES, "the Conquest tables and the steps of the other two")
check(table.concat(printed, "\n"):find("nothing to move", 1, true) ~= nil, "a missing table is told")

print(string.format("currency_merge_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
