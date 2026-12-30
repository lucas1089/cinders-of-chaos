-- Run from the server/ folder: luajit tests/telemetry_test.lua (no engine; CI runs it with luajit and lua5.3)
-- Balance telemetry (data/scripts/chaos/telemetry_core.lua, telemetry.lua) and the wrap helper (wrapchain_core.lua):
-- bands, hunt deltas over resets, online samples, bosses, deaths (areas, killers), casts, economy, the hourly INSERTs
-- (no ids or names in any row), the rollup transaction, the schema against sql/chaos_telemetry.sql, and telemetry.lua
-- against a mocked engine (sample, hour rotation, hooks on records / boss spawns / respec / Loot Bag, deaths, casts,
-- staff left out, wrappers never stacked), the NPC sales (O1312, data/lib/chaos_npc_gold.lua).
local count, failures = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, tostring(label or "") .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/telemetry_config.lua")
dofile("data/scripts/chaos/telemetry_core.lua")
dofile("data/scripts/chaos/wrapchain_core.lua")
local K = ChaosTelemetryCore
local cfg = ChaosTelemetryConfig
local function esc(s)
	return "'" .. tostring(s):gsub("'", "''") .. "'"
end

-- ------------------------------------------------------------------ bands, clocks
eq(K.bandOf(1, cfg.bands), "1-99", "level 1"); eq(K.bandOf(500, cfg.bands), "500-999", "level 500")
eq(K.bandOf(1500, cfg.bands), "1000+", "level 1500"); eq(K.bandOf(0, cfg.bands), nil, "no band")
eq(K.hourOf(1791003599), 1791000000, "hour start"); eq(K.dayOf(1791003599), 1790985600, "day start")

-- ------------------------------------------------------------------ hunt deltas
local d = K.huntDelta(nil, {exp = 500, loot = 90, sup = 10, kills = 3, elapsed = 100}, 300)
check(d.exp == 0 and d.loot == 0 and d.secs == 0, "the first sample only sets the base")
local last = {exp = 500, loot = 90, sup = 10, kills = 3, elapsed = 100}
d = K.huntDelta(last, {exp = 1500, loot = 290, sup = 40, kills = 9, elapsed = 400}, 300)
check(d.exp == 1000 and d.loot == 200 and d.sup == 30 and d.kills == 6 and d.secs == 300, "a normal delta")
d = K.huntDelta(last, {exp = 1500, loot = 90, sup = 10, kills = 3, elapsed = 900}, 300)
eq(d.secs, 300, "hunting time is capped at the sample length")
d = K.huntDelta(last, {exp = 500, loot = 90, sup = 10, kills = 3, elapsed = 400}, 300)
eq(d.secs, 0, "no experience, no kill: not hunting (a paused or idle session)")
d = K.huntDelta(last, {exp = 200, loot = 5, sup = 0, kills = 1, elapsed = 60}, 300)
check(d.exp == 200 and d.loot == 5 and d.kills == 1 and d.secs == 60, "a reset session: the new values are the gain")

-- ------------------------------------------------------------------ the hour in memory
local acc = K.newAcc(1791000000)
K.addHunt(acc, "300-499", 4, 101, {exp = 1000, loot = 200, sup = 30, kills = 6, secs = 300})
K.addHunt(acc, "300-499", 4, 102, {exp = 3000, loot = 100, sup = 10, kills = 2, secs = 300})
K.addHunt(acc, "300-499", 4, 101, {exp = 500, loot = 0, sup = 0, kills = 1, secs = 120})
K.addHunt(acc, "1-99", 1, 103, {exp = 0, loot = 0, sup = 0, kills = 0, secs = 0})
K.addOnline(acc, {{band = "300-499", voc = 4}, {band = "300-499", voc = 4}, {band = "1-99", voc = 1}})
K.addOnline(acc, {{band = "300-499", voc = 4}})
K.addBoss(acc, "Grimjaw", K.partyOf(3, 10), 125)
K.addBoss(acc, "Grimjaw", K.partyOf(3, 10), 95)
K.addBoss(acc, "Grimjaw", K.partyOf(3, 10), nil)
K.addBoss(acc, "World boss: Ashmaw", K.partyOf(25, 10), 600)
eq(K.partyOf(25, 10), 10, "party sizes above maxParty share one bucket")
K.addDeath(acc, "300-499", "Ashen Caves", "Cinder Imp")
K.addDeath(acc, "300-499", "Ashen Caves", "Cinder Imp")
K.addCast(acc, 4, "Brutal Strike", 101)
K.addCast(acc, 4, "Brutal Strike", 102)
K.addCast(acc, 4, "Brutal Strike", 101)
check(K.addEconomy(acc, "faucet", "loot", "300-499", 300), "a faucet")
check(not K.addEconomy(acc, "sink", "respec", "300-499", 0), "nothing for 0 gold")

local hunt = K.rowsOf("hunt", acc)
eq(#hunt, 1, "a hunt bucket with nothing in it is not written")
eq(table.concat(hunt[1], ","), "300-499,4,2,720,4500,300,40,9", "hunt row: band, class, 2 characters, seconds, sums")
local online = K.rowsOf("online", acc)
eq(#online, 3, "online rows: two buckets and the total")
local byKey = {}
for _, r in ipairs(online) do
	byKey[r[1] .. "|" .. r[2]] = r
end
eq(table.concat(byKey["all|0"], ","), "all,0,2,4,3", "total: 2 samples, sum 4, max 3")
eq(table.concat(byKey["300-499|4"], ","), "300-499,4,2,3,2", "a bucket: sum 3, max 2")
eq(table.concat(byKey["1-99|1"], ","), "1-99,1,2,1,1", "a bucket missing from one sample still averages over both")
local boss = K.rowsOf("boss", acc)
eq(table.concat(boss[1], ","), "Grimjaw,3,3,2,220,95,125", "boss row: 3 kills, 2 timed, total, min, max")
eq(table.concat(K.rowsOf("casts", acc)[1], ","), "4,Brutal Strike,3,2", "casts: 3 casts by 2 characters")
eq(table.concat(K.rowsOf("deaths", acc)[1], ","), "300-499,Ashen Caves,Cinder Imp,2", "deaths row")

local sqls = K.flushSql(acc, cfg.tables, esc)
eq(#sqls, 6, "one INSERT per table with rows")
local all = table.concat(sqls, "\n")
check(not all:find("101", 1, true) and not all:find("102", 1, true), "no character id in any row")
check(sqls[1]:find("INSERT INTO `chaos_telemetry_hunt` (`span`, `at`, `band`, `voc`, `players`", 1, true), "hunt insert: " .. sqls[1]:sub(1, 120))
check(sqls[1]:find("('h', 1791000000, '300-499', 4, 2, 720, 4500, 300, 40, 9)", 1, true), "hunt values")
check(sqls[2]:find("`online_max` = GREATEST(`online_max`, VALUES(`online_max`))", 1, true), "online max kept on a second flush")
local bossSql = sqls[3]
check(bossSql:find("`secs_min` = IF(VALUES(`secs_min`) = 0, `secs_min`", 1, true), "min ignores untimed rows")
check(bossSql:find("`secs_min`", 1, true) < bossSql:find("`kills` = `kills` +", 1, true), "min / max before the sums")
local small = K.flushSql(acc, cfg.tables, esc, 1)
eq(#small, 1 + 3 + 2 + 1 + 1 + 1, "maxRows splits the inserts")

-- ------------------------------------------------------------------ areas and killers
local marks = {
	{k = "temple", x = 1000, y = 1000, z = 7, n = "Temple of Cinderhold"},
	{k = "temple", x = 3000, y = 3000, z = 7, n = "Temple of Saltgrave"},
	{k = "hunt", x = 1100, y = 1100, z = 8, n = "Ashen Caves"},
	{k = "hunt", x = 1130, y = 1100, z = 8, n = "Deep Ashen Caves"},
	{k = "shop", x = 1101, y = 1101, z = 8, n = "Torvald"}
}
eq(K.areaOf({x = 1105, y = 1102, z = 9}, nil, marks, cfg), "Ashen Caves", "the nearest hunting place")
eq(K.areaOf({x = 1128, y = 1100, z = 8}, nil, marks, cfg), "Deep Ashen Caves", "the nearer of two")
eq(K.areaOf({x = 1105, y = 1102, z = 13}, nil, marks, cfg), "near Cinderhold", "too many floors away: the town")
eq(K.areaOf({x = 2900, y = 2950, z = 7}, nil, marks, cfg), "near Saltgrave", "out of range: the nearest temple")
eq(K.areaOf({x = 1, y = 1, z = 7}, "Rift", marks, cfg), "Rift", "an instance first")
eq(K.areaOf({x = 1, y = 1, z = 7}, nil, {}, cfg), "wild", "no marks")
eq(K.huntAreaOf({x = 1105, y = 1102, z = 9}, nil, marks, cfg), "Ashen Caves", "O397: hunting in the nearest hunt")
eq(K.huntAreaOf({x = 2900, y = 2950, z = 7}, nil, marks, cfg), nil, "O397: near a temple is no hunt")
eq(K.huntAreaOf({x = 1, y = 1, z = 7}, "Rift", marks, cfg), "Rift", "O397: an instance is a hunt")

-- O397 / O398: hunts, class deaths and damage
local acc2 = K.newAcc(1791000000)
check(K.addArea(acc2, "Ashen Caves", "300-499", 101, {secs = 300, kills = 4}), "a hunting sample in a hunt")
check(K.addArea(acc2, "Ashen Caves", "300-499", 102, {secs = 0, kills = 2}), "kills alone count")
check(K.addArea(acc2, "Ashen Caves", "300-499", 101, {secs = 120, kills = 1}), "the same character again")
check(not K.addArea(acc2, "Ashen Caves", "300-499", 103, {secs = 0, kills = 0}), "an idle sample does not")
check(not K.addArea(acc2, nil, "300-499", 103, {secs = 300, kills = 3}), "outside a hunt does not")
eq(table.concat(K.rowsOf("area", acc2)[1], ","), "Ashen Caves,300-499,2,420,7", "area row: 2 characters, seconds, kills")
K.addClassDeath(acc2, "300-499", 4)
K.addClassDeath(acc2, "300-499", 4)
check(K.addDamage(acc2, "300-499", 4, 1500.7), "damage")
check(not K.addDamage(acc2, "300-499", 4, 0), "no damage for 0")
check(K.addDamage(acc2, "1-99", 1, 20), "another class")
local cls = K.rowsOf("class", acc2)
eq(#cls, 2, "class rows")
eq(table.concat(cls[2], ","), "300-499,4,2,1500", "class row: deaths, damage")
local sql2 = table.concat(K.flushSql(acc2, cfg.tables, esc), "\n")
check(sql2:find("INSERT INTO `chaos_telemetry_area`", 1, true) and sql2:find("INSERT INTO `chaos_telemetry_class`", 1, true),
	"the new tables are written")
check(not sql2:find("101", 1, true) and not sql2:find("102", 1, true), "no character id in the new rows")

-- O1149: map squares and boss fights
local acc3 = K.newAcc(1791000000)
check(K.addPlace(acc3, {x = 1105, y = 1102, z = 8}, 8, 1, 0) and K.addPlace(acc3, {x = 1111, y = 1103, z = 8}, 8, 0, 300), "a death and hunting time in one square")
check(K.addPlace(acc3, {x = 1112, y = 1103, z = 8}, 8, 1, 0) and K.addPlace(acc3, {x = 1112, y = 1103, z = 9}, 8, 1, 0), "the next square and the next floor")
check(not K.addPlace(acc3, {x = 1, y = 1, z = 7}, 8, 0, 0) and not K.addPlace(acc3, nil, 8, 1, 0), "nothing without a death, time or a place")
eq(table.concat(K.rowsOf("place", acc3)[1], ","), "138,137,8,1,300", "place row")
eq(#K.rowsOf("place", acc3), 3, "three squares")
check(K.addFight(acc3, "Grimjaw", "seen") and K.addFight(acc3, "Grimjaw", "seen") and K.addFight(acc3, "Grimjaw", "fallen"), "a boss seen twice")
check(not K.addFight(acc3, "Grimjaw", "boss") and not K.addFight(acc3, "Grimjaw", "x"), "only the three counters")
eq(table.concat(K.rowsOf("fight", acc3)[1], ","), "Grimjaw,2,0,1", "fight row")
local sql3 = table.concat(K.flushSql(acc3, cfg.tables, esc), "\n")
check(sql3:find("INSERT INTO `chaos_telemetry_place` (`span`, `at`, `cx`, `cy`, `z`, `deaths`, `hunt_seconds`) VALUES ('d', 1790985600, 138, 137, 8, 1, 300)", 1, true), "the row of the day: " .. sql3:sub(1, 200))
check(sql3:find("('d', 1790985600, 'Grimjaw', 2, 0, 1)", 1, true), "the boss row of the day")

eq(K.killerOf({player = true}), "a player", "PvP: never a name")
eq(K.killerOf({monster = "Cinder Imp"}), "Cinder Imp", "a monster")
eq(K.killerOf(nil), "environment", "no killer")

-- ------------------------------------------------------------------ rollup, schema
local roll = K.rollupSql(cfg.tables, 1790985600, 1700000000)
eq(roll[1], "START TRANSACTION", "rollup in a transaction"); eq(roll[#roll], "COMMIT", "committed at the end")
eq(#roll, 2 + 3 * 8 + 3, "copy, delete hourly, delete old daily per table; one delete for the three daily tables")
local rolls = table.concat(roll, "\n")
check(rolls:find("DELETE FROM `chaos_telemetry_place` WHERE `span` = 'd' AND `at` < 1790985600", 1, true) and not rolls:find("INTO `chaos_telemetry_place`", 1, true), "O1149: a daily table is only cut, at the hourly limit")
check(roll[2]:find("SELECT 'd', `at` - `at` % 86400 AS `day`", 1, true), "daily rows at the day start")
check(roll[2]:find("WHERE `span` = 'h' AND `at` < 1790985600 GROUP BY `day`, `band`, `voc`", 1, true), "hunt grouped: " .. roll[2])
check(roll[3] == "DELETE FROM `chaos_telemetry_hunt` WHERE `span` = 'h' AND `at` < 1790985600", "hourly rows deleted after the copy")
check(roll[4] == "DELETE FROM `chaos_telemetry_hunt` WHERE `span` = 'd' AND `at` < 1700000000", "old daily rows deleted")
local bossRoll
for _, s in ipairs(roll) do
	if s:find("INSERT INTO `chaos_telemetry_boss`", 1, true) then bossRoll = s end
end
check(bossRoll and bossRoll:find("COALESCE(MIN(NULLIF(`secs_min`, 0)), 0)", 1, true), "daily min over timed hours only")
local f = io.open("sql/chaos_telemetry.sql", "r")
local file = f and f:read("*a") or ""
if f then f:close() end
for _, s in ipairs(K.schemaSql(cfg.tables)) do
	check(file:find(s .. ";", 1, true) ~= nil, "sql/chaos_telemetry.sql has: " .. s:sub(1, 60))
end

-- ------------------------------------------------------------------ the wrap helper
local lib = {calls = 0}
function lib.go(x) lib.calls = lib.calls + 1; return x * 2, "two" end
local seenA, seenB = 0, 0
check(ChaosWrapChain.wrap(lib, "go", "a", function(res, x) seenA = seenA + res[1] end), "wrapped a")
check(ChaosWrapChain.wrap(lib, "go", "b", function() seenB = seenB + 1 end), "wrapped b on top")
check(not ChaosWrapChain.wrap(lib, "go", "a", function() seenA = seenA + 100 end), "a again: found under b, not stacked")
check(not ChaosWrapChain.wrap(lib, "go", "b", function() seenB = seenB + 1 end), "b again: not stacked")
local r1, r2 = lib.go(5)
check(r1 == 10 and r2 == "two" and lib.calls == 1 and seenA == 100 and seenB == 1,
	"every result through, each hook once, its newest function")
check(ChaosWrapChain.wrap(lib, "go", "c", function() error("boom") end, function() end), "a failing hook")
eq(lib.go(1), 2, "a failing hook never breaks the call")
lib.go = function() return 0 end -- a /reload of the wrapped script
check(ChaosWrapChain.wrap(lib, "go", "a", function() end), "a /reload: wrapped again")

-- ------------------------------------------------------------------ telemetry.lua against a mocked engine
local queries, async = {}, {}
local configRows = {}
db = {
	escapeString = esc,
	query = function(s) queries[#queries + 1] = s
		local key, v = s:match("VALUES %('([^']+)', '([^']+)'%)")
		if key then configRows[key] = v end
		return true end,
	asyncQuery = function(s) async[#async + 1] = s end,
	storeQuery = function(s)
		local key = s:match("`config` = '([^']+)'")
		if key and configRows[key] then return key end
		return false
	end
}
result = {getString = function(id) return configRows[id] end, free = function() end}
local events, globals, talks = {}, {}, {}
local cbs = {}
function CreatureEvent(name)
	local e = {name = name}
	function e:type(t) self.t = t end
	function e:register() events[name] = self end
	return e
end
function GlobalEvent(name)
	local e = {name = name}
	function e:interval(ms) self.ms = ms end
	function e:register() globals[name] = self end
	return e
end
EventCallback = setmetatable({}, {__newindex = function(t, k, v) cbs[k] = v end})
rawset(EventCallback, "register", function() end)
function TalkAction(words)
	local t = {}
	function t:separator() end
	function t:register() talks[words] = self end
	return t
end
MESSAGE_INFO_DESCR = 22
local creatures = {}
function Creature(id) return creatures[id] end

local function mkPlayer(guid, level, voc, group, pos)
	local p = {guid = guid, level = level, voc = voc, group = group or 1, pos = pos or {x = 1105, y = 1102, z = 8}, events = {}}
	function p:getGuid() return self.guid end
	function p:getId() return 268435456 + self.guid end
	function p:getLevel() return self.level end
	function p:getVocation() local v = self.voc; return {getId = function() return v end} end
	function p:getGroup() local g = self.group; return {getId = function() return g end, getAccess = function() return g >= 4 end} end
	function p:getPosition() return self.pos end
	function p:isPlayer() return true end
	function p:getMaster() return nil end
	function p:getStorageValue() return -1 end
	function p:getName() return "Name" .. self.guid end
	function p:registerEvent(n) self.events[n] = true end
	function p:sendTextMessage(_, text) self.msg = text end
	creatures[p:getId()] = p
	return p
end
local function mkMonster(id, typeName)
	local m = {id = id, typeName = typeName, events = {}, map = {}}
	function m:getId() return self.id end
	function m:isPlayer() return false end
	function m:isMonster() return true end
	function m:getMaster() return self.master end
	function m:getName() return self.typeName end
	function m:getType() local n = self.typeName; return {name = function() return n end, isBoss = function() return n == "Grimjaw" end} end
	function m:getPosition() return {x = 5000, y = 5000, z = 7} end
	function m:getDamageMap() return self.map end
	function m:registerEvent(n) self.events[n] = true end
	creatures[id] = m
	return m
end

local players = {mkPlayer(1, 350, 4), mkPlayer(2, 120, 11), mkPlayer(3, 800, 1, 5)}
Game = {getPlayers = function() return players end}
ChaosHunt = {sessions = {}, elapsed = function(s, now) return s.clock end}
ChaosHunt.sessions[1] = {exp = 1000, lootValue = 50, supplyValue = 5, killCount = 2, clock = 100}
ChaosHunt.sessions[3] = {exp = 99999, lootValue = 99999, supplyValue = 0, killCount = 50, clock = 100}
ChaosRecords = {byKey = {wb_time = {variants = {{key = "ashmaw", name = "Ashmaw"}}}}}
local submitted = 0
function ChaosRecords.submit(run) submitted = submitted + 1; return run.ok, "slot" end
ChaosBossSpawns = {ensure = function() return {byType = {grimjaw = true}} end}
function ChaosBossSpawns.onDeath() end
ChaosRespec = {pay = function(player, cost) return cost < 1000 end}
ChaosAutoSell = {sellBag = function(player) return {gold = 777} end}
ChaosSpellEvents = {handlers = {}, set = function(kind, key, fn) ChaosSpellEvents.handlers[kind .. key] = fn end}
Chaos.instanceAt = function(pos) if pos.x == 7000 then return "rift", "Rift" end return nil end

local realTime = os.time
local clock = 1791000000 + 60
os.time = function(t) if t then return realTime(t) end return clock end

dofile("data/scripts/chaos/telemetry.lua")
local T = ChaosTelemetry
T.poiMarks = marks -- the test's markers, not the installed map's
globals.ChaosTelemetryStartup.onStartup()
check(#queries >= 6 and queries[1]:find("CREATE TABLE IF NOT EXISTS `chaos_telemetry_hunt`", 1, true), "startup creates the tables")
check(configRows[cfg.rollupKey] ~= nil, "startup rolls up once and records the day")
local before = #queries
T.rollup(clock)
eq(#queries, before, "no second rollup the same day")

-- logins register the death event
local login = events.ChaosTelemetryLogin
login.onLogin(players[1])
check(players[1].events.ChaosTelemetryDeath, "login registers the death event")

-- first sample: bases only; online counts without staff
eq(T.sample(clock), 2, "two counted characters online (staff left out)")
eq(K.count(T.acc.hunt), 1, "a bucket for the character with a hunt session")
check(T.last[3] == nil, "staff: no hunt base")
ChaosHunt.sessions[1] = {exp = 4000, lootValue = 450, supplyValue = 105, killCount = 12, clock = 400}
clock = clock + 300
T.sample(clock)
local hb = T.acc.hunt["300-499|4"]
check(hb and hb.exp == 3000 and hb.loot == 400 and hb.sup == 100 and hb.kills == 10 and hb.secs == 300, "the second sample adds the delta")
check(T.acc.economy["faucet|loot|300-499"].gold == 400 and T.acc.economy["sink|supplies|300-499"].gold == 100, "loot and supplies as economy")
local ab = T.acc.area["Ashen Caves|300-499"]
check(ab and ab.secs == 300 and ab.kills == 10 and K.count(ab.players) == 1, "O397: the hunting sample counts in its hunt")
eq(K.count(T.acc.area), 1, "O397: only hunting characters in a hunt")

-- hooks
T.installHooks()
local wrappedSubmit = ChaosRecords.submit
T.installHooks()
check(ChaosRecords.submit == wrappedSubmit, "hooks installed again: not stacked")
ChaosRecords.submit({ok = true, board = "wb_time", variant = "ashmaw", value = 312, members = {players[1], players[2]}, size = 2})
ChaosRecords.submit({ok = false, board = "wb_time", variant = "ashmaw", value = 5, members = {}})
ChaosRecords.submit({ok = true, board = "tower_floor", value = 30, members = {players[1]}})
eq(submitted, 3, "the records still get every run")
local wb = T.acc.boss["World boss: Ashmaw|2"]
check(wb and wb.kills == 1 and wb.total == 312, "an accepted world boss run: kill and time by party size")
eq(K.count(T.acc.boss), 1, "refused runs and other boards are not bosses")

-- a map boss: first hit, then the death
local boss = mkMonster(9001, "Grimjaw")
cbs.onSpawn(boss, boss:getPosition(), false, false)
check(boss.events.ChaosTelemetryBossHit, "a tracked boss gets the first-hit event at spawn")
check(boss.events.ChaosTelemetryBossFall and T.acc.fight.Grimjaw.seen == 1, "O1149: a boss that appeared")
local imp = mkMonster(9002, "Cinder Imp")
cbs.onSpawn(imp, imp:getPosition(), false, false)
check(not imp.events.ChaosTelemetryBossHit, "an ordinary monster does not")
check(not imp.events.ChaosTelemetryBossFall and K.count(T.acc.fight) == 1, "O1149: an ordinary monster is no boss fight")
local hitEv = events.ChaosTelemetryBossHit
local a, b2 = hitEv.onHealthChange(boss, imp, 50, 1, 0, 0, 0)
check(a == 50 and b2 == 1 and T.firstHit[9001] == nil, "a monster's hit does not start the clock; damage unchanged")
COMBAT_HEALING = COMBAT_HEALING or 128
hitEv.onHealthChange(boss, players[1], 40, COMBAT_HEALING, 0, 0, 0)
eq(T.firstHit[9001], nil, "a heal does not start the clock")
-- the engine hands every handler after the first one a negative hit (creatureevent.cpp executeHealthChange)
for _, hit in ipairs({{40, 0}, {0, -40}, {-40, 0}}) do
	T.firstHit[9001] = nil
	eq(hitEv.onHealthChange(boss, players[1], hit[1], 1, hit[2], 0, 0), hit[1], "the hit passes unchanged")
	eq(T.firstHit[9001], clock, "the first player hit starts the clock (" .. hit[1] .. ", " .. hit[2] .. ")")
end
clock = clock + 95
hitEv.onHealthChange(boss, players[2], 40, 1, 0, 0, 0)
boss.map = {[players[1]:getId()] = {}, [players[2]:getId()] = {}, [9002] = {}}
ChaosBossSpawns.onDeath(boss, players[1], players[1])
local gj = T.acc.boss["Grimjaw|2"]
check(gj and gj.kills == 1 and gj.total == 95, "map boss: two players, 95 s")
check(T.firstHit[9001] == nil, "the clock is dropped at the death")
events.ChaosTelemetryBossFall.onDeath(boss, nil, players[1], players[1])
eq(T.acc.fight.Grimjaw.kills, 1, "O1149: the boss fell")

-- economy hooks
check(ChaosRespec.pay(players[1], 500) == true and ChaosRespec.pay(players[1], 5000) == false, "respec pays as before")
eq(T.acc.economy["sink|respec|300-499"].gold, 500, "a paid respec is a sink; a refused one is not")
ChaosAutoSell.sellBag(players[2])
eq(T.acc.economy["faucet|lootbag|100-299"].gold, 777, "a Loot Bag sale is a faucet")
check(T.economy(players[1], "faucet", "autoseller", 120), "the public hook (corpse Auto Seller)")
check(not T.economy(players[3], "faucet", "autoseller", 120), "staff never count")
local bot = mkPlayer(9, 350, 4)
function bot:getStorageValue(key) return key == Chaos.storage.tester and 1 or -1 end
check(not T.economy(bot, "faucet", "autoseller", 120), "tester bots never count")
-- O1168: the reduced copy of a boss for a tester bot, and a boss only a bot hurt, are no fight of the players
do
	local f = T.acc.fight.Grimjaw
	local seen, kills = f.seen, f.kills
	ChaosTestersBoss = {creating = true}
	local copy = mkMonster(9102, "Grimjaw")
	cbs.onSpawn(copy, copy:getPosition(), false, true)
	ChaosTestersBoss = nil
	check(f.seen == seen and not copy.events.ChaosTelemetryBossFall, "a tester's copy is not counted")
	local real = mkMonster(9103, "Grimjaw")
	real.map = {[bot:getId()] = {}}
	events.ChaosTelemetryBossFall.onDeath(real, nil, bot, bot)
	eq(f.kills, kills, "a boss only a tester bot fought is no kill")
	local wolf = mkMonster(9104, "Wolf")
	wolf.master = players[1]
	real.map[9104] = {}
	events.ChaosTelemetryBossFall.onDeath(real, nil, wolf, wolf)
	eq(f.kills, kills + 1, "a summon's hits are its master's")
	f.seen, f.kills = seen, kills
end
-- O1168: on a generated world the marks are the world's own, and a campaign zone counts in its whole width
do
	T.poiMarks = nil
	check(ChaosPlace.setData({schema = ChaosPlace.SCHEMA, world = "w", places = {}, poi = {version = "1", marks = {{k = "hunt", n = "Ash Road (5-9)", x = 40000, y = 40000, z = 7}}}}, "w"), "a world")
	eq(T.huntAt({x = 40010, y = 40010, z = 7}), "Ash Road (5-9)", "the world's own mark")
	eq(T.huntAt({x = 40300, y = 40010, z = 7}), nil, "far from it")
	ChaosCampaignCore = {zoneAt = function(_, p) return p.x > 40200 and {name = "Ash Road", level = {5, 9}} or nil end}
	ChaosCampaign = {idx = {}}
	eq(T.huntAt({x = 40300, y = 40010, z = 7}), "Ash Road (5-9)", "the zone round it, under the mark's name")
	eq(T.huntAt({x = 40300, y = 40010, z = 7}, "Rift"), "Rift", "an instance first")
	ChaosCampaign, ChaosCampaignCore = nil, nil
	ChaosPlace.setData(nil, "")
	T.poiMarks = marks
end
creatures[bot:getId()] = nil

-- casts
local cast = ChaosSpellEvents.handlers.casttelemetry
check(cast ~= nil, "a cast handler on the spell events")
cast(players[1], "Brutal Strike"); cast(players[1], "Brutal Strike"); cast(players[3], "Brutal Strike")
eq(T.acc.casts["4|Brutal Strike"].casts, 2, "casts per class; staff left out")

-- deaths
local death = events.ChaosTelemetryDeath
death.onDeath(players[1], nil, imp, imp)
players[2].pos = {x = 7000, y = 1, z = 7}
death.onDeath(players[2], nil, players[1], players[1])
local sm = mkMonster(9003, "Bone Hound")
sm.master = players[1]
players[1].pos = {x = 2900, y = 2900, z = 7}
death.onDeath(players[1], nil, sm, nil)
local deathKeys = {}
for key in pairs(T.acc.deaths) do deathKeys[#deathKeys + 1] = key end
table.sort(deathKeys)
eq(table.concat(deathKeys, ";"), "100-299|Rift|a player;300-499|Ashen Caves|Cinder Imp;300-499|near Saltgrave|a player",
	"deaths: area and killer, a summon's master is a player, no names")

-- O1149: the squares: a death in the open, none in an instance; the hunting time of the sample above
local sq = T.acc.place["138|137|8"]
check(sq and sq.deaths == 1 and sq.secs == 300, "O1149: hunting time and the death on the same square")
eq(K.count(T.acc.place), 2, "O1149: the death in the rift has no square of the map")
death.onDeath(players[2], nil, boss, boss)
eq(T.acc.fight.Grimjaw.fallen, 1, "O1149: a character the boss killed")
T.acc.class["100-299|11"].deaths = T.acc.class["100-299|11"].deaths - 1

local cd = T.acc.class["300-499|4"]
check(cd and cd.deaths == 2, "O398: deaths per class")
eq(T.acc.class["100-299|11"].deaths, 1, "O398: the other class")
-- damage through the combat log's hook
ChaosCombatLog = {}
T.installHooks()
check(ChaosCombatLog.dealtHook == T.onDamage, "O398: the combat log's damage hook")
ChaosCombatLog.dealtHook(players[1], 250)
ChaosCombatLog.dealtHook(players[3], 999)
eq(T.acc.class["300-499|4"].damage, 250, "O398: damage per class; staff left out")

-- the hour ends: one async flush, no ids, a fresh hour
async = {}
clock = 1791000000 + 3600 + 10
T.sample(clock)
check(#async >= 5, "the last hour is written asynchronously (" .. #async .. ")")
local flushed = table.concat(async, "\n")
check(not flushed:find("Name1", 1, true) and not flushed:find("268435457", 1, true), "no names or creature ids written")
check(flushed:find("'World boss: Ashmaw', 2, 1, 1, 312", 1, true), "the boss row went out")
eq(T.acc.hour, 1791003600, "a new hour in memory")
eq(K.count(T.acc.boss), 0, "the new hour starts empty")
check(T.last[1] ~= nil, "the hunt base stays (memory only) for the next delta")
players[1] = mkPlayer(1, 350, 4)
Game.getPlayers = function() return {players[1]} end
T.sample(clock + 300)
check(T.last[2] == nil, "a character that logged out loses its base")

-- shutdown writes synchronously
queries = {}
K.addDeath(T.acc, "1-99", "wild", "Rat")
globals.ChaosTelemetryShutdown.onShutdown()
check(#queries >= 1 and queries[#queries]:find("chaos_telemetry", 1, true), "shutdown flushes the hour")

-- O1312: the NPC shops' gold: a storage per level band in the NPC state, taken here
do
	local G = ChaosNpcGold
	local function shopper(guid, level, group)
		local p, st = mkPlayer(guid, level, 4, group), {}
		p.st = st
		function p:getStorageValue(k) return st[k] or -1 end
		function p:setStorageValue(k, v) st[k] = v ~= -1 and v or nil end
		return p
	end
	local function npcGold(band)
		local b = T.acc.economy["faucet|npc|" .. band]
		return b and b.gold or 0
	end
	T.acc = K.newAcc(K.hourOf(clock))
	local a, staff, tester = shopper(21, 99), shopper(22, 350, 5), shopper(23, 350)
	tester.st[Chaos.storage.tester] = 1
	Game.getPlayers = function() return {a, staff, tester} end
	check(G.sold(a, 1500) and G.sold(a, 500.9), "sold answers true")
	a.level = 100
	G.sold(a, 70)
	check(G.sold(a, 0) and G.sold(a, -5) and G.sold(a, nil) and G.sold(nil, 5), "nothing paid, no player: no error")
	G.sold(staff, 900); G.sold(tester, 900)
	eq(npcGold("1-99"), 0, "the sale waits in the character")
	T.sample(clock)
	eq(npcGold("1-99"), 2000, "the sales before the level up, in their band"); eq(npcGold("100-299"), 70, "and the one after")
	eq(npcGold("300-499"), 0, "staff and tester bots never count")
	check(next(a.st) == nil and next(staff.st) == nil and staff.st[G.AT] == nil and tester.st[G.AT] == nil, "the storages are emptied")
	T.sample(clock)
	eq(npcGold("1-99"), 2000, "taken once")
	G.sold(a, 30)
	check(events.ChaosTelemetryLogout.onLogout(a) == true, "the logout goes on")
	eq(npcGold("100-299"), 100, "a sale just before the logout")
	G.sold(a, 5)
	async, queries = {}, {}
	T.flush(false)
	local sql = table.concat(async, "\n")
	check(sql:find("'faucet', 'npc', '100-299', 105, 3", 1, true), "an hour takes what is still in the characters before it is written")
	check(async[#async]:find("('chaos_telemetry_npc', '" .. clock .. "')", 1, true), "then the time up to which the sales are written")
	eq(#queries, 0, "nothing synchronous in the game loop")
	a.st[G.FIRST + 3], a.st[G.AT] = G.MAX - 1, clock
	G.sold(a, 50)
	eq(a.st[G.FIRST + 3], G.MAX, "never above a 32-bit storage")
	check(G.LAST - G.FIRST + 1 >= #cfg.goldBands, "a storage for every level band")
	for _, b in ipairs(cfg.goldBands) do
		eq(G.label(b), K.bandLabel(b), "the same band names")
		check(K.bandOf(b[1], cfg.bands) and K.bandOf(b[1], cfg.bands) == K.bandOf(b[2] or 1e9, cfg.bands), "a finer band lies inside one band")
	end
	-- a key's band never changes; sales at 30, 45, 150 and 300 wait in theirs, and the progress of the tales of slots 90-109 is not touched
	do
		local first = {[7104301] = 1, [7104302] = 30, [7104303] = 61, [7104304] = 100, [7104305] = 300, [7104306] = 500, [7104307] = 1000}
		for i, b in ipairs(cfg.goldBands) do
			eq(first[G.FIRST + i - 1], b[1], "the band of the key")
		end
		local tales = dofile("data/scripts/chaos/tales_config.lua")
		tales = (type(tales) == "table" and tales or ChaosTalesConfig).storage.reaches
		local p, kept = shopper(41, 30), {}
		for k = tales.base, tales.last do
			p.st[k] = k % 97 + 1
			kept[k] = p.st[k]
		end
		for i, level in ipairs({30, 45, 150, 300}) do
			p.level = level
			G.sold(p, 10 ^ i)
		end
		eq(p.st[7104302], 110, "30 and 45: one band"); eq(p.st[7104304], 1000, "150"); eq(p.st[7104305], 10000, "300")
		local sqls = K.npcLeftSql(cfg.tables, G, cfg.bands, 0, "1", esc)
		for key, band in pairs({[7104302] = "1-99", [7104304] = "100-299", [7104305] = "300-499"}) do
			check(sqls[2]:find("WHEN " .. key .. " THEN '" .. band .. "'", 1, true), "after a crash: the band of " .. key)
		end
		for key, band in pairs({[7104302] = "30-60", [7104304] = "100-299", [7104305] = "300-499"}) do
			check(sqls[3]:find("WHEN " .. key .. " THEN '" .. band .. "'", 1, true), "O1313: after a crash, the finer band of " .. key)
		end
		for _, s in ipairs(sqls) do
			for k in s:gmatch("71%d%d%d%d%d") do
				check(tonumber(k) >= G.AT and tonumber(k) <= G.LAST, "only its own keys in the SQL: " .. k)
			end
			check(not s:find("BETWEEN", 1, true), "never a span of keys")
		end
		T.acc = K.newAcc(K.hourOf(clock))
		Game.getPlayers = function() return {p} end
		T.sample(clock)
		eq(npcGold("1-99"), 110, "taken"); eq(npcGold("100-299"), 1000, "taken"); eq(npcGold("300-499"), 10000, "taken")
		eq(T.acc.gold["30-60|4"].npc, 110, "O1313: the finer count"); eq(T.acc.gold["100-299|4"].npc, 1000, "O1313"); eq(T.acc.gold["300-499|4"].npc, 10000, "O1313")
		local same, n = true, 0
		for k, v in pairs(p.st) do
			same, n = same and kept[k] == v, n + 1
		end
		check(same and n == tales.last - tales.base + 1, "the tales' states and counts are the same after sales and taking")
	end
	-- the three ways to sell, with the real Loot Buyer script and the real corpse Auto Seller: the gold told is the gold paid, once each
	do
		local paid, p = 0, shopper(4242, 45)
		function p:addMoney(n) paid = paid + n; return true end
		function p:getBankBalance() return 0 end
		function p:setBankBalance(n) paid = paid + n end
		function p:sendCancelMessage() end
		creatures[4242] = p
		local env = setmetatable({}, {__index = _G})
		local calls = {}
		env.CALLBACK_ONSELL, env.CALLBACK_ONTRADEREQUEST, env.CALLBACK_MESSAGE_DEFAULT = 1, 2, 3
		env.KeywordHandler, env.ShopModule, env.FocusModule = {new = function() return {} end}, {new = function() return {} end}, {new = function() return {} end}
		env.NpcHandler = {new = function() return {talkStart = {}, addModule = function() end, setCallback = function(_, k, f) calls[k] = f end} end}
		env.NpcSystem = {parseParameters = function() end}
		env.ChaosI18n = {npcText = function(_, key) return key end, npcMessages = function() end}
		env.ItemType = function() return {getName = function() return "pelt" end} end
		env.Player = function() return p end
		env.dofile = function(path)
			if path == "data/lib/chaos_item_prices.lua" then
				env.ChaosItemPrices = {sellPrice = function() return 1 end, carried = function() return {} end, sell = function() return 640, 2, 0 end}
				return env.ChaosItemPrices
			end
			return path:find("item_prices_config", 1, true) and {} or nil
		end
		local f = assert(io.open("data/npc/scripts/loot_buyer.lua"))
		local text = f:read("*a")
		f:close()
		local chunk
		if setfenv then
			chunk = assert(loadstring(text)); setfenv(chunk, env)
		else
			chunk = assert(load(text, "loot_buyer", "t", env))
		end
		chunk()
		T.acc, async = K.newAcc(K.hourOf(clock)), {}
		check(calls[1](4242, 7, -1, 2, false) == false, "the Loot Buyer's own sale: false, so the stock trade window never pays the same sale again")
		eq(paid, 640, "the Loot Buyer paid")
		p:addMoney(300); G.sold(p, 300) -- the stock trade window (its patched code runs in tools/patch_npc_gold_test.py)
		local before = p.st[G.FIRST]
		p:setBankBalance(200); T.economy(p, "faucet", "autoseller", 200) -- autosell.lua sellItems
		p:setBankBalance(ChaosAutoSell.sellBag(p).gold)
		eq(p.st[G.FIRST], before, "the Auto Seller never touches the NPC storage")
		Game.getPlayers = function() return {p} end
		T.sample(clock); T.sample(clock); events.ChaosTelemetryLogout.onLogout(p); T.flush(false)
		local rows, sum = 0, 0
		for src, gold in table.concat(async, "\n"):gmatch("'faucet', '(%w+)', '1%-99', (%d+)") do
			rows, sum = rows + 1, sum + tonumber(gold)
			eq(tonumber(gold), ({npc = 940, autoseller = 200, lootbag = 777})[src], src .. ": its own sales only")
		end
		eq(rows, 3, "one row a source"); eq(sum, paid, "the sum of the rows is the gold paid")
		-- nothing personal: the rows hold hour, source, band and sums; the config row a time
		local sent = table.concat(async, "\n")
		check(not sent:find("4242", 1, true) and not sent:find(p:getName(), 1, true) and not sent:find(tostring(p:getId()), 1, true), "no id or name of the seller")
		check(not table.concat(K.npcLeftSql(T_ or cfg.tables, G, cfg.bands, 0, "1", esc), "\n"):match("SELECT[^\n]-player_id[^\n]-FROM"), "the crash insert selects no character")
		creatures[4242] = nil
	end
	-- O1313: the finer count of the gold alert: per band and class, a row a day, the estimated loot never in it
	do
		local p = shopper(31, 60)
		creatures[p:getId()] = p
		Game.getPlayers = function() return {p, staff, tester} end
		T.acc, T.last, async = K.newAcc(K.hourOf(clock)), {}, {}
		G.sold(p, 400)
		p.level = 61
		G.sold(p, 30)
		T.economy(p, "faucet", "autoseller", 20); T.economy(p, "faucet", "npc", 5) -- the Material Broker
		T.economy(p, "faucet", "autoloot_gold", 9000); T.economy(p, "sink", "respec", 9000); T.economy(tester, "faucet", "autoseller", 9000)
		ChaosAutoSell.sellBag(p)
		ChaosHunt.sessions[31] = {exp = 1, lootValue = 1, supplyValue = 1, killCount = 1, clock = 1}
		T.sample(clock)
		ChaosHunt.sessions[31] = {exp = 100, lootValue = 5001, supplyValue = 71, killCount = 3, clock = 241}
		T.sample(clock)
		local lo, hi = T.acc.gold["30-60|4"], T.acc.gold["61-99|4"]
		check(lo and lo.npc == 400 and lo.secs == 0, "the sale before the level up in 30-60")
		check(hi and hi.npc == 35 and hi.autoseller == 20 and hi.lootbag == 777 and hi.supplies == 70 and hi.secs == 240, "the rest in 61-99")
		eq(K.count(T.acc.gold), 2, "no staff, no tester, no loot, coins or respec")
		T.flush(false)
		local sql = table.concat(async, "\n")
		check(sql:find("INSERT INTO `chaos_telemetry_gold` (`span`, `at`, `band`, `voc`, `hunt_seconds`, `npc`, `autoseller`, `lootbag`, `supplies`) VALUES ('d', " ..
			K.dayOf(clock) .. ", '30-60', 4, 0, 400, 0, 0, 0), ('d', " .. K.dayOf(clock) .. ", '61-99', 4, 240, 35, 20, 777, 70)", 1, true), "one row a day, band and class")
		creatures[p:getId()] = nil
	end
	-- after a crash: one transaction at the start, only the sales the last written hour did not have
	configRows.chaos_telemetry_npc = "1791000500"
	queries = {}
	T.npcLeft()
	eq(#queries, 5, "five statements"); eq(queries[1], "START TRANSACTION", "a transaction"); eq(queries[5], "COMMIT", "committed")
	check(queries[3]:find("INSERT INTO `chaos_telemetry_gold`", 1, true) and queries[3]:find("`a`.`value` > 1791000500 ", 1, true), "O1313: the same sales by the finer bands")
	check(queries[2]:find("`a`.`value` > 1791000500 ", 1, true), "only sales after the last written hour")
	check(queries[2]:find("`p`.`group_id` < " .. cfg.staffGroup, 1, true) and queries[2]:find(tostring(Chaos.storage.tester), 1, true), "no staff, no testers")
	check(queries[4] == "DELETE FROM `player_storage` WHERE `key` IN (7104300, 7104301, 7104302, 7104303, 7104304, 7104305, 7104306, 7104307)", "then the storages are emptied")
	local real = db.query
	queries = {}
	db.query = function(s) real(s); return not s:find("INSERT", 1, true) end
	T.npcLeft()
	db.query = real
	eq(queries[#queries], "ROLLBACK", "a refused insert leaves the storages for the next start")
end

-- the staff command
local gm = mkPlayer(9, 10, 1, 6)
local pl = mkPlayer(8, 10, 1, 1)
eq(talks["/telemetry"].onSay(pl, "/telemetry", ""), true, "a player: words are chat")
eq(talks["/telemetry"].onSay(gm, "/telemetry", ""), false, "staff: swallowed")
check(gm.msg and gm.msg:find("Telemetry hour", 1, true), "the status line")

os.time = realTime
print(string.format("telemetry_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
